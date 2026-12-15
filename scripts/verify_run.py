#!/usr/bin/env python3
"""Independent acceptance verifier for a benchmark run directory.

This script intentionally re-implements the small statistical formulas instead
of importing the aggregator, so it can catch aggregation bugs. It checks:

  * run directory completeness and data classification
  * inventory coverage and visible failures
  * KEM correctness records and memory/sample presence
  * TLS invariants on valid handshakes (TLS 1.3, no resume, no HRR, target group,
    single key share, fixed cipher, cert verification, wire bytes positive)
  * independent recomputation of medians and slowdown ratios from raw JSONL
  * no finite slowdown for failed groups

Usage:
  python3 scripts/verify_run.py results/<run-id> [--json]

Exit code 0 if all hard checks pass, 1 otherwise. Warnings do not fail.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

try:
    import yaml
except Exception:  # pragma: no cover
    yaml = None


class Checker:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.passed: list[str] = []

    def ok(self, msg: str) -> None:
        self.passed.append(msg)

    def fail(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def check(self, cond: bool, msg: str) -> bool:
        if cond:
            self.ok(msg)
        else:
            self.fail(msg)
        return cond


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                # A malformed line is a hard problem in raw data; surface it.
                raise ValueError(f"malformed JSONL in {path}:{i}")
    return rows


def quantile_r7(values: list[float], p: float) -> float:
    xs = sorted(float(v) for v in values)
    n = len(xs)
    if n == 0:
        return math.nan
    h = (n - 1) * p
    lo = math.floor(h)
    hi = math.ceil(h)
    if lo == hi:
        return xs[lo]
    return xs[lo] + (h - lo) * (xs[hi] - xs[lo])


def median_r7(values: list[float]) -> float:
    return quantile_r7(values, 0.5)


def approx(a, b, rel=1e-6, abs_tol=1e-9) -> bool:
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= max(abs_tol, rel * max(abs(float(a)), abs(float(b))))


def as_float(x):
    try:
        if x is None or isinstance(x, bool):
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except Exception:
        return None


def verify(run_dir: Path) -> Checker:
    c = Checker()
    if not run_dir.is_dir():
        c.fail(f"run directory does not exist: {run_dir}")
        return c

    # ---- required top-level artifacts ------------------------------------
    required = [
        "metadata.json",
        "summary.json",
        "summary.csv",
        "slowdowns.csv",
        "report.md",
        "raw",
        "logs",
    ]
    for name in required:
        c.check((run_dir / name).exists(), f"run artifact present: {name}")

    metadata = {}
    summary = {}
    try:
        metadata = load_json(run_dir / "metadata.json")
        c.ok("metadata.json parses as JSON")
    except Exception as exc:
        c.fail(f"metadata.json unreadable: {exc}")
    try:
        summary = load_json(run_dir / "summary.json")
        c.ok("summary.json parses as JSON")
    except Exception as exc:
        c.fail(f"summary.json unreadable: {exc}")

    # ---- data classification ---------------------------------------------
    env_class = metadata.get("environment_class") or metadata.get("environment", {}).get("class")
    data_class = metadata.get("data_class")
    formal = metadata.get("formal_data")
    c.check(env_class is not None, "metadata records environment_class")
    c.check(data_class is not None, "metadata records data_class")
    c.check(isinstance(formal, bool), "metadata records boolean formal_data")
    if env_class in {"wsl2", "container", "windows-dev", "unknown"}:
        c.check(formal is False, f"formal_data=false for non-formal environment ({env_class})")
        c.check(
            data_class in {"development-validation", "validation", "dev-validation"},
            f"data_class is a development/validation class for {env_class}",
        )
        if formal:
            c.fail("WSL2/container data was marked formal")
    for key in ("profile", "run_id", "toolchain", "scenarios"):
        if key not in metadata:
            c.warn(f"metadata missing optional key: {key}")

    # RTT actual measurement must be recorded truthfully.
    scenarios = metadata.get("scenarios") or metadata.get("scenario") or []
    if isinstance(scenarios, dict):
        scenario_items = list(scenarios.items())
    else:
        scenario_items = [(s.get("id"), s) for s in scenarios if isinstance(s, dict)]
    seen_rtt = {}
    for sid, s in scenario_items:
        if not isinstance(s, dict):
            continue
        rtt = s.get("rtt_actual") or s.get("rtt_measured") or s.get("actual_rtt")
        if sid:
            seen_rtt[sid] = rtt
        if s.get("mode") == "netem_netns":
            if s.get("status") == "skipped":
                c.check(rtt in (None, {}), f"{sid}: skipped netem scenario has no fabricated RTT")
                c.warn(f"{sid}: RTT scenario skipped: {s.get('reason') or s.get('skip_reason')}")
            else:
                c.check(rtt not in (None, {}), f"{sid}: actual RTT measured and recorded")
                if isinstance(rtt, dict):
                    avg = as_float(rtt.get("avg_ms") or rtt.get("mean_ms"))
                    configured = as_float(s.get("configured_rtt_ms") or 50)
                    tol = as_float(s.get("tolerance_ms") or 10) or 10
                    if avg is not None and configured is not None:
                        c.check(abs(avg - configured) <= tol,
                                f"{sid}: measured RTT {avg:.2f} ms within {tol} ms of configured {configured} ms")
    if not seen_rtt:
        c.warn("no RTT scenario measurements found in metadata")

    # ---- config snapshots / inventory ------------------------------------
    snap_dir = run_dir / "config.snapshot"
    inventory = {}
    inv_path = None
    for cand in (snap_dir / "algorithms.yaml", run_dir / "config.snapshot" / "algorithms.json", run_dir / "config.snapshot" / "algorithms.yml"):
        if cand.exists():
            inv_path = cand
            break
    if inv_path is not None and yaml is not None:
        try:
            inventory = yaml.safe_load(inv_path.read_text(encoding="utf-8")) or {}
            c.ok(f"inventory snapshot parses: {inv_path.name}")
        except Exception as exc:
            c.fail(f"inventory snapshot unreadable: {exc}")
    else:
        c.warn("no algorithms inventory snapshot found in config.snapshot/")
    inv_kems = inventory.get("kems") or inventory.get("algorithms") or []
    inv_groups = inventory.get("tls_groups") or inventory.get("groups") or []
    if isinstance(inv_kems, dict):
        inv_kems = [dict(v, name=k) for k, v in inv_kems.items()]
    if isinstance(inv_groups, dict):
        inv_groups = [dict(v, group=k) for k, v in inv_groups.items()]
    c.check(len(inv_kems) > 0, f"inventory lists KEM algorithms ({len(inv_kems)})")
    c.check(len(inv_groups) > 0, f"inventory lists TLS groups ({len(inv_groups)})")

    # ---- KEM raw, correctness, coverage ----------------------------------
    kem_summary = (summary.get("kem") or {}).get("algorithms") or {}
    raw_kem = run_dir / "raw" / "kem"
    kem_dirs = sorted(p.name for p in raw_kem.iterdir() if p.is_dir()) if raw_kem.is_dir() else []
    c.check(len(kem_dirs) > 0, f"KEM raw directories present ({len(kem_dirs)})")
    validation_ok = 0
    validation_bad = 0
    kem_ops_ok = 0
    for adir in kem_dirs:
        timing_path = raw_kem / adir / "timing.jsonl"
        if not timing_path.exists():
            c.fail(f"KEM {adir}: missing timing.jsonl")
            continue
        rows = load_jsonl(timing_path)
        if not rows:
            c.fail(f"KEM {adir}: empty timing.jsonl")
            continue
        vals = [r for r in rows if r.get("record_type") == "validation"]
        for v in vals:
            checks = v.get("checks") or {}
            ss = checks.get("ss_equal") if isinstance(checks, dict) else None
            if v.get("ok") is True and (ss is True or ss is None):
                validation_ok += 1
            else:
                validation_bad += 1
        samples = [r for r in rows if r.get("record_type") == "sample"]
        measured = [r for r in samples if r.get("phase") == "measure" and r.get("ok") is True]
        ops = {r.get("operation") for r in measured}
        if measured:
            kem_ops_ok += 1
        if not measured:
            c.fail(f"KEM {adir}: no valid measured samples")
        for r in measured:
            if r.get("checks", {}).get("ss_equal") is False:
                c.fail(f"KEM {adir}: measured sample with ss_equal=false")
        if len(ops) < 3:
            c.warn(f"KEM {adir}: measured operations = {sorted(x for x in ops if x)}")
        if not (raw_kem / adir / "timing.process.json").exists():
            c.fail(f"KEM {adir}: missing timing.process.json")
        mem_path = raw_kem / adir / "memory.jsonl"
        if mem_path.exists():
            mrows = load_jsonl(mem_path)
            mvals = [r for r in mrows if r.get("record_type") == "sample" and r.get("phase") == "measure" and r.get("ok") is True]
            for r in mvals:
                if "heap_peak_delta_bytes" not in r:
                    c.fail(f"KEM {adir}: memory sample missing heap fields")
                    break
                if r.get("timing_instrumented") is not True:
                    c.warn(f"KEM {adir}: memory sample not marked timing_instrumented")
                    break
    c.check(validation_bad == 0, "all KEM validation records pass shared-secret checks")
    c.check(validation_ok > 0, f"KEM validation records present and passing ({validation_ok})")
    if inv_kems:
        missing = [k.get("name") for k in inv_kems if k.get("name") not in summary_kem_names(kem_summary)]
        if missing:
            c.fail(f"KEM algorithms missing from summary: {missing[:10]}{'...' if len(missing) > 10 else ''}")
        else:
            c.ok(f"all inventory KEMs represented in summary ({len(inv_kems)})")
    families = {str(k.get("family")) for k in inv_kems}
    c.check("lattice" in families and "code" in families, "inventory contains lattice and code KEM families")
    # Classic McEliece must be present in KEM inventory and not TLS-exposed.
    mc = [k for k in inv_kems if "mceliece" in str(k.get("name", "")).lower()]
    c.check(len(mc) >= 1, "Classic McEliece KEMs present in KEM inventory")
    for k in mc:
        if k.get("tls_group") or k.get("tls_status") in {"ok", "available"}:
            c.fail(f"Classic McEliece unexpectedly marked TLS-available: {k.get('name')}")

    # ---- TLS raw, invariants, coverage -----------------------------------
    tls_summary = summary.get("tls") or {}
    tls_groups_summary = tls_summary.get("groups") or {}
    baseline_group = tls_summary.get("baseline_group") or (summary.get("analysis") or {}).get("baseline_group") or "x25519"
    raw_tls = run_dir / "raw" / "tls"
    scenarios_raw = sorted(p.name for p in raw_tls.iterdir() if p.is_dir()) if raw_tls.is_dir() else []
    c.check(len(scenarios_raw) > 0, f"TLS raw scenarios present: {scenarios_raw}")
    valid_pairs: dict[tuple[str, str], list[dict]] = {}
    tls_bad_reason: list[str] = []
    for scen in scenarios_raw:
        for gdir in sorted((raw_tls / scen).iterdir()):
            if not gdir.is_dir():
                continue
            cpath = gdir / "timing.client.jsonl"
            spath = gdir / "timing.server.jsonl"
            if not cpath.exists() or not spath.exists():
                c.fail(f"TLS {scen}/{gdir.name}: missing client/server timing JSONL")
                continue
            crows = load_jsonl(cpath)
            srows = load_jsonl(spath)
            if not crows or not srows:
                c.fail(f"TLS {scen}/{gdir.name}: empty client/server raw")
                continue
            if not (gdir / "timing.client.process.json").exists() or not (gdir / "timing.server.process.json").exists():
                c.fail(f"TLS {scen}/{gdir.name}: missing process JSON")
            smap = {}
            for r in srows:
                if r.get("record_type", "sample") == "sample":
                    smap[(r.get("connection_index"), r.get("phase"))] = r
            for r in crows:
                if r.get("record_type", "sample") != "sample":
                    continue
                if r.get("phase") != "measure":
                    continue
                s = smap.get((r.get("connection_index"), r.get("phase")))
                if r.get("ok") is True and s is not None and s.get("ok") is True:
                    valid_pairs.setdefault((scen, gdir.name), []).append({"c": r, "s": s})
                # invariants only on records claiming success
                if r.get("ok") is True:
                    if r.get("tls_version") not in ("TLSv1.3", "TLS1.3"):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: version={r.get('tls_version')}")
                    if r.get("session_reused") not in (0, False):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: resumed")
                    if r.get("hrr") not in (0, False):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: HRR")
                    if r.get("cipher_suite") not in (None, "TLS_AES_128_GCM_SHA256"):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: cipher={r.get('cipher_suite')}")
                    if r.get("negotiated_group") not in (None, gdir.name):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: negotiated={r.get('negotiated_group')}")
                    if r.get("client_key_shares") not in (None, 1):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: client_key_shares={r.get('client_key_shares')}")
                    if r.get("server_key_shares") not in (None, 1):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: server_key_shares={r.get('server_key_shares')}")
                    if r.get("cert_verify_ok") not in (None, True):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: cert_verify_ok={r.get('cert_verify_ok')}")
                    if r.get("early_data") not in (None, 0, False):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: early_data={r.get('early_data')}")
                    if r.get("new_session_tickets") not in (None, 0):
                        tls_bad_reason.append(f"{scen}/{gdir.name}: tickets={r.get('new_session_tickets')}")
                    wb = as_float(r.get("handshake_wire_bytes"))
                    cb = as_float(r.get("clienthello_bytes"))
                    if wb is not None and wb <= 0:
                        tls_bad_reason.append(f"{scen}/{gdir.name}: handshake_wire_bytes={wb}")
                    if cb is not None and cb <= 0:
                        tls_bad_reason.append(f"{scen}/{gdir.name}: clienthello_bytes={cb}")
    c.check(not tls_bad_reason, "TLS valid handshakes satisfy TLS1.3/no-resume/no-HRR/group/cipher/key-share invariants" if not tls_bad_reason else f"TLS invariant violations: {tls_bad_reason[:8]}")

    if inv_groups:
        expected_groups = set()
        for g in inv_groups:
            name = g.get("group") or g.get("name")
            if name:
                expected_groups.add(name)
        summary_names = set(tls_groups_summary.keys())
        missing = sorted(expected_groups - summary_names)
        if missing:
            c.fail(f"TLS groups missing from summary: {missing[:10]}{'...' if len(missing) > 10 else ''}")
        else:
            c.ok(f"all inventory TLS groups represented in summary ({len(expected_groups)})")
    base_info = tls_groups_summary.get(baseline_group, {})
    base_scen = (base_info.get("scenarios") or {}).get("rtt_0ms", {})
    c.check(base_scen.get("status") == "ok", "X25519 baseline rtt_0ms status is ok")
    if baseline_group in tls_groups_summary:
        c.ok(f"baseline group {baseline_group} present in summary")

    # Required coverage: at least one lattice pure, one code pure, one hybrid.
    coverage = {"lattice_pure": [], "code_pure": [], "hybrid": []}
    for gname, g in tls_groups_summary.items():
        fam = g.get("family")
        cat = g.get("category")
        if cat == "hybrid" and (g.get("scenarios") or {}).get("rtt_0ms", {}).get("status") == "ok":
            coverage["hybrid"].append(gname)
        if cat == "pure_pq" and fam == "lattice" and (g.get("scenarios") or {}).get("rtt_0ms", {}).get("status") == "ok":
            coverage["lattice_pure"].append(gname)
        if cat == "pure_pq" and fam == "code" and (g.get("scenarios") or {}).get("rtt_0ms", {}).get("status") == "ok":
            coverage["code_pure"].append(gname)
    for key, vals in coverage.items():
        c.check(len(vals) > 0, f"TLS required coverage {key}: {vals[:4]}")
    # 50ms scenario either ok or explicitly skipped with reason
    rtt50 = metadata.get("scenarios") or {}
    if isinstance(rtt50, dict):
        s50 = rtt50.get("rtt_50ms") or {}
    else:
        s50 = next((s for s in rtt50 if isinstance(s, dict) and s.get("id") == "rtt_50ms"), {})
    if s50:
        if s50.get("status") == "skipped":
            c.warn(f"rtt_50ms skipped: {s50.get('reason') or s50.get('skip_reason')}")
        else:
            c.check(bool(s50.get("rtt_actual") or s50.get("rtt_measured")), "rtt_50ms scenario has actual RTT")
            c.check("rtt_50ms" in scenarios_raw, "rtt_50ms raw data present")

    # ---- independent recalculation of slowdowns --------------------------
    sd = tls_summary.get("slowdowns") or {}
    # Support slowdowns stored either at tls.slowdowns[group][scenario] or in each group
    def get_group_slowdown(group: str, scen: str):
        g = tls_groups_summary.get(group, {})
        if isinstance(g.get("slowdowns"), dict) and scen in g["slowdowns"]:
            return g["slowdowns"][scen]
        if isinstance(sd, dict):
            if group in sd and isinstance(sd[group], dict) and scen in sd[group]:
                return sd[group][scen]
            if scen in sd and group in sd[scen]:
                return sd[scen][group]
        return None

    # Recompute baseline metrics from raw valid pairs.
    def raw_medians(scen: str, group: str):
        pairs = valid_pairs.get((scen, group), [])
        if not pairs:
            return None
        t = [float(p["c"]["duration_ns"]) for p in pairs if p["c"].get("duration_ns") is not None]
        ccpu = [float(p["c"]["cpu_ns"]) for p in pairs if p["c"].get("cpu_ns") is not None]
        scpu = [float(p["s"]["cpu_ns"]) for p in pairs if p["s"].get("cpu_ns") is not None]
        wb = [float(p["c"]["handshake_wire_bytes"]) for p in pairs if p["c"].get("handshake_wire_bytes") is not None]
        mb = [float(p["c"]["handshake_message_bytes"]) for p in pairs if p["c"].get("handshake_message_bytes") is not None]
        scope = pairs[0]["c"].get("bytes_scope") or ("wire" if wb else "handshake_messages")
        while scope == "handshake_messages" and len(pairs) > 1 and not mb:
            break
        return {
            "T": median_r7(t) if t else None,
            "cpu_client": median_r7(ccpu) if ccpu else None,
            "cpu_server": median_r7(scpu) if scpu else None,
            "bytes": median_r7(wb) if (scope == "wire" and wb) else (median_r7(mb) if mb else None),
            "scope": scope,
            "n": len(pairs),
        }

    checked_groups = 0
    large_message_checked = 0
    for scen in sorted(scenarios_raw):
        base = raw_medians(scen, baseline_group)
        if base is None:
            c.fail(f"{scen}: no valid baseline raw data for {baseline_group}")
            continue
        for gdir in sorted((raw_tls / scen).iterdir()):
            if not gdir.is_dir() or gdir.name == baseline_group:
                continue
            gs = get_group_slowdown(gdir.name, scen)
            gm = raw_medians(scen, gdir.name)
            gsum = (tls_groups_summary.get(gdir.name, {}).get("scenarios") or {}).get(scen, {})
            scen_status = gsum.get("status")
            if gm is None:
                c.check(gs is None or gs.get("S_time") is None,
                        f"{scen}/{gdir.name}: no valid handshakes => no finite S_time")
                continue
            if gs is None:
                c.warn(f"{scen}/{gdir.name}: no slowdowns entry found in summary")
                continue
            # Assignment rule: a KEM whose handshake needed extra RTT at a
            # non-trivial RTT scenario is recorded as large_message/extra RTT
            # and must NOT receive finite slowdown ratios.
            is_large = scen_status == "large_message" or gs.get("status") == "large_message"
            if is_large:
                large_message_checked += 1
                c.check(all(gs.get(k) is None for k in (
                    "S_time", "S_time_delta", "S_cpu_client", "S_cpu_server",
                    "S_bytes", "S_mem_peak_rss", "S_mem_heap")),
                    f"{scen}/{gdir.name}: large_message scenario has no finite S_* ratios")
                obs = gsum.get("observed_rtts")
                if obs is None:
                    obs = gs.get("observed_rtts")
                obs_f = as_float(obs)
                threshold = as_float((((metadata.get("config") or {}).get("analysis") or {}).get("extra_rtt") or {}).get("threshold_rtt_multiple")) or 1.5
                c.check(obs_f is not None and obs_f > threshold,
                        f"{scen}/{gdir.name}: large_message records observed_rtts > {threshold} ({obs})")
                note = str(gs.get("note") or "") + " " + str(gsum.get("reason") or "") + " " + str(gsum.get("status_detail") or "")
                c.check(any(w in note.lower() for w in ("extra", "rtt", "large")),
                        f"{scen}/{gdir.name}: large_message has explanatory note/reason")
                # Raw timing remains valid and must be present.
                c.check(gm["T"] is not None, f"{scen}/{gdir.name}: large_message retains measured timing")
                continue
            if gm["T"] is None or base["T"] is None or base["T"] == 0:
                c.fail(f"{scen}/{gdir.name}: missing timing for slowdown recompute")
                continue
            s_time = gm["T"] / base["T"]
            s_delta = (gm["T"] - base["T"]) / base["T"]
            if gs.get("S_time") is not None:
                c.check(approx(gs["S_time"], s_time, rel=1e-4), f"{scen}/{gdir.name}: S_time matches raw ({s_time:.4f})")
            else:
                c.fail(f"{scen}/{gdir.name}: S_time missing though raw valid")
            if gs.get("S_time_delta") is not None:
                c.check(approx(gs["S_time_delta"], s_delta, rel=1e-4, abs_tol=1e-6),
                        f"{scen}/{gdir.name}: S_time_delta matches raw")
            if gm["cpu_client"] is not None and base["cpu_client"]:
                exp = gm["cpu_client"] / base["cpu_client"]
                if gs.get("S_cpu_client") is not None:
                    c.check(approx(gs["S_cpu_client"], exp, rel=1e-4), f"{scen}/{gdir.name}: S_cpu_client matches raw")
                else:
                    c.fail(f"{scen}/{gdir.name}: S_cpu_client missing though raw valid")
            if gm["cpu_server"] is not None and base["cpu_server"]:
                exp = gm["cpu_server"] / base["cpu_server"]
                if gs.get("S_cpu_server") is not None:
                    c.check(approx(gs["S_cpu_server"], exp, rel=1e-4), f"{scen}/{gdir.name}: S_cpu_server matches raw")
                else:
                    c.fail(f"{scen}/{gdir.name}: S_cpu_server missing though raw valid")
            if gm["bytes"] is not None and base["bytes"] and gm["scope"] == base["scope"]:
                exp = gm["bytes"] / base["bytes"]
                if gs.get("S_bytes") is not None:
                    c.check(approx(gs["S_bytes"], exp, rel=1e-4), f"{scen}/{gdir.name}: S_bytes matches raw")
                else:
                    c.fail(f"{scen}/{gdir.name}: S_bytes missing though raw valid")
            checked_groups += 1
    c.check(checked_groups > 0, f"independent slowdown recomputation executed for {checked_groups} group-scenarios")
    if large_message_checked:
        c.ok(f"large_message/extra-RTT classifications checked ({large_message_checked}; no finite S_*, observed_rtts recorded)")
    # Baseline must never be classified large_message at a measured-RTT scenario
    # it defines the single-RTT reference.
    base50 = (tls_groups_summary.get(baseline_group, {}).get("scenarios") or {}).get("rtt_50ms", {})
    if base50:
        c.check(base50.get("status") == "ok", "baseline rtt_50ms is not classified large_message")
    # 50 ms scenario should have both valid finite-slowdown groups and, when
    # large flights exist, explicit large_message records (not silently dropped).
    if "rtt_50ms" in scenarios_raw:
        lm = [g for g, v in tls_groups_summary.items()
              if ((v.get("scenarios") or {}).get("rtt_50ms", {}) or {}).get("status") == "large_message"]
        if lm:
            c.check(sum(1 for g, v in tls_groups_summary.items()
                        if ((v.get("scenarios") or {}).get("rtt_50ms", {}) or {}).get("status") == "ok") > 0,
                    "rtt_50ms has finite-slowdown baseline/1-RTT groups alongside large_message groups")

    # ---- report / figures / memory ---------------------------------------
    report_text = ""
    try:
        report_text = (run_dir / "report.md").read_text(encoding="utf-8")
        c.check(len(report_text) > 500, "report.md is non-trivial")
        if metadata.get("formal_data") is False:
            low = report_text.lower()
            c.check(any(w in low for w in ("validation", "development", "not formal", "formal")),
                    "report.md discloses development/validation data class")
    except Exception as exc:
        c.fail(f"report.md unreadable: {exc}")
    figs = list((run_dir / "figures").glob("*.png")) if (run_dir / "figures").is_dir() else []
    if figs:
        c.ok(f"figures present ({len(figs)} PNG)")
    else:
        c.warn("no figures produced (matplotlib may be unavailable)")
    if (run_dir / "raw" / "tls").is_dir():
        heap_files = list((run_dir / "raw" / "tls").glob("*/**/heap_probe.client.jsonl"))
        long_files = list((run_dir / "raw" / "tls").glob("*/**/long_run.client.jsonl"))
        c.check(len(heap_files) > 0, f"TLS heap probe raw present ({len(heap_files)} groups)")
        c.check(len(long_files) > 0, f"TLS long-run raw present ({len(long_files)} groups)")
    mem = summary.get("memory") or {}
    c.check(bool(mem), "summary includes memory section")
    # 50ms actual RTT must not be faked.
    if "rtt_50ms" in seen_rtt and seen_rtt["rtt_50ms"] in (None, {}):
        if s50 and s50.get("status") != "skipped":
            c.fail("rtt_50ms is not skipped but no actual RTT recorded")
    return c


def summary_kem_names(kem_summary: dict) -> set[str]:
    return set(kem_summary.keys())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--json", action="store_true", help="emit machine-readable result")
    args = ap.parse_args(argv)
    try:
        c = verify(args.run_dir)
    except Exception as exc:
        print(f"FATAL verifier exception: {exc}", file=sys.stderr)
        return 1
    result = {
        "run_dir": str(args.run_dir),
        "passed": len(c.passed),
        "warnings": len(c.warnings),
        "errors": len(c.errors),
        "checks_passed": c.passed,
        "warnings_list": c.warnings,
        "errors_list": c.errors,
    }
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Run: {args.run_dir}")
        print(f"Checks passed: {len(c.passed)}  warnings: {len(c.warnings)}  errors: {len(c.errors)}")
        for w in c.warnings:
            print(f"  WARN  {w}")
        for e in c.errors:
            print(f"  FAIL  {e}")
        if c.errors:
            print("RESULT: FAIL")
        else:
            print("RESULT: PASS" + (" (with warnings)" if c.warnings else ""))
    return 1 if c.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
