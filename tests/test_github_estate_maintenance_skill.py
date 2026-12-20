"""Unit tests for the github-estate-maintenance skill package."""

from __future__ import annotations

import py_compile
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "github-estate-maintenance"
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import audit_codeql_rulesets_graphql as codeql_audit  # noqa: E402
import prune_unneeded_runs as pruner  # noqa: E402


class GithubEstateMaintenanceSkillTests(unittest.TestCase):
    def test_skill_markdown_frontmatter(self) -> None:
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        frontmatter = text.split("---\n", 2)[1]
        self.assertIn("name: github-estate-maintenance", frontmatter)
        self.assertIn("description:", frontmatter)

    def test_scripts_compile_and_support_help(self) -> None:
        scripts = sorted(SCRIPTS_DIR.glob("*.py"))
        self.assertEqual(len(scripts), 4)
        for script in scripts:
            py_compile.compile(str(script), doraise=True)
            res = subprocess.run(
                [sys.executable, str(script), "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=f"{script.name}: {res.stderr}")

    def test_pruner_protects_open_pr_and_central_workflows(self) -> None:
        open_branches = {"feat/active-pr"}
        # Never cancel open PR runs
        self.assertIsNone(
            pruner.classify_run(
                "kairos",
                "in_progress",
                {
                    "name": "CI",
                    "event": "pull_request",
                    "head_branch": "feat/active-pr",
                },
                open_branches,
            )
        )
        # Never cancel central estate workflows
        self.assertIsNone(
            pruner.classify_run(
                "repository-standards",
                "queued",
                {
                    "name": "Estate PR automerge",
                    "event": "schedule",
                    "head_branch": "main",
                },
                open_branches,
            )
        )
        # Cancel stuck queued Offline AI security
        self.assertEqual(
            pruner.classify_run(
                "innovate",
                "queued",
                {
                    "name": "Offline AI security",
                    "event": "pull_request",
                    "head_branch": "feat/active-pr",
                },
                open_branches,
            ),
            "stuck_self_hosted_offline_ai_security",
        )
        # Cancel merged/closed PR runs
        self.assertEqual(
            pruner.classify_run(
                "nlp-policy-nz",
                "in_progress",
                {
                    "name": "Container vulnerability check",
                    "event": "pull_request",
                    "head_branch": "consolidate/old",
                },
                open_branches,
            ),
            "merged_or_closed_pr_run",
        )
        # Cancel downstream workflow_run cascade
        self.assertEqual(
            pruner.classify_run(
                "rcagent",
                "in_progress",
                {
                    "name": "Merge conflict reconciliation",
                    "event": "workflow_run",
                    "head_branch": "master",
                },
                open_branches,
            ),
            "downstream_workflow_run_cascade",
        )

    def test_codeql_audit_detects_stale_contexts(self) -> None:
        langs = {"actions", "go", "python"}
        self.assertFalse(codeql_audit.is_stale_codeql_context("CodeQL", langs))
        self.assertFalse(codeql_audit.is_stale_codeql_context("Analyze (go)", langs))
        self.assertTrue(codeql_audit.is_stale_codeql_context("Analyze Go", langs))
        self.assertTrue(
            codeql_audit.is_stale_codeql_context("CodeQL Analysis (python)", langs)
        )
        self.assertTrue(codeql_audit.is_stale_codeql_context("codeql", langs))
        self.assertTrue(codeql_audit.is_stale_codeql_context("Analyze (rust)", langs))


if __name__ == "__main__":
    unittest.main()
