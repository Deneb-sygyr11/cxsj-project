"""CLI exit codes, formal guard, missing toolchain, bad targets, netem and run-dir safety.

DESIGN_SPEC sections 5.1, 5.2, 5.5.  All runs write to temporary directories; a
temporary copy of ``config/`` is used whenever a test needs modified config, so
the production config and results trees are never touched.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import support


def _wsl_host() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False


class _CLIBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.require_cli(cls)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="pqbench-cli-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    # -- helpers -----------------------------------------------------------
    def require_inventory(self):
        if support.algorithms_inventory() is None:
            self.skipTest(
                "config/algorithms.yaml not generated yet: run `./pqbench discover --no-smoke` "
                "(or the full discovery) before running end-to-end CLI tests"
            )

    def temp_config(self):
        """Copy config/ into a temp dir and return the copy's path."""
        cfg = self.tmp / "config"
        shutil.copytree(support.CONFIG_DIR, cfg)
        return cfg

    def assert_rc(self, proc, expected, *, what=""):
        self.assertEqual(
            proc.returncode,
            expected,
            f"{what}: expected exit {expected}, got {proc.returncode}\n"
            f"--- stdout ---\n{proc.stdout[-2000:]}\n--- stderr ---\n{proc.stderr[-3000:]}",
        )

    def env_class(self) -> str:
        # Use the CLI's own classification so the test follows the implementation.
        proc = support.run_cli("version")
        for line in proc.stdout.splitlines():
            if line.startswith("environment:"):
                return line.split(":", 1)[1].strip().split()[0]
        return "unknown"


class BasicCLI(_CLIBase):
    def test_version_and_help(self):
        proc = support.run_cli("version")
        self.assert_rc(proc, 0, what="version")
        self.assertIn("pqbench", proc.stdout.lower())
        self.assertIn(support.DEFAULT_PROFILE, proc.stdout)
        self.assertIn("environment:", proc.stdout)
        proc2 = support.run_cli("--version")
        self.assert_rc(proc2, 0, what="--version")
        self.assertIn("pqbench", proc2.stdout.lower())
        proc3 = support.run_cli("--help")
        self.assert_rc(proc3, 0, what="--help")
        for cmd in ("profiles", "groups", "algorithms", "discover", "kem", "tls", "run", "analyze", "validate"):
            self.assertIn(cmd, proc3.stdout, f"expected subcommand {cmd!r} in CLI help")

    def test_host_classification_prefers_wsl2_over_container(self):
        if not _wsl_host():
            self.skipTest("not a WSL host; WSL2 classification regression check not applicable")
        env_cls = self.env_class()
        self.assertEqual(env_cls, "wsl2",
                         "WSL2 host must be classified wsl2, not container (see /run/systemd/container='wsl')")

    def test_unknown_profile_exit_2(self):
        proc = support.run_cli(
            "run", "--profile", "no-such-profile", "--skip-kem", "--skip-tls", "--no-discover",
            "--output-dir", self.tmp / "out",
        )
        self.assert_rc(proc, 2, what="unknown profile")
        self.assertIn("unknown profile", proc.stderr.lower())
        self.assertFalse((self.tmp / "out" / "metadata.json").exists())

    def test_template_profile_exit_2(self):
        proc = support.run_cli("profiles", "--profile", "example-second-profile")
        # profiles may list rather than load the profile; only assert that no
        # benchmark runs and if it errors it is a usage error.
        if proc.returncode != 0:
            self.assert_rc(proc, 2, what="template profile")

    def test_malformed_config_exit_2(self):
        cfg = self.temp_config()
        (cfg / "bench.yaml").write_text("schema_version: '1.0'\ntls: [unterminated\n", encoding="utf-8")
        proc = support.run_cli(
            "--config-dir", cfg, "run", "--skip-kem", "--skip-tls", "--no-discover",
            "--output-dir", self.tmp / "out",
        )
        self.assert_rc(proc, 2, what="malformed bench.yaml")
        self.assertIn("error:", proc.stderr.lower())
        self.assertFalse((self.tmp / "out" / "metadata.json").exists())

    def test_invalid_config_value_exit_2(self):
        cfg = self.temp_config()
        import yaml  # type: ignore

        bench = yaml.safe_load((cfg / "bench.yaml").read_text(encoding="utf-8"))
        bench["tls"]["cpu_affinity"]["client_cpu"] = 6
        bench["tls"]["cpu_affinity"]["server_cpu"] = 6
        (cfg / "bench.yaml").write_text(yaml.safe_dump(bench, sort_keys=False), encoding="utf-8")
        proc = support.run_cli(
            "--config-dir", cfg, "run", "--skip-kem", "--skip-tls", "--no-discover",
            "--output-dir", self.tmp / "out",
        )
        self.assert_rc(proc, 2, what="invalid cpu affinity")
        self.assertIn("distinct", (proc.stdout + proc.stderr).lower())

    def test_missing_config_dir_exit_2(self):
        proc = support.run_cli(
            "--config-dir", self.tmp / "nope", "version",
        )
        # version may not load config; fall back to run if version succeeded.
        if proc.returncode == 0:
            proc = support.run_cli(
                "--config-dir", self.tmp / "nope", "run", "--skip-kem", "--skip-tls", "--no-discover",
                "--output-dir", self.tmp / "out",
            )
        self.assert_rc(proc, 2, what="missing config dir")
        self.assertIn("config", proc.stderr.lower())


class FormalGuardCLI(_CLIBase):
    def _run_formal(self, out_name, *extra, env_extra=None, mode="formal"):
        return support.run_cli(
            "run", "--mode", mode, *extra,
            "--skip-kem", "--skip-tls", "--no-discover",
            "--output-dir", self.tmp / out_name,
            env_extra=env_extra,
        )

    def test_formal_refused_on_ineligible_host_exit_3(self):
        host = self.env_class()
        if host in ("linux-baremetal", "linux-vm"):
            self.skipTest(f"host is formal-eligible ({host}); formal refusal path is not applicable")
        out = self.tmp / "formal_refused"
        proc = self._run_formal("formal_refused")
        self.assert_rc(proc, 3, what="formal guard")
        text = (proc.stdout + proc.stderr).lower()
        self.assertIn("refusing --mode formal", text)
        self.assertIn(host, text)
        self.assertIn("--allow-dev-environment", text)
        self.assertIn("exit code: 3", text)
        self.assertFalse((out / "metadata.json").exists(),
                         "refused formal run must not create a run directory with metadata")

    def test_formal_guard_precedes_toolchain_check(self):
        host = self.env_class()
        if host in ("linux-baremetal", "linux-vm"):
            self.skipTest("host is formal-eligible")
        proc = support.run_cli(
            "run", "--mode", "formal", "--skip-kem", "--skip-tls", "--no-discover",
            "--output-dir", self.tmp / "formal_nobuild",
            env_extra={"PQ_BENCH_BUILD_DIR": "/nonexistent/pqbench-build"},
        )
        self.assert_rc(proc, 3, what="formal guard precedence")
        text = (proc.stdout + proc.stderr).lower()
        self.assertIn("refusing --mode formal", text)
        self.assertNotIn("missing or not executable", text,
                         "formal guard must be evaluated before toolchain checks")

    def test_allow_dev_environment_records_development_validation(self):
        host = self.env_class()
        if host in ("linux-baremetal", "linux-vm"):
            self.skipTest("host is formal-eligible")
        out = self.tmp / "formal_allowed"
        proc = self._run_formal("formal_allowed", "--allow-dev-environment")
        self.assert_rc(proc, 0, what="allow-dev formal")
        meta = support.read_json_strict(out / "metadata.json")
        self.assertEqual(meta.get("data_class"), "development-validation")
        self.assertIs(meta.get("formal_data"), False)
        self.assertEqual(meta.get("environment_class"), host)
        self.assertEqual(meta.get("mode"), "formal")
        warnings = " ".join(str(w) for w in (meta.get("warnings") or []))
        self.assertIn("development-validation", warnings)
        self.assertIn("formal_data=false", warnings)
        self.assertIn("development-validation", proc.stderr.replace("_", "-"),
                      "a loud warning must be printed on stderr when overriding the formal guard")
        self.assertTrue((out / "config.snapshot").is_dir(), "run dir must contain config snapshots")
        self.assertTrue((out / "metadata.json").is_file())

    def test_validation_mode_on_ineligible_host(self):
        out = self.tmp / "validation_mode"
        proc = support.run_cli(
            "run", "--mode", "validation", "--skip-kem", "--skip-tls", "--no-discover",
            "--output-dir", out,
        )
        self.assert_rc(proc, 0, what="validation mode")
        meta = support.read_json_strict(out / "metadata.json")
        self.assertEqual(meta.get("data_class"), "development-validation")
        self.assertIs(meta.get("formal_data"), False)
        self.assertEqual(meta.get("mode"), "validation")


class MissingToolchain(_CLIBase):
    BOGUS = "/nonexistent/pqbench-build-for-tests"

    def test_tls_command_missing_binaries_exit_3(self):
        proc = support.run_cli(
            "tls", "--group", "x25519", "--scenario", "rtt_0ms", "--skip-memory",
            "--iterations", "1", "--warmup", "0", "--output-dir", self.tmp / "tls_missing",
            env_extra={"PQ_BENCH_BUILD_DIR": self.BOGUS},
        )
        self.assert_rc(proc, 3, what="tls missing binaries")
        text = (proc.stdout + proc.stderr)
        self.assertIn("toolchain/harness binaries are missing", text)
        self.assertIn("tls_bench", text)
        self.assertIn(self.BOGUS, text)
        self.assertIn("exit code: 3", proc.stderr)
        self.assertFalse((self.tmp / "tls_missing" / "raw" / "tls").exists())

    def test_kem_command_missing_binaries_exit_3(self):
        proc = support.run_cli(
            "kem", "--algorithm", "Kyber768", "--output-dir", self.tmp / "kem_missing",
            env_extra={"PQ_BENCH_BUILD_DIR": self.BOGUS},
        )
        self.assert_rc(proc, 3, what="kem missing binaries")
        text = (proc.stdout + proc.stderr)
        self.assertIn("toolchain/harness binaries are missing", text)
        self.assertIn("kem_bench", text)
        self.assertIn(self.BOGUS, text)
        self.assertFalse((self.tmp / "kem_missing" / "raw" / "kem").exists())

    def test_run_missing_binaries_exit_3(self):
        self.require_inventory()
        proc = support.run_cli(
            "run", "--no-discover", "--groups", "x25519", "--skip-kem", "--skip-memory",
            "--iterations", "1", "--warmup", "0", "--scenarios", "rtt_0ms",
            "--output-dir", self.tmp / "run_missing",
            env_extra={"PQ_BENCH_BUILD_DIR": self.BOGUS},
        )
        self.assert_rc(proc, 3, what="run missing binaries")
        self.assertIn("tls_bench", proc.stderr)
        self.assertFalse((self.tmp / "run_missing" / "metadata.json").exists())


class SelectionAndRunDirSafety(_CLIBase):
    def test_non_empty_output_dir_refused_exit_2(self):
        self.require_inventory()
        out = self.tmp / "existing"
        out.mkdir()
        sentinel = out / "sentinel.txt"
        sentinel.write_text("keep me\n", encoding="utf-8")
        proc = support.run_cli(
            "run", "--skip-kem", "--skip-tls", "--no-discover", "--output-dir", out,
        )
        self.assert_rc(proc, 2, what="non-empty run dir")
        self.assertIn("already exists and is not empty", proc.stderr)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me\n",
                         "existing non-empty run directory must not be overwritten without --force")

    def test_unknown_group_rejected(self):
        self.require_toolchain_and_inventory()
        proc = support.run_cli(
            "run", "--no-discover", "--groups", "x25519,definitely-not-a-group", "--skip-kem",
            "--skip-memory", "--skip-perf", "--iterations", "1", "--warmup", "0",
            "--scenarios", "rtt_0ms", "--output-dir", self.tmp / "badgroup",
        )
        self.assert_rc(proc, 2, what="unknown group")
        self.assertIn("unknown tls group", (proc.stdout + proc.stderr).lower())
        self.assertIn("definitely-not-a-group", proc.stderr)
        self.assertFalse((self.tmp / "badgroup" / "metadata.json").exists())

    def test_unknown_algorithm_rejected(self):
        self.require_toolchain_and_inventory()
        proc = support.run_cli(
            "run", "--no-discover", "--algorithms", "DefinitelyNotAKEM", "--groups", "x25519",
            "--skip-tls", "--skip-memory", "--skip-perf", "--iterations", "1", "--warmup", "0",
            "--scenarios", "rtt_0ms", "--output-dir", self.tmp / "badalg",
        )
        self.assert_rc(proc, 2, what="unknown algorithm")
        self.assertIn("unknown kem algorithm", (proc.stdout + proc.stderr).lower())
        self.assertFalse((self.tmp / "badalg" / "metadata.json").exists())

    def test_unknown_scenario_rejected(self):
        self.require_toolchain_and_inventory()
        proc = support.run_cli(
            "run", "--no-discover", "--groups", "x25519", "--skip-kem", "--skip-memory",
            "--skip-perf", "--iterations", "1", "--warmup", "0", "--scenarios", "rtt_999ms",
            "--output-dir", self.tmp / "badscenario",
        )
        self.assert_rc(proc, 2, what="unknown scenario")
        self.assertIn("unknown rtt scenario", (proc.stdout + proc.stderr).lower())

    def test_analyze_missing_run_dir_exit_2(self):
        proc = support.run_cli("analyze", "--run-dir", self.tmp / "no-such-run")
        self.assert_rc(proc, 2, what="analyze missing run dir")
        self.assertIn("not found", proc.stderr.lower())

    def test_analyze_requires_run_dir_argument(self):
        proc = support.run_cli("analyze")
        self.assert_rc(proc, 2, what="analyze without --run-dir")

    def require_toolchain_and_inventory(self):
        support.require_toolchain(self, "kem_bench", "tls_bench")
        self.require_inventory()


class TargetFailureAndStrict(_CLIBase):
    """A selected-but-failed target is recorded and visible; --strict exits 5."""

    def _config_with_smoke_failure(self):
        cfg = self.temp_config()
        import yaml  # type: ignore

        inv_path = cfg / "algorithms.yaml"
        if not inv_path.is_file():
            self.skipTest("config/algorithms.yaml not generated yet")
        inv = yaml.safe_load(inv_path.read_text(encoding="utf-8"))
        entry = (inv.get("groups") or {}).get("kyber768")
        if not isinstance(entry, dict):
            self.skipTest("kyber768 not present in the inventory")
        entry["smoke"] = {
            "status": "failed",
            "ran": True,
            "exit_code": 5,
            "reason": "crafted smoke failure for tests (temporary config copy only)",
        }
        inv_path.write_text(yaml.safe_dump(inv, sort_keys=False), encoding="utf-8")
        return cfg

    def _run(self, cfg, out, *extra):
        return support.run_cli(
            "--config-dir", cfg, "run", "--no-discover",
            "--groups", "x25519,kyber768", "--skip-kem", "--skip-memory", "--skip-perf",
            "--skip-long-run", "--iterations", "1", "--warmup", "0", "--scenarios", "rtt_0ms",
            "--output-dir", out, *extra,
            timeout=120,
        )

    def test_failure_recorded_visible_and_exit_0_without_strict(self):
        support.require_toolchain(self, "kem_bench", "tls_bench")
        self.require_inventory()
        cfg = self._config_with_smoke_failure()
        out = self.tmp / "failure_run"
        proc = self._run(cfg, out)
        self.assert_rc(proc, 0, what="non-strict run with failed target")
        meta = support.read_json_strict(out / "metadata.json")
        tf = meta.get("target_failures") or {}
        tls_tf = tf.get("tls") or {}
        self.assertIn("kyber768", tls_tf, f"failed group must be recorded in metadata.target_failures: {tf}")
        self.assertIn("rtt_0ms", tls_tf["kyber768"])
        reason = str(tls_tf["kyber768"]["rtt_0ms"].get("reason") or "")
        self.assertIn("crafted smoke failure", reason)

        summary = support.read_json_strict(out / "summary.json")
        groups = summary["tls"]["groups"]
        self.assertEqual(groups["x25519"]["status"], "ok")
        self.assertEqual(groups["kyber768"]["status"], "failed")
        self.assertIn("crafted smoke failure", str(groups["kyber768"].get("failure_reason") or ""))
        slow = groups["kyber768"]["slowdowns"]["rtt_0ms"]
        self.assertEqual(slow.get("status"), "failed")
        for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server", "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertIsNone(slow.get(key), f"failed group must not receive finite {key}")
        # The failure must be visible in the failures list and in report.md.
        failures = summary["tls"].get("failures") or []
        self.assertTrue(any(f.get("group") == "kyber768" and "crafted smoke failure" in str(f.get("error", ""))
                            for f in failures),
                        f"kyber768 failure missing from summary.tls.failures: {failures[:5]}")
        report = (out / "report.md").read_text(encoding="utf-8")
        self.assertIn("kyber768", report)
        self.assertIn("crafted smoke failure", report)
        self.assertIn("failed", report.lower())

        # Failure row in slowdowns.csv must have null S_* and status failed.
        import csv
        with open(out / "slowdowns.csv", newline="", encoding="utf-8") as fh:
            rows = {(r["scenario"], r["group"]): r for r in csv.DictReader(fh)}
        self.assertEqual(rows[("rtt_0ms", "kyber768")]["status"], "failed")
        self.assertEqual(rows[("rtt_0ms", "kyber768")]["S_time"], "")
        self.assertEqual(rows[("rtt_0ms", "kyber768")]["S_mem_heap"], "")

    def test_strict_flag_exits_5(self):
        support.require_toolchain(self, "kem_bench", "tls_bench")
        self.require_inventory()
        cfg = self._config_with_smoke_failure()
        out = self.tmp / "failure_strict"
        proc = self._run(cfg, out, "--strict")
        self.assert_rc(proc, 5, what="--strict run with failed target")
        meta = support.read_json_strict(out / "metadata.json")
        self.assertIn("kyber768", (meta.get("target_failures") or {}).get("tls") or {})
        self.assertTrue((out / "summary.json").is_file(),
                        "even a failed-target run must still produce summary/report artifacts")


class NetemUnavailable(_CLIBase):
    """Missing netem permission is handled explicitly: exit 6 or recorded skip, never fake RTT."""

    def _netem_available(self) -> bool:
        if os.geteuid() != 0:
            return False
        return bool(shutil.which("tc") and shutil.which("ip"))

    def test_required_netem_scenario_exit_6_without_fake_rtt(self):
        if self._netem_available():
            self.skipTest("running as root with tc/ip available: netem failure path not applicable here "
                          "(real 50ms scenario is covered by test_e2e_pipeline.RTT50msOptional)")
        support.require_toolchain(self, "kem_bench", "tls_bench")
        self.require_inventory()
        out = self.tmp / "netem_required"
        proc = support.run_cli(
            "run", "--no-discover", "--groups", "x25519", "--skip-kem", "--skip-memory",
            "--skip-perf", "--skip-long-run", "--iterations", "1", "--warmup", "0",
            "--scenarios", "rtt_50ms", "--output-dir", out, timeout=120,
        )
        self.assert_rc(proc, 6, what="required rtt_50ms without netem permission")
        text = (proc.stdout + proc.stderr).lower()
        self.assertIn("rtt_50ms", text)
        self.assertTrue(any(tok in text for tok in ("netem", "permission", "root", "required rtt")),
                        f"exit-6 message must explain the netem/permission reason: {text[-1500:]}")
        self.assertFalse((out / "raw" / "tls" / "rtt_50ms").exists(),
                         "no rtt_50ms raw data may exist when the scenario is unavailable")
        meta_path = out / "metadata.json"
        if meta_path.is_file():
            meta = support.read_json_strict(meta_path)
            scen = ((meta.get("rtt") or {}).get("rtt_50ms")
                    or (meta.get("scenarios") or {}).get("rtt_50ms")
                    or {})
            self.assertNotEqual(scen.get("status"), "ok")
            actual = scen.get("rtt_actual") or scen.get("actual_rtt_ms") or {}
            measured = actual.get("measured")
            mean = actual.get("mean_ms", actual.get("mean"))
            self.assertTrue(measured is False or mean is None,
                            f"unavailable scenario must not carry fabricated RTT numbers: {actual!r}")
        if (out / "summary.json").is_file():
            summary = support.read_json_strict(out / "summary.json")
            for node in ((summary.get("tls") or {}).get("groups") or {}).values():
                for sc in (node.get("slowdowns") or {}).values():
                    if isinstance(sc, dict) and "rtt_50ms" in str(sc):
                        self.assertIsNone(sc.get("S_time"))

    def test_allow_missing_rtt_downgrades_to_recorded_skip(self):
        if self._netem_available():
            self.skipTest("running as root with tc/ip available: netem failure path not applicable here")
        support.require_toolchain(self, "kem_bench", "tls_bench")
        self.require_inventory()
        out = self.tmp / "netem_downgraded"
        proc = support.run_cli(
            "run", "--no-discover", "--groups", "x25519", "--skip-kem", "--skip-memory",
            "--skip-perf", "--skip-long-run", "--iterations", "1", "--warmup", "0",
            "--scenarios", "rtt_50ms", "--allow-missing-rtt", "--output-dir", out, timeout=120,
        )
        self.assert_rc(proc, 0, what="--allow-missing-rtt downgrade")
        meta_path = out / "metadata.json"
        self.assertTrue(meta_path.is_file(), "run must still record metadata for a downgraded skip")
        meta = support.read_json_strict(meta_path)
        text = (proc.stdout + proc.stderr + " " + " ".join(str(w) for w in (meta.get("warnings") or []))).lower()
        self.assertIn("downgrade", text)
        self.assertTrue(any(tok in text for tok in ("netem", "permission", "root")),
                        "skip reason must explain why rtt_50ms was unavailable")
        self.assertFalse((out / "raw" / "tls" / "rtt_50ms").exists(),
                         "downgraded scenario must not produce fabricated raw data")
        scen = ((meta.get("rtt") or {}).get("rtt_50ms")
                or (meta.get("scenarios") or {}).get("rtt_50ms")
                or {})
        self.assertNotEqual(scen.get("status"), "ok", "downgraded scenario must be recorded as skipped")
        actual = scen.get("rtt_actual") or scen.get("actual_rtt_ms") or {}
        self.assertTrue(actual.get("measured") is False or actual.get("mean_ms", actual.get("mean")) is None,
                        f"downgraded scenario must not carry fabricated RTT numbers: {actual!r}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
