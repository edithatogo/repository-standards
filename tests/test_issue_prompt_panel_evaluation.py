"""Authored offline test vectors, never native execution or qualification evidence."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from models_lang_decisions.contract import digest_request

import issue_prompt_panel_evaluation as evaluation
from issue_prompt_panels import RERANKER, variants, wire
from issue_triage import _prepare_context
from systemone_issue_benchmark import build_cohort


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/fixtures/d03-multicandidate-pilot'
INPUTS = json.loads((FIXTURES / 'inputs.json').read_bytes())
REFERENCE = json.loads((FIXTURES / 'draft-reference.json').read_bytes())
ALIAS = 'liquid-d1-q4-research'


def plans():
    """Compile only existing authored inputs; no saved native response is read."""
    requests = {}
    for key, case in sorted(build_cohort()['cases'].items()):
        context = _prepare_context(case['snapshot'])
        if context['disposition'] == 'fixture_residual':
            requests[key] = dict(model=ALIAS, state=context['state'], questions=context['questions'])
    output = {}
    for part, names in [('base', ('P00', 'P01')), ('rubric', ('P02', 'P03'))]:
        output[part] = []
        for name in names:
            for key, request in requests.items():
                changed = next(value for panel, _, value in variants(request) if panel == name)
                output[part].append(dict(panel=name, id=key, request=changed,
                                         request_sha256=digest_request(changed)))
    sample = requests['semantic_duplicate']
    questions = {'original': sample['questions']['duplicate_0'],
                 'scope': next(value['questions']['duplicate_0']
                               for name, _, value in variants(sample) if name == 'P12')}
    template = json.loads((ROOT / 'profiles/qwen-reranker-06b-manifest.json').read_bytes())['prompt']['body_format']
    pairs, ranking = [], []
    for family in INPUTS['families']:
        query = family['query']
        for item in family['candidates']:
            document = {key: item[key] for key in ('title', 'body')}
            pair = dict(id=item['candidate_id'], pair_sha256=digest_request(dict(query=query, document=document)))
            request = dict(model=ALIAS, state=wire({**query, 'candidates': [document]}), questions=questions)
            pairs.append({**pair, 'request': request, 'request_sha256': digest_request(request)})
            for panel, instruction in RERANKER.items():
                def render(value):
                    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
                body = template.format(instruction=instruction, query=render(query), document=render(document))
                ranking.append({**pair, 'panel': panel, 'body': body})
    return {**output, 'pairs': pairs, 'rank': ranking}


def response(request, labels):
    answers = {}
    for key, question in request['questions'].items():
        kind = question['type']
        if kind == 'choice':
            choice = labels.get(key, 'other' if key.startswith('tracker_') else next(iter(question['criteria'])))
            answers[key] = {'type': kind, 'choice': choice,
                            'probabilities': {option: float(option == choice) for option in question['criteria']}}
        elif kind == 'noul':
            truth = labels.get(key, 'true' if key.startswith('complete_') else 'false')
            answers[key] = {'type': kind, 'noul': float(truth == 'true')}
        else:
            answers[key] = {'type': kind, 'score': 0,
                            'probabilities': {str(i): float(i == 0) for i in range(len(question['criteria']))}}
    return {'model': request['model'], 'answers': answers,
            'usage': {'input_tokens': 10, 'output_tokens': 0, 'total_tokens': 10}}


def wave():
    frozen = plans()
    cases = build_cohort()['cases']
    targets = {candidate: relation == 'same_outcome_same_scope'
               for family in REFERENCE['families'].values()
               for candidate, relation in family['relations'].items()}
    parts = {}
    for part, rows in frozen.items():
        records = []
        for row in rows:
            record = {**row, 'status': 'validated', 'elapsed_seconds': 0.1}
            if part == 'rank':
                score = '1' if targets[row['id']] else '0'
                record.update(yes_logit=score, no_logit='0', score=score)
            else:
                labels = cases[row['id']]['labels'] if part != 'pairs' else dict.fromkeys(
                    ('original', 'scope'), 'true' if targets[row['id']] else 'false')
                record['raw_response'] = response(row['request'], labels)
            records.append(record)
        parts[part] = {'status': 'passed', 'execution_verified': True, 'receipt_sha256': 'a' * 64,
                       'resources': {'model': {'unit_test_vector': True},
                                     'runtime': {'reported': None},
                                     'supervision': {'sampled_rss_bytes': 5, 'cgroup_peak_bytes': 9}},
                       'records': records}
    return {'schema_version': 1, 'evidence_kind': 'd03_prompt_wave_saved_observations',
            'scope': 'synthetic_development',
            'source': {'repository': 'edithatogo/models_lang', 'revision': 'b' * 40,
                       'run_id': '1', 'attempt': 1,
                       'consumer_revision': '6df7e32428b66b90773524cce719e18b259fc566'},
            'plan_sha256': {part: digest_request({'rows': rows}) for part, rows in frozen.items()},
            'imports': {'unit_test_only': True, 'original_members': []}, 'parts': parts}


class PromptPanelEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.wave = wave()

    def test_authored_plan_is_exact_frozen_native_plan(self):
        self.assertEqual(self.wave['plan_sha256'], evaluation.PLAN_SHA256)
        self.assertEqual(hashlib.sha256((FIXTURES / 'inputs.json').read_bytes()).hexdigest(),
                         'a19ea31ecf8e5569cefbe341c5fc819030db4e23f75cc6b26c0db24c8b0d4eb2')

    def test_complete_wrapper_preserves_inputs_and_denominators_without_authority(self):
        before = copy.deepcopy(self.wave)
        result = evaluation.evaluate_wave(self.wave)
        self.assertEqual(self.wave, before)
        self.assertEqual(result['saved_wave'], before)
        self.assertEqual(result['imports'], before['imports'])
        self.assertEqual(result['resources'], {key: part['resources'] for key, part in before['parts'].items()})
        self.assertEqual(result['evidence_kind'], 'd03_prompt_panel_evaluation')
        self.assertEqual(result['evaluator_source_sha256'], hashlib.sha256(
            (ROOT / 'scripts/issue_prompt_panel_evaluation.py').read_bytes()).hexdigest())
        for key in ('model_executed', 'inference_authorized', 'promotion_authorized',
                    'write_authorized', 'independent_labels_verified', 'held_out'):
            self.assertIs(result[key], False)
        report = result['evaluation']
        self.assertEqual(report['denominators'], {'d03_authored_cases': 14, 'd03_controls': 4,
                         'requests_per_full_panel': 10, 'answers_per_full_panel': 111,
                         'pilot_families': 16, 'positive_families': 12, 'no_match_families': 4,
                         'pilot_pairs': 64, 'rank_scores': 256})
        for panel in report['panels'].values():
            self.assertEqual(panel['counts']['valid'], 10)
            self.assertEqual(panel['valid_answers'], 111)
            self.assertEqual(panel['category']['correct']['denominator'], 10)
            self.assertEqual(panel['policy_vs_deterministic']['all_cases']['overall']['eligible'], 14)
        self.assertEqual(report['historical_p00']['status'], 'not_supplied')

    def test_complete_rank_outcomes_have_identical_full_cohort_bounds(self):
        rankings = evaluation.evaluate_wave(self.wave)['evaluation']['pilot']['ranking']
        for panel, ranking in rankings.items():
            for metric, summary in ranking['metrics'].items():
                with self.subTest(panel=panel, metric=metric):
                    self.assertEqual(summary['observed'], summary['planned'])
                    self.assertEqual(summary['missing'], 0)
                    self.assertEqual(summary['frozen_mean_bounds'],
                                     [summary['observed_mean'], summary['observed_mean']])

    def test_full_panels_reuse_existing_policy_projection_and_multiclass_brier(self):
        row = next(row for row in self.wave['parts']['rubric']['records']
                   if row['panel'] == 'P02' and row['id'] == 'bug_complete')
        answer = row['raw_response']['answers']['category']
        answer.update(choice='spam', probabilities={key: float(key == 'spam') for key in answer['probabilities']})
        result = evaluation.evaluate_wave(self.wave)['evaluation']['panels']['P02']
        self.assertAlmostEqual(result['question_brier']['category']['brier'], 0.2)
        self.assertEqual(result['cases']['bug_complete']['category_brier'], 2.0)
        self.assertEqual(result['cases']['bug_complete']['decision'], 'abstain')
        self.assertEqual(result['category']['correct']['numerator'], 9)
        self.assertEqual(result['category']['by_class']['bug']['support'], 2)

    def test_failed_ranker_keeps_all_256_scores_diagnostic_and_zero_admitted(self):
        part = self.wave['parts']['rank']
        part.update(status='failed', execution_verified=False)
        result = evaluation.evaluate_wave(self.wave)
        self.assertEqual(result['evaluation']['parts']['rank']['counts']['failed'], 256)
        self.assertEqual(result['saved_wave']['parts']['rank']['records'][0]['status'], 'validated')
        for panel in result['evaluation']['pilot']['ranking'].values():
            if panel['kind'] == 'native_reranking':
                self.assertEqual(panel['counts']['valid'], 0)
                self.assertEqual(panel['metrics']['mrr']['planned'], 12)
                self.assertEqual(panel['metrics']['mrr']['observed'], 0)
                self.assertIsNone(panel['metrics']['mrr']['observed_mean'])
                self.assertEqual(panel['no_match']['planned'], 4)
                self.assertEqual(panel['no_match']['complete'], 0)
        comparison = result['evaluation']['pilot']['rank_comparisons']['R00_vs_lexical']['mrr']
        self.assertEqual(comparison['complete_pairs'], 0)
        self.assertIsNone(comparison['confidence_interval'])

    def test_failed_part_reports_original_missingness_separately_from_scoring_eligibility(self):
        part = self.wave['parts']['rank']
        part.update(status='failed', execution_verified=False)
        for row, status in zip(part['records'], ('not_attempted', 'missing', 'refused', 'attempted', 'invalid')):
            row.update(status=status, elapsed_seconds=None, score=None, yes_logit=None, no_logit=None)
        result = evaluation.evaluate_wave(self.wave)['evaluation']['parts']['rank']
        self.assertEqual(result['counts_kind'], 'effective_scoring_eligibility')
        self.assertEqual(result['counts']['failed'], 256)
        self.assertEqual(result['counts']['valid'], 0)
        self.assertEqual(result['input_status_counts']['validated'], 251)
        for status in ('not_attempted', 'missing', 'refused', 'attempted', 'invalid'):
            self.assertEqual(result['input_status_counts'][status], 1)
        self.assertEqual(sum(result['input_status_counts'].values()), 256)

    def test_missing_and_failed_requests_are_not_valid_abstentions(self):
        statuses = ['not_attempted', 'attempted', 'unavailable', 'refused', 'invalid']
        for row, status in zip(self.wave['parts']['base']['records'], statuses):
            row['status'] = status
            row['raw_response'] = None
            row['elapsed_seconds'] = None
        result = evaluation.evaluate_wave(self.wave)['evaluation']['panels']['P00']
        for key in ('missing', 'failed', 'unavailable', 'refused', 'invalid'):
            self.assertEqual(result['counts'][key], 1)
        self.assertEqual(result['counts']['valid'], 5)
        # The existing consumer models explicit failures as safe abstention;
        # only absent observations are missing. Response counts stay separate.
        self.assertEqual(result['policy_vs_deterministic']['residual']['overall']['challenger']['missing'], 1)
        self.assertEqual(result['question_brier']['category']['eligible'], 10)
        self.assertEqual(result['question_brier']['category']['observed'], 5)

    def test_malformed_response_stays_in_invalid_denominator(self):
        self.wave['parts']['base']['records'][0]['raw_response'] = {'model': ALIAS, 'answers': {}}
        panel = evaluation.evaluate_wave(self.wave)['evaluation']['panels']['P00']
        self.assertEqual(panel['counts']['invalid'], 1)
        self.assertEqual(panel['counts']['valid'], 9)
        self.assertEqual(panel['question_brier']['category']['eligible'], 10)

    def test_near_argmax_keeps_native_observation_and_existing_policy_hold(self):
        row = self.wave['parts']['base']['records'][0]
        answer = row['raw_response']['answers']['category']
        winner = answer['choice']
        other = next(key for key in answer['probabilities'] if key != winner)
        answer['probabilities'] = {key: 0.0 for key in answer['probabilities']}
        answer['probabilities'].update({winner: 0.499999, other: 0.500001})
        report = evaluation.evaluate_wave(self.wave)['evaluation']['panels']['P00']['cases'][row['id']]
        self.assertEqual(report['status'], 'valid')
        self.assertEqual(report['normalized']['answers']['category']['choice'], winner)
        self.assertEqual(report['policy']['reason'], 'native_choice_not_exact_argmax')
        self.assertEqual(report['decision'], 'abstain')

    def test_invalid_score_is_not_replaced_by_other_candidate_or_arm(self):
        row = self.wave['parts']['rank']['records'][0]
        row['score'] = 'NaN'
        report = evaluation.evaluate_wave(self.wave)['evaluation']['pilot']['ranking']
        self.assertEqual(report['R00']['counts']['invalid'], 1)
        self.assertEqual(report['R00']['metrics']['mrr']['observed'], 11)
        self.assertEqual(report['R01']['metrics']['mrr']['observed'], 12)

    def test_one_missing_candidate_invalidates_whole_family_ranking(self):
        row = self.wave['parts']['rank']['records'][0]
        row.update(status='not_attempted', score=None, yes_logit=None, no_logit=None, elapsed_seconds=None)
        report = evaluation.evaluate_wave(self.wave)['evaluation']['pilot']
        arm = report['ranking']['R00']
        self.assertEqual(arm['counts']['valid'], 63)
        self.assertFalse(arm['families']['cli-example']['complete'])
        self.assertIsNone(arm['families']['cli-example']['ranking'])
        self.assertEqual(arm['metrics']['mrr']['planned'], 12)
        self.assertEqual(arm['metrics']['mrr']['observed'], 11)
        self.assertEqual(report['rank_comparisons']['R00_vs_lexical']['mrr']['complete_pairs'], 11)

    def test_rank_ties_use_original_index_and_never_confirm_proposal(self):
        for row in self.wave['parts']['rank']['records']:
            if row['panel'] == 'R00' and row['id'].startswith('config-default-'):
                row.update(score='0', yes_logit='0', no_logit='0')
        report = evaluation.evaluate_wave(self.wave)['evaluation']['pilot']
        family = report['ranking']['R00']['families']['config-default']
        self.assertEqual(family['ranking'], [f'config-default-c{i}' for i in range(1, 5)])
        self.assertTrue(family['top_tied'])
        self.assertEqual(family['mrr'], 0.5)
        confirmation = report['confirmation']['original_R00']['families']['config-default']
        self.assertEqual(confirmation['status'], 'tie')
        self.assertEqual(confirmation['confirmed'], [])

    def test_no_match_families_never_receive_rank_quality_or_implicit_suggestions(self):
        report = evaluation.evaluate_wave(self.wave)['evaluation']['pilot']
        for panel in report['ranking'].values():
            self.assertEqual(panel['no_match']['planned'], 4)
            for name in ('new-guide', 'new-metric', 'new-flag', 'new-tutorial'):
                family = panel['families'][name]
                self.assertFalse(family['has_reference_match'])
                self.assertIsNone(family['mrr'])
        confirmation = report['confirmation']['original_R00']
        self.assertEqual(confirmation['no_match_false_suggestions']['planned'], 4)
        self.assertEqual(confirmation['no_match_false_suggestions']['observed_mean'], 0.0)

    def test_confirmation_cannot_introduce_qwen_proposal_and_threshold_is_unchanged(self):
        row = self.wave['parts']['pairs']['records'][0]
        row['raw_response']['answers']['original']['noul'] = 0.94999999
        row['raw_response']['answers']['scope']['noul'] = 0.95
        report = evaluation.evaluate_wave(self.wave)['evaluation']['pilot']
        original = report['confirmation']['original_R00']['families']['cli-example']
        scope = report['confirmation']['scope_R00']['families']['cli-example']
        self.assertEqual(original['status'], 'not_eligible')
        self.assertEqual(original['confirmed'], [])
        self.assertEqual(scope['status'], 'confirmed')
        self.assertEqual(scope['confirmed'], ['cli-example-c1'])
        self.assertEqual(report['confirmation_threshold'], '0.95')

    def test_all_missing_wave_keeps_entire_denominator_and_lexical_baseline(self):
        for part in self.wave['parts'].values():
            part.update(status='missing', execution_verified=False, receipt_sha256=None)
            for row in part['records']:
                row.update(status='missing', elapsed_seconds=None)
                if 'raw_response' in row:
                    row['raw_response'] = None
                else:
                    row.update(score=None, yes_logit=None, no_logit=None)
        report = evaluation.evaluate_wave(self.wave)['evaluation']
        self.assertEqual(report['parts']['rank']['counts']['missing'], 256)
        self.assertEqual(report['panels']['P03']['counts']['missing'], 10)
        self.assertEqual(report['pilot']['ranking']['lexical']['metrics']['mrr']['observed'], 12)
        self.assertEqual(report['pilot']['ranking']['R03']['metrics']['mrr']['observed'], 0)
        self.assertEqual(report['pilot']['questions']['original']['question_brier']['original']['eligible'], 64)

    def test_family_uncertainty_never_uses_pairs_as_independent_units(self):
        result = evaluation.paired_difference({'a': 0.0, 'b': 0.0, 'c': 0.0},
                                            {'a': 1.0, 'b': 1.0, 'c': None},
                                            {'a': 'same-family', 'b': 'same-family', 'c': 'other'}, bound=1)
        self.assertEqual(result['planned'], 3)
        self.assertEqual(result['complete_pairs'], 2)
        self.assertEqual(result['complete_families'], 1)
        self.assertEqual(result['difference'], 1.0)
        self.assertIsNone(result['confidence_interval'])
        self.assertEqual(result['frozen_difference_bounds'], [1 / 3, 1.0])

    def test_bootstrap_is_deterministic_paired_and_bounded(self):
        baseline = {'a': 1.0, 'b': 0.0, 'c': 1.0}
        challenger = {'a': 0.0, 'b': 1.0, 'c': 1.0}
        groups = {key: key for key in baseline}
        first = evaluation.paired_difference(baseline, challenger, groups, bound=1)
        self.assertEqual(first, evaluation.paired_difference(baseline, challenger, groups, bound=1))
        self.assertEqual(first['difference'], 0.0)
        low, high = first['confidence_interval']
        self.assertLessEqual(-1, low)
        self.assertLessEqual(low, high)
        self.assertLessEqual(high, 1)
        self.assertEqual(first['method'], 'paired_family_percentile_bootstrap_development')

    def test_consumer_rejects_changed_source_or_inventory_not_silent_subsets(self):
        mutations = [
            lambda w: w.update(scope='holdout'),
            lambda w: w.update(schema_version=True),
            lambda w: w['source'].update(consumer_revision='c' * 40),
            lambda w: w['parts']['rank']['records'].pop(),
            lambda w: w['parts']['base']['records'][0].update(id='unknown'),
            lambda w: w['parts']['base']['records'][0]['request'].update(state='changed'),
            lambda w: w['plan_sha256'].update(rank='0' * 64),
            lambda w: w['parts']['rank'].update(execution_verified='true'),
            lambda w: w['parts']['rank'].update(receipt_sha256=None),
            lambda w: w['parts']['rank']['records'][0].update(status='success'),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                changed = copy.deepcopy(self.wave)
                mutate(changed)
                with self.assertRaises(evaluation.WaveEvaluationError):
                    evaluation.evaluate_wave(changed)

    def test_nonfinite_resources_and_timing_are_rejected(self):
        for value in (float('nan'), float('inf'), True, -1, 10 ** 400):
            with self.subTest(value=value):
                changed = copy.deepcopy(self.wave)
                changed['parts']['base']['records'][0]['elapsed_seconds'] = value
                with self.assertRaises(evaluation.WaveEvaluationError):
                    evaluation.evaluate_wave(changed)
        self.wave['parts']['base']['resources']['unknown'] = float('nan')
        with self.assertRaises(evaluation.WaveEvaluationError):
            evaluation.evaluate_wave(self.wave)

    def test_json_roundtrip_preserves_request_order_and_recursive_sort_is_rejected(self):
        result = evaluation.evaluate_wave(json.loads(json.dumps(self.wave)))
        self.assertEqual(result['saved_wave'], self.wave)
        self.assertEqual(result['input_sha256'], hashlib.sha256(wire(self.wave).encode()).hexdigest())
        with self.assertRaisesRegex(evaluation.WaveEvaluationError, 'request_identity'):
            evaluation.evaluate_wave(json.loads(json.dumps(self.wave, sort_keys=True)))

    def test_reference_digest_failure_precedes_scoring(self):
        with patch.object(evaluation, 'REFERENCE_SHA256', '0' * 64):
            with self.assertRaisesRegex(evaluation.WaveEvaluationError, 'reference_identity'):
                evaluation.evaluate_wave(self.wave)

    def test_cli_rejects_duplicate_json_keys_and_has_no_output_file_write(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'wave.json'
            source.write_text('{"schema_version":1,"schema_version":1}')
            run = subprocess.run([sys.executable, str(ROOT / 'scripts/issue_prompt_panel_evaluation.py'),
                                  '--wave', str(source)], capture_output=True, text=True, check=False)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(json.loads(run.stdout)['error'], 'invalid_wave_json')
            self.assertEqual(list(Path(directory).iterdir()), [source])

    def test_cli_emits_full_authored_wrapper_and_preserves_order(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'wave.json'
            source.write_text(json.dumps(self.wave))
            run = subprocess.run([sys.executable, str(ROOT / 'scripts/issue_prompt_panel_evaluation.py'),
                                  '--wave', str(source)], capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, 0, run.stderr)
            wrapper = json.loads(run.stdout)
            self.assertEqual(wrapper['saved_wave'], self.wave)
            self.assertEqual(wrapper['input_sha256'], hashlib.sha256(wire(self.wave).encode()).hexdigest())
            self.assertEqual(list(Path(directory).iterdir()), [source])


if __name__ == '__main__':
    unittest.main()
