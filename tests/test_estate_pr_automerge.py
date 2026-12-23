"""Unit tests for private-repo handling and rate-limit guards in estate_pr_automerge.py."""

import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import estate_pr_automerge as automerge


def _empty_stats(repos=1):
    return {
        "repos": repos, "prs_checked": 0, "auto_merge_enabled_repos": 0,
        "superseded_closed": 0, "rebases_triggered": 0, "threads_resolved": 0,
        "approved": 0, "auto_merge_enabled_prs": 0, "branches_updated": 0, "merged": 0, "rollout_candidates": 0,
    }


def _pr_node(num, author, mergeable="MERGEABLE", merge_state="CLEAN", path="package.json"):
    return {
        "id": f"PR_{num}", "number": num, "state": "OPEN",
        "title": f"chore(deps): bump pkg-{num} to 2.0", "isDraft": False,
        "isCrossRepository": False, "baseRefName": "main",
        "baseRefOid": "b" * 40, "baseRef": {"name": "main", "prefix": "refs/heads/", "target": {"oid": "b" * 40}},
        "headRefName": f"dep-{num}", "headRef": {"name": f"dep-{num}", "prefix": "refs/heads/", "target": {"oid": "a" * 40}},
        "headRefOid": "a" * 40, "mergeable": mergeable, "mergeStateStatus": merge_state,
        "autoMergeRequest": None, "author": {"login": author},
        "labels": {"pageInfo": {"hasNextPage": False}, "nodes": []},
        "files": {"nodes": [{"path": path}]},
        "comments": {"nodes": []},
        "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
    }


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

    def test_zero_open_issues_skips_graphql_and_patch(self):
        repo = {"name": "empty", "private": False, "open_issues_count": 0, "default_branch": "main"}
        with patch.object(automerge, "gql") as mock_gql, patch.object(automerge, "gh_request") as mock_req:
            automerge.process_repo("tok", "edithatogo", repo, True, _empty_stats())
        mock_gql.assert_not_called()
        mock_req.assert_not_called()

    def test_private_repo_skips_dependabot_rebase_and_redundant_patch_when_allowed(self):
        calls = []

        def fake_req(url, token, method="GET", payload=None):
            calls.append((method, url, payload))
            return {}

        def fake_gql(token, query, variables=None):
            if "pullRequests" in query:
                return {
                    "repository": {
                        "autoMergeAllowed": True,
                        "pullRequests": {
                            "nodes": [
                                _pr_node(1, "dependabot[bot]", mergeable="CONFLICTING", merge_state="DIRTY", path="pyproject.toml"),
                                _pr_node(2, "renovate[bot]", mergeable="MERGEABLE", merge_state="CLEAN", path="package.json"),
                            ]
                        },
                    }
                }
            return {}

        stats = _empty_stats()
        repo = {"name": "priv", "private": True, "open_issues_count": 2, "default_branch": "main"}
        with patch.object(automerge, "gh_request", side_effect=fake_req), \
                patch.object(automerge, "gql", side_effect=fake_gql):
            automerge.process_repo("tok", "edithatogo", repo, True, stats, skip_private_rebases=True)
        self.assertEqual(stats["rebases_triggered"], 0)
        self.assertEqual(stats["auto_merge_enabled_repos"], 0)
        self.assertEqual(stats["merged"], 1)
        self.assertFalse(any(m == "PATCH" for m, _, _ in calls))
        self.assertFalse(any(u.endswith("/issues/1/comments") for _, u, _ in calls))
        self.assertTrue(any(u.endswith("/pulls/2/merge") for _, u, _ in calls))

    def test_private_repo_identifiers_are_redacted_in_logs(self):
        buf = io.StringIO()
        repo = {"name": "secret-project", "private": True, "open_issues_count": 1, "default_branch": "main"}
        gql_resp = {"repository": {"autoMergeAllowed": False, "pullRequests": {"nodes": [_pr_node(1, "renovate[bot]")]}}}
        with patch.object(automerge, "gql", return_value=gql_resp), redirect_stdout(buf):
            automerge.process_repo("tok", "edithatogo", repo, False, _empty_stats())
        out = buf.getvalue()
        self.assertIn("edithatogo/[private]", out)
        self.assertNotIn("secret-project", out)

    def test_rate_limit_stops_sweep_without_leaking_private_name(self):
        seen = []

        def fake_process(token, owner, repo, apply_mode, stats, skip_private_rebases=True, update_behind=False):
            seen.append(repo["name"])
            raise RuntimeError("GraphQL errors: [{'type': 'RATE_LIMITED', 'message': 'API rate limit exceeded'}]")

        repos = [
            {"name": "secret-1", "private": True},
            {"name": "pub-2", "private": False},
        ]
        err = io.StringIO()
        with patch.dict(os.environ, {"GH_TOKEN": "tok", "PR_OWNER": "edithatogo", "INCLUDE_PRIVATE": "true"}), \
                patch.object(automerge, "list_repos", return_value=repos), \
                patch.object(automerge, "process_repo", side_effect=fake_process), \
                redirect_stderr(err), redirect_stdout(io.StringIO()):
            automerge.main()
        self.assertEqual(seen, ["secret-1"])
        self.assertIn("edithatogo/[private]", err.getvalue())
        self.assertNotIn("secret-1", err.getvalue())
        self.assertIn("rate limit", err.getvalue().lower())

    def test_trusted_bot_pr_merges_when_base_ref_oid_lags_main_tip(self):
        pr = _pr_node(7, "renovate[bot]", mergeable="MERGEABLE", merge_state="CLEAN")
        pr["baseRefOid"] = "b" * 40
        pr["baseRef"]["target"]["oid"] = "c" * 40
        calls = []

        def fake_req(url, token, method="GET", payload=None):
            calls.append((method, url, payload))
            return {}

        stats = _empty_stats()
        repo = {"name": "lag-repo", "private": False, "open_issues_count": 1, "default_branch": "main"}
        with patch.object(automerge, "gh_request", side_effect=fake_req), \
                patch.object(automerge, "gql", return_value={"repository": {"autoMergeAllowed": True, "pullRequests": {"nodes": [pr]}}}):
            automerge.process_repo("tok", "edithatogo", repo, True, stats)
        self.assertEqual(stats["merged"], 1)
        self.assertTrue(any(m == "PUT" and u.endswith("/pulls/7/merge") for m, u, _ in calls))

    def test_behind_pr_updates_branch_when_enabled(self):
        pr = _pr_node(2, "renovate[bot]", mergeable="MERGEABLE", merge_state="BEHIND")
        pr["baseRefOid"] = "b" * 40
        pr["baseRef"]["target"]["oid"] = "c" * 40
        calls = []

        def fake_req(url, token, method="GET", payload=None):
            calls.append((method, url, payload))
            return {}

        stats = _empty_stats()
        repo = {"name": "behind-repo", "private": False, "open_issues_count": 1, "default_branch": "main"}
        with patch.object(automerge, "gh_request", side_effect=fake_req), \
                patch.object(automerge, "gql", return_value={"repository": {"autoMergeAllowed": True, "pullRequests": {"nodes": [pr]}}}):
            automerge.process_repo("tok", "edithatogo", repo, True, stats, update_behind=True)
        self.assertEqual(stats["branches_updated"], 1)
        self.assertEqual(stats["merged"], 0)
        self.assertTrue(any(m == "PUT" and u.endswith("/pulls/2/update-branch") and p == {"expected_head_sha": "a" * 40} for m, u, p in calls))
        self.assertFalse(any(u.endswith("/pulls/2/merge") for _, u, _ in calls))

        # Private repo with skip_private_rebases=True must NOT call update-branch.
        priv_calls = []
        priv_stats = _empty_stats()
        priv_repo = {"name": "priv-behind", "private": True, "open_issues_count": 1, "default_branch": "main"}
        with patch.object(automerge, "gh_request", side_effect=lambda u, t, method="GET", payload=None: priv_calls.append((method, u)) or {}), \
                patch.object(automerge, "gql", return_value={"repository": {"autoMergeAllowed": True, "pullRequests": {"nodes": [pr]}}}):
            automerge.process_repo("tok", "edithatogo", priv_repo, True, priv_stats, skip_private_rebases=True, update_behind=True)
        self.assertEqual(priv_stats["branches_updated"], 0)
        self.assertFalse(any(u.endswith("/update-branch") for _, u in priv_calls))

    def test_gh_request_retries_once_on_http_502(self):
        import urllib.error

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"ok": true}'

        err = urllib.error.HTTPError("https://api.github.com/graphql", 502, "Bad Gateway", {}, io.BytesIO(b"<html>502</html>"))
        with patch.object(automerge.urllib.request, "urlopen", side_effect=[err, FakeResp()]) as mock_open, \
                patch.object(automerge.time, "sleep") as mock_sleep:
            res = automerge.gh_request("https://api.github.com/graphql", "tok", method="POST", payload={"query": "{}"})
        self.assertEqual(res, {"ok": True})
        self.assertEqual(mock_open.call_count, 2)
        mock_sleep.assert_called_once_with(2)

    def test_already_approved_pr_skips_redundant_review_post(self):
        for variant in ("reviewDecision", "latestReviews"):
            pr = _pr_node(9, "renovate[bot]", mergeable="MERGEABLE", merge_state="CLEAN")
            if variant == "reviewDecision":
                pr["reviewDecision"] = "APPROVED"
            else:
                pr["latestReviews"] = {
                    "nodes": [{"state": "APPROVED", "author": {"login": "edithatogo"}, "commit": {"oid": "a" * 40}}]
                }
            calls = []

            def fake_req(url, token, method="GET", payload=None):
                calls.append((method, url, payload))
                return {}

            stats = _empty_stats()
            repo = {"name": "approved-repo", "private": False, "open_issues_count": 1, "default_branch": "main"}
            with patch.object(automerge, "gh_request", side_effect=fake_req), \
                    patch.object(automerge, "gql", return_value={"repository": {"autoMergeAllowed": True, "pullRequests": {"nodes": [pr]}}}):
                automerge.process_repo("tok", "edithatogo", repo, True, stats)
            self.assertEqual(stats["approved"], 0, variant)
            self.assertEqual(stats["merged"], 1, variant)
            self.assertFalse(any(u.endswith("/reviews") for _, u, _ in calls), variant)

    def test_dep_update_info_matches_renovate_and_unprefixed_dependabot_and_skips_groups(self):
        ren = _pr_node(900, "renovate[bot]", path="pyproject.toml")
        ren["title"] = "fix(deps): update dependency pypdf to v7 [security]"
        dep = _pr_node(899, "dependabot[bot]", path="pyproject.toml")
        dep["title"] = "chore(deps): bump pypdf from 6.21.4 to 7.2.0"
        unpref = _pr_node(1526, "dependabot[bot]", path=".github/workflows/ci.yml")
        unpref["title"] = "Bump actions/download-artifact from 7.0.0 to 7.1.0"
        grp = _pr_node(442, "dependabot[bot]", path="package.json")
        grp["title"] = "Bump the npm_and_yarn group across 2 directories"
        meta = _pr_node(195, "renovate[bot]", path="Cargo.toml")
        meta["title"] = "fix(deps): update all non-major dependencies"

        ren_key, ren_ver = automerge.dep_update_info(ren)
        dep_key, dep_ver = automerge.dep_update_info(dep)
        self.assertEqual(ren_key, dep_key)
        self.assertEqual((ren_ver, dep_ver), ("7", "7.2.0"))
        self.assertEqual(automerge.dep_update_info(unpref), (("actions/download-artifact", "main", (".github/workflows",)), "7.1.0"))
        self.assertIsNone(automerge.dep_update_info(grp))
        self.assertIsNone(automerge.dep_update_info(meta))

    def test_duplicate_dependabot_pr_closed_when_superseded_by_renovate(self):
        ren = _pr_node(900, "renovate[bot]", path="pyproject.toml", merge_state="BLOCKED")
        ren["title"] = "fix(deps): update dependency pypdf to v7 [security]"
        dep = _pr_node(899, "dependabot[bot]", path="pyproject.toml", merge_state="BLOCKED")
        dep["title"] = "chore(deps): bump pypdf from 6.21.4 to 7.2.0"
        calls = []

        def fake_req(url, token, method="GET", payload=None):
            calls.append((method, url, payload))
            return {}

        stats = _empty_stats()
        repo = {"name": "dup-repo", "private": False, "open_issues_count": 2, "default_branch": "main"}
        with patch.object(automerge, "gh_request", side_effect=fake_req), \
                patch.object(automerge, "gql", return_value={"repository": {"autoMergeAllowed": True, "pullRequests": {"nodes": [ren, dep]}}}):
            automerge.process_repo("tok", "edithatogo", repo, True, stats)
        self.assertEqual(stats["superseded_closed"], 1)
        self.assertTrue(any(m == "PATCH" and u.endswith("/pulls/899") and p == {"state": "closed"} for m, u, p in calls))


if __name__ == "__main__":
    unittest.main()
