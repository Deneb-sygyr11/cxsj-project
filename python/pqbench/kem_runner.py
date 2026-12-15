"""KEM primitive benchmark runner.

One separate ``kem_bench --single-algorithm`` process per KEM gives valid
per-process RSS attribution; a separate ``--memory-probe`` process under
``LD_PRELOAD=libmemcount.so`` measures heap allocations around the KEM calls.
An optional short ``perf stat`` run records cycles/instructions when the PMU is
available; perf unavailability is recorded gracefully and never fails the run.

Smoke-failed or override-only (not in liboqs) algorithms are not executed:
their status/reason is carried into the result for the summary.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from .config import ConfigContext
from .errors import ExitCode, PqbenchError
from .inventory import get_kem, inventory_kems, is_smoke_failed, smoke_status
from .util import (
    atomic_write_json,
    atomic_write_text,
    iso_utc,
    load_json_file,
    load_jsonl,
    relpath_str,
    run_capture,
    safe_component,
    utc_now,
)

VALID_OPERATIONS = ("keygen", "encaps", "decaps")


def _tail(text: Any, limit: int = 500) -> str:
    s = str(text or "").strip()
    return s if len(s) <= limit else s[: limit - 3] + "..."


def _parse_perf_output(text: str) -> dict:
    """Parse ``perf stat`` text output for cycles/instructions counters."""
    out: dict[str, Any] = {"cycles": None, "instructions": None, "raw": text, "unsupported": []}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9][0-9,]*|<not counted>|<not supported>)\s+([A-Za-z0-9_.\-/]+)", line)
        if not m:
            continue
        val, name = m.group(1), m.group(2).lower()
        target = None
        if name == "cycles" or name.endswith("cycles") or name.startswith("cycles"):
            target = "cycles"
        elif name == "instructions" or name.endswith("instructions") or name.startswith("instructions"):
            target = "instructions"
        if target is None:
            continue
        if val.startswith("<"):
            out["unsupported"].append(f"{target}: {val}")
            out[target] = None
            continue
        try:
            out[target] = int(val.replace(",", ""))
        except ValueError:
            out[target] = None
    return out


def probe_perf(ctx: ConfigContext, logger, run_dir: Path) -> dict:
    """Probe whether ``perf stat -e cycles,instructions`` works here."""
    perf_cfg = ctx.bench_section("perf", default={}) or {}
    events = [str(e) for e in (perf_cfg.get("events") or ["cycles", "instructions"])]
    timeout = float(perf_cfg.get("timeout_s") or 15)
    log_dir = run_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    perf_bin = shutil.which("perf")
    info: dict[str, Any] = {
        "available": False,
        "reason": None,
        "events": events,
        "counts": {},
        "logs": [],
        "probe_command": None,
        "probe_output": None,
        "probe_log": None,
        "per_algorithm": {},
    }
    if not perf_cfg.get("enabled", True):
        info["reason"] = "perf disabled in config (perf.enabled=false)"
        return info
    if not perf_bin:
        info["reason"] = "perf binary not found"
        return info
    cmd = [perf_bin, "stat", "-e", ",".join(events), "--", "sleep", "0.01"]
    res = run_capture(cmd, timeout=timeout + 5)
    output = ((res.get("stdout") or "") + (res.get("stderr") or "")).strip()
    log_path = log_dir / "perf_probe.log"
    atomic_write_text(
        log_path,
        f"# command: {' '.join(cmd)}\n# exit_code={res.get('exit_code')}\n# finished_utc={res.get('finished_utc')}\n"
        f"{output}\n",
    )
    info["probe_command"] = cmd
    info["probe_output"] = _tail(output, 1200)
    info["probe_log"] = relpath_str(log_path, ctx.repo_root)
    info["logs"].append(info["probe_log"])
    parsed = _parse_perf_output(output)
    if res.get("timed_out"):
        info["reason"] = f"perf probe timed out after {timeout}s"
    elif res.get("exit_code") != 0:
        first_err = next((ln.strip() for ln in output.splitlines() if ln.strip() and "Performance counter" not in ln), "")
        info["reason"] = f"perf stat failed (exit {res.get('exit_code')}): {_tail(first_err, 300)}"
    elif parsed.get("cycles") is None and parsed.get("instructions") is None:
        reason = "perf produced no usable hardware counters"
        if parsed.get("unsupported"):
            reason += " (" + ", ".join(parsed["unsupported"]) + ")"
        info["reason"] = reason
    else:
        info["available"] = True
        info["reason"] = None
    logger.info(f"perf availability: {'available' if info['available'] else 'unavailable'} ({info['reason'] or 'ok'})")
    return info


def _effective_kem_settings(
    ctx: ConfigContext,
    algorithm: str,
    *,
    cli_operations: Optional[Sequence[str]],
    cli_warmup: Optional[int],
    cli_iterations: Optional[int],
    cli_time_budget: Optional[float],
    skip_memory: bool,
) -> dict:
    kem_cfg = ctx.bench_section("kem", default={}) or {}
    per_algo = (kem_cfg.get("per_algorithm") or {}).get(algorithm) or {}
    if not isinstance(per_algo, dict):
        per_algo = {}
    ops = list(cli_operations) if cli_operations else list(kem_cfg.get("operations") or VALID_OPERATIONS)
    warmup = cli_warmup if cli_warmup is not None else per_algo.get("warmup", kem_cfg.get("warmup", 2))
    iterations = cli_iterations if cli_iterations is not None else per_algo.get("iterations", kem_cfg.get("iterations", 20))
    time_budget = (
        cli_time_budget if cli_time_budget is not None else per_algo.get("time_budget_s", kem_cfg.get("time_budget_s", 10.0))
    )
    mem_cfg = kem_cfg.get("memory_probe") or {}
    mem_warmup = int(mem_cfg.get("warmup", 1))
    mem_iterations = int(mem_cfg.get("iterations", 1))
    mem_enabled = bool(mem_cfg.get("enabled", True)) and not skip_memory
    return {
        "operations": ops,
        "warmup": int(warmup),
        "iterations": int(iterations),
        "time_budget_s": float(time_budget),
        "memory_enabled": mem_enabled,
        "memory_warmup": mem_warmup,
        "memory_iterations": mem_iterations,
        "per_algorithm_override": bool(per_algo),
    }


def _base_cmd(ctx: ConfigContext, algorithm: str, family: str, raw_dir: Path) -> list[str]:
    return [
        str(ctx.path("kem_bench")),
        "--single-algorithm",
        "--algorithm",
        algorithm,
        "--run-id",
        "",
        "--profile",
        ctx.profile_name,
        "--environment-class",
        "",
        "--tool-version",
        ctx.tool_version,
        "--family",
        family or "unknown",
        "--category",
        "pure_pq",
        "--group",
        "",
        "--output-dir",
        str(raw_dir),
    ]


def _parse_kem_records(records: list[dict]) -> dict:
    """Summarize KEM JSONL records for orchestrator status/logging."""
    validation = next((r for r in records if r.get("record_type") == "validation"), None)
    measure: dict[str, int] = {}
    warmup: dict[str, int] = {}
    failed = 0
    memory_records = 0
    for r in records:
        if r.get("record_type") != "sample":
            continue
        op = str(r.get("operation") or "unknown")
        if r.get("ok") is True:
            if r.get("phase") == "measure":
                measure[op] = measure.get(op, 0) + 1
                if r.get("timing_instrumented"):
                    memory_records += 1
            elif r.get("phase") == "warmup":
                warmup[op] = warmup.get(op, 0) + 1
        else:
            failed += 1
    checks = (validation or {}).get("checks") if isinstance(validation, dict) else None
    validation_ok = bool(
        isinstance(validation, dict)
        and validation.get("ok") is True
        and validation.get("status") in (None, "ok")
        and (not isinstance(checks, dict) or all(bool(v) for v in checks.values()))
    )
    return {
        "validation_present": isinstance(validation, dict),
        "validation_ok": validation_ok,
        "validation": (
            {
                k: validation.get(k)
                for k in ("status", "ok", "error", "checks", "public_key_bytes", "secret_key_bytes", "ciphertext_bytes", "shared_secret_bytes")
                if k in validation
            }
            if isinstance(validation, dict)
            else None
        ),
        "measure_samples": measure,
        "measure_total": sum(measure.values()),
        "warmup_samples": warmup,
        "failed_samples": failed,
        "memory_samples": memory_records,
    }


def run_kem(
    ctx: ConfigContext,
    logger,
    run_dir: Path,
    *,
    run_id: str,
    env_class: str,
    inventory: Mapping[str, Any],
    algorithms: Optional[Sequence[str]] = None,
    operations: Optional[Sequence[str]] = None,
    warmup: Optional[int] = None,
    iterations: Optional[int] = None,
    time_budget: Optional[float] = None,
    skip_memory: bool = False,
    skip_perf: bool = False,
    explicit_selection: bool = False,
) -> dict:
    """Run the KEM benchmark matrix; returns a structured result (never raises for target failures)."""
    run_dir = Path(run_dir)
    raw_root = run_dir / "raw" / "kem"
    log_root = run_dir / "logs" / "kem"
    raw_root.mkdir(parents=True, exist_ok=True)
    log_root.mkdir(parents=True, exist_ok=True)

    if isinstance(operations, str):
        operations = [o.strip() for o in operations.split(",") if o.strip()]
    if operations:
        bad = [o for o in operations if o not in VALID_OPERATIONS]
        if bad or not operations:
            raise PqbenchError(
                f"invalid --operations {operations!r}; expected a comma list from {list(VALID_OPERATIONS)}",
                ExitCode.USAGE,
            )

    all_kems = inventory_kems(inventory)
    discovered = [k for k in all_kems if k.get("discovered", True)]
    by_name = {k["name"]: k for k in all_kems}
    if algorithms:
        wanted = [str(a) for a in algorithms]
        unknown = [a for a in wanted if a not in by_name]
        if unknown:
            raise PqbenchError(
                "unknown KEM algorithm(s): " + ", ".join(unknown),
                ExitCode.USAGE,
                detail="discovered algorithms: " + ", ".join(k["name"] for k in all_kems),
                hint="run `./pqbench algorithms` or `./pqbench discover` to refresh the inventory",
            )
        selected = [by_name[a] for a in wanted]
    else:
        selected = discovered
    if not selected:
        raise PqbenchError("no KEM algorithms selected", ExitCode.USAGE)

    started = utc_now()
    result: dict[str, Any] = {
        "schema_version": "1.0",
        "benchmark": "kem",
        "run_id": run_id,
        "started_utc": iso_utc(started),
        "finished_utc": None,
        "duration_s": None,
        "selected": [k["name"] for k in selected],
        "benchmarked": [],
        "algorithms": {},
        "target_failures": {},
        "correctness_failures": [],
        "warnings": [],
        "perf": None,
        "memory": {
            "enabled": not skip_memory,
            "scenario": "primitive",
            "warmup": None,
            "iterations": None,
            "ran": [],
            "failed": [],
        },
        "skipped": {},
    }

    # ---- perf probe (once) ---------------------------------------------------
    do_perf = (not skip_perf) and bool((ctx.bench_section("perf", default={}) or {}).get("enabled", True))
    if do_perf:
        perf_info = probe_perf(ctx, logger, run_dir)
    else:
        perf_info = {
            "available": False,
            "reason": "perf disabled by --skip-perf or config",
            "events": [],
            "counts": {},
            "logs": [],
            "per_algorithm": {},
        }
    result["perf"] = perf_info

    # ---- iterate algorithms --------------------------------------------------
    for idx, entry in enumerate(selected, 1):
        name = entry["name"]
        family = str(entry.get("family") or "unknown")
        safe = safe_component(name)
        raw_dir = raw_root / safe
        log_dir = log_root / safe
        algo_result: dict[str, Any] = {
            "name": name,
            "family": family,
            "category": "pure_pq",
            "smoke_status": smoke_status(entry),
            "status": "pending",
            "failure_reason": None,
            "timing": None,
            "memory": None,
            "perf": None,
            "failure_json": None,
            "memory_failure_json": None,
        }
        result["algorithms"][name] = algo_result

        # Smoke gating (lead decision): failed smoke -> skip timing, carry status.
        if not entry.get("discovered", True):
            reason = entry.get("failure_reason") or "algorithm is not present in liboqs (override-only entry)"
            algo_result["status"] = "failed"
            algo_result["failure_reason"] = reason
            result["target_failures"][name] = {
                "status": "failed",
                "stage": "discovery_inventory",
                "reason": reason,
                "smoke_status": smoke_status(entry),
            }
            logger.warn(f"KEM [{idx}/{len(selected)}] {name}: skipped (not available): {reason}")
            continue
        if is_smoke_failed(entry):
            smoke = entry.get("smoke") or {}
            reason = str(smoke.get("reason") or entry.get("failure_reason") or "discovery smoke failed")
            algo_result["status"] = "failed"
            algo_result["failure_reason"] = reason
            result["target_failures"][name] = {
                "status": "failed",
                "stage": "discovery_smoke",
                "reason": reason,
                "smoke_status": smoke_status(entry),
                "exit_code": smoke.get("exit_code"),
                "log_dir": smoke.get("log_dir"),
            }
            logger.warn(f"KEM [{idx}/{len(selected)}] {name}: skipped timing (discovery smoke failed): {reason}")
            continue
        # Only create raw/log dirs once the target is actually going to be run,
        # so smoke-skipped targets leave no misleading empty raw/kem/<algo>/.
        raw_dir.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)

        settings = _effective_kem_settings(
            ctx,
            name,
            cli_operations=operations,
            cli_warmup=warmup,
            cli_iterations=iterations,
            cli_time_budget=time_budget,
            skip_memory=skip_memory,
        )
        ops = settings["operations"]
        logger.info(
            f"KEM [{idx}/{len(selected)}] {name}: timing ops={','.join(ops)} warmup={settings['warmup']} "
            f"iterations={settings['iterations']} budget={settings['time_budget_s']}s"
            + (" (per-algorithm override)" if settings["per_algorithm_override"] else "")
        )
        result["benchmarked"].append(name)
        if settings["memory_enabled"]:
            result["memory"]["warmup"] = settings["memory_warmup"]
            result["memory"]["iterations"] = settings["memory_iterations"]

        # ---------------- timing process -------------------------------------
        timing_jsonl = raw_dir / "timing.jsonl"
        timing_proc = raw_dir / "timing.process.json"
        stdout_log = log_dir / "timing.stdout.log"
        stderr_log = log_dir / "timing.stderr.log"
        cmd = _base_cmd(ctx, name, family, raw_dir) + [
            "--operations",
            ",".join(ops),
            "--warmup",
            str(settings["warmup"]),
            "--iterations",
            str(settings["iterations"]),
            "--time-budget",
            str(settings["time_budget_s"]),
            "--jsonl",
            str(timing_jsonl),
            "--process-json",
            str(timing_proc),
        ]
        cmd[cmd.index("--run-id") + 1] = run_id
        cmd[cmd.index("--environment-class") + 1] = env_class or "unknown"
        timeout_s = max(90.0, 2.0 * settings["time_budget_s"] * max(1, len(ops)) + 60.0)
        t_started = utc_now()
        res = run_capture(cmd, env=ctx.child_env(), timeout=timeout_s)
        t_finished = utc_now()
        atomic_write_text(stdout_log, res.get("stdout") or "")
        atomic_write_text(stderr_log, res.get("stderr") or "")
        records, parse_errors = load_jsonl(timing_jsonl) if timing_jsonl.is_file() else ([], [])
        parsed = _parse_kem_records(records)
        proc_obj = _load_proc(timing_proc)
        orch_failures: list[dict] = []
        if res.get("timed_out"):
            orch_failures.append({"stage": "timing_timeout", "reason": f"kem_bench timed out after {timeout_s:.0f}s; killed"})
        elif res.get("exit_code") != 0:
            err = None
            if isinstance(proc_obj, dict):
                err = proc_obj.get("error")
            if not err and parsed.get("validation"):
                err = parsed["validation"].get("error")
            orch_failures.append(
                {
                    "stage": "timing_exit",
                    "reason": f"kem_bench exited {res.get('exit_code')}"
                    + (f" ({err})" if err else "")
                    + (f"; stderr: {_tail(res.get('stderr'), 240)}" if res.get("stderr") and not err else ""),
                }
            )
        if not timing_jsonl.is_file():
            orch_failures.append({"stage": "timing_missing_jsonl", "reason": "timing.jsonl was not produced"})
        elif not records:
            orch_failures.append({"stage": "timing_empty_jsonl", "reason": "timing.jsonl contains no records"})
        if parse_errors:
            orch_failures.append({"stage": "timing_malformed_jsonl", "reason": "; ".join(parse_errors[:3])})
        if proc_obj is None:
            orch_failures.append({"stage": "timing_missing_process_json", "reason": "timing.process.json was not produced"})
        elif proc_obj.get("status") == "failed" and res.get("exit_code") == 0:
            orch_failures.append({"stage": "timing_process_failed", "reason": str(proc_obj.get("error") or "process JSON status failed")})
        if not parsed["validation_present"]:
            orch_failures.append({"stage": "timing_missing_validation", "reason": "no validation record emitted"})
        correctness = bool(res.get("exit_code") == 4 or (parsed["validation_present"] and not parsed["validation_ok"]))
        timing_status = "ok" if (not orch_failures and not correctness and res.get("exit_code") == 0) else "failed"
        timing_reason = None
        if correctness:
            v = parsed.get("validation") or {}
            err = (proc_obj or {}).get("error") or v.get("error") or "shared-secret/size validation failed"
            timing_reason = f"correctness failure: {err}"
            orch_failures.append({"stage": "correctness", "reason": timing_reason})
        elif orch_failures:
            timing_reason = "; ".join(f"{f['stage']}: {f['reason']}" for f in orch_failures)
        timing = {
            "status": timing_status,
            "exit_code": res.get("exit_code"),
            "timed_out": bool(res.get("timed_out")),
            "duration_ms": round((t_finished - t_started).total_seconds() * 1000.0, 2),
            "command": cmd,
            "jsonl": relpath_str(timing_jsonl, run_dir),
            "process_json": relpath_str(timing_proc, run_dir),
            "stdout_log": relpath_str(stdout_log, run_dir),
            "stderr_log": relpath_str(stderr_log, run_dir),
            "records": len(records),
            "validation_present": parsed["validation_present"],
            "validation_ok": parsed["validation_ok"],
            "validation": parsed["validation"],
            "measure_samples": parsed["measure_samples"],
            "measure_total": parsed["measure_total"],
            "warmup_samples": parsed["warmup_samples"],
            "failed_samples": parsed["failed_samples"],
            "budget_exhausted": (proc_obj or {}).get("details", {}).get("budget_exhausted") if isinstance((proc_obj or {}).get("details"), dict) else None,
            "process_status": (proc_obj or {}).get("status"),
            "rss": (proc_obj or {}).get("rss"),
            "failure_reason": timing_reason,
            "orchestrator_failures": orch_failures,
        }
        algo_result["timing"] = timing
        algo_result["status"] = "ok" if timing_status == "ok" else "failed"
        algo_result["failure_reason"] = timing_reason

        if timing_status != "ok":
            failure_path = raw_dir / "failure.json"
            payload = {
                "schema_version": "1.0",
                "record_type": "orchestrator_failure",
                "benchmark": "kem",
                "stage": "memory" if False else "timing",
                "algorithm": name,
                "family": family,
                "status": "correctness_failed" if correctness else ("timeout" if res.get("timed_out") else "failed"),
                "reason": timing_reason,
                "exit_code": res.get("exit_code"),
                "timed_out": bool(res.get("timed_out")),
                "correctness_failure": correctness,
                "orchestrator_failures": orch_failures,
                "jsonl": relpath_str(timing_jsonl, run_dir),
                "process_json": relpath_str(timing_proc, run_dir) if timing_proc.is_file() else None,
                "stdout_log": relpath_str(stdout_log, run_dir),
                "stderr_log": relpath_str(stderr_log, run_dir),
                "command": cmd,
                "started_utc": iso_utc(t_started),
                "finished_utc": iso_utc(t_finished),
                "duration_ms": timing["duration_ms"],
                "generated_at_utc": iso_utc(),
            }
            atomic_write_json(failure_path, payload)
            algo_result["failure_json"] = relpath_str(failure_path, run_dir)
            result["target_failures"][name] = {
                "status": "failed",
                "stage": "timing",
                "reason": timing_reason,
                "correctness_failure": correctness,
                "exit_code": res.get("exit_code"),
                "failure_json": relpath_str(failure_path, run_dir),
            }
            if correctness:
                result["correctness_failures"].append({"algorithm": name, "reason": timing_reason})
                logger.error(f"KEM {name}: CORRECTNESS FAILURE: {timing_reason}")
            else:
                logger.warn(f"KEM {name}: timing FAILED: {timing_reason}")
        else:
            logger.info(
                f"KEM {name}: timing ok (samples: "
                + ", ".join(f"{op}={parsed['measure_samples'].get(op, 0)}" for op in ops)
                + ")"
            )

        # ---------------- memory probe ---------------------------------------
        if settings["memory_enabled"] and timing_status == "ok":
            mem_jsonl = raw_dir / "memory.jsonl"
            mem_proc = raw_dir / "memory.process.json"
            mem_out = log_dir / "memory.stdout.log"
            mem_err = log_dir / "memory.stderr.log"
            mem_cmd = _base_cmd(ctx, name, family, raw_dir) + [
                "--memory-probe",
                "--operations",
                ",".join(ops),
                "--warmup",
                str(settings["memory_warmup"]),
                "--iterations",
                str(settings["memory_iterations"]),
                "--time-budget",
                str(settings["time_budget_s"]),
                "--jsonl",
                str(mem_jsonl),
                "--process-json",
                str(mem_proc),
            ]
            mem_cmd[mem_cmd.index("--run-id") + 1] = run_id
            mem_cmd[mem_cmd.index("--environment-class") + 1] = env_class or "unknown"
            mem_env = ctx.child_env({"LD_PRELOAD": str(ctx.path("libmemcount"))})
            m_started = utc_now()
            m_res = run_capture(mem_cmd, env=mem_env, timeout=max(90.0, 60.0 + 10.0 * len(ops)))
            m_finished = utc_now()
            atomic_write_text(mem_out, m_res.get("stdout") or "")
            atomic_write_text(mem_err, m_res.get("stderr") or "")
            m_records, m_parse_errors = load_jsonl(mem_jsonl) if mem_jsonl.is_file() else ([], [])
            m_parsed = _parse_kem_records(m_records)
            m_proc = _load_proc(mem_proc)
            m_orch: list[dict] = []
            if m_res.get("timed_out"):
                m_orch.append({"stage": "memory_timeout", "reason": "memory probe timed out; killed"})
            elif m_res.get("exit_code") != 0:
                err = (m_proc or {}).get("error") or (m_parsed.get("validation") or {}).get("error")
                m_orch.append(
                    {
                        "stage": "memory_exit",
                        "reason": f"kem_bench --memory-probe exited {m_res.get('exit_code')}"
                        + (f" ({err})" if err else ""),
                    }
                )
            if not mem_jsonl.is_file() or not m_records:
                m_orch.append({"stage": "memory_missing_jsonl", "reason": "memory.jsonl was not produced or empty"})
            if m_proc is None:
                m_orch.append({"stage": "memory_missing_process_json", "reason": "memory.process.json was not produced"})
            elif m_proc.get("status") == "failed":
                m_orch.append({"stage": "memory_process_failed", "reason": str(m_proc.get("error") or "process JSON status failed")})
            if m_parse_errors:
                m_orch.append({"stage": "memory_malformed_jsonl", "reason": "; ".join(m_parse_errors[:3])})
            m_ok = not m_orch and m_res.get("exit_code") == 0 and m_parsed["measure_total"] > 0
            if not m_ok and not m_orch:
                m_orch.append({"stage": "memory_no_records", "reason": "memory probe produced no measured records"})
            mem_reason = "; ".join(f"{f['stage']}: {f['reason']}" for f in m_orch) if m_orch else None
            memory = {
                "status": "ok" if m_ok else "failed",
                "exit_code": m_res.get("exit_code"),
                "timed_out": bool(m_res.get("timed_out")),
                "duration_ms": round((m_finished - m_started).total_seconds() * 1000.0, 2),
                "command": mem_cmd,
                "ld_preload": str(ctx.path("libmemcount")),
                "jsonl": relpath_str(mem_jsonl, run_dir),
                "process_json": relpath_str(mem_proc, run_dir),
                "stdout_log": relpath_str(mem_out, run_dir),
                "stderr_log": relpath_str(mem_err, run_dir),
                "records": len(m_records),
                "measure_samples": m_parsed["measure_samples"],
                "measure_total": m_parsed["measure_total"],
                "memory_samples": m_parsed["memory_samples"],
                "validation_ok": m_parsed["validation_ok"],
                "process_status": (m_proc or {}).get("status"),
                "memory_hook": (m_proc or {}).get("memory_hook"),
                "rss": (m_proc or {}).get("rss"),
                "failure_reason": mem_reason,
            }
            algo_result["memory"] = memory
            if m_ok:
                result["memory"]["ran"].append(name)
                logger.info(f"KEM {name}: memory probe ok ({m_parsed['memory_samples']} memory samples)")
            else:
                result["memory"]["failed"].append({"algorithm": name, "reason": mem_reason})
                failure_path = raw_dir / "memory.failure.json"
                atomic_write_json(
                    failure_path,
                    {
                        "schema_version": "1.0",
                        "record_type": "orchestrator_failure",
                        "benchmark": "kem",
                        "stage": "memory",
                        "algorithm": name,
                        "status": "failed",
                        "reason": mem_reason,
                        "exit_code": m_res.get("exit_code"),
                        "orchestrator_failures": m_orch,
                        "jsonl": relpath_str(mem_jsonl, run_dir),
                        "process_json": relpath_str(mem_proc, run_dir) if mem_proc.is_file() else None,
                        "command": mem_cmd,
                        "started_utc": iso_utc(m_started),
                        "finished_utc": iso_utc(m_finished),
                        "generated_at_utc": iso_utc(),
                    },
                )
                algo_result["memory_failure_json"] = relpath_str(failure_path, run_dir)
                logger.warn(f"KEM {name}: memory probe FAILED: {mem_reason}")

        # ---------------- optional perf stat run ------------------------------
        if perf_info.get("available") and not skip_perf and timing_status == "ok":
            perf_dir = raw_dir / "perf"
            perf_dir.mkdir(parents=True, exist_ok=True)
            perf_log = raw_dir / "perf.log"
            perf_json = perf_dir / "perf.json"
            perf_cfg = ctx.bench_section("perf", default={}) or {}
            events = [str(e) for e in (perf_cfg.get("events") or ["cycles", "instructions"])]
            perf_timeout = float(perf_cfg.get("timeout_s") or 15)
            perf_cmd = [
                shutil.which("perf") or "perf",
                "stat",
                "-e",
                ",".join(events),
                "-o",
                str(perf_log),
                "--",
                str(ctx.path("kem_bench")),
                "--single-algorithm",
                "--algorithm",
                name,
                "--operations",
                ",".join(ops),
                "--warmup",
                "1",
                "--iterations",
                "3",
                "--time-budget",
                "5",
                "--jsonl",
                str(perf_dir / "timing.jsonl"),
                "--process-json",
                str(perf_dir / "process.json"),
                "--run-id",
                run_id,
                "--profile",
                ctx.profile_name,
                "--environment-class",
                env_class or "unknown",
                "--tool-version",
                ctx.tool_version,
                "--family",
                family,
                "--category",
                "pure_pq",
                "--group",
                "",
            ]
            p_res = run_capture(perf_cmd, env=ctx.child_env(), timeout=max(60.0, perf_timeout + 45.0))
            raw_perf_text = ""
            if perf_log.is_file():
                try:
                    raw_perf_text = perf_log.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    raw_perf_text = ""
            combined = raw_perf_text + "\n" + (p_res.get("stderr") or "") + "\n" + (p_res.get("stdout") or "")
            parsed_perf = _parse_perf_output(combined)
            perf_ok = p_res.get("exit_code") == 0 and (
                parsed_perf.get("cycles") is not None or parsed_perf.get("instructions") is not None
            )
            perf_reason = None
            if not perf_ok:
                if p_res.get("timed_out"):
                    perf_reason = f"perf stat timed out after {perf_timeout}s"
                elif p_res.get("exit_code") != 0:
                    perf_reason = f"perf stat exited {p_res.get('exit_code')}: {_tail(p_res.get('stderr') or p_res.get('stdout'), 300)}"
                else:
                    perf_reason = "perf stat produced no usable counters (PMU not available?)"
            payload = {
                "schema_version": "1.0",
                "record_type": "perf_measurement",
                "algorithm": name,
                "available": bool(perf_ok),
                "reason": perf_reason,
                "events_requested": events,
                "events": {"cycles": parsed_perf.get("cycles"), "instructions": parsed_perf.get("instructions")},
                "exit_code": p_res.get("exit_code"),
                "raw_log": relpath_str(perf_log, run_dir) if perf_log.is_file() else None,
                "command": perf_cmd,
                "wall_ms": p_res.get("duration_ms"),
                "captured_at_utc": iso_utc(),
                "note": "short separate perf stat run (warmup=1, iterations=3, budget=5s); aggregate process counters, not per-operation",
            }
            atomic_write_json(perf_json, payload)
            perf_rec = {
                "available": bool(perf_ok),
                "reason": perf_reason,
                "cycles": parsed_perf.get("cycles"),
                "instructions": parsed_perf.get("instructions"),
                "log": relpath_str(perf_log, run_dir) if perf_log.is_file() else None,
                "json": relpath_str(perf_json, run_dir),
                "exit_code": p_res.get("exit_code"),
            }
            algo_result["perf"] = perf_rec
            perf_info["per_algorithm"][name] = perf_rec
            perf_info["counts"][name] = {
                "cycles": parsed_perf.get("cycles"),
                "instructions": parsed_perf.get("instructions"),
            }
            if perf_rec["log"]:
                perf_info["logs"].append(perf_rec["log"])
            if not perf_ok:
                result["warnings"].append(f"perf stat failed for {name}: {perf_reason}")
                logger.warn(f"KEM {name}: perf stat failed: {perf_reason}")

    finished = utc_now()
    result["finished_utc"] = iso_utc(finished)
    result["duration_s"] = round((finished - started).total_seconds(), 3)
    result["perf"] = perf_info
    if result["perf"].get("available") and not result["perf"].get("logs"):
        # available probe but no algorithm produced counters
        if all(not (v or {}).get("available") for v in (result["perf"].get("per_algorithm") or {}).values()) and result["perf"].get("per_algorithm"):
            result["perf"]["available"] = False
            result["perf"]["reason"] = "perf probe succeeded but per-algorithm perf stat runs produced no counters"

    # ---- exit code hint ------------------------------------------------------
    if result["correctness_failures"]:
        result["exit_code_hint"] = int(ExitCode.BASELINE)
    elif result["target_failures"]:
        result["exit_code_hint"] = int(ExitCode.TARGET)
    else:
        result["exit_code_hint"] = int(ExitCode.OK)
    return result


def _load_proc(path: Path) -> Optional[dict]:
    if not path.is_file():
        return None
    try:
        obj = load_json_file(path, required=False, what="process JSON")
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None
