# Requirements traceability and acceptance evidence

**Delivered validation run:** [`results/20261215T132036Z-wsl2-validation/`](../results/20261215T132036Z-wsl2-validation/)

**Data class:** `development-validation` (`formal_data: false`), environment
`wsl2`. WSL2 is a Linux x86_64 virtualized development environment and is
**not** formal-eligible under the assignment; no bare-metal/standalone-VM
formal timing data is claimed. Raw timings, RTT measurements, heap probes,
long-run traces, logs and reports in the run directory are real execution
artifacts from the pinned toolchain. Nothing in this repository is fabricated.

Status legend: **verified** = executed with evidence in this workspace;
**supplied/unverified** = artifact exists but could not be executed here;
**N/A** = not applicable.

## 1. Acceptance criteria

| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | Clean Linux x86_64 build of pinned toolchain and oqs-provider load | `docs/M1_BUILD_REPORT.md`; `results/m1-toolchain/`; clean scripted rebuild into a separate prefix (`toolchain_rebuild_verify.txt`); provider `0.4.0` / liboqs `0.7.2` loaded; harness RPATH/ldd verified | **verified** in WSL2 Ubuntu 24.04; Docker image supplied but unexecuted (Docker absent) |
| 2 | Auto-list/classify pure-PQ, hybrid, baseline, unsupported/failed | `config/algorithms.yaml`, `docs/ALGORITHMS.md`; 44 liboqs KEMs (29 lattice, 15 code); 90 provider TLS groups (34 pure + 56 hybrid) + 2 baselines; 10 Classic McEliece KEM-only (`not_exposed_by_provider`); discovery smoke 44/44 KEM + 92/92 TLS; failures visible in inventory/summary | **verified** |
| 3 | One generic `kem_bench`; lattice + code KEM timing/sizes/memory; shared-secret check | `src/kem_bench/kem_bench.c`; 44/44 KEMs ok; 132/132 operation entries; 2157 measured samples; 44/44 validation self-tests; per-sample verification; 44/44 memory probes; RSS 6.6–12.8 MB; e.g. Kyber768 kg/enc/dec 33.7/23.3/19.3 µs, HQC-128 32.0/50.5/91.8 µs, BIKE-L1 125.5/28.9/443.3 µs, Classic-McEliece-348864 keygen 62.8 ms | **verified** |
| 4 | One generic `tls_bench`; timing/CPU/bytes/memory; no resume/HRR; target group; slowdowns | `src/tls_bench/tls_bench.c`; 92/92 groups at 0 ms ok; 50 ms: 68 ok + 24 `large_message`; 0 failures; all checks (`tls_version_ok`, `cipher_ok`, `group_ok`, `single_group`, `single_key_share`, `server_key_share_ok`, `session_not_reused`, `no_tickets`, `no_hrr`, `no_early_data`, client cert verify/fingerprint) pass on all valid handshakes; wire bytes via counting BIO; 8 figures; 0 ms slowdowns 92/92; 50 ms 68 finite + 24 large_message (no finite S_* per assignment) | **verified** |
| 5 | Adding a liboqs KEM / provider group requires config/list changes, no copied code | Harnesses enumerate `OQS_KEM_alg_*` and provider `TLS-GROUP` capabilities; metadata in `config/algorithms.overrides.yaml`; static tests `tests/test_static_harness.py`; override/mock discovery tests | **verified** (static + discovery tests) |
| 6 | Complete metadata, raw data, summary, readable report; failures not hidden | `metadata.json` (env/CPU/toolchain/cert/RTT/affinity/governor/perf/config snapshots/argv/binary hashes); 1330 raw files; `summary.json`/`summary.csv`/`slowdowns.csv`/`report.md`/8 figures; manifest 3227 files; failures/skips/large_message explicit; verifier PASS 931 checks | **verified** |
| 7 | Windows dev instructions (WSL2/Docker) and guard against dev data as formal | `docs/WINDOWS_DEV.md`; `scripts/windows/*.ps1` (WSL2 detection, path conversion, dry-run/guards tested); environment classifier + formal guard; `--mode formal` refused in WSL2/container (exit 3); WSL2/Docker never formal | **verified for guard/classifier**; clean first-time bootstrap and Docker build supplied/unverified |
| 8 | Docs explain metrics, memory definitions, version differences, limitations; no fake results | `README.md`, `docs/METHODOLOGY.md`, `docs/SCHEMA.md`, `docs/BUILD.md`, `docs/RESULTS.md`, `docs/M1_BUILD_REPORT.md`; data classification warning throughout; actual artifacts linked | **verified** |

## 2. Toolchain and versions

| Requirement | Evidence | Status |
|---|---|---|
| OpenSSL 3.2 alpha2 from source, pinned tag/commit/checksum | `VERSIONS.lock`, `config/toolchains.yaml`, `scripts/build_toolchain.sh`; commit `1e6b4baf…`; tarball SHA `acc5b9bf…`; built cleanly and via clean-prefix rebuild | **verified** |
| oqs-provider 0.4.0 + compatible liboqs | oqs-provider `0.4.0` commit `3f3d8a8c…`; liboqs `0.7.2` commit `ea44f391…` (declared compatible in 0.4.0 release notes); provider build info `OQS Provider v.0.4.0 based on liboqs v.0.7.2` | **verified** |
| Source URLs, tags, commits, patches, build options, checksums | `VERSIONS.lock` (415 lines), `docs/M1_BUILD_REPORT.md`; `patches/` empty; GCC 13 `-Wno-enum-int-mismatch` launcher workaround documented (no source patch) | **verified** |
| Full environment capture (`openssl version -a`, provider, liboqs, compiler, CPU/ISA, OS, flags) | `results/m1-toolchain/`; `results/20261215T132036Z-wsl2-validation/metadata.json` | **verified** |
| No silent upgrade; stop/report if blocked | No version substituted; M1 PASS, no stop conditions triggered; constraints documented | **verified** |
| Multi-profile support, independent versions/baselines/results; no cross-profile merging | `config/toolchains.yaml` (default + disabled template); profile field in metadata/summary; per-run baseline; synthetic profile-isolation tests | **implemented + unit-tested**; only default profile built/validated |
| Kyber round-3 retained, not renamed ML-KEM | Inventory and docs label Kyber/90s as round-3 Kyber, not FIPS-203 ML-KEM | **verified** |
| No mixing native ML-KEM with OQS | OpenSSL 3.2 alpha2 has no native ML-KEM; implementation map records `oqsprovider`/liboqs vs `default` | **verified** |
| Formal data only Linux x86_64 bare metal/VM; WSL2/Docker dev only | Classifier→`wsl2`; `formal_data:false`; formal guard refuses ineligible envs; no native Windows benchmark path | **verified** |
| C/C++ CMake, Python 3, no Java | Root `CMakeLists.txt`; Python package + CLI; no Java | **verified** |
| Security: old/pre-release toolchain; isolated/loopback-only; self-signed certs | Bind guard (loopback or explicit isolated subnet); netns 10.200.0.0/24; self-signed ECDSA P-256 test cert; warning in README/docs; test-only key stored in run certs | **verified** |

## 3. KEM primitive (`kem_bench`)

| Requirement | Evidence | Status |
|---|---|---|
| Single generic program over liboqs unified API | `src/kem_bench/kem_bench.c`; `OQS_KEM_alg_*` enumeration; one timing switch/loop; no algorithm names/branches | **verified** |
| Separate KeyGen/Encaps/Decaps timing; monotonic clock | `CLOCK_MONOTONIC_RAW` around only the liboqs call; `CLOCK_PROCESS_CPUTIME_ID` CPU time; raw per-sample JSONL; summary medians/p95/p99/min/max | **verified** |
| Shared-secret consistency; not encrypt-only | Per-sample verification outside timing for all operations + validation record; 44/44 validation ok; 0 failures | **verified** |
| Randomness semantics | liboqs standard `OQS_randombytes`; keygen/encaps RNG inside timed call consistently; documented | **verified** |
| Adaptive sampling, warmup/iterations/time budget, actual n | 20 iterations default (15 HQC/Frodo, 12 BIKE, 10 McEliece); warmup 2/1; all caps reached inside budget; actual n in raw/summary; budget_exhausted recorded | **verified** |
| perf cycles/instructions graceful degradation | Attempted `perf stat`; unavailable in WSL2 (perf wrapper lacks kernel 6.18 tools, no `cpu` PMU source); reason recorded in metadata/report; no fake counts | **verified graceful degradation** |
| Memory definitions separate: sizes, heap, process RSS | pk/sk/ct/ss per algorithm; libmemcount LD_PRELOAD heap fields (per-op peak delta, total alloc bytes/count, frees, live-after); single-algorithm process RSS baseline/peak/end (`VmHWM` peak; `ru_maxrss` fallback); `rss.valid`; NB: peak RSS uses `/proc/self/status VmHWM` because WSL2 inherits `ru_maxrss` across fork+exec | **verified** |
| CLI `--list`, `--algorithm`, `--operations`, `--warmup`, `--iterations`, `--time-budget`, `--jsonl`, `--single-algorithm`, `--memory-probe`, etc. | `kem_bench --help`; raw/process JSON; tests | **verified** |
| Raw JSONL + summary + metadata | raw `raw/kem/<alg>/{timing,memory}.jsonl` + process JSON; summary/report/metadata | **verified** |

## 4. TLS benchmark (`tls_bench`)

| Requirement | Evidence | Status |
|---|---|---|
| Single generic driver, client/server, pinned libssl | `src/tls_bench/tls_bench.c`; CMake target; RPATH verified pinned OpenSSL | **verified** |
| TLS 1.3 only; full fresh handshake; no tickets/resume/0-RTT; fresh SSL | TLS1.3 min/max; fixed AES-128-GCM; num_tickets 0, cache off, early data 0; fresh TCP+SSL; all valid records `session_reused=false`, `new_session_tickets=0`, no resumption | **verified** |
| One target group both sides; no HRR; no extra key share | `SSL_set1_groups_list` single group; checks `single_group`, `single_key_share`, `server_key_share`, `group_ok`; `hrr=false`; `client_supported_groups=1`, `client_key_shares=1`, `server_key_shares=1`; 0 violations | **verified** (HRR negative path unit-tested; cannot be triggered with single target group) |
| Fixed cipher/cert/signature; no client auth; fixed TCP | `TLS_AES_128_GCM_SHA256`; ECDSA P-256 self-signed; `ecdsa_secp256r1_sha256`; no client auth; cert verify + SHA-256 fingerprint; fixed socket params | **verified** |
| TCP time vs TLS handshake time; client/server CPU | client `tcp_connect_ns` + `duration_ns` around `SSL_connect`; server `duration_ns` around `SSL_accept`; CPU via `CLOCK_PROCESS_CPUTIME_ID`; joined in summary | **verified** |
| p50/p95/p99, min/max, CPU, bytes, packets, RTT | R7 stats; CPU medians; counting-BIO wire bytes (exact; scope `wire`), ClientHello bytes, message bytes; TCP_INFO segments/RTT; TCP connect; `extra_rtts` HRR flag + derived `observed_rtts` | **verified** |
| Failure/timeout/HRR/resume/wrong-group counts and reasons | Raw statuses + `checks`, `tls.failures` (0 in delivered run), exit 5 paths; failure-path tests (bad group, timeout, cert failure, memory hook missing, etc.) | **verified** |
| Baseline X25519 same profile/cert/cipher/env (+P-256) | Per scenario: baseline first, same cert/cipher/env, pinned CPUs 2/6; x25519 primary; P-256 secondary | **verified** |
| Slowdowns: S_time, S_time_delta, S_cpu client/server, S_bytes, S_mem | 0 ms: 92/92 groups finite including S_mem_heap; 50 ms: 68 finite; 24 extra-RTT groups classified `large_message` with no finite S_* (assignment rule), observed_rtts 2.06–3.49; baseline self-ratio; null on missing/invalid; raw retained | **verified** |
| Bytes scope and formulas extensible/documented | `bytes_scope=wire` for all valid pairs; formulas in `docs/METHODOLOGY.md`; raw T/CPU/bytes retained; config `analysis.slowdown_formulas` & `extra_rtt` | **verified** |

## 5. TLS memory

| Requirement | Evidence | Status |
|---|---|---|
| Baseline/peak RSS for client and server | process JSON `rss.baseline_kib`/`peak_kib`/`end_kib`; `VmHWM` peak; `valid=true`; e.g. x25519 client baseline ~8.2 MB peak ~8.8 MB | **verified** |
| Peak RSS and delta after N handshakes | timing runs (17–33 handshakes), heap probe (4), long-run (105); process JSON + summary | **verified** |
| Single-handshake memory allocation | 92/92 heap probes at 0 ms under LD_PRELOAD; x25519 client peak delta 77,608 B/890 allocs, server 71,152 B/575; kyber768 84,048/901 and 72,264/587; HQC-128 90,944/1264; scope documented (malloc-family heap only; single-threaded) | **verified** |
| Long-run RSS growth trend | 12 representative groups × 105 connections (5 warmup + 100 measured); per-handshake `rss_kib` trace; x25519 8760→8788 KiB (no growth); 3 figures on memory | **verified** |
| Static key sizes vs process memory separated | Inventory sizes, heap probe, process RSS reported in distinct sections; docs explain | **verified** |

## 6. Scenarios and fairness

| Requirement | Evidence | Status |
|---|---|---|
| 0 ms loopback; client/server pinned different CPUs | RTT measured mean 0.027 ms (min 0.023/max 0.034); taskset client CPU 2, server CPU 6; siblings 2-3/6-7; same_core=false | **verified** |
| ~50 ms netem RTT; actual measured; skip marked if no permission | isolated netns/veth, netem 25 ms each egress; ping measured mean 50.140 ms (min 50.099/max 50.214, 10/10, 0% loss, tolerance 10 ms); teardown ok; non-root permission tests: skip marked, exit 6 if required, no fake RTT | **verified** |
| Serial single connection; warmup then samples; repeated rounds | single connection per handshake; warmup 2 (3 for baselines); 15 measured (30 baselines); independent keypairs/handshakes per sample; KEM samples fresh randomness | **verified** |
| Iteration/time budgets; slow code KEMs bounded | per-algorithm overrides (McEliece 10, BIKE 12, HQC/Frodo 15); KEM 8 s budget; all iteration caps reached; run completed | **verified** |
| Configs, certs, env, commands, raw data saved | metadata + config.snapshot (run-time + analysis policy note) + certs + raw + logs + manifest; command logged | **verified** |
| Failure handling not hidden | Inventory/summary/report include all targets; delivered run 0 failures; 24 large_message classifications explicit; failure/resilience tests | **verified** |

## 7. Analysis, output, CLI

| Requirement | Evidence | Status |
|---|---|---|
| R7 quantiles; formulas; synthetic validation | `python/pqbench/stats.py`, `analysis.py`; `tests/test_stats_synthetic.py`, `tests/reference.py`; verifier independently recomputes median/S_time/S_* from raw (931 checks PASS) | **verified** |
| Run directory contents | metadata.json, config.snapshot/, raw/, summary.json/csv, slowdowns.csv, report.md, figures/ (8), logs/, certs/, manifest.json (3227 files) | **verified** |
| CLI list profiles/algorithms/groups; filters; budgets; full matrix; analyze; validate; plots | `./pqbench --help`, subcommands; E2E runs; `analyze --run-dir` regenerates summary/report/figures; `validate` passes; formal guard; error exits | **verified** |
| Failure/error exits; toolchain unavailable; bad config/group; netem unavailable | `tests/test_cli_errors.py`, `tests/test_env_and_guard.py`; orch-dev resilience runs (exit 2/3/4/5/6; no run dir on bad target; skip without fake RTT) | **verified** |
| Unified schema / docs | `docs/SCHEMA.md`; harness raw schema 1.0; process JSON; summary/slowdown schemas; schema tests | **verified** |

## 8. Tests and verification

| Item | Evidence | Status |
|---|---|---|
| Verifier | `python3 scripts/verify_run.py results/20261215T132036Z-wsl2-validation` → PASS, 931 checks, 0 warnings/0 errors (independent recomputation; invariant, coverage, classification, large_message checks) | **verified** |
| Unit/integration suite | `PQB_TEST_LOG=/tmp/pqbench-tests-final.log bash scripts/run_tests.sh` (or `PYTHONPATH=python python3 -m unittest discover -s tests -v`): **186 tests, 185 passed, 0 failed, 1 skipped**, exit 0, ~4–5 min. Skip: real 50 ms netem test requires root/CAP_NET_ADMIN (non-root skip/exit-6 behavior covered by `test_cli_errors.NetemUnavailable`; delivered 50 ms semantics covered by `test_delivered_run`). Modules re-run on frozen artifacts: delivered_run 10, e2e 17 (+1 skip), tls_invariants 18, cli_errors 24, kem_real 15, tls_smoke 8, static 24, env/guard 35, toolchain 2, discovery 9, stats 24 — all OK | **verified** |
| KEM consistency | real Kyber768/HQC-128/BIKE-L1/Classic McEliece tests; all pass; 44/44 raw validation records | **verified** |
| TLS smoke/invariants | x25519 baseline + lattice/code/hybrid + negative/injection/large_message tests; all pass; delivered run verified read-only | **verified** |
| Formula/error/harness-constraint tests | synthetic fixtures + independent reference; CLI/guard tests; static C checks (24); manifest/raw hashes; verifier | **verified** |

## 9. Known limitations / unverified items

- **Formal data not collected.** All delivered timing is WSL2 development
  validation (virtualized; shared host; `formal_data:false`). Formal data
  requires bare metal or a standalone Linux VM on x86_64 with CPU/power state
  controlled; the pipeline supports it (`--mode formal` when eligible).
- **Dockerfile unexecuted.** Docker was unavailable on the host; the
  Dockerfile/scripts mirror the natively validated WSL2 path but the container
  build itself is supplied/unverified.
- **Windows bootstrap** wrappers were dry-run/guard-tested on Windows; internal
  build/run commands were validated directly in WSL2, not via a clean
  first-time `bootstrap_wsl.ps1` run.
- **perf** unavailable in WSL2 (no kernel 6.18 perf tooling, no CPU PMU event
  source); cycles/instructions were not collected and are recorded as such.
- **Extra-RTT classification** at 50 ms is analysis-level, based on
  `observed_rtts = median TLS duration / measured mean RTT > 1.5` with the
  measured RTT ≥ 5 ms (config `analysis.extra_rtt`). It flags 24 HQC/Frodo +
  hybrid groups (observed ~2.06–3.49 RTT, wire 7.7–44.5 KB, 7–25 TCP segments)
  as `large_message`; no finite S_* is computed for them at 50 ms, per the
  assignment. These handshakes completed with TLS 1.3, no HRR and one key share;
  the extra round trip correlates with large flights (likely TCP
  segmentation/Nagle/delayed-ACK; no packet capture was taken). Exact cause is
  not claimed.
- **Capture-based packet counts** were not collected (no tcpdump); `TCP_INFO`
  segment counts/RTT are reported instead. `extra_rtts` in raw records is the
  HRR-based count (0 everywhere in the delivered run); derived `observed_rtts`
  is reported separately.
- **Heap accounting** is malloc-family heap only (glibc `malloc_usable_size`),
  single-threaded, excludes stack/static/mmap/secure heap and internal libc
  hidden-alias allocations; fixed overhead baseline is excluded from per-op
  deltas. Peak RSS is VmHWM (per-mm) with ru_maxrss fallback (WSL2 inheritance
  caveat documented).
- **History/version quirks:** liboqs 0.7.2 exposes round-3 Kyber (not ML-KEM);
  `x448_bikel3` is an EVP KEM but not a TLS group; Classic McEliece is not
  exposed by oqs-provider 0.4.0 (key share > TLS 16-bit bound), KEM-only.
- **Scope:** no signatures, no Java TLS, no hash-based KEMs, no concurrency/
  throughput, serial single connections only, one host/profile; n=15–30 per
  group (tails are indicative). Default OpenSSL 3.2 alpha2 + oqs-provider 0.4.0
  are legacy/pre-release and must not be used for real security.
- **Analysis-policy provenance:** the `analysis.extra_rtt` rule was added after
  the timing run; raw files and timing parameters are unchanged. Run-time
  snapshot is preserved as `config.snapshot/bench.run-time.yaml`; updated
  analysis snapshot and `ANALYSIS_POLICY_NOTE.md` are in the run directory;
  `metadata.post_run_analysis_policy_update` records hashes and scope.

## 10. Final artifact hashes

See `results/20261215T132036Z-wsl2-validation/manifest.json` (refreshed after
final regeneration) and `metadata.json` for toolchain/binary/certificate/config
hashes. The run's `summary.json`, `summary.csv`, `slowdowns.csv`, `report.md`,
figures and manifest are regenerated from raw data by
`./pqbench analyze --run-dir results/20261215T132036Z-wsl2-validation`.
