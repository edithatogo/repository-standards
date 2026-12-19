"""Simulated public receiving service, with a separate private Git state provider."""
import base64
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
import unittest
from unittest.mock import patch

import issue_lifecycle_coordinator as coordinator
import issue_lifecycle_github as github
import issue_lifecycle_workflow as workflow
import maintenance_candidate as candidate
import maintenance_completion as completion
import maintenance_delivery as delivery
import maintenance_state as state
from test_issue_lifecycle import IssueProvider
from test_issue_lifecycle_hosted import run_unit, fixture
from test_maintenance_adoption import tree
from test_maintenance_state import NOW


class Receiver:
    def __init__(self, test):
        f, current, contract, remote, _, _, proof = run_unit(test)
        self.current, self.item, self.remote, self.proof = current, f.item, remote, proof
        self.contract, self.config = contract, current["config"]
        self.app = {"installation_id": 77, "bot_id": 23, "repository_ids": [11]}
        self.record = {"apps": {"writer": self.app}, "issues": {"11": contract}}
        self.rule, = self.config["targets"]
        initial = current["target"]
        self.repo = initial.repository
        self.root = "/repos/" + self.repo
        self.meta = dict(IssueProvider().repo, full_name=self.repo, id=11)
        self.issue = dict(IssueProvider().issue, repository_url="https://api.github.com" + self.root)
        self.pulls, self.commits, self.blobs, self.trees, self.refs = {}, {}, {}, {}, {}
        self.writes, self.runs, self.jobs = [], {}, {}
        self.current["observation"] = replace(current["observation"], observed_at=self.now())
        self.sources(initial.files)
        self.oracle = completion.receiving_target(initial, contract)

    @staticmethod
    def now():
        return int(datetime.fromisoformat(NOW).timestamp())

    def sources(self, files):
        items = tree(files)
        sha = delivery.git_tree(items, {})
        self.trees[sha] = {"sha": sha, "truncated": False, "tree": items}
        for row in items:
            self.blobs[row["sha"]] = dict(sha=row["sha"], encoding="base64",
                                          content=base64.b64encode(files[row["path"]]).decode())
        return sha

    def database(self):
        return state.Hosted(self.remote.store(), work_item=self.item)

    @contextmanager
    def ledger(self, target_id, *, work_item=None):
        assert target_id == 11
        yield state.Hosted(self.remote.store(), work_item=work_item)

    @contextmanager
    def api(self, role, target_id, proposal=None):
        assert target_id == 11 and (role == "writer" and proposal or role == "close" and not proposal)
        yield self

    def get(self, path):
        assert path.startswith(self.root)
        return deepcopy(self._read(path.removeprefix(self.root)))

    def _read(self, path):
        if not path:
            return self.meta
        if path == "/issues/17":
            return self.issue
        if path.startswith("/issues/17/comments?"):
            return []
        if path.startswith("/pulls/"):
            return self.pulls[int(path.split("/")[-1])]
        if path.startswith("/git/matching-refs/heads/"):
            key = path.split("heads/")[1]
            return [] if key not in self.refs else [{"ref": "refs/heads/" + key,
                "object": {"type": "commit", "sha": self.refs[key]}}]
        if path == "/git/ref/heads/main":
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": self.current["target"].revision}}
        if path.startswith("/git/"):
            _, _, kind, sha = path.split("?")[0].split("/")
            return {"blobs": self.blobs, "trees": self.trees, "commits": self.commits}[kind][sha]
        if path.startswith("/compare/"):
            first, last = path.split("/")[-1].split("...")
            assert last in self.commits and first in self.commits
            return {"status": "ahead", "base_commit": {"sha": first}, "merge_base_commit": {"sha": first}}
        if path == "/actions/workflows/33":
            return {**self.contract["workflows"]["verify"], "state": "active"}
        if path in self.runs:
            return self.runs[path]
        if path in self.jobs:
            return self.jobs[path]
        raise AssertionError(path)

    def request(self, method, url, body=None):
        if method == "GET":
            return self.get(url)
        assert url.startswith(self.root)
        path = url.removeprefix(self.root)
        self.writes.append((method, path, body))
        base = self.current["target"]
        if method == "PATCH":
            assert path == "/issues/17" and body == {"state": "closed", "state_reason": "completed"}
            self.issue.update(**body, updated_at="2026-12-19T01:00:00Z")
            if getattr(self, "lost", False):
                raise TimeoutError
            return deepcopy(self.issue)
        assert method == "POST"
        if path == "/git/trees":
            assert body["base_tree"] == base.tree
            self.changed = {r["path"]: r["content"].encode() for r in body["tree"]}
            return {"sha": self.sources({**base.files, **self.changed})}
        if path == "/git/commits":
            assert body["parents"] == [base.revision]
            head = "e"*40
            if "committer" in body:
                assert all(body[k] == v for k, v in candidate.metadata(self.proof).items())
                head = candidate.commit_id(base.revision, body["tree"], self.proof["epoch"])
            self.commits[head] = {"sha": head, "tree": {"sha": body["tree"]}, "parents": [{"sha": base.revision}]}
            return self.commits[head]
        if path == "/git/refs":
            ref = body["ref"].removeprefix("refs/heads/")
            assert ref.startswith(delivery.PREFIX) and ref not in self.refs
            self.refs[ref] = body["sha"]
            return {}
        assert path == "/pulls" and body["base"] == base.branch and "Refs #17." in body["body"]
        number = 71 + len(self.pulls)
        head = self.refs[body["head"]]
        self.pulls[number] = dict(number=number, user={"id": 23}, merged=False, state="open",
            head={"repo": self.meta, "ref": body["head"], "sha": head},
            base={"repo": self.meta, "ref": base.branch, "sha": base.revision})
        self.current["prs"] = (delivery.OpenPR(number, base.branch, base.revision, body["head"], head,
                                              11, 23, tuple(self.changed)),)
        return self.pulls[number]

    def receive(self, number):
        pr = self.pulls[number]
        head = pr["head"]["sha"]
        merge = state.oid("commit", head.encode())
        pr.update(merged=True, state="closed", merge_commit_sha=merge)
        self.commits[merge] = dict(self.commits[head], sha=merge)
        base = self.current["target"]
        tree_id = self.commits[head]["tree"]["sha"]
        target = replace(base, revision=merge, tree=tree_id, items=self.trees[tree_id]["tree"],
                         files={**base.files, **self.changed})
        self.oracle = completion.receiving_target(target, self.contract)
        obs = self.current["observation"]
        self.current.update(target=target, prs=(), observation=replace(
            obs, revision=merge, tree=tree_id, receipt=dict(obs.receipt, revision=merge)))
        for event, sha in [("push", merge), ("pull_request", head)]:
            run_id = 10 + len(self.runs)
            spec = self.contract["workflows"]["verify"]
            data = dict(id=run_id, workflow_id=33, path=spec["path"], head_sha=sha, event=event,
                        repository=self.meta, head_repository=self.meta, run_number=run_id,
                        head_branch=base.branch if event == "push" else pr["head"]["ref"],
                        pull_requests=[pr] if event == "pull_request" else [],
                        run_attempt=2, status="completed", conclusion="success")
            self.runs[f"/actions/runs?head_sha={sha}&event={event}&per_page=100"] = dict(
                total_count=1, workflow_runs=[data])
            jobs = [dict(id=run_id*10+i, name=name, run_id=run_id, run_attempt=2, head_sha=sha,
                         status="completed", conclusion="success") for i, name in enumerate(spec["jobs"][event])]
            self.jobs[f"/actions/runs/{run_id}/attempts/2/jobs?per_page=100"] = dict(total_count=len(jobs), jobs=jobs)

    def deliver(self):
        with patch("maintenance_delivery.observe", return_value=self.current):
            return delivery.deliver(self, self.rule)

    def coordinate(self):
        with patch("maintenance_delivery.observe", return_value=self.current):
            return coordinator.continue_consumer(self, self.rule, self.contract)

    def verify(self):
        db = self.database()
        return github.verify_consumer(self.get, self.contract["policy"], db, candidate.current(db, self.item),
                                      self.oracle, self.app, committed=True)

    def bind(self, **kwargs):
        db = self.database()
        return github.bind_candidate(self.get, self.contract["policy"], db, candidate.current(db, self.item),
                                     target=self.oracle, app=self.app, now=NOW, allow_merged_native=True, **kwargs)


class ReceivingTests(unittest.TestCase):
    def test_issue_link_rechecked_on_fresh_writer_reads(self):
        provider = Receiver(self)
        pr = delivery.OpenPR(44, "main", provider.current["target"].revision, "other", "e"*40, 11, 55,
                             ("unrelated.md",), "Refs https://github.com/edithatogo/paper/issues/17")
        with patch.dict(provider.current, prs=(pr,)), self.assertRaisesRegex(ValueError, "competing_issue_pr"):
            provider.deliver()
        self.assertFalse(provider.writes)
        intent = provider.deliver()
        provider.current["prs"] += (replace(pr, body="Refs #17"),)
        with self.assertRaisesRegex(ValueError, "competing_issue_pr"):
            provider.deliver()
        provider.current["prs"] = provider.current["prs"][:1] + (replace(pr, body="Refs #170"),)
        self.assertEqual(provider.deliver(), intent)

    def test_published_repair_is_not_reenrolled_as_competing_work(self):
        provider = Receiver(self)
        provider.deliver()
        provider.targets = [provider.rule]
        prior = provider.remote.store().read()
        with patch.object(delivery, "observe", return_value=provider.current), \
                patch.object(candidate, "checkout") as checkout, \
                patch.object(github, "conflicting_candidates", return_value=[71]) as conflicts, \
                patch.object(candidate, "execute") as execute:
            workflow.scheduled_repair(provider)
        checkout.assert_not_called()
        conflicts.assert_not_called()
        execute.assert_not_called()
        self.assertEqual(provider.remote.store().read(), prior)

    def test_no_claim_waits_without_blocking_the_remaining_targets(self):
        from test_maintenance_state import Git

        provider = Receiver(self)
        provider.remote = Git()
        waiting = dict(provider.rule, repository_id=12)
        provider.targets = [provider.rule, waiting]
        seen = []

        def observe(session, rule):
            seen.append(rule)
            if rule == waiting:
                raise StopIteration
            return provider.current

        with patch.object(delivery, "observe", side_effect=observe), self.assertRaises(StopIteration):
            delivery.scheduled(provider)
        self.assertEqual(seen, provider.targets)
        self.assertFalse(provider.writes)
        with patch("remediation_ledger.get_issue", return_value={"outcome": "held"}), self.assertRaises(ValueError):
            provider.deliver()

    def test_writer_receipt_only(self):
        provider = Receiver(self)
        receipt = provider.deliver()
        self.assertEqual(receipt.head, provider.proof["head"])
        provider.receive(receipt.number)
        provider.deliver()  # release the publisher, not the issue claim
        with self.assertRaises(ValueError):
            provider.bind(number=receipt.number)
        provider.app["installation_id"] += 1
        with self.assertRaises(ValueError):
            provider.bind()
        provider.app["installation_id"] -= 1
        self.assertEqual(provider.bind()["record"]["receipt"]["pr"], receipt.number)

    def test_separate_declaration_and_both_receipts(self):
        provider = Receiver(self)
        repair = provider.deliver()
        provider.receive(repair.number)
        provider.deliver()
        issue = deepcopy(provider.issue)
        for field, value in (("body", issue["body"] + "\n- [ ] Also ship"),
                             ("labels", [{"name": "security"}])):
            provider.issue[field] = value
            with self.assertRaises(ValueError):
                provider.bind()
            provider.issue = deepcopy(issue)
        pr_run, = [r["workflow_runs"][0] for k, r in provider.runs.items() if "event=pull_request" in k]
        stale = deepcopy(pr_run["pull_requests"])
        stale[0]["base"]["sha"] = "4"*40
        with patch.dict(pr_run, pull_requests=stale), self.assertRaises(ValueError):
            provider.bind()
        first_job = next(iter(provider.jobs.values()))["jobs"][0]
        for change in (dict(run_attempt=1), dict(conclusion="skipped"), dict(head_sha="5"*40)):
            with self.subTest(change=change), patch.dict(first_job, change), self.assertRaises(ValueError):
                provider.bind()
        provider.bind()
        with patch.dict(first_job, conclusion="failure"), self.assertRaises(ValueError):
            provider.deliver()
        acceptance = provider.deliver()
        self.assertNotEqual(repair.head, acceptance.head)
        self.assertEqual(list(provider.changed), [".github/maintenance-acceptance/123.json"])
        self.assertEqual(acceptance, provider.deliver())
        provider.receive(acceptance.number)
        provider.deliver()
        self.assertEqual(provider.verify()["outcome"], "verified")
        self.assertEqual(len(provider.pulls), 2)
        self.assertEqual(provider.issue["state"], "open")
        for jobs in provider.jobs.values():
            with patch.dict(jobs["jobs"][0], conclusion="cancelled"), self.assertRaises(ValueError):
                provider.verify()
        entries = provider.trees[provider.current["target"].tree]["tree"]
        for path in ["value.txt", ".github/maintenance-acceptance/123.json"]:
            row = next(e for e in entries if e["path"] == path)
            with patch.dict(row, mode="120000"), self.assertRaises(ValueError):
                provider.verify()

    def integrated(self):
        provider = Receiver(self)
        provider.receive(provider.deliver().number)
        self.assertEqual(provider.coordinate(), "awaiting_publisher")
        provider.deliver()
        self.assertEqual(provider.coordinate(), "awaiting_declaration")
        provider.receive(provider.deliver().number)
        provider.deliver()
        return provider

    def test_changing_pr_and_runner_death_around_patch(self):
        from test_maintenance_recovery import Crash, interrupt

        for when in ("before", "after"):
            with self.subTest(when=when):
                provider = self.integrated()
                for pr in provider.pulls.values():
                    with patch.dict(pr["head"], sha="b"*40), self.assertRaises(ValueError):
                        provider.coordinate()
                self.assertFalse(any(m == "PATCH" for m, _, _ in provider.writes))
                with patch.object(provider, "request", interrupt(provider.request, "/issues/17", when)), \
                        self.assertRaises(Crash):
                    provider.coordinate()
                self.assertEqual(provider.coordinate(), "closure_unknown" if when == "before" else "verified")
                self.assertEqual(provider.coordinate(), "closure_unknown" if when == "before" else "retired")
                self.assertEqual(sum(m == "PATCH" for m, _, _ in provider.writes), int(when == "after"))

    def test_retire_only_verified(self):
        provider = self.integrated()
        self.assertEqual(provider.coordinate(), "verified")
        self.assertEqual(provider.coordinate(), "retired")
        self.assertEqual(sum(m == "PATCH" for m, _, _ in provider.writes), 1)
        self.assertEqual(provider.issue["state_reason"], "completed")

    def test_lost_response_and_changed_receipts(self):
        provider = self.integrated()
        provider.lost = True
        self.assertEqual(provider.coordinate(), "closure_unknown")
        with patch.dict(provider.issue, state_reason="not_planned"):
            self.assertEqual(provider.coordinate(), "closure_unknown")
        with patch.dict(provider.issue, title="scope changed"), self.assertRaises(ValueError):
            provider.coordinate()
        with patch.dict(list(provider.jobs.values())[-1]["jobs"][0], conclusion="failure"):
            self.assertEqual(provider.coordinate(), "closure_unknown")
        self.assertEqual(provider.coordinate(), "verified")
        self.assertEqual(sum(m == "PATCH" for m, _, _ in provider.writes), 1)

    def test_target_contract_is_not_the_central_oracle(self):
        _, current, contract = fixture(self)
        snapshot = replace(current["target"], branch="stable")
        target = completion.receiving_target(snapshot, dict(contract, branch="stable"))
        def get(path):
            self.assertEqual(path, "/repos/edithatogo/paper/git/ref/heads/stable")
            return dict(ref="refs/heads/stable", object=dict(type="commit", sha=snapshot.revision))
        self.assertTrue(completion.current(get, snapshot.revision, target=target))
        with self.assertRaises(ValueError):
            github.source_readers(get, contract["policy"])
        for change in ({"id": True}, {"blob": "b"*40}, {"path": "ci.yml"}, {"jobs": {"push": ["x"]}},
                       {"jobs": {"push": ["x"], "pull_request": ["x"]}}):
            invalid = deepcopy(contract)
            invalid["workflows"]["verify"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                workflow.received_policy(current, invalid, 1100)
