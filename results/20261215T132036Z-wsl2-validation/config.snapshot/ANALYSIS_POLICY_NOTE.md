# Analysis-policy update note (post-run, analysis-only)

<!-- Written by orchestration (orch-dev) per lead instruction after the timing run completed. -->

- Run: `20261215T132036Z-wsl2-validation`
- Note written (UTC): 2026-12-15T13:45:58Z
- Scope: **analysis-only**; raw timings, raw RTT measurements and every raw JSONL/process file are **unmodified**.

## What changed

After the timing run finished, the assignment's extra-round-trip requirement was implemented as a new
analysis policy block in `config/bench.yaml` (`analysis.extra_rtt`):

- measured RTT at the scenario is taken from the actual ping measurement (`metadata.scenarios.<id>.rtt_actual`);
- `observed_rtts = median(client TLS handshake duration) / measured mean RTT`;
- at scenarios with measured RTT >= `min_measured_rtt_ms` (5 ms) — i.e. `rtt_50ms`, measured mean 
  50.14 ms — a group whose `observed_rtts` exceeds `threshold_rtt_multiple` (1.5) is classified
  `large_message` / extra RTT: the handshake completed (TLS 1.3, target group, no HRR, no resumption),
  but needed extra round trip(s), so it receives **no finite slowdown ratio** at that scenario;
- at `rtt_0ms` the measured RTT (~0.03 ms) is below the threshold, so the test is inapplicable and the
  0 ms slowdowns remain valid even for large-message groups.

Delivery evidence for the threshold: at `rtt_50ms` the max non-flagged `observed_rtts` was ~1.31
(`p521_ntru_hrss1373`) and the min flagged was ~2.06 (HQC/Frodo family); 24 groups (HQC/Frodo + their
hybrids) are expected to be classified `large_message`. Recorded per-group values are retained in
`summary.json` for audit and recomputation.

No timing, scenario, KEM, TLS, memory, affinity or path parameter was changed. The diff between the
run-time snapshot and the analysis snapshot contains only the new `analysis.extra_rtt` block
(27 added lines, 0 removed lines).

## Files and SHA-256

| File | SHA-256 | Role |
|---|---|---|
| `config.snapshot/bench.run-time.yaml` | `ebead4c3ed09ce5c2016de1ce68ba97cdac2ff963a6e876f0deb1f5fc21fc742` | verbatim run-time snapshot of `config/bench.yaml` (does not contain `extra_rtt`) |
| `config.snapshot/bench.yaml` | `6e5758b11dc4db389367094335594bf2f7ce7133806fa42fed99b93db2e963ed` | analysis snapshot installed for re-aggregation (current repo `config/bench.yaml`, includes `analysis.extra_rtt`) |
| `config/bench.yaml` (repo) | `6e5758b11dc4db389367094335594bf2f7ce7133806fa42fed99b93db2e963ed` | repository config at update time; identical to `config.snapshot/bench.yaml` |
| `metadata.json` (before update) | `b6ecc508ce18203685126cb6fff432e88b939a1911263be407c6179fcfa31272` | metadata as written by the run |
| `metadata.json` (after update) | `bbc3e04b208f4ce27953d7b0cc0eb01d5f24623ff22c2134f16b61a6a03a1e8e` | metadata plus `post_run_analysis_policy_update` and updated `config.snapshots` |
| `manifest.json` (before update) | `9a01636efb9e6fc30f8e2ccde473e6957cb13f9dc2a5ad12a1011b00fe2de88e` | manifest before the policy update; refreshed after re-aggregation |

## Raw data untouched

- All 1330 files under `raw/` were re-hashed against the pre-update `manifest.json`: 0 mismatches.
- `raw/tls/<scenario>/<group>/{timing,heap_probe,long_run}.*`, `raw/kem/<algo>/*`, `raw/rtt/*.json` were not edited.
- `metadata.scenarios.rtt_50ms` remains `status: ok`, `required: false`, `required_source: "optional scenario"`,
  with measured RTT mean 50.14 ms (min 50.099 / max 50.214, 10 packets, within tolerance 10 ms).
- The run-time `/proc`-level environment, CPU affinity, certificate and toolchain metadata are unchanged.

## Re-aggregation

```bash
./pqbench analyze --run-dir results/20261215T132036Z-wsl2-validation
```

This re-reads raw JSONL + `config.snapshot/bench.yaml` (updated analysis policy), rewrites
`summary.json`, `summary.csv`, `slowdowns.csv`, `report.md` and `figures/*.png`, and refreshes
`manifest.json` (orchestration refreshes the manifest after the analysis rerun).

Provenance of this update is also recorded in `metadata.json` under
`post_run_analysis_policy_update`.
