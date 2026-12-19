"""Real private SQLite lifecycle for verified coverage archives.

All provider and attestation replies are synthetic. The verifier itself, exact
archive validation, SQLite transactions, backup and restore run normally.
"""

from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from attested_evidence import AttestationError
import inventory_private_store as store
import inventory_coverage_receipt as receipt
from inventory_snapshot_ledger import record_snapshot, snapshot_history
from test_inventory_snapshot_ledger import context, fixture
from test_inventory_coverage_receipt import (
    REPO, RID, WID, RUN, ATTEMPT, ART, archive, provider,
)
from test_inventory_interval_history import BOUNDS, observation, failure


@unittest.skipUnless(store.supported(), "Descriptor-backed private storage required")
class PrivateCoverageHistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve(strict=True)
        self.live = self.directory("live")
        self.backup = self.directory("backup")
        self.restored = self.directory("restored")
        self.raw = archive(observation(0))

    def directory(self, name):
        path = self.root / name
        path.mkdir(mode=0o700)
        return path

    def ingest(self, db, raw=None, *, run_id=RUN, artifact_id=ART,
               conclusion="success", deny=False, after_change=None):
        raw = self.raw if raw is None else raw
        get, download, verify, calls = provider(raw, conclusion=conclusion,
                                                after_change=after_change)
        prefix = f"repos/{REPO}/actions"
        def adapted_get(path, query):
            original = path.replace(f"/runs/{run_id}", f"/runs/{RUN}")
            original = original.replace(f"/artifacts/{artifact_id}", f"/artifacts/{ART}")
            result = get(original, query)
            if path == f"{prefix}/runs/{run_id}":
                return dict(result, id=run_id)
            def adjust(a):
                return dict(a, id=artifact_id,
                            name=f"inventory-coverage-{run_id}-{ATTEMPT}",
                            workflow_run=dict(a["workflow_run"], id=run_id))
            if path.endswith("/artifacts"):
                return dict(result, artifacts=[adjust(a) for a in result["artifacts"]])
            if path == f"{prefix}/artifacts/{artifact_id}":
                return adjust(result)
            return result
        def adapted_download(path, limit):
            return download(path.replace(f"/artifacts/{artifact_id}/zip", f"/artifacts/{ART}/zip"), limit)
        def adapted_verify(value, **ctx):
            if deny:
                raise AttestationError("attestation_unverified")
            self.assertEqual(ctx["expected_run_id"], run_id)
            return verify(value, **ctx)
        result = receipt.ingest_coverage_run(
            db, adapted_get, adapted_download, verify=adapted_verify,
            repository=REPO, repository_id=RID, workflow_id=WID, run_id=run_id,
            expected_run_attempt=ATTEMPT, expected_digest=hashlib.sha256(raw).hexdigest())
        return result

    def history(self, db, **changes):
        return receipt.coverage_history(db, **({
            "repository": REPO, "repository_id": RID, "workflow_id": WID,
            "start": BOUNDS[0][0], "end": BOUNDS[0][1]} | changes))

    def test_explicit_backed_up_upgrade_preserves_v1_snapshots(self):
        _, run, artifact, raw = fixture()
        with store.open_store(self.live) as db:
            self.assertTrue(record_snapshot(db, raw, **context(run, artifact))["inserted"])
            before = snapshot_history(db, repository_id=7)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            with self.assertRaises(store.StoreError):
                self.ingest(db)
            saved = store.enable_coverage_history(db, self.backup)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(snapshot_history(db, repository_id=7), before)
            self.assertTrue(self.ingest(db)["inserted"])
        self.assertEqual(saved["sha256"], hashlib.sha256(
            (self.backup / store.BACKUP_NAME).read_bytes()).hexdigest())
        store.restore_store(self.backup / store.BACKUP_NAME, self.restored, saved["sha256"])
        with store.open_store(self.restored) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(snapshot_history(db, repository_id=7), before)

    def test_reopen_exact_replay_and_backup_restore_keep_archive_bytes(self):
        with store.open_store(self.live) as db:
            store.enable_coverage_history(db, self.backup)
            result = self.ingest(db)
            self.assertTrue(result["inserted"])
            self.assertFalse(result["durable_storage_verified"])
            self.assertFalse(result["write_authorized"])
        destination = self.directory("v2backup")
        with store.open_store(self.live) as db:
            self.assertFalse(self.ingest(db)["inserted"])
            before = self.history(db)
            self.assertEqual(before["intervals"][0]["status"], "observed")
            self.assertEqual(before["retained_observations"], 1)
            self.assertFalse(before["provenance_authenticated"])
            self.assertFalse(before["durable_storage_verified"])
            self.assertNotIn(hashlib.sha256(self.raw).hexdigest(), repr(before))
            stored = db.execute("SELECT archive FROM coverage_receipts").fetchone()[0]
            self.assertEqual(stored, self.raw)
            saved = store.backup_store(db, destination)
        store.restore_store(destination / store.BACKUP_NAME, self.restored, saved["sha256"])
        with store.open_store(self.restored) as db:
            self.assertEqual(self.history(db), before)
            self.assertFalse(self.ingest(db)["inserted"])
        self.assertEqual((self.live / store.DATABASE_NAME).stat().st_mode & 0o777, 0o600)

    def test_disagreeing_signed_observations_retained_without_replacement(self):
        with store.open_store(self.live) as db:
            store.enable_coverage_history(db, self.backup)
            self.ingest(db)
            result = self.ingest(db, archive(failure(0)), run_id=11,
                                 artifact_id=13, conclusion="failure")
            self.assertTrue(result["inserted"])
            self.assertEqual(result["interval_status"], "incomplete")
            history = self.history(db)
            self.assertEqual(history["intervals"][0]["status"], "conflict")
            self.assertEqual(history["retained_observations"], 2)
            self.assertFalse(history["all_intervals_have_consistent_metadata"])
            self.assertFalse(history["backfill_dispatch_authorized"])

    def test_identity_and_artifact_reuse_rejected_without_data_loss(self):
        with store.open_store(self.live) as db:
            store.enable_coverage_history(db, self.backup)
            self.ingest(db)
            with self.assertRaises(receipt.CoverageReceiptError):
                self.ingest(db, archive(observation(0, count=2)))
            with self.assertRaises(receipt.CoverageReceiptError):
                self.ingest(db, archive(observation(0)), run_id=11, artifact_id=ART)
            self.assertEqual(self.history(db)["retained_observations"], 1)

    def test_invalid_signature_or_changed_metadata_never_retained(self):
        with store.open_store(self.live) as db:
            store.enable_coverage_history(db, self.backup)
            with self.assertRaises(receipt.CoverageReceiptError):
                self.ingest(db, deny=True)
            with self.assertRaises(receipt.CoverageReceiptError):
                self.ingest(db, after_change=lambda r: r.update(run_attempt=3))
            self.assertEqual(self.history(db)["retained_observations"], 0)
            self.assertEqual(self.history(db)["intervals"][0]["status"], "missing")

    def test_backup_failure_and_unknown_schema_do_not_upgrade(self):
        with store.open_store(self.live) as db:
            with self.assertRaises(store.StoreError):
                store.enable_coverage_history(db, self.root / "absent")
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            db.execute("CREATE TABLE unexpected (x TEXT)")
            with self.assertRaises(store.StoreError):
                store.enable_coverage_history(db, self.backup)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_retained_tampering_and_unmanaged_connections_rejected(self):
        with closing(sqlite3.connect(":memory:")) as unmanaged:
            with self.assertRaises(store.StoreError):
                self.ingest(unmanaged)
        with store.open_store(self.live) as db:
            store.enable_coverage_history(db, self.backup)
            self.ingest(db)
            db.execute("UPDATE coverage_receipts SET archive=?", (b"altered",))
            with self.assertRaises(receipt.CoverageReceiptError):
                self.history(db)

    def test_row_capacity_and_horizon_are_fail_closed(self):
        with store.open_store(self.live) as db:
            store.enable_coverage_history(db, self.backup)
            self.ingest(db)
            with patch.object(receipt, "MAX_RECEIPTS", 0):
                with self.assertRaises(receipt.CoverageReceiptError):
                    self.history(db)
            with self.assertRaises(receipt.CoverageReceiptError):
                self.history(db, start=BOUNDS[1][0])
            self.assertEqual(self.history(db)["retained_observations"], 1)


    def test_ephemeral_rehearsal_qualifies_recovery_without_claiming_deployment(self):
        get, download, verify, calls = provider(self.raw)
        result = receipt.retention_rehearsal(
            get, download, verify=verify, repository=REPO, repository_id=RID,
            workflow_id=WID, run_id=RUN, expected_run_attempt=ATTEMPT,
            expected_digest=hashlib.sha256(self.raw).hexdigest())
        self.assertTrue(result["producer_attestation_verified"])
        self.assertTrue(result["producer_run_verified"])
        self.assertTrue(result["local_retention_recorded"])
        self.assertEqual(result["local_recovery"], {
            "scope": "ephemeral_runner", "migration_verified": True,
            "pre_upgrade_restore_verified": True, "reopen_verified": True,
            "backup_restore_verified": True, "retained_observations": 1})
        self.assertFalse(result["durable_storage_verified"])
        self.assertFalse(result["write_authorized"])
        self.assertFalse(result["backfill_dispatch_authorized"])
        self.assertEqual(calls.count("verify"), 4)
        self.assertNotIn(hashlib.sha256(self.raw).hexdigest(), repr(result))

    def test_ephemeral_rehearsal_fails_closed_if_native_verification_fails(self):
        get, download, _, calls = provider(self.raw)
        def deny(value, **ctx):
            raise AttestationError("attestation_unverified")
        with self.assertRaises(receipt.CoverageReceiptError):
            receipt.retention_rehearsal(
                get, download, verify=deny, repository=REPO, repository_id=RID,
                workflow_id=WID, run_id=RUN, expected_run_attempt=ATTEMPT,
                expected_digest=hashlib.sha256(self.raw).hexdigest())

    def test_ephemeral_rehearsal_cannot_report_success_after_restore_failure(self):
        get, download, verify, _ = provider(self.raw)
        with patch.object(store, "restore_store", side_effect=store.StoreError("restore_failed")):
            with self.assertRaises(receipt.CoverageReceiptError):
                receipt.retention_rehearsal(
                    get, download, verify=verify, repository=REPO, repository_id=RID,
                    workflow_id=WID, run_id=RUN, expected_run_attempt=ATTEMPT,
                    expected_digest=hashlib.sha256(self.raw).hexdigest())
