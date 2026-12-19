#!/usr/bin/env bash
# Reproducible pinned toolchain build for the PQ KEM TLS benchmark platform.
#
# Default profile (the only profile pinned by this repository):
#   OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0
#
# The script can:
#   * build the three components from clean pinned sources (git checkout or
#     SHA256-verified release tarball), install them under a prefix, and
#     validate the result; or
#   * verify an existing installation without building (--check).
#
# It is non-interactive, ASCII-only, has no sudo/root assumptions, and is
# safe to call from Docker builds as well as from a WSL2 or Linux shell.
# Paths may contain non-ASCII characters; invoke from the repo root or by
# absolute path.
#
# Examples:
#   scripts/build_toolchain.sh
#   scripts/build_toolchain.sh --profile oqs-3.2.0-alpha2__oqsprov-0.4.0 --jobs 8
#   scripts/build_toolchain.sh --check
#   scripts/build_toolchain.sh --check --no-smoke
#   scripts/build_toolchain.sh --clean --prefix /opt/pqbench
#
# Exit codes: 0 success, 1 build/verification failure, 2 usage/config error.

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd -P)

DEFAULT_PROFILE="oqs-3.2.0-alpha2__oqsprov-0.4.0"

# ---------------------------------------------------------------------------
# Pinned default profile (must match config/toolchains.yaml and VERSIONS.lock)
# ---------------------------------------------------------------------------
OPENSSL_VERSION="3.2.0-alpha2"
OPENSSL_TAG="openssl-3.2.0-alpha2"
OPENSSL_COMMIT="1e6b4baf546f46211e4f5c389c961d9878bbd198"
OPENSSL_SOURCE_URL="https://github.com/openssl/openssl.git"
OPENSSL_ARCHIVE_URL="https://github.com/openssl/openssl/archive/refs/tags/openssl-3.2.0-alpha2.tar.gz"
OPENSSL_ARCHIVE_SHA256="acc5b9bf577a989543301a584df9d1c235004157bc90b5e69b4d74b4dbee0411"

LIBOQS_VERSION="0.7.2"
LIBOQS_TAG="0.7.2"
LIBOQS_COMMIT="ea44f391fd8f43dad6d42026e5c631f82e561a5a"
LIBOQS_SOURCE_URL="https://github.com/open-quantum-safe/liboqs.git"
LIBOQS_ARCHIVE_URL="https://github.com/open-quantum-safe/liboqs/archive/refs/tags/0.7.2.tar.gz"
LIBOQS_ARCHIVE_SHA256="8432209a3dc7d96af03460fc161676c89e14fca5aaa588a272eb43992b53de76"

OQS_PROVIDER_VERSION="0.4.0"
OQS_PROVIDER_TAG="0.4.0"
OQS_PROVIDER_COMMIT="3f3d8a8cf331c73a26fe93a598273997cb54eb4f"
OQS_PROVIDER_SOURCE_URL="https://github.com/open-quantum-safe/oqs-provider.git"
OQS_PROVIDER_ARCHIVE_URL="https://github.com/open-quantum-safe/oqs-provider/archive/refs/tags/0.4.0.tar.gz"
OQS_PROVIDER_ARCHIVE_SHA256="ffe0510fd5b41395cbaa80765b6fb06fb87e11fa7339cd65543c39b96292e883"

# Expected inventory for the pinned profile (validated by --check):
#   liboqs KEMs: 44 (incl. 10 Classic-McEliece); provider EVP KEMs: 91
#   (34 pure + 57 hybrid; x448_bikel3 is a KEM but not a TLS group);
#   provider TLS-GROUP capability: 90 (34 pure + 56 hybrid).
EXPECTED_LIBOQS_KEM_COUNT="44"
EXPECTED_PROVIDER_KEM_COUNT="91"
EXPECTED_TLS_GROUP_COUNT="90"

# ---------------------------------------------------------------------------
# Defaults (all overridable by options or environment; PQ_BENCH_* names
# follow docs/DESIGN_SPEC.md section 3)
# ---------------------------------------------------------------------------
TOOLCHAIN_PREFIX="${PQ_BENCH_TOOLCHAIN_PREFIX:-/opt/pqbench}"
SRC_DIR="${PQ_BENCH_SRC_DIR:-$HOME/pqbench/src}"
BUILD_ROOT="${PQ_BENCH_BUILD_ROOT:-$HOME/pqbench/build}"
DOWNLOADS_DIR="${PQ_BENCH_DOWNLOADS_DIR:-$HOME/pqbench/downloads}"
LOG_DIR=""
JOBS=""
PROFILE="$DEFAULT_PROFILE"
OPT_PREFIX=""
PREFIX_SET=0
CLEAN=0
FORCE=0
RESET_SOURCES=0
NO_DOWNLOAD=0
CHECK_ONLY=0
SMOKE=1
SKIP_OPENSSL=0
SKIP_LIBOQS=0
SKIP_PROVIDER=0
CC_BIN="${CC:-gcc}"

OPENSSL_PREFIX=""
LIBOQS_PREFIX=""
OQS_PROVIDER_PREFIX=""
OPENSSL_LIB_DIR=""
OPENSSL_MODULES_DIR=""
LIBOQS_LIB_DIR=""
PROVIDER_LIB_DIR=""
OPENSSL_SRC=""
LIBOQS_SRC=""
PROVIDER_SRC=""
OPENSSL_BUILD=""
LIBOQS_BUILD=""
PROVIDER_BUILD=""

CLEANUP_DIRS=()

usage() {
    cat <<'EOF'
Usage: scripts/build_toolchain.sh [OPTIONS]

Build and/or verify the pinned toolchain:
  OpenSSL 3.2.0-alpha2 + liboqs 0.7.2 + oqs-provider 0.4.0.

Options:
  --profile NAME        Toolchain profile from config/toolchains.yaml.
                        Default: oqs-3.2.0-alpha2__oqsprov-0.4.0 (built-in pins).
  --prefix DIR          Toolchain install prefix (default: /opt/pqbench or
                        $PQ_BENCH_TOOLCHAIN_PREFIX).
  --src-dir DIR         Source root (default: $HOME/pqbench/src or $PQ_BENCH_SRC_DIR).
  --build-dir DIR       Build root (default: $HOME/pqbench/build or $PQ_BENCH_BUILD_ROOT).
  --downloads-dir DIR   Cached tarball directory (default: $HOME/pqbench/downloads
                        or $PQ_BENCH_DOWNLOADS_DIR).
  --log-dir DIR         Log directory (default: <prefix>/logs).
  --jobs N              Parallel build jobs (default: nproc).
  --clean               Remove selected install prefixes and build dirs first,
                        then rebuild from pinned sources.
  --force               Rebuild selected components even if already installed.
  --reset-sources       Check out the pinned commit in existing git source trees
                        if they are at a different commit (destructive to local
                        changes in those source trees).
  --no-download         Never download tarballs; require cached tarballs or
                        existing source trees.
  --check               Verify-only mode: check versions, provider load, KEM
                        inventory, TLS-GROUP capability count and (unless
                        --no-smoke) real TLS 1.3 handshakes. Builds nothing.
  --no-smoke            With --check, skip TLS handshake smoke tests.
  --skip-openssl        Do not build/verify OpenSSL.
  --skip-liboqs         Do not build/verify liboqs.
  --skip-provider       Do not build/verify oqs-provider.
  -h, --help            Show this help.

Environment overrides:
  PQ_BENCH_TOOLCHAIN_PREFIX, PQ_BENCH_OPENSSL_PREFIX, PQ_BENCH_LIBOQS_PREFIX,
  PQ_BENCH_OQS_PROVIDER_PREFIX, PQ_BENCH_SRC_DIR, PQ_BENCH_BUILD_ROOT,
  PQ_BENCH_DOWNLOADS_DIR, CC.

The script installs:
  <prefix>/openssl-<version>            (libs in lib64/, modules in lib64/ossl-modules/)
  <prefix>/liboqs-<version>             (lib/liboqs.so.*)
  <prefix>/oqs-provider-<version>/lib/oqsprovider.so
  <prefix>/openssl-<version>/lib64/ossl-modules/oqsprovider.so
  <prefix>/oqs-provider-<version>/oqs.cnf   (optional auto-load config)
  <prefix>/logs/                        (build logs and TLS group inventory)
EOF
}

log() { printf '[build_toolchain] %s\n' "$*"; }
info() { printf '  %s\n' "$*"; }
ok() { printf '[ OK ] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; }
die() { printf '[FAIL] %s\n' "$*" >&2; exit 1; }
usage_die() { printf '[FAIL] %s\n' "$*" >&2; exit 2; }
fail() { printf '[FAIL] %s\n' "$*" >&2; return 1; }

cleanup() {
    local d
    for d in "${CLEANUP_DIRS[@]:-}"; do
        if [ -n "$d" ] && [ -d "$d" ]; then rm -rf -- "$d"; fi
    done
}
trap cleanup EXIT

safe_rm_rf() {
    local target="${1:-}"
    case "$target" in
        ""|"/"|"$HOME"|"$REPO_ROOT")
            die "refusing to remove unsafe path: '$target'"
            ;;
    esac
    if [ -d "$target" ] || [ -e "$target" ]; then
        log "removing $target"
        rm -rf -- "$target"
    fi
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --profile) [ "$#" -ge 2 ] || usage_die "--profile requires a value"; PROFILE="$2"; shift 2 ;;
        --prefix) [ "$#" -ge 2 ] || usage_die "--prefix requires a value"; OPT_PREFIX="$2"; PREFIX_SET=1; shift 2 ;;
        --src-dir) [ "$#" -ge 2 ] || usage_die "--src-dir requires a value"; SRC_DIR="$2"; shift 2 ;;
        --build-dir) [ "$#" -ge 2 ] || usage_die "--build-dir requires a value"; BUILD_ROOT="$2"; shift 2 ;;
        --downloads-dir) [ "$#" -ge 2 ] || usage_die "--downloads-dir requires a value"; DOWNLOADS_DIR="$2"; shift 2 ;;
        --log-dir) [ "$#" -ge 2 ] || usage_die "--log-dir requires a value"; LOG_DIR="$2"; shift 2 ;;
        --jobs) [ "$#" -ge 2 ] || usage_die "--jobs requires a value"; JOBS="$2"; shift 2 ;;
        --clean) CLEAN=1; shift ;;
        --force) FORCE=1; shift ;;
        --reset-sources) RESET_SOURCES=1; shift ;;
        --no-download) NO_DOWNLOAD=1; shift ;;
        --check) CHECK_ONLY=1; shift ;;
        --no-smoke) SMOKE=0; shift ;;
        --skip-openssl) SKIP_OPENSSL=1; shift ;;
        --skip-liboqs) SKIP_LIBOQS=1; shift ;;
        --skip-provider) SKIP_PROVIDER=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage_die "unknown option: $1 (use --help)" ;;
    esac
done

[ -n "$JOBS" ] || JOBS=$(nproc 2>/dev/null || echo 1)
case "$JOBS" in
    ''|*[!0-9]*) usage_die "--jobs must be a positive integer" ;;
esac
[ "$JOBS" -ge 1 ] || usage_die "--jobs must be >= 1"

# ---------------------------------------------------------------------------
# Profile resolution
# ---------------------------------------------------------------------------
load_profile() {
    local name="$1"
    local cfg="$REPO_ROOT/config/toolchains.yaml"
    [ -f "$cfg" ] || usage_die "profile config not found: $cfg"
    command -v python3 >/dev/null 2>&1 || \
        usage_die "python3 is required to read --profile '$name' from $cfg (the default profile uses built-in pins and needs no Python)"
    local out
    if ! out=$(python3 - "$cfg" "$name" <<'PY'
import sys
try:
    import yaml
except Exception as exc:
    sys.stderr.write("PyYAML is required for non-default profiles: %s\n" % exc)
    sys.exit(3)
path, name = sys.argv[1], sys.argv[2]
with open(path, "r", encoding="utf-8") as fh:
    data = yaml.safe_load(fh) or {}
prof = (data.get("profiles") or {}).get(name)
if not isinstance(prof, dict):
    sys.stderr.write("unknown profile: %s\n" % name)
    sys.exit(2)

def get(obj, *keys):
    cur = obj
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return ""
        cur = cur[key]
    return "" if cur is None else str(cur)

fields = {
    "P_TOOLCHAIN_PREFIX": get(prof, "toolchain_prefix"),
    "P_OPENSSL_VERSION": get(prof, "openssl", "version"),
    "P_OPENSSL_TAG": get(prof, "openssl", "tag"),
    "P_OPENSSL_COMMIT": get(prof, "openssl", "commit"),
    "P_OPENSSL_SOURCE_URL": get(prof, "openssl", "source_url"),
    "P_OPENSSL_ARCHIVE_URL": get(prof, "openssl", "archive_url"),
    "P_OPENSSL_ARCHIVE_SHA256": get(prof, "openssl", "archive_sha256"),
    "P_OPENSSL_PREFIX": get(prof, "openssl", "prefix"),
    "P_LIBOQS_VERSION": get(prof, "liboqs", "version"),
    "P_LIBOQS_TAG": get(prof, "liboqs", "tag"),
    "P_LIBOQS_COMMIT": get(prof, "liboqs", "commit"),
    "P_LIBOQS_SOURCE_URL": get(prof, "liboqs", "source_url"),
    "P_LIBOQS_ARCHIVE_URL": get(prof, "liboqs", "archive_url"),
    "P_LIBOQS_ARCHIVE_SHA256": get(prof, "liboqs", "archive_sha256"),
    "P_LIBOQS_PREFIX": get(prof, "liboqs", "prefix"),
    "P_OQS_PROVIDER_VERSION": get(prof, "oqs_provider", "version"),
    "P_OQS_PROVIDER_TAG": get(prof, "oqs_provider", "tag"),
    "P_OQS_PROVIDER_COMMIT": get(prof, "oqs_provider", "commit"),
    "P_OQS_PROVIDER_SOURCE_URL": get(prof, "oqs_provider", "source_url"),
    "P_OQS_PROVIDER_ARCHIVE_URL": get(prof, "oqs_provider", "archive_url"),
    "P_OQS_PROVIDER_ARCHIVE_SHA256": get(prof, "oqs_provider", "archive_sha256"),
    "P_OQS_PROVIDER_PREFIX": get(prof, "oqs_provider", "prefix"),
}
for key, value in fields.items():
    print("%s=%s" % (key, value.replace("\n", " ").strip()))
PY
    ); then
        usage_die "failed to load profile '$name' from $cfg"
    fi
    local key val
    while IFS='=' read -r key val; do
        case "$key" in
            P_TOOLCHAIN_PREFIX) TOOLCHAIN_PREFIX="$val" ;;
            P_OPENSSL_VERSION) OPENSSL_VERSION="$val" ;;
            P_OPENSSL_TAG) OPENSSL_TAG="$val" ;;
            P_OPENSSL_COMMIT) OPENSSL_COMMIT="$val" ;;
            P_OPENSSL_SOURCE_URL) OPENSSL_SOURCE_URL="$val" ;;
            P_OPENSSL_ARCHIVE_URL) OPENSSL_ARCHIVE_URL="$val" ;;
            P_OPENSSL_ARCHIVE_SHA256) OPENSSL_ARCHIVE_SHA256="$val" ;;
            P_OPENSSL_PREFIX) OPENSSL_PREFIX="$val" ;;
            P_LIBOQS_VERSION) LIBOQS_VERSION="$val" ;;
            P_LIBOQS_TAG) LIBOQS_TAG="$val" ;;
            P_LIBOQS_COMMIT) LIBOQS_COMMIT="$val" ;;
            P_LIBOQS_SOURCE_URL) LIBOQS_SOURCE_URL="$val" ;;
            P_LIBOQS_ARCHIVE_URL) LIBOQS_ARCHIVE_URL="$val" ;;
            P_LIBOQS_ARCHIVE_SHA256) LIBOQS_ARCHIVE_SHA256="$val" ;;
            P_LIBOQS_PREFIX) LIBOQS_PREFIX="$val" ;;
            P_OQS_PROVIDER_VERSION) OQS_PROVIDER_VERSION="$val" ;;
            P_OQS_PROVIDER_TAG) OQS_PROVIDER_TAG="$val" ;;
            P_OQS_PROVIDER_COMMIT) OQS_PROVIDER_COMMIT="$val" ;;
            P_OQS_PROVIDER_SOURCE_URL) OQS_PROVIDER_SOURCE_URL="$val" ;;
            P_OQS_PROVIDER_ARCHIVE_URL) OQS_PROVIDER_ARCHIVE_URL="$val" ;;
            P_OQS_PROVIDER_ARCHIVE_SHA256) OQS_PROVIDER_ARCHIVE_SHA256="$val" ;;
            P_OQS_PROVIDER_PREFIX) OQS_PROVIDER_PREFIX="$val" ;;
            *) : ;;
        esac
    done <<< "$out"
    local var
    for var in OPENSSL_VERSION OPENSSL_TAG OPENSSL_COMMIT OPENSSL_ARCHIVE_URL \
               OPENSSL_ARCHIVE_SHA256 LIBOQS_VERSION LIBOQS_TAG LIBOQS_COMMIT \
               LIBOQS_ARCHIVE_URL LIBOQS_ARCHIVE_SHA256 OQS_PROVIDER_VERSION \
               OQS_PROVIDER_TAG OQS_PROVIDER_COMMIT OQS_PROVIDER_ARCHIVE_URL \
               OQS_PROVIDER_ARCHIVE_SHA256; do
        if [ -z "${!var:-}" ]; then
            usage_die "profile '$name' does not pin required field '$var' (profile may be a template)"
        fi
    done
    [ -n "$TOOLCHAIN_PREFIX" ] || TOOLCHAIN_PREFIX="/opt/pqbench"
    [ -n "$OPENSSL_PREFIX" ] || OPENSSL_PREFIX="$TOOLCHAIN_PREFIX/openssl-$OPENSSL_VERSION"
    [ -n "$LIBOQS_PREFIX" ] || LIBOQS_PREFIX="$TOOLCHAIN_PREFIX/liboqs-$LIBOQS_VERSION"
    [ -n "$OQS_PROVIDER_PREFIX" ] || OQS_PROVIDER_PREFIX="$TOOLCHAIN_PREFIX/oqs-provider-$OQS_PROVIDER_VERSION"
}

if [ "$PROFILE" != "$DEFAULT_PROFILE" ]; then
    load_profile "$PROFILE"
    if [ "$PREFIX_SET" -eq 1 ]; then
        TOOLCHAIN_PREFIX="$OPT_PREFIX"
        OPENSSL_PREFIX="$TOOLCHAIN_PREFIX/openssl-$OPENSSL_VERSION"
        LIBOQS_PREFIX="$TOOLCHAIN_PREFIX/liboqs-$LIBOQS_VERSION"
        OQS_PROVIDER_PREFIX="$TOOLCHAIN_PREFIX/oqs-provider-$OQS_PROVIDER_VERSION"
    fi
    # Non-default profiles are not checked against the default inventory.
    EXPECTED_LIBOQS_KEM_COUNT=""
    EXPECTED_PROVIDER_KEM_COUNT=""
    EXPECTED_TLS_GROUP_COUNT=""
else
    if [ "$PREFIX_SET" -eq 1 ]; then TOOLCHAIN_PREFIX="$OPT_PREFIX"; fi
    OPENSSL_PREFIX="$TOOLCHAIN_PREFIX/openssl-$OPENSSL_VERSION"
    LIBOQS_PREFIX="$TOOLCHAIN_PREFIX/liboqs-$LIBOQS_VERSION"
    OQS_PROVIDER_PREFIX="$TOOLCHAIN_PREFIX/oqs-provider-$OQS_PROVIDER_VERSION"
fi

# Explicit per-component environment overrides win.
[ -n "${PQ_BENCH_OPENSSL_PREFIX:-}" ] && OPENSSL_PREFIX="$PQ_BENCH_OPENSSL_PREFIX"
[ -n "${PQ_BENCH_LIBOQS_PREFIX:-}" ] && LIBOQS_PREFIX="$PQ_BENCH_LIBOQS_PREFIX"
[ -n "${PQ_BENCH_OQS_PROVIDER_PREFIX:-}" ] && OQS_PROVIDER_PREFIX="$PQ_BENCH_OQS_PROVIDER_PREFIX"
if [ -n "${PQ_BENCH_EXPECTED_KEM_COUNT:-}" ]; then EXPECTED_PROVIDER_KEM_COUNT="$PQ_BENCH_EXPECTED_KEM_COUNT"; fi
if [ -n "${PQ_BENCH_EXPECTED_TLS_GROUP_COUNT:-}" ]; then EXPECTED_TLS_GROUP_COUNT="$PQ_BENCH_EXPECTED_TLS_GROUP_COUNT"; fi

# Layout derived from the resolved prefixes.
OPENSSL_LIB_DIR="$OPENSSL_PREFIX/lib64"
OPENSSL_MODULES_DIR="$OPENSSL_LIB_DIR/ossl-modules"
LIBOQS_LIB_DIR="$LIBOQS_PREFIX/lib"
PROVIDER_LIB_DIR="$OQS_PROVIDER_PREFIX/lib"
OPENSSL_SRC="$SRC_DIR/openssl"
LIBOQS_SRC="$SRC_DIR/liboqs-$LIBOQS_VERSION"
PROVIDER_SRC="$SRC_DIR/oqs-provider-$OQS_PROVIDER_VERSION"
OPENSSL_BUILD="$BUILD_ROOT/openssl-$OPENSSL_VERSION"
LIBOQS_BUILD="$BUILD_ROOT/liboqs-$LIBOQS_VERSION"
PROVIDER_BUILD="$BUILD_ROOT/oqs-provider-$OQS_PROVIDER_VERSION"
PROBE_DIR="$BUILD_ROOT/probes"
[ -n "$LOG_DIR" ] || LOG_DIR="$TOOLCHAIN_PREFIX/logs"
OPENSSL_BIN="$OPENSSL_PREFIX/bin/openssl"
LOG_FILE="$LOG_DIR/build_toolchain.log"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
OPENSSL_ENV_PATH="$OPENSSL_LIB_DIR:$LIBOQS_LIB_DIR"

run_logged() {
    local logfile="$1"; shift
    printf '[%s] %s\n' "$(date -Is)" "$*" >>"$logfile"
    if ! "$@" >>"$logfile" 2>&1; then
        printf '[FAIL] command failed (log: %s): %s\n' "$logfile" "$*" >&2
        tail -n 40 "$logfile" >&2 || true
        exit 1
    fi
}

run_logged_in() {
    local dir="$1" logfile="$2"; shift 2
    printf '[%s] (cd %s && %s)\n' "$(date -Is)" "$dir" "$*" >>"$logfile"
    if ! ( cd "$dir" && "$@" ) >>"$logfile" 2>&1; then
        printf '[FAIL] command failed (log: %s): %s\n' "$logfile" "$*" >&2
        tail -n 40 "$logfile" >&2 || true
        exit 1
    fi
}

run_openssl() {
    LD_LIBRARY_PATH="$OPENSSL_LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$OPENSSL_BIN" "$@"
}

wait_pid() {
    local pid="$1" i
    for i in $(seq 1 200); do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.05
    done
    if kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null || true
        sleep 0.1
        kill -9 "$pid" 2>/dev/null || true
    fi
    wait "$pid" 2>/dev/null
}

free_port() {
    local p=""
    if command -v python3 >/dev/null 2>&1; then
        p=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()' 2>/dev/null || true)
    fi
    if [ -z "$p" ]; then p=$(( 20000 + (RANDOM % 20000) )); fi
    printf '%s\n' "$p"
}

sha256_file() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        die "sha256sum/shasum not found; cannot verify tarballs"
    fi
}

# ---------------------------------------------------------------------------
# Source acquisition and pin verification
# ---------------------------------------------------------------------------
check_git_source() {
    local name="$1" dir="$2" commit="$3"
    if [ -d "$dir/.git" ]; then
        local actual
        actual=$(git -c safe.directory='*' -C "$dir" rev-parse HEAD 2>/dev/null || true)
        if [ "$actual" = "$commit" ]; then
            ok "$name source at pinned commit $commit ($dir)"
            return 0
        fi
        if [ -z "${RESET_SOURCES:-}" ] || [ "$RESET_SOURCES" -ne 1 ]; then
            fail "$name source $dir is at commit '${actual:-unknown}', expected $commit; use --reset-sources, remove the directory, or choose another --src-dir"
            return 1
        fi
        log "$name source $dir at '${actual:-unknown}'; resetting to pinned commit $commit (--reset-sources)"
        if [ "$NO_DOWNLOAD" -eq 0 ] && ! git -c safe.directory='*' -C "$dir" fetch --tags --quiet origin >>"$LOG_FILE" 2>&1; then
            warn "$name: git fetch failed; trying local checkout of $commit"
        fi
        if ! git -c safe.directory='*' -C "$dir" checkout --force --detach "$commit" >>"$LOG_FILE" 2>&1; then
            fail "$name: could not check out pinned commit $commit in $dir"
            return 1
        fi
        actual=$(git -c safe.directory='*' -C "$dir" rev-parse HEAD 2>/dev/null || true)
        if [ "$actual" != "$commit" ]; then
            fail "$name: reset failed (now at '${actual:-unknown}', expected $commit)"
            return 1
        fi
        ok "$name source reset to pinned commit $commit ($dir)"
        return 0
    fi
    warn "$name source $dir is not a git checkout; cannot verify commit $commit (assuming it was extracted from the pinned SHA256-verified archive)"
    return 0
}

ensure_source() {
    local name="$1" dir="$2" archive_url="$3" sha256="$4" commit="$5" archive_name="$6"
    local logfile="${7:-$LOG_FILE}"
    if [ -d "$dir" ] && [ -n "$(ls -A "$dir" 2>/dev/null || true)" ]; then
        if [ -n "$commit" ]; then
            check_git_source "$name" "$dir" "$commit"
        fi
        return 0
    fi
    local archive="$DOWNLOADS_DIR/$archive_name"
    mkdir -p "$DOWNLOADS_DIR" "$(dirname -- "$dir")" "$(dirname -- "$logfile")" 2>/dev/null || true
    if [ -f "$archive" ]; then
        local got
        got=$(sha256_file "$archive")
        if [ "$got" != "$sha256" ]; then
            fail "$name cached archive $archive has SHA256 $got, expected $sha256; remove it and retry"
            return 1
        fi
        ok "$name cached archive SHA256 verified ($archive)"
    else
        if [ "$NO_DOWNLOAD" -eq 1 ]; then
            fail "$name source missing at $dir and no cached archive at $archive (--no-download)"
            return 1
        fi
        log "downloading $name archive: $archive_url"
        local tmp="$archive.part.$$"
        if command -v curl >/dev/null 2>&1; then
            if ! curl -fL --retry 3 --connect-timeout 20 -o "$tmp" "$archive_url" >>"$logfile" 2>&1; then
                rm -f -- "$tmp"; fail "$name: download failed ($archive_url)"; return 1
            fi
        elif command -v wget >/dev/null 2>&1; then
            if ! wget -q -O "$tmp" "$archive_url" >>"$logfile" 2>&1; then
                rm -f -- "$tmp"; fail "$name: download failed ($archive_url)"; return 1
            fi
        else
            fail "$name: curl/wget not found and source missing at $dir"
            return 1
        fi
        local got
        got=$(sha256_file "$tmp")
        if [ "$got" != "$sha256" ]; then
            rm -f -- "$tmp"
            fail "$name: downloaded archive SHA256 $got != expected $sha256"
            return 1
        fi
        mv -f -- "$tmp" "$archive"
        ok "$name archive downloaded and SHA256 verified ($archive)"
    fi
    local extract_dir
    extract_dir=$(mktemp -d "$SRC_DIR/.extract-$name.XXXXXX")
    CLEANUP_DIRS+=("$extract_dir")
    if ! tar -xzf "$archive" -C "$extract_dir" --strip-components=1 >>"$logfile" 2>&1; then
        fail "$name: failed to extract $archive"
        return 1
    fi
    rmdir -- "$dir" 2>/dev/null || true
    mkdir -p "$(dirname -- "$dir")"
    mv -- "$extract_dir" "$dir"
    if [ ! -d "$dir" ] || [ -z "$(ls -A "$dir" 2>/dev/null || true)" ]; then
        fail "$name: extracted source tree is empty ($dir)"
        return 1
    fi
    ok "$name source extracted to $dir from pinned archive SHA256 $sha256"
    return 0
}

# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------
verify_openssl() {
    local out
    if [ ! -x "$OPENSSL_BIN" ]; then fail "OpenSSL binary missing: $OPENSSL_BIN"; return 1; fi
    if [ ! -e "$OPENSSL_LIB_DIR/libcrypto.so.3" ] || [ ! -e "$OPENSSL_LIB_DIR/libssl.so.3" ]; then
        fail "OpenSSL shared libraries missing under $OPENSSL_LIB_DIR"; return 1
    fi
    out=$(run_openssl version 2>&1 || true)
    case "$out" in
        "OpenSSL $OPENSSL_VERSION"*) : ;;
        *) fail "OpenSSL version mismatch at $OPENSSL_BIN: '$out' (expected 'OpenSSL $OPENSSL_VERSION')"; return 1 ;;
    esac
    ok "OpenSSL $OPENSSL_VERSION: $out ($OPENSSL_BIN)"
    return 0
}

verify_liboqs() {
    if [ ! -f "$LIBOQS_PREFIX/include/oqs/oqs.h" ]; then fail "liboqs headers missing: $LIBOQS_PREFIX/include/oqs/oqs.h"; return 1; fi
    if [ ! -e "$LIBOQS_LIB_DIR/liboqs.so" ]; then fail "liboqs shared library missing: $LIBOQS_LIB_DIR/liboqs.so"; return 1; fi
    local verfile="$LIBOQS_PREFIX/lib/cmake/liboqs/liboqsConfigVersion.cmake"
    if [ -f "$verfile" ]; then
        local pv
        pv=$(grep -m1 -o 'PACKAGE_VERSION "[^"]*"' "$verfile" | sed 's/.*"\(.*\)"/\1/')
        if [ "$pv" != "$LIBOQS_VERSION" ]; then fail "liboqs CMake package version '$pv' != $LIBOQS_VERSION"; return 1; fi
    fi
    local lddout
    lddout=$(LD_LIBRARY_PATH="$OPENSSL_LIB_DIR:$LIBOQS_LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ldd "$LIBOQS_LIB_DIR/liboqs.so" 2>&1 || true)
    if ! printf '%s\n' "$lddout" | grep -q "$OPENSSL_LIB_DIR/libcrypto.so.3"; then
        fail "liboqs does not resolve pinned libcrypto: $(printf '%s\n' "$lddout" | grep libcrypto || true)"
        return 1
    fi
    ok "liboqs $LIBOQS_VERSION: $LIBOQS_LIB_DIR/liboqs.so (pinned libcrypto resolved)"
    verify_liboqs_kems || return 1
    return 0
}

# Compile a tiny probe against the installed liboqs to confirm the runtime
# version and the enabled KEM inventory (44 KEMs incl. 10 Classic-McEliece on
# the pinned profile).
verify_liboqs_kems() {
    local dir source binary out ver count mc
    dir=$(mktemp -d "${TMPDIR:-/tmp}/pqbench-liboqs.XXXXXX")
    CLEANUP_DIRS+=("$dir")
    source="$dir/liboqs_count.c"
    binary="$dir/liboqs_count"
    cat >"$source" <<'EOF'
#include <stdio.h>
#include <string.h>
#include <oqs/oqs.h>
int main(void)
{
    const char *id;
    size_t i, n = 0;
    int mceliece = 0;
    printf("liboqs_version=%s\n", OQS_version());
    for (i = 0; (id = OQS_KEM_alg_identifier(i)) != NULL; i++) {
        n++;
        if (strstr(id, "McEliece") != NULL) mceliece++;
    }
    printf("TOTAL_KEMS=%zu\nMCELIECE_KEMS=%d\n", n, mceliece);
    return 0;
}
EOF
    if ! "$CC_BIN" -O2 -I"$LIBOQS_PREFIX/include" "$source" -o "$binary" \
            -L"$LIBOQS_LIB_DIR" -loqs -Wl,-rpath,"$LIBOQS_LIB_DIR" -Wl,-rpath,"$OPENSSL_LIB_DIR" \
            >"$dir/compile.log" 2>&1; then
        fail "could not compile liboqs inventory probe against $LIBOQS_PREFIX"
        tail -n 10 "$dir/compile.log" >&2 || true
        return 1
    fi
    if ! out=$(LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$binary" 2>&1); then
        fail "liboqs inventory probe failed: $(printf '%s\n' "$out" | head -n 3 | tr '\n' ' ')"
        return 1
    fi
    ver=$(printf '%s\n' "$out" | sed -n 's/^liboqs_version=//p' | head -n 1)
    count=$(printf '%s\n' "$out" | sed -n 's/^TOTAL_KEMS=//p' | head -n 1)
    mc=$(printf '%s\n' "$out" | sed -n 's/^MCELIECE_KEMS=//p' | head -n 1)
    if [ "$ver" != "$LIBOQS_VERSION" ]; then
        fail "liboqs runtime version '$ver' != pinned $LIBOQS_VERSION"
        return 1
    fi
    if [ -n "$EXPECTED_LIBOQS_KEM_COUNT" ] && [ "$count" != "$EXPECTED_LIBOQS_KEM_COUNT" ]; then
        fail "liboqs enabled KEM count '$count' != expected $EXPECTED_LIBOQS_KEM_COUNT"
        return 1
    fi
    ok "liboqs KEM inventory: $count KEMs ($mc Classic-McEliece)"
    return 0
}

# Compile and run a small TLS-GROUP capability enumerator against the pinned
# provider (OpenSSL 3.2 alpha2 has no CLI option to list provider groups).
tls_groups_probe_src() {
    cat <<'EOF'
#include <stdio.h>
#include <string.h>
#include <openssl/provider.h>
#include <openssl/core_names.h>
#include <openssl/params.h>
#include <openssl/err.h>

static int group_cb(const OSSL_PARAM params[], void *arg)
{
    int *idx = (int *)arg;
    const OSSL_PARAM *p;
    const char *name = "", *internal = "", *alg = "";
    unsigned int gid = 0, secbits = 0, is_kem = 0;
    int mintls = 0, maxtls = 0, mindtls = 0, maxdtls = 0;

    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_NAME);
    if (p != NULL) name = p->data;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_NAME_INTERNAL);
    if (p != NULL) internal = p->data;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_ALG);
    if (p != NULL) alg = p->data;
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_ID);
    if (p != NULL) OSSL_PARAM_get_uint(p, &gid);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_SECURITY_BITS);
    if (p != NULL) OSSL_PARAM_get_uint(p, &secbits);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MIN_TLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &mintls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MAX_TLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &maxtls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MIN_DTLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &mindtls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_MAX_DTLS);
    if (p != NULL) OSSL_PARAM_get_int(p, &maxdtls);
    p = OSSL_PARAM_locate_const(params, OSSL_CAPABILITY_TLS_GROUP_IS_KEM);
    if (p != NULL) OSSL_PARAM_get_uint(p, &is_kem);

    printf("%03d\t%s\t%s\t%s\t0x%04x\t%u\t%d\t%d\t%d\t%d\t%u\n",
           *idx, name, internal, alg, gid, secbits, mintls, maxtls,
           mindtls, maxdtls, is_kem);
    (*idx)++;
    return 1;
}

int main(int argc, char **argv)
{
    OSSL_LIB_CTX *libctx = OSSL_LIB_CTX_new();
    OSSL_PROVIDER *def = NULL, *oqs = NULL;
    int count = 0, pure = 0, ecp = 0, ecx = 0, i;
    static const char *names[512];

    if (libctx == NULL) return 1;
    if (argc > 1 && argv[1][0] != '\0')
        OSSL_PROVIDER_set_default_search_path(libctx, argv[1]);
    def = OSSL_PROVIDER_load(libctx, "default");
    oqs = OSSL_PROVIDER_load(libctx, "oqsprovider");
    if (def == NULL || oqs == NULL) {
        fprintf(stderr, "provider load failed: default=%p oqsprovider=%p\n",
                (void *)def, (void *)oqs);
        ERR_print_errors_fp(stderr);
        return 2;
    }
    if (argc > 2 && strcmp(argv[2], "--print") == 0) {
        printf("# columns: index name internal algorithm group_id secbits mintls maxtls mindtls maxdtls is_kem\n");
        if (!OSSL_PROVIDER_get_capabilities(oqs, "TLS-GROUP", group_cb, &count)) {
            fprintf(stderr, "OSSL_PROVIDER_get_capabilities(TLS-GROUP) failed\n");
            ERR_print_errors_fp(stderr);
            return 3;
        }
        return 0;
    }
    if (!OSSL_PROVIDER_get_capabilities(oqs, "TLS-GROUP", group_cb, &count)) {
        fprintf(stderr, "OSSL_PROVIDER_get_capabilities(TLS-GROUP) failed\n");
        return 3;
    }
    (void)names; (void)i;
    fprintf(stderr, "TOTAL_TLS_GROUPS=%d\n", count);
    OSSL_PROVIDER_unload(oqs);
    OSSL_PROVIDER_unload(def);
    OSSL_LIB_CTX_free(libctx);
    return 0;
}
EOF
}

verify_tls_groups() {
    local probe_dir="$1" tsv_out="$2"
    mkdir -p "$probe_dir"
    local source="$probe_dir/tls_groups_probe.c" binary="$probe_dir/tls_groups_probe"
    tls_groups_probe_src >"$source"
    if ! "$CC_BIN" -O2 -Wall -Wextra -I"$OPENSSL_PREFIX/include" "$source" -o "$binary" \
            -L"$OPENSSL_LIB_DIR" -lssl -lcrypto -Wl,-rpath,"$OPENSSL_LIB_DIR" \
            >"$probe_dir/compile.log" 2>&1; then
        fail "could not compile TLS-GROUP probe against $OPENSSL_PREFIX"
        tail -n 10 "$probe_dir/compile.log" >&2 || true
        return 1
    fi
    local out err rc
    err=$(mktemp "${TMPDIR:-/tmp}/pqbench-groups-err.XXXXXX")
    CLEANUP_DIRS+=("$err")
    out=$(OPENSSL_MODULES="$PROVIDER_LIB_DIR" LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$binary" "$PROVIDER_LIB_DIR" --print 2>"$err") || rc=$?
    rc=${rc:-0}
    if [ "$rc" -ne 0 ]; then
        fail "TLS-GROUP probe failed (rc=$rc): $(head -n 3 "$err" | tr '\n' ' ')"
        return 1
    fi
    printf '%s\n' "$out" >"$tsv_out"
    local total pure ecp ecx
    total=$(printf '%s\n' "$out" | grep -cE '^[0-9]{3}' || true)
    pure=$(printf '%s\n' "$out" | awk -F'\t' '$0 !~ /^#/ && $2 !~ /^(p256_|p384_|p521_|x25519_|x448_)/ {c++} END {print c+0}')
    ecp=$(printf '%s\n' "$out" | awk -F'\t' '$0 !~ /^#/ && $2 ~ /^(p256_|p384_|p521_)/ {c++} END {print c+0}')
    ecx=$(printf '%s\n' "$out" | awk -F'\t' '$0 !~ /^#/ && $2 ~ /^(x25519_|x448_)/ {c++} END {print c+0}')
    if [ -n "$EXPECTED_TLS_GROUP_COUNT" ] && [ "$total" -ne "$EXPECTED_TLS_GROUP_COUNT" ]; then
        fail "provider TLS-GROUP count $total != expected $EXPECTED_TLS_GROUP_COUNT (pure=$pure ecp=$ecp ecx=$ecx)"
        return 1
    fi
    ok "provider TLS-GROUP capability: $total groups (pure=$pure, ECP hybrid=$ecp, ECX hybrid=$ecx)"
    return 0
}

verify_provider_kems() {
    local out count
    out=$(OPENSSL_MODULES="$PROVIDER_LIB_DIR" LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$OPENSSL_BIN" list -kem-algorithms -provider default -provider oqsprovider 2>&1) || {
        fail "openssl list -kem-algorithms failed: $(printf '%s\n' "$out" | head -n 3 | tr '\n' ' ')"
        return 1
    }
    count=$(printf '%s\n' "$out" | grep -c '@ oqsprovider' || true)
    if [ -n "$EXPECTED_PROVIDER_KEM_COUNT" ] && [ "$count" -ne "$EXPECTED_PROVIDER_KEM_COUNT" ]; then
        fail "provider EVP KEM count $count != expected $EXPECTED_PROVIDER_KEM_COUNT"
        return 1
    fi
    ok "provider EVP KEMs: $count (default provider entries: $(printf '%s\n' "$out" | grep -c '@ default' || true))"
    return 0
}

verify_provider() {
    local module="$PROVIDER_LIB_DIR/oqsprovider.so"
    local installed="$OPENSSL_MODULES_DIR/oqsprovider.so"
    if [ ! -f "$module" ]; then fail "provider module missing: $module"; return 1; fi
    if [ ! -f "$installed" ]; then fail "provider module not copied into OpenSSL modules dir: $installed"; return 1; fi
    if ! cmp -s "$module" "$installed"; then fail "provider module copies differ: $module vs $installed"; return 1; fi
    local lddout
    lddout=$(LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ldd "$module" 2>&1 || true)
    if ! printf '%s\n' "$lddout" | grep -q "$LIBOQS_LIB_DIR/liboqs.so"; then
        fail "oqsprovider does not resolve pinned liboqs: $(printf '%s\n' "$lddout" | grep liboqs || true)"
        return 1
    fi
    if ! printf '%s\n' "$lddout" | grep -q "$OPENSSL_LIB_DIR/libcrypto.so.3"; then
        fail "oqsprovider does not resolve pinned libcrypto: $(printf '%s\n' "$lddout" | grep libcrypto || true)"
        return 1
    fi
    local out
    out=$(OPENSSL_MODULES="$PROVIDER_LIB_DIR" LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        "$OPENSSL_BIN" list -providers -provider default -provider oqsprovider -verbose 2>&1) || {
        fail "provider load failed: $(printf '%s\n' "$out" | head -n 5 | tr '\n' ' ')"
        return 1
    }
    if ! printf '%s\n' "$out" | grep -q "version: $OQS_PROVIDER_VERSION"; then
        fail "oqsprovider version $OQS_PROVIDER_VERSION not reported by 'openssl list -providers -verbose'"
        return 1
    fi
    if ! printf '%s\n' "$out" | grep -q "based on liboqs v.$LIBOQS_VERSION"; then
        fail "oqsprovider build info does not report liboqs v.$LIBOQS_VERSION"
        return 1
    fi
    ok "oqsprovider $OQS_PROVIDER_VERSION loaded (build info: OQS Provider v.$OQS_PROVIDER_VERSION based on liboqs v.$LIBOQS_VERSION, active)"
    verify_provider_kems || return 1
    return 0
}

smoke_tls() {
    local tmp
    tmp=$(mktemp -d "${TMPDIR:-/tmp}/pqbench-smoke.XXXXXX")
    CLEANUP_DIRS+=("$tmp")
    if ! OPENSSL_CONF=/dev/null LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
            "$OPENSSL_BIN" req -x509 -newkey rsa:2048 -nodes -keyout "$tmp/server.key" \
            -out "$tmp/server.crt" -days 30 -subj "/CN=pqbench-smoke" >"$tmp/req.log" 2>&1; then
        fail "could not generate temporary certificate for TLS smoke test (see $tmp/req.log): $(tail -n 2 "$tmp/req.log" | tr '\n' ' ')"
        return 1
    fi
    local groups="x25519 kyber768 hqc128 p384_kyber768"
    local g port spid crc src shared proto cipher rc
    local failures=0
    for g in $groups; do
        port=$(free_port)
        rm -f "$tmp/${g}.srv" "$tmp/${g}.cli"
        OPENSSL_MODULES="$PROVIDER_LIB_DIR" LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
            "$OPENSSL_BIN" s_server -accept "127.0.0.1:$port" -cert "$tmp/server.crt" -key "$tmp/server.key" \
            -tls1_3 -groups "$g" -provider default -provider oqsprovider -naccept 1 -www \
            >"$tmp/${g}.srv" 2>&1 &
        spid=$!
        local k
        for k in $(seq 1 100); do
            if command -v ss >/dev/null 2>&1 && ss -ltn 2>/dev/null | grep -q "127.0.0.1:$port "; then break; fi
            if ! kill -0 "$spid" 2>/dev/null; then break; fi
            sleep 0.05
        done
        crc=0
        printf 'GET / HTTP/1.0\r\n\r\n' | timeout 25 env OPENSSL_MODULES="$PROVIDER_LIB_DIR" \
            LD_LIBRARY_PATH="$OPENSSL_ENV_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
            "$OPENSSL_BIN" s_client -connect "127.0.0.1:$port" -tls1_3 -groups "$g" \
            -provider default -provider oqsprovider -quiet -ign_eof >"$tmp/${g}.cli" 2>&1 || crc=$?
        src=0
        wait_pid "$spid" || src=$?
        proto=$(grep -m1 -E 'Protocol +:' "$tmp/${g}.cli" 2>/dev/null | sed 's/^[[:space:]]*//; s/^Protocol *: *//' || true)
        cipher=$(grep -m1 -E 'Cipher +:' "$tmp/${g}.cli" 2>/dev/null | sed 's/^[[:space:]]*//; s/^Cipher *: *//' || true)
        shared=$(grep -m1 -E 'Shared groups:' "$tmp/${g}.cli" 2>/dev/null | sed 's/^[[:space:]]*//; s/^Shared groups: *//' || true)
        if [ "$crc" -eq 0 ] && [ "$src" -eq 0 ] && [ "$proto" = "TLSv1.3" ] && [ "$shared" = "$g" ]; then
            ok "TLS 1.3 smoke: group=$g shared=$shared protocol=$proto cipher=${cipher:-unknown} (client_rc=$crc server_rc=$src)"
        else
            fail "TLS 1.3 smoke failed for group=$g (client_rc=$crc server_rc=$src protocol='${proto:-}' shared='${shared:-}')"
            printf '  client: %s\n' "$(grep -m1 -E 'error:|Failed|No supported|unknown|not found' "$tmp/${g}.cli" 2>/dev/null | cut -c1-200 || true)" >&2
            printf '  server: %s\n' "$(grep -m1 -E 'error:|Failed|No supported|unknown|not found' "$tmp/${g}.srv" 2>/dev/null | cut -c1-200 || true)" >&2
            failures=$((failures + 1))
        fi
    done
    if [ "$failures" -ne 0 ]; then return 1; fi
    return 0
}

run_checks() {
    local failures=0
    local probe_dir tsv
    if [ "$SKIP_OPENSSL" -eq 0 ]; then verify_openssl || failures=$((failures + 1)); fi
    if [ "$SKIP_LIBOQS" -eq 0 ]; then verify_liboqs || failures=$((failures + 1)); fi
    if [ "$SKIP_PROVIDER" -eq 0 ]; then
        if verify_provider; then
            probe_dir=$(mktemp -d "${TMPDIR:-/tmp}/pqbench-probe.XXXXXX")
            CLEANUP_DIRS+=("$probe_dir")
            tsv="$probe_dir/tls_groups.tsv"
            verify_tls_groups "$probe_dir" "$tsv" || failures=$((failures + 1))
            if [ "$SMOKE" -eq 1 ]; then
                smoke_tls || failures=$((failures + 1))
            fi
        else
            failures=$((failures + 1))
        fi
    fi
    if [ "$failures" -ne 0 ]; then
        printf '[FAIL] toolchain verification failed (%d check(s) failed)\n' "$failures" >&2
        return 1
    fi
    printf '[ OK ] toolchain verification passed\n'
    return 0
}

# ---------------------------------------------------------------------------
# Build steps
# ---------------------------------------------------------------------------
check_prefix_writable() {
    if [ ! -d "$TOOLCHAIN_PREFIX" ]; then
        if ! mkdir -p "$TOOLCHAIN_PREFIX" 2>/dev/null; then
            die "cannot create toolchain prefix $TOOLCHAIN_PREFIX (run as a user with write access or pass --prefix)"
        fi
    fi
    if [ ! -w "$TOOLCHAIN_PREFIX" ]; then
        die "toolchain prefix $TOOLCHAIN_PREFIX is not writable by $(id -un 2>/dev/null || echo current-user); pass --prefix or fix permissions"
    fi
}

build_openssl() {
    local logfile="$LOG_DIR/openssl-build.log"
    log "OpenSSL $OPENSSL_VERSION: ensuring pinned source at $OPENSSL_SRC"
    ensure_source "OpenSSL" "$OPENSSL_SRC" "$OPENSSL_ARCHIVE_URL" "$OPENSSL_ARCHIVE_SHA256" "$OPENSSL_COMMIT" "openssl-$OPENSSL_VERSION.tar.gz" "$logfile"
    mkdir -p "$OPENSSL_BUILD"
    log "OpenSSL: out-of-tree configure (log: $logfile)"
    printf '\n===== %s configure =====\n' "$(date -Is)" >>"$logfile"
    run_logged_in "$OPENSSL_BUILD" "$logfile" perl "$OPENSSL_SRC/Configure" linux-x86_64 \
        "--prefix=$OPENSSL_PREFIX" "--openssldir=$OPENSSL_PREFIX/ssl" --libdir=lib64 \
        shared no-docs no-tests "-Wl,-rpath,$OPENSSL_LIB_DIR"
    log "OpenSSL: building with -j$JOBS"
    printf '\n===== %s build =====\n' "$(date -Is)" >>"$logfile"
    run_logged_in "$OPENSSL_BUILD" "$logfile" make -j"$JOBS"
    log "OpenSSL: installing (install_sw + install_ssldirs)"
    printf '\n===== %s install =====\n' "$(date -Is)" >>"$logfile"
    run_logged_in "$OPENSSL_BUILD" "$logfile" make install_sw install_ssldirs
    verify_openssl || die "OpenSSL build finished but verification failed"
}

build_liboqs() {
    local logfile="$LOG_DIR/liboqs-build.log"
    log "liboqs $LIBOQS_VERSION: ensuring pinned source at $LIBOQS_SRC"
    ensure_source "liboqs" "$LIBOQS_SRC" "$LIBOQS_ARCHIVE_URL" "$LIBOQS_ARCHIVE_SHA256" "$LIBOQS_COMMIT" "liboqs-$LIBOQS_VERSION.tar.gz" "$logfile"
    mkdir -p "$LIBOQS_BUILD"
    local cmake_args=(
        -S "$LIBOQS_SRC" -B "$LIBOQS_BUILD" -G Ninja
        -DCMAKE_BUILD_TYPE=Release
        "-DCMAKE_INSTALL_PREFIX=$LIBOQS_PREFIX"
        -DCMAKE_INSTALL_LIBDIR=lib
        -DBUILD_SHARED_LIBS=ON
        -DOQS_BUILD_ONLY_LIB=ON
        -DOQS_DIST_BUILD=OFF
        -DOQS_USE_OPENSSL=ON
        -DOQS_OPT_TARGET=auto
        "-DOPENSSL_ROOT_DIR=$OPENSSL_PREFIX"
        "-DCMAKE_INSTALL_RPATH=$OPENSSL_LIB_DIR"
        -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON
    )
    if ! command -v ninja >/dev/null 2>&1; then
        local filtered=()
        local a
        for a in "${cmake_args[@]}"; do
            if [ "$a" = "-G" ]; then continue; fi
            if [ "$a" = "Ninja" ]; then continue; fi
            filtered+=("$a")
        done
        cmake_args=("${filtered[@]}")
    fi
    # liboqs 0.7.2 compiles with -Werror. GCC 13 added -Wenum-int-mismatch,
    # which fires on FrodoKEM's int-returning wrappers vs OQS_STATUS
    # declarations. Append -Wno-enum-int-mismatch after all flags through a
    # compiler launcher; this keeps -Werror active for every other diagnostic
    # and avoids patching liboqs sources.
    local gcc_major=""
    if command -v "$CC_BIN" >/dev/null 2>&1; then
        gcc_major=$("$CC_BIN" -dumpversion 2>/dev/null | cut -d. -f1 || true)
    fi
    if [ -n "$gcc_major" ] && [ "$gcc_major" -ge 13 ] 2>/dev/null; then
        local wrapper="$BUILD_ROOT/gcc-compat-wrapper.sh"
        cat >"$wrapper" <<'EOF'
#!/bin/sh
# liboqs 0.7.2 + GCC >= 13 compatibility: keep -Werror for all diagnostics
# except -Wenum-int-mismatch (FrodoKEM int wrappers vs OQS_STATUS decls).
exec "$@" -Wno-enum-int-mismatch
EOF
        chmod +x "$wrapper"
        cmake_args+=("-DCMAKE_C_COMPILER_LAUNCHER=$wrapper")
        log "liboqs: GCC $gcc_major detected; using -Wno-enum-int-mismatch compiler launcher ($wrapper)"
    fi
    printf '\n===== %s configure =====\n' "$(date -Is)" >>"$logfile"
    run_logged "$logfile" cmake "${cmake_args[@]}"
    log "liboqs: building with -j$JOBS (log: $logfile)"
    printf '\n===== %s build =====\n' "$(date -Is)" >>"$logfile"
    run_logged "$logfile" cmake --build "$LIBOQS_BUILD" --parallel "$JOBS"
    log "liboqs: installing to $LIBOQS_PREFIX"
    printf '\n===== %s install =====\n' "$(date -Is)" >>"$logfile"
    run_logged "$logfile" cmake --install "$LIBOQS_BUILD"
    verify_liboqs || die "liboqs build finished but verification failed"
}

build_provider() {
    local logfile="$LOG_DIR/oqs-provider-build.log"
    log "oqs-provider $OQS_PROVIDER_VERSION: ensuring pinned source at $PROVIDER_SRC"
    ensure_source "oqs-provider" "$PROVIDER_SRC" "$OQS_PROVIDER_ARCHIVE_URL" "$OQS_PROVIDER_ARCHIVE_SHA256" "$OQS_PROVIDER_COMMIT" "oqs-provider-$OQS_PROVIDER_VERSION.tar.gz" "$logfile"
    mkdir -p "$PROVIDER_BUILD"
    local cmake_args=(
        -S "$PROVIDER_SRC" -B "$PROVIDER_BUILD"
        -DCMAKE_BUILD_TYPE=Release
        "-DOPENSSL_ROOT_DIR=$OPENSSL_PREFIX"
        "-DCMAKE_PREFIX_PATH=$OPENSSL_PREFIX;$LIBOQS_PREFIX"
        "-Dliboqs_DIR=$LIBOQS_PREFIX/lib/cmake/liboqs"
        "-DCMAKE_INSTALL_RPATH=$LIBOQS_LIB_DIR;$OPENSSL_LIB_DIR"
        -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON
        # The bundled upstream group/KEM tests need OpenSSL's test certs and
        # libtestutil.a, which are not built for this pinned OpenSSL install.
        # Validation is performed by this script instead.
        "-DOPENSSL_BLDTOP=/nonexistent-pqbench-openssl-test-tree"
    )
    if command -v ninja >/dev/null 2>&1; then
        cmake_args+=(-G Ninja)
    fi
    printf '\n===== %s configure =====\n' "$(date -Is)" >>"$logfile"
    run_logged "$logfile" cmake "${cmake_args[@]}"
    log "oqs-provider: building with -j$JOBS (log: $logfile)"
    printf '\n===== %s build =====\n' "$(date -Is)" >>"$logfile"
    run_logged "$logfile" cmake --build "$PROVIDER_BUILD" --target oqsprovider --parallel "$JOBS"
    local built="$PROVIDER_BUILD/oqsprov/oqsprovider.so"
    [ -f "$built" ] || die "oqs-provider build did not produce $built"
    log "oqs-provider: installing module (no upstream install target)"
    install -d "$PROVIDER_LIB_DIR" "$OPENSSL_MODULES_DIR"
    install -m 755 "$built" "$PROVIDER_LIB_DIR/oqsprovider.so"
    install -m 755 "$built" "$OPENSSL_MODULES_DIR/oqsprovider.so"
    cat >"$OQS_PROVIDER_PREFIX/oqs.cnf" <<'EOF'
# Optional OpenSSL config that auto-loads the OQS provider alongside the
# default provider. Use with:
#   OPENSSL_CONF=/opt/pqbench/oqs-provider-0.4.0/oqs.cnf \
#   OPENSSL_MODULES=/opt/pqbench/oqs-provider-0.4.0/lib \
#   LD_LIBRARY_PATH=/opt/pqbench/openssl-3.2.0-alpha2/lib64:/opt/pqbench/liboqs-0.7.2/lib \
#   openssl list -providers -verbose
openssl_conf = openssl_init

[openssl_init]
providers = provider_sect

[provider_sect]
default = default_sect
oqsprovider = oqsprovider_sect

[default_sect]
activate = 1

[oqsprovider_sect]
activate = 1
EOF
    ok "oqs-provider module installed: $PROVIDER_LIB_DIR/oqsprovider.so and $OPENSSL_MODULES_DIR/oqsprovider.so"
    verify_provider || die "oqs-provider build finished but verification failed"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if [ "$CHECK_ONLY" -eq 1 ]; then
    printf 'Verifying pinned toolchain (check-only, no build)\n'
    printf '  profile: %s\n' "$PROFILE"
    printf '  openssl: %s (%s)\n' "$OPENSSL_PREFIX" "$OPENSSL_VERSION"
    printf '  liboqs:  %s (%s)\n' "$LIBOQS_PREFIX" "$LIBOQS_VERSION"
    printf '  provider:%s (%s)\n' "$OQS_PROVIDER_PREFIX" "$OQS_PROVIDER_VERSION"
    if [ "$SMOKE" -eq 1 ]; then
        printf '  tls smoke: x25519, kyber768, hqc128, p384_kyber768\n'
    fi
    run_checks
    exit $?
fi

mkdir -p "$LOG_DIR"
printf '[%s] build_toolchain start: profile=%s prefix=%s jobs=%s\n' \
    "$(date -Is)" "$PROFILE" "$TOOLCHAIN_PREFIX" "$JOBS" >>"$LOG_FILE"
log "profile=$PROFILE prefix=$TOOLCHAIN_PREFIX jobs=$JOBS"
log "sources=$SRC_DIR build=$BUILD_ROOT downloads=$DOWNLOADS_DIR logs=$LOG_DIR"
check_prefix_writable
mkdir -p "$SRC_DIR" "$BUILD_ROOT" "$DOWNLOADS_DIR" "$LOG_DIR"

if [ "$CLEAN" -eq 1 ]; then
    [ "$SKIP_OPENSSL" -eq 1 ] || { safe_rm_rf "$OPENSSL_PREFIX"; safe_rm_rf "$OPENSSL_BUILD"; }
    [ "$SKIP_LIBOQS" -eq 1 ] || { safe_rm_rf "$LIBOQS_PREFIX"; safe_rm_rf "$LIBOQS_BUILD"; }
    [ "$SKIP_PROVIDER" -eq 1 ] || { safe_rm_rf "$OQS_PROVIDER_PREFIX"; safe_rm_rf "$PROVIDER_BUILD"; }
    FORCE=1
fi

if [ "$SKIP_OPENSSL" -eq 0 ]; then
    if [ "$FORCE" -eq 0 ] && [ -x "$OPENSSL_BIN" ] && verify_openssl >/dev/null 2>&1; then
        ok "OpenSSL $OPENSSL_VERSION already installed and verified at $OPENSSL_PREFIX (skip; use --force/--clean to rebuild)"
    else
        build_openssl
    fi
fi

if [ "$SKIP_LIBOQS" -eq 0 ]; then
    if [ "$FORCE" -eq 0 ] && verify_liboqs >/dev/null 2>&1; then
        ok "liboqs $LIBOQS_VERSION already installed and verified at $LIBOQS_PREFIX (skip; use --force/--clean to rebuild)"
    else
        build_liboqs
    fi
fi

if [ "$SKIP_PROVIDER" -eq 0 ]; then
    if [ "$FORCE" -eq 0 ] && verify_provider >/dev/null 2>&1; then
        ok "oqs-provider $OQS_PROVIDER_VERSION already installed and verified at $OQS_PROVIDER_PREFIX (skip; use --force/--clean to rebuild)"
    else
        build_provider
    fi
fi

if [ "$SKIP_PROVIDER" -eq 0 ]; then
    log "enumerating provider TLS groups"
    mkdir -p "$PROBE_DIR"
    printf '\n===== %s tls-group probe =====\n' "$(date -Is)" >>"$LOG_FILE"
    if verify_tls_groups "$PROBE_DIR" "$LOG_DIR/tls_groups.tsv"; then
        printf '  inventory saved to %s\n' "$LOG_DIR/tls_groups.tsv"
    else
        die "TLS-GROUP capability verification failed"
    fi
    if [ "$SMOKE" -eq 1 ]; then
        log "running TLS 1.3 handshake smoke tests"
        smoke_tls || die "TLS handshake smoke tests failed"
    fi
fi

printf '\n'
printf 'Toolchain ready.\n'
printf '  OpenSSL  %s  bin=%s  libs=%s\n' "$OPENSSL_VERSION" "$OPENSSL_BIN" "$OPENSSL_LIB_DIR"
printf '  liboqs   %s  prefix=%s  libs=%s\n' "$LIBOQS_VERSION" "$LIBOQS_PREFIX" "$LIBOQS_LIB_DIR"
printf '  provider %s  module=%s  openssl-modules=%s\n' "$OQS_PROVIDER_VERSION" "$PROVIDER_LIB_DIR/oqsprovider.so" "$OPENSSL_MODULES_DIR/oqsprovider.so"
printf '  logs     %s\n' "$LOG_DIR"
printf '\nEnvironment for runs (every process that loads OpenSSL):\n'
printf '  export LD_LIBRARY_PATH="%s${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\n' "$OPENSSL_ENV_PATH"
printf '  export OPENSSL_MODULES="%s"\n' "$PROVIDER_LIB_DIR"
printf 'Optional provider auto-load config: %s/oqs.cnf\n' "$OQS_PROVIDER_PREFIX"
printf '\nNext: scripts/build_bench.sh\n'
