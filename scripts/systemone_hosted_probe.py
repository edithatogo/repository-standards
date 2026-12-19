"""Offline direct-Liquid capability probe planning and observation validation.

This module neither sends a request nor authenticates any evidence. Its fixed
text-only request is deliberately separate from issue/PR review and free routes.
"""

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

from decision_systemone import (DecisionError, MAX_INPUT_TOKENS, PREFERRED_MODEL,
                                build_request, normalize_response)

DIRECT_ENDPOINT = 'https://api.liquid.ai/decisions/v1/systemone'
PROVIDER = 'liquid_direct'
HOSTED_MODELS = (PREFERRED_MODEL, 'd1.2-ultra', 'd1.2', 'd1.1')
MAX_MICROUSD = 1_000_000_000
MICROUSD_SCALE = 1_000_000
MAX_EVIDENCE_AGE = timedelta(days=1)
RECEIPTS = frozenset(('contract', 'identity', 'price', 'retention', 'rights', 'entitlement',
                      'provider_cap', 'egress', 'spend'))
EVIDENCE_FIELDS = {'provider', 'endpoint', 'model', 'provider_version', 'observed_at',
                   'valid_until', 'input_price_microusd_per_million',
                   'output_price_microusd_per_million', 'max_billable_input_tokens',
                   'receipt_digests'}
OBSERVATION_FIELDS = {'provider', 'endpoint', 'model', 'request_sha256', 'status'}
STATE = ('Invented maintenance record: a contributor corrected one spelling error in a guide. '
         'No executable behaviour, dependency, configuration, interface or downstream repository changed.')
QUESTIONS = {
    'dependency_change': {'type': 'noul', 'instructions': 'Does the described change modify a dependency?'},
    'change_class': {'type': 'choice', 'instructions': 'Choose the class supported by the recorded facts.',
                     'criteria': {'documentation': 'Documentation wording change',
                                  'dependency': 'Dependency change', 'unknown': 'Insufficient evidence'}},
    'impact': {'type': 'score', 'instructions': 'Rate the evidenced impact by the ordered rubric.',
               'criteria': ['Local wording only', 'Local behaviour change',
                            'Cross-repository behaviour change']},
}


class ProbeError(ValueError):
    """Fixed reason code, never untrusted provider data."""


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def _sha(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _integer(value, lower, upper):
    return type(value) is int and lower <= value <= upper


def _utc(value):
    if type(value) is not str or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value):
        raise ProbeError('invalid_clock')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        raise ProbeError('invalid_clock') from None


def _cost(tokens, rate):
    # Round upward to a whole microdollar; this is not provider billing.
    return (tokens * rate + MICROUSD_SCALE - 1) // MICROUSD_SCALE


def probe_request(model=PREFERRED_MODEL):
    """Only the fixed synthetic state; no caller-controlled prompt or URL."""
    if type(model) is not str or model not in HOSTED_MODELS:
        raise ProbeError('unsupported_direct_model')
    return build_request(STATE, QUESTIONS, model=model)


def plan_probe(*, model=PREFERRED_MODEL, evidence=None, approved_cap_microusd=0, now):
    """Check caller-provided evidence *shape* and quote a candidate reservation.

    The cap and evidence hashes are assertions, not approval, independently
    authenticated terms, a provider-enforced cap or a durable reservation.
    This function cannot grant permission to send or charge anything.
    """
    request = probe_request(model)
    clock = _utc(now)
    if not _integer(approved_cap_microusd, 0, MAX_MICROUSD):
        raise ProbeError('invalid_budget')
    base = {'schema_version': 1, 'scope': 'offline_synthetic_probe', 'provider': PROVIDER,
            'endpoint': DIRECT_ENDPOINT, 'model': model, 'request_sha256': _digest(request),
            'approved_cap_microusd': approved_cap_microusd, 'candidate_reserved_microusd': None,
            'max_candidate_requests': 0, 'evidence_authenticated': False,
            'inference_authorized': False, 'write_authorized': False, 'admission_authorized': False,
            'retry_authorized': False, 'reservation_recorded': False}

    def result(disposition, **extra):
        return {**base, 'disposition': disposition, **extra}

    if evidence is None:
        return result('hold_missing_evidence', missing=sorted(RECEIPTS))
    if (type(evidence) is not dict or set(evidence) != EVIDENCE_FIELDS or
            evidence['provider'] != PROVIDER or evidence['endpoint'] != DIRECT_ENDPOINT or
            evidence['model'] != model):
        return result('hold_evidence_identity')
    receipts = evidence['receipt_digests']
    if (type(receipts) is not dict or set(receipts) != RECEIPTS or
            any(v is not None and not _sha(v) for v in receipts.values())):
        return result('hold_evidence_shape')
    missing = {k for k, v in receipts.items() if v is None}
    version = evidence['provider_version']
    price, output_price = (evidence[k] for k in ('input_price_microusd_per_million',
                                                 'output_price_microusd_per_million'))
    max_tokens = evidence['max_billable_input_tokens']
    if version is None:
        missing.add('identity')
    if price is None or output_price is None:
        missing.add('price')
    if max_tokens is None:
        missing.add('provider_cap')
    if missing:
        return result('hold_missing_evidence', missing=sorted(missing))
    if (type(version) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}', version)
            or version.casefold() in ('latest', 'default', model.casefold()) or
            not _integer(price, 0, MAX_MICROUSD) or not _integer(output_price, 0, 0) or
            not _integer(max_tokens, 1, MAX_INPUT_TOKENS)):
        return result('hold_evidence_shape')
    try:
        observed, expires = _utc(evidence['observed_at']), _utc(evidence['valid_until'])
    except ProbeError:
        return result('hold_evidence_clock')
    if not observed <= clock < expires or clock - observed > MAX_EVIDENCE_AGE:
        return result('hold_evidence_clock')
    estimate = _cost(max_tokens, price)
    details = {'evidence_sha256': _digest(_canonical(evidence)),
               'candidate_reserved_microusd': estimate, 'provider_version_claim': version}
    # Even a purported zero price requires a separate explicit trial budget.
    if approved_cap_microusd == 0 or estimate > approved_cap_microusd:
        return result('hold_budget', **details)
    return result('consistent_for_independent_review', max_candidate_requests=1, **details)


def inspect_observation(record, *, model=PREFERRED_MODEL, evidence=None, approved_cap_microusd=0, now):
    """Validate a caller-supplied observation without claiming it was executed.

    Matching digests and the response alias do not authenticate provider,
    actual model version, evidence, billable usage or request association.
    No raw response, provider error body or answer content is published.
    """
    request = probe_request(model)
    plan = plan_probe(model=model, evidence=evidence, approved_cap_microusd=approved_cap_microusd, now=now)
    base = {'schema_version': 1, 'scope': 'offline_synthetic_probe', 'provider': PROVIDER,
            'model': model, 'request_sha256': plan['request_sha256'],
            'qualification_disposition': plan['disposition'], 'reported_input_tokens': None,
            'reported_output_tokens': None, 'estimated_microusd': None,
            'actual_billed_microusd': None, 'response_sha256': None,
            'evidence_authenticated': False, 'provider_identity_verified': False,
            'inference_authorized': False, 'admission_authorized': False, 'write_authorized': False,
            'retry_authorized': False, 'model_executed': False}

    def result(status, **extra):
        return {**base, 'status': status, **extra}

    if record is None:
        return result('missing')
    if (type(record) is not dict or record.get('provider') != PROVIDER or
            record.get('endpoint') != DIRECT_ENDPOINT or record.get('model') != model or
            record.get('request_sha256') != plan['request_sha256']):
        return result('invalid')
    status = record.get('status')
    if status in ('unavailable', 'refused', 'invalid') and set(record) == OBSERVATION_FIELDS:
        return result(status)
    if status != 'response' or set(record) != OBSERVATION_FIELDS | {'response'}:
        return result('invalid')
    try:
        report = normalize_response(record['response'], request)
    except DecisionError:
        return result('invalid')
    tokens = report['input_tokens']
    answers = report['answers']
    measured = {'response_sha256': report['response_sha256'], 'reported_input_tokens': tokens,
                'reported_output_tokens': report['output_tokens'],
                'expected_winners_match': all(answers[k]['winner'] == v for k, v in (
                    ('dependency_change', 'false'), ('change_class', 'documentation'), ('impact', '0')))}
    if plan['disposition'] != 'consistent_for_independent_review':
        return result('valid_contract_observation', **measured)
    estimate = _cost(tokens, evidence['input_price_microusd_per_million'])
    if tokens > evidence['max_billable_input_tokens'] or estimate > approved_cap_microusd:
        return result('hold_usage_over_cap', **measured)
    return result('valid_contract_observation', estimated_microusd=estimate, **measured)
