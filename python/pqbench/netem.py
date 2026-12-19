"""RTT scenario preparation: loopback ping and isolated netem/netns setup.

Actual RTT is always *measured* (never assumed).  For the netem scenario the
network namespaces, veth pair and netem qdiscs are created by
``scripts/netem_env.sh``; if root/CAP_NET_ADMIN or netem is unavailable the
scenario is marked ``skipped`` with an explicit reason and no RTT is invented.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any, Optional

from .config import ConfigContext
from .errors import ExitCode, PqbenchError
from .util import atomic_write_json, iso_utc, run_capture, utc_now

SCRIPT_EXIT_REASONS = {
    10: ("permission_denied", "root or CAP_NET_ADMIN is required to create network namespaces and netem qdiscs"),
    11: (
        "netem_unavailable",
        "the kernel network-namespace, veth or sch_netem facility is unavailable in this environment",
    ),
    12: ("setup_failed", "netem/netns setup failed"),
    13: ("tools_missing", "required tool (ip/tc/ping) is missing"),
    14: ("teardown_failed", "netem teardown left resources behind"),
}


def _script(ctx: ConfigContext) -> Path:
    return ctx.repo_root / "scripts" / "netem_env.sh"


def _parse_ping(text: str) -> dict:
    """Parse Linux iputils ping output; returns measured values or error."""
    out: dict[str, Any] = {
        "measured": False,
        "mean_ms": None,
        "min_ms": None,
        "max_ms": None,
        "mdev_ms": None,
        "packets_transmitted": None,
        "packets_received": None,
        "loss_pct": None,
        "error": None,
    }
    m = re.search(
        r"(?:rtt|round-trip)\s+min/avg/max(?:/mdev)?\s*=\s*([0-9.]+)/([0-9.]+)/([0-9.]+)(?:/([0-9.]+))?\s*ms",
        text,
    )
    if m:
        out["min_ms"] = float(m.group(1))
        out["mean_ms"] = float(m.group(2))
        out["max_ms"] = float(m.group(3))
        if m.group(4) is not None:
            out["mdev_ms"] = float(m.group(4))
    pm = re.search(r"(\d+)\s+packets transmitted,\s*(\d+)\s+(?:packets\s+)?received", text)
    if pm:
        out["packets_transmitted"] = int(pm.group(1))
        out["packets_received"] = int(pm.group(2))
    lm = re.search(r"([0-9.]+)%\s+packet loss", text)
    if lm:
        out["loss_pct"] = float(lm.group(1))
    if out["mean_ms"] is not None and out["packets_received"]:
        out["measured"] = True
    elif out["error"] is None:
        out["error"] = "could not parse ping RTT statistics from output"
    return out


def _rtt_block(
    parsed: dict,
    *,
    scenario: dict,
    raw_log: str,
    command: list[str],
    packets_expected: int,
) -> dict:
    configured = scenario.get("configured_rtt_ms")
    tolerance = scenario.get("tolerance_ms")
    measured = bool(parsed.get("measured"))
    mean_ms = parsed.get("mean_ms")
    within = None
    if measured and isinstance(configured, (int, float)) and isinstance(tolerance, (int, float)):
        within = abs(float(mean_ms) - float(configured)) <= float(tolerance)
    return {
        "measured": measured,
        "configured_rtt_ms": configured,
        "tolerance_ms": tolerance,
        "within_tolerance": within,
        "mean_ms": mean_ms,
        "min_ms": parsed.get("min_ms"),
        "max_ms": parsed.get("max_ms"),
        "mdev_ms": parsed.get("mdev_ms"),
        "count": parsed.get("packets_received"),
        "count_requested": packets_expected,
        "packets_transmitted": parsed.get("packets_transmitted"),
        "packets_received": parsed.get("packets_received"),
        "loss_pct": parsed.get("loss_pct"),
        "interval_s": scenario.get("ping_interval_s"),
        "raw_log": raw_log,
        "command": command,
        "error": parsed.get("error"),
    }


def _alias_actual(block: dict) -> dict:
    """Alias object with the field names report-dev accepts (actual_rtt_ms)."""
    return {
        "mean": block.get("mean_ms"),
        "min": block.get("min_ms"),
        "max": block.get("max_ms"),
        "mdev": block.get("mdev_ms"),
        "count": block.get("count"),
        "configured_rtt_ms": block.get("configured_rtt_ms"),
        "tolerance_ms": block.get("tolerance_ms"),
        "within_tolerance": block.get("within_tolerance"),
    }


def _write_rtt_raw(run_dir: Path, scenario_id: str, payload: dict) -> str:
    rel = f"raw/rtt/{scenario_id}.json"
    target = run_dir / rel
    atomic_write_json(target, payload)
    return rel


def _build_scenario_runtime(
    ctx: ConfigContext,
    scenario: dict,
    *,
    status: str,
    reason: Optional[str],
    rtt_block: dict,
    raw_rtt: Optional[str],
    ping_log: Optional[str],
    setup_log: Optional[str] = None,
    teardown_log: Optional[str] = None,
    netns: Optional[dict] = None,
    warnings: Optional[list[str]] = None,
    required: bool = False,
    required_source: str = "",
) -> dict:
    block = {
        "id": scenario.get("id"),
        "mode": scenario.get("mode"),
        "configured_rtt_ms": scenario.get("configured_rtt_ms"),
        "required": bool(required),
        "required_source": required_source,
        "status": status,
        "reason": reason,
        "bind_host": scenario.get("bind_host"),
        "target_host": scenario.get("client_host"),
        "rtt_actual": rtt_block,
        "actual_rtt_ms": _alias_actual(rtt_block),
        "raw_rtt": raw_rtt,
        "ping_log": ping_log,
        "setup_log": setup_log,
        "teardown_log": teardown_log,
        "netns": netns,
        "warnings": list(warnings or []),
    }
    return block


def prepare_scenario(
    ctx: ConfigContext,
    scenario: dict,
    run_dir: Path,
    *,
    log_dir: Optional[Path] = None,
    required: bool = False,
    required_source: str = "",
    keep_netem: bool = True,
) -> dict:
    """Measure RTT and (for netem) set up the isolated network environment.

    Returns a scenario runtime dict.  ``status`` is ``ok`` or ``skipped``;
    never raises for missing permissions/netem (caller decides exit code 6
    from ``required``/``--allow-missing-rtt``).  Raises config errors (exit 2)
    only for a malformed scenario definition.
    """
    run_dir = Path(run_dir)
    logs_dir = Path(log_dir) if log_dir is not None else run_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    scenario_id = str(scenario.get("id"))
    mode = scenario.get("mode")
    warnings: list[str] = []
    configured = scenario.get("configured_rtt_ms")
    tolerance = scenario.get("tolerance_ms")
    ping_count = int(scenario.get("ping_count", 10) or 10)
    ping_interval = scenario.get("ping_interval_s", 0.2)
    # iputils localizes both labels and decimal separators.
    ping_env = dict(os.environ, LC_ALL="C")

    if mode == "loopback":
        target = str(scenario.get("client_host") or scenario.get("bind_host"))
        ping_bin = shutil.which("ping")
        ping_log_rel = f"logs/ping_{scenario_id}.log"
        ping_log_path = logs_dir / f"ping_{scenario_id}.log"
        if not ping_bin:
            parsed = {"measured": False, "error": "ping binary not found; loopback RTT could not be measured"}
            command: list[str] = []
            ping_log_path.write_text("ping unavailable\n", encoding="utf-8")
            warnings.append("loopback RTT not measured: ping binary not found")
        else:
            command = [ping_bin, "-c", str(ping_count), "-i", str(ping_interval), "-W", "2", target]
            res = run_capture(command, env=ping_env, timeout=max(15.0, ping_count * float(ping_interval or 0.2) + 10.0))
            text = (res.get("stdout") or "") + (res.get("stderr") or "")
            ping_log_path.write_text(
                f"$ {' '.join(command)}\n# exit_code={res['exit_code']}\n{text}",
                encoding="utf-8",
            )
            parsed = _parse_ping(text)
            if res["exit_code"] != 0 and parsed.get("error") is None:
                parsed["error"] = f"ping exited {res['exit_code']}"
            if not parsed.get("measured"):
                warnings.append(f"loopback RTT measurement failed: {parsed.get('error')}")
        rtt = _rtt_block(parsed, scenario=scenario, raw_log=ping_log_rel, command=command, packets_expected=ping_count)
        status = "ok" if rtt["measured"] else "skipped"
        reason = None if rtt["measured"] else rtt["error"]
        raw_payload = {
            "status": status,
            "reason": reason,
            "schema_version": "1.0",
            "record_type": "rtt_measurement",
            "scenario": scenario_id,
            "mode": mode,
            "measured_at_utc": iso_utc(),
            "target": target,
            "rtt_actual": rtt,
            "raw_log": ping_log_rel,
        }
        raw_rel = _write_rtt_raw(run_dir, scenario_id, raw_payload)
        return _build_scenario_runtime(
            ctx,
            scenario,
            status=status,
            reason=reason,
            rtt_block=rtt,
            raw_rtt=raw_rel,
            ping_log=ping_log_rel,
            warnings=warnings,
            required=required,
            required_source=required_source,
        )

    if mode != "netem_netns":
        raise PqbenchError(f"unsupported scenario mode {mode!r} for {scenario_id!r}", ExitCode.USAGE)

    # ---- netem/netns scenario ----------------------------------------------
    script = _script(ctx)
    setup_cfg_log = str(scenario.get("setup_log") or "logs/netem_setup.log")
    setup_log_rel = setup_cfg_log if setup_cfg_log.startswith("logs/") else f"logs/{Path(setup_cfg_log).name}"
    setup_log_path = run_dir / setup_log_rel
    setup_log_path.parent.mkdir(parents=True, exist_ok=True)
    netns_meta = {
        "server_ns": scenario.get("server_ns"),
        "client_ns": scenario.get("client_ns"),
        "server_veth": scenario.get("server_veth"),
        "client_veth": scenario.get("client_veth"),
        "server_cidr": scenario.get("server_cidr"),
        "client_cidr": scenario.get("client_cidr"),
        "one_way_delay_ms": scenario.get("one_way_delay_ms"),
        "configured_rtt_ms": configured,
    }
    empty_rtt = {
        "measured": False,
        "configured_rtt_ms": configured,
        "tolerance_ms": tolerance,
        "within_tolerance": None,
        "mean_ms": None,
        "min_ms": None,
        "max_ms": None,
        "mdev_ms": None,
        "count": None,
        "count_requested": ping_count,
        "packets_transmitted": None,
        "packets_received": None,
        "loss_pct": None,
        "interval_s": ping_interval,
        "raw_log": None,
        "command": [],
        "error": None,
    }

    if not script.is_file():
        reason = f"netem_unavailable: helper script not found: {script}"
        setup_log_path.write_text(reason + "\n", encoding="utf-8")
        rtt = dict(empty_rtt, error=reason)
        raw_rel = _write_rtt_raw(
            run_dir,
            scenario_id,
            {
                "schema_version": "1.0",
                "record_type": "rtt_measurement",
                "scenario": scenario_id,
                "mode": mode,
                "status": "skipped",
                "reason": reason,
                "measured_at_utc": iso_utc(),
                "rtt_actual": rtt,
            },
        )
        return _build_scenario_runtime(
            ctx,
            scenario,
            status="skipped",
            reason=reason,
            rtt_block=rtt,
            raw_rtt=raw_rel,
            ping_log=None,
            setup_log=setup_log_rel,
            netns=netns_meta,
            warnings=warnings,
            required=required,
            required_source=required_source,
        )

    setup_args = [
        "bash",
        str(script),
        "setup",
        "--server-ns",
        str(scenario.get("server_ns")),
        "--client-ns",
        str(scenario.get("client_ns")),
        "--server-veth",
        str(scenario.get("server_veth")),
        "--client-veth",
        str(scenario.get("client_veth")),
        "--server-cidr",
        str(scenario.get("server_cidr")),
        "--client-cidr",
        str(scenario.get("client_cidr")),
        "--delay-ms",
        str(scenario.get("one_way_delay_ms", 25)),
        "--log",
        str(setup_log_path),
    ]
    setup = run_capture(setup_args, timeout=45.0)
    setup_text = (setup.get("stdout") or "") + (setup.get("stderr") or "")
    with setup_log_path.open("a", encoding="utf-8") as fh:
        fh.write(
            f"# command: {' '.join(setup_args)}\n# exit_code={setup['exit_code']}\n"
            f"# started_utc={setup['started_utc']} finished_utc={setup['finished_utc']}\n{setup_text}\n"
        )
    if setup["exit_code"] != 0:
        code = int(setup["exit_code"])
        rkey, rdesc = SCRIPT_EXIT_REASONS.get(code, ("setup_failed", "netem/netns setup failed"))
        if code in (10, 11, 12, 13):
            detail_line = next(
                (ln for ln in setup_text.splitlines() if ln.startswith("FAILED ")),
                (setup_text.strip().splitlines() or [""])[-1],
            )
            reason = f"{rkey}: {rdesc}" + (f" ({detail_line})" if detail_line else "")
        else:
            reason = f"netem setup failed with exit {code}"
        warnings.append(f"scenario {scenario_id} skipped: {reason}")
        rtt = dict(empty_rtt, error=reason)
        raw_rel = _write_rtt_raw(
            run_dir,
            scenario_id,
            {
                "schema_version": "1.0",
                "record_type": "rtt_measurement",
                "scenario": scenario_id,
                "mode": mode,
                "status": "skipped",
                "reason": reason,
                "measured_at_utc": iso_utc(),
                "setup": {"exit_code": code, "log": setup_log_rel, "command": setup_args},
                "rtt_actual": rtt,
            },
        )
        return _build_scenario_runtime(
            ctx,
            scenario,
            status="skipped",
            reason=reason,
            rtt_block=rtt,
            raw_rtt=raw_rel,
            ping_log=None,
            setup_log=setup_log_rel,
            netns=netns_meta,
            warnings=warnings,
            required=required,
            required_source=required_source,
        )

    # ---- measure RTT from the client namespace -------------------------------
    target = str(scenario.get("client_host") or scenario.get("bind_host"))
    ping_args = [
        "bash",
        str(script),
        "ping",
        "--client-ns",
        str(scenario.get("client_ns")),
        "--target",
        target,
        "--count",
        str(ping_count),
        "--interval",
        str(ping_interval),
        "--log",
        str(setup_log_path),
    ]
    ping = run_capture(ping_args, env=ping_env, timeout=max(20.0, ping_count * float(ping_interval or 0.2) + 15.0))
    ping_text = (ping.get("stdout") or "") + (ping.get("stderr") or "")
    ping_log_rel = f"logs/ping_{scenario_id}.log"
    ping_log_path = logs_dir / f"ping_{scenario_id}.log"
    ping_log_path.write_text(
        f"$ {' '.join(ping_args)}\n# exit_code={ping['exit_code']}\n{ping_text}",
        encoding="utf-8",
    )
    parsed = _parse_ping(ping_text)
    if ping["exit_code"] != 0 and parsed.get("error") is None:
        parsed["error"] = f"ping exited {ping['exit_code']}"
    if not parsed.get("measured"):
        warnings.append(f"netem RTT measurement failed: {parsed.get('error')}")
    rtt = _rtt_block(
        parsed,
        scenario=scenario,
        raw_log=ping_log_rel,
        command=ping_args,
        packets_expected=ping_count,
    )
    if rtt.get("within_tolerance") is False:
        warnings.append(
            f"scenario {scenario_id}: measured mean RTT {rtt.get('mean_ms')} ms outside configured "
            f"{configured} ms +/- {tolerance} ms (recorded, not adjusted)"
        )
    status = "ok" if rtt["measured"] else "skipped"
    reason = None if rtt["measured"] else rtt["error"]
    # The runner only tears down runnable scenarios. A successful setup with a
    # failed ping must therefore be unwound here.
    teardown = None
    if not rtt["measured"] or not keep_netem:
        teardown = teardown_scenario(ctx, scenario, run_dir, log_dir=log_dir)
        if not teardown.get("ok"):
            warnings.append(f"netem teardown failed: {teardown.get('error') or teardown.get('reason')}")
    raw_rel = _write_rtt_raw(
        run_dir,
        scenario_id,
        {
            "schema_version": "1.0",
            "record_type": "rtt_measurement",
            "scenario": scenario_id,
            "mode": mode,
            "status": status,
            "reason": reason,
            "measured_at_utc": iso_utc(),
            "target": target,
            "netns": netns_meta,
            "setup": {"exit_code": 0, "log": setup_log_rel, "command": setup_args},
            "ping": {"exit_code": ping["exit_code"], "log": ping_log_rel, "command": ping_args},
            "rtt_actual": rtt,
            "raw_log": ping_log_rel,
            "warnings": warnings,
        },
    )
    return _build_scenario_runtime(
        ctx,
        scenario,
        status=status,
        reason=reason,
        teardown_log=(teardown or {}).get("log"),
        rtt_block=rtt,
        raw_rtt=raw_rel,
        ping_log=ping_log_rel,
        setup_log=setup_log_rel,
        netns=netns_meta,
        warnings=warnings,
        required=required,
        required_source=required_source,
    )


def teardown_scenario(
    ctx: ConfigContext,
    scenario: dict,
    run_dir: Path,
    *,
    log_dir: Optional[Path] = None,
) -> dict:
    """Tear down netem namespaces for a netem scenario (idempotent)."""
    if scenario.get("mode") != "netem_netns":
        return {"ok": True, "skipped": True, "reason": "not a netem scenario"}
    run_dir = Path(run_dir)
    logs_dir = Path(log_dir) if log_dir is not None else run_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    script = _script(ctx)
    log_rel = "logs/netem_teardown.log"
    log_path = run_dir / log_rel
    if not script.is_file():
        return {"ok": False, "reason": f"helper script not found: {script}", "log": None}
    args = [
        "bash",
        str(script),
        "teardown",
        "--server-ns",
        str(scenario.get("server_ns")),
        "--client-ns",
        str(scenario.get("client_ns")),
        "--server-veth",
        str(scenario.get("server_veth")),
        "--client-veth",
        str(scenario.get("client_veth")),
    ]
    res = run_capture(args, timeout=30.0)
    text = (res.get("stdout") or "") + (res.get("stderr") or "")
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(
            f"# command: {' '.join(args)}\n# exit_code={res['exit_code']}\n"
            f"# finished_utc={res['finished_utc']}\n{text}\n"
        )
    return {
        "ok": res["exit_code"] == 0,
        "exit_code": res["exit_code"],
        "log": log_rel,
        "error": None if res["exit_code"] == 0 else (text.strip().splitlines() or [""])[-1],
    }
