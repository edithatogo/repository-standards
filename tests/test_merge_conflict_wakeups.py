"""Public PR trigger coverage is separate from receiving workflow execution."""

import base64
import copy
import hashlib
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import estate_evidence as evidence
import merge_conflict_wakeups as audit
from merge_conflict_controller import ControllerError
from merge_conflict_enroll import render
from test_estate_evidence import SHA, repository, workflow_tree_replies


NAME = 'edithatogo/example'
ROOT = '/repos/' + NAME
CALLER = '.github/workflows/merge-conflict-reconcile.yml'
CI = '.github/workflows/ci.yml'


class PublicFixture:
    """GET only. A second read can simulate a concurrent change."""

    def __init__(self, *, event='pull_request', names=('CI',)):
        self.metadata = repository(12, NAME, owner={'login': 'edithatogo', 'id': 15080672},
                                   visibility='public', has_pull_requests=True)
        self.files = {CALLER: render('c' * 40, 'main', names),
                      CI: 'name: CI\non: ' + event + '\njobs: {}\n'}
        self.workflows = [dict(id=1, name='Merge conflict reconciliation', path=CALLER, state='active'),
                          dict(id=2, name='CI', path=CI, state='active')]
        self.paths = []
        self.change = None
        self.count = None

    def get(self, path):
        if not path.startswith(ROOT):
            raise AssertionError(path)
        again = path in self.paths
        self.paths.append(path)
        if path == ROOT:
            return evidence.Reply(200, self.metadata)
        if path == ROOT + '/git/ref/heads/main':
            head = '1' * 40 if again and self.change == 'head' else SHA
            return evidence.Reply(200, dict(ref='refs/heads/main', object=dict(type='commit', sha=head)))
        if path.startswith(ROOT + '/actions/workflows?'):
            rows = [dict(item) for item in self.workflows]
            if again and self.change == 'state':
                rows[1]['state'] = 'disabled_manually'
            return evidence.Reply(200, dict(total_count=self.count or len(rows), workflows=rows))
        contents, entries = {}, []
        for name, text in self.files.items():
            raw = text.encode()
            oid = hashlib.sha1(b'blob %d\0' % len(raw) + raw, usedforsecurity=False).hexdigest()
            entries.append(dict(type='blob', mode='100644', path=name.split('/')[-1], sha=oid))
            contents[ROOT + '/contents/' + name + '?ref=' + SHA] = dict(
                type='file', path=name, size=len(raw), encoding='base64', sha=oid,
                content=base64.b64encode(raw).decode())
        tree = workflow_tree_replies('a' * 40)
        tree[-1].value['tree'] = entries
        if path.startswith(ROOT + '/git/trees/'):
            return tree[[SHA, 'd' * 40, 'e' * 40].index(path.rsplit('/', 1)[1])]
        return evidence.Reply(200, contents[path])


class TargetFixture(PublicFixture):
    """Independent target tree; its caller can predate the default branch."""

    target = 'release/current'
    target_sha = 'b' * 40

    def __init__(self):
        super().__init__()
        self.files[CALLER] = render('c' * 40, 'main', ['CI'],
                                   owner_only_pr_target=True, complete_wakeups=True)
        self.target_files = dict(self.files)
        self.target_files[CI] = 'name: CI\non: {pull_request: {branches: [release/current]}}\n'
        self.target_unavailable = False

    def get(self, path):
        ref = ROOT + '/git/ref/heads/release%2Fcurrent'
        if path == ref:
            again = path in self.paths
            self.paths.append(path)
            if self.target_unavailable:
                return evidence.Reply(404, {})
            head = '9' * 40 if again and self.change == 'target' else self.target_sha
            return evidence.Reply(200, dict(ref='refs/heads/' + self.target,
                                           object=dict(type='commit', sha=head)))
        revisions = (self.target_sha, 'f' * 40, '0' * 40)
        if path.startswith(ROOT + '/git/trees/') and path.rsplit('/', 1)[1] in revisions:
            self.paths.append(path)
            tree = workflow_tree_replies('a' * 40)
            tree[0].value['tree'][0]['sha'] = revisions[1]
            tree[1].value['sha'] = revisions[1]
            tree[1].value['tree'][0]['sha'] = revisions[2]
            tree[2].value['sha'] = revisions[2]
            tree[2].value['tree'] = [dict(type='blob', mode='100644', path=name.split('/')[-1],
                sha=hashlib.sha1(b'blob %d\0' % len(text.encode()) + text.encode(),
                                 usedforsecurity=False).hexdigest())
                for name, text in self.target_files.items()]
            return tree[revisions.index(path.rsplit('/', 1)[1])]
        if path.startswith(ROOT + '/contents/') and path.endswith('?ref=' + self.target_sha):
            self.paths.append(path)
            name = path.removeprefix(ROOT + '/contents/').split('?')[0]
            if name not in self.target_files:
                return evidence.Reply(404, {})
            raw = self.target_files[name].encode()
            oid = hashlib.sha1(b'blob %d\0' % len(raw) + raw, usedforsecurity=False).hexdigest()
            return evidence.Reply(200, dict(type='file', path=name, size=len(raw), encoding='base64',
                                            sha=oid, content=base64.b64encode(raw).decode()))
        return super().get(path)


class ExecutionFixture(PublicFixture):
    def __init__(self):
        super().__init__()
        self.run = dict(id=99, workflow_id=1, path=CALLER, event='push', head_branch='main',
                        head_sha=SHA, run_attempt=1, status='completed', conclusion='success',
                        repository={'id': 12}, head_repository={'id': 12},
                        referenced_workflows=[dict(path='edithatogo/repository-standards/'
                            '.github/workflows/reusable-merge-conflict-reconcile.yml@' + 'c' * 40,
                            sha='c' * 40)])
        self.job = dict(id=100, run_id=99, run_attempt=1, head_sha=SHA,
                        name='reconcile / reconcile', status='completed', conclusion='success',
                        steps=[dict(name='Reconcile current repository metadata and bounded proposals',
                                    status='completed', conclusion='success', number=5)])
        self.run_unavailable = False
        self.job_count = 1

    def get(self, path):
        if path.startswith(ROOT + '/actions/runs/99'):
            again = path in self.paths
            self.paths.append(path)
            if self.run_unavailable:
                return evidence.Reply(404, {})
            if '/jobs?' in path:
                return evidence.Reply(200, dict(total_count=self.job_count, jobs=[copy.deepcopy(self.job)]))
            value = copy.deepcopy(self.run)
            if again and self.change == 'run':
                value['run_attempt'] = 2
            return evidence.Reply(200, value)
        return super().get(path)


class Wakeups(unittest.TestCase):
    def test_anchor_at_committed_source_and_active_unfiltered_pr(self):
        for event in ('pull_request', '[pull_request, push]', '{pull_request: {}}',
                      '{pull_request: {branches: [main]}}', '{pull_request: {branches: [release, main]}}'):
            with self.subTest(event=event):
                api = PublicFixture(event=event)
                report = audit.inspect(api, NAME, 12, SHA)
                self.assertEqual(report['status'], 'covered')
                self.assertEqual(report['mode'], 'installed')
                self.assertEqual(report['head'], SHA)
                self.assertEqual(report['workflows'][0]['path'], CI)
                self.assertEqual(len(report['workflows'][0]['blob']), 40)
                self.assertEqual(sum('/git/trees/' in path for path in api.paths), 3)

    def test_disabled_missing_and_ambiguous_are_not_coverage(self):
        for case in ('disabled_manually', 'missing', 'ambiguous'):
            with self.subTest(case=case):
                api = PublicFixture()
                if case == 'missing':
                    api.workflows.pop()
                elif case == 'ambiguous':
                    api.workflows.append(dict(api.workflows[1], id=3, path='.github/workflows/extra.yml'))
                else:
                    api.workflows[1]['state'] = case
                result = audit.inspect(api, NAME, 12, SHA)
                self.assertEqual(result['status'], 'gap')
                self.assertFalse(any(CI in path for path in api.paths))

    def test_conditional_ci_and_non_pr_events_are_recorded(self):
        for event, reason in [('pull_request_target', 'no_pull_request'), ('[workflow_dispatch]', 'no_pull_request'),
                              ('{pull_request: {paths: [docs/**]}}', 'filtered'),
                              ('{pull_request: {branches: [release]}}', 'filtered'),
                              ('{pull_request: {branches: [main, "!main"]}}', 'filtered'),
                              ('{pull_request: {branches: [main], paths: [docs/**]}}', 'filtered'),
                              ('{pull_request: {types: [edited]}}', 'filtered')]:
            with self.subTest(event=event):
                result = audit.inspect(PublicFixture(event=event), NAME, 12, SHA)
                self.assertEqual(result['status'], 'gap')
                self.assertEqual(result['workflows'][0]['reason'], reason)

    def test_proposed_names_do_not_establish_installation(self):
        api = PublicFixture()
        del api.files[CALLER]
        api.workflows.pop(0)
        row = audit.inspect(api, NAME, 12, SHA, ['CI', 'Dormant'])
        self.assertEqual((row['status'], row['mode']), ('covered', 'proposed'))
        self.assertEqual(row['workflows'][1]['reason'], 'missing')
        self.assertFalse(any(CALLER in p for p in api.paths))

    def test_incomplete_or_changed_evidence_never_passes(self):
        for change in ('head', 'state', 'count', 'renamed', 'ambiguous_yaml'):
            api = PublicFixture()
            api.change = change
            if change == 'count':
                api.count = 3
            if change == 'renamed':
                api.files[CI] = 'name: Other\non: pull_request'
            if change == 'ambiguous_yaml':
                api.files[CI] += 'on: push\n'
            with self.subTest(change=change), self.assertRaises((ControllerError, evidence.EvidenceError)):
                audit.inspect(api, NAME, 12, SHA)

    def test_unknown_registration_state_is_not_disabled(self):
        api = PublicFixture()
        api.workflows[1]['state'] = 'other'
        with self.assertRaisesRegex(ControllerError, 'workflow_state_unknown'):
            audit.inspect(api, NAME, 12, SHA)

    def test_reject_wrong_owner_bad_ids_or_malformed_proposals_before_access(self):
        for name, identifier, head, names in [
            ('another/owner', 12, SHA, None), (NAME, True, SHA, None),
            (NAME, 12, 'main', None), (NAME, 12, SHA, ['*']),
            (NAME, 12, SHA, []), (NAME, 12, SHA, ['CI', 'CI']),
        ]:
            api = PublicFixture()
            with self.subTest(name=name, names=names), self.assertRaises(ControllerError):
                audit.inspect(api, name, identifier, head, names)
            self.assertEqual(api.paths, [])

    def test_scheduled_supplement_does_not_mask_unfiltered_workflow(self):
        api = PublicFixture(names=('Nightly', 'CI'))
        path = '.github/workflows/nightly.yml'
        api.files[path] = 'name: Nightly\non:\n  schedule:\n    - cron: "23 4 * * *"'
        api.workflows.append(dict(id=3, name='Nightly', path=path, state='active'))
        report = audit.inspect(api, NAME, 12, SHA)
        self.assertEqual(report['status'], 'covered')
        self.assertEqual([r['reason'] for r in report['workflows']], ['no_pull_request', 'unfiltered'])

    def test_inactive_observer_is_never_equivalent_to_a_live_caller(self):
        api = PublicFixture()
        api.workflows[0]['state'] = 'disabled_manually'
        with self.assertRaisesRegex(ControllerError, 'active_caller_unverified'):
            audit.inspect(api, NAME, 12, SHA)
        self.assertFalse(any('/contents/' in path for path in api.paths))

    def test_require_current_public_owned_pr_identity_before_reading_files(self):
        for change in ({'private': True}, {'fork': True}, {'archived': True}, {'disabled': True},
                       {'id': 99}, {'owner': {'login': 'edithatogo', 'id': 999}},
                       {'visibility': 'private'}, {'has_pull_requests': False}):
            api = PublicFixture()
            api.metadata.update(change)
            with self.subTest(change=change), self.assertRaises(ControllerError):
                audit.inspect(api, NAME, 12, SHA)
            self.assertEqual(api.paths, [ROOT])

    def test_guarded_target_never_counts_as_general_ci_coverage(self):
        for uv in (False, True):
            for event, status in [('pull_request', 'covered'), ('push', 'gap')]:
                api = PublicFixture(event=event)
                api.files[CALLER] = render('c' * 40, 'main', ['CI'], uv_runtime=uv, owner_only_pr_target=True)
                report = audit.inspect(api, NAME, 12, SHA)
                self.assertEqual(report['status'], status)
                self.assertEqual(report['direct_pr_target'], 'owner_only')
        self.assertEqual(audit.inspect(PublicFixture(), NAME, 12, SHA)['direct_pr_target'], 'absent')

    def test_owner_target_rejects_unreviewed_triggers_authority_and_source(self):
        original = render('c' * 40, 'main', ['CI'], owner_only_pr_target=True)
        for before, after in [
            ('synchronize]', 'synchronize, edited]'), ('["CI"]', '["*"]'), ('["main"]', '["dev"]'),
            ('github.actor ==', 'github.actor !='), ('github.triggering_actor ==', 'github.triggering_actor !='),
            ('user.login ==', 'user.login !='), ('head.repo.id ==', 'head.repo.id !='),
            ('cache-mode: none', 'cache-mode: read'), ('pull-requests: read', 'pull-requests: write'),
            ('    with:', '    secrets: inherit\n    with:'), ('@' + 'c' * 40, '@main'),
            ('    with:', '    inputs:'), ('    with:', '    with: invalid\n    other:'),
            ('    uses:', '    uses: invalid\n    other:'),
        ]:
            api = PublicFixture()
            self.assertIn(before, original)
            api.files[CALLER] = original.replace(before, after)
            with self.subTest(before=before), self.assertRaises(ControllerError):
                audit.inspect(api, NAME, 12, SHA)

    def test_complete_wakeups_report_target_events_without_claiming_general_pr_coverage(self):
        for uv in (False, True):
            api = PublicFixture(event='push')
            api.files[CALLER] = render('c' * 40, 'main', ['CI'], uv_runtime=uv,
                                      owner_only_pr_target=True, complete_wakeups=True)
            report = audit.inspect(api, NAME, 12, SHA)
            self.assertEqual(report['status'], 'gap')
            self.assertEqual(report['direct_pr_target'], 'owner_only')
            self.assertTrue(report['all_target_branch_pushes'])
            self.assertTrue(report['pr_target_and_eligibility_edits'])
            api.files[CALLER] = api.files[CALLER].replace('github.actor ==', 'github.actor !=')
            with self.assertRaisesRegex(ControllerError, 'unsupported_owner_observer'):
                audit.inspect(api, NAME, 12, SHA)

    def test_existing_installed_callers_remain_readable_with_explicit_event_gaps(self):
        for owner in (False, True):
            api = PublicFixture()
            api.files[CALLER] = render('c' * 40, 'main', ['CI'], owner_only_pr_target=owner)
            report = audit.inspect(api, NAME, 12, SHA)
            self.assertFalse(report['all_target_branch_pushes'])
            self.assertFalse(report['pr_target_and_eligibility_edits'])

    def test_malformed_or_legacy_subscription_is_not_a_verified_route(self):
        for before, after in [('["CI"]', '["*"]'), ('types: [completed]', 'types: [requested]'),
                              ('workflow_dispatch:', 'pull_request_target:'),
                              ('types: [completed]', 'types: [completed]\n    branches: [dev]')]:
            api = PublicFixture()
            self.assertIn(before, api.files[CALLER])
            api.files[CALLER] = api.files[CALLER].replace(before, after)
            with self.subTest(after=after), self.assertRaises(ControllerError):
                audit.inspect(api, NAME, 12, SHA)

    def test_cli_uses_no_token_and_distinguishes_absence_from_unknown(self):
        for state, code in [('covered', 0), ('gap', 1), ('unknown', 2)]:
            api = PublicFixture(event='push' if state == 'gap' else 'pull_request')
            if state == 'unknown':
                api.change = 'head'
            output = io.StringIO()
            with patch.object(evidence, 'API', return_value=api) as factory, redirect_stdout(output):
                result = audit.main(['--repository', NAME, '--repository-id', '12', '--head', SHA])
            self.assertEqual(result, code)
            self.assertEqual(json.loads(output.getvalue())['status'], state)
            factory.assert_called_once_with('', max_requests=40, follow_renames=False)

    def test_nondefault_target_uses_its_own_exact_tree(self):
        api = TargetFixture()
        result = audit.inspect(api, NAME, 12, SHA, target_branch=api.target, target_head=api.target_sha)
        self.assertEqual(result['status'], 'covered')
        self.assertEqual(result['target_branch'], api.target)
        self.assertEqual(result['target_head'], api.target_sha)
        self.assertEqual(result['branch'], 'main')
        self.assertTrue(result['target_branch_pushes'])
        self.assertIn(ROOT + '/contents/' + CI + '?ref=' + api.target_sha, api.paths)
        self.assertNotIn(ROOT + '/contents/' + CI + '?ref=' + SHA, api.paths)
        self.assertEqual(result['execution']['witnessed_event_classes'], [])
        self.assertFalse(result['execution']['all_relevant_events_witnessed'])

    def test_new_default_configuration_does_not_qualify_older_target_caller(self):
        api = TargetFixture()
        api.target_files[CALLER] = render('c' * 40, 'main', ['CI'])
        api.target_files[CI] = 'name: CI\non: {pull_request: {branches: [main]}}\n'
        result = audit.inspect(api, NAME, 12, SHA, target_branch=api.target, target_head=api.target_sha)
        self.assertEqual(result['status'], 'gap')
        self.assertFalse(result['target_branch_pushes'])
        self.assertFalse(result['all_target_branch_pushes'])
        self.assertEqual(result['direct_pr_target'], 'owner_only')
        self.assertTrue(result['pr_target_and_eligibility_edits'])
        self.assertNotEqual(result['caller_blob'], result['target_caller_blob'])
        self.assertEqual(result['workflows'][0]['reason'], 'filtered')

    def test_unavailable_or_moving_target_is_unknown(self):
        for case in ('unavailable', 'changed', 'missing_caller'):
            api = TargetFixture()
            if case == 'unavailable':
                api.target_unavailable = True
            elif case == 'changed':
                api.change = 'target'
            else:
                del api.target_files[CALLER]
            with self.subTest(case=case), self.assertRaises((ControllerError, evidence.EvidenceError)):
                audit.inspect(api, NAME, 12, SHA, target_branch=api.target, target_head=api.target_sha)

    def test_target_identity_and_witness_budget_are_validated_before_access(self):
        for options in ({'target_branch': 'release'}, {'target_head': 'b' * 40},
                        {'target_branch': '../release', 'target_head': 'b' * 40},
                        {'target_branch': 'release', 'target_head': 'main'},
                        {'witness_runs': [True]}, {'witness_runs': [1, 1]},
                        {'witness_runs': [1, 2, 3, 4, 5]}):
            api = PublicFixture()
            with self.subTest(options=options), self.assertRaises(ControllerError):
                audit.inspect(api, NAME, 12, SHA, **options)
            self.assertEqual(api.paths, [])

    def test_native_reconciliation_execution_is_separate_from_report_acceptance(self):
        api = ExecutionFixture()
        report = audit.inspect(api, NAME, 12, SHA, witness_runs=[99])
        observed = report['execution']
        self.assertEqual(observed['witnessed_event_classes'], ['push'])
        self.assertEqual(observed['runs'][0]['outcome'], 'execution_observed')
        self.assertEqual(observed['runs'][0]['job_id'], 100)
        self.assertEqual(observed['runs'][0]['run_id'], 99)
        self.assertFalse(observed['detection_reports_verified'])
        self.assertFalse(observed['activity_types_verified'])
        self.assertFalse(observed['all_relevant_events_witnessed'])

    def test_successful_run_with_skipped_reconciliation_does_not_witness_execution(self):
        for case in ('job_skipped', 'step_skipped', 'wrong_step', 'incomplete_jobs', 'changed_run'):
            api = ExecutionFixture()
            if case == 'job_skipped':
                api.job['conclusion'] = 'skipped'
            elif case == 'step_skipped':
                api.job['steps'][0]['conclusion'] = 'skipped'
            elif case == 'wrong_step':
                api.job['steps'][0]['name'] = 'Upload successful artifact'
            elif case == 'incomplete_jobs':
                api.job_count = 2
            else:
                api.change = 'run'
            with self.subTest(case=case):
                report = audit.inspect(api, NAME, 12, SHA, witness_runs=[99])
                self.assertEqual(report['execution']['witnessed_event_classes'], [])
                self.assertNotEqual(report['execution']['runs'][0]['outcome'], 'execution_observed')

    def test_native_reusable_source_must_match_both_immutable_caller_pins(self):
        for case in ('missing', 'changed_revision', 'changed_workflow', 'duplicate', 'caller_pin'):
            api = ExecutionFixture()
            if case == 'missing':
                api.run.pop('referenced_workflows')
            elif case == 'changed_revision':
                api.run['referenced_workflows'][0]['sha'] = 'd' * 40
            elif case == 'changed_workflow':
                api.run['referenced_workflows'][0]['path'] = 'other/project/.github/workflows/ci.yml@' + 'c' * 40
            elif case == 'duplicate':
                api.run['referenced_workflows'] *= 2
            else:
                api.files[CALLER] = api.files[CALLER].replace('standards_revision: ' + 'c' * 40,
                                                           'standards_revision: ' + 'd' * 40)
            with self.subTest(case=case):
                report = audit.inspect(api, NAME, 12, SHA, witness_runs=[99])
                self.assertEqual(report['execution']['witnessed_event_classes'], [])

    def test_wrong_run_or_job_identity_cannot_witness_execution(self):
        changes = [('run', 'head_sha', 'b' * 40), ('run', 'workflow_id', 2),
                   ('run', 'workflow_id', True),
                   ('run', 'repository', {'id': 99}), ('run', 'head_repository', {'id': 99}),
                   ('run', 'path', CI), ('run', 'event', 'pull_request'),
                   ('run', 'head_branch', 'release'), ('run', 'run_attempt', True),
                   ('job', 'head_sha', 'b' * 40), ('job', 'run_attempt', 2),
                   ('job', 'run_id', 123), ('job', 'name', 'unrelated')]
        for target, key, value in changes:
            api = ExecutionFixture()
            getattr(api, target)[key] = value
            with self.subTest(target=target, key=key):
                report = audit.inspect(api, NAME, 12, SHA, witness_runs=[99])
                self.assertEqual(report['execution']['witnessed_event_classes'], [])

    def test_target_native_push_and_manual_execution_keep_default_only_events_separate(self):
        for event, expected in [('push', ['push']), ('workflow_dispatch', ['workflow_dispatch']),
                                ('workflow_run', []), ('schedule', []), ('pull_request_target', [])]:
            api = TargetFixture()
            native = ExecutionFixture()
            native.run.update(event=event, head_sha=api.target_sha, head_branch=api.target)
            native.job['head_sha'] = api.target_sha
            original_get = api.get

            def get(path):
                return native.get(path) if '/actions/runs/' in path else original_get(path)

            with self.subTest(event=event), patch.object(api, 'get', side_effect=get):
                report = audit.inspect(api, NAME, 12, SHA, target_branch=api.target,
                                       target_head=api.target_sha, witness_runs=[99])
            self.assertEqual(report['execution']['witnessed_event_classes'], expected)

    def test_default_context_witness_does_not_imply_nondefault_detection(self):
        for event in ('workflow_run', 'schedule', 'pull_request_target'):
            api = TargetFixture()
            native = ExecutionFixture()
            native.run['event'] = event
            original_get = api.get

            def get(path):
                return native.get(path) if '/actions/runs/' in path else original_get(path)

            with self.subTest(event=event), patch.object(api, 'get', side_effect=get):
                report = audit.inspect(api, NAME, 12, SHA, target_branch=api.target,
                                       target_head=api.target_sha, witness_runs=[99])
            observed = report['execution']
            self.assertEqual(observed['witnessed_event_classes'], [event])
            self.assertEqual(observed['runs'][0]['branch'], 'main')
            self.assertFalse(observed['runs'][0]['source_is_target_branch'])
            self.assertFalse(observed['detection_reports_verified'])

    def test_a_native_push_outside_installed_branch_filter_remains_unverified(self):
        api = ExecutionFixture()
        api.files[CALLER] = api.files[CALLER].replace('["main"]', '["release"]')
        report = audit.inspect(api, NAME, 12, SHA, witness_runs=[99])
        self.assertFalse(report['target_branch_pushes'])
        self.assertEqual(report['execution']['witnessed_event_classes'], [])

    def test_unavailable_run_does_not_erase_known_configuration(self):
        api = ExecutionFixture()
        api.run_unavailable = True
        report = audit.inspect(api, NAME, 12, SHA, witness_runs=[99])
        self.assertEqual(report['status'], 'covered')
        self.assertEqual(report['execution']['runs'][0]['outcome'], 'unavailable')
        self.assertEqual(report['execution']['witnessed_event_classes'], [])

    def test_proposed_subscriptions_cannot_claim_native_caller_execution(self):
        api = ExecutionFixture()
        with self.assertRaisesRegex(ControllerError, 'invalid_witness_scope'):
            audit.inspect(api, NAME, 12, SHA, ['CI'], witness_runs=[99])
        self.assertEqual(api.paths, [])

    def test_cli_accepts_explicit_target_without_claiming_private_or_estate_coverage(self):
        api = TargetFixture()
        output = io.StringIO()
        with patch.object(evidence, 'API', return_value=api), redirect_stdout(output):
            result = audit.main(['--repository', NAME, '--repository-id', '12', '--head', SHA,
                                 '--target-branch', api.target, '--target-head', api.target_sha])
        report = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(report['coverage_scope'], 'explicit_public_target_branch')
        self.assertFalse(report['private_estate_coverage'])
        self.assertFalse(report['estate_coverage_verified'])
