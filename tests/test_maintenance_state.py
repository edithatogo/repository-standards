"""Fake Git data API: immutable tags and a non-force single-parent ref."""
import base64
from copy import deepcopy
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import maintenance_state as state
import maintenance_capabilities as mc
import remediation_ledger as ledger

NOW = "2026-12-18T00:00:00Z"
GATES = {"actions_disabled", "protected_tags", "no_force_or_delete", "zero_cost",
         "state_app_verified", "local_ownership_excluded", "rollback_tested"}


class Git:
    def __init__(self, target=11):
        self.repo = "edithatogo/synthetic-private"
        self.target = target
        self.prefix = "/repos/" + self.repo
        self.tags, self.commits, self.blobs, self.trees = {}, {}, {}, {}
        self.gates = set(GATES)
        self.fail = None
        self.lock = threading.Lock()
        self.branch = "refs/" + self.store().branch
        raw = state.document(target, None, [])
        tree = self.tree(raw)
        self.head = self.commit([], tree)
        self.genesis = self.head
        self.tags["refs/" + self.store().tags + "0"] = self.head

    def store(self):
        return state.PrivateRef(self.request, repository=self.repo, store_id=53, target_id=self.target,
                                attest=lambda store, target: self.gates if (store, target) == (53, self.target) else set())

    def tree(self, raw):
        blob = state.oid("blob", raw)
        self.blobs[blob] = {"sha": blob, "encoding": "base64", "content": base64.b64encode(raw).decode()}
        tree = state.tree_id(raw)
        self.trees[tree] = {"sha": tree, "truncated": False, "tree": [
            {"path": state.FILE, "mode": "100644", "type": "blob", "sha": blob}]}
        return tree

    def commit(self, parents, tree):
        sha = state.oid("commit", mc.canonical([tree, parents]))
        self.commits[sha] = {"sha": sha, "tree": {"sha": tree}, "parents": [{"sha": p} for p in parents]}
        return sha

    def request(self, method, path, body=None):
        with self.lock:
            point = method + " " + path.removeprefix(self.prefix)
            if self.fail == ("before", point):
                raise TimeoutError
            result = self._request(method, path, body)
            if self.fail == ("after", point):
                raise TimeoutError
            return deepcopy(result)

    def _request(self, method, path, body):
        assert path.startswith(self.prefix)
        path = path.removeprefix(self.prefix)
        if method == "GET":
            if path == "":
                return {"id": 53, "private": True, "visibility": "private", "owner": {"id": state.OWNER_ID},
                        "full_name": self.repo, "default_branch": "main", "fork": False, "disabled": False,
                        "archived": False}
            if path == "/git/ref/" + self.store().branch:
                return {"ref": self.branch, "object": {"type": "commit", "sha": self.head}}
            if path == "/git/matching-refs/" + self.store().tags:
                return [{"ref": k, "object": {"type": "commit", "sha": v}} for k, v in self.tags.items()]
            _, _, kind, sha = path.split("/")
            return {"trees": self.trees, "commits": self.commits, "blobs": self.blobs}[kind][sha]
        if method == "POST" and path == "/git/trees":
            return {"sha": self.tree(body["tree"][0]["content"].encode())}
        if method == "POST" and path == "/git/commits":
            return {"sha": self.commit(body["parents"], body["tree"])}
        if method == "PATCH" and path == "/git/refs/" + self.store().branch:
            assert body["force"] is False
            if self.commits[body["sha"]]["parents"][0]["sha"] != self.head:
                raise ValueError("not_fast_forward")
            self.head = body["sha"]
            return {}
        if method == "POST" and path == "/git/refs" and body["ref"] not in self.tags:
            self.tags[body["ref"]] = body["sha"]
            return {}
        raise ValueError("denied")


def reserve(db, claimant=state.CLAIMANT):
    return ledger.reserve_issue(db, repository_id=11, issue_id=71, issue_number=5, issue_digest="a"*64,
                                source_sha="c"*40, policy_digest="e"*64, claimant=claimant,
                                work_item={"private": "not persisted"}, now=NOW)


def move(db, record, new_state, **changes):
    args = dict(repository_id=11, issue_id=71, claimant=record["claimant"], fence=record["fence"],
                expected_version=record["version"], expected_state=record["state"], new_state=new_state,
                charge_attempt=new_state == "implementing", receipt={"event": "cycle_dispatch_consumed"}, now=NOW)
    return ledger.transition_issue(db, **{**args, **changes})


class StateTests(unittest.TestCase):
    def test_charges_and_fences_survive_new_process_context(self):
        api = Git()
        db = state.Hosted(api.store())
        record = reserve(db)["record"]
        self.assertNotIn(b"not persisted", mc.canonical(api.store().read().events))
        for changes in [{"claimant": "different"}, {"fence": 7}, {"charge_attempt": False},
                        {"receipt": {"log": "secret"}}, {"expected_version": 2}]:
            self.assertEqual(move(db, record, "implementing", **changes)["outcome"], "held")
        for new_state in ("implementing", "reviewing", "ready", "implementing", "reviewing"):
            db = state.Hosted(api.store(), work_item=record["work_item"])
            result = move(db, record, new_state)
            self.assertEqual(result["outcome"], "transitioned")
            self.assertEqual(move(db, record, new_state)["outcome"], "idempotent")
            record = result["record"]
        self.assertEqual(record["attempts"], 2)
        self.assertEqual(move(db, record, "ready")["outcome"], "held")
        self.assertEqual(len(api.store().read().events), 6)

    def test_unavailable_or_rolled_back_is_not_empty(self):
        api = Git()
        db = state.Hosted(api.store())
        api.gates.remove("zero_cost")
        self.assertEqual(reserve(db)["outcome"], "held")
        api.gates.add("zero_cost")
        self.assertEqual(reserve(db)["outcome"], "reserved")
        api.head = api.genesis
        self.assertEqual(reserve(db)["outcome"], "held")
        api.tags.clear()
        self.assertEqual(reserve(db)["outcome"], "held")
        with tempfile.TemporaryDirectory() as directory, patch.object(ledger, "_hosted_only", return_value=True):
            self.assertEqual(reserve(Path(directory).resolve() / "local")["reason"], "hosted_ownership")

    def test_lost_ack_or_unsealed_child_never_dispatch_twice(self):
        api = Git()
        db = state.Hosted(api.store())
        api.fail = ("after", "PATCH /git/refs/" + api.store().branch)
        original = reserve(db)["record"]
        api.fail = ("before", "POST /git/refs")
        self.assertEqual(move(db, original, "implementing")["outcome"], "held")
        api.fail = None
        self.assertEqual(reserve(db)["outcome"], "held")
        api.store().reconcile(expected_head=api.head)
        self.assertEqual(move(db, original, "implementing")["outcome"], "idempotent")
        self.assertEqual(reserve(db)["record"]["attempts"], 1)

    def test_racing_claims_and_simultaneous_lane_refused(self):
        api = Git()
        results = []
        barrier = threading.Barrier(2)
        def worker():
            store = api.store()
            append = store.append
            def race(*args):
                barrier.wait(timeout=5)
                append(*args)
            store.append = race
            results.append(reserve(state.Hosted(store))["outcome"])
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(results), ["held", "reserved"])
        with self.assertRaises(ValueError):
            ledger.delivery_transition(state.Hosted(api.store()), repository_id=11, claimant=state.CLAIMANT,
                                       fence=2, expected_version=0, state="claimed", evidence_digest="e"*64,
                                       operation_key="b"*64)
