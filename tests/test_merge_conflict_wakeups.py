"""Public PR trigger coverage is separate from receiving workflow execution."""

import base64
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
