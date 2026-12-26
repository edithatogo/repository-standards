"""The normal PR guard, App binding and durable intent must all agree."""
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import maintenance_capabilities as mc
import maintenance_delivery as delivery
import pr_automerge_guard as guard
from test_maintenance_end_to_end import Consumer, Provider
from test_pr_automerge_guard import make_pr, make_repo_payload, passing_checks


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        repo = self.repo = Consumer(Path(folder.name), "docs")
        first = Provider(repo.observe())
        first.remote = repo.remote
        saved = first.publish()
        repo.record(first.changes)
        repo.received(saved, first.plan)
        before = repo.config["revisions"][0]
        before["pins"] = dict.fromkeys(["docs-ci", "community"], before["commit"])
        next_pin = repo.config["producer"] = "d"*40
        repo.config["revisions"].append({"commit": next_pin, "pins": {**before["pins"], "docs-ci": next_pin}})
        self.writer = Provider(repo.observe())
        self.writer.remote = repo.remote
        receipt = self.writer.publish()
        self.record = {"apps": {"writer": {"bot_id": 23, "installation_id": 77}},
                       "upgrade_reviews": {"11": {"caller_id": 51, "reviewer_id": 71}}}
        self.merges = []
        meta = {"id": 11}
        branch = delivery.PREFIX + receipt.operation_key
        self.pr = dict(node_id="PR1", number=receipt.number, user={"id": 23, "node_id": "BOT1"},
                       base=dict(sha=repo.revision, ref="main", repo=meta),
                       head=dict(sha=receipt.head, ref=branch, repo=meta))
        self.graph = make_pr(id="PR1", number=receipt.number, baseRefOid=repo.revision,
                             headRefOid=receipt.head, headRefName=branch, mergeStateStatus="CLEAN",
                             author={"__typename": "Bot", "login": "some-app[bot]", "id": "BOT1"})
        self.review = dict(id=11, state="APPROVED", user={"id": 71}, commit_id=receipt.head)
        flow = mc.managed_path("managed_caller")
        status = dict(status="completed", run_attempt=2, head_sha=receipt.head, conclusion="success")
        run = dict(status, id=111, run_number=4, workflow_id=51, head_branch=branch, repository=meta,
                   head_repository=meta, event="pull_request", path=flow, pull_requests=[self.pr])
        self.jobs = [dict(status, id=i+1, run_id=111, name=name)
                     for i, name in enumerate(self.writer.plan["verification"]["checks"])]
        self.routes = {"/pulls/7": self.pr, "/pulls/7/reviews?per_page=100": [self.review],
                       "/actions/workflows/51": dict(path=flow, id=51, state="active"),
                       f"/actions/runs?head_sha={receipt.head}&event=pull_request&per_page=100":
                           dict(total_count=1, workflow_runs=[run]),
                       "/actions/runs/111/attempts/2/jobs?per_page=100": dict(total_count=len(self.jobs), jobs=self.jobs)}

        self.checks = []
        for job in self.jobs:
            url = f"https://api.github.com/repos/edithatogo/paper/check-runs/{job['id']}"
            job["check_run_url"] = url
            self.checks.append(dict(id=job["id"], name=job["name"], head_sha=receipt.head, url=url,
                                    app={"id": 15368}, status="completed", conclusion="success"))
        self.listing = dict(total_count=len(self.checks), check_runs=self.checks)
        self.routes[f"/commits/{receipt.head}/check-runs?filter=all&per_page=100"] = self.listing
        self.protected = {"context": self.jobs[0]["name"], "integration_id": 15368}
        self.parameters = dict(strict_required_status_checks_policy=True, required_status_checks=[self.protected])
        self.rules = [dict(type="required_status_checks", parameters=self.parameters),
                      dict(type="pull_request", parameters={"required_review_thread_resolution": True})]
        self.routes["/rules/branches/main?per_page=100"] = self.rules
        self.audit = dict(repository_id=11, number=7, draw_sha256="f"*64, ledger_sha256="b"*64,
                          complete=True, eligible=20, sampled=2, completed=1, adverse=0, oldest_pending_at=900)
        self.record.update(observed_at=1000, expires_at=1800)
        self.record["upgrade_reviews"]["11"].update(
            owner_audit=self.audit, required_checks=[self.protected["context"]], rules_sha256=mc.digest(sorted(self.rules, key=mc.canonical)))

    def get(self, path):
        return self.routes[path.removeprefix("/repos/edithatogo/paper")]

    def api(self, role, repo_id, proposal=None):
        self.assertEqual((role, repo_id, proposal.plan["change_class"]), ("writer", 11, "upgrade"))
        return nullcontext(self)

    def ledger(self, repo_id):
        return nullcontext(self.repo.database)

    @staticmethod
    def now():
        return 1100

    def request(self, method, path, body=None):
        if path != "/graphql":
            return self.writer.request(method, path, body)
        if body["query"] == guard.SINGLE_PR_QUERY:
            return {"data": {"repository": make_repo_payload(nameWithOwner="edithatogo/paper", pullRequest=self.graph)}}
        if body["query"] == guard.REQUIRED_CHECKS_QUERY:
            self.assertEqual(body["variables"], {"id": self.graph["id"]})
            return {"data": passing_checks(self.graph)}
        self.assertEqual(body["query"], guard.MERGE_CLEAN_PR_MUTATION)
        self.assertEqual(self.repo.database.reservation()[0]["state"], "merge_intent")
        self.merges.append(body["variables"])
        raise TimeoutError  # GitHub might have merged. Never send a second mutation.

    def deliver(self):
        with patch.object(delivery, "observe", return_value=self.writer.data):
            return delivery.deliver(self, self.repo.rule)

    def interrupt_intent(self, change):
        transition = delivery.delivery_transition

        def interrupt(ledger, **kwargs):
            result = transition(ledger, **kwargs)
            if kwargs["state"] == "merge_intent":
                change()
            return result

        with patch.object(delivery, "delivery_transition", side_effect=interrupt), self.assertRaises(ValueError):
            self.deliver()
        with self.assertRaisesRegex(ValueError, "merge_requires_reconciliation"):
            self.deliver()
        self.assertEqual(self.merges, [])

    def test_selection_threshold_is_exact_and_does_not_exempt_unselected_prs(self):
        import maintenance_upgrade as upgrade

        saved = delivery.Published(**self.repo.database.reservation()[0]["publication"])
        boundary = 2**256 // 10
        for value, selected in [(boundary-1, True), (boundary, False)]:
            with patch.dict(self.audit, draw_sha256=f"{value:064x}"):
                self.assertIs(upgrade.audit_proof(self.audit, saved, self.record, 1100)["sampled"], selected)

    def test_unbound_or_missing_audit_and_unsafe_history_hold_even_with_green_jobs(self):
        for change in [dict(repository_id=12), dict(number=8), dict(draw_sha256="not-a-digest"),
                       dict(ledger_sha256=""), dict(adverse=1), dict(completed=4),
                       dict(completed=True), dict(eligible=0), dict(oldest_pending_at=None),
                       dict(oldest_pending_at=1001), dict(complete=False)]:
            with self.subTest(change=change), patch.dict(self.audit, change), self.assertRaises(ValueError):
                self.deliver()
        with patch.dict(self.record["upgrade_reviews"]["11"], owner_audit=None), self.assertRaises(ValueError):
            self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def audit_deadline(self):
        due = self.audit["oldest_pending_at"] + 7*86400
        self.record.update(observed_at=due - 10, expires_at=due)
        data = self.writer.data
        data["observation"] = replace(data["observation"], observed_at=due - 10)
        return due

    def test_audit_deadline_crossed_during_intent(self):
        due = self.audit_deadline()
        with patch.object(self, "now", return_value=due-1) as clock:
            self.interrupt_intent(lambda: setattr(clock, "return_value", due))

    def test_commission_cannot_outlive_audit_deadline(self):
        due = self.audit_deadline()
        with patch.object(self, "now", return_value=due-1), patch.dict(self.record, expires_at=due+1), \
                self.assertRaisesRegex(ValueError, "owner_audit_expiry"):
            self.deliver()
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def test_final_clock_tick_must_respect_audit_deadline(self):
        due = self.audit_deadline()
        run = guard.run_guard
        with patch.object(self, "now", return_value=due-1) as clock:
            def during_last_check(**kwargs):
                result = run(**kwargs)
                if not kwargs["apply"]:
                    clock.side_effect = (due-1, due)
                return result

            with patch.object(guard, "run_guard", side_effect=during_last_check), \
                    self.assertRaisesRegex(ValueError, "owner_audit_overdue"):
                self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "merge_intent")

    def test_previous_audit_due_at_seven_days_blocks_before_intent(self):
        due = self.audit_deadline()
        with patch.object(self, "now", return_value=due), self.assertRaisesRegex(ValueError, "owner_audit_overdue"):
            self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def test_pr_run_must_have_tested_the_verified_base(self):
        listing, = [v for k, v in self.routes.items() if k.startswith("/actions/runs?")]
        run, = listing["workflow_runs"]
        for base in [dict(self.pr["base"], sha="9"*40), {"ref": "main", "repo": {"id": 11}}]:
            with self.subTest(base=base), patch.dict(run, pull_requests=[dict(self.pr, base=base)]), \
                    self.assertRaisesRegex(ValueError, "wrong_candidate_run"):
                self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def test_guard_requires_exact_app_bound_success_not_just_a_clean_pr(self):
        for row, edit in [
            (self.protected, {"integration_id": None}), (self.protected, {"context": "different"}),
            (self.parameters, {"strict_required_status_checks_policy": False}),
            (self.listing, {"total_count": 101}),
            (self.listing, {"total_count": len(self.checks)+1,
                            "check_runs": self.checks + [dict(self.checks[0], id=123)]}),
            (self.checks[1], {"app": {"id": 7}}), (self.jobs[1], {"check_run_url": self.checks[0]["url"]}),
            (self.checks[0], {"app": {"id": 7}}), (self.checks[0], {"head_sha": self.repo.revision}),
            (self.checks[0], {"conclusion": "skipped"}), (self.checks[0], {"id": 123}),
            (self.jobs[0], {"check_run_url": "https://api.github.com/repos/unrelated/project/check-runs/1"}),
        ]:
            with self.subTest(edit=edit), patch.dict(row, edit):
                # A matching pin is necessary but cannot bless invalid rules.
                pin = mc.digest(sorted(self.rules, key=mc.canonical))
                with patch.dict(self.record["upgrade_reviews"]["11"], rules_sha256=pin), self.assertRaises(ValueError):
                    self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def test_incomplete_or_unreviewed_rules_never_authorize_handoff(self):
        path = "/rules/branches/main?per_page=100"
        review = self.record["upgrade_reviews"]["11"]
        for rules in ([], self.rules * 2, self.rules + [{"type": "deletion"}] * 98):
            pin = mc.digest(sorted(rules, key=mc.canonical))
            with self.subTest(count=len(rules)), patch.dict(self.routes, {path: rules}), \
                    patch.dict(review, rules_sha256=pin), self.assertRaises(ValueError):
                self.deliver()
        for contexts in (None, [], ["unknown"], [self.protected["context"]] * 2):
            with patch.dict(review, required_checks=contexts), self.assertRaises(ValueError):
                self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def test_changed_non_status_rule_spends_intent_without_merging(self):
        self.interrupt_intent(lambda: self.rules.pop())

    def test_initial_protection_matches_independent_pin_in_any_order(self):
        self.rules.reverse()
        with patch.dict(self.record["upgrade_reviews"]["11"], rules_sha256="a" * 64), self.assertRaises(ValueError):
            self.deliver()
        self.assertEqual(self.merges, [])
        with self.assertRaises(TimeoutError):
            self.deliver()
        self.assertEqual(len(self.merges), 1)

    def test_app_change_during_intent_blocks_even_a_green_check(self):
        self.interrupt_intent(lambda: self.checks[0].update(app={"id": 7}))

    def test_job_failure_during_intent(self):
        self.interrupt_intent(lambda: self.jobs[0].update(conclusion="failure"))

    def test_even_a_successful_new_attempt_invalidates_intent(self):
        def rerun():
            listing, = [v for k, v in self.routes.items() if k.startswith("/actions/runs?")]
            listing["workflow_runs"][0]["run_attempt"] = 3
            jobs = [dict(job, run_attempt=3, id=job["id"]+10) for job in self.jobs]
            self.routes["/actions/runs/111/attempts/3/jobs?per_page=100"] = dict(total_count=len(jobs), jobs=jobs)
        self.interrupt_intent(rerun)

    def test_live_base_advance_during_intent_even_if_pr_still_clean(self):
        self.interrupt_intent(lambda: self.graph["baseRef"]["target"].update(oid="e" * 40))

    def test_unconfirmed_required_check_never_spends_intent(self):
        with patch(__name__ + ".passing_checks", return_value={"node": None}), self.assertRaises(ValueError):
            self.deliver()
        self.assertEqual(self.merges, [])
        self.assertEqual(self.repo.database.reservation()[0]["state"], "published")

    def test_graphql_eligibility_lost_during_intent(self):
        self.interrupt_intent(lambda: self.graph.update(mergeStateStatus="BLOCKED"))

    def test_merge_requires_fresh_approval_normal_guard_and_checks(self):
        for row, changes in [(self.review, {"commit_id": "9"*40}), (self.review, {"user": {"id": 23}}),
                             (self.graph, {"mergeStateStatus": "BLOCKED"}),
                             (self.graph, {"labels": {"nodes": [], "pageInfo": {"hasNextPage": False}}})]:
            with self.subTest(change=changes), patch.dict(row, changes):
                self.deliver()
        for change in [{"head_sha": "a"*40}, {"conclusion": "skipped"}, {"run_attempt": 1}]:
            with patch.dict(self.jobs[0], change), self.assertRaises(ValueError):
                self.deliver()
        self.assertEqual(self.merges, [])
        with self.assertRaises(TimeoutError):
            self.deliver()
        with self.assertRaisesRegex(ValueError, "merge_requires_reconciliation"):
            self.deliver()
        self.assertEqual(self.merges, [{"pullRequestId": "PR1", "expectedHeadOid": self.writer.head}])
        self.repo.record(self.writer.changes)
        active, _ = self.repo.database.reservation()
        self.repo.received(delivery.Published(**active["publication"]), self.writer.plan)
        self.assertIsNone(self.repo.database.reservation()[0])
