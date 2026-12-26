"""Unit tests for scripts/stale_branch_audit.py and stale-branch-audit.yml."""
from __future__ import annotations

from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import stale_branch_audit as sba

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "stale-branch-audit.yml"

EXPECTED_PINS = (
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0",
    "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
)


class StaleBranchClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)

    def _sample_fixture(self) -> dict:
        return {
            "repository": "edithatogo/repository-standards",
            "default_branch": "main",
            "now": "2026-12-16T12:00:00Z",
            "open_prs": [
                {"number": 524, "head_ref": "feat/open-pr-head", "base_ref": "main", "same_repo": True},
                {"number": 525, "head_ref": "feat/child", "base_ref": "feat/open-pr-base", "same_repo": True},
                {"number": 526, "head_ref": "fork-branch-collision", "base_ref": "main", "same_repo": False},
            ],
            "branches": [
                {
                    "name": "main",
                    "sha": "1" * 40,
                    "protected": True,
                    "committed_at": "2026-12-16T00:00:00Z",
                },
                {
                    "name": "automation/merge-conflicts-state",
                    "sha": "2" * 40,
                    "protected": False,
                    "committed_at": "2026-09-01T00:00:00Z",
                    "compare_status": "behind",
                    "ahead_by": 0,
                    "behind_by": 10,
                },
                {
                    "name": "release/v2",
                    "sha": "3" * 40,
                    "protected": True,
                    "committed_at": "2026-08-01T00:00:00Z",
                    "compare_status": "behind",
                    "ahead_by": 0,
                    "behind_by": 25,
                },
                {
                    "name": "feat/open-pr-head",
                    "sha": "4" * 40,
                    "protected": False,
                    "committed_at": "2026-08-01T00:00:00Z",
                    "compare_status": "identical",
                    "ahead_by": 0,
                    "behind_by": 0,
                },
                {
                    "name": "feat/open-pr-base",
                    "sha": "5" * 40,
                    "protected": False,
                    "committed_at": "2026-08-01T00:00:00Z",
                    "compare_status": "behind",
                    "ahead_by": 0,
                    "behind_by": 4,
                },
                {
                    "name": "feat/fresh-identical",
                    "sha": "6" * 40,
                    "protected": False,
                    "committed_at": "2026-12-10T00:00:00Z",
                    "compare_status": "identical",
                    "ahead_by": 0,
                    "behind_by": 0,
                },
                {
                    "name": "automation/conflict-canary/recent-run",
                    "sha": "7" * 40,
                    "protected": False,
                    "committed_at": "2026-12-01T00:00:00Z",
                    "compare_status": "diverged",
                    "ahead_by": 2,
                    "behind_by": 5,
                },
                {
                    "name": "feat/old-merged-behind",
                    "sha": "8" * 40,
                    "protected": False,
                    "committed_at": "2026-10-01T00:00:00Z",
                    "compare_status": "behind",
                    "ahead_by": 0,
                    "behind_by": 12,
                },
                {
                    "name": "feat/old-merged-identical",
                    "sha": "9" * 40,
                    "protected": False,
                    "committed_at": "2026-11-16T12:00:00Z",
                    "compare_status": "identical",
                    "ahead_by": 0,
                    "behind_by": 0,
                },
                {
                    "name": "automation/conflict-canary/stale-run",
                    "sha": "a" * 40,
                    "protected": False,
                    "committed_at": "2026-10-15T00:00:00Z",
                    "compare_status": "diverged",
                    "ahead_by": 3,
                    "behind_by": 20,
                },
                {
                    "name": "feat/old-unmerged",
                    "sha": "b" * 40,
                    "protected": False,
                    "committed_at": "2026-09-15T00:00:00Z",
                    "compare_status": "diverged",
                    "ahead_by": 4,
                    "behind_by": 18,
                },
                {
                    "name": "feat/missing-timestamp",
                    "sha": "c" * 40,
                    "protected": False,
                    "committed_at": None,
                    "compare_status": "behind",
                    "ahead_by": 0,
                    "behind_by": 1,
                },
                {
                    "name": "fork-branch-collision",
                    "sha": "d" * 40,
                    "protected": False,
                    "committed_at": "2026-10-01T00:00:00Z",
                    "compare_status": "behind",
                    "ahead_by": 0,
                    "behind_by": 5,
                },
            ],
        }

    def test_classification_categories_and_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            fixture_path = Path(tmpdir) / "fixture.json"
            fixture_path.write_text(json.dumps(self._sample_fixture()), encoding="utf-8")
            repo, default_branch, fixture_now, branches, open_prs = sba.load_fixture(fixture_path)

        records, default_candidates = sba.audit_branches(
            repository=repo,
            default_branch=default_branch,
            branches=branches,
            open_prs=open_prs,
            now=fixture_now or self.now,
            max_age_days=30,
            include_unmerged=False,
        )
        by_name = {rec.name: rec for rec in records}

        self.assertNotIn("main", by_name)
        self.assertEqual(by_name["automation/merge-conflicts-state"].classification, "keep_protected")
        self.assertEqual(by_name["release/v2"].classification, "keep_protected")
        self.assertEqual(by_name["feat/open-pr-head"].classification, "keep_active_pr")
        self.assertEqual(by_name["feat/open-pr-base"].classification, "keep_active_pr")
        self.assertEqual(by_name["feat/fresh-identical"].classification, "keep_recent")
        self.assertEqual(by_name["automation/conflict-canary/recent-run"].classification, "keep_recent")
        self.assertEqual(by_name["feat/old-merged-behind"].classification, "prune_merged_or_ephemeral")
        self.assertEqual(by_name["feat/old-merged-identical"].classification, "prune_merged_or_ephemeral")
        self.assertEqual(by_name["automation/conflict-canary/stale-run"].classification, "prune_merged_or_ephemeral")
        self.assertEqual(by_name["fork-branch-collision"].classification, "prune_merged_or_ephemeral")
        self.assertEqual(by_name["feat/old-unmerged"].classification, "review_stale_unmerged")
        self.assertEqual(by_name["feat/missing-timestamp"].classification, "review_stale_unmerged")

        self.assertEqual(
            {rec.name for rec in default_candidates},
            {
                "feat/old-merged-behind",
                "feat/old-merged-identical",
                "automation/conflict-canary/stale-run",
                "fork-branch-collision",
            },
        )

        # With --include-unmerged, confirmed stale unmerged branches become eligible,
        # while missing-timestamp branches still fail closed and protected/PR/recent stay safe.
        _, unmerged_candidates = sba.audit_branches(
            repository=repo,
            default_branch=default_branch,
            branches=branches,
            open_prs=open_prs,
            now=fixture_now or self.now,
            max_age_days=30,
            include_unmerged=True,
        )
        self.assertEqual(
            {rec.name for rec in unmerged_candidates},
            {
                "feat/old-merged-behind",
                "feat/old-merged-identical",
                "automation/conflict-canary/stale-run",
                "fork-branch-collision",
                "feat/old-unmerged",
            },
        )
        self.assertNotIn("feat/missing-timestamp", {rec.name for rec in unmerged_candidates})

    def test_cli_fixture_dry_run_vs_prune_and_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            fixture_path = tmp / "fixture.json"
            fixture_path.write_text(json.dumps(self._sample_fixture()), encoding="utf-8")

            dry_json = tmp / "dry.json"
            dry_md = tmp / "dry.md"
            with patch("sys.stdout", new=io.StringIO()):
                rc = sba.main(
                    [
                        "--fixture-json",
                        str(fixture_path),
                        "--max-age-days",
                        "30",
                        "--json-out",
                        str(dry_json),
                        "--markdown-out",
                        str(dry_md),
                    ]
                )
            self.assertEqual(rc, 0)
            dry_report = json.loads(dry_json.read_text(encoding="utf-8"))
            self.assertTrue(dry_report["dry_run"])
            self.assertEqual(dry_report["pruned"], [])
            self.assertEqual(dry_report["counts"]["prune_candidates"], 4)
            md_text = dry_md.read_text(encoding="utf-8")
            self.assertIn("# Stale Branch Audit:", md_text)
            self.assertIn("`prune_merged_or_ephemeral`", md_text)
            self.assertIn("`feat/old-unmerged`", md_text)

            prune_json = tmp / "prune.json"
            with patch("sys.stdout", new=io.StringIO()):
                rc2 = sba.main(
                    [
                        "--fixture-json",
                        str(fixture_path),
                        "--prune",
                        "--json-out",
                        str(prune_json),
                    ]
                )
            self.assertEqual(rc2, 0)
            prune_report = json.loads(prune_json.read_text(encoding="utf-8"))
            self.assertFalse(prune_report["dry_run"])
            pruned_names = {entry["name"] for entry in prune_report["pruned"]}
            self.assertEqual(
                pruned_names,
                {
                    "feat/old-merged-behind",
                    "feat/old-merged-identical",
                    "automation/conflict-canary/stale-run",
                    "fork-branch-collision",
                },
            )
            self.assertNotIn("feat/old-unmerged", pruned_names)

    def test_can_delete_record_blocks_protected_even_if_classification_tampered(self) -> None:
        tampered = sba.BranchAuditRecord(
            name="automation/merge-conflicts-state",
            sha="1" * 40,
            protected=False,
            allowlisted=False,
            ephemeral=False,
            active_pr_numbers=(),
            committed_at="2025-01-01T00:00:00Z",
            age_days=500.0,
            compare_status="behind",
            ahead_by=0,
            behind_by=10,
            classification="prune_merged_or_ephemeral",
            reason="tampered",
            eligible_default_prune=True,
            eligible_unmerged_prune=True,
        )
        self.assertFalse(
            sba.can_delete_record(
                tampered,
                default_branch="main",
                max_age_days=30,
                allowlist=sba.DEFAULT_ALLOWLIST,
                active_pr_map={},
                include_unmerged=True,
            )
        )

    def test_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            sba.validate_repo_slug("invalid-slug")
        with self.assertRaises(ValueError):
            sba.validate_repo_slug("../escape")
        with self.assertRaises(ValueError):
            sba.parse_max_age_days("-5")
        with self.assertRaises(ValueError):
            sba.parse_max_age_days("30; rm -rf /")
        self.assertEqual(sba.parse_max_age_days("45"), 45)

    def test_live_mode_prunes_only_eligible_and_never_logs_token(self) -> None:
        secret_token = "ghp_DO_NOT_LOG_THIS_SECRET_TOKEN_123456"
        deleted_urls: list[str] = []
        revalidated_branches: list[str] = []

        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/stale-merged", "protected": False, "commit": {"sha": "2" * 40}},
                    {"name": "feat/stale-unmerged", "protected": False, "commit": {"sha": "3" * 40}},
                ], {}
            if "/branches/feat%2Fstale-merged" in url:
                revalidated_branches.append("feat/stale-merged")
                return {"name": "feat/stale-merged", "protected": False, "commit": {"sha": "2" * 40}}, {}
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/main...feat%2Fstale-merged" in url:
                return {"status": "behind", "ahead_by": 0, "behind_by": 3}, {}
            if "/compare/main...feat%2Fstale-unmerged" in url:
                return {"status": "diverged", "ahead_by": 2, "behind_by": 3}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": secret_token}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 0)
        output = stdout.getvalue()
        self.assertNotIn(secret_token, output)
        report = json.loads(output)
        self.assertEqual(revalidated_branches, ["feat/stale-merged"])
        self.assertEqual([item["name"] for item in report["pruned"]], ["feat/stale-merged"])
        self.assertEqual(report["skipped_on_revalidation"], [])
        self.assertEqual(
            deleted_urls,
            ["https://api.github.com/repos/edithatogo/repository-standards/git/refs/heads/feat/stale-merged"],
        )

    def test_live_prune_skips_when_head_sha_changes_before_delete(self) -> None:
        deleted_urls: list[str] = []

        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/raced-push", "protected": False, "commit": {"sha": "2" * 40}},
                ], {}
            if "/branches/feat%2Fraced-push" in url:
                # New commit pushed after initial audit capture.
                return {"name": "feat/raced-push", "protected": False, "commit": {"sha": "9" * 40}}, {}
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/main...feat%2Fraced-push" in url:
                return {"status": "behind", "ahead_by": 0, "behind_by": 3}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            json_out = tmp / "prune.json"
            md_out = tmp / "prune.md"
            with patch.dict("os.environ", {"GH_TOKEN": "tok_test"}, clear=False), patch.object(
                sba.GitHubBranchClient, "_request_json", new=fake_request_json
            ), patch("sys.stdout", new=io.StringIO()):
                rc = sba.main(
                    [
                        "--repo",
                        "edithatogo/repository-standards",
                        "--now",
                        "2026-12-16T12:00:00Z",
                        "--prune",
                        "--json-out",
                        str(json_out),
                        "--markdown-out",
                        str(md_out),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertEqual(deleted_urls, [])
            report = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(report["pruned"], [])
            self.assertEqual(report["counts"]["skipped_on_revalidation"], 1)
            self.assertEqual(report["skipped_on_revalidation"][0]["name"], "feat/raced-push")
            self.assertEqual(report["skipped_on_revalidation"][0]["reason"], "head_sha_changed")
            self.assertEqual(report["skipped_on_revalidation"][0]["expected_sha"], "2" * 40)
            self.assertEqual(report["skipped_on_revalidation"][0]["observed_sha"], "9" * 40)
            md_text = md_out.read_text(encoding="utf-8")
            self.assertIn("## Skipped on Revalidation (1)", md_text)
            self.assertIn("head_sha_changed", md_text)

    def test_live_prune_skips_when_open_pr_appears_as_head_or_base(self) -> None:
        deleted_urls: list[str] = []

        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/raced-head-pr", "protected": False, "commit": {"sha": "2" * 40}},
                    {"name": "feat/raced-base-pr", "protected": False, "commit": {"sha": "3" * 40}},
                ], {}
            if "/branches/feat%2Fraced-head-pr" in url:
                return {"name": "feat/raced-head-pr", "protected": False, "commit": {"sha": "2" * 40}}, {}
            if "/branches/feat%2Fraced-base-pr" in url:
                return {"name": "feat/raced-base-pr", "protected": False, "commit": {"sha": "3" * 40}}, {}
            if "head=edithatogo%3Afeat%2Fraced-head-pr" in url:
                return [
                    {
                        "number": 701,
                        "head": {
                            "ref": "feat/raced-head-pr",
                            "repo": {"full_name": "edithatogo/repository-standards"},
                        },
                        "base": {"ref": "main"},
                    }
                ], {}
            if "base=feat%2Fraced-base-pr" in url:
                return [
                    {
                        "number": 702,
                        "head": {
                            "ref": "feat/child",
                            "repo": {"full_name": "edithatogo/repository-standards"},
                        },
                        "base": {"ref": "feat/raced-base-pr"},
                    }
                ], {}
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/" in url:
                return {"status": "behind", "ahead_by": 0, "behind_by": 2}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": "tok_test"}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 0)
        self.assertEqual(deleted_urls, [])
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["pruned"], [])
        reasons = {item["name"]: item["reason"] for item in report["skipped_on_revalidation"]}
        self.assertEqual(
            reasons,
            {
                "feat/raced-head-pr": "open_pr_appeared",
                "feat/raced-base-pr": "open_pr_appeared",
            },
        )

    def test_live_prune_skips_when_branch_becomes_protected_or_unmerged(self) -> None:
        deleted_urls: list[str] = []
        compare_calls = {"feat/now-unmerged": 0}

        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/now-protected", "protected": False, "commit": {"sha": "2" * 40}},
                    {"name": "feat/now-unmerged", "protected": False, "commit": {"sha": "3" * 40}},
                ], {}
            if "/branches/feat%2Fnow-protected" in url:
                return {"name": "feat/now-protected", "protected": True, "commit": {"sha": "2" * 40}}, {}
            if "/branches/feat%2Fnow-unmerged" in url:
                return {"name": "feat/now-unmerged", "protected": False, "commit": {"sha": "3" * 40}}, {}
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/main...feat%2Fnow-protected" in url:
                return {"status": "behind", "ahead_by": 0, "behind_by": 1}, {}
            if "/compare/main...feat%2Fnow-unmerged" in url:
                compare_calls["feat/now-unmerged"] += 1
                if compare_calls["feat/now-unmerged"] == 1:
                    return {"status": "behind", "ahead_by": 0, "behind_by": 1}, {}
                return {"status": "diverged", "ahead_by": 1, "behind_by": 2}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": "tok_test"}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 0)
        self.assertEqual(deleted_urls, [])
        report = json.loads(stdout.getvalue())
        reasons = {item["name"]: item["reason"] for item in report["skipped_on_revalidation"]}
        self.assertEqual(
            reasons,
            {
                "feat/now-protected": "branch_protected",
                "feat/now-unmerged": "compare_status_not_merged",
            },
        )

    def test_live_prune_fails_closed_on_revalidation_api_error(self) -> None:
        deleted_urls: list[str] = []

        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/reval-503", "protected": False, "commit": {"sha": "2" * 40}},
                ], {}
            if "/branches/feat%2Freval-503" in url:
                err = urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
                self.addCleanup(err.close)
                raise err
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/" in url:
                return {"status": "behind", "ahead_by": 0, "behind_by": 2}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": "tok_test"}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(deleted_urls, [])
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["skipped_on_revalidation"][0]["reason"], "revalidation_error")
        self.assertEqual(len(report["errors"]), 1)
        self.assertIn("503", report["errors"][0]["error"])

    def test_live_delete_http_error_recorded_cleanly(self) -> None:
        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                err = urllib.error.HTTPError(url, 422, "Unprocessable Entity", {}, None)
                self.addCleanup(err.close)
                raise err
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "automation/conflict-canary/old", "protected": False, "commit": {"sha": "2" * 40}},
                ], {}
            if "/branches/automation%2Fconflict-canary%2Fold" in url:
                return {
                    "name": "automation/conflict-canary/old",
                    "protected": False,
                    "commit": {"sha": "2" * 40},
                }, {}
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/" in url:
                return {"status": "ahead", "ahead_by": 1, "behind_by": 0}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GITHUB_TOKEN": "tok_test"}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 1)
        report = json.loads(stdout.getvalue())
        self.assertEqual(len(report["errors"]), 1)
        self.assertEqual(report["errors"][0]["branch"], "automation/conflict-canary/old")

    def test_squash_merged_exact_sha_pr_is_pruned_and_mismatches_held(self) -> None:
        deleted_urls: list[str] = []

        def fake_request_json(self_client, url: str, method: str = "GET"):
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/squash-exact", "protected": False, "commit": {"sha": "2" * 40}},
                    {"name": "feat/squash-moved", "protected": False, "commit": {"sha": "3" * 40}},
                    {"name": "feat/closed-unmerged", "protected": False, "commit": {"sha": "4" * 40}},
                    {"name": "feat/fork-squash", "protected": False, "commit": {"sha": "5" * 40}},
                ], {}
            if "/branches/feat%2Fsquash-exact" in url:
                return {"name": "feat/squash-exact", "protected": False, "commit": {"sha": "2" * 40}}, {}
            if "state=closed&head=edithatogo%3Afeat%2Fsquash-exact&base=main" in url:
                return [
                    {
                        "number": 701,
                        "merged_at": "2026-10-02T00:00:00Z",
                        "base": {"ref": "main"},
                        "head": {
                            "ref": "feat/squash-exact",
                            "sha": "2" * 40,
                            "repo": {"full_name": "edithatogo/repository-standards"},
                        },
                    }
                ], {}
            if "state=closed&head=edithatogo%3Afeat%2Fsquash-moved&base=main" in url:
                return [
                    {
                        "number": 702,
                        "merged_at": "2026-10-02T00:00:00Z",
                        "base": {"ref": "main"},
                        "head": {
                            "ref": "feat/squash-moved",
                            "sha": "9" * 40,
                            "repo": {"full_name": "edithatogo/repository-standards"},
                        },
                    }
                ], {}
            if "state=closed&head=edithatogo%3Afeat%2Fclosed-unmerged&base=main" in url:
                return [
                    {
                        "number": 703,
                        "merged_at": None,
                        "base": {"ref": "main"},
                        "head": {
                            "ref": "feat/closed-unmerged",
                            "sha": "4" * 40,
                            "repo": {"full_name": "edithatogo/repository-standards"},
                        },
                    }
                ], {}
            if "state=closed&head=edithatogo%3Afeat%2Ffork-squash&base=main" in url:
                return [
                    {
                        "number": 704,
                        "merged_at": "2026-10-02T00:00:00Z",
                        "base": {"ref": "main"},
                        "head": {
                            "ref": "feat/fork-squash",
                            "sha": "5" * 40,
                            "repo": {"full_name": "other-owner/repository-standards"},
                        },
                    }
                ], {}
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/" in url:
                return {"status": "diverged", "ahead_by": 2, "behind_by": 10}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": "tok_test"}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 0)
        report = json.loads(stdout.getvalue())
        self.assertEqual([item["name"] for item in report["pruned"]], ["feat/squash-exact"])
        by_name = {item["name"]: item for item in report["branches"]}
        self.assertEqual(by_name["feat/squash-exact"]["merged_pr_number"], 701)
        self.assertIn("PR #701", by_name["feat/squash-exact"]["reason"])
        for held in ("feat/squash-moved", "feat/closed-unmerged", "feat/fork-squash"):
            self.assertEqual(by_name[held]["classification"], "review_stale_unmerged")
        self.assertEqual(
            deleted_urls,
            ["https://api.github.com/repos/edithatogo/repository-standards/git/refs/heads/feat/squash-exact"],
        )

    def test_live_prune_revalidation_fails_closed_if_merged_pr_check_errors(self) -> None:
        deleted_urls: list[str] = []
        pr_calls = 0

        def fake_request_json(self_client, url: str, method: str = "GET"):
            nonlocal pr_calls
            if method == "DELETE":
                deleted_urls.append(url)
                return None, {}
            if url.endswith("/repos/edithatogo/repository-standards"):
                return {"default_branch": "main"}, {}
            if "/branches?" in url:
                return [
                    {"name": "main", "protected": True, "commit": {"sha": "1" * 40}},
                    {"name": "feat/squash-err", "protected": False, "commit": {"sha": "2" * 40}},
                ], {}
            if "/branches/feat%2Fsquash-err" in url:
                return {"name": "feat/squash-err", "protected": False, "commit": {"sha": "2" * 40}}, {}
            if "state=closed&head=edithatogo%3Afeat%2Fsquash-err&base=main" in url:
                pr_calls += 1
                if pr_calls == 1:
                    return [
                        {
                            "number": 801,
                            "merged_at": "2026-10-02T00:00:00Z",
                            "base": {"ref": "main"},
                            "head": {
                                "ref": "feat/squash-err",
                                "sha": "2" * 40,
                                "repo": {"full_name": "edithatogo/repository-standards"},
                            },
                        }
                    ], {}
                err = urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
                self.addCleanup(err.close)
                raise err
            if "/pulls?" in url:
                return [], {}
            if "/commits/" in url:
                return {"commit": {"committer": {"date": "2026-09-01T00:00:00Z"}}}, {}
            if "/compare/" in url:
                return {"status": "diverged", "ahead_by": 1, "behind_by": 5}, {}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": "tok_test"}, clear=False), patch.object(
            sba.GitHubBranchClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = sba.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--now",
                    "2026-12-16T12:00:00Z",
                    "--prune",
                ]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(deleted_urls, [])
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["skipped_on_revalidation"][0]["reason"], "revalidation_error")
        self.assertIn("merged PR check", report["errors"][0]["error"])


class StaleBranchWorkflowContractTests(unittest.TestCase):
    def test_workflow_pins_triggers_and_zizmor_safety(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        for pin in EXPECTED_PINS:
            self.assertIn(pin, raw)
        self.assertIn("cron: '19 4 * * 1'", raw)
        self.assertIn("persist-credentials: false", raw)
        self.assertIn("retention-days: 14", raw)
        self.assertIn("github.event_name == 'workflow_dispatch'", raw)
        self.assertIn("github.event_name == 'schedule'", raw)
        self.assertEqual(raw.count("github.repository_id == '1318044577'"), 2)
        self.assertEqual(raw.count("github.event.repository.private == false"), 2)
        prune_section = raw.split("\n  prune:\n", 1)[1]
        self.assertIn("github.event_name == 'schedule'", prune_section)
        self.assertIn("github.run_attempt == 1", prune_section)
        self.assertIn("github.ref == 'refs/heads/main'", raw)
        self.assertIn("inputs.dry_run == false", raw)
        self.assertNotIn("--include-unmerged", raw)

        # Ensure no ${{ ... }} expression appears inside any run: block.
        in_run = False
        run_indent = 0
        for line in raw.splitlines():
            stripped = line.lstrip()
            indent = len(line) - len(stripped)
            if stripped.startswith("run:"):
                in_run = True
                run_indent = indent
                self.assertNotIn("${{", stripped, f"Template interpolation in run line: {line}")
                continue
            if in_run:
                if stripped and indent <= run_indent:
                    in_run = False
                else:
                    self.assertNotIn("${{", line, f"Template interpolation inside run block: {line}")

        # Verify every uses: line is pinned to a 40-char lowercase hex SHA.
        for match in re.finditer(r"^\s*-?\s*uses:\s*([^\s#]+)", raw, re.MULTILINE):
            ref = match.group(1)
            self.assertRegex(ref, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")

    def test_workflow_preserves_summary_and_artifacts_on_script_failure(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        # Both audit and prune jobs capture rc, write step summary if non-empty, then exit "$rc".
        self.assertEqual(raw.count("|| rc=$?"), 2)
        self.assertEqual(raw.count('exit "$rc"'), 2)
        self.assertEqual(raw.count('>> "$GITHUB_STEP_SUMMARY"'), 2)
        # Every upload-artifact step must run even after step failure.
        upload_blocks = re.findall(
            r"- name: Upload [^\n]+\n(?:\s+[^\n]+\n){1,4}",
            raw,
        )
        self.assertEqual(len(upload_blocks), 2)
        for block in upload_blocks:
            self.assertIn("actions/upload-artifact@", block)
            self.assertTrue(
                "if: always()" in block or "!cancelled()" in block,
                f"Upload step missing failure-preserving condition:\n{block}",
            )


if __name__ == "__main__":
    unittest.main()
