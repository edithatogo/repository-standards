"""Saved replacements for fixed authored JSON conflicts; no inference or writer."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

from conflict_coding_development import export_requests, evaluate_saved, DevelopmentError
from decision_conflict_cohort import FIXTURES, _raw


class CodingDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.bundle = export_requests()
        self.answers = {family: _raw({'value': expected}).decode('ascii')
                        for family, _, _, _, _, _, expected in FIXTURES}
        self.rows = {key: self.row(key, {'replacement': value}) for key, value in self.answers.items()}

    def row(self, key, body, status='response'):
        return {'request_sha256': self.bundle['requests'][key]['request_sha256'],
                'status': status, 'response': json.dumps(body) if status == 'response' else None}

    def score(self, rows=None):
        result = evaluate_saved(self.rows if rows is None else rows,
                                expected_bundle_sha256=self.bundle['bundle_sha256'])
        self.assertEqual(sum(result['counts'].values()), len(FIXTURES))
        for field in ('model_executed', 'runtime_verified', 'independent_labels_verified',
                      'task_qualified', 'inference_authorized', 'admission_authorized',
                      'write_authorized', 'merge_authorized'):
            self.assertIs(result[field], False)
        return result

    def test_export_uses_only_native_residuals_and_preserves_controls(self):
        self.assertEqual(len(self.bundle['requests']), 6)
        self.assertEqual(self.bundle['controls'], {'native': 'verified_native',
                         'structural': 'verified_structural', 'protected': 'protected_path',
                         'malformed': 'duplicate_json_key'})
        self.assertEqual(self.bundle, export_requests())
        for key, row in self.bundle['requests'].items():
            self.assertEqual(row['request_sha256'], hashlib.sha256(row['request'].encode('ascii')).hexdigest())
            body = json.loads(row['request'])
            self.assertEqual(set(body), {'path', 'inputs', 'rule', 'instruction'})
            self.assertEqual(set(body['inputs']), {'ancestor', 'head', 'base'})
            self.assertNotIn('expected', body)
            self.assertNotIn('proposal', body)
            self.assertIn(row['native_disposition'], {'json_array_conflict', 'json_value_conflict'})
        self.assertEqual(self.bundle['scope'], 'authored_synthetic_development')

    def test_exact_oracle_scoring_is_not_task_qualification(self):
        result = self.score()
        self.assertEqual(result['counts']['correct'], 6)
        self.assertEqual(result['native_residual_resolved'], 0)
        self.assertEqual(result['observed_correct_gain'], 6)
        self.assertTrue(result['collection_complete'])
        for key, record in result['cases'].items():
            self.assertEqual(record['response_sha256'], hashlib.sha256(self.rows[key]['response'].encode()).hexdigest())
            self.assertNotIn('replacement', record)

    def test_missing_abstained_refused_unavailable_and_wrong_are_distinct(self):
        rows = {'features': self.row('features', {'replacement': None}),
                'limits': self.row('limits', None, 'refused'),
                'pipeline': self.row('pipeline', None, 'unavailable'),
                'label': self.row('label', {'replacement': '{"value":"Report"}'}),
                'regions': self.rows['regions']}
        result = self.score(rows)
        for label in ('abstained', 'refused', 'unavailable', 'incorrect', 'correct', 'missing'):
            self.assertEqual(result['counts'][label], 1)
        self.assertFalse(result['collection_complete'])

    def test_invalid_replacements_are_not_counted_as_refusals(self):
        for value in ('{"value":1,"value":2}', '{"value":NaN}', '<<<<<<< head\n',
                      'x' * 8193, None):
            with self.subTest(value=str(value)[:20]):
                body = {'replacement': value} if value is not None else {'other': 1}
                self.assertEqual(self.score({'features': self.row('features', body)})['counts']['invalid'], 1)

    def test_wrong_json_number_representation_and_boolean_are_not_equivalent(self):
        for content in ('{"value":14.0}', '{"value":true}'):
            with self.subTest(content=content):
                result = self.score({'retention': self.row('retention', {'replacement': content})})
                self.assertEqual(result['counts']['incorrect'], 1)
        result = self.score({'retention': self.row('retention', {'replacement': '{ "value": 14 }'})})
        self.assertEqual(result['counts']['correct'], 1)

    def test_duplicate_keys_extra_fields_and_raw_envelope_are_refused(self):
        for raw in ('{"replacement":null,"replacement":null}',
                    '{"replacement":null,"extra":0}', '[]', 'not json'):
            with self.subTest(raw=raw):
                row = dict(self.rows['features'], response=raw)
                self.assertEqual(self.score({'features': row})['counts']['invalid'], 1)

    def test_mismatched_request_or_foreign_case_fails_closed(self):
        for rows in ({'native': self.rows['features']},
                     {'features': dict(self.rows['features'], request_sha256='f' * 64)},
                     {'features': dict(self.rows['features'], status='unknown')}):
            with self.subTest(rows=list(rows)), self.assertRaises(DevelopmentError):
                self.score(rows)
        with self.assertRaises(DevelopmentError):
            evaluate_saved(self.rows, expected_bundle_sha256='f' * 64)

    def test_refused_record_cannot_hide_response_content(self):
        row = dict(self.rows['features'], status='refused')
        with self.assertRaises(DevelopmentError):
            self.score({'features': row})

    def test_cli_roundtrip_and_strict_record_inventory(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'conflict_coding_development.py'
        export = subprocess.check_output([sys.executable, str(script), 'export'], timeout=20)
        self.assertEqual(json.loads(export), self.bundle)
        command = [sys.executable, str(script), 'evaluate', '--bundle-sha256', self.bundle['bundle_sha256']]
        replay = subprocess.check_output(command, input=json.dumps(self.rows).encode(), timeout=20)
        self.assertEqual(json.loads(replay), self.score())
        bad = subprocess.run(command, input=b'{"features":null,"features":null}', capture_output=True, timeout=20)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(json.loads(bad.stdout)['status'], 'invalid_input')


if __name__ == '__main__':
    unittest.main()
