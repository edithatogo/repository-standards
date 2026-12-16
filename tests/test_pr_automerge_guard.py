"""Offline stdlib unit tests for scripts/pr_automerge_guard.py and its workflow."""

from __future__ import annotations

from copy import deepcopy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import pr_automerge_guard as guard


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "pr-automerge-when-clean.yml"
OWNER = "edithatogo"
REPO = "edithatogo/repository-standards"


def make_pr(**overrides) -> dict:
    pr = {
        "id": "PR_kwDOExample1",
        "number": 42,
        "state": "OPEN",
        "isDraft": False,
        "isCrossRepository": False,
        "baseRefName": "main",
        "headRefOid": "a" * 40,
        "author": {"login": OWNER},
        "labels": {
            "pageInfo": {"hasNextPage": False},
            "nodes": [{"name": "automerge"}, {"name": "ci"}],
        },
        "reviewThreads": {
            "pageInfo": {"hasNextPage": False},
            "nodes": [{"isResolved": True}],
        },
        "autoMergeRequest": None,
    }
    pr.update(overrides)
    return pr


def make_repo_payload(prs: list[dict] | None = None, **overrides) -> dict:
    repo = {
        "nameWithOwner": REPO,
        "isArchived": False,
        "autoMergeAllowed": True,
        "squashMergeAllowed": True,
        "defaultBranchRef": {"name": "main"},
        "pullRequests": {
            "pageInfo": {"hasNextPage": False, "endCursor": None},
            "nodes": [] if prs is None else prs,
        },
    }
    repo.update(overrides)
    return repo


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            return self._body
        return self._body[:size]

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


class FakeGraphQLClient(guard.GitHubGraphQLClient):
    """In-memory stub honoring the real allowlist and mutation guard."""

    def __init__(self, responder, *, allow_mutations: bool = False) -> None:
        super().__init__("synthetic-test-token", allow_mutations=allow_mutations)
        self.calls: list[tuple[str, dict]] = []
        self._responder = responder

    def execute(self, query: str, variables: dict) -> dict:
        if query in guard.READ_ONLY_QUERIES:
            pass
        elif query in guard.ALLOWED_MUTATIONS:
            if not self._allow_mutations:
                raise ValueError("mutations_not_authorized")
        else:
            raise ValueError("disallowed_graphql_operation")
        self.calls.append((query, deepcopy(variables)))
        return self._responder(query, variables)


class AutoMergeEligibilityTests(unittest.TestCase):
    def test_clean_solo_maintainer_pr_is_eligible(self) -> None:
        decision, node_id = guard.evaluate_pull_request(
            make_pr(), expected_owner=OWNER
        )
        self.assertTrue(decision["eligible"])
        self.assertEqual(decision["action"], "would_enable")
        self.assertEqual(decision["reasons"], [])
        self.assertEqual(decision["unresolved_review_threads"], 0)
        self.assertEqual(node_id, "PR_kwDOExample1")

    def test_pr_with_zero_review_threads_is_eligible(self) -> None:
        pr = make_pr(
            reviewThreads={"pageInfo": {"hasNextPage": False}, "nodes": []}
        )
        decision, node_id = guard.evaluate_pull_request(pr, expected_owner=OWNER)
        self.assertTrue(decision["eligible"])
        self.assertEqual(decision["unresolved_review_threads"], 0)
        self.assertEqual(node_id, "PR_kwDOExample1")

    def test_every_single_ineligibility_gate_fails_closed(self) -> None:
        cases = [
            ("closed_state", {"state": "CLOSED"}, "state_not_open"),
            ("merged_state", {"state": "MERGED"}, "state_not_open"),
            ("missing_state", {"state": None}, "state_not_open"),
            ("draft_true", {"isDraft": True}, "pr_is_draft"),
            ("draft_none", {"isDraft": None}, "pr_is_draft"),
            ("draft_zero", {"isDraft": 0}, "pr_is_draft"),
            ("wrong_base", {"baseRefName": "develop"}, "base_branch_mismatch"),
            ("cross_repo_true", {"isCrossRepository": True}, "cross_repository_pr"),
            ("cross_repo_none", {"isCrossRepository": None}, "cross_repository_pr"),
            ("other_author", {"author": {"login": "someone-else"}}, "author_not_owner"),
            ("author_case_mismatch", {"author": {"login": OWNER.upper()}}, "author_not_owner"),
            ("author_none", {"author": None}, "author_not_owner"),
            (
                "missing_label",
                {"labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "ci"}]}},
                "missing_automerge_label",
            ),
            (
                "label_case_mismatch",
                {"labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "AutoMerge"}]}},
                "missing_automerge_label",
            ),
            (
                "labels_truncated",
                {"labels": {"pageInfo": {"hasNextPage": True}, "nodes": [{"name": "ci"}]}},
                "labels_truncated",
            ),
            ("labels_malformed", {"labels": None}, "invalid_labels"),
            (
                "unresolved_thread",
                {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": False},
                        "nodes": [{"isResolved": True}, {"isResolved": False}],
                    }
                },
                "unresolved_review_threads",
            ),
            (
                "threads_truncated",
                {
                    "reviewThreads": {
                        "pageInfo": {"hasNextPage": True},
                        "nodes": [{"isResolved": True}],
                    }
                },
                "review_threads_truncated",
            ),
            (
                "threads_malformed",
                {"reviewThreads": {"pageInfo": {}, "nodes": [{"isResolved": "yes"}]}},
                "invalid_review_threads",
            ),
            (
                "already_enabled",
                {"autoMergeRequest": {"enabledAt": "2026-01-01T00:00:00Z", "mergeMethod": "SQUASH"}},
                "automerge_already_enabled",
            ),
            ("missing_id", {"id": ""}, "missing_pr_id"),
            ("bool_number", {"number": True}, "invalid_pr_number"),
        ]
        for label, overrides, expected_reason in cases:
            with self.subTest(case=label):
                decision, node_id = guard.evaluate_pull_request(
                    make_pr(**overrides), expected_owner=OWNER
                )
                self.assertFalse(decision["eligible"])
                self.assertEqual(decision["action"], "skip")
                self.assertIn(expected_reason, decision["reasons"])
                self.assertIsNone(node_id)

    def test_missing_automerge_request_key_fails_closed(self) -> None:
        pr = make_pr()
        del pr["autoMergeRequest"]
        decision, node_id = guard.evaluate_pull_request(pr, expected_owner=OWNER)
        self.assertFalse(decision["eligible"])
        self.assertIn("automerge_state_unknown", decision["reasons"])
        self.assertIsNone(node_id)

    def test_repo_settings_require_strict_booleans_and_identity(self) -> None:
        base = {
            "nameWithOwner": REPO,
            "isArchived": False,
            "autoMergeAllowed": True,
            "squashMergeAllowed": True,
        }
        ok, reasons, summary = guard.evaluate_repo_settings(base, REPO)
        self.assertTrue(ok)
        self.assertEqual(reasons, [])
        self.assertTrue(summary["allow_auto_merge"])
        self.assertTrue(summary["allow_squash_merge"])

        failures = [
            ({"nameWithOwner": "other/repo"}, "repository_identity_mismatch"),
            ({"isArchived": True}, "repository_archived_or_unknown"),
            ({"isArchived": 0}, "repository_archived_or_unknown"),
            ({"autoMergeAllowed": False}, "repo_auto_merge_disabled"),
            ({"autoMergeAllowed": 1}, "repo_auto_merge_disabled"),
            ({"autoMergeAllowed": None}, "repo_auto_merge_disabled"),
            ({"squashMergeAllowed": False}, "repo_squash_merge_disabled"),
            ({"squashMergeAllowed": "true"}, "repo_squash_merge_disabled"),
            ({"allow_auto_merge": False}, "repo_auto_merge_disabled"),
            ({"allow_squash_merge": False}, "repo_squash_merge_disabled"),
        ]
        for override, expected_reason in failures:
            with self.subTest(override=override):
                payload = {**base, **override}
                ok, reasons, _ = guard.evaluate_repo_settings(payload, REPO)
                self.assertFalse(ok)
                self.assertIn(expected_reason, reasons)


class AutoMergeExecutionTests(unittest.TestCase):
    def test_dry_run_never_invokes_mutation_and_produces_deterministic_receipt(self) -> None:
        prs = [
            make_pr(id="PR_2", number=102),
            make_pr(id="PR_1", number=101, author={"login": "external"}),
        ]

        def responder(query, _variables):
            self.assertEqual(query, guard.OPEN_PRS_QUERY)
            return {"repository": make_repo_payload(prs)}

        client = FakeGraphQLClient(responder, allow_mutations=False)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=False, client=client)

        self.assertEqual(receipt["mode"], "dry_run")
        self.assertEqual(receipt["summary"], {
            "eligible": 1,
            "enabled": 0,
            "errors": 0,
            "evaluated": 2,
            "skipped": 1,
            "would_enable": 1,
        })
        # Sorted deterministically by PR number even though API returned 102 before 101.
        self.assertEqual([d["number"] for d in receipt["decisions"]], [101, 102])
        self.assertEqual(receipt["decisions"][0]["action"], "skip")
        self.assertEqual(receipt["decisions"][1]["action"], "would_enable")
        self.assertEqual(len(client.calls), 1)
        # Re-rendering receipt is byte-identical.
        self.assertEqual(guard.render_receipt(receipt), guard.render_receipt(receipt))

    def test_apply_enables_squash_automerge_only_for_eligible_prs(self) -> None:
        prs = [
            make_pr(id="PR_eligible", number=10),
            make_pr(id="PR_draft", number=11, isDraft=True),
            make_pr(
                id="PR_unresolved",
                number=12,
                reviewThreads={
                    "pageInfo": {"hasNextPage": False},
                    "nodes": [{"isResolved": False}],
                },
            ),
        ]
        mutated_ids: list[str] = []

        def responder(query, variables):
            if query == guard.OPEN_PRS_QUERY:
                return {"repository": make_repo_payload(prs)}
            if query == guard.ENABLE_AUTOMERGE_MUTATION:
                mutated_ids.append(variables["pullRequestId"])
                return {
                    "enablePullRequestAutoMerge": {
                        "pullRequest": {
                            "id": variables["pullRequestId"],
                            "number": 10,
                            "autoMergeRequest": {
                                "enabledAt": "2026-12-16T00:00:00Z",
                                "mergeMethod": "SQUASH",
                            },
                        }
                    }
                }
            raise AssertionError(f"Unexpected query: {query}")

        client = FakeGraphQLClient(responder, allow_mutations=True)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)

        self.assertEqual(mutated_ids, ["PR_eligible"])
        self.assertEqual(receipt["summary"]["enabled"], 1)
        self.assertEqual(receipt["summary"]["skipped"], 2)
        self.assertEqual(receipt["summary"]["errors"], 0)
        self.assertEqual(receipt["decisions"][0]["action"], "enabled")

    def test_apply_blocks_when_repo_automerge_or_squash_disabled(self) -> None:
        def responder(query, _variables):
            self.assertEqual(query, guard.OPEN_PRS_QUERY)
            return {
                "repository": make_repo_payload(
                    [make_pr()], autoMergeAllowed=False, squashMergeAllowed=True
                )
            }

        client = FakeGraphQLClient(responder, allow_mutations=True)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)

        self.assertEqual(len(client.calls), 1)
        self.assertEqual(receipt["summary"]["eligible"], 0)
        self.assertEqual(receipt["summary"]["enabled"], 0)
        self.assertEqual(receipt["summary"]["errors"], 0)
        self.assertFalse(receipt["repo_settings"]["eligible"])
        self.assertIn("repo_auto_merge_disabled", receipt["decisions"][0]["reasons"])

    def test_single_pr_mode_queries_only_requested_pr_and_fails_closed_if_missing(self) -> None:
        def responder_found(query, variables):
            self.assertEqual(query, guard.SINGLE_PR_QUERY)
            self.assertEqual(variables["number"], 555)
            repo_payload = make_repo_payload()
            del repo_payload["pullRequests"]
            repo_payload["pullRequest"] = make_pr(number=555, id="PR_555")
            return {"repository": repo_payload}

        client = FakeGraphQLClient(responder_found, allow_mutations=False)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, pr_number=555, client=client)
        self.assertEqual(receipt["pr_filter"], 555)
        self.assertEqual(receipt["summary"]["would_enable"], 1)

        def responder_missing(query, _variables):
            self.assertEqual(query, guard.SINGLE_PR_QUERY)
            repo_payload = make_repo_payload()
            del repo_payload["pullRequests"]
            repo_payload["pullRequest"] = None
            return {"repository": repo_payload}

        client_missing = FakeGraphQLClient(responder_missing, allow_mutations=False)
        receipt_missing = guard.run_guard(
            repo=REPO, owner=OWNER, pr_number=999, client=client_missing
        )
        self.assertEqual(receipt_missing["errors"], ["pull_request_not_found"])
        self.assertEqual(receipt_missing["summary"]["errors"], 1)

    def test_unconfirmed_or_failed_mutation_records_error(self) -> None:
        def responder_wrong_method(query, variables):
            if query == guard.OPEN_PRS_QUERY:
                return {"repository": make_repo_payload([make_pr(number=7, id="PR_7")])}
            return {
                "enablePullRequestAutoMerge": {
                    "pullRequest": {
                        "id": variables["pullRequestId"],
                        "number": 7,
                        "autoMergeRequest": {
                            "enabledAt": "2026-12-16T00:00:00Z",
                            "mergeMethod": "MERGE",
                        },
                    }
                }
            }

        client = FakeGraphQLClient(responder_wrong_method, allow_mutations=True)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)
        self.assertEqual(receipt["decisions"][0]["action"], "error")
        self.assertIn("enable_automerge_unconfirmed", receipt["decisions"][0]["reasons"])
        self.assertEqual(receipt["summary"]["errors"], 1)

    def test_transport_security_and_strict_json_parsing(self) -> None:
        with self.assertRaises(ValueError):
            guard.GitHubGraphQLClient("tok", api_url="http://api.github.com/graphql")
        with self.assertRaises(ValueError):
            guard.GitHubGraphQLClient("tok", api_url="https://evil.example/graphql")
        with self.assertRaises(ValueError):
            guard.strict_json_loads(b'{"a": 1, "a": 2}')
        with self.assertRaises(ValueError):
            guard.strict_json_loads(b'{"a": NaN}')

        read_only = guard.GitHubGraphQLClient(
            "secret-sentinel-token",
            allow_mutations=False,
            opener=lambda _req, timeout=30: FakeResponse(b'{"data": {}}'),
        )
        with self.assertRaises(ValueError):
            read_only.execute(guard.ENABLE_AUTOMERGE_MUTATION, {"pullRequestId": "PR_1"})
        with self.assertRaises(ValueError):
            read_only.execute("mutation { deleteBranch }", {})

        def failing_opener(_req, timeout=30):
            raise urllib.error.HTTPError(
                guard.DEFAULT_API_URL,
                403,
                "Forbidden secret-sentinel-token",
                {},
                io.BytesIO(b"secret-sentinel-token"),
            )

        failing = guard.GitHubGraphQLClient("secret-sentinel-token", opener=failing_opener)
        with self.assertRaises(guard.GuardAPIError) as ctx:
            failing.execute(guard.OPEN_PRS_QUERY, {"owner": OWNER, "repo": "r", "cursor": None})
        self.assertEqual(ctx.exception.code, "http_403_unauthorized")
        self.assertNotIn("secret-sentinel-token", str(ctx.exception))

    def test_cli_validation_and_missing_token_write_failure_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_invalid = Path(tmpdir) / "invalid.json"
            rc = guard.main([
                "--repo", REPO,
                "--owner", "wrong-owner",
                "--output", str(out_invalid),
            ])
            self.assertEqual(rc, 2)
            payload = json.loads(out_invalid.read_text(encoding="utf-8"))
            self.assertEqual(payload["errors"], ["owner_repository_mismatch"])

            out_no_token = Path(tmpdir) / "no_token.json"
            with patch.dict(os.environ, {}, clear=True):
                rc2 = guard.main(["--repo", REPO, "--output", str(out_no_token)])
            self.assertEqual(rc2, 1)
            payload2 = json.loads(out_no_token.read_text(encoding="utf-8"))
            self.assertEqual(payload2["errors"], ["missing_github_token"])


class AutoMergeWorkflowContractTests(unittest.TestCase):
    """Pure-stdlib static checks on .github/workflows/pr-automerge-when-clean.yml."""

    def test_workflow_avoids_dangerous_triggers_and_uses_exact_pins(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        self.assertNotIn("pull_request_target", raw)
        self.assertNotIn("workflow_run", raw)
        self.assertIn("cron: '27 * * * *'", raw)
        self.assertIn("permissions: {}", raw)
        self.assertIn("persist-credentials: false", raw)
        self.assertIn("retention-days: 14", raw)
        self.assertIn("timeout-minutes: 10", raw)
        for pinned in (
            "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
            "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0",
            "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
            "step-security/harden-runner@a0aec960f8e7f7f2a0335a089fb53d28a4bedeab # v2.24.0",
        ):
            self.assertIn(pinned, raw)
        # Ensure apply job is strictly restricted to main and never runs on pull_request.
        self.assertIn("github.ref == 'refs/heads/main'", raw)
        self.assertIn("inputs.dry_run == false", raw)


if __name__ == "__main__":
    unittest.main()
