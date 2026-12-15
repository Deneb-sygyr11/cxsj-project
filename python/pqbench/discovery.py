"""Dynamic discovery: liboqs KEMs + provider TLS groups, smoke tests, inventory.

``discover`` flow:

1. ``kem_bench --list`` (liboqs enabled KEMs with sizes),
2. ``tls_bench --list-groups`` (provider TLS-GROUP capabilities + configured baselines),
3. merge with ``config/algorithms.overrides.yaml`` (+ optional local overrides),
4. smoke: KEM self-test per discovered KEM, one real TLS handshake per benchmark
   group (baseline first),
5. write ``config/algorithms.yaml`` and ``docs/ALGORITHMS.md`` plus raw logs.

Smoke failures are recorded per target and gate the expensive timing runs; a
failed baseline is a hard failure (exit 4 for ``discover``/``validate``).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Mapping, Optional

from . import __version__
from .certs import generate_certs
from .config import ConfigContext
from .env import check_affinity, classify_environment, require_binaries
from .errors import ExitCode, PqbenchError
from .inventory import (
    _compute_counts,
    _normalize_tls_list,
    build_inventory,
    inventory_groups,
    inventory_kems,
    inventory_path,
    load_inventory,
    mark_smoke_failure,
    render_algorithms_md,
    save_inventory,
    tls_group_cli_meta,
)
from .tls_pair import run_tls_pair
from .util import (
    atomic_write_json,
    atomic_write_text,
    compact_utc,
    iso_utc,
    load_jsonl,
    relpath_str,
    run_capture,
    safe_component,
    utc_now,
)


def _tail(text: Any, limit: int = 600) -> str:
    s = str(text or "").strip()
    return s if len(s) <= limit else s[: limit - 3] + "..."


def _extract_json(text: str) -> Any:
    """Parse a JSON document from stdout, tolerating leading/trailing noise."""
    s = (text or "").strip()
    if not s:
        raise ValueError("empty stdout")
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start = s.find(open_ch)
        end = s.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(s[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("no JSON document found in stdout")


def _rel_or_abs(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except (ValueError, OSError):
        return str(path)


def _list_cmd(
    ctx: ConfigContext,
    logger,
    *,
    label: str,
    cmd: list[str],
    log_dir: Path,
    timeout: float = 60.0,
) -> dict:
    """Run a listing command, persist raw stdout/stderr/meta, parse JSON."""
    raw_path = log_dir / f"{label}.stdout.json"
    err_path = log_dir / f"{label}.stderr.log"
    meta_path = log_dir / f"{label}.meta.json"
    res = run_capture(cmd, env=ctx.child_env(), timeout=timeout)
    stdout = res.get("stdout") or ""
    stderr = res.get("stderr") or ""
    atomic_write_text(raw_path, stdout)
    atomic_write_text(err_path, stderr)
    meta = {
        "label": label,
        "command": cmd,
        "exit_code": res.get("exit_code"),
        "timed_out": res.get("timed_out"),
        "started_utc": res.get("started_utc"),
        "finished_utc": res.get("finished_utc"),
        "duration_ms": res.get("duration_ms"),
        "stdout_log": _rel_or_abs(raw_path, ctx.repo_root),
        "stderr_log": _rel_or_abs(err_path, ctx.repo_root),
        "error": res.get("error"),
        "stdout_bytes": len(stdout),
        "stderr_bytes": len(stderr),
    }
    atomic_write_json(meta_path, meta)
    if res.get("timed_out") or res.get("exit_code") != 0:
        raise PqbenchError(
            f"discovery step {label!r} failed (exit {res.get('exit_code')})",
            ExitCode.ENV,
            detail=(
                f"command: {' '.join(cmd)}\n"
                f"error: {res.get('error')}\n"
                f"stderr: {_tail(stderr)}\n"
                f"raw logs: {raw_path} / {err_path}"
            ),
            hint="verify the harness binaries and pinned provider (./pqbench validate)",
        )
    try:
        parsed = _extract_json(stdout)
    except ValueError as exc:
        raise PqbenchError(
            f"discovery step {label!r} did not print valid JSON: {exc}",
            ExitCode.ENV,
            detail=f"command: {' '.join(cmd)}\nstdout: {_tail(stdout)}\nstderr: {_tail(stderr)}",
            hint="harness --list / --list-groups must print JSON on stdout only (diagnostics on stderr)",
        ) from exc
    return {
        "parsed": parsed,
        "meta": meta,
        "raw_path": raw_path,
        "err_path": err_path,
        "stdout": stdout,
        "stderr": stderr,
    }


def _tool_version(ctx: ConfigContext, binary: Path) -> dict:
    res = run_capture([str(binary), "--version"], env=ctx.child_env(), timeout=15)
    text = ((res.get("stdout") or "") + " " + (res.get("stderr") or "")).strip()
    return {
        "exit_code": res.get("exit_code"),
        "output": _tail(text, 300),
        "sha256": None,
    }


def _smoke_kem_one(
    ctx: ConfigContext,
    logger,
    *,
    name: str,
    family: str,
    smoke_dir: Path,
    run_id: str,
    env_class: str,
    baseline_dir: Path,
) -> dict:
    """Run one ``kem_bench --self-test --single-algorithm`` smoke process."""
    d = smoke_dir / safe_component(name)
    d.mkdir(parents=True, exist_ok=True)
    jsonl = d / "smoke.jsonl"
    proc = d / "smoke.process.json"
    out_log = d / "stdout.log"
    err_log = d / "stderr.log"
    cmd = [
        str(ctx.path("kem_bench")),
        "--self-test",
        "--single-algorithm",
        "--algorithm",
        name,
        "--jsonl",
        str(jsonl),
        "--process-json",
        str(proc),
        "--run-id",
        f"{run_id}-smoke",
        "--profile",
        ctx.profile_name,
        "--environment-class",
        env_class,
        "--tool-version",
        ctx.tool_version,
        "--family",
        family or "unknown",
        "--category",
        "pure_pq",
        "--group",
        "",
    ]
    started = utc_now()
    res = run_capture(cmd, env=ctx.child_env(), timeout=90.0)
    finished = utc_now()
    atomic_write_text(out_log, res.get("stdout") or "")
    atomic_write_text(err_log, res.get("stderr") or "")
    records, jsonl_errors = load_jsonl(jsonl) if jsonl.exists() else ([], [])
    validation = next((r for r in records if r.get("record_type") == "validation"), None)
    proc_obj = None
    if proc.is_file():
        try:
            proc_obj = json.loads(proc.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            proc_obj = None
    checks = (validation or {}).get("checks") if isinstance(validation, dict) else None
    validation_ok = bool(
        isinstance(validation, dict)
        and validation.get("ok") is True
        and validation.get("status") in (None, "ok")
        and (not isinstance(checks, dict) or all(bool(v) for v in checks.values()))
    )
    ok = res.get("exit_code") == 0 and not res.get("timed_out") and validation_ok
    reason: Optional[str] = None
    if res.get("timed_out"):
        reason = "kem_bench --self-test timed out after 90s"
    elif res.get("exit_code") != 0:
        parts = []
        if isinstance(validation, dict) and (validation.get("error") or validation.get("status")):
            parts.append(f"validation status={validation.get('status')} error={validation.get('error')}")
        if isinstance(proc_obj, dict) and proc_obj.get("error"):
            parts.append(f"process error={proc_obj.get('error')}")
        if not parts:
            parts.append(f"exit code {res.get('exit_code')}")
        if res.get("stderr"):
            parts.append("stderr: " + _tail(res.get("stderr"), 240))
        reason = "; ".join(parts)
    elif not validation_ok:
        if jsonl_errors:
            reason = "validation record unreadable: " + "; ".join(jsonl_errors[:2])
        elif validation is None:
            reason = "no validation record emitted by --self-test"
        else:
            reason = f"validation record not ok (ok={validation.get('ok')}, status={validation.get('status')})"
    else:
        try:
            base_rel = _rel_or_abs(baseline_dir, ctx.repo_root)
        except Exception:
            base_rel = str(baseline_dir)
    smoke = {
        "status": "ok" if ok else "failed",
        "ran": True,
        "stage": "discovery_smoke",
        "exit_code": res.get("exit_code"),
        "timed_out": bool(res.get("timed_out")),
        "duration_ms": round((finished - started).total_seconds() * 1000.0, 2),
        "validation_ok": validation_ok,
        "validation_present": validation is not None,
        "reason": reason,
        "error": reason,
        "command": cmd,
        "log_dir": _rel_or_abs(d, ctx.repo_root),
        "jsonl": _rel_or_abs(jsonl, ctx.repo_root),
        "process_json": _rel_or_abs(proc, ctx.repo_root),
        "stdout_log": _rel_or_abs(out_log, ctx.repo_root),
        "stderr_log": _rel_or_abs(err_log, ctx.repo_root),
        "checked_at_utc": iso_utc(finished),
    }
    # A validation record is small; keep a compact copy for evidence.
    if isinstance(validation, dict):
        smoke["validation"] = {
            k: validation.get(k)
            for k in ("ok", "status", "error", "checks", "public_key_bytes", "secret_key_bytes", "ciphertext_bytes", "shared_secret_bytes")
            if k in validation
        }
    return smoke


def _smoke_tls_one(
    ctx: ConfigContext,
    logger,
    *,
    group_entry: Mapping[str, Any],
    scenario: Mapping[str, Any],
    certs: Mapping[str, Any],
    affinity: Mapping[str, Any],
    smoke_dir: Path,
    run_id: str,
    env_class: str,
) -> dict:
    """Run one real TLS handshake pair for a group (smoke)."""
    group = str(group_entry.get("group"))
    d = smoke_dir / safe_component(group)
    out_dir = d / "raw"
    log_dir = d / "logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    idle_ms = min(int(tls_cfg.get("server_idle_timeout_ms") or 15000), 4000)
    ready_s = min(float(tls_cfg.get("server_ready_timeout_s") or 20), 10.0)
    started = utc_now()
    try:
        pair = run_tls_pair(
            ctx,
            group_meta=tls_group_cli_meta(group_entry),
            scenario=scenario,
            scenario_id=str(scenario.get("id")),
            certs=certs,
            out_dir=out_dir,
            log_dir=log_dir,
            prefix="smoke",
            handshakes=1,
            warmup=0,
            run_id=f"{run_id}-smoke",
            env_class=env_class,
            affinity=affinity,
            memory_probe=False,
            rss_trace=False,
            idle_timeout_ms=idle_ms,
            server_ready_timeout_s=ready_s,
            write_failure_json=True,
            failure_stage="discovery_smoke",
        )
    except PqbenchError:
        raise
    except Exception as exc:  # defensive: never let one group abort discovery
        logger.warn(f"TLS smoke for {group} raised unexpectedly: {exc}")
        pair = {
            "pair_ok": False,
            "status": "failed",
            "orchestrator_failures": [{"stage": "smoke_exception", "reason": str(exc)}],
            "pair": {"attempts": 0, "attempts_ok": 0, "failed": 0, "first_error": str(exc)},
            "server": {},
            "client": {},
            "duration_ms": None,
            "files": {},
            "failure_json": None,
        }
    finished = utc_now()
    pair_info = pair.get("pair") or {}
    orch = pair.get("orchestrator_failures") or []
    attempts = int(pair_info.get("attempts") or 0)
    failed_attempts = int(pair_info.get("failed") or 0)
    ok = bool(pair.get("pair_ok")) and attempts >= 1 and failed_attempts == 0
    reason: Optional[str] = None
    if not ok:
        if orch:
            reason = "; ".join(f"{f.get('stage')}: {f.get('reason')}" for f in orch)
        elif pair_info.get("first_error"):
            reason = str(pair_info.get("first_error"))
        elif failed_attempts:
            reason = f"{failed_attempts}/{attempts} smoke handshake attempts failed"
        else:
            reason = f"smoke pair failed (client exit {pair.get('client', {}).get('exit_code')}, server exit {pair.get('server', {}).get('exit_code')})"
    failure_statuses = pair_info.get("failure_statuses") or {}
    status = "ok" if ok else "failed"
    if not ok and failure_statuses and set(failure_statuses) <= {"unsupported", "key_share_too_large", "large_message"}:
        status = "unsupported"
    smoke = {
        "status": status,
        "ran": True,
        "stage": "discovery_smoke",
        "reason": reason,
        "error": reason,
        "attempts": attempts,
        "attempts_ok": int(pair_info.get("attempts_ok") or 0),
        "failed_attempts": failed_attempts,
        "failure_statuses": failure_statuses,
        "client_exit_code": pair.get("client", {}).get("exit_code"),
        "server_exit_code": pair.get("server", {}).get("exit_code"),
        "exit_code": pair.get("client", {}).get("exit_code"),
        "duration_ms": pair.get("duration_ms"),
        "wall_ms": round((finished - started).total_seconds() * 1000.0, 2),
        "log_dir": _rel_or_abs(d, ctx.repo_root),
        "client_jsonl": pair.get("client", {}).get("jsonl"),
        "server_jsonl": pair.get("server", {}).get("jsonl"),
        "client_process_json": pair.get("client", {}).get("process_json"),
        "server_process_json": pair.get("server", {}).get("process_json"),
        "client_log": pair.get("client", {}).get("log"),
        "server_log": pair.get("server", {}).get("log"),
        "failure_json": pair.get("failure_json"),
        "command": {"server": pair.get("server", {}).get("command"), "client": pair.get("client", {}).get("command")},
        "checked_at_utc": iso_utc(finished),
    }
    return smoke


def discover(
    ctx: ConfigContext,
    logger,
    *,
    smoke: bool = True,
    smoke_kem: Optional[bool] = None,
    smoke_tls: Optional[bool] = None,
    output: Optional[str] = None,
    report: Optional[str] = None,
    log_dir: Optional[str] = None,
    log_base: Optional[Path] = None,
    run_id: Optional[str] = None,
    env_info: Optional[Mapping[str, Any]] = None,
    strict: bool = False,
) -> dict:
    """Run discovery and write the inventory.  Returns a result dict."""
    disc_cfg = ctx.bench_section("discovery", default={}) or {}
    want_kem_smoke = smoke and (bool(disc_cfg.get("smoke_kems", True)) if smoke_kem is None else bool(smoke_kem))
    want_tls_smoke = smoke and (bool(disc_cfg.get("smoke_groups", True)) if smoke_tls is None else bool(smoke_tls))
    env = dict(env_info) if env_info is not None else classify_environment()
    env_class = str(env.get("environment_class") or "unknown")
    run_id = run_id or f"discover-{compact_utc()}"

    # ---- required binaries --------------------------------------------------
    require_binaries(
        ctx,
        need_kem=True,
        need_tls=True,
        need_memory=False,
        need_certs=want_tls_smoke,
        need_provider=True,
        what="discovery",
    )

    started = utc_now()
    # ---- log directory ------------------------------------------------------
    if log_dir:
        logs_path = Path(str(log_dir)).expanduser()
        if not logs_path.is_absolute():
            logs_path = Path.cwd() / logs_path
        logs_path = logs_path.resolve()
        smoke_log_dir = logs_path
    else:
        logs_path = ctx.path("discovery_logs_dir") / compact_utc()
        smoke_log_dir = logs_path
    smoke_log_dir.mkdir(parents=True, exist_ok=True)
    log_base_path = Path(log_base) if log_base is not None else ctx.repo_root
    logs_rel = _rel_or_abs(smoke_log_dir, log_base_path)
    logs_rel_repo = _rel_or_abs(smoke_log_dir, ctx.repo_root)

    warnings: list[str] = []
    logger.section("Discovery: enumerating liboqs KEMs and provider TLS groups")
    logger.info(f"discovery logs: {smoke_log_dir}")
    # Previous inventory (used to carry known smoke results when smoke is
    # disabled, so `discover --no-smoke` never turns verified targets into
    # untested/failed entries in reports).
    prev_inv: Optional[dict] = None
    try:
        prev_inv = load_inventory(ctx, path=str(inventory_path(ctx, output)), required=False)
    except PqbenchError:
        prev_inv = None

    # ---- 1. KEM list ---------------------------------------------------------
    kem_cmd = [str(ctx.path("kem_bench")), "--list"]
    kem_res = _list_cmd(ctx, logger, label="kem_list", cmd=kem_cmd, log_dir=smoke_log_dir)
    kem_parsed = kem_res["parsed"]
    kem_entries = kem_parsed if isinstance(kem_parsed, list) else (
        kem_parsed.get("kems") if isinstance(kem_parsed, dict) else []
    )
    kem_count = len(kem_entries) if isinstance(kem_entries, list) else 0
    logger.info(f"liboqs KEM list: {kem_count} enabled KEMs")

    # ---- 2. TLS group list ---------------------------------------------------
    baseline_groups = [str(g) for g in (ctx.bench_section("tls", "baseline_groups", default=[]) or [])]
    primary_baseline = ctx.bench_section("tls", "primary_baseline", default=None)
    tls_list_cmd = [
        str(ctx.path("tls_bench")),
        "--list-groups",
        "--provider-path",
        str(ctx.path("provider_lib_dir")),
        "--baseline",
        ",".join(baseline_groups),
    ]
    tls_res = _list_cmd(ctx, logger, label="tls_groups", cmd=tls_list_cmd, log_dir=smoke_log_dir)
    tls_norm = _normalize_tls_list(tls_res["parsed"])
    tls_groups_discovered = tls_norm["groups"]
    tls_meta = tls_norm["meta"]
    logger.info(f"provider TLS groups: {len(tls_groups_discovered)} entries (incl. configured baselines)")

    # ---- 3. tool versions ----------------------------------------------------
    tool_versions = {
        "kem_bench": _tool_version(ctx, ctx.path("kem_bench")),
        "tls_bench": _tool_version(ctx, ctx.path("tls_bench")),
        "tls_list_meta": {
            "tool_version": tls_meta.get("tool_version"),
            "openssl_version": tls_meta.get("openssl_version"),
            "providers": tls_meta.get("providers"),
            "counts": tls_meta.get("counts"),
            "baselines": tls_meta.get("baselines"),
        },
        "pqbench": __version__,
    }

    discovery_meta: dict[str, Any] = {
        "started_utc": iso_utc(started),
        "generated_at_utc": iso_utc(),
        "run_id": run_id,
        "environment_class": env_class,
        "logs_dir": logs_rel,
        "logs_dir_repo_relative": logs_rel_repo,
        "logs_dir_abs": str(smoke_log_dir),
        "smoke": {
            "kems": bool(want_kem_smoke),
            "groups": bool(want_tls_smoke),
            "kem_mode": "self_test",
            "tls_warmup": 0,
            "tls_handshakes": 1,
            "quick_smoke_iterations": disc_cfg.get("quick_smoke_iterations", 1),
            "quick_smoke_time_budget_s": disc_cfg.get("quick_smoke_time_budget_s"),
        },
        "sources": {
            "kem_list": {
                "command": kem_cmd,
                "exit_code": kem_res["meta"].get("exit_code"),
                "count": kem_count,
                "raw_log": _rel_or_abs(kem_res["raw_path"], ctx.repo_root),
                "stderr_log": _rel_or_abs(kem_res["err_path"], ctx.repo_root),
                "meta_log": _rel_or_abs(smoke_log_dir / "kem_list.meta.json", ctx.repo_root),
            },
            "tls_groups": {
                "command": tls_list_cmd,
                "exit_code": tls_res["meta"].get("exit_code"),
                "count": len(tls_groups_discovered),
                "raw_log": _rel_or_abs(tls_res["raw_path"], ctx.repo_root),
                "stderr_log": _rel_or_abs(tls_res["err_path"], ctx.repo_root),
                "meta_log": _rel_or_abs(smoke_log_dir / "tls_groups.meta.json", ctx.repo_root),
                "provider_counts": tls_meta.get("counts"),
            },
        },
        "baseline_groups": baseline_groups,
        "primary_baseline": primary_baseline,
        "tool_versions": tool_versions,
    }

    # ---- 4. build inventory (pre-smoke) -------------------------------------
    inv = build_inventory(
        ctx,
        kem_list=kem_parsed,
        tls_list=tls_res["parsed"],
        discovery_meta=discovery_meta,
        warnings=warnings,
    )
    inv["run_id"] = run_id

    # ---- 5. smoke tests ------------------------------------------------------
    affinity = check_affinity(ctx, strict_affinity=False)
    if affinity.get("warnings"):
        for w in affinity["warnings"]:
            warnings.append(f"affinity: {w}")
            logger.warn(f"affinity: {w}")

    failed_kems: list[dict] = []
    failed_groups: list[dict] = []
    baseline_failed: list[dict] = []
    smoke_section: dict[str, Any] = {
        "kems": {"ran": False, "ok": 0, "failed": 0},
        "groups": {"ran": False, "ok": 0, "failed": 0},
    }
    if want_kem_smoke:
        logger.section(f"Discovery: KEM self-test smoke ({sum(1 for k in inventory_kems(inv) if k.get('discovered'))} KEMs)")
        smoke_dir = smoke_log_dir / "smoke" / "kem"
        smoke_dir.mkdir(parents=True, exist_ok=True)
        kem_smoke_ok = 0
        for entry in inventory_kems(inv):
            name = entry.get("name")
            if not entry.get("discovered"):
                continue
            sm = _smoke_kem_one(
                ctx,
                logger,
                name=name,
                family=str(entry.get("family") or "unknown"),
                smoke_dir=smoke_dir,
                run_id=run_id,
                env_class=env_class,
                baseline_dir=ctx.repo_root,
            )
            inv["kems"][name]["smoke"] = sm
            if sm["status"] == "ok":
                inv["kems"][name]["status"] = "ok"
                inv["kems"][name]["failure_reason"] = None
                kem_smoke_ok += 1
                logger.debug(f"KEM smoke ok: {name}")
            else:
                inv["kems"][name]["status"] = "failed"
                inv["kems"][name]["failure_reason"] = sm.get("reason")
                failed_kems.append({"name": name, "reason": sm.get("reason"), "stage": "discovery_smoke", "exit_code": sm.get("exit_code")})
                logger.warn(f"KEM smoke FAILED: {name}: {sm.get('reason')}")
        smoke_section["kems"] = {
            "ran": True,
            "ok": kem_smoke_ok,
            "failed": len(failed_kems),
            "log_dir": _rel_or_abs(smoke_dir, ctx.repo_root),
            "mode": "self_test",
        }
        logger.info(f"KEM smoke: {kem_smoke_ok} ok, {len(failed_kems)} failed")
    else:
        prev_kems = (prev_inv or {}).get("kems") or {}
        carried = 0
        carried_failed = 0
        for entry in inventory_kems(inv):
            name = entry["name"]
            if not entry.get("discovered"):
                continue
            old = ((prev_kems.get(name) or {}).get("smoke") or {}) if isinstance(prev_kems.get(name), dict) else {}
            if old.get("ran") and old.get("status") in ("ok", "failed", "unsupported"):
                sm = dict(old)
                sm["carried_over"] = True
                # Preserve the original source of the evidence across repeated
                # carry-overs (chain provenance), and remember the immediate hop.
                sm["carried_over_from_utc"] = old.get("carried_over_from_utc") or (prev_inv or {}).get("generated_at_utc")
                sm["carried_over_from_run_id"] = old.get("carried_over_from_run_id") or (prev_inv or {}).get("run_id")
                sm["last_carried_over_via_run_id"] = (prev_inv or {}).get("run_id")
                inv["kems"][name]["smoke"] = sm
                if sm["status"] == "ok":
                    inv["kems"][name]["status"] = "ok"
                    inv["kems"][name]["failure_reason"] = None
                else:
                    inv["kems"][name]["status"] = sm["status"]
                    inv["kems"][name]["failure_reason"] = sm.get("reason")
                    failed_kems.append(
                        {
                            "name": name,
                            "reason": sm.get("reason"),
                            "stage": "discovery_smoke",
                            "exit_code": sm.get("exit_code"),
                            "carried_over": True,
                        }
                    )
                    carried_failed += 1
                carried += 1
            else:
                inv["kems"][entry["name"]]["smoke"] = {
                    "status": "not_tested",
                    "ran": False,
                    "reason": "smoke tests disabled for this discovery run",
                }
        smoke_section["kems"] = {
            "ran": False,
            "ok": carried - carried_failed,
            "failed": carried_failed,
            "carried_over": carried,
            "reason": "KEM smoke not run (disabled); prior results carried over where available",
        }
        if carried:
            logger.info(f"KEM smoke: skipped; carried over previous smoke results for {carried} KEMs ({carried_failed} failed)")
        else:
            logger.info("KEM smoke: skipped (--no-smoke or discovery.smoke_kems=false)")

    if want_tls_smoke:
        logger.section("Discovery: TLS handshake smoke (one real handshake per benchmark group, baseline first)")
        tls_smoke_dir = smoke_log_dir / "smoke" / "tls"
        tls_smoke_dir.mkdir(parents=True, exist_ok=True)
        cert_dir = smoke_log_dir / "certs"
        certs_meta = generate_certs(ctx, cert_dir, run_dir=None)
        certs = {
            "cert_abs": str(cert_dir / "cert.pem"),
            "key_abs": str(cert_dir / "key.pem"),
            "cert_path": certs_meta.get("cert_path"),
            "key_path": certs_meta.get("key_path"),
            "fingerprint_sha256": certs_meta.get("fingerprint_sha256"),
        }
        discovery_meta["smoke_certs"] = {
            "cert_dir": _rel_or_abs(cert_dir, ctx.repo_root),
            "fingerprint_sha256": certs_meta.get("fingerprint_sha256"),
            "signature_algorithm": certs_meta.get("signature_algorithm"),
        }
        scenarios = ctx.scenarios()
        loop_scenario = next((s for s in scenarios if s.get("mode") == "loopback"), None)
        if loop_scenario is None:
            raise PqbenchError("no loopback RTT scenario configured; cannot run TLS smoke", ExitCode.USAGE)
        groups_to_smoke = [g for g in inventory_groups(inv) if g.get("benchmark")]
        baseline_set = set(baseline_groups)
        tls_smoke_ok = 0
        for idx, entry in enumerate(groups_to_smoke, 1):
            gname = str(entry.get("group"))
            logger.info(f"TLS smoke [{idx}/{len(groups_to_smoke)}]: {gname}")
            sm = _smoke_tls_one(
                ctx,
                logger,
                group_entry=entry,
                scenario=loop_scenario,
                certs=certs,
                affinity=affinity,
                smoke_dir=tls_smoke_dir,
                run_id=run_id,
                env_class=env_class,
            )
            inv["groups"][gname]["smoke"] = sm
            if sm["status"] == "ok":
                inv["groups"][gname]["status"] = "ok"
                inv["groups"][gname]["failure_reason"] = None
                tls_smoke_ok += 1
            else:
                inv["groups"][gname]["status"] = sm["status"]
                inv["groups"][gname]["failure_reason"] = sm.get("reason")
                rec = {"group": gname, "status": sm["status"], "reason": sm.get("reason"), "stage": "discovery_smoke"}
                failed_groups.append(rec)
                if gname in baseline_set:
                    baseline_failed.append(rec)
                logger.warn(f"TLS smoke FAILED: {gname}: {sm.get('reason')}")
        smoke_section["groups"] = {
            "ran": True,
            "ok": tls_smoke_ok,
            "failed": len(failed_groups),
            "log_dir": _rel_or_abs(tls_smoke_dir, ctx.repo_root),
            "scenario": loop_scenario.get("id"),
            "warmup": 0,
            "handshakes": 1,
        }
        logger.info(f"TLS smoke: {tls_smoke_ok} ok, {len(failed_groups)} failed")
    else:
        prev_groups = (prev_inv or {}).get("groups") or {}
        carried = 0
        carried_failed = 0
        baseline_set = set(baseline_groups)
        for entry in inventory_groups(inv):
            gname = entry["group"]
            if not entry.get("benchmark"):
                continue
            old = ((prev_groups.get(gname) or {}).get("smoke") or {}) if isinstance(prev_groups.get(gname), dict) else {}
            if old.get("ran") and old.get("status") in ("ok", "failed", "unsupported"):
                sm = dict(old)
                sm["carried_over"] = True
                sm["carried_over_from_utc"] = old.get("carried_over_from_utc") or (prev_inv or {}).get("generated_at_utc")
                sm["carried_over_from_run_id"] = old.get("carried_over_from_run_id") or (prev_inv or {}).get("run_id")
                sm["last_carried_over_via_run_id"] = (prev_inv or {}).get("run_id")
                inv["groups"][gname]["smoke"] = sm
                if sm["status"] == "ok":
                    inv["groups"][gname]["status"] = "ok"
                    inv["groups"][gname]["failure_reason"] = None
                else:
                    inv["groups"][gname]["status"] = sm["status"]
                    inv["groups"][gname]["failure_reason"] = sm.get("reason")
                    rec = {
                        "group": gname,
                        "status": sm["status"],
                        "reason": sm.get("reason"),
                        "stage": "discovery_smoke",
                        "carried_over": True,
                    }
                    failed_groups.append(rec)
                    if gname in baseline_set:
                        baseline_failed.append(rec)
                    carried_failed += 1
                carried += 1
            else:
                inv["groups"][gname]["smoke"] = {
                    "status": "not_tested",
                    "ran": False,
                    "reason": "smoke tests disabled for this discovery run",
                }
        smoke_section["groups"] = {
            "ran": False,
            "ok": carried - carried_failed,
            "failed": carried_failed,
            "carried_over": carried,
            "reason": "TLS smoke not run (disabled); prior results carried over where available",
        }
        if carried:
            logger.info(f"TLS smoke: skipped; carried over previous smoke results for {carried} groups ({carried_failed} failed)")
        else:
            logger.info("TLS smoke: skipped (--no-smoke or discovery.smoke_groups=false)")

    # ---- 6. finalize inventory ----------------------------------------------
    finished = utc_now()
    counts = _compute_counts(inv["kems"], inv["groups"], baseline_groups)
    discovery_meta.update(
        {
            "finished_utc": iso_utc(finished),
            "duration_s": round((finished - started).total_seconds(), 3),
            "smoke": {**discovery_meta.get("smoke", {}), **smoke_section},
            "baseline_groups": baseline_groups,
            "primary_baseline": primary_baseline,
            "baseline_failed": baseline_failed,
            "failed_kems": failed_kems,
            "failed_groups": failed_groups,
            "warnings": warnings,
            "counts": counts,
            "tool_versions": tool_versions,
            "affinity": affinity,
        }
    )
    inv["discovery"] = discovery_meta
    inv["counts"] = counts
    inv["warnings"] = warnings
    inv["generated_at_utc"] = iso_utc(finished)

    out_path = inventory_path(ctx, output)
    report_path = Path(str(report)).expanduser() if report else (ctx.repo_root / "docs" / "ALGORITHMS.md")
    if not report_path.is_absolute():
        report_path = Path.cwd() / report_path
    report_path = report_path.resolve()
    save_inventory(inv, out_path)
    md = render_algorithms_md(inv)
    atomic_write_text(report_path, md)
    inv["_path"] = str(out_path)
    inv["_report_path"] = str(report_path)
    atomic_write_json(smoke_log_dir / "discovery.summary.json", {k: v for k, v in inv.items() if not k.startswith("_")})

    # Audit log line
    try:
        with (smoke_log_dir / "discovery.log").open("a", encoding="utf-8") as fh:
            fh.write(
                f"{iso_utc(finished)} discovery run_id={run_id} profile={ctx.profile_name} "
                f"env={env_class} kems={counts.get('kems_discovered')} groups={counts.get('tls_groups_total')} "
                f"kems_failed={counts.get('kems_smoke_failed')} groups_failed={counts.get('tls_smoke_failed')} "
                f"baseline_failed={[b.get('group') for b in baseline_failed]}\n"
            )
    except OSError:
        pass

    result = {
        "inventory": inv,
        "inventory_path": str(out_path),
        "report_path": str(report_path),
        "logs_dir": str(smoke_log_dir),
        "logs_dir_rel": logs_rel,
        "run_id": run_id,
        "environment_class": env_class,
        "counts": counts,
        "baseline_groups": baseline_groups,
        "primary_baseline": primary_baseline,
        "baseline_failed": baseline_failed,
        "failed_kems": failed_kems,
        "failed_groups": failed_groups,
        "warnings": warnings,
        "smoke": smoke_section,
        "tool_versions": tool_versions,
        "started_utc": iso_utc(started),
        "finished_utc": iso_utc(finished),
        "duration_s": round((finished - started).total_seconds(), 3),
    }
    if baseline_failed:
        result["exit_code"] = ExitCode.BASELINE
    elif strict and (failed_kems or failed_groups):
        result["exit_code"] = ExitCode.TARGET
    else:
        result["exit_code"] = ExitCode.OK
    return result


def discover_exit_code(result: Mapping[str, Any], *, strict: bool = False) -> int:
    """Exit code for a discovery result (baseline 4, strict target failures 5)."""
    if result.get("baseline_failed"):
        return int(ExitCode.BASELINE)
    if strict and (result.get("failed_kems") or result.get("failed_groups")):
        return int(ExitCode.TARGET)
    return int(ExitCode.OK)
