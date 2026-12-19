"""The commission needs both original receipts, not job display names."""
import io
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import maintenance_capabilities as mc
import maintenance_completion as native
from maintenance_hosted import verify_transaction
from maintenance_state import oid
import merge_conflict_remote_transaction as remote
from test_merge_conflict_receive_pack import DirectReceiver
from test_merge_conflict_remote_transaction import NativeProvider


class TransactionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory:
            api = DirectReceiver(directory)
            cls.write = remote.qualify(api.wire, run_id="34", run_attempt="1", nonce="a"*32)
        with tempfile.TemporaryDirectory() as directory:
            reader = NativeProvider(directory, writable=False)
            cls.revision = reader.main
            access = dict(refused=True, observed_http_status=403, github_request_id="A:B:1:2:3")
            with patch.object(remote.receive_pack, "discovery_denial", return_value=access):
                cls.denial = remote.qualify_denial(reader, run_id="34", run_attempt="1", nonce="b"*32)
        for receipt in (cls.denial, cls.write):
            assert receipt["passed"]
            receipt.update(source_revision=cls.revision, source_binding_verified_after=True,
                           source_sha256={p: mc.digest((mc.ROOT / p).read_bytes()) for p in remote.SOURCE_PATHS})

    def setUp(self):
        self.proof = dict(path=".github/workflows/conflict-transaction-qualification.yml",
                          revision=self.revision, id=34, attempt=1, artifacts={})
        repo = dict(id=native.REPO_ID, full_name=remote.REPOSITORY)
        common = dict(head_sha=self.revision, run_attempt=1, status="completed", conclusion="success")
        self.run = dict(common, repository=repo, head_repository=repo, head_branch="main",
                        event="workflow_dispatch", id=34, path=self.proof["path"], workflow_id=438767012)
        jobs = {
            "Transaction boundary tests": ["Exercise native Git protocol and provider boundaries"],
            "Qualify read-token refusal": ["Verify a read-only token cannot create an owned fixture ref",
                                          "Preserve original denial receipt"],
            "Qualify owned synthetic refs": ["Qualify atomic update, stale refusal, compensation and cleanup",
                                            "Preserve original transaction receipt"],
        }
        self.jobs = [dict(common, name=name, id=i+1, run_id=34,
                          steps=[dict(name=s, status="completed", conclusion="success") for s in steps])
                     for i, (name, steps) in enumerate(jobs.items())]
        self.files = [dict(path=p, type="blob", mode="100644", sha=oid("blob", (mc.ROOT / p).read_bytes()))
                      for p in remote.SOURCE_PATHS]
        self.archive, self.meta = {}, {}
        self.pack("denial", self.denial)
        self.pack("write", self.write)

    def pack(self, kind, receipt):
        identifier = 11 if kind == "denial" else 12
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("receipt.json", mc.canonical(receipt))
        raw = out.getvalue()
        self.archive[identifier] = raw
        self.proof["artifacts"][kind] = dict(id=identifier, sha256=mc.digest(raw))
        self.meta[identifier] = dict(id=identifier, name=f"conflict-transaction-{kind}-34-1",
                                     size_in_bytes=len(raw), expired=False, digest="sha256:" + mc.digest(raw),
                                     workflow_run=dict(id=34, head_sha=self.revision, head_branch="main",
                                                       repository_id=native.REPO_ID, head_repository_id=native.REPO_ID))

    def get(self, path):
        if "/jobs?" in path:
            return {"total_count": len(self.jobs), "jobs": self.jobs}
        if "/commits/" in path:
            return {"sha": self.revision, "tree": {"sha": "b"*40}}
        if "/trees/" in path:
            return {"sha": "b"*40, "truncated": False, "tree": self.files}
        if "/artifacts/" in path:
            return self.meta[int(path.split("/")[-1])]
        self.assertEqual(path, native.ROOT + "/actions/runs/34")
        return self.run

    def verify(self):
        verify_transaction(self.get, self.proof, download=self.archive.__getitem__)

    def test_both_archives_steps_and_reviewed_sources_required(self):
        self.verify()
        for obj, change in [(self.run, {"event": "push"}), (self.run, {"event": "pull_request"}), (self.run, {"workflow_id": 44}),
                            (self.run, {"run_attempt": 2}), (self.proof, {"attempt": True}),
                            (self.jobs[2], {"conclusion": "failure"}), (self.jobs[1], {"conclusion": "skipped"}),
                            (self.jobs[1], {"run_attempt": 2}), (self.run, {"workflow_id": True}), (self.files[0], {"sha": "3"*40}),
                            (self.jobs[0], {"steps": []}), (self.jobs[1]["steps"][1], {"conclusion": "skipped"}),
                            (self.jobs[2], {"steps": self.jobs[2]["steps"]*2}),
                            (self.meta[11], {"expired": True}), (self.meta[12]["workflow_run"], {"id": 35}),
                            (self.proof["artifacts"]["write"], {"sha256": "a"*64}),
                            (self.archive, {11: self.archive[12]}), (self.archive, {12: self.archive[12] + b"!"})]:
            with self.subTest(fields=list(change)), patch.dict(obj, change), self.assertRaises(ValueError):
                self.verify()

    def test_new_archive_hash_cannot_substitute_for_a_valid_receipt(self):
        for obj, changes in [
            (self.denial, dict(mode="write_canary")), (self.denial["git_discovery"], dict(refused=False)),
            (self.denial["git_discovery"], dict(github_request_id=None)),
            (self.denial["git_discovery"], dict(github_request_id="not-a-native-trace")),
            (self.write, dict(write_authorized=True)), (self.write, dict(run_attempt="2")),
            (self.write, dict(source_sha256={})), (self.write, dict(cleanup_verified=1)),
            (self.write["checks"], dict(stale_base_rejected_atomically=False)),
            (self.write["operations"][7], dict(outcome="indeterminate")),
            (self.write["operations"][7], dict(rejection_diagnostic={
                "phase": "report", "protocol": "spokes_v2", "reason": "git_unexpected_success",
                "mismatch_fields": ["ref", "current", "expected"], "statuses": ["lock_ng", "ok"]})),
            (self.write["operations"][7]["rejection_diagnostic"], dict(companion="current_guard_ok")),
            (self.write["operations"][3], dict(response_discarded_for_test=False)),
            (self.write["operations"][8]["ref_updates"][0], dict(force=True)),
        ]:
            with self.subTest(change=changes), patch.dict(obj, changes):
                self.pack("write", self.write)
                self.pack("denial", self.denial)
                with self.assertRaises(ValueError):
                    self.verify()

    def test_archives_never_inherit_commission_or_app_credentials(self):
        from maintenance_transaction import download_zip
        import os

        with patch.dict(os.environ, F03_COMMISSION="not-forwarded", F03_STATE_KEY="not-forwarded"), \
                patch("maintenance_transaction.run_bounded", return_value=b"zip") as process:
            self.assertEqual(download_zip("synthetic-read", 11), b"zip")
            with self.assertRaises(ValueError):
                download_zip("synthetic-read", "../other")
        process.assert_called_once()
        args, options = process.call_args
        self.assertEqual(args[0][-1], native.ROOT + "/actions/artifacts/11/zip")
        self.assertEqual(options["env"]["GH_TOKEN"], "synthetic-read")
        self.assertNotIn("not-forwarded", options["env"].values())

    def test_recheck_before_acceptance(self):
        for target in (self.run, self.meta[11]):
            with self.subTest(target=target["id"]):
                original = self.get

                def changing(path):
                    if path.endswith("/artifacts/12"):
                        target["id"] = 999
                    return original(path).copy()

                with patch.dict(target), patch.object(self, "get", changing), self.assertRaises(ValueError):
                    self.verify()
