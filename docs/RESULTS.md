# Validation results

**Run:** `20261215T132036Z-wsl2-validation` — the delivered full-matrix
benchmark run, executed in WSL2 Ubuntu 24.04 on 2026-12-15.

> **Data classification: `development-validation` (`formal_data: false`).**
> This run was executed in **WSL2** (virtualized), which is a
> development/validation environment by design. **It is not formal benchmark
> data and cannot be promoted to formal data.** Formal measurements require
> Linux x86_64 bare metal or a standalone Linux VM (`--mode formal`); **no
> formal run was performed in this delivery.** Use these numbers for
> functional validation and within-run comparisons only. See
> [`METHODOLOGY.md`](METHODOLOGY.md) §2.

> **Verification:** full matrix exit code 0; `scripts/verify_run.py` reports
> **PASS — 931 checks passed, 0 errors, 0 warnings** on the final
> re-aggregated artifacts; 44/44 KEM and 92/92 TLS group smoke tests passed;
> no failures, skips or error-bucket entries; 0 warnings. Test suite:
> **186 tests — 185 passed, 0 failed, 1 skipped** (root/netem-only test); see
> §8.
>
> **Transparency note — analysis-only policy update:** after the timing run
> finished, the assignment's extra-round-trip requirement was added as a
> **new analysis-only rule** (`analysis.extra_rtt` in `config/bench.yaml`).
> Raw timings/RTT/JSONL were **not modified**; all 1330 `raw/` files re-hashed
> unchanged; the run-time config is preserved as
> `config.snapshot/bench.run-time.yaml`, with the full provenance in
> `config.snapshot/ANALYSIS_POLICY_NOTE.md` and
> `metadata.json → post_run_analysis_policy_update`. The rule classifies 24
> groups at `rtt_50ms` as `large_message` (extra RTT) and withholds finite
> slowdowns for that scenario; `rtt_0ms` results are unaffected. See §5.

---

## 1. Run identity and environment

| Field | Value |
|---|---|
| Run id | `20261215T132036Z-wsl2-validation` |
| Command | `./pqbench run --mode validation --output-dir results/20261215T132036Z-wsl2-validation --force` (as root, for the netem scenario) |
| Run directory | [`results/20261215T132036Z-wsl2-validation/`](../results/20261215T132036Z-wsl2-validation/) |
| Profile / toolchain | `oqs-3.2.0-alpha2__oqsprov-0.4.0`: OpenSSL 3.2.0-alpha2 (`1e6b4baf…`) + liboqs 0.7.2 (`ea44f391…`) + oqs-provider 0.4.0 (`3f3d8a8c…`) |
| Environment class | `wsl2` (kernel `6.18.33.2-microsoft-standard-WSL2`, Ubuntu 24.04.4 LTS) |
| Host | `LAPTOP-DJIG462T`; 13th Gen Intel Core i7-13650HX; 20 logical CPUs / 10 physical cores; 11.54 GiB RAM |
| Data class / formal | `development-validation` / `formal_data: false` |
| CPU affinity | **pinned**: client CPU 2, server CPU 6 (`taskset -c`); siblings 2–3 and 6–7; `same_core: false`; SMT active (`smt/active=1`) |
| CPU state | scaling governor / `no_turbo` unavailable in WSL2; SMT active recorded; nothing guessed |
| Test certificate | ECDSA P-256, `ecdsa-with-SHA256`, `CN=pqbench-benchmark, O=pqbench`; SHA-256 fingerprint `c256ab6bd07e8b704e6efedf8451f31e6bfdb7cfefb2d9833a2bdf7b5d1c6497`; client verification OK |
| perf | **unavailable** (WSL2): `perf stat failed (exit 2): WARNING: perf not found for kernel 6.18.33.2-microsoft`; recorded as `perf.available: false`, no cycles/instructions invented |
| Warnings / skips / failures | 0 warnings; 0 skipped; 0 failures; 0 error-bucket entries |
| Timing | Discovery 13:20:37→13:22:58Z; KEM 13:22:58→13:24:13Z; TLS+probes 13:24:16→13:32:41Z; aggregation/report 13:32:41→13:37:38Z; run finished 13:39:44Z (≈19 min wall) |
| Environment details | `metadata.json`: `environment`, `toolchain`, `affinity`, `certs`, `scenarios`, `perf`, `discovery`, `post_run_analysis_policy_update` |

The run is **one** WSL2 run on one machine. It is not a formal benchmark
result and is not a substitute for bare-metal/VM measurements.

---

## 2. Coverage, completion and measured RTT

| Item | Result |
|---|---|
| KEM algorithms benchmarked | **44 / 44 `ok`** (including 10 Classic McEliece KEM-only; 34 exposed as TLS groups) |
| KEM validation / per-sample checks | all `ok`; no correctness failures |
| KEM memory probes | 44 / 44 (`LD_PRELOAD=libmemcount.so`; 3 measured samples per algorithm: keygen/encaps/decaps) |
| TLS groups benchmarked | **92**: 34 pure-PQ + 56 hybrid + 2 baselines (`x25519`, `P-256`) |
| TLS @ `rtt_0ms` | **92 / 92 `ok`** (all 92 with finite slowdowns) |
| TLS @ `rtt_50ms` | **68 `ok`** + **24 `large_message`** (extra-RTT classification; all 92 completed TLS 1.3 handshakes); group-level statuses: 68 `ok`, 24 `large_message` (the 24 keep valid `rtt_0ms` results) |
| Discovery smoke | 44/44 KEM self-tests + 92/92 TLS handshakes passed |
| Heap probes | 92 / 92 groups at `rtt_0ms` |
| Long-run RSS | 12 representative groups × 100 handshakes at `rtt_0ms` (baseline + one per family/category/security level, capped at 12) |
| Records per scenario | 1,596 client + 1,596 server records = 186 warmup + 1,410 measured (2 baselines × 30 measured, 90 groups × 15 measured) |
| HRR / resumption / tickets / early data | 0 (all valid handshakes: `hrr=false`, `clienthello_count=1`, `session_reused=false`, `new_session_tickets=0`, one key share) |

### Measured RTT (actual, via ping; never assumed)

| Scenario | Configured | Measured mean | min / max / mdev | Packets / loss | Tolerance | Within tolerance |
|---|---:|---:|---|---:|---:|---|
| `rtt_0ms` (loopback) | 0 ms | **0.027 ms** | 0.023 / 0.034 / 0.003 ms | 10/10, 0% | ±5 ms | yes |
| `rtt_50ms` (netem netns, 25 ms each way) | 50 ms | **50.140 ms** | 50.099 / 50.214 / 0.033 ms | 10/10, 0% | ±10 ms | yes |

Raw ping logs: `logs/ping_rtt_0ms.log`, `logs/ping_rtt_50ms.log`; netem
setup/teardown: `logs/netem_setup.log`, `logs/netem_teardown.log`; parsed RTT:
`raw/rtt/rtt_0ms.json`, `raw/rtt/rtt_50ms.json`, `metadata.json → scenarios`.
The 50 ms scenario used isolated netns `pqb-srv`/`pqb-cli` + veth, 25 ms
one-way delay per egress, private `10.200.0.0/24`; teardown succeeded.

---

## 3. KEM primitive results

All 44 algorithms `ok`; per-operation medians from valid measured samples
(`phase=measure`, `ok=true`, `timing_instrumented=false`). `n` = 20 for fast
KEMs, 15 for HQC/Frodo, 12 for BIKE, 10 for Classic McEliece (per-algorithm
time budgets). Timings below are **medians in microseconds**; the KEM measure
covers only the liboqs call (`CLOCK_MONOTONIC_RAW`), with verification and
buffer setup outside timing.

| KEM | Family | keygen µs (n) | encaps µs (n) | decaps µs (n) |
|---|---|---:|---:|---:|
| Kyber512 | lattice | 15.6 (20) | 16.0 (20) | 14.5 (20) |
| Kyber768 | lattice | 33.7 (20) | 23.3 (20) | 19.3 (20) |
| Kyber1024 | lattice | 27.6 (20) | 34.6 (20) | 23.1 (20) |
| Kyber768-90s | lattice | 14.5 (20) | 20.3 (20) | 16.9 (20) |
| NTRU-HPS-2048-509 | lattice | 35.6 (20) | 11.8 (20) | 11.0 (20) |
| NTRU-HRSS-701 | lattice | 72.5 (20) | 15.3 (20) | 21.2 (20) |
| ntrulpr761 | lattice | 23.9 (20) | 28.2 (20) | 26.8 (20) |
| sntrup761 | lattice | 183.4 (20) | 20.4 (20) | 18.5 (20) |
| FrodoKEM-640-AES | lattice | 238.5 (15) | 305.9 (15) | 265.6 (15) |
| Saber-KEM | lattice | 24.2 (20) | 32.7 (20) | 32.7 (20) |
| BIKE-L1 | code | 125.5 (12) | 28.9 (12) | 443.3 (12) |
| BIKE-L3 | code | 347.9 (12) | 67.4 (12) | 1,322.4 (12) |
| HQC-128 | code | 32.0 (15) | 50.5 (15) | 91.8 (15) |
| HQC-192 | code | 62.9 (15) | 118.0 (15) | 203.9 (15) |
| HQC-256 | code | 107.3 (15) | 198.0 (15) | 350.4 (15) |
| Classic-McEliece-348864 | code | 62,809.1 (10) | 19.4 (10) | 44.1 (10) |
| Classic-McEliece-6688128 | code | 311,331.9 (10) | 68.2 (10) | 102.6 (10) |
| Classic-McEliece-8192128 | code | 256,279.0 (10) | 57.6 (10) | 122.8 (10) |

Observations:

- Classic McEliece keygen dominates (62.8–311.3 ms) while encaps/decaps are
  tens of microseconds; Classic McEliece is **KEM-only** (not exposed as a
  TLS group by oqs-provider 0.4.0; public keys 261 KB–1.36 MB exceed the TLS
  KeyShare bound).
- BIKE decapsulation is the slowest non-McEliece operation (BIKE-L3 1.32 ms);
  HQC and FrodoKEM encaps/decaps are hundreds of microseconds; Kyber, NTRU,
  NTRU Prime, Saber and Lightsaber are tens of microseconds.
- Full 44-algorithm table (including all sizes and memory): report §7.1–7.4
  and `summary.csv`.

![KEM per-operation median timing](../results/20261215T132036Z-wsl2-validation/figures/kem_timing.png)

---

## 4. TLS 1.3 handshakes at `rtt_0ms` (92/92 `ok`)

Primary metric: **client TLS handshake `duration_ns`** (full handshake,
excluding TCP connect; loopback actual RTT 0.027 ms). `S_time` = ratio of
client medians to the same-run `x25519` baseline; `S_bytes` = handshake wire
bytes ratio; `S_cpu_*` = client/server process CPU ratios; `S_mem_peak_rss` =
server VmHWM peak RSS ratio; `S_mem_heap` = server per-handshake heap peak
delta ratio. Baseline medians: `x25519` 0.694 ms client / 0.751 ms server,
1,112 wire bytes; `P-256` 0.852 ms / 0.901 ms.

| Group | Cat | Client ms | Server ms | S_time | S_cpu c | S_cpu s | S_bytes | S_rss | S_heap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| x25519 (baseline) | baseline | 0.694 | 0.751 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| P-256 (baseline) | baseline | 0.852 | 0.901 | 1.227 | 1.205 | 1.113 | 1.059 | 1.005 | 1.041 |
| kyber512 | pure_pq | 0.629 | 0.684 | 0.907 | 0.929 | 0.872 | 2.345 | 1.059 | 1.010 |
| kyber768 | pure_pq | 0.634 | 0.671 | 0.914 | 0.901 | 0.870 | 2.978 | 1.048 | 1.016 |
| kyber1024 | pure_pq | 0.672 | 0.675 | 0.969 | 0.934 | 0.914 | 3.755 | 1.060 | 1.021 |
| hqc128 | pure_pq | 0.718 | 0.748 | 1.034 | 1.158 | 1.065 | 6.987 | 1.061 | 1.031 |
| hqc256 | pure_pq | 1.454 | 1.509 | 2.095 | 2.137 | 1.961 | 20.462 | 1.079 | 1.370 |
| bikel1 | pure_pq | 1.332 | 1.380 | 1.919 | 2.205 | 1.240 | 3.736 | 1.027 | 1.021 |
| bikel3 | pure_pq | 2.814 | 2.856 | 4.055 | 4.754 | 2.077 | 6.509 | 1.035 | 1.042 |
| frodo640aes | pure_pq | 1.640 | 1.603 | 2.363 | 2.199 | 2.442 | 18.324 | 1.052 | 1.378 |
| frodo640shake | pure_pq | 3.414 | 3.395 | 4.919 | 4.059 | 4.961 | 18.324 | 1.061 | 1.378 |
| x25519_kyber512 | hybrid | 0.947 | 0.864 | 1.365 | 1.261 | 1.166 | 2.403 | 1.046 | 1.017 |
| p384_kyber768 | hybrid | 4.324 | 4.419 | 6.231 | 4.638 | 6.873 | 3.153 | 1.073 | 1.097 |
| x448_kyber768 | hybrid | 1.373 | 1.367 | 1.979 | 1.769 | 1.921 | 3.079 | 1.053 | 1.023 |
| p521_kyber1024 | hybrid | 8.120 | 8.066 | 11.701 | 8.285 | 13.274 | 3.995 | 1.079 | 1.113 |
| p256_hqc128 | hybrid | 1.756 | 1.777 | 2.530 | 2.456 | 2.338 | 7.104 | 1.083 | 1.104 |
| p521_hqc256 | hybrid | 8.677 | 8.617 | 12.503 | 9.244 | 13.858 | 20.701 | 1.101 | 1.472 |
| p521_frodo1344shake | hybrid | 18.379 | — | 26.482 | 20.195 | — | 39.989 | — | 2.309 |

`—` = not quoted in this summary table; the full table (all 92 groups) is in
`report.md` §8.1 / `summary.json` / `slowdowns.csv`.

**Range and extremes (92 `ok` groups):** `S_time` 0.872–26.482, median 2.391.

- Lowest `S_time`: `ntrulpr761` 0.872 (0.605 ms), `kyber512` 0.907,
  `kyber768` 0.914, `saber` 0.924, `kyber90s512` 0.945.
- Highest `S_time`: `p521_frodo1344shake` 26.482 (18.379 ms), `p521_ntru_hrss1373`
  18.296, `p521_ntru_hps40961229` 16.647, `p521_frodo1344aes` 16.526,
  `frodo1344shake` 15.759.
- At loopback (`rtt_0ms`), the 0.694 ms X25519 baseline is dominated by fixed
  TLS work (ECDSA P-256 certificate/signature verification, key schedule,
  record protection) rather than key exchange; many small PQ groups add only a
  few tens of µs, so several have median client handshake time at or below the
  baseline (e.g. Kyber768: keygen+encaps+decaps ≈ 0.076 ms total; wire 3,312 B
  vs 1,112 B, hence `S_bytes` 2.978). **`S_time < 1` here does not mean PQ is
  generally faster than X25519**; it reflects this fixed-work, loopback, small-n
  setup. Use the KEM primitive and CPU/byte ratios alongside `S_time`.
- Large-message groups (HQC/Frodo) are already visibly slower at 0 ms
  (`S_time` 1.03–26.5) and carry much larger handshakes (7.7–44.5 KB).

![TLS slowdowns at rtt_0ms (ratios vs x25519 baseline)](../results/20261215T132036Z-wsl2-validation/figures/tls_slowdowns_rtt_0ms.png)

---

## 5. TLS 1.3 handshakes at `rtt_50ms` (68 `ok`, 24 `large_message`)

Measured mean RTT: **50.140 ms**. At this scenario the round trip dominates
small handshakes. 68 groups are `ok` with finite slowdowns; 24 groups (all HQC
and FrodoKEM families and their hybrids) completed TLS 1.3 but needed **extra
round trip(s)** and are classified `large_message` under the assignment rule.

### 5.1 The extra-RTT / `large_message` rule

Defined in `config/bench.yaml → analysis.extra_rtt` (analysis-only; see
[`METHODOLOGY.md`](METHODOLOGY.md) §8.1):

- applies only when the scenario's **measured** mean RTT is ≥ 5 ms (`rtt_0ms`
  actual 0.027 ms ⇒ inapplicable; `rtt_50ms` actual 50.140 ms ⇒ applies);
- `observed_rtts = median(client TLS handshake duration) / measured mean RTT`;
- if `observed_rtts > 1.5`, the group/scenario is classified `large_message`
  (transport extra RTT): the handshake is valid (TLS 1.3, target group, no
  HRR, one key share) and its observed timings/bytes/segments are retained,
  but **no finite `S_*` ratios are computed for that scenario**;
- this is **not** HRR: `hrr` is `false` and `extra_rtts` (HRR counter) is 0 for
  all 92 groups; `observed_rtts` is a transport multi-RTT indicator;
- the same groups keep their valid `rtt_0ms` slowdowns (the rule is
  inapplicable at 0 ms RTT); the 24 `large_message` scenarios are **not**
  handshake failures and are not in the error buckets.

**Separation in this run:** max non-flagged `observed_rtts` = **1.31**
(`p521_ntru_hrss1373`, 65.6 ms); min flagged = **2.06** (`frodo640aes`,
103.3 ms); threshold 1.5 separates the clusters cleanly.

### 5.2 `ok` groups (68) — selected rows

`S_mem_heap` is null at `rtt_50ms` (heap probe runs at `rtt_0ms` only) with
note "heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms"; it
does not make the row `not_computed` (the five core ratios are present).
`S_mem_peak_rss` uses the timing-process VmHWM peak RSS for this scenario.

| Group | Cat | Client ms | S_time | S_cpu c | S_cpu s | S_bytes | S_rss |
|---|---|---:|---:|---:|---:|---:|---:|
| x25519 (baseline) | baseline | 52.653 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| P-256 (baseline) | baseline | 53.120 | 1.009 | 1.172 | 1.153 | 1.059 | 1.000 |
| kyber512 | pure_pq | 52.976 | 1.006 | 1.060 | 0.998 | 2.345 | 1.054 |
| kyber768 | pure_pq | 52.688 | 1.001 | 0.998 | 1.006 | 2.979 | 1.054 |
| kyber1024 | pure_pq | 53.411 | 1.014 | 1.065 | 1.076 | 3.755 | 1.057 |
| kyber90s768 | pure_pq | 53.185 | 1.010 | 0.996 | 0.921 | 2.978 | 1.037 |
| ntru_hps2048509 | pure_pq | 52.340 | 0.994 | 1.051 | 1.083 | 2.192 | 1.062 |
| ntrulpr761 | pure_pq | 56.538 | 1.074 | 1.132 | 1.067 | 2.919 | 1.044 |
| sntrup761 | pure_pq | 56.084 | 1.065 | 1.318 | 1.327 | 2.911 | 1.052 |
| lightsaber | pure_pq | 53.576 | 1.018 | 0.983 | 0.988 | 2.201 | 1.052 |
| saber | pure_pq | 55.923 | 1.062 | 1.077 | 0.979 | 2.806 | 1.046 |
| bikel1 | pure_pq | 53.670 | 1.019 | 2.049 | 1.321 | 3.736 | 1.044 |
| bikel3 | pure_pq | 55.026 | 1.045 | 3.941 | 1.829 | 6.509 | 1.043 |
| x25519_kyber512 | hybrid | 52.920 | 1.005 | 1.196 | 1.205 | 2.403 | 1.053 |
| p384_kyber768 | hybrid | 56.289 | 1.069 | 3.971 | 5.626 | 3.153 | 1.075 |
| x448_kyber768 | hybrid | 53.431 | 1.015 | 1.717 | 1.840 | 3.078 | 1.054 |
| p521_kyber1024 | hybrid | 60.922 | 1.157 | 6.786 | 10.491 | 3.995 | 1.090 |
| x25519_bikel1 | hybrid | 53.831 | 1.022 | 2.176 | 1.520 | 3.793 | 1.037 |
| p384_bikel3 | hybrid | 58.615 | 1.113 | 6.819 | 6.407 | 6.683 | 1.067 |
| p521_ntru_hrss1373 | hybrid | 65.6 | 1.246 | — | — | — | — |

**Range (68 `ok` groups):** `S_time` **0.983–1.246**, median 1.022. CPU ratios
range from ≈0.9 to 10.5 (e.g. large hybrids), byte ratios 2.2–6.7 (non-flagged
groups). `S_time` near 1.0 for small groups shows the 50 ms round trip
dominating; the extra-CPU groups (large hybrids/hybrids with bigger key
shares) still complete within ~1 RTT.

### 5.3 `large_message` groups (24) — extra-RTT classification, no finite `S_*`

All 24 completed TLS 1.3 handshakes with no HRR and one key share
(`status: large_message` at the scenario level and at the group level;
**not** handshake failures; not in error buckets; `tls.failures` is empty).
Observed values are retained in `summary.json` (`tls.large_message` list and
per-scenario `observed_rtts`, `classification`, `large_message_reason/note`,
`extra_rtt` with median handshake, wire/message/ClientHello bytes, TCP
segments and `n`), in `slowdowns.csv` (empty `S_*` cells, `status:
large_message`, extra-RTT note) and in the report. The same 24 groups have
`rtt_0ms` scenario status `ok` and finite `rtt_0ms` slowdowns.

| Group | Cat | Client median ms | observed_rtts | Wire bytes | TCP segs (in/out) |
|---|---|---:|---:|---:|---:|
| frodo640aes | pure_pq | 103.3 | 2.06 | 20,376 | 13 / 15 |
| p256_frodo640aes | hybrid | 103.9 | 2.07 | 20,506 | 13 / 15 |
| hqc128 | pure_pq | 104.5 | 2.08 | 7,770 | 7 / 8 |
| hqc192 | pure_pq | 104.8 | 2.09 | 14,588 | 11 / 12 |
| x25519_hqc128 | hybrid | 104.8 | 2.09 | 7,834 | 7 / 8 |
| p256_hqc128 | hybrid | 105.3 | 2.10 | 7,900 | 7 / 8 |
| x25519_frodo640aes | hybrid | 105.6 | 2.11 | 20,440 | 13 / 15 |
| hqc256 | pure_pq | 106.3 | 2.12 | 22,754 | 15 / 15 |
| x448_hqc192 | hybrid | 106.4 | 2.12 | 14,700 | 11 / 12 |
| frodo640shake | pure_pq | 106.7 | 2.13 | 20,376 | 13 / 15 |
| p384_hqc192 | hybrid | 108.6 | 2.17 | 14,782 | 11 / 12 |
| x25519_frodo640shake | hybrid | 110.9 | 2.21 | 20,440 | 13 / 15 |
| p256_frodo640shake | hybrid | 111.5 | 2.22 | 20,506 | 13 / 15 |
| p521_hqc256 | hybrid | 113.2 | 2.26 | 23,020 | 15 / 15 |
| frodo976aes | pure_pq | 158.5 | 3.16 | 32,416 | 19 / 20 |
| x448_frodo976aes | hybrid | 158.9 | 3.17 | 32,528 | 19 / 20 |
| frodo1344aes | pure_pq | 160.0 | 3.19 | 44,202 | 25 / 26 |
| p384_frodo976aes | hybrid | 162.1 | 3.23 | 32,610 | 19 / 20 |
| frodo976shake | pure_pq | 162.2 | 3.24 | 32,416 | 19 / 20 |
| x448_frodo976shake | hybrid | 163.4 | 3.26 | 32,528 | 19 / 20 |
| p384_frodo976shake | hybrid | 165.7 | 3.30 | 32,610 | 19 / 20 |
| frodo1344shake | pure_pq | 167.7 | 3.34 | 44,202 | 25 / 26 |
| p521_frodo1344aes | hybrid | 167.8 | 3.35 | 44,468 | 25 / 27 |
| p521_frodo1344shake | hybrid | 174.9 | 3.49 | 44,468 | 25 / 27 |

(Observed medians: 103.3–174.9 ms; 2.06–3.49× measured RTT; handshake wire
bytes 7.7–44.5 KB; TCP segments include both directions from `TCP_INFO`.)

**Interpretation:** at 50 ms the HQC/Frodo handshakes take ≈2–3.5 RTT rather
than 1 RTT, correlated with large handshake flights (large ClientHello/key
share and server flight; more TCP segments — likely a TCP segmentation /
Nagle / delayed-ACK interaction with the 25 ms netem egress delay, though no
packet capture was used so the exact transport mechanism is not attributed
beyond the observed timings/bytes/segments). They are valid handshakes, not
failures; according to the assignment rule they are recorded as
`large_message` and **excluded from finite slowdowns at `rtt_50ms`**. Do not
report finite `S_time` for these groups at `rtt_50ms`; their raw observed
values are retained (timing rows in `summary.csv` keep the observed stats/n
with `status="large_message"`, and `tls_observed_rtts` rows carry
`observed_rtts` in unit `rtt_multiple`), and their `rtt_0ms` slowdowns are
valid. Report §8.3 lists the full extra-RTT table and explanation; figures
mark the flagged groups with `*` in the timing charts and exclude them from
the 50 ms slowdown chart.

---

## 6. Memory

Three layers are kept separate: static algorithm sizes (bytes), process RSS
(VmRSS baseline/end + VmHWM peak, KiB), and per-call glibc heap accounting
(`libmemcount`, bytes). See [`METHODOLOGY.md`](METHODOLOGY.md) §9.

### 6.1 KEM

- **Static sizes** (e.g. Kyber768 pk/sk/ct/ss = 1,184/2,400/1,088/32 B;
  HQC-256 = 7,245/7,285/14,469/64 B; Classic-McEliece-8192128 =
  1,357,824/14,080/240/32 B) are in `summary.json`/`ALGORITHMS.md`.
- **Process RSS delta peak** (single-algorithm timing process, `rss.valid=true`):
  Kyber512 3,064 KiB; Kyber768 3,012 KiB; HQC-128 3,272 KiB; HQC-256 3,376 KiB;
  FrodoKEM-640-AES 3,052 KiB; BIKE-L1 3,044 KiB; Classic-McEliece-348864
  5,492 KiB; 6688128 8,792 KiB; 8192128 9,092 KiB. The increase for McEliece
  reflects key/ciphertext buffers (static sizes up to ~1.4 MB), not a leak.
- **Heap peak delta per call** (memory probe; buffers allocated before the
  marker): 0–840 B for keygen/encaps/decaps across the sample above (mostly
  232–840 B; e.g. Kyber768 840 B per op; NTRU-HPS-2048-509 keygen 0 B /
  encaps & decaps 232 B; HQC-128 264/288/288 B). This is allocator activity
  *inside* the timed liboqs call, not total key memory; allocations done by
  the harness outside the marker are excluded by design. Probe `n=1` per
  operation; `timing_instrumented=true` records are excluded from timing
  stats.
- Memory probe: 44/44 algorithms present; RSS (timing process) vs heap probe
  are separate processes.

### 6.2 TLS

Per-handshake heap peak delta (`LD_PRELOAD` heap probe, `rtt_0ms`, n=3 per
side) and process peak RSS (VmHWM):

| Group | Heap server B | Heap client B | RSS peak server KiB | RSS peak client KiB | Long-run source | Server retained (100 conn) |
|---|---:|---:|---:|---:|---|---:|
| x25519 | 71,152 | 77,608 | 8,968 | 8,816 | long_run | 0 KiB |
| P-256 | 74,056 | 80,608 | 8,940 | 8,872 | timing_rss_trace | (30 pts) 0 KiB |
| kyber512 | 71,880 | 81,968 | 9,264 | 9,372 | long_run | 4 KiB |
| kyber768 | 72,264 | 84,048 | 9,428 | 9,276 | long_run | 4 KiB |
| kyber1024 | 72,648 | 86,320 | 9,432 | 9,356 | long_run | 20 KiB |
| hqc128 | 73,368 | 90,944 | 9,344 | 9,372 | timing_rss_trace | (15 pts) 0 KiB |
| hqc256 | 97,504 | 120,896 | 9,560 | 9,536 | long_run | 20 KiB |
| bikel1 | 72,616 | 88,336 | 9,148 | 9,100 | long_run | 16 KiB |
| bikel3 | 74,168 | 98,880 | 9,320 | 9,204 | long_run | 12 KiB |
| frodo640aes | 98,040 | 133,864 | 9,344 | 9,348 | timing_rss_trace | (15 pts) 4 KiB |
| p384_kyber768 | 78,056 | 98,368 | 9,524 | 9,460 | long_run | **252 KiB** |
| x448_kyber768 | 72,792 | 84,720 | 9,316 | 9,288 | timing_rss_trace | (15 pts) 0 KiB |
| p521_kyber1024 | 79,176 | 101,856 | 9,592 | 9,536 | long_run | **276 KiB** |
| p256_hqc128 | 78,536 | 104,240 | 9,496 | 9,524 | timing_rss_trace | (15 pts) 32 KiB |
| p521_hqc256 | 104,736 | 136,512 | 9,732 | 9,860 | timing_rss_trace | (15 pts) 36 KiB |

- **Heap:** per-handshake heap deltas rise with key-share/message size
  (x25519 ≈71–78 KB; HQC-256 ≈98–121 KB; Frodo640AES ≈98–134 KB;
  p256_frodo640aes ≈109–146 KB); client deltas exceed server deltas. This is
  glibc heap made during the handshake window (allocator usable bytes), not
  total process memory.
- **Process RSS:** ~8.9–9.9 MiB peak across groups (server/client), with
  deltas of ≈0.6–1.4 MiB above the initialized baseline.
- **Long-run RSS (12 groups × 100 handshakes, `rtt_0ms`):** x25519 flat;
  pure-PQ groups retained 4–20 KiB (0.04–0.21%); five hybrid groups
  (`p256_kyber512`, `p384_kyber768`, `p521_kyber1024`, `p256_bikel1`,
  `p384_bikel3`) retained ≈216–276 KiB server-side (client 224–300 KiB;
  2.3–2.9%; slope ≈2.2–2.9 KiB/connection). The cause was not isolated
  (allocator/cache growth vs provider/path behaviour); this is a **follow-up
  observation**, not a confirmed leak and not proof of leak-freedom. See
  `tls_rss_trend.png` and report §9.3.
- CSV: headline `operation="memory"` rows (TLS = median heap peak delta;
  KEM = RSS delta peak), detail `memory.<metric>` rows, `memory.long_run.*`
  for the 12 dedicated long-run groups, and `memory.timing_rss.*` for
  timing-trace fallback groups.

![TLS long-run RSS trend (dedicated long-run groups)](../results/20261215T132036Z-wsl2-validation/figures/tls_rss_trend.png)

---

## 7. Failures, skips, perf and warnings

- **Failures:** 0. Error buckets (`total`, `failed`, `hrr`, `resumed`,
  `wrong_group`, `wrong_version`, `timeout`, `other`) are all 0 at both
  scenarios; `tls.failures` is empty; no `failure.json` files.
- **Skips:** 0. Both RTT scenarios ran (`rtt_0ms` and `rtt_50ms`); netem setup
  and teardown succeeded as root.
- **HRR / resumption / tickets / early data:** 0 across all 184
  group-scenario records (1,596 client + 1,596 server records per scenario;
  all `hrr=false`, `session_reused=false`, `new_session_tickets=0`).
- **`large_message`:** 24 groups at `rtt_50ms` (extra-RTT transport
  classification, §5) — valid handshakes, not failures, not in error buckets,
  no finite `S_*` at `rtt_50ms`; `rtt_0ms` results remain valid.
- **perf:** unavailable (WSL2); `perf.available=false` with reason;
  `logs/perf_probe.log` saved; no cycles/instructions invented.
- **Warnings:** 0 in `metadata.json`/`summary.json`/report.
- **Exceptions:** none; run exit code 0; aggregation/report generation
  completed; manifest refreshed after re-aggregation.

---

## 8. Verification and reproducibility

- **Independent run verifier:** `python3 scripts/verify_run.py results/20261215T132036Z-wsl2-validation`
  — **RESULT: PASS**, 931 checks passed, 0 errors, 0 warnings on the final
  re-aggregated artifacts (recomputes R7 medians and slowdowns from raw JSONL
  independently of the aggregator; checks data class, coverage, KEM
  validation/memory, TLS invariants, failure/skip handling and that
  failed/invalid/large-message groups have no finite slowdowns).
- **Re-aggregation:** `./pqbench analyze --run-dir results/20261215T132036Z-wsl2-validation`
  regenerates `summary.json`, `summary.csv`, `slowdowns.csv`, `report.md` and
  all 8 figures deterministically from `raw/` + `config.snapshot/`; the
  manifest is refreshed. The delivered run's outputs were regenerated this way
  after the analysis-only extra-RTT policy update (raw data unmodified; 1,330
  `raw/` files re-hashed with 0 mismatches; see
  `config.snapshot/ANALYSIS_POLICY_NOTE.md`).
- **Manifest and artifact integrity:** `manifest.json` (generated
  `2026-12-15T14:04:45Z`; 3,229 files, 1,330 raw files, 892 JSONL files,
  12,605 records, 8 figures) lists every raw/log/config/cert/report/figure
  file with role, size, SHA-256 and (for JSONL) record counts and phase/
  record-type breakdowns. All key artifacts match the manifest:

  | Artifact | Size | SHA-256 |
  |---|---:|---|
  | `manifest.json` | 1,861,144 B | `deb507310b560dc59b17f92e2b7f7e4d6aa4c6fc5752c0774635047db489bc21` |
  | `summary.json` | 4,025,570 B | `cd68be53b29f54549a083ca020f7b58c45bfaccac9b8b7f0a30b5712cf0ce1d9` |
  | `summary.csv` | 872,982 B | `c115534379f2f7f87ff54122f944274c618df509173b5d7f242afaa3b3279b6d` |
  | `slowdowns.csv` | 39,773 B | `4f3b68f18394a4013181cdf7681e8afe685e1e42057bb6b5d1ee1199bf5707c0` |
  | `report.md` | 297,409 B | `08db2ebcefd6f8558497b92e315e2db003ec99a724d490cc55af1f4d9cb80681` |
  | `metadata.json` | 90,738 B | `bbc3e04b208f4ce27953d7b0cc0eb01d5f24623ff22c2134f16b61a6a03a1e8e` |

  The manifest was refreshed after the final analysis-only re-aggregation;
  raw data was not modified by the policy update (1,330/1,330 raw files
  re-hashed unchanged, see `config.snapshot/ANALYSIS_POLICY_NOTE.md`).
- **Test suite:** `scripts/run_tests.sh -v` (or `PYTHONPATH=python python3 -m
  unittest discover -s tests -v`) — see [`tests/README.md`](../tests/README.md)
  for modules, skip policy and coverage gaps.

- **Test-suite result (final artifacts):** `PQB_TEST_LOG=/tmp/pqbench-tests-final.log
  bash scripts/run_tests.sh` (or `PYTHONPATH=python python3 -m unittest
  discover -s tests -v`) → **186 tests, 185 passed, 0 failed, 1 skipped**
  (runner exit 0; ≈4–5 min; non-root). The one skip is
  `test_e2e_pipeline.RTT50msReal.test_real_50ms_scenario` (requires
  root/`CAP_NET_ADMIN` for real netem namespaces; unavailable-permission
  behaviour is covered by `test_cli_errors.NetemUnavailable` and the delivered
  50 ms semantics by `test_delivered_run`). Module breakdown: delivered_run 10
  OK, e2e 17 OK (+1 skip), tls_invariants 18 OK, cli_errors 24 OK, kem_real 15
  OK, tls_smoke 8 OK, static_harness 24 OK, env_and_guard 35 OK, toolchain 2
  OK, discovery_inventory 9 OK, stats_synthetic 24 OK. The suite covers static
  harness constraints, environment/formal guard, CLI exit codes, real KEM/TLS
  smoke, synthetic statistics/slowdowns, TLS invariants, discovery/inventory,
  toolchain checks, a real E2E pipeline run and read-only checks of this
  delivered run; see [`tests/README.md`](../tests/README.md).

- **Toolchain evidence (independent of the benchmark run):**
  [`results/m1-toolchain/`](../results/m1-toolchain/) and
  [`M1_BUILD_REPORT.md`](M1_BUILD_REPORT.md): pinned builds/checksums,
  provider load, 44/91/90 inventory, 90/90 provider TLS groups passing real
  TLS 1.3 smoke, clean scripted rebuild verification, harness RPATH/ldd checks.
- **Reproduce:** build with `scripts/build_toolchain.sh` +
  `scripts/build_bench.sh`; run `./pqbench run --mode validation` on WSL2/
  Docker or `--mode formal` on eligible Linux hardware; verify with
  `scripts/verify_run.py`.

---

## 9. Interpretation and caveats

- **Not formal data.** WSL2 virtualization, vCPU scheduling and host load
  affect absolute timings; these results are development-validation. Formal
  data requires bare-metal/VM Linux x86_64 with `--mode formal`; none was
  collected. Never merge absolute times across profiles/data classes.
- **`S_time < 1` at `rtt_0ms`** for small PQ groups is expected in this
  fixed-work loopback setup (ECDSA cert/signature + key schedule dominate the
  0.694 ms X25519 baseline; Kyber/NTRU/Saber primitives cost tens of µs).
  It is not evidence that PQ key exchange is generically faster than X25519;
  compare CPU, byte and primitive metrics, and note n=15/30 and single-run
  noise.
- **`rtt_50ms`:** compare only the 68 `ok` groups for finite slowdowns; the 24
  HQC/Frodo(+hybrid) groups are `large_message` (2.06–3.49 RTT) and have no
  finite `S_*` for that scenario. `S_mem_heap` is N/A at 50 ms (heap probe at
  0 ms).
- **Small n and tail percentiles:** n=15 (or 30 for baselines) per handshake
  statistic; p95/p99 are interpolated near the sample extremes. No confidence
  intervals, significance tests or repeated runs. Do not over-interpret small
  differences or p99.
- **CPU state / affinity:** pinned client CPU 2 / server CPU 6 on distinct
  cores (siblings 2–3 / 6–7; `same_core=false`), SMT active; scaling
  governor/no-turbo unavailable in WSL2 (recorded as "unavailable"). Check
  metadata before quoting pinned numbers.
- **Serial single connections; no concurrency/throughput; no network loss/
  reordering/bandwidth impairment; no packet capture** (`TCP_INFO` + message/
  BIO counters only); server/client handshake times have different boundaries;
  `S_time` is client handshake wall time; `S_time_delta = S_time − 1`.
- **Memory scope:** heap = glibc usable bytes during a single call/handshake
  window (single-threaded; excludes stack/static/direct mmap and buffers
  allocated outside the marker; perturbs timing and is excluded from timing
  stats); RSS = process-level VmRSS/VmHWM (coarse; includes libraries/arenas;
  valid only for single-group/single-algorithm processes); long-run RSS =
  100 handshakes for 12 representative groups, a coarse growth indicator, not
  a leak proof.
- **Kyber is round-3**, not FIPS-203 ML-KEM; Classic McEliece is KEM-only;
  signatures/Java/other stacks are out of scope; pre-release/legacy toolchain
  is for benchmarking only (not production).
- **Dockerfile unverified** (Docker unavailable); **Windows bootstrap**:
  wrappers dry-run/formal-guard tested, internal steps validated in WSL2;
  **build-script edge options** (`--clean`/`--force` on `/opt/pqbench`,
  `--no-download`, `--reset-sources`, non-default profile) not separately
  exercised in M1. Full limitations:
  [`METHODOLOGY.md`](METHODOLOGY.md) §11.

---

## 10. Unverified items (explicit)

- **Formal bare-metal/standalone-VM data:** not performed; no formal claims.
- **Docker image:** supplied but not built/run (Docker absent on dev host).
- **Clean-machine Windows `bootstrap_wsl.ps1` end-to-end:** not separately
  evidenced; wrapper WSL detection/path conversion/dry-run/guards tested, and
  the underlying build/harness/toolchain steps were validated directly in
  WSL2.
- **Build-script edge paths:** `--clean`/`--force` on `/opt/pqbench`,
  `--no-download` offline, `--reset-sources`, non-default profile build,
  `build_bench.sh --clean`/`--toolchain-prefix`.
- **perf cycles/instructions:** unavailable in WSL2 (graceful degradation
  recorded); no hardware-counter data.
- **Repeated runs / other hosts / other profiles:** not characterized; one
  WSL2 run on one machine.

---

## 11. Artifact index

Run directory: [`results/20261215T132036Z-wsl2-validation/`](../results/20261215T132036Z-wsl2-validation/)

| Artifact | Contents |
|---|---|
| [`report.md`](../results/20261215T132036Z-wsl2-validation/report.md) | Auto-generated report (~2,000 lines): data-class warning, environment, method, RTT actuals, full KEM/TLS/memory tables, §8.3 extra-RTT/`large_message` table, failures, perf, limitations, figures |
| [`summary.json`](../results/20261215T132036Z-wsl2-validation/summary.json) | Canonical structured summary (KEM, TLS, slowdowns, memory, RTT, observed_rtts/extra-RTT classifications, perf, warnings) |
| [`summary.csv`](../results/20261215T132036Z-wsl2-validation/summary.csv) | Tidy long-format metrics — **5,276 rows**: timing, `tls_observed_rtts`, headline/detail memory, long-run/timing-RSS |
| [`slowdowns.csv`](../results/20261215T132036Z-wsl2-validation/slowdowns.csv) | 184 rows (92 groups × 2 scenarios): **160 `ok`** (92 `rtt_0ms` + 68 `rtt_50ms`) + **24 `large_message`** (`rtt_50ms`); 0 `not_computed`/`failed`; `S_*` and notes |
| [`metadata.json`](../results/20261215T132036Z-wsl2-validation/metadata.json) | Environment, toolchain, cert, RTT actuals, affinity, perf, discovery, policy-update provenance |
| [`manifest.json`](../results/20261215T132036Z-wsl2-validation/manifest.json) | Every file with role/context/SHA-256/record counts |
| [`config.snapshot/`](../results/20261215T132036Z-wsl2-validation/config.snapshot/) | Verbatim config snapshots incl. `bench.run-time.yaml` and `ANALYSIS_POLICY_NOTE.md` |
| [`raw/`](../results/20261215T132036Z-wsl2-validation/raw/) | Raw KEM/TLS JSONL, process JSON, RTT measurements |
| [`logs/`](../results/20261215T132036Z-wsl2-validation/logs/) | run/discovery/KEM/TLS/netem/ping/perf logs |
| [`figures/`](../results/20261215T132036Z-wsl2-validation/figures/) | `kem_timing.png`, `kem_memory.png`, `tls_timing_rtt_{0,50}ms.png`, `tls_slowdowns_rtt_{0,50}ms.png`, `tls_memory.png`, `tls_rss_trend.png` |
| [`certs/`](../results/20261215T132036Z-wsl2-validation/certs/) | Test-only cert/key + `cert.meta.json` (never trust/reuse) |
| [`docs/ALGORITHMS.md`](ALGORITHMS.md) | Generated inventory; 44/44 KEM + 92/92 TLS smoke passed |
| [`results/m1-toolchain/`](../results/m1-toolchain/) | Toolchain build/validation evidence; [`M1_BUILD_REPORT.md`](M1_BUILD_REPORT.md) |

Reproduction commands:

```bash
# verify the delivered run independently (read-only)
python3 scripts/verify_run.py results/20261215T132036Z-wsl2-validation

# re-aggregate from raw + config snapshots (rewrites summary/csv/report/figures)
./pqbench analyze --run-dir results/20261215T132036Z-wsl2-validation

# run the test suite
scripts/run_tests.sh -v
```
