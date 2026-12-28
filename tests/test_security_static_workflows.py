"""Permission and artifact boundaries for the new static profile callers."""
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class StaticWorkflowTests(unittest.TestCase):
    def test_core_jobs_have_no_upload_authority_and_require_the_returned_gate(self):
        for filename, job_id in (("zizmor.yml", "zizmor"), ("security-python.yml", "python-security")):
            with self.subTest(filename=filename):
                workflow = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text())
                job = workflow["jobs"][job_id]
                self.assertEqual(job["permissions"], {"contents": "read"})
                steps = job["steps"]
                self.assertEqual(steps[0]["with"]["persist-credentials"], False)
                scan = next(step for step in steps if step.get("id") == "static")
                self.assertEqual(scan["uses"], "./.github/actions/security-static")
                self.assertNotIn("continue-on-error", scan)
                gate = steps[-1]
                self.assertEqual(gate["env"]["SCAN_EXIT"], "${{ steps.static.outputs.exit-code }}")
                self.assertIn('exit "$SCAN_EXIT"', gate["run"])
                self.assertIn("Missing scanner gate", gate["run"])

    def test_presentation_is_explicit_public_trusted_event_without_source_execution(self):
        for filename, job_id in (("zizmor.yml", "sarif"), ("security-python.yml", "python-security-sarif")):
            with self.subTest(filename=filename):
                workflow = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text())
                job = workflow["jobs"][job_id]
                self.assertEqual(job["permissions"], {"contents": "read", "actions": "read", "security-events": "write"})
                condition = job["if"]
                for guard in ("vars.SECURITY_STATIC_SARIF == 'true'", "github.event.repository.private == false",
                              "github.event_name == 'push'"):
                    self.assertIn(guard, condition)
                self.assertNotIn("pull_request", condition)
                for step in job["steps"]:
                    self.assertNotIn("run", step)
                    self.assertNotIn("actions/checkout", step.get("uses", ""))
                download = job["steps"][0]["with"]
                self.assertEqual(download["digest-mismatch"], "error")
                self.assertIn("outputs.artifact-id", download["artifact-ids"])

    def test_composite_keeps_acquisition_separate_and_uploads_only_normalized_files(self):
        action = yaml.safe_load((ROOT / ".github/actions/security-static/action.yml").read_text())
        steps = action["runs"]["steps"]
        prepare = next(step for step in steps if step.get("id") == "prepare")
        scan = next(step for step in steps if step.get("id") == "scan")
        upload = next(step for step in steps if step.get("id") == "artifact")
        self.assertIn("security_tooling.py\" acquire", prepare["run"])
        self.assertNotIn("acquire", scan["run"])
        self.assertIn("security_scanners.py", scan["run"])
        self.assertEqual([line.rsplit("/", 1)[-1] for line in upload["with"]["path"].splitlines()],
                         ["reports.json", "results.sarif", "metrics.json"])
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertIn("github.run_attempt", upload["with"]["name"])


if __name__ == "__main__":
    unittest.main()
