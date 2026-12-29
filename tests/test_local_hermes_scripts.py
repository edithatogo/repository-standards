"""Hermes advisory helpers: exercise actual policy-gate unittest discovery."""

import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import repo_hygiene_audit as audit
import model_evaluator as model


PROFILE = {
    "health_percentage": 100,
    "files": {
        key: {"url": "fixture"}
        for key in (
            "readme", "license", "contributing", "code_of_conduct",
            "issue_template", "pull_request_template",
        )
    },
    "description": "fixture",
}


class HygieneAuditTests(unittest.TestCase):
    def test_self_test_checks_fail_explicitly(self):
        for attribute, value in (("score_repo", 0), ("alert_observation", (0, "observed"))):
            with self.subTest(attribute=attribute), patch.object(audit, attribute, return_value=value):
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    with self.assertRaisesRegex(RuntimeError, "HYGIENE_SELF_TEST_FAILED"):
                        audit.self_test()
                self.assertNotIn("SELF_TEST_OK", output.getvalue())

    def observe(self, profile=PROFILE, dependabot=None, scanning=None):
        with patch.object(audit, "gh_json", side_effect=[profile, dependabot, scanning]):
            return audit.audit_repo("fixture")

    def test_failed_alert_requests_are_not_zero_and_need_attention(self):
        row = self.observe()
        self.assertIsNone(row["dependabot_open"])
        self.assertIsNone(row["code_scanning_open"])
        self.assertEqual(row["dependabot_status"], "unknown")
        self.assertEqual(row["code_scanning_status"], "unknown")
        self.assertTrue(audit.needs_attention(row))

    def test_successful_empty_alert_lists_are_distinct_from_unknown(self):
        row = self.observe(dependabot=[], scanning=[])
        self.assertEqual(row["dependabot_open"], 0)
        self.assertEqual(row["code_scanning_open"], 0)
        self.assertFalse(audit.needs_attention(row))

    def test_bounded_alert_page_is_a_lower_bound(self):
        row = self.observe(dependabot=[{}] * 5, scanning=[])
        self.assertEqual(row["dependabot_open"], 5)
        self.assertEqual(row["dependabot_status"], "lower_bound")
        self.assertTrue(audit.needs_attention(row))
        self.assertIn("dependabot=>=5", audit.describe(row))

    def test_bad_shapes_and_missing_profile_remain_unknown(self):
        row = self.observe(profile=None, dependabot={"message": "denied"}, scanning=[])
        self.assertIsNone(row["health"])
        self.assertIsNone(row["missing"])
        self.assertIsNone(row["dependabot_open"])
        self.assertEqual(row["profile_status"], "unknown")
        self.assertTrue(audit.needs_attention(row))
        self.assertIn("health=unknown", audit.describe(row))

    def test_timeout_and_missing_gh_are_unknown(self):
        for error in (subprocess.TimeoutExpired("gh", 25), FileNotFoundError("gh")):
            with self.subTest(error=type(error).__name__):
                with patch.object(audit.subprocess, "run", side_effect=error):
                    self.assertIsNone(audit.gh_json(["api", "fixture"]))

    def test_invalid_or_failed_gh_output_is_unknown(self):
        for rc, stdout in ((1, "[]"), (0, ""), (0, "not json")):
            with self.subTest(rc=rc, stdout=stdout):
                response = subprocess.CompletedProcess(["gh"], rc, stdout, "fixture")
                with patch.object(audit.subprocess, "run", return_value=response):
                    self.assertIsNone(audit.gh_json(["api", "fixture"]))

    def test_main_includes_unknown_in_local_attention_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(audit, "STATE_DIR", Path(tmp)), patch.object(
                audit, "gh_json", side_effect=[[{"name": "fixture"}], PROFILE, None, None]
            ), contextlib.redirect_stdout(io.StringIO()) as output:
                code = audit.main([])
            self.assertEqual(code, 2)
            report = (Path(tmp) / "REPO_HYGIENE.md").read_text()
            self.assertIn("Needs attention: **1**", report)
            self.assertIn("dependabot=unknown code_scanning=unknown", report)
            self.assertIn("HYGIENE_INCOMPLETE", output.getvalue())

    def test_inventory_failure_does_not_report_zero_clean_repositories(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(audit, "STATE_DIR", Path(tmp)), patch.object(
                audit, "gh_json", return_value=None
            ), contextlib.redirect_stdout(io.StringIO()) as output:
                code = audit.main([])
            self.assertEqual(code, 2)
            self.assertIn("HYGIENE_INCOMPLETE", output.getvalue())
            self.assertIn("Inventory: unknown", (Path(tmp) / "REPO_HYGIENE.md").read_text())

    def test_careops_priority_and_unknown_not_ranked_clean(self):
        self.assertLess(audit.score_repo("edithatogo/careops", 100, 0, 0),
                        audit.score_repo("edithatogo/other", 50, 3, 2))
        self.assertLess(audit.score_repo("edithatogo/a", 100, None, None),
                        audit.score_repo("edithatogo/b", 100, 0, 0))
        self.assertLess(audit.score_repo("edithatogo/a", 80, 2, 0),
                        audit.score_repo("edithatogo/b", 50, 0, 0))


class ModelDiscoveryTests(unittest.TestCase):
    def test_self_test_checks_fail_explicitly(self):
        for attribute in ("capability_tier", "score_result"):
            with self.subTest(attribute=attribute), patch.object(model, attribute, return_value=0):
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    with self.assertRaisesRegex(RuntimeError, "MODEL_SELF_TEST_FAILED"):
                        model.self_test()
                self.assertNotIn("SELF_TEST_OK", output.getvalue())

    def test_original_rank_is_advisory_only(self):
        self.assertEqual(model.capability_tier("mistralai/mistral-large-4-1t-a52b"), 100)
        self.assertGreater(model.score_result({"model": "nvidia/nemotron-3-ultra-550b-a55b",
                                               "tool_ok": True, "elapsed_s": 2.0}), 0)
        self.assertLess(model.score_result({"model": "nvidia/nemotron-3-ultra-550b-a55b",
                                            "tool_ok": False, "elapsed_s": 1.0}), 0)

    def test_default_is_held_and_apply_refused(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(model.main([]), 2)
        self.assertIn("MODEL_EVALUATION_HELD", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            model.main(["--apply"])
        self.assertEqual(exc.exception.code, 2)

    def test_no_live_probe_or_configuration_writer(self):
        for name in ("load_env", "fetch_models", "probe_model", "apply_winners"):
            self.assertFalse(hasattr(model, name))
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(model.main(["--self-test"]), 0)
        self.assertIn("SELF_TEST_OK", output.getvalue())


if __name__ == "__main__":
    unittest.main()
