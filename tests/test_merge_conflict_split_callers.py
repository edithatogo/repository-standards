"""A narrow PR-target policy must not restrict the other detection wakeups."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import estate_evidence as evidence
import merge_conflict_enroll as enroll
import merge_conflict_wakeups as audit
from merge_conflict_controller import ControllerError
from test_estate_evidence import SHA
from test_merge_conflict_wakeups import CALLER, NAME, ExecutionFixture, TargetFixture


PR_CALLER = '.github/workflows/merge-conflict-pr-target.yml'
PR_NAME = 'Merge conflict PR target reconciliation'
REVISION = 'c' * 40
REPOSITORY = Path(__file__).resolve().parents[1]


def split_primary(*, uv=False):
    return enroll.render(REVISION, 'main', ['CI'], uv_runtime=uv,
                         owner_only_pr_target=True, complete_wakeups=True,
                         separate_pr_target=True)


class SplitFixture(TargetFixture, ExecutionFixture):
    def __init__(self, *, uv=False):
        super().__init__()
        self.files[CALLER] = split_primary(uv=uv)
        self.target_files[CALLER] = self.files[CALLER]
        self.files[PR_CALLER] = enroll.render_pr_target(REVISION, uv_runtime=uv)
        self.workflows.append(dict(id=3, name=PR_NAME, path=PR_CALLER, state='active'))
        self.run.update(workflow_id=3, path=PR_CALLER, event='pull_request_target')
        if uv:
            self.run['referenced_workflows'][0]['path'] = self.run['referenced_workflows'][0]['path'].replace(
                'reconcile.yml@', 'reconcile-uv.yml@')


class SplitCallers(unittest.TestCase):
    def inspect(self, api, *, runs=()):
        return audit.inspect(api, NAME, 12, SHA, target_branch=api.target,
                             target_head=api.target_sha, witness_runs=runs)

    def test_split_preserves_every_other_event_and_read_only_source(self):
        for uv in (False, True):
            old = evidence.workflow_document(enroll.render(REVISION, 'main', ['CI'],
                uv_runtime=uv, owner_only_pr_target=True, complete_wakeups=True).encode())
            new = evidence.workflow_document(split_primary(uv=uv).encode())
            expected_events = dict(old['on'])
            del expected_events['pull_request_target']
            self.assertEqual(new['on'], expected_events)
            self.assertEqual(new['on']['push'], {'branches': ['**']})
            self.assertEqual(new['permissions'], old['permissions'])
            self.assertEqual(new['concurrency'], old['concurrency'])
            self.assertEqual(new['jobs']['reconcile']['uses'], old['jobs']['reconcile']['uses'])
            self.assertEqual(new['jobs']['reconcile']['with'], old['jobs']['reconcile']['with'])
            self.assertNotIn('pull_request_target', new['jobs']['reconcile']['if'])
            self.assertIn("github.event_name != 'workflow_run'", new['jobs']['reconcile']['if'])

    def test_separate_target_has_only_owner_events_and_same_immutable_job(self):
        for uv in (False, True):
            document = evidence.workflow_document(enroll.render_pr_target(REVISION, uv_runtime=uv).encode())
            self.assertEqual(set(document['on']), {'pull_request_target'})
            self.assertEqual(document['name'], PR_NAME)
            self.assertEqual(document['on']['pull_request_target']['types'],
                ['opened', 'reopened', 'synchronize', 'edited', 'ready_for_review',
                 'converted_to_draft', 'labeled', 'unlabeled'])
            self.assertEqual(document['permissions'], {'contents': 'read', 'pull-requests': 'read'})
            self.assertEqual(set(document['jobs']), {'reconcile'})
            job = document['jobs']['reconcile']
            self.assertEqual(set(job), {'cache-mode', 'if', 'uses', 'with'})
            self.assertEqual(job['cache-mode'], 'none')
            self.assertTrue(job['uses'].endswith('@' + REVISION))
            self.assertEqual(job['with'], {'standards_revision': REVISION})
            for guard in ('github.actor == github.repository_owner',
                          'github.triggering_actor == github.repository_owner',
                          'github.event.pull_request.user.login == github.repository_owner',
                          'github.event.pull_request.head.repo.id == github.event.repository.id'):
                self.assertIn(guard, job['if'])
            primary = evidence.workflow_document(split_primary(uv=uv).encode())
            self.assertEqual(document['concurrency'], primary['concurrency'])
            self.assertEqual(job['uses'], primary['jobs']['reconcile']['uses'])

    def test_split_is_explicit_and_requires_the_complete_owner_contract(self):
        args = (REVISION, 'main', ['CI'])
        self.assertEqual(enroll.render(*args), enroll.render(*args, separate_pr_target=False))
        for value in (1, None, 'true'):
            with self.subTest(value=value), self.assertRaises(ControllerError):
                enroll.render(*args, owner_only_pr_target=True, complete_wakeups=True,
                              separate_pr_target=value)
        for owner, complete in ((False, False), (True, False)):
            with self.subTest(owner=owner), self.assertRaises(ControllerError):
                enroll.render(*args, owner_only_pr_target=owner, complete_wakeups=complete,
                              separate_pr_target=True)
        for revision, uv in (('main', False), (REVISION, 1), (REVISION, None)):
            with self.assertRaises(ControllerError):
                enroll.render_pr_target(revision, uv_runtime=uv)

    def test_new_observer_cannot_be_an_upstream_workflow(self):
        with self.assertRaisesRegex(ControllerError, 'invalid_upstream_workflows'):
            enroll.render(REVISION, 'main', [PR_NAME])

    def test_two_output_cli_is_local_and_never_overwrites_either_file(self):
        with tempfile.TemporaryDirectory() as folder:
            primary, target = (Path(folder) / name for name in ('main.yml', 'target.yml'))
            args = ['--revision', REVISION, '--default-branch', 'main', '--workflow-name', 'CI',
                    '--owner-only-pr-target', '--complete-wakeups', '--output', str(primary),
                    '--pr-target-output', str(target)]
            target.write_text('retained')
            with self.assertRaises(FileExistsError):
                enroll.main(args)
            self.assertFalse(primary.exists())
            self.assertEqual(target.read_text(), 'retained')
            target.unlink()
            self.assertEqual(enroll.main(args), 0)
            self.assertEqual(primary.read_text(), split_primary())
            self.assertEqual(target.read_text(), enroll.render_pr_target(REVISION))
            before = (primary.read_bytes(), target.read_bytes())
            with self.assertRaises(FileExistsError):
                enroll.main(args)
            self.assertEqual((primary.read_bytes(), target.read_bytes()), before)

    def test_central_uses_only_the_reviewed_ordinary_caller(self):
        revision = '97f1709129954c437e6cef88f910c3bdaafc3465'
        self.assertEqual((REPOSITORY / CALLER).read_text(), enroll.render(revision, 'main',
            ['Policy gate', 'Pull request integration plan'], owner_only_pr_target=True,
            complete_wakeups=True, separate_pr_target=True, retain_pending=True))
        # An owner-only provider policy rejects bot PR events before job guards.
        self.assertFalse((REPOSITORY / PR_CALLER).exists())
        for path in (REPOSITORY / '.github/workflows').glob('*.y*ml'):
            source = path.read_bytes()
            if b'reusable-merge-conflict-reconcile' in source:
                self.assertNotIn('pull_request_target', evidence.workflow_document(source)['on'], path.name)

    def test_separate_caller_changes_trigger_existing_controller_qualification(self):
        document = evidence.workflow_document((REPOSITORY /
            '.github/workflows/conflict-controller-qualification.yml').read_bytes())
        self.assertIn(PR_CALLER, document['on']['pull_request']['paths'])

    def test_installed_pair_is_not_witnessed_or_policy_qualified(self):
        for uv in (False, True):
            report = self.inspect(SplitFixture(uv=uv))
            self.assertEqual(report['status'], 'covered')
            self.assertEqual(report['direct_pr_target'], 'owner_only')
            self.assertEqual(report['pr_target_caller']['status'], 'installed')
            self.assertEqual(report['pr_target_caller']['path'], PR_CALLER)
            self.assertTrue(report['pr_target_and_eligibility_edits'])
            self.assertTrue(report['target_branch_pushes'])
            self.assertFalse(report['actions_policy_verified'])
            self.assertEqual(report['execution']['witnessed_event_classes'], [])
            self.assertFalse(report['execution']['all_relevant_events_witnessed'])
            self.assertFalse(report['estate_coverage_verified'])

    def test_absent_inactive_or_ambiguous_registration_does_not_grant_target_coverage(self):
        for state in ('absent', 'disabled_manually', 'ambiguous'):
            api = SplitFixture()
            if state == 'absent':
                api.workflows.pop()
            elif state == 'ambiguous':
                api.workflows.append(dict(api.workflows[-1], id=4))
            else:
                api.workflows[-1]['state'] = state
            report = self.inspect(api)
            self.assertEqual(report['direct_pr_target'], 'absent')
            self.assertNotEqual(report['pr_target_caller']['status'], 'installed')
            self.assertFalse(report['pr_target_and_eligibility_edits'])
            self.assertTrue(report['target_branch_pushes'])

    def test_unavailable_separate_bytes_leave_a_scoped_gap(self):
        api = SplitFixture()
        original = api.get
        with patch.object(api, 'get', side_effect=lambda path: evidence.Reply(404, {})
                          if '/contents/' + PR_CALLER in path else original(path)):
            report = self.inspect(api)
        self.assertEqual(report['direct_pr_target'], 'absent')
        self.assertEqual(report['pr_target_caller']['status'], 'unavailable')
        self.assertTrue(report['target_branch_pushes'])

    def test_unknown_separate_registration_state_is_not_reported_as_inactive(self):
        api = SplitFixture()
        api.workflows[-1]['state'] = 'future_state'
        report = self.inspect(api)
        self.assertEqual(report['pr_target_caller']['reason'], 'workflow_state_unknown')
        self.assertEqual(report['direct_pr_target'], 'absent')

    def test_unreviewed_target_guards_permissions_jobs_and_pin_are_not_installed(self):
        original = enroll.render_pr_target(REVISION)
        for before, after in (
            ('github.actor ==', 'github.actor !='), ('github.triggering_actor ==', 'github.triggering_actor !='),
            ('user.login ==', 'user.login !='), ('head.repo.id ==', 'head.repo.id !='),
            ('contents: read', 'contents: write'), ('cache-mode: none', 'cache-mode: write'),
            ('    with:', '    secrets: inherit\n    with:'), ('@' + REVISION, '@main'),
            ('    with:', '    steps: []\n    with:'), ('synchronize, edited', 'synchronize'),
        ):
            api = SplitFixture()
            api.files[PR_CALLER] = original.replace(before, after)
            with self.subTest(before=before):
                report = self.inspect(api)
                self.assertNotEqual(report['pr_target_caller']['status'], 'installed')
                self.assertEqual(report['direct_pr_target'], 'absent')

    def test_split_callers_must_have_coherent_immutable_pins(self):
        api = SplitFixture()
        api.files[PR_CALLER] = enroll.render_pr_target('d' * 40)
        report = self.inspect(api)
        self.assertEqual(report['pr_target_caller']['reason'], 'split_source_mismatch')
        self.assertEqual(report['direct_pr_target'], 'absent')

    def test_combined_and_separate_pr_events_are_not_silently_double_counted(self):
        api = SplitFixture()
        api.files[CALLER] = enroll.render(REVISION, 'main', ['CI'], owner_only_pr_target=True,
                                        complete_wakeups=True)
        with self.assertRaisesRegex(ControllerError, 'duplicate_pr_target_callers'):
            self.inspect(api)

    def test_separate_native_witness_uses_default_source_for_nondefault_target(self):
        for uv in (False, True):
            api = SplitFixture(uv=uv)
            report = self.inspect(api, runs=[99])
            row = report['execution']['runs'][0]
            self.assertEqual(row['outcome'], 'execution_observed')
            self.assertEqual(row['caller_path'], PR_CALLER)
            self.assertEqual(row['head'], SHA)
            self.assertFalse(row['source_is_target_branch'])
            self.assertEqual(report['execution']['witnessed_event_classes'], ['pull_request_target'])
            self.assertFalse(report['execution']['activity_types_verified'])
            self.assertFalse(report['actions_policy_verified'])
            self.assertFalse(any('/contents/' + PR_CALLER in path and api.target_sha in path
                                 for path in api.paths))

    def test_wrong_caller_identity_or_skipped_job_cannot_be_a_split_witness(self):
        for change in ('workflow_id', 'path', 'event', 'step', 'pin'):
            api = SplitFixture()
            if change == 'workflow_id':
                api.run['workflow_id'] = 1
            elif change == 'path':
                api.run['path'] = CALLER
            elif change == 'event':
                api.run.update(event='push', head_branch=api.target, head_sha=api.target_sha)
                api.job['head_sha'] = api.target_sha
            elif change == 'step':
                api.job['steps'][0]['conclusion'] = 'skipped'
            else:
                api.run['referenced_workflows'][0]['sha'] = 'd' * 40
            with self.subTest(change=change):
                self.assertEqual(self.inspect(api, runs=[99])['execution']['witnessed_event_classes'], [])

    def test_other_event_witnesses_still_use_original_caller(self):
        for event in ('workflow_run', 'schedule', 'workflow_dispatch', 'push'):
            api = SplitFixture()
            api.run.update(event=event, workflow_id=1, path=CALLER)
            if event in ('workflow_dispatch', 'push'):
                api.run.update(head_branch=api.target, head_sha=api.target_sha)
                api.job['head_sha'] = api.target_sha
            with self.subTest(event=event):
                report = self.inspect(api, runs=[99])
                self.assertEqual(report['execution']['witnessed_event_classes'], [event])
                self.assertEqual(report['execution']['runs'][0]['caller_path'], CALLER)


if __name__ == '__main__':
    unittest.main()
