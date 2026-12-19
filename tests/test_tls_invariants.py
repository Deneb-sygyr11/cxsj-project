"""Crafted-record unit tests for TLS validity, exclusion and profile isolation.

HRR cannot be forced through the real harness (both sides configure exactly one
target group, which makes HRR impossible), so these tests inject crafted invalid
records into a copy of the synthetic fixture and verify that the aggregation
layer rejects them: excluded from statistics, bucketed in ``errors``, and never
given finite slowdowns.  Also covers: missing peer side, tickets, early data,
key-share violations, baseline strictness, bytes-scope mismatch and run_id
isolation.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import support

FIXTURE_RUN_ID = "20260101T000000Z-synthetic-fixture"
KYBER = "kyber768"
SCEN = "rtt_0ms"
# Fixture kyber768 rtt_0ms measured durations: [3.6, 3.8, 4.0, 4.2, 4.4] ms.
# Removing the first measured pair (3.6 ms) leaves [3.8, 4.0, 4.2, 4.4] ms:
# median 4.1 ms, p95 4.37 ms, p99 4.394 ms, min 3.8 ms, max 4.4 ms, mean 4.1 ms.
REMAINING_4 = {
    "n": 4, "median_ns": 4_100_000, "p95_ns": 4_370_000, "p99_ns": 4_394_000,
    "min_ns": 3_800_000, "max_ns": 4_400_000, "mean_ns": 4_100_000,
}
BASE_ERR = {"total": 7, "failed": 1, "hrr": 1, "resumed": 1, "wrong_group": 1,
            "wrong_version": 1, "timeout": 1, "other": 1}


def _errs(**increments):
    out = dict(BASE_ERR)
    for key, value in increments.items():
        out[key] += value
    out["total"] = sum(out[k] for k in ("failed", "hrr", "resumed", "wrong_group", "wrong_version", "timeout", "other"))
    return out


class _InvariantBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            support.ensure_python_path()
            from pqbench.analysis import analyze_run
            cls.analyze_run = staticmethod(analyze_run)
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"pqbench analysis layer not importable yet: {type(exc).__name__}: {exc}") from exc
        if not support.SYNTHETIC_RUN.is_dir():
            raise unittest.SkipTest(f"synthetic fixture missing: {support.SYNTHETIC_RUN}")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="pqbench-inv-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    # -- fixture copy / mutation helpers ----------------------------------
    def new_run(self, name="run"):
        dest = self.tmp / name
        support.copy_fixture(dest)
        return dest

    def analyze(self, run_dir):
        return self.analyze_run(run_dir, make_figures=False)

    def tls_path(self, run_dir, group, role, scenario=SCEN, filename=None):
        return run_dir / "raw" / "tls" / scenario / group / (filename or f"timing.{role}.jsonl")

    def rewrite(self, path, fn):
        recs = support.read_jsonl_strict(path)
        out = []
        for rec in recs:
            changed = fn(rec)
            if changed is not None:
                out.append(changed)
        path.write_text("\n".join(json.dumps(r) for r in out) + "\n", encoding="utf-8")

    def mutate_pair(self, run_dir, group, idx, fn, *, scenario=SCEN):
        """Apply ``fn(rec, role)`` to client+server records at connection_index ``idx``."""
        for role in ("client", "server"):
            path = self.tls_path(run_dir, group, role, scenario)

            def apply(rec, role=role):
                if rec.get("connection_index") == idx:
                    return fn(dict(rec), role)
                return rec

            self.rewrite(path, apply)

    def drop_server(self, run_dir, group, idx, *, scenario=SCEN):
        path = self.tls_path(run_dir, group, "server", scenario)

        def drop(rec):
            return None if rec.get("connection_index") == idx else rec

        self.rewrite(path, drop)

    def append_pair(self, run_dir, group, template_idx, new_idx, fn, *, scenario=SCEN):
        for role in ("client", "server"):
            path = self.tls_path(run_dir, group, role, scenario)
            recs = support.read_jsonl_strict(path)
            template = next(r for r in recs if r.get("connection_index") == template_idx and r.get("role") == role)
            new_rec = json.loads(json.dumps(template))
            new_rec["connection_index"] = new_idx
            new_rec["sample_index"] = new_idx
            new_rec = fn(new_rec, role)
            recs.append(new_rec)
            path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    # -- summary accessors -------------------------------------------------
    def scenario(self, summary, group=KYBER, scenario=SCEN):
        return summary["tls"]["groups"][group]["scenarios"][scenario]

    def slowdown(self, summary, group=KYBER, scenario=SCEN):
        return summary["tls"]["groups"][group]["slowdowns"][scenario]

    def warnings(self, summary) -> str:
        return " ".join(str(w) for w in (summary.get("warnings") or []))

    def assert_all_slowdown_none(self, sd, label):
        for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                    "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertIsNone(sd.get(key), f"{label}: {key} must be null, got {sd.get(key)!r}")
        self.assertIn(sd.get("status"), ("not_computed", "failed"), f"{label}: status {sd.get('status')!r}")


class InvalidPairExclusion(_InvariantBase):
    def _inject(self, name, fn, expected_errors, *, drop_server=False):
        run_dir = self.new_run(name)
        if drop_server:
            self.drop_server(run_dir, KYBER, 1)
        else:
            self.mutate_pair(run_dir, KYBER, 1, fn)
        summary = self.analyze(run_dir)
        sc = self.scenario(summary)
        self.assertEqual(sc["status"], "ok")
        self.assertEqual(sc["client"]["n"], 4, f"{name}: invalid pair must be excluded")
        for key, value in REMAINING_4.items():
            support.assert_close(self, sc["client"].get(key), value,
                                 msg=f"{name}: client/{key} (invalid pair must not affect stats)")
        self.assertEqual(sc["server"]["n"], 4, f"{name}: server n")
        self.assertEqual(sc["errors"], expected_errors, f"{name}: error buckets")
        self.assertEqual(sc["records"]["client"], 13, f"{name}: client records (all parsed)")
        self.assertEqual(sc["records"]["server"], 12 if not drop_server else 11,
                         f"{name}: server records")
        # Slowdowns still computed from the remaining valid pairs (all 7 inputs are available):
        # S_time = 4.1M / 1.45M
        sd = self.slowdown(summary)
        support.assert_close(self, sd.get("S_time"), 4_100_000 / 1_450_000,
                             msg=f"{name}: S_time with excluded pair")
        support.assert_close(self, sd.get("S_time_delta"), (4_100_000 - 1_450_000) / 1_450_000)
        self.assertEqual(sd.get("status"), "ok", f"{name}: slowdown status")
        # The invalid record must be visible in the failures list with its bucket.
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertTrue(failures, f"{name}: invalid connection_index 1 should be listed in failures")
        return summary

    def test_hrr_is_excluded_and_bucketed(self):
        def hrr(rec, role):
            rec["hrr"] = True
            rec["clienthello_count"] = 2
            rec["serverhello_count"] = 2
            rec["status"] = "hrr"
            rec["ok"] = False
            rec["error"] = "HelloRetryRequest detected (crafted test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["no_hrr"] = False
            rec["checks"] = checks
            return rec

        summary = self._inject("hrr", hrr, _errs(hrr=1))
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "hrr")

    def test_resumed_is_excluded_and_bucketed(self):
        def resumed(rec, role):
            rec["session_reused"] = True
            rec["status"] = "resumed"
            rec["ok"] = False
            rec["error"] = "session resumption detected (crafted test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["session_not_reused"] = False
            rec["checks"] = checks
            return rec

        summary = self._inject("resumed", resumed, _errs(resumed=1))
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "resumed")

    def test_timeout_is_excluded_and_bucketed(self):
        def timeout(rec, role):
            rec["status"] = "timeout"
            rec["ok"] = False
            rec["error"] = "connection timed out (crafted test)"
            rec["duration_ns"] = None
            rec["cpu_ns"] = None
            rec["tls_version"] = None
            rec["negotiated_group"] = None
            rec["cert_verify_ok"] = None
            rec["checks"] = {"handshake_ok": False}
            return rec

        summary = self._inject("timeout", timeout, _errs(timeout=1))
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "timeout")

    def test_wrong_group_is_excluded_and_bucketed(self):
        def wrong_group(rec, role):
            rec["negotiated_group"] = "x25519"
            rec["negotiated_group_native"] = "x25519"
            rec["ok"] = False
            rec["error"] = "negotiated group 'x25519' != target 'kyber768' (crafted test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["group_ok"] = False
            rec["checks"] = checks
            return rec

        summary = self._inject("wrong_group", wrong_group, _errs(wrong_group=1))
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "wrong_group")

    def test_wrong_version_is_excluded_and_bucketed(self):
        def wrong_version(rec, role):
            rec["tls_version"] = "TLSv1.2"
            rec["ok"] = False
            rec["error"] = "negotiated version TLSv1.2 != TLSv1.3 (crafted test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["tls_version_ok"] = False
            rec["checks"] = checks
            return rec

        summary = self._inject("wrong_version", wrong_version, _errs(wrong_version=1))
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "wrong_version")

    def test_ticket_issued_is_excluded(self):
        def ticket(rec, role):
            rec["new_session_tickets"] = 1
            rec["status"] = "ticket_issued"
            rec["ok"] = False
            rec["error"] = "NewSessionTicket received (crafted test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["no_tickets"] = False
            rec["checks"] = checks
            return rec

        # Invariant-type non-ok statuses (ticket_issued / early_data / extra_key_share ...)
        # are bucketed as "other"; generic handshake/connect failures stay in "failed".
        summary = self._inject("ticket", ticket, _errs(other=1))
        self.assertEqual(self.scenario(summary)["errors"]["total"], 8)

    def test_early_data_is_excluded(self):
        def early(rec, role):
            rec["early_data"] = True
            rec["status"] = "early_data"
            rec["ok"] = False
            rec["error"] = "early data received (crafted test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["no_early_data"] = False
            rec["checks"] = checks
            return rec

        summary = self._inject("early_data", early, _errs(other=1))
        self.assertEqual(self.scenario(summary)["errors"]["total"], 8)

    def test_missing_server_record_is_excluded_as_failed(self):
        summary = self._inject("missing_server", None, _errs(failed=1), drop_server=True)
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "failed")
        self.assertIn("server", str(failures[0].get("error") or "").lower())

    def test_key_share_violation_is_excluded(self):
        def extra_share(rec, role):
            rec["client_key_shares"] = 2
            checks = dict(rec.get("checks") or {})
            checks["single_key_share"] = False
            rec["checks"] = checks
            rec["duration_ns"] = 777_000_000
            return rec

        summary = self._inject("key_share", extra_share, _errs(other=1))
        failures = [f for f in summary["tls"]["failures"] if f.get("group") == KYBER and f.get("connection_index") == 1]
        self.assertEqual(failures[0].get("category"), "other")

    def test_partial_heap_probe_does_not_supply_a_slowdown(self):
        for group in (KYBER, "x25519"):
            with self.subTest(group=group):
                run_dir = self.new_run(f"partial-heap-{group}")
                path = self.tls_path(run_dir, group, "server", filename="heap_probe.server.jsonl")
                rows = support.read_jsonl_strict(path)
                first = next(r["connection_index"] for r in rows if r["phase"] == "measure")
                self.rewrite(path, lambda r: None if r["connection_index"] == first else r)
                summary = self.analyze(run_dir)
                probe = summary["memory"]["tls"][group]["single_handshake"]
                self.assertGreater(probe["records"]["measured"], 0)
                self.assertTrue(probe["error_messages"])
                self.assertEqual(summary["memory"]["tls"][group]["status"], "partial")
                slowdown = self.slowdown(summary)
                self.assertEqual(slowdown["status"], "ok")
                self.assertIsNotNone(slowdown["S_time"])
                for key in ("S_mem_heap", "S_mem_heap_client", "S_mem_heap_server"):
                    self.assertIsNone(slowdown[key])
                self.assertIn("incomplete heap probe", slowdown["note"])

    def test_mismatched_socket_policies_are_excluded(self):
        def mismatch(rec, role):
            rec["tcp_nodelay"] = role == "client"
            return rec

        self._inject("tcp_mismatch", mismatch, _errs(other=1))

    def test_cipher_check_failure_is_excluded(self):
        def bad_cipher(rec, role):
            checks = dict(rec.get("checks") or {})
            checks["cipher_ok"] = False
            rec["checks"] = checks
            rec["duration_ns"] = 777_000_000
            return rec

        summary = self._inject("cipher", bad_cipher, _errs(other=1))
        self.assertEqual(self.scenario(summary)["errors"]["other"], 2)


class ScenarioAndBaselineFailures(_InvariantBase):
    def test_all_measured_invalid_makes_scenario_failed_with_null_slowdowns(self):
        run_dir = self.new_run("all_invalid")
        # Turn every measured handshake of kyber768 rtt_0ms into an HRR.
        for role in ("client", "server"):
            path = self.tls_path(run_dir, KYBER, role)

            def to_hrr(rec, role=role):
                # Only turn the five valid measured pairs (indices 1..5) into HRR;
                # the crafted invalid attempts at 6..12 keep their own buckets.
                if rec.get("connection_index") not in (1, 2, 3, 4, 5):
                    return rec
                rec["hrr"] = True
                rec["clienthello_count"] = 2
                rec["serverhello_count"] = 2
                rec["status"] = "hrr"
                rec["ok"] = False
                rec["error"] = "HelloRetryRequest detected (crafted test)"
                rec["duration_ns"] = 777_000_000
                checks = dict(rec.get("checks") or {})
                checks["no_hrr"] = False
                rec["checks"] = checks
                return rec

            self.rewrite(path, to_hrr)
        summary = self.analyze(run_dir)
        sc = self.scenario(summary)
        self.assertEqual(sc["status"], "failed", "no valid measured pairs => scenario must be failed")
        self.assertFalse((sc.get("client") or {}).get("n"), "failed scenario must not report a finite n")
        expected_errors = {"total": 12, "failed": 1, "hrr": 6, "resumed": 1, "wrong_group": 1,
                           "wrong_version": 1, "timeout": 1, "other": 1}
        self.assertEqual(sc["errors"], expected_errors)
        sd = self.slowdown(summary)
        self.assert_all_slowdown_none(sd, "kyber768/rtt_0ms all-invalid")
        self.assertEqual(sd["status"], "failed")
        self.assertTrue(sd.get("note"))
        # The 50 ms scenario for the same group is independent and still valid.
        sd50 = self.slowdown(summary, KYBER, "rtt_50ms")
        self.assertEqual(sd50["status"], "ok")
        self.assertIsNone(sd50["S_mem_heap"])
        support.assert_close(self, sd50.get("S_time"), 53_600_000 / 51_750_000)
        self.assertEqual(self.scenario(summary, KYBER, "rtt_50ms")["status"], "ok")
        # Failure list carries the excluded connections (5 injected + 1 crafted hrr).
        hrr_failures = [f for f in summary["tls"]["failures"]
                        if f.get("group") == KYBER and f.get("category") == "hrr" and f.get("connection_index") is not None]
        self.assertEqual(len(hrr_failures), 6)
        report = (run_dir / "report.md").read_text(encoding="utf-8") if (run_dir / "report.md").is_file() else ""
        # report may not be generated with make_figures=False only when analyze_run didn't write it; report.md is written.
        self.assertIn("kyber768", report)

    def test_any_baseline_failure_invalidates_scenario_slowdowns(self):
        run_dir = self.new_run("baseline_fail")
        # Append one HRR attempt to the x25519 baseline timing run for rtt_0ms.
        def hrr(rec, role):
            rec["hrr"] = True
            rec["clienthello_count"] = 2
            rec["serverhello_count"] = 2
            rec["status"] = "hrr"
            rec["ok"] = False
            rec["error"] = "HelloRetryRequest detected (crafted baseline test)"
            rec["duration_ns"] = 777_000_000
            checks = dict(rec.get("checks") or {})
            checks["no_hrr"] = False
            rec["checks"] = checks
            return rec

        self.append_pair(run_dir, "x25519", 2, 12, hrr)
        summary = self.analyze(run_dir)
        warnings = self.warnings(summary)
        self.assertIn("BASELINE FAILURE", warnings,
                      "an excluded/failed attempt in the baseline must raise a prominent baseline warning")
        base_sc = self.scenario(summary, "x25519", SCEN)
        self.assertEqual(base_sc["status"], "failed",
                         "baseline scenario with any failed attempt must be marked failed")
        self.assertEqual(base_sc["errors"]["total"], 1)
        self.assertEqual(base_sc["errors"]["hrr"], 1)
        # No finite slowdowns against an invalid baseline.
        for group in ("kyber768", "hqc128", "p384_kyber768"):
            sd = self.slowdown(summary, group, SCEN)
            self.assert_all_slowdown_none(sd, f"{group}/rtt_0ms invalid baseline")
            self.assertIn("baseline", str(sd.get("note") or "").lower(),
                          f"{group}: note must name the baseline as the reason: {sd.get('note')!r}")
        base_sd = self.slowdown(summary, "x25519", SCEN)
        self.assert_all_slowdown_none(base_sd, "x25519/rtt_0ms invalid baseline")
        # The 50 ms scenario has its own clean baseline and is unaffected.
        sd50 = self.slowdown(summary, KYBER, "rtt_50ms")
        support.assert_close(self, sd50.get("S_time"), 53_600_000 / 51_750_000)
        self.assertEqual(self.scenario(summary, "x25519", "rtt_50ms")["status"], "ok")

    def test_bytes_scope_mismatch_never_mixes_scopes(self):
        run_dir = self.new_run("scope_mismatch")
        # Make the baseline use the handshake_messages fallback scope only.
        for role in ("client", "server"):
            path = self.tls_path(run_dir, "x25519", role)

            def to_messages(rec, role=role):
                rec["bytes_scope"] = "handshake_messages"
                rec["handshake_wire_bytes"] = None
                rec["handshake_wire_bytes_in"] = None
                rec["handshake_wire_bytes_out"] = None
                return rec

            self.rewrite(path, to_messages)
        summary = self.analyze(run_dir)
        self.assertEqual(self.scenario(summary, "x25519", SCEN)["bytes"]["scope"], "handshake_messages")
        for group in ("kyber768", "hqc128", "p384_kyber768"):
            sc = self.scenario(summary, group, SCEN)
            self.assertEqual(sc["bytes"]["scope"], "wire")
            sd = self.slowdown(summary, group, SCEN)
            self.assertIsNone(sd.get("S_bytes"),
                              f"{group}: S_bytes must be null when baseline/group scopes differ (never mix)")
            self.assertIn("scope", str(sd.get("note") or "").lower(),
                          f"{group}: note must explain the scope mismatch: {sd.get('note')!r}")
            self.assertIsNotNone(sd.get("S_time"), "S_time is independent of bytes scope")
            self.assertEqual(sd.get("status"), "not_computed")
        # Baseline self-ratio uses the single (messages) scope consistently.
        base = self.slowdown(summary, "x25519", SCEN)
        support.assert_close(self, base.get("S_bytes"), 1.0)
        base50 = self.slowdown(summary, "x25519", "rtt_50ms")
        self.assertEqual(base50["status"], "ok")
        self.assertIsNone(base50["S_mem_heap"])
        support.assert_close(self, base50.get("S_bytes"), 1.0)

    def test_run_id_mismatch_records_are_excluded(self):
        run_dir = self.new_run("runid_mismatch")
        # Drop the first measured pair from the analysis by giving it a foreign run_id.
        for role in ("client", "server"):
            path = self.tls_path(run_dir, KYBER, role)

            def foreign(rec, role=role):
                if rec.get("connection_index") == 1:
                    rec["run_id"] = "some-other-run-id"
                return rec

            self.rewrite(path, foreign)
        summary = self.analyze(run_dir)
        self.assertIn("profile isolation", self.warnings(summary).lower())
        sc = self.scenario(summary)
        self.assertEqual(sc["status"], "ok")
        self.assertEqual(sc["client"]["n"], 4)
        for key, value in REMAINING_4.items():
            support.assert_close(self, sc["client"].get(key), value,
                                 msg=f"run_id mismatch: client/{key}")
        # Only the original 7 crafted invalid attempts are counted; the excluded
        # pair is removed by isolation before join, so errors.total stays 7.
        self.assertEqual(sc["errors"]["total"], 7)
        support.assert_close(self, self.slowdown(summary).get("S_time"), 4_100_000 / 1_450_000)

    def test_dropped_entire_group_records_makes_scenario_failed(self):
        run_dir = self.new_run("foreign_group_runid")
        for role in ("client", "server"):
            path = self.tls_path(run_dir, "hqc128", role)
            self.rewrite(path, lambda rec: dict(rec, run_id="foreign-run"))
        summary = self.analyze(run_dir)
        sc = self.scenario(summary, "hqc128", SCEN)
        self.assertEqual(sc["status"], "failed")
        self.assertFalse((sc.get("client") or {}).get("n"))
        sd = self.slowdown(summary, "hqc128", SCEN)
        self.assert_all_slowdown_none(sd, "hqc128/rtt_0ms foreign run_id")
        # Other groups remain untouched.
        self.assertEqual(self.scenario(summary, KYBER, SCEN)["status"], "ok")
        self.assertIn("profile isolation", self.warnings(summary).lower())


class ExtraRttLargeMessage(_InvariantBase):
    """Extra-RTT / large_message classification at the 50 ms scenario.

    Rule (config analysis.extra_rtt): only scenarios with measured RTT >= 5 ms
    are checked; observed_rtts = median(client handshake duration) / measured
    mean RTT; observed_rtts > 1.5 => scenario/group classification
    ``large_message`` with no finite S_* ratios. 0 ms is always inapplicable.
    """

    RTT_50_MS = 50.08  # metadata.scenarios.rtt_50ms.rtt_actual.mean_ms in the fixture
    DURATIONS = (95_000_000, 96_000_000, 97_000_000, 98_000_000)  # median 96.5 ms
    MEDIAN = 96_500_000
    EXPECTED_RTTS = MEDIAN / (RTT_50_MS * 1_000_000.0)

    def mutate_50ms_client_durations(self, run_dir, group, durations):
        path = self.tls_path(run_dir, group, "client", "rtt_50ms")
        recs = support.read_jsonl_strict(path)
        measured = [r for r in recs if r.get("phase") == "measure"]
        self.assertEqual(len(measured), len(durations),
                         f"{group}: expected {len(durations)} measured 50ms client records")
        state = {"i": 0}

        def apply(rec):
            if rec.get("phase") == "measure":
                rec["duration_ns"] = durations[state["i"]]
                state["i"] += 1
            return rec

        self.rewrite(path, apply)

    def test_no_classification_from_configured_or_unmeasured_rtt(self):
        for idx, actual in enumerate(({}, {"measured": False, "mean_ms": 50})):
            with self.subTest(actual=actual):
                run_dir = self.new_run(f"missing_rtt_{idx}")
                self.mutate_50ms_client_durations(run_dir, KYBER, self.DURATIONS)
                path = run_dir / "metadata.json"
                meta = json.loads(path.read_text(encoding="utf-8"))
                meta["rtt"]["rtt_50ms"]["actual"] = actual
                path.write_text(json.dumps(meta), encoding="utf-8")
                sc = self.scenario(self.analyze(run_dir), KYBER, "rtt_50ms")
                self.assertIsNone(sc["observed_rtts"])
                self.assertIs(sc["extra_rtt"]["applicable"], False)
                self.assertIsNone(sc["extra_rtt"]["measured_rtt_ms"])
                self.assertIn("unavailable", sc["extra_rtt"]["reason"])

    def test_large_message_classified_with_no_finite_slowdowns(self):
        import csv
        run_dir = self.new_run("large_message")
        self.mutate_50ms_client_durations(run_dir, KYBER, self.DURATIONS)
        summary = self.analyze(run_dir)

        # ---- scenario block -------------------------------------------------
        sc = self.scenario(summary, KYBER, "rtt_50ms")
        self.assertEqual(sc["status"], "large_message",
                         "observed_rtts > 1.5 at measured RTT 50.08 ms must be classified large_message")
        self.assertEqual(sc.get("classification"), "large_message")
        self.assertIsNone(sc.get("failure_reason"),
                          "large_message is a transport classification, not a handshake failure")
        support.assert_close(self, sc.get("observed_rtts"), self.EXPECTED_RTTS,
                             msg="observed_rtts = median(client duration) / measured RTT")
        extra = sc.get("extra_rtt") or {}
        self.assertIs(extra.get("applicable"), True)
        self.assertEqual(extra.get("classification"), "large_message")
        support.assert_close(self, extra.get("observed_rtts"), self.EXPECTED_RTTS)
        support.assert_close(self, extra.get("median_client_handshake_ns"), self.MEDIAN)
        support.assert_close(self, extra.get("median_client_handshake_ms"), 96.5)
        support.assert_close(self, extra.get("measured_rtt_ms"), self.RTT_50_MS)
        self.assertEqual(extra.get("rtt_source"), "rtt_actual.mean_ms")
        support.assert_close(self, extra.get("threshold_rtt_multiple"), 1.5)
        support.assert_close(self, extra.get("min_measured_rtt_ms"), 5.0)
        self.assertTrue(extra.get("reason"))
        self.assertEqual(extra.get("n"), 4)
        # Stats and validity are retained: the handshake completed (no errors).
        self.assertEqual(sc["client"]["n"], 4)
        support.assert_close(self, sc["client"]["median_ns"], self.MEDIAN)
        self.assertEqual(sc["errors"]["total"], 0)
        self.assertEqual(sc["records"], {"client": 5, "server": 5, "warmup": 1, "measured": 4})

        # ---- group block ----------------------------------------------------
        node = summary["tls"]["groups"][KYBER]
        self.assertEqual(node["status"], "large_message",
                         "group status must be large_message when its only 50ms scenario is flagged (0ms stays ok)")
        self.assertEqual(node.get("classification"), "large_message")
        self.assertIsNone(node.get("failure_reason"), "failure_reason stays null for large_message")
        lm = node.get("large_message") or {}
        self.assertIn("rtt_50ms", lm.get("scenarios") or [], f"group.large_message.scenarios: {lm}")
        self.assertTrue(lm.get("reason"))
        self.assertTrue(node.get("large_message_reason"))
        self.assertIn("rtt_50ms", node.get("observed_rtts") or {})
        support.assert_close(self, node["observed_rtts"]["rtt_50ms"], self.EXPECTED_RTTS)
        # 0 ms remains ok and is never flagged.
        sc0 = self.scenario(summary, KYBER, SCEN)
        self.assertEqual(sc0["status"], "ok")
        self.assertIsNone(sc0.get("observed_rtts"))
        self.assertIs((sc0.get("extra_rtt") or {}).get("applicable"), False)

        # ---- tls.large_message list (visible, with full evidence) ----------
        tls_lm = summary["tls"].get("large_message") or []
        entry = next((e for e in tls_lm if e.get("group") == KYBER and e.get("scenario") == "rtt_50ms"), None)
        self.assertIsNotNone(entry, f"kyber768/rtt_50ms missing from tls.large_message: {tls_lm[:3]}")
        self.assertEqual(entry.get("status"), "large_message")
        self.assertEqual(entry.get("classification"), "large_message")
        support.assert_close(self, entry.get("observed_rtts"), self.EXPECTED_RTTS)
        for key in ("group", "scenario", "algorithm", "family", "category", "median_client_handshake_ns",
                    "median_client_handshake_ms", "measured_rtt_ms", "rtt_source", "threshold_rtt_multiple",
                    "min_measured_rtt_ms", "reason", "handshake_wire_bytes_median",
                    "handshake_message_bytes_median", "clienthello_bytes_median", "n"):
            self.assertIn(key, entry, f"tls.large_message entry missing {key}")
        self.assertEqual(entry.get("n"), 4)
        self.assertIsNotNone(entry.get("handshake_wire_bytes_median"))
        self.assertIsNotNone(entry.get("clienthello_bytes_median"))
        # Only the crafted group is flagged; the other 50ms groups are 1-RTT.
        flagged = {(e.get("group"), e.get("scenario")) for e in tls_lm}
        self.assertEqual(flagged, {(KYBER, "rtt_50ms")})
        # Normalized policy retained for recompute.
        policy = summary["tls"].get("extra_rtt") or {}
        self.assertIs(policy.get("enabled"), True)
        support.assert_close(self, policy.get("threshold_rtt_multiple"), 1.5)
        support.assert_close(self, policy.get("min_measured_rtt_ms"), 5.0)
        self.assertEqual(policy.get("classification"), "large_message")

        # ---- slowdowns: no finite S_* for the flagged scenario --------------
        sd = self.slowdown(summary, KYBER, "rtt_50ms")
        self.assertEqual(sd["status"], "large_message")
        for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                    "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertIsNone(sd.get(key), f"large_message {key} must be null (never a finite ratio)")
        note = str(sd.get("note") or "")
        self.assertIn("large_message", note.lower())
        self.assertIn("observed_rtts", note.lower())
        self.assertIn("1.5", note)
        self.assertIn("extra rtt", note.lower())
        # 0 ms slowdowns for the same group stay fully computed.
        sd0 = self.slowdown(summary, KYBER, SCEN)
        self.assertEqual(sd0["status"], "ok")
        for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                    "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertIsNotNone(sd0.get(key), f"0ms {key} must remain finite for the large_message group")
        # Other 50 ms groups remain ok with finite core ratios.
        for group in ("x25519", "hqc128", "p384_kyber768"):
            other = self.slowdown(summary, group, "rtt_50ms")
            self.assertEqual(other["status"], "ok", f"{group}: 1-RTT 50ms group must stay ok")
            self.assertIsNotNone(other["S_time"])

        # ---- slowdowns.csv ---------------------------------------------------
        with open(run_dir / "slowdowns.csv", newline="", encoding="utf-8") as fh:
            rows = {(r["scenario"], r["group"]): r for r in csv.DictReader(fh)}
        row = rows[("rtt_50ms", KYBER)]
        self.assertEqual(row["status"], "large_message")
        for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                    "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertEqual(row[key], "", f"large_message row must have empty {key}")
        self.assertIn("large_message", row["note"].lower())
        self.assertEqual(rows[("rtt_0ms", KYBER)]["status"], "ok")
        for key in ("S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                    "S_bytes", "S_mem_peak_rss", "S_mem_heap"):
            self.assertNotEqual(rows[("rtt_0ms", KYBER)][key], "")

        # ---- summary.csv -----------------------------------------------------
        with open(run_dir / "summary.csv", newline="", encoding="utf-8") as fh:
            srows = list(csv.DictReader(fh))

        def find(**conds):
            return [r for r in srows if all(r.get(k) == str(v) for k, v in conds.items())]

        # New tls_observed_rtts rows (50ms only; none at 0ms).
        obs = find(benchmark="tls", operation="tls_observed_rtts")
        self.assertTrue(obs, "summary.csv must contain tls_observed_rtts rows for measured-RTT scenarios")
        self.assertTrue(all(r["scenario"] == "rtt_50ms" for r in obs),
                        "observed_rtts rows must exist only for scenarios where the check applies (50ms)")
        self.assertTrue(all(r["role"] == "client" for r in obs))
        self.assertTrue(all(r["unit"] == "rtt_multiple" for r in obs))
        kyber_obs = find(benchmark="tls", operation="tls_observed_rtts", group=KYBER, scenario="rtt_50ms")
        self.assertEqual(len(kyber_obs), 1, f"expected one observed_rtts row for kyber768, got {kyber_obs}")
        support.assert_close(self, float(kyber_obs[0]["median"]), self.EXPECTED_RTTS)
        self.assertEqual(kyber_obs[0]["status"], "large_message")
        self.assertEqual(kyber_obs[0]["n"], "4")
        # Timing rows for the flagged scenario retain stats but carry the scenario status.
        for role in ("client", "server"):
            trows = find(benchmark="tls", operation="tls_handshake", group=KYBER,
                         scenario="rtt_50ms", role=role)
            self.assertEqual(len(trows), 1)
            self.assertEqual(trows[0]["status"], "large_message",
                             f"{role}: timing row status should reflect the large_message scenario")
            self.assertEqual(trows[0]["n"], "4")
        c_row = find(benchmark="tls", operation="tls_handshake", group=KYBER, scenario="rtt_50ms", role="client")[0]
        support.assert_close(self, float(c_row["median"]), self.MEDIAN,
                             msg="client median must be retained despite large_message classification")
        # 0 ms timing rows are ok.
        for role in ("client", "server"):
            self.assertEqual(find(benchmark="tls", operation="tls_handshake", group=KYBER,
                                  scenario="rtt_0ms", role=role)[0]["status"], "ok")

        # ---- report ----------------------------------------------------------
        report = (run_dir / "report.md").read_text(encoding="utf-8")
        low = report.lower()
        self.assertIn("large_message", low.replace("large message", "large_message"))
        self.assertIn("observed_rtts", low)
        self.assertIn("kyber768", report)

    def test_threshold_is_strictly_greater_than_1_5(self):
        # 74.5 ms / 50.08 ms = 1.4876 <= 1.5 -> not flagged; 75.5 ms -> 1.5076 > 1.5 -> flagged.
        below = self.new_run("rtt_below_threshold")
        self.mutate_50ms_client_durations(below, KYBER, (74_400_000, 74_500_000, 74_500_000, 74_600_000))
        summary_below = self.analyze(below)
        sc_below = self.scenario(summary_below, KYBER, "rtt_50ms")
        self.assertEqual(sc_below["status"], "ok")
        support.assert_close(self, sc_below.get("observed_rtts"), 74_500_000 / 50_080_000.0)
        self.assertLess(sc_below["observed_rtts"], 1.5)
        self.assertEqual(self.slowdown(summary_below, KYBER, "rtt_50ms")["status"], "ok")
        self.assertIsNotNone(self.slowdown(summary_below, KYBER, "rtt_50ms")["S_time"])

        above = self.new_run("rtt_above_threshold")
        self.mutate_50ms_client_durations(above, KYBER, (75_400_000, 75_500_000, 75_500_000, 75_600_000))
        summary_above = self.analyze(above)
        sc_above = self.scenario(summary_above, KYBER, "rtt_50ms")
        self.assertEqual(sc_above["status"], "large_message")
        support.assert_close(self, sc_above.get("observed_rtts"), 75_500_000 / 50_080_000.0)
        self.assertGreater(sc_above["observed_rtts"], 1.5)
        self.assertEqual(self.slowdown(summary_above, KYBER, "rtt_50ms")["status"], "large_message")

    def test_extra_rtt_check_inapplicable_at_0ms_even_for_slow_handshake(self):
        """A slow 0 ms handshake is not flagged: measured RTT 0.05 ms < min_measured_rtt_ms 5 ms."""
        run_dir = self.new_run("low_rtt_slow_handshake")
        path = self.tls_path(run_dir, "hqc128", "client", "rtt_0ms")
        state = {"i": 0}
        durations = (10_000_000, 11_000_000, 12_000_000, 13_000_000)  # median 11.5 ms vs 0.05 ms RTT

        def apply(rec):
            if rec.get("phase") == "measure":
                rec["duration_ns"] = durations[state["i"]]
                state["i"] += 1
            return rec

        self.rewrite(path, apply)
        summary = self.analyze(run_dir)
        sc = self.scenario(summary, "hqc128", SCEN)
        self.assertEqual(sc["status"], "ok",
                         "0 ms measured RTT is below min_measured_rtt_ms: extra-RTT check is inapplicable")
        self.assertIsNone(sc.get("observed_rtts"))
        extra = sc.get("extra_rtt") or {}
        self.assertIs(extra.get("applicable"), False)
        self.assertTrue(extra.get("reason"))
        node = summary["tls"]["groups"]["hqc128"]
        self.assertEqual(node["status"], "ok")
        self.assertIsNone(node.get("large_message"))
        sd = self.slowdown(summary, "hqc128", SCEN)
        self.assertEqual(sd["status"], "ok")
        self.assertIsNotNone(sd["S_time"])
        support.assert_close(self, sd["S_time"], 11_500_000 / 1_450_000)
        self.assertEqual(summary["tls"].get("large_message") or [], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
