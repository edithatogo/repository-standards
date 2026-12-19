"""No production deployments. Reconstruct against a mutable provider fixture."""
from copy import deepcopy
from dataclasses import replace
import unittest

import maintenance_delivery as delivery
import maintenance_capabilities as mc
from test_maintenance_inventory import registry_entry
from test_maintenance_rollout import config, snapshot, proof


def inputs():
    data = config()
    return dict(target=snapshot(), entry=registry_entry(), state="eligible", config=data,
                observation=proof(data), prs=())


def pr(plan):
    return delivery.OpenPR(7, "main", plan["base"], delivery.PREFIX + plan["operation_key"], "e"*40,
                           11, 23, tuple(r["path"] for r in plan["paths"]))


class Provider:
    """Bare in-memory Git REST provider. No default-branch update endpoint."""
    def __init__(self, data=None):
        from test_maintenance_state import Git
        self.data = data or inputs()
        base = self.data["target"]
        tree = delivery.git_tree(base.items, {})
        self.data.update(target=replace(base, tree=tree), observation=replace(self.data["observation"], tree=tree))
        self.plan = delivery.prepare(now=1100, **self.data).plan
        self.branch = delivery.PREFIX + self.plan["operation_key"]
        self.remote = Git()
        self.head = None
        self.changes = {}
        self.fail = None
        self.writes = []

    def request(self, method, full_path, body=None):
        path = full_path.removeprefix("/repos/edithatogo/paper")
        if self.fail == ("before", path):
            raise TimeoutError
        if method == "GET":
            if path == "/git/matching-refs/heads/" + self.branch:
                return [] if not self.head else [{"ref": "refs/heads/" + self.branch,
                                                  "object": {"type": "commit", "sha": self.head}}]
            if path.startswith("/git/commits/"):
                return self.commits[path.split("/")[-1]]
        assert method == "POST"
        self.writes.append(path)
        result = {}
        if path == "/git/trees":
            assert body["base_tree"] == self.plan["tree"]
            self.changes = {item["path"]: item["content"].encode() for item in body["tree"]}
            result = {"sha": delivery.git_tree(self.data["target"].items, self.changes)}
        elif path == "/git/commits":
            head = "f"*40
            self.commits = {head: {"sha": head, "tree": {"sha": body["tree"]}, "parents": [
                {"sha": sha} for sha in body["parents"]]}}
            result = {"sha": head}
        elif path == "/git/refs":
            assert self.head is None and body["ref"] == "refs/heads/" + self.branch
            self.head = body["sha"]
        elif path == "/pulls":
            assert body["head"] == self.branch and body["base"] == "main"
            self.data["prs"] += (replace(pr(self.plan), head_sha=self.head),)
        else:
            raise AssertionError(path)
        if self.fail == ("after", path):
            raise TimeoutError
        return result

    def publish(self):
        from maintenance_state import Hosted
        return delivery.publish(self.plan, Hosted(self.remote.store()), read=lambda: self.data,
                                request=self.request, installation=77, author=23, clock=lambda: 1100)


class WriteTests(unittest.TestCase):
    def test_exact_branch_and_pr_readback_and_reuse(self):
        for failure in (None, ("after", "/git/refs"), ("after", "/pulls")):
            github = Provider()
            github.fail = failure
            record = github.publish()
            self.assertEqual(record.number, 7)
            self.assertEqual(record, github.publish())
            self.assertEqual(github.writes, ["/git/trees", "/git/commits", "/git/refs", "/pulls"])
            github.head = "c"*40
            with self.assertRaises(ValueError):
                github.publish()

    def test_unknown_post_remains_held_after_restart(self):
        for path in ("/git/trees", "/git/commits", "/git/refs", "/pulls"):
            github = Provider()
            github.fail = ("before", path)
            with self.assertRaises((TimeoutError, ValueError)):
                github.publish()
            github.fail = None
            writes = github.writes[:]
            with self.assertRaises(ValueError):
                github.publish()
            self.assertEqual(writes, github.writes)


class PlanTests(unittest.TestCase):
    def test_time_independent_key_and_expiry(self):
        proposal = delivery.prepare(now=1100, **inputs())
        plan = proposal.plan
        self.assertFalse(plan["write_authorized"])
        self.assertEqual(plan["operation_key"], delivery.prepare(now=1150, **inputs()).plan["operation_key"])
        self.assertEqual([r["path"] for r in plan["paths"]], sorted(proposal.files))
        self.assertTrue(all(mc.digest(proposal.files[r["path"]]) == r["after"] for r in plan["paths"]))
        self.assertEqual(delivery.refresh(plan, inputs, now=1200).files, proposal.files)
        with self.assertRaises(ValueError):
            delivery.refresh(plan, inputs, now=plan["expires_at"])
        for name, value in [("base", "f"*40), ("tree", "e"*40), ("producer", "0"*40),
                            ("repository_id", 17), ("policy_digest", "2"*64), ("unexpected", [])]:
            bad = {**plan, name: value}
            bad["operation_key"] = delivery.key(bad)
            with self.subTest(key=name), self.assertRaises(ValueError):
                delivery.refresh(bad, inputs, now=1200)

    def test_overlap_and_reuse_need_independent_ownership(self):
        plan = delivery.prepare(now=1100, **inputs()).plan
        other = replace(pr(plan), head="renovate/pin-workflows", paths=(".github/workflows",))
        for candidate in [pr(plan), other, replace(other, paths=("RENOVATE.JSON",))]:
            with self.subTest(pr=candidate), self.assertRaises(ValueError):
                delivery.conflicts(plan, [candidate])
        receipt = delivery.Published(plan["operation_key"], 11, 7, "e"*40, "d"*40, 3, 23)
        self.assertEqual(delivery.conflicts(plan, [pr(plan)], owned=receipt), 7)
        with self.assertRaises(ValueError):
            delivery.conflicts(plan, [replace(pr(plan), head_sha="d"*40)], owned=receipt)

    def test_recompute_after_source_or_policy_changes(self):
        plan = delivery.prepare(now=1100, **inputs()).plan
        for change in ["target", "entry", "state", "config", "prs"]:
            data = deepcopy(inputs())
            if change == "target":
                data["target"] = replace(data["target"], revision="d"*40)
            elif change == "entry":
                data["entry"]["repository_id"] += 1
            elif change == "state":
                data["state"] = "governance_review"
            elif change == "config":
                data["config"]["enabled"] = False
            else:
                data["prs"] = [pr(plan)]
            with self.subTest(change=change), self.assertRaises(ValueError):
                delivery.refresh(plan, lambda: data, now=1200)
