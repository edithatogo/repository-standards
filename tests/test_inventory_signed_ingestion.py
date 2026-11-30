import hashlib
import json
import sqlite3
import unittest

from attested_evidence import AttestationError
from inventory_coverage import CoverageError
from inventory_ingestion import canary
from inventory_signed_ingestion import SignedInventoryError, ingest_signed
from inventory_snapshot_ledger import snapshot_history
from test_inventory_ingestion import PINS, Provider, REPO, sample


class SignedVerifier:
    def __init__(self, raw, *, allow_wrong_attempt=False, allow_substitution=False, unavailable=False):
        self.raw = raw
        self.calls = []
        self.allow_wrong_attempt = allow_wrong_attempt
        self.allow_substitution = allow_substitution
        self.unavailable = unavailable

    def __call__(self, raw, **context):
        self.calls.append((raw, context))
        if self.unavailable:
            raise AttestationError('attestation_unverified')
        if context['expected_run_attempt'] != 1 and not self.allow_wrong_attempt:
            raise AttestationError('attestation_run_mismatch')
        if raw != self.raw and not self.allow_substitution:
            raise AttestationError('attestation_unverified')
        return {'artifact_sha256': hashlib.sha256(raw).hexdigest(),
                'producer_attestation_verified': True, 'producer_run_verified': True,
                'snapshot_verified': False, 'write_authorized': False}


class SignedInventoryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = sample()
        self.provider = Provider(self.fixture)
        self.verifier = SignedVerifier(self.fixture[2])
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)

    def ingest(self, **changes):
        context = dict(repository=REPO, repository_id=7, workflow_id=22, run_id=11,
                       producer_pins=PINS, verify=self.verifier)
        context.update(changes)
        return ingest_signed(self.provider.get, self.provider.download, self.db, **context)

    def test_signed_archive_is_bound_to_exact_metadata_before_commit(self):
        report = self.ingest()
        self.assertTrue(report['attestation_verified'])
        self.assertTrue(report['producer_run_verified'])
        self.assertTrue(report['all_target_snapshots_recorded'])
        self.assertEqual(report['ingestion']['inserted'], 1)
        self.assertEqual(report['negative_controls'], {'wrong_attempt_rejected': True,
                         'altered_bytes_not_verified': True, 'altered_bytes_failure_classified': False,
                         'positive_recheck_passed': True})
        self.assertEqual(len(self.verifier.calls), 4)
        context = self.verifier.calls[0][1]
        self.assertEqual(context['expected_digest'], self.fixture[1]['digest'].split(':')[1])
        self.assertEqual(context['producer_revision'], self.fixture[0]['head_sha'])
        self.assertEqual(context['expected_run_id'], 11)
        self.assertEqual(context['expected_run_attempt'], 1)
        self.assertEqual(context['workflow'], 'pr-integration-plan.yml')
        self.assertFalse(report['production_persistence_verified'])
        self.assertFalse(report['historical_attempts_complete'])
        self.assertFalse(report['write_authorized'])
        for private in ('pull_requests', 'archive_sha256', 'example/project', 'run_id'):
            self.assertNotIn(private, json.dumps(report))

    def test_verified_repeat_is_idempotent(self):
        self.ingest()
        repeat = self.ingest()
        self.assertEqual(repeat['ingestion']['inserted'], 0)
        self.assertEqual(repeat['ingestion']['unchanged'], 1)
        self.assertEqual(len(snapshot_history(self.db, repository_id=7)), 1)

    def test_signed_admission_uses_the_private_recovery_lifecycle(self):
        report = canary(self.provider.get, self.provider.download, ingester=ingest_signed,
                        repository=REPO, repository_id=7, workflow_id=22, run_id=11,
                        producer_pins=PINS, verify=self.verifier)
        self.assertTrue(report['attestation_verified'])
        self.assertEqual(report['local_recovery'], {'reopen_verified': True,
                         'backup_restore_verified': True, 'snapshots': 1, 'scope': 'ephemeral_runner'})
        self.assertFalse(report['production_persistence_verified'])

    def test_incomplete_verifier_receipt_never_admits_a_snapshot(self):
        for changes in ({'producer_attestation_verified': False}, {'producer_run_verified': False},
                        {'artifact_sha256': '0' * 64}):
            with self.subTest(changes=changes):
                def incomplete(raw, **context):
                    return dict(self.verifier(raw, **context), **changes)

                with self.assertRaises(SignedInventoryError):
                    self.ingest(verify=incomplete)
        self.assertEqual(self.db.execute('SELECT name FROM sqlite_master').fetchall(), [])

    def test_missing_or_unavailable_signature_never_falls_back_to_unsigned(self):
        self.verifier.unavailable = True
        with self.assertRaises(AttestationError):
            self.ingest()
        self.assertEqual(self.db.execute('SELECT name FROM sqlite_master').fetchall(), [])

    def test_wrong_run_lookup_is_rejected_before_download(self):
        original = self.provider.get

        def wrong(path, query):
            result = original(path, query)
            if path.endswith('/runs/11'):
                return dict(result, id=12)
            return result

        self.provider.get = wrong
        with self.assertRaises(SignedInventoryError):
            self.ingest()
        self.assertEqual(self.provider.downloads, [])

    def test_incomplete_or_failed_producer_is_not_a_signed_candidate(self):
        for changes in ({'status': 'in_progress', 'conclusion': None}, {'conclusion': 'failure'},
                        {'head_branch': 'feature'}, {'event': 'pull_request'}):
            with self.subTest(changes=changes):
                row, artifact, raw = self.fixture
                self.provider = Provider((dict(row, **changes), artifact, raw))
                with self.assertRaises((SignedInventoryError, CoverageError)):
                    self.ingest()
                self.assertEqual(self.provider.downloads, [])

    def test_byte_substitution_is_rejected_before_signature_lookup(self):
        self.provider.bad_bytes.add(11)
        with self.assertRaises(ValueError):
            self.ingest()
        self.assertEqual(self.verifier.calls, [])

    def test_unapproved_producer_cannot_use_signature_as_pin_bypass(self):
        self.provider.pin_drift = True
        with self.assertRaises(SignedInventoryError):
            self.ingest()
        self.assertEqual(self.provider.downloads, [])
        self.assertEqual(self.verifier.calls, [])

    def test_changes_during_signature_verification_prevent_commit(self):
        verify = self.verifier

        def race(raw, **context):
            result = verify(raw, **context)
            self.provider.rerun.add(11)
            return result

        with self.assertRaises(SignedInventoryError):
            self.ingest(verify=race)
        self.assertEqual(self.db.execute('SELECT name FROM sqlite_master').fetchall(), [])

    def test_negative_control_false_acceptance_blocks_admission(self):
        for option in ('allow_wrong_attempt', 'allow_substitution'):
            with self.subTest(option=option):
                self.verifier = SignedVerifier(self.fixture[2], **{option: True})
                with self.assertRaisesRegex(SignedInventoryError, 'negative_control'):
                    self.ingest()
        self.assertEqual(self.db.execute('SELECT name FROM sqlite_master').fetchall(), [])

    def test_native_outage_is_not_a_qualified_wrong_attempt_rejection(self):
        verify = self.verifier

        def outage(raw, **context):
            if context['expected_run_attempt'] != 1:
                raise AttestationError('attestation_unverified')
            return verify(raw, **context)

        with self.assertRaisesRegex(SignedInventoryError, 'negative_control'):
            self.ingest(verify=outage)

    def test_altered_lookup_failure_does_not_claim_classified_byte_rejection(self):
        accepts_any_bytes = SignedVerifier(self.fixture[2], allow_substitution=True)

        def altered_lookup_outage(raw, **context):
            if raw != self.fixture[2]:
                raise AttestationError('attestation_unverified')
            return accepts_any_bytes(raw, **context)

        report = self.ingest(verify=altered_lookup_outage)
        self.assertTrue(report['negative_controls']['altered_bytes_not_verified'])
        self.assertFalse(report['negative_controls']['altered_bytes_failure_classified'])
        self.assertNotIn('altered_bytes_rejected', report['negative_controls'])

    def test_positive_recheck_after_negative_probes_must_pass(self):
        verify = self.verifier
        calls = 0

        def later_failure(raw, **context):
            nonlocal calls
            calls += 1
            if calls == 4:
                raise AttestationError('attestation_unverified')
            return verify(raw, **context)

        with self.assertRaises(AttestationError):
            self.ingest(verify=later_failure)
        self.assertEqual(self.db.execute('SELECT name FROM sqlite_master').fetchall(), [])


if __name__ == '__main__':
    unittest.main()
