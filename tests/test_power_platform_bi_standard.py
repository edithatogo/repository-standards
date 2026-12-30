from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PowerPlatformBiStandardTests(unittest.TestCase):
    def test_power_platform_bi_profile_and_archetype_wiring(self) -> None:
        archetypes = json.loads((ROOT / "profiles/archetype-profiles.json").read_text(encoding="utf-8"))
        entry = archetypes["profiles"]["power-platform-bi"]
        self.assertEqual(entry["extends"], "generic-software")
        self.assertEqual(entry["adoption"], "explicit-per-repository")
        self.assertEqual(entry["power_platform_policy"], "profiles/power-platform-bi.json")

        policy = json.loads((ROOT / entry["power_platform_policy"]).read_text(encoding="utf-8"))
        self.assertEqual(policy["schema_version"], 1)
        self.assertEqual(policy["adoption"], "explicit-per-repository")
        self.assertEqual(
            policy["dataverse_alm"]["dual_plane_segmentation"]["plane1_default"]["prohibited_component_types"],
            [1, 20, 70, 91, 92, 95],
        )
        self.assertEqual(
            policy["dataverse_alm"]["packaging"]["deterministic_zip_timestamps"],
            [2026, 1, 1, 0, 0, 0],
        )
        self.assertEqual(policy["powerbi_pbip"]["public_source_boundary"]["private_output_mode"], "0700")
        self.assertTrue(
            policy["fail_closed_harness"]["self_invalidating_receipt"]["write_failed_receipt_before_checks"]
        )
        self.assertTrue(policy["fail_closed_harness"]["coverage"]["forbid_rounded_display_percentage_gate"])
        self.assertTrue(policy["privacy_pre_push"]["offline_secret_and_presidio_gate"])

    def test_power_platform_bi_standard_doc_exists(self) -> None:
        doc = (ROOT / "docs/power-platform-bi-standard.md").read_text(encoding="utf-8")
        self.assertIn("Dual-Plane Dataverse ALM", doc)
        self.assertIn("Public / Private Power BI PBIP Separation", doc)
        self.assertIn("Fail-Closed Harness & Coverage Evidence", doc)
        self.assertIn("Offline Privacy Pre-Push Gate", doc)


if __name__ == "__main__":
    unittest.main()
