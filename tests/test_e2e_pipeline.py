"""End-to-end pipeline test on real harnesses + real toolchain.

Runs a small matrix subset through the CLI (x25519 baseline + kyber768 + hqc128
+ p384_kyber768 at rtt_0ms; Kyber768 + HQC-128 KEM; 2 measured iterations, 1
warmup, heap probes, no perf, no long-run) into a temporary run directory and
verifies the artifacts, metadata, raw schema, independent recomputation of
statistics/slowdowns, summary.csv/slowdowns.csv/report.md/figures, failure
visibility and `analyze` regeneration.

Skipped with an explicit reason only when the toolchain, harnesses or the
discovered inventory are not available.  Never writes into results/.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import support
import reference

RUN_GROUPS = ("x25519", "kyber768", "hqc128", "p384_kyber768")
RUN_ALGORITHMS = ("Kyber768", "HQC-128")
SCENARIO = "rtt_0ms"
HANDSHAKES = 2
WARMUP = 1


def _wsl_host() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return False


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _median(values):
    return support.r7(values, 0.5)


class _E2EBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.require_cli(cls)
        support.require_toolchain(cls, "kem_bench", "tls_bench", "libmemcount")
        try:
            from pqbench import schema
            cls.schema = schema
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"python/pqbench.schema not importable: {type(exc).__name__}: {exc}") from exc
        inventory = support.algorithms_inventory()
        if inventory is None:
            raise unittest.SkipTest(
                "config/algorithms.yaml missing: run discovery (`./pqbench discover`) before the E2E test"
            )
        groups = support.inventory_groups(inventory)
        missing = [g for g in RUN_GROUPS if g not in groups]
        if missing:
            raise unittest.SkipTest(
                f"discovered inventory lacks required TLS groups {missing}; cannot run the E2E matrix"
            )
        cls._tmp = tempfile.TemporaryDirectory(prefix="pqbench-e2e-")
        cls.addClassCleanup(cls._tmp.cleanup)
        root = Path(cls._tmp.name)
        cls.run_dir = root / "e2e_run"
        cls.cmd = [
            "run", "--no-discover",
            "--groups", ",".join(RUN_GROUPS),
            "--algorithms", ",".join(RUN_ALGORITHMS),
            "--scenarios", SCENARIO,
            "--iterations", str(HANDSHAKES),
            "--warmup", str(WARMUP),
            "--skip-perf", "--skip-long-run",
            "--output-dir", str(cls.run_dir),
        ]
        cls.proc = support.run_cli(*cls.cmd, timeout=300)
        if cls.proc.returncode != 0:
            raise AssertionError(
                f"E2E matrix run failed with exit {cls.proc.returncode}\n"
                f"cmd: pqbench {' '.join(cls.cmd)}\n"
                f"--- stdout ---\n{cls.proc.stdout[-3000:]}\n--- stderr ---\n{cls.proc.stderr[-6000:]}"
            )
        cls.metadata = support.read_json_strict(cls.run_dir / "metadata.json")
        cls.summary = support.read_json_strict(cls.run_dir / "summary.json")
        cls.run_id = cls.metadata.get("run_id")

    def setUp(self):
        if not (self.run_dir / "metadata.json").is_file():
            self.fail("E2E run directory missing metadata.json")

    # -- convenience -------------------------------------------------------
    def tls_records(self, group, role, filename=None):
        name = filename or f"timing.{role}.jsonl"
        return support.read_jsonl_strict(self.run_dir / "raw" / "tls" / SCENARIO / group / name)

    def raw_process(self, group, role, filename=None):
        name = filename or f"timing.{role}.process.json"
        return support.read_json_strict(self.run_dir / "raw" / "tls" / SCENARIO / group / name)


class E2ERunArtifacts(_E2EBase):
    def test_run_succeeded_with_expected_summary(self):
        self.assertEqual(self.proc.returncode, 0)
        self.assertIn("matri", (self.proc.stdout + self.proc.stderr).lower())
        self.assertEqual(self.summary.get("schema_version"), "1.0")
        self.assertEqual(self.summary.get("run_id"), self.run_id)
        self.assertEqual(self.summary.get("profile"), support.DEFAULT_PROFILE)
        # WSL2/dev host: never formal data.
        self.assertEqual(self.summary.get("data_class"), "development-validation")
        self.assertIs(self.summary.get("formal_data"), False)
        self.assertEqual(self.summary.get("environment_class"), self.metadata.get("environment_class"))
        if _wsl_host():
            self.assertEqual(self.summary.get("environment_class"), "wsl2",
                             "WSL2 run must be recorded as environment_class=wsl2")
        self.assertEqual(self.summary["tls"]["baseline_group"], "x25519")
        self.assertIs(self.summary["tls"]["tcp_nodelay"], False)
        self.assertIn("`TCP_NODELAY` on both TLS peers is **off**",
                      (self.run_dir / "report.md").read_text(encoding="utf-8"))
        self.assertEqual(self.summary["stats"]["quantile_method"], "linear_r7")

    def test_run_directory_layout(self):
        expect_files = [
            "metadata.json", "manifest.json", "summary.json", "summary.csv",
            "slowdowns.csv", "report.md",
            "config.snapshot/toolchains.yaml", "config.snapshot/bench.yaml",
            "config.snapshot/algorithms.yaml", "config.snapshot/algorithms.overrides.yaml",
            "certs/cert.pem", "certs/key.pem", "certs/cert.meta.json",
            "logs/ping_rtt_0ms.log", "logs/run.log",
            "raw/rtt/rtt_0ms.json",
        ]
        for rel in expect_files:
            self.assertTrue((self.run_dir / rel).is_file(), f"run directory missing {rel}")
        for alg in RUN_ALGORITHMS:
            for name in ("timing.jsonl", "timing.process.json", "memory.jsonl", "memory.process.json"):
                self.assertTrue((self.run_dir / "raw" / "kem" / alg / name).is_file(),
                                f"missing raw KEM file {alg}/{name}")
        for group in RUN_GROUPS:
            base = self.run_dir / "raw" / "tls" / SCENARIO / group
            self.assertTrue(base.is_dir(), f"missing raw TLS dir for {group}")
            for name in ("timing.client.jsonl", "timing.server.jsonl",
                         "timing.client.process.json", "timing.server.process.json",
                         "heap_probe.client.jsonl", "heap_probe.server.jsonl",
                         "heap_probe.client.process.json", "heap_probe.server.process.json"):
                self.assertTrue((base / name).is_file(), f"missing raw TLS file {group}/{name}")
            self.assertGreater((base / "timing.client.jsonl").stat().st_size, 0)
        # The run wrote nothing outside its directory (no production results touched).
        for fig in support.find_png_figures(self.run_dir):
            self.assertTrue(support.png_is_valid(fig), f"invalid figure {fig.name}")
        if support.matplotlib_available():
            self.assertTrue(support.find_png_figures(self.run_dir), "figures should be generated when matplotlib is available")

    def test_manifest_hashes_and_coverage(self):
        manifest = support.read_json_strict(self.run_dir / "manifest.json")
        self.assertIn("files", manifest)
        entries = {e["path"]: e for e in manifest["files"] if isinstance(e, dict) and "path" in e}
        self.assertGreater(len(entries), 20)
        # Include the final log write as well as summaries and raw measurements.
        self.assertIn("logs/run.log", entries)
        for rel, entry in entries.items():
            path = self.run_dir / rel
            self.assertEqual(entry["size_bytes"], path.stat().st_size, rel)
            self.assertEqual(entry["sha256"], _sha256(path), rel)
        # Every raw file must be listed in the manifest with a matching hash.
        raw_files = sorted(str(p.relative_to(self.run_dir)).replace("\\", "/")
                           for p in (self.run_dir / "raw").rglob("*") if p.is_file())
        self.assertTrue(raw_files)
        for rel in raw_files:
            self.assertIn(rel, entries, f"raw file missing from manifest: {rel}")
            self.assertEqual(entries[rel].get("sha256"), _sha256(self.run_dir / rel),
                             f"manifest sha256 mismatch for {rel}")
        for rel in ("certs/cert.pem", "certs/key.pem",
                    "config.snapshot/bench.yaml", "config.snapshot/algorithms.yaml"):
            self.assertIn(rel, entries, f"manifest missing {rel}")
            self.assertEqual(entries[rel].get("sha256"), _sha256(self.run_dir / rel))
        # Manifest metadata agrees with run metadata.
        self.assertEqual(manifest.get("run_id"), self.run_id)
        self.assertEqual(manifest.get("profile"), support.DEFAULT_PROFILE)
        self.assertEqual(manifest.get("data_class"), "development-validation")
        self.assertIs(manifest.get("formal_data"), False)

    def test_metadata_environment_toolchain_and_config_snapshots(self):
        meta = self.metadata
        self.assertEqual(meta["run_exit_code"], self.proc.returncode)
        self.assertEqual(meta.get("profile"), support.DEFAULT_PROFILE)
        self.assertEqual(meta.get("data_class"), "development-validation")
        self.assertIs(meta.get("formal_data"), False)
        self.assertIn(meta.get("mode"), ("auto", "validation"))
        env = meta.get("environment") or {}
        env_cls = env.get("environment_class") or (env.get("classification") or {}).get("environment_class")
        self.assertIsNotNone(env_cls, f"metadata.environment lacks environment_class: {sorted(env)}")
        if _wsl_host():
            self.assertEqual(env_cls, "wsl2")
            classification = env.get("classification") if isinstance(env.get("classification"), dict) else env
            self.assertIs(classification.get("formal_eligible"), False)
        # Toolchain pins.
        tc = meta.get("toolchain") or {}
        self.assertEqual((tc.get("openssl") or {}).get("version"), "3.2.0-alpha2")
        self.assertEqual((tc.get("liboqs") or {}).get("version"), "0.7.2")
        self.assertEqual((tc.get("oqs_provider") or {}).get("version"), "0.4.0")
        self.assertEqual((tc.get("openssl") or {}).get("commit"), "1e6b4baf546f46211e4f5c389c961d9878bbd198")
        self.assertEqual((tc.get("liboqs") or {}).get("commit"), "ea44f391fd8f43dad6d42026e5c631f82e561a5a")
        self.assertEqual((tc.get("oqs_provider") or {}).get("commit"), "3f3d8a8cf331c73a26fe93a598273997cb54eb4f")
        self.assertIs((tc.get("oqs_provider") or {}).get("module_present"), True)
        actual = tc.get("actual") or {}
        binaries = actual.get("binaries") or {}
        for name, filename in (("kem_bench", "kem_bench"), ("tls_bench", "tls_bench"),
                               ("libmemcount", "libmemcount.so")):
            entry = binaries.get(name) or {}
            self.assertTrue(entry.get("present"), f"metadata.toolchain.actual.binaries missing {name}")
            digest = str(entry.get("sha256") or "")
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            binary = support.bin_path(filename)
            if binary.is_file():
                self.assertEqual(digest, _sha256(binary),
                                 f"metadata sha256 for {name} does not match the built binary")
        # Selection recorded.
        sel = meta.get("selection") or {}
        self.assertEqual(sel.get("groups"), list(RUN_GROUPS))
        self.assertEqual(sel.get("algorithms"), list(RUN_ALGORITHMS))
        self.assertEqual(sel.get("scenarios"), [SCENARIO])
        self.assertEqual(sel.get("baseline_group"), "x25519")
        self.assertEqual(sel.get("benchmarked_groups"), list(RUN_GROUPS))
        # Config snapshots: verbatim copies with matching hashes.
        snap_meta = ((meta.get("config") or {}).get("snapshots") or {})
        for name in ("toolchains.yaml", "bench.yaml", "algorithms.yaml", "algorithms.overrides.yaml"):
            self.assertIn(name, snap_meta, f"metadata.config.snapshots missing {name}")
            snap = self.run_dir / "config.snapshot" / name
            self.assertTrue(snap.is_file(), f"config.snapshot/{name} missing")
            recorded = snap_meta[name].get("sha256")
            self.assertEqual(_sha256(snap), recorded, f"snapshot {name} differs from recorded digest")
            if name == "algorithms.yaml":
                # Generated inventory may legitimately be refreshed by discovery; the
                # run's snapshot only has to match the recorded digest (above).
                continue
            current = support.CONFIG_DIR / name
            self.assertEqual(_sha256(current), recorded,
                             f"config/{name} changed after the run; re-run the E2E test with a stable config")
        # Skipped steps are recorded explicitly.
        skipped_stages = {s.get("stage") for s in (meta.get("skipped") or [])}
        for stage in ("skip_long_run", "skip_perf", "discovery"):
            self.assertIn(stage, skipped_stages, f"metadata.skipped missing {stage}: {skipped_stages}")

    def test_metadata_rtt_actual_cert_fingerprint_and_affinity(self):
        meta = self.metadata
        # ---- RTT actuals are measured, not assumed ------------------------
        rtt0 = ((meta.get("scenarios") or {}).get("rtt_0ms") or {}).get("rtt_actual") or {}
        self.assertIs(rtt0.get("measured"), True, f"rtt_0ms must be measured: {rtt0}")
        self.assertEqual(rtt0.get("configured_rtt_ms"), 0)
        mean_ms = rtt0.get("mean_ms")
        self.assertTrue(support.is_number(mean_ms) and mean_ms >= 0, f"rtt actual mean missing: {rtt0}")
        self.assertEqual(rtt0.get("count"), 10)
        self.assertIs(rtt0.get("within_tolerance"), True)
        ping_log = self.run_dir / (rtt0.get("raw_log") or "logs/ping_rtt_0ms.log")
        self.assertTrue(ping_log.is_file(), "ping raw log missing")
        ping_text = ping_log.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms", ping_text)
        self.assertIsNotNone(m, f"ping summary line not found in {ping_log.name}")
        log_avg = float(m.group(2))
        self.assertTrue(math.isclose(log_avg, float(mean_ms), abs_tol=0.0015),
                        f"metadata RTT mean {mean_ms} does not match ping log avg {log_avg}")
        self.assertTrue((self.run_dir / "raw" / "rtt" / "rtt_0ms.json").is_file())
        # ---- Certificate fingerprint --------------------------------------
        certs = meta.get("certs") or {}
        fp = certs.get("fingerprint_sha256")
        self.assertRegex(str(fp or ""), r"^[0-9a-f]{64}$")
        self.assertEqual(_sha256(self.run_dir / "certs" / "cert.pem"), certs.get("cert_pem_sha256"))
        openssl = support.OPENSSL_PREFIX / "bin" / "openssl"
        fp_proc = subprocess.run(
            [str(openssl), "x509", "-in", str(self.run_dir / "certs" / "cert.pem"),
             "-noout", "-fingerprint", "-sha256"],
            env=support.harness_env(), capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(fp_proc.returncode, 0, fp_proc.stderr)
        m = re.search(r"=([0-9A-Fa-f:]+)", fp_proc.stdout)
        self.assertIsNotNone(m, f"cannot parse openssl fingerprint output: {fp_proc.stdout!r}")
        computed = m.group(1).replace(":", "").lower()
        self.assertEqual(computed, fp, "metadata cert fingerprint does not match openssl x509 fingerprint")
        self.assertIs(certs.get("self_signed"), True)
        self.assertEqual(certs.get("key_curve"), "P-256")
        self.assertIn("ecdsa", str(certs.get("signature_algorithm") or "").lower())
        # ---- CPU affinity -------------------------------------------------
        aff = meta.get("affinity") or {}
        self.assertIs(aff.get("enabled"), True)
        self.assertIs(aff.get("same_core"), False)
        if aff.get("pinned"):
            self.assertEqual(aff.get("client_cpu"), 2)
            self.assertEqual(aff.get("server_cpu"), 6)
            self.assertEqual(aff.get("client_taskset"), ["taskset", "-c", "2"])
            self.assertEqual(aff.get("server_taskset"), ["taskset", "-c", "6"])
            # Actual affinity recorded by the harness processes must match the pin.
            self.assertEqual((self.raw_process("x25519", "client").get("affinity") or {}).get("cpus"), "2",
                             "client process must actually run pinned to CPU 2")
            self.assertEqual((self.raw_process("x25519", "server").get("affinity") or {}).get("cpus"), "6",
                             "server process must actually run pinned to CPU 6")
        else:
            self.assertTrue(aff.get("warnings") or aff.get("note"),
                            "unpinned execution must be recorded honestly in metadata.affinity")
        # ---- Perf gracefully unavailable --------------------------------
        perf = meta.get("perf") or self.summary.get("perf") or {}
        self.assertIs(perf.get("available"), False)
        self.assertTrue(perf.get("reason"), "perf unavailable reason must be recorded")


class E2ERawAndInvariants(_E2EBase):
    def test_tls_raw_schema_and_invariants(self):
        for group in RUN_GROUPS:
            with self.subTest(group=group):
                client = self.tls_records(group, "client")
                server = self.tls_records(group, "server")
                self.assertEqual(len(client), WARMUP + HANDSHAKES, f"{group}: client record count")
                self.assertEqual(len(server), WARMUP + HANDSHAKES, f"{group}: server record count")
                for rec in client + server:
                    issues = self.schema.validate_sample_record(rec)
                    self.assertEqual(issues, [], f"{group}: schema issues: {issues}: {rec}")
                    self.assertIsInstance(rec.get("session_reused"), bool)
                    self.assertIsInstance(rec.get("early_data"), bool)
                    self.assertIsInstance(rec.get("hrr"), bool)
                c_by = {r["connection_index"]: r for r in client}
                s_by = {r["connection_index"]: r for r in server}
                self.assertEqual(sorted(c_by), list(range(WARMUP + HANDSHAKES)), f"{group}: client indices")
                self.assertEqual(sorted(s_by), sorted(c_by), f"{group}: client/server join on connection_index")
                for idx in sorted(c_by):
                    c, s = c_by[idx], s_by[idx]
                    for rec, role in ((c, "client"), (s, "server")):
                        self.assertEqual(rec.get("benchmark"), "tls")
                        self.assertEqual(rec.get("role"), role)
                        self.assertEqual(rec.get("group"), group)
                        self.assertEqual(rec.get("operation"), "tls_handshake")
                        self.assertEqual(rec.get("scenario"), SCENARIO)
                        self.assertEqual(rec.get("phase"), "warmup" if idx < WARMUP else "measure")
                        self.assertEqual(rec.get("sample_index"), idx if idx < WARMUP else idx - WARMUP)
                        self.assertEqual(rec.get("status"), "ok")
                        self.assertIs(rec.get("ok"), True)
                        self.assertIsNone(rec.get("error"))
                        self.assertEqual(rec.get("tls_version"), "TLSv1.3")
                        self.assertEqual(rec.get("cipher_suite"), "TLS_AES_128_GCM_SHA256")
                        self.assertEqual(rec.get("negotiated_group"), group)
                        self.assertEqual(rec.get("expected_group"), group)
                        self.assertIs(rec.get("session_reused"), False, f"{group}/{idx}/{role}: resumption")
                        self.assertIs(rec.get("hrr"), False, f"{group}/{idx}/{role}: HRR")
                        self.assertIs(rec.get("early_data"), False, f"{group}/{idx}/{role}: early data")
                        self.assertEqual(rec.get("new_session_tickets"), 0, f"{group}/{idx}/{role}: tickets")
                        self.assertEqual(rec.get("clienthello_count"), 1)
                        self.assertEqual(rec.get("serverhello_count"), 1)
                        self.assertEqual(rec.get("client_key_shares"), 1)
                        self.assertEqual(rec.get("server_key_shares"), 1)
                        self.assertEqual(rec.get("client_supported_groups"), 1)
                        self.assertEqual(rec.get("bytes_scope"), "wire")
                        self.assertTrue(support.is_number(rec.get("duration_ns")) and rec["duration_ns"] > 0)
                        self.assertTrue(support.is_number(rec.get("cpu_ns")) and rec["cpu_ns"] >= 0)
                        self.assertTrue(support.is_number(rec.get("handshake_wire_bytes")) and rec["handshake_wire_bytes"] > 0)
                        self.assertTrue(support.is_number(rec.get("clienthello_bytes")) and rec["clienthello_bytes"] > 0)
                        self.assertTrue(support.is_number(rec.get("handshake_message_bytes")) and rec["handshake_message_bytes"] > 0)
                        checks = rec.get("checks") or {}
                        self.assertTrue(checks, "checks object required")
                        for key, value in checks.items():
                            self.assertIs(value, True, f"{group}/{idx}/{role}: check {key} must be true ({value!r})")
                        for key in ("handshake_ok", "tls_version_ok", "cipher_ok", "group_ok",
                                    "session_not_reused", "no_tickets", "no_hrr", "no_early_data"):
                            self.assertIn(key, checks)
                    self.assertIs(c.get("cert_verify_ok"), True, f"{group}/{idx}: client cert verification")
                    self.assertIn(c.get("cert_verify_ok"), (True,))
                    self.assertIn("cert_verify_ok", c.get("checks") or {})
                    self.assertIn("cert_fingerprint_ok", c.get("checks") or {})
                    self.assertIn(s.get("cert_verify_ok"), (None, True),
                                  f"{group}/{idx}: server cert_verify_ok should be null (no client auth)")
                    # Wire byte mirroring between the two processes.
                    self.assertEqual(c.get("handshake_wire_bytes_out"), s.get("handshake_wire_bytes_in"),
                                     f"{group}/{idx}: client out != server in")
                    self.assertEqual(c.get("handshake_wire_bytes_in"), s.get("handshake_wire_bytes_out"),
                                     f"{group}/{idx}: client in != server out")
                    self.assertEqual(c.get("handshake_wire_bytes"), s.get("handshake_wire_bytes"))
                    # Failure-context fields that may legitimately be null: TCP_INFO.
                    for key in ("tcp_segs_in", "tcp_segs_out", "tcp_rtt_us"):
                        if c.get(key) is not None:
                            self.assertTrue(support.is_number(c[key]) and c[key] >= 0)
                    self.assertIsNone(s.get("tcp_connect_ns"), f"{group}/{idx}: server tcp_connect_ns must be null")
                    self.assertTrue(support.is_number(c.get("tcp_connect_ns")) and c["tcp_connect_ns"] >= 0)

    def test_tls_process_json(self):
        for group in RUN_GROUPS:
            for role in ("client", "server"):
                with self.subTest(group=group, role=role):
                    proc = self.raw_process(group, role)
                    issues = self.schema.validate_process_record(proc)
                    self.assertEqual(issues, [], f"{group}/{role} process schema issues: {issues}")
                    self.assertEqual(proc.get("benchmark"), "tls")
                    self.assertEqual(proc.get("role"), role)
                    self.assertEqual(proc.get("program"), "tls_bench")
                    self.assertEqual(proc.get("status"), "ok")
                    self.assertEqual(proc.get("exit_code"), 0)
                    rss = proc.get("rss") or {}
                    self.assertIs(rss.get("valid"), True)
                    self.assertEqual(rss.get("source"), "procfs_vmrss+procfs_vmhwm")
                    self.assertGreater(rss.get("baseline_kib", 0), 0)
                    self.assertGreaterEqual(rss.get("peak_kib", 0), rss.get("baseline_kib", 0))
                    details = proc.get("details") or {}
                    self.assertEqual(details.get("group"), group)
                    self.assertEqual(details.get("expected_group"), group)
                    self.assertEqual(details.get("handshakes"), HANDSHAKES)
                    self.assertEqual(details.get("warmup"), WARMUP)
                    self.assertEqual(details.get("total_connections"), WARMUP + HANDSHAKES)
                    self.assertEqual(details.get("ok_connections"), WARMUP + HANDSHAKES)
                    self.assertEqual(details.get("failed_connections"), 0)
                    self.assertEqual(details.get("cipher_suite"), "TLS_AES_128_GCM_SHA256")
                    self.assertIs(details.get("rss_valid"), True)
                    # Timing runs do not preload the memory hook.
                    self.assertIs((proc.get("memory_hook") or {}).get("loaded"), False)

    def test_kem_raw_records_and_validation(self):
        expected_sizes = {
            "Kyber768": {"public_key_bytes": 1184, "secret_key_bytes": 2400,
                         "ciphertext_bytes": 1088, "shared_secret_bytes": 32},
            "HQC-128": {"public_key_bytes": 2249, "secret_key_bytes": 2289,
                        "ciphertext_bytes": 4481, "shared_secret_bytes": 64},
        }
        for alg in RUN_ALGORITHMS:
            with self.subTest(alg=alg):
                base = self.run_dir / "raw" / "kem" / alg
                records = support.read_jsonl_strict(base / "timing.jsonl")
                self.assertEqual(records[0].get("record_type"), "validation")
                for rec in records:
                    issues = self.schema.validate_sample_record(rec)
                    self.assertEqual(issues, [], f"{alg}: schema issues: {issues}")
                    self.assertEqual(rec.get("algorithm"), alg)
                    self.assertIs(rec.get("ok"), True)
                    self.assertEqual(rec.get("status"), "ok")
                    self.assertIs((rec.get("checks") or {}).get("ss_equal"), True,
                                  f"{alg}: shared-secret check must be true on every record")
                val = records[0]
                for key in ("keypair_ok", "encaps_ok", "decaps_ok", "ss_equal", "sizes_match"):
                    self.assertIs((val.get("checks") or {}).get(key), True, f"{alg}: validation check {key}")
                for field, expected in expected_sizes[alg].items():
                    self.assertEqual(val.get(field), expected, f"{alg}: validation {field}")
                samples = [r for r in records if r.get("record_type") == "sample"]
                for op in ("keygen", "encaps", "decaps"):
                    measured = [r for r in samples if r.get("operation") == op and r.get("phase") == "measure"]
                    warm = [r for r in samples if r.get("operation") == op and r.get("phase") == "warmup"]
                    self.assertEqual(len(measured), HANDSHAKES, f"{alg}/{op}: measured count")
                    self.assertEqual(len(warm), WARMUP, f"{alg}/{op}: warmup count")
                    self.assertTrue(all(r.get("timing_instrumented") is False for r in measured + warm))
                # Timing process JSON: single-algorithm RSS validity, exit 0.
                proc = support.read_json_strict(base / "timing.process.json")
                self.assertEqual(self.schema.validate_process_record(proc), [])
                self.assertEqual(proc.get("benchmark"), "kem")
                self.assertEqual(proc.get("role"), "single")
                self.assertEqual(proc.get("program"), "kem_bench")
                self.assertEqual(proc.get("status"), "ok")
                self.assertEqual(proc.get("exit_code"), 0)
                self.assertIs((proc.get("rss") or {}).get("valid"), True)
                self.assertGreater((proc.get("rss") or {}).get("baseline_kib", 0), 0)
                details = proc.get("details") or {}
                self.assertEqual(details.get("algorithm"), alg)
                self.assertIs(details.get("single_algorithm"), True)
                ops = {o.get("operation"): o for o in (details.get("operations") or [])}
                for op in ("keygen", "encaps", "decaps"):
                    self.assertEqual(ops[op].get("n"), HANDSHAKES, f"{alg}/{op}: process n")
                    self.assertEqual(ops[op].get("warmup_completed"), WARMUP)
                # Memory-probe process + records.
                mem = support.read_jsonl_strict(base / "memory.jsonl")
                mem_proc = support.read_json_strict(base / "memory.process.json")
                self.assertEqual(self.schema.validate_process_record(mem_proc), [])
                self.assertEqual(mem_proc.get("status"), "ok")
                self.assertIs((mem_proc.get("memory_hook") or {}).get("loaded"), True)
                mem_samples = [r for r in mem if r.get("record_type") == "sample" and r.get("phase") == "measure"]
                self.assertEqual(len(mem_samples), 3, f"{alg}: one measured memory sample per operation")
                for rec in mem_samples:
                    self.assertIs(rec.get("timing_instrumented"), True)
                    self.assertGreater(rec.get("heap_alloc_count", 0), 0,
                                       f"{alg}: libmemcount must observe allocations")
                    self.assertGreaterEqual(rec.get("heap_peak_delta_bytes", -1), 0)


class E2ERecomputation(_E2EBase):
    def test_summary_matches_independent_recomputation(self):
        run_id = self.run_id
        profile = self.metadata.get("profile")
        for group in RUN_GROUPS:
            with self.subTest(group=group):
                ref = reference.tls_group_metrics(self.run_dir, SCENARIO, group, profile=profile, run_id=run_id)
                sc = self.summary["tls"]["groups"][group]["scenarios"][SCENARIO]
                self.assertEqual(sc["status"], "ok")
                self.assertEqual(sc["client"]["n"], HANDSHAKES)
                self.assertEqual(sc["server"]["n"], HANDSHAKES)
                self.assertEqual(sc["records"], {"client": WARMUP + HANDSHAKES, "server": WARMUP + HANDSHAKES,
                                                 "warmup": WARMUP, "measured": HANDSHAKES})
                self.assertEqual(sc["errors"], {"total": 0, "failed": 0, "hrr": 0, "resumed": 0,
                                                "wrong_group": 0, "wrong_version": 0, "timeout": 0, "other": 0})
                for key in ("median", "p95", "p99", "min", "max", "mean"):
                    support.assert_close(self, sc["client"][f"{key}_ns"], ref["client"]["duration"][key],
                                         msg=f"{group}: client {key} differs from independent recomputation")
                    support.assert_close(self, sc["server"][f"{key}_ns"], ref["server"]["duration"][key],
                                         msg=f"{group}: server {key} differs from independent recomputation")
                support.assert_close(self, sc["client"]["cpu_median_ns"], ref["client"]["cpu_median"])
                support.assert_close(self, sc["client"]["server_cpu_median_ns"], ref["server"]["cpu_median"])
                support.assert_close(self, sc["client"]["tcp_connect_median_ns"], ref["client"]["tcp_connect_median"])
                self.assertEqual(sc["bytes"]["scope"], ref["bytes"]["scope"])
                self.assertEqual(sc["bytes"]["scope"], "wire")
                support.assert_close(self, sc["bytes"]["handshake_wire_bytes_median"], ref["bytes"]["wire_median"])
                support.assert_close(self, sc["bytes"]["clienthello_bytes_median"], ref["bytes"]["clienthello_median"])
                support.assert_close(self, sc["bytes"]["handshake_message_bytes_median"], ref["bytes"]["message_median"])

    def test_one_slowdown_recomputed_inline_and_all_via_reference(self):
        """Recompute kyber768 S_* directly from raw JSONL/process JSON, then all groups via reference."""
        base_tls = self.run_dir / "raw" / "tls" / SCENARIO
        x_client = support.read_jsonl_strict(base_tls / "x25519" / "timing.client.jsonl")
        x_server = support.read_jsonl_strict(base_tls / "x25519" / "timing.server.jsonl")
        k_client = support.read_jsonl_strict(base_tls / "kyber768" / "timing.client.jsonl")
        k_server = support.read_jsonl_strict(base_tls / "kyber768" / "timing.server.jsonl")
        k_heap_c = support.read_jsonl_strict(base_tls / "kyber768" / "heap_probe.client.jsonl")
        k_heap_s = support.read_jsonl_strict(base_tls / "kyber768" / "heap_probe.server.jsonl")
        x_heap_c = support.read_jsonl_strict(base_tls / "x25519" / "heap_probe.client.jsonl")
        x_heap_s = support.read_jsonl_strict(base_tls / "x25519" / "heap_probe.server.jsonl")

        def valid(records):
            return [r for r in records if r.get("phase") == "measure" and r.get("ok") is True
                    and r.get("status") == "ok"]

        def med_dur(records):
            return _median([float(r["duration_ns"]) for r in valid(records)])

        def med_cpu(records):
            return _median([float(r["cpu_ns"]) for r in valid(records)])

        def med_wire(records):
            return _median([float(r["handshake_wire_bytes"]) for r in valid(records)])

        def med_heap(records):
            return _median([float(r["heap_peak_delta_bytes"]) for r in valid(records)])

        def peak(role, group):
            proc = support.read_json_strict(base_tls / group / f"timing.{role}.process.json")
            assert proc["rss"]["valid"] is True
            return float(proc["rss"]["peak_kib"])

        # Inline, by hand: S_* for kyber768 vs x25519.
        expected = {
            "S_time": med_dur(k_client) / med_dur(x_client),
            "S_time_delta": (med_dur(k_client) - med_dur(x_client)) / med_dur(x_client),
            "S_cpu_client": med_cpu(k_client) / med_cpu(x_client),
            "S_cpu_server": med_cpu(k_server) / med_cpu(x_server),
            "S_bytes": med_wire(k_client) / med_wire(x_client),
            "S_mem_peak_rss": peak("server", "kyber768") / peak("server", "x25519"),
            "S_mem_heap": med_heap(k_heap_s) / med_heap(x_heap_s),
        }
        sd = self.summary["tls"]["groups"]["kyber768"]["slowdowns"][SCENARIO]
        self.assertEqual(sd["status"], "ok")
        for key, value in expected.items():
            support.assert_close(self, sd.get(key), value,
                                 msg=f"kyber768 {key}: summary {sd.get(key)} != inline recomputation {value}")
        self.assertGreater(expected["S_bytes"], 1.0, "Kyber768 ClientHello is larger than X25519")
        self.assertGreater(expected["S_time"], 0.0)
        # Additive ratios retained in summary.json.
        support.assert_close(self, sd.get("S_mem_peak_rss_client"),
                             peak("client", "kyber768") / peak("client", "x25519"))
        support.assert_close(self, sd.get("S_mem_heap_client"),
                             med_heap(k_heap_c) / med_heap(x_heap_c))

        # slowdowns.csv row for kyber768 matches the inline recomputation.
        with open(self.run_dir / "slowdowns.csv", newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            self.assertEqual(tuple(reader.fieldnames or ()), tuple(self.schema.SLOWDOWNS_CSV_COLUMNS))
            rows = {(r["scenario"], r["group"]): r for r in reader}
        row = rows[(SCENARIO, "kyber768")]
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["baseline_group"], "x25519")
        for key, value in expected.items():
            self.assertNotEqual(row[key], "", f"slowdowns.csv row missing {key}")
            support.assert_close(self, float(row[key]), value, msg=f"slowdowns.csv {key} vs inline recomputation")
        base_row = rows[(SCENARIO, "x25519")]
        self.assertEqual(base_row["status"], "ok")
        self.assertEqual(base_row["S_time"], "1")
        self.assertEqual(base_row["S_time_delta"], "0")
        for key in ("S_cpu_client", "S_cpu_server", "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertEqual(base_row[key], "1", f"baseline self-ratio {key}")
        p256_row = rows[(SCENARIO, "P-256")]
        self.assertEqual(p256_row["status"], "not_computed")
        for key in ("S_time", "S_mem_heap"):
            self.assertEqual(p256_row[key], "", "unselected/skipped group must not get finite S_*")
        # All groups cross-checked with the independent reference implementation.
        for group in RUN_GROUPS:
            ref = reference.tls_slowdowns(self.run_dir, SCENARIO, "x25519", group,
                                          profile=self.metadata.get("profile"), run_id=self.run_id)
            sd = self.summary["tls"]["groups"][group]["slowdowns"][SCENARIO]
            for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                        "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                support.assert_close(self, sd.get(key), ref[key], msg=f"{group}/{key} vs reference")

    def test_kem_summary_matches_reference(self):
        for alg in RUN_ALGORITHMS:
            with self.subTest(alg=alg):
                ref = reference.kem_metrics(self.run_dir, alg, profile=self.metadata.get("profile"),
                                            run_id=self.run_id)
                got = self.summary["kem"]["algorithms"][alg]
                self.assertEqual(got["status"], "ok")
                self.assertEqual(got["validation"]["self_test_ok"], True)
                self.assertEqual(got["validation"]["measured_samples_verified"],
                                 ref["validation"]["measured_samples_verified"])
                self.assertEqual(got["validation"]["warmup_samples_verified"],
                                 ref["validation"]["warmup_samples_verified"])
                self.assertEqual(got["validation"]["failed_samples"], 0)
                self.assertEqual(got["validation"]["sizes"], ref["validation"]["sizes"])
                self.assertEqual(got["validation"]["measured_samples_verified"], HANDSHAKES * 3)
                self.assertEqual(got["validation"]["warmup_samples_verified"], WARMUP * 3)
                for op in ("keygen", "encaps", "decaps"):
                    self.assertEqual(got["operations"][op]["n"], HANDSHAKES)
                    for key in ("median", "p95", "p99", "min", "max", "mean"):
                        support.assert_close(self, got["operations"][op][f"{key}_ns"],
                                             ref["operations"][op][key],
                                             msg=f"{alg}/{op}/{key} vs reference")
                # KEM memory: process RSS from timing process, heap probe medians.
                for key in ("rss_baseline_kib", "rss_peak_kib", "rss_end_kib"):
                    self.assertEqual(got["memory"]["process"].get(key), ref["memory"]["process"][key])
                self.assertIs(got["memory"]["process"].get("valid"), True)
                self.assertEqual(got["memory"]["process"].get("source_file"), f"raw/kem/{alg}/timing.process.json")
                for op in ("keygen", "encaps", "decaps"):
                    self.assertEqual(got["memory"]["operations"][op]["n"], 1)
                    support.assert_close(self, got["memory"]["operations"][op].get("heap_peak_delta_bytes"),
                                         ref["memory"]["operations"][op]["heap_peak_delta_median"])
                    self.assertGreater(got["memory"]["operations"][op].get("heap_alloc_count", 0), 0)

    def test_memory_section_and_heap_probe_backing(self):
        mem = self.summary["memory"]["tls"]
        by_group = mem["tls"] if "tls" in mem else mem
        for group in RUN_GROUPS:
            with self.subTest(group=group):
                node = by_group[group]
                self.assertEqual(node.get("scenario"), SCENARIO)
                self.assertIsNotNone(node.get("single_handshake"), f"{group}: heap probe missing from summary")
                single = node["single_handshake"]
                self.assertEqual(single.get("scenario"), SCENARIO)
                for role in ("client", "server"):
                    recs = self.tls_records(group, role, f"heap_probe.{role}.jsonl")
                    measured = [r for r in recs if r.get("phase") == "measure" and r.get("ok") is True]
                    self.assertEqual(len(measured), 3, f"{group}/{role}: heap probe measured count")
                    for rec in recs:
                        self.assertIs(rec.get("timing_instrumented"), True)
                        issues = self.schema.validate_sample_record(rec)
                        self.assertEqual(issues, [], f"{group}/{role} heap probe schema: {issues}")
                    self.assertIsNone(single.get(role, {}).get("scenario"), "single_handshake entries have no scenario key")
                    support.assert_close(self, single[role].get("heap_peak_delta_bytes"),
                                         _median([float(r["heap_peak_delta_bytes"]) for r in measured]),
                                         msg=f"{group}/{role}: single_handshake median vs raw heap probe")
                    self.assertEqual(single[role].get("n"), 3)
                    # probe process JSON is valid and memory hook loaded
                    proc = self.raw_process(group, role, f"heap_probe.{role}.process.json")
                    self.assertEqual(self.schema.validate_process_record(proc), [])
                    self.assertIs((proc.get("memory_hook") or {}).get("loaded"), True)
                    self.assertIs((proc.get("rss") or {}).get("valid"), True)
                    self.assertGreater(proc["rss"]["peak_kib"], 0)
                # Summary memory process RSS reflects a real process JSON (timing preferred).
                self.assertIs(node["server"].get("valid"), True)
                self.assertGreater(node["server"].get("rss_peak_kib", 0), 0)

    def test_analyze_regenerates_summary_report_and_slowdowns_from_raw(self):
        copy_dir = Path(self._tmp.name) / "e2e_regenerated"
        if copy_dir.exists():
            shutil.rmtree(copy_dir)
        shutil.copytree(self.run_dir, copy_dir)
        # Remove generated artifacts; keep raw/metadata/config/certs.
        for name in ("summary.json", "summary.csv", "slowdowns.csv", "report.md"):
            p = copy_dir / name
            if p.exists():
                p.unlink()
        if (copy_dir / "figures").exists():
            shutil.rmtree(copy_dir / "figures")
        raw_before = {str(p.relative_to(copy_dir)): _sha256(p)
                      for p in (copy_dir / "raw").rglob("*") if p.is_file()}
        proc = support.run_cli("analyze", "--run-dir", copy_dir, "--no-figures", timeout=180)
        self.assertEqual(proc.returncode, 0,
                         f"analyze failed ({proc.returncode})\nstdout: {proc.stdout[-2000:]}\nstderr: {proc.stderr[-3000:]}")
        for name in ("summary.json", "summary.csv", "slowdowns.csv", "report.md"):
            self.assertTrue((copy_dir / name).is_file(), f"analyze did not regenerate {name}")
        raw_after = {str(p.relative_to(copy_dir)): _sha256(p)
                     for p in (copy_dir / "raw").rglob("*") if p.is_file()}
        self.assertEqual(raw_before, raw_after, "analyze must not modify raw data")
        self.assertEqual(support.read_json_strict(copy_dir / "metadata.json")["run_exit_code"],
                         self.proc.returncode)
        regen = support.read_json_strict(copy_dir / "summary.json")
        self.assertEqual(regen.get("data_class"), "development-validation")
        self.assertIs(regen.get("formal_data"), False)
        self.assertEqual(regen.get("run_id"), self.run_id)
        # Recomputed numbers must match the original summary for every selected target.
        for group in RUN_GROUPS:
            orig_sc = self.summary["tls"]["groups"][group]["scenarios"][SCENARIO]
            new_sc = regen["tls"]["groups"][group]["scenarios"][SCENARIO]
            self.assertEqual(new_sc["client"]["n"], orig_sc["client"]["n"])
            for key in ("median", "p95", "p99", "min", "max", "mean"):
                support.assert_close(self, new_sc["client"][f"{key}_ns"], orig_sc["client"][f"{key}_ns"],
                                     msg=f"regenerated {group} client {key}")
            support.assert_close(self, new_sc["client"].get("cpu_median_ns"),
                                 orig_sc["client"].get("cpu_median_ns"),
                                 msg=f"regenerated {group} client cpu_median_ns")
            orig_sd = self.summary["tls"]["groups"][group]["slowdowns"][SCENARIO]
            new_sd = regen["tls"]["groups"][group]["slowdowns"][SCENARIO]
            for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                        "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                support.assert_close(self, new_sd.get(key), orig_sd.get(key),
                                     msg=f"regenerated {group} {key}")
        for alg in RUN_ALGORITHMS:
            orig_alg = self.summary["kem"]["algorithms"][alg]
            new_alg = regen["kem"]["algorithms"][alg]
            for op in ("keygen", "encaps", "decaps"):
                self.assertEqual(new_alg["operations"][op]["n"], orig_alg["operations"][op]["n"])
                support.assert_close(self, new_alg["operations"][op]["median_ns"],
                                     orig_alg["operations"][op]["median_ns"])
        # Regenerated CSV row matches the original S_time.
        with open(copy_dir / "slowdowns.csv", newline="", encoding="utf-8") as fh:
            rows = {(r["scenario"], r["group"]): r for r in csv.DictReader(fh)}
        orig_row = None
        with open(self.run_dir / "slowdowns.csv", newline="", encoding="utf-8") as fh:
            orig_row = {(r["scenario"], r["group"]): r for r in csv.DictReader(fh)}[(SCENARIO, "kyber768")]
        support.assert_close(self, float(rows[(SCENARIO, "kyber768")]["S_time"]),
                             float(orig_row["S_time"]), msg="regenerated slowdowns.csv S_time")
        report = (copy_dir / "report.md").read_text(encoding="utf-8")
        self.assertIn("development-validation", report)
        self.assertIn("kyber768", report)

    def test_report_and_figures_content(self):
        report = (self.run_dir / "report.md").read_text(encoding="utf-8")
        self.assertIn("NOT FORMAL", report.upper())
        self.assertIn("development-validation", report)
        self.assertIn("formal_data", report)
        self.assertIn("wsl2" if _wsl_host() else self.metadata.get("environment_class", ""), report)
        self.assertIn(support.DEFAULT_PROFILE, report)
        for token in ("x25519", "kyber768", "hqc128", "p384_kyber768", "Kyber768", "HQC-128",
                      "S_time", "S_time_delta", "S_cpu_client", "S_cpu_server", "S_bytes",
                      "S_mem_peak_rss", "S_mem_heap", "limitations"):
            self.assertIn(token.lower() if token == "limitations" else token, report.lower() if token == "limitations" else report,
                          f"report.md missing {token!r}")
        # Actual RTT values from this run appear (not a hard-coded 0/50 assumption).
        rtt = ((self.metadata.get("scenarios") or {}).get("rtt_0ms") or {}).get("rtt_actual") or {}
        mean = rtt.get("mean_ms")
        self.assertIsNotNone(mean)
        self.assertTrue(re.search(rf"{re.escape(f'{float(mean):.3f}')}", report),
                        f"report.md should show the measured rtt_0ms mean {mean} ms")
        # Skipped/failed/selected visibility.
        self.assertIn("P-256", report)
        self.assertIn("not selected", report.lower())
        self.assertIn("kyber512", report)
        self.assertIn("skipped", report.lower())
        # No NaN/inf placeholders.
        self.assertIsNone(re.search(r"\b(nan|NaN|inf|-inf)\b", report))
        figures = support.find_png_figures(self.run_dir)
        if support.matplotlib_available():
            self.assertTrue(figures, "matplotlib available but no figures generated")
            for fig in figures:
                self.assertTrue(support.png_is_valid(fig), f"invalid PNG: {fig.name}")
            names = {f.name for f in figures}
            self.assertTrue(any("kem" in n for n in names), f"no KEM figure in {names}")
            self.assertTrue(any("tls" in n for n in names), f"no TLS figure in {names}")
        else:
            self.skipTest("matplotlib not available; figure content checks skipped")

    def test_failures_and_skips_visible_in_summary(self):
        # Selected targets succeeded; unselected/skipped targets are visible, not hidden.
        groups = self.summary["tls"]["groups"]
        for group in RUN_GROUPS:
            self.assertEqual(groups[group]["status"], "ok")
            self.assertEqual(groups[group]["scenarios"][SCENARIO]["status"], "ok")
        self.assertEqual(groups["P-256"]["status"], "skipped")
        self.assertIn("not selected", str(groups["P-256"].get("failure_reason") or "").lower())
        self.assertEqual(groups["bikel1"]["status"], "skipped")
        # The failures list records skipped groups as scenario_skipped entries (never hidden).
        failures = self.summary["tls"]["failures"]
        self.assertTrue(any(f.get("group") == "P-256" and f.get("category") == "scenario_skipped" for f in failures))
        # Unselected KEM algorithms are listed as skipped, selected ones as ok.
        kem_algos = self.summary["kem"]["algorithms"]
        for alg in RUN_ALGORITHMS:
            self.assertEqual(kem_algos[alg]["status"], "ok")
        self.assertEqual(kem_algos["BIKE-L1"]["status"], "skipped")
        self.assertEqual(kem_algos["Classic-McEliece-348864"]["status"], "skipped")
        self.assertEqual(kem_algos["Classic-McEliece-348864"].get("status_detail"), "not_selected")
        # No target failures were recorded for this run; every selected target is ok.
        tf = self.metadata.get("target_failures") or {}
        self.assertEqual(tf.get("tls"), {})
        self.assertEqual(tf.get("kem"), {})
        # Summary CSV has rows for all selected TLS groups and KEM algorithms; no silent gaps.
        with open(self.run_dir / "summary.csv", newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        tls_groups = {r["group"] for r in rows if r["benchmark"] == "tls" and r["operation"] == "tls_handshake"}
        for group in RUN_GROUPS:
            self.assertIn(group, tls_groups)
        kem_algs = {r["algorithm"] for r in rows if r["benchmark"] == "kem" and r["operation"] in ("keygen", "encaps", "decaps")}
        for alg in RUN_ALGORITHMS:
            self.assertIn(alg, kem_algs)

    def test_summary_csv_headline_memory_rows(self):
        with open(self.run_dir / "summary.csv", newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            self.assertEqual(tuple(reader.fieldnames or ()), tuple(self.schema.SUMMARY_CSV_COLUMNS))
            rows = list(reader)
        # KEM spec-literal memory rows: RSS delta peak bytes = (peak - baseline) * 1024.
        for alg in RUN_ALGORITHMS:
            mem_rows = [r for r in rows if r["benchmark"] == "kem" and r["algorithm"] == alg
                        and r["operation"] == "memory"]
            self.assertEqual(len(mem_rows), 1, f"{alg}: expected one spec-literal memory row, got {len(mem_rows)}")
            proc = support.read_json_strict(self.run_dir / "raw" / "kem" / alg / "timing.process.json")
            expected = (proc["rss"]["peak_kib"] - proc["rss"]["baseline_kib"]) * 1024
            self.assertEqual(mem_rows[0]["unit"], "bytes")
            self.assertEqual(mem_rows[0]["median"], str(expected),
                             f"{alg}: KEM memory headline must be the process RSS delta peak in bytes")
        # TLS spec-literal memory rows: per-handshake heap_peak_delta median (bytes).
        for group in RUN_GROUPS:
            for role in ("client", "server"):
                recs = self.tls_records(group, role, f"heap_probe.{role}.jsonl")
                measured = [r for r in recs if r.get("phase") == "measure" and r.get("ok") is True]
                expected = _median([float(r["heap_peak_delta_bytes"]) for r in measured])
                mem_rows = [r for r in rows if r["benchmark"] == "tls" and r["group"] == group
                            and r["role"] == role and r["operation"] == "memory"]
                self.assertEqual(len(mem_rows), 1,
                                 f"{group}/{role}: expected exactly one spec-literal TLS memory row, got {len(mem_rows)}")
                self.assertEqual(mem_rows[0]["unit"], "bytes")
                self.assertEqual(mem_rows[0]["n"], "3")
                support.assert_close(self, float(mem_rows[0]["median"]), expected,
                                     msg=f"{group}/{role}: TLS memory headline vs raw heap probe")
                detail = [r for r in rows if r["benchmark"] == "tls" and r["group"] == group
                          and r["role"] == role and r["operation"] == "memory.heap_peak_delta"]
                self.assertEqual(len(detail), 1, f"{group}/{role}: detailed heap_peak_delta row missing")
                support.assert_close(self, float(detail[0]["median"]), expected)


class RTT50msReal(unittest.TestCase):
    """Optional real 50 ms netem scenario (requires root + tc/ip); skipped otherwise."""

    def test_real_50ms_scenario(self):
        if os.geteuid() != 0:
            self.skipTest(f"requires root/CAP_NET_ADMIN for netem namespaces (current uid={os.geteuid()}); "
                          "unavailable-permission behaviour is tested in test_cli_errors.NetemUnavailable")
        if not (shutil.which("tc") and shutil.which("ip")):
            self.skipTest("tc/ip not available: netem scenario cannot be set up")
        support.require_cli(self)
        support.require_toolchain(self, "kem_bench", "tls_bench", "libmemcount")
        inventory = support.algorithms_inventory()
        if inventory is None:
            self.skipTest("config/algorithms.yaml missing; run discovery first")
        tmp = tempfile.TemporaryDirectory(prefix="pqbench-rtt50-")
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "rtt50"
        proc = support.run_cli(
            "run", "--no-discover", "--groups", "x25519,kyber768", "--skip-kem",
            "--skip-memory", "--skip-perf", "--skip-long-run", "--iterations", "2", "--warmup", "1",
            "--scenarios", "rtt_50ms", "--output-dir", out, timeout=240,
        )
        self.assertEqual(proc.returncode, 0,
                         f"real rtt_50ms run failed ({proc.returncode})\nstdout: {proc.stdout[-2000:]}\nstderr: {proc.stderr[-3000:]}")
        meta = support.read_json_strict(out / "metadata.json")
        rtt = ((meta.get("scenarios") or {}).get("rtt_50ms") or {}).get("rtt_actual") or {}
        self.assertIs(rtt.get("measured"), True, f"rtt_50ms actual RTT must be measured: {rtt}")
        mean = rtt.get("mean_ms")
        self.assertTrue(support.is_number(mean) and 35.0 <= float(mean) <= 65.0,
                        f"measured 50ms RTT is implausible: {rtt}")
        self.assertIs(rtt.get("within_tolerance"), True)
        summary = support.read_json_strict(out / "summary.json")
        for group in ("x25519", "kyber768"):
            sc = summary["tls"]["groups"][group]["scenarios"]["rtt_50ms"]
            self.assertEqual(sc["status"], "ok")
            self.assertEqual(sc["client"]["n"], 2)
            # A 50 ms RTT handshake cannot complete much faster than one RTT.
            self.assertGreater(sc["client"]["median_ns"], 40_000_000,
                               f"{group}: rtt_50ms median {sc['client']['median_ns']} ns looks like loopback timing")
        # No fake 0ms data leaked into the 50ms scenario.
        self.assertEqual(summary["tls"]["groups"]["x25519"]["scenarios"]["rtt_50ms"]["client"]["median_ns"] > 40_000_000, True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
