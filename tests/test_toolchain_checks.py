"""Read-only toolchain/harness readiness checks via the build scripts.

``scripts/build_toolchain.sh --check`` and ``scripts/build_bench.sh --check``
verify the pinned versions, provider counts, handshakes, RPATH and artifact
presence without modifying anything.  These tests never call ``--clean`` or
``--force`` and never rebuild; they skip cleanly when the build is absent.
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

import support

SCRIPTS = support.REPO_ROOT / "scripts"


def _run(cmd, timeout=180):
    return subprocess.run(
        ["bash", *[str(c) for c in cmd]],
        cwd=str(support.REPO_ROOT), env=support.clean_env(),
        capture_output=True, text=True, errors="replace", timeout=timeout,
    )


class ToolchainCheckScripts(unittest.TestCase):
    def test_build_bench_check(self):
        script = SCRIPTS / "build_bench.sh"
        if not script.is_file():
            self.skipTest("scripts/build_bench.sh not present yet")
        if support.toolchain_missing_reason(("kem_bench", "tls_bench", "libmemcount")) is not None:
            self.skipTest(support.toolchain_missing_reason(("kem_bench", "tls_bench", "libmemcount")) or "build not ready")
        proc = _run([script, "--check"])
        self.assertEqual(proc.returncode, 0,
                         f"build_bench.sh --check failed ({proc.returncode})\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
        out = (proc.stdout + proc.stderr).lower()
        self.assertTrue(any(tok in out for tok in ("pass", "ok", "check")), f"unexpected check output: {out[:500]}")
        # Unknown option is a usage error (exit 2).
        bad = _run([script, "--definitely-not-an-option"])
        self.assertEqual(bad.returncode, 2, f"expected exit 2 for bad option, got {bad.returncode}")
        # A bogus build directory must fail verification (exit 1), not silently pass.
        missing = _run([script, "--check", "--build-dir", "/tmp/pqbench-build-does-not-exist-xyz"])
        self.assertIn(missing.returncode, (1, 2), f"bogus build dir should fail, got {missing.returncode}")
        self.assertTrue(any(tok in (missing.stdout + missing.stderr).lower() for tok in ("not exist", "missing", "fail")))

    def test_build_toolchain_check(self):
        script = SCRIPTS / "build_toolchain.sh"
        if not script.is_file():
            self.skipTest("scripts/build_toolchain.sh not present yet")
        if not support.OPENSSL_PREFIX.is_dir() or not (support.PROVIDER_PREFIX / "lib" / "oqsprovider.so").is_file():
            self.skipTest(f"pinned toolchain not installed under {support.TOOLCHAIN_PREFIX}")
        proc = _run([script, "--check", "--no-smoke"], timeout=240)
        self.assertEqual(proc.returncode, 0,
                         f"build_toolchain.sh --check --no-smoke failed ({proc.returncode})\n"
                         f"{proc.stdout[-2500:]}\n{proc.stderr[-2500:]}")
        out = (proc.stdout + proc.stderr).lower()
        self.assertIn("openssl", out)
        self.assertTrue(any(tok in out for tok in ("pass", "ok", "verified", "check")), f"unexpected output: {out[:500]}")
        # Missing prefix -> verification failure (exit 1), clear message.
        bad_prefix = _run([script, "--check", "--no-smoke", "--prefix", "/tmp/pqbench-no-such-prefix-xyz"], timeout=120)
        self.assertEqual(bad_prefix.returncode, 1,
                         f"bogus --prefix should fail verification with exit 1, got {bad_prefix.returncode}\n"
                         f"{bad_prefix.stdout[-800:]}\n{bad_prefix.stderr[-800:]}")
        self.assertTrue(any(tok in (bad_prefix.stdout + bad_prefix.stderr).lower() for tok in ("fail", "missing", "not found")))
        # Unknown option -> usage error exit 2.
        bad_opt = _run([script, "--check", "--definitely-not-an-option"], timeout=60)
        self.assertEqual(bad_opt.returncode, 2)
        # Template/disabled profile -> usage error exit 2.
        tpl = _run([script, "--check", "--no-smoke", "--profile", "example-second-profile"], timeout=60)
        self.assertEqual(tpl.returncode, 2, f"template profile should be a usage error, got {tpl.returncode}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
