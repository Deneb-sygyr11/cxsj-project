"""pqbench - orchestration, discovery and runners for the PQ KEM TLS benchmark.

This package owns the Python orchestration layer described in
``docs/DESIGN_SPEC.md`` sections 4-5:

* environment classification and the formal-data guard,
* configuration/profile loading with ``PQ_BENCH_*`` overrides,
* dynamic discovery of liboqs KEMs and provider TLS groups,
* KEM/TLS benchmark runners and run-directory metadata/manifest generation,
* the ``pqbench`` command line interface.

Aggregation/statistics/reporting lives in ``pqbench.analysis`` (owned by the
reporting module); the orchestration layer only calls into it.
"""

from __future__ import annotations

__version__ = "1.0.0"
SCHEMA_VERSION = "1.0"
TOOL_VERSION = "1.0.0"

__all__ = ["__version__", "SCHEMA_VERSION", "TOOL_VERSION"]
