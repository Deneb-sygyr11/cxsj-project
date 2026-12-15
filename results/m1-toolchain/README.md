# M1 toolchain evidence (`results/m1-toolchain/`)

Raw, non-synthetic evidence collected while validating the pinned toolchain:

- OpenSSL `3.2.0-alpha2` (`1e6b4baf546f46211e4f5c389c961d9878bbd198`)
- liboqs `0.7.2` (`ea44f391fd8f43dad6d42026e5c631f82e561a5a`)
- oqs-provider `0.4.0` (`3f3d8a8cf331c73a26fe93a598273997cb54eb4f`)

See [`docs/M1_BUILD_REPORT.md`](../../docs/M1_BUILD_REPORT.md) for analysis and
[`VERSIONS.lock`](../../VERSIONS.lock) for the machine-readable lock. This
directory is a development-validation artifact set (WSL2, not formal data).

## Headline results

- Provider loads: `oqsprovider` version `0.4.0`, active; build info
  `OQS Provider v.0.4.0 based on liboqs v.0.7.2`.
- liboqs KEMs: 44 (10 Classic-McEliece).
- Provider EVP KEMs: 95 entries = 4 default + 91 oqsprovider (34 pure + 57 hybrid;
  `x448_bikel3` is the one KEM-only hybrid).
- Provider TLS-GROUP capability: **90 groups** = 34 pure + 56 hybrid
  (34 ECP-hybrid + 22 ECX-hybrid); baselines `x25519`, `P-256` come from default.
- TLS 1.3 handshakes: required representative set PASS; **all 90 groups 90 PASS / 0 FAIL**.
- Classic McEliece: KEM-only in liboqs; not exposed by oqs-provider 0.4.0 (no KEM,
  no TLS group; minimum public key 261120 bytes > TLS KeyShare 65535-byte bound).
- Harness: `build/bench/bin/{kem_bench,tls_bench,libmemcount.so}` built and
  verified with pinned RPATH; `tls_bench --list-groups` = 90 + 2 baselines.

## Files

| File | Contents |
|---|---|
| `tls_groups.tsv` | 90 TLS-GROUP rows from provider capability (index, name, internal, alg, group id, security bits, TLS/DTLS min/max, is_kem) |
| `smoke_all.tsv` | All 90 groups: client/server exit codes, protocol, cipher, shared group, PASS/FAIL |
| `tls_smoke_required.tsv` | Required representative handshakes (`x25519`, `P-256`, Kyber, HQC, BIKE, actual Kyber768 hybrids) |
| `tls_smoke/` | Representative `s_server`/`s_client` logs (`req_*`) and negative quirk logs (`quirk_*`) |
| `group_names_pure.txt`, `group_names_hybrid.txt`, `group_names_all.txt` | Exact group name lists (34 / 56 / 90) |
| `group_naming_quirks.txt` | `p384_kyber768`/`x448_kyber768` naming, invalid names, `x448_bikel3`, P-256 alias, McEliece notes |
| `provider_kem_names.txt` | 91 oqsprovider EVP KEM names (includes `x448_bikel3`) |
| `liboqs_kem_names.txt`, `liboqs_kem_probe.txt`, `liboqs_probe.c` | 44 liboqs KEM names + runtime version/count and McEliece/Kyber functional probe |
| `kem_list.txt` | Raw `openssl list -kem-algorithms -provider default -provider oqsprovider` output |
| `providers_verbose.txt` | Raw `openssl list -providers -verbose` output |
| `openssl_version_a.txt` | Raw `openssl version -a` |
| `environment.txt` | OS/kernel/CPU/ISA/compiler/tools/perf/package facts |
| `build_options.txt` | Exact Configure/CMake options, compiler launcher, commits, tarball SHA-256s |
| `ldd_*.txt`, `readelf_*.txt` | Shared-library dependencies and RUNPATH for provider, liboqs, OpenSSL app |
| `build_toolchain_check_actual.txt` | `scripts/build_toolchain.sh --check` on `/opt/pqbench` (exit 0) |
| `build_toolchain_check_rebuilt.txt` | `--check` on a clean scripted rebuild into a temp prefix (exit 0) |
| `toolchain_rebuild_verify.txt` | Reproducible rebuild evidence, timings, inventory identity check |
| `harness_build.txt` | `build_bench.sh --check`, ldd/readelf with RPATH only, versions, `tls_bench --list-groups` counts |
| `caps_probe.c` | TLS-GROUP capability enumerator source (compiled in `/tmp`, copy kept for audit) |

## Reproduce

```bash
export LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib
export OPENSSL_MODULES=/opt/pqbench/oqs-provider-0.4.0/lib
scripts/build_toolchain.sh --check
scripts/build_bench.sh --check
```

Notes:

- `tls_groups.tsv` was produced by `caps_probe.c`; `scripts/build_toolchain.sh --check`
  embeds an equivalent probe and enforces 90 groups (34 pure / 34 ECP / 22 ECX).
- `smoke_all.tsv` was produced with `s_server -tls1_3 -groups G -www` and
  `s_client -tls1_3 -groups G` (both sides restricted to `G`); the negotiated
  group comes from the `Shared groups:` line in the `-www` response.
- `P-256` is reported as `secp256r1` by OpenSSL in `Shared groups:`.
- Full per-group scratch logs for the 90-group run are outside the repo at
  `/home/sygyr11/pqbench/m1work/tls_smoke_all/`; only representative logs are kept here.
- Build logs from the original M1 build are in `/opt/pqbench/logs/`,
  `/home/sygyr11/pqbench/logs/openssl-build.log` and
  `/home/sygyr11/pqbench/verify/prefix/logs/` (scripted rebuild).
