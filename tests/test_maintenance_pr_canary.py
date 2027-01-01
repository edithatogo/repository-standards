"""Publisher admission and remote readback tests; no network or model execution."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import maintenance_pr_canary as canary


class FakeAPI:
    def __init__(self, base):
        self.base = base
        self.head = ""
        self.tree = ""
        self.prs = []
        self.verified = True
        self.repo = {"id": 1318044577, "full_name": "edithatogo/repository-standards",
                     "owner": {"id": 15080672, "login": "edithatogo"}, "private": False,
                     "fork": False, "archived": False, "disabled": False, "default_branch": "main"}

    def request_json(self, method, path):
        if method != "GET":
            raise AssertionError("The admission/readback adapter must never mutate GitHub")
        prefix = "/repos/edithatogo/repository-standards"
        if path == prefix:
            return copy.deepcopy(self.repo)
        if path == prefix + "/git/ref/heads/main":
            return {"object": {"sha": self.base}}
        if "/git/matching-refs/heads/" in path:
            return [{"ref": "refs/heads/" + canary.BRANCH, "object": {"sha": self.head}}] if self.head else []
        if "/pulls?" in path:
            return copy.deepcopy(self.prs)
        if path == prefix + "/commits/" + self.head:
            return {"sha": self.head, "author": {"login": "github-actions[bot]"},
                    "commit": {"tree": {"sha": self.tree}, "message": canary.COMMIT_MESSAGE,
                               "verification": {"verified": self.verified}}}
        raise AssertionError(path)

    def publish(self, tree, head="a" * 40):
        self.tree, self.head = tree, head
        self.prs = [{"number": 903, "state": "open", "body": canary.MARKER,
                     "user": {"login": "github-actions[bot]"},
                     "head": {"sha": head, "ref": canary.BRANCH, "repo": {"id": 1318044577}},
                     "base": {"ref": "main", "repo": {"id": 1318044577}}}]


class MaintenancePRCanaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Canary test")
        self.git("config", "user.email", "canary@example.invalid")
        (self.root / "README.md").write_text("# Fixture repository\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.api = FakeAPI(self.base)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def prepare(self, revision="v1"):
        return canary.prepare(self.root, self.api, revision=revision, source_sha=self.base)

    def test_prepares_exact_single_path_and_binds_the_complete_candidate_tree(self):
        receipt = self.prepare()
        self.assertTrue(receipt["publish"])
        self.assertEqual(receipt["allowed_paths"], ["docs/maintenance-publisher-canary.md"])
        self.assertEqual(receipt["candidate_tree"], self.git("write-tree"))
        self.assertEqual(receipt["base_sha"], self.base)
        self.assertEqual(receipt["source_sha"], self.base)
        self.assertEqual(receipt["token_kind"], "GITHUB_TOKEN")
        self.assertFalse(receipt["automatic_checks_verified"])
        canary.check(self.root, self.api, receipt)

    def test_refuses_dirty_source_and_wrong_repository_before_writing(self):
        (self.root / "unrelated.txt").write_text("keep\n")
        with self.assertRaisesRegex(canary.CanaryError, "dirty_source"):
            self.prepare()
        self.assertFalse((self.root / canary.DOC_PATH).exists())
        (self.root / "unrelated.txt").unlink()
        for key, value in (("id", 12), ("private", True), ("fork", True), ("archived", True), ("disabled", True)):
            with self.subTest(key=key):
                original = self.api.repo[key]
                self.api.repo[key] = value
                with self.assertRaisesRegex(canary.CanaryError, "repository_identity"):
                    self.prepare()
                self.api.repo[key] = original

    def test_unknown_revision_and_stale_source_are_rejected_before_writes(self):
        with self.assertRaisesRegex(canary.CanaryError, "revision"):
            self.prepare("v99")
        self.api.base = "b" * 40
        with self.assertRaisesRegex(canary.CanaryError, "source_base_moved"):
            self.prepare()
        self.assertFalse((self.root / canary.DOC_PATH).exists())

    def test_incorrect_bytes_extra_path_and_symlink_cannot_pass_admission(self):
        receipt = self.prepare()
        target = self.root / canary.DOC_PATH
        target.write_text("# Incorrect repair\n")
        with self.assertRaisesRegex(canary.CanaryError, "fixture_bytes"):
            canary.check(self.root, self.api, receipt)
        target.write_bytes(canary.fixture_bytes("v1"))
        (self.root / "extra.txt").write_text("unexpected\n")
        with self.assertRaisesRegex(canary.CanaryError, "candidate_paths"):
            canary.check(self.root, self.api, receipt)
        (self.root / "extra.txt").unlink()
        target.unlink()
        target.symlink_to(self.root / "README.md")
        with self.assertRaisesRegex(canary.CanaryError, "fixture_path"):
            canary.check(self.root, self.api, receipt)

    def test_protected_or_precommitted_extra_changes_are_rejected(self):
        receipt = self.prepare()
        workflow = self.root / ".github/workflows/unexpected.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("name: unauthorized\n")
        with self.assertRaisesRegex(canary.CanaryError, "candidate_paths"):
            canary.check(self.root, self.api, receipt)
        workflow.unlink()
        self.git("commit", "-m", "unexpected local commit")
        with self.assertRaisesRegex(canary.CanaryError, "source_head_moved"):
            canary.check(self.root, self.api, receipt)

    def test_base_or_owned_head_movement_invalidates_admission(self):
        receipt = self.prepare()
        self.api.base = "b" * 40
        with self.assertRaisesRegex(canary.CanaryError, "remote_base_moved"):
            canary.check(self.root, self.api, receipt)
        self.api.base = self.base
        self.api.publish(receipt["candidate_tree"])
        with self.assertRaisesRegex(canary.CanaryError, "remote_head_moved"):
            canary.check(self.root, self.api, receipt)

    def test_existing_branch_and_pr_require_bot_marker_and_exact_identity(self):
        receipt = self.prepare()
        self.api.publish(receipt["candidate_tree"])
        for mutate in (lambda p: p.update(body="foreign PR"),
                       lambda p: p["head"]["repo"].update(id=1),
                       lambda p: p["base"].update(ref="other"),
                       lambda p: p["user"].update(login="other")):
            self.api.publish(receipt["candidate_tree"])
            mutate(self.api.prs[0])
            with self.assertRaisesRegex(canary.CanaryError, "pr_ownership"):
                canary.observe(self.api)
        self.api.publish(receipt["candidate_tree"])
        self.api.prs.append(copy.deepcopy(self.api.prs[0]))
        with self.assertRaisesRegex(canary.CanaryError, "duplicate_pr"):
            canary.observe(self.api)

    def test_verify_rejects_output_mismatch_wrong_tree_and_unsigned_head(self):
        receipt = self.prepare()
        self.api.publish(receipt["candidate_tree"])
        for kwargs, reason in (({"head_sha": "c" * 40}, "action_head_mismatch"),
                               ({"pr_number": "904"}, "action_pr_mismatch"),
                               ({"operation": "closed"}, "action_operation")):
            args = {"head_sha": self.api.head, "pr_number": "903", "operation": "created", "sign_commits": True}
            args.update(kwargs)
            with self.assertRaisesRegex(canary.CanaryError, reason):
                canary.verify(self.api, receipt, **args)
        self.api.tree = "d" * 40
        with self.assertRaisesRegex(canary.CanaryError, "published_tree_mismatch"):
            canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="created", sign_commits=True)
        self.api.tree = receipt["candidate_tree"]
        self.api.verified = False
        with self.assertRaisesRegex(canary.CanaryError, "signature_unverified"):
            canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="created", sign_commits=True)

    def test_replay_advances_head_only_after_verified_readback_and_keeps_one_pr(self):
        receipt = self.prepare()
        self.api.publish(receipt["candidate_tree"])
        first = canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="created", sign_commits=True)
        canary.check(self.root, self.api, receipt, previous=first)
        second = canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="none", sign_commits=True, previous=first)
        self.assertEqual(first["published_head"], second["published_head"])
        self.assertTrue(second["replay_verified"])
        self.api.publish(receipt["candidate_tree"], head="e" * 40)
        with self.assertRaisesRegex(canary.CanaryError, "replay_head_changed"):
            canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="updated", sign_commits=True, previous=first)

    def test_received_fixture_is_no_change_without_action_authority(self):
        self.prepare("v2")
        self.git("commit", "-m", "received fixture")
        self.base = self.git("rev-parse", "HEAD")
        self.api.base = self.base
        receipt = self.prepare("v2")
        self.assertFalse(receipt["publish"])
        self.assertEqual(receipt["status"], "no_change")

    def test_replay_rejects_missing_or_tampered_validation(self):
        receipt = self.prepare()
        self.api.publish(receipt["candidate_tree"])
        first = canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="created", sign_commits=True)
        first["candidate_tree"] = "f" * 40
        with self.assertRaisesRegex(canary.CanaryError, "previous_receipt"):
            canary.check(self.root, self.api, receipt, previous=first)

    def test_receipt_digest_binds_original_bytes(self):
        path = self.root / "receipt.json"
        raw = json.dumps({"status": "prepared"}).encode()
        path.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(canary.read_receipt(path, digest)["status"], "prepared")
        path.write_text('{"status":"publication_verified"}')
        with self.assertRaisesRegex(canary.CanaryError, "receipt_digest_mismatch"):
            canary.read_receipt(path, digest)

    def test_invalid_revision_in_validation_receipt_fails_with_receipt_reason(self):
        receipt = self.prepare()
        for revision in (None, "v99", [], {}):
            with self.subTest(revision=revision), self.assertRaisesRegex(canary.CanaryError, "^validation_receipt$"):
                canary.validate_receipt({**receipt, "revision": revision, "fixture_sha256": ""})

    def test_only_owner_dispatch_on_received_main_admits_the_canary(self):
        env = {"GITHUB_REPOSITORY": "edithatogo/repository-standards", "GITHUB_REPOSITORY_ID": "1318044577",
               "GITHUB_ACTOR_ID": "15080672", "GITHUB_TRIGGERING_ACTOR": "edithatogo",
               "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REF": "refs/heads/main",
               "GITHUB_WORKFLOW_REF": canary.WORKFLOW}
        canary.validate_context(env)
        for key, value in (("GITHUB_EVENT_NAME", "workflow_call"), ("GITHUB_REF", "refs/heads/candidate"),
                           ("GITHUB_ACTOR_ID", "1"), ("GITHUB_WORKFLOW_REF", "foreign workflow"),
                           ("GITHUB_TRIGGERING_ACTOR", "another maintainer")):
            with self.subTest(key=key), self.assertRaisesRegex(canary.CanaryError, "canary_dispatch_context"):
                canary.validate_context({**env, key: value})

    def test_replay_reconstructs_candidate_and_drops_only_the_disposable_local_branch(self):
        receipt = self.prepare()
        local_head = self.git("commit-tree", receipt["candidate_tree"], "-p", self.base, "-m", "unsigned local candidate")
        self.api.publish(receipt["candidate_tree"])
        self.assertNotEqual(local_head, self.api.head)
        first = canary.verify(self.api, receipt, head_sha=self.api.head, pr_number="903", operation="created", sign_commits=True)
        self.git("branch", canary.BRANCH, local_head)
        self.git("branch", canary.BRANCH + "-other")
        self.git("reset", "--hard", self.base)
        canary.check(self.root, self.api, receipt, previous=first)
        self.assertEqual(self.git("write-tree"), receipt["candidate_tree"])
        refs = self.git("for-each-ref", "--format=%(refname)", "refs/heads/").splitlines()
        self.assertNotIn("refs/heads/" + canary.BRANCH, refs)
        self.assertIn("refs/heads/" + canary.BRANCH + "-other", refs)


if __name__ == "__main__":
    unittest.main()
