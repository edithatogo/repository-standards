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

    def test_private_and_invalid_apply_inputs_are_refused(self):
        for options in [
            {"INCLUDE_PRIVATE": "true"},
            {"GITHUB_EVENT_NAME": "push", "APPLY_MODE": "true"},
            {"APPLY_MODE": "true", "PR_TARGET": TARGET},
            self.target() | {"PR_NUMBER": ""},
            self.target() | {"EXPECTED_HEAD": ""},
            self.target() | {"PR_TARGET": "other/consumer"},
            {"APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "0"},
            {"APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "51"},
            {"APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "ten"},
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
        self.assertEqual(self.report["enabled_auto_merge"], 0)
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
            pr(
                mergeStateStatus="BLOCKED",
                commits={"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"state": "FAILURE"}}}]},
            ),
            pr(
                mergeStateStatus="BLOCKED",
                commits={"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"state": "ERROR"}}}]},
            ),
            pr(author={"login": "renovate", "__typename": "User"}),
            pr(author={"login": "unknown-bot", "__typename": "Bot"}),
            pr(reviewDecision="CHANGES_REQUESTED"),
            pr(labels=connection([{"name": "agent:hold"}])),
            pr(labels=connection([{"name": "hold"}])),
            pr(labels=connection([{"name": "do-not-merge"}])),
            pr(labels=connection([{"name": "blocked"}])),
            pr(reviewThreads=connection([{"isResolved": False}])),
            pr(commits={"nodes": []}),
            pr(labels=connection([], True)),
            pr(autoMergeRequest={"enabledAt": "now"}),
        ]
        for row in scenarios:
            with self.subTest(fields=list(row)):
                self.assertNotEqual(self.run_sweep([page(row)], env=self.target()), 0)
                self.assertEqual(self.report["merged"], 0)
                self.assertEqual(self.report["enabled_auto_merge"], 0)
                self.assertFalse(self.mutations)

    def test_manual_apply_handles_clean_merge_pending_automerge_duplicates_and_cap(self):
        clean_owner = pr(1, mergeStateStatus="CLEAN")
        checked_owner = pr(6, mergeStateStatus="BLOCKED")
        pending_renovate = pr(
            2,
            author={"login": "renovate", "__typename": "Bot"},
            labels=connection([]),
            mergeStateStatus="BLOCKED",
            commits={"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"state": "PENDING"}}}]},
        )
        failing_renovate = pr(
            3,
            author={"login": "renovate", "__typename": "Bot"},
            labels=connection([]),
            mergeStateStatus="BLOCKED",
            commits={"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"state": "FAILURE"}}}]},
        )
        dup_a = pr(
            4,
            author={"login": "renovate", "__typename": "Bot"},
            title="chore(deps): update dependency pytest to v9.1.3",
            labels=connection([]),
            mergeStateStatus="CLEAN",
        )
        dup_b = pr(
            5,
            author={"login": "dependabot", "__typename": "Bot"},
            title="Bump pytest from 9.1.2 to 9.1.3",
            labels=connection([]),
            mergeStateStatus="CLEAN",
        )
        enabled_reply = {
            "enablePullRequestAutoMerge": {
                "pullRequest": {
                    "id": "PR_test_6",
                    "number": 6,
                    "autoMergeRequest": {"enabledAt": "2026-12-26T00:00:00Z", "mergeMethod": "SQUASH"},
                }
            }
        }
        code = self.run_sweep(
            [
                page(clean_owner, pending_renovate, failing_renovate, dup_a, dup_b, checked_owner),
                check(clean_owner),
                confirmed(),
                check(checked_owner),
                enabled_reply,
            ],
            env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "5"},
        )
        self.assertEqual(code, 0, self.output)
        self.assertTrue(self.report["complete"])
        self.assertEqual(self.report["duplicate_groups"], 1)
        self.assertEqual(self.report["merged"], 1)
        self.assertEqual(self.report["enabled_auto_merge"], 1)
        self.assertFalse(self.report["action_cap_reached"])
        self.assertEqual(len(self.mutations), 2)
        self.assertEqual(self.mutations[0].args[0], guard.MERGE_CLEAN_PR_MUTATION)
        self.assertEqual(self.mutations[0].args[1], {"pullRequestId": "PR_test_1", "expectedHeadOid": HEAD})
        self.assertEqual(self.mutations[0].kwargs["max_retries"], 0)
        self.assertEqual(self.mutations[1].args[0], guard.ENABLE_AUTOMERGE_MUTATION)
        self.assertEqual(self.mutations[1].args[1], {"pullRequestId": "PR_test_6", "expectedHeadOid": HEAD})
        self.assertEqual(self.mutations[1].kwargs["max_retries"], 0)

        # Verify MAX_ACTIONS_PER_RUN stops before a second mutation and keeps repo as resume cursor.
        rows = [repo(), repo("second", 22)]
        capped = self.run_sweep(
            [
                page(clean_owner, checked_owner, row=rows[0]),
                check(clean_owner),
                confirmed(),
                check(checked_owner),
            ],
            rows=rows,
            env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "1"},
        )
        self.assertEqual(capped, 0, self.output)
        self.assertEqual(self.report["merged"], 1)
        self.assertEqual(self.report["enabled_auto_merge"], 0)
        self.assertEqual(len(self.report["eligible"]), 1)
        self.assertTrue(self.report["action_cap_reached"])
        self.assertEqual(self.report["next_id"], 21)
        self.assertFalse(self.report["estate_complete"])
        self.assertEqual(len(self.mutations), 1)

        # Ambiguous mutation failure must stop the sweep before visiting the next repository.
        ambig = self.run_sweep(
            [
                page(clean_owner, row=rows[0]),
                check(clean_owner),
                GitHubAPIError("uncertain", status=502),
                page(row=rows[1]),
            ],
            rows=rows,
            env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "5"},
        )
        self.assertEqual(ambig, 1)
        self.assertEqual(self.report["error"], "mutation_outcome_unknown")
        self.assertEqual(self.report["next_id"], 21)
        self.assertEqual(self.report["visited"], 0)
        self.assertEqual(len(self.mutations), 1)

    def test_manual_apply_requires_an_explicit_owner_opt_in(self):
        # No other controller gets to select a dependency owner's update type.
        for state in ("CLEAN", "BLOCKED"):
            for fields in (
                {"labels": connection([])},
                {"author": {"login": "renovate", "__typename": "Bot"}},
                {"author": {"login": "dependabot", "__typename": "Bot"}},
                {"author": {"login": "edithatogo", "__typename": "Bot"}},
            ):
                with self.subTest(state=state, fields=fields):
                    row = pr(mergeStateStatus=state, **fields)
                    self.assertEqual(self.run_sweep(
                        [page(row), check(row), confirmed()], env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true"}
                    ), 0)
                    self.assertFalse(self.mutations)
                    self.assertFalse(self.report["eligible"])
                    self.assertEqual(len(self.queries), 1)

    def test_blocked_enrollment_also_requires_success_at_discovery_and_refresh(self):
        row = pr(mergeStateStatus="BLOCKED")
        for state in (None, "EXPECTED", "PENDING", "FAILURE"):
            with self.subTest(state=state):
                change = deepcopy(row)
                commit = change["commits"]["nodes"][0]["commit"]
                commit["statusCheckRollup"] = None if state is None else {"state": state}
                self.assertEqual(self.run_sweep([page(change), check(row), {}], env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true"}), 0)
                self.assertFalse(self.mutations)
                self.assertEqual(len(self.queries), 1)
        failed_start = check(row)
        commit = failed_start["repository"]["pullRequest"]["commits"]["nodes"][0]["commit"]
        commit["checkSuites"]["nodes"][0]["conclusion"] = "FAILURE"
        pending = check(row)
        pending["repository"]["pullRequest"]["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["state"] = "PENDING"
        removed = check(row)
        removed["repository"]["pullRequest"]["labels"] = connection([])
        for i, evidence in enumerate((
            failed_start, check(row, required=False), check(row, result="SKIPPED"),
            check(row, result="IN_PROGRESS"), pending, removed,
        )):
            with self.subTest(case=i):
                self.assertEqual(self.run_sweep([page(row), evidence, {}], env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true"}), 0)
                self.assertEqual(len(self.queries), 2)
                self.assertFalse(self.mutations)
                self.assertFalse(self.report["eligible"])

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

    def test_malformed_write_confirmation_cannot_escape_the_cap(self):
        rows = [repo(), repo("next", 22)]
        for state, field, incomplete in (
            ("CLEAN", "mergePullRequest", {"merged": True, "state": "MERGED", "mergeCommit": None}),
            ("BLOCKED", "enablePullRequestAutoMerge", {"autoMergeRequest": None}),
        ):
            selected = pr(mergeStateStatus=state)
            second = check()
            second["repository"].update(metadata(rows[1]))
            invalid_pr = {"id": selected["id"], "number": 1, **incomplete}
            for payload in (
                {}, {field: None}, {field: {"pullRequest": None}},
                {field: {"pullRequest": invalid_pr}},
            ):
                with self.subTest(state=state, payload=payload):
                    status = self.run_sweep(
                        [page(selected), check(selected), payload, page(pr(), row=rows[1]), second, confirmed()],
                        rows=rows, env={"GITHUB_EVENT_NAME": "workflow_dispatch", "APPLY_MODE": "true", "MAX_ACTIONS_PER_RUN": "1"},
                    )
                    self.assertEqual(status, 1)
                    self.assertFalse(self.report["complete"])
                    self.assertFalse(self.report["estate_complete"])
                    self.assertEqual(self.report["visited"], 0)
                    self.assertEqual(self.report["next_id"], rows[0]["id"])
                    self.assertIn(self.report["error"], (
                        "mutation_outcome_unknown", "merge_unconfirmed", "enable_automerge_unconfirmed"
                    ))
                    self.assertEqual(len(self.mutations), 1)
                    self.assertEqual(self.mutations[0].kwargs["max_retries"], 0)
                    self.assertEqual(len(self.queries), 3)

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

    def previous_schedules(self, *receipts):
        api = Mock()
        runs, pages = [], []
        for rid, (result, hint) in enumerate(receipts, 1):
            runs.append(
                dict(
                    event="schedule",
                    head_branch="main",
                    path=".github/workflows/" + estate.WORKFLOW,
                    repository={"full_name": estate.HOME},
                    head_repository={"full_name": estate.HOME},
                    id=rid,
                    run_attempt=2,
                    conclusion=result,
                )
            )
            if isinstance(hint, list):
                items = hint
            else:
                items = [] if hint is None else [{"name": f"public-pr-sweep-{rid}-2-{hint}"}]
            pages.append({"artifacts": items})
        api.request_json.side_effect = [{"workflow_runs": runs}, *pages]
        return api

    def test_failed_discovery_does_not_erase_an_earlier_resume_position(self):
        api = self.previous_schedules(("failure", 0), ("failure", 0), ("failure", 22))
        self.assertEqual(estate.restore_cursor(api), 22)
        self.assertEqual(api.request_json.call_count, 4)
        self.assertIn("per_page=6", api.request_json.call_args_list[0].args[1])
        self.assertTrue(all(c.args[0] == "GET" for c in api.request_json.call_args_list))

    def test_reset_missing_or_unrecognised_hints_do_not_revive_older_positions(self):
        for stop in (("success", 0), ("failure", None), ("failure", "malformed")):
            with self.subTest(stop=stop):
                api = self.previous_schedules(("failure", 0), stop, ("failure", 22))
                self.assertEqual(estate.restore_cursor(api), 0)
                self.assertEqual(api.request_json.call_count, 3)

    def test_resume_lookback_is_bounded_and_prefers_the_latest_real_position(self):
        api = self.previous_schedules(*([("failure", 0)] * 6), ("failure", 99))
        self.assertEqual(estate.restore_cursor(api), 0)
        self.assertLessEqual(api.request_json.call_count, 7)
        api = self.previous_schedules(("failure", 0), ("failure", 23), ("failure", 22))
        self.assertEqual(estate.restore_cursor(api), 23)
        self.assertEqual(api.request_json.call_count, 3)

    def test_expired_or_ambiguous_positions_are_discarded(self):
        stale = {"name": "public-pr-sweep-2-2-21", "expired": True}
        other_attempt = {"name": "public-pr-sweep-2-1-23"}
        older = {"name": "public-pr-sweep-2-2-22"}
        for invalid in ([stale], [other_attempt], [older, {"name": "public-pr-sweep-2-2-23"}]):
            with self.subTest(artifacts=invalid):
                api = self.previous_schedules(("failure", 0), ("failure", invalid), ("failure", 24))
                self.assertEqual(estate.restore_cursor(api), 0)
                self.assertEqual(api.request_json.call_count, 3)

    def test_quota_failure_before_inspection_reports_the_stage_without_a_false_visit(self):
        for stage in ("inventory", "cursor"):
            client = Mock()
            failure = GitHubAPIError("rate limit exceeded DETAIL-OMITTED", status=403)
            replies = []
            if stage == "cursor":
                replies.extend(
                    [
                        ([repo()], {}),
                        {"login": "edithatogo", "id": estate.OWNER_ID, "public_repos": 1},
                    ]
                )
            client.request_json.side_effect = [*replies, failure]
            with (
                self.subTest(stage=stage),
                patch.dict(os.environ, {"GH_TOKEN": "fixture", "GITHUB_EVENT_NAME": "schedule"}, clear=True),
                patch.object(estate, "GitHubAPIClient", return_value=client),
                redirect_stdout(io.StringIO()) as buf,
            ):
                self.assertEqual(estate.main(), 1)
                self.assertNotIn("DETAIL-OMITTED", buf.getvalue())
                report = json.loads(buf.getvalue())
                self.assertEqual(report["stage"], stage)
                self.assertEqual((report["error"], report["http_status"]), ("rate_limit", 403))
                self.assertFalse(report["complete"] or report["estate_complete"] or report["apply"])
                self.assertEqual((report["visited"], report["prs_checked"], report["next_id"]), (0, 0, 0))
                client.graphql.assert_not_called()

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

    def test_scheduled_apply_only_on_first_attempt_for_verified_opt_ins(self):
        env = {"GITHUB_EVENT_NAME": "schedule", "GITHUB_RUN_ATTEMPT": "1", "APPLY_MODE": "true"}
        self.assertEqual(self.run_sweep([page(pr()), check(), confirmed()], env=env), 0)
        self.assertEqual(self.report["merged"], 1)
        self.assertEqual(len(self.mutations), 1)
        for change in ({"GITHUB_RUN_ATTEMPT": "2"}, {"GITHUB_RUN_ATTEMPT": ""},
                       {"PR_TARGET": TARGET}, {"REPO_LIMIT": "1"}):
            with self.subTest(change=change):
                self.assertNotEqual(self.run_sweep([], env=env | change), 0)
                self.assertFalse(self.queries or self.mutations)
        for row in (pr(labels=connection([])), pr(isDraft=True),
                    pr(author={"login": "renovate", "__typename": "Bot"})):
            self.assertEqual(self.run_sweep([page(row)], env=env), 0)
            self.assertFalse(self.mutations)
        for record in (check(result="FAILURE"), check(required=False), check(pr(labels=connection([])))):
            self.assertEqual(self.run_sweep([page(pr()), record], env=env), 0)
            self.assertFalse(self.mutations)

    def test_workflow_commissioned_schedule_and_manual_apply_reporting(self):
        source = (SOURCE / ".github/workflows" / estate.WORKFLOW).read_text()
        apply = ("(github.event_name == 'schedule' && vars.ESTATE_PR_AUTOMERGE_MODE == 'apply') || "
                 "(github.event_name == 'workflow_dispatch' && inputs.apply == true)")
        self.assertIn("APPLY_MODE: ${{ " + apply + " }}", source)
        self.assertIn("GH_TOKEN: ${{ (" + apply + ") && secrets.GH_PAT || '' }}", source)
        for marker in (
            "include_private",
            "rollout_callers",
            "inputs.repository",
        ):
            self.assertNotIn(marker, source)
        for marker in (
            "actions: read",
            "contents: write",
            "pull-requests: write",
            "checks: read",
            "statuses: read",
            "github.repository_id == '1318044577'",
            "github.event.repository.private == false",
            "github.ref == 'refs/heads/main'",
            "github.event.repository.default_branch == 'main'",
            "github.run_attempt == 1",
            "github.event.repository.visibility == 'public'",
            "github.event_name == 'schedule' && vars.ESTATE_PR_AUTOMERGE_MODE != 'apply'",
            "MAX_ACTIONS_PER_RUN: '10'",
            "secrets.GH_PAT || ''",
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

    def test_split_read_failure_keeps_the_inventory_stage_and_stops(self):
        reader, writer = Mock(), Mock()
        reader.request_json.side_effect = GitHubAPIError("rate limit exceeded", status=403)
        env = self.target() | {"GH_TOKEN": "fixture-write", "READ_TOKEN": "fixture-read"}
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(estate, "GitHubAPIClient", side_effect=lambda token, **_: {
                "fixture-read": reader, "fixture-write": writer,
            }[token]),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(estate.main(), 1)
        report = json.loads(output.getvalue())
        self.assertEqual((report["stage"], report["error"], report["visited"]), ("inventory", "rate_limit", 0))
        self.assertFalse(report["complete"])
        reader.request_json.assert_called_once()
        reader.graphql.assert_not_called()
        self.assertFalse(writer.method_calls)

    def test_split_clients_share_the_same_time_budget(self):
        reader, writer = Mock(), Mock()
        reader.request_json.side_effect = [
            ([repo()], {}),
            {"login": "edithatogo", "id": estate.OWNER_ID, "public_repos": 1},
        ]
        reader.graphql.side_effect = [page(pr()), check()]
        env = self.target() | {"GH_TOKEN": "fixture-write", "READ_TOKEN": "fixture-read"}
        # A new budget for the writer would last until 1600. The original
        # budget expires at 1500, immediately after the second read.
        start = iter([0])

        def clock():
            return 1501 if reader.graphql.call_count >= 2 else next(start, 100)

        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(estate, "GitHubAPIClient", side_effect=lambda token, **_: {
                "fixture-read": reader, "fixture-write": writer,
            }[token]),
            patch.object(estate.time, "monotonic", side_effect=clock),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(estate.main(), 1)
        report = json.loads(output.getvalue())
        self.assertFalse(report["complete"])
        self.assertEqual(reader.graphql.call_count, 2)
        self.assertFalse(writer.method_calls)
        self.assertEqual(report["error"], "time_budget")
        self.assertEqual((report["merged"], report["enabled_auto_merge"]), (0, 0))

    def test_apply_uses_read_token_for_reads_and_gh_token_only_for_mutations(self):
        def make_clients(read_replies, write_replies=()):
            read_client = Mock()
            write_client = Mock()
            inventory = [repo()]
            read_client.request_json.side_effect = [
                (inventory, {}),
                {"login": "edithatogo", "id": estate.OWNER_ID, "public_repos": len(inventory)},
            ]
            read_client.graphql.side_effect = read_replies
            write_client.graphql.side_effect = list(write_replies)

            def factory(token, **_kwargs):
                if token == "fixture-read":
                    return read_client
                if token == "fixture-write":
                    return write_client
                raise AssertionError(f"unexpected token {token!r}")

            return read_client, write_client, factory

        # 1. Zero eligible PRs: write_client is never called at all
        read_client, write_client, factory = make_clients([page()])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "summary.json"
            with (
                patch.dict(
                    os.environ,
                    {
                        "GH_TOKEN": "fixture-write",
                        "READ_TOKEN": "fixture-read",
                        "PR_OWNER": "edithatogo",
                        "GITHUB_EVENT_NAME": "workflow_dispatch",
                        "APPLY_MODE": "true",
                        "SWEEP_REPORT": str(out),
                    },
                    clear=True,
                ),
                patch.object(estate, "GitHubAPIClient", side_effect=factory),
                redirect_stdout(io.StringIO()),
            ):
                rc = estate.main()
            report = json.loads(out.read_text())
        self.assertEqual(rc, 0)
        self.assertTrue(report["complete"])
        self.assertEqual(read_client.request_json.call_count, 2)
        self.assertEqual(read_client.graphql.call_count, 1)
        write_client.request_json.assert_not_called()
        write_client.graphql.assert_not_called()

        # 2. Eligible CLEAN PR: read_client performs inventory+PUBLIC_PRS+REFRESH,
        # write_client performs only MERGE_CLEAN_PR_MUTATION with max_retries=0
        read_client, write_client, factory = make_clients([page(pr()), check()], [confirmed()])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "summary.json"
            with (
                patch.dict(
                    os.environ,
                    {
                        "GH_TOKEN": "fixture-write",
                        "READ_TOKEN": "fixture-read",
                        "PR_OWNER": "edithatogo",
                        "GITHUB_EVENT_NAME": "workflow_dispatch",
                        "APPLY_MODE": "true",
                        "SWEEP_REPORT": str(out),
                    },
                    clear=True,
                ),
                patch.object(estate, "GitHubAPIClient", side_effect=factory),
                redirect_stdout(io.StringIO()),
            ):
                rc = estate.main()
            report = json.loads(out.read_text())
        self.assertEqual(rc, 0)
        self.assertEqual(report["merged"], 1)
        self.assertEqual(read_client.request_json.call_count, 2)
        self.assertEqual(read_client.graphql.call_count, 2)
        write_client.request_json.assert_not_called()
        self.assertEqual(write_client.graphql.call_count, 1)
        mut_call = write_client.graphql.call_args
        self.assertEqual(mut_call.args[0], guard.MERGE_CLEAN_PR_MUTATION)
        self.assertEqual(mut_call.kwargs["max_retries"], 0)

        # 3. Missing GH_TOKEN still fails closed even when READ_TOKEN is present
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "summary.json"
            with (
                patch.dict(
                    os.environ,
                    {
                        "GH_TOKEN": "",
                        "READ_TOKEN": "fixture-read",
                        "PR_OWNER": "edithatogo",
                        "GITHUB_EVENT_NAME": "workflow_dispatch",
                        "APPLY_MODE": "true",
                        "SWEEP_REPORT": str(out),
                    },
                    clear=True,
                ),
                patch.object(estate, "GitHubAPIClient", side_effect=factory),
                redirect_stdout(io.StringIO()),
            ):
                rc = estate.main()
            report = json.loads(out.read_text())
        self.assertEqual(rc, 1)
        self.assertEqual(report["error"], "missing_token")

    def test_blocked_automerge_and_write_api_failures_and_shared_deadline(self):
        def make_clients(rows, read_replies, write_effect):
            read_client = Mock()
            write_client = Mock()
            read_client.request_json.side_effect = [
                (rows, {}),
                {"login": "edithatogo", "id": estate.OWNER_ID, "public_repos": len(rows)},
            ]
            read_client.graphql.side_effect = read_replies
            write_client.graphql.side_effect = write_effect

            def factory(token, **_kwargs):
                if token == "fixture-read":
                    return read_client
                if token == "fixture-write":
                    return write_client
                raise AssertionError(f"unexpected token {token!r}")

            return read_client, write_client, factory

        def run_main(factory):
            with tempfile.TemporaryDirectory() as d:
                out = Path(d) / "summary.json"
                with (
                    patch.dict(
                        os.environ,
                        {
                            "GH_TOKEN": "fixture-write",
                            "READ_TOKEN": "fixture-read",
                            "PR_OWNER": "edithatogo",
                            "GITHUB_EVENT_NAME": "workflow_dispatch",
                            "APPLY_MODE": "true",
                            "SWEEP_REPORT": str(out),
                        },
                        clear=True,
                    ),
                    patch.object(estate, "GitHubAPIClient", side_effect=factory),
                    patch.object(estate, "restore_cursor", return_value=0),
                    redirect_stdout(io.StringIO()),
                ):
                    rc = estate.main()
                return rc, json.loads(out.read_text())

        # A pending rollup must stop at discovery, even for an opted-in owner.
        pending = pr(
            mergeStateStatus="BLOCKED",
            commits={"nodes": [{"commit": {"oid": HEAD, "statusCheckRollup": {"state": "PENDING"}}}]},
        )
        read_c, write_c, factory = make_clients([repo()], [page(pending)], [])
        rc, report = run_main(factory)
        self.assertEqual(rc, 0)
        self.assertTrue(report["complete"])
        self.assertEqual(report["enabled_auto_merge"], 0)
        self.assertEqual(report["merged"], 0)
        self.assertEqual(read_c.graphql.call_count, 1)
        write_c.request_json.assert_not_called()
        write_c.graphql.assert_not_called()

        # Successful checks at discovery and refresh allow one enrollment.
        blocked_pr = pr(mergeStateStatus="BLOCKED")
        enabled_reply = {
            "enablePullRequestAutoMerge": {
                "pullRequest": {
                    "id": "PR_test_1",
                    "number": 1,
                    "autoMergeRequest": {"mergeMethod": guard.MERGE_METHOD},
                }
            }
        }
        read_c, write_c, factory = make_clients(
            [repo()], [page(blocked_pr), check(blocked_pr)], [enabled_reply]
        )
        rc, report = run_main(factory)
        self.assertEqual(rc, 0)
        self.assertEqual(report["enabled_auto_merge"], 1)
        self.assertEqual(report["merged"], 0)
        self.assertEqual(read_c.graphql.call_count, 2)
        write_c.request_json.assert_not_called()
        self.assertEqual(write_c.graphql.call_count, 1)
        self.assertEqual(write_c.graphql.call_args.args[0], guard.ENABLE_AUTOMERGE_MUTATION)
        self.assertEqual(write_c.graphql.call_args.kwargs["max_retries"], 0)

        # 2. write_client rate-limit error stops sweep immediately, preserves next_id, skips repo 2
        two_repos = [repo("consumer", 21), repo("second", 22)]
        for status, expected_err in ((403, "rate_limit"), (429, "rate_limit"), (500, "mutation_outcome_unknown")):
            with self.subTest(status=status):
                msg = "API rate limit exceeded" if status in (403, 429) else "Internal Server Error"
                read_c, write_c, factory = make_clients(
                    two_repos,
                    [page(pr(), row=two_repos[0]), check(), page(row=two_repos[1])],
                    [GitHubAPIError(msg, status=status)],
                )
                rc, report = run_main(factory)
                self.assertEqual(rc, 1)
                self.assertFalse(report["complete"])
                self.assertEqual(report["error"], expected_err)
                self.assertEqual(report["next_id"], 21)
                self.assertEqual(read_c.graphql.call_count, 2)
                self.assertEqual(write_c.graphql.call_count, 1)
                self.assertEqual(write_c.graphql.call_args.args[0], guard.MERGE_CLEAN_PR_MUTATION)
                self.assertEqual(write_c.graphql.call_args.kwargs["max_retries"], 0)

        # 3. Shared TimedAPI deadline blocks write_client mutation if expired after REFRESH
        read_c, write_c, factory = make_clients([repo()], [page(pr()), check()], [confirmed()])
        with patch.object(estate.time, "monotonic", side_effect=[0, 0, 0, 0, 0, 1501]):
            rc, report = run_main(factory)
        self.assertEqual(rc, 1)
        self.assertEqual(report["error"], "time_budget")
        self.assertEqual(read_c.graphql.call_count, 2)
        self.assertEqual(report["next_id"], 21)
        write_c.graphql.assert_not_called()
