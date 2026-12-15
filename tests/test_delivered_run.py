"""Read-only verification of the delivered full validation run.

Unlike the E2E test (which runs a small temp matrix), this module inspects the
delivered full-matrix run under ``results/`` (if present) to verify the
assignment-critical semantics on real data:

- all benchmarked groups are ok at rtt_0ms (0 ms RTT => extra-RTT check is
  inapplicable, finite slowdowns);
- at rtt_50ms, 1-RTT groups are ok with finite core slowdowns and multi-RTT
  large-message groups are classified ``large_message`` with no finite S_*,
  recorded ``observed_rtts`` and visible in ``tls.large_message``;
- KEM results, memory sections, metadata, report and figures are complete;
- ``scripts/verify_run.py`` (if present) passes.

The test never writes to the run directory.  Skipped when no delivered run
exists (e.g. a fresh checkout before the validation run).  Override the run
directory with ``PQB_DELIVERED_RUN=/path/to/results/<run-id>``.
"""

from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

import support
import reference

PREFERRED_RUN_ID = "20261215T132036Z-wsl2-validation"
EXPECTED_GROUPS = 92
EXPECTED_KEMS = 44
# Delivered 50 ms semantics reported for the full validation run:
# 68 one-RTT groups remain ok, 24 HQC/Frodo(+hybrid) groups need extra RTT.
EXPECTED_50MS_OK = 68
EXPECTED_50MS_LARGE = 24


def _find_delivered_run() -> Path | None:
    override = os.environ.get("PQB_DELIVERED_RUN")
    if override:
        p = Path(override)
        return p if (p / "summary.json").is_file() and (p / "metadata.json").is_file() else None
    results = support.PROD_RESULTS_DIR
    if not results.is_dir():
        return None
    candidates: list[Path] = []
    for d in results.iterdir():
        if not d.is_dir():
            continue
        if not (d / "summary.json").is_file() or not (d / "metadata.json").is_file():
            continue
        if not (d / "raw" / "tls" / "rtt_50ms").is_dir():
            continue
        try:
            meta = support.read_json_strict(d / "metadata.json")
        except Exception:
            continue
        sel = meta.get("selection") or {}
        if len(sel.get("groups") or []) < 20:
            continue
        candidates.append(d)
    if not candidates:
        return None
    pref = results / PREFERRED_RUN_ID
    if pref in candidates:
        return pref
    return max(candidates, key=lambda d: (d / "summary.json").stat().st_mtime)


class DeliveredValidationRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_dir = _find_delivered_run()
        if cls.run_dir is None:
            raise unittest.SkipTest(
                "no delivered full validation run found under results/ (need results/<run-id>/ with "
                "summary.json, metadata.json and raw/tls/rtt_50ms/); set PQB_DELIVERED_RUN to point at one"
            )
        cls.metadata = support.read_json_strict(cls.run_dir / "metadata.json")
        cls.summary = support.read_json_strict(cls.run_dir / "summary.json")
        cls.tls = cls.summary.get("tls") or {}
        cls.groups = cls.tls.get("groups") or {}
        sel = cls.metadata.get("selection") or {}
        cls.benchmarked = [str(g) for g in (sel.get("benchmarked_groups") or sel.get("groups") or [])]
        cls.algorithms = [str(a) for a in (sel.get("benchmarked_algorithms") or sel.get("algorithms") or [])]

    def scenario(self, group, sid):
        return ((self.groups.get(group) or {}).get("scenarios") or {}).get(sid, {}) or {}

    def slowdown(self, group, sid):
        return ((self.groups.get(group) or {}).get("slowdowns") or {}).get(sid, {}) or {}

    def csv_rows(self, name):
        with open(self.run_dir / name, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    # -- identity / data class ---------------------------------------------
    def test_run_is_development_validation_wsl2(self):
        meta = self.metadata
        self.assertEqual(meta.get("profile"), support.DEFAULT_PROFILE)
        self.assertEqual(meta.get("data_class"), "development-validation")
        self.assertIs(meta.get("formal_data"), False)
        if "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="replace").lower():
            self.assertEqual(meta.get("environment_class"), "wsl2")
            env = meta.get("environment") or {}
            cls = env.get("classification") if isinstance(env.get("classification"), dict) else env
            self.assertEqual(cls.get("environment_class"), "wsl2")
            self.assertIs(cls.get("formal_eligible"), False)
        self.assertEqual(self.summary.get("data_class"), "development-validation")
        self.assertIs(self.summary.get("formal_data"), False)
        self.assertEqual(self.summary.get("profile"), support.DEFAULT_PROFILE)
        self.assertEqual(self.summary.get("environment_class"), meta.get("environment_class"))
        # Toolchain pins.
        tc = meta.get("toolchain") or {}
        self.assertEqual((tc.get("openssl") or {}).get("version"), "3.2.0-alpha2")
        self.assertEqual((tc.get("liboqs") or {}).get("version"), "0.7.2")
        self.assertEqual((tc.get("oqs_provider") or {}).get("version"), "0.4.0")
        # Required artifacts and the delivered run directory.
        for name in ("metadata.json", "manifest.json", "summary.json", "summary.csv",
                     "slowdowns.csv", "report.md", "config.snapshot/bench.yaml",
                     "config.snapshot/toolchains.yaml", "config.snapshot/algorithms.yaml",
                     "raw/tls/rtt_0ms", "raw/tls/rtt_50ms", "raw/kem"):
            self.assertTrue((self.run_dir / name).exists(), f"delivered run missing {name}")
        figures = support.find_png_figures(self.run_dir)
        self.assertTrue(figures, "delivered run has no figures")
        for fig in figures:
            self.assertTrue(support.png_is_valid(fig), f"invalid PNG in delivered run: {fig.name}")

    def test_metadata_rtt_cert_and_affinity_evidence(self):
        meta = self.metadata
        # RTT actuals: both scenarios measured via ping (not assumed).
        for sid, configured in (("rtt_0ms", 0), ("rtt_50ms", 50)):
            sc = (meta.get("scenarios") or {}).get(sid) or {}
            rtt = sc.get("rtt_actual") or {}
            self.assertIs(rtt.get("measured"), True, f"{sid}: RTT must be measured: {rtt}")
            self.assertEqual(rtt.get("configured_rtt_ms"), configured)
            mean = rtt.get("mean_ms")
            self.assertTrue(support.is_number(mean), f"{sid}: measured mean RTT missing")
            self.assertIs(rtt.get("within_tolerance"), True, f"{sid}: measured RTT outside tolerance")
            if sid == "rtt_50ms":
                self.assertTrue(35.0 <= float(mean) <= 65.0, f"rtt_50ms measured mean is implausible: {mean}")
            else:
                self.assertLess(float(mean), 5.0)
            log = self.run_dir / (rtt.get("raw_log") or f"logs/ping_{sid}.log")
            self.assertTrue(log.is_file(), f"{sid}: ping raw log missing")
            text = log.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+) ms", text)
            self.assertIsNotNone(m, f"{sid}: ping summary line missing from {log.name}")
            self.assertTrue(abs(float(m.group(2)) - float(mean)) <= 0.0015,
                            f"{sid}: metadata mean {mean} != ping log avg {m.group(2)}")
        # Certificate fingerprint matches the delivered PEM.
        certs = meta.get("certs") or {}
        self.assertRegex(str(certs.get("fingerprint_sha256") or ""), r"^[0-9a-f]{64}$")
        openssl = support.OPENSSL_PREFIX / "bin" / "openssl"
        fp = subprocess.run(
            [str(openssl), "x509", "-in", str(self.run_dir / "certs" / "cert.pem"),
             "-noout", "-fingerprint", "-sha256"],
            env=support.harness_env(), capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(fp.returncode, 0, fp.stderr)
        m = re.search(r"=([0-9A-Fa-f:]+)", fp.stdout)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1).replace(":", "").lower(), certs["fingerprint_sha256"])
        # CPU affinity recorded (pinned or an explicit warning).
        aff = meta.get("affinity") or {}
        self.assertIs(aff.get("enabled"), True)
        if aff.get("pinned"):
            self.assertEqual(aff.get("client_cpu"), 2)
            self.assertEqual(aff.get("server_cpu"), 6)
            # Actual affinity from a raw process JSON must agree with the pin.
            sample = self.run_dir / "raw" / "tls" / "rtt_0ms" / "x25519" / "timing.client.process.json"
            if sample.is_file():
                proc = support.read_json_strict(sample)
                self.assertEqual((proc.get("affinity") or {}).get("cpus"), "2")
        else:
            self.assertTrue(aff.get("warnings") or aff.get("note"),
                            "unpinned run must record why/affinity caveat")
        # Perf gracefully recorded.
        perf = meta.get("perf") or self.summary.get("perf") or {}
        self.assertIn("available", perf)

    # -- full-run coverage -------------------------------------------------
    def test_0ms_all_groups_ok_with_finite_slowdowns(self):
        self.assertEqual(len(self.benchmarked), EXPECTED_GROUPS,
                         f"expected {EXPECTED_GROUPS} benchmarked TLS groups, got {len(self.benchmarked)}")
        self.assertEqual(len(self.groups), EXPECTED_GROUPS,
                         "summary must list every benchmarked TLS group (no hidden groups)")
        missing = [g for g in self.benchmarked if g not in self.groups]
        self.assertEqual(missing, [])
        not_ok = [g for g in self.benchmarked if self.scenario(g, "rtt_0ms").get("status") != "ok"]
        self.assertEqual(not_ok, [], f"all 0ms groups must be ok (extra-RTT check inapplicable): {not_ok[:10]}")
        for group in self.benchmarked:
            with self.subTest(group=group):
                sc = self.scenario(group, "rtt_0ms")
                self.assertIsNone(sc.get("observed_rtts"),
                                  "0ms measured RTT < min_measured_rtt_ms: observed_rtts must be null")
                self.assertIs((sc.get("extra_rtt") or {}).get("applicable"), False)
                self.assertGreater(sc["client"]["n"], 0)
                self.assertEqual(sc["errors"]["total"], 0)
                if group != "x25519":
                    sd = self.slowdown(group, "rtt_0ms")
                    self.assertEqual(sd.get("status"), "ok",
                                     f"{group}: 0ms slowdown should be ok with all ratios computed")
                    for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                                "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                        self.assertIsNotNone(sd.get(key), f"{group}/rtt_0ms/{key} must be finite")
        base = self.slowdown("x25519", "rtt_0ms")
        self.assertEqual(base.get("status"), "ok")
        self.assertEqual(base.get("S_time"), 1.0)
        self.assertEqual(base.get("S_time_delta"), 0.0)

    def test_50ms_large_message_semantics_on_real_data(self):
        """68 one-RTT ok groups (finite core S_*) + 24 extra-RTT large_message groups (no finite S_*)."""
        ok50, lm50, other = [], [], []
        for group in self.benchmarked:
            sc = self.scenario(group, "rtt_50ms")
            status = sc.get("status")
            if status == "ok":
                ok50.append(group)
            elif status == "large_message":
                lm50.append(group)
            else:
                other.append((group, status))
        self.assertEqual(other, [], f"unexpected 50ms scenario statuses: {other[:10]}")
        self.assertEqual(len(ok50) + len(lm50), len(self.benchmarked))
        self.assertEqual(len(lm50), EXPECTED_50MS_LARGE,
                         f"expected {EXPECTED_50MS_LARGE} large_message groups at 50ms, got {len(lm50)}: {lm50}")
        self.assertEqual(len(ok50), EXPECTED_50MS_OK,
                         f"expected {EXPECTED_50MS_OK} ok groups at 50ms, got {len(ok50)}: {ok50}")

        flagged = {(e.get("group"), e.get("scenario")) for e in (self.tls.get("large_message") or [])}
        self.assertEqual(flagged, {(g, "rtt_50ms") for g in lm50},
                         "tls.large_message must list exactly the flagged 50ms groups (visible, not hidden)")

        for group in self.benchmarked:
            with self.subTest(group=group):
                sc = self.scenario(group, "rtt_50ms")
                observed = sc.get("observed_rtts")
                self.assertTrue(support.is_number(observed), f"{group}: 50ms observed_rtts must be recorded")
                extra = sc.get("extra_rtt") or {}
                self.assertIs(extra.get("applicable"), True)
                support.assert_close(self, extra.get("observed_rtts"), observed)
                support.assert_close(self, extra.get("threshold_rtt_multiple"), 1.5)
                support.assert_close(self, extra.get("min_measured_rtt_ms"), 5.0)
                self.assertEqual(extra.get("rtt_source"), "rtt_actual.mean_ms")
                self.assertGreater(extra.get("measured_rtt_ms", 0), 5.0)
                # observed_rtts must equal median(client handshake) / measured RTT (independent check from raw).
                ref = reference.tls_group_metrics(self.run_dir, "rtt_50ms", group,
                                                  profile=self.metadata.get("profile"),
                                                  run_id=self.metadata.get("run_id"))
                measured_rtt = float(extra["measured_rtt_ms"])
                expected_obs = ref["client"]["duration"]["median"] / (measured_rtt * 1_000_000.0)
                support.assert_close(self, observed, expected_obs, rel=1e-6, abs_tol=1e-6,
                                     msg=f"{group}: observed_rtts vs independent raw recomputation")
                sd = self.slowdown(group, "rtt_50ms")
                if sc["status"] == "large_message":
                    self.assertGreater(observed, 1.5, f"{group}: flagged although observed_rtts <= 1.5")
                    self.assertEqual(sc.get("classification"), "large_message")
                    self.assertEqual((self.groups[group] or {}).get("status"), "large_message")
                    self.assertIsNone(sc.get("failure_reason"),
                                      "large_message is not a handshake failure; failure_reason must stay null")
                    self.assertEqual(sc["errors"]["total"], 0,
                                     "large_message handshakes completed (no HRR/failed attempts)")
                    self.assertGreater(sc["client"]["n"], 0, "stats retained for large_message")
                    self.assertEqual(sd.get("status"), "large_message")
                    for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                                "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                        self.assertIsNone(sd.get(key),
                                          f"{group}/rtt_50ms/{key}: large_message must have no finite S_*")
                    self.assertIn("large_message", str(sd.get("note") or "").lower())
                    self.assertIn("observed_rtts", str(sd.get("note") or "").lower())
                else:
                    self.assertLessEqual(observed, 1.5,
                                         f"{group}: ok group has observed_rtts > 1.5; should be large_message")
                    self.assertIn(sc.get("classification"), (None, "ok"))
                    self.assertEqual(sd.get("status"), "ok",
                                     "1-RTT 50ms group keeps status=ok (S_mem_heap null is noted)")
                    for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server", "S_bytes"):
                        self.assertIsNotNone(sd.get(key), f"{group}/rtt_50ms/{key} must be finite")
                    self.assertIsNone(sd.get("S_mem_heap"),
                                      "no 50ms heap probe: S_mem_heap must be null")
                    self.assertIn("S_mem_heap", str(sd.get("note") or ""))
        # Baseline must never be flagged (it defines the single-RTT reference).
        self.assertIn("x25519", ok50, "x25519 baseline must be a 1-RTT ok group at 50ms")
        self.assertIn("P-256", ok50, "P-256 baseline must be a 1-RTT ok group at 50ms")
        base50 = self.slowdown("x25519", "rtt_50ms")
        self.assertEqual(base50.get("status"), "ok")
        self.assertEqual(base50.get("S_time"), 1.0)

    def test_slowdowns_csv_matches_large_message_semantics(self):
        rows = self.csv_rows("slowdowns.csv")
        with open(self.run_dir / "slowdowns.csv", newline="", encoding="utf-8") as fh:
            header = tuple(csv.DictReader(fh).fieldnames or ())
        self.assertEqual(header, ("scenario", "group", "algorithm", "family", "category",
                                  "baseline_group", "S_time", "S_time_delta", "S_cpu_client",
                                  "S_cpu_server", "S_bytes", "S_mem_peak_rss", "S_mem_heap",
                                  "status", "note"))
        by_key = {(r["scenario"], r["group"]): r for r in rows}
        for group in self.benchmarked:
            row0 = by_key.get(("rtt_0ms", group))
            self.assertIsNotNone(row0, f"slowdowns.csv missing rtt_0ms/{group}")
            self.assertEqual(row0["status"], "ok")
            for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server", "S_bytes",
                        "S_mem_peak_rss", "S_mem_heap"):
                self.assertNotEqual(row0[key], "", f"rtt_0ms/{group}/{key} should be finite")
            row50 = by_key.get(("rtt_50ms", group))
            self.assertIsNotNone(row50, f"slowdowns.csv missing rtt_50ms/{group}")
            status = self.scenario(group, "rtt_50ms").get("status")
            self.assertEqual(row50["status"], status, f"rtt_50ms/{group}: CSV status vs summary")
            if status == "large_message":
                for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                            "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                    self.assertEqual(row50[key], "", f"large_message rtt_50ms/{group}/{key} must be empty")
                self.assertIn("large_message", row50["note"].lower())
            elif status == "ok":
                for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server", "S_bytes"):
                    self.assertNotEqual(row50[key], "", f"rtt_50ms/{group}/{key} should be finite")
                self.assertEqual(row50["S_mem_heap"], "", "S_mem_heap must be empty at 50ms")
                self.assertIn("S_mem_heap", row50["note"])
        # Consistency between slowdowns.csv and summary.json for every finite cell.
        for (scenario, group), row in by_key.items():
            sd = self.slowdown(group, scenario)
            for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                        "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                if row[key] == "":
                    self.assertIsNone(sd.get(key), f"{scenario}/{group}/{key}: CSV empty but summary finite")
                else:
                    support.assert_close(self, float(row[key]), sd.get(key), rel=1e-9,
                                         msg=f"{scenario}/{group}/{key}: CSV vs summary")

    def test_summary_csv_observed_rtts_and_timing_rows(self):
        rows = self.csv_rows("summary.csv")
        with open(self.run_dir / "summary.csv", newline="", encoding="utf-8") as fh:
            header = tuple(csv.DictReader(fh).fieldnames or ())
        self.assertEqual(header, ("benchmark", "scenario", "group", "algorithm", "family", "category",
                                  "role", "operation", "phase", "n", "median", "p95", "p99",
                                  "min", "max", "mean", "unit", "status", "source_file"))
        obs = [r for r in rows if r["benchmark"] == "tls" and r["operation"] == "tls_observed_rtts"]
        self.assertEqual(len(obs), EXPECTED_GROUPS,
                         f"expected one tls_observed_rtts row per benchmarked group at 50ms, got {len(obs)}")
        self.assertTrue(all(r["scenario"] == "rtt_50ms" for r in obs),
                        "observed_rtts rows must only exist for the measured-RTT (50ms) scenario")
        self.assertTrue(all(r["unit"] == "rtt_multiple" for r in obs))
        obs_by_group = {r["group"]: r for r in obs}
        for group in self.benchmarked:
            with self.subTest(group=group):
                row = obs_by_group.get(group)
                self.assertIsNotNone(row, f"missing tls_observed_rtts row for {group}")
                sc = self.scenario(group, "rtt_50ms")
                support.assert_close(self, float(row["median"]), sc.get("observed_rtts"), rel=1e-9)
                self.assertEqual(row["status"], sc.get("status"))
                self.assertEqual(row["n"], str(sc["client"]["n"]))
        # Timing rows carry the scenario status (large_message for flagged) and retain stats.
        timing = {(r["scenario"], r["group"], r["role"]): r for r in rows
                  if r["benchmark"] == "tls" and r["operation"] == "tls_handshake"}
        for group in self.benchmarked:
            for role in ("client", "server"):
                row0 = timing.get(("rtt_0ms", group, role))
                self.assertIsNotNone(row0, f"summary.csv missing rtt_0ms/{group}/{role}")
                self.assertEqual(row0["status"], "ok")
                self.assertNotEqual(row0["median"], "")
                row50 = timing.get(("rtt_50ms", group, role))
                self.assertIsNotNone(row50, f"summary.csv missing rtt_50ms/{group}/{role}")
                self.assertIn(row50["status"], ("ok", "large_message"))
                self.assertNotEqual(row50["median"], "", "timing median must be retained for large_message rows")

    # -- KEM / memory / report / manifest -----------------------------------
    def test_kem_section_complete(self):
        kem = (self.summary.get("kem") or {}).get("algorithms") or {}
        self.assertEqual(len(kem), EXPECTED_KEMS, "summary must list all inventory KEM algorithms")
        self.assertEqual(len(self.algorithms), EXPECTED_KEMS,
                         f"expected all {EXPECTED_KEMS} algorithms benchmarked in the full run, got {len(self.algorithms)}")
        not_ok = [a for a in self.algorithms if (kem.get(a) or {}).get("status") != "ok"]
        self.assertEqual(not_ok, [], f"selected KEM algorithms not ok: {not_ok[:10]}")
        mceliece = kem.get("Classic-McEliece-348864") or {}
        self.assertEqual(mceliece.get("status"), "ok")
        self.assertEqual(mceliece.get("family"), "code")
        self.assertEqual((mceliece.get("tls_groups") or []), [],
                         "Classic-McEliece-348864 must not map to a TLS group")
        for alg in ("Kyber768", "HQC-128", "BIKE-L1"):
            node = kem.get(alg) or {}
            with self.subTest(alg=alg):
                self.assertEqual(node.get("status"), "ok")
                val = node.get("validation") or {}
                self.assertIs(val.get("self_test_ok"), True)
                self.assertGreater(val.get("measured_samples_verified", 0), 0)
                self.assertEqual(val.get("failed_samples"), 0)
                for op in ("keygen", "encaps", "decaps"):
                    ops = (node.get("operations") or {}).get(op) or {}
                    self.assertGreater(ops.get("n", 0), 0, f"{alg}/{op}: n")
                    self.assertIsNotNone(ops.get("median_ns"), f"{alg}/{op}: median")
                    self.assertEqual(ops.get("unit"), "ns")
                mem = node.get("memory") or {}
                self.assertIs((mem.get("process") or {}).get("valid"), True)
                for op in ("keygen", "encaps", "decaps"):
                    mops = (mem.get("operations") or {}).get(op) or {}
                    self.assertGreater(mops.get("n", 0), 0, f"{alg}/{op}: memory n")
                    self.assertIsNotNone(mops.get("heap_peak_delta_bytes"))
        # Excluded families are recorded (SIKE/Rainbow/signatures), not silently dropped.
        excluded = (self.summary.get("kem") or {}).get("excluded") or []
        self.assertTrue(any("SIKE" in str(e.get("name")) for e in excluded))
        self.assertTrue(any("Rainbow" in str(e.get("name")) for e in excluded))

    def test_memory_section_and_report(self):
        mem = self.summary.get("memory") or {}
        self.assertTrue(mem, "summary.memory missing")
        tls_mem = mem.get("tls") or {}
        self.assertGreaterEqual(len(tls_mem), EXPECTED_GROUPS)
        for group in ("x25519", "kyber768", "hqc128", "p384_kyber768", "kyber512"):
            node = tls_mem.get(group) or {}
            self.assertIn("server", node)
            self.assertIn("client", node)
            self.assertIn("single_handshake", node)
            self.assertIsNotNone(node.get("single_handshake"), f"{group}: heap probe missing")
        # Report content.
        report = (self.run_dir / "report.md").read_text(encoding="utf-8")
        low = report.lower()
        self.assertIn("not formal", low)
        self.assertIn("development-validation", low)
        self.assertIn("wsl2", low)
        self.assertIn(support.DEFAULT_PROFILE, report)
        for token in ("x25519", "kyber768", "hqc128", "p384_kyber768", "Kyber768", "HQC-128",
                      "S_time", "S_time_delta", "S_bytes", "S_mem_heap", "large_message", "observed_rtts"):
            self.assertIn(token.lower(), low, f"report.md missing {token!r}")
        self.assertIsNone(re.search(r"\b(nan|NaN|-inf)\b", report), "report must not contain NaN/inf")
        self.assertIsNone(re.search(r"\bNone\b", report), "report must not contain 'None' placeholders")
        # Observed RTT actuals appear (measured, not assumed).
        rtt50 = ((self.metadata.get("scenarios") or {}).get("rtt_50ms") or {}).get("rtt_actual") or {}
        mean50 = rtt50.get("mean_ms")
        self.assertIsNotNone(mean50)
        candidates = {f"{float(mean50):.1f}", f"{float(mean50):.2f}", f"{float(mean50):.3f}"}
        self.assertTrue(any(c in report for c in candidates),
                        f"report should show the measured 50ms RTT mean {mean50} (one of {sorted(candidates)})")

    def test_manifest_covers_raw_and_hashes_match(self):
        manifest = support.read_json_strict(self.run_dir / "manifest.json")
        entries = {e["path"]: e for e in (manifest.get("files") or []) if isinstance(e, dict) and "path" in e}
        raw_files = sorted(str(p.relative_to(self.run_dir)).replace("\\", "/")
                           for p in (self.run_dir / "raw").rglob("*") if p.is_file())
        self.assertGreater(len(raw_files), 500, "full run should have many raw files")
        missing = [rel for rel in raw_files if rel not in entries]
        self.assertEqual(missing, [], f"raw files missing from manifest: {missing[:10]}")
        # Verify a sample of hashes (all raw hashing would dominate runtime).
        sample = [rel for rel in raw_files if rel.endswith(("timing.client.jsonl", "timing.jsonl"))][:8]
        for rel in sample:
            self.assertEqual(entries[rel].get("sha256"), support.sha256_file(self.run_dir / rel),
                             f"manifest hash mismatch for {rel}")
        self.assertEqual(manifest.get("run_id"), self.metadata.get("run_id"))
        self.assertEqual(manifest.get("data_class"), "development-validation")

    def test_verify_run_script_passes(self):
        script = support.REPO_ROOT / "scripts" / "verify_run.py"
        if not script.is_file():
            self.skipTest("scripts/verify_run.py not present")
        proc = subprocess.run(
            [sys.executable, str(script), str(self.run_dir)],
            cwd=str(support.REPO_ROOT), env=support.clean_env(),
            capture_output=True, text=True, errors="replace", timeout=240,
        )
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        self.assertEqual(proc.returncode, 0,
                         f"verify_run.py failed on delivered run ({proc.returncode})\n{out[-4000:]}")
        low = out.lower()
        self.assertTrue("pass" in low, f"verify_run.py output did not report PASS:\n{out[-1500:]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
