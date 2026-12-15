"""Real KEM harness correctness, memory-probe, budget and RSS tests.

Runs the real ``build/bench/bin/kem_bench`` against the pinned liboqs 0.7.2
toolchain.  Skipped with an explicit reason when the toolchain/harness is not
present; a failure of the real harness is never silently skipped.
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
import unittest
from pathlib import Path

import support

#: Independent expected sizes for liboqs 0.7.2 (from the pinned headers
#: /opt/pqbench/liboqs-0.7.2/include/oqs/kem_*.h; not read from the harness).
EXPECTED_SIZES = {
    "Kyber768": {
        "public_key_bytes": 1184, "secret_key_bytes": 2400,
        "ciphertext_bytes": 1088, "shared_secret_bytes": 32,
    },
    "HQC-128": {
        "public_key_bytes": 2249, "secret_key_bytes": 2289,
        "ciphertext_bytes": 4481, "shared_secret_bytes": 64,
    },
    "BIKE-L1": {
        "public_key_bytes": 1541, "secret_key_bytes": 5223,
        "ciphertext_bytes": 1573, "shared_secret_bytes": 32,
    },
    "Classic-McEliece-348864": {
        "public_key_bytes": 261120, "secret_key_bytes": 6452,
        "ciphertext_bytes": 128, "shared_secret_bytes": 32,
    },
}
OPS = ("keygen", "encaps", "decaps")


class _KEMBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.require_toolchain(cls, "kem_bench")
        try:
            from pqbench import schema  # noqa: F401
            cls.schema = schema
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"python/pqbench.schema not importable: {type(exc).__name__}: {exc}") from exc
        cls.inventory = support.algorithms_inventory()
        cls.inv_kems = support.inventory_kems(cls.inventory)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="pqbench-kem-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    # -- runners -----------------------------------------------------------
    def run_kem(self, alg, *, warmup=1, iterations=2, operations="keygen,encaps,decaps",
                time_budget=None, single=True, memory_probe=False, preload=False,
                extra=(), jsonl_name="timing.jsonl", process_name="timing.process.json",
                timeout=180, run_id="unittest-kem", expect_rc=0, check_rc=True):
        d = self.tmp / f"{alg}-{len(list(self.tmp.iterdir()))}"
        d.mkdir(parents=True, exist_ok=True)
        jsonl = d / jsonl_name
        proc_path = d / process_name
        meta = self.inv_kems.get(alg) or {}
        cmd = [
            str(support.bin_path("kem_bench")),
            "--algorithm", alg,
            "--operations", operations,
            "--warmup", str(warmup),
            "--iterations", str(iterations),
            "--jsonl", str(jsonl),
            "--process-json", str(proc_path),
            "--run-id", run_id,
            "--profile", support.DEFAULT_PROFILE,
            "--environment-class", "wsl2",
            "--tool-version", "1.0.0",
        ]
        if single:
            cmd.append("--single-algorithm")
        if memory_probe:
            cmd.append("--memory-probe")
        if time_budget is not None:
            cmd += ["--time-budget", str(time_budget)]
        if meta.get("family"):
            cmd += ["--family", str(meta["family"])]
        if meta.get("category"):
            cmd += ["--category", str(meta["category"])]
        cmd += [str(x) for x in extra]
        env = support.harness_env()
        if preload:
            env["LD_PRELOAD"] = str(support.bin_path("libmemcount.so"))
        proc = subprocess.run(
            cmd, cwd=str(support.REPO_ROOT), env=env,
            capture_output=True, text=True, errors="replace", timeout=timeout,
        )
        if check_rc:
            self.assertEqual(
                proc.returncode, expect_rc,
                f"kem_bench {alg} expected exit {expect_rc}, got {proc.returncode}\n"
                f"cmd: {' '.join(cmd)}\n--- stdout ---\n{proc.stdout[-1500:]}\n--- stderr ---\n{proc.stderr[-2500:]}",
            )
        records = support.read_jsonl_strict(jsonl) if jsonl.is_file() and jsonl.stat().st_size else []
        process = support.read_json_strict(proc_path) if proc_path.is_file() and proc_path.stat().st_size else None
        return proc, records, process, d

    # -- assertions --------------------------------------------------------
    def assert_schema(self, records, process):
        for i, rec in enumerate(records):
            issues = self.schema.validate_sample_record(rec)
            self.assertEqual(issues, [], f"sample record {i} schema issues: {issues}: {rec}")
        if process is not None:
            issues = self.schema.validate_process_record(process)
            self.assertEqual(issues, [], f"process JSON schema issues: {issues}: {process}")

    def assert_validation_record(self, rec, alg, sizes):
        self.assertEqual(rec.get("schema_version"), "1.0")
        self.assertEqual(rec.get("record_type"), "validation")
        self.assertEqual(rec.get("benchmark"), "kem")
        self.assertEqual(rec.get("algorithm"), alg)
        self.assertEqual(rec.get("operation"), "self_test")
        self.assertEqual(rec.get("phase"), "validation")
        self.assertEqual(rec.get("role"), "single")
        self.assertEqual(rec.get("status"), "ok")
        self.assertIs(rec.get("ok"), True)
        self.assertIsNone(rec.get("error"))
        self.assertIs(rec.get("timing_instrumented"), False)
        checks = rec.get("checks") or {}
        for key in ("keypair_ok", "encaps_ok", "decaps_ok", "ss_equal", "sizes_match"):
            self.assertIs(checks.get(key), True, f"validation check {key} must be true: {checks}")
        for field, expected in sizes.items():
            self.assertEqual(rec.get(field), expected,
                             f"{alg} {field}: expected {expected} (liboqs 0.7.2), got {rec.get(field)}")
        self.assertTrue(support.is_number(rec.get("duration_ns")) and rec["duration_ns"] > 0)
        self.assertTrue(support.is_number(rec.get("cpu_ns")) and rec["cpu_ns"] >= 0)

    def assert_timing_run(self, alg, records, process, *, warmup, iterations, operations=OPS):
        sizes = EXPECTED_SIZES[alg]
        self.assertGreaterEqual(len(records), 1)
        self.assert_validation_record(records[0], alg, sizes)
        samples = records[1:]
        self.assertTrue(all(r.get("record_type") == "sample" for r in samples))
        # Per-operation counts, phases and shared-secret checks.
        for op in operations:
            op_records = [r for r in samples if r.get("operation") == op]
            measured = [r for r in op_records if r.get("phase") == "measure"]
            warm = [r for r in op_records if r.get("phase") == "warmup"]
            self.assertEqual(len(warm), warmup, f"{alg}/{op}: warmup count")
            self.assertEqual(len(measured), iterations, f"{alg}/{op}: measured count")
            self.assertEqual(len(op_records), warmup + iterations, f"{alg}/{op}: total sample count")
            for r in op_records:
                self.assertEqual(r.get("benchmark"), "kem")
                self.assertEqual(r.get("algorithm"), alg)
                self.assertEqual(r.get("role"), "single")
                self.assertIs(r.get("ok"), True, f"{alg}/{op} sample not ok: {r}")
                self.assertEqual(r.get("status"), "ok")
                self.assertIsNone(r.get("error"))
                self.assertIs(r.get("timing_instrumented"), False)
                self.assertEqual((r.get("checks") or {}).get("ss_equal"), True,
                                 f"{alg}/{op}: per-sample shared-secret check must be true: {r.get('checks')}")
                for field in ("duration_ns", "cpu_ns"):
                    self.assertTrue(support.is_number(r.get(field)) and r[field] >= 0,
                                    f"{alg}/{op}: {field} must be a non-negative number: {r.get(field)!r}")
                self.assertGreater(r["duration_ns"], 0, f"{alg}/{op}: duration_ns must be positive")
            # Independent R7 statistics from raw measured samples.
            vals = [r["duration_ns"] for r in measured]
            stats = support.r7_stats(vals)
            self.assertEqual(stats["n"], iterations)
            self.assertLessEqual(stats["min"], stats["median"])
            self.assertLessEqual(stats["median"], stats["p95"])
            self.assertLessEqual(stats["p95"], stats["p99"])
            self.assertLessEqual(stats["p99"], stats["max"])
            self.assertGreaterEqual(stats["mean"], stats["min"] - 1e-9)
            self.assertLessEqual(stats["mean"], stats["max"] + 1e-9)
            self.assertTrue(all(math.isfinite(stats[k]) for k in ("median", "p95", "p99", "min", "max", "mean")))
            # Warmup values are not part of the measured statistics.
            warm_vals = [r["duration_ns"] for r in warm]
            self.assertEqual(len(warm_vals), warmup)
            if warmup and vals and warm_vals:
                self.assertNotEqual(stats["n"], len(vals) + len(warm_vals),
                                    "measured statistics must exclude warmup samples")
        # Process metadata.
        self.assertIsNotNone(process, "process JSON must be written")
        self.assert_schema(records, process)
        self.assertEqual(process.get("benchmark"), "kem")
        self.assertEqual(process.get("role"), "single")
        self.assertEqual(process.get("program"), "kem_bench")
        self.assertEqual(process.get("status"), "ok")
        self.assertEqual(process.get("exit_code"), 0)
        self.assertIsNone(process.get("error"))
        rss = process.get("rss") or {}
        self.assertIs(rss.get("valid"), True, "single-algorithm process must attribute RSS (rss.valid=true)")
        for key in ("baseline_kib", "peak_kib", "end_kib"):
            self.assertTrue(support.is_number(rss.get(key)) and rss[key] > 0, f"rss.{key} must be positive: {rss}")
        self.assertGreaterEqual(rss["peak_kib"], rss["baseline_kib"],
                                f"peak RSS ({rss['peak_kib']}) should be >= baseline ({rss['baseline_kib']})")
        details = process.get("details") or {}
        self.assertEqual(details.get("algorithm"), alg)
        self.assertIs(details.get("single_algorithm"), True)
        self.assertIs(details.get("rss_valid"), True)
        self.assertIs(details.get("budget_exhausted"), False)
        ops = {o.get("operation"): o for o in (details.get("operations") or []) if isinstance(o, dict)}
        for op in operations:
            self.assertIn(op, ops, f"process details.operations missing {op}")
            self.assertEqual(ops[op].get("n"), iterations, f"{alg}/{op}: process n")
            self.assertEqual(ops[op].get("warmup_completed"), warmup, f"{alg}/{op}: warmup completed")
            self.assertIs(ops[op].get("budget_exhausted"), False)
        return samples


class KEMInventoryAndSizes(_KEMBase):
    def test_list_is_pure_json_with_expected_sizes(self):
        proc = subprocess.run(
            [str(support.bin_path("kem_bench")), "--list"],
            cwd=str(support.REPO_ROOT), env=support.harness_env(),
            capture_output=True, text=True, errors="replace", timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        entries = json.loads(proc.stdout)  # stdout must be pure JSON
        self.assertIsInstance(entries, list)
        self.assertEqual(len(entries), 44, "liboqs 0.7.2 exposes 44 KEMs in this build")
        names = [e.get("name") for e in entries]
        self.assertEqual(len(names), len(set(names)), "duplicate KEM names")
        self.assertTrue(all(e.get("enabled") is True for e in entries), "all listed KEMs should be enabled")
        for alg, sizes in EXPECTED_SIZES.items():
            self.assertIn(alg, names, f"expected KEM {alg} in liboqs list")
            entry = next(e for e in entries if e.get("name") == alg)
            for field, expected in sizes.items():
                self.assertEqual(entry.get(field), expected,
                                 f"{alg} {field}: harness list disagrees with liboqs 0.7.2 headers")
        mceliece = [n for n in names if str(n).startswith("Classic-McEliece-")]
        self.assertEqual(len(mceliece), 10, f"expected 10 Classic-McEliece parameter sets, got {mceliece}")


class KEMCorrectness(_KEMBase):
    def test_kyber768_lattice_correctness_and_stats(self):
        proc, records, process, _ = self.run_kem("Kyber768", warmup=1, iterations=3, time_budget=20)
        samples = self.assert_timing_run("Kyber768", records, process, warmup=1, iterations=3)
        # Every shared-secret check is true (validation + all warmup/measured samples).
        self.assertTrue(all((r.get("checks") or {}).get("ss_equal") is True for r in samples))
        # Family/category metadata came from config/inventory, not from C.
        meta = self.inv_kems.get("Kyber768") or {}
        if meta:
            self.assertEqual(records[0].get("family"), meta.get("family"))
            self.assertEqual(records[0].get("category"), meta.get("category"))

    def test_hqc128_code_based_correctness_and_stats(self):
        proc, records, process, _ = self.run_kem("HQC-128", warmup=1, iterations=2, time_budget=20)
        self.assert_timing_run("HQC-128", records, process, warmup=1, iterations=2)
        meta = self.inv_kems.get("HQC-128") or {}
        if meta:
            self.assertEqual(records[0].get("family"), "code")
            self.assertEqual(records[0].get("family"), meta.get("family"))

    def test_bike_l1_code_based_correctness(self):
        proc, records, process, _ = self.run_kem("BIKE-L1", warmup=1, iterations=2, time_budget=20)
        self.assert_timing_run("BIKE-L1", records, process, warmup=1, iterations=2)
        self.assertEqual(records[0].get("family"), "code")

    def test_kyber768_raw_stats_match_aggregator(self):
        """Independent R7 stats from raw measured samples == analyze-run summary."""
        support.ensure_python_path()
        try:
            from pqbench.analysis import analyze_run
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"pqbench.analysis not importable: {type(exc).__name__}: {exc}")
        _, records, process, _ = self.run_kem("Kyber768", warmup=2, iterations=4, time_budget=20)
        run_dir = self.tmp / "raw-run"
        kem_dir = run_dir / "raw" / "kem" / "Kyber768"
        kem_dir.mkdir(parents=True)
        (kem_dir / "timing.jsonl").write_text(
            "\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
        (kem_dir / "timing.process.json").write_text(json.dumps(process), encoding="utf-8")
        summary = analyze_run(run_dir, make_figures=False)
        alg = summary["kem"]["algorithms"]["Kyber768"]
        self.assertEqual(alg.get("status"), "ok")
        self.assertEqual(alg["validation"]["self_test_ok"], True)
        self.assertEqual(alg["validation"]["measured_samples_verified"], 4 * 3)
        self.assertEqual(alg["validation"]["warmup_samples_verified"], 2 * 3)
        for op in OPS:
            measured = [r["duration_ns"] for r in records
                        if r.get("record_type") == "sample" and r.get("operation") == op
                        and r.get("phase") == "measure" and r.get("ok") is True]
            expected = support.r7_stats(measured)
            op_stats = alg["operations"][op]
            self.assertEqual(op_stats["n"], 4, f"{op}: n")
            for key in ("median", "p95", "p99", "min", "max", "mean"):
                support.assert_close(self, op_stats.get(f"{key}_ns"), expected[key],
                                     msg=f"Kyber768/{op}/{key}: summary must match independent R7")
            # Warmup values (if included) would change the mean/n; n=4 proves exclusion.
            all_vals = [r["duration_ns"] for r in records
                        if r.get("record_type") == "sample" and r.get("operation") == op
                        and r.get("ok") is True]
            self.assertGreater(len(all_vals), len(measured), "warmup samples should exist in raw data")


class KEMKemOnly(_KEMBase):
    def test_classic_mceliece_kem_only_and_not_tls_exposed(self):
        proc, records, process, _ = self.run_kem(
            "Classic-McEliece-348864", warmup=1, iterations=1, time_budget=30, timeout=240,
        )
        self.assert_timing_run("Classic-McEliece-348864", records, process, warmup=1, iterations=1)
        alg = "Classic-McEliece-348864"
        # 1) Inventory must record it as KEM-only (not exposed as a TLS group).
        inv = self.inventory
        if inv is not None:
            meta = self.inv_kems.get(alg) or {}
            self.assertIsNotNone(meta, f"{alg} missing from inventory")
            self.assertEqual(meta.get("tls_status"), "not_exposed_by_provider", meta)
            self.assertIsNone(meta.get("tls_name"), "Classic McEliece must not map to a TLS group name")
            tls_groups = meta.get("tls_groups")
            self.assertIn(tls_groups, ([], None), f"Classic McEliece tls_groups must be empty: {tls_groups}")
        else:
            self.skipTest("inventory not generated yet; TLS-exposure assertion needs config/algorithms.yaml "
                          "(or run tests after discovery)")
        # 2) Live provider capability list must not contain any McEliece group.
        if support.have_binary("tls_bench"):
            entries = support.list_groups_via_harness()
            self.assertIsNotNone(entries, "tls_bench --list-groups failed")
            names = [e["group"] for e in entries]
            self.assertFalse(any("mceliece" in n.lower() for n in names),
                             "provider must not expose a Classic-McEliece TLS group")
        else:
            self.skipTest("tls_bench not built; live TLS-group exclusion check unavailable")


class KEMMemoryProbe(_KEMBase):
    def test_memory_probe_with_ld_preload(self):
        if not support.have_binary("libmemcount.so"):
            self.skipTest(f"{support.bin_path('libmemcount.so')} not built: LD_PRELOAD memory probe unavailable")
        proc, records, process, _ = self.run_kem(
            "Kyber768", warmup=1, iterations=1, memory_probe=True, preload=True,
            jsonl_name="memory.jsonl", process_name="memory.process.json",
            time_budget=20,
        )
        self.assertGreaterEqual(len(records), 1)
        self.assert_validation_record(records[0], "Kyber768", EXPECTED_SIZES["Kyber768"])
        samples = records[1:]
        by_op = {op: [r for r in samples if r.get("operation") == op] for op in OPS}
        for op, op_records in by_op.items():
            self.assertEqual(len(op_records), 2, f"{op}: expected 1 warmup + 1 measured memory sample")
            phases = sorted(r.get("phase") for r in op_records)
            self.assertEqual(phases, ["measure", "warmup"])
            for r in op_records:
                self.assertIs(r.get("timing_instrumented"), True,
                              f"{op}: memory-probe samples must be flagged timing_instrumented=true")
                self.assertIs(r.get("ok"), True)
                self.assertEqual(r.get("status"), "ok")
                self.assertEqual((r.get("checks") or {}).get("ss_equal"), True)
                for field in ("heap_baseline_bytes", "heap_peak_bytes", "heap_peak_delta_bytes",
                              "heap_alloc_bytes_total", "heap_alloc_count",
                              "heap_free_bytes_total", "heap_live_bytes_after", "rss_kib"):
                    self.assertIn(field, r, f"{op}: memory probe record missing {field}")
                    self.assertTrue(support.is_number(r[field]) and r[field] >= 0,
                                    f"{op}: {field} must be a non-negative number: {r[field]!r}")
                self.assertEqual(r["heap_peak_delta_bytes"], r["heap_peak_bytes"] - r["heap_baseline_bytes"],
                                 f"{op}: heap_peak_delta_bytes must equal peak - baseline")
                self.assertGreater(r["rss_kib"], 0, f"{op}: rss_kib must be positive")
            measured = next(r for r in op_records if r.get("phase") == "measure")
            self.assertGreater(measured["heap_alloc_count"], 0,
                               f"{op}: libmemcount must observe allocations around the Kyber768 call")
            self.assertGreater(measured["heap_alloc_bytes_total"], 0,
                               f"{op}: heap_alloc_bytes_total must be positive")
        self.assert_schema(records, process)
        self.assertEqual(process.get("status"), "ok")
        self.assertEqual(process.get("exit_code"), 0)
        hook = process.get("memory_hook") or {}
        self.assertIs(hook.get("loaded"), True, "memory_hook.loaded must be true under LD_PRELOAD")
        details = process.get("details") or {}
        self.assertEqual(details.get("mode"), "memory_probe")
        self.assertIs((details.get("memory_hook") or {}).get("available"), True)
        self.assertIs((details.get("memory_hook") or {}).get("required"), True)

    def test_memory_probe_without_ld_preload_exits_3(self):
        proc, records, process, _ = self.run_kem(
            "Kyber768", warmup=1, iterations=1, memory_probe=True, preload=False,
            jsonl_name="memory.jsonl", process_name="memory.process.json",
            expect_rc=3,
        )
        self.assertEqual(proc.returncode, 3)
        text = proc.stderr.lower()
        self.assertTrue("libmemcount" in text or "ld_preload" in text,
                        f"missing-hook error must mention libmemcount/LD_PRELOAD: {proc.stderr[-800:]}")
        self.assertIsNotNone(process, "process JSON should be written on memory-probe setup failure")
        self.assertEqual(process.get("status"), "failed")
        self.assertEqual(process.get("exit_code"), 3)
        self.assertIsNotNone(process.get("error"))
        self.assertIs((process.get("memory_hook") or {}).get("loaded"), False)
        measured = [r for r in records if r.get("phase") == "measure" and r.get("record_type") == "sample"]
        self.assertEqual(measured, [], "no measured samples may be emitted when the memory hook is missing")
        self.assertTrue(all(r.get("record_type") == "validation" or r.get("ok") is False for r in records))


class KEMAdaptiveBudget(_KEMBase):
    def test_time_budget_stops_before_iteration_cap(self):
        iterations = 100000
        proc, records, process, _ = self.run_kem(
            "HQC-128", operations="keygen", warmup=0, iterations=iterations, time_budget=0.2,
            jsonl_name="budget.jsonl", process_name="budget.process.json",
            timeout=120,
        )
        samples = [r for r in records if r.get("record_type") == "sample"]
        measured = [r for r in samples if r.get("phase") == "measure"]
        self.assertGreaterEqual(len(measured), 1, "at least one measured sample is required")
        self.assertLess(len(measured), iterations, "time budget must stop sampling before the iteration cap")
        self.assertIs(measured[-1].get("budget_exhausted"), True, "final measured sample must flag budget_exhausted")
        self.assertTrue(all(r.get("budget_exhausted") is False for r in measured[:-1]),
                        "only the final measured sample should be flagged budget_exhausted")
        self.assertEqual(samples, measured, "warmup=0 means only measured samples")
        details = process.get("details") or {}
        self.assertIs(details.get("budget_exhausted"), True, "process details must record budget_exhausted")
        ops = {o.get("operation"): o for o in (details.get("operations") or [])}
        self.assertEqual(ops["keygen"].get("n"), len(measured))
        self.assertIs(ops["keygen"].get("budget_exhausted"), True)
        self.assertEqual(ops["keygen"].get("warmup_completed"), 0)
        elapsed = ops["keygen"].get("elapsed_measure_ns")
        self.assertTrue(support.is_number(elapsed) and elapsed >= 150_000_000,
                        f"measured phase should run for about the 0.2 s budget, got {elapsed!r} ns")
        self.assertTrue(all(r.get("ok") is True for r in measured))
        self.assertEqual(process.get("status"), "ok")

    def test_tiny_budget_still_takes_one_sample(self):
        proc, records, process, _ = self.run_kem(
            "Kyber768", operations="encaps", warmup=0, iterations=1000, time_budget=0.000001,
            jsonl_name="tiny.jsonl", process_name="tiny.process.json",
        )
        measured = [r for r in records if r.get("record_type") == "sample" and r.get("phase") == "measure"]
        self.assertEqual(len(measured), 1, "minimum one measured sample even if it exceeds the budget")
        self.assertIs(measured[0].get("budget_exhausted"), True)
        ops = {o.get("operation"): o for o in ((process.get("details") or {}).get("operations") or [])}
        self.assertEqual(ops["encaps"].get("n"), 1)
        self.assertIs(ops["encaps"].get("budget_exhausted"), True)

    def test_iteration_cap_wins_over_generous_budget(self):
        proc, records, process, _ = self.run_kem(
            "Kyber768", operations="encaps", warmup=0, iterations=2, time_budget=100,
            jsonl_name="cap.jsonl", process_name="cap.process.json",
        )
        measured = [r for r in records if r.get("record_type") == "sample" and r.get("phase") == "measure"]
        self.assertEqual(len(measured), 2)
        self.assertTrue(all(r.get("budget_exhausted") is False for r in measured))
        self.assertIs((process.get("details") or {}).get("budget_exhausted"), False)


class KEMRSSAndErrors(_KEMBase):
    def test_single_algorithm_sets_rss_valid_true_multi_mode_false(self):
        # single-algorithm mode: attributable process RSS
        _, _, single_proc, _ = self.run_kem(
            "Kyber768", operations="encaps", warmup=0, iterations=1,
            jsonl_name="single.jsonl", process_name="single.process.json",
        )
        self.assertIs((single_proc.get("rss") or {}).get("valid"), True)
        self.assertIs((single_proc.get("details") or {}).get("rss_valid"), True)
        # Same one algorithm selected via --algorithm but without --single-algorithm:
        # process RSS is not attributable to one algorithm -> rss.valid=false.
        _, _, multi_proc, _ = self.run_kem(
            "Kyber768", operations="encaps", warmup=0, iterations=1, single=False,
            jsonl_name="multi.jsonl", process_name="multi.process.json",
        )
        self.assertIs((multi_proc.get("rss") or {}).get("valid"), False,
                      "rss.valid must be false unless --single-algorithm is used")
        self.assertIs((multi_proc.get("details") or {}).get("rss_valid"), False)
        self.assertEqual(multi_proc.get("status"), "ok")

    def test_unknown_algorithm_exit_3_and_failed_process_json(self):
        proc, records, process, _ = self.run_kem(
            "DefinitelyNotAKEM", warmup=1, iterations=1, expect_rc=3,
            jsonl_name="bad.jsonl", process_name="bad.process.json",
        )
        self.assertEqual(records, [], "no records for an unknown algorithm")
        self.assertIsNotNone(process, "process JSON must be written for an unknown algorithm")
        self.assertEqual(process.get("status"), "failed")
        self.assertEqual(process.get("exit_code"), 3)
        self.assertIsNotNone(process.get("error"))
        self.assertIn("not an enabled", proc.stderr.lower())

    def test_usage_errors_exit_2(self):
        cases = [
            ("unknown_flag", ["--definitely-not-a-flag"]),
            ("bad_operations", ["--algorithm", "Kyber768", "--operations", "sign"]),
            ("single_without_algorithm", ["--single-algorithm", "--iterations", "1"]),
            ("iterations_zero", ["--algorithm", "Kyber768", "--iterations", "0"]),
        ]
        for label, args in cases:
            with self.subTest(case=label):
                d = self.tmp / label
                d.mkdir()
                cmd = [str(support.bin_path("kem_bench")), *args,
                       "--jsonl", str(d / "t.jsonl"), "--process-json", str(d / "t.process.json")]
                proc = subprocess.run(cmd, cwd=str(support.REPO_ROOT), env=support.harness_env(),
                                      capture_output=True, text=True, errors="replace", timeout=60)
                self.assertEqual(proc.returncode, 2, f"{label}: expected exit 2, got {proc.returncode}\n{proc.stderr[-800:]}")
                self.assertTrue(proc.stderr.strip(), f"{label}: usage error must print a message")

    def test_self_test_runs_single_validation(self):
        # --self-test without --jsonl prints one validation JSON line on stdout.
        proc = subprocess.run(
            [str(support.bin_path("kem_bench")), "--self-test", "--algorithm", "Kyber768",
             "--run-id", "unittest-self-test", "--profile", support.DEFAULT_PROFILE,
             "--environment-class", "wsl2", "--tool-version", "1.0.0",
             "--family", "lattice", "--category", "pure_pq"],
            cwd=str(support.REPO_ROOT), env=support.harness_env(),
            capture_output=True, text=True, errors="replace", timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr[-1000:])
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 1, f"expected one validation JSON line on stdout, got {lines[:3]}")
        rec = json.loads(lines[0])
        self.assert_validation_record(rec, "Kyber768", EXPECTED_SIZES["Kyber768"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
