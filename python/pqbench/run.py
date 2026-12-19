"""Run-directory management and top-level command implementations.

Commands: discover, kem, tls, run, analyze, validate, profiles, groups,
algorithms, version.  The CLI module only parses arguments and dispatches here.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import traceback
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from . import SCHEMA_VERSION, __version__
from .analyze_bridge import analysis_available, regenerate, run_analysis
from .certs import generate_certs
from .config import ConfigContext, scenario_required
from .discovery import _extract_json, _list_cmd, discover, discover_exit_code
from .env import (
    check_affinity,
    check_toolchain,
    classify_environment,
    ensure_linux_runtime,
    missing_binaries,
    require_binaries,
    resolve_data_class,
    runtime_summary,
)
from .errors import ExitCode, PqbenchError
from .inventory import (
    build_inventory,
    get_group,
    inventory_groups,
    inventory_kems,
    inventory_path,
    inventory_stale,
    load_inventory,
    render_algorithms_md,
    save_inventory,
)
from .kem_runner import run_kem
from .manifest import build_manifest
from .metadata import build_metadata, write_metadata
from .tls_runner import run_tls
from .util import (
    atomic_write_json,
    atomic_write_text,
    compact_utc,
    format_table,
    iso_utc,
    parse_csv_list,
    run_capture,
    utc_now,
)

RUN_ARTIFACTS = [
    "raw",
    "logs",
    "certs",
    "config.snapshot",
    "figures",
    "metadata.json",
    "manifest.json",
    "summary.json",
    "summary.csv",
    "slowdowns.csv",
    "report.md",
    "analysis_error.log",
]


def _resolve_output_dir(value: Any) -> Path:
    p = Path(str(value)).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve()


def _short_profile_tag(profile: str) -> str:
    tag = str(profile).replace("__", "-")
    tag = "".join(ch if (ch.isalnum() or ch in "._-") else "-" for ch in tag)
    tag = tag.strip("-.")
    return tag[:36] or "profile"


def _clear_run_dir(run_dir: Path) -> None:
    for name in RUN_ARTIFACTS:
        p = run_dir / name
        try:
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()
        except OSError as exc:
            raise PqbenchError(f"cannot clear existing run artifact {p}: {exc}", ExitCode.ENV) from exc


def create_run_dir(
    ctx: ConfigContext,
    *,
    output_dir: Optional[str] = None,
    force: bool = False,
    data_class: str = "development-validation",
    environment_class: str = "unknown",
    command: str = "run",
) -> dict:
    """Create (or reuse with --force) a run directory; returns metadata."""
    if output_dir:
        run_dir = _resolve_output_dir(output_dir)
        for forbidden in (ctx.repo_root, ctx.config_dir, ctx.path("results_dir")):
            if run_dir == forbidden:
                raise PqbenchError(
                    f"refusing to use {run_dir} as a run directory",
                    ExitCode.USAGE,
                    hint="pass --output-dir pointing at a dedicated run directory",
                )
        existed_nonempty = run_dir.exists() and any(run_dir.iterdir())
        if existed_nonempty and not force:
            raise PqbenchError(
                f"run directory already exists and is not empty: {run_dir}",
                ExitCode.USAGE,
                hint="choose a new --output-dir or pass --force to replace the previous run artifacts",
            )
        if existed_nonempty and force:
            _clear_run_dir(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        run_id = run_dir.name
        created = not existed_nonempty
        return {
            "run_dir": run_dir,
            "run_id": run_id,
            "created": created,
            "reused": existed_nonempty,
            "force": bool(force and existed_nonempty),
            "explicit_output_dir": True,
        }

    results_dir = ctx.path("results_dir")
    results_dir.mkdir(parents=True, exist_ok=True)
    suffix = "formal" if data_class == "formal" else "validation"
    base = f"{compact_utc()}-{environment_class}-{suffix}"
    default_profile = ctx.toolchains.get("default_profile")
    if ctx.profile_name != default_profile:
        base += "-" + _short_profile_tag(ctx.profile_name)
    run_id = base
    run_dir = results_dir / run_id
    n = 2
    while run_dir.exists() and any(run_dir.iterdir()):
        run_id = f"{base}-{n}"
        run_dir = results_dir / run_id
        n += 1
    run_dir.mkdir(parents=True, exist_ok=True)
    return {
        "run_dir": run_dir,
        "run_id": run_id,
        "created": True,
        "reused": False,
        "force": False,
        "explicit_output_dir": False,
    }


def snapshot_configs(
    ctx: ConfigContext,
    run_dir: Path,
    *,
    inventory: Optional[Mapping[str, Any]] = None,
    inventory_source: Optional[str] = None,
) -> dict:
    """Copy config files verbatim into ``run_dir/config.snapshot/``."""
    snap = Path(run_dir) / "config.snapshot"
    snap.mkdir(parents=True, exist_ok=True)
    copied: dict[str, Any] = {}
    pairs = [
        ("toolchains.yaml", ctx.path("toolchains_config")),
        ("bench.yaml", ctx.path("bench_config")),
        ("algorithms.overrides.yaml", ctx.path("overrides_config")),
    ]
    for name, src in pairs:
        if src.is_file():
            shutil.copyfile(src, snap / name)
            copied[name] = {"source": str(src), "sha256": _sha(src)}
    if ctx.overrides_local_path is not None and ctx.overrides_local_path.is_file():
        shutil.copyfile(ctx.overrides_local_path, snap / "algorithms.overrides.local.yaml")
        copied["algorithms.overrides.local.yaml"] = {"source": str(ctx.overrides_local_path), "sha256": _sha(ctx.overrides_local_path)}
    inv_src = Path(inventory_source) if inventory_source else (ctx.config_dir / "algorithms.yaml")
    inv_out = snap / "algorithms.yaml"
    if inv_src.is_file():
        shutil.copyfile(inv_src, inv_out)
        copied["algorithms.yaml"] = {"source": str(inv_src), "sha256": _sha(inv_src)}
    elif inventory is not None:
        clean = {k: v for k, v in inventory.items() if not str(k).startswith("_")}
        from .util import atomic_write_yaml

        atomic_write_yaml(inv_out, clean)
        copied["algorithms.yaml"] = {"source": "in-memory inventory", "sha256": _sha(inv_out)}
    return copied


def _sha(path: Path) -> Optional[str]:
    from .util import sha256_file

    return sha256_file(path)


def _dedupe(items: Sequence[Any]) -> list[Any]:
    out: list[Any] = []
    seen: set[str] = set()
    for item in items:
        key = json.dumps(item, sort_keys=True, default=str) if not isinstance(item, str) else item
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _write_and_analyze(
    ctx: ConfigContext,
    logger,
    run_dir: Path,
    metadata: dict,
    *,
    inventory: Optional[Mapping[str, Any]],
    make_figures: bool = True,
    analyze: bool = True,
) -> dict:
    """Write metadata and a preliminary manifest, then run aggregation."""
    run_dir = Path(run_dir)
    write_metadata(run_dir, metadata)
    build_manifest(
        ctx,
        run_dir,
        run_id=metadata.get("run_id"),
        extra_meta={
            "data_class": metadata.get("data_class"),
            "formal_data": metadata.get("formal_data"),
            "environment_class": metadata.get("environment_class"),
        },
    )
    result: dict[str, Any] = {"analysis_summary": None, "analysis_error": None, "analysis_skipped": False}
    raw_dir = run_dir / "raw"
    has_raw = raw_dir.is_dir() and any(p.is_file() for p in raw_dir.rglob("*"))
    if not analyze:
        result["analysis_skipped"] = True
    elif not has_raw:
        logger.info("no raw benchmark files produced; skipping aggregation/report generation")
        result["analysis_skipped"] = True
    elif not analysis_available():
        msg = "aggregation/reporting module pqbench.analysis is unavailable; raw data preserved"
        logger.warn(msg)
        result["analysis_error"] = msg
        metadata.setdefault("warnings", []).append(msg)
        write_metadata(run_dir, metadata)
    else:
        try:
            summary = run_analysis(
                run_dir,
                make_figures=make_figures,
                config=ctx.bench,
                inventory=inventory,
                metadata=metadata,
            )
            result["analysis_summary"] = summary
            logger.info("aggregation/report generation complete")
        except PqbenchError as exc:
            msg = f"aggregation/report generation failed: {exc.message}"
            logger.error(msg)
            if exc.detail:
                logger.error(str(exc.detail))
            result["analysis_error"] = msg
            try:
                atomic_write_text(
                    run_dir / "logs" / "analyze_error.log",
                    f"{iso_utc()} {msg}\n{exc.detail or ''}\n{traceback.format_exc()}\n",
                )
            except OSError:
                pass
            metadata.setdefault("warnings", []).append(msg)
            write_metadata(run_dir, metadata)
        except Exception as exc:  # defensive: never lose raw data on reporter bug
            msg = f"aggregation/report generation raised unexpectedly: {type(exc).__name__}: {exc}"
            logger.error(msg)
            result["analysis_error"] = msg
            try:
                atomic_write_text(run_dir / "logs" / "analyze_error.log", f"{iso_utc()} {msg}\n{traceback.format_exc()}\n")
            except OSError:
                pass
            metadata.setdefault("warnings", []).append(msg)
            write_metadata(run_dir, metadata)
    return result


def _finish_run(ctx, logger, run_dir, metadata, analysis, command, exit_code):
    """Seal the manifest only after the last write to logs/run.log."""
    # Re-analysis refreshes the manifest. Keep the original command result
    # with the measurements so regenerating a report cannot erase a failure.
    metadata["run_exit_code"] = int(exit_code)
    write_metadata(run_dir, metadata)
    logger.info(f"{command} run finished: exit {exit_code}")
    logger.close()
    build_manifest(
        ctx,
        run_dir,
        run_id=metadata.get("run_id"),
        extra_meta={
            "data_class": metadata.get("data_class"),
            "formal_data": metadata.get("formal_data"),
            "environment_class": metadata.get("environment_class"),
            "analysis_error": analysis["analysis_error"],
        },
    )


def _emit_json_or_text(args, payload: dict, text: str) -> None:
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(text)


def _default_perf(reason: str) -> dict:
    return {
        "available": False,
        "reason": reason,
        "events": [],
        "counts": {},
        "logs": [],
    }


def _safe_affinity(ctx: ConfigContext) -> dict:
    try:
        return check_affinity(ctx, strict_affinity=False)
    except PqbenchError:
        return {"enabled": False, "pinned": False, "warnings": ["affinity check failed"]}


# ===========================================================================
# discover
# ===========================================================================


def cmd_discover(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env = classify_environment()
    ensure_linux_runtime(env, ctx, "discover")
    want_kem = None
    want_tls = None
    if getattr(args, "smoke_kem", False):
        want_kem = True
    if getattr(args, "smoke_tls", False):
        want_tls = True
    smoke = not getattr(args, "no_smoke", False)
    if smoke and want_kem is False and want_tls is False:
        smoke = False
    result = discover(
        ctx,
        logger,
        smoke=smoke,
        smoke_kem=want_kem,
        smoke_tls=want_tls,
        output=getattr(args, "output", None),
        report=getattr(args, "report", None),
        log_dir=getattr(args, "log_dir", None),
        run_id=f"discover-{compact_utc()}",
        env_info=env,
        strict=bool(getattr(args, "strict", False)),
    )
    counts = result["counts"]
    c = result["inventory"]["counts"]
    rows = [
        ("liboqs KEMs discovered", c.get("kems_discovered")),
        ("KEMs exposed as TLS groups", c.get("kems_tls_exposed")),
        ("KEMs not exposed as TLS groups", c.get("kems_tls_not_exposed")),
        ("TLS groups total (incl. baselines)", c.get("tls_groups_total")),
        ("  pure PQ / hybrid / baseline", f"{c.get('tls_pure_pq')} / {c.get('tls_hybrid')} / {c.get('tls_baseline')}"),
        ("TLS groups benchmarked", c.get("tls_groups_benchmarked")),
        ("KEM smoke ok / failed / not run", f"{c.get('kems_smoke_ok')} / {c.get('kems_smoke_failed')} / {c.get('kems_smoke_not_tested')}"),
        ("TLS smoke ok / failed / not run", f"{c.get('tls_smoke_ok')} / {c.get('tls_smoke_failed')} / {c.get('tls_smoke_not_tested')}"),
        ("Inventory", result["inventory_path"]),
        ("Report", result["report_path"]),
        ("Raw discovery logs", result["logs_dir"]),
        ("Environment class", result["environment_class"]),
    ]
    if result["baseline_failed"]:
        rows.append(("Baseline failures", ", ".join(str(b.get("group")) for b in result["baseline_failed"])))
    text = format_table(["Item", "Value"], rows)
    payload = {
        "command": "discover",
        "exit_code": int(result["exit_code"]),
        "inventory_path": result["inventory_path"],
        "report_path": result["report_path"],
        "logs_dir": result["logs_dir"],
        "environment_class": result["environment_class"],
        "counts": c,
        "baseline_failed": result["baseline_failed"],
        "failed_kems": result["failed_kems"],
        "failed_groups": result["failed_groups"],
        "warnings": result["warnings"],
        "duration_s": result["duration_s"],
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(text)
        if result["failed_kems"]:
            print("\nKEM smoke failures:")
            for item in result["failed_kems"]:
                print(f"  - {item.get('name')}: {item.get('reason')}")
        if result["failed_groups"]:
            print("\nTLS smoke failures:")
            for item in result["failed_groups"]:
                print(f"  - {item.get('group')} [{item.get('status')}]: {item.get('reason')}")
        if result["warnings"]:
            print("\nWarnings:")
            for w in result["warnings"]:
                print(f"  - {w}")
    return int(discover_exit_code(result, strict=bool(getattr(args, "strict", False))))


# ===========================================================================
# inventory-backed listing commands
# ===========================================================================


def _ensure_inventory_auto(
    ctx: ConfigContext,
    logger,
    *,
    refresh: bool = False,
    smoke: bool = False,
    env_info: Optional[Mapping[str, Any]] = None,
    allow_kem_only: bool = False,
) -> dict:
    """Return inventory, refreshing via discovery when requested/missing/stale."""
    inv_path = inventory_path(ctx)
    stale, reasons = inventory_stale(ctx)
    need_refresh = refresh or not inv_path.is_file()
    if not need_refresh and stale:
        logger.info("inventory is stale (" + "; ".join(reasons) + "); using existing inventory (pass --refresh to rebuild)")
    if not need_refresh:
        inv = load_inventory(ctx, required=True, error_code=ExitCode.ENV)
        return inv
    env = dict(env_info) if env_info is not None else classify_environment()
    ensure_linux_runtime(env, ctx, "discover")
    # If only kem_bench is available and the caller can live with KEM-only data,
    # build the KEM side without tls_bench (used by `pqbench kem`).
    if allow_kem_only and (not ctx.path("tls_bench").is_file()) and ctx.path("kem_bench").is_file():
        logger.warn("tls_bench is unavailable; building a KEM-only inventory (TLS groups will be empty)")
        require_binaries(ctx, need_kem=True, need_tls=False, need_provider=False, what="KEM-only discovery")
        res = run_capture([str(ctx.path("kem_bench")), "--list"], env=ctx.child_env(), timeout=60)
        if res.get("exit_code") != 0:
            raise PqbenchError(
                "kem_bench --list failed while building KEM-only inventory",
                ExitCode.ENV,
                detail=(res.get("stderr") or res.get("stdout") or "")[:600],
            )
        try:
            kem_parsed = _extract_json(res.get("stdout") or "")
        except ValueError as exc:
            raise PqbenchError(f"kem_bench --list did not print valid JSON: {exc}", ExitCode.ENV) from exc
        inv = build_inventory(
            ctx,
            kem_list=kem_parsed,
            tls_list=[],
            discovery_meta={
                "environment_class": env.get("environment_class"),
                "logs_dir": None,
                "sources": {"kem_list": {"exit_code": 0, "count": len(kem_parsed) if isinstance(kem_parsed, list) else 0}},
                "tool_versions": {},
                "warnings": ["KEM-only inventory: tls_bench was unavailable; TLS groups not discovered"],
                "smoke": {"kems": False, "groups": False},
                "baseline_groups": [str(g) for g in (ctx.bench_section("tls", "baseline_groups", default=[]) or [])],
                "failed_kems": [],
                "failed_groups": [],
                "baseline_failed": [],
            },
            warnings=["KEM-only inventory: TLS groups not discovered (tls_bench unavailable)"],
        )
        inv["discovery"]["generated_at_utc"] = iso_utc()
        save_inventory(inv, inv_path)
        atomic_write_text(ctx.repo_root / "docs" / "ALGORITHMS.md", render_algorithms_md(inv))
        return inv
    result = discover(
        ctx,
        logger,
        smoke=smoke,
        output=None,
        report=None,
        run_id=f"discover-{compact_utc()}",
        env_info=env,
    )
    return result["inventory"]


def cmd_groups(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env = classify_environment()
    if getattr(args, "refresh", False) and env.get("environment_class") == "windows-dev":
        ensure_linux_runtime(env, ctx, "discover")
    inv = _ensure_inventory_auto(
        ctx,
        logger,
        refresh=bool(getattr(args, "refresh", False)),
        smoke=bool(getattr(args, "refresh", False)) and not bool(getattr(args, "no_smoke", False)),
        env_info=env,
    )
    groups = inventory_groups(inv)
    stale, reasons = inventory_stale(ctx)
    rows = []
    for g in groups:
        smoke = g.get("smoke") or {}
        rows.append(
            (
                g.get("group"),
                g.get("algorithm"),
                g.get("family"),
                g.get("category"),
                g.get("classical_component") or "-",
                g.get("security_bits"),
                "yes" if g.get("baseline") else "no",
                "yes" if g.get("benchmark") else "no",
                smoke.get("status") or "not_tested",
                (smoke.get("reason") or g.get("failure_reason") or "")[:60],
            )
        )
    text = format_table(
        ["Group", "Algorithm", "Family", "Category", "Classical", "Bits", "Baseline", "Benchmark", "Smoke", "Note"],
        rows,
    )
    payload = {
        "command": "groups",
        "inventory_path": inv.get("_path"),
        "generated_at_utc": inv.get("generated_at_utc"),
        "profile": inv.get("profile"),
        "stale": stale,
        "stale_reasons": reasons,
        "counts": inv.get("counts"),
        "groups": groups,
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(text)
        print(
            f"\n{len(groups)} TLS groups from {inv.get('_path')} "
            f"(generated {inv.get('generated_at_utc')}; profile {inv.get('profile')})"
        )
    return 0


def cmd_algorithms(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env = classify_environment()
    if getattr(args, "refresh", False) and env.get("environment_class") == "windows-dev":
        ensure_linux_runtime(env, ctx, "discover")
    inv = _ensure_inventory_auto(
        ctx,
        logger,
        refresh=bool(getattr(args, "refresh", False)),
        smoke=bool(getattr(args, "refresh", False)) and not bool(getattr(args, "no_smoke", False)),
        env_info=env,
        allow_kem_only=True,
    )
    kems = inventory_kems(inv)
    stale, reasons = inventory_stale(ctx)
    rows = []
    for k in kems:
        sizes = k.get("sizes") or {}
        size_str = "/".join(str(sizes.get(x)) if sizes.get(x) is not None else "?" for x in ("public_key_bytes", "secret_key_bytes", "ciphertext_bytes", "shared_secret_bytes"))
        tg = k.get("tls_groups") or []
        smoke = k.get("smoke") or {}
        rows.append(
            (
                k.get("name"),
                k.get("family"),
                k.get("parameter_set"),
                k.get("nist_level"),
                k.get("security_bits"),
                size_str,
                len(tg),
                k.get("tls_status"),
                smoke.get("status") or "not_tested",
            )
        )
    text = format_table(
        ["KEM", "Family", "Parameter set", "NIST", "Bits", "Sizes pk/sk/ct/ss", "TLS groups", "TLS status", "Smoke"],
        rows,
    )
    payload = {
        "command": "algorithms",
        "inventory_path": inv.get("_path"),
        "generated_at_utc": inv.get("generated_at_utc"),
        "profile": inv.get("profile"),
        "stale": stale,
        "stale_reasons": reasons,
        "counts": inv.get("counts"),
        "kems": kems,
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(text)
        print(
            f"\n{len(kems)} KEMs from {inv.get('_path')} "
            f"(generated {inv.get('generated_at_utc')}; profile {inv.get('profile')})"
        )
    return 0


def cmd_profiles(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    toolchains = ctx.toolchains
    profiles = toolchains.get("profiles") or {}
    default_profile = toolchains.get("default_profile")
    rows = []
    items = []
    for name, prof in profiles.items():
        if not isinstance(prof, dict):
            continue
        enabled = prof.get("enabled", True) is not False and prof.get("status") != "template"
        if name == ctx.profile_name:
            openssl_prefix = ctx.path("openssl_prefix")
            liboqs_prefix = ctx.path("liboqs_prefix")
            provider_prefix = ctx.path("provider_prefix")
            bin_dir = ctx.path("bin_dir")
            memory_hook = ctx.path("libmemcount")
        else:
            tp = str(prof.get("toolchain_prefix") or "")
            openssl_prefix = Path(str((prof.get("openssl") or {}).get("prefix") or f"{tp}/openssl"))
            liboqs_prefix = Path(str((prof.get("liboqs") or {}).get("prefix") or f"{tp}/liboqs"))
            provider_prefix = Path(str((prof.get("oqs_provider") or {}).get("prefix") or f"{tp}/oqs-provider"))
            bin_dir = ctx.path("bin_dir")
            memory_hook = ctx.path("libmemcount")
        toolchain_ok = openssl_prefix.is_dir() and liboqs_prefix.is_dir() and provider_prefix.is_dir()
        binaries = {
            "kem_bench": (bin_dir / "kem_bench").is_file(),
            "tls_bench": (bin_dir / "tls_bench").is_file(),
            "libmemcount.so": memory_hook.is_file(),
        }
        state = "installed" if toolchain_ok else "not installed"
        if toolchain_ok and all(binaries.values()):
            state = "ready"
        elif toolchain_ok:
            state = "toolchain installed; harness binaries incomplete"
        item = {
            "name": name,
            "label": prof.get("label"),
            "status": prof.get("status"),
            "enabled": enabled,
            "default": name == default_profile,
            "selected": name == ctx.profile_name,
            "toolchain_prefix": str(prof.get("toolchain_prefix")),
            "openssl_version": (prof.get("openssl") or {}).get("version"),
            "liboqs_version": (prof.get("liboqs") or {}).get("version"),
            "oqs_provider_version": (prof.get("oqs_provider") or {}).get("version"),
            "toolchain_present": toolchain_ok,
            "binaries": binaries,
            "state": state,
            "build_dir": str(bin_dir.parent),
            "notes": prof.get("notes"),
        }
        items.append(item)
        rows.append(
            (
                name,
                "default" if item["default"] else ("selected" if item["selected"] else ""),
                item["state"],
                f"OpenSSL {item['openssl_version']}",
                f"liboqs {item['liboqs_version']}",
                f"oqs-provider {item['oqs_provider_version']}",
                "yes" if enabled else "no",
            )
        )
    text = format_table(["Profile", "Role", "State", "OpenSSL", "liboqs", "oqs-provider", "Enabled"], rows)
    payload = {"command": "profiles", "default_profile": default_profile, "selected_profile": ctx.profile_name, "profiles": items}
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print(text)
        print(f"\ndefault profile: {default_profile}; selected profile: {ctx.profile_name}")
        if ctx.toolchains.get("profiles", {}).get(ctx.profile_name, {}).get("status") == "verified":
            print("profile status: verified (pinned versions, see config/toolchains.yaml)")
    return 0


def cmd_version(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env = classify_environment()
    info = {
        "command": "version",
        "pqbench_version": __version__,
        "schema_version": SCHEMA_VERSION,
        "profile": ctx.profile_name,
        "environment_class": env.get("environment_class"),
        "formal_eligible": env.get("formal_eligible"),
        "python": ".".join(str(x) for x in __import__("sys").version_info[:3]),
        "platform": __import__("sys").platform,
        "repo_root": str(ctx.repo_root),
        "config_dir": str(ctx.config_dir),
        "build_dir": str(ctx.path("build_dir")),
    }
    if getattr(args, "json", False):
        print(json.dumps(info, indent=2, ensure_ascii=False, default=str))
    else:
        print(f"pqbench {__version__} (schema {SCHEMA_VERSION})")
        print(f"profile: {ctx.profile_name}")
        print(f"environment: {env.get('environment_class')} (formal_eligible={env.get('formal_eligible')})")
        print(f"repo: {ctx.repo_root}")
        print(f"build dir: {ctx.path('build_dir')}")
    return 0


# ===========================================================================
# kem / tls standalone commands
# ===========================================================================


def _single_command_prelude(
    ctx: ConfigContext,
    logger,
    args,
    *,
    command: str,
) -> tuple[dict, dict, list[str]]:
    env = classify_environment()
    ensure_linux_runtime(env, ctx, command)
    guard = resolve_data_class(
        env,
        mode=getattr(args, "mode", "auto") or "auto",
        allow_dev_environment=bool(getattr(args, "allow_dev_environment", False)),
        ctx=ctx,
    )
    warnings = list(guard.get("warnings") or [])
    for w in warnings:
        logger.warn(w)
    return env, guard, warnings


def _validate_selection_syntax(ctx: ConfigContext, args) -> None:
    """Validate CLI selection syntax (scenario ids, operation lists) before I/O."""
    scenarios = parse_csv_list(getattr(args, "scenarios", None))
    if scenarios:
        valid = {str(s.get("id")) for s in ctx.scenarios()}
        unknown = [s for s in scenarios if s not in valid]
        if unknown:
            raise PqbenchError(
                "unknown RTT scenario(s): " + ", ".join(unknown),
                ExitCode.USAGE,
                detail="configured scenarios: " + ", ".join(sorted(valid)),
            )
    ops = parse_csv_list(getattr(args, "operations", None))
    if ops:
        bad = [o for o in ops if o not in ("keygen", "encaps", "decaps")]
        if bad:
            raise PqbenchError(
                "invalid --operations: " + ", ".join(bad),
                ExitCode.USAGE,
                detail="valid operations: keygen,encaps,decaps",
            )


def _fmt_available(names: Sequence[str], limit: int = 24) -> str:
    names = list(names)
    shown = ", ".join(names[:limit])
    if len(names) > limit:
        shown += f", ... ({len(names)} total)"
    return shown


def _validate_cli_targets(
    ctx: ConfigContext,
    inventory: Mapping[str, Any],
    *,
    algorithms: Optional[Sequence[str]] = None,
    groups: Optional[Sequence[str]] = None,
    baseline: Optional[str] = None,
    scenarios: Optional[Sequence[str]] = None,
) -> None:
    """Validate requested algorithm/group/baseline names against the inventory.

    Done before creating the run directory (or before expensive timing in the
    matrix path) so a typo is a clean exit-2 usage error, not a half-run.
    """
    errs: list[str] = []
    kems = inventory.get("kems") or {}
    grps = inventory.get("groups") or {}
    if algorithms:
        unknown = [a for a in algorithms if a not in kems]
        if unknown:
            errs.append(f"unknown KEM algorithm(s): {', '.join(unknown)} (available: {_fmt_available(sorted(kems))})")
    if groups:
        unknown = [g for g in groups if g not in grps]
        if unknown:
            errs.append(f"unknown TLS group(s): {', '.join(unknown)} (available: {_fmt_available(sorted(grps))})")
    if baseline:
        if baseline not in grps:
            errs.append(
                f"baseline group {baseline!r} is not in the discovered TLS group inventory "
                f"(available: {_fmt_available(sorted(grps))})"
            )
        elif not (grps.get(baseline) or {}).get("benchmark", True):
            errs.append(f"baseline group {baseline!r} is listed but not selected for benchmarking in this inventory")
    if scenarios:
        valid = {str(s.get("id")) for s in ctx.scenarios()}
        unknown = [s for s in scenarios if s not in valid]
        if unknown:
            errs.append(f"unknown RTT scenario(s): {', '.join(unknown)} (available: {_fmt_available(sorted(valid))})")
    if errs:
        raise PqbenchError(
            "invalid target selection",
            ExitCode.USAGE,
            detail="\n".join(f"- {e}" for e in errs),
            hint="run `./pqbench groups` / `./pqbench algorithms` or `./pqbench discover` to list/refresh valid targets",
        )


def _effective_baseline(ctx: ConfigContext, args) -> Optional[str]:
    return (
        getattr(args, "baseline", None)
        or ctx.bench_section("analysis", "baseline_group", default=None)
        or ctx.bench_section("tls", "primary_baseline", default=None)
    )


def _run_dir_and_logger(ctx: ConfigContext, logger, args, *, command: str, data_class: str, env_class: str) -> dict:
    rd = create_run_dir(
        ctx,
        output_dir=getattr(args, "output_dir", None),
        force=bool(getattr(args, "force", False)),
        data_class=data_class,
        environment_class=env_class,
        command=command,
    )
    (rd["run_dir"] / "logs").mkdir(parents=True, exist_ok=True)
    logger.attach_file(rd["run_dir"] / "logs" / "run.log")
    (rd["run_dir"] / "raw").mkdir(parents=True, exist_ok=True)
    return rd


def cmd_kem(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env, guard, warnings = _single_command_prelude(ctx, logger, args, command="kem")
    _validate_selection_syntax(ctx, args)
    skip_memory = bool(getattr(args, "no_memory", False))
    skip_perf = bool(getattr(args, "no_perf", False))
    algorithms = parse_csv_list(getattr(args, "algorithm", None) or getattr(args, "algorithms", None))
    # Determine binaries needed: inventory may need discovery (no-smoke).
    inv_path = inventory_path(ctx)
    stale, stale_reasons = inventory_stale(ctx)
    discovery_needed = (not inv_path.is_file()) or stale
    can_kem_only = not ctx.path("tls_bench").is_file()
    require_binaries(
        ctx,
        need_kem=True,
        need_tls=discovery_needed and not can_kem_only,
        need_memory=not skip_memory,
        need_provider=discovery_needed and not can_kem_only,
        what="KEM benchmark",
    )
    inventory = _ensure_inventory_auto(
        ctx,
        logger,
        refresh=discovery_needed,
        smoke=False,
        env_info=env,
        allow_kem_only=True,
    )
    if stale and not discovery_needed:
        warnings.append("inventory was stale: " + "; ".join(stale_reasons))
    _validate_cli_targets(ctx, inventory, algorithms=algorithms or None)
    rd = _run_dir_and_logger(
        ctx,
        logger,
        args,
        command="kem",
        data_class=guard["data_class"],
        env_class=env["environment_class"],
    )
    run_dir, run_id = rd["run_dir"], rd["run_id"]
    snap = snapshot_configs(ctx, run_dir, inventory=inventory, inventory_source=inventory.get("_path"))
    logger.info(f"run directory: {run_dir}")
    logger.info(f"data class: {guard['data_class']} (formal_data={guard['formal_data']}, environment={env['environment_class']})")

    logger.section("KEM benchmarks")
    kem_result = run_kem(
        ctx,
        logger,
        run_dir,
        run_id=run_id,
        env_class=env["environment_class"],
        inventory=inventory,
        algorithms=algorithms or None,
        operations=parse_csv_list(getattr(args, "operations", None)) or None,
        warmup=getattr(args, "warmup", None),
        iterations=getattr(args, "iterations", None),
        time_budget=getattr(args, "time_budget", None),
        skip_memory=skip_memory,
        skip_perf=skip_perf,
    )
    selected = kem_result["selected"]
    target_failures = kem_result["target_failures"]
    warnings += kem_result["warnings"]
    skipped: list[Any] = []
    if skip_memory:
        skipped.append({"stage": "skip_memory", "reason": "--no-memory"})
    if skip_perf:
        skipped.append({"stage": "skip_perf", "reason": "--no-perf"})
    for name, info in target_failures.items():
        if info.get("stage") == "discovery_smoke":
            warnings.append(f"KEM {name} skipped timing: discovery smoke failed: {info.get('reason')}")
    for item in kem_result["memory"].get("failed", []):
        warnings.append(f"KEM {item.get('algorithm')} memory probe failed: {item.get('reason')}")
    selection = {
        "algorithms": selected,
        "groups": [],
        "scenarios": [],
        "baseline_group": None,
        "benchmarked_algorithms": kem_result["benchmarked"],
        "benchmarked_groups": [],
        "skipped_algorithms": {
            name: {"status": info.get("status", "failed"), "reason": info.get("reason"), "stage": info.get("stage")}
            for name, info in target_failures.items()
            if info.get("stage") in ("discovery_smoke", "discovery_inventory")
        },
        "skipped_groups": {},
        "mode": getattr(args, "mode", "auto"),
        "skip": {"kem": False, "tls": True, "memory": skip_memory, "perf": skip_perf, "long_run": True},
    }
    metadata = build_metadata(
        ctx,
        run_dir,
        run_id=run_id,
        data_class=guard["data_class"],
        formal_data=guard["formal_data"],
        guard=guard,
        mode=getattr(args, "mode", "auto"),
        command="kem",
        argv=argv,
        env_info=env,
        selection=selection,
        discovery=None,
        certs=None,
        affinity=_safe_affinity(ctx),
        scenarios={},
        perf=kem_result["perf"],
        memory={"kem": kem_result["memory"]},
        target_failures={"kem": target_failures, "tls": {}},
        warnings=_dedupe(warnings),
        skipped=skipped,
        baseline_group=None,
    )
    metadata["correctness_failures"] = kem_result["correctness_failures"]
    metadata["memory"]["enabled"] = not skip_memory
    metadata["config"]["snapshots"] = snap
    analysis = _write_and_analyze(
        ctx,
        logger,
        run_dir,
        metadata,
        inventory=inventory,
        make_figures=not bool(getattr(args, "no_figures", False)),
    )
    exit_code = 0
    if kem_result["correctness_failures"]:
        exit_code = int(ExitCode.BASELINE)
    elif target_failures or kem_result["memory"].get("failed"):
        exit_code = int(ExitCode.TARGET)
    _finish_run(ctx, logger, run_dir, metadata, analysis, "KEM", exit_code)
    summary_text = _render_kem_summary(kem_result, run_dir, exit_code)
    payload = {
        "command": "kem",
        "run_dir": str(run_dir),
        "run_id": run_id,
        "exit_code": exit_code,
        "data_class": guard["data_class"],
        "formal_data": guard["formal_data"],
        "environment_class": env["environment_class"],
        "selected": selected,
        "benchmarked": kem_result["benchmarked"],
        "target_failures": target_failures,
        "correctness_failures": kem_result["correctness_failures"],
        "memory_failures": kem_result["memory"].get("failed", []),
        "perf": {"available": (kem_result["perf"] or {}).get("available"), "reason": (kem_result["perf"] or {}).get("reason")},
        "analysis_error": analysis.get("analysis_error"),
        "warnings": metadata.get("warnings", []),
    }
    _emit_json_or_text(args, payload, summary_text)
    return exit_code


def _render_kem_summary(kem_result: Mapping[str, Any], run_dir: Path, exit_code: int) -> str:
    lines: list[str] = []
    lines.append(f"Run directory: {run_dir}")
    lines.append(f"Selected algorithms: {len(kem_result.get('selected') or [])}; benchmarked: {len(kem_result.get('benchmarked') or [])}")
    mem = kem_result.get("memory") or {}
    lines.append(
        f"Memory probes: ran={len(mem.get('ran') or [])}, failed={len(mem.get('failed') or [])}"
        if mem.get("enabled", True)
        else "Memory probes: skipped"
    )
    perf = kem_result.get("perf") or {}
    lines.append(f"Perf: {'available' if perf.get('available') else 'unavailable'} ({perf.get('reason') or 'ok'})")
    failures = kem_result.get("target_failures") or {}
    if failures:
        lines.append(f"Failures ({len(failures)}):")
        for name, info in failures.items():
            lines.append(f"  - {name} [{info.get('stage')}]: {str(info.get('reason'))[:200]}")
    if kem_result.get("correctness_failures"):
        lines.append(f"CORRECTNESS FAILURES: {len(kem_result['correctness_failures'])}")
    lines.append(f"Exit code: {exit_code}")
    return "\n".join(lines)


def cmd_tls(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env, guard, warnings = _single_command_prelude(ctx, logger, args, command="tls")
    _validate_selection_syntax(ctx, args)
    skip_memory = bool(getattr(args, "skip_memory", False))
    skip_long_run = bool(getattr(args, "skip_long_run", False))
    groups = parse_csv_list(getattr(args, "group", None) or getattr(args, "groups", None))
    scenarios = parse_csv_list(getattr(args, "scenarios", None))
    inv_path = inventory_path(ctx)
    stale, stale_reasons = inventory_stale(ctx)
    discovery_needed = (not inv_path.is_file()) or stale
    require_binaries(
        ctx,
        need_tls=True,
        need_kem=discovery_needed,
        need_memory=not skip_memory,
        need_certs=True,
        need_provider=True,
        what="TLS benchmark",
    )
    inventory = _ensure_inventory_auto(
        ctx,
        logger,
        refresh=discovery_needed,
        smoke=False,
        env_info=env,
    )
    if stale:
        warnings.append("inventory was stale: " + "; ".join(stale_reasons))
    _validate_cli_targets(
        ctx,
        inventory,
        groups=groups or None,
        baseline=_effective_baseline(ctx, args),
        scenarios=scenarios or None,
    )
    rd = _run_dir_and_logger(
        ctx,
        logger,
        args,
        command="tls",
        data_class=guard["data_class"],
        env_class=env["environment_class"],
    )
    run_dir, run_id = rd["run_dir"], rd["run_id"]
    snap = snapshot_configs(ctx, run_dir, inventory=inventory, inventory_source=inventory.get("_path"))
    logger.info(f"run directory: {run_dir}")
    logger.info(f"data class: {guard['data_class']} (formal_data={guard['formal_data']}, environment={env['environment_class']})")
    logger.section("TLS benchmarks")
    tls_result = run_tls(
        ctx,
        logger,
        run_dir,
        run_id=run_id,
        env_class=env["environment_class"],
        inventory=inventory,
        groups=groups or None,
        scenarios=scenarios or None,
        warmup=getattr(args, "warmup", None),
        iterations=getattr(args, "iterations", None),
        baseline=getattr(args, "baseline", None),
        skip_memory=skip_memory,
        skip_long_run=skip_long_run,
        allow_missing_rtt=bool(getattr(args, "allow_missing_rtt", False)),
        require_rtt=bool(getattr(args, "require_rtt", False)),
        strict_affinity=bool(getattr(args, "strict_affinity", False)),
        explicit_scenarios=bool(scenarios),
    )
    baseline_group = tls_result["baseline_group"]
    warnings += tls_result["warnings"]
    skipped: list[Any] = list(tls_result.get("skipped") or [])
    if skip_memory:
        skipped.append({"stage": "skip_memory", "reason": "--skip-memory"})
    if skip_long_run:
        skipped.append({"stage": "skip_long_run", "reason": "--skip-long-run"})
    target_failures = tls_result["target_failures"]
    selection = {
        "algorithms": [],
        "groups": tls_result["groups_selected"],
        "scenarios": list(tls_result["scenarios"].keys()) if tls_result["scenarios"] else [str(s.get("id")) for s in ctx.scenarios()],
        "baseline_group": baseline_group,
        "benchmarked_algorithms": [],
        "benchmarked_groups": tls_result["groups_benchmarked"],
        "skipped_algorithms": {},
        "skipped_groups": tls_result["groups_skipped"],
        "mode": getattr(args, "mode", "auto"),
        "skip": {"kem": True, "tls": False, "memory": skip_memory, "long_run": skip_long_run, "perf": True},
        "auto_added_baseline": tls_result.get("auto_added_baseline"),
        "explicit_scenarios": bool(scenarios),
    }
    metadata = build_metadata(
        ctx,
        run_dir,
        run_id=run_id,
        data_class=guard["data_class"],
        formal_data=guard["formal_data"],
        guard=guard,
        mode=getattr(args, "mode", "auto"),
        command="tls",
        argv=argv,
        env_info=env,
        selection=selection,
        discovery=None,
        certs=tls_result.get("certs"),
        affinity=tls_result.get("affinity"),
        scenarios=tls_result.get("scenarios"),
        perf=_default_perf("perf is only collected for KEM benchmarks"),
        memory={**tls_result["memory"], "kem": {"enabled": False, "ran": [], "failed": []}},
        target_failures={"kem": {}, "tls": target_failures},
        warnings=_dedupe(warnings),
        skipped=skipped,
        baseline_group=baseline_group,
    )
    metadata["baseline_failures"] = tls_result.get("baseline_failed", [])
    metadata["runtime_failures"] = tls_result.get("runtime_failures", [])
    metadata["required_rtt_missing"] = tls_result.get("required_rtt_missing", [])
    metadata["memory"] = {**tls_result["memory"], "kem": {"enabled": False, "ran": [], "failed": []}}
    metadata["scenario_status"] = tls_result.get("scenario_status", {})
    metadata["config"]["snapshots"] = snap
    analysis = _write_and_analyze(
        ctx,
        logger,
        run_dir,
        metadata,
        inventory=inventory,
        make_figures=not bool(getattr(args, "no_figures", False)),
    )
    exit_code = int(tls_result.get("exit_code_hint") or 0)
    _finish_run(ctx, logger, run_dir, metadata, analysis, "TLS", exit_code)
    text = _render_tls_summary(tls_result, run_dir, exit_code)
    payload = {
        "command": "tls",
        "run_dir": str(run_dir),
        "run_id": run_id,
        "exit_code": exit_code,
        "data_class": guard["data_class"],
        "formal_data": guard["formal_data"],
        "environment_class": env["environment_class"],
        "baseline_group": baseline_group,
        "analysis_error": analysis.get("analysis_error"),
        "groups_selected": tls_result["groups_selected"],
        "groups_benchmarked": tls_result["groups_benchmarked"],
        "groups_skipped": tls_result["groups_skipped"],
        "target_failures": target_failures,
        "baseline_failed": tls_result.get("baseline_failed", []),
        "required_rtt_missing": tls_result.get("required_rtt_missing", []),
        "scenario_status": tls_result.get("scenario_status", {}),
        "memory": tls_result.get("memory"),
        "warnings": metadata.get("warnings", []),
    }
    _emit_json_or_text(args, payload, text)
    return exit_code


def _render_tls_summary(tls_result: Mapping[str, Any], run_dir: Path, exit_code: int) -> str:
    lines: list[str] = []
    lines.append(f"Run directory: {run_dir}")
    lines.append(f"Baseline group: {tls_result.get('baseline_group')}")
    lines.append(
        f"Groups selected: {len(tls_result.get('groups_selected') or [])}; "
        f"benchmarked: {len(tls_result.get('groups_benchmarked') or [])}; "
        f"smoke-skipped: {len(tls_result.get('groups_skipped') or {})}"
    )
    for sid, st in (tls_result.get("scenario_status") or {}).items():
        lines.append(
            f"Scenario {sid}: {st.get('status')}"
            + (f" ({st.get('reason')})" if st.get("reason") else "")
            + (f", RTT mean {st.get('measured_rtt_mean_ms')} ms" if st.get("measured_rtt_mean_ms") is not None else "")
        )
    mem = tls_result.get("memory") or {}
    heap = mem.get("heap_probe") or {}
    lrun = mem.get("long_run") or {}
    lines.append(
        f"Heap probe: ran={len(heap.get('ran') or [])}, failed={len(heap.get('failed') or [])}"
        + (f" ({heap.get('skipped_reason')})" if heap.get("skipped_reason") else "")
    )
    lines.append(
        f"Long-run RSS: ran={len(lrun.get('ran') or [])}, failed={len(lrun.get('failed') or [])}"
        + (f" ({lrun.get('skipped_reason')})" if lrun.get("skipped_reason") else "")
    )
    if tls_result.get("required_rtt_missing"):
        lines.append("Required RTT scenarios missing:")
        for item in tls_result["required_rtt_missing"]:
            lines.append(f"  - {item.get('scenario')}: {item.get('reason')}")
    if tls_result.get("baseline_failed"):
        lines.append("Baseline failures:")
        for item in tls_result["baseline_failed"]:
            lines.append(f"  - {item.get('group')} [{item.get('stage')}]: {str(item.get('reason'))[:200]}")
    failures = tls_result.get("target_failures") or {}
    if failures:
        lines.append(f"Target failures ({len(failures)} groups):")
        for g, per in failures.items():
            for sid, info in per.items():
                lines.append(f"  - {g} [{sid}/{info.get('stage')}]: {str(info.get('reason'))[:180]}")
    runtime = tls_result.get("runtime_failures") or []
    if runtime:
        lines.append(f"TLS runtime failures: {len(runtime)}")
        for item in runtime:
            lines.append(f"  - {item.get('group')} [{item.get('scenario')}/{item.get('stage')}]: {str(item.get('reason'))[:180]}")
    lines.append(f"Exit code: {exit_code}")
    return "\n".join(lines)


# ===========================================================================
# run (full matrix)
# ===========================================================================


def _tls_skipped_stub(
    ctx: ConfigContext,
    inventory: Mapping[str, Any],
    *,
    baseline_group: str,
    groups: Optional[Sequence[str]],
    scenarios: Optional[Sequence[str]],
    skip_memory: bool,
    skip_long_run: bool,
    reason: str,
    env_class: str,
) -> dict:
    """TLS result stub used when baseline smoke failed: no timing, all recorded."""
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    mem_cfg = tls_cfg.get("memory") or {}
    all_scenarios = ctx.scenarios()
    sids = list(scenarios) if scenarios else [str(s.get("id")) for s in all_scenarios]
    by_sid = {str(s.get("id")): s for s in all_scenarios}
    bench_names = [g["group"] for g in inventory_groups(inventory, benchmark_only=True)]
    if groups:
        sel = list(groups)
    else:
        sel = bench_names
    if baseline_group not in sel:
        sel = [baseline_group] + sel
    ordered = [baseline_group] + [g for g in sel if g != baseline_group]
    scenario_blocks: dict[str, Any] = {}
    for sid in sids:
        sc = by_sid.get(sid, {})
        required, req_src = scenario_required(
            ctx, sc, require_rtt=False, explicitly_selected=False
        ) if sc else (False, "")
        empty_rtt = {
            "measured": False,
            "configured_rtt_ms": sc.get("configured_rtt_ms"),
            "tolerance_ms": sc.get("tolerance_ms"),
            "within_tolerance": None,
            "mean_ms": None,
            "min_ms": None,
            "max_ms": None,
            "mdev_ms": None,
            "count": None,
            "raw_log": None,
            "command": [],
            "error": reason,
        }
        scenario_blocks[sid] = {
            "id": sid,
            "mode": sc.get("mode"),
            "configured_rtt_ms": sc.get("configured_rtt_ms"),
            "required": required,
            "required_source": req_src,
            "status": "skipped",
            "reason": reason,
            "bind_host": sc.get("bind_host"),
            "target_host": sc.get("client_host"),
            "rtt_actual": empty_rtt,
            "actual_rtt_ms": {"mean": None, "min": None, "max": None, "mdev": None, "count": None},
            "ping_log": None,
            "setup_log": None,
            "teardown_log": None,
            "warnings": [reason],
        }
    target_failures = {g: {sid: {"status": "failed", "stage": "baseline_smoke", "reason": reason} for sid in sids} for g in ordered}
    groups_map = {
        g: {
            "group": g,
            "status": "failed",
            "failure_reason": reason,
            "stage": "baseline_smoke",
            "scenarios": {sid: {"status": "skipped", "reason": reason} for sid in sids},
        }
        for g in ordered
    }
    memory = {
        "enabled": not skip_memory,
        "heap_probe": {
            "enabled": False,
            "scenario": mem_cfg.get("heap_probe_scenario", "rtt_0ms"),
            "groups": [],
            "warmup": int(mem_cfg.get("heap_probe_warmup", 1)),
            "iterations": int(mem_cfg.get("heap_probe_iterations", 3)),
            "ran": [],
            "failed": [],
            "skipped_reason": reason,
        },
        "long_run": {
            "enabled": False,
            "scenario": mem_cfg.get("long_run_scenario", "rtt_0ms"),
            "selection": "explicit" if mem_cfg.get("long_run_groups") else "representative",
            "max_groups": int(mem_cfg.get("max_long_run_groups", 12)),
            "groups": [],
            "warmup": int(mem_cfg.get("long_run_warmup", 5)),
            "iterations": int(mem_cfg.get("long_run_iterations", 100)),
            "auto_added_baseline": False,
            "ran": [],
            "failed": [],
            "skipped_reason": reason,
        },
    }
    return {
        "schema_version": "1.0",
        "benchmark": "tls",
        "run_id": None,
        "baseline_group": baseline_group,
        "primary_baseline": tls_cfg.get("primary_baseline"),
        "auto_added_baseline": baseline_group not in (groups or bench_names),
        "groups_selected": ordered,
        "groups_benchmarked": [],
        "groups_skipped": {g: {"status": "failed", "reason": reason, "stage": "baseline_smoke"} for g in ordered},
        "groups": groups_map,
        "scenarios": scenario_blocks,
        "scenario_status": {
            sid: {"status": "skipped", "reason": reason, "required": scenario_blocks[sid]["required"], "downgraded": False}
            for sid in sids
        },
        "timing": {},
        "target_failures": target_failures,
        "runtime_failures": [],
        "baseline_failed": [{"group": baseline_group, "stage": "discovery_smoke", "reason": reason}],
        "required_rtt_missing": [],
        "memory": memory,
        "affinity": _safe_affinity(ctx),
        "certs": None,
        "warnings": [reason],
        "skipped": [{"stage": "tls", "reason": reason}],
        "exit_code_hint": int(ExitCode.BASELINE),
        "has_failures": True,
    }


def cmd_run(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env = classify_environment()
    ensure_linux_runtime(env, ctx, "run")
    guard = resolve_data_class(
        env,
        mode=getattr(args, "mode", "auto") or "auto",
        allow_dev_environment=bool(getattr(args, "allow_dev_environment", False)),
        ctx=ctx,
    )
    warnings: list[str] = list(guard.get("warnings") or [])
    for w in warnings:
        logger.warn(w)
    _validate_selection_syntax(ctx, args)
    skip_kem = bool(getattr(args, "skip_kem", False))
    skip_tls = bool(getattr(args, "skip_tls", False))
    skip_memory = bool(getattr(args, "skip_memory", False))
    skip_long_run = bool(getattr(args, "skip_long_run", False))
    skip_perf = bool(getattr(args, "skip_perf", False))
    no_discover = bool(getattr(args, "no_discover", False))
    no_smoke = bool(getattr(args, "no_smoke", False))
    force = bool(getattr(args, "force", False))
    strict = bool(getattr(args, "strict", False))
    make_figures = not bool(getattr(args, "no_figures", False))
    scenarios = parse_csv_list(getattr(args, "scenarios", None))
    algorithms = parse_csv_list(getattr(args, "algorithms", None))
    groups = parse_csv_list(getattr(args, "groups", None))
    any_bench = (not skip_kem) or (not skip_tls)
    memory_requested = (not skip_memory) and any_bench

    # ---- required binaries before creating the run directory ----------------
    if not no_discover:
        want_tls_smoke = (not no_smoke) and bool((ctx.bench_section("discovery", default={}) or {}).get("smoke_groups", True))
        require_binaries(
            ctx,
            need_kem=True,
            need_tls=True,
            need_memory=memory_requested,
            need_certs=want_tls_smoke,
            need_provider=True,
            what="benchmark matrix run (discovery needs both harnesses)",
        )
    else:
        require_binaries(
            ctx,
            need_kem=not skip_kem,
            need_tls=not skip_tls,
            need_memory=memory_requested,
            need_certs=not skip_tls,
            need_provider=not skip_tls,
            what="benchmark matrix run",
        )
        inventory = load_inventory(ctx, required=True, error_code=ExitCode.ENV)
        _validate_cli_targets(
            ctx,
            inventory,
            algorithms=(algorithms or None) if not skip_kem else None,
            groups=(groups or None) if not skip_tls else None,
            baseline=_effective_baseline(ctx, args) if not skip_tls else None,
            scenarios=(scenarios or None) if not skip_tls else None,
        )

    if no_discover:
        stale, stale_reasons = inventory_stale(ctx)
        if stale:
            warnings.append("using stale inventory with --no-discover: " + "; ".join(stale_reasons))
            logger.warn(warnings[-1])

    # ---- run directory -------------------------------------------------------
    rd = _run_dir_and_logger(
        ctx,
        logger,
        args,
        command="run",
        data_class=guard["data_class"],
        env_class=env["environment_class"],
    )
    run_dir, run_id = rd["run_dir"], rd["run_id"]
    logger.info(f"run directory: {run_dir}")
    logger.info(
        f"mode={getattr(args, 'mode', 'auto')} data_class={guard['data_class']} formal_data={guard['formal_data']} "
        f"environment={env['environment_class']}"
    )
    if guard.get("data_class") == "development-validation":
        logger.warn(
            "DATA CLASS: development-validation (formal_data=false) — not formal benchmark data; "
            f"environment {env['environment_class']} is not formal-eligible"
        )

    discovery_result: Optional[dict] = None
    inventory_used_path: Optional[str] = None
    if not no_discover:
        logger.section("Discovery (list + overrides + smoke)")
        discovery_result = discover(
            ctx,
            logger,
            smoke=not no_smoke,
            run_id=run_id,
            log_base=run_dir,
            log_dir=str(run_dir / "logs" / "discovery"),
            env_info=env,
            strict=False,
        )
        inventory = discovery_result["inventory"]
        inventory_used_path = discovery_result["inventory_path"]
        warnings += discovery_result["warnings"]
        logger.info(
            f"discovery: {discovery_result['counts'].get('kems_discovered')} KEMs, "
            f"{discovery_result['counts'].get('tls_groups_total')} TLS groups, "
            f"KEM smoke failed={discovery_result['counts'].get('kems_smoke_failed')}, "
            f"TLS smoke failed={discovery_result['counts'].get('tls_smoke_failed')}"
        )
    else:
        inventory_used_path = inventory.get("_path") if inventory else None
    if inventory is None:
        inventory = load_inventory(ctx, required=True, error_code=ExitCode.ENV)
    _validate_cli_targets(
        ctx,
        inventory,
        algorithms=(algorithms or None) if not skip_kem else None,
        groups=(groups or None) if not skip_tls else None,
        baseline=_effective_baseline(ctx, args) if not skip_tls else None,
        scenarios=(scenarios or None) if not skip_tls else None,
    )

    snap = snapshot_configs(ctx, run_dir, inventory=inventory, inventory_source=inventory_used_path)

    # ---- KEM ---------------------------------------------------------------
    kem_result: Optional[dict] = None
    if not skip_kem:
        logger.section("KEM benchmarks")
        kem_result = run_kem(
            ctx,
            logger,
            run_dir,
            run_id=run_id,
            env_class=env["environment_class"],
            inventory=inventory,
            algorithms=algorithms or None,
            operations=None,
            warmup=getattr(args, "warmup", None),
            iterations=getattr(args, "iterations", None),
            time_budget=getattr(args, "time_budget", None),
            skip_memory=skip_memory,
            skip_perf=skip_perf,
        )
        warnings += kem_result["warnings"]
    else:
        logger.info("KEM benchmarks skipped (--skip-kem)")

    # ---- TLS ----------------------------------------------------------------
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    analysis_cfg = ctx.bench_section("analysis", default={}) or {}
    primary_baseline = tls_cfg.get("primary_baseline") or analysis_cfg.get("baseline_group") or "x25519"
    baseline_group = str(getattr(args, "baseline", None) or analysis_cfg.get("baseline_group") or primary_baseline)
    discovery_baseline_failed = bool(discovery_result and discovery_result.get("baseline_failed"))
    baseline_reason = ""
    if discovery_baseline_failed:
        baseline_reason = "; ".join(
            f"{b.get('group')}: {b.get('reason')}" for b in (discovery_result or {}).get("baseline_failed", [])
        )
    tls_result: Optional[dict] = None
    if skip_tls:
        logger.info("TLS benchmarks skipped (--skip-tls)")
    elif discovery_baseline_failed:
        reason = f"TLS timing skipped because baseline smoke failed during discovery ({baseline_reason})"
        logger.error(reason)
        tls_result = _tls_skipped_stub(
            ctx,
            inventory,
            baseline_group=baseline_group,
            groups=groups or None,
            scenarios=scenarios or None,
            skip_memory=skip_memory,
            skip_long_run=skip_long_run,
            reason=reason,
            env_class=env["environment_class"],
        )
        tls_result["run_id"] = run_id
        warnings.append(reason)
    else:
        logger.section("TLS benchmarks (RTT scenarios, baseline first)")
        tls_result = run_tls(
            ctx,
            logger,
            run_dir,
            run_id=run_id,
            env_class=env["environment_class"],
            inventory=inventory,
            groups=groups or None,
            scenarios=scenarios or None,
            warmup=getattr(args, "warmup", None),
            iterations=getattr(args, "iterations", None),
            baseline=getattr(args, "baseline", None),
            skip_memory=skip_memory,
            skip_long_run=skip_long_run,
            allow_missing_rtt=bool(getattr(args, "allow_missing_rtt", False)),
            require_rtt=bool(getattr(args, "require_rtt", False)),
            strict_affinity=bool(getattr(args, "strict_affinity", False)),
            explicit_scenarios=bool(scenarios),
        )
        tls_result["run_id"] = run_id
        warnings += tls_result["warnings"]
        if tls_result.get("baseline_failed"):
            logger.error(
                "BASELINE FAILURE: "
                + "; ".join(f"{b.get('group')}[{b.get('stage')}]: {b.get('reason')}" for b in tls_result["baseline_failed"])
            )

    # ---- assemble metadata --------------------------------------------------
    target_failures = {
        "kem": (kem_result or {}).get("target_failures", {}),
        "tls": (tls_result or {}).get("target_failures", {}),
    }
    correctness_failures = (kem_result or {}).get("correctness_failures", [])
    runtime_failures = (tls_result or {}).get("runtime_failures", [])
    baseline_failed: list[dict] = []
    if discovery_result:
        baseline_failed += list(discovery_result.get("baseline_failed") or [])
    if tls_result:
        baseline_failed += list(tls_result.get("baseline_failed") or [])
    baseline_failed = _dedupe(baseline_failed)
    required_rtt_missing = (tls_result or {}).get("required_rtt_missing", [])

    # selection
    if skip_kem:
        sel_algos: list[str] = []
        benchmarked_algos: list[str] = []
        skipped_algos: dict[str, Any] = {}
    elif algorithms:
        sel_algos = list(algorithms)
        benchmarked_algos = list((kem_result or {}).get("benchmarked") or [])
        skipped_algos = {
            name: {"status": info.get("status", "failed"), "reason": info.get("reason"), "stage": info.get("stage")}
            for name, info in (kem_result or {}).get("target_failures", {}).items()
            if info.get("stage") in ("discovery_smoke", "discovery_inventory")
        }
    else:
        sel_algos = [k["name"] for k in inventory_kems(inventory) if k.get("discovered")]
        benchmarked_algos = list((kem_result or {}).get("benchmarked") or [])
        skipped_algos = {
            name: {"status": info.get("status", "failed"), "reason": info.get("reason"), "stage": info.get("stage")}
            for name, info in (kem_result or {}).get("target_failures", {}).items()
            if info.get("stage") in ("discovery_smoke", "discovery_inventory")
        }
    if skip_tls or tls_result is None:
        sel_groups: list[str] = []
        benchmarked_groups: list[str] = []
        skipped_groups: dict[str, Any] = {}
        sel_scenarios: list[str] = []
    else:
        sel_groups = list(tls_result.get("groups_selected") or [])
        benchmarked_groups = list(tls_result.get("groups_benchmarked") or [])
        skipped_groups = dict(tls_result.get("groups_skipped") or {})
        sel_scenarios = list((tls_result.get("scenarios") or {}).keys())
        if not sel_scenarios:
            sel_scenarios = list(scenarios) if scenarios else [str(s.get("id")) for s in ctx.scenarios()]
    selection = {
        "algorithms": sel_algos,
        "groups": sel_groups,
        "scenarios": sel_scenarios,
        "baseline_group": baseline_group,
        "benchmarked_algorithms": benchmarked_algos,
        "benchmarked_groups": benchmarked_groups,
        "skipped_algorithms": skipped_algos,
        "skipped_groups": skipped_groups,
        "mode": getattr(args, "mode", "auto"),
        "skip": {
            "kem": skip_kem,
            "tls": skip_tls,
            "memory": skip_memory,
            "long_run": skip_long_run,
            "perf": skip_perf,
            "discover": no_discover,
            "smoke": no_smoke,
        },
    }
    skipped: list[Any] = []
    if skip_kem:
        skipped.append({"stage": "skip_kem", "reason": "--skip-kem"})
    if skip_tls:
        skipped.append({"stage": "skip_tls", "reason": "--skip-tls"})
    if skip_memory:
        skipped.append({"stage": "skip_memory", "reason": "--skip-memory"})
    if skip_long_run:
        skipped.append({"stage": "skip_long_run", "reason": "--skip-long-run"})
    if skip_perf:
        skipped.append({"stage": "skip_perf", "reason": "--skip-perf"})
    if no_discover:
        skipped.append({"stage": "discovery", "reason": "--no-discover (inventory reused)"})
    if tls_result:
        skipped += list(tls_result.get("skipped") or [])
    if kem_result:
        for name, info in (kem_result.get("target_failures") or {}).items():
            if info.get("stage") in ("discovery_smoke", "discovery_inventory"):
                skipped.append({"algorithm": name, "stage": info.get("stage"), "reason": info.get("reason")})
    if tls_result:
        for g, info in (tls_result.get("groups_skipped") or {}).items():
            skipped.append({"group": g, "stage": info.get("stage"), "reason": info.get("reason")})

    for item in (kem_result or {}).get("memory", {}).get("failed", []):
        warnings.append(f"KEM {item.get('algorithm')} memory probe failed: {item.get('reason')}")
    for w in (tls_result or {}).get("warnings", []):
        warnings.append(w)
    if discovery_result:
        for item in discovery_result.get("failed_kems", []):
            warnings.append(f"discovery KEM smoke failed: {item.get('name')}: {item.get('reason')}")
        for item in discovery_result.get("failed_groups", []):
            warnings.append(f"discovery TLS smoke failed: {item.get('group')} [{item.get('status')}]: {item.get('reason')}")
    warnings = _dedupe(warnings)

    # memory + perf + scenarios + affinity + certs
    memory: dict[str, Any] = {}
    if tls_result:
        memory.update({k: v for k, v in (tls_result.get("memory") or {}).items()})
    memory["kem"] = (kem_result or {}).get("memory") or {"enabled": False, "ran": [], "failed": [], "skipped": "KEM skipped"}
    if skip_tls:
        memory.setdefault("enabled", not skip_memory)
        memory.setdefault("heap_probe", {"enabled": False, "ran": [], "failed": [], "skipped_reason": "TLS skipped (--skip-tls)"})
        memory.setdefault("long_run", {"enabled": False, "ran": [], "failed": [], "skipped_reason": "TLS skipped (--skip-tls)"})
    perf = (kem_result or {}).get("perf") or _default_perf(
        "KEM benchmarks skipped (--skip-kem)" if skip_kem else "perf not attempted"
    )
    scenarios_meta = (tls_result or {}).get("scenarios") or {}
    affinity_meta = (tls_result or {}).get("affinity") or _safe_affinity(ctx)
    certs_meta = (tls_result or {}).get("certs")

    metadata = build_metadata(
        ctx,
        run_dir,
        run_id=run_id,
        data_class=guard["data_class"],
        formal_data=guard["formal_data"],
        guard=guard,
        mode=getattr(args, "mode", "auto"),
        command="run",
        argv=argv,
        env_info=env,
        selection=selection,
        discovery=discovery_result,
        discovery_result=discovery_result,
        certs=certs_meta,
        affinity=affinity_meta,
        scenarios=scenarios_meta,
        perf=perf,
        memory=memory,
        target_failures=target_failures,
        warnings=warnings,
        skipped=skipped,
        baseline_group=baseline_group,
    )
    metadata["baseline_failures"] = baseline_failed
    metadata["runtime_failures"] = runtime_failures
    metadata["correctness_failures"] = correctness_failures
    metadata["required_rtt_missing"] = required_rtt_missing
    metadata["scenario_status"] = (tls_result or {}).get("scenario_status") or {}
    metadata["analysis"] = {"baseline_group": baseline_group}
    metadata["config"]["snapshots"] = snap
    if discovery_result:
        metadata["discovery"]["inventory_counts"] = discovery_result.get("counts")
        metadata["discovery"]["inventory_snapshot"] = "config.snapshot/algorithms.yaml"

    analysis = _write_and_analyze(
        ctx,
        logger,
        run_dir,
        metadata,
        inventory=inventory,
        make_figures=make_figures,
    )
    if analysis.get("analysis_error"):
        warnings = _dedupe(warnings + [analysis["analysis_error"]])

    # ---- exit code -----------------------------------------------------------
    exit_code = 0
    if correctness_failures:
        exit_code = int(ExitCode.BASELINE)
    elif baseline_failed:
        exit_code = int(ExitCode.BASELINE)
    elif required_rtt_missing:
        exit_code = int(ExitCode.RTT)
    elif strict:
        strict_failures = bool(
            target_failures.get("kem")
            or target_failures.get("tls")
            or runtime_failures
            or (kem_result or {}).get("memory", {}).get("failed")
            or (discovery_result or {}).get("failed_kems")
            or (discovery_result or {}).get("failed_groups")
            or analysis.get("analysis_error")
        )
        if strict_failures:
            exit_code = int(ExitCode.TARGET)
    _finish_run(ctx, logger, run_dir, metadata, analysis, "matrix", exit_code)

    text = _render_run_summary(
        ctx,
        run_dir,
        run_id,
        guard,
        discovery_result,
        kem_result,
        tls_result,
        target_failures,
        baseline_failed,
        required_rtt_missing,
        analysis,
        warnings,
        exit_code,
    )
    payload = {
        "command": "run",
        "run_dir": str(run_dir),
        "run_id": run_id,
        "exit_code": exit_code,
        "profile": ctx.profile_name,
        "data_class": guard["data_class"],
        "formal_data": guard["formal_data"],
        "environment_class": env["environment_class"],
        "counts": {
            "kems_discovered": (discovery_result or {}).get("counts", {}).get("kems_discovered") if discovery_result else None,
            "tls_groups_total": (discovery_result or {}).get("counts", {}).get("tls_groups_total") if discovery_result else None,
            "kems_benchmarked": len((kem_result or {}).get("benchmarked") or []),
            "tls_groups_benchmarked": len((tls_result or {}).get("groups_benchmarked") or []),
            "tls_groups_smoke_skipped": len((tls_result or {}).get("groups_skipped") or {}),
        },
        "baseline_group": baseline_group,
        "baseline_failed": baseline_failed,
        "required_rtt_missing": required_rtt_missing,
        "target_failures": target_failures,
        "correctness_failures": correctness_failures,
        "runtime_failures": runtime_failures,
        "analysis": {"error": analysis.get("analysis_error"), "summary_written": analysis.get("analysis_summary") is not None},
        "warnings": warnings,
        "skipped": skipped,
    }
    _emit_json_or_text(args, payload, text)
    return exit_code


def _render_run_summary(
    ctx: ConfigContext,
    run_dir: Path,
    run_id: str,
    guard: Mapping[str, Any],
    discovery_result: Optional[Mapping[str, Any]],
    kem_result: Optional[Mapping[str, Any]],
    tls_result: Optional[Mapping[str, Any]],
    target_failures: Mapping[str, Any],
    baseline_failed: Sequence[Mapping[str, Any]],
    required_rtt_missing: Sequence[Mapping[str, Any]],
    analysis: Mapping[str, Any],
    warnings: Sequence[str],
    exit_code: int,
) -> str:
    lines: list[str] = []
    lines.append(f"Run directory: {run_dir}")
    lines.append(f"Run id: {run_id}; profile: {ctx.profile_name}")
    lines.append(
        f"Data class: {guard.get('data_class')} (formal_data={guard.get('formal_data')}); "
        f"environment: {guard.get('environment_class')}"
    )
    if discovery_result:
        c = discovery_result.get("counts") or {}
        lines.append(
            f"Discovery: KEMs={c.get('kems_discovered')}, TLS groups={c.get('tls_groups_total')} "
            f"(pure={c.get('tls_pure_pq')}, hybrid={c.get('tls_hybrid')}, baseline={c.get('tls_baseline')}); "
            f"smoke failed: KEM={c.get('kems_smoke_failed')}, TLS={c.get('tls_smoke_failed')}"
        )
    if kem_result is not None:
        mem = kem_result.get("memory") or {}
        lines.append(
            f"KEM: selected={len(kem_result.get('selected') or [])}, benchmarked={len(kem_result.get('benchmarked') or [])}, "
            f"memory probes ran={len(mem.get('ran') or [])} failed={len(mem.get('failed') or [])}, "
            f"correctness failures={len(kem_result.get('correctness_failures') or [])}"
        )
        perf = kem_result.get("perf") or {}
        lines.append(f"Perf: {'available' if perf.get('available') else 'unavailable'} ({perf.get('reason') or 'ok'})")
    else:
        lines.append("KEM: skipped")
    if tls_result is not None:
        heap = (tls_result.get("memory") or {}).get("heap_probe") or {}
        lrun = (tls_result.get("memory") or {}).get("long_run") or {}
        lines.append(
            f"TLS: selected={len(tls_result.get('groups_selected') or [])}, benchmarked={len(tls_result.get('groups_benchmarked') or [])}, "
            f"smoke-skipped={len(tls_result.get('groups_skipped') or {})}; "
            f"heap probe ran={len(heap.get('ran') or [])} failed={len(heap.get('failed') or [])}; "
            f"long-run ran={len(lrun.get('ran') or [])} failed={len(lrun.get('failed') or [])}"
        )
        for sid, st in (tls_result.get("scenario_status") or {}).items():
            rtt = (tls_result.get("scenarios") or {}).get(sid, {}).get("rtt_actual") or {}
            lines.append(
                f"  scenario {sid}: {st.get('status')}"
                + (f" — {st.get('reason')}" if st.get("reason") else "")
                + (
                    f"; RTT mean={rtt.get('mean_ms')} ms min={rtt.get('min_ms')} max={rtt.get('max_ms')} "
                    f"(configured {rtt.get('configured_rtt_ms')} ms, tolerance {rtt.get('tolerance_ms')} ms, "
                    f"within_tolerance={rtt.get('within_tolerance')})"
                    if rtt.get("measured")
                    else "; RTT not measured"
                )
            )
    else:
        lines.append("TLS: skipped")
    runtime = (tls_result or {}).get("runtime_failures") or []
    if runtime:
        lines.append(f"TLS runtime failures ({len(runtime)}):")
        for item in runtime[:10]:
            lines.append(f"  - {item.get('group')} [{item.get('scenario')}/{item.get('stage')}]: "
                         f"{str(item.get('reason'))[:180]}")
        if len(runtime) > 10:
            lines.append("  See metadata.json for the remaining failures.")
    if baseline_failed:
        lines.append("Baseline failures:")
        for b in baseline_failed:
            lines.append(f"  - {b.get('group')} [{b.get('stage')}]: {str(b.get('reason'))[:200]}")
    for scope in ("kem", "tls"):
        tf = target_failures.get(scope) or {}
        if tf:
            lines.append(f"{scope.upper()} target failures ({len(tf)}):")
            for name, info in list(tf.items())[:40]:
                if scope == "tls" and isinstance(info, dict) and any(isinstance(v, dict) for v in info.values()):
                    for sid, sub in info.items():
                        lines.append(f"  - {name} [{sid}/{sub.get('stage')}]: {str(sub.get('reason'))[:160]}")
                else:
                    lines.append(f"  - {name} [{info.get('stage')}]: {str(info.get('reason'))[:160]}")
            if len(tf) > 40:
                lines.append(f"  ... and {len(tf) - 40} more (see metadata.json / summary)")
    if required_rtt_missing:
        lines.append("Required RTT scenarios unavailable:")
        for item in required_rtt_missing:
            lines.append(f"  - {item.get('scenario')}: {item.get('reason')}")
    if analysis.get("analysis_error"):
        lines.append(f"ANALYSIS ERROR: {analysis.get('analysis_error')}")
    elif analysis.get("analysis_summary") is not None:
        lines.append("Outputs: summary.json, summary.csv, slowdowns.csv, report.md, figures/ (report layer)")
    elif analysis.get("analysis_skipped"):
        lines.append("Aggregation/report: skipped (no raw data)")
    if warnings:
        lines.append(f"Warnings ({len(warnings)}):")
        for w in warnings[:25]:
            lines.append(f"  - {w}")
        if len(warnings) > 25:
            lines.append(f"  ... and {len(warnings) - 25} more")
    lines.append(f"Exit code: {exit_code}")
    return "\n".join(lines)


# ===========================================================================
# analyze
# ===========================================================================


def cmd_analyze(ctx: Optional[ConfigContext], logger, args, argv: list[str]) -> int:
    run_dir = Path(str(getattr(args, "run_dir", "") or "")).expanduser()
    if not str(run_dir):
        raise PqbenchError("--run-dir is required", ExitCode.USAGE)
    if not run_dir.is_absolute():
        run_dir = (Path.cwd() / run_dir).resolve()
    if not run_dir.is_dir():
        raise PqbenchError(f"run directory not found: {run_dir}", ExitCode.USAGE)
    make_figures = not bool(getattr(args, "no_figures", False))
    summary = regenerate(run_dir, make_figures=make_figures)
    # Refresh manifest if this run directory has one (do not create one for fixtures).
    manifest_path = run_dir / "manifest.json"
    meta_path = run_dir / "metadata.json"
    if manifest_path.is_file():
        run_id = None
        if meta_path.is_file():
            try:
                run_id = json.loads(meta_path.read_text(encoding="utf-8")).get("run_id")
            except (OSError, json.JSONDecodeError):
                run_id = None
        if run_id is None:
            try:
                run_id = json.loads(manifest_path.read_text(encoding="utf-8")).get("run_id")
            except (OSError, json.JSONDecodeError):
                run_id = run_dir.name
        try:
            build_manifest(ctx, run_dir, run_id=str(run_id))
        except PqbenchError as exc:
            logger.warn(f"could not refresh manifest: {exc}")
    outputs = {
        "run_dir": str(run_dir),
        "summary_json": "summary.json",
        "summary_csv": "summary.csv",
        "slowdowns_csv": "slowdowns.csv",
        "report": "report.md",
        "figures": "figures/",
        "make_figures": make_figures,
        "warnings": summary.get("warnings") if isinstance(summary, dict) else None,
    }
    if getattr(args, "json", False):
        print(json.dumps({"command": "analyze", "exit_code": 0, "outputs": outputs, "summary": summary}, indent=2, ensure_ascii=False, default=str))
    else:
        print(f"Analyzed run directory: {run_dir}")
        print("Generated: summary.json, summary.csv, slowdowns.csv, report.md" + (", figures/*.png" if make_figures else ""))
        try:
            for name in ("summary.json", "summary.csv", "slowdowns.csv", "report.md"):
                p = run_dir / name
                if p.is_file():
                    print(f"  {name}: {p.stat().st_size} bytes")
            fig_dir = run_dir / "figures"
            if fig_dir.is_dir():
                figs = sorted(p.name for p in fig_dir.glob("*.png"))
                if figs:
                    print(f"  figures: {', '.join(figs)}")
        except OSError:
            pass
        if isinstance(summary, dict) and summary.get("warnings"):
            print(f"Warnings ({len(summary['warnings'])}):")
            for w in summary["warnings"][:15]:
                print(f"  - {w}")
    return 0


# ===========================================================================
# validate
# ===========================================================================


def cmd_validate(ctx: ConfigContext, logger, args, argv: list[str]) -> int:
    env = classify_environment()
    ensure_linux_runtime(env, ctx, "validate")
    guard = resolve_data_class(
        env,
        mode=getattr(args, "mode", "auto") or "auto",
        allow_dev_environment=bool(getattr(args, "allow_dev_environment", False)),
        ctx=ctx,
    )
    checks: list[dict] = []
    warnings: list[str] = list(guard.get("warnings") or [])
    for w in warnings:
        logger.warn(w)

    def add(name: str, ok: bool, detail: str, *, required: bool = True, category: str = "toolchain") -> None:
        checks.append({"name": name, "ok": bool(ok), "required": bool(required), "detail": str(detail), "category": category})

    add(
        "environment_classification",
        True,
        f"{env.get('environment_class')} (formal_eligible={env.get('formal_eligible')}); data_class={guard['data_class']}",
        required=True,
        category="environment",
    )
    add(
        "formal_guard",
        not guard.get("refusal", False),
        f"mode={guard.get('mode')} -> data_class={guard.get('data_class')} formal_data={guard.get('formal_data')}",
        required=True,
        category="environment",
    )

    tc = check_toolchain(
        ctx,
        need_kem=True,
        need_tls=True,
        need_memory=True,
        need_certs=True,
        check_harness_rpath=True,
    )
    for c in tc["checks"]:
        checks.append(
            {
                "name": c["name"],
                "ok": c["ok"],
                "required": c["required"],
                "detail": c["detail"],
                "category": "toolchain",
            }
        )

    # ---- certificate generation test ----------------------------------------
    cert_ok = False
    cert_detail = ""
    tmpdir = tempfile.mkdtemp(prefix="pqbench-validate-")
    try:
        certs_test = generate_certs(ctx, Path(tmpdir) / "certs", run_dir=None)
        cert_ok = True
        cert_detail = (
            f"ECDSA P-256 self-signed, {certs_test.get('signature_algorithm')}, "
            f"fingerprint {certs_test.get('fingerprint_sha256')[:16]}..., verify_ok={certs_test.get('verify_ok')}"
        )
    except PqbenchError as exc:
        cert_detail = f"{exc.message}: {exc.detail or ''}".strip()
    add("certificate_generation", cert_ok, cert_detail, required=True, category="certificate")

    # ---- live discovery convenience checks ----------------------------------
    kem_count = None
    tls_count = None
    tls_groups_live: list[str] = []
    tls_meta: dict = {}
    baseline_groups = [str(g) for g in (ctx.bench_section("tls", "baseline_groups", default=[]) or [])]
    if ctx.path("kem_bench").is_file():
        res = run_capture([str(ctx.path("kem_bench")), "--list"], env=ctx.child_env(), timeout=60)
        try:
            parsed = _extract_json(res.get("stdout") or "")
            kem_count = len(parsed) if isinstance(parsed, list) else len((parsed or {}).get("kems", []))
            add("kem_list_live", res.get("exit_code") == 0 and (kem_count or 0) > 0, f"{kem_count} enabled KEMs from kem_bench --list")
        except ValueError as exc:
            add("kem_list_live", False, f"kem_bench --list did not print valid JSON: {exc}")
    if ctx.path("tls_bench").is_file():
        res = run_capture(
            [
                str(ctx.path("tls_bench")),
                "--list-groups",
                "--provider-path",
                str(ctx.path("provider_lib_dir")),
                "--baseline",
                ",".join(baseline_groups),
            ],
            env=ctx.child_env(),
            timeout=60,
        )
        try:
            parsed = _extract_json(res.get("stdout") or "")
            if isinstance(parsed, dict):
                tls_groups_live = [str(g.get("group") or g.get("name")) for g in (parsed.get("groups") or []) if isinstance(g, dict)]
                tls_meta = parsed
            elif isinstance(parsed, list):
                tls_groups_live = [str(g.get("group") or g.get("name") if isinstance(g, dict) else g) for g in parsed]
            tls_count = len(tls_groups_live)
            missing_baselines = [b for b in baseline_groups if b not in tls_groups_live]
            add(
                "tls_groups_live",
                res.get("exit_code") == 0 and (tls_count or 0) > 0 and not missing_baselines,
                f"{tls_count} TLS groups from tls_bench --list-groups"
                + (f"; missing configured baselines: {missing_baselines}" if missing_baselines else ""),
            )
        except ValueError as exc:
            add("tls_groups_live", False, f"tls_bench --list-groups did not print valid JSON: {exc}")
        if tls_groups_live:
            missing_baselines = [b for b in baseline_groups if b not in tls_groups_live]
            if missing_baselines:
                add("baseline_groups_present", False, f"configured baselines missing from live group list: {missing_baselines}")
            else:
                add("baseline_groups_present", True, f"baseline groups present: {', '.join(baseline_groups)}")

    inv_path = inventory_path(ctx)
    inv_stale, stale_reasons = inventory_stale(ctx)
    inventory = None
    if inv_path.is_file():
        try:
            inventory = load_inventory(ctx, required=True)
        except PqbenchError as exc:
            add("inventory", False, f"{exc.message}: {exc.detail or ''}".strip(), required=False)
        if inventory is not None:
            inv_counts = inventory.get("counts") or {}
            detail = (
                f"{inv_path} (generated {inventory.get('generated_at_utc')}, profile {inventory.get('profile')}); "
                f"KEMs={inv_counts.get('kems_discovered')}, TLS groups={inv_counts.get('tls_groups_total')}"
            )
            if inv_stale:
                detail += "; stale: " + "; ".join(stale_reasons)
            add("inventory", True, detail, required=False)
            if inv_stale:
                warnings.append("inventory is stale: " + "; ".join(stale_reasons) + " (re-run ./pqbench discover)")
            # baseline smoke status from inventory
            baseline_problems: list[str] = []
            for b in baseline_groups:
                entry = get_group(inventory, b)
                if entry is None:
                    baseline_problems.append(f"{b}: not in inventory")
                    continue
                smoke = entry.get("smoke") or {}
                st = smoke.get("status") or "not_tested"
                if st in ("failed", "unsupported"):
                    baseline_problems.append(f"{b}: {st} ({smoke.get('reason')})")
            add(
                "baseline_smoke_status",
                not baseline_problems,
                "baseline groups ok/not tested" if not baseline_problems else "; ".join(baseline_problems),
                required=bool(baseline_problems),
                category="baseline",
            )
    else:
        add("inventory", False, f"missing: {inv_path} (run ./pqbench discover)", required=False)
        warnings.append("algorithm inventory missing; run ./pqbench discover to generate config/algorithms.yaml")

    # ---- optional smoke ------------------------------------------------------
    smoke_result: Optional[dict] = None
    if getattr(args, "smoke", False):
        smoke_tmp = tempfile.mkdtemp(prefix="pqbench-validate-smoke-")
        try:
            smoke_result = discover(
                ctx,
                logger,
                smoke=True,
                smoke_kem=True,
                smoke_tls=True,
                output=str(Path(smoke_tmp) / "algorithms.yaml"),
                report=str(Path(smoke_tmp) / "ALGORITHMS.md"),
                log_dir=str(Path(smoke_tmp) / "logs"),
                log_base=ctx.repo_root,
                run_id=f"validate-smoke-{compact_utc()}",
                env_info=env,
            )
            c = smoke_result.get("counts") or {}
            add(
                "smoke_kem",
                not smoke_result.get("failed_kems"),
                f"{c.get('kems_smoke_ok')} ok, {c.get('kems_smoke_failed')} failed",
                required=False,
                category="smoke",
            )
            add(
                "smoke_tls_baseline",
                not smoke_result.get("baseline_failed"),
                "baseline groups ok" if not smoke_result.get("baseline_failed") else "; ".join(
                    f"{b.get('group')}: {b.get('reason')}" for b in smoke_result["baseline_failed"]
                ),
                required=True,
                category="smoke",
            )
            add(
                "smoke_tls_groups",
                not smoke_result.get("failed_groups"),
                f"{c.get('tls_smoke_ok')} ok, {c.get('tls_smoke_failed')} failed",
                required=False,
                category="smoke",
            )
        finally:
            try:
                shutil.rmtree(smoke_tmp, ignore_errors=True)
            except OSError:
                pass

    required_failed = [c for c in checks if c["required"] and not c["ok"]]
    optional_failed = [c for c in checks if not c["required"] and not c["ok"]]
    baseline_failed = [c for c in checks if c["category"] in ("baseline", "smoke") and c["required"] and not c["ok"]]
    smoke_target_failed = [
        c for c in checks if c["name"] == "smoke_tls_groups" and not c["ok"]
    ] or [c for c in checks if c["name"] == "smoke_kem" and not c["ok"]]

    exit_code = 0
    if required_failed:
        if baseline_failed:
            exit_code = int(ExitCode.BASELINE)
        else:
            exit_code = int(ExitCode.ENV)
    elif smoke_target_failed:
        exit_code = int(ExitCode.TARGET)

    rows = [
        (
            c["category"],
            c["name"],
            "PASS" if c["ok"] else ("FAIL" if c["required"] else "warn"),
            c["detail"][:110],
        )
        for c in checks
    ]
    text = format_table(["Category", "Check", "Result", "Detail"], rows)
    lines = [text, ""]
    lines.append(f"Environment: {env.get('environment_class')} -> data_class={guard['data_class']} (formal_data={guard['formal_data']})")
    if warnings:
        lines.append("Warnings:")
        for w in warnings:
            lines.append(f"  - {w}")
    lines.append(f"Summary: {len(checks)} checks, {len(required_failed)} required failed, {len(optional_failed)} optional failed")
    lines.append(f"Exit code: {exit_code}")
    payload = {
        "command": "validate",
        "exit_code": exit_code,
        "environment": env,
        "data_class": guard["data_class"],
        "formal_data": guard["formal_data"],
        "checks": checks,
        "required_failed": [c["name"] for c in required_failed],
        "optional_failed": [c["name"] for c in optional_failed],
        "warnings": warnings,
        "toolchain_versions": tc.get("versions"),
        "inventory": {
            "path": str(inv_path),
            "present": inv_path.is_file(),
            "stale": inv_stale,
            "stale_reasons": stale_reasons,
        },
        "smoke": {
            "ran": smoke_result is not None,
            "counts": (smoke_result or {}).get("counts"),
            "baseline_failed": (smoke_result or {}).get("baseline_failed"),
            "failed_groups": (smoke_result or {}).get("failed_groups"),
            "failed_kems": (smoke_result or {}).get("failed_kems"),
            "logs_dir": (smoke_result or {}).get("logs_dir"),
        }
        if smoke_result
        else {"ran": False},
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        print("\n".join(lines))
    return exit_code
