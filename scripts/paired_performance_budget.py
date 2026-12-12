"""Advisory paired latency-budget evaluation; measurement and authority are external."""

import math
import re


MAX_PAIRS = 256
MAX_NS = 10**15
FIELDS = {'pair_id', 'baseline_context', 'candidate_context', 'baseline_ns',
          'candidate_ns', 'stable', 'oracle_match'}


def _digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _signal(count, n):
    # Exact one-sided sign test at 0.025 per direction, counting ties as
    # non-evidence. Pair independence and pre-registration are caller duties.
    return 40 * sum(math.comb(n, k) for k in range(count, n + 1)) <= 2**n


def evaluate_budget(pairs, *, context_sha256, budget_basis_points, expected_pairs):
    """Compare paired, stable latency summaries in one declared hardware stratum.

    A context digest binds hardware, runtime, dependencies, workload and protocol.
    Unique opaque pair IDs represent separate predeclared independent matched
    runner blocks; digests and stability/oracle flags are not authenticated here.
    No cross-hardware normalization, acceptance or deployment decision is made.
    """
    if (not _digest(context_sha256) or type(budget_basis_points) is not int
            or not 0 <= budget_basis_points <= 10000
            or type(expected_pairs) is not int or not 1 <= expected_pairs <= MAX_PAIRS):
        raise ValueError('invalid_performance_budget')
    if not isinstance(pairs, list) or len(pairs) > expected_pairs:
        raise ValueError('invalid_performance_cohort')
    seen = set()
    above = below = ties = unusable = 0
    for row in pairs:
        if (not isinstance(row, dict) or set(row) != FIELDS
                or any(not _digest(row[k]) for k in ('pair_id', 'baseline_context',
                                                      'candidate_context'))
                or any(type(row[k]) is not int or not 0 < row[k] <= MAX_NS
                       for k in ('baseline_ns', 'candidate_ns'))
                or any(type(row[k]) is not bool for k in ('stable', 'oracle_match'))
                or row['pair_id'] in seen):
            raise ValueError('invalid_performance_pair')
        seen.add(row['pair_id'])
        if (row['baseline_context'] != context_sha256
                or row['candidate_context'] != context_sha256
                or not row['stable'] or not row['oracle_match']):
            unusable += 1
            continue
        # Integer comparisons avoid rounding around the practical threshold.
        difference = row['candidate_ns'] * 10000 - row['baseline_ns'] * (
            10000 + budget_basis_points)
        above += difference > 0
        below += difference < 0
        ties += difference == 0
    classification = 'inconclusive'
    if len(pairs) == expected_pairs and not unusable and expected_pairs >= 6:
        if _signal(above, expected_pairs):
            classification = 'regression_signal'
        elif _signal(below, expected_pairs):
            classification = 'within_budget_signal'
    return {'schema_version': 1, 'classification': classification,
            'budget_basis_points': budget_basis_points, 'expected_pairs': expected_pairs,
            'observed_pairs': len(pairs), 'usable_pairs': len(pairs) - unusable,
            'above_budget': above, 'below_budget': below, 'at_budget': ties,
            'provenance_verified': False, 'acceptance_authorized': False}
