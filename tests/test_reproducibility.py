"""Offline regressions for evidence quality and repeatable local execution."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support

support.ensure_python_path()
from pqbench import netem, tls_pair
from pqbench.config import load_context


SCRIPTS = support.REPO_ROOT / "scripts"
spec = importlib.util.spec_from_file_location("verify_run", SCRIPTS / "verify_run.py")
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


class Reproducibility(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_manifest_fails_after_append_or_missing_raw_entry(self):
        raw = self.root / "raw"
        raw.mkdir()
        target = raw / "record.jsonl"
        target.write_bytes(b"{}\n")
        entry = {"path": "raw/record.jsonl", "size_bytes": 3,
                 "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
        meta = {"run_id": "fixture"}
        (self.root / "manifest.json").write_text(json.dumps({**meta, "files": [entry]}), encoding="utf-8")

        def errors():
            checker = verifier.Checker()
            verifier.verify_manifest(checker, self.root, meta)
            return checker.errors

        self.assertEqual(errors(), [])
        target.write_bytes(b"[]\n")  # same size, different bytes
        self.assertIn("SHA-256", str(errors()))
        target.write_bytes(b"{}\n{}\n")
        self.assertIn("SHA-256", str(errors()))
        target.rename(raw / "unexpected.jsonl")
        self.assertIn("unexpected.jsonl", str(errors()))
        self.assertIn("record.jsonl", str(errors()))

    def test_absolute_median_checked_even_when_ratios_are_unchanged(self):
        checker = verifier.Checker()
        verifier.check_timing(checker, "baseline", [{"duration_ns": n} for n in (5, 1, 3, 8)],
                              {"n": 4, "median_ns": 4})
        self.assertEqual(checker.errors, [])
        verifier.check_timing(checker, "flagged", [{"duration_ns": 8}], {"n": 1, "median_ns": 9})
        self.assertIn("median_ns", str(checker.errors))

    def test_recorded_probe_failure_cannot_verify_as_a_clean_run(self):
        row = dict(group="hqc256", scenario="rtt_0ms", stage="heap_probe", reason="handshake_failed")
        for strict in (False, True):
            checker = verifier.Checker()
            meta = {"argv": ["run", "--strict"] if strict else ["run"], "runtime_failures": [row]}
            verifier.check_run_failures(checker, meta)
            self.assertEqual(bool(checker.errors), strict)
            self.assertIn("hqc256/heap_probe", str(checker.errors if strict else checker.warnings))

    def test_required_rtt_and_baseline_failures_always_fail_acceptance(self):
        skipped = dict(scenario="rtt_50ms", reason="netem unavailable")
        for args in ([], ["--strict"]):
            for name in ("required_rtt_missing", "baseline_failures"):
                checker = verifier.Checker()
                verifier.check_run_failures(checker, {"argv": args, name: [skipped]})
                self.assertTrue(checker.errors, name)
        checker = verifier.Checker()
        verifier.check_run_failures(checker, {"argv": ["--allow-missing-rtt"], "required_rtt_missing": [],
                                              "skipped": [skipped]})
        self.assertFalse(checker.errors)

    def test_verifier_honors_original_command_result(self):
        for code in (0, 4, 5, 6):
            checker = verifier.Checker()
            verifier.check_run_failures(checker, {"run_exit_code": code, "argv": ["run"]})
            self.assertEqual(bool(checker.errors), code != 0)

    def test_discovery_failures_obey_strict_flag(self):
        for args in ([], ["--strict"]):
            checker = verifier.Checker()
            verifier.check_run_failures(checker, {"argv": args, "discovery": {"failed_groups": ["hqc128"]}})
            self.assertEqual(bool(checker.errors), bool(args))
            self.assertEqual(bool(checker.warnings), not args)

    def test_matching_peer_truncation_is_detected_by_process_counters(self):
        meta = dict(run_id="test", profile="p", argv=["run", "--strict"])
        details = dict(role="server", group="x25519", scenario="loop", warmup=1, handshakes=2,
                       tcp_nodelay=True, total_connections=3, completed_connections=3, ok_connections=3,
                       failed_connections=0)
        proc = dict(run_id="test", profile="p", details=details, status="ok")
        rows = [dict(record_type="sample", phase="measure" if i else "warmup",
                     connection_index=i, ok=True) for i in range(3)]

        def errors(samples):
            c = verifier.Checker()
            verifier.check_timing_process(c, "fixture", samples, proc, meta, "server", "x25519", "loop", True)
            return c.errors

        self.assertFalse(errors(rows))
        self.assertIn("counters", str(errors(rows[:-1])))
        self.assertIn("phase", str(errors([dict(rows[0], phase="measure"), *rows[1:]])))
        self.assertIn("index", str(errors([*rows[:2], rows[1]])))
        details["tcp_nodelay"] = False
        self.assertIn("TCP policy", str(errors(rows)))

    def test_missing_ping_skips_loopback(self):
        ctx = load_context()
        with mock.patch.object(netem.shutil, "which", return_value=None):
            s = netem.prepare_scenario(ctx, ctx.scenario("rtt_0ms"), self.root, required=True)
        self.assertEqual(s["status"], "skipped")
        self.assertIs(s["rtt_actual"]["measured"], False)
        self.assertIsNone(s["rtt_actual"]["mean_ms"])
        self.assertIn("ping", s["reason"])

    def test_failed_measurement_after_setup_releases_namespaces(self):
        ctx = load_context()
        scenario = ctx.scenario("rtt_50ms")
        ok = dict(stdout="", stderr="", exit_code=0, started_utc="", finished_utc="")
        with mock.patch.object(netem, "run_capture", side_effect=[ok, dict(ok, exit_code=1), ok]) as capture:
            s = netem.prepare_scenario(ctx, scenario, self.root, required=True)
        self.assertEqual([call.args[0][2] for call in capture.call_args_list], ["setup", "ping", "teardown"])
        self.assertEqual(capture.call_args_list[1].kwargs["env"]["LC_ALL"], "C")
        self.assertEqual(s["status"], "skipped")
        self.assertIsNone(s["rtt_actual"]["mean_ms"])
        self.assertEqual(s["teardown_log"], "logs/netem_teardown.log")

    def test_both_peers_receive_tcp_policy(self):
        ctx = load_context()
        for enabled in (False, True):
            ctx.bench["tls"].update(tcp_nodelay=enabled, connect_timeout_ms=173, handshake_timeout_ms=987)
            args = tls_pair.build_commands(
                ctx, group_meta={"group": "x25519"}, scenario=ctx.scenario("rtt_0ms"),
                scenario_id="rtt_0ms", cert_path=self.root / "cert", key_path=self.root / "key",
                out_dir=self.root, log_dir=self.root, prefix="timing", handshakes=1, warmup=0,
                run_id="test", env_class="wsl2", affinity={})
            client, server = args["make_client_cmd"](12345), args["server_cmd"]
            for peer in (client, server):
                self.assertEqual("--tcp-nodelay" in peer, enabled)
                self.assertEqual(peer[peer.index("--timeout-ms") + 1], "987")
            self.assertNotIn("--connect-timeout-ms", server)
            self.assertEqual(client[client.index("--connect-timeout-ms") + 1], "173")

    @unittest.skipUnless(shutil.which("bash"), "bash required")
    def test_colliding_setup_preserves_existing_namespaces(self):
        # Shadow network tools. The first namespace already belongs to a run.
        log = self.root / "commands"
        for tool in ("ip", "tc", "id"):
            stub = self.root / tool
            stub.write_text(
                '#!/bin/sh\n'
                'if [ "$1" = "-u" ]; then echo 0; exit 0; fi\n'
                'echo "$*" >> "$COMMAND_LOG"\n'
                'if [ "$1 $2" = "netns add" ]; then echo "File exists" >&2; exit 1; fi\n',
                encoding="utf-8")
            stub.chmod(0o755)
        env = support.clean_env()
        env.update(COMMAND_LOG=str(log), PATH=f"{self.root}:{env['PATH']}")
        res = subprocess.run(["bash", str(SCRIPTS / "netem_env.sh"), "setup"], env=env,
                             capture_output=True, text=True, timeout=5)
        self.assertEqual(res.returncode, 12, res.stderr)
        calls = log.read_text(encoding="utf-8")
        self.assertIn("netns add", calls)
        self.assertNotIn(" del ", calls)

    @unittest.skipUnless(shutil.which("bash"), "bash required")
    def test_missing_netem_value_exits_instead_of_looping(self):
        res = subprocess.run(["bash", str(SCRIPTS / "netem_env.sh"), "status", "--count"],
                             capture_output=True, text=True, timeout=5)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIn("requires a value", res.stderr)

    @unittest.skipUnless(shutil.which("bash"), "bash required")
    def test_no_download_checks_the_cache_before_refusing(self):
        cache = self.root / "cache"
        cache.mkdir()
        cmd = ["bash", str(SCRIPTS / "build_toolchain.sh"), "--no-download", "--skip-liboqs",
               "--skip-provider", "--prefix", str(self.root / "install"), "--downloads-dir", str(cache),
               "--src-dir", str(self.root / "src"), "--build-dir", str(self.root / "build")]
        for expected in ("no cached archive", "has SHA256"):
            proc = subprocess.run(cmd, capture_output=True, text=True, env=support.clean_env(), timeout=10)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertIn(expected, proc.stderr)
            self.assertNotIn("downloading", proc.stdout)
            (cache / "openssl-3.2.0-alpha2.tar.gz").write_bytes(b"invalid cache")


if __name__ == "__main__":
    unittest.main()
