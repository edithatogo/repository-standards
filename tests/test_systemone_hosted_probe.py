import hashlib
import json
import unittest

from systemone_hosted_probe import (DIRECT_ENDPOINT, ProbeError, inspect_observation,
                                    plan_probe, probe_request)

NOW = '2026-12-06T05:00:00Z'


def evidence(model='d1.3-ultra'):
    return {'provider': 'liquid_direct', 'endpoint': DIRECT_ENDPOINT, 'model': model,
            'provider_version': 'synthetic-release-1', 'observed_at': '2026-12-06T04:00:00Z',
            'valid_until': '2026-12-07T04:00:00Z', 'input_price_microusd_per_million': 42000,
            'output_price_microusd_per_million': 0, 'max_billable_input_tokens': 4096,
            'receipt_digests': {k: 'a' * 64 for k in ('contract', 'identity', 'price', 'retention',
                                'rights', 'entitlement', 'provider_cap', 'egress', 'spend')}}


def response(model='d1.3-ultra', tokens=512):
    return json.dumps({'model': model, 'answers': {
        'dependency_change': {'type': 'noul', 'noul': 0.02},
        'change_class': {'type': 'choice', 'choice': 'documentation',
                         'probabilities': {'documentation': 0.96, 'dependency': 0.02, 'unknown': 0.02}},
        'impact': {'type': 'score', 'score': 0.2, 'legend': {'0': 'Local wording only',
                   '1': 'Local behaviour change', '2': 'Cross-repository behaviour change'},
                   'probabilities': {'0': 0.8, '1': 0.2, '2': 0}}},
        'usage': {'input_tokens': tokens, 'output_tokens': 0}}).encode()


def observation(raw=None, status='response', model='d1.3-ultra'):
    item = {'provider': 'liquid_direct', 'endpoint': DIRECT_ENDPOINT, 'model': model,
            'request_sha256': hashlib.sha256(probe_request(model)).hexdigest(), 'status': status}
    if status == 'response':
        item['response'] = response(model) if raw is None else raw
    return item


class HostedProbeTests(unittest.TestCase):
    def test_probe_is_fixed_batched_and_model_specific(self):
        request = json.loads(probe_request())
        self.assertEqual(request['model'], 'd1.3-ultra')
        self.assertEqual(set(request['questions']), {'dependency_change', 'change_class', 'impact'})
        self.assertEqual({q['type'] for q in request['questions'].values()}, {'noul', 'choice', 'score'})
        prior = json.loads(probe_request('d1.2'))
        self.assertEqual(prior.pop('model'), 'd1.2')
        request.pop('model')
        self.assertEqual(prior, request)
        for model in ('d1:3b', 'liquid/d1.3-ultra', 'd1-latest'):
            with self.assertRaises(ProbeError):
                probe_request(model)

    def test_default_and_complete_evidence_never_grant_inference(self):
        default = plan_probe(now=NOW)
        self.assertEqual(default['disposition'], 'hold_missing_evidence')
        self.assertEqual(default['approved_cap_microusd'], 0)
        self.assertFalse(default['inference_authorized'])
        complete = plan_probe(evidence=evidence(), approved_cap_microusd=1000, now=NOW)
        self.assertEqual(complete['disposition'], 'consistent_for_independent_review')
        self.assertEqual(complete['candidate_reserved_microusd'], 173)
        self.assertEqual(complete['max_candidate_requests'], 1)
        self.assertFalse(complete['evidence_authenticated'])
        self.assertFalse(complete['inference_authorized'])
        self.assertFalse(complete['write_authorized'])

    def test_cost_ceiling_and_zero_default_fail_closed(self):
        for cap in (0, 172):
            result = plan_probe(evidence=evidence(), approved_cap_microusd=cap, now=NOW)
            self.assertEqual(result['disposition'], 'hold_budget')
            self.assertEqual(result['max_candidate_requests'], 0)
        self.assertEqual(plan_probe(evidence=evidence(), approved_cap_microusd=173,
                                    now=NOW)['disposition'], 'consistent_for_independent_review')

    def test_missing_price_or_receipt_cannot_be_inferred_from_gateway(self):
        for key in ('price', 'retention', 'provider_cap', 'identity'):
            e = evidence()
            e['receipt_digests'][key] = None
            result = plan_probe(evidence=e, approved_cap_microusd=1000, now=NOW)
            self.assertEqual(result['disposition'], 'hold_missing_evidence')
            self.assertIn(key, result['missing'])
        e = evidence()
        e['input_price_microusd_per_million'] = None
        self.assertEqual(plan_probe(evidence=e, approved_cap_microusd=1000,
                                    now=NOW)['disposition'], 'hold_missing_evidence')

    def test_wrong_endpoint_model_freshness_and_invalid_prices_hold(self):
        for key, value in (('endpoint', 'https://example.invalid/'), ('model', 'd1.2'),
                           ('valid_until', '2026-12-06T04:30:00Z'),
                           ('observed_at', '2026-12-06T06:00:00Z'),
                           ('input_price_microusd_per_million', -1),
                           ('output_price_microusd_per_million', 1),
                           ('max_billable_input_tokens', True)):
            with self.subTest(key=key):
                e = {**evidence(), key: value}
                result = plan_probe(evidence=e, approved_cap_microusd=1000, now=NOW)
                self.assertTrue(result['disposition'].startswith('hold_'))
                self.assertEqual(result['max_candidate_requests'], 0)

    def test_observation_binds_exact_request_and_excludes_raw_content(self):
        result = inspect_observation(observation(), evidence=evidence(),
                                     approved_cap_microusd=1000, now=NOW)
        self.assertEqual(result['status'], 'valid_contract_observation')
        self.assertEqual(result['reported_input_tokens'], 512)
        self.assertEqual(result['estimated_microusd'], 22)
        self.assertIsNone(result['actual_billed_microusd'])
        self.assertFalse(result['provider_identity_verified'])
        self.assertFalse(result['admission_authorized'])
        self.assertNotIn('response', result)
        self.assertNotIn('answers', result)
        for mutation in ({'request_sha256': '0' * 64}, {'endpoint': 'https://example.invalid/'},
                         {'model': 'd1.2'}):
            self.assertEqual(inspect_observation({**observation(), **mutation}, now=NOW)['status'], 'invalid')

    def test_valid_shape_without_evidence_does_not_establish_price_or_cap(self):
        result = inspect_observation(observation(), now=NOW)
        self.assertEqual(result['status'], 'valid_contract_observation')
        self.assertIsNone(result['estimated_microusd'])
        self.assertFalse(result['inference_authorized'])
        self.assertEqual(result['qualification_disposition'], 'hold_missing_evidence')

    def test_refusals_and_unknown_cost_retained_without_fallback(self):
        for status in ('refused', 'unavailable', 'invalid'):
            result = inspect_observation(observation(status=status), now=NOW)
            self.assertEqual(result['status'], status)
            self.assertIsNone(result['reported_input_tokens'])
            self.assertIsNone(result['actual_billed_microusd'])
            self.assertFalse(result['retry_authorized'])
        self.assertEqual(inspect_observation(None, now=NOW)['status'], 'missing')
        self.assertEqual(inspect_observation(observation(response('d1.2')), now=NOW)['status'], 'invalid')
        self.assertEqual(inspect_observation(observation(b'{"error":"raw error"}'), now=NOW)['status'], 'invalid')

    def test_observation_over_declared_provider_cap_is_not_qualified(self):
        result = inspect_observation(observation(response(tokens=4097)), evidence=evidence(),
                                     approved_cap_microusd=1000, now=NOW)
        self.assertEqual(result['status'], 'hold_usage_over_cap')
        self.assertEqual(result['reported_input_tokens'], 4097)
        self.assertIsNone(result['actual_billed_microusd'])
        self.assertFalse(result['admission_authorized'])


if __name__ == '__main__':
    unittest.main()
