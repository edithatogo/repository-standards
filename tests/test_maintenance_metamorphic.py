"""Small deterministic metamorphic relations over synthetic maintenance inputs.

No new test dependency, private data, provider calls, or remote writes.
"""
import hashlib
import itertools
import json
import unittest

from merge_conflict_repair import propose_repair
from pr_integration_plan import plan


def encode(value, *, reverse=False):
    keys = sorted(value, reverse=reverse)
    return (json.dumps({key: value[key] for key in keys}) + '\n').encode()


def proposal(ancestor, head, base, *, reverse=False):
    return propose_repair(
        path='src/options.json', allowed_paths=['src/options.json'],
        ancestor=encode(ancestor, reverse=reverse),
        head=encode(head, reverse=reverse),
        base=encode(base, reverse=reverse),
    )


def observation(number, **changes):
    return {
        'number': number, 'isDraft': False, 'isCrossRepository': False,
        'baseRefName': 'main', 'baseRefOid': 'a' * 40, 'headRefOid': 'b' * 40,
        'labels': [], 'reviewDecision': '', 'mergeable': 'MERGEABLE',
        'mergeStateStatus': 'CLEAN',
        'statusCheckRollup': [{'status': 'COMPLETED', 'conclusion': 'SUCCESS'}],
        **changes,
    }


class MaintenanceMetamorphicTests(unittest.TestCase):
    def test_independent_json_edits_are_semantically_symmetric(self):
        for left, right in itertools.product((-2, 2, 7), (3, 5)):
            ancestor = {'left': 0, 'right': 0}
            head = {'left': left, 'right': 0}
            base = {'left': 0, 'right': right}
            expected = {'left': left, 'right': right}
            original = proposal(ancestor, head, base)
            for reverse, exchange in itertools.product((False, True), repeat=2):
                with self.subTest(left=left, right=right, reverse=reverse,
                                  exchange=exchange):
                    h, b = (base, head) if exchange else (head, base)
                    result = proposal(ancestor, h, b, reverse=reverse)
                    self.assertEqual(result['disposition'], 'candidate')
                    candidate = result['candidate']
                    self.assertEqual(json.loads(candidate['content']), expected)
                    self.assertEqual(candidate['content'], original['candidate']['content'])
                    self.assertEqual(candidate['input_sha256'], {
                        name: hashlib.sha256(encode(value, reverse=reverse)).hexdigest()
                        for name, value in (('ancestor', ancestor), ('head', h), ('base', b))
                    })
                    self.assertFalse(result['write_authorized'])
                    self.assertFalse(result['merge_authorized'])

    def test_unrelated_edit_does_not_remove_same_key_conflict(self):
        ancestor = {'conflict': 0, 'unrelated': 0}
        head = {'conflict': 1, 'unrelated': 0}
        for unrelated in (0, 8, -4):
            base = {'conflict': 2, 'unrelated': unrelated}
            for h, b in ((head, base), (base, head)):
                with self.subTest(unrelated=unrelated, h=h):
                    result = proposal(ancestor, h, b)
                    self.assertEqual(result['disposition'], 'hold')
                    self.assertEqual(result['reason'], 'json_value_conflict')
                    self.assertIsNone(result['candidate'])
                    self.assertFalse(result['write_authorized'])

    def test_inventory_permutations_preserve_canonical_plan(self):
        rows = [
            observation(2),
            observation(5, mergeStateStatus='BEHIND'),
            observation(3, mergeable='CONFLICTING', mergeStateStatus='DIRTY'),
            observation(1, isDraft=True),
        ]
        expected = plan(rows, 'main')
        self.assertEqual(
            [row['disposition'] for row in expected['pull_requests']],
            ['hold', 'inspect_merge_candidate', 'inspect_conflict', 'inspect_base_update'],
        )
        for order in itertools.permutations(rows):
            with self.subTest(numbers=[row['number'] for row in order]):
                self.assertEqual(plan(list(order), 'main'), expected)
                self.assertFalse(expected['write_authorized'])

    def test_hold_label_addition_never_creates_a_merge_candidate(self):
        for labels in ([], [{'name': 'documentation'}]):
            for state, mergeable in (('CLEAN', 'MERGEABLE'), ('BEHIND', 'MERGEABLE'),
                                     ('DIRTY', 'CONFLICTING')):
                row = observation(1, labels=labels, mergeStateStatus=state,
                                  mergeable=mergeable)
                self.assertNotEqual(plan([row], 'main')['pull_requests'][0]['disposition'],
                                    'hold')
                for hold in ('hold', 'MANUAL-REVIEW', 'scientific-hold'):
                    with self.subTest(state=state, hold=hold):
                        changed = dict(row, labels=labels + [{'name': hold}])
                        result = plan([changed], 'main')
                        self.assertEqual(result['pull_requests'][0]['disposition'], 'hold')
                        self.assertFalse(result['write_authorized'])

    def test_adding_nonpassing_check_never_preserves_clean_candidate(self):
        row = observation(1)
        self.assertEqual(plan([row], 'main')['pull_requests'][0]['disposition'],
                         'inspect_merge_candidate')
        for check in ({'status': 'COMPLETED', 'conclusion': 'FAILURE'},
                      {'status': 'IN_PROGRESS'}, {'state': 'PENDING'}, {}):
            with self.subTest(check=check):
                changed = dict(row, statusCheckRollup=row['statusCheckRollup'] + [check])
                result = plan([changed], 'main')
                self.assertEqual(result['pull_requests'][0]['disposition'], 'inspect_checks')
                self.assertFalse(result['write_authorized'])


if __name__ == '__main__':
    unittest.main()
