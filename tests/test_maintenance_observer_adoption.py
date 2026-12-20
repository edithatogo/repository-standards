"""Inert observer installation, preservation, and exact native receiving evidence."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_inventory as inventory
import maintenance_observer_adoption as observer
import maintenance_profile as profile
from test_maintenance_adoption import tree
from test_maintenance_inventory import registry_entry, row


class ObserverAdoptionTests(unittest.TestCase):
    def setUp(self):
        self.repo = "edithatogo/pelican-bench"
        self.pin = "a" * 40
        self.policy = observer.policies()[self.repo]
        self.files = observer.render(self.repo, self.pin)
        self.entry = dict(registry_entry(), repository=self.repo,
                          repository_id=self.policy["repository_id"], profile="python")
        self.target = inventory.Snapshot(self.repo, self.policy["repository_id"], "main", "b" * 40,
                                         "c" * 40, tree(self.files), self.files.copy(), True, {})
        self.args = SimpleNamespace(mode="plan", component="pr-observer", target=self.repo,
                                    output=None, run_id="41")
        self.run = dict(id=41, workflow_id=42, path=observer.WORKFLOW, event="push",
                        head_branch="main", head_sha=self.target.revision,
                        repository={"id": self.target.repository_id},
                        head_repository={"id": self.target.repository_id},
                        run_attempt=1, status="completed", conclusion="success",
                        referenced_workflows=[{"path": observer.PRODUCER + "/" + observer.REUSABLE
                                              + "@" + self.pin, "sha": self.pin}])
        self.job = dict(id=43, name=observer.JOB, run_id=41, run_attempt=1,
                        head_sha=self.target.revision, status="completed", conclusion="success",
                        steps=[dict(name=name, status="completed", conclusion="success")
                               for name in sorted(observer.REQUIRED_STEPS)])
        self.skip = dict(self.job, id=44, name="validate", conclusion="skipped", steps=[])
        self.jobs = {"total_count": 2, "jobs": [self.job, self.skip]}
        self.meta = row(self.repo, self.target.repository_id)
        self.branch = dict(name="main", protected=True, commit={"sha": self.target.revision,
                           "commit": {"tree": {"sha": self.target.tree}}})
        self.workflow = dict(id=42, path=observer.WORKFLOW, state="active")

    def get(self, path):
        root = "/repos/" + self.repo
        return deepcopy({
            root: self.meta, root + "/branches/main": self.branch,
            root + "/actions/runs/41": self.run,
            root + "/actions/workflows/42": self.workflow,
            root + "/actions/runs/41/attempts/1/jobs?per_page=100": self.jobs,
        }[path])

    def execute(self, state="eligible"):
        load = mc.load
        with (patch.object(mc, "load", side_effect=lambda path: {"repositories": [self.entry]}
                           if path == "registry/repositories.json" else load(path)),
              patch.object(inventory, "discover", return_value=({"discovery_complete": True},
                           {self.repo: state})), patch.object(inventory, "source"),
              patch.object(inventory, "inspect_target", return_value=self.target)):
            return adoption.run(self.get, self.args, self.pin)

    def test_render_is_repeatable_and_preserves_explicit_local_requirements(self):
        self.assertEqual(observer.render(self.repo, self.pin), self.files)
        self.assertEqual(set(self.files), {observer.CONFIG, observer.WORKFLOW})
        config = json.loads(self.files[observer.CONFIG])
        expected = {"schema_version": 1, "repository": self.repo,
                    **{key: value for key, value in self.policy.items()
                       if key not in {"schedule", "wakeup_workflows"}},
                    "standards": {"repository": observer.PRODUCER, "revision": self.pin}}
        self.assertEqual(config, expected)
        self.assertEqual(config["required_checks"], self.policy["required_checks"])
        self.assertEqual(config["preservation_directives"], self.policy["preservation_directives"])
        self.assertIn(b"mode: validate", self.files[observer.WORKFLOW])
        self.assertIn(b"mode: observe", self.files[observer.WORKFLOW])
        self.assertNotIn(b"secrets:", self.files[observer.WORKFLOW])
        self.assertNotRegex(self.files[observer.WORKFLOW].decode(), r"(?m)^\s+(?:-\s*)?run:")
        self.assertEqual(self.files[observer.WORKFLOW].count(("@" + self.pin).encode()), 2)
        import yaml
        caller = yaml.load(self.files[observer.WORKFLOW], Loader=yaml.BaseLoader)
        self.assertEqual(caller["permissions"], dict.fromkeys(
            ("contents", "actions", "checks", "pull-requests", "statuses"), "read"))
        self.assertTrue(all("permissions" not in job for job in caller["jobs"].values()))
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "candidate"
            profile.write_fresh(destination, self.files)
            self.assertEqual(profile.drift(destination, self.files), [])
            with self.assertRaises(FileExistsError):
                profile.write_fresh(destination, self.files)

    def test_configuration_refuses_unenrolled_or_ambiguous_identity_and_authority(self):
        for repo, pin in [("edithatogo/unreviewed", self.pin), (self.repo, "main"),
                          (self.repo, "0" * 40), (self.repo, self.pin + "\n")]:
            with self.subTest(repo=repo, pin=pin), self.assertRaises(ValueError):
                observer.render(repo, pin)
        bad = deepcopy(mc.load("profiles/maintenance-observers.json"))
        cases = [("repository_id", True), ("default_branch", "main.lock"),
                 ("default_branch", "../main"), ("required_checks", []),
                 ("required_checks", ["test", "test"]), ("schedule", "* * * * *\nrun: false")]
        for key, value in cases:
            with self.subTest(key=key, value=value), patch.dict(bad["consumers"][self.repo], {key: value}), \
                    patch.object(observer.runtime, "load_enrollments", return_value=bad["consumers"]), \
                    self.assertRaises(ValueError):
                observer.render(self.repo, self.pin)
        for key, value in [("mode", "write"), ("max_prs_per_run", 3),
                           ("max_repair_iterations", True), ("track", "../other")]:
            with self.subTest(key=key, value=value), \
                    patch.dict(bad["consumers"][self.repo]["agent"], {key: value}), \
                    patch.object(observer.runtime, "load_enrollments", return_value=bad["consumers"]), \
                    self.assertRaises(ValueError):
                observer.render(self.repo, self.pin)

    def test_existing_files_are_only_review_proposals_and_no_other_file_changes(self):
        files = dict(self.files, **{"AGENTS.md": b"Keep local requirements", "renovate.json": b"{}"})
        files[observer.WORKFLOW] = b"Existing repository-owned observer\n"
        target = replace(self.target, files=files, items=tree(files))
        before = deepcopy(target)
        report, output = observer.preview(target, self.entry, self.pin)
        self.assertEqual(target, before)
        self.assertEqual(output, self.files)
        self.assertEqual(report["managed_drift"], [observer.WORKFLOW])
        self.assertEqual({entry["path"]: entry["action"] for entry in report["files"]},
                         {observer.CONFIG: "unchanged", observer.WORKFLOW: "review_update"})
        self.assertFalse(report["write_authorized"] or report["settings_changed"]
                         or report["native_checks_verified"])
        report, _ = observer.preview(self.target, self.entry, self.pin)
        self.assertEqual(report["managed_drift"], [])

    def test_renderer_and_runtime_share_boundaries(self):
        import repository_maintenance as runtime

        policy = deepcopy(mc.load("profiles/maintenance-observers.json"))
        spec = policy["consumers"][self.repo]
        spec["preservation_directives"] = [f"Preserve rule {index}" for index in range(16)]
        spec["required_checks"] = [str(index).zfill(3) + "x" * 117 for index in range(50)]
        spec["agent"]["track"] = "review.v1"
        with patch.object(observer.runtime, "load_enrollments", return_value=policy["consumers"]):
            config = json.loads(observer.render(self.repo, self.pin)[observer.CONFIG])
            context = runtime.validate_config(config, spec, repository=self.repo,
                                              repository_id=spec["repository_id"], default_branch="main",
                                              standards_revision=self.pin)
            self.assertEqual(context.track, "review.v1")
            for key, value in [
                ("preservation_directives", [f"Rule {index}" for index in range(17)]),
                ("required_checks", [f"Check {index}" for index in range(51)]),
                ("required_checks", ["x" * 121]), ("repository_id", 2**63),
            ]:
                with self.subTest(key=key), patch.dict(spec, {key: value}), self.assertRaises(ValueError):
                    observer.render(self.repo, self.pin)

    def test_wakeup_names_are_literal_and_exclude_observer_cycles(self):
        policy = deepcopy(mc.load("profiles/maintenance-observers.json"))
        for name in ["*", "CI?", "[CI]", "!CI", "CI+", *observer.OBSERVER_WORKFLOWS]:
            with self.subTest(name=name), patch.dict(policy["consumers"][self.repo], {"wakeup_workflows": [name]}), \
                    patch.object(observer.runtime, "load_enrollments", return_value=policy["consumers"]), \
                    self.assertRaises(ValueError):
                observer.render(self.repo, self.pin)

    def test_snapshot_identity_and_symlinks_are_not_treated_as_existing_regular_files(self):
        for change in [dict(repository_id=1), dict(branch="other"), dict(repository="edithatogo/other")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                observer.preview(replace(self.target, **change), self.entry, self.pin)
        items = deepcopy(self.target.items)
        items[0]["mode"] = "120000"
        with self.assertRaisesRegex(ValueError, "unsafe_observer_source"):
            observer.preview(replace(self.target, items=items), self.entry, self.pin)
        self.assertTrue(inventory.relevant(observer.CONFIG, False))
        self.assertFalse(inventory.relevant(observer.CONFIG, True))

    def test_existing_cli_component_is_an_inert_zero_drift_plan(self):
        result = self.execute()
        self.assertEqual(result["component"], "pr-observer")
        self.assertFalse(result["write_authorized"])
        self.assertEqual(result["sample"], {"evaluated": 1, "held": 0, "drift": 0})
        self.assertNotIn("receipt", result["reports"][0])
        self.assertEqual(result["reports"][0]["required_checks"], self.policy["required_checks"])

    def test_unavailable_public_inventory_never_probes_a_target(self):
        for state in (None, "out_of_scope", "registry_identity_review", "incomplete_inventory"):
            with self.subTest(state=state):
                with patch.object(inventory, "discover", return_value=({"discovery_complete": True},
                                  {self.repo: state})), patch.object(inventory, "source") as source:
                    result = observer.run(self.get, self.args, self.pin)
                    self.assertEqual(result["reports"], [{"blockers": ["unavailable_target"],
                                                         "write_authorized": False}])
                    source.assert_not_called()
        with patch.object(inventory, "discover", return_value=({"discovery_complete": False}, {})), \
                self.assertRaisesRegex(ValueError, "incomplete_inventory"):
            observer.run(self.get, self.args, self.pin)

    def test_receiving_is_exact_and_does_not_accept_product_checks(self):
        self.args.mode = "receipt"
        result = self.execute()["reports"][0]["receipt"]
        self.assertTrue(result["observation_received"] and result["all_passed"])
        self.assertFalse(result["write_authorized"] or result["native_checks_verified"])
        self.assertEqual((result["producer"], result["revision"], result["run_id"], result["job_id"]),
                         (self.pin, self.target.revision, 41, 43))
        self.skip["name"] = "validate / Maintenance observer"
        self.assertTrue(observer.received_run(self.get, self.target, self.pin, "41")["all_passed"])
        self.jobs.update(total_count=1, jobs=[self.job])
        self.assertTrue(observer.received_run(self.get, self.target, self.pin, "41")["all_passed"])

    def test_narrow_observer_receipt_preserves_general_governance_limitation(self):
        self.args.mode = "receipt"
        report = self.execute("governance_review")["reports"][0]
        self.assertEqual(report["repository_governance"], "governance_review")
        receipt = report["receipt"]
        self.assertEqual(receipt["repository_governance"], "governance_review")
        self.assertTrue(receipt["observation_received"])
        self.assertFalse(receipt["write_authorized"] or receipt["native_checks_verified"])
        self.target = replace(self.target, protected=False)
        held = self.execute("governance_review")["reports"][0]
        self.assertFalse(held["write_authorized"])
        self.assertTrue(held["blockers"])
        self.assertNotIn("receipt", held)

    def test_receiving_rejects_drift_wrong_source_and_incomplete_native_evidence(self):
        cases = [
            (self.run, {"head_sha": "d" * 40}), (self.run, {"head_branch": "other"}),
            (self.run, {"repository": {"id": 1}}), (self.run, {"head_repository": {"id": 1}}),
            (self.run, {"event": "pull_request"}), (self.run, {"conclusion": "failure"}),
            (self.run, {"run_attempt": True}), (self.run, {"referenced_workflows": []}),
            (self.run["referenced_workflows"][0], {"sha": "d" * 40}),
            (self.workflow, {"path": ".github/workflows/other.yml"}),
            (self.workflow, {"state": "disabled_manually"}),
            (self.jobs, {"total_count": 3}), (self.job, {"conclusion": "skipped"}),
            (self.job, {"name": "arbitrary green job"}), (self.job, {"run_attempt": True}),
            (self.job, {"head_sha": "d" * 40}), (self.skip, {"conclusion": "success"}),
            (self.skip, {"name": "unrelated"}),
            (self.job["steps"][0], {"conclusion": "skipped"}),
            (self.job, {"steps": []}), (self.meta, {"private": True}),
            (self.branch, {"protected": False}),
            (self.branch["commit"], {"sha": "d" * 40}),
        ]
        for subject, change in cases:
            with self.subTest(change=change), patch.dict(subject, change), self.assertRaises(ValueError):
                observer.received_run(self.get, self.target, self.pin, "41")
        files = dict(self.files)
        files[observer.CONFIG] += b"\n"
        with self.assertRaisesRegex(ValueError, "unreceived_observer_output"):
            observer.received_run(self.get, replace(self.target, files=files), self.pin, "41")

    def test_receiving_rechecks_provider_and_current_main(self):
        reads = {}
        def changed(path):
            reads[path] = reads.get(path, 0) + 1
            value = self.get(path)
            if path.endswith("/actions/runs/41") and reads[path] == 2:
                value["run_attempt"] = 2
            return value
        with self.assertRaisesRegex(ValueError, "changing_observer_run"):
            observer.received_run(changed, self.target, self.pin, "41")

    def test_cli_check_does_not_ignore_unverified_protection(self):
        result = self.execute()
        result["reports"][0]["blockers"] = ["branch_protection_unverified"]
        argv = ["maintenance_adoption.py", "check", "--component", "pr-observer", "--target", self.repo]
        with patch("sys.argv", argv), patch.dict("os.environ", {"GH_TOKEN": "synthetic"}), \
                patch.object(inventory, "_build_client"), patch.object(adoption, "run", return_value=result), \
                patch.object(adoption.subprocess, "check_output", return_value=self.pin), \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(adoption.main(), 1)
            result["reports"][0]["blockers"] = []
            self.assertEqual(adoption.main(), 0)


if __name__ == "__main__":
    unittest.main()
