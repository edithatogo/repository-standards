"""Retain bounded pending wakeups without changing the observer's authority."""

import tempfile
import unittest
from pathlib import Path

import estate_evidence as evidence
import merge_conflict_enroll as enroll
import merge_conflict_wakeups as audit
from merge_conflict_controller import ControllerError
from test_estate_evidence import SHA
from test_merge_conflict_split_callers import PR_CALLER, REVISION, SplitFixture
from test_merge_conflict_wakeups import CALLER, NAME, PublicFixture


class PendingWakeups(unittest.TestCase):
    def assert_retained_isolation(self, legacy, retained):
        self.assertNotIn('  queue:', legacy)
        self.assertEqual(retained.count('  queue: max\n'), 1)
        restored = retained.replace('  queue: max\n', '').replace(
            'group: merge-conflict-reconciliation-pending-v1\n',
            'group: merge-conflict-reconciliation\n')
        self.assertEqual(restored, legacy)
        old = evidence.workflow_document(legacy.encode())
        new = evidence.workflow_document(retained.encode())
        self.assertEqual(new['concurrency'], {
            'group': 'merge-conflict-reconciliation-pending-v1',
            'cancel-in-progress': 'false',
            'queue': 'max',
        })
        del new['concurrency']['queue']
        new['concurrency']['group'] = 'merge-conflict-reconciliation'
        self.assertEqual(new, old)

    def assert_not_qualified(self, report):
        for field in ('actions_policy_verified', 'private_estate_coverage', 'estate_coverage_verified'):
            self.assertFalse(report[field])
        self.assertEqual(report['execution']['runs'], [])
        self.assertEqual(report['execution']['witnessed_event_classes'], [])
        for field in ('detection_reports_verified', 'activity_types_verified',
                      'all_relevant_events_witnessed'):
            self.assertFalse(report['execution'][field])

    def split_fixture(self, *, uv, primary_pending, target_pending):
        api = SplitFixture(uv=uv)
        api.files[CALLER] = enroll.render(
            REVISION, 'main', ['CI'], uv_runtime=uv, owner_only_pr_target=True,
            complete_wakeups=True, separate_pr_target=True, retain_pending=primary_pending)
        api.target_files[CALLER] = api.files[CALLER]
        api.files[PR_CALLER] = enroll.render_pr_target(
            REVISION, uv_runtime=uv, retain_pending=target_pending)
        return api

    def queue_mode(self, text, mode):
        if mode == 'legacy':
            text = text.replace('  queue: max\n', '')
        if mode in ('legacy', 'first_retained'):
            text = text.replace('group: merge-conflict-reconciliation-pending-v1\n',
                                'group: merge-conflict-reconciliation\n')
        return text

    def test_primary_opt_in_isolates_retention_without_changing_other_contracts(self):
        modes = ({}, {'owner_only_pr_target': True},
                 {'owner_only_pr_target': True, 'complete_wakeups': True},
                 {'owner_only_pr_target': True, 'complete_wakeups': True,
                  'separate_pr_target': True})
        for uv in (False, True):
            for mode in modes:
                with self.subTest(uv=uv, mode=mode):
                    legacy = enroll.render(REVISION, 'main', ['CI'], uv_runtime=uv, **mode)
                    self.assertEqual(legacy, enroll.render(
                        REVISION, 'main', ['CI'], uv_runtime=uv, retain_pending=False, **mode))
                    retained = enroll.render(REVISION, 'main', ['CI'], uv_runtime=uv,
                                             retain_pending=True, **mode)
                    self.assert_retained_isolation(legacy, retained)

    def test_pr_target_opt_in_preserves_guard_permissions_and_pins(self):
        for uv in (False, True):
            with self.subTest(uv=uv):
                legacy = enroll.render_pr_target(REVISION, uv_runtime=uv)
                self.assertEqual(legacy, enroll.render_pr_target(
                    REVISION, uv_runtime=uv, retain_pending=False))
                retained = enroll.render_pr_target(REVISION, uv_runtime=uv, retain_pending=True)
                self.assert_retained_isolation(legacy, retained)

    def test_pending_option_requires_an_actual_boolean(self):
        for value in (None, 0, 1, 'true', [], {}):
            with self.subTest(value=value):
                with self.assertRaises(ControllerError):
                    enroll.render(REVISION, 'main', ['CI'], retain_pending=value)
                with self.assertRaises(ControllerError):
                    enroll.render_pr_target(REVISION, retain_pending=value)

    def test_matching_split_queue_policies_are_installed_without_qualification(self):
        for uv in (False, True):
            for mode in ('legacy', 'first_retained', 'isolated'):
                with self.subTest(uv=uv, mode=mode):
                    api = self.split_fixture(uv=uv, primary_pending=True, target_pending=True)
                    for path in (CALLER, PR_CALLER):
                        api.files[path] = self.queue_mode(api.files[path], mode)
                    api.target_files[CALLER] = api.files[CALLER]
                    report = audit.inspect(api, NAME, 12, SHA, target_branch=api.target,
                                           target_head=api.target_sha)
                    self.assertEqual(report['status'], 'covered')
                    self.assertEqual(report['pr_target_caller']['status'], 'installed')
                    self.assertEqual(report['direct_pr_target'], 'owner_only')
                    self.assertTrue(report['target_branch_pushes'])
                    self.assert_not_qualified(report)

    def test_mixed_split_queue_policies_do_not_verify_the_direct_route(self):
        modes = ('legacy', 'first_retained', 'isolated')
        for uv in (False, True):
            for primary, target in ((a, b) for a in modes for b in modes if a != b):
                with self.subTest(uv=uv, primary=primary, target=target):
                    api = self.split_fixture(uv=uv, primary_pending=True, target_pending=True)
                    api.files[CALLER] = self.queue_mode(api.files[CALLER], primary)
                    api.target_files[CALLER] = api.files[CALLER]
                    api.files[PR_CALLER] = self.queue_mode(api.files[PR_CALLER], target)
                    report = audit.inspect(api, NAME, 12, SHA)
                    self.assertEqual(report['status'], 'covered')
                    self.assertEqual(report['pr_target_caller']['status'], 'unverified')
                    self.assertEqual(report['direct_pr_target'], 'absent')
                    self.assertFalse(report['pr_target_and_eligibility_edits'])
                    self.assertTrue(report['target_branch_pushes'])
                    self.assert_not_qualified(report)

    def test_first_retained_combined_contract_remains_recognized(self):
        for uv in (False, True):
            for complete in (False, True):
                with self.subTest(uv=uv, complete=complete):
                    api = PublicFixture()
                    text = enroll.render(REVISION, 'main', ['CI'], uv_runtime=uv,
                                         owner_only_pr_target=True, complete_wakeups=complete,
                                         retain_pending=True)
                    api.files[CALLER] = self.queue_mode(text, 'first_retained')
                    report = audit.inspect(api, NAME, 12, SHA)
                    self.assertEqual(report['direct_pr_target'], 'owner_only')
                    self.assert_not_qualified(report)

    def test_unrecognized_group_or_queue_does_not_verify_direct_route(self):
        for group, queue in (('merge-conflict-reconciliation-other', 'max'),
                             ('merge-conflict-reconciliation-pending-v1', 'single'),
                             ('merge-conflict-reconciliation-pending-v1', None)):
            with self.subTest(group=group, queue=queue):
                api = self.split_fixture(uv=False, primary_pending=True, target_pending=True)
                for path in (CALLER, PR_CALLER):
                    text = api.files[path].replace(
                        'group: merge-conflict-reconciliation-pending-v1\n', f'group: {group}\n')
                    api.files[path] = text.replace('  queue: max\n',
                                                   f'  queue: {queue}\n' if queue else '')
                api.target_files[CALLER] = api.files[CALLER]
                report = audit.inspect(api, NAME, 12, SHA)
                self.assertEqual(report['pr_target_caller']['status'], 'unverified')
                self.assertEqual(report['direct_pr_target'], 'absent')
                self.assert_not_qualified(report)

    def test_plain_and_combined_pending_callers_retain_subscription_recognition(self):
        for uv in (False, True):
            for owner, complete in ((False, False), (True, False), (True, True)):
                with self.subTest(uv=uv, owner=owner, complete=complete):
                    api = PublicFixture()
                    api.files[CALLER] = enroll.render(
                        REVISION, 'main', ['CI'], uv_runtime=uv,
                        owner_only_pr_target=owner, complete_wakeups=complete, retain_pending=True)
                    report = audit.inspect(api, NAME, 12, SHA)
                    self.assertEqual(report['status'], 'covered')
                    self.assertEqual(report['direct_pr_target'], 'owner_only' if owner else 'absent')
                    self.assert_not_qualified(report)

    def test_cli_applies_the_same_pending_policy_to_both_split_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            primary, target = (Path(directory) / name for name in ('primary.yml', 'target.yml'))
            args = ['--revision', REVISION, '--default-branch', 'main', '--workflow-name', 'CI',
                    '--owner-only-pr-target', '--complete-wakeups', '--retain-pending',
                    '--output', str(primary), '--pr-target-output', str(target)]
            self.assertEqual(enroll.main(args), 0)
            outputs = [evidence.workflow_document(path.read_bytes()) for path in (primary, target)]
            self.assertEqual(outputs[0]['concurrency'], outputs[1]['concurrency'])
            self.assertEqual(outputs[0]['concurrency']['queue'], 'max')
            before = [path.read_bytes() for path in (primary, target)]
            with self.assertRaises(FileExistsError):
                enroll.main(args)
            self.assertEqual(before, [path.read_bytes() for path in (primary, target)])
