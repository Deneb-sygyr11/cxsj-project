"""Error types and process exit codes for pqbench.

Exit codes follow docs/DESIGN_SPEC.md section 5.2:

* 0 success
* 2 usage/config error
* 3 environment/toolchain unavailable or forbidden (incl. formal guard)
* 4 baseline/required validation failed or correctness failure
* 5 requested target group/algorithm failed (all failures recorded; strict)
* 6 required RTT scenario unavailable/permission denied
"""

from __future__ import annotations

from enum import IntEnum
from typing import Any, Mapping, Optional


class ExitCode(IntEnum):
    OK = 0
    USAGE = 2
    ENV = 3
    BASELINE = 4
    TARGET = 5
    RTT = 6
    INTERRUPTED = 130


class PqbenchError(Exception):
    """An expected, user-facing failure carrying a process exit code."""

    def __init__(
        self,
        message: str,
        code: int | ExitCode = ExitCode.USAGE,
        *,
        detail: Optional[str] = None,
        hint: Optional[str] = None,
        data: Optional[Mapping[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = str(message)
        self.code = ExitCode(int(code))
        self.detail = detail
        self.hint = hint
        self.data = dict(data) if data else None

    def __str__(self) -> str:
        return self.message

    def render(self) -> str:
        """Multi-line user-facing rendering used by the CLI."""
        lines = [f"error: {self.message}"]
        if self.detail:
            for ln in str(self.detail).rstrip().splitlines():
                lines.append(f"  {ln}")
        if self.hint:
            lines.append(f"hint: {self.hint}")
        lines.append(f"exit code: {int(self.code)}")
        return "\n".join(lines)


def is_usage_error(exc: BaseException) -> bool:
    return isinstance(exc, PqbenchError) and exc.code == ExitCode.USAGE
