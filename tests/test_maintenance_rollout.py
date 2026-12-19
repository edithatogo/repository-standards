"""An observed repository and a consumer request are not an authorization."""
from dataclasses import replace
import unittest

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_rollout as rollout
from maintenance_inventory import Snapshot
from test_maintenance_adoption import tree
from test_maintenance_inventory import registry_entry


def config():
    data = rollout.policy()
    data.update(enabled=True, producer="a"*40, revisions=[{"commit": "a"*40, "pins": {}}])
    rule = {"repository": "edithatogo/paper", "repository_id": 11, "branch": "main", "enabled": True,
            "capabilities": ["community", "renovate", "docs-ci"], "required": [], "disabled": [],
            "local": {}, "parameters": {}, "approve_oidc": False}
    data["targets"] = [rule]
    for module in data["modules"].values():
        module.update(maximum="maintain", cohort=[11])
    return rollout.policy(data)


def snapshot(files=None):
    files = files or {}
    return Snapshot("edithatogo/paper", 11, "main", "b"*40, "c"*40, tree(files), files, True,
                    {"license": {"source": "local", "status": "pass"}})


def proof(data, receipt=None):
    return rollout.Observation(11, "b"*40, "c"*40, mc.digest(data), 1000,
                               frozenset().union(*rollout.GATES.values()), receipt)


class PathTests(unittest.TestCase):
    def test_previous_render_is_necessary_and_local_changes_win(self):
        path = mc.managed_path("managed_caller")
        preset = mc.managed_path("preset_reference")
        target = snapshot({path: b"v1", preset: b"local"})
        old = {path: mc.digest(b"v1")}
        def check(action, output, **kwargs):
            self.assertEqual(adoption.classify(target, output, **kwargs)[0]["action"], action)

        check("unchanged", {path: b"v1"})
        check("update", {path: b"v2"}, received=old)
        check("preserve", {}, received=old)
        check("hold", {path: b"v2"})
        check("hold", {path: b"v2"}, received=old, proposals=[{path}])
        check("preserve", {preset: b"central"})
        target.files[path] = b"local"
        check("hold", {path: b"v2"}, received=old)
        target = snapshot({})
        check("create", {path: b"v2"})
        check("hold", {path: b"v2"}, received=old)
        for name in [path.upper(), ".github", path + "/sub"]:
            target = snapshot({name: b"x"})
            check("hold", {path: b"v2"})
        target = snapshot({path: b"v1"})
        target.items[0]["mode"] = "120000"
        check("hold", {path: b"v2"}, received=old)

    def test_promotion_changes_only_the_reviewed_capability_pin(self):
        policy = config()
        entry = registry_entry()
        current = adoption.bind(entry, [], {}, mc.canonical(mc.load("examples/maintenance/docs.json")), approved={"a"*40})
        _, before = adoption.preview(snapshot(), current)
        target = snapshot(before)
        policy["producer"] = "d"*40
        policy["revisions"][0]["pins"] = {"community": "a"*40, "docs-ci": "a"*40}
        policy["revisions"].append({"commit": "d"*40, "pins": {"community": "a"*40, "docs-ci": "d"*40}})
        new = adoption.promote(rollout.policy(policy), target, entry, current)
        report, after = adoption.preview(target, new, received={p: mc.digest(b) for p, b in before.items()})
        caller = mc.managed_path("managed_caller")
        self.assertNotIn("ownership_or_drift", report["blockers"])
        self.assertEqual(after[caller], before[caller].replace(b"docs-ci.yml@" + b"a"*40, b"docs-ci.yml@" + b"d"*40))
        self.assertEqual(report["managed_drift"], sorted([caller, mc.managed_path("received_declaration")]))

    def test_no_unreviewed_oidc_or_duplicate_call(self):
        docs = mc.load("examples/maintenance/docs.json")
        docs["capabilities"].append("coverage")
        current = adoption.bind(registry_entry(), [], {}, mc.canonical(docs), approved={"a"*40})
        target = snapshot({".github/workflows/other.yml": b"uses: org/name/.github/workflows/docs-ci.yml@pin"})
        report, _ = adoption.preview(target, current)
        self.assertIn("existing_local_job:docs-ci", report["blockers"])
        self.assertIn("permission_review", report["blockers"])


class WaveTests(unittest.TestCase):
    def setUp(self):
        from contextlib import nullcontext
        from types import SimpleNamespace

        self.config = config()
        first = self.config["targets"][0]
        self.config["targets"].extend([{**first, "repository_id": i, "repository": f"edithatogo/paper{i}"}
                                       for i in range(12, 16)])
        for spec in self.config["modules"].values():
            spec["cohort"] = [11, 12, 13, 14, 15]
        self.record = {"pilots": [11, 12], "gates": [], "risks": dict.fromkeys(rollout.STOP_SIGNALS, False)}
        self.env = {"GITHUB_RUN_NUMBER": "1", "GITHUB_RUN_ID": "30"}
        self.record.update(pilots_received_at=1735689600, observed_at=1735689700,
                           reviewed_retirements=["1"*64, "2"*64])
        self.created = "2025-01-01T00:00:01Z"
        self.finished = "2025-01-01T00:01:00Z"
        self.steps = [dict(name="Recheck central authority and use single-repository grants",
                           status="completed", conclusion="success")]
        self.stamps = []
        self.ledger = lambda n: nullcontext(SimpleNamespace(cycles=lambda: self.stamps))
        self.event, self.conclusion = "schedule", "success"

    def get(self, path):
        num = int(path.split("/runs/")[1].split("/")[0])
        row = dict(run_attempt=1, head_sha="b"*40, status="completed")
        if "jobs?" in path:
            return dict(total_count=1, jobs=[dict(row, id=31, name="modular-maintenance / deliver",
                        run_id=num, conclusion=self.conclusion, steps=self.steps)])
        return dict(row, id=num, event=self.event, conclusion="success", head_branch="main",
                    created_at=self.created, updated_at=self.finished,
                    path=".github/workflows/estate-merge-conflicts.yml", workflow_id=438583437,
                    repository={"id": 1318044577}, head_repository={"id": 1318044577})

    def window(self):
        return [t["repository_id"] for t in rollout.wave(self)]

    def test_no_widening_from_idle_manual_skipped_or_replayed_runs(self):
        self.assertEqual(self.window(), [11])
        self.record["gates"] = ["docs_pilot_received", "mixed_pilot_received"]
        self.env["GITHUB_RUN_NUMBER"] = "2"
        self.assertEqual(self.window(), [11, 12])
        self.stamps = [dict(producer="a"*40, revision="b"*40, run_id=4, job="deliver", retirement_sha256="1"*64,
                            modules=["central-observation", "community", "renovate", "docs-ci"])]
        self.assertEqual(self.window(), [11, 12])  # same run in both journals
        self.stamps.append(dict(self.stamps[0], run_id=5, retirement_sha256="2"*64))
        self.event = "workflow_dispatch"
        self.assertEqual(self.window(), [11, 12])
        self.event, self.conclusion = "schedule", "skipped"
        self.assertEqual(self.window(), [11, 12])
        self.conclusion = "success"
        self.assertEqual(self.window(), [13, 14])
        self.env["GITHUB_RUN_NUMBER"] = "3"
        self.assertEqual(self.window(), [15, 11])
        self.config["targets"][4]["enabled"] = False
        self.assertEqual(self.window(), [11, 12])
        self.env["GITHUB_RUN_NUMBER"] = "2"
        self.stamps[1]["modules"] = ["community"]
        self.assertEqual(self.window(), [11, 12])

    def test_workflow_step_matches_the_reviewed_retirement_roles(self):
        import yaml

        workflow = mc.ROOT / ".github/workflows/maintenance-hosted.yml"
        jobs = yaml.load(workflow.read_bytes(), Loader=yaml.BaseLoader)["jobs"]
        for job, role in (("deliver", "writer"), ("close", "close")):
            step, = [s for s in jobs[job]["steps"] if s.get("name") == self.steps[0]["name"]]
            self.assertEqual(step["run"], f"python -I -B scripts/maintenance_hosted.py {role}")

    def test_only_reviewed_post_pilot_work_can_widen_the_window(self):
        self.record["gates"] = ["docs_pilot_received", "mixed_pilot_received"]
        self.env["GITHUB_RUN_NUMBER"] = "2"
        self.stamps = [dict(producer="a"*40, revision="b"*40, run_id=i, job="deliver", retirement_sha256=str(i)*64,
                            modules=["central-observation", "community", "docs-ci", "renovate"]) for i in (1, 2)]
        self.assertEqual(self.window(), [13, 14])
        for created in ("2024-12-31T23:59:59Z", "2025-01-01T00:00:00Z", "2025-01-01T00:01:01Z"):
            with self.subTest(created=created):
                self.created = created
                self.assertEqual(self.window(), [11, 12])
        self.created = "2025-01-01T00:00:01Z"
        self.finished = "2025-01-01T00:01:41Z"
        self.assertEqual(self.window(), [11, 12])
        self.finished = "2025-01-01T00:01:00Z"
        step, = self.steps
        for steps in ([], [dict(step, conclusion="skipped")], [step, step], [dict(step, name="Other")]):
            with self.subTest(steps=steps):
                self.steps = steps
                self.assertEqual(self.window(), [11, 12])
        self.steps = [step]
        self.record["reviewed_retirements"] = ["1"*64, "3"*64]
        self.assertEqual(self.window(), [11, 12])
        self.record["reviewed_retirements"] = ["1"*64, "2"*64]
        for boundary in (True, 0, None, self.record["observed_at"]):
            self.record["pilots_received_at"] = boundary
            self.assertEqual(self.window(), [11, 12])
        self.record["pilots_received_at"] = 1735689600
        del self.record["reviewed_retirements"]
        self.assertEqual(self.window(), [11, 12])

    def test_tripwires_do_not_default_to_no_incident(self):
        for risk in rollout.STOP_SIGNALS:
            for value in (True, None, 0):
                self.record["risks"] = dict.fromkeys(rollout.STOP_SIGNALS, False)
                self.record["risks"][risk] = value
                with self.assertRaises(ValueError):
                    self.window()
        self.config["enabled"] = False
        self.assertEqual(self.window(), [])


class StageTests(unittest.TestCase):
    def test_observation_is_not_adoption(self):
        data = config()
        binding = adoption.bind(registry_entry(), [], {}, mc.canonical(mc.load("examples/maintenance/docs.json")),
                                approved={"a"*40})
        target = snapshot()

        def check(stage, observation):
            result = rollout.stages(data, target, binding, now=1200, eligible=True, observation=observation)
            self.assertEqual(set(result.values()), {stage})

        check("observe", None)
        check("observe", replace(proof(data), revision="d"*40))
        check("observe", replace(proof(data), observed_at=0))
        check("propose", proof(data))
        target = snapshot(adoption.preview(target, binding)[1])
        check("propose", proof(data))
        receipt = adoption.profile.receipt(target.repository, binding.producer, target.revision,
                                           {job: {"result": "success"} for job in binding.jobs}, "push", 1, 1,
                                           binding=binding)
        check("maintain", proof(data, receipt))
        check("propose", proof(data, dict(receipt, event="pull_request")))
        data["targets"][0]["capabilities"].remove("docs-ci")
        check("observe", proof(data, receipt))

    def test_no_implicit_upgrade_or_cohort(self):
        for key, value in [("producer", "d"*40), ("enabled", 1), ("additional", True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                rollout.policy({**config(), key: value})
        data = config()
        data["modules"]["coverage"]["cohort"] = [999]
        with self.assertRaises(ValueError):
            rollout.policy(data)
        self.assertFalse(rollout.policy()["enabled"])
