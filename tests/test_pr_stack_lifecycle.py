"""Stack lifecycle proof over invented, disposable native Git histories."""

import copy
import unittest

import test_merge_conflict_candidate as native
from pr_stack_lifecycle import plan_stack_lifecycle

POLICY = 'a' * 64


class StackLifecycleTests(unittest.TestCase):
    def setUp(self):
        fixture = native.CandidateCliTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.fixture = fixture
        self.base = fixture.commit({'base': b'one'})
        self.parent = fixture.commit({'base': b'one', 'parent': b'two'}, self.base)
        self.child = fixture.commit({'base': b'one', 'parent': b'two', 'child': b'three'},
                                    self.parent)
        self.grandchild = fixture.commit(
            {'base': b'one', 'parent': b'two', 'child': b'three', 'grandchild': b'four'},
            self.child)
        self.receiving = fixture.commit({'base': b'one', 'parent': b'two'},
                                        self.base, self.parent)
        self.current = fixture.commit({'base': b'one', 'parent': b'two', 'new-main': b'five'},
                                      self.receiving)
        self.git = fixture.git
        for name, sha in (('main', self.current), ('parent', self.parent),
                          ('child', self.child), ('grandchild', self.grandchild)):
            self.git('update-ref', 'refs/heads/' + name, sha)
        self.parent_row = dict(number=10, head_repository_id=12, head_ref='parent',
                               head_sha=self.parent, base_ref='main',
                               base_sha=self.base, base_ref_sha=self.current,
                               draft=False, held=False, checks_passed=True)
        self.child_row = dict(number=11, head_repository_id=12, head_ref='child',
                              head_sha=self.child, base_ref='parent',
                              base_sha=self.parent, base_ref_sha=self.parent,
                              draft=False, held=False, checks_passed=True)
        self.grandchild_row = dict(number=12, head_repository_id=12, head_ref='grandchild',
                                   head_sha=self.grandchild, base_ref='child',
                                   base_sha=self.child, base_ref_sha=self.child,
                                   draft=False, held=False, checks_passed=True)
        self.snapshot = dict(repository_id=12, default_branch='main', default_sha=self.current,
                             inventory_complete=True, parent=dict(self.parent_row, state='merged'),
                             open_prs=[self.child_row, self.grandchild_row],
                             receipt=dict(tested_base_sha=self.base, tested_head_sha=self.parent,
                                          receiving_commit_sha=self.receiving,
                                          tested_tree_sha=self.git('rev-parse', self.receiving + '^{tree}'),
                                          verified_fixture=True))

    def plan(self, **kw):
        args = dict(repo=self.fixture.repo, snapshot=self.snapshot,
                    fresh=copy.deepcopy(self.snapshot), policy_digest=POLICY, scope='synthetic')
        args.update(kw)
        before = self.git('show-ref')
        report = plan_stack_lifecycle(**args)
        self.assertEqual(self.git('show-ref'), before)
        for field in ('evidence_authenticated', 'remote_freshness_verified', 'write_authorized',
                      'merge_authorized', 'retarget_authorized', 'delete_authorized',
                      'inference_authorized'):
            self.assertIs(report[field], False)
        return report

    def test_before_merge_identifies_all_dependents_including_drafts(self):
        self.git('update-ref', 'refs/heads/main', self.base)
        self.snapshot.update(default_sha=self.base, receipt=None,
                             parent=dict(self.parent_row, state='open', base_ref_sha=self.base),
                             open_prs=[dict(self.parent_row, base_ref_sha=self.base),
                                       dict(self.child_row, draft=True), self.grandchild_row])
        report = self.plan()
        self.assertEqual(report['direct_dependents'], [11])
        self.assertEqual(report['descendants'], [11, 12])
        self.assertEqual(report['retirement'], 'hold')
        self.assertEqual(report['reason'], 'dependent_prs_present')
        self.assertTrue(all(row['status'] == 'held' for row in report['retargets']))

    def test_receiving_merge_proves_only_direct_child_retarget_inspection(self):
        report = self.plan()
        self.assertIs(report['receiving_verified_fixture'], True)
        self.assertEqual(report['retirement'], 'hold')
        self.assertEqual(report['direct_dependents'], [11])
        rows = {row['number']: row for row in report['retargets']}
        self.assertEqual(rows[11]['status'], 'inspect_retarget')
        self.assertEqual(rows[11]['head_sha'], self.child)
        self.assertEqual(rows[11]['proposed_base_sha'], self.current)
        self.assertEqual(rows[11]['merge_base_sha'], self.parent)
        self.assertEqual(rows[12]['status'], 'held')

    def test_missing_old_branch_never_substitutes_historic_base_for_live_base(self):
        self.git('update-ref', '-d', 'refs/heads/parent')
        self.snapshot['open_prs'][0]['base_ref_sha'] = None
        report = self.plan()
        self.assertEqual(report['retirement'], 'hold')
        self.assertEqual(report['retargets'][0]['status'], 'inspect_retarget')
        self.assertIsNone(report['retargets'][0]['old_live_base_sha'])
        self.assertEqual(report['retargets'][0]['merge_base_sha'], self.parent)

    def test_no_dependents_is_inspection_not_permission_to_delete(self):
        self.snapshot['open_prs'] = []
        report = self.plan()
        self.assertEqual(report['retirement'], 'inspect_retirement')
        self.assertIs(report['receiving_verified_fixture'], True)

    def test_missing_or_changed_receipt_or_current_ref_holds(self):
        original = copy.deepcopy(self.snapshot)
        for change in ({'tested_tree_sha': 'f' * 40}, {'tested_head_sha': self.child},
                       {'verified_fixture': False}, {'receiving_commit_sha': self.parent}):
            with self.subTest(change=change):
                self.snapshot = copy.deepcopy(original)
                self.snapshot['receipt'].update(change)
                report = self.plan()
                self.assertFalse(report['receiving_verified_fixture'])
                self.assertEqual(report['retirement'], 'hold')
                self.assertTrue(all(row['status'] != 'inspect_retarget' for row in report['retargets']))
        self.snapshot = copy.deepcopy(original)
        self.git('update-ref', 'refs/heads/main', self.receiving)
        self.assertEqual(self.plan()['retirement'], 'hold')

    def test_changed_child_merge_base_or_ref_cannot_retarget(self):
        self.git('update-ref', 'refs/heads/child', self.grandchild)
        self.assertEqual(self.plan()['retirement'], 'hold')
        self.assertTrue(all(row['status'] != 'inspect_retarget' for row in self.plan()['retargets']))
        self.git('update-ref', 'refs/heads/child', self.child)
        self.git('update-ref', 'refs/heads/main', self.grandchild)
        self.snapshot['default_sha'] = self.grandchild
        self.snapshot['parent']['base_ref_sha'] = self.grandchild
        self.assertTrue(all(row['status'] != 'inspect_retarget' for row in self.plan()['retargets']))

    def test_draft_hold_failed_checks_and_fork_remain_dependents(self):
        original = copy.deepcopy(self.snapshot)
        for change in ({'draft': True}, {'held': True}, {'checks_passed': False},
                       {'head_repository_id': 99}):
            with self.subTest(change=change):
                self.snapshot = copy.deepcopy(original)
                self.snapshot['open_prs'][0].update(change)
                report = self.plan()
                self.assertEqual(report['retirement'], 'hold')
                self.assertIn(11, report['direct_dependents'])
                self.assertNotEqual(report['retargets'][0]['status'], 'inspect_retarget')

    def test_duplicate_head_reuse_and_cycles_hold(self):
        original = copy.deepcopy(self.snapshot)
        self.snapshot['open_prs'].append(dict(self.child_row, number=13, head_ref='parent',
                                             head_sha=self.parent, base_ref='main',
                                             base_sha=self.current, base_ref_sha=self.current))
        self.assertEqual(self.plan()['retirement'], 'hold')
        self.assertFalse(self.plan()['receiving_verified_fixture'])
        self.snapshot = copy.deepcopy(original)
        self.snapshot['open_prs'][0].update(base_ref='grandchild',
                                           base_sha=self.grandchild, base_ref_sha=self.grandchild)
        self.assertEqual(self.plan()['retirement'], 'hold')
        self.assertFalse(self.plan()['receiving_verified_fixture'])

    def test_incomplete_changed_or_unknown_inventory_never_yields_candidate(self):
        self.snapshot['inventory_complete'] = False
        self.assertEqual(self.plan()['retirement'], 'hold')
        self.snapshot['inventory_complete'] = True
        changed = copy.deepcopy(self.snapshot)
        changed['open_prs'][0]['draft'] = True
        self.assertEqual(self.plan(fresh=changed)['retirement'], 'hold')
        self.assertEqual(self.plan(scope='live')['retirement'], 'hold')
        self.snapshot['open_prs'][0]['held'] = None
        self.assertEqual(self.plan()['retirement'], 'hold')

    def test_squash_or_rebase_shape_does_not_establish_receiving_proof(self):
        squash = self.fixture.commit({'base': b'one', 'parent': b'two'}, self.base)
        self.git('update-ref', 'refs/heads/main', squash)
        self.snapshot['default_sha'] = squash
        self.snapshot['parent']['base_ref_sha'] = squash
        self.snapshot['receipt']['receiving_commit_sha'] = squash
        self.snapshot['receipt']['tested_tree_sha'] = self.git('rev-parse', squash + '^{tree}')
        self.assertFalse(self.plan()['receiving_verified_fixture'])

    def test_recreated_parent_branch_and_changed_historic_base_refuse_candidate(self):
        self.git('update-ref', 'refs/heads/parent', self.child)
        self.assertFalse(self.plan()['receiving_verified_fixture'])
        self.git('update-ref', 'refs/heads/parent', self.parent)
        self.snapshot['open_prs'][0]['base_sha'] = self.base
        report = self.plan()
        self.assertEqual(report['retargets'][0]['status'], 'held')
        self.assertEqual(report['retargets'][0]['reason'], 'comparison_base_not_preserved')

    def test_receiving_child_already_partially_in_default_changes_comparison_base(self):
        integrated = self.fixture.commit({'base': b'one', 'parent': b'two',
                                          'child': b'three'}, self.receiving, self.child)
        self.git('update-ref', 'refs/heads/main', integrated)
        self.snapshot['default_sha'] = integrated
        self.snapshot['parent']['base_ref_sha'] = integrated
        report = self.plan()
        self.assertTrue(report['receiving_verified_fixture'])
        self.assertEqual(report['retargets'][0]['status'], 'held')

    def test_duplicate_numbers_and_missing_native_base_are_not_complete(self):
        original = copy.deepcopy(self.snapshot)
        self.snapshot['open_prs'].append(copy.deepcopy(self.child_row))
        self.assertFalse(self.plan()['receiving_verified_fixture'])
        self.snapshot = original
        self.snapshot['open_prs'][1].update(base_ref='missing', base_ref_sha=None)
        self.assertFalse(self.plan()['receiving_verified_fixture'])
