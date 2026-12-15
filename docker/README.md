# Docker image for the PQ KEM TLS benchmark platform

> **Status: supplied / not executed in the delivery environment.** Docker was
> not available on the development host (Windows 11 + WSL2 Ubuntu 24.04), so
> `docker/Dockerfile` has **not** been built or run end-to-end. Everything it
> calls — `scripts/build_toolchain.sh`, `scripts/build_bench.sh` and the
> pinned toolchain — was exercised natively in WSL2; see
> [`docs/M1_BUILD_REPORT.md`](../docs/M1_BUILD_REPORT.md) and
> [`docs/BUILD.md`](../docs/BUILD.md). Treat the image as **unverified** until
> you build it once on a Docker-capable host.

## Data class warning

A run inside this image is classified as `environment_class: "container"`,
hence `data_class: "development-validation"` and `formal_data: false`.
`pqbench --mode formal` is refused inside a container (exit code 3); passing
`--allow-dev-environment` only downgrades the run to development-validation
with a loud warning. **Container data cannot be promoted to formal data.**
Formal measurements require Linux x86_64 bare metal or a standalone Linux VM
(see [`docs/METHODOLOGY.md`](../docs/METHODOLOGY.md) § Data classification).

## What the image contains

- Ubuntu 24.04 with build prerequisites (`build-essential`, CMake, Ninja,
  pkg-config, Python 3 + PyYAML/numpy/matplotlib, iproute2, iputils-ping,
  util-linux, procps, jq, time). `libssl-dev` is deliberately **not**
  installed, so nothing can link against the distribution OpenSSL.
- The pinned toolchain built from source under `/opt/pqbench` (toolchain
  sources/build trees/downloads are placed under `/tmp` and removed after the
  build so the image keeps only the installed toolchain and logs):
  - OpenSSL `3.2.0-alpha2` (commit `1e6b4baf546f46211e4f5c389c961d9878bbd198`)
  - liboqs `0.7.2` (commit `ea44f391fd8f43dad6d42026e5c631f82e561a5a`)
  - oqs-provider `0.4.0` (commit `3f3d8a8cf331c73a26fe93a598273997cb54eb4f`)
- The repository at `/opt/pqbench-repo` with the built harness binaries in
  `build/bench/bin/` (`kem_bench`, `tls_bench`, `libmemcount.so`).
- `LD_LIBRARY_PATH` / `OPENSSL_MODULES` / `PYTHONPATH` set for the pinned
  libraries and provider.
- A non-root runtime user `pqbench` (UID/GID 1000 by default) owning the
  repository checkout (including `build/` and `results/`).

The image does **not** embed benchmark results, certificates or logs; those
are produced at runtime.

## Build

Requires Docker with network access (apt packages + three pinned source
tarballs, SHA-256 verified by the build script).

```bash
# from the repository root
docker build -f docker/Dockerfile -t pqbench:dev .
```

Optional build arguments:

| Argument | Default | Meaning |
|---|---|---|
| `PQB_UID` | `1000` | UID of the non-root `pqbench` user; set to your host UID for writable bind mounts |
| `PQB_GID` | `1000` | GID of the non-root `pqbench` user |
| `PQB_JOBS` | nproc | Parallel build jobs for OpenSSL/liboqs/provider/harnesses |

```bash
docker build -f docker/Dockerfile \
  --build-arg PQB_UID="$(id -u)" --build-arg PQB_GID="$(id -g)" \
  --build-arg PQB_JOBS=8 -t pqbench:dev .
```

During the build the Dockerfile runs `scripts/build_toolchain.sh --check` and
`scripts/build_bench.sh --check`, which verify the installed toolchain
(including TLS smoke handshakes), the harness binaries and their RPATH.

## Run

The entrypoint is `python3 -m pqbench`, so arguments after the image name are
`pqbench` arguments:

```bash
# 1) Validate the image (toolchain, provider, groups, environment).
docker run --rm pqbench:dev validate --smoke

# 2) Full development-validation matrix, results written to ./results on the host.
mkdir -p results
docker run --rm -v "$PWD/results:/opt/pqbench-repo/results" \
  pqbench:dev run --mode validation

# 3) A focused run, e.g. KEM-only Kyber768 + HQC-128.
docker run --rm -v "$PWD/results:/opt/pqbench-repo/results" \
  pqbench:dev run --mode validation --algorithms Kyber768,HQC-128 --skip-tls

# 4) Inspect the toolchain / provider inside the image.
docker run --rm pqbench:dev version
docker run --rm --entrypoint bash -it pqbench:dev
```

Notes:

- **RTT 50 ms scenario (`rtt_50ms`)**: it creates isolated network namespaces
  and `tc netem` qdiscs, which need `CAP_NET_ADMIN`. Without it the scenario
  is recorded as `skipped` with an explicit reason (or the run exits 6 if the
  scenario is required). To enable it, opt in explicitly:
  `docker run --rm --cap-add NET_ADMIN ...` (or `--privileged`; avoid unless
  you need it). The 0 ms loopback scenario works without extra capabilities.
- **perf (cycles/instructions)**: containers normally lack PMU access, and
  `perf` is not installed in the image. `pqbench` records `perf.available:
  false` with a reason in `metadata.json`/the report and continues; this is
  expected graceful degradation, not a failure.
- **CPU affinity**: `taskset` is available, but which CPUs exist depends on
  the Docker CPU set (`--cpuset-cpus`). The orchestrator validates the
  configured client/server CPUs and records a warning and falls back to
  unpinned execution when they are unavailable (see `docs/METHODOLOGY.md`).
- **Writable results**: the container user has UID 1000 by default. If your
  host user has a different UID, either rebuild with `PQB_UID`/`PQB_GID` or
  run with `--user "$(id -u):$(id -g)"` and a writable results directory.
  A named volume (`-v pqbench-results:/opt/pqbench-repo/results`) also works.
- **Network**: the benchmark itself binds only to loopback (`127.0.0.1`) or
  the isolated benchmark netns (`10.200.0.0/24`); it does not listen publicly.
  Docker bridge networking is irrelevant to the benchmark. No inbound ports
  are exposed.

## Relationship to the WSL2 path

`docker/Dockerfile` and `scripts/windows/*.ps1` are two packaging routes to
the same pipeline. Both produce **development-validation** data only. For
formal measurements on a Linux bare-metal/standalone-VM host, build natively
with `scripts/build_toolchain.sh` + `scripts/build_bench.sh` and run
`./pqbench run --mode formal` there (see [`docs/BUILD.md`](../docs/BUILD.md)).
