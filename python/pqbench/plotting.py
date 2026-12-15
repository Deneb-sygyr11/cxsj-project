"""Matplotlib figures for pqbench run reports (optional, graceful skip).

``make_figures(summary, run_dir, figures_dir, config=None) -> list[dict]``
draws figures strictly from one run's summary (never merging profiles or data
classes), labels the data class on every figure, and saves PNG files into
``run_dir/figures``.  If matplotlib is unavailable or a figure has no plottable
data, the function skips it gracefully and returns structured status entries;
it never raises for missing data.

Figure kinds
------------
``kem_timing``       KEM per-operation median duration (ns, log scale)
``kem_memory``       KEM static sizes vs heap-probe peak delta vs process RSS delta (separate panels)
``tls_timing``       TLS client median/p95 and server median per group for one scenario
``tls_slowdowns``    TLS slowdown ratios vs baseline per group for one scenario
``tls_memory``       TLS process RSS peak and per-handshake heap peak delta per group
``tls_rss_trend``    Long-run per-handshake RSS trace (server/client)
"""

from __future__ import annotations

import pathlib
import re
from typing import Any, Callable, Mapping, Sequence

_KEM_OPS = ("keygen", "encaps", "decaps")
_COLORS = ("#4c72b0", "#dd8452", "#55a868", "#c44e52", "#8172b3", "#937860", "#da8bc3", "#8c8c8c", "#ccb974", "#64b5cd")
_BASELINE_COLOR = "#c44e52"
_SERIES_COLORS = {
    "keygen": "#4c72b0",
    "encaps": "#dd8452",
    "decaps": "#55a868",
    "client": "#4c72b0",
    "server": "#dd8452",
    "median": "#4c72b0",
    "p95": "#dd8452",
    "S_cpu_client": "#4c72b0",
    "S_cpu_server": "#dd8452",
    "S_bytes": "#55a868",
    "S_mem_peak_rss": "#4c72b0",
    "S_mem_heap": "#dd8452",
    "public_key": "#4c72b0",
    "secret_key": "#dd8452",
    "ciphertext": "#55a868",
}


# ===========================================================================
# Import / labels / generic helpers
# ===========================================================================

def _import_matplotlib():
    try:
        import matplotlib  # type: ignore

        matplotlib.use("Agg", force=True)
        import matplotlib.pyplot as plt  # type: ignore

        return plt, None
    except Exception as exc:  # pragma: no cover - depends on env
        return None, f"{type(exc).__name__}: {exc}"


def _is_num(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return value == value and value not in (float("inf"), float("-inf"))
    return False


def _sanitize(name: Any) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name)).strip("_") or "x"


def _rel(path: pathlib.Path, run_dir: pathlib.Path) -> str:
    try:
        return path.resolve().relative_to(run_dir.resolve()).as_posix()
    except (ValueError, OSError):
        return path.as_posix()


def data_label(summary: Mapping[str, Any]) -> str:
    """Data-class label drawn on every figure."""
    run_id = summary.get("run_id") or "unknown"
    profile = summary.get("profile") or "unknown"
    data_class = summary.get("data_class") or "unknown"
    if summary.get("formal_data") is True and data_class == "formal":
        return f"FORMAL DATA | run {run_id} | profile {profile}"
    if data_class == "development-validation":
        env = summary.get("environment_class") or "unknown"
        return f"DEVELOPMENT-VALIDATION DATA - NOT FORMAL | env {env} | run {run_id} | profile {profile}"
    return f"DATA CLASS UNKNOWN - NON-FORMAL | run {run_id} | profile {profile}"


def _style_axis(ax: Any, *, ylabel: str, title: str) -> None:
    ax.set_ylabel(ylabel, fontsize=9)
    ax.set_title(title, fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", labelsize=8)


def _xticks(ax: Any, labels: Sequence[str], *, rotate: float = 60.0, fontsize: float = 8.0) -> None:
    total = len(labels)
    if total > 30:
        fontsize = 6.0
    elif total > 18:
        fontsize = 7.0
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(list(labels), rotation=rotate, ha="right", fontsize=fontsize)


def _log_ok(values: Sequence[Any]) -> bool:
    numeric = [v for v in values if _is_num(v)]
    return bool(numeric) and all(float(v) > 0.0 for v in numeric)


def _set_scale(ax: Any, values: Sequence[Any]) -> bool:
    if _log_ok(values):
        ax.set_yscale("log")
        return True
    return False


def _width_for(n: int, minimum: float = 10.0, maximum: float = 30.0) -> float:
    return max(minimum, min(maximum, 0.45 * n + 4.0))


def _base_label(group: str, baseline_group: str) -> str:
    return f"{group} (baseline)" if group == baseline_group else group


def _h_bars(
    ax: Any,
    categories: Sequence[str],
    series: Sequence[tuple[str, Sequence[Any], str]],
    *,
    xlabel: str,
    title: str,
    fmt: Any = None,
    baseline_line: float | None = None,
    show_labels: bool = True,
) -> None:
    """Horizontal grouped bars (used for large group/algorithm counts)."""
    n = len(categories)
    m = max(1, len(series))
    all_values = [value for _label, values, _color in series for value in values if _is_num(value)]
    use_log = baseline_line is None and _log_ok(all_values)
    height = 0.8 / m
    for index, (label, values, color) in enumerate(series):
        ys: list[float] = []
        xs: list[float] = []
        for position, value in enumerate(values):
            if not _is_num(value):
                continue
            if use_log and value <= 0:
                continue
            ys.append(position + (index - (m - 1) / 2.0) * height)
            xs.append(float(value))
        if ys:
            bars = ax.barh(ys, xs, height=height, label=label, color=color)
            if fmt is not None and n <= 45:
                try:
                    ax.bar_label(bars, fmt=fmt, fontsize=6, padding=2)
                except Exception:
                    pass
    ax.set_yticks(list(range(n)))
    if show_labels:
        ax.set_yticklabels(list(categories), fontsize=7 if n > 25 else 8)
    else:
        ax.tick_params(axis="y", labelleft=False)
    ax.invert_yaxis()
    if use_log:
        ax.set_xscale("log")
    if baseline_line is not None:
        ax.axvline(baseline_line, color="#333333", linestyle="--", linewidth=0.9, label=f"baseline = {baseline_line:g}")
    ax.set_xlabel(xlabel + (", log scale" if use_log else ""), fontsize=9)
    ax.set_title(title, fontsize=10)
    ax.grid(axis="x", alpha=0.3)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", labelsize=8)
    if m > 1 or baseline_line is not None:
        ax.legend(fontsize=7.5, frameon=False, ncol=min(4, m + (1 if baseline_line is not None else 0)), loc="lower right")


# ===========================================================================
# Figure builders: each returns ``(fig, title)`` or ``("skip", reason)``.
# ===========================================================================

def _fig_kem_timing(plt: Any, summary: Mapping[str, Any]) -> tuple[Any, str] | tuple[str, str]:
    algos = (summary.get("kem") or {}).get("algorithms") or {}
    rows: list[tuple[str, Mapping[str, Any]]] = []
    for alg, info in algos.items():
        ops = info.get("operations") or {}
        if any(isinstance(ops.get(op), Mapping) and ops[op].get("n") for op in _KEM_OPS):
            rows.append((alg, info))
    if not rows:
        return "skip", "no valid KEM timing data"
    ops = [op for op in _KEM_OPS if any(isinstance((info.get("operations") or {}).get(op), Mapping) and (info.get("operations") or {})[op].get("n") for _alg, info in rows)]
    all_values: list[Any] = []
    for alg, info in rows:
        for op in ops:
            stats = (info.get("operations") or {}).get(op)
            if isinstance(stats, Mapping):
                all_values.extend([stats.get("median_ns"), stats.get("p95_ns"), stats.get("p99_ns")])
    if not all_values:
        return "skip", "no valid KEM timing samples"
    if len(rows) > 18:
        labels = [alg for alg, _info in rows]
        series: list[tuple[str, list[Any], str]] = []
        for op_index, op in enumerate(ops):
            values: list[Any] = []
            for _alg, info in rows:
                stats = (info.get("operations") or {}).get(op)
                values.append(stats.get("median_ns") if isinstance(stats, Mapping) and stats.get("n") else None)
            series.append((op, values, _SERIES_COLORS.get(op, _COLORS[op_index % len(_COLORS)])))
        fig, ax = plt.subplots(figsize=(12, max(6.5, 0.26 * len(rows) + 2.0)))
        _h_bars(
            ax,
            labels,
            series,
            xlabel="median duration (ns)",
            title="KEM per-operation timing (median duration; bars per operation)",
            fmt=lambda value: f"{value:,.0f}",
        )
        return fig, "KEM per-operation median timing (ns, horizontal layout)"
    fig, ax = plt.subplots(figsize=(_width_for(len(rows)), 6.4))
    width = 0.8 / max(1, len(ops))
    base_x = list(range(len(rows)))
    for index, op in enumerate(ops):
        xs: list[float] = []
        ys: list[float] = []
        for position, (alg, info) in enumerate(rows):
            stats = (info.get("operations") or {}).get(op)
            value = stats.get("median_ns") if isinstance(stats, Mapping) else None
            if _is_num(value) and value > 0:
                xs.append(position + (index - (len(ops) - 1) / 2.0) * width)
                ys.append(float(value))
        if xs:
            ax.bar(xs, ys, width=width, label=op, color=_SERIES_COLORS.get(op, _COLORS[index % len(_COLORS)]))
    use_log = _set_scale(ax, all_values)
    _xticks(ax, [alg for alg, _info in rows], rotate=60)
    _style_axis(
        ax,
        ylabel="median duration (ns, log scale)" if use_log else "median duration (ns)",
        title="KEM per-operation timing (median duration; bars per operation)",
    )
    ax.legend(title="operation", fontsize=8, title_fontsize=8, frameon=False, ncol=min(3, len(ops)))
    return fig, f"KEM per-operation median timing (ns{' log scale' if use_log else ''})"


def _fig_kem_memory(plt: Any, summary: Mapping[str, Any]) -> tuple[Any, str] | tuple[str, str]:
    algos = (summary.get("kem") or {}).get("algorithms") or {}
    static_rows: list[tuple[str, Mapping[str, Any]]] = []
    heap_rows: list[tuple[str, Mapping[str, Any]]] = []
    rss_rows: list[tuple[str, Mapping[str, Any]]] = []
    for alg, info in algos.items():
        sizes = info.get("sizes") if isinstance(info.get("sizes"), Mapping) else {}
        if any(_is_num(sizes.get(k)) for k in ("public_key_bytes", "secret_key_bytes", "ciphertext_bytes")):
            static_rows.append((alg, info))
        ops = (info.get("memory") or {}).get("operations") or {}
        if any(isinstance(ops.get(op), Mapping) and ops[op].get("n") and _is_num(ops[op].get("heap_peak_delta_bytes")) for op in _KEM_OPS):
            heap_rows.append((alg, info))
        proc = (info.get("memory") or {}).get("process")
        if isinstance(proc, Mapping) and proc.get("valid") is True and _is_num(proc.get("rss_delta_peak_kib")):
            rss_rows.append((alg, info))
    if not (static_rows or heap_rows or rss_rows):
        return "skip", "no KEM memory data (sizes, heap probe or process RSS)"

    panels = []
    if static_rows:
        panels.append("static")
    if heap_rows:
        panels.append("heap")
    if rss_rows:
        panels.append("rss")
    max_n = max(len(static_rows), len(heap_rows), len(rss_rows))
    if max_n > 18:
        fig, axes = plt.subplots(
            1,
            len(panels),
            figsize=(6.2 * len(panels), max(6.5, 0.26 * max_n + 2.2)),
            squeeze=False,
        )
        for panel_index, panel in enumerate(panels):
            ax = axes[0][panel_index]
            if panel == "static":
                labels = [alg for alg, _info in static_rows]
                series = []
                for key, label, color in (
                    ("public_key_bytes", "public key", _SERIES_COLORS["public_key"]),
                    ("secret_key_bytes", "secret key", _SERIES_COLORS["secret_key"]),
                    ("ciphertext_bytes", "ciphertext", _SERIES_COLORS["ciphertext"]),
                ):
                    series.append((label, [(info.get("sizes") or {}).get(key) for _alg, info in static_rows], color))
                _h_bars(
                    ax,
                    labels,
                    series,
                    xlabel="bytes",
                    title="Static sizes (bytes) - constants, NOT runtime memory",
                    fmt=lambda value: f"{value:,.0f}",
                )
            elif panel == "heap":
                ops = [
                    op
                    for op in _KEM_OPS
                    if any(
                        isinstance(((info.get("memory") or {}).get("operations") or {}).get(op), Mapping)
                        and ((info.get("memory") or {}).get("operations") or {})[op].get("n")
                        for _alg, info in heap_rows
                    )
                ]
                labels = [alg for alg, _info in heap_rows]
                series = []
                for op_index, op in enumerate(ops):
                    values = []
                    for _alg, info in heap_rows:
                        entry = ((info.get("memory") or {}).get("operations") or {}).get(op)
                        values.append(entry.get("heap_peak_delta_bytes") if isinstance(entry, Mapping) and entry.get("n") else None)
                    series.append((op, values, _SERIES_COLORS.get(op, _COLORS[op_index % len(_COLORS)])))
                _h_bars(
                    ax,
                    labels,
                    series,
                    xlabel="heap peak delta (bytes)",
                    title="Heap probe peak delta per operation (malloc-family, LD_PRELOAD; timing_instrumented)",
                    fmt=lambda value: f"{value:,.0f}",
                )
            else:
                labels = [alg for alg, _info in rss_rows]
                values = [((info.get("memory") or {}).get("process") or {}).get("rss_delta_peak_kib") for _alg, info in rss_rows]
                _h_bars(
                    ax,
                    labels,
                    [("RSS delta peak", values, "#4c72b0")],
                    xlabel="RSS delta peak (KiB)",
                    title="Process peak minus baseline (whole process, includes libs; NOT heap/static size)",
                    fmt=lambda value: f"{value:,.0f}",
                )
        return fig, "KEM memory views (static sizes / heap probe / process RSS kept separate; horizontal layout)"
    fig, axes = plt.subplots(len(panels), 1, figsize=(_width_for(max_n), 4.0 * len(panels) + 1.4), squeeze=False)
    for panel_index, panel in enumerate(panels):
        ax = axes[panel_index][0]
        if panel == "static":
            series = (
                ("public_key_bytes", "public key", _SERIES_COLORS["public_key"]),
                ("secret_key_bytes", "secret key", _SERIES_COLORS["secret_key"]),
                ("ciphertext_bytes", "ciphertext", _SERIES_COLORS["ciphertext"]),
            )
            width = 0.8 / len(series)
            all_values: list[Any] = []
            for series_index, (key, label, color) in enumerate(series):
                xs: list[float] = []
                ys: list[float] = []
                for position, (alg, info) in enumerate(static_rows):
                    value = (info.get("sizes") or {}).get(key)
                    if _is_num(value) and value > 0:
                        xs.append(position + (series_index - (len(series) - 1) / 2.0) * width)
                        ys.append(float(value))
                        all_values.append(float(value))
                if xs:
                    ax.bar(xs, ys, width=width, label=label, color=color)
            use_log = _set_scale(ax, all_values)
            _xticks(ax, [alg for alg, _info in static_rows])
            _style_axis(
                ax,
                ylabel="bytes (log scale)" if use_log else "bytes",
                title="Static algorithm sizes (bytes) - key/ciphertext constants, NOT runtime memory",
            )
            ax.legend(fontsize=8, frameon=False, ncol=3)
        elif panel == "heap":
            ops = [op for op in _KEM_OPS if any(isinstance(((info.get("memory") or {}).get("operations") or {}).get(op), Mapping) and ((info.get("memory") or {}).get("operations") or {})[op].get("n") for _alg, info in heap_rows)]
            width = 0.8 / max(1, len(ops))
            all_values = []
            for op_index, op in enumerate(ops):
                xs = []
                ys = []
                for position, (alg, info) in enumerate(heap_rows):
                    entry = ((info.get("memory") or {}).get("operations") or {}).get(op)
                    value = entry.get("heap_peak_delta_bytes") if isinstance(entry, Mapping) else None
                    if _is_num(value) and value > 0:
                        xs.append(position + (op_index - (len(ops) - 1) / 2.0) * width)
                        ys.append(float(value))
                        all_values.append(float(value))
                if xs:
                    ax.bar(xs, ys, width=width, label=op, color=_SERIES_COLORS.get(op, _COLORS[op_index % len(_COLORS)]))
            use_log = _set_scale(ax, all_values)
            _xticks(ax, [alg for alg, _info in heap_rows])
            _style_axis(
                ax,
                ylabel="heap peak delta (bytes, log scale)" if use_log else "heap peak delta (bytes)",
                title="Heap probe: per-operation heap peak delta (malloc-family, LD_PRELOAD; timing_instrumented)",
            )
            ax.legend(title="operation", fontsize=8, title_fontsize=8, frameon=False, ncol=min(3, len(ops)))
        else:
            labels = [alg for alg, _info in rss_rows]
            values = [float((info.get("memory") or {}).get("process", {}).get("rss_delta_peak_kib")) for alg, info in rss_rows]
            ax.bar(range(len(labels)), values, color="#4c72b0")
            _xticks(ax, labels)
            _style_axis(
                ax,
                ylabel="RSS delta peak (KiB)",
                title="Process RSS: peak minus baseline in single-algorithm processes (whole process, includes libs; NOT heap/static size)",
            )
    return fig, "KEM memory views (static sizes / heap probe / process RSS kept separate)"


def _tls_scenario_order(summary: Mapping[str, Any]) -> list[str]:
    tls = summary.get("tls") or {}
    order = tls.get("scenario_order")
    if isinstance(order, list) and order:
        return [str(s) for s in order]
    return []


def _fig_tls_timing(plt: Any, summary: Mapping[str, Any], sid: str) -> tuple[Any, str] | tuple[str, str]:
    tls = summary.get("tls") or {}
    groups = tls.get("groups") or {}
    baseline_group = tls.get("baseline_group") or "x25519"
    rows: list[tuple[str, Mapping[str, Any]]] = []
    for group, ginfo in groups.items():
        sc = (ginfo.get("scenarios") or {}).get(sid)
        if not isinstance(sc, Mapping) or sc.get("status") not in ("ok", "large_message"):
            continue
        client = sc.get("client") if isinstance(sc.get("client"), Mapping) else None
        if not client or not client.get("n") or not _is_num(client.get("median_ns")):
            continue
        rows.append((group, sc))
    if not rows:
        return "skip", f"no valid measured handshakes for scenario {sid}"
    lm_count = sum(1 for _group, sc in rows if sc.get("status") == "large_message")
    labels = [
        _base_label(group, baseline_group) + (" *" if sc.get("status") == "large_message" else "")
        for group, sc in rows
    ]
    width = 0.8 / 3.0

    def series_values(getter: Callable[[Mapping[str, Any]], Any]) -> list[float | None]:
        return [getter(sc) if _is_num(getter(sc)) else None for _group, sc in rows]

    client_med = series_values(lambda sc: (sc.get("client") or {}).get("median_ns"))
    client_p95 = series_values(lambda sc: (sc.get("client") or {}).get("p95_ns"))
    server_med = series_values(lambda sc: (sc.get("server") or {}).get("median_ns"))
    all_values = [v for values in (client_med, client_p95, server_med) for v in values if v is not None]
    if not all_values:
        return "skip", f"no timing values for scenario {sid}"
    if len(rows) > 18:
        fig, ax = plt.subplots(figsize=(12, max(6.5, 0.27 * len(rows) + 2.0)))
        _h_bars(
            ax,
            labels,
            [
                ("client median", client_med, _SERIES_COLORS["median"]),
                ("client p95", client_p95, _SERIES_COLORS["p95"]),
                ("server median", server_med, _COLORS[2]),
            ],
            xlabel="duration (ns)",
            title=f"TLS handshake duration - {sid} (client median/p95 and server median; valid measured pairs only"
            + (f"; * = {lm_count} large_message/extra-RTT group(s), timings shown, no finite slowdown" if lm_count else "")
            + ")",
            fmt=lambda value: f"{value:,.0f}",
        )
        return fig, f"TLS handshake timing - {sid} (ns, horizontal layout)"
    fig, ax = plt.subplots(figsize=(_width_for(len(rows)), 6.4))
    series = (
        ("client median", client_med, _SERIES_COLORS["median"]),
        ("client p95", client_p95, _SERIES_COLORS["p95"]),
        ("server median", server_med, _COLORS[2]),
    )
    for index, (label, values, color) in enumerate(series):
        xs = [position + (index - 1) * width for position, value in enumerate(values) if value is not None and value > 0]
        ys = [float(value) for value in values if value is not None and value > 0]
        if xs:
            ax.bar(xs, ys, width=width, label=label, color=color)
    use_log = _set_scale(ax, all_values)
    _xticks(ax, labels, rotate=60)
    _style_axis(
        ax,
        ylabel="duration (ns, log scale)" if use_log else "duration (ns)",
        title=f"TLS handshake duration - {sid} (client median/p95 and server median; valid measured pairs only"
        + (f"; * = {lm_count} large_message/extra-RTT group(s), timings shown, no finite slowdown" if lm_count else "")
        + ")",
    )
    if lm_count:
        ax.text(
            0.99,
            0.01,
            f"* large_message/extra RTT ({lm_count} group(s)): handshake completed; timings shown, no finite slowdown",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7,
            color="#8b0000",
        )
    ax.legend(fontsize=8, frameon=False, ncol=3)
    return fig, f"TLS handshake timing - {sid} (ns{' log scale' if use_log else ''})"


def _fig_tls_slowdowns(plt: Any, summary: Mapping[str, Any], sid: str) -> tuple[Any, str] | tuple[str, str]:
    tls = summary.get("tls") or {}
    groups = tls.get("groups") or {}
    baseline_group = tls.get("baseline_group") or "x25519"
    lm_count = sum(
        1
        for _group, ginfo in groups.items()
        if (((ginfo.get("scenarios") or {}).get(sid) or {}).get("status") == "large_message")
    )
    lm_note = f"; {lm_count} large_message group(s) excluded (no finite S_*)" if lm_count else ""
    rows: list[tuple[str, Mapping[str, Any]]] = []
    for group, ginfo in groups.items():
        sl = (ginfo.get("slowdowns") or {}).get(sid)
        if not isinstance(sl, Mapping):
            continue
        if any(_is_num(sl.get(key)) for key in ("S_time", "S_cpu_client", "S_cpu_server", "S_bytes", "S_mem_peak_rss", "S_mem_heap")):
            rows.append((group, sl))
    if not rows:
        return "skip", f"no computed slowdowns for scenario {sid}"
    labels = [_base_label(group, baseline_group) for group, _sl in rows]

    def panel_specs() -> list[tuple[str, str, list[tuple[str, str, Any]]]]:
        specs: list[tuple[str, str, list[tuple[str, str, Any]]]] = []
        # Panel 1: S_time (and delta on secondary axis is omitted for clarity).
        specs.append(("S_time", "S_time = median(T_group) / median(T_baseline)", [("S_time", "S_time", _BASELINE_COLOR)]))
        cpu_bytes = [
            ("S_cpu_client", "S_cpu_client", _SERIES_COLORS["S_cpu_client"]),
            ("S_cpu_server", "S_cpu_server", _SERIES_COLORS["S_cpu_server"]),
            ("S_bytes", "S_bytes", _SERIES_COLORS["S_bytes"]),
        ]
        if any(_is_num(sl.get(key)) for _group, sl in rows for key, _label, _color in cpu_bytes):
            specs.append(("cpu_bytes", "CPU and handshake-bytes ratios", cpu_bytes))
        mem = [
            ("S_mem_peak_rss", "S_mem_peak_rss (server)", _SERIES_COLORS["S_mem_peak_rss"]),
            ("S_mem_heap", "S_mem_heap (server)", _SERIES_COLORS["S_mem_heap"]),
        ]
        if any(_is_num(sl.get(key)) for _group, sl in rows for key, _label, _color in mem):
            specs.append(("mem", "Memory ratios (server-side RSS peak / per-handshake heap peak delta)", mem))
        return specs

    specs = panel_specs()
    if len(rows) > 18:
        fig, axes = plt.subplots(
            1,
            len(specs),
            figsize=(5.4 * len(specs), max(6.5, 0.26 * len(rows) + 2.2)),
            sharey=True,
            squeeze=False,
        )
        for panel_index, (panel_key, title, series) in enumerate(specs):
            ax = axes[0][panel_index]
            bar_series: list[tuple[str, list[Any], str]] = []
            for key, label, color in series:
                values = [sl.get(key) if _is_num(sl.get(key)) else None for _group, sl in rows]
                bar_series.append((label, values, color))
            _h_bars(
                ax,
                labels,
                bar_series,
                xlabel="ratio vs baseline",
                title=title,
                fmt="%.2f",
                baseline_line=1.0,
                show_labels=(panel_index == 0),
            )
        return fig, f"TLS slowdowns - {sid} (ratios to baseline {baseline_group}; null = not computed{lm_note}; horizontal layout)"
    fig, axes = plt.subplots(len(specs), 1, figsize=(_width_for(len(rows)), 4.3 * len(specs) + 1.4), squeeze=False)
    for panel_index, (panel_key, title, series) in enumerate(specs):
        ax = axes[panel_index][0]
        width = 0.8 / len(series)
        for series_index, (key, label, color) in enumerate(series):
            xs = []
            ys = []
            for position, (_group, sl) in enumerate(rows):
                value = sl.get(key)
                if _is_num(value):
                    xs.append(position + (series_index - (len(series) - 1) / 2.0) * width)
                    ys.append(float(value))
            if xs:
                bars = ax.bar(xs, ys, width=width, label=label, color=color)
                if panel_key == "S_time" and len(rows) <= 30:
                    ax.bar_label(bars, fmt="%.2f", fontsize=7, padding=2)
        ax.axhline(1.0, color="#333333", linestyle="--", linewidth=0.9, label="baseline = 1.0")
        _xticks(ax, labels, rotate=60)
        _style_axis(ax, ylabel="ratio vs baseline", title=title)
        if panel_index == 0 or len(series) > 1:
            ax.legend(fontsize=8, frameon=False, ncol=min(4, len(series) + 1))
    return fig, f"TLS slowdowns - {sid} (ratios to baseline {baseline_group}; null = not computed{lm_note})"


def _fig_tls_memory(plt: Any, summary: Mapping[str, Any]) -> tuple[Any, str] | tuple[str, str]:
    memory_tls = (summary.get("memory") or {}).get("tls") or {}
    rss_rows: list[tuple[str, Mapping[str, Any]]] = []
    heap_rows: list[tuple[str, Mapping[str, Any]]] = []
    for group, entry in memory_tls.items():
        if not isinstance(entry, Mapping):
            continue
        server = entry.get("server") if isinstance(entry.get("server"), Mapping) else None
        client = entry.get("client") if isinstance(entry.get("client"), Mapping) else None
        if (server and server.get("valid") is True and _is_num(server.get("rss_peak_kib"))) or (
            client and client.get("valid") is True and _is_num(client.get("rss_peak_kib"))
        ):
            rss_rows.append((group, entry))
        single = entry.get("single_handshake") if isinstance(entry.get("single_handshake"), Mapping) else None
        if isinstance(single, Mapping):
            server_heap = single.get("server") if isinstance(single.get("server"), Mapping) else None
            client_heap = single.get("client") if isinstance(single.get("client"), Mapping) else None
            if (server_heap and _is_num(server_heap.get("heap_peak_delta_bytes"))) or (
                client_heap and _is_num(client_heap.get("heap_peak_delta_bytes"))
            ):
                heap_rows.append((group, entry))
    if not (rss_rows or heap_rows):
        return "skip", "no TLS process RSS or heap-probe data"

    panels = []
    if rss_rows:
        panels.append("rss")
    if heap_rows:
        panels.append("heap")
    if max(len(rss_rows), len(heap_rows)) > 18:
        fig, axes = plt.subplots(
            1,
            len(panels),
            figsize=(6.5 * len(panels), max(6.5, 0.26 * max(len(rss_rows), len(heap_rows)) + 2.2)),
            squeeze=False,
        )
        for panel_index, panel in enumerate(panels):
            ax = axes[0][panel_index]
            if panel == "rss":
                labels = [group for group, _entry in rss_rows]
                series = []
                for role in ("server", "client"):
                    values = []
                    for _group, entry in rss_rows:
                        rss = entry.get(role) if isinstance(entry.get(role), Mapping) else None
                        values.append(rss.get("rss_peak_kib") if rss and rss.get("valid") is True else None)
                    series.append((role, values, _SERIES_COLORS[role]))
                _h_bars(
                    ax,
                    labels,
                    series,
                    xlabel="RSS peak (KiB)",
                    title="Process RSS peak (whole process; heap_probe process preferred, else timing process)",
                    fmt=lambda value: f"{value:,.0f}",
                )
            else:
                labels = [group for group, _entry in heap_rows]
                series = []
                for role in ("server", "client"):
                    values = []
                    for _group, entry in heap_rows:
                        single = entry.get("single_handshake") if isinstance(entry.get("single_handshake"), Mapping) else None
                        heap = single.get(role) if single and isinstance(single.get(role), Mapping) else None
                        values.append(heap.get("heap_peak_delta_bytes") if heap else None)
                    series.append((role, values, _SERIES_COLORS[role]))
                _h_bars(
                    ax,
                    labels,
                    series,
                    xlabel="heap peak delta (bytes)",
                    title="Per-handshake heap peak delta (malloc-family, LD_PRELOAD; 0 ms heap probe)",
                    fmt=lambda value: f"{value:,.0f}",
                )
        return fig, "TLS memory: process RSS peak vs per-handshake heap peak delta (separate views; horizontal layout)"
    fig, axes = plt.subplots(len(panels), 1, figsize=(_width_for(max(len(rss_rows), len(heap_rows))), 4.2 * len(panels) + 1.4), squeeze=False)
    for panel_index, panel in enumerate(panels):
        ax = axes[panel_index][0]
        if panel == "rss":
            labels = [group for group, _entry in rss_rows]
            width = 0.8 / 2.0
            all_values: list[Any] = []
            for role_index, role in enumerate(("server", "client")):
                xs = []
                ys = []
                for position, (group, entry) in enumerate(rss_rows):
                    rss = entry.get(role) if isinstance(entry.get(role), Mapping) else None
                    value = rss.get("rss_peak_kib") if rss and rss.get("valid") is True else None
                    if _is_num(value):
                        xs.append(position + (role_index - 0.5) * width)
                        ys.append(float(value))
                        all_values.append(float(value))
                if xs:
                    ax.bar(xs, ys, width=width, label=role, color=_SERIES_COLORS[role])
            use_log = _set_scale(ax, all_values)
            _xticks(ax, labels, rotate=60)
            _style_axis(
                ax,
                ylabel="RSS peak (KiB, log scale)" if use_log else "RSS peak (KiB)",
                title="Process RSS peak (whole process; heap_probe process preferred, else timing process)",
            )
            ax.legend(fontsize=8, frameon=False, ncol=2)
        else:
            labels = [group for group, _entry in heap_rows]
            width = 0.8 / 2.0
            all_values = []
            for role_index, role in enumerate(("server", "client")):
                xs = []
                ys = []
                for position, (group, entry) in enumerate(heap_rows):
                    single = entry.get("single_handshake") if isinstance(entry.get("single_handshake"), Mapping) else None
                    heap = single.get(role) if single and isinstance(single.get(role), Mapping) else None
                    value = heap.get("heap_peak_delta_bytes") if heap else None
                    if _is_num(value) and value > 0:
                        xs.append(position + (role_index - 0.5) * width)
                        ys.append(float(value))
                        all_values.append(float(value))
                if xs:
                    ax.bar(xs, ys, width=width, label=role, color=_SERIES_COLORS[role])
            use_log = _set_scale(ax, all_values)
            _xticks(ax, labels, rotate=60)
            _style_axis(
                ax,
                ylabel="heap peak delta (bytes, log scale)" if use_log else "heap peak delta (bytes)",
                title="Per-handshake heap peak delta (malloc-family, LD_PRELOAD; 0 ms heap probe)",
            )
            ax.legend(fontsize=8, frameon=False, ncol=2)
    return fig, "TLS memory: process RSS peak vs per-handshake heap peak delta (separate views)"


def _fig_tls_rss_trend(plt: Any, summary: Mapping[str, Any]) -> tuple[Any, str] | tuple[str, str]:
    memory_tls = (summary.get("memory") or {}).get("tls") or {}
    rows: list[tuple[str, Mapping[str, Any]]] = []
    for group, entry in memory_tls.items():
        if not isinstance(entry, Mapping):
            continue
        trend = entry.get("rss_trend")
        if not isinstance(trend, Mapping):
            continue
        server = trend.get("server") if isinstance(trend.get("server"), Mapping) else None
        client = trend.get("client") if isinstance(trend.get("client"), Mapping) else None
        if (server and server.get("points")) or (client and client.get("points")):
            rows.append((group, trend))
    if not rows:
        return "skip", "no long-run RSS trace data"
    long_rows = [(group, trend) for group, trend in rows if trend.get("source") == "long_run"]
    source_note = "long_run"
    if long_rows:
        rows = long_rows
    else:
        source_note = "timing_rss_trace fallback"
    roles = []
    for role in ("server", "client"):
        if any(isinstance(trend.get(role), Mapping) and trend[role].get("points") for _group, trend in rows):
            roles.append(role)
    fig, axes = plt.subplots(len(roles), 1, figsize=(_width_for(len(rows), minimum=10.0, maximum=18.0), 4.2 * len(roles) + 1.4), squeeze=False)
    for role_index, role in enumerate(roles):
        ax = axes[role_index][0]
        for group_index, (group, trend) in enumerate(rows):
            entry = trend.get(role)
            if not isinstance(entry, Mapping) or not entry.get("points"):
                continue
            xs = [point[0] for point in entry["points"]]
            ys = [point[1] for point in entry["points"]]
            color = _BASELINE_COLOR if group == (summary.get("tls") or {}).get("baseline_group") else _COLORS[group_index % len(_COLORS)]
            ax.plot(xs, ys, marker="o", markersize=2.5, linewidth=1.2, color=color, label=group)
        ax.set_xlabel("connection_index (valid measured handshakes)", fontsize=9)
        _style_axis(
            ax,
            ylabel="RSS (KiB)",
            title=f"Long-run RSS trace - {role} (per-handshake rss_kib at 0 ms; source: {source_note})",
        )
        ax.legend(fontsize=7, frameon=False, ncol=min(4, max(1, len(rows))), loc="best")
    return fig, f"Long-run per-handshake RSS trace (server/client; KiB; {len(rows)} group(s), source: {source_note})"


# ===========================================================================
# Entry point
# ===========================================================================

def _emit(
    plt: Any,
    results: list[dict[str, Any]],
    figures_dir: pathlib.Path,
    run_dir: pathlib.Path,
    name: str,
    kind: str,
    fig: Any,
    title: str,
    summary: Mapping[str, Any],
    dpi: int,
    formats: Sequence[str],
) -> None:
    formal = summary.get("formal_data") is True and (summary.get("data_class") == "formal")
    fig.suptitle(title, fontsize=11)
    fig.text(
        0.5,
        0.008,
        data_label(summary),
        ha="center",
        va="bottom",
        fontsize=7.5,
        color=("#1f4e79" if formal else "#b22222"),
    )
    try:
        fig.tight_layout(rect=(0.0, 0.035, 1.0, 0.95))
    except Exception:
        pass
    files: list[str] = []
    for fmt in formats:
        target = figures_dir / f"{name}.{fmt}"
        fig.savefig(target, dpi=dpi, bbox_inches="tight", facecolor="white")
        files.append(_rel(target, run_dir))
    plt.close(fig)
    primary = next((f for f in files if f.endswith(".png")), files[0])
    results.append(
        {
            "name": f"{name}.png" if primary.endswith(".png") else pathlib.Path(primary).name,
            "path": primary,
            "kind": kind,
            "status": "ok",
            "reason": None,
            "formats": list(formats),
            "files": files,
        }
    )


def make_figures(
    summary: Mapping[str, Any],
    run_dir: Any,
    figures_dir: Any = None,
    config: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Generate figures for one run; returns status entries (never raises for data issues)."""
    run_path = pathlib.Path(run_dir)
    out_dir = pathlib.Path(figures_dir) if figures_dir is not None else run_path / "figures"

    config = config if isinstance(config, Mapping) else {}
    analysis_cfg = config.get("analysis") if isinstance(config.get("analysis"), Mapping) else {}
    fig_cfg = analysis_cfg.get("figures") if isinstance(analysis_cfg.get("figures"), Mapping) else {}
    if fig_cfg.get("enabled") is False:
        return [{"name": None, "path": None, "kind": "all", "status": "skipped", "reason": "figures disabled by config (analysis.figures.enabled=false)"}]
    dpi_raw = fig_cfg.get("dpi", 150)
    try:
        dpi = int(dpi_raw)
    except (TypeError, ValueError):
        dpi = 150
    if dpi <= 0:
        dpi = 150
    formats_raw = fig_cfg.get("formats") or ["png"]
    formats = [str(f).lstrip(".") for f in formats_raw if isinstance(f, str) and str(f).strip()]
    if not formats:
        formats = ["png"]
    if "png" not in formats:
        formats.append("png")

    plt, err = _import_matplotlib()
    if plt is None:
        return [{"name": None, "path": None, "kind": "all", "status": "skipped", "reason": f"matplotlib unavailable ({err})"}]

    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove previously generated figures so re-analysis cannot leave stale plots.
    for existing in sorted(out_dir.iterdir()):
        if existing.is_file() and existing.suffix.lstrip(".") in formats:
            try:
                existing.unlink()
            except OSError:
                pass

    results: list[dict[str, Any]] = []

    def run_figure(name: str, kind: str, builder: Callable[[], tuple[Any, str] | tuple[str, str]]) -> None:
        try:
            outcome = builder()
        except Exception as exc:  # keep aggregating even if plotting fails
            try:
                plt.close("all")
            except Exception:
                pass
            results.append({"name": name, "path": None, "kind": kind, "status": "error", "reason": f"{type(exc).__name__}: {exc}"})
            return
        if isinstance(outcome, tuple) and len(outcome) == 2 and outcome[0] == "skip":
            results.append({"name": name, "path": None, "kind": kind, "status": "skipped", "reason": str(outcome[1])})
            return
        fig, title = outcome  # type: ignore[misc]
        try:
            _emit(plt, results, out_dir, run_path, name, kind, fig, title, summary, dpi, formats)
        except Exception as exc:
            try:
                plt.close("all")
            except Exception:
                pass
            results.append({"name": f"{name}.png", "path": None, "kind": kind, "status": "error", "reason": f"{type(exc).__name__}: {exc}"})

    run_figure("kem_timing", "kem_timing", lambda: _fig_kem_timing(plt, summary))
    run_figure("kem_memory", "kem_memory", lambda: _fig_kem_memory(plt, summary))

    for sid in _tls_scenario_order(summary):
        suffix = _sanitize(sid)
        run_figure(
            f"tls_timing_{suffix}",
            "tls_timing",
            lambda sid=sid: _fig_tls_timing(plt, summary, sid),
        )
        run_figure(
            f"tls_slowdowns_{suffix}",
            "tls_slowdowns",
            lambda sid=sid: _fig_tls_slowdowns(plt, summary, sid),
        )

    run_figure("tls_memory", "tls_memory", lambda: _fig_tls_memory(plt, summary))
    run_figure("tls_rss_trend", "tls_rss_trend", lambda: _fig_tls_rss_trend(plt, summary))
    return results


__all__ = ["make_figures", "data_label"]
