#!/usr/bin/env bash
# Run the pqbench verification/test suite (stdlib unittest discovery).
#
# Usage:
#   scripts/run_tests.sh                 # full suite (real harness + synthetic + static)
#   scripts/run_tests.sh -v              # extra unittest flags are passed through
#   PQB_TEST_LOG=/tmp/tests.log scripts/run_tests.sh
#   PYTHON=python3.12 scripts/run_tests.sh
#
# The suite skips optional capabilities (toolchain/harness binaries, matplotlib,
# root+netem) with explicit reasons.  It never modifies production results or
# config: run outputs go to temporary directories, and tests that need modified
# config use a temporary copy (discovery writes to temporary --output/--log-dir
# paths).  A failing baseline smoke is a test failure, never a skip.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
export PYTHONPATH="$ROOT/python${PYTHONPATH:+:$PYTHONPATH}"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "error: python interpreter not found: $PY (set PYTHON=...)" >&2
  exit 2
fi

LOG="${PQB_TEST_LOG:-$(mktemp -t pqbench-tests-XXXXXX.log)}"
START=$(date +%s)
echo "=== pqbench test suite ==="
echo "repo    : $ROOT"
echo "python  : $("$PY" --version 2>&1)"
echo "command : $PY -m unittest discover -s tests -v $*"
echo "log     : $LOG"
echo

# Facts that explain the skip profile in the log.
if [ -d "$ROOT/build/bench/bin" ]; then
  echo "harness binaries: $(ls "$ROOT/build/bench/bin" 2>/dev/null | tr '\n' ' ')"
else
  echo "harness binaries: <build/bench/bin absent>"
fi
if [ -f "$ROOT/config/algorithms.yaml" ]; then
  echo "inventory       : config/algorithms.yaml present"
else
  echo "inventory       : config/algorithms.yaml absent (inventory tests will skip)"
fi
echo

"$PY" -m unittest discover -s tests -v "$@" 2>&1 | tee "$LOG"
RC=${PIPESTATUS[0]}
END=$(date +%s)

# Summarise counts and skip reasons from the verbose unittest log.
"$PY" - "$LOG" <<'PY'
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
lines = text.splitlines()

ran = None
for line in lines:
    m = re.match(r"^Ran (\d+) tests? in ([\d.]+)s", line)
    if m:
        ran = (int(m.group(1)), float(m.group(2)))
status_line = next((ln for ln in reversed(lines) if re.match(r"^(OK|FAILED)\b", ln)), "")
failures = errors = skipped = 0
m = re.search(r"failures=(\d+)", status_line)
if m:
    failures = int(m.group(1))
m = re.search(r"errors=(\d+)", status_line)
if m:
    errors = int(m.group(1))
m = re.search(r"skipped=(\d+)", status_line)
if m:
    skipped = int(m.group(1))
total = ran[0] if ran else 0
passed = max(0, total - failures - errors - skipped)

skip_reasons = []
for line in lines:
    for reason in re.findall(r"skipped '([^']*)'", line):
        if reason not in skip_reasons:
            skip_reasons.append(reason)

failed_tests = []
for line in lines:
    m = re.match(r"^(FAIL|ERROR): (\S+) \(([^)]+)\)", line)
    if m:
        failed_tests.append(f"{m.group(1)} {m.group(2)} ({m.group(3)})")

print("=== summary ===")
print(f"total={total} passed={passed} failed={failures} errors={errors} skipped={skipped}"
      + (f" duration={ran[1]:.1f}s" if ran else ""))
if failed_tests:
    print("failed/errored tests:")
    for item in failed_tests:
        print(f"  - {item}")
if skip_reasons:
    print("skipped with reasons:")
    for reason in skip_reasons:
        print(f"  - {reason}")
else:
    print("skipped with reasons: (none)")
PY

echo "duration: $((END - START))s"
echo "log: $LOG"
if [ "$RC" -eq 0 ]; then
  echo "RESULT: PASS"
else
  echo "RESULT: FAIL (exit $RC) — see $LOG"
fi
exit "$RC"
