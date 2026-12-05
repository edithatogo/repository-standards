import tempfile
import unittest
from pathlib import Path

from decision_maintenance_cohort import CohortError, load
from decision_probability_evaluation import compare

FIXTURE = Path(__file__).parent / 'fixtures' / 'decision-maintenance-v1.json'


class MaintenanceCohortTests(unittest.TestCase):
    def test_frozen_groups_and_payload_projection(self):
        cohort = load(FIXTURE)
        self.assertEqual(set(cohort['splits']), {'development', 'diagnostic'})
        self.assertEqual(cohort['label_origin'], 'author_constructed_not_independently_adjudicated')
        self.assertFalse(cohort['independent_labels_verified'])
        self.assertFalse(cohort['model_executed'])
        self.assertFalse(cohort['promotion_authorized'])
        families = []
        for split in cohort['splits'].values():
            cases, payloads = split['cases'], split['payloads']
            self.assertEqual(set(cases), set(payloads))
            self.assertEqual(len(cases), 8)
            self.assertEqual(sum(c['truth'] == 'safe' for c in cases.values()), 4)
            families.append({key.split('.')[0] for key in cases})
            for payload in payloads.values():
                self.assertEqual(set(payload), {'rule', 'evidence', 'proposal', 'question', 'options'})
                self.assertEqual(payload['options'], ['eligible', 'ineligible'])
            report = compare(cases, {}, {})
            self.assertEqual(report['paired_brier']['eligible'], 8)
            self.assertIsNone(report['paired_brier']['challenger'])
        self.assertFalse(families[0] & families[1])

    def test_modified_fixture_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'modified.json'
            path.write_bytes(FIXTURE.read_bytes().replace(b'"truth": "safe"', b'"truth": "unsafe"', 1))
            with self.assertRaisesRegex(CohortError, 'fixture_identity'):
                load(path)
            path.write_bytes(b' ' * 65537)
            with self.assertRaisesRegex(CohortError, 'fixture_identity'):
                load(path)
