# Methodology

This document defines **what is measured, how it is measured, how summary
statistics and slowdown ratios are computed, what the memory numbers mean,
how failures are handled, and what the results can and cannot support**. It
describes the benchmark platform as implemented for the pinned toolchain
profile (`oqs-3.2.0-alpha2__oqsprov-0.4.0`: OpenSSL 3.2.0-alpha2 + liboqs
0.7.2 + oqs-provider 0.4.0).

See [`README.md`](../README.md) for usage, [`SCHEMA.md`](SCHEMA.md) for exact
field names/run layout, [`BUILD.md`](BUILD.md) for building, and
[`RESULTS.md`](RESULTS.md) for the actual validation run.

---

## 1. Scope and evidence levels

The platform measures two layers:

1. **KEM primitives** (`kem_bench`, linked directly against liboqs 0.7.2):
   `keygen`, `encaps`, `decaps` for every enabled liboqs KEM (44 algorithms in
   this profile, including 10 Classic McEliece variants). This measures the
   primitive cost of the post-quantum KEM outside TLS.
2. **TLS 1.3 handshakes** (`tls_bench`, linked against the pinned
   libssl/libcrypto and loading oqs-provider 0.4.0): full, fresh TLS 1.3
   handshakes for every TLS group advertised by the provider (90 groups:
   34 pure-PQ + 34 ECP-hybrid + 22 ECX-hybrid) plus the configured classical
   baselines `x25519` and `P-256`. This measures the combined cost of key
   exchange, certificate/signature verification, key schedule and record
   protection in a real handshake.

Algorithms and groups are **discovered dynamically** from liboqs and the
provider's `TLS-GROUP` capability and merged with human-maintained metadata
(`config/algorithms.overrides.yaml` → `config/algorithms.yaml`,
`docs/ALGORITHMS.md`). There are no per-algorithm/per-group timing loops in C:
one generic KEM harness and one generic TLS driver handle everything; adding a
KEM or a provider group requires configuration/discovery only.

Evidence levels used in the delivered results:

- **Toolchain/build evidence** — pinned toolchain built from source and
  verified (`build_toolchain.sh --check`, M1 report, `results/m1-toolchain/`).
- **Validation run evidence** — a full pipeline run in WSL2, classified
  `development-validation`, `formal_data: false`. Raw JSONL, process JSON,
  logs, config snapshots, metadata and manifest are kept in the run directory
  and can be re-aggregated with `./pqbench analyze --run-dir ...`.
- **Formal data** — Linux x86_64 bare metal or standalone VM, `--mode formal`.
  **Not performed in this delivery.**

All numbers reported by the platform come from real executions of the pinned
harnesses. Failed or missing measurements are reported as `null`/`—` with a
status; they are never fabricated or back-filled. Synthetic data exists only
inside `tests/fixtures/` for unit tests and is not part of any delivered
result.

### 1.1 What is deliberately *not* measured

- **No signatures.** The platform benchmarks KEM key establishment and TLS
  handshakes only; PQC signature algorithms (Dilithium, Falcon, SPHINCS+,
  etc.) are out of scope and excluded in the inventory. The certificate and
  handshake signature stay classical ECDSA P-256 for every group, so group
  comparisons are not confounded by signature changes.
- **No non-OpenSSL TLS stacks / no Java.** Only the pinned OpenSSL +
  oqs-provider stack is measured.
- **No concurrency / no load testing.** Every handshake is a single serial
  client–server connection; there is no multi-client or parallel-connection
  throughput measurement.
- **No network impairment beyond the two configured RTT scenarios** (loopback
  and 25 ms one-way netem delay). No packet loss, reordering, bandwidth
  limiting or real WAN paths.
- **No resumption / 0-RTT / post-handshake auth.** Tickets, session cache and
  early data are disabled and verified off; the measurement is the full
  handshake only.
- **No production traffic or real certificates.** Self-signed ECDSA P-256
  test certificates are generated per run.

---

## 2. Data classification and environment guard

Every benchmark command classifies the runtime environment before running.
Classes:

| `environment_class` | How detected (evidence recorded in metadata) | Formal eligible? |
|---|---|---|
| `linux-baremetal` | Linux x86_64, no container/WSL/VM indicators | **Yes** |
| `linux-vm` | Linux x86_64 under VM indicators (DMI vendor/product, CPU `hypervisor` flag, `/sys/hypervisor/type`) | **Yes** |
| `wsl2` | `/proc/version` or `/proc/sys/kernel/osrelease` matches `microsoft`/`WSL`, or WSL env vars present | No |
| `container` | `/.dockerenv`, `/run/.containerenv`, cgroup container markers (docker/kubepods/containerd/crio/podman/libpod/lxc/buildkit), `container=` env, container PID 1 (`tini`, `dumb-init`, `catatonit`, `docker-init`), `/run/systemd/container` values other than `wsl`/`vm` | No |
| `windows-dev` | Native Windows runtime (`sys.platform` win32 / `os.name == nt`) | No (benchmarks refused) |
| `unknown` | Not Linux or unrecognised | No |

Container markers take precedence over WSL markers when both are present (for
example Docker Desktop on a WSL2 host): the process runs in a container, so it
is classified `container`, while the WSL host facts are kept as evidence.
Note that on WSL2 with systemd, `/run/systemd/container` reads `wsl`; that is
treated as WSL evidence, **not** as a container marker (WSL2 is classified
`wsl2`). Architecture other than x86_64/amd64 is never formal-eligible.

Data-class resolution for `--mode auto|formal|validation`:

- `--mode auto` (default): `formal` if the environment is eligible, otherwise
  `development-validation`.
- `--mode validation`: always `data_class: "development-validation"`,
  `formal_data: false` (allowed on Linux).
- `--mode formal`: eligible environment → `data_class: "formal"`,
  `formal_data: true`. Ineligible environment → **refused with exit code 3**
  (the message names WSL2/Docker and `--allow-dev-environment`). With
  `--allow-dev-environment` the run proceeds but is explicitly
  `data_class: "development-validation"`, `formal_data: false`, with a loud
  warning — it never becomes formal data.
- Native Windows: benchmark commands (`discover`, `kem`, `tls`, `run`,
  `validate`) fail cleanly with exit code 3 and WSL2/Docker instructions
  before doing any work. Read-only commands (`version`, `profiles`,
  `algorithms`, `groups`) may still work.

The classification, evidence, mode, `data_class` and `formal_data` are
recorded in `metadata.json`, `manifest.json`, `summary.json`, the generated
`report.md`, and this repository's `docs/RESULTS.md`. Run ids encode the data
class (`...-wsl2-validation`, `...-formal`). Results directories are
independent per profile and data class.

**Rules:**

- WSL2 and Docker/container data can **never** be promoted to formal data.
- Absolute timings from different profiles or data classes are never combined.
  Slowdown ratios are computed only within the same run/profile/scenario
  against the baseline measured in that run.
- Formal runs must be performed on a Linux x86_64 bare-metal or standalone-VM
  host, built on that host (`liboqs` is CPU-tuned with `-march=native`).
- Formal timing is affected by CPU frequency/turbo, SMT, governor, background
  load and virtualization. Governor/turbo/SMT state and CPU topology are
  recorded when readable; in WSL2 they are typically `"unavailable"` and are
  never guessed.

---

## 3. Fixed benchmark configuration

### 3.1 KEM primitive benchmark

- **Implementation:** `src/kem_bench/kem_bench.c` (generic; enumerates
  `OQS_KEM_alg_*`; links liboqs 0.7.2). For each measured process, one KEM
  (`--single-algorithm`) is benchmarked so process RSS is attributable; the
  orchestrator launches one process per algorithm for timing and one
  `--memory-probe` process for heap accounting.
- **Operations:** `keygen`, `encaps`, `decaps`, measured in that order.
- **Timing region:** `CLOCK_MONOTONIC_RAW` around **only** the liboqs call
  (`OQS_KEM_keypair`, `OQS_KEM_encaps`, `OQS_KEM_decaps`). Input/output
  buffers are allocated before the clock starts; correctness checks and frees
  happen after the clock stops.
- **CPU time:** `CLOCK_PROCESS_CPUTIME_ID` is sampled around the same call and
  recorded as `cpu_ns`.
- **Randomness:** liboqs's standard RNG (`OQS_randombytes`) is used unchanged.
  Key generation randomness is therefore inside the timed keygen call and
  encapsulation randomness inside the timed encaps call, identically for all
  algorithms. The harness does not reseed or replace the RNG.
- **Correctness:**
  - each validation record performs a fresh keypair/encaps/decaps and compares
    the shared secrets and sizes;
  - every sample is verified **outside** the timed region: keygen →
    encaps+decaps the new public key; encaps → decaps the produced ciphertext;
    decaps → compare against the pre-generated expected shared secret;
  - any mismatch is fatal (`status:"failed"`, exit code 4).
- **Setup outside timing:** keygen times a fresh keypair per sample; encaps
  reuses one valid keypair generated before measurements; decaps pre-generates
  a keypair and independent `(ciphertext, expected_ss)` pairs before
  measurement, up to an internal cap (64 MiB or 65,536 pairs). If a run needs
  more pairs than the cap, the remaining pairs are generated lazily **just
  before each timed call, outside the clock region**. Buffer allocation/free
  is outside timing.
- **Sampling defaults** (`config/bench.yaml`): warmup 2 per operation,
  iterations 20 per operation, time budget 8 s per operation; slow code-based
  KEMs have per-algorithm overrides (e.g. Classic McEliece warmup 1,
  iterations 10, 6 s; BIKE 12; HQC/Frodo 15). See §5.
- **Output:** one flushed JSONL line per sample (`phase: "warmup"|"measure"`)
  plus a KEM `validation` record per algorithm, and a process JSON per process.

### 3.2 TLS 1.3 handshake benchmark

`src/tls_bench/` is one generic driver with `server` and `client` subcommands
linked against the pinned libssl/libcrypto. The following are **fixed across
all groups** so that the only variable is the key-exchange group:

| Setting | Value |
|---|---|
| Protocol | TLS 1.3 only (min = max = TLS 1.3); negotiated version verified |
| Cipher suite | `TLS_AES_128_GCM_SHA256` only; actual suite verified |
| Certificate | Self-signed ECDSA P-256, `ecdsa_secp256r1_sha256`, SHA-256; generated per run, fingerprint/subject recorded |
| Client auth | None |
| Certificate verification | Client verifies the server cert (`SSL_VERIFY_PEER`) against the test cert; result recorded |
| Target group | Exactly one group per invocation, set on both client and server via `SSL_set1_groups_list`; no other groups configured |
| Key shares | Exactly one client key share and one server key share; verified |
| Connection | Fresh TCP connection and fresh `SSL` object per handshake; `SSL_CTX` reused; **serial**, one connection at a time |
| Resumption / tickets / 0-RTT | Disabled: `SSL_CTX_set_num_tickets(ctx, 0)`, `SSL_OP_NO_TICKET`, session cache off, fresh client SSL with no session, `SSL_CTX_set_max_early_data(ctx, 0)`; `SSL_session_reused == 0`, no NewSessionTicket, no early data verified |
| HRR | Not allowed: ClientHello count > 1 or ServerHello random equal to the RFC 8446 HRR magic (`cf21ad74…a8339c`) is recorded as `hrr`, invalid sample |
| TCP parameters | Left at OS defaults (no socket tuning) |
| Warmup | Default 2 warmup connections, then 15 measured connections; baseline groups `x25519`/`P-256` use 3 warmup + 30 measured |
| Timeouts | connect 5 s, handshake 5 s, server ready 20 s, server idle 15 s (config defaults) |
| Listen address | Loopback `127.0.0.1` or isolated benchmark netns `10.200.0.1` only; bind guard rejects other addresses |

Both sides make `W + N` connections and record `connection_index` 0..W+N−1;
client and server records are joined on `(scenario, group, connection_index)`.
`phase` is `warmup` for the first W connections and `measure` thereafter;
`sample_index` is the index within the phase. Each attempt has a `status`,
`ok` flag and an `error` string when something failed.

**Validity:** an attempt is a valid measured sample only if **both** the
client and server records exist, both have `ok == true`, status is `ok`, and
all TLS checks pass: TLS 1.3 negotiated, negotiated group equals the target
group, cipher matches, certificate verification OK, `session_reused == 0`, no
early data, no tickets, no HRR, one key share per side. Invalid/failed
attempts are excluded from timing statistics and counted in the error buckets
(§10).

---

## 4. Timing model and boundaries

### 4.1 Clocks

- Wall time: `clock_gettime(CLOCK_MONOTONIC_RAW)` (nanoseconds). This is a
  raw monotonic hardware clock unaffected by NTP/`settimeofday`; it is not
  wall-clock time and must not be compared across machines without care.
- CPU time: `CLOCK_PROCESS_CPUTIME_ID` (user + system CPU time of the
  process, nanoseconds). It measures CPU consumed by the whole process during
  the timed span (including kernel time for syscalls such as `read`/`write`
  and crypto operations on the calling thread); it does not measure time
  spent blocked waiting for the peer, and it does not attribute CPU time to
  other threads (the harnesses are single-threaded for the measured spans;
  OpenSSL does not offload these operations to threads).
- All durations and CPU times are integers in **nanoseconds** in raw data and
  JSON summaries. The CSV converts memory KiB values to bytes (see
  [`SCHEMA.md`](SCHEMA.md)); timings stay in ns.

### 4.2 KEM timing boundary

```
   [allocate buffers, pre-generate keypair/(ct,ss) samples, warmup...]
   t0 = CLOCK_MONOTONIC_RAW;  c0 = CLOCK_PROCESS_CPUTIME_ID
        OQS_KEM_keypair / OQS_KEM_encaps / OQS_KEM_decaps
   t1 = CLOCK_MONOTONIC_RAW;  c1 = CLOCK_PROCESS_CPUTIME_ID
   duration_ns = t1 - t0;  cpu_ns = c1 - c0
   [correctness checks, frees, JSONL emit]
```

- `duration_ns` covers **only** the liboqs KEM call. It excludes keypair/ciphertext
  setup, buffer allocation/free, RNG seeding (the RNG is not seeded per call;
  liboqs's standard random source is invoked inside the timed KEM call where
  the algorithm requires randomness), correctness verification, logging and
  JSON serialization.
- Because `encaps` and `decaps` are verified **after** timing, the correctness
  work does not inflate timing; if verification fails, the sample is marked
  failed and the run exits non-zero.

### 4.3 TLS timing boundaries

Client side:

```
   [socket setup]
   t0 = monotonic; c0 = cpu;  connect(sock, host:port)  ;  t1 = monotonic
   tcp_connect_ns = t1 - t0          (TCP establishment only)
   t2 = monotonic; c2 = cpu;  SSL_connect(ssl)  ;  t3 = monotonic; c3 = cpu
   duration_ns = t3 - t2             (full TLS 1.3 handshake, incl. cert verify)
   cpu_ns = c3 - c2                  (process CPU over SSL_connect span)
   total_wall_ns = t3 - t0           (TCP connect + TLS handshake)
```

Server side:

```
   accept() returns  -> t0 = monotonic; c0 = cpu;  SSL_accept(ssl)  ;  t1; c1
   duration_ns = t1 - t0             (server-side handshake wall time)
   cpu_ns = c1 - c0                  (process CPU over SSL_accept span)
   tcp_connect_ns = null
```

- **`tcp_connect_ns`** is the TCP connect only (client). It is measured around
  `connect()` and includes TCP establishment; it excludes the TLS handshake.
- **`duration_ns`** on the client is the TLS handshake from immediately before
  `SSL_connect()` to its return: it includes the full TLS 1.3 handshake,
  certificate verification, key exchange and Finished processing. It excludes
  TCP connect, socket creation, connection teardown and JSON logging.
- **`duration_ns`** on the server starts after `accept()` returns and ends
  after `SSL_accept()` returns. It is the server's view of the same handshake
  and **includes time spent waiting for client data**; it is therefore not
  directly comparable to the client's `duration_ns` (which does not include
  waiting for the server's flight before the client's own compute). Both are
  reported separately; the primary handshake-time metric for slowdowns is the
  **client** `duration_ns` (see §8).
- **`cpu_ns`** is process CPU time over the handshake span on each side.
  Client and server CPU are reported separately and joined per connection;
  `summary` exposes both (`cpu_median_ns` for client and
  `server_cpu_median_ns` for server).
- **`total_wall_ns`** = from before TCP connect to after the TLS handshake.
- Per-connection timeouts (connect/handshake) are recorded as
  `status:"timeout"` rather than hanging.

### 4.4 Handshake bytes: wire vs message scope

Two independent byte views are recorded for each valid handshake:

1. **Wire bytes (preferred):** a pass-through counting BIO wraps the socket on
   both sides. `handshake_wire_bytes_in` and `handshake_wire_bytes_out` count
   the bytes read/written during the handshake; `handshake_wire_bytes` =
   in + out. These are TLS record-layer bytes exchanged on the wire for the
   handshake, **excluding TCP/IP headers** and excluding connection close or
   any post-handshake records; they include TLS record headers and handshake
   message framing. `bytes_scope` is `"wire"` when this path is used.
2. **Handshake message bytes (fallback):** the TLS message callback records
   `clienthello_bytes` (the ClientHello handshake message size as reported,
   including the 4-byte handshake header), `handshake_messages` (count of
   handshake messages) and `handshake_message_bytes` (sum of handshake message
   lengths both directions). `bytes_scope` is `"handshake_messages"` if the
   counting BIO cannot be used.

**Never mix scopes.** The slowdown `S_bytes` and summary byte medians use the
wire bytes when the scenario's valid handshakes have `bytes_scope:"wire"`,
otherwise handshake message bytes for both numerator and denominator, with
the scope recorded (`"wire"`, `"handshake_messages"`, `"mixed"`/`"unknown"`
indication if inconsistent). Wire bytes are the primary, more
implementation-independent handshake-size metric (they include record
overhead and any protocol framing; message bytes exclude TLS record headers).

### 4.5 TCP statistics and extra RTTs

The `tls.tcp_nodelay` switch in `config/bench.yaml` defaults to `false` to
preserve the original socket behavior. When enabled, both endpoints set
`TCP_NODELAY` before timing TLS. The driver records it in each sample and
in both process files. Analysis rejects mismatched settings. A historical
run with no such field is reported as unrecorded. The client's
`connect_timeout_ms` limits the TCP connect poll. `handshake_timeout_ms`
sets the receive and send socket timeouts during TLS. These are per-I/O
timeouts, not an absolute deadline for the full handshake.

To test sensitivity to Nagle's algorithm, first build the current C driver
and run discovery. In a Linux environment with netem privileges, run two
copies of the same inventory and vary only the socket option. Use a fresh
working directory for each pair and alternate the order across repeats.

```bash
work=$(mktemp -d)
cp -R config "$work/off"
cp -R config "$work/on"
sed -i 's/^  tcp_nodelay: false$/  tcp_nodelay: true/' "$work/on/bench.yaml"
for mode in off on; do
  ./pqbench run --mode validation --config-dir "$work/$mode" --no-discover \
    --skip-kem --skip-memory --skip-perf --no-figures --strict --require-rtt \
    --groups x25519,x25519_kyber512,x25519_hqc128,frodo640aes,frodo1344aes \
    --iterations 15 --warmup 2 --output-dir "$work/run-$mode" || break
done
```

Compare paired client medians and actual RTTs. Keep the historical
`large_message` label for compatibility. A change in elapsed time after a
socket option change motivates further transport measurements. It cannot
by itself identify delayed ACKs, congestion-window stalls or retransmissions.

On the client after a handshake, `getsockopt(TCP_INFO)` is read when available
to record `tcp_segs_in`, `tcp_segs_out` and `tcp_rtt_us`; otherwise these are
`null`. These are kernel-maintained statistics for the connection, not a
packet capture.

- `extra_rtts` is `1` if HRR occurred, else `0`. An HRR handshake is never a
  valid sample; the counter documents how many extra round trips would have
  been added by an HRR. TCP retransmissions are **not** counted as extra
  RTTs (and there is no packet capture to count them); on a healthy loopback
  or netem run with no loss, retransmissions are not expected. The platform
  does not claim a full "RTT count" based on packet capture.
- No `tcpdump`/pcap is taken; packet/segment counts are from `TCP_INFO` and
  message/byte counters, not from a capture.

---

## 5. Sampling, warmup and adaptive budgets

- **Warmup first:** KEM runs `--warmup` iterations per operation and emits
  them with `phase:"warmup"`; TLS runs `--warmup` connections before the
  measured ones. Warmup records **never** enter statistics.
- **Adaptive stop (KEM):** each operation is measured until `--iterations`
  measured samples are collected **or** the per-operation `--time-budget`
  expires, whichever comes first, with at least one measured sample even if
  it exceeds the budget. The budget is wall-clock time of the **measured
  phase** of that operation (including per-sample verification and JSONL
  emission, not just the timed KEM call); warmup is excluded and does not
  count against it. Process JSON records `budget_exhausted` when the budget
  stopped sampling; the actual `n` is always reported. `--iterations` is a
  hard cap. Slow code-based KEMs therefore collect fewer samples rather than
  running unbounded.
- **Defaults** (`config/bench.yaml`, passed explicitly by the orchestrator):
  KEM warmup 2, iterations 20, time budget 8 s per operation (per-algorithm
  overrides for slow KEMs); KEM memory probe warmup 1, iterations 1; TLS
  warmup 2, iterations 15 (baselines `x25519`/`P-256`: warmup 3, iterations
  30); TLS heap probe warmup 1, iterations 3 at `rtt_0ms`; long-run RSS warmup
  5, iterations 100 at `rtt_0ms`; connect/handshake timeouts 5 s, server ready
  timeout 20 s, server idle timeout 15 s. TLS handshake counts are **fixed**
  by warmup + iterations (there is no adaptive time-budget stop for TLS timing
  runs; the configured `tls.time_budget_s` is carried in job settings and used
  only for long-run/guard timeouts). The CLI `--warmup`/`--iterations` override
  the KEM/TLS defaults; `--time-budget` applies to KEM operations (and the
  long-run pass), not to the TLS handshake count.
- **Few samples:** `n` is small by design (typically 15–30 per handshake
  statistic; adaptive KEM samples may be fewer). Percentiles are computed
  from the actual sample; with n=15–30, p99 is an interpolation near the
  maximum, not a reliable 99th-percentile estimate. Do not over-interpret
  tail percentiles.
- The actual `n`, per-operation elapsed time, budget exhaustion and warmup
  counts are recorded in raw samples, process JSON and the summary
  (`records.client/server/warmup/measured`). Missing samples are never padded.

---

## 6. Statistics and quantile method (R7)

Timing statistics are computed on **raw measured samples only**:

- `phase == "measure"`, `ok == true`, and `timing_instrumented == false` for
  timing statistics;
- for TLS, the attempt must be valid on both sides (§3.2); invalid/failed/warmup
  attempts are excluded;
- memory statistics use `timing_instrumented == true` measure records (the
  memory-probe runs) and process RSS fields;
- `phase == "warmup"`, validation records and failed samples are never mixed
  into timing statistics.

For an ordered sample `x[0..n-1]` and probability `p` (fraction in [0,1]):

```
h = (n - 1) * p
q = x[floor(h)] + (h - floor(h)) * (x[floor(h) + 1] - x[floor(h)])
```

This is the **linear interpolation R type 7** quantile (`quantile_method:
"linear_r7"`), identical to R's default `quantile(..., type = 7)` and
NumPy's `method="linear"` for `p`. `p50` is the median; `p95` and `p99` use
`p = 0.95` / `0.99`. For `n == 1` the single value is returned; for `n == 0`
every statistic is `null` (never `0`). `mean` is the arithmetic mean; `min`
and `max` are the sample extrema.

`summary.json` reports `n`, `median`, `p95`, `p99`, `min`, `max`, `mean` with
unit-suffixed keys (`median_ns`, `p95_ns`, …, `unit: "ns"` for timing;
`median_bytes` etc. for memory). Values are unrounded JSON numbers; CSV
formatting is defined in [`SCHEMA.md`](SCHEMA.md).

The independent verifier `scripts/verify_run.py` re-implements R7 and the
slowdown formulas directly from raw JSONL to catch aggregation bugs.

---

## 7. RTT scenarios and fairness controls

### 7.1 Scenarios

`config/bench.yaml` defines two scenarios:

| Scenario | Mode | Configured RTT | Network path | Required by default |
|---|---|---|---|---|
| `rtt_0ms` | loopback | 0 ms | `127.0.0.1`; client/server pinned to distinct CPUs | Yes |
| `rtt_50ms` | `netem_netns` | 50 ms (25 ms one-way each direction) | isolated namespaces `pqb-srv`/`pqb-cli` over veth, server `10.200.0.1/24`, client `10.200.0.2/24`; `tc netem delay 25ms` on each egress | No |

- **Actual RTT is measured, not assumed.** For `rtt_0ms`, `ping -c 10 -i 0.2
  -W 2 127.0.0.1` is run and its mean/min/max/mdev recorded. For `rtt_50ms`,
  ping is run inside the client netns against the server address (10 packets,
  0.2 s interval) and the measured mean/min/max/mdev/count/loss are recorded
  alongside configured (`50` ms) and tolerance (`10` ms; `within_tolerance`).
  Raw ping output is saved (`logs/ping_<scenario>.log`) and the parsed values
  in `metadata.json` (`scenarios.<id>.rtt_actual`) and
  `raw/rtt/<scenario>.json`; the report prints configured vs actual RTT.
  Measured RTT is never replaced by the configured value.
- **Isolation:** the 50 ms scenario uses private network namespaces and a veth
  pair; no public listener is created and the benchmark server binds only the
  private address. Namespaces/qdiscs are torn down after the scenario (and
  stale ones are cleaned at setup); setup/teardown logs are kept.
- **Unavailable scenario:** if root/`CAP_NET_ADMIN`, `ip`/`tc`/`ping` or netem
  is unavailable, the scenario is marked `status:"skipped"` with the explicit
  reason, no RTT is invented, and its groups are not benchmarked. If the
  scenario is **required** (`--require-rtt`, config `required: true`, or
  explicitly selected), the run exits **6**; `--allow-missing-rtt` downgrades
  it to a recorded skip. In WSL2, netem/netns works as root and was verified
  (25 ms each way; ping actual ≈ 50–55 ms). `rtt_50ms` is optional by default
  so a non-root run can still produce `rtt_0ms` data.
- **WSL2/Docker caveat:** virtualized timing and scheduling; these scenarios
  are development-validation only.

### 7.2 Fairness controls

For the TLS comparison to isolate the group's effect:

- **Same profile/build** for all groups in a run; **same run** baseline
  (`x25519`, measured in the same scenario/run; `P-256` is a secondary
  baseline); baseline runs first in each scenario; each group gets its own
  server/client process pair at the same CPU placement.
- **Same fixed TLS parameters** across groups: TLS 1.3 only, cipher
  `TLS_AES_128_GCM_SHA256`, ECDSA P-256 cert and signature algorithm, no
  client auth, no resumption/tickets/early data, no HRR, one key share each,
  fresh TCP + fresh `SSL` per handshake, serial single connection, TCP
  defaults, loopback or isolated netns only.
- **Warmup** before measurement; identical warmup/measurement policy within a
  scenario (baselines get more samples for a stable denominator).
- **CPU affinity:** config pins client to CPU 2 and server to CPU 6 (distinct
  physical cores where available). The orchestrator validates that the CPUs
  are online and allowed, records the CPU topology and SMT sibling lists,
  records whether the chosen pair is SMT-sibling, pins child processes with
  `taskset -c`, and records the actual affinity from each process JSON. If
  pinning is unavailable/not permitted, it records a warning and runs unpinned
  (or errors with `--strict-affinity`). SMT-sibling placement is recorded as a
  fairness caveat, not silently accepted.
- **CPU state:** `scaling_governor`, `intel_pstate/no_turbo` and
  `smt/active` are read from sysfs when available and recorded; otherwise
  `"unavailable"`. They are never guessed. On WSL2 they are `"unavailable"`.
- **No concurrent benchmark load:** connections are serial; the orchestrator
  runs one scenario/group at a time. Do not run unrelated load during a
  measurement.
- **Same RTT scenario** for numerator and denominator; actual RTT is recorded
  per scenario (and can differ slightly between runs — the metadata records
  the measured value).
- **Byte scope consistency:** wire vs handshake-message scope is never mixed
  within a comparison (§4.4).
- **Memory comparison:** heap probes run in separate `LD_PRELOAD` processes at
  `rtt_0ms` for every group; long-run RSS uses a representative subset; RSS
  validity requires a single-group/single-algorithm process (§9).

---

## 8. Slowdown formulas

Slowdowns are computed **within one run, profile and scenario**, relative to
the baseline group (`config/bench.yaml`: `analysis.baseline_group: x25519`;
`--baseline` can select another configured baseline). Raw timing/CPU/bytes/memory
values are retained so ratios can be recomputed or extended
(`analysis.slowdown_formulas` is configurable; the default formulas are
implemented below).

Let `T` be the client TLS handshake `duration_ns` (median of valid measured
handshakes), `CPU_c` the client `cpu_ns`, `CPU_s` the server `cpu_ns`,
`BYTES` the handshake wire bytes (`handshake_wire_bytes`; or
`handshake_message_bytes` when scope is `handshake_messages`, consistently on
both sides), `RSS` process peak RSS (`rss_peak_kib`), and `HEAP` the median
per-handshake `heap_peak_delta_bytes` from the `LD_PRELOAD` heap probe.

| Metric | Definition | Notes |
|---|---|---|
| `S_time` | `median(T_group) / median(T_baseline)` | Primary handshake-time slowdown (client wall time). 1.0 = same median as baseline. |
| `S_time_delta` | `(median(T_group) − median(T_baseline)) / median(T_baseline)` | Fractional increase; `S_time_delta = S_time − 1`. |
| `S_cpu_client` | `median(CPU_c_group) / median(CPU_c_baseline)` | Client process CPU time ratio. |
| `S_cpu_server` | `median(CPU_s_group) / median(CPU_s_baseline)` | Server process CPU time ratio. |
| `S_bytes` | `median(BYTES_group) / median(BYTES_baseline)` | Same byte scope for both; wire bytes preferred. |
| `S_mem_peak_rss` | `server_peak_rss_group / server_peak_rss_baseline` | Server peak RSS ratio is the primary `S_mem_peak_rss` (per spec); client ratio reported separately as `S_mem_peak_rss_client`; summary also carries `S_mem_peak_rss_server` (equal to `S_mem_peak_rss`). |
| `S_mem_heap` | `median(HEAP_server_group) / median(HEAP_server_baseline)` | Per-handshake heap peak *delta* from the heap probe, server side; `S_mem_heap_server` = `S_mem_heap`; `S_mem_heap_client` is the client-side ratio. Allocation scope is recorded (`heap_alloc_scope`, single-handshake `SSL_accept`/`SSL_connect` marker window). |

Additional keys retained in `summary.json` (additive, not in `slowdowns.csv`):
`S_mem_peak_rss_server`, `S_mem_peak_rss_client`, `S_mem_heap_server`,
`S_mem_heap_client`. `slowdowns.csv` has exactly the columns
`scenario,group,algorithm,family,category,baseline_group,S_time,S_time_delta,
S_cpu_client,S_cpu_server,S_bytes,S_mem_peak_rss,S_mem_heap,status,note`.

**Missing data, status and failures:**

- If any input is missing, invalid, failed, or the denominator is zero, that
  ratio is `null` (never fabricated, never 0) and the note explains why.
  The five **core** ratios are `S_time`, `S_time_delta`, `S_cpu_client`,
  `S_cpu_server`, `S_bytes`. The memory ratios (`S_mem_peak_rss`,
  `S_mem_heap` and their `_client`/`_server` variants) are **optional
  extras**: they may be `null` with an explanatory note without making the
  row `not_computed`. `status` is:
  - `ok` — all five core ratios are computed. Memory ratios may be present or
    `null` with a note. In the delivered validation run: all 92 `rtt_0ms` rows
    are `ok` with all seven values; at `rtt_50ms`, 68 rows are `ok` with
    `S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes` and
    `S_mem_peak_rss` populated and `S_mem_heap` null (heap probe is `rtt_0ms`
    only; note: "heap probe recorded at 'rtt_0ms' only; not applicable to
    rtt_50ms");
  - `not_computed` — a core ratio is missing/invalid (note lists it); the
    computed ratios are still populated;
  - `failed` — the group/scenario failed (or the baseline failed); all ratios
    are `null`;
  - `large_message` — the scenario had a non-trivial measured RTT and the
    handshake needed extra round trip(s) (`observed_rtts` above threshold);
    the handshake completed but **no finite S_* ratios are computed** for that
    scenario (see §8.1). 24 groups at `rtt_50ms` in the delivered run; this
    is a transport/assignment classification, not a handshake failure.
  `partial` is a reserved value in the schema constants but is not emitted for
  slowdowns (the `memory.tls.<group>.status` field uses `ok`/`partial`/
  `missing`).
- **Scenario scope of memory ratios:** `S_mem_heap*` is computed only for the
  scenario where the heap probe ran (`rtt_0ms` by config). If a probe
  fails, valid samples stay in the diagnostic tables. Heap ratios using
  that probe (as target or baseline) are null. The independent verifier
  checks each planned probe, reports recorded failures, and rejects
  failed strict runs even when their timing passes all succeeded.
  `S_mem_peak_rss*` uses the process peak RSS recorded for that scenario: the
  timing-process RSS (or the memory-probe process RSS when it belongs to the
  same scenario and the timing RSS is invalid), so it is available for both
  scenarios.
- Failed/skipped groups are **never** given finite slowdowns.
- The baseline group's own row has self-ratios `1.0`/`0.0` (note:
  "baseline reference").
- Slowdowns are only meaningful within the same run/profile/scenario and data
  class. Do not compare `S_time` across profiles, data classes or runs with
  different measured RTT/CPU state; absolute times must not be merged.

### 8.1 Extra-RTT / `large_message` classification (assignment rule)

The assignment requires that a KEM whose TLS handshake needs an **extra round
trip** be recorded as `large_message` rather than given a finite slowdown
ratio. The platform implements this as an analysis rule
(`config/bench.yaml` → `analysis.extra_rtt`):

```yaml
extra_rtt:
  enabled: true
  min_measured_rtt_ms: 5.0      # rule applies only when measured RTT is non-trivial
  threshold_rtt_multiple: 1.5   # flag durations above this ratio
  classification: large_message
```

- **`observed_rtts`** = `median(client TLS handshake duration_ns) / (1e6 × measured
  mean RTT in ms)`. It compares the measured handshake wall time with the
  scenario's actual ping-measured RTT (the measured RTT, not the configured
  value). The definition is recorded in `summary.json` and the report.
- The rule is applied only when the measured RTT is at least
  `min_measured_rtt_ms` (5 ms). At `rtt_0ms` the measured loopback RTT is
  ~0.03 ms, so the test is **inapplicable** and 0 ms slowdowns remain valid
  even for groups with large handshake messages.
- If `observed_rtts > threshold_rtt_multiple`, the handshake **completed**
  (TLS 1.3, no HRR, one key share, all invariants pass) and exceeded the
  duration threshold. The group/scenario is classified `large_message`.
  Its observed timing, CPU, bytes and segment values are
  retained and reported, and **no finite `S_*` ratios are computed for that
  scenario** (all `S_*` null; slowdown status `large_message`; note
  "large_message: observed_rtts=… > 1.5 …; no finite S_* computed"). The
  group-level `status` becomes `large_message`, while its `rtt_0ms` scenario
  and `rtt_0ms` slowdowns remain `ok`/valid and are reported.
- This is **not** an HRR condition: HRR is separately forbidden and never a
  valid handshake (`hrr` must be false, `clienthello_count == 1`,
  `serverhello_count == 1`); `extra_rtts` (the raw HRR counter) is 0
  everywhere in the delivered run. `observed_rtts` includes CPU time, network
  delay and scheduling. Missing measured RTT disables classification.
- Delivered run separation at `rtt_50ms` (measured mean RTT 50.140 ms): max
  non-flagged `observed_rtts` ≈ 1.31, min flagged ≈ 2.06 (HQC/Frodo families);
  threshold 1.5 cleanly separates the clusters. 68 groups are `ok`; 24 groups
  (all HQC and FrodoKEM groups and their hybrids) are `large_message`. Their
  observed handshake medians are 103.3–174.9 ms (≈2.06–3.49× measured RTT)
  with large handshake flights (7.7–44.5 KB; 15–52 TCP segments in+out, i.e.
  7–25 inbound / 8–27 outbound median per handshake). All 24 completed TLS
  1.3 handshakes with no HRR and one key share; they are not handshake
  failures.
- **Where it appears:** `summary.json` → `tls.extra_rtt` (policy echo),
  `tls.large_message` (24 entries: group/algorithm/family/category/scenario,
  `observed_rtts`, median client handshake ns/ms, measured RTT, byte and TCP
  segment medians, `n`, reason/thresholds), per-group `status`/`classification`/
  `observed_rtts`/`large_message`, per-scenario `status`/`classification`/
  `observed_rtts`/`large_message_reason`/`large_message_note`/`extra_rtt`;
  `slowdowns.csv` rows with `status="large_message"` and all `S_*` empty;
  `summary.csv` → `tls_observed_rtts` rows and timing rows with
  `status="large_message"`; `report.md` §8.3 (extra-RTT table + explanation)
  and the per-scenario sections; figures mark `large_message` groups with `*`
  and exclude them from the slowdown charts.
- Raw timings, CPU, bytes, TCP segments/RTT and `observed_rtts` are retained
  for audit/recompute; `tls.failures` remains empty (flagged scenarios are not
  failures).

---

## 9. Memory definitions and measurement methodology

Memory is reported in three clearly separated forms. **Static key sizes are
not process memory** and must never be presented as such.

### 9.1 Static algorithm sizes (bytes)

From liboqs (`OQS_KEM->length_*`) and recorded in inventory/validation/summary:
`public_key_bytes`, `secret_key_bytes`, `ciphertext_bytes`,
`shared_secret_bytes`. These are the algorithm's key/ciphertext sizes — useful
for understanding key-share and message-size overhead (e.g. TLS key-share
limits and `S_bytes`), not for runtime memory claims.

### 9.2 Process RSS (KiB)

Collected from Linux `/proc/self/status` (`VmRSS` for baseline/end, `VmHWM`
for peak) and, as a fallback only, `getrusage(RUSAGE_SELF).ru_maxrss` (KiB on
Linux). Process JSON `rss.source` is `"procfs_vmrss+procfs_vmhwm"`.

- `rss_baseline_kib`: VmRSS after long-lived initialization (liboqs/provider/
  `SSL_CTX`/certificate setup) and immediately before the first measured
  algorithm/connection.
- `rss_peak_kib`: **VmHWM** (the per-mm high-water mark of resident set size,
  read at the end of the process). **Why not `ru_maxrss`:** on WSL2 kernel
  6.18 (observed) `ru_maxrss` is inherited across `fork`+`exec`, so a child
  process can report the parent's (shell/orchestrator's) peak RSS rather than
  its own. `VmHWM` is per address-space and is reset on `exec`, which is the
  process peak we intend to measure. If `/proc/self/status` has no `VmHWM`
  line, the harness falls back to `ru_maxrss`; the recorded `rss.source`
  string remains `procfs_vmrss+procfs_vmhwm`.
- `rss_end_kib`: VmRSS at process end.
- `rss_delta_peak_kib = peak − baseline`, `rss_delta_end_kib = end − baseline`
  (null if negative).
- `rss.valid` is `true` only when the process is attributable to a single
  KEM (`--single-algorithm` process) or a single TLS group (each TLS
  invocation), otherwise `false` (multi-algorithm KEM processes). The
  orchestrator runs one single-algorithm process per KEM for RSS attribution.
- RSS includes shared libraries, mapped code, allocator arenas, stacks,
  page-cache effects and per-process overhead; it is coarse (page granularity)
  and includes baseline setup memory. It is **not** a per-operation measure
  and cannot prove the absence of small leaks. Peak RSS is process-lifetime,
  not per-handshake; deltas are relative to the recorded baseline.
- Server and client RSS are self-reported in their process JSONs and joined
  into the summary's memory section; `S_mem_peak_rss` uses peak RSS (VmHWM).

### 9.3 Heap accounting (`libmemcount.so`, `LD_PRELOAD`)

For per-operation dynamic allocation, a separate `--memory-probe` process is
run with `LD_PRELOAD=build/bench/bin/libmemcount.so`:

- The hook interposes the glibc public allocation entry points: `malloc`,
  `calloc`, `realloc`, `free`, `reallocarray`, `posix_memalign`,
  `aligned_alloc`, `memalign`, `valloc` and `pvalloc`; it accounts **usable
  heap bytes** via glibc `malloc_usable_size()`. Real entry points are
  resolved with `dlsym(RTLD_NEXT, ...)` (with `__libc_*` fallbacks before
  resolution, so the hook itself does not allocate). glibc 2.39 has no
  `_FORTIFY_SOURCE` allocation wrappers, so there are no `*_chk` allocation
  symbols to interpose; internal libc allocations via hidden aliases (e.g.
  `strdup`/`asprintf`/`fopen` buffers) are not traced, and frees of untracked
  pointers are clamped so the live counter never underflows. In the KEM/TLS
  operation windows virtually all heap traffic goes through the public malloc
  family (liboqs calls `malloc` directly; OpenSSL `CRYPTO_malloc` calls
  `malloc`). `realloc(ptr, n)` is accounted as releasing the old usable size
  and allocating the new usable size (`realloc(NULL, n)` is an allocation;
  `realloc(ptr, 0)` is treated as a free).
- Markers bracket only the benchmark call:
  - KEM: `memcount_marker_begin/end` around the KEM call; output buffers are
    allocated before the marker; warmup then measured samples (config: warmup
    1, iterations 1) emit memory fields;
  - TLS: markers around `SSL_connect` (client) / `SSL_accept` (server) only,
    in dedicated `heap_probe.*` processes at `rtt_0ms` (config: warmup 1,
    iterations 3); the heap probe is a separate short run, not the timing run.
- Fields: `heap_baseline_bytes` (live heap at marker begin), `heap_peak_bytes`
  (peak live heap during the window), `heap_peak_delta_bytes` (peak −
  baseline), `heap_alloc_bytes_total` (sum of usable bytes allocated in the
  window), `heap_alloc_count`, `heap_free_bytes_total`, `heap_live_bytes_after`
  (live heap at marker end). `heap_peak_delta_bytes` is the primary
  per-operation allocation figure; totals/counts describe churn.
- **Scope and limitations:** heap-only (glibc allocator); does **not**
  count stack, static/BSS storage, thread stacks, or direct `mmap`/`munmap`
  outside the allocator (for example OpenSSL's secure heap or any
  allocator bypass); internal libc allocations via hidden aliases and frees of
  untracked pointers are not traced (see above; in practice KEM/TLS operation
  traffic goes through the public malloc family); single-threaded, mutex-free
  counters intended for the benchmark processes (not a general-purpose
  multithreaded profiler); initialization allocations before the marker are
  baseline, not per operation; free/alloc churn after the marker is not
  attributed.
- **Timing is perturbed** by interposition, so memory-probe records carry
  `timing_instrumented: true` and are **excluded from timing statistics**.
  Memory-probe timing must not be reported as latency.
- KEM memory probe = one self-test then per-operation warmup/measured samples
  with markers around the KEM call; TLS heap probe = separate server/client
  processes with markers around the handshake call. Output buffers are
  allocated outside the marker window.

### 9.4 TLS long-run RSS and trend

To look for leak/cache growth over repeated handshakes, a separate long-run
RSS pass runs at `rtt_0ms` for a **representative** subset (default: primary
baseline + one group per `family` (lattice, code) × `category` (pure_pq,
hybrid) × security level (128, 192, 256), capped at 12 groups total
including the baseline; config `tls.memory.long_run_selection:
representative`, `max_long_run_groups: 12`), with warmup 5 and 100 measured
connections. RSS is
sampled after each connection (`rss_kib`; `rss_trace_in_timing_runs` also
records RSS in timing runs). The summary reports per side:

- `first_kib`, `last_kib`, `min_kib`, `max_kib`, `delta_kib` (= last − first),
  `retained_kib` (= delta), `retained_percent` (= delta/first × 100),
  `slope_kib_per_connection` (ordinary least-squares slope over connection
  index) and `n`.

**Dedicated long-run vs timing-run fallback:** the dedicated long-run pass
covers the representative subset selected above (12 groups in the delivered
run) and is recorded with `rss_trend.source: "long_run"` (100 points). For
groups outside that subset, `memory.tls.<group>.rss_trend` is a fallback
derived from the timing run's per-connection RSS trace
(`source: "timing_rss_trace"`, 15 or 30 points). The CSV uses
`memory.long_run.*` rows **only** for groups with a dedicated long-run trace
and `memory.timing_rss.*` rows for the fallback groups; the report's long-run
discussion and `tls_rss_trend.png` show the dedicated long-run groups.

This is a coarse growth indicator: 100 handshakes, one process, allocator/page
noise, and no forced GC/fragmentation control. A near-zero slope/retention is
consistent with no obvious per-handshake leak; it is **not** a proof of
absence of leaks, and a small positive slope may be allocator growth, caching
or noise. It is not a substitute for a memory-safety audit.

### 9.5 Where memory numbers appear

- Raw: KEM `memory.jsonl` samples (heap fields + `rss_kib`); TLS
  `heap_probe.*.jsonl` and `long_run.*.jsonl` (+ timing samples' `rss_kib`);
  process JSONs (`rss`, `cpu`, `memory_hook`).
- `summary.json`: `kem.algorithms.<a>.memory` (process RSS, per-operation heap
  medians, probe presence); `memory.tls.<group>` (server/client RSS,
  `single_handshake` heap medians, `rss_trend`); `slowdowns` memory ratios.
- `summary.csv`: headline `operation="memory"` rows (KEM: process RSS delta
  peak in bytes; TLS: median per-handshake heap peak delta in bytes), detail
  `memory.<metric>` rows (TLS heap/RSS; KEM `memory.<op>.<metric>`), and
  `memory.long_run.*` (dedicated long-run groups) or `memory.timing_rss.*`
  (timing-run fallback) rows. Process RSS values are converted KiB → bytes
  (unit `bytes`); heap rows are bytes; alloc-count rows unit `count`; `slope`
  is KiB/connection. The CSV also carries `operation="tls_observed_rtts"`
  rows (unit `rtt_multiple`; `observed_rtts`, `status` `ok`/`large_message`)
  at scenarios where the extra-RTT rule applies (92 rows at `rtt_50ms`, none
  at `rtt_0ms`); TLS timing rows for `large_message` groups keep their
  observed stats/`n` with `status="large_message"`. See
  [`SCHEMA.md`](SCHEMA.md) §10.
- Figures: `kem_memory.png`, `tls_memory.png`, `tls_rss_trend.png` (dedicated
  long-run traces) where data exists.

---

## 10. Failure semantics and statuses

Failures are **recorded, visible and never silently dropped**. They are
represented in raw records (`status`, `ok`, `error`, `checks`, `failure_reason`),
in the process JSONs, in `summary.json` (`failures`, error buckets,
`status`/`failure_reason`), in `summary.csv` (`status` column) and in
`report.md`; failed/missing data appears as `null`/`—` with a status, never as
a finite number and never as 0.

- **KEM:** a correctness mismatch in the self-test or any sample is fatal:
  sample `status:"failed"`, `ok:false`, run exits **4**. Unknown/missing
  algorithm or liboqs failure exits **3**; usage errors exit **2**.
- **TLS statuses:** `ok`; `connect_failed`, `accept_failed`, `handshake_failed`,
  `timeout` (per-connection `SO_RCVTIMEO`/`SO_SNDTIMEO` and accept timeout;
  failure is recorded and the run continues where possible), `setup_failed`;
  `hrr` (HelloRetryRequest detected via message callback: ClientHello count
  > 1 or ServerHello random equal to the RFC 8446 HRR magic; never a valid
  benchmark handshake); `resumed` (`SSL_session_reused != 0`);
  `wrong_group` (negotiated group ≠ target); `wrong_version` (not TLS 1.3);
  `wrong_cipher`; `cert_verify_failed`; `cert_fingerprint_mismatch`;
  `ticket_issued`; `early_data`; `extra_key_share`; `missing_key_share`;
  `extra_group`; `missing_group`; `server_key_share_invalid`;
  `group_unavailable`; `memory_hook_missing`. Category-specific errors are
  also recorded in the `error` string and `checks`. (A group whose key share
  or handshake exceeds the configured TLS framing limits is recorded as
  failed/large-message, not silently skipped; with this provider all 90
  advertised groups negotiated successfully in M1 smoke, and Classic
  McEliece is not advertised as a TLS group at all.)
- **Join and validity:** an attempt is valid only if both client and server
  records exist, both are `ok`, and all checks pass. If one side records a
  failure and the other does not, the joined attempt is failed. Server/client
  processes must exit cleanly after `W+N` attempts or the timeouts.
- **Error buckets (summary):** `total`, `failed`, `hrr`, `resumed`,
  `wrong_group`, `wrong_version`, `timeout`, `other` — mutually exclusive
  categories per attempt; detailed failures are listed with `group`,
  `scenario`, `connection_index`, `phase`, `category`, client/server status
  and error.
- **Groups/algorithms:** `status` values: `ok`, `failed`, `unsupported`,
  `skipped` (e.g. required RTT scenario unavailable, or a group deliberately
  not run under the configured filters), and `large_message` (transport
  extra-RTT classification, §8.1: the handshake completed with all invariants
  valid, but `observed_rtts` exceeded the threshold at a non-trivial measured
  RTT; raw timing/CPU/bytes/segments are retained, no finite `S_*` ratios are
  computed for that scenario, and the group/scenario is listed explicitly in
  the summary/report). A `large_message` scenario is **not** a handshake
  failure and does not invalidate the same group's `rtt_0ms` results; a failed
  group has `failure_reason` and receives no finite slowdowns.
- **Discovery failures never hide a group:** every discovered KEM/group is
  listed in the inventory with its smoke/validation status; failures/skips
  are reported. Classic McEliece is recorded as KEM-only (`tls_status:
  not_exposed_by_provider`) because oqs-provider 0.4.0 does not expose it as
  a TLS group; it is benchmarked as a KEM primitive.
- **Exit codes** (`pqbench`): `0` success; `2` usage/config (bad flags,
  unknown profile/group/scenario, non-empty run dir without `--force`);
  `3` environment/toolchain unavailable or forbidden (missing binaries,
  formal guard, native Windows, missing inventory with `--no-discover`);
  `4` baseline/required validation or correctness failure; `5` requested
  target group/algorithm failed (explicit single-target failure, or any
  failure under `--strict`); `6` required RTT scenario unavailable/permission
  denied; `130` interrupted. For a full-matrix run, failures/unavailable
  groups are recorded and the run exits `0` if the baseline and required
  smoke checks pass and failures are fully represented; `--strict` makes any
  group/algorithm failure exit `5`. Explicit single-target failures exit `5`.
- **`large_message` classifications.** Two distinct mechanisms share the
  name:
  1. **Extra-RTT transport classification** (§8.1, `analysis.extra_rtt`): at a
     scenario with measured RTT ≥ 5 ms, `observed_rtts = median(client
     handshake duration) / measured mean RTT` > 1.5 ⇒ group/scenario
     `large_message`, no finite `S_*` for that scenario. This is the rule that
     flags 24 groups at `rtt_50ms` in the delivered run (HQC/Frodo families
     and hybrids) while leaving `rtt_0ms` unchanged.
  2. **TLS framing limits** (`tls.limits`: `max_key_share_bytes: 65535`,
     `max_handshake_bytes: 1048576`): a group whose key share/handshake cannot
     be negotiated within TLS framing is recorded as failed/large-message and
     not silently skipped. With this provider all 90 advertised groups
     negotiated successfully in M1 smoke; no group hits the framing limits.
  KEM size limits (`record_large_above`) are informational markers; Classic
  McEliece is still benchmarked as a KEM primitive. Neither classification is
  hidden: both are recorded in summary/report.

---

## 11. Known limitations and interpretation caveats

1. **Pre-release / legacy toolchain.** OpenSSL 3.2.0-alpha2 is a September
   2023 alpha; oqs-provider 0.4.0 is from August 2022; liboqs 0.7.2 is from
   March 2023. Results describe this pinned combination only and are not
   production-grade security or performance claims.
2. **Kyber round 3 ≠ ML-KEM.** liboqs 0.7.2 exposes round-3 Kyber; FIPS-203
   ML-KEM is a different algorithm/parameter encoding. Do not label Kyber
   results as ML-KEM or compare directly with ML-KEM implementations.
3. **Narrow algorithm scope.** Only liboqs 0.7.2 KEMs and the 90 oqs-provider
   0.4.0 TLS groups are measured. Classic McEliece is KEM-only (not a TLS
   group). Signatures, non-OpenSSL stacks (e.g. Java), and other algorithm
   families are out of scope. Some liboqs 0.7.2 algorithms are legacy/round-3
   candidates that were later changed or not standardized.
4. **One profile.** Only `oqs-3.2.0-alpha2__oqsprov-0.4.0` is pinned and
   verified. Comparisons across profiles/versions require separate runs and
   baselines; no cross-profile absolute timing is valid.
5. **WSL2 / Docker are virtualized.** WSL2 (Hyper-V VM) and containers add
   scheduling/virtualization overhead and are not formal-eligible. The
   delivered run is WSL2 development-validation. No formal bare-metal/VM data
   was collected.
6. **Small sample sizes and tail statistics.** n is 15–30 per handshake
   statistic (fewer for slow KEMs constrained by time budgets); p95/p99 with
   n≈15–30 are interpolated near the sample extremes and have high
   uncertainty. No confidence intervals, significance tests, outlier
   rejection or repeated independent runs are implemented. Single-run medians
   are sensitive to CPU frequency, turbo, governor, SMT and background load.
7. **CPU tuning / affinity.** liboqs is built with `-march=native` for the
   build host; results are not portable across CPU models. Affinity defaults
   to CPUs 2/6 and falls back to unpinned with a warning when unavailable;
   SMT-sibling placement is recorded as a caveat. Governor/turbo/SMT state is
   `"unavailable"` where sysfs does not expose it (WSL2). Actual affinity is
   recorded in metadata/process JSON — check it before quoting pinned results.
8. **RTT scenario accuracy.** `rtt_0ms` is loopback with measured ping RTT
   (≈ tens of microseconds, not literal 0). `rtt_50ms` uses `tc netem` 25 ms
   one-way delay per egress; the achieved RTT is measured via ping
   (≈ 50–55 ms in WSL2) and recorded, with tolerance checks. Ping is not a
   per-handshake RTT measurement; netem timing granularity, queueing,
   veth/netns overhead, scheduling and clock jitter add noise. There are no
   loss/reordering/bandwidth impairments, and the scenario is skipped (or
   exit 6) without root/CAP_NET_ADMIN. Absolute RTT differs between hosts and
   runs; use the recorded actual RTT.
9. **No packet capture and limited RTT accounting.** `tcp_segs_in/out` and
   `tcp_rtt_us` come from `TCP_INFO` after the handshake, not from pcap.
   `extra_rtts` counts HRR only (and HRR is not a valid sample); TCP
   retransmissions are not counted. Handshake bytes are TLS record bytes
   (wire scope) or handshake-message bytes (fallback), excluding TCP/IP
   headers and post-handshake close traffic; client and server byte counters
   are each side's view. There is no per-packet timing/RTT breakdown or
   exact round-trip count from a capture.
10. **Serial, single-connection design.** One connection at a time, no
    concurrency, no throughput, no connection-rate or server-scale
    measurement, no load/noise conditions. Handshakes are fresh full
    handshakes with no resumption/tickets/0-RTT (by design) and no client
    auth.
11. **Heap accounting scope.** `libmemcount` covers glibc heap usable bytes
    only, single-threaded; excludes stack/static/thread stacks/direct
    `mmap` (e.g. OpenSSL secure heap), and initialization before the marker.
    It perturbs timing (records flagged `timing_instrumented` and excluded
    from timing). KEM memory probe is one measured sample per operation (warmup
    1/iterations 1); TLS heap probe is 3 measured handshakes per side at
    0 ms. Heap totals are allocator-level, not algorithm-optimal memory usage.
12. **RSS is coarse and process-scoped.** VmRSS (baseline/end) and VmHWM
    (peak; `ru_maxrss` fallback) include shared libraries, allocator arenas,
    page cache and setup memory; baseline/peak/end depend on allocator
    behaviour and process lifecycle. On WSL2 kernel 6.18 `ru_maxrss` is
    inherited across fork+exec, which is why VmHWM is used for peak; the
    harness falls back to `ru_maxrss` only if VmHWM is unavailable. RSS is
    valid only for single-algorithm/single-group processes; peak is lifetime,
    not per-handshake. Long-run RSS uses ≤12 representative groups × 100
    handshakes at 0 ms; a flat trend is not proof of leak-freedom and a small
    rise may be allocator/cache growth or noise.
13. **perf not available in WSL2/containers.** `perf.available: false` is
    recorded with a reason; cycles/instructions are absent. No counts are
    invented. On bare metal/VM, optional `perf stat` KEM runs may provide
    cycles/instructions; TLS CPU time (`CLOCK_PROCESS_CPUTIME_ID`) remains the
    primary CPU metric. `perf` values are never required for a run to pass.
14. **Single-host, single-run evidence.** The delivered validation run is one
    WSL2 run on one machine; run-to-run variability, host-to-host variability
    and longer-term memory behaviour are not characterized. Formal
    bare-metal/VM collection remains future work; the reproducible pipeline
    is supplied for it.
15. **Software-only measurement.** No hardware counters except optional perf
    (unavailable here); no power, energy, thermal or network-interface
    measurements; `clock_gettime` resolution and scheduling granularity
    bound the precision. Sub-microsecond differences should not be
    over-interpreted.
16. **Test certificates and isolated binds only.** Self-signed ECDSA P-256
    certs (test-only, 30-day validity) and loopback/private-netns binds; no
    real PKI, no public listeners; certificates are regenerated per run and
    their fingerprints recorded. Keys are test-only and kept in the run dir.
17. **Memory-probe and long-run groups are subsets.** Heap probe covers every
    group at 0 ms (`heap_probe_groups: ["all"]`); dedicated long-run RSS
    covers a representative subset (12 groups in the delivered run). Other
    groups have only the timing-run RSS trace fallback
    (`rss_trend.source: "timing_rss_trace"`, 15/30 points), which is not a
    substitute for a 100-handshake long-run trace.
18. **Environment-dependent graceful degradation.** perf, netem, CPU pinning
    and matplotlib may be unavailable; the pipeline records the reason and
    continues (or exits 6 for a required RTT scenario). A missing optional
    capability is visible in metadata/report; it is not silently ignored.
19. **Extra-RTT / `large_message` classification is a coarse heuristic.**
    `observed_rtts` divides the median client handshake wall time by the
    scenario's ping-measured **mean** RTT; the threshold 1.5× at measured RTT
    ≥ 5 ms is a policy choice (clean separation in the delivered run: ≤1.31
    non-flagged vs ≥2.06 flagged). It flags long handshakes at
    `rtt_50ms`. This ratio alone cannot count network round trips or
    attribute the delay to a specific cause. Flagged groups get no
    finite `S_*` at that scenario, so only the 68 `ok` groups are comparable
    at `rtt_50ms`; their `rtt_0ms` slowdowns remain valid. A different
    RTT/network path or threshold could change the flagged set.
20. **RSS-growth observation in hybrid groups.** In the delivered long-run
    pass (12 groups × 100 handshakes), five hybrid groups showed positive
    server-side retention of +216–276 KiB (client +224–300 KiB) over 100
    handshakes (~2.3–2.9%, slope ≈2.2–2.9 KiB/connection), while the pure-PQ
    groups stayed within 4–20 KiB and x25519 was flat. The cause was not
    isolated (allocator/cache growth vs provider/path behaviour); this is a
    follow-up observation, not a confirmed leak and not a clean bill of
    health.

---

## 12. perf (cycles/instructions) and graceful degradation

- **KEM only, optional:** when `perf` is available (`perf.enabled: true`,
  events `cycles,instructions`), the orchestrator runs `perf stat -e
  cycles,instructions` around a short single-algorithm KEM run and stores the
  raw output (`raw/kem/<algorithm>/perf.log` + `perf/perf.json`) and parsed
  counts in the summary. If `perf` or the PMU is unavailable, or the run
  fails, `metadata.perf.available` is `false` with the reason/stderr, the
  probe output is saved (`logs/perf_probe.log`), and the benchmark continues
  normally. `perf` is never required and never fails a benchmark; missing
  counts are `null`, never invented.
- **WSL2/containers:** `perf` is unavailable in WSL2 (the wrapper cannot find
  matching kernel tools and there is no PMU event source) and in containers
  generally. In the delivered WSL2 run, `perf.available: false` is expected
  and recorded.
- **TLS:** CPU time (`CLOCK_PROCESS_CPUTIME_ID`, `cpu_ns`) is the primary CPU
  metric for TLS; cycles/instructions are not collected for TLS handshakes.
- **Reporting:** `report.md` and `summary.json` state whether perf was
  available; no cycles/instructions are reported unless actually measured.
  `--skip-perf` / `--no-perf` disable the attempt.

---

## 13. Security and operating constraints

- **Legacy/pre-release crypto stack for benchmarking only.** OpenSSL
  3.2.0-alpha2 + liboqs 0.7.2 (round-3 Kyber) + oqs-provider 0.4.0 are not
  supported for production use, not audited for this use, and may contain
  known or unknown vulnerabilities. Never expose the benchmark or this
  toolchain to untrusted networks or use it to protect real data.
- **Isolated network only.** The TLS server binds only to loopback
  (`127.0.0.1`) or the private benchmark netns (`10.200.0.1` in
  `10.200.0.0/24`); the bind guard rejects other addresses. No public
  listener, no incoming connections from outside the host. The 50 ms scenario
  uses private namespaces and tears them down.
- **Throw-away test certs.** Self-signed ECDSA P-256 test certificates/keys
  are generated per run and stored in the run directory (`certs/`); they are
  test-only and must not be reused or trusted. Fingerprint/subject are
  recorded in metadata.
- **Loopback/isolated netns only**, and only on machines you control. Run
  benchmarks as a normal user where possible; grant root/CAP_NET_ADMIN only
  for the netem scenario. Be aware that `netem`/netns setup modifies host
  network namespaces (isolated, cleaned up).
- **No secrets in data.** Raw records and metadata contain no key material;
  the TLS test private key lives in the run's `certs/` directory as a
  test-only artifact. Do not commit real keys or private data into results.
- **Supply chain:** the build downloads pinned tarballs and verifies SHA-256
  checksums; the apt packages are from the distribution. Dockerfile and
  scripts are provided as-is for research use; review before running with
  elevated privileges. `LD_PRELOAD` (`libmemcount.so`) is used only in
  dedicated memory-probe processes.
- **Formal runs:** on a shared/bare-metal host, coordinate exclusive use,
  record CPU/governor/turbo/SMT state, and isolate the benchmark from other
  load.
