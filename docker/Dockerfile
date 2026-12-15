# syntax=docker/dockerfile:1
#
# PQ KEM TLS benchmark platform - reproducible Linux container image.
#
# STATUS: SUPPLIED / NOT EXECUTED in the delivery environment. Docker was not
# available on the development host (WSL2 on Windows), so this Dockerfile has
# not been built or run end-to-end. The scripts it calls (build_toolchain.sh,
# build_bench.sh) and the pinned toolchain they build WERE exercised natively
# in WSL2 Ubuntu 24.04; see docs/M1_BUILD_REPORT.md and docs/BUILD.md.
#
# DATA CLASS: runs inside this image are classified as environment_class
# "container" -> data_class "development-validation", formal_data=false.
# `pqbench --mode formal` is refused inside a container (exit 3); formal data
# requires Linux x86_64 bare metal or a standalone Linux VM.
#
# SECURITY: the pinned toolchain (OpenSSL 3.2.0-alpha2 pre-release + liboqs
# 0.7.2 Kyber round-3 + oqs-provider 0.4.0) is for research/benchmark use only.
# Do not use it in production. Benchmarks bind to loopback and/or an isolated
# private network namespace only and use throw-away self-signed test certs.
#
# Build (from the repository root):
#   docker build -f docker/Dockerfile -t pqbench:dev .
#
# Run (development-validation data only; results are written to the bind mount):
#   mkdir -p results
#   docker run --rm -it -v "$PWD/results:/opt/pqbench-repo/results" pqbench:dev run --mode validation
#
# See docker/README.md and docs/BUILD.md for details.

FROM ubuntu:24.04

LABEL org.opencontainers.image.title="pq-kem-tls-bench" \
      org.opencontainers.image.description="PQ KEM / TLS 1.3 benchmark platform (OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0); development-validation container" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.ref.name="pqbench-dev"

# All build arguments are optional. PQB_UID/PQB_GID let the non-root runtime
# user match the host user so bind-mounted results/ stay writable (default
# 1000:1000, the usual first Linux desktop user). PQB_JOBS limits build
# parallelism (default: nproc).
ARG PQB_UID=1000
ARG PQB_GID=1000
ARG PQB_JOBS=
ARG PQB_PREFIX=/opt/pqbench
ARG PQB_REPO=/opt/pqbench-repo

# Pinned runtime environment for every process that loads the pinned OpenSSL,
# liboqs or oqs-provider (see docs/BUILD.md "Provider loading environment").
# NOTE: system libssl.so.3 has the same SONAME as the pinned libssl.so.3 but
# lacks OPENSSL_3.2.0, so LD_LIBRARY_PATH must point at the pinned lib64/.
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=${PQB_REPO}/python \
    LD_LIBRARY_PATH=${PQB_PREFIX}/openssl-3.2.0-alpha2/lib64:${PQB_PREFIX}/liboqs-0.7.2/lib \
    OPENSSL_MODULES=${PQB_PREFIX}/oqs-provider-0.4.0/lib \
    PQB_PREFIX=${PQB_PREFIX} \
    PQB_REPO=${PQB_REPO} \
    PQ_BENCH_TOOLCHAIN_PREFIX=${PQB_PREFIX}

# Ubuntu 24.04 build/runtime prerequisites. Deliberately does NOT install
# libssl-dev: the platform must build and link only against the pinned OpenSSL
# under /opt/pqbench, never the distribution OpenSSL.
# linux-tools-* (perf) is intentionally omitted: containers generally lack PMU
# access, and pqbench records perf as unavailable and continues gracefully.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        build-essential \
        cmake \
        ninja-build \
        pkg-config \
        git \
        curl \
        wget \
        ca-certificates \
        perl \
        python3 \
        python3-yaml \
        python3-numpy \
        python3-matplotlib \
        iproute2 \
        iputils-ping \
        util-linux \
        procps \
        jq \
        time \
 && rm -rf /var/lib/apt/lists/*

# Repository content. .dockerignore excludes build/, results/, logs/ and
# caches so the build context stays small and no local benchmark artifacts are
# baked into the image.
COPY . ${PQB_REPO}/

# Build the pinned toolchain from source (tarballs are downloaded and verified
# against the SHA-256 checksums pinned in scripts/build_toolchain.sh /
# VERSIONS.lock and config/toolchains.yaml), then build the C harnesses.
# Network access is required during this step for Ubuntu packages and the
# three pinned source tarballs. --check verifies the installed toolchain
# (including TLS smoke handshakes) and the harness binaries/RPATH.
RUN set -eux; \
    jobs="${PQB_JOBS:-$(nproc)}"; \
    bash scripts/build_toolchain.sh --prefix "${PQB_PREFIX}" \
        --src-dir /tmp/pqbench-src --build-dir /tmp/pqbench-build \
        --downloads-dir /tmp/pqbench-downloads --jobs "$jobs"; \
    bash scripts/build_bench.sh --jobs "$jobs"; \
    rm -rf /tmp/pqbench-src /tmp/pqbench-build /tmp/pqbench-downloads; \
    bash scripts/build_toolchain.sh --prefix "${PQB_PREFIX}" --check; \
    bash scripts/build_bench.sh --check

# Create a non-root runtime user. The Ubuntu base image ships an "ubuntu" user
# at UID/GID 1000; remove it so pqbench can own 1000:1000 by default. The
# repository (including build/ and results/) is writable by pqbench so that
# discovery, cert generation and run directories work without root.
RUN set -eux; \
    if id -u ubuntu >/dev/null 2>&1; then userdel -r ubuntu || true; fi; \
    if getent group ubuntu >/dev/null 2>&1; then groupdel ubuntu || true; fi; \
    if ! getent group "${PQB_GID}" >/dev/null 2>&1; then groupadd --gid "${PQB_GID}" pqbench; fi; \
    useradd --create-home --uid "${PQB_UID}" --gid "${PQB_GID}" --shell /bin/bash pqbench; \
    mkdir -p "${PQB_REPO}/results" "${PQB_REPO}/logs"; \
    chown -R "${PQB_UID}:${PQB_GID}" "${PQB_REPO}"

USER pqbench
WORKDIR ${PQB_REPO}

# `docker run ... <args>` maps to `python3 -m pqbench <args>`, e.g.
#   docker run --rm pqbench:dev validate --smoke
#   docker run --rm -v "$PWD/results:/opt/pqbench-repo/results" pqbench:dev run --mode validation
#   docker run --rm --entrypoint bash -it pqbench:dev
ENTRYPOINT ["python3", "-m", "pqbench"]
CMD ["--help"]
