"""Human-readable Markdown report generation for pqbench runs.

``build_report(summary, run_dir=..., metadata=..., figures=..., ...) -> str``
produces ``report.md`` from the canonical summary dict plus the original
``metadata.json`` (for environment/toolchain/RTT provenance).  It never
fabricates numbers: missing/unavailable values render as ``—`` and the
corresponding status/reason is shown.  Warnings and baseline failures are
surfaced prominently.
"""

from __future__ import annotations

import pathlib
import urllib.parse
from typing import Any, Iterable, Mapping, Sequence

DASH = "—"


# ===========================================================================
# Formatting helpers
# ===========================================================================

def _is_num(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return value == value and value not in (float("inf"), float("-inf"))
    return False


def _fmt_int(value: Any) -> str:
    if not _is_num(value):
        return DASH
    if isinstance(value, float) and abs(value - round(value)) < 1e-9:
        value = int(round(value))
    if isinstance(value, int):
        return f"{value:,}"
    return f"{value:,.1f}"


def _fmt_ns(value: Any) -> str:
    """Timing in ns: integer with thousands separators, fractional kept to 1 dp."""
    if not _is_num(value):
        return DASH
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.1f}"


def _fmt_ratio(value: Any, digits: int = 3) -> str:
    if not _is_num(value):
        return DASH
    if value != 0 and abs(value) < 10 ** (-digits):
        return f"{value:.{digits + 1}f}"
    if abs(value) >= 1000:
        return f"{value:,.1f}"
    return f"{value:.{digits}f}"


def _fmt_pct(value: Any) -> str:
    if not _is_num(value):
        return DASH
    return f"{value:+.2f}%"


def _fmt_ms(value: Any) -> str:
    if not _is_num(value):
        return DASH
    if abs(value) >= 100:
        return f"{value:,.1f}"
    return f"{value:.3f}"


def _fmt_cost(value: Any) -> str:
    """Generic number: ints with separators, floats to 2 dp."""
    if not _is_num(value):
        return DASH
    if isinstance(value, int) or abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.2f}"


def _cell(value: Any) -> str:
    if value is None:
        return DASH
    if isinstance(value, str):
        text = value
    else:
        text = str(value)
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _code(value: Any) -> str:
    if value is None:
        return DASH
    return f"`{_cell(str(value))}`"


def _md_link(path: str | None, label: str | None = None) -> str:
    if not path:
        return _cell(label) if label else DASH
    text = label if label is not None else path
    url = urllib.parse.quote(str(path), safe="/._-~")
    return f"[{_cell(text)}]({url})"


def _artifact_link(run_dir: pathlib.Path | None, rel: str | None, label: str | None = None) -> str:
    """Link to a run-dir-relative artifact if it exists; otherwise plain label."""
    if not rel:
        return _cell(label) if label is not None else DASH
    if run_dir is not None:
        target = run_dir / rel
        if not target.exists():
            return _cell(label if label is not None else rel)
    return _md_link(rel, label if label is not None else rel)


def _table(headers: Sequence[str], rows: Iterable[Sequence[Any]], *, empty: str = "No data.") -> str:
    rows = [list(row) for row in rows]
    if not rows:
        return f"_{empty}_\n"
    lines = ["| " + " | ".join(_cell(h) for h in headers) + " |"]
    lines.append("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        cells = []
        for value in row:
            if value is None:
                cells.append(DASH)
            elif isinstance(value, str):
                # Strings are treated as pre-formatted markdown (may contain links);
                # escape only table-breaking pipes/newlines.
                cells.append(value.replace("|", "\\|").replace("\n", " ").strip())
            else:
                cells.append(_cell(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _status_cell(status: Any, detail: Any = None) -> str:
    if status is None:
        return DASH
    text = str(status)
    if detail and str(detail) != str(status):
        return f"{_cell(text)} ({_cell(detail)})"
    return _cell(text)


def _flatten(mapping: Any, prefix: str = "", depth: int = 0, max_depth: int = 3) -> list[tuple[str, Any]]:
    """Flatten a nested dict to dotted key/value pairs (bounded depth)."""
    out: list[tuple[str, Any]] = []
    if not isinstance(mapping, Mapping):
        return out
    for key in sorted(mapping, key=lambda k: str(k)):
        value = mapping[key]
        full = f"{prefix}{key}" if not prefix else f"{prefix}.{key}"
        if isinstance(value, Mapping):
            if depth < max_depth:
                out.extend(_flatten(value, full, depth + 1, max_depth))
            else:
                out.append((full, f"<object with {len(value)} keys>"))
        elif isinstance(value, (list, tuple)):
            if len(value) <= 6 and all(not isinstance(v, (Mapping, list, tuple)) for v in value):
                out.append((full, ", ".join(str(v) for v in value)))
            else:
                out.append((full, f"<list with {len(value)} items>"))
        else:
            out.append((full, value))
    return out


def _kv_table(mapping: Mapping[str, Any], *, max_rows: int = 60) -> str:
    rows = _flatten(mapping)
    if not rows:
        return ""
    truncated = len(rows) > max_rows
    lines = ["| Key | Value |", "| --- | --- |"]
    for key, value in rows[:max_rows]:
        text = "—" if value is None or value == "" else str(value)
        if len(text) > 220:
            text = text[:217] + "..."
        lines.append(f"| `{_cell(key)}` | {_cell(text)} |")
    if truncated:
        lines.append(f"| _…_ | _{len(rows) - max_rows} more field(s) in metadata.json_ |")
    return "\n".join(lines) + "\n"


# ===========================================================================
# Summary analytics used by the report
# ===========================================================================

def _counts(summary: Mapping[str, Any]) -> dict[str, Any]:
    kem_algos = (summary.get("kem") or {}).get("algorithms") or {}
    tls = summary.get("tls") or {}
    groups = tls.get("groups") or {}
    scenarios = tls.get("scenario_order") or []

    def tally(items: Iterable[Mapping[str, Any]]) -> dict[str, int]:
        out = {"ok": 0, "failed": 0, "skipped": 0, "unsupported": 0, "large_message": 0, "other": 0}
        for item in items:
            status = str(item.get("status") or "other")
            out[status] = out.get(status, 0) + 1
        return out

    kem_counts = tally(kem_algos.values())
    tls_counts = tally(groups.values())
    scenario_counts: dict[str, dict[str, int]] = {}
    for sid in scenarios:
        scenario_counts[sid] = tally((g.get("scenarios") or {}).get(sid) or {} for g in groups.values())
    slowdown_counts = {"ok": 0, "not_computed": 0, "failed": 0, "large_message": 0, "other": 0}
    for ginfo in groups.values():
        for sl in (ginfo.get("slowdowns") or {}).values():
            status = str(sl.get("status") or "other")
            slowdown_counts[status] = slowdown_counts.get(status, 0) + 1
    return {
        "kem": kem_counts,
        "kem_total": len(kem_algos),
        "tls": tls_counts,
        "tls_total": len(groups),
        "scenarios": scenario_counts,
        "scenario_order": scenarios,
        "slowdowns": slowdown_counts,
        "slowdown_rows": sum(slowdown_counts.values()),
    }


def _baseline_failure_warnings(summary: Mapping[str, Any]) -> list[str]:
    return [w for w in (summary.get("warnings") or []) if w.startswith("BASELINE FAILURE")]


def _tls_attempt_errors(sc: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(sc, Mapping) or not isinstance(sc.get("errors"), Mapping):
        return {}
    return dict(sc["errors"])


# ===========================================================================
# Report sections
# ===========================================================================

def _section_header(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    run_id = summary.get("run_id") or "unknown"
    profile = summary.get("profile") or "unknown"
    data_class = summary.get("data_class") or "unknown"
    lines = [
        f"# PQ KEM / TLS benchmark report — `{run_id}`",
        "",
        f"**Profile:** `{profile}` · **Data class:** `{data_class}` · **Formal data:** "
        f"`{str(bool(summary.get('formal_data'))).lower()}` · **Generated (UTC):** {summary.get('generated_at_utc') or DASH}",
        "",
    ]
    if summary.get("formal_data") is True and data_class == "formal":
        lines.extend(
            [
                "> **Data classification: FORMAL.** This run was produced on an eligible Linux environment "
                "(`linux-baremetal` or `linux-vm`) in formal mode. Absolute timings are still profile-specific: "
                "never combine them with data from another profile or data class; only within-run slowdown ratios "
                "are comparable across profiles.",
                "",
            ]
        )
    elif data_class == "development-validation":
        env = summary.get("environment_class") or "unknown"
        lines.extend(
            [
                f"> **⚠ DEVELOPMENT-VALIDATION DATA — NOT FORMAL BENCHMARK DATA.** "
                f"Environment class `{env}`, `data_class: development-validation`, `formal_data: false`. "
                "WSL2, containers and non-eligible virtualised/Windows environments can never produce formal data; "
                "use these numbers only for functional validation and within-run comparisons, not as formal "
                "benchmark evidence. Absolute times from different profiles/data classes must never be merged.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "> **⚠ DATA CLASSIFICATION NOT RECORDED — TREAT AS DEVELOPMENT-VALIDATION, NOT FORMAL.** "
                "`metadata.json` was missing or did not record `data_class`/`formal_data`; this report is therefore "
                "non-formal and must not be presented as formal benchmark evidence.",
                "",
            ]
        )
    failures = _baseline_failure_warnings(summary)
    if failures:
        lines.append("> **⚠ BASELINE FAILURE — slowdowns are not valid for the affected scenario(s).**")
        for warning in failures:
            lines.append(f"> - {_cell(warning)}")
        lines.append("")
    return "\n".join(lines)


def _section_overview(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    counts = _counts(summary)
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    scenarios = counts["scenario_order"]
    lines = ["## 1. Run overview", ""]
    overlay = (summary.get("analysis_policy") or {}).get("config_overlay") or {}
    config_label = ctx.get("config_source") or "unknown"
    if isinstance(overlay, Mapping) and overlay.get("applied"):
        config_label = f"{config_label} (+ repo analysis-policy overlay: {', '.join(overlay.get('fields') or [])})"
    rows: list[list[Any]] = [
        ["Run id", _code(summary.get("run_id"))],
        ["Profile", _code(summary.get("profile"))],
        ["Data class", _code(summary.get("data_class"))],
        ["Formal data", _code(str(bool(summary.get("formal_data"))).lower())],
        ["Environment class", _code(summary.get("environment_class"))],
        ["Generated at (UTC)", _code(summary.get("generated_at_utc"))],
        ["Metadata source", _code(ctx.get("metadata_source") or "unknown")],
        ["Config source", _code(config_label)],
        ["Inventory source", _code(ctx.get("inventory_source") or "unknown")],
    ]
    if run_dir is not None:
        rows.append(["Run directory", _code(run_dir.name)])
    lines.append(_table(["Field", "Value"], rows))
    lines.append("")

    kem = counts["kem"]
    tls = counts["tls"]
    lines.append("**At a glance**")
    lines.append("")
    lines.append(
        f"- **KEM algorithms:** {counts['kem_total']} listed — {kem.get('ok', 0)} ok, {kem.get('failed', 0)} failed, "
        f"{kem.get('skipped', 0)} skipped, {kem.get('unsupported', 0)} unsupported."
    )
    tls_parts = [f"{tls.get('ok', 0)} ok"]
    if tls.get("large_message", 0):
        tls_parts.append(f"{tls.get('large_message', 0)} large_message")
    tls_parts.extend(
        [
            f"{tls.get('failed', 0)} failed",
            f"{tls.get('skipped', 0)} skipped",
            f"{tls.get('unsupported', 0)} unsupported",
        ]
    )
    lines.append(f"- **TLS groups:** {counts['tls_total']} listed — " + ", ".join(tls_parts) + ".")
    if scenarios:
        parts = []
        for sid in scenarios:
            c = counts["scenarios"].get(sid, {})
            bits = [f"{c.get('ok', 0)} ok"]
            if c.get("large_message", 0):
                bits.append(f"{c.get('large_message', 0)} large_message")
            bits.extend([f"{c.get('failed', 0)} failed", f"{c.get('skipped', 0)} skipped"])
            parts.append(f"`{sid}`: " + " / ".join(bits))
        lines.append("- **Scenarios (groups):** " + "; ".join(parts) + ".")
    slow = counts["slowdowns"]
    slow_bits = [f"{slow.get('ok', 0)} ok"]
    if slow.get("large_message", 0):
        slow_bits.append(f"{slow.get('large_message', 0)} large_message (extra RTT; no finite S_*)")
    slow_bits.extend([f"{slow.get('not_computed', 0)} not computed", f"{slow.get('failed', 0)} failed"])
    lines.append(f"- **Slowdown rows:** {counts['slowdown_rows']} — " + ", ".join(slow_bits) + ".")
    lines.append(f"- **Baseline group:** `{summary.get('tls', {}).get('baseline_group') or DASH}`.")
    lines.append(f"- **Warnings:** {len(summary.get('warnings') or [])} (see §13).")
    lines.append("")
    return "\n".join(lines)


def _section_environment(summary: Mapping[str, Any], metadata: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 2. Data classification and environment", ""]
    env = metadata.get("environment") if isinstance(metadata, Mapping) else None
    if isinstance(env, Mapping) and env:
        lines.append("Environment facts recorded in `metadata.json`:")
        lines.append("")
        lines.append(_kv_table(env))
    else:
        lines.append("_Environment facts were not recorded in `metadata.json` (metadata missing or lacks `environment`)._")
        lines.append("")
    lines.append(
        "Formal data may only be produced on `linux-baremetal` or `linux-vm` in formal mode. "
        "`wsl2`, `container` and `windows-dev` are always `development-validation` (`formal_data: false`); "
        "the formal guard must refuse such environments unless explicitly overridden, in which case the run is "
        "still non-formal. Absolute timings from different profiles/data classes are never combined; slowdown ratios "
        "are computed only within this run/profile/scenario and against this run's own baseline."
    )
    lines.append("")
    return "\n".join(lines)


def _section_toolchain(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 3. Toolchain", ""]
    toolchain = summary.get("toolchain")
    if isinstance(toolchain, Mapping) and toolchain:
        lines.append(_kv_table(toolchain, max_rows=50))
        source = toolchain.get("source") if isinstance(toolchain, Mapping) else None
        if source and "config-only" in str(source):
            lines.append(
                "> **Note:** runtime toolchain version evidence was not recorded in metadata; the versions above come "
                "from the pinned profile configuration and were **not** runtime-verified by this report."
            )
            lines.append("")
    else:
        lines.append("_Toolchain metadata was not recorded (metadata.json missing or lacks `toolchain`)._")
        lines.append("")
    kem_algos = (summary.get("kem") or {}).get("algorithms") or {}
    kyber = [a for a in kem_algos if "kyber" in str(a).lower()]
    if kyber:
        lines.append(
            "> **Naming note:** Kyber entries in this toolchain are **round-3 Kyber** from liboqs 0.7.2, "
            "not FIPS-203 ML-KEM. Names are kept verbatim."
        )
        lines.append("")
    return "\n".join(lines)


def _section_method(summary: Mapping[str, Any]) -> str:
    lines = [
        "## 4. Method summary",
        "",
        f"- **Quantiles:** linear interpolation R type 7 (`{summary.get('stats', {}).get('quantile_method', 'linear_r7')}`): "
        "`h = (n-1)p`, `q = x[floor(h)] + (h-floor(h)) * (x[floor(h)+1] - x[floor(h)])`; p50 is the median. "
        "Timing unit is nanoseconds (ns).",
        "- **KEM validity:** stats use raw samples with `phase == \"measure\"`, `ok == true`, `status == \"ok\"`, "
        "correctness checks true and `timing_instrumented` not true. Validation (`record_type == \"validation\"`) and "
        "warmup records never enter timing stats. Memory-probe rows require `timing_instrumented == true` and are "
        "excluded from timing stats.",
        "- **TLS validity:** client and server records are joined on `connection_index`; both must exist, both must be "
        "`phase == \"measure\"`, `status == \"ok\"`, `ok == true` and pass all recorded checks. HRR (`hrr`, ClientHello/"
        "ServerHello count > 1), resumption (`session_reused`), wrong negotiated/expected group, wrong TLS version, "
        "timeouts and any check/invariant failure (e.g. `client_key_shares != 1`, tickets, early data, missing/invalid "
        "`duration_ns`) are excluded from valid stats and counted in the error buckets.",
        "- **TLS timing:** client median is the median of client `duration_ns` (from before `SSL_connect()` to its "
        "return); server median is reported separately from server `duration_ns` (after `accept()` through "
        "`SSL_accept()`). CPU medians use each side's own `cpu_ns`. `tcp_connect_ns` is client-only.",
        "- **Bytes:** median of `handshake_wire_bytes` when `bytes_scope == \"wire\"`; otherwise the fallback "
        "`handshake_message_bytes` when `bytes_scope == \"handshake_messages\"`. Scopes are never mixed: `S_bytes` "
        "requires baseline and group to share a known scope, otherwise it is null with a note.",
        "- **Baseline / slowdowns:** baseline is the configured primary baseline group (`x25519` by default) measured in "
        "the same run/profile/scenario. Formulas: `S_time = med(T_g)/med(T_b)`, `S_time_delta = (med(T_g)-med(T_b))/med(T_b)`, "
        "`S_cpu_client = med(CPU_client_g)/med(CPU_client_b)`, `S_cpu_server = med(CPU_server_g)/med(CPU_server_b)`, "
        "`S_bytes` (scope-aware as above), `S_mem_peak_rss = server_peak_rss_g/server_peak_rss_b` "
        "(`S_mem_peak_rss_client` also retained in `summary.json`), `S_mem_heap = med(heap_peak_delta_g)/"
        "med(heap_peak_delta_b)` from the 0 ms heap probe (`S_mem_heap_client` also retained).",
        "- **Slowdown status:** no value is fabricated; a missing input, invalid/failed sample, or zero denominator yields "
        "`null`. The five **core** ratios (`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) determine "
        "the row status: `ok` when all five are computed; `not_computed` when a core ratio is missing/invalid (the note "
        "lists it); `failed` when the group/scenario failed or the baseline is invalid. `S_mem_peak_rss` and "
        "`S_mem_heap` are **optional memory extras** — they may be `null` with an explanatory note without forcing "
        "`not_computed` (e.g. `S_mem_heap` at 50 ms, where the heap probe runs only at 0 ms).",
        "- **Extra-RTT / large-message classification:** at scenarios with a non-trivial measured RTT "
        "(`analysis.extra_rtt.min_measured_rtt_ms`, default 5 ms), `observed_rtts = median(client TLS handshake "
        "duration) / measured mean RTT`. If `observed_rtts > threshold_rtt_multiple` (default 1.5), the handshake "
        "completed but needed extra RTT(s): the scenario and group are classified `large_message` (transport extra "
        "RTT), `observed_rtts` / bytes / TCP segment counts / reason are recorded, and **no finite `S_*` ratios are "
        "computed for that scenario** (all `S_*` null, slowdown status `large_message`). Raw timings, CPU, bytes and "
        "TCP statistics remain reported. At `rtt_0ms` the test is inapplicable (measured RTT ~0.03 ms), so 0 ms "
        "slowdowns remain valid. HRR is separately forbidden and is never a valid handshake.",
        "- **Memory definitions:** static algorithm sizes (bytes) are configuration/validation constants; process RSS "
        "(KiB, whole process including shared libraries) is attributable only because each KEM/group ran in its own "
        "process; heap probe (bytes) covers malloc-family allocations around the KEM call / TLS handshake via "
        "`libmemcount` LD_PRELOAD (single-threaded, timing_instrumented); long-run RSS is a per-handshake `rss_kib` "
        "trace at 0 ms. These four views are reported separately and must not be conflated.",
        "",
        "See `docs/METHODOLOGY.md` and `docs/DESIGN_SPEC.md` for the full contract.",
        "",
    ]
    return "\n".join(lines)


def _section_rtt(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 5. RTT scenarios (actual measurements)", ""]
    rtt = (summary.get("tls") or {}).get("rtt") or {}
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    if not rtt:
        lines.append("_No RTT scenario information available (metadata.json missing or lacks scenarios)._")
        lines.append("")
        return "\n".join(lines)
    rows: list[list[Any]] = []
    for sid, info in rtt.items():
        actual = info.get("actual_rtt_ms") if isinstance(info.get("actual_rtt_ms"), Mapping) else {}
        log_path = info.get("ping_log") or actual.get("raw_log") or info.get("setup_log")
        log_cell = _artifact_link(run_dir, log_path, log_path) if isinstance(log_path, str) and log_path else DASH
        status = info.get("status")
        reason = info.get("reason")
        status_cell = _status_cell(status, reason) if reason else _cell(status)
        rows.append(
            [
                _code(sid),
                _cell(info.get("mode")),
                _fmt_ms(info.get("configured_rtt_ms")),
                _fmt_ms(actual.get("mean_ms")),
                _fmt_ms(actual.get("min_ms")),
                _fmt_ms(actual.get("max_ms")),
                _fmt_int(actual.get("count")),
                _fmt_ms(info.get("tolerance_ms")),
                ("yes" if info.get("within_tolerance") is True else ("no" if info.get("within_tolerance") is False else DASH)),
                status_cell,
                log_cell,
            ]
        )
    lines.append(
        _table(
            [
                "Scenario",
                "Mode",
                "Configured RTT (ms)",
                "Actual mean (ms)",
                "Actual min (ms)",
                "Actual max (ms)",
                "Ping count",
                "Tolerance (ms)",
                "Within tolerance",
                "Status",
                "Log",
            ],
            rows,
            empty="No RTT scenarios recorded.",
        )
    )
    lines.append(
        "Actual RTT is measured (ping, recorded in `metadata.json`), never assumed. `rtt_0ms` runs on loopback and its "
        "measured value is recorded rather than hard-coded to zero; `rtt_50ms` uses isolated netns/veth with netem "
        "delay. A skipped scenario is reported with its reason; it is never replaced by a fabricated RTT."
    )
    lines.append("")
    return "\n".join(lines)


def _section_inventory(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 6. Inventory coverage, failures and skips", ""]
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    kem_algos = (summary.get("kem") or {}).get("algorithms") or {}
    groups = (summary.get("tls") or {}).get("groups") or {}
    counts = _counts(summary)

    # --- KEM coverage -----------------------------------------------------
    lines.append("### 6.1 KEM inventory")
    lines.append("")
    lines.append(
        f"All {counts['kem_total']} inventory/selected KEM algorithms are listed: {counts['kem'].get('ok', 0)} ok, "
        f"{counts['kem'].get('failed', 0)} failed, {counts['kem'].get('skipped', 0)} skipped, "
        f"{counts['kem'].get('unsupported', 0)} unsupported."
    )
    lines.append("")
    rows: list[list[Any]] = []
    for alg, info in kem_algos.items():
        validation = info.get("validation") if isinstance(info.get("validation"), Mapping) else None
        self_test = None
        verified = None
        if validation is not None:
            self_test = validation.get("self_test_ok")
            verified = validation.get("samples_verified")
        timing_src = info.get("raw_timing_source")
        alg_cell = _artifact_link(run_dir, timing_src, alg) if timing_src else _cell(alg)
        detail = info.get("status_detail")
        note_parts = []
        if info.get("failure_reason"):
            note_parts.append(str(info["failure_reason"]))
        rows.append(
            [
                alg_cell,
                _cell(info.get("family")),
                _cell(info.get("category")),
                _status_cell(info.get("status"), detail) if detail else _cell(info.get("status")),
                ("yes" if self_test is True else ("no" if self_test is False else DASH)),
                _fmt_int(verified) if verified is not None else DASH,
                _cell("; ".join(note_parts)) if note_parts else DASH,
            ]
        )
    lines.append(
        _table(
            ["Algorithm", "Family", "Category", "Status", "Self-test", "Verified samples", "Failure / notes"],
            rows,
            empty="No KEM algorithms in this run.",
        )
    )
    lines.append("")

    # --- TLS coverage -----------------------------------------------------
    lines.append("### 6.2 TLS group inventory")
    lines.append("")
    tls_count_bits = [f"{counts['tls'].get('ok', 0)} ok"]
    if counts["tls"].get("large_message", 0):
        tls_count_bits.append(f"{counts['tls'].get('large_message', 0)} large_message")
    tls_count_bits.extend(
        [
            f"{counts['tls'].get('failed', 0)} failed",
            f"{counts['tls'].get('skipped', 0)} skipped",
            f"{counts['tls'].get('unsupported', 0)} unsupported",
        ]
    )
    lines.append(
        f"All {counts['tls_total']} inventory/selected TLS groups are listed: " + ", ".join(tls_count_bits) + "."
    )
    lines.append("")
    rows = []
    for group, ginfo in groups.items():
        scs = ginfo.get("scenarios") or {}
        scen_parts = []
        for sid in counts["scenario_order"]:
            sc = scs.get(sid)
            if isinstance(sc, Mapping):
                scen_parts.append(f"{sid}={sc.get('status')}")
        timing_path = ((scs.get(counts["scenario_order"][0]) or {}).get("source_files") or {}).get("client_timing") if counts["scenario_order"] else None
        if not timing_path:
            for sc in scs.values():
                if isinstance(sc, Mapping):
                    timing_path = (sc.get("source_files") or {}).get("client_timing")
                    if timing_path:
                        break
        group_cell = _artifact_link(run_dir, timing_path, group) if timing_path else _cell(group)
        note_text = ginfo.get("failure_reason") or ginfo.get("large_message_reason")
        rows.append(
            [
                group_cell,
                _cell(ginfo.get("algorithm")),
                _cell(ginfo.get("family")),
                _cell(ginfo.get("category")),
                _cell(ginfo.get("classical_component")),
                _status_cell(ginfo.get("status"), ginfo.get("status_detail")) if ginfo.get("status_detail") else _cell(ginfo.get("status")),
                _cell(", ".join(scen_parts)) if scen_parts else DASH,
                _cell(note_text) if note_text else DASH,
            ]
        )
    lines.append(
        _table(
            ["Group", "Algorithm", "Family", "Category", "Classical component", "Status", "Scenarios", "Failure / notes"],
            rows,
            empty="No TLS groups in this run.",
        )
    )
    lines.append("")

    # --- failures / skips -------------------------------------------------
    lines.append("### 6.3 Failures and skips")
    lines.append("")
    failures = (summary.get("tls") or {}).get("failures") or []
    group_level = [f for f in failures if not f.get("source") in ("timing", "heap_probe", "long_run")]
    conn_level = [f for f in failures if f.get("source") in ("timing", "heap_probe", "long_run")]
    if not failures:
        lines.append("No TLS failures or skips were recorded.")
        lines.append("")
    else:
        lines.append(
            f"{len(failures)} failure/skip record(s): {len(group_level)} group/scenario-level and "
            f"{len(conn_level)} per-connection/probe-level. Per-connection records beyond the first 60 are summarized "
            "here and remain complete in `summary.json` → `tls.failures`."
        )
        lines.append("")
        rows = []
        displayed = group_level[:80] + conn_level[:60]
        for item in displayed:
            rows.append(
                [
                    _code(item.get("group")),
                    _code(item.get("scenario")) if item.get("scenario") else DASH,
                    _fmt_int(item.get("connection_index")) if item.get("connection_index") is not None else DASH,
                    _cell(item.get("source")),
                    _code(item.get("category")),
                    _cell(item.get("client_status")),
                    _cell(item.get("server_status")),
                    _cell(item.get("error")),
                ]
            )
        lines.append(
            _table(
                ["Group", "Scenario", "Conn", "Source", "Category", "Client status", "Server status", "Detail"],
                rows,
            )
        )
        if len(failures) > len(displayed):
            lines.append(f"_… {len(failures) - len(displayed)} more failure/skip record(s) are in `summary.json`._")
            lines.append("")

    # KEM issues
    kem_issues = [
        (alg, info)
        for alg, info in kem_algos.items()
        if info.get("status") != "ok" or (info.get("errors") or [])
    ]
    if kem_issues:
        lines.append("**KEM issues / errors**")
        lines.append("")
        rows = []
        for alg, info in kem_issues:
            errors = info.get("errors") or []
            rows.append(
                [
                    _code(alg),
                    _status_cell(info.get("status"), info.get("status_detail")) if info.get("status_detail") else _cell(info.get("status")),
                    _cell("; ".join(str(e) for e in errors[:4])) if errors else DASH,
                ]
            )
        lines.append(_table(["Algorithm", "Status", "Errors / notes"], rows))
        lines.append("")
    lines.append(
        "Failed or skipped targets receive no finite slowdowns; every inventory/selected target remains visible in "
        "`summary.json`, `summary.csv`, `slowdowns.csv` and this report with an explicit status and reason."
    )
    lines.append("")
    return "\n".join(lines)


def _kem_op_cell(op_stats: Mapping[str, Any] | None) -> str:
    if not isinstance(op_stats, Mapping) or not op_stats.get("n"):
        return DASH
    return (
        f"{_fmt_ns(op_stats.get('median_ns'))} / {_fmt_ns(op_stats.get('p95_ns'))} / {_fmt_ns(op_stats.get('p99_ns'))}"
    )


def _kem_op_n(op_stats: Mapping[str, Any] | None) -> str:
    if not isinstance(op_stats, Mapping):
        return DASH
    n = op_stats.get("n")
    return _fmt_int(n) if _is_num(n) else DASH


def _section_kem(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 7. KEM results", ""]
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    kem_algos = (summary.get("kem") or {}).get("algorithms") or {}
    if not kem_algos:
        lines.append("_No KEM algorithms present in this run._")
        lines.append("")
        return "\n".join(lines)

    # 7.1 timing
    lines.append("### 7.1 Timing per operation")
    lines.append("")
    lines.append(
        "Cells show **median / p95 / p99** in nanoseconds; `n` is the number of valid measured samples. "
        "Full `n`, median, p95, p99, min, max, mean and raw samples are in `summary.json` and `summary.csv` "
        "(raw samples in `raw/kem/<algorithm>/timing.jsonl`)."
    )
    lines.append("")
    rows: list[list[Any]] = []
    for alg, info in kem_algos.items():
        ops = info.get("operations") or {}
        timing_src = info.get("raw_timing_source")
        alg_cell = _artifact_link(run_dir, timing_src, alg) if timing_src else _cell(alg)
        keygen = ops.get("keygen")
        encaps = ops.get("encaps")
        decaps = ops.get("decaps")
        note = info.get("failure_reason") or DASH
        rows.append(
            [
                alg_cell,
                _cell(info.get("family")),
                _cell(info.get("status")),
                _kem_op_n(keygen),
                _kem_op_cell(keygen),
                _kem_op_n(encaps),
                _kem_op_cell(encaps),
                _kem_op_n(decaps),
                _kem_op_cell(decaps),
                _cell(note),
            ]
        )
    lines.append(
        _table(
            [
                "Algorithm",
                "Family",
                "Status",
                "Keygen n",
                "Keygen median / p95 / p99 (ns)",
                "Encaps n",
                "Encaps median / p95 / p99 (ns)",
                "Decaps n",
                "Decaps median / p95 / p99 (ns)",
                "Notes",
            ],
            rows,
        )
    )
    lines.append("")
    lines.append(
        "Warmup samples and validation self-test records are excluded. Memory-probe records (`timing_instrumented=true`) "
        "are excluded from timing stats. Timings are single-operation call times from `CLOCK_MONOTONIC_RAW`; KEM "
        "correctness is verified outside the timed region."
    )
    lines.append("")

    # 7.2 static sizes
    lines.append("### 7.2 Static algorithm sizes")
    lines.append("")
    lines.append(
        "These are **algorithm constants** in bytes (keys, ciphertext, shared secret) from validation/process/inventory "
        "metadata — not runtime memory usage. Missing values are shown as `—`."
    )
    lines.append("")
    rows = []
    for alg, info in kem_algos.items():
        sizes = info.get("sizes") if isinstance(info.get("sizes"), Mapping) else {}
        rows.append(
            [
                _cell(alg),
                _fmt_cost(sizes.get("public_key_bytes")),
                _fmt_cost(sizes.get("secret_key_bytes")),
                _fmt_cost(sizes.get("ciphertext_bytes")),
                _fmt_cost(sizes.get("shared_secret_bytes")),
                _cell(info.get("status")),
            ]
        )
    lines.append(
        _table(
            ["Algorithm", "Public key (B)", "Secret key (B)", "Ciphertext (B)", "Shared secret (B)", "Status"],
            rows,
        )
    )
    lines.append("")

    # 7.3 heap probe
    lines.append("### 7.3 Heap probe per operation (LD_PRELOAD, memory probe)")
    lines.append("")
    lines.append(
        "Heap-only allocation accounting around the KEM call via `libmemcount` (`malloc` family, single-threaded). "
        "Probe records are marked `timing_instrumented=true` and are **excluded** from timing statistics. "
        "Values are medians across valid measured probe samples (default 1 sample per operation); allocation scope is "
        "the KEM call plus its internal allocations, not process RSS or static key sizes."
    )
    lines.append("")
    rows = []
    mem_missing = []
    for alg, info in kem_algos.items():
        memory = info.get("memory") or {}
        ops = memory.get("operations") or {}
        mem_src = ((memory.get("probe") or {}).get("source_file"))
        if not ops:
            if info.get("raw_timing_source") or info.get("status") == "ok":
                mem_missing.append(alg)
            continue
        for op in ("keygen", "encaps", "decaps"):
            m = ops.get(op)
            if not isinstance(m, Mapping) or not m.get("n"):
                continue
            rows.append(
                [
                    _cell(alg),
                    _cell(op),
                    _fmt_int(m.get("n")),
                    _fmt_cost(m.get("heap_baseline_bytes")),
                    _fmt_cost(m.get("heap_peak_bytes")),
                    _fmt_cost(m.get("heap_peak_delta_bytes")),
                    _fmt_cost(m.get("heap_alloc_bytes_total")),
                    _fmt_cost(m.get("heap_alloc_count")),
                    _fmt_cost(m.get("heap_live_bytes_after")),
                    _artifact_link(run_dir, mem_src, mem_src) if mem_src else DASH,
                ]
            )
    if rows:
        lines.append(
            _table(
                [
                    "Algorithm",
                    "Operation",
                    "n",
                    "Heap baseline (B)",
                    "Heap peak (B)",
                    "Heap peak delta (B)",
                    "Alloc total (B)",
                    "Alloc count",
                    "Live after (B)",
                    "Source",
                ],
                rows,
            )
        )
        lines.append("")
        lines.append(
            "`heap_peak_delta_bytes` is the per-operation increase from the probe baseline to the peak live heap; "
            "`heap_alloc_bytes_total` / `heap_alloc_count` are cumulative allocations in the window. "
            "`heap_free_bytes_total` and raw probe samples are retained in `summary.json`."
        )
        lines.append("")
    else:
        lines.append("_No KEM heap-probe data available in this run._")
        lines.append("")
    if mem_missing:
        lines.append(
            f"_Heap-probe data missing for {len(mem_missing)} algorithm(s): {', '.join(mem_missing[:12])}"
            + ("…" if len(mem_missing) > 12 else "")
            + "._"
        )
        lines.append("")

    # 7.4 process RSS
    lines.append("### 7.4 Process RSS (one single-algorithm process per KEM)")
    lines.append("")
    lines.append(
        "Whole-process resident memory in KiB (`VmRSS` baseline before operations, `VmHWM` peak with `ru_maxrss` "
        "fallback, `VmRSS` end), "
        "measured in one single-algorithm process per KEM so that RSS is attributable. RSS includes shared libraries, "
        "runtime and allocator overhead and is **not** comparable to static sizes or heap-probe deltas. "
        "`rss.valid` is true only for single-algorithm processes."
    )
    lines.append("")
    rows = []
    for alg, info in kem_algos.items():
        memory = info.get("memory") or {}
        proc = memory.get("process")
        if not isinstance(proc, Mapping):
            continue
        src = proc.get("source_file")
        rows.append(
            [
                _cell(alg),
                ("true" if proc.get("valid") is True else ("false" if proc.get("valid") is False else DASH)),
                _fmt_cost(proc.get("rss_baseline_kib")),
                _fmt_cost(proc.get("rss_peak_kib")),
                _fmt_cost(proc.get("rss_end_kib")),
                _fmt_cost(proc.get("rss_delta_peak_kib")),
                _fmt_cost(proc.get("rss_delta_end_kib")),
                _artifact_link(run_dir, src, src) if src else DASH,
            ]
        )
    if rows:
        lines.append(
            _table(
                [
                    "Algorithm",
                    "RSS valid",
                    "Baseline (KiB)",
                    "Peak (KiB)",
                    "End (KiB)",
                    "Delta peak (KiB)",
                    "Delta end (KiB)",
                    "Source",
                ],
                rows,
            )
        )
        lines.append("")
    else:
        lines.append("_No KEM process RSS data available in this run._")
        lines.append("")
    return "\n".join(lines)


def _tls_timing_table(groups: Mapping[str, Any], sid: str, run_dir: pathlib.Path | None) -> str:
    rows = []
    for group, ginfo in groups.items():
        sc = (ginfo.get("scenarios") or {}).get(sid)
        if not isinstance(sc, Mapping):
            continue
        client = sc.get("client") if isinstance(sc.get("client"), Mapping) else {}
        server = sc.get("server") if isinstance(sc.get("server"), Mapping) else {}
        src = (sc.get("source_files") or {}).get("client_timing")
        group_cell = _artifact_link(run_dir, src, group) if src else _cell(group)
        n = client.get("n") if client else (sc.get("records") or {}).get("measured") if isinstance(sc.get("records"), Mapping) else None
        note = sc.get("failure_reason") or sc.get("large_message_note") or ""
        rows.append(
            [
                group_cell,
                _cell(sc.get("status")),
                _fmt_int(n) if n is not None else DASH,
                _fmt_ns(client.get("median_ns")),
                _fmt_ns(client.get("p95_ns")),
                _fmt_ns(client.get("p99_ns")),
                _fmt_ns(server.get("median_ns")),
                _fmt_ns(server.get("p95_ns")),
                _fmt_ns(server.get("p99_ns")),
                _fmt_ns(client.get("cpu_median_ns")),
                _fmt_ns(client.get("server_cpu_median_ns")),
                _fmt_ns(client.get("tcp_connect_median_ns")),
                _cell(note) if note else DASH,
            ]
        )
    return _table(
        [
            "Group",
            "Status",
            "Valid n",
            "Client median (ns)",
            "Client p95 (ns)",
            "Client p99 (ns)",
            "Server median (ns)",
            "Server p95 (ns)",
            "Server p99 (ns)",
            "Client CPU median (ns)",
            "Server CPU median (ns)",
            "TCP connect median (ns)",
            "Notes",
        ],
        rows,
        empty="No groups in this scenario.",
    )


def _tls_bytes_table(groups: Mapping[str, Any], sid: str, run_dir: pathlib.Path | None) -> str:
    rows = []
    for group, ginfo in groups.items():
        sc = (ginfo.get("scenarios") or {}).get(sid)
        if not isinstance(sc, Mapping):
            continue
        b = sc.get("bytes") if isinstance(sc.get("bytes"), Mapping) else {}
        src = (sc.get("source_files") or {}).get("client_timing")
        group_cell = _artifact_link(run_dir, src, group) if src else _cell(group)
        rows.append(
            [
                group_cell,
                _cell(b.get("scope")),
                _fmt_cost(b.get("handshake_wire_bytes_median")),
                _fmt_cost(b.get("handshake_message_bytes_median")),
                _fmt_cost(b.get("clienthello_bytes_median")),
                _fmt_int(b.get("wire_n")) if b.get("wire_n") is not None else DASH,
                _fmt_int(b.get("message_n")) if b.get("message_n") is not None else DASH,
            ]
        )
    return _table(
        [
            "Group",
            "Bytes scope",
            "Wire bytes median (B)",
            "Handshake message bytes median (B)",
            "ClientHello bytes median (B)",
            "Wire n",
            "Message n",
        ],
        rows,
        empty="No groups in this scenario.",
    )


def _tls_errors_table(groups: Mapping[str, Any], sid: str) -> str:
    rows = []
    for group, ginfo in groups.items():
        sc = (ginfo.get("scenarios") or {}).get(sid)
        if not isinstance(sc, Mapping):
            continue
        err = sc.get("errors") if isinstance(sc.get("errors"), Mapping) else None
        rec = sc.get("records") if isinstance(sc.get("records"), Mapping) else None
        if err is None and rec is None:
            rows.append([_cell(group), DASH, DASH, DASH, DASH, DASH, DASH, DASH, DASH, DASH, DASH, DASH, DASH, _cell(sc.get("failure_reason"))])
            continue
        err = err or {}
        rec = rec or {}
        rows.append(
            [
                _cell(group),
                _fmt_int(rec.get("client")),
                _fmt_int(rec.get("server")),
                _fmt_int(rec.get("warmup")),
                _fmt_int(rec.get("measured")),
                _fmt_int(err.get("total")),
                _fmt_int(err.get("failed")),
                _fmt_int(err.get("hrr")),
                _fmt_int(err.get("resumed")),
                _fmt_int(err.get("wrong_group")),
                _fmt_int(err.get("wrong_version")),
                _fmt_int(err.get("timeout")),
                _fmt_int(err.get("other")),
                _cell(sc.get("failure_reason")) if sc.get("failure_reason") else DASH,
            ]
        )
    return _table(
        [
            "Group",
            "Client records",
            "Server records",
            "Warmup attempts",
            "Valid measured",
            "Errors total",
            "failed",
            "hrr",
            "resumed",
            "wrong group",
            "wrong version",
            "timeout",
            "other",
            "Notes",
        ],
        rows,
        empty="No groups in this scenario.",
    )


def _tls_slowdown_table(groups: Mapping[str, Any], sid: str, baseline_group: str) -> str:
    rows = []
    for group, ginfo in groups.items():
        sl = (ginfo.get("slowdowns") or {}).get(sid)
        if not isinstance(sl, Mapping):
            continue
        note = sl.get("note") or ""
        if sl.get("bytes_scope"):
            scope_note = f"S_bytes scope={sl['bytes_scope']}"
            note = f"{note}; {scope_note}" if note else scope_note
        rows.append(
            [
                _cell(group),
                _fmt_ratio(sl.get("S_time")),
                _fmt_ratio(sl.get("S_time_delta")),
                _fmt_ratio(sl.get("S_cpu_client")),
                _fmt_ratio(sl.get("S_cpu_server")),
                _fmt_ratio(sl.get("S_bytes")),
                _fmt_ratio(sl.get("S_mem_peak_rss")),
                _fmt_ratio(sl.get("S_mem_heap")),
                _cell(sl.get("status")),
                _cell(note) if note else DASH,
            ]
        )
    return _table(
        [
            "Group",
            "S_time",
            "S_time_delta",
            "S_cpu_client",
            "S_cpu_server",
            "S_bytes",
            "S_mem_peak_rss",
            "S_mem_heap",
            "Status",
            "Note",
        ],
        rows,
        empty="No groups in this scenario.",
    )


def _section_tls(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 8. TLS results", ""]
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    tls = summary.get("tls") or {}
    groups = tls.get("groups") or {}
    scenario_order = tls.get("scenario_order") or list(((tls.get("rtt") or {}).keys()))
    baseline_group = tls.get("baseline_group") or "x25519"
    if not scenario_order:
        lines.append("_No TLS scenarios in this run._")
        lines.append("")
        return "\n".join(lines)
    if not groups:
        lines.append("_No TLS groups present in this run._")
        lines.append("")
        return "\n".join(lines)

    lines.append(
        "Client and server records are joined on `connection_index`; only valid measured pairs enter statistics. "
        "`n` is the number of valid measured handshakes. Slowdowns are ratios against baseline group "
        f"`{baseline_group}` measured in the same run/profile/scenario; `S_bytes` is scope-aware; `S_mem_peak_rss` is "
        "the server-side RSS peak ratio (client ratio retained in `summary.json`); `S_mem_heap` compares server-side "
        "per-handshake heap peak deltas from the 0 ms heap probe. Row status: `ok` when the five core ratios "
        "(`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) are computed; `not_computed` when a core "
        "ratio is missing/invalid; `failed` for failed groups/invalid baselines; `large_message` when the handshake "
        "needed extra RTT(s) at this scenario (all `S_*` null, measured timings still shown). `S_mem_peak_rss` / "
        "`S_mem_heap` are optional memory extras and may be null with a note without forcing `not_computed`."
    )
    lines.append("")

    for index, sid in enumerate(scenario_order, start=1):
        sc_groups = {g: gi for g, gi in groups.items() if sid in (gi.get("scenarios") or {})}
        rtt = (tls.get("rtt") or {}).get(sid) or {}
        actual = rtt.get("actual_rtt_ms") if isinstance(rtt.get("actual_rtt_ms"), Mapping) else {}
        lines.append(f"### 8.{index} Scenario `{sid}`")
        lines.append("")
        meta_bits = []
        if rtt.get("mode"):
            meta_bits.append(f"mode `{rtt.get('mode')}`")
        if rtt.get("configured_rtt_ms") is not None:
            meta_bits.append(f"configured RTT {_fmt_ms(rtt.get('configured_rtt_ms'))} ms")
        if actual.get("mean_ms") is not None:
            meta_bits.append(
                f"measured RTT mean {_fmt_ms(actual.get('mean_ms'))} ms "
                f"(min {_fmt_ms(actual.get('min_ms'))}, max {_fmt_ms(actual.get('max_ms'))}, n={_fmt_int(actual.get('count'))})"
            )
        if rtt.get("status"):
            meta_bits.append(f"RTT status `{rtt.get('status')}`")
        if rtt.get("reason"):
            meta_bits.append(f"reason: {rtt.get('reason')}")
        if meta_bits:
            lines.append("RTT: " + "; ".join(meta_bits) + ".")
            lines.append("")

        base_sc = (groups.get(baseline_group, {}).get("scenarios") or {}).get(sid)
        if base_sc is None:
            lines.append(f"> **⚠ BASELINE `{baseline_group}` is missing for scenario `{sid}`** — all `S_*` values are null.")
            lines.append("")
        elif base_sc.get("status") == "skipped" and (rtt.get("status") == "skipped" or (base_sc.get("failure_reason") or "").lower().startswith(("scenario skipped", "permission_denied"))):
            lines.append(
                f"Scenario `{sid}` was **skipped** at setup"
                + (f" ({_cell(base_sc.get('failure_reason'))})" if base_sc.get("failure_reason") else "")
                + ". No timings or slowdowns are available for this scenario; all `S_*` are null with `not_computed`."
            )
            lines.append("")
        elif base_sc.get("status") != "ok":
            lines.append(
                f"> **⚠ BASELINE FAILURE — `{baseline_group}` status `{base_sc.get('status')}` in scenario `{sid}`**"
                + (f": {_cell(base_sc.get('failure_reason'))}" if base_sc.get("failure_reason") else "")
                + ". All `S_*` values for this scenario are null and no slowdown claims may be made."
            )
            lines.append("")
        else:
            bc = base_sc.get("client") or {}
            lines.append(
                f"Baseline `{baseline_group}`: **ok**, {_fmt_int(bc.get('n'))} valid measured handshake(s), "
                f"client median {_fmt_ns(bc.get('median_ns'))} ns."
            )
            lines.append("")
        lm_groups = [
            g
            for g, gi in sc_groups.items()
            if ((gi.get("scenarios") or {}).get(sid) or {}).get("status") == "large_message"
        ]
        if lm_groups:
            lines.append(
                f"**Extra-RTT / large-message:** {len(lm_groups)} group(s) classified `large_message` at this "
                "scenario — the handshake completed but observed > threshold RTTs (large handshake flights; no HRR, "
                "one key share). Measured timings/bytes remain in the tables below; **no finite `S_*` ratios** are "
                "computed for these rows (slowdown status `large_message`, all `S_*` null). See §8."
                + str(len(scenario_order) + 1)
                + "."
            )
            lines.append("")

        lines.append("#### Handshake timing")
        lines.append("")
        lines.append(_tls_timing_table(sc_groups, sid, run_dir))
        lines.append("")
        lines.append("#### Bytes and errors")
        lines.append("")
        lines.append("**Bytes** (from valid measured handshakes; scopes are never mixed):")
        lines.append("")
        lines.append(_tls_bytes_table(sc_groups, sid, run_dir))
        lines.append("")
        lines.append("**Attempt accounting** (error buckets are mutually exclusive per `connection_index`):")
        lines.append("")
        lines.append(_tls_errors_table(sc_groups, sid))
        lines.append("")
        lines.append("#### Slowdowns")
        lines.append("")
        lines.append(_tls_slowdown_table(sc_groups, sid, baseline_group))
        lines.append("")
        lines.append(
            "`S_time_delta` may be negative when a group is faster than the baseline. `status=not_computed` means a "
            "core ratio (`S_time`, `S_time_delta`, `S_cpu_client`, `S_cpu_server`, `S_bytes`) is missing/invalid and "
            "the note lists it; `status=large_message` marks transport extra-RTT rows (all `S_*` null, no finite "
            "slowdown ratio per assignment); `S_mem_peak_rss`/`S_mem_heap` are optional memory extras and may be null "
            "with an explanatory note (e.g. 50 ms `S_mem_heap` — heap probe runs only at 0 ms) while the row stays `ok`."
        )
        lines.append("")

    # ---- extra-RTT / large-message classification summary ----------------
    lm_entries = tls.get("large_message") or []
    extra_cfg = tls.get("extra_rtt") if isinstance(tls.get("extra_rtt"), Mapping) else {}
    next_index = len(scenario_order) + 1
    lines.append(f"### 8.{next_index} Extra-RTT / large-message classification")
    lines.append("")
    cfg_bits = []
    if extra_cfg:
        cfg_bits.append(f"enabled={str(bool(extra_cfg.get('enabled'))).lower()}")
        cfg_bits.append(f"min_measured_rtt_ms={_fmt_ms(extra_cfg.get('min_measured_rtt_ms'))}")
        cfg_bits.append(f"threshold_rtt_multiple={_fmt_ratio(extra_cfg.get('threshold_rtt_multiple'), digits=2)}")
        cfg_bits.append(f"classification=`{extra_cfg.get('classification')}`")
    lines.append(
        "Rule (`analysis.extra_rtt`): for scenarios with a non-trivial measured RTT"
        + (" (" + ", ".join(cfg_bits) + ")" if cfg_bits else "")
        + ", `observed_rtts = median(client TLS handshake duration) / measured mean RTT`; if `observed_rtts > "
        "threshold`, the handshake completed but needed extra RTT(s), so the group/scenario is classified "
        "`large_message` and receives **no finite `S_*` ratios** for that scenario. At 0 ms RTT the test is "
        "inapplicable, so 0 ms slowdowns remain valid. HRR is separately forbidden (`hrr=0`) and never occurs here."
    )
    lines.append("")
    if not lm_entries:
        lines.append("No groups were classified `large_message` in this run.")
        lines.append("")
    else:
        flagged_obs = [e.get("observed_rtts") for e in lm_entries if _is_num(e.get("observed_rtts"))]
        non_flagged_obs: list[float] = []
        for g, gi in groups.items():
            for sid, sc in (gi.get("scenarios") or {}).items():
                if not isinstance(sc, Mapping) or sc.get("status") == "large_message":
                    continue
                obs = sc.get("observed_rtts")
                if _is_num(obs):
                    non_flagged_obs.append(float(obs))
        summary_bits = [f"{len(lm_entries)} group/scenario row(s) flagged `large_message`"]
        if flagged_obs:
            summary_bits.append(f"flagged observed_rtts range {_fmt_ratio(min(flagged_obs), digits=2)}–{_fmt_ratio(max(flagged_obs), digits=2)}")
        if non_flagged_obs:
            summary_bits.append(f"max non-flagged observed_rtts {_fmt_ratio(max(non_flagged_obs), digits=2)}")
        lines.append(
            ", ".join(summary_bits)
            + ". All flagged handshakes completed TLS 1.3 with no HRR, one supported group and one key share; the "
            "extra RTT is a transport/large-message effect (large ClientHello/ServerHello key-share and certificate "
            "flights, likely TCP segmentation / Nagle / delayed-ACK interactions), not a protocol retry. Per the "
            "assignment, a KEM needing extra RTT is recorded as `large_message` rather than given a finite slowdown."
        )
        lines.append("")
        rows = []
        for entry in lm_entries:
            segs = "/".join(
                [
                    _fmt_int(entry.get("tcp_segs_in_median")),
                    _fmt_int(entry.get("tcp_segs_out_median")),
                    _fmt_int(entry.get("tcp_segs_total_median")),
                ]
            )
            rows.append(
                [
                    _cell(entry.get("group")),
                    _code(entry.get("scenario")),
                    _fmt_ratio(entry.get("observed_rtts"), digits=2),
                    _fmt_ms(entry.get("measured_rtt_ms")),
                    _fmt_ms(entry.get("median_client_handshake_ms")),
                    _fmt_cost(entry.get("handshake_wire_bytes_median")),
                    _fmt_cost(entry.get("handshake_message_bytes_median")),
                    _fmt_cost(entry.get("clienthello_bytes_median")),
                    segs,
                    _cell(entry.get("classification")),
                    _cell(entry.get("reason")),
                ]
            )
        lines.append(
            _table(
                [
                    "Group",
                    "Scenario",
                    "observed_rtts",
                    "Measured RTT (ms)",
                    "Median client handshake (ms)",
                    "Wire bytes median (B)",
                    "Handshake msg bytes median (B)",
                    "ClientHello bytes median (B)",
                    "TCP segs in/out/total",
                    "Classification",
                    "Reason",
                ],
                rows,
            )
        )
        lines.append(
            "`observed_rtts`, bytes and TCP segment medians are retained in `summary.json` "
            "(`tls.large_message` and per-scenario `observed_rtts`/`extra_rtt`); raw per-handshake timings, bytes, CPU "
            "and `tcp_segs_*` are retained in the raw JSONL and in each scenario's `raw` arrays. Timing tables above "
            "still show the measured timings for these groups; their slowdown rows are `large_message` with all `S_*` "
            "null. Other groups at the same scenario keep finite core ratios."
        )
        lines.append("")
    return "\n".join(lines)


def _section_memory(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 9. Memory discussion", ""]
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    memory_tls = (summary.get("memory") or {}).get("tls") or {}
    groups = (summary.get("tls") or {}).get("groups") or {}

    lines.append(
        "Memory is reported in four distinct views that are intentionally not merged:\n\n"
        "1. **Static algorithm sizes** (bytes) — key/ciphertext/shared-secret lengths from algorithm definitions (§7.2).\n"
        "2. **Process RSS** (KiB) — whole-process resident memory including shared libraries, TLS contexts, "
        "allocator overhead and the dynamic loader; attributable only because each KEM algorithm and each TLS group "
        "ran in its own process (§7.4 and §9.1).\n"
        "3. **Heap probe** (bytes) — malloc-family allocations around a single KEM call / TLS handshake measured with "
        "`libmemcount` LD_PRELOAD; single-threaded, heap-only, initialization allocations are baseline (§7.3 and §9.2). "
        "Probe records are `timing_instrumented=true` and are excluded from all timing statistics.\n"
        "4. **Long-run RSS trend** (KiB/handshake) — per-handshake `rss_kib` trace at 0 ms plus process "
        "baseline/peak/end, used to check for monotonic growth over many handshakes (§9.3).\n\n"
        "Heap probes and long-run traces were run in the 0 ms scenario; they are not attributed to 50 ms scenario "
        "slowdowns. Absolute memory numbers are only comparable within the same profile/data class and run."
    )
    lines.append("")

    # 9.1 TLS process RSS
    lines.append("### 9.1 TLS process RSS")
    lines.append("")
    rows = []
    for group, entry in memory_tls.items():
        if not isinstance(entry, Mapping):
            continue
        for role in ("server", "client"):
            rss = entry.get(role)
            if not isinstance(rss, Mapping):
                continue
            src = rss.get("source_file")
            rows.append(
                [
                    _cell(group),
                    _cell(role),
                    _cell(rss.get("origin")),
                    _cell(entry.get("scenario")),
                    ("true" if rss.get("valid") is True else ("false" if rss.get("valid") is False else DASH)),
                    _fmt_cost(rss.get("rss_baseline_kib")),
                    _fmt_cost(rss.get("rss_peak_kib")),
                    _fmt_cost(rss.get("rss_end_kib")),
                    _fmt_cost(rss.get("rss_delta_peak_kib")),
                    _fmt_cost(rss.get("rss_delta_end_kib")),
                    _artifact_link(run_dir, src, src) if src else DASH,
                ]
            )
    if rows:
        lines.append(
            _table(
                [
                    "Group",
                    "Role",
                    "Origin",
                    "Scenario",
                    "RSS valid",
                    "Baseline (KiB)",
                    "Peak (KiB)",
                    "End (KiB)",
                    "Delta peak (KiB)",
                    "Delta end (KiB)",
                    "Source",
                ],
                rows,
            )
        )
        lines.append("")
        lines.append(
            "`Origin` is `heap_probe_process` (preferred), else `timing_process`, else `long_run_process`. "
            "TLS processes always run a single group, so RSS is attributable to the group; shared library and "
            "provider initialization are part of the baseline, not per-handshake memory. RSS values differ from "
            "heap deltas by orders of magnitude because of shared libraries and TLS/provider state."
            " Peak RSS comes from `/proc/self/status` `VmHWM` (fallback `ru_maxrss`); the process JSON "
            "`rss.source` string records the actual source and WSL2's inherited-`ru_maxrss` caveat is avoided."
        )
        lines.append("")
    else:
        lines.append("_No TLS process RSS data available in this run._")
        lines.append("")

    # 9.2 per-handshake heap probe
    lines.append("### 9.2 TLS per-handshake heap probe")
    lines.append("")
    rows = []
    for group, entry in memory_tls.items():
        single = entry.get("single_handshake") if isinstance(entry, Mapping) else None
        if not isinstance(single, Mapping):
            continue
        errors = single.get("errors") if isinstance(single.get("errors"), Mapping) else {}
        for role in ("server", "client"):
            heap = single.get(role)
            if not isinstance(heap, Mapping):
                continue
            src = (single.get("source_files") or {}).get(role)
            rows.append(
                [
                    _cell(group),
                    _cell(role),
                    _fmt_int(heap.get("n")),
                    _fmt_cost(heap.get("heap_baseline_bytes")),
                    _fmt_cost(heap.get("heap_peak_bytes")),
                    _fmt_cost(heap.get("heap_peak_delta_bytes")),
                    _fmt_cost(heap.get("heap_alloc_bytes_total")),
                    _fmt_cost(heap.get("heap_alloc_count")),
                    _fmt_cost(heap.get("heap_live_bytes_after")),
                    _fmt_int(errors.get("total")) if errors.get("total") is not None else DASH,
                    _artifact_link(run_dir, src, src) if src else DASH,
                ]
            )
    if rows:
        lines.append(
            _table(
                [
                    "Group",
                    "Role",
                    "n",
                    "Heap baseline (B)",
                    "Heap peak (B)",
                    "Heap peak delta (B)",
                    "Alloc total (B)",
                    "Alloc count",
                    "Live after (B)",
                    "Excluded attempts",
                    "Source",
                ],
                rows,
            )
        )
        lines.append("")
        lines.append(
            "Scope: " + HEAP_ALLOC_SCOPE_TEXT + " Server and client are joined on `connection_index`; both sides must be "
            "valid, `phase=measure`, `ok`, and `timing_instrumented=true`. Warmup and invalid attempts are excluded and "
            "counted in `Excluded attempts` / `errors`. `heap_peak_delta_bytes` is the S_mem_heap numerator; "
            "client-side ratios are retained in `summary.json`."
        )
        lines.append("")
    else:
        lines.append("_No TLS heap-probe data available in this run (0 ms heap probe not run or produced no valid pairs)._")
        lines.append("")
    probe_issues: list[tuple[str, str]] = []
    for group, entry in memory_tls.items():
        single = entry.get("single_handshake") if isinstance(entry, Mapping) else None
        if not isinstance(single, Mapping):
            continue
        msgs: list[str] = []
        if single.get("failure"):
            msgs.append(str(single["failure"]))
        for msg in single.get("error_messages") or []:
            if str(msg) not in msgs:
                msgs.append(str(msg))
        if msgs:
            probe_issues.append((str(group), "; ".join(msgs)))
    if probe_issues:
        lines.append("**Heap probe issues**")
        lines.append("")
        lines.append(_table(["Group", "Issue"], [[_code(group), _cell(text)] for group, text in probe_issues]))
        lines.append("")

    # 9.3 long-run RSS trend
    lines.append("### 9.3 Long-run RSS trend (0 ms, per-handshake trace)")
    lines.append("")
    # Prefer dedicated long-run traces; the timing-run rss_kib fallback is only
    # tabulated here when no long-run trace exists (or separately noted).
    long_rows: list[list[Any]] = []
    fallback_rows: list[list[Any]] = []
    long_obs: list[tuple[str, str, Any, Any]] = []
    fallback_groups: list[str] = []
    for group, entry in memory_tls.items():
        trend = entry.get("rss_trend") if isinstance(entry, Mapping) else None
        if not isinstance(trend, Mapping):
            continue
        proc = trend.get("process") if isinstance(trend.get("process"), Mapping) else {}
        is_long = trend.get("source") == "long_run"
        if not is_long:
            fallback_groups.append(group)
        for role in ("server", "client"):
            tr = trend.get(role)
            if not isinstance(tr, Mapping) or not tr.get("n"):
                continue
            p = proc.get(role) if isinstance(proc.get(role), Mapping) else {}
            src = (trend.get("source_files") or {}).get(role)
            row = [
                _cell(group),
                _cell(role),
                _cell(trend.get("scenario")),
                _cell(trend.get("source")),
                _fmt_int(tr.get("n")),
                _fmt_cost(tr.get("first_kib")),
                _fmt_cost(tr.get("last_kib")),
                _fmt_cost(tr.get("max_kib")),
                _fmt_cost(tr.get("delta_kib")),
                _fmt_pct(tr.get("retained_percent")),
                _fmt_ratio(tr.get("slope_kib_per_connection"), digits=4),
                _fmt_cost(p.get("baseline_kib")),
                _fmt_cost(p.get("peak_kib")),
                _fmt_cost(p.get("end_kib")),
                _artifact_link(run_dir, src, src) if src else DASH,
            ]
            (long_rows if is_long else fallback_rows).append(row)
            if is_long:
                long_obs.append((group, role, tr.get("delta_kib"), tr.get("retained_percent")))
    rows = long_rows if long_rows else fallback_rows
    if rows:
        lines.append(
            _table(
                [
                    "Group",
                    "Role",
                    "Scenario",
                    "Source",
                    "Trace n",
                    "First (KiB)",
                    "Last (KiB)",
                    "Max (KiB)",
                    "Delta (KiB)",
                    "Retained %",
                    "Slope (KiB/handshake)",
                    "Process baseline (KiB)",
                    "Process peak (KiB)",
                    "Process end (KiB)",
                    "Source file",
                ],
                rows,
            )
        )
        lines.append("")
        lines.append(
            "`Source=long_run` is the dedicated 0 ms long-run trace; `Source=timing_rss_trace` is the fallback when no "
            "long-run trace exists and the timing run recorded `rss_kib`. Trend statistics use valid measured records; "
            "`Delta = last - first`, `Retained % = Delta/first`, and the slope is an ordinary least-squares fit over "
            "the per-handshake index. A small or zero slope indicates a stable RSS; a large positive slope with high "
            "retention points to growth over the run. Process baseline/peak/end come from the long-run process JSON "
            "(or the timing process JSON for the `timing_rss_trace` fallback)."
        )
        lines.append("")
        if long_rows and fallback_groups:
            lines.append(
                f"_Note:_ {len(fallback_groups)} group(s) without a dedicated long-run trace have only the shorter "
                "timing-run `rss_kib` fallback (source `timing_rss_trace`); it is retained in `summary.json` "
                "(`memory.tls.<group>.rss_trend`) and in `summary.csv` as `memory.timing_rss.*`, but is omitted from "
                "this table to avoid conflating a short timing trace with the long-run trend."
            )
            lines.append("")
        # Factual observations computed from the displayed traces.
        all_deltas = long_obs if long_rows else [
            (row[0], row[1], row[8], row[9]) for row in fallback_rows
        ]
        if all_deltas and all(_is_num(item[2]) for item in all_deltas):
            max_item = max(all_deltas, key=lambda item: item[2])
            min_item = min(all_deltas, key=lambda item: item[2])
            lines.append(
                f"Observed long-run RSS change ranges from {_fmt_cost(min_item[2])} KiB "
                f"(`{min_item[0]}` {min_item[1]}) to {_fmt_cost(max_item[2])} KiB "
                f"(`{max_item[0]}` {max_item[1]}) across the displayed traces. "
                "These are observed trace deltas for this run only."
            )
            lines.append("")
    else:
        lines.append("_No long-run RSS trace data available in this run (0 ms long-run not run or produced no valid records)._")
        lines.append("")
    trend_issues: list[tuple[str, str]] = []
    for group, entry in memory_tls.items():
        trend = entry.get("rss_trend") if isinstance(entry, Mapping) else None
        if isinstance(trend, Mapping) and trend.get("failure"):
            trend_issues.append((str(group), str(trend["failure"])))
    if trend_issues:
        lines.append("**Long-run RSS issues**")
        lines.append("")
        lines.append(_table(["Group", "Issue"], [[_code(group), _cell(text)] for group, text in trend_issues]))
        lines.append("")

    # 9.4 KEM memory summary
    lines.append("### 9.4 KEM memory summary")
    lines.append("")
    kem_algos = (summary.get("kem") or {}).get("algorithms") or {}
    with_rss = [a for a, i in kem_algos.items() if isinstance((i.get("memory") or {}).get("process"), Mapping)]
    with_probe = [a for a, i in kem_algos.items() if (i.get("memory") or {}).get("operations")]
    lines.append(
        f"KEM process RSS is available for {len(with_rss)} algorithm(s) and heap-probe data for {len(with_probe)} "
        "algorithm(s); static sizes are listed in §7.2. Heap deltas (bytes) are the per-operation allocations inside "
        "the KEM call, process RSS (KiB) is the whole single-algorithm process, and static sizes are algorithm "
        "constants — see the corresponding tables for the actual values."
    )
    lines.append("")
    probe_issues = []
    for alg, info in kem_algos.items():
        probe = (info.get("memory") or {}).get("probe") or {}
        errs = probe.get("errors") or []
        if errs or (info.get("raw_timing_source") and not probe.get("present")):
            if errs:
                probe_issues.append((alg, "; ".join(str(e) for e in errs[:3])))
            elif info.get("raw_timing_source"):
                probe_issues.append((alg, "heap probe file missing"))
    if probe_issues:
        lines.append("**KEM heap-probe issues**")
        lines.append("")
        lines.append(_table(["Algorithm", "Issue"], [[_code(a), _cell(t)] for a, t in probe_issues]))
        lines.append("")
    return "\n".join(lines)


HEAP_ALLOC_SCOPE_TEXT = (
    "per-handshake malloc-family heap allocations only (`libmemcount` LD_PRELOAD, single-threaded); "
    "initialization allocations before the marker are baseline, not per-handshake; `timing_instrumented=true` "
    "records are excluded from timing statistics."
)


def _section_perf(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 10. Performance counters (perf)", ""]
    perf = summary.get("perf") if isinstance(summary.get("perf"), Mapping) else {}
    available = perf.get("available")
    if available is True:
        counts = perf.get("counts") if isinstance(perf.get("counts"), Mapping) else {}
        lines.append("`perf` hardware counters were recorded (optional; TLS CPU time remains the primary CPU metric).")
        lines.append("")
        if counts:
            rows = []
            for alg, entry in counts.items():
                if not isinstance(entry, Mapping):
                    continue
                rows.append(
                    [
                        _code(alg),
                        _fmt_int(entry.get("cycles")),
                        _fmt_int(entry.get("instructions")),
                        _artifact_link(ctx.get("run_dir"), (perf.get("logs") or [None])[0], "perf log") if perf.get("logs") else DASH,
                    ]
                )
            lines.append(_table(["Algorithm", "Cycles", "Instructions", "Log"], rows))
            lines.append("")
        else:
            logs = perf.get("logs") or []
            lines.append("Raw perf logs: " + (", ".join(_artifact_link(ctx.get("run_dir"), p, p) for p in logs) if logs else DASH) + ".")
            lines.append("")
        if perf.get("reason"):
            lines.append(f"Note: {_cell(perf.get('reason'))}")
            lines.append("")
    else:
        reason = perf.get("reason") or "perf was not available or not attempted"
        lines.append(f"`perf` hardware counters are **unavailable** for this run: {_cell(reason)}.")
        lines.append("")
        lines.append(
            "No cycle/instruction counts are reported and none were fabricated. This does not affect timing stats or "
            "TLS CPU metrics; `perf` is an optional enhancement and its unavailability is a documented graceful "
            "degradation (common in WSL2 where matching `linux-tools` are unavailable)."
        )
        lines.append("")
    return "\n".join(lines)


def _section_limitations(summary: Mapping[str, Any]) -> str:
    data_class = summary.get("data_class") or "unknown"
    formal = summary.get("formal_data") is True and data_class == "formal"
    lines = ["## 11. Limitations", ""]
    items = []
    if not formal:
        items.append(
            f"**Non-formal environment:** data class `{data_class}`, environment `{summary.get('environment_class') or 'unknown'}`. "
            "Virtualised/WSL2/container/Windows results are development validation only and are not comparable to "
            "formal bare-metal/VM measurements."
        )
    items.extend(
        [
            "**Pinned pre-release toolchain:** OpenSSL 3.2.0-alpha2, liboqs 0.7.2, oqs-provider 0.4.0. Kyber is round-3 "
            "Kyber, not FIPS-203 ML-KEM; HQC/BIKE are round-3-era versions. Results do not characterize current "
            "standardised algorithms or newer provider implementations.",
            "**TLS scope:** TLS 1.3 only, fixed cipher suite `TLS_AES_128_GCM_SHA256`, fixed ECDSA P-256 self-signed "
            "certificate and `ecdsa_secp256r1_sha256` signature, one target group per invocation, single serial "
            "connection per handshake, no client auth, no resumption/tickets/early data. Signature, record-layer and "
            "application-data costs are out of scope; only key establishment/handshake is measured.",
            "**RTT scenarios:** `rtt_0ms` is loopback with measured actual RTT; `rtt_50ms` uses isolated netns/veth + "
            "netem where available. Netem delay accuracy, scheduler/CPU frequency effects and virtualisation add "
            "variance; actual RTT and tolerance are recorded and shown above. A skipped scenario is never fabricated.",
            "**CPU affinity / host state:** client/server pinning is recorded from process JSON and metadata; if CPUs "
            "were unavailable or unpinned, a warning is recorded. Frequency scaling, SMT siblings, background load and "
            "governor state are not fully controlled.",
            "**Heap probe:** `libmemcount` covers malloc-family heap allocations only, in a single-threaded LD_PRELOAD "
            "process; stack, mmap/other allocators, shared-library data, kernel memory and provider-internal caches "
            "outside the window are not counted. Initialization before the measurement marker is baseline. Probe timings "
            "are instrumented and excluded from timing stats.",
            "**RSS attribution:** process RSS includes shared libraries and runtime; valid only for single-algorithm / "
            "single-group processes (recorded via `rss.valid`). Peak RSS is read from `/proc/self/status` `VmHWM` "
            "(falling back to `getrusage` `ru_maxrss` when `VmHWM` is unavailable) because WSL2/container kernels can "
            "inherit `ru_maxrss` across fork+exec and over-report child peaks; the actual source is recorded in process "
            "JSON `rss.source`. RSS peak/deltas are coarse (KiB, page granularity) and depend on allocator behaviour "
            "and environment setup.",
            "**Long-run RSS:** per-handshake `rss_kib` trace at 0 ms; short traces or allocator caching can mask slow "
            "growth. Slope is a simple least-squares fit, not a leak detector; slope/retained values are descriptive.",
            "**Failure semantics:** only valid measured handshakes enter timing/bytes/CPU stats; HRR, resumption, wrong "
            "group/version, timeouts and check failures are excluded and counted. Failed or skipped groups never receive "
            "finite slowdowns. Error buckets are mutually exclusive per `connection_index` with priority "
            "timeout → HRR → resumed → wrong group → wrong version → failed → other.",
            "**Extra-RTT / large-message classification:** at scenarios with measured RTT ≥ `min_measured_rtt_ms` "
            "(5 ms) a handshake whose client median exceeds `threshold_rtt_multiple` (1.5) × measured RTT is classified "
            "`large_message` and receives no finite slowdown ratio at that scenario. The pattern is a transport/large-"
            "message effect (large handshake flights; likely TCP segmentation, Nagle and delayed-ACK interactions) — "
            "TLS 1.3 completed with no HRR and one key share. The 1.5× threshold cleanly separated the observed "
            "clusters in this run (see §8.3), but it is a heuristic: boundary groups or different RTT settings/TCP "
            "stacks could shift observed_rtts; raw timings, bytes and TCP statistics are retained for recomputation, "
            "and the 0 ms scenario remains valid for all groups because the test is inapplicable there.",
            "**Statistics:** R7 linear-interpolation quantiles over the measured samples; adaptive sampling bounded by "
            "iterations/time budget. Small n (especially after exclusions) makes p99/mean unstable; n is always reported. "
            "No confidence intervals or significance tests are computed.",
            "**Baseline and isolation:** slowdown ratios are only meaningful within this run/profile/scenario against "
            "its own baseline group. P-256 is a secondary baseline, not the denominator. Absolute times from different "
            "profiles/data classes are never combined.",
            "**`perf`:** optional hardware counters; unavailable in this run if reported above. TLS CPU time is the "
            "primary CPU metric.",
        ]
    )
    for item in items:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def _section_figures(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 12. Figures", ""]
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    figures = ctx.get("figures") or []
    enabled = ctx.get("figures_enabled", True)
    ok = [f for f in figures if f.get("status") == "ok" and f.get("path")]
    skipped = [f for f in figures if f.get("status") == "skipped"]
    errored = [f for f in figures if f.get("status") == "error"]
    if ok:
        captions = {
            "kem_timing": "KEM per-operation median duration (ns, log scale).",
            "kem_memory": "KEM memory views separated: static sizes, per-operation heap peak delta, process RSS delta.",
            "tls_timing": "TLS handshake duration (client median/p95 and server median) per group, log scale; "
            "`*` marks large_message/extra-RTT groups (timings shown, no finite slowdown).",
            "tls_slowdowns": "TLS slowdown ratios vs baseline per group (S_time; CPU/bytes; RSS/heap where available); "
            "large_message/extra-RTT groups are excluded (no finite S_*).",
            "tls_memory": "TLS process RSS peak and per-handshake heap peak delta per group.",
            "tls_rss_trend": "Long-run RSS trace per handshake (KiB) for server and client.",
        }
        for fig in ok:
            kind = fig.get("kind") or ""
            caption = captions.get(kind, kind)
            lines.append(f"- {_artifact_link(run_dir, fig.get('path'), fig.get('name') or fig.get('path'))} — {caption}")
        lines.append("")
        lines.append(
            "Every figure carries a data-class label; figures are generated only from this run's data and never merge "
            "profiles or data classes. KEM/timing plots use a log scale where noted. No figure is drawn for a scenario "
            "without valid measured data."
        )
        lines.append("")
    elif not enabled:
        existing = []
        if run_dir is not None and (run_dir / "figures").is_dir():
            existing = sorted(p.name for p in (run_dir / "figures").iterdir() if p.is_file())
        if existing:
            lines.append("Figures were not regenerated (`--no-figures`). Existing files in `figures/`:")
            lines.append("")
            for name in existing:
                lines.append(f"- {_artifact_link(run_dir, f'figures/{name}', name)}")
            lines.append("")
        else:
            lines.append("_Figures were not generated (`--no-figures`)._")
            lines.append("")
    else:
        if skipped or errored:
            lines.append("Figure generation was skipped or failed; see reasons below. The report text and tables are complete without figures.")
            lines.append("")
            for fig in skipped:
                lines.append(f"- `{fig.get('name') or fig.get('kind')}` skipped: {_cell(fig.get('reason'))}")
            for fig in errored:
                lines.append(f"- `{fig.get('name') or fig.get('kind') or 'figures'}` error: {_cell(fig.get('reason'))}")
            lines.append("")
        else:
            lines.append("_No figures were generated (no plottable data or matplotlib unavailable)._")
            lines.append("")
    return "\n".join(lines)


def _section_warnings(summary: Mapping[str, Any]) -> str:
    lines = ["## 13. Warnings", ""]
    warnings = summary.get("warnings") or []
    if not warnings:
        lines.append("No warnings were recorded during aggregation.")
        lines.append("")
        return "\n".join(lines)
    lines.append(f"{len(warnings)} warning(s) were recorded during aggregation (also in `summary.json` → `warnings`):")
    lines.append("")
    for warning in warnings:
        lines.append(f"- {_cell(warning)}")
    lines.append("")
    return "\n".join(lines)


def _section_artifacts(summary: Mapping[str, Any], ctx: Mapping[str, Any]) -> str:
    lines = ["## 14. Raw artifacts and reproducibility", ""]
    run_dir: pathlib.Path | None = ctx.get("run_dir")
    if run_dir is None:
        return "\n".join(lines + ["_Run directory path not available._", ""])
    candidates: list[tuple[str, str]] = [
        ("summary.json", "canonical structured summary (all stats, raw arrays, memory, warnings)"),
        ("summary.csv", "tidy long-format metrics table"),
        ("slowdowns.csv", "one row per group/scenario with S_* ratios and status"),
        ("metadata.json", "environment, toolchain, RTT actuals, selection, perf"),
        ("manifest.json", "raw file manifest (roles/hashes/counts)"),
        ("config.snapshot/bench.yaml", "config snapshot used for this run"),
        ("config.snapshot/bench.run-time.yaml", "verbatim run-time bench.yaml snapshot (before the analysis-policy update)"),
        ("config.snapshot/ANALYSIS_POLICY_NOTE.md", "post-run analysis-policy update note (provenance; raw untouched)"),
        ("config.snapshot/algorithms.yaml", "algorithm/group inventory snapshot"),
        ("config.snapshot/toolchains.yaml", "toolchain profile snapshot"),
        ("raw/kem", "raw KEM JSONL, process JSON, perf logs"),
        ("raw/tls", "raw TLS timing/heap_probe/long_run JSONL + process JSON per scenario/group"),
        ("raw/tls_memory", "legacy long-run RSS trace location (if present)"),
        ("logs", "run/discovery/netem logs"),
        ("figures", "generated figures"),
    ]
    rows = []
    for rel, description in candidates:
        target = run_dir / rel
        if target.exists():
            rows.append([_artifact_link(run_dir, rel, rel), _cell(description)])
    lines.append(_table(["Artifact", "Contents"], rows, empty="No artifacts found in the run directory."))
    lines.append("")
    overlay = (summary.get("analysis_policy") or {}).get("config_overlay") or {}
    if isinstance(overlay, Mapping) and overlay.get("applied"):
        lines.append(
            "**Analysis-policy overlay used for this re-aggregation:** the run-time config snapshot did not contain "
            f"`analysis.{', analysis.'.join(overlay.get('fields') or [])}`; the current repository `config/bench.yaml` "
            f"analysis block was applied for reporting only (repo sha256 `{overlay.get('repo_sha256')}`, snapshot "
            f"sha256 `{overlay.get('snapshot_bench_sha256')}`). Raw JSONL/process files and the run-time snapshot were "
            "not modified."
        )
        lines.append("")
    elif (run_dir / "config.snapshot" / "ANALYSIS_POLICY_NOTE.md").is_file():
        lines.append(
            "**Analysis-policy provenance:** the run-time config snapshot was superseded post-run by an analysis-policy "
            "update (see `config.snapshot/ANALYSIS_POLICY_NOTE.md` and metadata `post_run_analysis_policy_update`); raw "
            "data was not modified. This report was generated from raw data plus the updated analysis policy snapshot."
        )
        lines.append("")
    lines.append("**Reproduce this analysis** (raw files + config snapshots must be present):")
    lines.append("")
    lines.append("```bash")
    lines.append(f"PYTHONPATH=python python3 -m pqbench.analysis --run-dir {run_dir.name}")
    lines.append(f"# or: ./pqbench analyze --run-dir {run_dir.name}")
    lines.append("```")
    lines.append("")
    lines.append(
        "Raw JSONL, process JSON and logs are retained untouched by aggregation; `summary.json`, `summary.csv`, "
        "`slowdowns.csv`, `report.md` and `figures/` are regenerated deterministically from raw + config snapshots "
        "and metadata (only `generated_at_utc` and figure render metadata change)."
    )
    lines.append("")
    return "\n".join(lines)


def _section_footer(summary: Mapping[str, Any]) -> str:
    data_class = summary.get("data_class") or "unknown"
    formal = bool(summary.get("formal_data"))
    lines = [
        "---",
        "",
        f"*Generated by `pqbench.analysis` from raw data + metadata; schema `{summary.get('schema_version') or '1.0'}`. "
        f"Data class: `{data_class}` (formal_data={str(formal).lower()}), profile `{summary.get('profile') or 'unknown'}`, "
        f"run `{summary.get('run_id') or 'unknown'}`. Run id and generated-at timestamp: "
        f"`{summary.get('run_id') or 'unknown'}` / {summary.get('generated_at_utc') or DASH}.*",
        "",
    ]
    return "\n".join(lines)


# ===========================================================================
# Public API
# ===========================================================================

def build_report(
    summary: Mapping[str, Any],
    run_dir: Any = None,
    metadata: Mapping[str, Any] | None = None,
    figures: Sequence[Mapping[str, Any]] | None = None,
    figures_enabled: bool = True,
    config: Mapping[str, Any] | None = None,
    metadata_source: str | None = None,
    config_source: str | None = None,
    inventory_source: str | None = None,
) -> str:
    """Build the full Markdown report text for a run."""
    run_path = pathlib.Path(run_dir) if run_dir is not None else None
    meta = metadata if isinstance(metadata, Mapping) else {}
    ctx: dict[str, Any] = {
        "run_dir": run_path,
        "figures": list(figures or []),
        "figures_enabled": figures_enabled,
        "metadata_source": metadata_source,
        "config_source": config_source,
        "inventory_source": inventory_source,
    }
    parts = [
        _section_header(summary, ctx),
        _section_overview(summary, ctx),
        _section_environment(summary, meta, ctx),
        _section_toolchain(summary, ctx),
        _section_method(summary),
        _section_rtt(summary, ctx),
        _section_inventory(summary, ctx),
        _section_kem(summary, ctx),
        _section_tls(summary, ctx),
        _section_memory(summary, ctx),
        _section_perf(summary, ctx),
        _section_limitations(summary),
        _section_figures(summary, ctx),
        _section_warnings(summary),
        _section_artifacts(summary, ctx),
        _section_footer(summary),
    ]
    return "\n".join(parts).rstrip() + "\n"


# Convenience alias used by some callers/tests.
generate_report = build_report

__all__ = ["build_report", "generate_report", "DASH"]
