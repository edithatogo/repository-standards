"""Read-only deployment: a configured observation is not a receiving receipt."""
from dataclasses import replace
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_inventory as inventory
import maintenance_rollout as rollout
import remediation_ledger as ledger
from test_maintenance_adoption import tree
from test_maintenance_inventory import registry_entry
from test_maintenance_rollout import config, snapshot


class ObservationTests(unittest.TestCase):
    def test_observers_do_not_steal_local_claims_or_release_paused_hosted_ones(self):
        for repository_id in (1192620112, 1054865918):
            with self.subTest(repository_id=repository_id), tempfile.TemporaryDirectory() as folder:
                db = Path(folder).resolve() / "test.sqlite"
                claim = dict(repository_id=repository_id, issue_id=71, issue_number=5, issue_digest="a"*64,
                             source_sha="c"*40, policy_digest="e"*64, claimant="primary",
                             work_item={"fixture": True}, now="2026-12-18T00:00:00Z")
                self.assertEqual(ledger.reserve_issue(db, **claim)["outcome"], "reserved")
                paused = {"enabled": False, "targets": [{"repository_id": repository_id, "enabled": False}]}
                with patch.object(mc, "load", return_value=paused):
                    self.assertEqual(ledger.reserve_issue(db, **claim)["reason"], "hosted_ownership")
                self.assertEqual(ledger.reserve_issue(db, **claim)["outcome"], "idempotent")

    def test_initial_observers_resolve_without_enrollment(self):
        policy = rollout.policy()
        registry = {r["repository"]: r for r in mc.load("registry/repositories.json")["repositories"]}
        self.assertFalse(policy["enabled"])
        self.assertIsNone(policy["commission_sha256"])
        self.assertFalse(any(m["maximum"] != "observe" or m["cohort"] for m in policy["modules"].values()))
        self.assertIsNone(policy["producer"])
        self.assertEqual((policy["revisions"], policy["targets"]), ([], []))
        producer = policy["observation"]["producer"]
        docs, research = policy["observation"]["rules"]
        for rule in (docs, research):
            self.assertFalse(rule["enabled"] or rule["approve_oidc"])
            entry = registry[rule["repository"]]
            self.assertEqual((entry["visibility"], entry["repository_id"], entry["default_branch"]),
                             ("public", rule["repository_id"], rule["branch"]))
            request = mc.canonical(dict(schema_version=1, standards_commit=producer,
                                        capabilities=rule["capabilities"], parameters=rule["parameters"]))
            items = tree({"thesis.typ": b""}) if rule is research else []
            items.extend(dict(path=s["path"], sha=s["blob"], mode="100644", type="blob")
                         for s in rule["local"].values())
            bound = adoption.bind(entry, items, {}, request, approved={producer},
                                  local=rule["local"], required=rule["required"], disabled=rule["disabled"])
            self.assertNotIn("missing_document_root", bound.blockers)
            self.assertEqual(set(bound.jobs), {"community", "docs-ci"})
        self.assertEqual(research["parameters"], {"typst-build": {"root": "thesis.typ"}})
        self.assertEqual(set(research["local"]), {"python-test", "privacy", "typst-build"})
        self.assertIn("Verify template and properties", research["local"]["typst-build"]["jobs"])

    def test_observers_cannot_be_activated_implicitly(self):
        policy = rollout.policy()
        rule = policy["observation"]["rules"][0]
        with self.assertRaisesRegex(ValueError, "ambiguous_cohort"):
            rollout.policy({**policy, "targets": [rule]})
        with patch.dict(policy["modules"]["community"], cohort=[rule["repository_id"]]):
            with self.assertRaisesRegex(ValueError, "ambiguous_cohort"):
                rollout.policy(policy)
        for key in ("enabled", "approve_oidc"):
            with patch.dict(rule, {key: True}), self.assertRaises(ValueError):
                rollout.policy(policy)

    def setUp(self):
        self.policy = rollout.policy()
        self.entry = registry_entry()
        self.target = snapshot({".github/workflows/verify.yml": b"run: make verify"})
        self.rule = config()["targets"][0]
        self.policy["observation"] = dict(producer="a"*40, rules=[self.rule])
        self.rule.update(enabled=False, local={"docs-ci": dict(id=32, path=self.target.items[0]["path"],
                         blob=self.target.items[0]["sha"], jobs=["verify"])})
        self.args = SimpleNamespace(target="configured", mode="plan")
        self.states = {self.target.repository: "eligible"}
        self.run = dict(id=40, workflow_id=32, path=self.target.items[0]["path"], event="push",
                        head_branch="main", head_sha=self.target.revision, repository={"id": 11},
                        head_repository={"id": 11}, run_number=16, run_attempt=2, status="completed",
                        conclusion="success")
        self.job = dict(id=41, name="verify", run_id=40, head_sha=self.target.revision,
                        run_attempt=2, status="completed", conclusion="success")
        self.head = {"type": "commit", "sha": self.target.revision}

    def get(self, path):
        root = "/repos/" + self.target.repository
        return {
            root + "/actions/workflows/32": dict(id=32, path=self.run["path"], state="active"),
            root + f"/actions/runs?head_sha={self.target.revision}&event=push&per_page=100":
                dict(total_count=1, workflow_runs=[self.run]),
            root + "/actions/runs/40/attempts/2/jobs?per_page=100": dict(total_count=1, jobs=[self.job]),
            root + "/git/ref/heads/main": dict(ref="refs/heads/main", object=self.head),
        }[path]

    def plan(self):
        load = mc.load
        with (patch.object(rollout, "policy", return_value=self.policy),
              patch.object(mc, "load", side_effect=lambda path: {"repositories": [self.entry]}
                           if path == "registry/repositories.json" else load(path)),
              patch.object(inventory, "discover", return_value=({"discovery_complete": True}, self.states)),
              patch.object(inventory, "source") as source,
              patch.object(inventory, "inspect_target", return_value=self.target) as inspect):
            result = adoption.run(self.get, self.args, "b"*40)
        self.assertFalse(result["write_authorized"])
        self.read = source.called or inspect.called
        report, = result["reports"]
        self.assertFalse(report["write_authorized"])
        self.assertNotIn("receipt", report)
        return report

    def test_existing_local_jobs_have_independent_push_evidence(self):
        report = self.plan()
        self.assertEqual(report["blockers"], ["observation_only"])
        self.assertEqual(report["producer"], "a"*40)
        self.assertIsNone(rollout.target_rule(self.policy, self.target))
        self.assertEqual(set(report["stages"].values()), {"observe"})
        self.assertEqual(report["local_push"]["docs-ci"], dict(id=40, attempt=2,
                         contract=mc.digest(self.rule["local"]["docs-ci"])))
        for data, change in [(self.job, dict(conclusion="failure")), (self.job, dict(run_attempt=1)),
                             (self.run, dict(head_branch="side")), (self.head, dict(sha="c"*40))]:
            with self.subTest(change=change), patch.dict(data, change):
                held = self.plan()
                self.assertIn("unverified_local_push", held["blockers"])
                self.assertNotIn("local_push", held)

    def test_unavailable_or_replaced_target_is_not_probed_or_named(self):
        for state in (None, "out_of_scope", "propose_registry_classification", "registry_identity_review"):
            with self.subTest(state=state):
                self.states[self.target.repository] = state
                held = self.plan()
                self.assertFalse(self.read)
                self.assertEqual(held["blockers"], ["unavailable_target"])
                self.assertNotIn(self.target.repository, str(held))
        self.states[self.target.repository] = "eligible"
        self.rule["repository_id"] = 22
        self.assertEqual(self.plan()["blockers"], ["unavailable_target"])
        self.assertFalse(self.read)

    def test_observation_pin_cannot_accept_a_consumer_declaration(self):
        declaration = mc.canonical(mc.load("examples/maintenance/docs.json"))
        self.target.files[mc.managed_path("received_declaration")] = declaration
        self.assertEqual(self.plan()["blockers"], ["observer_not_enrolled"])
        self.target.files.clear()
        self.args.target, self.args.mode = self.target.repository, "receipt"
        self.assertEqual(self.plan()["blockers"], ["observer_not_enrolled"])

    def test_configured_is_a_bounded_plan_only_rotation(self):
        for i in range(3):
            self.policy["observation"]["rules"].append(
                dict(self.rule, repository_id=100+i, repository=f"edithatogo/new{i}"))
        with patch.object(inventory, "discover", return_value=({"discovery_complete": True}, {})):
            with patch.object(rollout, "policy", return_value=self.policy):
                result = adoption.run(self.get, self.args, "b"*40)
                self.assertEqual(result["sample"], {"evaluated": 2, "held": 2, "drift": None})
                for mode in ("render", "check", "receipt"):
                    self.args.mode = mode
                    with self.assertRaisesRegex(ValueError, "plan_only"):
                        adoption.run(self.get, self.args, "b"*40)

    def test_preserve_both_dependency_managers_pending_review(self):
        files = {"renovate.json": b"{}", ".github/dependabot.yml": b"version: 2"}
        self.target = replace(self.target, files=files, items=tree(files))
        self.rule.update(local={}, local_renovate={"path": "renovate.json", "blob": self.target.items[1]["sha"]})
        report = self.plan()
        self.assertIn("dependency_owner_review", report["blockers"])
        self.assertEqual([x["action"] for x in report["files"] if x["path"] == "renovate.json"], ["preserve"])
