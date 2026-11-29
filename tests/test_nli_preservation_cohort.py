import copy
import hashlib
import json
import unittest
from pathlib import Path

from nli_preservation_cohort import (CohortError, load, validate, measure,
                                      exact_match, lexical_match)

FIXTURE = Path(__file__).parent / 'fixtures' / 'nli-preservation-v1.json'


class CohortTests(unittest.TestCase):
    def test_frozen_split_and_labels(self):
        cohort = load(FIXTURE)
        rows = validate(cohort)
        self.assertEqual(len(rows), 48)
        self.assertEqual({r['family'] for r in rows if r['split'] == 'development'},
                         {'checks', 'privacy', 'retry', 'review'})
        self.assertEqual({r['family'] for r in rows if r['split'] == 'evaluation'},
                         {'provenance', 'rollback', 'retention', 'scope'})
        for split in ('development', 'evaluation'):
            self.assertEqual(sum(r['equivalent'] for r in rows if r['split'] == split), 8)
            self.assertEqual(sum(not r['equivalent'] for r in rows if r['split'] == split), 16)

    def test_reference_cannot_be_relabelled(self):
        cohort = load(FIXTURE)
        cohort['groups'][0]['variants'][0]['equivalent'] = False
        with self.assertRaises(CohortError):
            validate(cohort)

    def test_duplicate_or_cross_split_text_refused(self):
        cohort = load(FIXTURE)
        for change in ('family', 'text', 'variant'):
            bad = copy.deepcopy(cohort)
            a, b = bad['groups'][0], bad['groups'][-1]
            if change == 'family':
                b['family'] = a['family']
            elif change == 'text':
                b['source'] = a['source']
                b['variants'][0]['text'] = a['source']
            else:
                b['variants'][1]['text'] = a['variants'][1]['text']
            with self.subTest(change=change), self.assertRaises(CohortError):
                validate(bad)

    def test_unknown_schema_extra_fields_and_nonbool_labels_refused(self):
        cohort = load(FIXTURE)
        for change in ('scope', 'extra', 'label', 'missing'):
            bad = copy.deepcopy(cohort)
            if change == 'scope':
                bad['scope'] = 'live'
            elif change == 'extra':
                bad['groups'][0]['private_log'] = 'data'
            elif change == 'label':
                bad['groups'][0]['variants'][0]['equivalent'] = 1
            else:
                bad['groups'][0]['variants'].pop()
            with self.subTest(change=change), self.assertRaises(CohortError):
                validate(bad)

    def test_lexical_baseline_is_not_a_semantic_oracle(self):
        self.assertTrue(exact_match('same', 'same'))
        self.assertFalse(exact_match('same', 'Same'))
        self.assertTrue(lexical_match('Do not merge draft pull requests before review.', 'Do merge draft pull requests before review.'))
        self.assertFalse(lexical_match('Keep the audit logs.', 'Use a CPU runner.'))

    def test_report_binds_text_and_reports_each_split_separately(self):
        report = measure(load(FIXTURE))
        self.assertEqual(report['fixture_sha256'], hashlib.sha256(json.dumps(load(FIXTURE), sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest())
        self.assertEqual(report['fixture_sha256'], 'c6d9af358547ee6a6a7deedf5b464091f5d624b55947c72847cd7fc7349f37df')
        self.assertEqual(set(report['splits']), {'development', 'evaluation'})
        expected = {'development': (19, 1), 'evaluation': (18, 2)}
        for split, (correct, false_accept) in expected.items():
            row = report['splits'][split]['overall']
            self.assertEqual(row['baseline']['correct'], 20)
            self.assertEqual(row['baseline']['false_acceptance']['numerator'], 0)
            self.assertEqual(row['challenger']['correct'], correct)
            self.assertEqual(row['challenger']['false_acceptance']['numerator'], false_accept)
        for row in report['splits'].values():
            self.assertEqual(row['overall']['eligible'], 24)
            self.assertEqual(row['overall']['baseline']['false_acceptance']['denominator'], 16)
            self.assertEqual(row['overall']['challenger']['false_rejection']['denominator'], 8)
            self.assertEqual(row['overall']['resource_deltas']['runner_seconds']['paired_known'], 0)
        self.assertFalse(report['independent_labels_verified'])
        self.assertFalse(report['model_executed'])
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['write_authorized'])
