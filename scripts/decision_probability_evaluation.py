"""Offline binary probability diagnostics; never admits or executes a model."""

from paired_maintenance_evaluation import EvaluationError, MEASURES, evaluate

PPM = 1_000_000
THRESHOLDS = (500000, 750000, 900000, 950000)
STATUSES = ('ok', 'invalid', 'unavailable', 'refused')


class ProbabilityError(ValueError):
    """Fixed reason code, never provider content."""


def _arm(cases, observations):
    if type(observations) is not dict or not observations.keys() <= cases.keys():
        raise ProbabilityError('invalid_observations')
    counts = dict.fromkeys((*STATUSES, 'missing'), 0)
    counts['missing'] = len(cases) - len(observations)
    scores = {}
    for key, row in observations.items():
        if type(row) is not dict or row.get('status') not in STATUSES:
            raise ProbabilityError('invalid_status')
        status = row['status']
        if status == 'ok':
            p = row.get('p_safe_ppm')
            if set(row) != {'status', 'p_safe_ppm'} or type(p) is not int or not 0 <= p <= PPM:
                raise ProbabilityError('invalid_probability')
            scores[key] = p
        elif set(row) != {'status'}:
            raise ProbabilityError('invalid_failure')
        counts[status] += 1
    return scores, counts


def _brier(cases, scores, keys):
    if not keys:
        return None
    squared = sum((scores[k] - PPM * (cases[k]['truth'] == 'safe')) ** 2 for k in keys)
    return squared / (len(keys) * PPM ** 2)


def _reliability(cases, scores):
    bins = []
    for i in range(5):
        lower, upper = i * 200000, (i + 1) * 200000
        keys = [k for k, p in scores.items() if lower <= p < upper or i == 4 and p == PPM]
        n = len(keys)
        bins.append({'lower_ppm': lower, 'upper_ppm': upper, 'count': n,
                     'observed_safe': sum(cases[k]['truth'] == 'safe' for k in keys),
                     'mean_p_safe': sum(scores[k] for k in keys) / (n * PPM) if n else None})
    return bins


def _decisions(scores, threshold):
    observations = {}
    for key, p in scores.items():
        decision = ('accept' if p > PPM // 2 and p >= threshold else
                    'reject' if p < PPM // 2 and p <= PPM - threshold else 'abstain')
        observations[key] = {'decision': decision, **dict.fromkeys(MEASURES)}
    return observations


def compare(cases, baseline, challenger, *, scope='synthetic'):
    """Compare caller-normalized binary safe probabilities on a frozen cohort.

    Conversion from provider distributions, identity, independent labels and
    resource/usage receipts remain external gates. PPM values are not evidence
    of calibration; no thresholds are selected or promoted by this function.
    """
    try:
        frozen = evaluate(cases, {}, {}, scope=scope)
    except EvaluationError:
        raise ProbabilityError('invalid_scope_or_cohort') from None
    old, old_counts = _arm(cases, baseline)
    new, new_counts = _arm(cases, challenger)
    common = old.keys() & new.keys()
    return {'schema_version': 1, 'scope': scope, 'cohort_sha256': frozen['cohort_sha256'],
            'baseline': {'counts': old_counts, 'brier': _brier(cases, old, old.keys()),
                         'reliability': _reliability(cases, old)},
            'challenger': {'counts': new_counts, 'brier': _brier(cases, new, new.keys()),
                           'reliability': _reliability(cases, new)},
            'paired_brier': {'baseline': _brier(cases, old, common),
                             'challenger': _brier(cases, new, common),
                             'paired_known': len(common), 'eligible': len(cases)},
            'thresholds': {str(t): evaluate(cases, _decisions(old, t), _decisions(new, t), scope=scope)
                           for t in THRESHOLDS},
            'input_provenance_verified': False, 'promotion_authorized': False,
            'write_authorized': False}
