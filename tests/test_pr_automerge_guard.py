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


def branch(name, oid):
    return {"name": name, "prefix": "refs/heads/", "target": {"oid": oid}}


def make_pr(**overrides) -> dict:
    pr = {
        "id": "PR_kwDOExample1",
        "number": 42,
        "state": "OPEN",
        "isDraft": False,
        "isCrossRepository": False,
        "baseRefName": "main",
        "baseRefOid": "c" * 40,
        "headRefName": "topic",
        "headRefOid": "a" * 40,
        "mergeStateStatus": "BLOCKED",
        "mergeable": "MERGEABLE",
        "reviewDecision": None,
        "author": {"login": OWNER, "__typename": "User"},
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
    for ref in ("baseRef", "headRef"):
        pr.setdefault(ref, branch(pr[ref + "Name"], pr[ref + "Oid"]))
    return pr


def make_repo_payload(prs: list[dict] | None = None, **overrides) -> dict:
    repo = {
        "nameWithOwner": REPO,
        "isPrivate": False,
        "visibility": "PUBLIC",
        "isFork": False,
        "isDisabled": False,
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
    def test_only_exact_independently_verified_clean_upgrade(self):
        from dataclasses import replace

        pr = make_pr(author={"login": "illustration", "__typename": "Bot", "id": "BOT1"},
                     headRefName="automation/f03-maintenance/" + "b"*64,
                     baseRefOid="c"*40, mergeStateStatus="CLEAN")
        proof = guard.VerifiedAppOperation(REPO, 33, "BOT1", pr["id"], 42, "c"*40, "a"*40,
                                           "b"*64, "upgrade", "a"*40, "a"*40)
        def result(pr, proof):
            return guard.evaluate_pull_request(pr, expected_owner=OWNER, app_operation=proof)[0]["eligible"]
        self.assertFalse(result(pr, None))
        self.assertTrue(result(pr, proof))
        for key, val in [("headRefOid", "d"*40), ("baseRefOid", "d"*40), ("mergeStateStatus", "BLOCKED"),
                         ("headRefName", "other"), ("isDraft", True), ("id", "other"),
                         ("author", {"login": "illustration", "__typename": "Bot", "id": "BOT2"})]:
            self.assertFalse(result({**pr, key: val}, proof))
        for key, val in [("checked_head", "f"*40), ("reviewed_head", "f"*40),
                         ("installation_id", 0), ("change_class", "repair")]:
            self.assertFalse(result(pr, replace(proof, **{key: val})))

    def test_pending_solo_maintainer_pr_is_eligible_for_auto_merge(self) -> None:
        decision, node_id = guard.evaluate_pull_request(
            make_pr(mergeStateStatus="BLOCKED"), expected_owner=OWNER
        )
        self.assertTrue(decision["eligible"])
        self.assertEqual(decision["action"], "would_enable_auto_merge")
        self.assertEqual(decision["merge_state_status"], "BLOCKED")
        self.assertEqual(decision["reasons"], [])
        self.assertEqual(decision["unresolved_review_threads"], 0)
        self.assertEqual(node_id, "PR_kwDOExample1")

    def test_clean_solo_maintainer_pr_plans_protected_clean_merge(self) -> None:
        decision, node_id = guard.evaluate_pull_request(
            make_pr(mergeStateStatus="CLEAN"), expected_owner=OWNER
        )
        self.assertTrue(decision["eligible"])
        self.assertEqual(decision["action"], "would_merge_clean")
        self.assertEqual(decision["merge_state_status"], "CLEAN")
        self.assertEqual(decision["reasons"], [])
        self.assertEqual(node_id, "PR_kwDOExample1")

    def test_pr_with_zero_review_threads_is_eligible(self) -> None:
        pr = make_pr(
            reviewThreads={"pageInfo": {"hasNextPage": False}, "nodes": []}
        )
        decision, node_id = guard.evaluate_pull_request(pr, expected_owner=OWNER)
        self.assertTrue(decision["eligible"])
        self.assertEqual(decision["unresolved_review_threads"], 0)
        self.assertEqual(node_id, "PR_kwDOExample1")

    def test_review_and_mergeability_are_observed_even_for_blocked_prs(self) -> None:
        for key, bad_values in (
            ("mergeable", ("UNKNOWN", "CONFLICTING", None)),
            ("reviewDecision", ("CHANGES_REQUESTED", "REVIEW_REQUIRED", "UNKNOWN")),
        ):
            for value in (*bad_values, "omitted"):
                with self.subTest(key=key, value=value):
                    pr = make_pr(mergeStateStatus="BLOCKED")
                    if value == "omitted":
                        del pr[key]
                    else:
                        pr[key] = value
                    decision, node = guard.evaluate_pull_request(pr, expected_owner=OWNER)
                    self.assertFalse(decision["eligible"])
                    self.assertIsNone(node)
            for query in (guard.OPEN_PRS_QUERY, guard.SINGLE_PR_QUERY):
                self.assertIn(key, query)
        self.assertTrue(guard.evaluate_pull_request(
            make_pr(reviewDecision="APPROVED"), expected_owner=OWNER
        )[0]["eligible"])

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
            ("missing_owner_type", {"author": {"login": OWNER}}, "author_not_owner"),
            ("bot_named_owner", {"author": {"login": OWNER, "__typename": "Bot"}}, "author_not_owner"),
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
            ("invalid_head_sha", {"headRefOid": "not-a-sha"}, "invalid_head_sha"),
            ("missing_head_sha", {"headRefOid": None}, "invalid_head_sha"),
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

    def test_live_branch_tips_required_even_if_snapshot_says_clean(self):
        # Isolated enforcement canary PR #2: PR base snapshot survived a base advance.
        old = "7896621626be648aa2000527f577863442f5113d"
        new = "0eadfe18c2dce449ce80d98096fed122cd5a69d3"
        name = "qualify-20261219"
        pr = make_pr(baseRefName=name, baseRefOid=old, mergeStateStatus="CLEAN",
                     headRefOid="336d4b98526a13fec606c074d2f411967de5d711")

        def eligible(**changes):
            return guard.evaluate_pull_request(
                {**pr, **changes}, expected_owner=OWNER, base_branch=name
            )[0]["eligible"]

        self.assertTrue(eligible())
        self.assertFalse(eligible(baseRef=branch(name, new)))
        for ref in ("baseRef", "headRef"):
            good = pr[ref]
            for bad in (None, [], {}, dict(good, target=None), dict(good, target={}),
                        dict(good, prefix="refs/tags/"), dict(good, name="other"),
                        dict(good, target={"oid": new})):
                with self.subTest(ref=ref, bad=bad):
                    self.assertFalse(eligible(**{ref: bad}))
        for state in ("BEHIND", "UNKNOWN", "DIRTY", "UNSTABLE", "unexpected", None):
            self.assertFalse(eligible(mergeStateStatus=state))

    def test_missing_automerge_request_key_fails_closed(self) -> None:
        pr = make_pr()
        del pr["autoMergeRequest"]
        decision, node_id = guard.evaluate_pull_request(pr, expected_owner=OWNER)
        self.assertFalse(decision["eligible"])
        self.assertIn("automerge_state_unknown", decision["reasons"])
        self.assertIsNone(node_id)

    def test_repo_settings_require_strict_booleans_and_identity(self) -> None:
        base = make_repo_payload()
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


def single(pr, **settings):
    return {"repository": make_repo_payload(pullRequest=pr, **settings)}


def passing_checks(pr):
    checks = {"state": "SUCCESS", "contexts": {
        "pageInfo": {"hasNextPage": False}, "totalCount": 1,
        "nodes": [{"__typename": "StatusContext", "isRequired": True, "state": "SUCCESS"}],
    }}
    return {"node": {
        "id": pr["id"], "headRefOid": pr["headRefOid"],
        "commits": {"nodes": [{"commit": {
            "oid": pr["headRefOid"], "statusCheckRollup": checks,
            "checkSuites": {"pageInfo": {"hasNextPage": False}, "totalCount": 1,
                            "nodes": [{"status": "COMPLETED", "conclusion": "SUCCESS"}]},
        }}]},
    }}


class AutoMergeExecutionTests(unittest.TestCase):
    def test_apply_refreshes_bindings_and_gates_before_mutating(self):
        for state in ("CLEAN", "BLOCKED"):
            pr = make_pr(mergeStateStatus=state)
            for fresh in (
                single(dict(pr, baseRef=branch("main", "d" * 40))),
                single(make_pr(mergeStateStatus=state, baseRefOid="d" * 40)),
                single(make_pr(mergeStateStatus=state, headRefOid="d" * 40)),
                single(make_pr(mergeStateStatus=state, headRefName="other")),
                single(dict(pr, id="other")),
                single(dict(pr, isDraft=True)), single(dict(pr, labels=None)),
                single(dict(pr, mergeStateStatus="BEHIND")), single(pr, squashMergeAllowed=False),
            ):
                with self.subTest(state=state, fresh=fresh):
                    def respond(query, variables):
                        if query == guard.OPEN_PRS_QUERY:
                            return {"repository": make_repo_payload([pr])}
                        self.assertEqual(query, guard.SINGLE_PR_QUERY)
                        self.assertEqual(variables["number"], 42)
                        return fresh

                    client = FakeGraphQLClient(respond, allow_mutations=True)
                    receipt = guard.run_guard(repo=REPO, apply=True, client=client)
                    self.assertEqual(len(client.calls), 2)
                    self.assertEqual(receipt["summary"]["skipped"], 1)
                    self.assertEqual(receipt["summary"]["eligible"], 0)

    def test_wrong_pr_on_refresh_and_truncated_listing_never_apply(self):
        for truncated in (True, False):
            def respond(query, variables):
                if query == guard.OPEN_PRS_QUERY:
                    data = make_repo_payload([make_pr()])
                    data["pullRequests"]["pageInfo"]["hasNextPage"] = truncated
                    return {"repository": data}
                self.assertEqual(query, guard.SINGLE_PR_QUERY)
                return single(make_pr(number=52))

            client = FakeGraphQLClient(respond, allow_mutations=True)
            receipt = guard.run_guard(repo=REPO, apply=True, client=client)
            self.assertEqual(len(client.calls), 1 if truncated else 2)
            reason = "incomplete_pr_listing" if truncated else "pr_42_refresh_pull_request_mismatch"
            self.assertEqual(receipt["errors"], [reason])
            self.assertEqual(receipt["summary"]["eligible"], 0)

    def test_clean_fallback_needs_a_fresh_eligible_clean_snapshot(self):
        pr = make_pr()
        for latest in (pr, make_pr(mergeStateStatus="CLEAN", headRefOid="e" * 40),
                       make_pr(mergeStateStatus="CLEAN", baseRef=branch("main", "d" * 40)),
                       make_pr(mergeStateStatus="CLEAN", reviewThreads=None)):
            enabled = []

            def respond(query, variables):
                if query == guard.OPEN_PRS_QUERY:
                    return {"repository": make_repo_payload([pr])}
                if query == guard.SINGLE_PR_QUERY:
                    return single(latest if enabled else pr)
                if query == guard.REQUIRED_CHECKS_QUERY:
                    return passing_checks(pr)
                self.assertEqual(query, guard.ENABLE_AUTOMERGE_MUTATION)
                enabled.append(variables)
                raise guard.GuardAPIError("graphql_pr_in_clean_status")

            receipt = guard.run_guard(repo=REPO, apply=True,
                                      client=FakeGraphQLClient(respond, allow_mutations=True))
            self.assertEqual(enabled, [{"pullRequestId": pr["id"], "expectedHeadOid": pr["headRefOid"]}])
            self.assertEqual(receipt["summary"]["skipped"], 1)

    def test_estate_query_supplies_shared_guard_inputs(self):
        import estate_pr_automerge as estate

        for query in (estate.PUBLIC_PRS, estate.REFRESH, guard.SINGLE_PR_QUERY, guard.OPEN_PRS_QUERY):
            self.assertIn(guard.PR_FIELDS, query)
            for ref in ("baseRef", "headRef"):
                self.assertIn(ref + " { name prefix target { oid } }", query)
                self.assertIn(ref + "Oid", query)
                self.assertIn(ref + "Name", query)
        for query in (estate.REFRESH, guard.REQUIRED_CHECKS_QUERY):
            self.assertIn("isRequired(pullRequestId:$id)", query)
            self.assertIn("checkSuites(first:100, filterBy:{appId:15368})", query)
            self.assertIn("nodes { status conclusion }", query)
        self.assertNotIn("checkSuites(", estate.PUBLIC_PRS)
        for query in guard.ALLOWED_MUTATIONS:
            self.assertIn("expectedHeadOid: $expectedHeadOid", query)

    def test_empty_startup_failure_never_disappears_behind_passing_contexts(self):
        pr = make_pr(mergeStateStatus="CLEAN")
        good = {"status": "COMPLETED", "conclusion": "SUCCESS"}
        base = {"pageInfo": {"hasNextPage": False}, "totalCount": 1, "nodes": [good]}
        for suites in [
            None, {}, {**base, "totalCount": True}, {**base, "nodes": []},
            {**base, "totalCount": 101, "nodes": [good] * 101},
            {**base, "pageInfo": {"hasNextPage": True}}, {**base, "nodes": [None]},
            {**base, "nodes": [{**good, "status": "QUEUED"}]},
            {**base, "totalCount": 2,
             "nodes": [good, {"status": "COMPLETED", "conclusion": "STARTUP_FAILURE"}]},
            *({**base, "nodes": [{**good, "conclusion": code}]}
              for code in ["CANCELLED", "FAILURE", "TIMED_OUT", "ACTION_REQUIRED", None, [], "FUTURE"]),
        ]:
            evidence = passing_checks(pr)["node"]
            evidence["commits"]["nodes"][0]["commit"]["checkSuites"] = suites
            with self.subTest(suites=suites):
                self.assertFalse(guard.verified_required_checks(evidence, pr["id"], pr["headRefOid"]))

    def test_native_suites_preserve_external_checks_and_permitted_optional_skips(self):
        pr = make_pr(mergeStateStatus="CLEAN")
        for outcomes in [[], ["SUCCESS"], ["SUCCESS", "NEUTRAL", "SKIPPED"]]:
            evidence = passing_checks(pr)["node"]
            evidence["commits"]["nodes"][0]["commit"]["checkSuites"] = {
                "pageInfo": {"hasNextPage": False}, "totalCount": len(outcomes),
                "nodes": [{"status": "COMPLETED", "conclusion": c} for c in outcomes],
            }
            with self.subTest(outcomes=outcomes):
                self.assertTrue(guard.verified_required_checks(evidence, pr["id"], pr["headRefOid"]))

    def test_public_scope_is_required_on_discovery_and_refresh(self):
        for query in (guard.OPEN_PRS_QUERY, guard.SINGLE_PR_QUERY):
            for field in ("visibility", "isPrivate", "isFork", "isDisabled"):
                self.assertIn(field, query)
        for state in ("CLEAN", "BLOCKED"):
            pr = make_pr(mergeStateStatus=state)
            for change in ({"visibility": "PRIVATE"}, {"visibility": None}, {"isPrivate": True},
                           {"isFork": True}, {"isDisabled": True}, {"isPrivate": 0}):
                with self.subTest(state=state, change=change):
                    self.assertFalse(guard.evaluate_repo_settings(make_repo_payload(**change), REPO)[0])
                    def respond(query, variables):
                        if query == guard.OPEN_PRS_QUERY:
                            return {"repository": make_repo_payload([pr])}
                        if query == guard.SINGLE_PR_QUERY:
                            return single(pr, **change)
                        if query == guard.REQUIRED_CHECKS_QUERY:
                            return passing_checks(pr)
                        self.fail("unexpected writer")

                    client = FakeGraphQLClient(respond, allow_mutations=True)
                    receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)
                    self.assertIn("pr_eligibility_changed", receipt["decisions"][0]["reasons"])
                    self.assertFalse(any(q in guard.ALLOWED_MUTATIONS for q, _ in client.calls))

    def test_new_or_missing_default_branch_stops_manual_apply(self):
        for state in ("CLEAN", "BLOCKED"):
            pr = make_pr(mergeStateStatus=state)
            for ref in (None, {}, {"name": "trunk"}):
                for during_refresh in (False, True):
                    def respond(query, variables):
                        if query == guard.OPEN_PRS_QUERY:
                            first = {"name": "main"} if during_refresh else ref
                            return {"repository": make_repo_payload([pr], defaultBranchRef=first)}
                        if query == guard.SINGLE_PR_QUERY:
                            return single(pr, defaultBranchRef=ref)
                        if query == guard.REQUIRED_CHECKS_QUERY:
                            return passing_checks(pr)
                        self.fail("unexpected writer")

                    with self.subTest(state=state, ref=ref, refresh=during_refresh):
                        client = FakeGraphQLClient(respond, allow_mutations=True)
                        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)
                        expected = "pr_eligibility_changed" if during_refresh else "default_branch_changed"
                        self.assertIn(expected, receipt["decisions"][0]["reasons"])
                        self.assertFalse(receipt["decisions"][0]["eligible"])
                        self.assertFalse(any(q in guard.ALLOWED_MUTATIONS for q, _ in client.calls))

    def test_blocked_enrollment_waits_for_bound_required_success_and_native_suites(self):
        pr = make_pr(mergeStateStatus="BLOCKED")
        failed_start = passing_checks(pr)
        failed_start["node"]["commits"]["nodes"][0]["commit"]["checkSuites"]["nodes"][0][
            "conclusion"
        ] = "STARTUP_FAILURE"
        pending = passing_checks(pr)
        pending["node"]["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["state"] = "PENDING"
        for evidence in ({}, passing_checks(dict(pr, id="other")),
                         passing_checks(dict(pr, headRefOid="f" * 40)), failed_start, pending):
            def respond(query, variables):
                if query == guard.OPEN_PRS_QUERY:
                    return {"repository": make_repo_payload([pr])}
                if query == guard.SINGLE_PR_QUERY:
                    return single(pr)
                self.assertEqual(query, guard.REQUIRED_CHECKS_QUERY)
                self.assertEqual(variables, {"id": pr["id"]})
                return evidence

            client = FakeGraphQLClient(respond, allow_mutations=True)
            receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)
            self.assertEqual(receipt["summary"]["skipped"], 1)
            self.assertEqual(receipt["summary"]["eligible"], 0)
            self.assertIn("required_checks_unverified", receipt["decisions"][0]["reasons"])
            self.assertFalse(any(q in guard.ALLOWED_MUTATIONS for q, _ in client.calls))

    def test_no_clean_merge_without_bound_required_success(self):
        pr = make_pr(mergeStateStatus="CLEAN")
        for evidence in ({}, {"node": None}, passing_checks(dict(pr, id="other")),
                         passing_checks(dict(pr, headRefOid="f" * 40))):
            def respond(query, variables):
                if query == guard.OPEN_PRS_QUERY:
                    return {"repository": make_repo_payload([pr])}
                if query == guard.SINGLE_PR_QUERY:
                    return single(pr)
                self.assertEqual(query, guard.REQUIRED_CHECKS_QUERY)
                return evidence

            client = FakeGraphQLClient(respond, allow_mutations=True)
            receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)
            self.assertEqual(receipt["summary"]["errors"], 1)
            self.assertFalse(any(q in guard.ALLOWED_MUTATIONS for q, _ in client.calls))

    def test_required_status_must_be_complete_and_successful(self):
        status = passing_checks(make_pr())["node"]["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
        self.assertTrue(guard.required_checks_pass(status))
        for change in ({"nodes": []}, {"totalCount": 2}, {"totalCount": True},
                       {"pageInfo": {"hasNextPage": True}},
                       {"nodes": [{"__typename": "StatusContext", "isRequired": False, "state": "SUCCESS"}]},
                       {"nodes": [{"__typename": "StatusContext", "isRequired": True, "state": "PENDING"}]}):
            self.assertFalse(guard.required_checks_pass(dict(status, contexts=status["contexts"] | change)))

    def test_hold_and_truncated_labels_override_automerge(self):
        for extra, more in (("agent:hold", False), ("Hold", False), ("safe", True)):
            pr = make_pr(labels={"nodes": [{"name": "automerge"}, {"name": extra}],
                                 "pageInfo": {"hasNextPage": more}})
            client = FakeGraphQLClient(lambda *_: {"repository": make_repo_payload([pr])},
                                       allow_mutations=True)
            receipt = guard.run_guard(repo=REPO, apply=True, client=client)
            self.assertEqual(receipt["summary"]["skipped"], 1)
            self.assertEqual(len(client.calls), 1)

    def test_dry_run_never_invokes_mutation_and_produces_deterministic_receipt(self) -> None:
        prs = [
            make_pr(id="PR_3", number=103, mergeStateStatus="CLEAN"),
            make_pr(id="PR_2", number=102, mergeStateStatus="BLOCKED"),
            make_pr(id="PR_1", number=101, author={"login": "external"}),
        ]

        def responder(query, _variables):
            self.assertEqual(query, guard.OPEN_PRS_QUERY)
            return {"repository": make_repo_payload(prs)}

        client = FakeGraphQLClient(responder, allow_mutations=False)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=False, client=client)

        self.assertEqual(receipt["mode"], "dry_run")
        self.assertEqual(
            receipt["summary"],
            {
                "eligible": 2,
                "enabled_auto_merge": 0,
                "errors": 0,
                "evaluated": 3,
                "merged_clean_pr": 0,
                "skipped": 1,
                "would_enable_auto_merge": 1,
                "would_merge_clean": 1,
            },
        )
        # Sorted deterministically by PR number even though API returned 103, 102, 101.
        self.assertEqual([d["number"] for d in receipt["decisions"]], [101, 102, 103])
        self.assertEqual(receipt["decisions"][0]["action"], "skip")
        self.assertEqual(receipt["decisions"][1]["action"], "would_enable_auto_merge")
        self.assertEqual(receipt["decisions"][2]["action"], "would_merge_clean")
        self.assertEqual(len(client.calls), 1)
        # Re-rendering receipt is byte-identical.
        self.assertEqual(guard.render_receipt(receipt), guard.render_receipt(receipt))

    def test_apply_enables_squash_automerge_only_for_eligible_pending_prs(self) -> None:
        prs = [
            make_pr(id="PR_eligible", number=10, mergeStateStatus="BLOCKED"),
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
            if query == guard.SINGLE_PR_QUERY:
                return single(prs[0])
            if query == guard.REQUIRED_CHECKS_QUERY:
                return passing_checks(prs[0])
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
        self.assertEqual(receipt["summary"]["enabled_auto_merge"], 1)
        self.assertEqual(receipt["summary"]["merged_clean_pr"], 0)
        self.assertEqual(receipt["summary"]["skipped"], 2)
        self.assertEqual(receipt["summary"]["errors"], 0)
        self.assertEqual(receipt["decisions"][0]["action"], "enabled_auto_merge")

    def test_apply_directly_merges_already_clean_pr_with_expected_head_oid(self) -> None:
        head_oid = "b" * 40
        prs = [
            make_pr(id="PR_clean", number=20, headRefOid=head_oid, mergeStateStatus="CLEAN"),
            make_pr(id="PR_pending", number=21, headRefOid="c" * 40, mergeStateStatus="BLOCKED"),
        ]
        merge_calls: list[dict] = []
        automerge_calls: list[dict] = []

        def responder(query, variables):
            if query == guard.OPEN_PRS_QUERY:
                return {"repository": make_repo_payload(prs)}
            if query == guard.SINGLE_PR_QUERY:
                return single(next(p for p in prs if p["number"] == variables["number"]))
            if query == guard.REQUIRED_CHECKS_QUERY:
                return passing_checks(next(p for p in prs if p["id"] == variables["id"]))
            if query == guard.MERGE_CLEAN_PR_MUTATION:
                merge_calls.append(variables)
                return {
                    "mergePullRequest": {
                        "pullRequest": {
                            "id": variables["pullRequestId"],
                            "number": 20,
                            "merged": True,
                            "state": "MERGED",
                            "mergeCommit": {"oid": "d" * 40},
                        }
                    }
                }
            if query == guard.ENABLE_AUTOMERGE_MUTATION:
                automerge_calls.append(variables)
                return {
                    "enablePullRequestAutoMerge": {
                        "pullRequest": {
                            "id": variables["pullRequestId"],
                            "number": 21,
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

        self.assertEqual(
            merge_calls,
            [{"pullRequestId": "PR_clean", "expectedHeadOid": head_oid}],
        )
        self.assertEqual(automerge_calls, [{"pullRequestId": "PR_pending", "expectedHeadOid": "c" * 40}])
        self.assertEqual(receipt["summary"]["merged_clean_pr"], 1)
        self.assertEqual(receipt["summary"]["enabled_auto_merge"], 1)
        self.assertEqual(receipt["summary"]["errors"], 0)
        self.assertEqual(receipt["decisions"][0]["action"], "merged_clean_pr")
        self.assertEqual(receipt["decisions"][1]["action"], "enabled_auto_merge")

    def test_clean_status_graphql_error_falls_back_to_protected_merge_end_to_end(self) -> None:
        """Exercises real GitHubGraphQLClient JSON error parsing and fallback."""
        head_oid = "e" * 40
        pr = make_pr(id="PR_race", number=33, headRefOid=head_oid, mergeStateStatus="BLOCKED")
        seen_requests: list[dict] = []

        def fake_opener(request, timeout=30):
            payload = json.loads(request.data.decode("utf-8"))
            seen_requests.append(payload)
            query = payload["query"]
            if query == guard.OPEN_PRS_QUERY:
                body = {"data": {"repository": make_repo_payload([pr])}}
            elif query == guard.SINGLE_PR_QUERY:
                state = "CLEAN" if seen_requests[-2]["query"] == guard.ENABLE_AUTOMERGE_MUTATION else "BLOCKED"
                body = {"data": single(dict(pr, mergeStateStatus=state))}
            elif query == guard.ENABLE_AUTOMERGE_MUTATION:
                body = {
                    "data": {"enablePullRequestAutoMerge": None},
                    "errors": [
                        {
                            "type": "UNPROCESSABLE",
                            "path": ["enablePullRequestAutoMerge"],
                            "message": "Pull request is in clean status",
                        }
                    ],
                }
            elif query == guard.REQUIRED_CHECKS_QUERY:
                body = {"data": passing_checks(pr)}
            elif query == guard.MERGE_CLEAN_PR_MUTATION:
                self.assertEqual(
                    payload["variables"],
                    {"pullRequestId": "PR_race", "expectedHeadOid": head_oid},
                )
                body = {
                    "data": {
                        "mergePullRequest": {
                            "pullRequest": {
                                "id": "PR_race",
                                "number": 33,
                                "merged": True,
                                "state": "MERGED",
                                "mergeCommit": {"oid": "f" * 40},
                            }
                        }
                    }
                }
            else:
                raise AssertionError(f"Unexpected query: {query}")
            return FakeResponse(json.dumps(body).encode("utf-8"))

        client = guard.GitHubGraphQLClient(
            "synthetic-token", allow_mutations=True, opener=fake_opener
        )
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)

        self.assertEqual(
            [req["query"] for req in seen_requests],
            [
                guard.OPEN_PRS_QUERY,
                guard.SINGLE_PR_QUERY,
                guard.REQUIRED_CHECKS_QUERY,
                guard.ENABLE_AUTOMERGE_MUTATION,
                guard.SINGLE_PR_QUERY,
                guard.REQUIRED_CHECKS_QUERY,
                guard.MERGE_CLEAN_PR_MUTATION,
            ],
        )
        self.assertEqual(receipt["summary"]["merged_clean_pr"], 1)
        self.assertEqual(receipt["summary"]["enabled_auto_merge"], 0)
        self.assertEqual(receipt["summary"]["errors"], 0)
        self.assertEqual(receipt["decisions"][0]["action"], "merged_clean_pr")
        self.assertEqual(receipt["decisions"][0]["reasons"], [])

    def test_other_graphql_errors_fail_closed_without_calling_merge(self) -> None:
        error_payloads = [
            (
                "branch_protection_blocked",
                [{"message": "Protected branch update failed"}],
            ),
            (
                "permission_denied",
                [{"message": "Resource not accessible by integration"}],
            ),
            (
                "wrong_path",
                [{"message": "Pull request is in clean status", "path": ["other"]}],
            ),
            (
                "wrong_type",
                [{"message": "Pull request is in clean status", "type": "FORBIDDEN"}],
            ),
            (
                "similar_message",
                [{"message": "Pull request is in clean status but other requirements are missing"}],
            ),
            (
                "mixed_clean_and_other_error",
                [
                    {"message": "Pull request is in clean status"},
                    {"message": "Resource not accessible by integration"},
                ],
            ),
        ]
        for label, gql_errors in error_payloads:
            with self.subTest(case=label):
                pr = make_pr(id="PR_err", number=44, mergeStateStatus="BLOCKED")
                seen_queries: list[str] = []

                def fake_opener(request, timeout=30):
                    payload = json.loads(request.data.decode("utf-8"))
                    seen_queries.append(payload["query"])
                    if payload["query"] == guard.OPEN_PRS_QUERY:
                        body = {"data": {"repository": make_repo_payload([pr])}}
                    elif payload["query"] == guard.SINGLE_PR_QUERY:
                        body = {"data": single(pr)}
                    elif payload["query"] == guard.REQUIRED_CHECKS_QUERY:
                        body = {"data": passing_checks(pr)}
                    elif payload["query"] == guard.ENABLE_AUTOMERGE_MUTATION:
                        body = {"data": None, "errors": gql_errors}
                    else:
                        raise AssertionError("mergePullRequest must NOT be called")
                    return FakeResponse(json.dumps(body).encode("utf-8"))

                client = guard.GitHubGraphQLClient(
                    "synthetic-token", allow_mutations=True, opener=fake_opener
                )
                receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)

                self.assertEqual(
                    seen_queries,
                    [guard.OPEN_PRS_QUERY, guard.SINGLE_PR_QUERY, guard.REQUIRED_CHECKS_QUERY,
                     guard.ENABLE_AUTOMERGE_MUTATION],
                )
                self.assertEqual(receipt["summary"]["errors"], 1)
                self.assertEqual(receipt["summary"]["merged_clean_pr"], 0)
                self.assertEqual(receipt["summary"]["enabled_auto_merge"], 0)
                self.assertEqual(receipt["decisions"][0]["action"], "error")
                self.assertIn(
                    "enable_automerge_graphql_errors",
                    receipt["decisions"][0]["reasons"],
                )

    def test_clean_merge_rejection_or_unconfirmed_fails_closed(self) -> None:
        # Case 1: GraphQL error (e.g., head SHA moved concurrently / protection blocked)
        pr = make_pr(id="PR_stale", number=55, mergeStateStatus="CLEAN")

        def responder_gql_error(query, _variables):
            if query == guard.OPEN_PRS_QUERY:
                return {"repository": make_repo_payload([pr])}
            if query == guard.SINGLE_PR_QUERY:
                return single(pr)
            if query == guard.REQUIRED_CHECKS_QUERY:
                return passing_checks(pr)
            raise guard.GuardAPIError("graphql_errors")

        client_err = FakeGraphQLClient(responder_gql_error, allow_mutations=True)
        receipt_err = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client_err)
        self.assertEqual(receipt_err["decisions"][0]["action"], "error")
        self.assertIn("merge_clean_pr_graphql_errors", receipt_err["decisions"][0]["reasons"])
        self.assertEqual(receipt_err["summary"]["errors"], 1)
        self.assertEqual(receipt_err["summary"]["merged_clean_pr"], 0)

        # Case 2: Unconfirmed merge payload (merged=False)
        def responder_unconfirmed(query, variables):
            if query == guard.OPEN_PRS_QUERY:
                return {"repository": make_repo_payload([pr])}
            if query == guard.SINGLE_PR_QUERY:
                return single(pr)
            if query == guard.REQUIRED_CHECKS_QUERY:
                return passing_checks(pr)
            return {
                "mergePullRequest": {
                    "pullRequest": {
                        "id": variables["pullRequestId"],
                        "number": 55,
                        "merged": False,
                        "state": "OPEN",
                        "mergeCommit": None,
                    }
                }
            }

        client_unconf = FakeGraphQLClient(responder_unconfirmed, allow_mutations=True)
        receipt_unconf = guard.run_guard(
            repo=REPO, owner=OWNER, apply=True, client=client_unconf
        )
        self.assertEqual(receipt_unconf["decisions"][0]["action"], "error")
        self.assertIn("merge_clean_pr_unconfirmed", receipt_unconf["decisions"][0]["reasons"])
        self.assertEqual(receipt_unconf["summary"]["errors"], 1)

    def test_apply_blocks_when_repo_automerge_or_squash_disabled(self) -> None:
        def responder(query, _variables):
            self.assertEqual(query, guard.OPEN_PRS_QUERY)
            return {
                "repository": make_repo_payload(
                    [make_pr(mergeStateStatus="CLEAN")],
                    autoMergeAllowed=False,
                    squashMergeAllowed=True,
                )
            }

        client = FakeGraphQLClient(responder, allow_mutations=True)
        receipt = guard.run_guard(repo=REPO, owner=OWNER, apply=True, client=client)

        self.assertEqual(len(client.calls), 1)
        self.assertEqual(receipt["summary"]["eligible"], 0)
        self.assertEqual(receipt["summary"]["enabled_auto_merge"], 0)
        self.assertEqual(receipt["summary"]["merged_clean_pr"], 0)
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
        self.assertEqual(receipt["summary"]["would_enable_auto_merge"], 1)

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

    def test_unconfirmed_automerge_mutation_records_error(self) -> None:
        def responder_wrong_method(query, variables):
            if query == guard.OPEN_PRS_QUERY:
                return {"repository": make_repo_payload([make_pr(number=7, id="PR_7")])}
            if query == guard.SINGLE_PR_QUERY:
                return single(make_pr(number=7, id="PR_7"))
            if query == guard.REQUIRED_CHECKS_QUERY:
                return passing_checks(make_pr(number=7, id="PR_7"))
            self.assertEqual(query, guard.ENABLE_AUTOMERGE_MUTATION)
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
            read_only.execute(
                guard.MERGE_CLEAN_PR_MUTATION,
                {"pullRequestId": "PR_1", "expectedHeadOid": "a" * 40},
            )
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

            out_bad_bot = Path(tmpdir) / "bad_bot.json"
            rc3 = guard.main([
                "--repo", REPO,
                "--no-required-label",
                "--allow-bot", "bad bot",
                "--output", str(out_bad_bot),
            ])
            self.assertEqual(rc3, 2)
            payload3 = json.loads(out_bad_bot.read_text(encoding="utf-8"))
            self.assertEqual(payload3["errors"], ["invalid_allowed_bot"])

    def test_alternate_selection_is_read_only_in_cli_and_guard(self) -> None:
        for options, args in (
            ({"required_label": None}, ["--no-required-label"]),
            ({"required_label": "ci"}, ["--label", "ci"]),
            ({"allowed_bot_logins": {"renovate"}}, ["--allow-bot", "renovate"]),
        ):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmpdir:
                out = Path(tmpdir) / "held.json"
                with patch.object(guard, "GitHubGraphQLClient") as factory:
                    rc = guard.main(["--repo", REPO, *args, "--apply", "--output", str(out)])
                    self.assertEqual(rc, 2)
                    self.assertEqual(json.loads(out.read_text())["errors"], ["selection_preview_only"])
                    factory.assert_not_called()
                    with self.assertRaisesRegex(ValueError, "selection_preview_only"):
                        guard.run_guard(repo=REPO, apply=True, client=factory, **options)
                    factory.execute.assert_not_called()

    def test_optional_label_and_explicit_bot_allowlist(self) -> None:
        unlabeled = make_pr(
            labels={"pageInfo": {"hasNextPage": False}, "nodes": []},
            mergeStateStatus="CLEAN",
        )
        decision, node_id = guard.evaluate_pull_request(
            unlabeled, expected_owner=OWNER, required_label=None
        )
        self.assertTrue(decision["eligible"])
        self.assertEqual(decision["action"], "would_merge_clean")
        self.assertEqual(node_id, unlabeled["id"])

        for bad_label_case, override, reason in (
            ("hold_label", {"labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "agent:hold"}]}}, "merge_on_hold"),
            ("do_not_merge", {"labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "Do-Not-Merge"}]}}, "merge_on_hold"),
            ("blocked_label", {"labels": {"pageInfo": {"hasNextPage": False}, "nodes": [{"name": "blocked"}]}}, "merge_on_hold"),
            ("labels_truncated", {"labels": {"pageInfo": {"hasNextPage": True}, "nodes": []}}, "labels_truncated"),
            ("draft", {"isDraft": True}, "pr_is_draft"),
            ("unresolved", {"reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": [{"isResolved": False}]}}, "unresolved_review_threads"),
            ("stale_base", {"baseRef": branch("main", "d" * 40)}, "base_tip_unverified"),
        ):
            with self.subTest(case=bad_label_case):
                d, nid = guard.evaluate_pull_request(
                    {**unlabeled, **override}, expected_owner=OWNER, required_label=None
                )
                self.assertFalse(d["eligible"])
                self.assertIn(reason, d["reasons"])
                self.assertIsNone(nid)

        bots = frozenset({"renovate", "dependabot"})
        for login in ("renovate", "dependabot"):
            bot_pr = {**unlabeled, "author": {"__typename": "Bot", "login": login}}
            d, _ = guard.evaluate_pull_request(
                bot_pr, expected_owner=OWNER, required_label=None, allowed_bot_logins=bots
            )
            self.assertTrue(d["eligible"], login)
        for bad_author in (
            {"__typename": "User", "login": "renovate"},
            {"login": "renovate"},
            {"__typename": "Bot", "login": "other-bot"},
        ):
            d, _ = guard.evaluate_pull_request(
                {**unlabeled, "author": bad_author},
                expected_owner=OWNER,
                required_label=None,
                allowed_bot_logins=bots,
            )
            self.assertFalse(d["eligible"], bad_author)
            self.assertIn("author_not_owner", d["reasons"])

        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "cli.json"
            bot_pr = {**unlabeled, "author": {"__typename": "Bot", "login": "renovate"}}
            with (
                patch.dict(os.environ, {"GITHUB_TOKEN": "tok-test"}, clear=True),
                patch.object(
                    guard,
                    "GitHubGraphQLClient",
                    side_effect=lambda _tok, allow_mutations=False: FakeGraphQLClient(
                        lambda _q, _v: {"repository": make_repo_payload([bot_pr])},
                        allow_mutations=allow_mutations,
                    ),
                ),
            ):
                rc = guard.main([
                    "--repo", REPO,
                    "--owner", OWNER,
                    "--no-required-label",
                    "--allow-bot", "renovate",
                    "--output", str(out),
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertIsNone(payload["required_label"])
            self.assertEqual(payload["allowed_bot_logins"], ["renovate"])
            self.assertEqual(payload["summary"]["would_merge_clean"], 1)


class AutoMergeWorkflowContractTests(unittest.TestCase):
    """Pure-stdlib static checks on .github/workflows/pr-automerge-when-clean.yml."""

    def test_workflow_avoids_dangerous_triggers_and_uses_exact_pins(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        self.assertNotIn("pull_request_target", raw)
        self.assertNotIn("workflow_run", raw)
        self.assertIn("cron: '27 */2 * * *'", raw)
        self.assertIn("permissions: {}", raw)
        self.assertIn("persist-credentials: false", raw)
        self.assertIn("retention-days: 14", raw)
        self.assertIn("timeout-minutes: 10", raw)
        # Both dry-run and apply artifact upload steps must preserve failure receipts.
        self.assertEqual(raw.count("if: always()"), 2)
        for pinned in (
            "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
            "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0",
            "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
        ):
            self.assertIn(pinned, raw)
        # Keep policy and dry-run in sync. Native dependency automation owns bot updates.
        self.assertEqual(raw.count("--label automerge"), 2)
        self.assertNotIn("--no-required-label", raw)
        self.assertNotIn("--allow-bot", raw)
        # Ensure apply job is strictly restricted to main, attempt 1, and never runs on pull_request.
        self.assertIn("github.ref == 'refs/heads/main'", raw)
        self.assertIn("github.run_attempt == 1", raw)
        self.assertIn("inputs.dry_run == false", raw)
        self.assertEqual(raw.count("github.repository_id == '1318044577'"), 2)
        self.assertEqual(raw.count("github.event.repository.private == false"), 2)
        dry, write = raw.split("  automerge-apply:", 1)
        self.assertIn("github.event_name == 'schedule'", dry)
        self.assertIn("checks: read", dry)
        self.assertIn("statuses: read", dry)
        self.assertNotIn(": write", dry)
        self.assertIn("github.event_name == 'schedule' && vars.ESTATE_PR_AUTOMERGE_MODE != 'apply'", dry)
        self.assertIn("github.event_name == 'schedule' && vars.ESTATE_PR_AUTOMERGE_MODE == 'apply'", write)
        self.assertIn("github.event.repository.visibility == 'public'", write)
        self.assertIn("github.event.repository.default_branch == 'main'", write)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.dry_run == false", write)
        apply_job = raw.split("pull-requests: write", 1)[1].split("steps:", 1)[0]
        self.assertIn("checks: read", apply_job)
        self.assertIn("statuses: read", apply_job)


if __name__ == "__main__":
    unittest.main()
