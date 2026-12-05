import contextlib
import io
import json
import unittest
from unittest.mock import patch
from http.client import IncompleteRead

from free_inference import ROUTERS, BASE_URLS, Unavailable
from free_inference_canary import (run_canary, request_payload, post_canary, MAX_RESPONSE,
                                   PROMPT, NoRedirect, allowed_context, main)

MODEL = 'org/qualified:free'


def catalogue(provider, *, price='0', candidate=True):
    row = {'id': ROUTERS[provider], 'pricing': {'prompt': '0', 'completion': price}}
    if not candidate:
        return json.dumps({'data': [row]}).encode()
    return json.dumps({'data': [row, {'id': MODEL, 'pricing': {'prompt': '0', 'completion': '0'},
        'context_length': 8192, 'architecture': {'input_modalities': ['text'], 'output_modalities': ['text']}}]}).encode()


def response(**changes):
    return {'model': MODEL, 'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '42'}}],
            'usage': {'cost': 0, 'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 13}} | changes


class CanaryTests(unittest.TestCase):
    def test_openrouter_zero_price_request_is_fixed(self):
        payload = request_payload('openrouter')
        self.assertEqual(payload['model'], 'openrouter/free')
        self.assertEqual(payload['messages'], [{'role': 'user', 'content': PROMPT}])
        self.assertEqual(payload['provider']['max_price'], dict(prompt=0, completion=0, request=0, image=0))
        self.assertFalse(payload['provider']['allow_fallbacks'])
        self.assertTrue(payload['provider']['require_parameters'])
        self.assertFalse(payload['stream'])
        self.assertNotIn('tools', payload)
        self.assertNotIn('provider', request_payload('kilo'))

    def test_disabled_credentials_and_repriced_catalogue_make_no_request(self):
        for provider, enabled, key, unfunded, price, candidate in (
            ('kilo', False, None, False, '0', True), ('kilo', True, 'unexpected-key', False, '0', True),
            ('openrouter', True, 'synthetic-key', False, '0', True), ('openrouter', True, None, True, '0', True),
            ('openrouter', True, 'bad\nkey', True, '0', True), ('kilo', True, None, False, '1', True),
            ('kilo', True, None, False, '0', False)):
            with self.subTest(provider=provider, enabled=enabled, price=price, candidate=candidate):
                sent = []
                result = run_canary(provider, enabled=enabled, key=key, unfunded=unfunded,
                    fetch=lambda p: catalogue(p, price=price, candidate=candidate), send=lambda *x: sent.append(x))
                self.assertFalse(result['request_attempted'])
                self.assertFalse(sent)
                self.assertFalse(result['inference_authorized'])

    def test_only_one_request_and_independent_answer_validation(self):
        for provider, key, unfunded in [('kilo', None, False), ('openrouter', 'synthetic-key', True)]:
            with self.subTest(provider=provider):
                sent = []
                def send(p, k):
                    sent.append((p, k))
                    return json.dumps(response()).encode()
                result = run_canary(provider, enabled=True, key=key, unfunded=unfunded, fetch=catalogue, send=send)
                self.assertEqual(sent, [(provider, key)])
                self.assertEqual(result['outcome'], 'validated_synthetic')
                self.assertEqual(result['resolved_model'], MODEL)
                self.assertTrue(result['zero_cost_observed'])
                self.assertFalse(result['inference_authorized'])
                self.assertNotIn('synthetic-key', repr(result))

    def test_unknown_cost_model_tools_and_answer_hold(self):
        for changes in (
            {'model': 'org/paid'}, {'model': 'kilo-auto/free'}, {'usage': {'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 13}},
            {'usage': {'cost': 0.01, 'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 13}},
            {'usage': {'cost': 0, 'is_byok': True, 'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 13}},
            {'usage': {'cost': 0, 'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 99}},
            {'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '43'}}]},
            {'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '42', 'tool_calls': [{}]}}]},
            {'choices': [{'finish_reason': 'length', 'message': {'role': 'assistant', 'content': '42'}}]}):
            with self.subTest(changes=changes):
                result = run_canary('kilo', enabled=True, fetch=catalogue,
                                    send=lambda *_: json.dumps(response(**changes)).encode())
                self.assertTrue(result['outcome'].startswith('held_'))
                self.assertTrue(result['request_attempted'])
                self.assertFalse(result['inference_authorized'])

    def test_ambiguous_response_no_retry_or_raw_response(self):
        sent = []
        def fail(*args):
            sent.append(args)
            raise Unavailable('private raw error')
        result = run_canary('kilo', enabled=True, fetch=catalogue, send=fail)
        self.assertEqual(result['outcome'], 'held_transport_unavailable')
        self.assertEqual(len(sent), 1)
        self.assertNotIn('private raw error', repr(result))
        for raw in (b'{"model":"x","model":"y"}', b'not-json', b' ' * (MAX_RESPONSE+1)):
            result = run_canary('kilo', enabled=True, fetch=catalogue, send=lambda *_: raw)
            self.assertEqual(result['outcome'], 'held_response_invalid')

    def test_native_transport_separates_credentials_and_rejects_redirect(self):
        class Response(io.BytesIO):
            status = 200
        class Opener:
            def __init__(self): self.requests = []
            def open(self, req, timeout):
                self.requests.append(req)
                self.timeout = timeout
                return Response(b'{}')
        for provider, key in [('kilo', None), ('openrouter', 'synthetic-key')]:
            opener = Opener()
            self.assertEqual(post_canary(provider, key, opener=opener), b'{}')
            req = opener.requests[0]
            self.assertEqual(req.full_url, BASE_URLS[provider] + '/chat/completions')
            self.assertEqual(req.get_method(), 'POST')
            self.assertEqual(req.get_header('Authorization'), None if key is None else 'Bearer ' + key)
            self.assertEqual(json.loads(req.data), request_payload(provider))
        with self.assertRaises(Unavailable):
            NoRedirect().redirect_request(None, None, 302, None, {}, 'https://untrusted.invalid')

    def test_transport_failure_does_not_expose_partial_response(self):
        class Opener:
            def open(self, req, timeout):
                raise IncompleteRead(b'private partial response')
        with self.assertRaises(Unavailable) as caught:
            post_canary('kilo', None, opener=Opener())
        self.assertNotIn('private partial response', str(caught.exception))

    def test_transport_body_budget_and_context_gate(self):
        class Response(io.BytesIO):
            status = 200
        class Opener:
            def open(self, req, timeout): return Response(b'x' * (MAX_RESPONSE+1))
        with self.assertRaises(Unavailable): post_canary('kilo', None, opener=Opener())
        env = {'GITHUB_REPOSITORY': 'edithatogo/repository-standards', 'GITHUB_REPOSITORY_ID': '1318044577',
               'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_RUN_ATTEMPT': '1',
               'MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED': 'true'}
        self.assertTrue(allowed_context(env))
        for field in env:
            self.assertFalse(allowed_context(dict(env, **{field: 'wrong'})))

    def test_outer_deadline_emits_hold_without_claiming_no_request(self):
        with patch('free_inference_canary.run_canary', side_effect=Unavailable('private response')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--provider', 'kilo']), 2)
        receipt = json.loads(output.getvalue())
        self.assertEqual(receipt['outcome'], 'held_deadline_unknown_request_state')
        self.assertIsNone(receipt['request_attempted'])
        self.assertFalse(receipt['inference_authorized'])
        self.assertNotIn('private response', output.getvalue())

    def test_workflow_is_manual_read_only_and_separates_credentials(self):
        from pathlib import Path
        import yaml
        path = Path(__file__).resolve().parents[1] / '.github/workflows/free-inference-canary.yml'
        flow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(flow['on']), {'workflow_dispatch'})
        self.assertEqual(flow['permissions'], {'contents': 'read'})
        job = flow['jobs']['synthetic']
        self.assertIn("github.ref == 'refs/heads/main'", job['if'])
        self.assertIn("vars.MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED == 'true'", job['if'])
        self.assertIn('github.run_attempt == 1', job['if'])
        self.assertNotIn('permissions', job)
        self.assertEqual(job['steps'][0]['with'], {'ref': '${{ github.sha }}', 'persist-credentials': 'false'})
        _, _, kilo, router, upload = job['steps']
        self.assertEqual(kilo['if'], "inputs.provider == 'kilo'")
        self.assertEqual(router['if'], "inputs.provider == 'openrouter'")
        self.assertEqual(kilo['env']['OPENROUTER_API_KEY'], '')
        self.assertNotIn('secrets.', str(kilo))
        self.assertEqual(router['env']['OPENROUTER_API_KEY'], '${{ secrets.OPENROUTER_API_KEY }}')
        for step in (kilo, router):
            self.assertNotIn('${{', step['run'])
            self.assertIn('timeout --kill-after=5s 60s', step['run'])
        self.assertEqual(upload['with']['path'], '${{ runner.temp }}/free-inference-canary.json')
