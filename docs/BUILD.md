# Building and installing the benchmark platform

This document explains how to build the **pinned toolchain** (OpenSSL
3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0) and the **C benchmark
harnesses** (`kem_bench`, `tls_bench`, `libmemcount.so`), how to verify the
installation, and how to run it on Linux, WSL2 and Docker.

For the user-facing overview and CLI, see [`README.md`](../README.md). For
metric definitions, see [`METHODOLOGY.md`](METHODOLOGY.md). For the Windows
workflow specifically, see [`WINDOWS_DEV.md`](WINDOWS_DEV.md).

---

## 0. Scope, status and data classification

| Question | Answer |
|---|---|
| Supported benchmark OS/arch | Linux x86_64 only. Native Windows cannot run benchmarks (the CLI refuses with exit code 3). |
| Formal data eligibility | Linux x86_64 **bare metal** or a **standalone Linux VM** (`data_class: "formal"`, `formal_data: true`). |
| WSL2 / Docker / containers | Always `data_class: "development-validation"`, `formal_data: false`. Cannot be promoted to formal data. |
| Where the build was validated | **WSL2 Ubuntu 24.04.4 x86_64** on Windows 11 (kernel `6.18.33.2-microsoft-standard-WSL2`), 20 vCPUs. The pinned toolchain built, loaded and passed TLS 1.3 smoke handshakes there; see [`M1_BUILD_REPORT.md`](M1_BUILD_REPORT.md) and `results/m1-toolchain/`. |
| Formal bare-metal/VM run | **Not performed** in this delivery. No formal timing data is claimed. |
| Docker image | `docker/Dockerfile` is **supplied but not executed** here (Docker was not available on the development host). Treat it as unverified until built once on a Docker-capable host. |

> **Security warning.** OpenSSL 3.2.0-alpha2 (September 2023 pre-release),
> liboqs 0.7.2 (round-3 Kyber, **not** FIPS-203 ML-KEM) and oqs-provider 0.4.0
> are legacy/pre-release research components. Do not use this toolchain for
> production, for protecting real traffic, or as a cryptographic reference.
> The benchmark binds only to loopback (`127.0.0.1`) or an isolated private
> network namespace (`10.200.0.0/24`), and uses throw-away self-signed test
> certificates. Run it only on machines you control.

---

## 1. Pinned toolchain

There is exactly **one** pinned default profile,
`oqs-3.2.0-alpha2__oqsprov-0.4.0`. No version substitution is allowed: if this
combination does not build, load, or negotiate pure-PQ/hybrid TLS groups, stop
and report instead of upgrading a component.

The authoritative machine-readable pins are
[`config/toolchains.yaml`](../config/toolchains.yaml),
[`VERSIONS.lock`](../VERSIONS.lock) and the constants at the top of
[`scripts/build_toolchain.sh`](../scripts/build_toolchain.sh). All three agree.

| Component | Version (date) | Tag | Commit | Archive SHA-256 | Installed under `/opt/pqbench` |
|---|---|---|---|---|---|
| OpenSSL | `3.2.0-alpha2` (2023-09-28, pre-release) | `openssl-3.2.0-alpha2` | `1e6b4baf546f46211e4f5c389c961d9878bbd198` | `acc5b9bf577a989543301a584df9d1c235004157bc90b5e69b4d74b4dbee0411` | `openssl-3.2.0-alpha2/` (libs in `lib64/`, modules in `lib64/ossl-modules/`, binary in `bin/openssl`) |
| liboqs | `0.7.2` (2023-03) | `0.7.2` | `ea44f391fd8f43dad6d42026e5c631f82e561a5a` | `8432209a3dc7d96af03460fc161676c89e14fca5aaa588a272eb43992b53de76` | `liboqs-0.7.2/` (libs in `lib/`, headers in `include/oqs/`) |
| oqs-provider | `0.4.0` (2022-08-22) | `0.4.0` | `3f3d8a8cf331c73a26fe93a598273997cb54eb4f` | `ffe0510fd5b41395cbaa80765b6fb06fb87e11fa7339cd65543c39b96292e883` | `oqs-provider-0.4.0/lib/oqsprovider.so` (also copied to `openssl-3.2.0-alpha2/lib64/ossl-modules/`) |

Upstream sources:

- OpenSSL: <https://github.com/openssl/openssl> (tarball
  <https://github.com/openssl/openssl/archive/refs/tags/openssl-3.2.0-alpha2.tar.gz>)
- liboqs: <https://github.com/open-quantum-safe/liboqs> (tarball
  <https://github.com/open-quantum-safe/liboqs/archive/refs/tags/0.7.2.tar.gz>)
- oqs-provider: <https://github.com/open-quantum-safe/oqs-provider> (tarball
  <https://github.com/open-quantum-safe/oqs-provider/archive/refs/tags/0.4.0.tar.gz>)

Important semantic notes:

- Kyber in liboqs 0.7.2 is **round-3 Kyber**, not FIPS-203 ML-KEM. Inventory,
  reports and docs keep the real names (`Kyber512`, `Kyber768`, `Kyber1024`,
  `Kyber*-90s`).
- oqs-provider 0.4.0 declares liboqs 0.7.2 as its compatible version. It
  reports version `0.4.0` and build info
  `OQS Provider v.0.4.0 based on liboqs v.0.7.2`.
- The provider exposes **90 TLS groups** (34 pure-PQ + 56 hybrid: 34
  ECP-hybrid + 22 ECX-hybrid) and **91 EVP KEMs** (34 pure + 57 hybrid).
  liboqs has **44 KEMs**, including 10 Classic McEliece variants which
  oqs-provider 0.4.0 does **not** expose as TLS groups (`x448_bikel3` is an
  EVP KEM but not a TLS group; Classic McEliece key shares exceed the TLS
  KeyShare 16-bit length bound).
- Hybrid names follow the actual provider convention: `p256_*`/`x25519_*` for
  128-bit KEMs, `p384_*`/`x448_*` for 192-bit KEMs, `p521_*` for 256-bit KEMs
  (for example `p384_kyber768`, `x448_kyber768`). There is no `p256_kyber768`
  or `x25519_kyber768` in this provider. Do not hardcode these names in code:
  discovery enumerates them from the provider's `TLS-GROUP` capability.

---

## 2. Prerequisites

Validated reference platform: **Ubuntu 24.04 LTS x86_64** (24.04.4 in WSL2),
GCC 13.3.0, CMake 3.28.3, Ninja 1.11.1, Python 3.12.3.

### 2.1 Ubuntu packages

```bash
sudo apt-get update
sudo apt-get install -y \
  build-essential cmake ninja-build pkg-config git wget curl ca-certificates perl \
  python3 python3-yaml python3-numpy python3-matplotlib \
  iproute2 iputils-ping util-linux procps jq time
```

- `build-essential` (GCC 13), `cmake`, `ninja-build`, `pkg-config`, `perl`
  (OpenSSL `Configure`), `git`, `wget`/`curl`, `ca-certificates` are required
  for the build.
- `python3` + `python3-yaml`, `python3-numpy`, `python3-matplotlib` are the
  only Python dependencies (the analysis/report layer uses PyYAML, numpy and
  matplotlib). Installing them via apt avoids PEP 668 `pip` issues; no
  virtualenv is required. `python3-pip` is optional and not needed. If you
  prefer pip, use a virtualenv (`python3 -m venv .venv && .venv/bin/pip
  install pyyaml numpy matplotlib`) and run `pqbench` with that interpreter.
- `iproute2` (`ip`, `tc`), `iputils-ping` and `util-linux` (`taskset`) are
  needed for the isolated-netns 50 ms RTT scenario and CPU affinity.
  `procps` is useful for diagnostics; `jq`/`time` are optional conveniences.
- **Do not install `libssl-dev`** (or otherwise link against the distribution
  OpenSSL). It is not needed and risks picking up the system `libssl.so.3`,
  which has the same SONAME as the pinned library but lacks
  `OPENSSL_3.2.0`. Build scripts explicitly point CMake at `/opt/pqbench`.
- `linux-tools-*`/`perf` is optional. On WSL2 the `perf` wrapper cannot find
  matching kernel tools and there is no PMU event source; the platform
  records `perf.available: false` and continues (see §14). On bare metal/VM,
  installing `linux-tools-generic` enables optional `cycles`/`instructions`
  collection for KEM runs.

### 2.2 Resources

- Disk: allow roughly **1–2 GB** for sources, build trees, cached tarballs and
  the install prefix. In the validated WSL2 run: `/opt/pqbench` ≈ 37 MB,
  `$HOME/pqbench` (src + build + downloads) ≈ 300 MB. The repository's
  `build/bench` is small (a few MB).
- CPU/RAM: any x86_64 CPU; the build is parallel and fast on a modern
  laptop (about 40 s OpenSSL, 40 s liboqs, <10 s provider with 20 jobs).
- Network: required only during the build (apt packages + the three pinned
  tarballs) and for cloning/copying the repository. Benchmark execution itself
  needs no network beyond loopback/private netns.
- Privileges: the normal build/run works as an unprivileged user if that user
  can write the toolchain prefix (default `/opt/pqbench`; either create it
  owned by the user once, or pass `--prefix` / `--toolchain-prefix`).
  `rtt_50ms` needs root or `CAP_NET_ADMIN` for network namespaces + `tc netem`;
  if unavailable it is skipped or the run exits 6 when that scenario is
  required (see [`METHODOLOGY.md`](METHODOLOGY.md) §7).

---

## 3. Paths and environment variables

Defaults (see [`config/bench.yaml`](../config/bench.yaml) and
[`config/toolchains.yaml`](../config/toolchains.yaml)):

| Path | Default | Meaning |
|---|---|---|
| Toolchain prefix | `/opt/pqbench` | Installed pinned toolchain |
| OpenSSL prefix | `/opt/pqbench/openssl-3.2.0-alpha2` | `lib64/`, `bin/openssl`, `lib64/ossl-modules/` |
| liboqs prefix | `/opt/pqbench/liboqs-0.7.2` | `lib/liboqs.so.*`, `include/oqs/` |
| oqs-provider prefix | `/opt/pqbench/oqs-provider-0.4.0` | `lib/oqsprovider.so`, optional `oqs.cnf` |
| Harness binaries | `build/bench/bin/` | `kem_bench`, `tls_bench`, `libmemcount.so` |
| Test certs | `build/certs/` | Generated ECDSA P-256 self-signed cert/key |
| Results | `results/<run-id>/` | Run directories |
| Sources / build / downloads | `$HOME/pqbench/{src,build,downloads}` | Toolchain build scratch |
| Toolchain logs | `/opt/pqbench/logs/` | `openssl-build.log`, `liboqs-build.log`, `oqs-provider-build.log`, verification logs |

Environment overrides understood by the build scripts and the orchestration
layer:

| Variable | Effect |
|---|---|
| `PQ_BENCH_TOOLCHAIN_PREFIX` | Base toolchain prefix (default `/opt/pqbench`) |
| `PQ_BENCH_OPENSSL_PREFIX` | OpenSSL prefix (default `<toolchain>/openssl-3.2.0-alpha2`) |
| `PQ_BENCH_LIBOQS_PREFIX` | liboqs prefix (default `<toolchain>/liboqs-0.7.2`) |
| `PQ_BENCH_OQS_PROVIDER_PREFIX` | oqs-provider prefix (default `<toolchain>/oqs-provider-0.4.0`) |
| `PQ_BENCH_BUILD_DIR` | Harness build directory (default `build/bench`) |
| `PQ_BENCH_SRC_DIR`, `PQ_BENCH_BUILD_ROOT`, `PQ_BENCH_DOWNLOADS_DIR` | Toolchain source/build/download scratch dirs |
| `OPENSSL_ROOT_DIR`, `LIBOQS_ROOT` | Highest-priority OpenSSL/liboqs prefixes for `build_bench.sh` |
| `CC` | C compiler (default `gcc`) |
| `OPENSSL_CONF` | Optional: point at `/opt/pqbench/oqs-provider-0.4.0/oqs.cnf` to auto-load providers in `openssl` CLI commands |

Overrides are recorded in run metadata (`metadata.json`) and config snapshots.
`--profile`, `--prefix` and the other CLI options below take precedence over
the defaults.

---

## 4. Build and verify (Linux x86_64)

Everything below is run from the repository root. The build scripts are
non-interactive, ASCII-only, idempotent, and safe to call from a Dockerfile as
root or from a normal user shell.

```bash
# 1) Build the pinned toolchain under /opt/pqbench (default profile).
scripts/build_toolchain.sh

# 2) Build the harnesses into build/bench/bin/.
scripts/build_bench.sh

# 3) Verify toolchain + provider + inventory + 4 TLS 1.3 smoke handshakes.
scripts/build_toolchain.sh --check

# 4) Verify harness binaries, RPATH and linked libraries.
scripts/build_bench.sh --check

# 5) Validate the installed environment from the orchestration layer and run
#    quick handshakes (classification: development-validation on WSL2).
./pqbench validate --smoke
```

The repository root wrapper `./pqbench` is equivalent to
`PYTHONPATH=python python3 -m pqbench`. If the wrapper is not executable on
your filesystem (for example a `noexec`/DrvFs mount), run
`PYTHONPATH=python python3 -m pqbench ...` instead.

If `/opt/pqbench` is not writable by your user, either create it once with the
right ownership or install under your own prefix:

```bash
sudo install -d -o "$USER" -g "$(id -gn)" /opt/pqbench
# or:
scripts/build_toolchain.sh --prefix "$HOME/pqbench-install"
PQ_BENCH_TOOLCHAIN_PREFIX="$HOME/pqbench-install" scripts/build_bench.sh
PQ_BENCH_TOOLCHAIN_PREFIX="$HOME/pqbench-install" ./pqbench validate --smoke
```

### 4.1 What `scripts/build_toolchain.sh` does

```
scripts/build_toolchain.sh [--profile NAME] [--prefix DIR] [--src-dir DIR]
    [--build-dir DIR] [--downloads-dir DIR] [--log-dir DIR] [--jobs N]
    [--clean] [--force] [--reset-sources] [--no-download]
    [--check] [--no-smoke] [--skip-openssl] [--skip-liboqs] [--skip-provider]
    [--help]
```

Defaults: prefix `/opt/pqbench` (or `$PQ_BENCH_TOOLCHAIN_PREFIX`); sources
`$HOME/pqbench/src`; builds `$HOME/pqbench/build`; downloads
`$HOME/pqbench/downloads`; logs `<prefix>/logs`; jobs `nproc`.

For each missing/unverified component the script:

1. **Ensures the pinned source.** If a source tree already exists at the
   pinned commit it is used; if it is at a different commit the script stops
   (use `--reset-sources` to check out the pinned commit, which discards local
   changes in those source trees). Otherwise the pinned release tarball is
   downloaded into the downloads directory, its **SHA-256 is verified**, and
   it is extracted. The default profile's pins are built into the script; a
   non-default `--profile` is parsed from `config/toolchains.yaml` (needs
   `python3` + PyYAML).
2. **Builds OpenSSL 3.2.0-alpha2 out-of-tree** with:
   `perl Configure linux-x86_64 --prefix=<prefix> --openssldir=<prefix>/ssl
   --libdir=lib64 shared no-docs no-tests -Wl,-rpath,<prefix>/lib64`, then
   `make -jN`, then `make install_sw install_ssldirs`. Note: libraries are
   installed into **`lib64/`**, not `lib/`; the RUNPATH is set to `lib64/`.
   `install_ssldirs` is required because the configured `OPENSSLDIR` would
   otherwise be missing.
3. **Builds liboqs 0.7.2** with CMake/Ninja:
   `CMAKE_BUILD_TYPE=Release`, `BUILD_SHARED_LIBS=ON`,
   `OQS_BUILD_ONLY_LIB=ON`, `OQS_DIST_BUILD=OFF`, `OQS_USE_OPENSSL=ON`,
   `OQS_OPT_TARGET=auto`, `OPENSSL_ROOT_DIR=<pinned OpenSSL>`,
   `CMAKE_INSTALL_LIBDIR=lib`, and RUNPATH set to the pinned OpenSSL `lib64/`.
   - `OQS_OPT_TARGET=auto` compiles liboqs for the **build host CPU**
     (`-march=native`). Rebuild liboqs if you move the binaries to a
     different CPU model; binary caches are not portable across CPU
     generations.
   - **GCC 13 workaround:** liboqs 0.7.2 compiles with `-Werror`. GCC 13 added
     `-Wenum-int-mismatch`, which fires on FrodoKEM's int-returning wrappers
     versus `OQS_STATUS` declarations. The script creates a compiler launcher
     (`$BUILD_ROOT/gcc-compat-wrapper.sh`) that appends
     `-Wno-enum-int-mismatch` **after** all flags via
     `CMAKE_C_COMPILER_LAUNCHER`; `-Werror` remains active for every other
     diagnostic and **no liboqs source is patched** (`patches/` is empty).
4. **Builds oqs-provider 0.4.0** against the pinned OpenSSL and liboqs
   (`OPENSSL_ROOT_DIR`, `CMAKE_PREFIX_PATH`, `liboqs_DIR`,
   `CMAKE_INSTALL_RPATH`), using `-DOPENSSL_BLDTOP=/nonexistent-pqbench-openssl-test-tree`
   so the upstream bundled tests (which need OpenSSL's test certs and
   `libtestutil.a`, not built for this pinned install) are not configured;
   validation is done by this script instead. There is **no upstream install
   target**: the script installs `oqsprovider.so` to both
   `/opt/pqbench/oqs-provider-0.4.0/lib/oqsprovider.so` and
   `/opt/pqbench/openssl-3.2.0-alpha2/lib64/ossl-modules/oqsprovider.so`,
   and writes an optional auto-load config
   `/opt/pqbench/oqs-provider-0.4.0/oqs.cnf`.
5. Verifies the component and records logs under `/opt/pqbench/logs/`.

Idempotence and rebuilds:

- Re-running skips components that are already installed and verified
  (`--force` rebuilds selected components; `--clean` removes the selected
  install prefixes/build dirs first and rebuilds from pinned sources).
- `--check` builds nothing: it verifies versions, provider loading, KEM
  inventory counts, the TLS-GROUP capability count and (unless `--no-smoke`)
  four real TLS 1.3 handshakes (`x25519`, `kyber768`, `hqc128`,
  `p384_kyber768`).
- `--skip-openssl`, `--skip-liboqs`, `--skip-provider` limit the work.
- Exit codes: `0` success, `1` build/verification failure, `2` usage/config
  error.

Expected inventory on this profile (enforced by `--check`): 44 liboqs KEMs
(10 Classic McEliece); 91 oqsprovider EVP KEM entries (34 pure + 57
hybrid-prefixed; `openssl list -kem-algorithms` shows 95 including 4
default-provider entries); 90 TLS groups (34 pure + 34 ECP-hybrid + 22
ECX-hybrid).

### 4.2 What `scripts/build_bench.sh` does

```
scripts/build_bench.sh [--build-dir DIR] [--build-type Release] [--jobs N]
    [--clean] [--configure-only] [--allow-missing] [--check]
    [--toolchain-prefix DIR] [--help]
```

- Configures the root `CMakeLists.txt` with CMake + Ninja for fresh build
  directories (an existing `build/bench/CMakeCache.txt` keeps its recorded
  generator — the current `build/bench` cache uses Unix Makefiles from an
  earlier manual configure) and builds:
  - `build/bench/bin/kem_bench` — generic liboqs KEM harness;
  - `build/bench/bin/tls_bench` — generic OpenSSL TLS 1.3 harness;
  - `build/bench/bin/libmemcount.so` — `LD_PRELOAD` heap-accounting hook;
  - `build/bench/build_config.txt` — resolved build configuration
    (compiler, OpenSSL version, prefixes, RPATH, flags).
- Passes `-DOPENSSL_ROOT_DIR`, `-DLIBOQS_ROOT` and `CMAKE_PREFIX_PATH` for the
  pinned toolchain, and embeds an RPATH for the pinned `lib64` and liboqs
  `lib` directories so the binaries do not pick up the system OpenSSL.
- `--check` verifies existing artifacts, RPATH and linked libraries without
  building; `--clean` wipes the build directory first; `--configure-only` and
  `--allow-missing` support partial source trees (the harness sources are
  provided by the C implementation; if a source directory is empty the
  corresponding target is skipped).
- The script does not generate certificates; the orchestration layer creates
  test certificates under `build/certs/` / per-run `certs/`.
- Exit codes: `0` success; `1` build/verification failure (missing artifacts,
  unresolved libraries, configure/build error); `2` usage/config error (bad
  option, bad `--jobs`, missing sources when not `--allow-missing`).

Validated build times on the reference WSL2 machine (20 jobs; see
[`M1_BUILD_REPORT.md`](M1_BUILD_REPORT.md) §4.4): original OpenSSL build ≈ 41 s,
scripted clean rebuild compiled all OpenSSL objects in ≈ 43 s (link/install
was delayed by a host scheduling pause), liboqs ≈ 48 s, oqs-provider < 10 s;
harness build a few seconds. Total clean toolchain build is a couple of
minutes including downloads.

The M1 evidence also records which `build_toolchain.sh` paths were exercised:
`--check`, `--check --no-smoke`, clean scripted rebuild into a separate prefix
(byte-identical 90-group inventory), idempotent re-run, help/usage errors.
`--clean`/`--force` end-to-end on `/opt/pqbench`, `--no-download` offline,
`--reset-sources` and a successful non-default profile build were **not**
separately exercised in M1; the code paths exist and are documented above.

---

## 5. Provider loading environment

Every process that loads the pinned OpenSSL, liboqs or oqs-provider must see:

```bash
export LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib
export OPENSSL_MODULES=/opt/pqbench/oqs-provider-0.4.0/lib
```

- The harness binaries embed an RPATH for those directories, but
  `LD_LIBRARY_PATH` is still required for the `openssl` CLI, for `perf`
  wrapping, and as a safety net. The orchestration layer exports both
  variables to every child process; `tls_bench` additionally accepts
  `--provider-path DIR`.
- oqs-provider must be loaded **explicitly alongside the default provider**:
  `OSSL_PROVIDER_load(NULL, "default")` and
  `OSSL_PROVIDER_load(NULL, "oqsprovider")` (or `openssl ... -provider default
  -provider oqsprovider`). The default provider supplies classical primitives
  (X25519, P-256/384/521, ECDSA, TLS record protection) that oqs-provider
  relies on.
- `oqs.cnf` (`/opt/pqbench/oqs-provider-0.4.0/oqs.cnf`) can auto-load both
  providers for CLI use: `OPENSSL_CONF=/opt/pqbench/oqs-provider-0.4.0/oqs.cnf
  openssl list -providers -verbose`. The benchmark harnesses load providers
  programmatically and do not require `OPENSSL_CONF`.

Manual smoke checks (with the two env vars exported):

```bash
/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl version
# OpenSSL 3.2.0-alpha2 28 Sep 2023 (Library: OpenSSL 3.2.0-alpha2 28 Sep 2023)

/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl list -providers \
  -provider default -provider oqsprovider
# Providers:
#   default      ... version: 3.2.0  status: active
#   oqsprovider  ... version: 0.4.0  status: active

/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl list -kem-algorithms \
  -provider default -provider oqsprovider
# 4 default-provider entries (EC, RSA, X25519, X448) + 91 oqsprovider entries

ldd build/bench/bin/tls_bench | grep -E 'ssl|crypto|oqs'
# must resolve to /opt/pqbench/.../lib64/libssl.so.3, libcrypto.so.3 and
# /opt/pqbench/liboqs-0.7.2/lib/liboqs.so.* -- never /lib/x86_64-linux-gnu

./pqbench groups        # discovered TLS groups (after discovery/inventory)
./pqbench algorithms    # discovered KEM algorithms
```

> OpenSSL 3.2.0-alpha2's `openssl list` has **no** `-tls-groups` option. The
> provider's TLS groups come from the `TLS-GROUP` provider capability and are
> enumerated by `tls_bench --list-groups` / `pqbench groups` / discovery
> (`scripts/discover_algorithms.py`). Do not try to derive TLS groups from
> `openssl list -kem-algorithms`: the KEM list contains hybrid-prefixed EVP
> KEMs and `x448_bikel3` which is not a TLS group.

### 5.1 lib vs lib64 and the SONAME trap

OpenSSL 3.2.0-alpha2 installs its shared libraries into **`lib64/`**
(`--libdir=lib64`); liboqs installs into `lib/`. The host's system
`/lib/x86_64-linux-gnu/libssl.so.3` has the same SONAME (`libssl.so.3`) as the
pinned OpenSSL but lacks the `OPENSSL_3.2.0` symbol version. If the loader
picks up the system library, you see errors such as
`version 'OPENSSL_3.2.0' not found`, `undefined symbol: SSL_get0_group_name`,
or the provider fails to load. Diagnose with:

```bash
ldd build/bench/bin/tls_bench
readelf -d build/bench/bin/tls_bench | grep -E 'RPATH|RUNPATH'
LD_DEBUG=libs build/bench/bin/tls_bench --version 2>&1 | grep 'libssl'
```

Fix: always export `LD_LIBRARY_PATH` as above before invoking anything that
loads the pinned stack, keep `libssl-dev` uninstalled, and rebuild the
harnesses with `scripts/build_bench.sh` if their RPATH is wrong. An early
manual build used `-Wl,-rpath,.../lib` while OpenSSL installed into `lib64/`;
that RUNPATH is ineffective, which is why the scripts now use `lib64/` and
also require `LD_LIBRARY_PATH`.

---

## 6. Clean Linux x86_64 quick start

For a fresh Ubuntu 24.04 bare-metal or standalone-VM host (the formal-data
path):

```bash
# Prerequisites (one-time)
sudo apt-get update
sudo apt-get install -y build-essential cmake ninja-build pkg-config git wget \
  curl ca-certificates perl python3 python3-yaml python3-numpy \
  python3-matplotlib iproute2 iputils-ping util-linux procps

# From the repository root:
sudo install -d -o "$USER" -g "$(id -gn)" /opt/pqbench
scripts/build_toolchain.sh
scripts/build_bench.sh
scripts/build_toolchain.sh --check
scripts/build_bench.sh --check
./pqbench validate --smoke

# Discover algorithms/groups, then run the full matrix.
# On bare metal/VM, --mode formal produces formal data; use --mode validation
# for a dry run first.
./pqbench discover
./pqbench run --mode validation
./pqbench run --mode formal
```

What `./pqbench run` does (see [`README.md`](../README.md) and
[`METHODOLOGY.md`](METHODOLOGY.md)): environment classification → discovery
(and smoke checks) → KEM primitive benchmarks (one process per algorithm,
timing + memory probe + optional perf) → TLS 1.3 handshake benchmarks for both
RTT scenarios (baseline first) → TLS heap probes and long-run RSS runs →
summary/report/figures → run manifest. Raw samples and logs are retained so
`./pqbench analyze --run-dir results/<run-id>` can recompute everything.

The full matrix is not instant: all 44 KEMs (three operations each, warmup +
adaptive sampling, memory probe per algorithm), ~90 TLS groups × two scenarios
plus heap probes and long-run RSS traces. Expect minutes, not seconds, and
allow the run to finish without other load on the machine. For a quick check
use `./pqbench run --mode validation --skip-memory --skip-long-run` or a
focused subset (`--groups`, `--algorithms`, `--scenarios`).

For the delivered WSL2 validation run, see [`RESULTS.md`](RESULTS.md).

---

## 7. Multiple profiles

A *profile* pins a complete toolchain (versions, commits, source URLs, build
options, install paths) and must be built, validated and baselined
independently.

- `config/toolchains.yaml` defines profiles. The only pinned, verified profile
  in this repository is `oqs-3.2.0-alpha2__oqsprov-0.4.0`
  (`default_profile`). An `example-second-profile` template is present but
  disabled/unbuilt.
- To add a profile:
  1. Copy the template in `config/toolchains.yaml`, give it a new name and
     its own `toolchain_prefix` (for example
     `/opt/pqbench/oqs-3.2.0__oqsprov-0.5.0`).
  2. Pin real versions, commit IDs, archive URLs and SHA-256 checksums.
  3. Build it independently:
     `scripts/build_toolchain.sh --profile <name> --prefix <its-prefix>`.
     (Non-default profiles are parsed from `config/toolchains.yaml`, so
     `python3` + PyYAML are required.)
  4. Build the harnesses for it with the matching
     `PQ_BENCH_TOOLCHAIN_PREFIX=<its-prefix> scripts/build_bench.sh`.
  5. Register/validate it: `./pqbench profiles`, `./pqbench validate --profile
     <name> ...`, then run a new baseline in the same profile and scenario.
- Runs use `--profile <name>` (or the configured default). Each run records
  its profile and toolchain in `metadata.json`; run ids append a short profile
  tag for non-default profiles. Results directories are independent per
  profile and data class.
- **Never mix absolute timings across profiles or data classes.** Slowdown
  ratios are computed only within the same run/profile/scenario against the
  baseline measured in that run. Each profile has its own X25519 baseline.
- No silent upgrades: do not edit pins in place to "make it build". If a
  pinned combination fails, report it.

Environment overrides (`PQ_BENCH_TOOLCHAIN_PREFIX`, `PQ_BENCH_OPENSSL_PREFIX`,
`PQ_BENCH_LIBOQS_PREFIX`, `PQ_BENCH_OQS_PROVIDER_PREFIX`,
`PQ_BENCH_BUILD_DIR`) are intended for non-default install locations and for
testing; use `--profile` for real multi-profile work so metadata/tooling
records it correctly.

---

## 8. WSL2 setup (development-validation only)

WSL2 is a virtualized Linux environment and is always classified
`wsl2` → `data_class: "development-validation"`, `formal_data: false`.
`--mode formal` refuses to run there (exit 3). This is the environment in
which the delivered validation run and the toolchain build were performed.

Quick setup on Windows 11 (see [`WINDOWS_DEV.md`](WINDOWS_DEV.md) for details
and the PowerShell wrappers):

```powershell
wsl --install -d Ubuntu-24.04
# then, inside Ubuntu 24.04:
sudo apt-get update
sudo apt-get install -y build-essential cmake ninja-build pkg-config git wget \
  curl ca-certificates perl python3 python3-yaml python3-numpy \
  python3-matplotlib iproute2 iputils-ping util-linux procps jq time
cd /mnt/d/path/to/pq-kem-tls-bench
scripts/build_toolchain.sh
scripts/build_bench.sh
scripts/build_toolchain.sh --check
scripts/build_bench.sh --check
./pqbench validate --smoke
./pqbench run --mode validation
```

WSL2 specifics:

- **CPU affinity**: the default config pins client/server to CPUs 2 and 6
  (`tls.cpu_affinity`). Whether these exist and are separate physical cores
  depends on your WSL2 vCPU count/SMT topology. The orchestrator validates
  them, records sibling lists, and falls back to unpinned execution with a
  warning if they are unavailable (unless `--strict-affinity`).
- **`rtt_50ms` netem**: works as root in WSL2 (verified: isolated netns
  `pqb-srv`/`pqb-cli` + veth, 25 ms one-way delay each side, ping ≈ 50–55 ms).
  Run the benchmark as root (`sudo -E ./pqbench run ...`) or with
  `CAP_NET_ADMIN` to enable it; otherwise the scenario is recorded as
  `skipped` with the permission reason, or the run exits 6 if the scenario is
  required.
- **perf**: unavailable in WSL2 (the `perf` wrapper cannot find matching
  kernel tools and there is no PMU event source). The run records
  `perf.available: false` with a reason; KEM cycles/instructions are not
  produced and no counts are invented.
- **Scripts on `/mnt/d`**: if `./pqbench` or `*.sh` are not executable on a
  DrvFs mount, invoke them via the interpreter (`bash scripts/...`,
  `python3 pqbench` / `PYTHONPATH=python python3 -m pqbench`).
- Windows-native execution is not supported: the CLI refuses benchmark
  commands on Windows with exit code 3 and WSL2/Docker instructions.

Windows PowerShell wrappers (never run benchmarks natively on Windows):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\bootstrap_wsl.ps1 -Validate -Smoke
powershell -ExecutionPolicy Bypass -File .\scripts\windows\run_wsl.ps1 -Mode validation
```

See [`WINDOWS_DEV.md`](WINDOWS_DEV.md) for parameters, execution-policy notes
and the Docker alternative.

---

## 9. Docker

`docker/Dockerfile` builds an Ubuntu 24.04 image containing the pinned
toolchain, harnesses, Python dependencies and a non-root `pqbench` user. See
[`docker/README.md`](../docker/README.md) for full build/run instructions and
caveats.

```bash
docker build -f docker/Dockerfile -t pqbench:dev .
docker run --rm pqbench:dev validate --smoke
mkdir -p results
docker run --rm -v "$PWD/results:/opt/pqbench-repo/results" pqbench:dev run --mode validation
```

**Status: not executed in the delivery environment** (Docker was absent).
Container runs are always `container` → development-validation; `--mode formal`
is refused. `rtt_50ms` needs `--cap-add NET_ADMIN`; `perf` is unavailable and
degrades gracefully. The Dockerfile runs the same pinned build scripts that
were validated natively in WSL2, and runs `build_toolchain.sh --check` /
`build_bench.sh --check` at image build time so a broken image fails the
build.

---

## 10. Offline and network notes

- **Network needed:** Ubuntu `apt` packages, the three pinned source tarballs
  (unless cached or already extracted), and obtaining the repository itself.
- **Build-time downloads:** tarballs are fetched with `curl` (or `wget`) into
  `$HOME/pqbench/downloads` (or `--downloads-dir`) and verified against the
  pinned SHA-256 before use. The filenames are
  `openssl-3.2.0-alpha2.tar.gz`, `liboqs-0.7.2.tar.gz`,
  `oqs-provider-0.4.0.tar.gz`.
- **Offline rebuild:** if the sources/tarballs are already present, run with
  `--no-download` (and optionally `--src-dir`/`--downloads-dir`). If the source
  directory is missing, the script verifies the pinned SHA-256 of the local
  archive before extraction. Missing and corrupt archives fail offline.
  An existing git checkout must already contain the pinned commit locally.
  `--reset-sources` can select it without fetching.
- **Air-gapped hosts:** copy the repository plus the three source trees or
  tarballs (and, if needed, pre-installed apt packages) to the target host,
  point `--src-dir`/`--downloads-dir` at them and use `--no-download`. A
  SHA-256 mismatch or wrong git commit is a hard failure.
- **Docker offline:** the supplied Dockerfile expects network access during
  `docker build` (apt + tarballs). For air-gapped image builds, mirror the apt
  repository or pre-seed the context/sources and adapt the Dockerfile; this
  path has not been exercised (`docker/README.md`).
- **Runtime:** benchmark execution uses no external network. TLS binds to
  loopback `127.0.0.1` or the private `10.200.0.0/24` benchmark netns only.
  The process guard refuses non-loopback/non-isolated bind addresses.

---

## 11. Verification checklist

After building, the following should all succeed (the first block is the real
`--check` output captured from the validated WSL2 installation, saved as
[`results/m1-toolchain/build_toolchain_check_actual.txt`](../results/m1-toolchain/build_toolchain_check_actual.txt)):

```text
$ bash scripts/build_toolchain.sh --check
Verifying pinned toolchain (check-only, no build)
  profile: oqs-3.2.0-alpha2__oqsprov-0.4.0
  openssl: /opt/pqbench/openssl-3.2.0-alpha2 (3.2.0-alpha2)
  liboqs:  /opt/pqbench/liboqs-0.7.2 (0.7.2)
  provider:/opt/pqbench/oqs-provider-0.4.0 (0.4.0)
  tls smoke: x25519, kyber768, hqc128, p384_kyber768
[ OK ] OpenSSL 3.2.0-alpha2: OpenSSL 3.2.0-alpha2 28 Sep 2023 (Library: OpenSSL 3.2.0-alpha2 28 Sep 2023) (/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl)
[ OK ] liboqs 0.7.2: /opt/pqbench/liboqs-0.7.2/lib/liboqs.so (pinned libcrypto resolved)
[ OK ] liboqs KEM inventory: 44 KEMs (10 Classic-McEliece)
[ OK ] oqsprovider 0.4.0 loaded (build info: OQS Provider v.0.4.0 based on liboqs v.0.7.2, active)
[ OK ] provider EVP KEMs: 91 (default provider entries: 4)
[ OK ] provider TLS-GROUP capability: 90 groups (pure=34, ECP hybrid=34, ECX hybrid=22)
[ OK ] TLS 1.3 smoke: group=x25519 shared=x25519 protocol=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 (client_rc=0 server_rc=0)
[ OK ] TLS 1.3 smoke: group=kyber768 shared=kyber768 protocol=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 (client_rc=0 server_rc=0)
[ OK ] TLS 1.3 smoke: group=hqc128 shared=hqc128 protocol=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 (client_rc=0 server_rc=0)
[ OK ] TLS 1.3 smoke: group=p384_kyber768 shared=p384_kyber768 protocol=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 (client_rc=0 server_rc=0)
[ OK ] toolchain verification passed
```

(The smoke command uses `openssl s_client`/`s_server`, which negotiates
`TLS_AES_256_GCM_SHA384`; the benchmark harnesses themselves are fixed to
`TLS_AES_128_GCM_SHA256` — see [`METHODOLOGY.md`](METHODOLOGY.md).)

Then:

- `bash scripts/build_bench.sh --check` → verifies `build/bench/bin/kem_bench`,
  `tls_bench`, `libmemcount.so`, RPATH and linked libraries.
- `./pqbench validate --smoke` → environment class, toolchain, provider,
  binaries, cert generation, inventory, environment classification and quick
  handshakes; prints the data-class warning.
- `scripts/run_tests.sh -v` (or `PYTHONPATH=python python3 -m unittest
  discover -s tests -v`, from the repository root) → the test suite (KEM
  consistency, TLS invariants, statistics/slowdown formulas, environment guard,
  graceful-degradation cases, generic-harness constraints). Tests skip cleanly
  with reasons when optional capabilities (root netem, toolchain) are absent;
  `tests/README.md` documents modules, skip policy and coverage gaps.
- `python3 scripts/verify_run.py results/<run-id>` → independent acceptance
  check of a completed run directory (also recomputes medians/slowdowns from
  raw JSONL).
- `ldd build/bench/bin/tls_bench` → pinned OpenSSL/liboqs, never system
  `libssl.so.3`.

---

## 12. Troubleshooting

### 12.1 `version 'OPENSSL_3.2.0' not found` / wrong OpenSSL loaded / provider fails to load

**Cause:** the loader resolved the system `libssl.so.3` / `libcrypto.so.3`
(same SONAME, no `OPENSSL_3.2.0`) instead of the pinned OpenSSL in `lib64/`.

**Check:**

```bash
ldd build/bench/bin/tls_bench | grep -E 'ssl|crypto|oqs'
readelf -d build/bench/bin/tls_bench | grep -E 'RPATH|RUNPATH'
```

**Fix:** export
`LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib`
(before any `openssl`, `tls_bench`, `pqbench` invocation). Do not install
`libssl-dev`. Rebuild harnesses with `scripts/build_bench.sh` if RPATH is
missing/points at `lib/`. If `scripts/build_toolchain.sh --check` passes but a
harness fails, the harness build used different roots: rebuild with the same
prefix (`PQ_BENCH_TOOLCHAIN_PREFIX` or `--toolchain-prefix`).

### 12.2 Provider not found / `oqsprovider` fails to load

**Cause:** `OPENSSL_MODULES`/`--provider-path` wrong, or provider file missing,
or pinned libraries not visible to the provider (`liboqs.so.7` not found).

**Check:**

```bash
ls -l /opt/pqbench/oqs-provider-0.4.0/lib/oqsprovider.so \
      /opt/pqbench/openssl-3.2.0-alpha2/lib64/ossl-modules/oqsprovider.so
export LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib
export OPENSSL_MODULES=/opt/pqbench/oqs-provider-0.4.0/lib
/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl list -providers \
  -provider default -provider oqsprovider
ldd /opt/pqbench/oqs-provider-0.4.0/lib/oqsprovider.so | grep -E 'oqs|crypto'
```

**Fix:** set both env vars as above (or pass `--provider-path
/opt/pqbench/oqs-provider-0.4.0/lib` to `tls_bench`); rebuild the provider with
`scripts/build_toolchain.sh --force --skip-openssl --skip-liboqs` if the
module is missing/wrong. Remember to load the `default` provider **and**
`oqsprovider`; oqs-provider alone lacks classical primitives.

### 12.3 liboqs build fails with `-Werror=enum-int-mismatch` (GCC ≥ 13)

**Cause:** liboqs 0.7.2 compiles with `-Werror`, and GCC 13's new
`-Wenum-int-mismatch` fires in FrodoKEM. **Fix:** use
`scripts/build_toolchain.sh`, which adds a `-Wno-enum-int-mismatch` compiler
launcher for GCC ≥ 13 (no source patch). If building manually, add
`-DCMAKE_C_FLAGS=-Wno-enum-int-mismatch` (older GCC) or use GCC 12; do not edit
liboqs sources.

### 12.4 OpenSSL install/configure issues

- Libraries land in **`lib64/`**, not `lib/` — see §5.1.
- `OPENSSLDIR` missing errors: the script runs `make install_ssldirs`; make
  sure you build via the script or run both install targets.
- `perl: command not found` → install `perl`.
- `no-docs no-tests` keep the build short; the upstream test suite is not
  built, so `openssl test` is not available.
- OpenSSL 3.2.0-alpha2 is a **pre-release**: expect alpha API quirks (for
  example no `openssl list -tls-groups`; `SSL_get0_group_name` is available;
  group setters are ctrl macros). Use the pinned build; do not substitute a
  released/other OpenSSL version.

### 12.5 `--check` failure for inventory counts or TLS smoke

`build_toolchain.sh --check` expects exactly 44 liboqs KEMs, 91 provider EVP
KEMs and 90 TLS groups for this profile, and runs four TLS 1.3 smoke
handshakes (`x25519`, `kyber768`, `hqc128`, `p384_kyber768`). A mismatch means
the installed toolchain is not the pinned one (wrong prefix, stale install,
partially built provider). Re-run
`scripts/build_toolchain.sh --force --clean` (or
`--skip-openssl --skip-liboqs` if only the provider is suspect) and inspect
`/opt/pqbench/logs/`. Do not "fix" the expectation counts.

### 12.6 `perf` unavailable

On WSL2 the `perf` wrapper cannot find matching kernel tools and there is no
PMU event source; in containers PMU access is normally unavailable. This is
expected: `metadata.json` records `perf.available: false` with a reason,
`logs/perf_probe.log` holds the probe output, and the run continues without
cycles/instructions. KEM timing, memory and TLS metrics are unaffected. On
bare-metal/VM hosts install `linux-tools-generic` (matching the running
kernel) to enable optional perf collection; `perf` is never required and never
fails a benchmark.

### 12.7 `rtt_50ms` skipped / permission denied / exit 6

The 50 ms scenario creates network namespaces (`pqb-srv`, `pqb-cli`), a veth
pair and `tc netem` qdiscs: it needs root or `CAP_NET_ADMIN`. Without it the
scenario is recorded `status: "skipped"` with a reason in metadata/report; if
the scenario is required (`--require-rtt` or `required: true` in
`config/bench.yaml`, or you explicitly selected it) the run exits **6**.
Never fake RTT: the actual RTT is measured with ping in the client netns and
recorded. To enable it, run with `sudo -E ./pqbench ...` (preserve the
environment) or grant `CAP_NET_ADMIN`. Setup refuses to replace an existing namespace or
veth. Check `scripts/netem_env.sh status` and the setup/teardown logs. If an
interrupted run left its namespaces behind, confirm they are idle and owned
by that run before using `scripts/netem_env.sh teardown` with its original
names. An unavailable measurement (including a failed or unparseable ping
on loopback) follows the skipped/exit-6 path for the affected scenario.

### 12.8 CPU affinity warnings

The config pins client/server to CPUs 2 and 6. On a machine with fewer CPUs
(or inside a container cpuset, or WSL2 with fewer vCPUs), those CPUs may be
offline/not allowed or may be SMT siblings. The orchestrator records actual
affinity from the process JSON, records sibling lists, warns, and runs
unpinned; `--strict-affinity` turns that into an error. Use `--cpuset-cpus`
for Docker or adjust `tls.cpu_affinity` in `config/bench.yaml` for your host.
Do not report pinned numbers if the actual affinity was not pinned — the
metadata records what happened.

### 12.9 Toolchain build failures

- **Prefix not writable:** `cannot create toolchain prefix /opt/pqbench` or
  `not writable by ...` → create `/opt/pqbench` owned by your user, use
  `--prefix`, or run `sudo -E` (keeping `HOME`/env so caches are found).
- **Download / SHA-256 mismatch:** corrupted or partial cached tarball →
  delete the file under `$HOME/pqbench/downloads/` and re-run (the script
  retries and verifies SHA-256); check proxy/TLS settings, `curl`/`wget`
  availability, and that you are using the pinned URLs in
  `config/toolchains.yaml`.
- **Existing source tree at a different commit:** the script stops
  intentionally. Use `--reset-sources` to check out the pinned commit
  (discards local changes there), or point `--src-dir` elsewhere.
- **Stale/partial install:** `--clean` removes selected prefixes and build
  dirs and rebuilds; `--force` rebuilds even if verification passed.
- **GCC/CMake too old:** use Ubuntu 24.04 toolchain (GCC 13, CMake ≥ 3.16);
  liboqs/provider need CMake ≥ 3.16/3.20-ish and a C11 compiler.
- **Out of memory during parallel build:** retry with `--jobs 2` or `--jobs 4`.
- Logs: `/opt/pqbench/logs/openssl-build.log`, `liboqs-build.log`,
  `oqs-provider-build.log` (plus `--log-dir` override).

### 12.10 Harness build failures

- `OpenSSL not found` / `liboqs not found`: the toolchain is not installed at
  the expected prefix. Build it first or pass `PQ_BENCH_TOOLCHAIN_PREFIX` /
  `OPENSSL_ROOT_DIR` / `LIBOQS_ROOT` / `--toolchain-prefix`.
- Empty `src/kem_bench` or `src/tls_bench`: CMake skips missing targets; use
  `--allow-missing` for a partial tree, or ensure the C sources are present.
- Stale CMake cache after moving the toolchain: `scripts/build_bench.sh
  --clean`.
- `build_bench.sh --check` complaints about RPATH: rebuild with `--clean`
  after confirming the pinned prefixes.
- `libmemcount.so` not built: `src/memcount/` must contain the hook; the
  harness resolves it via `LD_PRELOAD` at runtime.

### 12.11 Python / CLI issues

- `ModuleNotFoundError: No module named 'yaml'` (or `numpy`, `matplotlib`):
  install `python3-yaml python3-numpy python3-matplotlib` via apt (or use a
  venv). matplotlib is optional for the pipeline core but required for
  figures; the report notes when figures are skipped.
- `ModuleNotFoundError: No module named 'pqbench'`: run via `./pqbench` from
  the repository root, or set `PYTHONPATH=python` with `python3 -m pqbench`.
- `pip install` refused (`externally-managed-environment`): Ubuntu 24.04 PEP
  668; use apt packages or a virtualenv.
- `results/<run-id> already exists and is not empty`: choose a new
  `--output-dir` or pass `--force` (clears known run artifacts).
- `pqbench: command not found`: use `./pqbench` (repo root), not bare
  `pqbench`; or add the repo root to `PATH`.
- Permission errors writing `config/algorithms.yaml`, `docs/ALGORITHMS.md`,
  `build/certs`, or `results/`: fix repository ownership (see Docker and WSL2
  notes).

### 12.12 Data-class / formal-mode refusals

- `--mode formal` exits **3** on WSL2/containers/Windows. That is by design:
  only Linux x86_64 bare metal or a standalone Linux VM is formal-eligible.
  `--allow-dev-environment` downgrades to development-validation with a loud
  warning; it never turns WSL2/Docker data into formal data. Use `--mode
  validation` for WSL2/Docker runs.
- Windows-native benchmark commands exit **3** with WSL2/Docker instructions.
- If `--mode auto` produces `development-validation` on a machine you believe
  is bare metal, inspect `metadata.json` `environment.class`/`evidence`
  (container markers, hypervisor, WSL indicators). Virtualization indicators
  are recorded, not guessed.

---

## 13. Known build/runtime limitations

- **Pre-release toolchain:** OpenSSL 3.2.0-alpha2, oqs-provider 0.4.0 and
  liboqs 0.7.2 are for benchmarking research only; not production-ready and
  not a basis for security claims.
- **Kyber round-3, not ML-KEM:** do not cite these results as FIPS-203 ML-KEM
  measurements.
- **CPU-tuned binaries:** liboqs is built with `OQS_OPT_TARGET=auto`
  (`-march=native`); moving the build directory to a different CPU model is
  not supported. Rebuild on the target host (formal runs should build on the
  measurement host).
- **WSL2/Docker validation:** all measurements from those environments are
  development-validation; virtualization, vCPU scheduling and container
  overhead make them unsuitable for formal claims.
- **No liboqs/provider source patches:** the only compatibility measure is the
  GCC 13 compiler flag launcher; `patches/` is intentionally empty.
- **Dockerfile unverified** in this delivery (Docker absent). The build
  scripts it invokes were validated natively in WSL2.
- **No formal bare-metal/VM run** was performed; the reproducible pipeline is
  supplied so it can be collected on eligible hardware.
- **Not every build-script path was exercised in M1:** `--clean`/`--force`
  end-to-end on `/opt/pqbench`, the `--no-download` offline path,
  `--reset-sources`, and a successful non-default profile build are implemented
  and documented but not separately evidenced (only their error/usage paths
  were tested). `build_bench.sh --clean` and `--toolchain-prefix` were likewise
  not separately exercised. Treat those options as supplied/unverified until
  used once.
- **P-256 naming:** the configured baseline is `P-256`; OpenSSL reports the
  negotiated curve as `secp256r1`. Discovery/orchestration map the alias;
  reports may show either form.
- **`perf` availability is environment-dependent** and never blocks a run.
- **`rtt_50ms` requires network-namespace privileges**; it degrades to
  `skipped`/exit 6 rather than fabricating a delay.
- For metric-level limitations (single connection, no packet capture, heap
  hook scope, etc.) see [`METHODOLOGY.md`](METHODOLOGY.md) §11.
