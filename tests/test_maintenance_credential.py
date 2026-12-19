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


def private_record():
    def rule(number, target, ref, protection):
        return dict(id=number, source="edithatogo/fixture", source_type="Repository", enforcement="active",
                    target=target, updated_at="2026-12-16T21:26:31.605+10:00", bypass_actors=[],
                    conditions={"ref_name": {"include": [ref], "exclude": []}},
                    rules=[{"type": protection}, {"type": "deletion"}])

    return dict(apps=APPS, observed_at=100, state_repository="edithatogo/fixture",
                state_proof=dict(repository_id=53, observed_at=100, actions_enabled=False,
                                 reader=dict(app_id=33, installation_id=43, repository_ids=[53],
                                             permissions={"metadata": "read", "administration": "read"}),
                                 evidence={k: mc.digest(k) for k in ("zero_cost", "rollback_tested",
                                                                   "local_ownership_excluded")},
                                 branch=rule(41, "branch", "refs/heads/f03-state-v1/*", "non_fast_forward"),
                                 tag=rule(42, "tag", "refs/tags/f03-watermark-v1/*/*", "update")))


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
        job.record = dict(private_record(), risks=dict.fromkeys(STOP_SIGNALS, False), schema_version=1,
                          producer="a"*40, expires_at=200, gates=sorted(GATES["propose"]))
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

    def test_legacy_transaction_without_receipts_never_qualifies(self):
        from maintenance_hosted import verify_transaction
        from unittest.mock import Mock

        proof = {"path": ".github/workflows/conflict-transaction-qualification.yml",
                 "revision": "a"*40, "id": 34, "attempt": 1}
        provider = Mock()
        with self.assertRaises(ValueError):
            verify_transaction(provider, proof, download=Mock())
        provider.assert_not_called()

    def test_private_evidence_bound_to_reader_store_time_and_enforced_rules(self):
        import maintenance_state as state
        from unittest.mock import patch

        record = private_record()
        proof = record["state_proof"]
        state.witness(record)
        for obj, bad in (
            (proof, dict(actions_enabled=0)), (proof, dict(actions_enabled=True)),
            (proof, dict(observed_at=99)), (proof, dict(repository_id=12)), (proof, dict(evidence={})),
            (proof["reader"], dict(repository_ids=[53, 90])), (proof["reader"], dict(permissions={})),
            (proof["reader"], dict(app_id=APPS["writer"]["app_id"])),
            (proof["reader"], dict(installation_id=APPS["state"]["installation_id"])),
            (proof["branch"], dict(bypass_actors=[{"actor_id": 5}])),
            (proof["branch"], dict(rules=[{"type": "deletion"}])),
            (proof["branch"], dict(enforcement="evaluate")), (proof["tag"], dict(id=41)),
            (proof["tag"], dict(source="edithatogo/elsewhere")), (proof["tag"], dict(target="branch")),
            (proof["tag"], dict(rules=[{"type": "deletion"}, {"type": "non_fast_forward"}])),
            (proof["tag"], dict(conditions={"ref_name": {"include": ["refs/tags/*"], "exclude": []}})),
        ):
            with self.subTest(bad=bad), patch.dict(obj, bad), self.assertRaises(ValueError):
                state.witness(record)

    def test_private_rules_rechecked_before_state_and_consumer_writes(self):
        from contextlib import contextmanager
        from unittest.mock import Mock, patch
        from maintenance_hosted import Session, API

        session = Session.__new__(Session)
        session.record = private_record()
        session.store_id, session.env = 53, {"GITHUB_EVENT_NAME": "workflow_dispatch"}
        session.record.update(expires_at=200)
        session.now = lambda: 101
        session.current = Mock()
        session.keys = {"state": "fake", "close": "fake"}
        proof = session.record["state_proof"]
        rules = {r["id"]: dict(r, current_user_can_bypass="never") for r in (proof["branch"], proof["tag"])}
        meta = dict(id=53, full_name="edithatogo/fixture", owner=dict(id=auth.OWNER_ID),
                    private=True, visibility="private", archived=False, disabled=False, fork=False,
                    default_branch="main")
        sent = []

        def request(method, path, body=None):
            if method == "GET" and path == "/repos/edithatogo/fixture":
                return meta
            if method == "GET":
                self.assertTrue(path.startswith("/repos/edithatogo/fixture/rulesets/"))
                return rules[int(path.split("/")[-1])]
            sent.append(path)

        @contextmanager
        def grant(*args, **kwargs):
            yield "synthetic"

        with patch.object(API, "request", side_effect=request), patch.object(auth, "installation", grant):
            with session.ledger(11) as ledger, session.api("close", 11) as close:
                ledger.store.request("PATCH", "/state")
                close.request("POST", "/close")
                for obj, bad in [(rules[42], dict(updated_at="later")),
                                 (rules[42], dict(current_user_can_bypass="always")),
                                 (rules[42], dict(bypass_actors=[{}])), (rules[42], dict(rules=[])),
                                 (meta, dict(private=False, visibility="public")),
                                 (meta, dict(default_branch="f03-state-v1/11")), (meta, dict(id=54))]:
                    with patch.dict(obj, bad), self.subTest(bad=bad):
                        with self.assertRaises(ValueError):
                            ledger.store.request("PATCH", "/unsafe")
                        with self.assertRaises(ValueError):
                            close.request("POST", "/unsafe")
                with patch.dict(rules[41], enforcement="disabled"), self.assertRaises(ValueError):
                    ledger.store.attest(53, 11)
            with session.ledger(11), self.assertRaises(ValueError):
                close.request("POST", "/different-grant")
            with self.assertRaises(ValueError):
                close.request("POST", "/outside")
        self.assertEqual(sent, ["/state", "/close"])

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
