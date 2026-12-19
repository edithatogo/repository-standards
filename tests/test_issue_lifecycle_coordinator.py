"""Persistent issue continuation with real Git/SQLite and native-shaped GitHub."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import issue_lifecycle as lifecycle
import issue_lifecycle_coordinator as coordinator
import issue_lifecycle_cycle as bridge
import issue_lifecycle_github as github
import maintenance_completion as completion
import remediation_ledger as ledger
import test_conductor_cycle as native_fixtures
import test_issue_lifecycle as issue_fixtures
import test_issue_lifecycle_cycle as cycle_fixtures
import test_issue_lifecycle_github as github_fixtures


def git(root, *arguments):
    return subprocess.check_output(["git", "-C", str(root), *arguments],
                                   stderr=subprocess.PIPE, text=True).strip()


class Provider(github_fixtures.NativeProvider):
    """Observe real fixture objects and native workflow identities; no network."""

    def __init__(self, root, candidate):
        super().__init__()
        self.root, self.candidate = root, candidate
        self.head = self.merge = None
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        if path == completion.ROOT + "/git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": git(self.root, "rev-parse", "HEAD")}}
        if path.startswith(completion.ROOT + "/git/commits/"):
            revision = path.rsplit("/", 1)[1]
            source = self.candidate if revision == self.head else self.root
            return {"sha": revision, "tree": {"sha": git(source, "rev-parse", revision + "^{tree}")}}
        if path.startswith(completion.ROOT + "/git/trees/"):
            tree = path.rsplit("/", 1)[1].split("?", 1)[0]
            try:
                raw = git(self.root, "ls-tree", "-r", tree)
            except subprocess.CalledProcessError:
                raw = git(self.candidate, "ls-tree", "-r", tree)
            entries = []
            for row in raw.splitlines():
                metadata, name = row.split("\t", 1)
                mode, kind, sha = metadata.split()
                entries.append({"path": name, "mode": mode, "type": kind, "sha": sha})
            return {"sha": tree, "truncated": False, "tree": entries}
        if path.startswith(completion.ROOT + "/compare/"):
            first, last = path.rsplit("/", 1)[1].split("...")
            ancestor = git(self.root, "merge-base", first, last)
            return {"status": "identical" if first == last else "ahead" if ancestor == first else "diverged",
                    "base_commit": {"sha": first}, "merge_base_commit": {"sha": ancestor}}
        if path == completion.ROOT + "/pulls/284":
            return deepcopy(self.pr)
        return deepcopy(super().get(path))

    def publish(self, head):
        self.head = head
        repo = {"id": completion.REPO_ID}
        self.pr = {"id": 1284, "number": 284, "state": "open", "merged": False,
                   "body": "Refs #283", "changed_files": 2,
                   "head": {"sha": head, "repo": repo},
                   "base": {"ref": "main", "sha": git(self.root, "rev-parse", "HEAD"), "repo": repo}}
        self.pulls = [self.pr]
        self.files[284] = [{"filename": "value.txt"}, {"filename": "conductor/tracks/demo/plan.md"}]

    def receive(self, merge):
        self.merge = merge
        self.pr.update(state="closed", merged=True, merge_commit_sha=merge)
        self.pulls = []
        self.runs, self.jobs = {}, {}
        repo = {"id": completion.REPO_ID}
        for run_id, phase, revision, key in ((11, "pull_request", self.head, "policy"),
                                             (12, "push", merge, "privacy")):
            workflow, path, names = completion.WORKFLOWS[key]
            self.runs[(phase, revision)] = {"total_count": 1, "workflow_runs": [{
                "id": run_id, "workflow_id": workflow, "path": path, "event": phase,
                "head_sha": revision, "repository": repo, "head_repository": repo,
                "status": "completed", "conclusion": "success", "run_attempt": 1, "run_number": 1,
            }]}
            self.jobs[run_id] = {"total_count": len(names), "jobs": [{
                "id": run_id * 100 + number, "name": name, "run_id": run_id,
                "run_attempt": 1, "head_sha": revision, "status": "completed", "conclusion": "success",
            } for number, name in enumerate(names)]}


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.native = native_fixtures.CycleTests()
        with patch.object(tempfile, "tempdir", str(Path("/tmp").resolve(strict=True))):
            self.native.setUp()
        self.addCleanup(self.native.doCleanups)
        self.directory, self.candidate = self.native.directory, self.native.root
        self.private = self.directory / "private"
        self.private.mkdir(mode=0o700)
        self.root = self.directory / "trusted-main"
        self.policy = {**deepcopy(issue_fixtures.POLICY), "execution_enabled": True, "closure_enabled": True}
        self.native.config["repository"] = completion.REPO
        self.native.manifest["repository"] = completion.REPO
        (self.candidate / "conductor/work-packages.json").write_text(json.dumps(self.native.manifest))
        executable = self.directory / "codex"
        executable.write_text("#!/bin/sh\nexit 1\n")
        executable.chmod(0o755)
        self.native.config["runtime"]["command"] = [str(executable)]
        self.native.save_config()
        git(self.candidate, "remote", "set-url", "origin", "https://github.com/" + completion.REPO + ".git")
        (self.candidate / "profiles").mkdir()
        (self.candidate / lifecycle.POLICY_PATH).write_text(json.dumps(self.policy))
        (self.candidate / lifecycle.ACCEPTANCE_PATH).write_text(json.dumps({"schema_version": 1, "issues": []}))
        self.native.checkpoint()
        subprocess.run(["git", "clone", "--quiet", "--no-local", str(self.candidate), str(self.root)], check=True)
        git(self.root, "checkout", "-q", "-b", "main")
        git(self.root, "config", "user.name", "Coordinator fixture")
        git(self.root, "config", "user.email", "fixture@example.invalid")
        git(self.root, "remote", "set-url", "origin", "https://github.com/" + completion.REPO + ".git")
        self.provider = Provider(self.root, self.candidate)
        self.config_path = self.private / "enrollment.json"
        self.config = {"schema_version": 1, "repository": completion.REPO, "repository_id": completion.REPO_ID,
                       "issue_number": 283, "claimant": "coordinator", "candidate_root": str(self.candidate),
                       "database": str(self.private / "remediation.sqlite"),
                       "cycle_state": str(self.private / "native-state"),
                       "work_item": str(self.private / "work-item.json"), "candidate_pr": None}
        self.adapter = cycle_fixtures.RecordedAdapter(self.native.config)
        self.prepare()
        self.save_config()

    def write_private(self, path, value):
        target = Path(path)
        target.write_text(json.dumps(value))
        target.chmod(0o600)

    def save_config(self):
        self.write_private(self.config_path, self.config)

    def prepare(self):
        snapshot = github.observe_issue(self.provider.get, self.policy, 283)
        proposal = {**issue_fixtures.proposal(), "track": "demo", "package_id": "WP-1", "owned_paths": ["value.txt"],
                    "acceptance": [{"id": "fixture-source", "description": "Receive fixture source only.", "kind": "source"}]}
        base = lifecycle.assess(snapshot, proposal, self.policy, git(self.candidate, "rev-parse", "HEAD"))["work_item"]
        self.item = bridge.prepare_cycle(self.candidate, base, self.policy, self.native.config_path)
        self.write_private(self.config["work_item"], self.item)

    def current(self):
        return ledger.get_issue(self.config["database"], repository_id=completion.REPO_ID, issue_id=123)

    def run_coordinator(self, **kwargs):
        return coordinator.coordinate(self.config_path, root=self.root,
                                      get=kwargs.pop("get", self.provider.get),
                                      patch=kwargs.pop("patch", self.provider.patch),
                                      now=issue_fixtures.NOW, adapter=self.adapter, **kwargs)

    def bind(self):
        first = self.run_coordinator()
        self.assertEqual(first["outcome"], "awaiting_publisher", first)
        self.provider.publish(git(self.candidate, "rev-parse", "HEAD"))
        self.config["candidate_pr"] = 284
        self.save_config()
        result = self.run_coordinator()
        self.assertEqual(result["outcome"], "awaiting_declaration", result)
        self.assertEqual(self.current()["record"]["state"], "awaiting_receiving")
        return result

    def receive(self):
        git(self.root, "fetch", "-q", str(self.candidate), "candidate/phase")
        git(self.root, "merge", "--no-ff", "-m", "Receive the reviewed candidate", "FETCH_HEAD")
        self.provider.receive(git(self.root, "rev-parse", "HEAD"))
        declaration = {
            "schema_version": 1, "repository_id": completion.REPO_ID, "issue_id": 123, "issue_number": 283,
            "issue_digest": self.item["issue_digest"], "issue_updated_at": self.item["snapshot"]["updated_at"],
            "coverage": "whole_issue", "track": "demo", "external_gates": [], "criteria": [{
                "id": "fixture-source", "issue": 283, "pr": 284, "head": self.provider.head,
                "line": "Receive fixture source only.", "paths": ["value.txt"],
                "pr_checks": ["policy"], "receiving_checks": ["privacy"],
            }],
        }
        (self.root / lifecycle.ACCEPTANCE_PATH).write_text(json.dumps({"schema_version": 1, "issues": [declaration]}))
        git(self.root, "add", lifecycle.ACCEPTANCE_PATH)
        git(self.root, "commit", "-q", "-m", "Receive whole-issue closure declaration")

    def test_executes_once_then_waits_for_the_existing_publisher(self):
        result = self.run_coordinator()
        self.assertEqual(result["outcome"], "awaiting_publisher", result)
        self.assertEqual(result["attempts"], 1)
        self.assertTrue(result["execution_attempted"])
        self.assertFalse(result["closure_request_attempted"])
        record = self.current()["record"]
        repeated = self.run_coordinator()
        self.assertEqual(repeated["outcome"], "awaiting_publisher")
        self.assertFalse(repeated["execution_attempted"])
        self.assertEqual(self.current()["record"], record)
        self.assertEqual([role for role, _ in self.adapter.calls], ["implement", "review"])
        self.assertEqual(self.provider.writes, [])
        self.assertEqual(Path(self.config["database"]).stat().st_mode & 0o777, 0o600)
        self.assertNotIn(self.item["snapshot"]["body"], json.dumps(result))
        self.assertNotIn(str(self.private), json.dumps(result))

    def test_existing_candidate_waits_for_current_main_declaration(self):
        result = self.bind()
        self.assertEqual(result["candidate_pr"], 284)
        before = self.current()["record"]
        repeated = self.run_coordinator()
        self.assertEqual(repeated["outcome"], "awaiting_declaration")
        self.assertEqual(self.current()["record"], before)
        self.assertEqual(self.provider.writes, [])

    def test_receiving_closes_and_retires_once_then_readback_is_idempotent(self):
        self.bind()
        self.receive()
        result = self.run_coordinator()
        self.assertEqual(result["outcome"], "closed", result)
        self.assertTrue(result["completion_verified"])
        self.assertTrue(result["closure_request_attempted"])
        self.assertTrue(result["retired"])
        before = self.current()["record"]
        repeated = self.run_coordinator()
        self.assertEqual(repeated["outcome"], "closed", repeated)
        self.assertTrue(repeated["completion_verified"])
        self.assertFalse(repeated["closure_request_attempted"])
        self.assertEqual(self.current()["record"], before)
        self.assertEqual(len(self.provider.writes), 1)
        self.assertEqual(before["attempts"], 1)
        self.assertIn("- [ ] Document the capability", (self.native.track / "plan.md").read_text())

    def test_lost_native_return_is_reconciled_without_another_dispatch(self):
        with patch.object(bridge, "_receive", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_coordinator()
        before = self.current()["record"]
        self.assertEqual(before["state"], "implementing")
        with patch.object(bridge, "execute_cycle", side_effect=AssertionError("Unexpected redispatch")):
            result = self.run_coordinator()
        self.assertEqual(result["outcome"], "awaiting_publisher", result)
        self.assertFalse(result["execution_attempted"])
        self.assertEqual(self.current()["record"]["attempts"], before["attempts"])
        self.assertEqual(len(self.adapter.calls), 2)

    def test_incomplete_inflight_evidence_preserves_reservation_and_attempt(self):
        original = bridge._Admission.__call__
        def interrupt(admission, *arguments):
            original(admission, *arguments)
            raise KeyboardInterrupt()
        with patch.object(bridge._Admission, "__call__", interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_coordinator()
        before = self.current()["record"]
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "native_reconciliation_required", result)
        self.assertEqual(self.current()["record"], before)
        self.assertEqual(before["attempts"], 1)
        self.assertEqual(self.adapter.calls, [])

    def test_successful_close_with_lost_response_recovers_without_repeating_patch(self):
        self.bind()
        self.receive()
        def lost(path, payload):
            self.provider.patch(path, payload)
            raise OSError("private transport detail")
        result = self.run_coordinator(patch=lost)
        self.assertEqual(result["outcome"], "closure_unknown", result)
        self.assertFalse(result["retired"])
        self.assertEqual(self.current()["record"]["state"], "closure_unknown")
        self.assertEqual(self.provider.issue["state"], "closed")
        repeated = self.run_coordinator()
        self.assertEqual(repeated["outcome"], "closed", repeated)
        self.assertTrue(repeated["retired"])
        self.assertFalse(repeated["closure_request_attempted"])
        self.assertEqual(len(self.provider.writes), 1)

    def test_unknown_close_with_open_issue_never_retries_or_retires(self):
        self.bind()
        self.receive()
        attempts = []
        def unavailable(*args):
            attempts.append(True)
            raise OSError("private-token-marker")
        result = self.run_coordinator(patch=unavailable)
        self.assertEqual(result["outcome"], "closure_unknown", result)
        before = self.current()["record"]
        repeated = self.run_coordinator(patch=unavailable)
        self.assertEqual(repeated["outcome"], "closure_unknown", repeated)
        self.assertEqual(self.current()["record"], before)
        self.assertIsNone(before["retired_at"])
        self.assertEqual(attempts, [True])
        self.assertNotIn("private-token-marker", json.dumps(result))

    def test_disabled_policy_cannot_create_a_claim(self):
        self.policy["execution_enabled"] = False
        for source in (self.root, self.candidate):
            (source / lifecycle.POLICY_PATH).write_text(json.dumps(self.policy))
            git(source, "add", lifecycle.POLICY_PATH)
            git(source, "commit", "-q", "-m", "Fixture disabled policy")
        self.prepare()
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "execution_disabled", result)
        self.assertFalse(Path(self.config["database"]).exists())
        self.assertEqual(self.adapter.calls, [])
        self.assertEqual(self.provider.writes, [])

    def test_changed_policy_does_not_silently_rebind_prepared_work(self):
        changed = {**self.policy, "max_comments": self.policy["max_comments"] - 1}
        (self.root / lifecycle.POLICY_PATH).write_text(json.dumps(changed))
        git(self.root, "add", lifecycle.POLICY_PATH)
        git(self.root, "commit", "-q", "-m", "Fixture changed policy")
        before = Path(self.config["work_item"]).read_bytes()
        result = self.run_coordinator()
        self.assertEqual(result["outcome"], "held")
        self.assertFalse(Path(self.config["database"]).exists())
        self.assertEqual(Path(self.config["work_item"]).read_bytes(), before)

    def test_another_claimant_cannot_be_taken_over(self):
        record = lifecycle.claim(self.config["database"], self.item, self.policy,
                                 claimant="other-coordinator", now=issue_fixtures.NOW)["record"]
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "enrollment_claim_mismatch", result)
        self.assertEqual(self.current()["record"], record)
        self.assertEqual(self.adapter.calls, [])

    def test_another_active_issue_prevents_claim_and_dispatch(self):
        other = deepcopy(self.item)
        other.update(issue_id=124, issue_number=284)
        other["snapshot"].update(issue_id=124, issue_number=284)
        other["issue_digest"] = lifecycle.issue_digest(other["snapshot"])
        active = lifecycle.claim(self.config["database"], other, self.policy,
                                 claimant="other-coordinator", now=issue_fixtures.NOW)["record"]
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "issue_reservation_unavailable", result)
        self.assertEqual(self.current()["outcome"], "not_found")
        self.assertEqual(ledger.get_issue(self.config["database"], repository_id=completion.REPO_ID,
                                         issue_id=124)["record"], active)
        self.assertEqual(self.adapter.calls, [])

    def test_selection_and_storage_refusals_happen_before_mutation(self):
        for arguments, reason in (({"expected_issue": 99}, "selected_issue_mismatch"),
                                  ({"expected_issue": True}, "selected_issue_mismatch"),
                                  ({"forbidden_roots": (str(self.directory),)}, "ephemeral_coordinator_storage")):
            with self.subTest(reason=reason):
                result = self.run_coordinator(**arguments)
                self.assertEqual(result["reason"], reason, result)
                self.assertFalse(Path(self.config["database"]).exists())
        self.config_path.chmod(0o644)
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "private_coordinator_storage_required")
        self.assertEqual(self.adapter.calls, [])
        self.assertEqual(self.provider.writes, [])

    def test_private_symlink_and_source_overlapping_storage_are_refused(self):
        original = self.config["work_item"]
        linked = self.private / "linked-item.json"
        linked.symlink_to(original)
        self.config["work_item"] = str(linked)
        self.save_config()
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "linked_persistent_path", result)
        self.config["work_item"] = original
        self.config["database"] = str(self.candidate / "ledger.sqlite")
        self.save_config()
        result = self.run_coordinator()
        self.assertEqual(result["reason"], "state_outside_private_root", result)
        self.assertFalse((self.candidate / "ledger.sqlite").exists())

    def test_enrolled_native_pr_merged_before_binding_still_requires_receiving_checks(self):
        result = self.run_coordinator()
        self.assertEqual(result["outcome"], "awaiting_publisher", result)
        self.provider.publish(git(self.candidate, "rev-parse", "HEAD"))
        self.config["candidate_pr"] = 284
        self.save_config()
        self.receive()
        before = self.current()["record"]
        receiving = self.provider.runs[("push", self.provider.merge)]["workflow_runs"][0]
        receiving["conclusion"] = "failure"
        result = self.run_coordinator()
        self.assertEqual(result["outcome"], "awaiting_receiving", result)
        self.assertEqual(self.current()["record"]["state"], "awaiting_receiving")
        self.assertEqual(self.current()["record"]["receipt"]["head"], self.provider.head)
        self.assertEqual(self.current()["record"]["attempts"], before["attempts"])
        self.assertEqual(self.provider.writes, [])
        receiving["conclusion"] = "success"
        received = self.run_coordinator()
        self.assertEqual(received["outcome"], "closed", received)
        self.assertTrue(received["completion_verified"])
        self.assertTrue(received["retired"])
        self.assertEqual(len(self.provider.writes), 1)

    def test_provider_errors_are_redacted_without_ledger_or_write_effects(self):
        def unavailable(_path):
            raise RuntimeError("private-token-marker " + str(self.private))
        result = self.run_coordinator(get=unavailable)
        self.assertEqual(result["outcome"], "held")
        self.assertEqual(result["reason"], "coordinator_unavailable")
        self.assertNotIn("private-token-marker", json.dumps(result))
        self.assertNotIn(str(self.private), json.dumps(result))
        self.assertFalse(Path(self.config["database"]).exists())
        self.assertEqual(self.provider.writes, [])


if __name__ == "__main__":
    unittest.main()
