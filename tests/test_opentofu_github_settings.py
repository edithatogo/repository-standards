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


if __name__ == "__main__":
    unittest.main()
