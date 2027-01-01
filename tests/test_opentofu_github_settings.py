"""Tests for infra/github-settings OpenTofu configuration."""

from __future__ import annotations

from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[1]
TOFU_DIR = REPO / "infra" / "github-settings"


class OpenTofuGithubSettingsTests(unittest.TestCase):
    def test_opentofu_files_match_live_settings_contract(self) -> None:
        for name in ("versions.tf", "main.tf", "README.md"):
            self.assertTrue((TOFU_DIR / name).is_file(), f"Missing {name}")
        main_tf = (TOFU_DIR / "main.tf").read_text(encoding="utf-8")
        for expected in (
            "delete_branch_on_merge = true",
            "allow_squash_merge     = true",
            "allow_merge_commit     = false",
            "allow_rebase_merge     = false",
            "required_linear_history = true",
            "required_review_thread_resolution = true",
            "prevent_destroy = true",
        ):
            self.assertIn(expected, main_tf)
        gitignore = (REPO / ".gitignore").read_text(encoding="utf-8")
        for pattern in (".terraform/", "*.tfstate", "*.tfstate.*"):
            self.assertIn(pattern, gitignore)

    def test_audit_security_and_analysis_helper(self) -> None:
        import sys
        scripts_dir = str(REPO / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import f02_apply_settings as fas
        res = fas.audit_security_and_analysis({
            "description": "Executable repo standards",
            "topics": ["github-actions", "security"],
            "security_and_analysis": {
                "secret_scanning": {"status": "enabled"},
                "secret_scanning_push_protection": {"status": "enabled"},
                "dependabot_security_updates": {"status": "disabled"},
            },
        })
        self.assertTrue(res["has_description"])
        self.assertEqual(res["topic_count"], 2)
        self.assertTrue(res["security_and_analysis"]["secret_scanning"])
        self.assertFalse(res["security_and_analysis"]["dependabot_security_updates"])


if __name__ == "__main__":
    unittest.main()
