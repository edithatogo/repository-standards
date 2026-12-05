"""Offline evaluation of request-bound native responses on the frozen cohort."""

import hashlib
import json
import re

from decision_maintenance_cohort import load
from decision_native_choice import ChoiceError, build_request, normalize_response
from decision_probability_evaluation import PPM, compare

ORDERS = ('normal', 'reversed')


class BatchError(ValueError):
    """Fixed diagnostic reason, never caller or provider content."""


def _requests(cohort):
    # Keep key insertion order in the wire bytes; sorting would erase the ablation.
    return {order: {key: json.dumps(build_request(payload, reverse_options=order == 'reversed'),
                                    ensure_ascii=True, separators=(',', ':')).encode('ascii')
                    for split in cohort['splits'].values()
                    for key, payload in split['payloads'].items()}
            for order in ORDERS}


def prepare_requests(fixture):
    """Return exact synthetic body bytes; no transport or execution authority."""
    return _requests(load(fixture))


def _receipt(record, expected_digest, expected_model):
    result = {'request_sha256': expected_digest, 'observation': {'status': 'invalid'}}
    if type(record) is not dict or record.get('request_sha256') != expected_digest:
        return {**result, 'reason': 'request_binding_mismatch'}
    status = record.get('status')
    if status in ('unavailable', 'refused') and set(record) == {'request_sha256', 'status'}:
        return {**result, 'observation': {'status': status}}
    if status != 'response' or set(record) != {'request_sha256', 'status', 'response'}:
        return {**result, 'reason': 'invalid_record'}
    try:
        normalized = normalize_response(record['response'], expected_model=expected_model)
    except ChoiceError:
        return {**result, 'reason': 'invalid_response'}
    return {**normalized, 'request_sha256': expected_digest}


def _sensitivity(cases, normal, reversed_order):
    pairs = [(normal[key]['p_safe_ppm'], reversed_order[key]['p_safe_ppm']) for key in cases
             if normal.get(key, {}).get('status') == reversed_order.get(key, {}).get('status') == 'ok']
    half = PPM // 2
    deltas = [abs(a-b) for a, b in pairs]
    return {'eligible': len(cases), 'paired_known': len(pairs),
            'decision_flips': sum(min(a, b) < half < max(a, b) for a, b in pairs),
            'tie_transitions': sum((a == half) != (b == half) for a, b in pairs),
            'absolute_ppm_sum': sum(deltas) if deltas else None,
            'absolute_ppm_max': max(deltas, default=None)}


def evaluate_responses(fixture, records, *, expected_model):
    """Score caller-collected responses; digests are not authenticated associations.

    Only the fixed fixture is accepted. No model, provider, runtime, independent
    labels, cost or actual execution is verified. Normal and reversed order
    are two diagnostic arms of the same model, not a deterministic baseline.
    """
    if not isinstance(expected_model, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}', expected_model):
        raise BatchError('invalid_model_alias')
    cohort = load(fixture)
    requests = _requests(cohort)
    if type(records) is not dict or set(records) != set(ORDERS) or any(
            type(records[order]) is not dict or not records[order].keys() <= requests[order].keys()
            for order in ORDERS):
        raise BatchError('invalid_record_inventory')
    receipts = {order: {key: _receipt(row, hashlib.sha256(requests[order][key]).hexdigest(), expected_model)
                        for key, row in records[order].items()} for order in ORDERS}
    splits = {}
    for name, split in cohort['splits'].items():
        cases = split['cases']
        normal, reversed_order = ({key: row['observation'] for key, row in receipts[order].items()
                                   if key in cases} for order in ORDERS)
        splits[name] = {'comparison': compare(cases, normal, reversed_order),
                        'order_sensitivity': _sensitivity(cases, normal, reversed_order)}
    return {'schema_version': 1, 'scope': 'synthetic_native_order_diagnostic',
            'fixture_sha256': cohort['fixture_sha256'], 'label_origin': cohort['label_origin'],
            'arm_order': list(ORDERS), 'expected_model': expected_model, 'splits': splits, 'receipts': receipts,
            'model_executed': False, 'identity_verified': False, 'input_provenance_verified': False,
            'independent_labels_verified': False, 'inference_authorized': False,
            'promotion_authorized': False, 'write_authorized': False}
