"""Validate the benign authored pilot; do not run models or evaluate task quality."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent / 'fixtures' / 'd03-multicandidate-pilot'


class DevelopmentCohortTests(unittest.TestCase):
    def test_separate_reference_and_balanced_inventory(self):
        inputs = json.loads((ROOT / 'inputs.json').read_bytes())
        refs = json.loads((ROOT / 'draft-reference.json').read_bytes())
        self.assertEqual(inputs['scope'], 'authored_synthetic_benign_development_only')
        self.assertFalse(inputs['execution_enabled'])
        self.assertFalse(refs['independently_adjudicated'])
        self.assertFalse(refs['held_out'])
        groups = inputs['families']
        self.assertEqual(len(groups), 16)
        self.assertEqual(len({g['family_id'] for g in groups}), len(groups))
        self.assertEqual(set(refs['families']), {g['family_id'] for g in groups})
        positions = [0] * 4
        no_match = 0
        for group in groups:
            self.assertEqual(set(group), {'family_id', 'query', 'candidates'})
            candidates = group['candidates']
            self.assertEqual(len(candidates), 4)
            self.assertEqual(len({c['candidate_id'] for c in candidates}), 4)
            self.assertTrue(all(set(c) == {'candidate_id', 'title', 'body'} for c in candidates))
            reference = refs['families'][group['family_id']]
            self.assertEqual(set(reference['relations']), {c['candidate_id'] for c in candidates})
            same = [i for i, c in enumerate(candidates)
                    if reference['relations'][c['candidate_id']] == 'same_outcome_same_scope']
            if same:
                self.assertEqual(len(same), 1)
                positions[same[0]] += 1
            else:
                no_match += 1
        self.assertEqual(positions, [3, 3, 3, 3])
        self.assertEqual(no_match, 4)


if __name__ == '__main__':
    unittest.main()
