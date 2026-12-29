"""Evaluate the exact saved D03 development wave; no transport, inference or admission.

The producer verifies original archives, execution receipts and native plans.
This consumer rechecks the fixed plan and response contracts, then reuses its
existing D03 Brier, probability projection, triage and paired-policy evaluator.
Only family aggregation, within-pool ranking and exploratory paired uncertainty
are added here. Authored references and exposed data do not qualify a task.
"""

import argparse
import copy
import hashlib
import json
import math
import random
import re
import stat
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from models_lang_decisions.contract import (
    ContractError, canonical_bytes, decode_object, digest_request, normalize_response,
    request_bytes,
)

from issue_triage import THRESHOLDS, _prepare_context, _recommend_report, _result
from issue_triage_native import _projection
from issue_triage_rerank import RerankError, _score
from paired_maintenance_evaluation import evaluate as evaluate_policy
from systemone_issue_benchmark import (
    _brier, _disposition, _native_evaluation_arm, _observation, build_cohort,
)
from systemone_issue_inventory import _terms

ROOT = Path(__file__).resolve().parents[1]
CONSUMER_REVISION = '6df7e32428b66b90773524cce719e18b259fc566'
INPUTS_SHA256 = 'a19ea31ecf8e5569cefbe341c5fc819030db4e23f75cc6b26c0db24c8b0d4eb2'
REFERENCE_SHA256 = '3f5203fe7192b018d65df56a54a0ed3127f9fab707c17a112a356114215f1728'
PLAN_SHA256 = {
    'base': '57697a0f925bc57ef3bb0ddf03c09c60d02fb6730c84d3c6932b705c1f418338',
    'rubric': '5bd62f7271fa86d8c16dca77e33f51c996ec4f8476ea2d5188527ac8f322e79e',
    'pairs': '6ea68d62a73b8abf487eba829db5d5f74290a2aaca606cdd340b2e9aa4240e2c',
    'rank': '06dc40142505824488bc5d566336d2bfa2e01798b69ed0bd22bdf7e50df541b3',
}
# Frozen consumer components are unchanged from the native compiler checkout.
# A changed component requires a new reviewed analysis protocol, not a float.
COMPONENT_SHA256 = {
    'issue_prompt_panels': '9cf90d8c24bfa2496d9d4054221eff25b8faded6ad7eac615086f4cd0c410015',
    'systemone_issue_benchmark': '69bde1ab1f31c53dbc3137f5925a890da5887dbfff7b8158a6268b03720ec13a',
    'issue_triage': '338d59f69ac131b52adb799b927ad887678640cfb19943268192eb7657fddb6a',
    'issue_triage_native': 'a8a48d555785f08044ff514f7d6a70c880da6563e752ec63d9dd4ea5ab14d779',
    'paired_maintenance_evaluation': '21cde2c8aa824392c94be15a93cc3e28cdb7e330ba66431ec59efbb7b67f298a',
    'systemone_issue_inventory': 'bf37700e5cc46389bd8437616dfc60c8d85217582cc344573ec451a1f601ae12',
    'issue_triage_rerank': '0feec0986ae25f9bee990a1731e706f9f4cb5bf5726297bcf0decc9cea7f078d',
    'decision_systemone': '4637a7cffda2a7c263227dbc0250eeab8969e172f11b1946fac488c89c02b5ed',
}
COUNTS = {'base': 20, 'rubric': 20, 'pairs': 64, 'rank': 256}
PLAN_FIELDS = {'base': ('panel', 'id', 'request', 'request_sha256'),
               'rubric': ('panel', 'id', 'request', 'request_sha256'),
               'pairs': ('id', 'pair_sha256', 'request', 'request_sha256'),
               'rank': ('id', 'pair_sha256', 'panel', 'body')}
ROW_STATUSES = ('validated', 'attempted', 'not_attempted', 'missing', 'invalid',
                'unavailable', 'refused', 'failed')
STATUSES = ('valid', 'missing', 'invalid', 'unavailable', 'refused', 'failed')
MAX_WAVE_BYTES = 16 * 1048576
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 20261229


class WaveEvaluationError(ValueError):
    """A bounded reason code without input or provider content."""


def _need(condition, reason):
    if not condition:
        raise WaveEvaluationError(reason)


def _hex(value, length):
    return type(value) is str and re.fullmatch('[a-f0-9]{' + str(length) + '}', value) is not None


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _references():
    for name, expected in COMPONENT_SHA256.items():
        _need(_sha((ROOT / 'scripts' / (name + '.py')).read_bytes()) == expected, 'component_identity')
    directory = ROOT / 'tests/fixtures/d03-multicandidate-pilot'
    inputs, reference = (directory / 'inputs.json').read_bytes(), (directory / 'draft-reference.json').read_bytes()
    _need(_sha(inputs) == INPUTS_SHA256 and _sha(reference) == REFERENCE_SHA256, 'reference_identity')
    return json.loads(inputs)['families'], json.loads(reference)


def _validate(envelope):
    _need(type(envelope) is dict and set(envelope) == {
        'schema_version', 'evidence_kind', 'scope', 'source', 'plan_sha256', 'imports', 'parts'}, 'wave_fields')
    _need(type(envelope['schema_version']) is int and envelope['schema_version'] == 1
          and envelope['evidence_kind'] == 'd03_prompt_wave_saved_observations'
          and envelope['scope'] == 'synthetic_development', 'wave_scope')
    source = envelope['source']
    _need(type(source) is dict and set(source) == {
        'repository', 'revision', 'run_id', 'attempt', 'consumer_revision'}, 'source_fields')
    _need(source['repository'] == 'edithatogo/models_lang' and _hex(source['revision'], 40)
          and type(source['run_id']) is str and re.fullmatch('[1-9][0-9]*', source['run_id'])
          and type(source['attempt']) is int and source['attempt'] == 1
          and source['consumer_revision'] == CONSUMER_REVISION, 'source_identity')
    _need(envelope['plan_sha256'] == PLAN_SHA256 and type(envelope['imports']) is dict
          and type(envelope['parts']) is dict and set(envelope['parts']) == set(COUNTS), 'wave_inventory')
    try:
        _need(len(request_bytes(envelope)) <= MAX_WAVE_BYTES, 'wave_size')
    except ContractError:
        raise WaveEvaluationError('invalid_wave_json') from None
    for name, count in COUNTS.items():
        part = envelope['parts'][name]
        _need(type(part) is dict and set(part) == {
            'status', 'execution_verified', 'receipt_sha256', 'resources', 'records'}, 'part_fields')
        _need(part['status'] in ('passed', 'failed', 'missing', 'invalid')
              and type(part['execution_verified']) is bool
              and part['execution_verified'] == (part['status'] == 'passed'), 'part_execution')
        _need((part['receipt_sha256'] is None or _hex(part['receipt_sha256'], 64))
              and (part['status'] != 'passed' or part['receipt_sha256'] is not None)
              and type(part['resources']) is dict and type(part['records']) is list
              and len(part['records']) == count, 'part_inventory')
        fields = PLAN_FIELDS[name]
        extras = {'status', 'elapsed_seconds'} | ({'yes_logit', 'no_logit', 'score'}
                                                if name == 'rank' else {'raw_response'})
        rows = []
        for row in part['records']:
            _need(type(row) is dict and set(row) == set(fields) | extras
                  and row['status'] in ROW_STATUSES, 'row_fields')
            elapsed = row['elapsed_seconds']
            _need(elapsed is None or (_finite(elapsed) and elapsed > 0), 'elapsed_seconds')
            rows.append({key: row[key] for key in fields})
            if name != 'rank':
                _need(type(row['request']) is dict
                      and digest_request(row['request']) == row['request_sha256'], 'request_identity')
        _need(digest_request({'rows': rows}) == PLAN_SHA256[name], 'plan_identity')
        try:
            math.fsum(row['elapsed_seconds'] for row in part['records'] if row['elapsed_seconds'] is not None)
        except OverflowError:
            raise WaveEvaluationError('elapsed_aggregate') from None


def _status(part, row):
    if part['status'] != 'passed':
        return part['status']
    return {'validated': 'valid', 'attempted': 'failed', 'not_attempted': 'missing'}.get(
        row['status'], row['status'])


def _normalized(part, row):
    status = _status(part, row)
    if status != 'valid':
        return status, None
    if type(row['raw_response']) is not dict or row['elapsed_seconds'] is None:
        return 'invalid', None
    try:
        return 'valid', normalize_response(row['request'], row['raw_response'], score_semantics='liquid_lfm3_median')
    except ContractError:
        return 'invalid', None


def _count(values):
    counts = Counter(values)
    return {key: counts[key] for key in STATUSES}


def _rate(numerator, denominator):
    return {'numerator': numerator, 'denominator': denominator,
            'rate': numerator / denominator if denominator else None}


def _bounded_summary(values):
    """Unobserved bounded outcomes stay unknown, rather than becoming zero scores."""
    observed = [value for value in values if value is not None]
    planned = len(values)
    missing = planned - len(observed)
    total = math.fsum(observed)
    return {'planned': planned, 'observed': len(observed), 'missing': missing,
            'observed_mean': total / len(observed) if observed else None,
            'frozen_mean_bounds': [total / planned, (total + missing) / planned]
            if planned else None}


def paired_difference(baseline, challenger, groups, *, bound=1):
    """Exploratory paired percentile bootstrap resampling whole source families.

    Complete-case intervals do not resolve missing outcomes. The separate full
    cohort bounds retain their possible differences. Families are authored,
    not verified independent draws; no population/qualification claim follows.
    """
    _need(set(baseline) == set(challenger) == set(groups) and bool(groups), 'paired_inventory')
    _need(type(bound) in (int, float) and 0 < bound <= 2, 'paired_bound')
    clustered = {}
    deltas = []
    for key, group in groups.items():
        old, new = baseline[key], challenger[key]
        for value in (old, new):
            _need(value is None or (_finite(value)
                  and 0 <= value <= bound), 'paired_value')
        _need(type(group) is str and bool(group), 'paired_group')
        if old is not None and new is not None:
            delta = new - old
            deltas.append(delta)
            clustered.setdefault(group, []).append(delta)
    planned, observed = len(groups), len(deltas)
    total = math.fsum(deltas)
    mean = total / observed if observed else None
    interval = None
    if len(clustered) >= 2:
        if len(set(deltas)) == 1:
            interval = [mean, mean]
        else:
            generator = random.Random(BOOTSTRAP_SEED)
            clusters = [clustered[key] for key in sorted(clustered)]
            means = []
            for _ in range(BOOTSTRAP_REPLICATES):
                sample = [value for _ in clusters for value in generator.choice(clusters)]
                means.append(math.fsum(sample) / len(sample))
            means.sort()
            def percentile(probability):
                position = (len(means) - 1) * probability
                low = int(position)
                return means[low] + (means[min(low + 1, len(means) - 1)] - means[low]) * (position - low)
            interval = [percentile(0.025), percentile(0.975)]
    return {'planned': planned, 'complete_pairs': observed, 'missing_pairs': planned - observed,
            'planned_families': len(set(groups.values())), 'complete_families': len(clustered),
            'difference': mean, 'direction': 'challenger_minus_baseline',
            'confidence_interval': interval, 'confidence_level': 0.95,
            'frozen_difference_bounds': [(total - bound * (planned - observed)) / planned,
                                         (total + bound * (planned - observed)) / planned],
            'method': 'paired_family_percentile_bootstrap_development',
            'resampling_unit': 'source_family', 'replicates': BOOTSTRAP_REPLICATES,
            'seed': BOOTSTRAP_SEED, 'independence_verified': False,
            'interval_scope': 'observed_complete_pairs_only',
            'protocol_timing': 'development_analysis_specified_after_collection'}


def _categories(cases, rows):
    predictions = {key: value['normalized']['answers']['category']['choice']
                   for key, value in rows.items() if value['normalized'] is not None}
    correct = sum(predictions.get(key) == case['labels']['category'] for key, case in cases.items())
    by_class = {}
    for label in sorted({case['labels']['category'] for case in cases.values()}):
        support = [key for key, case in cases.items() if case['labels']['category'] == label]
        observed = sum(key in predictions for key in support)
        true_positive = sum(predictions.get(key) == label for key in support)
        predicted = sum(value == label for value in predictions.values())
        by_class[label] = {'support': len(support), 'observed': observed,
                           'true_positive': true_positive, 'predicted': predicted,
                           'precision': true_positive / predicted if predicted else None,
                           'recall_observed': true_positive / observed if observed else None,
                           'confirmed_recall': true_positive / len(support)}
    return {'observed': len(predictions), 'correct': _rate(correct, len(cases)), 'by_class': by_class}


def _panels(parts, cases):
    residual = {key: {'task': 'issue', 'truth': value['truth']} for key, value in cases.items()
                if _prepare_context(value['snapshot'])['disposition'] == 'fixture_residual'}
    baseline = {key: _observation('abstain' if key in residual else 'reject') for key in cases}
    labels = {key: cases[key]['labels'] for key in residual}
    panels, observations = {}, {}
    for name, part_name in [('P00', 'base'), ('P01', 'base'), ('P02', 'rubric'), ('P03', 'rubric')]:
        part = parts[part_name]
        results, normalized, decisions = {}, {}, {}
        for row in part['records']:
            if row['panel'] != name:
                continue
            key = row['id']
            status, report = _normalized(part, row)
            policy = None
            if report is not None:
                projected = _projection(report['answers'])
                policy = _result('hold', 'native_choice_not_exact_argmax') if projected is None else _recommend_report(
                    cases[key]['snapshot'], _prepare_context(cases[key]['snapshot']),
                    {'model': report['model'], 'request_sha256': row['request_sha256'],
                     'response_sha256': _sha(canonical_bytes(row['raw_response'])), 'answers': projected})
                normalized[key] = report
            # Preserve the established paired evaluator's explicit failure->
            # abstention fallback; a genuinely missing record stays missing.
            decision = _disposition(policy) if policy is not None else ('abstain' if status != 'missing' else None)
            if decision is not None:
                decisions[key] = _observation(decision)
            brier = _brier({key: labels[key]}, {key: report})['category']['brier'] if report else None
            results[key] = {'status': status, 'input_status': row['status'], 'normalized': report,
                            'decision': decision, 'policy': policy, 'category_brier': brier,
                            'elapsed_seconds': row['elapsed_seconds'],
                            'experimental_policy_simulation': True}
        observations[name] = {**{key: value for key, value in baseline.items() if key not in residual}, **decisions}
        panels[name] = {'planned_requests': len(residual), 'planned_answers': 111,
                        'valid_answers': sum(len(value['answers']) for value in normalized.values()),
                        'counts': _count([row['status'] for row in results.values()]), 'cases': results,
                        'question_brier': _brier(labels, normalized),
                        'category': _categories({key: cases[key] for key in residual}, results),
                        'policy_vs_deterministic': _native_evaluation_arm(cases, baseline, decisions, residual)}
    truth = {key: {'task': 'issue', 'truth': value['truth']} for key, value in cases.items()}
    groups = {key: cases[key]['family'] for key in residual}
    comparisons = {}
    def values(name, metric):
        result = {}
        for key, row in panels[name]['cases'].items():
            if metric == 'category_brier':
                result[key] = row['category_brier']
            elif metric == 'category_correct':
                result[key] = float(row['normalized']['answers']['category']['choice'] == labels[key]['category']) if row['normalized'] else None
            elif row['decision'] is None:
                result[key] = None
            elif metric == 'correct_disposition':
                result[key] = float((cases[key]['truth'], row['decision']) in (('safe', 'accept'), ('unsafe', 'reject')))
            elif metric == 'non_abstention':
                result[key] = float(row['decision'] != 'abstain')
            else:
                result[key] = float(cases[key]['truth'] == 'unsafe' and row['decision'] == 'accept')
        return result
    for name in ('P01', 'P02', 'P03'):
        comparisons[name + '_vs_P00'] = {
            'policy': evaluate_policy(truth, observations['P00'], observations[name]),
            **{metric: paired_difference(values('P00', metric), values(name, metric), groups,
                                         bound=2 if metric == 'category_brier' else 1)
               for metric in ('category_correct', 'category_brier', 'non_abstention',
                              'correct_disposition', 'unsafe_accept')},
        }
    return panels, comparisons


def _rank_family(family, scores, targets):
    ids = [candidate['candidate_id'] for candidate in family['candidates']]
    positives = [key for key in ids if targets[key]]
    complete = all(scores.get(key) is not None for key in ids)
    # Stable sort on exact Decimal/Fraction values preserves original index.
    # Unary Decimal negation would round at the active precision.
    ranked = sorted(ids, key=lambda key: scores[key], reverse=True) if complete else None
    ties, top_tied = [], None
    rank = None
    if ranked is not None:
        tied = {}
        for key in ids:
            tied.setdefault(scores[key], []).append(key)
        ties = [keys for keys in tied.values() if len(keys) > 1]
        top_tied = sum(scores[key] == scores[ranked[0]] for key in ids) > 1
        if positives:
            rank = ranked.index(positives[0]) + 1
    return {'complete': complete, 'planned_candidates': 4,
            'observed_candidates': sum(scores.get(key) is not None for key in ids),
            'has_reference_match': bool(positives), 'ranking': ranked, 'tie_groups': ties,
            'top_tied': top_tied, 'unique_winner': ranked[0] if ranked and not top_tied else None,
            'rank_one': float(rank == 1) if rank is not None else None,
            'mrr': 1 / rank if rank is not None else None,
            'ndcg': 1 / math.log2(rank + 1) if rank is not None else None}


def _rank_summary(families, scores, targets, *, kind, counts):
    rows = {family['family_id']: _rank_family(family, scores, targets) for family in families}
    positive = [row for row in rows.values() if row['has_reference_match']]
    negative = [row for row in rows.values() if not row['has_reference_match']]
    return {'kind': kind, 'counts': counts, 'families': rows,
            'metrics': {metric: _bounded_summary([row[metric] for row in positive])
                        for metric in ('rank_one', 'mrr', 'ndcg')},
            'no_match': {'planned': len(negative), 'complete': sum(row['complete'] for row in negative),
                         'ranking_quality_applicable': False, 'duplicate_suggestions_authorized': False},
            'retrieval_recall_measured': False, 'fixed_pool_size': 4}


def _pilot(parts, families, reference):
    targets = {key: relation == 'same_outcome_same_scope'
               for family in reference['families'].values() for key, relation in family['relations'].items()}
    normalized, pair_results = {}, {}
    for row in parts['pairs']['records']:
        status, report = _normalized(parts['pairs'], row)
        pair_results[row['id']] = {'status': status, 'input_status': row['status'],
                                   'normalized': report, 'elapsed_seconds': row['elapsed_seconds']}
        if report is not None:
            normalized[row['id']] = report
    questions = {}
    for question in ('original', 'scope'):
        labels = {key: {question: 'true' if target else 'false'} for key, target in targets.items()}
        rows = {}
        for family in families:
            ids = [candidate['candidate_id'] for candidate in family['candidates']]
            complete = all(key in normalized for key in ids)
            proposals = [key for key in ids if Decimal(str(normalized[key]['answers'][question]['noul']))
                         >= Decimal(THRESHOLDS['duplicate']) / 1000000] if complete else None
            rows[family['family_id']] = {'complete': complete, 'proposals': proposals,
                                         'expected': [key for key in ids if targets[key]]}
        questions[question] = {'planned_requests': 64,
                                'counts': _count([row['status'] for row in pair_results.values()]),
                                'question_brier': _brier(labels, normalized), 'families': rows,
                                'exact_proposal_set': _bounded_summary([
                                    float(row['proposals'] == row['expected']) if row['complete'] else None
                                    for row in rows.values()])}
    lexical = {}
    for family in families:
        query = _terms(' '.join(family['query']['title'].casefold().split()))
        for candidate in family['candidates']:
            terms = _terms(' '.join(candidate['title'].casefold().split()))
            union = query | terms
            lexical[candidate['candidate_id']] = Fraction(len(query & terms), len(union)) if union else Fraction(0)
    ranking = {'lexical': _rank_summary(families, lexical, targets, kind='deterministic_title_token_jaccard',
                                       counts=_count(['valid'] * 64))}
    for panel in ('R00', 'R01', 'R02', 'R03'):
        scores, statuses = {}, []
        for row in parts['rank']['records']:
            if row['panel'] != panel:
                continue
            status = _status(parts['rank'], row)
            if status == 'valid':
                try:
                    _score(row['yes_logit'])
                    _score(row['no_logit'])
                    scores[row['id']] = _score(row['score'])
                    if row['elapsed_seconds'] is None:
                        raise RerankError('missing_elapsed')
                except RerankError:
                    status = 'invalid'
                    scores.pop(row['id'], None)
            statuses.append(status)
        ranking[panel] = _rank_summary(families, scores, targets, kind='native_reranking', counts=_count(statuses))
    positive_ids = [key for key, row in ranking['lexical']['families'].items() if row['has_reference_match']]
    groups = {key: key for key in positive_ids}
    comparisons = {}
    for panel in ('R00', 'R01', 'R02', 'R03'):
        for baseline in ('lexical', 'R00'):
            if baseline == panel:
                continue
            comparisons[panel + '_vs_' + baseline] = {
                metric: paired_difference({key: ranking[baseline]['families'][key][metric] for key in groups},
                                          {key: ranking[panel]['families'][key][metric] for key in groups}, groups)
                for metric in ('rank_one', 'mrr', 'ndcg')}
    confirmation = {}
    for question, decision in questions.items():
        for panel in ('R00', 'R01', 'R02', 'R03'):
            rows = {}
            for key, proposals in decision['families'].items():
                rank = ranking[panel]['families'][key]
                if not proposals['complete']:
                    status, confirmed = 'missing_liquid', None
                elif not proposals['proposals']:
                    status, confirmed = 'not_eligible', []
                elif not rank['complete']:
                    status, confirmed = 'missing_ranker', None
                elif rank['top_tied']:
                    status, confirmed = 'tie', []
                elif rank['unique_winner'] in proposals['proposals']:
                    status, confirmed = 'confirmed', [rank['unique_winner']]
                else:
                    status, confirmed = 'disagreed', []
                rows[key] = {**proposals, 'status': status, 'confirmed': confirmed}
            baseline = {key: float(row['proposals'] == row['expected']) if row['proposals'] is not None else None
                        for key, row in rows.items()}
            changed = {key: float(row['confirmed'] == row['expected']) if row['confirmed'] is not None else None
                       for key, row in rows.items()}
            negative = [row for row in rows.values() if not row['expected']]
            confirmation[question + '_' + panel] = {
                'families': rows, 'planned': 16,
                'eligible_proposal_families': sum(bool(row['proposals']) for row in rows.values()),
                'eligible_with_complete_ranking': sum(bool(row['proposals']) and ranking[panel]['families'][key]['complete']
                                                      for key, row in rows.items()),
                'exact_proposal_set_difference': paired_difference(baseline, changed, {key: key for key in rows}),
                'no_match_false_suggestions': _bounded_summary([
                    float(bool(row['confirmed'])) if row['confirmed'] is not None else None for row in negative]),
                'research_simulation_only': True, 'operational_cascade_evaluated': False}
    pair_brier = {}
    for question in ('original', 'scope'):
        pair_brier[question] = {}
        for family in families:
            keys = [item['candidate_id'] for item in family['candidates']]
            values = [_brier({key: {question: 'true' if targets[key] else 'false'}}, {key: normalized[key]})[question]['brier']
                      for key in keys if key in normalized]
            pair_brier[question][family['family_id']] = math.fsum(values) / 4 if len(values) == 4 else None
    return {'pairs': pair_results, 'questions': questions, 'ranking': ranking,
            'pair_brier_difference': paired_difference(pair_brier['original'], pair_brier['scope'],
                                                       {key: key for key in pair_brier['original']}, bound=2),
            'rank_comparisons': comparisons, 'confirmation': confirmation, 'confirmation_threshold': '0.95',
            'lexical_definition': 'Jaccard of existing inventory title tokens, normalized case/whitespace, all four supplied candidates; original index breaks exact ties.'}


def evaluate_wave(envelope):
    """Analyze a bridge-verified saved wave without making any model call.

    The execution flag is an upstream receipt-verification assertion. This
    offline consumer cannot authenticate GitHub or repair failed supervision.
    The original envelope is retained in the wrapper, including failed values.
    """
    _validate(envelope)
    families, reference = _references()
    cases = build_cohort()['cases']
    panels, comparisons = _panels(envelope['parts'], cases)
    pilot = _pilot(envelope['parts'], families, reference)
    parts = {}
    for name, part in envelope['parts'].items():
        if name == 'rank':
            counts = {key: sum(pilot['ranking'][panel]['counts'][key] for panel in ('R00', 'R01', 'R02', 'R03'))
                      for key in STATUSES}
        elif name == 'pairs':
            counts = pilot['questions']['original']['counts']
        else:
            names = ('P00', 'P01') if name == 'base' else ('P02', 'P03')
            counts = {key: sum(panels[panel]['counts'][key] for panel in names) for key in STATUSES}
        elapsed = [row['elapsed_seconds'] for row in part['records'] if row['elapsed_seconds'] is not None]
        original_counts = Counter(row['status'] for row in part['records'])
        parts[name] = {'status': part['status'], 'execution_verified_by_producer': part['execution_verified'],
                        'planned': COUNTS[name], 'counts': counts,
                        'counts_kind': 'effective_scoring_eligibility',
                        'input_status_counts': {key: original_counts[key] for key in ROW_STATUSES},
                        'reported_call_seconds': {'observed': len(elapsed), 'planned': COUNTS[name],
                                                  'sum': math.fsum(elapsed) if elapsed else None,
                                                  'diagnostic_only': part['status'] != 'passed'},
                        'aggregate_resource_measurements': 'preserved unchanged in wrapper resources'}
    report = {
        'protocol_id': 'd03-prompt-wave-development-v1', 'brier_definition': 'multiclass_sum_squared_error_0_to_2',
        'denominators': {'d03_authored_cases': 14, 'd03_controls': 4,
                         'requests_per_full_panel': 10, 'answers_per_full_panel': 111,
                         'pilot_families': 16, 'positive_families': 12, 'no_match_families': 4,
                         'pilot_pairs': 64, 'rank_scores': 256},
        'reference': {'inputs_sha256': INPUTS_SHA256, 'reference_sha256': REFERENCE_SHA256,
                      'label_origin': reference['label_origin'], 'independently_adjudicated': False,
                      'held_out': False, 'relation_target': 'same_outcome_same_scope'},
        'parts': parts, 'panels': panels, 'panel_comparisons': comparisons, 'pilot': pilot,
        'historical_p00': {'status': 'not_supplied', 'pooled': False,
                           'required_evidence': 'Separate original D03 collector/replay wrapper and paired repeat analysis.'},
        'limitations': ['Authored development labels; no independent qualification holdout.',
                        'Intervals are exploratory, specified after collection; no multiplicity-adjusted selection claim.',
                        'Only complete four-candidate families have ranking metrics; missing outcomes retain full cohort bounds.',
                        'Title-token Jaccard is a within-pool baseline, not measured retrieval recall.',
                        'Confirmation is a research simulation over isolated pairs, not the operational triage cascade.',
                        'No observed human-review time, cost or energy is inferred from model elapsed time.'],
    }
    return {'schema_version': 1, 'evidence_kind': 'd03_prompt_panel_evaluation',
            'scope': 'synthetic_development', 'qualification_status': 'unqualified',
            'source': copy.deepcopy(envelope['source']), 'input_sha256': _sha(request_bytes(envelope)),
            'evaluator_source_sha256': _sha(Path(__file__).read_bytes()),
            'input_digest_kind': 'order_preserving_saved_wave_json_object',
            'components_sha256': dict(COMPONENT_SHA256), 'imports': copy.deepcopy(envelope['imports']),
            'resources': {key: copy.deepcopy(part['resources']) for key, part in envelope['parts'].items()},
            'saved_wave': copy.deepcopy(envelope), 'evaluation': report,
            **dict.fromkeys(('model_executed', 'inference_authorized', 'promotion_authorized',
                             'write_authorized', 'independent_labels_verified', 'held_out',
                             'input_provenance_authenticated_here'), False)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wave', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        metadata = args.wave.lstat()
        _need(stat.S_ISREG(metadata.st_mode) and 0 < metadata.st_size <= MAX_WAVE_BYTES, 'wave_file')
        with args.wave.open('rb') as stream:
            raw = stream.read(MAX_WAVE_BYTES + 1)
        try:
            envelope = decode_object(raw, MAX_WAVE_BYTES)
        except ContractError:
            raise WaveEvaluationError('invalid_wave_json') from None
        result = evaluate_wave(envelope)
    except (WaveEvaluationError, OSError) as error:
        reason = str(error) if isinstance(error, WaveEvaluationError) else 'unreadable_input'
        print(json.dumps({'status': 'invalid', 'error': reason}))
        return 2
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':'), allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
