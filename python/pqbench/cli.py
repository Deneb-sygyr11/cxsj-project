"""Command line interface for pqbench (``python3 -m pqbench`` / ``./pqbench``).

Exit codes (docs/DESIGN_SPEC.md section 5.2):
  0 success; 2 usage/config; 3 environment/toolchain/formal guard;
  4 baseline/required validation or correctness; 5 explicit target failure
  (or --strict); 6 required RTT scenario unavailable.
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from typing import Optional, Sequence

from . import __version__
from .config import load_context
from .errors import ExitCode, PqbenchError
from .run import (
    cmd_algorithms,
    cmd_analyze,
    cmd_discover,
    cmd_groups,
    cmd_kem,
    cmd_profiles,
    cmd_run,
    cmd_tls,
    cmd_validate,
    cmd_version,
)
from .util import Logger


EPILOG = """\
exit codes:
  0  success
  2  usage/config error (bad flags, malformed config, unknown profile/group/algorithm/scenario,
     non-empty --output-dir without --force)
  3  environment/toolchain unavailable or forbidden (missing harness binaries/toolchain,
     formal guard on WSL2/container/Windows, native Windows, missing inventory with --no-discover)
  4  baseline/required validation failed or correctness failure
  5  requested target group/algorithm failed (or --strict with any failure recorded)
  6  required RTT scenario unavailable (netem permission/availability; see --allow-missing-rtt)

examples:
  ./pqbench validate --smoke
  ./pqbench discover
  ./pqbench run --groups x25519,kyber768,hqc128,p384_kyber768 --iterations 3 --warmup 1
  ./pqbench run --mode formal --allow-dev-environment --skip-memory     # WSL2: dev-validation only
  ./pqbench tls --group kyber768 --scenario rtt_0ms --skip-memory
  ./pqbench analyze --run-dir results/<run-id>
  ./pqbench groups --refresh
"""


def _add_common(parser: argparse.ArgumentParser, *, top: bool = False) -> None:
    def default(value):
        # Root parser carries the real defaults; subparsers use SUPPRESS so that
        # options given before the subcommand are not overwritten by subparser
        # defaults (argparse merges subparser namespaces into the parent one).
        return value if top else argparse.SUPPRESS

    parser.add_argument("--config-dir", dest="config_dir", default=default(None), metavar="DIR", help="configuration directory (default: <repo>/config)")
    parser.add_argument("--profile", dest="profile", default=default(None), metavar="NAME", help="toolchain profile (default: default_profile in config/toolchains.yaml)")
    parser.add_argument("--build-dir", dest="build_dir", default=default(None), metavar="DIR", help="harness build directory (overrides paths.build_dir / PQ_BENCH_BUILD_DIR)")
    parser.add_argument("--output-dir", dest="output_dir", default=default(None), metavar="DIR", help="run directory to create/reuse (for kem/tls/run)")
    parser.add_argument("--overrides", dest="overrides", default=default(None), metavar="PATH", help="local algorithm overrides merged over config/algorithms.overrides.yaml")
    parser.add_argument("-v", "--verbose", dest="verbose", action="store_true", default=default(False), help="verbose diagnostics")
    parser.add_argument("-q", "--quiet", dest="quiet", action="store_true", default=default(False), help="suppress progress output (errors only)")
    parser.add_argument("--json", dest="json", action="store_true", default=default(False), help="print machine-readable JSON on stdout")


def _add_mode_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--mode",
        dest="mode",
        choices=["auto", "formal", "validation"],
        default="auto",
        help="data classification mode (auto: formal only on eligible bare metal/VM; WSL2/container are validation)",
    )
    parser.add_argument(
        "--allow-dev-environment",
        dest="allow_dev_environment",
        action="store_true",
        default=False,
        help="allow --mode formal on WSL2/container/VM-ineligible hosts; data is still recorded as development-validation",
    )


def _add_selection(parser: argparse.ArgumentParser, *, groups: bool = True, algorithms: bool = True, scenarios: bool = True) -> None:
    if algorithms:
        parser.add_argument("--algorithms", "--algorithm", dest="algorithms", action="append", default=None, metavar="A[,B]", help="KEM algorithm(s), comma separated (default: all discovered)")
    if groups:
        parser.add_argument("--groups", "--group", dest="groups", action="append", default=None, metavar="G[,H]", help="TLS group(s), comma separated (default: all benchmarked discovered groups)")
    if scenarios:
        parser.add_argument("--scenarios", "--scenario", "--rtt-scenarios", dest="scenarios", action="append", default=None, metavar="ID[,ID]", help="RTT scenario id(s), comma separated (default: all configured)")


def _add_run_controls(parser: argparse.ArgumentParser, *, force: bool = True, strict: bool = True) -> None:
    if force:
        parser.add_argument("--force", dest="force", action="store_true", default=False, help="replace known artifacts in an existing non-empty run directory")
    if strict:
        parser.add_argument("--strict", dest="strict", action="store_true", default=False, help="exit 5 if any group/algorithm failure was recorded")
    parser.add_argument("--no-figures", dest="no_figures", action="store_true", default=False, help="skip figure generation in the report layer")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pqbench",
        description="PQ KEM TLS benchmark platform: discovery, KEM/TLS runners, metadata/manifest and reporting.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _add_common(parser, top=True)
    parser.add_argument("--version", dest="version_flag", action="store_true", default=False, help="print version and exit")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    def add(name: str, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text, description=help_text, epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
        _add_common(p)
        return p

    p = add("profiles", "list toolchain profiles from config/toolchains.yaml and their build state")

    p = add("groups", "list discovered TLS groups (category/family/status)")
    p.add_argument("--refresh", action="store_true", default=False, help="run discovery first")
    p.add_argument("--no-smoke", action="store_true", default=False, help="with --refresh: skip smoke tests (fast inventory refresh)")

    p = add("algorithms", "list discovered KEM algorithms from the inventory")
    p.add_argument("--refresh", action="store_true", default=False, help="run discovery first")
    p.add_argument("--no-smoke", action="store_true", default=False, help="with --refresh: skip smoke tests")

    p = add("discover", "discover liboqs KEMs and provider TLS groups, smoke-test them, write config/algorithms.yaml + docs/ALGORITHMS.md")
    p.add_argument("--no-smoke", action="store_true", default=False, help="list + classify only (no smoke runs)")
    p.add_argument("--smoke-kem", action="store_true", default=False, help="force KEM self-test smoke even if config disables it")
    p.add_argument("--smoke-tls", action="store_true", default=False, help="force TLS handshake smoke even if config disables it")
    p.add_argument("--output", default=None, metavar="PATH", help="inventory output path (default: config/algorithms.yaml)")
    p.add_argument("--report", default=None, metavar="PATH", help="markdown report path (default: docs/ALGORITHMS.md)")
    p.add_argument("--log-dir", default=None, metavar="DIR", help="raw discovery log directory")
    p.add_argument("--strict", action="store_true", default=False, help="exit 5 if any non-baseline smoke test fails")

    p = add("kem", "run KEM primitive benchmarks (one process per algorithm + memory probe + optional perf)")
    p.add_argument("--algorithm", "--algorithms", dest="algorithm", action="append", default=None, metavar="A[,B]", help="algorithm(s), comma separated (default: all discovered liboqs KEMs)")
    p.add_argument("--operations", default=None, metavar="LIST", help="comma list of keygen,encaps,decaps (default: config kem.operations)")
    p.add_argument("--warmup", type=int, default=None, help="warmup samples per operation (CLI overrides config/per-algorithm)")
    p.add_argument("--iterations", type=int, default=None, help="max measured samples per operation (CLI overrides config/per-algorithm)")
    p.add_argument("--time-budget", dest="time_budget", type=float, default=None, help="per-operation time budget seconds (CLI overrides config/per-algorithm)")
    p.add_argument("--no-memory", action="store_true", default=False, help="skip LD_PRELOAD heap memory probes (and do not require libmemcount.so)")
    p.add_argument("--no-perf", action="store_true", default=False, help="skip optional perf stat attempts")
    _add_run_controls(p, strict=False)
    _add_mode_args(p)

    p = add("tls", "run TLS 1.3 handshake benchmarks across RTT scenarios (baseline first, affinity, memory probes, long run)")
    _add_selection(p, algorithms=False)
    p.add_argument("--warmup", type=int, default=None, help="warmup handshakes per group (CLI overrides config/per-group)")
    p.add_argument("--iterations", type=int, default=None, help="measured handshakes per group (CLI overrides config/per-group)")
    p.add_argument("--baseline", default=None, metavar="GROUP", help="baseline group for slowdowns (default: analysis.baseline_group / x25519)")
    p.add_argument("--skip-memory", action="store_true", default=False, help="skip heap probe and long-run RSS traces")
    p.add_argument("--skip-long-run", action="store_true", default=False, help="skip the long-run RSS trace (heap probe still runs)")
    p.add_argument("--allow-missing-rtt", action="store_true", default=False, help="downgrade a required-but-unavailable RTT scenario to a recorded skip instead of exit 6")
    p.add_argument("--require-rtt", action="store_true", default=False, help="require every selected RTT scenario (exit 6 if unavailable)")
    p.add_argument("--strict-affinity", action="store_true", default=False, help="fail (exit 3) if configured CPU pinning is unavailable")
    _add_run_controls(p, strict=False)
    _add_mode_args(p)

    p = add("run", "run the full matrix: discovery -> KEM -> TLS (0ms + netem RTT) -> memory/long-run -> aggregation/report")
    _add_selection(p)
    p.add_argument("--warmup", type=int, default=None, help="warmup samples/handshakes (CLI overrides config)")
    p.add_argument("--iterations", type=int, default=None, help="measured samples/handshakes (CLI overrides config)")
    p.add_argument("--time-budget", dest="time_budget", type=float, default=None, help="KEM per-operation time budget seconds")
    p.add_argument("--baseline", default=None, metavar="GROUP", help="baseline group for slowdowns (default: analysis.baseline_group / x25519)")
    p.add_argument("--skip-kem", action="store_true", default=False, help="skip KEM benchmarks")
    p.add_argument("--skip-tls", action="store_true", default=False, help="skip TLS benchmarks")
    p.add_argument("--skip-memory", action="store_true", default=False, help="skip heap probes and long-run RSS traces (and do not require libmemcount.so)")
    p.add_argument("--skip-long-run", action="store_true", default=False, help="skip the long-run RSS trace")
    p.add_argument("--skip-perf", action="store_true", default=False, help="skip optional perf stat attempts")
    p.add_argument("--no-discover", action="store_true", default=False, help="reuse config/algorithms.yaml without running discovery")
    p.add_argument("--no-smoke", action="store_true", default=False, help="run discovery without smoke tests")
    p.add_argument("--allow-missing-rtt", action="store_true", default=False, help="downgrade a required-but-unavailable RTT scenario to a recorded skip instead of exit 6")
    p.add_argument("--require-rtt", action="store_true", default=False, help="require every selected RTT scenario (exit 6 if unavailable)")
    p.add_argument("--strict-affinity", action="store_true", default=False, help="fail (exit 3) if configured CPU pinning is unavailable")
    _add_run_controls(p)
    _add_mode_args(p)

    p = add("analyze", "re-aggregate raw JSONL in a run directory and regenerate summary/report/figures")
    p.add_argument("--run-dir", dest="run_dir", required=True, metavar="DIR", help="existing run directory")
    p.add_argument("--no-figures", dest="no_figures", action="store_true", default=False, help="skip figure generation")

    p = add("validate", "check environment classification, toolchain, provider, binaries, cert generation, groups and inventory")
    p.add_argument("--smoke", action="store_true", default=False, help="also run KEM self-test + one TLS handshake per group in a temporary directory")
    _add_mode_args(p)

    p = add("version", "print version and environment information")
    return parser


def _print_error(exc: PqbenchError, logger: Logger, json_mode: bool) -> None:
    if json_mode:
        print(
            json.dumps(
                {
                    "error": exc.message,
                    "exit_code": int(exc.code),
                    "detail": exc.detail,
                    "hint": exc.hint,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(exc.render(), file=sys.stderr, flush=True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    try:
        args = parser.parse_args(raw_argv)
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else 0
    logger = Logger(verbose=bool(getattr(args, "verbose", False)), quiet=bool(getattr(args, "quiet", False)), json_mode=bool(getattr(args, "json", False)))
    json_mode = bool(getattr(args, "json", False))
    command = getattr(args, "command", None)

    if getattr(args, "version_flag", False) and not command:
        print(f"pqbench {__version__}")
        return 0
    if not command:
        parser.print_help()
        return int(ExitCode.USAGE)

    try:
        overrides_path = getattr(args, "overrides", None) if command in ("discover", "run") else None
        ctx = load_context(
            config_dir=getattr(args, "config_dir", None),
            profile=getattr(args, "profile", None),
            build_dir=getattr(args, "build_dir", None),
            overrides_path=overrides_path,
        )
        dispatch = {
            "discover": cmd_discover,
            "kem": cmd_kem,
            "tls": cmd_tls,
            "run": cmd_run,
            "analyze": cmd_analyze,
            "validate": cmd_validate,
            "profiles": cmd_profiles,
            "groups": cmd_groups,
            "algorithms": cmd_algorithms,
            "version": cmd_version,
        }
        fn = dispatch.get(command)
        if fn is None:
            raise PqbenchError(f"unknown command: {command}", ExitCode.USAGE)
        rc = fn(ctx, logger, args, raw_argv)
        return int(rc or 0)
    except PqbenchError as exc:
        _print_error(exc, logger, json_mode)
        return int(exc.code)
    except KeyboardInterrupt:
        print("pqbench: interrupted", file=sys.stderr)
        return int(ExitCode.INTERRUPTED)
    except BrokenPipeError:
        return 0
    except Exception as exc:  # unexpected internal error: show traceback, never silently succeed
        if getattr(args, "verbose", False):
            traceback.print_exc()
        else:
            traceback.print_exc()
        if json_mode:
            print(json.dumps({"error": f"internal error: {type(exc).__name__}: {exc}", "exit_code": int(ExitCode.ENV)}, indent=2))
        else:
            print(f"error: unexpected internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return int(ExitCode.ENV)
    finally:
        try:
            logger.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
