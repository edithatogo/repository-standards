"""A public consumer fixture with separately reviewed, exact-file issue enrollment."""
import base64
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

import issue_lifecycle as lifecycle
import issue_lifecycle_workflow as workflow
import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_delivery as delivery
import maintenance_candidate as candidate
from maintenance_state import Hosted
from test_maintenance_state import Git, NOW
from test_conductor_hosted import setup, Sandbox
from test_maintenance_rollout import config, proof, registry_entry, snapshot


def received():
    data, entry = config(), registry_entry()
    rule, = data["targets"]
    rule["capabilities"].append("verified-closure")
    data["modules"]["conductor-repair"]["maximum"] = "repair"
    data["modules"]["verified-closure"]["maximum"] = "close"
    raw = mc.canonical(dict(mc.load("examples/maintenance/docs.json"), capabilities=rule["capabilities"]))
    binding = adoption.bind(entry, [], {}, raw, approved={"a"*40})
    files = adoption.preview(snapshot(), binding)[1]
    target = snapshot(files)
    receipt = adoption.profile.receipt(target.repository, binding.producer, target.revision,
                                       {job: {"result": "success"} for job in binding.jobs}, "push", 1, 1,
                                       binding=binding)
    return dict(target=target, entry=entry, config=data, observation=proof(data, receipt), state="eligible", prs=())


def fixture(test):
    helper = setup(test)
    native, current = helper.native, received()
    target = current["target"]
    native.config["repository"] = native.manifest["repository"] = target.repository
    (helper.root / "check.py").rename(helper.root / "test_value.py")
    native.package["context"][1] = "test_value.py"
    native.config["checks"][0]["argv"] = ["python", "test_value.py"]
    native.save_config()
    native.git("remote", "set-url", "origin", "https://github.com/" + target.repository + ".git")
    for p, data in target.files.items():
        path = helper.root / p
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (helper.root / "conductor/work-packages.json").write_text(json.dumps(native.manifest))
    native.checkpoint()
    for item in (helper.policy, helper.snapshot):
        item.update(repository_id=target.repository_id, repository=target.repository)
    helper.policy["closure_enabled"] = True
    item = helper.prepare()
    files = {p: (helper.root / p).read_bytes() for p in native.git("ls-files").splitlines()}
    base = replace(snapshot(files), revision=item["source_sha"], tree=native.git("rev-parse", "HEAD^{tree}"))
    obs = current["observation"]
    current.update(target=base, packages=[native.package],
                   observation=replace(obs, tree=base.tree, revision=base.revision,
                                       receipt=dict(obs.receipt, revision=base.revision)))
    helper.adapter.config = deepcopy(native.config)
    caller = mc.managed_path("managed_caller")
    contract = {"policy": helper.policy, "branch": base.branch, "runtime": {"qualification": "a"*64},
                "declaration_sha256": mc.digest(files[mc.managed_path("received_declaration")]),
                "workflows": {"verify": {"id": 33, "path": caller,
                    "blob": next(e["sha"] for e in base.items if e["path"] == caller),
                    "jobs": {e: ["community", "docs-ci / validate"] for e in ("pull_request", "push")}}},
                "unit": {**{k: item[k] for k in ("issue_id", "issue_number", "issue_digest", "source_sha", "execution")},
                         "coverage": "whole_issue", "external_gates": [], "updated_at": helper.snapshot["updated_at"],
                         "proposal": helper.proposal}}
    return helper, current, contract


def blob_reader(target):
    def get(path):
        blob = path.split("/")[-1]
        row, = [r for r in target.items if r["sha"] == blob][:1]
        return {"sha": blob, "encoding": "base64",
                "content": base64.b64encode(target.files[row["path"]]).decode()}
    return get


def run_unit(test, worker=None):
    f, current, contract = fixture(test)
    github = Git()
    db = Hosted(github.store())
    with patch("conductor_hosted.isolated", worker or Sandbox()):
        proof = candidate.execute(f.root, f.state, db, f.item, f.policy, f.adapter, observe=f.observe,
                                  conflicts=f.inventory, now=lambda: NOW)
    restarted = Hosted(github.store(), work_item=f.item)
    record = candidate.current(restarted, f.item)
    test.assertEqual(restarted.history(record), {"candidate": proof})
    return f, current, contract, github, restarted, record, proof


class PortableTests(unittest.TestCase):
    def test_portable_native_receipt_and_reconstruction(self):
        f, current, contract, github, restarted, record, proof = run_unit(self)
        target = current["target"]
        self.assertEqual(record["attempts"], 1)
        data = mc.canonical(github.store().read().events)
        for forbidden in [b"process.log", str(f.root).encode(), f.snapshot["title"].encode(), b"issue_context"]:
            self.assertNotIn(forbidden, data)
        get = blob_reader(target)
        before, files = candidate.reconstruct(get, target, record, proof, contract)
        proposal = delivery.issue_proposal(current, contract, "repair", files, now=1100, owned=None,
                                           before=before, evidence=mc.digest(proof))
        self.assertEqual(set(proposal.files), {"value.txt", "conductor/tracks/demo/plan.md"})
        self.assertEqual(delivery.git_tree(target.items, files), f.native.git("rev-parse", "HEAD^{tree}"))
        self.assertEqual(proof["head"], f.native.git("rev-parse", "HEAD"))
        for field, value in (("files", {**proof["files"], "value.txt": "corrupted"}),
                             ("epoch", proof["epoch"]+1), ("head", "e"*40), ("controls_sha256", "a"*64)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                candidate.reconstruct(get, target, record, {**proof, field: value}, contract)
        with self.assertRaises(ValueError):
            restarted.save_candidate(record, proof)
        with patch("conductor_hosted.isolated") as run, self.assertRaises(ValueError):
            candidate.execute(f.root, f.state, restarted, f.item, f.policy, f.adapter, observe=f.observe,
                              conflicts=f.inventory, now=lambda: NOW)
        run.assert_not_called()
        next(r for r in target.items if r["path"] == "value.txt")["mode"] = "100755"
        with self.assertRaises(ValueError):
            candidate.reconstruct(get, target, record, proof, contract)

    def test_incomplete_return_remains_charged(self):
        f, _, _ = fixture(self)
        store = Git().store()
        db = Hosted(store)
        with patch("conductor_hosted.isolated", side_effect=TimeoutError), self.assertRaises(ValueError):
            candidate.execute(f.root, f.state, db, f.item, f.policy, f.adapter, observe=f.observe,
                              conflicts=f.inventory, now=lambda: NOW)
        restarted = Hosted(store, work_item=f.item)
        record = candidate.current(restarted, f.item)
        self.assertEqual((record["attempts"], record["state"]), (1, "held"))
        self.assertEqual(restarted.history(record), {})


class EnrollmentTests(unittest.TestCase):
    def test_pinned_unit_and_receiving_proof(self):
        f, current, contract = fixture(self)
        policy = workflow.received_policy(current, contract, 1100)
        self.assertEqual(workflow.prepare_enrollment(f.root, f.snapshot, policy, contract["unit"]), f.item)
        for field, value in (("unit_id", "demo:phase:" + "a"*16), ("control_digest", "e"*64),
                             ("scope_digest", "f"*64), ("owned_paths", ["check.py"])):
            unit = deepcopy(contract["unit"])
            unit["execution"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                workflow.prepare_enrollment(f.root, f.snapshot, policy, unit)
        for wrong in (dict(contract, declaration_sha256="0"*64), dict(contract, branch="other")):
            with self.assertRaises(ValueError):
                workflow.received_policy(current, wrong, 1100)
        current["observation"] = replace(current["observation"], receipt=None)
        with self.assertRaises(ValueError):
            workflow.received_policy(current, contract, 1100)

    def test_unsupported_not_enrolled_even_with_updated_pin(self):
        f, _, contract = fixture(self)
        for changes in ({"labels": ["SECURITY"]}, {"labels": ["umbrella"]}, {"state": "closed"},
                        {"body": f.snapshot["body"] + "- [ ] Not covered.\n"}, {"body": "No checklist."}):
            issue = dict(f.snapshot, **changes)
            unit = dict(contract["unit"], issue_digest=lifecycle.issue_digest(issue))
            with self.assertRaises(ValueError):
                lifecycle.enroll(issue, f.policy, unit)
        for field, value in (("owned_paths", [".github/workflows/publish.yml"]), ("existing_pr", 4),
                             ("acceptance", [dict(f.proposal["acceptance"][0], kind="operational")])):
            unit = dict(contract["unit"], proposal=dict(f.proposal, **{field: value}))
            with self.assertRaises(ValueError):
                lifecycle.enroll(f.snapshot, f.policy, unit)

    def test_bootstrap_separate_create_only(self):
        f, current, contract = fixture(self)
        target = current["target"]
        config = "conductor/cycle.json"
        contract.update(bootstrap={"base": target.revision, "files": {config: target.files[config].decode()}})
        with self.assertRaises(ValueError):
            delivery.bootstrap(contract, **current, now=1100)
        target.items[:] = [row for row in target.items if row["path"] != config]
        target.files.pop(config)
        proposal = delivery.bootstrap(contract, **current, now=1100)
        self.assertEqual(proposal.plan["change_class"], "bootstrap")
        self.assertEqual(set(proposal.files), {config})
        contract["bootstrap"]["files"]["AGENTS.md"] = "override"
        with self.assertRaises(ValueError):
            delivery.bootstrap(contract, **current, now=1100)
