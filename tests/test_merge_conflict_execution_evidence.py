"""Synthetic composition checks for the existing advisory claim and model review.

No real repository fetch, inference, dispatch or writer is exercised here.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from merge_conflict_controller import digest
from merge_conflict_execution_evidence import review_execution_evidence
from model_role_admission import reassessment_plan
import test_merge_conflict_retained_inputs as retained_fixture
import test_model_role_admission as role_fixture


class ExecutionEvidenceTests(unittest.TestCase):
    def setUp(self):
        fixture = retained_fixture.RetainedInputTests()
        fixture.setUp()
        receipt = fixture.replay()
        snapshot = fixture.snap
        candidate = role_fixture.candidate()
        registry = json.loads(role_fixture.REGISTRY.read_text())
        current = {'coding': {'candidate': candidate, 'expected': candidate}}
        state = reassessment_plan(registry, current, {}, as_of=role_fixture.NOW)['roles']['coding']
        prior = {'coding': {'binding_sha256': state['binding_sha256'],
                           'role_policy_sha256': state['role_policy_sha256'],
                           'evaluation_receipt_sha256': '8' * 64,
                           'evaluated_at': role_fixture.NOW}}
        claim = dict(schema_version=1, scope='synthetic', disposition='current_advisory_claim',
                     reason='advisory_only', operation_key=receipt['operation_key'], fence=1,
                     claimant='primary', evidence_authenticated=False, execution_authorized=False,
                     inference_authorized=False, write_authorized=False, merge_authorized=False)
        self.args = dict(receipt=receipt, expected_receipt_sha256=digest(receipt),
                         snapshot=snapshot, policy_sha256=receipt['policy_sha256'], claim=claim,
                         registry=registry, candidate=candidate, expected_candidate=copy.deepcopy(candidate),
                         prior=prior, as_of=role_fixture.NOW, scope='synthetic')

    def check(self, **changes):
        report = review_execution_evidence(**{**self.args, **changes})
        for flag in ('evidence_authenticated', 'live_claim_verified', 'runtime_qualified',
                     'admission_authorized', 'execution_authorized', 'inference_authorized',
                     'write_authorized', 'merge_authorized'):
            self.assertIs(report[flag], False)
        return report

    def test_matching_fixture_is_not_runtime_or_execution_admission(self):
        report = self.check()
        self.assertEqual(report['status'], 'fixture_evidence_consistent')
        self.assertEqual(report['runtime_status'], 'reported_recent_not_verified')
        self.assertEqual(report['operation_key'], self.args['receipt']['operation_key'])
        self.assertEqual(report['receipt_sha256'], self.args['expected_receipt_sha256'])
        self.assertIsNone(report['champion'])
        self.assertIn('live_conflict_claim_unqualified', report['operational_holds'])
        self.assertIn('conflict_runtime_unqualified', report['operational_holds'])

    def test_live_scope_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'unsupported_scope'):
            self.check(scope='live')

    def test_receipt_identity_and_fresh_snapshot_must_match(self):
        for changes in (dict(expected_receipt_sha256='f' * 64),
                        dict(snapshot=dict(self.args['snapshot'], base_sha='f' * 40)),
                        dict(snapshot=dict(self.args['snapshot'], hold_label=True)),
                        dict(policy_sha256='f' * 64)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.check(**changes)

    def test_positive_authority_flags_and_incomplete_receipts_are_refused(self):
        for field in ('execution_claimed', 'inference_authorized', 'write_authorized',
                      'merge_authorized', 'atomic_freshness_verified', 'source_retention_guaranteed'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                changed = dict(self.args['receipt'], **{field: True})
                self.check(receipt=changed, expected_receipt_sha256=digest(changed))
        changed = dict(self.args['receipt'])
        del changed['native_receipt_sha256']
        with self.assertRaises(ValueError):
            self.check(receipt=changed, expected_receipt_sha256=digest(changed))

    def test_missing_or_historical_claim_does_not_count_as_current(self):
        self.assertEqual(self.check(claim=None)['claim_status'], 'hold_missing_claim')
        for disposition in ('reserved', 'already_reserved', 'held', 'retired'):
            with self.subTest(disposition=disposition):
                result = self.check(claim=dict(self.args['claim'], disposition=disposition))
                self.assertEqual(result['status'], 'held')
                self.assertEqual(result['claim_status'], 'hold_claim_not_current')

    def test_claim_mismatch_or_authority_is_refused(self):
        for change in (dict(operation_key='f' * 64), dict(fence=True), dict(scope='live'),
                       dict(execution_authorized=True), dict(claimant='unknown')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(claim=dict(self.args['claim'], **change))

    def test_no_model_or_no_prior_evaluation_holds(self):
        report = self.check(candidate=None, expected_candidate=None, prior={})
        self.assertEqual(report['runtime_status'], 'hold_no_candidate_evidence')
        self.assertEqual(report['status'], 'held')
        report = self.check(prior={})
        self.assertEqual(report['runtime_status'], 'due_no_prior_evaluation')
        self.assertEqual(report['status'], 'held')

    def test_model_runtime_identity_drift_or_expiry_holds(self):
        changed = dict(self.args['candidate'], runtime_receipt_sha256='9' * 64)
        self.assertEqual(self.check(candidate=changed)['runtime_status'], 'hold_identity_mismatch')
        self.assertEqual(self.check(candidate=changed, expected_candidate=changed)['runtime_status'],
                         'due_binding_changed')
        self.assertEqual(self.check(as_of='2026-12-29T00:00:00Z')['runtime_status'], 'due_expired')

    def test_non_coding_role_or_invented_champion_is_refused(self):
        changed = dict(self.args['candidate'], role='nli')
        with self.assertRaises(ValueError):
            self.check(candidate=changed, expected_candidate=changed)
        registry = copy.deepcopy(self.args['registry'])
        registry['roles']['coding']['champion'] = 'example/coder'
        with self.assertRaises(ValueError):
            self.check(registry=registry)


class NativeAdvisoryClaimTests(unittest.TestCase):
    def test_existing_ledger_persists_single_advisory_claim_for_retained_fixture(self):
        from remediation_ledger import (RECOVERY_FIELDS, check_recovery, consume_recovery_dispatch,
                                        reserve_recovery)

        fixture = ExecutionEvidenceTests()
        fixture.setUp()
        args = fixture.args
        snap = {field: args['snapshot'][field] for field in RECOVERY_FIELDS}
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'advisory.sqlite'
            identity = dict(snapshot=snap, fresh=snap, policy_digest=args['policy_sha256'],
                            claimant='primary', now=role_fixture.NOW, scope='synthetic')
            first = reserve_recovery(database, **identity, evidence_digest=digest(args['receipt']))
            self.assertEqual(first['disposition'], 'reserved')
            self.assertIs(first['execution_authorized'], False)
            replay = reserve_recovery(database, **identity, evidence_digest=digest(args['receipt']))
            self.assertEqual(replay['disposition'], 'already_reserved')
            self.assertEqual(replay['fence'], first['fence'])
            competing = reserve_recovery(database, **dict(identity, claimant='standby'),
                                         evidence_digest=digest(args['receipt']))
            self.assertEqual(competing['disposition'], 'held')
            changed = reserve_recovery(database, **identity, evidence_digest='f' * 64)
            self.assertEqual(changed['disposition'], 'held')
            current = check_recovery(database, **identity, fence=first['fence'])
            self.assertEqual(current['disposition'], 'current_advisory_claim')
            report = fixture.check(claim=current)
            self.assertEqual(report['status'], 'fixture_evidence_consistent')
            # The incumbent dispatch contract requires an actual candidate tree.
            # A semantic residual has none. Do not substitute a fabricated tree.
            attempt = consume_recovery_dispatch(database, **identity, fence=first['fence'],
                                                candidate_tree=None, profile_digest='1' * 64)
            self.assertEqual(attempt['disposition'], 'held')
            self.assertIs(attempt['dispatch_consumed'], False)
            self.assertIs(attempt['dispatch_executed'], False)


if __name__ == '__main__':
    unittest.main()
