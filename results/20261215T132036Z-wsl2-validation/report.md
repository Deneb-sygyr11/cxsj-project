# PQ KEM / TLS benchmark report — `20261215T132036Z-wsl2-validation`

**Profile:** `oqs-3.2.0-alpha2__oqsprov-0.4.0` · **Data class:** `development-validation` · **Formal data:** `false` · **Generated (UTC):** 2026-12-15T13:55:45Z

> **⚠ DEVELOPMENT-VALIDATION DATA — NOT FORMAL BENCHMARK DATA.** Environment class `wsl2`, `data_class: development-validation`, `formal_data: false`. WSL2, containers and non-eligible virtualised/Windows environments can never produce formal data; use these numbers only for functional validation and within-run comparisons, not as formal benchmark evidence. Absolute times from different profiles/data classes must never be merged.

## 1. Run overview

| Field | Value |
| --- | --- |
| Run id | `20261215T132036Z-wsl2-validation` |
| Profile | `oqs-3.2.0-alpha2__oqsprov-0.4.0` |
| Data class | `development-validation` |
| Formal data | `false` |
| Environment class | `wsl2` |
| Generated at (UTC) | `2026-12-15T13:55:45Z` |
| Metadata source | `run_dir/metadata.json` |
| Config source | `snapshot` |
| Inventory source | `snapshot` |
| Run directory | `20261215T132036Z-wsl2-validation` |


**At a glance**

- **KEM algorithms:** 44 listed — 44 ok, 0 failed, 0 skipped, 0 unsupported.
- **TLS groups:** 92 listed — 68 ok, 24 large_message, 0 failed, 0 skipped, 0 unsupported.
- **Scenarios (groups):** `rtt_0ms`: 92 ok / 0 failed / 0 skipped; `rtt_50ms`: 68 ok / 24 large_message / 0 failed / 0 skipped.
- **Slowdown rows:** 184 — 160 ok, 24 large_message (extra RTT; no finite S_*), 0 not computed, 0 failed.
- **Baseline group:** `x25519`.
- **Warnings:** 0 (see §13).

## 2. Data classification and environment

Environment facts recorded in `metadata.json`:

| Key | Value |
| --- | --- |
| `affinity.allowed.client` | True |
| `affinity.allowed.server` | True |
| `affinity.client_cpu` | 2 |
| `affinity.client_taskset` | taskset, -c, 2 |
| `affinity.core_ids.client` | pkg0:core1 |
| `affinity.core_ids.server` | pkg0:core3 |
| `affinity.enabled` | True |
| `affinity.errors` | — |
| `affinity.note` | pinned via taskset: client CPU 2, server CPU 6 |
| `affinity.online.client` | True |
| `affinity.online.server` | True |
| `affinity.pinned` | True |
| `affinity.same_core` | False |
| `affinity.server_cpu` | 6 |
| `affinity.server_taskset` | taskset, -c, 6 |
| `affinity.siblings.client` | 2-3 |
| `affinity.siblings.server` | 6-7 |
| `affinity.strict` | False |
| `affinity.taskset_available` | True |
| `affinity.warnings` | — |
| `classification.environment_class` | wsl2 |
| `classification.evidence.arch` | x86_64 |
| `classification.evidence.distro` | Ubuntu 24.04.4 LTS |
| `classification.evidence.os_name` | posix |
| `classification.evidence.platform` | linux |
| `classification.evidence.wsl_reasons` | /proc/version matches microsoft\|WSL, /proc/sys/kernel/osrelease matches microsoft\|WSL, WSL_INTEROP/WSL_DISTRO_NAME environment present, /run/systemd/container='wsl' |
| `classification.facts.arch` | x86_64 |
| `classification.facts.container_env` | — |
| `classification.facts.containerenv` | False |
| `classification.facts.dmi_product` | — |
| `classification.facts.dmi_vendor` | — |
| `classification.facts.dockerenv` | False |
| `classification.facts.hypervisor_flag` | True |
| `classification.facts.hypervisor_type` | — |
| `classification.facts.osrelease` | 6.18.33.2-microsoft-standard-WSL2 |
| `classification.facts.platform` | linux |
| `classification.facts.proc_version` | Linux version 6.18.33.2-microsoft-standard-WSL2 (root@f1bbfb02316b) (gcc (GCC) 13.2.0, GNU ld (GNU Binutils) 2.41) #1 SMP PREEMPT_DYNAMIC Thu Jun 18 21:54:43 UTC 2026 |
| `classification.facts.wsl_env` | True |
| `classification.formal_eligible` | False |
| `classification.reasons` | WSL2 kernel: /proc/version matches microsoft\|WSL; /proc/sys/kernel/osrelease matches microsoft\|WSL; WSL_INTEROP/WSL_DISTRO_NAME environment present; /run/systemd/container='wsl' |
| `compiler.cc.available` | True |
| `compiler.cc.path` | /usr/bin/cc |
| `compiler.cc.version` | cc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| `compiler.cmake.available` | True |
| `compiler.cmake.path` | /usr/bin/cmake |
| `compiler.cmake.version` | cmake version 3.28.3 |
| `compiler.gcc.available` | True |
| `compiler.gcc.path` | /usr/bin/gcc |
| `compiler.gcc.version` | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| `cpu.allowed_cpus` | 0-19 |
| `cpu.logical_cpus` | 20 |
| `cpu.model_name` | 13th Gen Intel(R) Core(TM) i7-13650HX |
| `cpu.online_cpus` | 0-19 |
| `cpu.per_cpu.0.core` | pkg0:core0 |
| `cpu.per_cpu.0.siblings` | 0-1 |
| `cpu.per_cpu.1.core` | pkg0:core0 |
| `cpu.per_cpu.1.siblings` | 0-1 |
| `cpu.per_cpu.10.core` | pkg0:core5 |
| `cpu.per_cpu.10.siblings` | 10-11 |
| `cpu.per_cpu.11.core` | pkg0:core5 |
| _…_ | _80 more field(s) in metadata.json_ |

Formal data may only be produced on `linux-baremetal` or `linux-vm` in formal mode. `wsl2`, `container` and `windows-dev` are always `development-validation` (`formal_data: false`); the formal guard must refuse such environments unless explicitly overridden, in which case the run is still non-formal. Absolute timings from different profiles/data classes are never combined; slowdown ratios are computed only within this run/profile/scenario and against this run's own baseline.

## 3. Toolchain

| Key | Value |
| --- | --- |
| `actual.binaries.kem_bench.executable` | True |
| `actual.binaries.kem_bench.path` | /mnt/d/肥鱼工作区/pq-kem-tls-bench/build/bench/bin/kem_bench |
| `actual.binaries.kem_bench.present` | True |
| `actual.binaries.kem_bench.sha256` | 02e753f073a6673b05095b42adc989ef5748e09360634fcfef3a6de179536926 |
| `actual.binaries.kem_bench.size_bytes` | 64920 |
| `actual.binaries.kem_bench.version` | kem_bench 1.0.0 schema_version: 1.0 liboqs_version: 0.7.2 |
| `actual.binaries.kem_bench.version_exit_code` | 0 |
| `actual.binaries.libmemcount.executable` | True |
| `actual.binaries.libmemcount.path` | /mnt/d/肥鱼工作区/pq-kem-tls-bench/build/bench/bin/libmemcount.so |
| `actual.binaries.libmemcount.present` | True |
| `actual.binaries.libmemcount.sha256` | 679aaa0d6366c38f6848f57a07fa247dd1e31070ee675edd55a4485ac7a02afc |
| `actual.binaries.libmemcount.size_bytes` | 17472 |
| `actual.binaries.tls_bench.executable` | True |
| `actual.binaries.tls_bench.path` | /mnt/d/肥鱼工作区/pq-kem-tls-bench/build/bench/bin/tls_bench |
| `actual.binaries.tls_bench.present` | True |
| `actual.binaries.tls_bench.sha256` | 757d06ef959df305963546573479e8a2d410889e3869e42389d166ebac2b4b1e |
| `actual.binaries.tls_bench.size_bytes` | 103224 |
| `actual.binaries.tls_bench.version` | tls_bench 1.0.0 (schema 1.0; OpenSSL 3.2.0-alpha2 28 Sep 2023) |
| `actual.binaries.tls_bench.version_exit_code` | 0 |
| `actual.build_config.path` | /mnt/d/肥鱼工作区/pq-kem-tls-bench/build/bench/build_config.txt |
| `actual.build_config.present` | True |
| `actual.build_config.text` | cmake_version=3.28.3 build_type=Release c_compiler=/usr/bin/cc 13.3.0 openssl_version=3.2.0 openssl_root=/opt/pqbench/openssl-3.2.0-alpha2 liboqs_root=/opt/pqbench/liboqs-0.7.2 liboqs_include=/opt/pqbench/liboqs-0.7.2... |
| `actual.captured_at_utc` | 2026-12-15T13:32:41Z |
| `actual.liboqs.lib_dir` | /opt/pqbench/liboqs-0.7.2/lib |
| `actual.liboqs.libraries` | liboqs.so, liboqs.so.0.7.2, liboqs.so.2 |
| `actual.liboqs.present` | True |
| `actual.openssl.enginesdir` | /opt/pqbench/openssl-3.2.0-alpha2/lib64/engines-3 |
| `actual.openssl.modulesdir` | /opt/pqbench/openssl-3.2.0-alpha2/lib64/ossl-modules |
| `actual.openssl.openssldir` | /opt/pqbench/openssl-3.2.0-alpha2/ssl |
| `actual.openssl.sha256` | eeaf662b39cf22854d6e312f6a7fb7448fb433820819e4bdd3fea2a51fcb858a |
| `actual.openssl.version` | OpenSSL 3.2.0-alpha2 28 Sep 2023 (Library: OpenSSL 3.2.0-alpha2 28 Sep 2023) |
| `actual.openssl.version_a` | OpenSSL 3.2.0-alpha2 28 Sep 2023 (Library: OpenSSL 3.2.0-alpha2 28 Sep 2023) built on: Tue Dec 15 12:39:45 2026 UTC platform: linux-x86_64 options:  bn(64,64) compiler: gcc -fPIC -pthread -m64 -Wa,--noexecstack -Wall ... |
| `actual.provider.load.default_active` | True |
| `actual.provider.load.exit_code` | 0 |
| `actual.provider.load.oqsprovider_active` | True |
| `actual.provider.load.output` | Providers:   default     name: OpenSSL Default Provider     version: 3.2.0     status: active   oqsprovider     name: OpenSSL OQS Provider     version: 0.4.0     status: active |
| `actual.provider.module_path` | /opt/pqbench/oqs-provider-0.4.0/lib/oqsprovider.so |
| `actual.provider.present` | True |
| `actual.provider.provider_dir` | /opt/pqbench/oqs-provider-0.4.0/lib |
| `actual.provider.sha256` | 03c9cc9ed17c34607e8cf2f8173ed986d292baea0a3001c68fdc415da12cdda6 |
| `label` | OpenSSL 3.2.0-alpha2 + oqs-provider 0.4.0 + liboqs 0.7.2 (Kyber round 3) |
| `liboqs.commit` | ea44f391fd8f43dad6d42026e5c631f82e561a5a |
| `liboqs.lib_dir` | /opt/pqbench/liboqs-0.7.2/lib |
| `liboqs.name` | liboqs |
| `liboqs.prefix` | /opt/pqbench/liboqs-0.7.2 |
| `liboqs.tag` | 0.7.2 |
| `liboqs.version` | 0.7.2 |
| `library_versions.binaries.kem_bench.sha256` | 02e753f073a6673b05095b42adc989ef5748e09360634fcfef3a6de179536926 |
| `library_versions.binaries.kem_bench.version` | kem_bench 1.0.0 schema_version: 1.0 liboqs_version: 0.7.2 |
| `library_versions.binaries.libmemcount.sha256` | 679aaa0d6366c38f6848f57a07fa247dd1e31070ee675edd55a4485ac7a02afc |
| _…_ | _24 more field(s) in metadata.json_ |

> **Naming note:** Kyber entries in this toolchain are **round-3 Kyber** from liboqs 0.7.2, not FIPS-203 ML-KEM. Names are kept verbatim.

## 4. Method summary

- **Quantiles:** linear interpolation R type 7 (`linear_r7`): `h = (n-1)p`, `q = x[floor(h)] + (h-floor(h)) * (x[floor(h)+1] - x[floor(h)])`; p50 is the median. Timing unit is nanoseconds (ns).
- **KEM validity:** stats use raw samples with `phase == "measure"`, `ok == true`, `status == "ok"`, correctness checks true and `timing_instrumented` not true. Validation (`record_type == "validation"`) and warmup records never enter timing stats. Memory-probe rows require `timing_instrumented == true` and are excluded from timing stats.
- **TLS validity:** client and server records are joined on `connection_index`; both must exist, both must be `phase == "measure"`, `status == "ok"`, `ok == true` and pass all recorded checks. HRR (`hrr`, ClientHello/ServerHello count > 1), resumption (`session_reused`), wrong negotiated/expected group, wrong TLS version, timeouts and any check/invariant failure (e.g. `client_key_shares != 1`, tickets, early data, missing/invalid `duration_ns`) are excluded from valid stats and counted in the error buckets.
- **TLS timing:** client median is the median of client `duration_ns` (from before `SSL_connect()` to its return); server median is reported separately from server `duration_ns` (after `accept()` through `SSL_accept()`). CPU medians use each side's own `cpu_ns`. `tcp_connect_ns` is client-only.
- **Bytes:** median of `handshake_wire_bytes` when `bytes_scope == "wire"`; otherwise the fallback `handshake_message_bytes` when `bytes_scope == "handshake_messages"`. Scopes are never mixed: `S_bytes` requires baseline and group to share a known scope, otherwise it is null with a note.
- **Baseline / slowdowns:** baseline is the configured primary baseline group (`x25519` by default) measured in the same run/profile/scenario. Formulas: `S_time = med(T_g)/med(T_b)`, `S_time_delta = (med(T_g)-med(T_b))/med(T_b)`, `S_cpu_client = med(CPU_client_g)/med(CPU_client_b)`, `S_cpu_server = med(CPU_server_g)/med(CPU_server_b)`, `S_bytes` (scope-aware as above), `S_mem_peak_rss = server_peak_rss_g/server_peak_rss_b` (`S_mem_peak_rss_client` also retained in `summary.json`), `S_mem_heap = med(heap_peak_delta_g)/med(heap_peak_delta_b)` from the 0 ms heap probe (`S_mem_heap_client` also retained).
- **Slowdown status:** no value is fabricated; a missing input, invalid/failed sample, or zero denominator yields `null`. The five **core** ratios (`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) determine the row status: `ok` when all five are computed; `not_computed` when a core ratio is missing/invalid (the note lists it); `failed` when the group/scenario failed or the baseline is invalid. `S_mem_peak_rss` and `S_mem_heap` are **optional memory extras** — they may be `null` with an explanatory note without forcing `not_computed` (e.g. `S_mem_heap` at 50 ms, where the heap probe runs only at 0 ms).
- **Extra-RTT / large-message classification:** at scenarios with a non-trivial measured RTT (`analysis.extra_rtt.min_measured_rtt_ms`, default 5 ms), `observed_rtts = median(client TLS handshake duration) / measured mean RTT`. If `observed_rtts > threshold_rtt_multiple` (default 1.5), the handshake completed but needed extra RTT(s): the scenario and group are classified `large_message` (transport extra RTT), `observed_rtts` / bytes / TCP segment counts / reason are recorded, and **no finite `S_*` ratios are computed for that scenario** (all `S_*` null, slowdown status `large_message`). Raw timings, CPU, bytes and TCP statistics remain reported. At `rtt_0ms` the test is inapplicable (measured RTT ~0.03 ms), so 0 ms slowdowns remain valid. HRR is separately forbidden and is never a valid handshake.
- **Memory definitions:** static algorithm sizes (bytes) are configuration/validation constants; process RSS (KiB, whole process including shared libraries) is attributable only because each KEM/group ran in its own process; heap probe (bytes) covers malloc-family allocations around the KEM call / TLS handshake via `libmemcount` LD_PRELOAD (single-threaded, timing_instrumented); long-run RSS is a per-handshake `rss_kib` trace at 0 ms. These four views are reported separately and must not be conflated.

See `docs/METHODOLOGY.md` and `docs/DESIGN_SPEC.md` for the full contract.

## 5. RTT scenarios (actual measurements)

| Scenario | Mode | Configured RTT (ms) | Actual mean (ms) | Actual min (ms) | Actual max (ms) | Ping count | Tolerance (ms) | Within tolerance | Status | Log |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rtt_0ms` | loopback | 0.000 | 0.027 | 0.023 | 0.034 | 10 | 5.000 | yes | ok | [logs/ping_rtt_0ms.log](logs/ping_rtt_0ms.log) |
| `rtt_50ms` | netem_netns | 50.000 | 50.140 | 50.099 | 50.214 | 10 | 10.000 | yes | ok | [logs/ping_rtt_50ms.log](logs/ping_rtt_50ms.log) |

Actual RTT is measured (ping, recorded in `metadata.json`), never assumed. `rtt_0ms` runs on loopback and its measured value is recorded rather than hard-coded to zero; `rtt_50ms` uses isolated netns/veth with netem delay. A skipped scenario is reported with its reason; it is never replaced by a fabricated RTT.

## 6. Inventory coverage, failures and skips

### 6.1 KEM inventory

All 44 inventory/selected KEM algorithms are listed: 44 ok, 0 failed, 0 skipped, 0 unsupported.

| Algorithm | Family | Category | Status | Self-test | Verified samples | Failure / notes |
| --- | --- | --- | --- | --- | --- | --- |
| [BIKE-L1](raw/kem/BIKE-L1/timing.jsonl) | code | pure_pq | ok | yes | 39 | — |
| [BIKE-L3](raw/kem/BIKE-L3/timing.jsonl) | code | pure_pq | ok | yes | 39 | — |
| [Classic-McEliece-348864](raw/kem/Classic-McEliece-348864/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-348864f](raw/kem/Classic-McEliece-348864f/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-460896](raw/kem/Classic-McEliece-460896/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-460896f](raw/kem/Classic-McEliece-460896f/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-6688128](raw/kem/Classic-McEliece-6688128/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-6688128f](raw/kem/Classic-McEliece-6688128f/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-6960119](raw/kem/Classic-McEliece-6960119/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-6960119f](raw/kem/Classic-McEliece-6960119f/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-8192128](raw/kem/Classic-McEliece-8192128/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [Classic-McEliece-8192128f](raw/kem/Classic-McEliece-8192128f/timing.jsonl) | code | pure_pq | ok | yes | 33 | — |
| [HQC-128](raw/kem/HQC-128/timing.jsonl) | code | pure_pq | ok | yes | 51 | — |
| [HQC-192](raw/kem/HQC-192/timing.jsonl) | code | pure_pq | ok | yes | 51 | — |
| [HQC-256](raw/kem/HQC-256/timing.jsonl) | code | pure_pq | ok | yes | 51 | — |
| [Kyber512](raw/kem/Kyber512/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [Kyber768](raw/kem/Kyber768/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [Kyber1024](raw/kem/Kyber1024/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [Kyber512-90s](raw/kem/Kyber512-90s/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [Kyber768-90s](raw/kem/Kyber768-90s/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [Kyber1024-90s](raw/kem/Kyber1024-90s/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [NTRU-HPS-2048-509](raw/kem/NTRU-HPS-2048-509/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [NTRU-HPS-2048-677](raw/kem/NTRU-HPS-2048-677/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [NTRU-HPS-4096-821](raw/kem/NTRU-HPS-4096-821/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [NTRU-HPS-4096-1229](raw/kem/NTRU-HPS-4096-1229/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [NTRU-HRSS-701](raw/kem/NTRU-HRSS-701/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [NTRU-HRSS-1373](raw/kem/NTRU-HRSS-1373/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [ntrulpr653](raw/kem/ntrulpr653/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [ntrulpr761](raw/kem/ntrulpr761/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [ntrulpr857](raw/kem/ntrulpr857/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [ntrulpr1277](raw/kem/ntrulpr1277/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [sntrup653](raw/kem/sntrup653/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [sntrup761](raw/kem/sntrup761/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [sntrup857](raw/kem/sntrup857/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [sntrup1277](raw/kem/sntrup1277/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [LightSaber-KEM](raw/kem/LightSaber-KEM/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [Saber-KEM](raw/kem/Saber-KEM/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [FireSaber-KEM](raw/kem/FireSaber-KEM/timing.jsonl) | lattice | pure_pq | ok | yes | 66 | — |
| [FrodoKEM-640-AES](raw/kem/FrodoKEM-640-AES/timing.jsonl) | lattice | pure_pq | ok | yes | 51 | — |
| [FrodoKEM-640-SHAKE](raw/kem/FrodoKEM-640-SHAKE/timing.jsonl) | lattice | pure_pq | ok | yes | 51 | — |
| [FrodoKEM-976-AES](raw/kem/FrodoKEM-976-AES/timing.jsonl) | lattice | pure_pq | ok | yes | 51 | — |
| [FrodoKEM-976-SHAKE](raw/kem/FrodoKEM-976-SHAKE/timing.jsonl) | lattice | pure_pq | ok | yes | 51 | — |
| [FrodoKEM-1344-AES](raw/kem/FrodoKEM-1344-AES/timing.jsonl) | lattice | pure_pq | ok | yes | 51 | — |
| [FrodoKEM-1344-SHAKE](raw/kem/FrodoKEM-1344-SHAKE/timing.jsonl) | lattice | pure_pq | ok | yes | 51 | — |


### 6.2 TLS group inventory

All 92 inventory/selected TLS groups are listed: 68 ok, 24 large_message, 0 failed, 0 skipped, 0 unsupported.

| Group | Algorithm | Family | Category | Classical component | Status | Scenarios | Failure / notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [x25519](raw/tls/rtt_0ms/x25519/timing.client.jsonl) | X25519 | classical | baseline | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [P-256](raw/tls/rtt_0ms/P-256/timing.client.jsonl) | P-256 | classical | baseline | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [bikel1](raw/tls/rtt_0ms/bikel1/timing.client.jsonl) | BIKE-L1 | code | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_bikel1](raw/tls/rtt_0ms/p256_bikel1/timing.client.jsonl) | BIKE-L1 | code | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_bikel1](raw/tls/rtt_0ms/x25519_bikel1/timing.client.jsonl) | BIKE-L1 | code | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [bikel3](raw/tls/rtt_0ms/bikel3/timing.client.jsonl) | BIKE-L3 | code | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_bikel3](raw/tls/rtt_0ms/p384_bikel3/timing.client.jsonl) | BIKE-L3 | code | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [hqc128](raw/tls/rtt_0ms/hqc128/timing.client.jsonl) | HQC-128 | code | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 104.467 ms / measured mean RTT 50.140 ms = 2.08 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p256_hqc128](raw/tls/rtt_0ms/p256_hqc128/timing.client.jsonl) | HQC-128 | code | hybrid | P-256 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 105.258 ms / measured mean RTT 50.140 ms = 2.10 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [x25519_hqc128](raw/tls/rtt_0ms/x25519_hqc128/timing.client.jsonl) | HQC-128 | code | hybrid | X25519 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 104.777 ms / measured mean RTT 50.140 ms = 2.09 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [hqc192](raw/tls/rtt_0ms/hqc192/timing.client.jsonl) | HQC-192 | code | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 104.746 ms / measured mean RTT 50.140 ms = 2.09 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p384_hqc192](raw/tls/rtt_0ms/p384_hqc192/timing.client.jsonl) | HQC-192 | code | hybrid | P-384 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 108.582 ms / measured mean RTT 50.140 ms = 2.17 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [x448_hqc192](raw/tls/rtt_0ms/x448_hqc192/timing.client.jsonl) | HQC-192 | code | hybrid | X448 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 106.435 ms / measured mean RTT 50.140 ms = 2.12 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [hqc256](raw/tls/rtt_0ms/hqc256/timing.client.jsonl) | HQC-256 | code | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 106.310 ms / measured mean RTT 50.140 ms = 2.12 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p521_hqc256](raw/tls/rtt_0ms/p521_hqc256/timing.client.jsonl) | HQC-256 | code | hybrid | P-521 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 113.145 ms / measured mean RTT 50.140 ms = 2.26 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [kyber512](raw/tls/rtt_0ms/kyber512/timing.client.jsonl) | Kyber512 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_kyber512](raw/tls/rtt_0ms/p256_kyber512/timing.client.jsonl) | Kyber512 | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_kyber512](raw/tls/rtt_0ms/x25519_kyber512/timing.client.jsonl) | Kyber512 | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [kyber768](raw/tls/rtt_0ms/kyber768/timing.client.jsonl) | Kyber768 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_kyber768](raw/tls/rtt_0ms/p384_kyber768/timing.client.jsonl) | Kyber768 | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_kyber768](raw/tls/rtt_0ms/x448_kyber768/timing.client.jsonl) | Kyber768 | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [kyber1024](raw/tls/rtt_0ms/kyber1024/timing.client.jsonl) | Kyber1024 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_kyber1024](raw/tls/rtt_0ms/p521_kyber1024/timing.client.jsonl) | Kyber1024 | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [kyber90s512](raw/tls/rtt_0ms/kyber90s512/timing.client.jsonl) | Kyber512-90s | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_kyber90s512](raw/tls/rtt_0ms/p256_kyber90s512/timing.client.jsonl) | Kyber512-90s | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_kyber90s512](raw/tls/rtt_0ms/x25519_kyber90s512/timing.client.jsonl) | Kyber512-90s | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [kyber90s768](raw/tls/rtt_0ms/kyber90s768/timing.client.jsonl) | Kyber768-90s | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_kyber90s768](raw/tls/rtt_0ms/p384_kyber90s768/timing.client.jsonl) | Kyber768-90s | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_kyber90s768](raw/tls/rtt_0ms/x448_kyber90s768/timing.client.jsonl) | Kyber768-90s | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [kyber90s1024](raw/tls/rtt_0ms/kyber90s1024/timing.client.jsonl) | Kyber1024-90s | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_kyber90s1024](raw/tls/rtt_0ms/p521_kyber90s1024/timing.client.jsonl) | Kyber1024-90s | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntru_hps2048509](raw/tls/rtt_0ms/ntru_hps2048509/timing.client.jsonl) | NTRU-HPS-2048-509 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_ntru_hps2048509](raw/tls/rtt_0ms/p256_ntru_hps2048509/timing.client.jsonl) | NTRU-HPS-2048-509 | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_ntru_hps2048509](raw/tls/rtt_0ms/x25519_ntru_hps2048509/timing.client.jsonl) | NTRU-HPS-2048-509 | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntru_hps2048677](raw/tls/rtt_0ms/ntru_hps2048677/timing.client.jsonl) | NTRU-HPS-2048-677 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_ntru_hps2048677](raw/tls/rtt_0ms/p384_ntru_hps2048677/timing.client.jsonl) | NTRU-HPS-2048-677 | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_ntru_hps2048677](raw/tls/rtt_0ms/x448_ntru_hps2048677/timing.client.jsonl) | NTRU-HPS-2048-677 | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntru_hps4096821](raw/tls/rtt_0ms/ntru_hps4096821/timing.client.jsonl) | NTRU-HPS-4096-821 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_ntru_hps4096821](raw/tls/rtt_0ms/p521_ntru_hps4096821/timing.client.jsonl) | NTRU-HPS-4096-821 | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntru_hps40961229](raw/tls/rtt_0ms/ntru_hps40961229/timing.client.jsonl) | NTRU-HPS-4096-1229 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_ntru_hps40961229](raw/tls/rtt_0ms/p521_ntru_hps40961229/timing.client.jsonl) | NTRU-HPS-4096-1229 | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntru_hrss701](raw/tls/rtt_0ms/ntru_hrss701/timing.client.jsonl) | NTRU-HRSS-701 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_ntru_hrss701](raw/tls/rtt_0ms/p384_ntru_hrss701/timing.client.jsonl) | NTRU-HRSS-701 | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_ntru_hrss701](raw/tls/rtt_0ms/x448_ntru_hrss701/timing.client.jsonl) | NTRU-HRSS-701 | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntru_hrss1373](raw/tls/rtt_0ms/ntru_hrss1373/timing.client.jsonl) | NTRU-HRSS-1373 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_ntru_hrss1373](raw/tls/rtt_0ms/p521_ntru_hrss1373/timing.client.jsonl) | NTRU-HRSS-1373 | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntrulpr653](raw/tls/rtt_0ms/ntrulpr653/timing.client.jsonl) | ntrulpr653 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_ntrulpr653](raw/tls/rtt_0ms/p256_ntrulpr653/timing.client.jsonl) | ntrulpr653 | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_ntrulpr653](raw/tls/rtt_0ms/x25519_ntrulpr653/timing.client.jsonl) | ntrulpr653 | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntrulpr761](raw/tls/rtt_0ms/ntrulpr761/timing.client.jsonl) | ntrulpr761 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_ntrulpr761](raw/tls/rtt_0ms/p256_ntrulpr761/timing.client.jsonl) | ntrulpr761 | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_ntrulpr761](raw/tls/rtt_0ms/x25519_ntrulpr761/timing.client.jsonl) | ntrulpr761 | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntrulpr857](raw/tls/rtt_0ms/ntrulpr857/timing.client.jsonl) | ntrulpr857 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_ntrulpr857](raw/tls/rtt_0ms/p384_ntrulpr857/timing.client.jsonl) | ntrulpr857 | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_ntrulpr857](raw/tls/rtt_0ms/x448_ntrulpr857/timing.client.jsonl) | ntrulpr857 | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [ntrulpr1277](raw/tls/rtt_0ms/ntrulpr1277/timing.client.jsonl) | ntrulpr1277 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_ntrulpr1277](raw/tls/rtt_0ms/p521_ntrulpr1277/timing.client.jsonl) | ntrulpr1277 | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [sntrup653](raw/tls/rtt_0ms/sntrup653/timing.client.jsonl) | sntrup653 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_sntrup653](raw/tls/rtt_0ms/p256_sntrup653/timing.client.jsonl) | sntrup653 | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_sntrup653](raw/tls/rtt_0ms/x25519_sntrup653/timing.client.jsonl) | sntrup653 | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [sntrup761](raw/tls/rtt_0ms/sntrup761/timing.client.jsonl) | sntrup761 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_sntrup761](raw/tls/rtt_0ms/p256_sntrup761/timing.client.jsonl) | sntrup761 | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_sntrup761](raw/tls/rtt_0ms/x25519_sntrup761/timing.client.jsonl) | sntrup761 | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [sntrup857](raw/tls/rtt_0ms/sntrup857/timing.client.jsonl) | sntrup857 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_sntrup857](raw/tls/rtt_0ms/p384_sntrup857/timing.client.jsonl) | sntrup857 | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_sntrup857](raw/tls/rtt_0ms/x448_sntrup857/timing.client.jsonl) | sntrup857 | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [sntrup1277](raw/tls/rtt_0ms/sntrup1277/timing.client.jsonl) | sntrup1277 | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_sntrup1277](raw/tls/rtt_0ms/p521_sntrup1277/timing.client.jsonl) | sntrup1277 | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [lightsaber](raw/tls/rtt_0ms/lightsaber/timing.client.jsonl) | LightSaber-KEM | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p256_lightsaber](raw/tls/rtt_0ms/p256_lightsaber/timing.client.jsonl) | LightSaber-KEM | lattice | hybrid | P-256 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x25519_lightsaber](raw/tls/rtt_0ms/x25519_lightsaber/timing.client.jsonl) | LightSaber-KEM | lattice | hybrid | X25519 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [saber](raw/tls/rtt_0ms/saber/timing.client.jsonl) | Saber-KEM | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p384_saber](raw/tls/rtt_0ms/p384_saber/timing.client.jsonl) | Saber-KEM | lattice | hybrid | P-384 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [x448_saber](raw/tls/rtt_0ms/x448_saber/timing.client.jsonl) | Saber-KEM | lattice | hybrid | X448 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [firesaber](raw/tls/rtt_0ms/firesaber/timing.client.jsonl) | FireSaber-KEM | lattice | pure_pq | — | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [p521_firesaber](raw/tls/rtt_0ms/p521_firesaber/timing.client.jsonl) | FireSaber-KEM | lattice | hybrid | P-521 | ok | rtt_0ms=ok, rtt_50ms=ok | — |
| [frodo640aes](raw/tls/rtt_0ms/frodo640aes/timing.client.jsonl) | FrodoKEM-640-AES | lattice | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 103.302 ms / measured mean RTT 50.140 ms = 2.06 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p256_frodo640aes](raw/tls/rtt_0ms/p256_frodo640aes/timing.client.jsonl) | FrodoKEM-640-AES | lattice | hybrid | P-256 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 103.919 ms / measured mean RTT 50.140 ms = 2.07 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [x25519_frodo640aes](raw/tls/rtt_0ms/x25519_frodo640aes/timing.client.jsonl) | FrodoKEM-640-AES | lattice | hybrid | X25519 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 105.565 ms / measured mean RTT 50.140 ms = 2.11 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [frodo640shake](raw/tls/rtt_0ms/frodo640shake/timing.client.jsonl) | FrodoKEM-640-SHAKE | lattice | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 106.651 ms / measured mean RTT 50.140 ms = 2.13 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p256_frodo640shake](raw/tls/rtt_0ms/p256_frodo640shake/timing.client.jsonl) | FrodoKEM-640-SHAKE | lattice | hybrid | P-256 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 111.455 ms / measured mean RTT 50.140 ms = 2.22 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [x25519_frodo640shake](raw/tls/rtt_0ms/x25519_frodo640shake/timing.client.jsonl) | FrodoKEM-640-SHAKE | lattice | hybrid | X25519 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 110.894 ms / measured mean RTT 50.140 ms = 2.21 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [frodo976aes](raw/tls/rtt_0ms/frodo976aes/timing.client.jsonl) | FrodoKEM-976-AES | lattice | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 158.531 ms / measured mean RTT 50.140 ms = 3.16 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p384_frodo976aes](raw/tls/rtt_0ms/p384_frodo976aes/timing.client.jsonl) | FrodoKEM-976-AES | lattice | hybrid | P-384 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 162.101 ms / measured mean RTT 50.140 ms = 3.23 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [x448_frodo976aes](raw/tls/rtt_0ms/x448_frodo976aes/timing.client.jsonl) | FrodoKEM-976-AES | lattice | hybrid | X448 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 158.867 ms / measured mean RTT 50.140 ms = 3.17 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [frodo976shake](raw/tls/rtt_0ms/frodo976shake/timing.client.jsonl) | FrodoKEM-976-SHAKE | lattice | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 162.225 ms / measured mean RTT 50.140 ms = 3.24 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p384_frodo976shake](raw/tls/rtt_0ms/p384_frodo976shake/timing.client.jsonl) | FrodoKEM-976-SHAKE | lattice | hybrid | P-384 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 165.709 ms / measured mean RTT 50.140 ms = 3.30 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [x448_frodo976shake](raw/tls/rtt_0ms/x448_frodo976shake/timing.client.jsonl) | FrodoKEM-976-SHAKE | lattice | hybrid | X448 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 163.381 ms / measured mean RTT 50.140 ms = 3.26 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [frodo1344aes](raw/tls/rtt_0ms/frodo1344aes/timing.client.jsonl) | FrodoKEM-1344-AES | lattice | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 160.025 ms / measured mean RTT 50.140 ms = 3.19 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p521_frodo1344aes](raw/tls/rtt_0ms/p521_frodo1344aes/timing.client.jsonl) | FrodoKEM-1344-AES | lattice | hybrid | P-521 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 167.821 ms / measured mean RTT 50.140 ms = 3.35 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [frodo1344shake](raw/tls/rtt_0ms/frodo1344shake/timing.client.jsonl) | FrodoKEM-1344-SHAKE | lattice | pure_pq | — | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 167.674 ms / measured mean RTT 50.140 ms = 3.34 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| [p521_frodo1344shake](raw/tls/rtt_0ms/p521_frodo1344shake/timing.client.jsonl) | FrodoKEM-1344-SHAKE | lattice | hybrid | P-521 | large_message | rtt_0ms=ok, rtt_50ms=large_message | extra RTT observed at rtt_50ms: median client handshake 174.882 ms / measured mean RTT 50.140 ms = 3.49 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |


### 6.3 Failures and skips

No TLS failures or skips were recorded.

Failed or skipped targets receive no finite slowdowns; every inventory/selected target remains visible in `summary.json`, `summary.csv`, `slowdowns.csv` and this report with an explicit status and reason.

## 7. KEM results

### 7.1 Timing per operation

Cells show **median / p95 / p99** in nanoseconds; `n` is the number of valid measured samples. Full `n`, median, p95, p99, min, max, mean and raw samples are in `summary.json` and `summary.csv` (raw samples in `raw/kem/<algorithm>/timing.jsonl`).

| Algorithm | Family | Status | Keygen n | Keygen median / p95 / p99 (ns) | Encaps n | Encaps median / p95 / p99 (ns) | Decaps n | Decaps median / p95 / p99 (ns) | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [BIKE-L1](raw/kem/BIKE-L1/timing.jsonl) | code | ok | 12 | 125,502.5 / 157,457.8 / 165,850.0 | 12 | 28,925.5 / 49,465.9 / 51,297.2 | 12 | 443,346.5 / 495,488.8 / 503,705.0 | — |
| [BIKE-L3](raw/kem/BIKE-L3/timing.jsonl) | code | ok | 12 | 347,864.5 / 384,737.0 / 392,582.6 | 12 | 67,445.5 / 86,268.2 / 89,100.0 | 12 | 1,322,407.5 / 1,381,534.4 / 1,386,511.7 | — |
| [Classic-McEliece-348864](raw/kem/Classic-McEliece-348864/timing.jsonl) | code | ok | 10 | 62,809,102 / 81,398,427.6 / 85,231,006.3 | 10 | 19,354 / 34,592.1 / 37,732.0 | 10 | 44,080 / 48,686.0 / 49,590.0 | — |
| [Classic-McEliece-348864f](raw/kem/Classic-McEliece-348864f/timing.jsonl) | code | ok | 10 | 52,085,176.5 / 53,915,959.6 / 54,543,667.1 | 10 | 26,776 / 42,337.9 / 44,710.0 | 10 | 43,443 / 60,608.2 / 61,571.2 | — |
| [Classic-McEliece-460896](raw/kem/Classic-McEliece-460896/timing.jsonl) | code | ok | 10 | 207,816,555.5 / 305,901,839.0 / 333,474,851 | 10 | 38,923 / 60,053.1 / 71,095.4 | 10 | 93,252 / 101,830.4 / 102,636.5 | — |
| [Classic-McEliece-460896f](raw/kem/Classic-McEliece-460896f/timing.jsonl) | code | ok | 10 | 168,651,172.5 / 175,798,799.2 / 176,807,499.0 | 10 | 26,350.5 / 40,987.0 / 44,864.6 | 10 | 85,486.5 / 100,803 / 103,085.4 | — |
| [Classic-McEliece-6688128](raw/kem/Classic-McEliece-6688128/timing.jsonl) | code | ok | 10 | 311,331,908.5 / 579,469,028.1 / 588,732,484.0 | 10 | 68,190.5 / 105,225.2 / 110,213.1 | 10 | 102,563.5 / 137,286.6 / 146,686.9 | — |
| [Classic-McEliece-6688128f](raw/kem/Classic-McEliece-6688128f/timing.jsonl) | code | ok | 10 | 207,930,043.5 / 219,221,904.1 / 219,588,028.0 | 10 | 63,685 / 102,486.7 / 113,558.1 | 10 | 107,406.5 / 163,615.8 / 186,280.0 | — |
| [Classic-McEliece-6960119](raw/kem/Classic-McEliece-6960119/timing.jsonl) | code | ok | 10 | 248,330,882 / 303,862,199.8 / 325,237,126.4 | 10 | 45,058.5 / 100,577.7 / 124,570.0 | 10 | 91,186 / 112,861.9 / 113,030.8 | — |
| [Classic-McEliece-6960119f](raw/kem/Classic-McEliece-6960119f/timing.jsonl) | code | ok | 10 | 210,990,840 / 214,452,851.1 / 214,462,132.6 | 10 | 64,694.5 / 85,993.3 / 86,585.9 | 10 | 100,509.5 / 141,586.6 / 152,542.1 | — |
| [Classic-McEliece-8192128](raw/kem/Classic-McEliece-8192128/timing.jsonl) | code | ok | 10 | 256,279,040.5 / 421,867,515.2 / 491,694,189.4 | 10 | 57,578.5 / 209,846.6 / 263,163.7 | 10 | 122,778.5 / 134,814.4 / 137,625.3 | — |
| [Classic-McEliece-8192128f](raw/kem/Classic-McEliece-8192128f/timing.jsonl) | code | ok | 10 | 233,849,382.5 / 243,833,057.4 / 244,439,991.5 | 10 | 97,373.5 / 153,002.9 / 161,754.2 | 10 | 114,906 / 134,997.6 / 135,426.7 | — |
| [HQC-128](raw/kem/HQC-128/timing.jsonl) | code | ok | 15 | 32,008 / 42,514.5 / 43,816.5 | 15 | 50,500 / 67,173.4 / 69,905.1 | 15 | 91,791 / 175,396.2 / 252,532.8 | — |
| [HQC-192](raw/kem/HQC-192/timing.jsonl) | code | ok | 15 | 62,887 / 94,815.5 / 106,236.7 | 15 | 117,958 / 144,503.4 / 150,875.1 | 15 | 203,852 / 262,340.1 / 264,012.8 | — |
| [HQC-256](raw/kem/HQC-256/timing.jsonl) | code | ok | 15 | 107,260 / 152,391.7 / 161,401.5 | 15 | 197,961 / 235,075.1 / 237,655.0 | 15 | 350,433 / 376,665 / 384,790.6 | — |
| [Kyber512](raw/kem/Kyber512/timing.jsonl) | lattice | ok | 20 | 15,639.5 / 34,618.3 / 35,291.7 | 20 | 16,018.5 / 23,324 / 25,011.2 | 20 | 14,531 / 25,513.6 / 31,525.9 | — |
| [Kyber768](raw/kem/Kyber768/timing.jsonl) | lattice | ok | 20 | 33,668 / 48,272.1 / 52,924.0 | 20 | 23,324 / 52,961.7 / 55,175.5 | 20 | 19,277 / 34,551.5 / 40,927.9 | — |
| [Kyber1024](raw/kem/Kyber1024/timing.jsonl) | lattice | ok | 20 | 27,648.5 / 39,238.7 / 41,087.7 | 20 | 34,602 / 86,430.6 / 364,462.1 | 20 | 23,067.5 / 35,754.1 / 40,209.2 | — |
| [Kyber512-90s](raw/kem/Kyber512-90s/timing.jsonl) | lattice | ok | 20 | 23,518 / 38,477.8 / 38,747.6 | 20 | 21,498.5 / 56,596.1 / 73,316.8 | 20 | 21,703.5 / 49,852.2 / 60,220.8 | — |
| [Kyber768-90s](raw/kem/Kyber768-90s/timing.jsonl) | lattice | ok | 20 | 14,477 / 34,566.4 / 42,399.7 | 20 | 20,330.5 / 42,185.6 / 48,183.5 | 20 | 16,914 / 34,556.3 / 39,090.5 | — |
| [Kyber1024-90s](raw/kem/Kyber1024-90s/timing.jsonl) | lattice | ok | 20 | 22,368 / 36,088.4 / 40,897.7 | 20 | 16,111.5 / 34,402.5 / 36,902.9 | 20 | 13,052.5 / 21,007.7 / 21,778.3 | — |
| [NTRU-HPS-2048-509](raw/kem/NTRU-HPS-2048-509/timing.jsonl) | lattice | ok | 20 | 35,634.5 / 61,769.6 / 138,903.5 | 20 | 11,842 / 19,613 / 22,774.6 | 20 | 11,041 / 19,722.8 / 84,699.8 | — |
| [NTRU-HPS-2048-677](raw/kem/NTRU-HPS-2048-677/timing.jsonl) | lattice | ok | 20 | 67,148 / 81,954 / 88,566 | 20 | 20,533 / 39,388.7 / 60,679.3 | 20 | 14,673.5 / 37,018.1 / 79,214.0 | — |
| [NTRU-HPS-4096-821](raw/kem/NTRU-HPS-4096-821/timing.jsonl) | lattice | ok | 20 | 88,041 / 115,960.6 / 134,056.9 | 20 | 20,128.5 / 42,194.7 / 43,101.3 | 20 | 22,168.5 / 44,305.7 / 57,996.3 | — |
| [NTRU-HPS-4096-1229](raw/kem/NTRU-HPS-4096-1229/timing.jsonl) | lattice | ok | 20 | 1,550,825 / 1,763,934.5 / 1,844,714.1 | 20 | 86,903.5 / 159,857.9 / 188,994.8 | 20 | 134,459 / 299,394.1 / 301,584.4 | — |
| [NTRU-HRSS-701](raw/kem/NTRU-HRSS-701/timing.jsonl) | lattice | ok | 20 | 72,456 / 149,316.3 / 159,808.9 | 20 | 15,326.5 / 36,296.1 / 38,349.6 | 20 | 21,241 / 55,215.1 / 70,750.2 | — |
| [NTRU-HRSS-1373](raw/kem/NTRU-HRSS-1373/timing.jsonl) | lattice | ok | 20 | 2,037,018 / 2,153,944.7 / 2,322,720.1 | 20 | 82,441.5 / 172,523.1 / 211,162.2 | 20 | 176,240 / 433,602.7 / 441,669.3 | — |
| [ntrulpr653](raw/kem/ntrulpr653/timing.jsonl) | lattice | ok | 20 | 30,598 / 58,315.5 / 85,013.5 | 20 | 26,562 / 61,346.3 / 79,894.0 | 20 | 30,338.5 / 52,519.6 / 55,476.7 | — |
| [ntrulpr761](raw/kem/ntrulpr761/timing.jsonl) | lattice | ok | 20 | 23,938.5 / 35,895.0 / 67,145.4 | 20 | 28,194.5 / 66,035.5 / 139,534.3 | 20 | 26,769.5 / 44,620.2 / 50,809.6 | — |
| [ntrulpr857](raw/kem/ntrulpr857/timing.jsonl) | lattice | ok | 20 | 26,240 / 42,213.9 / 48,626.8 | 20 | 30,623 / 55,073.3 / 95,767.4 | 20 | 27,051.5 / 41,834.9 / 49,007.8 | — |
| [ntrulpr1277](raw/kem/ntrulpr1277/timing.jsonl) | lattice | ok | 20 | 36,406 / 70,294.7 / 73,527.7 | 20 | 40,847.5 / 66,006.3 / 67,591.7 | 20 | 46,406 / 89,900.7 / 92,404.1 | — |
| [sntrup653](raw/kem/sntrup653/timing.jsonl) | lattice | ok | 20 | 131,988 / 186,292.7 / 187,458.5 | 20 | 20,929.5 / 49,248.7 / 51,538.5 | 20 | 17,669 / 37,589.5 / 58,892.3 | — |
| [sntrup761](raw/kem/sntrup761/timing.jsonl) | lattice | ok | 20 | 183,381 / 245,475.6 / 252,401.5 | 20 | 20,373 / 25,401.6 / 32,554.7 | 20 | 18,542.5 / 40,695.3 / 55,184.6 | — |
| [sntrup857](raw/kem/sntrup857/timing.jsonl) | lattice | ok | 20 | 240,623 / 340,192.4 / 649,883.3 | 20 | 30,410.5 / 43,179.6 / 60,485.5 | 20 | 29,112 / 49,529.9 / 50,364.4 | — |
| [sntrup1277](raw/kem/sntrup1277/timing.jsonl) | lattice | ok | 20 | 454,624.5 / 505,977 / 517,741.8 | 20 | 36,026 / 56,152.8 / 63,156.1 | 20 | 25,080.5 / 40,522.4 / 44,890.1 | — |
| [LightSaber-KEM](raw/kem/LightSaber-KEM/timing.jsonl) | lattice | ok | 20 | 20,057 / 54,261.1 / 64,081.8 | 20 | 21,083.5 / 43,534.4 / 43,859.7 | 20 | 13,891 / 20,917.5 / 21,045.9 | — |
| [Saber-KEM](raw/kem/Saber-KEM/timing.jsonl) | lattice | ok | 20 | 24,171.5 / 44,627.3 / 61,017.5 | 20 | 32,706 / 61,092.4 / 62,025.7 | 20 | 32,737 / 40,831.0 / 45,603.0 | — |
| [FireSaber-KEM](raw/kem/FireSaber-KEM/timing.jsonl) | lattice | ok | 20 | 42,235.5 / 65,316.0 / 91,459.2 | 20 | 36,455 / 60,062.7 / 60,194.9 | 20 | 31,589 / 42,292 / 49,040.8 | — |
| [FrodoKEM-640-AES](raw/kem/FrodoKEM-640-AES/timing.jsonl) | lattice | ok | 15 | 238,460 / 304,831.5 / 348,615.1 | 15 | 305,861 / 336,839.5 / 348,843.1 | 15 | 265,590 / 313,350.6 / 318,878.9 | — |
| [FrodoKEM-640-SHAKE](raw/kem/FrodoKEM-640-SHAKE/timing.jsonl) | lattice | ok | 15 | 629,168 / 699,357.8 / 743,500.4 | 15 | 698,364 / 757,106.6 / 766,398.1 | 15 | 686,451 / 741,823.1 / 742,224.6 | — |
| [FrodoKEM-976-AES](raw/kem/FrodoKEM-976-AES/timing.jsonl) | lattice | ok | 15 | 394,097 / 498,417.9 / 563,430.0 | 15 | 536,726 / 858,615.4 / 1,187,575.1 | 15 | 492,301 / 537,726.7 / 546,120.5 | — |
| [FrodoKEM-976-SHAKE](raw/kem/FrodoKEM-976-SHAKE/timing.jsonl) | lattice | ok | 15 | 1,377,717 / 1,542,277.6 / 1,646,248.3 | 15 | 1,465,484 / 1,636,967.6 / 1,669,107.1 | 15 | 1,428,541 / 1,501,414.7 / 1,581,600.5 | — |
| [FrodoKEM-1344-AES](raw/kem/FrodoKEM-1344-AES/timing.jsonl) | lattice | ok | 15 | 711,558 / 878,039.5 / 938,225.5 | 15 | 905,124 / 968,558.4 / 981,146.1 | 15 | 863,128 / 1,068,322.4 / 1,313,696.5 | — |
| [FrodoKEM-1344-SHAKE](raw/kem/FrodoKEM-1344-SHAKE/timing.jsonl) | lattice | ok | 15 | 2,458,198 / 2,574,200.2 / 2,592,738.4 | 15 | 2,571,774 / 2,779,414.6 / 2,800,348.5 | 15 | 2,519,426 / 2,695,869.5 / 2,785,024.3 | — |


Warmup samples and validation self-test records are excluded. Memory-probe records (`timing_instrumented=true`) are excluded from timing stats. Timings are single-operation call times from `CLOCK_MONOTONIC_RAW`; KEM correctness is verified outside the timed region.

### 7.2 Static algorithm sizes

These are **algorithm constants** in bytes (keys, ciphertext, shared secret) from validation/process/inventory metadata — not runtime memory usage. Missing values are shown as `—`.

| Algorithm | Public key (B) | Secret key (B) | Ciphertext (B) | Shared secret (B) | Status |
| --- | --- | --- | --- | --- | --- |
| BIKE-L1 | 1,541 | 5,223 | 1,573 | 32 | ok |
| BIKE-L3 | 3,083 | 10,105 | 3,115 | 32 | ok |
| Classic-McEliece-348864 | 261,120 | 6,452 | 128 | 32 | ok |
| Classic-McEliece-348864f | 261,120 | 6,452 | 128 | 32 | ok |
| Classic-McEliece-460896 | 524,160 | 13,568 | 188 | 32 | ok |
| Classic-McEliece-460896f | 524,160 | 13,568 | 188 | 32 | ok |
| Classic-McEliece-6688128 | 1,044,992 | 13,892 | 240 | 32 | ok |
| Classic-McEliece-6688128f | 1,044,992 | 13,892 | 240 | 32 | ok |
| Classic-McEliece-6960119 | 1,047,319 | 13,908 | 226 | 32 | ok |
| Classic-McEliece-6960119f | 1,047,319 | 13,908 | 226 | 32 | ok |
| Classic-McEliece-8192128 | 1,357,824 | 14,080 | 240 | 32 | ok |
| Classic-McEliece-8192128f | 1,357,824 | 14,080 | 240 | 32 | ok |
| HQC-128 | 2,249 | 2,289 | 4,481 | 64 | ok |
| HQC-192 | 4,522 | 4,562 | 9,026 | 64 | ok |
| HQC-256 | 7,245 | 7,285 | 14,469 | 64 | ok |
| Kyber512 | 800 | 1,632 | 768 | 32 | ok |
| Kyber768 | 1,184 | 2,400 | 1,088 | 32 | ok |
| Kyber1024 | 1,568 | 3,168 | 1,568 | 32 | ok |
| Kyber512-90s | 800 | 1,632 | 768 | 32 | ok |
| Kyber768-90s | 1,184 | 2,400 | 1,088 | 32 | ok |
| Kyber1024-90s | 1,568 | 3,168 | 1,568 | 32 | ok |
| NTRU-HPS-2048-509 | 699 | 935 | 699 | 32 | ok |
| NTRU-HPS-2048-677 | 930 | 1,234 | 930 | 32 | ok |
| NTRU-HPS-4096-821 | 1,230 | 1,590 | 1,230 | 32 | ok |
| NTRU-HPS-4096-1229 | 1,842 | 2,366 | 1,842 | 32 | ok |
| NTRU-HRSS-701 | 1,138 | 1,450 | 1,138 | 32 | ok |
| NTRU-HRSS-1373 | 2,401 | 2,983 | 2,401 | 32 | ok |
| ntrulpr653 | 897 | 1,125 | 1,025 | 32 | ok |
| ntrulpr761 | 1,039 | 1,294 | 1,167 | 32 | ok |
| ntrulpr857 | 1,184 | 1,463 | 1,312 | 32 | ok |
| ntrulpr1277 | 1,847 | 2,231 | 1,975 | 32 | ok |
| sntrup653 | 994 | 1,518 | 897 | 32 | ok |
| sntrup761 | 1,158 | 1,763 | 1,039 | 32 | ok |
| sntrup857 | 1,322 | 1,999 | 1,184 | 32 | ok |
| sntrup1277 | 2,067 | 3,059 | 1,847 | 32 | ok |
| LightSaber-KEM | 672 | 1,568 | 736 | 32 | ok |
| Saber-KEM | 992 | 2,304 | 1,088 | 32 | ok |
| FireSaber-KEM | 1,312 | 3,040 | 1,472 | 32 | ok |
| FrodoKEM-640-AES | 9,616 | 19,888 | 9,720 | 16 | ok |
| FrodoKEM-640-SHAKE | 9,616 | 19,888 | 9,720 | 16 | ok |
| FrodoKEM-976-AES | 15,632 | 31,296 | 15,744 | 24 | ok |
| FrodoKEM-976-SHAKE | 15,632 | 31,296 | 15,744 | 24 | ok |
| FrodoKEM-1344-AES | 21,520 | 43,088 | 21,632 | 32 | ok |
| FrodoKEM-1344-SHAKE | 21,520 | 43,088 | 21,632 | 32 | ok |


### 7.3 Heap probe per operation (LD_PRELOAD, memory probe)

Heap-only allocation accounting around the KEM call via `libmemcount` (`malloc` family, single-threaded). Probe records are marked `timing_instrumented=true` and are **excluded** from timing statistics. Values are medians across valid measured probe samples (default 1 sample per operation); allocation scope is the KEM call plus its internal allocations, not process RSS or static key sizes.

| Algorithm | Operation | n | Heap baseline (B) | Heap peak (B) | Heap peak delta (B) | Alloc total (B) | Alloc count | Live after (B) | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BIKE-L1 | keygen | 1 | 623,520 | 623,784 | 264 | 264 | 1 | 623,520 | [raw/kem/BIKE-L1/memory.jsonl](raw/kem/BIKE-L1/memory.jsonl) |
| BIKE-L1 | encaps | 1 | 623,520 | 623,808 | 288 | 840 | 5 | 623,520 | [raw/kem/BIKE-L1/memory.jsonl](raw/kem/BIKE-L1/memory.jsonl) |
| BIKE-L1 | decaps | 1 | 626,752 | 627,040 | 288 | 1,104 | 6 | 626,752 | [raw/kem/BIKE-L1/memory.jsonl](raw/kem/BIKE-L1/memory.jsonl) |
| BIKE-L3 | keygen | 1 | 631,520 | 631,784 | 264 | 264 | 1 | 631,520 | [raw/kem/BIKE-L3/memory.jsonl](raw/kem/BIKE-L3/memory.jsonl) |
| BIKE-L3 | encaps | 1 | 631,520 | 631,808 | 288 | 840 | 5 | 631,520 | [raw/kem/BIKE-L3/memory.jsonl](raw/kem/BIKE-L3/memory.jsonl) |
| BIKE-L3 | decaps | 1 | 637,824 | 638,112 | 288 | 1,104 | 6 | 637,824 | [raw/kem/BIKE-L3/memory.jsonl](raw/kem/BIKE-L3/memory.jsonl) |
| Classic-McEliece-348864 | keygen | 1 | 856,816 | 857,080 | 264 | 264 | 1 | 856,816 | [raw/kem/Classic-McEliece-348864/memory.jsonl](raw/kem/Classic-McEliece-348864/memory.jsonl) |
| Classic-McEliece-348864 | encaps | 1 | 856,816 | 857,048 | 232 | 464 | 2 | 856,816 | [raw/kem/Classic-McEliece-348864/memory.jsonl](raw/kem/Classic-McEliece-348864/memory.jsonl) |
| Classic-McEliece-348864 | decaps | 1 | 857,152 | 857,384 | 232 | 464 | 2 | 857,152 | [raw/kem/Classic-McEliece-348864/memory.jsonl](raw/kem/Classic-McEliece-348864/memory.jsonl) |
| Classic-McEliece-348864f | keygen | 1 | 856,832 | 857,096 | 264 | 264 | 1 | 856,832 | [raw/kem/Classic-McEliece-348864f/memory.jsonl](raw/kem/Classic-McEliece-348864f/memory.jsonl) |
| Classic-McEliece-348864f | encaps | 1 | 856,832 | 857,064 | 232 | 464 | 2 | 856,832 | [raw/kem/Classic-McEliece-348864f/memory.jsonl](raw/kem/Classic-McEliece-348864f/memory.jsonl) |
| Classic-McEliece-348864f | decaps | 1 | 857,168 | 857,400 | 232 | 464 | 2 | 857,168 | [raw/kem/Classic-McEliece-348864f/memory.jsonl](raw/kem/Classic-McEliece-348864f/memory.jsonl) |
| Classic-McEliece-460896 | keygen | 1 | 1,127,056 | 1,127,320 | 264 | 528 | 2 | 1,127,056 | [raw/kem/Classic-McEliece-460896/memory.jsonl](raw/kem/Classic-McEliece-460896/memory.jsonl) |
| Classic-McEliece-460896 | encaps | 1 | 1,127,056 | 1,127,288 | 232 | 464 | 2 | 1,127,056 | [raw/kem/Classic-McEliece-460896/memory.jsonl](raw/kem/Classic-McEliece-460896/memory.jsonl) |
| Classic-McEliece-460896 | decaps | 1 | 1,127,504 | 1,127,736 | 232 | 464 | 2 | 1,127,504 | [raw/kem/Classic-McEliece-460896/memory.jsonl](raw/kem/Classic-McEliece-460896/memory.jsonl) |
| Classic-McEliece-460896f | keygen | 1 | 1,127,072 | 1,127,336 | 264 | 264 | 1 | 1,127,072 | [raw/kem/Classic-McEliece-460896f/memory.jsonl](raw/kem/Classic-McEliece-460896f/memory.jsonl) |
| Classic-McEliece-460896f | encaps | 1 | 1,127,072 | 1,127,304 | 232 | 464 | 2 | 1,127,072 | [raw/kem/Classic-McEliece-460896f/memory.jsonl](raw/kem/Classic-McEliece-460896f/memory.jsonl) |
| Classic-McEliece-460896f | decaps | 1 | 1,127,520 | 1,127,752 | 232 | 464 | 2 | 1,127,520 | [raw/kem/Classic-McEliece-460896f/memory.jsonl](raw/kem/Classic-McEliece-460896f/memory.jsonl) |
| Classic-McEliece-6688128 | keygen | 1 | 1,648,256 | 1,648,520 | 264 | 1,320 | 5 | 1,648,256 | [raw/kem/Classic-McEliece-6688128/memory.jsonl](raw/kem/Classic-McEliece-6688128/memory.jsonl) |
| Classic-McEliece-6688128 | encaps | 1 | 1,648,256 | 1,648,488 | 232 | 464 | 2 | 1,648,256 | [raw/kem/Classic-McEliece-6688128/memory.jsonl](raw/kem/Classic-McEliece-6688128/memory.jsonl) |
| Classic-McEliece-6688128 | decaps | 1 | 1,648,816 | 1,649,048 | 232 | 464 | 2 | 1,648,816 | [raw/kem/Classic-McEliece-6688128/memory.jsonl](raw/kem/Classic-McEliece-6688128/memory.jsonl) |
| Classic-McEliece-6688128f | keygen | 1 | 1,648,256 | 1,648,520 | 264 | 264 | 1 | 1,648,256 | [raw/kem/Classic-McEliece-6688128f/memory.jsonl](raw/kem/Classic-McEliece-6688128f/memory.jsonl) |
| Classic-McEliece-6688128f | encaps | 1 | 1,648,256 | 1,648,488 | 232 | 464 | 2 | 1,648,256 | [raw/kem/Classic-McEliece-6688128f/memory.jsonl](raw/kem/Classic-McEliece-6688128f/memory.jsonl) |
| Classic-McEliece-6688128f | decaps | 1 | 1,648,816 | 1,649,048 | 232 | 464 | 2 | 1,648,816 | [raw/kem/Classic-McEliece-6688128f/memory.jsonl](raw/kem/Classic-McEliece-6688128f/memory.jsonl) |
| Classic-McEliece-6960119 | keygen | 1 | 1,650,576 | 1,650,840 | 264 | 264 | 1 | 1,650,576 | [raw/kem/Classic-McEliece-6960119/memory.jsonl](raw/kem/Classic-McEliece-6960119/memory.jsonl) |
| Classic-McEliece-6960119 | encaps | 1 | 1,650,576 | 1,650,808 | 232 | 464 | 2 | 1,650,576 | [raw/kem/Classic-McEliece-6960119/memory.jsonl](raw/kem/Classic-McEliece-6960119/memory.jsonl) |
| Classic-McEliece-6960119 | decaps | 1 | 1,651,104 | 1,651,336 | 232 | 464 | 2 | 1,651,104 | [raw/kem/Classic-McEliece-6960119/memory.jsonl](raw/kem/Classic-McEliece-6960119/memory.jsonl) |
| Classic-McEliece-6960119f | keygen | 1 | 1,650,576 | 1,650,840 | 264 | 264 | 1 | 1,650,576 | [raw/kem/Classic-McEliece-6960119f/memory.jsonl](raw/kem/Classic-McEliece-6960119f/memory.jsonl) |
| Classic-McEliece-6960119f | encaps | 1 | 1,650,576 | 1,650,808 | 232 | 464 | 2 | 1,650,576 | [raw/kem/Classic-McEliece-6960119f/memory.jsonl](raw/kem/Classic-McEliece-6960119f/memory.jsonl) |
| Classic-McEliece-6960119f | decaps | 1 | 1,651,104 | 1,651,336 | 232 | 464 | 2 | 1,651,104 | [raw/kem/Classic-McEliece-6960119f/memory.jsonl](raw/kem/Classic-McEliece-6960119f/memory.jsonl) |
| Classic-McEliece-8192128 | keygen | 1 | 1,961,280 | 1,961,544 | 264 | 1,584 | 6 | 1,961,280 | [raw/kem/Classic-McEliece-8192128/memory.jsonl](raw/kem/Classic-McEliece-8192128/memory.jsonl) |
| Classic-McEliece-8192128 | encaps | 1 | 1,961,280 | 1,961,512 | 232 | 464 | 2 | 1,961,280 | [raw/kem/Classic-McEliece-8192128/memory.jsonl](raw/kem/Classic-McEliece-8192128/memory.jsonl) |
| Classic-McEliece-8192128 | decaps | 1 | 1,961,840 | 1,962,072 | 232 | 464 | 2 | 1,961,840 | [raw/kem/Classic-McEliece-8192128/memory.jsonl](raw/kem/Classic-McEliece-8192128/memory.jsonl) |
| Classic-McEliece-8192128f | keygen | 1 | 1,961,280 | 1,961,544 | 264 | 264 | 1 | 1,961,280 | [raw/kem/Classic-McEliece-8192128f/memory.jsonl](raw/kem/Classic-McEliece-8192128f/memory.jsonl) |
| Classic-McEliece-8192128f | encaps | 1 | 1,961,280 | 1,961,512 | 232 | 464 | 2 | 1,961,280 | [raw/kem/Classic-McEliece-8192128f/memory.jsonl](raw/kem/Classic-McEliece-8192128f/memory.jsonl) |
| Classic-McEliece-8192128f | decaps | 1 | 1,961,840 | 1,962,072 | 232 | 464 | 2 | 1,961,840 | [raw/kem/Classic-McEliece-8192128f/memory.jsonl](raw/kem/Classic-McEliece-8192128f/memory.jsonl) |
| HQC-128 | keygen | 1 | 624,288 | 624,552 | 264 | 46,728 | 177 | 624,288 | [raw/kem/HQC-128/memory.jsonl](raw/kem/HQC-128/memory.jsonl) |
| HQC-128 | encaps | 1 | 624,288 | 624,576 | 288 | 52,552 | 201 | 624,288 | [raw/kem/HQC-128/memory.jsonl](raw/kem/HQC-128/memory.jsonl) |
| HQC-128 | decaps | 1 | 633,392 | 633,680 | 288 | 55,456 | 212 | 633,392 | [raw/kem/HQC-128/memory.jsonl](raw/kem/HQC-128/memory.jsonl) |
| HQC-192 | keygen | 1 | 633,376 | 633,640 | 264 | 84,216 | 319 | 633,376 | [raw/kem/HQC-192/memory.jsonl](raw/kem/HQC-192/memory.jsonl) |
| HQC-192 | encaps | 1 | 633,376 | 633,664 | 288 | 92,152 | 351 | 633,376 | [raw/kem/HQC-192/memory.jsonl](raw/kem/HQC-192/memory.jsonl) |
| HQC-192 | decaps | 1 | 651,568 | 651,856 | 288 | 107,728 | 410 | 651,568 | [raw/kem/HQC-192/memory.jsonl](raw/kem/HQC-192/memory.jsonl) |
| HQC-256 | keygen | 1 | 644,256 | 644,520 | 264 | 138,600 | 525 | 644,256 | [raw/kem/HQC-256/memory.jsonl](raw/kem/HQC-256/memory.jsonl) |
| HQC-256 | encaps | 1 | 644,256 | 644,544 | 288 | 149,440 | 568 | 644,256 | [raw/kem/HQC-256/memory.jsonl](raw/kem/HQC-256/memory.jsonl) |
| HQC-256 | decaps | 1 | 673,344 | 673,632 | 288 | 155,248 | 590 | 673,344 | [raw/kem/HQC-256/memory.jsonl](raw/kem/HQC-256/memory.jsonl) |
| Kyber512 | keygen | 1 | 592,320 | 593,160 | 840 | 2,144 | 4 | 592,320 | [raw/kem/Kyber512/memory.jsonl](raw/kem/Kyber512/memory.jsonl) |
| Kyber512 | encaps | 1 | 592,320 | 593,160 | 840 | 3,072 | 8 | 592,320 | [raw/kem/Kyber512/memory.jsonl](raw/kem/Kyber512/memory.jsonl) |
| Kyber512 | decaps | 1 | 593,936 | 594,776 | 840 | 2,608 | 6 | 593,936 | [raw/kem/Kyber512/memory.jsonl](raw/kem/Kyber512/memory.jsonl) |
| Kyber768 | keygen | 1 | 593,808 | 594,648 | 840 | 3,216 | 6 | 593,808 | [raw/kem/Kyber768/memory.jsonl](raw/kem/Kyber768/memory.jsonl) |
| Kyber768 | encaps | 1 | 593,808 | 594,648 | 840 | 3,912 | 9 | 593,808 | [raw/kem/Kyber768/memory.jsonl](raw/kem/Kyber768/memory.jsonl) |
| Kyber768 | decaps | 1 | 596,064 | 596,904 | 840 | 3,448 | 7 | 596,064 | [raw/kem/Kyber768/memory.jsonl](raw/kem/Kyber768/memory.jsonl) |
| Kyber1024 | keygen | 1 | 595,440 | 596,280 | 840 | 2,984 | 5 | 595,440 | [raw/kem/Kyber1024/memory.jsonl](raw/kem/Kyber1024/memory.jsonl) |
| Kyber1024 | encaps | 1 | 595,440 | 596,280 | 840 | 3,912 | 9 | 595,440 | [raw/kem/Kyber1024/memory.jsonl](raw/kem/Kyber1024/memory.jsonl) |
| Kyber1024 | decaps | 1 | 598,656 | 599,496 | 840 | 3,448 | 7 | 598,656 | [raw/kem/Kyber1024/memory.jsonl](raw/kem/Kyber1024/memory.jsonl) |
| Kyber512-90s | keygen | 1 | 618,480 | 618,768 | 288 | 1,008 | 6 | 618,480 | [raw/kem/Kyber512-90s/memory.jsonl](raw/kem/Kyber512-90s/memory.jsonl) |
| Kyber512-90s | encaps | 1 | 618,480 | 618,768 | 288 | 1,584 | 12 | 618,480 | [raw/kem/Kyber512-90s/memory.jsonl](raw/kem/Kyber512-90s/memory.jsonl) |
| Kyber512-90s | decaps | 1 | 620,096 | 620,384 | 288 | 1,200 | 8 | 620,096 | [raw/kem/Kyber512-90s/memory.jsonl](raw/kem/Kyber512-90s/memory.jsonl) |
| Kyber768-90s | keygen | 1 | 619,968 | 620,256 | 288 | 1,008 | 6 | 619,968 | [raw/kem/Kyber768-90s/memory.jsonl](raw/kem/Kyber768-90s/memory.jsonl) |
| Kyber768-90s | encaps | 1 | 619,968 | 620,256 | 288 | 1,584 | 12 | 619,968 | [raw/kem/Kyber768-90s/memory.jsonl](raw/kem/Kyber768-90s/memory.jsonl) |
| Kyber768-90s | decaps | 1 | 622,224 | 622,512 | 288 | 1,200 | 8 | 622,224 | [raw/kem/Kyber768-90s/memory.jsonl](raw/kem/Kyber768-90s/memory.jsonl) |
| Kyber1024-90s | keygen | 1 | 621,600 | 621,888 | 288 | 1,008 | 6 | 621,600 | [raw/kem/Kyber1024-90s/memory.jsonl](raw/kem/Kyber1024-90s/memory.jsonl) |
| Kyber1024-90s | encaps | 1 | 621,600 | 621,888 | 288 | 1,584 | 12 | 621,600 | [raw/kem/Kyber1024-90s/memory.jsonl](raw/kem/Kyber1024-90s/memory.jsonl) |
| Kyber1024-90s | decaps | 1 | 624,816 | 625,104 | 288 | 1,200 | 8 | 624,816 | [raw/kem/Kyber1024-90s/memory.jsonl](raw/kem/Kyber1024-90s/memory.jsonl) |
| NTRU-HPS-2048-509 | keygen | 1 | 591,456 | 591,456 | 0 | 0 | 0 | 591,456 | [raw/kem/NTRU-HPS-2048-509/memory.jsonl](raw/kem/NTRU-HPS-2048-509/memory.jsonl) |
| NTRU-HPS-2048-509 | encaps | 1 | 591,456 | 591,688 | 232 | 232 | 1 | 591,456 | [raw/kem/NTRU-HPS-2048-509/memory.jsonl](raw/kem/NTRU-HPS-2048-509/memory.jsonl) |
| NTRU-HPS-2048-509 | decaps | 1 | 592,928 | 593,160 | 232 | 464 | 2 | 592,928 | [raw/kem/NTRU-HPS-2048-509/memory.jsonl](raw/kem/NTRU-HPS-2048-509/memory.jsonl) |
| NTRU-HPS-2048-677 | keygen | 1 | 592,208 | 592,208 | 0 | 0 | 0 | 592,208 | [raw/kem/NTRU-HPS-2048-677/memory.jsonl](raw/kem/NTRU-HPS-2048-677/memory.jsonl) |
| NTRU-HPS-2048-677 | encaps | 1 | 592,208 | 592,440 | 232 | 232 | 1 | 592,208 | [raw/kem/NTRU-HPS-2048-677/memory.jsonl](raw/kem/NTRU-HPS-2048-677/memory.jsonl) |
| NTRU-HPS-2048-677 | decaps | 1 | 594,144 | 594,376 | 232 | 464 | 2 | 594,144 | [raw/kem/NTRU-HPS-2048-677/memory.jsonl](raw/kem/NTRU-HPS-2048-677/memory.jsonl) |
| NTRU-HPS-4096-821 | keygen | 1 | 593,168 | 593,168 | 0 | 0 | 0 | 593,168 | [raw/kem/NTRU-HPS-4096-821/memory.jsonl](raw/kem/NTRU-HPS-4096-821/memory.jsonl) |
| NTRU-HPS-4096-821 | encaps | 1 | 593,168 | 593,400 | 232 | 232 | 1 | 593,168 | [raw/kem/NTRU-HPS-4096-821/memory.jsonl](raw/kem/NTRU-HPS-4096-821/memory.jsonl) |
| NTRU-HPS-4096-821 | decaps | 1 | 595,712 | 595,944 | 232 | 464 | 2 | 595,712 | [raw/kem/NTRU-HPS-4096-821/memory.jsonl](raw/kem/NTRU-HPS-4096-821/memory.jsonl) |
| NTRU-HPS-4096-1229 | keygen | 1 | 595,184 | 595,184 | 0 | 0 | 0 | 595,184 | [raw/kem/NTRU-HPS-4096-1229/memory.jsonl](raw/kem/NTRU-HPS-4096-1229/memory.jsonl) |
| NTRU-HPS-4096-1229 | encaps | 1 | 595,184 | 595,416 | 232 | 232 | 1 | 595,184 | [raw/kem/NTRU-HPS-4096-1229/memory.jsonl](raw/kem/NTRU-HPS-4096-1229/memory.jsonl) |
| NTRU-HPS-4096-1229 | decaps | 1 | 598,944 | 599,176 | 232 | 464 | 2 | 598,944 | [raw/kem/NTRU-HPS-4096-1229/memory.jsonl](raw/kem/NTRU-HPS-4096-1229/memory.jsonl) |
| NTRU-HRSS-701 | keygen | 1 | 592,848 | 592,848 | 0 | 0 | 0 | 592,848 | [raw/kem/NTRU-HRSS-701/memory.jsonl](raw/kem/NTRU-HRSS-701/memory.jsonl) |
| NTRU-HRSS-701 | encaps | 1 | 592,848 | 593,080 | 232 | 232 | 1 | 592,848 | [raw/kem/NTRU-HRSS-701/memory.jsonl](raw/kem/NTRU-HRSS-701/memory.jsonl) |
| NTRU-HRSS-701 | decaps | 1 | 595,200 | 595,432 | 232 | 464 | 2 | 595,200 | [raw/kem/NTRU-HRSS-701/memory.jsonl](raw/kem/NTRU-HRSS-701/memory.jsonl) |
| NTRU-HRSS-1373 | keygen | 1 | 596,912 | 596,912 | 0 | 0 | 0 | 596,912 | [raw/kem/NTRU-HRSS-1373/memory.jsonl](raw/kem/NTRU-HRSS-1373/memory.jsonl) |
| NTRU-HRSS-1373 | encaps | 1 | 596,912 | 597,144 | 232 | 232 | 1 | 596,912 | [raw/kem/NTRU-HRSS-1373/memory.jsonl](raw/kem/NTRU-HRSS-1373/memory.jsonl) |
| NTRU-HRSS-1373 | decaps | 1 | 601,792 | 602,024 | 232 | 464 | 2 | 601,792 | [raw/kem/NTRU-HRSS-1373/memory.jsonl](raw/kem/NTRU-HRSS-1373/memory.jsonl) |
| ntrulpr653 | keygen | 1 | 618,240 | 618,528 | 288 | 552 | 3 | 618,240 | [raw/kem/ntrulpr653/memory.jsonl](raw/kem/ntrulpr653/memory.jsonl) |
| ntrulpr653 | encaps | 1 | 618,240 | 618,528 | 288 | 1,680 | 10 | 618,240 | [raw/kem/ntrulpr653/memory.jsonl](raw/kem/ntrulpr653/memory.jsonl) |
| ntrulpr653 | decaps | 1 | 620,368 | 620,656 | 288 | 1,392 | 8 | 620,368 | [raw/kem/ntrulpr653/memory.jsonl](raw/kem/ntrulpr653/memory.jsonl) |
| ntrulpr761 | keygen | 1 | 618,704 | 618,992 | 288 | 552 | 3 | 618,704 | [raw/kem/ntrulpr761/memory.jsonl](raw/kem/ntrulpr761/memory.jsonl) |
| ntrulpr761 | encaps | 1 | 618,704 | 618,992 | 288 | 1,680 | 10 | 618,704 | [raw/kem/ntrulpr761/memory.jsonl](raw/kem/ntrulpr761/memory.jsonl) |
| ntrulpr761 | decaps | 1 | 621,120 | 621,408 | 288 | 1,392 | 8 | 621,120 | [raw/kem/ntrulpr761/memory.jsonl](raw/kem/ntrulpr761/memory.jsonl) |
| ntrulpr857 | keygen | 1 | 619,168 | 619,456 | 288 | 552 | 3 | 619,168 | [raw/kem/ntrulpr857/memory.jsonl](raw/kem/ntrulpr857/memory.jsonl) |
| ntrulpr857 | encaps | 1 | 619,168 | 619,456 | 288 | 1,680 | 10 | 619,168 | [raw/kem/ntrulpr857/memory.jsonl](raw/kem/ntrulpr857/memory.jsonl) |
| ntrulpr857 | decaps | 1 | 621,872 | 622,160 | 288 | 1,392 | 8 | 621,872 | [raw/kem/ntrulpr857/memory.jsonl](raw/kem/ntrulpr857/memory.jsonl) |
| ntrulpr1277 | keygen | 1 | 621,248 | 621,536 | 288 | 552 | 3 | 621,248 | [raw/kem/ntrulpr1277/memory.jsonl](raw/kem/ntrulpr1277/memory.jsonl) |
| ntrulpr1277 | encaps | 1 | 621,248 | 621,536 | 288 | 1,680 | 10 | 621,248 | [raw/kem/ntrulpr1277/memory.jsonl](raw/kem/ntrulpr1277/memory.jsonl) |
| ntrulpr1277 | decaps | 1 | 625,280 | 625,568 | 288 | 1,392 | 8 | 625,280 | [raw/kem/ntrulpr1277/memory.jsonl](raw/kem/ntrulpr1277/memory.jsonl) |
| sntrup653 | keygen | 1 | 618,624 | 618,912 | 288 | 288 | 2 | 618,624 | [raw/kem/sntrup653/memory.jsonl](raw/kem/sntrup653/memory.jsonl) |
| sntrup653 | encaps | 1 | 618,624 | 618,912 | 288 | 1,152 | 8 | 618,624 | [raw/kem/sntrup653/memory.jsonl](raw/kem/sntrup653/memory.jsonl) |
| sntrup653 | decaps | 1 | 620,496 | 620,784 | 288 | 1,152 | 8 | 620,496 | [raw/kem/sntrup653/memory.jsonl](raw/kem/sntrup653/memory.jsonl) |
| sntrup761 | keygen | 1 | 619,152 | 619,440 | 288 | 288 | 2 | 619,152 | [raw/kem/sntrup761/memory.jsonl](raw/kem/sntrup761/memory.jsonl) |
| sntrup761 | encaps | 1 | 619,152 | 619,440 | 288 | 1,152 | 8 | 619,152 | [raw/kem/sntrup761/memory.jsonl](raw/kem/sntrup761/memory.jsonl) |
| sntrup761 | decaps | 1 | 621,312 | 621,600 | 288 | 1,152 | 8 | 621,312 | [raw/kem/sntrup761/memory.jsonl](raw/kem/sntrup761/memory.jsonl) |
| sntrup857 | keygen | 1 | 619,728 | 620,016 | 288 | 288 | 2 | 619,728 | [raw/kem/sntrup857/memory.jsonl](raw/kem/sntrup857/memory.jsonl) |
| sntrup857 | encaps | 1 | 619,728 | 620,016 | 288 | 1,152 | 8 | 619,728 | [raw/kem/sntrup857/memory.jsonl](raw/kem/sntrup857/memory.jsonl) |
| sntrup857 | decaps | 1 | 622,176 | 622,464 | 288 | 1,152 | 8 | 622,176 | [raw/kem/sntrup857/memory.jsonl](raw/kem/sntrup857/memory.jsonl) |
| sntrup1277 | keygen | 1 | 622,176 | 622,464 | 288 | 288 | 2 | 622,176 | [raw/kem/sntrup1277/memory.jsonl](raw/kem/sntrup1277/memory.jsonl) |
| sntrup1277 | encaps | 1 | 622,176 | 622,464 | 288 | 1,152 | 8 | 622,176 | [raw/kem/sntrup1277/memory.jsonl](raw/kem/sntrup1277/memory.jsonl) |
| sntrup1277 | decaps | 1 | 625,952 | 626,240 | 288 | 1,152 | 8 | 625,952 | [raw/kem/sntrup1277/memory.jsonl](raw/kem/sntrup1277/memory.jsonl) |
| LightSaber-KEM | keygen | 1 | 592,112 | 592,344 | 232 | 928 | 4 | 592,112 | [raw/kem/LightSaber-KEM/memory.jsonl](raw/kem/LightSaber-KEM/memory.jsonl) |
| LightSaber-KEM | encaps | 1 | 592,112 | 592,344 | 232 | 1,624 | 7 | 592,112 | [raw/kem/LightSaber-KEM/memory.jsonl](raw/kem/LightSaber-KEM/memory.jsonl) |
| LightSaber-KEM | decaps | 1 | 593,664 | 593,896 | 232 | 1,160 | 5 | 593,664 | [raw/kem/LightSaber-KEM/memory.jsonl](raw/kem/LightSaber-KEM/memory.jsonl) |
| Saber-KEM | keygen | 1 | 593,504 | 593,736 | 232 | 928 | 4 | 593,504 | [raw/kem/Saber-KEM/memory.jsonl](raw/kem/Saber-KEM/memory.jsonl) |
| Saber-KEM | encaps | 1 | 593,504 | 593,736 | 232 | 1,624 | 7 | 593,504 | [raw/kem/Saber-KEM/memory.jsonl](raw/kem/Saber-KEM/memory.jsonl) |
| Saber-KEM | decaps | 1 | 595,760 | 595,992 | 232 | 1,160 | 5 | 595,760 | [raw/kem/Saber-KEM/memory.jsonl](raw/kem/Saber-KEM/memory.jsonl) |
| FireSaber-KEM | keygen | 1 | 594,944 | 595,176 | 232 | 928 | 4 | 594,944 | [raw/kem/FireSaber-KEM/memory.jsonl](raw/kem/FireSaber-KEM/memory.jsonl) |
| FireSaber-KEM | encaps | 1 | 594,944 | 595,176 | 232 | 1,624 | 7 | 594,944 | [raw/kem/FireSaber-KEM/memory.jsonl](raw/kem/FireSaber-KEM/memory.jsonl) |
| FireSaber-KEM | decaps | 1 | 597,968 | 598,200 | 232 | 1,160 | 5 | 597,968 | [raw/kem/FireSaber-KEM/memory.jsonl](raw/kem/FireSaber-KEM/memory.jsonl) |
| FrodoKEM-640-AES | keygen | 1 | 628,304 | 628,536 | 232 | 880 | 4 | 628,304 | [raw/kem/FrodoKEM-640-AES/memory.jsonl](raw/kem/FrodoKEM-640-AES/memory.jsonl) |
| FrodoKEM-640-AES | encaps | 1 | 628,304 | 628,536 | 232 | 1,112 | 5 | 628,304 | [raw/kem/FrodoKEM-640-AES/memory.jsonl](raw/kem/FrodoKEM-640-AES/memory.jsonl) |
| FrodoKEM-640-AES | decaps | 1 | 647,792 | 648,024 | 232 | 880 | 4 | 647,792 | [raw/kem/FrodoKEM-640-AES/memory.jsonl](raw/kem/FrodoKEM-640-AES/memory.jsonl) |
| FrodoKEM-640-SHAKE | keygen | 1 | 628,304 | 629,144 | 840 | 135,096 | 163 | 628,304 | [raw/kem/FrodoKEM-640-SHAKE/memory.jsonl](raw/kem/FrodoKEM-640-SHAKE/memory.jsonl) |
| FrodoKEM-640-SHAKE | encaps | 1 | 628,304 | 629,144 | 840 | 135,328 | 164 | 628,304 | [raw/kem/FrodoKEM-640-SHAKE/memory.jsonl](raw/kem/FrodoKEM-640-SHAKE/memory.jsonl) |
| FrodoKEM-640-SHAKE | decaps | 1 | 647,792 | 648,632 | 840 | 135,096 | 163 | 647,792 | [raw/kem/FrodoKEM-640-SHAKE/memory.jsonl](raw/kem/FrodoKEM-640-SHAKE/memory.jsonl) |
| FrodoKEM-976-AES | keygen | 1 | 651,760 | 651,992 | 232 | 880 | 4 | 651,760 | [raw/kem/FrodoKEM-976-AES/memory.jsonl](raw/kem/FrodoKEM-976-AES/memory.jsonl) |
| FrodoKEM-976-AES | encaps | 1 | 651,760 | 651,992 | 232 | 1,112 | 5 | 651,760 | [raw/kem/FrodoKEM-976-AES/memory.jsonl](raw/kem/FrodoKEM-976-AES/memory.jsonl) |
| FrodoKEM-976-AES | decaps | 1 | 683,312 | 683,544 | 232 | 880 | 4 | 683,312 | [raw/kem/FrodoKEM-976-AES/memory.jsonl](raw/kem/FrodoKEM-976-AES/memory.jsonl) |
| FrodoKEM-976-SHAKE | keygen | 1 | 651,760 | 652,600 | 840 | 205,656 | 247 | 651,760 | [raw/kem/FrodoKEM-976-SHAKE/memory.jsonl](raw/kem/FrodoKEM-976-SHAKE/memory.jsonl) |
| FrodoKEM-976-SHAKE | encaps | 1 | 651,760 | 652,600 | 840 | 205,888 | 248 | 651,760 | [raw/kem/FrodoKEM-976-SHAKE/memory.jsonl](raw/kem/FrodoKEM-976-SHAKE/memory.jsonl) |
| FrodoKEM-976-SHAKE | decaps | 1 | 683,312 | 684,152 | 840 | 205,656 | 247 | 683,312 | [raw/kem/FrodoKEM-976-SHAKE/memory.jsonl](raw/kem/FrodoKEM-976-SHAKE/memory.jsonl) |
| FrodoKEM-1344-AES | keygen | 1 | 675,360 | 675,592 | 232 | 880 | 4 | 675,360 | [raw/kem/FrodoKEM-1344-AES/memory.jsonl](raw/kem/FrodoKEM-1344-AES/memory.jsonl) |
| FrodoKEM-1344-AES | encaps | 1 | 675,360 | 675,592 | 232 | 1,112 | 5 | 675,360 | [raw/kem/FrodoKEM-1344-AES/memory.jsonl](raw/kem/FrodoKEM-1344-AES/memory.jsonl) |
| FrodoKEM-1344-AES | decaps | 1 | 718,704 | 718,936 | 232 | 880 | 4 | 718,704 | [raw/kem/FrodoKEM-1344-AES/memory.jsonl](raw/kem/FrodoKEM-1344-AES/memory.jsonl) |
| FrodoKEM-1344-SHAKE | keygen | 1 | 675,360 | 676,200 | 840 | 282,936 | 339 | 675,360 | [raw/kem/FrodoKEM-1344-SHAKE/memory.jsonl](raw/kem/FrodoKEM-1344-SHAKE/memory.jsonl) |
| FrodoKEM-1344-SHAKE | encaps | 1 | 675,360 | 676,200 | 840 | 283,168 | 340 | 675,360 | [raw/kem/FrodoKEM-1344-SHAKE/memory.jsonl](raw/kem/FrodoKEM-1344-SHAKE/memory.jsonl) |
| FrodoKEM-1344-SHAKE | decaps | 1 | 718,704 | 719,544 | 840 | 282,936 | 339 | 718,704 | [raw/kem/FrodoKEM-1344-SHAKE/memory.jsonl](raw/kem/FrodoKEM-1344-SHAKE/memory.jsonl) |


`heap_peak_delta_bytes` is the per-operation increase from the probe baseline to the peak live heap; `heap_alloc_bytes_total` / `heap_alloc_count` are cumulative allocations in the window. `heap_free_bytes_total` and raw probe samples are retained in `summary.json`.

### 7.4 Process RSS (one single-algorithm process per KEM)

Whole-process resident memory in KiB (`VmRSS` baseline before operations, `VmHWM` peak with `ru_maxrss` fallback, `VmRSS` end), measured in one single-algorithm process per KEM so that RSS is attributable. RSS includes shared libraries, runtime and allocator overhead and is **not** comparable to static sizes or heap-probe deltas. `rss.valid` is true only for single-algorithm processes.

| Algorithm | RSS valid | Baseline (KiB) | Peak (KiB) | End (KiB) | Delta peak (KiB) | Delta end (KiB) | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BIKE-L1 | true | 3,600 | 6,644 | 6,644 | 3,044 | 3,044 | [raw/kem/BIKE-L1/timing.process.json](raw/kem/BIKE-L1/timing.process.json) |
| BIKE-L3 | true | 3,600 | 6,756 | 6,756 | 3,156 | 3,156 | [raw/kem/BIKE-L3/timing.process.json](raw/kem/BIKE-L3/timing.process.json) |
| Classic-McEliece-348864 | true | 3,664 | 9,156 | 9,156 | 5,492 | 5,492 | [raw/kem/Classic-McEliece-348864/timing.process.json](raw/kem/Classic-McEliece-348864/timing.process.json) |
| Classic-McEliece-348864f | true | 3,656 | 9,168 | 9,168 | 5,512 | 5,512 | [raw/kem/Classic-McEliece-348864f/timing.process.json](raw/kem/Classic-McEliece-348864f/timing.process.json) |
| Classic-McEliece-460896 | true | 3,664 | 11,940 | 11,940 | 8,276 | 8,276 | [raw/kem/Classic-McEliece-460896/timing.process.json](raw/kem/Classic-McEliece-460896/timing.process.json) |
| Classic-McEliece-460896f | true | 3,664 | 11,876 | 11,876 | 8,212 | 8,212 | [raw/kem/Classic-McEliece-460896f/timing.process.json](raw/kem/Classic-McEliece-460896f/timing.process.json) |
| Classic-McEliece-6688128 | true | 3,664 | 12,456 | 12,456 | 8,792 | 8,792 | [raw/kem/Classic-McEliece-6688128/timing.process.json](raw/kem/Classic-McEliece-6688128/timing.process.json) |
| Classic-McEliece-6688128f | true | 3,660 | 12,452 | 12,452 | 8,792 | 8,792 | [raw/kem/Classic-McEliece-6688128f/timing.process.json](raw/kem/Classic-McEliece-6688128f/timing.process.json) |
| Classic-McEliece-6960119 | true | 3,664 | 12,452 | 12,452 | 8,788 | 8,788 | [raw/kem/Classic-McEliece-6960119/timing.process.json](raw/kem/Classic-McEliece-6960119/timing.process.json) |
| Classic-McEliece-6960119f | true | 3,664 | 12,452 | 12,452 | 8,788 | 8,788 | [raw/kem/Classic-McEliece-6960119f/timing.process.json](raw/kem/Classic-McEliece-6960119f/timing.process.json) |
| Classic-McEliece-8192128 | true | 3,664 | 12,756 | 12,756 | 9,092 | 9,092 | [raw/kem/Classic-McEliece-8192128/timing.process.json](raw/kem/Classic-McEliece-8192128/timing.process.json) |
| Classic-McEliece-8192128f | true | 3,660 | 12,752 | 12,752 | 9,092 | 9,092 | [raw/kem/Classic-McEliece-8192128f/timing.process.json](raw/kem/Classic-McEliece-8192128f/timing.process.json) |
| HQC-128 | true | 3,664 | 6,936 | 6,936 | 3,272 | 3,272 | [raw/kem/HQC-128/timing.process.json](raw/kem/HQC-128/timing.process.json) |
| HQC-192 | true | 3,664 | 7,036 | 6,932 | 3,372 | 3,268 | [raw/kem/HQC-192/timing.process.json](raw/kem/HQC-192/timing.process.json) |
| HQC-256 | true | 3,664 | 7,040 | 7,040 | 3,376 | 3,376 | [raw/kem/HQC-256/timing.process.json](raw/kem/HQC-256/timing.process.json) |
| Kyber512 | true | 3,664 | 6,728 | 6,728 | 3,064 | 3,064 | [raw/kem/Kyber512/timing.process.json](raw/kem/Kyber512/timing.process.json) |
| Kyber768 | true | 3,664 | 6,676 | 6,676 | 3,012 | 3,012 | [raw/kem/Kyber768/timing.process.json](raw/kem/Kyber768/timing.process.json) |
| Kyber1024 | true | 3,664 | 6,760 | 6,760 | 3,096 | 3,096 | [raw/kem/Kyber1024/timing.process.json](raw/kem/Kyber1024/timing.process.json) |
| Kyber512-90s | true | 3,660 | 6,748 | 6,748 | 3,088 | 3,088 | [raw/kem/Kyber512-90s/timing.process.json](raw/kem/Kyber512-90s/timing.process.json) |
| Kyber768-90s | true | 3,660 | 6,696 | 6,696 | 3,036 | 3,036 | [raw/kem/Kyber768-90s/timing.process.json](raw/kem/Kyber768-90s/timing.process.json) |
| Kyber1024-90s | true | 3,664 | 6,780 | 6,780 | 3,116 | 3,116 | [raw/kem/Kyber1024-90s/timing.process.json](raw/kem/Kyber1024-90s/timing.process.json) |
| NTRU-HPS-2048-509 | true | 3,664 | 6,684 | 6,684 | 3,020 | 3,020 | [raw/kem/NTRU-HPS-2048-509/timing.process.json](raw/kem/NTRU-HPS-2048-509/timing.process.json) |
| NTRU-HPS-2048-677 | true | 3,664 | 6,804 | 6,804 | 3,140 | 3,140 | [raw/kem/NTRU-HPS-2048-677/timing.process.json](raw/kem/NTRU-HPS-2048-677/timing.process.json) |
| NTRU-HPS-4096-821 | true | 3,664 | 7,012 | 7,012 | 3,348 | 3,348 | [raw/kem/NTRU-HPS-4096-821/timing.process.json](raw/kem/NTRU-HPS-4096-821/timing.process.json) |
| NTRU-HPS-4096-1229 | true | 3,664 | 6,672 | 6,672 | 3,008 | 3,008 | [raw/kem/NTRU-HPS-4096-1229/timing.process.json](raw/kem/NTRU-HPS-4096-1229/timing.process.json) |
| NTRU-HRSS-701 | true | 3,664 | 6,844 | 6,844 | 3,180 | 3,180 | [raw/kem/NTRU-HRSS-701/timing.process.json](raw/kem/NTRU-HRSS-701/timing.process.json) |
| NTRU-HRSS-1373 | true | 3,664 | 6,696 | 6,696 | 3,032 | 3,032 | [raw/kem/NTRU-HRSS-1373/timing.process.json](raw/kem/NTRU-HRSS-1373/timing.process.json) |
| ntrulpr653 | true | 3,664 | 6,836 | 6,836 | 3,172 | 3,172 | [raw/kem/ntrulpr653/timing.process.json](raw/kem/ntrulpr653/timing.process.json) |
| ntrulpr761 | true | 3,664 | 6,776 | 6,776 | 3,112 | 3,112 | [raw/kem/ntrulpr761/timing.process.json](raw/kem/ntrulpr761/timing.process.json) |
| ntrulpr857 | true | 3,664 | 6,788 | 6,788 | 3,124 | 3,124 | [raw/kem/ntrulpr857/timing.process.json](raw/kem/ntrulpr857/timing.process.json) |
| ntrulpr1277 | true | 3,664 | 6,812 | 6,812 | 3,148 | 3,148 | [raw/kem/ntrulpr1277/timing.process.json](raw/kem/ntrulpr1277/timing.process.json) |
| sntrup653 | true | 3,664 | 6,892 | 6,892 | 3,228 | 3,228 | [raw/kem/sntrup653/timing.process.json](raw/kem/sntrup653/timing.process.json) |
| sntrup761 | true | 3,664 | 6,836 | 6,836 | 3,172 | 3,172 | [raw/kem/sntrup761/timing.process.json](raw/kem/sntrup761/timing.process.json) |
| sntrup857 | true | 3,664 | 6,848 | 6,848 | 3,184 | 3,184 | [raw/kem/sntrup857/timing.process.json](raw/kem/sntrup857/timing.process.json) |
| sntrup1277 | true | 3,664 | 6,932 | 6,932 | 3,268 | 3,268 | [raw/kem/sntrup1277/timing.process.json](raw/kem/sntrup1277/timing.process.json) |
| LightSaber-KEM | true | 3,664 | 6,600 | 6,600 | 2,936 | 2,936 | [raw/kem/LightSaber-KEM/timing.process.json](raw/kem/LightSaber-KEM/timing.process.json) |
| Saber-KEM | true | 3,664 | 6,616 | 6,616 | 2,952 | 2,952 | [raw/kem/Saber-KEM/timing.process.json](raw/kem/Saber-KEM/timing.process.json) |
| FireSaber-KEM | true | 3,664 | 6,632 | 6,632 | 2,968 | 2,968 | [raw/kem/FireSaber-KEM/timing.process.json](raw/kem/FireSaber-KEM/timing.process.json) |
| FrodoKEM-640-AES | true | 3,600 | 6,652 | 6,640 | 3,052 | 3,040 | [raw/kem/FrodoKEM-640-AES/timing.process.json](raw/kem/FrodoKEM-640-AES/timing.process.json) |
| FrodoKEM-640-SHAKE | true | 3,600 | 6,828 | 6,732 | 3,228 | 3,132 | [raw/kem/FrodoKEM-640-SHAKE/timing.process.json](raw/kem/FrodoKEM-640-SHAKE/timing.process.json) |
| FrodoKEM-976-AES | true | 3,648 | 6,988 | 6,764 | 3,340 | 3,116 | [raw/kem/FrodoKEM-976-AES/timing.process.json](raw/kem/FrodoKEM-976-AES/timing.process.json) |
| FrodoKEM-976-SHAKE | true | 3,644 | 6,892 | 6,856 | 3,248 | 3,212 | [raw/kem/FrodoKEM-976-SHAKE/timing.process.json](raw/kem/FrodoKEM-976-SHAKE/timing.process.json) |
| FrodoKEM-1344-AES | true | 3,664 | 6,972 | 6,800 | 3,308 | 3,136 | [raw/kem/FrodoKEM-1344-AES/timing.process.json](raw/kem/FrodoKEM-1344-AES/timing.process.json) |
| FrodoKEM-1344-SHAKE | true | 3,660 | 7,164 | 6,876 | 3,504 | 3,216 | [raw/kem/FrodoKEM-1344-SHAKE/timing.process.json](raw/kem/FrodoKEM-1344-SHAKE/timing.process.json) |


## 8. TLS results

Client and server records are joined on `connection_index`; only valid measured pairs enter statistics. `n` is the number of valid measured handshakes. Slowdowns are ratios against baseline group `x25519` measured in the same run/profile/scenario; `S_bytes` is scope-aware; `S_mem_peak_rss` is the server-side RSS peak ratio (client ratio retained in `summary.json`); `S_mem_heap` compares server-side per-handshake heap peak deltas from the 0 ms heap probe. Row status: `ok` when the five core ratios (`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) are computed; `not_computed` when a core ratio is missing/invalid; `failed` for failed groups/invalid baselines; `large_message` when the handshake needed extra RTT(s) at this scenario (all `S_*` null, measured timings still shown). `S_mem_peak_rss` / `S_mem_heap` are optional memory extras and may be null with a note without forcing `not_computed`.

### 8.1 Scenario `rtt_0ms`

RTT: mode `loopback`; configured RTT 0.000 ms; measured RTT mean 0.027 ms (min 0.023, max 0.034, n=10); RTT status `ok`.

Baseline `x25519`: **ok**, 30 valid measured handshake(s), client median 693,995 ns.

#### Handshake timing

| Group | Status | Valid n | Client median (ns) | Client p95 (ns) | Client p99 (ns) | Server median (ns) | Server p95 (ns) | Server p99 (ns) | Client CPU median (ns) | Server CPU median (ns) | TCP connect median (ns) | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [x25519](raw/tls/rtt_0ms/x25519/timing.client.jsonl) | ok | 30 | 693,995 | 1,055,573.2 | 1,105,959.9 | 751,158 | 1,126,679.1 | 1,186,632.2 | 440,259.5 | 340,620.5 | 66,069.5 | — |
| [P-256](raw/tls/rtt_0ms/P-256/timing.client.jsonl) | ok | 30 | 851,715.5 | 1,016,129.9 | 1,104,767.9 | 901,212.5 | 1,100,261.8 | 1,159,545.9 | 530,362 | 379,163.5 | 58,915.5 | — |
| [bikel1](raw/tls/rtt_0ms/bikel1/timing.client.jsonl) | ok | 15 | 1,331,752 | 1,892,458.8 | 2,530,005.4 | 1,379,784 | 1,544,249.9 | 1,615,685.2 | 970,607 | 422,484 | 59,671 | — |
| [p256_bikel1](raw/tls/rtt_0ms/p256_bikel1/timing.client.jsonl) | ok | 15 | 2,314,213 | 4,677,494.5 | 7,014,970.9 | 2,229,054 | 2,632,973.1 | 2,856,450.6 | 1,525,238 | 808,855 | 54,786 | — |
| [x25519_bikel1](raw/tls/rtt_0ms/x25519_bikel1/timing.client.jsonl) | ok | 15 | 1,695,754 | 1,833,828.9 | 1,920,893.8 | 1,773,287 | 1,918,573.8 | 2,031,702.8 | 1,174,447 | 554,387 | 66,305 | — |
| [bikel3](raw/tls/rtt_0ms/bikel3/timing.client.jsonl) | ok | 15 | 2,814,214 | 2,891,729.1 | 2,892,063.4 | 2,856,207 | 2,967,857.8 | 3,010,001.2 | 2,092,974 | 707,411 | 60,687 | — |
| [p384_bikel3](raw/tls/rtt_0ms/p384_bikel3/timing.client.jsonl) | ok | 15 | 6,257,907 | 6,659,885.2 | 6,673,562.6 | 6,363,844 | 6,749,609.7 | 6,755,847.5 | 3,720,402 | 2,615,930 | 43,829 | — |
| [hqc128](raw/tls/rtt_0ms/hqc128/timing.client.jsonl) | ok | 15 | 717,876 | 866,373.9 | 868,638.0 | 748,347 | 897,401.9 | 914,954.0 | 509,915 | 362,856 | 61,273 | — |
| [p256_hqc128](raw/tls/rtt_0ms/p256_hqc128/timing.client.jsonl) | ok | 15 | 1,755,688 | 4,016,975.9 | 5,837,481.6 | 1,776,814 | 2,021,255.8 | 2,180,680.0 | 1,081,179 | 796,350 | 60,094 | — |
| [x25519_hqc128](raw/tls/rtt_0ms/x25519_hqc128/timing.client.jsonl) | ok | 15 | 941,779 | 1,295,917.6 | 1,301,709.1 | 1,002,291 | 1,205,424.4 | 1,329,855.3 | 630,684 | 461,848 | 64,734 | — |
| [hqc192](raw/tls/rtt_0ms/hqc192/timing.client.jsonl) | ok | 15 | 899,274 | 1,270,521 | 1,298,476.2 | 952,979 | 1,383,161.8 | 1,440,498.0 | 620,936 | 425,800 | 59,722 | — |
| [p384_hqc192](raw/tls/rtt_0ms/p384_hqc192/timing.client.jsonl) | ok | 15 | 4,526,083 | 5,024,687.5 | 5,623,117.5 | 4,556,502 | 4,748,248 | 4,770,922.4 | 2,248,262 | 2,442,356 | 51,177 | — |
| [x448_hqc192](raw/tls/rtt_0ms/x448_hqc192/timing.client.jsonl) | ok | 15 | 1,678,180 | 1,990,293.1 | 2,297,126.6 | 1,736,861 | 1,862,394.5 | 1,913,575.7 | 1,007,408 | 810,071 | 65,056 | — |
| [hqc256](raw/tls/rtt_0ms/hqc256/timing.client.jsonl) | ok | 15 | 1,453,894 | 1,837,706.6 | 1,843,834.1 | 1,509,185 | 1,902,540.8 | 1,904,605.0 | 940,877 | 667,863 | 68,301 | — |
| [p521_hqc256](raw/tls/rtt_0ms/p521_hqc256/timing.client.jsonl) | ok | 15 | 8,676,899 | 9,085,561.6 | 9,134,461.9 | 8,616,713 | 9,198,859.9 | 9,209,109.6 | 4,069,668 | 4,720,476 | 60,999 | — |
| [kyber512](raw/tls/rtt_0ms/kyber512/timing.client.jsonl) | ok | 15 | 629,249 | 995,204.6 | 1,345,804.9 | 683,973 | 1,059,806.9 | 1,386,736.6 | 408,790 | 297,184 | 52,661 | — |
| [p256_kyber512](raw/tls/rtt_0ms/p256_kyber512/timing.client.jsonl) | ok | 15 | 1,587,970 | 1,803,384.8 | 1,842,325.0 | 1,666,583 | 1,896,848.7 | 1,962,513.7 | 934,361 | 706,569 | 58,018 | — |
| [x25519_kyber512](raw/tls/rtt_0ms/x25519_kyber512/timing.client.jsonl) | ok | 15 | 947,268 | 1,387,328.9 | 1,785,496.2 | 863,683 | 1,080,084 | 1,096,464 | 555,070 | 397,140 | 58,237 | — |
| [kyber768](raw/tls/rtt_0ms/kyber768/timing.client.jsonl) | ok | 15 | 634,040 | 923,563.1 | 944,880.6 | 671,064 | 967,310.2 | 1,016,066.0 | 396,600 | 296,507 | 53,452 | — |
| [p384_kyber768](raw/tls/rtt_0ms/p384_kyber768/timing.client.jsonl) | ok | 15 | 4,324,131 | 5,085,564 | 5,099,911.2 | 4,418,880 | 5,166,641.2 | 5,194,335.4 | 2,042,080 | 2,341,163 | 65,858 | — |
| [x448_kyber768](raw/tls/rtt_0ms/x448_kyber768/timing.client.jsonl) | ok | 15 | 1,373,324 | 2,074,686.7 | 2,599,243.7 | 1,367,264 | 1,587,777.4 | 1,610,741.9 | 778,718 | 654,439 | 52,897 | — |
| [kyber1024](raw/tls/rtt_0ms/kyber1024/timing.client.jsonl) | ok | 15 | 672,435 | 950,297 | 1,021,512.2 | 675,100 | 984,351.6 | 1,066,711.9 | 411,252 | 311,453 | 46,133 | — |
| [p521_kyber1024](raw/tls/rtt_0ms/p521_kyber1024/timing.client.jsonl) | ok | 15 | 8,120,441 | 8,926,426.9 | 9,081,011.0 | 8,066,174 | 8,638,289.3 | 8,872,291.5 | 3,647,602 | 4,521,443 | 54,095 | — |
| [kyber90s512](raw/tls/rtt_0ms/kyber90s512/timing.client.jsonl) | ok | 15 | 655,907 | 799,604.8 | 843,282.6 | 730,877 | 897,735.8 | 955,788.8 | 416,636 | 307,847 | 69,756 | — |
| [p256_kyber90s512](raw/tls/rtt_0ms/p256_kyber90s512/timing.client.jsonl) | ok | 15 | 1,489,467 | 1,730,501.1 | 1,759,339.4 | 1,552,215 | 1,821,728.2 | 1,830,572.8 | 880,689 | 673,675 | 62,617 | — |
| [x25519_kyber90s512](raw/tls/rtt_0ms/x25519_kyber90s512/timing.client.jsonl) | ok | 15 | 856,939 | 3,405,328.4 | 3,953,791.3 | 829,831 | 969,012.3 | 1,006,280.9 | 489,744 | 384,856 | 42,363 | — |
| [kyber90s768](raw/tls/rtt_0ms/kyber90s768/timing.client.jsonl) | ok | 15 | 656,712 | 1,322,424.6 | 1,325,388.1 | 697,909 | 906,785 | 914,031.4 | 403,160 | 294,003 | 63,114 | — |
| [p384_kyber90s768](raw/tls/rtt_0ms/p384_kyber90s768/timing.client.jsonl) | ok | 15 | 4,264,258 | 4,870,464.5 | 4,875,305.7 | 4,212,226 | 4,623,646.8 | 4,719,746.2 | 2,036,876 | 2,227,508 | 59,374 | — |
| [x448_kyber90s768](raw/tls/rtt_0ms/x448_kyber90s768/timing.client.jsonl) | ok | 15 | 1,365,763 | 3,962,691.7 | 5,310,364.7 | 1,384,644 | 1,658,223.6 | 1,694,473.5 | 761,233 | 653,381 | 44,676 | — |
| [kyber90s1024](raw/tls/rtt_0ms/kyber90s1024/timing.client.jsonl) | ok | 15 | 675,261 | 1,001,889.2 | 1,046,545.8 | 703,614 | 1,028,962.3 | 1,127,746.9 | 420,310 | 305,500 | 60,387 | — |
| [p521_kyber90s1024](raw/tls/rtt_0ms/p521_kyber90s1024/timing.client.jsonl) | ok | 15 | 8,074,317 | 8,594,630.6 | 8,657,514.1 | 7,948,289 | 8,673,349.2 | 8,755,257.0 | 3,644,114 | 4,478,559 | 59,186 | — |
| [ntru_hps2048509](raw/tls/rtt_0ms/ntru_hps2048509/timing.client.jsonl) | ok | 15 | 866,715 | 3,002,744.3 | 4,020,998.5 | 730,508 | 993,903.2 | 999,511.0 | 455,380 | 324,670 | 52,142 | — |
| [p256_ntru_hps2048509](raw/tls/rtt_0ms/p256_ntru_hps2048509/timing.client.jsonl) | ok | 15 | 1,724,721 | 4,957,227.1 | 10,216,583.0 | 1,497,869 | 1,942,626.2 | 2,084,594.0 | 981,799 | 713,560 | 45,880 | — |
| [x25519_ntru_hps2048509](raw/tls/rtt_0ms/x25519_ntru_hps2048509/timing.client.jsonl) | ok | 15 | 946,820 | 1,916,735.5 | 2,116,843.1 | 934,944 | 1,039,177.9 | 1,060,084.4 | 544,603 | 413,836 | 52,626 | — |
| [ntru_hps2048677](raw/tls/rtt_0ms/ntru_hps2048677/timing.client.jsonl) | ok | 15 | 844,618 | 1,526,255.1 | 2,136,127.0 | 819,762 | 1,024,054.8 | 1,207,547.8 | 516,386 | 379,826 | 54,501 | — |
| [p384_ntru_hps2048677](raw/tls/rtt_0ms/p384_ntru_hps2048677/timing.client.jsonl) | ok | 15 | 4,636,003 | 5,127,160.1 | 5,160,388.8 | 4,541,446 | 5,206,885 | 5,230,825 | 2,193,926 | 2,358,353 | 67,171 | — |
| [x448_ntru_hps2048677](raw/tls/rtt_0ms/x448_ntru_hps2048677/timing.client.jsonl) | ok | 15 | 1,505,821 | 1,801,868.6 | 1,954,497.7 | 1,522,725 | 1,811,792.9 | 2,042,206.6 | 812,544 | 687,183 | 57,461 | — |
| [ntru_hps4096821](raw/tls/rtt_0ms/ntru_hps4096821/timing.client.jsonl) | ok | 15 | 842,811 | 1,912,401.8 | 3,557,237.2 | 834,673 | 1,049,664.2 | 1,064,019.2 | 499,409 | 364,575 | 41,961 | — |
| [p521_ntru_hps4096821](raw/tls/rtt_0ms/p521_ntru_hps4096821/timing.client.jsonl) | ok | 15 | 8,677,810 | 9,010,804.8 | 9,126,067.4 | 8,773,633 | 9,095,021.3 | 9,168,661.9 | 3,930,341 | 4,807,877 | 61,644 | — |
| [ntru_hps40961229](raw/tls/rtt_0ms/ntru_hps40961229/timing.client.jsonl) | ok | 15 | 4,048,790 | 4,441,639.9 | 4,452,253.6 | 4,100,912 | 4,332,147.5 | 4,448,703.1 | 2,159,019 | 1,940,974 | 62,171 | — |
| [p521_ntru_hps40961229](raw/tls/rtt_0ms/p521_ntru_hps40961229/timing.client.jsonl) | ok | 15 | 11,552,828 | 12,275,390.2 | 12,397,366.0 | 11,517,888 | 12,293,800 | 12,442,883.2 | 5,350,708 | 6,318,113 | 41,727 | — |
| [ntru_hrss701](raw/tls/rtt_0ms/ntru_hrss701/timing.client.jsonl) | ok | 15 | 847,738 | 1,114,410.2 | 1,150,773.2 | 685,875 | 1,013,564.9 | 1,014,742.6 | 457,773 | 319,882 | 44,641 | — |
| [p384_ntru_hrss701](raw/tls/rtt_0ms/p384_ntru_hrss701/timing.client.jsonl) | ok | 15 | 4,445,317 | 5,965,602.2 | 7,185,413.2 | 4,462,710 | 4,845,330.3 | 5,095,046.1 | 2,127,823 | 2,331,787 | 60,629 | — |
| [x448_ntru_hrss701](raw/tls/rtt_0ms/x448_ntru_hrss701/timing.client.jsonl) | ok | 15 | 1,508,856 | 1,782,578.6 | 1,881,710.9 | 1,560,178 | 1,812,231.8 | 1,932,545.6 | 846,185 | 722,596 | 51,120 | — |
| [ntru_hrss1373](raw/tls/rtt_0ms/ntru_hrss1373/timing.client.jsonl) | ok | 15 | 4,926,660 | 5,426,759.2 | 5,605,771.0 | 4,934,515 | 5,493,442.8 | 5,655,347.8 | 2,573,955 | 2,335,292 | 58,345 | — |
| [p521_ntru_hrss1373](raw/tls/rtt_0ms/p521_ntru_hrss1373/timing.client.jsonl) | ok | 15 | 12,697,110 | 13,773,784.8 | 14,395,024.2 | 12,416,400 | 13,819,403.5 | 14,311,119.9 | 6,087,701 | 6,718,877 | 60,505 | — |
| [ntrulpr653](raw/tls/rtt_0ms/ntrulpr653/timing.client.jsonl) | ok | 15 | 775,309 | 1,089,329.8 | 1,116,504.4 | 752,306 | 1,068,101.1 | 1,129,805.8 | 465,593 | 341,298 | 59,598 | — |
| [p256_ntrulpr653](raw/tls/rtt_0ms/p256_ntrulpr653/timing.client.jsonl) | ok | 15 | 1,579,088 | 1,737,449.7 | 1,745,132.3 | 1,638,534 | 1,808,058.7 | 1,810,874.9 | 926,540 | 681,261 | 62,585 | — |
| [x25519_ntrulpr653](raw/tls/rtt_0ms/x25519_ntrulpr653/timing.client.jsonl) | ok | 15 | 1,025,214 | 1,982,796.9 | 1,985,385.8 | 972,596 | 1,672,106.2 | 1,912,107.6 | 586,729 | 449,422 | 64,944 | — |
| [ntrulpr761](raw/tls/rtt_0ms/ntrulpr761/timing.client.jsonl) | ok | 15 | 604,992 | 752,679.6 | 781,778.3 | 667,325 | 869,906.2 | 991,988.4 | 390,175 | 285,781 | 38,612 | — |
| [p256_ntrulpr761](raw/tls/rtt_0ms/p256_ntrulpr761/timing.client.jsonl) | ok | 15 | 1,704,499 | 1,963,292.8 | 2,124,973.8 | 1,729,025 | 2,087,602.5 | 2,232,796.5 | 1,012,834 | 751,059 | 66,373 | — |
| [x25519_ntrulpr761](raw/tls/rtt_0ms/x25519_ntrulpr761/timing.client.jsonl) | ok | 15 | 863,611 | 1,040,592.6 | 1,068,800.9 | 911,019 | 1,032,289.9 | 1,064,878.0 | 511,259 | 391,233 | 54,369 | — |
| [ntrulpr857](raw/tls/rtt_0ms/ntrulpr857/timing.client.jsonl) | ok | 15 | 721,240 | 1,135,739.4 | 1,654,959.1 | 753,322 | 880,380.6 | 882,106.5 | 455,929 | 324,232 | 61,812 | — |
| [p384_ntrulpr857](raw/tls/rtt_0ms/p384_ntrulpr857/timing.client.jsonl) | ok | 15 | 4,537,389 | 5,524,337.9 | 5,674,570.8 | 4,493,706 | 5,608,369.4 | 5,774,380.3 | 2,172,257 | 2,375,619 | 63,019 | — |
| [x448_ntrulpr857](raw/tls/rtt_0ms/x448_ntrulpr857/timing.client.jsonl) | ok | 15 | 1,639,301 | 4,179,858.7 | 4,484,738.9 | 1,462,613 | 1,628,385.9 | 1,693,616.4 | 860,586 | 694,257 | 58,688 | — |
| [ntrulpr1277](raw/tls/rtt_0ms/ntrulpr1277/timing.client.jsonl) | ok | 15 | 759,976 | 2,277,976 | 2,631,246.4 | 746,318 | 913,771.8 | 1,049,446.4 | 450,991 | 323,151 | 52,954 | — |
| [p521_ntrulpr1277](raw/tls/rtt_0ms/p521_ntrulpr1277/timing.client.jsonl) | ok | 15 | 8,503,612 | 9,485,939.8 | 9,778,050.4 | 8,188,095 | 8,983,789.9 | 9,206,475.6 | 3,824,427 | 4,679,856 | 56,185 | — |
| [sntrup653](raw/tls/rtt_0ms/sntrup653/timing.client.jsonl) | ok | 15 | 925,310 | 1,071,637 | 1,101,440.2 | 968,266 | 1,119,351.6 | 1,165,395.9 | 545,234 | 406,464 | 40,235 | — |
| [p256_sntrup653](raw/tls/rtt_0ms/p256_sntrup653/timing.client.jsonl) | ok | 15 | 1,787,275 | 2,747,556.2 | 3,428,697.6 | 1,779,566 | 2,035,902.6 | 2,130,358.9 | 1,014,368 | 797,670 | 55,034 | — |
| [x25519_sntrup653](raw/tls/rtt_0ms/x25519_sntrup653/timing.client.jsonl) | ok | 15 | 1,084,471 | 1,558,458.3 | 1,858,781.3 | 1,094,146 | 1,339,185.6 | 1,375,351.5 | 635,875 | 505,587 | 46,135 | — |
| [sntrup761](raw/tls/rtt_0ms/sntrup761/timing.client.jsonl) | ok | 15 | 1,072,287 | 1,209,742.5 | 1,214,947.7 | 1,155,220 | 1,286,227 | 1,291,709.4 | 605,214 | 483,603 | 59,964 | — |
| [p256_sntrup761](raw/tls/rtt_0ms/p256_sntrup761/timing.client.jsonl) | ok | 15 | 1,814,741 | 2,067,907.3 | 2,137,700.7 | 1,850,570 | 2,116,745.6 | 2,226,321.9 | 1,057,990 | 846,448 | 46,692 | — |
| [x25519_sntrup761](raw/tls/rtt_0ms/x25519_sntrup761/timing.client.jsonl) | ok | 15 | 1,169,979 | 1,326,524.5 | 1,401,528.1 | 1,183,333 | 1,398,631.3 | 1,426,917.5 | 682,093 | 524,785 | 44,826 | — |
| [sntrup857](raw/tls/rtt_0ms/sntrup857/timing.client.jsonl) | ok | 15 | 1,094,200 | 1,364,753.3 | 1,495,659.5 | 1,154,328 | 1,430,173.1 | 1,540,844.2 | 628,003 | 504,830 | 46,934 | — |
| [p384_sntrup857](raw/tls/rtt_0ms/p384_sntrup857/timing.client.jsonl) | ok | 15 | 4,785,297 | 6,170,513.2 | 7,756,351.4 | 4,577,209 | 5,105,218.1 | 5,227,750.0 | 2,329,987 | 2,495,062 | 53,261 | — |
| [x448_sntrup857](raw/tls/rtt_0ms/x448_sntrup857/timing.client.jsonl) | ok | 15 | 1,977,530 | 2,393,369.8 | 2,621,786.0 | 1,986,360 | 2,229,538.2 | 2,326,739.6 | 1,057,611 | 900,613 | 55,481 | — |
| [sntrup1277](raw/tls/rtt_0ms/sntrup1277/timing.client.jsonl) | ok | 15 | 1,607,248 | 1,728,018.7 | 1,762,967.7 | 1,632,360 | 1,789,103 | 1,812,320.6 | 931,507 | 745,350 | 46,374 | — |
| [p521_sntrup1277](raw/tls/rtt_0ms/p521_sntrup1277/timing.client.jsonl) | ok | 15 | 9,041,172 | 9,290,560.9 | 9,381,949.0 | 9,096,102 | 9,381,620.5 | 9,449,489.7 | 4,159,435 | 4,895,313 | 60,893 | — |
| [lightsaber](raw/tls/rtt_0ms/lightsaber/timing.client.jsonl) | ok | 15 | 751,159 | 2,499,332 | 2,572,070.4 | 742,984 | 944,252.2 | 956,305.6 | 435,557 | 324,273 | 63,750 | — |
| [p256_lightsaber](raw/tls/rtt_0ms/p256_lightsaber/timing.client.jsonl) | ok | 15 | 1,737,155 | 2,246,859.3 | 2,597,895.9 | 1,791,142 | 2,326,472.8 | 2,660,040.2 | 1,021,229 | 787,189 | 67,369 | — |
| [x25519_lightsaber](raw/tls/rtt_0ms/x25519_lightsaber/timing.client.jsonl) | ok | 15 | 843,111 | 989,670.2 | 1,005,425.2 | 824,564 | 1,114,401.8 | 1,124,138.0 | 472,816 | 369,317 | 56,186 | — |
| [saber](raw/tls/rtt_0ms/saber/timing.client.jsonl) | ok | 15 | 641,109 | 822,388.7 | 872,664.9 | 674,931 | 856,965.1 | 895,967.4 | 436,551 | 282,438 | 45,014 | — |
| [p384_saber](raw/tls/rtt_0ms/p384_saber/timing.client.jsonl) | ok | 15 | 4,264,266 | 4,675,515.3 | 4,776,674.3 | 4,333,809 | 4,659,908.1 | 4,660,141.6 | 2,090,207 | 2,243,622 | 61,127 | — |
| [x448_saber](raw/tls/rtt_0ms/x448_saber/timing.client.jsonl) | ok | 15 | 1,399,857 | 1,762,342 | 2,012,846.8 | 1,403,546 | 1,811,264.3 | 2,055,861.7 | 791,287 | 657,871 | 37,387 | — |
| [firesaber](raw/tls/rtt_0ms/firesaber/timing.client.jsonl) | ok | 15 | 669,896 | 893,202.3 | 923,918.9 | 720,584 | 956,020.4 | 988,762.5 | 429,757 | 320,611 | 47,626 | — |
| [p521_firesaber](raw/tls/rtt_0ms/p521_firesaber/timing.client.jsonl) | ok | 15 | 8,535,211 | 9,101,126.4 | 9,300,860.5 | 8,300,958 | 8,832,807.8 | 9,052,712.0 | 3,760,652 | 4,740,724 | 49,136 | — |
| [frodo640aes](raw/tls/rtt_0ms/frodo640aes/timing.client.jsonl) | ok | 15 | 1,639,917 | 2,553,175.8 | 3,169,806.4 | 1,602,813 | 1,852,166.1 | 1,928,117.2 | 968,035 | 831,910 | 56,757 | — |
| [p256_frodo640aes](raw/tls/rtt_0ms/p256_frodo640aes/timing.client.jsonl) | ok | 15 | 2,471,646 | 3,226,934.3 | 3,492,055.7 | 2,364,905 | 2,828,216.3 | 3,039,549.7 | 1,389,399 | 1,190,811 | 52,047 | — |
| [x25519_frodo640aes](raw/tls/rtt_0ms/x25519_frodo640aes/timing.client.jsonl) | ok | 15 | 1,822,488 | 2,010,900.4 | 2,044,807.3 | 1,928,298 | 2,101,666.8 | 2,108,227.8 | 1,043,989 | 947,186 | 65,728 | — |
| [frodo640shake](raw/tls/rtt_0ms/frodo640shake/timing.client.jsonl) | ok | 15 | 3,413,875 | 3,795,942.3 | 3,828,865.3 | 3,395,041 | 3,867,880.6 | 3,923,024.9 | 1,787,171 | 1,689,792 | 61,625 | — |
| [p256_frodo640shake](raw/tls/rtt_0ms/p256_frodo640shake/timing.client.jsonl) | ok | 15 | 4,331,272 | 5,018,981.5 | 5,186,905.9 | 4,318,948 | 5,100,355.7 | 5,237,023.1 | 2,235,101 | 2,252,100 | 47,395 | — |
| [x25519_frodo640shake](raw/tls/rtt_0ms/x25519_frodo640shake/timing.client.jsonl) | ok | 15 | 3,472,606 | 3,963,802 | 4,512,994 | 3,426,133 | 4,016,137.8 | 4,554,889.2 | 1,881,825 | 1,740,022 | 40,184 | — |
| [frodo976aes](raw/tls/rtt_0ms/frodo976aes/timing.client.jsonl) | ok | 15 | 2,573,198 | 2,835,383.6 | 2,887,369.5 | 2,611,160 | 2,888,840.3 | 2,935,623.3 | 1,398,617 | 1,288,335 | 45,617 | — |
| [p384_frodo976aes](raw/tls/rtt_0ms/p384_frodo976aes/timing.client.jsonl) | ok | 15 | 6,155,308 | 7,578,439.4 | 7,737,747.1 | 6,109,861 | 7,352,166 | 7,731,106.8 | 2,988,089 | 3,356,191 | 62,405 | — |
| [x448_frodo976aes](raw/tls/rtt_0ms/x448_frodo976aes/timing.client.jsonl) | ok | 15 | 3,225,597 | 3,714,208.3 | 4,081,910.5 | 3,270,386 | 3,737,413 | 4,076,028.2 | 1,763,368 | 1,616,548 | 45,326 | — |
| [frodo976shake](raw/tls/rtt_0ms/frodo976shake/timing.client.jsonl) | ok | 15 | 6,461,768 | 7,077,265.7 | 7,410,330.7 | 6,329,867 | 6,904,724.4 | 6,980,726.5 | 3,376,775 | 3,209,323 | 58,244 | — |
| [p384_frodo976shake](raw/tls/rtt_0ms/p384_frodo976shake/timing.client.jsonl) | ok | 15 | 10,317,856 | 10,903,332.9 | 11,540,777.0 | 10,316,121 | 10,990,778.5 | 11,647,627.7 | 5,099,278 | 5,377,133 | 58,862 | — |
| [x448_frodo976shake](raw/tls/rtt_0ms/x448_frodo976shake/timing.client.jsonl) | ok | 15 | 7,212,735 | 7,461,930.7 | 7,472,934.1 | 7,170,670 | 7,489,123.6 | 7,588,967.1 | 3,736,032 | 3,536,142 | 47,191 | — |
| [frodo1344aes](raw/tls/rtt_0ms/frodo1344aes/timing.client.jsonl) | ok | 15 | 3,817,946 | 4,287,944.7 | 4,806,106.5 | 3,933,726 | 4,111,314 | 4,116,275.6 | 2,064,979 | 1,977,353 | 63,714 | — |
| [p521_frodo1344aes](raw/tls/rtt_0ms/p521_frodo1344aes/timing.client.jsonl) | ok | 15 | 11,469,274 | 12,169,532.2 | 12,559,384.0 | 11,567,344 | 12,401,606.7 | 12,692,923.7 | 5,387,444 | 6,342,062 | 64,999 | — |
| [frodo1344shake](raw/tls/rtt_0ms/frodo1344shake/timing.client.jsonl) | ok | 15 | 10,936,830 | 11,521,518.8 | 11,601,249.4 | 10,997,813 | 11,626,283.8 | 11,716,156.0 | 5,654,874 | 5,430,121 | 61,031 | — |
| [p521_frodo1344shake](raw/tls/rtt_0ms/p521_frodo1344shake/timing.client.jsonl) | ok | 15 | 18,378,510 | 20,609,164.7 | 23,612,998.5 | 18,401,399 | 20,781,987.3 | 23,839,621.5 | 8,891,180 | 9,845,218 | 69,104 | — |


#### Bytes and errors

**Bytes** (from valid measured handshakes; scopes are never mixed):

| Group | Bytes scope | Wire bytes median (B) | Handshake message bytes median (B) | ClientHello bytes median (B) | Wire n | Message n |
| --- | --- | --- | --- | --- | --- | --- |
| [x25519](raw/tls/rtt_0ms/x25519/timing.client.jsonl) | wire | 1,112 | 980 | 166 | 30 | 30 |
| [P-256](raw/tls/rtt_0ms/P-256/timing.client.jsonl) | wire | 1,178 | 1,046 | 199 | 30 | 30 |
| [bikel1](raw/tls/rtt_0ms/bikel1/timing.client.jsonl) | wire | 4,154 | 4,022 | 1,667 | 15 | 15 |
| [p256_bikel1](raw/tls/rtt_0ms/p256_bikel1/timing.client.jsonl) | wire | 4,284 | 4,152 | 1,732 | 15 | 15 |
| [x25519_bikel1](raw/tls/rtt_0ms/x25519_bikel1/timing.client.jsonl) | wire | 4,218 | 4,086 | 1,699 | 15 | 15 |
| [bikel3](raw/tls/rtt_0ms/bikel3/timing.client.jsonl) | wire | 7,238 | 7,106 | 3,209 | 15 | 15 |
| [p384_bikel3](raw/tls/rtt_0ms/p384_bikel3/timing.client.jsonl) | wire | 7,432 | 7,300 | 3,306 | 15 | 15 |
| [hqc128](raw/tls/rtt_0ms/hqc128/timing.client.jsonl) | wire | 7,770 | 7,638 | 2,375 | 15 | 15 |
| [p256_hqc128](raw/tls/rtt_0ms/p256_hqc128/timing.client.jsonl) | wire | 7,900 | 7,768 | 2,440 | 15 | 15 |
| [x25519_hqc128](raw/tls/rtt_0ms/x25519_hqc128/timing.client.jsonl) | wire | 7,834 | 7,702 | 2,407 | 15 | 15 |
| [hqc192](raw/tls/rtt_0ms/hqc192/timing.client.jsonl) | wire | 14,588 | 14,456 | 4,648 | 15 | 15 |
| [p384_hqc192](raw/tls/rtt_0ms/p384_hqc192/timing.client.jsonl) | wire | 14,782 | 14,650 | 4,745 | 15 | 15 |
| [x448_hqc192](raw/tls/rtt_0ms/x448_hqc192/timing.client.jsonl) | wire | 14,700 | 14,568 | 4,704 | 15 | 15 |
| [hqc256](raw/tls/rtt_0ms/hqc256/timing.client.jsonl) | wire | 22,754 | 22,622 | 7,371 | 15 | 15 |
| [p521_hqc256](raw/tls/rtt_0ms/p521_hqc256/timing.client.jsonl) | wire | 23,020 | 22,888 | 7,504 | 15 | 15 |
| [kyber512](raw/tls/rtt_0ms/kyber512/timing.client.jsonl) | wire | 2,608 | 2,476 | 926 | 15 | 15 |
| [p256_kyber512](raw/tls/rtt_0ms/p256_kyber512/timing.client.jsonl) | wire | 2,738 | 2,606 | 991 | 15 | 15 |
| [x25519_kyber512](raw/tls/rtt_0ms/x25519_kyber512/timing.client.jsonl) | wire | 2,672 | 2,540 | 958 | 15 | 15 |
| [kyber768](raw/tls/rtt_0ms/kyber768/timing.client.jsonl) | wire | 3,312 | 3,180 | 1,310 | 15 | 15 |
| [p384_kyber768](raw/tls/rtt_0ms/p384_kyber768/timing.client.jsonl) | wire | 3,506 | 3,374 | 1,407 | 15 | 15 |
| [x448_kyber768](raw/tls/rtt_0ms/x448_kyber768/timing.client.jsonl) | wire | 3,424 | 3,292 | 1,366 | 15 | 15 |
| [kyber1024](raw/tls/rtt_0ms/kyber1024/timing.client.jsonl) | wire | 4,176 | 4,044 | 1,694 | 15 | 15 |
| [p521_kyber1024](raw/tls/rtt_0ms/p521_kyber1024/timing.client.jsonl) | wire | 4,442 | 4,310 | 1,827 | 15 | 15 |
| [kyber90s512](raw/tls/rtt_0ms/kyber90s512/timing.client.jsonl) | wire | 2,608 | 2,476 | 926 | 15 | 15 |
| [p256_kyber90s512](raw/tls/rtt_0ms/p256_kyber90s512/timing.client.jsonl) | wire | 2,738 | 2,606 | 991 | 15 | 15 |
| [x25519_kyber90s512](raw/tls/rtt_0ms/x25519_kyber90s512/timing.client.jsonl) | wire | 2,672 | 2,540 | 958 | 15 | 15 |
| [kyber90s768](raw/tls/rtt_0ms/kyber90s768/timing.client.jsonl) | wire | 3,312 | 3,180 | 1,310 | 15 | 15 |
| [p384_kyber90s768](raw/tls/rtt_0ms/p384_kyber90s768/timing.client.jsonl) | wire | 3,506 | 3,374 | 1,407 | 15 | 15 |
| [x448_kyber90s768](raw/tls/rtt_0ms/x448_kyber90s768/timing.client.jsonl) | wire | 3,424 | 3,292 | 1,366 | 15 | 15 |
| [kyber90s1024](raw/tls/rtt_0ms/kyber90s1024/timing.client.jsonl) | wire | 4,176 | 4,044 | 1,694 | 15 | 15 |
| [p521_kyber90s1024](raw/tls/rtt_0ms/p521_kyber90s1024/timing.client.jsonl) | wire | 4,442 | 4,310 | 1,827 | 15 | 15 |
| [ntru_hps2048509](raw/tls/rtt_0ms/ntru_hps2048509/timing.client.jsonl) | wire | 2,438 | 2,306 | 825 | 15 | 15 |
| [p256_ntru_hps2048509](raw/tls/rtt_0ms/p256_ntru_hps2048509/timing.client.jsonl) | wire | 2,568 | 2,436 | 890 | 15 | 15 |
| [x25519_ntru_hps2048509](raw/tls/rtt_0ms/x25519_ntru_hps2048509/timing.client.jsonl) | wire | 2,502 | 2,370 | 857 | 15 | 15 |
| [ntru_hps2048677](raw/tls/rtt_0ms/ntru_hps2048677/timing.client.jsonl) | wire | 2,900 | 2,768 | 1,056 | 15 | 15 |
| [p384_ntru_hps2048677](raw/tls/rtt_0ms/p384_ntru_hps2048677/timing.client.jsonl) | wire | 3,094 | 2,962 | 1,153 | 15 | 15 |
| [x448_ntru_hps2048677](raw/tls/rtt_0ms/x448_ntru_hps2048677/timing.client.jsonl) | wire | 3,012 | 2,880 | 1,112 | 15 | 15 |
| [ntru_hps4096821](raw/tls/rtt_0ms/ntru_hps4096821/timing.client.jsonl) | wire | 3,500 | 3,368 | 1,356 | 15 | 15 |
| [p521_ntru_hps4096821](raw/tls/rtt_0ms/p521_ntru_hps4096821/timing.client.jsonl) | wire | 3,766 | 3,634 | 1,489 | 15 | 15 |
| [ntru_hps40961229](raw/tls/rtt_0ms/ntru_hps40961229/timing.client.jsonl) | wire | 4,724 | 4,592 | 1,968 | 15 | 15 |
| [p521_ntru_hps40961229](raw/tls/rtt_0ms/p521_ntru_hps40961229/timing.client.jsonl) | wire | 4,990 | 4,858 | 2,101 | 15 | 15 |
| [ntru_hrss701](raw/tls/rtt_0ms/ntru_hrss701/timing.client.jsonl) | wire | 3,316 | 3,184 | 1,264 | 15 | 15 |
| [p384_ntru_hrss701](raw/tls/rtt_0ms/p384_ntru_hrss701/timing.client.jsonl) | wire | 3,510 | 3,378 | 1,361 | 15 | 15 |
| [x448_ntru_hrss701](raw/tls/rtt_0ms/x448_ntru_hrss701/timing.client.jsonl) | wire | 3,428 | 3,296 | 1,320 | 15 | 15 |
| [ntru_hrss1373](raw/tls/rtt_0ms/ntru_hrss1373/timing.client.jsonl) | wire | 5,842 | 5,710 | 2,527 | 15 | 15 |
| [p521_ntru_hrss1373](raw/tls/rtt_0ms/p521_ntru_hrss1373/timing.client.jsonl) | wire | 6,108 | 5,976 | 2,660 | 15 | 15 |
| [ntrulpr653](raw/tls/rtt_0ms/ntrulpr653/timing.client.jsonl) | wire | 2,962 | 2,830 | 1,023 | 15 | 15 |
| [p256_ntrulpr653](raw/tls/rtt_0ms/p256_ntrulpr653/timing.client.jsonl) | wire | 3,092 | 2,960 | 1,088 | 15 | 15 |
| [x25519_ntrulpr653](raw/tls/rtt_0ms/x25519_ntrulpr653/timing.client.jsonl) | wire | 3,026 | 2,894 | 1,055 | 15 | 15 |
| [ntrulpr761](raw/tls/rtt_0ms/ntrulpr761/timing.client.jsonl) | wire | 3,246 | 3,114 | 1,165 | 15 | 15 |
| [p256_ntrulpr761](raw/tls/rtt_0ms/p256_ntrulpr761/timing.client.jsonl) | wire | 3,376 | 3,244 | 1,230 | 15 | 15 |
| [x25519_ntrulpr761](raw/tls/rtt_0ms/x25519_ntrulpr761/timing.client.jsonl) | wire | 3,310 | 3,178 | 1,197 | 15 | 15 |
| [ntrulpr857](raw/tls/rtt_0ms/ntrulpr857/timing.client.jsonl) | wire | 3,536 | 3,404 | 1,310 | 15 | 15 |
| [p384_ntrulpr857](raw/tls/rtt_0ms/p384_ntrulpr857/timing.client.jsonl) | wire | 3,730 | 3,598 | 1,407 | 15 | 15 |
| [x448_ntrulpr857](raw/tls/rtt_0ms/x448_ntrulpr857/timing.client.jsonl) | wire | 3,648 | 3,516 | 1,366 | 15 | 15 |
| [ntrulpr1277](raw/tls/rtt_0ms/ntrulpr1277/timing.client.jsonl) | wire | 4,862 | 4,730 | 1,973 | 15 | 15 |
| [p521_ntrulpr1277](raw/tls/rtt_0ms/p521_ntrulpr1277/timing.client.jsonl) | wire | 5,128 | 4,996 | 2,106 | 15 | 15 |
| [sntrup653](raw/tls/rtt_0ms/sntrup653/timing.client.jsonl) | wire | 2,931 | 2,799 | 1,120 | 15 | 15 |
| [p256_sntrup653](raw/tls/rtt_0ms/p256_sntrup653/timing.client.jsonl) | wire | 3,061 | 2,929 | 1,185 | 15 | 15 |
| [x25519_sntrup653](raw/tls/rtt_0ms/x25519_sntrup653/timing.client.jsonl) | wire | 2,995 | 2,863 | 1,152 | 15 | 15 |
| [sntrup761](raw/tls/rtt_0ms/sntrup761/timing.client.jsonl) | wire | 3,237 | 3,105 | 1,284 | 15 | 15 |
| [p256_sntrup761](raw/tls/rtt_0ms/p256_sntrup761/timing.client.jsonl) | wire | 3,367 | 3,235 | 1,349 | 15 | 15 |
| [x25519_sntrup761](raw/tls/rtt_0ms/x25519_sntrup761/timing.client.jsonl) | wire | 3,301 | 3,169 | 1,316 | 15 | 15 |
| [sntrup857](raw/tls/rtt_0ms/sntrup857/timing.client.jsonl) | wire | 3,546 | 3,414 | 1,448 | 15 | 15 |
| [p384_sntrup857](raw/tls/rtt_0ms/p384_sntrup857/timing.client.jsonl) | wire | 3,740 | 3,608 | 1,545 | 15 | 15 |
| [x448_sntrup857](raw/tls/rtt_0ms/x448_sntrup857/timing.client.jsonl) | wire | 3,658 | 3,526 | 1,504 | 15 | 15 |
| [sntrup1277](raw/tls/rtt_0ms/sntrup1277/timing.client.jsonl) | wire | 4,954 | 4,822 | 2,193 | 15 | 15 |
| [p521_sntrup1277](raw/tls/rtt_0ms/p521_sntrup1277/timing.client.jsonl) | wire | 5,220 | 5,088 | 2,326 | 15 | 15 |
| [lightsaber](raw/tls/rtt_0ms/lightsaber/timing.client.jsonl) | wire | 2,448 | 2,316 | 798 | 15 | 15 |
| [p256_lightsaber](raw/tls/rtt_0ms/p256_lightsaber/timing.client.jsonl) | wire | 2,578 | 2,446 | 863 | 15 | 15 |
| [x25519_lightsaber](raw/tls/rtt_0ms/x25519_lightsaber/timing.client.jsonl) | wire | 2,512 | 2,380 | 830 | 15 | 15 |
| [saber](raw/tls/rtt_0ms/saber/timing.client.jsonl) | wire | 3,120 | 2,988 | 1,118 | 15 | 15 |
| [p384_saber](raw/tls/rtt_0ms/p384_saber/timing.client.jsonl) | wire | 3,314 | 3,182 | 1,215 | 15 | 15 |
| [x448_saber](raw/tls/rtt_0ms/x448_saber/timing.client.jsonl) | wire | 3,232 | 3,100 | 1,174 | 15 | 15 |
| [firesaber](raw/tls/rtt_0ms/firesaber/timing.client.jsonl) | wire | 3,824 | 3,692 | 1,438 | 15 | 15 |
| [p521_firesaber](raw/tls/rtt_0ms/p521_firesaber/timing.client.jsonl) | wire | 4,090 | 3,958 | 1,571 | 15 | 15 |
| [frodo640aes](raw/tls/rtt_0ms/frodo640aes/timing.client.jsonl) | wire | 20,376 | 20,244 | 9,742 | 15 | 15 |
| [p256_frodo640aes](raw/tls/rtt_0ms/p256_frodo640aes/timing.client.jsonl) | wire | 20,507 | 20,375 | 9,807 | 15 | 15 |
| [x25519_frodo640aes](raw/tls/rtt_0ms/x25519_frodo640aes/timing.client.jsonl) | wire | 20,440 | 20,308 | 9,774 | 15 | 15 |
| [frodo640shake](raw/tls/rtt_0ms/frodo640shake/timing.client.jsonl) | wire | 20,376 | 20,244 | 9,742 | 15 | 15 |
| [p256_frodo640shake](raw/tls/rtt_0ms/p256_frodo640shake/timing.client.jsonl) | wire | 20,506 | 20,374 | 9,807 | 15 | 15 |
| [x25519_frodo640shake](raw/tls/rtt_0ms/x25519_frodo640shake/timing.client.jsonl) | wire | 20,440 | 20,308 | 9,774 | 15 | 15 |
| [frodo976aes](raw/tls/rtt_0ms/frodo976aes/timing.client.jsonl) | wire | 32,416 | 32,284 | 15,758 | 15 | 15 |
| [p384_frodo976aes](raw/tls/rtt_0ms/p384_frodo976aes/timing.client.jsonl) | wire | 32,610 | 32,478 | 15,855 | 15 | 15 |
| [x448_frodo976aes](raw/tls/rtt_0ms/x448_frodo976aes/timing.client.jsonl) | wire | 32,528 | 32,396 | 15,814 | 15 | 15 |
| [frodo976shake](raw/tls/rtt_0ms/frodo976shake/timing.client.jsonl) | wire | 32,416 | 32,284 | 15,758 | 15 | 15 |
| [p384_frodo976shake](raw/tls/rtt_0ms/p384_frodo976shake/timing.client.jsonl) | wire | 32,610 | 32,478 | 15,855 | 15 | 15 |
| [x448_frodo976shake](raw/tls/rtt_0ms/x448_frodo976shake/timing.client.jsonl) | wire | 32,528 | 32,396 | 15,814 | 15 | 15 |
| [frodo1344aes](raw/tls/rtt_0ms/frodo1344aes/timing.client.jsonl) | wire | 44,202 | 44,060 | 21,646 | 15 | 15 |
| [p521_frodo1344aes](raw/tls/rtt_0ms/p521_frodo1344aes/timing.client.jsonl) | wire | 44,468 | 44,326 | 21,779 | 15 | 15 |
| [frodo1344shake](raw/tls/rtt_0ms/frodo1344shake/timing.client.jsonl) | wire | 44,202 | 44,060 | 21,646 | 15 | 15 |
| [p521_frodo1344shake](raw/tls/rtt_0ms/p521_frodo1344shake/timing.client.jsonl) | wire | 44,468 | 44,326 | 21,779 | 15 | 15 |


**Attempt accounting** (error buckets are mutually exclusive per `connection_index`):

| Group | Client records | Server records | Warmup attempts | Valid measured | Errors total | failed | hrr | resumed | wrong group | wrong version | timeout | other | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | 33 | 33 | 3 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| P-256 | 33 | 33 | 3 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| bikel1 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_bikel1 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_bikel1 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| bikel3 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_bikel3 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| hqc128 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_hqc128 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_hqc128 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| hqc192 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_hqc192 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_hqc192 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| hqc256 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_hqc256 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_kyber512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_kyber512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_kyber768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_kyber768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_kyber1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber90s512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_kyber90s512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_kyber90s512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber90s768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_kyber90s768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_kyber90s768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber90s1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_kyber90s1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps2048509 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_ntru_hps2048509 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_ntru_hps2048509 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps2048677 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_ntru_hps2048677 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_ntru_hps2048677 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps4096821 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntru_hps4096821 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps40961229 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntru_hps40961229 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hrss701 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_ntru_hrss701 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_ntru_hrss701 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hrss1373 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntru_hrss1373 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_ntrulpr653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_ntrulpr653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_ntrulpr761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_ntrulpr761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_ntrulpr857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_ntrulpr857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntrulpr1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_sntrup653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_sntrup653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_sntrup761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_sntrup761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_sntrup857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_sntrup857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_sntrup1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| lightsaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_lightsaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_lightsaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| saber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_saber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_saber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| firesaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_firesaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo640aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_frodo640aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_frodo640aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo640shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_frodo640shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_frodo640shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo976aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_frodo976aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_frodo976aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo976shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_frodo976shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_frodo976shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo1344aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_frodo1344aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo1344shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_frodo1344shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |


#### Slowdowns

| Group | S_time | S_time_delta | S_cpu_client | S_cpu_server | S_bytes | S_mem_peak_rss | S_mem_heap | Status | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | ok | baseline reference (self-ratio); S_bytes scope=wire |
| P-256 | 1.227 | 0.227 | 1.205 | 1.113 | 1.059 | 1.005 | 1.041 | ok | S_bytes scope=wire |
| bikel1 | 1.919 | 0.919 | 2.205 | 1.240 | 3.736 | 1.027 | 1.021 | ok | S_bytes scope=wire |
| p256_bikel1 | 3.335 | 2.335 | 3.464 | 2.375 | 3.853 | 1.050 | 1.093 | ok | S_bytes scope=wire |
| x25519_bikel1 | 2.443 | 1.443 | 2.668 | 1.628 | 3.793 | 1.025 | 1.028 | ok | S_bytes scope=wire |
| bikel3 | 4.055 | 3.055 | 4.754 | 2.077 | 6.509 | 1.035 | 1.042 | ok | S_bytes scope=wire |
| p384_bikel3 | 9.017 | 8.017 | 8.450 | 7.680 | 6.683 | 1.063 | 1.194 | ok | S_bytes scope=wire |
| hqc128 | 1.034 | 0.034 | 1.158 | 1.065 | 6.987 | 1.061 | 1.031 | ok | S_bytes scope=wire |
| p256_hqc128 | 2.530 | 1.530 | 2.456 | 2.338 | 7.104 | 1.083 | 1.104 | ok | S_bytes scope=wire |
| x25519_hqc128 | 1.357 | 0.357 | 1.433 | 1.356 | 7.045 | 1.056 | 1.038 | ok | S_bytes scope=wire |
| hqc192 | 1.296 | 0.296 | 1.410 | 1.250 | 13.119 | 1.063 | 1.063 | ok | S_bytes scope=wire |
| p384_hqc192 | 6.522 | 5.522 | 5.107 | 7.170 | 13.293 | 1.086 | 1.235 | ok | S_bytes scope=wire |
| x448_hqc192 | 2.418 | 1.418 | 2.288 | 2.378 | 13.219 | 1.061 | 1.070 | ok | S_bytes scope=wire |
| hqc256 | 2.095 | 1.095 | 2.137 | 1.961 | 20.462 | 1.079 | 1.370 | ok | S_bytes scope=wire |
| p521_hqc256 | 12.503 | 11.503 | 9.244 | 13.858 | 20.701 | 1.101 | 1.472 | ok | S_bytes scope=wire |
| kyber512 | 0.907 | -0.093 | 0.929 | 0.872 | 2.345 | 1.059 | 1.010 | ok | S_bytes scope=wire |
| p256_kyber512 | 2.288 | 1.288 | 2.122 | 2.074 | 2.462 | 1.081 | 1.083 | ok | S_bytes scope=wire |
| x25519_kyber512 | 1.365 | 0.365 | 1.261 | 1.166 | 2.403 | 1.046 | 1.017 | ok | S_bytes scope=wire |
| kyber768 | 0.914 | -0.086 | 0.901 | 0.870 | 2.978 | 1.048 | 1.016 | ok | S_bytes scope=wire |
| p384_kyber768 | 6.231 | 5.231 | 4.638 | 6.873 | 3.153 | 1.073 | 1.097 | ok | S_bytes scope=wire |
| x448_kyber768 | 1.979 | 0.979 | 1.769 | 1.921 | 3.079 | 1.053 | 1.023 | ok | S_bytes scope=wire |
| kyber1024 | 0.969 | -0.031 | 0.934 | 0.914 | 3.755 | 1.060 | 1.021 | ok | S_bytes scope=wire |
| p521_kyber1024 | 11.701 | 10.701 | 8.285 | 13.274 | 3.995 | 1.079 | 1.113 | ok | S_bytes scope=wire |
| kyber90s512 | 0.945 | -0.055 | 0.946 | 0.904 | 2.345 | 1.042 | 1.010 | ok | S_bytes scope=wire |
| p256_kyber90s512 | 2.146 | 1.146 | 2.000 | 1.978 | 2.462 | 1.061 | 1.083 | ok | S_bytes scope=wire |
| x25519_kyber90s512 | 1.235 | 0.235 | 1.112 | 1.130 | 2.403 | 1.043 | 1.017 | ok | S_bytes scope=wire |
| kyber90s768 | 0.946 | -0.054 | 0.916 | 0.863 | 2.978 | 1.036 | 1.016 | ok | S_bytes scope=wire |
| p384_kyber90s768 | 6.145 | 5.145 | 4.627 | 6.540 | 3.153 | 1.064 | 1.097 | ok | S_bytes scope=wire |
| x448_kyber90s768 | 1.968 | 0.968 | 1.729 | 1.918 | 3.079 | 1.040 | 1.023 | ok | S_bytes scope=wire |
| kyber90s1024 | 0.973 | -0.027 | 0.955 | 0.897 | 3.755 | 1.044 | 1.021 | ok | S_bytes scope=wire |
| p521_kyber90s1024 | 11.635 | 10.635 | 8.277 | 13.148 | 3.995 | 1.065 | 1.113 | ok | S_bytes scope=wire |
| ntru_hps2048509 | 1.249 | 0.249 | 1.034 | 0.953 | 2.192 | 1.049 | 1.009 | ok | S_bytes scope=wire |
| p256_ntru_hps2048509 | 2.485 | 1.485 | 2.230 | 2.095 | 2.309 | 1.087 | 1.081 | ok | S_bytes scope=wire |
| x25519_ntru_hps2048509 | 1.364 | 0.364 | 1.237 | 1.215 | 2.250 | 1.066 | 1.016 | ok | S_bytes scope=wire |
| ntru_hps2048677 | 1.217 | 0.217 | 1.173 | 1.115 | 2.608 | 1.062 | 1.012 | ok | S_bytes scope=wire |
| p384_ntru_hps2048677 | 6.680 | 5.680 | 4.983 | 6.924 | 2.782 | 1.099 | 1.093 | ok | S_bytes scope=wire |
| x448_ntru_hps2048677 | 2.170 | 1.170 | 1.846 | 2.017 | 2.709 | 1.074 | 1.019 | ok | S_bytes scope=wire |
| ntru_hps4096821 | 1.214 | 0.214 | 1.134 | 1.070 | 3.147 | 1.086 | 1.016 | ok | S_bytes scope=wire |
| p521_ntru_hps4096821 | 12.504 | 11.504 | 8.927 | 14.115 | 3.387 | 1.110 | 1.108 | ok | S_bytes scope=wire |
| ntru_hps40961229 | 5.834 | 4.834 | 4.904 | 5.698 | 4.248 | 1.054 | 1.025 | ok | S_bytes scope=wire |
| p521_ntru_hps40961229 | 16.647 | 15.647 | 12.154 | 18.549 | 4.487 | 1.086 | 1.117 | ok | S_bytes scope=wire |
| ntru_hrss701 | 1.222 | 0.222 | 1.040 | 0.939 | 2.982 | 1.068 | 1.015 | ok | S_bytes scope=wire |
| p384_ntru_hrss701 | 6.405 | 5.405 | 4.833 | 6.846 | 3.156 | 1.100 | 1.096 | ok | S_bytes scope=wire |
| x448_ntru_hrss701 | 2.174 | 1.174 | 1.922 | 2.121 | 3.083 | 1.070 | 1.022 | ok | S_bytes scope=wire |
| ntru_hrss1373 | 7.099 | 6.099 | 5.846 | 6.856 | 5.254 | 1.051 | 1.033 | ok | S_bytes scope=wire |
| p521_ntru_hrss1373 | 18.296 | 17.296 | 13.828 | 19.725 | 5.493 | 1.077 | 1.124 | ok | S_bytes scope=wire |
| ntrulpr653 | 1.117 | 0.117 | 1.058 | 1.002 | 2.664 | 1.048 | 1.012 | ok | S_bytes scope=wire |
| p256_ntrulpr653 | 2.275 | 1.275 | 2.105 | 2.000 | 2.781 | 1.072 | 1.084 | ok | S_bytes scope=wire |
| x25519_ntrulpr653 | 1.477 | 0.477 | 1.333 | 1.319 | 2.721 | 1.051 | 1.018 | ok | S_bytes scope=wire |
| ntrulpr761 | 0.872 | -0.128 | 0.886 | 0.839 | 2.919 | 1.043 | 1.014 | ok | S_bytes scope=wire |
| p256_ntrulpr761 | 2.456 | 1.456 | 2.301 | 2.205 | 3.036 | 1.067 | 1.086 | ok | S_bytes scope=wire |
| x25519_ntrulpr761 | 1.244 | 0.244 | 1.161 | 1.149 | 2.977 | 1.057 | 1.020 | ok | S_bytes scope=wire |
| ntrulpr857 | 1.039 | 0.039 | 1.036 | 0.952 | 3.180 | 1.053 | 1.016 | ok | S_bytes scope=wire |
| p384_ntrulpr857 | 6.538 | 5.538 | 4.934 | 6.974 | 3.354 | 1.068 | 1.097 | ok | S_bytes scope=wire |
| x448_ntrulpr857 | 2.362 | 1.362 | 1.955 | 2.038 | 3.281 | 1.052 | 1.023 | ok | S_bytes scope=wire |
| ntrulpr1277 | 1.095 | 0.095 | 1.024 | 0.949 | 4.372 | 1.045 | 1.025 | ok | S_bytes scope=wire |
| p521_ntrulpr1277 | 12.253 | 11.253 | 8.687 | 13.739 | 4.612 | 1.079 | 1.117 | ok | S_bytes scope=wire |
| sntrup653 | 1.333 | 0.333 | 1.238 | 1.193 | 2.636 | 1.058 | 1.013 | ok | S_bytes scope=wire |
| p256_sntrup653 | 2.575 | 1.575 | 2.304 | 2.342 | 2.753 | 1.094 | 1.085 | ok | S_bytes scope=wire |
| x25519_sntrup653 | 1.563 | 0.563 | 1.444 | 1.484 | 2.693 | 1.053 | 1.020 | ok | S_bytes scope=wire |
| sntrup761 | 1.545 | 0.545 | 1.375 | 1.420 | 2.911 | 1.052 | 1.015 | ok | S_bytes scope=wire |
| p256_sntrup761 | 2.615 | 1.615 | 2.403 | 2.485 | 3.028 | 1.070 | 1.088 | ok | S_bytes scope=wire |
| x25519_sntrup761 | 1.686 | 0.686 | 1.549 | 1.541 | 2.969 | 1.059 | 1.022 | ok | S_bytes scope=wire |
| sntrup857 | 1.577 | 0.577 | 1.426 | 1.482 | 3.189 | 1.062 | 1.018 | ok | S_bytes scope=wire |
| p384_sntrup857 | 6.895 | 5.895 | 5.292 | 7.325 | 3.363 | 1.076 | 1.099 | ok | S_bytes scope=wire |
| x448_sntrup857 | 2.849 | 1.849 | 2.402 | 2.644 | 3.290 | 1.059 | 1.025 | ok | S_bytes scope=wire |
| sntrup1277 | 2.316 | 1.316 | 2.116 | 2.188 | 4.455 | 1.062 | 1.028 | ok | S_bytes scope=wire |
| p521_sntrup1277 | 13.028 | 12.028 | 9.448 | 14.372 | 4.694 | 1.091 | 1.120 | ok | S_bytes scope=wire |
| lightsaber | 1.082 | 0.082 | 0.989 | 0.952 | 2.201 | 1.045 | 1.008 | ok | S_bytes scope=wire |
| p256_lightsaber | 2.503 | 1.503 | 2.320 | 2.311 | 2.318 | 1.067 | 1.081 | ok | S_bytes scope=wire |
| x25519_lightsaber | 1.215 | 0.215 | 1.074 | 1.084 | 2.259 | 1.044 | 1.015 | ok | S_bytes scope=wire |
| saber | 0.924 | -0.076 | 0.992 | 0.829 | 2.806 | 1.043 | 1.013 | ok | S_bytes scope=wire |
| p384_saber | 6.145 | 5.145 | 4.748 | 6.587 | 2.980 | 1.071 | 1.094 | ok | S_bytes scope=wire |
| x448_saber | 2.017 | 1.017 | 1.797 | 1.931 | 2.906 | 1.052 | 1.020 | ok | S_bytes scope=wire |
| firesaber | 0.965 | -0.035 | 0.976 | 0.941 | 3.439 | 1.045 | 1.017 | ok | S_bytes scope=wire |
| p521_firesaber | 12.299 | 11.299 | 8.542 | 13.918 | 3.678 | 1.070 | 1.109 | ok | S_bytes scope=wire |
| frodo640aes | 2.363 | 1.363 | 2.199 | 2.442 | 18.324 | 1.052 | 1.378 | ok | S_bytes scope=wire |
| p256_frodo640aes | 3.561 | 2.561 | 3.156 | 3.496 | 18.442 | 1.070 | 1.533 | ok | S_bytes scope=wire |
| x25519_frodo640aes | 2.626 | 1.626 | 2.371 | 2.781 | 18.381 | 1.047 | 1.393 | ok | S_bytes scope=wire |
| frodo640shake | 4.919 | 3.919 | 4.059 | 4.961 | 18.324 | 1.061 | 1.378 | ok | S_bytes scope=wire |
| p256_frodo640shake | 6.241 | 5.241 | 5.077 | 6.612 | 18.441 | 1.080 | 1.533 | ok | S_bytes scope=wire |
| x25519_frodo640shake | 5.004 | 4.004 | 4.274 | 5.108 | 18.381 | 1.070 | 1.393 | ok | S_bytes scope=wire |
| frodo976aes | 3.708 | 2.708 | 3.177 | 3.782 | 29.151 | 1.067 | 1.735 | ok | S_bytes scope=wire |
| p384_frodo976aes | 8.869 | 7.869 | 6.787 | 9.853 | 29.326 | 1.085 | 1.904 | ok | S_bytes scope=wire |
| x448_frodo976aes | 4.648 | 3.648 | 4.005 | 4.746 | 29.252 | 1.065 | 1.753 | ok | S_bytes scope=wire |
| frodo976shake | 9.311 | 8.311 | 7.670 | 9.422 | 29.151 | 1.074 | 1.735 | ok | S_bytes scope=wire |
| p384_frodo976shake | 14.867 | 13.867 | 11.582 | 15.786 | 29.326 | 1.092 | 1.904 | ok | S_bytes scope=wire |
| x448_frodo976shake | 10.393 | 9.393 | 8.486 | 10.381 | 29.252 | 1.078 | 1.753 | ok | S_bytes scope=wire |
| frodo1344aes | 5.501 | 4.501 | 4.690 | 5.805 | 39.750 | 1.072 | 2.208 | ok | S_bytes scope=wire |
| p521_frodo1344aes | 16.526 | 15.526 | 12.237 | 18.619 | 39.989 | 1.090 | 2.309 | ok | S_bytes scope=wire |
| frodo1344shake | 15.759 | 14.759 | 12.844 | 15.942 | 39.750 | 1.076 | 2.208 | ok | S_bytes scope=wire |
| p521_frodo1344shake | 26.482 | 25.482 | 20.195 | 28.904 | 39.989 | 1.103 | 2.309 | ok | S_bytes scope=wire |


`S_time_delta` may be negative when a group is faster than the baseline. `status=not_computed` means a core ratio (`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) is missing/invalid and the note lists it; `status=large_message` marks transport extra-RTT rows (all `S_*` null, no finite slowdown ratio per assignment); `S_mem_peak_rss`/`S_mem_heap` are optional memory extras and may be null with an explanatory note (e.g. 50 ms `S_mem_heap` — heap probe runs only at 0 ms) while the row stays `ok`.

### 8.2 Scenario `rtt_50ms`

RTT: mode `netem_netns`; configured RTT 50.000 ms; measured RTT mean 50.140 ms (min 50.099, max 50.214, n=10); RTT status `ok`.

Baseline `x25519`: **ok**, 30 valid measured handshake(s), client median 52,653,441.5 ns.

**Extra-RTT / large-message:** 24 group(s) classified `large_message` at this scenario — the handshake completed but observed > threshold RTTs (large handshake flights; no HRR, one key share). Measured timings/bytes remain in the tables below; **no finite `S_*` ratios** are computed for these rows (slowdown status `large_message`, all `S_*` null). See §8.3.

#### Handshake timing

| Group | Status | Valid n | Client median (ns) | Client p95 (ns) | Client p99 (ns) | Server median (ns) | Server p95 (ns) | Server p99 (ns) | Client CPU median (ns) | Server CPU median (ns) | TCP connect median (ns) | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [x25519](raw/tls/rtt_50ms/x25519/timing.client.jsonl) | ok | 30 | 52,653,441.5 | 52,866,308.9 | 53,001,203.6 | 52,776,969 | 53,033,228.1 | 53,255,192.1 | 569,631 | 431,526.5 | 51,917,486 | — |
| [P-256](raw/tls/rtt_50ms/P-256/timing.client.jsonl) | ok | 30 | 53,120,043 | 53,512,909.6 | 53,783,854.4 | 53,247,864 | 53,903,756.4 | 54,235,106.6 | 667,634.5 | 497,689.5 | 52,146,434.5 | — |
| [bikel1](raw/tls/rtt_50ms/bikel1/timing.client.jsonl) | ok | 15 | 53,670,368 | 53,841,416.6 | 53,844,195.3 | 53,796,381 | 54,118,078.9 | 54,251,999.0 | 1,167,304 | 570,169 | 52,165,634 | — |
| [p256_bikel1](raw/tls/rtt_50ms/p256_bikel1/timing.client.jsonl) | ok | 15 | 54,633,177 | 55,024,927.8 | 55,161,044.8 | 54,798,260 | 55,418,283 | 55,619,289.4 | 1,741,986 | 945,545 | 52,147,145 | — |
| [x25519_bikel1](raw/tls/rtt_50ms/x25519_bikel1/timing.client.jsonl) | ok | 15 | 53,830,703 | 54,087,023.6 | 54,122,629.5 | 53,993,761 | 54,303,609 | 54,318,337 | 1,239,705 | 655,958 | 52,211,938 | — |
| [bikel3](raw/tls/rtt_50ms/bikel3/timing.client.jsonl) | ok | 15 | 55,025,578 | 55,461,268.1 | 55,506,704.8 | 55,112,312 | 55,556,681.1 | 55,613,939.4 | 2,244,795 | 789,077 | 52,195,157 | — |
| [p384_bikel3](raw/tls/rtt_50ms/p384_bikel3/timing.client.jsonl) | ok | 15 | 58,614,763 | 59,602,044 | 60,468,442.4 | 58,737,761 | 59,801,292.4 | 60,552,133.7 | 3,884,336 | 2,764,848 | 52,139,469 | — |
| [hqc128](raw/tls/rtt_50ms/hqc128/timing.client.jsonl) | large_message | 15 | 104,467,331 | 104,614,997 | 104,732,513 | 104,646,058 | 104,783,669.7 | 104,791,598.7 | 777,367 | 479,151 | 51,914,808 | large_message: observed_rtts=2.08 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p256_hqc128](raw/tls/rtt_50ms/p256_hqc128/timing.client.jsonl) | large_message | 15 | 105,257,634 | 105,864,088.2 | 106,326,852.0 | 105,423,275 | 106,008,611.1 | 106,475,666.2 | 1,360,240 | 915,239 | 51,900,091 | large_message: observed_rtts=2.10 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [x25519_hqc128](raw/tls/rtt_50ms/x25519_hqc128/timing.client.jsonl) | large_message | 15 | 104,776,676 | 105,227,748.6 | 105,617,044.9 | 104,968,540 | 105,377,823.4 | 105,725,016.7 | 960,679 | 562,876 | 51,961,494 | large_message: observed_rtts=2.09 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [hqc192](raw/tls/rtt_50ms/hqc192/timing.client.jsonl) | large_message | 15 | 104,745,683 | 105,169,956.5 | 105,356,876.1 | 104,868,052 | 105,168,148.6 | 105,169,230.5 | 928,901 | 560,357 | 51,979,100 | large_message: observed_rtts=2.09 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p384_hqc192](raw/tls/rtt_50ms/p384_hqc192/timing.client.jsonl) | large_message | 15 | 108,581,670 | 109,032,379.8 | 109,124,296.0 | 108,710,153 | 109,121,668.9 | 109,265,887.4 | 2,613,569 | 2,554,959 | 52,544,614 | large_message: observed_rtts=2.17 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [x448_hqc192](raw/tls/rtt_50ms/x448_hqc192/timing.client.jsonl) | large_message | 15 | 106,435,111 | 106,523,883.8 | 106,550,728.0 | 106,508,693 | 106,772,849.5 | 106,811,492.3 | 1,363,080 | 946,462 | 52,499,101 | large_message: observed_rtts=2.12 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [hqc256](raw/tls/rtt_50ms/hqc256/timing.client.jsonl) | large_message | 15 | 106,310,001 | 106,721,771.8 | 106,849,404.8 | 106,190,532 | 106,947,350.9 | 106,974,187.8 | 1,049,244 | 748,391 | 52,236,072 | large_message: observed_rtts=2.12 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p521_hqc256](raw/tls/rtt_50ms/p521_hqc256/timing.client.jsonl) | large_message | 15 | 113,145,340 | 113,781,484.4 | 113,917,798.5 | 113,412,155 | 113,978,915.1 | 114,091,411.8 | 4,259,206 | 4,798,434 | 52,221,781 | large_message: observed_rtts=2.26 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [kyber512](raw/tls/rtt_50ms/kyber512/timing.client.jsonl) | ok | 15 | 52,976,162 | 53,326,593.9 | 53,715,655.6 | 53,165,209 | 53,514,687.1 | 53,872,609.4 | 604,034 | 430,478 | 52,209,346 | — |
| [p256_kyber512](raw/tls/rtt_50ms/p256_kyber512/timing.client.jsonl) | ok | 15 | 53,718,533 | 54,123,265.1 | 54,499,617.0 | 53,961,670 | 54,356,534.7 | 54,697,747.7 | 1,074,306 | 851,091 | 52,006,209 | — |
| [x25519_kyber512](raw/tls/rtt_50ms/x25519_kyber512/timing.client.jsonl) | ok | 15 | 52,919,683 | 53,182,296.7 | 53,244,696.9 | 53,122,627 | 53,282,362.5 | 53,286,962.9 | 681,541 | 519,872 | 52,004,810 | — |
| [kyber768](raw/tls/rtt_50ms/kyber768/timing.client.jsonl) | ok | 15 | 52,688,251 | 52,950,332.9 | 53,150,013.8 | 52,864,076 | 53,108,051.5 | 53,290,715.1 | 568,659 | 434,248 | 51,941,885 | — |
| [p384_kyber768](raw/tls/rtt_50ms/p384_kyber768/timing.client.jsonl) | ok | 15 | 56,289,312 | 56,623,183.3 | 56,850,224.7 | 56,505,168 | 56,805,981.2 | 57,011,234.6 | 2,262,164 | 2,427,892 | 51,849,748 | — |
| [x448_kyber768](raw/tls/rtt_50ms/x448_kyber768/timing.client.jsonl) | ok | 15 | 53,430,642 | 54,383,807 | 54,447,451 | 53,617,222 | 54,525,809 | 54,584,043.4 | 977,862 | 794,046 | 51,906,132 | — |
| [kyber1024](raw/tls/rtt_50ms/kyber1024/timing.client.jsonl) | ok | 15 | 53,411,072 | 53,775,350 | 53,912,662 | 53,571,143 | 53,926,185.3 | 53,940,897.1 | 606,832 | 464,196 | 52,682,563 | — |
| [p521_kyber1024](raw/tls/rtt_50ms/p521_kyber1024/timing.client.jsonl) | ok | 15 | 60,921,786 | 62,155,541.9 | 63,653,638.8 | 61,082,953 | 62,213,414.4 | 63,680,198.9 | 3,865,715 | 4,527,054 | 52,673,332 | — |
| [kyber90s512](raw/tls/rtt_50ms/kyber90s512/timing.client.jsonl) | ok | 15 | 53,413,498 | 53,632,529.3 | 53,764,807.5 | 53,610,268 | 53,769,788.6 | 53,770,008.1 | 587,427 | 391,588 | 52,685,630 | — |
| [p256_kyber90s512](raw/tls/rtt_50ms/p256_kyber90s512/timing.client.jsonl) | ok | 15 | 54,303,328 | 54,617,434.8 | 54,913,611.0 | 54,469,544 | 54,830,337 | 54,994,142.6 | 1,077,391 | 839,199 | 52,454,022 | — |
| [x25519_kyber90s512](raw/tls/rtt_50ms/x25519_kyber90s512/timing.client.jsonl) | ok | 15 | 53,336,002 | 53,630,131.6 | 53,875,642.3 | 53,532,475 | 53,918,367.4 | 54,032,880.7 | 657,191 | 488,128 | 52,440,434 | — |
| [kyber90s768](raw/tls/rtt_50ms/kyber90s768/timing.client.jsonl) | ok | 15 | 53,184,805 | 53,495,818.6 | 53,645,014.9 | 53,346,076 | 53,726,306.7 | 53,726,434.9 | 567,395 | 397,444 | 52,436,240 | — |
| [p384_kyber90s768](raw/tls/rtt_50ms/p384_kyber90s768/timing.client.jsonl) | ok | 15 | 56,498,512 | 57,043,588.8 | 57,106,917.0 | 56,519,953 | 57,174,387.7 | 57,349,661.5 | 2,145,067 | 2,345,267 | 52,410,960 | — |
| [x448_kyber90s768](raw/tls/rtt_50ms/x448_kyber90s768/timing.client.jsonl) | ok | 15 | 53,505,208 | 54,299,073.7 | 54,304,880.3 | 53,652,339 | 54,404,863.1 | 54,413,351.0 | 963,492 | 783,125 | 51,980,786 | — |
| [kyber90s1024](raw/tls/rtt_50ms/kyber90s1024/timing.client.jsonl) | ok | 15 | 52,720,027 | 52,860,876.6 | 52,963,167.3 | 52,866,806 | 53,032,015.9 | 53,149,533.6 | 581,632 | 399,279 | 51,982,223 | — |
| [p521_kyber90s1024](raw/tls/rtt_50ms/p521_kyber90s1024/timing.client.jsonl) | ok | 15 | 59,941,267 | 60,489,205.7 | 60,742,056.3 | 60,080,909 | 60,759,647.5 | 60,980,463.9 | 3,845,682 | 4,588,366 | 51,530,005 | — |
| [ntru_hps2048509](raw/tls/rtt_50ms/ntru_hps2048509/timing.client.jsonl) | ok | 15 | 52,339,676 | 52,832,351.2 | 52,999,099.0 | 52,480,106 | 53,023,637.3 | 53,137,256.3 | 598,715 | 467,480 | 51,542,080 | — |
| [p256_ntru_hps2048509](raw/tls/rtt_50ms/p256_ntru_hps2048509/timing.client.jsonl) | ok | 15 | 53,368,141 | 53,648,848.2 | 53,689,041.6 | 53,526,988 | 53,753,725.6 | 53,834,445.1 | 1,079,077 | 890,359 | 51,551,768 | — |
| [x25519_ntru_hps2048509](raw/tls/rtt_50ms/x25519_ntru_hps2048509/timing.client.jsonl) | ok | 15 | 56,076,483 | 56,312,299.3 | 56,329,284.7 | 56,224,555 | 56,353,596.6 | 56,409,138.5 | 732,381 | 548,123 | 55,007,740 | — |
| [ntru_hps2048677](raw/tls/rtt_50ms/ntru_hps2048677/timing.client.jsonl) | ok | 15 | 55,943,527 | 56,320,787.9 | 56,368,468.0 | 56,153,220 | 56,399,874.1 | 56,434,766.0 | 641,388 | 480,345 | 55,062,852 | — |
| [p384_ntru_hps2048677](raw/tls/rtt_50ms/p384_ntru_hps2048677/timing.client.jsonl) | ok | 15 | 59,546,712 | 60,226,653.3 | 60,914,910.7 | 59,616,240 | 60,405,216.8 | 61,071,765.8 | 2,258,585 | 2,438,447 | 55,031,903 | — |
| [x448_ntru_hps2048677](raw/tls/rtt_50ms/x448_ntru_hps2048677/timing.client.jsonl) | ok | 15 | 53,719,681 | 54,170,480.1 | 54,188,712.0 | 53,855,433 | 54,366,922.3 | 54,372,707.7 | 1,074,126 | 844,826 | 52,012,835 | — |
| [ntru_hps4096821](raw/tls/rtt_50ms/ntru_hps4096821/timing.client.jsonl) | ok | 15 | 52,972,666 | 53,719,173.8 | 53,800,702.0 | 53,159,185 | 53,857,605.9 | 53,961,028.4 | 695,346 | 508,203 | 52,018,589 | — |
| [p521_ntru_hps4096821](raw/tls/rtt_50ms/p521_ntru_hps4096821/timing.client.jsonl) | ok | 15 | 60,511,584 | 61,904,488.4 | 61,985,334.5 | 60,688,621 | 62,188,085.3 | 62,210,418.7 | 3,990,015 | 4,691,346 | 52,009,649 | — |
| [ntru_hps40961229](raw/tls/rtt_50ms/ntru_hps40961229/timing.client.jsonl) | ok | 15 | 55,951,732 | 56,678,700.3 | 57,301,336.9 | 56,081,888 | 56,977,963.8 | 57,508,236.8 | 2,275,700 | 2,021,056 | 51,837,621 | — |
| [p521_ntru_hps40961229](raw/tls/rtt_50ms/p521_ntru_hps40961229/timing.client.jsonl) | ok | 15 | 63,764,539 | 64,546,755 | 64,625,765.4 | 63,902,878 | 64,736,169.6 | 64,920,141.9 | 5,625,924 | 6,310,478 | 51,856,188 | — |
| [ntru_hrss701](raw/tls/rtt_50ms/ntru_hrss701/timing.client.jsonl) | ok | 15 | 52,824,289 | 53,383,081 | 53,478,387.4 | 52,965,662 | 53,334,162.1 | 53,418,429.2 | 696,225 | 500,696 | 51,859,337 | — |
| [p384_ntru_hrss701](raw/tls/rtt_50ms/p384_ntru_hrss701/timing.client.jsonl) | ok | 15 | 54,936,352 | 56,149,618.4 | 57,247,732.5 | 55,077,111 | 56,284,511.8 | 57,368,300.0 | 2,262,404 | 2,600,403 | 50,324,307 | — |
| [x448_ntru_hrss701](raw/tls/rtt_50ms/x448_ntru_hrss701/timing.client.jsonl) | ok | 15 | 51,932,994 | 52,470,737.3 | 52,504,377.1 | 52,067,521 | 52,583,357.6 | 52,587,754.7 | 1,055,709 | 893,283 | 50,304,193 | — |
| [ntru_hrss1373](raw/tls/rtt_50ms/ntru_hrss1373/timing.client.jsonl) | ok | 15 | 57,015,648 | 58,691,394.2 | 58,695,518.0 | 57,156,361 | 58,825,281.4 | 58,858,359.5 | 2,776,403 | 2,660,116 | 51,965,694 | — |
| [p521_ntru_hrss1373](raw/tls/rtt_50ms/p521_ntru_hrss1373/timing.client.jsonl) | ok | 15 | 65,601,640 | 67,062,695.6 | 68,266,416.7 | 65,707,302 | 67,181,470.6 | 68,334,623.7 | 6,210,114 | 6,866,174 | 52,608,716 | — |
| [ntrulpr653](raw/tls/rtt_50ms/ntrulpr653/timing.client.jsonl) | ok | 15 | 53,399,022 | 53,490,004 | 53,490,732 | 53,550,314 | 53,663,905.8 | 53,696,926.8 | 596,668 | 432,013 | 52,636,103 | — |
| [p256_ntrulpr653](raw/tls/rtt_50ms/p256_ntrulpr653/timing.client.jsonl) | ok | 15 | 54,387,184 | 54,989,041.7 | 55,190,411.5 | 54,503,270 | 55,137,960.6 | 55,260,405.7 | 1,134,807 | 846,355 | 52,626,578 | — |
| [x25519_ntrulpr653](raw/tls/rtt_50ms/x25519_ntrulpr653/timing.client.jsonl) | ok | 15 | 56,720,385 | 56,989,875 | 57,132,966.2 | 56,836,650 | 57,126,395.3 | 57,205,238.3 | 690,094 | 535,068 | 55,703,975 | — |
| [ntrulpr761](raw/tls/rtt_50ms/ntrulpr761/timing.client.jsonl) | ok | 15 | 56,538,183 | 56,785,712.2 | 56,905,067.2 | 56,597,976 | 57,062,451.4 | 57,103,789.5 | 644,907 | 460,397 | 55,700,309 | — |
| [p256_ntrulpr761](raw/tls/rtt_50ms/p256_ntrulpr761/timing.client.jsonl) | ok | 15 | 53,789,146 | 54,100,633.8 | 54,305,815.6 | 53,916,755 | 54,257,306.6 | 54,409,101.3 | 1,123,320 | 881,497 | 52,051,143 | — |
| [x25519_ntrulpr761](raw/tls/rtt_50ms/x25519_ntrulpr761/timing.client.jsonl) | ok | 15 | 52,909,238 | 53,400,571.2 | 53,423,018.2 | 53,061,595 | 53,584,459.1 | 53,584,687.0 | 680,534 | 532,847 | 51,949,087 | — |
| [ntrulpr857](raw/tls/rtt_50ms/ntrulpr857/timing.client.jsonl) | ok | 15 | 52,791,785 | 53,041,053.6 | 53,063,493.9 | 52,999,520 | 53,229,714.7 | 53,309,894.9 | 607,027 | 454,565 | 51,965,103 | — |
| [p384_ntrulpr857](raw/tls/rtt_50ms/p384_ntrulpr857/timing.client.jsonl) | ok | 15 | 56,585,452 | 57,862,139.5 | 58,085,520.7 | 56,699,642 | 57,980,981.6 | 58,251,087.5 | 2,313,936 | 2,537,706 | 51,977,718 | — |
| [x448_ntrulpr857](raw/tls/rtt_50ms/x448_ntrulpr857/timing.client.jsonl) | ok | 15 | 52,308,246 | 52,659,887.2 | 52,876,424.6 | 52,476,767 | 52,975,715.7 | 52,977,299.9 | 956,846 | 857,319 | 50,739,428 | — |
| [ntrulpr1277](raw/tls/rtt_50ms/ntrulpr1277/timing.client.jsonl) | ok | 15 | 51,733,652 | 51,951,010.7 | 52,071,768.5 | 51,929,812 | 52,106,594 | 52,159,474.8 | 740,919 | 499,356 | 50,724,206 | — |
| [p521_ntrulpr1277](raw/tls/rtt_50ms/p521_ntrulpr1277/timing.client.jsonl) | ok | 15 | 60,008,945 | 60,644,030.1 | 60,671,821.2 | 60,136,775 | 60,843,867 | 60,910,070.2 | 3,831,448 | 4,556,299 | 51,937,657 | — |
| [sntrup653](raw/tls/rtt_50ms/sntrup653/timing.client.jsonl) | ok | 15 | 53,880,907 | 53,998,177.1 | 54,007,555.4 | 54,057,790 | 54,166,470.3 | 54,230,434.1 | 743,922 | 557,052 | 52,777,844 | — |
| [p256_sntrup653](raw/tls/rtt_50ms/p256_sntrup653/timing.client.jsonl) | ok | 15 | 54,858,497 | 55,285,726.1 | 55,553,650.8 | 54,983,380 | 55,503,573.9 | 55,657,945.2 | 1,282,658 | 1,001,756 | 52,730,028 | — |
| [x25519_sntrup653](raw/tls/rtt_50ms/x25519_sntrup653/timing.client.jsonl) | ok | 15 | 54,085,341 | 56,166,975.8 | 56,179,568.0 | 54,204,384 | 56,272,273.1 | 56,315,873.0 | 826,933 | 614,760 | 52,771,202 | — |
| [sntrup761](raw/tls/rtt_50ms/sntrup761/timing.client.jsonl) | ok | 15 | 56,084,391 | 56,306,494.5 | 56,317,260.5 | 56,229,573 | 56,510,710.8 | 56,630,347.0 | 750,592 | 572,805 | 54,931,375 | — |
| [p256_sntrup761](raw/tls/rtt_50ms/p256_sntrup761/timing.client.jsonl) | ok | 15 | 56,878,897 | 58,047,339.9 | 58,858,708.8 | 55,498,375 | 57,656,489.1 | 57,744,026.6 | 1,317,589 | 1,008,089 | 54,345,367 | — |
| [x25519_sntrup761](raw/tls/rtt_50ms/x25519_sntrup761/timing.client.jsonl) | ok | 15 | 53,310,258 | 53,578,601.6 | 53,934,292.3 | 53,473,859 | 53,720,275.1 | 53,792,642.2 | 857,455 | 681,497 | 51,970,538 | — |
| [sntrup857](raw/tls/rtt_50ms/sntrup857/timing.client.jsonl) | ok | 15 | 53,189,096 | 53,404,492.9 | 53,471,705.8 | 53,304,415 | 53,678,383.4 | 53,836,408.7 | 798,762 | 635,955 | 51,923,469 | — |
| [p384_sntrup857](raw/tls/rtt_50ms/p384_sntrup857/timing.client.jsonl) | ok | 15 | 56,770,316 | 57,989,968.4 | 59,291,312.1 | 56,876,861 | 58,199,757.5 | 59,439,426.7 | 2,408,631 | 2,511,372 | 51,983,774 | — |
| [x448_sntrup857](raw/tls/rtt_50ms/x448_sntrup857/timing.client.jsonl) | ok | 15 | 52,653,729 | 54,140,537.6 | 54,287,678.7 | 52,924,422 | 54,617,737 | 54,859,550.6 | 1,176,275 | 976,518 | 50,737,320 | — |
| [sntrup1277](raw/tls/rtt_50ms/sntrup1277/timing.client.jsonl) | ok | 15 | 52,434,414 | 52,827,237.1 | 52,935,147.4 | 52,601,997 | 53,315,537.8 | 53,619,100.4 | 1,071,757 | 901,859 | 50,694,146 | — |
| [p521_sntrup1277](raw/tls/rtt_50ms/p521_sntrup1277/timing.client.jsonl) | ok | 15 | 60,134,507 | 61,319,800.2 | 61,458,396.8 | 60,249,969 | 61,443,200.8 | 61,680,745.0 | 4,366,013 | 4,981,410 | 50,689,408 | — |
| [lightsaber](raw/tls/rtt_50ms/lightsaber/timing.client.jsonl) | ok | 15 | 53,575,936 | 54,285,387.8 | 54,360,532.0 | 53,725,764 | 54,402,897.6 | 54,460,309.9 | 560,043 | 426,417 | 52,751,171 | — |
| [p256_lightsaber](raw/tls/rtt_50ms/p256_lightsaber/timing.client.jsonl) | ok | 15 | 54,590,163 | 54,935,710.6 | 54,983,205.3 | 54,753,751 | 55,165,916.6 | 55,171,635.3 | 1,194,350 | 877,552 | 52,779,714 | — |
| [x25519_lightsaber](raw/tls/rtt_50ms/x25519_lightsaber/timing.client.jsonl) | ok | 15 | 53,786,054 | 54,069,200 | 54,180,292.8 | 53,900,126 | 54,350,628.2 | 54,411,670.4 | 688,662 | 539,869 | 52,801,040 | — |
| [saber](raw/tls/rtt_50ms/saber/timing.client.jsonl) | ok | 15 | 55,922,706 | 56,157,638 | 56,177,081.2 | 56,119,658 | 56,253,573.1 | 56,278,334.6 | 613,611 | 422,379 | 55,157,440 | — |
| [p384_saber](raw/tls/rtt_50ms/p384_saber/timing.client.jsonl) | ok | 15 | 59,451,915 | 59,770,224 | 59,787,197.6 | 59,560,380 | 59,979,135.7 | 60,010,859.1 | 2,226,989 | 2,372,229 | 55,164,073 | — |
| [x448_saber](raw/tls/rtt_50ms/x448_saber/timing.client.jsonl) | ok | 15 | 53,541,467 | 54,032,524 | 54,078,169.6 | 53,696,231 | 54,252,138.5 | 54,332,490.1 | 965,755 | 806,491 | 52,011,655 | — |
| [firesaber](raw/tls/rtt_50ms/firesaber/timing.client.jsonl) | ok | 15 | 52,829,202 | 53,049,575.6 | 53,162,450.3 | 52,954,618 | 53,161,219 | 53,266,275 | 622,056 | 481,751 | 51,970,621 | — |
| [p521_firesaber](raw/tls/rtt_50ms/p521_firesaber/timing.client.jsonl) | ok | 15 | 60,021,933 | 61,091,821.3 | 61,225,667.5 | 60,317,292 | 61,223,308.3 | 61,335,376.1 | 3,754,364 | 4,520,291 | 52,014,331 | — |
| [frodo640aes](raw/tls/rtt_50ms/frodo640aes/timing.client.jsonl) | large_message | 15 | 103,302,238 | 105,301,070.1 | 105,321,508.4 | 103,512,739 | 105,458,149.4 | 105,528,405.9 | 1,218,826 | 902,873 | 50,938,596 | large_message: observed_rtts=2.06 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p256_frodo640aes](raw/tls/rtt_50ms/p256_frodo640aes/timing.client.jsonl) | large_message | 15 | 103,919,055 | 104,202,932.4 | 104,348,660.1 | 104,089,928 | 104,426,212.4 | 104,504,734.5 | 1,711,195 | 1,443,165 | 50,913,653 | large_message: observed_rtts=2.07 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [x25519_frodo640aes](raw/tls/rtt_50ms/x25519_frodo640aes/timing.client.jsonl) | large_message | 15 | 105,564,634 | 105,770,718.2 | 105,878,778.0 | 105,658,013 | 105,880,139.8 | 105,910,786.4 | 1,290,551 | 1,031,452 | 51,998,235 | large_message: observed_rtts=2.11 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [frodo640shake](raw/tls/rtt_50ms/frodo640shake/timing.client.jsonl) | large_message | 15 | 106,650,602 | 107,294,509.2 | 107,924,046.6 | 106,774,376 | 107,499,709.1 | 108,040,292.2 | 2,038,801 | 1,775,859 | 51,996,334 | large_message: observed_rtts=2.13 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p256_frodo640shake](raw/tls/rtt_50ms/p256_frodo640shake/timing.client.jsonl) | large_message | 15 | 111,454,677 | 112,638,677.5 | 113,810,945.1 | 111,584,974 | 112,688,143.8 | 113,921,614.4 | 2,592,990 | 2,215,332 | 54,024,635 | large_message: observed_rtts=2.22 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [x25519_frodo640shake](raw/tls/rtt_50ms/x25519_frodo640shake/timing.client.jsonl) | large_message | 15 | 110,893,540 | 111,423,250.5 | 111,857,096.5 | 110,997,092 | 111,537,904.5 | 111,979,321.7 | 2,235,450 | 1,916,869 | 54,090,745 | large_message: observed_rtts=2.21 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [frodo976aes](raw/tls/rtt_50ms/frodo976aes/timing.client.jsonl) | large_message | 15 | 158,530,505 | 158,843,600.7 | 158,881,008.1 | 158,725,957 | 158,952,283.1 | 159,003,963.8 | 1,542,726 | 1,461,384 | 51,997,989 | large_message: observed_rtts=3.16 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p384_frodo976aes](raw/tls/rtt_50ms/p384_frodo976aes/timing.client.jsonl) | large_message | 15 | 162,100,709 | 162,789,144 | 163,052,310.4 | 162,249,096 | 162,963,171.4 | 163,188,155.9 | 3,091,854 | 3,366,740 | 52,071,271 | large_message: observed_rtts=3.23 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [x448_frodo976aes](raw/tls/rtt_50ms/x448_frodo976aes/timing.client.jsonl) | large_message | 15 | 158,867,268 | 159,626,527.5 | 159,861,080.7 | 158,995,446 | 159,790,983.5 | 160,036,641.5 | 1,900,630 | 1,757,271 | 51,899,941 | large_message: observed_rtts=3.17 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [frodo976shake](raw/tls/rtt_50ms/frodo976shake/timing.client.jsonl) | large_message | 15 | 162,225,480 | 162,678,443.3 | 162,737,518.3 | 162,319,126 | 162,890,035 | 162,920,879.8 | 3,479,718 | 3,396,686 | 51,935,743 | large_message: observed_rtts=3.24 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p384_frodo976shake](raw/tls/rtt_50ms/p384_frodo976shake/timing.client.jsonl) | large_message | 15 | 165,708,986 | 166,110,940.9 | 166,217,297.8 | 165,909,098 | 166,377,804.3 | 166,583,817.7 | 4,996,005 | 5,210,170 | 52,004,916 | large_message: observed_rtts=3.30 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [x448_frodo976shake](raw/tls/rtt_50ms/x448_frodo976shake/timing.client.jsonl) | large_message | 15 | 163,380,541 | 164,009,238 | 164,335,925.2 | 163,492,163 | 164,184,824.8 | 164,583,161.8 | 3,937,437 | 3,713,695 | 52,051,176 | large_message: observed_rtts=3.26 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [frodo1344aes](raw/tls/rtt_50ms/frodo1344aes/timing.client.jsonl) | large_message | 15 | 160,025,327 | 160,221,256.3 | 160,409,534.5 | 160,250,690 | 160,381,045.3 | 160,523,022.7 | 2,209,984 | 2,169,777 | 52,043,368 | large_message: observed_rtts=3.19 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p521_frodo1344aes](raw/tls/rtt_50ms/p521_frodo1344aes/timing.client.jsonl) | large_message | 15 | 167,821,475 | 168,755,161.7 | 168,876,283.5 | 167,788,907 | 168,935,503.8 | 169,125,179.2 | 5,543,976 | 6,278,919 | 52,164,826 | large_message: observed_rtts=3.35 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [frodo1344shake](raw/tls/rtt_50ms/frodo1344shake/timing.client.jsonl) | large_message | 15 | 167,673,918 | 168,156,613.6 | 168,180,437.1 | 167,871,741 | 168,302,580.5 | 168,322,978.5 | 5,865,291 | 5,708,456 | 52,178,692 | large_message: observed_rtts=3.34 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| [p521_frodo1344shake](raw/tls/rtt_50ms/p521_frodo1344shake/timing.client.jsonl) | large_message | 15 | 174,882,436 | 176,208,666.4 | 176,263,914.9 | 174,996,838 | 176,407,881.1 | 176,408,176.2 | 8,914,497 | 9,737,482 | 52,189,585 | large_message: observed_rtts=3.49 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |


#### Bytes and errors

**Bytes** (from valid measured handshakes; scopes are never mixed):

| Group | Bytes scope | Wire bytes median (B) | Handshake message bytes median (B) | ClientHello bytes median (B) | Wire n | Message n |
| --- | --- | --- | --- | --- | --- | --- |
| [x25519](raw/tls/rtt_50ms/x25519/timing.client.jsonl) | wire | 1,112 | 980 | 166 | 30 | 30 |
| [P-256](raw/tls/rtt_50ms/P-256/timing.client.jsonl) | wire | 1,178 | 1,046 | 199 | 30 | 30 |
| [bikel1](raw/tls/rtt_50ms/bikel1/timing.client.jsonl) | wire | 4,154 | 4,022 | 1,667 | 15 | 15 |
| [p256_bikel1](raw/tls/rtt_50ms/p256_bikel1/timing.client.jsonl) | wire | 4,284 | 4,152 | 1,732 | 15 | 15 |
| [x25519_bikel1](raw/tls/rtt_50ms/x25519_bikel1/timing.client.jsonl) | wire | 4,218 | 4,086 | 1,699 | 15 | 15 |
| [bikel3](raw/tls/rtt_50ms/bikel3/timing.client.jsonl) | wire | 7,238 | 7,106 | 3,209 | 15 | 15 |
| [p384_bikel3](raw/tls/rtt_50ms/p384_bikel3/timing.client.jsonl) | wire | 7,432 | 7,300 | 3,306 | 15 | 15 |
| [hqc128](raw/tls/rtt_50ms/hqc128/timing.client.jsonl) | wire | 7,770 | 7,638 | 2,375 | 15 | 15 |
| [p256_hqc128](raw/tls/rtt_50ms/p256_hqc128/timing.client.jsonl) | wire | 7,900 | 7,768 | 2,440 | 15 | 15 |
| [x25519_hqc128](raw/tls/rtt_50ms/x25519_hqc128/timing.client.jsonl) | wire | 7,834 | 7,702 | 2,407 | 15 | 15 |
| [hqc192](raw/tls/rtt_50ms/hqc192/timing.client.jsonl) | wire | 14,588 | 14,456 | 4,648 | 15 | 15 |
| [p384_hqc192](raw/tls/rtt_50ms/p384_hqc192/timing.client.jsonl) | wire | 14,782 | 14,650 | 4,745 | 15 | 15 |
| [x448_hqc192](raw/tls/rtt_50ms/x448_hqc192/timing.client.jsonl) | wire | 14,700 | 14,568 | 4,704 | 15 | 15 |
| [hqc256](raw/tls/rtt_50ms/hqc256/timing.client.jsonl) | wire | 22,754 | 22,622 | 7,371 | 15 | 15 |
| [p521_hqc256](raw/tls/rtt_50ms/p521_hqc256/timing.client.jsonl) | wire | 23,020 | 22,888 | 7,504 | 15 | 15 |
| [kyber512](raw/tls/rtt_50ms/kyber512/timing.client.jsonl) | wire | 2,608 | 2,476 | 926 | 15 | 15 |
| [p256_kyber512](raw/tls/rtt_50ms/p256_kyber512/timing.client.jsonl) | wire | 2,738 | 2,606 | 991 | 15 | 15 |
| [x25519_kyber512](raw/tls/rtt_50ms/x25519_kyber512/timing.client.jsonl) | wire | 2,672 | 2,540 | 958 | 15 | 15 |
| [kyber768](raw/tls/rtt_50ms/kyber768/timing.client.jsonl) | wire | 3,313 | 3,181 | 1,310 | 15 | 15 |
| [p384_kyber768](raw/tls/rtt_50ms/p384_kyber768/timing.client.jsonl) | wire | 3,506 | 3,374 | 1,407 | 15 | 15 |
| [x448_kyber768](raw/tls/rtt_50ms/x448_kyber768/timing.client.jsonl) | wire | 3,423 | 3,291 | 1,366 | 15 | 15 |
| [kyber1024](raw/tls/rtt_50ms/kyber1024/timing.client.jsonl) | wire | 4,176 | 4,044 | 1,694 | 15 | 15 |
| [p521_kyber1024](raw/tls/rtt_50ms/p521_kyber1024/timing.client.jsonl) | wire | 4,442 | 4,310 | 1,827 | 15 | 15 |
| [kyber90s512](raw/tls/rtt_50ms/kyber90s512/timing.client.jsonl) | wire | 2,608 | 2,476 | 926 | 15 | 15 |
| [p256_kyber90s512](raw/tls/rtt_50ms/p256_kyber90s512/timing.client.jsonl) | wire | 2,738 | 2,606 | 991 | 15 | 15 |
| [x25519_kyber90s512](raw/tls/rtt_50ms/x25519_kyber90s512/timing.client.jsonl) | wire | 2,672 | 2,540 | 958 | 15 | 15 |
| [kyber90s768](raw/tls/rtt_50ms/kyber90s768/timing.client.jsonl) | wire | 3,312 | 3,180 | 1,310 | 15 | 15 |
| [p384_kyber90s768](raw/tls/rtt_50ms/p384_kyber90s768/timing.client.jsonl) | wire | 3,506 | 3,374 | 1,407 | 15 | 15 |
| [x448_kyber90s768](raw/tls/rtt_50ms/x448_kyber90s768/timing.client.jsonl) | wire | 3,424 | 3,292 | 1,366 | 15 | 15 |
| [kyber90s1024](raw/tls/rtt_50ms/kyber90s1024/timing.client.jsonl) | wire | 4,176 | 4,044 | 1,694 | 15 | 15 |
| [p521_kyber90s1024](raw/tls/rtt_50ms/p521_kyber90s1024/timing.client.jsonl) | wire | 4,442 | 4,310 | 1,827 | 15 | 15 |
| [ntru_hps2048509](raw/tls/rtt_50ms/ntru_hps2048509/timing.client.jsonl) | wire | 2,438 | 2,306 | 825 | 15 | 15 |
| [p256_ntru_hps2048509](raw/tls/rtt_50ms/p256_ntru_hps2048509/timing.client.jsonl) | wire | 2,568 | 2,436 | 890 | 15 | 15 |
| [x25519_ntru_hps2048509](raw/tls/rtt_50ms/x25519_ntru_hps2048509/timing.client.jsonl) | wire | 2,502 | 2,370 | 857 | 15 | 15 |
| [ntru_hps2048677](raw/tls/rtt_50ms/ntru_hps2048677/timing.client.jsonl) | wire | 2,899 | 2,767 | 1,056 | 15 | 15 |
| [p384_ntru_hps2048677](raw/tls/rtt_50ms/p384_ntru_hps2048677/timing.client.jsonl) | wire | 3,094 | 2,962 | 1,153 | 15 | 15 |
| [x448_ntru_hps2048677](raw/tls/rtt_50ms/x448_ntru_hps2048677/timing.client.jsonl) | wire | 3,012 | 2,880 | 1,112 | 15 | 15 |
| [ntru_hps4096821](raw/tls/rtt_50ms/ntru_hps4096821/timing.client.jsonl) | wire | 3,500 | 3,368 | 1,356 | 15 | 15 |
| [p521_ntru_hps4096821](raw/tls/rtt_50ms/p521_ntru_hps4096821/timing.client.jsonl) | wire | 3,766 | 3,634 | 1,489 | 15 | 15 |
| [ntru_hps40961229](raw/tls/rtt_50ms/ntru_hps40961229/timing.client.jsonl) | wire | 4,724 | 4,592 | 1,968 | 15 | 15 |
| [p521_ntru_hps40961229](raw/tls/rtt_50ms/p521_ntru_hps40961229/timing.client.jsonl) | wire | 4,990 | 4,858 | 2,101 | 15 | 15 |
| [ntru_hrss701](raw/tls/rtt_50ms/ntru_hrss701/timing.client.jsonl) | wire | 3,315 | 3,183 | 1,264 | 15 | 15 |
| [p384_ntru_hrss701](raw/tls/rtt_50ms/p384_ntru_hrss701/timing.client.jsonl) | wire | 3,510 | 3,378 | 1,361 | 15 | 15 |
| [x448_ntru_hrss701](raw/tls/rtt_50ms/x448_ntru_hrss701/timing.client.jsonl) | wire | 3,428 | 3,296 | 1,320 | 15 | 15 |
| [ntru_hrss1373](raw/tls/rtt_50ms/ntru_hrss1373/timing.client.jsonl) | wire | 5,842 | 5,710 | 2,527 | 15 | 15 |
| [p521_ntru_hrss1373](raw/tls/rtt_50ms/p521_ntru_hrss1373/timing.client.jsonl) | wire | 6,108 | 5,976 | 2,660 | 15 | 15 |
| [ntrulpr653](raw/tls/rtt_50ms/ntrulpr653/timing.client.jsonl) | wire | 2,962 | 2,830 | 1,023 | 15 | 15 |
| [p256_ntrulpr653](raw/tls/rtt_50ms/p256_ntrulpr653/timing.client.jsonl) | wire | 3,092 | 2,960 | 1,088 | 15 | 15 |
| [x25519_ntrulpr653](raw/tls/rtt_50ms/x25519_ntrulpr653/timing.client.jsonl) | wire | 3,027 | 2,895 | 1,055 | 15 | 15 |
| [ntrulpr761](raw/tls/rtt_50ms/ntrulpr761/timing.client.jsonl) | wire | 3,246 | 3,114 | 1,165 | 15 | 15 |
| [p256_ntrulpr761](raw/tls/rtt_50ms/p256_ntrulpr761/timing.client.jsonl) | wire | 3,376 | 3,244 | 1,230 | 15 | 15 |
| [x25519_ntrulpr761](raw/tls/rtt_50ms/x25519_ntrulpr761/timing.client.jsonl) | wire | 3,310 | 3,178 | 1,197 | 15 | 15 |
| [ntrulpr857](raw/tls/rtt_50ms/ntrulpr857/timing.client.jsonl) | wire | 3,536 | 3,404 | 1,310 | 15 | 15 |
| [p384_ntrulpr857](raw/tls/rtt_50ms/p384_ntrulpr857/timing.client.jsonl) | wire | 3,730 | 3,598 | 1,407 | 15 | 15 |
| [x448_ntrulpr857](raw/tls/rtt_50ms/x448_ntrulpr857/timing.client.jsonl) | wire | 3,648 | 3,516 | 1,366 | 15 | 15 |
| [ntrulpr1277](raw/tls/rtt_50ms/ntrulpr1277/timing.client.jsonl) | wire | 4,862 | 4,730 | 1,973 | 15 | 15 |
| [p521_ntrulpr1277](raw/tls/rtt_50ms/p521_ntrulpr1277/timing.client.jsonl) | wire | 5,128 | 4,996 | 2,106 | 15 | 15 |
| [sntrup653](raw/tls/rtt_50ms/sntrup653/timing.client.jsonl) | wire | 2,931 | 2,799 | 1,120 | 15 | 15 |
| [p256_sntrup653](raw/tls/rtt_50ms/p256_sntrup653/timing.client.jsonl) | wire | 3,061 | 2,929 | 1,185 | 15 | 15 |
| [x25519_sntrup653](raw/tls/rtt_50ms/x25519_sntrup653/timing.client.jsonl) | wire | 2,995 | 2,863 | 1,152 | 15 | 15 |
| [sntrup761](raw/tls/rtt_50ms/sntrup761/timing.client.jsonl) | wire | 3,237 | 3,105 | 1,284 | 15 | 15 |
| [p256_sntrup761](raw/tls/rtt_50ms/p256_sntrup761/timing.client.jsonl) | wire | 3,367 | 3,235 | 1,349 | 15 | 15 |
| [x25519_sntrup761](raw/tls/rtt_50ms/x25519_sntrup761/timing.client.jsonl) | wire | 3,301 | 3,169 | 1,316 | 15 | 15 |
| [sntrup857](raw/tls/rtt_50ms/sntrup857/timing.client.jsonl) | wire | 3,546 | 3,414 | 1,448 | 15 | 15 |
| [p384_sntrup857](raw/tls/rtt_50ms/p384_sntrup857/timing.client.jsonl) | wire | 3,740 | 3,608 | 1,545 | 15 | 15 |
| [x448_sntrup857](raw/tls/rtt_50ms/x448_sntrup857/timing.client.jsonl) | wire | 3,658 | 3,526 | 1,504 | 15 | 15 |
| [sntrup1277](raw/tls/rtt_50ms/sntrup1277/timing.client.jsonl) | wire | 4,954 | 4,822 | 2,193 | 15 | 15 |
| [p521_sntrup1277](raw/tls/rtt_50ms/p521_sntrup1277/timing.client.jsonl) | wire | 5,220 | 5,088 | 2,326 | 15 | 15 |
| [lightsaber](raw/tls/rtt_50ms/lightsaber/timing.client.jsonl) | wire | 2,448 | 2,316 | 798 | 15 | 15 |
| [p256_lightsaber](raw/tls/rtt_50ms/p256_lightsaber/timing.client.jsonl) | wire | 2,578 | 2,446 | 863 | 15 | 15 |
| [x25519_lightsaber](raw/tls/rtt_50ms/x25519_lightsaber/timing.client.jsonl) | wire | 2,512 | 2,380 | 830 | 15 | 15 |
| [saber](raw/tls/rtt_50ms/saber/timing.client.jsonl) | wire | 3,120 | 2,988 | 1,118 | 15 | 15 |
| [p384_saber](raw/tls/rtt_50ms/p384_saber/timing.client.jsonl) | wire | 3,314 | 3,182 | 1,215 | 15 | 15 |
| [x448_saber](raw/tls/rtt_50ms/x448_saber/timing.client.jsonl) | wire | 3,232 | 3,100 | 1,174 | 15 | 15 |
| [firesaber](raw/tls/rtt_50ms/firesaber/timing.client.jsonl) | wire | 3,824 | 3,692 | 1,438 | 15 | 15 |
| [p521_firesaber](raw/tls/rtt_50ms/p521_firesaber/timing.client.jsonl) | wire | 4,090 | 3,958 | 1,571 | 15 | 15 |
| [frodo640aes](raw/tls/rtt_50ms/frodo640aes/timing.client.jsonl) | wire | 20,376 | 20,244 | 9,742 | 15 | 15 |
| [p256_frodo640aes](raw/tls/rtt_50ms/p256_frodo640aes/timing.client.jsonl) | wire | 20,506 | 20,374 | 9,807 | 15 | 15 |
| [x25519_frodo640aes](raw/tls/rtt_50ms/x25519_frodo640aes/timing.client.jsonl) | wire | 20,440 | 20,308 | 9,774 | 15 | 15 |
| [frodo640shake](raw/tls/rtt_50ms/frodo640shake/timing.client.jsonl) | wire | 20,376 | 20,244 | 9,742 | 15 | 15 |
| [p256_frodo640shake](raw/tls/rtt_50ms/p256_frodo640shake/timing.client.jsonl) | wire | 20,506 | 20,374 | 9,807 | 15 | 15 |
| [x25519_frodo640shake](raw/tls/rtt_50ms/x25519_frodo640shake/timing.client.jsonl) | wire | 20,440 | 20,308 | 9,774 | 15 | 15 |
| [frodo976aes](raw/tls/rtt_50ms/frodo976aes/timing.client.jsonl) | wire | 32,416 | 32,284 | 15,758 | 15 | 15 |
| [p384_frodo976aes](raw/tls/rtt_50ms/p384_frodo976aes/timing.client.jsonl) | wire | 32,610 | 32,478 | 15,855 | 15 | 15 |
| [x448_frodo976aes](raw/tls/rtt_50ms/x448_frodo976aes/timing.client.jsonl) | wire | 32,528 | 32,396 | 15,814 | 15 | 15 |
| [frodo976shake](raw/tls/rtt_50ms/frodo976shake/timing.client.jsonl) | wire | 32,416 | 32,284 | 15,758 | 15 | 15 |
| [p384_frodo976shake](raw/tls/rtt_50ms/p384_frodo976shake/timing.client.jsonl) | wire | 32,610 | 32,478 | 15,855 | 15 | 15 |
| [x448_frodo976shake](raw/tls/rtt_50ms/x448_frodo976shake/timing.client.jsonl) | wire | 32,528 | 32,396 | 15,814 | 15 | 15 |
| [frodo1344aes](raw/tls/rtt_50ms/frodo1344aes/timing.client.jsonl) | wire | 44,202 | 44,060 | 21,646 | 15 | 15 |
| [p521_frodo1344aes](raw/tls/rtt_50ms/p521_frodo1344aes/timing.client.jsonl) | wire | 44,468 | 44,326 | 21,779 | 15 | 15 |
| [frodo1344shake](raw/tls/rtt_50ms/frodo1344shake/timing.client.jsonl) | wire | 44,202 | 44,060 | 21,646 | 15 | 15 |
| [p521_frodo1344shake](raw/tls/rtt_50ms/p521_frodo1344shake/timing.client.jsonl) | wire | 44,468 | 44,326 | 21,779 | 15 | 15 |


**Attempt accounting** (error buckets are mutually exclusive per `connection_index`):

| Group | Client records | Server records | Warmup attempts | Valid measured | Errors total | failed | hrr | resumed | wrong group | wrong version | timeout | other | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | 33 | 33 | 3 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| P-256 | 33 | 33 | 3 | 30 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| bikel1 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_bikel1 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_bikel1 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| bikel3 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_bikel3 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| hqc128 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_hqc128 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_hqc128 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| hqc192 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_hqc192 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_hqc192 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| hqc256 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_hqc256 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_kyber512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_kyber512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_kyber768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_kyber768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_kyber1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber90s512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_kyber90s512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_kyber90s512 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber90s768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_kyber90s768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_kyber90s768 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| kyber90s1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_kyber90s1024 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps2048509 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_ntru_hps2048509 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_ntru_hps2048509 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps2048677 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_ntru_hps2048677 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_ntru_hps2048677 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps4096821 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntru_hps4096821 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hps40961229 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntru_hps40961229 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hrss701 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_ntru_hrss701 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_ntru_hrss701 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntru_hrss1373 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntru_hrss1373 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_ntrulpr653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_ntrulpr653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_ntrulpr761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_ntrulpr761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_ntrulpr857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_ntrulpr857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| ntrulpr1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_ntrulpr1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_sntrup653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_sntrup653 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_sntrup761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_sntrup761 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_sntrup857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_sntrup857 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| sntrup1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_sntrup1277 | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| lightsaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_lightsaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_lightsaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| saber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_saber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_saber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| firesaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_firesaber | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo640aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_frodo640aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_frodo640aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo640shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p256_frodo640shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x25519_frodo640shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo976aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_frodo976aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_frodo976aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo976shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p384_frodo976shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| x448_frodo976shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo1344aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_frodo1344aes | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| frodo1344shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| p521_frodo1344shake | 17 | 17 | 2 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |


#### Slowdowns

| Group | S_time | S_time_delta | S_cpu_client | S_cpu_server | S_bytes | S_mem_peak_rss | S_mem_heap | Status | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | — | ok | baseline reference (self-ratio); S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| P-256 | 1.009 | 0.009 | 1.172 | 1.153 | 1.059 | 1.000 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| bikel1 | 1.019 | 0.019 | 2.049 | 1.321 | 3.736 | 1.044 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_bikel1 | 1.038 | 0.038 | 3.058 | 2.191 | 3.853 | 1.060 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_bikel1 | 1.022 | 0.022 | 2.176 | 1.520 | 3.793 | 1.037 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| bikel3 | 1.045 | 0.045 | 3.941 | 1.829 | 6.509 | 1.043 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_bikel3 | 1.113 | 0.113 | 6.819 | 6.407 | 6.683 | 1.067 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| hqc128 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.08 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p256_hqc128 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.10 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| x25519_hqc128 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.09 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| hqc192 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.09 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p384_hqc192 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.17 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| x448_hqc192 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.12 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| hqc256 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.12 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p521_hqc256 | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.26 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| kyber512 | 1.006 | 0.006 | 1.060 | 0.998 | 2.345 | 1.054 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_kyber512 | 1.020 | 0.020 | 1.886 | 1.972 | 2.462 | 1.073 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_kyber512 | 1.005 | 0.005 | 1.196 | 1.205 | 2.403 | 1.053 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| kyber768 | 1.001 | 0.0007 | 0.998 | 1.006 | 2.979 | 1.054 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_kyber768 | 1.069 | 0.069 | 3.971 | 5.626 | 3.153 | 1.075 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_kyber768 | 1.015 | 0.015 | 1.717 | 1.840 | 3.078 | 1.054 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| kyber1024 | 1.014 | 0.014 | 1.065 | 1.076 | 3.755 | 1.057 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_kyber1024 | 1.157 | 0.157 | 6.786 | 10.491 | 3.995 | 1.090 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| kyber90s512 | 1.014 | 0.014 | 1.031 | 0.907 | 2.345 | 1.052 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_kyber90s512 | 1.031 | 0.031 | 1.891 | 1.945 | 2.462 | 1.065 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_kyber90s512 | 1.013 | 0.013 | 1.154 | 1.131 | 2.403 | 1.046 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| kyber90s768 | 1.010 | 0.010 | 0.996 | 0.921 | 2.978 | 1.037 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_kyber90s768 | 1.073 | 0.073 | 3.766 | 5.435 | 3.153 | 1.065 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_kyber90s768 | 1.016 | 0.016 | 1.691 | 1.815 | 3.079 | 1.040 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| kyber90s1024 | 1.001 | 0.001 | 1.021 | 0.925 | 3.755 | 1.046 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_kyber90s1024 | 1.138 | 0.138 | 6.751 | 10.633 | 3.995 | 1.081 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntru_hps2048509 | 0.994 | -0.006 | 1.051 | 1.083 | 2.192 | 1.062 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_ntru_hps2048509 | 1.014 | 0.014 | 1.894 | 2.063 | 2.309 | 1.077 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_ntru_hps2048509 | 1.065 | 0.065 | 1.286 | 1.270 | 2.250 | 1.055 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntru_hps2048677 | 1.062 | 0.062 | 1.126 | 1.113 | 2.607 | 1.067 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_ntru_hps2048677 | 1.131 | 0.131 | 3.965 | 5.651 | 2.782 | 1.090 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_ntru_hps2048677 | 1.020 | 0.020 | 1.886 | 1.958 | 2.709 | 1.068 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntru_hps4096821 | 1.006 | 0.006 | 1.221 | 1.178 | 3.147 | 1.087 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_ntru_hps4096821 | 1.149 | 0.149 | 7.005 | 10.872 | 3.387 | 1.116 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntru_hps40961229 | 1.063 | 0.063 | 3.995 | 4.684 | 4.248 | 1.048 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_ntru_hps40961229 | 1.211 | 0.211 | 9.876 | 14.624 | 4.487 | 1.075 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntru_hrss701 | 1.003 | 0.003 | 1.222 | 1.160 | 2.981 | 1.084 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_ntru_hrss701 | 1.043 | 0.043 | 3.972 | 6.026 | 3.156 | 1.107 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_ntru_hrss701 | 0.986 | -0.014 | 1.853 | 2.070 | 3.083 | 1.072 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntru_hrss1373 | 1.083 | 0.083 | 4.874 | 6.164 | 5.254 | 1.059 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_ntru_hrss1373 | 1.246 | 0.246 | 10.902 | 15.911 | 5.493 | 1.077 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntrulpr653 | 1.014 | 0.014 | 1.047 | 1.001 | 2.664 | 1.053 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_ntrulpr653 | 1.033 | 0.033 | 1.992 | 1.961 | 2.781 | 1.074 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_ntrulpr653 | 1.077 | 0.077 | 1.211 | 1.240 | 2.722 | 1.054 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntrulpr761 | 1.074 | 0.074 | 1.132 | 1.067 | 2.919 | 1.044 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_ntrulpr761 | 1.022 | 0.022 | 1.972 | 2.043 | 3.036 | 1.068 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_ntrulpr761 | 1.005 | 0.005 | 1.195 | 1.235 | 2.977 | 1.042 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntrulpr857 | 1.003 | 0.003 | 1.066 | 1.053 | 3.180 | 1.056 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_ntrulpr857 | 1.075 | 0.075 | 4.062 | 5.881 | 3.354 | 1.072 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_ntrulpr857 | 0.993 | -0.007 | 1.680 | 1.987 | 3.281 | 1.058 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| ntrulpr1277 | 0.983 | -0.017 | 1.301 | 1.157 | 4.372 | 1.060 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_ntrulpr1277 | 1.140 | 0.140 | 6.726 | 10.559 | 4.612 | 1.072 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| sntrup653 | 1.023 | 0.023 | 1.306 | 1.291 | 2.636 | 1.073 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_sntrup653 | 1.042 | 0.042 | 2.252 | 2.321 | 2.753 | 1.082 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_sntrup653 | 1.027 | 0.027 | 1.452 | 1.425 | 2.693 | 1.059 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| sntrup761 | 1.065 | 0.065 | 1.318 | 1.327 | 2.911 | 1.052 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_sntrup761 | 1.080 | 0.080 | 2.313 | 2.336 | 3.028 | 1.075 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_sntrup761 | 1.012 | 0.012 | 1.505 | 1.579 | 2.969 | 1.054 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| sntrup857 | 1.010 | 0.010 | 1.402 | 1.474 | 3.189 | 1.067 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_sntrup857 | 1.078 | 0.078 | 4.228 | 5.820 | 3.363 | 1.072 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_sntrup857 | 1.000 | 0.0000 | 2.065 | 2.263 | 3.290 | 1.067 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| sntrup1277 | 0.996 | -0.004 | 1.881 | 2.090 | 4.455 | 1.062 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_sntrup1277 | 1.142 | 0.142 | 7.665 | 11.544 | 4.694 | 1.086 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| lightsaber | 1.018 | 0.018 | 0.983 | 0.988 | 2.201 | 1.052 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p256_lightsaber | 1.037 | 0.037 | 2.097 | 2.034 | 2.318 | 1.067 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x25519_lightsaber | 1.022 | 0.022 | 1.209 | 1.251 | 2.259 | 1.046 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| saber | 1.062 | 0.062 | 1.077 | 0.979 | 2.806 | 1.046 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p384_saber | 1.129 | 0.129 | 3.910 | 5.497 | 2.980 | 1.069 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| x448_saber | 1.017 | 0.017 | 1.695 | 1.869 | 2.906 | 1.059 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| firesaber | 1.003 | 0.003 | 1.092 | 1.116 | 3.439 | 1.059 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| p521_firesaber | 1.140 | 0.140 | 6.591 | 10.475 | 3.678 | 1.071 | — | ok | S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to rtt_50ms; S_bytes scope=wire |
| frodo640aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.06 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p256_frodo640aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.07 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| x25519_frodo640aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.11 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| frodo640shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.13 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p256_frodo640shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.22 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| x25519_frodo640shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=2.21 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| frodo976aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.16 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p384_frodo976aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.23 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| x448_frodo976aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.17 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| frodo976shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.24 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p384_frodo976shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.30 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| x448_frodo976shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.26 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| frodo1344aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.19 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p521_frodo1344aes | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.35 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| frodo1344shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.34 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |
| p521_frodo1344shake | — | — | — | — | — | — | — | large_message | large_message: observed_rtts=3.49 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed |


`S_time_delta` may be negative when a group is faster than the baseline. `status=not_computed` means a core ratio (`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) is missing/invalid and the note lists it; `status=large_message` marks transport extra-RTT rows (all `S_*` null, no finite slowdown ratio per assignment); `S_mem_peak_rss`/`S_mem_heap` are optional memory extras and may be null with an explanatory note (e.g. 50 ms `S_mem_heap` — heap probe runs only at 0 ms) while the row stays `ok`.

### 8.3 Extra-RTT / large-message classification

Rule (`analysis.extra_rtt`): for scenarios with a non-trivial measured RTT (enabled=true, min_measured_rtt_ms=5.000, threshold_rtt_multiple=1.50, classification=`large_message`), `observed_rtts = median(client TLS handshake duration) / measured mean RTT`; if `observed_rtts > threshold`, the handshake completed but needed extra RTT(s), so the group/scenario is classified `large_message` and receives **no finite `S_*` ratios** for that scenario. At 0 ms RTT the test is inapplicable, so 0 ms slowdowns remain valid. HRR is separately forbidden (`hrr=0`) and never occurs here.

24 group/scenario row(s) flagged `large_message`, flagged observed_rtts range 2.06–3.49, max non-flagged observed_rtts 1.31. All flagged handshakes completed TLS 1.3 with no HRR, one supported group and one key share; the extra RTT is a transport/large-message effect (large ClientHello/ServerHello key-share and certificate flights, likely TCP segmentation / Nagle / delayed-ACK interactions), not a protocol retry. Per the assignment, a KEM needing extra RTT is recorded as `large_message` rather than given a finite slowdown.

| Group | Scenario | observed_rtts | Measured RTT (ms) | Median client handshake (ms) | Wire bytes median (B) | Handshake msg bytes median (B) | ClientHello bytes median (B) | TCP segs in/out/total | Classification | Reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hqc128 | `rtt_50ms` | 2.08 | 50.140 | 104.5 | 7,770 | 7,638 | 2,375 | 7/8/15 | large_message | extra RTT observed at rtt_50ms: median client handshake 104.467 ms / measured mean RTT 50.140 ms = 2.08 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p256_hqc128 | `rtt_50ms` | 2.10 | 50.140 | 105.3 | 7,900 | 7,768 | 2,440 | 7/8/15 | large_message | extra RTT observed at rtt_50ms: median client handshake 105.258 ms / measured mean RTT 50.140 ms = 2.10 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| x25519_hqc128 | `rtt_50ms` | 2.09 | 50.140 | 104.8 | 7,834 | 7,702 | 2,407 | 7/8/15 | large_message | extra RTT observed at rtt_50ms: median client handshake 104.777 ms / measured mean RTT 50.140 ms = 2.09 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| hqc192 | `rtt_50ms` | 2.09 | 50.140 | 104.7 | 14,588 | 14,456 | 4,648 | 11/12/23 | large_message | extra RTT observed at rtt_50ms: median client handshake 104.746 ms / measured mean RTT 50.140 ms = 2.09 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p384_hqc192 | `rtt_50ms` | 2.17 | 50.140 | 108.6 | 14,782 | 14,650 | 4,745 | 11/12/23 | large_message | extra RTT observed at rtt_50ms: median client handshake 108.582 ms / measured mean RTT 50.140 ms = 2.17 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| x448_hqc192 | `rtt_50ms` | 2.12 | 50.140 | 106.4 | 14,700 | 14,568 | 4,704 | 11/12/23 | large_message | extra RTT observed at rtt_50ms: median client handshake 106.435 ms / measured mean RTT 50.140 ms = 2.12 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| hqc256 | `rtt_50ms` | 2.12 | 50.140 | 106.3 | 22,754 | 22,622 | 7,371 | 15/15/30 | large_message | extra RTT observed at rtt_50ms: median client handshake 106.310 ms / measured mean RTT 50.140 ms = 2.12 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p521_hqc256 | `rtt_50ms` | 2.26 | 50.140 | 113.1 | 23,020 | 22,888 | 7,504 | 15/15/30 | large_message | extra RTT observed at rtt_50ms: median client handshake 113.145 ms / measured mean RTT 50.140 ms = 2.26 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| frodo640aes | `rtt_50ms` | 2.06 | 50.140 | 103.3 | 20,376 | 20,244 | 9,742 | 13/15/28 | large_message | extra RTT observed at rtt_50ms: median client handshake 103.302 ms / measured mean RTT 50.140 ms = 2.06 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p256_frodo640aes | `rtt_50ms` | 2.07 | 50.140 | 103.9 | 20,506 | 20,374 | 9,807 | 13/15/28 | large_message | extra RTT observed at rtt_50ms: median client handshake 103.919 ms / measured mean RTT 50.140 ms = 2.07 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| x25519_frodo640aes | `rtt_50ms` | 2.11 | 50.140 | 105.6 | 20,440 | 20,308 | 9,774 | 13/15/28 | large_message | extra RTT observed at rtt_50ms: median client handshake 105.565 ms / measured mean RTT 50.140 ms = 2.11 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| frodo640shake | `rtt_50ms` | 2.13 | 50.140 | 106.7 | 20,376 | 20,244 | 9,742 | 13/15/28 | large_message | extra RTT observed at rtt_50ms: median client handshake 106.651 ms / measured mean RTT 50.140 ms = 2.13 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p256_frodo640shake | `rtt_50ms` | 2.22 | 50.140 | 111.5 | 20,506 | 20,374 | 9,807 | 13/15/28 | large_message | extra RTT observed at rtt_50ms: median client handshake 111.455 ms / measured mean RTT 50.140 ms = 2.22 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| x25519_frodo640shake | `rtt_50ms` | 2.21 | 50.140 | 110.9 | 20,440 | 20,308 | 9,774 | 13/15/28 | large_message | extra RTT observed at rtt_50ms: median client handshake 110.894 ms / measured mean RTT 50.140 ms = 2.21 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| frodo976aes | `rtt_50ms` | 3.16 | 50.140 | 158.5 | 32,416 | 32,284 | 15,758 | 19/20/39 | large_message | extra RTT observed at rtt_50ms: median client handshake 158.531 ms / measured mean RTT 50.140 ms = 3.16 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p384_frodo976aes | `rtt_50ms` | 3.23 | 50.140 | 162.1 | 32,610 | 32,478 | 15,855 | 19/20/39 | large_message | extra RTT observed at rtt_50ms: median client handshake 162.101 ms / measured mean RTT 50.140 ms = 3.23 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| x448_frodo976aes | `rtt_50ms` | 3.17 | 50.140 | 158.9 | 32,528 | 32,396 | 15,814 | 19/20/39 | large_message | extra RTT observed at rtt_50ms: median client handshake 158.867 ms / measured mean RTT 50.140 ms = 3.17 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| frodo976shake | `rtt_50ms` | 3.24 | 50.140 | 162.2 | 32,416 | 32,284 | 15,758 | 19/20/39 | large_message | extra RTT observed at rtt_50ms: median client handshake 162.225 ms / measured mean RTT 50.140 ms = 3.24 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p384_frodo976shake | `rtt_50ms` | 3.30 | 50.140 | 165.7 | 32,610 | 32,478 | 15,855 | 19/20/39 | large_message | extra RTT observed at rtt_50ms: median client handshake 165.709 ms / measured mean RTT 50.140 ms = 3.30 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| x448_frodo976shake | `rtt_50ms` | 3.26 | 50.140 | 163.4 | 32,528 | 32,396 | 15,814 | 19/20/39 | large_message | extra RTT observed at rtt_50ms: median client handshake 163.381 ms / measured mean RTT 50.140 ms = 3.26 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| frodo1344aes | `rtt_50ms` | 3.19 | 50.140 | 160.0 | 44,202 | 44,060 | 21,646 | 25/26/51 | large_message | extra RTT observed at rtt_50ms: median client handshake 160.025 ms / measured mean RTT 50.140 ms = 3.19 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p521_frodo1344aes | `rtt_50ms` | 3.35 | 50.140 | 167.8 | 44,468 | 44,326 | 21,779 | 25/27/52 | large_message | extra RTT observed at rtt_50ms: median client handshake 167.821 ms / measured mean RTT 50.140 ms = 3.35 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| frodo1344shake | `rtt_50ms` | 3.34 | 50.140 | 167.7 | 44,202 | 44,060 | 21,646 | 25/26/51 | large_message | extra RTT observed at rtt_50ms: median client handshake 167.674 ms / measured mean RTT 50.140 ms = 3.34 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |
| p521_frodo1344shake | `rtt_50ms` | 3.49 | 50.140 | 174.9 | 44,468 | 44,326 | 21,779 | 25/27/52 | large_message | extra RTT observed at rtt_50ms: median client handshake 174.882 ms / measured mean RTT 50.140 ms = 3.49 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s) |

`observed_rtts`, bytes and TCP segment medians are retained in `summary.json` (`tls.large_message` and per-scenario `observed_rtts`/`extra_rtt`); raw per-handshake timings, bytes, CPU and `tcp_segs_*` are retained in the raw JSONL and in each scenario's `raw` arrays. Timing tables above still show the measured timings for these groups; their slowdown rows are `large_message` with all `S_*` null. Other groups at the same scenario keep finite core ratios.

## 9. Memory discussion

Memory is reported in four distinct views that are intentionally not merged:

1. **Static algorithm sizes** (bytes) — key/ciphertext/shared-secret lengths from algorithm definitions (§7.2).
2. **Process RSS** (KiB) — whole-process resident memory including shared libraries, TLS contexts, allocator overhead and the dynamic loader; attributable only because each KEM algorithm and each TLS group ran in its own process (§7.4 and §9.1).
3. **Heap probe** (bytes) — malloc-family allocations around a single KEM call / TLS handshake measured with `libmemcount` LD_PRELOAD; single-threaded, heap-only, initialization allocations are baseline (§7.3 and §9.2). Probe records are `timing_instrumented=true` and are excluded from all timing statistics.
4. **Long-run RSS trend** (KiB/handshake) — per-handshake `rss_kib` trace at 0 ms plus process baseline/peak/end, used to check for monotonic growth over many handshakes (§9.3).

Heap probes and long-run traces were run in the 0 ms scenario; they are not attributed to 50 ms scenario slowdowns. Absolute memory numbers are only comparable within the same profile/data class and run.

### 9.1 TLS process RSS

| Group | Role | Origin | Scenario | RSS valid | Baseline (KiB) | Peak (KiB) | End (KiB) | Delta peak (KiB) | Delta end (KiB) | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | server | heap_probe_process | rtt_0ms | true | 8,288 | 8,968 | 8,968 | 680 | 680 | [raw/tls/rtt_0ms/x25519/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519/heap_probe.server.process.json) |
| x25519 | client | heap_probe_process | rtt_0ms | true | 8,188 | 8,816 | 8,816 | 628 | 628 | [raw/tls/rtt_0ms/x25519/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519/heap_probe.client.process.json) |
| P-256 | server | heap_probe_process | rtt_0ms | true | 8,284 | 8,940 | 8,940 | 656 | 656 | [raw/tls/rtt_0ms/P-256/heap_probe.server.process.json](raw/tls/rtt_0ms/P-256/heap_probe.server.process.json) |
| P-256 | client | heap_probe_process | rtt_0ms | true | 8,144 | 8,872 | 8,872 | 728 | 728 | [raw/tls/rtt_0ms/P-256/heap_probe.client.process.json](raw/tls/rtt_0ms/P-256/heap_probe.client.process.json) |
| bikel1 | server | heap_probe_process | rtt_0ms | true | 8,196 | 9,148 | 9,148 | 952 | 952 | [raw/tls/rtt_0ms/bikel1/heap_probe.server.process.json](raw/tls/rtt_0ms/bikel1/heap_probe.server.process.json) |
| bikel1 | client | heap_probe_process | rtt_0ms | true | 8,184 | 9,100 | 9,100 | 916 | 916 | [raw/tls/rtt_0ms/bikel1/heap_probe.client.process.json](raw/tls/rtt_0ms/bikel1/heap_probe.client.process.json) |
| p256_bikel1 | server | heap_probe_process | rtt_0ms | true | 8,248 | 9,300 | 9,300 | 1,052 | 1,052 | [raw/tls/rtt_0ms/p256_bikel1/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_bikel1/heap_probe.server.process.json) |
| p256_bikel1 | client | heap_probe_process | rtt_0ms | true | 8,164 | 9,360 | 9,360 | 1,196 | 1,196 | [raw/tls/rtt_0ms/p256_bikel1/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_bikel1/heap_probe.client.process.json) |
| x25519_bikel1 | server | heap_probe_process | rtt_0ms | true | 8,200 | 9,080 | 9,080 | 880 | 880 | [raw/tls/rtt_0ms/x25519_bikel1/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_bikel1/heap_probe.server.process.json) |
| x25519_bikel1 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,096 | 9,096 | 908 | 908 | [raw/tls/rtt_0ms/x25519_bikel1/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_bikel1/heap_probe.client.process.json) |
| bikel3 | server | heap_probe_process | rtt_0ms | true | 8,288 | 9,320 | 9,320 | 1,032 | 1,032 | [raw/tls/rtt_0ms/bikel3/heap_probe.server.process.json](raw/tls/rtt_0ms/bikel3/heap_probe.server.process.json) |
| bikel3 | client | heap_probe_process | rtt_0ms | true | 8,192 | 9,204 | 9,204 | 1,012 | 1,012 | [raw/tls/rtt_0ms/bikel3/heap_probe.client.process.json](raw/tls/rtt_0ms/bikel3/heap_probe.client.process.json) |
| p384_bikel3 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,384 | 9,384 | 1,144 | 1,144 | [raw/tls/rtt_0ms/p384_bikel3/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_bikel3/heap_probe.server.process.json) |
| p384_bikel3 | client | heap_probe_process | rtt_0ms | true | 8,112 | 9,372 | 9,372 | 1,260 | 1,260 | [raw/tls/rtt_0ms/p384_bikel3/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_bikel3/heap_probe.client.process.json) |
| hqc128 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,344 | 9,344 | 1,104 | 1,104 | [raw/tls/rtt_0ms/hqc128/heap_probe.server.process.json](raw/tls/rtt_0ms/hqc128/heap_probe.server.process.json) |
| hqc128 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,372 | 9,372 | 1,184 | 1,184 | [raw/tls/rtt_0ms/hqc128/heap_probe.client.process.json](raw/tls/rtt_0ms/hqc128/heap_probe.client.process.json) |
| p256_hqc128 | server | heap_probe_process | rtt_0ms | true | 8,260 | 9,496 | 9,496 | 1,236 | 1,236 | [raw/tls/rtt_0ms/p256_hqc128/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_hqc128/heap_probe.server.process.json) |
| p256_hqc128 | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,524 | 9,524 | 1,368 | 1,368 | [raw/tls/rtt_0ms/p256_hqc128/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_hqc128/heap_probe.client.process.json) |
| x25519_hqc128 | server | heap_probe_process | rtt_0ms | true | 8,252 | 9,424 | 9,424 | 1,172 | 1,172 | [raw/tls/rtt_0ms/x25519_hqc128/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_hqc128/heap_probe.server.process.json) |
| x25519_hqc128 | client | heap_probe_process | rtt_0ms | true | 8,104 | 9,348 | 9,348 | 1,244 | 1,244 | [raw/tls/rtt_0ms/x25519_hqc128/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_hqc128/heap_probe.client.process.json) |
| hqc192 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,420 | 9,420 | 1,180 | 1,180 | [raw/tls/rtt_0ms/hqc192/heap_probe.server.process.json](raw/tls/rtt_0ms/hqc192/heap_probe.server.process.json) |
| hqc192 | client | heap_probe_process | rtt_0ms | true | 8,200 | 9,560 | 9,560 | 1,360 | 1,360 | [raw/tls/rtt_0ms/hqc192/heap_probe.client.process.json](raw/tls/rtt_0ms/hqc192/heap_probe.client.process.json) |
| p384_hqc192 | server | heap_probe_process | rtt_0ms | true | 8,248 | 9,588 | 9,588 | 1,340 | 1,340 | [raw/tls/rtt_0ms/p384_hqc192/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_hqc192/heap_probe.server.process.json) |
| p384_hqc192 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,584 | 9,584 | 1,432 | 1,432 | [raw/tls/rtt_0ms/p384_hqc192/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_hqc192/heap_probe.client.process.json) |
| x448_hqc192 | server | heap_probe_process | rtt_0ms | true | 8,248 | 9,488 | 9,488 | 1,240 | 1,240 | [raw/tls/rtt_0ms/x448_hqc192/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_hqc192/heap_probe.server.process.json) |
| x448_hqc192 | client | heap_probe_process | rtt_0ms | true | 8,128 | 9,472 | 9,472 | 1,344 | 1,344 | [raw/tls/rtt_0ms/x448_hqc192/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_hqc192/heap_probe.client.process.json) |
| hqc256 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,560 | 9,560 | 1,320 | 1,320 | [raw/tls/rtt_0ms/hqc256/heap_probe.server.process.json](raw/tls/rtt_0ms/hqc256/heap_probe.server.process.json) |
| hqc256 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,536 | 9,536 | 1,384 | 1,384 | [raw/tls/rtt_0ms/hqc256/heap_probe.client.process.json](raw/tls/rtt_0ms/hqc256/heap_probe.client.process.json) |
| p521_hqc256 | server | heap_probe_process | rtt_0ms | true | 8,248 | 9,732 | 9,732 | 1,484 | 1,484 | [raw/tls/rtt_0ms/p521_hqc256/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_hqc256/heap_probe.server.process.json) |
| p521_hqc256 | client | heap_probe_process | rtt_0ms | true | 8,204 | 9,860 | 9,860 | 1,656 | 1,656 | [raw/tls/rtt_0ms/p521_hqc256/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_hqc256/heap_probe.client.process.json) |
| kyber512 | server | heap_probe_process | rtt_0ms | true | 8,200 | 9,264 | 9,264 | 1,064 | 1,064 | [raw/tls/rtt_0ms/kyber512/heap_probe.server.process.json](raw/tls/rtt_0ms/kyber512/heap_probe.server.process.json) |
| kyber512 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,372 | 9,372 | 1,184 | 1,184 | [raw/tls/rtt_0ms/kyber512/heap_probe.client.process.json](raw/tls/rtt_0ms/kyber512/heap_probe.client.process.json) |
| p256_kyber512 | server | heap_probe_process | rtt_0ms | true | 8,248 | 9,540 | 9,540 | 1,292 | 1,292 | [raw/tls/rtt_0ms/p256_kyber512/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_kyber512/heap_probe.server.process.json) |
| p256_kyber512 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,532 | 9,532 | 1,380 | 1,380 | [raw/tls/rtt_0ms/p256_kyber512/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_kyber512/heap_probe.client.process.json) |
| x25519_kyber512 | server | heap_probe_process | rtt_0ms | true | 8,232 | 9,364 | 9,364 | 1,132 | 1,132 | [raw/tls/rtt_0ms/x25519_kyber512/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_kyber512/heap_probe.server.process.json) |
| x25519_kyber512 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,420 | 9,420 | 1,272 | 1,272 | [raw/tls/rtt_0ms/x25519_kyber512/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_kyber512/heap_probe.client.process.json) |
| kyber768 | server | heap_probe_process | rtt_0ms | true | 8,288 | 9,428 | 9,428 | 1,140 | 1,140 | [raw/tls/rtt_0ms/kyber768/heap_probe.server.process.json](raw/tls/rtt_0ms/kyber768/heap_probe.server.process.json) |
| kyber768 | client | heap_probe_process | rtt_0ms | true | 8,144 | 9,276 | 9,276 | 1,132 | 1,132 | [raw/tls/rtt_0ms/kyber768/heap_probe.client.process.json](raw/tls/rtt_0ms/kyber768/heap_probe.client.process.json) |
| p384_kyber768 | server | heap_probe_process | rtt_0ms | true | 8,228 | 9,524 | 9,524 | 1,296 | 1,296 | [raw/tls/rtt_0ms/p384_kyber768/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_kyber768/heap_probe.server.process.json) |
| p384_kyber768 | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,460 | 9,460 | 1,264 | 1,264 | [raw/tls/rtt_0ms/p384_kyber768/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_kyber768/heap_probe.client.process.json) |
| x448_kyber768 | server | heap_probe_process | rtt_0ms | true | 8,244 | 9,316 | 9,316 | 1,072 | 1,072 | [raw/tls/rtt_0ms/x448_kyber768/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_kyber768/heap_probe.server.process.json) |
| x448_kyber768 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,288 | 9,288 | 1,140 | 1,140 | [raw/tls/rtt_0ms/x448_kyber768/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_kyber768/heap_probe.client.process.json) |
| kyber1024 | server | heap_probe_process | rtt_0ms | true | 8,228 | 9,432 | 9,432 | 1,204 | 1,204 | [raw/tls/rtt_0ms/kyber1024/heap_probe.server.process.json](raw/tls/rtt_0ms/kyber1024/heap_probe.server.process.json) |
| kyber1024 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,356 | 9,356 | 1,168 | 1,168 | [raw/tls/rtt_0ms/kyber1024/heap_probe.client.process.json](raw/tls/rtt_0ms/kyber1024/heap_probe.client.process.json) |
| p521_kyber1024 | server | heap_probe_process | rtt_0ms | true | 8,212 | 9,592 | 9,592 | 1,380 | 1,380 | [raw/tls/rtt_0ms/p521_kyber1024/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_kyber1024/heap_probe.server.process.json) |
| p521_kyber1024 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,536 | 9,536 | 1,388 | 1,388 | [raw/tls/rtt_0ms/p521_kyber1024/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_kyber1024/heap_probe.client.process.json) |
| kyber90s512 | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,232 | 9,232 | 996 | 996 | [raw/tls/rtt_0ms/kyber90s512/heap_probe.server.process.json](raw/tls/rtt_0ms/kyber90s512/heap_probe.server.process.json) |
| kyber90s512 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,224 | 9,224 | 1,072 | 1,072 | [raw/tls/rtt_0ms/kyber90s512/heap_probe.client.process.json](raw/tls/rtt_0ms/kyber90s512/heap_probe.client.process.json) |
| p256_kyber90s512 | server | heap_probe_process | rtt_0ms | true | 8,268 | 9,376 | 9,376 | 1,108 | 1,108 | [raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.server.process.json) |
| p256_kyber90s512 | client | heap_probe_process | rtt_0ms | true | 8,160 | 9,404 | 9,404 | 1,244 | 1,244 | [raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.client.process.json) |
| x25519_kyber90s512 | server | heap_probe_process | rtt_0ms | true | 8,244 | 9,240 | 9,240 | 996 | 996 | [raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.server.process.json) |
| x25519_kyber90s512 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,200 | 9,200 | 1,012 | 1,012 | [raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.client.process.json) |
| kyber90s768 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,168 | 9,168 | 928 | 928 | [raw/tls/rtt_0ms/kyber90s768/heap_probe.server.process.json](raw/tls/rtt_0ms/kyber90s768/heap_probe.server.process.json) |
| kyber90s768 | client | heap_probe_process | rtt_0ms | true | 8,200 | 9,284 | 9,284 | 1,084 | 1,084 | [raw/tls/rtt_0ms/kyber90s768/heap_probe.client.process.json](raw/tls/rtt_0ms/kyber90s768/heap_probe.client.process.json) |
| p384_kyber90s768 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,344 | 9,344 | 1,068 | 1,068 | [raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.server.process.json) |
| p384_kyber90s768 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,316 | 9,316 | 1,168 | 1,168 | [raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.client.process.json) |
| x448_kyber90s768 | server | heap_probe_process | rtt_0ms | true | 8,212 | 9,152 | 9,152 | 940 | 940 | [raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.server.process.json) |
| x448_kyber90s768 | client | heap_probe_process | rtt_0ms | true | 8,144 | 9,232 | 9,232 | 1,088 | 1,088 | [raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.client.process.json) |
| kyber90s1024 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,252 | 9,252 | 976 | 976 | [raw/tls/rtt_0ms/kyber90s1024/heap_probe.server.process.json](raw/tls/rtt_0ms/kyber90s1024/heap_probe.server.process.json) |
| kyber90s1024 | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,248 | 9,248 | 1,092 | 1,092 | [raw/tls/rtt_0ms/kyber90s1024/heap_probe.client.process.json](raw/tls/rtt_0ms/kyber90s1024/heap_probe.client.process.json) |
| p521_kyber90s1024 | server | heap_probe_process | rtt_0ms | true | 8,244 | 9,420 | 9,420 | 1,176 | 1,176 | [raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.server.process.json) |
| p521_kyber90s1024 | client | heap_probe_process | rtt_0ms | true | 8,160 | 9,424 | 9,424 | 1,264 | 1,264 | [raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.client.process.json) |
| ntru_hps2048509 | server | heap_probe_process | rtt_0ms | true | 8,248 | 9,312 | 9,312 | 1,064 | 1,064 | [raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.server.process.json](raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.server.process.json) |
| ntru_hps2048509 | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,328 | 9,328 | 1,172 | 1,172 | [raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.client.process.json](raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.client.process.json) |
| p256_ntru_hps2048509 | server | heap_probe_process | rtt_0ms | true | 8,280 | 9,488 | 9,488 | 1,208 | 1,208 | [raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.server.process.json) |
| p256_ntru_hps2048509 | client | heap_probe_process | rtt_0ms | true | 8,192 | 9,592 | 9,592 | 1,400 | 1,400 | [raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.client.process.json) |
| x25519_ntru_hps2048509 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,328 | 9,328 | 1,052 | 1,052 | [raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.server.process.json) |
| x25519_ntru_hps2048509 | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,296 | 9,296 | 1,100 | 1,100 | [raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.client.process.json) |
| ntru_hps2048677 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,448 | 9,448 | 1,172 | 1,172 | [raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.server.process.json](raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.server.process.json) |
| ntru_hps2048677 | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,440 | 9,440 | 1,284 | 1,284 | [raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.client.process.json](raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.client.process.json) |
| p384_ntru_hps2048677 | server | heap_probe_process | rtt_0ms | true | 8,272 | 9,612 | 9,612 | 1,340 | 1,340 | [raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.server.process.json) |
| p384_ntru_hps2048677 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,616 | 9,616 | 1,428 | 1,428 | [raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.client.process.json) |
| x448_ntru_hps2048677 | server | heap_probe_process | rtt_0ms | true | 8,280 | 9,444 | 9,444 | 1,164 | 1,164 | [raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.server.process.json) |
| x448_ntru_hps2048677 | client | heap_probe_process | rtt_0ms | true | 8,180 | 9,404 | 9,404 | 1,224 | 1,224 | [raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.client.process.json) |
| ntru_hps4096821 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,664 | 9,664 | 1,388 | 1,388 | [raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.server.process.json](raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.server.process.json) |
| ntru_hps4096821 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,652 | 9,652 | 1,504 | 1,504 | [raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.client.process.json](raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.client.process.json) |
| p521_ntru_hps4096821 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,828 | 9,828 | 1,552 | 1,552 | [raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.server.process.json) |
| p521_ntru_hps4096821 | client | heap_probe_process | rtt_0ms | true | 8,172 | 9,772 | 9,772 | 1,600 | 1,600 | [raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.client.process.json) |
| ntru_hps40961229 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,288 | 9,288 | 1,012 | 1,012 | [raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.server.process.json](raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.server.process.json) |
| ntru_hps40961229 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,308 | 9,308 | 1,120 | 1,120 | [raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.client.process.json](raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.client.process.json) |
| p521_ntru_hps40961229 | server | heap_probe_process | rtt_0ms | true | 8,280 | 9,472 | 9,472 | 1,192 | 1,192 | [raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.server.process.json) |
| p521_ntru_hps40961229 | client | heap_probe_process | rtt_0ms | true | 8,128 | 9,428 | 9,428 | 1,300 | 1,300 | [raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.client.process.json) |
| ntru_hrss701 | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,448 | 9,448 | 1,212 | 1,212 | [raw/tls/rtt_0ms/ntru_hrss701/heap_probe.server.process.json](raw/tls/rtt_0ms/ntru_hrss701/heap_probe.server.process.json) |
| ntru_hrss701 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,460 | 9,460 | 1,312 | 1,312 | [raw/tls/rtt_0ms/ntru_hrss701/heap_probe.client.process.json](raw/tls/rtt_0ms/ntru_hrss701/heap_probe.client.process.json) |
| p384_ntru_hrss701 | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,608 | 9,608 | 1,372 | 1,372 | [raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.server.process.json) |
| p384_ntru_hrss701 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,708 | 9,708 | 1,560 | 1,560 | [raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.client.process.json) |
| x448_ntru_hrss701 | server | heap_probe_process | rtt_0ms | true | 8,244 | 9,488 | 9,488 | 1,244 | 1,244 | [raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.server.process.json) |
| x448_ntru_hrss701 | client | heap_probe_process | rtt_0ms | true | 8,184 | 9,444 | 9,444 | 1,260 | 1,260 | [raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.client.process.json) |
| ntru_hrss1373 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,356 | 9,356 | 1,116 | 1,116 | [raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.server.process.json](raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.server.process.json) |
| ntru_hrss1373 | client | heap_probe_process | rtt_0ms | true | 8,200 | 9,412 | 9,412 | 1,212 | 1,212 | [raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.client.process.json](raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.client.process.json) |
| p521_ntru_hrss1373 | server | heap_probe_process | rtt_0ms | true | 8,208 | 9,432 | 9,432 | 1,224 | 1,224 | [raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.server.process.json) |
| p521_ntru_hrss1373 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,484 | 9,484 | 1,296 | 1,296 | [raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.client.process.json) |
| ntrulpr653 | server | heap_probe_process | rtt_0ms | true | 8,244 | 9,320 | 9,320 | 1,076 | 1,076 | [raw/tls/rtt_0ms/ntrulpr653/heap_probe.server.process.json](raw/tls/rtt_0ms/ntrulpr653/heap_probe.server.process.json) |
| ntrulpr653 | client | heap_probe_process | rtt_0ms | true | 8,184 | 9,404 | 9,404 | 1,220 | 1,220 | [raw/tls/rtt_0ms/ntrulpr653/heap_probe.client.process.json](raw/tls/rtt_0ms/ntrulpr653/heap_probe.client.process.json) |
| p256_ntrulpr653 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,476 | 9,476 | 1,200 | 1,200 | [raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.server.process.json) |
| p256_ntrulpr653 | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,484 | 9,484 | 1,328 | 1,328 | [raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.client.process.json) |
| x25519_ntrulpr653 | server | heap_probe_process | rtt_0ms | true | 8,284 | 9,408 | 9,408 | 1,124 | 1,124 | [raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.server.process.json) |
| x25519_ntrulpr653 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,368 | 9,368 | 1,216 | 1,216 | [raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.client.process.json) |
| ntrulpr761 | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,248 | 9,248 | 1,008 | 1,008 | [raw/tls/rtt_0ms/ntrulpr761/heap_probe.server.process.json](raw/tls/rtt_0ms/ntrulpr761/heap_probe.server.process.json) |
| ntrulpr761 | client | heap_probe_process | rtt_0ms | true | 8,144 | 9,220 | 9,220 | 1,076 | 1,076 | [raw/tls/rtt_0ms/ntrulpr761/heap_probe.client.process.json](raw/tls/rtt_0ms/ntrulpr761/heap_probe.client.process.json) |
| p256_ntrulpr761 | server | heap_probe_process | rtt_0ms | true | 8,244 | 9,408 | 9,408 | 1,164 | 1,164 | [raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.server.process.json) |
| p256_ntrulpr761 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,400 | 9,400 | 1,248 | 1,248 | [raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.client.process.json) |
| x25519_ntrulpr761 | server | heap_probe_process | rtt_0ms | true | 8,288 | 9,364 | 9,364 | 1,076 | 1,076 | [raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.server.process.json) |
| x25519_ntrulpr761 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,224 | 9,224 | 1,036 | 1,036 | [raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.client.process.json) |
| ntrulpr857 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,260 | 9,260 | 984 | 984 | [raw/tls/rtt_0ms/ntrulpr857/heap_probe.server.process.json](raw/tls/rtt_0ms/ntrulpr857/heap_probe.server.process.json) |
| ntrulpr857 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,240 | 9,240 | 1,052 | 1,052 | [raw/tls/rtt_0ms/ntrulpr857/heap_probe.client.process.json](raw/tls/rtt_0ms/ntrulpr857/heap_probe.client.process.json) |
| p384_ntrulpr857 | server | heap_probe_process | rtt_0ms | true | 8,272 | 9,432 | 9,432 | 1,160 | 1,160 | [raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.server.process.json) |
| p384_ntrulpr857 | client | heap_probe_process | rtt_0ms | true | 8,192 | 9,416 | 9,416 | 1,224 | 1,224 | [raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.client.process.json) |
| x448_ntrulpr857 | server | heap_probe_process | rtt_0ms | true | 8,204 | 9,228 | 9,228 | 1,024 | 1,024 | [raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.server.process.json) |
| x448_ntrulpr857 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,248 | 9,248 | 1,096 | 1,096 | [raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.client.process.json) |
| ntrulpr1277 | server | heap_probe_process | rtt_0ms | true | 8,272 | 9,268 | 9,268 | 996 | 996 | [raw/tls/rtt_0ms/ntrulpr1277/heap_probe.server.process.json](raw/tls/rtt_0ms/ntrulpr1277/heap_probe.server.process.json) |
| ntrulpr1277 | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,332 | 9,332 | 1,184 | 1,184 | [raw/tls/rtt_0ms/ntrulpr1277/heap_probe.client.process.json](raw/tls/rtt_0ms/ntrulpr1277/heap_probe.client.process.json) |
| p521_ntrulpr1277 | server | heap_probe_process | rtt_0ms | true | 8,300 | 9,468 | 9,468 | 1,168 | 1,168 | [raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.server.process.json) |
| p521_ntrulpr1277 | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,564 | 9,564 | 1,368 | 1,368 | [raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.client.process.json) |
| sntrup653 | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,376 | 9,376 | 1,140 | 1,140 | [raw/tls/rtt_0ms/sntrup653/heap_probe.server.process.json](raw/tls/rtt_0ms/sntrup653/heap_probe.server.process.json) |
| sntrup653 | client | heap_probe_process | rtt_0ms | true | 8,172 | 9,328 | 9,328 | 1,156 | 1,156 | [raw/tls/rtt_0ms/sntrup653/heap_probe.client.process.json](raw/tls/rtt_0ms/sntrup653/heap_probe.client.process.json) |
| p256_sntrup653 | server | heap_probe_process | rtt_0ms | true | 8,268 | 9,524 | 9,524 | 1,256 | 1,256 | [raw/tls/rtt_0ms/p256_sntrup653/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_sntrup653/heap_probe.server.process.json) |
| p256_sntrup653 | client | heap_probe_process | rtt_0ms | true | 8,188 | 9,508 | 9,508 | 1,320 | 1,320 | [raw/tls/rtt_0ms/p256_sntrup653/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_sntrup653/heap_probe.client.process.json) |
| x25519_sntrup653 | server | heap_probe_process | rtt_0ms | true | 8,232 | 9,344 | 9,344 | 1,112 | 1,112 | [raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.server.process.json) |
| x25519_sntrup653 | client | heap_probe_process | rtt_0ms | true | 8,112 | 9,328 | 9,328 | 1,216 | 1,216 | [raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.client.process.json) |
| sntrup761 | server | heap_probe_process | rtt_0ms | true | 8,288 | 9,424 | 9,424 | 1,136 | 1,136 | [raw/tls/rtt_0ms/sntrup761/heap_probe.server.process.json](raw/tls/rtt_0ms/sntrup761/heap_probe.server.process.json) |
| sntrup761 | client | heap_probe_process | rtt_0ms | true | 8,192 | 9,284 | 9,284 | 1,092 | 1,092 | [raw/tls/rtt_0ms/sntrup761/heap_probe.client.process.json](raw/tls/rtt_0ms/sntrup761/heap_probe.client.process.json) |
| p256_sntrup761 | server | heap_probe_process | rtt_0ms | true | 8,272 | 9,484 | 9,484 | 1,212 | 1,212 | [raw/tls/rtt_0ms/p256_sntrup761/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_sntrup761/heap_probe.server.process.json) |
| p256_sntrup761 | client | heap_probe_process | rtt_0ms | true | 8,200 | 9,588 | 9,588 | 1,388 | 1,388 | [raw/tls/rtt_0ms/p256_sntrup761/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_sntrup761/heap_probe.client.process.json) |
| x25519_sntrup761 | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,328 | 9,328 | 1,052 | 1,052 | [raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.server.process.json) |
| x25519_sntrup761 | client | heap_probe_process | rtt_0ms | true | 8,204 | 9,424 | 9,424 | 1,220 | 1,220 | [raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.client.process.json) |
| sntrup857 | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,376 | 9,376 | 1,140 | 1,140 | [raw/tls/rtt_0ms/sntrup857/heap_probe.server.process.json](raw/tls/rtt_0ms/sntrup857/heap_probe.server.process.json) |
| sntrup857 | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,400 | 9,400 | 1,204 | 1,204 | [raw/tls/rtt_0ms/sntrup857/heap_probe.client.process.json](raw/tls/rtt_0ms/sntrup857/heap_probe.client.process.json) |
| p384_sntrup857 | server | heap_probe_process | rtt_0ms | true | 8,192 | 9,496 | 9,496 | 1,304 | 1,304 | [raw/tls/rtt_0ms/p384_sntrup857/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_sntrup857/heap_probe.server.process.json) |
| p384_sntrup857 | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,488 | 9,488 | 1,336 | 1,336 | [raw/tls/rtt_0ms/p384_sntrup857/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_sntrup857/heap_probe.client.process.json) |
| x448_sntrup857 | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,296 | 9,296 | 1,060 | 1,060 | [raw/tls/rtt_0ms/x448_sntrup857/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_sntrup857/heap_probe.server.process.json) |
| x448_sntrup857 | client | heap_probe_process | rtt_0ms | true | 8,116 | 9,280 | 9,280 | 1,164 | 1,164 | [raw/tls/rtt_0ms/x448_sntrup857/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_sntrup857/heap_probe.client.process.json) |
| sntrup1277 | server | heap_probe_process | rtt_0ms | true | 8,232 | 9,444 | 9,444 | 1,212 | 1,212 | [raw/tls/rtt_0ms/sntrup1277/heap_probe.server.process.json](raw/tls/rtt_0ms/sntrup1277/heap_probe.server.process.json) |
| sntrup1277 | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,384 | 9,384 | 1,188 | 1,188 | [raw/tls/rtt_0ms/sntrup1277/heap_probe.client.process.json](raw/tls/rtt_0ms/sntrup1277/heap_probe.client.process.json) |
| p521_sntrup1277 | server | heap_probe_process | rtt_0ms | true | 8,252 | 9,648 | 9,648 | 1,396 | 1,396 | [raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.server.process.json) |
| p521_sntrup1277 | client | heap_probe_process | rtt_0ms | true | 8,108 | 9,524 | 9,524 | 1,416 | 1,416 | [raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.client.process.json) |
| lightsaber | server | heap_probe_process | rtt_0ms | true | 8,200 | 9,212 | 9,212 | 1,012 | 1,012 | [raw/tls/rtt_0ms/lightsaber/heap_probe.server.process.json](raw/tls/rtt_0ms/lightsaber/heap_probe.server.process.json) |
| lightsaber | client | heap_probe_process | rtt_0ms | true | 8,184 | 9,240 | 9,240 | 1,056 | 1,056 | [raw/tls/rtt_0ms/lightsaber/heap_probe.client.process.json](raw/tls/rtt_0ms/lightsaber/heap_probe.client.process.json) |
| p256_lightsaber | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,396 | 9,396 | 1,120 | 1,120 | [raw/tls/rtt_0ms/p256_lightsaber/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_lightsaber/heap_probe.server.process.json) |
| p256_lightsaber | client | heap_probe_process | rtt_0ms | true | 8,144 | 9,472 | 9,472 | 1,328 | 1,328 | [raw/tls/rtt_0ms/p256_lightsaber/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_lightsaber/heap_probe.client.process.json) |
| x25519_lightsaber | server | heap_probe_process | rtt_0ms | true | 8,268 | 9,236 | 9,236 | 968 | 968 | [raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.server.process.json) |
| x25519_lightsaber | client | heap_probe_process | rtt_0ms | true | 8,184 | 9,244 | 9,244 | 1,060 | 1,060 | [raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.client.process.json) |
| saber | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,248 | 9,248 | 972 | 972 | [raw/tls/rtt_0ms/saber/heap_probe.server.process.json](raw/tls/rtt_0ms/saber/heap_probe.server.process.json) |
| saber | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,228 | 9,228 | 1,032 | 1,032 | [raw/tls/rtt_0ms/saber/heap_probe.client.process.json](raw/tls/rtt_0ms/saber/heap_probe.client.process.json) |
| p384_saber | server | heap_probe_process | rtt_0ms | true | 8,284 | 9,412 | 9,412 | 1,128 | 1,128 | [raw/tls/rtt_0ms/p384_saber/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_saber/heap_probe.server.process.json) |
| p384_saber | client | heap_probe_process | rtt_0ms | true | 8,160 | 9,428 | 9,428 | 1,268 | 1,268 | [raw/tls/rtt_0ms/p384_saber/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_saber/heap_probe.client.process.json) |
| x448_saber | server | heap_probe_process | rtt_0ms | true | 8,208 | 9,216 | 9,216 | 1,008 | 1,008 | [raw/tls/rtt_0ms/x448_saber/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_saber/heap_probe.server.process.json) |
| x448_saber | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,344 | 9,344 | 1,148 | 1,148 | [raw/tls/rtt_0ms/x448_saber/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_saber/heap_probe.client.process.json) |
| firesaber | server | heap_probe_process | rtt_0ms | true | 8,284 | 9,256 | 9,256 | 972 | 972 | [raw/tls/rtt_0ms/firesaber/heap_probe.server.process.json](raw/tls/rtt_0ms/firesaber/heap_probe.server.process.json) |
| firesaber | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,268 | 9,268 | 1,112 | 1,112 | [raw/tls/rtt_0ms/firesaber/heap_probe.client.process.json](raw/tls/rtt_0ms/firesaber/heap_probe.client.process.json) |
| p521_firesaber | server | heap_probe_process | rtt_0ms | true | 8,280 | 9,436 | 9,436 | 1,156 | 1,156 | [raw/tls/rtt_0ms/p521_firesaber/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_firesaber/heap_probe.server.process.json) |
| p521_firesaber | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,408 | 9,408 | 1,256 | 1,256 | [raw/tls/rtt_0ms/p521_firesaber/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_firesaber/heap_probe.client.process.json) |
| frodo640aes | server | heap_probe_process | rtt_0ms | true | 8,232 | 9,344 | 9,344 | 1,112 | 1,112 | [raw/tls/rtt_0ms/frodo640aes/heap_probe.server.process.json](raw/tls/rtt_0ms/frodo640aes/heap_probe.server.process.json) |
| frodo640aes | client | heap_probe_process | rtt_0ms | true | 8,156 | 9,348 | 9,348 | 1,192 | 1,192 | [raw/tls/rtt_0ms/frodo640aes/heap_probe.client.process.json](raw/tls/rtt_0ms/frodo640aes/heap_probe.client.process.json) |
| p256_frodo640aes | server | heap_probe_process | rtt_0ms | true | 8,284 | 9,436 | 9,436 | 1,152 | 1,152 | [raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.server.process.json) |
| p256_frodo640aes | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,492 | 9,492 | 1,340 | 1,340 | [raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.client.process.json) |
| x25519_frodo640aes | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,288 | 9,288 | 1,048 | 1,048 | [raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.server.process.json) |
| x25519_frodo640aes | client | heap_probe_process | rtt_0ms | true | 8,116 | 9,312 | 9,312 | 1,196 | 1,196 | [raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.client.process.json) |
| frodo640shake | server | heap_probe_process | rtt_0ms | true | 8,284 | 9,484 | 9,484 | 1,200 | 1,200 | [raw/tls/rtt_0ms/frodo640shake/heap_probe.server.process.json](raw/tls/rtt_0ms/frodo640shake/heap_probe.server.process.json) |
| frodo640shake | client | heap_probe_process | rtt_0ms | true | 8,164 | 9,512 | 9,512 | 1,348 | 1,348 | [raw/tls/rtt_0ms/frodo640shake/heap_probe.client.process.json](raw/tls/rtt_0ms/frodo640shake/heap_probe.client.process.json) |
| p256_frodo640shake | server | heap_probe_process | rtt_0ms | true | 8,292 | 9,648 | 9,648 | 1,356 | 1,356 | [raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.server.process.json](raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.server.process.json) |
| p256_frodo640shake | client | heap_probe_process | rtt_0ms | true | 8,140 | 9,640 | 9,640 | 1,500 | 1,500 | [raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.client.process.json](raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.client.process.json) |
| x25519_frodo640shake | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,348 | 9,348 | 1,112 | 1,112 | [raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.server.process.json](raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.server.process.json) |
| x25519_frodo640shake | client | heap_probe_process | rtt_0ms | true | 8,184 | 9,404 | 9,404 | 1,220 | 1,220 | [raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.client.process.json](raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.client.process.json) |
| frodo976aes | server | heap_probe_process | rtt_0ms | true | 8,280 | 9,456 | 9,456 | 1,176 | 1,176 | [raw/tls/rtt_0ms/frodo976aes/heap_probe.server.process.json](raw/tls/rtt_0ms/frodo976aes/heap_probe.server.process.json) |
| frodo976aes | client | heap_probe_process | rtt_0ms | true | 8,116 | 9,444 | 9,444 | 1,328 | 1,328 | [raw/tls/rtt_0ms/frodo976aes/heap_probe.client.process.json](raw/tls/rtt_0ms/frodo976aes/heap_probe.client.process.json) |
| p384_frodo976aes | server | heap_probe_process | rtt_0ms | true | 8,284 | 9,588 | 9,588 | 1,304 | 1,304 | [raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.server.process.json) |
| p384_frodo976aes | client | heap_probe_process | rtt_0ms | true | 8,192 | 9,752 | 9,752 | 1,560 | 1,560 | [raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.client.process.json) |
| x448_frodo976aes | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,456 | 9,456 | 1,180 | 1,180 | [raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.server.process.json) |
| x448_frodo976aes | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,448 | 9,448 | 1,300 | 1,300 | [raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.client.process.json) |
| frodo976shake | server | heap_probe_process | rtt_0ms | true | 8,288 | 9,652 | 9,652 | 1,364 | 1,364 | [raw/tls/rtt_0ms/frodo976shake/heap_probe.server.process.json](raw/tls/rtt_0ms/frodo976shake/heap_probe.server.process.json) |
| frodo976shake | client | heap_probe_process | rtt_0ms | true | 8,160 | 9,580 | 9,580 | 1,420 | 1,420 | [raw/tls/rtt_0ms/frodo976shake/heap_probe.client.process.json](raw/tls/rtt_0ms/frodo976shake/heap_probe.client.process.json) |
| p384_frodo976shake | server | heap_probe_process | rtt_0ms | true | 8,276 | 9,692 | 9,692 | 1,416 | 1,416 | [raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.server.process.json](raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.server.process.json) |
| p384_frodo976shake | client | heap_probe_process | rtt_0ms | true | 8,204 | 9,864 | 9,864 | 1,660 | 1,660 | [raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.client.process.json](raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.client.process.json) |
| x448_frodo976shake | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,508 | 9,508 | 1,268 | 1,268 | [raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.server.process.json](raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.server.process.json) |
| x448_frodo976shake | client | heap_probe_process | rtt_0ms | true | 8,148 | 9,528 | 9,528 | 1,380 | 1,380 | [raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.client.process.json](raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.client.process.json) |
| frodo1344aes | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,544 | 9,544 | 1,308 | 1,308 | [raw/tls/rtt_0ms/frodo1344aes/heap_probe.server.process.json](raw/tls/rtt_0ms/frodo1344aes/heap_probe.server.process.json) |
| frodo1344aes | client | heap_probe_process | rtt_0ms | true | 8,196 | 9,720 | 9,720 | 1,524 | 1,524 | [raw/tls/rtt_0ms/frodo1344aes/heap_probe.client.process.json](raw/tls/rtt_0ms/frodo1344aes/heap_probe.client.process.json) |
| p521_frodo1344aes | server | heap_probe_process | rtt_0ms | true | 8,292 | 9,752 | 9,752 | 1,460 | 1,460 | [raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.server.process.json) |
| p521_frodo1344aes | client | heap_probe_process | rtt_0ms | true | 8,180 | 9,868 | 9,868 | 1,688 | 1,688 | [raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.client.process.json) |
| frodo1344shake | server | heap_probe_process | rtt_0ms | true | 8,240 | 9,568 | 9,568 | 1,328 | 1,328 | [raw/tls/rtt_0ms/frodo1344shake/heap_probe.server.process.json](raw/tls/rtt_0ms/frodo1344shake/heap_probe.server.process.json) |
| frodo1344shake | client | heap_probe_process | rtt_0ms | true | 8,152 | 9,696 | 9,696 | 1,544 | 1,544 | [raw/tls/rtt_0ms/frodo1344shake/heap_probe.client.process.json](raw/tls/rtt_0ms/frodo1344shake/heap_probe.client.process.json) |
| p521_frodo1344shake | server | heap_probe_process | rtt_0ms | true | 8,236 | 9,692 | 9,692 | 1,456 | 1,456 | [raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.server.process.json](raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.server.process.json) |
| p521_frodo1344shake | client | heap_probe_process | rtt_0ms | true | 8,176 | 9,832 | 9,832 | 1,656 | 1,656 | [raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.client.process.json](raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.client.process.json) |


`Origin` is `heap_probe_process` (preferred), else `timing_process`, else `long_run_process`. TLS processes always run a single group, so RSS is attributable to the group; shared library and provider initialization are part of the baseline, not per-handshake memory. RSS values differ from heap deltas by orders of magnitude because of shared libraries and TLS/provider state. Peak RSS comes from `/proc/self/status` `VmHWM` (fallback `ru_maxrss`); the process JSON `rss.source` string records the actual source and WSL2's inherited-`ru_maxrss` caveat is avoided.

### 9.2 TLS per-handshake heap probe

| Group | Role | n | Heap baseline (B) | Heap peak (B) | Heap peak delta (B) | Alloc total (B) | Alloc count | Live after (B) | Excluded attempts | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | server | 3 | 634,496 | 705,648 | 71,152 | 214,056 | 575 | 639,240 | 0 | [raw/tls/rtt_0ms/x25519/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519/heap_probe.server.jsonl) |
| x25519 | client | 3 | 620,448 | 698,056 | 77,608 | 229,392 | 890 | 630,024 | 0 | [raw/tls/rtt_0ms/x25519/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519/heap_probe.client.jsonl) |
| P-256 | server | 3 | 634,416 | 708,472 | 74,056 | 233,488 | 850 | 642,064 | 0 | [raw/tls/rtt_0ms/P-256/heap_probe.server.jsonl](raw/tls/rtt_0ms/P-256/heap_probe.server.jsonl) |
| P-256 | client | 3 | 620,384 | 700,992 | 80,608 | 247,728 | 1,138 | 632,864 | 0 | [raw/tls/rtt_0ms/P-256/heap_probe.client.jsonl](raw/tls/rtt_0ms/P-256/heap_probe.client.jsonl) |
| bikel1 | server | 3 | 684,736 | 757,368 | 72,616 | 211,440 | 578 | 690,960 | 0 | [raw/tls/rtt_0ms/bikel1/heap_probe.server.jsonl](raw/tls/rtt_0ms/bikel1/heap_probe.server.jsonl) |
| bikel1 | client | 3 | 670,688 | 759,024 | 88,336 | 235,720 | 895 | 686,928 | 0 | [raw/tls/rtt_0ms/bikel1/heap_probe.client.jsonl](raw/tls/rtt_0ms/bikel1/heap_probe.client.jsonl) |
| p256_bikel1 | server | 3 | 816,048 | 893,864 | 77,768 | 315,096 | 1,305 | 827,456 | 0 | [raw/tls/rtt_0ms/p256_bikel1/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_bikel1/heap_probe.server.jsonl) |
| p256_bikel1 | client | 3 | 814,496 | 916,144 | 101,696 | 393,672 | 2,765 | 836,016 | 0 | [raw/tls/rtt_0ms/p256_bikel1/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_bikel1/heap_probe.client.jsonl) |
| x25519_bikel1 | server | 3 | 684,832 | 757,944 | 73,112 | 246,464 | 628 | 691,536 | 0 | [raw/tls/rtt_0ms/x25519_bikel1/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_bikel1/heap_probe.server.jsonl) |
| x25519_bikel1 | client | 3 | 670,784 | 759,712 | 88,928 | 270,728 | 943 | 687,520 | 0 | [raw/tls/rtt_0ms/x25519_bikel1/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_bikel1/heap_probe.client.jsonl) |
| bikel3 | server | 3 | 684,736 | 758,920 | 74,168 | 221,472 | 578 | 692,512 | 0 | [raw/tls/rtt_0ms/bikel3/heap_probe.server.jsonl](raw/tls/rtt_0ms/bikel3/heap_probe.server.jsonl) |
| bikel3 | client | 3 | 670,688 | 769,568 | 98,880 | 249,848 | 895 | 693,376 | 0 | [raw/tls/rtt_0ms/bikel3/heap_probe.client.jsonl](raw/tls/rtt_0ms/bikel3/heap_probe.client.jsonl) |
| p384_bikel3 | server | 3 | 816,672 | 901,656 | 84,984 | 342,256 | 1,598 | 830,192 | 0 | [raw/tls/rtt_0ms/p384_bikel3/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_bikel3/heap_probe.server.jsonl) |
| p384_bikel3 | client | 3 | 815,088 | 928,160 | 113,248 | 425,520 | 2,998 | 843,632 | 0 | [raw/tls/rtt_0ms/p384_bikel3/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_bikel3/heap_probe.client.jsonl) |
| hqc128 | server | 3 | 684,736 | 758,120 | 73,368 | 304,216 | 923 | 691,712 | 0 | [raw/tls/rtt_0ms/hqc128/heap_probe.server.jsonl](raw/tls/rtt_0ms/hqc128/heap_probe.server.jsonl) |
| hqc128 | client | 3 | 670,688 | 761,648 | 90,944 | 337,472 | 1,264 | 684,736 | 0 | [raw/tls/rtt_0ms/hqc128/heap_probe.client.jsonl](raw/tls/rtt_0ms/hqc128/heap_probe.client.jsonl) |
| p256_hqc128 | server | 3 | 816,096 | 894,648 | 78,536 | 408,048 | 1,650 | 828,240 | 0 | [raw/tls/rtt_0ms/p256_hqc128/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_hqc128/heap_probe.server.jsonl) |
| p256_hqc128 | client | 3 | 814,480 | 918,656 | 104,240 | 495,424 | 3,134 | 833,792 | 0 | [raw/tls/rtt_0ms/p256_hqc128/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_hqc128/heap_probe.client.jsonl) |
| x25519_hqc128 | server | 3 | 684,816 | 758,664 | 73,848 | 339,192 | 973 | 692,256 | 0 | [raw/tls/rtt_0ms/x25519_hqc128/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_hqc128/heap_probe.server.jsonl) |
| x25519_hqc128 | client | 3 | 670,768 | 762,288 | 91,472 | 372,464 | 1,312 | 685,296 | 0 | [raw/tls/rtt_0ms/x25519_hqc128/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_hqc128/heap_probe.client.jsonl) |
| hqc192 | server | 3 | 684,720 | 760,360 | 75,640 | 406,120 | 1,263 | 693,952 | 0 | [raw/tls/rtt_0ms/hqc192/heap_probe.server.jsonl](raw/tls/rtt_0ms/hqc192/heap_probe.server.jsonl) |
| hqc192 | client | 3 | 670,688 | 775,232 | 104,544 | 459,544 | 1,655 | 689,248 | 0 | [raw/tls/rtt_0ms/hqc192/heap_probe.client.jsonl](raw/tls/rtt_0ms/hqc192/heap_probe.client.jsonl) |
| p384_hqc192 | server | 3 | 816,672 | 904,528 | 87,840 | 526,888 | 2,283 | 831,728 | 0 | [raw/tls/rtt_0ms/p384_hqc192/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_hqc192/heap_probe.server.jsonl) |
| p384_hqc192 | client | 3 | 815,024 | 933,776 | 118,816 | 635,008 | 3,758 | 839,440 | 0 | [raw/tls/rtt_0ms/p384_hqc192/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_hqc192/heap_probe.client.jsonl) |
| x448_hqc192 | server | 3 | 684,832 | 761,016 | 76,152 | 441,288 | 1,313 | 694,608 | 0 | [raw/tls/rtt_0ms/x448_hqc192/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_hqc192/heap_probe.server.jsonl) |
| x448_hqc192 | client | 3 | 670,784 | 776,048 | 105,264 | 489,280 | 1,682 | 689,904 | 0 | [raw/tls/rtt_0ms/x448_hqc192/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_hqc192/heap_probe.client.jsonl) |
| hqc256 | server | 3 | 684,736 | 782,272 | 97,504 | 558,992 | 1,642 | 696,704 | 0 | [raw/tls/rtt_0ms/hqc256/heap_probe.server.jsonl](raw/tls/rtt_0ms/hqc256/heap_probe.server.jsonl) |
| hqc256 | client | 3 | 670,688 | 791,568 | 120,896 | 575,224 | 2,007 | 694,672 | 0 | [raw/tls/rtt_0ms/hqc256/heap_probe.client.jsonl](raw/tls/rtt_0ms/hqc256/heap_probe.client.jsonl) |
| p521_hqc256 | server | 3 | 817,328 | 922,064 | 104,736 | 689,488 | 2,664 | 835,840 | 0 | [raw/tls/rtt_0ms/p521_hqc256/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_hqc256/heap_probe.server.jsonl) |
| p521_hqc256 | client | 3 | 815,552 | 952,064 | 136,512 | 763,776 | 4,110 | 846,240 | 0 | [raw/tls/rtt_0ms/p521_hqc256/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_hqc256/heap_probe.client.jsonl) |
| kyber512 | server | 3 | 684,752 | 756,632 | 71,880 | 209,440 | 584 | 690,224 | 0 | [raw/tls/rtt_0ms/kyber512/heap_probe.server.jsonl](raw/tls/rtt_0ms/kyber512/heap_probe.server.jsonl) |
| kyber512 | client | 3 | 670,688 | 752,656 | 81,968 | 230,992 | 898 | 682,624 | 0 | [raw/tls/rtt_0ms/kyber512/heap_probe.client.jsonl](raw/tls/rtt_0ms/kyber512/heap_probe.client.jsonl) |
| p256_kyber512 | server | 3 | 816,112 | 893,144 | 77,032 | 313,128 | 1,311 | 826,736 | 0 | [raw/tls/rtt_0ms/p256_kyber512/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_kyber512/heap_probe.server.jsonl) |
| p256_kyber512 | client | 3 | 814,512 | 909,632 | 95,120 | 388,912 | 2,768 | 831,696 | 0 | [raw/tls/rtt_0ms/p256_kyber512/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_kyber512/heap_probe.client.jsonl) |
| x25519_kyber512 | server | 3 | 684,816 | 757,176 | 72,360 | 244,496 | 634 | 690,768 | 0 | [raw/tls/rtt_0ms/x25519_kyber512/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_kyber512/heap_probe.server.jsonl) |
| x25519_kyber512 | client | 3 | 670,800 | 753,312 | 82,480 | 265,920 | 946 | 683,184 | 0 | [raw/tls/rtt_0ms/x25519_kyber512/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_kyber512/heap_probe.client.jsonl) |
| kyber768 | server | 3 | 684,720 | 756,984 | 72,264 | 213,336 | 587 | 690,576 | 0 | [raw/tls/rtt_0ms/kyber768/heap_probe.server.jsonl](raw/tls/rtt_0ms/kyber768/heap_probe.server.jsonl) |
| kyber768 | client | 3 | 670,688 | 754,736 | 84,048 | 235,880 | 901 | 683,776 | 0 | [raw/tls/rtt_0ms/kyber768/heap_probe.client.jsonl](raw/tls/rtt_0ms/kyber768/heap_probe.client.jsonl) |
| p384_kyber768 | server | 3 | 816,640 | 894,712 | 78,056 | 334,040 | 1,607 | 828,304 | 0 | [raw/tls/rtt_0ms/p384_kyber768/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_kyber768/heap_probe.server.jsonl) |
| p384_kyber768 | client | 3 | 815,024 | 913,392 | 98,368 | 411,296 | 3,004 | 833,984 | 0 | [raw/tls/rtt_0ms/p384_kyber768/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_kyber768/heap_probe.client.jsonl) |
| x448_kyber768 | server | 3 | 684,800 | 757,592 | 72,792 | 248,616 | 637 | 691,184 | 0 | [raw/tls/rtt_0ms/x448_kyber768/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_kyber768/heap_probe.server.jsonl) |
| x448_kyber768 | client | 3 | 670,768 | 755,488 | 84,720 | 271,128 | 949 | 684,368 | 0 | [raw/tls/rtt_0ms/x448_kyber768/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_kyber768/heap_probe.client.jsonl) |
| kyber1024 | server | 3 | 684,736 | 757,384 | 72,648 | 215,248 | 586 | 690,976 | 0 | [raw/tls/rtt_0ms/kyber1024/heap_probe.server.jsonl](raw/tls/rtt_0ms/kyber1024/heap_probe.server.jsonl) |
| kyber1024 | client | 3 | 670,688 | 757,008 | 86,320 | 238,832 | 900 | 684,896 | 0 | [raw/tls/rtt_0ms/kyber1024/heap_probe.client.jsonl](raw/tls/rtt_0ms/kyber1024/heap_probe.client.jsonl) |
| p521_kyber1024 | server | 3 | 817,168 | 896,344 | 79,176 | 345,232 | 1,608 | 829,936 | 0 | [raw/tls/rtt_0ms/p521_kyber1024/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_kyber1024/heap_probe.server.jsonl) |
| p521_kyber1024 | client | 3 | 815,536 | 917,248 | 101,856 | 427,536 | 3,004 | 836,416 | 0 | [raw/tls/rtt_0ms/p521_kyber1024/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_kyber1024/heap_probe.client.jsonl) |
| kyber90s512 | server | 3 | 684,720 | 756,616 | 71,880 | 206,800 | 590 | 690,208 | 0 | [raw/tls/rtt_0ms/kyber90s512/heap_probe.server.jsonl](raw/tls/rtt_0ms/kyber90s512/heap_probe.server.jsonl) |
| kyber90s512 | client | 3 | 670,688 | 752,640 | 81,952 | 228,448 | 902 | 682,608 | 0 | [raw/tls/rtt_0ms/kyber90s512/heap_probe.client.jsonl](raw/tls/rtt_0ms/kyber90s512/heap_probe.client.jsonl) |
| p256_kyber90s512 | server | 3 | 816,064 | 893,096 | 77,032 | 310,504 | 1,317 | 826,688 | 0 | [raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.server.jsonl) |
| p256_kyber90s512 | client | 3 | 814,496 | 909,616 | 95,120 | 386,368 | 2,772 | 831,680 | 0 | [raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_kyber90s512/heap_probe.client.jsonl) |
| x25519_kyber90s512 | server | 3 | 684,816 | 757,176 | 72,360 | 241,872 | 640 | 690,768 | 0 | [raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.server.jsonl) |
| x25519_kyber90s512 | client | 3 | 670,784 | 753,296 | 82,480 | 263,376 | 950 | 683,168 | 0 | [raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_kyber90s512/heap_probe.client.jsonl) |
| kyber90s768 | server | 3 | 684,736 | 757,032 | 72,264 | 208,800 | 590 | 690,624 | 0 | [raw/tls/rtt_0ms/kyber90s768/heap_probe.server.jsonl](raw/tls/rtt_0ms/kyber90s768/heap_probe.server.jsonl) |
| kyber90s768 | client | 3 | 670,704 | 754,736 | 84,032 | 231,424 | 902 | 683,776 | 0 | [raw/tls/rtt_0ms/kyber90s768/heap_probe.client.jsonl](raw/tls/rtt_0ms/kyber90s768/heap_probe.client.jsonl) |
| p384_kyber90s768 | server | 3 | 816,608 | 894,648 | 78,040 | 329,552 | 1,610 | 828,240 | 0 | [raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.server.jsonl) |
| p384_kyber90s768 | client | 3 | 815,024 | 913,392 | 98,368 | 406,840 | 3,005 | 833,984 | 0 | [raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_kyber90s768/heap_probe.client.jsonl) |
| x448_kyber90s768 | server | 3 | 684,800 | 757,592 | 72,792 | 244,064 | 640 | 691,184 | 0 | [raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.server.jsonl) |
| x448_kyber90s768 | client | 3 | 670,768 | 755,488 | 84,720 | 266,672 | 950 | 684,368 | 0 | [raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_kyber90s768/heap_probe.client.jsonl) |
| kyber90s1024 | server | 3 | 684,736 | 757,400 | 72,648 | 210,944 | 590 | 690,992 | 0 | [raw/tls/rtt_0ms/kyber90s1024/heap_probe.server.jsonl](raw/tls/rtt_0ms/kyber90s1024/heap_probe.server.jsonl) |
| kyber90s1024 | client | 3 | 670,688 | 757,024 | 86,336 | 234,624 | 902 | 684,912 | 0 | [raw/tls/rtt_0ms/kyber90s1024/heap_probe.client.jsonl](raw/tls/rtt_0ms/kyber90s1024/heap_probe.client.jsonl) |
| p521_kyber90s1024 | server | 3 | 817,168 | 896,328 | 79,176 | 341,168 | 1,612 | 829,920 | 0 | [raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.server.jsonl) |
| p521_kyber90s1024 | client | 3 | 815,552 | 917,424 | 101,872 | 423,288 | 3,007 | 836,432 | 0 | [raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_kyber90s1024/heap_probe.client.jsonl) |
| ntru_hps2048509 | server | 3 | 684,720 | 756,504 | 71,784 | 203,416 | 573 | 690,096 | 0 | [raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.server.jsonl) |
| ntru_hps2048509 | client | 3 | 670,688 | 751,632 | 80,944 | 225,456 | 890 | 681,824 | 0 | [raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntru_hps2048509/heap_probe.client.jsonl) |
| p256_ntru_hps2048509 | server | 3 | 816,096 | 893,032 | 76,936 | 307,056 | 1,300 | 826,624 | 0 | [raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.server.jsonl) |
| p256_ntru_hps2048509 | client | 3 | 814,512 | 908,560 | 94,080 | 383,296 | 2,760 | 830,832 | 0 | [raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_ntru_hps2048509/heap_probe.client.jsonl) |
| x25519_ntru_hps2048509 | server | 3 | 684,800 | 757,064 | 72,264 | 238,440 | 623 | 690,656 | 0 | [raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.server.jsonl) |
| x25519_ntru_hps2048509 | client | 3 | 670,784 | 752,288 | 81,472 | 260,384 | 938 | 682,384 | 0 | [raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_ntru_hps2048509/heap_probe.client.jsonl) |
| ntru_hps2048677 | server | 3 | 684,736 | 756,760 | 72,008 | 204,520 | 573 | 690,352 | 0 | [raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.server.jsonl) |
| ntru_hps2048677 | client | 3 | 670,688 | 752,736 | 82,048 | 227,104 | 890 | 682,336 | 0 | [raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntru_hps2048677/heap_probe.client.jsonl) |
| p384_ntru_hps2048677 | server | 3 | 816,832 | 894,616 | 77,784 | 325,336 | 1,593 | 828,208 | 0 | [raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.server.jsonl) |
| p384_ntru_hps2048677 | client | 3 | 815,024 | 911,392 | 96,432 | 402,920 | 2,993 | 832,528 | 0 | [raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_ntru_hps2048677/heap_probe.client.jsonl) |
| x448_ntru_hps2048677 | server | 3 | 684,800 | 757,336 | 72,536 | 239,832 | 623 | 690,928 | 0 | [raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.server.jsonl) |
| x448_ntru_hps2048677 | client | 3 | 670,784 | 753,520 | 82,736 | 262,368 | 938 | 682,960 | 0 | [raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_ntru_hps2048677/heap_probe.client.jsonl) |
| ntru_hps4096821 | server | 3 | 684,752 | 757,080 | 72,312 | 205,864 | 573 | 690,672 | 0 | [raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.server.jsonl) |
| ntru_hps4096821 | client | 3 | 670,688 | 754,224 | 83,536 | 229,280 | 890 | 683,008 | 0 | [raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntru_hps4096821/heap_probe.client.jsonl) |
| p521_ntru_hps4096821 | server | 3 | 817,184 | 896,024 | 78,840 | 335,944 | 1,594 | 829,616 | 0 | [raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.server.jsonl) |
| p521_ntru_hps4096821 | client | 3 | 815,552 | 914,464 | 99,008 | 417,608 | 2,993 | 834,544 | 0 | [raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_ntru_hps4096821/heap_probe.client.jsonl) |
| ntru_hps40961229 | server | 3 | 684,720 | 757,656 | 72,920 | 208,680 | 573 | 691,248 | 0 | [raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.server.jsonl) |
| ntru_hps40961229 | client | 3 | 670,688 | 757,216 | 86,528 | 233,696 | 890 | 684,384 | 0 | [raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntru_hps40961229/heap_probe.client.jsonl) |
| p521_ntru_hps40961229 | server | 3 | 817,168 | 896,616 | 79,448 | 338,776 | 1,593 | 830,208 | 0 | [raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.server.jsonl) |
| p521_ntru_hps40961229 | client | 3 | 815,552 | 917,600 | 102,000 | 422,144 | 2,994 | 835,904 | 0 | [raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_ntru_hps40961229/heap_probe.client.jsonl) |
| ntru_hrss701 | server | 3 | 684,752 | 757,016 | 72,216 | 205,432 | 573 | 690,608 | 0 | [raw/tls/rtt_0ms/ntru_hrss701/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntru_hrss701/heap_probe.server.jsonl) |
| ntru_hrss701 | client | 3 | 670,704 | 753,776 | 83,072 | 228,592 | 890 | 682,800 | 0 | [raw/tls/rtt_0ms/ntru_hrss701/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntru_hrss701/heap_probe.client.jsonl) |
| p384_ntru_hrss701 | server | 3 | 816,656 | 894,632 | 77,976 | 326,168 | 1,593 | 828,224 | 0 | [raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.server.jsonl) |
| p384_ntru_hrss701 | client | 3 | 815,056 | 912,464 | 97,408 | 404,344 | 2,993 | 832,976 | 0 | [raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_ntru_hrss701/heap_probe.client.jsonl) |
| x448_ntru_hrss701 | server | 3 | 684,832 | 757,592 | 72,744 | 240,680 | 623 | 691,184 | 0 | [raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.server.jsonl) |
| x448_ntru_hrss701 | client | 3 | 670,784 | 754,512 | 83,728 | 263,808 | 938 | 683,392 | 0 | [raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_ntru_hrss701/heap_probe.client.jsonl) |
| ntru_hrss1373 | server | 3 | 684,720 | 758,200 | 73,480 | 211,176 | 573 | 691,792 | 0 | [raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.server.jsonl) |
| ntru_hrss1373 | client | 3 | 670,704 | 759,888 | 89,184 | 237,648 | 890 | 685,552 | 0 | [raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntru_hrss1373/heap_probe.client.jsonl) |
| p521_ntru_hrss1373 | server | 3 | 817,376 | 897,448 | 80,008 | 340,888 | 1,593 | 831,040 | 0 | [raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.server.jsonl) |
| p521_ntru_hrss1373 | client | 3 | 815,552 | 920,192 | 104,704 | 426,552 | 2,995 | 837,136 | 0 | [raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_ntru_hrss1373/heap_probe.client.jsonl) |
| ntrulpr653 | server | 3 | 684,720 | 756,712 | 71,976 | 206,424 | 585 | 690,304 | 0 | [raw/tls/rtt_0ms/ntrulpr653/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntrulpr653/heap_probe.server.jsonl) |
| ntrulpr653 | client | 3 | 670,688 | 752,688 | 82,000 | 228,456 | 899 | 682,192 | 0 | [raw/tls/rtt_0ms/ntrulpr653/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntrulpr653/heap_probe.client.jsonl) |
| p256_ntrulpr653 | server | 3 | 816,080 | 893,208 | 77,128 | 309,952 | 1,312 | 826,800 | 0 | [raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.server.jsonl) |
| p256_ntrulpr653 | client | 3 | 814,448 | 909,648 | 95,360 | 386,520 | 2,769 | 831,232 | 0 | [raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_ntrulpr653/heap_probe.client.jsonl) |
| x25519_ntrulpr653 | server | 3 | 684,832 | 757,304 | 72,456 | 241,416 | 635 | 690,896 | 0 | [raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.server.jsonl) |
| x25519_ntrulpr653 | client | 3 | 670,784 | 753,360 | 82,560 | 263,464 | 947 | 682,768 | 0 | [raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_ntrulpr653/heap_probe.client.jsonl) |
| ntrulpr761 | server | 3 | 684,720 | 756,856 | 72,120 | 207,080 | 585 | 690,448 | 0 | [raw/tls/rtt_0ms/ntrulpr761/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntrulpr761/heap_probe.server.jsonl) |
| ntrulpr761 | client | 3 | 670,704 | 753,408 | 82,704 | 229,496 | 899 | 682,528 | 0 | [raw/tls/rtt_0ms/ntrulpr761/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntrulpr761/heap_probe.client.jsonl) |
| p256_ntrulpr761 | server | 3 | 816,112 | 893,400 | 77,256 | 310,672 | 1,312 | 826,992 | 0 | [raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.server.jsonl) |
| p256_ntrulpr761 | client | 3 | 814,512 | 910,416 | 96,016 | 387,560 | 2,769 | 831,568 | 0 | [raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_ntrulpr761/heap_probe.client.jsonl) |
| x25519_ntrulpr761 | server | 3 | 684,800 | 757,416 | 72,600 | 242,104 | 635 | 691,008 | 0 | [raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.server.jsonl) |
| x25519_ntrulpr761 | client | 3 | 670,800 | 754,048 | 83,248 | 264,472 | 947 | 683,088 | 0 | [raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_ntrulpr761/heap_probe.client.jsonl) |
| ntrulpr857 | server | 3 | 684,720 | 757,016 | 72,264 | 207,720 | 585 | 690,608 | 0 | [raw/tls/rtt_0ms/ntrulpr857/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntrulpr857/heap_probe.server.jsonl) |
| ntrulpr857 | client | 3 | 670,704 | 754,096 | 83,392 | 230,520 | 899 | 682,832 | 0 | [raw/tls/rtt_0ms/ntrulpr857/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntrulpr857/heap_probe.client.jsonl) |
| p384_ntrulpr857 | server | 3 | 816,640 | 894,680 | 78,040 | 328,520 | 1,605 | 828,272 | 0 | [raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.server.jsonl) |
| p384_ntrulpr857 | client | 3 | 815,024 | 912,816 | 97,792 | 406,160 | 3,002 | 833,024 | 0 | [raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_ntrulpr857/heap_probe.client.jsonl) |
| x448_ntrulpr857 | server | 3 | 684,800 | 757,592 | 72,792 | 242,968 | 635 | 691,184 | 0 | [raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.server.jsonl) |
| x448_ntrulpr857 | client | 3 | 670,768 | 754,816 | 84,080 | 265,752 | 947 | 683,408 | 0 | [raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_ntrulpr857/heap_probe.client.jsonl) |
| ntrulpr1277 | server | 3 | 684,736 | 757,672 | 72,920 | 210,664 | 585 | 691,264 | 0 | [raw/tls/rtt_0ms/ntrulpr1277/heap_probe.server.jsonl](raw/tls/rtt_0ms/ntrulpr1277/heap_probe.server.jsonl) |
| ntrulpr1277 | client | 3 | 670,704 | 757,280 | 86,576 | 235,208 | 899 | 684,256 | 0 | [raw/tls/rtt_0ms/ntrulpr1277/heap_probe.client.jsonl](raw/tls/rtt_0ms/ntrulpr1277/heap_probe.client.jsonl) |
| p521_ntrulpr1277 | server | 3 | 817,184 | 896,616 | 79,448 | 340,760 | 1,606 | 830,208 | 0 | [raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.server.jsonl) |
| p521_ntrulpr1277 | client | 3 | 815,584 | 917,776 | 102,192 | 423,808 | 3,004 | 835,872 | 0 | [raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_ntrulpr1277/heap_probe.client.jsonl) |
| sntrup653 | server | 3 | 684,720 | 756,808 | 72,072 | 206,128 | 582 | 690,400 | 0 | [raw/tls/rtt_0ms/sntrup653/heap_probe.server.jsonl](raw/tls/rtt_0ms/sntrup653/heap_probe.server.jsonl) |
| sntrup653 | client | 3 | 670,704 | 753,168 | 82,464 | 228,640 | 898 | 682,704 | 0 | [raw/tls/rtt_0ms/sntrup653/heap_probe.client.jsonl](raw/tls/rtt_0ms/sntrup653/heap_probe.client.jsonl) |
| p256_sntrup653 | server | 3 | 816,032 | 893,256 | 77,208 | 309,576 | 1,309 | 826,848 | 0 | [raw/tls/rtt_0ms/p256_sntrup653/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_sntrup653/heap_probe.server.jsonl) |
| p256_sntrup653 | client | 3 | 814,496 | 910,240 | 95,744 | 386,624 | 2,768 | 831,808 | 0 | [raw/tls/rtt_0ms/p256_sntrup653/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_sntrup653/heap_probe.client.jsonl) |
| x25519_sntrup653 | server | 3 | 684,816 | 757,368 | 72,552 | 241,216 | 632 | 690,960 | 0 | [raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.server.jsonl) |
| x25519_sntrup653 | client | 3 | 670,784 | 753,808 | 82,992 | 263,568 | 946 | 683,248 | 0 | [raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_sntrup653/heap_probe.client.jsonl) |
| sntrup761 | server | 3 | 684,720 | 756,968 | 72,232 | 206,896 | 582 | 690,560 | 0 | [raw/tls/rtt_0ms/sntrup761/heap_probe.server.jsonl](raw/tls/rtt_0ms/sntrup761/heap_probe.server.jsonl) |
| sntrup761 | client | 3 | 670,688 | 753,920 | 83,280 | 229,856 | 898 | 683,072 | 0 | [raw/tls/rtt_0ms/sntrup761/heap_probe.client.jsonl](raw/tls/rtt_0ms/sntrup761/heap_probe.client.jsonl) |
| p256_sntrup761 | server | 3 | 816,096 | 893,496 | 77,400 | 310,456 | 1,309 | 827,088 | 0 | [raw/tls/rtt_0ms/p256_sntrup761/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_sntrup761/heap_probe.server.jsonl) |
| p256_sntrup761 | client | 3 | 814,496 | 911,072 | 96,576 | 387,824 | 2,768 | 832,192 | 0 | [raw/tls/rtt_0ms/p256_sntrup761/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_sntrup761/heap_probe.client.jsonl) |
| x25519_sntrup761 | server | 3 | 684,800 | 757,544 | 72,728 | 241,904 | 632 | 691,136 | 0 | [raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.server.jsonl) |
| x25519_sntrup761 | client | 3 | 670,800 | 754,624 | 83,824 | 264,784 | 946 | 683,680 | 0 | [raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_sntrup761/heap_probe.client.jsonl) |
| sntrup857 | server | 3 | 684,736 | 757,144 | 72,408 | 207,680 | 582 | 690,736 | 0 | [raw/tls/rtt_0ms/sntrup857/heap_probe.server.jsonl](raw/tls/rtt_0ms/sntrup857/heap_probe.server.jsonl) |
| sntrup857 | client | 3 | 670,704 | 754,784 | 84,080 | 231,040 | 898 | 683,520 | 0 | [raw/tls/rtt_0ms/sntrup857/heap_probe.client.jsonl](raw/tls/rtt_0ms/sntrup857/heap_probe.client.jsonl) |
| p384_sntrup857 | server | 3 | 816,656 | 894,856 | 78,200 | 328,480 | 1,602 | 828,448 | 0 | [raw/tls/rtt_0ms/p384_sntrup857/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_sntrup857/heap_probe.server.jsonl) |
| p384_sntrup857 | client | 3 | 814,992 | 913,536 | 98,496 | 406,552 | 3,001 | 833,680 | 0 | [raw/tls/rtt_0ms/p384_sntrup857/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_sntrup857/heap_probe.client.jsonl) |
| x448_sntrup857 | server | 3 | 684,800 | 757,736 | 72,920 | 242,880 | 632 | 691,328 | 0 | [raw/tls/rtt_0ms/x448_sntrup857/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_sntrup857/heap_probe.server.jsonl) |
| x448_sntrup857 | client | 3 | 670,768 | 755,520 | 84,752 | 266,272 | 946 | 684,112 | 0 | [raw/tls/rtt_0ms/x448_sntrup857/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_sntrup857/heap_probe.client.jsonl) |
| sntrup1277 | server | 3 | 684,736 | 757,880 | 73,144 | 211,088 | 582 | 691,472 | 0 | [raw/tls/rtt_0ms/sntrup1277/heap_probe.server.jsonl](raw/tls/rtt_0ms/sntrup1277/heap_probe.server.jsonl) |
| sntrup1277 | client | 3 | 670,688 | 758,464 | 87,760 | 236,432 | 898 | 685,312 | 0 | [raw/tls/rtt_0ms/sntrup1277/heap_probe.client.jsonl](raw/tls/rtt_0ms/sntrup1277/heap_probe.client.jsonl) |
| p521_sntrup1277 | server | 3 | 817,168 | 896,840 | 79,688 | 341,184 | 1,604 | 830,432 | 0 | [raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.server.jsonl) |
| p521_sntrup1277 | client | 3 | 815,568 | 918,688 | 103,120 | 425,032 | 3,003 | 836,832 | 0 | [raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_sntrup1277/heap_probe.client.jsonl) |
| lightsaber | server | 3 | 684,720 | 756,504 | 71,752 | 206,424 | 583 | 690,096 | 0 | [raw/tls/rtt_0ms/lightsaber/heap_probe.server.jsonl](raw/tls/rtt_0ms/lightsaber/heap_probe.server.jsonl) |
| lightsaber | client | 3 | 670,688 | 752,240 | 81,552 | 227,624 | 897 | 682,432 | 0 | [raw/tls/rtt_0ms/lightsaber/heap_probe.client.jsonl](raw/tls/rtt_0ms/lightsaber/heap_probe.client.jsonl) |
| p256_lightsaber | server | 3 | 816,048 | 892,968 | 76,904 | 310,048 | 1,310 | 826,560 | 0 | [raw/tls/rtt_0ms/p256_lightsaber/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_lightsaber/heap_probe.server.jsonl) |
| p256_lightsaber | client | 3 | 814,464 | 909,216 | 94,752 | 385,416 | 2,767 | 831,456 | 0 | [raw/tls/rtt_0ms/p256_lightsaber/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_lightsaber/heap_probe.client.jsonl) |
| x25519_lightsaber | server | 3 | 684,816 | 757,048 | 72,232 | 241,368 | 633 | 690,640 | 0 | [raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.server.jsonl) |
| x25519_lightsaber | client | 3 | 670,800 | 752,912 | 82,080 | 262,552 | 945 | 682,992 | 0 | [raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_lightsaber/heap_probe.client.jsonl) |
| saber | server | 3 | 684,720 | 756,792 | 72,072 | 208,216 | 583 | 690,384 | 0 | [raw/tls/rtt_0ms/saber/heap_probe.server.jsonl](raw/tls/rtt_0ms/saber/heap_probe.server.jsonl) |
| saber | client | 3 | 670,688 | 754,192 | 83,504 | 230,328 | 897 | 683,488 | 0 | [raw/tls/rtt_0ms/saber/heap_probe.client.jsonl](raw/tls/rtt_0ms/saber/heap_probe.client.jsonl) |
| p384_saber | server | 3 | 816,688 | 894,552 | 77,848 | 328,888 | 1,603 | 828,144 | 0 | [raw/tls/rtt_0ms/p384_saber/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_saber/heap_probe.server.jsonl) |
| p384_saber | client | 3 | 815,056 | 912,896 | 97,872 | 405,904 | 3,000 | 833,712 | 0 | [raw/tls/rtt_0ms/p384_saber/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_saber/heap_probe.client.jsonl) |
| x448_saber | server | 3 | 684,832 | 757,432 | 72,600 | 243,464 | 633 | 691,024 | 0 | [raw/tls/rtt_0ms/x448_saber/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_saber/heap_probe.server.jsonl) |
| x448_saber | client | 3 | 670,784 | 754,992 | 84,192 | 265,576 | 945 | 684,128 | 0 | [raw/tls/rtt_0ms/x448_saber/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_saber/heap_probe.client.jsonl) |
| firesaber | server | 3 | 684,736 | 757,128 | 72,392 | 210,072 | 583 | 690,720 | 0 | [raw/tls/rtt_0ms/firesaber/heap_probe.server.jsonl](raw/tls/rtt_0ms/firesaber/heap_probe.server.jsonl) |
| firesaber | client | 3 | 670,688 | 756,192 | 85,504 | 233,064 | 897 | 684,544 | 0 | [raw/tls/rtt_0ms/firesaber/heap_probe.client.jsonl](raw/tls/rtt_0ms/firesaber/heap_probe.client.jsonl) |
| p521_firesaber | server | 3 | 817,152 | 896,056 | 78,936 | 340,296 | 1,605 | 829,648 | 0 | [raw/tls/rtt_0ms/p521_firesaber/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_firesaber/heap_probe.server.jsonl) |
| p521_firesaber | client | 3 | 815,568 | 916,400 | 101,024 | 421,560 | 3,002 | 836,064 | 0 | [raw/tls/rtt_0ms/p521_firesaber/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_firesaber/heap_probe.client.jsonl) |
| frodo640aes | server | 3 | 684,736 | 782,776 | 98,040 | 253,976 | 581 | 699,008 | 0 | [raw/tls/rtt_0ms/frodo640aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/frodo640aes/heap_probe.server.jsonl) |
| frodo640aes | client | 3 | 670,688 | 804,552 | 133,864 | 299,344 | 896 | 709,680 | 0 | [raw/tls/rtt_0ms/frodo640aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/frodo640aes/heap_probe.client.jsonl) |
| p256_frodo640aes | server | 3 | 816,064 | 925,160 | 109,048 | 357,488 | 1,308 | 835,488 | 0 | [raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.server.jsonl) |
| p256_frodo640aes | client | 3 | 814,464 | 960,368 | 145,904 | 457,232 | 2,766 | 858,784 | 0 | [raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_frodo640aes/heap_probe.client.jsonl) |
| x25519_frodo640aes | server | 3 | 684,816 | 783,960 | 99,144 | 288,904 | 631 | 699,568 | 0 | [raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.server.jsonl) |
| x25519_frodo640aes | client | 3 | 670,768 | 805,256 | 134,488 | 334,256 | 944 | 710,240 | 0 | [raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_frodo640aes/heap_probe.client.jsonl) |
| frodo640shake | server | 3 | 684,752 | 782,792 | 98,040 | 522,408 | 899 | 699,024 | 0 | [raw/tls/rtt_0ms/frodo640shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/frodo640shake/heap_probe.server.jsonl) |
| frodo640shake | client | 3 | 670,688 | 804,552 | 133,864 | 567,712 | 1,214 | 709,664 | 0 | [raw/tls/rtt_0ms/frodo640shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/frodo640shake/heap_probe.client.jsonl) |
| p256_frodo640shake | server | 3 | 816,080 | 925,176 | 109,048 | 625,920 | 1,626 | 835,504 | 0 | [raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.server.jsonl) |
| p256_frodo640shake | client | 3 | 814,464 | 960,368 | 145,904 | 725,664 | 3,084 | 858,784 | 0 | [raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/p256_frodo640shake/heap_probe.client.jsonl) |
| x25519_frodo640shake | server | 3 | 684,816 | 783,960 | 99,144 | 557,336 | 949 | 699,568 | 0 | [raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.server.jsonl) |
| x25519_frodo640shake | client | 3 | 670,768 | 805,256 | 134,488 | 602,688 | 1,262 | 710,240 | 0 | [raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/x25519_frodo640shake/heap_probe.client.jsonl) |
| frodo976aes | server | 3 | 684,736 | 808,248 | 123,480 | 327,440 | 582 | 705,024 | 0 | [raw/tls/rtt_0ms/frodo976aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/frodo976aes/heap_probe.server.jsonl) |
| frodo976aes | client | 3 | 670,688 | 846,056 | 175,368 | 346,864 | 896 | 727,088 | 0 | [raw/tls/rtt_0ms/frodo976aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/frodo976aes/heap_probe.client.jsonl) |
| p384_frodo976aes | server | 3 | 816,784 | 952,312 | 135,496 | 448,528 | 1,602 | 842,832 | 0 | [raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.server.jsonl) |
| p384_frodo976aes | client | 3 | 815,072 | 996,696 | 181,624 | 522,056 | 2,999 | 877,360 | 0 | [raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_frodo976aes/heap_probe.client.jsonl) |
| x448_frodo976aes | server | 3 | 684,816 | 809,560 | 124,712 | 362,928 | 632 | 705,664 | 0 | [raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.server.jsonl) |
| x448_frodo976aes | client | 3 | 670,768 | 846,904 | 176,136 | 382,080 | 944 | 727,712 | 0 | [raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_frodo976aes/heap_probe.client.jsonl) |
| frodo976shake | server | 3 | 684,736 | 808,232 | 123,480 | 736,992 | 1,068 | 705,024 | 0 | [raw/tls/rtt_0ms/frodo976shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/frodo976shake/heap_probe.server.jsonl) |
| frodo976shake | client | 3 | 670,688 | 846,056 | 175,368 | 756,416 | 1,382 | 727,104 | 0 | [raw/tls/rtt_0ms/frodo976shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/frodo976shake/heap_probe.client.jsonl) |
| p384_frodo976shake | server | 3 | 816,752 | 952,280 | 135,496 | 858,080 | 2,088 | 842,800 | 0 | [raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.server.jsonl) |
| p384_frodo976shake | client | 3 | 815,088 | 996,712 | 181,624 | 931,608 | 3,485 | 877,376 | 0 | [raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/p384_frodo976shake/heap_probe.client.jsonl) |
| x448_frodo976shake | server | 3 | 684,800 | 809,544 | 124,712 | 772,480 | 1,118 | 705,648 | 0 | [raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.server.jsonl) |
| x448_frodo976shake | client | 3 | 670,768 | 846,904 | 176,136 | 791,632 | 1,430 | 727,712 | 0 | [raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/x448_frodo976shake/heap_probe.client.jsonl) |
| frodo1344aes | server | 3 | 684,752 | 841,856 | 157,088 | 374,688 | 584 | 710,944 | 0 | [raw/tls/rtt_0ms/frodo1344aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/frodo1344aes/heap_probe.server.jsonl) |
| frodo1344aes | client | 3 | 670,688 | 922,840 | 252,152 | 451,432 | 899 | 744,768 | 0 | [raw/tls/rtt_0ms/frodo1344aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/frodo1344aes/heap_probe.client.jsonl) |
| p521_frodo1344aes | server | 3 | 817,280 | 981,600 | 164,320 | 504,912 | 1,604 | 850,048 | 0 | [raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.server.jsonl) |
| p521_frodo1344aes | client | 3 | 815,552 | 1,075,336 | 259,784 | 640,352 | 3,004 | 896,384 | 0 | [raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_frodo1344aes/heap_probe.client.jsonl) |
| frodo1344shake | server | 3 | 684,752 | 841,856 | 157,088 | 938,800 | 1,254 | 710,944 | 0 | [raw/tls/rtt_0ms/frodo1344shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/frodo1344shake/heap_probe.server.jsonl) |
| frodo1344shake | client | 3 | 670,688 | 922,840 | 252,152 | 1,015,512 | 1,569 | 744,752 | 0 | [raw/tls/rtt_0ms/frodo1344shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/frodo1344shake/heap_probe.client.jsonl) |
| p521_frodo1344shake | server | 3 | 817,296 | 981,632 | 164,304 | 1,069,280 | 2,276 | 850,080 | 0 | [raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.server.jsonl](raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.server.jsonl) |
| p521_frodo1344shake | client | 3 | 815,536 | 1,075,272 | 259,720 | 1,204,312 | 3,674 | 896,320 | 0 | [raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.client.jsonl](raw/tls/rtt_0ms/p521_frodo1344shake/heap_probe.client.jsonl) |


Scope: per-handshake malloc-family heap allocations only (`libmemcount` LD_PRELOAD, single-threaded); initialization allocations before the marker are baseline, not per-handshake; `timing_instrumented=true` records are excluded from timing statistics. Server and client are joined on `connection_index`; both sides must be valid, `phase=measure`, `ok`, and `timing_instrumented=true`. Warmup and invalid attempts are excluded and counted in `Excluded attempts` / `errors`. `heap_peak_delta_bytes` is the S_mem_heap numerator; client-side ratios are retained in `summary.json`.

### 9.3 Long-run RSS trend (0 ms, per-handshake trace)

| Group | Role | Scenario | Source | Trace n | First (KiB) | Last (KiB) | Max (KiB) | Delta (KiB) | Retained % | Slope (KiB/handshake) | Process baseline (KiB) | Process peak (KiB) | Process end (KiB) | Source file |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x25519 | server | rtt_0ms | long_run | 100 | 8,804 | 8,804 | 8,804 | 0 | +0.00% | 0.0000 | 8,216 | 8,804 | 8,804 | [raw/tls/rtt_0ms/x25519/long_run.server.jsonl](raw/tls/rtt_0ms/x25519/long_run.server.jsonl) |
| x25519 | client | rtt_0ms | long_run | 100 | 8,788 | 8,788 | 8,788 | 0 | +0.00% | 0.0000 | 8,100 | 8,788 | 8,788 | [raw/tls/rtt_0ms/x25519/long_run.client.jsonl](raw/tls/rtt_0ms/x25519/long_run.client.jsonl) |
| bikel1 | server | rtt_0ms | long_run | 100 | 9,224 | 9,240 | 9,240 | 16 | +0.17% | 0.2249 | 8,272 | 9,240 | 9,240 | [raw/tls/rtt_0ms/bikel1/long_run.server.jsonl](raw/tls/rtt_0ms/bikel1/long_run.server.jsonl) |
| bikel1 | client | rtt_0ms | long_run | 100 | 9,088 | 9,092 | 9,092 | 4 | +0.04% | 0.0306 | 8,124 | 9,092 | 9,092 | [raw/tls/rtt_0ms/bikel1/long_run.client.jsonl](raw/tls/rtt_0ms/bikel1/long_run.client.jsonl) |
| p256_bikel1 | server | rtt_0ms | long_run | 100 | 9,232 | 9,456 | 9,456 | 224 | +2.43% | 2.2022 | 8,176 | 9,456 | 9,456 | [raw/tls/rtt_0ms/p256_bikel1/long_run.server.jsonl](raw/tls/rtt_0ms/p256_bikel1/long_run.server.jsonl) |
| p256_bikel1 | client | rtt_0ms | long_run | 100 | 9,280 | 9,512 | 9,512 | 232 | +2.50% | 2.3290 | 8,168 | 9,512 | 9,512 | [raw/tls/rtt_0ms/p256_bikel1/long_run.client.jsonl](raw/tls/rtt_0ms/p256_bikel1/long_run.client.jsonl) |
| bikel3 | server | rtt_0ms | long_run | 100 | 9,188 | 9,200 | 9,200 | 12 | +0.13% | 0.1091 | 8,216 | 9,200 | 9,200 | [raw/tls/rtt_0ms/bikel3/long_run.server.jsonl](raw/tls/rtt_0ms/bikel3/long_run.server.jsonl) |
| bikel3 | client | rtt_0ms | long_run | 100 | 9,220 | 9,220 | 9,220 | 0 | +0.00% | 0.0000 | 8,168 | 9,220 | 9,220 | [raw/tls/rtt_0ms/bikel3/long_run.client.jsonl](raw/tls/rtt_0ms/bikel3/long_run.client.jsonl) |
| p384_bikel3 | server | rtt_0ms | long_run | 100 | 9,464 | 9,720 | 9,720 | 256 | +2.70% | 2.5429 | 8,272 | 9,720 | 9,720 | [raw/tls/rtt_0ms/p384_bikel3/long_run.server.jsonl](raw/tls/rtt_0ms/p384_bikel3/long_run.server.jsonl) |
| p384_bikel3 | client | rtt_0ms | long_run | 100 | 9,444 | 9,692 | 9,692 | 248 | +2.63% | 2.5144 | 8,132 | 9,692 | 9,692 | [raw/tls/rtt_0ms/p384_bikel3/long_run.client.jsonl](raw/tls/rtt_0ms/p384_bikel3/long_run.client.jsonl) |
| hqc256 | server | rtt_0ms | long_run | 100 | 9,656 | 9,676 | 9,676 | 20 | +0.21% | 0.2514 | 8,272 | 9,676 | 9,676 | [raw/tls/rtt_0ms/hqc256/long_run.server.jsonl](raw/tls/rtt_0ms/hqc256/long_run.server.jsonl) |
| hqc256 | client | rtt_0ms | long_run | 100 | 9,508 | 9,508 | 9,508 | 0 | +0.00% | 0.0000 | 8,156 | 9,508 | 9,508 | [raw/tls/rtt_0ms/hqc256/long_run.client.jsonl](raw/tls/rtt_0ms/hqc256/long_run.client.jsonl) |
| kyber512 | server | rtt_0ms | long_run | 100 | 9,292 | 9,296 | 9,296 | 4 | +0.04% | 0.0598 | 8,260 | 9,296 | 9,296 | [raw/tls/rtt_0ms/kyber512/long_run.server.jsonl](raw/tls/rtt_0ms/kyber512/long_run.server.jsonl) |
| kyber512 | client | rtt_0ms | long_run | 100 | 9,304 | 9,308 | 9,308 | 4 | +0.04% | 0.0114 | 8,160 | 9,308 | 9,308 | [raw/tls/rtt_0ms/kyber512/long_run.client.jsonl](raw/tls/rtt_0ms/kyber512/long_run.client.jsonl) |
| p256_kyber512 | server | rtt_0ms | long_run | 100 | 9,568 | 9,784 | 9,784 | 216 | +2.26% | 2.2268 | 8,268 | 9,784 | 9,784 | [raw/tls/rtt_0ms/p256_kyber512/long_run.server.jsonl](raw/tls/rtt_0ms/p256_kyber512/long_run.server.jsonl) |
| p256_kyber512 | client | rtt_0ms | long_run | 100 | 9,504 | 9,728 | 9,728 | 224 | +2.36% | 2.2378 | 8,128 | 9,728 | 9,728 | [raw/tls/rtt_0ms/p256_kyber512/long_run.client.jsonl](raw/tls/rtt_0ms/p256_kyber512/long_run.client.jsonl) |
| kyber768 | server | rtt_0ms | long_run | 100 | 9,352 | 9,356 | 9,356 | 4 | +0.04% | 0.0522 | 8,212 | 9,356 | 9,356 | [raw/tls/rtt_0ms/kyber768/long_run.server.jsonl](raw/tls/rtt_0ms/kyber768/long_run.server.jsonl) |
| kyber768 | client | rtt_0ms | long_run | 100 | 9,244 | 9,248 | 9,248 | 4 | +0.04% | 0.0576 | 8,092 | 9,248 | 9,248 | [raw/tls/rtt_0ms/kyber768/long_run.client.jsonl](raw/tls/rtt_0ms/kyber768/long_run.client.jsonl) |
| p384_kyber768 | server | rtt_0ms | long_run | 100 | 9,468 | 9,720 | 9,720 | 252 | +2.66% | 2.5296 | 8,256 | 9,720 | 9,720 | [raw/tls/rtt_0ms/p384_kyber768/long_run.server.jsonl](raw/tls/rtt_0ms/p384_kyber768/long_run.server.jsonl) |
| p384_kyber768 | client | rtt_0ms | long_run | 100 | 9,452 | 9,708 | 9,708 | 256 | +2.71% | 2.6178 | 8,128 | 9,708 | 9,708 | [raw/tls/rtt_0ms/p384_kyber768/long_run.client.jsonl](raw/tls/rtt_0ms/p384_kyber768/long_run.client.jsonl) |
| kyber1024 | server | rtt_0ms | long_run | 100 | 9,400 | 9,420 | 9,420 | 20 | +0.21% | 0.1443 | 8,212 | 9,420 | 9,420 | [raw/tls/rtt_0ms/kyber1024/long_run.server.jsonl](raw/tls/rtt_0ms/kyber1024/long_run.server.jsonl) |
| kyber1024 | client | rtt_0ms | long_run | 100 | 9,424 | 9,436 | 9,436 | 12 | +0.13% | 0.0973 | 8,144 | 9,436 | 9,436 | [raw/tls/rtt_0ms/kyber1024/long_run.client.jsonl](raw/tls/rtt_0ms/kyber1024/long_run.client.jsonl) |
| p521_kyber1024 | server | rtt_0ms | long_run | 100 | 9,504 | 9,780 | 9,780 | 276 | +2.90% | 2.8141 | 8,220 | 9,780 | 9,780 | [raw/tls/rtt_0ms/p521_kyber1024/long_run.server.jsonl](raw/tls/rtt_0ms/p521_kyber1024/long_run.server.jsonl) |
| p521_kyber1024 | client | rtt_0ms | long_run | 100 | 9,512 | 9,812 | 9,812 | 300 | +3.15% | 2.9086 | 8,136 | 9,812 | 9,812 | [raw/tls/rtt_0ms/p521_kyber1024/long_run.client.jsonl](raw/tls/rtt_0ms/p521_kyber1024/long_run.client.jsonl) |


`Source=long_run` is the dedicated 0 ms long-run trace; `Source=timing_rss_trace` is the fallback when no long-run trace exists and the timing run recorded `rss_kib`. Trend statistics use valid measured records; `Delta = last - first`, `Retained % = Delta/first`, and the slope is an ordinary least-squares fit over the per-handshake index. A small or zero slope indicates a stable RSS; a large positive slope with high retention points to growth over the run. Process baseline/peak/end come from the long-run process JSON (or the timing process JSON for the `timing_rss_trace` fallback).

_Note:_ 80 group(s) without a dedicated long-run trace have only the shorter timing-run `rss_kib` fallback (source `timing_rss_trace`); it is retained in `summary.json` (`memory.tls.<group>.rss_trend`) and in `summary.csv` as `memory.timing_rss.*`, but is omitted from this table to avoid conflating a short timing trace with the long-run trend.

Observed long-run RSS change ranges from 0 KiB (`x25519` server) to 300 KiB (`p521_kyber1024` client) across the displayed traces. These are observed trace deltas for this run only.

### 9.4 KEM memory summary

KEM process RSS is available for 44 algorithm(s) and heap-probe data for 44 algorithm(s); static sizes are listed in §7.2. Heap deltas (bytes) are the per-operation allocations inside the KEM call, process RSS (KiB) is the whole single-algorithm process, and static sizes are algorithm constants — see the corresponding tables for the actual values.

## 10. Performance counters (perf)

`perf` hardware counters are **unavailable** for this run: perf stat failed (exit 2): WARNING: perf not found for kernel 6.18.33.2-microsoft.

No cycle/instruction counts are reported and none were fabricated. This does not affect timing stats or TLS CPU metrics; `perf` is an optional enhancement and its unavailability is a documented graceful degradation (common in WSL2 where matching `linux-tools` are unavailable).

## 11. Limitations

- **Non-formal environment:** data class `development-validation`, environment `wsl2`. Virtualised/WSL2/container/Windows results are development validation only and are not comparable to formal bare-metal/VM measurements.
- **Pinned pre-release toolchain:** OpenSSL 3.2.0-alpha2, liboqs 0.7.2, oqs-provider 0.4.0. Kyber is round-3 Kyber, not FIPS-203 ML-KEM; HQC/BIKE are round-3-era versions. Results do not characterize current standardised algorithms or newer provider implementations.
- **TLS scope:** TLS 1.3 only, fixed cipher suite `TLS_AES_128_GCM_SHA256`, fixed ECDSA P-256 self-signed certificate and `ecdsa_secp256r1_sha256` signature, one target group per invocation, single serial connection per handshake, no client auth, no resumption/tickets/early data. Signature, record-layer and application-data costs are out of scope; only key establishment/handshake is measured.
- **RTT scenarios:** `rtt_0ms` is loopback with measured actual RTT; `rtt_50ms` uses isolated netns/veth + netem where available. Netem delay accuracy, scheduler/CPU frequency effects and virtualisation add variance; actual RTT and tolerance are recorded and shown above. A skipped scenario is never fabricated.
- **CPU affinity / host state:** client/server pinning is recorded from process JSON and metadata; if CPUs were unavailable or unpinned, a warning is recorded. Frequency scaling, SMT siblings, background load and governor state are not fully controlled.
- **Heap probe:** `libmemcount` covers malloc-family heap allocations only, in a single-threaded LD_PRELOAD process; stack, mmap/other allocators, shared-library data, kernel memory and provider-internal caches outside the window are not counted. Initialization before the measurement marker is baseline. Probe timings are instrumented and excluded from timing stats.
- **RSS attribution:** process RSS includes shared libraries and runtime; valid only for single-algorithm / single-group processes (recorded via `rss.valid`). Peak RSS is read from `/proc/self/status` `VmHWM` (falling back to `getrusage` `ru_maxrss` when `VmHWM` is unavailable) because WSL2/container kernels can inherit `ru_maxrss` across fork+exec and over-report child peaks; the actual source is recorded in process JSON `rss.source`. RSS peak/deltas are coarse (KiB, page granularity) and depend on allocator behaviour and environment setup.
- **Long-run RSS:** per-handshake `rss_kib` trace at 0 ms; short traces or allocator caching can mask slow growth. Slope is a simple least-squares fit, not a leak detector; slope/retained values are descriptive.
- **Failure semantics:** only valid measured handshakes enter timing/bytes/CPU stats; HRR, resumption, wrong group/version, timeouts and check failures are excluded and counted. Failed or skipped groups never receive finite slowdowns. Error buckets are mutually exclusive per `connection_index` with priority timeout → HRR → resumed → wrong group → wrong version → failed → other.
- **Extra-RTT / large-message classification:** at scenarios with measured RTT ≥ `min_measured_rtt_ms` (5 ms) a handshake whose client median exceeds `threshold_rtt_multiple` (1.5) × measured RTT is classified `large_message` and receives no finite slowdown ratio at that scenario. The pattern is a transport/large-message effect (large handshake flights; likely TCP segmentation, Nagle and delayed-ACK interactions) — TLS 1.3 completed with no HRR and one key share. The 1.5× threshold cleanly separated the observed clusters in this run (see §8.3), but it is a heuristic: boundary groups or different RTT settings/TCP stacks could shift observed_rtts; raw timings, bytes and TCP statistics are retained for recomputation, and the 0 ms scenario remains valid for all groups because the test is inapplicable there.
- **Statistics:** R7 linear-interpolation quantiles over the measured samples; adaptive sampling bounded by iterations/time budget. Small n (especially after exclusions) makes p99/mean unstable; n is always reported. No confidence intervals or significance tests are computed.
- **Baseline and isolation:** slowdown ratios are only meaningful within this run/profile/scenario against its own baseline group. P-256 is a secondary baseline, not the denominator. Absolute times from different profiles/data classes are never combined.
- **`perf`:** optional hardware counters; unavailable in this run if reported above. TLS CPU time is the primary CPU metric.

## 12. Figures

- [kem_timing.png](figures/kem_timing.png) — KEM per-operation median duration (ns, log scale).
- [kem_memory.png](figures/kem_memory.png) — KEM memory views separated: static sizes, per-operation heap peak delta, process RSS delta.
- [tls_timing_rtt_0ms.png](figures/tls_timing_rtt_0ms.png) — TLS handshake duration (client median/p95 and server median) per group, log scale; `*` marks large_message/extra-RTT groups (timings shown, no finite slowdown).
- [tls_slowdowns_rtt_0ms.png](figures/tls_slowdowns_rtt_0ms.png) — TLS slowdown ratios vs baseline per group (S_time; CPU/bytes; RSS/heap where available); large_message/extra-RTT groups are excluded (no finite S_*).
- [tls_timing_rtt_50ms.png](figures/tls_timing_rtt_50ms.png) — TLS handshake duration (client median/p95 and server median) per group, log scale; `*` marks large_message/extra-RTT groups (timings shown, no finite slowdown).
- [tls_slowdowns_rtt_50ms.png](figures/tls_slowdowns_rtt_50ms.png) — TLS slowdown ratios vs baseline per group (S_time; CPU/bytes; RSS/heap where available); large_message/extra-RTT groups are excluded (no finite S_*).
- [tls_memory.png](figures/tls_memory.png) — TLS process RSS peak and per-handshake heap peak delta per group.
- [tls_rss_trend.png](figures/tls_rss_trend.png) — Long-run RSS trace per handshake (KiB) for server and client.

Every figure carries a data-class label; figures are generated only from this run's data and never merge profiles or data classes. KEM/timing plots use a log scale where noted. No figure is drawn for a scenario without valid measured data.

## 13. Warnings

No warnings were recorded during aggregation.

## 14. Raw artifacts and reproducibility

| Artifact | Contents |
| --- | --- |
| [summary.json](summary.json) | canonical structured summary (all stats, raw arrays, memory, warnings) |
| [summary.csv](summary.csv) | tidy long-format metrics table |
| [slowdowns.csv](slowdowns.csv) | one row per group/scenario with S_* ratios and status |
| [metadata.json](metadata.json) | environment, toolchain, RTT actuals, selection, perf |
| [manifest.json](manifest.json) | raw file manifest (roles/hashes/counts) |
| [config.snapshot/bench.yaml](config.snapshot/bench.yaml) | config snapshot used for this run |
| [config.snapshot/bench.run-time.yaml](config.snapshot/bench.run-time.yaml) | verbatim run-time bench.yaml snapshot (before the analysis-policy update) |
| [config.snapshot/ANALYSIS_POLICY_NOTE.md](config.snapshot/ANALYSIS_POLICY_NOTE.md) | post-run analysis-policy update note (provenance; raw untouched) |
| [config.snapshot/algorithms.yaml](config.snapshot/algorithms.yaml) | algorithm/group inventory snapshot |
| [config.snapshot/toolchains.yaml](config.snapshot/toolchains.yaml) | toolchain profile snapshot |
| [raw/kem](raw/kem) | raw KEM JSONL, process JSON, perf logs |
| [raw/tls](raw/tls) | raw TLS timing/heap_probe/long_run JSONL + process JSON per scenario/group |
| [logs](logs) | run/discovery/netem logs |
| [figures](figures) | generated figures |


**Analysis-policy provenance:** the run-time config snapshot was superseded post-run by an analysis-policy update (see `config.snapshot/ANALYSIS_POLICY_NOTE.md` and metadata `post_run_analysis_policy_update`); raw data was not modified. This report was generated from raw data plus the updated analysis policy snapshot.

**Reproduce this analysis** (raw files + config snapshots must be present):

```bash
PYTHONPATH=python python3 -m pqbench.analysis --run-dir 20261215T132036Z-wsl2-validation
# or: ./pqbench analyze --run-dir 20261215T132036Z-wsl2-validation
```

Raw JSONL, process JSON and logs are retained untouched by aggregation; `summary.json`, `summary.csv`, `slowdowns.csv`, `report.md` and `figures/` are regenerated deterministically from raw + config snapshots and metadata (only `generated_at_utc` and figure render metadata change).

---

*Generated by `pqbench.analysis` from raw data + metadata; schema `1.0`. Data class: `development-validation` (formal_data=false), profile `oqs-3.2.0-alpha2__oqsprov-0.4.0`, run `20261215T132036Z-wsl2-validation`. Run id and generated-at timestamp: `20261215T132036Z-wsl2-validation` / 2026-12-15T13:55:45Z.*
