# M1 Build Report - Pinned Toolchain and Provider/TLS Validation

**Status: PASS** (M1 stop conditions not triggered)
**Profile:** `oqs-3.2.0-alpha2__oqsprov-0.4.0`
**Toolchain:** OpenSSL `3.2.0-alpha2` + liboqs `0.7.2` + oqs-provider `0.4.0`
**Environment:** WSL2 Ubuntu 24.04.4 (development-validation only), 2026-12-15
**Owner:** toolchain (task-1)
**Artifacts:** [`VERSIONS.lock`](../VERSIONS.lock), [`scripts/build_toolchain.sh`](../scripts/build_toolchain.sh),
[`scripts/build_bench.sh`](../scripts/build_bench.sh), raw evidence in
[`results/m1-toolchain/`](../results/m1-toolchain/).

This report records the actual build and validation results for the pinned
toolchain. Every claim below is backed by a raw log or probe output under
`results/m1-toolchain/` or the persistent logs cited in section 10. No version
was upgraded, downgraded or substituted, and no component source was patched
(`patches/` is empty).

---

## 1. Executive summary

| Item | Result |
|---|---|
| OpenSSL 3.2.0-alpha2 installed at `/opt/pqbench/openssl-3.2.0-alpha2` | PASS |
| liboqs 0.7.2 shared library installed at `/opt/pqbench/liboqs-0.7.2` | PASS |
| oqs-provider 0.4.0 built against the exact installs and loaded | PASS |
| Provider load (`openssl list -providers -verbose`) | active, version `0.4.0`, build info `OQS Provider v.0.4.0 based on liboqs v.0.7.2` |
| liboqs enabled KEMs | 44 (including 10 Classic-McEliece) |
| Provider EVP KEM list | 95 entries = 4 default-provider + 91 oqsprovider (34 pure + 57 hybrid-prefixed) |
| Provider TLS-GROUP capability | **90 groups** = 34 pure + 56 hybrid (34 ECP-hybrid + 22 ECX-hybrid) |
| Baseline TLS groups | `x25519` (primary) and `P-256` from the default provider |
| Required TLS 1.3 handshakes (x25519, Kyber768, HQC-128, BIKE-L1, hybrids) | PASS |
| All 90 provider groups via real TLS 1.3 handshake | **90 PASS / 0 FAIL** |
| Classic McEliece | 10 KEMs in liboqs; **not** exposed by oqs-provider 0.4.0 as KEM or TLS group (KEM-only) |
| Harness build (`build/bench/bin/{kem_bench,tls_bench,libmemcount.so}`) | PASS, pinned RPATH, no system OpenSSL |
| Reproducible scripted rebuild from pinned tarballs into a separate prefix | PASS (`--check` exit 0, 90 group rows identical) |
| M1 stop conditions | None triggered |

---

## 2. Environment facts

Raw capture: [`results/m1-toolchain/environment.txt`](../results/m1-toolchain/environment.txt).

| Fact | Value |
|---|---|
| OS | Ubuntu 24.04.4 LTS (Noble Numbat) |
| Kernel | `6.18.33.2-microsoft-standard-WSL2` (x86_64) |
| Environment class | WSL2 -> `development-validation`; **not** formal-eligible |
| CPU | 13th Gen Intel(R) Core(TM) i7-13650HX, 10 cores / 20 threads |
| ISA flags | `sse4_1 sse4_2 avx avx2 avx_vnni fma f16c aes pclmulqdq sha_ni vaes vpclmulqdq gfni bmi1 bmi2 adx movbe popcnt rdseed rdrand` |
| Memory | 11 GiB |
| Compiler | `gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` |
| CMake / Ninja | 3.28.3 / 1.11.1 |
| Perl / Python | 5.38.2 / 3.12.3 (PyYAML 6.0.1, numpy 1.26.4, matplotlib 3.6.3, installed via apt) |
| perf | **unavailable**: `/usr/bin/perf` is from `linux-tools-6.8.0-155`, kernel is `6.18.33.2-microsoft`; not faked |
| libssl-dev | deliberately not installed; only the pinned OpenSSL is linked |

Key packages installed for the build (apt): `build-essential`, `cmake`, `ninja-build`,
`pkg-config`, `git`, `wget`, `curl`, `ca-certificates`, `perl`, `python3`,
`python3-yaml`, `python3-numpy`, `python3-matplotlib`, `iproute2`, `iputils-ping`,
`util-linux`, `procps`.

---

## 3. Pinned sources, commits and checksums

All three source trees were verified at the pinned tag/commit
(`git rev-parse HEAD`, `git describe --tags --always`), with clean `git status`,
and all three release tarballs in the download cache were verified with
`sha256sum`. Raw data: [`build_options.txt`](../results/m1-toolchain/build_options.txt).

| Component | Version / tag | Commit | Tarball SHA-256 (verified) |
|---|---|---|---|
| OpenSSL | `3.2.0-alpha2` / `openssl-3.2.0-alpha2` | `1e6b4baf546f46211e4f5c389c961d9878bbd198` | `acc5b9bf577a989543301a584df9d1c235004157bc90b5e69b4d74b4dbee0411` |
| liboqs | `0.7.2` / `0.7.2` | `ea44f391fd8f43dad6d42026e5c631f82e561a5a` | `8432209a3dc7d96af03460fc161676c89e14fca5aaa588a272eb43992b53de76` |
| oqs-provider | `0.4.0` / `0.4.0` | `3f3d8a8cf331c73a26fe93a598273997cb54eb4f` | `ffe0510fd5b41395cbaa80765b6fb06fb87e11fa7339cd65543c39b96292e883` |

Source URLs:

- OpenSSL: <https://github.com/openssl/openssl.git>, archive
  `https://github.com/openssl/openssl/archive/refs/tags/openssl-3.2.0-alpha2.tar.gz`
- liboqs: <https://github.com/open-quantum-safe/liboqs.git>, archive
  `https://github.com/open-quantum-safe/liboqs/archive/refs/tags/0.7.2.tar.gz`
- oqs-provider: <https://github.com/open-quantum-safe/oqs-provider.git>, archive
  `https://github.com/open-quantum-safe/oqs-provider/archive/refs/tags/0.4.0.tar.gz`

These pins are identical in `config/toolchains.yaml`, `scripts/build_toolchain.sh`
and `VERSIONS.lock`; a consistency check was run against all three.

---

## 4. Build results

### 4.1 OpenSSL 3.2.0-alpha2

- Installed at `/opt/pqbench/openssl-3.2.0-alpha2`; shared libraries are in
  `lib64/` (`libcrypto.so.3`, `libssl.so.3`), modules in `lib64/ossl-modules/`,
  headers in `include/`.
- The installed build was configured with:
  `linux-x86_64 --prefix=/opt/pqbench/openssl-3.2.0-alpha2 --openssldir=.../ssl shared no-docs no-tests -Wl,-rpath,/opt/pqbench/openssl-3.2.0-alpha2/lib`
  (recovered from `configdata.pm`). Because the libraries live in `lib64/`, that
  RUNPATH is ineffective; **every process must set**
  `LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:...`. Without it the
  app picks the system `libssl.so.3` (same SONAME) and fails with a missing
  `OPENSSL_3.2.0` symbol.
- `make install_ssldirs` was run additionally because `OPENSSLDIR` (`/ssl`) was
  missing after `install_sw`; `openssl.cnf` is now installed. `scripts/build_toolchain.sh`
  runs `make install_sw install_ssldirs` and configures `-Wl,-rpath,.../lib64`
  for clean rebuilds.
- `openssl version -a` (see [`openssl_version_a.txt`](../results/m1-toolchain/openssl_version_a.txt)):

```
OpenSSL 3.2.0-alpha2 28 Sep 2023 (Library: OpenSSL 3.2.0-alpha2 28 Sep 2023)
built on: Tue Dec 15 12:39:45 2026 UTC
platform: linux-x86_64
options:  bn(64,64)
compiler: gcc -fPIC -pthread -m64 -Wa,--noexecstack -Wall -O3 -DOPENSSL_USE_NODELETE -DL_ENDIAN -DOPENSSL_PIC -DOPENSSL_BUILDING_OPENSSL -DNDEBUG
OPENSSLDIR: "/opt/pqbench/openssl-3.2.0-alpha2/ssl"
ENGINESDIR: "/opt/pqbench/openssl-3.2.0-alpha2/lib64/engines-3"
MODULESDIR: "/opt/pqbench/openssl-3.2.0-alpha2/lib64/ossl-modules"
```

### 4.2 liboqs 0.7.2

- Installed at `/opt/pqbench/liboqs-0.7.2` (`lib/liboqs.so` -> `liboqs.so.0.7.2`,
  SONAME `liboqs.so.2`; CMake package in `lib/cmake/liboqs`; headers in `include/oqs`).
- Build options: Release, Ninja, `BUILD_SHARED_LIBS=ON`, `OQS_BUILD_ONLY_LIB=ON`,
  `OQS_DIST_BUILD=OFF`, `OQS_USE_OPENSSL=ON`, `OQS_OPT_TARGET=auto`,
  `OPENSSL_ROOT_DIR=/opt/pqbench/openssl-3.2.0-alpha2`,
  `CMAKE_INSTALL_LIBDIR=lib`, `CMAKE_INSTALL_RPATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64`,
  `CMAKE_BUILD_WITH_INSTALL_RPATH=ON`.
- `OQS_OPT_TARGET=auto` compiles liboqs with **`-march=native`** (AVX2/AVX-VNNI
  paths for this CPU). The binary is tuned to this machine and must be rebuilt
  for a different CPU model; recording this is required for fair timing comparisons.
- **GCC 13 workaround (no source patch):** liboqs 0.7.2 builds with `-Werror`.
  GCC 13 added `-Wenum-int-mismatch`, which fires on FrodoKEM's `int`-returning
  wrappers (`crypto_kem_*`) vs the `OQS_STATUS` declarations in `oqs/kem_frodokem.h`
  (e.g. `frodo640shake.c` / `external/kem.c`). The build uses a compiler launcher
  `$BUILD_ROOT/gcc-compat-wrapper.sh`:
  ```sh
  exec "$@" -Wno-enum-int-mismatch
  ```
  passed as `CMAKE_C_COMPILER_LAUNCHER`, so the suppression is appended **after**
  `-Werror`; `-Werror` stays active for every other diagnostic. `patches/` is empty.
  First failing log preserved at `/opt/pqbench/logs/liboqs-build-attempt1-gcc13-werror.log`.
- `ldd`/`readelf` (evidence: `ldd_liboqs.txt`, `readelf_liboqs.txt`):
  `NEEDED libcrypto.so.3`, `RUNPATH /opt/pqbench/openssl-3.2.0-alpha2/lib64`;
  resolves to the pinned OpenSSL, never system libcrypto.

### 4.3 oqs-provider 0.4.0

- Built with CMake/Ninja, Release, against
  `OPENSSL_ROOT_DIR=/opt/pqbench/openssl-3.2.0-alpha2`, `liboqs_DIR=.../lib/cmake/liboqs`,
  `CMAKE_PREFIX_PATH=<openssl>;<liboqs>`, RUNPATH
  `/opt/pqbench/liboqs-0.7.2/lib:/opt/pqbench/openssl-3.2.0-alpha2/lib64`.
- oqs-provider 0.4.0 has **no upstream install target**; `oqsprov/oqsprovider.so`
  was copied to:
  - `/opt/pqbench/oqs-provider-0.4.0/lib/oqsprovider.so`
  - `/opt/pqbench/openssl-3.2.0-alpha2/lib64/ossl-modules/oqsprovider.so` (identical copy)
- An optional auto-load config is installed at
  `/opt/pqbench/oqs-provider-0.4.0/oqs.cnf` (enables `default` + `oqsprovider`).
- `readelf -d` shows `NEEDED liboqs.so.2`, `libcrypto.so.3`;
  `RUNPATH /opt/pqbench/liboqs-0.7.2/lib:/opt/pqbench/openssl-3.2.0-alpha2/lib64`.
  `ldd` resolves both to the pinned installs (`ldd_provider.txt`, `readelf_provider.txt`).
- The upstream bundled tests in `test/` (oqs_test_groups, oqs_test_endecode) need
  the OpenSSL test tree (`libtestutil.a`, test certs) which is not built for this
  pinned `no-tests` OpenSSL install; they are skipped via
  `-DOPENSSL_BLDTOP=/nonexistent-pqbench-openssl-test-tree`. Validation is done by
  the scripted probes/smoke tests documented below.

### 4.4 Build timings

| Phase | Observed |
|---|---|
| Original OpenSSL build (lead, in-source, `-j20`) | ~41 s |
| Scripted clean rebuild: OpenSSL configure + compile | Configure 20:49:53; all 2033 objects at 20:50:40 (43 s); link/install completed 21:06:39 after a host/VM scheduling pause |
| Scripted clean rebuild: liboqs configure + build + install | 21:10:04 -> 21:10:52 (~48 s) |
| Scripted clean rebuild: oqs-provider configure + build | 21:10:53 -> 21:10:57 (<10 s) |

Exact timestamps: [`toolchain_rebuild_verify.txt`](../results/m1-toolchain/toolchain_rebuild_verify.txt).

---

## 5. Provider load and module evidence

Command (also what run scripts should use):

```bash
export LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib
export OPENSSL_MODULES=/opt/pqbench/oqs-provider-0.4.0/lib
/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl list -providers -verbose \
  -provider default -provider oqsprovider
```

Actual output (`results/m1-toolchain/providers_verbose.txt`):

```
Providers:
  default
    name: OpenSSL Default Provider
    version: 3.2.0
    status: active
    build info: 3.2.0-alpha2
  oqsprovider
    name: OpenSSL OQS Provider
    version: 0.4.0
    status: active
    build info: OQS Provider v.0.4.0 based on liboqs v.0.7.2
```

Notes:

- `default` and `oqsprovider` must be loaded explicitly. The installed
  `openssl.cnf` does not auto-load `oqsprovider`; the optional
  `oqs-provider-0.4.0/oqs.cnf` can be used via `OPENSSL_CONF`.
- Both `/opt/pqbench/oqs-provider-0.4.0/lib` and
  `/opt/pqbench/openssl-3.2.0-alpha2/lib64/ossl-modules` contain a byte-identical
  `oqsprovider.so`; either can be used as `OPENSSL_MODULES`/provider path.
- oqs-provider 0.4.0 has no runtime version query function; the reported version
  and build info are the authoritative provider identity.

---

## 6. Algorithm and TLS group inventory

Raw data: [`kem_list.txt`](../results/m1-toolchain/kem_list.txt),
[`liboqs_kem_probe.txt`](../results/m1-toolchain/liboqs_kem_probe.txt),
[`tls_groups.tsv`](../results/m1-toolchain/tls_groups.tsv),
[`group_names_all.txt`](../results/m1-toolchain/group_names_all.txt).

### 6.1 liboqs 0.7.2 KEMs: 44

Runtime probe (`liboqs_probe.c`, output `liboqs_kem_probe.txt`) reports
`liboqs version: 0.7.2`, `TOTAL_KEMS=44 MCELIECE_KEMS=10`:

| Family | Count | Names |
|---|---:|---|
| BIKE | 2 | BIKE-L1, BIKE-L3 |
| Classic McEliece | 10 | Classic-McEliece-348864, -348864f, -460896, -460896f, -6688128, -6688128f, -6960119, -6960119f, -8192128, -8192128f |
| HQC | 3 | HQC-128, HQC-192, HQC-256 |
| Kyber (round 3) | 3 | Kyber512, Kyber768, Kyber1024 |
| Kyber-90s | 3 | Kyber512-90s, Kyber768-90s, Kyber1024-90s |
| NTRU | 6 | NTRU-HPS-2048-509/677, NTRU-HPS-4096-821/1229, NTRU-HRSS-701/1373 |
| NTRU Prime | 8 | ntrulpr653, ntrulpr761, ntrulpr857, ntrulpr1277, sntrup653, sntrup761, sntrup857, sntrup1277 |
| Saber | 3 | LightSaber-KEM, Saber-KEM, FireSaber-KEM |
| FrodoKEM | 6 | FrodoKEM-640-AES/SHAKE, -976-AES/SHAKE, -1344-AES/SHAKE |

Functional probe (not just enumeration):

```
FUNCTIONAL Classic-McEliece-348864: pk=261120 sk=6452 ct=128 ss=32 match=YES
FUNCTIONAL Kyber768: pk=1184 sk=2400 ct=1088 ss=32 match=YES
```

`kem_bench --list` (built harness) enumerates the same 44 liboqs KEMs, all
`enabled: true`; `kem_bench --version` reports `liboqs_version: 0.7.2`.

### 6.2 Provider EVP KEM list: 95 entries

`openssl list -kem-algorithms -provider default -provider oqsprovider` returns:

- 4 default-provider entries: RSA, EC, X25519, X448
- **91 oqsprovider entries** = 34 pure + 57 hybrid-prefixed
  (`p256_*`, `p384_*`, `p521_*`, `x25519_*`, `x448_*`)

Full list: [`kem_list.txt`](../results/m1-toolchain/kem_list.txt) and
[`provider_kem_names.txt`](../results/m1-toolchain/provider_kem_names.txt).

**Quirk:** the 57th hybrid EVP KEM is **`x448_bikel3`**; it is registered as an
EVP KEM but is **not** advertised as a TLS group. All other 90 KEM names match
the 90 TLS groups exactly. `tls_bench --list-groups` therefore reports
`oqsprovider_groups: 90`, not 91.

### 6.3 Provider TLS-GROUP capability: 90 groups

Enumeration method: OpenSSL 3.2.0-alpha2 has no `openssl list -tls-groups`
option, so groups were read from the provider `"TLS-GROUP"` capability via
`OSSL_PROVIDER_get_capabilities()` (`caps_probe.c`; the same probe is embedded in
`scripts/build_toolchain.sh --check`). Raw rows with group IDs, security bits
and TLS min/max: [`tls_groups.tsv`](../results/m1-toolchain/tls_groups.tsv).

Counts: **90 = 34 pure + 56 hybrid = 34 pure + 34 ECP-hybrid + 22 ECX-hybrid**.
Baseline groups `x25519` and `P-256` come from the default provider and are not
part of the 90 (tls_bench adds them: `total: 92`).

Naming rule in oqs-provider 0.4.0:

- pure: `<name>` (e.g. `kyber768`, `hqc128`, `bikel1`)
- ECP hybrid: `p256_<name>` for 128-bit KEMs, `p384_<name>` for 192-bit, `p521_<name>` for 256-bit
- ECX hybrid: `x25519_<name>` for 128-bit KEMs, `x448_<name>` for 192-bit; **none** for 256-bit KEMs or `bikel3`
- group IDs are the oqs-provider draft assignments, e.g. `kyber768=0x023c`,
  `p384_kyber768=0x2f3c`, `x448_kyber768=0x2f90`, `hqc128=0x022c`,
  `bikel1=0x0238`, `x25519_kyber512=0x2f39`.

All 90 group names (34 pure + 34 ECP + 22 ECX; `-` = no such hybrid):

| # | KEM base / pure group | pure ID | ECP hybrid (p256/p384/p521) | ECX hybrid (x25519/x448) |
|---:|---|---|---|---|
| 1 | frodo640aes | 0x0200 | p256_frodo640aes | x25519_frodo640aes |
| 2 | frodo640shake | 0x0201 | p256_frodo640shake | x25519_frodo640shake |
| 3 | frodo976aes | 0x0202 | p384_frodo976aes | x448_frodo976aes |
| 4 | frodo976shake | 0x0203 | p384_frodo976shake | x448_frodo976shake |
| 5 | frodo1344aes | 0x0204 | p521_frodo1344aes | - |
| 6 | frodo1344shake | 0x0205 | p521_frodo1344shake | - |
| 7 | kyber512 | 0x023a | p256_kyber512 | x25519_kyber512 |
| 8 | kyber768 | 0x023c | p384_kyber768 | x448_kyber768 |
| 9 | kyber1024 | 0x023d | p521_kyber1024 | - |
| 10 | ntru_hps2048509 | 0x0214 | p256_ntru_hps2048509 | x25519_ntru_hps2048509 |
| 11 | ntru_hps2048677 | 0x0215 | p384_ntru_hps2048677 | x448_ntru_hps2048677 |
| 12 | ntru_hps4096821 | 0x0216 | p521_ntru_hps4096821 | - |
| 13 | ntru_hps40961229 | 0x0245 | p521_ntru_hps40961229 | - |
| 14 | ntru_hrss701 | 0x0217 | p384_ntru_hrss701 | x448_ntru_hrss701 |
| 15 | ntru_hrss1373 | 0x0246 | p521_ntru_hrss1373 | - |
| 16 | lightsaber | 0x0218 | p256_lightsaber | x25519_lightsaber |
| 17 | saber | 0x0219 | p384_saber | x448_saber |
| 18 | firesaber | 0x021a | p521_firesaber | - |
| 19 | bikel1 | 0x0238 | p256_bikel1 | x25519_bikel1 |
| 20 | bikel3 | 0x023b | p384_bikel3 | - |
| 21 | kyber90s512 | 0x023e | p256_kyber90s512 | x25519_kyber90s512 |
| 22 | kyber90s768 | 0x023f | p384_kyber90s768 | x448_kyber90s768 |
| 23 | kyber90s1024 | 0x0240 | p521_kyber90s1024 | - |
| 24 | hqc128 | 0x022c | p256_hqc128 | x25519_hqc128 |
| 25 | hqc192 | 0x022d | p384_hqc192 | x448_hqc192 |
| 26 | hqc256 | 0x022e | p521_hqc256 | - |
| 27 | ntrulpr653 | 0x022f | p256_ntrulpr653 | x25519_ntrulpr653 |
| 28 | ntrulpr761 | 0x0230 | p256_ntrulpr761 | x25519_ntrulpr761 |
| 29 | ntrulpr857 | 0x0231 | p384_ntrulpr857 | x448_ntrulpr857 |
| 30 | ntrulpr1277 | 0x0241 | p521_ntrulpr1277 | - |
| 31 | sntrup653 | 0x0232 | p256_sntrup653 | x25519_sntrup653 |
| 32 | sntrup761 | 0x0233 | p256_sntrup761 | x25519_sntrup761 |
| 33 | sntrup857 | 0x0234 | p384_sntrup857 | x448_sntrup857 |
| 34 | sntrup1277 | 0x0242 | p521_sntrup1277 | - |

Pure list (34): `frodo640aes frodo640shake frodo976aes frodo976shake frodo1344aes
frodo1344shake kyber512 kyber768 kyber1024 ntru_hps2048509 ntru_hps2048677
ntru_hps4096821 ntru_hps40961229 ntru_hrss701 ntru_hrss1373 lightsaber saber
firesaber bikel1 bikel3 kyber90s512 kyber90s768 kyber90s1024 hqc128 hqc192 hqc256
ntrulpr653 ntrulpr761 ntrulpr857 ntrulpr1277 sntrup653 sntrup761 sntrup857 sntrup1277`.

Hybrid sets: [`group_names_hybrid.txt`](../results/m1-toolchain/group_names_hybrid.txt)
(56 names; ECP and ECX subsets are the corresponding columns above).

### 6.4 Group naming quirks (important for discovery and CLI)

1. **Kyber768 hybrids are `p384_kyber768` and `x448_kyber768`, not
   `p256_kyber768` / `x25519_kyber768`.** Kyber768 claims 192-bit security
   (NIST L3), so oqs-provider pairs it with P-384/X448. `p256_kyber768` and
   `x25519_kyber768` are rejected by `SSL_set1_groups_list`:
   `SSL routines:gid_cb:passed invalid argument:ssl/t1_lib.c:1071:group 'p256_kyber768' cannot be set`
   (client_rc=1, server_rc=1; see `tls_smoke/quirk_*.cli`). 128-bit hybrids use
   `p256_*`/`x25519_*` (e.g. `p256_kyber512`, `x25519_kyber512`).
2. 256-bit KEMs have only `p521_<name>` hybrids (no ECX); `bikel3` has only
   `p384_bikel3` (no ECX).
3. `x448_bikel3` is an EVP KEM but not a TLS group (section 6.2).
4. `P-256` is the configured baseline group name; when negotiated, OpenSSL
   reports `Shared groups: secp256r1` (canonical curve name), while `x25519`
   reports `Shared groups: x25519`. Group-matching code should accept the
   configured alias `P-256` / `secp256r1`.
5. No `openssl list -tls-groups` exists in OpenSSL 3.2.0-alpha2; enumeration must
   use the provider capability (as `tls_bench --list-groups` and the check probe do).

---

## 7. TLS 1.3 handshake validation

Method: real TLS 1.3 handshakes with the pinned `openssl s_server` (`-tls1_3
-www`, RSA-2048 test cert generated with the pinned OpenSSL) and `s_client`
(`-tls1_3 -quiet`), both sides restricted to the same single group, with
`-provider default -provider oqsprovider`. The `s_server -www` response reports
`Protocol : TLSv1.3`, `Cipher : TLS_AES_256_GCM_SHA384`, `Shared groups: <g>`;
client/server exit codes and logs were captured. Serving side and client both
restricted to one group means a successful handshake can only have negotiated
that group.

### 7.1 Required representative handshakes

Summary: [`tls_smoke_required.tsv`](../results/m1-toolchain/tls_smoke_required.tsv);
server/client logs in [`tls_smoke/`](../results/m1-toolchain/tls_smoke/).

| Group | Kind | Protocol | Cipher | Shared groups | Result |
|---|---|---|---|---|---|
| x25519 | baseline | TLSv1.3 | TLS_AES_256_GCM_SHA384 | x25519 | PASS |
| P-256 | baseline | TLSv1.3 | TLS_AES_256_GCM_SHA384 | secp256r1 | PASS |
| kyber768 | pure PQ lattice | TLSv1.3 | TLS_AES_256_GCM_SHA384 | kyber768 | PASS |
| kyber512 | pure PQ lattice | TLSv1.3 | TLS_AES_256_GCM_SHA384 | kyber512 | PASS |
| hqc128 | pure PQ code-based | TLSv1.3 | TLS_AES_256_GCM_SHA384 | hqc128 | PASS |
| bikel1 | pure PQ code-based | TLSv1.3 | TLS_AES_256_GCM_SHA384 | bikel1 | PASS |
| p384_kyber768 | hybrid (actual Kyber768 hybrid) | TLSv1.3 | TLS_AES_256_GCM_SHA384 | p384_kyber768 | PASS |
| x448_kyber768 | hybrid (actual Kyber768 hybrid) | TLSv1.3 | TLS_AES_256_GCM_SHA384 | x448_kyber768 | PASS |
| p256_kyber512 | hybrid (L1 pair) | TLSv1.3 | TLS_AES_256_GCM_SHA384 | p256_kyber512 | PASS |
| x25519_kyber512 | hybrid (L1 pair) | TLSv1.3 | TLS_AES_256_GCM_SHA384 | x25519_kyber512 | PASS |

Note: the task's suggested names `p256_kyber768` and `x25519_kyber768` do not
exist in this provider; the actual Kyber768 hybrids above were validated
instead. The non-existent names were tested explicitly and rejected (section 6.4).

### 7.2 Full provider group smoke test

All 90 provider groups were tested with the same method: **90 PASS / 0 FAIL**,
all negotiating TLSv1.3 with `Shared groups: <requested group>` (cipher
`TLS_AES_256_GCM_SHA384`).
Per-group raw result rows: [`smoke_all.tsv`](../results/m1-toolchain/smoke_all.tsv).
Per-group server/client logs for the representative groups are kept under
`results/m1-toolchain/tls_smoke/`; the full 90-group scratch logs are not
committed to keep the evidence directory modest.

### 7.3 Negative checks

| Attempted group | Result |
|---|---|
| `p256_kyber768` | FAIL as expected: `group 'p256_kyber768' cannot be set` (client_rc=1, server_rc=1) |
| `x25519_kyber768` | FAIL as expected: `group 'x25519_kyber768' cannot be set` |
| `mceliece348864` | FAIL as expected: `group 'mceliece348864' cannot be set` |
| `openssl list -kem-algorithms \| grep -i mceliece` | empty |

Logs: `results/m1-toolchain/tls_smoke/quirk_*.cli`.

---

## 8. Classic McEliece: availability and TLS exposure

- **liboqs 0.7.2:** 10 Classic McEliece KEMs are enabled and functional
  (`Classic-McEliece-348864` probe: pk=261120, sk=6452, ct=128, ss=32,
  shared-secret match=YES; see section 6.1). Public-key sizes range from
  261120 bytes (348864) to 1357824 bytes (8192128), all far above the TLS
  KeyShare limit below.
- **oqs-provider 0.4.0:** Classic McEliece is **not exposed at all** — no EVP
  KEM entry and no TLS group. `openssl list -kem-algorithms | grep -i mceliece`
  is empty; `-groups mceliece348864` is rejected; the provider's generated
  tables (`oqsprov/oqsprov.c` KEM list and `oqsprov/oqsprov_groups.c`
  TLS-GROUP list) contain no `mceliece` entries.
- **Reason:** the oqs-provider 0.4.0 algorithm/TLS-group tables were generated
  from the OQS-OpenSSL configuration, which excludes Classic McEliece; and
  technically the smallest McEliece public key (261120 bytes) exceeds the TLS
  1.3 `KeyShareEntry.key_exchange` 16-bit length bound (65535 bytes), so it
  cannot be carried in a TLS 1.3 KeyShare. This matches the note in
  `config/algorithms.overrides.yaml`.
- **Consequence:** Classic McEliece is benchmarked through the liboqs KEM
  primitive harness (`kem_bench`) only, and recorded as
  `not_exposed_by_provider` / KEM-only; it is not a TLS group and must not be
  expected in `tls_bench --list-groups` or discovery group failures.

---

## 9. Harness build and verification

`scripts/build_bench.sh` configures the root `CMakeLists.txt` and builds the
three C artifacts into `build/bench/bin/`:

| Artifact | Size | RPATH (embedded) | Resolved pinned libraries (no `LD_LIBRARY_PATH`) |
|---|---:|---|---|
| `build/bench/bin/kem_bench` | 64920 | `/opt/pqbench/openssl-3.2.0-alpha2/lib64:.../lib:.../liboqs-0.7.2/lib:.../lib64` | `liboqs.so.2` -> `/opt/pqbench/liboqs-0.7.2/lib/liboqs.so.2`; `libcrypto.so.3` -> pinned |
| `build/bench/bin/tls_bench` | 103392 | same | `libssl.so.3` -> pinned; `libcrypto.so.3` -> pinned |
| `build/bench/bin/libmemcount.so` | 17472 | same | no OpenSSL/liboqs linkage (allocation hook only) |

`build/bench/build_config.txt` records: `build_type=Release`,
`c_compiler=/usr/bin/cc 13.3.0`, `openssl_version=3.2.0`,
`openssl_root=/opt/pqbench/openssl-3.2.0-alpha2`,
`liboqs_root=/opt/pqbench/liboqs-0.7.2`, `liboqs_library=/opt/pqbench/liboqs-0.7.2/lib/liboqs.so`,
the RPATH list, and `c_flags=-O2 -DNDEBUG`.

Observed harness checks (evidence: [`harness_build.txt`](../results/m1-toolchain/harness_build.txt)):

- `scripts/build_bench.sh --check` -> exit 0; `ldd` with `LD_LIBRARY_PATH`
  unset resolves every library to `/opt/pqbench/...`; **no system libssl/libcrypto**.
- `kem_bench --version` -> `kem_bench 1.0.0`, `schema_version: 1.0`,
  `liboqs_version: 0.7.2`; `kem_bench --list` -> JSON array of 44 liboqs KEMs
  (10 Classic-McEliece), all `enabled: true`.
- `tls_bench --version` -> `tls_bench 1.0.0 (schema 1.0; OpenSSL OpenSSL 3.2.0-alpha2 28 Sep 2023)`.
- `tls_bench --list-groups` -> `oqsprovider_groups: 90`, `baseline_only: 2`,
  `total: 92` (90 provider groups + `x25519`, `P-256` baselines).

Note: the pre-existing `build/bench` directory had been configured by the lead
with Unix Makefiles; `build_bench.sh` reuses the generator recorded in an
existing `CMakeCache.txt` and uses Ninja for fresh build directories.

---

## 10. Reproducibility, scripts and evidence

### 10.1 `scripts/build_toolchain.sh`

- Flags: `--profile NAME`, `--prefix DIR`, `--src-dir DIR`, `--build-dir DIR`,
  `--downloads-dir DIR`, `--log-dir DIR`, `--jobs N`, `--clean`, `--force`,
  `--reset-sources`, `--no-download`, `--check`, `--no-smoke`,
  `--skip-openssl`, `--skip-liboqs`, `--skip-provider`, `--help`.
- Defaults: prefix `/opt/pqbench` (or `$PQ_BENCH_TOOLCHAIN_PREFIX`), sources
  `$HOME/pqbench/src`, builds `$HOME/pqbench/build`, downloads
  `$HOME/pqbench/downloads`, logs `<prefix>/logs`, jobs `nproc`.
- The default profile's pins are built into the script (no Python needed).
  Other `--profile` names are read from `config/toolchains.yaml` via
  `python3` + PyYAML; profiles that do not pin required fields (e.g. the
  `example-second-profile` template) are rejected with exit code 2.
- Source handling: existing git trees are checked against the pinned commit
  (mismatch stops unless `--reset-sources`); missing sources are extracted
  from SHA256-verified tarballs (cached in the downloads dir; downloaded only
  if missing and not `--no-download`).
- OpenSSL is built out-of-tree with `-Wl,-rpath,<prefix>/lib64`, then
  `make install_sw install_ssldirs`; liboqs uses the GCC 13 launcher; the
  provider is built with target `oqsprovider` and installed by copy plus `oqs.cnf`.
- `--check` (verify-only) enforces:
  - OpenSSL version string, `libcrypto.so.3`/`libssl.so.3` present;
  - liboqs version, pinned-libcrypto resolution, **44 enabled KEMs (10 McEliece)**;
  - provider load, version `0.4.0` + build info `liboqs v.0.7.2`, identical
    module copies, pinned library resolution, **91 oqsprovider EVP KEMs**;
  - **90 TLS-GROUP capabilities** (34 pure / 34 ECP / 22 ECX);
  - four real TLS 1.3 handshakes (`x25519`, `kyber768`, `hqc128`,
    `p384_kyber768`) unless `--no-smoke`.
- Exit codes: `0` success; `1` build/verification failure; `2` usage/config
  error (bad option, bad `--jobs`, unknown/incomplete profile).

Verification actually performed:

| Check | Result |
|---|---|
| `scripts/build_toolchain.sh --check` against `/opt/pqbench` | exit 0, all `[ OK ]` (`build_toolchain_check_actual.txt`) |
| `scripts/build_toolchain.sh --check --no-smoke` | exit 0 (versions, KEMs, 90 groups) |
| Clean rebuild from SHA256-verified tarballs into temp prefix `/home/sygyr11/pqbench/verify/prefix` | OpenSSL built by script; liboqs + provider built by script; `--check` exit 0; 90 group rows byte-identical to `/opt/pqbench` (`toolchain_rebuild_verify.txt`) |
| Idempotent re-run (`--skip-openssl`) | liboqs + provider "already installed and verified", skipped; 90 groups + smoke pass; exit 0 |
| Unknown option / unknown profile / template profile | exit 2 with clear messages |
| `--help`, `bash -n`, ASCII-only check | pass |

Not separately exercised: `--clean`/`--force` end-to-end (clean-prefix build was
covered by the temp-prefix rebuild), `--no-download` offline path,
`--reset-sources`, and a successful non-default profile build (only its error
paths were tested). No repo sources or binaries were modified by the script test.

### 10.2 `scripts/build_bench.sh`

- Flags: `--build-dir DIR`, `--build-type TYPE`, `--jobs N`, `--clean`,
  `--configure-only`, `--allow-missing`, `--check`, `--toolchain-prefix DIR`,
  `--help`.
- Prefix resolution: `OPENSSL_ROOT_DIR` / `LIBOQS_ROOT` (highest priority);
  otherwise `PQ_BENCH_OPENSSL_PREFIX` / `PQ_BENCH_LIBOQS_PREFIX`; otherwise
  `<toolchain-prefix>/openssl-3.2.0-alpha2` and `<toolchain-prefix>/liboqs-0.7.2`.
- Passes `-DOPENSSL_ROOT_DIR`, `-DLIBOQS_ROOT`, `-DCMAKE_PREFIX_PATH` (including
  the liboqs CMake package) and `-Dliboqs_DIR`; uses Ninja for fresh build
  directories (reuses an existing cache's generator otherwise).
- After building, verifies all three artifacts exist, have an RPATH/RUNPATH,
  and resolve the pinned libssl/libcrypto/liboqs (never system OpenSSL);
  `--check` performs the same verification without building. Missing harness
  targets cause a clear nonzero exit unless `--allow-missing`/`--configure-only`.
- Exercise: full build of `kem_bench`, `tls_bench`, `libmemcount.so` -> exit 0;
  `--check` -> exit 0; `--configure-only` and `--allow-missing` -> exit 0;
  `--clean`, `--toolchain-prefix` not separately exercised.

### 10.3 Evidence index (`results/m1-toolchain/`)

- `tls_groups.tsv` - 90 TLS-GROUP rows (index, name, internal, alg, group id,
  security bits, TLS/DTLS min/max, is_kem).
- `smoke_all.tsv` - all 90 groups: client/server rc, protocol, cipher, shared
  group, PASS/FAIL (90 PASS).
- `tls_smoke_required.tsv` - required representative handshakes.
- `group_names_pure.txt`, `group_names_hybrid.txt`, `group_names_all.txt`.
- `group_naming_quirks.txt` - naming/aliasing/McEliece notes.
- `kem_list.txt`, `provider_kem_names.txt`, `liboqs_kem_probe.txt`, `liboqs_kem_names.txt`.
- `providers_verbose.txt`, `openssl_version_a.txt`, `environment.txt`.
- `build_options.txt` - exact configure/CMake options, flags, commits, hashes.
- `ldd_*.txt`, `readelf_*.txt` - provider, liboqs, OpenSSL app.
- `build_toolchain_check_actual.txt`, `build_toolchain_check_rebuilt.txt`,
  `toolchain_rebuild_verify.txt`.
- `harness_build.txt` - build_bench check, ldd/readelf, versions, list-groups counts.
- `caps_probe.c`, `liboqs_probe.c` - probe sources (compiled in `/tmp`/build dirs,
  not in the repo tree).
- `tls_smoke/` - representative `s_server`/`s_client` logs and negative quirk logs.

Persistent (outside repo) logs: `/opt/pqbench/logs/` (liboqs + provider build
logs, first GCC 13 failure), `/home/sygyr11/pqbench/logs/openssl-build.log`
(original OpenSSL build), `/home/sygyr11/pqbench/verify/prefix/logs/` (scripted
rebuild logs). Full 90-group scratch logs: `/home/sygyr11/pqbench/m1work/tls_smoke_all/`.

---

## 11. Caveats and known issues

1. **WSL2 is development-validation only.** The environment classifier must
   record `wsl2` / `data_class: development-validation`; formal data requires
   bare-metal Linux x86_64 or a standalone Linux VM. This run is not formal data.
2. **OpenSSL RUNPATH/lib64:** installed OpenSSL app RUNPATH points at `.../lib`
   while libraries are in `lib64`; always export `LD_LIBRARY_PATH=.../lib64:...`.
   Reproducible script builds with `.../lib64`. Never install `libssl-dev` or
   link against system OpenSSL (`libssl.so.3` shares the SONAME but lacks
   `OPENSSL_3.2.0` symbols).
3. **GCC 13 / liboqs:** build requires the `-Wno-enum-int-mismatch` launcher
   workaround with the default GCC 13 toolchain; no source patch was applied.
   Other GCC versions may not need it; the script only enables it for GCC >= 13.
4. **`-march=native`:** liboqs is tuned to this i7-13650HX. Do not copy the
   liboqs binary/timings to another CPU model; rebuild and re-run the baseline.
5. **Group inventory:** 90 TLS groups vs 91 provider EVP KEMs (`x448_bikel3` is
   KEM-only); 34/56/34/22 counts. tls_bench/discovery must not expect 91 groups.
6. **Kyber768 hybrid naming:** `p384_kyber768`/`x448_kyber768` only; the names
   `p256_kyber768`/`x25519_kyber768` are invalid in this profile.
7. **P-256 alias:** configured `P-256`, negotiated/reported as `secp256r1`.
8. **Classic McEliece:** KEM-only (not in provider, not a TLS group); see section 8.
9. **No `openssl list -tls-groups`:** use provider capability / `tls_bench --list-groups`.
10. **oqs-provider 0.4.0 has no install target and no runtime version query;**
    module is installed by copy and version comes from `list -providers -verbose`.
11. **perf unavailable** in WSL2 (kernel mismatch); record unavailable, do not fake.
12. **Pre-release security caveat:** OpenSSL 3.2.0-alpha2 (Sep 2023), Kyber round 3
    (not FIPS-203 ML-KEM), HQC/BIKE/FrodoKEM round-3-era parameters; for
    benchmarking/validation only, not production.
13. **Provider tables are static:** oqs-provider 0.4.0 registers a fixed generated
    list; liboqs 0.7.2's Classic McEliece is not surfaced without a different
    provider version (out of scope; do not upgrade).
14. **Harness build state:** `kem_bench`/`tls_bench` sources landed during M1 and
    were built successfully; deeper functional/JSONL/schema validation belongs to
    the harness owners' tasks and `pqbench validate`.

---

## 12. M1 stop-condition checklist

| Stop condition | Status |
|---|---|
| Pinned OpenSSL 3.2.0-alpha2 installed and reported | PASS |
| Pinned liboqs 0.7.2 shared library installed and reported | PASS |
| Pinned oqs-provider 0.4.0 built against exact installs and loaded | PASS |
| Pure-PQ TLS groups usable (lattice Kyber, code HQC/BIKE) | PASS |
| Hybrid TLS groups usable (actual Kyber768 hybrids + L1 examples) | PASS |
| Provider/TLS group inventory enumerated and plausible | PASS: 90 groups; 34 pure + 56 hybrid; all 90 pass real handshakes |
| Classic McEliece availability/exposure documented | PASS: 10 liboqs KEMs; not exposed as KEM/TLS group by oqs-provider 0.4.0; KEM-only |
| Any version upgrade/substitution or source patch needed | NO (versions unchanged; `patches/` empty; GCC workaround is build-flag only) |
| Blocking failure requiring stop | NONE |

**Verdict: M1 PASS.** The toolchain is built, pinned, reproducible and validated;
TLS 1.3 key exchange works for the baseline, pure-PQ and hybrid groups, and the
provider inventory is suitable for algorithm discovery and benchmarking within
the documented constraints.

Reproduce and re-validate the core evidence:

```bash
export LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib
export OPENSSL_MODULES=/opt/pqbench/oqs-provider-0.4.0/lib
cd /path/to/pq-kem-tls-bench

scripts/build_toolchain.sh --check        # versions, provider, 44/91/90 inventory, 4 TLS smoke handshakes
scripts/build_bench.sh --check            # harness artifacts + RPATH/pinned libs
/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl list -providers -verbose \
  -provider default -provider oqsprovider
/opt/pqbench/openssl-3.2.0-alpha2/bin/openssl list -kem-algorithms \
  -provider default -provider oqsprovider | grep -c '@ oqsprovider'   # 91
build/bench/bin/tls_bench --list-groups | tail -n 3                    # 90 + 2 = 92
```
