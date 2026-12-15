"""Independent reference aggregation for tests.

This module re-implements the raw-data -> statistics/slowdown formulas from
DESIGN_SPEC section 5.4 directly from the JSONL files, deliberately *without*
importing pqbench's aggregation code.  It is used to cross-check the real
``summary.json`` produced by the pipeline (and the synthetic fixture) so that
aggregation bugs are not mirrored by the tests.

Only the pieces needed by the tests are implemented; it is not a second
production implementation.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

import support


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return support.read_jsonl_strict(path)


def read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def median(values: Sequence[Any]) -> Optional[float]:
    return support.r7(values, 0.5)


def _nums(records: Iterable[Mapping[str, Any]], key: str) -> list[float]:
    out: list[float] = []
    for rec in records:
        value = rec.get(key)
        if support.is_number(value):
            out.append(float(value))
    return out


def _same_group(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return False
    al, bl = str(a).strip().lower(), str(b).strip().lower()
    if al == bl:
        return True
    aliases = {
        "p-256": {"p-256", "secp256r1", "prime256v1"},
        "secp256r1": {"p-256", "secp256r1", "prime256v1"},
        "prime256v1": {"p-256", "secp256r1", "prime256v1"},
    }
    return al in aliases and bl in aliases[al]


def _checks_all_true(checks: Any) -> bool:
    return isinstance(checks, dict) and all(bool(v) for v in checks.values())


def _identity_matches(rec: Mapping[str, Any], profile: Optional[str], run_id: Optional[str]) -> bool:
    if profile and rec.get("profile") not in (None, "") and str(rec.get("profile")) != str(profile):
        return False
    if run_id and rec.get("run_id") not in (None, "") and str(rec.get("run_id")) != str(run_id):
        return False
    return True


# ---------------------------------------------------------------------------
# TLS pair classification (independent implementation of the validity rules)
# ---------------------------------------------------------------------------
TLS_ERROR_KEYS = ("failed", "hrr", "resumed", "wrong_group", "wrong_version", "timeout", "other")


def _pair_classification(
    client: Optional[Mapping[str, Any]],
    server: Optional[Mapping[str, Any]],
    group: str,
    *,
    probe: bool = False,
) -> Optional[str]:
    """Return None for a valid pair, else the error bucket name."""
    if client is None or server is None:
        return "failed"

    def timeout(rec: Mapping[str, Any]) -> bool:
        st = rec.get("status")
        if isinstance(st, str) and st.strip().lower() == "timeout":
            return True
        err = rec.get("error")
        return isinstance(err, str) and "timeout" in err.lower()

    if timeout(client) or timeout(server):
        return "timeout"
    for rec in (client, server):
        checks = rec.get("checks") if isinstance(rec.get("checks"), dict) else {}
        if rec.get("hrr") is True or checks.get("no_hrr") is False or checks.get("hrr") is False:
            return "hrr"
        for key in ("clienthello_count", "serverhello_count"):
            if support.is_number(rec.get(key)) and rec[key] > 1:
                return "hrr"
    for rec in (client, server):
        checks = rec.get("checks") if isinstance(rec.get("checks"), dict) else {}
        if rec.get("session_reused") is True or checks.get("session_reused") is False or checks.get("resumed") is True:
            return "resumed"
    for rec in (client, server):
        checks = rec.get("checks") if isinstance(rec.get("checks"), dict) else {}
        for key in ("negotiated_group", "expected_group"):
            value = rec.get(key)
            if value is not None and not _same_group(value, group):
                return "wrong_group"
        if checks.get("group_ok") is False or checks.get("wrong_group") is True:
            return "wrong_group"
    for rec in (client, server):
        checks = rec.get("checks") if isinstance(rec.get("checks"), dict) else {}
        ver = rec.get("tls_version")
        if ver is not None and str(ver) not in ("TLSv1.3", "TLS1.3", "TLS 1.3"):
            return "wrong_version"
        if checks.get("tls_version_ok") is False or checks.get("version_ok") is False or checks.get("wrong_version") is True:
            return "wrong_version"
    for rec in (client, server):
        if rec.get("status") != "ok" or rec.get("ok") is not True:
            return "failed"
    # scalar invariants + "other" checks
    for rec, side in ((client, "client"), (server, "server")):
        checks = rec.get("checks") if isinstance(rec.get("checks"), dict) else {}
        if rec.get("session_reused") not in (None, False):
            return "other"
        if rec.get("hrr") not in (None, False):
            return "other"
        if rec.get("early_data") not in (None, False):
            return "other"
        if rec.get("new_session_tickets") not in (None, 0):
            return "other"
        if rec.get("client_key_shares") not in (None, 1):
            return "other"
        if rec.get("server_key_shares") not in (None, 1):
            return "other"
        if side == "client" and rec.get("cert_verify_ok") is not True:
            return "other"
        for key, value in checks.items():
            if value is False and key not in ("group_ok", "tls_version_ok", "version_ok", "wrong_group",
                                              "wrong_version", "no_hrr", "hrr", "session_reused",
                                              "resumed", "session_not_reused", "resumed"):
                return "other"
        if not probe and rec.get("timing_instrumented") is True:
            return "other"
        if not probe:
            duration = rec.get("duration_ns")
            if not support.is_number(duration) or duration < 0:
                return "other"
    return None


def _tls_join(
    client_records: Sequence[Mapping[str, Any]],
    server_records: Sequence[Mapping[str, Any]],
    group: str,
    *,
    profile: Optional[str] = None,
    run_id: Optional[str] = None,
    probe: bool = False,
) -> dict[str, Any]:
    """Join client/server records on connection_index and classify every attempt."""
    client_by: dict[int, dict] = {}
    server_by: dict[int, dict] = {}
    client_kept = 0
    server_kept = 0
    for rec in client_records:
        if not _identity_matches(rec, profile, run_id):
            continue
        idx = rec.get("connection_index")
        if isinstance(idx, int) and not isinstance(idx, bool) and idx not in client_by:
            client_by[idx] = dict(rec)
            client_kept += 1
    for rec in server_records:
        if not _identity_matches(rec, profile, run_id):
            continue
        idx = rec.get("connection_index")
        if isinstance(idx, int) and not isinstance(idx, bool) and idx not in server_by:
            server_by[idx] = dict(rec)
            server_kept += 1

    errors = {key: 0 for key in TLS_ERROR_KEYS}
    valid: list[tuple[dict, dict]] = []
    warmup_attempts = 0
    indices = sorted(set(client_by) | set(server_by))
    for idx in indices:
        c = client_by.get(idx)
        s = server_by.get(idx)
        phases = {(r.get("phase") if r else None) for r in (c, s)}
        is_warmup = phases == {"warmup"} or ("warmup" in phases and "measure" not in phases)
        if is_warmup:
            warmup_attempts += 1
        bucket = _pair_classification(c, s, group, probe=probe)
        if probe:
            # Heap-probe validity: both sides, measure, valid, timing_instrumented=true.
            if bucket is None:
                if not (c and s and c.get("phase") == "measure" and s.get("phase") == "measure"
                        and c.get("timing_instrumented") is True and s.get("timing_instrumented") is True):
                    bucket = "other"
                else:
                    for rec in (c, s):
                        for key in ("heap_baseline_bytes", "heap_peak_bytes", "heap_peak_delta_bytes",
                                    "heap_alloc_bytes_total", "heap_alloc_count", "rss_kib"):
                            if not support.is_number(rec.get(key)):
                                bucket = "other"
            if bucket is None:
                valid.append((c, s))
            elif not is_warmup:
                errors[bucket] += 1
            continue
        # Timing validity: both sides must be measured-phase valid pairs.
        if bucket is None:
            if not (c and s and c.get("phase") == "measure" and s.get("phase") == "measure"):
                bucket = "other"
        if bucket is None:
            valid.append((c, s))
        elif not is_warmup:
            errors[bucket] += 1
    return {
        "valid_pairs": valid,
        "errors": {"total": sum(errors.values()), **errors},
        "records": {
            "client": client_kept,
            "server": server_kept,
            "warmup": warmup_attempts,
            "measured": len(valid),
        },
        "indices": indices,
        "client_by": client_by,
        "server_by": server_by,
    }


# ---------------------------------------------------------------------------
# TLS per-group / per-scenario reference metrics
# ---------------------------------------------------------------------------
def tls_group_metrics(
    run_dir: Path,
    scenario: str,
    group: str,
    *,
    profile: Optional[str] = None,
    run_id: Optional[str] = None,
) -> dict[str, Any]:
    """Compute timing/CPU/bytes/errors/process-RSS/heap-probe reference metrics."""
    d = Path(run_dir) / "raw" / "tls" / scenario / group
    client_records = read_jsonl(d / "timing.client.jsonl")
    server_records = read_jsonl(d / "timing.server.jsonl")
    join = _tls_join(client_records, server_records, group, profile=profile, run_id=run_id)
    pairs = join["valid_pairs"]
    client_dur = [float(c["duration_ns"]) for c, _ in pairs]
    server_dur = [float(s["duration_ns"]) for _, s in pairs]
    client_cpu = [float(c["cpu_ns"]) for c, _ in pairs if support.is_number(c.get("cpu_ns"))]
    server_cpu = [float(s["cpu_ns"]) for _, s in pairs if support.is_number(s.get("cpu_ns"))]
    tcp_connect = [float(c["tcp_connect_ns"]) for c, _ in pairs if support.is_number(c.get("tcp_connect_ns"))]
    scopes = {c.get("bytes_scope") for c, _ in pairs} | {s.get("bytes_scope") for _, s in pairs}
    scope: Optional[str]
    if len(scopes) == 1 and next(iter(scopes)) in ("wire", "handshake_messages"):
        scope = next(iter(scopes))
    else:
        scope = "mixed" if scopes else "unknown"
    if scope == "wire":
        wire = [float(c["handshake_wire_bytes"]) for c, _ in pairs if support.is_number(c.get("handshake_wire_bytes"))]
        message_bytes = [float(c["handshake_message_bytes"]) for c, _ in pairs
                         if support.is_number(c.get("handshake_message_bytes"))]
    elif scope == "handshake_messages":
        wire = []
        message_bytes = [float(c["handshake_message_bytes"]) for c, _ in pairs
                         if support.is_number(c.get("handshake_message_bytes"))]
    else:
        wire = []
        message_bytes = []
    # Only count message bytes when all valid pairs agree on scope == handshake_messages;
    # for S_bytes scopes are never mixed.
    clienthello = [float(c["clienthello_bytes"]) for c, _ in pairs if support.is_number(c.get("clienthello_bytes"))]

    def proc_rss(role: str) -> dict[str, Any]:
        proc = read_json(d / f"timing.{role}.process.json")
        rss = (proc or {}).get("rss") or {}
        valid = rss.get("valid") is True
        return {
            "present": proc is not None,
            "valid": valid,
            "baseline_kib": rss.get("baseline_kib"),
            "peak_kib": rss.get("peak_kib") if valid else None,
            "end_kib": rss.get("end_kib"),
            "status": (proc or {}).get("status"),
        }

    # Heap probe (single-handshake allocation probe) if present.
    heap: Optional[dict[str, Any]] = None
    hp_client = read_jsonl(d / "heap_probe.client.jsonl")
    hp_server = read_jsonl(d / "heap_probe.server.jsonl")
    if hp_client or hp_server:
        hjoin = _tls_join(hp_client, hp_server, group, profile=profile, run_id=run_id, probe=True)
        hpairs = hjoin["valid_pairs"]
        heap = {
            "n": len(hpairs),
            "server_median": median([float(s.get("heap_peak_delta_bytes")) for _, s in hpairs]),
            "client_median": median([float(c.get("heap_peak_delta_bytes")) for c, _ in hpairs]),
            "errors": hjoin["errors"],
            "records": hjoin["records"],
        }

    return {
        "group": group,
        "scenario": scenario,
        "client": {
            "n": len(client_dur),
            "duration": support.r7_stats(client_dur),
            "cpu_median": median(client_cpu),
            "tcp_connect_median": median(tcp_connect),
        },
        "server": {
            "n": len(server_dur),
            "duration": support.r7_stats(server_dur),
            "cpu_median": median(server_cpu),
        },
        "bytes": {
            "scope": scope,
            "wire_median": median(wire) if scope == "wire" else None,
            "message_median": median(message_bytes) if message_bytes else None,
            "clienthello_median": median(clienthello) if clienthello else None,
        },
        "errors": join["errors"],
        "records": join["records"],
        "process": {"client": proc_rss("client"), "server": proc_rss("server")},
        "heap": heap,
    }


def tls_slowdowns(
    run_dir: Path,
    scenario: str,
    base_group: str,
    group: str,
    *,
    profile: Optional[str] = None,
    run_id: Optional[str] = None,
) -> dict[str, Any]:
    """Independent S_* values for one group/scenario (baseline from same run)."""
    base = tls_group_metrics(run_dir, scenario, base_group, profile=profile, run_id=run_id)
    cur = base if group == base_group else tls_group_metrics(run_dir, scenario, group, profile=profile, run_id=run_id)

    def ratio(a: Any, b: Any) -> Optional[float]:
        if not support.is_number(a) or not support.is_number(b) or float(b) == 0.0:
            return None
        return float(a) / float(b)

    def delta(a: Any, b: Any) -> Optional[float]:
        if not support.is_number(a) or not support.is_number(b) or float(b) == 0.0:
            return None
        return (float(a) - float(b)) / float(b)

    t_g = cur["client"]["duration"]["median"]
    t_b = base["client"]["duration"]["median"]
    s_bytes: Optional[float] = None
    if cur["bytes"]["scope"] == base["bytes"]["scope"] and cur["bytes"]["scope"] in ("wire", "handshake_messages"):
        if cur["bytes"]["scope"] == "wire":
            s_bytes = ratio(cur["bytes"]["wire_median"], base["bytes"]["wire_median"])
        else:
            s_bytes = ratio(cur["bytes"]["message_median"], base["bytes"]["message_median"])
    heap_g = (cur.get("heap") or {}).get("server_median")
    heap_b = (base.get("heap") or {}).get("server_median")
    return {
        "S_time": ratio(t_g, t_b),
        "S_time_delta": delta(t_g, t_b),
        "S_cpu_client": ratio(cur["client"]["cpu_median"], base["client"]["cpu_median"]),
        "S_cpu_server": ratio(cur["server"]["cpu_median"], base["server"]["cpu_median"]),
        "S_bytes": s_bytes,
        "S_mem_peak_rss": ratio(cur["process"]["server"]["peak_kib"], base["process"]["server"]["peak_kib"]),
        "S_mem_heap": ratio(heap_g, heap_b) if heap_g is not None and heap_b is not None else None,
        "baseline": base,
        "group_metrics": cur,
    }


# ---------------------------------------------------------------------------
# KEM reference metrics
# ---------------------------------------------------------------------------
def kem_metrics(
    run_dir: Path,
    alg: str,
    *,
    profile: Optional[str] = None,
    run_id: Optional[str] = None,
) -> dict[str, Any]:
    d = Path(run_dir) / "raw" / "kem" / alg
    records = read_jsonl(d / "timing.jsonl")
    memory_records = read_jsonl(d / "memory.jsonl")

    def keep(rec: Mapping[str, Any]) -> bool:
        return _identity_matches(rec, profile, run_id)

    timing = [r for r in records if keep(r)]
    validation = next((r for r in timing if r.get("record_type") == "validation"), None)
    samples = [r for r in timing if r.get("record_type") == "sample"]

    def valid_sample(rec: Mapping[str, Any], *, memory: bool = False) -> bool:
        if rec.get("phase") != "measure" or rec.get("ok") is not True or rec.get("status") != "ok":
            return False
        if rec.get("timing_instrumented") is True and not memory:
            return False
        if memory and rec.get("timing_instrumented") is not True:
            return False
        checks = rec.get("checks")
        if isinstance(checks, dict) and not all(bool(v) for v in checks.values()):
            return False
        return support.is_number(rec.get("duration_ns")) and rec["duration_ns"] >= 0

    measured_valid = [r for r in samples if valid_sample(r, memory=False)]
    warmup_valid = [r for r in samples if r.get("phase") == "warmup" and r.get("ok") is True
                    and r.get("status") == "ok" and _checks_all_true(r.get("checks") or {})]
    failed_samples = [r for r in samples if r.get("ok") is False or r.get("status") not in (None, "ok")]
    ops: dict[str, Any] = {}
    for op in ("keygen", "encaps", "decaps"):
        vals = [float(r["duration_ns"]) for r in measured_valid if r.get("operation") == op]
        ops[op] = support.r7_stats(vals)

    # Memory probe (timing_instrumented=true measured samples).
    mem_valid = [r for r in memory_records if keep(r) and r.get("record_type") == "sample" and valid_sample(r, memory=True)]
    mem_ops: dict[str, Any] = {}
    for op in ("keygen", "encaps", "decaps"):
        recs = [r for r in mem_valid if r.get("operation") == op]
        mem_ops[op] = {
            "n": len(recs),
            "heap_peak_delta_median": median([float(r.get("heap_peak_delta_bytes")) for r in recs]),
            "heap_alloc_count_median": median([float(r.get("heap_alloc_count")) for r in recs]),
            "heap_alloc_total_median": median([float(r.get("heap_alloc_bytes_total")) for r in recs]),
        }
    proc = read_json(d / "timing.process.json")
    rss = (proc or {}).get("rss") or {}
    sizes = {}
    for rec in (validation, proc or {}):
        src = rec.get("sizes") if isinstance(rec.get("sizes"), dict) else rec
        for field in ("public_key_bytes", "secret_key_bytes", "ciphertext_bytes", "shared_secret_bytes"):
            if support.is_number(src.get(field)):
                sizes[field] = src[field]
    return {
        "validation": {
            "present": validation is not None,
            "self_test_ok": bool(validation and validation.get("ok") is True and validation.get("status") == "ok"
                                 and _checks_all_true(validation.get("checks") or {})),
            "measured_samples_verified": len(measured_valid),
            "warmup_samples_verified": len(warmup_valid),
            "samples_verified": len(measured_valid) + len(warmup_valid),
            "failed_samples": len(failed_samples),
            "sizes": sizes,
        },
        "operations": ops,
        "memory": {
            "process": {
                "rss_baseline_kib": rss.get("baseline_kib"),
                "rss_peak_kib": rss.get("peak_kib"),
                "rss_end_kib": rss.get("end_kib"),
                "valid": rss.get("valid"),
                "source_file": "raw/kem/%s/timing.process.json" % alg,
            },
            "operations": mem_ops,
        },
        "records": {
            "total": len(timing),
            "validation": sum(1 for r in timing if r.get("record_type") == "validation"),
            "samples": len(samples),
            "measured_valid": len(measured_valid),
            "warmup_valid": len(warmup_valid),
        },
    }


__all__ = [
    "read_jsonl", "read_json", "median", "tls_group_metrics", "tls_slowdowns",
    "kem_metrics", "TLS_ERROR_KEYS", "_same_group",
]
