"""Partition-isolated native-probability calibration; advisory evidence only.

Callers supply rows bound to a frozen dataset and native response importer. This
module checks statistical contracts, not provider authenticity or model rights.
It never changes operational thresholds or converts reranker scores to category
probabilities. Fitting and threshold choice use calibration rows exclusively.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

METHOD_MIN_GROUPS = {'temperature': 20, 'logistic': 40, 'isotonic': 100}
STATUSES = ('ok', 'missing', 'invalid', 'unavailable', 'refused', 'abstain')
SCORE_KINDS = ('native_binary_probability', 'native_categorical_probability')
EPSILON = 1e-12


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _probabilities(value):
    _need(type(value) is dict and 2 <= len(value) <= 64, 'probability_domain')
    _need(all(type(k) is str and k for k in value), 'probability_domain')
    _need(all(_finite(v) and 0 <= v <= 1 for v in value.values()), 'invalid_probability')
    _need(abs(math.fsum(value.values()) - 1) <= 1e-6, 'probability_normalization')
    return {k: float(value[k]) for k in sorted(value)}


def _rows(rows, partition=None):
    _need(type(rows) is list and 0 < len(rows) <= 2000, 'row_inventory')
    ids, groups, inputs, input_families, valid = set(), {}, {}, {}, []
    domain = None
    for row in rows:
        _need(type(row) is dict, 'row_contract')
        _need({'case_id', 'family_id', 'partition', 'input_sha256', 'label',
               'status', 'probabilities'} <= set(row), 'row_contract')
        _need(all(type(row[k]) is str and row[k] for k in
                  ('case_id', 'family_id', 'input_sha256')), 'row_identity')
        _need(row['case_id'] not in ids, 'duplicate_case')
        ids.add(row['case_id'])
        _need(len(row['input_sha256']) == 64 and all(c in '0123456789abcdef'
                  for c in row['input_sha256']), 'input_identity')
        _need(row['partition'] in ('development', 'calibration', 'holdout'), 'partition')
        if partition is not None:
            _need(row['partition'] == partition, 'calibration_partition' if partition == 'calibration'
                  else 'evaluation_partition')
        for seen, key in ((groups, row['family_id']), (inputs, row['input_sha256'])):
            _need(key not in seen or seen[key] == row['partition'], 'partition_leakage')
            seen[key] = row['partition']
        _need(row['input_sha256'] not in input_families or
              input_families[row['input_sha256']] == row['family_id'], 'duplicate_input_family')
        input_families[row['input_sha256']] = row['family_id']
        _need(row['status'] in STATUSES, 'response_status')
        _need(type(row.get('policy_eligible', True)) is bool, 'policy_eligibility')
        if row['status'] == 'ok':
            probabilities = _probabilities(row['probabilities'])
            _need(row['label'] is None or
                  (type(row['label']) is str and row['label'] in probabilities), 'reference_domain')
            _need(domain is None or domain == tuple(probabilities), 'mixed_probability_domains')
            domain = tuple(probabilities)
            valid.append(row)
        else:
            _need(row['probabilities'] is None, 'failed_response_probability')
    return valid


def _weights(rows):
    groups = Counter(row['family_id'] for row in rows)
    return [1 / (len(groups) * groups[row['family_id']]) for row in rows]


def _loss(rows, weights, transform):
    return math.fsum(w * -math.log(max(EPSILON, transform(row['probabilities'])[row['label']]))
                     for row, w in zip(rows, weights))


def _temperature(probabilities, temperature):
    logs = {k: math.log(max(EPSILON, p)) / temperature for k, p in probabilities.items()}
    maximum = max(logs.values())
    values = {k: math.exp(p - maximum) for k, p in logs.items()}
    total = math.fsum(values.values())
    return {k: v / total for k, v in values.items()}


def _sigmoid(value):
    return 1 / (1 + math.exp(-value)) if value >= 0 else math.exp(value) / (1 + math.exp(value))


def _logit(value):
    value = min(1 - EPSILON, max(EPSILON, value))
    return math.log(value / (1 - value))


def _transform(probabilities, method, parameters, labels):
    if method == 'temperature':
        return _temperature(probabilities, parameters['temperature'])
    positive = labels[1]
    probability = probabilities[positive]
    if method == 'logistic':
        score = _sigmoid(parameters['slope'] * _logit(probability) + parameters['intercept'])
    else:
        blocks = parameters['blocks']
        score = blocks[-1]['value']
        for block in blocks:
            if probability <= block['upper']:
                score = block['value']
                break
    return {labels[0]: 1 - score, positive: score}


def _fit_temperature(rows, weights):
    # A bounded one-dimensional search; its limits are retained in the artifact.
    low, high = math.log(.05), math.log(20)
    for _ in range(80):
        a, b = low + (high - low) / 3, high - (high - low) / 3
        losses = [_loss(rows, weights, lambda p, t=math.exp(v): _temperature(p, t)) for v in (a, b)]
        if losses[0] <= losses[1]:
            high = b
        else:
            low = a
    temperature = math.exp((low + high) / 2)
    if _loss(rows, weights, lambda p: _temperature(p, temperature)) > _loss(rows, weights, lambda p: p):
        temperature = 1.0
    return {'temperature': temperature, 'search_bounds': [.05, 20]}


def _fit_logistic(rows, weights, labels):
    positive = labels[1]
    xs = [_logit(row['probabilities'][positive]) for row in rows]
    ys = [int(row['label'] == positive) for row in rows]
    def gradients(slope, intercept):
        residuals = [w * (_sigmoid(slope * x + intercept) - y)
                     for x, y, w in zip(xs, ys, weights)]
        return math.fsum(r * x for r, x in zip(residuals, xs)), math.fsum(residuals)

    def intercept_at(slope):
        low, high = -50., 50.
        if gradients(slope, low)[1] >= 0:
            return low
        if gradients(slope, high)[1] <= 0:
            return high
        for _ in range(64):
            middle = (low + high) / 2
            if gradients(slope, middle)[1] > 0:
                high = middle
            else:
                low = middle
        return (low + high) / 2

    # Profile the convex objective over its free intercept, including boundaries.
    low, high = 0., 50.
    if gradients(low, intercept_at(low))[0] >= 0:
        a = low
    elif gradients(high, intercept_at(high))[0] <= 0:
        a = high
    else:
        for _ in range(64):
            middle = (low + high) / 2
            if gradients(middle, intercept_at(middle))[0] > 0:
                high = middle
            else:
                low = middle
        a = (low + high) / 2
    b = intercept_at(a)
    ga, gb = gradients(a, b)
    def projected_gradient(value, gradient, lower, upper):
        if value == lower:
            return max(0., -gradient)
        if value == upper:
            return max(0., gradient)
        return abs(gradient)
    residual = max(projected_gradient(a, ga, 0, 50), projected_gradient(b, gb, -50, 50))
    _need(residual <= 1e-8, 'logistic_fit_not_converged')
    return {'slope': a, 'intercept': b, 'monotone': True,
            'optimizer': 'bounded_profile_bisection', 'kkt_residual': residual}


def _fit_isotonic(rows, weights, labels):
    positive = labels[1]
    ties = {}
    for row, weight in zip(rows, weights):
        p = row['probabilities'][positive]
        pair = ties.setdefault(p, [0., 0.])
        pair[0] += weight * int(row['label'] == positive)
        pair[1] += weight
    blocks = []
    for p, (total, weight) in sorted(ties.items()):
        blocks.append([p, total, weight])
        while len(blocks) > 1 and blocks[-2][1] / blocks[-2][2] > blocks[-1][1] / blocks[-1][2]:
            right = blocks.pop()
            left = blocks.pop()
            blocks.append([right[0], left[1] + right[1], left[2] + right[2]])
    return {'blocks': [{'upper': p, 'value': total / weight} for p, total, weight in blocks],
            'interpolation': 'right_closed_step_with_constant_extrapolation'}


def fit(rows, method, identity):
    """Fit only calibration data. Minimum counts are engineering holds, not power claims."""
    _need(type(method) is str and method in METHOD_MIN_GROUPS, 'calibration_method')
    _need(type(identity) is dict and identity.get('score_kind') in SCORE_KINDS,
          'native_probability_required')
    _need(all(type(identity.get(k)) is str and identity[k] for k in
              ('model', 'checkpoint', 'runtime', 'prompt_sha256', 'task')), 'model_prompt_identity')
    _need(len(identity['prompt_sha256']) == 64
          and all(c in '0123456789abcdef' for c in identity['prompt_sha256']), 'model_prompt_identity')
    valid = [row for row in _rows(rows, 'calibration') if row['label'] is not None]
    groups = {row['family_id'] for row in valid}
    _need(len(groups) >= METHOD_MIN_GROUPS[method], 'insufficient_calibration_groups')
    labels = sorted(valid[0]['probabilities'])
    if identity['score_kind'] == 'native_binary_probability' or method in ('logistic', 'isotonic'):
        _need(len(labels) == 2, 'binary_calibration_required')
    class_groups = {label: len({row['family_id'] for row in valid if row['label'] == label}) for label in labels}
    minimum = {'temperature': 1, 'logistic': 10, 'isotonic': 20}[method]
    _need(all(count >= minimum for count in class_groups.values()), 'calibration_class_support')
    weights = _weights(valid)
    if method == 'temperature':
        parameters = _fit_temperature(valid, weights)
    elif method == 'logistic':
        parameters = _fit_logistic(valid, weights, labels)
    else:
        parameters = _fit_isotonic(valid, weights, labels)
    result = {'schema_version': 1, 'method': method, 'identity': identity, 'labels': labels,
              'parameters': parameters, 'calibration_rows_sha256': _digest(rows),
              'fit_case_ids': sorted(row['case_id'] for row in rows),
              'fit_family_ids': sorted({row['family_id'] for row in rows}),
              'fit_input_sha256': sorted({row['input_sha256'] for row in rows}),
              'planned_cases': len(rows), 'valid_labeled_cases': len(valid), 'effective_groups': len(groups),
              'class_group_counts': class_groups, 'weighting': 'equal_family_then_equal_case',
              'calibration_loss_before': _loss(valid, weights, lambda p: p),
              'calibration_loss_after': _loss(valid, weights, lambda p: _transform(p, method, parameters, labels)),
              'probability_floor_for_log_loss': EPSILON, 'fit_partition': 'calibration',
              'qualification_status': 'experimental', 'provenance_authenticated': False,
              'operational_policy_change_authorized': False}
    return {**result, 'artifact_sha256': _digest(result)}


def _artifact(artifact):
    fields = set(('schema_version method identity labels parameters calibration_rows_sha256 '
                  'fit_case_ids fit_family_ids fit_input_sha256 planned_cases valid_labeled_cases '
                  'effective_groups class_group_counts weighting calibration_loss_before calibration_loss_after '
                  'probability_floor_for_log_loss fit_partition qualification_status provenance_authenticated '
                  'operational_policy_change_authorized artifact_sha256').split())
    _need(type(artifact) is dict and set(artifact) == fields, 'artifact_contract')
    try:
        digest = _digest({k: v for k, v in artifact.items() if k != 'artifact_sha256'})
    except (ValueError, TypeError, OverflowError):
        raise ValueError('artifact_identity') from None
    _need(artifact['artifact_sha256'] == digest, 'artifact_identity')
    _need(artifact.get('operational_policy_change_authorized') is False
          and artifact.get('fit_partition') == 'calibration'
          and artifact.get('provenance_authenticated') is False
          and artifact.get('qualification_status') == 'experimental', 'artifact_authority')
    identity = artifact['identity']
    _need(type(artifact.get('method')) is str and artifact['method'] in METHOD_MIN_GROUPS and
          type(identity) is dict and identity.get('score_kind') in SCORE_KINDS
          and all(type(identity.get(k)) is str and identity[k] for k in
                  ('model', 'checkpoint', 'runtime', 'prompt_sha256', 'task')), 'artifact_contract')
    labels = artifact['labels']
    _need(type(labels) is list and 2 <= len(labels) <= 64
          and all(type(label) is str and label for label in labels)
          and labels == sorted(set(labels)), 'artifact_domain')
    _need(type(artifact['schema_version']) is int and artifact['schema_version'] == 1
          and artifact['weighting'] == 'equal_family_then_equal_case'
          and artifact['probability_floor_for_log_loss'] == EPSILON, 'artifact_contract')
    for key in ('fit_case_ids', 'fit_family_ids', 'fit_input_sha256'):
        values = artifact[key]
        _need(type(values) is list and 0 < len(values) <= 2000
              and all(type(value) is str and value for value in values)
              and values == sorted(set(values)), 'artifact_population')
    for value in [artifact['calibration_rows_sha256'], identity['prompt_sha256'], *artifact['fit_input_sha256']]:
        _need(type(value) is str and len(value) == 64
              and all(c in '0123456789abcdef' for c in value), 'artifact_digest')
    _need(all(type(artifact[key]) is int and 0 < artifact[key] <= 2000 for key in
              ('planned_cases', 'valid_labeled_cases', 'effective_groups'))
          and len(artifact['fit_case_ids']) == artifact['planned_cases']
          and artifact['effective_groups'] <= artifact['valid_labeled_cases'] <= artifact['planned_cases']
          and artifact['effective_groups'] <= len(artifact['fit_family_ids'])
          and artifact['effective_groups'] >= METHOD_MIN_GROUPS[artifact['method']], 'artifact_population')
    class_counts = artifact['class_group_counts']
    minimum = {'temperature': 1, 'logistic': 10, 'isotonic': 20}[artifact['method']]
    _need(type(class_counts) is dict and set(class_counts) == set(labels)
          and all(type(value) is int and minimum <= value <= artifact['effective_groups']
                  for value in class_counts.values()), 'artifact_class_support')
    _need(all(_finite(artifact[key]) and artifact[key] >= 0 for key in
              ('calibration_loss_before', 'calibration_loss_after')), 'artifact_loss')
    parameters, method = artifact.get('parameters'), artifact['method']
    _need(type(parameters) is dict, 'artifact_parameters')
    if identity['score_kind'] == 'native_binary_probability' or method in ('logistic', 'isotonic'):
        _need(len(labels) == 2, 'artifact_domain')
    if method == 'temperature':
        value = parameters.get('temperature')
        _need(_finite(value) and .05 <= value <= 20, 'artifact_parameters')
    elif method == 'logistic':
        slope, intercept = parameters.get('slope'), parameters.get('intercept')
        _need(_finite(slope) and 0 <= slope <= 50 and _finite(intercept)
              and -50 <= intercept <= 50 and parameters.get('monotone') is True
              and parameters.get('optimizer') == 'bounded_profile_bisection'
              and _finite(parameters.get('kkt_residual'))
              and 0 <= parameters['kkt_residual'] <= 1e-8, 'artifact_parameters')
    else:
        blocks = parameters.get('blocks')
        _need(type(blocks) is list and 0 < len(blocks) <= 2000, 'artifact_parameters')
        previous_upper, previous_value = -1, -1
        for block in blocks:
            _need(type(block) is dict and set(block) == {'upper', 'value'}, 'artifact_parameters')
            upper, value = block['upper'], block['value']
            _need(_finite(upper) and 0 <= upper <= 1 and upper > previous_upper
                  and _finite(value) and 0 <= value <= 1 and value >= previous_value, 'artifact_parameters')
            previous_upper, previous_value = upper, value


def apply(probabilities, artifact):
    _artifact(artifact)
    values = _probabilities(probabilities)
    _need(sorted(values) == artifact['labels'], 'probability_domain')
    return _transform(values, artifact['method'], artifact['parameters'], artifact['labels'])


def _wilson(errors, total):
    if not total:
        return None
    p, z = errors / total, 1.959963984540054
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    width = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [max(0., center - width), min(1., center + width)]


def _report(rows, artifact, thresholds):
    _need(type(thresholds) in (list, tuple) and 0 < len(thresholds) <= 64, 'threshold_inventory')
    valid = _rows(rows)
    _need(all(row['label'] is not None for row in valid), 'risk_reference_required')
    predictions = {}
    for row in valid:
        p = apply(row['probabilities'], artifact)
        best = max(p, key=lambda label: (p[label], label))
        if sum(value == p[best] for value in p.values()) > 1:
            best = None
        predictions[row['case_id']] = (best, max(p.values()), p)
    curves = []
    for threshold in thresholds:
        _need(_finite(threshold) and 0 <= threshold <= 1.01, 'threshold')
        accepted = [row for row in valid if row.get('policy_eligible', True)
                    and predictions[row['case_id']][0] is not None
                    and predictions[row['case_id']][1] >= threshold]
        errors = sum(predictions[row['case_id']][0] != row['label'] for row in accepted)
        group_errors = {}
        for row in accepted:
            group_errors.setdefault(row['family_id'], []).append(predictions[row['case_id']][0] != row['label'])
        # A family with any accepted error is a conservative failure for screening.
        failed_groups = sum(any(values) for values in group_errors.values())
        interval = _wilson(failed_groups, len(group_errors))
        curves.append({'threshold': threshold, 'accepted_cases': len(accepted), 'wrong_accepted_cases': errors,
                       'review_cases': len(rows) - len(accepted), 'coverage': len(accepted) / len(rows),
                       'selective_risk': errors / len(accepted) if accepted else None,
                       'accepted_families': len(group_errors), 'families_with_any_error': failed_groups,
                       'risk_interval_95': interval,
                       'interval_estimand': 'fraction_of_accepted_families_with_any_error',
                       'interval_method': 'Wilson_95_descriptive_not_simultaneous_or_iid_verified'})
    labeled = [row for row in valid if row['label'] is not None]
    brier = [math.fsum((p - int(k == row['label'])) ** 2 for k, p in predictions[row['case_id']][2].items()) for row in labeled]
    log_loss = [-math.log(max(EPSILON, predictions[row['case_id']][2][row['label']])) for row in labeled]
    return {'partition': rows[0]['partition'],
            'planned_cases': len(rows), 'planned_families': len({row['family_id'] for row in rows}),
            'counts': {status: sum(row['status'] == status for row in rows) for status in STATUSES},
            'probability_metric_denominator': len(labeled),
            'multiclass_brier_0_2': math.fsum(brier) / len(brier) if brier else None,
            'log_loss': math.fsum(log_loss) / len(log_loss) if log_loss else None,
            'tie_policy': 'abstain_on_equal_maximum_probability',
            'risk_coverage': curves, 'calibration_artifact_sha256': artifact['artifact_sha256'],
            'observations_sha256': _digest(rows), 'provenance_authenticated': False,
            'task_qualified': False, 'operational_policy_change_authorized': False}


def evaluate(rows, artifact, *, thresholds):
    """Evaluate a preselected artifact/threshold grid on disjoint evaluation rows."""
    _artifact(artifact)
    _rows(rows)
    for field, stored in (('case_id', 'fit_case_ids'), ('family_id', 'fit_family_ids'),
                          ('input_sha256', 'fit_input_sha256')):
        _need(not ({row[field] for row in rows} & set(artifact[stored])), 'fit_evaluation_overlap')
    _need(all(row['partition'] in ('development', 'holdout') for row in rows), 'evaluation_partition')
    _need(len({row['partition'] for row in rows}) == 1, 'mixed_evaluation_partitions')
    return _report(rows, artifact, thresholds)


def select_threshold(rows, artifact, *, wrong_accept_cost, review_cost, max_risk):
    """Exploratory calibration-partition choice; never a received policy change."""
    _artifact(artifact)
    _rows(rows, 'calibration')
    _need(_digest(rows) == artifact['calibration_rows_sha256'], 'calibration_binding')
    _need(all(_finite(v) and v >= 0 for v in (wrong_accept_cost, review_cost))
          and wrong_accept_cost > review_cost and _finite(max_risk) and 0 <= max_risk < 1, 'error_costs')
    report = _report(rows, artifact, [i / 100 for i in range(50, 101)] + [1.01])
    candidates = []
    for point in report['risk_coverage']:
        point['expected_cost_per_planned_case'] = (point['wrong_accepted_cases'] * wrong_accept_cost
                                                  + point['review_cases'] * review_cost) / len(rows)
        if point['accepted_cases'] == 0 or point['risk_interval_95'][1] <= max_risk:
            candidates.append(point)
    chosen = min(candidates, key=lambda point: (point['expected_cost_per_planned_case'], -point['threshold']))
    return {**report, 'selected_threshold': chosen['threshold'],
            'error_costs': {'wrong_accept': wrong_accept_cost, 'review': review_cost},
            'maximum_family_risk_upper': max_risk,
            'selection_scope': 'calibration_only_adaptive_exploration_requires_heldout_confirmation'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('fit', 'evaluate'))
    parser.add_argument('--rows', type=Path, required=True)
    parser.add_argument('--identity', type=Path)
    parser.add_argument('--method', choices=tuple(METHOD_MIN_GROUPS), default='temperature')
    parser.add_argument('--artifact', type=Path)
    parser.add_argument('--threshold', action='append', type=float)
    args = parser.parse_args(argv)
    try:
        rows = json.loads(args.rows.read_bytes())
        if args.command == 'fit':
            _need(args.identity is not None, 'identity_required')
            result = fit(rows, args.method, json.loads(args.identity.read_bytes()))
        else:
            _need(args.artifact is not None and args.threshold, 'frozen_artifact_and_threshold_required')
            result = evaluate(rows, json.loads(args.artifact.read_bytes()), thresholds=args.threshold)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    except (ValueError, OSError) as error:
        parser.exit(2, f'calibration: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
