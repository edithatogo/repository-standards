"""Run-bound synthetic evidence canary; native verification mocked at the edge."""
import hashlib
import json
import unittest
from unittest.mock import patch

from attested_evidence import AttestationError
from systemone_evidence_canary import CanaryError, produce, verify

CONTEXT = dict(revision='a' * 40, run_id=123, run_attempt=1)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def valid(raw):
    return {'disposition': 'producer_authenticated_for_review',
            'producer_attestation_verified': True, 'producer_run_verified': True,
            'bundle_sha256': digest(raw), 'provider_evidence_verified': False,
            'owner_approval_verified': False, 'inference_authorized': False,
            'write_authorized': False, 'admission_authorized': False,
            'reservation_released': False}


class EvidenceCanaryTests(unittest.TestCase):
    def test_fixture_is_deterministic_and_unique_per_run_revision_and_attempt(self):
        raw = produce(**CONTEXT)
        self.assertEqual(raw, produce(**CONTEXT))
        self.assertEqual(json.loads(raw)['scope'], 'synthetic_trial_evidence')
        self.assertEqual(set(json.loads(raw)['models']), {'d1.3-ultra'})
        for mutation in ({'revision': 'b' * 40}, {'run_id': 124}, {'run_attempt': 2}):
            self.assertNotEqual(raw, produce(**{**CONTEXT, **mutation}))
        self.assertNotIn(b'Synthetic source', raw)

    def test_invalid_context_cannot_build(self):
        for mutation in ({'revision': 'main'}, {'run_id': True}, {'run_id': 0},
                         {'run_attempt': -1}, {'run_attempt': 2**63 - 1}):
            with self.assertRaises(CanaryError):
                produce(**{**CONTEXT, **mutation})

    def test_wrong_expected_digest_stops_before_native_verification(self):
        with patch('systemone_evidence_canary.verify_bundle') as check:
            with self.assertRaises(CanaryError):
                verify(expected_digest='0' * 64, **CONTEXT)
            check.assert_not_called()

    def test_positive_wrong_attempt_and_positive_recheck_are_required(self):
        raw = produce(**CONTEXT)
        with patch('systemone_evidence_canary.verify_bundle', return_value=valid(raw)) as check:
            with patch('systemone_evidence_canary.authenticate_bytes',
                       side_effect=AttestationError('attestation_run_mismatch')) as negative:
                result = verify(expected_digest=digest(raw), **CONTEXT)
        self.assertEqual(check.call_count, 2)
        self.assertEqual(negative.call_args.kwargs['expected_run_attempt'], 2)
        self.assertEqual(negative.call_args.kwargs['expected_digest'], digest(raw))
        self.assertEqual(negative.call_args.args[0], raw)
        self.assertEqual(result['disposition'], 'fixture_provenance_verified')
        self.assertTrue(result['producer_run_verified'])
        self.assertTrue(result['wrong_attempt_rejected'])
        for field in ('provider_evidence_verified', 'owner_approval_verified',
                      'inference_authorized', 'write_authorized', 'admission_authorized'):
            self.assertFalse(result[field])

    def test_generic_outage_or_success_of_wrong_attempt_is_not_a_negative_control(self):
        raw = produce(**CONTEXT)
        for side_effect in (None, AttestationError('attestation_unverified')):
            with patch('systemone_evidence_canary.verify_bundle', return_value=valid(raw)):
                with patch('systemone_evidence_canary.authenticate_bytes', side_effect=side_effect):
                    with self.assertRaises(CanaryError):
                        verify(expected_digest=digest(raw), **CONTEXT)

    def test_failed_recheck_or_unsafe_positive_result_holds(self):
        raw = produce(**CONTEXT)
        for first, second in ((valid(raw), {'disposition': 'hold'}),
                              ({**valid(raw), 'inference_authorized': True}, valid(raw))):
            with patch('systemone_evidence_canary.verify_bundle', side_effect=[first, second]):
                with patch('systemone_evidence_canary.authenticate_bytes',
                           side_effect=AttestationError('attestation_run_mismatch')):
                    with self.assertRaises(CanaryError):
                        verify(expected_digest=digest(raw), **CONTEXT)


    def test_workflow_has_only_main_signer_and_read_only_verifier(self):
        from pathlib import Path
        import yaml
        root = Path(__file__).resolve().parents[1]
        source = (root / '.github/workflows/systemone-evidence-canary.yml').read_text()
        workflow = yaml.load(source, Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow['on']), {'push', 'workflow_dispatch'})
        self.assertEqual(workflow['on']['push']['branches'], ['main'])
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(set(workflow['jobs']), {'prepare', 'attest', 'verify'})
        for job in workflow['jobs'].values():
            self.assertEqual(job['if'], "github.repository == 'edithatogo/repository-standards' && github.ref == 'refs/heads/main'")
        self.assertEqual(workflow['jobs']['prepare']['permissions'], {'contents': 'read'})
        attest = workflow['jobs']['attest']
        self.assertEqual(attest['needs'], 'prepare')
        self.assertEqual(attest['permissions'], {'contents': 'read', 'id-token': 'write', 'attestations': 'write'})
        self.assertEqual(len(attest['steps']), 1)
        self.assertEqual(attest['steps'][0]['uses'], 'actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8')
        self.assertEqual(workflow['jobs']['verify']['permissions'], {'contents': 'read', 'attestations': 'read'})
        self.assertEqual(workflow['jobs']['verify']['needs'], ['prepare', 'attest'])
        self.assertNotIn('secrets.', source)


if __name__ == '__main__':
    unittest.main()
