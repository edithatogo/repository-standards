"""One explicitly enabled synthetic free-router request; never an inference admission."""

import argparse
import json
import os
import re
import signal
import subprocess
from decimal import Decimal, InvalidOperation
from http.client import HTTPException, IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from free_inference import (BASE_URLS, ROUTERS, Unavailable, _free_candidates, _price_zero,
                            _reject_constant, _rows, fetch_catalogue, unique, zero)

MAX_RESPONSE = 256 * 1024
MAX_TOKENS = 64
KILO_INSTANT_SCENARIO = 'kilo-nemotron-instant'
KILO_INSTANT_MODEL = 'nvidia/nemotron-3.5-super-vl:free'
PROMPT = 'Return only the integer result of 17 + 25.'
TRANSPORT_REASONS = frozenset({
    'unavailable', 'timeout', 'url_error', 'connection_error', 'http_protocol_error',
    'incomplete_response', 'http_status', 'redirect_refused', 'empty_response',
    'response_too_large', 'invalid_response_type', 'malformed_json', 'invalid_response',
})


def transport_diagnostic(reason='unavailable', status=None):
    """Project only a finite reason and bounded status, never provider-controlled text."""
    reason = reason if isinstance(reason, str) and reason in TRANSPORT_REASONS else 'unavailable'
    status = status if (reason in ('http_status', 'redirect_refused')
                        and type(status) is int and 100 <= status <= 599) else None
    return {'transport_reason': reason, 'transport_http_status': status}


class TransportUnavailable(Unavailable):
    def __init__(self, reason='unavailable', status=None):
        diagnostic = transport_diagnostic(reason, status)
        self.reason = diagnostic['transport_reason']
        self.http_status = diagnostic['transport_http_status']
        super().__init__(self.reason)


def _conflict_source():
    from decision_conflict_cohort import FIXTURES, _inputs
    family, ancestor, head, base, rule, _proposals, expected = FIXTURES[0]
    if family != 'features':
        raise ValueError('fixture_changed')
    source = _inputs(*({'value': value} for value in (ancestor, head, base)))
    prompt = ('Resolve this fixed synthetic JSON conflict. Return only the resolved JSON object, '
              'without Markdown, commands, or explanation. Trusted requirement: ' + rule + '\n' +
              '\n'.join(role + ': ' + source[role].decode('ascii').strip()
                        for role in ('ancestor', 'head', 'base')))
    return source, {'value': expected}, prompt


def conflict_fixture():
    """Replay existing native/structural controls before any provider operation."""
    from decision_conflict_cohort import build_cohort, SEMANTIC
    cohort = build_cohort()
    residual = cohort['native_dispositions']['features']
    if residual not in SEMANTIC:
        raise ValueError('fixture_not_residual')
    source, expected, _prompt = _conflict_source()
    return source, expected, cohort['controls'], residual, cohort['fixture_sha256']


def request_payload(provider, scenario='arithmetic'):
    instant = scenario == KILO_INSTANT_SCENARIO
    if (scenario not in ('arithmetic', 'conflict', KILO_INSTANT_SCENARIO)
            or (instant and provider != 'kilo')):
        raise Unavailable()
    prompt = PROMPT if scenario == 'arithmetic' else _conflict_source()[2]
    payload = {'model': ROUTERS[provider], 'messages': [{'role': 'user', 'content': prompt}],
               'max_tokens': MAX_TOKENS, 'stream': False}
    if instant:
        payload.update(model=KILO_INSTANT_MODEL, reasoning={'enabled': False, 'effort': 'none'})
    if provider == 'openrouter':
        payload.update(provider={'max_price': dict(prompt=0, completion=0, request=0, image=0),
                                 'allow_fallbacks': False, 'require_parameters': True},
                       usage={'include': True})
    return payload


def kilo_instant_supported(row):
    """Require the fixed model's currently advertised instant variant, not a router promise."""
    if not isinstance(row, dict):
        return False
    parameters = row.get('supported_parameters')
    options = row.get('opencode')
    variants = options.get('variants') if isinstance(options, dict) else None
    instant = variants.get('instant') if isinstance(variants, dict) else None
    reasoning = instant.get('reasoning') if isinstance(instant, dict) else None
    return (isinstance(parameters, list) and all(isinstance(item, str) for item in parameters)
            and {'max_tokens', 'reasoning'} <= set(parameters)
            and isinstance(instant, dict) and set(instant) == {'reasoning'}
            and isinstance(reasoning, dict) and set(reasoning) == {'enabled', 'effort'}
            and reasoning['enabled'] is False and reasoning['effort'] == 'none')


def credential_ok(provider, key):
    return ((provider == 'kilo' and key is None) or
            (provider == 'openrouter' and isinstance(key, str)
             and re.fullmatch(r'[A-Za-z0-9_.-]{1,512}', key) is not None))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TransportUnavailable('redirect_refused', code)


def _request(request, opener):
    try:
        with (opener or build_opener(ProxyHandler({}), NoRedirect())).open(request, timeout=10) as response:
            if response.status != 200:
                raise TransportUnavailable('http_status', response.status)
            raw = response.read(MAX_RESPONSE + 1)
            if not raw:
                raise TransportUnavailable('empty_response')
            if len(raw) > MAX_RESPONSE:
                raise TransportUnavailable('response_too_large')
            return raw
    except TransportUnavailable:
        raise
    except HTTPError as error:
        error.close()
        raise TransportUnavailable('http_status', error.code) from None
    except TimeoutError:
        raise TransportUnavailable('timeout') from None
    except URLError as error:
        reason = 'timeout' if isinstance(error.reason, TimeoutError) else 'url_error'
        raise TransportUnavailable(reason) from None
    except IncompleteRead:
        raise TransportUnavailable('incomplete_response') from None
    except HTTPException:
        raise TransportUnavailable('http_protocol_error') from None
    except OSError:
        raise TransportUnavailable('connection_error') from None
    except Unavailable:
        raise TransportUnavailable() from None
    except ValueError:
        raise TransportUnavailable('invalid_response') from None


def get_key_metadata(key, *, opener=None):
    """One fixed authenticated GET; callers must not retain its raw response."""
    if not credential_ok('openrouter', key):
        raise Unavailable()
    request = Request(BASE_URLS['openrouter'] + '/key', method='GET', headers={
        'Authorization': 'Bearer ' + key, 'Accept': 'application/json', 'Accept-Encoding': 'identity'})
    return _request(request, opener)


def key_preflight(key, *, fetch=get_key_metadata):
    """Project live key metadata to booleans; never attest BYOK or auto-top-up settings."""
    result = dict.fromkeys(('metadata_observed', 'free_tier_observed',
                           'non_management_key_observed', 'zero_recorded_spend',
                           'zero_recorded_byok', 'free_request_available', 'eligible'), False)
    if not credential_ok('openrouter', key):
        return result
    try:
        raw = fetch(key)
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_RESPONSE:
            return result
        value = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal,
                           parse_constant=_reject_constant)
        data = value.get('data') if isinstance(value, dict) else None
        if not isinstance(data, dict):
            return result
        result.update(metadata_observed=True,
                      free_tier_observed=data.get('is_free_tier') is True,
                      non_management_key_observed=data.get('is_management_key') is False,
                      zero_recorded_spend=zero(data.get('usage')),
                      zero_recorded_byok=zero(data.get('byok_usage')))
        quota = data.get('free_model_daily_requests')
        if isinstance(quota, dict):
            used, limit, remaining = (quota.get(k) for k in ('used', 'limit', 'remaining'))
            result['free_request_available'] = (
                all(type(n) is int and 0 <= n <= 1_000_000 for n in (used, limit, remaining))
                and remaining > 0 and used + remaining == limit)
        result['eligible'] = all(value for key, value in result.items() if key != 'eligible')
    except (ValueError, OSError, RecursionError, TypeError, InvalidOperation):
        pass
    return result


def post_canary(provider, key, *, opener=None, scenario='arithmetic'):
    """Only fixed synthetic payloads and endpoint, with no proxy or redirect."""
    if not credential_ok(provider, key):
        raise Unavailable()
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json',
               'Accept-Encoding': 'identity'}
    if provider == 'openrouter':
        headers['Authorization'] = 'Bearer ' + key
    request = Request(BASE_URLS[provider] + '/chat/completions',
                      data=json.dumps(request_payload(provider, scenario)).encode(),
                      headers=headers, method='POST')
    return _request(request, opener)


def run_canary(provider, *, enabled=False, key=None, unfunded=False,
               fetch=fetch_catalogue, send=post_canary, scenario='arithmetic'):
    report = {'schema_version': 1, 'scope': 'fixed_synthetic_arithmetic_only',
              'request_attempted': False, 'zero_cost_observed': False, 'answer_validated': False,
              'inference_authorized': False, 'write_authorized': False, 'merge_authorized': False}

    def result(outcome):
        return {**report, 'outcome': outcome}

    instant = scenario == KILO_INSTANT_SCENARIO
    if (enabled is not True or provider not in ROUTERS
            or scenario not in ('arithmetic', 'conflict', KILO_INSTANT_SCENARIO)
            or (instant and provider != 'kilo')):
        return result('held_disabled_or_unknown_provider')
    report['provider'] = provider
    if instant:
        report['requested_model'] = KILO_INSTANT_MODEL
    if not credential_ok(provider, key) or (provider == 'openrouter' and unfunded is not True):
        return result('held_credential_or_spend_precondition')
    if scenario != 'arithmetic':
        report.update(scope='fixed_synthetic_conflict_only', candidate_binding_validated=False,
                      independent_oracle_passed=False)
        try:
            source, expected, controls, residual, digest = conflict_fixture()
            report.update(deterministic_controls=controls, residual_reason=residual, fixture_sha256=digest)
        except (ValueError, OSError, subprocess.SubprocessError):
            return result('held_deterministic_fixture')
    try:
        rows = _rows(fetch(provider))
        candidates = _free_candidates(rows, 4096)
        if instant:
            eligible = (KILO_INSTANT_MODEL in candidates
                        and kilo_instant_supported(rows.get(KILO_INSTANT_MODEL)))
        else:
            eligible = (candidates and ROUTERS[provider] in rows
                        and _price_zero(rows[ROUTERS[provider]]))
        if not eligible:
            return result('held_catalogue_ineligible')
    except (ValueError, OSError, RecursionError):
        return result('held_catalogue_unavailable')
    report['request_attempted'] = True
    try:
        raw = send(provider, key) if scenario == 'arithmetic' else send(provider, key, scenario=scenario)
    except TransportUnavailable as error:
        report.update(transport_diagnostic(error.reason, error.http_status))
        return result('held_transport_unavailable')
    except (ValueError, OSError):
        report.update(transport_diagnostic())
        return result('held_transport_unavailable')
    try:
        if not isinstance(raw, bytes):
            report.update(transport_diagnostic('invalid_response_type'))
            return result('held_response_invalid')
        if not 0 < len(raw) <= MAX_RESPONSE:
            report.update(transport_diagnostic('empty_response' if not raw else 'response_too_large'))
            return result('held_response_invalid')
        data = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal, parse_constant=_reject_constant)
        if not isinstance(data, dict):
            report.update(transport_diagnostic('invalid_response'))
            return result('held_response_invalid')
        model = data.get('model')
        if (not isinstance(model, str) or model not in candidates
                or (instant and model != KILO_INSTANT_MODEL)):
            return result('held_resolved_model_unknown')
        report['resolved_model'] = model
        usage = data.get('usage')
        if not isinstance(usage, dict):
            return result('held_cost_or_usage_unknown')
        costs = [usage[k] for k in ('cost', 'cost_microdollars') if k in usage]
        if (not costs or not all(map(zero, costs))
                or any(obj.get('is_byok', False) is not False for obj in (data, usage))):
            return result('held_nonzero_or_unknown_cost')
        report['zero_cost_observed'] = True
        counts = [usage.get(k) for k in ('prompt_tokens', 'completion_tokens', 'total_tokens')]
        if (not all(type(n) is int and 0 < n <= 4096 for n in counts)
                or counts[1] > MAX_TOKENS or counts[2] != counts[0] + counts[1]):
            return result('held_token_accounting')
        report.update(zip(('prompt_tokens', 'completion_tokens', 'total_tokens'), counts, strict=True))
        choices = data.get('choices')
        report['response_finish_reason'] = 'unavailable'
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            report['answer_validation'] = 'invalid_choices'
            return result('held_answer_invalid')
        choice = choices[0]
        finish = choice.get('finish_reason')
        if 'finish_reason' in choice:
            # Provider text is untrusted; retain only this fixed vocabulary.
            report['response_finish_reason'] = (
                finish if isinstance(finish, str) and finish in ('stop', 'length')
                else 'other' if isinstance(finish, str) else 'invalid')
        message = choice.get('message')
        if finish != 'stop':
            invalid = 'finish_not_stop'
        elif not isinstance(message, dict):
            invalid = 'invalid_message'
        elif message.get('role') != 'assistant':
            invalid = 'invalid_role'
        elif message.get('tool_calls') or message.get('function_call'):
            invalid = 'tool_call_present'
        elif not isinstance(message.get('content'), str):
            invalid = 'invalid_content'
        else:
            invalid = None
        if invalid is not None:
            report['answer_validation'] = invalid
            return result('held_answer_invalid')
        if scenario == 'arithmetic':
            if message['content'].strip() != '42':
                report['answer_validation'] = 'arithmetic_mismatch'
                return result('held_answer_invalid')
        else:
            from decision_conflict_cohort import _oracle
            # Record the attempted validation stage; existing outcomes report failure.
            report['answer_validation'] = 'conflict_json'
            proposal = json.loads(message['content'], object_pairs_hook=unique, parse_constant=_reject_constant)
            report['answer_validation'] = 'conflict_oracle'
            passed = _oracle(source, proposal, expected)
            report['candidate_binding_validated'] = True
            if not passed:
                return result('held_candidate_oracle')
            report['independent_oracle_passed'] = True
        report['answer_validated'] = True
        report['answer_validation'] = 'validated'
        return result('validated_synthetic' if scenario == 'arithmetic' else 'validated_synthetic_conflict')
    except json.JSONDecodeError:
        report.update(transport_diagnostic('malformed_json'))
        return result('held_response_invalid')
    except (ValueError, InvalidOperation, RecursionError, TypeError):
        report.update(transport_diagnostic('invalid_response'))
        return result('held_response_invalid')


def allowed_context(env):
    return all(env.get(k) == v for k, v in {
        'GITHUB_REPOSITORY': 'edithatogo/repository-standards', 'GITHUB_REPOSITORY_ID': '1318044577',
        'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_RUN_ATTEMPT': '1',
        'MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED': 'true'}.items())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', choices=tuple(ROUTERS), required=True)
    parser.add_argument('--scenario', choices=('arithmetic', 'conflict', 'preflight',
                                               KILO_INSTANT_SCENARIO), default='arithmetic')
    args = parser.parse_args(argv)

    def deadline(_signum, _frame):
        raise Unavailable()

    # Bound the total wall clock in addition to the socket and catalogue limits.
    previous = signal.signal(signal.SIGALRM, deadline)
    signal.alarm(40)
    try:
        enabled = allowed_context(os.environ)
        key = os.environ.get('OPENROUTER_API_KEY') or None
        preflight = (key_preflight(key) if enabled and args.provider == 'openrouter'
                     and args.scenario != KILO_INSTANT_SCENARIO else None)
        if args.scenario == 'preflight':
            report = {'schema_version': 1, 'scope': 'credential_metadata_only',
                      'request_attempted': False, 'inference_authorized': False,
                      'write_authorized': False, 'merge_authorized': False,
                      'outcome': 'validated_credential_metadata' if preflight and preflight['eligible']
                      else 'held_credential_metadata'}
        else:
            report = run_canary(args.provider, enabled=enabled, key=key, scenario=args.scenario,
                               unfunded=(os.environ.get('MAINTENANCE_OPENROUTER_UNFUNDED_CONFIRMED') == 'true'
                                         and preflight is not None and preflight['eligible']))
        if preflight is not None:
            report['credential_preflight'] = preflight
    except Unavailable:
        # A deadline outside the transport handler cannot establish delivery.
        report = {'schema_version': 1, 'scope': 'fixed_synthetic_arithmetic_only',
                  'provider': args.provider, 'request_attempted': None, 'zero_cost_observed': False,
                  'answer_validated': False, 'inference_authorized': False, 'write_authorized': False,
                  'merge_authorized': False, 'outcome': 'held_deadline_unknown_request_state'}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['outcome'] in ('validated_synthetic', 'validated_synthetic_conflict',
                                    'validated_credential_metadata') else 2


if __name__ == '__main__':
    raise SystemExit(main())
