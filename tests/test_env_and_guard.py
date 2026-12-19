"""Environment classification, formal-data guard, configuration and affinity.

These are unit tests (pure/injectable facts and temp config copies); they do
not need the toolchain and are never skipped once the Python package is
importable.
"""

from __future__ import annotations

import contextlib
import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import support


def _import_env():
    support.ensure_python_path()
    from pqbench import env as pq_env
    from pqbench.config import load_context, scenario_required
    from pqbench.errors import ExitCode, PqbenchError
    return pq_env, load_context, scenario_required, ExitCode, PqbenchError


class _PQEnvMixin:
    """Temporarily clear/inject PQ_BENCH_* environment variables."""

    @contextlib.contextmanager
    def pq_env_override(self, **extra):
        saved = {k: os.environ.get(k) for k in list(os.environ) if k.startswith("PQ_BENCH_")}
        for k in list(os.environ):
            if k.startswith("PQ_BENCH_"):
                del os.environ[k]
        os.environ.update({k: str(v) for k, v in extra.items()})
        try:
            yield
        finally:
            for k in list(os.environ):
                if k.startswith("PQ_BENCH_"):
                    del os.environ[k]
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


# ---------------------------------------------------------------------------
# Fact fixtures (pure data; no host access)
# ---------------------------------------------------------------------------
def wsl2_facts(**overrides):
    facts = {
        "platform": "linux",
        "os_name": "posix",
        "arch": "x86_64",
        "proc_version": "Linux version 6.18.33.2-microsoft-standard-WSL2 (root@host) #1 SMP",
        "osrelease": "6.18.33.2-microsoft-standard-WSL2",
        "dockerenv": False,
        "containerenv": False,
        "cgroup": "0::/init.scope",
        "container_env": None,
        "dmi_product": "",
        "dmi_vendor": "",
        "dmi_board_vendor": "",
        "hypervisor_flag": True,
        "hypervisor_type": "",
        "pid1_comm": "systemd",
        "wsl_env": True,
        "systemd_detect_virt": "wsl",
    }
    facts.update(overrides)
    return facts


def baremetal_facts(**overrides):
    facts = {
        "platform": "linux",
        "os_name": "posix",
        "arch": "x86_64",
        "proc_version": "Linux version 6.8.0-45-generic (buildd@host) #45-Ubuntu SMP",
        "osrelease": "6.8.0-45-generic",
        "dockerenv": False,
        "containerenv": False,
        "cgroup": "0::/init.scope",
        "container_env": None,
        "dmi_product": "PowerEdge R750",
        "dmi_vendor": "Dell Inc.",
        "dmi_board_vendor": "Dell Inc.",
        "hypervisor_flag": False,
        "hypervisor_type": "",
        "pid1_comm": "systemd",
        "wsl_env": False,
        "systemd_detect_virt": "",
    }
    facts.update(overrides)
    return facts


def vm_facts(**overrides):
    facts = baremetal_facts(
        dmi_product="Standard PC (Q35 + ICH9, 2009)",
        dmi_vendor="QEMU",
        dmi_board_vendor="QEMU",
        hypervisor_flag=True,
    )
    facts.update(overrides)
    return facts


def container_facts(**overrides):
    facts = baremetal_facts(
        dockerenv=True,
        cgroup="0::/docker/0123456789abcdef",
        systemd_detect_virt="docker",
    )
    facts.update(overrides)
    return facts


def windows_facts(**overrides):
    facts = baremetal_facts(
        platform="win32",
        os_name="nt",
        arch="AMD64",
        proc_version="",
        osrelease="",
        dmi_product="",
        dmi_vendor="",
        hypervisor_flag=False,
        systemd_detect_virt="",
    )
    facts.update(overrides)
    return facts


class EnvironmentClassification(unittest.TestCase):
    """DESIGN_SPEC 5.1 classification, with injectable facts."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.pq_env, cls.load_context, cls.scenario_required, cls.ExitCode, cls.PqbenchError = _import_env()
        except unittest.SkipTest:
            raise
        except Exception as exc:  # pragma: no cover - depends on dev state
            raise unittest.SkipTest(f"python/pqbench not importable yet: {type(exc).__name__}: {exc}") from exc

    def classify(self, facts):
        return self.pq_env.classify_facts(facts)

    def test_wsl2_with_systemd_container_marker_is_wsl2_not_container(self):
        """WSL2 + systemd writes /run/systemd/container='wsl'; that is WSL evidence,
        not a container marker (regression test)."""
        info = self.classify(wsl2_facts())
        self.assertEqual(info["environment_class"], "wsl2", info)
        self.assertFalse(info["formal_eligible"])
        self.assertNotIn("container", info["environment_class"])

    def test_wsl2_detected_from_proc_version_alone(self):
        facts = wsl2_facts(systemd_detect_virt="", wsl_env=False)
        info = self.classify(facts)
        self.assertEqual(info["environment_class"], "wsl2")
        self.assertFalse(info["formal_eligible"])

    def test_container_markers(self):
        cases = [
            ("dockerenv", container_facts()),
            ("container_env", container_facts(dockerenv=False, container_env="docker")),
            ("cgroup_docker", container_facts(dockerenv=False, cgroup="0::/docker/abc", systemd_detect_virt="")),
            ("cgroup_kubepods", container_facts(dockerenv=False, cgroup="0::/kubepods/burstable/pod123", systemd_detect_virt="")),
            ("systemd_container", container_facts(dockerenv=False, systemd_detect_virt="docker")),
            ("pid1_tini", container_facts(dockerenv=False, cgroup="0::/init.scope", systemd_detect_virt="", pid1_comm="tini")),
        ]
        for label, facts in cases:
            with self.subTest(label=label):
                info = self.classify(facts)
                self.assertEqual(info["environment_class"], "container", f"{label}: {info['reasons']}")
                self.assertFalse(info["formal_eligible"])

    def test_container_on_wsl_kernel_stays_container_with_wsl_evidence(self):
        facts = container_facts(proc_version="Linux version 6.18-microsoft-standard-WSL2", osrelease="6.18-microsoft-standard-WSL2")
        info = self.classify(facts)
        self.assertEqual(info["environment_class"], "container")
        self.assertTrue(info["evidence"].get("wsl_host"), "WSL host fact should be kept as evidence")
        self.assertFalse(info["formal_eligible"])

    def test_linux_baremetal_is_formal_eligible(self):
        info = self.classify(baremetal_facts())
        self.assertEqual(info["environment_class"], "linux-baremetal")
        self.assertTrue(info["formal_eligible"])

    def test_linux_vm_from_dmi_or_hypervisor_flag(self):
        for label, facts in (
            ("dmi_qemu", vm_facts()),
            ("hypervisor_flag", baremetal_facts(hypervisor_flag=True, dmi_product="", dmi_vendor="")),
            ("hypervisor_type", baremetal_facts(hypervisor_type="xen")),
        ):
            with self.subTest(label=label):
                info = self.classify(facts)
                self.assertEqual(info["environment_class"], "linux-vm", info["reasons"])
                self.assertTrue(info["formal_eligible"])

    def test_non_x86_64_is_not_formal_eligible(self):
        info = self.classify(baremetal_facts(arch="aarch64"))
        self.assertEqual(info["environment_class"], "linux-baremetal")
        self.assertFalse(info["formal_eligible"], "formal data requires Linux x86_64")

    def test_windows_dev(self):
        info = self.classify(windows_facts())
        self.assertEqual(info["environment_class"], "windows-dev")
        self.assertFalse(info["formal_eligible"])
        self.assertTrue(info["reasons"])

    def test_unknown_platform(self):
        info = self.classify(baremetal_facts(platform="darwin"))
        self.assertEqual(info["environment_class"], "unknown")
        self.assertFalse(info["formal_eligible"])

    def test_no_environment_variable_can_promote_to_formal(self):
        """No PQ_BENCH_* env var may make an ineligible host formal-eligible."""
        with _PQEnvMixin().pq_env_override(PQ_BENCH_ENVIRONMENT_CLASS="linux-baremetal", PQ_BENCH_FORCE_FORMAL="1"):
            info = self.classify(wsl2_facts())
            self.assertEqual(info["environment_class"], "wsl2")
            self.assertFalse(info["formal_eligible"])

    def test_real_host_classification(self):
        """On the actual test host: detect WSL2 correctly and never call WSL2 a container."""
        proc_version = ""
        try:
            proc_version = Path("/proc/version").read_text(encoding="utf-8", errors="replace")
        except OSError:
            self.skipTest("not a Linux host (/proc/version unreadable)")
        info = self.pq_env.classify_environment()
        self.assertIn(info["environment_class"], ("linux-baremetal", "linux-vm", "wsl2", "container"))
        if "microsoft" in proc_version.lower() or "wsl" in proc_version.lower():
            self.assertTrue(
                info["environment_class"] == "wsl2",
                f"host runs on a WSL kernel but was classified as {info['environment_class']!r}: {info.get('reasons')}",
            )
            self.assertFalse(info["formal_eligible"], "WSL2 can never be formal-eligible")
        if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
            self.assertEqual(info["environment_class"], "container")


class FormalGuard(unittest.TestCase):
    """resolve_data_class / ensure_linux_runtime semantics (DESIGN_SPEC 5.1)."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.pq_env, load_context, scenario_required, ExitCode, PqbenchError = _import_env()
            cls.load_context = staticmethod(load_context)
            cls.scenario_required = staticmethod(scenario_required)
            cls.ExitCode = ExitCode
            cls.PqbenchError = PqbenchError
            cls.ctx = cls.load_context()
        except unittest.SkipTest:
            raise
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"python/pqbench not importable yet: {type(exc).__name__}: {exc}") from exc

    def env(self, cls, eligible):
        return {"environment_class": cls, "formal_eligible": eligible, "reasons": [f"test facts for {cls}"]}

    def test_formal_refused_on_wsl2(self):
        with self.assertRaises(self.PqbenchError) as cm:
            self.pq_env.resolve_data_class(self.env("wsl2", False), mode="formal", ctx=self.ctx)
        exc = cm.exception
        self.assertEqual(exc.code, self.ExitCode.ENV)
        text = str(exc) + " " + (exc.detail or "") + " " + (exc.hint or "")
        self.assertIn("formal", text.lower())
        self.assertIn("wsl2", text.lower())
        self.assertIn("--allow-dev-environment", text)

    def test_formal_refused_on_container_and_windows(self):
        for cls in ("container", "windows-dev"):
            with self.subTest(cls=cls):
                with self.assertRaises(self.PqbenchError) as cm:
                    self.pq_env.resolve_data_class(self.env(cls, False), mode="formal", ctx=self.ctx)
                self.assertEqual(cm.exception.code, self.ExitCode.ENV)

    def test_formal_allowed_dev_override_records_development_validation(self):
        res = self.pq_env.resolve_data_class(
            self.env("wsl2", False), mode="formal", allow_dev_environment=True, ctx=self.ctx
        )
        self.assertEqual(res["data_class"], "development-validation")
        self.assertIs(res["formal_data"], False)
        self.assertEqual(res["environment_class"], "wsl2")
        self.assertTrue(res["warnings"], "loud warning required when overriding the formal guard")
        self.assertTrue(any("formal" in w.lower() for w in res["warnings"]))

    def test_auto_mode_on_wsl2_is_development_validation(self):
        res = self.pq_env.resolve_data_class(self.env("wsl2", False), mode="auto", ctx=self.ctx)
        self.assertEqual(res["data_class"], "development-validation")
        self.assertIs(res["formal_data"], False)
        self.assertTrue(res["warnings"])

    def test_validation_mode_never_formal(self):
        res = self.pq_env.resolve_data_class(self.env("wsl2", False), mode="validation", ctx=self.ctx)
        self.assertEqual(res["data_class"], "development-validation")
        self.assertIs(res["formal_data"], False)
        # Even on a formal-eligible host, explicit validation mode is not formal.
        res2 = self.pq_env.resolve_data_class(self.env("linux-baremetal", True), mode="validation", ctx=self.ctx)
        self.assertEqual(res2["data_class"], "development-validation")
        self.assertIs(res2["formal_data"], False)

    def test_formal_on_baremetal_and_vm(self):
        for cls in ("linux-baremetal", "linux-vm"):
            with self.subTest(cls=cls):
                res = self.pq_env.resolve_data_class(self.env(cls, True), mode="formal", ctx=self.ctx)
                self.assertEqual(res["data_class"], "formal")
                self.assertIs(res["formal_data"], True)
        res_auto = self.pq_env.resolve_data_class(self.env("linux-baremetal", True), mode="auto", ctx=self.ctx)
        self.assertEqual(res_auto["data_class"], "formal")
        self.assertIs(res_auto["formal_data"], True)

    def test_invalid_mode_is_usage_error(self):
        with self.assertRaises(self.PqbenchError) as cm:
            self.pq_env.resolve_data_class(self.env("wsl2", False), mode="turbo", ctx=self.ctx)
        self.assertEqual(cm.exception.code, self.ExitCode.USAGE)

    def test_native_windows_runtime_refused_with_wsl2_and_docker_hints(self):
        env = self.pq_env.classify_facts(windows_facts())
        with self.assertRaises(self.PqbenchError) as cm:
            self.pq_env.ensure_linux_runtime(env, ctx=self.ctx)
        exc = cm.exception
        self.assertEqual(exc.code, self.ExitCode.ENV)
        text = (str(exc) + " " + (exc.detail or "") + " " + (exc.hint or "")).lower()
        self.assertIn("windows", text)
        self.assertIn("wsl2", text)
        self.assertIn("docker", text)
        instructions = self.pq_env.windows_instructions(self.ctx)
        self.assertIn("WSL2", instructions)
        self.assertIn("Docker", instructions)

    def test_linux_runtime_passes_on_linux_classes(self):
        for cls, eligible in (("wsl2", False), ("container", False), ("linux-baremetal", True)):
            with self.subTest(cls=cls):
                env = self.pq_env.classify_facts(baremetal_facts() if eligible else wsl2_facts())
                self.pq_env.ensure_linux_runtime(env, ctx=self.ctx)  # must not raise

    def test_windows_dev_auto_mode_never_formal(self):
        env = self.pq_env.classify_facts(windows_facts())
        res = self.pq_env.resolve_data_class(env, mode="auto", ctx=self.ctx)
        self.assertIs(res["formal_data"], False)
        self.assertEqual(res["data_class"], "development-validation")


class ConfigurationHandling(unittest.TestCase, _PQEnvMixin):
    """load_context / profile / env overrides / malformed config (exit 2)."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.env_mod, load_context, scenario_required, ExitCode, PqbenchError = _import_env()
            cls.load_context = staticmethod(load_context)
            cls.scenario_required = staticmethod(scenario_required)
            cls.ExitCode = ExitCode
            cls.PqbenchError = PqbenchError
        except unittest.SkipTest:
            raise
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"python/pqbench not importable yet: {type(exc).__name__}: {exc}") from exc

    def copy_config(self):
        tmp = Path(tempfile.mkdtemp(prefix="pqbench-cfg-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg = tmp / "config"
        shutil.copytree(support.CONFIG_DIR, cfg)
        return cfg

    def write_bench(self, cfg, mutate):
        bench = support.load_yaml_file(cfg / "bench.yaml")
        mutate(bench)
        import yaml  # type: ignore
        (cfg / "bench.yaml").write_text(yaml.safe_dump(bench, sort_keys=False), encoding="utf-8")

    def assert_usage_error(self, fn, needle=None):
        with self.assertRaises(self.PqbenchError) as cm:
            fn()
        exc = cm.exception
        self.assertEqual(exc.code, self.ExitCode.USAGE, f"expected exit 2, got {exc.code}: {exc}")
        text = str(exc) + " " + (exc.detail or "")
        if needle:
            self.assertIn(needle.lower(), text.lower())
        return exc

    def test_default_context(self):
        ctx = self.load_context()
        self.assertEqual(ctx.profile_name, support.DEFAULT_PROFILE)
        self.assertTrue(ctx.path("kem_bench").name == "kem_bench")
        self.assertTrue(ctx.path("tls_bench").name == "tls_bench")
        self.assertEqual(ctx.path("bin_dir"), support.REPO_ROOT / "build" / "bench" / "bin")
        self.assertEqual(ctx.bench_section("tls", "primary_baseline"), "x25519")

    def test_unknown_profile_exit_2(self):
        self.assert_usage_error(lambda: self.load_context(profile="does-not-exist"), "unknown profile")

    def test_template_profile_rejected_exit_2(self):
        exc = self.assert_usage_error(lambda: self.load_context(profile="example-second-profile"))
        text = (str(exc) + " " + (exc.detail or "")).lower()
        self.assertTrue("disabled" in text or "template" in text, text)

    def test_malformed_yaml_exit_2(self):
        cfg = self.copy_config()
        (cfg / "bench.yaml").write_text("schema_version: '1.0'\ntls: [unterminated\n", encoding="utf-8")
        exc = self.assert_usage_error(lambda: self.load_context(config_dir=cfg), "bench")
        self.assertTrue(exc.detail or "bench" in str(exc).lower())

    def test_malformed_toolchains_yaml_exit_2(self):
        cfg = self.copy_config()
        (cfg / "toolchains.yaml").write_text("profiles: {not: [valid\n", encoding="utf-8")
        self.assert_usage_error(lambda: self.load_context(config_dir=cfg))

    def test_unsupported_schema_version_exit_2(self):
        cfg = self.copy_config()
        self.write_bench(cfg, lambda b: b.__setitem__("schema_version", "9.9"))
        self.assert_usage_error(lambda: self.load_context(config_dir=cfg), "schema_version")

    def test_socket_policy_validation(self):
        for key, value in (("tcp_nodelay", "false"), ("connect_timeout_ms", 0.5),
                           ("handshake_timeout_ms", 3600001), ("server_idle_timeout_ms", True)):
            with self.subTest(key=key):
                cfg = self.copy_config()
                self.write_bench(cfg, lambda bench: bench["tls"].update({key: value}))
                self.assert_usage_error(lambda: self.load_context(config_dir=cfg), key)

    def test_invalid_cpu_affinity_exit_2(self):
        cfg = self.copy_config()

        def mutate(bench):
            bench["tls"]["cpu_affinity"]["client_cpu"] = 6
            bench["tls"]["cpu_affinity"]["server_cpu"] = 6

        self.write_bench(cfg, mutate)
        self.assert_usage_error(lambda: self.load_context(config_dir=cfg), "distinct")

    def test_invalid_scenario_loopback_non_loopback_exit_2(self):
        cfg = self.copy_config()

        def mutate(bench):
            for sc in bench["tls"]["rtt_scenarios"]:
                if sc.get("id") == "rtt_0ms":
                    sc["bind_host"] = "10.200.0.1"
                    sc["client_host"] = "10.200.0.1"

        self.write_bench(cfg, mutate)
        self.assert_usage_error(lambda: self.load_context(config_dir=cfg), "loopback")

    def test_missing_config_dir_exit_2(self):
        self.assert_usage_error(lambda: self.load_context(config_dir=Path("/nonexistent/pqbench-config")), "config")

    def test_build_dir_env_override(self):
        with self.pq_env_override(PQ_BENCH_BUILD_DIR="/tmp/pqbench-alt-build"):
            ctx = self.load_context()
        self.assertEqual(ctx.path("build_dir"), Path("/tmp/pqbench-alt-build"))
        self.assertEqual(ctx.path("bin_dir"), Path("/tmp/pqbench-alt-build/bin"))
        self.assertEqual(ctx.path("kem_bench"), Path("/tmp/pqbench-alt-build/bin/kem_bench"))
        self.assertEqual(ctx.path("libmemcount"), Path("/tmp/pqbench-alt-build/bin/libmemcount.so"))

    def test_toolchain_prefix_env_override_rewrites_paths(self):
        with self.pq_env_override(PQ_BENCH_TOOLCHAIN_PREFIX="/tmp/pqbench-custom"):
            ctx = self.load_context()
        self.assertEqual(ctx.path("openssl_prefix"), Path("/tmp/pqbench-custom/openssl-3.2.0-alpha2"))
        self.assertEqual(ctx.path("openssl_lib_dir"), Path("/tmp/pqbench-custom/openssl-3.2.0-alpha2/lib64"))
        self.assertEqual(ctx.path("liboqs_prefix"), Path("/tmp/pqbench-custom/liboqs-0.7.2"))
        self.assertEqual(ctx.path("provider_lib_dir"), Path("/tmp/pqbench-custom/oqs-provider-0.4.0/lib"))

    def test_scenario_required_semantics(self):
        ctx = self.load_context()
        sc50 = ctx.scenario("rtt_50ms")
        sc0 = ctx.scenario("rtt_0ms")
        self.assertTrue(self.scenario_required(ctx, sc0, require_rtt=False, explicitly_selected=False)[0])
        # rtt_50ms is configured required=false: optional by default, required when
        # explicitly selected or when --require-rtt is passed.
        self.assertFalse(self.scenario_required(ctx, sc50, require_rtt=False, explicitly_selected=False)[0])
        self.assertTrue(self.scenario_required(ctx, sc50, explicitly_selected=True)[0])
        self.assertTrue(self.scenario_required(ctx, sc50, require_rtt=True)[0])
        # A hypothetical optional scenario:
        optional = {"id": "rtt_optional", "required": False}
        self.assertFalse(self.scenario_required(ctx, optional, require_rtt=False, explicitly_selected=False)[0])
        self.assertTrue(self.scenario_required(ctx, optional, explicitly_selected=True)[0])

    def test_affinity_check_is_honest(self):
        ctx = self.load_context()
        info = self.env_mod.check_affinity(ctx)
        self.assertIn("pinned", info)
        self.assertIn("warnings", info)
        if info["pinned"]:
            self.assertEqual(info["client_taskset"][:2], ["taskset", "-c"])
            self.assertEqual(info["client_taskset"][2], str(ctx.cpu_affinity().get("client_cpu")))
            self.assertEqual(info["server_taskset"][2], str(ctx.cpu_affinity().get("server_cpu")))
        else:
            self.assertTrue(info["note"] or info["warnings"],
                            "unpinned execution must be accompanied by a recorded reason/warning")

    def test_cpu_parsing_roundtrip(self):
        self.assertEqual(self.env_mod.parse_cpu_list("0-3,8,10-11"), [0, 1, 2, 3, 8, 10, 11])
        self.assertEqual(self.env_mod.format_cpu_list([0, 1, 2, 3, 8, 10, 11]), "0-3,8,10-11")


if __name__ == "__main__":
    unittest.main(verbosity=2)
