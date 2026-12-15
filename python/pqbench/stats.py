"""Statistics, robust JSON/JSONL loading and RSS-trend helpers for pqbench.

No third-party dependencies.  Quantiles use the linear interpolation method
R type 7 (same as ``numpy.percentile(..., method="linear")`` and R's default
``quantile``)::

    h = (n - 1) * p
    q = x[floor(h)] + (h - floor(h)) * (x[floor(h) + 1] - x[floor(h)])

with ``x`` sorted ascending and ``p`` in ``[0, 1]``.  p50 is the median.
"""

from __future__ import annotations

import json
import math
import os
from typing import Any, Iterable, Mapping, Sequence

QUANTILE_METHOD = "linear_r7"


# ---------------------------------------------------------------------------
# Numeric hygiene
# ---------------------------------------------------------------------------

def is_finite_number(value: Any) -> bool:
    """True for finite int/float values; booleans and strings are rejected."""
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def _clean_values(values: Iterable[Any]) -> list[float]:
    cleaned: list[float] = []
    for value in values:
        if is_finite_number(value):
            cleaned.append(value)
    return cleaned


# ---------------------------------------------------------------------------
# R7 quantiles and summaries
# ---------------------------------------------------------------------------

def quantile_r7(values: Sequence[Any], p: float) -> float | None:
    """Linear-interpolation R7 quantile of ``values`` at fraction ``p``.

    ``p`` is a fraction in ``[0, 1]`` (e.g. 0.5 for the median, 0.95 for p95).
    Non-numeric / non-finite entries are ignored.  Returns ``None`` when no
    numeric values remain.
    """
    if not is_finite_number(p) or p < 0.0 or p > 1.0:
        raise ValueError(f"p must be a fraction in [0, 1], got {p!r}")
    xs = sorted(_clean_values(values))
    n = len(xs)
    if n == 0:
        return None
    if n == 1:
        return float(xs[0])
    h = (n - 1) * float(p)
    lo = int(math.floor(h))
    hi = min(lo + 1, n - 1)
    frac = h - lo
    if frac == 0.0:
        return float(xs[lo])
    return float(xs[lo] + frac * (xs[hi] - xs[lo]))


#: Aliases kept for callers/tests that use alternative names.
quantile_linear_r7 = quantile_r7
r7_quantile = quantile_r7


def quantile_r7_percent(values: Sequence[Any], q: float) -> float | None:
    """R7 quantile where ``q`` is expressed in percent (0..100)."""
    return quantile_r7(values, float(q) / 100.0)


def median(values: Sequence[Any]) -> float | None:
    return quantile_r7(values, 0.5)


def compute_stats(values: Iterable[Any]) -> dict[str, Any]:
    """Raw (unit-less) summary statistics for an iterable of numbers.

    Returns ``{"n", "median", "p95", "p99", "min", "max", "mean"}``; for an
    empty/invalid input ``n`` is 0 and every statistic is ``None``.
    """
    xs = _clean_values(values)
    n = len(xs)
    if n == 0:
        return {"n": 0, "median": None, "p95": None, "p99": None, "min": None, "max": None, "mean": None}
    ordered = sorted(xs)
    return {
        "n": n,
        "median": quantile_r7(ordered, 0.5),
        "p95": quantile_r7(ordered, 0.95),
        "p99": quantile_r7(ordered, 0.99),
        "min": ordered[0],
        "max": ordered[-1],
        "mean": float(sum(ordered)) / n,
    }


def summarize(values: Iterable[Any], unit: str = "ns", suffix: str | None = None) -> dict[str, Any]:
    """Summary statistics with the unit-suffixed key names used in summary.json.

    ``summarize(values, unit="ns")`` -> ``{n, median_ns, p95_ns, p99_ns, min_ns,
    max_ns, mean_ns, unit}``.  ``n == 0`` yields null statistics (never 0).
    """
    if suffix is None:
        suffix = unit
    stats = compute_stats(values)
    out: dict[str, Any] = {"n": stats["n"]}
    for key in ("median", "p95", "p99", "min", "max", "mean"):
        out[f"{key}_{suffix}"] = stats[key]
    out["unit"] = unit
    return out


def summarize_ns(values: Iterable[Any]) -> dict[str, Any]:
    """Timing summary in nanoseconds (``median_ns``, ``p95_ns``, ...)."""
    return summarize(values, unit="ns", suffix="ns")


def summarize_bytes(values: Iterable[Any]) -> dict[str, Any]:
    """Memory summary in bytes (``median_bytes``, ``p95_bytes``, ...)."""
    return summarize(values, unit="bytes", suffix="bytes")


def mean(values: Iterable[Any]) -> float | None:
    xs = _clean_values(values)
    if not xs:
        return None
    return float(sum(xs)) / len(xs)


# ---------------------------------------------------------------------------
# Ratios / slowdown primitives
# ---------------------------------------------------------------------------

def safe_ratio(numerator: Any, denominator: Any) -> float | None:
    """``numerator / denominator`` or ``None`` when either is missing/zero."""
    if not is_finite_number(numerator) or not is_finite_number(denominator):
        return None
    if float(denominator) == 0.0:
        return None
    return float(numerator) / float(denominator)


def safe_delta_ratio(numerator: Any, denominator: Any) -> float | None:
    """``(numerator - denominator) / denominator`` or ``None`` when invalid."""
    if not is_finite_number(numerator) or not is_finite_number(denominator):
        return None
    if float(denominator) == 0.0:
        return None
    return (float(numerator) - float(denominator)) / float(denominator)


# ---------------------------------------------------------------------------
# RSS trend (long-run trace)
# ---------------------------------------------------------------------------

def rss_trend(points: Iterable[Any]) -> dict[str, Any]:
    """Summarize an RSS trace.

    ``points`` may be ``(index, rss_kib)`` tuples or mappings with ``index`` /
    ``connection_index`` / ``sample_index`` and ``rss_kib`` keys.  Returns
    first/last/min/max/delta/retained and an ordinary least-squares slope in
    KiB per index step (``None`` when fewer than two usable points or when all
    indices are identical).
    """
    parsed: list[tuple[float, float]] = []
    for point in points:
        if isinstance(point, Mapping):
            index = point.get("connection_index")
            if index is None:
                index = point.get("sample_index")
            if index is None:
                index = point.get("index")
            rss = point.get("rss_kib")
        else:
            try:
                index, rss = point  # type: ignore[misc]
            except (TypeError, ValueError):
                continue
        if not is_finite_number(index) or not is_finite_number(rss):
            continue
        parsed.append((float(index), float(rss)))
    parsed.sort(key=lambda item: item[0])
    n = len(parsed)
    if n == 0:
        return {
            "n": 0,
            "first_kib": None,
            "last_kib": None,
            "min_kib": None,
            "max_kib": None,
            "delta_kib": None,
            "retained_kib": None,
            "retained_percent": None,
            "slope_kib_per_connection": None,
            "first_index": None,
            "last_index": None,
        }
    xs = [item[0] for item in parsed]
    ys = [item[1] for item in parsed]
    first, last = ys[0], ys[-1]
    delta = last - first
    retained_percent = (delta / first * 100.0) if first > 0 else None
    slope: float | None = None
    if n >= 2:
        x_mean = sum(xs) / n
        y_mean = sum(ys) / n
        sxx = sum((x - x_mean) ** 2 for x in xs)
        if sxx > 0.0:
            sxy = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
            slope = sxy / sxx
    return {
        "n": n,
        "first_kib": first,
        "last_kib": last,
        "min_kib": min(ys),
        "max_kib": max(ys),
        "delta_kib": delta,
        "retained_kib": delta,
        "retained_percent": retained_percent,
        "slope_kib_per_connection": slope,
        "first_index": int(xs[0]) if float(xs[0]).is_integer() else xs[0],
        "last_index": int(xs[-1]) if float(xs[-1]).is_integer() else xs[-1],
    }


# ---------------------------------------------------------------------------
# Robust JSON / JSONL loading
# ---------------------------------------------------------------------------

def read_json(path: os.PathLike | str) -> tuple[Any | None, str | None]:
    """Read a JSON file; returns ``(object, None)`` or ``(None, error)``.

    Never raises for missing/unreadable/malformed files.
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            return json.load(handle), None
    except FileNotFoundError:
        return None, f"file not found: {path}"
    except IsADirectoryError:
        return None, f"not a file: {path}"
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON in {path}: {exc}"
    except OSError as exc:
        return None, f"cannot read {path}: {exc}"
    except UnicodeDecodeError as exc:
        return None, f"invalid UTF-8 in {path}: {exc}"


def read_jsonl(path: os.PathLike | str) -> tuple[list[dict], list[str]]:
    """Read a JSONL file robustly.

    Returns ``(records, issues)`` where ``issues`` is a list of human-readable
    strings for missing files, malformed lines or non-object records.  Blank
    lines are ignored; valid object records are returned in file order.  This
    function never raises for missing/unreadable/malformed input.
    """
    records: list[dict] = []
    issues: list[str] = []
    try:
        handle = open(path, "r", encoding="utf-8-sig")
    except FileNotFoundError:
        return [], [f"file not found: {path}"]
    except IsADirectoryError:
        return [], [f"not a file: {path}"]
    except OSError as exc:
        return [], [f"cannot read {path}: {exc}"]
    with handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                issues.append(f"line {line_number}: invalid JSON ({exc.msg})")
                continue
            if not isinstance(record, dict):
                issues.append(f"line {line_number}: record is not a JSON object")
                continue
            records.append(record)
    return records, issues


# ---------------------------------------------------------------------------
# Small aggregation helpers
# ---------------------------------------------------------------------------

def group_by(items: Iterable[Any], key: Any) -> dict[Any, list[Any]]:
    """Group items by ``key(item)`` preserving first-seen key order."""
    groups: dict[Any, list[Any]] = {}
    for item in items:
        groups.setdefault(key(item), []).append(item)
    return groups


def median_of_fields(records: Iterable[Mapping[str, Any]], field: str) -> float | None:
    """Median of ``record[field]`` across records (numeric values only)."""
    return median([record.get(field) for record in records])


__all__ = [
    "QUANTILE_METHOD",
    "is_finite_number",
    "quantile_r7",
    "quantile_linear_r7",
    "r7_quantile",
    "quantile_r7_percent",
    "median",
    "compute_stats",
    "summarize",
    "summarize_ns",
    "summarize_bytes",
    "mean",
    "safe_ratio",
    "safe_delta_ratio",
    "rss_trend",
    "read_json",
    "read_jsonl",
    "group_by",
    "median_of_fields",
]
