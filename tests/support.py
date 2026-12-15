"""Shared helpers for the pqbench test suite.

Stdlib only (plus PyYAML when parsing config / inventories).  The tests are
designed to run from the repository root:

    PYTHONPATH=python python3 -m unittest discover -s tests -v

or through ``scripts/run_tests.sh``.  Every helper here is read-only with
respect to production artifacts: run outputs are always written to temporary
directories, and the production ``results/`` and ``config/`` trees are never
modified.
"""

from __future__ import annotations

import json
import hashlib
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
PYTHON_DIR = REPO_ROOT / "python"
CONFIG_DIR = REPO_ROOT / "config"
FIXTURES_DIR = TESTS_DIR / "fixtures"
SYNTHETIC_RUN = FIXTURES_DIR / "synthetic_run"
PROD_RESULTS_DIR = REPO_ROOT / "results"

#: Profile name of the single pinned toolchain (config/toolchains.yaml).
DEFAULT_PROFILE = "oqs-3.2.0-alpha2__oqsprov-0.4.0"

#: Pinned toolchain install prefix (DESIGN_SPEC section 3).
TOOLCHAIN_PREFIX = Path("/opt/pqbench")
OPENSSL_PREFIX = TOOLCHAIN_PREFIX / "openssl-3.2.0-alpha2"
LIBOQS_PREFIX = TOOLCHAIN_PREFIX / "liboqs-0.7.2"
PROVIDER_PREFIX = TOOLCHAIN_PREFIX / "oqs-provider-0.4.0"

#: Test runtime policy knobs (see tests/README.md).
FAST_MODE = os.environ.get("PQB_TEST_FAST", "") not in ("", "0", "false", "no")


# ---------------------------------------------------------------------------
# Python package / CLI plumbing
# ---------------------------------------------------------------------------

def ensure_python_path() -> None:
    """Make ``import pqbench`` resolve to the repository package."""
    path = str(PYTHON_DIR)
    if path not in sys.path:
        sys.path.insert(0, path)


def clean_env(extra: Optional[Mapping[str, Any]] = None) -> dict[str, str]:
    """Environment for child processes: package path, no inherited PQ_BENCH_*.

    Inherited ``PQ_BENCH_*`` overrides are removed so a developer shell cannot
    silently redirect test runs; pass them explicitly through ``extra``.
    """
    env = dict(os.environ)
    for key in list(env):
        if key.startswith("PQ_BENCH_"):
            del env[key]
    old = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(PYTHON_DIR) + (os.pathsep + old if old else "")
    # Keep test runs deterministic and non-interactive.
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if extra:
        for key, value in extra.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = str(value)
    return env


def run_cli(
    *args: Any,
    env_extra: Optional[Mapping[str, Any]] = None,
    cwd: Optional[Path] = None,
    timeout: float = 240.0,
) -> subprocess.CompletedProcess:
    """Run ``python -m pqbench <args>``; returns the CompletedProcess.

    stdout/stderr are captured as text.  Never raises on non-zero exit codes.
    """
    return subprocess.run(
        [sys.executable, "-m", "pqbench", *[str(a) for a in args]],
        cwd=str(cwd or REPO_ROOT),
        env=clean_env(env_extra),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )


def cli_importable() -> tuple[bool, str]:
    """Return (ok, reason) for whether the orchestration package imports."""
    ensure_python_path()
    try:
        import pqbench  # noqa: F401
    except Exception as exc:  # pragma: no cover - depends on dev state
        return False, f"python/pqbench package not importable: {type(exc).__name__}: {exc}"
    required = [PYTHON_DIR / "pqbench" / "__main__.py"]
    if not all(p.is_file() for p in required):
        return False, "python/pqbench/__main__.py not present yet"
    return True, ""


def require_cli(tc: unittest.TestCase) -> None:
    ok, reason = cli_importable()
    if not ok:
        tc.skipTest(f"pipeline not ready: {reason}")


# ---------------------------------------------------------------------------
# Toolchain / harness availability
# ---------------------------------------------------------------------------

def bin_path(name: str) -> Path:
    """Path of a built harness binary: build/bench/bin/<name>."""
    return REPO_ROOT / "build" / "bench" / "bin" / name


def have_binary(name: str) -> bool:
    path = bin_path(name)
    return path.is_file() and os.access(path, os.X_OK)


def harness_env(extra: Optional[Mapping[str, Any]] = None) -> dict[str, str]:
    """Environment that loads the pinned OpenSSL/liboqs/provider for harnesses."""
    env = clean_env()
    # Drop any PQ_BENCH_* before adding the pinned library paths.
    lib_dirs = [
        str(OPENSSL_PREFIX / "lib64"),
        str(LIBOQS_PREFIX / "lib"),
    ]
    existing = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = ":".join(lib_dirs + ([existing] if existing else []))
    env["OPENSSL_MODULES"] = str(PROVIDER_PREFIX / "lib")
    if extra:
        env.update({k: str(v) for k, v in extra.items()})
    return env


def toolchain_missing_reason(require: Iterable[str] = ("kem_bench", "tls_bench")) -> Optional[str]:
    """Return None when the toolchain + requested harnesses look usable.

    Otherwise return a human-readable skip reason.  This never claims a harness
    works: tests still execute the binary and fail on real errors.
    """
    require = tuple(require)
    missing: list[str] = []
    for name in require:
        filename = "libmemcount.so" if name in ("libmemcount", "libmemcount.so") else name
        if not have_binary(filename):
            missing.append(f"{bin_path(filename)} (run scripts/build_bench.sh)")
    if any(n in require for n in ("kem_bench", "tls_bench")):
        if not (OPENSSL_PREFIX / "lib64").is_dir():
            missing.append(f"pinned OpenSSL prefix {OPENSSL_PREFIX}/lib64")
        if not (PROVIDER_PREFIX / "lib" / "oqsprovider.so").is_file():
            missing.append(f"oqs-provider module {PROVIDER_PREFIX}/lib/oqsprovider.so")
    if "kem_bench" in require:
        if not (LIBOQS_PREFIX / "lib").is_dir():
            missing.append(f"liboqs prefix {LIBOQS_PREFIX}/lib")
    if "libmemcount" in require and not have_binary("libmemcount.so"):
        missing.append(f"{bin_path('libmemcount.so')}")
    if missing:
        return "toolchain/harness not ready: missing " + "; ".join(missing)
    return None


def require_toolchain(tc: unittest.TestCase, *names: str) -> None:
    """Skip with an explicit reason when the toolchain or harness is absent."""
    reason = toolchain_missing_reason(names or ("kem_bench", "tls_bench"))
    if reason:
        tc.skipTest(reason)


def require_binaries(tc: unittest.TestCase, *names: str) -> None:
    """Skip unless the named binaries exist (does not check the toolchain)."""
    reason = toolchain_missing_reason(names)
    if reason:
        tc.skipTest(reason)


# ---------------------------------------------------------------------------
# Config / inventory loading
# ---------------------------------------------------------------------------

def load_yaml_file(path: Path) -> Any:
    try:
        import yaml  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise unittest.SkipTest(f"PyYAML not available: {exc}") from exc
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_json_file(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def import_pqbench():
    """Import and return the pqbench package; skips the test if unavailable."""
    ensure_python_path()
    try:
        import pqbench  # type: ignore
        return pqbench
    except Exception as exc:
        raise unittest.SkipTest(f"python/pqbench package not importable yet: {type(exc).__name__}: {exc}") from exc


def algorithms_inventory() -> Optional[dict]:
    """Load config/algorithms.yaml if discovery has produced it."""
    path = CONFIG_DIR / "algorithms.yaml"
    if not path.is_file():
        return None
    try:
        data = load_yaml_file(path)
    except unittest.SkipTest:
        raise
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def inventory_groups(inventory: Optional[Mapping[str, Any]]) -> dict[str, dict]:
    """Normalise the inventory's TLS group table to {group_name: metadata}.

    Accepts either ``inventory["groups"]`` as a mapping or as a list of entries
    carrying ``group``/``name``.  Returns {} when unavailable.
    """
    if not isinstance(inventory, Mapping):
        return {}
    groups = inventory.get("groups")
    out: dict[str, dict] = {}
    if isinstance(groups, Mapping):
        for name, meta in groups.items():
            if isinstance(meta, Mapping):
                out[str(name)] = dict(meta)
    elif isinstance(groups, list):
        for meta in groups:
            if not isinstance(meta, Mapping):
                continue
            name = meta.get("group") or meta.get("name")
            if name:
                out[str(name)] = dict(meta)
    return out


def inventory_kems(inventory: Optional[Mapping[str, Any]]) -> dict[str, dict]:
    """Normalise the inventory's KEM table to {liboqs_name: metadata}."""
    if not isinstance(inventory, Mapping):
        return {}
    kems = inventory.get("kems")
    out: dict[str, dict] = {}
    if isinstance(kems, Mapping):
        for name, meta in kems.items():
            if isinstance(meta, Mapping):
                out[str(name)] = dict(meta)
    elif isinstance(kems, list):
        for meta in kems:
            if not isinstance(meta, Mapping):
                continue
            name = meta.get("name") or meta.get("algorithm")
            if name:
                out[str(name)] = dict(meta)
    return out


def inventory_baselines(inventory: Optional[Mapping[str, Any]]) -> list[str]:
    """Return baseline group names configured in the inventory or bench config."""
    names: list[str] = []
    if isinstance(inventory, Mapping):
        baselines = inventory.get("baselines")
        if isinstance(baselines, Mapping):
            names = [str(k) for k in baselines]
        elif isinstance(baselines, list):
            for item in baselines:
                if isinstance(item, Mapping):
                    name = item.get("group") or item.get("name")
                    if name:
                        names.append(str(name))
                elif isinstance(item, str):
                    names.append(item)
    if names:
        return names
    try:
        bench = load_yaml_file(CONFIG_DIR / "bench.yaml")
        baseline_groups = (bench.get("tls") or {}).get("baseline_groups") or []
        return [str(g) for g in baseline_groups]
    except Exception:
        return ["x25519", "P-256"]


def list_groups_via_harness(timeout: float = 30.0) -> Optional[list[dict]]:
    """Query ``tls_bench --list-groups`` (read-only) and return parsed entries.

    Returns None when tls_bench is unavailable or the output cannot be parsed.
    """
    if not have_binary("tls_bench"):
        return None
    cmd = [
        str(bin_path("tls_bench")),
        "--list-groups",
        "--provider-path",
        str(PROVIDER_PREFIX / "lib"),
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=harness_env(),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    text = proc.stdout.strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Tolerate log lines before the JSON payload.
        start = min([i for i in (text.find("["), text.find("{")) if i >= 0] or [-1])
        if start < 0:
            return None
        try:
            data = json.loads(text[start:])
        except json.JSONDecodeError:
            return None
    entries: list[dict] = []
    if isinstance(data, Mapping):
        candidates = data.get("groups") or data.get("tls_groups") or data.get("capabilities")
        if isinstance(candidates, list):
            data = candidates
        elif isinstance(candidates, Mapping):
            data = [dict(v, group=k) if isinstance(v, Mapping) else {"group": k} for k, v in candidates.items()]
    if isinstance(data, list):
        for item in data:
            if isinstance(item, str):
                entries.append({"group": item})
            elif isinstance(item, Mapping):
                name = item.get("group") or item.get("name") or item.get("alg")
                if name:
                    entry = dict(item)
                    entry["group"] = str(name)
                    entries.append(entry)
    return entries or None


def discovered_group_names() -> Optional[list[str]]:
    """Actual discovered TLS group names.

    Preference order: config/algorithms.yaml (generated discovery) then a live
    read-only ``tls_bench --list-groups`` query.  Returns None if neither is
    available.
    """
    inv = algorithms_inventory()
    groups = inventory_groups(inv)
    if groups:
        return list(groups.keys())
    entries = list_groups_via_harness()
    if entries:
        return [e["group"] for e in entries]
    return None


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------

def copy_fixture(dest: Path | str, name: str = "synthetic_run") -> Path:
    """Copy a committed fixture tree into ``dest`` and return the new path."""
    src = FIXTURES_DIR / name
    if not src.is_dir():
        raise FileNotFoundError(f"fixture not found: {src}")
    dest_path = Path(dest)
    if dest_path.exists():
        shutil.rmtree(dest_path)
    shutil.copytree(src, dest_path)
    return dest_path


def temp_dir(tc: unittest.TestCase, prefix: str = "pqbench-test-") -> Path:
    """Create a TemporaryDirectory cleaned up when the test finishes."""
    tmp = tempfile.TemporaryDirectory(prefix=prefix)
    tc.addCleanup(tmp.cleanup)
    return Path(tmp.name)


# ---------------------------------------------------------------------------
# JSONL / numbers
# ---------------------------------------------------------------------------

def read_jsonl_strict(path: Path) -> list[dict]:
    """Read a JSONL file, failing loudly on malformed lines."""
    records: list[dict] = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise AssertionError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise AssertionError(f"{path}:{lineno}: expected JSON object, got {type(obj).__name__}")
            records.append(obj)
    return records


def read_json_strict(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def approx_equal(actual: Any, expected: Any, *, rel: float = 1e-9, abs_tol: float = 1e-9) -> bool:
    """Numeric comparison that never treats None as 0."""
    if expected is None:
        return actual is None
    if actual is None:
        return False
    if not is_number(actual) or not is_number(expected):
        return actual == expected
    return math.isclose(float(actual), float(expected), rel_tol=rel, abs_tol=abs_tol)


def assert_close(
    tc: unittest.TestCase,
    actual: Any,
    expected: Any,
    *,
    rel: float = 1e-9,
    abs_tol: float = 1e-9,
    msg: str = "",
) -> None:
    """Assert numeric closeness with explicit null semantics (None == None)."""
    if expected is None:
        tc.assertIsNone(actual, msg or f"expected null, got {actual!r}")
        return
    tc.assertIsNotNone(actual, msg or f"expected {expected!r}, got null")
    tc.assertTrue(
        is_number(actual),
        msg or f"expected numeric {expected!r}, got non-numeric {actual!r}",
    )
    tc.assertTrue(
        math.isclose(float(actual), float(expected), rel_tol=rel, abs_tol=abs_tol),
        msg or f"expected {expected!r}, got {actual!r}",
    )


# ---------------------------------------------------------------------------
# Independent R7 quantiles (deliberately implemented from the spec, not
# imported from pqbench, so aggregation bugs are not mirrored by the tests).
# ---------------------------------------------------------------------------

def r7(values: Sequence[float], p: float) -> Optional[float]:
    """Linear-interpolation quantile, R type 7, from DESIGN_SPEC 5.4."""
    xs = sorted(float(v) for v in values if is_number(v))
    n = len(xs)
    if n == 0:
        return None
    if n == 1:
        return xs[0]
    h = (n - 1) * p
    lo = int(math.floor(h))
    hi = min(lo + 1, n - 1)
    frac = h - lo
    if frac == 0.0:
        return xs[lo]
    return xs[lo] + frac * (xs[hi] - xs[lo])


def r7_stats(values: Sequence[float]) -> dict[str, Any]:
    """Independent {n, median, p95, p99, min, max, mean} from raw values."""
    xs = sorted(float(v) for v in values if is_number(v))
    n = len(xs)
    if n == 0:
        return {"n": 0, "median": None, "p95": None, "p99": None, "min": None, "max": None, "mean": None}
    return {
        "n": n,
        "median": r7(xs, 0.5),
        "p95": r7(xs, 0.95),
        "p99": r7(xs, 0.99),
        "min": xs[0],
        "max": xs[-1],
        "mean": sum(xs) / n,
    }


def find_png_figures(run_dir: Path) -> list[Path]:
    """PNG files under <run_dir>/figures (sorted)."""
    fig_dir = run_dir / "figures"
    if not fig_dir.is_dir():
        return []
    return sorted(p for p in fig_dir.glob("*.png") if p.is_file())


def sha256_file(path: Path | str) -> str:
    """SHA-256 hex digest of a file (streamed; handles large raw files)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_is_valid(path: Path) -> bool:
    try:
        with open(path, "rb") as fh:
            head = fh.read(8)
        return head == b"\x89PNG\r\n\x1a\n" and path.stat().st_size > 200
    except OSError:
        return False


def matplotlib_available() -> bool:
    try:
        import matplotlib  # noqa: F401
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Small assertions used across test modules
# ---------------------------------------------------------------------------

def assert_eq(tc: unittest.TestCase, actual: Any, expected: Any, msg: str = "") -> None:
    tc.assertEqual(actual, expected, msg or f"expected {expected!r}, got {actual!r}")


def assert_true(tc: unittest.TestCase, value: Any, msg: str = "") -> None:
    tc.assertTrue(value, msg or f"expected truthy, got {value!r}")


def assert_status(tc: unittest.TestCase, record: Mapping[str, Any], status: str, msg: str = "") -> None:
    tc.assertEqual(record.get("status"), status, msg or f"status: {record.get('status')!r} != {status!r}")
