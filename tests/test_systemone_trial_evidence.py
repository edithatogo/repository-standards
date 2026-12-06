"""Synthetic trial evidence boundary; no real attestation service or provider calls."""
import hashlib
import json
import unittest
from unittest.mock import patch

from systemone_hosted_probe import RECEIPTS
from systemone_probe_campaign import plan_campaign
from systemone_trial_evidence import EvidenceHold, build_bundle, verify_bundle
from test_systemone_hosted_probe import NOW, evidence

LATER = '2026-12-06T05:10:00Z'
EXPIRES = '2026-12-06T06:00:00Z'
MODEL = 'd1.3-ultra'
CONTEXT = dict(producer_repository='edithatogo/repository-standards',
               producer_revision='a' * 40, workflow='systemone-trial-evidence.yml',
               expected_run_id=123, expected_run_attempt=1)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture():
    raw = {key: ('Synthetic source for ' + key).encode() for key in RECEIPTS}
    e = evidence()
    e['receipt_digests'] = {key: sha(value) for key, value in raw.items()}
    cfg = dict(campaign_id='a' * 64, evidence_by_model={MODEL: e},
               approved_cap_microusd=173, now=NOW)
    plan = plan_campaign(**cfg)
    return dict(expected_manifest_sha256=plan['manifest_sha256'],
                evidence_artifacts={sha(value): value for value in raw.values()},
                valid_until=EXPIRES, observed_now=LATER, **cfg)


class TrialEvidenceTests(unittest.TestCase):
    def test_bundle_binds_exact_manifest_and_source_bytes(self):
        cfg = fixture()
        raw = build_bundle(**cfg)
        self.assertEqual(raw, build_bundle(**cfg))
        value = json.loads(raw)
        self.assertEqual(value['manifest_sha256'], cfg['expected_manifest_sha256'])
        self.assertEqual(value['approved_cap_microusd'], 173)
        self.assertEqual(set(value['models'][MODEL]['receipt_digests']), RECEIPTS)
        self.assertNotIn(b'Synthetic source', raw)

    def test_missing_extra_or_changed_artifact_holds(self):
        cfg = fixture()
        artifacts = cfg['evidence_artifacts']
        for mutated in ({}, {**artifacts, 'f' * 64: b'extra'},
                        {**artifacts, next(iter(artifacts)): b'mutated'}):
            with self.assertRaises(EvidenceHold):
                build_bundle(**{**cfg, 'evidence_artifacts': mutated})

    def test_cross_category_reuse_is_rejected(self):
        cfg = fixture()
        model = cfg['evidence_by_model'][MODEL]
        model['receipt_digests']['retention'] = model['receipt_digests']['price']
        cfg['expected_manifest_sha256'] = plan_campaign(**{k: cfg[k] for k in
            ('campaign_id', 'evidence_by_model', 'approved_cap_microusd', 'now')})['manifest_sha256']
        cfg['evidence_artifacts'] = {k: v for k, v in cfg['evidence_artifacts'].items()
                                     if k in model['receipt_digests'].values()}
        with self.assertRaises(EvidenceHold):
            build_bundle(**cfg)

    def test_selected_comparators_require_same_spend_allocation(self):
        cfg = fixture()
        other = evidence('d1.2')
        source = {key: ('Other synthetic source for ' + key).encode() for key in RECEIPTS}
        other['receipt_digests'] = {key: sha(value) for key, value in source.items()}
        cfg['evidence_by_model']['d1.2'] = other
        cfg['comparators'] = ('d1.2',)
        cfg['approved_cap_microusd'] = 346
        cfg['evidence_artifacts'].update({sha(value): value for value in source.values()})

        def refresh():
            cfg['expected_manifest_sha256'] = plan_campaign(**{k: cfg[k] for k in
                ('campaign_id', 'evidence_by_model', 'approved_cap_microusd', 'now', 'comparators')})['manifest_sha256']

        refresh()
        with self.assertRaises(EvidenceHold):
            build_bundle(**cfg)
        removed = other['receipt_digests']['spend']
        other['receipt_digests']['spend'] = cfg['evidence_by_model'][MODEL]['receipt_digests']['spend']
        del cfg['evidence_artifacts'][removed]
        refresh()
        self.assertEqual(set(json.loads(build_bundle(**cfg))['models']), {MODEL, 'd1.2'})

    def test_bundle_expiry_cannot_exceed_evidence_freshness_window(self):
        cfg = fixture()
        cfg['evidence_by_model'][MODEL]['valid_until'] = '2026-12-07T10:00:00Z'
        cfg['valid_until'] = '2026-12-07T04:30:00Z'
        cfg['expected_manifest_sha256'] = plan_campaign(**{k: cfg[k] for k in
            ('campaign_id', 'evidence_by_model', 'approved_cap_microusd', 'now')})['manifest_sha256']
        with self.assertRaises(EvidenceHold):
            build_bundle(**cfg)

    def test_expiry_future_clock_and_changed_plan_hold(self):
        cfg = fixture()
        for changes in ({'observed_now': EXPIRES}, {'observed_now': '2026-12-06T04:59:00Z'},
                        {'valid_until': '2026-12-08T06:00:00Z'}, {'approved_cap_microusd': 200}):
            with self.assertRaises(EvidenceHold):
                build_bundle(**{**cfg, **changes})

    def test_verifier_is_not_called_for_wrong_expected_digest_or_payload(self):
        cfg = fixture()
        raw = build_bundle(**cfg)
        with patch('systemone_trial_evidence._authenticate') as authenticate:
            for payload, expected in ((raw, '0' * 64), (raw + b' ', sha(raw + b' '))):
                result = verify_bundle(payload, expected_bundle_sha256=expected,
                                       producer_context=CONTEXT, **cfg)
                self.assertEqual(result['disposition'], 'hold')
            authenticate.assert_not_called()

    def test_exact_run_bound_authentication_does_not_grant_authority(self):
        cfg = fixture()
        raw = build_bundle(**cfg)
        verified = dict(artifact_sha256=sha(raw), producer_attestation_verified=True,
                        producer_run_verified=True, snapshot_verified=False, write_authorized=False)
        with patch('systemone_trial_evidence._authenticate', return_value=verified) as authenticate:
            result = verify_bundle(raw, expected_bundle_sha256=sha(raw), producer_context=CONTEXT, **cfg)
        authenticate.assert_called_once_with(raw, expected_digest=sha(raw), **CONTEXT)
        self.assertEqual(result['disposition'], 'producer_authenticated_for_review')
        self.assertTrue(result['producer_attestation_verified'])
        for key in ('provider_evidence_verified', 'owner_approval_verified', 'inference_authorized',
                    'write_authorized', 'admission_authorized', 'reservation_released'):
            self.assertFalse(result[key])
        self.assertNotIn('evidence_artifacts', result)

    def test_non_run_bound_or_wrong_producer_or_failure_holds(self):
        cfg = fixture()
        raw = build_bundle(**cfg)
        for context in ({**CONTEXT, 'expected_run_attempt': None},
                        {**CONTEXT, 'producer_repository': 'other/repo'}):
            with patch('systemone_trial_evidence._authenticate') as authenticate:
                result = verify_bundle(raw, expected_bundle_sha256=sha(raw), producer_context=context, **cfg)
                self.assertEqual(result['disposition'], 'hold')
                authenticate.assert_not_called()
        for value in ({'artifact_sha256': sha(raw), 'producer_attestation_verified': True,
                       'producer_run_verified': False}, {'artifact_sha256': '0' * 64,
                       'producer_attestation_verified': True, 'producer_run_verified': True}):
            with patch('systemone_trial_evidence._authenticate', return_value=value):
                result = verify_bundle(raw, expected_bundle_sha256=sha(raw), producer_context=CONTEXT, **cfg)
                self.assertEqual(result['disposition'], 'hold')
        with patch('systemone_trial_evidence._authenticate', side_effect=ValueError('raw private error')):
            result = verify_bundle(raw, expected_bundle_sha256=sha(raw), producer_context=CONTEXT, **cfg)
            self.assertEqual(result['disposition'], 'hold')
            self.assertNotIn('raw private error', json.dumps(result))


if __name__ == '__main__':
    unittest.main()
