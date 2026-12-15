# pqbench test suite

Stdlib `unittest` verification suite for the PQ KEM TLS benchmark platform
(`docs/DESIGN_SPEC.md` section 5.7). No pytest dependency: only Python 3.10+,
`unittest`, PyYAML (config/inventory), and optionally matplotlib (figure checks).
Everything runs offline; real harness tests use the pinned toolchain under
`/opt/pqbench` and `build/bench/bin/`.

## How to run

From the repository root, in WSL2 (Ubuntu 24.04) or Linux:

```bash
cd /mnt/d/肥鱼工作区/pq-kem-tls-bench
PYTHONPATH=python python3 -m unittest discover -s tests -v
```

or with the wrapper (prints a pass/fail/skip summary and skip reasons):

```bash
scripts/run_tests.sh
# optional: scripts/run_tests.sh -v   /   PQB_TEST_LOG=/tmp/pq.log scripts/run_tests.sh
```

Notes:

- Run from the repository root; `tests/support.py` resolves the repo root and
  adds `python/` to `sys.path` itself, so `PYTHONPATH=python` is recommended but
  not strictly required for discovery from the root.
- No test needs network access. No test writes into `results/` or modifies
  production `config/`. Run artifacts go to temp directories; tests that need
  modified configuration copy `config/` to a temp dir.
- **Runtime budget:** full suite = 186 tests, ≈ 3.5–4 minutes on this host when
  run on its own (static/env/toolchain/discovery ≈ 10 s; synthetic + crafted
  invariants ≈ 2 min; real KEM/TLS/E2E ≈ 40 s; `test_delivered_run` including
  `verify_run.py` on the full delivered run ≈ 60 s; CLI error/netem/target
  failure tests ≈ 60 s). Running concurrently with another suite or a
  benchmark slows it down; no test starts a full-matrix discovery/50 ms run.
  Expected result on the delivered artifacts: **185 passed, 0 failed, 1 skipped**
  (the skip is the root-only real 50 ms netem test; missing-permission netem
  handling is covered by `test_cli_errors.NetemUnavailable`).
- Skipped capabilities are visible in the verbose output as
  `... skipped '<reason>'` and are echoed by `scripts/run_tests.sh`. A missing
  baseline harness (x25519) once the toolchain is present is a **failure**, never
  a skip.

## Test modules and coverage

| Module | Scope |
| --- | --- |
| `test_static_harness.py` | Generic-harness constraints: one `kem_bench` / one `tls_bench`, no per-algorithm/per-group source files or name branches, single timed region per harness (`timed_call`, `SSL_connect`/`SSL_accept`), provider-capability/`OQS_KEM` enumeration, shared `bench_common` schema/helpers, `CMakeLists` generic targets, config-only algorithm/group metadata (`Classic-McEliece-348864` not TLS-exposed). |
| `test_env_and_guard.py` | `classify_facts` for WSL2 (incl. `/run/systemd/container='wsl'` regression), container, windows-dev, bare-metal, VM, non-x86_64; `resolve_data_class` formal guard; native Windows refusal; `check_affinity`; config loading/validation errors (unknown/template profile, malformed YAML, bad affinity, bad scenario); env overrides (`PQ_BENCH_BUILD_DIR`, `PQ_BENCH_TOOLCHAIN_PREFIX`). |
| `test_cli_errors.py` | CLI exit codes: `version/--help`, unknown/template profile (2), malformed/invalid config (2), missing harness binaries via bogus `PQ_BENCH_BUILD_DIR` (3), formal guard on WSL2 (3, and 0 with `--allow-dev-environment` → `data_class=development-validation`, `formal_data=false`), non-empty run dir refused (2), unknown group/algorithm/scenario (2), `analyze` errors (2), target failure recorded + visible with `--strict` exit 5, netem missing-permission handling (exit 6; `--allow-missing-rtt` recorded skip; no fake RTT). |
| `test_kem_real.py` | Real `kem_bench` on Kyber768 (lattice), HQC-128 and BIKE-L1 (code), Classic-McEliece-348864 (KEM-only, inventory asserts not TLS-exposed): exact key/ciphertext/secret sizes (from liboqs 0.7.2 headers), validation self-test, per-sample shared-secret checks, sample counts, independent R7 stats, warmup exclusion, adaptive budget/time-budget cap, single-algorithm RSS validity vs multi mode, `--memory-probe` with `LD_PRELOAD=libmemcount.so` (heap fields, `timing_instrumented=true`, missing hook → exit 3), `--self-test`, usage errors (exit 2), unknown algorithm (exit 3). |
| `test_tls_smoke.py` | Real `tls_bench` smoke using **actual discovered group names** (`config/algorithms.yaml`, fallback live `--list-groups`): x25519 baseline (must pass), P-256 normalization (`negotiated_group="P-256"`, native `secp256r1`), pure lattice (prefers `kyber768`), pure code (prefers `hqc128`/`bikel1`), hybrid (prefers `p384_kyber768`/`x448_kyber768`). Verifies TLS 1.3, cipher, target group, no resumption/HRR/tickets/early data, single key share/group, cert verification, ClientHello/wire bytes > 0 and client↔server wire mirroring, client/server join on `connection_index`, process JSON/RSS. Bad group → exit 5 + `group_unavailable` raw records, no valid sample. Memory probe with libmemcount; missing hook → exit 3. |
| `test_tls_invariants.py` | Crafted-record unit tests on a copy of the synthetic fixture: HRR, resumption, timeout, wrong group, wrong version, ticket, early data, missing server side, extra key share, cipher-check failure are excluded and bucketed; all-measured-invalid → scenario failed + null slowdowns; any failed attempt in baseline invalidates the scenario (BASELINE FAILURE warning, null S_*); bytes-scope mismatch never mixes scopes (`S_bytes=null`); `run_id`/profile mismatch excluded (profile isolation); entire group foreign run → failed scenario. |
| `test_stats_synthetic.py` | Synthetic fixture (`tests/fixtures/`): exact R7 medians/p95/p99/min/max/mean, CPU/bytes, KEM memory, S_time/S_time_delta/S_cpu_client/S_cpu_server/S_bytes/S_mem_peak_rss/S_mem_heap, 50 ms scenario isolation, failed/skipped null handling, error buckets, per-profile isolation, `summary.csv` (spec-literal `operation=="memory"` rows + detail rows), `slowdowns.csv`, `report.md`, figures, independent reference comparison, `analyze` CLI regeneration and idempotency. |
| `test_e2e_pipeline.py` | Real small matrix via CLI (`run --no-discover`; x25519+kyber768+hqc128+p384_kyber768 @ rtt_0ms; Kyber768+HQC-128; 2 iterations/1 warmup; heap probes; no perf/long-run): run-dir layout, manifest hashes, metadata (data class/formal flag, toolchain pins + binary hashes, cert fingerprint vs `openssl x509`, measured RTT vs ping log, CPU affinity vs actual process JSON), config snapshots verbatim, raw schema & invariants, independent recomputation of stats and **every S_*** (one inline from raw, all via `tests/reference.py`), KEM summary vs reference, memory section vs raw heap probes, report/figures content, failure/skip visibility, `analyze` regeneration from raw. Optional real 50 ms netem test if root+tc/ip. |
| `test_delivered_run.py` | Read-only verification of the delivered full validation run under `results/` (if present; `PQB_DELIVERED_RUN` overrides): 92 benchmarked groups ok at rtt_0ms with finite S_*; at rtt_50ms 68 one-RTT ok groups (finite core S_*, `S_mem_heap=null` noted) + 24 extra-RTT `large_message` groups (observed_rtts > 1.5 independently recomputed from raw, no finite S_*, visible in `tls.large_message`, `slowdowns.csv` status `large_message` with empty S_*, `tls_observed_rtts` rows in `summary.csv`); KEM 44/44 + Classic-McEliece KEM-only; memory section (92 groups, heap probes); report/metadata/figure checks; manifest raw coverage + sampled hashes; `scripts/verify_run.py` PASS. Does not modify the run. |
| `test_discovery_inventory.py` | `config/algorithms.yaml` contract: 44 KEMs / 92 TLS groups, family rules, round-3 Kyber naming (not ML-KEM), McEliece KEM-only, Kyber768 groups, live `tls_bench --list-groups` == inventory (no hidden groups), sizes vs `kem_bench --list`; config-only extension: `discover --overrides` (temp) merges metadata for an existing KEM and records an override-only KEM as `not_available`/`discovered:false`, without C changes and without touching production config. |
| `test_toolchain_checks.py` | Read-only `scripts/build_toolchain.sh --check --no-smoke` and `scripts/build_bench.sh --check`: pass on a built toolchain, exit 1 on a bogus prefix/build dir, exit 2 on bad option/template profile. Never rebuilds or cleans. |

Helpers: `tests/support.py` (repo/CLI/harness helpers, skip reasons, independent
R7 implementation, JSONL readers) and `tests/reference.py` (independent raw →
statistics/slowdowns reimplementation used to cross-check `summary.json`).

## Skip policy

Toolchain-dependent tests skip with an explicit reason when `/opt/pqbench`,
`build/bench/bin/{kem_bench,tls_bench,libmemcount.so}` or the discovered
inventory (`config/algorithms.yaml`) are absent. On the intended WSL2
development host with a built toolchain and inventory, the only conditions that
legitimately skip are:

- `test_tls_smoke.TLSSmoke.test_p256_baseline_group_normalization` — if `P-256`
  is not in the discovered group list (it is in this toolchain).
- `test_e2e_pipeline.RTT50msReal.test_real_50ms_scenario` — requires root +
  `tc`/`ip`; non-root runs are covered by
  `test_cli_errors.NetemUnavailable` (exit 6 / recorded skip, no fake RTT).
- `test_tls_invariants`/`test_e2e_pipeline` calls that run when `matplotlib`
  is absent skip only the figure checks; plot generation itself is graceful.
- `test_delivered_run.DeliveredValidationRun` — skipped when no delivered full
  run exists under `results/` (fresh checkout); set `PQB_DELIVERED_RUN` to a
  run directory to verify a specific run.
- On non-WSL hosts, the WSL2 classification regression checks
  (`test_host_classification_prefers_wsl2_over_container`,
  `test_real_host_classification`) adapt or skip.

Baseline smoke failure (x25519), malformed raw records, wrong statistics,
hidden failures, or a formal-data claim under WSL2 are **test failures**, not
skips.

## What the tests do not cover (gaps / out of scope)

- Forcing a real HRR or session resumption through the harness: by design both
  sides configure exactly one group with tickets/session cache disabled, so HRR
  and resumption are verified with crafted records at the aggregation layer
  (`test_tls_invariants.py`), not by a real handshake.
- A full-matrix production run (all 92 groups, both RTT scenarios, long-run RSS,
  perf) is not re-run by the suite; E2E covers a representative 0 ms subset and
  `test_delivered_run.py` verifies the delivered full run read-only, including
  the extra-RTT/`large_message` classification at 50 ms and the optional real
  50 ms netem scenario (when root+tc/ip).
- Creating a real HRR / multi-RTT handshake via the harness is impossible by
  design; `test_tls_invariants.ExtraRttLargeMessage` crafts 50 ms client
  durations > 1.5x measured RTT to verify `large_message`, `observed_rtts`,
  `tls.large_message`, `tls_observed_rtts` CSV rows and null S_* semantics.
- `perf` hardware counters (graceful degradation to `available:false` is checked
  in metadata/report; PMU availability varies).
- Docker/Windows-native execution (documented separately by docs-dev); native
  Windows classification is unit-tested via injected facts.
- Certificate-mismatch / TCP-timeout failure injection at the TLS harness layer
  (failure record handling is covered at the aggregation layer with crafted
  records and by the bad-group/missing-hook early-failure paths).

## Environment

- WSL2 Ubuntu 24.04, WSL root not required for the default suite.
- Pinned toolchain: `oqs-3.2.0-alpha2__oqsprov-0.4.0` under `/opt/pqbench`
  (OpenSSL 3.2.0-alpha2, liboqs 0.7.2, oqs-provider 0.4.0).
- Harnesses: `build/bench/bin/{kem_bench,tls_bench,libmemcount.so}`; Python
  package `python/pqbench`; wrapper `./pqbench`.
- Optional Python deps: `PyYAML` (required for config/inventory tests),
  `matplotlib` (figure checks), `numpy` (not required by the tests).
