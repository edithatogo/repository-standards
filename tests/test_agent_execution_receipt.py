"""Public execution receipts retain bounded observations, never raw agent content."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import agent_workflow_data as data


class AgentExecutionReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raw = self.root / "agent-receipt.json"
        self.output = self.root / "retained" / "execution.json"
        self.env = {
            "REPO_NAME": "edithatogo/physiology-medallion",
            "REPOSITORY_ID": "1517958168",
            "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
            "WORKFLOW_SHA": "a" * 40,
            "WORKFLOW_FILE_PATH": ".github/workflows/agent-setup-validator.yml",
            "TARGET_HEAD": "b" * 40,
            "RUN_ID": "53235269199",
            "RUN_ATTEMPT": "1",
            "AGENT_OUTCOME": "success",
            "PUBLISH_OUTCOME": "skipped",
            "DRY_RUN": "true",
        }
        self.valid = {
            "schema_version": 1,
            "status": "Submitted",
            "completed_cleanly": True,
            "max_steps": 6,
            "steps_used": 2,
            "guardrail_block_count": 0,
            "submission_check_enabled": False,
            "submission_check_passed": False,
            "submission_rejection_count": 0,
            "endpoint": "http://127.0.0.1:8080/private-fixture",
            "model_alias": "private-fixture-model",
            "guardrail_blocks": [{"command": "private-fixture-command"}],
            "other": {"output": "private-fixture-model-content"},
        }

    def project(self, raw=None):
        if raw is not None:
            self.raw.write_text(json.dumps(raw), encoding="utf-8")
        with patch.dict(os.environ, self.env, clear=True):
            data.execution_receipt(str(self.raw), str(self.output))
        result = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertNotIn("private-fixture", self.output.read_text(encoding="utf-8"))
        self.assertFalse(result["repair_verified"])
        self.assertFalse(result["receiving_verified"])
        return result

    def test_allowlisted_projection_preserves_only_execution_identity_and_counts(self):
        result = self.project(self.valid)
        self.assertEqual(result["scope"], "execution_only")
        self.assertEqual(result["raw_receipt_state"], "valid")
        self.assertEqual(result["repository_id"], 1517958168)
        self.assertEqual(result["repository"], self.env["REPO_NAME"])
        self.assertEqual(result["workflow_sha"], "a" * 40)
        self.assertEqual(result["workflow_repository"], self.env["WORKFLOW_REPOSITORY"])
        self.assertEqual(result["workflow_file_path"], self.env["WORKFLOW_FILE_PATH"])
        self.assertEqual(result["initial_checkout_head"], "b" * 40)
        self.assertEqual((result["run_id"], result["run_attempt"]), (53235269199, 1))
        self.assertEqual((result["agent_outcome"], result["publish_outcome"]), ("success", "skipped"))
        self.assertIs(result["dry_run"], True)
        self.assertEqual(result["agent"], {key: self.valid[key] for key in (
            "status", "completed_cleanly", "max_steps", "steps_used", "guardrail_block_count",
            "submission_check_enabled", "submission_check_passed", "submission_rejection_count",
        )})

    def test_missing_raw_receipt_and_early_step_absence_remain_explicit(self):
        self.env.update(TARGET_HEAD="", AGENT_OUTCOME="", PUBLISH_OUTCOME="failure")
        result = self.project()
        self.assertEqual(result["raw_receipt_state"], "missing")
        self.assertIsNone(result["agent"])
        self.assertIsNone(result["initial_checkout_head"])
        self.assertEqual(result["agent_outcome"], "unknown")
        self.assertEqual(result["publish_outcome"], "failure")

    def test_malformed_content_is_not_copied_or_promoted(self):
        malformed = (
            b'{"private-fixture":', b'\xff', b'[]', b'null', b'{}', b'x' * 65537,
            b'[' * 1100 + b']' * 1100,
        )
        for content in malformed:
            with self.subTest(content=content[:30]):
                self.raw.write_bytes(content)
                result = self.project()
                self.assertEqual(result["raw_receipt_state"], "malformed")
                self.assertIsNone(result["agent"])

    def test_strict_types_bounds_and_completion_consistency(self):
        invalid = (
            ("schema_version", True), ("status", "private-fixture-status"), ("status", []),
            ("completed_cleanly", "true"), ("completed_cleanly", False),
            ("max_steps", True), ("max_steps", 0), ("max_steps", 51),
            ("steps_used", -1), ("steps_used", 7), ("steps_used", 2.0),
            ("guardrail_block_count", True), ("guardrail_block_count", 51),
            ("submission_check_enabled", 1), ("submission_check_passed", "false"),
            ("submission_check_passed", True),
            ("submission_rejection_count", -1), ("submission_rejection_count", 51),
        )
        for key, value in invalid:
            with self.subTest(key=key, value=value):
                result = self.project(self.valid | {key: value})
                self.assertEqual(result["raw_receipt_state"], "malformed")
                self.assertIsNone(result["agent"])

    def test_non_completion_status_is_retained_without_success_claims(self):
        self.env.update(AGENT_OUTCOME="failure", PUBLISH_OUTCOME="skipped", DRY_RUN="false")
        for status in ("LimitsExceeded", "TimeExceeded", "RepeatedFormatError", "unknown"):
            with self.subTest(status=status):
                result = self.project(self.valid | {"status": status, "completed_cleanly": False})
                self.assertEqual(result["raw_receipt_state"], "valid")
                self.assertEqual(result["agent"]["status"], status)
                self.assertFalse(result["agent"]["completed_cleanly"])
                self.assertFalse(result["dry_run"])

    def test_invalid_environment_identity_fails_without_copying_values(self):
        invalid = (
            ("REPO_NAME", "owner/repo/extra"), ("REPO_NAME", "owner/repo\n"),
            ("REPOSITORY_ID", "0"), ("REPOSITORY_ID", "-1"), ("RUN_ID", "1\n"),
            ("RUN_ATTEMPT", "0"), ("WORKFLOW_SHA", "a" * 39),
            ("WORKFLOW_REPOSITORY", "other/repository-standards"),
            ("WORKFLOW_FILE_PATH", ".github/workflows/other.yml"),
            ("TARGET_HEAD", "private-fixture-head"), ("DRY_RUN", "yes"),
            ("AGENT_OUTCOME", "private-fixture-outcome"), ("PUBLISH_OUTCOME", "passed"),
        )
        for key, value in invalid:
            with self.subTest(key=key), patch.dict(os.environ, self.env | {key: value}, clear=True):
                self.output.unlink(missing_ok=True)
                with self.assertRaises(ValueError) as raised:
                    data.execution_receipt(str(self.raw), str(self.output))
                self.assertNotIn("private-fixture", str(raised.exception))
                self.assertFalse(self.output.exists())

    def test_cli_dispatch_handles_missing_raw_receipt(self):
        result = subprocess.run(
            [sys.executable, str(Path(data.__file__)), "execution-receipt", "--",
             str(self.raw), str(self.output)],
            env=os.environ | self.env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.output.read_text())["raw_receipt_state"], "missing")
        self.assertEqual(result.stdout, "")

    def test_bounded_diagnostics_preserve_failure_and_historical_unknowns(self):
        diagnostics = {"attempted": 2, "command_attempted": 2, "unsuccessful_result": 1, "timed_out": 1}
        raw = self.valid | {"status": "LimitsExceeded", "completed_cleanly": False,
                            "action_diagnostics": diagnostics, "report_state": "ready"}
        result = self.project(raw)
        self.assertEqual(result["agent"]["action_diagnostics"], diagnostics)
        self.assertEqual(result["agent"]["report_state"], "ready")
        self.assertFalse(result["agent"]["completed_cleanly"])
        invalid_labels = self.project(raw | {"report_state": "invalid_labels"})
        self.assertEqual(invalid_labels["agent"]["report_state"], "invalid_labels")
        self.assertFalse(invalid_labels["agent"]["completed_cleanly"])
        historical = self.project(self.valid)["agent"]
        self.assertNotIn("action_diagnostics", historical)
        self.assertNotIn("report_state", historical)
        for changes in ({"attempted": True}, {"command_attempted": 3}, {"timed_out": 2},
                        {"unsuccessful_result": -1}, {"extra": "private-fixture"}):
            with self.subTest(changes=changes):
                result = self.project(raw | {"action_diagnostics": diagnostics | changes})
                self.assertEqual(result["raw_receipt_state"], "malformed")
                self.assertIsNone(result["agent"])
        for state in ([], "private-fixture", None):
            with self.subTest(state=state):
                self.assertEqual(self.project(raw | {"report_state": state})["raw_receipt_state"], "malformed")


if __name__ == "__main__":
    unittest.main()
