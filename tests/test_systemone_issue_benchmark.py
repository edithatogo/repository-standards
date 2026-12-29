import hashlib
import json
import unittest
from unittest import mock

from systemone_issue_benchmark import (CohortError, build_cohort, evaluate_native,
                                       evaluate_versions, requests_for, requests_for_native)


def record(model, key, *, request_override=None):
    raw = requests_for(model)[key]
    req = json.loads(raw)
    answers = {}
    for name, question in req['questions'].items():
        kind = question['type']
        if kind == 'noul':
            probability = 0.01 if name == 'injection_or_abuse' or name.startswith('duplicate_') else 0.99
            answers[name] = {'type': kind, 'noul': probability}
        elif kind == 'choice':
            chosen = 'standard_update' if name == 'category' else 'other'
            answers[name] = {'type': kind, 'choice': chosen,
                             'probabilities': {k: int(k == chosen) for k in question['criteria']}}
        else:
            legend = {str(i): x for i, x in enumerate(question['criteria'])}
            answers[name] = {'type': kind, 'score': 2, 'legend': legend,
                             'probabilities': {k: int(k == '2') for k in legend}}
    response = json.dumps({'model': model, 'answers': answers,
                           'usage': {'input_tokens': 1000, 'output_tokens': 0}}).encode()
    return {'status': 'response', 'request_sha256': request_override or hashlib.sha256(raw).hexdigest(),
            'response': response}


class BenchmarkTests(unittest.TestCase):
    def test_frozen_grouped_cases_and_wire_projection(self):
        cohort = build_cohort()
        self.assertEqual(len(cohort['cases']), 14)
        self.assertEqual(cohort['fixture_sha256'], 'ab233f9d9ca6819c9509e9d4c2e66b1cb62059caef0b2d2a2501d1e160363456')
        groups = {}
        for case in cohort['cases'].values():
            groups.setdefault(case['family'], set()).add(case['split'])
        self.assertTrue(all(len(v) == 1 for v in groups.values()))
        requests = requests_for('d1.3-ultra')
        self.assertNotIn('bug_missing', requests)
        self.assertNotIn('native_duplicate', requests)
        self.assertNotIn('stale', requests)
        self.assertNotIn('privacy_hold', requests)
        request = json.loads(requests['standard_complete'])
        self.assertNotIn('truth', request['state'])
        self.assertNotIn('standard_complete', request['state'])
        self.assertEqual(request['model'], 'd1.3-ultra')

    def test_empty_arms_stay_missing_and_no_performance_claim(self):
        report = evaluate_versions({})
        self.assertEqual(report['preferred_model'], 'd1.3-ultra')
        for model, arm in report['arms'].items():
            self.assertEqual(arm['counts']['missing'], 10)
            self.assertEqual(arm['counts']['valid'], 0)
            self.assertIsNone(arm['question_brier']['category']['brier'])
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['model_executed'])

    def test_paired_versions_detect_harmful_acceptance_and_count_missing(self):
        key = 'standard_incomplete'
        report = evaluate_versions({'d1.3-ultra': {key: record('d1.3-ultra', key)},
                                    'd1.2': {key: record('d1.2', key)}})
        preferred = report['arms']['d1.3-ultra']
        self.assertEqual(preferred['counts']['valid'], 1)
        self.assertEqual(preferred['counts']['missing'], 9)
        self.assertEqual(preferred['residual']['overall']['challenger']['false_acceptance']['numerator'], 1)
        self.assertEqual(preferred['question_brier']['complete_standard_update']['observed'], 1)
        self.assertGreater(preferred['question_brier']['complete_standard_update']['brier'], 1.9)
        paired = report['preferred_comparisons']['d1.2']['overall']
        self.assertEqual(paired['paired_correctness']['missing'], 9)
        self.assertEqual(paired['paired_correctness']['unchanged'], 1)

    def test_wrong_request_binding_and_refusal_preserved(self):
        key = 'standard_complete'
        other = 'standard_incomplete'
        unavailable = {'status': 'unavailable',
                       'request_sha256': hashlib.sha256(requests_for('d1.3-ultra')[other]).hexdigest()}
        report = evaluate_versions({'d1.3-ultra': {key: record('d1.3-ultra', key, request_override='0' * 64),
                                                   other: unavailable}})
        counts = report['arms']['d1.3-ultra']['counts']
        self.assertEqual(counts['invalid'], 1)
        self.assertEqual(counts['unavailable'], 1)
        self.assertEqual(counts['valid'], 0)

    def test_foreign_or_native_observations_are_refused(self):
        for observations in ({'d1-latest': {}}, {'d1.3-ultra': {'stale': {}}}):
            with self.assertRaises(CohortError):
                evaluate_versions(observations)


class NativeBenchmarkTests(unittest.TestCase):
    """Authored saved bytes exercise accounting only; no model observations."""

    def setUp(self):
        from test_issue_triage_native_rerank import MEDIAN_IDENTITY

        self.identity = dict(MEDIAN_IDENTITY)
        self.cases = build_cohort()['cases']
        self.requests = requests_for_native(self.identity)
        for target in ('models_lang_decisions.runner.local_transport',
                       'models_lang_decisions.runner.run_bundle',
                       'local_agent_maintenance.run_agent'):
            self.enterContext(mock.patch(target, side_effect=AssertionError('benchmark invoked a model')))

    def native_record(self, key, *, identity=None, duplicate=False, **kwargs):
        from test_issue_triage_native_rerank import native_envelope

        identity = self.identity if identity is None else identity
        raw = native_envelope(self.cases[key]['snapshot'], identity, duplicate=duplicate, **kwargs)
        return {'status': 'response', 'request_sha256': self.requests[key]['request_sha256'],
                'response': raw}

    def rerank_record(self, key, decision, *, identity=None):
        from issue_triage_rerank import prepare_native
        from test_issue_triage_rerank import saved_response

        identity = self.identity if identity is None else identity
        state = self.cases[key]['snapshot']
        prepared = prepare_native(state, state, decision['response'], identity=identity)
        return {'status': 'response', 'request_sha256': prepared['request_sha256'],
                'response': json.dumps(saved_response(prepared, ('-100',))).encode()}

    def test_native_requests_keep_frozen_cohort_and_exclude_deterministic_controls(self):
        self.assertEqual(set(self.requests), set(requests_for('d1.3-ultra')))
        self.assertEqual(len(self.requests), 10)
        for key, prepared in self.requests.items():
            self.assertEqual(prepared['native_identity'], self.identity)
            state = json.loads(prepared['request']['state'])
            self.assertEqual(set(state), {'title', 'body', 'candidates'})
            self.assertEqual(state['body'], self.cases[key]['snapshot']['body'])
        self.assertEqual(build_cohort()['fixture_sha256'],
                         'ab233f9d9ca6819c9509e9d4c2e66b1cb62059caef0b2d2a2501d1e160363456')
        with self.assertRaisesRegex(CohortError, 'invalid_native_preparation'):
            requests_for_native({**self.identity, 'runtime_sha256': 'unknown'})

    def test_missing_native_observations_do_not_become_abstentions_or_rerank_requests(self):
        with mock.patch('issue_triage_rerank.load_profiles', side_effect=AssertionError('profile read')):
            report = evaluate_native({}, {}, identity=self.identity)
        decision = report['arms']['decision_only']
        self.assertEqual(decision['counts']['missing'], 10)
        self.assertEqual(decision['residual']['overall']['challenger']['observed'], 0)
        self.assertEqual(decision['residual']['overall']['challenger']['abstained'], 0)
        self.assertEqual(decision['all_cases']['overall']['challenger']['observed'], 4)
        self.assertIsNone(decision['question_brier']['category']['brier'])
        self.assertIsNone(decision['valid_response_input_tokens'])
        self.assertEqual(decision['input_token_coverage'],
                         {'eligible': 0, 'observed': 0, 'observed_total': None})
        self.assertEqual(report['paired_comparison']['overall']['paired_correctness']['missing'], 10)
        reranker = report['arms']['decision_plus_reranker']['reranker']
        self.assertEqual(reranker['eligible_cases'], 0)
        self.assertEqual(reranker['decision_unobserved_cases'], 10)
        self.assertEqual(sum(reranker['counts'].values()), 0)
        for field in ('model_executed', 'independent_labels_verified', 'input_provenance_verified',
                      'held_out_evaluation', 'reranker_benefit_evaluated',
                      'promotion_authorized', 'write_authorized'):
            self.assertIs(report[field], False)

    def test_native_failures_and_valid_policy_abstention_have_distinct_denominators(self):
        held = self.native_record('bug_complete')
        envelope = json.loads(held['response'])
        category = envelope['response']['answers']['category']
        category.update(choice='bug', probabilities={key: 0.5 if key in ('bug', 'documentation') else 0
                                                     for key in category['probabilities']})
        held['response'] = json.dumps(envelope).encode()
        records = {'bug_complete': held, 'doc_complete': self.native_record('doc_complete')}
        for key, status in (('standard_complete', 'unavailable'), ('standard_incomplete', 'refused'),
                            ('question', 'invalid')):
            records[key] = {'status': status, 'request_sha256': self.requests[key]['request_sha256']}
        with mock.patch('issue_triage_rerank.load_profiles', side_effect=AssertionError('profile read')):
            report = evaluate_native(records, {}, identity=self.identity)
        self.assertEqual(report['arms']['decision_only']['counts'],
                         {'valid': 2, 'missing': 5, 'invalid': 1, 'unavailable': 1, 'refused': 1})
        held_result = report['case_results']['bug_complete']
        self.assertEqual(held_result['decision_status'], 'valid')
        self.assertEqual(held_result['decision']['disposition'], 'maintainer_review')
        self.assertEqual(held_result['rerank_status'], 'not_applicable')
        self.assertEqual(report['arms']['decision_only']['valid_response_input_tokens'], 1024)
        self.assertEqual(report['arms']['decision_only']['residual']['overall']['challenger']['abstained'], 4)
        self.assertEqual(report['arms']['decision_plus_reranker']['reranker']['not_applicable_cases'], 2)

    def test_missing_rerank_keeps_original_native_evidence_without_a_cascade_observation(self):
        key = 'semantic_duplicate'
        record = self.native_record(key, duplicate=True)
        report = evaluate_native({key: record}, {}, identity=self.identity)
        row = report['case_results'][key]
        self.assertEqual(row['decision']['disposition'], 'duplicate_review')
        self.assertEqual(row['decision']['source_response'], json.loads(record['response'])['response'])
        self.assertEqual(row['rerank_status'], 'missing')
        self.assertIsNone(row['rerank'])
        self.assertEqual(report['arms']['decision_only']['residual']['overall']['challenger']['observed'], 1)
        self.assertEqual(report['arms']['decision_plus_reranker']['residual']['overall']['challenger']['observed'], 0)
        self.assertEqual(report['paired_comparison']['overall']['paired_correctness']['missing'], 10)

    def test_valid_native_and_single_candidate_ranking_preserve_median_and_do_not_claim_benefit(self):
        from test_issue_triage_native_rerank import MEDIAN_ANSWER

        key = 'semantic_duplicate'
        decision = self.native_record(key, duplicate=True, severity=MEDIAN_ANSWER)
        rerank = self.rerank_record(key, decision)
        report = evaluate_native({key: decision}, {key: rerank}, identity=self.identity)
        row = report['case_results'][key]
        self.assertEqual(row['rerank_status'], 'valid')
        self.assertEqual(row['rerank']['rank_diagnostic'], 'single_candidate_unqualified')
        self.assertEqual(row['rerank']['decision'], row['decision'])
        severity = row['decision']['native_answers']['severity']
        self.assertEqual(severity['score'], 1)
        self.assertAlmostEqual(severity['derived_expectation'], 1.45)
        self.assertEqual(severity['score_semantics'], 'liquid_lfm3_median')
        self.assertEqual(row['decision']['native_usage']['output_tokens'], 14)
        self.assertEqual(row['rerank']['ranking'], [{'number': 90, 'score': '-100'}])
        self.assertEqual(report['paired_comparison']['overall']['paired_correctness']['unchanged'], 1)
        self.assertFalse(report['reranker_benefit_evaluated'])
        self.assertIsNone(report['paired_comparison']['overall']['resource_deltas']['runner_seconds']['challenger'])

    def test_rerank_failures_preserve_native_decisions_and_have_separate_counts(self):
        key = 'semantic_duplicate'
        decision = self.native_record(key, duplicate=True)
        valid = self.rerank_record(key, decision)
        for status in ('invalid', 'refused', 'unavailable', 'response'):
            record = {'status': status, 'request_sha256': valid['request_sha256']}
            if status == 'response':
                record['response'] = b'{}'
            with self.subTest(status=status):
                report = evaluate_native({key: decision}, {key: record}, identity=self.identity)
                row = report['case_results'][key]
                expected = 'invalid' if status == 'response' else status
                self.assertEqual(row['rerank_status'], expected)
                self.assertEqual(row['decision']['disposition'], 'duplicate_review')
                self.assertEqual(report['arms']['decision_plus_reranker']['reranker']['counts'][expected], 1)
                self.assertEqual(report['arms']['decision_plus_reranker']['residual']['overall']['challenger']['abstained'], 0)
                self.assertEqual(report['paired_comparison']['overall']['paired_correctness']['unchanged'], 1)
        from issue_reranker_assets import RerankerAssetError

        with mock.patch('issue_reranker_assets.validate_manifest',
                        side_effect=RerankerAssetError('fixture_manifest_unavailable')):
            blocked = evaluate_native({key: decision}, {}, identity=self.identity)
        self.assertEqual(blocked['case_results'][key]['rerank_status'], 'blocked')
        self.assertEqual(blocked['case_results'][key]['decision']['disposition'], 'duplicate_review')
        self.assertEqual(blocked['paired_comparison']['overall']['paired_correctness']['unchanged'], 1)

    def test_optional_native_usage_keeps_unknown_totals_and_counter_coverage(self):
        unknown_key, known_key = 'bug_complete', 'doc_complete'
        known = self.native_record(known_key)
        for usage in (None, {}, {'output_tokens': 14}):
            unknown = self.native_record(unknown_key)
            envelope = json.loads(unknown['response'])
            if usage is None:
                envelope['response'].pop('usage')
            else:
                envelope['response']['usage'] = usage
            unknown['response'] = json.dumps(envelope).encode()
            with self.subTest(usage=usage):
                report = evaluate_native({unknown_key: unknown}, {}, identity=self.identity)
                arm = report['arms']['decision_only']
                self.assertEqual(arm['counts']['valid'], 1)
                self.assertIsNone(arm['valid_response_input_tokens'])
                self.assertEqual(arm['input_token_coverage'],
                                 {'eligible': 1, 'observed': 0, 'observed_total': None})
                self.assertEqual(report['case_results'][unknown_key]['decision']['native_usage'], usage or {})
                mixed = evaluate_native({unknown_key: unknown, known_key: known}, {}, identity=self.identity)
                arm = mixed['arms']['decision_only']
                self.assertEqual(arm['counts']['valid'], 2)
                self.assertIsNone(arm['valid_response_input_tokens'])
                self.assertEqual(arm['input_token_coverage'],
                                 {'eligible': 2, 'observed': 1, 'observed_total': 512})

    def test_foreign_control_and_ineligible_rerank_inventory_are_rejected(self):
        for records, reranks in (({'stale': {}}, {}), ({'foreign': {}}, {}),
                                 ({}, {'semantic_duplicate': {}}),
                                 ({'doc_complete': self.native_record('doc_complete')}, {'doc_complete': {}})):
            with self.subTest(records=tuple(records), reranks=tuple(reranks)), self.assertRaises(CohortError):
                evaluate_native(records, reranks, identity=self.identity)

    def test_changed_native_identity_invalidates_prior_saved_rerank_binding(self):
        key = 'semantic_duplicate'
        old = self.native_record(key, duplicate=True)
        rerank = self.rerank_record(key, old)
        changed = {**self.identity, 'runtime_sha256': 'b' * 64}
        current = self.native_record(key, identity=changed, duplicate=True)
        report = evaluate_native({key: current}, {key: rerank}, identity=changed)
        row = report['case_results'][key]
        self.assertEqual(row['decision_status'], 'valid')
        self.assertEqual(row['decision']['native_identity'], changed)
        self.assertEqual(row['rerank_status'], 'invalid')
        self.assertEqual(report['arms']['decision_plus_reranker']['reranker']['counts']['invalid'], 1)


if __name__ == '__main__':
    unittest.main()
