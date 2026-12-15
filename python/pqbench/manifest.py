"""Run-directory manifest: raw/log/cert/config files with roles, hashes, counts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping, Optional

from .util import atomic_write_json, iso_utc, load_jsonl, sha256_file

JSONL_SUFFIX = ".jsonl"
JSON_SUFFIX = ".json"


def _classify_path(rel: str) -> dict:
    """Map a run-relative path to a role + context fields."""
    parts = rel.split("/")
    rec: dict[str, Any] = {"role": "other", "benchmark": None, "scenario": None, "group": None, "algorithm": None}
    name = parts[-1]
    if rel == "manifest.json":
        rec["role"] = "manifest"
        return rec
    if rel == "metadata.json":
        rec["role"] = "metadata"
        return rec
    if rel.startswith("config.snapshot/"):
        rec["role"] = "config_snapshot"
        return rec
    if rel.startswith("certs/"):
        rec["role"] = "cert"
        return rec
    if rel.startswith("logs/"):
        rec["role"] = "log"
        if "discovery" in parts:
            rec["subrole"] = "discovery_log"
        return rec
    if rel.startswith("figures/"):
        rec["role"] = "figure"
        return rec
    if rel in ("summary.json",):
        rec["role"] = "summary"
        return rec
    if rel in ("summary.csv",):
        rec["role"] = "summary_csv"
        return rec
    if rel in ("slowdowns.csv",):
        rec["role"] = "slowdowns_csv"
        return rec
    if rel in ("report.md",):
        rec["role"] = "report"
        return rec
    if rel.startswith("raw/rtt/"):
        rec["role"] = "rtt_measurement"
        rec["scenario"] = name[:-5] if name.endswith(".json") else name
        return rec
    if rel.startswith("raw/kem/"):
        rec["benchmark"] = "kem"
        if len(parts) >= 4:
            algo = parts[2]
            rec["algorithm"] = algo
            rest = "/".join(parts[3:])
            if rest == "timing.jsonl":
                rec["role"] = "kem_timing"
            elif rest == "timing.process.json":
                rec["role"] = "kem_timing_process"
            elif rest == "memory.jsonl":
                rec["role"] = "kem_memory"
            elif rest == "memory.process.json":
                rec["role"] = "kem_memory_process"
            elif rest == "failure.json":
                rec["role"] = "failure"
            elif rest == "perf.log":
                rec["role"] = "kem_perf"
            elif rest.startswith("perf/"):
                rec["role"] = "kem_perf_aux"
            elif rest == "smoke_skipped.json":
                rec["role"] = "skipped"
            else:
                rec["role"] = "kem_other"
        return rec
    if rel.startswith("raw/tls/"):
        rec["benchmark"] = "tls"
        if len(parts) >= 5:
            scenario, group = parts[2], parts[3]
            rest = "/".join(parts[4:])
            rec["scenario"] = scenario
            rec["group"] = group
            rec["algorithm"] = group
            role_map = {
                "timing.client.jsonl": "tls_timing_client",
                "timing.server.jsonl": "tls_timing_server",
                "timing.client.process.json": "tls_timing_client_process",
                "timing.server.process.json": "tls_timing_server_process",
                "heap_probe.client.jsonl": "tls_heap_probe_client",
                "heap_probe.server.jsonl": "tls_heap_probe_server",
                "heap_probe.client.process.json": "tls_heap_probe_client_process",
                "heap_probe.server.process.json": "tls_heap_probe_server_process",
                "long_run.client.jsonl": "tls_long_run_client",
                "long_run.server.jsonl": "tls_long_run_server",
                "long_run.client.process.json": "tls_long_run_client_process",
                "long_run.server.process.json": "tls_long_run_server_process",
                "failure.json": "failure",
            }
            rec["role"] = role_map.get(rest, "tls_other")
        elif len(parts) == 4:
            rec["scenario"] = parts[2]
            rec["role"] = "tls_scenario_other"
        return rec
    if rel.startswith("raw/tls_memory/"):
        rec["benchmark"] = "tls"
        if len(parts) >= 5:
            rec["scenario"] = parts[2]
            rec["group"] = parts[3]
            rec["algorithm"] = parts[3]
            rest = "/".join(parts[4:])
            rec["role"] = "tls_long_run_" + ("client" if "client" in rest else "server" if "server" in rest else "other")
        return rec
    if rel.startswith("raw/"):
        rec["role"] = "raw_other"
        return rec
    return rec


def _file_entry(run_dir: Path, path: Path) -> dict:
    rel = path.relative_to(run_dir).as_posix()
    rec = _classify_path(rel)
    st = path.stat()
    entry: dict[str, Any] = {
        "path": rel,
        "role": rec["role"],
        "benchmark": rec.get("benchmark"),
        "scenario": rec.get("scenario"),
        "group": rec.get("group"),
        "algorithm": rec.get("algorithm"),
        "kind": "other",
        "size_bytes": st.st_size,
        "sha256": sha256_file(path),
        "mtime_utc": iso_utc(__import__("datetime").datetime.fromtimestamp(st.st_mtime, tz=__import__("datetime").timezone.utc)),
    }
    if rec.get("subrole"):
        entry["subrole"] = rec["subrole"]
    if path.suffix == ".jsonl":
        entry["kind"] = "jsonl"
        records, errors = load_jsonl(path)
        entry["records"] = len(records)
        entry["malformed_lines"] = len(errors)
        phases: dict[str, int] = {}
        record_types: dict[str, int] = {}
        ok_count = 0
        for r in records:
            if not isinstance(r, dict):
                continue
            ph = str(r.get("phase") or "unknown")
            phases[ph] = phases.get(ph, 0) + 1
            rt = str(r.get("record_type") or "unknown")
            record_types[rt] = record_types.get(rt, 0) + 1
            if r.get("ok") is True:
                ok_count += 1
        entry["records_ok"] = ok_count
        entry["phases"] = phases
        entry["record_types"] = record_types
        if errors:
            entry["parse_errors"] = errors[:5]
        if rec["role"] in ("tls_timing_client", "tls_timing_server") and records:
            profiles = {str(r.get("profile")) for r in records if r.get("profile")}
            entry["profiles"] = sorted(profiles)
    elif path.suffix == ".json":
        entry["kind"] = "json"
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            obj = None
        if isinstance(obj, dict):
            if obj.get("record_type") == "process":
                entry["process"] = {
                    "status": obj.get("status"),
                    "exit_code": obj.get("exit_code"),
                    "role": obj.get("role"),
                    "benchmark": obj.get("benchmark"),
                    "error": obj.get("error"),
                    "rss_valid": (obj.get("rss") or {}).get("valid"),
                }
            elif obj.get("record_type") == "orchestrator_failure":
                entry["failure"] = {
                    "stage": obj.get("stage"),
                    "status": obj.get("status"),
                    "reason": obj.get("reason"),
                }
            elif obj.get("record_type") == "rtt_measurement":
                entry["rtt"] = {
                    "status": obj.get("status"),
                    "measured": (obj.get("rtt_actual") or {}).get("measured"),
                    "mean_ms": (obj.get("rtt_actual") or {}).get("mean_ms"),
                }
    elif path.suffix in (".yaml", ".yml"):
        entry["kind"] = "yaml"
    elif path.suffix == ".csv":
        entry["kind"] = "csv"
    elif path.suffix == ".md":
        entry["kind"] = "markdown"
    elif path.suffix == ".png":
        entry["kind"] = "image"
    elif rel.startswith("logs/"):
        entry["kind"] = "log"
    elif rel.startswith("certs/") and path.suffix == ".pem":
        entry["kind"] = "pem"
    return entry


def build_manifest(
    ctx,
    run_dir: Path,
    *,
    run_id: str,
    extra_meta: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Scan the run directory and write ``manifest.json``."""
    run_dir = Path(run_dir)
    files: list[dict] = []
    for path in sorted(run_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(run_dir).as_posix()
        if rel == "manifest.json":
            continue
        if rel.startswith("."):
            continue
        # Skip editor/temp artifacts (e.g. atomic-write leftovers).
        if path.name.startswith(".") and path.name.endswith(".tmp"):
            continue
        try:
            files.append(_file_entry(run_dir, path))
        except OSError:
            continue
    by_role: dict[str, list[str]] = {}
    for f in files:
        by_role.setdefault(f["role"], []).append(f["path"])
    raw_files = [f for f in files if f["path"].startswith("raw/")]
    jsonl_records = sum(int(f.get("records") or 0) for f in files if f.get("kind") == "jsonl")
    manifest = {
        "schema_version": "1.0",
        "record_type": "manifest",
        "run_id": run_id,
        "generated_at_utc": iso_utc(),
        "run_dir": str(run_dir),
        "profile": getattr(ctx, "profile_name", None),
        "files": files,
        "by_role": {k: sorted(v) for k, v in sorted(by_role.items())},
        "counts": {
            "files": len(files),
            "raw_files": len(raw_files),
            "jsonl_files": sum(1 for f in files if f.get("kind") == "jsonl"),
            "jsonl_records": jsonl_records,
            "by_role": {k: len(v) for k, v in sorted(by_role.items())},
        },
        "notes": (
            "Raw JSONL records are the source of truth; hashes allow repudiation checks and "
            "re-aggregation via `pqbench analyze --run-dir`."
        ),
    }
    if extra_meta:
        manifest.update(dict(extra_meta))
    atomic_write_json(run_dir / "manifest.json", manifest)
    return manifest
