"""Unit and workflow-contract tests for scripts/managed_remediation_canary.py."""

from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import managed_remediation_canary as mrc  # noqa: E402

REPO = "edithatogo/repository-standards"
REPO_ID = 1318044577
BASE_SHA = "a" * 40
COMMIT_SHA = "b" * 40
BLOB_SHA = "c" * 40
WORKFLOW_PATH = ROOT / ".github/workflows/managed-remediation.yml"


class FakeGitHub:
    def __init__(self, *, repo_meta: dict | None = None, base_sha: str = BASE_SHA) -> None:
        self.meta = repo_meta or {
            "id": REPO_ID,
            "full_name": REPO,
            "owner": {"login": "edithatogo"},
            "private": False,
            "archived": False,
            "fork": False,
            "default_branch": "main",
        }
        self.refs: dict[str, str] = {"main": base_sha}
        self.commits: dict[str, dict] = {}
        self.files: dict[tuple[str, str], dict] = {}
        self.prs: dict[int, dict] = {}
        self.calls: list[tuple[str, str, dict | None]] = []
        self.fail_on: dict[tuple[str, str], str] = {}
        self._next_pr = 10

    def request(self, method: str, path: str, payload=None, *, allow_404: bool = False):  # noqa: ANN001
        self.calls.append((method, path, payload))
        for (fm, fp), err in self.fail_on.items():
            if method == fm and fp in path:
                raise mrc.CanaryError(err)

        if method == "GET" and path == f"/repos/{REPO}":
            return 200, self.meta
        if method == "GET" and path.startswith(f"/repos/{REPO}/git/ref/heads/"):
            branch = path.split("/git/ref/heads/", 1)[1]
            if branch in self.refs:
                return 200, {"ref": f"refs/heads/{branch}", "object": {"type": "commit", "sha": self.refs[branch]}}
            if allow_404:
                return 404, None
            raise mrc.CanaryError("github_http_404")
        if method == "GET" and path.startswith(f"/repos/{REPO}/git/commits/"):
            sha = path.split("/git/commits/", 1)[1]
            if sha in self.commits:
                return 200, self.commits[sha]
            raise mrc.CanaryError("github_http_404")
        if method == "POST" and path == f"/repos/{REPO}/git/refs":
            assert payload is not None
            branch = payload["ref"].removeprefix("refs/heads/")
            self.refs[branch] = payload["sha"]
            return 201, {"ref": payload["ref"], "object": {"type": "commit", "sha": payload["sha"]}}
        if method == "DELETE" and path.startswith(f"/repos/{REPO}/git/refs/heads/"):
            branch = path.split("/git/refs/heads/", 1)[1]
            self.refs.pop(branch, None)
            return 204, None
        if method == "GET" and path.startswith(f"/repos/{REPO}/contents/"):
            rel, _, query = path.split("/contents/", 1)[1].partition("?")
            ref = query.removeprefix("ref=") if query.startswith("ref=") else "main"
            key = (ref, rel)
            if key in self.files:
                return 200, self.files[key]
            if allow_404:
                return 404, None
            raise mrc.CanaryError("github_http_404")
        if method == "PUT" and path.startswith(f"/repos/{REPO}/contents/"):
            assert payload is not None
            rel = path.split("/contents/", 1)[1]
            branch = payload["branch"]
            parent = self.refs[branch]
            self.refs[branch] = COMMIT_SHA
            self.commits[COMMIT_SHA] = {
                "sha": COMMIT_SHA,
                "message": payload["message"],
                "parents": [{"sha": parent}],
            }
            self.files[(COMMIT_SHA, rel)] = {
                "sha": BLOB_SHA,
                "encoding": "base64",
                "content": payload["content"] + "\n",
            }
            return 201, {"commit": {"sha": COMMIT_SHA}, "content": {"sha": BLOB_SHA}}
        if method == "GET" and path.startswith(f"/repos/{REPO}/pulls?state=open"):
            return 200, [p for p in self.prs.values() if p["state"] == "open"]
        if method == "POST" and path == f"/repos/{REPO}/pulls":
            assert payload is not None
            num = self._next_pr
            self._next_pr += 1
            head_branch = payload["head"]
            pr = {
                "number": num,
                "state": "open",
                "merged": False,
                "merged_at": None,
                "draft": payload["draft"],
                "body": payload["body"],
                "html_url": f"https://github.com/{REPO}/pull/{num}",
                "head": {"ref": head_branch, "sha": self.refs[head_branch], "repo": {"id": REPO_ID}},
                "base": {"ref": payload["base"]},
            }
            self.prs[num] = pr
            return 201, pr
        if method == "GET" and re.fullmatch(rf"/repos/{REPO}/pulls/\d+", path):
            num = int(path.rsplit("/", 1)[1])
            if num in self.prs:
                return 200, self.prs[num]
            raise mrc.CanaryError("github_http_404")
        if method == "PATCH" and re.fullmatch(rf"/repos/{REPO}/pulls/\d+", path):
            assert payload is not None
            num = int(path.rsplit("/", 1)[1])
            self.prs[num]["state"] = payload["state"]
            return 200, self.prs[num]
        raise AssertionError(f"Unexpected call: {method} {path}")


class ManagedRemediationCanaryTests(unittest.TestCase):
    def test_apply_dry_run_makes_no_mutations_and_is_deterministic(self) -> None:
        gh = FakeGitHub()
        r1 = mrc.apply_canary(gh.request, repository=REPO, expected_base_sha=BASE_SHA, dry_run=True)
        r2 = mrc.apply_canary(gh.request, repository=REPO, expected_base_sha=BASE_SHA, dry_run=True)
        self.assertEqual(r1, r2)
        self.assertEqual(r1["outcome"], "dry_run")
        self.assertIsNone(r1["pr_number"])
        self.assertTrue(r1["draft"])
        self.assertFalse(r1["automerge_eligible"])
        self.assertFalse(r1["write_authorized"])
        self.assertEqual({m for m, _, _ in gh.calls}, {"GET"})
        pulls_call = next(p for m, p, _ in gh.calls if m == "GET" and "/pulls?" in p)
        self.assertIn("head=edithatogo%3A", pulls_call)

    def test_apply_and_rollback_roundtrip(self) -> None:
        gh = FakeGitHub()
        receipt = mrc.apply_canary(gh.request, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(receipt["outcome"], "canary_pr_opened")
        self.assertEqual(receipt["pr_number"], 10)
        self.assertTrue(receipt["branch"].startswith(mrc.BRANCH_PREFIX))
        self.assertTrue(receipt["draft"])
        self.assertTrue(receipt["write_authorized"])
        self.assertFalse(receipt["automerge_eligible"])
        self.assertIn(receipt["marker"], gh.prs[10]["body"])
        expected_bytes = mrc.build_canary_payload(
            repository=REPO,
            repository_id=REPO_ID,
            base_branch="main",
            base_sha=BASE_SHA,
            path=mrc.DEFAULT_CANARY_PATH,
            operation_key=receipt["operation_key"],
        )
        self.assertEqual(receipt["content_sha256"], hashlib.sha256(expected_bytes).hexdigest())

        rb = mrc.rollback_canary(
            gh.request,
            repository=REPO,
            pr_number=receipt["pr_number"],
            expected_head_sha=COMMIT_SHA,
        )
        self.assertEqual(rb["outcome"], "canary_rolled_back")
        self.assertTrue(rb["pr_closed"])
        self.assertTrue(rb["branch_deleted"])
        self.assertNotIn(receipt["branch"], gh.refs)
        self.assertEqual(gh.prs[10]["state"], "closed")

    def test_apply_allow_update_requires_matching_blob_sha(self) -> None:
        gh = FakeGitHub()
        gh.files[(BASE_SHA, mrc.DEFAULT_CANARY_PATH)] = {"sha": BLOB_SHA}
        with self.assertRaisesRegex(mrc.CanaryError, "^expected_blob_sha_without_allow_update$"):
            mrc.apply_canary(gh.request, repository=REPO, expected_base_sha=BASE_SHA, expected_blob_sha=BLOB_SHA)
        with self.assertRaisesRegex(mrc.CanaryError, "^existing_blob_sha_mismatch$"):
            mrc.apply_canary(
                gh.request,
                repository=REPO,
                expected_base_sha=BASE_SHA,
                allow_update=True,
                expected_blob_sha="f" * 40,
            )
        ok = mrc.apply_canary(
            gh.request,
            repository=REPO,
            expected_base_sha=BASE_SHA,
            allow_update=True,
            expected_blob_sha=BLOB_SHA,
        )
        self.assertEqual(ok["outcome"], "canary_pr_opened")

    def test_apply_rolls_back_branch_and_reports_incomplete_cleanup(self) -> None:
        gh1 = FakeGitHub()
        gh1.fail_on[("PUT", "/contents/")] = "github_http_500"
        res1 = mrc.apply_canary(gh1.request, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res1["outcome"], "rolled_back_on_commit_error")
        self.assertTrue(res1["rollback_branch_deleted"])
        self.assertEqual(res1["error_detail"], "github_http_500")
        self.assertEqual(list(gh1.refs), ["main"])

        gh2 = FakeGitHub()
        gh2.fail_on[("POST", "/pulls")] = "github_http_422"
        res2 = mrc.apply_canary(gh2.request, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res2["outcome"], "rolled_back_on_pr_error")
        self.assertTrue(res2["rollback_branch_deleted"])
        self.assertEqual(res2["error_detail"], "github_http_422")
        self.assertEqual(list(gh2.refs), ["main"])

        gh3 = FakeGitHub()
        gh3.fail_on[("PUT", "/contents/")] = "github_http_502"
        gh3.fail_on[("DELETE", "/git/refs/heads/")] = "github_transport_error"
        res3 = mrc.apply_canary(gh3.request, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res3["outcome"], "commit_error_rollback_incomplete")
        self.assertFalse(res3["rollback_branch_deleted"])
        self.assertEqual(res3["rollback_error"], "github_transport_error")
        self.assertIn(res3["branch"], gh3.refs)

        # Ambiguous POST /git/refs timeout where server actually created the ref at base_sha.
        gh4 = FakeGitHub()
        key4 = mrc.build_canary_key(REPO, "main", BASE_SHA, mrc.DEFAULT_CANARY_PATH)
        branch4 = f"{mrc.BRANCH_PREFIX}{key4}"

        def timeout_after_create(method: str, path: str, payload=None, *, allow_404: bool = False):  # noqa: ANN001
            if method == "POST" and path == f"/repos/{REPO}/git/refs":
                gh4.refs[branch4] = BASE_SHA
                raise mrc.CanaryError("github_transport_error")
            return gh4.request(method, path, payload, allow_404=allow_404)

        res4 = mrc.apply_canary(timeout_after_create, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res4["outcome"], "rolled_back_on_branch_create_error")
        self.assertEqual(res4["branch"], branch4)
        self.assertTrue(res4["rollback_branch_deleted"])
        self.assertEqual(res4["error_detail"], "github_transport_error")
        self.assertNotIn(branch4, gh4.refs)

        # Ambiguous POST /git/refs timeout where ref was confirmed absent (safe to retry).
        gh5 = FakeGitHub()
        gh5.fail_on[("POST", "/git/refs")] = "github_transport_error"
        res5 = mrc.apply_canary(gh5.request, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res5["outcome"], "branch_create_failed")
        self.assertFalse(res5["rollback_branch_deleted"])
        self.assertTrue(res5["rollback_branch_absent"])
        self.assertEqual(res5["error_detail"], "github_transport_error")

        # Ambiguous POST /git/refs failure where ref exists at a drifted SHA (never deleted).
        gh6 = FakeGitHub()
        def timeout_with_drifted_ref(method: str, path: str, payload=None, *, allow_404: bool = False):  # noqa: ANN001
            if method == "POST" and path == f"/repos/{REPO}/git/refs":
                gh6.refs[branch4] = "f" * 40
                raise mrc.CanaryError("github_transport_error")
            return gh6.request(method, path, payload, allow_404=allow_404)

        res6 = mrc.apply_canary(timeout_with_drifted_ref, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res6["outcome"], "branch_create_error_rollback_incomplete")
        self.assertFalse(res6["rollback_branch_deleted"])
        self.assertEqual(res6["rollback_error"], "canary_ref_drifted")
        self.assertIn(branch4, gh6.refs)

        # Ambiguous PUT /contents/ timeout where server committed our exact deterministic canary commit.
        gh7 = FakeGitHub()

        def timeout_after_put(method: str, path: str, payload=None, *, allow_404: bool = False):  # noqa: ANN001
            if method == "PUT" and "/contents/" in path:
                gh7.request(method, path, payload, allow_404=allow_404)
                raise mrc.CanaryError("github_transport_error")
            return gh7.request(method, path, payload, allow_404=allow_404)

        res7 = mrc.apply_canary(timeout_after_put, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res7["outcome"], "rolled_back_on_commit_error")
        self.assertTrue(res7["rollback_branch_deleted"])
        self.assertEqual(res7["commit_sha"], COMMIT_SHA)
        self.assertEqual(res7["error_detail"], "github_transport_error")
        self.assertNotIn(branch4, gh7.refs)

        # Ambiguous PUT /contents/ timeout where live commit message/content does not match (never deleted).
        gh8 = FakeGitHub()

        def timeout_after_foreign_put(method: str, path: str, payload=None, *, allow_404: bool = False):  # noqa: ANN001
            if method == "PUT" and "/contents/" in path:
                gh8.request(method, path, {**payload, "message": "unrelated commit"}, allow_404=allow_404)
                raise mrc.CanaryError("github_transport_error")
            return gh8.request(method, path, payload, allow_404=allow_404)

        res8 = mrc.apply_canary(timeout_after_foreign_put, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res8["outcome"], "commit_error_rollback_incomplete")
        self.assertFalse(res8["rollback_branch_deleted"])
        self.assertEqual(res8["rollback_error"], "canary_ref_drifted")
        self.assertIn(branch4, gh8.refs)

        # Ambiguous POST /pulls timeout where GitHub created the draft PR (reconciled without deleting branch).
        gh9 = FakeGitHub()

        def timeout_after_pr_create(method: str, path: str, payload=None, *, allow_404: bool = False):  # noqa: ANN001
            if method == "POST" and path == f"/repos/{REPO}/pulls":
                gh9.request(method, path, payload, allow_404=allow_404)
                raise mrc.CanaryError("github_transport_error")
            return gh9.request(method, path, payload, allow_404=allow_404)

        res9 = mrc.apply_canary(timeout_after_pr_create, repository=REPO, expected_base_sha=BASE_SHA)
        self.assertEqual(res9["outcome"], "canary_pr_opened")
        self.assertTrue(res9["reconciled_after_error"])
        self.assertEqual(res9["pr_number"], 10)
        self.assertIn(branch4, gh9.refs)

    def test_apply_fails_closed_on_policy_and_conflict_violations(self) -> None:
        for field, value, err in (
            ("private", True, "private_repo_refused"),
            ("archived", True, "archived_repo_refused"),
            ("fork", True, "fork_repo_refused"),
            ("owner", {"login": "other"}, "repo_owner_mismatch"),
        ):
            with self.subTest(field=field):
                meta = {
                    "id": REPO_ID,
                    "full_name": REPO,
                    "owner": {"login": "edithatogo"},
                    "private": False,
                    "archived": False,
                    "fork": False,
                    "default_branch": "main",
                }
                meta[field] = value
                gh = FakeGitHub(repo_meta=meta)
                with self.assertRaisesRegex(mrc.CanaryError, f"^{err}$"):
                    mrc.apply_canary(gh.request, repository=REPO, expected_base_sha=BASE_SHA)

        # Stale base SHA.
        gh_stale = FakeGitHub(base_sha="d" * 40)
        with self.assertRaisesRegex(mrc.CanaryError, "^base_sha_mismatch$"):
            mrc.apply_canary(gh_stale.request, repository=REPO, expected_base_sha=BASE_SHA)

        # Unsafe paths rejected before any API call.
        for bad_path in ("../x.json", ".github/workflows/ci.yml", "privacy/data.json", "/etc/passwd"):
            gh_path = FakeGitHub()
            with self.assertRaisesRegex(mrc.CanaryError, "^invalid_canary_path$"):
                mrc.apply_canary(gh_path.request, repository=REPO, expected_base_sha=BASE_SHA, path=bad_path)
            self.assertEqual(gh_path.calls, [])

        # Existing branch and existing file refused.
        gh_dup = FakeGitHub()
        key = mrc.build_canary_key(REPO, "main", BASE_SHA, mrc.DEFAULT_CANARY_PATH)
        gh_dup.refs[f"{mrc.BRANCH_PREFIX}{key}"] = BASE_SHA
        with self.assertRaisesRegex(mrc.CanaryError, "^canary_branch_already_exists$"):
            mrc.apply_canary(gh_dup.request, repository=REPO, expected_base_sha=BASE_SHA)

        gh_file = FakeGitHub()
        gh_file.files[(BASE_SHA, mrc.DEFAULT_CANARY_PATH)] = {"sha": BLOB_SHA}
        with self.assertRaisesRegex(mrc.CanaryError, "^canary_path_already_exists$"):
            mrc.apply_canary(gh_file.request, repository=REPO, expected_base_sha=BASE_SHA)

    def test_rollback_fails_closed_on_foreign_merged_unmarked_or_drifted_pr(self) -> None:
        gh = FakeGitHub()
        applied = mrc.apply_canary(gh.request, repository=REPO, expected_base_sha=BASE_SHA)
        branch = applied["branch"]

        # Fork PR refused.
        gh.prs[10]["head"]["repo"]["id"] = 999
        with self.assertRaisesRegex(mrc.CanaryError, "^canary_pr_fork_refused$"):
            mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        gh.prs[10]["head"]["repo"]["id"] = REPO_ID

        # Merged or missing merged field refused.
        gh.prs[10]["merged"] = True
        with self.assertRaisesRegex(mrc.CanaryError, "^cannot_rollback_merged_pr$"):
            mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        del gh.prs[10]["merged"]
        with self.assertRaisesRegex(mrc.CanaryError, "^cannot_rollback_merged_pr$"):
            mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        gh.prs[10]["merged"] = False

        # Unexpected state refused.
        gh.prs[10]["state"] = "unknown"
        with self.assertRaisesRegex(mrc.CanaryError, "^canary_pr_state_invalid$"):
            mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        gh.prs[10]["state"] = "open"

        # Wrong branch prefix refused.
        gh.prs[10]["head"]["ref"] = "main"
        with self.assertRaisesRegex(mrc.CanaryError, "^canary_branch_prefix_mismatch$"):
            mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        gh.prs[10]["head"]["ref"] = branch

        # Missing marker refused.
        saved_body = gh.prs[10]["body"]
        gh.prs[10]["body"] = "no marker here"
        with self.assertRaisesRegex(mrc.CanaryError, "^canary_marker_mismatch$"):
            mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        gh.prs[10]["body"] = saved_body

        # Drifted live ref returns rollback_incomplete preserving partial receipt without deleting branch.
        gh.refs[branch] = "e" * 40
        partial = mrc.rollback_canary(gh.request, repository=REPO, pr_number=10)
        self.assertEqual(partial["outcome"], "rollback_incomplete")
        self.assertEqual(partial["error"], "canary_ref_drifted")
        self.assertTrue(partial["pr_closed"])
        self.assertFalse(partial["branch_deleted"])
        self.assertEqual(partial["branch"], branch)
        self.assertIn(branch, gh.refs)

    def test_github_client_rejects_bad_paths_and_redirects(self) -> None:
        client = mrc.GitHubClient("tok")
        with self.assertRaisesRegex(mrc.CanaryError, "^invalid_api_path$"):
            client.request("GET", "/user/repos")
        opener = mrc._NoRedirect()
        with self.assertRaisesRegex(mrc.CanaryError, "^http_redirect_refused$"):
            opener.redirect_request(None, None, 302, "Found", {}, "https://evil.invalid/")

    def test_cli_refuses_missing_or_whitespace_token_for_live_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "receipt.json"
            for tok in ("", "   \t"):
                buf = io.StringIO()
                with (
                    patch.dict("os.environ", {"GH_TOKEN": tok, "GITHUB_TOKEN": ""}, clear=False),
                    redirect_stdout(buf),
                ):
                    rc = mrc.main(["apply", "--repo", REPO, "--expected-base-sha", BASE_SHA, "--output", str(out)])
                self.assertEqual(rc, 2)
                self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["reason"], "missing_token")


class ManagedRemediationWorkflowContractTests(unittest.TestCase):
    def test_canary_apply_job_permissions_pins_and_injection_safety(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        wf = yaml.safe_load(raw)
        on_section = wf.get("on", wf.get(True))
        options = on_section["workflow_dispatch"]["inputs"]["mode"]["options"]
        self.assertIn("canary_apply", options)
        self.assertIn("canary_rollback", options)
        self.assertEqual(wf["permissions"], {"contents": "read"})
        job = wf["jobs"]["canary-apply"]
        self.assertEqual(job["permissions"], {"contents": "write", "pull-requests": "write"})
        self.assertIn("github.ref == 'refs/heads/main'", job["if"])
        self.assertIn("github.run_attempt == 1", job["if"])
        self.assertIn("inputs.apply == true", job["if"])
        checkout = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@"))
        self.assertIs(checkout["with"]["persist-credentials"], False)
        for match in re.finditer(r"^\s*-?\s*uses:\s*([^\s#]+)", raw, re.MULTILINE):
            self.assertRegex(match.group(1), r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")
        run_text = next(s["run"] for s in job["steps"] if s.get("name") == "Execute bounded canary PR create or rollback")
        self.assertNotIn("${{", run_text)
        self.assertIn("scripts/managed_remediation_canary.py", run_text)
        self.assertIn('--expected-base-sha="$EXPECTED_BASE_SHA"', run_text)
        self.assertIn('--pr-number="$CANARY_PR_NUMBER"', run_text)
        self.assertIn('--expected-head-sha="$EXPECTED_HEAD_SHA"', run_text)
        self.assertIn("cross_repo_token_scope_refused", run_text)
        self.assertIn("elif [[ \"$CANARY_MODE\" == \"canary_rollback\" ]]", run_text)


if __name__ == "__main__":
    unittest.main()
