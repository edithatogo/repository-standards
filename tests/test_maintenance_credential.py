"""Installation scope and privilege separation, with no real credentials."""
from datetime import UTC, datetime, timedelta
import unittest

import yaml

import maintenance_capabilities as mc
import maintenance_credential as auth
import maintenance_delivery as delivery
from test_maintenance_delivery import inputs

NOW = datetime(2026, 12, 18, tzinfo=UTC)
APPS = {role: {"app_id": i, "installation_id": i+10, "repository_ids": [53 if role == "state" else 11]}
        for i, role in enumerate(auth.SCOPES, start=20)}


class FakeApp:
    def __init__(self, role):
        self.role = role
        self.owner = {"id": auth.OWNER_ID, "login": auth.OWNER}
        self.grants = auth.SCOPES[role]
        self.revoked = False
        self.extra = {}

    def request(self, method, path, value, status, payload=None):
        spec = APPS[self.role]
        if path == "/app":
            return {"owner": self.owner, "id": spec["app_id"], "permissions": self.grants}
        if method == "GET":
            return {"app_id": spec["app_id"], "account": self.owner, "permissions": self.grants,
                    "suspended_at": None, "repository_selection": "selected", "id": spec["installation_id"]}
        if method == "DELETE":
            self.revoked = True
            return
        self.minted = payload
        return {"token": "synthetic", "permissions": payload["permissions"], "repository_selection": "selected",
                "expires_at": (NOW + timedelta(hours=1)).isoformat(),
                "repositories": [{"id": spec["repository_ids"][0], "full_name": "edithatogo/paper",
                                  "private": self.role == "state", "owner": self.owner}], **self.extra}


class CredentialTests(unittest.TestCase):
    def mint(self, api, proposal=None):
        scope = auth.scope_for(APPS, api.role, APPS[api.role]["repository_ids"][0], "fake")
        return auth.installation(api.role, scope, api=api, admit=lambda *_: True, clock=lambda: NOW,
                                 signer=lambda *_: "fixture", proposal=proposal)

    def test_exact_permissions_and_revocation(self):
        for role in auth.SCOPES:
            api = FakeApp(role)
            proposal = delivery.prepare(now=1100, **inputs()) if role == "writer" else None
            with self.mint(api, proposal):
                self.assertFalse(api.revoked)
                self.assertEqual(api.minted["repository_ids"], APPS[role]["repository_ids"])
                self.assertEqual(api.minted["permissions"], auth.SCOPES[role])
            self.assertTrue(api.revoked)
        api = FakeApp("writer")
        proposal = delivery.prepare(now=1100, **inputs())
        path = mc.managed_path("managed_caller")
        del proposal.files[path]
        proposal.plan["paths"] = [row for row in proposal.plan["paths"] if row["path"] != path]
        with self.mint(api, proposal):
            self.assertNotIn("workflows", api.minted["permissions"])

    def test_revoke_even_when_scope_tampered(self):
        for bad in [{"permissions": {"administration": "read"}}, {"repository_selection": "all"},
                    {"repositories": []}, {"expires_at": NOW.isoformat()}]:
            api = FakeApp("close")
            api.extra = bad
            with self.assertRaises(ValueError), self.mint(api):
                self.fail("overbroad grant")
            self.assertTrue(api.revoked)
        with self.assertRaises(ValueError):
            auth.scope_for(APPS, "writer", 53, "fake")

    def test_in_flight_grants_stop_at_policy_change_or_expiry(self):
        from maintenance_hosted import API, GuardedAPI, Session
        from maintenance_rollout import GATES, STOP_SIGNALS
        from unittest.mock import patch

        job = Session.__new__(Session)
        job.checkout = "b"*40
        job.env = dict(GITHUB_ACTIONS="true", GITHUB_REPOSITORY=auth.CENTRAL,
                       GITHUB_REPOSITORY_ID="1318044577", RUNNER_ENVIRONMENT="github-hosted",
                       GITHUB_REF="refs/heads/main", GITHUB_EVENT_NAME="schedule", GITHUB_RUN_ATTEMPT="1",
                       GITHUB_WORKFLOW_REF=auth.WORKFLOW, GITHUB_SHA=job.checkout, GITHUB_WORKFLOW_SHA=job.checkout)
        job.record = dict(risks=dict.fromkeys(STOP_SIGNALS, False), schema_version=1,
                          producer="a"*40, observed_at=100, expires_at=200, gates=sorted(GATES["propose"]))
        job.config = dict(enabled=True, producer="a"*40, commission_sha256=mc.digest(job.record))
        job.now = lambda: 101
        ref = {"ref": "refs/heads/main", "object": {"sha": job.checkout, "type": "commit"}}
        meta = dict(full_name=auth.CENTRAL, id=1318044577, private=False, default_branch="main",
                    owner={"id": auth.OWNER_ID})
        job.get = lambda path: ref if "/git/" in path else meta
        with patch.object(API, "request") as network:
            grant = GuardedAPI("synthetic", job.current)
            grant.request("POST", "/tree")
            for method in ("POST", "PATCH"):
                with patch.dict(ref["object"], sha="c"*40), self.assertRaises(ValueError):
                    grant.request(method, "/side-effect")
                with patch.object(job, "now", return_value=200), self.assertRaises(ValueError):
                    grant.request(method, "/side-effect")
            network.assert_called_once_with("POST", "/tree", None)

    def test_a_gate_name_list_does_not_prove_private_state(self):
        from maintenance_hosted import Session
        from maintenance_rollout import GATES, STOP_SIGNALS
        from unittest.mock import patch

        job = Session.__new__(Session)
        job.env, job.checkout, job.store_id = {}, "a"*40, 53
        job.now = lambda: 101
        job.record = dict(risks=dict.fromkeys(STOP_SIGNALS, False), schema_version=1,
                          producer="a"*40, observed_at=100, expires_at=200, gates=sorted(GATES["propose"]),
                          apps=APPS, state_repository="edithatogo/fixture",
                          state_gates=["actions_disabled", "protected_tags", "no_force_or_delete", "zero_cost",
                                       "state_app_verified", "local_ownership_excluded", "rollback_tested"])
        job.config = dict(enabled=True, producer="a"*40, commission_sha256=mc.digest(job.record))
        with patch.object(auth, "trusted"), self.assertRaises(ValueError):
            job.current()

    def test_transaction_requires_all_jobs_including_denial_and_exact_source(self):
        from maintenance_hosted import verify_transaction
        from merge_conflict_remote_transaction import SOURCE_PATHS
        from maintenance_state import oid
        from unittest.mock import patch

        proof = {"path": ".github/workflows/conflict-transaction-qualification.yml",
                 "revision": "a"*40, "id": 34, "attempt": 1}
        repo = {"id": 1318044577}
        fields = dict(head_sha=proof["revision"], run_attempt=1, status="completed", conclusion="success")
        run = dict(fields, repository=repo, head_repository=repo, head_branch="main", event="push",
                   id=34, path=proof["path"], workflow_id=438767012)
        names = ("Transaction boundary tests", "Qualify read-token refusal", "Qualify owned synthetic refs")
        jobs = [dict(fields, name=name, id=i+1, run_id=34) for i, name in enumerate(names)]
        files = [dict(path=p, type="blob", mode="100644", sha=oid("blob", (mc.ROOT / p).read_bytes()))
                 for p in SOURCE_PATHS]

        def provider(path):
            if "/jobs?" in path:
                return {"total_count": len(jobs), "jobs": jobs}
            if "/commits/" in path:
                return {"sha": proof["revision"], "tree": {"sha": "b"*40}}
            if "/trees/" in path:
                return {"sha": "b"*40, "truncated": False, "tree": files}
            return run

        for event, attempt in (("push", 1), ("workflow_dispatch", 1), ("workflow_dispatch", 2)):
            run.update(event=event, run_attempt=attempt)
            proof["attempt"] = attempt
            for job in jobs:
                job["run_attempt"] = attempt
            with self.subTest(event=event, attempt=attempt), self.assertRaises(ValueError):
                verify_transaction(provider, proof)
        for row, change in [(run, {"event": "pull_request"}), (run, {"workflow_id": 44}),
                            (jobs[2], {"conclusion": "failure"}), (jobs[1], {"conclusion": "skipped"}),
                            (jobs[1], {"run_attempt": 2}), (files[0], {"sha": "3"*40})]:
            with patch.dict(row, change), self.assertRaises(ValueError):
                verify_transaction(provider, proof)

    def test_workflow_jobs_do_not_inherit_secrets_or_a_second_schedule(self):
        path = mc.ROOT / ".github/workflows"
        jobs = yaml.load((path / "estate-merge-conflicts.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
        self.assertNotIn("secrets", jobs["modular-maintenance"])
        flow = yaml.load((path / "maintenance-hosted.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(flow["on"]), {"workflow_call"})
        self.assertEqual(flow["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(flow["permissions"], jobs["modular-maintenance"]["permissions"])
        self.assertNotIn("F03_CLOSE_KEY", str(flow["jobs"]["agent"]))
        for name, job in flow["jobs"].items():
            self.assertIn("github.ref == 'refs/heads/main'", job["if"])
            self.assertEqual(job["runs-on"], "ubuntu-24.04")
            self.assertNotIn("F03_CLOSE_KEY" if name == "deliver" else "F03_WRITER_KEY", str(job))
            self.assertNotIn("upload-artifact", str(job))
