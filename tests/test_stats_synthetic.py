"""Synthetic statistics / slowdown / report tests on tests/fixtures/synthetic_run.

The fixture is hand-written synthetic data (NOT benchmark results).  Expected
values below are derived independently from the known fixture arrays, using the
R7 quantile formula and the slowdown formulas in DESIGN_SPEC section 5.4.
"""

from __future__ import annotations

import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import support
import reference

# ---------------------------------------------------------------------------
# Known fixture values (see tests/fixtures/generate.py)
# ---------------------------------------------------------------------------
# x25519 rtt_0ms measured client durations (ns): 1.0M .. 1.9M step 0.1M (n=10)
X25519_0 = {
    "client": {"n": 10, "median_ns": 1_450_000, "p95_ns": 1_855_000, "p99_ns": 1_891_000,
               "min_ns": 1_000_000, "max_ns": 1_900_000, "mean_ns": 1_450_000},
    "server": {"n": 10, "median_ns": 1_350_000, "p95_ns": 1_755_000, "p99_ns": 1_791_000,
               "min_ns": 900_000, "max_ns": 1_800_000, "mean_ns": 1_350_000},
    "cpu_median_ns": 525_000, "server_cpu_median_ns": 625_000, "tcp_median_ns": 54_500,
    "wire_median": 2_450, "clienthello_median": 190, "message_median": 2_250,
}
# kyber768 rtt_0ms: 5 measured (3.6M..4.4M step 0.2M) + 7 invalid attempts (huge values).
KYBER768_0 = {
    "client": {"n": 5, "median_ns": 4_000_000, "p95_ns": 4_360_000, "p99_ns": 4_392_000,
               "min_ns": 3_600_000, "max_ns": 4_400_000, "mean_ns": 4_000_000},
    "server": {"n": 5, "median_ns": 3_900_000, "p95_ns": 4_260_000, "p99_ns": 4_292_000,
               "min_ns": 3_500_000, "max_ns": 4_300_000, "mean_ns": 3_900_000},
    "cpu_median_ns": 2_400_000, "server_cpu_median_ns": 3_400_000, "tcp_median_ns": 61_000,
    "wire_median": 4_000, "clienthello_median": 1_260, "message_median": 3_700,
}
HQC128_0 = {
    "client": {"n": 4, "median_ns": 5_300_000, "p95_ns": 5_570_000, "p99_ns": 5_594_000,
               "min_ns": 5_000_000, "max_ns": 5_600_000, "mean_ns": 5_300_000},
    "cpu_median_ns": 3_150_000, "server_cpu_median_ns": 4_150_000, "tcp_median_ns": 70_750,
    "wire_median": 6_150, "clienthello_median": 2_400, "message_median": 5_850,
}
P384_0 = {
    "client": {"n": 4, "median_ns": 4_500_000, "p95_ns": 4_770_000, "p99_ns": 4_794_000,
               "min_ns": 4_200_000, "max_ns": 4_800_000, "mean_ns": 4_500_000},
    "cpu_median_ns": 2_550_000, "server_cpu_median_ns": 3_650_000, "tcp_median_ns": 66_500,
    "wire_median": 4_450, "clienthello_median": 1_450, "message_median": 4_150,
}
# rtt_50ms measured medians: x25519 [51.0,51.5,52.0,52.5] -> 51.75M;
# kyber768 [53.0,53.4,53.8,54.2] -> 53.6M; hqc128 [55.0,55.4,55.8,56.2] -> 55.6M;
# p384_kyber768 [54.0,54.4,54.8,55.2] -> 54.6M.
X25519_50_MEDIAN = 51_750_000
KYBER768_50_MEDIAN = 53_600_000
HQC128_50_MEDIAN = 55_600_000
P384_50_MEDIAN = 54_600_000


def _close(tc, actual, expected, msg=""):
    support.assert_close(tc, actual, expected, rel=1e-9, abs_tol=1e-9, msg=msg)


class _SyntheticBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            support.ensure_python_path()
            from pqbench.analysis import analyze_run
            from pqbench import stats, schema
            cls.analyze_run = staticmethod(analyze_run)
            cls.stats = stats
            cls.schema = schema
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"pqbench analysis layer not importable yet: {type(exc).__name__}: {exc}") from exc
        if not support.SYNTHETIC_RUN.is_dir():
            raise unittest.SkipTest(f"synthetic fixture missing: {support.SYNTHETIC_RUN}")
        cls._tmp = tempfile.TemporaryDirectory(prefix="pqbench-synth-")
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.base = Path(cls._tmp.name) / "base_run"
        support.copy_fixture(cls.base)
        cls.summary = cls.analyze_run(cls.base, make_figures=True)
        cls.warnings = " ".join(str(w) for w in (cls.summary.get("warnings") or []))

    def new_run(self, name="run"):
        dest = Path(self._tmp.name) / name
        support.copy_fixture(dest)
        return dest

    def analyze(self, run_dir, *, figures=False):
        return self.analyze_run(run_dir, make_figures=figures)

    def tls_scenario(self, summary, group, scenario):
        return summary["tls"]["groups"][group]["scenarios"][scenario]

    def slowdown(self, summary, group, scenario):
        return summary["tls"]["groups"][group]["slowdowns"][scenario]


class StatsModuleUnit(_SyntheticBase):
    """Direct unit tests of the R7 / safe-ratio primitives in pqbench.stats."""

    def test_r7_known_values(self):
        q = self.stats.quantile_r7
        self.assertEqual(q([1, 2, 3, 4], 0.5), 2.5)
        support.assert_close(self, q([1, 2, 3, 4], 0.95), 3.85)   # h = 3*0.95 = 2.85 -> 3 + 0.85*(4-3)
        support.assert_close(self, q([1, 2, 3, 4], 0.99), 3.97)
        self.assertEqual(q([1, 2, 3, 4], 0.0), 1.0)
        self.assertEqual(q([1, 2, 3, 4], 1.0), 4.0)
        self.assertEqual(q([5], 0.95), 5.0)
        self.assertIsNone(q([], 0.5))
        self.assertIsNone(q([None, float("nan"), "x"], 0.5))
        # R7 on 10 known values (identical to the x25519 fixture array).
        xs = [1_000_000 + i * 100_000 for i in range(10)]
        support.assert_close(self, q(xs, 0.5), 1_450_000)
        support.assert_close(self, q(xs, 0.95), 1_855_000)
        support.assert_close(self, q(xs, 0.99), 1_891_000)
        with self.assertRaises(ValueError):
            q([1, 2, 3], 1.5)
        with self.assertRaises(ValueError):
            q([1, 2, 3], -0.1)

    def test_r7_matches_independent_implementation(self):
        for values in ([3, 1, 4, 1, 5, 9, 2, 6], [10, 20, 30], [7], [2, 2, 2, 2]):
            for p in (0.0, 0.25, 0.5, 0.9, 0.95, 0.99, 1.0):
                with self.subTest(values=values, p=p):
                    _close(self, self.stats.quantile_r7(values, p), support.r7(values, p))

    def test_summarize_and_empty(self):
        out = self.stats.summarize([10, 20, 30, 40], unit="ns")
        self.assertEqual(out["n"], 4)
        self.assertEqual(out["median_ns"], 25.0)
        self.assertEqual(out["min_ns"], 10)
        self.assertEqual(out["max_ns"], 40)
        self.assertEqual(out["mean_ns"], 25.0)
        self.assertEqual(out["unit"], "ns")
        empty = self.stats.summarize([], unit="ns")
        self.assertEqual(empty["n"], 0)
        for key in ("median_ns", "p95_ns", "p99_ns", "min_ns", "max_ns", "mean_ns"):
            self.assertIsNone(empty[key], f"empty stats must be null, not 0: {key}")

    def test_safe_ratio_never_fabricates(self):
        self.assertEqual(self.stats.safe_ratio(10, 2), 5.0)
        self.assertIsNone(self.stats.safe_ratio(10, 0))
        self.assertIsNone(self.stats.safe_ratio(None, 2))
        self.assertIsNone(self.stats.safe_ratio(10, None))
        self.assertIsNone(self.stats.safe_ratio(float("nan"), 2))
        self.assertEqual(self.stats.safe_delta_ratio(15, 10), 0.5)
        self.assertIsNone(self.stats.safe_delta_ratio(15, 0))


class KEMSynthStats(_SyntheticBase):
    def test_kyber768_exact_stats_validation_and_warmup_exclusion(self):
        alg = self.summary["kem"]["algorithms"]["Kyber768"]
        self.assertEqual(alg["status"], "ok")
        self.assertEqual(alg["family"], "lattice")
        self.assertEqual(alg["category"], "pure_pq")
        val = alg["validation"]
        self.assertIs(val["self_test_ok"], True)
        self.assertEqual(val["measured_samples_verified"], 12)   # 5 + 4 + 3
        self.assertEqual(val["warmup_samples_verified"], 3)      # 1 per op
        self.assertEqual(val["samples_verified"], 15)
        self.assertEqual(val["failed_samples"], 0)
        self.assertEqual(val["sizes"], {"public_key_bytes": 1184, "secret_key_bytes": 2400,
                                        "ciphertext_bytes": 1088, "shared_secret_bytes": 32})
        expected = {
            "keygen": {"n": 5, "median_ns": 120_000, "p95_ns": 138_000, "p99_ns": 139_600,
                       "min_ns": 100_000, "max_ns": 140_000, "mean_ns": 120_000},
            "encaps": {"n": 4, "median_ns": 35_000, "p95_ns": 48_500, "p99_ns": 49_700,
                       "min_ns": 20_000, "max_ns": 50_000, "mean_ns": 35_000},
            "decaps": {"n": 3, "median_ns": 70_000, "p95_ns": 79_000, "p99_ns": 79_800,
                       "min_ns": 60_000, "max_ns": 80_000, "mean_ns": 70_000},
        }
        for op, exp in expected.items():
            got = alg["operations"][op]
            for key, value in exp.items():
                _close(self, got.get(key), value, msg=f"Kyber768/{op}/{key}: expected {value}, got {got.get(key)}")
            # Warmup records carry 9,999,999 ns; if included, n and mean would differ.
            self.assertEqual(got["n"], exp["n"])
            self.assertLess(got["mean_ns"], 1_000_000, f"{op}: warmup values must not leak into the mean")

    def test_hqc128_exact_stats(self):
        alg = self.summary["kem"]["algorithms"]["HQC-128"]
        self.assertEqual(alg["status"], "ok")
        self.assertEqual(alg["family"], "code")
        self.assertEqual(alg["category"], "pure_pq")
        val = alg["validation"]
        self.assertEqual(val["measured_samples_verified"], 9)
        self.assertEqual(val["warmup_samples_verified"], 6)   # 2 per op
        self.assertEqual(val["samples_verified"], 15)
        self.assertEqual(val["sizes"], {"public_key_bytes": 2249, "secret_key_bytes": 2289,
                                        "ciphertext_bytes": 4481, "shared_secret_bytes": 64})
        expected = {
            "keygen": {"n": 3, "median_ns": 400_000, "p95_ns": 490_000, "p99_ns": 498_000,
                       "min_ns": 300_000, "max_ns": 500_000, "mean_ns": 400_000},
            "encaps": {"n": 3, "median_ns": 70_000, "p95_ns": 79_000, "p99_ns": 79_800,
                       "min_ns": 60_000, "max_ns": 80_000, "mean_ns": 70_000},
            "decaps": {"n": 3, "median_ns": 220_000, "p95_ns": 238_000, "p99_ns": 239_600,
                       "min_ns": 200_000, "max_ns": 240_000, "mean_ns": 220_000},
        }
        for op, exp in expected.items():
            got = alg["operations"][op]
            for key, value in exp.items():
                _close(self, got.get(key), value, msg=f"HQC-128/{op}/{key}")

    def test_kem_memory_process_and_probe_aggregation(self):
        alg = self.summary["kem"]["algorithms"]["Kyber768"]
        mem = alg["memory"]
        proc = mem["process"]
        self.assertEqual(proc["rss_baseline_kib"], 8000)
        self.assertEqual(proc["rss_peak_kib"], 12000)
        self.assertEqual(proc["rss_end_kib"], 9000)
        self.assertEqual(proc["rss_delta_peak_kib"], 4000)
        self.assertEqual(proc["rss_delta_end_kib"], 1000)
        self.assertIs(proc["valid"], True)
        self.assertIn("timing.process.json", str(proc.get("source_file") or ""))
        expected_heap = {
            "keygen": {"heap_peak_delta_bytes": 500_000, "heap_alloc_count": 42, "n": 1},
            "encaps": {"heap_peak_delta_bytes": 1_200, "heap_alloc_count": 7, "n": 1},
            "decaps": {"heap_peak_delta_bytes": 400_000, "heap_alloc_count": 31, "n": 1},
        }
        for op, exp in expected_heap.items():
            got = mem["operations"][op]
            for key, value in exp.items():
                _close(self, got.get(key), value, msg=f"Kyber768 memory/{op}/{key}")
            self.assertEqual(got["n"], 1, "memory probe warmup record must be excluded")
            self.assertNotEqual(got["heap_peak_delta_bytes"], 9_999_999,
                                "warmup heap probe value (9,999,999) must not be included")
        hqc = self.summary["kem"]["algorithms"]["HQC-128"]["memory"]
        self.assertEqual(hqc["process"]["rss_baseline_kib"], 8500)
        self.assertEqual(hqc["process"]["rss_peak_kib"], 13000)
        _close(self, hqc["operations"]["keygen"]["heap_peak_delta_bytes"], 600_000)
        _close(self, hqc["operations"]["encaps"]["heap_peak_delta_bytes"], 2_500)
        _close(self, hqc["operations"]["decaps"]["heap_peak_delta_bytes"], 450_000)


class TLSSynthStats(_SyntheticBase):
    def _assert_timing(self, group, scenario, expected, *, cpu=None, tcp=None, bytes_=None,
                       records=None, errors=None):
        sc = self.tls_scenario(self.summary, group, scenario)
        self.assertIn("client", sc, f"{group}/{scenario}: no client stats")
        self.assertEqual(sc["status"], "ok", f"{group}/{scenario} status")
        client = sc["client"]
        for key, value in expected["client"].items():
            _close(self, client.get(key), value, msg=f"{group}/{scenario} client/{key}")
        if expected.get("server"):
            for key, value in expected["server"].items():
                _close(self, sc["server"].get(key), value, msg=f"{group}/{scenario} server/{key}")
        if cpu is not None:
            _close(self, client.get("cpu_median_ns"), cpu.get("client"), msg=f"{group}/{scenario} client cpu")
            _close(self, client.get("server_cpu_median_ns"), cpu.get("server"), msg=f"{group}/{scenario} server cpu")
        if tcp is not None:
            _close(self, client.get("tcp_connect_median_ns"), tcp, msg=f"{group}/{scenario} tcp")
        if bytes_ is not None:
            b = sc["bytes"]
            self.assertEqual(b.get("scope"), "wire", f"{group}/{scenario} bytes scope")
            _close(self, b.get("handshake_wire_bytes_median"), bytes_["wire"])
            _close(self, b.get("clienthello_bytes_median"), bytes_["clienthello"])
            _close(self, b.get("handshake_message_bytes_median"), bytes_["message"])
        if records is not None:
            self.assertEqual(sc.get("records"), records, f"{group}/{scenario} records")
        if errors is not None:
            self.assertEqual(sc.get("errors"), errors, f"{group}/{scenario} errors")
        return sc

    def test_x25519_baseline_stats_exact(self):
        exp = X25519_0
        sc = self._assert_timing(
            "x25519", "rtt_0ms",
            {"client": exp["client"], "server": exp["server"]},
            cpu={"client": exp["cpu_median_ns"], "server": exp["server_cpu_median_ns"]},
            tcp=exp["tcp_median_ns"],
            bytes_={"wire": exp["wire_median"], "clienthello": exp["clienthello_median"],
                    "message": exp["message_median"]},
            records={"client": 12, "server": 12, "warmup": 2, "measured": 10},
            errors={"total": 0, "failed": 0, "hrr": 0, "resumed": 0, "wrong_group": 0,
                    "wrong_version": 0, "timeout": 0, "other": 0},
        )
        # Warmup records carry huge durations/bytes; n=10 and the exact stats prove exclusion.
        self.assertLess(sc["client"]["mean_ns"], 2_000_000)
        self.assertLess(sc["bytes"]["handshake_wire_bytes_median"], 10_000)

    def test_kyber768_stats_and_invalid_attempts_excluded(self):
        exp = KYBER768_0
        sc = self._assert_timing(
            "kyber768", "rtt_0ms",
            {"client": exp["client"], "server": exp["server"]},
            cpu={"client": exp["cpu_median_ns"], "server": exp["server_cpu_median_ns"]},
            tcp=exp["tcp_median_ns"],
            bytes_={"wire": exp["wire_median"], "clienthello": exp["clienthello_median"],
                    "message": exp["message_median"]},
            records={"client": 13, "server": 12, "warmup": 1, "measured": 5},
            errors={"total": 7, "failed": 1, "hrr": 1, "resumed": 1, "wrong_group": 1,
                    "wrong_version": 1, "timeout": 1, "other": 1},
        )
        # The 7 crafted invalid attempts carry 777,000,000 ns / 999,999 wire bytes:
        # if any leaked into the stats, max/mean/median would explode.
        self.assertLess(sc["client"]["max_ns"], 5_000_000, "invalid attempts must be excluded from timing")
        self.assertLess(sc["client"]["mean_ns"], 5_000_000)
        self.assertLess(sc["bytes"]["handshake_wire_bytes_median"], 5_000, "invalid attempts must not affect bytes")

    def test_hqc128_and_p384_kyber768_stats(self):
        hqc = HQC128_0
        self._assert_timing(
            "hqc128", "rtt_0ms",
            {"client": hqc["client"]},
            cpu={"client": hqc["cpu_median_ns"], "server": hqc["server_cpu_median_ns"]},
            tcp=hqc["tcp_median_ns"],
            bytes_={"wire": hqc["wire_median"], "clienthello": hqc["clienthello_median"],
                    "message": hqc["message_median"]},
            records={"client": 5, "server": 5, "warmup": 1, "measured": 4},
            errors={"total": 0, "failed": 0, "hrr": 0, "resumed": 0, "wrong_group": 0,
                    "wrong_version": 0, "timeout": 0, "other": 0},
        )
        p384 = P384_0
        sc = self._assert_timing(
            "p384_kyber768", "rtt_0ms",
            {"client": p384["client"]},
            cpu={"client": p384["cpu_median_ns"], "server": p384["server_cpu_median_ns"]},
            tcp=p384["tcp_median_ns"],
            bytes_={"wire": p384["wire_median"], "clienthello": p384["clienthello_median"],
                    "message": p384["message_median"]},
        )
        node = self.summary["tls"]["groups"]["p384_kyber768"]
        self.assertEqual(node.get("family"), "lattice")
        self.assertEqual(node.get("category"), "hybrid")
        self.assertEqual(node.get("classical_component"), "P-384")

    def test_rtt_50ms_scenario_stats_and_isolation(self):
        # x25519 50ms: median 51.75 ms -> S_time denominators come from the 50ms baseline.
        sc = self._assert_timing(
            "x25519", "rtt_50ms",
            {"client": {"n": 4, "median_ns": X25519_50_MEDIAN, "p95_ns": 52_425_000,
                        "p99_ns": 52_485_000, "min_ns": 51_000_000, "max_ns": 52_500_000,
                        "mean_ns": X25519_50_MEDIAN}},
            cpu={"client": 430_000, "server": 530_000},
            tcp=50_350_000,
            bytes_={"wire": 2_150, "clienthello": 190, "message": 1_950},
            records={"client": 5, "server": 5, "warmup": 1, "measured": 4},
            errors={"total": 0, "failed": 0, "hrr": 0, "resumed": 0, "wrong_group": 0,
                    "wrong_version": 0, "timeout": 0, "other": 0},
        )
        # 0ms and 50ms data live in separate scenario blocks and are never mixed.
        zero = self.tls_scenario(self.summary, "x25519", "rtt_0ms")
        self.assertEqual(zero["client"]["median_ns"], 1_450_000)
        self.assertEqual(sc["client"]["median_ns"], X25519_50_MEDIAN)
        self.assertEqual(self.tls_scenario(self.summary, "kyber768", "rtt_50ms")["client"]["median_ns"],
                         KYBER768_50_MEDIAN)
        self.assertEqual(self.tls_scenario(self.summary, "hqc128", "rtt_50ms")["client"]["median_ns"],
                         HQC128_50_MEDIAN)
        self.assertEqual(self.tls_scenario(self.summary, "p384_kyber768", "rtt_50ms")["client"]["median_ns"],
                         P384_50_MEDIAN)
        # Extra-RTT classification: all fixture 50 ms medians are < 1.5 x 50.08 ms,
        # so none of them is a large_message; observed_rtts is recorded for audit,
        # and is null (inapplicable) at 0 ms.
        rtt_ms = 50.08
        for group, median in (("x25519", X25519_50_MEDIAN), ("kyber768", KYBER768_50_MEDIAN),
                              ("hqc128", HQC128_50_MEDIAN), ("p384_kyber768", P384_50_MEDIAN)):
            sc50 = self.tls_scenario(self.summary, group, "rtt_50ms")
            self.assertEqual(sc50["status"], "ok")
            self.assertIn(sc50.get("classification"), (None, "ok"),
                          f"{group}: 1-RTT 50 ms handshake must not be classified large_message")
            support.assert_close(self, sc50.get("observed_rtts"), median / (rtt_ms * 1_000_000.0),
                                 msg=f"{group}: observed_rtts = median / measured RTT")
            self.assertLess(sc50["observed_rtts"], 1.5)
            extra = sc50.get("extra_rtt") or {}
            self.assertIs(extra.get("applicable"), True)
            support.assert_close(self, extra.get("observed_rtts"), median / (rtt_ms * 1_000_000.0))
            support.assert_close(self, extra.get("threshold_rtt_multiple"), 1.5)
            support.assert_close(self, extra.get("min_measured_rtt_ms"), 5.0)
            support.assert_close(self, extra.get("measured_rtt_ms"), rtt_ms)
            # `extra_rtt.classification` carries the configured label ("large_message");
            # the scenario's own `classification` is null when the group is not flagged.
            self.assertEqual(extra.get("classification"), "large_message")
            self.assertEqual(sc50.get("classification"), "ok",
                             "1-RTT scenario classification is 'ok' (not large_message)")
            sc0 = self.tls_scenario(self.summary, group, "rtt_0ms")
            self.assertEqual(sc0["status"], "ok")
            self.assertIsNone(sc0.get("observed_rtts"),
                              "0 ms measured RTT is below min_measured_rtt_ms: classification inapplicable")
            self.assertIs((sc0.get("extra_rtt") or {}).get("applicable"), False)

    def test_failed_group_is_null_and_skipped_group_not_failed(self):
        node = self.summary["tls"]["groups"]["kyber512"]
        self.assertEqual(node["status"], "failed")
        self.assertTrue(node.get("failure_reason"))
        sc = self.tls_scenario(self.summary, "kyber512", "rtt_0ms")
        self.assertEqual(sc["status"], "failed")
        self.assertEqual(sc["errors"]["total"], 2)
        self.assertEqual(sc["errors"]["failed"], 2)
        self.assertIsNone(sc.get("client"))
        for key, value in (node.get("slowdowns") or {}).items():
            if not isinstance(value, dict):
                continue
            for s_key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                          "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                self.assertIsNone(value.get(s_key), f"failed group {key}/{s_key} must be null")
            self.assertEqual(value.get("status"), "failed", f"failed group {key} status")
        # P-256 is a configured baseline that was not selected in this run: skipped, not failed.
        p256 = self.summary["tls"]["groups"]["P-256"]
        self.assertEqual(p256["status"], "skipped")
        self.assertIn("not selected", str(p256.get("failure_reason") or "").lower())
        for key, value in (p256.get("slowdowns") or {}).items():
            if isinstance(value, dict):
                self.assertEqual(value.get("status"), "not_computed")
                self.assertIsNone(value.get("S_time"))
        # A skipped unselected group must not be reported as a missing heap probe.
        self.assertNotIn("P-256", self.warnings)
        self.assertIn("kyber512", self.warnings)

    def test_failures_list_contains_crafted_and_skipped(self):
        failures = self.summary["tls"]["failures"]
        self.assertTrue(failures)
        crafted = [f for f in failures if f.get("group") == "kyber768" and f.get("connection_index") is not None]
        cats = sorted(f.get("category") for f in crafted)
        self.assertEqual(cats, ["failed", "hrr", "other", "resumed", "timeout", "wrong_group", "wrong_version"])
        failed = [f for f in failures if f.get("group") == "kyber512"]
        self.assertTrue(failed, "kyber512 failure must be listed")
        skipped = [f for f in failures if f.get("group") == "P-256"]
        self.assertTrue(all(f.get("category") == "scenario_skipped" for f in skipped))
        # Failure evidence (exit code 5) must be visible for the failed group.
        self.assertIn("exit_code=5", str(self.summary["tls"]["groups"]["kyber512"].get("failure_reason") or ""))


class SlowdownSynth(_SyntheticBase):
    def test_kyber768_slowdowns_exact(self):
        s = self.slowdown(self.summary, "kyber768", "rtt_0ms")
        # median(T_g)/median(T_b) = 4,000,000 / 1,450,000
        _close(self, s["S_time"], 4_000_000 / 1_450_000)
        _close(self, s["S_time_delta"], (4_000_000 - 1_450_000) / 1_450_000)
        _close(self, s["S_cpu_client"], 2_400_000 / 525_000)
        _close(self, s["S_cpu_server"], 3_400_000 / 625_000)
        _close(self, s["S_bytes"], 4_000 / 2_450)
        _close(self, s["S_mem_peak_rss"], 35_000 / 30_000)          # server peak 35000 / 30000
        _close(self, s["S_mem_heap"], 200_000 / 100_000)            # server probe heap delta medians
        self.assertEqual(s["status"], "ok")
        self.assertIsNone(s.get("note"))
        # additive ratios retained in summary.json
        _close(self, s.get("S_mem_peak_rss_client"), 33_000 / 32_000)
        _close(self, s.get("S_mem_peak_rss_server"), 35_000 / 30_000)
        _close(self, s.get("S_mem_heap_client"), 2.0)
        _close(self, s.get("S_mem_heap_server"), 2.0)

    def test_hqc128_p384_and_baseline_slowdowns(self):
        base = self.slowdown(self.summary, "x25519", "rtt_0ms")
        self.assertEqual(base["S_time"], 1.0)
        self.assertEqual(base["S_time_delta"], 0.0)
        for key in ("S_cpu_client", "S_cpu_server", "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertEqual(base[key], 1.0, f"baseline self-ratio {key}")
        self.assertEqual(base["status"], "ok")
        self.assertIn("baseline", str(base.get("note") or "").lower())

        hqc = self.slowdown(self.summary, "hqc128", "rtt_0ms")
        _close(self, hqc["S_time"], 5_300_000 / 1_450_000)
        _close(self, hqc["S_time_delta"], (5_300_000 - 1_450_000) / 1_450_000)
        _close(self, hqc["S_cpu_client"], 3_150_000 / 525_000)      # = 6.0
        _close(self, hqc["S_cpu_server"], 4_150_000 / 625_000)      # = 6.64
        _close(self, hqc["S_bytes"], 6_150 / 2_450)
        _close(self, hqc["S_mem_peak_rss"], 36_000 / 30_000)        # = 1.2
        _close(self, hqc["S_mem_heap"], 250_000 / 100_000)          # = 2.5
        _close(self, hqc.get("S_mem_peak_rss_client"), 34_000 / 32_000)

        p384 = self.slowdown(self.summary, "p384_kyber768", "rtt_0ms")
        _close(self, p384["S_time"], 4_500_000 / 1_450_000)
        _close(self, p384["S_time_delta"], (4_500_000 - 1_450_000) / 1_450_000)
        _close(self, p384["S_cpu_client"], 2_550_000 / 525_000)
        _close(self, p384["S_cpu_server"], 3_650_000 / 625_000)
        _close(self, p384["S_bytes"], 4_450 / 2_450)
        _close(self, p384["S_mem_peak_rss"], 37_000 / 30_000)
        _close(self, p384["S_mem_heap"], 300_000 / 100_000)
        _close(self, p384.get("S_mem_peak_rss_client"), 35_000 / 32_000)

    def test_50ms_slowdowns_use_50ms_baseline_and_null_heap(self):
        # S_time uses the 50 ms baseline (51.75 ms), not the 0 ms baseline.
        for group, median in (("kyber768", KYBER768_50_MEDIAN), ("hqc128", HQC128_50_MEDIAN),
                              ("p384_kyber768", P384_50_MEDIAN)):
            with self.subTest(group=group):
                s = self.slowdown(self.summary, group, "rtt_50ms")
                _close(self, s["S_time"], median / X25519_50_MEDIAN)
                _close(self, s["S_time_delta"], (median - X25519_50_MEDIAN) / X25519_50_MEDIAN)
                self.assertIsNone(s["S_mem_heap"], "no 50ms heap probe exists, so S_mem_heap must be null")
                self.assertIsNone(s.get("S_mem_heap_server"))
                self.assertIsNone(s.get("S_mem_heap_client"))
                # S_mem_heap is not a "core ratio": a valid 1-RTT 50 ms group keeps
                # status=ok with S_mem_heap null and an explanatory note.
                self.assertEqual(s["status"], "ok",
                                 "core ratios are all available for a 1-RTT 50ms group; S_mem_heap null is noted")
                self.assertIn("S_mem_heap", str(s.get("note") or ""))
                self.assertIn("not applicable", str(s.get("note") or "").lower())
                self.assertIsNotNone(s["S_time"], "S_time is still computed")
                self.assertIsNotNone(s["S_mem_peak_rss"])
        kyber = self.slowdown(self.summary, "kyber768", "rtt_50ms")
        _close(self, kyber["S_cpu_client"], 2_350_000 / 430_000)
        _close(self, kyber["S_cpu_server"], 3_350_000 / 530_000)
        _close(self, kyber["S_bytes"], 4_050 / 2_150)
        _close(self, kyber["S_mem_peak_rss"], 35_500 / 30_500)
        base50 = self.slowdown(self.summary, "x25519", "rtt_50ms")
        self.assertEqual(base50["S_time"], 1.0)
        self.assertEqual(base50["S_time_delta"], 0.0)
        self.assertIsNone(base50["S_mem_heap"])
        self.assertEqual(base50["status"], "ok")

    def test_slowdowns_csv_matches_summary(self):
        path = self.base / "slowdowns.csv"
        self.assertTrue(path.is_file(), "slowdowns.csv missing")
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            self.assertEqual(tuple(reader.fieldnames or ()), tuple(self.schema.SLOWDOWNS_CSV_COLUMNS))
            rows = {(r["scenario"], r["group"]): r for r in reader}
        self.assertEqual(len(rows), len(set(rows)))
        for scenario in ("rtt_0ms", "rtt_50ms"):
            for group in ("x25519", "kyber768", "hqc128", "p384_kyber768", "kyber512", "P-256"):
                self.assertIn((scenario, group), rows, f"slowdowns.csv missing {scenario}/{group}")
                row = rows[(scenario, group)]
                node = self.slowdown(self.summary, group, scenario)
                self.assertEqual(row["status"], node.get("status"), f"{scenario}/{group} status")
                self.assertEqual(row["baseline_group"], "x25519")
                for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                            "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                    cell = row[key]
                    value = node.get(key)
                    if value is None:
                        self.assertEqual(cell, "", f"{scenario}/{group}/{key}: null S_* must be an empty CSV cell")
                    else:
                        self.assertNotEqual(cell, "", f"{scenario}/{group}/{key}: finite S_* missing in CSV")
                        _close(self, float(cell), value, msg=f"{scenario}/{group}/{key}: CSV vs summary")
        self.assertEqual(rows[("rtt_0ms", "x25519")]["S_time"], "1")
        self.assertEqual(rows[("rtt_0ms", "x25519")]["S_time_delta"], "0")
        self.assertEqual(rows[("rtt_0ms", "kyber768")]["S_time"], "2.7586206896551726")
        self.assertEqual(rows[("rtt_0ms", "kyber768")]["S_time_delta"], "1.7586206896551724")
        self.assertEqual(rows[("rtt_0ms", "kyber512")]["status"], "failed")
        self.assertEqual(rows[("rtt_0ms", "kyber512")]["S_time"], "")
        self.assertEqual(rows[("rtt_50ms", "kyber768")]["status"], "ok")
        self.assertEqual(rows[("rtt_50ms", "kyber768")]["S_mem_heap"], "")
        # Allowed slowdown status vocabulary (DESIGN_SPEC + extra-RTT extension).
        allowed = {"ok", "not_computed", "failed", "large_message"}
        for (scenario, group), row in rows.items():
            self.assertIn(row["status"], allowed, f"{scenario}/{group}: unexpected slowdown status {row['status']!r}")

    def test_independent_reference_matches_summary(self):
        """Cross-check every group/scenario against tests/reference.py."""
        for scenario in ("rtt_0ms", "rtt_50ms"):
            for group in ("x25519", "kyber768", "hqc128", "p384_kyber768"):
                with self.subTest(scenario=scenario, group=group):
                    ref = reference.tls_group_metrics(self.base, scenario, group,
                                                      profile=support.DEFAULT_PROFILE,
                                                      run_id="20260101T000000Z-synthetic-fixture")
                    sc = self.tls_scenario(self.summary, group, scenario)
                    self.assertEqual(sc["client"]["n"], ref["client"]["n"])
                    for key in ("median", "p95", "p99", "min", "max", "mean"):
                        _close(self, sc["client"][f"{key}_ns"], ref["client"]["duration"][key],
                               msg=f"{group}/{scenario} client {key}")
                    _close(self, sc["server"]["median_ns"], ref["server"]["duration"]["median"])
                    _close(self, sc["client"]["cpu_median_ns"], ref["client"]["cpu_median"])
                    _close(self, sc["client"]["server_cpu_median_ns"], ref["server"]["cpu_median"])
                    _close(self, sc["client"]["tcp_connect_median_ns"], ref["client"]["tcp_connect_median"])
                    self.assertEqual(sc["bytes"]["scope"], ref["bytes"]["scope"])
                    _close(self, sc["bytes"]["handshake_wire_bytes_median"], ref["bytes"]["wire_median"])
                    _close(self, sc["bytes"]["clienthello_bytes_median"], ref["bytes"]["clienthello_median"])
                    self.assertEqual(sc["errors"], ref["errors"])
                    self.assertEqual(sc["records"], ref["records"])
                    sd = reference.tls_slowdowns(self.base, scenario, "x25519", group,
                                                 profile=support.DEFAULT_PROFILE,
                                                 run_id="20260101T000000Z-synthetic-fixture")
                    got = self.slowdown(self.summary, group, scenario)
                    for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                                "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                        _close(self, got.get(key), sd[key], msg=f"{group}/{scenario}/{key} vs reference")
        for alg in ("Kyber768", "HQC-128"):
            with self.subTest(kem=alg):
                ref = reference.kem_metrics(self.base, alg, profile=support.DEFAULT_PROFILE,
                                            run_id="20260101T000000Z-synthetic-fixture")
                got = self.summary["kem"]["algorithms"][alg]
                self.assertEqual(got["validation"]["measured_samples_verified"],
                                 ref["validation"]["measured_samples_verified"])
                self.assertEqual(got["validation"]["warmup_samples_verified"],
                                 ref["validation"]["warmup_samples_verified"])
                self.assertEqual(got["validation"]["samples_verified"], ref["validation"]["samples_verified"])
                self.assertEqual(got["validation"]["failed_samples"], ref["validation"]["failed_samples"])
                self.assertEqual(got["validation"]["self_test_ok"], ref["validation"]["self_test_ok"])
                for op in ("keygen", "encaps", "decaps"):
                    self.assertEqual(got["operations"][op].get("n"), ref["operations"][op]["n"],
                                     f"{alg}/{op}/n vs reference")
                    for key in ("median", "p95", "p99", "min", "max", "mean"):
                        _close(self, got["operations"][op].get(f"{key}_ns"),
                               ref["operations"][op][key], msg=f"{alg}/{op}/{key} vs reference")
                    _close(self, got["memory"]["operations"][op].get("heap_peak_delta_bytes"),
                           ref["memory"]["operations"][op]["heap_peak_delta_median"])
                for key in ("rss_baseline_kib", "rss_peak_kib", "rss_end_kib"):
                    self.assertEqual(got["memory"]["process"].get(key), ref["memory"]["process"][key])


class OutputsSynth(_SyntheticBase):
    def test_summary_json_identity_and_classification(self):
        s = self.summary
        self.assertEqual(s.get("schema_version"), "1.0")
        self.assertEqual(s.get("run_id"), "20260101T000000Z-synthetic-fixture")
        self.assertEqual(s.get("profile"), support.DEFAULT_PROFILE)
        self.assertEqual(s.get("data_class"), "development-validation")
        self.assertIs(s.get("formal_data"), False)
        self.assertEqual(s.get("environment_class"), "wsl2")
        self.assertEqual(s["stats"]["quantile_method"], "linear_r7")
        self.assertEqual(s["stats"]["unit"], "ns")
        self.assertEqual(s["tls"]["baseline_group"], "x25519")
        # KEM 2/2 ok; TLS: 4 ok, 1 failed (kyber512), 1 skipped (P-256 unselected)
        for alg in ("Kyber768", "HQC-128"):
            self.assertEqual(s["kem"]["algorithms"][alg]["status"], "ok")
        statuses = {g: n["status"] for g, n in s["tls"]["groups"].items()}
        self.assertEqual(statuses["x25519"], "ok")
        self.assertEqual(statuses["kyber768"], "ok")
        self.assertEqual(statuses["hqc128"], "ok")
        self.assertEqual(statuses["p384_kyber768"], "ok")
        self.assertEqual(statuses["kyber512"], "failed")
        self.assertEqual(statuses["P-256"], "skipped")

    def test_summary_csv_columns_and_rows(self):
        path = self.base / "summary.csv"
        self.assertTrue(path.is_file(), "summary.csv missing")
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            self.assertEqual(tuple(reader.fieldnames or ()), tuple(self.schema.SUMMARY_CSV_COLUMNS))
            rows = list(reader)

        def find(**conds):
            out = [r for r in rows if all(r.get(k) == str(v) for k, v in conds.items())]
            return out

        # KEM timing rows: exact R7 statistics in ns.
        keygen = find(benchmark="kem", algorithm="Kyber768", operation="keygen", phase="measure")
        self.assertEqual(len(keygen), 1, f"expected one Kyber768 keygen row, got {keygen}")
        row = keygen[0]
        self.assertEqual((row["n"], row["median"], row["p95"], row["p99"], row["min"], row["max"], row["mean"]),
                         ("5", "120000", "138000", "139600", "100000", "140000", "120000"))
        self.assertEqual(row["unit"], "ns")
        self.assertEqual(row["source_file"], "raw/kem/Kyber768/timing.jsonl")
        self.assertEqual(row["family"], "lattice")
        self.assertEqual(row["category"], "pure_pq")
        hqc_enc = find(benchmark="kem", algorithm="HQC-128", operation="encaps")
        self.assertEqual(len(hqc_enc), 1)
        self.assertEqual((hqc_enc[0]["median"], hqc_enc[0]["family"]), ("70000", "code"))

        # TLS timing rows: client and server separately, exact medians.
        x_client = find(benchmark="tls", scenario="rtt_0ms", group="x25519", role="client", operation="tls_handshake")
        self.assertEqual(len(x_client), 1)
        self.assertEqual((x_client[0]["n"], x_client[0]["median"], x_client[0]["p95"]),
                         ("10", "1450000", "1855000"))
        x_server = find(benchmark="tls", scenario="rtt_0ms", group="x25519", role="server", operation="tls_handshake")
        self.assertEqual(len(x_server), 1)
        self.assertEqual((x_server[0]["n"], x_server[0]["median"]), ("10", "1350000"))
        kyber_c = find(benchmark="tls", scenario="rtt_0ms", group="kyber768", role="client", operation="tls_handshake")
        self.assertEqual(len(kyber_c), 1)
        self.assertEqual((kyber_c[0]["n"], kyber_c[0]["median"]), ("5", "4000000"))

        # Spec-literal memory headline rows (operation == "memory", unit bytes).
        kem_mem = find(benchmark="kem", algorithm="Kyber768", operation="memory")
        self.assertEqual(len(kem_mem), 1, f"expected one spec-literal KEM memory row, got {kem_mem}")
        self.assertEqual(kem_mem[0]["unit"], "bytes")
        self.assertEqual(kem_mem[0]["median"], str((12000 - 8000) * 1024))  # RSS delta peak in bytes
        self.assertEqual(kem_mem[0]["role"], "single")
        hqc_mem = find(benchmark="kem", algorithm="HQC-128", operation="memory")
        self.assertEqual(len(hqc_mem), 1)
        self.assertEqual(hqc_mem[0]["median"], str((13000 - 8500) * 1024))
        for group, expected in (("x25519", 100000), ("kyber768", 200000), ("hqc128", 250000),
                                ("p384_kyber768", 300000)):
            for role in ("client", "server"):
                tls_mem = find(benchmark="tls", scenario="rtt_0ms", group=group, role=role, operation="memory")
                self.assertEqual(len(tls_mem), 1,
                                 f"expected exactly one spec-literal TLS memory row for {group}/{role}, got {len(tls_mem)}")
                self.assertEqual(tls_mem[0]["unit"], "bytes")
                self.assertEqual(tls_mem[0]["n"], "3", "heap probe has 3 measured handshakes")
                self.assertEqual(tls_mem[0]["median"], str(expected),
                                 f"{group}/{role}: median must be the heap_peak_delta median")
                self.assertEqual(tls_mem[0]["phase"], "measure")

        # Detailed memory.<metric> rows (task alignment with report-dev).
        detail = find(benchmark="kem", algorithm="Kyber768", operation="memory.keygen.heap_peak_delta")
        self.assertEqual(len(detail), 1)
        self.assertEqual(detail[0]["median"], "500000")
        self.assertEqual(detail[0]["unit"], "bytes")
        rss_rows = find(benchmark="kem", algorithm="Kyber768", operation="memory.rss_baseline")
        self.assertEqual(len(rss_rows), 1)
        self.assertEqual(rss_rows[0]["median"], str(8000 * 1024))
        tls_detail = find(benchmark="tls", scenario="rtt_0ms", group="x25519", role="server",
                          operation="memory.heap_peak_delta")
        self.assertEqual(len(tls_detail), 1)
        self.assertEqual(tls_detail[0]["median"], "100000")

        # Skipped/failed groups appear with status and no fabricated numbers.
        failed_row = find(benchmark="tls", scenario="rtt_0ms", group="kyber512", role="client",
                          operation="tls_handshake")
        if failed_row:
            self.assertEqual(failed_row[0]["status"], "failed")
            self.assertEqual(failed_row[0]["median"], "")

    def test_report_and_figures(self):
        report_path = self.base / "report.md"
        self.assertTrue(report_path.is_file(), "report.md missing")
        report = report_path.read_text(encoding="utf-8")
        # Data classification warning and environment.
        self.assertIn("development-validation", report)
        self.assertIn("formal_data", report)
        self.assertIn("NOT FORMAL", report.upper())
        self.assertIn("wsl2", report)
        # Profile, toolchain versions, RTT actuals, key groups/algorithms.
        self.assertIn(support.DEFAULT_PROFILE, report)
        self.assertIn("3.2.0-alpha2", report)
        self.assertIn("0.7.2", report)
        self.assertIn("0.4.0", report)
        for token in ("x25519", "kyber768", "hqc128", "p384_kyber768", "kyber512",
                      "Kyber768", "HQC-128", "S_time", "S_time_delta", "S_bytes", "S_mem_heap"):
            self.assertIn(token, report, f"report.md missing {token!r}")
        # RTT actual measurements from metadata (not assumed/fake).
        self.assertIn("0.050", report, "rtt_0ms actual mean (0.050 ms) should appear")
        self.assertIn("50.080", report, "rtt_50ms actual mean (50.080 ms) should appear")
        # Failure visibility and no fabricated finite slowdowns for the failed group.
        self.assertIn("kyber512", report)
        self.assertIn("crafted fixture failure", report)
        import re as _re
        self.assertIsNone(_re.search(r"\b(nan|NaN|inf|-inf|None)\b", report),
                          "report.md must not contain NaN/inf/None placeholders; missing values are shown as '—'")
        # Figures (if matplotlib is available).
        figures = support.find_png_figures(self.base)
        if support.matplotlib_available():
            self.assertTrue(figures, "matplotlib is available but no figures were generated")
            for fig in figures:
                self.assertTrue(support.png_is_valid(fig), f"invalid PNG figure: {fig.name}")
            names = {f.name for f in figures}
            self.assertTrue(any("kem" in n for n in names), f"no KEM figure in {names}")
            self.assertTrue(any("tls" in n for n in names), f"no TLS figure in {names}")
        else:
            self.skipTest("matplotlib not available; figure content checks skipped (figures are optional)")

    def test_memory_section_aggregation(self):
        mem = self.summary["memory"]["tls"]
        for group, delta in (("x25519", 100000), ("kyber768", 200000), ("hqc128", 250000),
                             ("p384_kyber768", 300000)):
            node = mem[group]
            self.assertEqual(node["scenario"], "rtt_0ms")
            single = node.get("single_handshake")
            self.assertIsNotNone(single, f"{group}: single_handshake missing")
            self.assertEqual(single["scenario"], "rtt_0ms")
            _close(self, single["server"]["heap_peak_delta_bytes"], delta)
            _close(self, single["client"]["heap_peak_delta_bytes"], delta)
            self.assertEqual(single["server"]["n"], 3)
            self.assertEqual(single["client"]["n"], 3)
            # probe process RSS preferred for memory section
            self.assertIs(node["server"].get("valid"), True)
            self.assertGreater(node["server"]["rss_peak_kib"], 0)
        # Failed group has no fabricated memory metrics.
        self.assertIsNone(mem.get("kyber512", {}).get("single_handshake"))

    def test_analyze_cli_regenerates_outputs(self):
        run_dir = self.new_run("cli_regenerated")
        # Remove any generated artifacts from the copy (fixture has none) and run the CLI.
        for name in ("summary.json", "summary.csv", "slowdowns.csv", "report.md"):
            p = run_dir / name
            if p.exists():
                p.unlink()
        raw_before = {str(p.relative_to(run_dir)): p.read_bytes()
                      for p in (run_dir / "raw").rglob("*") if p.is_file()}
        proc = support.run_cli("analyze", "--run-dir", run_dir, "--no-figures", timeout=180)
        self.assertEqual(proc.returncode, 0,
                         f"analyze CLI failed ({proc.returncode})\nstdout: {proc.stdout[-1500:]}\nstderr: {proc.stderr[-2500:]}")
        for name in ("summary.json", "summary.csv", "slowdowns.csv", "report.md"):
            self.assertTrue((run_dir / name).is_file(), f"analyze did not regenerate {name}")
        raw_after = {str(p.relative_to(run_dir)): p.read_bytes()
                     for p in (run_dir / "raw").rglob("*") if p.is_file()}
        self.assertEqual(raw_before, raw_after, "analyze must never modify raw data")
        summary = support.read_json_strict(run_dir / "summary.json")
        _close(self, summary["tls"]["groups"]["kyber768"]["slowdowns"]["rtt_0ms"]["S_time"],
               4_000_000 / 1_450_000, msg="regenerated S_time")
        self.assertEqual(summary["data_class"], "development-validation")
        self.assertIs(summary["formal_data"], False)
        # Running analyze again on the same directory is idempotent for the numbers.
        proc2 = support.run_cli("analyze", "--run-dir", run_dir, "--no-figures", timeout=180)
        self.assertEqual(proc2.returncode, 0, proc2.stderr[-1500:])
        summary2 = support.read_json_strict(run_dir / "summary.json")
        _close(self, summary2["tls"]["groups"]["kyber768"]["slowdowns"]["rtt_0ms"]["S_time"],
               4_000_000 / 1_450_000, msg="idempotent S_time")
        self.assertEqual(summary2["tls"]["groups"]["kyber768"]["scenarios"]["rtt_0ms"]["client"]["median_ns"],
                         4_000_000)


class ProfileIsolationSynth(_SyntheticBase):
    def test_baseline_records_from_other_profile_are_excluded(self):
        import reference as ref_mod
        run_dir = self.new_run("other_profile")

        # Rewrite the rtt_0ms x25519 baseline records to a different profile only.
        for name in ("timing.client.jsonl", "timing.server.jsonl",
                     "heap_probe.client.jsonl", "heap_probe.server.jsonl"):
            path = run_dir / "raw" / "tls" / "rtt_0ms" / "x25519" / name
            if not path.is_file():
                continue
            recs = support.read_jsonl_strict(path)
            for rec in recs:
                rec["profile"] = "some-other-profile__not-this-run"
            path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

        summary = self.analyze(run_dir)
        warnings = " ".join(str(w) for w in (summary.get("warnings") or []))
        self.assertIn("profile", warnings.lower(), f"expected a profile-isolation warning, got: {warnings}")
        # The 0 ms baseline is invalid (all its records were excluded): no finite S_* may be fabricated.
        base0 = self.slowdown(summary, "x25519", "rtt_0ms")
        self.assertIsNone(base0.get("S_time"))
        for group in ("kyber768", "hqc128", "p384_kyber768"):
            s = self.slowdown(summary, group, "rtt_0ms")
            for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                        "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
                self.assertIsNone(s.get(key),
                                  f"{group} rtt_0ms {key} must be null when the 0ms baseline records were excluded")
            self.assertIn(s.get("status"), ("not_computed", "failed"))
            self.assertIn("baseline", str(s.get("note") or "").lower())
        # The 50 ms scenario has its own same-profile baseline and must remain unaffected:
        # no cross-profile or cross-scenario mixing.
        s50 = self.slowdown(summary, "kyber768", "rtt_50ms")
        _close(self, s50["S_time"], KYBER768_50_MEDIAN / X25519_50_MEDIAN,
               msg="50ms slowdown must still use the 50ms baseline")
        self.assertEqual(summary["tls"]["groups"]["x25519"]["scenarios"]["rtt_50ms"]["status"], "ok")
        # And the records that were excluded must not appear in the reference join either.
        ref = ref_mod.tls_group_metrics(run_dir, "rtt_0ms", "x25519",
                                        profile=support.DEFAULT_PROFILE,
                                        run_id="20260101T000000Z-synthetic-fixture")
        self.assertEqual(ref["client"]["n"], 0)
        self.assertEqual(ref["records"]["client"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
