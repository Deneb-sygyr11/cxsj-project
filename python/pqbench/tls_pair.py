"""Launch one pair of ``tls_bench`` server/client processes for a group.

Shared by discovery smoke tests and the TLS benchmark runner.  Handles:

* isolated netns prefixes (``ip netns exec``) and ``taskset`` CPU affinity,
* ephemeral port ready-file handshake,
* per-side timeouts plus process-group kill (never leaves a server hanging),
* raw JSONL / process JSON / log files (paths chosen by the caller),
* a structured pair result including orchestrator-level failures.

Orchestrator-level failures (ready timeout, killed process, missing output,
unexpected exit code) are recorded explicitly; handshake-level failures are
left in the raw JSONL records for the aggregation layer.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import signal
import subprocess
import time
from pathlib import Path
from typing import Any, Mapping, Optional

from .config import ConfigContext
from .util import (
    atomic_write_json,
    iso_utc,
    load_json_file,
    load_jsonl,
    relpath_str,
    utc_now,
)


def _kill_group(proc: subprocess.Popen, *, grace: float = 1.5) -> None:
    """Terminate a process group: SIGTERM, then SIGKILL after ``grace``."""
    if proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.terminate()
        except OSError:
            pass
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return
        time.sleep(0.05)
    if proc.poll() is None:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass


def _wait_proc(proc: subprocess.Popen, timeout: float) -> tuple[Optional[int], bool]:
    """Wait for a process; returns ``(exit_code, timed_out)``."""
    try:
        code = proc.wait(timeout=max(0.1, timeout))
        return code, False
    except subprocess.TimeoutExpired:
        return None, True


def _scenario_subnet(scenario: Mapping[str, Any]) -> Optional[str]:
    if scenario.get("mode") != "netem_netns":
        return None
    cidr = scenario.get("server_cidr")
    if not cidr:
        return None
    try:
        return str(ipaddress.ip_network(str(cidr), strict=False))
    except ValueError:
        return None


def _meta_flags(
    ctx: ConfigContext,
    *,
    group_meta: Mapping[str, Any],
    run_id: str,
    env_class: str,
    scenario_id: str,
) -> list[str]:
    args: list[str] = []

    def add(flag: str, value: Any) -> None:
        if value is None or value == "":
            return
        args.extend([flag, str(value)])

    add("--group", group_meta.get("group"))
    add("--algorithm", group_meta.get("algorithm"))
    add("--family", group_meta.get("family"))
    add("--category", group_meta.get("category"))
    add("--classical-component", group_meta.get("classical_component"))
    add("--run-id", run_id)
    add("--profile", ctx.profile_name)
    add("--environment-class", env_class or "unknown")
    add("--tool-version", ctx.tool_version)
    add("--scenario", scenario_id)
    return args


def build_commands(
    ctx: ConfigContext,
    *,
    group_meta: Mapping[str, Any],
    scenario: Mapping[str, Any],
    scenario_id: str,
    cert_path: Path,
    key_path: Path,
    out_dir: Path,
    log_dir: Path,
    prefix: str,
    handshakes: int,
    warmup: int,
    run_id: str,
    env_class: str,
    affinity: Mapping[str, Any],
    ready_path: Optional[Path] = None,
    port: Optional[int] = None,
    memory_probe: bool = False,
    rss_trace: bool = True,
    idle_timeout_ms: Optional[int] = None,
    handshake_timeout_ms: Optional[int] = None,
    connect_timeout_ms: Optional[int] = None,
    bytes_scope: Optional[str] = None,
    extra_server_args: Optional[list[str]] = None,
    extra_client_args: Optional[list[str]] = None,
) -> dict:
    """Build server/client argv and file layout for one handshake pair."""
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    prefix_cmd: list[str] = []
    if scenario.get("mode") == "netem_netns":
        prefix_cmd = ["ip", "netns", "exec", str(scenario.get("server_ns"))]
    server_aff = list(affinity.get("server_taskset") or []) if affinity.get("pinned") else []
    client_aff = list(affinity.get("client_taskset") or []) if affinity.get("pinned") else []
    client_prefix = ["ip", "netns", "exec", str(scenario.get("client_ns"))] if scenario.get("mode") == "netem_netns" else []

    out_dir = Path(out_dir)
    log_dir = Path(log_dir)
    ready_path = ready_path or (log_dir / f"{prefix}.server.ready")
    files = {
        "server_jsonl": out_dir / f"{prefix}.server.jsonl",
        "client_jsonl": out_dir / f"{prefix}.client.jsonl",
        "server_process": out_dir / f"{prefix}.server.process.json",
        "client_process": out_dir / f"{prefix}.client.process.json",
        "server_log": log_dir / f"{prefix}.server.log",
        "client_log": log_dir / f"{prefix}.client.log",
        "ready": ready_path,
        "failure": out_dir / "failure.json",
    }

    provider_dir = str(ctx.path("provider_lib_dir"))
    timeout_ms = int(handshake_timeout_ms or tls_cfg.get("handshake_timeout_ms") or 5000)
    connect_ms = int(connect_timeout_ms or tls_cfg.get("connect_timeout_ms") or 5000)
    idle_ms = int(idle_timeout_ms or tls_cfg.get("server_idle_timeout_ms") or 15000)
    common = _meta_flags(
        ctx,
        group_meta=group_meta,
        run_id=run_id,
        env_class=env_class,
        scenario_id=scenario_id,
    )
    common += ["--provider-path", provider_dir]
    if tls_cfg.get("tcp_nodelay", False):
        common.append("--tcp-nodelay")
    subnet = _scenario_subnet(scenario)
    if subnet:
        common += ["--allow-subnet", subnet]
    if bytes_scope:
        common += ["--bytes-scope", str(bytes_scope)]

    server_cmd = (
        prefix_cmd
        + server_aff
        + [
            str(ctx.path("tls_bench")),
            "server",
            "--cert",
            str(cert_path),
            "--key",
            str(key_path),
            "--port",
            "0",
            "--bind-host",
            str(scenario.get("bind_host")),
            "--handshakes",
            str(int(handshakes)),
            "--warmup",
            str(int(warmup)),
            "--timeout-ms",
            str(timeout_ms),
            "--idle-timeout-ms",
            str(idle_ms),
            "--ready-file",
            str(ready_path),
            "--jsonl",
            str(files["server_jsonl"]),
            "--process-json",
            str(files["server_process"]),
        ]
        + common
        + (["--rss-trace"] if rss_trace else [])
        + (["--memory-probe"] if memory_probe else [])
        + list(extra_server_args or [])
    )
    client_cmd_prefix = (
        client_prefix
        + client_aff
        + [
            str(ctx.path("tls_bench")),
            "client",
            "--cert",
            str(cert_path),
            "--host",
            str(scenario.get("client_host") or scenario.get("bind_host")),
        ]
    )

    def make_client_cmd(port_value: int) -> list[str]:
        return (
            client_cmd_prefix
            + [
                "--port",
                str(int(port_value)),
                "--handshakes",
                str(int(handshakes)),
                "--warmup",
                str(int(warmup)),
                "--connect-timeout-ms",
                str(connect_ms),
                "--timeout-ms",
                str(timeout_ms),
                "--jsonl",
                str(files["client_jsonl"]),
                "--process-json",
                str(files["client_process"]),
            ]
            + common
            + (["--rss-trace"] if rss_trace else [])
            + (["--memory-probe"] if memory_probe else [])
            + list(extra_client_args or [])
        )

    return {
        "server_cmd": server_cmd,
        "make_client_cmd": make_client_cmd,
        "files": files,
        "server_prefix": prefix_cmd + server_aff,
        "client_prefix": client_prefix + client_aff,
        "connect_timeout_ms": connect_ms,
        "handshake_timeout_ms": timeout_ms,
        "idle_timeout_ms": idle_ms,
        "subnet": subnet,
    }


def run_tls_pair(
    ctx: ConfigContext,
    *,
    group_meta: Mapping[str, Any],
    scenario: Mapping[str, Any],
    scenario_id: str,
    certs: Mapping[str, Any],
    out_dir: Path,
    log_dir: Path,
    prefix: str,
    handshakes: int,
    warmup: int,
    run_id: str,
    env_class: str,
    affinity: Mapping[str, Any],
    memory_probe: bool = False,
    rss_trace: bool = True,
    idle_timeout_ms: Optional[int] = None,
    handshake_timeout_ms: Optional[int] = None,
    connect_timeout_ms: Optional[int] = None,
    server_ready_timeout_s: Optional[float] = None,
    bytes_scope: Optional[str] = None,
    write_failure_json: bool = True,
    failure_stage: str = "timing",
    extra_server_args: Optional[list[str]] = None,
    extra_client_args: Optional[list[str]] = None,
    extra_env: Optional[Mapping[str, str]] = None,
    failure_name: Optional[str] = None,
    client_timeout_s: Optional[float] = None,
) -> dict:
    """Run one server/client pair; always cleans up children; never raises for timeouts."""
    out_dir = Path(out_dir)
    log_dir = Path(log_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    tls_cfg = ctx.bench_section("tls", default={}) or {}
    ready_timeout = float(server_ready_timeout_s if server_ready_timeout_s is not None else (tls_cfg.get("server_ready_timeout_s") or 20))
    run_id_safe = run_id
    started = utc_now()
    started_mono = time.monotonic()
    group = str(group_meta.get("group"))
    result: dict[str, Any] = {
        "schema_version": "1.0",
        "record_type": "tls_pair",
        "run_id": run_id_safe,
        "group": group,
        "algorithm": group_meta.get("algorithm"),
        "family": group_meta.get("family"),
        "category": group_meta.get("category"),
        "classical_component": group_meta.get("classical_component"),
        "scenario": scenario_id,
        "mode": "memory_probe" if memory_probe else "timing",
        "stage": failure_stage,
        "prefix": prefix,
        "handshakes": int(handshakes),
        "warmup": int(warmup),
        "started_utc": iso_utc(started),
        "finished_utc": None,
        "duration_ms": None,
        "port": None,
        "ready_ms": None,
        "status": "ok",
        "pair_ok": False,
        "attempts_ok": None,
        "orchestrator_failures": [],
        "server": {
            "pid": None,
            "exit_code": None,
            "timed_out": False,
            "killed": False,
            "process_json": None,
            "process_present": False,
            "process_status": None,
            "jsonl": None,
            "records": 0,
            "log": None,
            "command": None,
        },
        "client": {
            "pid": None,
            "exit_code": None,
            "timed_out": False,
            "killed": False,
            "process_json": None,
            "process_present": False,
            "process_status": None,
            "jsonl": None,
            "records": 0,
            "log": None,
            "command": None,
        },
        "records": {"client": 0, "server": 0},
        "pair": None,
        "failure_json": None,
        "files": {},
    }
    try:
        fail_file = failure_name or ("failure.json" if prefix == "timing" else f"{prefix}.failure.json")
        files = {
            "server_jsonl": out_dir / f"{prefix}.server.jsonl",
            "client_jsonl": out_dir / f"{prefix}.client.jsonl",
            "server_process": out_dir / f"{prefix}.server.process.json",
            "client_process": out_dir / f"{prefix}.client.process.json",
            "server_log": log_dir / f"{prefix}.server.log",
            "client_log": log_dir / f"{prefix}.client.log",
            "ready": log_dir / f"{prefix}.server.ready",
            "failure": out_dir / fail_file,
        }
        result["files"] = {k: relpath_str(v, ctx.repo_root) for k, v in files.items()}
        for stale in (files["ready"], files["server_process"], files["client_process"]):
            try:
                stale.unlink()
            except OSError:
                pass
        # Do not leave stale raw output from an earlier attempt of the same prefix.
        for stale in (files["server_jsonl"], files["client_jsonl"]):
            try:
                stale.unlink()
            except OSError:
                pass

        cmds = build_commands(
            ctx,
            group_meta=group_meta,
            scenario=scenario,
            scenario_id=scenario_id,
            cert_path=Path(str(certs["cert_abs"])),
            key_path=Path(str(certs["key_abs"])),
            out_dir=out_dir,
            log_dir=log_dir,
            prefix=prefix,
            handshakes=handshakes,
            warmup=warmup,
            run_id=run_id,
            env_class=env_class,
            affinity=affinity,
            memory_probe=memory_probe,
            rss_trace=rss_trace,
            idle_timeout_ms=idle_timeout_ms,
            handshake_timeout_ms=handshake_timeout_ms,
            connect_timeout_ms=connect_timeout_ms,
            bytes_scope=bytes_scope,
            extra_server_args=extra_server_args,
            extra_client_args=extra_client_args,
        )
        server_cmd = cmds["server_cmd"]
        result["server"]["command"] = server_cmd

        env = ctx.child_env(extra_env)
        if cmds["subnet"]:
            env["PQ_BENCH_ALLOWED_SUBNETS"] = cmds["subnet"]
        # Keep cert/key absolute paths available for metadata
        result["certs"] = {
            "cert_path": str(certs.get("cert_path")),
            "key_path": str(certs.get("key_path")),
            "fingerprint_sha256": certs.get("fingerprint_sha256"),
        }
        cwd = str(ctx.repo_root)

        def fail(stage: str, reason: str, **extra: Any) -> None:
            rec = {"stage": stage, "reason": str(reason), **extra}
            result["orchestrator_failures"].append(rec)

        # ---------------- launch server -------------------------------------
        server_proc: Optional[subprocess.Popen] = None
        client_proc: Optional[subprocess.Popen] = None
        server_fh = None
        client_fh = None
        server_fh = open(files["server_log"], "w", encoding="utf-8", errors="replace")
        server_fh.write(f"# started_utc={iso_utc()}\n# cwd={cwd}\n$ {' '.join(server_cmd)}\n")
        server_fh.flush()
        try:
            try:
                server_proc = subprocess.Popen(
                    server_cmd,
                    stdout=server_fh,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    env=env,
                    cwd=cwd,
                    start_new_session=True,
                )
            except OSError as exc:
                server_fh.write(f"\n# launch failed: {exc}\n")
                fail("server_launch", f"failed to launch tls_bench server: {exc}")
            result["server"]["pid"] = server_proc.pid if server_proc is not None else None

            # ---------------- wait for ready file -----------------------------
            port: Optional[int] = None
            if server_proc is not None:
                ready_deadline = time.monotonic() + ready_timeout
                ready_err: Optional[str] = None
                while time.monotonic() < ready_deadline:
                    if server_proc.poll() is not None:
                        ready_err = f"server exited (code {server_proc.returncode}) before writing ready-file"
                        break
                    if files["ready"].is_file():
                        try:
                            txt = files["ready"].read_text(encoding="utf-8", errors="replace").strip()
                        except OSError as exc:
                            ready_err = f"cannot read ready-file: {exc}"
                            break
                        if txt:
                            try:
                                p = int(txt.split()[0])
                            except ValueError:
                                ready_err = f"ready-file did not contain a port number: {txt!r}"
                                break
                            if 1 <= p <= 65535:
                                port = p
                                break
                            ready_err = f"ready-file port out of range: {p}"
                            break
                    time.sleep(0.02)
                if port is None:
                    if ready_err is None:
                        ready_err = f"server did not write ready-file within {ready_timeout:.1f}s"
                    fail("server_ready", ready_err)
                    result["ready_ms"] = round((time.monotonic() - started_mono) * 1000.0, 2)
                    _kill_group(server_proc)
                    result["server"]["killed"] = True
                else:
                    result["port"] = port
                    result["ready_ms"] = round((time.monotonic() - started_mono) * 1000.0, 2)

            # ---------------- launch client -----------------------------------
            if server_proc is not None and port is not None:
                client_cmd = cmds["make_client_cmd"](port)
                result["client"]["command"] = client_cmd
                client_fh = open(files["client_log"], "w", encoding="utf-8", errors="replace")
                client_fh.write(f"# started_utc={iso_utc()}\n# cwd={cwd}\n$ {' '.join(client_cmd)}\n")
                client_fh.flush()
                try:
                    client_proc = subprocess.Popen(
                        client_cmd,
                        stdout=client_fh,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        env=env,
                        cwd=cwd,
                        start_new_session=True,
                    )
                except OSError as exc:
                    client_fh.write(f"\n# launch failed: {exc}\n")
                    fail("client_launch", f"failed to launch tls_bench client: {exc}")
                result["client"]["pid"] = client_proc.pid if client_proc is not None else None

                handshake_timeout_s = (
                    float(handshake_timeout_ms or tls_cfg.get("handshake_timeout_ms") or 5000) / 1000.0
                )
                connect_timeout_s = float(connect_timeout_ms or tls_cfg.get("connect_timeout_ms") or 5000) / 1000.0
                attempts = int(handshakes) + int(warmup)
                client_timeout = (
                    float(client_timeout_s)
                    if client_timeout_s is not None
                    else max(20.0, attempts * (handshake_timeout_s + connect_timeout_s + 1.0) + 20.0)
                )
                if client_proc is not None:
                    code, timed_out = _wait_proc(client_proc, client_timeout)
                    if timed_out:
                        fail(
                            "client_timeout",
                            f"client did not finish {attempts} attempts within {client_timeout:.1f}s; killed",
                        )
                        _kill_group(client_proc)
                        result["client"]["killed"] = True
                        result["client"]["timed_out"] = True
                        result["client"]["exit_code"] = client_proc.poll()
                    else:
                        result["client"]["exit_code"] = code
                _finish_log(client_fh)
                client_fh = None

                # ---------------- wait for server -----------------------------
                if server_proc is not None:
                    idle_ms = int(idle_timeout_ms or tls_cfg.get("server_idle_timeout_ms") or 15000)
                    client_okish = result["client"]["exit_code"] in (0, 5) and files["client_jsonl"].is_file()
                    if client_okish:
                        wait_s = max(5.0, min(idle_ms / 1000.0 + 5.0, 30.0))
                    else:
                        wait_s = 3.0
                    code, timed_out = _wait_proc(server_proc, wait_s)
                    if timed_out:
                        fail(
                            "server_timeout",
                            f"server did not exit within {wait_s:.1f}s after the client finished; killed",
                        )
                        _kill_group(server_proc)
                        result["server"]["killed"] = True
                        result["server"]["timed_out"] = True
                        result["server"]["exit_code"] = server_proc.poll()
                    else:
                        result["server"]["exit_code"] = code
            else:
                # no client launched; ensure server is not left running
                if server_proc is not None and server_proc.poll() is None:
                    _kill_group(server_proc)
                    result["server"]["killed"] = True
                    result["server"]["exit_code"] = server_proc.poll()
        finally:
            _finish_log(server_fh)
            _finish_log(client_fh)
            if server_proc is not None and server_proc.poll() is None:
                _kill_group(server_proc)
                result["server"]["killed"] = True
                result["server"]["exit_code"] = server_proc.poll()
            if client_proc is not None and client_proc.poll() is None:
                _kill_group(client_proc)
                result["client"]["killed"] = True
                result["client"]["exit_code"] = client_proc.poll()

        # ---------------- collect outputs -----------------------------------
        result["server"]["process_json"] = relpath_str(files["server_process"], ctx.repo_root)
        result["client"]["process_json"] = relpath_str(files["client_process"], ctx.repo_root)
        result["server"]["jsonl"] = relpath_str(files["server_jsonl"], ctx.repo_root)
        result["client"]["jsonl"] = relpath_str(files["client_jsonl"], ctx.repo_root)
        result["server"]["log"] = relpath_str(files["server_log"], ctx.repo_root)
        result["client"]["log"] = relpath_str(files["client_log"], ctx.repo_root)

        s_proc = _load_proc(files["server_process"])
        c_proc = _load_proc(files["client_process"])
        result["server"]["process_present"] = s_proc is not None
        result["client"]["process_present"] = c_proc is not None
        result["server"]["process_status"] = (s_proc or {}).get("status")
        result["client"]["process_status"] = (c_proc or {}).get("status")
        result["server"]["process"] = _compact_process(s_proc)
        result["client"]["process"] = _compact_process(c_proc)

        c_records, c_errs = load_jsonl(files["client_jsonl"]) if files["client_jsonl"].exists() else ([], [])
        s_records, s_errs = load_jsonl(files["server_jsonl"]) if files["server_jsonl"].exists() else ([], [])
        result["server"]["records"] = len(s_records)
        result["client"]["records"] = len(c_records)
        result["records"] = {"client": len(c_records), "server": len(s_records)}

        for side, records, errs, path, exit_code in (
            ("client", c_records, c_errs, files["client_jsonl"], result["client"]["exit_code"]),
            ("server", s_records, s_errs, files["server_jsonl"], result["server"]["exit_code"]),
        ):
            if not path.exists():
                fail(f"{side}_missing_jsonl", f"{side} JSONL was not produced ({path.name})")
            elif not records:
                fail(f"{side}_empty_jsonl", f"{side} JSONL contains no records")
            if errs:
                fail(f"{side}_malformed_jsonl", "; ".join(errs[:5]))
            if exit_code is None:
                fail(f"{side}_no_exit_code", f"{side} exit code unavailable")
            elif exit_code not in (0, 5):
                fail(
                    f"{side}_exit_{exit_code}",
                    f"{side} exited with code {exit_code} (expected 0 for success or 5 for recorded handshake failures)",
                )
            if not path.with_name(path.name.replace(".jsonl", ".process.json")).exists():
                fail(f"{side}_missing_process_json", f"{side} process JSON was not produced")

        pair = evaluate_pair(c_records, s_records)
        result["pair"] = pair
        result["attempts_ok"] = pair["attempts_ok"]
        result["pair_ok"] = bool(
            not result["orchestrator_failures"]
            and pair["attempts"] > 0
            and pair["failed"] == 0
            and pair["attempts_ok"] == pair["attempts"]
            and result["client"]["exit_code"] == 0
            and result["server"]["exit_code"] == 0
        )
        result["status"] = "ok" if result["pair_ok"] else "failed"

        # ---------------- write failure.json --------------------------------
        if write_failure_json and not result["pair_ok"]:
            payload = _failure_payload(
                ctx,
                result=result,
                pair=pair,
                stage=failure_stage,
                group_meta=group_meta,
                scenario_id=scenario_id,
                files=files,
            )
            try:
                atomic_write_json(files["failure"], payload)
                result["failure_json"] = relpath_str(files["failure"], ctx.repo_root)
            except OSError:
                pass
    finally:
        finished = utc_now()
        result["finished_utc"] = iso_utc(finished)
        result["duration_ms"] = round((finished - started).total_seconds() * 1000.0, 3)
    return result


def _finish_log(fh) -> None:
    try:
        if fh is not None and not fh.closed:
            fh.flush()
            fh.close()
    except OSError:
        pass


def _load_proc(path: Path) -> Optional[dict]:
    if not path.is_file():
        return None
    try:
        obj = load_json_file(path, required=False, what="process JSON")
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def _compact_process(proc: Optional[dict]) -> Optional[dict]:
    if not proc:
        return None
    keys = ("schema_version", "record_type", "benchmark", "role", "status", "exit_code", "error", "pid", "argv", "affinity", "rss", "memory_hook", "started_utc", "finished_utc")
    out = {k: proc.get(k) for k in keys if k in proc}
    if isinstance(proc.get("details"), dict):
        det = proc["details"]
        keep = {
            k: det.get(k)
            for k in (
                "group",
                "algorithm",
                "family",
                "category",
                "classical_component",
                "scenario",
                "handshakes",
                "warmup",
                "bytes_scope",
                "memory_probe",
            )
            if k in det
        }
        out["details"] = keep
    return out


def evaluate_pair(client_records: list[dict], server_records: list[dict]) -> dict:
    """Join client/server sample records on ``connection_index``."""
    def by_conn(records: list[dict]) -> dict:
        out: dict = {}
        for rec in records:
            if rec.get("record_type") not in (None, "sample"):
                continue
            idx = rec.get("connection_index")
            if idx is None:
                idx = rec.get("sample_index")
            out.setdefault(idx, rec)
        return out

    c_map = by_conn(client_records)
    s_map = by_conn(server_records)
    indices = sorted(
        {k for k in list(c_map) + list(s_map) if isinstance(k, (int, float))},
    )
    attempts = len(indices)
    ok_count = 0
    failed = 0
    failure_statuses: dict[str, int] = {}
    first_error: Optional[str] = None
    measured_indices: list[int] = []
    for idx in indices:
        c = c_map.get(idx)
        s = s_map.get(idx)
        rec_ok = bool(c and s and c.get("ok") is True and s.get("ok") is True)
        if c is None or s is None:
            rec_ok = False
        for rec in (c, s):
            if rec is None:
                continue
            if rec.get("status") not in (None, "ok"):
                failure_statuses[str(rec.get("status"))] = failure_statuses.get(str(rec.get("status")), 0) + 1
                if first_error is None:
                    first_error = f"{rec.get('role') or 'side'} status={rec.get('status')}: {rec.get('error')}"
            checks = rec.get("checks")
            if isinstance(checks, dict) and checks and not all(bool(v) for v in checks.values()):
                rec_ok = False
                if first_error is None:
                    bad = [k for k, v in checks.items() if not bool(v)]
                    first_error = f"{rec.get('role') or 'side'} checks failed: {', '.join(bad)}"
        if rec_ok:
            ok_count += 1
            if c and c.get("phase") == "measure":
                measured_indices.append(idx)
        else:
            failed += 1
            if first_error is None:
                c_st = (c or {}).get("status")
                s_st = (s or {}).get("status")
                first_error = f"attempt {idx} failed (client={c_st}, server={s_st})"
    return {
        "attempts": attempts,
        "attempts_ok": ok_count,
        "failed": failed,
        "measured": len(measured_indices),
        "measured_indices": measured_indices,
        "failure_statuses": failure_statuses,
        "first_error": first_error,
        "client_records": len(client_records),
        "server_records": len(server_records),
    }


def _failure_payload(
    ctx: ConfigContext,
    *,
    result: Mapping[str, Any],
    pair: Mapping[str, Any],
    stage: str,
    group_meta: Mapping[str, Any],
    scenario_id: str,
    files: Mapping[str, Path],
) -> dict:
    reasons: list[str] = []
    for f in result.get("orchestrator_failures") or []:
        reasons.append(f"{f.get('stage')}: {f.get('reason')}")
    if pair.get("failed"):
        reasons.append(
            f"{pair.get('failed')}/{pair.get('attempts')} handshake attempts failed"
            + (f" ({pair.get('first_error')})" if pair.get("first_error") else "")
        )
    if not reasons:
        reasons.append("pair did not complete all handshakes successfully")
    status = "failed"
    return {
        "schema_version": "1.0",
        "record_type": "orchestrator_failure",
        "benchmark": "tls",
        "stage": stage,
        "group": group_meta.get("group"),
        "algorithm": group_meta.get("algorithm"),
        "family": group_meta.get("family"),
        "category": group_meta.get("category"),
        "scenario": scenario_id,
        "status": status,
        "reason": "; ".join(reasons)[:1200],
        "orchestrator_failures": list(result.get("orchestrator_failures") or []),
        "pair": dict(pair),
        "server": {
            "exit_code": result.get("server", {}).get("exit_code"),
            "timed_out": result.get("server", {}).get("timed_out"),
            "killed": result.get("server", {}).get("killed"),
            "records": result.get("server", {}).get("records"),
            "log": result.get("server", {}).get("log"),
        },
        "client": {
            "exit_code": result.get("client", {}).get("exit_code"),
            "timed_out": result.get("client", {}).get("timed_out"),
            "killed": result.get("client", {}).get("killed"),
            "records": result.get("client", {}).get("records"),
            "log": result.get("client", {}).get("log"),
        },
        "generated_at_utc": iso_utc(),
    }
