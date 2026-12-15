"""Schema 1.0 constants, validators, atomic writers and CSV builders.

This module is the single place that knows the on-disk schema constants for the
benchmark platform: raw JSONL sample/validation records, process JSON, the
canonical ``summary.json`` shape, ``summary.csv`` / ``slowdowns.csv`` columns
and the tidy long-format CSV encodings.

It has no third-party dependencies and can be imported by orchestration, the
aggregation layer, tests and documentation tooling.
"""

from __future__ import annotations

import csv
import datetime as _dt
import io
import json
import math
import os
import pathlib
import tempfile
from typing import Any, Iterable, Mapping, Sequence

# ---------------------------------------------------------------------------
# Version / method constants
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "1.0"
QUANTILE_METHOD = "linear_r7"

BENCHMARKS = ("kem", "tls")
RECORD_TYPES = ("sample", "validation")
PROCESS_RECORD_TYPE = "process"
PHASES = ("warmup", "measure", "validation")
ROLES = ("single", "client", "server")

KEM_OPERATIONS = ("keygen", "encaps", "decaps")
TLS_OPERATION = "tls_handshake"

TLS_VALID_VERSIONS = ("TLSv1.3", "TLS1.3", "TLS 1.3")
BYTES_SCOPES = ("wire", "handshake_messages")

#: Baseline group ordering used when discovery/inventory does not supply one.
DEFAULT_BASELINE_GROUPS = ("x25519", "P-256")
DEFAULT_BASELINE_GROUP = "x25519"

#: Keys copied into the baseline group's report rows / summary.
BASELINE_DISPLAY_NAMES = {
    "x25519": "X25519",
    "p-256": "P-256",
    "p-384": "P-384",
    "p-521": "P-521",
    "x448": "X448",
}

#: Prefix -> classical component for oqs-provider hybrid TLS group names.
HYBRID_CLASSICAL_COMPONENTS = {
    "p256": "P-256",
    "p384": "P-384",
    "p521": "P-521",
    "x25519": "X25519",
    "x448": "X448",
}

#: Slowdown keys required by DESIGN_SPEC 5.4.
SLOWDOWN_KEYS = (
    "S_time",
    "S_time_delta",
    "S_cpu_client",
    "S_cpu_server",
    "S_bytes",
    "S_mem_peak_rss",
    "S_mem_heap",
)

#: Core slowdown ratios: these determine the row status.  A missing/invalid
#: core ratio (or zero denominator) makes the row ``not_computed``.
SLOWDOWN_CORE_KEYS = (
    "S_time",
    "S_time_delta",
    "S_cpu_client",
    "S_cpu_server",
    "S_bytes",
)

#: Optional memory ratios: reported when available; may be null with an
#: explanatory note (e.g. heap probe only at rtt_0ms) without forcing
#: ``not_computed``.  S_mem_peak_rss is server-side; client extras are retained
#: in summary.json.
SLOWDOWN_OPTIONAL_KEYS = (
    "S_mem_peak_rss",
    "S_mem_heap",
)

#: Additive slowdown keys retained in summary.json (not in the CSV columns).
EXTRA_SLOWDOWN_KEYS = (
    "S_mem_peak_rss_server",
    "S_mem_peak_rss_client",
    "S_mem_heap_server",
    "S_mem_heap_client",
)

SLOWDOWN_STATUSES = ("ok", "not_computed", "failed", "large_message")

#: Raw TLS validity invariants that must hold on both client and server records
#: when the field is present.  Missing optional fields are tolerated so older
#: or minimal fixtures still aggregate, but any present field must agree.
TLS_SCALAR_INVARIANTS = {
    "cert_verify_ok": True,
    "session_reused": False,
    "hrr": False,
    "early_data": False,
    "new_session_tickets": 0,
    "client_key_shares": 1,
    "server_key_shares": 1,
}

#: Error buckets for TLS scenario accounting (mutually exclusive per attempt).
TLS_ERROR_BUCKETS = (
    "failed",
    "hrr",
    "resumed",
    "wrong_group",
    "wrong_version",
    "timeout",
    "other",
)

# ---------------------------------------------------------------------------
# CSV column contracts (DESIGN_SPEC 5.4)
# ---------------------------------------------------------------------------

SUMMARY_CSV_COLUMNS = (
    "benchmark",
    "scenario",
    "group",
    "algorithm",
    "family",
    "category",
    "role",
    "operation",
    "phase",
    "n",
    "median",
    "p95",
    "p99",
    "min",
    "max",
    "mean",
    "unit",
    "status",
    "source_file",
)

SLOWDOWNS_CSV_COLUMNS = (
    "scenario",
    "group",
    "algorithm",
    "family",
    "category",
    "baseline_group",
    "S_time",
    "S_time_delta",
    "S_cpu_client",
    "S_cpu_server",
    "S_bytes",
    "S_mem_peak_rss",
    "S_mem_heap",
    "status",
    "note",
)

#: CSV memory-row metric encodings.  The long CSV has no dedicated metric
#: column, so the memory metric is encoded in ``operation`` as
#: ``memory.<metric>`` (KEM heap rows: ``memory.<op>.<metric>``).
PROCESS_RSS_METRICS = (
    ("rss_baseline", "rss_baseline_kib"),
    ("rss_peak", "rss_peak_kib"),
    ("rss_end", "rss_end_kib"),
    ("rss_delta_peak", "rss_delta_peak_kib"),
    ("rss_delta_end", "rss_delta_end_kib"),
)

HEAP_METRICS = (
    ("heap_baseline", "heap_baseline_bytes"),
    ("heap_peak", "heap_peak_bytes"),
    ("heap_peak_delta", "heap_peak_delta_bytes"),
    ("heap_alloc_total", "heap_alloc_bytes_total"),
    ("heap_free_total", "heap_free_bytes_total"),
    ("heap_alloc_count", "heap_alloc_count"),
    ("heap_live_after", "heap_live_bytes_after"),
)

HEAP_COUNT_METRICS = ("heap_alloc_count",)

#: RSS trend CSV metrics: (suffix, summary key, unit).  The operation name is
#: ``memory.long_run.<suffix>`` for dedicated long-run traces and
#: ``memory.timing_rss.<suffix>`` for the timing-run rss_kib fallback.
RSS_TREND_CSV_METRICS = (
    ("first", "first_kib", "bytes"),
    ("last", "last_kib", "bytes"),
    ("max", "max_kib", "bytes"),
    ("delta", "delta_kib", "bytes"),
    ("retained", "retained_kib", "bytes"),
    ("slope", "slope_kib_per_connection", "KiB/connection"),
)
LONGRUN_CSV_METRICS = tuple((f"long_run.{suffix}", key, unit) for suffix, key, unit in RSS_TREND_CSV_METRICS)

#: Human-readable labels used by reports (kept here so report/plotting agree).
HEAP_FIELD_LABELS = {
    "heap_baseline_bytes": "heap baseline (B)",
    "heap_peak_bytes": "heap peak (B)",
    "heap_peak_delta_bytes": "heap peak delta (B)",
    "heap_alloc_bytes_total": "heap alloc total (B)",
    "heap_free_bytes_total": "heap free total (B)",
    "heap_alloc_count": "heap alloc count",
    "heap_live_bytes_after": "heap live after (B)",
}


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

def utc_now_iso() -> str:
    """Current UTC time as ISO-8601 ``YYYY-MM-DDTHH:MM:SSZ``."""
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def schema_version_ok(record: Mapping[str, Any]) -> bool:
    return str(record.get("schema_version", "")) == SCHEMA_VERSION


def is_number(value: Any) -> bool:
    """True for finite int/float values (bools are *not* numbers here)."""
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def format_number(value: Any) -> str:
    """Deterministic CSV/formatted representation of a scalar metric.

    ``None`` -> ``""``; integral floats are printed without a decimal point;
    non-integral floats use Python's shortest round-trip ``repr`` so that
    hand-computed expected values compare exactly after parsing.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return ""
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        return repr(value)
    return str(value)


def to_bytes_from_kib(value: Any) -> Any:
    """Exact KiB -> bytes conversion; ``None`` stays ``None``."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value * 1024
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return int(round(value * 1024.0))
    return None


# ---------------------------------------------------------------------------
# Atomic writers
# ---------------------------------------------------------------------------

def atomic_write_bytes(path: os.PathLike | str, data: bytes, *, mode: int = 0o644) -> pathlib.Path:
    """Write ``data`` to ``path`` atomically (temp file in same dir + replace)."""
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix="." + target.name + ".", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def atomic_write_text(path: os.PathLike | str, text: str, *, encoding: str = "utf-8", mode: int = 0o644) -> pathlib.Path:
    return atomic_write_bytes(path, text.encode(encoding), mode=mode)


def atomic_write_json(path: os.PathLike | str, obj: Any, *, indent: int = 2) -> pathlib.Path:
    """Write canonical JSON (UTF-8, insertion order, newline terminated)."""
    text = json.dumps(obj, indent=indent, ensure_ascii=False, allow_nan=False)
    return atomic_write_text(path, text + "\n")


def atomic_write_csv(
    path: os.PathLike | str,
    columns: Sequence[str],
    rows: Iterable[Mapping[str, Any] | Sequence[Any]],
) -> pathlib.Path:
    """Write a CSV with stable column order, ``\\n`` line endings, atomically."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(list(columns))
    for row in rows:
        if isinstance(row, Mapping):
            values = [row.get(column) for column in columns]
        else:
            values = list(row)
            if len(values) != len(columns):
                raise ValueError(f"CSV row has {len(values)} values, expected {len(columns)}")
        writer.writerow([format_number(v) if not isinstance(v, str) else v for v in values])
    return atomic_write_bytes(path, buffer.getvalue().encode("utf-8"))


# ---------------------------------------------------------------------------
# Validators (used for pre-aggregation sanity checks and by tests/validate)
# ---------------------------------------------------------------------------

def validate_sample_record(record: Any) -> list[str]:
    """Return a list of schema issues for a raw sample/validation record.

    Empty list means the record is structurally valid.  Aggregation is more
    tolerant than this validator (it derives missing context from paths and
    records warnings), but every record emitted by the harnesses should pass.
    """
    issues: list[str] = []
    if not isinstance(record, dict):
        return ["record is not a JSON object"]
    if record.get("schema_version") != SCHEMA_VERSION:
        issues.append(f"schema_version must be {SCHEMA_VERSION!r}, got {record.get('schema_version')!r}")
    record_type = record.get("record_type")
    if record_type not in RECORD_TYPES:
        issues.append(f"record_type must be one of {RECORD_TYPES}, got {record_type!r}")
    benchmark = record.get("benchmark")
    if benchmark not in BENCHMARKS:
        issues.append(f"benchmark must be one of {BENCHMARKS}, got {benchmark!r}")
    if record.get("run_id") in (None, ""):
        issues.append("missing run_id")
    if record.get("profile") in (None, ""):
        issues.append("missing profile")
    if record_type == "sample":
        if record.get("phase") not in ("warmup", "measure"):
            issues.append(f"phase must be warmup/measure, got {record.get('phase')!r}")
        if "ok" not in record or not isinstance(record.get("ok"), bool):
            issues.append("ok must be a boolean")
        if record.get("status") in (None, ""):
            issues.append("missing status")
        duration = record.get("duration_ns")
        if duration is not None and not is_number(duration):
            issues.append("duration_ns must be numeric or null")
        if benchmark == "kem":
            if record.get("operation") not in KEM_OPERATIONS:
                issues.append(f"operation must be one of {KEM_OPERATIONS}, got {record.get('operation')!r}")
        if benchmark == "tls":
            if record.get("connection_index") is None:
                issues.append("missing connection_index")
            scope = record.get("bytes_scope")
            if scope is not None and scope not in BYTES_SCOPES:
                issues.append(f"bytes_scope must be one of {BYTES_SCOPES}, got {scope!r}")
            if record.get("timing_instrumented") is True and record.get("phase") == "measure":
                # Valid for heap_probe JSONL, invalid only when placed in timing JSONL;
                # the validator cannot know the filename, so only check types here.
                pass
        if record.get("checks") is not None and not isinstance(record.get("checks"), dict):
            issues.append("checks must be an object")
    elif record_type == "validation":
        if record.get("phase") not in (None, "validation"):
            issues.append("validation record phase should be 'validation'")
        if benchmark == "kem" and record.get("operation") not in (None, "self_test"):
            issues.append("KEM validation record operation should be 'self_test'")
    return issues


def validate_process_record(record: Any) -> list[str]:
    """Return a list of schema issues for a process JSON object."""
    issues: list[str] = []
    if not isinstance(record, dict):
        return ["process JSON is not an object"]
    if record.get("schema_version") != SCHEMA_VERSION:
        issues.append(f"schema_version must be {SCHEMA_VERSION!r}, got {record.get('schema_version')!r}")
    if record.get("record_type") != PROCESS_RECORD_TYPE:
        issues.append(f"record_type must be {PROCESS_RECORD_TYPE!r}, got {record.get('record_type')!r}")
    if record.get("benchmark") not in BENCHMARKS:
        issues.append(f"benchmark must be one of {BENCHMARKS}, got {record.get('benchmark')!r}")
    if record.get("role") not in ROLES:
        issues.append(f"role must be one of {ROLES}, got {record.get('role')!r}")
    rss = record.get("rss")
    if rss is not None and not isinstance(rss, dict):
        issues.append("rss must be an object")
    if rss is not None and isinstance(rss, dict):
        for key in ("baseline_kib", "peak_kib", "end_kib"):
            if key in rss and rss[key] is not None and not is_number(rss[key]):
                issues.append(f"rss.{key} must be numeric or null")
        if "valid" in rss and not isinstance(rss["valid"], bool):
            issues.append("rss.valid must be a boolean")
    if record.get("status") not in (None, "ok", "failed"):
        issues.append(f"status should be ok/failed, got {record.get('status')!r}")
    return issues


def validate_inventory(inventory: Any) -> list[str]:
    """Light structural validation of a parsed ``config/algorithms.yaml``.

    Returns a list of issue strings (empty list == no structural problems).
    Unknown/extra fields are allowed; this only checks the keys the aggregation
    layer relies on.
    """
    issues: list[str] = []
    if not isinstance(inventory, dict):
        return ["inventory is not a mapping"]
    if "schema_version" in inventory and str(inventory.get("schema_version")) != SCHEMA_VERSION:
        issues.append(f"inventory schema_version {inventory.get('schema_version')!r} != {SCHEMA_VERSION!r}")
    kems = inventory.get("kems")
    if kems is not None and not isinstance(kems, (dict, list)):
        issues.append("inventory.kems must be a mapping or list")
    if isinstance(kems, list):
        for index, entry in enumerate(kems):
            if not isinstance(entry, dict) or not entry.get("name"):
                issues.append(f"inventory.kems[{index}] must be an object with 'name'")
    elif isinstance(kems, dict):
        for name, entry in kems.items():
            if not isinstance(entry, dict):
                issues.append(f"inventory.kems[{name!r}] must be an object")
    groups = inventory.get("groups")
    if groups is not None and not isinstance(groups, (dict, list)):
        issues.append("inventory.groups must be a mapping or list")
    if isinstance(groups, dict):
        for name, entry in groups.items():
            if not isinstance(entry, dict):
                issues.append(f"inventory.groups[{name!r}] must be an object")
    elif isinstance(groups, list):
        for index, entry in enumerate(groups):
            if not isinstance(entry, dict) or not (entry.get("group") or entry.get("name")):
                issues.append(f"inventory.groups[{index}] must be an object with 'group' or 'name'")
    baselines = inventory.get("baselines")
    if baselines is not None and not isinstance(baselines, (list, dict)):
        issues.append("inventory.baselines must be a list or mapping")
    excluded = inventory.get("excluded")
    if excluded is not None and not isinstance(excluded, list):
        issues.append("inventory.excluded must be a list")
    return issues


# ---------------------------------------------------------------------------
# CSV row builders
# ---------------------------------------------------------------------------

def _row(
    benchmark: str,
    scenario: str,
    group: str,
    algorithm: Any,
    family: Any,
    category: Any,
    role: str,
    operation: str,
    phase: str,
    n: Any,
    median: Any,
    p95: Any = None,
    p99: Any = None,
    minimum: Any = None,
    maximum: Any = None,
    mean: Any = None,
    unit: str = "",
    status: Any = "",
    source_file: Any = "",
) -> dict[str, Any]:
    return {
        "benchmark": benchmark,
        "scenario": scenario,
        "group": group,
        "algorithm": algorithm,
        "family": family,
        "category": category,
        "role": role,
        "operation": operation,
        "phase": phase,
        "n": n,
        "median": median,
        "p95": p95,
        "p99": p99,
        "min": minimum,
        "max": maximum,
        "mean": mean,
        "unit": unit,
        "status": status,
        "source_file": source_file,
    }


def _tls_scenario_order(summary: Mapping[str, Any]) -> list[str]:
    tls = summary.get("tls") or {}
    order = tls.get("scenario_order")
    if isinstance(order, list) and order:
        return [str(s) for s in order]
    seen: list[str] = []
    baseline = tls.get("baseline") or {}
    if isinstance(baseline, dict):
        for sid in baseline:
            if sid not in seen:
                seen.append(sid)
    for group_info in (tls.get("groups") or {}).values():
        for sid in (group_info.get("scenarios") or {}):
            if sid not in seen:
                seen.append(sid)
    return seen


def _mem_row(
    benchmark: str,
    scenario: str,
    group: str,
    algorithm: Any,
    family: Any,
    category: Any,
    role: str,
    operation: str,
    n: Any,
    value: Any,
    unit: str,
    status: Any,
    source_file: Any,
) -> dict[str, Any]:
    return _row(
        benchmark=benchmark,
        scenario=scenario,
        group=group,
        algorithm=algorithm,
        family=family,
        category=category,
        role=role,
        operation=operation,
        phase="measure",
        n=n,
        median=value,
        unit=unit,
        status=status,
        source_file=source_file,
    )


def summary_csv_rows(summary: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Build tidy long-format rows for ``summary.csv`` from ``summary.json``.

    Row order is deterministic: KEM timing (algorithms x operations), KEM
    memory, then for each scenario in scenario order, each group (baseline
    first), TLS timing (client, server), heap-probe rows, process RSS rows and
    long-run RSS rows.

    Memory metrics are encoded in ``operation`` (``memory.<metric>``; KEM heap
    rows ``memory.<op>.<metric>``).  Process RSS / long-run RSS values are
    emitted in bytes (exact KiB x 1024); heap rows are already bytes; allocation
    counts use unit ``count``.  ``summary.json`` retains the raw KiB values.
    """
    rows: list[dict[str, Any]] = []
    kem = summary.get("kem") or {}
    algorithms = kem.get("algorithms") or {}

    # --- KEM timing ------------------------------------------------------
    for alg, info in algorithms.items():
        ops = info.get("operations") or {}
        source = info.get("raw_timing_source") or f"raw/kem/{alg}/timing.jsonl"
        for op, stats in ops.items():
            if not isinstance(stats, dict):
                continue
            rows.append(
                _row(
                    benchmark="kem",
                    scenario="",
                    group="",
                    algorithm=alg,
                    family=info.get("family"),
                    category=info.get("category"),
                    role="single",
                    operation=op,
                    phase="measure",
                    n=stats.get("n"),
                    median=stats.get("median_ns"),
                    p95=stats.get("p95_ns"),
                    p99=stats.get("p99_ns"),
                    minimum=stats.get("min_ns"),
                    maximum=stats.get("max_ns"),
                    mean=stats.get("mean_ns"),
                    unit="ns",
                    status=stats.get("status") or info.get("status"),
                    source_file=source,
                )
            )

    # --- KEM memory ------------------------------------------------------
    for alg, info in algorithms.items():
        memory = info.get("memory") or {}
        process = memory.get("process")
        source = (process or {}).get("source_file") or ""
        # Spec-literal headline row: operation=="memory", KEM process RSS delta
        # peak in bytes (n=1, from the single-algorithm timing process).
        if isinstance(process, dict):
            peak = process.get("rss_peak_kib")
            baseline_kib = process.get("rss_baseline_kib")
            if is_number(peak) and is_number(baseline_kib):
                delta_bytes = to_bytes_from_kib(peak - baseline_kib)
                if delta_bytes is not None:
                    rows.append(
                        _mem_row(
                            "kem", "", "", alg, info.get("family"), info.get("category"), "single",
                            "memory", 1, delta_bytes, "bytes",
                            "ok" if process.get("valid") is True else "rss_invalid", source,
                        )
                    )
        if isinstance(process, dict):
            rss_status = "ok" if process.get("valid") is True else "rss_invalid"
            for metric, key in PROCESS_RSS_METRICS:
                value = to_bytes_from_kib(process.get(key))
                if value is None:
                    continue
                rows.append(
                    _mem_row("kem", "", "", alg, info.get("family"), info.get("category"), "single",
                             f"memory.{metric}", 1, value, "bytes", rss_status, source)
                )
        for op, op_mem in (memory.get("operations") or {}).items():
            if not isinstance(op_mem, dict) or not op_mem.get("n"):
                continue
            op_source = (op_mem.get("source_file") or memory.get("probe", {}).get("source_file")
                         or f"raw/kem/{alg}/memory.jsonl")
            for metric, key in HEAP_METRICS:
                value = op_mem.get(key)
                if value is None:
                    continue
                unit = "count" if metric in HEAP_COUNT_METRICS else "bytes"
                rows.append(
                    _mem_row("kem", "", "", alg, info.get("family"), info.get("category"), "single",
                             f"memory.{op}.{metric}", op_mem.get("n"), value, unit,
                             "ok" if (op_mem.get("status") in (None, "ok")) else op_mem.get("status"),
                             op_source)
                )

    # --- TLS -------------------------------------------------------------
    tls = summary.get("tls") or {}
    groups = tls.get("groups") or {}
    memory_tls = (summary.get("memory") or {}).get("tls") or {}
    scenario_order = _tls_scenario_order(summary)

    for sid in scenario_order:
        for group, ginfo in groups.items():
            scenario = (ginfo.get("scenarios") or {}).get(sid)
            if not isinstance(scenario, dict):
                continue
            sources = scenario.get("source_files") or {}
            has_raw = isinstance(scenario.get("records"), dict)
            status = scenario.get("status") or ginfo.get("status") or "failed"
            if not has_raw and status == "skipped":
                # Metrics were never attempted; slowdows.csv records the skip.
                continue

            for role in ("client", "server"):
                block = scenario.get(role)
                src = sources.get(f"{role}_timing") or (f"raw/tls/{sid}/{group}/timing.{role}.jsonl" if has_raw else "")
                rows.append(
                    _row(
                        benchmark="tls",
                        scenario=sid,
                        group=group,
                        algorithm=ginfo.get("algorithm"),
                        family=ginfo.get("family"),
                        category=ginfo.get("category"),
                        role=role,
                        operation=TLS_OPERATION,
                        phase="measure",
                        n=block.get("n") if isinstance(block, dict) else (0 if has_raw else None),
                        median=block.get("median_ns") if isinstance(block, dict) else None,
                        p95=block.get("p95_ns") if isinstance(block, dict) else None,
                        p99=block.get("p99_ns") if isinstance(block, dict) else None,
                        minimum=block.get("min_ns") if isinstance(block, dict) else None,
                        maximum=block.get("max_ns") if isinstance(block, dict) else None,
                        mean=block.get("mean_ns") if isinstance(block, dict) else None,
                        unit="ns",
                        status=status if isinstance(block, dict) else ("failed" if has_raw or status == "failed" else status),
                        source_file=src if (has_raw or status == "failed") else "",
                    )
                )
            # Extra-RTT observation rows (present when the scenario's measured
            # RTT is large enough for the extra-RTT test; 0 ms scenarios have
            # observed_rtts=null and emit no row).
            observed = scenario.get("observed_rtts")
            if isinstance(observed, (int, float)) and not isinstance(observed, bool):
                client_block = scenario.get("client") if isinstance(scenario.get("client"), Mapping) else None
                obs_src = sources.get("client_timing") or (f"raw/tls/{sid}/{group}/timing.client.jsonl" if has_raw else "")
                rows.append(
                    _row(
                        benchmark="tls",
                        scenario=sid,
                        group=group,
                        algorithm=ginfo.get("algorithm"),
                        family=ginfo.get("family"),
                        category=ginfo.get("category"),
                        role="client",
                        operation="tls_observed_rtts",
                        phase="measure",
                        n=client_block.get("n") if isinstance(client_block, Mapping) else None,
                        median=observed,
                        unit="rtt_multiple",
                        status=status,
                        source_file=obs_src,
                    )
                )

    # --- TLS memory rows (per group, emitted once regardless of scenario) ---
    for group, ginfo in groups.items():
        mem = memory_tls.get(group) or {}
        # Heap probe rows (per-handshake; server and client separately).
        single = mem.get("single_handshake") or {}
        single_source = single.get("source_files") or {}
        # Spec-literal headline rows: operation=="memory", one row per
        # (group, role) with the per-handshake heap_peak_delta_bytes median
        # in bytes (the S_mem_heap numerator).
        for role in ("server", "client"):
            heap = single.get(role)
            if not isinstance(heap, dict):
                continue
            delta = heap.get("heap_peak_delta_bytes")
            if delta is None or not heap.get("n"):
                continue
            rows.append(
                _mem_row(
                    "tls", single.get("scenario"), group, ginfo.get("algorithm"),
                    ginfo.get("family"), ginfo.get("category"), role,
                    "memory", heap.get("n"), delta, "bytes", "ok",
                    single_source.get(role)
                    or f"raw/tls/{single.get('scenario')}/{group}/heap_probe.{role}.jsonl",
                )
            )
        for role in ("client", "server"):
            heap = single.get(role)
            if not isinstance(heap, dict):
                continue
            heap_source = single_source.get(role) or f"raw/tls/{single.get('scenario')}/{group}/heap_probe.{role}.jsonl"
            for metric, key in HEAP_METRICS:
                value = heap.get(key)
                if value is None:
                    continue
                unit = "count" if metric in HEAP_COUNT_METRICS else "bytes"
                rows.append(
                    _mem_row("tls", single.get("scenario") or "", group, ginfo.get("algorithm"),
                             ginfo.get("family"), ginfo.get("category"), role,
                             f"memory.{metric}", heap.get("n"), value, unit, "ok", heap_source)
                )
        # Process RSS rows (probe process preferred, else timing process).
        for role in ("client", "server"):
            rss = mem.get(role)
            if not isinstance(rss, dict):
                continue
            rss_status = "ok" if rss.get("valid") is True else "rss_invalid"
            rss_scenario = mem.get("scenario") or ""
            for metric, key in PROCESS_RSS_METRICS:
                value = to_bytes_from_kib(rss.get(key))
                if value is None:
                    continue
                rows.append(
                    _mem_row("tls", rss_scenario, group, ginfo.get("algorithm"), ginfo.get("family"),
                             ginfo.get("category"), role, f"memory.{metric}", 1, value, "bytes",
                             rss_status, rss.get("source_file") or "")
                )
        # RSS trend rows: dedicated long-run traces are emitted as
        # `memory.long_run.*`; the timing-run rss_kib fallback as
        # `memory.timing_rss.*` (never mislabelled as long-run).
        trend = mem.get("rss_trend")
        if isinstance(trend, dict):
            trend_scenario = trend.get("scenario") or ""
            trend_source = trend.get("source_files") or {}
            trend_prefix = "long_run" if trend.get("source") == "long_run" else "timing_rss"
            for role in ("client", "server"):
                entry = trend.get(role)
                if not isinstance(entry, dict) or not entry.get("n"):
                    continue
                for suffix, key, unit in RSS_TREND_CSV_METRICS:
                    value = entry.get(key)
                    if value is None:
                        continue
                    if unit == "bytes":
                        value = to_bytes_from_kib(value)
                    rows.append(
                        _mem_row("tls", trend_scenario, group, ginfo.get("algorithm"), ginfo.get("family"),
                                 ginfo.get("category"), role, f"memory.{trend_prefix}.{suffix}", entry.get("n"), value,
                                 unit, "ok", trend_source.get(role) or "")
                    )

    return rows


def slowdowns_csv_rows(summary: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Build rows for ``slowdowns.csv`` (one row per group/scenario, baseline first)."""
    rows: list[dict[str, Any]] = []
    tls = summary.get("tls") or {}
    groups = tls.get("groups") or {}
    baseline_group = tls.get("baseline_group") or DEFAULT_BASELINE_GROUP
    scenario_order = _tls_scenario_order(summary)
    for sid in scenario_order:
        for group, ginfo in groups.items():
            slowdowns = (ginfo.get("slowdowns") or {}).get(sid)
            if not isinstance(slowdowns, dict):
                continue
            note = slowdowns.get("note") or ""
            if len(note) > 500:
                note = note[:497] + "..."
            rows.append(
                {
                    "scenario": sid,
                    "group": group,
                    "algorithm": ginfo.get("algorithm"),
                    "family": ginfo.get("family"),
                    "category": ginfo.get("category"),
                    "baseline_group": slowdowns.get("baseline_group") or baseline_group,
                    "S_time": slowdowns.get("S_time"),
                    "S_time_delta": slowdowns.get("S_time_delta"),
                    "S_cpu_client": slowdowns.get("S_cpu_client"),
                    "S_cpu_server": slowdowns.get("S_cpu_server"),
                    "S_bytes": slowdowns.get("S_bytes"),
                    "S_mem_peak_rss": slowdowns.get("S_mem_peak_rss"),
                    "S_mem_heap": slowdowns.get("S_mem_heap"),
                    "status": slowdowns.get("status") or "not_computed",
                    "note": note,
                }
            )
    return rows


__all__ = [
    "SCHEMA_VERSION",
    "QUANTILE_METHOD",
    "KEM_OPERATIONS",
    "TLS_OPERATION",
    "SUMMARY_CSV_COLUMNS",
    "SLOWDOWNS_CSV_COLUMNS",
    "SLOWDOWN_KEYS",
    "SLOWDOWN_CORE_KEYS",
    "SLOWDOWN_OPTIONAL_KEYS",
    "EXTRA_SLOWDOWN_KEYS",
    "SLOWDOWN_STATUSES",
    "TLS_VALID_VERSIONS",
    "TLS_ERROR_BUCKETS",
    "DEFAULT_BASELINE_GROUPS",
    "DEFAULT_BASELINE_GROUP",
    "HYBRID_CLASSICAL_COMPONENTS",
    "BASELINE_DISPLAY_NAMES",
    "PROCESS_RSS_METRICS",
    "HEAP_METRICS",
    "HEAP_COUNT_METRICS",
    "LONGRUN_CSV_METRICS",
    "RSS_TREND_CSV_METRICS",
    "utc_now_iso",
    "is_number",
    "format_number",
    "to_bytes_from_kib",
    "atomic_write_bytes",
    "atomic_write_text",
    "atomic_write_json",
    "atomic_write_csv",
    "validate_sample_record",
    "validate_process_record",
    "validate_inventory",
    "summary_csv_rows",
    "slowdowns_csv_rows",
]
