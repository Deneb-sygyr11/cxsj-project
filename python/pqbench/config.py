"""Configuration, profiles, path resolution and ``PQ_BENCH_*`` env overrides.

Sources (all loaded by :func:`load_context`):

* ``config/toolchains.yaml``     - profiles, pinned versions, install prefixes
* ``config/bench.yaml``          - benchmark policy, scenarios, paths, analysis defaults
* ``config/algorithms.overrides.yaml`` - human-maintained inventory overrides

Environment overrides supported by orchestration (DESIGN_SPEC section 3):

* ``PQ_BENCH_TOOLCHAIN_PREFIX``
* ``PQ_BENCH_OPENSSL_PREFIX``
* ``PQ_BENCH_LIBOQS_PREFIX``
* ``PQ_BENCH_OQS_PROVIDER_PREFIX``
* ``PQ_BENCH_BUILD_DIR``

All relative config paths are resolved against the repository root; CLI
``--output-dir`` paths are resolved against the current working directory.
"""

from __future__ import annotations

import copy
import ipaddress
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional

from .errors import ExitCode, PqbenchError
from .util import as_list, deep_merge, load_yaml_file

ENV_TOOLCHAIN_PREFIX = "PQ_BENCH_TOOLCHAIN_PREFIX"
ENV_OPENSSL_PREFIX = "PQ_BENCH_OPENSSL_PREFIX"
ENV_LIBOQS_PREFIX = "PQ_BENCH_LIBOQS_PREFIX"
ENV_OQS_PROVIDER_PREFIX = "PQ_BENCH_OQS_PROVIDER_PREFIX"
ENV_BUILD_DIR = "PQ_BENCH_BUILD_DIR"

PATH_ENV_VARS = (
    ENV_TOOLCHAIN_PREFIX,
    ENV_OPENSSL_PREFIX,
    ENV_LIBOQS_PREFIX,
    ENV_OQS_PROVIDER_PREFIX,
    ENV_BUILD_DIR,
)

VALID_OPERATIONS = ("keygen", "encaps", "decaps")
VALID_SCENARIO_MODES = ("loopback", "netem_netns")


def find_repo_root(start: Optional[os.PathLike | str] = None) -> Path:
    """Locate the repository root containing ``config/toolchains.yaml``."""
    candidates: list[Path] = []
    if start is not None:
        candidates.append(Path(start).resolve())
    env_root = os.environ.get("PQ_BENCH_REPO_ROOT")
    if env_root:
        candidates.append(Path(env_root).resolve())
    # python/pqbench/config.py -> parents[2] == repo root
    candidates.append(Path(__file__).resolve().parents[2])
    cwd = Path.cwd().resolve()
    candidates.append(cwd)
    candidates.extend(cwd.parents)
    for cand in candidates:
        if (cand / "config" / "toolchains.yaml").is_file() and (cand / "python" / "pqbench").is_dir():
            return cand
    # Fall back to the package location even if config is incomplete; the
    # loader will raise a clear error for the missing file.
    return Path(__file__).resolve().parents[2]


def _rewrite_prefix(value: Any, old: str, new: str) -> Any:
    if isinstance(value, str) and old and value == old:
        return new
    if isinstance(value, str) and old and value.startswith(old + "/"):
        return new + value[len(old):]
    return value


def _rewrite_tree(obj: Any, old: str, new: str) -> Any:
    if isinstance(obj, dict):
        return {k: _rewrite_tree(v, old, new) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rewrite_tree(v, old, new) for v in obj]
    return _rewrite_prefix(obj, old, new)


@dataclass
class ConfigContext:
    """Fully resolved configuration for one CLI invocation."""

    repo_root: Path
    config_dir: Path
    profile_name: str
    profile: dict
    toolchains: dict
    bench: dict
    overrides: dict
    overrides_base: dict
    overrides_local: Optional[dict]
    overrides_path: Path
    overrides_local_path: Optional[Path]
    paths: dict
    env_overrides: dict = field(default_factory=dict)
    tool_version: str = "1.0.0"

    # -- convenience accessors ------------------------------------------------

    def path(self, name: str) -> Path:
        try:
            return Path(self.paths[name])
        except KeyError as exc:  # pragma: no cover - programming error
            raise KeyError(f"unknown resolved path: {name}") from exc

    def bench_section(self, *keys: str, default: Any = None) -> Any:
        node: Any = self.bench
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def scenarios(self) -> list[dict]:
        raw = self.bench_section("tls", "rtt_scenarios", default=[]) or []
        return [dict(s) for s in raw if isinstance(s, dict)]

    def scenario(self, scenario_id: str) -> dict:
        for sc in self.scenarios():
            if sc.get("id") == scenario_id:
                return sc
        raise PqbenchError(
            f"unknown RTT scenario: {scenario_id!r}",
            ExitCode.USAGE,
            detail="configured scenarios: " + ", ".join(str(s.get("id")) for s in self.scenarios()),
        )

    def cpu_affinity(self) -> dict:
        return dict(self.bench_section("tls", "cpu_affinity", default={}) or {})

    def child_env(self, extra: Optional[Mapping[str, str]] = None) -> dict[str, str]:
        """Environment for harnesses/openssl: pinned libs and provider path."""
        env = dict(os.environ)
        lib_dirs = [str(self.paths["openssl_lib_dir"]), str(self.paths["liboqs_lib_dir"])]
        existing = env.get("LD_LIBRARY_PATH", "")
        parts = lib_dirs + ([existing] if existing else [])
        env["LD_LIBRARY_PATH"] = ":".join(p for p in parts if p)
        env["OPENSSL_MODULES"] = str(self.paths["provider_lib_dir"])
        env["PQ_BENCH_PROFILE"] = self.profile_name
        if extra:
            for k, v in extra.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = str(v)
        return env

    @property
    def format_toolchain(self) -> dict:
        """Toolchain description embedded in metadata/summary."""
        openssl = self.profile.get("openssl", {}) or {}
        liboqs = self.profile.get("liboqs", {}) or {}
        provider = self.profile.get("oqs_provider", {}) or {}
        return {
            "profile": self.profile_name,
            "label": self.profile.get("label"),
            "openssl": {
                "name": openssl.get("name", "OpenSSL"),
                "version": openssl.get("version"),
                "tag": openssl.get("tag"),
                "commit": openssl.get("commit"),
                "prefix": str(self.paths["openssl_prefix"]),
                "lib_dir": str(self.paths["openssl_lib_dir"]),
                "bin_dir": str(self.paths["openssl_bin_dir"]),
            },
            "liboqs": {
                "name": liboqs.get("name", "liboqs"),
                "version": liboqs.get("version"),
                "tag": liboqs.get("tag"),
                "commit": liboqs.get("commit"),
                "prefix": str(self.paths["liboqs_prefix"]),
                "lib_dir": str(self.paths["liboqs_lib_dir"]),
            },
            "oqs_provider": {
                "name": provider.get("name", "oqs-provider"),
                "version": provider.get("version"),
                "tag": provider.get("tag"),
                "commit": provider.get("commit"),
                "prefix": str(self.paths["provider_prefix"]),
                "lib_dir": str(self.paths["provider_lib_dir"]),
                "module": str(self.paths["provider_module"]),
                "module_present": Path(self.paths["provider_module"]).is_file(),
            },
            "providers": {
                "required": list((self.profile.get("providers", {}) or {}).get("required", ["default", "oqsprovider"])),
                "module_path": str(self.paths["provider_lib_dir"]),
            },
        }


def _apply_env_overrides(profile: dict, bench: dict) -> tuple[dict, dict, dict]:
    """Return ``(profile, bench, env_overrides)`` with ``PQ_BENCH_*`` applied."""
    prof = copy.deepcopy(profile)
    bn = copy.deepcopy(bench)
    applied: dict[str, str] = {}
    for var in PATH_ENV_VARS:
        val = os.environ.get(var)
        if val:
            applied[var] = val
    old_prefix = str(prof.get("toolchain_prefix") or "")
    if ENV_TOOLCHAIN_PREFIX in applied:
        new_prefix = applied[ENV_TOOLCHAIN_PREFIX]
        if old_prefix:
            prof = _rewrite_tree(prof, old_prefix, new_prefix)
        prof["toolchain_prefix"] = new_prefix
        old_prefix = new_prefix
    if ENV_OPENSSL_PREFIX in applied:
        p = applied[ENV_OPENSSL_PREFIX]
        openssl = prof.setdefault("openssl", {})
        openssl["prefix"] = p
        openssl["lib_dir"] = f"{p}/lib64"
        openssl["bin_dir"] = f"{p}/bin"
        openssl["modules_dir"] = f"{p}/lib64/ossl-modules"
        prof["openssl"] = openssl
    if ENV_LIBOQS_PREFIX in applied:
        p = applied[ENV_LIBOQS_PREFIX]
        liboqs = prof.setdefault("liboqs", {})
        liboqs["prefix"] = p
        liboqs["lib_dir"] = f"{p}/lib"
        prof["liboqs"] = liboqs
    if ENV_OQS_PROVIDER_PREFIX in applied:
        p = applied[ENV_OQS_PROVIDER_PREFIX]
        prov = prof.setdefault("oqs_provider", {})
        prov["prefix"] = p
        prov["lib_dir"] = f"{p}/lib"
        providers = prof.setdefault("providers", {})
        providers["module_path"] = f"{p}/lib"
        prof["oqs_provider"] = prov
        prof["providers"] = providers
    if ENV_BUILD_DIR in applied:
        bn.setdefault("paths", {})["build_dir"] = applied[ENV_BUILD_DIR]
    return prof, bn, applied


def _resolve_path(repo_root: Path, value: Any, default: Optional[str] = None) -> Path:
    raw = value if value not in (None, "") else default
    if raw is None:
        raise PqbenchError("missing required path in configuration", ExitCode.USAGE)
    p = Path(str(raw)).expanduser()
    if not p.is_absolute():
        p = repo_root / p
    return Path(os.path.normpath(str(p)))


def load_context(
    *,
    config_dir: Optional[os.PathLike | str] = None,
    profile: Optional[str] = None,
    repo_root: Optional[os.PathLike | str] = None,
    overrides_path: Optional[os.PathLike | str] = None,
    build_dir: Optional[os.PathLike | str] = None,
) -> ConfigContext:
    """Load and resolve all configuration. Raises :class:`PqbenchError` (exit 2)."""
    root = find_repo_root(repo_root)
    if config_dir in (None, ""):
        cfg_dir = root / "config"
    else:
        cfg_dir = Path(str(config_dir)).expanduser()
        if not cfg_dir.is_absolute():
            cfg_dir = Path.cwd() / cfg_dir
        cfg_dir = cfg_dir.resolve()
    if not cfg_dir.is_dir():
        raise PqbenchError(
            f"config directory not found: {cfg_dir}",
            ExitCode.USAGE,
            hint="pass --config-dir pointing at the repository config/ directory",
        )

    toolchains_path = cfg_dir / "toolchains.yaml"
    bench_path = cfg_dir / "bench.yaml"
    base_overrides_path = cfg_dir / "algorithms.overrides.yaml"
    toolchains = load_yaml_file(toolchains_path, what="toolchains config")
    bench = load_yaml_file(bench_path, what="bench config")
    overrides_base = load_yaml_file(base_overrides_path, required=False, what="algorithm overrides") or {}
    if not isinstance(toolchains, dict):
        raise PqbenchError(f"malformed toolchains config {toolchains_path}: expected a mapping", ExitCode.USAGE)
    if not isinstance(bench, dict):
        raise PqbenchError(f"malformed bench config {bench_path}: expected a mapping", ExitCode.USAGE)
    if not isinstance(overrides_base, dict):
        raise PqbenchError(f"malformed algorithm overrides {base_overrides_path}: expected a mapping", ExitCode.USAGE)

    for name, doc, p in (
        ("toolchains", toolchains, toolchains_path),
        ("bench", bench, bench_path),
    ):
        if doc.get("schema_version") not in (None, "1.0"):
            raise PqbenchError(
                f"unsupported {name} schema_version {doc.get('schema_version')!r} in {p} (expected '1.0')",
                ExitCode.USAGE,
            )

    # ---- profile selection -------------------------------------------------
    profiles = toolchains.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        raise PqbenchError(f"no profiles defined in {toolchains_path}", ExitCode.USAGE)
    selected = (profile or os.environ.get("PQ_BENCH_PROFILE") or toolchains.get("default_profile") or "").strip()
    if not selected:
        raise PqbenchError("no profile selected and toolchains.yaml has no default_profile", ExitCode.USAGE)
    if selected not in profiles:
        raise PqbenchError(
            f"unknown profile {selected!r}",
            ExitCode.USAGE,
            detail="available profiles: " + ", ".join(sorted(profiles)),
            hint="pass --profile <name> or add the profile to config/toolchains.yaml",
        )
    prof_raw = profiles[selected]
    if not isinstance(prof_raw, dict):
        raise PqbenchError(f"malformed profile {selected!r} in {toolchains_path}", ExitCode.USAGE)
    if prof_raw.get("enabled") is False:
        raise PqbenchError(
            f"profile {selected!r} is disabled/template and cannot be used: {prof_raw.get('label') or selected}",
            ExitCode.USAGE,
            hint="copy the template entry, pin versions, build and validate it first (docs/BUILD.md)",
        )
    if prof_raw.get("status") == "template":
        raise PqbenchError(
            f"profile {selected!r} is a template placeholder and cannot be used",
            ExitCode.USAGE,
            hint="build/validate the profile first; never reuse the default profile's binaries or baseline",
        )

    prof, bn, env_applied = _apply_env_overrides(prof_raw, bench)
    if build_dir:
        bn.setdefault("paths", {})["build_dir"] = str(build_dir)
        env_applied["--build-dir"] = str(build_dir)

    # ---- validate core profile fields --------------------------------------
    openssl = prof.get("openssl") or {}
    liboqs = prof.get("liboqs") or {}
    prov = prof.get("oqs_provider") or {}
    providers = prof.get("providers") or {}
    if not isinstance(openssl, dict) or not isinstance(liboqs, dict) or not isinstance(prov, dict):
        raise PqbenchError(f"malformed profile {selected!r}: openssl/liboqs/oqs_provider must be mappings", ExitCode.USAGE)
    if not openssl.get("prefix") or not liboqs.get("prefix") or not prov.get("prefix"):
        raise PqbenchError(
            f"profile {selected!r} is missing openssl/liboqs/oqs_provider prefixes in {toolchains_path}",
            ExitCode.USAGE,
        )

    # ---- resolve paths ------------------------------------------------------
    paths_cfg = bn.get("paths") or {}
    if not isinstance(paths_cfg, dict):
        raise PqbenchError(f"malformed bench config {bench_path}: paths must be a mapping", ExitCode.USAGE)
    toolchain_prefix = _resolve_path(root, prof.get("toolchain_prefix"), str(prof.get("toolchain_prefix") or ""))
    openssl_prefix = _resolve_path(root, openssl.get("prefix"))
    openssl_lib_dir = _resolve_path(root, openssl.get("lib_dir"), str(openssl_prefix / "lib64"))
    openssl_bin_dir = _resolve_path(root, openssl.get("bin_dir"), str(openssl_prefix / "bin"))
    openssl_modules_dir = _resolve_path(
        root, openssl.get("modules_dir"), str(openssl_prefix / "lib64" / "ossl-modules")
    )
    liboqs_prefix = _resolve_path(root, liboqs.get("prefix"))
    liboqs_lib_dir = _resolve_path(root, liboqs.get("lib_dir"), str(liboqs_prefix / "lib"))
    provider_prefix = _resolve_path(root, prov.get("prefix"))
    provider_lib_dir = _resolve_path(root, prov.get("lib_dir"), str(provider_prefix / "lib"))
    providers_module_path = _resolve_path(root, providers.get("module_path"), str(provider_lib_dir))
    build_dir = _resolve_path(root, paths_cfg.get("build_dir"), "build/bench")
    bin_dir = build_dir / "bin"
    build_dir_overridden = bool(env_applied.get(ENV_BUILD_DIR) or build_dir)
    if ENV_BUILD_DIR in env_applied or "--build-dir" in env_applied:
        memory_hook = bin_dir / "libmemcount.so"
    else:
        memory_hook = _resolve_path(
            root, paths_cfg.get("memory_hook"), str(bin_dir / "libmemcount.so")
        )
    results_dir = _resolve_path(root, paths_cfg.get("results_dir"), "results")
    certs_dir = _resolve_path(root, paths_cfg.get("certs_dir"), "build/certs")

    paths = {
        "repo_root": root,
        "config_dir": cfg_dir,
        "toolchains_config": toolchains_path,
        "bench_config": bench_path,
        "overrides_config": base_overrides_path,
        "toolchain_prefix": toolchain_prefix,
        "openssl_prefix": openssl_prefix,
        "openssl_lib_dir": openssl_lib_dir,
        "openssl_bin_dir": openssl_bin_dir,
        "openssl_modules_dir": openssl_modules_dir,
        "openssl_bin": openssl_bin_dir / "openssl",
        "liboqs_prefix": liboqs_prefix,
        "liboqs_lib_dir": liboqs_lib_dir,
        "provider_prefix": provider_prefix,
        "provider_lib_dir": provider_lib_dir,
        "provider_module": provider_lib_dir / "oqsprovider.so",
        "providers_module_path": providers_module_path,
        "build_dir": build_dir,
        "bin_dir": bin_dir,
        "kem_bench": bin_dir / "kem_bench",
        "tls_bench": bin_dir / "tls_bench",
        "libmemcount": memory_hook,
        "memory_hook": memory_hook,
        "build_config": build_dir / "build_config.txt",
        "results_dir": results_dir,
        "certs_dir": certs_dir,
        "discovery_logs_dir": root / "logs" / "discovery",
    }

    # ---- local overrides file ----------------------------------------------
    overrides_local: Optional[dict] = None
    overrides_local_path: Optional[Path] = None
    if overrides_path:
        p = Path(str(overrides_path)).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        p = p.resolve()
        if not p.is_file():
            raise PqbenchError(f"overrides file not found: {p}", ExitCode.USAGE)
        loaded = load_yaml_file(p, what="local algorithm overrides")
        if not isinstance(loaded, dict):
            raise PqbenchError(f"malformed local overrides {p}: expected a mapping", ExitCode.USAGE)
        overrides_local = loaded
        overrides_local_path = p
        overrides = _merge_overrides(overrides_base, loaded)
        overrides_path_out = p
    else:
        overrides = copy.deepcopy(overrides_base)
        overrides_path_out = base_overrides_path

    ctx = ConfigContext(
        repo_root=root,
        config_dir=cfg_dir,
        profile_name=selected,
        profile=prof,
        toolchains=toolchains,
        bench=bn,
        overrides=overrides,
        overrides_base=overrides_base,
        overrides_local=overrides_local,
        overrides_path=overrides_path_out,
        overrides_local_path=overrides_local_path,
        paths=paths,
        env_overrides=env_applied,
    )
    validate_bench_config(ctx)
    return ctx


def _merge_overrides(base: dict, local: dict) -> dict:
    """Merge local overrides over base overrides with per-name KEM merge."""
    out = copy.deepcopy(base)
    for key, val in local.items():
        if key == "kems" and isinstance(val, dict):
            kems = out.setdefault("kems", {})
            if not isinstance(kems, dict):
                kems = {}
                out["kems"] = kems
            for name, meta in val.items():
                if isinstance(meta, dict) and isinstance(kems.get(name), dict):
                    kems[name] = deep_merge(kems[name], meta)
                else:
                    kems[name] = copy.deepcopy(meta)
        elif key == "baselines" and isinstance(val, list):
            existing = {b.get("group"): b for b in out.get("baselines", []) if isinstance(b, dict)}
            order: list[Any] = []
            seen: set[str] = set()
            for item in val:
                if isinstance(item, dict) and item.get("group") in existing:
                    g = item["group"]
                    merged = deep_merge(existing[g], item)
                    order.append(merged)
                    seen.add(g)
                else:
                    order.append(copy.deepcopy(item))
                    if isinstance(item, dict) and item.get("group"):
                        seen.add(item["group"])
            for g, b in existing.items():
                if g not in seen:
                    order.append(b)
            out["baselines"] = order
        elif key == "excluded" and isinstance(val, list):
            base_ex = list(out.get("excluded", []) or [])
            names = {str(e.get("name")) for e in base_ex if isinstance(e, dict)}
            for item in val:
                if isinstance(item, dict) and str(item.get("name")) in names:
                    continue
                base_ex.append(copy.deepcopy(item))
            out["excluded"] = base_ex
        else:
            out[key] = copy.deepcopy(val)
    return out


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _positive_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def _nonneg_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0


def validate_bench_config(ctx: ConfigContext) -> None:
    """Validate bench.yaml policy values; raises PqbenchError (exit 2)."""
    errs: list[str] = []
    bench = ctx.bench
    env = bench.get("environment") or {}
    if not isinstance(env, dict):
        errs.append("environment: must be a mapping")
    kem = bench.get("kem") or {}
    if not isinstance(kem, dict):
        errs.append("kem: must be a mapping")
        kem = {}
    ops = kem.get("operations", list(VALID_OPERATIONS))
    if not isinstance(ops, list) or not ops or any(o not in VALID_OPERATIONS for o in ops):
        errs.append(f"kem.operations: must be a non-empty subset of {list(VALID_OPERATIONS)}, got {ops!r}")
    for key in ("warmup", "iterations"):
        if key in kem and not (isinstance(kem[key], int) and not isinstance(kem[key], bool) and kem[key] >= 0):
            errs.append(f"kem.{key}: must be a non-negative integer")
    if "time_budget_s" in kem and not _positive_number(kem["time_budget_s"]):
        errs.append("kem.time_budget_s: must be a positive number")
    tls = bench.get("tls") or {}
    if not isinstance(tls, dict):
        errs.append("tls: must be a mapping")
        tls = {}
    for key in ("warmup", "iterations"):
        if key in tls and not (isinstance(tls[key], int) and not isinstance(tls[key], bool) and tls[key] >= 0):
            errs.append(f"tls.{key}: must be a non-negative integer")
    if "iterations" in tls and isinstance(tls["iterations"], int) and tls["iterations"] < 1:
        errs.append("tls.iterations: must be >= 1")
    if "tcp_nodelay" in tls and not isinstance(tls["tcp_nodelay"], bool):
        errs.append("tls.tcp_nodelay: must be a boolean")
    for key in ("connect_timeout_ms", "handshake_timeout_ms", "server_idle_timeout_ms"):
        if key in tls and not (type(tls[key]) is int and 1 <= tls[key] <= 3600000):
            errs.append(f"tls.{key}: must be an integer from 1 to 3600000")
    if "server_ready_timeout_s" in tls and not _positive_number(tls["server_ready_timeout_s"]):
        errs.append("tls.server_ready_timeout_s: must be a positive number")

    scenarios = tls.get("rtt_scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        errs.append("tls.rtt_scenarios: must be a non-empty list")
        scenarios = []
    seen_ids: set[str] = set()
    for i, sc in enumerate(scenarios):
        label = f"tls.rtt_scenarios[{i}]"
        if not isinstance(sc, dict):
            errs.append(f"{label}: must be a mapping")
            continue
        sid = sc.get("id")
        if not isinstance(sid, str) or not sid:
            errs.append(f"{label}.id: required non-empty string")
        elif sid in seen_ids:
            errs.append(f"{label}.id: duplicate scenario id {sid!r}")
        else:
            seen_ids.add(sid)
        mode = sc.get("mode")
        if mode not in VALID_SCENARIO_MODES:
            errs.append(f"{label}.mode: must be one of {list(VALID_SCENARIO_MODES)}, got {mode!r}")
            continue
        for key in ("bind_host", "client_host"):
            host = sc.get(key)
            if not isinstance(host, str) or not host:
                errs.append(f"{label}.{key}: required host string")
                continue
            try:
                ip = ipaddress.ip_address(host)
            except ValueError:
                errs.append(f"{label}.{key}: {host!r} is not an IP address")
                continue
            if ip.is_unspecified:
                errs.append(f"{label}.{key}: refusing unspecified address {host!r} (public/wildcard bind not allowed)")
            if mode == "loopback" and not ip.is_loopback:
                errs.append(f"{label}.{key}: loopback scenario requires a loopback address, got {host!r}")
            if mode == "netem_netns" and not ip.is_private:
                errs.append(f"{label}.{key}: netem scenario requires a private/isolated address, got {host!r}")
        if mode == "netem_netns":
            for key in ("server_cidr", "client_cidr"):
                cidr = sc.get(key)
                if not isinstance(cidr, str):
                    errs.append(f"{label}.{key}: required CIDR string")
                    continue
                try:
                    net = ipaddress.ip_network(cidr, strict=False)
                except ValueError:
                    errs.append(f"{label}.{key}: invalid CIDR {cidr!r}")
                    continue
                if not net.is_private:
                    errs.append(f"{label}.{key}: must be a private/isolated subnet, got {cidr!r}")
            delay = sc.get("one_way_delay_ms")
            if delay is not None and not _nonneg_number(delay):
                errs.append(f"{label}.one_way_delay_ms: must be a non-negative number")
            for key in ("server_ns", "client_ns", "server_veth", "client_veth"):
                if not isinstance(sc.get(key), str) or not sc.get(key):
                    errs.append(f"{label}.{key}: required string")
            # host/CIDR consistency
            try:
                if sc.get("server_cidr") and sc.get("bind_host"):
                    snet = ipaddress.ip_network(sc["server_cidr"], strict=False)
                    bip = ipaddress.ip_address(sc["bind_host"])
                    if bip not in snet:
                        errs.append(f"{label}.bind_host {bip} is not inside server_cidr {snet}")
                if sc.get("server_cidr") and sc.get("client_host"):
                    snet = ipaddress.ip_network(sc["server_cidr"], strict=False)
                    cip = ipaddress.ip_address(sc["client_host"])
                    if cip not in snet:
                        errs.append(f"{label}.client_host {cip} is not inside server_cidr {snet}")
                if sc.get("client_cidr"):
                    try:
                        c_iface = ipaddress.ip_interface(sc["client_cidr"])
                    except ValueError:
                        errs.append(f"{label}.client_cidr: invalid interface CIDR {sc['client_cidr']!r}")
                        c_iface = None
                    if c_iface is not None:
                        if c_iface.ip.is_loopback:
                            errs.append(f"{label}.client_cidr: must not be loopback")
                        if sc.get("bind_host") and ipaddress.ip_address(sc["bind_host"]) == c_iface.ip:
                            errs.append(
                                f"{label}: bind_host {sc['bind_host']} collides with client address {c_iface.ip}"
                            )
            except ValueError:
                pass  # already reported above
            if sc.get("client_host") and sc.get("bind_host") and sc["client_host"] != sc["bind_host"]:
                # In the isolated veth setup the client dials the server address.
                errs.append(
                    f"{label}: netem scenario expects client_host == bind_host (client connects to server address), "
                    f"got client_host={sc.get('client_host')!r} bind_host={sc.get('bind_host')!r}"
                )
        if "ping_count" in sc and not (isinstance(sc["ping_count"], int) and sc["ping_count"] >= 1):
            errs.append(f"{label}.ping_count: must be a positive integer")
        if "tolerance_ms" in sc and not _nonneg_number(sc["tolerance_ms"]):
            errs.append(f"{label}.tolerance_ms: must be a non-negative number")
    if not any(isinstance(s, dict) and s.get("mode") == "loopback" for s in scenarios):
        errs.append("tls.rtt_scenarios: at least one loopback scenario is required")
    baselines = tls.get("baseline_groups")
    if baselines is not None and (not isinstance(baselines, list) or not baselines):
        errs.append("tls.baseline_groups: must be a non-empty list")
    primary = tls.get("primary_baseline")
    if primary and isinstance(baselines, list) and primary not in baselines:
        errs.append(f"tls.primary_baseline {primary!r} must be listed in tls.baseline_groups")
    affinity = tls.get("cpu_affinity") or {}
    if isinstance(affinity, dict) and affinity.get("enabled"):
        c = affinity.get("client_cpu")
        s = affinity.get("server_cpu")
        if not (isinstance(c, int) and not isinstance(c, bool) and c >= 0):
            errs.append("tls.cpu_affinity.client_cpu: must be a non-negative integer")
        if not (isinstance(s, int) and not isinstance(s, bool) and s >= 0):
            errs.append("tls.cpu_affinity.server_cpu: must be a non-negative integer")
        if isinstance(c, int) and isinstance(s, int) and c == s:
            errs.append("tls.cpu_affinity: client_cpu and server_cpu must be distinct")
    analysis = bench.get("analysis") or {}
    if isinstance(analysis, dict):
        bg = analysis.get("baseline_group")
        if bg is not None and (not isinstance(bg, str) or not bg):
            errs.append("analysis.baseline_group: must be a non-empty string")
    if errs:
        raise PqbenchError(
            "invalid bench configuration (config/bench.yaml)",
            ExitCode.USAGE,
            detail="\n".join(f"- {e}" for e in errs),
            hint="fix the listed config values; see docs/DESIGN_SPEC.md section 5",
        )


def configured_scenarios(ctx: ConfigContext) -> list[dict]:
    return ctx.scenarios()


def scenario_required(
    ctx: ConfigContext,
    scenario: Mapping[str, Any],
    *,
    require_rtt: bool = False,
    explicitly_selected: bool = False,
) -> tuple[bool, str]:
    """Whether an unavailable scenario must cause exit 6, and why."""
    if require_rtt:
        return True, "--require-rtt"
    if scenario.get("required"):
        return True, "config rtt_scenarios.required"
    if explicitly_selected:
        return True, "explicitly selected scenario"
    return False, "optional scenario"
