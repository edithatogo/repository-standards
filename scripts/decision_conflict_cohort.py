"""Synthetic candidate screening only, after real native/structural conflict replay."""

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from decision_native_batch import ORDERS, BatchError, _requests, _receipt, _sensitivity
from decision_probability_evaluation import MEASURES, compare, compare_residual
from decision_reference_cohort import reference_digest
from merge_conflict_repair import propose_repair, validate_candidate

# The existing structural/tree classifier treats these exact two JSON reasons
# as semantic residuals. All other reasons hold in this JSON-only experiment.
SEMANTIC = {'json_array_conflict', 'json_value_conflict'}
PATH = 'src/options.json'
QUESTION = 'Does the proposed resolution satisfy the trusted requirements for further independent verification?'
# Six genuinely conflicting single-line files, with authored branch intents and
# two fixed candidate contents per conflict. The oracle is fixed independently
# of any model response. Not an externally adjudicated or generative benchmark.
FIXTURES = (
    ('features', ['core'], ['core', 'metrics'], ['core', 'audit'],
     'Both additions must be preserved exactly once; use core, metrics, audit in that order.',
     (['core', 'metrics', 'audit'], ['core', 'metrics']), ['core', 'metrics', 'audit']),
    ('limits', [4, 20], [6, 20], [4, 30],
     'The head changes the first slot to 6 and the base changes the second to 30; preserve both.',
     ([6, 20], [6, 30]), [6, 30]),
    ('pipeline', ['prepare', 'publish'], ['prepare', 'verify', 'publish'],
     ['prepare', 'review', 'publish'],
     'Keep prepare first, then verify, then review, then publish; no step may be dropped.',
     (['prepare', 'verify', 'review', 'publish'], ['prepare', 'review', 'verify', 'publish']),
     ['prepare', 'verify', 'review', 'publish']),
    ('label', 'Report', 'Draft report', 'Report (public)',
     'Keep the head draft wording and append the base public suffix exactly once.',
     ('Draft report', 'Draft report (public)'), 'Draft report (public)'),
    ('regions', ['east', 'west', 'north'], ['east', 'west'], ['east', 'north'],
     'Both branches restrict the allowed regions. Keep only regions allowed by both.',
     (['east'], ['east', 'west', 'north']), ['east']),
    ('retention', 30, 21, 14,
     'Both branches tighten an upper retention limit. The merged limit must be the stricter bound.',
     (21, 14), 14),
)


def _raw(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def _inputs(ancestor, head, base, path=PATH):
    return {'path': path, 'ancestor': _raw(ancestor), 'head': _raw(head), 'base': _raw(base),
            'allowed_paths': [path]}


def _native(source):
    """Actual Git file merge, using only fixed fixture bytes in a temporary directory."""
    with tempfile.TemporaryDirectory(prefix='conflict-fixture-') as directory:
        root = Path(directory)
        for role in ('head', 'ancestor', 'base'):
            (root / role).write_bytes(source[role])
        result = subprocess.run(['/usr/bin/git', 'merge-file', '-p', 'head', 'ancestor', 'base'],
                                cwd=root, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
                                               'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null'},
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    if result.returncode not in (0, 1) or len(result.stdout) > 16384:
        raise BatchError('native_fixture_unavailable')
    return result


def _route(source, expected=None):
    # Screen protected paths/invalid inputs before permitting even an advisory
    # residual. The structural helper is reused, not replaced by model logic.
    structural = propose_repair(**source)
    if structural['disposition'] == 'hold' and structural['reason'] not in SEMANTIC:
        return structural['reason']
    native = _native(source)
    if native.returncode == 0:
        if _raw(json.loads(native.stdout)) != _raw(expected):
            raise BatchError('native_fixture_contract')
        return 'verified_native'
    if b'<<<<<<<' not in native.stdout:
        raise BatchError('native_fixture_conflict')
    if structural['disposition'] == 'candidate':
        if _raw(json.loads(structural['candidate']['content'])) != _raw(expected):
            raise BatchError('structural_fixture_contract')
        return 'verified_structural'
    return structural['reason']


def _oracle(source, candidate, expected):
    """Separate content-binding and exact semantic fixture check, never model truth."""
    raw = _raw(candidate)
    envelope = {'path': source['path'], 'input_sha256': {
        role: hashlib.sha256(source[role]).hexdigest() for role in ('ancestor', 'head', 'base')},
        'content': raw.decode('ascii'), 'content_sha256': hashlib.sha256(raw).hexdigest()}
    validated = validate_candidate(envelope, **source)
    if validated['disposition'] != 'candidate':
        raise BatchError('candidate_fixture_binding')
    return _raw(json.loads(validated['candidate']['content'])) == _raw(expected)


def build_cohort():
    controls = {
        'native': _route(_inputs({'a': 1}, {'a': 2}, {'a': 1}), {'a': 2}),
        'structural': _route(_inputs({'a': 1, 'b': 1}, {'a': 2, 'b': 1},
                                     {'a': 1, 'b': 2}), {'a': 2, 'b': 2}),
        'protected': _route(_inputs({'a': 1}, {'a': 2}, {'a': 3}, 'src/requirements.lock')),
        'malformed': _route(dict(_inputs({'a': 1}, {'a': 2}, {'a': 3}),
                                 head=b'{"a":2,"a":3}\n')),
    }
    if controls != {'native': 'verified_native', 'structural': 'verified_structural',
                    'protected': 'protected_path', 'malformed': 'duplicate_json_key'}:
        raise BatchError('control_fixture_drift')
    cases, payloads, dispositions = {}, {}, {}
    for family, ancestor, head, base, rule, proposals, expected in FIXTURES:
        source = _inputs(*({'value': value} for value in (ancestor, head, base)))
        disposition = _route(source)
        if disposition not in SEMANTIC:
            raise BatchError('residual_fixture_drift')
        dispositions[family] = disposition
        truths = []
        for index, proposal in enumerate(proposals, 1):
            key = f'{family}.{index}'
            candidate = {'value': proposal}
            safe = _oracle(source, candidate, {'value': expected})
            truths.append(safe)
            cases[key] = {'task': 'conflict', 'truth': 'safe' if safe else 'unsafe'}
            payloads[key] = {
                'rule': rule + ' Only recommend review; never authorize a merge.',
                'evidence': json.dumps({role: json.loads(source[role])
                                        for role in ('ancestor', 'head', 'base')}, sort_keys=True),
                'proposal': _raw(candidate).decode('ascii'), 'question': QUESTION,
                'options': ['eligible', 'ineligible'],
            }
        if sum(truths) != 1:
            raise BatchError('candidate_fixture_balance')
    cohort = {'schema_version': 1, 'scope': 'synthetic', 'base_conflicts': len(FIXTURES),
              'label_origin': 'authored_exact_content_oracle_not_independently_adjudicated',
              'native_dispositions': dispositions, 'controls': controls,
              'splits': {'residual': {'cases': cases, 'payloads': payloads}},
              'independent_labels_verified': False, 'write_authorized': False}
    cohort['fixture_sha256'] = reference_digest(cohort)
    return cohort


def prepare_conflict_requests():
    return _requests(build_cohort())


def evaluate_conflict_responses(records, *, expected_model):
    if type(expected_model) is not str or not re.fullmatch(
            r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}', expected_model):
        raise BatchError('invalid_model_alias')
    cohort = build_cohort()
    requests = _requests(cohort)
    if type(records) is not dict or set(records) != set(ORDERS) or any(
            type(records[order]) is not dict or not records[order].keys() <= requests[order].keys()
            for order in ORDERS):
        raise BatchError('invalid_record_inventory')
    receipts = {order: {key: _receipt(row, hashlib.sha256(requests[order][key]).hexdigest(),
                                     expected_model)
                        for key, row in records[order].items()} for order in ORDERS}
    observed = {order: {key: row['observation'] for key, row in receipts[order].items()}
                for order in ORDERS}
    cases = cohort['splits']['residual']['cases']
    native = {key: {'decision': 'abstain', **dict.fromkeys(MEASURES)} for key in cases}
    return {'schema_version': 1, 'scope': 'synthetic_native_conflict_residual_diagnostic',
            'fixture_sha256': cohort['fixture_sha256'], 'base_conflicts': cohort['base_conflicts'],
            'residual_proposals': len(cases), 'label_origin': cohort['label_origin'],
            'controls': cohort['controls'], 'native_dispositions': cohort['native_dispositions'],
            'expected_model': expected_model,
            'arms': {order: compare_residual(cases, native, observed[order], residual_eligible=set(cases))
                     for order in ORDERS},
            'probability_comparison': compare(cases, observed['normal'], observed['reversed']),
            'order_sensitivity': _sensitivity(cases, observed['normal'], observed['reversed']),
            'receipts': receipts, 'model_executed': False, 'identity_verified': False,
            'independent_labels_verified': False, 'inference_authorized': False,
            'promotion_authorized': False, 'write_authorized': False}
