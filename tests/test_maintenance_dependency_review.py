"""Dependency changes must pass comparison gates on PR and merge-group events."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

import maintenance_profile as mp


class DependencyReviewTests(unittest.TestCase):
    repo = "edithatogo/digitalequity"
    pin = "b" * 40
    jobs = set(("alint codecov community conductor conflicts coverage dependency-policy "
                "dependency-review intake lock-inventory mutation opengrep policy privacy "
                "scorecard universal-health zizmor").split())
    common = {"policy", "lock-inventory", "privacy", "coverage", "mutation"}

    def outcomes(self, event):
        if event in {"pull_request", "merge_group"}:
            required = self.common | {"dependency-review"}
        elif event == "push":
            required = self.common | {"codecov", "intake", "conflicts"}
        else:
            required = self.jobs - {"codecov", "dependency-review"}
        return {name: {"result": "success" if name in required else "skipped"}
                for name in self.jobs}

    def report(self, event, outcomes):
        return mp.receipt(self.repo, self.pin, "a" * 40, outcomes, event, 7, 1)

    def test_healthy_applicable_jobs_pass_without_claiming_skipped_execution(self):
        for event in ("pull_request", "merge_group", "push", "schedule", "workflow_dispatch"):
            with self.subTest(event=event):
                outcomes = self.outcomes(event)
                result = self.report(event, outcomes)
                self.assertTrue(result["all_passed"])
                self.assertEqual(result["unexpected_skips"], [])
                self.assertEqual(set(result["expected_skips"]),
                                 {name for name, row in outcomes.items() if row["result"] == "skipped"})

    def test_missing_comparison_evidence_is_not_accepted(self):
        outcomes = self.outcomes("pull_request")
        del outcomes["dependency-review"]
        with self.assertRaisesRegex(ValueError, "incomplete job set"):
            self.report("pull_request", outcomes)

    def test_failed_cancelled_or_skipped_review_blocks_pr_and_merge_group(self):
        for event in ("pull_request", "merge_group"):
            for outcome in ("failure", "cancelled", "skipped"):
                with self.subTest(event=event, outcome=outcome):
                    outcomes = self.outcomes(event)
                    outcomes["dependency-review"]["result"] = outcome
                    result = self.report(event, outcomes)
                    self.assertFalse(result["all_passed"])
                    if outcome == "skipped":
                        self.assertIn("dependency-review", result["unexpected_skips"])
                    env = {"GITHUB_SHA": "a" * 40, "JOB_RESULTS": json.dumps(outcomes),
                           "GITHUB_EVENT_NAME": event, "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "1"}
                    with patch.dict(mp.os.environ, env), patch.object(mp.subprocess, "check_output", return_value=self.pin), \
                            patch("sys.argv", ["maintenance_profile.py", "--repo", self.repo,
                                               "--pin", self.pin, "--receipt"]), \
                            contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(mp.main(), 1)

    def test_event_ineligible_job_execution_cannot_qualify_the_receipt(self):
        outcomes = self.outcomes("pull_request")
        outcomes["codecov"]["result"] = "success"
        self.assertFalse(self.report("pull_request", outcomes)["all_passed"])

    def test_comparison_uses_native_graph_without_executing_candidate_source(self):
        import yaml

        workflow = yaml.load(mp.render(self.repo, self.pin)[mp.WORKFLOW], Loader=yaml.BaseLoader)
        job = workflow["jobs"]["dependency-review"]
        self.assertEqual(job["if"], "github.event_name == 'pull_request' || github.event_name == 'merge_group'")
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertNotIn("permissions", job)
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertEqual(job["timeout-minutes"], "5")
        step, = job["steps"]
        self.assertEqual(step["uses"], "actions/dependency-review-action@bbc44d14a204704ccc493733616cd1e93a0321ec")
        self.assertEqual(step["with"], {
            "fail-on-severity": "low", "fail-on-scopes": "runtime, development, unknown",
            "comment-summary-in-pr": "never", "show-openssf-scorecard": "false",
            "retry-on-snapshot-warnings": "true", "retry-on-snapshot-warnings-timeout": "60",
        })
        self.assertNotIn("continue-on-error", job)
        self.assertNotIn("continue-on-error", step)
        self.assertEqual(set(step), {"uses", "with"})


if __name__ == "__main__":
    unittest.main()
