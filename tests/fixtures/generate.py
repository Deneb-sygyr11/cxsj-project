#!/usr/bin/env python3
"""Generate the SYNTHETIC statistics fixture under tests/fixtures/synthetic_run/.

This script does not run any benchmark.  Every numeric value below is
hand-written synthetic test data used only to verify the aggregation, quantile,
slowdown and report code paths.  The generated fixture is clearly labelled as
synthetic in metadata.json, in tests/fixtures/README.md and in the run id.

Run from the repository root:

    python3 tests/fixtures/generate.py

The output is deterministic (fixed run id, fixed timestamps, fixed arrays) and
safe to commit.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Optional

try:  # PyYAML is a documented runtime dependency of the platform.
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None  # type: ignore

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
OUT = HERE / "synthetic_run"

RUN_ID = "20260101T000000Z-synthetic-fixture"
PROFILE = "oqs-3.2.0-alpha2__oqsprov-0.4.0"
ENV_CLASS = "wsl2"
TOOL_VERSION = "1.0.0"
FIXTURE_TS = "2026-01-01T00:00:00Z"
BASELINE_GROUP = "x25519"

# ---------------------------------------------------------------------------
# TLS group metadata (mirrors what discovery would derive from overrides).
# ---------------------------------------------------------------------------
GROUPS: dict[str, dict[str, Any]] = {
    "x25519": {
        "algorithm": "X25519", "family": "classical", "category": "baseline",
        "classical_component": "X25519", "native": "x25519",
    },
    "kyber768": {
        "algorithm": "Kyber768", "family": "lattice", "category": "pure_pq",
        "classical_component": None, "native": "kyber768",
    },
    "hqc128": {
        "algorithm": "HQC-128", "family": "code", "category": "pure_pq",
        "classical_component": None, "native": "hqc128",
    },
    "p384_kyber768": {
        "algorithm": "Kyber768", "family": "lattice", "category": "hybrid",
        "classical_component": "P-384", "native": "p384_kyber768",
    },
    "kyber512": {
        "algorithm": "Kyber512", "family": "lattice", "category": "pure_pq",
        "classical_component": None, "native": "kyber512",
    },
}

# ---------------------------------------------------------------------------
# TLS timing fixture data.
#
# Each entry gives per-connection values for the *measured* handshakes, in
# connection order.  Warmup connections are generated with deliberately huge
# values (9,000,000+ ns, 777,777 wire bytes) so any accidental inclusion in a
# statistic is obvious.  Invalid attempts (HRR / timeout / resumed / wrong
# group / wrong version / failed / other) also carry huge durations.
# ---------------------------------------------------------------------------
TLS_RUNS: dict[tuple[str, str], dict[str, Any]] = {
    ("rtt_0ms", "x25519"): {
        "warmup": 2,
        "duration_ns": [1_000_000, 1_100_000, 1_200_000, 1_300_000, 1_400_000,
                        1_500_000, 1_600_000, 1_700_000, 1_800_000, 1_900_000],
        "cpu_client_ns": [300_000, 350_000, 400_000, 450_000, 500_000,
                          550_000, 600_000, 650_000, 700_000, 750_000],
        "cpu_server_ns": [400_000, 450_000, 500_000, 550_000, 600_000,
                          650_000, 700_000, 750_000, 800_000, 850_000],
        "wire_bytes": [2000, 2100, 2200, 2300, 2400, 2500, 2600, 2700, 2800, 2900],
        "message_bytes": [1800, 1900, 2000, 2100, 2200, 2300, 2400, 2500, 2600, 2700],
        "clienthello_bytes": [190] * 10,
        "client_out": [1000] * 10,
        "tcp_connect_ns": [50_000, 51_000, 52_000, 53_000, 54_000,
                           55_000, 56_000, 57_000, 58_000, 59_000],
    },
    ("rtt_0ms", "kyber768"): {
        "warmup": 1,
        "duration_ns": [3_600_000, 3_800_000, 4_000_000, 4_200_000, 4_400_000],
        "cpu_client_ns": [2_000_000, 2_200_000, 2_400_000, 2_600_000, 2_800_000],
        "cpu_server_ns": [3_000_000, 3_200_000, 3_400_000, 3_600_000, 3_800_000],
        "wire_bytes": [3800, 3900, 4000, 4100, 4200],
        "message_bytes": [3500, 3600, 3700, 3800, 3900],
        "clienthello_bytes": [1260] * 5,
        "client_out": [1500] * 5,
        "tcp_connect_ns": [60_000, 60_500, 61_000, 61_500, 62_000],
        "invalid": ["hrr", "timeout", "resumed", "wrong_group", "wrong_version", "failed", "other"],
    },
    ("rtt_0ms", "hqc128"): {
        "warmup": 1,
        "duration_ns": [5_000_000, 5_200_000, 5_400_000, 5_600_000],
        "cpu_client_ns": [3_000_000, 3_100_000, 3_200_000, 3_300_000],
        "cpu_server_ns": [4_000_000, 4_100_000, 4_200_000, 4_300_000],
        "wire_bytes": [6000, 6100, 6200, 6300],
        "message_bytes": [5700, 5800, 5900, 6000],
        "clienthello_bytes": [2400] * 4,
        "client_out": [2500] * 4,
        "tcp_connect_ns": [70_000, 70_500, 71_000, 71_500],
    },
    ("rtt_0ms", "p384_kyber768"): {
        "warmup": 1,
        "duration_ns": [4_200_000, 4_400_000, 4_600_000, 4_800_000],
        "cpu_client_ns": [2_400_000, 2_500_000, 2_600_000, 2_700_000],
        "cpu_server_ns": [3_500_000, 3_600_000, 3_700_000, 3_800_000],
        "wire_bytes": [4300, 4400, 4500, 4600],
        "message_bytes": [4000, 4100, 4200, 4300],
        "clienthello_bytes": [1450] * 4,
        "client_out": [1700] * 4,
        "tcp_connect_ns": [65_000, 66_000, 67_000, 68_000],
    },
    ("rtt_50ms", "x25519"): {
        "warmup": 1,
        "duration_ns": [51_000_000, 51_500_000, 52_000_000, 52_500_000],
        "cpu_client_ns": [400_000, 420_000, 440_000, 460_000],
        "cpu_server_ns": [500_000, 520_000, 540_000, 560_000],
        "wire_bytes": [2000, 2100, 2200, 2300],
        "message_bytes": [1800, 1900, 2000, 2100],
        "clienthello_bytes": [190] * 4,
        "client_out": [1000] * 4,
        "tcp_connect_ns": [50_200_000, 50_300_000, 50_400_000, 50_500_000],
    },
    ("rtt_50ms", "kyber768"): {
        "warmup": 1,
        "duration_ns": [53_000_000, 53_400_000, 53_800_000, 54_200_000],
        "cpu_client_ns": [2_200_000, 2_300_000, 2_400_000, 2_500_000],
        "cpu_server_ns": [3_200_000, 3_300_000, 3_400_000, 3_500_000],
        "wire_bytes": [3900, 4000, 4100, 4200],
        "message_bytes": [3500, 3600, 3700, 3800],
        "clienthello_bytes": [1260] * 4,
        "client_out": [1500] * 4,
        "tcp_connect_ns": [50_400_000, 50_500_000, 50_600_000, 50_700_000],
    },
    ("rtt_50ms", "hqc128"): {
        "warmup": 1,
        "duration_ns": [55_000_000, 55_400_000, 55_800_000, 56_200_000],
        "cpu_client_ns": [3_100_000, 3_200_000, 3_300_000, 3_400_000],
        "cpu_server_ns": [4_100_000, 4_200_000, 4_300_000, 4_400_000],
        "wire_bytes": [6100, 6200, 6300, 6400],
        "message_bytes": [5800, 5900, 6000, 6100],
        "clienthello_bytes": [2400] * 4,
        "client_out": [2500] * 4,
        "tcp_connect_ns": [50_500_000, 50_600_000, 50_700_000, 50_800_000],
    },
    ("rtt_50ms", "p384_kyber768"): {
        "warmup": 1,
        "duration_ns": [54_000_000, 54_400_000, 54_800_000, 55_200_000],
        "cpu_client_ns": [2_300_000, 2_400_000, 2_500_000, 2_600_000],
        "cpu_server_ns": [3_300_000, 3_400_000, 3_500_000, 3_600_000],
        "wire_bytes": [4400, 4500, 4600, 4700],
        "message_bytes": [4100, 4200, 4300, 4400],
        "clienthello_bytes": [1450] * 4,
        "client_out": [1700] * 4,
        "tcp_connect_ns": [50_450_000, 50_550_000, 50_650_000, 50_750_000],
    },
}

# Failed group: handshake fails on every attempt; must show up in failures and
# produce null slowdowns (never finite values).
FAILED_GROUPS: dict[tuple[str, str], int] = {
    ("rtt_0ms", "kyber512"): 2,
    ("rtt_50ms", "kyber512"): 2,
}

# Heap probe data for rtt_0ms (single-handshake allocation probe).  Client and
# server use the same heap_peak_delta array so either side (or both) yields the
# same S_mem_heap ratio; baseline x25519 = [90000, 100000, 110000].
HEAP_PROBE: dict[tuple[str, str], dict[str, Any]] = {
    ("rtt_0ms", "x25519"): {"warmup": 1, "delta": [90_000, 100_000, 110_000], "alloc_count": [100, 101, 102]},
    ("rtt_0ms", "kyber768"): {"warmup": 1, "delta": [180_000, 200_000, 220_000], "alloc_count": [130, 131, 132]},
    ("rtt_0ms", "hqc128"): {"warmup": 1, "delta": [225_000, 250_000, 275_000], "alloc_count": [160, 161, 162]},
    ("rtt_0ms", "p384_kyber768"): {"warmup": 1, "delta": [270_000, 300_000, 330_000], "alloc_count": [190, 191, 192]},
}

# Process RSS for TLS runs: (baseline_kib, peak_kib, end_kib) per role.
# S_mem_peak_rss uses server peak_kib from the timing process JSON.
PROC_RSS: dict[tuple[str, str], dict[str, tuple[int, int, int]]] = {
    ("rtt_0ms", "x25519"): {"server": (20000, 30000, 22000), "client": (22000, 32000, 24000)},
    ("rtt_0ms", "kyber768"): {"server": (20500, 35000, 23000), "client": (22500, 33000, 25000)},
    ("rtt_0ms", "hqc128"): {"server": (21000, 36000, 24000), "client": (23000, 34000, 26000)},
    ("rtt_0ms", "p384_kyber768"): {"server": (21500, 37000, 25000), "client": (23500, 35000, 27000)},
    ("rtt_50ms", "x25519"): {"server": (20000, 30500, 22500), "client": (22000, 32500, 24500)},
    ("rtt_50ms", "kyber768"): {"server": (20500, 35500, 23500), "client": (22500, 33500, 25500)},
    ("rtt_50ms", "hqc128"): {"server": (21000, 36500, 24500), "client": (23000, 34500, 26500)},
    ("rtt_50ms", "p384_kyber768"): {"server": (21500, 37500, 25500), "client": (23500, 35500, 27500)},
    ("rtt_0ms", "kyber512"): {"server": (20000, 21000, 20500), "client": (22000, 23000, 22500)},
    ("rtt_50ms", "kyber512"): {"server": (20000, 21000, 20500), "client": (22000, 23000, 22500)},
}

HEAP_PROC_RSS: dict[str, dict[str, tuple[int, int, int]]] = {
    "x25519": {"server": (20100, 30100, 22100), "client": (22100, 32100, 24100)},
    "kyber768": {"server": (20600, 35100, 23100), "client": (22600, 33100, 25100)},
    "hqc128": {"server": (21100, 36100, 24100), "client": (23100, 34100, 26100)},
    "p384_kyber768": {"server": (21600, 37100, 25100), "client": (23600, 35100, 27100)},
}

# ---------------------------------------------------------------------------
# KEM fixture data.
# ---------------------------------------------------------------------------
KEM_SPECS: dict[str, dict[str, Any]] = {
    "Kyber768": {
        "family": "lattice",
        "category": "pure_pq",
        "sizes": {"public_key_bytes": 1184, "secret_key_bytes": 2400,
                  "ciphertext_bytes": 1088, "shared_secret_bytes": 32},
        "warmup": 1,
        "timing": {
            "keygen": [100_000, 110_000, 120_000, 130_000, 140_000],
            "encaps": [20_000, 30_000, 40_000, 50_000],
            "decaps": [60_000, 70_000, 80_000],
        },
        "rss": (8000, 12000, 9000),
        "memory": {
            "keygen": {"baseline": 200_000, "delta": 500_000, "alloc_total": 750_000,
                       "alloc_count": 42, "free_total": 250_000, "live_after": 500_000},
            "encaps": {"baseline": 200_000, "delta": 1_200, "alloc_total": 1_800,
                       "alloc_count": 7, "free_total": 600, "live_after": 1_200},
            "decaps": {"baseline": 200_000, "delta": 400_000, "alloc_total": 610_000,
                       "alloc_count": 31, "free_total": 210_000, "live_after": 400_000},
        },
        "memory_rss": (8200, 13500, 9000),
    },
    "HQC-128": {
        "family": "code",
        "category": "pure_pq",
        "sizes": {"public_key_bytes": 2249, "secret_key_bytes": 2289,
                  "ciphertext_bytes": 4481, "shared_secret_bytes": 64},
        "warmup": 2,
        "timing": {
            "keygen": [300_000, 400_000, 500_000],
            "encaps": [60_000, 70_000, 80_000],
            "decaps": [200_000, 220_000, 240_000],
        },
        "rss": (8500, 13000, 9500),
        "memory": {
            "keygen": {"baseline": 210_000, "delta": 600_000, "alloc_total": 900_000,
                       "alloc_count": 55, "free_total": 300_000, "live_after": 600_000},
            "encaps": {"baseline": 210_000, "delta": 2_500, "alloc_total": 3_500,
                       "alloc_count": 9, "free_total": 1_000, "live_after": 2_500},
            "decaps": {"baseline": 210_000, "delta": 450_000, "alloc_total": 700_000,
                       "alloc_count": 40, "free_total": 250_000, "live_after": 450_000},
        },
        "memory_rss": (8700, 14200, 9600),
    },
}

KEM_OPS = ("keygen", "encaps", "decaps")
HAND_SHA = "a" * 64  # obvious placeholder: synthetic fixture, not a real digest


# ---------------------------------------------------------------------------
# Small writers
# ---------------------------------------------------------------------------
def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


# ---------------------------------------------------------------------------
# TLS record builders
# ---------------------------------------------------------------------------
def _checks(group: str, role: str, *, overrides: Optional[dict[str, bool]] = None) -> dict[str, bool]:
    # Mirrors the checks object emitted by src/tls_bench (client also records
    # the certificate verification checks; the server has no peer certificate).
    checks: dict[str, bool] = {
        "handshake_ok": True,
        "tls_version_ok": True,
        "cipher_ok": True,
        "group_ok": True,
        "single_group": True,
        "single_key_share": True,
        "server_key_share_ok": True,
        "session_not_reused": True,
        "no_tickets": True,
        "no_hrr": True,
        "no_early_data": True,
    }
    if role == "client":
        checks["cert_verify_ok"] = True
        checks["cert_fingerprint_ok"] = True
    if overrides:
        checks.update(overrides)
    return checks


def tls_record(
    *,
    scenario: str,
    group: str,
    role: str,
    phase: str,
    connection_index: int,
    sample_index: int,
    duration_ns: Optional[int],
    cpu_ns: Optional[int],
    tcp_connect_ns: Optional[int],
    wire_total: Optional[int],
    client_out: Optional[int],
    message_bytes: Optional[int],
    clienthello_bytes: Optional[int],
    status: str = "ok",
    ok: bool = True,
    error: Optional[str] = None,
    tls_version: Optional[str] = "TLSv1.3",
    negotiated_group: Optional[str] = None,
    expected_group: Optional[str] = None,
    session_reused: bool = False,
    early_data: bool = False,
    hrr: bool = False,
    clienthello_count: int = 1,
    serverhello_count: int = 1,
    new_session_tickets: int = 0,
    cert_verify_ok: Optional[bool] = None,
    client_key_shares: int = 1,
    server_key_shares: int = 1,
    client_supported_groups: int = 1,
    checks: Optional[dict[str, bool]] = None,
    timing_instrumented: bool = False,
    heap: Optional[dict[str, Any]] = None,
    negotiated_group_native: Optional[str] = None,
    cipher_suite: str = "TLS_AES_128_GCM_SHA256",
    handshake_messages: int = 5,
) -> dict[str, Any]:
    meta = GROUPS[group]
    native = negotiated_group_native or (meta["native"] if negotiated_group is None else negotiated_group)
    if negotiated_group is None:
        negotiated_group = group
    if expected_group is None:
        expected_group = group
    if cert_verify_ok is None and role == "client" and ok:
        cert_verify_ok = True
    if checks is None:
        checks = _checks(group, role)
    if role == "client":
        wire_in = (wire_total - client_out) if (wire_total is not None and client_out is not None) else None
        wire_out = client_out if wire_total is not None else None
    else:
        wire_in = client_out if wire_total is not None else None
        wire_out = (wire_total - client_out) if (wire_total is not None and client_out is not None) else None
    total_wall_ns: Optional[int]
    if duration_ns is None:
        total_wall_ns = None
    elif role == "client" and tcp_connect_ns is not None:
        total_wall_ns = tcp_connect_ns + duration_ns + 20_000
    else:
        total_wall_ns = duration_ns + 10_000
    rec: dict[str, Any] = {
        "schema_version": "1.0",
        "record_type": "sample",
        "benchmark": "tls",
        "run_id": RUN_ID,
        "profile": PROFILE,
        "environment_class": ENV_CLASS,
        "tool_version": TOOL_VERSION,
        "algorithm": meta["algorithm"],
        "group": group,
        "family": meta["family"],
        "category": meta["category"],
        "classical_component": meta["classical_component"],
        "operation": "tls_handshake",
        "scenario": scenario,
        "role": role,
        "phase": phase,
        "sample_index": sample_index,
        "connection_index": connection_index,
        "duration_ns": duration_ns,
        "cpu_ns": cpu_ns,
        "status": status,
        "ok": ok,
        "error": error,
        "tcp_connect_ns": tcp_connect_ns,
        "tcp_connect_cpu_ns": (50_000 if role == "client" and tcp_connect_ns is not None else None),
        "total_wall_ns": total_wall_ns,
        "tls_version": tls_version,
        "cipher_suite": cipher_suite if ok else None,
        "negotiated_group": negotiated_group if (ok or status in ("ok", "resumed")) else None,
        "expected_group": expected_group,
        "negotiated_group_native": native if (ok or status in ("ok", "resumed")) else None,
        "session_reused": session_reused,
        "early_data": early_data,
        "hrr": hrr,
        "clienthello_count": clienthello_count,
        "serverhello_count": serverhello_count,
        "new_session_tickets": new_session_tickets,
        "handshake_messages": handshake_messages if ok else None,
        "clienthello_bytes": clienthello_bytes,
        "handshake_message_bytes": message_bytes,
        "handshake_wire_bytes_in": wire_in,
        "handshake_wire_bytes_out": wire_out,
        "handshake_wire_bytes": wire_total,
        "bytes_scope": "wire",
        "tcp_segs_in": 8 if role == "client" and ok else None,
        "tcp_segs_out": 8 if role == "client" and ok else None,
        "tcp_rtt_us": 40 if role == "client" and ok else None,
        "extra_rtts": 1 if hrr else 0,
        "cert_verify_ok": cert_verify_ok,
        "client_key_shares": client_key_shares,
        "server_key_shares": server_key_shares,
        "client_supported_groups": client_supported_groups,
        "checks": checks,
        "rss_kib": 32000 + connection_index if role == "client" else 30000 + connection_index,
        "timing_instrumented": timing_instrumented,
    }
    if heap is not None:
        rec.update(heap)
    return rec


def _valid_pair(
    scenario: str,
    group: str,
    *,
    phase: str,
    connection_index: int,
    sample_index: int,
    duration_ns: int,
    cpu_client_ns: int,
    cpu_server_ns: int,
    wire_total: int,
    client_out: int,
    message_bytes: int,
    clienthello_bytes: int,
    tcp_connect_ns: int,
) -> tuple[dict, dict]:
    server_dur = duration_ns - 100_000
    common = dict(
        scenario=scenario, group=group, phase=phase,
        connection_index=connection_index, sample_index=sample_index,
        wire_total=wire_total, client_out=client_out, message_bytes=message_bytes,
        clienthello_bytes=clienthello_bytes,
    )
    client = tls_record(
        role="client", duration_ns=duration_ns, cpu_ns=cpu_client_ns,
        tcp_connect_ns=tcp_connect_ns, **common,
    )
    server = tls_record(
        role="server", duration_ns=server_dur, cpu_ns=cpu_server_ns,
        tcp_connect_ns=None, **common,
    )
    return client, server


WARMUP_CLIENT_DURATION = 9_000_000
WARMUP_SERVER_DURATION = 8_900_000
WARMUP_WIRE = 777_777
WARMUP_CLIENT_OUT = 400_000
WARMUP_MESSAGE = 700_000
WARMUP_CLIENTHELLO = 9_999
WARMUP_TCP_CONNECT = 400_000


def _warmup_pair(scenario: str, group: str, connection_index: int) -> tuple[dict, dict]:
    return _valid_pair(
        scenario, group,
        phase="warmup", connection_index=connection_index, sample_index=connection_index,
        duration_ns=WARMUP_CLIENT_DURATION + connection_index * 1000,
        cpu_client_ns=5_000_000, cpu_server_ns=6_000_000,
        wire_total=WARMUP_WIRE + connection_index, client_out=WARMUP_CLIENT_OUT,
        message_bytes=WARMUP_MESSAGE, clienthello_bytes=WARMUP_CLIENTHELLO,
        tcp_connect_ns=WARMUP_TCP_CONNECT,
    )


def _invalid_pair(
    kind: str, scenario: str, group: str, connection_index: int, sample_index: int
) -> tuple[dict, Optional[dict]]:
    """Craft one invalid attempt of the requested kind.

    The huge duration / wire bytes ensure an aggregator that leaks invalid
    records into statistics fails loudly.
    """
    common = dict(
        scenario=scenario, group=group, phase="measure",
        connection_index=connection_index, sample_index=sample_index,
    )
    huge_dur = 777_000_000
    base = dict(
        duration_ns=huge_dur, cpu_ns=666_000_000, tcp_connect_ns=None,
        wire_total=999_999, client_out=500_000, message_bytes=888_888,
        clienthello_bytes=7_777, tls_version="TLSv1.3",
    )

    if kind == "hrr":
        client = tls_record(
            role="client", **common, **base,
            status="hrr", ok=False, error="HelloRetryRequest detected (not allowed)",
            hrr=True, clienthello_count=2, serverhello_count=2,
            checks=_checks(group, "client", overrides={"no_hrr": False, "handshake_ok": False}),
        )
        server = tls_record(
            role="server", **common, **base,
            status="hrr", ok=False, error="HelloRetryRequest detected (not allowed)",
            hrr=True, clienthello_count=2, serverhello_count=2,
            checks=_checks(group, "server", overrides={"no_hrr": False, "handshake_ok": False}),
        )
        return client, server

    if kind == "timeout":
        tmo = dict(duration_ns=None, cpu_ns=None, tcp_connect_ns=None, wire_total=None,
                   client_out=None, message_bytes=None, clienthello_bytes=None,
                   tls_version=None, negotiated_group=None)
        client = tls_record(
            role="client", **common, **tmo,
            status="timeout", ok=False, error="connection timed out",
            serverhello_count=0, cert_verify_ok=None,
            checks=_checks(group, "client", overrides={"handshake_ok": False}),
        )
        server = tls_record(
            role="server", **common, **tmo,
            status="timeout", ok=False, error="accept timed out",
            serverhello_count=0,
            checks=_checks(group, "server", overrides={"handshake_ok": False}),
        )
        return client, server

    if kind == "resumed":
        client = tls_record(
            role="client", **common, **base,
            status="resumed", ok=False, error="session resumption detected (session_reused=1)",
            session_reused=True,
            checks=_checks(group, "client", overrides={"session_not_reused": False}),
        )
        server = tls_record(
            role="server", **common, **base,
            status="resumed", ok=False, error="session resumption detected (session_reused=1)",
            session_reused=True,
            checks=_checks(group, "server", overrides={"session_not_reused": False}),
        )
        return client, server

    if kind == "wrong_group":
        other = "x25519" if group != "x25519" else "P-256"
        client = tls_record(
            role="client", **common, **base,
            status="ok", ok=False, error=f"negotiated group {other!r} != target {group!r}",
            negotiated_group=other, negotiated_group_native=other,
            checks=_checks(group, "client", overrides={"group_ok": False}),
        )
        server = tls_record(
            role="server", **common, **base,
            status="ok", ok=False, error=f"negotiated group {other!r} != target {group!r}",
            negotiated_group=other, negotiated_group_native=other,
            checks=_checks(group, "server", overrides={"group_ok": False}),
        )
        return client, server

    if kind == "wrong_version":
        lv_base = dict(base, tls_version="TLSv1.2")
        client = tls_record(
            role="client", **common, **lv_base,
            status="ok", ok=False, error="negotiated version TLSv1.2 != TLSv1.3",
            checks=_checks(group, "client", overrides={"tls_version_ok": False}),
        )
        server = tls_record(
            role="server", **common, **lv_base,
            status="ok", ok=False, error="negotiated version TLSv1.2 != TLSv1.3",
            checks=_checks(group, "server", overrides={"tls_version_ok": False}),
        )
        return client, server

    if kind == "failed":
        client = tls_record(
            role="client", **common,
            duration_ns=None, cpu_ns=None, tcp_connect_ns=None, wire_total=None,
            client_out=None, message_bytes=None, clienthello_bytes=None,
            tls_version=None, negotiated_group=None,
            status="handshake_failed", ok=False,
            error="SSL_connect failed: certificate verify failed (crafted failure)",
            serverhello_count=0, cert_verify_ok=False,
            checks={},
        )
        return client, None

    if kind == "other":
        client = tls_record(
            role="client", **common, **base,
            status="ok", ok=True,
            checks=_checks(group, "client", overrides={"cipher_ok": False}),
        )
        server = tls_record(
            role="server", **common, **base,
            status="ok", ok=True,
            checks=_checks(group, "server", overrides={"cipher_ok": False}),
        )
        return client, server

    raise ValueError(f"unknown invalid kind: {kind}")


def _heap_pair(
    scenario: str, group: str, delta: int, alloc_count: int, *, phase: str,
    connection_index: int, sample_index: int, warmup: bool = False,
) -> tuple[dict, dict]:
    baseline = 200_000
    heap = {
        "heap_baseline_bytes": baseline,
        "heap_peak_bytes": baseline + delta,
        "heap_peak_delta_bytes": delta,
        "heap_alloc_bytes_total": delta * 2,
        "heap_alloc_count": alloc_count,
        "heap_free_bytes_total": delta,
        "heap_live_bytes_after": delta,
        "rss_kib": 12500,
        "timing_instrumented": True,
    }
    common = dict(
        scenario=scenario, group=group, phase=phase,
        connection_index=connection_index, sample_index=sample_index,
        wire_total=4000, client_out=1500, message_bytes=3500, clienthello_bytes=1260,
        heap=heap,
    )
    client = tls_record(
        role="client", duration_ns=5_000_000, cpu_ns=2_500_000,
        tcp_connect_ns=55_000, **common,
    )
    server = tls_record(
        role="server", duration_ns=4_900_000, cpu_ns=3_500_000,
        tcp_connect_ns=None, **common,
    )
    return client, server


def build_tls() -> None:
    raw = OUT / "raw" / "tls"
    for (scenario, group), spec in TLS_RUNS.items():
        outdir = raw / scenario / group
        client_records: list[dict] = []
        server_records: list[dict] = []
        warmup_n = int(spec["warmup"])
        for ci in range(warmup_n):
            c, s = _warmup_pair(scenario, group, ci)
            client_records.append(c)
            server_records.append(s)
        n = len(spec["duration_ns"])
        for i in range(n):
            c, s = _valid_pair(
                scenario, group,
                phase="measure", connection_index=warmup_n + i, sample_index=i,
                duration_ns=spec["duration_ns"][i],
                cpu_client_ns=spec["cpu_client_ns"][i],
                cpu_server_ns=spec["cpu_server_ns"][i],
                wire_total=spec["wire_bytes"][i],
                client_out=spec["client_out"][i],
                message_bytes=spec["message_bytes"][i],
                clienthello_bytes=spec["clienthello_bytes"][i],
                tcp_connect_ns=spec["tcp_connect_ns"][i],
            )
            client_records.append(c)
            server_records.append(s)
        for j, kind in enumerate(spec.get("invalid", [])):
            idx = warmup_n + n + j
            c, s = _invalid_pair(kind, scenario, group, idx, n + j)
            client_records.append(c)
            if s is not None:
                server_records.append(s)
        write_jsonl(outdir / "timing.client.jsonl", client_records)
        write_jsonl(outdir / "timing.server.jsonl", server_records)
        for role, recs in (("client", client_records), ("server", server_records)):
            b, p, e = PROC_RSS[(scenario, group)][role]
            write_json(
                outdir / f"timing.{role}.process.json",
                process_record(
                    benchmark="tls", role=role, rss=(b, p, e), rss_valid=True,
                    details={
                        "group": group, "scenario": scenario,
                        "handshakes": n, "warmup": warmup_n, "mode": "timing",
                        "bytes_scope": "wire", "failed_attempts": len(spec.get("invalid", [])),
                    },
                    program_cmd=["tls_bench", role, "--group", group,
                                 "--handshakes", str(n), "--warmup", str(warmup_n)],
                ),
            )
        # Heap probe files (rtt_0ms groups only).
        if (scenario, group) in HEAP_PROBE:
            hp = HEAP_PROBE[(scenario, group)]
            hw = int(hp["warmup"])
            hc: list[dict] = []
            hs: list[dict] = []
            for wi in range(hw):
                c, s = _heap_pair(
                    scenario, group, 9_999_999, 9_999, phase="warmup",
                    connection_index=wi, sample_index=wi, warmup=True,
                )
                hc.append(c)
                hs.append(s)
            for i, delta in enumerate(hp["delta"]):
                c, s = _heap_pair(
                    scenario, group, int(delta), int(hp["alloc_count"][i]), phase="measure",
                    connection_index=hw + i, sample_index=i,
                )
                hc.append(c)
                hs.append(s)
            write_jsonl(outdir / "heap_probe.client.jsonl", hc)
            write_jsonl(outdir / "heap_probe.server.jsonl", hs)
            for role, recs in (("client", hc), ("server", hs)):
                b, p, e = HEAP_PROC_RSS[group][role]
                write_json(
                    outdir / f"heap_probe.{role}.process.json",
                    process_record(
                        benchmark="tls", role=role, rss=(b, p, e), rss_valid=True,
                        memory_hook=True,
                        details={
                            "group": group, "scenario": scenario,
                            "handshakes": len(hp["delta"]), "warmup": hw,
                            "mode": "memory_probe", "bytes_scope": "wire",
                        },
                        program_cmd=["tls_bench", role, "--group", group,
                                     "--handshakes", str(len(hp["delta"])),
                                     "--warmup", str(hw), "--memory-probe"],
                    ),
                )
    # Failed group: all attempts fail; no valid measured pairs.
    for (scenario, group), attempts in FAILED_GROUPS.items():
        outdir = raw / scenario / group
        client_records = []
        server_records = []
        for i in range(attempts):
            c = tls_record(
                scenario=scenario, group=group, role="client", phase="measure",
                connection_index=i, sample_index=i,
                duration_ns=None, cpu_ns=None, tcp_connect_ns=None,
                wire_total=None, client_out=None, message_bytes=None, clienthello_bytes=None,
                tls_version=None, negotiated_group=None,
                status="handshake_failed", ok=False,
                error="SSL_connect failed: group unavailable (crafted failure)",
                serverhello_count=0, cert_verify_ok=False, checks={},
            )
            s = tls_record(
                scenario=scenario, group=group, role="server", phase="measure",
                connection_index=i, sample_index=i,
                duration_ns=None, cpu_ns=None, tcp_connect_ns=None,
                wire_total=None, client_out=None, message_bytes=None, clienthello_bytes=None,
                tls_version=None, negotiated_group=None,
                status="handshake_failed", ok=False,
                error="SSL_accept failed: no shared group (crafted failure)",
                serverhello_count=0, checks={},
            )
            client_records.append(c)
            server_records.append(s)
        write_jsonl(outdir / "timing.client.jsonl", client_records)
        write_jsonl(outdir / "timing.server.jsonl", server_records)
        for role in ("client", "server"):
            b, p, e = PROC_RSS[(scenario, group)][role]
            write_json(
                outdir / f"timing.{role}.process.json",
                process_record(
                    benchmark="tls", role=role, rss=(b, p, e), rss_valid=True,
                    status="failed", exit_code=5,
                    error="group unavailable (crafted failure)",
                    details={"group": group, "scenario": scenario, "handshakes": attempts,
                             "warmup": 0, "mode": "timing"},
                    program_cmd=["tls_bench", role, "--group", group, "--handshakes", str(attempts)],
                ),
            )
        write_json(
            outdir / "failure.json",
            {
                "schema_version": "1.0", "record_type": "failure", "benchmark": "tls",
                "run_id": RUN_ID, "profile": PROFILE, "scenario": scenario, "group": group,
                "status": "failed", "kind": "handshake_failed",
                "error": "group unavailable (crafted fixture failure)",
                "attempts": attempts, "exit_code": 5,
            },
        )


# ---------------------------------------------------------------------------
# Process JSON
# ---------------------------------------------------------------------------
def process_record(
    *,
    benchmark: str,
    role: str,
    rss: tuple[int, int, int],
    rss_valid: bool = True,
    memory_hook: bool = False,
    status: str = "ok",
    exit_code: int = 0,
    error: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    program_cmd: Optional[list[str]] = None,
) -> dict[str, Any]:
    baseline, peak, end = rss
    program = "kem_bench" if benchmark == "kem" else "tls_bench"
    return {
        "schema_version": "1.0",
        "record_type": "process",
        "benchmark": benchmark,
        "role": role,
        "run_id": RUN_ID,
        "profile": PROFILE,
        "environment_class": ENV_CLASS,
        "tool_version": TOOL_VERSION,
        "program": program,
        "program_sha256": None,
        "pid": 4242,
        "argv": program_cmd or [program],
        "started_utc": FIXTURE_TS,
        "finished_utc": FIXTURE_TS,
        "rss": {
            "baseline_kib": baseline,
            "peak_kib": peak,
            "end_kib": end,
            "delta_peak_kib": peak - baseline,
            "delta_end_kib": end - baseline,
            # Matches the current harness source string (VmHWM high-water mark,
            # falling back to getrusage ru_maxrss).  Tests accept either the
            # current value or the legacy ru_maxrss string for old raw data.
            "source": "procfs_vmrss+procfs_vmhwm",
            "valid": bool(rss_valid),
        },
        "cpu": {"user_ns": 123_000_000, "sys_ns": 7_000_000, "total_ns": 130_000_000},
        "affinity": {"cpus": "6" if role == "server" else "2", "count": 1},
        "memory_hook": {
            "loaded": bool(memory_hook),
            "path": "/opt/pqbench-fixture/libmemcount.so" if memory_hook else None,
            "semantics": (
                "glibc heap allocation counters via LD_PRELOAD (synthetic fixture marker)"
                if memory_hook else None
            ),
        },
        "status": status,
        "exit_code": exit_code,
        "error": error,
        "details": details or {},
    }


# ---------------------------------------------------------------------------
# KEM builders
# ---------------------------------------------------------------------------
def _kem_validation(alg: str, spec: dict[str, Any]) -> dict[str, Any]:
    sizes = spec["sizes"]
    return {
        "schema_version": "1.0",
        "record_type": "validation",
        "benchmark": "kem",
        "run_id": RUN_ID,
        "profile": PROFILE,
        "environment_class": ENV_CLASS,
        "tool_version": TOOL_VERSION,
        "algorithm": alg,
        "group": None,
        "family": spec["family"],
        "category": spec["category"],
        "classical_component": None,
        "operation": "self_test",
        "scenario": "primitive",
        "role": "single",
        "phase": "validation",
        "sample_index": 0,
        "connection_index": None,
        "duration_ns": 500_000,
        "cpu_ns": 480_000,
        "status": "ok",
        "ok": True,
        "error": None,
        "checks": {
            "keypair_ok": True,
            "encaps_ok": True,
            "decaps_ok": True,
            "ss_equal": True,
            "sizes_match": True,
        },
        "budget_exhausted": False,
        "public_key_bytes": sizes["public_key_bytes"],
        "secret_key_bytes": sizes["secret_key_bytes"],
        "ciphertext_bytes": sizes["ciphertext_bytes"],
        "shared_secret_bytes": sizes["shared_secret_bytes"],
        "timing_instrumented": False,
    }


def _kem_sample(
    alg: str, spec: dict[str, Any], op: str, phase: str, sample_index: int,
    duration_ns: int, *, heap: Optional[dict[str, Any]] = None,
    timing_instrumented: bool = False,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "schema_version": "1.0",
        "record_type": "sample",
        "benchmark": "kem",
        "run_id": RUN_ID,
        "profile": PROFILE,
        "environment_class": ENV_CLASS,
        "tool_version": TOOL_VERSION,
        "algorithm": alg,
        "group": None,
        "family": spec["family"],
        "category": spec["category"],
        "classical_component": None,
        "operation": op,
        "scenario": "primitive",
        "role": "single",
        "phase": phase,
        "sample_index": sample_index,
        "connection_index": None,
        "duration_ns": duration_ns,
        "cpu_ns": int(duration_ns * 0.6) + 1000,
        "status": "ok",
        "ok": True,
        "error": None,
        "checks": {"ss_equal": True},
        "budget_exhausted": False,
        "timing_instrumented": timing_instrumented,
    }
    if heap is not None:
        rec.update(heap)
    return rec


def _heap_fields(spec_mem: dict[str, Any], alg_rss: int) -> dict[str, Any]:
    baseline = int(spec_mem["baseline"])
    delta = int(spec_mem["delta"])
    return {
        "heap_baseline_bytes": baseline,
        "heap_peak_bytes": baseline + delta,
        "heap_peak_delta_bytes": delta,
        "heap_alloc_bytes_total": int(spec_mem["alloc_total"]),
        "heap_alloc_count": int(spec_mem["alloc_count"]),
        "heap_free_bytes_total": int(spec_mem["free_total"]),
        "heap_live_bytes_after": int(spec_mem["live_after"]),
        "rss_kib": alg_rss,
    }


def build_kem() -> None:
    raw = OUT / "raw" / "kem"
    for alg, spec in KEM_SPECS.items():
        outdir = raw / alg
        sizes = spec["sizes"]
        warmup = int(spec["warmup"])
        # ---- timing ----
        timing: list[dict] = [_kem_validation(alg, spec)]
        counts: dict[str, dict[str, int]] = {}
        for op in KEM_OPS:
            values = spec["timing"][op]
            for i in range(warmup):
                rec = _kem_sample(alg, spec, op, "warmup", i, 9_999_999 + i)
                timing.append(rec)
            for i, value in enumerate(values):
                timing.append(_kem_sample(alg, spec, op, "measure", i, int(value)))
            counts[op] = {"warmup": warmup, "measured": len(values)}
        write_jsonl(outdir / "timing.jsonl", timing)
        b, p, e = spec["rss"]
        write_json(
            outdir / "timing.process.json",
            process_record(
                benchmark="kem", role="single", rss=(b, p, e), rss_valid=True,
                details={
                    "algorithm": alg, "family": spec["family"], "category": spec["category"],
                    "operation": "all", "operations": list(KEM_OPS),
                    "warmup": warmup, "counts": counts, "sizes": sizes,
                    "mode": "timing", "budget_exhausted": False,
                },
                program_cmd=["kem_bench", "--single-algorithm", "--algorithm", alg],
            ),
        )
        # ---- memory probe ----
        memrss = spec["memory_rss"]
        mem: list[dict] = [_kem_validation(alg, spec)]
        mem_counts: dict[str, dict[str, int]] = {}
        for op in KEM_OPS:
            m = spec["memory"][op]
            warm_heap = {
                "heap_baseline_bytes": int(m["baseline"]),
                "heap_peak_bytes": int(m["baseline"]) + 9_999_999,
                "heap_peak_delta_bytes": 9_999_999,
                "heap_alloc_bytes_total": 9_999_999,
                "heap_alloc_count": 9_999,
                "heap_free_bytes_total": 0,
                "heap_live_bytes_after": 9_999_999,
                "rss_kib": int(memrss[1]),
            }
            mem.append(
                _kem_sample(
                    alg, spec, op, "warmup", 0, 9_000_000,
                    heap=warm_heap, timing_instrumented=True,
                )
            )
            mem.append(
                _kem_sample(
                    alg, spec, op, "measure", 0, int(m["delta"]) + 5000,
                    heap=_heap_fields(m, int(memrss[1])),
                    timing_instrumented=True,
                )
            )
            mem_counts[op] = {"warmup": 1, "measured": 1}
        write_jsonl(outdir / "memory.jsonl", mem)
        write_json(
            outdir / "memory.process.json",
            process_record(
                benchmark="kem", role="single", rss=memrss, rss_valid=True,
                memory_hook=True,
                details={
                    "algorithm": alg, "family": spec["family"], "category": spec["category"],
                    "operation": "all", "operations": list(KEM_OPS),
                    "warmup": 1, "counts": mem_counts, "sizes": sizes,
                    "mode": "memory_probe",
                },
                program_cmd=["kem_bench", "--memory-probe", "--single-algorithm", "--algorithm", alg],
            ),
        )


# ---------------------------------------------------------------------------
# Run metadata + config snapshots
# ---------------------------------------------------------------------------
def build_metadata() -> None:
    toolchain = {
        "profile": PROFILE,
        "label": "OpenSSL 3.2.0-alpha2 + oqs-provider 0.4.0 + liboqs 0.7.2 (Kyber round 3)",
        "openssl": {
            "name": "OpenSSL", "version": "3.2.0-alpha2", "tag": "openssl-3.2.0-alpha2",
            "commit": "1e6b4baf546f46211e4f5c389c961d9878bbd198",
            "prefix": "/opt/pqbench/openssl-3.2.0-alpha2",
            "lib_dir": "/opt/pqbench/openssl-3.2.0-alpha2/lib64",
            "bin_dir": "/opt/pqbench/openssl-3.2.0-alpha2/bin",
        },
        "liboqs": {
            "name": "liboqs", "version": "0.7.2", "tag": "0.7.2",
            "commit": "ea44f391fd8f43dad6d42026e5c631f82e561a5a",
            "prefix": "/opt/pqbench/liboqs-0.7.2", "lib_dir": "/opt/pqbench/liboqs-0.7.2/lib",
        },
        "oqs_provider": {
            "name": "oqs-provider", "version": "0.4.0", "tag": "0.4.0",
            "commit": "3f3d8a8cf331c73a26fe93a598273997cb54eb4f",
            "prefix": "/opt/pqbench/oqs-provider-0.4.0",
            "lib_dir": "/opt/pqbench/oqs-provider-0.4.0/lib",
            "module": "/opt/pqbench/oqs-provider-0.4.0/lib/oqsprovider.so",
            "module_present": True,
        },
        "providers": {"required": ["default", "oqsprovider"],
                      "module_path": "/opt/pqbench/oqs-provider-0.4.0/lib"},
    }
    metadata: dict[str, Any] = {
        "schema_version": "1.0",
        "run_id": RUN_ID,
        "profile": PROFILE,
        "mode": "validation",
        "data_class": "development-validation",
        "formal_data": False,
        "environment_class": ENV_CLASS,
        "environment": {
            "environment_class": ENV_CLASS,
            "formal_eligible": False,
            "reasons": [
                "WSL2 kernel: /proc/version matches microsoft|WSL",
                "synthetic fixture: environment facts are representative, not collected",
            ],
            "evidence": {
                "platform": "linux",
                "arch": "x86_64",
                "wsl": True,
                "container": False,
                "synthetic": True,
            },
        },
        "synthetic_fixture": True,
        "synthetic_note": (
            "SYNTHETIC TEST DATA generated by tests/fixtures/generate.py; "
            "not benchmark measurements and not valid for any scientific claim."
        ),
        "generated_at_utc": FIXTURE_TS,
        "toolchain": toolchain,
        "command": [
            "pqbench", "run", "--mode", "validation",
            "--groups", "x25519,kyber768,hqc128,p384_kyber768,kyber512",
            "--algorithms", "Kyber768,HQC-128",
            "--scenarios", "rtt_0ms,rtt_50ms",
            "--output-dir", "tests/fixtures/synthetic_run (synth)",
        ],
        "cert": {
            "type": "ecdsa",
            "curve": "P-256",
            "self_signed": True,
            "sha256": HAND_SHA,
            "fingerprint_sha256": HAND_SHA,
            "subject": "CN=pqbench-fixture-synthetic",
            "path": "certs/cert.pem",
        },
        "rtt": {
            "rtt_0ms": {
                "scenario": "rtt_0ms", "mode": "loopback", "configured_ms": 0,
                "status": "ok", "actual": {
                    "mean_ms": 0.05, "min_ms": 0.04, "max_ms": 0.07,
                    "packets_sent": 10, "packets_received": 10,
                    "source": "ping", "raw_log": "logs/ping_rtt_0ms.log",
                },
                "tolerance_ms": 5.0, "within_tolerance": True,
            },
            "rtt_50ms": {
                "scenario": "rtt_50ms", "mode": "netem_netns", "configured_ms": 50,
                "status": "ok", "actual": {
                    "mean_ms": 50.08, "min_ms": 49.9, "max_ms": 50.3,
                    "packets_sent": 10, "packets_received": 10,
                    "source": "ping", "raw_log": "logs/ping_rtt_50ms.log",
                },
                "tolerance_ms": 10.0, "within_tolerance": True,
            },
        },
        "rtt_actual": {
            "rtt_0ms": {"configured_ms": 0, "actual_mean_ms": 0.05, "source": "ping"},
            "rtt_50ms": {"configured_ms": 50, "actual_mean_ms": 50.08, "source": "ping"},
        },
        "affinity": {
            "enabled": True, "pinned": True, "client_cpu": 2, "server_cpu": 6,
            "client_taskset": ["taskset", "-c", "2"],
            "server_taskset": ["taskset", "-c", "6"],
            "same_core": False, "note": "pinned via taskset: client CPU 2, server CPU 6",
        },
        "cpu": {
            "logical_cpus": 8, "online_cpus": "0-7", "model_name": "Synthetic Fixture CPU",
            "governor": {"scaling_governor": "unavailable", "source": "unavailable"},
        },
        "perf": {"available": False, "reason": "synthetic fixture: perf not attempted"},
        "config_snapshots": {
            "toolchains.yaml": "config.snapshot/toolchains.yaml",
            "bench.yaml": "config.snapshot/bench.yaml",
            "algorithms.overrides.yaml": "config.snapshot/algorithms.overrides.yaml",
            "algorithms.yaml": "config.snapshot/algorithms.yaml",
        },
        "selection": {
            "groups": ["x25519", "kyber768", "hqc128", "p384_kyber768", "kyber512"],
            "benchmarked_groups": ["x25519", "kyber768", "hqc128", "p384_kyber768", "kyber512"],
            "algorithms": ["Kyber768", "HQC-128"],
            "benchmarked_algorithms": ["Kyber768", "HQC-128"],
            "scenarios": ["rtt_0ms", "rtt_50ms"],
            "baseline_group": BASELINE_GROUP,
            "target_failures": ["kyber512"],
        },
        "target_failures": [
            {
                "kind": "tls", "group": "kyber512", "scenario": "rtt_0ms",
                "status": "failed", "reason": "handshake_failed (crafted fixture failure)",
            },
            {
                "kind": "tls", "group": "kyber512", "scenario": "rtt_50ms",
                "status": "failed", "reason": "handshake_failed (crafted fixture failure)",
            },
        ],
        "warnings": [
            "synthetic fixture: values are hand-written for unit tests, not measured"
        ],
    }
    write_json(OUT / "metadata.json", metadata)


def copy_config_snapshots() -> None:
    snap = OUT / "config.snapshot"
    if snap.exists():
        shutil.rmtree(snap)
    snap.mkdir(parents=True, exist_ok=True)
    for name in ("bench.yaml", "toolchains.yaml", "algorithms.overrides.yaml"):
        src = REPO_ROOT / "config" / name
        if src.is_file():
            shutil.copy2(src, snap / name)
    # Minimal inventory snapshot for the fixture's groups/KEMs (the shape
    # produced by `pqbench discover`, reduced to what this synthetic run covers).
    inv = build_inventory()
    if yaml is not None:
        with open(snap / "algorithms.yaml", "w", encoding="utf-8", newline="\n") as fh:
            yaml.safe_dump(inv, fh, sort_keys=False, allow_unicode=True)
    else:  # pragma: no cover - PyYAML is expected in the test environment
        write_json(snap / "algorithms.yaml", inv)


def build_inventory() -> dict[str, Any]:
    """Fixture inventory snapshot (subset of `config/algorithms.yaml`)."""
    group_meta = {
        "x25519": {
            "algorithm": "X25519", "family": "classical", "category": "baseline",
            "classical_component": "X25519", "kem": None, "baseline": True,
            "primary_baseline": True, "security_bits": 128, "nist_level": None,
            "provider": "default", "source": "baseline_list",
        },
        "P-256": {
            "algorithm": "P-256", "family": "classical", "category": "baseline",
            "classical_component": "P-256", "kem": None, "baseline": True,
            "primary_baseline": False, "security_bits": 128, "nist_level": None,
            "provider": "default", "source": "baseline_list",
        },
        "kyber768": {
            "algorithm": "Kyber768", "family": "lattice", "category": "pure_pq",
            "classical_component": None, "kem": "Kyber768", "baseline": False,
            "primary_baseline": False, "security_bits": 192, "nist_level": 3,
            "provider": "oqsprovider", "source": "provider_capability",
        },
        "hqc128": {
            "algorithm": "HQC-128", "family": "code", "category": "pure_pq",
            "classical_component": None, "kem": "HQC-128", "baseline": False,
            "primary_baseline": False, "security_bits": 128, "nist_level": 1,
            "provider": "oqsprovider", "source": "provider_capability",
        },
        "p384_kyber768": {
            "algorithm": "Kyber768", "family": "lattice", "category": "hybrid",
            "classical_component": "P-384", "kem": "Kyber768", "baseline": False,
            "primary_baseline": False, "security_bits": 192, "nist_level": 3,
            "provider": "oqsprovider", "source": "provider_capability",
        },
        "kyber512": {
            "algorithm": "Kyber512", "family": "lattice", "category": "pure_pq",
            "classical_component": None, "kem": "Kyber512", "baseline": False,
            "primary_baseline": False, "security_bits": 128, "nist_level": 1,
            "provider": "oqsprovider", "source": "provider_capability",
            "failure_reason": "crafted fixture failure: group unavailable",
        },
    }
    groups: dict[str, Any] = {}
    for name, meta in group_meta.items():
        entry = {
            "group": name, "name": name, "algorithm": meta["algorithm"],
            "kem": meta["kem"], "family": meta["family"], "category": meta["category"],
            "classical_component": meta["classical_component"],
            "security_bits": meta["security_bits"], "nist_level": meta["nist_level"],
            "provider": meta["provider"], "baseline": meta["baseline"],
            "benchmark": True, "primary_baseline": meta["primary_baseline"],
            "source": meta["source"],
            "smoke": {"status": "not_tested", "ran": False,
                      "reason": "synthetic fixture: smoke status is not measured"},
            "failure_reason": meta.get("failure_reason"),
        }
        groups[name] = entry
    kems: dict[str, Any] = {}
    for alg, spec in KEM_SPECS.items():
        tls_groups = [g for g, m in group_meta.items() if m.get("kem") == alg]
        kems[alg] = {
            "name": alg, "algorithm": alg, "family": spec["family"],
            "category": spec["category"], "parameter_set": alg,
            "security_bits": 192 if alg == "Kyber768" else 128,
            "nist_level": 3 if alg == "Kyber768" else 1,
            "provider": "oqsprovider",
            "tls_name": "kyber768" if alg == "Kyber768" else "hqc128",
            "tls_groups": tls_groups,
            "tls_status": "exposed",
            "sizes": spec["sizes"],
            "discovered": True,
            "status": "ok",
            "benchmark": True,
            "smoke": {"status": "not_tested", "ran": False,
                      "reason": "synthetic fixture: smoke status is not measured"},
            "failure_reason": None,
        }
    return {
        "schema_version": "1.0",
        "generated_at_utc": FIXTURE_TS,
        "generated_by": "tests/fixtures/generate.py (SYNTHETIC fixture inventory)",
        "profile": PROFILE,
        "environment_class": ENV_CLASS,
        "baselines": [
            {"group": "x25519", "algorithm": "X25519", "family": "classical",
             "category": "baseline", "classical_component": "X25519",
             "primary": True, "configured": True},
            {"group": "P-256", "algorithm": "P-256", "family": "classical",
             "category": "baseline", "classical_component": "P-256",
             "primary": False, "configured": True},
        ],
        "primary_baseline": BASELINE_GROUP,
        "kems": kems,
        "groups": groups,
        "excluded": [],
        "counts": {"kems": len(kems), "groups": len(groups), "exposed_kems": len(kems)},
        "warnings": ["synthetic fixture inventory; not a discovery result"],
    }


def main() -> int:
    if OUT.exists():
        # Never delete the generator/README that live next to synthetic_run.
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    build_tls()
    build_kem()
    build_metadata()
    copy_config_snapshots()
    print(f"generated synthetic fixture at {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
