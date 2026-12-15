"""TLS benchmark runner: scenarios, baseline-first ordering, memory probes, long run.

For each selected RTT scenario (0 ms loopback, 50 ms netem netns):

* actual RTT is measured with ``ping`` (never assumed),
* baseline group runs first (x25519 by default), then the other selected groups,
* each group gets its own server/client process pair pinned to the configured
  CPUs (``taskset``) at the same placement across groups,
* the heap probe (LD_PRELOAD libmemcount, 0 ms) and the long-run RSS trace run
  in separate process pairs after timing,
* netem namespaces are torn down after the scenario, also on failure.

Smoke-failed/invalid targets are skipped and carried into ``target_failures``
(never hidden, never given fabricated data).  Orchestrator-level failures are
written to ``failure.json``; handshake-level failures stay in the raw JSONL for
the aggregation layer.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from .certs import generate_certs
from .config import ConfigContext, scenario_required
from .env import check_affinity, require_binaries
from .errors import ExitCode, PqbenchError
from .inventory import (
    get_group,
    inventory_groups,
    is_smoke_failed,
    smoke_status,
    tls_group_cli_meta,
)
from .netem import prepare_scenario, teardown_scenario
from .tls_pair import run_tls_pair
from .util import iso_utc, relpath_str, utc_now


def _effective_tls_settings(
    ctx: ConfigContext,
    group: str,
    *,
    cli_warmup: Optional[int],
    cli_iterations: Optional[int],
    cli_time_budget: Optional[float],
) -> dict:
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    per_group = (tls_cfg.get("per_group") or {}).get(group) or {}
    if not isinstance(per_group, dict):
        per_group = {}
    warmup = cli_warmup if cli_warmup is not None else per_group.get("warmup", tls_cfg.get("warmup", 2))
    iterations = cli_iterations if cli_iterations is not None else per_group.get("iterations", tls_cfg.get("iterations", 10))
    return {
        "warmup": int(warmup),
        "iterations": int(iterations),
        "per_group_override": bool(per_group),
        "time_budget_s": cli_time_budget if cli_time_budget is not None else per_group.get("time_budget_s", tls_cfg.get("time_budget_s")),
    }


def _compact_pair(pair: Mapping[str, Any]) -> dict:
    out: dict[str, Any] = {
        "status": pair.get("status"),
        "pair_ok": pair.get("pair_ok"),
        "attempts": (pair.get("pair") or {}).get("attempts"),
        "attempts_ok": (pair.get("pair") or {}).get("attempts_ok"),
        "failed": (pair.get("pair") or {}).get("failed"),
        "first_error": (pair.get("pair") or {}).get("first_error"),
        "failure_statuses": (pair.get("pair") or {}).get("failure_statuses"),
        "orchestrator_failures": list(pair.get("orchestrator_failures") or []),
        "port": pair.get("port"),
        "ready_ms": pair.get("ready_ms"),
        "duration_ms": pair.get("duration_ms"),
        "failure_json": pair.get("failure_json"),
        "files": pair.get("files"),
        "server": {
            k: (pair.get("server") or {}).get(k)
            for k in ("exit_code", "timed_out", "killed", "records", "process_status", "jsonl", "process_json", "log")
        },
        "client": {
            k: (pair.get("client") or {}).get(k)
            for k in ("exit_code", "timed_out", "killed", "records", "process_status", "jsonl", "process_json", "log")
        },
    }
    return out


def _select_long_run_groups(
    inv: Mapping[str, Any],
    candidates: Sequence[str],
    baseline_group: str,
    max_groups: int,
) -> list[str]:
    """Representative long-run selection: baseline + one group per
    family/category/security-level combo, capped at ``max_groups``."""
    cand = list(candidates)
    chosen: list[str] = []
    if baseline_group in cand and len(chosen) < max_groups:
        chosen.append(baseline_group)
    for family in ("lattice", "code"):
        for category in ("pure_pq", "hybrid"):
            for bits in (128, 192, 256):
                if len(chosen) >= max_groups:
                    return chosen
                for g in cand:
                    if g in chosen:
                        continue
                    entry = get_group(inv, g) or {}
                    if (
                        entry.get("family") == family
                        and entry.get("category") == category
                        and entry.get("security_bits") == bits
                    ):
                        chosen.append(g)
                        break
    return chosen


def run_tls(
    ctx: ConfigContext,
    logger,
    run_dir: Path,
    *,
    run_id: str,
    env_class: str,
    inventory: Mapping[str, Any],
    groups: Optional[Sequence[str]] = None,
    scenarios: Optional[Sequence[str]] = None,
    warmup: Optional[int] = None,
    iterations: Optional[int] = None,
    baseline: Optional[str] = None,
    skip_memory: bool = False,
    skip_long_run: bool = False,
    allow_missing_rtt: bool = False,
    require_rtt: bool = False,
    strict_affinity: bool = False,
    explicit_scenarios: bool = False,
) -> dict:
    """Run the TLS benchmark matrix; returns a structured result."""
    run_dir = Path(run_dir)
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    mem_cfg = tls_cfg.get("memory") or {}
    all_scenarios = ctx.scenarios()
    by_sid = {str(s.get("id")): s for s in all_scenarios}
    if scenarios:
        wanted_sids = [str(s) for s in scenarios]
        unknown = [s for s in wanted_sids if s not in by_sid]
        if unknown:
            raise PqbenchError(
                "unknown RTT scenario(s): " + ", ".join(unknown),
                ExitCode.USAGE,
                detail="configured scenarios: " + ", ".join(by_sid),
            )
        selected_sids = wanted_sids
        explicit_sids = set(wanted_sids) if explicit_scenarios else set()
    else:
        selected_sids = [str(s.get("id")) for s in all_scenarios]
        explicit_sids = set()

    analysis_cfg = ctx.bench_section("analysis", default={}) or {}
    primary_baseline = tls_cfg.get("primary_baseline") or analysis_cfg.get("baseline_group") or "x25519"
    baseline_group = str(baseline or analysis_cfg.get("baseline_group") or primary_baseline)
    all_groups = inventory_groups(inventory)
    group_by_name = {g["group"]: g for g in all_groups}
    if baseline_group not in group_by_name:
        raise PqbenchError(
            f"baseline group {baseline_group!r} is not in the discovered TLS group inventory",
            ExitCode.USAGE,
            detail="discovered groups: " + ", ".join(group_by_name),
            hint="use --baseline <group> with a discovered group, or re-run ./pqbench discover",
        )

    benchmark_names = [g["group"] for g in all_groups if g.get("benchmark")]
    auto_added_baseline = False
    if groups:
        wanted_groups = [str(g) for g in groups]
        unknown_g = [g for g in wanted_groups if g not in group_by_name]
        if unknown_g:
            raise PqbenchError(
                "unknown TLS group(s): " + ", ".join(unknown_g),
                ExitCode.USAGE,
                detail="discovered groups: " + ", ".join(group_by_name),
                hint="run `./pqbench groups` or `./pqbench discover` to refresh the inventory",
            )
        selected_names = list(wanted_groups)
        if baseline_group not in selected_names:
            selected_names = [baseline_group] + selected_names
            auto_added_baseline = True
    else:
        selected_names = list(benchmark_names)
        if baseline_group not in selected_names:
            selected_names = [baseline_group] + selected_names
            auto_added_baseline = True
    ordered = [baseline_group] + [g for g in selected_names if g != baseline_group]

    # ---- smoke gating --------------------------------------------------------
    runnable: list[str] = []
    skipped_smoke: dict[str, dict] = {}
    for g in ordered:
        entry = group_by_name[g]
        if is_smoke_failed(entry):
            smoke = entry.get("smoke") or {}
            reason = str(smoke.get("reason") or entry.get("failure_reason") or "discovery smoke failed")
            skipped_smoke[g] = {
                "status": smoke_status(entry),
                "reason": reason,
                "stage": "discovery_smoke",
            }
            logger.warn(f"TLS group {g}: skipped timing (discovery smoke {smoke_status(entry)}): {reason}")
        else:
            runnable.append(g)

    # ---- affinity ------------------------------------------------------------
    affinity = check_affinity(ctx, strict_affinity=strict_affinity)
    warnings: list[str] = []
    for w in affinity.get("warnings") or []:
        warnings.append(f"affinity: {w}")
        logger.warn(f"affinity: {w}")
    logger.info(
        f"CPU affinity: pinned={affinity.get('pinned')} client_cpu={affinity.get('client_cpu')} "
        f"server_cpu={affinity.get('server_cpu')} siblings={affinity.get('siblings')}"
    )

    # ---- certs ---------------------------------------------------------------
    certs_meta = generate_certs(ctx, run_dir / "certs", run_dir=run_dir)
    cert_abs = run_dir / "certs" / "cert.pem"
    key_abs = run_dir / "certs" / "key.pem"
    certs = {
        "cert_abs": str(cert_abs),
        "key_abs": str(key_abs),
        "cert_path": certs_meta.get("cert_path"),
        "key_path": certs_meta.get("key_path"),
        "fingerprint_sha256": certs_meta.get("fingerprint_sha256"),
    }
    logger.info(f"certificate: {certs_meta.get('fingerprint_sha256')} ({certs_meta.get('signature_algorithm')})")

    started = utc_now()
    result: dict[str, Any] = {
        "schema_version": "1.0",
        "benchmark": "tls",
        "run_id": run_id,
        "started_utc": iso_utc(started),
        "finished_utc": None,
        "duration_s": None,
        "baseline_group": baseline_group,
        "primary_baseline": primary_baseline,
        "auto_added_baseline": auto_added_baseline,
        "groups_selected": ordered,
        "groups_benchmarked": [],
        "groups_skipped": skipped_smoke,
        "groups": {},
        "scenarios": {},
        "scenario_status": {},
        "timing": {},
        "target_failures": {},
        "runtime_failures": [],
        "baseline_failed": [],
        "required_rtt_missing": [],
        "memory": {
            "enabled": not skip_memory,
            "heap_probe": {
                "enabled": bool(mem_cfg.get("enabled", True)) and not skip_memory,
                "scenario": mem_cfg.get("heap_probe_scenario", "rtt_0ms"),
                "groups": [],
                "warmup": int(mem_cfg.get("heap_probe_warmup", 1)),
                "iterations": int(mem_cfg.get("heap_probe_iterations", 3)),
                "ran": [],
                "failed": [],
                "skipped_reason": None,
            },
            "long_run": {
                "enabled": bool(mem_cfg.get("enabled", True)) and not skip_memory and not skip_long_run,
                "scenario": mem_cfg.get("long_run_scenario", "rtt_0ms"),
                "selection": "explicit" if mem_cfg.get("long_run_groups") else "representative",
                "max_groups": int(mem_cfg.get("max_long_run_groups", 12)),
                "groups": [],
                "warmup": int(mem_cfg.get("long_run_warmup", 5)),
                "iterations": int(mem_cfg.get("long_run_iterations", 100)),
                "time_budget_s": mem_cfg.get("long_run_time_budget_s", 60.0),
                "auto_added_baseline": False,
                "ran": [],
                "failed": [],
                "skipped_reason": None,
            },
        },
        "affinity": affinity,
        "certs": certs_meta,
        "warnings": warnings,
        "skipped": [],
        "runnable": runnable,
    }

    # ---- memory selections ---------------------------------------------------
    heap = result["memory"]["heap_probe"]
    lrun = result["memory"]["long_run"]
    runnable_set = set(runnable)
    requested_heap = mem_cfg.get("heap_probe_groups")
    if not requested_heap or requested_heap == ["all"] or requested_heap == "all":
        heap["groups"] = [g for g in ordered if g in runnable_set]
    else:
        requested = [str(x) for x in requested_heap]
        unknown_h = [g for g in requested if g not in group_by_name]
        if unknown_h:
            raise PqbenchError(
                "unknown group(s) in tls.memory.heap_probe_groups: " + ", ".join(unknown_h),
                ExitCode.USAGE,
            )
        if baseline_group not in requested:
            requested = [baseline_group] + requested
            heap["auto_added_baseline"] = True
        heap["groups"] = [g for g in ordered if g in set(requested) and g in runnable_set]
        for g in requested:
            if g not in heap["groups"]:
                reason = skipped_smoke.get(g, {}).get("reason") or "not selected for this run"
                heap.setdefault("skipped", []).append({"group": g, "reason": reason})
    requested_long = mem_cfg.get("long_run_groups")
    if requested_long:
        requested_l = [str(x) for x in requested_long]
        unknown_l = [g for g in requested_l if g not in group_by_name]
        if unknown_l:
            raise PqbenchError(
                "unknown group(s) in tls.memory.long_run_groups: " + ", ".join(unknown_l),
                ExitCode.USAGE,
            )
        if baseline_group not in requested_l:
            requested_l = [baseline_group] + requested_l
            lrun["auto_added_baseline"] = True
        lrun["groups"] = [g for g in ordered if g in set(requested_l) and g in runnable_set]
        for g in requested_l:
            if g not in lrun["groups"]:
                reason = skipped_smoke.get(g, {}).get("reason") or "not selected for this run"
                lrun.setdefault("skipped", []).append({"group": g, "reason": reason})
    else:
        max_groups = int(mem_cfg.get("max_long_run_groups", 12) or 12)
        lrun["groups"] = _select_long_run_groups(
            inventory,
            [g for g in ordered if g in runnable_set],
            baseline_group,
            max_groups,
        )
    if skip_memory:
        heap["skipped_reason"] = "memory probes skipped (--skip-memory)"
        lrun["skipped_reason"] = "memory probes skipped (--skip-memory)"
    elif skip_long_run:
        lrun["skipped_reason"] = "long-run skipped (--skip-long-run)"

    # baseline smoke failure -> hard failure (exit 4), but still run other groups
    if baseline_group in skipped_smoke:
        result["baseline_failed"].append(
            {
                "group": baseline_group,
                "stage": "discovery_smoke",
                "status": skipped_smoke[baseline_group]["status"],
                "reason": skipped_smoke[baseline_group]["reason"],
            }
        )

    heap_scenario = str(heap.get("scenario"))
    long_scenario = str(lrun.get("scenario"))
    selected_sid_set = set(selected_sids)
    if heap["enabled"] and heap_scenario not in selected_sid_set:
        heap["enabled"] = False
        heap["skipped_reason"] = f"heap probe scenario {heap_scenario!r} was not selected"
        warnings.append(heap["skipped_reason"])
    if lrun["enabled"] and long_scenario not in selected_sid_set:
        lrun["enabled"] = False
        lrun["skipped_reason"] = f"long-run scenario {long_scenario!r} was not selected"
        warnings.append(lrun["skipped_reason"])

    def record_target_failure(group: str, sid: str, payload: dict) -> None:
        result["target_failures"].setdefault(group, {})[sid] = payload

    # ensure smoke-skipped groups appear as failures in every available scenario
    for g, info in skipped_smoke.items():
        for sid in selected_sids:
            record_target_failure(
                g,
                sid,
                {
                    "status": info["status"],
                    "stage": "discovery_smoke",
                    "reason": info["reason"],
                },
            )

    # =========================================================================
    # scenario loop
    # =========================================================================
    for sid in selected_sids:
        sc = by_sid[sid]
        required, req_src = scenario_required(
            ctx,
            sc,
            require_rtt=require_rtt,
            explicitly_selected=sid in explicit_sids,
        )
        logger.section(f"RTT scenario {sid} ({sc.get('mode')}, configured {sc.get('configured_rtt_ms')} ms)")
        prep = prepare_scenario(
            ctx,
            sc,
            run_dir,
            required=required,
            required_source=req_src,
        )
        result["scenarios"][sid] = prep
        for w in prep.get("warnings") or []:
            warnings.append(f"{sid}: {w}")
            logger.warn(f"{sid}: {w}")
        if prep.get("status") != "ok":
            reason = prep.get("reason") or "scenario unavailable"
            status_info = {
                "status": "skipped",
                "reason": reason,
                "required": required,
                "required_source": req_src,
                "configured_rtt_ms": sc.get("configured_rtt_ms"),
                "downgraded": False,
            }
            if required and not allow_missing_rtt:
                result["required_rtt_missing"].append(
                    {
                        "scenario": sid,
                        "reason": reason,
                        "required_source": req_src,
                        "exit_code": int(ExitCode.RTT),
                    }
                )
                logger.error(f"required RTT scenario {sid} unavailable: {reason} (exit 6)")
            elif required and allow_missing_rtt:
                status_info["downgraded"] = True
                warnings.append(f"{sid}: required RTT scenario unavailable but --allow-missing-rtt set: {reason}")
                logger.warn(f"{sid}: required scenario unavailable, downgraded to skip (--allow-missing-rtt): {reason}")
            else:
                logger.warn(f"{sid}: optional scenario skipped: {reason}")
            result["scenario_status"][sid] = status_info
            prep["downgraded"] = status_info["downgraded"]
            result["skipped"].append({"scenario": sid, "reason": reason})
            continue

        result["scenario_status"][sid] = {
            "status": "ok",
            "reason": None,
            "required": required,
            "required_source": req_src,
            "configured_rtt_ms": sc.get("configured_rtt_ms"),
            "measured_rtt_mean_ms": (prep.get("rtt_actual") or {}).get("mean_ms"),
            "within_tolerance": (prep.get("rtt_actual") or {}).get("within_tolerance"),
            "downgraded": False,
        }
        rtt_actual = prep.get("rtt_actual") or {}
        logger.info(
            f"{sid}: RTT actual mean={rtt_actual.get('mean_ms')} ms "
            f"(min={rtt_actual.get('min_ms')}, max={rtt_actual.get('max_ms')}, "
            f"configured={rtt_actual.get('configured_rtt_ms')} +/- {rtt_actual.get('tolerance_ms')} ms, "
            f"within_tolerance={rtt_actual.get('within_tolerance')})"
        )
        scenario_t0 = utc_now()
        try:
            # ---------------- timing runs (baseline first) --------------------
            for g in runnable:
                entry = group_by_name[g]
                settings = _effective_tls_settings(
                    ctx,
                    g,
                    cli_warmup=warmup,
                    cli_iterations=iterations,
                    cli_time_budget=None,
                )
                gmeta = tls_group_cli_meta(entry)
                raw_dir = run_dir / "raw" / "tls" / sid / g
                log_dir = run_dir / "logs" / "tls" / sid / g
                raw_dir.mkdir(parents=True, exist_ok=True)
                log_dir.mkdir(parents=True, exist_ok=True)
                logger.info(
                    f"[{sid}] TLS {g}: warmup={settings['warmup']} handshakes={settings['iterations']}"
                    + (" (per-group override)" if settings["per_group_override"] else "")
                )
                pair = run_tls_pair(
                    ctx,
                    group_meta=gmeta,
                    scenario=sc,
                    scenario_id=sid,
                    certs=certs,
                    out_dir=raw_dir,
                    log_dir=log_dir,
                    prefix="timing",
                    handshakes=settings["iterations"],
                    warmup=settings["warmup"],
                    run_id=run_id,
                    env_class=env_class,
                    affinity=affinity,
                    memory_probe=False,
                    rss_trace=bool(mem_cfg.get("rss_trace_in_timing_runs", True)),
                    write_failure_json=True,
                    failure_stage="timing",
                )
                result["timing"].setdefault(g, {})[sid] = _compact_pair(pair)
                if g not in result["groups_benchmarked"]:
                    result["groups_benchmarked"].append(g)
                orch = pair.get("orchestrator_failures") or []
                info = pair.get("pair") or {}
                pair_ok = bool(pair.get("pair_ok"))
                if pair_ok:
                    logger.info(
                        f"[{sid}] {g}: timing ok ({info.get('attempts_ok')}/{info.get('attempts')} handshakes, "
                        f"{pair.get('duration_ms')} ms)"
                    )
                else:
                    reason = (
                        "; ".join(f"{f.get('stage')}: {f.get('reason')}" for f in orch)
                        if orch
                        else str(info.get("first_error") or "handshake failures recorded")
                    )
                    rec = {
                        "group": g,
                        "scenario": sid,
                        "stage": "timing",
                        "status": "failed",
                        "reason": reason,
                        "attempts": info.get("attempts"),
                        "attempts_ok": info.get("attempts_ok"),
                        "failed": info.get("failed"),
                        "failure_json": pair.get("failure_json"),
                    }
                    result["runtime_failures"].append(rec)
                    record_target_failure(
                        g,
                        sid,
                        {
                            "status": "failed",
                            "stage": "timing",
                            "reason": reason,
                            "exit_code": (pair.get("client") or {}).get("exit_code"),
                        },
                    )
                    if g == baseline_group:
                        result["baseline_failed"].append(
                            {
                                "group": g,
                                "scenario": sid,
                                "stage": "timing",
                                "reason": reason,
                                "failure_json": pair.get("failure_json"),
                            }
                        )
                        logger.error(f"[{sid}] BASELINE {g} FAILED: {reason}")
                    else:
                        logger.warn(f"[{sid}] {g}: timing FAILED: {reason}")

            # ---------------- heap probe (0 ms scenario) ----------------------
            if heap["enabled"] and sid == heap_scenario:
                logger.section(f"[{sid}] heap probe ({len(heap['groups'])} groups)")
                for g in heap["groups"]:
                    entry = group_by_name[g]
                    raw_dir = run_dir / "raw" / "tls" / sid / g
                    log_dir = run_dir / "logs" / "tls" / sid / g
                    raw_dir.mkdir(parents=True, exist_ok=True)
                    log_dir.mkdir(parents=True, exist_ok=True)
                    pair = run_tls_pair(
                        ctx,
                        group_meta=tls_group_cli_meta(entry),
                        scenario=sc,
                        scenario_id=sid,
                        certs=certs,
                        out_dir=raw_dir,
                        log_dir=log_dir,
                        prefix="heap_probe",
                        handshakes=heap["iterations"],
                        warmup=heap["warmup"],
                        run_id=run_id,
                        env_class=env_class,
                        affinity=affinity,
                        memory_probe=True,
                        rss_trace=True,
                        idle_timeout_ms=min(int(tls_cfg.get("server_idle_timeout_ms") or 15000), 8000),
                        failure_stage="heap_probe",
                        extra_env={"LD_PRELOAD": str(ctx.path("libmemcount"))},
                        write_failure_json=True,
                    )
                    if pair.get("pair_ok"):
                        heap["ran"].append(g)
                        logger.info(
                            f"[{sid}] {g}: heap probe ok ({pair.get('duration_ms')} ms, "
                            f"{pair.get('pair', {}).get('attempts_ok')}/{pair.get('pair', {}).get('attempts')} handshakes)"
                        )
                    else:
                        orch = pair.get("orchestrator_failures") or []
                        info = pair.get("pair") or {}
                        reason = (
                            "; ".join(f"{f.get('stage')}: {f.get('reason')}" for f in orch)
                            if orch
                            else str(info.get("first_error") or "heap probe handshake failures")
                        )
                        heap["failed"].append({"group": g, "reason": reason, "failure_json": pair.get("failure_json")})
                        result["runtime_failures"].append(
                            {
                                "group": g,
                                "scenario": sid,
                                "stage": "heap_probe",
                                "status": "failed",
                                "reason": reason,
                                "failure_json": pair.get("failure_json"),
                            }
                        )
                        warnings.append(f"[{sid}] {g}: heap probe failed: {reason}")
                        logger.warn(f"[{sid}] {g}: heap probe FAILED: {reason}")
                if not heap["groups"]:
                    logger.info(f"[{sid}] heap probe: no groups selected/runnable")

            # ---------------- long-run RSS trace (0 ms scenario) --------------
            if lrun["enabled"] and sid == long_scenario:
                logger.section(
                    f"[{sid}] long-run RSS trace ({len(lrun['groups'])} groups, "
                    f"warmup={lrun['warmup']}, handshakes={lrun['iterations']})"
                )
                long_budget = float(lrun.get("time_budget_s") or 60.0)
                for g in lrun["groups"]:
                    entry = group_by_name[g]
                    raw_dir = run_dir / "raw" / "tls" / sid / g
                    log_dir = run_dir / "logs" / "tls" / sid / g
                    raw_dir.mkdir(parents=True, exist_ok=True)
                    log_dir.mkdir(parents=True, exist_ok=True)
                    pair = run_tls_pair(
                        ctx,
                        group_meta=tls_group_cli_meta(entry),
                        scenario=sc,
                        scenario_id=sid,
                        certs=certs,
                        out_dir=raw_dir,
                        log_dir=log_dir,
                        prefix="long_run",
                        handshakes=lrun["iterations"],
                        warmup=lrun["warmup"],
                        run_id=run_id,
                        env_class=env_class,
                        affinity=affinity,
                        memory_probe=False,
                        rss_trace=True,
                        failure_stage="long_run",
                        write_failure_json=True,
                        client_timeout_s=max(120.0, 2.0 * long_budget),
                        idle_timeout_ms=min(int(tls_cfg.get("server_idle_timeout_ms") or 15000), 8000),
                    )
                    if pair.get("pair_ok"):
                        lrun["ran"].append(g)
                        logger.info(
                            f"[{sid}] {g}: long-run ok ({pair.get('duration_ms')} ms, "
                            f"{pair.get('pair', {}).get('attempts_ok')}/{pair.get('pair', {}).get('attempts')} handshakes)"
                        )
                    else:
                        orch = pair.get("orchestrator_failures") or []
                        info = pair.get("pair") or {}
                        reason = (
                            "; ".join(f"{f.get('stage')}: {f.get('reason')}" for f in orch)
                            if orch
                            else str(info.get("first_error") or "long-run handshake failures")
                        )
                        lrun["failed"].append({"group": g, "reason": reason, "failure_json": pair.get("failure_json")})
                        result["runtime_failures"].append(
                            {
                                "group": g,
                                "scenario": sid,
                                "stage": "long_run",
                                "status": "failed",
                                "reason": reason,
                                "failure_json": pair.get("failure_json"),
                            }
                        )
                        warnings.append(f"[{sid}] {g}: long-run failed: {reason}")
                        logger.warn(f"[{sid}] {g}: long-run FAILED: {reason}")
                if not lrun["groups"]:
                    logger.info(f"[{sid}] long-run: no groups selected/runnable")
        finally:
            # Always tear down isolated netns/qdiscs for this scenario.
            teardown = teardown_scenario(ctx, sc, run_dir)
            prep["teardown"] = teardown
            if not teardown.get("ok") and not teardown.get("skipped"):
                msg = f"{sid}: netem teardown failed: {teardown.get('error') or teardown.get('exit_code')}"
                warnings.append(msg)
                logger.warn(msg)
            elif not teardown.get("skipped"):
                logger.info(f"{sid}: netem teardown ok")
            prep["groups_ran"] = list(result["groups_benchmarked"])
            prep["scenario_duration_s"] = round((utc_now() - scenario_t0).total_seconds(), 3)

    # =========================================================================
    # finalize
    # =========================================================================
    finished = utc_now()
    result["finished_utc"] = iso_utc(finished)
    result["duration_s"] = round((finished - started).total_seconds(), 3)
    result["warnings"] = warnings

    # per-group status roll-up
    for g in ordered:
        entry = group_by_name[g]
        gres: dict[str, Any] = {
            "group": g,
            "algorithm": entry.get("algorithm"),
            "family": entry.get("family"),
            "category": entry.get("category"),
            "baseline": g == baseline_group,
            "smoke_status": smoke_status(entry),
            "status": "ok",
            "failure_reason": None,
            "scenarios": {},
            "failure_json": None,
        }
        if g in skipped_smoke:
            gres["status"] = skipped_smoke[g]["status"]
            gres["failure_reason"] = skipped_smoke[g]["reason"]
            gres["stage"] = "discovery_smoke"
        else:
            any_failed = False
            any_ok = False
            reasons: list[str] = []
            for sid in selected_sids:
                sc_status = (result["scenario_status"].get(sid) or {}).get("status")
                if sc_status != "ok":
                    gres["scenarios"][sid] = {"status": "skipped", "reason": (result["scenario_status"].get(sid) or {}).get("reason")}
                    continue
                tf = (result["target_failures"].get(g) or {}).get(sid)
                if tf:
                    any_failed = True
                    reasons.append(f"{sid}: {tf.get('reason')}")
                    gres["scenarios"][sid] = {"status": "failed", "reason": tf.get("reason"), "stage": tf.get("stage")}
                    if tf.get("failure_json"):
                        gres["failure_json"] = tf.get("failure_json")
                elif g in (result["timing"] or {}) and sid in (result["timing"][g] or {}):
                    t = result["timing"][g][sid]
                    any_ok = True
                    gres["scenarios"][sid] = {
                        "status": "ok" if t.get("pair_ok") else "failed",
                        "attempts": t.get("attempts"),
                        "attempts_ok": t.get("attempts_ok"),
                        "failed": t.get("failed"),
                        "duration_ms": t.get("duration_ms"),
                        "failure_json": t.get("failure_json"),
                    }
            if any_failed:
                gres["status"] = "failed"
                gres["failure_reason"] = "; ".join(r for r in reasons if r)[:1200]
            elif not any_ok and not skipped_smoke:
                gres["status"] = "skipped"
                gres["failure_reason"] = "no scenario produced timing data"
        result["groups"][g] = gres

    # exit code hint: required RTT (6) > baseline (4) > target/runtime failures (5) > ok (0)
    if result["required_rtt_missing"]:
        result["exit_code_hint"] = int(ExitCode.RTT)
    elif result["baseline_failed"]:
        result["exit_code_hint"] = int(ExitCode.BASELINE)
    elif result["target_failures"] or result["runtime_failures"]:
        result["exit_code_hint"] = int(ExitCode.TARGET)
    else:
        result["exit_code_hint"] = int(ExitCode.OK)
    result["has_failures"] = bool(result["target_failures"] or result["runtime_failures"] or result["baseline_failed"] or result["required_rtt_missing"])
    return result
