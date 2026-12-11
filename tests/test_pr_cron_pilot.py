import json
import subprocess
import unittest
from unittest.mock import patch

import pr_cron_pilot as pilot


class PilotTest(unittest.TestCase):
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
