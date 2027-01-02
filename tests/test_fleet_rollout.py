"""Contract checks for the native traversal and independent provider observations."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fleet_rollout as fr
from _github_api import GitHubAPIError

A, H, M, T, B = (c * 40 for c in "acdeb")
BRANCH = "chore/standards-canary"
REPOS = ["edithatogo/one", "edithatogo/two"]


class Provider:
    def __init__(self):
        self.published = set()
        self.existing = set()
        self.private = set()
        self.merged = False
        self.wrong_tree = False
        self.wrong_parent = False
        self.wrong_head = False
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        parts = path.split("/")
        repo = "/".join(parts[2:4])
        root = "/repos/" + repo
        repo_id = REPOS.index(repo) + 1
        head = "f" * 40 if self.wrong_head else H
        base = M if self.merged else A
        if path == root:
            return {"full_name": repo, "id": repo_id, "private": repo in self.private,
                    "archived": False, "disabled": False, "fork": False, "default_branch": "main"}
        if path == root + "/branches/main":
            return {"name": "main", "commit": {"sha": base}, "protected": True}
        if path == root + "/git/ref/heads/" + BRANCH:
            if repo in self.existing or repo in self.published and not self.merged:
                return {"ref": "refs/heads/" + BRANCH, "object": {"type": "commit", "sha": head}}
            raise GitHubAPIError("not found", status=404)
        if path.startswith(root + "/pulls"):
            pull = {"number": 7, "id": 101, "state": "closed" if self.merged else "open",
                    "merged": self.merged, "merge_commit_sha": M if self.merged else None,
                    "head": {"ref": BRANCH, "sha": head, "repo": {"id": repo_id}},
                    "base": {"ref": "main", "sha": base, "repo": {"id": repo_id}}}
            if path == root + "/pulls/7":
                return deepcopy(pull)
            if "&page=1" in path:
                return [pull] if repo in self.published else []
            if "&page=2" in path:
                return []
        if path.startswith(root + "/git/commits/"):
            commit = path.rsplit("/", 1)[1]
            tree = T if commit != A else B
            if commit == M and self.wrong_tree:
                tree = B
            return {"sha": commit, "tree": {"sha": tree},
                    "parents": [{"sha": B if self.wrong_parent else A}]}
        raise AssertionError(path)


def native(*events):
    return b"\n".join(json.dumps({"repo": repo, "msg": message, "level": "info"}).encode()
                      for repo, message in events)


class FleetRolloutTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.script = Path(self.directory.name) / "recipe.sh"
        self.script.write_text("#!/bin/sh\nexit 0\n")
        self.provider = Provider()

    def run_rollout(self, execute, *, apply=False, repos=None):
        return fr.run_rollout(self.provider.get, execute, repos=repos or REPOS, branch=BRANCH,
                              script_path=str(self.script), commit_message="ci: update",
                              pr_title="ci: update", concurrency=4, apply=apply)

    def test_native_scope_and_ownership_defaults(self):
        kwargs = dict(repos=REPOS, branch=BRANCH, script_path=str(self.script),
                      commit_message="message", pr_title="title", concurrency=4)
        cmd = fr.build_command(**kwargs, apply=False)
        for item in ("--dry-run", "--skip-forks", "--skip-pr=false", "--push-only=false",
                     "--fork=false", "--pr-auto-merge=false", "--manual-commit=false"):
            self.assertIn(item, cmd)
        self.assertEqual(cmd[cmd.index("--conflict-strategy") + 1], "skip")
        self.assertNotIn("replace", cmd)
        self.assertIn("--dry-run=false", fr.build_command(**kwargs, apply=True))
        for replacement in (dict(repos=[]), dict(repos=[REPOS[0], REPOS[0].upper()]),
                            dict(repos=["../outside"]), dict(branch="main/../other"),
                            dict(concurrency=True), dict(concurrency=9)):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                fr.build_command(**(kwargs | replacement), apply=False)

    def test_zero_native_exit_does_not_hide_partial_target_failure(self):
        execute = Mock(return_value=(0, native(
            (REPOS[0], "Skipping pushing changes because of dry run"),
            (REPOS[1], "Cloning and running script"),
            (REPOS[1], "script failed with sensitive diagnostic")), False))
        report = self.run_rollout(execute)
        self.assertEqual(execute.call_count, 1)
        self.assertEqual([r["outcome"] for r in report["targets"]], ["previewed", "unconfirmed"])
        self.assertEqual(report["exit_code"], 0)
        self.assertNotIn("sensitive diagnostic", json.dumps(report))
        self.assertEqual(report["authority"], "observation_only")

    def test_existing_branch_and_private_repository_never_enter_native_traversal(self):
        for state in ("existing", "private"):
            with self.subTest(state=state):
                self.provider = Provider()
                getattr(self.provider, state).add(REPOS[0])
                execute = Mock(return_value=(0, native((REPOS[1], "no data was changed")), False))
                report = self.run_rollout(execute, apply=True)
                self.assertEqual(report["targets"][0]["outcome"], "held")
                self.assertNotIn(REPOS[0], execute.call_args.args[0])
                self.assertEqual(report["targets"][1]["outcome"], "no_change")

    def test_all_collisions_produce_receipts_without_invoking_multi_gitter(self):
        self.provider.existing.update(REPOS)
        execute = Mock()
        report = self.run_rollout(execute, apply=True)
        execute.assert_not_called()
        self.assertTrue(all(r["reason"] == "existing_branch_or_candidate" for r in report["targets"]))

    def test_lost_mutation_response_is_reconciled_without_repeating_publication(self):
        def execute(cmd):
            self.provider.published.add(REPOS[0])
            return 5, b"", False
        execute = Mock(side_effect=execute)
        report = self.run_rollout(execute, apply=True, repos=[REPOS[0]])
        row = report["targets"][0]
        self.assertEqual(row["outcome"], "publication_unconfirmed")
        self.assertEqual(row["native"], "execution_failed")
        self.assertEqual(row["pull_request"]["head"], H)
        self.assertEqual(row["pull_request"]["tree"], T)
        self.assertEqual(row["pull_request"]["url"], "https://github.com/edithatogo/one/pull/7")
        self.assertEqual(row["pull_request"]["acceptance"], "not_evaluated")
        self.assertEqual(execute.call_count, 1)

    def test_native_collision_cannot_claim_a_concurrently_created_candidate(self):
        def execute(cmd):
            self.provider.published.add(REPOS[0])
            return 0, native((REPOS[0], "the new branch already exists")), False
        row = self.run_rollout(execute, apply=True, repos=[REPOS[0]])["targets"][0]
        self.assertEqual(row["outcome"], "branch_conflict")
        self.assertNotIn("pull_request", row)
        self.assertEqual(row["observed_pull_requests"][0]["number"], 7)

    def test_wrong_candidate_parent_is_not_credited(self):
        def execute(cmd):
            self.provider.published.add(REPOS[0])
            self.provider.wrong_parent = True
            return 0, native((REPOS[0], "Creating pull request")), False
        row = self.run_rollout(execute, apply=True, repos=[REPOS[0]])["targets"][0]
        self.assertEqual((row["outcome"], row["reason"]), ("held", "candidate_base_changed"))

    def test_refresh_preserves_candidate_binding_and_observes_merge_tree_without_accepting_it(self):
        def execute(cmd):
            self.provider.published.add(REPOS[0])
            return 0, native((REPOS[0], "Creating pull request")), False
        report = self.run_rollout(execute, apply=True, repos=[REPOS[0]])
        self.provider.merged = True
        updated = fr.refresh(self.provider.get, report)
        pr = updated["targets"][0]["pull_request"]
        self.assertEqual(pr["receiving"], "merged_tree_matches")
        self.assertEqual(pr["merge"], M)
        self.assertEqual(pr["rollback_base"], A)
        self.assertEqual(pr["rollback"], "not_requested")
        self.assertEqual(pr["acceptance"], "not_evaluated")
        self.provider.wrong_tree = True
        mismatch = fr.refresh(self.provider.get, report)
        self.assertEqual(mismatch["targets"][0]["outcome"], "receiving_tree_mismatch")
        self.provider.wrong_tree = False
        self.provider.wrong_head = True
        stale = fr.refresh(self.provider.get, report)
        self.assertEqual(stale["targets"][0]["reason"], "candidate_changed")

    def test_outage_then_changed_head_remains_bound_across_failed_and_held_refreshes(self):
        def execute(cmd):
            self.provider.published.add(REPOS[0])
            return 0, native((REPOS[0], "Creating pull request")), False
        report = self.run_rollout(execute, apply=True, repos=[REPOS[0]])
        with patch.object(self.provider, "get", side_effect=GitHubAPIError("unavailable", status=503)):
            unavailable = fr.refresh(self.provider.get, report)
        row = unavailable["targets"][0]
        self.assertEqual(row["outcome"], "observation_unavailable")
        self.assertEqual(row["candidate_binding"], {"number": 7, "head": H})
        self.assertEqual(row["native"], "publication_attempted")
        self.assertNotIn("pull_request", row)
        self.provider.wrong_head = True
        held = fr.refresh(self.provider.get, unavailable)
        self.assertEqual(held["targets"][0]["reason"], "candidate_changed")
        self.assertEqual(held["targets"][0]["candidate_binding"], row["candidate_binding"])
        self.assertNotIn("pull_request", held["targets"][0])
        again = fr.refresh(self.provider.get, held)
        self.assertEqual(again["targets"][0]["reason"], "candidate_changed")

    def test_outage_then_same_head_recovers_with_fresh_readback(self):
        def execute(cmd):
            self.provider.published.add(REPOS[0])
            return 0, native((REPOS[0], "Creating pull request")), False
        report = self.run_rollout(execute, apply=True, repos=[REPOS[0]])
        # Schema-v2 receipts written before candidate_binding remain refreshable.
        del report["targets"][0]["candidate_binding"]
        with patch.object(self.provider, "get", side_effect=GitHubAPIError("unavailable", status=503)):
            unavailable = fr.refresh(self.provider.get, report)
        recovered = fr.refresh(self.provider.get, unavailable)["targets"][0]
        self.assertEqual(recovered["outcome"], "published")
        self.assertEqual(recovered["native"], "publication_attempted")
        self.assertEqual(recovered["candidate_binding"], {"number": 7, "head": H})
        self.assertEqual(recovered["pull_request"]["head"], H)

    def test_incomplete_log_unavailable_provider_and_timeout_are_distinct(self):
        for raw in (b'{"repo":"other/target","msg":"no data was changed"}', b'{"repo":'):
            with self.subTest(raw=raw):
                row = self.run_rollout(lambda cmd: (0, raw, False), repos=[REPOS[0]])["targets"][0]
                self.assertEqual(row["outcome"], "incomplete_observation")
        row = self.run_rollout(lambda cmd: (0, b"", False), repos=[REPOS[0]])["targets"][0]
        self.assertEqual(row["outcome"], "not_observed")
        row = self.run_rollout(lambda cmd: (None, b"", True), repos=[REPOS[0]])["targets"][0]
        self.assertEqual(row["outcome"], "timed_out")
        with patch.object(self.provider, "get", side_effect=GitHubAPIError("private response", status=503)):
            execute = Mock()
            row = self.run_rollout(execute, repos=[REPOS[0]])["targets"][0]
            self.assertEqual(row["outcome"], "observation_unavailable")
            execute.assert_not_called()
        raw = native((REPOS[0], "Script output: no data was changed"))
        self.assertEqual(fr.native_outcomes(raw, [REPOS[0]])[REPOS[0]], "not_observed")

    def test_implicit_native_configuration_is_held(self):
        home = Path(self.directory.name)
        directory = home / ".config" / "multi-gitter"
        directory.mkdir(parents=True)
        (directory / "config.yaml").write_text("skip-pr: true\n")
        with patch.object(fr.Path, "home", return_value=home), patch.dict(fr.os.environ, XDG_CONFIG_HOME=""):
            with self.assertRaisesRegex(fr.Hold, "implicit_multi_gitter_config"):
                fr.clean_config()

    def test_source_changes_are_retained_as_a_hold(self):
        def execute(cmd):
            self.script.write_text("#!/bin/sh\necho changed\n")
            return 0, native((REPOS[0], "no data was changed")), False
        report = self.run_rollout(execute, repos=[REPOS[0]])
        self.assertIs(report["source_changed"], True)
        self.assertEqual(report["targets"][0]["outcome"], "script_changed")
        refreshed = fr.refresh(self.provider.get, report)
        self.assertIs(refreshed["source_changed"], True)
        self.assertEqual(refreshed["targets"][0]["outcome"], "script_changed")

    def test_cli_requires_fresh_private_receipt_and_preserves_credential_failure(self):
        receipt = Path(self.directory.name) / "receipt.json"
        args = ["--repo", REPOS[0], "--branch", BRANCH, "--script", str(self.script),
                "--commit-message", "m", "--pr-title", "t", "--receipt", str(receipt)]
        def missing_client(token):
            self.assertEqual(json.loads(receipt.read_text())["outcome"], "incomplete")
            raise ValueError("credential unavailable")
        with patch.object(fr, "_build_client", side_effect=missing_client):
            self.assertEqual(fr.main(args), 1)
        self.assertEqual(json.loads(receipt.read_text())["outcome"], "observation_unavailable")
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(SystemExit):
            fr.main(args)

    def test_unwritable_receipt_stops_before_provider_or_native_execution(self):
        parent = Path(self.directory.name) / "regular-file"
        parent.write_text("not a directory")
        args = ["--repo", REPOS[0], "--branch", BRANCH, "--script", str(self.script),
                "--commit-message", "m", "--pr-title", "t", "--receipt", str(parent / "receipt.json")]
        with patch.object(fr, "_build_client") as client, self.assertRaises(OSError):
            fr.main(args)
        client.assert_not_called()

    def interrupted_cli(self, phase):
        """Kill an inert wrapper at a real process boundary, without provider writes."""
        receipt = Path(self.directory.name) / (phase + ".json")
        code = textwrap.dedent('''
            import os, shlex, sys
            from pathlib import Path
            from types import SimpleNamespace
            import fleet_rollout as fr
            from test_fleet_rollout import Provider, REPOS, BRANCH, native
            phase, receipt, recipe = sys.argv[1:]
            provider = Provider()
            traversed = False
            def get(method, path, **kwargs):
                if traversed and phase == "candidate" and path.endswith("/pulls/7"):
                    os._exit(38)
                if traversed and phase == "second_target" and path == "/repos/" + REPOS[1]:
                    os._exit(39)
                return provider.get(path)
            def execute(command, *args):
                global traversed
                if phase == "traversal":
                    os._exit(37)
                traversed = True
                provider.published.update(REPOS)
                log = next(x.split("=", 1)[1] for x in shlex.split(command) if x.startswith("--log-file="))
                Path(log).write_bytes(native(*[(repo, "Creating pull request") for repo in REPOS]))
                return SimpleNamespace(returncode=0)
            fr.resolve_github_token = lambda: "inert-test-only"
            fr._build_client = lambda token: SimpleNamespace(request_json=get)
            fr.clean_config = lambda: None
            fr.shutil.which = lambda name: "/inert/multi-gitter"
            fr._run_bash = execute
            fr.main(["--repo", REPOS[0], "--repo", REPOS[1], "--branch", BRANCH,
                     "--script", recipe, "--commit-message", "m", "--pr-title", "t",
                     "--apply", "--receipt", receipt])
        ''')
        source = Path(__file__).resolve().parents[1]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(source / "scripts"), str(source / "tests"))))
        proc = subprocess.run([sys.executable, "-c", code, phase, str(receipt), str(self.script)],
                              cwd=self.directory.name, env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, {"traversal": 37, "candidate": 38, "second_target": 39}[phase],
                         proc.stderr)
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        return json.loads(receipt.read_text())

    def test_interrupted_traversal_retains_refreshable_baselines_without_retry(self):
        report = self.interrupted_cli("traversal")
        self.assertEqual(report["branch"], BRANCH)
        self.assertIs(report["apply"], True)
        self.assertEqual(report["script_sha256"], hashlib.sha256(self.script.read_bytes()).hexdigest())
        self.assertEqual([r["before"]["base"] for r in report["targets"]], [A, A])
        self.provider.published.add(REPOS[0])
        with patch.object(fr, "_run_bash", side_effect=AssertionError("refresh must not execute")):
            observed = fr.refresh(self.provider.get, report)
        self.assertEqual(observed["targets"][0]["outcome"], "publication_unconfirmed")
        self.assertEqual(observed["targets"][0]["pull_request"]["acceptance"], "not_evaluated")
        self.assertEqual(observed["targets"][1]["outcome"], "not_observed")

    def test_interrupted_candidate_readback_retains_first_observed_head(self):
        report = self.interrupted_cli("candidate")
        self.assertEqual(report["targets"][0]["candidate_binding"], {"number": 7, "head": H})
        self.assertNotIn("pull_request", report["targets"][0])
        self.provider.published.update(REPOS)
        self.provider.wrong_head = True
        refreshed = fr.refresh(self.provider.get, report)
        self.assertEqual(refreshed["targets"][0]["reason"], "candidate_changed")
        self.assertEqual(refreshed["targets"][0]["candidate_binding"], {"number": 7, "head": H})

    def test_interruption_preserves_completed_target_and_unresolved_peer(self):
        report = self.interrupted_cli("second_target")
        first, second = report["targets"]
        self.assertEqual(first["outcome"], "published")
        self.assertEqual(first["candidate_binding"], {"number": 7, "head": H})
        self.assertEqual(second["native"], "publication_attempted")
        self.assertNotIn(second["outcome"], fr.SUCCESS)
        self.assertEqual(second["before"]["base"], A)

    def test_checkpoint_failure_keeps_previous_json_and_prevents_traversal(self):
        receipt = Path(self.directory.name) / "checkpoint.json"
        args = ["--repo", REPOS[0], "--branch", BRANCH, "--script", str(self.script),
                "--commit-message", "m", "--pr-title", "t", "--receipt", str(receipt)]
        replace = os.replace
        def reject_baseline(source, destination):
            value = json.loads(Path(source).read_text())
            if any(row.get("before") for row in value.get("targets", [])):
                raise OSError("inert checkpoint failure")
            return replace(source, destination)
        client = Mock()
        client.request_json.side_effect = lambda method, path, **kwargs: self.provider.get(path)
        with patch.object(fr, "_build_client", return_value=client), \
                patch.object(fr, "clean_config"), patch.object(fr.shutil, "which", return_value="inert"), \
                patch.object(fr.os, "replace", side_effect=reject_baseline), \
                patch.object(fr, "_run_bash", return_value=subprocess.CompletedProcess([], 5)) as execute:
            self.assertEqual(fr.main(args), 1)
        execute.assert_not_called()
        retained = json.loads(receipt.read_text())
        self.assertEqual(retained["authority"], "observation_only")
        self.assertNotIn(retained.get("outcome"), fr.SUCCESS)

    def test_interrupted_refresh_preserves_source_change_holds_across_restart(self):
        def execute(cmd):
            self.provider.published.update(REPOS)
            self.script.write_text("#!/bin/sh\necho changed\n")
            return 0, native(*[(repo, "Creating pull request") for repo in REPOS]), False
        original = self.run_rollout(execute, apply=True)
        checkpoints = []
        def interrupted_checkpoint(value):
            checkpoints.append(deepcopy(value))
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            fr.refresh(self.provider.get, original, retain=interrupted_checkpoint)
        checkpoint = checkpoints[0]
        self.assertIs(checkpoint["source_changed"], True)
        self.assertEqual([r["outcome"] for r in checkpoint["targets"]], ["script_changed"] * 2)
        source = Path(self.directory.name) / "interrupted-refresh.json"
        destination = Path(self.directory.name) / "resumed-refresh.json"
        source.write_text(json.dumps(checkpoint))
        client = Mock()
        client.request_json.side_effect = lambda method, path, **kwargs: self.provider.get(path)
        with patch.object(fr, "_build_client", return_value=client), \
                patch.object(fr, "_run_bash", side_effect=AssertionError("refresh must not execute")):
            self.assertEqual(fr.main(["--observe", str(source), "--receipt", str(destination)]), 1)
        resumed = json.loads(destination.read_text())
        self.assertIs(resumed["source_changed"], True)
        self.assertEqual([r["outcome"] for r in resumed["targets"]], ["script_changed"] * 2)


if __name__ == "__main__":
    unittest.main()
