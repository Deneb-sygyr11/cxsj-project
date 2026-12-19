# Data schema, run directory and CLI reference

This document is the end-user reference for the platform's on-disk data
format (**schema version `1.0`**), run-directory layout, summary/CSV formats,
CLI exit codes and verification tools. It matches the actual implementation in
`src/common/`, `src/kem_bench/`, `src/tls_bench/`, `python/pqbench/` and
`scripts/verify_run.py`.

- For *what the numbers mean*, see [`METHODOLOGY.md`](METHODOLOGY.md).
- For the delivered run and real result excerpts, see [`RESULTS.md`](RESULTS.md).
- For building/running, see [`README.md`](../README.md) and [`BUILD.md`](BUILD.md).

---

## 1. Conventions

| Convention | Rule |
|---|---|
| Schema version | `"schema_version": "1.0"` on every raw record, process JSON, metadata, manifest, inventory and summary. |
| Encoding | UTF-8, LF line endings. Raw JSONL has one JSON object per line; lines are written/flushed as samples are taken (a crashed run keeps prior lines). |
| Units | Durations, CPU times, connect times: **nanoseconds** (`*_ns`). Static key/ciphertext/shared-secret sizes and heap counters: **bytes**. Process RSS: **KiB** in raw JSON/`summary.json` (`*_kib`); **bytes** (KiB × 1024) in `summary.csv` memory rows. Handshake bytes: bytes. TCP RTT: microseconds (`tcp_rtt_us`). |
| Missing/failed values | JSON `null` (never `0`, never a sentinel). CSV: empty cell. A status/reason field explains why. |
| Booleans | JSON `true`/`false` (never 0/1). |
| Timestamps | ISO-8601 UTC `YYYY-MM-DDTHH:MM:SSZ`. Run ids: compact UTC timestamp + environment/data class + optional profile tag, e.g. `20261215T134500Z-wsl2-validation`. |
| IDs | `run_id` is recorded in every raw record/process JSON; `profile` names the toolchain profile (`oqs-3.2.0-alpha2__oqsprov-0.4.0`); `environment_class` is one of `linux-baremetal`, `linux-vm`, `wsl2`, `container`, `windows-dev`, `unknown`. |
| Status | `ok` / `failed` / `unsupported` / `skipped` at group/algorithm level; `ok` plus failure-specific strings on TLS samples (see §3.4). |
| Raw data is the source of truth | Raw JSONL + config snapshots + metadata are retained; `./pqbench analyze --run-dir DIR` recomputes summary/CSV/report/figures from raw data. |
| No secrets | Raw records/process JSON/metadata contain no key material. The test-only TLS private key lives in the run's `certs/` directory. |

Benchmark-level record kinds:

| `record_type` | Where | Meaning |
|---|---|---|
| `sample` | `*.jsonl` | One timing sample or memory-probe sample. |
| `validation` | `raw/kem/<algo>/timing.jsonl` (and memory/self-test) | KEM correctness self-test evidence; never a timing sample. |
| `process` | `*.process.json` | Process metadata (RSS/CPU/affinity/argv/details/exit code). |
| `run_metadata` | `metadata.json` | Full run/environment/toolchain/config/selection metadata. |
| `manifest` | `manifest.json` | File inventory with roles, SHA-256 hashes and record counts. |
| `orchestrator_failure` | optional `failure.json` | Orchestrator-level failure preventing a pair/algorithm run (see §5). |
| `rtt_measurement` | `raw/rtt/<scenario>.json` | Measured RTT for a scenario (see §6). |

---

## 2. Run directory layout

Default: `results/<run-id>/`. `--output-dir DIR` selects the run directory
directly; an existing non-empty directory is not overwritten unless `--force`
is given (which clears known run artifacts). Default run id:
`<YYYYMMDDTHHMMSSZ>-<env>-<validation|formal>` (non-default profile appends a
short profile tag), e.g. `20261215T134500Z-wsl2-validation`.

```
results/<run-id>/
├── metadata.json                     full env/profile/toolchain/config/RTT/affinity/perf metadata
├── manifest.json                     files with roles, SHA-256, record counts
├── config.snapshot/
│   ├── toolchains.yaml               verbatim copy of config/toolchains.yaml
│   ├── bench.yaml                    config/bench.yaml used for analysis (may include a later
│   │                                 analysis-only policy update; see bench.run-time.yaml)
│   ├── bench.run-time.yaml           verbatim copy of config/bench.yaml as snapshotted at run start
│   │                                 (present when a post-run analysis-only policy update occurred)
│   ├── ANALYSIS_POLICY_NOTE.md       note describing an analysis-only config policy update
│   │                                 (diff, hashes, "raw data untouched" evidence; when applicable)
│   ├── algorithms.yaml               verbatim copy of config/algorithms.yaml (if present)
│   ├── algorithms.overrides.yaml     verbatim copy of config/algorithms.overrides.yaml
│   └── algorithms.overrides.local.yaml  (if a local override file was used)
├── raw/
│   ├── kem/<algorithm>/
│   │   ├── timing.jsonl              validation record + warmup/measure samples
│   │   ├── timing.process.json
│   │   ├── memory.jsonl              memory-probe samples (heap_* + rss_kib)
│   │   ├── memory.process.json
│   │   ├── perf.log                  (optional, only if perf was available)
│   │   ├── perf/…                    (optional auxiliary perf data)
│   │   ├── failure.json              (optional; failed KEM runs)
│   │   └── memory.failure.json       (optional; failed memory-probe run)
│   ├── tls/<scenario>/<group>/
│   │   ├── timing.client.jsonl
│   │   ├── timing.server.jsonl
│   │   ├── timing.client.process.json
│   │   ├── timing.server.process.json
│   │   ├── heap_probe.client.jsonl   LD_PRELOAD memory probe (rtt_0ms)
│   │   ├── heap_probe.server.jsonl
│   │   ├── heap_probe.client.process.json
│   │   ├── heap_probe.server.process.json
│   │   ├── long_run.client.jsonl     RSS growth trace (representative groups, rtt_0ms)
│   │   ├── long_run.server.jsonl
│   │   ├── long_run.client.process.json
│   │   ├── long_run.server.process.json
│   │   ├── failure.json              (optional; timing pair failure)
│   │   ├── heap_probe.failure.json   (optional; heap-probe pair failure)
│   │   └── long_run.failure.json     (optional; long-run pair failure)
│   └── rtt/<scenario>.json           measured RTT block (rtt_measurement)
├── summary.json                      canonical structured summary
├── summary.csv                       tidy long-format metrics
├── slowdowns.csv                     one row per scenario/group with S_* ratios
├── report.md                         human-readable auto report (data-class warning, tables, limitations)
├── figures/                          PNG figures (when matplotlib available)
│   ├── kem_timing.png
│   ├── kem_memory.png
│   ├── tls_timing_<scenario>.png
│   ├── tls_slowdowns_<scenario>.png
│   ├── tls_memory.png
│   └── tls_rss_trend.png
├── certs/
│   ├── cert.pem                      test-only self-signed ECDSA P-256 cert
│   ├── key.pem                       test-only private key (never use outside the benchmark)
│   └── cert.meta.json                subject/curve/sigalg/fingerprint metadata
└── logs/
    ├── run.log                       orchestration log
    ├── discovery/…                   discovery/smoke logs
    ├── kem/…                         KEM runner logs
    ├── tls/…                         per-scenario/group server/client logs
    ├── netem_setup.log, netem_teardown.log   (rtt_50ms)
    ├── ping_<scenario>.log           raw ping output for RTT measurement
    └── perf_probe.log                perf probe/availability output
```

Notes:

- Layout is **canonical and stable**: raw KEM data under `raw/kem/<algo>/`,
  raw TLS timing/heap-probe/long-run data under
  `raw/tls/<scenario>/<group>/` with `{timing,heap_probe,long_run}.{client,server}.{jsonl,process.json}`.
  A legacy `raw/tls_memory/` path is recognised by the manifest scanner but
  the current pipeline writes heap-probe/long-run under `raw/tls/...`.
- The manifest lists every file with its role, context (scenario/group/
  algorithm), size, SHA-256, and per-JSONL record counts; aggregation scans
  the canonical layout and uses the manifest for validation.
- `failure.json` is written only for **orchestrator-level** failures that
  prevent a run (e.g. server did not start, pair aborted). Ordinary handshake
  or KEM correctness failures are in raw JSONL records and are summarized in
  `summary.json`/`report.md`.
- Figures are skipped silently if matplotlib is unavailable; the report notes
  it.
- A normal full run has no `failure.json`; its absence is not an error.

---

## 3. Raw JSONL records

### 3.1 Common fields (every KEM/TLS sample and validation record)

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | `"1.0"` |
| `record_type` | string | `"sample"` or `"validation"` |
| `benchmark` | string | `"kem"` or `"tls"` |
| `run_id` | string | Run identifier |
| `profile` | string | Toolchain profile |
| `environment_class` | string | `linux-baremetal`/`linux-vm`/`wsl2`/`container`/`windows-dev`/`unknown` |
| `tool_version` | string | Harness/tool version (e.g. `"1.0.0"`) |
| `algorithm` | string | KEM algorithm for KEM records; for TLS the KEM algorithm name behind the group (e.g. `"Kyber768"`, `"X25519"`) |
| `group` | string \| null | TLS group (e.g. `"kyber768"`, `"p384_kyber768"`, `"x25519"`); `null` for KEM primitive records |
| `family` | string | `lattice` / `code` / `classical` / `unknown` |
| `category` | string | `pure_pq` / `hybrid` / `baseline` |
| `classical_component` | string \| null | Classical component of a hybrid/baseline group (`"X25519"`, `"P-256"`, `"P-384"`, `"P-521"`, `"X448"`); `null` for pure-PQ/KEM |
| `operation` | string | KEM: `keygen`, `encaps`, `decaps`, or `self_test` (validation); TLS: `tls_handshake` |
| `scenario` | string | KEM: `primitive`; TLS: scenario id (`rtt_0ms`, `rtt_50ms`, …) |
| `role` | string | `single` (KEM), `client` / `server` (TLS) |
| `phase` | string | `warmup` / `measure` / `validation` |
| `sample_index` | int | Index within the phase (0-based; validation = 0) |
| `connection_index` | int \| null | TLS: connection index 0..W+N−1 (same on client and server); KEM: `null` |
| `duration_ns` | int \| null | Wall-clock duration in ns (see §4 of METHODOLOGY); `null` on failure |
| `cpu_ns` | int \| null | Process CPU time in ns over the measured span; `null` on failure |
| `status` | string | `"ok"` or a failure status (see §3.4) |
| `ok` | bool | `true` iff status is `ok` and all required checks pass |
| `error` | string \| null | Human-readable error on failure; `null` otherwise |

`ok == true` iff `status == "ok"` and all required checks pass.

### 3.2 KEM records

Additional fields on KEM **sample** records:

| Field | Type | Description |
|---|---|---|
| `checks` | object | `{"ss_equal": true}` when verification ran; `{}` if `--no-verify` (not used in production runs) |
| `budget_exhausted` | bool | `true` if the sample was the last one before the time budget stopped sampling (per-sample flag; see process `details` for the operation-level flag) |
| `public_key_bytes`, `secret_key_bytes`, `ciphertext_bytes`, `shared_secret_bytes` | int | Static algorithm sizes (also on validation records) |
| `timing_instrumented` | bool | `true` for memory-probe samples; `false` for timing samples |
| `heap_baseline_bytes`, `heap_peak_bytes`, `heap_peak_delta_bytes`, `heap_alloc_bytes_total`, `heap_alloc_count`, `heap_free_bytes_total`, `heap_live_bytes_after` | int | Present **only** for memory-probe samples (`--memory-probe` with `libmemcount` preloaded) |
| `rss_kib` | int | Present for memory-probe samples (VmRSS sampled immediately after marker end); absent on timing samples |

KEM **validation** records:

- `record_type: "validation"`, `operation: "self_test"`, `phase: "validation"`, `sample_index: 0`, `connection_index: null`, `role: "single"`, `scenario: "primitive"`.
- `checks`: `{"keypair_ok": bool, "encaps_ok": bool, "decaps_ok": bool, "ss_equal": bool, "sizes_match": bool}`.
- `status: "ok"|"failed"`, `ok`, `error`, sizes, `timing_instrumented: false`, `budget_exhausted: false`.
- A failed validation is fatal (exit 4). Validation records are correctness evidence only and are never mixed into timing/memory statistics.

**Example — real KEM records** (from a minimal `kem_bench --algorithm Kyber768 --warmup 1 --iterations 2` schema smoke invocation; values are illustrative schema samples, **not** the benchmark results):

```json
{"schema_version":"1.0","record_type":"validation","benchmark":"kem","run_id":"schema-smoke","profile":"oqs-3.2.0-alpha2__oqsprov-0.4.0","environment_class":"wsl2","tool_version":"1.0.0","algorithm":"Kyber768","group":null,"family":"lattice","category":"pure_pq","classical_component":null,"operation":"self_test","scenario":"primitive","role":"single","phase":"validation","sample_index":0,"connection_index":null,"duration_ns":1252098,"cpu_ns":1252710,"status":"ok","ok":true,"error":null,"checks":{"keypair_ok":true,"encaps_ok":true,"decaps_ok":true,"ss_equal":true,"sizes_match":true},"budget_exhausted":false,"public_key_bytes":1184,"secret_key_bytes":2400,"ciphertext_bytes":1088,"shared_secret_bytes":32,"timing_instrumented":false}
{"schema_version":"1.0","record_type":"sample","benchmark":"kem","run_id":"schema-smoke","profile":"oqs-3.2.0-alpha2__oqsprov-0.4.0","environment_class":"wsl2","tool_version":"1.0.0","algorithm":"Kyber768","group":null,"family":"lattice","category":"pure_pq","classical_component":null,"operation":"keygen","scenario":"primitive","role":"single","phase":"measure","sample_index":0,"connection_index":null,"duration_ns":9686,"cpu_ns":9406,"status":"ok","ok":true,"error":null,"checks":{"ss_equal":true},"budget_exhausted":false,"public_key_bytes":1184,"secret_key_bytes":2400,"ciphertext_bytes":1088,"shared_secret_bytes":32,"timing_instrumented":false}
```

**Example — real KEM memory-probe sample** (same invocation with `--memory-probe` and `LD_PRELOAD=build/bench/bin/libmemcount.so`):

```json
{"schema_version":"1.0","record_type":"sample","benchmark":"kem","run_id":"schema-smoke","profile":"oqs-3.2.0-alpha2__oqsprov-0.4.0","environment_class":"wsl2","tool_version":"1.0.0","algorithm":"Kyber768","group":null,"family":"lattice","category":"pure_pq","classical_component":null,"operation":"encaps","scenario":"primitive","role":"single","phase":"measure","sample_index":0,"connection_index":null,"duration_ns":12155,"cpu_ns":11948,"status":"ok","ok":true,"error":null,"checks":{"ss_equal":true},"budget_exhausted":false,"public_key_bytes":1184,"secret_key_bytes":2400,"ciphertext_bytes":1088,"shared_secret_bytes":32,"timing_instrumented":true,"heap_baseline_bytes":593808,"heap_peak_bytes":594648,"heap_peak_delta_bytes":840,"heap_alloc_bytes_total":3912,"heap_alloc_count":9,"heap_free_bytes_total":3912,"heap_live_bytes_after":593808,"rss_kib":6672}
```

### 3.3 TLS records

Additional fields on TLS **sample** records (client and server; fields that
are not applicable to a role are `null`):

| Field | Type | Description |
|---|---|---|
| `tcp_connect_ns` | int \| null | Client: around `connect()` (TCP establishment only); server: `null` |
| `tcp_connect_cpu_ns` | int \| null | Client: process CPU over the connect span; server: `null` |
| `total_wall_ns` | int \| null | Client: from before TCP connect to after TLS handshake; server: `null` |
| `tls_version` | string \| null | Negotiated version, e.g. `"TLSv1.3"` |
| `cipher_suite` | string \| null | Negotiated cipher, e.g. `"TLS_AES_128_GCM_SHA256"` |
| `negotiated_group` | string \| null | Negotiated group name (e.g. `"kyber768"`) |
| `negotiated_group_native` | string \| null | OpenSSL's native name for the negotiated group |
| `expected_group` | string | Target group requested for this invocation |
| `server_selected_group` | string \| null | Group the server selected (server-side view) |
| `session_reused` | bool \| null | Must be `false` on valid samples |
| `early_data` | bool \| null | Must be `false` |
| `hrr` | bool | HelloRetryRequest detected; must be `false` |
| `clienthello_count`, `serverhello_count` | int | Handshake message counts; `clienthello_count > 1` ⇒ HRR |
| `client_key_shares`, `server_key_shares` | int \| null | Number of key-share entries; must be `1` each |
| `client_supported_groups` | int \| null | Number of supported_groups entries in ClientHello |
| `client_key_share_group_id`, `server_selected_group_id` | int \| null | Wire group IDs |
| `new_session_tickets` | int | Must be `0` |
| `handshake_messages` | int | Count of handshake messages seen by the message callback |
| `clienthello_bytes` | int \| null | ClientHello handshake message size (includes 4-byte handshake header) |
| `handshake_message_bytes` | int | Sum of handshake message lengths both directions |
| `handshake_wire_bytes_in`, `handshake_wire_bytes_out`, `handshake_wire_bytes` | int \| null | Counting-BIO bytes during handshake; `handshake_wire_bytes = in + out` (`wire` scope) |
| `bytes_scope` | string \| null | `"wire"` or `"handshake_messages"` (fallback; scopes never mixed) |
| `tcp_segs_in`, `tcp_segs_out` | int \| null | Client `TCP_INFO` segments; `null` if unavailable/server |
| `tcp_rtt_us` | int \| null | Client `TCP_INFO` smoothed RTT in µs; `null` if unavailable/server |
| `extra_rtts` | int | `1` if HRR else `0` (TCP retransmissions are not counted) |
| `cert_verify_ok` | bool \| null | Client: certificate verified OK; server: `null` |
| `checks` | object | See below |
| `rss_kib` | int | Process VmRSS sampled after the connection (present on all TLS samples) |
| `timing_instrumented` | bool | `true` in heap-probe runs; `false` in timing/long-run runs |
| heap fields | int | `heap_baseline_bytes`, `heap_peak_bytes`, `heap_peak_delta_bytes`, `heap_alloc_bytes_total`, `heap_alloc_count`, `heap_free_bytes_total`, `heap_live_bytes_after` — present only when `--memory-probe` (heap-probe runs) |

TLS `checks` object:

```json
{"handshake_ok": true, "tls_version_ok": true, "cipher_ok": true,
 "group_ok": true, "single_group": true, "single_key_share": true,
 "server_key_share_ok": true, "session_not_reused": true,
 "no_tickets": true, "no_hrr": true, "no_early_data": true,
 "cert_verify_ok": true, "cert_fingerprint_ok": true}
```

Client records include `cert_verify_ok` and `cert_fingerprint_ok`; server
records omit those two keys. When `handshake_ok` is `false`, only
`handshake_ok` is present (no finer checks are computed).

**Example — real TLS client and server records** (from a minimal
`tls_bench` `kyber768` handshake smoke: `--warmup 1 --handshakes 2`,
`127.0.0.1`; illustrative schema samples, **not** benchmark results):

```json
{"schema_version":"1.0","record_type":"sample","benchmark":"tls","run_id":"schema-smoke","profile":"oqs-3.2.0-alpha2__oqsprov-0.4.0","environment_class":"wsl2","tool_version":"1.0.0","algorithm":"Kyber768","group":"kyber768","family":"lattice","category":"pure_pq","classical_component":null,"operation":"tls_handshake","scenario":"rtt_0ms","role":"client","phase":"measure","sample_index":0,"connection_index":1,"duration_ns":575890,"cpu_ns":326354,"status":"ok","ok":true,"error":null,"tcp_connect_ns":19220,"tcp_connect_cpu_ns":19126,"total_wall_ns":610597,"tls_version":"TLSv1.3","cipher_suite":"TLS_AES_128_GCM_SHA256","negotiated_group":"kyber768","negotiated_group_native":"kyber768","expected_group":"kyber768","server_selected_group":"kyber768","session_reused":false,"early_data":false,"hrr":false,"clienthello_count":1,"serverhello_count":1,"client_key_shares":1,"client_supported_groups":1,"client_key_share_group_id":572,"server_key_shares":1,"server_selected_group_id":572,"new_session_tickets":0,"handshake_messages":7,"clienthello_bytes":1310,"handshake_message_bytes":3066,"handshake_wire_bytes_in":1819,"handshake_wire_bytes_out":1379,"handshake_wire_bytes":3198,"bytes_scope":"wire","tcp_segs_in":3,"tcp_segs_out":5,"tcp_rtt_us":7,"extra_rtts":0,"cert_verify_ok":true,"checks":{"handshake_ok":true,"tls_version_ok":true,"cipher_ok":true,"group_ok":true,"single_group":true,"single_key_share":true,"server_key_share_ok":true,"session_not_reused":true,"no_tickets":true,"no_hrr":true,"no_early_data":true,"cert_verify_ok":true,"cert_fingerprint_ok":true},"rss_kib":9228,"timing_instrumented":false}
```

```json
{"schema_version":"1.0","record_type":"sample","benchmark":"tls","run_id":"schema-smoke","profile":"oqs-3.2.0-alpha2__oqsprov-0.4.0","environment_class":"wsl2","tool_version":"1.0.0","algorithm":"Kyber768","group":"kyber768","family":"lattice","category":"pure_pq","classical_component":null,"operation":"tls_handshake","scenario":"rtt_0ms","role":"server","phase":"measure","sample_index":0,"connection_index":1,"duration_ns":667916,"cpu_ns":278244,"status":"ok","ok":true,"error":null,"tcp_connect_ns":null,"tcp_connect_cpu_ns":null,"total_wall_ns":null,"tls_version":"TLSv1.3","cipher_suite":"TLS_AES_128_GCM_SHA256","negotiated_group":"kyber768","negotiated_group_native":"kyber768","expected_group":"kyber768","server_selected_group":"kyber768","session_reused":false,"early_data":false,"hrr":false,"clienthello_count":1,"serverhello_count":1,"client_key_shares":1,"client_supported_groups":1,"client_key_share_group_id":572,"server_key_shares":1,"server_selected_group_id":572,"new_session_tickets":0,"handshake_messages":7,"clienthello_bytes":1310,"handshake_message_bytes":3066,"handshake_wire_bytes_in":1379,"handshake_wire_bytes_out":1819,"handshake_wire_bytes":3198,"bytes_scope":"wire","tcp_segs_in":null,"tcp_segs_out":null,"tcp_rtt_us":null,"extra_rtts":0,"cert_verify_ok":null,"checks":{"handshake_ok":true,"tls_version_ok":true,"cipher_ok":true,"group_ok":true,"single_group":true,"single_key_share":true,"server_key_share_ok":true,"session_not_reused":true,"no_tickets":true,"no_hrr":true,"no_early_data":true},"rss_kib":9308,"timing_instrumented":false}
```

> The server values in the second example are the server's own record for
> connection index 1 from the same smoke run; timing numbers are illustrative
> schedule-dependent values, not benchmark results.

### 3.4 Status values

`ok` is the only success status. Failure/exception statuses:

- **KEM:** `failed` (correctness/verification or execution failure).
- **TLS per connection:** `ok`, `connect_failed`, `handshake_failed`,
  `timeout`, `hrr`, `resumed`, `wrong_group`, `wrong_version`, `wrong_cipher`,
  `cert_verify_failed`, `cert_fingerprint_mismatch`, `ticket_issued`,
  `early_data`, `extra_key_share`, `missing_key_share`, `extra_group`,
  `missing_group`, `server_key_share_invalid`, `group_unavailable`,
  `memory_hook_missing`, `accept_failed`, `setup_failed`.
- **Group/algorithm level:** `ok`, `failed`, `unsupported`, `skipped` (e.g.
  scenario unavailable/excluded or selection skip), and `large_message`
  (extra-RTT transport classification, see [`METHODOLOGY.md`](METHODOLOGY.md)
  §8.1: the handshake completed with all invariants valid, but
  `observed_rtts > threshold` at a non-trivial measured RTT; observed
  timings/bytes/segments are retained, no finite `S_*` for that scenario; not
  a handshake failure and not in error buckets). `failure_reason` gives the
  cause for failures. Failed groups have no finite slowdowns.
- **Summary error buckets** (mutually exclusive per attempt):
  `total`, `failed`, `hrr`, `resumed`, `wrong_group`, `wrong_version`,
  `timeout`, `other`.

## 4. Process JSON (`*.process.json`)

Written by both harnesses through the shared `pqb_process_*` helpers.

Top-level fields:

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | `"1.0"` |
| `record_type` | string | `"process"` |
| `benchmark` | string | `"kem"` or `"tls"` |
| `role` | string | `"single"`, `"client"`, `"server"` |
| `run_id`, `profile`, `environment_class`, `tool_version` | string | Metadata context |
| `program` | string | `kem_bench` or `tls_bench` |
| `pid` | int | Process id |
| `argv` | array[string] | Exact argv of the process |
| `started_utc`, `finished_utc` | string | UTC timestamps |
| `rss` | object | `baseline_kib` (VmRSS), `peak_kib` (VmHWM; fallback `ru_maxrss` if VmHWM unavailable), `end_kib` (VmRSS), `delta_peak_kib`, `delta_end_kib`, `source` (`"procfs_vmrss+procfs_vmhwm"`), `valid` (bool). On WSL2 kernel 6.18 `ru_maxrss` is inherited across fork+exec, so VmHWM is the per-process peak; see METHODOLOGY §9.2. |
| `cpu` | object | `user_ns`, `sys_ns`, `total_ns` (process lifetime CPU) |
| `affinity` | object | `cpus` (e.g. `"2"` or `"0-19"`), `count` |
| `memory_hook` | object | `loaded` (bool), `semantics` (description) |
| `status` | string | `"ok"` or `"failed"` |
| `exit_code` | int | Harness exit code |
| `error` | string \| null | Fatal process error |
| `details` | object | Benchmark-specific structured details (see below) |

`rss.valid` is `true` only for a single-algorithm KEM process
(`--single-algorithm` with exactly one algorithm) or a single-group TLS
process; multi-algorithm KEM runs set it `false`. `delta_*` are `null` if the
corresponding value is below baseline.

KEM `details` (real fields; see the process JSON for the complete document):

`harness_version`, `liboqs_version`, `mode` (`timing`/`memory_probe`/`self_test`),
`algorithm`, `algorithms[]`, `single_algorithm`, `group`, `family`, `category`,
`classical_component`, `scenario`, `rss_valid`, `executed_algorithms`,
`budget_exhausted` (any operation), `sizes`, `operations_requested[]`,
`operations[]` (per operation: `operation`, `warmup_requested`,
`warmup_completed`, `warmup_total_ns`, `warmup_wall_ns`, `n`,
`iterations_cap`, `time_budget_s`, `budget_exhausted`, `elapsed_measure_ns`,
`verification`, `verified_samples`, `error`), `per_algorithm[]` (with
`alg_version`, `claimed_nist_level`, `ind_cca`, `sizes`, `validation`,
`operations`), `verification` (`per_sample`/`disabled`),
`validation_always_verified`, `seed_file`, `seed_file_ignored`,
`memory_hook{required,available,semantics}`, `memory_probe{...}` (probe
runs), `timing{wall_clock,cpu_clock,boundary,budget_scope}`,
`randomness{source,in_timing}`, `decaps_precompute{memory_cap_bytes,
max_samples,note}`.

TLS `details` (real fields; see the process JSON for the complete document):

`role`, `group`, `expected_group`, `scenario`, `algorithm`, `family`,
`category`, `classical_component`, `handshakes`, `warmup`,
`total_connections`, `completed_connections`, `ok_connections`,
`failed_connections`, `timeout_ms`, `idle_timeout_ms`, `status_counts`,
`first_error`, `first_failure_connection`, `host`/`listen_addr`, `port`,
`target_addr`, `provider_path`, `providers`, `openssl_version`, `cert_path`,
`cert_sha256` (fingerprint), `cipher_suite`, `sigalg`, `min_tls_version`,
`max_tls_version`, `bytes_scope`, `memory_probe`, `memory_hook_loaded`,
`rss_trace`, `timing_instrumented`, `expected_group_known`,
`expected_group_wire_id`, `expected_group_nid`, `exit_code`, `rss_valid`
(server records also carry listen/bind details and key path metadata; client
records have `key_path: null`).

**Example — real KEM process JSON** (`kem_bench --algorithm Kyber768`, timing
smoke; abbreviated `details.per_algorithm` for readability — the real file
contains the full per-algorithm validation/operations arrays):

```json
{
  "schema_version": "1.0",
  "record_type": "process",
  "benchmark": "kem",
  "role": "single",
  "run_id": "schema-smoke",
  "profile": "oqs-3.2.0-alpha2__oqsprov-0.4.0",
  "environment_class": "wsl2",
  "tool_version": "1.0.0",
  "program": "kem_bench",
  "pid": 18930,
  "argv": ["./build/bench/bin/kem_bench", "--algorithm", "Kyber768", "--operations", "keygen,encaps,decaps", "--jsonl", "/tmp/pqb-schema-smoke/timing.jsonl", "--process-json", "/tmp/pqb-schema-smoke/timing.process.json", "--single-algorithm", "--family", "lattice", "--category", "pure_pq"],
  "started_utc": "2026-12-15T13:19:18Z",
  "finished_utc": "2026-12-15T13:19:18Z",
  "rss": {"baseline_kib": 3664, "peak_kib": 6664, "end_kib": 6664, "delta_peak_kib": 3000, "delta_end_kib": 3000, "source": "procfs_vmrss+procfs_vmhwm", "valid": true},
  "cpu": {"user_ns": 2449000, "sys_ns": 0, "total_ns": 2451138},
  "affinity": {"cpus": "0-19", "count": 20},
  "memory_hook": {"loaded": false, "semantics": "LD_PRELOAD libmemcount; glibc usable heap bytes; single-threaded; see docs/METHODOLOGY.md"},
  "status": "ok",
  "exit_code": 0,
  "error": null,
  "details": {
    "harness_version": "1.0.0", "liboqs_version": "0.7.2", "mode": "timing",
    "algorithm": "Kyber768", "algorithms": ["Kyber768"], "single_algorithm": true,
    "rss_valid": true, "executed_algorithms": 1, "budget_exhausted": false,
    "sizes": {"public_key_bytes": 1184, "secret_key_bytes": 2400, "ciphertext_bytes": 1088, "shared_secret_bytes": 32},
    "operations_requested": ["keygen", "encaps", "decaps"],
    "operations": [{"operation": "keygen", "n": 2, "budget_exhausted": false, "elapsed_measure_ns": 62834, "verification": "per_sample", "verified_samples": 3, "error": null}],
    "verification": "per_sample", "validation_always_verified": true,
    "memory_hook": {"required": false, "available": false, "semantics": "..."},
    "timing": {"wall_clock": "CLOCK_MONOTONIC_RAW", "cpu_clock": "CLOCK_PROCESS_CPUTIME_ID", "boundary": "only the OQS_KEM_* call; caller buffers allocated before the clock starts; verification outside timing"},
    "randomness": {"source": "liboqs default OQS_randombytes; no reseeding or replacement", "in_timing": "keygen and encaps randomness is included in the timed call"}
  }
}
```

> The example omits `per_algorithm` and remaining operation entries for
> brevity; the real process JSON contains them (including
> `alg_version`, `claimed_nist_level`, `ind_cca`, validation checks and
> per-operation counters). The `operations` array above is abbreviated: each
> entry also has `warmup_requested`, `warmup_completed`, `warmup_total_ns`,
> `warmup_wall_ns`, `iterations_cap`, `time_budget_s`.

**Example — real TLS client process JSON** (schema smoke; `details` trimmed to
key fields):

```json
{
  "schema_version": "1.0", "record_type": "process", "benchmark": "tls", "role": "client",
  "run_id": "schema-smoke", "profile": "oqs-3.2.0-alpha2__oqsprov-0.4.0",
  "environment_class": "wsl2", "tool_version": "1.0.0", "program": "tls_bench", "pid": 18975,
  "started_utc": "2026-12-15T13:19:28Z", "finished_utc": "2026-12-15T13:19:28Z",
  "rss": {"baseline_kib": 8136, "peak_kib": 9228, "end_kib": 9228, "delta_peak_kib": 1092, "delta_end_kib": 1092, "source": "procfs_vmrss+procfs_vmhwm", "valid": true},
  "cpu": {"user_ns": 1000, "sys_ns": 2192000, "total_ns": 2194803},
  "affinity": {"cpus": "0-19", "count": 20},
  "memory_hook": {"loaded": false, "semantics": "LD_PRELOAD libmemcount; glibc usable heap bytes; single-threaded; see docs/METHODOLOGY.md"},
  "status": "ok", "exit_code": 0, "error": null,
  "details": {
    "role": "client", "group": "kyber768", "expected_group": "kyber768", "scenario": "rtt_0ms",
    "algorithm": "Kyber768", "family": "lattice", "category": "pure_pq", "classical_component": null,
    "handshakes": 2, "warmup": 1, "total_connections": 3, "completed_connections": 3,
    "ok_connections": 3, "failed_connections": 0, "timeout_ms": 5000, "idle_timeout_ms": null,
    "status_counts": {"ok": 3}, "first_error": null, "first_failure_connection": null,
    "host": "127.0.0.1", "port": 44673, "target_addr": "127.0.0.1:44673",
    "providers": ["default", "oqsprovider"], "openssl_version": "OpenSSL 3.2.0-alpha2 28 Sep 2023",
    "cert_path": "/tmp/pqb-schema-smoke/tls/cert.pem",
    "cert_sha256": "f1d082b8b1bd3cc807a87d68fc28c610efe943624dd418feab017e2311b66e0e",
    "cipher_suite": "TLS_AES_128_GCM_SHA256", "sigalg": "ecdsa_secp256r1_sha256",
    "min_tls_version": "TLSv1.3", "max_tls_version": "TLSv1.3",
    "bytes_scope": "wire", "memory_probe": false, "memory_hook_loaded": false,
    "rss_trace": false, "timing_instrumented": false,
    "expected_group_known": true, "expected_group_wire_id": 572, "expected_group_nid": 16777788,
    "exit_code": 0, "rss_valid": true
  }
}
```

## 5. Optional `failure.json` (orchestrator-level failures)

When the orchestrator cannot complete a pair/algorithm run normally (for
example the server failed to start, or the client process crashed before
producing records), it writes a `failure.json` next to the raw files:
`failure.json` for timing pairs, `memory.failure.json` for a failed KEM memory
probe, and `heap_probe.failure.json` / `long_run.failure.json` for those TLS
passes.

```json
{
  "schema_version": "1.0",
  "record_type": "orchestrator_failure",
  "benchmark": "tls",
  "stage": "tls_pair",
  "group": "kyber768",
  "algorithm": "Kyber768",
  "family": "lattice",
  "category": "pure_pq",
  "scenario": "rtt_0ms",
  "status": "failed",
  "reason": "server exited 3 before listening; ...",
  "orchestrator_failures": [{"stage": "...", "reason": "..."}],
  "pair": {"attempts": 0, "failed": 0},
  "server": {"exit_code": 3, "timed_out": false, "killed": false, "records": 0, "log": "logs/tls/..."},
  "client": {"exit_code": null, "timed_out": false, "killed": false, "records": 0, "log": "logs/tls/..."}
}
```

When a pair failed only at the **handshake** level, `failure.json` is
informational: the handshake failures are counted from raw JSONL and appear in
summary error buckets and the failures table; the analysis layer warns about
the presence of `failure.json` but treats it as non-fatal
(`category: "handshake_failure"`, `source: "failure.json"` in `tls.failures`).
A `failure.json` that reflects an orchestrator-level fatal failure (e.g. the
server could not start, process crash) makes the group/scenario `failed` with
the recorded reason (`category: "process"`). Both forms are listed in
`manifest.json` with role `failure`. Handshake-level failures are always also
raw sample records with failure statuses; a normal full run with all targets
succeeding has no `failure.json` files.

## 6. RTT measurement (`raw/rtt/<scenario>.json`)

Written per scenario after the ping measurement:

```json
{
  "schema_version": "1.0",
  "record_type": "rtt_measurement",
  "run_id": "…",
  "scenario": "rtt_50ms",
  "mode": "netem_netns",
  "configured_rtt_ms": 50,
  "one_way_delay_ms": 25,
  "status": "ok",
  "rtt_actual": {
    "measured": true,
    "configured_rtt_ms": 50,
    "tolerance_ms": 10,
    "within_tolerance": true,
    "mean_ms": 54.6, "min_ms": 53.9, "max_ms": 56.1, "mdev_ms": 0.6,
    "count": 10, "count_requested": 10,
    "packets_transmitted": 10, "packets_received": 10, "loss_pct": 0.0,
    "interval_s": 0.2,
    "raw_log": "logs/ping_rtt_50ms.log",
    "command": ["ping", "-c", "10", "-i", "0.2", "-W", "2", "10.200.0.1"],
    "error": null
  }
}
```

(Values above are illustrative of the shape; the actual measured values are
recorded in the delivered run's `metadata.json`/`raw/rtt/` and summarized in
[`RESULTS.md`](RESULTS.md).) A skipped scenario records `status: "skipped"` and
a `reason`; `rtt_actual` then has `measured: false` and nulls. The same block
is embedded in `metadata.json` under `scenarios.<scenario>.rtt_actual` and
`rtt.<scenario>` (plus `actual_rtt_ms` aliases), and the report prints
configured vs actual RTT.

## 7. `manifest.json`

```json
{
  "schema_version": "1.0",
  "record_type": "manifest",
  "run_id": "…",
  "generated_at_utc": "…",
  "run_dir": "/abs/path/results/<run-id>",
  "profile": "oqs-3.2.0-alpha2__oqsprov-0.4.0",
  "files": [
    {
      "path": "raw/kem/Kyber768/timing.jsonl",
      "role": "kem_timing",
      "benchmark": "kem", "scenario": null, "group": null, "algorithm": "Kyber768",
      "kind": "jsonl", "size_bytes": 123456, "sha256": "…", "mtime_utc": "…",
      "records": 55, "malformed_lines": 0, "records_ok": 55,
      "phases": {"validation": 1, "warmup": 6, "measure": 48},
      "record_types": {"validation": 1, "sample": 54}
    }
  ],
  "by_role": {"kem_timing": ["raw/kem/Kyber768/timing.jsonl"], "…": ["…"]},
  "counts": {"files": 120, "raw_files": 90, "jsonl_files": 60, "jsonl_records": 5000, "by_role": {"kem_timing": 44}},
  "notes": "Raw JSONL records are the source of truth; hashes allow repudiation checks and re-aggregation via `pqbench analyze --run-dir`."
}
```

File roles include: `metadata`, `manifest`, `config_snapshot`, `cert`, `log`,
`figure`, `summary`, `summary_csv`, `slowdowns_csv`, `report`,
`rtt_measurement`, `kem_timing`, `kem_timing_process`, `kem_memory`,
`kem_memory_process`, `kem_perf`, `kem_perf_aux`, `failure`, `skipped`,
`tls_timing_client`, `tls_timing_server`, `tls_timing_client_process`,
`tls_timing_server_process`, `tls_heap_probe_client`, `tls_heap_probe_server`,
`tls_heap_probe_client_process`, `tls_heap_probe_server_process`,
`tls_long_run_client`, `tls_long_run_server`, `tls_long_run_client_process`,
`tls_long_run_server_process`, `tls_scenario_other`, `raw_other`, `other`.
JSONL entries carry `records`, `records_ok`, `phases`, `record_types`,
`malformed_lines`; process JSON entries carry a compact `process` summary
(`status`, `exit_code`, `role`, `benchmark`, `error`, `rss_valid`); RTT entries
carry `rtt{status, measured, mean_ms}`.

## 8. `metadata.json`

`record_type: "run_metadata"`. Key top-level sections (full document is
self-describing and kept with every run):

| Section | Contents |
|---|---|
| Identity | `schema_version`, `record_type`, `run_id`, `generated_at_utc`, `command`, `argv`, `cwd`, `pqbench_version`, `profile`, `profile_label`, `mode`, `data_class`, `formal_data`, `environment_class`, `baseline_group`, `run_dir` |
| `formal_guard` | Mode, eligibility, data class, refusal/downgrade info, warnings |
| `environment` | `classification` (class, formal_eligible, reasons, evidence, facts), hostname, platform/system/release/machine, OS release, kernel, Python, memory, `cpu` topology, `governor`/turbo/SMT, `affinity`, `compiler`, tool paths (`ip`, `tc`, `ping`, `taskset`, `perf`, `bash`, `ldd`), pid/uid, started time |
| `toolchain` | Configured + `actual` toolchain facts: OpenSSL/liboqs/oqs-provider versions and paths, provider load result, binaries (path/sha256/size), libs, build config text, `library_versions` |
| `config` | `config_dir`, `repo_root`, `env_overrides` (e.g. `PQ_BENCH_*`), `snapshots` (path + sha256 of the verbatim copies in `config.snapshot/`) |
| `selection` | Selected profile/groups/scenarios/algorithms, baseline, filters, skipped entries, discovery results |
| `certs` | Test certificate path, `subject`/CN, `key_curve`, `signature_algorithm`, `fingerprint_sha256`, validity, `verify_ok`, key path (test-only) |
| `affinity` | Configured/validated CPU placement, actual CPUs, SMT sibling info, warnings, fallback note |
| `scenarios`, `rtt`, `rtt_scenarios` | Scenario status/reason, configured and **actual measured RTT** (`rtt_actual`, `actual_rtt_ms`, tolerance, raw log, command, setup/teardown logs, netns details) |
| `perf` | `available`, `reason`, events, counts, logs |
| `memory` | Memory-probe and long-run RSS selection/config and status |
| `target_failures` | Explicit target failures per KEM/TLS group |
| `run_exit_code` | Original command result saved on finalization. Re-analysis preserves it. Older captures lack this field, so verification also checks the individual failure lists. |
| `tls` | Per-group discovery/smoke metadata and baseline group |
| `discovery` | Discovery summary: counts, smoke statuses (KEM/TLS), baseline checks, failed entries, warnings, inventory path/time |
| `warnings`, `skipped` | Run-level warnings and skips |
| `artifacts` | Relative paths of config snapshot/raw/logs/certs/manifest/summary/CSV/report/figures |
| `analysis` | Analysis policy recorded with the run (`baseline_group`; extra-RTT policy may appear here or in `post_run_analysis_policy_update`) |
| `post_run_analysis_policy_update` | Present when an analysis-only policy (e.g. `analysis.extra_rtt`) was added after the timing run; records time, reason, hashes of run-time vs analysis `bench.yaml`, `raw_modified: false`, `timing_parameters_changed: false`, and metadata/manifest pre/post hashes |
| `baseline_failures`, `runtime_failures`, `correctness_failures`, `required_rtt_missing`, `scenario_status` | Explicit failure/requirement bookkeeping (baseline smoke failures, runtime/correctness failures, missing required RTT scenarios, per-scenario status) |
| `formal_guard` | See above |

## 9. `summary.json`

Top-level keys:

```json
{
  "schema_version": "1.0",
  "run_id": "…",
  "profile": "…",
  "data_class": "development-validation",
  "formal_data": false,
  "environment_class": "wsl2",
  "generated_at_utc": "…",
  "toolchain": {"profile": "…", "openssl": "3.2.0-alpha2", "liboqs": "0.7.2", "oqs_provider": "0.4.0", "…": "…"},
  "stats": {"quantile_method": "linear_r7", "unit": "ns"},
  "analysis_policy": {"quantile_method": "linear_r7", "baseline_group": "x25519",
                      "extra_rtt": {…}, "config_overlay": {…}},
  "kem": {"algorithms": {"<algorithm>": {…}}, "excluded": […]},
  "tls": {"baseline_group": "x25519", "baseline_groups": ["x25519", "P-256"],
          "scenario_order": ["rtt_0ms", "rtt_50ms"], "rtt": {…},
          "extra_rtt": {…policy…}, "large_message": [ {…} ],
          "baseline": {…}, "groups": {"<group>": {…}}, "failures": […]},
  "memory": {"tls": {"<group>": {…}}},
  "perf": {"available": false, "reason": "…"},
  "warnings": […],
  "figures": [{"name": "kem_timing.png", "kind": "kem_timing", "status": "ok", "path": "figures/kem_timing.png", …}]
}
```

`figures` is present when figure generation was attempted (including
per-figure `status`/`reason` for skipped/failed figures); it is absent when
`--no-figures` was used for analysis. `perf.available` is `false` on WSL2/
containers with an explicit `reason`.

### 9.1 `kem.algorithms.<algorithm>`

Key fields: `algorithm`, `family`, `category`, `parameter_set`,
`security_bits`, `nist_level`, `standardization_status`, `sizes` (static
bytes: public key, secret key, ciphertext, shared secret), `tls_groups` (list;
empty for KEM-only), `status` (`ok`/`failed`/`unsupported`), `status_detail`,
`failure_reason`, `failure_source`, `validation` (`self_test_ok`,
`samples_verified`, …), `records` (raw record counts/coverage),
`raw_timing_source` (relative raw file or null), `operations`
(`keygen`/`encaps`/`decaps` → `n`, `median_ns`, `p95_ns`, `p99_ns`, `min_ns`,
`max_ns`, `mean_ns`, `unit`, `status`, plus additive `raw_ns` array of valid
measured samples for recompute), `memory`:

```json
"memory": {
  "process": {"rss_baseline_kib": 8000, "rss_peak_kib": 12000, "rss_end_kib": 9000,
              "rss_delta_peak_kib": 4000, "rss_delta_end_kib": 1000,
              "valid": true, "source": "procfs_vmrss+procfs_vmhwm",
              "source_file": "raw/kem/Kyber768/timing.process.json",
              "process_status": "ok", "exit_code": 0, "error": null},
  "operations": {"keygen": {"n": 1, "heap_peak_delta_bytes": 840, "heap_alloc_bytes_total": 3216,
                            "heap_alloc_count": 6, "…": "…", "raw": […]}},
  "probe": {"present": true, "records": 7, "valid": 3, "failed": 0, "invalid": 0,
            "errors": [], "source_file": "raw/kem/Kyber768/memory.jsonl"}
},
"errors": […]
```

`memory.process.source_file` is the process JSON the RSS numbers came from
(the memory-probe process when available, otherwise the timing process).

Missing/failed values are `null`; `n == 0` yields null statistics. `status`
and `failure_reason` make failures explicit. KEM memory-probe timing is
excluded from `operations` timing stats (it is flagged `timing_instrumented`).

### 9.2 `tls.groups.<group>`

Key fields: `group`, `algorithm`, `family`, `category`, `classical_component`,
`security_bits`, `nist_level`, `status` (`ok`/`failed`/`unsupported`/`skipped`/
`large_message`), `status_detail`, `failure_reason`, `classification`
(`"large_message"` when any scenario needed extra RTT), `large_message`
(`{"scenarios": [...], "observed_rtts": {<sid>: value}, "reason": ..., "note":
...}` or null), `large_message_reason`, `observed_rtts` (map scenario →
value), `scenarios` (`<scenario>` → object), `slowdowns` (`<scenario>` →
object). A group that has valid `rtt_0ms` results but extra-RTT `rtt_50ms`
results has group `status: "large_message"` while its `rtt_0ms` scenario stays
`ok` and keeps finite slowdowns. Delivered run: group statuses 68 `ok` +
24 `large_message`; `rtt_0ms` scenarios 92 `ok`; `rtt_50ms` scenarios 68 `ok`
+ 24 `large_message`.

Each `scenarios.<scenario>` contains:

- `status` (`ok`/`failed`/`skipped`), `failure_reason`.
- `client` and `server`: `n`, `median_ns`, `p95_ns`, `p99_ns`, `min_ns`,
  `max_ns`, `mean_ns`, `unit`; client also `cpu_median_ns`,
  `server_cpu_median_ns` (joined server CPU), `tcp_connect_median_ns` and
  `total_wall_median_ns`.
- `bytes`: `handshake_wire_bytes_median`, `clienthello_bytes_median`,
  `handshake_message_bytes_median`, `scope` (`"wire"` /
  `"handshake_messages"` / `"mixed"` / `"unknown"`), `wire_n`, `message_n`.
- `errors`: `{"total", "failed", "hrr", "resumed", "wrong_group",
  "wrong_version", "timeout", "other"}` counts.
- `records`: `client`, `server` raw record counts, `warmup`, `measured`.
- `process`: client/server timing process RSS blocks.
- `raw`: arrays of valid joined samples (`connection_index`,
  `client_duration_ns`, `server_duration_ns`, `client_cpu_ns`,
  `server_cpu_ns`, `tcp_connect_ns`, `total_wall_ns`, `handshake_wire_bytes`,
  `handshake_message_bytes`, `clienthello_bytes`, `bytes_scope`,
  `tcp_segs_in`, `tcp_segs_out`) so timings/ratios can be recomputed without
  re-reading JSONL.
- `rss_trace`: client/server RSS trace points from the timing run (when
  recorded).
- `source_files`: relative raw file paths (`client_timing`, `server_timing`,
  probe/long-run files, …).
- **Extra-RTT classification fields** (always present; null/inapplicable when
  the rule does not apply): `classification` (`"ok"` / `"large_message"` /
  null), `observed_rtts` (float or null), `large_message_reason`,
  `large_message_note`, and `extra_rtt`:
  `{applicable, observed_rtts, reason, median_client_handshake_ns,
  median_client_handshake_ms, handshake_wire_bytes_median,
  handshake_message_bytes_median, clienthello_bytes_median,
  tcp_segs_in_median, tcp_segs_out_median, tcp_segs_total_median, n,
  measured_rtt_ms, rtt_source, threshold_rtt_multiple, min_measured_rtt_ms,
  classification}`. When extra RTT is detected the scenario `status` becomes
  `large_message`; the handshake is valid (no error bucket entry) and no
  finite `S_*` are computed for that scenario.

`tls.extra_rtt` is the policy block copied from config (`enabled`,
`min_measured_rtt_ms`, `threshold_rtt_multiple`, `classification`, `note`);
`tls.large_message` lists each flagged group/scenario with its
`observed_rtts`, median handshake ms, measured RTT, byte/segment counts,
`n`, `reason` and thresholds. `tls.failures` does **not** include
`large_message` entries (they are not failures).

`slowdowns.<scenario>` contains `S_time`, `S_time_delta`, `S_cpu_client`,
`S_cpu_server`, `S_bytes`, `S_mem_peak_rss`, `S_mem_heap`, plus additive
`S_mem_peak_rss_server`, `S_mem_peak_rss_client`, `S_mem_heap_server`,
`S_mem_heap_client`, and `status`, `note`, `baseline_group`, `bytes_scope`.
Emitted `status` values: `ok` (the five **core** ratios `S_time`,
`S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes` are computed; memory
extras `S_mem_peak_rss`/`S_mem_heap` may be null with a note without changing
the status), `not_computed` (a core ratio is null; `note` lists it; other
ratios stay populated), `failed` (failed group/scenario; all ratios null), and
`large_message` (extra-RTT transport classification, §8.1; all `S_*` null,
`note` = "large_message: observed_rtts=… > 1.5 …; no finite S_* computed").
In the delivered run: `rtt_0ms` rows are all `ok` (all seven values);
`rtt_50ms` `ok` rows have `S_mem_heap` null with note "heap probe recorded at
'rtt_0ms' only; not applicable to rtt_50ms"; the 24 HQC/Frodo(+hybrid)
`rtt_50ms` rows are `large_message`. (`partial` is a reserved value in the
schema constants but is not emitted for slowdowns; the
`memory.tls.<group>.status` field uses `ok`/`partial`/`missing`.) See
[`METHODOLOGY.md`](METHODOLOGY.md) §8.

`tls.baseline` holds the baseline group's per-scenario blocks (keyed by
scenario); `tls.baseline_group` is the denominator group; `tls.baseline_groups`
lists configured baselines; `tls.scenario_order` is the canonical ordering used
by CSV/report; `tls.rtt` holds the normalized measured-RTT blocks (configured
vs actual, tolerance, raw log, status); `tls.failures` lists visible failures/
skips with `group`, `scenario`, `connection_index`, `phase`, `category`
(`failed`, `hrr`, `resumed`, `wrong_group`, `wrong_version`, `timeout`, `other`,
`scenario_skipped`, `baseline_invalid`, `handshake_failure`, …),
`client_status`, `server_status`, `error`, `source` (`timing`, `failure.json`,
`selection`, `process`, `discovery`, `inventory`, …).

### 9.3 `memory.tls.<group>`

```json
{
  "scenario": "rtt_0ms",
  "status": "ok",
  "server": {"rss_baseline_kib": …, "rss_peak_kib": …, "rss_end_kib": …,
             "rss_delta_peak_kib": …, "rss_delta_end_kib": …, "valid": true,
             "source_file": "raw/tls/rtt_0ms/kyber768/heap_probe.server.process.json"},
  "client": {"…": "…"},
  "single_handshake": {
    "scenario": "rtt_0ms",
    "heap_alloc_scope": "…(single SSL_accept/SSL_connect marker window; glibc heap only)…",
    "server": {"n": 3, "heap_peak_delta_bytes_median": …, "heap_alloc_bytes_total_median": …,
               "heap_alloc_count_median": …, "…": "…", "raw": […]},
    "client": {"…": "…"},
    "records": {"…": "…"}, "errors": [],
    "process": {"client": {…}, "server": {…}},
    "source_files": {"client": "…", "server": "…"}
  },
  "rss_trend": {
    "scenario": "rtt_0ms", "source": "long_run",
    "process": {"baseline_kib": …, "peak_kib": …, "end_kib": …},
    "server": {"n": 100, "first_kib": …, "last_kib": …, "min_kib": …, "max_kib": …,
               "delta_kib": …, "retained_kib": …, "retained_percent": …,
               "slope_kib_per_connection": …, "first_index": 0, "last_index": 99},
    "client": {"…": "…"},
    "joined": {…}, "source_files": {"client": "…", "server": "…"}
  }
}
```

`single_handshake` and `rss_trend` are `null` when the corresponding probe/
long-run data was not collected. RSS blocks prefer the heap-probe process
(separate from timing) and record `rss_baseline_kib`, `rss_peak_kib`,
`rss_end_kib`, `rss_delta_*`, `valid`, `source` (`"procfs_vmrss+procfs_vmhwm"`),
`source_file`, `origin` (`heap_probe_process`/`timing_process`) and
process/exit/error info. `rss_trend.source` is `"long_run"` for the dedicated
0 ms long-run trace (12 groups in the delivered run) or `"timing_rss_trace"`
for the fallback from the timing run's per-connection RSS trace (other
groups; 15 or 30 points). Long-run entries also carry `first_index`/
`last_index` and `points`; `rss_trend` carries `joined`, `process`, `failure`
and `source_files` along with `client`/`server`.

### 9.4 `perf`

`{"available": false, "reason": "…"}` on WSL2/containers, or
`{"available": true, "events": ["cycles","instructions"], "counts": {"<alg>":
{…}}, "logs": […]}` when perf succeeded. No cycles/instructions are fabricated.

### 9.5 `warnings` and `failures`

`warnings` is a list of run-level warning strings (e.g. unpinned CPU fallback,
missing perf, skipped scenario, missing probe data). `tls.failures` and
`tls.groups.<g>.failure_reason` represent group/scenario failures/skips.
Missing values are `null`, never 0.

**Real excerpt — extra-RTT / `large_message` (delivered run, `hqc128` at
`rtt_50ms`).** Actual fields from
`results/20261215T132036Z-wsl2-validation/summary.json`:

```json
"scenarios": {
  "rtt_50ms": {
    "status": "large_message",
    "classification": "large_message",
    "observed_rtts": 2.083512784204228,
    "large_message_reason": "extra RTT observed at rtt_50ms: median client handshake 104.467 ms / measured mean RTT 50.140 ms = 2.08 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s)",
    "large_message_note": "large_message: observed_rtts=2.08 > 1.5 at measured RTT 50.140 ms; handshake completed with extra RTT; no finite S_* computed",
    "extra_rtt": {
      "applicable": true, "observed_rtts": 2.083512784204228,
      "median_client_handshake_ns": 104467331.0, "median_client_handshake_ms": 104.467331,
      "handshake_wire_bytes_median": 7770, "handshake_message_bytes_median": 7638,
      "clienthello_bytes_median": 2375,
      "tcp_segs_in_median": 7, "tcp_segs_out_median": 8, "tcp_segs_total_median": 15,
      "n": 15, "measured_rtt_ms": 50.14, "rtt_source": "rtt_actual.mean_ms",
      "threshold_rtt_multiple": 1.5, "min_measured_rtt_ms": 5.0,
      "classification": "large_message",
      "reason": "extra RTT observed at rtt_50ms: median client handshake 104.467 ms / measured mean RTT 50.140 ms = 2.08 RTTs > 1.5 threshold; handshake completed (TLS 1.3, no HRR, one key share) but required extra RTT(s)"
    }
  }
}
```

The group entry then has `"status": "large_message"`, `"classification":
"large_message"`, `"observed_rtts": {"rtt_50ms": 2.0835…}`, `"large_message":
{"scenarios": ["rtt_50ms"], "observed_rtts": {"rtt_50ms": 2.0835…}, "reason":
…, "note": …}` and its `rtt_50ms` slowdown entry is
`{"S_time": null, …, "status": "large_message", "note": "large_message:
observed_rtts=2.08 > 1.5 at measured RTT 50.140 ms; handshake completed with
extra RTT; no finite S_* computed"}`. Its `rtt_0ms` scenario and slowdown
remain `"ok"` with finite values (`S_time` 1.0344…). `tls.large_message`
lists all 24 flagged groups (one entry per group/scenario) with the
`observed_rtts`, median handshake ms, bytes, segment counts and `n`;
`tls.failures` is `[]`.

**Real excerpt — `ok` row at `rtt_50ms` (`kyber768`):** scenario
`"status": "ok"`, `classification: "ok"`, `observed_rtts` ≈ 1.0508;
slowdown `S_time` 1.0006611, `S_cpu_client` 0.9982936, `S_bytes` 2.9793165,
`S_mem_peak_rss` 1.0540054, `S_mem_heap` null, `status: "ok"`, `note:
"S_mem_heap: heap probe recorded at 'rtt_0ms' only; not applicable to
rtt_50ms"`.

> Full delivered-run highlights and tables are in [`RESULTS.md`](RESULTS.md);
> inspect `results/20261215T132036Z-wsl2-validation/summary.json` for the
> complete document.

## 10. `summary.csv` (tidy long format)

Columns (exact order):

```
benchmark,scenario,group,algorithm,family,category,role,operation,phase,n,
median,p95,p99,min,max,mean,unit,status,source_file
```

Row families (deterministic order: KEM timing → KEM memory → per scenario
(config order, baseline first) → group; roles client, server; operations
keygen, encaps, decaps; delivered run: **5,276 rows** = 132 KEM timing + 44
KEM headline memory + 220 KEM RSS + 924 KEM heap + 368 TLS timing + 92 TLS
observed RTTs + 184 TLS headline memory + 1,288 TLS heap + 920 TLS process
RSS + 144 long-run + 960 timing-RSS fallback):

| Row kind | `benchmark` | `role` | `operation` | `unit` | Notes |
|---|---|---|---|---|---|
| KEM timing | `kem` | `single` | `keygen`/`encaps`/`decaps` | `ns` | `n`, median/p95/p99/min/max/mean in ns; `source_file` = raw timing JSONL |
| KEM headline memory | `kem` | `single` | `memory` | `bytes` | One row per algorithm: process RSS **delta peak** in bytes (`(rss_peak_kib − rss_baseline_kib) × 1024`), `n=1`; `status` `ok`/`rss_invalid`; source = timing process JSON |
| KEM process RSS | `kem` | `single` | `memory.rss_baseline`, `memory.rss_peak`, `memory.rss_end`, `memory.rss_delta_peak`, `memory.rss_delta_end` | `bytes` | Values = KiB × 1024; `n=1`; `status` `ok`/`rss_invalid` |
| KEM heap | `kem` | `single` | `memory.<op>.heap_baseline`, `.heap_peak`, `.heap_peak_delta`, `.heap_alloc_total`, `.heap_free_total`, `.heap_alloc_count`, `.heap_live_after` | `bytes` (count for `heap_alloc_count`) | One row per op/metric where probe data has `n>0`; `n` = probe samples per op |
| TLS timing | `tls` | `client`/`server` | `tls_handshake` | `ns` | `group`, `scenario`, algorithm metadata; one row per scenario × group × role. For `large_message` groups the measured stats/`n` are retained and `status` is `large_message` |
| TLS observed RTTs | `tls` | `client` | `tls_observed_rtts` | `rtt_multiple` | One row per group at scenarios where the extra-RTT rule is applicable (`rtt_50ms`; 92 rows in the delivered run; none at `rtt_0ms`): `median` = `observed_rtts`, `n` = client measured n, `status` = `ok`/`large_message`; source = timing client JSONL |
| TLS headline memory | `tls` | `client`/`server` | `memory` | `bytes` | One row per group/role: median per-handshake `heap_peak_delta_bytes` from the heap probe (the `S_mem_heap` numerator); `n` = probe samples; scenario = heap-probe scenario (`rtt_0ms`); source = `heap_probe.<role>.jsonl` |
| TLS heap probe | `tls` | `client`/`server` | `memory.heap_baseline`, `.heap_peak`, `.heap_peak_delta`, `.heap_alloc_total`, `.heap_free_total`, `.heap_alloc_count`, `.heap_live_after` | `bytes`/`count` | Per-handshake medians; emitted once per group/role at the heap-probe scenario |
| TLS process RSS | `tls` | `client`/`server` | `memory.rss_baseline`, `.rss_peak`, `.rss_end`, `.rss_delta_peak`, `.rss_delta_end` | `bytes` | KiB × 1024; `n=1`; source = process JSON actually used (heap-probe process preferred, else timing process); scenario = memory-probe scenario |
| TLS long-run RSS (dedicated) | `tls` | `client`/`server` | `memory.long_run.first`, `.last`, `.max`, `.delta`, `.retained`, `.slope` | `bytes` (`.slope`: `KiB/connection`) | Only groups with a dedicated long-run trace (12 in the delivered run); `n` = trace points (100); scenario = long-run scenario (`rtt_0ms`) |
| TLS timing-RSS fallback | `tls` | `client`/`server` | `memory.timing_rss.first`, `.last`, `.max`, `.delta`, `.retained`, `.slope` | `bytes` (`.slope`: `KiB/connection`) | Groups whose `rss_trend.source` is `"timing_rss_trace"` (80 in the delivered run; `n` = 15 or 30 points); never mislabelled as long-run |

Because the long CSV has no metric column, the memory metric is encoded in
`operation` (e.g. `memory.rss_peak`, `memory.encaps.heap_peak_delta`). Empty
cells represent null/missing values. `phase` is `measure` for all rows (raw
detail, warmup counts are in raw JSONL/manifest). `source_file` names the raw
file a row was derived from: timing JSONL for timing rows, heap-probe JSONL
for per-handshake heap rows, long-run JSONL for trend rows, and the process
JSON actually used for process RSS rows (timing or memory-probe process, as
recorded in `summary.json`).

Example rows (illustrative of format; actual rows are in the delivered run):

```csv
benchmark,scenario,group,algorithm,family,category,role,operation,phase,n,median,p95,p99,min,max,mean,unit,status,source_file
kem,,,Kyber768,lattice,pure_pq,single,keygen,measure,20,20500,22000,23000,19500,23500,20800,ns,ok,raw/kem/Kyber768/timing.jsonl
tls,rtt_0ms,kyber768,Kyber768,lattice,pure_pq,client,tls_handshake,measure,15,556406,600000,650000,520000,700000,560000,ns,ok,raw/tls/rtt_0ms/kyber768/timing.client.jsonl
```

## 11. `slowdowns.csv`

Columns (exact order):

```
scenario,group,algorithm,family,category,baseline_group,S_time,S_time_delta,
S_cpu_client,S_cpu_server,S_bytes,S_mem_peak_rss,S_mem_heap,status,note
```

- One row per scenario × group (baseline group included, self-ratios
  `1.0`/`0.0`, note "baseline reference").
- `S_mem_peak_rss` is the server-side peak-RSS ratio; client-side and heap
  client/server variants are retained in `summary.json` (additive keys) and
  explained in `note` where relevant.
- `status`: `ok` (the five core ratios are computed; memory extras may be
  empty with a note — e.g. `S_mem_heap` is empty on `rtt_50ms` rows because
  the heap probe runs at `rtt_0ms` only), `not_computed` (a core ratio is
  missing/invalid; note lists it), `failed` (group/scenario failed; all ratios
  null), `large_message` (extra-RTT transport classification; all `S_*` empty,
  note "large_message: observed_rtts=… > 1.5 …; no finite S_* computed").
  Failed/skipped groups never get finite slowdowns. Empty cells mean null.
  Delivered run: 184 rows = 92 `ok` (`rtt_0ms`) + 68 `ok` + 24 `large_message`
  (`rtt_50ms`); 0 `not_computed`, 0 `failed`.
- `note` describes missing inputs, byte scope, baseline reference, extra-RTT
  classification, etc. (truncated to 500 chars in CSV; full note in
  `summary.json`).

Example:

```csv
scenario,group,algorithm,family,category,baseline_group,S_time,S_time_delta,S_cpu_client,S_cpu_server,S_bytes,S_mem_peak_rss,S_mem_heap,status,note
rtt_0ms,x25519,X25519,classical,baseline,x25519,1.0,0.0,1.0,1.0,1.0,1.0,1.0,ok,baseline reference
```

## 12. `report.md` and `figures/`

`report.md` is generated from raw + config snapshots and includes: data-class
warning (development-validation vs formal), environment, toolchain, method
summary, inventory/coverage and failure tables, RTT actuals (configured vs
measured), KEM timing and memory tables (static sizes vs process RSS vs heap
clearly separated), TLS timing and slowdown tables for each scenario, memory
discussion (heap probes, long-run RSS), perf availability, limitations,
warnings, and links to raw files/figures. Missing values are shown as "—"
with a status; no numbers are fabricated.

`figures/` (PNG, matplotlib; skipped if unavailable):
`kem_timing.png`, `kem_memory.png`, `tls_timing_<scenario>.png`,
`tls_slowdowns_<scenario>.png`, `tls_memory.png`, `tls_rss_trend.png` — each
only when the corresponding data exists.

---

## 13. CLI reference and exit codes

Entry points: `./pqbench` (repository root wrapper; primary) or
`PYTHONPATH=python python3 -m pqbench`. Global options: `--config-dir DIR`,
`--profile P`, `--build-dir DIR`, `--output-dir DIR`, `--overrides PATH`,
`-v/--verbose`, `-q/--quiet`, `--json`, `--help`, `--version`.

Subcommands:

| Command | Purpose / key options |
|---|---|
| `profiles` | List toolchain profiles from `config/toolchains.yaml` and build state. |
| `groups [--refresh] [--no-smoke]` | List discovered TLS groups (category/family/status); `--refresh` re-runs discovery if inventory is missing/stale. |
| `algorithms [--refresh]` | List KEM algorithms from inventory. |
| `discover [--no-smoke] [--smoke-kem] [--smoke-tls] [--overrides PATH] [--output PATH] [--report PATH] [--log-dir DIR] [--strict]` | Build/update `config/algorithms.yaml` + `docs/ALGORITHMS.md`; dynamic enumeration + overrides + optional smoke checks. `--no-smoke` performs list+classify only and **carries over prior smoke results for unchanged targets** (does not reset them to `not_tested`). |
| `kem [--algorithm A[,B]] [--operations …] [--warmup N] [--iterations N] [--time-budget S] [--output-dir DIR] [--no-memory] [--no-perf] [--strict] [--force]` | Run primitive benchmarks: one single-algorithm process per KEM for timing, plus memory probes. |
| `tls [--group G[,H]] [--scenario ID[,ID]] [--rtt-scenarios …] [--warmup N] [--iterations N] [--baseline GROUP] [--output-dir DIR] [--skip-memory] [--skip-long-run] [--allow-missing-rtt] [--require-rtt] [--strict-affinity] [--strict] [--force]` | Run TLS benchmarks for selected groups/scenarios with baseline, heap probes and long-run RSS. |
| `run [--profile P] [--groups …] [--scenarios …] [--algorithms …] [--mode auto\|formal\|validation] [--allow-dev-environment] [--output-dir DIR] [--force] [--skip-kem] [--skip-tls] [--skip-memory] [--skip-long-run] [--skip-perf] [--no-discover] [--no-smoke] [--warmup N] [--iterations N] [--time-budget S] [--rtt-scenarios …] [--strict] [--strict-affinity] [--require-rtt] [--allow-missing-rtt] [--baseline GROUP] [--no-figures]` | Full matrix: discovery (smoke) → KEM → TLS (both RTT scenarios) → memory probes/long-run → aggregation → report/figures → manifest. |
| `analyze --run-dir DIR [--no-figures]` | Re-aggregate raw JSONL, recompute statistics/slowdowns, regenerate summary/CSV/report/figures. Works on partial/failed runs. |
| `validate [--smoke]` | Check toolchain, provider, binaries, cert generation, groups and environment classification; `--smoke` runs quick handshakes. |
| `version` / `--version` | Print version. |

**Exit codes** (CLI and harnesses):

| Code | Meaning |
|---|---|
| `0` | Success. Full-matrix runs exit 0 if baseline and required smoke checks pass and failures are fully represented. |
| `2` | Usage/config error: bad flags/config, unknown profile/group/scenario, existing non-empty run dir without `--force`, invalid selection. |
| `3` | Environment/toolchain unavailable or forbidden: missing binaries/inventory with `--no-discover`, formal guard refusal, native Windows, provider/toolchain failure. |
| `4` | Baseline/required validation failure or KEM correctness failure. |
| `5` | Requested target group/algorithm failed; explicit single-target failure; any failure under `--strict`. |
| `6` | Required RTT scenario unavailable/permission denied (`--require-rtt`, config `required: true`, or explicitly selected) without `--allow-missing-rtt`. |
| `130` | Interrupted (SIGINT). |

`--mode` semantics: `auto` (default) = formal if the environment is eligible,
else development-validation; `validation` = always development-validation;
`formal` = formal only on eligible environments (else exit 3; with
`--allow-dev-environment` → development-validation with a loud warning, never
formal data). `--force` allows reusing a non-empty run directory (clears known
run artifacts). `--strict` turns any group/algorithm failure into exit 5.

Harness exit codes: `kem_bench` 0 ok, 2 usage, 3 environment/algorithm/I/O
(including missing memory hook), 4 correctness/validation; `tls_bench` 0 all
connections ok, 2 usage/security, 3 provider/cert/setup or memory-hook missing,
5 at least one handshake/invariant failure (JSONL records are still written).

---

## 14. Verification tools

- **`scripts/verify_run.py`** — independent acceptance verifier. Re-implements
  R7 quantiles and slowdown formulas directly from raw JSONL (does **not**
  import the aggregator), and checks run completeness, data classification,
  inventory coverage/failures, KEM validation/memory presence, TLS invariants
  (TLS 1.3, no resume/HRR, target group, one key share, fixed cipher, cert
  verification, positive wire bytes), recomputed medians/ratios, and that
  failed groups have no finite slowdowns. Usage:

  ```bash
  python3 scripts/verify_run.py results/<run-id> [--json]
  ```

  Exit code 0 if all hard checks pass, 1 otherwise; warnings do not fail.
- **`./pqbench analyze --run-dir results/<run-id>`** — recompute
  summary/CSV/report/figures from raw data and config snapshots; exits 0 on
  success even for partial/failed runs (warnings in report), 2 for bad
  args/unreadable run dir.
- **`scripts/build_toolchain.sh --check`** and **`scripts/build_bench.sh
  --check`** — verify the toolchain/provider/harness installation.
- **`./pqbench validate --smoke`** — environment/toolchain/provider/cert/group
  validation with quick handshakes.
- **`scripts/run_tests.sh -v`** (or `PYTHONPATH=python python3 -m unittest
  discover -s tests -v`) — unit/integration tests (statistics/slowdown formulas
  on fixtures, environment guard, failure handling, harness constraints,
  KEM/TLS smoke when the toolchain is available). Tests skip cleanly with
  reasons when optional capabilities are absent. `tests/test_delivered_run.py`
  is a read-only check of the delivered full-matrix run (0 ms ok / 50 ms
  68 ok + 24 large_message, `tls.large_message`, no finite `S_*` for flagged
  scenarios, `verify_run.py` pass); see [`tests/README.md`](../tests/README.md).

---

## 15. Schema versioning and compatibility

- `schema_version` is `"1.0"` for all artifacts in this delivery. Additive
  fields (e.g. extra summary keys, `raw` arrays, `negotiated_group_native`,
  `client_supported_groups`, extra slowdown keys) may be added within 1.0;
  consumers should ignore unknown keys.
- Raw JSONL records are the source of truth. Aggregation is tolerant of
  missing optional fields but derives context from paths and records warnings;
  the emitted records from the pinned harnesses should pass
  `pqbench.schema.validate_sample_record` / `validate_process_record`.
- Units and null semantics are fixed for 1.0: timings in ns, RSS in KiB in
  JSON (bytes in memory CSV rows), memory bytes as bytes, empty/`null` for
  missing/failed data, never fabricated zeros.
- See `docs/DESIGN_SPEC.md` for the full contract and
  [`METHODOLOGY.md`](METHODOLOGY.md) for the measurement semantics behind
  these fields.
