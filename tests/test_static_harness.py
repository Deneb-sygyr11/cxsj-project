"""Static generic-harness constraints (DESIGN_SPEC sections 1, 4, 5.7).

These tests read the C sources and CMakeLists.txt.  They do not need the
toolchain or built binaries, so they are never skipped: the generic-harness
requirements are structural and must hold for the delivered repository.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import support

SRC = support.REPO_ROOT / "src"
KEM_DIR = SRC / "kem_bench"
TLS_DIR = SRC / "tls_bench"
COMMON_DIR = SRC / "common"
MEMCOUNT_DIR = SRC / "memcount"

#: Algorithm / group / family names that must never drive C timing code.
#: (Baseline defaults and the fixed ECDSA P-256 signature algorithm are the
#: only permitted mentions; see ALLOWED_TLS_NAME_LINE below.)
FORBIDDEN_NAME_RE = re.compile(
    r"(?i)\b("
    r"kyber[a-z0-9_]*|hqc[0-9a-z_]*|bike[0-9a-z_]*|frodo[a-z0-9_]*|"
    r"mceliece[a-z0-9_]*|ntru[a-z0-9_]*|saber[a-z0-9_]*|lightsaber|firesaber|"
    r"dilithium|falcon|sphincs[a-z0-9_]*|"
    r"x25519|x448|p256|p384|p521|p-256|p-384|p-521|"
    r"p256_|p384_|p521_|x25519_|x448_"
    r")\b"
)

#: Tokens that are pure post-quantum algorithm / group names: never allowed in
#: any C source or header, not even in a help string or baseline default.
PQ_NAME_RE = re.compile(
    r"(?i)\b("
    r"kyber[a-z0-9_]*|hqc[0-9a-z_]*|bike[0-9a-z_]*|frodo[a-z0-9_]*|"
    r"mceliece[a-z0-9_]*|ntru[a-z0-9_]*|saber[a-z0-9_]*|lightsaber|firesaber|"
    r"dilithium|falcon|sphincs[a-z0-9_]*"
    r")\b"
)

#: Lines on which the baseline default (`x25519,P-256`) or the fixed ECDSA
#: P-256 certificate/signature configuration may legitimately name a classical
#: group.  A name used anywhere else (e.g. a strcmp branch or a group table)
#: fails the test.
ALLOWED_TLS_NAME_LINE = re.compile(
    r"TLS_BASELINE_DEFAULT|x25519\s*,\s*P-256|--baseline|TLS_SIGALG|ecdsa_secp256r1_sha256"
)


def strip_c_comments(text: str) -> str:
    """Remove C comments while preserving string/char literals and line count."""
    out: list[str] = []
    i = 0
    n = len(text)
    state = "code"  # code | line_comment | block_comment | string | char
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line_comment"
                out.append("  ")
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block_comment"
                out.append("  ")
                i += 2
                continue
            if ch == '"':
                state = "string"
            elif ch == "'":
                state = "char"
            out.append(ch)
            i += 1
            continue
        if state == "line_comment":
            if ch == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if state == "block_comment":
            if ch == "*" and nxt == "/":
                state = "code"
                out.append("  ")
                i += 2
                continue
            out.append("\n" if ch == "\n" else " ")
            i += 1
            continue
        # inside string / char literal
        out.append(ch)
        if ch == "\\" and i + 1 < n:
            out.append(text[i + 1])
            i += 2
            continue
        if state == "string" and ch == '"':
            state = "code"
        elif state == "char" and ch == "'":
            state = "code"
        i += 1
    return "".join(out)


def strip_c_strings(text: str) -> str:
    """Replace string/char literal contents with spaces (keeps line structure)."""
    out: list[str] = []
    i = 0
    n = len(text)
    state = "code"
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == '"':
                state = "string"
                out.append('"')
            elif ch == "'":
                state = "char"
                out.append("'")
            else:
                out.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            out.append("  ")
            i += 2
            continue
        if state == "string":
            if ch == '"':
                state = "code"
                out.append('"')
            else:
                out.append("\n" if ch == "\n" else " ")
            i += 1
            continue
        if state == "char":
            if ch == "'":
                state = "code"
                out.append("'")
            else:
                out.append(" ")
            i += 1
            continue
    return "".join(out)


def extract_function(text: str, name: str) -> str:
    """Return the body (including signature) of C function ``name``.

    Brace matching is done on comment-stripped text.  Raises AssertionError if
    the function cannot be found unambiguously.
    """
    pattern = re.compile(rf"\b{re.escape(name)}\s*\([^;{{}}]*\)\s*\{{")
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise AssertionError(f"expected exactly one definition of {name}(), found {len(matches)}")
    start = matches[0].start()
    brace_start = text.index("{", matches[0].start())
    depth = 0
    i = brace_start
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
        i += 1
    raise AssertionError(f"unbalanced braces in definition of {name}()")


def c_sources(directory: Path) -> list[Path]:
    return sorted(p for p in directory.rglob("*") if p.suffix in (".c", ".h") and p.is_file())


class HarnessSourcePresence(unittest.TestCase):
    """The generic harness sources and shared helpers must exist."""

    def test_harness_sources_exist(self) -> None:
        self.assertTrue((KEM_DIR / "kem_bench.c").is_file(), f"missing {KEM_DIR}/kem_bench.c")
        self.assertTrue((TLS_DIR / "tls_bench.c").is_file(), f"missing {TLS_DIR}/tls_bench.c")
        self.assertTrue((COMMON_DIR / "bench_common.h").is_file(), f"missing {COMMON_DIR}/bench_common.h")
        self.assertTrue((COMMON_DIR / "bench_common.c").is_file(), f"missing {COMMON_DIR}/bench_common.c")
        self.assertTrue(list(MEMCOUNT_DIR.glob("*.c")), f"missing allocation hook sources in {MEMCOUNT_DIR}")

    def test_no_per_algorithm_or_per_group_source_files(self) -> None:
        """No source file is named after an algorithm or TLS group."""
        offenders = []
        for path in SRC.rglob("*"):
            if path.is_file() and path.suffix in (".c", ".h"):
                if FORBIDDEN_NAME_RE.search(path.name):
                    offenders.append(str(path.relative_to(support.REPO_ROOT)))
        self.assertEqual(offenders, [], f"per-algorithm/per-group source files are not allowed: {offenders}")

    def test_exactly_one_entry_point_per_harness(self) -> None:
        for name, directory in (("kem_bench", KEM_DIR), ("tls_bench", TLS_DIR)):
            mains: list[str] = []
            for path in sorted(directory.glob("*.c")):
                text = strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
                if re.search(r"\bint\s+main\s*\(", text):
                    mains.append(path.name)
            self.assertEqual(mains, [f"{name}.c"], f"{name}: expected main() in exactly one source file, got {mains}")


class NoAlgorithmGroupNamesInC(unittest.TestCase):
    """Algorithm/group names must come from config, never from C branches."""

    def test_no_pq_algorithm_names_in_any_c_source(self) -> None:
        offenders: list[str] = []
        for path in c_sources(SRC):
            text = strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
            for lineno, line in enumerate(text.splitlines(), start=1):
                m = PQ_NAME_RE.search(line)
                if m:
                    offenders.append(f"{path.relative_to(support.REPO_ROOT)}:{lineno}: {m.group(0)!r} in: {line.strip()[:120]}")
        self.assertEqual(offenders, [], "post-quantum algorithm/group names must not appear in C code:\n" + "\n".join(offenders))

    def test_group_names_only_in_baseline_or_sigalg_config_in_tls_bench(self) -> None:
        """x25519 / P-256 may only appear as the documented baseline default or
        the fixed ECDSA P-256 signature/certificate configuration."""
        offenders: list[str] = []
        for path in c_sources(TLS_DIR):
            text = strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
            for lineno, line in enumerate(text.splitlines(), start=1):
                for m in FORBIDDEN_NAME_RE.finditer(line):
                    if ALLOWED_TLS_NAME_LINE.search(line):
                        continue
                    offenders.append(
                        f"{path.relative_to(support.REPO_ROOT)}:{lineno}: {m.group(0)!r} in: {line.strip()[:140]}"
                    )
        self.assertEqual(
            offenders,
            [],
            "TLS group/algorithm names in C may only be the baseline default or fixed P-256 sigalg/cert config:\n"
            + "\n".join(offenders),
        )

    def test_no_group_or_algorithm_name_branches(self) -> None:
        """No strcmp/switch-style branching on algorithm or group names."""
        branch_re = re.compile(
            r"\b(strcmp|strcasecmp|strncmp|strncasecmp|strstr|memcmp)\s*\([^;]*?"
            r"(kyber|hqc|bike|frodo|mceliece|ntru|saber|x25519|x448|p256|p384|p521)",
            re.IGNORECASE,
        )
        offenders = []
        for path in c_sources(SRC):
            text = strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
            for m in branch_re.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                offenders.append(f"{path.relative_to(support.REPO_ROOT)}:{line}: {m.group(0)[:100]}")
        self.assertEqual(offenders, [], "algorithm/group name comparison in C is not allowed: " + "; ".join(offenders))

    def test_no_hardcoded_algorithm_tables(self) -> None:
        """C sources must not contain hardcoded lists of KEM names or group names."""
        # e.g. {"Kyber768", "HQC-128", ...} or a table of group strings.
        table_re = re.compile(r'"\s*(Kyber|HQC|BIKE|Frodo|Classic-McEliece|NTRU|Saber|sntrup|ntrulpr)', re.IGNORECASE)
        offenders = []
        for path in c_sources(SRC):
            text = strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
            for m in table_re.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                offenders.append(f"{path.relative_to(support.REPO_ROOT)}:{line}: {m.group(0)!r}")
        self.assertEqual(offenders, [], "hardcoded algorithm name literal in C: " + "; ".join(offenders))


class GenericLoopsAndTimingRegions(unittest.TestCase):
    """One generic timing loop / one target per harness (DESIGN_SPEC 1, 4, 5.7)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.kem_raw = (KEM_DIR / "kem_bench.c").read_text(encoding="utf-8", errors="replace")
        cls.kem = strip_c_comments(cls.kem_raw)
        cls.tls_raw = (TLS_DIR / "tls_bench.c").read_text(encoding="utf-8", errors="replace")
        cls.tls = strip_c_comments(cls.tls_raw)

    # ---- kem_bench -------------------------------------------------------
    def test_kem_uses_liboqs_enumeration_not_hardcoded_algorithms(self) -> None:
        self.assertRegex(self.kem, r"OQS_KEM_alg_count\s*\(")
        self.assertRegex(self.kem, r"OQS_KEM_alg_identifier\s*\(")
        self.assertRegex(self.kem, r"OQS_KEM_new\s*\(")
        # No per-algorithm OQS_KEM_alg_<name> macros (e.g. OQS_KEM_alg_kyber_768):
        # only the generic enumeration helpers may be used.
        self.assertNotRegex(
            self.kem,
            r"\bOQS_KEM_alg_(?!count\b|identifier\b|is_enabled\b)[a-z]",
            "per-algorithm OQS_KEM_alg_* macro used instead of generic enumeration",
        )

    def test_kem_single_timed_call_switch(self) -> None:
        """All three KEM operations are timed by one timed_call() function."""
        body = extract_function(self.kem, "timed_call")
        self.assertEqual(len(re.findall(r"pqb_monotonic_ns\s*\(\s*\)", body)), 2,
                         "timed_call must contain exactly one clock pair (start/end)")
        for call in ("OQS_KEM_keypair", "OQS_KEM_encaps", "OQS_KEM_decaps"):
            self.assertEqual(body.count(call + "("), 1, f"{call} must appear exactly once in timed_call()")
        # The call must be selected by the generic op value, not by name.
        self.assertRegex(body, r"switch\s*\(\s*op\s*\)")
        self.assertIn("case OP_KEYGEN:", body)
        self.assertIn("case OP_ENCAPS:", body)
        self.assertIn("case OP_DECAPS:", body)

    def test_kem_single_operation_loop_and_timed_call_site(self) -> None:
        self.assertEqual(self.kem.count("timed_call("), 2,
                         "expected one definition and one call site of timed_call()")
        run_op = extract_function(self.kem, "run_operation")
        self.assertEqual(run_op.count("timed_call("), 1,
                         "the measured loop must call timed_call() exactly once")
        # A single generic loop dispatches all requested operations.
        self.assertRegex(self.kem, r"for\s*\(\s*op\s*=\s*0\s*;\s*op\s*<\s*OP_COUNT\s*;\s*op\+\+\s*\)")
        self.assertRegex(self.kem, r"run_operation\s*\(\s*c\s*,\s*a\s*,\s*op\s*,")
        # No second timing implementation: only the shared helper reads clocks
        # in the harness (validation self-test also uses pqb_monotonic_ns, but
        # it does not wrap the liboqs calls with a separate timing loop).
        self.assertNotIn("clock_gettime", self.kem)

    def test_kem_warmup_and_measure_share_one_loop(self) -> None:
        """Warmup + measured samples are emitted from run_operation's single loop."""
        run_op = extract_function(self.kem, "run_operation")
        self.assertRegex(run_op, r"for\s*\(\s*idx\s*=\s*0\s*;\s*idx\s*<\s*total\s*;\s*idx\+\+\s*\)")
        self.assertIn('is_warmup ? "warmup" : "measure"', run_op)
        self.assertIn("is_warmup = (idx < c->warmup)", run_op)

    def test_kem_respects_adaptive_budget(self) -> None:
        """Budget / iteration-cap logic lives in the one generic operation loop."""
        run_op = extract_function(self.kem, "run_operation")
        self.assertIn("time_budget", run_op)
        self.assertIn("iterations", run_op)
        self.assertIn("budget_exhausted", run_op)

    # ---- tls_bench -------------------------------------------------------
    def test_tls_uses_provider_capabilities_for_groups(self) -> None:
        self.assertIn("OSSL_PROVIDER_get_capabilities", self.tls)
        self.assertIn('"TLS-GROUP"', self.tls_raw)
        self.assertRegex(self.tls, r"SSL_set1_groups_list\s*\(\s*ssl\s*,\s*o->group\s*\)")
        self.assertIn("--list-groups", self.tls_raw)

    def test_tls_single_ssl_connect_and_accept_call_sites(self) -> None:
        self.assertEqual(len(re.findall(r"\bSSL_connect\s*\(\s*ssl\s*\)", self.tls)), 1,
                         "SSL_connect must have exactly one call site (client_attempt)")
        self.assertEqual(len(re.findall(r"\bSSL_accept\s*\(\s*ssl\s*\)", self.tls)), 1,
                         "SSL_accept must have exactly one call site (server_attempt)")
        self.assertEqual(self.tls.count("client_attempt("), 2,
                         "expected one definition and one call site of client_attempt()")
        self.assertEqual(self.tls.count("server_attempt("), 2,
                         "expected one definition and one call site of server_attempt()")

    def test_tls_client_timing_boundaries(self) -> None:
        body = extract_function(self.tls, "client_attempt")
        # Single narrow timing region: both clock reads surround only SSL_connect.
        self.assertGreaterEqual(len(re.findall(r"pqb_monotonic_ns\s*\(\s*\)", body)), 2,
                                "client_attempt must read the monotonic clock around SSL_connect()")
        seq = re.search(
            r"t_hs0\s*=\s*pqb_monotonic_ns\s*\(\s*\)\s*;\s*c0\s*=\s*pqb_cpu_ns\s*\(\s*\)\s*;"
            r".*?ret\s*=\s*SSL_connect\s*\(\s*ssl\s*\)\s*;.*?"
            r"t_hs1\s*=\s*pqb_monotonic_ns\s*\(\s*\)\s*;\s*c1\s*=\s*pqb_cpu_ns\s*\(\s*\)\s*;",
            body,
            re.DOTALL,
        )
        self.assertIsNotNone(seq, "client TLS duration must span exactly SSL_connect() with the documented clock pair")
        self.assertTrue("s->duration_ns = t_hs1 - t_hs0" in body,
                        "client duration_ns must be computed from the SSL_connect() clock pair")
        # No other function may time SSL_connect.
        other = self.tls.replace(body, "")
        self.assertIsNone(re.search(r"\bSSL_connect\s*\(", other),
                          "SSL_connect() must be called from client_attempt() only")

    def test_tls_server_timing_boundaries(self) -> None:
        body = extract_function(self.tls, "server_attempt")
        seq = re.search(
            r"t_hs0\s*=\s*pqb_monotonic_ns\s*\(\s*\)\s*;\s*c0\s*=\s*pqb_cpu_ns\s*\(\s*\)\s*;"
            r".*?ret\s*=\s*SSL_accept\s*\(\s*ssl\s*\)\s*;.*?"
            r"t_hs1\s*=\s*pqb_monotonic_ns\s*\(\s*\)\s*;\s*c1\s*=\s*pqb_cpu_ns\s*\(\s*\)\s*;",
            body,
            re.DOTALL,
        )
        self.assertIsNotNone(seq, "server TLS duration must span exactly SSL_accept() with the documented clock pair")
        self.assertTrue("s->duration_ns = t_hs1 - t_accept" in body,
                        "server duration_ns must run from just after accept() to after SSL_accept()")
        other = self.tls.replace(body, "")
        self.assertIsNone(re.search(r"\bSSL_accept\s*\(", other),
                          "SSL_accept() must be called from server_attempt() only")

    def test_tls_single_connection_loop(self) -> None:
        """One loop handles warmup + measured connections for the single target group."""
        # --handshakes + --warmup gives one total; the main path iterates that
        # count through the generic attempt functions.
        self.assertRegex(self.tls, r"o->total\s*=\s*o->handshakes\s*\+\s*o->warmup")
        for fn in ("client_attempt", "server_attempt"):
            self.assertEqual(len(re.findall(rf"\b{fn}\s*\(", self.tls)), 2,
                             f"{fn} must have exactly one call site")
        # No per-group loop or table: group is a single option string.
        self.assertRegex(self.tls, r"SSL_CTX_set1_groups_list\s*\([^;]*o->group")
        # Both client and server configure exactly the one target group.
        self.assertEqual(len(re.findall(r"SSL_set1_groups_list\s*\(\s*ssl\s*,\s*o->group\s*\)", self.tls)), 2)

    def test_tls_no_resumption_tickets_or_early_data(self) -> None:
        for token in (
            "SSL_CTX_set_num_tickets",
            "SSL_OP_NO_TICKET",
            "SSL_CTX_set_max_early_data",
            "SSL_session_reused",
            "SSL_CTX_set_session_cache_mode",
            "SSL_SESS_CACHE_OFF",
            "TLS1_3_VERSION",
            "TLS_AES_128_GCM_SHA256",
        ):
            self.assertIn(token, self.tls_raw, f"missing TLS invariant token in tls_bench.c: {token}")
        # HRR magic must be present for detection.
        self.assertRegex(self.tls, r"cf21ad74|<TLS_HRR_RANDOM>|TLS_HRR_RANDOM")
        self.assertIn("TLS_HRR_RANDOM", self.tls)

    def test_tls_loopback_security_guard(self) -> None:
        """Binding must be restricted to loopback / explicitly allowed isolated subnets."""
        for token in ("127.0.0.1", "PQ_BENCH_ALLOWED_SUBNETS", "--allow-subnet",
                      "sockaddr_allowed", "resolve_guarded"):
            self.assertIn(token, self.tls_raw, f"missing bind-host security guard token: {token}")

    def test_memcount_hook_is_algorithm_agnostic(self) -> None:
        for path in c_sources(MEMCOUNT_DIR):
            text = strip_c_comments(path.read_text(encoding="utf-8", errors="replace"))
            self.assertNotRegex(text, FORBIDDEN_NAME_RE, f"algorithm/group name in {path.name}")
            self.assertNotIn("OQS_", text, f"memcount must not depend on liboqs internals ({path.name})")
            self.assertNotIn("SSL_", text, f"memcount must not depend on OpenSSL internals ({path.name})")


class SharedSchemaAndHelpers(unittest.TestCase):
    """Both harnesses share the common schema/helpers and build configuration."""

    def test_both_harnesses_include_and_use_common_helpers(self) -> None:
        for name, directory in (("kem_bench", KEM_DIR), ("tls_bench", TLS_DIR)):
            text = strip_c_comments((directory / f"{name}.c").read_text(encoding="utf-8", errors="replace"))
            for needle, label in (
                ('#include "bench_common.h"', "include bench_common.h"),
                ("pqb_process_begin(", "use shared pqb_process_begin"),
                ("pqb_process_end(", "use shared pqb_process_end"),
                ("pqb_json_string(", "use shared JSON escaping"),
            ):
                self.assertTrue(needle in text, f"{name}: must {label}")
        common_h = (COMMON_DIR / "bench_common.h").read_text(encoding="utf-8", errors="replace")
        self.assertIn('PQB_SCHEMA_VERSION "1.0"', common_h)
        self.assertIn("pqb_process_begin", common_h)
        self.assertIn("pqb_process_end", common_h)

    def test_shared_process_json_writer_used_by_both(self) -> None:
        common_c = (COMMON_DIR / "bench_common.c").read_text(encoding="utf-8", errors="replace")
        for needle, label in (
            ("pqb_process_end", "process writer function"),
            ("record_type", "process record_type"),
            ("process", "process record kind"),
            ("rss", "rss block"),
            ("affinity", "affinity block"),
            ("memory_hook", "memory_hook block"),
        ):
            self.assertTrue(needle in common_c, f"bench_common.c process writer missing {label}")

    def test_cmake_builds_generic_targets_and_shared_library(self) -> None:
        cmake = (support.REPO_ROOT / "CMakeLists.txt").read_text(encoding="utf-8", errors="replace")
        self.assertIn("add_library(pqb_common STATIC", cmake)
        self.assertRegex(cmake, r"add_executable\(kem_bench\s+\$\{KEM_SOURCES\}\)")
        self.assertRegex(cmake, r"add_executable\(tls_bench\s+\$\{TLS_SOURCES\}\)")
        self.assertRegex(cmake, r"file\(GLOB KEM_SOURCES[^)]*src/kem_bench/\*\.c")
        self.assertRegex(cmake, r"file\(GLOB TLS_SOURCES[^)]*src/tls_bench/\*\.c")
        # Both harnesses link the shared helper library.
        self.assertRegex(cmake, r"target_link_libraries\(kem_bench PRIVATE pqb_common\b")
        self.assertRegex(cmake, r"target_link_libraries\(tls_bench PRIVATE pqb_common\b")
        # No per-algorithm/per-group CMake target or source list.
        self.assertNotRegex(cmake, r"(?i)(kyber|hqc|bike|frodo|mceliece|ntru|saber|x25519)")
        # The perf/PQ algorithm lists live in config, not in the build.
        self.assertNotIn("add_executable(kem_bench_", cmake)
        self.assertNotIn("add_executable(tls_bench_", cmake)

    def test_config_is_the_only_source_of_algorithm_metadata(self) -> None:
        """Algorithm/group metadata is configured in YAML, not compiled in."""
        overrides = support.load_yaml_file(support.CONFIG_DIR / "algorithms.overrides.yaml")
        kems = overrides.get("kems") or {}
        self.assertIn("Kyber768", kems)
        self.assertIn("HQC-128", kems)
        self.assertIn("BIKE-L1", kems)
        self.assertEqual(kems["Kyber768"].get("family"), "lattice")
        self.assertEqual(kems["HQC-128"].get("family"), "code")
        self.assertEqual(kems["BIKE-L1"].get("family"), "code")
        # Classic McEliece is recorded as not TLS-exposed (provider limitation).
        mceliece = kems.get("Classic-McEliece-348864") or {}
        self.assertIsNone(mceliece.get("tls_name"), "Classic-McEliece-348864 must not map to a TLS group")
        self.assertEqual(mceliece.get("tls_status"), "not_exposed_by_provider")
        # Baseline groups are declared in config, not in C.
        baselines = overrides.get("baselines") or []
        names = {b.get("group") for b in baselines if isinstance(b, dict)}
        self.assertIn("x25519", names)
        self.assertIn("P-256", names)
        bench = support.load_yaml_file(support.CONFIG_DIR / "bench.yaml")
        self.assertEqual((bench.get("tls") or {}).get("primary_baseline"), "x25519")


if __name__ == "__main__":
    unittest.main(verbosity=2)
