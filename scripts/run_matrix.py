#!/usr/bin/env python3
"""Wrapper: run the full benchmark matrix (``pqbench run``).

Thin compatibility entry point required by docs/DESIGN_SPEC.md; all logic lives
in ``python/pqbench/run.py``.  Extra arguments are passed through, e.g.::

    python3 scripts/run_matrix.py --groups x25519,kyber768 --iterations 3
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))

from pqbench.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["run", *sys.argv[1:]]))
