"""Exercise both hosted caller boundaries and the actual receipt acceptance code."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/reusable-ai-sec-dapane.yml"
PRODUCER = "3ff738d70e32be985b924b47bc56d71f3b8a2d2a"
CONSUMER_POLICY = "d71c7e8614a6e570b4970600a8a65307958d4d9b"
RCAGENT_POLICY = "b5a12d0e53467b553d813e224a0b14ef080d9327"
IMAGE = "localhost/offline-ai-security@sha256:" + "a" * 64
CONTROLS = ["runtime", "network-preflight", "manifest-binding", "asset-preflight",
            "gitleaks-fixtures", "sast-fixtures", "dlp-model", "promptfoo-mock"]


class DapaneHostedWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.document = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        self.job = self.document["jobs"]["offline-security"]
        self.steps = self.job["steps"]
        self.named = {step["name"]: step for step in self.steps if "name" in step}
        self.receipt_step = self.named["Bind the reviewed image and exact Dapane source"]
        self.receipt_code = self.receipt_step["run"].split("python -I - <<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]

    def test_read_only_actions_and_immutable_distinct_policy_inputs(self):
        self.assertEqual(self.document["permissions"], {"contents": "read"})
        self.assertEqual(set(self.document["on"]), {"workflow_call"})
        self.assertEqual(set(self.document["jobs"]), {"offline-security"})
        self.assertEqual(self.job["runs-on"], "ubuntu-24.04")
        self.assertNotIn("secrets", self.job)
        for step in self.steps:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^[\w/-]+@[0-9a-f]{40}$")
            if step.get("uses", "").startswith("actions/checkout@"):
                self.assertEqual(step["with"]["persist-credentials"], "false")
                self.assertEqual(step["with"]["submodules"], "false")
        policies = {step["with"]["path"]: step["with"]["ref"] for step in self.steps
                    if step.get("with", {}).get("repository") == "edithatogo/repository-standards"}
        self.assertEqual(policies, {"policy": "${{ steps.profile.outputs.consumer_policy }}",
                                    "image-policy": PRODUCER})
        self.assertEqual(self.named["Checkout consumer without credentials"]["with"]["fetch-depth"], "0")

    def scope(self, **overrides):
        environment = {**os.environ, "GITHUB_REPOSITORY": "edithatogo/dapane",
                       "EVENT_NAME": "pull_request", "PR_REPOSITORY": "edithatogo/dapane",
                       "HOSTED": "true", "VERIFY_MODEL": "true", "ENFORCE_AI": "false",
                       "GITHUB_OUTPUT": os.devnull, **overrides}
        return subprocess.run(["bash", "-c", self.steps[0]["run"]], env=environment,
                              capture_output=True, text=True, check=False, timeout=5)

    def test_actual_scope_guard_accepts_only_supported_caller_events(self):
        for repository in ("edithatogo/dapane", "edithatogo/rcagent"):
            for event in ("pull_request", "push", "workflow_dispatch"):
                with self.subTest(repository=repository, event=event):
                    self.assertEqual(self.scope(EVENT_NAME=event, GITHUB_REPOSITORY=repository,
                                                PR_REPOSITORY=repository).returncode, 0)

    def test_actual_scope_selects_only_the_received_policy_for_each_repository(self):
        for repository, policy, prefix in (
            ("edithatogo/dapane", CONSUMER_POLICY, "dapane"),
            ("edithatogo/rcagent", RCAGENT_POLICY, "rcagent"),
        ):
            with self.subTest(repository=repository), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "outputs"
                result = self.scope(GITHUB_REPOSITORY=repository, PR_REPOSITORY=repository,
                                    GITHUB_OUTPUT=str(output))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertRegex(policy, r"^[0-9a-f]{40}$")
                self.assertTrue(output.exists())
                self.assertEqual(dict(line.split("=", 1) for line in output.read_text().splitlines()),
                                 {"consumer_policy": policy, "evidence_prefix": prefix})

    def test_rcagent_scope_rejects_enforcement_model_opt_out_and_foreign_pr(self):
        for change in ({"ENFORCE_AI": "true"}, {"ENFORCE_AI": ""},
                       {"VERIFY_MODEL": "false"}, {"HOSTED": "false"},
                       {"PR_REPOSITORY": "someone/rcagent"},
                       {"EVENT_NAME": "pull_request_target"}, {"EVENT_NAME": "schedule"}):
            with self.subTest(change=change):
                environment = {"GITHUB_REPOSITORY": "edithatogo/rcagent",
                               "PR_REPOSITORY": "edithatogo/rcagent", **change}
                self.assertNotEqual(self.scope(**environment).returncode, 0)

    def test_dapane_existing_enforced_profile_is_not_removed(self):
        self.assertEqual(self.scope(ENFORCE_AI="true").returncode, 0)

    def test_actual_scope_guard_rejects_weakened_model_foreign_repo_and_events(self):
        for change in ({"GITHUB_REPOSITORY": "edithatogo/aegisworkbench"},
                       {"HOSTED": "false"}, {"VERIFY_MODEL": "false"},
                       {"PR_REPOSITORY": "someone/dapane"},
                       {"EVENT_NAME": "pull_request_target"}, {"EVENT_NAME": "schedule"}):
            with self.subTest(change=change):
                self.assertNotEqual(self.scope(**change).returncode, 0)

    def test_rebuilt_review_precedes_consumer_with_isolation_and_model_preserved(self):
        preparation = self.named["Rebuild the reviewed image and exercise all eight controls"]
        self.assertIn('--gitleaks-reviewed-build', preparation["run"])
        self.assertNotIn('--gitleaks-candidate-evidence-only', preparation["run"])
        review = self.named["Enforce the Wolfi vulnerability review"]
        scan = self.named["Scan the exact source without container networking"]
        self.assertLess(self.steps.index(review), self.steps.index(scan))
        self.assertIn('image-policy/security/offline-ai/provision/review_wolfi_image.py', review["run"])
        for control in ("--network none", "--read-only", "--cap-drop ALL",
                        "--security-opt no-new-privileges", "--user 65534:65534",
                        "/tmp:rw,noexec,nosuid,size=512m", "-e VERIFY_SCANNER_MODEL",
                        "exec bash /policy/security/offline-ai/run.sh --hosted-sast"):
            self.assertIn(control, scan["run"])
        self.assertEqual(scan["env"]["VERIFY_SCANNER_MODEL"], "${{ inputs.verify_scanner_model }}")
        self.assertNotIn("qualify_archive", WORKFLOW.read_text())

    def test_all_embedded_shell_has_valid_syntax(self):
        for step in self.steps:
            if "run" in step:
                with self.subTest(step=step.get("name")):
                    result = subprocess.run(["bash", "-n"], input=step["run"], text=True,
                                            capture_output=True, timeout=5)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_central_qualification_rebuilds_same_producer_and_enforces_live_review(self):
        workflow = yaml.load((ROOT / ".github/workflows/offline-image-qualification.yml").read_text(),
                             Loader=yaml.BaseLoader)
        self.assertIn(".github/workflows/reusable-ai-sec-dapane.yml", workflow["on"]["pull_request"]["paths"])
        self.assertIn("tests/test_dapane_hosted_workflow.py", workflow["on"]["pull_request"]["paths"])
        job = workflow["jobs"]["dapane-image-controls"]
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertIn("github.repository == 'edithatogo/repository-standards'", job["if"])
        checkout = job["steps"][0]["with"]
        self.assertEqual(checkout["ref"], PRODUCER)
        self.assertEqual(checkout["persist-credentials"], "false")
        # Both receiving jobs use the immutable producer's reviewed runtimes.
        for receiving_job in (job, self.job):
            versions = [step["with"]["node-version"] for step in receiving_job["steps"]
                        if step.get("uses", "").startswith("actions/setup-node@")]
            self.assertEqual(versions, ["24.24.0"])
            pythons = [step["with"]["python-version"] for step in receiving_job["steps"]
                       if step.get("uses", "").startswith("actions/setup-python@")]
            self.assertEqual(pythons, ["3.15.3"])
        setup = self.named["Verify the hosted source and runtime"]["run"]
        self.assertIn('--python 3.15.3', setup)
        self.assertIn('sys.version_info[:3] == (3, 15, 3)', setup)
        commands = [step["run"] for step in job["steps"] if "run" in step]
        self.assertIn("--gitleaks-reviewed-build", commands[0])
        self.assertTrue(any("review_wolfi_image.py" in command for command in commands))
        for step in job["steps"]:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^[\w/-]+@[0-9a-f]{40}$")
            if "run" in step:
                result = subprocess.run(["bash", "-n"], input=step["run"], text=True,
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 0, result.stderr)

    def records(self):
        manifest = b'{"synthetic": "asset-inventory"}\n'
        grype = b'{"synthetic": "all-layers-report"}\n'
        report_hash = hashlib.sha256(grype).hexdigest()
        return {
            "asset-manifest.json": manifest,
            "vulnerability/grype.json": grype,
            "qualification.json": {
                "status": "passed", "policy_commit": PRODUCER, "image": IMAGE,
                "stages": [{"name": name, "status": "passed"} for name in CONTROLS],
                "asset_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            },
            "hosted-execution.json": {
                "status": "passed", "last_stage": "complete", "policy_commit": PRODUCER,
                "gitleaks_reviewed_build": True, "gitleaks_candidate_evidence_only": False,
                "scanner_network_access": False, "runner_registration_qualified": False,
                "release_qualified": False,
            },
            "vulnerability/receipt.json": {
                "status": "review_pending", "scope": "all-layers", "last_stage": "complete",
                "image": IMAGE, "ignored_matches": 0, "matches": 1,
                "database_sha256": "b" * 64, "evidence_sha256": {"grype.json": report_hash},
            },
            "wolfi-image-disposition.json": {
                "status": "passed", "image": IMAGE, "ignored_matches": 0,
                "database_sha256": "b" * 64, "report_sha256": report_hash,
                "findings": [{"disposition": "verified_backport"}],
            },
        }

    def run_receipt(self, records=None, **overrides):
        records = self.records() if records is None else records
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory) / "offline-runtime/evidence"
            for name, content in records.items():
                path = evidence / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
            environment = {**os.environ, "RUNNER_TEMP": directory, "CANDIDATE_IMAGE": IMAGE,
                           "TARGET_SHA": "c" * 40, "GITHUB_REPOSITORY": "edithatogo/dapane",
                           "CONSUMER_OUTCOME": "success", "VERIFY_SCANNER_MODEL": "true",
                           "CONSUMER_POLICY_SHA": CONSUMER_POLICY, "ENFORCE_AI": "false",
                           "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1", **overrides}
            result = subprocess.run([sys.executable, "-I", "-c", self.receipt_code],
                                    env=environment, capture_output=True, text=True, timeout=10)
            prefix = "rcagent" if environment["GITHUB_REPOSITORY"] == "edithatogo/rcagent" else "dapane"
            output = evidence / f"{prefix}-hosted-receipt.json"
            receipt = json.loads(output.read_bytes()) if output.exists() else None
            return result, receipt

    def test_actual_receipt_code_binds_both_policies_image_source_and_model(self):
        result, receipt = self.run_receipt()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(receipt["image_producer_commit"], PRODUCER)
        self.assertEqual(receipt["consumer_policy_commit"], CONSUMER_POLICY)
        self.assertEqual(receipt["consumer_commit"], "c" * 40)
        self.assertEqual(receipt["image"], IMAGE)
        self.assertTrue(receipt["scanner_model_verified"])
        self.assertFalse(receipt["release_qualified"])
        self.assertFalse(receipt["runner_registration_qualified"])

    def test_rcagent_receipt_preserves_the_same_image_and_bounded_scanner_contract(self):
        result, receipt = self.run_receipt(GITHUB_REPOSITORY="edithatogo/rcagent",
                                          CONSUMER_POLICY_SHA=RCAGENT_POLICY)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(receipt["kind"], "rcagent-hosted-offline-security")
        self.assertEqual(receipt["repository"], "edithatogo/rcagent")
        self.assertEqual(receipt["consumer_policy_commit"], RCAGENT_POLICY)
        self.assertEqual(receipt["image_producer_commit"], PRODUCER)
        self.assertEqual(receipt["image_controls"], CONTROLS)
        self.assertTrue(receipt["scanner_model_verified"])
        self.assertTrue(receipt["consumer_scan_passed"])
        for field in ("scanner_network_access", "application_adapters_qualified",
                      "image_redistribution_qualified", "release_qualified",
                      "runner_registration_qualified"):
            self.assertFalse(receipt[field])

    def test_receipt_rejects_cross_repository_policy_and_rcagent_enforcement(self):
        for changes in (
            {"CONSUMER_POLICY_SHA": RCAGENT_POLICY},
            {"CONSUMER_POLICY_SHA": "a" * 40},
            {"GITHUB_REPOSITORY": "edithatogo/rcagent", "CONSUMER_POLICY_SHA": CONSUMER_POLICY},
            {"GITHUB_REPOSITORY": "edithatogo/rcagent", "CONSUMER_POLICY_SHA": RCAGENT_POLICY,
             "ENFORCE_AI": "true"},
        ):
            with self.subTest(changes=changes):
                result, receipt = self.run_receipt(**changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(receipt)

    def test_receipt_rejects_missing_failed_and_empty_image_controls(self):
        for stages in ([], [{"name": name, "status": "passed"} for name in CONTROLS[:-1]],
                       [{"name": name, "status": "skipped"} for name in CONTROLS]):
            with self.subTest(stages=stages):
                records = self.records()
                records["qualification.json"]["stages"] = stages
                result, receipt = self.run_receipt(records)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(receipt)

    def test_receipt_rejects_unreviewed_candidate_wrong_image_policy_or_report(self):
        mutations = [
            ("hosted-execution.json", "gitleaks_reviewed_build", False),
            ("hosted-execution.json", "gitleaks_candidate_evidence_only", True),
            ("hosted-execution.json", "scanner_network_access", True),
            ("qualification.json", "policy_commit", CONSUMER_POLICY),
            ("qualification.json", "image", IMAGE[:-1] + "b"),
            ("qualification.json", "asset_manifest_sha256", "0" * 64),
            ("vulnerability/receipt.json", "scope", "squashed"),
            ("vulnerability/receipt.json", "ignored_matches", 1),
            ("vulnerability/receipt.json", "matches", 0),
            ("wolfi-image-disposition.json", "status", "blocked"),
            ("wolfi-image-disposition.json", "database_sha256", "0" * 64),
            ("wolfi-image-disposition.json", "report_sha256", "0" * 64),
            ("wolfi-image-disposition.json", "findings", [{"disposition": "unreviewed"}]),
        ]
        for name, field, value in mutations:
            with self.subTest(name=name, field=field):
                records = deepcopy(self.records())
                records[name][field] = value
                result, receipt = self.run_receipt(records)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(receipt)

    def test_receipt_rejects_failed_consumer_model_opt_out_and_wrong_target(self):
        for change in ({"CONSUMER_OUTCOME": "failure"}, {"VERIFY_SCANNER_MODEL": "false"},
                       {"TARGET_SHA": "main"}, {"GITHUB_REPOSITORY": "other/repository"}):
            with self.subTest(change=change):
                result, receipt = self.run_receipt(**change)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(receipt)

    def test_receipt_rejects_missing_evidence_and_changed_actual_bytes(self):
        for name in ("qualification.json", "wolfi-image-disposition.json", "vulnerability/grype.json"):
            with self.subTest(missing=name):
                records = self.records()
                del records[name]
                result, receipt = self.run_receipt(records)
                self.assertNotEqual(result.returncode, 0)
                self.assertIsNone(receipt)
        records = self.records()
        records["vulnerability/grype.json"] = b'{"synthetic": "changed-report"}'
        result, receipt = self.run_receipt(records)
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(receipt)


if __name__ == "__main__":
    unittest.main()
