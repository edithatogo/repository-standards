"""Unit tests for private-repo handling in estate_pr_automerge.py."""

import unittest
from unittest.mock import patch

import estate_pr_automerge as automerge


class EstatePrAutomergeTests(unittest.TestCase):
    def test_list_repos_public_mode_uses_public_endpoint(self):
        captured = []

        def fake_req(url, token, method="GET", payload=None):
            captured.append(url)
            return [{"name": "pub", "owner": {"login": "edithatogo"}, "archived": False, "disabled": False}]

        with patch.object(automerge, "gh_request", side_effect=fake_req):
            repos = automerge.list_repos("tok", "edithatogo", include_private=False)
        self.assertEqual([r["name"] for r in repos], ["pub"])
        self.assertIn("/users/edithatogo/repos?type=public", captured[0])

    def test_list_repos_private_mode_filters_owner_and_archived(self):
        captured = []

        def fake_req(url, token, method="GET", payload=None):
            captured.append(url)
            return [
                {"name": "priv-ok", "owner": {"login": "edithatogo"}, "archived": False, "disabled": False},
                {"name": "priv-arch", "owner": {"login": "edithatogo"}, "archived": True, "disabled": False},
                {"name": "other-owner", "owner": {"login": "someone"}, "archived": False, "disabled": False},
            ]

        with patch.object(automerge, "gh_request", side_effect=fake_req):
            repos = automerge.list_repos("tok", "edithatogo", include_private=True)
        self.assertEqual([r["name"] for r in repos], ["priv-ok"])
        self.assertIn("/user/repos?affiliation=owner", captured[0])

    def test_private_repo_skips_dependabot_rebase_but_merges_clean_pr(self):
        calls = []

        def fake_req(url, token, method="GET", payload=None):
            calls.append((method, url, payload))
            return {}

        def fake_gql(token, query, variables=None):
            if "pullRequests" in query:
                return {
                    "repository": {
                        "pullRequests": {
                            "nodes": [
                                {
                                    "id": "PR_1", "number": 1, "state": "OPEN",
                                    "title": "chore(deps): bump foo to 2.0", "isDraft": False,
                                    "isCrossRepository": False, "baseRefName": "main",
                                    "baseRefOid": "b" * 40, "baseRef": {"name": "main", "prefix": "refs/heads/", "target": {"oid": "b" * 40}},
                                    "headRefName": "dep-1", "headRef": {"name": "dep-1", "prefix": "refs/heads/", "target": {"oid": "a" * 40}},
                                    "headRefOid": "a" * 40, "mergeable": "CONFLICTING", "mergeStateStatus": "DIRTY",
                                    "autoMergeRequest": None, "author": {"login": "dependabot[bot]"},
                                    "labels": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                                    "files": {"nodes": [{"path": "pyproject.toml"}]},
                                    "comments": {"nodes": []},
                                    "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                                },
                                {
                                    "id": "PR_2", "number": 2, "state": "OPEN",
                                    "title": "chore(deps): bump bar to 3.0", "isDraft": False,
                                    "isCrossRepository": False, "baseRefName": "main",
                                    "baseRefOid": "b" * 40, "baseRef": {"name": "main", "prefix": "refs/heads/", "target": {"oid": "b" * 40}},
                                    "headRefName": "dep-2", "headRef": {"name": "dep-2", "prefix": "refs/heads/", "target": {"oid": "c" * 40}},
                                    "headRefOid": "c" * 40, "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
                                    "autoMergeRequest": None, "author": {"login": "renovate[bot]"},
                                    "labels": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                                    "files": {"nodes": [{"path": "package.json"}]},
                                    "comments": {"nodes": []},
                                    "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                                },
                            ]
                        }
                    }
                }
            return {}

        stats = {
            "repos": 1, "prs_checked": 0, "auto_merge_enabled_repos": 0,
            "superseded_closed": 0, "rebases_triggered": 0, "threads_resolved": 0,
            "approved": 0, "auto_merge_enabled_prs": 0, "merged": 0, "rollout_candidates": 0,
        }
        repo = {"name": "priv", "private": True, "allow_auto_merge": True, "default_branch": "main"}
        with patch.object(automerge, "gh_request", side_effect=fake_req), \
                patch.object(automerge, "gql", side_effect=fake_gql):
            automerge.process_repo("tok", "edithatogo", repo, True, stats, skip_private_rebases=True)
        self.assertEqual(stats["rebases_triggered"], 0)
        self.assertEqual(stats["merged"], 1)
        self.assertFalse(any(u.endswith("/issues/1/comments") for _, u, _ in calls))
        self.assertTrue(any(u.endswith("/pulls/2/merge") for _, u, _ in calls))

    def test_private_repo_identifiers_are_redacted_in_logs(self):
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        repo = {"name": "secret-project", "private": True, "allow_auto_merge": False, "default_branch": "main"}
        stats = {
            "repos": 1, "prs_checked": 0, "auto_merge_enabled_repos": 0,
            "superseded_closed": 0, "rebases_triggered": 0, "threads_resolved": 0,
            "approved": 0, "auto_merge_enabled_prs": 0, "merged": 0, "rollout_candidates": 0,
        }
        with patch.object(automerge, "gql", return_value={"repository": {"pullRequests": {"nodes": []}}}), \
                redirect_stdout(buf):
            automerge.process_repo("tok", "edithatogo", repo, False, stats)
        out = buf.getvalue()
        self.assertIn("edithatogo/[private]", out)
        self.assertNotIn("secret-project", out)


if __name__ == "__main__":
    unittest.main()
