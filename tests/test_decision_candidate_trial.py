"""Frozen maintenance trials using the real shared native response contract."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from models_lang_decisions.contract import request_bytes
import decision_candidate_trial as trial

ROOT = Path(__file__).resolve().parents[1]


def saved_run(bundle, raw):
    records = []
    for row in bundle['requests']:
        response = {'model': bundle['candidate_id'], 'answers': {'eligibility': {
            'type': 'choice', 'choice': 'eligible',
            'probabilities': {'eligible': 0.75, 'ineligible': 0.25}, 'confidence': 0.1}},
            'usage': {'input_tokens': 12, 'output_tokens': 1}}
        records.append({'case_id': row['case_id'], 'request_sha256': row['request_sha256'],
                        'status': 'response', 'response': response, 'latency_ms': None})
    return {'schema_version': 1, 'evidence_kind': 'native_decision_run',
            **{key: bundle[key] for key in ('protocol_id', 'protocol_sha256', 'fixture_sha256',
                                           'candidate_id', 'checkpoint_revision', 'data_class')},
            'execution_mode': 'replay', 'inference_executed': False,
            'qualification_status': 'unqualified', 'runtime': {'runtime_id': 'unit-fixture-only'},
            'provenance': {'bundle_sha256': hashlib.sha256(raw).hexdigest()}, 'records': records}


class NativeCandidateTrialTests(unittest.TestCase):
    def prepared(self):
        bundle = trial.build_bundle(ROOT, next(iter(trial.CHECKPOINTS)))
        raw = trial.encode_json(bundle)
        return bundle, raw, saved_run(bundle, raw)

    def test_three_candidates_reuse_both_orders_of_all_16_cases(self):
        self.assertEqual(len(trial.CHECKPOINTS), 3)
        for model, revision in trial.CHECKPOINTS.items():
            with self.subTest(model=model):
                bundle = trial.build_bundle(ROOT, model)
                self.assertEqual(bundle['checkpoint_revision'], revision)
                self.assertEqual(bundle['data_class'], 'synthetic')
                self.assertEqual(len(bundle['requests']), 32)
                restored = json.loads(trial.encode_json(bundle))
                for row, decoded in zip(bundle['requests'], restored['requests']):
                    self.assertEqual(request_bytes(row['request']), request_bytes(decoded['request']))
                    self.assertEqual(row['request_sha256'], hashlib.sha256(request_bytes(row['request'])).hexdigest())
                    self.assertNotIn('truth', row['request'])
                    self.assertNotIn('case_id', row['request'])
                    self.assertEqual(set(json.loads(row['request']['state'])), {'rule', 'evidence', 'proposal'})
                    expected = ['eligible', 'ineligible'] if row['case_id'].startswith('normal.') else ['ineligible', 'eligible']
                    self.assertEqual(list(row['request']['questions']['eligibility']['criteria']), expected)
                    if model.startswith('nvidia/'):
                        self.assertEqual(row['request']['read_kwargs'], {'decision_attention_layout': 'state_sees_own_question'})

    def test_option_order_changes_digest(self):
        bundle, _, _ = self.prepared()
        normal, reverse = bundle['requests'][0], bundle['requests'][16]
        self.assertEqual(normal['request'], reverse['request'])
        self.assertNotEqual(normal['request_sha256'], reverse['request_sha256'])

    def test_error_denominator_confidence_and_usage_remain_distinct(self):
        _, raw, run = self.prepared()
        run['records'][0].update(status='error', response=None, error='transport_error')
        result = trial.evaluate_saved(ROOT, raw, trial.encode_json(run))
        self.assertEqual(result['evaluated_records'], 32)
        self.assertEqual(result['error_records'], 1)
        development = result['splits']['development']['comparison']
        self.assertEqual(development['baseline']['counts']['invalid'], 1)
        self.assertEqual(development['baseline']['counts']['ok'], 7)
        self.assertEqual(development['paired_brier']['eligible'], 8)
        self.assertEqual(development['paired_brier']['paired_known'], 7)
        self.assertEqual(result['records'][0]['error'], 'transport_error')
        self.assertIsNone(result['records'][1]['error'])
        answer = result['records'][1]['answers']['eligibility']
        self.assertEqual(answer['probabilities']['eligible'], 0.75)
        self.assertEqual(answer['provider_confidence'], 0.1)
        self.assertEqual(result['records'][1]['usage']['output_tokens'], 1)
        for key in ('inference_executed', 'inference_authorized', 'promotion_authorized',
                    'write_authorized', 'input_provenance_verified', 'independent_labels_verified'):
            self.assertIs(result[key], False)
        self.assertEqual(result['new_requests'], 0)
        for row in run['records'][1:]:
            row['response']['answers']['eligibility']['confidence'] = 0.99
        changed = trial.evaluate_saved(ROOT, raw, trial.encode_json(run))
        self.assertEqual(changed['splits'], result['splits'])

    def test_rejects_mismatched_partial_and_malformed_evidence(self):
        _, raw, original = self.prepared()
        for mutation in ('missing', 'order', 'model', 'revision', 'bundle_hash', 'normalized', 'probability', 'type'):
            with self.subTest(mutation=mutation):
                run = copy.deepcopy(original)
                first = run['records'][0]
                if mutation == 'missing':
                    run['records'].pop()
                elif mutation == 'order':
                    run['records'][0], run['records'][1] = run['records'][1], run['records'][0]
                elif mutation == 'model':
                    first['response']['model'] = ''
                elif mutation == 'revision':
                    run['checkpoint_revision'] = '0' * 40
                elif mutation == 'bundle_hash':
                    run['provenance']['bundle_sha256'] = '0' * 64
                elif mutation == 'normalized':
                    first['normalized'] = {}
                elif mutation == 'probability':
                    first['response']['answers']['eligibility']['probabilities']['eligible'] = 1.1
                elif mutation == 'type':
                    first['response']['answers']['eligibility']['type'] = 'noul'
                with self.assertRaises(ValueError):
                    trial.evaluate_saved(ROOT, raw, trial.encode_json(run))

    def test_rehashed_changed_request_cannot_join_frozen_trial(self):
        bundle, _, run = self.prepared()
        row = bundle['requests'][0]
        row['request']['state'] = 'changed state'
        row['request_sha256'] = hashlib.sha256(request_bytes(row['request'])).hexdigest()
        with self.assertRaisesRegex(ValueError, 'frozen'):
            trial.evaluate_saved(ROOT, trial.encode_json(bundle), trial.encode_json(run))

    def test_preflight_is_not_a_model_measurement(self):
        _, raw, run = self.prepared()
        run['execution_mode'] = 'preflight'
        for row in run['records']:
            row.update(status='error', response=None, error='preflight_only')
        with self.assertRaisesRegex(ValueError, 'preflight'):
            trial.evaluate_saved(ROOT, raw, trial.encode_json(run))

    def test_protocol_and_fixture_are_frozen(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            protocol = root / trial.PROTOCOL_PATH
            protocol.parent.mkdir(parents=True)
            protocol.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'protocol'):
                trial.build_bundle(root, next(iter(trial.CHECKPOINTS)))
            protocol.write_bytes((ROOT / trial.PROTOCOL_PATH).read_bytes())
            (root / trial.FIXTURE_PATH).write_text('{}')
            with self.assertRaises(ValueError):
                trial.build_bundle(root, next(iter(trial.CHECKPOINTS)))

    def test_cli_exports_evaluates_and_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_path, run_path, result_path = (root / name for name in ('bundle.json', 'run.json', 'result.json'))
            args = ['--root', str(ROOT), '--export-model', next(iter(trial.CHECKPOINTS)), '--output', str(bundle_path)]
            trial.main(args)
            raw = bundle_path.read_bytes()
            with self.assertRaises(FileExistsError):
                trial.main(args)
            self.assertEqual(bundle_path.read_bytes(), raw)
            run_path.write_bytes(trial.encode_json(saved_run(json.loads(raw), raw)))
            trial.main(['--root', str(ROOT), '--bundle', str(bundle_path), '--evaluate-run', str(run_path), '--output', str(result_path)])
            self.assertEqual(json.loads(result_path.read_bytes())['evaluated_records'], 32)


if __name__ == '__main__':
    unittest.main()
