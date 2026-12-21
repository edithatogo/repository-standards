"""Unit tests for the github-estate-maintenance skill package."""

from __future__ import annotations

import json
import py_compile
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "github-estate-maintenance"
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import audit_codeql_rulesets_graphql as codeql_audit  # noqa: E402
import merge_clean_public_prs as clean_merger  # noqa: E402
import prune_unneeded_runs as pruner  # noqa: E402
import trigger_estate_workflows as trigger  # noqa: E402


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

    def test_pruner_skips_repo_when_open_pr_lookup_fails(self) -> None:
        fail_proc = subprocess.CompletedProcess(
            ["gh"], 1, stdout="", stderr="rate limit exceeded"
        )
        with (
            mock.patch.object(pruner.subprocess, "run", return_value=fail_proc),
            self.assertRaises(RuntimeError),
        ):
            pruner.open_pr_branches("edithatogo", "kairos")

        with (
            mock.patch.object(
                pruner, "open_pr_branches", side_effect=RuntimeError("boom")
            ),
            mock.patch.object(pruner, "gh_get_runs") as mock_runs,
            mock.patch.object(pruner, "cancel_run") as mock_cancel,
            tempfile.TemporaryDirectory() as tmp,
        ):
            out = Path(tmp) / "receipt.json"
            rc = pruner.main(
                ["--owner", "edithatogo", "--repos", "kairos", "--apply", "--out", str(out)]
            )
            self.assertEqual(rc, 0)
            mock_runs.assert_not_called()
            mock_cancel.assert_not_called()
            receipt = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(receipt["errors"], 1)
            self.assertEqual(receipt["total"], 0)

    def test_trigger_forwards_apply_input_for_automerge(self) -> None:
        recorded: list[list[str]] = []

        def fake_run(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
            recorded.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with (
            mock.patch.object(trigger, "has_active_run", return_value=False),
            mock.patch.object(trigger.subprocess, "run", side_effect=fake_run),
        ):
            rc = trigger.main(["--workflow", "estate-pr-automerge.yml", "--apply"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(recorded), 1)
        self.assertIn("-f", recorded[0])
        self.assertIn("apply=true", recorded[0])

    def test_codeql_audit_paginates_repositories(self) -> None:
        page1 = {
            "data": {
                "user": {
                    "repositories": {
                        "pageInfo": {"hasNextPage": True, "endCursor": "cursor1"},
                        "nodes": [{"name": "repo-a", "isArchived": False}],
                    }
                }
            }
        }
        page2 = {
            "data": {
                "user": {
                    "repositories": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [{"name": "repo-b", "isArchived": False}],
                    }
                }
            }
        }
        responses = [
            subprocess.CompletedProcess(["gh"], 0, stdout=json.dumps(page1), stderr=""),
            subprocess.CompletedProcess(["gh"], 0, stdout=json.dumps(page2), stderr=""),
        ]
        with mock.patch.object(codeql_audit.subprocess, "run", side_effect=responses) as m:
            repos = codeql_audit.fetch_repos_graphql("edithatogo")
        self.assertEqual(m.call_count, 2)
        self.assertEqual([r["name"] for r in repos], ["repo-a", "repo-b"])

    def test_merge_eligibility_guard_policies(self) -> None:
        base_oid = "a" * 40
        head_oid = "b" * 40
        repo = {"defaultBranchRef": {"name": "main"}}

        def make_pr(**overrides: object) -> dict[str, object]:
            pr: dict[str, object] = {
                "state": "OPEN",
                "isDraft": False,
                "isCrossRepository": False,
                "baseRefName": "main",
                "baseRefOid": base_oid,
                "baseRef": {"name": "main", "prefix": "refs/heads/", "target": {"oid": base_oid}},
                "headRefName": "feat/x",
                "headRefOid": head_oid,
                "headRef": {"name": "feat/x", "prefix": "refs/heads/", "target": {"oid": head_oid}},
                "author": {"login": "edithatogo"},
                "labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "automerge"}]},
                "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
            }
            pr.update(overrides)
            return pr

        self.assertEqual(clean_merger.evaluate_eligibility(repo, make_pr(), "edithatogo"), (True, []))
        ok, reasons = clean_merger.evaluate_eligibility(
            repo,
            make_pr(labels={"pageInfo": {"hasNextPage": False}, "nodes": []}),
            "edithatogo",
        )
        self.assertFalse(ok)
        self.assertIn("missing_automerge_label", reasons)

        # Trusted bot does not require automerge label
        self.assertEqual(
            clean_merger.evaluate_eligibility(
                repo,
                make_pr(
                    author={"login": "renovate[bot]"},
                    labels={"pageInfo": {"hasNextPage": False}, "nodes": []},
                ),
                "edithatogo",
            ),
            (True, []),
        )
        # External author is rejected
        ok, reasons = clean_merger.evaluate_eligibility(
            repo, make_pr(author={"login": "stranger"}), "edithatogo"
        )
        self.assertFalse(ok)
        self.assertIn("author_not_owner_or_trusted_bot", reasons)
        # Unresolved review thread is rejected
        ok, reasons = clean_merger.evaluate_eligibility(
            repo,
            make_pr(
                reviewThreads={"pageInfo": {"hasNextPage": False}, "nodes": [{"isResolved": False}]}
            ),
            "edithatogo",
        )
        self.assertFalse(ok)
        self.assertIn("unresolved_review_threads", reasons)
        # Non-default base branch is rejected
        ok, reasons = clean_merger.evaluate_eligibility(
            repo,
            make_pr(
                baseRefName="release",
                baseRef={"name": "release", "prefix": "refs/heads/", "target": {"oid": base_oid}},
            ),
            "edithatogo",
        )
        self.assertFalse(ok)
        self.assertIn("base_branch_mismatch", reasons)

    def test_install_skill_ignores_pycache(self) -> None:
        pycache = SCRIPTS_DIR / "__pycache__"
        pycache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            agents = Path(tmp) / "agents"
            hermes = Path(tmp) / "hermes"
            res = subprocess.run(
                [
                    "bash",
                    str(SCRIPTS_DIR / "install_skill.sh"),
                    "--agents-dir",
                    str(agents),
                    "--hermes-dir",
                    str(hermes),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertTrue((agents / "github-estate-maintenance" / "SKILL.md").is_file())
            self.assertTrue((hermes / "github-estate-maintenance").is_symlink())
            self.assertFalse(
                (agents / "github-estate-maintenance" / "scripts" / "__pycache__").exists()
            )



    def test_fetch_public_repos_paginates_repo_prs(self) -> None:
        pr1 = {"number": 1}
        pr2 = {"number": 2}
        page1 = {
            "data": {
                "user": {
                    "repositories": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [
                            {
                                "name": "big-repo",
                                "isArchived": False,
                                "pullRequests": {
                                    "totalCount": 2,
                                    "pageInfo": {"hasNextPage": True, "endCursor": "pr_c1"},
                                    "nodes": [pr1],
                                },
                            }
                        ],
                    }
                }
            }
        }
        pr_page2 = {
            "data": {
                "repository": {
                    "pullRequests": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [pr2],
                    }
                }
            }
        }
        with mock.patch.object(clean_merger, "gql", side_effect=[page1, pr_page2]) as m:
            repos = clean_merger.fetch_public_repos("edithatogo", 15)
        self.assertEqual(m.call_count, 2)
        self.assertEqual([p["number"] for p in repos[0]["pullRequests"]["nodes"]], [1, 2])
        self.assertFalse(repos[0]["pullRequests"]["pageInfo"]["hasNextPage"])

    def test_apply_skips_merge_when_refresh_withdraws_eligibility(self) -> None:
        base_oid = "a" * 40
        head_oid = "b" * 40
        pr_ok = {
            "id": "PR_1",
            "number": 1,
            "state": "OPEN",
            "title": "t",
            "isDraft": False,
            "isCrossRepository": False,
            "baseRefName": "main",
            "baseRefOid": base_oid,
            "baseRef": {"name": "main", "prefix": "refs/heads/", "target": {"oid": base_oid}},
            "headRefName": "feat/x",
            "headRefOid": head_oid,
            "headRef": {"name": "feat/x", "prefix": "refs/heads/", "target": {"oid": head_oid}},
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "author": {"login": "edithatogo"},
            "labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "automerge"}]},
            "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
            "autoMergeRequest": None,
        }
        pr_withdrawn = {**pr_ok, "labels": {"pageInfo": {"hasNextPage": False}, "nodes": []}}
        repo = {
            "name": "r",
            "isArchived": False,
            "autoMergeAllowed": True,
            "squashMergeAllowed": True,
            "defaultBranchRef": {"name": "main"},
            "pullRequests": {"totalCount": 1, "pageInfo": {"hasNextPage": False}, "nodes": [pr_ok]},
        }
        with (
            mock.patch.object(clean_merger, "fetch_public_repos", return_value=[repo]),
            mock.patch.object(clean_merger, "refresh_pr", return_value=(repo, pr_withdrawn)),
            mock.patch.object(clean_merger, "gql") as mock_gql,
        ):
            rc = clean_merger.main(["--owner", "edithatogo", "--apply"])
        self.assertEqual(rc, 0)
        mock_gql.assert_not_called()

    def test_install_skill_resolves_relative_agents_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run(
                [
                    "bash",
                    str(SCRIPTS_DIR / "install_skill.sh"),
                    "--agents-dir",
                    "agents",
                    "--hermes-dir",
                    "hermes",
                ],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            link = Path(tmp) / "hermes" / "github-estate-maintenance"
            self.assertTrue(link.is_symlink())
            self.assertTrue((link / "SKILL.md").is_file())



    def test_codeql_audit_paginates_default_branch_contexts(self) -> None:
        page1 = {
            "data": {
                "user": {
                    "repositories": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [
                            {
                                "name": "polyglot",
                                "isArchived": False,
                                "defaultBranchRef": {
                                    "name": "main",
                                    "target": {
                                        "statusCheckRollup": {
                                            "contexts": {
                                                "pageInfo": {"hasNextPage": True, "endCursor": "ctx_c1"},
                                                "nodes": [{"name": "Analyze (python)"}],
                                            }
                                        }
                                    },
                                },
                                "rulesets": {"nodes": []},
                                "branchProtectionRules": {
                                    "nodes": [
                                        {
                                            "id": "BP_1",
                                            "pattern": "main",
                                            "requiredStatusCheckContexts": ["Analyze (go)"],
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                }
            }
        }
        ctx_page2 = {
            "data": {
                "repository": {
                    "defaultBranchRef": {
                        "target": {
                            "statusCheckRollup": {
                                "contexts": {
                                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                                    "nodes": [{"name": "Analyze (go)"}],
                                }
                            }
                        }
                    }
                }
            }
        }
        responses = [
            subprocess.CompletedProcess(["gh"], 0, stdout=json.dumps(page1), stderr=""),
            subprocess.CompletedProcess(["gh"], 0, stdout=json.dumps(ctx_page2), stderr=""),
        ]
        with mock.patch.object(codeql_audit.subprocess, "run", side_effect=responses) as m:
            repos = codeql_audit.fetch_repos_graphql("edithatogo")
        self.assertEqual(m.call_count, 2)
        ctx_conn = repos[0]["defaultBranchRef"]["target"]["statusCheckRollup"]["contexts"]
        self.assertFalse(ctx_conn["pageInfo"]["hasNextPage"])
        self.assertEqual([n["name"] for n in ctx_conn["nodes"]], ["Analyze (python)", "Analyze (go)"])
        self.assertFalse(codeql_audit.is_stale_codeql_context("Analyze (go)", {"python", "go"}))


if __name__ == "__main__":
    unittest.main()
