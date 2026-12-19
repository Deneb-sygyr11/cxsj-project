"""Aggregation, slowdown computation and report/figures generation for pqbench.

Primary entry points
--------------------
``analyze_run(run_dir, config=None, inventory=None, metadata=None,
make_figures=True) -> dict``
    Read the raw run directory, compute the canonical ``summary`` dict, write
    ``summary.json``, ``summary.csv``, ``slowdowns.csv``, ``report.md`` and
    (optionally) ``figures/*.png`` into ``run_dir`` atomically, and return the
    summary.  Never raises for malformed/missing raw data: problems are
    recorded in ``summary["warnings"]``.

``regenerate_report(run_dir, make_figures=True) -> dict``
    Re-load metadata/config/inventory from ``run_dir`` and re-run the full
    aggregation (used by ``pqbench analyze --run-dir``).

``compute_summary(run_dir, ...) -> dict``
    Pure computation, no writes.

CLI
---
``python3 -m pqbench.analysis --run-dir DIR [--no-figures] [--config-dir DIR]``
    Exit 0 on success (even for partial/failed runs; see report warnings),
    2 for bad arguments/unreadable run directory.

All times are nanoseconds (ns); RSS values are KiB in ``summary.json`` (bytes
in ``summary.csv`` memory rows); heap sizes are bytes.  Missing/failed values
are ``None`` (JSON ``null``) and are never replaced by zero or fabricated.
"""

from __future__ import annotations

import argparse
import copy
import datetime as _datetime
import hashlib
import json
import math
import pathlib
import sys
from typing import Any, Iterable, Mapping, Sequence

try:  # package import (normal)
    from . import schema as _schema
    from . import stats as _stats
    from . import report as _report
    from . import plotting as _plotting
except ImportError:  # pragma: no cover - direct script execution fallback
    import schema as _schema  # type: ignore
    import stats as _stats  # type: ignore
    import report as _report  # type: ignore
    import plotting as _plotting  # type: ignore

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

KEM_OPERATIONS = _schema.KEM_OPERATIONS
SIZE_KEYS = ("public_key_bytes", "secret_key_bytes", "ciphertext_bytes", "shared_secret_bytes")
HEAP_FIELDS = (
    "heap_baseline_bytes",
    "heap_peak_bytes",
    "heap_peak_delta_bytes",
    "heap_alloc_bytes_total",
    "heap_free_bytes_total",
    "heap_alloc_count",
    "heap_live_bytes_after",
)
TLS_SCENARIO_DEFAULT = "rtt_0ms"
DEFAULT_RTT_SCENARIOS = ("rtt_0ms", "rtt_50ms")
#: tls_bench status values that are validation/invariant failures (counted in
#: the "other" bucket) rather than generic handshake failures ("failed").
TLS_INVARIANT_STATUSES = (
    "extra_key_share",
    "missing_key_share",
    "extra_group",
    "missing_group",
    "server_key_share_invalid",
    "wrong_cipher",
    "ticket_issued",
    "early_data",
    "cert_verify_failed",
    "cert_fingerprint_mismatch",
    "key_share_failed",
)
HEAP_ALLOC_SCOPE_NOTE = (
    "per-handshake malloc-family heap allocations only (libmemcount LD_PRELOAD, "
    "single-threaded); timing_instrumented=true records are excluded from timing stats"
)


# ===========================================================================
# Small utilities
# ===========================================================================

def _is_num(value: Any) -> bool:
    return _stats.is_finite_number(value)


def _num(value: Any) -> Any:
    """Return a JSON-friendly finite number or None."""
    if not _is_num(value):
        return None
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return int(value)
    return value


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _rel(path: pathlib.Path | str | None, run_dir: pathlib.Path) -> str | None:
    if path is None:
        return None
    try:
        return pathlib.Path(path).resolve().relative_to(run_dir.resolve()).as_posix()
    except (ValueError, OSError):
        return pathlib.Path(path).as_posix()


def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _yaml_load(path: pathlib.Path) -> tuple[Any | None, str | None]:
    try:
        import yaml  # type: ignore
    except Exception as exc:  # pragma: no cover - PyYAML is a documented dep
        return None, f"PyYAML unavailable: {exc}"
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            return yaml.safe_load(handle), None
    except FileNotFoundError:
        return None, f"file not found: {path}"
    except Exception as exc:
        return None, f"cannot parse YAML {path}: {exc}"


def _norm_group_key(name: Any) -> str:
    """Normalize a group name for lookups/comparison (P-256 aliases, case)."""
    if name is None:
        return ""
    s = str(name).strip().lower()
    aliases = {
        "secp256r1": "p-256",
        "prime256v1": "p-256",
        "p-256": "p-256",
        "p256": "p-256",
        "secp384r1": "p-384",
        "p-384": "p-384",
        "p384": "p-384",
        "secp521r1": "p-521",
        "p-521": "p-521",
        "p521": "p-521",
        "x25519": "x25519",
        "x448": "x448",
    }
    return aliases.get(s, s)


def _group_names_equal(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return False
    return _norm_group_key(a) == _norm_group_key(b)


# ===========================================================================
# Context loading
# ===========================================================================

class _RunContext:
    def __init__(self, run_dir: pathlib.Path):
        self.run_dir = run_dir
        self.warnings: list[str] = []
        self.config: dict[str, Any] = {}
        self.inventory: dict[str, Any] = {}
        self.inv_norm: dict[str, Any] = {"kems": {}, "groups": {}, "baselines": [], "excluded": [], "raw": {}}
        self.metadata: dict[str, Any] = {}
        self.metadata_source = "none"
        self.config_source = "none"
        self.inventory_source = "none"
        self.layout: dict[str, Any] = {"kem": {}, "tls": {}, "tls_memory": {}}
        self.run_id = "unknown"
        self.profile: str | None = None
        self.environment_class: str | None = None
        self.data_class = "unknown"
        self.formal_data = False
        self.toolchain: dict[str, Any] = {}
        self.baseline_group = _schema.DEFAULT_BASELINE_GROUP
        self.baseline_groups: list[str] = list(_schema.DEFAULT_BASELINE_GROUPS)
        self.scenario_ids: list[str] = list(DEFAULT_RTT_SCENARIOS)
        self.selection: dict[str, Any] = {}
        self.rtt_info: dict[str, Any] = {}
        self.kem_operations: list[str] = list(KEM_OPERATIONS)
        self.tls_failures: list[dict[str, Any]] = []
        self.group_metas: dict[str, dict[str, Any]] = {}
        self.baseline_map: dict[str, dict[str, Any]] = {}
        self.kem_by_tls: dict[str, str] = {}
        self.generated_at = _schema.utc_now_iso()
        self.analysis_overlay: dict[str, Any] = {"applied": False}
        self.extra_rtt_config: dict[str, Any] = {}

    # -- warnings ---------------------------------------------------------
    def warn(self, message: str, *, front: bool = False) -> None:
        if not message:
            return
        if message in self.warnings:
            if front:
                self.warnings.remove(message)
                self.warnings.insert(0, message)
            return
        if front:
            self.warnings.insert(0, message)
        else:
            self.warnings.append(message)


def _peek_raw_common(run_dir: pathlib.Path) -> dict[str, Any]:
    """Cheap scan of raw JSONL files for dominant profile/run_id/env class."""
    counts: dict[str, dict[str, int]] = {"profile": {}, "run_id": {}, "environment_class": {}}
    raw_root = run_dir / "raw"
    if not raw_root.is_dir():
        return counts
    scanned = 0
    for path in sorted(raw_root.rglob("*.jsonl")):
        records, _issues = _stats.read_jsonl(path)
        for rec in records[:40]:
            if not isinstance(rec, dict):
                continue
            for key in ("profile", "run_id", "environment_class"):
                value = rec.get(key)
                if value not in (None, ""):
                    counts[key][str(value)] = counts[key].get(str(value), 0) + 1
        scanned += 1
        if scanned >= 40:
            break
    return counts


def _dominant(counts: Mapping[str, int]) -> str | None:
    if not counts:
        return None
    # Deterministic: highest count, then lexicographically smallest.
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _load_config(ctx: _RunContext, config: Any, config_dir: Any) -> None:
    if isinstance(config, Mapping):
        ctx.config = copy.deepcopy(dict(config))
        ctx.config_source = "argument"
        return
    snapshot = ctx.run_dir / "config.snapshot" / "bench.yaml"
    candidates: list[tuple[str, pathlib.Path]] = []
    if snapshot.is_file():
        candidates.append(("snapshot", snapshot))
    if config_dir:
        candidates.append(("config_dir", pathlib.Path(config_dir) / "bench.yaml"))
    candidates.append(("repo_fallback", _REPO_ROOT / "config" / "bench.yaml"))
    for source, path in candidates:
        if not path.is_file():
            continue
        data, err = _yaml_load(path)
        if err:
            ctx.warn(f"config: {err}")
            continue
        if isinstance(data, Mapping):
            ctx.config = dict(data)
            ctx.config_source = source
            return
        ctx.warn(f"config: {path} did not parse to a mapping")
    ctx.warn("config: no bench.yaml found (run_dir/config.snapshot, config dir, repo config); using defaults")


#: Analysis-policy keys that may be introduced after a run was captured.  A
#: re-aggregation may legitimately use the current policy for reporting (e.g.
#: the post-run extra-RTT / large-message classification) without modifying raw
#: data or the run-time config snapshot; provenance is recorded in the summary
#: and report.  Run-time analysis keys present in the snapshot always win.
ANALYSIS_POLICY_KEYS = ("extra_rtt",)


def _sha256_file(path: pathlib.Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _file_mtime_utc(path: pathlib.Path) -> str | None:
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return None
    return _datetime.datetime.fromtimestamp(stamp, _datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _overlay_analysis_policy(ctx: _RunContext) -> None:
    """Fill analysis-policy keys missing from the loaded config using the
    current repository ``config/bench.yaml`` (analysis block only).

    The run-time config snapshot is never modified.  If the snapshot/argument
    already contains the key, it wins.  Provenance (hashes/mtimes) is recorded
    in ``summary["analysis_policy"]["config_overlay"]`` and surfaced in the
    report so a reader can tell that re-aggregation used an updated analysis
    policy.
    """
    repo_path = _REPO_ROOT / "config" / "bench.yaml"
    snapshot_path = ctx.run_dir / "config.snapshot" / "bench.yaml"
    overlay: dict[str, Any] = {
        "applied": False,
        "fields": [],
        "repo_config": _rel(repo_path, _REPO_ROOT) or "config/bench.yaml",
        "repo_sha256": _sha256_file(repo_path) if repo_path.is_file() else None,
        "repo_mtime_utc": _file_mtime_utc(repo_path) if repo_path.is_file() else None,
        "snapshot_bench_sha256": _sha256_file(snapshot_path) if snapshot_path.is_file() else None,
        "snapshot_mtime_utc": _file_mtime_utc(snapshot_path) if snapshot_path.is_file() else None,
        "note": None,
    }
    ctx.analysis_overlay = overlay
    if not repo_path.is_file():
        return
    repo_data, err = _yaml_load(repo_path)
    if err or not isinstance(repo_data, Mapping):
        return
    repo_analysis = repo_data.get("analysis")
    if not isinstance(repo_analysis, Mapping):
        return
    analysis_cfg = ctx.config.get("analysis")
    if not isinstance(analysis_cfg, dict):
        analysis_cfg = {}
    added: list[str] = []
    for key in ANALYSIS_POLICY_KEYS:
        if key not in analysis_cfg and key in repo_analysis:
            analysis_cfg[key] = copy.deepcopy(repo_analysis[key])
            added.append(key)
    if added:
        ctx.config["analysis"] = analysis_cfg
        overlay["applied"] = True
        overlay["fields"] = added
        overlay["note"] = (
            "run-time config snapshot did not contain analysis policy key(s) "
            + ", ".join(added)
            + "; current repo config/bench.yaml analysis block applied for re-aggregation "
            "(raw data and run-time snapshot unchanged)"
        )
        ctx.warn(
            "analysis policy overlay: " + overlay["note"] + f" (repo sha256 {overlay['repo_sha256']})"
        )


def _extra_rtt_config(ctx: _RunContext) -> dict[str, Any]:
    """Normalized ``analysis.extra_rtt`` policy."""
    analysis_cfg = ctx.config.get("analysis") if isinstance(ctx.config.get("analysis"), dict) else {}
    raw = analysis_cfg.get("extra_rtt")
    raw = dict(raw) if isinstance(raw, Mapping) else {}
    threshold = raw.get("threshold_rtt_multiple", raw.get("threshold", 1.5))
    minimum = raw.get("min_measured_rtt_ms", 5.0)
    classification = raw.get("classification") or "large_message"
    return {
        "enabled": bool(raw.get("enabled", True)),
        "min_measured_rtt_ms": float(minimum) if _is_num(minimum) else 5.0,
        "threshold_rtt_multiple": float(threshold) if _is_num(threshold) else 1.5,
        "classification": str(classification),
        "note": raw.get("note"),
    }


def _load_inventory(ctx: _RunContext, inventory: Any) -> None:
    if isinstance(inventory, Mapping):
        ctx.inventory = copy.deepcopy(dict(inventory))
        ctx.inventory_source = "argument"
        return
    snapshot = ctx.run_dir / "config.snapshot" / "algorithms.yaml"
    if snapshot.is_file():
        data, err = _yaml_load(snapshot)
        if err:
            ctx.warn(f"inventory: {err}")
        elif isinstance(data, Mapping):
            ctx.inventory = dict(data)
            ctx.inventory_source = "snapshot"
            return
        else:
            ctx.warn(f"inventory: {snapshot} did not parse to a mapping")
    ctx.inventory_source = "none"


def _load_metadata(ctx: _RunContext, metadata: Any) -> None:
    if isinstance(metadata, Mapping):
        ctx.metadata = copy.deepcopy(dict(metadata))
        ctx.metadata_source = "argument"
        return
    path = ctx.run_dir / "metadata.json"
    if path.is_file():
        data, err = _stats.read_json(path)
        if err:
            ctx.warn(f"metadata.json: {err}")
        elif isinstance(data, dict):
            ctx.metadata = data
            ctx.metadata_source = "run_dir/metadata.json"
            return
        else:
            ctx.warn("metadata.json: top-level value is not an object")
    ctx.metadata_source = "none"
    ctx.warn(
        "metadata.json not found/readable: data classification, environment, RTT actuals and "
        "toolchain metadata are unavailable; treating data as non-formal development data"
    )


# ===========================================================================
# Inventory normalization / target metadata
# ===========================================================================

def _normalize_inventory(inventory: Mapping[str, Any]) -> dict[str, Any]:
    inv = inventory if isinstance(inventory, Mapping) else {}
    kems = inv.get("kems")
    if isinstance(kems, list):
        kems = {str(e.get("name") or e.get("algorithm")): e for e in kems if isinstance(e, dict) and (e.get("name") or e.get("algorithm"))}
    elif not isinstance(kems, dict):
        kems = {}
    kems = {str(k): v for k, v in kems.items() if isinstance(v, dict)}

    groups = inv.get("groups")
    if groups is None and isinstance(inv.get("tls_groups"), dict):
        groups = inv.get("tls_groups")
    if isinstance(groups, list):
        named: dict[str, dict] = {}
        for entry in groups:
            if isinstance(entry, dict):
                name = entry.get("group") or entry.get("name")
                if name:
                    named[str(name)] = entry
        groups = named
    elif not isinstance(groups, dict):
        groups = {}
    groups = {str(k): v for k, v in groups.items() if isinstance(v, dict)}

    baselines = inv.get("baselines")
    if isinstance(baselines, dict):
        baselines = [dict(v, group=k) for k, v in baselines.items() if isinstance(v, dict)]
    elif not isinstance(baselines, list):
        baselines = []
    baselines = [b for b in baselines if isinstance(b, dict)]

    excluded = inv.get("excluded")
    if not isinstance(excluded, list):
        excluded = []
    return {"kems": kems, "groups": groups, "baselines": baselines, "excluded": excluded, "raw": inv}


def _classify_kem_family(name: str) -> str:
    low = str(name).lower()
    if any(tok in low for tok in ("kyber", "ntru", "frodo", "saber", "ml-kem", "mlkem")):
        return "lattice"
    if any(tok in low for tok in ("bike", "hqc", "mceliece", "classic-mceliece")):
        return "code"
    return "unknown"


def _inv_kem_entry(ctx: _RunContext, alg: str) -> dict[str, Any] | None:
    kems = ctx.inv_norm["kems"]
    if alg in kems:
        return kems[alg]
    for name, entry in kems.items():
        if str(name).lower() == str(alg).lower():
            return entry
    return None


def _inv_group_entry(ctx: _RunContext, group: str) -> dict[str, Any] | None:
    groups = ctx.inv_norm["groups"]
    if group in groups:
        return groups[group]
    key = _norm_group_key(group)
    for name, entry in groups.items():
        if _norm_group_key(name) == key:
            return entry
    return None


def _select_kem_operations(ctx: _RunContext) -> list[str]:
    ops: list[str] = []
    candidates: list[Any] = []
    sel = ctx.metadata.get("selection")
    if isinstance(sel, dict):
        candidates.append(sel.get("operations"))
    kem_meta = ctx.metadata.get("kem")
    if isinstance(kem_meta, dict):
        candidates.append(kem_meta.get("operations"))
    candidates.append((ctx.config.get("kem") or {}).get("operations") if isinstance(ctx.config.get("kem"), dict) else None)
    for candidate in candidates:
        if isinstance(candidate, (list, tuple)) and candidate:
            ops = [str(x) for x in candidate if str(x)]
            break
    if not ops:
        ops = list(KEM_OPERATIONS)
    return _dedupe(ops)


def _load_context(
    run_dir: Any,
    config: Any = None,
    inventory: Any = None,
    metadata: Any = None,
    config_dir: Any = None,
) -> _RunContext:
    path = pathlib.Path(run_dir)
    if not path.exists():
        raise FileNotFoundError(f"run directory not found: {path}")
    if not path.is_dir():
        raise NotADirectoryError(f"run path is not a directory: {path}")
    ctx = _RunContext(path)
    _load_metadata(ctx, metadata)
    _load_config(ctx, config, config_dir)
    _overlay_analysis_policy(ctx)
    ctx.extra_rtt_config = _extra_rtt_config(ctx)
    _load_inventory(ctx, inventory)
    ctx.inv_norm = _normalize_inventory(ctx.inventory)
    ctx.layout = _discover_raw(path)

    selection = ctx.metadata.get("selection")
    ctx.selection = selection if isinstance(selection, dict) else {}

    # -- identity / profile isolation ------------------------------------
    peek = _peek_raw_common(path)
    raw_profile = _dominant(peek["profile"])
    raw_run_id = _dominant(peek["run_id"])
    raw_env = _dominant(peek["environment_class"])
    cfg_profile = ctx.config.get("profile") if isinstance(ctx.config.get("profile"), str) else None

    ctx.profile = ctx.metadata.get("profile") or raw_profile or cfg_profile or "unknown"
    ctx.run_id = str(ctx.metadata.get("run_id") or raw_run_id or path.name)
    ctx.environment_class = ctx.metadata.get("environment_class") or raw_env or "unknown"
    if ctx.metadata.get("profile") and raw_profile and str(ctx.metadata.get("profile")) != raw_profile:
        ctx.warn(
            f"profile isolation: metadata profile {ctx.metadata.get('profile')!r} differs from dominant raw "
            f"record profile {raw_profile!r}; records with other profiles are excluded"
        )

    # -- data classification --------------------------------------------
    data_class = ctx.metadata.get("data_class")
    formal_data = ctx.metadata.get("formal_data")
    if data_class in (None, ""):
        ctx.data_class = "unknown"
        ctx.formal_data = False
        ctx.warn("data classification not recorded in metadata.json; treating as non-formal development data")
    else:
        ctx.data_class = str(data_class)
        if formal_data is None:
            ctx.formal_data = ctx.data_class == "formal"
            if ctx.formal_data:
                ctx.warn("formal_data missing in metadata; inferred from data_class=formal")
        else:
            ctx.formal_data = bool(formal_data)
        if ctx.formal_data and ctx.data_class != "formal":
            ctx.warn(
                f"inconsistent data classification: formal_data=true but data_class={ctx.data_class!r}; "
                "formal_data forced to false"
            )
            ctx.formal_data = False
        if ctx.data_class == "formal" and not ctx.formal_data:
            ctx.warn("inconsistent data classification: data_class=formal but formal_data is not true; treating as non-formal")
            ctx.data_class = "development-validation"
    if ctx.data_class not in ("formal", "development-validation", "unknown"):
        ctx.warn(f"unrecognized data_class={ctx.data_class!r}; treating as non-formal")
        ctx.formal_data = False

    # -- baseline / toolchain -------------------------------------------
    ctx.baseline_map = _build_baseline_map(ctx)
    ctx.kem_by_tls = _build_kem_by_tls(ctx)
    ctx.baseline_groups = _baseline_group_list(ctx)
    ctx.baseline_group = _resolve_baseline_group(ctx)
    if ctx.baseline_group not in ctx.baseline_groups:
        ctx.baseline_groups.insert(0, ctx.baseline_group)
    ctx.toolchain = _resolve_toolchain(ctx)

    # -- scenarios / selection / operations ------------------------------
    ctx.kem_operations = _select_kem_operations(ctx)
    ctx.rtt_info = _normalize_rtt(ctx)
    ctx.scenario_ids = _resolve_scenario_ids(ctx)
    # Re-order RTT info to scenario order (include configured scenarios).
    ctx.rtt_info = {sid: ctx.rtt_info[sid] for sid in ctx.scenario_ids if sid in ctx.rtt_info}

    if not ctx.metadata.get("selection"):
        ctx.selection = {}
    return ctx


def _build_baseline_map(ctx: _RunContext) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for entry in ctx.inv_norm["baselines"]:
        group = entry.get("group") or entry.get("name")
        if not group:
            continue
        key = _norm_group_key(group)
        display = _schema.BASELINE_DISPLAY_NAMES.get(key, str(entry.get("classical_component") or group))
        out[key] = {
            "group": str(group),
            "algorithm": str(entry.get("algorithm") or display),
            "family": entry.get("family") or "classical",
            "category": entry.get("category") or "baseline",
            "classical_component": entry.get("classical_component") or display,
            "security_bits": entry.get("security_bits"),
            "nist_level": entry.get("nist_level"),
        }
    cfg_groups: list[str] = []
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    if isinstance(tls_cfg.get("baseline_groups"), list):
        cfg_groups.extend(str(g) for g in tls_cfg["baseline_groups"])
    if isinstance(tls_cfg.get("primary_baseline"), str):
        cfg_groups.append(tls_cfg["primary_baseline"])
    for baseline in ctx.inv_norm["baselines"]:
        if baseline.get("group"):
            cfg_groups.append(str(baseline["group"]))
    for group in cfg_groups:
        key = _norm_group_key(group)
        if key in out or not key:
            continue
        display = _schema.BASELINE_DISPLAY_NAMES.get(key, group)
        out[key] = {
            "group": group,
            "algorithm": display,
            "family": "classical",
            "category": "baseline",
            "classical_component": display,
            "security_bits": None,
            "nist_level": None,
        }
    return out


def _build_kem_by_tls(ctx: _RunContext) -> dict[str, str]:
    out: dict[str, str] = {}
    for alg, entry in ctx.inv_norm["kems"].items():
        names = [alg, entry.get("tls_name")]
        if isinstance(entry.get("tls_groups"), list):
            names.extend(entry["tls_groups"])
        for name in names:
            if name:
                out.setdefault(str(name).lower(), alg)
    # Fallback when no inventory is available: derive TLS names from raw KEM
    # directories and selected algorithms (e.g. Kyber768 -> kyber768,
    # HQC-128 -> hqc128, so p384_kyber768 resolves to Kyber768).
    candidates: list[str] = []
    for source in (
        sorted(ctx.layout.get("kem", {})),
        ctx.selection.get("algorithms") if isinstance(ctx.selection.get("algorithms"), list) else [],
        ctx.selection.get("benchmarked_algorithms") if isinstance(ctx.selection.get("benchmarked_algorithms"), list) else [],
        ctx.metadata.get("algorithms") if isinstance(ctx.metadata.get("algorithms"), list) else [],
    ):
        for alg in source:
            if alg and str(alg) not in candidates:
                candidates.append(str(alg))
    for alg in candidates:
        entry = _inv_kem_entry(ctx, alg) or {}
        names = [alg, entry.get("tls_name")]
        derived = str(alg).lower().replace("-", "").replace("_", "").replace(" ", "")
        names.append(derived)
        for name in names:
            if name:
                out.setdefault(str(name).lower(), alg)
    return out


def _baseline_group_list(ctx: _RunContext) -> list[str]:
    ordered: list[str] = []

    def add(group: Any) -> None:
        if group is None:
            return
        group = str(group)
        if group and group not in ordered:
            ordered.append(group)

    add(ctx.baseline_group)
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    if isinstance(tls_cfg.get("baseline_groups"), list):
        for group in tls_cfg["baseline_groups"]:
            add(group)
    if isinstance(tls_cfg.get("primary_baseline"), str):
        add(tls_cfg["primary_baseline"])
    for entry in ctx.inv_norm["baselines"]:
        add(entry.get("group") or entry.get("name"))
    for group in _schema.DEFAULT_BASELINE_GROUPS:
        add(group)
    return ordered


def _resolve_baseline_group(ctx: _RunContext) -> str:
    sel = ctx.selection
    tls_meta = ctx.metadata.get("tls") if isinstance(ctx.metadata.get("tls"), dict) else {}
    candidates = [
        ctx.metadata.get("baseline_group"),
        sel.get("baseline_group") if isinstance(sel, dict) else None,
        tls_meta.get("baseline_group"),
        ctx.inventory.get("baseline_group") if isinstance(ctx.inventory, dict) else None,
        ctx.inventory.get("primary_baseline") if isinstance(ctx.inventory, dict) else None,
    ]
    analysis_cfg = ctx.config.get("analysis") if isinstance(ctx.config.get("analysis"), dict) else {}
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    candidates.extend([analysis_cfg.get("baseline_group"), tls_cfg.get("primary_baseline")])
    if isinstance(tls_cfg.get("baseline_groups"), list) and tls_cfg["baseline_groups"]:
        candidates.append(tls_cfg["baseline_groups"][0])
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return _schema.DEFAULT_BASELINE_GROUP


def _resolve_toolchain(ctx: _RunContext) -> dict[str, Any]:
    tc = ctx.metadata.get("toolchain")
    if tc is None:
        tc = ctx.metadata.get("toolchains")
    if isinstance(tc, dict) and tc:
        return copy.deepcopy(tc)
    # Fall back to the pinned profile config; clearly marked as config-only.
    for path, source in (
        (ctx.run_dir / "config.snapshot" / "toolchains.yaml", "config.snapshot/toolchains.yaml"),
        (_REPO_ROOT / "config" / "toolchains.yaml", "config/toolchains.yaml"),
    ):
        if not path.is_file():
            continue
        data, err = _yaml_load(path)
        if err or not isinstance(data, Mapping):
            continue
        profiles = data.get("profiles")
        if not isinstance(profiles, Mapping):
            continue
        entry = profiles.get(ctx.profile) or profiles.get(data.get("default_profile"))
        if isinstance(entry, Mapping):
            extracted: dict[str, Any] = {"profile": ctx.profile}
            for key in ("label", "status", "openssl", "liboqs", "oqs_provider", "providers", "implementation_map"):
                if key in entry:
                    extracted[key] = copy.deepcopy(entry[key])
            extracted["source"] = f"{source} (pinned profile config; runtime version check not recorded in metadata)"
            ctx.warn("toolchain runtime metadata missing; profile versions taken from pinned config (config-only, not runtime verified)")
            return extracted
    return {}


# ===========================================================================
# Raw layout discovery
# ===========================================================================

def _discover_raw(run_dir: pathlib.Path) -> dict[str, Any]:
    layout: dict[str, Any] = {"kem": {}, "tls": {}, "tls_memory": {}}
    kem_base = run_dir / "raw" / "kem"
    if kem_base.is_dir():
        for alg_dir in sorted(kem_base.iterdir(), key=lambda p: p.name):
            if not alg_dir.is_dir():
                continue
            files = sorted(p.name for p in alg_dir.iterdir() if p.is_file())
            if files:
                layout["kem"][alg_dir.name] = {"dir": alg_dir, "files": files}
    for key, base in (("tls", run_dir / "raw" / "tls"), ("tls_memory", run_dir / "raw" / "tls_memory")):
        if not base.is_dir():
            continue
        for scen_dir in sorted(base.iterdir(), key=lambda p: p.name):
            if not scen_dir.is_dir():
                continue
            for grp_dir in sorted(scen_dir.iterdir(), key=lambda p: p.name):
                if not grp_dir.is_dir():
                    continue
                files = sorted(p.name for p in grp_dir.iterdir() if p.is_file())
                if files:
                    layout[key].setdefault(scen_dir.name, {})[grp_dir.name] = {"dir": grp_dir, "files": files}
    return layout


def _raw_groups_by_scenario(ctx: _RunContext) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key in ("tls", "tls_memory"):
        for sid, groups in ctx.layout.get(key, {}).items():
            for group in groups:
                out.setdefault(sid, [])
                if group not in out[sid]:
                    out[sid].append(group)
    for sid in out:
        out[sid].sort()
    return out


def _raw_groups(ctx: _RunContext) -> list[str]:
    ordered: list[str] = []
    for sid in sorted(_raw_groups_by_scenario(ctx)):
        for group in _raw_groups_by_scenario(ctx)[sid]:
            if group not in ordered:
                ordered.append(group)
    return ordered


def _tls_target_groups(ctx: _RunContext) -> list[str]:
    """Ordered TLS target groups: baseline first, then inventory/selection/raw."""
    targets: list[str] = []

    def add(group: Any) -> None:
        if group is None:
            return
        group = str(group)
        if group and group not in targets:
            targets.append(group)

    sel = ctx.selection
    sel_groups = [str(g) for g in sel["groups"]] if isinstance(sel, dict) and isinstance(sel.get("groups"), list) else []
    add(ctx.baseline_group)
    for group in ctx.baseline_groups:
        # Secondary baselines (e.g. P-256) are included when they are part of
        # the inventory or when no explicit selection exists; otherwise the
        # inventory/selection controls which groups were targets.
        if group in ctx.inv_norm["groups"] or not sel_groups:
            add(group)
    for group in ctx.inv_norm["groups"]:
        add(group)
    if isinstance(sel, dict):
        for key in ("groups", "benchmarked_groups"):
            if isinstance(sel.get(key), list):
                for group in sel[key]:
                    add(group)
        if isinstance(sel.get("skipped_groups"), dict):
            for group in sel["skipped_groups"]:
                add(group)
    _kem_tf, tls_tf = _target_failure_maps(ctx)
    for group in tls_tf:
        add(group)
    for group in _raw_groups(ctx):
        add(group)
    return targets


# ===========================================================================
# Scenario order / RTT actuals
# ===========================================================================

def _config_scenario_ids(ctx: _RunContext) -> list[str]:
    ids: list[str] = []
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    scenarios = tls_cfg.get("rtt_scenarios")
    if isinstance(scenarios, list):
        for entry in scenarios:
            if isinstance(entry, dict) and entry.get("id"):
                ids.append(str(entry["id"]))
            elif isinstance(entry, str):
                ids.append(entry)
    return _dedupe(ids)


def _metadata_scenario_raw(ctx: _RunContext) -> dict[str, list[Any]]:
    raw: dict[str, list[Any]] = {}

    def add_source(src: Any) -> None:
        if isinstance(src, dict):
            for sid, info in src.items():
                if isinstance(info, (dict, str)):
                    raw.setdefault(str(sid), []).append(info)
        elif isinstance(src, list):
            for item in src:
                if isinstance(item, dict):
                    sid = item.get("id") or item.get("scenario") or item.get("name")
                    if sid:
                        raw.setdefault(str(sid), []).append(item)

    for key in ("scenarios", "rtt", "rtt_scenarios"):
        add_source(ctx.metadata.get(key))
    tls_meta = ctx.metadata.get("tls")
    if isinstance(tls_meta, dict):
        for key in ("scenarios", "rtt", "rtt_scenarios"):
            add_source(tls_meta.get(key))
    return raw


def _normalize_rtt(ctx: _RunContext) -> dict[str, Any]:
    """Normalize RTT actual measurements from metadata + config scenario defs."""
    raw_map = _metadata_scenario_raw(ctx)
    cfg_map: dict[str, dict[str, Any]] = {}
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    if isinstance(tls_cfg.get("rtt_scenarios"), list):
        for entry in tls_cfg["rtt_scenarios"]:
            if isinstance(entry, dict) and entry.get("id"):
                cfg_map[str(entry["id"])] = entry

    # Preferred source order: metadata.scenarios (richest) then rtt/rtt_scenarios.
    ordered_sources: list[dict[str, Any]] = []

    def collect(src: Any) -> None:
        if isinstance(src, dict):
            for sid, info in src.items():
                if isinstance(info, dict):
                    ordered_sources.append({"sid": str(sid), **info})
        elif isinstance(src, list):
            for item in src:
                if isinstance(item, dict):
                    sid = item.get("id") or item.get("scenario") or item.get("name")
                    if sid:
                        ordered_sources.append({"sid": str(sid), **item})

    collect(ctx.metadata.get("scenarios"))
    collect(ctx.metadata.get("rtt_scenarios"))
    collect(ctx.metadata.get("rtt"))
    tls_meta = ctx.metadata.get("tls")
    if isinstance(tls_meta, dict):
        collect(tls_meta.get("scenarios"))
        collect(tls_meta.get("rtt_scenarios"))
        collect(tls_meta.get("rtt"))

    merged: dict[str, dict[str, Any]] = {}
    for item in ordered_sources:
        sid = item["sid"]
        target = merged.setdefault(sid, {})
        for key, value in item.items():
            if key == "sid":
                continue
            if value is not None and (key not in target or target[key] in (None, {})):
                target[key] = value

    scenario_union: list[str] = []
    for sid in list(cfg_map) + list(merged) + list(raw_map):
        if sid not in scenario_union:
            scenario_union.append(sid)

    out: dict[str, Any] = {}
    for sid in scenario_union:
        cfg = cfg_map.get(sid, {})
        info = merged.get(sid, {})
        status_raw = info.get("status") or info.get("result") or info.get("state")
        status = _normalize_external_status(status_raw) if status_raw is not None else None
        if status not in ("ok", "skipped", "failed"):
            status = status_raw if status_raw is not None else None
        actual = info.get("rtt_actual") or info.get("actual_rtt_ms") or info.get("actual") or info.get("measured") or info.get("ping")
        if not isinstance(actual, dict):
            actual = {}
        tolerance = actual.get("tolerance_ms") if actual.get("tolerance_ms") is not None else info.get("tolerance_ms")
        if tolerance is None:
            tolerance = cfg.get("tolerance_ms")
        mean_ms = _first_num(actual, ("mean_ms", "mean", "avg_ms", "avg"))
        if actual.get("measured") is False:
            mean_ms = None
        min_ms = _first_num(actual, ("min_ms", "min"))
        max_ms = _first_num(actual, ("max_ms", "max"))
        mdev_ms = _first_num(actual, ("mdev_ms", "mdev", "stddev_ms"))
        count = _first_num(actual, ("count", "packets_received", "received", "samples"))
        packets_tx = _first_num(actual, ("packets_transmitted", "transmitted", "sent", "packets_sent"))
        packets_rx = _first_num(actual, ("packets_received", "received"))
        loss_pct = _first_num(actual, ("loss_pct", "loss_percent", "loss"))
        within = actual.get("within_tolerance") if "within_tolerance" in actual else info.get("within_tolerance")
        raw_log = actual.get("raw_log") or info.get("ping_log") or info.get("raw_log") or info.get("log")
        command = actual.get("command")
        configured = _first_num(info, ("configured_rtt_ms", "configured_ms"))
        if configured is None:
            configured = _first_num(cfg, ("configured_rtt_ms", "configured_ms"))
        if within is None and mean_ms is not None and _is_num(tolerance) and _is_num(configured):
            within = abs(float(mean_ms) - float(configured)) <= float(tolerance)
        actual_out = None
        if any(v is not None for v in (mean_ms, min_ms, max_ms, mdev_ms, count, packets_tx, packets_rx, loss_pct, raw_log, command)):
            actual_out = {
                "mean_ms": _num(mean_ms),
                "min_ms": _num(min_ms),
                "max_ms": _num(max_ms),
                "mdev_ms": _num(mdev_ms),
                "count": _int_or_none(count),
                "packets_transmitted": _int_or_none(packets_tx),
                "packets_received": _int_or_none(packets_rx),
                "loss_pct": _num(loss_pct),
                "tolerance_ms": _num(tolerance),
                "within_tolerance": within if isinstance(within, bool) else None,
                "raw_log": raw_log if isinstance(raw_log, str) else None,
                "command": command if isinstance(command, str) else None,
            }
        out[sid] = {
            "scenario": sid,
            "status": status,
            "configured_rtt_ms": _num(configured),
            "mode": info.get("mode") or cfg.get("mode"),
            "required": info.get("required") if isinstance(info.get("required"), bool) else cfg.get("required"),
            "tolerance_ms": _num(tolerance),
            "actual_rtt_ms": actual_out,
            "within_tolerance": within if isinstance(within, bool) else None,
            "reason": info.get("reason") or info.get("failure_reason"),
            "setup_log": info.get("setup_log"),
            "ping_log": info.get("ping_log") or (raw_log if isinstance(raw_log, str) else None),
            "bind_host": info.get("bind_host"),
            "target_host": info.get("target_host") or info.get("client_host"),
            "source": "metadata" if info else ("config_only" if cfg else "not_recorded"),
        }
    return out


def _first_num(mapping: Mapping[str, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        value = mapping.get(key)
        if _is_num(value):
            return value
    return None


def _resolve_scenario_ids(ctx: _RunContext) -> list[str]:
    cfg_ids = _config_scenario_ids(ctx)
    raw_by_scenario = _raw_groups_by_scenario(ctx)
    raw_ids = sorted(raw_by_scenario)
    meta_ids = list(_metadata_scenario_raw(ctx))
    sel = ctx.selection
    sel_ids: list[str] = []
    if isinstance(sel.get("scenarios"), list):
        sel_ids = [str(s) for s in sel["scenarios"] if s]
    selection_scenarios = ctx.metadata.get("scenarios")
    if isinstance(selection_scenarios, dict) and not meta_ids:
        meta_ids = [str(k) for k in selection_scenarios]

    if sel_ids:
        base = list(sel_ids)
        # Keep configured scenarios that actually have raw data in this run.
        for sid in cfg_ids:
            if sid in raw_ids and sid not in base:
                base.append(sid)
    elif ctx.config_source in ("argument", "snapshot"):
        base = list(cfg_ids)
    else:
        base = []
    ordered: list[str] = []
    for sid in base + meta_ids + raw_ids:
        if sid not in ordered:
            ordered.append(sid)
    if not ordered:
        ordered = list(cfg_ids) or [TLS_SCENARIO_DEFAULT]
    return ordered


# ===========================================================================
# External status helpers (metadata / inventory / selection)
# ===========================================================================

def _normalize_external_status(raw: Any, default: str = "failed") -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().lower()
    if s in ("not_tested", "untested", "unknown", "pending", "n/a", "none"):
        return None
    if s in ("ok", "passed", "pass", "success", "successful", "enabled", "valid"):
        return "ok"
    if any(tok in s for tok in ("unsupported", "not_exposed", "not exposed", "not_supported", "not supported", "disabled", "not_enabled", "unavailable", "not_available", "not_in_liboqs", "not in liboqs", "absent", "missing_from_provider")):
        return "unsupported"
    if s in ("not_run", "not run", "not_selected", "not selected"):
        return "skipped"
    if "skip" in s:
        return "skipped"
    if any(tok in s for tok in ("fail", "error", "timeout", "timed_out", "missing", "crash", "killed", "refused", "abort")):
        return "failed"
    return default


def _status_reason_from_node(node: Any, default: str = "failed") -> tuple[str | None, str | None, str | None]:
    """Return ``(enum_status, raw_status_detail, reason_text)`` for a failure node."""
    if isinstance(node, str):
        enum = _normalize_external_status(node)
        return enum or default, node, None
    if not isinstance(node, Mapping):
        return None, None, None
    raw_status = node.get("status") or node.get("state") or node.get("result")
    reason = node.get("reason") or node.get("failure_reason") or node.get("error") or node.get("message")
    stage = node.get("stage")
    exit_code = node.get("exit_code")
    detail = str(raw_status) if raw_status is not None else None
    if raw_status is not None:
        enum = _normalize_external_status(raw_status)
        # Recognized non-failure statuses such as "not_tested"/"unknown" are
        # informational only: never turn them into a failure just because a
        # reason/comment string is attached (e.g. `discover --no-smoke`).
        if enum is None:
            return None, detail, None
    else:
        enum = None
    parts: list[str] = []
    if reason:
        parts.append(str(reason))
    if stage:
        parts.append(f"stage={stage}")
    if exit_code is not None:
        parts.append(f"exit_code={exit_code}")
    if not parts and detail:
        parts.append(detail)
    full_reason = "; ".join(parts) if parts else None
    if enum is None:
        if any(v is not None for v in (reason, stage, exit_code)):
            enum = default
    return enum, detail, full_reason


def _node_reason_text(node: Any, default: str = "skipped") -> str:
    """Human-readable reason text for a metadata/inventory status node."""
    if isinstance(node, str):
        return node
    if isinstance(node, Mapping):
        _enum, detail, reason = _status_reason_from_node(node, default=default)
        if reason:
            return reason
        if detail:
            return detail
    return default


def _target_failure_maps(ctx: _RunContext) -> tuple[dict[str, Any], dict[str, Any]]:
    """Normalize metadata ``target_failures`` into ``(kem_map, tls_map)``.

    Accepts both the orchestration dict shape
    ``{"kem": {...}, "tls": {group: {scenario: {...}}}}`` and the synthetic
    fixture list shape ``[{"kind": "tls", "group": ..., "scenario": ...,
    "status": ..., "reason": ...}, ...]``.  TLS entries are normalized to
    ``{group: node}`` where ``node`` may be a group-level dict or a
    per-scenario mapping ``{scenario: node}``.
    """
    kem_map: dict[str, Any] = {}
    tls_map: dict[str, Any] = {}
    raw = ctx.metadata.get("target_failures")
    if isinstance(raw, Mapping):
        kem_raw = raw.get("kem")
        if isinstance(kem_raw, Mapping):
            kem_map = {str(k): v for k, v in kem_raw.items()}
        tls_raw = raw.get("tls")
        if isinstance(tls_raw, Mapping):
            for group, node in tls_raw.items():
                tls_map[str(group)] = node
        # Also accept a flat mapping keyed by group/algorithm.
        for key, node in raw.items():
            if key in ("kem", "tls"):
                continue
            if isinstance(node, Mapping):
                if node.get("kind") == "kem" or node.get("benchmark") == "kem":
                    kem_map.setdefault(str(key), node)
                elif node.get("kind") == "tls" or node.get("benchmark") == "tls":
                    tls_map.setdefault(str(key), node)
    elif isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, Mapping):
                continue
            kind = str(entry.get("kind") or entry.get("benchmark") or entry.get("type") or "").lower()
            name = entry.get("group") or entry.get("algorithm") or entry.get("name") or entry.get("target")
            if not name:
                continue
            node = dict(entry)
            scenario = node.pop("scenario", None)
            if kind.startswith("kem"):
                kem_map.setdefault(str(name), node)
            else:
                # Treat unknown kinds as TLS (default benchmark in this platform is TLS groups).
                existing = tls_map.get(str(name))
                if scenario:
                    if isinstance(existing, Mapping) and not any(k in ctx.scenario_ids for k in existing):
                        merged = dict(existing)
                        merged[str(scenario)] = node
                        tls_map[str(name)] = merged
                    else:
                        merged = dict(existing) if isinstance(existing, Mapping) else {}
                        merged[str(scenario)] = node
                        tls_map[str(name)] = merged
                else:
                    tls_map[str(name)] = node
    return kem_map, tls_map


def _kem_external_info(ctx: _RunContext, alg: str) -> dict[str, Any]:
    info: dict[str, Any] = {"status": None, "detail": None, "reason": None, "source": None}

    def apply(node: Any, default: str = "failed", source: str = "metadata") -> None:
        st, detail, reason = _status_reason_from_node(node, default)
        if st is None or st == "ok":
            return
        if info["status"] is None:
            info.update(status=st, detail=detail, reason=reason, source=source)

    kem_tf, _tls_tf = _target_failure_maps(ctx)
    if alg in kem_tf:
        apply(kem_tf[alg], source="metadata.target_failures")
    entry = _inv_kem_entry(ctx, alg)
    if entry:
        apply(entry.get("smoke"), source=f"inventory.kems[{alg}].smoke")
        supported = entry.get("supported")
        enabled = entry.get("enabled")
        raw_st = entry.get("status")
        if supported is False or enabled is False:
            apply(
                {
                    "status": raw_st if raw_st and _normalize_external_status(raw_st) != "ok" else "unsupported",
                    "reason": entry.get("failure_reason") or entry.get("reason") or "not supported/enabled in this toolchain",
                },
                source=f"inventory.kems[{alg}]",
            )
        elif raw_st is not None and _normalize_external_status(raw_st) not in (None, "ok"):
            apply(
                {
                    "status": raw_st,
                    "reason": entry.get("failure_reason") or entry.get("reason"),
                    "exit_code": entry.get("exit_code"),
                },
                source=f"inventory.kems[{alg}]",
            )
        elif entry.get("failure_reason"):
            apply({"status": "failed", "reason": entry.get("failure_reason")}, source=f"inventory.kems[{alg}]")
    sel = ctx.selection
    if info["status"] is None and isinstance(sel, dict):
        skipped = sel.get("skipped_algorithms")
        if isinstance(skipped, dict) and alg in skipped:
            node = skipped[alg]
            st, detail, reason = _status_reason_from_node(node, default="skipped")
            if st in (None, "ok"):
                st = "skipped"
            info.update(
                status=st,
                detail=detail or "skipped_by_orchestrator",
                reason=reason or "skipped by orchestrator",
                source="metadata.selection.skipped_algorithms",
            )
        elif isinstance(sel.get("algorithms"), list):
            if alg not in [str(x) for x in sel["algorithms"]]:
                info.update(status="skipped", detail="not_selected", reason="not selected in this run", source="metadata.selection")
            else:
                bench = sel.get("benchmarked_algorithms")
                if isinstance(bench, list) and alg not in [str(x) for x in bench]:
                    info.update(
                        status="failed",
                        detail="no_raw_data",
                        reason="selected algorithm was not benchmarked and no raw data exists",
                        source="metadata.selection",
                    )
                else:
                    info.update(status="failed", detail="no_raw_data", reason="selected in this run but no raw data produced", source="metadata.selection")
    return info


def _group_external_info(ctx: _RunContext, group: str) -> dict[str, Any]:
    """Collect group/scenario failure/skip information from metadata/inventory."""
    info: dict[str, Any] = {"status": None, "detail": None, "reason": None, "scenarios": {}, "source": None}

    def set_group(node: Any, default: str = "failed", source: str = "metadata") -> None:
        st, detail, reason = _status_reason_from_node(node, default)
        if st is None or st == "ok":
            return
        if info["status"] is None:
            info.update(status=st, detail=detail, reason=reason, source=source)

    def set_scenario(sid: str, node: Any, default: str = "failed", source: str = "metadata") -> None:
        st, detail, reason = _status_reason_from_node(node, default)
        if st is None or st == "ok":
            return
        cur = info["scenarios"].setdefault(sid, {"status": st, "detail": detail, "reason": reason, "source": source})
        if cur.get("status") in (None, "ok"):
            cur.update(status=st, detail=detail, reason=reason, source=source)

    def apply(node: Any, default: str = "failed", source: str = "metadata") -> None:
        if node is None:
            return
        if isinstance(node, str):
            set_group(node, default, source)
            return
        if not isinstance(node, Mapping):
            return
        scen_keys = [
            str(k) for k in node
            if isinstance(k, str) and (k in ctx.scenario_ids) and isinstance(node[k], (Mapping, str))
        ]
        for key in scen_keys:
            set_scenario(key, node[key], default, source)
        nested = node.get("scenarios")
        if isinstance(nested, Mapping):
            for sid, value in nested.items():
                set_scenario(str(sid), value, default, source)
        flat = {k: v for k, v in node.items() if str(k) not in scen_keys and k != "scenarios"}
        if any(k in flat for k in ("status", "state", "result", "reason", "failure_reason", "error", "stage", "exit_code")):
            set_group(flat, default, source)

    _kem_tf, tls_tf = _target_failure_maps(ctx)
    if group in tls_tf:
        apply(tls_tf[group], source="metadata.target_failures")
    containers: list[tuple[Any, str]] = []
    tls_meta = ctx.metadata.get("tls")
    if isinstance(tls_meta, dict):
        containers.append((tls_meta.get("groups"), "metadata.tls.groups"))
        containers.append((tls_meta.get("target_failures"), "metadata.tls.target_failures"))
    containers.append((ctx.metadata.get("groups"), "metadata.groups"))
    containers.append((ctx.metadata.get("group_status"), "metadata.group_status"))
    containers.append((ctx.metadata.get("group_failures"), "metadata.group_failures"))
    for container, source in containers:
        if isinstance(container, dict) and group in container:
            apply(container[group], source=source)
    entry = _inv_group_entry(ctx, group)
    if entry:
        apply(entry.get("smoke"), source=f"inventory.groups[{group}].smoke")
        raw_st = entry.get("status")
        if entry.get("failure_reason") or (raw_st is not None and _normalize_external_status(raw_st) not in (None, "ok")):
            node: dict[str, Any] = {"status": raw_st, "reason": entry.get("failure_reason") or entry.get("reason"), "exit_code": entry.get("exit_code")}
            if raw_st is None:
                node["status"] = "failed"
            apply(node, source=f"inventory.groups[{group}]")
    sel = ctx.selection
    if isinstance(sel, dict):
        skipped = sel.get("skipped_groups")
        if isinstance(skipped, dict) and group in skipped and info["status"] is None:
            node = skipped[group]
            if isinstance(node, str):
                set_group({"status": "skipped", "reason": node or "skipped by orchestrator"}, default="skipped", source="metadata.selection.skipped_groups")
            else:
                apply(node, default="skipped", source="metadata.selection.skipped_groups")
                if info["status"] is None:
                    set_group(
                        {"status": "skipped", "reason": _node_reason_text(node)},
                        default="skipped",
                        source="metadata.selection.skipped_groups",
                    )
    return info


def _group_selection_status(ctx: _RunContext, group: str, global_status: str | None, global_reason: str | None, raw_any: bool) -> tuple[str, str | None, str | None]:
    sel = ctx.selection
    # Scenario-level outcome comes first: if the scenario itself was skipped or
    # failed during setup (e.g. missing netem permission), every group in it is
    # skipped/failed with the scenario reason — not "selected but no raw data".
    if global_status == "skipped":
        return "skipped", None, global_reason or "scenario skipped"
    if global_status == "failed":
        return "failed", None, global_reason or "scenario failed during setup"
    if isinstance(sel, dict):
        skipped = sel.get("skipped_groups")
        if isinstance(skipped, dict) and group in skipped:
            node = skipped[group]
            st, detail, reason = _status_reason_from_node(node, default="skipped")
            if st in (None, "ok"):
                st = "skipped"
            return st, detail or "skipped_by_orchestrator", reason or "skipped by orchestrator"
        groups = sel.get("groups")
        if isinstance(groups, list):
            if group not in [str(g) for g in groups]:
                return "skipped", "not_selected", "not selected in this run"
            bench = sel.get("benchmarked_groups")
            if isinstance(bench, list) and group not in [str(g) for g in bench]:
                return "failed", "no_raw_data", "selected group was not benchmarked and no raw data exists"
            return "failed", "no_raw_data", "selected in this run but no raw data produced"
    if raw_any:
        return "failed", "no_raw_data", "no raw data for group although scenario ran"
    if isinstance(sel, dict) and isinstance(sel.get("scenarios"), list) and ctx.scenario_ids:
        return "failed", "no_raw_data", "no raw data produced for selected scenario"
    return "skipped", "not_run", "scenario not run"


# ===========================================================================
# Group metadata resolution
# ===========================================================================

def _derive_group_meta(ctx: _RunContext, group: str) -> dict[str, Any]:
    key = _norm_group_key(group)
    if key in ctx.baseline_map:
        base = ctx.baseline_map[key]
        return {
            "group": group,
            "algorithm": base["algorithm"],
            "family": base["family"],
            "category": base["category"],
            "classical_component": base["classical_component"],
            "security_bits": base.get("security_bits"),
            "nist_level": base.get("nist_level"),
            "kem": None,
            "tls_name": None,
            "provider": "default",
        }
    lower = str(group).lower()
    if lower in ctx.kem_by_tls:
        alg = ctx.kem_by_tls[lower]
        entry = _inv_kem_entry(ctx, alg) or {}
        return {
            "group": group,
            "algorithm": alg,
            "family": entry.get("family") or _classify_kem_family(alg),
            "category": "pure_pq",
            "classical_component": None,
            "security_bits": entry.get("security_bits"),
            "nist_level": entry.get("nist_level"),
            "kem": alg,
            "tls_name": entry.get("tls_name") or lower,
            "provider": "oqsprovider",
        }
    for prefix, component in _schema.HYBRID_CLASSICAL_COMPONENTS.items():
        if lower.startswith(prefix + "_"):
            rest = lower[len(prefix) + 1:]
            alg = ctx.kem_by_tls.get(rest)
            if alg:
                entry = _inv_kem_entry(ctx, alg) or {}
                return {
                    "group": group,
                    "algorithm": alg,
                    "family": entry.get("family") or _classify_kem_family(alg),
                    "category": "hybrid",
                    "classical_component": component,
                    "security_bits": entry.get("security_bits"),
                    "nist_level": entry.get("nist_level"),
                    "kem": alg,
                    "tls_name": rest,
                    "provider": "oqsprovider",
                }
            return {
                "group": group,
                "algorithm": group,
                "family": "unknown",
                "category": "hybrid",
                "classical_component": component,
                "security_bits": None,
                "nist_level": None,
                "kem": None,
                "tls_name": rest,
                "provider": "oqsprovider",
            }
    return {
        "group": group,
        "algorithm": group,
        "family": "unknown",
        "category": "unknown",
        "classical_component": None,
        "security_bits": None,
        "nist_level": None,
        "kem": None,
        "tls_name": None,
        "provider": None,
    }


def _resolve_group_meta(ctx: _RunContext, group: str) -> dict[str, Any]:
    meta = _derive_group_meta(ctx, group)
    entry = _inv_group_entry(ctx, group)
    if not entry:
        return meta
    kem_name = entry.get("kem") or entry.get("kem_algorithm")
    alg_field = entry.get("algorithm")
    if kem_name:
        meta["algorithm"] = str(kem_name)
        meta["kem"] = str(kem_name)
    elif alg_field:
        meta["algorithm"] = str(alg_field)
        if meta["kem"] is None and meta["category"] in ("pure_pq", "hybrid"):
            meta["kem"] = ctx.kem_by_tls.get(str(alg_field).lower()) or meta["kem"]
    for key in ("family", "category", "classical_component", "security_bits", "nist_level", "tls_name", "provider"):
        if entry.get(key) is not None:
            meta[key] = entry[key]
    if entry.get("baseline") is True:
        meta["family"] = meta.get("family") or "classical"
        meta["category"] = meta.get("category") or "baseline"
        meta["classical_component"] = meta.get("classical_component") or meta.get("algorithm")
    if meta.get("family") in (None, ""):
        meta["family"] = "unknown"
    if meta.get("category") in (None, ""):
        meta["category"] = "unknown"
    if meta.get("algorithm") in (None, ""):
        meta["algorithm"] = meta.get("kem") or group
    return meta


def _kem_meta(ctx: _RunContext, alg: str) -> dict[str, Any]:
    entry = _inv_kem_entry(ctx, alg) or {}
    family = entry.get("family") or _classify_kem_family(alg)
    category = entry.get("category") or "pure_pq"
    return {
        "algorithm": alg,
        "family": family,
        "category": category,
        "parameter_set": entry.get("parameter_set") or alg,
        "security_bits": entry.get("security_bits"),
        "nist_level": entry.get("nist_level"),
        "standardization_status": entry.get("standardization_status"),
        "tls_name": entry.get("tls_name"),
        "inventory_entry": entry,
    }


# ===========================================================================
# Raw record loading helpers
# ===========================================================================

def _load_records(
    ctx: _RunContext,
    path: pathlib.Path,
    label: str,
    *,
    benchmark: str | None = None,
    algorithm: str | None = None,
    group: str | None = None,
) -> list[dict]:
    """Load a JSONL file, applying profile/run isolation and identity checks."""
    if not path.is_file():
        return []
    records, issues = _stats.read_jsonl(path)
    for issue in issues:
        ctx.warn(f"{label}: {issue}")
    kept: list[dict] = []
    mismatch = 0
    identity_excluded = 0
    for rec in records:
        if not isinstance(rec, dict):
            continue
        rec_profile = rec.get("profile")
        rec_run = rec.get("run_id")
        if (ctx.profile and rec_profile not in (None, "") and str(rec_profile) != str(ctx.profile)) or (
            ctx.run_id and rec_run not in (None, "") and str(rec_run) != str(ctx.run_id)
        ):
            mismatch += 1
            continue
        if benchmark is not None and rec.get("benchmark") not in (None, "", benchmark):
            identity_excluded += 1
            continue
        if algorithm is not None and rec.get("algorithm") not in (None, "", algorithm):
            identity_excluded += 1
            continue
        if group is not None and rec.get("group") not in (None, "") and not _group_names_equal(rec.get("group"), group):
            identity_excluded += 1
            continue
        kept.append(rec)
    if mismatch:
        ctx.warn(f"{label}: excluded {mismatch} record(s) with different profile/run_id (profile isolation)")
    if identity_excluded:
        ctx.warn(f"{label}: excluded {identity_excluded} record(s) whose benchmark/algorithm/group identity does not match the path")
    return kept


def _rec_ok(rec: Any) -> bool:
    if not isinstance(rec, dict):
        return False
    ok = rec.get("ok")
    status = rec.get("status")
    if ok is False:
        return False
    if status is not None and status != "ok":
        return False
    if ok is True:
        return True
    return status == "ok"


def _checks_failures(checks: Any) -> list[str]:
    if not isinstance(checks, dict):
        return []
    bad: list[str] = []
    for key, value in checks.items():
        if value is False or value is None:
            bad.append(str(key))
        elif isinstance(value, str) and value.strip().lower() in ("false", "0", "fail", "failed", "no"):
            bad.append(str(key))
    return bad


# ===========================================================================
# KEM aggregation
# ===========================================================================

def _read_process_json(ctx: _RunContext, path: pathlib.Path, label: str) -> tuple[dict[str, Any] | None, str | None]:
    if not path.is_file():
        return None, None
    data, err = _stats.read_json(path)
    if err:
        ctx.warn(f"{label}: {err}")
        return None, _rel(path, ctx.run_dir)
    if not isinstance(data, dict):
        ctx.warn(f"{label}: process JSON top-level value is not an object")
        return None, _rel(path, ctx.run_dir)
    issues = _schema.validate_process_record(data)
    if issues:
        ctx.warn(f"{label}: process JSON schema issue(s): {'; '.join(issues[:3])}")
    return data, _rel(path, ctx.run_dir)


def _process_rss_fields(proc: Mapping[str, Any]) -> dict[str, Any]:
    rss = proc.get("rss") if isinstance(proc.get("rss"), dict) else {}
    baseline = _num(rss.get("baseline_kib"))
    peak = _num(rss.get("peak_kib"))
    end = _num(rss.get("end_kib"))
    delta_peak = _num(rss.get("delta_peak_kib"))
    delta_end = _num(rss.get("delta_end_kib"))
    if delta_peak is None and _is_num(peak) and _is_num(baseline):
        delta_peak = _num(peak - baseline)
    if delta_end is None and _is_num(end) and _is_num(baseline):
        delta_end = _num(end - baseline)
    valid = rss.get("valid") if isinstance(rss.get("valid"), bool) else None
    return {
        "rss_baseline_kib": baseline,
        "rss_peak_kib": peak,
        "rss_end_kib": end,
        "rss_delta_peak_kib": delta_peak,
        "rss_delta_end_kib": delta_end,
        "rss_valid": valid,
        "rss_source": rss.get("source"),
    }


def _process_info(ctx: _RunContext, path: pathlib.Path, label: str) -> dict[str, Any] | None:
    proc, rel = _read_process_json(ctx, path, label)
    if proc is None:
        return None
    fields = _process_rss_fields(proc)
    cpu = proc.get("cpu") if isinstance(proc.get("cpu"), dict) else {}
    affinity = proc.get("affinity") if isinstance(proc.get("affinity"), dict) else {}
    return {
        "present": True,
        "role": proc.get("role"),
        "status": proc.get("status"),
        "exit_code": _int_or_none(proc.get("exit_code")),
        "error": proc.get("error"),
        "rss_baseline_kib": fields["rss_baseline_kib"],
        "rss_peak_kib": fields["rss_peak_kib"],
        "rss_end_kib": fields["rss_end_kib"],
        "rss_delta_peak_kib": fields["rss_delta_peak_kib"],
        "rss_delta_end_kib": fields["rss_delta_end_kib"],
        "rss_valid": fields["rss_valid"],
        "rss_source": fields["rss_source"],
        "cpu_total_ns": _num(cpu.get("total_ns")),
        "affinity": affinity.get("cpus") if isinstance(affinity, dict) else None,
        "source_file": rel,
    }


def _process_failed(proc: Mapping[str, Any] | None) -> bool:
    if not isinstance(proc, Mapping):
        return False
    if proc.get("status") == "failed" or proc.get("process_status") == "failed":
        return True
    exit_code = proc.get("exit_code")
    if exit_code is not None and _int_or_none(exit_code) not in (0, None):
        return True
    return False


def _kem_process_entry(ctx: _RunContext, path: pathlib.Path, label: str) -> dict[str, Any] | None:
    proc, rel = _read_process_json(ctx, path, label)
    if proc is None:
        return None
    fields = _process_rss_fields(proc)
    entry = {
        "rss_baseline_kib": fields["rss_baseline_kib"],
        "rss_peak_kib": fields["rss_peak_kib"],
        "rss_end_kib": fields["rss_end_kib"],
        "rss_delta_peak_kib": fields["rss_delta_peak_kib"],
        "rss_delta_end_kib": fields["rss_delta_end_kib"],
        "valid": fields["rss_valid"],
        "source": fields["rss_source"],
        "source_file": rel,
        "process_status": proc.get("status"),
        "exit_code": _int_or_none(proc.get("exit_code")),
        "error": proc.get("error"),
    }
    # Internal: process details are used for size extraction and then removed
    # before the summary is assembled.
    entry["_details"] = proc.get("details") if isinstance(proc.get("details"), dict) else None
    return entry


def _extract_sizes(record: Any, target: dict[str, Any]) -> None:
    if not isinstance(record, Mapping):
        return
    sources: list[Mapping[str, Any]] = [record]
    for key in ("sizes", "details"):
        nested = record.get(key)
        if isinstance(nested, Mapping):
            sources.append(nested)
            nested_sizes = nested.get("sizes")
            if isinstance(nested_sizes, Mapping):
                sources.append(nested_sizes)
    for source in sources:
        for key in SIZE_KEYS:
            if target.get(key) is None:
                value = source.get(key)
                if _is_num(value):
                    target[key] = int(value)


def _empty_counters() -> dict[str, int]:
    return {"total": 0, "validation": 0, "warmup": 0, "measure": 0, "valid_measure": 0, "failed": 0, "invalid": 0}


def _heap_entry(ctx: _RunContext, records: Sequence[Mapping[str, Any]], source_file: str | None) -> dict[str, Any]:
    raw: list[dict[str, Any]] = []
    for rec in records:
        raw.append({field: _num(rec.get(field)) for field in HEAP_FIELDS})
    entry: dict[str, Any] = {"n": len(records), "status": "ok" if records else "no_data"}
    for field in HEAP_FIELDS:
        entry[field] = _stats.median([rec.get(field) for rec in records]) if records else None
    entry["raw"] = raw
    if source_file is not None:
        entry["source_file"] = source_file
    return entry


def _kem_empty_info(ctx: _RunContext, alg: str, meta: dict[str, Any], status: str, failure_reason: str | None, detail: str | None = None, source: str | None = None) -> dict[str, Any]:
    sizes = {key: None for key in SIZE_KEYS}
    _extract_sizes(meta.get("inventory_entry"), sizes)
    tls_groups = _kem_tls_groups(ctx, alg)
    errors: list[str] = []
    if failure_reason:
        errors.append(failure_reason)
    return {
        "algorithm": alg,
        "family": meta["family"],
        "category": meta["category"],
        "parameter_set": meta["parameter_set"],
        "security_bits": meta.get("security_bits"),
        "nist_level": meta.get("nist_level"),
        "standardization_status": meta.get("standardization_status"),
        "sizes": sizes,
        "tls_groups": tls_groups,
        "status": status,
        "status_detail": detail,
        "failure_reason": failure_reason,
        "failure_source": source,
        "validation": None,
        "operations": {},
        "memory": {
            "process": None,
            "operations": {},
            "probe": {"present": False, "records": 0, "valid": 0, "failed": 0, "invalid": 0, "errors": [], "source_file": None},
        },
        "records": {"timing": _empty_counters(), "memory": _empty_counters()},
        "errors": errors,
        "raw_timing_source": None,
    }


def _kem_tls_groups(ctx: _RunContext, alg: str) -> list[str]:
    entry = _inv_kem_entry(ctx, alg)
    groups: list[str] = []
    if entry and isinstance(entry.get("tls_groups"), list):
        for group in entry["tls_groups"]:
            if group not in groups:
                groups.append(str(group))
    for group, meta in ctx.group_metas.items():
        if meta.get("kem") == alg or (meta.get("algorithm") == alg and meta.get("category") in ("pure_pq", "hybrid")):
            if group not in groups:
                groups.append(group)
    return groups


def _aggregate_kem_algorithm(ctx: _RunContext, alg: str, *, raw: dict[str, Any] | None) -> dict[str, Any]:
    meta = _kem_meta(ctx, alg)
    tls_groups = _kem_tls_groups(ctx, alg)
    if raw is None:
        ext = _kem_external_info(ctx, alg)
        status = ext["status"] or "skipped"
        reason = ext["reason"]
        detail = ext["detail"]
        if status == "skipped" and not reason:
            reason = "no raw data for this algorithm in this run"
        info = _kem_empty_info(ctx, alg, meta, status, reason, detail, ext.get("source"))
        info["tls_groups"] = tls_groups
        return info

    raw_dir: pathlib.Path = raw["dir"]
    timing_path = raw_dir / "timing.jsonl"
    memory_path = raw_dir / "memory.jsonl"
    timing_proc_path = raw_dir / "timing.process.json"
    memory_proc_path = raw_dir / "memory.process.json"
    failure_path = raw_dir / "failure.json"
    label = f"kem/{alg}"

    timing_records = _load_records(ctx, timing_path, f"{label}/timing.jsonl", benchmark="kem", algorithm=alg)
    memory_records = _load_records(ctx, memory_path, f"{label}/memory.jsonl", benchmark="kem", algorithm=alg)
    timing_proc = _kem_process_entry(ctx, timing_proc_path, f"{label}/timing.process.json")
    memory_proc = _kem_process_entry(ctx, memory_proc_path, f"{label}/memory.process.json")
    failure_info = _read_failure_json(ctx, [failure_path], label)
    memory_failure_info = _read_failure_json(ctx, [raw_dir / "memory.failure.json"], f"{label}/memory")

    errors: list[str] = []
    failure_reasons: list[str] = []

    # -- validation records ------------------------------------------------
    validation_records = [r for r in timing_records + memory_records if r.get("record_type") == "validation"]
    self_test_records = [r for r in validation_records if r.get("operation") in (None, "self_test")]
    self_test_ok: bool | None = None
    self_test_checks: dict[str, Any] | None = None
    self_test_status: str | None = None
    if self_test_records:
        all_ok = True
        for rec in self_test_records:
            if not (_rec_ok(rec) and not _checks_failures(rec.get("checks"))):
                all_ok = False
            if isinstance(rec.get("checks"), dict) and self_test_checks is None:
                self_test_checks = dict(rec["checks"])
            if self_test_status is None and rec.get("status") is not None:
                self_test_status = str(rec.get("status"))
        self_test_ok = all_ok
        if not all_ok:
            failure_reasons.append("KEM validation self-test failed")
    else:
        errors.append("no validation record (self-test) found")
        ctx.warn(f"{label}: no validation record found; correctness self-test evidence is missing")

    sizes = {key: None for key in SIZE_KEYS}
    entry = _inv_kem_entry(ctx, alg) or {}
    _extract_sizes(entry.get("sizes"), sizes)
    if isinstance(timing_proc, dict):
        _extract_sizes(timing_proc.get("_details"), sizes)
    if isinstance(memory_proc, dict):
        _extract_sizes(memory_proc.get("_details"), sizes)
    _extract_sizes(timing_proc, sizes)
    _extract_sizes(memory_proc, sizes)
    for rec in validation_records:
        _extract_sizes(rec, sizes)
    if isinstance(timing_proc, dict):
        timing_proc.pop("_details", None)
    if isinstance(memory_proc, dict):
        memory_proc.pop("_details", None)

    # -- timing samples ----------------------------------------------------
    t_counters = _empty_counters()
    t_counters["validation"] = len(validation_records and [r for r in timing_records if r.get("record_type") == "validation"])
    t_validation = t_counters["validation"]
    t_counters["total"] = len(timing_records)
    t_samples = [r for r in timing_records if r.get("record_type") != "validation"]
    t_counters["total"] = len(timing_records)
    timing_by_op: dict[str, list[Any]] = {op: [] for op in ctx.kem_operations}
    failed_records: list[dict[str, Any]] = []
    invalid_records: list[dict[str, Any]] = []
    verified_measured = 0
    verified_warmup = 0
    for rec in t_samples:
        phase = rec.get("phase")
        op = str(rec.get("operation") or "")
        status = rec.get("status")
        ok_val = rec.get("ok")
        failed = (ok_val is False) or (status is not None and status != "ok")
        checks_bad = _checks_failures(rec.get("checks"))
        if phase == "warmup":
            t_counters["warmup"] += 1
        elif phase == "measure":
            t_counters["measure"] += 1
        else:
            t_counters["invalid"] += 1
            invalid_records.append({"record": rec, "reason": f"phase={phase!r}"})
            continue
        if failed:
            t_counters["failed"] += 1
            failed_records.append({"record": rec, "phase": phase, "operation": op})
            continue
        if checks_bad:
            t_counters["invalid"] += 1
            invalid_records.append({"record": rec, "reason": f"checks failed: {','.join(checks_bad)}"})
            continue
        verified = True
        if rec.get("timing_instrumented") is True:
            t_counters["invalid"] += 1
            invalid_records.append({"record": rec, "reason": "timing_instrumented=true excluded from timing stats"})
            verified = True
        else:
            duration = rec.get("duration_ns")
            if not _is_num(duration) or duration < 0:
                t_counters["invalid"] += 1
                invalid_records.append({"record": rec, "reason": f"invalid duration_ns={duration!r}"})
            elif op not in timing_by_op:
                t_counters["invalid"] += 1
                invalid_records.append({"record": rec, "reason": f"unexpected operation {op!r}"})
            else:
                if phase == "measure":
                    timing_by_op[op].append(duration)
                    t_counters["valid_measure"] += 1
                    verified_measured += 1
                else:
                    verified_warmup += 1
                continue
        if phase == "warmup":
            verified_warmup += 1
        else:
            verified_measured += 1

    if t_counters["failed"]:
        failure_reasons.append(f"{t_counters['failed']} failed timing sample(s) recorded")
        sample_errors = []
        for item in failed_records[:5]:
            rec = item["record"]
            detail = rec.get("error") or f"status={rec.get('status')!r}"
            sample_errors.append(f"{item['phase']}/{item['operation']}: {detail}")
        errors.extend(sample_errors)
    if invalid_records:
        for item in invalid_records[:5]:
            errors.append(f"excluded timing record: {item['reason']}")
        ctx.warn(f"{label}: excluded {len(invalid_records)} timing record(s) (see errors)")

    operations: dict[str, Any] = {}
    for op in ctx.kem_operations:
        values = timing_by_op.get(op, [])
        if values:
            stats = _stats.summarize_ns(values)
            stats["status"] = "ok"
            stats["raw_ns"] = [v for v in values]
            operations[op] = stats
        else:
            operations[op] = {
                "n": 0,
                "median_ns": None,
                "p95_ns": None,
                "p99_ns": None,
                "min_ns": None,
                "max_ns": None,
                "mean_ns": None,
                "unit": "ns",
                "status": "no_data",
                "raw_ns": [],
            }
            failure_reasons.append(f"no valid measured timing samples for {op}")

    # -- memory probe samples ---------------------------------------------
    m_counters = _empty_counters()
    m_samples = [r for r in memory_records if r.get("record_type") != "validation"]
    m_counters["validation"] = sum(1 for r in memory_records if r.get("record_type") == "validation")
    m_counters["total"] = len(memory_records)
    mem_by_op: dict[str, list[dict[str, Any]]] = {op: [] for op in ctx.kem_operations}
    mem_failed = 0
    mem_invalid = 0
    mem_errors: list[str] = []
    mem_verified = 0
    for rec in m_samples:
        phase = rec.get("phase")
        op = str(rec.get("operation") or "")
        status = rec.get("status")
        ok_val = rec.get("ok")
        failed = (ok_val is False) or (status is not None and status != "ok")
        if phase == "warmup":
            m_counters["warmup"] += 1
        elif phase == "measure":
            m_counters["measure"] += 1
        else:
            m_counters["invalid"] += 1
            mem_invalid += 1
            mem_errors.append(f"memory record with phase={phase!r}")
            continue
        if failed:
            m_counters["failed"] += 1
            mem_failed += 1
            mem_errors.append(f"failed memory sample ({phase}/{op}): {rec.get('error') or status!r}")
            continue
        if _checks_failures(rec.get("checks")):
            m_counters["invalid"] += 1
            mem_invalid += 1
            mem_errors.append(f"memory sample checks failed ({phase}/{op})")
            continue
        if rec.get("timing_instrumented") is not True:
            m_counters["invalid"] += 1
            mem_invalid += 1
            mem_errors.append(f"memory sample without timing_instrumented=true ({phase}/{op})")
            continue
        if op not in mem_by_op:
            m_counters["invalid"] += 1
            mem_invalid += 1
            mem_errors.append(f"unexpected memory operation {op!r}")
            continue
        mem_verified += 1
        if phase == "measure":
            mem_by_op[op].append(rec)
            m_counters["valid_measure"] += 1
    memory_operations: dict[str, Any] = {}
    memory_probe_errors: list[str] = []
    if memory_path.is_file() or mem_by_op:
        for op, recs in mem_by_op.items():
            heap = _heap_entry(ctx, recs, _rel(memory_path, ctx.run_dir))
            if not recs:
                heap["status"] = "no_data"
            heap["source_file"] = _rel(memory_path, ctx.run_dir)
            memory_operations[op] = heap
    for msg in _dedupe(mem_errors):
        memory_probe_errors.append(msg)
    if memory_failure_info is not None:
        m_reason = memory_failure_info.get("reason") or "memory probe failed"
        memory_probe_errors.append(f"orchestrator memory failure: {m_reason}")
        errors.append(f"memory probe failure: {m_reason}")
        if memory_failure_info.get("exit_code") == 4 or "correctness" in str(m_reason).lower():
            failure_reasons.append(f"memory probe failed: {m_reason}")
    if memory_proc is not None:
        mp_status = memory_proc.get("process_status")
        mp_exit = memory_proc.get("exit_code")
        if mp_status == "failed" or (mp_exit is not None and mp_exit not in (0, None)):
            msg = f"memory probe process failed (status={mp_status!r}, exit_code={mp_exit!r})"
            if memory_proc.get("error"):
                msg += f": {memory_proc['error']}"
            memory_probe_errors.append(msg)
            if mp_exit == 4 or mem_failed:
                failure_reasons.append(msg)
    if mem_failed:
        failure_reasons.append(f"{mem_failed} failed memory-probe sample(s)")
        memory_probe_errors.append(f"{mem_failed} failed memory-probe sample(s)")
    if mem_invalid:
        memory_probe_errors.append(f"{mem_invalid} invalid memory-probe record(s) excluded")
        ctx.warn(f"{label}: excluded {mem_invalid} memory-probe record(s)")
    if memory_probe_errors and memory_path.is_file():
        ctx.warn(f"{label}: memory probe issues: {'; '.join(_dedupe(memory_probe_errors)[:3])}")

    # -- process / failure evidence ---------------------------------------
    timing_failed = _process_failed(timing_proc)
    if timing_failed:
        msg = f"timing process failed (status={timing_proc.get('process_status')!r}, exit_code={timing_proc.get('exit_code')!r})"
        if timing_proc.get("error"):
            msg += f": {timing_proc['error']}"
        failure_reasons.append(msg)
        errors.append(msg)
    if failure_info is not None:
        msg = f"orchestrator failure.json: {failure_info.get('reason')}"
        failure_reasons.append(msg)
        errors.append(msg)
    if not timing_path.is_file():
        failure_reasons.append("timing.jsonl not found")
    elif t_counters["valid_measure"] == 0 and not failure_reasons:
        failure_reasons.append("no valid measured timing samples")

    # -- memory process fallback ------------------------------------------
    process_entry = timing_proc if timing_proc is not None else memory_proc
    probe_present = memory_path.is_file()
    probe = {
        "present": probe_present,
        "records": len(memory_records),
        "valid": m_counters["valid_measure"],
        "failed": m_counters["failed"],
        "invalid": m_counters["invalid"],
        "errors": _dedupe(memory_probe_errors),
        "failure": memory_failure_info.get("reason") if memory_failure_info else None,
        "source_file": _rel(memory_path, ctx.run_dir) if probe_present else None,
    }

    # -- status ------------------------------------------------------------
    if failure_reasons:
        status = "failed"
        failure_reason = "; ".join(_dedupe(failure_reasons))
    else:
        status = "ok"
        failure_reason = None

    validation = {
        "self_test_ok": self_test_ok,
        "self_test_status": self_test_status,
        "self_test_checks": self_test_checks,
        "samples_verified": verified_measured + verified_warmup,
        "measured_samples_verified": verified_measured,
        "warmup_samples_verified": verified_warmup,
        "failed_samples": t_counters["failed"],
        "memory_samples_verified": mem_verified,
        "sizes": sizes,
    }

    return {
        "algorithm": alg,
        "family": meta["family"],
        "category": meta["category"],
        "parameter_set": meta["parameter_set"],
        "security_bits": meta.get("security_bits"),
        "nist_level": meta.get("nist_level"),
        "standardization_status": meta.get("standardization_status"),
        "sizes": sizes,
        "tls_groups": tls_groups,
        "status": status,
        "status_detail": None,
        "failure_reason": failure_reason,
        "failure_source": "raw" if failure_reason else None,
        "validation": validation,
        "operations": operations,
        "memory": {
            "process": process_entry,
            "operations": memory_operations,
            "probe": probe,
        },
        "records": {"timing": t_counters, "memory": m_counters},
        "errors": _dedupe(errors),
        "raw_timing_source": _rel(timing_path, ctx.run_dir) if timing_path.is_file() else None,
    }


def _read_failure_json(ctx: _RunContext, paths: Sequence[pathlib.Path], label: str) -> dict[str, Any] | None:
    for path in paths:
        if not path.is_file():
            continue
        data, err = _stats.read_json(path)
        if err:
            ctx.warn(f"{label}: failure.json unreadable: {err}")
            return {"present": True, "fatal": True, "status": "failed", "reason": f"failure.json unreadable: {err}", "source_file": _rel(path, ctx.run_dir)}
        if not isinstance(data, dict):
            ctx.warn(f"{label}: failure.json is not an object")
            return {"present": True, "fatal": True, "status": "failed", "reason": "failure.json is not an object", "source_file": _rel(path, ctx.run_dir)}
        reason = data.get("reason") or data.get("error") or data.get("message")
        stage = data.get("stage")
        exit_code = data.get("exit_code")
        orch = data.get("orchestrator_failures")
        orch_list = list(orch) if isinstance(orch, list) else []
        pair = data.get("pair") if isinstance(data.get("pair"), dict) else None
        # Process-level (fatal) failures carry orchestrator_failures entries
        # (ready timeout, process timeout/kill, missing JSONL/process JSON,
        # unexpected exit code).  A failure.json that only reflects failed
        # handshake attempts (pair.failed > 0, pair.attempts_ok > 0) is
        # non-fatal: the JSONL records carry those failures and valid samples
        # are still aggregated; the scenario fails only if no valid pairs exist.
        fatal = bool(orch_list)
        if not fatal and pair is not None:
            attempts_ok = pair.get("attempts_ok")
            fails = pair.get("failed")
            if _is_num(attempts_ok) and attempts_ok == 0 and _is_num(fails) and fails > 0:
                fatal = True
        parts: list[str] = []
        if reason:
            parts.append(str(reason))
        if stage:
            parts.append(f"stage={stage}")
        if exit_code is not None:
            parts.append(f"exit_code={exit_code}")
        text = "; ".join(parts) if parts else "orchestrator-level failure recorded"
        if fatal:
            ctx.warn(f"{label}: orchestrator failure.json present: {text}")
        else:
            ctx.warn(f"{label}: handshake-level failure.json present (non-fatal; failures are counted from JSONL): {text}")
        return {
            "present": True,
            "fatal": fatal,
            "status": data.get("status") or "failed",
            "reason": text,
            "stage": stage,
            "exit_code": exit_code,
            "kind": data.get("kind"),
            "orchestrator_failures": orch_list,
            "source_file": _rel(path, ctx.run_dir),
        }
    return None


def _build_kem_section(ctx: _RunContext) -> dict[str, Any]:
    # Group metadata must be resolved first so KEM tls_groups are populated.
    raw_kem = ctx.layout.get("kem", {})
    targets: list[str] = []

    def add(alg: Any) -> None:
        if alg is None:
            return
        alg = str(alg)
        if alg and alg not in targets:
            targets.append(alg)

    for alg in ctx.inv_norm["kems"]:
        add(alg)
    sel = ctx.selection
    if isinstance(sel, dict) and isinstance(sel.get("algorithms"), list):
        for alg in sel["algorithms"]:
            add(alg)
    tf = ctx.metadata.get("target_failures")
    if isinstance(tf, dict) and isinstance(tf.get("kem"), dict):
        for alg in tf["kem"]:
            add(alg)
    for alg in sorted(raw_kem):
        add(alg)

    algorithms: dict[str, Any] = {}
    for alg in targets:
        algorithms[alg] = _aggregate_kem_algorithm(ctx, alg, raw=raw_kem.get(alg))

    excluded: list[dict[str, Any]] = []
    for entry in ctx.inv_norm["excluded"]:
        if isinstance(entry, dict):
            excluded.append(
                {
                    "name": entry.get("name"),
                    "kind": entry.get("kind"),
                    "reason": entry.get("reason"),
                    "source": "inventory",
                }
            )
    return {"algorithms": algorithms, "excluded": excluded}


# ===========================================================================
# TLS classification and aggregation
# ===========================================================================

def _classify_pair(
    client: Mapping[str, Any] | None,
    server: Mapping[str, Any] | None,
    group: str,
    *,
    require_duration: bool = True,
    require_instrumented: bool | None = None,
    tcp_nodelay: bool | None = None,
) -> tuple[str | None, list[str]]:
    """Classify a joined client/server attempt; ``None`` means valid."""
    if client is None or server is None:
        missing = []
        if client is None:
            missing.append("client")
        if server is None:
            missing.append("server")
        return "failed", ["missing " + "/".join(missing) + " record"]
    c_checks = client.get("checks") if isinstance(client.get("checks"), dict) else {}
    s_checks = server.get("checks") if isinstance(server.get("checks"), dict) else {}

    def timeout(rec: Mapping[str, Any]) -> bool:
        st = rec.get("status")
        if isinstance(st, str) and st.strip().lower() == "timeout":
            return True
        err = rec.get("error")
        return isinstance(err, str) and "timeout" in err.lower()

    if timeout(client) or timeout(server):
        return "timeout", ["timeout status recorded"]

    hrr_reasons: list[str] = []
    for side, rec, checks in (("client", client, c_checks), ("server", server, s_checks)):
        if rec.get("hrr") is True:
            hrr_reasons.append(f"{side}:hrr=true")
        if str(rec.get("status") or "").lower() == "hrr":
            hrr_reasons.append(f"{side}:status=hrr")
        for key in ("no_hrr", "hrr"):
            if checks.get(key) is False:
                hrr_reasons.append(f"{side}:checks.{key}=false")
        for key in ("clienthello_count", "serverhello_count"):
            value = rec.get(key)
            if _is_num(value) and value > 1:
                hrr_reasons.append(f"{side}:{key}={int(value)}")
    if hrr_reasons:
        return "hrr", hrr_reasons

    resumed_reasons: list[str] = []
    for side, rec, checks in (("client", client, c_checks), ("server", server, s_checks)):
        if rec.get("session_reused") is True:
            resumed_reasons.append(f"{side}:session_reused=true")
        if str(rec.get("status") or "").lower() == "resumed":
            resumed_reasons.append(f"{side}:status=resumed")
        if checks.get("session_reused") is False:
            resumed_reasons.append(f"{side}:checks.session_reused=false")
        if checks.get("session_not_reused") is False:
            resumed_reasons.append(f"{side}:checks.session_not_reused=false")
        if checks.get("resumed") is True:
            resumed_reasons.append(f"{side}:checks.resumed=true")
    if resumed_reasons:
        return "resumed", resumed_reasons

    group_reasons: list[str] = []
    for side, rec, checks in (("client", client, c_checks), ("server", server, s_checks)):
        if str(rec.get("status") or "").lower() == "wrong_group":
            group_reasons.append(f"{side}:status=wrong_group")
        for key in ("negotiated_group", "expected_group"):
            value = rec.get(key)
            if value is not None and not _group_names_equal(value, group):
                group_reasons.append(f"{side}:{key}={value!r} != {group!r}")
        if checks.get("group_ok") is False:
            group_reasons.append(f"{side}:checks.group_ok=false")
        if checks.get("wrong_group") is True:
            group_reasons.append(f"{side}:checks.wrong_group=true")
    if group_reasons:
        return "wrong_group", group_reasons

    version_reasons: list[str] = []
    for side, rec, checks in (("client", client, c_checks), ("server", server, s_checks)):
        if str(rec.get("status") or "").lower() == "wrong_version":
            version_reasons.append(f"{side}:status=wrong_version")
        value = rec.get("tls_version")
        if value is not None and str(value) not in _schema.TLS_VALID_VERSIONS:
            version_reasons.append(f"{side}:tls_version={value!r}")
        for key in ("tls_version_ok", "version_ok"):
            if checks.get(key) is False:
                version_reasons.append(f"{side}:checks.{key}=false")
        if checks.get("wrong_version") is True:
            version_reasons.append(f"{side}:checks.wrong_version=true")
    if version_reasons:
        return "wrong_version", version_reasons

    if not _rec_ok(client) or not _rec_ok(server):
        fail_reasons: list[str] = []
        non_ok_statuses: list[str] = []
        for side, rec in (("client", client), ("server", server)):
            if not _rec_ok(rec):
                st = rec.get("status")
                err = rec.get("error")
                if isinstance(st, str) and st != "ok":
                    non_ok_statuses.append(st.lower())
                fail_reasons.append(f"{side}:status={st!r}" + (f" error={err}" if err else ""))
        # tls_bench encodes validation/invariant failures as distinct statuses
        # (e.g. extra_key_share, wrong_cipher, ticket_issued).  When every
        # non-ok status is invariant-type, count the attempt in "other";
        # generic handshake/connect failures stay in "failed".
        if non_ok_statuses and all(s in TLS_INVARIANT_STATUSES for s in non_ok_statuses):
            return "other", fail_reasons
        return "failed", fail_reasons

    other: list[str] = []
    # Older captures have neither a policy in their snapshot nor socket fields.
    if tcp_nodelay is not None or "tcp_nodelay" in client or "tcp_nodelay" in server:
        expected_policy = client.get("tcp_nodelay") if tcp_nodelay is None else tcp_nodelay
        if (not isinstance(expected_policy, bool) or client.get("tcp_nodelay") is not expected_policy
                or server.get("tcp_nodelay") is not expected_policy):
            other.append("tcp_nodelay mismatch between peers or configuration")
    for side, rec, checks in (("client", client, c_checks), ("server", server, s_checks)):
        for key, expected in _schema.TLS_SCALAR_INVARIANTS.items():
            value = rec.get(key)
            if value is None:
                continue
            if key == "cert_verify_ok":
                # Client verifies the server certificate; server has no client auth.
                if side == "server":
                    continue
                if value is not True:
                    other.append(f"{side}:{key}={value!r}")
                continue
            if isinstance(expected, bool):
                if bool(value) is not expected:
                    other.append(f"{side}:{key}={value!r}")
            else:
                if not _is_num(value) or value != expected:
                    other.append(f"{side}:{key}={value!r}")
        for key in ("clienthello_count", "serverhello_count"):
            value = rec.get(key)
            if value is not None and _is_num(value) and value < 1:
                other.append(f"{side}:{key}={value!r}")
        handled = {
            "group_ok", "tls_version_ok", "version_ok", "wrong_group", "wrong_version",
            "no_hrr", "hrr", "session_reused", "resumed", "session_not_reused",
        }
        for key in _checks_failures(checks):
            if key not in handled:
                other.append(f"{side}:checks.{key}=false")
    if require_instrumented is not None:
        for side, rec in (("client", client), ("server", server)):
            flag = rec.get("timing_instrumented")
            if require_instrumented:
                if flag is not True:
                    other.append(f"{side}:timing_instrumented={flag!r} (expected true for heap probe)")
            else:
                if flag is True:
                    other.append(f"{side}:timing_instrumented=true excluded from timing stats")
    if require_duration:
        for side, rec in (("client", client), ("server", server)):
            duration = rec.get("duration_ns")
            if not _is_num(duration) or duration < 0:
                other.append(f"{side}:duration_ns={duration!r}")
    if other:
        return "other", other
    return None, []


def _connection_index(rec: Mapping[str, Any]) -> int | None:
    value = rec.get("connection_index")
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return None


def _join_attempts(
    ctx: _RunContext,
    client_records: Sequence[Mapping[str, Any]],
    server_records: Sequence[Mapping[str, Any]],
    group: str,
    label: str,
    *,
    require_duration: bool = True,
    require_instrumented: bool | None = None,
) -> dict[str, Any]:
    c_map: dict[int, Mapping[str, Any]] = {}
    s_map: dict[int, Mapping[str, Any]] = {}
    unjoinable: list[tuple[str, Mapping[str, Any], str]] = []
    for side, records, target in (("client", client_records, c_map), ("server", server_records, s_map)):
        for rec in records:
            idx = _connection_index(rec)
            if idx is None:
                unjoinable.append((side, rec, "missing/invalid connection_index"))
                continue
            if idx in target:
                unjoinable.append((side, rec, f"duplicate connection_index {idx}"))
                continue
            target[idx] = rec
    indices = sorted(set(c_map) | set(s_map))
    valid: list[tuple[int, Mapping[str, Any], Mapping[str, Any]]] = []
    errors: dict[str, int] = {bucket: 0 for bucket in _schema.TLS_ERROR_BUCKETS}
    failures: list[dict[str, Any]] = []
    warmup_attempts = 0

    for idx in indices:
        client = c_map.get(idx)
        server = s_map.get(idx)
        c_phase = (client or {}).get("phase")
        s_phase = (server or {}).get("phase")
        phases = [p for p in (c_phase, s_phase) if p in ("warmup", "measure")]
        phase = "warmup" if "warmup" in phases else "measure"
        mismatch = "warmup" in phases and "measure" in phases
        if phase == "warmup":
            warmup_attempts += 1
        if mismatch:
            category, reasons = "other", ["client/server phase mismatch"]
        else:
            category, reasons = _classify_pair(
                client, server, group,
                require_duration=require_duration,
                require_instrumented=require_instrumented,
                tcp_nodelay=(ctx.config.get("tls") or {}).get("tcp_nodelay"),
            )
        if category is None:
            if phase == "measure":
                assert client is not None and server is not None
                valid.append((idx, client, server))
            continue
        errors[category] = errors.get(category, 0) + 1
        err_text = None
        for side, rec in (("client", client), ("server", server)):
            if isinstance(rec, Mapping) and rec.get("error"):
                err_text = (err_text + "; " if err_text else "") + f"{side}: {rec.get('error')}"
        failures.append(
            {
                "connection_index": idx,
                "phase": phase,
                "category": category,
                "client_status": client.get("status") if isinstance(client, Mapping) else None,
                "server_status": server.get("status") if isinstance(server, Mapping) else None,
                "error": err_text or "; ".join(reasons),
                "reasons": reasons,
            }
        )

    for side, rec, reason in unjoinable:
        if _rec_ok(rec):
            category = "other"
        else:
            category = "failed"
        errors[category] = errors.get(category, 0) + 1
        failures.append(
            {
                "connection_index": None,
                "phase": rec.get("phase"),
                "category": category,
                "client_status": rec.get("status") if side == "client" else None,
                "server_status": rec.get("status") if side == "server" else None,
                "error": f"{side}: {reason}",
                "reasons": [reason],
            }
        )
        ctx.warn(f"{label}: {side} record excluded from join ({reason})")

    errors_total = sum(errors.values())
    errors_out = {"total": errors_total}
    for bucket in _schema.TLS_ERROR_BUCKETS:
        errors_out[bucket] = errors.get(bucket, 0)
    return {
        "valid": valid,
        "errors": errors_out,
        "failures": failures,
        "warmup": warmup_attempts,
        "indices": indices,
    }


def _median_metric(values: Iterable[Any], *, non_negative: bool = True) -> Any:
    cleaned = []
    for value in values:
        if not _is_num(value):
            continue
        if non_negative and value < 0:
            continue
        cleaned.append(value)
    if not cleaned:
        return None
    return _num(_stats.median(cleaned))


def _first_metric(primary: Mapping[str, Any] | None, secondary: Mapping[str, Any] | None, key: str) -> Any:
    for rec in (primary, secondary):
        if isinstance(rec, Mapping):
            value = rec.get(key)
            if _is_num(value):
                return value
    return None


def _bytes_scope_of(rec: Mapping[str, Any]) -> str | None:
    scope = rec.get("bytes_scope")
    if scope in _schema.BYTES_SCOPES:
        return str(scope)
    if _is_num(rec.get("handshake_wire_bytes")):
        return "wire"
    if _is_num(rec.get("handshake_message_bytes")):
        return "handshake_messages"
    return None


def _build_tls_scenario_stats(
    ctx: _RunContext,
    valid: Sequence[tuple[int, Mapping[str, Any], Mapping[str, Any]]],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    """Compute client/server stats, bytes block, raw arrays and RSS trace."""
    client_durations: list[Any] = []
    server_durations: list[Any] = []
    client_cpu: list[Any] = []
    server_cpu: list[Any] = []
    tcp_connect: list[Any] = []
    total_wall: list[Any] = []
    wire_vals: list[Any] = []
    msg_vals: list[Any] = []
    ch_vals: list[Any] = []
    scopes: list[str | None] = []

    raw = {
        "connection_index": [],
        "client_duration_ns": [],
        "server_duration_ns": [],
        "client_cpu_ns": [],
        "server_cpu_ns": [],
        "tcp_connect_ns": [],
        "total_wall_ns": [],
        "handshake_wire_bytes": [],
        "handshake_message_bytes": [],
        "clienthello_bytes": [],
        "bytes_scope": [],
        "tcp_segs_in": [],
        "tcp_segs_out": [],
    }
    rss_client: list[list[Any]] = []
    rss_server: list[list[Any]] = []

    for idx, client, server in valid:
        c_dur = _num(client.get("duration_ns"))
        s_dur = _num(server.get("duration_ns"))
        c_cpu = _num(client.get("cpu_ns"))
        s_cpu = _num(server.get("cpu_ns"))
        tcp = _num(client.get("tcp_connect_ns"))
        wall = _num(client.get("total_wall_ns"))
        c_scope = _bytes_scope_of(client)
        s_scope = _bytes_scope_of(server)
        if c_scope is None and s_scope is not None:
            c_scope = s_scope
        scope = c_scope or s_scope
        wire = _first_metric(client, server, "handshake_wire_bytes")
        msg = _first_metric(client, server, "handshake_message_bytes")
        ch = _first_metric(client, server, "clienthello_bytes")
        segs_in = _num(client.get("tcp_segs_in"))
        segs_out = _num(client.get("tcp_segs_out"))

        client_durations.append(c_dur)
        server_durations.append(s_dur)
        if c_cpu is not None and c_cpu >= 0:
            client_cpu.append(c_cpu)
        if s_cpu is not None and s_cpu >= 0:
            server_cpu.append(s_cpu)
        if tcp is not None and tcp >= 0:
            tcp_connect.append(tcp)
        if wall is not None and wall >= 0:
            total_wall.append(wall)
        scopes.append(scope)
        if scope == "wire" and wire is not None:
            wire_vals.append(wire)
        if msg is not None:
            msg_vals.append(msg)
        if ch is not None:
            ch_vals.append(ch)

        raw["connection_index"].append(idx)
        raw["client_duration_ns"].append(c_dur)
        raw["server_duration_ns"].append(s_dur)
        raw["client_cpu_ns"].append(c_cpu)
        raw["server_cpu_ns"].append(s_cpu)
        raw["tcp_connect_ns"].append(tcp)
        raw["total_wall_ns"].append(wall)
        raw["handshake_wire_bytes"].append(wire)
        raw["handshake_message_bytes"].append(msg)
        raw["clienthello_bytes"].append(ch)
        raw["bytes_scope"].append(scope)
        raw["tcp_segs_in"].append(segs_in)
        raw["tcp_segs_out"].append(segs_out)

        c_rss = client.get("rss_kib")
        s_rss = server.get("rss_kib")
        if _is_num(c_rss) and c_rss > 0:
            rss_client.append([idx, _num(c_rss)])
        if _is_num(s_rss) and s_rss > 0:
            rss_server.append([idx, _num(s_rss)])

    if not valid:
        return None, None, {
            "handshake_wire_bytes_median": None,
            "clienthello_bytes_median": None,
            "handshake_message_bytes_median": None,
            "scope": "unknown",
            "wire_n": 0,
            "message_n": 0,
        }, raw, {"client": [], "server": []}, None

    client_stats = _stats.summarize_ns(client_durations)
    client_stats = {
        "n": client_stats["n"],
        "median_ns": client_stats["median_ns"],
        "p95_ns": client_stats["p95_ns"],
        "p99_ns": client_stats["p99_ns"],
        "min_ns": client_stats["min_ns"],
        "max_ns": client_stats["max_ns"],
        "mean_ns": client_stats["mean_ns"],
        "cpu_median_ns": _median_metric(client_cpu),
        "server_cpu_median_ns": _median_metric(server_cpu),
        "tcp_connect_median_ns": _median_metric(tcp_connect),
        "total_wall_median_ns": _median_metric(total_wall),
        "unit": "ns",
    }
    server_stats = _stats.summarize_ns(server_durations)
    server_stats = {
        "n": server_stats["n"],
        "median_ns": server_stats["median_ns"],
        "p95_ns": server_stats["p95_ns"],
        "p99_ns": server_stats["p99_ns"],
        "min_ns": server_stats["min_ns"],
        "max_ns": server_stats["max_ns"],
        "mean_ns": server_stats["mean_ns"],
        "cpu_median_ns": _median_metric(server_cpu),
        "tcp_connect_median_ns": None,
        "unit": "ns",
    }

    known_scopes = [s for s in scopes if s in _schema.BYTES_SCOPES]
    if not known_scopes:
        scope_name = "unknown"
    elif len(known_scopes) != len(scopes) or len(set(known_scopes)) > 1:
        scope_name = "mixed"
    else:
        scope_name = known_scopes[0]
    bytes_block = {
        "handshake_wire_bytes_median": _median_metric(wire_vals),
        "clienthello_bytes_median": _median_metric(ch_vals),
        "handshake_message_bytes_median": _median_metric(msg_vals),
        "scope": scope_name,
        "wire_n": len(wire_vals),
        "message_n": len(msg_vals),
    }
    rss_trace = None
    if rss_client or rss_server:
        rss_trace = {"client": rss_client, "server": rss_server}
    return client_stats, server_stats, bytes_block, raw, {"client": rss_client, "server": rss_server}, rss_trace


def _tls_group_paths(ctx: _RunContext, sid: str, group: str) -> dict[str, Any]:
    dirs: list[pathlib.Path] = []
    for key in ("tls", "tls_memory"):
        info = (ctx.layout.get(key) or {}).get(sid, {}).get(group)
        if info:
            dirs.append(info["dir"])
    return {"dirs": dirs, "primary": dirs[0] if dirs else None}


def _find_role_file(directory: pathlib.Path | None, base_names: Sequence[str], role: str, suffix: str = ".jsonl") -> pathlib.Path | None:
    if directory is None or not directory.is_dir():
        return None
    for base in base_names:
        candidate = directory / f"{base}.{role}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def _find_probe_files(ctx: _RunContext, sid: str, group: str) -> dict[str, Any]:
    paths = _tls_group_paths(ctx, sid, group)
    for directory in paths["dirs"]:
        client = _find_role_file(directory, ("heap_probe", "memory"), "client")
        server = _find_role_file(directory, ("heap_probe", "memory"), "server")
        failure = None
        for name in ("heap_probe.failure.json", "memory.failure.json"):
            candidate = directory / name
            if candidate.is_file():
                failure = candidate
                break
        if client or server or failure:
            return {"dir": directory, "client": client, "server": server, "failure": failure}
    return {"dir": None, "client": None, "server": None, "failure": None}


def _find_longrun_files(ctx: _RunContext, sid: str, group: str) -> dict[str, Any]:
    paths = _tls_group_paths(ctx, sid, group)
    for directory in paths["dirs"]:
        if directory is None or not directory.is_dir():
            continue
        client = _find_role_file(directory, ("long_run", "longrun", "rss_trace", "rss"), "client")
        server = _find_role_file(directory, ("long_run", "longrun", "rss_trace", "rss"), "server")
        failure = None
        for name in ("long_run.failure.json", "longrun.failure.json"):
            candidate = directory / name
            if candidate.is_file():
                failure = candidate
                break
        if client is None or server is None:
            # Tolerant fallback: any role-named JSONL that is not timing/probe.
            for candidate in sorted(directory.glob("*.jsonl")):
                name = candidate.name
                if name.startswith(("timing.", "heap_probe.", "memory.")):
                    continue
                if client is None and "client" in name:
                    client = candidate
                if server is None and "server" in name:
                    server = candidate
        if client or server or failure:
            return {"dir": directory, "client": client, "server": server, "failure": failure}
    return {"dir": None, "client": None, "server": None, "failure": None}


def _extra_rtt_defaults() -> dict[str, Any]:
    return {
        "classification": None,
        "observed_rtts": None,
        "large_message_reason": None,
        "large_message_note": None,
        "extra_rtt": None,
    }


def _rtt_for_extra_rtt(ctx: _RunContext, sid: str) -> tuple[float | None, str]:
    """Measured mean RTT (ms) used for the extra-RTT classification."""
    info = ctx.rtt_info.get(sid) or {}
    actual = info.get("actual_rtt_ms") if isinstance(info.get("actual_rtt_ms"), Mapping) else {}
    mean = actual.get("mean_ms") if isinstance(actual, Mapping) else None
    if _is_num(mean) and mean > 0 and info.get("status") not in ("failed", "skipped"):
        return float(mean), "rtt_actual.mean_ms"
    # A configured delay is not evidence that it was achieved.
    return None, "unavailable"


def _apply_extra_rtt_classification(ctx: _RunContext, group: str, sid: str, block: dict[str, Any]) -> dict[str, Any]:
    """Apply the duration/RTT heuristic without inferring the cause of a delay.

    Rule (DESIGN_SPEC 5.4 / ``analysis.extra_rtt``): for scenarios whose
    measured mean RTT is at least ``min_measured_rtt_ms`` (default 5 ms),
    ``observed_rtts = median(client handshake duration) / measured mean RTT``.
    If ``observed_rtts > threshold_rtt_multiple`` (default 1.5), the handshake
    crossed the duration threshold: scenario status becomes
    ``large_message``, no finite ``S_*`` ratios are computed for that scenario,
    and observed_rtts / bytes / TCP segment counts / reason are retained.
    At 0 ms (measured RTT ~0.03 ms) the test is inapplicable.
    """
    cfg = ctx.extra_rtt_config or _extra_rtt_config(ctx)
    threshold = cfg["threshold_rtt_multiple"]
    minimum = cfg["min_measured_rtt_ms"]
    label = cfg["classification"] or "large_message"
    block.update(_extra_rtt_defaults())
    client = block.get("client") if isinstance(block.get("client"), Mapping) else None
    raw = block.get("raw") if isinstance(block.get("raw"), Mapping) else {}
    status = block.get("status")
    rtt_ms, rtt_source = _rtt_for_extra_rtt(ctx, sid)

    segs_in = _median_metric([v for v in (raw.get("tcp_segs_in") or []) if _is_num(v) and v >= 0])
    segs_out = _median_metric([v for v in (raw.get("tcp_segs_out") or []) if _is_num(v) and v >= 0])
    seg_totals = [
        a + b
        for a, b in zip(raw.get("tcp_segs_in") or [], raw.get("tcp_segs_out") or [])
        if _is_num(a) and _is_num(b) and a >= 0 and b >= 0
    ]
    segs_total = _median_metric(seg_totals)
    wires = _median_metric([v for v in (raw.get("handshake_wire_bytes") or []) if _is_num(v) and v >= 0])
    msgs = _median_metric([v for v in (raw.get("handshake_message_bytes") or []) if _is_num(v) and v >= 0])
    chs = _median_metric([v for v in (raw.get("clienthello_bytes") or []) if _is_num(v) and v >= 0])
    median_ns = client.get("median_ns") if isinstance(client, Mapping) else None
    base: dict[str, Any] = {
        "median_client_handshake_ns": median_ns,
        "median_client_handshake_ms": (float(median_ns) / 1_000_000.0) if _is_num(median_ns) else None,
        "handshake_wire_bytes_median": wires,
        "handshake_message_bytes_median": msgs,
        "clienthello_bytes_median": chs,
        "tcp_segs_in_median": segs_in,
        "tcp_segs_out_median": segs_out,
        "tcp_segs_total_median": segs_total,
        "n": client.get("n") if isinstance(client, Mapping) else None,
        "measured_rtt_ms": rtt_ms,
        "rtt_source": rtt_source,
        "threshold_rtt_multiple": threshold,
        "min_measured_rtt_ms": minimum,
        "classification": label,
    }

    def inapplicable(reason: str) -> dict[str, Any]:
        block["extra_rtt"] = {"applicable": False, "observed_rtts": None, "reason": reason, **base}
        block["classification"] = None
        block["observed_rtts"] = None
        block["large_message_reason"] = None
        block["large_message_note"] = None
        return block

    if status != "ok":
        return inapplicable(f"not classified: scenario status={status}")
    if not cfg["enabled"]:
        return inapplicable("extra-RTT classification disabled (analysis.extra_rtt.enabled=false)")
    if rtt_ms is None:
        return inapplicable("measured RTT unavailable; extra-RTT classification not applied")
    if rtt_ms < minimum:
        return inapplicable(f"not applicable: measured RTT {rtt_ms:.3f} ms < min_measured_rtt_ms {minimum:g} ms")
    if not _is_num(median_ns) or median_ns <= 0:
        return inapplicable("client handshake median unavailable; extra-RTT classification not applied")
    observed = float(median_ns) / (rtt_ms * 1_000_000.0)
    client_ms = float(median_ns) / 1_000_000.0
    extra: dict[str, Any] = {"applicable": True, "observed_rtts": observed, "reason": None, **base}
    if observed > threshold:
        reason = (
            f"extra RTT heuristic at {sid}: median client handshake {client_ms:.3f} ms / measured mean RTT "
            f"{rtt_ms:.3f} ms = {observed:.2f} RTTs > {threshold:g} threshold; handshake completed "
            "(TLS 1.3, no HRR, one key share). The timing ratio alone cannot establish a cause."
        )
        note = (
            f"large_message: observed_rtts={observed:.2f} > {threshold:g} at measured RTT {rtt_ms:.3f} ms; "
            "handshake completed, extra RTT heuristic triggered, no finite S_* computed"
        )
        extra["reason"] = reason
        block["status"] = label
        block["classification"] = label
        block["observed_rtts"] = observed
        block["large_message_reason"] = reason
        block["large_message_note"] = note
        block["extra_rtt"] = extra
        return block
    extra["reason"] = f"ok: observed_rtts={observed:.2f} <= {threshold:g} threshold at measured RTT {rtt_ms:.3f} ms"
    block["classification"] = "ok"
    block["observed_rtts"] = observed
    block["extra_rtt"] = extra
    return block


def _aggregate_tls_timing(ctx: _RunContext, group: str, sid: str) -> dict[str, Any]:
    paths = _tls_group_paths(ctx, sid, group)
    group_dir: pathlib.Path | None = paths["primary"]
    label = f"tls/{sid}/{group}"
    client_path = (group_dir / "timing.client.jsonl") if group_dir else None
    server_path = (group_dir / "timing.server.jsonl") if group_dir else None
    client_records = _load_records(ctx, client_path, f"{label}/timing.client.jsonl", benchmark="tls", group=group) if client_path else []
    server_records = _load_records(ctx, server_path, f"{label}/timing.server.jsonl", benchmark="tls", group=group) if server_path else []

    proc_client = _process_info(ctx, group_dir / "timing.client.process.json", f"{label}/timing.client.process.json") if group_dir else None
    proc_server = _process_info(ctx, group_dir / "timing.server.process.json", f"{label}/timing.server.process.json") if group_dir else None
    if group_dir is not None:
        if client_path and client_path.is_file() and proc_client is None:
            ctx.warn(f"{label}: timing.client.process.json missing/unreadable")
        if server_path and server_path.is_file() and proc_server is None:
            ctx.warn(f"{label}: timing.server.process.json missing/unreadable")

    failure_paths: list[pathlib.Path] = []
    if group_dir is not None:
        failure_paths.append(group_dir / "failure.json")
    scenario_failure = ctx.run_dir / "raw" / "tls" / sid / "failure.json"
    failure_paths.append(scenario_failure)
    failure_info = _read_failure_json(ctx, failure_paths, label)

    has_timing = bool((client_path and client_path.is_file()) or (server_path and server_path.is_file()))
    join = _join_attempts(ctx, client_records, server_records, group, label, require_duration=True, require_instrumented=False)
    valid = join["valid"]
    client_stats, server_stats, bytes_block, raw, rss_trace, rss_trace_clean = _build_tls_scenario_stats(ctx, valid)

    process_failed = _process_failed(proc_client) or _process_failed(proc_server)
    valid_n = len(valid)
    failure_reasons: list[str] = []
    fatal_failure = bool(failure_info and failure_info.get("fatal"))
    if fatal_failure and failure_info:
        failure_reasons.append(f"orchestrator failure: {failure_info.get('reason')}")
    if not has_timing:
        failure_reasons.append("no timing JSONL files found")
        fatal = True
    if valid_n == 0:
        err_summary = ", ".join(f"{k}={v}" for k, v in join["errors"].items() if k != "total" and v)
        failure_reasons.append(
            "no valid measured handshakes" + (f" (excluded: {err_summary})" if err_summary else "")
        )
    if process_failed and valid_n == 0:
        for role, proc in (("client", proc_client), ("server", proc_server)):
            if _process_failed(proc):
                msg = f"{role} timing process failed (status={proc.get('status')!r}, exit_code={proc.get('exit_code')!r})"
                if proc.get("error"):
                    msg += f": {proc['error']}"
                failure_reasons.append(msg)
    elif process_failed and valid_n > 0 and not fatal_failure:
        ctx.warn(f"{label}: a timing process exited non-zero/status=failed but {valid_n} valid handshake(s) are present; aggregating from records (see process details)")

    if fatal_failure or valid_n == 0 or not has_timing:
        status = "failed"
        failure_reason = "; ".join(_dedupe(failure_reasons)) or "no valid data"
    else:
        status = "ok"
        failure_reason = None
        # The baseline run must pass cleanly: any excluded/failed attempt or
        # process error in the baseline's own timing run invalidates the
        # denominator for this scenario (reported prominently, slowdowns null).
        if group == ctx.baseline_group:
            baseline_issue = join["errors"]["total"] > 0 or process_failed or failure_info is not None
            if baseline_issue:
                status = "failed"
                issue_bits: list[str] = []
                if join["errors"]["total"] > 0:
                    err_summary = ", ".join(f"{k}={v}" for k, v in join["errors"].items() if k != "total" and v)
                    issue_bits.append(f"{join['errors']['total']} excluded/failed attempt(s) ({err_summary})")
                if process_failed:
                    issue_bits.append("timing process reported failure/non-zero exit")
                if failure_info is not None:
                    issue_bits.append(f"failure.json: {failure_info.get('reason')}")
                failure_reason = "baseline run did not pass cleanly: " + "; ".join(issue_bits)

    source_files = {
        "client_timing": _rel(client_path, ctx.run_dir) if client_path and client_path.is_file() else None,
        "server_timing": _rel(server_path, ctx.run_dir) if server_path and server_path.is_file() else None,
        "client_process": _rel(group_dir / "timing.client.process.json", ctx.run_dir) if group_dir and (group_dir / "timing.client.process.json").is_file() else None,
        "server_process": _rel(group_dir / "timing.server.process.json", ctx.run_dir) if group_dir and (group_dir / "timing.server.process.json").is_file() else None,
    }

    block = {
        "status": status,
        "failure_reason": failure_reason,
        "client": client_stats,
        "server": server_stats,
        "bytes": bytes_block,
        "errors": join["errors"],
        "records": {
            "client": len(client_records),
            "server": len(server_records),
            "warmup": join["warmup"],
            "measured": valid_n,
        },
        "process": {"client": proc_client, "server": proc_server},
        "raw": raw,
        "rss_trace": rss_trace_clean,
        "source_files": source_files,
    }
    # Extra-RTT / large-message classification (never applies to failed or
    # skipped scenarios; at 0 ms RTT it is inapplicable).
    if status in ("ok", "failed"):
        _apply_extra_rtt_classification(ctx, group, sid, block)
        status = block["status"]

    # Failure entries for timing attempts / process / orchestrator failures.
    failures: list[dict[str, Any]] = []
    for item in join["failures"]:
        failures.append(
            {
                "group": group,
                "scenario": sid,
                "connection_index": item["connection_index"],
                "phase": item["phase"],
                "category": item["category"],
                "client_status": item["client_status"],
                "server_status": item["server_status"],
                "error": item["error"],
                "source": "timing",
            }
        )
    if failure_info is not None:
        failures.append(
            {
                "group": group,
                "scenario": sid,
                "connection_index": None,
                "phase": None,
                "category": "process" if failure_info.get("fatal") else "handshake_failure",
                "client_status": None,
                "server_status": None,
                "error": failure_info.get("reason"),
                "source": "failure.json",
            }
        )
    if process_failed and valid_n == 0 and failure_info is None:
        for role, proc in (("client", proc_client), ("server", proc_server)):
            if _process_failed(proc):
                failures.append(
                    {
                        "group": group,
                        "scenario": sid,
                        "connection_index": None,
                        "phase": None,
                        "category": "process",
                        "client_status": None,
                        "server_status": None,
                        "error": f"{role} timing process failed (status={proc.get('status')!r}, exit_code={proc.get('exit_code')!r})"
                        + (f": {proc.get('error')}" if proc.get("error") else ""),
                        "source": "timing",
                    }
                )
    if status == "failed" and not failures:
        failures.append(
            {
                "group": group,
                "scenario": sid,
                "connection_index": None,
                "phase": None,
                "category": "scenario",
                "client_status": None,
                "server_status": None,
                "error": failure_reason,
                "source": "analysis",
            }
        )
    block["_failures"] = failures
    return block


def _aggregate_tls_probe(ctx: _RunContext, group: str, sid: str, files: Mapping[str, Any]) -> dict[str, Any] | None:
    if not files or not (files.get("client") or files.get("server") or files.get("failure")):
        return None
    label = f"tls/{sid}/{group}/heap_probe"
    client_path = files.get("client")
    server_path = files.get("server")
    failure_path = files.get("failure")
    client_records = _load_records(ctx, client_path, f"{label}.client.jsonl", benchmark="tls", group=group) if client_path else []
    server_records = _load_records(ctx, server_path, f"{label}.server.jsonl", benchmark="tls", group=group) if server_path else []
    join = _join_attempts(ctx, client_records, server_records, group, label, require_duration=False, require_instrumented=True)
    valid = join["valid"]
    failure_info = _read_failure_json(ctx, [failure_path], label) if failure_path else None
    client_heap = _heap_entry(ctx, [c for _i, c, _s in valid], _rel(client_path, ctx.run_dir) if client_path else None)
    server_heap = _heap_entry(ctx, [s for _i, _c, s in valid], _rel(server_path, ctx.run_dir) if server_path else None)
    if not valid:
        client_heap["status"] = "no_data"
        server_heap["status"] = "no_data"
        ctx.warn(f"{label}: no valid measured probe pairs (excluded: {join['errors']})")

    proc_client = _process_info(ctx, files["dir"] / "heap_probe.client.process.json", f"{label}.client.process.json")
    if proc_client is None:
        proc_client = _process_info(ctx, files["dir"] / "memory.client.process.json", f"{label}.client.process.json")
    proc_server = _process_info(ctx, files["dir"] / "heap_probe.server.process.json", f"{label}.server.process.json")
    if proc_server is None:
        proc_server = _process_info(ctx, files["dir"] / "memory.server.process.json", f"{label}.server.process.json")

    failures: list[dict[str, Any]] = []
    for item in join["failures"]:
        failures.append(
            {
                "group": group,
                "scenario": sid,
                "connection_index": item["connection_index"],
                "phase": item["phase"],
                "category": item["category"],
                "client_status": item["client_status"],
                "server_status": item["server_status"],
                "error": item["error"],
                "source": "heap_probe",
            }
        )
    if failure_info is not None:
        failures.append(
            {
                "group": group,
                "scenario": sid,
                "connection_index": None,
                "phase": None,
                "category": "process",
                "client_status": None,
                "server_status": None,
                "error": failure_info.get("reason"),
                "source": "heap_probe_failure.json",
            }
        )
    probe_errors = dict(join["errors"]) if join["errors"] else {}
    error_messages: list[str] = []
    if failure_info is not None:
        error_messages.append(f"orchestrator failure: {failure_info.get('reason')}")
    if not valid and (client_path or server_path):
        error_messages.append("no valid measured probe pairs")
    if probe_errors.get("total") or _process_failed(proc_client) or _process_failed(proc_server):
        error_messages.append("incomplete heap probe, S_mem_heap unavailable")
    return {
        "scenario": sid,
        "heap_alloc_scope": HEAP_ALLOC_SCOPE_NOTE,
        "client": client_heap if valid else None,
        "server": server_heap if valid else None,
        "records": {
            "client": len(client_records),
            "server": len(server_records),
            "warmup": join["warmup"],
            "measured": len(valid),
        },
        "errors": probe_errors,
        "error_messages": _dedupe(error_messages),
        "failure": failure_info.get("reason") if failure_info else None,
        "process": {"client": proc_client, "server": proc_server},
        "source_files": {
            "client": _rel(client_path, ctx.run_dir) if client_path else None,
            "server": _rel(server_path, ctx.run_dir) if server_path else None,
        },
        "_failures": failures,
    }


def _trend_entry(points: Sequence[Any], source_file: str | None) -> dict[str, Any]:
    trend = _stats.rss_trend(points)
    # Retain the raw trace points (sorted) for recomputation and plotting.
    clean_points: list[list[Any]] = []
    for point in points:
        try:
            index, rss = point
        except (TypeError, ValueError):
            continue
        if _is_num(index) and _is_num(rss):
            clean_points.append([_num(index), _num(rss)])
    clean_points.sort(key=lambda item: item[0])
    trend["points"] = clean_points
    trend["source_file"] = source_file
    return trend


def _long_run_process(ctx: _RunContext, directory: pathlib.Path | None, role: str, label: str) -> dict[str, Any] | None:
    if directory is None:
        return None
    for base in ("long_run", "longrun"):
        path = directory / f"{base}.{role}.process.json"
        if path.is_file():
            proc = _process_info(ctx, path, f"{label}.{role}.process.json")
            if proc is not None:
                return proc
    for candidate in sorted(directory.glob(f"*{role}*.process.json")):
        if candidate.name.startswith(("timing.", "heap_probe.", "memory.")):
            continue
        proc = _process_info(ctx, candidate, f"{label}.{role}.process.json")
        if proc is not None:
            return proc
    return None


def _rss_process_block(proc: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(proc, Mapping):
        return None
    return {
        "baseline_kib": proc.get("rss_baseline_kib"),
        "peak_kib": proc.get("rss_peak_kib"),
        "end_kib": proc.get("rss_end_kib"),
        "delta_peak_kib": proc.get("rss_delta_peak_kib"),
        "delta_end_kib": proc.get("rss_delta_end_kib"),
        "valid": proc.get("rss_valid"),
        "source_file": proc.get("source_file"),
    }


def _aggregate_long_run(ctx: _RunContext, group: str, sid: str, files: Mapping[str, Any]) -> dict[str, Any] | None:
    if not files or not (files.get("client") or files.get("server") or files.get("failure")):
        return None
    directory: pathlib.Path | None = files.get("dir")
    label = f"tls/{sid}/{group}/long_run"
    client_path = files.get("client")
    server_path = files.get("server")
    failure_path = files.get("failure")
    client_records = _load_records(ctx, client_path, f"{label}.client.jsonl", benchmark="tls", group=group) if client_path else []
    server_records = _load_records(ctx, server_path, f"{label}.server.jsonl", benchmark="tls", group=group) if server_path else []
    failure_info = _read_failure_json(ctx, [failure_path], label) if failure_path else None

    def core_ok(rec: Mapping[str, Any] | None) -> bool:
        if rec is None:
            return False
        if not _rec_ok(rec):
            return False
        c_checks = rec.get("checks") if isinstance(rec.get("checks"), dict) else {}
        if _checks_failures(c_checks):
            return False
        if rec.get("hrr") is True or rec.get("session_reused") is True or rec.get("timing_instrumented") is True:
            return False
        for key in ("negotiated_group", "expected_group"):
            value = rec.get(key)
            if value is not None and not _group_names_equal(value, group):
                return False
        version = rec.get("tls_version")
        if version is not None and str(version) not in _schema.TLS_VALID_VERSIONS:
            return False
        for key in ("client_key_shares", "server_key_shares"):
            value = rec.get(key)
            if value is not None and _is_num(value) and value != 1:
                return False
        return True

    c_map: dict[int, Mapping[str, Any]] = {}
    s_map: dict[int, Mapping[str, Any]] = {}
    for records, target in ((client_records, c_map), (server_records, s_map)):
        for rec in records:
            idx = _connection_index(rec)
            if idx is None or idx in target:
                continue
            target[idx] = rec

    def is_measure(rec: Mapping[str, Any] | None) -> bool:
        return isinstance(rec, Mapping) and rec.get("phase") != "warmup"

    client_points: list[list[Any]] = []
    server_points: list[list[Any]] = []
    joined = bool(client_path and server_path and client_path.is_file() and server_path.is_file())
    if joined:
        for idx in sorted(set(c_map) | set(s_map)):
            c_rec = c_map.get(idx)
            s_rec = s_map.get(idx)
            if not (is_measure(c_rec) and is_measure(s_rec) and core_ok(c_rec) and core_ok(s_rec)):
                continue
            if isinstance(c_rec, Mapping) and _is_num(c_rec.get("rss_kib")) and c_rec.get("rss_kib") > 0:
                client_points.append([idx, _num(c_rec.get("rss_kib"))])
            if isinstance(s_rec, Mapping) and _is_num(s_rec.get("rss_kib")) and s_rec.get("rss_kib") > 0:
                server_points.append([idx, _num(s_rec.get("rss_kib"))])
    else:
        # Only one side present: use that side's own valid records; note it.
        ctx.warn(f"{label}: only one side of the RSS trace is present; trend uses that side without peer join")
        for side, records, points in (("client", client_records, client_points), ("server", server_records, server_points)):
            for rec in records:
                if not (is_measure(rec) and core_ok(rec)):
                    continue
                idx = _connection_index(rec)
                if idx is None or not _is_num(rec.get("rss_kib")) or rec.get("rss_kib") <= 0:
                    continue
                points.append([idx, _num(rec.get("rss_kib"))])
            points.sort(key=lambda item: item[0])

    proc_client = _long_run_process(ctx, directory, "client", label)
    proc_server = _long_run_process(ctx, directory, "server", label)
    client_entry = _trend_entry(client_points, _rel(client_path, ctx.run_dir) if client_path else None) if client_points else None
    server_entry = _trend_entry(server_points, _rel(server_path, ctx.run_dir) if server_path else None) if server_points else None
    failures: list[dict[str, Any]] = []
    if failure_info is not None:
        failures.append(
            {
                "group": group,
                "scenario": sid,
                "connection_index": None,
                "phase": None,
                "category": "process",
                "client_status": None,
                "server_status": None,
                "error": failure_info.get("reason"),
                "source": "long_run_failure.json",
            }
        )
    return {
        "scenario": sid,
        "source": "long_run",
        "joined": joined,
        "client": client_entry,
        "server": server_entry,
        "failure": failure_info.get("reason") if failure_info else None,
        "process": {"client": _rss_process_block(proc_client), "server": _rss_process_block(proc_server)},
        "source_files": {
            "client": _rel(client_path, ctx.run_dir) if client_path else None,
            "server": _rel(server_path, ctx.run_dir) if server_path else None,
        },
        "_failures": failures,
    }


def _rss_entry_from_process(proc: Mapping[str, Any] | None, origin: str) -> dict[str, Any] | None:
    if not isinstance(proc, Mapping):
        return None
    return {
        "rss_baseline_kib": proc.get("rss_baseline_kib"),
        "rss_peak_kib": proc.get("rss_peak_kib"),
        "rss_end_kib": proc.get("rss_end_kib"),
        "rss_delta_peak_kib": proc.get("rss_delta_peak_kib"),
        "rss_delta_end_kib": proc.get("rss_delta_end_kib"),
        "valid": proc.get("rss_valid"),
        "source": proc.get("rss_source"),
        "source_file": proc.get("source_file"),
        "origin": origin,
    }


def _build_tls_memory_section(
    ctx: _RunContext,
    group: str,
    sid: str,
    ginfo: Mapping[str, Any],
    probe: Mapping[str, Any] | None,
    longrun: Mapping[str, Any] | None,
) -> dict[str, Any]:
    scenarios = ginfo.get("scenarios") or {}
    probe_sid = probe.get("scenario") if probe else None
    longrun_sid = longrun.get("scenario") if longrun else None

    # Long-run fallback: timing-run RSS trace (rss_kib per connection).
    rss_trend: dict[str, Any] | None = None
    if longrun is not None:
        rss_trend = {
            "scenario": longrun["scenario"],
            "source": "long_run",
            "joined": longrun.get("joined"),
            "client": longrun.get("client"),
            "server": longrun.get("server"),
            "failure": longrun.get("failure"),
            "process": longrun.get("process"),
            "source_files": longrun.get("source_files"),
        }
    else:
        preferred = _config_memory_scenario(ctx, "long_run_scenario") or probe_sid or _schema.DEFAULT_BASELINE_GROUP
        candidates = [preferred] + [s for s in ctx.scenario_ids + list(scenarios) if s != preferred]
        for cand in candidates:
            block = scenarios.get(cand)
            if not isinstance(block, Mapping):
                continue
            trace = block.get("rss_trace") or {}
            if not trace or not (trace.get("client") or trace.get("server")):
                continue
            proc = block.get("process") or {}
            rss_trend = {
                "scenario": cand,
                "source": "timing_rss_trace",
                "joined": True,
                "client": _trend_entry(trace.get("client") or [], (block.get("source_files") or {}).get("client_timing")) if trace.get("client") else None,
                "server": _trend_entry(trace.get("server") or [], (block.get("source_files") or {}).get("server_timing")) if trace.get("server") else None,
                "process": {
                    "client": _rss_process_block(proc.get("client")),
                    "server": _rss_process_block(proc.get("server")),
                },
                "source_files": {
                    "client": (block.get("source_files") or {}).get("client_timing"),
                    "server": (block.get("source_files") or {}).get("server_timing"),
                },
            }
            break

    # Process RSS for the memory section: probe process preferred, else timing, else long-run.
    incomplete_probe = bool(probe and (probe.get("failure") or probe.get("error_messages")))
    probe_proc = {} if incomplete_probe else (probe or {}).get("process") or {}
    longrun_proc = (longrun or {}).get("process") or {}
    rss_scenario = probe_sid or longrun_sid or (ctx.scenario_ids[0] if ctx.scenario_ids else None)
    timing_block = scenarios.get(probe_sid) if probe_sid else None
    if timing_block is None and rss_scenario:
        timing_block = scenarios.get(rss_scenario)
    timing_proc = (timing_block or {}).get("process") or {}
    rss_entries: dict[str, Any] = {}
    for role in ("server", "client"):
        entry = None
        origin = None
        if isinstance(probe_proc.get(role), Mapping):
            entry = _rss_entry_from_process(probe_proc.get(role), "heap_probe_process")
            origin = "heap_probe_process"
        elif isinstance(timing_proc.get(role), Mapping):
            entry = _rss_entry_from_process(timing_proc.get(role), "timing_process")
            origin = "timing_process"
        elif isinstance(longrun_proc.get(role), Mapping):
            entry = _rss_entry_from_process(longrun_proc.get(role), "long_run_process")
            origin = "long_run_process"
        if entry is not None:
            entry["origin"] = origin
        rss_entries[role] = entry

    has_probe = bool(not incomplete_probe and probe and (probe.get("server") or probe.get("client")))
    has_rss = any(rss_entries.get(role) is not None for role in ("server", "client"))
    has_trend = bool(rss_trend and (rss_trend.get("server") or rss_trend.get("client")))
    pieces = [has_probe, has_rss, has_trend]
    if all(pieces):
        status = "ok"
    elif any(pieces):
        status = "partial"
    else:
        status = "missing"

    return {
        "scenario": rss_scenario,
        "status": status,
        "server": rss_entries.get("server"),
        "client": rss_entries.get("client"),
        "single_handshake": probe,
        "rss_trend": rss_trend,
    }


def _config_memory_scenario(ctx: _RunContext, key: str) -> str | None:
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    mem_cfg = tls_cfg.get("memory") if isinstance(tls_cfg.get("memory"), dict) else {}
    value = mem_cfg.get(key)
    if isinstance(value, str) and value:
        return value
    meta_mem = ctx.metadata.get("memory") if isinstance(ctx.metadata.get("memory"), dict) else {}
    meta_key = "heap_probe" if key == "heap_probe_scenario" else "long_run"
    entry = meta_mem.get(meta_key) if isinstance(meta_mem.get(meta_key), dict) else {}
    value = entry.get("scenario") if isinstance(entry, dict) else None
    if isinstance(value, str) and value:
        return value
    return None


def _build_tls_section(ctx: _RunContext) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_by_scenario = _raw_groups_by_scenario(ctx)
    raw_groups = _raw_groups(ctx)
    raw_group_set = set(raw_groups)
    sel = ctx.selection

    # ---- target groups (all inventory groups stay visible) --------------
    targets = _tls_target_groups(ctx)

    # Resolve metadata for every target (also used for KEM tls_groups).
    for group in targets:
        ctx.group_metas[group] = _resolve_group_meta(ctx, group)

    ext_info: dict[str, dict[str, Any]] = {}
    for group in targets:
        ext_info[group] = _group_external_info(ctx, group)

    # ---- scenario global status -----------------------------------------
    global_status: dict[str, tuple[str | None, str | None]] = {}
    for sid in ctx.scenario_ids:
        info = ctx.rtt_info.get(sid) or {}
        st = info.get("status")
        reason = info.get("reason")
        if st in ("ok", "skipped", "failed"):
            global_status[sid] = (st, reason)
        elif raw_by_scenario.get(sid):
            global_status[sid] = ("ok", None)
        else:
            global_status[sid] = (None, None)
        if st == "skipped" and raw_by_scenario.get(sid):
            ctx.warn(f"scenario {sid}: metadata marks scenario skipped but raw data exists; aggregating raw data")
        if info.get("required") and st == "skipped":
            ctx.warn(f"required RTT scenario {sid} was skipped: {reason or 'no reason recorded'}")

    # ---- aggregate per group/scenario -----------------------------------
    groups: dict[str, Any] = {}
    memory_tls: dict[str, Any] = {}
    group_failures: dict[str, list[dict[str, Any]]] = {}
    large_message_entries: list[dict[str, Any]] = []

    for group in targets:
        meta = ctx.group_metas[group]
        ext = ext_info[group]
        scenarios: dict[str, Any] = {}
        group_failure_list: list[dict[str, Any]] = []
        # group-level failure entry (from metadata/inventory/selection)
        if ext["status"] in ("failed", "unsupported", "skipped") and group not in raw_group_set:
            group_failure_list.append(
                {
                    "group": group,
                    "scenario": None,
                    "connection_index": None,
                    "phase": None,
                    "category": f"group_{ext['status']}",
                    "client_status": None,
                    "server_status": None,
                    "error": ext.get("reason") or ext.get("detail") or f"group status {ext['status']}",
                    "source": ext.get("source") or "metadata",
                }
            )

        for sid in ctx.scenario_ids:
            sid_groups = raw_by_scenario.get(sid, [])
            raw_any = bool(sid_groups)
            group_dir = None
            for key in ("tls", "tls_memory"):
                info = (ctx.layout.get(key) or {}).get(sid, {}).get(group)
                if info:
                    group_dir = info["dir"]
                    break
            has_raw_dir = group_dir is not None
            if has_raw_dir:
                block = _aggregate_tls_timing(ctx, group, sid)
                failures = block.pop("_failures", [])
                group_failure_list.extend(failures)
                scenarios[sid] = block
                continue

            # No raw files: resolve explicit status, never "missing".
            gstatus, greason = global_status.get(sid, (None, None))
            scen_ext = ext["scenarios"].get(sid)
            if scen_ext is not None:
                est = scen_ext["status"]
                detail = scen_ext.get("detail")
                reason = scen_ext.get("reason")
                source = scen_ext.get("source")
            elif ext["status"] in ("failed", "unsupported", "skipped"):
                est = ext["status"]
                detail = ext.get("detail")
                reason = ext.get("reason")
                source = ext.get("source")
            else:
                est, detail, reason = _group_selection_status(ctx, group, gstatus, greason, raw_any)
                source = "selection" if ctx.selection else "analysis"
            if est == "unsupported":
                scen_status = "skipped"
                fail_reason = reason or "group unsupported by this toolchain"
                if detail:
                    fail_reason = f"{fail_reason} (status={detail})"
            elif est == "failed":
                scen_status = "failed"
                fail_reason = reason or "no raw data produced"
                if detail and detail not in fail_reason:
                    fail_reason = f"{fail_reason} (status={detail})"
            else:
                scen_status = "skipped"
                fail_reason = reason or "not run"
                if detail and detail not in fail_reason:
                    fail_reason = f"{fail_reason} (status={detail})"
            if est == "unsupported":
                scen_status = "skipped"
            scenarios[sid] = {
                "status": scen_status,
                "failure_reason": fail_reason,
                "client": None,
                "server": None,
                "bytes": {
                    "handshake_wire_bytes_median": None,
                    "clienthello_bytes_median": None,
                    "handshake_message_bytes_median": None,
                    "scope": "unknown",
                    "wire_n": None,
                    "message_n": None,
                },
                "errors": None,
                "records": None,
                "process": {"client": None, "server": None},
                "raw": None,
                "rss_trace": None,
                "classification": None,
                "observed_rtts": None,
                "large_message_reason": None,
                "large_message_note": None,
                "extra_rtt": None,
                "source_files": {"client_timing": None, "server_timing": None, "client_process": None, "server_process": None},
            }
            group_failure_list.append(
                {
                    "group": group,
                    "scenario": sid,
                    "connection_index": None,
                    "phase": None,
                    "category": f"scenario_{scen_status}",
                    "client_status": None,
                    "server_status": None,
                    "error": fail_reason,
                    "source": source or "metadata",
                }
            )

        # ---- group status ------------------------------------------------
        statuses = [sc["status"] for sc in scenarios.values()]
        status: str
        status_detail: str | None = ext.get("detail")
        failure_reason: str | None = None
        large_message_scenarios = [sid for sid in ctx.scenario_ids if scenarios.get(sid, {}).get("status") == "large_message"]
        observed_rtts_map = {
            sid: scenarios[sid]["observed_rtts"]
            for sid in ctx.scenario_ids
            if scenarios.get(sid, {}).get("observed_rtts") is not None
        }
        large_message_reason: str | None = None
        large_message_info: dict[str, Any] | None = None
        if "failed" in statuses:
            status = "failed"
            failure_reason = "; ".join(_dedupe([sc["failure_reason"] for sc in scenarios.values() if sc["status"] == "failed" and sc["failure_reason"]])) or ext.get("reason")
        elif large_message_scenarios:
            status = "large_message"
            large_message_reason = "; ".join(
                _dedupe([scenarios[sid].get("large_message_reason") for sid in large_message_scenarios if scenarios[sid].get("large_message_reason")])
            )
            large_message_info = {
                "scenarios": large_message_scenarios,
                "observed_rtts": {sid: scenarios[sid].get("observed_rtts") for sid in large_message_scenarios},
                "reason": large_message_reason,
                "note": ctx.extra_rtt_config.get("note"),
            }
        elif "ok" in statuses:
            status = "ok"
        elif ext["status"] == "unsupported" or (statuses and all(s == "skipped" for s in statuses) and ext["status"] == "unsupported"):
            status = "unsupported"
            failure_reason = ext.get("reason") or "unsupported by this toolchain"
        elif statuses and all(s == "skipped" for s in statuses):
            if ext["status"] == "skipped":
                status = "skipped"
                failure_reason = ext.get("reason") or "skipped"
            elif ext["status"] == "unsupported":
                status = "unsupported"
                failure_reason = ext.get("reason") or "unsupported by this toolchain"
            else:
                status = "skipped"
                failure_reason = "; ".join(_dedupe([sc["failure_reason"] for sc in scenarios.values() if sc["failure_reason"]])) or "not run"
        else:
            status = "failed"
            failure_reason = ext.get("reason") or "failed"
        if status == "ok":
            failure_reason = None

        groups[group] = {
            "group": group,
            "algorithm": meta.get("algorithm"),
            "family": meta.get("family"),
            "category": meta.get("category"),
            "classical_component": meta.get("classical_component"),
            "security_bits": meta.get("security_bits"),
            "nist_level": meta.get("nist_level"),
            "status": status,
            "status_detail": status_detail if status != "ok" else None,
            "failure_reason": failure_reason,
            "classification": "large_message" if large_message_scenarios else None,
            "large_message": large_message_info,
            "large_message_reason": large_message_reason,
            "observed_rtts": observed_rtts_map,
            "scenarios": scenarios,
            "slowdowns": {},
        }
        for sid in large_message_scenarios:
            sc = scenarios[sid]
            extra = sc.get("extra_rtt") or {}
            large_message_entries.append(
                {
                    "group": group,
                    "algorithm": meta.get("algorithm"),
                    "family": meta.get("family"),
                    "category": meta.get("category"),
                    "scenario": sid,
                    "status": "large_message",
                    "classification": sc.get("classification") or "large_message",
                    "observed_rtts": sc.get("observed_rtts"),
                    "median_client_handshake_ns": extra.get("median_client_handshake_ns"),
                    "median_client_handshake_ms": extra.get("median_client_handshake_ms"),
                    "measured_rtt_ms": extra.get("measured_rtt_ms"),
                    "rtt_source": extra.get("rtt_source"),
                    "threshold_rtt_multiple": extra.get("threshold_rtt_multiple"),
                    "min_measured_rtt_ms": extra.get("min_measured_rtt_ms"),
                    "reason": sc.get("large_message_reason"),
                    "handshake_wire_bytes_median": extra.get("handshake_wire_bytes_median"),
                    "handshake_message_bytes_median": extra.get("handshake_message_bytes_median"),
                    "clienthello_bytes_median": extra.get("clienthello_bytes_median"),
                    "tcp_segs_in_median": extra.get("tcp_segs_in_median"),
                    "tcp_segs_out_median": extra.get("tcp_segs_out_median"),
                    "tcp_segs_total_median": extra.get("tcp_segs_total_median"),
                    "n": extra.get("n"),
                }
            )
        group_failures[group] = group_failure_list

        # ---- memory section for this group ------------------------------
        probe_sid_cfg = _config_memory_scenario(ctx, "heap_probe_scenario")
        longrun_sid_cfg = _config_memory_scenario(ctx, "long_run_scenario")
        probe_order = ([probe_sid_cfg] if probe_sid_cfg else []) + [s for s in ctx.scenario_ids if s != probe_sid_cfg]
        probe_files: dict[str, Any] | None = None
        probe_sid_found: str | None = None
        probe_result: dict[str, Any] | None = None
        for cand in probe_order:
            files = _find_probe_files(ctx, cand, group)
            if files.get("client") or files.get("server"):
                probe_files = files
                probe_sid_found = cand
                break
        if probe_files is not None and probe_sid_found is not None:
            probe_result = _aggregate_tls_probe(ctx, group, probe_sid_found, probe_files)
            if probe_result is not None:
                probe_failures = probe_result.pop("_failures", [])
                group_failure_list.extend(probe_failures)

        longrun_order = ([longrun_sid_cfg] if longrun_sid_cfg else []) + [s for s in ctx.scenario_ids if s != longrun_sid_cfg]
        longrun_result: dict[str, Any] | None = None
        for cand in longrun_order:
            files = _find_longrun_files(ctx, cand, group)
            if files.get("client") or files.get("server"):
                longrun_result = _aggregate_long_run(ctx, group, cand, files)
                if longrun_result is not None:
                    group_failure_list.extend(longrun_result.pop("_failures", []))
                break
            if files.get("failure"):
                longrun_result = _aggregate_long_run(ctx, group, cand, files)
                if longrun_result is not None:
                    group_failure_list.extend(longrun_result.pop("_failures", []))
                break

        memory_tls[group] = _build_tls_memory_section(ctx, group, sid, groups[group], probe_result, longrun_result)

    # ---- baseline block --------------------------------------------------
    baseline_scenarios: dict[str, Any] = {}
    base_info = groups.get(ctx.baseline_group)
    if base_info is not None:
        baseline_scenarios = copy.deepcopy(base_info["scenarios"])
    for sid in ctx.scenario_ids:
        if sid in baseline_scenarios:
            continue
        baseline_scenarios[sid] = {
            "status": "failed",
            "failure_reason": f"baseline group {ctx.baseline_group!r} not present in this run",
            "client": None,
            "server": None,
            "bytes": {
                "handshake_wire_bytes_median": None,
                "clienthello_bytes_median": None,
                "handshake_message_bytes_median": None,
                "scope": "unknown",
                "wire_n": None,
                "message_n": None,
            },
            "errors": None,
            "records": None,
            "process": {"client": None, "server": None},
            "raw": None,
            "rss_trace": None,
            "classification": None,
            "observed_rtts": None,
            "large_message_reason": None,
            "large_message_note": None,
            "extra_rtt": None,
            "source_files": {"client_timing": None, "server_timing": None, "client_process": None, "server_process": None},
        }
    baseline_scenarios = {sid: baseline_scenarios[sid] for sid in ctx.scenario_ids if sid in baseline_scenarios}

    # ---- slowdowns -------------------------------------------------------
    for group, ginfo in groups.items():
        for sid in ctx.scenario_ids:
            sl = _slowdown_for(ctx, group, ginfo, sid, ctx.baseline_group, base_info, memory_tls)
            ginfo["slowdowns"][sid] = sl

    # ---- baseline warnings ----------------------------------------------
    if base_info is None:
        ctx.warn(
            f"BASELINE FAILURE: baseline group {ctx.baseline_group!r} is missing from this run; all S_* slowdowns are not computed",
            front=True,
        )
    else:
        for sid in ctx.scenario_ids:
            bsc = base_info["scenarios"].get(sid) or {}
            if bsc.get("status") != "ok":
                gstatus_for = global_status.get(sid, (None, None))[0]
                if bsc.get("status") == "skipped" and gstatus_for == "skipped":
                    # Scenario itself was skipped (e.g. netem unavailable); this
                    # is not a baseline failure.  Slowdowns are null/not_computed.
                    continue
                detail = bsc.get("failure_reason") or "no valid data"
                ctx.warn(
                    f"BASELINE FAILURE: baseline group {ctx.baseline_group!r} is not valid for scenario {sid!r} "
                    f"(status={bsc.get('status')!r}: {detail}); all S_* slowdowns for this scenario are not computed",
                    front=True,
                )

    # ---- memory / memory-probe coverage warnings ------------------------
    tls_cfg = ctx.config.get("tls") if isinstance(ctx.config.get("tls"), dict) else {}
    mem_cfg = tls_cfg.get("memory") if isinstance(tls_cfg.get("memory"), dict) else {}
    if mem_cfg:
        attempted_groups: set[str] = set(raw_group_set)
        if isinstance(sel, dict) and isinstance(sel.get("benchmarked_groups"), list):
            attempted_groups |= {str(g) for g in sel["benchmarked_groups"]}
        if isinstance(sel, dict) and isinstance(sel.get("groups"), list) and not raw_group_set:
            attempted_groups |= {str(g) for g in sel["groups"]}
        meta_mem = ctx.metadata.get("memory") if isinstance(ctx.metadata.get("memory"), dict) else {}
        meta_heap = meta_mem.get("heap_probe") if isinstance(meta_mem.get("heap_probe"), dict) else {}
        meta_lr = meta_mem.get("long_run") if isinstance(meta_mem.get("long_run"), dict) else {}
        meta_probe_groups = [str(g) for g in meta_heap.get("groups") or [] if g] if isinstance(meta_heap.get("groups"), list) else []
        meta_lr_groups = [str(g) for g in meta_lr.get("groups") or [] if g] if isinstance(meta_lr.get("groups"), list) else []
        probe_groups_cfg = mem_cfg.get("heap_probe_groups")
        if isinstance(probe_groups_cfg, list) and probe_groups_cfg and probe_groups_cfg != ["all"]:
            probe_selected = {g for g in targets if g in probe_groups_cfg}
        elif meta_probe_groups:
            probe_selected = {g for g in targets if g in meta_probe_groups}
        else:
            probe_selected = {g for g in targets if isinstance(probe_groups_cfg, list) and ("all" in probe_groups_cfg or g in probe_groups_cfg)}
        probe_expected = [g for g in targets if g in probe_selected and g in attempted_groups]
        if probe_expected:
            missing_probe = [g for g in probe_expected if not (memory_tls.get(g, {}).get("single_handshake"))]
            if missing_probe:
                ctx.warn(f"heap probe data missing for {len(missing_probe)} group(s): {_short_list(missing_probe)}")
        lr_groups_cfg = mem_cfg.get("long_run_groups")
        if isinstance(lr_groups_cfg, list) and lr_groups_cfg:
            lr_selected = {g for g in targets if g in lr_groups_cfg}
        elif meta_lr_groups:
            lr_selected = {g for g in targets if g in meta_lr_groups}
        else:
            lr_selected = set()
        lr_expected = [g for g in targets if g in lr_selected and g in attempted_groups]
        if lr_expected:
            missing_lr = [g for g in lr_expected if not (memory_tls.get(g, {}).get("rss_trend"))]
            if missing_lr:
                ctx.warn(f"long-run RSS trace missing for {len(missing_lr)} group(s): {_short_list(missing_lr)}")

    # ---- failures list: group order, group-level entries first ----------
    failures_out: list[dict[str, Any]] = []
    for group in targets:
        failures_out.extend(group_failures.get(group, []))
        ctx.tls_failures.extend(group_failures.get(group, []))

    rtt = ctx.rtt_info
    if rtt and all((entry.get("source") == "not_recorded") for entry in rtt.values()):
        if any((sc or {}).get("status") == "ok" for g in groups.values() for sc in g["scenarios"].values()):
            ctx.warn("RTT actual measurements not recorded in metadata (scenarios[*].rtt_actual); actual RTT is unknown")

    tls_section = {
        "baseline_group": ctx.baseline_group,
        "baseline_groups": ctx.baseline_groups,
        "scenario_order": list(ctx.scenario_ids),
        "rtt": rtt,
        "tcp_nodelay": (ctx.config.get("tls") or {}).get("tcp_nodelay"),
        "extra_rtt": copy.deepcopy(ctx.extra_rtt_config),
        "large_message": large_message_entries,
        "baseline": baseline_scenarios,
        "groups": groups,
        "failures": failures_out,
    }
    return tls_section, memory_tls


def _short_list(items: Sequence[str], limit: int = 10) -> str:
    if len(items) <= limit:
        return ", ".join(items)
    return ", ".join(items[:limit]) + f", … (+{len(items) - limit} more)"


# ===========================================================================
# Slowdown computation
# ===========================================================================

def _server_cpu_ns(scenario: Mapping[str, Any] | None) -> Any:
    if not isinstance(scenario, Mapping):
        return None
    client = scenario.get("client")
    server = scenario.get("server")
    if isinstance(client, Mapping) and _is_num(client.get("server_cpu_median_ns")):
        return client.get("server_cpu_median_ns")
    if isinstance(server, Mapping) and _is_num(server.get("cpu_median_ns")):
        return server.get("cpu_median_ns")
    return None


def _rss_peak_for_scenario(
    ctx: _RunContext,
    groups: Mapping[str, Any],
    memory_tls: Mapping[str, Any],
    group: str,
    sid: str,
    role: str,
) -> tuple[Any, str | None, str | None]:
    """Return ``(peak_kib, origin, reason)`` for a group/scenario/role."""
    ginfo = groups.get(group) or {}
    scenario = (ginfo.get("scenarios") or {}).get(sid) or {}
    proc = ((scenario.get("process") or {}).get(role)) if isinstance(scenario.get("process"), Mapping) else None
    if isinstance(proc, Mapping):
        if proc.get("rss_valid") is True and _is_num(proc.get("rss_peak_kib")) and proc.get("rss_peak_kib") > 0:
            return proc.get("rss_peak_kib"), "timing_process", None
        if proc.get("rss_valid") is not True:
            reason = "rss.valid is not true" if proc.get("rss_valid") is False else "rss.valid missing"
            # fall through to memory probe only when same scenario
            mem_fallback_reason = reason
        else:
            mem_fallback_reason = "rss_peak_kib missing"
    else:
        mem_fallback_reason = f"no {role} timing process JSON"
    mem = memory_tls.get(group) or {}
    if mem.get("scenario") == sid:
        entry = mem.get(role)
        if isinstance(entry, Mapping) and entry.get("valid") is True and _is_num(entry.get("rss_peak_kib")) and entry.get("rss_peak_kib") > 0:
            return entry.get("rss_peak_kib"), "memory_process", None
    return None, None, mem_fallback_reason


def _heap_delta_for_scenario(
    memory_tls: Mapping[str, Any], group: str, sid: str, role: str
) -> tuple[Any, str | None]:
    mem = memory_tls.get(group) or {}
    single = mem.get("single_handshake")
    if not isinstance(single, Mapping):
        return None, "no heap probe data"
    probe_sid = single.get("scenario")
    if probe_sid != sid:
        return None, f"heap probe recorded at {probe_sid!r} only"
    # Retain the valid samples for diagnosis without turning a failed run
    # into a comparison against a complete baseline (or vice versa).
    if single.get("failure") or single.get("error_messages"):
        return None, "incomplete heap probe"
    entry = single.get(role)
    if not isinstance(entry, Mapping) or not entry.get("n"):
        return None, f"no valid {role} heap probe samples"
    value = entry.get("heap_peak_delta_bytes")
    if not _is_num(value):
        return None, f"{role} heap_peak_delta_bytes unavailable"
    return value, None


def _slowdown_for(
    ctx: _RunContext,
    group: str,
    ginfo: Mapping[str, Any],
    sid: str,
    baseline_group: str,
    base_ginfo: Mapping[str, Any] | None,
    memory_tls: Mapping[str, Any],
) -> dict[str, Any]:
    out: dict[str, Any] = {key: None for key in _schema.SLOWDOWN_KEYS}
    out.update({key: None for key in _schema.EXTRA_SLOWDOWN_KEYS})
    out["baseline_group"] = baseline_group
    out["bytes_scope"] = None
    out["status"] = "not_computed"
    out["note"] = None

    sc = (ginfo.get("scenarios") or {}).get(sid)
    bsc = ((base_ginfo or {}).get("scenarios") or {}).get(sid) if base_ginfo else None

    if base_ginfo is None:
        out["note"] = f"baseline group {baseline_group!r} not present in this run"
        return out
    if sc is None:
        out["note"] = "scenario block missing"
        return out
    if sc.get("status") == "large_message":
        # Handshake completed but crossed the configured timing threshold.
        # large_message/extra RTT — no finite S_* ratios are computed.
        out["status"] = "large_message"
        out["note"] = (
            sc.get("large_message_note")
            or sc.get("large_message_reason")
            or f"large_message: extra RTT heuristic triggered at {sid}; no finite S_* computed"
        )
        return out
    if sc.get("status") == "failed":
        out["status"] = "failed"
        reason = sc.get("failure_reason")
        out["note"] = "group scenario failed" + (f": {reason}" if reason else "")
        return out
    if sc.get("status") == "skipped":
        reason = sc.get("failure_reason")
        out["status"] = "not_computed"
        out["note"] = "scenario skipped" + (f": {reason}" if reason else "")
        return out
    if sc.get("status") != "ok":
        reason = sc.get("failure_reason")
        out["note"] = f"group scenario not valid (status={sc.get('status')})" + (f": {reason}" if reason else "")
        return out
    if bsc is None or bsc.get("status") != "ok":
        bstat = bsc.get("status") if bsc else "missing"
        breason = bsc.get("failure_reason") if bsc else None
        if bsc is not None and bstat == "large_message" and bsc.get("large_message_note"):
            breason = bsc.get("large_message_note")
        out["note"] = f"baseline group {baseline_group!r} invalid for scenario {sid} (status={bstat})" + (f": {breason}" if breason else "")
        return out

    notes: list[str] = []

    def ratio(metric: str, numerator: Any, denominator: Any) -> Any:
        if not _is_num(numerator) or not _is_num(denominator):
            notes.append(f"{metric}: missing input")
            return None
        if float(denominator) == 0.0:
            notes.append(f"{metric}: zero denominator")
            return None
        return _num(_stats.safe_ratio(numerator, denominator))

    def delta_ratio(metric: str, numerator: Any, denominator: Any) -> Any:
        if not _is_num(numerator) or not _is_num(denominator):
            notes.append(f"{metric}: missing input")
            return None
        if float(denominator) == 0.0:
            notes.append(f"{metric}: zero denominator")
            return None
        return _num(_stats.safe_delta_ratio(numerator, denominator))

    g_client = sc.get("client") or {}
    b_client = bsc.get("client") or {}

    t_group = g_client.get("median_ns")
    t_base = b_client.get("median_ns")
    out["S_time"] = ratio("S_time", t_group, t_base)
    out["S_time_delta"] = delta_ratio("S_time_delta", t_group, t_base)
    out["S_cpu_client"] = ratio("S_cpu_client", g_client.get("cpu_median_ns"), b_client.get("cpu_median_ns"))
    out["S_cpu_server"] = ratio("S_cpu_server", _server_cpu_ns(sc), _server_cpu_ns(bsc))

    # Bytes: scope-aware, never mix wire and handshake_messages.
    g_bytes = sc.get("bytes") or {}
    b_bytes = bsc.get("bytes") or {}
    g_scope = g_bytes.get("scope")
    b_scope = b_bytes.get("scope")
    if g_scope == b_scope and g_scope in ("wire", "handshake_messages"):
        key = "handshake_wire_bytes_median" if g_scope == "wire" else "handshake_message_bytes_median"
        s_bytes = ratio("S_bytes", g_bytes.get(key), b_bytes.get(key))
        out["S_bytes"] = s_bytes
        if s_bytes is not None:
            out["bytes_scope"] = g_scope
        elif not any(note.startswith("S_bytes:") for note in notes):
            notes.append(f"S_bytes: {g_scope} median unavailable")
    elif g_scope == b_scope and g_scope == "unknown":
        notes.append("S_bytes: no byte counts available")
    elif "mixed" in (g_scope, b_scope):
        notes.append(f"S_bytes: bytes scope mixed (group={g_scope}, baseline={b_scope}); never mixed")
    else:
        notes.append(f"S_bytes: bytes scope mismatch (group={g_scope}, baseline={b_scope}); never mixed")

    def pair_reason(group_reason: Any, base_reason: Any) -> str:
        if group_reason and base_reason and str(group_reason) == str(base_reason):
            return f"{group_reason} (group and baseline)"
        if group_reason and base_reason:
            return f"group: {group_reason}; baseline: {base_reason}"
        return str(group_reason or base_reason or "unavailable")

    # Process RSS peak ratios (server primary per spec; client reported too).
    g_srv_peak, g_srv_origin, g_srv_reason = _rss_peak_for_scenario(ctx, {group: ginfo, baseline_group: base_ginfo}, memory_tls, group, sid, "server")
    b_srv_peak, _b_srv_origin, b_srv_reason = _rss_peak_for_scenario(ctx, {group: ginfo, baseline_group: base_ginfo}, memory_tls, baseline_group, sid, "server")
    if g_srv_reason or b_srv_reason:
        notes.append(f"S_mem_peak_rss: server RSS unavailable: {pair_reason(g_srv_reason, b_srv_reason)}")
    else:
        out["S_mem_peak_rss_server"] = ratio("S_mem_peak_rss_server", g_srv_peak, b_srv_peak)
    out["S_mem_peak_rss"] = out["S_mem_peak_rss_server"]

    g_cli_peak, _g_cli_origin, g_cli_reason = _rss_peak_for_scenario(ctx, {group: ginfo, baseline_group: base_ginfo}, memory_tls, group, sid, "client")
    b_cli_peak, _b_cli_origin, b_cli_reason = _rss_peak_for_scenario(ctx, {group: ginfo, baseline_group: base_ginfo}, memory_tls, baseline_group, sid, "client")
    if g_cli_reason or b_cli_reason:
        if not ((g_srv_reason or b_srv_reason) and g_cli_reason == g_srv_reason and b_cli_reason == b_srv_reason):
            notes.append(f"S_mem_peak_rss_client: client RSS unavailable: {pair_reason(g_cli_reason, b_cli_reason)}")
    else:
        out["S_mem_peak_rss_client"] = ratio("S_mem_peak_rss_client", g_cli_peak, b_cli_peak)

    # Heap probe ratios (only for the scenario where the probe ran).
    g_heap, g_heap_reason = _heap_delta_for_scenario(memory_tls, group, sid, "server")
    b_heap, b_heap_reason = _heap_delta_for_scenario(memory_tls, baseline_group, sid, "server")
    if g_heap_reason or b_heap_reason:
        if "recorded at" in str(g_heap_reason or "") or "recorded at" in str(b_heap_reason or ""):
            probe_sid = (
                ((memory_tls.get(group) or {}).get("single_handshake") or {}).get("scenario")
                or ((memory_tls.get(baseline_group) or {}).get("single_handshake") or {}).get("scenario")
                or "rtt_0ms"
            )
            notes.append(f"S_mem_heap: heap probe recorded at {probe_sid!r} only; not applicable to {sid}")
        else:
            notes.append(f"S_mem_heap: {pair_reason(g_heap_reason, b_heap_reason)}")
    else:
        out["S_mem_heap_server"] = ratio("S_mem_heap", g_heap, b_heap)
    out["S_mem_heap"] = out["S_mem_heap_server"]

    g_heap_c, g_heap_c_reason = _heap_delta_for_scenario(memory_tls, group, sid, "client")
    b_heap_c, b_heap_c_reason = _heap_delta_for_scenario(memory_tls, baseline_group, sid, "client")
    if g_heap_c_reason or b_heap_c_reason:
        if not ((g_heap_reason or b_heap_reason) and g_heap_c_reason == g_heap_reason and b_heap_c_reason == b_heap_reason):
            notes.append(f"S_mem_heap_client: {pair_reason(g_heap_c_reason, b_heap_c_reason)}")
    else:
        out["S_mem_heap_client"] = ratio("S_mem_heap_client", g_heap_c, b_heap_c)

    # Status rule (lead-approved): the five core timing/CPU/bytes ratios
    # determine `ok`; RSS/heap memory ratios are optional extras that may be
    # null with an explanatory note (e.g. heap probe runs only at rtt_0ms).
    # `not_computed` is reserved for a missing/invalid core ratio; `failed`
    # is set above for failed groups/scenarios or invalid baselines.
    core_keys = _schema.SLOWDOWN_CORE_KEYS
    optional_keys = _schema.SLOWDOWN_OPTIONAL_KEYS
    core_missing = [key for key in core_keys if out.get(key) is None]
    optional_missing = [key for key in optional_keys if out.get(key) is None]
    optional_missing += [
        key
        for key in ("S_mem_peak_rss_client", "S_mem_heap_client")
        if out.get(key) is None
    ]
    all_notes = _dedupe([note for note in notes if note])
    if not core_missing:
        out["status"] = "ok"
        parts = []
        if group == baseline_group:
            parts.append("baseline reference (self-ratio)")
        if optional_missing:
            opt_notes = [
                note
                for note in all_notes
                if any(note.startswith(key + ":") for key in optional_keys + ("S_mem_peak_rss_client", "S_mem_heap_client"))
            ]
            if opt_notes:
                parts.extend(opt_notes)
            else:
                parts.append("optional memory ratios not computed: " + ", ".join(optional_missing))
        out["note"] = "; ".join(parts) if parts else None
    else:
        out["status"] = "not_computed"
        parts = ["not computed: " + ", ".join(core_missing)]
        if all_notes:
            parts.append("; ".join(all_notes))
        out["note"] = "; ".join(parts)
    return out


def _scenario_note(sc: Mapping[str, Any] | None) -> str:
    if not isinstance(sc, Mapping):
        return "missing"
    status = sc.get("status")
    if status == "ok":
        return "ok"
    return f"{status}: {sc.get('failure_reason') or ''}".strip(": ")


# ===========================================================================
# Perf
# ===========================================================================

def _parse_perf_log(path: pathlib.Path) -> dict[str, Any]:
    counts: dict[str, Any] = {"cycles": None, "instructions": None}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return counts
    import re

    for line in text.splitlines():
        match = re.match(r"^\s*([0-9][0-9,\.]*)\s+(cycles|instructions)\b", line)
        if match:
            raw = match.group(1).replace(",", "")
            try:
                value = int(float(raw))
            except ValueError:
                continue
            key = match.group(2)
            if counts.get(key) is None:
                counts[key] = value
        elif re.search(r"<not counted>|not supported", line, re.IGNORECASE):
            key = "cycles" if "cycles" in line else ("instructions" if "instructions" in line else None)
            if key:
                counts[key] = None
    if not counts["cycles"] and not counts["instructions"]:
        return {}
    return {k: v for k, v in counts.items() if v is not None}


def _build_perf(ctx: _RunContext) -> dict[str, Any]:
    perf = ctx.metadata.get("perf")
    if isinstance(perf, dict):
        out = copy.deepcopy(perf)
        out.setdefault("available", bool(out.get("counts")))
        if not isinstance(out.get("reason"), (str, type(None))):
            out["reason"] = str(out.get("reason"))
        return out
    counts: dict[str, Any] = {}
    logs: list[str] = []
    for alg, info in sorted((ctx.layout.get("kem") or {}).items()):
        log_path = pathlib.Path(info["dir"]) / "perf.log"
        if not log_path.is_file():
            continue
        logs.append(_rel(log_path, ctx.run_dir) or str(log_path))
        parsed = _parse_perf_log(log_path)
        if parsed:
            counts[alg] = parsed
    if counts:
        return {
            "available": True,
            "reason": None,
            "events": ["cycles", "instructions"],
            "counts": counts,
            "logs": logs,
            "source": "parsed raw/kem/*/perf.log",
        }
    if logs:
        return {
            "available": False,
            "reason": "perf.log files present but cycles/instructions could not be parsed",
            "events": ["cycles", "instructions"],
            "counts": {},
            "logs": logs,
            "source": "parsed raw/kem/*/perf.log",
        }
    return {
        "available": False,
        "reason": "perf not recorded in metadata and no perf.log present",
        "events": ["cycles", "instructions"],
        "counts": {},
        "logs": [],
        "source": "none",
    }


# ===========================================================================
# Summary assembly
# ===========================================================================

def _build_summary(ctx: _RunContext) -> dict[str, Any]:
    # Resolve group metadata up front so KEM tls_groups are complete.
    for group in _tls_target_groups(ctx):
        ctx.group_metas[group] = _resolve_group_meta(ctx, group)

    kem_section = _build_kem_section(ctx)
    tls_section, memory_tls = _build_tls_section(ctx)
    perf = _build_perf(ctx)

    # KEM memory-probe coverage warnings.
    kem_cfg = ctx.config.get("kem") if isinstance(ctx.config.get("kem"), dict) else {}
    mem_probe_cfg = kem_cfg.get("memory_probe") if isinstance(kem_cfg.get("memory_probe"), dict) else {}
    if mem_probe_cfg and mem_probe_cfg.get("enabled", True):
        missing_probe = []
        for alg, info in kem_section["algorithms"].items():
            if (
                info.get("status") == "ok"
                and info.get("raw_timing_source")
                and not info["memory"].get("probe", {}).get("present")
            ):
                missing_probe.append(alg)
        if missing_probe:
            ctx.warn(f"KEM memory probe data missing for {len(missing_probe)} algorithm(s): {_short_list(missing_probe)}")

    summary: dict[str, Any] = {
        "schema_version": _schema.SCHEMA_VERSION,
        "run_id": ctx.run_id,
        "profile": ctx.profile,
        "data_class": ctx.data_class,
        "formal_data": ctx.formal_data,
        "environment_class": ctx.environment_class,
        "generated_at_utc": ctx.generated_at,
        "toolchain": ctx.toolchain,
        "stats": {"quantile_method": _schema.QUANTILE_METHOD, "unit": "ns"},
        "analysis_policy": {
            "quantile_method": _schema.QUANTILE_METHOD,
            "baseline_group": ctx.baseline_group,
            "extra_rtt": copy.deepcopy(ctx.extra_rtt_config),
            "config_overlay": copy.deepcopy(ctx.analysis_overlay),
        },
        "kem": kem_section,
        "tls": tls_section,
        "memory": {"tls": memory_tls},
        "perf": perf,
        "warnings": _dedupe(ctx.warnings),
    }
    return summary


def _summary_counts(summary: Mapping[str, Any]) -> dict[str, Any]:
    """Small internal helper used by the CLI output and report/tests."""
    kem_algos = (summary.get("kem") or {}).get("algorithms") or {}
    tls_groups = (summary.get("tls") or {}).get("groups") or {}
    return {
        "kem_algorithms": len(kem_algos),
        "kem_ok": sum(1 for a in kem_algos.values() if a.get("status") == "ok"),
        "tls_groups": len(tls_groups),
        "tls_ok": sum(1 for g in tls_groups.values() if g.get("status") == "ok"),
        "warnings": len(summary.get("warnings") or []),
    }


# ===========================================================================
# Public API
# ===========================================================================

def analyze_run(
    run_dir: Any,
    config: Any = None,
    inventory: Any = None,
    metadata: Any = None,
    make_figures: bool = True,
    *,
    write: bool = True,
    config_dir: Any = None,
) -> dict[str, Any]:
    """Analyze a run directory and write summary/report/figures.

    Parameters
    ----------
    run_dir:
        Run directory containing ``raw/`` and optionally ``metadata.json`` /
        ``config.snapshot/``.
    config, inventory, metadata:
        Parsed dicts.  ``None`` means load from ``run_dir`` (config snapshot,
        algorithms snapshot, ``metadata.json``), with a repo-config fallback for
        ``bench.yaml`` only.
    make_figures:
        Generate matplotlib figures under ``run_dir/figures`` when available.
    write:
        When false, compute and return the summary without writing anything
        (figures are skipped).
    config_dir:
        Optional config directory used as a fallback for ``bench.yaml``.
    """
    ctx = _load_context(run_dir, config=config, inventory=inventory, metadata=metadata, config_dir=config_dir)
    summary = _build_summary(ctx)

    figure_results: list[dict[str, Any]] = []
    if write and make_figures:
        figures_dir = ctx.run_dir / "figures"
        try:
            figure_results = _plotting.make_figures(summary, ctx.run_dir, figures_dir, config=ctx.config)
        except Exception as exc:  # plotting must never break aggregation
            figure_results = [{"name": None, "path": None, "kind": "all", "status": "error", "reason": f"{type(exc).__name__}: {exc}"}]
            ctx.warn(f"figures: generation failed: {type(exc).__name__}: {exc}")
        for result in figure_results:
            if result.get("status") == "error":
                ctx.warn(f"figure {result.get('name') or result.get('kind')}: {result.get('reason')}")
            elif result.get("status") == "skipped" and result.get("reason"):
                ctx.warn(f"figure {result.get('name') or result.get('kind')} skipped: {result.get('reason')}")
        summary["figures"] = [
            {"name": r.get("name"), "path": r.get("path"), "kind": r.get("kind"), "status": r.get("status"), "reason": r.get("reason")}
            for r in figure_results
        ]
        summary["warnings"] = _dedupe(ctx.warnings)
    elif not write:
        figure_results = []

    if write:
        _write_outputs(ctx, summary, figure_results, figures_enabled=make_figures)
    return summary


def compute_summary(
    run_dir: Any,
    config: Any = None,
    inventory: Any = None,
    metadata: Any = None,
    config_dir: Any = None,
) -> dict[str, Any]:
    """Compute and return the summary dict without writing any files."""
    return analyze_run(
        run_dir,
        config=config,
        inventory=inventory,
        metadata=metadata,
        make_figures=False,
        write=False,
        config_dir=config_dir,
    )


def regenerate_report(run_dir: Any, make_figures: bool = True, *, config_dir: Any = None) -> dict[str, Any]:
    """Re-aggregate a run directory from its raw data and regenerate outputs."""
    return analyze_run(
        run_dir,
        config=None,
        inventory=None,
        metadata=None,
        make_figures=make_figures,
        write=True,
        config_dir=config_dir,
    )


def regenerate(run_dir: Any, make_figures: bool = True, *, config_dir: Any = None) -> dict[str, Any]:
    """Alias for :func:`regenerate_report`."""
    return regenerate_report(run_dir, make_figures=make_figures, config_dir=config_dir)


# Alias requested by orchestration for consistency with ``analyze --run-dir``.
analyze_run_dir = analyze_run


def _write_outputs(ctx: _RunContext, summary: dict[str, Any], figure_results: Sequence[Mapping[str, Any]], *, figures_enabled: bool) -> None:
    run_dir = ctx.run_dir
    _schema.atomic_write_json(run_dir / "summary.json", summary)
    _schema.atomic_write_csv(run_dir / "summary.csv", _schema.SUMMARY_CSV_COLUMNS, _schema.summary_csv_rows(summary))
    _schema.atomic_write_csv(run_dir / "slowdowns.csv", _schema.SLOWDOWNS_CSV_COLUMNS, _schema.slowdowns_csv_rows(summary))
    report_text = _report.build_report(
        summary,
        run_dir=run_dir,
        metadata=ctx.metadata,
        figures=list(figure_results),
        figures_enabled=figures_enabled,
        config=ctx.config,
        metadata_source=ctx.metadata_source,
        config_source=ctx.config_source,
        inventory_source=ctx.inventory_source,
    )
    _schema.atomic_write_text(run_dir / "report.md", report_text)


# ===========================================================================
# CLI
# ===========================================================================

def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m pqbench.analysis",
        description="Re-aggregate a PQ KEM/TLS benchmark run directory (raw JSONL -> summary/report/figures).",
    )
    parser.add_argument("--run-dir", required=True, help="Run directory containing raw/ and metadata.json")
    parser.add_argument("--no-figures", action="store_true", help="Skip matplotlib figure generation")
    parser.add_argument("--config-dir", default=None, help="Fallback config directory (default: repo config/)")
    parser.add_argument("--quiet", action="store_true", help="Only print errors")
    args = parser.parse_args(argv)
    run_dir = pathlib.Path(args.run_dir)
    if not run_dir.exists() or not run_dir.is_dir():
        print(f"error: run directory not found or not a directory: {run_dir}", file=sys.stderr)
        return 2
    try:
        summary = regenerate_report(run_dir, make_figures=not args.no_figures, config_dir=args.config_dir)
    except (FileNotFoundError, NotADirectoryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - surface unexpected failures clearly
        print(f"error: analysis failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if not args.quiet:
        counts = _summary_counts(summary)
        print(f"analyzed run {summary.get('run_id')} ({summary.get('profile')}, data_class={summary.get('data_class')})")
        print(
            f"  KEM: {counts['kem_ok']}/{counts['kem_algorithms']} ok; "
            f"TLS: {counts['tls_ok']}/{counts['tls_groups']} ok; warnings: {counts['warnings']}"
        )
        for name in ("summary.json", "summary.csv", "slowdowns.csv", "report.md"):
            print(f"  wrote {run_dir / name}")
        figures = summary.get("figures") or []
        generated = [f for f in figures if f.get("status") == "ok"]
        if generated:
            print(f"  wrote {len(generated)} figure(s) to {run_dir / 'figures'}")
        elif args.no_figures:
            print("  figures skipped (--no-figures)")
        else:
            print("  figures: none generated")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())


__all__ = [
    "analyze_run",
    "analyze_run_dir",
    "compute_summary",
    "regenerate_report",
    "regenerate",
    "main",
]
