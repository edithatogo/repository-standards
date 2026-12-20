"""Align's observed source binding and separately owned assurance scopes."""
import copy
import json
import unittest
from unittest.mock import patch

import yaml

import maintenance_profile as mp


class AlignMaintenanceProfileTests(unittest.TestCase):
    repo = "edithatogo/align"
    pin = "b" * 40
    external = {"coverage", "codecov", "mutation", "conductor"}

    def files(self):
        return mp.render(self.repo, self.pin)

    def workflow(self):
        return yaml.load(self.files()[mp.WORKFLOW], Loader=yaml.BaseLoader)

    def test_observed_identity_and_workflows_are_bound_without_retry_qualification(self):
        policy = mp.PROFILE["consumers"][self.repo]
        self.assertEqual(policy["repository_id"], 1501778668)
        self.assertEqual(policy["rust"], "1.100.1")
        self.assertIs(policy["startup_retry_qualified"], False)
        self.assertEqual(policy["observation_revision"], "4ab26f80a05d21df46787f27cf74ebd2e4ede407")
        self.assertEqual([(w["workflow_id"], w["workflow_path"], w["workflow_sha"]) for w in policy["workflows"]], [
            (459009293, ".github/workflows/ci.yml", "5e1b01e5b99318a5878c3f0397191e32d62236d6"),
            (459038048, ".github/workflows/conductor-plan.yml", "6b3d3dd2cc21dd1a0c0460bf590f3edb0b913083"),
        ])
        registry = json.loads((mp.ROOT / "registry/repositories.json").read_bytes())["repositories"]
        entry = next(r for r in registry if r["repository"] == self.repo)
        self.assertEqual((entry["repository_id"], entry["profile"], entry["release_maturity"]),
                         (1501778668, "rust", "not_released"))

    def test_generated_caller_owns_no_duplicate_measurement_mutation_or_controller(self):
        workflow = self.workflow()
        jobs = workflow["jobs"]
        self.assertFalse(set(jobs) & self.external)
        self.assertEqual(set(jobs["evidence"]["needs"]), set(jobs) - {"evidence"})
        self.assertEqual(jobs["opengrep"]["with"]["source_path"], "scripts")
        text = self.files()[mp.WORKFLOW].decode()
        self.assertNotIn("maintenance_mutation.py", text)
        self.assertNotIn("cargo llvm-cov", text)
        self.assertNotIn("CONDUCTOR_CYCLE_ENABLED", text)
        self.assertNotIn("skills/conductor", text)
        self.assertNotIn("Digital Equity", text)
        self.assertIn("test -s project/conductor/standards-lock.json", text)
        self.assertNotIn("reviewed-gitlink", text)
        events = self.files()[mp.EVENTS].decode()
        self.assertIn("false &&", events)
        self.assertIn("maintenance_event_receipt.py", events)

    def test_external_results_stay_unobserved_when_all_managed_jobs_pass(self):
        jobs = set(self.workflow()["jobs"]) - {"evidence"}
        for event in ("pull_request", "merge_group", "push", "schedule", "workflow_dispatch"):
            required = {"policy", "lock-inventory", "privacy"}
            if event in {"pull_request", "merge_group"}:
                required.add("dependency-review")
            if event == "push":
                required.update({"intake", "conflicts"})
            if event in {"schedule", "workflow_dispatch"}:
                required = jobs - {"dependency-review"}
            results = {name: {"result": "success" if name in required else "skipped"} for name in jobs}
            with self.subTest(event=event):
                receipt = mp.receipt(self.repo, self.pin, "a" * 40, results, event, 7, 1)
                self.assertTrue(receipt["all_passed"])
                self.assertEqual(receipt["all_passed_scope"], "managed_jobs_only")
                self.assertFalse(receipt["external_assurance_complete"])
                self.assertEqual(set(receipt["external_assurance"]), self.external)
                self.assertEqual({r["status"] for r in receipt["external_assurance"].values()}, {"not_observed"})
                self.assertEqual(set(receipt["expected_skips"]), jobs - required)
                self.assertFalse(receipt["unexpected_skips"])

    def test_missing_failed_or_extra_results_cannot_be_hidden_by_external_ownership(self):
        jobs = set(self.workflow()["jobs"]) - {"evidence"}
        required = {"policy", "lock-inventory", "privacy", "dependency-review"}
        results = {name: {"result": "success" if name in required else "skipped"} for name in jobs}
        baseline = mp.receipt(self.repo, self.pin, "a" * 40, results, "pull_request", 7, 1)
        self.assertTrue(baseline["all_passed"])
        for name in required:
            for outcome in ("failure", "cancelled", "skipped"):
                changed = {**results, name: {"result": outcome}}
                with self.subTest(job=name, outcome=outcome):
                    report = mp.receipt(self.repo, self.pin, "a" * 40, changed, "pull_request", 7, 1)
                    self.assertFalse(report["all_passed"])
        for changed in ({k: v for k, v in results.items() if k != "privacy"},
                        {**results, "coverage": {"result": "success"}}):
            with self.assertRaisesRegex(ValueError, "job set"):
                mp.receipt(self.repo, self.pin, "a" * 40, changed, "pull_request", 7, 1)

    def test_external_scope_requires_reviewed_workflow_and_bounded_safe_inputs(self):
        original = mp.PROFILE["consumers"][self.repo]
        candidates = []
        for mutate in (
            lambda p: p["external_jobs"].update(privacy=p["external_jobs"]["coverage"]),
            lambda p: p["external_jobs"]["coverage"].update(workflow_id=1),
            lambda p: p["external_jobs"]["coverage"].update(status="passed"),
            lambda p: p["external_jobs"].pop("codecov"),
            lambda p: p.update(opengrep_source_path="../outside"),
            lambda p: p.update(external_conductor_contract="conductor/x;echo.json"),
            lambda p: p.update(gitlink="skills/conductor@" + "a" * 40),
        ):
            candidate = copy.deepcopy(original)
            mutate(candidate)
            candidates.append(candidate)
        for candidate in candidates:
            with self.subTest(candidate=candidate), patch.dict(mp.PROFILE["consumers"], {self.repo: candidate}):
                with self.assertRaises(ValueError):
                    self.files()


if __name__ == "__main__":
    unittest.main()
