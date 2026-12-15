"""Run metadata collection and writing (``metadata.json``).

The metadata document is the provenance record for a run: environment
classification/data class, host/CPU/compiler details, pinned toolchain and
binaries, certificate fingerprint, actual RTT measurements, CPU affinity,
perf availability, discovery smoke results, memory-probe/long-run selection,
config snapshots, target failures and the exact argv.  Missing facts are
recorded as ``null``/``"unavailable"``, never invented.
"""

from __future__ import annotations

import glob
import os
import platform
import re
import shutil
import socket
import sys
from pathlib import Path
from typing import Any, Mapping, Optional

from . import SCHEMA_VERSION, __version__
from .config import ConfigContext
from .errors import ExitCode, PqbenchError
from .env import classify_environment, cpu_topology, read_governor
from .util import (
    atomic_write_json,
    iso_utc,
    read_text_safe,
    run_capture,
    sha256_file,
    utc_now,
)


def _read_os_release() -> dict:
    text = read_text_safe("/etc/os-release") or ""
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip().strip('"')
    return out


def _meminfo() -> dict:
    text = read_text_safe("/proc/meminfo") or ""
    vals: dict[str, Any] = {}
    for key in ("MemTotal", "MemAvailable", "MemFree", "SwapTotal", "SwapFree", "HugePages_Total"):
        m = re.search(rf"^{key}:\s*(\d+)", text, re.MULTILINE)
        if m:
            vals[f"{key}_kib"] = int(m.group(1))
    total = vals.get("MemTotal_kib")
    avail = vals.get("MemAvailable_kib")
    vals["source"] = "/proc/meminfo"
    vals["total_gib"] = round(total / (1024 * 1024), 2) if total else None
    vals["available_gib"] = round(avail / (1024 * 1024), 2) if avail else None
    return vals


def _compiler_info() -> dict:
    info: dict[str, Any] = {}
    for name, cmd in (("cc", ["cc", "--version"]), ("gcc", ["gcc", "--version"]), ("cmake", ["cmake", "--version"])):
        exe = shutil.which(name)
        if not exe:
            info[name] = {"available": False, "version": None}
            continue
        res = run_capture([exe, cmd[1]], timeout=10)
        first = ((res.get("stdout") or "").splitlines() or [""])[0].strip()
        info[name] = {"available": res.get("exit_code") == 0, "path": exe, "version": first or None}
    return info


def _toolchain_actual(ctx: ConfigContext) -> dict:
    """Concrete toolchain facts (versions, hashes, provider load) from disk."""
    env = ctx.child_env()
    actual: dict[str, Any] = {"captured_at_utc": iso_utc(), "binaries": {}, "liboqs": {}, "provider": {}, "openssl": {}}
    openssl_bin = ctx.path("openssl_bin")
    if openssl_bin.is_file():
        res = run_capture([str(openssl_bin), "version"], env=env, timeout=15)
        actual["openssl"]["version"] = (res.get("stdout") or "").strip() or None
        res_a = run_capture([str(openssl_bin), "version", "-a"], env=env, timeout=15)
        text = res_a.get("stdout") or ""
        actual["openssl"]["version_a"] = text.strip()[:3000]
        for key in ("OPENSSLDIR", "MODULESDIR", "ENGINESDIR"):
            m = re.search(rf"^{key}:\s*\"?([^\"\n]+)\"?", text, re.MULTILINE)
            if m:
                actual["openssl"][key.lower()] = m.group(1).strip()
        actual["openssl"]["sha256"] = sha256_file(openssl_bin)
    else:
        actual["openssl"]["version"] = None
        actual["openssl"]["error"] = f"missing: {openssl_bin}"

    libs = sorted(glob.glob(str(ctx.path("liboqs_lib_dir") / "liboqs.so*")))
    actual["liboqs"] = {
        "lib_dir": str(ctx.path("liboqs_lib_dir")),
        "libraries": [Path(p).name for p in libs],
        "present": bool(libs),
    }
    prov_module = ctx.path("provider_module")
    actual["provider"] = {
        "module_path": str(prov_module),
        "present": prov_module.is_file(),
        "sha256": sha256_file(prov_module) if prov_module.is_file() else None,
        "provider_dir": str(ctx.path("provider_lib_dir")),
        "load": None,
    }
    if openssl_bin.is_file() and prov_module.is_file():
        res = run_capture(
            [str(openssl_bin), "list", "-providers", "-provider", "default", "-provider", "oqsprovider"],
            env=env,
            timeout=20,
        )
        out = (res.get("stdout") or "") + (res.get("stderr") or "")
        actual["provider"]["load"] = {
            "exit_code": res.get("exit_code"),
            "output": out.strip()[:1500],
            "default_active": "default" in out and "active" in out,
            "oqsprovider_active": "oqsprovider" in out and "active" in out,
        }
    for key, path in (
        ("kem_bench", ctx.path("kem_bench")),
        ("tls_bench", ctx.path("tls_bench")),
        ("libmemcount", ctx.path("libmemcount")),
    ):
        rec: dict[str, Any] = {
            "path": str(path),
            "present": path.is_file(),
            "executable": bool(path.is_file() and os.access(path, os.X_OK)),
            "sha256": sha256_file(path) if path.is_file() else None,
            "size_bytes": path.stat().st_size if path.is_file() else None,
        }
        if path.is_file() and path.suffix != ".so":
            res = run_capture([str(path), "--version"], env=env, timeout=15)
            rec["version"] = ((res.get("stdout") or "") + " " + (res.get("stderr") or "")).strip()[:300] or None
            rec["version_exit_code"] = res.get("exit_code")
        actual["binaries"][key] = rec
    build_config = ctx.path("build_config")
    actual["build_config"] = {
        "path": str(build_config),
        "present": build_config.is_file(),
        "text": read_text_safe(str(build_config))[:4000] if build_config.is_file() else None,
    }
    return actual


def _library_versions(actual: Mapping[str, Any]) -> dict:
    """Compact version map for report-dev's summary['toolchain']."""
    openssl = actual.get("openssl") or {}
    provider = actual.get("provider") or {}
    return {
        "openssl_version_output": openssl.get("version"),
        "provider_module_sha256": provider.get("sha256"),
        "provider_load_exit_code": (provider.get("load") or {}).get("exit_code"),
        "binaries": {
            k: {"sha256": v.get("sha256"), "version": v.get("version")}
            for k, v in (actual.get("binaries") or {}).items()
        },
    }


def build_metadata(
    ctx: ConfigContext,
    run_dir: Path,
    *,
    run_id: str,
    data_class: str,
    formal_data: bool,
    guard: Mapping[str, Any],
    mode: str,
    command: str,
    argv: list[str],
    env_info: Optional[Mapping[str, Any]] = None,
    selection: Optional[Mapping[str, Any]] = None,
    discovery: Optional[Mapping[str, Any]] = None,
    certs: Optional[Mapping[str, Any]] = None,
    affinity: Optional[Mapping[str, Any]] = None,
    scenarios: Optional[Mapping[str, Any]] = None,
    perf: Optional[Mapping[str, Any]] = None,
    memory: Optional[Mapping[str, Any]] = None,
    target_failures: Optional[Mapping[str, Any]] = None,
    warnings: Optional[list[str]] = None,
    skipped: Optional[list[Any]] = None,
    baseline_group: Optional[str] = None,
    discovery_result: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Assemble the full metadata document (no I/O besides reads/commands)."""
    env = dict(env_info) if env_info is not None else classify_environment()
    run_dir = Path(run_dir)
    osr = _read_os_release()
    actual = _toolchain_actual(ctx)
    toolchain = ctx.format_toolchain
    toolchain["actual"] = actual
    toolchain["library_versions"] = _library_versions(actual)
    hostname = socket.gethostname()
    cpu = cpu_topology()
    governor = read_governor()

    scenarios_out: dict[str, Any] = {}
    rtt_alias: dict[str, Any] = {}
    for sid, sc in (scenarios or {}).items():
        if not isinstance(sc, Mapping):
            continue
        scenarios_out[sid] = dict(sc)
        rtt_actual = sc.get("rtt_actual") or {}
        rtt_alias[sid] = {
            "status": sc.get("status"),
            "configured_rtt_ms": sc.get("configured_rtt_ms"),
            "required": sc.get("required"),
            "reason": sc.get("reason"),
            "rtt_actual": rtt_actual,
            "actual_rtt_ms": sc.get("actual_rtt_ms"),
            "tolerance_ms": rtt_actual.get("tolerance_ms", sc.get("tolerance_ms")),
            "within_tolerance": rtt_actual.get("within_tolerance"),
            "raw_log": rtt_actual.get("raw_log") or sc.get("ping_log"),
            "log": sc.get("ping_log"),
            "raw_rtt": sc.get("raw_rtt"),
            "setup_log": sc.get("setup_log"),
            "target_host": sc.get("target_host"),
            "bind_host": sc.get("bind_host"),
            "mode": sc.get("mode"),
        }

    tls_groups_meta: dict[str, Any] = {}
    if discovery_result is not None:
        inv = discovery_result.get("inventory") or {}
        for gname, entry in (inv.get("groups") or {}).items():
            if not isinstance(entry, Mapping):
                continue
            smoke = entry.get("smoke") or {}
            tls_groups_meta[gname] = {
                "status": entry.get("status"),
                "smoke_status": smoke.get("status"),
                "smoke_reason": smoke.get("reason"),
                "failure_reason": entry.get("failure_reason"),
                "benchmark": entry.get("benchmark"),
                "baseline": entry.get("baseline"),
                "category": entry.get("category"),
                "family": entry.get("family"),
            }

    disc_summary: Optional[dict] = None
    if discovery_result is not None:
        inv = discovery_result.get("inventory") or {}
        disc_summary = {
            "run_id": discovery_result.get("run_id"),
            "logs_dir": discovery_result.get("logs_dir_rel"),
            "started_utc": discovery_result.get("started_utc"),
            "finished_utc": discovery_result.get("finished_utc"),
            "duration_s": discovery_result.get("duration_s"),
            "counts": discovery_result.get("counts"),
            "smoke": discovery_result.get("smoke"),
            "baseline_groups": discovery_result.get("baseline_groups"),
            "primary_baseline": discovery_result.get("primary_baseline"),
            "baseline_failed": discovery_result.get("baseline_failed"),
            "failed_kems": discovery_result.get("failed_kems"),
            "failed_groups": discovery_result.get("failed_groups"),
            "warnings": discovery_result.get("warnings"),
            "inventory_path": discovery_result.get("inventory_path"),
            "inventory_generated_at_utc": inv.get("generated_at_utc"),
            "smoke_status": {
                "kem": {
                    name: {
                        "status": (entry.get("smoke") or {}).get("status"),
                        "reason": (entry.get("smoke") or {}).get("reason"),
                    }
                    for name, entry in (inv.get("kems") or {}).items()
                    if isinstance(entry, Mapping)
                },
                "tls": {
                    name: {
                        "status": (entry.get("smoke") or {}).get("status"),
                        "reason": (entry.get("smoke") or {}).get("reason"),
                    }
                    for name, entry in (inv.get("groups") or {}).items()
                    if isinstance(entry, Mapping)
                },
            },
        }
    elif discovery is not None:
        disc_summary = dict(discovery)

    config_snapshot = {}
    for label, p in (
        ("toolchains", ctx.path("toolchains_config")),
        ("bench", ctx.path("bench_config")),
        ("algorithms", ctx.path("config_dir") / "algorithms.yaml"),
        ("algorithms_overrides", ctx.path("overrides_config")),
    ):
        rec: dict[str, Any] = {"source": str(p), "present": p.is_file()}
        if p.is_file():
            snap = run_dir / "config.snapshot" / f"{p.name}" if p.name != "algorithms.yaml" else run_dir / "config.snapshot" / "algorithms.yaml"
            rec["snapshot"] = snap.relative_to(run_dir).as_posix() if snap.is_relative_to(run_dir) else str(snap)
            rec["sha256"] = sha256_file(p)
        config_snapshot[label] = rec
    if ctx.overrides_local_path is not None and ctx.overrides_local_path.is_file():
        config_snapshot["algorithms_overrides_local"] = {
            "source": str(ctx.overrides_local_path),
            "present": True,
            "snapshot": "config.snapshot/algorithms.overrides.local.yaml",
            "sha256": sha256_file(ctx.overrides_local_path),
        }

    argv = [str(a) for a in argv]
    meta: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "record_type": "run_metadata",
        "run_id": run_id,
        "generated_at_utc": iso_utc(),
        "command": command,
        "argv": argv,
        "cwd": os.getcwd(),
        "pqbench_version": __version__,
        "profile": ctx.profile_name,
        "profile_label": ctx.profile.get("label"),
        "mode": mode,
        "data_class": data_class,
        "formal_data": bool(formal_data),
        "environment_class": env.get("environment_class"),
        "baseline_group": baseline_group,
        "formal_guard": dict(guard),
        "environment": {
            "classification": env,
            "hostname": hostname,
            "platform": platform.platform(),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "os_release": osr,
            "kernel_version": read_text_safe("/proc/version", "").strip(),
            "python": {
                "version": sys.version.split()[0],
                "executable": sys.executable,
                "platform": sys.platform,
            },
            "memory": _meminfo(),
            "cpu": cpu,
            "governor": governor,
            "affinity": dict(affinity or {}),
            "compiler": _compiler_info(),
            "tools": {
                name: shutil.which(name)
                for name in ("ip", "tc", "ping", "taskset", "perf", "bash", "ldd")
            },
            "pid": os.getpid(),
            "uid": os.getuid() if hasattr(os, "getuid") else None,
            "started_utc": iso_utc(),
        },
        "toolchain": toolchain,
        "config": {
            "config_dir": str(ctx.config_dir),
            "repo_root": str(ctx.repo_root),
            "env_overrides": dict(ctx.env_overrides),
            "snapshots": config_snapshot,
        },
        "selection": dict(selection or {}),
        "certs": dict(certs or {}) if certs else None,
        "affinity": dict(affinity or {}),
        "scenarios": scenarios_out,
        "rtt": rtt_alias,
        "rtt_scenarios": rtt_alias,
        "perf": dict(perf or {"available": False, "reason": "perf not attempted", "events": [], "counts": {}, "logs": []}),
        "memory": dict(memory or {}),
        "target_failures": dict(target_failures or {"kem": {}, "tls": {}}),
        "tls": {"groups": tls_groups_meta, "baseline_group": baseline_group},
        "discovery": disc_summary,
        "warnings": list(warnings or []),
        "skipped": list(skipped or []),
        "run_dir": str(run_dir),
        "artifacts": {
            "config_snapshot": "config.snapshot/",
            "raw": "raw/",
            "logs": "logs/",
            "certs": "certs/",
            "manifest": "manifest.json",
            "summary": "summary.json",
            "summary_csv": "summary.csv",
            "slowdowns_csv": "slowdowns.csv",
            "report": "report.md",
            "figures": "figures/",
        },
    }
    return meta


def write_metadata(run_dir: Path, metadata: Mapping[str, Any]) -> Path:
    path = Path(run_dir) / "metadata.json"
    atomic_write_json(path, metadata)
    return path
