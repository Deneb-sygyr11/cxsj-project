"""Discovery / inventory contract and config-only extensibility.

Verifies the generated ``config/algorithms.yaml`` against the live toolchain,
checks the Classic-McEliece KEM-only classification and round-3 Kyber naming,
and shows that a new algorithm's metadata can be supplied via a local
overrides file without touching C or Python code (DESIGN_SPEC 4, 5, 6).
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import support


class _DiscoveryBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        support.require_cli(cls)
        support.require_toolchain(cls, "kem_bench", "tls_bench")
        cls.inventory = support.algorithms_inventory()
        if cls.inventory is None:
            raise unittest.SkipTest(
                "config/algorithms.yaml not generated yet: run `./pqbench discover --no-smoke` first"
            )
        cls.kems = support.inventory_kems(cls.inventory)
        cls.groups = support.inventory_groups(cls.inventory)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="pqbench-disc-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class InventoryContract(_DiscoveryBase):
    def test_inventory_counts_and_identity(self):
        inv = self.inventory
        self.assertEqual(inv.get("schema_version"), "1.0")
        self.assertEqual(inv.get("profile"), support.DEFAULT_PROFILE)
        self.assertEqual(inv.get("environment_class"), "wsl2")
        self.assertEqual(inv.get("primary_baseline"), "x25519")
        self.assertEqual(len(self.kems), 44, "liboqs 0.7.2 exposes 44 KEMs")
        self.assertEqual(len(self.groups), 92,
                         "provider 0.4.0 advertises 90 TLS-GROUP capabilities + 2 baseline groups")
        # Every discovered KEM has family/category and sizes.
        for name, entry in self.kems.items():
            self.assertIn(entry.get("family"), ("lattice", "code"), f"{name}: family must be lattice/code")
            self.assertEqual(entry.get("category"), "pure_pq", f"{name}: KEM category")
            self.assertTrue(entry.get("sizes"), f"{name}: sizes missing")
            self.assertIs(entry.get("discovered"), True, f"{name}: should be discovered from liboqs")
        # Every group maps to a family/category and the two configured baselines exist.
        for name, entry in self.groups.items():
            self.assertIn(entry.get("family"), ("lattice", "code", "classical"), f"{name}: family")
            self.assertIn(entry.get("category"), ("pure_pq", "hybrid", "baseline"), f"{name}: category")
        self.assertEqual(self.groups["x25519"]["category"], "baseline")
        self.assertEqual(self.groups["x25519"]["family"], "classical")
        self.assertEqual(self.groups["P-256"]["category"], "baseline")
        self.assertEqual(self.groups["P-256"]["algorithm"], "P-256")
        self.assertIs(self.groups["P-256"].get("baseline"), True)

    def test_family_classification_rules(self):
        # Family rule (DESIGN_SPEC pitfalls): lattice = Kyber/Kyber90s/NTRU/NTRU Prime/Frodo/Saber;
        # code = BIKE/HQC/Classic McEliece.
        for name, entry in self.kems.items():
            low = name.lower()
            if any(tok in low for tok in ("kyber", "ntru", "frodo", "saber", "ntrulpr", "sntrup")):
                self.assertEqual(entry["family"], "lattice", f"{name}: must be lattice")
            elif any(tok in low for tok in ("bike", "hqc", "mceliece")):
                self.assertEqual(entry["family"], "code", f"{name}: must be code")
        # Spot checks.
        self.assertEqual(self.kems["Kyber768"]["family"], "lattice")
        self.assertEqual(self.kems["HQC-128"]["family"], "code")
        self.assertEqual(self.kems["BIKE-L1"]["family"], "code")
        self.assertEqual(self.kems["Classic-McEliece-348864"]["family"], "code")
        self.assertEqual(self.kems["FrodoKEM-640-AES"]["family"], "lattice")
        self.assertEqual(self.kems["NTRU-HPS-2048-509"]["family"], "lattice")
        self.assertEqual(self.kems["LightSaber-KEM"]["family"], "lattice")

    def test_kyber_is_round3_not_mlkem(self):
        for name in ("Kyber512", "Kyber768", "Kyber1024"):
            entry = self.kems[name]
            self.assertNotIn("ml-kem", name.lower())
            status = str(entry.get("standardization_status") or "")
            self.assertIn("Round 3", status, f"{name}: round-3 status must be recorded")
            self.assertIn("not FIPS-203", status, f"{name}: must not be labelled FIPS-203 ML-KEM")
        # No KEM is named ML-KEM in this pinned liboqs 0.7.2 inventory.
        self.assertFalse(any("ml-kem" in n.lower() or "mlkem" in n.lower() for n in self.kems))

    def test_classic_mceliece_is_kem_only_not_a_tls_group(self):
        for name, entry in self.kems.items():
            if not name.startswith("Classic-McEliece-"):
                continue
            self.assertEqual(entry.get("family"), "code")
            self.assertIsNone(entry.get("tls_name"), f"{name}: McEliece has no TLS group name")
            self.assertEqual(entry.get("tls_groups"), [], f"{name}: tls_groups must be empty")
            self.assertEqual(entry.get("tls_status"), "not_exposed_by_provider")
        self.assertFalse(any("mceliece" in g.lower() for g in self.groups))

    def test_kyber768_tls_groups_discovered_dynamically(self):
        entry = self.kems["Kyber768"]
        self.assertEqual(entry.get("tls_name"), "kyber768")
        tls_groups = set(entry.get("tls_groups") or [])
        # Actual provider groups for Kyber768 (round 3): pure + 192-bit hybrids.
        for expected in ("kyber768", "p384_kyber768", "x448_kyber768"):
            self.assertIn(expected, tls_groups, f"Kyber768 TLS group {expected} missing from inventory")
        for group in tls_groups:
            self.assertIn(group, self.groups, f"KEM tls_groups references unknown group {group}")
        # Names that are NOT valid in this provider must not be invented.
        for bogus in ("p256_kyber768", "x25519_kyber768"):
            self.assertNotIn(bogus, tls_groups)
            self.assertNotIn(bogus, self.groups)

    def test_inventory_groups_match_live_provider_capabilities(self):
        """Discovery must not hide provider groups: inventory == live list."""
        live = support.list_groups_via_harness(timeout=45)
        self.assertIsNotNone(live, "tls_bench --list-groups failed")
        live_names = {e["group"] for e in live}
        inv_names = set(self.groups)
        self.assertEqual(inv_names, live_names,
                         f"inventory/live group mismatch: only-in-inventory={sorted(inv_names - live_names)[:10]}, "
                         f"only-live={sorted(live_names - inv_names)[:10]}")
        self.assertEqual(len(live_names), 92)
        # A provider group that exists only as a KEM EVP (no TLS capability) is not a TLS group.
        self.assertIn("bikel3", live_names)
        self.assertNotIn("x448_bikel3", live_names)
        # Default baselines are present in the live list.
        self.assertIn("x25519", live_names)
        self.assertIn("P-256", live_names)

    def test_inventory_kem_sizes_match_liboqs_list(self):
        import subprocess
        proc = subprocess.run(
            [str(support.bin_path("kem_bench")), "--list"],
            cwd=str(support.REPO_ROOT), env=support.harness_env(),
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        kernel_list = {e["name"]: e for e in json.loads(proc.stdout)}
        self.assertEqual(set(kernel_list), set(self.kems))
        for name, entry in self.kems.items():
            sizes = entry.get("sizes") or {}
            listed = kernel_list[name]
            for field in ("public_key_bytes", "secret_key_bytes", "ciphertext_bytes", "shared_secret_bytes"):
                self.assertEqual(sizes.get(field), listed.get(field), f"{name}: inventory {field} vs kem_bench --list")


class ConfigOnlyExtension(_DiscoveryBase):
    """Adding an algorithm/group must be config-only (no C changes)."""

    def _run_discover(self, overrides: Path, out: Path, report: Path, logs: Path):
        return support.run_cli(
            "discover", "--no-smoke",
            "--overrides", overrides,
            "--output", out,
            "--report", report,
            "--log-dir", logs,
            timeout=180,
        )

    def test_local_overrides_add_metadata_without_code_changes(self):
        overrides = self.tmp / "local_overrides.yaml"
        overrides.write_text(
            "schema_version: '1.0'\n"
            "kems:\n"
            "  Kyber768:\n"
            "    security_bits: 777\n"
            "    nist_level: 9\n"
            "    notes: 'LOCAL OVERRIDE TEST - metadata from local overrides file'\n"
            "  Zz-Override-Only-KEM:\n"
            "    family: lattice\n"
            "    parameter_set: 'Zz-Override-Only'\n"
            "    security_bits: 128\n"
            "    nist_level: 1\n"
            "    tls_name: zzoverrideonly\n"
            "    standardization_status: 'synthetic local-override-only entry (not in liboqs)'\n"
            "excluded:\n"
            "  - name: 'Synthetic excluded item'\n"
            "    kind: kem\n"
            "    reason: 'test-only exclusion'\n",
            encoding="utf-8",
        )
        out = self.tmp / "algorithms.yaml"
        report = self.tmp / "ALGORITHMS.md"
        logs = self.tmp / "discovery_logs"
        proc = self._run_discover(overrides, out, report, logs)
        self.assertEqual(proc.returncode, 0,
                         f"discover --overrides failed ({proc.returncode})\nstdout: {proc.stdout[-1500:]}\nstderr: {proc.stderr[-2500:]}")
        self.assertTrue(out.is_file(), "discover --output did not write the inventory")
        self.assertTrue(report.is_file(), "discover --report did not write the markdown report")
        # The production inventory must not have been modified by this test.
        import yaml  # type: ignore
        inv = yaml.safe_load(out.read_text(encoding="utf-8"))
        kems = inv.get("kems") or {}
        # Existing KEM metadata overridden as supplied.
        kyber = kems.get("Kyber768") or {}
        self.assertEqual(kyber.get("security_bits"), 777, "local override must override existing metadata")
        self.assertEqual(kyber.get("nist_level"), 9)
        self.assertIn("LOCAL OVERRIDE TEST", str(kyber.get("notes") or ""))
        self.assertIn("Kyber768", kems)
        # Unknown KEM supplied only via overrides: recorded as not_available, never silently dropped.
        new = kems.get("Zz-Override-Only-KEM") or {}
        self.assertTrue(new, "override-only KEM must be recorded in the inventory, not dropped")
        self.assertIs(new.get("discovered"), False, "override-only KEM must be marked discovered=false")
        self.assertEqual(new.get("status"), "not_available")
        self.assertEqual(new.get("family"), "lattice")
        self.assertEqual(new.get("parameter_set"), "Zz-Override-Only")
        self.assertIn(new.get("tls_groups"), ([], None), "unknown KEM cannot map to a TLS group")
        # Local exclusion merged in; base exclusions still present.
        excluded = [str(e.get("name")) for e in (inv.get("excluded") or [])]
        self.assertIn("Synthetic excluded item", excluded)
        self.assertTrue(any("SIKE" in n for n in excluded), "base excluded entries must be preserved")
        # All 44 real KEMs and 92 groups remain discovered; the override adds one KEM row.
        self.assertEqual(len([k for k in kems if k != "Zz-Override-Only-KEM"]), 44)
        self.assertEqual(len(inv.get("groups") or {}), 92)
        self.assertEqual(inv.get("counts", {}).get("kems_override_only"), 1)
        # The local overrides path is recorded as the merged overrides source.
        self.assertEqual((inv.get("overrides") or {}).get("local"), str(overrides))
        # Markdown report mentions the override-only KEM as not available.
        md = report.read_text(encoding="utf-8")
        self.assertIn("Zz-Override-Only-KEM", md)
        self.assertIn("not available", md.lower())

    def test_adding_group_mapping_is_data_only(self):
        """Group composition comes from provider capabilities + override metadata:
        a new provider group would appear automatically; no C table exists."""
        # Source-level evidence is asserted in test_static_harness; here assert the
        # inventory is derived from OSSL_PROVIDER capabilities by comparing with
        # the live list and by checking that group metadata (family/category/
        # classical_component) is data in the inventory, not C constants.
        live = support.list_groups_via_harness(timeout=45)
        self.assertIsNotNone(live)
        for entry in live:
            if entry["group"].startswith(("p384_", "x448_", "p521_", "p256_", "x25519_")):
                meta = self.groups.get(entry["group"]) or {}
                self.assertEqual(meta.get("category"), "hybrid", f"{entry['group']}: hybrid category")
                self.assertIsNotNone(meta.get("classical_component"), f"{entry['group']}: classical component")
                self.assertIsNotNone(meta.get("kem"), f"{entry['group']}: KEM mapping")
        # The inventory records the provider source for every non-baseline group.
        for name, meta in self.groups.items():
            if meta.get("category") != "baseline":
                self.assertEqual(meta.get("source"), "provider_capability",
                                 f"{name}: non-baseline groups must come from provider capabilities")
        # Baseline metadata is configured in YAML (checked in static tests); inventory
        # maps them to the default provider, not to liboqs.
        self.assertEqual(self.groups["x25519"].get("provider"), "default")
        self.assertIsNone(self.groups["x25519"].get("kem"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
