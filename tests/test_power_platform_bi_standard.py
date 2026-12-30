from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_power_platform_bi_profile_and_archetype_wiring() -> None:
    archetypes = json.loads((ROOT / "profiles/archetype-profiles.json").read_text(encoding="utf-8"))
    entry = archetypes["profiles"]["power-platform-bi"]
    assert entry["extends"] == "generic-software"
    assert entry["adoption"] == "explicit-per-repository"
    assert entry["power_platform_policy"] == "profiles/power-platform-bi.json"

    policy = json.loads((ROOT / entry["power_platform_policy"]).read_text(encoding="utf-8"))
    assert policy["schema_version"] == 1
    assert policy["adoption"] == "explicit-per-repository"
    assert policy["dataverse_alm"]["dual_plane_segmentation"]["plane1_default"]["prohibited_component_types"] == [
        1, 20, 70, 91, 92, 95
    ]
    assert policy["dataverse_alm"]["packaging"]["deterministic_zip_timestamps"] == [2026, 1, 1, 0, 0, 0]
    assert policy["powerbi_pbip"]["public_source_boundary"]["private_output_mode"] == "0700"
    assert policy["fail_closed_harness"]["self_invalidating_receipt"]["write_failed_receipt_before_checks"] is True
    assert policy["fail_closed_harness"]["coverage"]["forbid_rounded_display_percentage_gate"] is True
    assert policy["privacy_pre_push"]["offline_secret_and_presidio_gate"] is True


def test_power_platform_bi_standard_doc_exists() -> None:
    doc = (ROOT / "docs/power-platform-bi-standard.md").read_text(encoding="utf-8")
    assert "Dual-Plane Dataverse ALM" in doc
    assert "Public / Private Power BI PBIP Separation" in doc
    assert "Fail-Closed Harness & Coverage Evidence" in doc
    assert "Offline Privacy Pre-Push Gate" in doc
