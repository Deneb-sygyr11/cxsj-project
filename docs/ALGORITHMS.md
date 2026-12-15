# Algorithm and TLS group inventory

<!-- GENERATED FILE: produced by `./pqbench discover`; do not edit by hand. -->

- Generated: 2026-12-15T13:55:26Z
- Generator: pqbench discover (pqbench 1.0.0)
- Profile: `oqs-3.2.0-alpha2__oqsprov-0.4.0`
- Environment class: `wsl2`
- Pinned toolchain: OpenSSL 3.2.0-alpha2 (1e6b4baf546f), liboqs 0.7.2 (ea44f391fd8f), oqs-provider 0.4.0 (3f3d8a8cf331)
- Source of truth: names and sizes are discovered live from `kem_bench --list` (liboqs) and `tls_bench --list-groups` (provider capabilities); `config/algorithms.overrides.yaml` only supplies/repairs classification metadata. Nothing is hardcoded.

> **Kyber round-3, not ML-KEM.** This pinned toolchain predates FIPS 203: liboqs 0.7.2 exposes round-3 Kyber (`Kyber512`, `Kyber768`, `Kyber1024` and their `-90s` variants). They are real round-3 Kyber and must not be presented as FIPS-203 ML-KEM.

> **Classic McEliece** is benchmarked as a KEM primitive only. Its public keys exceed the TLS 1.3 KeyShare 16-bit length bound, so oqs-provider 0.4.0 exposes no TLS group for these KEMs (`tls_status: not_exposed_by_provider`).

## Summary

| Item | Count |
|---|---:|
| liboqs KEMs discovered (enabled) | 44 |
| KEMs exposed as TLS groups | 34 |
| KEMs not exposed as TLS groups | 10 |
| TLS groups discovered (incl. configured baselines) | 92 |
| - pure PQ groups | 34 |
| - hybrid groups | 56 |
| - baseline groups | 2 |
| TLS groups selected for benchmarking | 92 |
| KEM smoke tests passed / failed / not run | 44 / 0 / 0 |
| TLS smoke tests passed / failed / not run | 92 / 0 / 0 |

Smoke testing: KEM self-test=enabled, TLS handshake per group=enabled. Smoke failures are recorded here and gate the full timing runs (failed targets are skipped and reported as failed, never silently dropped).

## KEM primitives (liboqs)

Sizes are `public_key / secret_key / ciphertext / shared_secret` in bytes as reported by liboqs.

| KEM | Family | Param set | NIST | Bits | Sizes (pk/sk/ct/ss) | TLS groups | TLS status | Smoke |
|---|---|---|---:|---:|---|---|---|---|
| `BIKE-L1` | code | BIKE-L1 | 1 | 128 | 1541/5223/1573/32 | `bikel1`, `p256_bikel1`, `x25519_bikel1` | exposed | ok |
| `BIKE-L3` | code | BIKE-L3 | 3 | 192 | 3083/10105/3115/32 | `bikel3`, `p384_bikel3` | exposed | ok |
| `Classic-McEliece-348864` | code | Classic-McEliece-348864 | 1 | 128 | 261120/6452/128/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-348864f` | code | Classic-McEliece-348864f | 1 | 128 | 261120/6452/128/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-460896` | code | Classic-McEliece-460896 | 3 | 192 | 524160/13568/188/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-460896f` | code | Classic-McEliece-460896f | 3 | 192 | 524160/13568/188/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-6688128` | code | Classic-McEliece-6688128 | 5 | 256 | 1044992/13892/240/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-6688128f` | code | Classic-McEliece-6688128f | 5 | 256 | 1044992/13892/240/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-6960119` | code | Classic-McEliece-6960119 | 5 | 256 | 1047319/13908/226/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-6960119f` | code | Classic-McEliece-6960119f | 5 | 256 | 1047319/13908/226/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-8192128` | code | Classic-McEliece-8192128 | 5 | 256 | 1357824/14080/240/32 | - | not_exposed_by_provider | ok |
| `Classic-McEliece-8192128f` | code | Classic-McEliece-8192128f | 5 | 256 | 1357824/14080/240/32 | - | not_exposed_by_provider | ok |
| `HQC-128` | code | HQC-128 | 1 | 128 | 2249/2289/4481/64 | `hqc128`, `p256_hqc128`, `x25519_hqc128` | exposed | ok |
| `HQC-192` | code | HQC-192 | 3 | 192 | 4522/4562/9026/64 | `hqc192`, `p384_hqc192`, `x448_hqc192` | exposed | ok |
| `HQC-256` | code | HQC-256 | 5 | 256 | 7245/7285/14469/64 | `hqc256`, `p521_hqc256` | exposed | ok |
| `Kyber512` | lattice | Kyber-512 | 1 | 128 | 800/1632/768/32 | `kyber512`, `p256_kyber512`, `x25519_kyber512` | exposed | ok |
| `Kyber768` | lattice | Kyber-768 | 3 | 192 | 1184/2400/1088/32 | `kyber768`, `p384_kyber768`, `x448_kyber768` | exposed | ok |
| `Kyber1024` | lattice | Kyber-1024 | 5 | 256 | 1568/3168/1568/32 | `kyber1024`, `p521_kyber1024` | exposed | ok |
| `Kyber512-90s` | lattice | Kyber-512-90s | 1 | 128 | 800/1632/768/32 | `kyber90s512`, `p256_kyber90s512`, `x25519_kyber90s512` | exposed | ok |
| `Kyber768-90s` | lattice | Kyber-768-90s | 3 | 192 | 1184/2400/1088/32 | `kyber90s768`, `p384_kyber90s768`, `x448_kyber90s768` | exposed | ok |
| `Kyber1024-90s` | lattice | Kyber-1024-90s | 5 | 256 | 1568/3168/1568/32 | `kyber90s1024`, `p521_kyber90s1024` | exposed | ok |
| `NTRU-HPS-2048-509` | lattice | NTRU-HPS-2048-509 | 1 | 128 | 699/935/699/32 | `ntru_hps2048509`, `p256_ntru_hps2048509`, `x25519_ntru_hps2048509` | exposed | ok |
| `NTRU-HPS-2048-677` | lattice | NTRU-HPS-2048-677 | 3 | 192 | 930/1234/930/32 | `ntru_hps2048677`, `p384_ntru_hps2048677`, `x448_ntru_hps2048677` | exposed | ok |
| `NTRU-HPS-4096-821` | lattice | NTRU-HPS-4096-821 | 5 | 256 | 1230/1590/1230/32 | `ntru_hps4096821`, `p521_ntru_hps4096821` | exposed | ok |
| `NTRU-HPS-4096-1229` | lattice | NTRU-HPS-4096-1229 | 5 | 256 | 1842/2366/1842/32 | `ntru_hps40961229`, `p521_ntru_hps40961229` | exposed | ok |
| `NTRU-HRSS-701` | lattice | NTRU-HRSS-701 | 3 | 192 | 1138/1450/1138/32 | `ntru_hrss701`, `p384_ntru_hrss701`, `x448_ntru_hrss701` | exposed | ok |
| `NTRU-HRSS-1373` | lattice | NTRU-HRSS-1373 | 5 | 256 | 2401/2983/2401/32 | `ntru_hrss1373`, `p521_ntru_hrss1373` | exposed | ok |
| `ntrulpr653` | lattice | NTRU Prime ntrulpr653 | 1 | 128 | 897/1125/1025/32 | `ntrulpr653`, `p256_ntrulpr653`, `x25519_ntrulpr653` | exposed | ok |
| `ntrulpr761` | lattice | NTRU Prime ntrulpr761 | 1 | 128 | 1039/1294/1167/32 | `ntrulpr761`, `p256_ntrulpr761`, `x25519_ntrulpr761` | exposed | ok |
| `ntrulpr857` | lattice | NTRU Prime ntrulpr857 | 3 | 192 | 1184/1463/1312/32 | `ntrulpr857`, `p384_ntrulpr857`, `x448_ntrulpr857` | exposed | ok |
| `ntrulpr1277` | lattice | NTRU Prime ntrulpr1277 | 5 | 256 | 1847/2231/1975/32 | `ntrulpr1277`, `p521_ntrulpr1277` | exposed | ok |
| `sntrup653` | lattice | NTRU Prime sntrup653 | 1 | 128 | 994/1518/897/32 | `sntrup653`, `p256_sntrup653`, `x25519_sntrup653` | exposed | ok |
| `sntrup761` | lattice | NTRU Prime sntrup761 | 1 | 128 | 1158/1763/1039/32 | `sntrup761`, `p256_sntrup761`, `x25519_sntrup761` | exposed | ok |
| `sntrup857` | lattice | NTRU Prime sntrup857 | 3 | 192 | 1322/1999/1184/32 | `sntrup857`, `p384_sntrup857`, `x448_sntrup857` | exposed | ok |
| `sntrup1277` | lattice | NTRU Prime sntrup1277 | 5 | 256 | 2067/3059/1847/32 | `sntrup1277`, `p521_sntrup1277` | exposed | ok |
| `LightSaber-KEM` | lattice | LightSaber | 1 | 128 | 672/1568/736/32 | `lightsaber`, `p256_lightsaber`, `x25519_lightsaber` | exposed | ok |
| `Saber-KEM` | lattice | Saber | 3 | 192 | 992/2304/1088/32 | `saber`, `p384_saber`, `x448_saber` | exposed | ok |
| `FireSaber-KEM` | lattice | FireSaber | 5 | 256 | 1312/3040/1472/32 | `firesaber`, `p521_firesaber` | exposed | ok |
| `FrodoKEM-640-AES` | lattice | FrodoKEM-640-AES | 1 | 128 | 9616/19888/9720/16 | `frodo640aes`, `p256_frodo640aes`, `x25519_frodo640aes` | exposed | ok |
| `FrodoKEM-640-SHAKE` | lattice | FrodoKEM-640-SHAKE | 1 | 128 | 9616/19888/9720/16 | `frodo640shake`, `p256_frodo640shake`, `x25519_frodo640shake` | exposed | ok |
| `FrodoKEM-976-AES` | lattice | FrodoKEM-976-AES | 3 | 192 | 15632/31296/15744/24 | `frodo976aes`, `p384_frodo976aes`, `x448_frodo976aes` | exposed | ok |
| `FrodoKEM-976-SHAKE` | lattice | FrodoKEM-976-SHAKE | 3 | 192 | 15632/31296/15744/24 | `frodo976shake`, `p384_frodo976shake`, `x448_frodo976shake` | exposed | ok |
| `FrodoKEM-1344-AES` | lattice | FrodoKEM-1344-AES | 5 | 256 | 21520/43088/21632/32 | `frodo1344aes`, `p521_frodo1344aes` | exposed | ok |
| `FrodoKEM-1344-SHAKE` | lattice | FrodoKEM-1344-SHAKE | 5 | 256 | 21520/43088/21632/32 | `frodo1344shake`, `p521_frodo1344shake` | exposed | ok |

## TLS groups

| Group | Algorithm (KEM) | Family | Category | Classical component | Bits | Baseline | Benchmarked | Smoke / status |
|---|---|---|---|---|---:|---|---|---|
| `x25519` | X25519 | classical | baseline | X25519 | 128 | yes | yes | ok |
| `P-256` | P-256 | classical | baseline | P-256 | 128 | yes | yes | ok |
| `bikel1` | BIKE-L1 | code | pure_pq | - | 128 | no | yes | ok |
| `p256_bikel1` | BIKE-L1 | code | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_bikel1` | BIKE-L1 | code | hybrid | X25519 | 128 | no | yes | ok |
| `bikel3` | BIKE-L3 | code | pure_pq | - | 192 | no | yes | ok |
| `p384_bikel3` | BIKE-L3 | code | hybrid | P-384 | 192 | no | yes | ok |
| `hqc128` | HQC-128 | code | pure_pq | - | 128 | no | yes | ok |
| `p256_hqc128` | HQC-128 | code | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_hqc128` | HQC-128 | code | hybrid | X25519 | 128 | no | yes | ok |
| `hqc192` | HQC-192 | code | pure_pq | - | 192 | no | yes | ok |
| `p384_hqc192` | HQC-192 | code | hybrid | P-384 | 192 | no | yes | ok |
| `x448_hqc192` | HQC-192 | code | hybrid | X448 | 192 | no | yes | ok |
| `hqc256` | HQC-256 | code | pure_pq | - | 256 | no | yes | ok |
| `p521_hqc256` | HQC-256 | code | hybrid | P-521 | 256 | no | yes | ok |
| `kyber512` | Kyber512 | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_kyber512` | Kyber512 | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_kyber512` | Kyber512 | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `kyber768` | Kyber768 | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_kyber768` | Kyber768 | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_kyber768` | Kyber768 | lattice | hybrid | X448 | 192 | no | yes | ok |
| `kyber1024` | Kyber1024 | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_kyber1024` | Kyber1024 | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `kyber90s512` | Kyber512-90s | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_kyber90s512` | Kyber512-90s | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_kyber90s512` | Kyber512-90s | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `kyber90s768` | Kyber768-90s | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_kyber90s768` | Kyber768-90s | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_kyber90s768` | Kyber768-90s | lattice | hybrid | X448 | 192 | no | yes | ok |
| `kyber90s1024` | Kyber1024-90s | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_kyber90s1024` | Kyber1024-90s | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `ntru_hps2048509` | NTRU-HPS-2048-509 | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_ntru_hps2048509` | NTRU-HPS-2048-509 | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_ntru_hps2048509` | NTRU-HPS-2048-509 | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `ntru_hps2048677` | NTRU-HPS-2048-677 | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_ntru_hps2048677` | NTRU-HPS-2048-677 | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_ntru_hps2048677` | NTRU-HPS-2048-677 | lattice | hybrid | X448 | 192 | no | yes | ok |
| `ntru_hps4096821` | NTRU-HPS-4096-821 | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_ntru_hps4096821` | NTRU-HPS-4096-821 | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `ntru_hps40961229` | NTRU-HPS-4096-1229 | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_ntru_hps40961229` | NTRU-HPS-4096-1229 | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `ntru_hrss701` | NTRU-HRSS-701 | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_ntru_hrss701` | NTRU-HRSS-701 | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_ntru_hrss701` | NTRU-HRSS-701 | lattice | hybrid | X448 | 192 | no | yes | ok |
| `ntru_hrss1373` | NTRU-HRSS-1373 | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_ntru_hrss1373` | NTRU-HRSS-1373 | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `ntrulpr653` | ntrulpr653 | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_ntrulpr653` | ntrulpr653 | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_ntrulpr653` | ntrulpr653 | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `ntrulpr761` | ntrulpr761 | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_ntrulpr761` | ntrulpr761 | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_ntrulpr761` | ntrulpr761 | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `ntrulpr857` | ntrulpr857 | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_ntrulpr857` | ntrulpr857 | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_ntrulpr857` | ntrulpr857 | lattice | hybrid | X448 | 192 | no | yes | ok |
| `ntrulpr1277` | ntrulpr1277 | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_ntrulpr1277` | ntrulpr1277 | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `sntrup653` | sntrup653 | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_sntrup653` | sntrup653 | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_sntrup653` | sntrup653 | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `sntrup761` | sntrup761 | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_sntrup761` | sntrup761 | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_sntrup761` | sntrup761 | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `sntrup857` | sntrup857 | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_sntrup857` | sntrup857 | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_sntrup857` | sntrup857 | lattice | hybrid | X448 | 192 | no | yes | ok |
| `sntrup1277` | sntrup1277 | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_sntrup1277` | sntrup1277 | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `lightsaber` | LightSaber-KEM | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_lightsaber` | LightSaber-KEM | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_lightsaber` | LightSaber-KEM | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `saber` | Saber-KEM | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_saber` | Saber-KEM | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_saber` | Saber-KEM | lattice | hybrid | X448 | 192 | no | yes | ok |
| `firesaber` | FireSaber-KEM | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_firesaber` | FireSaber-KEM | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `frodo640aes` | FrodoKEM-640-AES | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_frodo640aes` | FrodoKEM-640-AES | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_frodo640aes` | FrodoKEM-640-AES | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `frodo640shake` | FrodoKEM-640-SHAKE | lattice | pure_pq | - | 128 | no | yes | ok |
| `p256_frodo640shake` | FrodoKEM-640-SHAKE | lattice | hybrid | P-256 | 128 | no | yes | ok |
| `x25519_frodo640shake` | FrodoKEM-640-SHAKE | lattice | hybrid | X25519 | 128 | no | yes | ok |
| `frodo976aes` | FrodoKEM-976-AES | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_frodo976aes` | FrodoKEM-976-AES | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_frodo976aes` | FrodoKEM-976-AES | lattice | hybrid | X448 | 192 | no | yes | ok |
| `frodo976shake` | FrodoKEM-976-SHAKE | lattice | pure_pq | - | 192 | no | yes | ok |
| `p384_frodo976shake` | FrodoKEM-976-SHAKE | lattice | hybrid | P-384 | 192 | no | yes | ok |
| `x448_frodo976shake` | FrodoKEM-976-SHAKE | lattice | hybrid | X448 | 192 | no | yes | ok |
| `frodo1344aes` | FrodoKEM-1344-AES | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_frodo1344aes` | FrodoKEM-1344-AES | lattice | hybrid | P-521 | 256 | no | yes | ok |
| `frodo1344shake` | FrodoKEM-1344-SHAKE | lattice | pure_pq | - | 256 | no | yes | ok |
| `p521_frodo1344shake` | FrodoKEM-1344-SHAKE | lattice | hybrid | P-521 | 256 | no | yes | ok |

## Explicitly excluded (recorded, not silently dropped)

| Name | Kind | Reason |
|---|---|---|
| SIKE / SIDH (all parameter sets) | kem | Cryptographically broken (2022); removed by oqs-provider 0.4.0. Not present in liboqs 0.7.2 KEM list; excluded by scope. |
| Rainbow (all parameter sets) | signature | Cryptographically broken (2022); removed by oqs-provider 0.4.0; signatures are out of scope. |
| Signature algorithms (Dilithium, Falcon, SPHINCS+, etc.) | signature | The platform benchmarks KEM key establishment only; signatures are not tested. |
| Java TLS stacks / non-OpenSSL TLS implementations | implementation | Out of scope for this toolchain profile. |

## Discovery evidence

- KEM list (`kem_bench --list`): exit=0, entries=44, raw log `logs/discovery/20261215T135154Z/kem_list.stdout.json`, stderr `logs/discovery/20261215T135154Z/kem_list.stderr.log`
- TLS groups (`tls_bench --list-groups`): exit=0, entries=92, raw log `logs/discovery/20261215T135154Z/tls_groups.stdout.json`, stderr `logs/discovery/20261215T135154Z/tls_groups.stderr.log`
- Discovery raw logs: `logs/discovery/20261215T135154Z`
- Overrides merged: `/mnt/d/肥鱼工作区/pq-kem-tls-bench/config/algorithms.overrides.yaml`

## Reproduce

```bash
./pqbench discover                 # list + smoke + regenerate config/algorithms.yaml and this file
./pqbench discover --no-smoke      # fast inventory refresh without smoke runs
./pqbench groups                   # list discovered TLS groups
./pqbench algorithms               # list discovered KEMs
```

The inventory is merged from discovery and overrides; adding a liboqs KEM or provider TLS group needs no C or Python code change, only (optionally) an overrides entry for classification/notes.
