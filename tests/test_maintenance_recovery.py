"""Interrupt real F03 transitions against synthetic providers. No live credentials or output."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import maintenance_capabilities as mc
import maintenance_state as state
import remediation_ledger as ledger
from test_maintenance_delivery import Provider
from test_maintenance_state import Git, move, reserve

FIXTURE = Path(__file__).parent / "fixtures/maintenance-charged-v1.json"


class Crash(BaseException):
    """A killed runner, not a catchable HTTP failure."""


def interrupt(request, point, when):
    def call(method, url, *args):
        hit = method != "GET" and url.endswith(point)
        if hit and when == "before":
            raise Crash
        result = request(method, url, *args)
        if hit and when == "after":
            raise Crash
        return result
    return call


def charged():
    """Build the public test vector from a fake GitHub; never export a real journal."""
    api = Git()
    db = state.Hosted(api.store())
    with patch("maintenance_state.secrets.token_hex", side_effect=["1"*64, "2"*64]):
        record = reserve(db)["record"]
        if move(db, record, "implementing")["outcome"] != "transitioned":
            raise ValueError("fixture_not_charged")
    check = api.store().read()
    return mc.canonical({"head": check.head, "events": check.events}) + b"\n"


def restore():
    """Read the frozen provider vector in a new interpreter without dispatch or remote writes."""
    vector = mc.strict_json_loads(FIXTURE.read_bytes())
    api = Git()
    for index in range(1, len(vector["events"]) + 1):
        raw = state.document(api.target, api.head, vector["events"][:index])
        api.head = api.commit([api.head], api.tree(raw))
        api.tags["refs/" + api.store().tags + str(index)] = api.head
    if api.head != vector["head"]:
        raise ValueError("checkpoint_drift")

    def readonly(method, path, *args):
        if method != "GET":
            raise AssertionError("checkpoint_replayed")
        return api.request(method, path, *args)

    store = api.store()
    store.request = readonly
    db = state.Hosted(store, work_item={"private": "not persisted"})
    status = ledger.get_issue(db, repository_id=11, issue_id=71)
    record = status["record"]
    if (status["outcome"] != "found" or record["attempts"] != 1 or record["state"] != "implementing"
            or record["version"] != 2 or reserve(db)["outcome"] != "idempotent"
            or move(db, dict(record, version=1, state="ready"), "implementing")["outcome"] != "idempotent"):
        raise ValueError("checkpoint_not_recovered")


class RecoveryTests(unittest.TestCase):
    def test_frozen_charge_on_fresh_interpreter(self):
        self.assertEqual(charged(), FIXTURE.read_bytes())
        result = subprocess.run([sys.executable, "-I", "-B", "-c",
            "import sys; sys.path[:0] = ['scripts', 'tests']; from test_maintenance_recovery import restore; restore()"],
            cwd=mc.ROOT, capture_output=True, timeout=30, check=False)
        self.assertEqual(result.returncode, 0, result.stderr[-1024:])
        self.assertEqual(result.stdout, b"")

    def test_kill_before_and_after_every_charge_write(self):
        for point in ("/git/trees", "/git/commits", "/git/refs/heads/f03-state-v1/11", "/git/refs"):
            for when in ("before", "after"):
                with self.subTest(point=point, when=when):
                    api = Git()
                    db = state.Hosted(api.store())
                    record = reserve(db)["record"]
                    db.store.request = interrupt(api.request, point, when)
                    with self.assertRaises(Crash):
                        move(db, record, "implementing")
                    db = state.Hosted(api.store(), work_item=record["work_item"])
                    db.store.reconcile(expected_head=api.head)
                    persisted = point == "/git/refs" or point.endswith("/11") and when == "after"
                    self.assertEqual(reserve(db)["record"]["attempts"], int(persisted))
                    self.assertEqual(move(db, record, "implementing")["outcome"],
                                     "idempotent" if persisted else "transitioned")
                    self.assertEqual(reserve(db)["record"]["attempts"], 1)

    def test_scheduled_recovery_only_seals_a_reviewed_child(self):
        from contextlib import nullcontext
        from unittest.mock import Mock
        import maintenance_hosted as hosted

        api = Git()
        db = state.Hosted(api.store())
        record = reserve(db)["record"]
        api.fail = ("before", "POST /git/refs")
        self.assertEqual(move(db, record, "implementing")["outcome"], "held")
        api.fail = None
        original = api.head
        request = Mock(wraps=api.request)
        db.store.request = request
        job = hosted.Session.__new__(hosted.Session)
        job.role = "writer"
        job.env = {"GITHUB_EVENT_NAME": "schedule"}
        job.config = {"targets": [{"repository_id": 11, "enabled": True}]}
        job.ledger = Mock(return_value=nullcontext(db))
        recovery = {"repository_id": 11, "head": original}
        job.record = {"recovery": recovery}

        for updates in ({"repository_id": 12}, {"head": api.genesis}, {"head": None}):
            with patch.dict(recovery, updates), self.assertRaises(ValueError):
                job.recover()
        with patch.dict(job.env, GITHUB_EVENT_NAME="workflow_dispatch"), self.assertRaises(ValueError):
            job.recover()
        with patch.dict(job.config["targets"][0], enabled=False), self.assertRaises(ValueError):
            job.recover()
        with patch.object(job, "role", "agent"), self.assertRaises(ValueError):
            job.recover()
        api.fail = ("before", "GET /git/matching-refs/" + db.store.tags)
        with self.assertRaises(TimeoutError):
            job.recover()
        self.assertTrue(all(c.args[0] == "GET" for c in request.call_args_list))
        api.fail = ("after", "POST /git/refs")
        with patch.object(hosted, "Session", return_value=job), \
                patch("maintenance_delivery.scheduled") as publish, redirect_stdout(StringIO()):
            self.assertEqual(hosted.main(["writer"]), 0)
            api.fail = None
            self.assertEqual(hosted.main(["writer"]), 0)
            publish.assert_not_called()
        self.assertEqual([c.args for c in request.call_args_list if c.args[0] != "GET"],
                         [("POST", api.prefix + "/git/refs", {"ref": "refs/" + db.store.tags + "2",
                                                              "sha": original})])
        self.assertEqual(api.head, original)
        restarted = state.Hosted(api.store(), work_item=record["work_item"])
        self.assertEqual(move(restarted, record, "implementing")["outcome"], "idempotent")
        self.assertEqual(reserve(restarted)["record"]["attempts"], 1)

    def test_ambiguous_child_never_gets_a_watermark(self):
        for fault in ("reused_nonce", "wrong_watermark", "changed_prefix"):
            with self.subTest(fault=fault):
                api = Git()
                db = state.Hosted(api.store())
                record = reserve(db)["record"]
                parent = api.head
                move(db, record, "implementing")
                events = api.store().read().events
                tags = "refs/" + db.store.tags
                del api.tags[tags + "2"]
                if fault == "reused_nonce":
                    events[1]["nonce"] = events[0]["nonce"]
                elif fault == "wrong_watermark":
                    api.tags[tags + "0"] = parent
                else:
                    events[0]["arguments"]["max_attempts"] = 1
                api.head = api.commit([parent], api.tree(state.document(11, parent, events)))
                with self.assertRaises(ValueError):
                    api.store().reconcile(expected_head=api.head)
                self.assertNotIn(tags + "2", api.tags)

    def test_recovery_checks_every_sealed_prefix_before_sealing_or_accepting_a_repeat(self):
        for sealed in (False, True):
            with self.subTest(sealed=sealed):
                api = Git()
                db = state.Hosted(api.store())
                record = reserve(db)["record"]
                record = move(db, record, "implementing")["record"]
                self.assertEqual(move(db, record, "reviewing")["outcome"], "transitioned")
                prefix = "refs/" + db.store.tags
                if not sealed:
                    del api.tags[prefix + "3"]
                api.tags[prefix + "0"] = api.commit([], api.tree(state.document(12, None, [])))
                before = api.tags.copy()
                with self.assertRaises(ValueError):
                    db.store.reconcile(expected_head=api.head)
                self.assertEqual(api.tags, before)

    def test_kill_before_and_after_every_publication_write(self):
        for point in ("/git/trees", "/git/commits", "/git/refs", "/pulls"):
            for when in ("before", "after"):
                with self.subTest(point=point, when=when):
                    provider = Provider()
                    with patch.object(provider, "request", interrupt(provider.request, point, when)), \
                            self.assertRaises(Crash):
                        provider.publish()
                    effects = provider.writes[:]
                    if point == "/pulls" and when == "after":
                        self.assertEqual(provider.publish().number, 7)
                        self.assertEqual(provider.publish().number, 7)
                    else:
                        with self.assertRaises(ValueError):
                            provider.publish()
                    self.assertEqual(provider.writes, effects)
                    self.assertLessEqual(len(provider.data["prs"]), 1)

    def test_scheduled_restart_binds_interrupted_pr_to_exact_writer(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        import maintenance_delivery as delivery

        provider = Provider()
        with patch.object(provider, "request", interrupt(provider.request, "/pulls", "after")), self.assertRaises(Crash):
            provider.publish()
        effects = provider.writes[:]
        app = {"bot_id": 23, "installation_id": 77}
        session = SimpleNamespace(record={"apps": {"writer": app}}, now=lambda: 1100,
                                  targets=provider.data["config"]["targets"],
                                  get=lambda path: provider.request("GET", path),
                                  ledger=lambda n: nullcontext(state.Hosted(provider.remote.store())),
                                  api=lambda *args: nullcontext(provider))
        with patch.object(delivery, "observe", return_value=provider.data):
            for wrong in [{"bot_id": 999}, {"installation_id": 78}]:
                with patch.dict(app, wrong), self.assertRaises(ValueError):
                    delivery.scheduled(session)
            delivery.scheduled(session)
            delivery.scheduled(session)
        self.assertEqual(provider.writes, effects)
        record, _ = state.Hosted(provider.remote.store()).reservation()
        self.assertEqual((record["state"], record["publication"]["number"]), ("published", 7))

    def test_lost_state_error_cannot_escape_into_actions_log(self):
        import maintenance_hosted as hosted

        for role in ("writer", "close", "agent"):
            output = StringIO()
            with patch.object(hosted, "Session", side_effect=ValueError("private test payload")), \
                    redirect_stdout(output), redirect_stderr(output):
                self.assertNotEqual(hosted.main([role]), 0)
            self.assertNotIn("private test payload", output.getvalue())
