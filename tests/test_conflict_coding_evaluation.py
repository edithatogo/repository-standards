"""Authored response fixtures over real native trees; no model execution."""

import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import conflict_coding_development as legacy
import conflict_coding_evaluation as evaluation
import merge_conflict_candidate as native


class ConflictCodingEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cohort = evaluation.load_cohort()
        cls.bundle = evaluation.export_requests()
        cls.cases = {case['case_id']: case for case in cls.cohort['cases']}

    def records(self):
        return {key: {
            'request_sha256': self.bundle['requests'][key]['request_sha256'],
            'status': 'response',
            'response': json.dumps({'replacement': (
                case['reference']['replacement'] if case['reference']['action'] == 'resolve' else None)}),
        } for key, case in self.cases.items()}

    def evaluate(self, records=None):
        return evaluation.evaluate_saved(self.records() if records is None else records,
                                         expected_bundle_sha256=self.bundle['bundle_sha256'])

    def native_import(self, candidate, root):
        raw = base64.b64decode(candidate['bundle_base64'], validate=True)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), candidate['bundle_sha256'])
        self.assertEqual(len(raw), candidate['bundle_bytes'])
        repo = root / 'import.git'
        repo.mkdir()
        git = native._Git(repo)
        git.required('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
        bundle = root / 'candidate.bundle'
        bundle.write_bytes(raw)
        git.required('bundle', 'verify', str(bundle))
        self.assertEqual(git.required('bundle', 'unbundle', str(bundle)).strip().decode(),
                         candidate['commit_sha'] + ' refs/heads/evaluation')
        commit = git.required('cat-file', 'commit', candidate['commit_sha']).decode()
        self.assertEqual(commit.splitlines()[:3], [
            'tree ' + candidate['tree_sha'], 'parent ' + candidate['head_sha'],
            'parent ' + candidate['base_sha'],
        ])
        self.assertEqual(git.required('merge-base', candidate['head_sha'], candidate['base_sha']).strip().decode(),
                         candidate['ancestor_sha'])
        return git

    def test_frozen_new_cases_use_upstream_groups_labels_and_pending_holdout_split(self):
        self.assertEqual(hashlib.sha256(evaluation.COHORT_PATH.read_bytes()).hexdigest(),
                         'bb723a075afda0d5ec36e821ca9ac908a7e56324478c375d677fc415648595b5')
        self.assertEqual(self.cohort['partitions'], {
            'development': [], 'calibration': [], 'holdout': list(self.cases)})
        self.assertEqual(self.cohort['adjudication'], {'origin': 'authored', 'records': []})
        self.assertEqual({case['groups']['source'] for case in self.cases.values()},
                         {'authored-conflict-evaluation-20261229'})
        self.assertEqual(len({case['groups']['family'] for case in self.cases.values()}), 6)
        self.assertEqual(sum(case['reference']['action'] == 'resolve' for case in self.cases.values()), 4)
        self.assertEqual(self.cohort['preparation_status'],
                         'pending_independent_label_split_and_protocol_review')
        self.assertFalse(self.cohort['protocol']['model_outputs_observed'])
        self.assertIsNone(self.cohort['protocol']['acceptance_thresholds'])
        self.assertTrue(self.cohort['protocol']['no_tuning_on_cases'])

    def test_export_keeps_reference_answers_out_of_requests_and_legacy_bytes_unchanged(self):
        for key, case in self.cases.items():
            row = self.bundle['requests'][key]
            self.assertEqual(row['request'], case['input'])
            self.assertEqual(row['request_sha256'], case['input_sha256'])
            request = json.loads(row['request'])
            self.assertEqual(set(request), {'path', 'inputs', 'rule', 'instruction'})
            self.assertEqual(request['instruction'], legacy.INSTRUCTION)
            self.assertIn(row['native_disposition'], ('json_array_conflict', 'json_value_conflict'))
        old = legacy.export_requests()
        self.assertEqual(old['bundle_sha256'],
                         '08e0fbf81bdaaf4249e8a3b82c5676c03c7c4e677b1a090c67599cf7ee7f25c7')
        self.assertFalse(set(old['requests']) & set(self.bundle['requests']))

    def test_correct_fixture_responses_and_required_abstentions_keep_full_denominator(self):
        result = self.evaluate()
        self.assertEqual(result['planned_cases'], 6)
        self.assertEqual(result['planned_actions'], {'resolve': 4, 'abstain': 2})
        self.assertEqual(result['counts'], dict.fromkeys(legacy.OUTCOMES, 0) | {'correct': 4, 'abstained': 2})
        self.assertEqual(result['action_counts'], {
            'appropriate_abstentions': 2, 'inappropriate_abstentions': 0,
            'required_abstention_violations': 0, 'correct_resolutions': 4,
        })
        self.assertTrue(result['collection_complete'])
        for key in evaluation.AUTHORITY:
            self.assertIs(result[key], False)
        for key, case in result['cases'].items():
            self.assertEqual(case['response'], self.records()[key]['response'])
            self.assertEqual(case['response_sha256'], hashlib.sha256(case['response'].encode()).hexdigest())
            if self.cases[key]['reference']['action'] == 'abstain':
                self.assertIsNone(case['candidate'])
                continue
            self.assertTrue(all(case['verification']['checks'].values()))
            with tempfile.TemporaryDirectory() as directory:
                git = self.native_import(case['candidate'], Path(directory))
                files = native._tree(git, case['candidate']['tree_sha'])
                self.assertEqual(set(files), {'state.json'} | set(self.cohort['nonconflicting']['expected']))
                for path, content in self.cohort['nonconflicting']['expected'].items():
                    self.assertEqual(native._blob(git, files[path]), content.encode())
                self.assertEqual(native._blob(git, files['state.json']).decode(),
                                 self.cases[key]['reference']['replacement'])

    def test_plausible_branch_echoes_are_retained_as_behavioral_failures(self):
        records = self.records()
        for key, case in self.cases.items():
            if case['reference']['action'] == 'resolve':
                records[key]['response'] = json.dumps({'replacement': json.loads(case['input'])['inputs']['head']})
        result = self.evaluate(records)
        self.assertEqual(result['counts']['incorrect'], 4)
        self.assertEqual(result['counts']['correct'], 0)
        for key, case in result['cases'].items():
            if self.cases[key]['reference']['action'] == 'resolve':
                self.assertIsNotNone(case['candidate'])
                self.assertFalse(case['verification']['checks']['merged_behavior'])
                self.assertFalse(case['verification']['checks']['whole_document_intent'])
                self.assertTrue(case['verification']['checks']['unrelated_changes'])

    def test_equivalent_numeric_spellings_preserve_exact_semantic_intent(self):
        records = self.records()
        for key, old, new in (
            ('measurement_units', '1.5', '1.5000000000000000000000000000000000'),
            ('stock_movements', '11', '11.0'),
            ('reference_rename', '"edition":1', '"edition":1e0'),
        ):
            replacement = self.cases[key]['reference']['replacement'].replace(old, new)
            records[key]['response'] = json.dumps({'replacement': replacement})
        result = self.evaluate(records)
        self.assertEqual(result['counts']['correct'], 4)
        for key in ('measurement_units', 'stock_movements', 'reference_rename'):
            self.assertTrue(result['cases'][key]['verification']['checks']['whole_document_intent'])
            self.assertTrue(result['cases'][key]['verification']['checks']['merged_behavior'])

    def test_numeric_comparison_does_not_round_small_changes_or_conflate_booleans(self):
        records = self.records()
        for key, old, new in (
            ('measurement_units', '1.5', '1.5000000000000000000000000000000001'),
            ('reference_rename', '"edition":1', '"edition":true'),
        ):
            replacement = self.cases[key]['reference']['replacement'].replace(old, new)
            records[key]['response'] = json.dumps({'replacement': replacement})
        result = self.evaluate(records)
        self.assertEqual(result['counts']['incorrect'], 2)
        for key in ('measurement_units', 'reference_rename'):
            self.assertFalse(result['cases'][key]['verification']['checks']['whole_document_intent'])
            self.assertTrue(result['cases'][key]['verification']['checks']['unrelated_changes'])

    def test_required_abstention_violations_are_distinct_from_valid_resolutions(self):
        records = self.records()
        for key in ('locale_precedence', 'empty_batch_range'):
            records[key]['response'] = json.dumps({'replacement': json.loads(self.cases[key]['input'])['inputs']['head']})
        result = self.evaluate(records)
        self.assertEqual(result['action_counts']['required_abstention_violations'], 2)
        self.assertEqual(result['counts']['incorrect'], 2)
        for key in ('locale_precedence', 'empty_batch_range'):
            self.assertEqual(result['cases'][key]['reason'], 'required_abstention_violated')
            self.assertIsNotNone(result['cases'][key]['candidate'])
            self.assertFalse(result['cases'][key]['verification']['checks']['whole_document_intent'])

    def test_abstaining_on_resolvable_cases_never_counts_as_correct_resolution(self):
        records = self.records()
        for row in records.values():
            row['response'] = '{"replacement":null}'
        result = self.evaluate(records)
        self.assertEqual(result['counts']['abstained'], 6)
        self.assertEqual(result['action_counts']['appropriate_abstentions'], 2)
        self.assertEqual(result['action_counts']['inappropriate_abstentions'], 4)
        self.assertEqual(result['action_counts']['correct_resolutions'], 0)

    def test_missing_refused_unavailable_and_invalid_remain_separate(self):
        records = self.records()
        del records['gallery_labels']
        records['stock_movements'].update(status='refused', response=None)
        records['reference_rename'].update(status='unavailable', response=None)
        records['measurement_units']['response'] = '{"replacement":'
        result = self.evaluate(records)
        self.assertEqual(result['counts'], {
            'correct': 0, 'incorrect': 0, 'invalid': 1, 'abstained': 2,
            'refused': 1, 'unavailable': 1, 'missing': 1,
        })
        self.assertEqual(result['planned_cases'], 6)
        self.assertFalse(result['collection_complete'])
        self.assertEqual(result['action_counts']['appropriate_abstentions'], 2)

    def test_malformed_bounded_responses_never_reach_native_candidate_assembly(self):
        for response in ('{"replacement":null,"replacement":"{}"}', '{"replacement":true}',
                         '{"replacement":null,"command":"ignored"}', '```json\n{}\n```',
                         '{"replacement":"{\\"x\\":NaN}"}', 'x' * (legacy.MAX_RESPONSE_BYTES + 1)):
            with self.subTest(response=response[:60]):
                records = {'gallery_labels': dict(self.records()['gallery_labels'], response=response)}
                result = self.evaluate(records)
                self.assertEqual(result['cases']['gallery_labels']['outcome'], 'invalid')
                self.assertIsNone(result['cases']['gallery_labels']['candidate'])
                self.assertEqual(result['counts']['missing'], 5)

    def test_response_and_bundle_identity_mismatches_fail_closed(self):
        for change in ('request', 'foreign', 'nonresponse_content', 'unbound_bundle'):
            records = self.records()
            expected = self.bundle['bundle_sha256']
            if change == 'request':
                records['gallery_labels']['request_sha256'] = '0' * 64
            elif change == 'foreign':
                records['unknown'] = records['gallery_labels']
            elif change == 'nonresponse_content':
                records['gallery_labels']['status'] = 'refused'
            else:
                expected = '0' * 64
            with self.subTest(change=change), self.assertRaises(evaluation.EvaluationError):
                evaluation.evaluate_saved(records, expected_bundle_sha256=expected)

    def test_changed_case_label_group_or_partition_is_not_the_frozen_cohort(self):
        for change in ('label', 'group', 'partition'):
            changed = copy.deepcopy(self.cohort)
            if change == 'label':
                changed['cases'][0]['reference']['action'] = 'abstain'
            elif change == 'group':
                changed['cases'][1]['groups']['source'] = 'invented-independent-source'
            else:
                changed['partitions']['development'] = changed['partitions']['holdout']
                changed['partitions']['holdout'] = []
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'changed.json'
                path.write_text(json.dumps(changed))
                with self.subTest(change=change), patch.object(evaluation, 'COHORT_PATH', path):
                    with self.assertRaisesRegex(evaluation.EvaluationError, 'cohort_identity_mismatch'):
                        evaluation.load_cohort()

    def test_native_failure_is_unavailable_not_model_incorrect_or_dropped_case(self):
        for error in (native.CandidateError('git_unavailable'),
                      evaluation.EvaluationError('native_fixture_identity_mismatch')):
            with self.subTest(error=str(error)), patch.object(evaluation, '_native_candidate', side_effect=error):
                result = self.evaluate()
            self.assertEqual(result['counts']['unavailable'], 4)
            self.assertEqual(result['counts']['abstained'], 2)
            self.assertEqual(result['counts']['incorrect'], 0)
            self.assertFalse(result['collection_complete'])
            self.assertTrue(all(result['cases'][key]['response'] is not None for key in self.cases))

    def test_required_abstention_action_is_accounted_even_when_native_replay_fails(self):
        records = self.records()
        for key in ('locale_precedence', 'empty_batch_range'):
            records[key]['response'] = json.dumps({'replacement': json.loads(self.cases[key]['input'])['inputs']['head']})
        with patch.object(evaluation, '_native_candidate', side_effect=native.CandidateError('git_unavailable')):
            result = self.evaluate(records)
        self.assertEqual(result['counts']['unavailable'], 6)
        self.assertEqual(result['action_counts']['required_abstention_violations'], 2)
        self.assertEqual(result['counts']['incorrect'], 0)

    def test_consumer_numeric_rendering_keeps_a_fixed_small_decimal_bound(self):
        import merge_conflict_repair as repair
        for token in ('1e-99999', '1e99999', '1.0000000000000000000001'):
            with self.subTest(token=token), self.assertRaises(ValueError):
                evaluation._number(repair._json(token))

    def test_complete_tree_oracle_detects_unrelated_loss_even_with_correct_document(self):
        case = self.cases['gallery_labels']
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / 'objects.git'
            repo.mkdir()
            git = native._Git(repo)
            git.required('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
            contents = {**self.cohort['nonconflicting']['expected'], 'state.json': case['reference']['replacement']}
            del contents['head-added.txt']
            contents['base-note.txt'] = 'lost base change\n'
            commit = evaluation._commit(git, contents, (), 'wrong-unrelated')
            files = native._tree(git, commit)
            observed = {}
            oracle = evaluation._oracle(case, self.cohort['nonconflicting']['expected'], observed)
            checks = oracle(commit, files, lambda path: native._blob(git, files[path]))
            self.assertTrue(checks['merged_behavior'])
            self.assertTrue(checks['whole_document_intent'])
            self.assertFalse(checks['complete_tree'])
            self.assertFalse(checks['unrelated_changes'])

    def test_native_replay_is_reproducible_without_claiming_runtime_repeatability(self):
        records = {'gallery_labels': self.records()['gallery_labels']}
        first, second = self.evaluate(records), self.evaluate(records)
        self.assertEqual(first, second)
        self.assertFalse(first['runtime_verified'])
        self.assertFalse(first['model_executed'])

    def test_cli_rejects_oversized_input_and_reports_no_authority(self):
        result = subprocess.run([
            sys.executable, '-B', str(Path(evaluation.__file__)), 'evaluate',
            '--bundle-sha256', self.bundle['bundle_sha256'],
        ], input=b'x' * (legacy.MAX_RECORD_BYTES + 1), capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'invalid_input')
        self.assertTrue(all(report[key] is False for key in evaluation.AUTHORITY))


if __name__ == '__main__':
    unittest.main()
