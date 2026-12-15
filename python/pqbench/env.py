"""Environment classification, formal-data guard and host/toolchain checks.

Classification (docs/DESIGN_SPEC.md section 5.1):

* ``linux-baremetal`` - Linux x86_64, no hypervisor/WSL/container indicators
* ``linux-vm``        - Linux x86_64 under KVM/VMware/Hyper-V/etc.
* ``wsl2``            - /proc/version or osrelease matches ``microsoft|WSL``
* ``container``       - dockerenv/containerenv/cgroup container markers
* ``windows-dev``     - native Windows (no benchmark data is produced there)

Only ``linux-baremetal`` and ``linux-vm`` on x86_64 are formal-eligible.
WSL2, containers and native Windows always produce
``data_class: development-validation`` / ``formal_data: false``.

``classify_facts`` is pure so unit tests can exercise every class without
special hardware.  Nothing in this module lets an environment be *promoted* to
formal eligibility via an environment variable.
"""

from __future__ import annotations

import glob
import os
import platform
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Mapping, Optional

from .config import ConfigContext
from .errors import ExitCode, PqbenchError
from .util import iso_utc, run_capture

FORMAL_ELIGIBLE_DEFAULT = ("linux-baremetal", "linux-vm")
KNOWN_CLASSES = ("linux-baremetal", "linux-vm", "wsl2", "container", "windows-dev", "unknown")

_CONTAINER_CGROUP_RE = re.compile(
    r"(docker|kubepods|containerd|crio|podman|libpod|lxc|lxcfs|buildkit|k8s|openshift)",
    re.IGNORECASE,
)
_VM_DMI_RE = re.compile(
    r"(qemu|kvm|vmware|virtualbox|innotek|hyper-?v|microsoft corporation|xen|bochs|parallels|"
    r"amazon ec2|google compute|openstack|nutanix|red hat|ovirt|bhyve)",
    re.IGNORECASE,
)
_WSL_RE = re.compile(r"(microsoft|wsl)", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Fact gathering (real host)
# ---------------------------------------------------------------------------


def _read(path: str, limit: int = 65536) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def detect_facts() -> dict:
    """Collect host facts used by :func:`classify_facts`."""
    cpuinfo = _read("/proc/cpuinfo", limit=262144)
    facts: dict[str, Any] = {
        "platform": sys.platform,
        "os_name": os.name,
        "arch": platform.machine(),
        "proc_version": _read("/proc/version"),
        "osrelease": _read("/proc/sys/kernel/osrelease").strip(),
        "dockerenv": Path("/.dockerenv").exists(),
        "containerenv": Path("/run/.containerenv").exists(),
        "cgroup": _read("/proc/1/cgroup") + "\n" + _read("/proc/self/cgroup"),
        "container_env": os.environ.get("container"),
        "dmi_product": " ".join(
            _read("/sys/class/dmi/id/product_name").strip()
            for _ in (0,)
        ),
        "dmi_vendor": _read("/sys/class/dmi/id/sys_vendor").strip(),
        "dmi_board_vendor": _read("/sys/class/dmi/id/board_vendor").strip(),
        "hypervisor_flag": bool(re.search(r"^flags\s*:.*\bhypervisor\b", cpuinfo, re.MULTILINE)),
        "hypervisor_type": _read("/sys/hypervisor/type").strip(),
        "pid1_comm": _read("/proc/1/comm").strip(),
        "wsl_env": bool(os.environ.get("WSL_INTEROP") or os.environ.get("WSL_DISTRO_NAME")),
        "systemd_detect_virt": _read("/run/systemd/container").strip(),
    }
    return facts


# ---------------------------------------------------------------------------
# Classification (pure)
# ---------------------------------------------------------------------------


def classify_facts(facts: Mapping[str, Any]) -> dict:
    """Classify an environment from an injectable facts mapping.

    Recognised fact keys (all optional except ``platform``/``os_name``):

    ``platform`` (``sys.platform``), ``os_name``, ``arch``, ``proc_version``,
    ``osrelease``, ``dockerenv``, ``containerenv``, ``cgroup``,
    ``container_env``, ``dmi_product``, ``dmi_vendor``, ``dmi_board_vendor``,
    ``hypervisor_flag``, ``hypervisor_type``, ``pid1_comm``, ``wsl_env``,
    ``systemd_detect_virt``.

    Returns ``{environment_class, formal_eligible, reasons, evidence}``.
    """
    platform_name = str(facts.get("platform") or sys.platform)
    os_name = str(facts.get("os_name") or os.name)
    arch = str(facts.get("arch") or platform.machine())
    evidence: dict[str, Any] = {
        "platform": platform_name,
        "os_name": os_name,
        "arch": arch,
    }

    def result(cls: str, reasons: list[str]) -> dict:
        formal = cls in FORMAL_ELIGIBLE_DEFAULT and arch.lower() in ("x86_64", "amd64")
        if cls in ("linux-baremetal", "linux-vm") and not formal:
            reasons = reasons + [f"architecture {arch!r} is not x86_64; formal data requires Linux x86_64"]
        return {
            "environment_class": cls,
            "formal_eligible": bool(formal),
            "reasons": reasons,
            "evidence": evidence,
        }

    if platform_name.startswith("win") or os_name == "nt":
        evidence["windows"] = True
        return result(
            "windows-dev",
            ["native Windows runtime (no benchmark data is produced natively; use WSL2 or Docker)"],
        )

    if not platform_name.startswith("linux"):
        return result(
            "unknown",
            [f"unsupported platform {platform_name!r}; formal data requires Linux x86_64"],
        )

    # ---- container markers ------------------------------------------------
    container_reasons: list[str] = []
    if facts.get("dockerenv"):
        container_reasons.append("/.dockerenv present")
    if facts.get("containerenv"):
        container_reasons.append("/run/.containerenv present")
    cenv = str(facts.get("container_env") or "").strip().lower()
    if cenv and cenv != "none":
        container_reasons.append(f"container env={cenv!r}")
    cgroup = str(facts.get("cgroup") or "")
    cg_match = _CONTAINER_CGROUP_RE.search(cgroup)
    if cg_match:
        container_reasons.append(f"cgroup marker {cg_match.group(1)!r}")
    sd_container = str(facts.get("systemd_detect_virt") or "").strip().lower()
    sd_is_wsl = sd_container in ("wsl", "wsl2")
    if sd_container and sd_container not in ("", "none", "vm", "wsl", "wsl2"):
        container_reasons.append(f"/run/systemd/container={sd_container!r}")
    pid1 = str(facts.get("pid1_comm") or "").strip()
    if pid1 in ("tini", "dumb-init", "catatonit", "docker-init"):
        container_reasons.append(f"pid1={pid1!r}")

    # ---- WSL2 markers ------------------------------------------------------
    proc_version = str(facts.get("proc_version") or "")
    osrelease = str(facts.get("osrelease") or "")
    wsl_reasons: list[str] = []
    if _WSL_RE.search(proc_version):
        wsl_reasons.append("/proc/version matches microsoft|WSL")
    if _WSL_RE.search(osrelease):
        wsl_reasons.append("/proc/sys/kernel/osrelease matches microsoft|WSL")
    if facts.get("wsl_env"):
        wsl_reasons.append("WSL_INTEROP/WSL_DISTRO_NAME environment present")
    if sd_is_wsl:
        wsl_reasons.append(f"/run/systemd/container={sd_container!r}")

    # Container takes precedence when the process itself runs in a container
    # (e.g. Docker Desktop on a WSL2 host); the WSL host fact is kept as
    # evidence so the report can mention both.
    if container_reasons:
        if wsl_reasons:
            evidence["wsl_host"] = True
            evidence["wsl_reasons"] = wsl_reasons
        evidence["container_reasons"] = container_reasons
        return result("container", ["container markers: " + "; ".join(container_reasons)])

    if wsl_reasons:
        evidence["wsl_reasons"] = wsl_reasons
        etc = _read("/etc/os-release")
        distro = ""
        m = re.search(r'^PRETTY_NAME="?([^"\n]+)"?', etc, re.MULTILINE)
        if m:
            distro = m.group(1)
        if distro:
            evidence["distro"] = distro
        return result("wsl2", ["WSL2 kernel: " + "; ".join(wsl_reasons)])

    # ---- VM markers --------------------------------------------------------
    dmi = " ".join(
        str(facts.get(k) or "")
        for k in ("dmi_product", "dmi_vendor", "dmi_board_vendor")
    )
    hyper_type = str(facts.get("hypervisor_type") or "").strip()
    vm_reasons: list[str] = []
    dmi_match = _VM_DMI_RE.search(dmi)
    if dmi_match:
        vm_reasons.append(f"DMI matches {dmi_match.group(1)!r}")
    if facts.get("hypervisor_flag"):
        vm_reasons.append("cpuinfo hypervisor flag set")
    if hyper_type:
        vm_reasons.append(f"/sys/hypervisor/type={hyper_type!r}")
    if vm_reasons:
        evidence["vm_reasons"] = vm_reasons
        return result("linux-vm", ["VM indicators: " + "; ".join(vm_reasons)])

    evidence["dmi"] = dmi.strip()
    return result("linux-baremetal", ["no hypervisor, WSL or container indicators detected"])


def classify_environment() -> dict:
    """Classify the running host (real facts)."""
    facts = detect_facts()
    info = classify_facts(facts)
    info["facts"] = {
        k: facts.get(k)
        for k in (
            "platform",
            "arch",
            "proc_version",
            "osrelease",
            "dockerenv",
            "containerenv",
            "container_env",
            "dmi_product",
            "dmi_vendor",
            "hypervisor_flag",
            "hypervisor_type",
            "wsl_env",
        )
    }
    return info


# ---------------------------------------------------------------------------
# Formal guard / data class
# ---------------------------------------------------------------------------


def windows_instructions(ctx: Optional[ConfigContext] = None, command: str = "pqbench") -> str:
    repo = str(ctx.repo_root) if ctx is not None else "pq-kem-tls-bench"
    wsl_repo = repo.replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", wsl_repo):
        wsl_repo = "/mnt/" + wsl_repo[0].lower() + wsl_repo[2:]
    return (
        "native Windows is not a supported benchmark runtime and produces no benchmark data.\n"
        "Run the benchmark inside WSL2 Ubuntu (recommended):\n"
        f"  wsl -d Ubuntu-24.04 -u root -- bash -lc 'cd {wsl_repo} && ./pqbench {command}'\n"
        "or inside Docker:\n"
        "  docker build -t pqbench -f docker/Dockerfile .\n"
        f"  docker run --rm -v \"$PWD/results:/work/results\" pqbench {command}\n"
        "WSL2 and Docker produce data_class=development-validation (formal_data=false); "
        "formal data requires Linux x86_64 bare metal or a standalone VM."
    )


def ensure_linux_runtime(env: Mapping[str, Any], ctx: Optional[ConfigContext] = None, command: str = "pqbench") -> None:
    """Refuse benchmark commands on native Windows with instructions (exit 3)."""
    if env.get("environment_class") == "windows-dev":
        raise PqbenchError(
            "benchmark commands cannot run on native Windows",
            ExitCode.ENV,
            detail=windows_instructions(ctx, command),
            hint="use WSL2 or Docker for all benchmark execution (see docs/WINDOWS_DEV.md)",
        )


def resolve_data_class(
    env: Mapping[str, Any],
    *,
    mode: str = "auto",
    allow_dev_environment: bool = False,
    ctx: Optional[ConfigContext] = None,
) -> dict:
    """Apply the formal-data guard (DESIGN_SPEC section 5.1).

    Returns ``{mode, data_class, formal_data, environment_class, formal_eligible,
    warnings, refusal, reason}``.  Raises :class:`PqbenchError` exit 3 when
    ``--mode formal`` is refused.
    """
    if mode not in ("auto", "formal", "validation"):
        raise PqbenchError(
            f"invalid --mode {mode!r}; expected auto, formal or validation",
            ExitCode.USAGE,
        )
    cls = str(env.get("environment_class") or "unknown")
    eligible_classes = list(FORMAL_ELIGIBLE_DEFAULT)
    if ctx is not None:
        cfg_classes = ctx.bench_section("environment", "formal_eligible_classes", default=None)
        if isinstance(cfg_classes, list) and cfg_classes:
            eligible_classes = [str(c) for c in cfg_classes]
    eligible = bool(env.get("formal_eligible")) and cls in eligible_classes
    warnings: list[str] = []

    def out(data_class: str, formal: bool, reason: str, refusal: bool = False) -> dict:
        return {
            "mode": mode,
            "data_class": data_class,
            "formal_data": bool(formal),
            "environment_class": cls,
            "formal_eligible": eligible,
            "eligible_classes": eligible_classes,
            "allow_dev_environment": bool(allow_dev_environment),
            "warnings": warnings,
            "refusal": refusal,
            "reason": reason,
        }

    if mode == "formal":
        if eligible:
            return out("formal", True, f"environment {cls!r} is formal-eligible (Linux x86_64)")
        if allow_dev_environment:
            msg = (
                f"--mode formal requested but environment is {cls!r} (not formal-eligible); "
                "--allow-dev-environment set: recording data_class=development-validation, formal_data=false. "
                "This data must not be presented as formal benchmark data."
            )
            warnings.append(msg)
            return out("development-validation", False, msg)
        detail = (
            f"environment classified as {cls!r}; formal data is only produced on Linux x86_64 "
            f"bare metal or a standalone VM (eligible classes: {eligible_classes}). "
            "WSL2, containers and native Windows are development-validation environments."
        )
        if env.get("reasons"):
            detail += "\nclassification evidence: " + "; ".join(env["reasons"])
        detail += (
            "\nTo run anyway and record development-validation data (formal_data=false), pass "
            "--allow-dev-environment; or use --mode validation / --mode auto."
        )
        raise PqbenchError(
            f"refusing --mode formal in environment {cls!r}",
            ExitCode.ENV,
            detail=detail,
            hint="formal benchmark data cannot be collected in WSL2/containers/native Windows",
        )

    if mode == "validation":
        if eligible:
            warnings.append(
                f"environment {cls!r} is formal-eligible but --mode validation was requested; "
                "recording development-validation data"
            )
            return out("development-validation", False, "--mode validation requested")
        return out("development-validation", False, f"environment {cls!r} is development-only; validation mode")

    # auto
    if eligible:
        return out("formal", True, f"auto: environment {cls!r} is formal-eligible")
    warnings.append(
        f"environment {cls!r} is not formal-eligible; running in validation mode "
        "(data_class=development-validation, formal_data=false)"
    )
    return out("development-validation", False, f"auto: environment {cls!r} is development-only")


# ---------------------------------------------------------------------------
# CPU topology / affinity / governor
# ---------------------------------------------------------------------------


def parse_cpu_list(spec: str) -> list[int]:
    """Parse Linux cpu list syntax like ``0-3,8,10-11``."""
    cpus: list[int] = []
    for part in str(spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            try:
                lo, hi = int(a), int(b)
            except ValueError:
                continue
            cpus.extend(range(lo, hi + 1))
        else:
            try:
                cpus.append(int(part))
            except ValueError:
                continue
    return sorted(set(cpus))


def format_cpu_list(cpus: list[int]) -> str:
    if not cpus:
        return ""
    cpus = sorted(set(cpus))
    parts: list[str] = []
    start = prev = cpus[0]
    for cpu in cpus[1:]:
        if cpu == prev + 1:
            prev = cpu
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = cpu
    parts.append(str(start) if start == prev else f"{start}-{prev}")
    return ",".join(parts)


def cpu_online_list() -> list[int]:
    text = _read("/sys/devices/system/cpu/online").strip()
    cpus = parse_cpu_list(text)
    if cpus:
        return cpus
    try:
        return sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return list(range(os.cpu_count() or 0))


def cpu_allowed_list() -> list[int]:
    try:
        return sorted(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return cpu_online_list()


def cpu_siblings(cpu: int) -> Optional[str]:
    path = f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list"
    text = _read(path).strip()
    if text:
        return text
    # Fallback: derive from /proc/cpuinfo core id / physical id grouping.
    cpuinfo = _read("/proc/cpuinfo", limit=262144)
    if not cpuinfo:
        return None
    blocks = re.split(r"\n\s*\n", cpuinfo)
    target_core = None
    target_pkg = None
    parsed: list[tuple[int, Optional[str], Optional[str]]] = []
    for block in blocks:
        proc_m = re.search(r"^processor\s*:\s*(\d+)", block, re.MULTILINE)
        if not proc_m:
            continue
        num = int(proc_m.group(1))
        core_m = re.search(r"^core id\s*:\s*(\d+)", block, re.MULTILINE)
        pkg_m = re.search(r"^physical id\s*:\s*(\d+)", block, re.MULTILINE)
        core = core_m.group(1) if core_m else None
        pkg = pkg_m.group(1) if pkg_m else None
        parsed.append((num, core, pkg))
        if num == cpu:
            target_core, target_pkg = core, pkg
    if target_core is None:
        return None
    sibs = [num for num, core, pkg in parsed if core == target_core and pkg == target_pkg]
    return ",".join(str(n) for n in sorted(sibs)) if sibs else None


def cpu_core_id(cpu: int) -> Optional[str]:
    core = _read(f"/sys/devices/system/cpu/cpu{cpu}/topology/core_id").strip()
    pkg = _read(f"/sys/devices/system/cpu/cpu{cpu}/topology/physical_package_id").strip()
    if core:
        return f"pkg{pkg or '?'}:core{core}"
    return None


def read_governor() -> dict:
    gov = _read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").strip()
    turbo = _read("/sys/devices/system/cpu/intel_pstate/no_turbo").strip()
    smt = _read("/sys/devices/system/cpu/smt/active").strip()
    return {
        "scaling_governor": gov or "unavailable",
        "intel_pstate_no_turbo": turbo or "unavailable",
        "smt_active": smt or "unavailable",
        "source": "sysfs" if (gov or turbo or smt) else "unavailable",
    }


def cpu_topology() -> dict:
    cpus = cpu_online_list()
    models = sorted(set(re.findall(r"^model name\s*:\s*(.+)$", _read("/proc/cpuinfo", limit=262144), re.MULTILINE)))
    cores = {}
    for c in cpus:
        sib = cpu_siblings(c)
        core = cpu_core_id(c)
        cores[c] = {"siblings": sib, "core": core}
    physical = sorted({v["core"] for v in cores.values() if v["core"]})
    return {
        "logical_cpus": len(cpus),
        "online_cpus": format_cpu_list(cpus),
        "allowed_cpus": format_cpu_list(cpu_allowed_list()),
        "physical_cores": len(physical),
        "model_name": models[0] if models else "unknown",
        "per_cpu": {str(k): v for k, v in cores.items()},
    }


def check_affinity(
    ctx: ConfigContext,
    *,
    strict_affinity: bool = False,
) -> dict:
    """Validate configured CPU affinity and record topology facts.

    Never invents pinning: if CPUs are offline/not allowed or ``taskset`` is
    missing, returns ``pinned: False`` with warnings (or raises exit 3 when
    ``strict_affinity`` is requested).
    """
    cfg = ctx.cpu_affinity()
    enabled = bool(cfg.get("enabled", False))
    client_cpu = cfg.get("client_cpu")
    server_cpu = cfg.get("server_cpu")
    strict_cfg = bool(cfg.get("strict", False)) or strict_affinity
    info: dict[str, Any] = {
        "enabled": enabled,
        "pinned": False,
        "client_cpu": client_cpu,
        "server_cpu": server_cpu,
        "client_taskset": [],
        "server_taskset": [],
        "taskset_available": bool(shutil.which("taskset")),
        "online": {},
        "allowed": {},
        "siblings": {},
        "core_ids": {},
        "same_core": None,
        "strict": strict_cfg,
        "warnings": [],
        "errors": [],
        "note": "",
    }
    if not enabled:
        info["note"] = "cpu affinity disabled in config (tls.cpu_affinity.enabled=false); children run unpinned"
        return info
    online = set(cpu_online_list())
    allowed = set(cpu_allowed_list())
    if not isinstance(client_cpu, int) or not isinstance(server_cpu, int):
        info["errors"].append("cpu_affinity.client_cpu/server_cpu must be integers")
    elif client_cpu == server_cpu:
        info["errors"].append("cpu_affinity.client_cpu and server_cpu must be distinct")
    if info["errors"]:
        raise PqbenchError(
            "invalid CPU affinity configuration (config/bench.yaml tls.cpu_affinity)",
            ExitCode.USAGE,
            detail="\n".join(f"- {e}" for e in info["errors"]),
        )
    for role, cpu in (("client", client_cpu), ("server", server_cpu)):
        info["online"][role] = cpu in online
        info["allowed"][role] = cpu in allowed
        sib = cpu_siblings(cpu)
        info["siblings"][role] = sib if sib is not None else "unavailable"
        info["core_ids"][role] = cpu_core_id(cpu) or "unavailable"
        if cpu not in online:
            info["warnings"].append(f"{role} CPU {cpu} is not online (online: {format_cpu_list(sorted(online))})")
        if cpu not in allowed:
            info["warnings"].append(
                f"{role} CPU {cpu} is not in this process's allowed CPU set ({format_cpu_list(sorted(allowed))})"
            )
    if not info["taskset_available"]:
        info["warnings"].append("taskset binary not found; cannot pin children")
    c_sib = info["siblings"]["client"]
    s_sib = info["siblings"]["server"]
    if c_sib not in ("unavailable", None) and s_sib not in ("unavailable", None):
        c_set = set(parse_cpu_list(c_sib))
        s_set = set(parse_cpu_list(s_sib))
        if client_cpu in s_set or server_cpu in c_set:
            info["same_core"] = True
            info["warnings"].append(
                f"client CPU {client_cpu} (siblings {c_sib}) and server CPU {server_cpu} "
                f"(siblings {s_sib}) are SMT siblings; recorded as a fairness caveat"
            )
        else:
            info["same_core"] = False
    blockers = [w for w in info["warnings"] if "SMT siblings" not in w]
    if blockers:
        info["note"] = "pinning unavailable, falling back to unpinned execution: " + "; ".join(blockers)
        if strict_cfg:
            raise PqbenchError(
                "strict CPU affinity requested but pinning is unavailable",
                ExitCode.ENV,
                detail="\n".join(f"- {w}" for w in blockers),
                hint="remove --strict-affinity/--strict or use available CPUs",
            )
        return info
    if strict_cfg and info["same_core"]:
        raise PqbenchError(
            "strict CPU affinity requested but configured CPUs are SMT siblings",
            ExitCode.ENV,
            detail=f"client CPU {client_cpu} siblings {c_sib}; server CPU {server_cpu} siblings {s_sib}",
            hint="choose CPUs on different physical cores in config/bench.yaml tls.cpu_affinity",
        )
    info["pinned"] = True
    info["client_taskset"] = ["taskset", "-c", str(client_cpu)]
    info["server_taskset"] = ["taskset", "-c", str(server_cpu)]
    info["note"] = f"pinned via taskset: client CPU {client_cpu}, server CPU {server_cpu}"
    if info["same_core"]:
        info["note"] += " (SMT siblings; caveat recorded)"
    return info


# ---------------------------------------------------------------------------
# Binary / toolchain checks
# ---------------------------------------------------------------------------


def _is_exec(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except OSError:
        return False


def missing_binaries(
    ctx: ConfigContext,
    *,
    need_kem: bool = False,
    need_tls: bool = False,
    need_memory: bool = False,
    need_certs: bool = False,
    need_provider: bool = False,
) -> list[str]:
    missing: list[str] = []
    checks = []
    if need_kem:
        checks.append(("kem_bench", ctx.path("kem_bench")))
    if need_tls:
        checks.append(("tls_bench", ctx.path("tls_bench")))
    if need_memory:
        checks.append(("libmemcount.so", ctx.path("libmemcount")))
    if need_certs:
        checks.append(("openssl", ctx.path("openssl_bin")))
    if need_provider:
        checks.append(("oqsprovider.so", ctx.path("provider_module")))
    for label, path in checks:
        if not _is_exec(path):
            missing.append(f"{label}: {path}")
    if need_kem:
        libdir = ctx.path("liboqs_lib_dir")
        if not any(Path(p).exists() for p in glob.glob(str(libdir / "liboqs.so*"))):
            missing.append(f"liboqs shared library: {libdir}/liboqs.so*")
        if not ctx.path("openssl_bin").exists() and need_certs:
            pass
    return missing


def require_binaries(
    ctx: ConfigContext,
    *,
    need_kem: bool = False,
    need_tls: bool = False,
    need_memory: bool = False,
    need_certs: bool = False,
    need_provider: bool = False,
    what: str = "benchmark command",
) -> None:
    """Raise exit 3 with an actionable message when required binaries are missing."""
    missing = missing_binaries(
        ctx,
        need_kem=need_kem,
        need_tls=need_tls,
        need_memory=need_memory,
        need_certs=need_certs,
        need_provider=need_provider,
    )
    if not missing:
        return
    detail = "missing required runtime artifacts:\n" + "\n".join(f"- {m}" for m in missing)
    detail += (
        f"\nbuild directory: {ctx.path('build_dir')}"
        "\nbuild them with: scripts/build_bench.sh (toolchain must be installed under "
        f"{ctx.path('toolchain_prefix')}; see scripts/build_toolchain.sh)"
    )
    raise PqbenchError(
        f"cannot run {what}: toolchain/harness binaries are missing or not executable",
        ExitCode.ENV,
        detail=detail,
        hint="run scripts/build_toolchain.sh and scripts/build_bench.sh, or set PQ_BENCH_BUILD_DIR",
    )


def _ldd_check(binary: Path) -> dict:
    """Check that a harness resolves pinned OpenSSL/liboqs instead of system libs."""
    result = run_capture(["ldd", str(binary)], timeout=15)
    out = result.get("stdout") or ""
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    resolved: dict[str, str] = {}
    for ln in lines:
        parts = ln.split("=>")
        name = parts[0].strip().split(" ")[0]
        if len(parts) > 1:
            target = parts[1].strip().split(" ")[0]
            resolved[name] = target
    return {"ok": result["exit_code"] == 0, "resolved": resolved, "raw": out, "error": result.get("error")}


def check_toolchain(
    ctx: ConfigContext,
    *,
    need_kem: bool = True,
    need_tls: bool = True,
    need_memory: bool = False,
    need_certs: bool = False,
    check_harness_rpath: bool = True,
) -> dict:
    """Deep, non-fatal toolchain verification for ``pqbench validate``."""
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "", *, required: bool = True) -> None:
        checks.append({"name": name, "ok": bool(ok), "required": required, "detail": detail})

    env = ctx.child_env()
    prof = ctx.profile
    openssl_expected = str((prof.get("openssl") or {}).get("version") or "")
    liboqs_expected = str((prof.get("liboqs") or {}).get("version") or "")
    prov_expected = str((prof.get("oqs_provider") or {}).get("version") or "")

    # 1. openssl binary/version
    openssl_bin = ctx.path("openssl_bin")
    if _is_exec(openssl_bin):
        res = run_capture([str(openssl_bin), "version"], env=env, timeout=15)
        out = (res.get("stdout") or "").strip()
        ok = res["exit_code"] == 0 and (openssl_expected in out if openssl_expected else bool(out))
        add("openssl_binary", ok, out or res.get("stderr", ""))
        res_a = run_capture([str(openssl_bin), "version", "-a"], env=env, timeout=15)
        out_a = res_a.get("stdout") or ""
        info = {"version_output": out_a}
        for key in ("OPENSSLDIR", "MODULESDIR", "ENGINESDIR"):
            m = re.search(rf"^{key}:\s*\"?([^\"\n]+)\"?", out_a, re.MULTILINE)
            if m:
                info[key.lower()] = m.group(1).strip()
        ctx_versions = {"openssl": info}
    else:
        add("openssl_binary", False, f"not executable: {openssl_bin}")
        ctx_versions = {"openssl": {}}

    # 2. liboqs library
    liboqs_lib_dir = ctx.path("liboqs_lib_dir")
    liboqs_libs = sorted(glob.glob(str(liboqs_lib_dir / "liboqs.so*")))
    add("liboqs_library", bool(liboqs_libs), ", ".join(Path(p).name for p in liboqs_libs) or f"none under {liboqs_lib_dir}")
    if liboqs_libs:
        target = Path(liboqs_libs[0]).resolve()
        ver_match = re.search(r"liboqs\.so\.?([0-9][0-9A-Za-z.\-]*)?$", target.name)
        ctx_versions["liboqs"] = {"path": str(target), "lib_name": target.name, "expected": liboqs_expected}

    # 3. provider module
    provider_module = ctx.path("provider_module")
    add("oqs_provider_module", provider_module.is_file(), str(provider_module))
    ctx_versions["provider"] = {"module": str(provider_module), "expected": prov_expected}

    # 4. provider loads (default + oqsprovider)
    if _is_exec(openssl_bin) and provider_module.is_file():
        res = run_capture(
            [
                str(openssl_bin),
                "list",
                "-providers",
                "-provider",
                "default",
                "-provider",
                "oqsprovider",
            ],
            env=env,
            timeout=20,
        )
        out = (res.get("stdout") or "") + (res.get("stderr") or "")
        ok = res["exit_code"] == 0 and "oqsprovider" in out and "default" in out and "active" in out
        if prov_expected and "oqsprovider" in out:
            ok = ok and (prov_expected in out)
        add("provider_load", ok, out.strip()[:1200] or res.get("error") or "")
        ctx_versions["provider"]["load_output"] = out.strip()[:2000]
        ctx_versions["provider"]["loaded"] = ok
        # KEM enumeration count (provider side)
        res_k = run_capture(
            [
                str(openssl_bin),
                "list",
                "-kem-algorithms",
                "-provider",
                "default",
                "-provider",
                "oqsprovider",
            ],
            env=env,
            timeout=20,
        )
        kem_out = res_k.get("stdout") or ""
        oqs_kems = [ln.strip() for ln in kem_out.splitlines() if ln.strip().endswith("@ oqsprovider")]
        default_kems = [ln.strip() for ln in kem_out.splitlines() if ln.strip().endswith("@ default")]
        add(
            "provider_kem_list",
            res_k["exit_code"] == 0 and len(oqs_kems) > 0,
            f"oqsprovider KEM entries={len(oqs_kems)}, default entries={len(default_kems)}",
            required=False,
        )
        ctx_versions["provider"]["kem_entries_oqsprovider"] = len(oqs_kems)
        ctx_versions["provider"]["kem_entries_default"] = len(default_kems)

    # 5. harness binaries
    binaries: dict[str, dict] = {}
    need = []
    if need_kem:
        need.append(("kem_bench", ctx.path("kem_bench")))
    if need_tls:
        need.append(("tls_bench", ctx.path("tls_bench")))
    if need_memory:
        need.append(("libmemcount.so", ctx.path("libmemcount")))
    for label, path in need:
        exists = _is_exec(path)
        rec: dict[str, Any] = {"path": str(path), "exists": exists}
        if exists and label != "libmemcount.so":
            ver = run_capture([str(path), "--version"], env=env, timeout=15)
            ver_text = ((ver.get("stdout") or "") + " " + (ver.get("stderr") or "")).strip()
            rec["version_exit"] = ver["exit_code"]
            rec["version_output"] = ver_text[:400]
            rec["sha256"] = _sha256(path)
            if check_harness_rpath:
                ldd = _ldd_check(path)
                rec["ldd"] = ldd["resolved"]
                pinned_ok = _ldd_pinned(ctx, path, ldd["resolved"])
                rec["pinned_libs_ok"] = pinned_ok
                add(
                    f"ldd_pinned_{label}",
                    bool(ldd["ok"] and pinned_ok),
                    _ldd_detail(ctx, ldd["resolved"]),
                )
            add(f"binary_{label}", ver["exit_code"] == 0, ver_text or f"exit {ver['exit_code']}")
        else:
            add(f"binary_{label}", exists, str(path))
        binaries[label] = rec
    ctx_versions["binaries"] = binaries

    # 6. build config
    bc = ctx.path("build_config")
    add("build_config", bc.is_file(), str(bc), required=False)
    if bc.is_file():
        ctx_versions["build_config"] = _read(str(bc))[:4000]

    # 7. memory hook (optional unless requested)
    hook = ctx.path("libmemcount")
    add("memory_hook", _is_exec(hook), str(hook), required=bool(need_memory))

    # 8. cert generation capability
    if need_certs:
        add("openssl_bin_for_certs", _is_exec(openssl_bin), str(openssl_bin))

    required_ok = all(c["ok"] for c in checks if c["required"])
    failed = [c for c in checks if c["required"] and not c["ok"]]
    return {
        "ok": required_ok,
        "checks": checks,
        "failed": failed,
        "versions": ctx_versions,
        "generated_at_utc": iso_utc(),
        "environment": ctx.profile_name,
    }


def _sha256(path: Path) -> Optional[str]:
    from .util import sha256_file

    return sha256_file(path)


def _ldd_pinned(ctx: ConfigContext, binary: Path, resolved: Mapping[str, str]) -> bool:
    """Verify libssl/libcrypto/liboqs resolve under the pinned prefixes."""
    openssl_prefix = str(ctx.path("openssl_prefix"))
    liboqs_prefix = str(ctx.path("liboqs_prefix"))
    for name, target in resolved.items():
        if name.startswith(("libssl", "libcrypto")):
            if not target.startswith(openssl_prefix):
                return False
        if name.startswith("liboqs"):
            if not target.startswith(liboqs_prefix):
                return False
    return True


def _ldd_detail(ctx: ConfigContext, resolved: Mapping[str, str]) -> str:
    wanted = {k: v for k, v in resolved.items() if k.startswith(("libssl", "libcrypto", "liboqs"))}
    return "; ".join(f"{k} => {v}" for k, v in sorted(wanted.items())) or "no OpenSSL/liboqs dependencies found"


def runtime_summary(ctx: ConfigContext) -> dict:
    """Compact runtime description for metadata.json."""
    env = classify_environment()
    return {
        "environment": env,
        "cpu": cpu_topology(),
        "governor": read_governor(),
        "paths": {
            "repo_root": str(ctx.repo_root),
            "config_dir": str(ctx.config_dir),
            "build_dir": str(ctx.path("build_dir")),
            "bin_dir": str(ctx.path("bin_dir")),
            "kem_bench": str(ctx.path("kem_bench")),
            "tls_bench": str(ctx.path("tls_bench")),
            "libmemcount": str(ctx.path("libmemcount")),
            "openssl_prefix": str(ctx.path("openssl_prefix")),
            "liboqs_prefix": str(ctx.path("liboqs_prefix")),
            "provider_lib_dir": str(ctx.path("provider_lib_dir")),
            "provider_module": str(ctx.path("provider_module")),
            "results_dir": str(ctx.path("results_dir")),
            "certs_dir": str(ctx.path("certs_dir")),
        },
    }
