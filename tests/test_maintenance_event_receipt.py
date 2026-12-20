"""Public synthetic event evidence; no GitHub requests or repository writes."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import maintenance_event_receipt as event
from maintenance_profile import PROFILE


class EventReceiptTests(unittest.TestCase):
    def setUp(self):
        self.pin = "b" * 40
        self.repo = "edithatogo/digitalequity"
        self.profile = PROFILE["consumers"][self.repo]
        self.env = {
            "GITHUB_REPOSITORY": self.repo,
            "GITHUB_REPOSITORY_ID": str(self.profile["repository_id"]),
            "GITHUB_SHA": "c" * 40, "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "issues", "GITHUB_JOB": "label",
            "GITHUB_RUN_ID": "71", "GITHUB_RUN_ATTEMPT": "1", "ISSUE": "42",
        }
        self.report = {
            "schema_version": "1.0", "repository": self.repo, "mode": "live",
            "apply": True, "issue_filter": 42,
            "issues": [{"number": 42, "action": "add_labels", "title": "PRIVATE TITLE",
                        "matched_labels": ["tooling"], "missing_labels": ["tooling"],
                        "existing_labels": ["PRIVATE LABEL"], "body": "PRIVATE BODY"}],
            "created_labels": ["tooling"],
            "applied": [{"number": 42, "added_labels": ["tooling"], "status": "applied"}],
            "errors": [], "extra": "PRIVATE EXTRA",
        }

    def receipt(self, report=None, code=0, error=None):
        raw = json.dumps(self.report if report is None else report).encode()
        return event.receipt(self.env, self.env["GITHUB_JOB"], self.pin, self.pin,
                             (code, raw, error))

    def startup(self):
        self.env.update(GITHUB_JOB="observe-startup", GITHUB_EVENT_NAME="workflow_run",
                        TARGET_RUN_ID="59", TARGET_WORKFLOW_ID=str(self.profile["workflows"][0]["workflow_id"]))

    def test_label_projection_binds_identity_without_private_fields(self):
        report, code = self.receipt()
        self.assertEqual(code, 0)
        self.assertEqual(report["result"], "observed")
        self.assertEqual(report["target"], {"issue_number": 42})
        self.assertEqual((report["run_id"], report["attempt"], report["producer"]), (71, 1, self.pin))
        self.assertEqual(report["observation"]["acknowledged_labels"], ["tooling"])
        self.assertIs(report["repair_verified"], False)
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertNotIn("body", json.dumps(report))
        self.assertNotIn("title", json.dumps(report))

    def test_wrong_context_and_target_identities_are_refused(self):
        for key, value in {
            "GITHUB_REPOSITORY": "other/repository", "GITHUB_REPOSITORY_ID": "1",
            "GITHUB_SHA": "main", "GITHUB_REF": "refs/heads/topic",
            "GITHUB_EVENT_NAME": "pull_request", "GITHUB_JOB": "startup",
            "GITHUB_RUN_ID": "0", "GITHUB_RUN_ATTEMPT": "-1", "ISSUE": "42\n",
        }.items():
            with self.subTest(key=key), patch.dict(self.env, {key: value}):
                with self.assertRaises(ValueError):
                    event.context(self.env, "label", self.pin, self.pin)
        with self.assertRaises(ValueError):
            event.context(self.env, "label", self.pin, "a" * 40)
        with self.assertRaises(ValueError):
            event.context(self.env, "label", "main", "main")

    def test_malformed_or_unbound_label_report_cannot_pass(self):
        changes = [
            {"repository": "other/repository"}, {"issue_filter": 43}, {"mode": "fixture"},
            {"apply": False}, {"issues": []}, {"issues": self.report["issues"] * 2},
            {"issues": [{**self.report["issues"][0], "number": 43}]},
            {"issues": [{**self.report["issues"][0], "matched_labels": ["PRIVATE LABEL"]}]},
            {"applied": []}, {"errors": "PRIVATE ERROR"}, {"created_labels": ["PRIVATE LABEL"]},
        ]
        for change in changes:
            with self.subTest(change=change):
                report, code = self.receipt({**self.report, **change})
                self.assertNotEqual(code, 0)
                self.assertEqual(report["result"], "failure")
                self.assertNotIn("PRIVATE", json.dumps(report))
                self.assertNotIn("observation", report)

    def test_nonzero_child_exit_and_reported_errors_are_preserved(self):
        report, code = self.receipt(code=17)
        self.assertEqual(code, 17)
        self.assertEqual(report["operation_exit_code"], 17)
        self.assertEqual(report["result"], "failure")
        report, code = self.receipt({**self.report, "errors": [{"error": "PRIVATE ERROR"}]})
        self.assertEqual(code, 1)
        self.assertEqual(report["observation"]["error_count"], 1)
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_real_label_report_schema_and_noop_results_are_preserved(self):
        import contextlib
        import issue_label_triage as triage

        client = unittest.mock.Mock()
        client.list_repo_labels.return_value = ["tooling"]
        for title, existing, action in (("[Tooling] PRIVATE TITLE", (), "add_labels"),
                                        ("[Tooling] PRIVATE TITLE", ("tooling",), "already_labeled"),
                                        ("PRIVATE TITLE", (), "no_match")):
            with self.subTest(action=action):
                client.get_issue.return_value = triage.IssueInput(42, title, labels=existing)
                stream = io.StringIO()
                with patch.object(triage, "GitHubIssueClient", return_value=client), \
                        patch.object(triage, "resolve_github_token", return_value="fixture-only"), \
                        contextlib.redirect_stdout(stream):
                    child_code = triage.main(["--repo", self.repo, "--issue", "42", "--apply"])
                report, code = self.receipt(json.loads(stream.getvalue()), code=child_code)
                self.assertEqual(code, 0)
                self.assertEqual(report["observation"]["action"], action)
                self.assertNotIn("PRIVATE", json.dumps(report))

    def test_missing_truncated_or_duplicate_json_is_failure(self):
        for raw in (b"", b"not json", b'{"outcome":', b'{"issues":[],"issues":[]}'):
            with self.subTest(raw=raw):
                report, code = event.receipt(self.env, "label", self.pin, self.pin, (0, raw, None))
                self.assertEqual(code, 1)
                self.assertEqual(report["result"], "failure")
        report, code = self.receipt(error="output_limit")
        self.assertEqual(report["diagnostic"], "output_limit")
        self.assertNotEqual(code, 0)

    def test_startup_outcome_is_observed_not_a_repair_claim(self):
        self.startup()
        report, code = self.receipt({"outcome": "successful_run_observed", "repair_verified": False})
        self.assertEqual(code, 0)
        self.assertEqual(report["target"]["run_id"], 59)
        self.assertEqual(report["target"]["workflow_blob"], self.profile["workflows"][0]["workflow_sha"])
        self.assertEqual(report["observation"]["outcome"], "successful_run_observed")
        self.assertIs(report["repair_verified"], False)
        for change in ({"outcome": "PRIVATE OUTCOME"}, {"repair_verified": True}, {"outcome": "retry_observed"}):
            result, code = self.receipt({"outcome": "eligible_observe_only", "repair_verified": False, **change})
            self.assertNotEqual(code, 0)
            self.assertNotIn("PRIVATE", json.dumps(result))
        self.env["TARGET_WORKFLOW_ID"] = "999"
        with self.assertRaises(ValueError):
            self.receipt({"outcome": "waiting", "repair_verified": False})

    def test_read_only_job_rejects_retry_environment_before_command_starts(self):
        for job in ("label", "observe-startup"):
            if job == "observe-startup":
                self.startup()
            with self.subTest(job=job), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "event.json"
                env = {**self.env, "RUNNER_TEMP": directory, "RETRY_ENABLED": "true"}
                with patch.dict(os.environ, env, clear=True), \
                        patch.object(event, "producer_head", return_value=self.pin), \
                        patch.object(event, "run") as runner, patch("sys.stderr", io.StringIO()):
                    code = event.main(["--job", job, "--pin", self.pin, "--output", str(output)])
                self.assertEqual(code, 2)
                runner.assert_not_called()
                self.assertFalse(output.exists())

    def test_startup_jobs_require_first_attempt_but_label_reruns_remain_bound(self):
        self.env["GITHUB_RUN_ATTEMPT"] = "2"
        report, code = self.receipt()
        self.assertEqual((code, report["attempt"]), (0, 2))
        self.startup()
        for job in ("observe-startup", "startup"):
            self.env["GITHUB_JOB"] = job
            with self.subTest(job=job), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "event.json"
                env = {**self.env, "RUNNER_TEMP": directory}
                with patch.dict(os.environ, env, clear=True), \
                        patch.object(event, "producer_head", return_value=self.pin), \
                        patch.object(event, "run") as runner, patch("sys.stderr", io.StringIO()):
                    self.assertEqual(event.main(["--job", job, "--pin", self.pin, "--output", str(output)]), 2)
                runner.assert_not_called()
                self.assertFalse(output.exists())

    def test_held_observation_is_retained_and_no_eligibility_claim_added(self):
        self.startup()
        report, code = self.receipt({"outcome": "held_unreviewed_workflow", "repair_verified": False}, code=1)
        self.assertEqual(code, 1)
        self.assertEqual(report["observation"]["outcome"], "held_unreviewed_workflow")
        self.assertNotIn("authorized", json.dumps(report))

    def test_bounded_process_execution_keeps_exit_and_drops_stderr(self):
        code, raw, error = event.run([sys.executable, "-c", "import sys; print('{}'); print('PRIVATE', file=sys.stderr); sys.exit(7)"])
        self.assertEqual((code, raw, error), (7, b"{}\n", None))
        code, raw, error = event.run([sys.executable, "-c", "print('x' * 100000)"], limit=32)
        self.assertNotEqual(code, 0)
        self.assertEqual(raw, b"")
        self.assertEqual(error, "output_limit")
        code, raw, error = event.run([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.05)
        self.assertNotEqual(code, 0)
        self.assertEqual(error, "timeout")
        self.assertEqual(event.run(["/missing/event-command"]), (127, b"", "command_unavailable"))

    def test_cli_runs_only_the_fixed_label_command_and_retains_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "event.json"
            env = {**self.env, "RUNNER_TEMP": directory}
            with patch.dict(os.environ, env, clear=True), \
                    patch.object(event, "producer_head", return_value=self.pin), \
                    patch.object(event, "run", return_value=(9, json.dumps(self.report).encode(), None)) as runner:
                code = event.main(["--job", "label", "--pin", self.pin, "--output", str(output)])
            self.assertEqual(code, 9)
            self.assertEqual(runner.call_args.args[0], [sys.executable, "-B", str(event.ROOT / "scripts/issue_label_triage.py"),
                                                      "--repo", self.repo, "--issue", "42", "--apply"])
            self.assertNotIn("PRIVATE", output.read_text())
            self.assertEqual(json.loads(output.read_text())["result"], "failure")
            before = output.read_bytes()
            with patch.dict(os.environ, env, clear=True), patch.object(event, "run") as runner, \
                    patch("sys.stderr", io.StringIO()):
                self.assertEqual(event.main(["--job", "label", "--pin", self.pin, "--output", str(output)]), 2)
            runner.assert_not_called()
            self.assertEqual(output.read_bytes(), before)

    def test_output_path_must_be_fresh_inside_runner_temp_without_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root.parent / "outside-event.json"
            for candidate in (outside, root / ".." / "outside-event.json"):
                with self.assertRaises(ValueError):
                    event.output_path(candidate, {"RUNNER_TEMP": directory})
            (root / "alias").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                event.output_path(root / "alias/event.json", {"RUNNER_TEMP": directory})


if __name__ == "__main__":
    unittest.main()
