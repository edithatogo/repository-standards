"""Synthetic role admission consistency and reassessment planning, never authority."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone


from model_candidate_review import ROLE_METRICS


ROLES = tuple(ROLE_METRICS)
DIGESTS = ('asset_manifest_sha256', 'rights_receipt_sha256', 'runtime_receipt_sha256',
           'resource_receipt_sha256', 'policy_sha256', 'benchmark_spec_sha256', 'context_sha256')
IDENTITY = {'role', 'model_id', 'revision', *DIGESTS}


def _shape(value, fields):
    return type(value) is dict and set(value) == set(fields)


def _match(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _digest(value):
    return _match(value, r'[0-9a-f]{64}')


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest()


def _utc(value):
    if not _match(value, r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ'):
        raise ValueError('invalid_utc')
    return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def validate_registry(registry):
    if (not _shape(registry, ('schema_version', 'scope', 'roles'))
            or type(registry['schema_version']) is not int or registry['schema_version'] != 1
            or registry['scope'] != 'synthetic' or not _shape(registry['roles'], ROLES)):
        raise ValueError('invalid_registry')
    for entry in registry['roles'].values():
        if (not _shape(entry, ('champion', 'review_days', 'baseline', 'metrics'))
                or entry['champion'] is not None or type(entry['review_days']) is not int
                or not 1 <= entry['review_days'] <= 30
                or not _match(entry['baseline'], r'[a-z][a-z0-9_]{1,79}')
                or type(entry['metrics']) is not list or not 1 <= len(entry['metrics']) <= 12
                or any(not _match(m, r'[a-z][a-z0-9_]{1,79}') for m in entry['metrics'])
                or len(set(entry['metrics'])) != len(entry['metrics'])):
            raise ValueError('invalid_role_policy')
    return registry['roles']


def _candidate(value, *, allow_missing):
    if (not _shape(value, IDENTITY) or value['role'] not in ROLES
            or not _match(value['model_id'], r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}')
            or any(p.endswith(('.', '-')) or '..' in p or '--' in p for p in value['model_id'].split('/'))
            or not _match(value['revision'], r'[0-9a-f]{40}')
            or any(not _digest(value[k]) and not (allow_missing and value[k] is None) for k in DIGESTS)):
        raise ValueError('invalid_candidate_binding')


def review_candidate(candidate, expected, *, scope='synthetic'):
    """Compare caller-supplied decoded identities; hashes are not authenticated receipts."""
    if scope != 'synthetic':
        raise ValueError('unsupported_scope')
    _candidate(candidate, allow_missing=True)
    _candidate(expected, allow_missing=False)
    missing = sorted(k for k in DIGESTS if candidate[k] is None)
    status = ('hold_missing_evidence' if missing else 'hold_identity_mismatch' if candidate != expected
              else 'consistent_for_independent_review')
    return {'status': status, 'missing': missing,
            'binding_sha256': _hash(candidate) if status == 'consistent_for_independent_review' else None,
            'evidence_authenticated': False, 'admission_authorized': False, 'promotion_authorized': False}


def reassessment_plan(registry, current, prior, *, as_of, scope='synthetic'):
    """Pure advisory planning over one synthetic candidate per role, no execution or promotion."""
    if scope != 'synthetic':
        raise ValueError('unsupported_scope')
    roles = validate_registry(registry)
    now = _utc(as_of)
    if any(type(items) is not dict or not items.keys() <= roles.keys() for items in (current, prior)):
        raise ValueError('invalid_role_inventory')
    for record in prior.values():
        if (not _shape(record, ('binding_sha256', 'role_policy_sha256', 'evaluation_receipt_sha256', 'evaluated_at'))
                or any(not _digest(record[k]) for k in ('binding_sha256', 'role_policy_sha256', 'evaluation_receipt_sha256'))):
            raise ValueError('invalid_prior_evaluation')
        _utc(record['evaluated_at'])
    results = {}
    for role, policy in roles.items():
        metric = ROLE_METRICS[role]
        policy_hash = _hash({'role': role, 'policy': policy, 'quality_metric': metric})
        state = {'status': 'hold_no_candidate_evidence', 'binding_sha256': None,
                 'role_policy_sha256': policy_hash, 'quality_metric': metric}
        if role in current:
            pair = current[role]
            if not _shape(pair, ('candidate', 'expected')):
                raise ValueError('invalid_candidate_pair')
            result = review_candidate(pair['candidate'], pair['expected'])
            if pair['candidate']['role'] != role or pair['expected']['role'] != role:
                raise ValueError('role_mismatch')
            binding = result['binding_sha256']
            state.update(status=result['status'], binding_sha256=binding)
            if binding is not None:
                old = prior.get(role)
                if old is None:
                    state['status'] = 'due_no_prior_evaluation'
                elif _utc(old['evaluated_at']) > now:
                    state['status'] = 'hold_future_evaluation'
                elif old['binding_sha256'] != binding:
                    state['status'] = 'due_binding_changed'
                elif old['role_policy_sha256'] != policy_hash:
                    state['status'] = 'due_role_policy_changed'
                elif now - _utc(old['evaluated_at']) >= timedelta(days=policy['review_days']):
                    state['status'] = 'due_expired'
                else:
                    state['status'] = 'reported_recent_not_verified'
        results[role] = state
    return {'schema_version': 1, 'scope': scope, 'as_of': as_of, 'roles': results,
            'evidence_authenticated': False, 'evaluation_authorized': False,
            'promotion_authorized': False, 'write_authorized': False}
