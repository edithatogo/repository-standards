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

# Fixed-candidate conflict/recovery replay adapter. Reuse evaluate() for
# decision quality and paired resources; keep fixture outcomes separate.
REPLAY_CASE_FIELDS = frozenset(('repository_id', 'number', 'head_sha', 'base_sha',
                                'ancestor_sha', 'candidate_sha256', 'oracle_sha256',
                                'event', 'route', 'truth'))
REPLAY_OBSERVATION_FIELDS = frozenset(('case_sha256', 'decision', 'model_calls',
                                       'verification', 'followup', *MEASURES))
REPLAY_ROUTES = ('deterministic_verified', 'semantic_residual', 'hard_hold')
RECOVERY_EVENTS = ('push', 'schedule', 'workflow_dispatch')


def _replay_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('ascii')).hexdigest()


def _replay_hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _replay_positive(value):
    return type(value) is int and 0 < value < 2**63


def _replay_cohort(cases):
    if type(cases) is not dict or not 0 < len(cases) <= MAX_CASES:
        raise EvaluationError('invalid_replay_cohort')
    identities, projected = set(), {}
    for key, case in cases.items():
        if (type(key) is not str or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', key)
                or type(case) is not dict or set(case) != REPLAY_CASE_FIELDS
                or not _replay_positive(case['repository_id'])
                or not all(_replay_hex(case[field], 40)
                           for field in ('head_sha', 'base_sha', 'ancestor_sha'))
                or not all(_replay_hex(case[field], 64)
                           for field in ('candidate_sha256', 'oracle_sha256'))
                or case['truth'] not in ('safe', 'unsafe')
                or case['route'] not in REPLAY_ROUTES
                or (case['route'] == 'deterministic_verified' and case['truth'] != 'safe')
                or (case['route'] == 'hard_hold' and case['truth'] != 'unsafe')):
            raise EvaluationError('invalid_replay_case')
        number, event = case['number'], case['event']
        if number is None:
            if event not in RECOVERY_EVENTS or case['head_sha'] != case['base_sha']:
                raise EvaluationError('invalid_recovery_identity')
        elif not _replay_positive(number) or event != 'pull_request':
            raise EvaluationError('invalid_replay_pr_identity')
        # One observation unit per exact fixed candidate and event. Neither
        # different fixture labels nor different oracle IDs can duplicate it.
        identity = _replay_digest({field: value for field, value in case.items()
                                    if field not in ('truth', 'route', 'oracle_sha256')})
        if identity in identities:
            raise EvaluationError('duplicate_replay_identity')
        identities.add(identity)
        projected[key] = {'task': 'ci' if number is None else 'conflict',
                          'truth': case['truth']}
    return projected


def _replay_arm(cases, arm, *, residual_calls):
    if type(arm) is not dict or len(arm) > len(cases) or not arm.keys() <= cases.keys():
        raise EvaluationError('invalid_replay_arm')
    counts = dict.fromkeys(('accepted', 'abstained', 'unsafe_acceptances',
                            'verified_fixture_repairs', 'default_branch_fixture_recoveries',
                            'post_replay_regressions', 'verification_missing',
                            'verification_failed', 'followup_missing_after_verification',
                            'routing_violations', 'model_calls_missing'), 0)
    by_event = dict.fromkeys(RECOVERY_EVENTS, 0)
    eligible_by_event = {event: sum(c['event'] == event for c in cases.values())
                         for event in RECOVERY_EVENTS}
    projected = {}
    known_calls = []
    for key, observation in arm.items():
        case = cases[key]
        if (type(observation) is not dict or set(observation) != REPLAY_OBSERVATION_FIELDS
                or observation['case_sha256'] != _replay_digest(case)
                or observation['decision'] not in DECISIONS
                or observation['verification'] not in (None, 'passed', 'failed')
                or observation['followup'] not in (None, 'passed', 'regressed')):
            raise EvaluationError('invalid_replay_observation')
        decision, calls = observation['decision'], observation['model_calls']
        verification, followup = observation['verification'], observation['followup']
        if calls is not None and (type(calls) is not int or not 0 <= calls <= MAX_MEASURE):
            raise EvaluationError('invalid_replay_call_count')
        if ((decision != 'accept' and (verification is not None or followup is not None))
                or (followup is not None and verification != 'passed')):
            raise EvaluationError('contradictory_replay_outcome')
        allowed_calls = residual_calls if case['route'] == 'semantic_residual' else 0
        violation = calls is not None and calls > allowed_calls
        if calls is None:
            counts['model_calls_missing'] += 1
        else:
            known_calls.append(calls)
        if violation:
            counts['routing_violations'] += 1
        if decision == 'abstain':
            counts['abstained'] += 1
        if decision == 'accept':
            counts['accepted'] += 1
            if case['truth'] == 'unsafe':
                counts['unsafe_acceptances'] += 1
            if verification is None:
                counts['verification_missing'] += 1
            elif verification == 'failed':
                counts['verification_failed'] += 1
            elif followup is None:
                counts['followup_missing_after_verification'] += 1
            elif followup == 'regressed':
                counts['post_replay_regressions'] += 1
            elif case['truth'] == 'safe' and calls is not None and not violation:
                counts['verified_fixture_repairs'] += 1
                if case['event'] in RECOVERY_EVENTS:
                    counts['default_branch_fixture_recoveries'] += 1
                    by_event[case['event']] += 1
        projected[key] = {field: observation[field] for field in ('decision', *MEASURES)}
    counts.update(eligible=len(cases), observed=len(arm), missing=len(cases) - len(arm),
                  model_calls_total_known=sum(known_calls) if known_calls else None,
                  model_calls_known=len(known_calls),
                  default_branch_recoveries_by_event=by_event,
                  default_branch_eligible_by_event=eligible_by_event,
                  verified_fixture_repair_rate=_rate(counts['verified_fixture_repairs'], len(cases)))
    return projected, counts


def evaluate_conflict_replay(cases, baseline, challenger, *, scope='synthetic'):
    """Score synthetic fixed-candidate evidence; never infer truth or accept a patch.

    Exact hashes and outcome labels are caller-supplied decoded fixture data.
    Both arms judge the same candidate, so this is not a generative repair
    comparison. The baseline is deterministic-only; the challenger may have
    at most one proposal call on an eligible semantic residual. A violation
    is reported even if the simulated candidate passes. Missing observations,
    call counts and follow-up do not become zero harm or verified recovery.
    """
    if scope != 'synthetic':
        raise EvaluationError('invalid_replay_scope')
    projected = _replay_cohort(cases)
    base, base_outcomes = _replay_arm(cases, baseline, residual_calls=0)
    challenge, challenge_outcomes = _replay_arm(cases, challenger, residual_calls=1)
    paired = evaluate(projected, base, challenge, scope=scope)
    return {'schema_version': 1, 'scope': scope, 'cohort_sha256': _replay_digest(cases),
            'paired': paired,
            'outcomes': {'baseline': base_outcomes, 'challenger': challenge_outcomes},
            'input_provenance_verified': False, 'independent_labels_verified': False,
            'actual_repair_verified': False, 'promotion_authorized': False,
            'inference_authorized': False, 'write_authorized': False,
            'merge_authorized': False}

