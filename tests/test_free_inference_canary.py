import contextlib
import io
import json
import unittest
from unittest.mock import patch
from http.client import HTTPException, IncompleteRead
from urllib.error import HTTPError, URLError

from free_inference import ROUTERS, BASE_URLS, Unavailable
from free_inference_canary import (run_canary, request_payload, post_canary, MAX_RESPONSE,
                                   PROMPT, NoRedirect, allowed_context, main)

MODEL = 'org/qualified:free'
INSTANT_MODEL = 'nvidia/nemotron-3.5-super-vl:free'


def catalogue(provider, *, price='0', candidate=True):
    row = {'id': ROUTERS[provider], 'pricing': {'prompt': '0', 'completion': price}}
    if not candidate:
        return json.dumps({'data': [row]}).encode()
    return json.dumps({'data': [row, {'id': MODEL, 'pricing': {'prompt': '0', 'completion': '0'},
        'context_length': 8192, 'architecture': {'input_modalities': ['text'], 'output_modalities': ['text']}}]}).encode()


def response(**changes):
    return {'model': MODEL, 'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '42'}}],
            'usage': {'cost': 0, 'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 13}} | changes


def instant_catalogue(provider, *, changes=None):
    value = json.loads(catalogue(provider))
    value['data'].append({**value['data'][1], 'id': INSTANT_MODEL,
        'supported_parameters': ['max_tokens', 'reasoning'],
        'opencode': {'variants': {'instant': {'reasoning': {'enabled': False, 'effort': 'none'}}}},
        **(changes or {})})
    return json.dumps(value).encode()


class CanaryTests(unittest.TestCase):
    def test_key_preflight_reports_only_allowlisted_booleans(self):
        from free_inference_canary import key_preflight
        data = {'is_free_tier': True, 'is_management_key': False,
                'usage': 0, 'byok_usage': 0,
                'free_model_daily_requests': {'used': 1, 'limit': 50, 'remaining': 49},
                'label': 'private-key-label', 'organization_id': 'private-account'}
        result = key_preflight('synthetic-key', fetch=lambda _: json.dumps({'data': data}).encode())
        self.assertTrue(result['eligible'])
        self.assertTrue(all(type(value) is bool for value in result.values()))
        self.assertNotIn('private', repr(result))
        for field, value in (('is_free_tier', False), ('is_management_key', True),
                             ('usage', 1), ('byok_usage', 1),
                             ('free_model_daily_requests', {'used': 50, 'limit': 50, 'remaining': 0})):
            with self.subTest(field=field):
                result = key_preflight('synthetic-key', fetch=lambda _: json.dumps(
                    {'data': {**data, field: value}}).encode())
                self.assertFalse(result['eligible'])
        for raw in (b'{}', b'{"data":{"is_free_tier":true,"is_free_tier":true}}', b'not-json'):
            self.assertFalse(key_preflight('synthetic-key', fetch=lambda _: raw)['eligible'])

    def test_key_metadata_transport_is_one_fixed_get(self):
        from free_inference_canary import get_key_metadata
        class Response(io.BytesIO):
            status = 200
        class Opener:
            def __init__(self): self.requests = []
            def open(self, request, timeout):
                self.requests.append(request)
                return Response(b'{}')
        opener = Opener()
        self.assertEqual(get_key_metadata('synthetic-key', opener=opener), b'{}')
        self.assertEqual(len(opener.requests), 1)
        request = opener.requests[0]
        self.assertEqual(request.full_url, 'https://openrouter.ai/api/v1/key')
        self.assertEqual(request.get_method(), 'GET')
        self.assertIsNone(request.data)
        self.assertEqual(request.get_header('Authorization'), 'Bearer synthetic-key')

    def test_conflict_canary_runs_deterministic_controls_then_one_proposal(self):
        sent = []
        def send(provider, key, *, scenario):
            sent.append((provider, scenario))
            result = response(usage={'cost': 0, 'prompt_tokens': 94,
                                     'completion_tokens': 64, 'total_tokens': 158})
            result['choices'][0]['message']['content'] = '{"value":["core","metrics","audit"]}'
            return json.dumps(result).encode()
        result = run_canary('kilo', enabled=True, fetch=catalogue, send=send, scenario='conflict')
        self.assertEqual(sent, [('kilo', 'conflict')])
        self.assertEqual(result['outcome'], 'validated_synthetic_conflict')
        self.assertTrue(result['candidate_binding_validated'])
        self.assertTrue(result['independent_oracle_passed'])
        self.assertEqual(result['response_finish_reason'], 'stop')
        self.assertEqual(result['answer_validation'], 'validated')
        self.assertEqual(result['residual_reason'], 'json_array_conflict')
        self.assertEqual(result['deterministic_controls'], {
            'native': 'verified_native', 'structural': 'verified_structural',
            'protected': 'protected_path', 'malformed': 'duplicate_json_key'})
        self.assertFalse(result['inference_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['merge_authorized'])

    def test_conflict_candidate_must_pass_independent_content_oracle(self):
        for content, validation in (
                ('{"value":["core","metrics"]}', 'conflict_oracle'),
                ('{"value":1,"value":2}', 'conflict_json'),
                ('```json\n{"value":["core","metrics","audit"]}\n```', 'conflict_json')):
            with self.subTest(content=content):
                result = response()
                result['choices'][0]['message']['content'] = content
                receipt = run_canary('kilo', enabled=True, fetch=catalogue,
                    send=lambda *args, **kwargs: json.dumps(result).encode(), scenario='conflict')
                self.assertTrue(receipt['outcome'].startswith('held_'))
                self.assertFalse(receipt['answer_validated'])
                self.assertFalse(receipt['independent_oracle_passed'])
                self.assertEqual(receipt['response_finish_reason'], 'stop')
                self.assertEqual(receipt['answer_validation'], validation)

    def test_unfinished_or_malformed_finish_reason_holds_before_candidate_oracle(self):
        from free_inference_canary import conflict_fixture
        fixture = conflict_fixture()
        for finish, diagnostic in (
                ('length', 'length'), ('private-finish-marker', 'other'),
                (None, 'invalid'), (True, 'invalid'), (64, 'invalid'),
                (['private-finish-marker'], 'invalid'),
                ({'private-finish-marker': 'stop'}, 'invalid')):
            with self.subTest(diagnostic=diagnostic):
                value = response(usage={'cost': 0, 'prompt_tokens': 94,
                                        'completion_tokens': 64, 'total_tokens': 158})
                value['choices'][0]['finish_reason'] = finish
                value['choices'][0]['message']['content'] = '{"value":["core","metrics","audit"]}'
                calls = []
                def send(*args, **kwargs):
                    calls.append((args, kwargs))
                    return json.dumps(value).encode()
                with patch('free_inference_canary.conflict_fixture', return_value=fixture), \
                        patch('decision_conflict_cohort._oracle') as oracle:
                    receipt = run_canary('kilo', enabled=True, fetch=catalogue,
                                         send=send, scenario='conflict')
                oracle.assert_not_called()
                self.assertEqual(len(calls), 1)
                self.assertEqual(receipt['outcome'], 'held_answer_invalid')
                self.assertEqual(receipt['response_finish_reason'], diagnostic)
                self.assertEqual(receipt['answer_validation'], 'finish_not_stop')
                self.assertTrue(receipt['request_attempted'])
                self.assertTrue(receipt['zero_cost_observed'])
                self.assertFalse(receipt['candidate_binding_validated'])
                self.assertFalse(receipt['independent_oracle_passed'])
                self.assertFalse(receipt['inference_authorized'])
                self.assertFalse(receipt['write_authorized'])
                self.assertFalse(receipt['merge_authorized'])
                self.assertNotIn('private-', json.dumps(receipt))

    def test_invalid_answer_envelope_emits_only_fixed_reason_before_candidate_oracle(self):
        from free_inference_canary import conflict_fixture
        fixture = conflict_fixture()
        valid_message = {'role': 'assistant', 'content': 'private-content-marker'}
        cases = [(choices, 'invalid_choices', 'unavailable') for choices in
                 (None, {}, [], [None], [{}, {}])]
        cases += [([{'message': valid_message}], 'finish_not_stop', 'unavailable')]
        cases += [([{'finish_reason': 'stop', 'message': message}], reason, 'stop')
                  for message, reason in (
                      (None, 'invalid_message'),
                      ({**valid_message, 'role': 'private-role-marker'}, 'invalid_role'),
                      ({**valid_message, 'tool_calls': ['private-tool-marker']}, 'tool_call_present'),
                      ({**valid_message, 'function_call': {'name': 'private-function-marker'}},
                       'tool_call_present'),
                      ({**valid_message, 'content': ['private-content-marker']}, 'invalid_content'))]
        for choices, reason, finish in cases:
            with self.subTest(reason=reason, finish=finish):
                calls = []
                def send(*args, **kwargs):
                    calls.append((args, kwargs))
                    return json.dumps(response(choices=choices)).encode()
                with patch('free_inference_canary.conflict_fixture', return_value=fixture), \
                        patch('decision_conflict_cohort._oracle') as oracle:
                    receipt = run_canary('kilo', enabled=True, fetch=catalogue,
                                         send=send, scenario='conflict')
                oracle.assert_not_called()
                self.assertEqual(len(calls), 1)
                self.assertEqual(receipt['outcome'], 'held_answer_invalid')
                self.assertEqual(receipt['answer_validation'], reason)
                self.assertEqual(receipt['response_finish_reason'], finish)
                self.assertTrue(receipt['request_attempted'])
                self.assertFalse(receipt['candidate_binding_validated'])
                self.assertFalse(receipt['independent_oracle_passed'])
                self.assertFalse(receipt['inference_authorized'])
                self.assertFalse(receipt['write_authorized'])
                self.assertFalse(receipt['merge_authorized'])
                self.assertNotIn('private-', json.dumps(receipt))

    def test_conflict_deterministic_failure_never_fetches_or_infers(self):
        for scenario in ('conflict', 'kilo-nemotron-instant'):
            with self.subTest(scenario=scenario), \
                    patch('free_inference_canary.conflict_fixture', side_effect=ValueError('fixture drift')), \
                    patch('free_inference_canary.fetch_catalogue') as fetch:
                sent = []
                result = run_canary('kilo', enabled=True, fetch=fetch,
                                    send=lambda *args, **kwargs: sent.append(args), scenario=scenario)
            self.assertEqual(result['outcome'], 'held_deterministic_fixture')
            self.assertFalse(result['request_attempted'])
            fetch.assert_not_called()
            self.assertFalse(sent)

    def test_kilo_instant_uses_one_fixed_request_then_the_existing_conflict_oracle(self):
        requests = []
        value = response(model=INSTANT_MODEL,
                         usage={'cost': 0, 'prompt_tokens': 94, 'completion_tokens': 64,
                                'total_tokens': 158})
        value['choices'][0]['message']['content'] = '{"value":["core","metrics","audit"]}'
        class Response(io.BytesIO):
            status = 200
        class Opener:
            def open(self, request, timeout):
                requests.append((request, timeout))
                return Response(json.dumps(value).encode())
        receipt = run_canary('kilo', enabled=True, fetch=instant_catalogue,
            send=lambda provider, key, *, scenario: post_canary(
                provider, key, opener=Opener(), scenario=scenario), scenario='kilo-nemotron-instant')
        self.assertEqual(receipt['outcome'], 'validated_synthetic_conflict')
        self.assertEqual(receipt['scope'], 'fixed_synthetic_conflict_only')
        self.assertEqual(receipt['requested_model'], INSTANT_MODEL)
        self.assertEqual(receipt['resolved_model'], INSTANT_MODEL)
        self.assertTrue(receipt['candidate_binding_validated'])
        self.assertTrue(receipt['independent_oracle_passed'])
        self.assertEqual(len(requests), 1)
        request, timeout = requests[0]
        self.assertEqual(request.full_url, BASE_URLS['kilo'] + '/chat/completions')
        self.assertEqual(request.get_method(), 'POST')
        self.assertIsNone(request.get_header('Authorization'))
        self.assertEqual(timeout, 10)
        payload = json.loads(request.data)
        self.assertEqual(payload, {
            **request_payload('kilo', 'conflict'), 'model': INSTANT_MODEL,
            'reasoning': {'enabled': False, 'effort': 'none'}})
        self.assertEqual(payload['max_tokens'], 64)
        self.assertFalse(payload['stream'])
        self.assertEqual(receipt['residual_reason'], 'json_array_conflict')
        self.assertFalse(receipt['inference_authorized'])
        self.assertFalse(receipt['write_authorized'])
        self.assertFalse(receipt['merge_authorized'])

    def test_kilo_instant_requires_current_zero_price_and_exact_instant_capability(self):
        changes = (
            {'id': 'org/other:free'}, {'pricing': {'prompt': '1', 'completion': '0'}},
            {'supported_parameters': None}, {'supported_parameters': ['max_tokens']},
            {'supported_parameters': ['reasoning']},
            {'supported_parameters': ['max_tokens', 'reasoning', {}]},
            {'opencode': None}, {'opencode': {}}, {'opencode': {'variants': []}},
            {'opencode': {'variants': {'instant': None}}},
            {'opencode': {'variants': {'instant': {'reasoning': None}}}},
            {'opencode': {'variants': {'instant': {'reasoning': {'enabled': True, 'effort': 'none'}}}}},
            {'opencode': {'variants': {'instant': {'reasoning': {'enabled': 0, 'effort': 'none'}}}}},
            {'opencode': {'variants': {'instant': {'reasoning': {'enabled': 'false', 'effort': 'none'}}}}},
            {'opencode': {'variants': {'instant': {'reasoning': {'enabled': False, 'effort': 'low'}}}}},
            {'opencode': {'variants': {'instant': {'reasoning': {'enabled': False}}}}},
            {'opencode': {'variants': {'instant': {
                'reasoning': {'enabled': False, 'effort': 'none'}, 'temperature': 0}}}},
            {'opencode': {'variants': {'instant': {
                'reasoning': {'enabled': False, 'effort': 'none', 'max_tokens': 64}}}}},
        )
        for change in changes:
            with self.subTest(change=change):
                sent = []
                receipt = run_canary('kilo', enabled=True, scenario='kilo-nemotron-instant',
                    fetch=lambda provider: instant_catalogue(provider, changes=change),
                    send=lambda *args, **kwargs: sent.append(args))
                self.assertEqual(receipt['outcome'], 'held_catalogue_ineligible')
                self.assertEqual(receipt['requested_model'], INSTANT_MODEL)
                self.assertFalse(receipt['request_attempted'])
                self.assertFalse(sent)
                self.assertFalse(receipt['inference_authorized'])

    def test_kilo_instant_rejects_other_free_model_before_candidate_validation(self):
        from free_inference_canary import conflict_fixture
        fixture = conflict_fixture()
        sent = []
        def send(*args, **kwargs):
            sent.append(args)
            return json.dumps(response()).encode()
        with patch('free_inference_canary.conflict_fixture', return_value=fixture), \
                patch('decision_conflict_cohort._oracle') as oracle:
            receipt = run_canary('kilo', enabled=True, fetch=instant_catalogue,
                                 send=send, scenario='kilo-nemotron-instant')
        self.assertEqual(receipt['outcome'], 'held_resolved_model_unknown')
        self.assertEqual(len(sent), 1)
        oracle.assert_not_called()
        self.assertFalse(receipt['candidate_binding_validated'])
        self.assertFalse(receipt['independent_oracle_passed'])
        self.assertFalse(receipt['inference_authorized'])
        self.assertFalse(receipt['write_authorized'])
        self.assertFalse(receipt['merge_authorized'])

    def test_kilo_instant_retains_cost_token_finish_and_content_refusals(self):
        from free_inference_canary import conflict_fixture
        from decision_conflict_cohort import _oracle
        fixture = conflict_fixture()
        good_content = '{"value":["core","metrics","audit"]}'
        cases = (
            (1, 64, 'stop', good_content, 'held_nonzero_or_unknown_cost', 0),
            (0, 65, 'stop', good_content, 'held_token_accounting', 0),
            (0, 64, 'length', good_content, 'held_answer_invalid', 0),
            (0, 64, 'stop', '{"value":1,"value":2}', 'held_response_invalid', 0),
            (0, 64, 'stop', '{"value":["core","metrics"]}', 'held_candidate_oracle', 1),
        )
        for cost, tokens, finish, content, outcome, oracle_calls in cases:
            with self.subTest(outcome=outcome):
                value = response(model=INSTANT_MODEL,
                    usage={'cost': cost, 'prompt_tokens': 94, 'completion_tokens': tokens,
                           'total_tokens': 94 + tokens})
                value['choices'][0]['finish_reason'] = finish
                value['choices'][0]['message']['content'] = content
                sent = []
                def send(*args, **kwargs):
                    sent.append(args)
                    return json.dumps(value).encode()
                with patch('free_inference_canary.conflict_fixture', return_value=fixture), \
                        patch('decision_conflict_cohort._oracle', wraps=_oracle) as oracle:
                    receipt = run_canary('kilo', enabled=True, fetch=instant_catalogue,
                                         send=send, scenario='kilo-nemotron-instant')
                self.assertEqual(receipt['outcome'], outcome)
                self.assertEqual(len(sent), 1)
                self.assertEqual(oracle.call_count, oracle_calls)
                self.assertTrue(receipt['request_attempted'])
                self.assertFalse(receipt['answer_validated'])
                self.assertFalse(receipt['independent_oracle_passed'])
                self.assertFalse(receipt['inference_authorized'])
                self.assertFalse(receipt['write_authorized'])
                self.assertFalse(receipt['merge_authorized'])

    def test_kilo_instant_keeps_router_defaults_and_rejects_wrong_provider_before_metadata(self):
        for provider in ('kilo', 'openrouter'):
            for scenario in ('arithmetic', 'conflict'):
                payload = request_payload(provider, scenario)
                self.assertEqual(payload['model'], ROUTERS[provider])
                self.assertNotIn('reasoning', payload)
        with self.assertRaises(Unavailable):
            request_payload('openrouter', 'kilo-nemotron-instant')
        env = {'GITHUB_REPOSITORY': 'edithatogo/repository-standards', 'GITHUB_REPOSITORY_ID': '1318044577',
               'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
               'GITHUB_RUN_ATTEMPT': '1', 'MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED': 'true',
               'OPENROUTER_API_KEY': 'synthetic-key'}
        real_run = run_canary
        with patch.dict('os.environ', env, clear=True), \
                patch('free_inference_canary.key_preflight') as metadata, \
                patch('free_inference_canary.fetch_catalogue') as fetch, \
                patch('free_inference_canary.post_canary') as send, \
                patch('free_inference_canary.run_canary', side_effect=lambda *args, **kwargs:
                      real_run(*args, **kwargs, fetch=fetch, send=send)), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--provider', 'openrouter', '--scenario', 'kilo-nemotron-instant']), 2)
        metadata.assert_not_called()
        fetch.assert_not_called()
        send.assert_not_called()
        self.assertFalse(json.loads(output.getvalue())['request_attempted'])

    def test_preflight_mode_never_calls_inference_or_attests_account_settings(self):
        env = {'GITHUB_REPOSITORY': 'edithatogo/repository-standards', 'GITHUB_REPOSITORY_ID': '1318044577',
               'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
               'GITHUB_RUN_ATTEMPT': '1', 'MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED': 'true',
               'OPENROUTER_API_KEY': 'synthetic-key'}
        with patch.dict('os.environ', env, clear=True), \
                patch('free_inference_canary.key_preflight', return_value={'eligible': True}) as metadata, \
                patch('free_inference_canary.run_canary') as infer, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--provider', 'openrouter', '--scenario', 'preflight']), 0)
        metadata.assert_called_once_with('synthetic-key')
        infer.assert_not_called()
        result = json.loads(output.getvalue())
        self.assertEqual(result['scope'], 'credential_metadata_only')
        self.assertFalse(result['request_attempted'])
        self.assertFalse(result['inference_authorized'])
        self.assertNotIn('synthetic-key', output.getvalue())
        for confirmed, eligible in ((False, True), (True, False), (True, True)):
            with self.subTest(confirmed=confirmed, eligible=eligible), \
                    patch.dict('os.environ', {**env, 'MAINTENANCE_OPENROUTER_UNFUNDED_CONFIRMED':
                                             'true' if confirmed else 'false'}, clear=True), \
                    patch('free_inference_canary.key_preflight', return_value={'eligible': eligible}), \
                    patch('free_inference_canary.run_canary', return_value={'outcome': 'held_fixture'}) as run, \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['--provider', 'openrouter', '--scenario', 'conflict']), 2)
                self.assertIs(run.call_args.kwargs['unfunded'], confirmed and eligible)

    def test_disabled_context_does_not_read_key_metadata(self):
        with patch.dict('os.environ', {}, clear=True), \
                patch('free_inference_canary.key_preflight') as metadata, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--provider', 'openrouter', '--scenario', 'preflight']), 2)
        metadata.assert_not_called()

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
        self.assertEqual(result['transport_reason'], 'unavailable')
        self.assertIsNone(result['transport_http_status'])
        self.assertEqual(len(sent), 1)
        self.assertNotIn('private raw error', repr(result))
        for raw in (b'{"model":"x","model":"y"}', b'not-json', b' ' * (MAX_RESPONSE+1)):
            result = run_canary('kilo', enabled=True, fetch=catalogue, send=lambda *_: raw)
            self.assertEqual(result['outcome'], 'held_response_invalid')

    def test_transport_failure_receipt_contains_only_finite_diagnostics(self):
        cases = (
            (TimeoutError('private-exception-marker'), 'timeout'),
            (URLError(TimeoutError('private-exception-marker')), 'timeout'),
            (URLError('private-url-marker'), 'url_error'),
            (IncompleteRead(b'private-partial-body-marker'), 'incomplete_response'),
            (HTTPException('private-protocol-marker'), 'http_protocol_error'),
            (OSError('private-os-marker'), 'connection_error'),
            (ValueError('private-value-marker'), 'invalid_response'),
            (Unavailable('private-unavailable-marker'), 'unavailable'),
        )
        for error, reason in cases:
            with self.subTest(reason=reason):
                calls = []
                class Opener:
                    def open(self, request, timeout):
                        calls.append(timeout)
                        raise error
                result = run_canary('kilo', enabled=True, fetch=catalogue,
                    send=lambda provider, key: post_canary(provider, key, opener=Opener()))
                self.assertEqual(result['outcome'], 'held_transport_unavailable')
                self.assertEqual(result['transport_reason'], reason)
                self.assertIsNone(result['transport_http_status'])
                self.assertEqual(calls, [10])
                self.assertTrue(result['request_attempted'])
                self.assertFalse(result['inference_authorized'])
                self.assertFalse(result['write_authorized'])
                self.assertFalse(result['merge_authorized'])
                self.assertNotIn('private-', json.dumps(result))

    def test_http_failure_redacts_url_headers_key_body_and_message(self):
        for status, expected in ((401, 401), (403, 403), (429, 429), (500, 500),
                                 (True, None), (700, None), ('private-status-marker', None)):
            with self.subTest(status=status):
                body = io.BytesIO(b'private-body-marker')
                error = HTTPError('https://private-url.invalid/?key=synthetic-key', status,
                                  'private-message-marker',
                                  {'Authorization': 'Bearer synthetic-key',
                                   'Location': 'https://private-redirect.invalid',
                                   'X-Private': 'private-header-marker'}, body)
                calls = []
                class Opener:
                    def open(self, request, timeout):
                        calls.append(request)
                        raise error
                result = run_canary('openrouter', enabled=True, key='synthetic-key', unfunded=True,
                    fetch=catalogue,
                    send=lambda provider, key: post_canary(provider, key, opener=Opener()))
                self.assertEqual(result['outcome'], 'held_transport_unavailable')
                self.assertEqual(result['transport_reason'], 'http_status')
                self.assertEqual(result['transport_http_status'], expected)
                self.assertTrue(body.closed)
                self.assertEqual(len(calls), 1)
                self.assertTrue(result['request_attempted'])
                self.assertFalse(result['inference_authorized'])
                self.assertFalse(result['write_authorized'])
                self.assertFalse(result['merge_authorized'])
                serialized = json.dumps(result)
                self.assertNotIn('private-', serialized)
                self.assertNotIn('synthetic-key', serialized)
                self.assertNotIn('Authorization', serialized)

    def test_native_response_failures_and_redirect_keep_single_request_bound(self):
        for status, raw, reason in ((503, b'private-body-marker', 'http_status'),
                                    (200, b'', 'empty_response'),
                                    (200, b'x' * (MAX_RESPONSE + 1), 'response_too_large')):
            with self.subTest(status=status, reason=reason):
                calls = []
                class Response(io.BytesIO):
                    pass
                class Opener:
                    def open(self, request, timeout):
                        calls.append(timeout)
                        reply = Response(raw)
                        reply.status = status
                        return reply
                result = run_canary('kilo', enabled=True, fetch=catalogue,
                    send=lambda provider, key: post_canary(provider, key, opener=Opener()))
                self.assertEqual(result['outcome'], 'held_transport_unavailable')
                self.assertEqual(result['transport_reason'], reason)
                self.assertEqual(result['transport_http_status'], 503 if status == 503 else None)
                self.assertEqual(calls, [10])
                self.assertNotIn('private-', json.dumps(result))
        class RedirectOpener:
            def open(self, request, timeout):
                NoRedirect().redirect_request(request, None, 302, 'private-message-marker',
                                              {'Location': 'https://private.invalid'},
                                              'https://private.invalid')
        result = run_canary('kilo', enabled=True, fetch=catalogue,
            send=lambda provider, key: post_canary(provider, key, opener=RedirectOpener()))
        self.assertEqual(result['outcome'], 'held_transport_unavailable')
        self.assertEqual(result['transport_reason'], 'redirect_refused')
        self.assertEqual(result['transport_http_status'], 302)
        self.assertNotIn('private-', json.dumps(result))

    def test_invalid_body_diagnostics_do_not_publish_raw_response(self):
        for raw, reason in ((b'private-body-marker', 'malformed_json'),
                            (b'[]', 'invalid_response'),
                            (b'{"model":"x","model":"y"}', 'invalid_response'),
                            ('private-string-marker', 'invalid_response_type'),
                            (b'', 'empty_response'),
                            (b'x' * (MAX_RESPONSE + 1), 'response_too_large')):
            with self.subTest(reason=reason):
                result = run_canary('kilo', enabled=True, fetch=catalogue, send=lambda *_: raw)
                self.assertEqual(result['outcome'], 'held_response_invalid')
                self.assertEqual(result['transport_reason'], reason)
                self.assertIsNone(result['transport_http_status'])
                self.assertTrue(result['request_attempted'])
                self.assertFalse(result['inference_authorized'])
                self.assertFalse(result['write_authorized'])
                self.assertFalse(result['merge_authorized'])
                self.assertNotIn('private-', json.dumps(result))

    def test_untyped_exception_diagnostic_attributes_are_not_trusted(self):
        error = Unavailable('private-message-marker')
        error.reason = 'private-reason-marker'
        error.http_status = 'private-status-marker'
        def send(*_):
            raise error
        result = run_canary('kilo', enabled=True, fetch=catalogue, send=send)
        self.assertEqual(result['transport_reason'], 'unavailable')
        self.assertIsNone(result['transport_http_status'])
        self.assertNotIn('private-', json.dumps(result))

    def test_mutated_typed_diagnostic_is_revalidated_before_publication(self):
        from free_inference_canary import TransportUnavailable
        for reason, status, expected_reason, expected_status in (
                ('private-reason-marker', 401, 'unavailable', None),
                (['private-reason-marker'], 401, 'unavailable', None),
                ('http_status', 'private-status-marker', 'http_status', None),
                ('http_status', True, 'http_status', None),
                ('http_status', 700, 'http_status', None),
                ('timeout', 401, 'timeout', None)):
            with self.subTest(reason=reason, status=status):
                error = TransportUnavailable('http_status', 429)
                error.reason, error.http_status = reason, status
                def send(*_):
                    raise error
                result = run_canary('kilo', enabled=True, fetch=catalogue, send=send)
                self.assertEqual(result['outcome'], 'held_transport_unavailable')
                self.assertEqual(result['transport_reason'], expected_reason)
                self.assertEqual(result['transport_http_status'], expected_status)
                self.assertNotIn('private-', json.dumps(result))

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
        with self.assertRaises(Unavailable):
            post_canary('kilo', None, opener=Opener())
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
        self.assertEqual(flow['on']['workflow_dispatch']['inputs']['scenario']['options'],
                         ['arithmetic', 'conflict', 'preflight', 'kilo-nemotron-instant'])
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
            self.assertEqual(step['env']['CANARY_SCENARIO'], '${{ inputs.scenario }}')
            self.assertIn('--scenario "$CANARY_SCENARIO"', step['run'])
        self.assertEqual(upload['with']['path'], '${{ runner.temp }}/free-inference-canary.json')
