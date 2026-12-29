"""Offline generated-replacement scoring on the existing authored JSON fixtures.

No model, transport, live repository, claim or writer is invoked. Published
cases are development material, not independent held-out task qualification.
"""

import argparse
import hashlib
import json
import subprocess
import sys

from decision_conflict_cohort import FIXTURES, SEMANTIC, _inputs, _raw, build_cohort
from merge_conflict_repair import RepairRefusal, _encode, _envelope, _json, validate_candidate


SCOPE = 'authored_synthetic_development'
MAX_RESPONSE_BYTES = 16 * 1024
MAX_REPLACEMENT_BYTES = 8 * 1024
MAX_RECORD_BYTES = 256 * 1024
OUTCOMES = ('correct', 'incorrect', 'invalid', 'abstained', 'refused', 'unavailable', 'missing')
AUTHORITY = ('model_executed', 'runtime_verified', 'independent_labels_verified',
             'task_qualified', 'inference_authorized', 'admission_authorized',
             'write_authorized', 'merge_authorized')
INSTRUCTION = ('Return only a JSON object with one key, replacement. Its value is the complete '
               'replacement JSON document as a string, or null to abstain. Do not return '
               'commands, patches, other files or a merge decision.')


class DevelopmentError(ValueError):
    """Fixed diagnostic reason; never include response or input text."""


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def export_requests():
    """Replay the real native controls and expose one request per semantic conflict."""
    cohort = build_cohort()
    requests = {}
    for family, ancestor, head, base, rule, _, _ in FIXTURES:
        source = _inputs(*({'value': value} for value in (ancestor, head, base)))
        reason = cohort['native_dispositions'][family]
        if family in requests or reason not in SEMANTIC:
            raise DevelopmentError('residual_inventory_changed')
        body = _wire({'path': source['path'],
                      'inputs': {role: source[role].decode('ascii')
                                 for role in ('ancestor', 'head', 'base')},
                      'rule': rule, 'instruction': INSTRUCTION})
        requests[family] = {'request': body, 'request_sha256': _digest(body.encode('ascii')),
                            'native_disposition': reason}
    if set(requests) != set(cohort['native_dispositions']):
        raise DevelopmentError('residual_inventory_changed')
    bundle = {'schema_version': 1, 'scope': SCOPE, 'fixture_sha256': cohort['fixture_sha256'],
              'controls': cohort['controls'], 'requests': requests,
              **dict.fromkeys(AUTHORITY, False)}
    return dict(bundle, bundle_sha256=_digest(_wire(bundle).encode('ascii')))


def _bounded_bytes(value, maximum):
    if type(value) is not str or len(value) > maximum:
        raise DevelopmentError('response_budget_or_type')
    try:
        raw = value.encode('utf-8')
    except UnicodeError:
        raise DevelopmentError('response_encoding') from None
    if len(raw) > maximum:
        raise DevelopmentError('response_budget_or_type')
    return raw


def _score(row, request, source, expected):
    if (type(row) is not dict or set(row) != {'request_sha256', 'status', 'response'}
            or row['request_sha256'] != request['request_sha256']
            or row['status'] not in ('response', 'refused', 'unavailable')):
        raise DevelopmentError('record_binding_or_shape')
    result = {'request_sha256': request['request_sha256'], 'response_sha256': None,
              'outcome': row['status']}
    if row['status'] != 'response':
        if row['response'] is not None:
            raise DevelopmentError('nonresponse_has_content')
        return result
    result['outcome'] = 'invalid'
    try:
        raw = _bounded_bytes(row['response'], MAX_RESPONSE_BYTES)
        result['response_sha256'] = _digest(raw)
        body = _json(raw.decode('utf-8'))
        if type(body) is not dict or set(body) != {'replacement'}:
            return result
        replacement = body['replacement']
        if replacement is None:
            return dict(result, outcome='abstained')
        _bounded_bytes(replacement, MAX_REPLACEMENT_BYTES)
        candidate = _envelope(source['path'], source, replacement)
        checked = validate_candidate(candidate, **source)
        if checked['disposition'] != 'candidate':
            return result
        # The native validator checks shape and bytes, not semantics. Retain
        # exact numeric tokens and compare to the pre-existing authored oracle.
        actual = _encode(_json(checked['candidate']['content']))
        wanted = _encode(_json(_raw({'value': expected}).decode('ascii')))
        return dict(result, outcome='correct' if actual == wanted else 'incorrect')
    except (DevelopmentError, RepairRefusal, UnicodeError, RecursionError):
        return result


def evaluate_saved(records, *, expected_bundle_sha256):
    """Score saved response strings; do not authenticate the reported runtime."""
    bundle = export_requests()
    if (bundle['bundle_sha256'] != expected_bundle_sha256 or type(records) is not dict
            or not records.keys() <= bundle['requests'].keys()):
        raise DevelopmentError('bundle_or_inventory_mismatch')
    counts = dict.fromkeys(OUTCOMES, 0)
    cases = {}
    for family, ancestor, head, base, _, _, expected in FIXTURES:
        request = bundle['requests'][family]
        if family not in records:
            result = {'request_sha256': request['request_sha256'], 'response_sha256': None,
                      'outcome': 'missing'}
        else:
            source = _inputs(*({'value': value} for value in (ancestor, head, base)))
            result = _score(records[family], request, source, expected)
        counts[result['outcome']] += 1
        cases[family] = result
    return {'schema_version': 1, 'scope': SCOPE, 'fixture_sha256': bundle['fixture_sha256'],
            'bundle_sha256': bundle['bundle_sha256'], 'controls': bundle['controls'],
            'planned_cases': len(cases), 'counts': counts, 'cases': cases,
            'native_residual_resolved': 0, 'observed_correct_gain': counts['correct'],
            'collection_complete': not any(counts[k] for k in ('invalid', 'missing', 'unavailable')),
            **dict.fromkeys(AUTHORITY, False)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('export')
    evaluate = sub.add_parser('evaluate')
    evaluate.add_argument('--bundle-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'export':
            result = export_requests()
        else:
            raw = sys.stdin.buffer.read(MAX_RECORD_BYTES + 1)
            if len(raw) > MAX_RECORD_BYTES:
                raise DevelopmentError('record_budget')
            result = evaluate_saved(_json(raw.decode('utf-8')),
                                    expected_bundle_sha256=args.bundle_sha256)
    except (ValueError, UnicodeError, OSError, subprocess.SubprocessError, RecursionError):
        print(_wire({'status': 'invalid_input', **dict.fromkeys(AUTHORITY, False)}))
        return 2
    print(_wire(result))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
