"""Small shared helpers: time, hashing, atomic files, JSONL, logging, tables."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

import yaml

from .errors import ExitCode, PqbenchError


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: Optional[datetime] = None) -> str:
    """ISO-8601 UTC second precision, e.g. ``2026-12-15T12:45:00Z``."""
    dt = dt or utc_now()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compact_utc(dt: Optional[datetime] = None) -> str:
    """Compact UTC stamp used in run ids, e.g. ``20261215T124500Z``."""
    dt = dt or utc_now()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def parse_iso_utc(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Hashing / paths
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8", errors="replace"))


def sha256_file(path: os.PathLike | str) -> Optional[str]:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def relpath_str(path: os.PathLike | str, base: os.PathLike | str) -> str:
    """Best-effort POSIX relative path; falls back to absolute string."""
    try:
        return Path(path).resolve().relative_to(Path(base).resolve()).as_posix()
    except (ValueError, OSError):
        return str(path)


def safe_component(name: str) -> str:
    """Make a string safe to use as a single path component."""
    s = re.sub(r"[^A-Za-z0-9._+-]+", "_", str(name).strip())
    s = s.strip("._") or "unnamed"
    return s[:120]


def which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)


def read_text_safe(path: os.PathLike | str, default: Optional[str] = None, limit: Optional[int] = None) -> Optional[str]:
    """Read a text file, returning ``default`` when unreadable (never raises)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit) if limit is not None else fh.read()
    except OSError:
        return default


# ---------------------------------------------------------------------------
# Atomic writes / structured files
# ---------------------------------------------------------------------------


def _atomic_replace(tmp: Path, target: Path) -> None:
    os.replace(tmp, target)


def atomic_write_text(path: os.PathLike | str, text: str, *, mode: Optional[int] = None) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        _atomic_replace(tmp, target)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def atomic_write_bytes(path: os.PathLike | str, data: bytes, *, mode: Optional[int] = None) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        _atomic_replace(tmp, target)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def atomic_write_json(
    path: os.PathLike | str,
    obj: Any,
    *,
    indent: int = 2,
    sort_keys: bool = False,
) -> None:
    text = json.dumps(obj, indent=indent, sort_keys=sort_keys, ensure_ascii=False, default=_json_default)
    atomic_write_text(path, text + "\n")


def atomic_write_yaml(path: os.PathLike | str, obj: Any) -> None:
    text = yaml.safe_dump(obj, sort_keys=False, allow_unicode=True, default_flow_style=False, width=120)
    atomic_write_text(path, text)


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Path):
        return str(obj)
    if hasattr(obj, "isoformat"):
        try:
            return obj.isoformat()
        except Exception:  # pragma: no cover - defensive
            pass
    return str(obj)


def write_json(path: os.PathLike | str, obj: Any, *, indent: int = 2) -> None:
    """Non-atomic convenience writer (for throwaway/debug files)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(obj, indent=indent, ensure_ascii=False, default=_json_default) + "\n", encoding="utf-8")


def load_yaml_file(
    path: os.PathLike | str,
    *,
    required: bool = True,
    what: str = "YAML config",
    error_code: int | ExitCode = ExitCode.USAGE,
) -> Any:
    p = Path(path)
    if not p.exists():
        if required:
            raise PqbenchError(
                f"{what} not found: {p}",
                error_code,
                hint="check --config-dir / repository layout (config/ must contain toolchains.yaml and bench.yaml)",
            )
        return None
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise PqbenchError(f"cannot read {what} {p}: {exc}", error_code) from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PqbenchError(f"malformed {what} {p}: {exc}", error_code) from exc
    return data


def load_json_file(
    path: os.PathLike | str,
    *,
    required: bool = True,
    what: str = "JSON file",
    error_code: int | ExitCode = ExitCode.USAGE,
) -> Any:
    p = Path(path)
    if not p.exists():
        if required:
            raise PqbenchError(f"{what} not found: {p}", error_code)
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PqbenchError(f"cannot read {what} {p}: {exc}", error_code) from exc
    except json.JSONDecodeError as exc:
        raise PqbenchError(f"malformed {what} {p}: {exc}", error_code) from exc


def load_jsonl(path: os.PathLike | str) -> tuple[list[dict], list[str]]:
    """Read a JSONL file tolerantly.

    Returns ``(records, errors)`` where ``errors`` are human-readable messages
    for lines that could not be parsed (never raises for malformed lines).
    """
    records: list[dict] = []
    errors: list[str] = []
    p = Path(path)
    if not p.exists():
        return records, [f"file not found: {p}"]
    try:
        with p.open("r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append(f"{p.name}:{lineno}: {exc}")
                    continue
                if isinstance(obj, dict):
                    records.append(obj)
                else:
                    errors.append(f"{p.name}:{lineno}: expected JSON object, got {type(obj).__name__}")
    except OSError as exc:
        errors.append(f"cannot read {p}: {exc}")
    return records, errors


# ---------------------------------------------------------------------------
# Data manipulation
# ---------------------------------------------------------------------------


def deep_merge(base: Any, override: Any) -> Any:
    """Recursively merge ``override`` into ``base`` without mutating inputs.

    Dicts merge by key; lists and scalars in ``override`` replace ``base``.
    """
    if isinstance(base, dict) and isinstance(override, dict):
        out = dict(base)
        for key, val in override.items():
            if key in out:
                out[key] = deep_merge(out[key], val)
            else:
                out[key] = val
        return out
    if isinstance(override, dict):
        return dict(override)
    if isinstance(override, list):
        return list(override)
    return override


def parse_csv_list(value: Optional[str | Iterable[str]]) -> list[str]:
    """Parse a comma/semicolon separated CLI list, preserving order and deduping."""
    if value is None:
        return []
    if isinstance(value, str):
        parts = re.split(r"[,;]", value)
    else:
        parts = []
        for item in value:
            parts.extend(re.split(r"[,;]", str(item)))
    out: list[str] = []
    seen: set[str] = set()
    for part in parts:
        item = part.strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


# ---------------------------------------------------------------------------
# Subprocess helpers
# ---------------------------------------------------------------------------


def run_capture(
    cmd: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    cwd: Optional[os.PathLike | str] = None,
    timeout: Optional[float] = None,
    input_text: Optional[str] = None,
) -> dict:
    """Run a short command, capturing text output; never raises on failure.

    Returns a dict: ``{command, exit_code, timed_out, stdout, stderr,
    started_utc, finished_utc, duration_ms, error}``.  A missing executable is
    reported as ``exit_code=127`` with ``error`` set (``FileNotFoundError``).
    """
    started = utc_now()
    result: dict = {
        "command": [str(c) for c in cmd],
        "exit_code": None,
        "timed_out": False,
        "stdout": "",
        "stderr": "",
        "started_utc": iso_utc(started),
        "finished_utc": None,
        "duration_ms": None,
        "error": None,
    }
    try:
        proc = subprocess.run(
            [str(c) for c in cmd],
            input=input_text,
            capture_output=True,
            text=True,
            errors="replace",
            env=dict(env) if env is not None else None,
            cwd=str(cwd) if cwd is not None else None,
            timeout=timeout,
        )
        result["exit_code"] = proc.returncode
        result["stdout"] = proc.stdout or ""
        result["stderr"] = proc.stderr or ""
    except subprocess.TimeoutExpired as exc:
        result["timed_out"] = True
        result["exit_code"] = 124
        result["stdout"] = _to_text(exc.stdout)
        result["stderr"] = _to_text(exc.stderr)
        result["error"] = f"timeout after {timeout}s"
    except FileNotFoundError as exc:
        result["exit_code"] = 127
        result["error"] = f"executable not found: {exc}"
    except OSError as exc:
        result["exit_code"] = 126
        result["error"] = f"failed to execute: {exc}"
    finished = utc_now()
    result["finished_utc"] = iso_utc(finished)
    result["duration_ms"] = round((finished - started).total_seconds() * 1000.0, 3)
    return result


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------


class Logger:
    """Tiny stderr logger that can also mirror to a file and capture a buffer.

    Human progress always goes to stderr so that ``--json``/table output on
    stdout stays machine-readable.  Messages are timestamped in UTC.
    """

    LEVELS = {"debug": 10, "info": 20, "warning": 30, "error": 40}

    def __init__(self, *, verbose: bool = False, quiet: bool = False, json_mode: bool = False) -> None:
        self.verbose = verbose
        self.quiet = quiet
        self.json_mode = json_mode
        self.file_path: Optional[Path] = None
        self._fh = None
        self.buffer: list[str] = []
        self.warnings: list[str] = []

    def attach_file(self, path: os.PathLike | str) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._fh = target.open("a", encoding="utf-8")
            self.file_path = target
            for line in self.buffer:
                self._fh.write(line + "\n")
            self._fh.flush()
        except OSError:
            self._fh = None
            self.file_path = None

    def close(self) -> None:
        if self._fh is not None:
            try:
                self._fh.flush()
                self._fh.close()
            except OSError:
                pass
            self._fh = None

    def _emit(self, level: str, message: str) -> None:
        line = f"{iso_utc()} [{level}] {message}"
        self.buffer.append(line)
        if self._fh is not None:
            try:
                self._fh.write(line + "\n")
                self._fh.flush()
            except OSError:
                pass
        if level == "debug" and not self.verbose:
            return
        if self.quiet and level in ("info", "debug", "warning"):
            if level == "warning":
                self.warnings.append(message)
            return
        if level == "warning":
            self.warnings.append(message)
        prefix = {"debug": "debug", "info": "info", "warning": "warning", "error": "error"}.get(level, level)
        try:
            print(f"[pqbench] {prefix}: {message}", file=sys.stderr, flush=True)
        except OSError:  # pragma: no cover - closed stderr in odd harnesses
            pass

    def debug(self, message: str) -> None:
        self._emit("debug", message)

    def info(self, message: str) -> None:
        self._emit("info", message)

    def warn(self, message: str) -> None:
        self._emit("warning", message)

    warning = warn

    def error(self, message: str) -> None:
        self._emit("error", message)

    def section(self, title: str) -> None:
        self.info(f"== {title} ==")


# ---------------------------------------------------------------------------
# Table formatting
# ---------------------------------------------------------------------------


def format_table(
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
    *,
    right_align: Iterable[int] = (),
    max_width: Optional[int] = None,
) -> str:
    """Render a plain-text table. Missing values are shown as ``-``."""
    right = set(right_align)
    str_rows: list[list[str]] = []
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            if cell is None:
                s = "-"
            elif isinstance(cell, bool):
                s = "yes" if cell else "no"
            else:
                s = str(cell)
            s = s.replace("\n", " ").replace("\r", " ")
            if max_width and len(s) > max_width:
                s = s[: max_width - 1] + "…"
            cells.append(s)
        str_rows.append(cells)
    widths = [len(str(h)) for h in headers]
    for cells in str_rows:
        for i, cell in enumerate(cells):
            if i < len(widths):
                widths[i] = max(widths[i], len(cell))
    def fmt(cells: Sequence[str]) -> str:
        parts = []
        for i, h in enumerate(headers):
            cell = cells[i] if i < len(cells) else ""
            if i in right:
                parts.append(cell.rjust(widths[i]))
            else:
                parts.append(cell.ljust(widths[i]))
        return "  ".join(parts).rstrip()
    lines = [fmt([str(h) for h in headers])]
    sep = "  ".join("-" * w for w in widths)
    lines.append(sep.rstrip())
    for cells in str_rows:
        lines.append(fmt(cells))
    return "\n".join(lines)


def truncate(text: str, limit: int = 400) -> str:
    text = str(text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"
