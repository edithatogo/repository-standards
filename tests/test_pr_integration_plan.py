import json
import unittest

from pr_integration_plan import load_observations, plan, render_summary


def pr(**changes):
    return {
        'number': 7, 'isDraft': False, 'isCrossRepository': False,
        'baseRefName': 'main', 'baseRefOid': 'a' * 40, 'headRefOid': 'b' * 40,
        'labels': [], 'reviewDecision': '', 'mergeable': 'MERGEABLE',
        'mergeStateStatus': 'CLEAN',
        'statusCheckRollup': [{'status': 'COMPLETED', 'conclusion': 'SUCCESS'}],
        **changes,
    }


class IntegrationPlanTests(unittest.TestCase):
    def test_duplicate_keys_nonfinite_and_oversized_inputs_are_rejected(self):
        for raw in (b'[{"number":1,"number":2}]', b'[NaN]', b'[Infinity]',
                    b'{}', b'\xff', b' ' * (4 * 1024 * 1024 + 1)):
            with self.subTest(raw_size=len(raw)), self.assertRaises(ValueError):
                load_observations(raw)
        self.assertEqual(load_observations(json.dumps([pr()]).encode()), [pr()])

    def test_summary_lists_actions_without_untrusted_text_or_authority(self):
        receipt = plan([pr(number=9, mergeable='CONFLICTING', mergeStateStatus='DIRTY',
                           title='<script>untrusted</script>'), pr(number=2)], 'main')
        summary = render_summary(receipt)
        self.assertIn('2 open pull requests', summary)
        self.assertIn('Conflict inspection | 1', summary)
        self.assertIn('PR #9', summary)
        self.assertIn('candidate', summary)
        self.assertIn('No write or merge authority', summary)
        self.assertNotIn('untrusted', summary)

    def test_unknown_or_contradictory_check_shapes_never_look_green(self):
        for check in ({'state': 'SUCCESS', 'status': 'IN_PROGRESS'},
                      {'state': 'SUCCESS', 'conclusion': 'FAILURE'},
                      {'status': 'COMPLETED'}, {}, True):
            with self.subTest(check=check):
                self.assertEqual(plan([pr(statusCheckRollup=[check])], 'main')
                                 ['pull_requests'][0]['disposition'], 'inspect_checks')

    def test_invalid_branch_or_oversized_pr_number_fails(self):
        with self.assertRaises(ValueError):
            plan([pr(number=2**63)], 'main')
        with self.assertRaises(ValueError):
            plan([pr()], '')

    def test_clean_is_only_candidate_never_authorization(self):
        result = plan([pr()], 'main')
        self.assertEqual(result['mode'], 'plan_only')
        self.assertEqual(result['pull_requests'][0]['disposition'], 'inspect_merge_candidate')
        self.assertFalse(result['write_authorized'])

    def test_holds_take_precedence_over_conflict_and_green(self):
        for changes in ({'isDraft': True}, {'isCrossRepository': True},
                        {'labels': [{'name': 'scientific-hold'}]},
                        {'reviewDecision': 'CHANGES_REQUESTED'},
                        {'baseRefName': 'release'}):
            with self.subTest(changes=changes):
                row = plan([pr(mergeable='CONFLICTING', mergeStateStatus='DIRTY', **changes)], 'main')['pull_requests'][0]
                self.assertEqual(row['disposition'], 'hold')

    def test_conflict_behind_and_unknown_are_distinct(self):
        for state, mergeable, expected in (
            ('DIRTY', 'CONFLICTING', 'inspect_conflict'),
            ('BEHIND', 'MERGEABLE', 'inspect_base_update'),
            ('UNKNOWN', 'UNKNOWN', 'wait'),
            ('BLOCKED', 'MERGEABLE', 'hold'),
            ('UNSTABLE', 'MERGEABLE', 'inspect_checks'),
        ):
            with self.subTest(state=state):
                self.assertEqual(plan([pr(mergeStateStatus=state, mergeable=mergeable)], 'main')['pull_requests'][0]['disposition'], expected)

    def test_clean_with_missing_failed_or_pending_checks_is_not_candidate(self):
        for checks in ([], None, [{'status': 'COMPLETED', 'conclusion': 'FAILURE'}],
                       [{'status': 'IN_PROGRESS', 'conclusion': None}],
                       [{'state': 'PENDING'}], [{'state': 'ERROR'}],
                       [{'status': 'COMPLETED', 'conclusion': 'SKIPPED'}]):
            with self.subTest(checks=checks):
                self.assertEqual(plan([pr(statusCheckRollup=checks)], 'main')['pull_requests'][0]['disposition'], 'inspect_checks')

    def test_missing_state_or_identity_is_rejected(self):
        for key in ('mergeable', 'reviewDecision', 'labels', 'headRefOid', 'isDraft', 'isCrossRepository'):
            row = pr()
            del row[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                plan([row], 'main')
        with self.assertRaises(ValueError):
            plan([pr(headRefOid='unknown')], 'main')

    def test_cap_and_duplicate_rows_fail_closed(self):
        with self.assertRaises(ValueError):
            plan([pr(number=n) for n in range(1, 102)], 'main')
        with self.assertRaises(ValueError):
            plan([pr(), pr()], 'main')

    def test_no_raw_untrusted_text_is_retained(self):
        row = plan([pr(title='untrusted', body='secret', labels=[{'name': 'arbitrary text'}])], 'main')['pull_requests'][0]
        self.assertEqual(set(row), {'number', 'base_sha', 'head_sha', 'disposition'})
