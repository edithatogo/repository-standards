"""Deterministic public rollout and exact-commit GitHub fixtures. No external I/O."""

from copy import deepcopy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

import estate_pr_automerge as estate
import pr_automerge_guard as guard
from _github_api import GitHubAPIError


SOURCE = Path(__file__).resolve().parents[1]
BASE = "b" * 40
HEAD = "a" * 40
TARGET = "edithatogo/consumer"


def repo(name="consumer", rid=21, **overrides):
    return (
        dict(
            id=rid,
            name=name,
            full_name="edithatogo/" + name,
            owner={"login": "edithatogo", "id": estate.OWNER_ID},
            default_branch="main",
            private=False,
            visibility="public",
            fork=False,
            archived=False,
            disabled=False,
            has_pull_requests=True,
        )
        | overrides
    )


def metadata(r=None):
    row = r or repo()
    return dict(
        nameWithOwner=row["full_name"],
        databaseId=row["id"],
        isPrivate=False,
        visibility="PUBLIC",
        isFork=False,
        isDisabled=False,
        isArchived=False,
        autoMergeAllowed=True,
        squashMergeAllowed=True,
        defaultBranchRef={"name": "main", "target": {"oid": BASE}},
    )


def connection(items, more=False, cursor=None, total=None):
    return {
        "nodes": items,
        "totalCount": len(items) if total is None else total,
        "pageInfo": {"hasNextPage": more, "endCursor": cursor},
    }


def pr(number=1, **overrides):
    return (
        dict(
            id=f"PR_test_{number}",
            number=number,
            state="OPEN",
            isDraft=False,
            isCrossRepository=False,
            author={"__typename": "User", "login": "edithatogo"},
            title="Scoped change",
            baseRefName="main",
            baseRefOid=BASE,
            headRefName="topic",
            headRefOid=HEAD,
            baseRef={"name": "main", "prefix": "refs/heads/", "target": {"oid": BASE}},
            headRef={"name": "topic", "prefix": "refs/heads/", "target": {"oid": HEAD}},
            mergeable="MERGEABLE",
            mergeStateStatus="CLEAN",
            autoMergeRequest=None,
            reviewDecision=None,
            labels=connection([{"name": "automerge"}]),
            reviewThreads=connection([]),
            files=connection([{"path": "package.json"}]),
            commits={"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"state": "SUCCESS"}}}]},
        )
        | overrides
    )


def page(*prs, row=None, more=False, cursor=None, total=None, remaining=800):
    return {
        "repository": metadata(row) | {"pullRequests": connection(list(prs), more, cursor, total)},
        "rateLimit": {"remaining": remaining},
    }


def check(pr_node=None, result="SUCCESS", required=True):
    node = deepcopy(pr_node or pr())
    contexts = connection(
        [{"__typename": "CheckRun", "isRequired": required, "status": "COMPLETED", "conclusion": result}]
    )
    commit = node["commits"]["nodes"][0]["commit"]
    commit["statusCheckRollup"]["contexts"] = contexts
    commit["checkSuites"] = connection([{"status": "COMPLETED", "conclusion": "SUCCESS"}])
    return {"repository": metadata() | {"pullRequest": node}, "rateLimit": {"remaining": 700}}


def confirmed():
    return {
        "mergePullRequest": {
            "pullRequest": {
                "id": "PR_test_1",
                "number": 1,
                "state": "MERGED",
                "merged": True,
                "mergeCommit": {"oid": "d" * 40},
            }
        }
    }


class PublicSweep(unittest.TestCase):
    def run_sweep(self, replies, rows=None, env=None, cursor=0):
        client = Mock()
        inventory = [repo()] if rows is None else rows
        client.request_json.side_effect = [
            (inventory, {}),
            {"login": "edithatogo", "id": estate.OWNER_ID, "public_repos": len(inventory)},
        ]
        client.graphql.side_effect = replies
        options = {"GH_TOKEN": "fixture-only", "PR_OWNER": "edithatogo", "GITHUB_EVENT_NAME": "schedule"}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "summary.json"
            with (
                patch.dict(os.environ, options | (env or {}) | {"SWEEP_REPORT": str(out)}, clear=True),
                patch.object(estate, "GitHubAPIClient", return_value=client),
                patch.object(estate, "restore_cursor", return_value=cursor),
                redirect_stdout(io.StringIO()) as buf,
            ):
                code = estate.main()
            self.output = buf.getvalue()
            self.report = json.loads(out.read_text())
        self.reads = client.request_json.call_args_list
        self.queries = client.graphql.call_args_list
        self.mutations = [call for call in self.queries if call.args[0].lstrip().startswith("mutation")]
        return code

    def target(self):
        return {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "APPLY_MODE": "true",
            "PR_TARGET": TARGET,
            "PR_NUMBER": "1",
            "EXPECTED_HEAD": HEAD,
        }

    def test_only_public_owned_active_pr_enabled_originals(self):
        rows = [
            repo(),
            repo("upstream", 2, fork=True),
            repo("archive", 3, archived=True),
            repo("disabled", 4, disabled=True),
            repo("assets", 5, has_pull_requests=False),
        ]
        self.assertEqual(self.run_sweep([page(pr()), check()], rows), 0)
        self.assertIn("/users/edithatogo/repos?type=owner", self.reads[0].args[1])
        self.assertEqual(self.report["excluded"], 4)
        self.assertEqual(self.report["visited"], 1)
        self.assertTrue(self.report["complete"])
        self.assertFalse(self.mutations)
        for r in [
            repo("confidential", private=True),
            repo("confidential", visibility="private"),
            repo("confidential", has_pull_requests=None),
            repo("confidential", owner={"login": "other"}),
        ]:
            self.assertNotEqual(self.run_sweep([], [r]), 0)
            self.assertFalse(self.queries)
            self.assertNotIn("confidential", self.output + json.dumps(self.report))

    def test_private_and_bulk_apply_inputs_are_refused(self):
        for options in [
            {"INCLUDE_PRIVATE": "true"},
            {"APPLY_MODE": "true"},
            self.target() | {"PR_NUMBER": ""},
            self.target() | {"EXPECTED_HEAD": ""},
            self.target() | {"PR_TARGET": "other/consumer"},
            {"GH_TOKEN": ""},
        ]:
            with self.subTest(options=set(options)):
                self.assertNotEqual(self.run_sweep([], env=options), 0)
                self.assertFalse(self.mutations)
                self.assertFalse(self.report["complete"])

    def test_no_repo_setting_review_approval_thread_closure_or_rebase(self):
        bot = {"login": "renovate", "__typename": "Bot"}
        first = pr(author=bot, title="chore(deps): update dependency pytest to v9.1.3")
        second = pr(
            2,
            author={"login": "dependabot", "__typename": "Bot"},
            title="Bump pytest from 9.1.2 to 9.1.1",
            isDraft=True,
        )
        data = page(first, second, pr(3, mergeStateStatus="BEHIND"), pr(4, mergeStateStatus="BLOCKED"))
        data["repository"]["autoMergeAllowed"] = False
        self.assertEqual(self.run_sweep([data]), 0)
        self.assertEqual(self.report["duplicate_groups"], 1)
        self.assertEqual(self.report["merged"], 0)
        self.assertTrue(all(call.args[0] == "GET" for call in self.reads))
        self.assertFalse(self.mutations)
        self.assertEqual(self.report["prs_checked"], 4)

    def test_rate_limit_is_incomplete_and_resumes_at_first_unfinished_id(self):
        rows = [repo(), repo("next", 22), repo("later", 23)]
        error = GitHubAPIError("rate limit exceeded PRIVATE-DETAIL", status=429)
        self.assertNotEqual(self.run_sweep([page(), error], rows), 0)
        self.assertIn("rate_limit", self.output)
        self.assertNotIn("PRIVATE-DETAIL", self.output)
        self.assertEqual(len(self.queries), 2)
        self.assertEqual(
            (self.report["visited"], self.report["deferred"], self.report["next_id"]), (1, 2, 22)
        )
        self.assertFalse(self.report["complete"])
        self.assertEqual(
            self.run_sweep([page(row=rows[1]), page(row=rows[2]), page()], rows, cursor=22), 0
        )
        self.assertEqual([c.args[1]["name"] for c in self.queries], ["next", "later", "consumer"])
        self.assertEqual(self.report["next_id"], 0)

    def test_low_quota_and_failed_reads_do_not_claim_success(self):
        for bad in [page(remaining=5), GitHubAPIError("timeout", status=503), {}, page(pr(), total=2)]:
            with self.subTest(case=type(bad)):
                self.assertNotEqual(self.run_sweep([bad]), 0)
                self.assertFalse(self.report["complete"])
                self.assertFalse(self.mutations)

    def test_pagination_is_bounded_and_validated_before_eligibility(self):
        start = page(pr(), more=True, cursor="n", total=2)
        self.assertEqual(self.run_sweep([start, page(pr(2), total=2), check(), check(pr(2))]), 0)
        self.assertEqual(self.report["prs_checked"], 2)
        self.assertEqual(self.queries[1].args[1]["cursor"], "n")
        self.assertFalse(self.mutations)
        for bad in [
            page(pr(), total=2),
            start,
            page(pr(2), total=3),
            page(pr(2), row=repo(rid=987), total=2),
        ]:
            self.assertNotEqual(self.run_sweep([start, bad], env=self.target()), 0)
            self.assertFalse(self.mutations)

    def test_fail_closed_for_stale_tips_holds_and_ambiguous_authority(self):
        scenarios = [
            pr(isDraft=True),
            pr(isCrossRepository=True),
            pr(baseRefOid="d" * 40),
            pr(headRefOid="d" * 40),
            pr(mergeStateStatus="BEHIND"),
            pr(mergeStateStatus="BLOCKED"),
            pr(author={"login": "renovate", "__typename": "Bot"}),
            pr(reviewDecision="CHANGES_REQUESTED"),
            pr(labels=connection([])),
            pr(labels=connection([{"name": "automerge"}, {"name": "agent:hold"}])),
            pr(reviewThreads=connection([{"isResolved": False}])),
            pr(commits={"nodes": []}),
            pr(labels=connection([{"name": "automerge"}], True)),
            pr(autoMergeRequest={"enabledAt": "now"}),
        ]
        for row in scenarios:
            with self.subTest(fields=list(row)):
                self.assertNotEqual(self.run_sweep([page(row)], env=self.target()), 0)
                self.assertEqual(self.report["merged"], 0)
                self.assertFalse(self.mutations)

    def test_fresh_required_native_success_is_mandatory(self):
        failed_start = check()
        failed_start["repository"]["pullRequest"]["commits"]["nodes"][0]["commit"]["checkSuites"] = connection(
            [{"status": "COMPLETED", "conclusion": "STARTUP_FAILURE"}]
        )
        missing = check()
        missing["repository"]["pullRequest"]["commits"]["nodes"][0]["commit"]["statusCheckRollup"][
            "contexts"
        ] = connection([])
        for evidence in [
            check(required=False),
            check(result="FAILURE"),
            check(result="SKIPPED"),
            check(pr(headRefOid="f" * 40)),
            check(pr(isDraft=True)),
            missing,
            failed_start,
        ]:
            self.assertNotEqual(self.run_sweep([page(pr()), evidence], env=self.target()), 0)
            self.assertFalse(self.mutations)

    def test_one_confirmed_merge_only_and_no_mutation_retries(self):
        for response, rc in [(confirmed(), 0), ({}, 1), (GitHubAPIError("uncertain", status=502), 1)]:
            code = self.run_sweep([page(pr()), check(), response], env=self.target())
            self.assertEqual(bool(code), bool(rc))
            self.assertEqual(len(self.mutations), 1)
            call = self.mutations[0]
            self.assertEqual(call.args[0], guard.MERGE_CLEAN_PR_MUTATION)
            self.assertEqual(call.args[1], {"pullRequestId": "PR_test_1", "expectedHeadOid": HEAD})
            self.assertEqual(call.kwargs["max_retries"], 0)
            self.assertEqual(self.report["merged"], 1 - rc)
        self.assertNotEqual(
            self.run_sweep([page(pr())], env=self.target() | {"EXPECTED_HEAD": "c" * 40}), 0
        )
        self.assertFalse(self.mutations)

    def test_scope_limit_is_not_a_full_sweep(self):
        self.assertEqual(self.run_sweep([page()], [repo(), repo("next", 22)], {"REPO_LIMIT": "1"}), 0)
        self.assertEqual(self.report["deferred"], 1)
        self.assertFalse(self.report["estate_complete"])
        self.assertTrue(self.report["complete"])

    def test_malformed_repository_does_not_starve_the_next_one(self):
        rows = [repo(), repo("next", 22)]
        self.assertEqual(self.run_sweep([{}, page(row=rows[1])], rows), 1)
        self.assertEqual(self.report["failed_ids"], [21])
        self.assertEqual((self.report["visited"], self.report["deferred"]), (1, 0))
        self.assertFalse(self.report["estate_complete"])

    def test_schedule_hint_is_bound_to_previous_home_schedule_and_attempt(self):
        api = Mock()
        run = dict(
            event="schedule",
            head_branch="main",
            path=".github/workflows/" + estate.WORKFLOW,
            repository={"full_name": estate.HOME},
            head_repository={"full_name": estate.HOME},
            id=42,
            run_attempt=2,
        )
        for suffix, expected in (("42-1-22", 0), ("42-2-22", 22), ("43-2-22", 0), ("42-2-22x", 0)):
            api.request_json.side_effect = [
                {"workflow_runs": [run]},
                {"artifacts": [{"name": "public-pr-sweep-" + suffix}]},
            ]
            self.assertEqual(estate.restore_cursor(api), expected)
        api.request_json.side_effect = [{"workflow_runs": [dict(run, event="pull_request")]}]
        with self.assertRaises(estate.Hold):
            estate.restore_cursor(api)

    def test_dispatch_does_not_expose_private_manual_selectors(self):
        with tempfile.TemporaryDirectory() as path:
            event = Path(path) / "event.json"
            event.write_text(
                json.dumps({"inputs": {"repository": "edithatogo/confidential", "repo_limit": "0"}})
            )
            self.assertEqual(
                self.run_sweep(
                    [], env={"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_EVENT_PATH": str(event)}
                ),
                1,
            )
            self.assertNotIn("confidential", self.output)
            self.assertFalse(self.queries)
            event.write_text(
                json.dumps(
                    {"inputs": {"repository": TARGET, "pull_request": "1", "expected_head": HEAD}}
                )
            )
            self.assertEqual(
                self.run_sweep(
                    [page(pr()), check(), confirmed()],
                    env={
                        "GITHUB_EVENT_NAME": "workflow_dispatch",
                        "APPLY_MODE": "true",
                        "GITHUB_EVENT_PATH": str(event),
                    },
                ),
                0,
            )
            self.assertEqual(len(self.mutations), 1)

    def test_workflow_read_only_schedule_bound_apply_and_reporting(self):
        source = (SOURCE / ".github/workflows" / estate.WORKFLOW).read_text()
        for marker in (
            "ESTATE_PR_AUTOMERGE_MODE",
            "include_private",
            "rollout_callers",
            ": write",
            "inputs.repository",
        ):
            self.assertNotIn(marker, source)
        for marker in (
            "github.repository_id == '1318044577'",
            "github.event.repository.private == false",
            "github.ref == 'refs/heads/main'",
            "github.run_attempt == 1",
            "github.event_name == 'workflow_dispatch' && inputs.apply == true && secrets.GH_PAT || ''",
            "APPLY_MODE: ${{ github.event_name == 'workflow_dispatch' && inputs.apply == true }}",
            'export GH_TOKEN="$READ_TOKEN"',
            "always() && steps.sweep.outputs.next_id",
            "public-pr-sweep-${{ github.run_id }}-${{ github.run_attempt }}-${{ steps.sweep.outputs.next_id }}",
        ):
            self.assertIn(marker, source)

    def test_inventory_confirms_public_count_and_follows_short_pages(self):
        client = Mock()
        user = {"login": "edithatogo", "id": estate.OWNER_ID, "public_repos": 2}
        client.request_json.side_effect = [
            ([repo()], {"link": '<https://api.github.com/users/edithatogo/repos?page=2>; rel="next"'}),
            ([repo("next", 22)], {}),
            user,
        ]
        self.assertEqual(estate.inventory(client)[0], 2)
        self.assertIn("page=2", client.request_json.call_args_list[1].args[1])
        client.request_json.side_effect = [([repo()], {}), user]
        with self.assertRaisesRegex(estate.Hold, "inventory_count_mismatch"):
            estate.inventory(client)

    def test_deadline_stops_before_partial_page_refresh_or_mutation(self):
        for ticks, replies in (
            (4, [page(pr(), total=2, more=True, cursor="next")]),
            (4, [page(pr())]),
            (5, [page(pr()), check()]),
        ):
            with (
                self.subTest(reads=len(replies)),
                patch.object(estate.time, "monotonic", side_effect=[0] * ticks + [1501]),
            ):
                self.assertEqual(self.run_sweep(replies, env=self.target()), 1)
                self.assertEqual(self.report["error"], "time_budget")
                self.assertFalse(self.mutations)
                self.assertEqual(self.report["next_id"], 21)
