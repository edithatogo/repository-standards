import unittest
from datetime import datetime, UTC, timedelta
from tracker_preflight import preflight

NOW = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)


def snapshot():
    return {'schema_version': 1, 'repository': 'edithatogo/repository-standards',
            'observed_at': '2026-11-30T23:59:00Z', 'snapshot_complete': True,
            'open_issue_total': 3, 'expected_parents': {'scorecard': 54, 'tooling': 61},
            'issues': [{'number': 54, 'intent': 'scorecard', 'kind': 'parent'},
                       {'number': 61, 'intent': 'tooling', 'kind': 'parent'},
                       {'number': 62, 'intent': 'tooling', 'kind': 'child'}]}


class PreflightTests(unittest.TestCase):
    def test_child_batch_reuses_canonical_parents_without_authority(self):
        result = preflight(snapshot(), 'children', NOW)
        self.assertEqual(result['decision'], 'reuse_canonical_parents')
        self.assertEqual(result['canonical_parents'], {'scorecard': 54, 'tooling': 61})
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['snapshot_verified'])
        self.assertEqual(result, preflight(snapshot(), 'children', NOW))

    def test_parent_creation_is_never_permitted(self):
        self.assertEqual(preflight(snapshot(), 'parents', NOW)['decision'], 'reject_parent_creation')

    def test_duplicate_blocks_child_batch_and_records_rationale(self):
        data = snapshot()
        data['issues'].append({'number': 80, 'intent': 'scorecard', 'kind': 'parent'})
        data['open_issue_total'] += 1
        result = preflight(data, 'children', NOW)
        self.assertEqual(result['decision'], 'hold_parent_reconciliation')
        self.assertEqual(result['closure_candidates'], [{'intent': 'scorecard', 'issue': 80, 'canonical': 54}])
        self.assertFalse(result['write_authorized'])

    def test_incomplete_missing_or_unknown_blocks_all_batches(self):
        for change in (lambda d: d.update(snapshot_complete=False),
                       lambda d: d.update(open_issue_total=5),
                       lambda d: d['issues'][0].update(kind='other', intent=None),
                       lambda d: d['issues'][-1].update(kind='unknown')):
            with self.subTest(change=change):
                data = snapshot()
                change(data)
                self.assertEqual(preflight(data, 'children', NOW)['decision'], 'hold_parent_reconciliation')

    def test_stale_future_and_wrong_policy_are_held(self):
        self.assertEqual(preflight(snapshot(), 'children', NOW + timedelta(minutes=6))['decision'], 'hold_stale_snapshot')
        self.assertEqual(preflight(snapshot(), 'children', NOW - timedelta(minutes=2))['decision'], 'hold_stale_snapshot')
        data = snapshot()
        data['repository'] = 'example/repository'
        with self.assertRaises(ValueError):
            preflight(data, 'children', NOW)
        data = snapshot()
        data['expected_parents']['scorecard'] = 62
        with self.assertRaises(ValueError):
            preflight(data, 'children', NOW)

    def test_invalid_operation_and_naive_clock_are_rejected(self):
        for operation, clock in [('close', NOW), ('children', NOW.replace(tzinfo=None))]:
            with self.assertRaises(ValueError):
                preflight(snapshot(), operation, clock)
