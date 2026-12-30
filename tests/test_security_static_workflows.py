"""Permission and artifact boundaries for the new static profile callers."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

import security_reports as reports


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
                self.assertEqual(job["outputs"], {
                    "publication-artifact-id": "${{ steps.static.outputs.publication-artifact-id }}",
                })
                gate = steps[-1]
                self.assertEqual(gate["env"]["SCAN_EXIT"], "${{ steps.static.outputs.exit-code }}")
                self.assertIn('exit "$SCAN_EXIT"', gate["run"])
                self.assertIn("Missing scanner gate", gate["run"])

    def test_enforcement_uses_received_producer_independently_of_candidate(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/security-python.yml").read_text())
        events = workflow.get("on", workflow.get(True))
        self.assertEqual(set(events), {"pull_request", "push", "merge_group", "workflow_dispatch"})
        jobs = workflow["jobs"]
        candidate = next(step for step in jobs["python-security"]["steps"] if step.get("id") == "static")
        self.assertEqual(candidate["uses"], "./.github/actions/security-static")
        self.assertNotIn("enforce-admitted", candidate["with"])
        enforced = jobs["python-security-enforced"]
        self.assertEqual(enforced["permissions"], {"contents": "read"})
        self.assertEqual(enforced["runs-on"], "ubuntu-24.04")
        self.assertEqual(enforced["timeout-minutes"], 10)
        for field in ("needs", "if", "continue-on-error", "outputs"):
            self.assertNotIn(field, enforced)
        self.assertFalse(enforced["steps"][0]["with"]["persist-credentials"])
        scanner = next(step for step in enforced["steps"] if step.get("id") == "static")
        self.assertEqual(scanner["uses"],
                         "edithatogo/repository-standards/.github/actions/security-static@"
                         "cfa1392c7939bc201b591684a1ce7d2a63f7f770")
        self.assertEqual(scanner["with"], {"profile": "python-security", "public-paths": "false",
                                           "enforce-admitted": "true"})
        for step in enforced["steps"]:
            self.assertNotIn("if", step)
            self.assertNotIn("continue-on-error", step)
        self.assertEqual(enforced["steps"][-1]["env"]["SCAN_EXIT"], "${{ steps.static.outputs.exit-code }}")
        self.assertEqual(jobs["python-security-sarif"]["needs"], "python-security")
        publishers = [job for job in jobs.values() if job.get("permissions", {}).get("security-events") == "write"]
        self.assertEqual(publishers, [jobs["python-security-sarif"]])

    def test_presentation_is_explicit_public_trusted_event_without_source_execution(self):
        for filename, job_id in (("zizmor.yml", "sarif"), ("security-python.yml", "python-security-sarif")):
            with self.subTest(filename=filename):
                workflow = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text())
                job = workflow["jobs"][job_id]
                self.assertEqual(job["permissions"], {"contents": "read", "actions": "read", "security-events": "write"})
                condition = job["if"]
                for guard in ("vars.SECURITY_STATIC_SARIF == 'true'", "github.event.repository.private == false",
                              "github.event_name == 'push'", "outputs.publication-artifact-id != ''",
                              "!cancelled()"):
                    self.assertIn(guard, condition)
                self.assertNotIn("pull_request", condition)
                for step in job["steps"]:
                    self.assertNotIn("run", step)
                    self.assertNotIn("actions/checkout", step.get("uses", ""))
                download = job["steps"][0]["with"]
                self.assertEqual(download["digest-mismatch"], "error")
                self.assertIn("outputs.publication-artifact-id", download["artifact-ids"])

    def test_composite_keeps_acquisition_separate_and_uploads_only_normalized_files(self):
        action = yaml.safe_load((ROOT / ".github/actions/security-static/action.yml").read_text())
        steps = action["runs"]["steps"]
        prepare = next(step for step in steps if step.get("id") == "prepare")
        scan = next(step for step in steps if step.get("id") == "scan")
        upload = next(step for step in steps if step.get("id") == "artifact")
        self.assertIn("security_tooling.py\" acquire", prepare["run"])
        self.assertNotIn("acquire", scan["run"])
        self.assertEqual(action["inputs"]["enforce-admitted"]["default"], "false")
        self.assertEqual(scan["env"]["CONSUMER_REPOSITORY"], "${{ github.repository }}")
        self.assertEqual(scan["env"]["CONSUMER_REPOSITORY_ID"], "${{ github.repository_id }}")
        self.assertNotIn("${{", scan["run"])
        self.assertIn("security_scanners.py", scan["run"])
        self.assertEqual([line.rsplit("/", 1)[-1] for line in upload["with"]["path"].splitlines()],
                         ["reports.json", "results.sarif", "metrics.json"])
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertIn("github.run_attempt", upload["with"]["name"])
        self.assertIn("github.job", upload["with"]["name"])
        self.assertEqual(action["outputs"]["publication-artifact-id"]["value"],
                         "${{ steps.scan.outputs.reports-complete == 'true' && "
                         "steps.artifact.outcome == 'success' && steps.artifact.outputs.artifact-id || '' }}")

    def test_actual_composite_shell_separates_findings_errors_and_no_scope(self):
        action = yaml.safe_load((ROOT / ".github/actions/security-static/action.yml").read_text())
        scan = next(step for step in action["runs"]["steps"] if step.get("id") == "scan")
        tool = {"name": "opengrep", "version": "1.33.1", "sha256": "a" * 64, "rules_sha256": "b" * 64}
        source = {"commit": "c" * 40, "inventory_sha256": "d" * 64, "config_sha256": "e" * 64}
        coverage = {"selected": 1, "scanned": 1, "skipped": 0}
        complete = reports.build_report(tool, source, coverage, [])
        blocking = reports.build_report(tool, source, coverage,
                                        [{"rule_id": "inert.rule", "severity": "warning"}], exit_code=1)
        incomplete = reports.build_report(tool, source,
                                          {"selected": 1, "scanned": 0, "skipped": 1}, [], mode="advisory")
        not_applicable = reports.build_report(tool, source,
                                             {"selected": 0, "scanned": 0, "skipped": 0}, [],
                                             status="not_applicable", exit_code=None)
        cases = (
            ("clean", 0, complete, True), ("blocking", 1, blocking, True),
            ("coverage", 2, incomplete, False), ("unexpected", 7, complete, False),
            ("no_scope", 0, not_applicable, False), ("missing", 0, None, False),
            ("invalid", 0, {}, False), ("mismatched_coverage", 0, incomplete, False),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copyfile(ROOT / "scripts/security_reports.py", scripts / "security_reports.py")
            (scripts / "security_scanners.py").write_text(
                "import os\nfrom pathlib import Path\n"
                "payload = os.environ.get('INERT_REPORT')\n"
                "if payload:\n"
                "    (Path(os.environ['REPORT_DIRECTORY']) / 'reports.json').write_text(payload)\n"
                "raise SystemExit(int(os.environ['INERT_EXIT']))\n"
            )
            binaries = root / "bin"
            binaries.mkdir()
            (binaries / "python").write_text('#!/bin/sh\nexec "$INERT_PYTHON" "$@"\n')
            (binaries / "python").chmod(0o755)
            for name, exit_code, report, admitted in cases:
                with self.subTest(case=name):
                    output = root / f"{name}.outputs"
                    report_directory = root / name
                    report_directory.mkdir()
                    environment = dict(os.environ, PRODUCER=str(root), PROFILE="python-security",
                                       PUBLIC_PATHS="false", ENFORCE_ADMITTED="false", TOOL_DIRECTORY=str(root),
                                       REPORT_DIRECTORY=str(report_directory), GITHUB_WORKSPACE=str(root),
                                       GITHUB_OUTPUT=str(output), INERT_EXIT=str(exit_code), INERT_PYTHON=sys.executable,
                                       INERT_REPORT=json.dumps([report]) if report is not None else "",
                                       PATH=str(binaries) + os.pathsep + os.environ["PATH"])
                    result = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", scan["run"]],
                                            env=environment, capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    values = dict(line.split("=", 1) for line in output.read_text().splitlines())
                    self.assertEqual(values["exit-code"], str(exit_code), result.stderr)
                    self.assertEqual(values.get("reports-complete") == "true", admitted)

    def test_caller_enforces_scan_gate_even_when_findings_are_publishable(self):
        for filename, job_id in (("zizmor.yml", "zizmor"), ("security-python.yml", "python-security"),
                                 ("security-python.yml", "python-security-enforced")):
            workflow = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text())
            gate = workflow["jobs"][job_id]["steps"][-1]["run"]
            for value, expected in (("0", 0), ("1", 1), ("2", 2), ("7", 2), ("", 2)):
                with self.subTest(filename=filename, job=job_id, scan_exit=value):
                    result = subprocess.run(["bash", "-eo", "pipefail", "-c", gate],
                                            env=dict(os.environ, SCAN_EXIT=value),
                                            capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, expected)

    def test_actual_composite_opt_in_passes_identity_and_rejects_wrong_profile(self):
        action = yaml.safe_load((ROOT / ".github/actions/security-static/action.yml").read_text())
        scan = next(step for step in action["runs"]["steps"] if step.get("id") == "scan")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copyfile(ROOT / "scripts/security_reports.py", scripts / "security_reports.py")
            (scripts / "security_scanners.py").write_text(
                "import json, os, sys\nfrom pathlib import Path\n"
                "Path(os.environ['INERT_ARGUMENTS']).write_text(json.dumps(sys.argv[1:]))\n"
            )
            binaries = root / "bin"
            binaries.mkdir()
            (binaries / "python").write_text('#!/bin/sh\nexec "$INERT_PYTHON" "$@"\n')
            (binaries / "python").chmod(0o755)
            for profile, flag, expected in (("python-security", "true", 0),
                                             ("workflow-security", "true", 2),
                                             ("python-security", "invalid", 2)):
                with self.subTest(profile=profile, flag=flag):
                    arguments = root / f"{profile}-{flag}.json"
                    output = root / f"{profile}-{flag}.outputs"
                    environment = dict(os.environ, PRODUCER=str(root), PROFILE=profile,
                                       PUBLIC_PATHS="false", ENFORCE_ADMITTED=flag,
                                       CONSUMER_REPOSITORY="owner/repository", CONSUMER_REPOSITORY_ID="1234",
                                       TOOL_DIRECTORY=str(root), REPORT_DIRECTORY=str(root),
                                       GITHUB_WORKSPACE=str(root), GITHUB_OUTPUT=str(output),
                                       INERT_ARGUMENTS=str(arguments), INERT_PYTHON=sys.executable,
                                       PATH=str(binaries) + os.pathsep + os.environ["PATH"])
                    result = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", scan["run"]],
                                            env=environment, capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    if expected:
                        self.assertFalse(arguments.exists())
                    else:
                        self.assertEqual(json.loads(arguments.read_text())[-5:],
                                         ["--enforce-admitted", "--repository", "owner/repository",
                                          "--repository-id", "1234"])


if __name__ == "__main__":
    unittest.main()
