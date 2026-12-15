"""Thin bridge to the aggregation/reporting layer (``pqbench.analysis``).

The orchestration layer does not aggregate or format results itself; it calls
the analysis API owned by the reporting module:

* ``analyze_run(run_dir, config=None, inventory=None, metadata=None, make_figures=True)``
* ``regenerate_report(run_dir, make_figures=True)``

If the module is unavailable, callers get a clear exit-3 error for explicit
``analyze`` while ``run``/``kem``/``tls`` record a warning and keep raw data.
"""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Any, Mapping, Optional

from .errors import ExitCode, PqbenchError


def analysis_module():
    try:
        import pqbench.analysis as analysis  # type: ignore
    except Exception as exc:  # ImportError or a broken module
        raise PqbenchError(
            "aggregation/reporting module pqbench.analysis is unavailable",
            ExitCode.ENV,
            detail=f"{type(exc).__name__}: {exc}",
            hint="the report layer (python/pqbench/analysis.py) must be present; raw data is preserved",
        ) from exc
    return analysis


def analysis_available() -> bool:
    try:
        analysis_module()
        return True
    except PqbenchError:
        return False


def run_analysis(
    run_dir: os.PathLike | str,
    *,
    make_figures: bool = True,
    config: Optional[Mapping[str, Any]] = None,
    inventory: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Aggregate raw data in ``run_dir`` and write summary/report/figures."""
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise PqbenchError(f"run directory not found: {run_dir}", ExitCode.USAGE)
    mod = analysis_module()
    fn = getattr(mod, "analyze_run", None)
    if fn is None:
        raise PqbenchError(
            "pqbench.analysis does not expose analyze_run()",
            ExitCode.ENV,
            hint="update the report layer (report-dev owns python/pqbench/analysis.py)",
        )
    try:
        return fn(
            run_dir,
            config=dict(config) if config is not None else None,
            inventory=dict(inventory) if inventory is not None else None,
            metadata=dict(metadata) if metadata is not None else None,
            make_figures=bool(make_figures),
        )
    except PqbenchError:
        raise
    except (FileNotFoundError, NotADirectoryError, PermissionError) as exc:
        raise PqbenchError(
            f"cannot analyze run directory {run_dir}: {exc}",
            ExitCode.USAGE,
        ) from exc
    except Exception as exc:
        raise PqbenchError(
            f"analysis/report generation failed for {run_dir}",
            ExitCode.ENV,
            detail=f"{type(exc).__name__}: {exc}",
            hint="raw data is preserved; see the traceback in logs and re-run `pqbench analyze --run-dir`",
        ) from exc


def regenerate(
    run_dir: os.PathLike | str,
    *,
    make_figures: bool = True,
) -> dict:
    """Re-aggregate an existing run directory from raw + config snapshots."""
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        raise PqbenchError(f"run directory not found: {run_dir}", ExitCode.USAGE)
    mod = analysis_module()
    fn = getattr(mod, "regenerate_report", None) or getattr(mod, "analyze_run_dir", None) or getattr(mod, "analyze_run", None)
    if fn is None:
        raise PqbenchError(
            "pqbench.analysis does not expose regenerate_report()/analyze_run()",
            ExitCode.ENV,
        )
    try:
        try:
            return fn(run_dir, make_figures=bool(make_figures))
        except TypeError:
            return fn(run_dir)
    except PqbenchError:
        raise
    except (FileNotFoundError, NotADirectoryError, PermissionError, ValueError) as exc:
        raise PqbenchError(
            f"cannot analyze run directory {run_dir}: {exc}",
            ExitCode.USAGE,
        ) from exc
    except Exception as exc:
        raise PqbenchError(
            f"analysis/report regeneration failed for {run_dir}",
            ExitCode.ENV,
            detail=f"{type(exc).__name__}: {exc}",
            hint="raw data is preserved; inspect the traceback and report this to the report layer owner",
        ) from exc


def format_analyze_error(exc: BaseException) -> str:
    return "".join(traceback.format_exception_only(type(exc), exc)).strip()
