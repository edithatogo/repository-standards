"""Synthetic candidate review, reusing paired decision metrics; never promotes."""

import hashlib
import json
import re
from datetime import datetime, timedelta

from paired_maintenance_evaluation import EvaluationError, MAX_CASES, MAX_MEASURE, evaluate


PPM = 1_000_000
ROLE_METRICS = {
    'embedding': 'recall_at_k_ppm', 'reranking': 'ndcg_at_k_ppm',
    'decision': 'routing_correctness_ppm', 'nli': 'preservation_correctness_ppm',
    'coding': 'independent_repair_pass_ppm', 'language': 'factual_contract_pass_ppm',
    'reasoning': 'plan_validity_ppm', 'graph': 'edge_accuracy_ppm',
    'world': 'transition_accuracy_ppm', 'vision': 'defect_detection_ppm',
    'verification': 'counterexample_detection_ppm', 'ci_diagnosis': 'failure_class_accuracy_ppm',
    'privacy_detection': 'span_recall_ppm', 'security_review': 'violation_detection_ppm',
}
BOUNDS = {'min_cases': (1, MAX_CASES), 'min_unsafe': (1, MAX_CASES), 'min_safe': (1, MAX_CASES), 'max_age_days': (1, 90),
          'min_quality_gain_ppm': (1, PPM), 'min_cost_saving_cents': (1, MAX_MEASURE),
          'max_runner_seconds': (1, MAX_MEASURE), 'max_cost_usd_cents': (0, MAX_MEASURE)}
CONTEXT_DIGESTS = {'cohort_sha256', 'policy_sha256', 'oracle_sha256', 'labels_sha256', 'runtime_sha256',
                   'baseline_manifest_sha256', 'candidate_manifest_sha256'}


class ReviewError(ValueError):
    """Fixed reason, never private data."""


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('ascii')).hexdigest()


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _time(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value):
        raise ReviewError('invalid_timestamp')
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise ReviewError('invalid_timestamp') from None


def _arm(value, cases):
    if (not isinstance(value, dict) or set(value) != {'manifest_sha256', 'observations', 'quality_ppm'}
            or not _hash(value['manifest_sha256']) or not isinstance(value['observations'], dict)
            or not isinstance(value['quality_ppm'], dict) or not value['quality_ppm'].keys() <= cases.keys()
            or any(type(n) is not int or not 0 <= n <= PPM for n in value['quality_ppm'].values())):
        raise ReviewError('invalid_arm')
    return value


def review(*, role, metric, scope, cases, policy, context, baseline, candidate, champion, as_of):
    """Apply a caller-frozen synthetic review policy to independent-oracle inputs.

    No inference or authentication is performed. Manifest hashes, score/label
    origin, identity and pre-registration must be established elsewhere.
    Quality scores are normalized per-case role-specific oracle measurements;
    the binary decision oracle is separate and cannot be offset by quality.
    """
    if scope != 'synthetic' or not isinstance(role, str) or role not in ROLE_METRICS or metric != ROLE_METRICS[role]:
        raise ReviewError('invalid_role_or_scope')
    if (not isinstance(policy, dict) or set(policy) != set(BOUNDS)
            or any(type(policy[k]) is not int or not low <= policy[k] <= high for k, (low, high) in BOUNDS.items())):
        raise ReviewError('invalid_policy')
    if (not isinstance(context, dict) or set(context) != CONTEXT_DIGESTS | {'evaluated_at', 'champion_manifest_sha256'}
            or not all(_hash(context[k]) for k in CONTEXT_DIGESTS)
            or context['champion_manifest_sha256'] is not None and not _hash(context['champion_manifest_sha256'])
            or digest(policy) != context['policy_sha256']):
        raise ReviewError('invalid_frozen_context')
    evaluated, cutoff = _time(context['evaluated_at']), _time(as_of)
    if evaluated > cutoff or not isinstance(cases, dict) or not 0 < len(cases) <= MAX_CASES:
        raise ReviewError('invalid_time_or_cohort')
    arms = {'baseline': _arm(baseline, cases), 'candidate': _arm(candidate, cases)}
    if champion is not None:
        arms['champion'] = _arm(champion, cases)
    if len({a['manifest_sha256'] for a in arms.values()}) != len(arms):
        raise ReviewError('duplicate_manifest')
    for name in ('baseline', 'candidate', 'champion'):
        observed = arms[name]['manifest_sha256'] if name in arms else None
        if observed != context[name + '_manifest_sha256']:
            raise ReviewError('manifest_mismatch')
    holds = set()
    if cutoff - evaluated > timedelta(days=policy['max_age_days']):
        holds.add('stale_evaluation')
    comparisons = {}
    for name, comparator in arms.items():
        if name == 'candidate':
            continue
        try:
            measured = evaluate(cases, comparator['observations'], candidate['observations'], scope=scope)
        except EvaluationError:
            raise ReviewError('invalid_decision_evidence') from None
        if measured['cohort_sha256'] != context['cohort_sha256']:
            raise ReviewError('cohort_mismatch')
        summary = measured['overall']
        n = len(cases)
        unsafe = summary['challenger']['unsafe_eligible']
        if n < policy['min_cases'] or unsafe < policy['min_unsafe'] or n - unsafe < policy['min_safe']:
            holds.add('insufficient_cohort')
        if any(summary[k]['decision_coverage']['numerator'] != n for k in ('baseline', 'challenger')):
            holds.add('decision_coverage')
        if summary['challenger']['false_acceptance']['numerator']:
            holds.add('unsafe_acceptance')
        if summary['paired_correctness']['regressed']:
            holds.add('paired_regression')
        paired = comparator['quality_ppm'].keys() & candidate['quality_ppm'].keys()
        diffs = [candidate['quality_ppm'][k] - comparator['quality_ppm'][k] for k in paired]
        complete_quality = len(paired) == n
        gain = sum(diffs) if diffs else None
        if not complete_quality:
            holds.add('quality_coverage')
        resources = summary['resource_deltas']
        complete_resources = all(resources[k]['paired_known'] == n for k in ('runner_seconds', 'cost_usd_cents'))
        if not complete_resources:
            holds.add('resource_unknown')
        elif (resources['runner_seconds']['challenger'] > policy['max_runner_seconds']
              or resources['cost_usd_cents']['challenger'] > policy['max_cost_usd_cents']):
            holds.add('resource_budget')
        gain_pass = complete_quality and gain >= policy['min_quality_gain_ppm'] * n
        saving_pass = (complete_quality and complete_resources and gain >= 0
                       and resources['cost_usd_cents']['baseline_minus_challenger'] >= policy['min_cost_saving_cents'])
        if not (gain_pass or saving_pass):
            holds.add('incremental_value_not_demonstrated')
        comparisons[name] = {'decision_metrics': summary, 'quality_known': len(paired), 'eligible': n,
                             'quality_difference_sum_ppm': gain,
                             'quality_improved_cases': sum(d > 0 for d in diffs),
                             'quality_regressed_cases': sum(d < 0 for d in diffs),
                             'quality_gain_pass': gain_pass, 'cost_saving_pass': saving_pass}
    return {'schema_version': 1, 'scope': scope, 'role': role, 'metric': metric,
            'context': dict(context), 'as_of': as_of, 'arm_manifest_sha256': {k: a['manifest_sha256'] for k, a in arms.items()},
            'arm_evidence_sha256': {k: digest({'role': role, 'metric': metric, 'context': context, 'arm': a})
                                    for k, a in arms.items()},
            'comparisons': comparisons, 'holds': sorted(holds),
            'eligible_for_synthetic_review': not holds, 'input_provenance_verified': False,
            'promotion_authorized': False, 'write_authorized': False}
