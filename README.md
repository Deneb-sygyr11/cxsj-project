# PQ KEM TLS benchmark platform

A reproducible benchmark platform for **post-quantum KEM key establishment**
and **TLS 1.3 handshakes**, built on a deliberately pinned legacy/pre-release
toolchain:

- **OpenSSL 3.2.0-alpha2** (2023-09-28, commit `1e6b4baf…`)
- **liboqs 0.7.2** (round-3 Kyber — *not* FIPS-203 ML-KEM; commit `ea44f391…`)
- **oqs-provider 0.4.0** (commit `3f3d8a8c…`)

It measures (1) every enabled liboqs KEM primitive (`keygen`, `encaps`,
`decaps`) through one generic C harness and (2) every TLS group advertised by
oqs-provider (90 groups: 34 pure-PQ + 56 hybrid) plus the X25519/P-256
baselines through one generic TLS 1.3 driver, recording timing, CPU time,
handshake bytes, TCP statistics, process RSS, heap-accounted allocations,
long-run RSS growth, measured RTT and explicit failure modes. Raw samples are
retained, and every summary/CSV/report/figure can be recomputed from them.

For fresh runs, rebuild the benchmark binaries with `bash scripts/build_bench.sh`.
The optional `tls.tcp_nodelay` setting applies to both peers and defaults to
`false`. See [the paired experiment](docs/METHODOLOGY.md#45-tcp-statistics-and-extra-rtts).
Before re-analysis, run `python3 scripts/verify_run.py results/<run-id>`
on a complete matrix. It now checks manifest digests, absolute sample counts
and medians, paired endpoints, memory probes and measured-RTT classifications.
New runs retain the original exit code in `metadata.json` across re-analysis.
The verifier rejects failed commands, including missing mandatory RTT scenarios
and failed `--strict` runs. Optional RTT skips remain visible as warnings. The original
verification counts below describe the delivered version. Regenerating a
report refreshes the manifest, so preserve the original run separately.

> **Security warning — research/benchmark use only.**
> The pinned stack contains a **pre-release OpenSSL alpha** (3.2.0-alpha2),
> a 2022 provider (oqs-provider 0.4.0) and 2023 liboqs with **round-3 Kyber**
> (not standardized ML-KEM). It is **not** production-ready, not audited for
> this purpose, and must not be used to protect real traffic or as a
> cryptographic reference. Benchmarks bind only to loopback or an isolated
> private network namespace and use throw-away self-signed test certificates.
> See [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §13.

> **Data classification warning — WSL2/Docker data is not formal data.**
> Formal measurements require **Linux x86_64 bare metal or a standalone Linux
> VM**. WSL2, Docker/containers and native Windows are classified
> `development-validation` with `formal_data: false`. That is what the
> delivered run is (WSL2). `--mode formal` refuses to run there (exit 3);
> WSL2/Docker data can **never** be promoted to formal data. See
> [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §2.

---

## 1. Status at a glance

| Item | Status in this delivery |
|---|---|
| Pinned toolchain build (OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0) | **Verified in WSL2 Ubuntu 24.04** — `scripts/build_toolchain.sh --check` passes; provider loads; 44 liboqs KEMs, 91 provider EVP KEMs, 90 TLS groups; all 90 provider groups passed real TLS 1.3 smoke handshakes. Evidence: [`results/m1-toolchain/`](results/m1-toolchain/), [`docs/M1_BUILD_REPORT.md`](docs/M1_BUILD_REPORT.md), [`VERSIONS.lock`](VERSIONS.lock). |
| C harnesses (`kem_bench`, `tls_bench`, `libmemcount.so`) | **Verified** — built with CMake/Ninja against pinned OpenSSL/liboqs; `scripts/build_bench.sh --check` confirms both binaries resolve only pinned libraries. KEM and TLS schema smoke runs succeeded (see [`docs/SCHEMA.md`](docs/SCHEMA.md)). |
| Orchestration pipeline, discovery, analysis, report, figures | **Implemented**; see the delivered run below for actual output. |
| **Validation benchmark run** — `20261215T132036Z-wsl2-validation` (all 44 KEMs, all 92 TLS groups at 0 ms + 50 ms RTT, heap probes, long-run RSS) | **Performed in WSL2** → `data_class: "development-validation"`, `formal_data: false`; exit 0. 44/44 KEM `ok`; 92/92 TLS `ok` at `rtt_0ms`; 68 `ok` + 24 `large_message` (duration threshold) at `rtt_50ms`; 0 failures/warnings; measured RTT 0.027 ms / 50.140 ms. Results: [`docs/RESULTS.md`](docs/RESULTS.md), [`results/20261215T132036Z-wsl2-validation/report.md`](results/20261215T132036Z-wsl2-validation/report.md), [`summary.json`](results/20261215T132036Z-wsl2-validation/summary.json), [`figures/`](results/20261215T132036Z-wsl2-validation/figures/). An **analysis-only** extra-RTT policy (`analysis.extra_rtt`) was added post-run (raw untouched; provenance in `config.snapshot/ANALYSIS_POLICY_NOTE.md` and `metadata.json`). |
| Independent run verifier (`scripts/verify_run.py`) | **PASS** on the delivered run — 931 checks, 0 errors, 0 warnings on the final re-aggregated artifacts (recomputes R7 medians and slowdowns from raw JSONL independently). |
| **Formal run** (bare-metal/standalone-VM Linux x86_64) | **Not performed.** No formal timing data is claimed. The pipeline, pinned build and Dockerfile/bootstraps are supplied so it can be collected on eligible hardware. |
| Docker image (`docker/Dockerfile`) | **Supplied / not executed** — Docker was not available on the development host. Treat as unverified until built once. |
| PowerShell wrappers (`scripts/windows/*.ps1`) | WSL2 detection, path conversion, dry-run command construction and formal-mode guards **tested on Windows**. Underlying build/toolchain/run commands were validated directly inside WSL2; a clean first-time `bootstrap_wsl.ps1` run is not separately evidenced. |
| Test suite (`tests/`) | **186 tests, 185 passed, 0 failed, 1 skipped** on the frozen artifacts (skip = real 50 ms netem test requires root/`CAP_NET_ADMIN`; non-root permission path and delivered 50 ms semantics are covered by other tests). Command: `PQB_TEST_LOG=/tmp/pqbench-tests-final.log bash scripts/run_tests.sh` (or `PYTHONPATH=python python3 -m unittest discover -s tests -v`; ≈4–5 min). Modules/coverage: [`tests/README.md`](tests/README.md). |
| Toolchain rebuild from pinned tarballs into a separate prefix | **Verified** — scripted clean rebuild (`--check` exit 0; 90-group inventory identical to `/opt/pqbench`); see [`results/m1-toolchain/toolchain_rebuild_verify.txt`](results/m1-toolchain/toolchain_rebuild_verify.txt). |
| Build-script edge options (`--clean`/`--force` on `/opt/pqbench`, `--no-download` offline, `--reset-sources`, non-default profile; `build_bench.sh --clean`/`--toolchain-prefix`) | Implemented/documented; **not separately exercised** (only error/usage paths tested in M1). Treat as supplied until used once. |

**What "verified" means here:** executed with real evidence in this
workspace. Anything not executed is explicitly labelled supplied/unverified
above and in [`docs/REQUIREMENTS_TRACE.md`](docs/REQUIREMENTS_TRACE.md).

---

## 2. What it measures

### 2.1 KEM primitives (`kem_bench`)

One generic C program enumerates liboqs's enabled KEMs (`OQS_KEM_alg_*`) and
times `keygen`, `encaps`, `decaps` for each algorithm with
`CLOCK_MONOTONIC_RAW` around **only** the liboqs call; `CLOCK_PROCESS_CPUTIME_ID`
records CPU time. Every sample is verified outside the timed region (shared
secret consistency; validation records; fatal on mismatch). Encaps/decaps
setup and buffer allocation/free are outside the timed region; liboqs's
standard RNG is used unchanged, so keygen/encaps randomness is inside the
timed call consistently for all algorithms.

- 44 liboqs KEMs in the pinned profile, including 10 Classic McEliece
  variants (KEM-only: oqs-provider 0.4.0 exposes no Classic McEliece TLS
  group because its key shares exceed the TLS KeyShare bound).
- Adaptive sampling: warmup + up to N iterations per operation bounded by a
  time budget (at least one measured sample), per-algorithm overrides for
  slow code-based KEMs.
- One `--single-algorithm` process per KEM for attributable process RSS; a
  separate `--memory-probe` process with `LD_PRELOAD=libmemcount.so` for
  per-operation heap accounting.

### 2.2 TLS 1.3 handshakes (`tls_bench`)

One generic driver (`server` / `client` subcommands) linked against the
pinned libssl/libcrypto, loading `default` + `oqsprovider`. For every provider
TLS group plus `x25519`/`P-256` baselines, it runs full, fresh, serial TLS 1.3
handshakes with **fixed** cipher (`TLS_AES_128_GCM_SHA256`), certificate
(self-signed ECDSA P-256), signature (`ecdsa_secp256r1_sha256`), no client
auth, no resumption/tickets/0-RTT and no HRR; only the key-exchange group
varies (one target group per invocation).

Recorded per handshake: client TCP connect time, TLS handshake wall time
(client and server views), client/server process CPU time, wire handshake
bytes via a counting BIO (with handshake-message scope fallback),
ClientHello size, message counts, negotiated group/version/cipher, key-share
counts, session-resumption/ticket/early-data/HRR flags, certificate
verification and fingerprint checks, `TCP_INFO` segments/RTT and RSS.

- 90 provider TLS groups (34 pure-PQ + 56 hybrid) + `x25519`, `P-256`; the
  inventory is discovered from the provider's `TLS-GROUP` capability, not
  hardcoded.
- Two RTT scenarios: `rtt_0ms` (loopback `127.0.0.1`, CPU-pinned) and
  `rtt_50ms` (isolated netns + veth + `tc netem` 25 ms each way). **Actual RTT
  is measured with ping and recorded**, never assumed; the 50 ms scenario is
  skipped (or exit 6 if required) when root/`CAP_NET_ADMIN`/netem is
  unavailable.
- Memory: per-side process RSS, per-handshake heap probe (`LD_PRELOAD`), and
  a long-run RSS trend (representative ≤12 groups × 100 handshakes).

### 2.3 Analysis

`pqbench` aggregates raw samples into `summary.json`, `summary.csv`,
`slowdowns.csv`, `report.md` and figures; `scripts/verify_run.py` independently
recomputes medians/slowdowns from raw JSONL and checks classification,
invariants and failure handling. R7 quantiles; slowdowns against the
same-run `x25519` baseline. Failed/missing data is `null`/`—`, never invented.

---

## 3. Architecture

```
                 config/toolchains.yaml   config/bench.yaml   config/algorithms.overrides.yaml
                              │                    │                     │
                              ▼                    ▼                     ▼
  ┌────────────────────────────────────────────────────────────────────────────────────┐
  │                         pqbench (Python 3 orchestration)                           │
  │  env classification + formal guard · discovery (liboqs KEMs, provider TLS-GROUP)   │
  │  inventory (config/algorithms.yaml, docs/ALGORITHMS.md) · run dirs · manifest      │
  │  netem/netns + RTT measurement · CPU affinity/taskset · cert generation · perf     │
  │  analysis: R7 stats, slowdowns, memory joins, summary/CSV/report/figures           │
  └───────┬───────────────────────────────┬───────────────────────────────┬────────────┘
          │ launches                      │ launches                      │ reads/writes
          ▼                               ▼                               ▼
  ┌───────────────────────┐     ┌────────────────────────────┐     ┌──────────────────────┐
  │ kem_bench (C, liboqs) │     │ tls_bench (C, libssl)      │     │ results/<run-id>/    │
  │ --single-algorithm    │     │ server / client, TLS 1.3   │     │ raw/ logs/ certs/    │
  │ timing + memory probe │     │ timing + heap_probe +      │     │ summary.* report.md  │
  │                       │     │ long_run + --list-groups   │     │ figures/ manifest    │
  └──────────┬────────────┘     └─────────────┬──────────────┘     └──────────────────────┘
             │                                │
             ▼                                ▼
  ┌────────────────────────────────────────────────────────────────────────────────────┐
  │ Pinned toolchain under /opt/pqbench: OpenSSL 3.2.0-alpha2 (lib64, lib64/ossl-modules) │
  │ + liboqs 0.7.2 (lib) + oqs-provider 0.4.0 (default + oqsprovider); LD_LIBRARY_PATH/OPENSSL_MODULES │
  └────────────────────────────────────────────────────────────────────────────────────┘
```

- **One generic KEM harness and one generic TLS driver**; algorithm/group
  facts live in configuration (`config/algorithms*.yaml`, `config/bench.yaml`)
  and runtime discovery. There are no per-algorithm/per-group timing loops.
- **Two RTT scenarios** share the same TLS driver: loopback is pinned to
  distinct CPUs; 50 ms uses private namespaces (`pqb-srv`/`pqb-cli`, veth,
  `tc netem` 25 ms one-way per egress, private `10.200.0.0/24`).
- **Baseline first** in each scenario; each group gets fresh server/client
  processes; failure/skip statuses are recorded in raw data and report.
- **Run metadata** records environment classification, toolchain versions and
  binary hashes, cert fingerprint, RTT actuals, affinity/SMT, CPU
  governor/turbo state (or `"unavailable"`), perf availability, config
  snapshots and argv. Every run directory has a SHA-256 `manifest.json`.

Detailed component/field documentation: [`docs/BUILD.md`](docs/BUILD.md),
[`docs/METHODOLOGY.md`](docs/METHODOLOGY.md), [`docs/SCHEMA.md`](docs/SCHEMA.md).

---

## 4. Quick start

The benchmark is **Linux x86_64 only**. Native Windows cannot run benchmarks
(CLI refuses with exit 3). WSL2/Docker runs are development-validation.

### 4.1 Linux x86_64 (bare metal / standalone VM — formal-capable)

Prerequisites: Ubuntu 24.04 x86_64, `build-essential cmake ninja-build
pkg-config git wget curl ca-certificates perl python3 python3-yaml
python3-numpy python3-matplotlib iproute2 iputils-ping util-linux procps`.
Do **not** install `libssl-dev`. Full details and troubleshooting:
[`docs/BUILD.md`](docs/BUILD.md).

```bash
# from the repository root
sudo install -d -o "$USER" -g "$(id -gn)" /opt/pqbench   # once, if /opt/pqbench is not writable
scripts/build_toolchain.sh        # OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0
scripts/build_bench.sh            # build/bench/bin/{kem_bench,tls_bench,libmemcount.so}
scripts/build_toolchain.sh --check
scripts/build_bench.sh --check
./pqbench validate --smoke        # environment/toolchain/provider/cert/groups + quick handshakes

# discover inventory, then run:
./pqbench discover
./pqbench run --mode validation   # full matrix; development-validation
./pqbench run --mode formal       # only on bare metal / standalone VM; formal data
```

`./pqbench` is a wrapper for `PYTHONPATH=python python3 -m pqbench`.
A full run takes minutes (all KEMs + 90 groups × 2 scenarios + heap probes +
long-run RSS). For a quicker check:
`./pqbench run --mode validation --skip-memory --skip-long-run` or select
`--groups`, `--algorithms`, `--scenarios`.

### 4.2 Windows (WSL2 — development-validation only)

Requires WSL2 + Ubuntu 24.04. PowerShell wrappers never run benchmarks
natively on Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\bootstrap_wsl.ps1 -Validate -Smoke
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 -Mode validation
```

`bootstrap_wsl.ps1` checks WSL2/Ubuntu, installs deps, builds the pinned
toolchain and harnesses, and optionally runs validation. `run_wsl.ps1` refuses
formal mode and forwards run options (`-Groups`, `-Scenarios`, `-Algorithms`,
`-SkipKem`, `-SkipMemory`, `-ExtraArgs`, …). Manual WSL2 commands and
troubleshooting: [`docs/WINDOWS_DEV.md`](docs/WINDOWS_DEV.md).

### 4.3 Docker (development-validation; Dockerfile unverified here)

```bash
docker build -f docker/Dockerfile -t pqbench:dev .
docker run --rm pqbench:dev validate --smoke
mkdir -p results
docker run --rm -v "$PWD/results:/opt/pqbench-repo/results" pqbench:dev run --mode validation
```

Container runs are always `container` → development-validation; `--mode formal`
is refused. `rtt_50ms` needs `--cap-add NET_ADMIN`; `perf` is unavailable in
containers. **Docker was not available on the development host, so the
Dockerfile has not been executed end-to-end** — see
[`docker/README.md`](docker/README.md).

---

## 5. CLI overview

`./pqbench` (or `PYTHONPATH=python python3 -m pqbench`); global options
`--config-dir`, `--profile`, `--output-dir`, `--verbose`, `--json`.
Full option/exit-code reference: [`docs/SCHEMA.md`](docs/SCHEMA.md) §13.

| Command | What it does |
|---|---|
| `profiles` | List toolchain profiles and build state. |
| `groups [--refresh]` / `algorithms [--refresh]` | List discovered TLS groups / KEM algorithms with status. |
| `discover` | Enumerate liboqs KEMs and provider TLS groups, merge overrides, smoke-test, write `config/algorithms.yaml` + `docs/ALGORITHMS.md`. |
| `kem` | KEM primitive timing + memory probes (per-algorithm single-algorithm processes). |
| `tls` | TLS 1.3 handshakes for selected groups/scenarios + heap probes + long-run RSS. |
| `run` | Full matrix: discovery → KEM → TLS (both scenarios) → memory probes/long-run → analysis → report/figures → manifest. Supports `--mode auto\|formal\|validation`, `--allow-dev-environment`, `--skip-kem/tls/memory/long-run/perf`, `--no-discover`, `--force`, `--strict`, `--require-rtt`, `--allow-missing-rtt`, `--warmup/--iterations/--time-budget`. |
| `analyze --run-dir DIR` | Recompute summary/CSV/report/figures from raw data and config snapshots. |
| `validate [--smoke]` | Check toolchain, provider, binaries, cert generation, groups, environment classification; optional quick handshakes. |
| `version` | Print version. |

Exit codes: `0` success; `2` usage/config; `3` environment/toolchain
unavailable or forbidden (incl. formal guard, native Windows); `4`
baseline/correctness failure; `5` explicit target failure / `--strict`;
`6` required RTT scenario unavailable; `130` interrupted.

Typical focused commands:

```bash
./pqbench run --mode validation --algorithms Kyber768,HQC-128,BIKE-L1 --skip-tls
./pqbench run --mode validation --groups x25519,kyber768,hqc128,p384_kyber768 --scenarios rtt_0ms --skip-memory --skip-long-run
./pqbench tls --group x25519,kyber768 --scenario rtt_0ms --output-dir results/focused
./pqbench analyze --run-dir results/<run-id>
python3 scripts/verify_run.py results/<run-id>
```

---

## 6. Results interpretation

### 6.1 What a run produces

`results/<run-id>/` contains `metadata.json`, `config.snapshot/`, `raw/`
(per-algorithm/per-scenario-group JSONL + process JSON), `logs/`, `certs/`
(test-only), `manifest.json`, `summary.json`, `summary.csv`, `slowdowns.csv`,
`report.md`, `figures/*.png`. Exact layout and field tables:
[`docs/SCHEMA.md`](docs/SCHEMA.md).

### 6.2 Metrics

- **KEM timing:** `duration_ns` around only the liboqs call; `cpu_ns` process
  CPU over the same span. Per operation: n, median, p95, p99, min, max, mean
  (R7 linear-interpolation quantiles).
- **TLS timing:** client `duration_ns` (full TLS handshake, excluding TCP
  connect), client `tcp_connect_ns`, `total_wall_ns`, server `duration_ns`
  (includes waiting for client data); client/server `cpu_ns`; handshake wire
  bytes and ClientHello bytes; TCP segments/RTT from `TCP_INFO`; `extra_rtts`
  (HRR only). The **client handshake median** is the primary `S_time` input.
- **RTT scenarios:** `rtt_0ms` loopback and `rtt_50ms` netem/netns; **actual
  RTT is measured by ping** and reported (configured vs actual, tolerance,
  raw log). Never assume 0 or 50 ms.
- **Extra RTT / `large_message`:** at a scenario with non-trivial measured RTT
  (≥ 5 ms; i.e. `rtt_50ms`), `observed_rtts = median(client handshake) /
  measured mean RTT`. If `observed_rtts > 1.5`, a completed handshake
  triggers the **`large_message`** timing heuristic. The ratio alone cannot
  determine the cause. Observed timings/bytes/segments are retained, and
  **no finite `S_*` ratios are computed for that scenario**. It is not HRR
  (`hrr`/`extra_rtts` are 0 everywhere) and not a handshake failure. `rtt_0ms`
  (actual RTT 0.027 ms) is unaffected by this rule. See
  [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §8.1.
- **Memory:** three separate layers — (a) static key/ciphertext sizes in
  bytes, (b) process RSS baseline/end (VmRSS) + peak (VmHWM) in KiB,
  (c) glibc heap accounting around a single call in bytes (`libmemcount`),
  plus long-run RSS trend. They are not interchangeable; see
  [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §9.
- **Errors:** failed/timeout/HRR/resumed/wrong-group/wrong-version counts,
  failure reasons and per-attempt records; failed groups get `null`
  slowdowns and are never silently dropped. `large_message` groups keep
  observed values but no finite `S_*` at the affected scenario.

### 6.3 Slowdown formulas (summary)

Within one run/profile/scenario, baseline = `x25519` (same run):

| Metric | Definition |
|---|---|
| `S_time` | `median(client TLS handshake duration, group) / median(…, baseline)` |
| `S_time_delta` | `(median_group − median_baseline) / median_baseline` |
| `S_cpu_client` | `median(client CPU, group) / median(client CPU, baseline)` |
| `S_cpu_server` | `median(server CPU, group) / median(server CPU, baseline)` |
| `S_bytes` | `median(handshake wire bytes, group) / median(…, baseline)` (same byte scope; fallback to handshake-message bytes) |
| `S_mem_peak_rss` | `server peak RSS, group / server peak RSS, baseline` (client ratio reported separately as `S_mem_peak_rss_client`) |
| `S_mem_heap` | `median(single-handshake heap peak delta, group) / median(…, baseline)` (server side; client ratio as `S_mem_heap_client`) |

`S_time_delta = S_time − 1`. The **five core ratios** are `S_time`,
`S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`;
`S_mem_peak_rss`/`S_mem_heap` (and `_client`/`_server` variants) are optional
extras. A slowdown row is:

- `ok` — the five core ratios are computed; memory extras may be `null` with
  a note (e.g. `S_mem_heap` is N/A at `rtt_50ms` because the heap probe runs
  at `rtt_0ms` only; `S_mem_peak_rss` is still reported);
- `not_computed` — a core ratio is missing/invalid (note lists it);
- `failed` — the group/scenario failed (all `S_*` null);
- `large_message` / no finite `S_*` — the scenario exceeded the timing threshold
  (`observed_rtts > 1.5` at measured RTT ≥ 5 ms); observed values stay in
  summary/report, but the row has no finite ratios.

Failed/skipped groups never get finite ratios. Full definitions, byte-scope
and memory scope rules, and caveats: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md)
§8–§9.

### 6.4 Reading the numbers

- Check the **data class** first (`development-validation` ≠ formal). WSL2
  and containers add virtualization/scheduling noise; do not compare with
  formal measurements.
- Check **actual n**, **measured RTT**, **affinity/SMT** and **CPU state**
  recorded in `metadata.json`/process JSON. A run that fell back to unpinned
  CPUs or has SMT siblings is flagged; do not report it as pinned.
- `S_time` is a **ratio of medians of client handshake wall time** — it
  includes key exchange, certificate/signature verification, key schedule and
  record protection, and includes network RTT effects for the scenario. For
  isolation of the KEM cost, use the KEM primitive timings and the CPU/byte
  ratios alongside `S_time`.
- Byte ratios reflect handshake key-share/message sizes (e.g. large
  Classic-McEliece-style keys are KEM-only; Frodo/BIKE/HQC key shares are
  larger than Kyber's). `S_bytes` is wire bytes (record framing included) in
  the primary path.
- RSS ratios are coarse process-level ratios; heap ratios reflect single-call
  glibc heap allocations (not total memory and not stack/static/secure heap).
- Percentiles with n≈15–30 are interpolations near the sample extremes; do
  not over-interpret p99. This is one run, one host, serial single connections.
- `skipped` (e.g. `rtt_50ms` without privileges), `failed` (e.g. handshake
  invariant failure) and `unsupported` (e.g. McEliece as TLS group) statuses
  are explicit in summary/report.
- The delivered run's report (`report.md`) lists every group, failure, RTT
  actual and warning; `scripts/verify_run.py` independently validates it.

---

## 7. Validation results

**Delivered run: `20261215T132036Z-wsl2-validation`** (WSL2 Ubuntu 24.04,
2026-12-15). **Data class `development-validation`, `formal_data: false` — this
is not formal benchmark data.** No formal bare-metal/VM run was performed.
Full write-up, tables and caveats: [`docs/RESULTS.md`](docs/RESULTS.md);
auto-generated report: [`report.md`](results/20261215T132036Z-wsl2-validation/report.md);
structured data: [`summary.json`](results/20261215T132036Z-wsl2-validation/summary.json),
[`summary.csv`](results/20261215T132036Z-wsl2-validation/summary.csv),
[`slowdowns.csv`](results/20261215T132036Z-wsl2-validation/slowdowns.csv);
figures: [`figures/`](results/20261215T132036Z-wsl2-validation/figures/).

| Result | Value |
|---|---|
| Run exit code | 0 (full matrix; ≈19 min wall in WSL2) |
| Environment | `wsl2`, kernel `6.18.33.2-microsoft-standard-WSL2`, i7-13650HX, 20 vCPU / 10 cores, 11.54 GiB RAM; client CPU 2 / server CPU 6 pinned (distinct cores; SMT siblings 2–3 / 6–7) |
| KEM | **44/44 `ok`** (incl. 10 McEliece KEM-only); discovery self-test 44/44; memory probe 44/44 |
| TLS `rtt_0ms` | **92/92 `ok`** (34 pure-PQ + 56 hybrid + x25519/P-256 baselines) |
| TLS `rtt_50ms` | **68 `ok` + 24 `large_message`** (extra-RTT classification; all 92 completed TLS 1.3, no HRR, one key share) |
| Measured RTT | `rtt_0ms`: **0.027 ms** (0.023–0.034, 10/10, 0% loss); `rtt_50ms`: **50.140 ms** (50.099–50.214, 10/10, 0% loss, within ±10 ms) |
| Heap probes / long-run | 92/92 groups at 0 ms; 12 representative groups × 100 handshakes at 0 ms |
| Failures / skips / error buckets | 0 / 0 / all 0; 0 warnings; `hrr`/resumption/tickets/early data 0 |
| Verifier | `scripts/verify_run.py` **PASS** — 931 checks, 0 errors, 0 warnings (final re-aggregated artifacts) |
| Test suite | **186 tests, 185 passed, 0 failed, 1 skipped** (`scripts/run_tests.sh`; skip = root/CAP_NET_ADMIN 50 ms netem test) |
| perf | unavailable in WSL2 (reason recorded; no cycles/instructions invented) |
| Analysis-only policy update | `analysis.extra_rtt` added post-run (raw untouched; provenance in `config.snapshot/ANALYSIS_POLICY_NOTE.md` and `metadata.json`) |

**Key observations** (all from the run; see [`docs/RESULTS.md`](docs/RESULTS.md)
for full tables and interpretation):

- **KEM primitives** (medians): Kyber768 keygen/encaps/decaps
  33.7/23.3/19.3 µs; HQC-128 32.0/50.5/91.8 µs; BIKE-L1 125.5/28.9/443.3 µs;
  BIKE-L3 decaps 1,322 µs; FrodoKEM-640-AES 238/306/266 µs; Classic McEliece
  keygen 62.8–311.3 ms (KEM-only; not TLS-exposed).
- **TLS at `rtt_0ms`** (client handshake medians): x25519 baseline 0.694 ms;
  `kyber768` 0.634 ms (`S_time` 0.914, `S_bytes` 2.98); `hqc256` 1.454 ms
  (`S_time` 2.095, `S_bytes` 20.46); `p384_kyber768` 4.324 ms (`S_time` 6.23);
  `p521_frodo1344shake` 18.379 ms (`S_time` 26.48). `S_time` over all 92
  groups: **0.872–26.482**, median 2.391. Small PQ groups at or below the
  X25519 baseline here reflect fixed ECDSA cert/signature + key-schedule work
  at loopback with small n — **not** a general claim that PQ is faster than
  X25519 (see [`docs/RESULTS.md`](docs/RESULTS.md) §4).
- **TLS at `rtt_50ms`**: the 50 ms round trip dominates small handshakes —
  68 `ok` groups have `S_time` **0.983–1.246** (median 1.022; e.g. `kyber768`
  1.001, `p521_kyber1024` 1.157). The 24 HQC/Frodo(+hybrid) groups crossed
  the threshold (`observed_rtts` **2.06–3.49**; medians 103.3–174.9 ms;
  handshakes 7.7–44.5 KB) and are classified **`large_message`** with **no
  finite `S_*`** at `rtt_50ms`; they are valid handshakes, not failures, and
  their `rtt_0ms` slowdowns remain valid. Rule:
  `observed_rtts = median(client handshake) / measured mean RTT`; threshold
  1.5× when measured RTT ≥ 5 ms; HRR remains separately forbidden (0).
- **Memory:** KEM process RSS delta peak ≈2.9–3.3 MiB typical, up to
  ≈8.9 MiB (9,092 KiB) for the largest McEliece; in-call heap deltas
  0–840 B. TLS per-handshake
  heap deltas: x25519 ≈71/78 KB (server/client), HQC-256 ≈98/121 KB,
  Frodo640AES ≈98/134 KB. Long-run RSS: pure-PQ groups +4–20 KiB over 100
  handshakes; five hybrids +216–276 KiB server (+224–300 KiB client;
  2.3–2.9%) — a follow-up observation, not a confirmed leak; x25519 flat.
- **Caveats:** WSL2 virtualized data; single run/host; n=15–30 per handshake
  statistic (p99 interpolated near extremes); serial single connections; no
  packet capture; heap/RSS scope limitations. See
  [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §11 and
  [`docs/RESULTS.md`](docs/RESULTS.md) §9.

![TLS slowdowns at rtt_0ms (ratios vs x25519 baseline)](results/20261215T132036Z-wsl2-validation/figures/tls_slowdowns_rtt_0ms.png)

**External toolchain evidence:** [`results/m1-toolchain/`](results/m1-toolchain/)
(environment, build options/checksums, provider/KEM/group inventories,
`smoke_all.tsv` with 90/90 provider TLS groups passing real TLS 1.3
handshakes, ldd/readelf checks) and
[`docs/M1_BUILD_REPORT.md`](docs/M1_BUILD_REPORT.md).

---

## 8. Verified vs unverified items

| Claim | Evidence | Status |
|---|---|---|
| Pinned toolchain builds and loads on Ubuntu 24.04 | `docs/M1_BUILD_REPORT.md`, `results/m1-toolchain/`, `scripts/build_toolchain.sh --check` | **Verified (WSL2)** |
| Provider exposes 90 TLS groups; 90/90 negotiate TLS 1.3 | `results/m1-toolchain/smoke_all.tsv`, `tls_groups.tsv`, check output | **Verified (WSL2)** |
| 44 liboqs KEMs (10 McEliece KEM-only), 91 provider EVP KEMs | `results/m1-toolchain/*`, `build_toolchain.sh --check` | **Verified (WSL2)** |
| Harnesses build against pinned libs (no system OpenSSL) | `scripts/build_bench.sh --check`, `results/m1-toolchain/ldd_*`, `readelf_*` | **Verified (WSL2)** |
| KEM/TLS raw schema + process JSON | real schema smoke runs; [`docs/SCHEMA.md`](docs/SCHEMA.md) | **Verified (smoke)** |
| Full pipeline validation run (`20261215T132036Z-wsl2-validation`) | `results/20261215T132036Z-wsl2-validation/report.md`, [`docs/RESULTS.md`](docs/RESULTS.md), `scripts/verify_run.py` (PASS, 931 checks) | **Verified (WSL2, development-validation)** |
| Extra-RTT / `large_message` rule (68 ok + 24 large_message at `rtt_50ms`; 92 ok at `rtt_0ms`) | `summary.json` (`tls.large_message`, `observed_rtts`), `slowdowns.csv`, `report.md`, `tests/test_delivered_run.py` | **Verified on delivered run** |
| Formal bare-metal/VM data | — | **Not performed** |
| Docker image builds/runs | Docker unavailable on dev host | **Supplied / unverified** |
| Windows bootstrap end-to-end from clean machine | Wrappers dry-run/guard tested; internal commands validated in WSL2 | **Partially verified** |
| Test suite | `tests/` + [`docs/RESULTS.md`](docs/RESULTS.md) §8; `scripts/run_tests.sh` | **Verified** — 186 tests: 185 passed, 0 failed, 1 skipped (root/netem-only test) |

---

## 9. Repository layout

```
README.md                     this file
VERSIONS.lock                 pinned versions/commits/SHA-256 + build environment record
CMakeLists.txt                builds kem_bench, tls_bench, libmemcount.so
pqbench                       root CLI wrapper (PYTHONPATH=python python3 -m pqbench)
config/
  toolchains.yaml             pinned toolchain profiles (default + template)
  bench.yaml                  benchmark policy: sampling, TLS config, RTT scenarios, memory, analysis
  algorithms.overrides.yaml   hand-maintained classification/parameter metadata
  algorithms.yaml             generated inventory (discovery)
docs/
  DESIGN_SPEC.md              internal implementation contract
  BUILD.md                    build/install/verify, WSL2/Docker/Windows, troubleshooting
  METHODOLOGY.md              metrics, timing boundaries, formulas, memory, fairness, failures, limitations
  SCHEMA.md                   raw/process/summary/CSV schema, run layout, CLI exit codes
  WINDOWS_DEV.md              WSL2/Docker development guide + formal-data guard
  RESULTS.md                  delivered validation run highlights (real data)
  M1_BUILD_REPORT.md          toolchain build report
  ALGORITHMS.md               generated inventory report
  REQUIREMENTS_TRACE.md       requirement → implementation → evidence matrix
docker/
  Dockerfile                  Ubuntu 24.04 image (supplied/unverified; see docker/README.md)
  README.md                   Docker build/run, data class, capabilities, caveats
scripts/
  build_toolchain.sh          reproducible pinned toolchain build + --check
  build_bench.sh              CMake harness build + --check
  netem_env.sh                isolated netns/veth/netem setup/teardown + ping
  discover_algorithms.py      discovery entry (also `pqbench discover`)
  run_matrix.py               pipeline entry (also `pqbench run`)
  verify_run.py               independent run acceptance verifier
  run_tests.sh                test-suite runner (unittest discovery + skip summary)
  windows/                    PowerShell WSL2 wrappers (bootstrap/build/validate/run)
python/pqbench/               orchestration, discovery, inventory, runners, env guard,
                              metadata/manifest, stats, analysis, report, plotting, CLI
src/common/                   shared C helpers (clocks, RSS, JSON, process metadata)
src/kem_bench/                generic liboqs KEM harness
src/tls_bench/                generic TLS 1.3 driver
src/memcount/                 LD_PRELOAD heap-accounting hook (libmemcount.so)
tests/                        unit/integration tests + synthetic fixtures (see tests/README.md)
results/
  m1-toolchain/               M1 toolchain build evidence
  <run-id>/                   delivered validation run (metadata, raw, summary, report, figures, logs, certs)
logs/                         top-level scratch build/discovery logs (ignored by git)
patches/                      intentionally empty (no source patches)
```

---

## 10. Documentation map

- [`docs/BUILD.md`](docs/BUILD.md) — pinned versions/checksums, prerequisites,
  build and verification, provider loading env, multi-profile, WSL2, Docker,
  Windows bootstrap, offline notes, troubleshooting (lib vs lib64/SONAME,
  provider path, GCC 13 liboqs workaround, netem, perf, affinity).
- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) — data classification,
  fixed configuration, timing boundaries, sampling/budgets, R7 quantiles,
  slowdown formulas, RTT/fairness, memory definitions, failure semantics,
  limitations, perf degradation, security.
- [`docs/SCHEMA.md`](docs/SCHEMA.md) — run directory, raw JSONL, process JSON,
  manifest, metadata, summary JSON/CSV, slowdowns CSV, CLI/exit codes,
  verification tools.
- [`docs/WINDOWS_DEV.md`](docs/WINDOWS_DEV.md) — WSL2 setup and PowerShell
  wrappers, Docker alternative, data-class guard, Windows troubleshooting.
- [`docs/RESULTS.md`](docs/RESULTS.md) — delivered validation run: highlights,
  tables, figures, links to raw artifacts; explicit list of unverified items.
- [`docs/M1_BUILD_REPORT.md`](docs/M1_BUILD_REPORT.md) — toolchain build and
  validation report; [`results/m1-toolchain/`](results/m1-toolchain/) evidence.
- [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md) — generated algorithm/group
  inventory (sizes, families, security levels, TLS mapping, smoke status).
- [`docs/REQUIREMENTS_TRACE.md`](docs/REQUIREMENTS_TRACE.md) — traceability
  matrix with evidence and status.
- [`docker/README.md`](docker/README.md) — container build/run and caveats.
- [`docs/DESIGN_SPEC.md`](docs/DESIGN_SPEC.md) — internal contract (for
  maintainers; not required reading to run the benchmark).

---

## 11. Known limitations (short list)

Pre-release toolchain; Kyber round-3 ≠ ML-KEM; one pinned profile; WSL2/Docker
data are not formal; formal bare-metal/VM run not performed; small sample
sizes (n≈15–30) and interpolated tail percentiles; single host/single run;
serial single connections only; no packet capture (TCP_INFO + message/BIO
counters only); netem RTT is measured by ping, not per handshake; **extra-RTT
/ `large_message` is a coarse policy classification** (observed_rtts > 1.5
at measured RTT ≥ 5 ms; 24 HQC/Frodo(+hybrid) groups at `rtt_50ms` get no
finite slowdowns there while their `rtt_0ms` results stay valid; HRR remains
0); heap accounting is glibc-only and single-threaded and perturbs timing; RSS
is coarse and process-scoped; long-run RSS covers 12 representative groups ×
100 handshakes (others have only a short timing-run RSS fallback), and five
hybrids showed a small RSS rise that needs follow-up; `perf` unavailable on
WSL2/containers; signatures, Java and other TLS stacks are out of scope; no
concurrency/throughput or network impairment (loss/reordering/bandwidth)
measurements. Full list and interpretation caveats:
[`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §11.

---

## 12. Reproducing and verifying

```bash
# Build and verify toolchain + harnesses
scripts/build_toolchain.sh && scripts/build_bench.sh
scripts/build_toolchain.sh --check && scripts/build_bench.sh --check
./pqbench validate --smoke

# Full matrix (development-validation on WSL2/Docker; formal on eligible Linux)
./pqbench run --mode validation --output-dir results/my-run

# Recompute summary/report/figures from raw data (works on partial/failed runs)
./pqbench analyze --run-dir results/my-run

# Independent acceptance verification of the run directory
python3 scripts/verify_run.py results/my-run

# Tests (stdlib unittest; see tests/README.md)
scripts/run_tests.sh -v
# or: PYTHONPATH=python python3 -m unittest discover -s tests -v
```

Raw samples, process JSONs, logs and config snapshots are the source of
truth; nothing in `summary.json`/`report.md` is fabricated or back-filled. If
a measurement is missing or failed, it is represented as `null`/`—` with a
status and is visible in the report's failure tables.

---

## 13. Security and responsible use

- This is a **benchmarking/research** platform built on a legacy/pre-release
  cryptographic stack. Do not deploy it or use it to protect data.
- Benchmark servers bind only to loopback `127.0.0.1` or the isolated private
  benchmark netns (`10.200.0.1` in `10.200.0.0/24`); the bind guard rejects
  other addresses. `rtt_50ms` uses private network namespaces and cleans them
  up.
- TLS uses throw-away self-signed ECDSA P-256 test certificates generated per
  run (stored in the run's `certs/` directory; test-only, never trust/reuse).
- Run only on machines you control. Grant root/`CAP_NET_ADMIN` only for the
  50 ms netem scenario; `LD_PRELOAD=libmemcount.so` is used only in dedicated
  memory-probe processes.
- The pinned build downloads pinned tarballs and verifies SHA-256 checksums;
  review the Dockerfile/scripts before running with elevated privileges. See
  [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) §13.
