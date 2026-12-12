import json
import subprocess
import unittest
from unittest.mock import patch

import pr_cron_pilot as pilot


def eligible(number=1):
    return dict(number=number, isDraft=False, isCrossRepository=False,
                baseRefName="main", baseRefOid="a" * 40, headRefOid="b" * 40,
                labels=[], reviewDecision="", mergeable="MERGEABLE",
                mergeStateStatus="BEHIND", statusCheckRollup=[])


def public_metadata():
    return dict(full_name=pilot.PILOT_REPOS[0], private=False, visibility="public",
                archived=False, default_branch="main")


def settings_response():
    return {"data": {"repository": dict(nameWithOwner=pilot.PILOT_REPOS[0],
        isPrivate=False, isArchived=False, deleteBranchOnMerge=False,
        squashMergeAllowed=True)}}


class PilotTest(unittest.TestCase):
    def test_graphql_settings_replace_missing_rest_fields_once_with_exact_budget(self):
        calls = []

        def gh(*args):
            calls.append(args)
            return json.dumps([eligible(number) for number in range(1, 8)]
                              if args[:2] == ("pr", "list") else settings_response()).encode()

        with patch.object(pilot, "get", return_value=public_metadata()), patch.object(
            pilot, "gh", side_effect=gh
        ), patch.object(pilot, "inspect", return_value="refresh_needs_receiving_ci_review") as inspect:
            receipt = pilot.run("c" * 40, home_only=True)
        self.assertEqual(receipt["incomplete_repositories"], [])
        rows = receipt["repositories"][0]["pull_requests"]
        self.assertEqual([row["exact_disposition"] for row in rows],
                         ["refresh_needs_receiving_ci_review"] * 5 + ["inspection_budget"] * 2)
        self.assertEqual(inspect.call_count, 5)
        self.assertEqual(calls[1:], [("api", "graphql", "-f", f"query={pilot.SETTINGS_QUERY}",
                                     "-f", "owner=edithatogo", "-f", "repo=repository-standards")])
        self.assertIs(receipt["write_authorized"], False)

    def test_graphql_settings_require_exact_boolean_and_public_identity(self):
        safe = settings_response()
        rejected = [None, [], {}, {"data": None}, {"data": {"repository": None}},
                    {**safe, "errors": [{"message": "private provider error"}]}]
        for field, value in (("nameWithOwner", "other/public"), ("nameWithOwner", None),
                             ("isPrivate", True), ("isPrivate", 0), ("isArchived", True),
                             ("deleteBranchOnMerge", True), ("deleteBranchOnMerge", 0),
                             ("deleteBranchOnMerge", None), ("deleteBranchOnMerge", "false"),
                             ("squashMergeAllowed", False), ("squashMergeAllowed", 1),
                             ("squashMergeAllowed", None), ("squashMergeAllowed", "true")):
            changed = json.loads(json.dumps(safe))
            changed["data"]["repository"][field] = value
            rejected.append(changed)
        for payload, expected in [(safe, True)] + [(value, False) for value in rejected]:
            with self.subTest(payload=payload), patch.object(
                pilot, "gh", return_value=json.dumps(payload).encode()
            ):
                self.assertIs(pilot.settings_verified(pilot.PILOT_REPOS[0], public_metadata()), expected)

    def test_unavailable_graphql_settings_preserve_observation_without_error_text(self):
        errors = (subprocess.CalledProcessError(1, "private-command", stderr=b"private-token"),
                  subprocess.TimeoutExpired("private-command", 35), OSError("private-token"))
        malformed = (b"not-json", b'{"data": {}, "data": {}}', b'{"data": NaN}')
        for problem in errors + malformed:
            def gh(*args):
                if args[:2] == ("pr", "list"):
                    return json.dumps([eligible()]).encode()
                if isinstance(problem, Exception):
                    raise problem
                return problem
            with self.subTest(problem=type(problem).__name__), patch.object(
                pilot, "get", return_value=public_metadata()
            ), patch.object(pilot, "gh", side_effect=gh), patch.object(pilot, "inspect") as inspect:
                receipt = pilot.run("c" * 40, home_only=True)
            self.assertEqual(receipt["incomplete_repositories"], [])
            self.assertEqual(receipt["repositories"][0]["pull_requests"][0]["exact_disposition"],
                             "branch_preservation_or_squash_unverified")
            self.assertNotIn("private-", json.dumps(receipt))
            self.assertIs(receipt["write_authorized"], False)
            inspect.assert_not_called()

    def test_explicit_rest_settings_are_not_overridden_by_graphql(self):
        for changes, expected in (({"delete_branch_on_merge": False, "allow_squash_merge": True}, True),
                                  ({"delete_branch_on_merge": True}, False),
                                  ({"allow_squash_merge": False}, False)):
            with self.subTest(changes=changes), patch.object(pilot, "gh") as gh:
                self.assertIs(pilot.settings_verified(pilot.PILOT_REPOS[0],
                              {**public_metadata(), **changes}), expected)
                gh.assert_not_called()

    def test_fixed_graphql_queries_cannot_be_overridden_or_redirected(self):
        for query, tail in ((pilot.SETTINGS_QUERY, ()), (pilot.REVIEW_QUERY, ("-F", "number=405"))):
            args = ("api", "graphql", "-f", f"query={query}",
                    "-f", "owner=edithatogo", "-f", "repo=repository-standards", *tail)
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"{}")) as run:
                self.assertEqual(pilot.gh(*args), b"{}")
                run.assert_called_once()
                run.reset_mock()
                for extra in (("-f", "query=mutation {}"), ("--hostname", "elsewhere.example"),
                              ("-f", "owner=other"), ("--method", "DELETE")):
                    with self.subTest(query=query, extra=extra), self.assertRaises(ValueError):
                        pilot.gh(*args, *extra)
                run.assert_not_called()

    def test_no_write_command(self):
        with patch.object(subprocess, "run") as run:
            for args in (("pr", "merge", "1"), ("api", "--method", "PUT", "repos/x"),
                         ("api", "graphql", "-f", "query=mutation {}")):
                with self.assertRaises(ValueError):
                    pilot.gh(*args)
            run.assert_not_called()

    def test_unknown_or_private_repositories_not_scanned(self):
        with patch.object(pilot, "get") as get, patch.object(pilot, "gh") as gh:
            with self.assertRaises(ValueError):
                pilot.snapshot("example/private")
            get.return_value = {"full_name": pilot.PILOT_REPOS[0], "private": True}
            with self.assertRaises(ValueError):
                pilot.snapshot(pilot.PILOT_REPOS[0])
            gh.assert_not_called()

    def test_capped_inventory_is_incomplete(self):
        repo = pilot.PILOT_REPOS[0]
        meta = dict(full_name=repo, private=False, visibility="public",
                    archived=False, default_branch="main")
        with patch.object(pilot, "PILOT_REPOS", (repo,)), patch.object(
            pilot, "get", return_value=meta
        ), patch.object(pilot, "gh", return_value=json.dumps([{}] * 101).encode()):
            receipt = pilot.run("a" * 40)
        self.assertEqual(receipt["incomplete_repositories"], [repo])
        self.assertEqual(receipt["repositories"], [])
        self.assertIs(receipt["write_authorized"], False)

    def test_missing_optional_settings_preserves_observation_as_unverified(self):
        repo = pilot.PILOT_REPOS[0]
        metadata = dict(full_name=repo, private=False, visibility="public",
                        archived=False, default_branch="main")
        row = dict(number=1, isDraft=False, isCrossRepository=False,
                   baseRefName="main", baseRefOid="a" * 40, headRefOid="b" * 40,
                   labels=[], reviewDecision="", mergeable="MERGEABLE",
                   statusCheckRollup=[{"status": "COMPLETED", "conclusion": "SUCCESS"}])
        for state in ("CLEAN", "BEHIND"):
            for settings in ({}, {"delete_branch_on_merge": False}, {"allow_squash_merge": True}):
                with self.subTest(state=state, settings=settings), patch.object(
                    pilot, "get", return_value={**metadata, **settings}
                ), patch.object(pilot, "gh", return_value=json.dumps([
                    {**row, "mergeStateStatus": state}
                ]).encode()), patch.object(pilot, "inspect") as inspect:
                    receipt = pilot.run("c" * 40, home_only=True)
                    self.assertEqual(receipt["incomplete_repositories"], [])
                    observed = receipt["repositories"][0]
                    self.assertEqual(observed["repository"], repo)
                    self.assertEqual(observed["pull_requests"][0]["exact_disposition"],
                                     "branch_preservation_or_squash_unverified")
                    self.assertIs(receipt["write_authorized"], False)
                    inspect.assert_not_called()

    def test_stale_base_requires_no_further_reads(self):
        row = {"number": 1, "head_sha": "a" * 40, "base_sha": "b" * 40}
        with patch.object(pilot, "gh") as gh, patch.object(
            pilot, "get", return_value={"commit": {"sha": "c" * 40}}
        ):
            self.assertEqual(pilot.inspect(pilot.PILOT_REPOS[0], "main", row),
                             "target_changed")
            gh.assert_not_called()

    def test_unresolved_review_blocks_candidate(self):
        row = {"number": 1, "head_sha": "a" * 40, "base_sha": "b" * 40}
        pr = dict(headRefOid=row["head_sha"], baseRefOid=row["base_sha"],
                  state="OPEN", isDraft=False, reviewDecision=None,
                  reviewThreads={"pageInfo": {"hasNextPage": False},
                                 "nodes": [{"isResolved": False}]})
        data = json.dumps({"data": {"repository": {"pullRequest": pr}}}).encode()
        with patch.object(pilot, "gh", return_value=data), patch.object(
            pilot, "get", return_value={"commit": {"sha": row["base_sha"]}}
        ):
            self.assertEqual(pilot.inspect(pilot.PILOT_REPOS[0], "main", row), "review_or_hold")


    def test_hosted_scope_is_only_the_owning_repository(self):
        with patch.object(pilot, "snapshot", return_value={}) as snapshot:
            result = pilot.run("a" * 40, home_only=True)
        snapshot.assert_called_once_with(pilot.PILOT_REPOS[0])
        self.assertIs(result["write_authorized"], False)
