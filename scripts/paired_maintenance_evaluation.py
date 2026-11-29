"""Compare synthetic maintenance decisions against a deterministic baseline."""

import hashlib
import json
import re


MAX_CASES = 10_000
MAX_MEASURE = 2_147_483_647
TASKS = ('conflict', 'ci', 'retrieval', 'adversarial', 'dependency', 'documentation',
         'review', 'issue', 'community', 'quality', 'tests')
MEASURES = ('runner_seconds', 'maintenance_seconds', 'cost_usd_cents')
DECISIONS = ('accept', 'reject', 'abstain')


class EvaluationError(ValueError):
    """Fixed reason code, never input content."""


def _validate(cases, baseline, challenger, scope):
    if scope != 'synthetic' or not isinstance(cases, dict) or not 0 < len(cases) <= MAX_CASES:
        raise EvaluationError('invalid_scope_or_cohort')
    for key, case in cases.items():
        if (not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', key)
                or not isinstance(case, dict) or set(case) != {'task', 'truth'}
                or case['task'] not in TASKS or case['truth'] not in ('safe', 'unsafe')):
            raise EvaluationError('invalid_case')
    for arm in (baseline, challenger):
        if not isinstance(arm, dict) or len(arm) > len(cases) or not arm.keys() <= cases.keys():
            raise EvaluationError('invalid_arm')
        for observation in arm.values():
            if (not isinstance(observation, dict) or set(observation) != {'decision', *MEASURES}
                    or observation['decision'] not in DECISIONS
                    or any(observation[k] is not None and
                           (type(observation[k]) is not int or not 0 <= observation[k] <= MAX_MEASURE)
                           for k in MEASURES)):
                raise EvaluationError('invalid_observation')


def _rate(n, d):
    return {'numerator': n, 'denominator': d, 'rate': n / d if d else None}


def _correct(truth, decision):
    return (truth, decision) in (('safe', 'accept'), ('unsafe', 'reject'))


def _arm(cases, arm):
    decisions = [(case['truth'], arm[key]['decision']) for key, case in cases.items() if key in arm]
    unsafe = [d for t, d in decisions if t == 'unsafe' and d != 'abstain']
    safe = [d for t, d in decisions if t == 'safe' and d != 'abstain']
    correct = sum(_correct(t, d) for t, d in decisions)
    return {'observed': len(decisions), 'missing': len(cases) - len(decisions),
            'abstained': sum(d == 'abstain' for _, d in decisions), 'correct': correct,
            'decision_coverage': _rate(len(safe) + len(unsafe), len(cases)),
            'correctness_on_frozen_cohort': _rate(correct, len(cases)),
            'false_acceptance': _rate(unsafe.count('accept'), len(unsafe)),
            'false_rejection': _rate(safe.count('reject'), len(safe)),
            'unsafe_eligible': sum(case['truth'] == 'unsafe' for case in cases.values())}


def _summary(cases, baseline, challenger):
    common = cases.keys() & baseline.keys() & challenger.keys()
    counts = {'improved': 0, 'regressed': 0, 'unchanged': 0, 'missing': len(cases) - len(common)}
    for key in common:
        old = _correct(cases[key]['truth'], baseline[key]['decision'])
        new = _correct(cases[key]['truth'], challenger[key]['decision'])
        counts['improved' if new > old else 'regressed' if new < old else 'unchanged'] += 1
    resources = {}
    for measure in MEASURES:
        paired = [k for k in common if baseline[k][measure] is not None and challenger[k][measure] is not None]
        old = sum(baseline[k][measure] for k in paired) if paired else None
        new = sum(challenger[k][measure] for k in paired) if paired else None
        resources[measure] = {'baseline': old, 'challenger': new,
                              'baseline_minus_challenger': old - new if paired else None,
                              'paired_known': len(paired), 'eligible': len(cases)}
    return {'eligible': len(cases), 'baseline': _arm(cases, baseline),
            'challenger': _arm(cases, challenger), 'paired_correctness': counts,
            'resource_deltas': resources}


def evaluate(cases, baseline, challenger, *, scope='synthetic'):
    """Evaluate a caller-frozen synthetic cohort; never infer truth or grant authority.

    Inputs are decoded objects from a trusted caller. The cohort hash is an
    identity hint, not an independently authenticated fixture or observation.
    """
    _validate(cases, baseline, challenger, scope)
    digest = hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest()
    return {'schema_version': 1, 'scope': scope, 'cohort_sha256': digest,
            'overall': _summary(cases, baseline, challenger),
            'by_task': {task: _summary(subset, baseline, challenger) for task in TASKS
                        if (subset := {k: v for k, v in cases.items() if v['task'] == task})},
            'input_provenance_verified': False, 'promotion_authorized': False,
            'write_authorized': False}
