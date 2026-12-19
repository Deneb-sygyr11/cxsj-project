#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
#
# pqbench isolated netem/netns environment helper (rtt_50ms scenario).
#
# Creates two network namespaces connected by a veth pair, configures the
# isolated benchmark subnet (10.200.0.0/24 by default) and installs a netem
# one-way delay on each egress so that the round-trip delay is ~2*delay.
# All state is torn down again; nothing is ever faked: if namespaces or netem
# are unavailable the script fails with a machine-classifiable exit code.
#
# Usage:
#   netem_env.sh setup [options]
#   netem_env.sh teardown [options]
#   netem_env.sh ping [options]
#   netem_env.sh check
#   netem_env.sh status
#
# Options (defaults match config/bench.yaml):
#   --server-ns NAME        (pqb-srv)
#   --client-ns NAME        (pqb-cli)
#   --server-veth NAME      (pqb-srv0)
#   --client-veth NAME      (pqb-cli0)
#   --server-cidr CIDR      (10.200.0.1/24)
#   --client-cidr CIDR      (10.200.0.2/24)
#   --delay-ms N            one-way netem delay in ms (25)
#   --count N               ping count (10)
#   --interval S            ping interval seconds (0.2)
#   --target IP             ping target (server address from --server-cidr)
#   --log FILE              append diagnostics to FILE
#
# Exit codes:
#   0  success
#   2  usage error
#   10 permission denied (root / CAP_NET_ADMIN required for netns + tc)
#   11 kernel feature unavailable (netns / veth / sch_netem)
#   12 setup failed for another reason
#   13 required tool missing (ip / tc / ping)
#   14 teardown failed / resources left behind
#
# This script is called by pqbench.netem; it can also be run manually for
# diagnostics. It never touches public interfaces or public addresses.
set -u

SERVER_NS="pqb-srv"
CLIENT_NS="pqb-cli"
SERVER_VETH="pqb-srv0"
CLIENT_VETH="pqb-cli0"
SERVER_CIDR="10.200.0.1/24"
CLIENT_CIDR="10.200.0.2/24"
DELAY_MS="25"
PING_COUNT="10"
PING_INTERVAL="0.2"
TARGET=""
LOG_FILE=""

CMD="${1:-}"
if [ $# -gt 0 ]; then
    shift
fi

usage() {
    sed -n '2,45p' "$0" | sed 's/^# \{0,1\}//'
}

log() {
    local line
    line="netem_env: $*"
    printf '%s\n' "$line" >&2
    if [ -n "$LOG_FILE" ]; then
        printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$line" >>"$LOG_FILE" 2>/dev/null || true
    fi
}

die() {
    local code="$1"; shift
    log "ERROR($code): $*"
    exit "$code"
}

while [ $# -gt 0 ]; do
    # A failed 'shift 2' with a missing value would otherwise loop forever.
    case "$1" in
        --server-ns|--client-ns|--server-veth|--client-veth|--server-cidr|--client-cidr|--delay-ms|--count|--interval|--target|--log)
            [ "$#" -ge 2 ] && [ -n "$2" ] && [[ "$2" != --* ]] || die 2 "$1 requires a value" ;;
    esac
    case "$1" in
        --server-ns) SERVER_NS="${2:-}"; shift 2 ;;
        --server-ns=*) SERVER_NS="${1#*=}"; shift ;;
        --client-ns) CLIENT_NS="${2:-}"; shift 2 ;;
        --client-ns=*) CLIENT_NS="${1#*=}"; shift ;;
        --server-veth) SERVER_VETH="${2:-}"; shift 2 ;;
        --server-veth=*) SERVER_VETH="${1#*=}"; shift ;;
        --client-veth) CLIENT_VETH="${2:-}"; shift 2 ;;
        --client-veth=*) CLIENT_VETH="${1#*=}"; shift ;;
        --server-cidr) SERVER_CIDR="${2:-}"; shift 2 ;;
        --server-cidr=*) SERVER_CIDR="${1#*=}"; shift ;;
        --client-cidr) CLIENT_CIDR="${2:-}"; shift 2 ;;
        --client-cidr=*) CLIENT_CIDR="${1#*=}"; shift ;;
        --delay-ms) DELAY_MS="${2:-}"; shift 2 ;;
        --delay-ms=*) DELAY_MS="${1#*=}"; shift ;;
        --count) PING_COUNT="${2:-}"; shift 2 ;;
        --count=*) PING_COUNT="${1#*=}"; shift ;;
        --interval) PING_INTERVAL="${2:-}"; shift 2 ;;
        --interval=*) PING_INTERVAL="${1#*=}"; shift ;;
        --target) TARGET="${2:-}"; shift 2 ;;
        --target=*) TARGET="${1#*=}"; shift ;;
        --log) LOG_FILE="${2:-}"; shift 2 ;;
        --log=*) LOG_FILE="${1#*=}"; shift ;;
        -h|--help) usage; exit 0 ;;
        *) log "unknown option: $1"; exit 2 ;;
    esac
done

if [ -z "$TARGET" ]; then
    TARGET="${SERVER_CIDR%/*}"
fi

need_tools() {
    local missing=""
    for t in "$@"; do
        command -v "$t" >/dev/null 2>&1 || missing="$missing $t"
    done
    if [ -n "$missing" ]; then
        log "missing required tool(s):$missing"
        return 13
    fi
    return 0
}

# Classify an ip/tc error message; prints "<reason> <exit-code>".
classify_error() {
    local msg="$1"
    case "$msg" in
        *"Operation not permitted"*|*"Permission denied"*|*"not permitted"*)
            echo "permission_denied 10" ;;
        *"Operation not supported"*|*"No such file or directory"*|*"Cannot find"*|*"not supported"*|*"Invalid argument"*|*"Address family not supported"*)
            echo "kernel_feature_unavailable 11" ;;
        *)
            echo "setup_failed 12" ;;
    esac
}

err_reason() { classify_error "$1" | awk '{print $1}'; }
err_code() { classify_error "$1" | awk '{print $2}'; }

# Report a failed ip/tc step; returns the classified exit code.
setup_fail() {
    local label="$1" rc="$2" out="$3" reason code
    reason="$(err_reason "$out")"
    code="$(err_code "$out")"
    log "$label failed (rc=$rc, reason=$reason): $out"
    printf 'FAILED %s rc=%s reason=%s detail=%s\n' "$label" "$rc" "$reason" "$out"
    cleanup_created
    return "$code"
}

ns_exists() {
    ip netns list 2>/dev/null | awk '{print $1}' | grep -Fqx -- "$1"
}

# Roll back only resources acquired by this setup attempt. A second run may
# use the same names. It must not tear down the first run's measurement.
cleanup_created() {
    if [ "$created_server" = 1 ]; then ip netns del "$SERVER_NS" >/dev/null 2>&1 || true; fi
    if [ "$created_client" = 1 ]; then ip netns del "$CLIENT_NS" >/dev/null 2>&1 || true; fi
    if [ "$created_pair" = 1 ]; then
        ip link del "$SERVER_VETH" >/dev/null 2>&1 || true
    fi
}

do_setup() {
    need_tools ip tc || return 13
    if [ "$(id -u)" -ne 0 ]; then
        log "not running as root (uid=$(id -u)); network namespaces and tc netem require root or CAP_NET_ADMIN"
        printf 'FAILED setup rc=10 reason=permission_denied detail=not root\n'
        return 10
    fi
    local created_server=0 created_client=0 created_pair=0
    local out rc
    # 1. namespaces
    out="$(ip netns add "$SERVER_NS" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then
        setup_fail "setup_netns($SERVER_NS)" "$rc" "$out"
        return $?
    fi
    created_server=1
    out="$(ip netns add "$CLIENT_NS" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then
        setup_fail "setup_netns($CLIENT_NS)" "$rc" "$out"
        return $?
    fi

    created_client=1

    # 2. veth pair
    out="$(ip link add "$SERVER_VETH" type veth peer name "$CLIENT_VETH" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then
        setup_fail "setup_veth" "$rc" "$out"
        return $?
    fi
    created_pair=1
    out="$(ip link set "$SERVER_VETH" netns "$SERVER_NS" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "move_veth($SERVER_NS)" "$rc" "$out"; return $?; fi
    out="$(ip link set "$CLIENT_VETH" netns "$CLIENT_NS" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "move_veth($CLIENT_NS)" "$rc" "$out"; return $?; fi

    # 3. addresses + links up
    out="$(ip netns exec "$SERVER_NS" ip link set lo up 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "server_lo_up" "$rc" "$out"; return $?; fi
    out="$(ip netns exec "$CLIENT_NS" ip link set lo up 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "client_lo_up" "$rc" "$out"; return $?; fi
    out="$(ip netns exec "$SERVER_NS" ip addr add "$SERVER_CIDR" dev "$SERVER_VETH" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "server_addr" "$rc" "$out"; return $?; fi
    out="$(ip netns exec "$CLIENT_NS" ip addr add "$CLIENT_CIDR" dev "$CLIENT_VETH" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "client_addr" "$rc" "$out"; return $?; fi
    out="$(ip netns exec "$SERVER_NS" ip link set "$SERVER_VETH" up 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "server_veth_up" "$rc" "$out"; return $?; fi
    out="$(ip netns exec "$CLIENT_NS" ip link set "$CLIENT_VETH" up 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then setup_fail "client_veth_up" "$rc" "$out"; return $?; fi

    # 4. netem one-way delay on each egress (~2*delay RTT)
    out="$(ip netns exec "$SERVER_NS" tc qdisc add dev "$SERVER_VETH" root netem delay "${DELAY_MS}ms" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then
        setup_fail "setup_netem($SERVER_NS/$SERVER_VETH)" "$rc" "$out"
        return $?
    fi
    out="$(ip netns exec "$CLIENT_NS" tc qdisc add dev "$CLIENT_VETH" root netem delay "${DELAY_MS}ms" 2>&1)"; rc=$?
    if [ $rc -ne 0 ]; then
        setup_fail "setup_netem($CLIENT_NS/$CLIENT_VETH)" "$rc" "$out"
        return $?
    fi

    # 5. verification ping across the veth pair
    if command -v ping >/dev/null 2>&1; then
        if ! ip netns exec "$CLIENT_NS" ping -c 1 -W 3 "$TARGET" >/dev/null 2>&1; then
            log "verification ping from $CLIENT_NS to $TARGET failed"
            printf 'FAILED verify_ping reason=setup_failed detail=ping from %s to %s failed\n' "$CLIENT_NS" "$TARGET"
            cleanup_created
            return 12
        fi
    else
        log "WARNING: ping not found; skipping setup verification ping"
    fi

    printf 'OK netem setup: server_ns=%s client_ns=%s server=%s client=%s delay_ms=%s one_way_each_way rtt_target_ms=%s target=%s\n' \
        "$SERVER_NS" "$CLIENT_NS" "$SERVER_CIDR" "$CLIENT_CIDR" "$DELAY_MS" "$((DELAY_MS * 2))" "$TARGET"
    return 0
}

do_teardown() {
    need_tools ip || return 13
    local attempt
    for attempt in 1 2 3; do
        ip netns del "$SERVER_NS" >/dev/null 2>&1 || true
        ip netns del "$CLIENT_NS" >/dev/null 2>&1 || true
        # Removing the namespaces also removes their veth pair. Leave host links alone.
        if ! ns_exists "$SERVER_NS" && ! ns_exists "$CLIENT_NS"; then
            printf 'OK netem teardown: namespaces %s/%s removed\n' "$SERVER_NS" "$CLIENT_NS"
            return 0
        fi
        sleep 0.2
    done
    log "teardown left namespaces behind: $(ip netns list 2>&1 | tr '\n' ' ')"
    printf 'FAILED teardown: namespaces still present (%s)\n' "$(ip netns list 2>&1 | tr '\n' ' ')"
    return 14
}

do_ping() {
    need_tools ip ping || return 13
    if ! ns_exists "$CLIENT_NS"; then
        log "client netns $CLIENT_NS does not exist; run setup first"
        return 12
    fi
    log "ping from $CLIENT_NS to $TARGET count=$PING_COUNT interval=$PING_INTERVAL"
    ip netns exec "$CLIENT_NS" ping -c "$PING_COUNT" -i "$PING_INTERVAL" -W 2 "$TARGET"
    return $?
}

do_check() {
    local ok=0
    need_tools ip tc ping || ok=13
    local uid
    uid="$(id -u)"
    printf 'tools: ip=%s tc=%s ping=%s\n' \
        "$(command -v ip || echo missing)" "$(command -v tc || echo missing)" "$(command -v ping || echo missing)"
    printf 'uid: %s (root required for netns/tc: %s)\n' "$uid" "$([ "$uid" -eq 0 ] && echo yes || echo no)"
    if [ "$uid" -ne 0 ]; then
        ok=10
    fi
    printf 'netns: %s\n' "$(ip netns list 2>&1 | tr '\n' ' ' | sed 's/ *$//' || true)"
    printf 'qdisc netem module probe: '
    local probe_out
    probe_out="$(ip netns add pqb-probe-ns 2>&1)"
    if [ $? -eq 0 ]; then
        ip netns del pqb-probe-ns >/dev/null 2>&1 || true
        printf 'netns add OK\n'
    else
        printf 'netns add FAILED (%s)\n' "$(printf '%s' "$probe_out" | head -1)"
        if [ "$ok" -eq 0 ]; then ok=10; fi
    fi
    printf '%s\n' '--- capabilities ---'
    printf 'can_create_netns=%s can_use_tc_netem=%s\n' \
        "$([ "$uid" -eq 0 ] && echo true || echo false)" \
        "$([ "$uid" -eq 0 ] && command -v tc >/dev/null 2>&1 && echo true || echo false)"
    return "$ok"
}

do_status() {
    printf '== ip netns list ==\n'
    ip netns list 2>&1 || true
    printf '== root links matching pqb ==\n'
    ip -o link show 2>/dev/null | grep -E "pqb|veth" || true
    for ns in "$SERVER_NS" "$CLIENT_NS"; do
        if ns_exists "$ns"; then
            printf '== %s links/qdiscs ==\n' "$ns"
            ip netns exec "$ns" ip -o addr show 2>&1 || true
            ip netns exec "$ns" tc qdisc show 2>&1 || true
        fi
    done
    return 0
}

case "$CMD" in
    setup) do_setup ;;
    teardown) do_teardown ;;
    ping) do_ping ;;
    check) do_check ;;
    status) do_status ;;
    ""|-h|--help|help) usage; exit 0 ;;
    *) log "unknown command: $CMD"; usage; exit 2 ;;
esac
