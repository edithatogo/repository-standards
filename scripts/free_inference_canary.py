"""One explicitly enabled synthetic free-router request; never an inference admission."""

import argparse
import json
import os
import re
import signal
from decimal import Decimal, InvalidOperation
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from free_inference import (BASE_URLS, ROUTERS, Unavailable, _free_candidates, _price_zero,
                            _reject_constant, _rows, fetch_catalogue, unique, zero)

MAX_RESPONSE = 256 * 1024
MAX_TOKENS = 64
PROMPT = 'Return only the integer result of 17 + 25.'


def request_payload(provider):
    payload = {'model': ROUTERS[provider], 'messages': [{'role': 'user', 'content': PROMPT}],
               'max_tokens': MAX_TOKENS, 'stream': False}
    if provider == 'openrouter':
        payload.update(provider={'max_price': dict(prompt=0, completion=0, request=0, image=0),
                                 'allow_fallbacks': False, 'require_parameters': True},
                       usage={'include': True})
    return payload


def credential_ok(provider, key):
    return ((provider == 'kilo' and key is None) or
            (provider == 'openrouter' and isinstance(key, str)
             and re.fullmatch(r'[A-Za-z0-9_.-]{1,512}', key) is not None))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Unavailable()


def post_canary(provider, key, *, opener=None):
    """Only the fixed payload and endpoint are selectable, with no proxy or redirect."""
    if not credential_ok(provider, key):
        raise Unavailable()
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json',
               'Accept-Encoding': 'identity'}
    if provider == 'openrouter':
        headers['Authorization'] = 'Bearer ' + key
    request = Request(BASE_URLS[provider] + '/chat/completions',
                      data=json.dumps(request_payload(provider)).encode(), headers=headers, method='POST')
    try:
        with (opener or build_opener(ProxyHandler({}), NoRedirect())).open(request, timeout=10) as response:
            if response.status != 200:
                raise Unavailable()
            raw = response.read(MAX_RESPONSE + 1)
            if not 0 < len(raw) <= MAX_RESPONSE:
                raise Unavailable()
            return raw
    except HTTPError as error:
        error.close()
        raise Unavailable() from None
    except (OSError, ValueError, HTTPException):
        raise Unavailable() from None


def run_canary(provider, *, enabled=False, key=None, unfunded=False,
               fetch=fetch_catalogue, send=post_canary):
    report = {'schema_version': 1, 'scope': 'fixed_synthetic_arithmetic_only',
              'request_attempted': False, 'zero_cost_observed': False, 'answer_validated': False,
              'inference_authorized': False, 'write_authorized': False, 'merge_authorized': False}

    def result(outcome):
        return {**report, 'outcome': outcome}

    if enabled is not True or provider not in ROUTERS:
        return result('held_disabled_or_unknown_provider')
    report['provider'] = provider
    if not credential_ok(provider, key) or (provider == 'openrouter' and unfunded is not True):
        return result('held_credential_or_spend_precondition')
    try:
        rows = _rows(fetch(provider))
        candidates = _free_candidates(rows, 4096)
        if not candidates or ROUTERS[provider] not in rows or not _price_zero(rows[ROUTERS[provider]]):
            return result('held_catalogue_ineligible')
    except (ValueError, OSError, RecursionError):
        return result('held_catalogue_unavailable')
    report['request_attempted'] = True
    try:
        raw = send(provider, key)
    except (ValueError, OSError):
        return result('held_transport_unavailable')
    try:
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_RESPONSE:
            return result('held_response_invalid')
        data = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal, parse_constant=_reject_constant)
        if not isinstance(data, dict):
            return result('held_response_invalid')
        model = data.get('model')
        if not isinstance(model, str) or model not in candidates:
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
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            return result('held_answer_invalid')
        choice = choices[0]
        message = choice.get('message')
        if (choice.get('finish_reason') != 'stop' or not isinstance(message, dict)
                or message.get('role') != 'assistant' or message.get('tool_calls')
                or message.get('function_call') or not isinstance(message.get('content'), str)
                or message['content'].strip() != '42'):
            return result('held_answer_invalid')
        report['answer_validated'] = True
        return result('validated_synthetic')
    except (ValueError, InvalidOperation, RecursionError, TypeError):
        return result('held_response_invalid')


def allowed_context(env):
    return all(env.get(k) == v for k, v in {
        'GITHUB_REPOSITORY': 'edithatogo/repository-standards', 'GITHUB_REPOSITORY_ID': '1318044577',
        'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_RUN_ATTEMPT': '1',
        'MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED': 'true'}.items())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', choices=tuple(ROUTERS), required=True)
    args = parser.parse_args(argv)

    def deadline(_signum, _frame):
        raise Unavailable()

    # Bound the total wall clock in addition to the socket and catalogue limits.
    previous = signal.signal(signal.SIGALRM, deadline)
    signal.alarm(40)
    try:
        report = run_canary(args.provider, enabled=allowed_context(os.environ),
                            key=os.environ.get('OPENROUTER_API_KEY') or None,
                            unfunded=os.environ.get('MAINTENANCE_OPENROUTER_UNFUNDED_CONFIRMED') == 'true')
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
    return 0 if report['outcome'] == 'validated_synthetic' else 2


if __name__ == '__main__':
    raise SystemExit(main())
