"""Real TLS 1.3 smoke tests for the generic ``tls_bench`` driver.

Covers:, x25519 baseline; one lattice pure-PQ, one code-based pure-PQ and one
hybrid group using the ACTUAL discovered names (config/algorithms.yaml, falling
back to a live ``tls_bench --list-groups`` query); TLS 1.3; no resumption; no
HRR; target group; cipher; certificate verification; ClientHello/wire bytes;
client/server join on connection_index; no tickets; bad-group failure path;
memory probe with libmemcount.

Skipped with an explicit reason only when the toolchain/harness is absent.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import support


def _same_group(negotiated, expected) -> bool:
    """Group-name equality with the documented P-256/secp256r1 alias."""
    if negotiated is None:
        return False
    a = str(negotiated).strip().lower()
    b = str(expected).strip().lower()
    if a == b:
        return True
    aliases = {
        "p-256": {"p-256", "secp256r1", "prime256v1"},
        "secp256r1": {"p-256", "secp256r1", "prime256v1"},
        "prime256v1": {"p-256", "secp256r1", "prime256v1"},
    }
    return a in aliases and b in aliases[a]


def _gen_self_signed_cert(dirpath: Path) -> tuple[Path, Path]:
    openssl = support.OPENSSL_PREFIX / "bin" / "openssl"
    cert = dirpath / "cert.pem"
    key = dirpath / "key.pem"
    proc = subprocess.run(
        [str(openssl), "req", "-x509", "-newkey", "ec",
         "-pkeyopt", "ec_paramgen_curve:P-256", "-keyout", str(key), "-out", str(cert),
         "-days", "2", "-nodes", "-subj", "/CN=pqbench-test"],
        cwd=str(support.REPO_ROOT), env=support.harness_env(),
        capture_output=True, text=True, errors="replace", timeout=60,
    )
    return cert, key


class _TLSBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.require_toolchain(cls, "tls_bench")
        openssl = support.OPENSSL_PREFIX / "bin" / "openssl"
        if not openssl.is_file():
            raise unittest.SkipTest(f"pinned openssl binary missing: {openssl}")
        try:
            from pqbench import schema
            cls.schema = schema
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"python/pqbench.schema not importable: {type(exc).__name__}: {exc}") from exc

        cls.inventory = support.algorithms_inventory()
        cls.group_meta = support.inventory_groups(cls.inventory)
        cls.discovered = support.discovered_group_names()
        if not cls.discovered:
            raise unittest.SkipTest(
                "no discovered TLS groups: config/algorithms.yaml is missing and tls_bench --list-groups failed"
            )
        cls.cert_dir = Path(tempfile.mkdtemp(prefix="pqbench-tls-cert-"))
        cls.addClassCleanup(shutil.rmtree, cls.cert_dir, True)
        cls.cert, cls.key = _gen_self_signed_cert(cls.cert_dir)
        if not (cls.cert.is_file() and cls.key.is_file() and cls.cert.stat().st_size > 100):
            raise unittest.SkipTest(
                "could not generate a self-signed P-256 test certificate with the pinned OpenSSL"
            )

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="pqbench-tls-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    # -- group discovery / selection --------------------------------------
    def meta_for(self, group: str) -> dict:
        meta = dict(self.group_meta.get(group) or {})
        if not meta:
            lower = group.lower()
            if lower == "x25519" or lower == "p-256":
                meta = {"algorithm": group if lower == "p-256" else "X25519", "family": "classical",
                        "category": "baseline", "classical_component": group}
            elif lower.startswith(("p384_", "x448_", "p521_", "p256_", "x25519_")):
                meta = {"algorithm": group, "family": "lattice" if "kyber" in lower else "unknown",
                        "category": "hybrid", "classical_component": None}
            elif any(tok in lower for tok in ("kyber", "frodo", "ntru", "saber", "sntrup", "ntrulpr")):
                meta = {"algorithm": group, "family": "lattice", "category": "pure_pq", "classical_component": None}
            elif any(tok in lower for tok in ("hqc", "bike")):
                meta = {"algorithm": group, "family": "code", "category": "pure_pq", "classical_component": None}
            else:
                meta = {"algorithm": group, "family": "unknown", "category": None, "classical_component": None}
        return meta

    def _select(self, prefer, family, category):
        names = list(self.discovered)
        for g in prefer:
            if g in names:
                return g
        for g, meta in self.group_meta.items():
            if g in names and meta.get("family") == family and meta.get("category") == category:
                return g
        # Fallback: name heuristics (only when inventory is unavailable).
        if not self.group_meta:
            for g in names:
                low = g.lower()
                if category == "pure_pq" and family == "lattice" and "kyber" in low and "_" not in low:
                    return g
                if category == "pure_pq" and family == "code" and (low.startswith("hqc") or low.startswith("bike")):
                    return g
                if category == "hybrid" and low.startswith(("p384_", "x448_", "p256_", "x25519_")):
                    return g
        return None

    def require_group(self, group, label: str):
        if group is None:
            self.fail(
                f"no {label} TLS group discovered among {len(self.discovered)} groups; "
                "expected a pure lattice (e.g. kyber768), pure code (e.g. hqc128/bikel1) and hybrid "
                "(e.g. p384_kyber768/x448_kyber768) group in config/algorithms.yaml"
            )
        return group

    def require_group_in(self, group):
        if group not in self.discovered:
            self.skipTest(f"group {group!r} is not exposed by this toolchain ({len(self.discovered)} groups discovered)")
        return group

    # -- process helpers ---------------------------------------------------
    def _meta_args(self, group: str) -> list[str]:
        meta = self.meta_for(group)
        args = ["--algorithm", str(meta.get("algorithm") or group),
                "--family", str(meta.get("family") or "unknown")]
        if meta.get("category"):
            args += ["--category", str(meta["category"])]
        if meta.get("classical_component"):
            args += ["--classical-component", str(meta["classical_component"])]
        return args

    def _base_cmd(self, role: str, group: str, d: Path, port: int, *, handshakes: int, warmup: int,
                  memory_probe: bool, extra=()) -> tuple[list[str], dict]:
        host_flag = "--host" if role == "client" else "--bind-host"
        args = [
            str(support.bin_path("tls_bench")), role,
            "--group", group,
            "--cert", str(self.cert),
            host_flag, "127.0.0.1",
            "--port", str(port),
            "--handshakes", str(handshakes),
            "--warmup", str(warmup),
            "--timeout-ms", "5000",
            "--jsonl", str(d / f"{role}.jsonl"),
            "--process-json", str(d / f"{role}.process.json"),
            "--provider-path", str(support.PROVIDER_PREFIX / "lib"),
            "--run-id", "unittest-tls",
            "--profile", support.DEFAULT_PROFILE,
            "--environment-class", "wsl2",
            "--tool-version", "1.0.0",
            "--scenario", "rtt_0ms",
            "--rss-trace",
        ]
        if role == "server":
            args += ["--key", str(self.key), "--idle-timeout-ms", "10000"]
        if memory_probe:
            args.append("--memory-probe")
        args += self._meta_args(group)
        args += [str(x) for x in extra]
        env = support.harness_env()
        if memory_probe:
            env["LD_PRELOAD"] = str(support.bin_path("libmemcount.so"))
        # Drop environment override so the harness always sees the pinned toolchain.
        env.pop("PQ_BENCH_ALLOWED_SUBNETS", None)
        return args, env

    def run_pair(self, group: str, *, handshakes: int = 2, warmup: int = 1,
                 memory_probe: bool = False, timeout: float = 60.0,
                 extra_server=(), extra_client=()) -> dict:
        d = Path(tempfile.mkdtemp(prefix="pair-", dir=self.tmp))
        ready = d / "ready"
        server_cmd, env = self._base_cmd("server", group, d, 0, handshakes=handshakes, warmup=warmup,
                                         memory_probe=memory_probe, extra=extra_server)
        server_cmd += ["--ready-file", str(ready)]
        server = subprocess.Popen(server_cmd, cwd=str(support.REPO_ROOT), env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        port = None
        deadline = time.time() + 20.0
        try:
            while time.time() < deadline:
                if ready.is_file() and ready.stat().st_size > 0:
                    try:
                        port = int(ready.read_text(encoding="utf-8").strip().splitlines()[0])
                    except (ValueError, IndexError):
                        port = None
                    if port:
                        break
                if server.poll() is not None:
                    break
                time.sleep(0.05)
            if port is None:
                out, err = server.communicate(timeout=10)
                self.fail(f"tls_bench server did not become ready for group {group!r} "
                          f"(exit {server.returncode}):\n--- stderr ---\n{err[-2000:]}\n--- stdout ---\n{out[-1000:]}")
            client_cmd, _ = self._base_cmd("client", group, d, port, handshakes=handshakes,
                                           warmup=warmup, memory_probe=memory_probe, extra=extra_client)
            client = subprocess.run(client_cmd, cwd=str(support.REPO_ROOT), env=env,
                                    capture_output=True, text=True, errors="replace", timeout=timeout)
            try:
                s_out, s_err = server.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                server.kill()
                s_out, s_err = server.communicate(timeout=10)
                self.fail(f"tls_bench server hung for group {group!r}")
        finally:
            if server.poll() is None:
                server.kill()
                try:
                    server.communicate(timeout=5)
                except Exception:
                    pass
        result = {
            "dir": d, "port": port,
            "server_rc": server.returncode, "client_rc": client.returncode,
            "server_stderr": s_err, "client_stderr": client.stderr,
            "client_records": support.read_jsonl_strict(d / "client.jsonl") if (d / "client.jsonl").is_file() else [],
            "server_records": support.read_jsonl_strict(d / "server.jsonl") if (d / "server.jsonl").is_file() else [],
            "client_proc": support.read_json_strict(d / "client.process.json") if (d / "client.process.json").is_file() else None,
            "server_proc": support.read_json_strict(d / "server.process.json") if (d / "server.process.json").is_file() else None,
        }
        self._diagnose(result, group)
        return result

    def run_early_failure(self, group: str, *, memory_probe: bool = False, handshakes: int = 1,
                          warmup: int = 1) -> dict:
        """Run both sides for an expected early failure (bad group / missing hook).

        Neither side reaches listen()/connect(); both validate setup and emit
        W+N failure records.  The client is pointed at a harmless port.
        """
        d = Path(tempfile.mkdtemp(prefix="pair-early-", dir=self.tmp))
        server_cmd, env = self._base_cmd("server", group, d, 0, handshakes=handshakes, warmup=warmup,
                                         memory_probe=memory_probe)
        # memory_probe=True on the early-failure path must NOT preload the hook
        # (that is exactly the failure being tested).
        env.pop("LD_PRELOAD", None)
        server = subprocess.run(server_cmd, cwd=str(support.REPO_ROOT), env=env,
                                capture_output=True, text=True, errors="replace", timeout=30)
        client_cmd, _ = self._base_cmd("client", group, d, 1, handshakes=handshakes, warmup=warmup,
                                       memory_probe=memory_probe)
        client = subprocess.run(client_cmd, cwd=str(support.REPO_ROOT), env=env,
                                capture_output=True, text=True, errors="replace", timeout=30)
        result = {
            "dir": d, "port": None,
            "server_rc": server.returncode, "client_rc": client.returncode,
            "server_stderr": server.stderr, "client_stderr": client.stderr,
            "client_records": support.read_jsonl_strict(d / "client.jsonl") if (d / "client.jsonl").is_file() else [],
            "server_records": support.read_jsonl_strict(d / "server.jsonl") if (d / "server.jsonl").is_file() else [],
            "client_proc": support.read_json_strict(d / "client.process.json") if (d / "client.process.json").is_file() else None,
            "server_proc": support.read_json_strict(d / "server.process.json") if (d / "server.process.json").is_file() else None,
        }
        self._diagnose(result, group)
        return result

    def _diagnose(self, result: dict, group: str) -> None:
        result["_diagnostics"] = (
            f"group={group} server_rc={result['server_rc']} client_rc={result['client_rc']}\n"
            f"--- server stderr ---\n{(result.get('server_stderr') or '')[-2500:]}\n"
            f"--- client stderr ---\n{(result.get('client_stderr') or '')[-2500:]}"
        )

    # -- invariants --------------------------------------------------------
    def assert_schema(self, records, process):
        for i, rec in enumerate(records):
            issues = self.schema.validate_sample_record(rec)
            self.assertEqual(issues, [], f"sample {i} schema issues: {issues}: {rec}")
        for role in ("client", "server"):
            proc = process.get(role)
            if proc is not None:
                issues = self.schema.validate_process_record(proc)
                self.assertEqual(issues, [], f"{role} process JSON schema issues: {issues}: {proc}")

    def assert_join_and_phases(self, records, role, *, warmup, handshakes, group):
        self.assertEqual(len(records), warmup + handshakes,
                         f"{role}: expected {warmup + handshakes} records (warmup {warmup} + measured {handshakes})")
        by_index = {r.get("connection_index"): r for r in records}
        self.assertEqual(sorted(by_index), list(range(warmup + handshakes)),
                         f"{role}: connection_index must cover 0..{warmup + handshakes - 1}")
        for idx, rec in by_index.items():
            self.assertEqual(rec.get("role"), role)
            self.assertEqual(rec.get("benchmark"), "tls")
            self.assertEqual(rec.get("operation"), "tls_handshake")
            self.assertEqual(rec.get("group"), group)
            self.assertEqual(rec.get("scenario"), "rtt_0ms")
            expected_phase = "warmup" if idx < warmup else "measure"
            self.assertEqual(rec.get("phase"), expected_phase, f"{role} idx {idx}: phase")
            expected_si = idx if idx < warmup else idx - warmup
            self.assertEqual(rec.get("sample_index"), expected_si, f"{role} idx {idx}: sample_index")
            for key in ("session_reused", "early_data", "hrr"):
                self.assertIsInstance(rec.get(key), bool, f"{role} idx {idx}: {key} must be a boolean")
        return by_index

    def assert_valid_client_record(self, rec, group: str, *, memory_probe: bool = False):
        ctx = f"client idx {rec.get('connection_index')}"
        self.assertEqual(rec.get("status"), "ok", ctx)
        self.assertIs(rec.get("ok"), True, ctx)
        self.assertIsNone(rec.get("error"), ctx)
        self.assertEqual(rec.get("tls_version"), "TLSv1.3", ctx)
        self.assertEqual(rec.get("cipher_suite"), "TLS_AES_128_GCM_SHA256", ctx)
        self.assertTrue(_same_group(rec.get("negotiated_group"), group),
                        f"{ctx}: negotiated_group {rec.get('negotiated_group')!r} != target {group!r}")
        self.assertTrue(_same_group(rec.get("expected_group"), group), f"{ctx}: expected_group")
        self.assertTrue(_same_group(rec.get("negotiated_group_native"), group),
                        f"{ctx}: negotiated_group_native {rec.get('negotiated_group_native')!r} != {group!r}")
        self.assertIs(rec.get("session_reused"), False, f"{ctx}: resumption must not happen")
        self.assertIs(rec.get("early_data"), False, f"{ctx}: early data must not happen")
        self.assertIs(rec.get("hrr"), False, f"{ctx}: HelloRetryRequest must not happen")
        self.assertEqual(rec.get("clienthello_count"), 1, f"{ctx}: one ClientHello expected")
        self.assertEqual(rec.get("serverhello_count"), 1, f"{ctx}: one ServerHello expected")
        self.assertEqual(rec.get("new_session_tickets"), 0, f"{ctx}: no NewSessionTicket expected")
        self.assertEqual(rec.get("client_key_shares"), 1, f"{ctx}: exactly one client key share")
        self.assertEqual(rec.get("server_key_shares"), 1, f"{ctx}: exactly one server key share")
        self.assertEqual(rec.get("client_supported_groups"), 1, f"{ctx}: exactly one offered group")
        self.assertIs(rec.get("cert_verify_ok"), True, f"{ctx}: certificate verification must succeed")
        self.assertIsNotNone(rec.get("negotiated_group_native"), f"{ctx}: native negotiated group must be recorded")
        self._assert_timing_bytes_checks(rec, ctx, memory_probe=memory_probe)

    def assert_valid_server_record(self, rec, group: str, *, memory_probe: bool = False):
        ctx = f"server idx {rec.get('connection_index')}"
        self.assertEqual(rec.get("status"), "ok", ctx)
        self.assertIs(rec.get("ok"), True, ctx)
        self.assertIsNone(rec.get("error"), ctx)
        self.assertEqual(rec.get("tls_version"), "TLSv1.3", ctx)
        self.assertEqual(rec.get("cipher_suite"), "TLS_AES_128_GCM_SHA256", ctx)
        self.assertTrue(_same_group(rec.get("negotiated_group"), group),
                        f"{ctx}: negotiated_group {rec.get('negotiated_group')!r} != target {group!r}")
        self.assertTrue(_same_group(rec.get("expected_group"), group), f"{ctx}: expected_group")
        self.assertIs(rec.get("session_reused"), False, f"{ctx}: resumption must not happen")
        self.assertIs(rec.get("early_data"), False, f"{ctx}: early data must not happen")
        self.assertIs(rec.get("hrr"), False, f"{ctx}: HelloRetryRequest must not happen")
        self.assertEqual(rec.get("clienthello_count"), 1, f"{ctx}: one ClientHello expected")
        self.assertEqual(rec.get("serverhello_count"), 1, f"{ctx}: one ServerHello expected")
        self.assertEqual(rec.get("new_session_tickets"), 0, f"{ctx}: no NewSessionTicket expected")
        self.assertEqual(rec.get("client_key_shares"), 1, f"{ctx}: exactly one client key share")
        self.assertEqual(rec.get("server_key_shares"), 1, f"{ctx}: exactly one server key share")
        # Server has no client certificate to verify; tls_bench records null.
        self.assertIn(rec.get("cert_verify_ok"), (None, True),
                      f"{ctx}: server cert_verify_ok must be null (or true) for no client auth")
        self._assert_timing_bytes_checks(rec, ctx, memory_probe=memory_probe)

    def _assert_timing_bytes_checks(self, rec, ctx: str, *, memory_probe: bool = False):
        # Timing fields.
        self.assertTrue(support.is_number(rec.get("duration_ns")) and rec["duration_ns"] > 0,
                        f"{ctx}: duration_ns must be positive: {rec.get('duration_ns')!r}")
        self.assertTrue(support.is_number(rec.get("cpu_ns")) and rec["cpu_ns"] >= 0,
                        f"{ctx}: cpu_ns must be non-negative: {rec.get('cpu_ns')!r}")
        # Bytes: wire scope preferred; never mixed.
        scope = rec.get("bytes_scope")
        self.assertIn(scope, ("wire", "handshake_messages"), f"{ctx}: bytes_scope")
        if scope == "wire":
            wire = rec.get("handshake_wire_bytes")
            w_in = rec.get("handshake_wire_bytes_in")
            w_out = rec.get("handshake_wire_bytes_out")
            self.assertTrue(support.is_number(wire) and wire > 0, f"{ctx}: handshake_wire_bytes must be > 0: {wire!r}")
            self.assertTrue(support.is_number(w_in) and support.is_number(w_out), f"{ctx}: wire in/out bytes")
            self.assertEqual(wire, w_in + w_out, f"{ctx}: handshake_wire_bytes must equal in + out")
        else:
            self.assertIsNone(rec.get("handshake_wire_bytes"), f"{ctx}: wire bytes must be null in message scope")
            self.assertIsNone(rec.get("handshake_wire_bytes_in"))
            self.assertIsNone(rec.get("handshake_wire_bytes_out"))
        self.assertTrue(support.is_number(rec.get("handshake_message_bytes")) and rec["handshake_message_bytes"] > 0,
                        f"{ctx}: handshake_message_bytes must be > 0")
        self.assertTrue(support.is_number(rec.get("clienthello_bytes")) and rec["clienthello_bytes"] > 0,
                        f"{ctx}: clienthello_bytes must be > 0: {rec.get('clienthello_bytes')!r}")
        self.assertTrue(support.is_number(rec.get("handshake_messages")) and rec["handshake_messages"] > 0,
                        f"{ctx}: handshake_messages count must be > 0")
        # TCP_INFO may be unavailable/null on either side; when present it must be sane.
        for key in ("tcp_segs_in", "tcp_segs_out"):
            value = rec.get(key)
            if value is not None:
                self.assertTrue(support.is_number(value) and value >= 0, f"{ctx}: {key}")
        # Checks: every recorded check must be true.
        checks = rec.get("checks")
        self.assertIsInstance(checks, dict, f"{ctx}: checks object required")
        self.assertTrue(checks, f"{ctx}: checks object must not be empty")
        for key, value in checks.items():
            self.assertIs(value, True, f"{ctx}: check {key!r} must be true, got {value!r}")
        for key in ("handshake_ok", "tls_version_ok", "cipher_ok", "group_ok", "session_not_reused",
                    "no_tickets", "no_hrr", "no_early_data"):
            self.assertIn(key, checks, f"{ctx}: required check {key!r} missing from {sorted(checks)}")
        if rec.get("role") == "client":
            self.assertIn("cert_verify_ok", checks)
            self.assertIn("cert_fingerprint_ok", checks)
        # memory-probe instrumentation flag
        if memory_probe:
            self.assertIs(rec.get("timing_instrumented"), True,
                          f"{ctx}: heap-probe records must set timing_instrumented=true")
            for field in ("heap_baseline_bytes", "heap_peak_bytes", "heap_peak_delta_bytes",
                          "heap_alloc_bytes_total", "heap_alloc_count",
                          "heap_free_bytes_total", "heap_live_bytes_after", "rss_kib"):
                self.assertIn(field, rec, f"{ctx}: heap probe field {field} missing")
                self.assertTrue(support.is_number(rec[field]) and rec[field] >= 0,
                                f"{ctx}: {field} must be a non-negative number: {rec[field]!r}")
            self.assertGreater(rec["heap_alloc_count"], 0, f"{ctx}: libmemcount must observe allocations")
            self.assertGreater(rec["heap_alloc_bytes_total"], 0, f"{ctx}: heap alloc bytes must be positive")
        else:
            self.assertIs(rec.get("timing_instrumented"), False,
                          f"{ctx}: timing records must not be flagged timing_instrumented")

    def assert_pair(self, client_rec, server_rec, group: str, *, memory_probe: bool = False,
                    expect_wire: bool = True):
        self.assert_valid_client_record(client_rec, group, memory_probe=memory_probe)
        self.assert_valid_server_record(server_rec, group, memory_probe=memory_probe)
        if expect_wire:
            self.assertEqual(client_rec.get("bytes_scope"), "wire",
                             "counting BIO should provide exact wire bytes (bytes_scope=wire)")
            self.assertEqual(server_rec.get("bytes_scope"), "wire")
            # Wire mirroring: what the client sent is what the server received.
            self.assertEqual(client_rec.get("handshake_wire_bytes_out"), server_rec.get("handshake_wire_bytes_in"),
                             "client wire_out must equal server wire_in")
            self.assertEqual(client_rec.get("handshake_wire_bytes_in"), server_rec.get("handshake_wire_bytes_out"),
                             "client wire_in must equal server wire_out")
            self.assertEqual(client_rec.get("handshake_wire_bytes"), server_rec.get("handshake_wire_bytes"),
                             "total wire bytes must agree between client and server")

    def assert_process(self, proc, role: str, group: str, *, handshakes: int, warmup: int,
                       memory_probe: bool = False):
        self.assertIsNotNone(proc, f"{role} process JSON missing")
        self.assertEqual(proc.get("benchmark"), "tls")
        self.assertEqual(proc.get("role"), role)
        self.assertEqual(proc.get("program"), "tls_bench")
        self.assertEqual(proc.get("status"), "ok")
        self.assertEqual(proc.get("exit_code"), 0)
        self.assertIsNone(proc.get("error"))
        rss = proc.get("rss") or {}
        self.assertIs(rss.get("valid"), True, f"{role}: single-group process must have rss.valid=true")
        for key in ("baseline_kib", "peak_kib", "end_kib"):
            self.assertTrue(support.is_number(rss.get(key)) and rss[key] > 0, f"{role}: rss.{key}")
        self.assertGreaterEqual(rss["peak_kib"], rss["baseline_kib"])
        hook = proc.get("memory_hook") or {}
        self.assertIs(hook.get("loaded"), bool(memory_probe),
                      f"{role}: memory_hook.loaded must be {bool(memory_probe)}")
        details = proc.get("details") or {}
        self.assertEqual(details.get("group"), group)
        self.assertEqual(details.get("expected_group"), group)
        self.assertEqual(details.get("handshakes"), handshakes)
        self.assertEqual(details.get("warmup"), warmup)
        self.assertEqual(details.get("total_connections"), handshakes + warmup)
        self.assertEqual(details.get("ok_connections"), handshakes + warmup)
        self.assertEqual(details.get("failed_connections"), 0)
        self.assertEqual(details.get("scenario"), "rtt_0ms")
        self.assertEqual(details.get("cipher_suite"), "TLS_AES_128_GCM_SHA256")
        self.assertEqual(details.get("bytes_scope"), "wire")


class TLSSmoke(_TLSBase):
    def _assert_group_run(self, group: str, *, handshakes: int = 2, warmup: int = 1,
                          memory_probe: bool = False) -> dict:
        res = self.run_pair(group, handshakes=handshakes, warmup=warmup, memory_probe=memory_probe)
        self.assertEqual(res["client_rc"], 0, res["_diagnostics"])
        self.assertEqual(res["server_rc"], 0, res["_diagnostics"])
        c_by = self.assert_join_and_phases(res["client_records"], "client",
                                           warmup=warmup, handshakes=handshakes, group=group)
        s_by = self.assert_join_and_phases(res["server_records"], "server",
                                           warmup=warmup, handshakes=handshakes, group=group)
        self.assert_schema(res["client_records"], {"client": res["client_proc"], "server": res["server_proc"]})
        for idx in sorted(c_by):
            self.assert_pair(c_by[idx], s_by[idx], group, memory_probe=memory_probe)
        self.assert_process(res["client_proc"], "client", group, handshakes=handshakes,
                            warmup=warmup, memory_probe=memory_probe)
        self.assert_process(res["server_proc"], "server", group, handshakes=handshakes,
                            warmup=warmup, memory_probe=memory_probe)
        return res

    # -- baseline ----------------------------------------------------------
    def test_x25519_baseline_must_pass(self):
        self.assertIn("x25519", self.discovered,
                      "x25519 baseline group is missing from the discovered TLS group inventory")
        res = self._assert_group_run("x25519")
        self.assertIs(res["server_proc"]["details"]["tcp_nodelay"], False)
        self.assertEqual(res["client_proc"]["details"]["connect_timeout_ms"], 5000)
        # Baseline records: explicit invariants called out in the spec.
        for rec in res["client_records"] + res["server_records"]:
            self.assertEqual(rec.get("tls_version"), "TLSv1.3")
            self.assertIs(rec.get("session_reused"), False)
            self.assertIs(rec.get("hrr"), False)
            self.assertEqual(rec.get("new_session_tickets"), 0)
            self.assertEqual(rec.get("negotiated_group"), "x25519")
            self.assertEqual(rec.get("bytes_scope"), "wire")

    def test_tcp_nodelay_and_independent_connect_timeout(self):
        res = self.run_pair("x25519", extra_server=["--tcp-nodelay"],
                            extra_client=["--tcp-nodelay", "--connect-timeout-ms", "1379"])
        for role in ("client", "server"):
            self.assertEqual(res[role + "_rc"], 0, res["_diagnostics"])
            details = res[role + "_proc"]["details"]
            self.assertIs(details["tcp_nodelay"], True)
            self.assertEqual(details["timeout_ms"], 5000)
            self.assertTrue(res[role + "_records"])
            for row in res[role + "_records"]:
                self.assertIs(row["tcp_nodelay"], True)
                self.assertIs(row["ok"], True)
        self.assertEqual(res["client_proc"]["details"]["connect_timeout_ms"], 1379)

    def test_p256_baseline_group_normalization(self):
        if "P-256" not in self.discovered:
            self.skipTest("P-256 baseline group not exposed by this provider/toolchain")
        res = self._assert_group_run("P-256")
        for rec in res["client_records"] + res["server_records"]:
            self.assertEqual(rec.get("negotiated_group"), "P-256",
                             "negotiated_group must be normalized to the inventory name P-256")
            self.assertEqual(rec.get("negotiated_group_native"), "secp256r1",
                             "SSL_get0_group_name() returns secp256r1 for P-256; native field records it")
            self.assertEqual(rec.get("expected_group"), "P-256")

    # -- pure PQ and hybrid ------------------------------------------------
    def test_pure_lattice_group(self):
        group = self.require_group(self._select(["kyber768"], "lattice", "pure_pq"), "pure lattice pure-PQ")
        res = self._assert_group_run(group)
        meta = self.meta_for(group)
        self.assertEqual(meta.get("family"), "lattice")
        self.assertEqual(meta.get("category"), "pure_pq")
        for rec in res["client_records"] + res["server_records"]:
            self.assertEqual(rec.get("negotiated_group"), group)
            self.assertEqual(rec.get("expected_group"), group)
            self.assertGreater(rec.get("clienthello_bytes", 0), 0)
            self.assertGreater(rec.get("handshake_wire_bytes", 0), 0)

    def test_pure_code_based_group(self):
        group = self.require_group(self._select(["hqc128", "bikel1"], "code", "pure_pq"), "pure code-based pure-PQ")
        res = self._assert_group_run(group)
        meta = self.meta_for(group)
        self.assertEqual(meta.get("family"), "code")
        self.assertEqual(meta.get("category"), "pure_pq")
        for rec in res["client_records"] + res["server_records"]:
            self.assertEqual(rec.get("negotiated_group"), group)

    def test_hybrid_group(self):
        group = self.require_group(
            self._select(["p384_kyber768", "x448_kyber768", "p384_hqc192", "x448_hqc192"], "lattice", "hybrid"),
            "hybrid",
        )
        res = self._assert_group_run(group)
        meta = self.meta_for(group)
        self.assertEqual(meta.get("category"), "hybrid")
        self.assertIsNotNone(meta.get("classical_component"), "hybrid group must record its classical component")
        for rec in res["client_records"] + res["server_records"]:
            self.assertEqual(rec.get("negotiated_group"), group)
            self.assertEqual(rec.get("expected_group"), group)
            self.assertGreater(rec.get("handshake_wire_bytes", 0), 0)

    # -- memory probe ------------------------------------------------------
    def test_memory_probe_ld_preload(self):
        if not support.have_binary("libmemcount.so"):
            self.skipTest(f"{support.bin_path('libmemcount.so')} not built: LD_PRELOAD memory probe unavailable")
        res = self._assert_group_run("x25519", handshakes=1, warmup=1, memory_probe=True)
        for recs in (res["client_records"], res["server_records"]):
            measured = [r for r in recs if r.get("phase") == "measure"]
            self.assertEqual(len(measured), 1)
            self.assertIs(measured[0].get("timing_instrumented"), True)
            self.assertGreater(measured[0].get("heap_peak_delta_bytes", 0), 0,
                               "TLS handshake should allocate heap memory observed by libmemcount")
            self.assertGreater(measured[0].get("heap_alloc_count", 0), 0)

    def test_memory_probe_missing_hook_exits_3(self):
        res = self.run_early_failure("x25519", memory_probe=True, handshakes=1, warmup=1)
        self.assertEqual(res["client_rc"], 3, res["_diagnostics"])
        self.assertEqual(res["server_rc"], 3, res["_diagnostics"])
        for role in ("client", "server"):
            recs = res[f"{role}_records"]
            self.assertEqual(len(recs), 2, f"{role}: expected W+N failure records")
            for rec in recs:
                self.assertEqual(rec.get("status"), "memory_hook_missing", f"{role}: status: {rec.get('status')}")
                self.assertIs(rec.get("ok"), False)
                self.assertTrue(rec.get("error"), f"{role}: error string required")
                self.assertIsNone(rec.get("duration_ns"))
            proc = res[f"{role}_proc"]
            self.assertIsNotNone(proc, f"{role}: process JSON must be written")
            self.assertEqual(proc.get("status"), "failed")
            self.assertEqual(proc.get("exit_code"), 3)
            self.assertIs((proc.get("memory_hook") or {}).get("loaded"), False)
        self.assertIn("libmemcount", (res["server_stderr"] + res["client_stderr"]).lower())

    # -- bad group failure path -------------------------------------------
    def test_bad_group_failure_path_exit_5_with_raw_records(self):
        bogus = "pqbench-definitely-not-a-real-group"
        res = self.run_early_failure(bogus, memory_probe=False, handshakes=1, warmup=1)
        self.assertEqual(res["client_rc"], 5, res["_diagnostics"])
        self.assertEqual(res["server_rc"], 5, res["_diagnostics"])
        for role in ("client", "server"):
            recs = res[f"{role}_records"]
            self.assertEqual(len(recs), 2, f"{role}: expected W+N failure records for the bad group")
            for i, rec in enumerate(recs):
                self.assertEqual(rec.get("group"), bogus)
                self.assertEqual(rec.get("status"), "group_unavailable",
                                 f"{role}[{i}]: expected status group_unavailable, got {rec.get('status')!r}")
                self.assertIs(rec.get("ok"), False)
                self.assertTrue(rec.get("error"), f"{role}[{i}]: error string required")
                self.assertIn("group", str(rec.get("error")).lower())
                self.assertIsNone(rec.get("duration_ns"), f"{role}[{i}]: no timing for a rejected group")
                self.assertIsNone(rec.get("handshake_wire_bytes"))
                self.assertIsNone(rec.get("negotiated_group"))
            proc = res[f"{role}_proc"]
            self.assertIsNotNone(proc, f"{role}: process JSON must be written")
            self.assertEqual(proc.get("status"), "failed")
            self.assertEqual(proc.get("exit_code"), 5)
            self.assertIsNotNone(proc.get("error"))
            issues = self.schema.validate_sample_record(recs[0])
            self.assertEqual(issues, [], f"{role}: bad-group record schema issues: {issues}")
        # No valid sample exists, so no slowdown can be computed from this run.
        all_recs = res["client_records"] + res["server_records"]
        self.assertFalse(any(r.get("ok") is True for r in all_recs),
                         "bad group must not produce any ok/valid sample")
        self.assertIn("unsupported tls group", (res["server_stderr"] + res["client_stderr"]).lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
