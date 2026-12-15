#!/usr/bin/env bash
# Build the PQ KEM TLS benchmark C harnesses against the pinned toolchain.
#
# The root CMakeLists.txt produces:
#   build/bench/bin/kem_bench      (liboqs KEM harness)
#   build/bench/bin/tls_bench      (OpenSSL TLS 1.3 harness)
#   build/bench/bin/libmemcount.so (LD_PRELOAD allocation hook)
#   build/bench/build_config.txt   (resolved build configuration)
#
# Usage:
#   scripts/build_bench.sh
#   scripts/build_bench.sh --jobs 8
#   scripts/build_bench.sh --clean
#   scripts/build_bench.sh --check       # verify existing binaries only
#   scripts/build_bench.sh --configure-only
#
# The script is non-interactive, ASCII-only, and safe to call from repo root
# or by absolute path. It does not generate certificates; the orchestration
# layer owns build/certs.

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd -P)

BUILD_DIR="${PQ_BENCH_BUILD_DIR:-$REPO_ROOT/build/bench}"
BUILD_TYPE="Release"
JOBS=""
CLEAN=0
CONFIGURE_ONLY=0
ALLOW_MISSING=0
CHECK_ONLY=0
TOOLCHAIN_PREFIX="${PQ_BENCH_TOOLCHAIN_PREFIX:-/opt/pqbench}"
OPT_TOOLCHAIN_PREFIX=""
OPENSSL_ROOT=""
LIBOQS_ROOT=""
LOG=""

usage() {
    cat <<'EOF'
Usage: scripts/build_bench.sh [OPTIONS]

Configure and build the C benchmark harnesses in build/bench with CMake.

Options:
  --build-dir DIR         Build directory (default: <repo>/build/bench or
                          $PQ_BENCH_BUILD_DIR).
  --build-type TYPE       CMake build type (default: Release).
  --jobs N                Parallel build jobs (default: nproc).
  --clean                 Remove the build directory before configuring.
  --configure-only        Run CMake configure only; do not build.
  --allow-missing         Exit 0 if some harness targets are not built yet
                          (sources not present); still verifies what exists.
  --check                 Verify existing build artifacts, RPATH and linked
                          libraries without configuring or building.
  --toolchain-prefix DIR  Toolchain prefix used to derive default OpenSSL and
                          liboqs roots (default: /opt/pqbench or
                          $PQ_BENCH_TOOLCHAIN_PREFIX).
  -h, --help              Show this help.

Environment overrides:
  OPENSSL_ROOT_DIR              OpenSSL install prefix (highest priority).
  LIBOQS_ROOT                   liboqs install prefix (highest priority).
  PQ_BENCH_TOOLCHAIN_PREFIX     Base toolchain prefix.
  PQ_BENCH_OPENSSL_PREFIX       OpenSSL prefix (used if OPENSSL_ROOT_DIR unset).
  PQ_BENCH_LIBOQS_PREFIX        liboqs prefix (used if LIBOQS_ROOT unset).
  PQ_BENCH_BUILD_DIR            Build directory.
  CC                            C compiler (passed through to CMake).

The script requires the pinned toolchain built by scripts/build_toolchain.sh:
  OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0.
EOF
}

log() { printf '[build_bench] %s\n' "$*"; }
die() { printf '[FAIL] %s\n' "$*" >&2; exit 1; }
usage_die() { printf '[FAIL] %s\n' "$*" >&2; exit 2; }
fail() { printf '[FAIL] %s\n' "$*" >&2; return 1; }
ok() { printf '[ OK ] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; }

run_logged() {
    printf '+ %s\n' "$*"
    if [ -n "$LOG" ]; then
        "$@" 2>&1 | tee -a "$LOG"
    else
        "$@"
    fi
}

safe_rm_rf() {
    local target="${1:-}"
    case "$target" in
        ""|"/"|"$HOME"|"$REPO_ROOT") die "refusing to remove unsafe path: '$target'" ;;
    esac
    if [ -e "$target" ]; then
        log "removing $target"
        rm -rf -- "$target"
    fi
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --build-dir) [ "$#" -ge 2 ] || usage_die "--build-dir requires a value"; BUILD_DIR="$2"; shift 2 ;;
        --build-type) [ "$#" -ge 2 ] || usage_die "--build-type requires a value"; BUILD_TYPE="$2"; shift 2 ;;
        --jobs) [ "$#" -ge 2 ] || usage_die "--jobs requires a value"; JOBS="$2"; shift 2 ;;
        --clean) CLEAN=1; shift ;;
        --configure-only) CONFIGURE_ONLY=1; shift ;;
        --allow-missing) ALLOW_MISSING=1; shift ;;
        --check) CHECK_ONLY=1; shift ;;
        --toolchain-prefix) [ "$#" -ge 2 ] || usage_die "--toolchain-prefix requires a value"; OPT_TOOLCHAIN_PREFIX="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) usage_die "unknown option: $1 (use --help)" ;;
    esac
done

[ -n "$JOBS" ] || JOBS=$(nproc 2>/dev/null || echo 1)
case "$JOBS" in
    ''|*[!0-9]*) usage_die "--jobs must be a positive integer" ;;
esac
[ "$JOBS" -ge 1 ] || usage_die "--jobs must be >= 1"

case "$BUILD_DIR" in
    /*) : ;;
    *) BUILD_DIR="$REPO_ROOT/$BUILD_DIR" ;;
esac

if [ -n "$OPT_TOOLCHAIN_PREFIX" ]; then TOOLCHAIN_PREFIX="$OPT_TOOLCHAIN_PREFIX"; fi
if [ -n "${OPENSSL_ROOT_DIR:-}" ]; then
    OPENSSL_ROOT="$OPENSSL_ROOT_DIR"
elif [ -n "${PQ_BENCH_OPENSSL_PREFIX:-}" ]; then
    OPENSSL_ROOT="$PQ_BENCH_OPENSSL_PREFIX"
else
    OPENSSL_ROOT="$TOOLCHAIN_PREFIX/openssl-3.2.0-alpha2"
fi
if [ -n "${LIBOQS_ROOT:-}" ]; then
    LIBOQS_ROOT="${LIBOQS_ROOT}"
elif [ -n "${PQ_BENCH_LIBOQS_PREFIX:-}" ]; then
    LIBOQS_ROOT="$PQ_BENCH_LIBOQS_PREFIX"
else
    LIBOQS_ROOT="$TOOLCHAIN_PREFIX/liboqs-0.7.2"
fi

OPENSSL_LIB="$OPENSSL_ROOT/lib64"
if [ ! -d "$OPENSSL_LIB" ]; then OPENSSL_LIB="$OPENSSL_ROOT/lib"; fi
LIBOQS_LIB="$LIBOQS_ROOT/lib"
if [ ! -d "$LIBOQS_LIB" ] && [ -d "$LIBOQS_ROOT/lib64" ]; then LIBOQS_LIB="$LIBOQS_ROOT/lib64"; fi

BIN_DIR="$BUILD_DIR/bin"
BUILD_CONFIG="$BUILD_DIR/build_config.txt"
ARTIFACTS=(kem_bench tls_bench libmemcount.so)

print_env() {
    printf '  OpenSSL root : %s (lib: %s)\n' "$OPENSSL_ROOT" "$OPENSSL_LIB"
    printf '  liboqs root  : %s (lib: %s)\n' "$LIBOQS_ROOT" "$LIBOQS_LIB"
    printf '  build dir    : %s\n' "$BUILD_DIR"
    printf '  outputs      : %s/{kem_bench,tls_bench,libmemcount.so}\n' "$BIN_DIR"
    printf '  config dump  : %s\n' "$BUILD_CONFIG"
}

require_toolchain() {
    local missing=0
    if [ ! -x "$OPENSSL_ROOT/bin/openssl" ] || [ ! -f "$OPENSSL_ROOT/include/openssl/ssl.h" ]; then
        printf '[FAIL] pinned OpenSSL not found under %s (bin/openssl + include/openssl/ssl.h)\n' "$OPENSSL_ROOT" >&2
        missing=1
    fi
    if [ ! -f "$LIBOQS_ROOT/include/oqs/oqs.h" ] || [ ! -e "$LIBOQS_LIB/liboqs.so" ]; then
        printf '[FAIL] pinned liboqs not found under %s (include/oqs/oqs.h + lib/liboqs.so)\n' "$LIBOQS_ROOT" >&2
        missing=1
    fi
    if [ "$missing" -ne 0 ]; then
        printf '        Build the toolchain first: scripts/build_toolchain.sh\n' >&2
        printf '        Or point OPENSSL_ROOT_DIR / LIBOQS_ROOT (or --toolchain-prefix) at an existing install.\n' >&2
        return 1
    fi
    return 0
}

# Check one ELF artifact: executable/shared object, RPATH/RUNPATH, and that
# ldd resolves the pinned libraries rather than same-SONAME system OpenSSL.
verify_artifact() {
    local name="$1" path="$BIN_DIR/$1"
    local expect_ssl="$2" expect_oqs="$3"
    if [ ! -e "$path" ]; then fail "artifact missing: $path"; return 1; fi
    if [ ! -x "$path" ]; then fail "artifact is not executable: $path"; return 1; fi
    local rpath
    rpath=$(readelf -d "$path" 2>/dev/null | grep -E 'RPATH|RUNPATH' | sed 's/.*\[//; s/\]//' || true)
    if [ -z "$rpath" ]; then
        fail "$name has no RPATH/RUNPATH (run scripts must set LD_LIBRARY_PATH=$OPENSSL_LIB:$LIBOQS_LIB)"
        return 1
    fi
    local lddout
    lddout=$(env -u LD_LIBRARY_PATH ldd "$path" 2>&1 || true)
    if printf '%s\n' "$lddout" | grep -q 'not found'; then
        fail "$name has unresolved shared libraries: $(printf '%s\n' "$lddout" | grep 'not found' | tr '\n' ' ')"
        return 1
    fi
    if printf '%s\n' "$lddout" | grep -qE '/lib/x86_64-linux-gnu/lib(ssl|crypto)\.so'; then
        fail "$name resolves system OpenSSL instead of the pinned build: $(printf '%s\n' "$lddout" | grep -E 'lib(ssl|crypto)\.so' | tr '\n' ' ')"
        return 1
    fi
    if [ "$expect_ssl" = "1" ]; then
        if ! printf '%s\n' "$lddout" | grep -q "$OPENSSL_LIB/libssl.so.3"; then
            fail "$name does not resolve pinned libssl: $(printf '%s\n' "$lddout" | grep libssl || true)"
            return 1
        fi
        if ! printf '%s\n' "$lddout" | grep -q "$OPENSSL_LIB/libcrypto.so.3"; then
            fail "$name does not resolve pinned libcrypto: $(printf '%s\n' "$lddout" | grep libcrypto || true)"
            return 1
        fi
    fi
    if [ "$expect_oqs" = "1" ]; then
        if ! printf '%s\n' "$lddout" | grep -q "$LIBOQS_LIB/liboqs.so"; then
            fail "$name does not resolve pinned liboqs: $(printf '%s\n' "$lddout" | grep liboqs || true)"
            return 1
        fi
        if ! printf '%s\n' "$lddout" | grep -q "$OPENSSL_LIB/libcrypto.so.3"; then
            fail "$name does not resolve pinned libcrypto: $(printf '%s\n' "$lddout" | grep libcrypto || true)"
            return 1
        fi
    fi
    printf '[ OK ] %-14s RPATH=%s\n' "$name" "$rpath"
    printf '        %s\n' "$(printf '%s\n' "$lddout" | grep -E 'lib(ssl|crypto|oqs)\.so' | sed 's/^[[:space:]]*//' | tr '\n' ' ')"
    return 0
}

verify_build() {
    local missing=0 missing_names="" a rc=0
    for a in "${ARTIFACTS[@]}"; do
        if [ ! -e "$BIN_DIR/$a" ]; then
            missing=$((missing + 1))
            missing_names="$missing_names $a"
        fi
    done
    if [ "$missing" -ne 0 ]; then
        if [ "$ALLOW_MISSING" -eq 1 ] || [ "$CONFIGURE_ONLY" -eq 1 ]; then
            warn "not built yet (sources or targets missing):$missing_names"
            return 0
        fi
        printf '[FAIL] missing build artifacts under %s:%s\n' "$BIN_DIR" "$missing_names" >&2
        printf '        Expected targets: build/bench/bin/{kem_bench,tls_bench,libmemcount.so}.\n' >&2
        printf '        If src/kem_bench or src/tls_bench has no .c files yet, the root CMakeLists.txt skips that target.\n' >&2
        printf '        Re-run after harness sources land, or use --allow-missing / --configure-only.\n' >&2
        return 1
    fi
    if [ ! -f "$BUILD_CONFIG" ]; then
        fail "build configuration dump missing: $BUILD_CONFIG"
        return 1
    fi
    printf 'Build configuration (%s):\n' "$BUILD_CONFIG"
    sed 's/^/  /' "$BUILD_CONFIG"
    if [ -e "$BIN_DIR/tls_bench" ]; then verify_artifact tls_bench 1 0 || rc=1; fi
    if [ -e "$BIN_DIR/kem_bench" ]; then verify_artifact kem_bench 0 1 || rc=1; fi
    if [ -e "$BIN_DIR/libmemcount.so" ]; then verify_artifact libmemcount.so 0 0 || rc=1; fi
    if [ "$rc" -ne 0 ]; then return 1; fi
    printf '[ OK ] all harness artifacts verified against pinned OpenSSL/liboqs (no system OpenSSL)\n'
    return 0
}

if [ "$CHECK_ONLY" -eq 1 ]; then
    printf 'Verifying harness build (check-only, no build)\n'
    print_env
    if [ ! -d "$BUILD_DIR" ]; then
        die "build directory does not exist: $BUILD_DIR (run scripts/build_bench.sh first)"
    fi
    verify_build
    exit $?
fi

if [ "$CLEAN" -eq 1 ]; then
    safe_rm_rf "$BUILD_DIR"
fi

require_toolchain || exit 1

mkdir -p "$BUILD_DIR"
LOG="$BUILD_DIR/build.log"
printf '\n===== %s build_bench start (type=%s jobs=%s) =====\n' "$(date -Is)" "$BUILD_TYPE" "$JOBS" >>"$LOG"

print_env

if [ "$CONFIGURE_ONLY" -eq 1 ]; then
    rm -f "$BIN_DIR/kem_bench" "$BIN_DIR/tls_bench" "$BIN_DIR/libmemcount.so" 2>/dev/null || true
fi

cmake_args=(
    -S "$REPO_ROOT"
    -B "$BUILD_DIR"
    "-DCMAKE_BUILD_TYPE=$BUILD_TYPE"
    "-DOPENSSL_ROOT_DIR=$OPENSSL_ROOT"
    "-DLIBOQS_ROOT=$LIBOQS_ROOT"
    "-DCMAKE_PREFIX_PATH=$OPENSSL_ROOT;$LIBOQS_ROOT;$LIBOQS_ROOT/lib/cmake/liboqs"
)
if [ -f "$LIBOQS_ROOT/lib/cmake/liboqs/liboqsConfig.cmake" ]; then
    cmake_args+=("-Dliboqs_DIR=$LIBOQS_ROOT/lib/cmake/liboqs")
fi
# Prefer Ninja for fresh build directories. If a CMake cache already exists,
# reuse the generator recorded there (e.g. Unix Makefiles from an earlier
# manual configure) instead of tripping CMake's generator-mismatch error.
if [ ! -f "$BUILD_DIR/CMakeCache.txt" ] && command -v ninja >/dev/null 2>&1; then
    cmake_args+=(-G Ninja)
fi

log "configuring with CMake"
run_logged cmake "${cmake_args[@]}"

if [ ! -f "$BUILD_CONFIG" ]; then
    die "CMake configure succeeded but did not write $BUILD_CONFIG"
fi

if [ "$CONFIGURE_ONLY" -eq 1 ]; then
    printf 'CMake configure complete (configure-only).\n'
    printf '  config dump: %s\n' "$BUILD_CONFIG"
    sed 's/^/  /' "$BUILD_CONFIG"
    exit 0
fi

log "building with -j$JOBS (log: $LOG)"
run_logged cmake --build "$BUILD_DIR" --parallel "$JOBS"

verify_build || exit 1

printf '\nHarness build complete.\n'
printf '  binaries : %s/{kem_bench,tls_bench,libmemcount.so}\n' "$BIN_DIR"
printf '  config   : %s\n' "$BUILD_CONFIG"
printf '  build log: %s\n' "$LOG"
printf '\nRuntime environment for harnesses and OpenSSL tools:\n'
printf '  export LD_LIBRARY_PATH="%s:%s${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\n' "$OPENSSL_LIB" "$LIBOQS_LIB"
printf '  export OPENSSL_MODULES="%s"\n' "$TOOLCHAIN_PREFIX/oqs-provider-0.4.0/lib"
