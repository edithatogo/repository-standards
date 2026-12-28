"""Policy tests for deterministic_maintenance_hardening_20261228 Phase 2."""

from __future__ import annotations

import pathlib
import re
import unittest

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
SHA_REF_RE = re.compile(r"@([0-9a-f]{40})\b")


class TestDeterministicMaintenancePhase2(unittest.TestCase):
    def test_stale_workflow_exists_and_is_safe(self) -> None:
        wf_path = REPO / ".github" / "workflows" / "stale.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/stale.yml")
        text = wf_path.read_text(encoding="utf-8")
        doc = yaml.safe_load(text) or {}
        self.assertIn("concurrency", doc)
        self.assertIn("actions/stale@", text)
        self.assertRegex(text, re.compile(r"actions/stale@[0-9a-f]{40}"))
        # Conservative lifecycle: never auto-close immediately.
        self.assertIn("days-before-issue-stale", text)
        self.assertIn("days-before-pr-stale", text)

    def test_delete_branch_on_merge_contract_aligned(self) -> None:
        import f02_apply_settings
        import pr_cron_pilot

        desired = f02_apply_settings.STANDARD_REPO_PATCH["delete_branch_on_merge"]
        self.assertIs(desired, False)
        self.assertTrue(
            pr_cron_pilot.settings_verified(
                "edithatogo/repository-standards",
                {"delete_branch_on_merge": desired, "allow_squash_merge": True},
            )
        )

    def test_changelog_config_exists(self) -> None:
        cliff = REPO / "cliff.toml"
        self.assertTrue(cliff.is_file(), "Missing cliff.toml for git-cliff changelog generation")
        content = cliff.read_text(encoding="utf-8")
        self.assertIn("conventional_commits = true", content)

    def test_reusable_dead_code_workflows_exist(self) -> None:
        for name in (
            "reusable-vulture.yml",
            "reusable-knip.yml",
            "reusable-cargo-machete.yml",
        ):
            wf_path = REPO / ".github" / "workflows" / name
            self.assertTrue(wf_path.is_file(), f"Missing {wf_path.name}")
            doc = yaml.safe_load(wf_path.read_text(encoding="utf-8")) or {}
            self.assertIn("concurrency", doc, f"{name} missing concurrency")
            on_block = doc.get("on") or doc.get(True) or {}
            self.assertIn("workflow_call", on_block, f"{name} must be reusable (workflow_call)")

    def test_renovate_config_validator_workflow_exists(self) -> None:
        wf_path = REPO / ".github" / "workflows" / "renovate-config-validator.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/renovate-config-validator.yml")
        text = wf_path.read_text(encoding="utf-8")
        doc = yaml.safe_load(text) or {}
        self.assertIn("concurrency", doc)
        self.assertIn("renovate.json", text)


if __name__ == "__main__":
    unittest.main()
