"""Credential and event boundaries of the live orchestration, not PR code tests."""

from copy import deepcopy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from merge_conflict_controller import ControllerError
from merge_conflict_enroll import main as enroll, render


ROOT = Path(__file__).resolve().parents[1]


class AutomationTests(unittest.TestCase):
    def load(self, name):
        return yaml.load((ROOT / '.github/workflows' / name).read_text(), Loader=yaml.BaseLoader)

    def assert_observer_caller(self, workflow, *, central=False, revision='a' * 40,
                               workflow_names=('Quality', 'Pull request integration plan')):
        if central:
            expected = render('97f1709129954c437e6cef88f910c3bdaafc3465', 'main',
                              ['Policy gate', 'Pull request integration plan'],
                              owner_only_pr_target=True, complete_wakeups=True,
                              separate_pr_target=True, retain_pending=True)
            self.assertEqual(workflow, yaml.load(expected, Loader=yaml.BaseLoader))
            return
        # Keep the existing observer routes without direct PR execution events.
        self.assertEqual(set(workflow['on']),
                         {'push', 'workflow_run', 'workflow_dispatch', 'schedule'})
        expected_workflows = (['Policy gate', 'Pull request integration plan']
                              if central else list(workflow_names))
        self.assertEqual(workflow['on']['workflow_run'],
                         {'workflows': expected_workflows, 'types': ['completed']})
        self.assertEqual(set(workflow), {'name', 'on', 'permissions', 'concurrency', 'jobs'})
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        self.assertEqual(set(workflow['jobs']), {'reconcile'})
        job = workflow['jobs']['reconcile']
        expected = {'if', 'uses', 'with'}
        expected.add('cache-mode')
        self.assertEqual(job.get('cache-mode'), 'none')
        self.assertEqual(set(job), expected)
        self.assertEqual(set(job['with']), {'standards_revision'})
        if central:
            self.assertEqual(job['uses'], './.github/workflows/reusable-merge-conflict-reconcile.yml')
            self.assertEqual(job['with']['standards_revision'], '${{ github.sha }}')
        else:
            self.assertEqual(job['uses'], 'edithatogo/repository-standards/.github/workflows/'
                             'reusable-merge-conflict-reconcile.yml@' + revision)
            self.assertEqual(job['with']['standards_revision'], revision)
        self.assertIn("github.event_name != 'workflow_run'", job['if'])
        for name in ('Merge conflict reconciliation', 'Estate merge conflict reconciliation',
                     'Reusable merge conflict reconciliation'):
            self.assertIn("github.event.workflow_run.name != '" + name + "'", job['if'])

    def assert_observer_reusable(self, workflow):
        self.assertEqual(set(workflow), {'name', 'on', 'permissions', 'concurrency', 'jobs'})
        self.assertEqual(set(workflow['on']), {'workflow_call'})
        self.assertEqual(set(workflow['on']['workflow_call']), {'inputs'})
        self.assertEqual(set(workflow['on']['workflow_call']['inputs']), {'standards_revision'})
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        self.assertEqual(set(workflow['jobs']), {'reconcile'})
        job = workflow['jobs']['reconcile']
        self.assertEqual(set(job), {'runs-on', 'timeout-minutes', 'steps'})
        steps = job['steps']
        self.assertEqual(len(steps), 5)
        actions = [step for step in steps if 'uses' in step]
        self.assertEqual([step['uses'].split('@')[0] for step in actions],
                         ['actions/checkout', 'actions/setup-python', 'actions/upload-artifact'])
        for step in actions:
            self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
        self.assertEqual(set(steps[1]), {'uses', 'with'})
        self.assertEqual(steps[1]['with'], {
            'repository': 'edithatogo/repository-standards',
            'ref': '${{ inputs.standards_revision }}',
            'persist-credentials': 'false', 'path': 'standards',
        })
        self.assertEqual(set(steps[2]), {'uses', 'with'})
        self.assertEqual(set(steps[2]['with']), {'python-version'})
        self.assertEqual(set(steps[4]), {'uses', 'if', 'with'})
        self.assertEqual(set(steps[0]), {'name', 'shell', 'env', 'run'})
        self.assertEqual(steps[0]['shell'], 'bash')
        self.assertEqual(set(steps[3]), {'name', 'env', 'run'})
        for index in (0, 3):
            self.assertNotIn('${{', steps[index]['run'])
            self.assertNotIn('GITHUB_ENV', steps[index]['run'])
        self.assertEqual(steps[0]['env'], {
            'STANDARDS_REVISION': '${{ inputs.standards_revision }}',
            'WORKFLOW_REPOSITORY': '${{ job.workflow_repository }}',
            'WORKFLOW_FILE_PATH': '${{ job.workflow_file_path }}',
            'WORKFLOW_SHA': '${{ job.workflow_sha }}',
            'WORKFLOW_REF': '${{ job.workflow_ref }}',
            'CALLER_REPOSITORY': '${{ github.repository }}',
            'CALLER_REF': '${{ github.ref }}',
            'CALLER_SHA': '${{ github.sha }}',
            'EVENT_NAME': '${{ github.event_name }}',
            'EVENT_ACTION': "${{ github.event.action || '' }}",
            'EVENT_PR': "${{ github.event.pull_request.number || '' }}",
            'EVENT_PR_HEAD_SHA': "${{ github.event.pull_request.head.sha || '' }}",
            'EVENT_PR_BASE_REF': "${{ github.event.pull_request.base.ref || '' }}",
            'EVENT_PR_BASE_SHA': "${{ github.event.pull_request.base.sha || '' }}",
        })
        self.assertNotIn('github.workflow_sha', steps[0]['run'])
        self.assertIn('LC_ALL=C', steps[0]['run'])
        self.assertIn('[[ "$STANDARDS_REVISION" = "$WORKFLOW_SHA" ]] || exit 2', steps[0]['run'])
        self.assertEqual(steps[2]['with']['python-version'], '3.15.1')
        self.assertEqual(steps[3]['env'], {
            'GH_TOKEN': '${{ github.token }}', 'TARGET_REPOSITORY': '${{ github.repository }}',
            'EVENT_PR': "${{ github.event.pull_request.number || '' }}",
        })
        # Keep event inputs out of shell programs and queue writes out of repository mode.
        self.assertEqual(steps[3]['run'].splitlines(), [
            'set -euo pipefail', 'umask 077',
            'python -I -m venv --without-pip standards/.venv',
            "standards/.venv/bin/python -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 15, 1))'",
            'standards/.venv/bin/python -B standards/scripts/merge_conflict_github.py \\',
            '  --repository "$TARGET_REPOSITORY" \\',
            '  --prepare-limit 2 \\',
            '  --run-number "$GITHUB_RUN_NUMBER" \\',
            '  --wakeup "$GITHUB_EVENT_NAME" \\',
            '  --focus-pr "$EVENT_PR" \\',
            '  --output "$RUNNER_TEMP/conflict-reconciliation"',
        ])

    def test_owner_target_is_opt_in_and_preserves_the_named_caller(self):
        args = ('a' * 40, 'main', ['Quality', 'Pull request integration plan'])
        for uv in (False, True):
            plain = render(*args, uv_runtime=uv)
            self.assertEqual(plain, render(*args, uv_runtime=uv, owner_only_pr_target=False))
            self.assertNotIn('pull_request_target', plain)
            expected = yaml.load(plain, Loader=yaml.BaseLoader)
            expected['on']['pull_request_target'] = {'types': ['opened', 'reopened', 'synchronize']}
            job = expected['jobs']['reconcile']
            job['if'] = (
                "(github.event_name != 'pull_request_target' || "
                "(github.actor == github.repository_owner && "
                "github.triggering_actor == github.repository_owner && "
                "github.event.pull_request.user.login == github.repository_owner && "
                "github.event.pull_request.head.repo.id == github.event.repository.id)) && "
                "(" + ' '.join(job['if'].split()) + ")"
            )
            actual = yaml.load(render(*args, uv_runtime=uv, owner_only_pr_target=True), Loader=yaml.BaseLoader)
            actual_job = actual['jobs']['reconcile']
            actual_job['if'] = ' '.join(actual_job['if'].split())
            self.assertEqual(actual, expected)
        for value in (1, 0, None, 'false', 'true'):
            with self.subTest(value=value), self.assertRaises(ControllerError):
                render(*args, owner_only_pr_target=value)
        with self.assertRaises(ControllerError):
            render('a' * 40, 'main', ['*'], owner_only_pr_target=True)

    def test_owner_target_cli_is_explicit_and_never_overwrites(self):
        with TemporaryDirectory() as folder:
            out = Path(folder) / 'caller.yml'
            args = ['--revision', 'a' * 40, '--default-branch', 'main', '--workflow-name', 'CI',
                    '--owner-only-pr-target', '--output', str(out)]
            self.assertEqual(enroll(args), 0)
            with self.assertRaises(FileExistsError):
                enroll([value for value in args if value != '--owner-only-pr-target'])
            self.assertEqual(out.read_text(), render('a' * 40, 'main', ['CI'], owner_only_pr_target=True))

    def test_complete_wakeups_are_explicit_and_keep_the_owner_source_boundary(self):
        for uv in (False, True):
            document = yaml.load(render('a' * 40, 'release/main', ['CI'], uv_runtime=uv,
                                       owner_only_pr_target=True, complete_wakeups=True), Loader=yaml.BaseLoader)
            self.assertEqual(document['on']['push'], {'branches': ['**']})
            self.assertEqual(set(document['on']['pull_request_target']['types']),
                             {'opened', 'reopened', 'synchronize', 'edited', 'ready_for_review',
                              'converted_to_draft', 'labeled', 'unlabeled'})
            self.assertNotIn('branches', document['on']['pull_request_target'])
            self.assertEqual(document['permissions'], {'contents': 'read', 'pull-requests': 'read'})
            job = document['jobs']['reconcile']
            self.assertEqual(set(document['jobs']), {'reconcile'})
            self.assertEqual(set(job), {'cache-mode', 'if', 'uses', 'with'})
            self.assertEqual(job['cache-mode'], 'none')
            self.assertIn('github.triggering_actor == github.repository_owner', job['if'])
            self.assertIn('head.repo.id == github.event.repository.id', job['if'])
            self.assertTrue(job['uses'].endswith('@' + job['with']['standards_revision']))
        for value in (True, 1, None, 'true'):
            with self.subTest(value=value), self.assertRaises(ControllerError):
                render('a' * 40, 'main', ['CI'], complete_wakeups=value)

    def test_complete_wakeups_cli_keeps_legacy_callers_unchanged(self):
        with TemporaryDirectory() as folder:
            out = Path(folder) / 'caller.yml'
            args = ['--revision', 'a' * 40, '--default-branch', 'main', '--workflow-name', 'CI',
                    '--owner-only-pr-target', '--complete-wakeups', '--output', str(out)]
            self.assertEqual(enroll(args), 0)
            self.assertEqual(out.read_text(), render('a' * 40, 'main', ['CI'],
                                                    owner_only_pr_target=True, complete_wakeups=True))
            self.assertEqual(yaml.load(render('a' * 40, 'main', ['CI']), Loader=yaml.BaseLoader)['on']['push'],
                             {'branches': ['main']})

    def test_uv_caller_only_changes_the_reviewed_workflow_path(self):
        args = ('a' * 40, 'main', ['Quality', 'Pull request integration plan'])
        original = render(*args)
        self.assertEqual(render(*args, uv_runtime=False), original)
        self.assertEqual(render(*args, uv_runtime=True), original.replace(
            'reusable-merge-conflict-reconcile.yml@',
            'reusable-merge-conflict-reconcile-uv.yml@',
        ))
        for value in (None, 0, 1, 'false', 'another.yml'):
            with self.subTest(value=value), self.assertRaises(ControllerError):
                render(*args, uv_runtime=value)

    def test_uv_observer_keeps_the_complete_reconciliation_contract(self):
        standard = 'reusable-merge-conflict-reconcile.yml'
        alternate = 'reusable-merge-conflict-reconcile-uv.yml'
        expected = self.load(standard)
        self.assert_observer_reusable(expected)
        # The pinned job also denies cache access for existing consumers whose
        # older linter predates caller-side cache-mode. Never weaken the renderer.
        expected['jobs']['reconcile']['cache-mode'] = 'none'
        expected['concurrency']['group'] = expected['concurrency']['group'].replace(
            standard.removesuffix('.yml'), alternate.removesuffix('.yml'), 1)
        steps = expected['jobs']['reconcile']['steps']
        steps[0]['run'] = steps[0]['run'].replace(standard, alternate)
        steps[2] = {'uses': './standards/.github/actions/observer-uv-runtime'}
        steps[3]['run'] = steps[3]['run'].replace(
            'python -I -m venv --without-pip standards/.venv\n', '')
        self.assertEqual(self.load(alternate), expected)
        qualifier = self.load('conflict-controller-qualification.yml')
        self.assertIn('.github/workflows/' + alternate, qualifier['on']['pull_request']['paths'])

    def test_uv_compatibility_action_has_only_the_approved_runtime(self):
        manifest = '.github/actions/observer-uv-runtime/action.yml'
        qualifier = self.load('conflict-controller-qualification.yml')
        self.assertIn(manifest, qualifier['on']['pull_request']['paths'])
        action = yaml.load((ROOT / manifest).read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(action), {'name', 'description', 'runs'})
        self.assertEqual(action['runs'], {'using': 'composite', 'steps': [
            {
                'uses': 'astral-sh/setup-uv@68559e99cc807c1eb7e9238fd43a15bba460eec2',
                'with': {
                    'version': '0.13.6',
                    'checksum': 'f29c3e94ffabd7e6f3ba521dba169a9b7ec12100bf3257087f0f24f6123f3645',
                    'enable-cache': 'false',
                },
            },
            {
                'name': 'Prepare the isolated observer interpreter',
                'shell': 'bash',
                'run': (
                    'set -euo pipefail\numask 077\n'
                    '[[ "$(uv --version)" == "uv 0.13.6 "* ]]\n'
                    'uv --no-config --no-cache venv --no-project --managed-python '
                    '--python 3.15.1 standards/.venv\n'
                ),
            },
        ]})


    def test_actual_central_caller_has_only_the_reviewed_read_only_job(self):
        self.assert_observer_caller(self.load('merge-conflict-reconcile.yml'), central=True)
        for mode in (None, 'read', 'write'):
            with self.subTest(mode=mode):
                workflow = self.load('merge-conflict-reconcile.yml')
                job = workflow['jobs']['reconcile']
                if mode is None:
                    del job['cache-mode']
                else:
                    job['cache-mode'] = mode
                with self.assertRaises(AssertionError):
                    self.assert_observer_caller(workflow, central=True)

    def test_consumer_pin_binds_workflow_and_source_without_secrets_or_pr_checkout(self):
        content = render('a' * 40, 'main', ['Quality', 'Pull request integration plan'])
        workflow = yaml.load(content, Loader=yaml.BaseLoader)
        self.assert_observer_caller(workflow)
        job = workflow['jobs']['reconcile']
        self.assertTrue(job['uses'].endswith('@' + job['with']['standards_revision']))
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        self.assertNotIn('secrets:', content)
        self.assertNotIn('checkout', content)
        self.assertIn('push', workflow['on'])
        self.assertIn('schedule', workflow['on'])
        self.assertIn("!= 'Merge conflict reconciliation'", job['if'])

    def test_rendered_observer_rejects_missing_or_permissive_cache_mode(self):
        for mode in (None, 'read', 'write'):
            with self.subTest(mode=mode):
                content = render('a' * 40, 'main', ['Quality'])
                workflow = yaml.load(content, Loader=yaml.BaseLoader)
                job = workflow['jobs']['reconcile']
                if mode is None:
                    job.pop('cache-mode', None)
                else:
                    job['cache-mode'] = mode
                with self.assertRaises(AssertionError):
                    self.assert_observer_caller(workflow, workflow_names=['Quality'])

    def test_consumer_rejects_mutable_pin_and_yaml_branch_injection(self):
        for revision, branch in (('main', 'main'), ('a' * 40, "main']\npermissions: write-all")):
            with self.assertRaises(ControllerError):
                render(revision, branch, ['Quality'])

    def test_consumer_requires_bounded_explicit_upstream_workflow_names(self):
        invalid = (None, [], 'Quality', ['*'], ['CI*'], ['CI?'], ['CI[12]'],
                   ['Quality', 'Quality'], [''], [' Quality'], ['Quality '],
                   ['CI\npermissions: write-all'], ['${{ github.workflow }}'],
                   ['Merge conflict reconciliation'], ['Estate merge conflict reconciliation'],
                   ['Reusable merge conflict reconciliation'], [None], ['x' * 101],
                   ['CI ' + str(i) for i in range(9)])
        for names in invalid:
            with self.subTest(names=names), self.assertRaises(ControllerError):
                render('a' * 40, 'main', names)

    def test_workflow_names_are_yaml_data_and_do_not_replace_other_fields(self):
        names = ['Checks: "unit"', 'DEFAULT_BRANCH', 'REVISION']
        content = render('a' * 40, 'release/main', names)
        workflow = yaml.load(content, Loader=yaml.BaseLoader)
        self.assert_observer_caller(workflow, workflow_names=names)
        self.assertEqual(workflow['on']['push']['branches'], ['release/main'])
        self.assertEqual(workflow['concurrency'],
                         {'group': 'merge-conflict-reconciliation', 'cancel-in-progress': 'false'})

    def test_reusable_source_checkout_is_central_and_token_is_read_only(self):
        workflow = self.load('reusable-merge-conflict-reconcile.yml')
        self.assert_observer_reusable(workflow)
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        steps = workflow['jobs']['reconcile']['steps']
        checkouts = [step for step in steps if step.get('uses', '').startswith('actions/checkout@')]
        self.assertEqual(len(checkouts), 1)
        self.assertEqual(checkouts[0]['with']['repository'], 'edithatogo/repository-standards')
        self.assertEqual(checkouts[0]['with']['ref'], '${{ inputs.standards_revision }}')
        self.assertEqual(checkouts[0]['with']['persist-credentials'], 'false')
        for step in steps:
            if 'uses' in step:
                self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
            execution_step = deepcopy(step)
            if step is steps[0]:
                # The exact context mapping above is logged, never used as source.
                execution_step['env'].pop('EVENT_PR_HEAD_SHA')
            self.assertNotIn('github.event.pull_request.head', str(execution_step))
            self.assertNotIn('${{', step.get('run', ''))
            self.assertNotIn('secrets.', str(step))

    def test_caller_boundary_guard_rejects_privilege_or_source_mutations(self):
        for central, source in ((True, self.load('merge-conflict-reconcile.yml')),
                                (False, yaml.load(render('a' * 40, 'main',
                                    ['Quality', 'Pull request integration plan']), Loader=yaml.BaseLoader))):
            mutants = []
            workflow = deepcopy(source)
            workflow['on']['workflow_run']['types'] = ['requested', 'completed']
            mutants.append(workflow)
            workflow = deepcopy(source)
            workflow['on']['workflow_run']['workflows'] = ['*']
            mutants.append(workflow)
            for event in ('pull_request', 'pull_request_target'):
                workflow = deepcopy(source)
                workflow['on'][event] = {'types': ['opened', 'synchronize']}
                mutants.append(workflow)
            workflow = deepcopy(source)
            workflow['jobs']['unreviewed'] = {'runs-on': 'ubuntu-24.04', 'steps': [{'run': 'true'}]}
            mutants.append(workflow)
            workflow = deepcopy(source)
            workflow['permissions']['contents'] = 'write'
            mutants.append(workflow)
            workflow = deepcopy(source)
            workflow['jobs']['reconcile']['secrets'] = 'inherit'
            mutants.append(workflow)
            workflow = deepcopy(source)
            workflow['jobs']['reconcile']['permissions'] = {'contents': 'write'}
            mutants.append(workflow)
            workflow = deepcopy(source)
            workflow['jobs']['reconcile']['with']['standards_revision'] = '${{ github.event.pull_request.head.sha }}'
            mutants.append(workflow)
            for index, mutant in enumerate(mutants):
                with self.subTest(central=central, mutation=index), self.assertRaises(AssertionError):
                    self.assert_observer_caller(mutant, central=central)

    def test_reusable_boundary_guard_rejects_untrusted_execution_and_escalation(self):
        source = self.load('reusable-merge-conflict-reconcile.yml')
        mutants = []
        workflow = deepcopy(source)
        workflow['jobs']['reconcile']['steps'].append({'uses': 'actions/download-artifact@' + 'b' * 40})
        mutants.append(workflow)
        workflow = deepcopy(source)
        workflow['jobs']['reconcile']['steps'][1]['with']['ref'] = '${{ github.event.pull_request.head.sha }}'
        mutants.append(workflow)
        workflow = deepcopy(source)
        workflow['jobs']['reconcile']['permissions'] = {'contents': 'write'}
        mutants.append(workflow)
        workflow = deepcopy(source)
        workflow['jobs']['reconcile']['steps'][2]['uses'] = 'actions/cache@' + 'b' * 40
        mutants.append(workflow)
        workflow = deepcopy(source)
        workflow['jobs']['reconcile']['steps'][3]['run'] += '\npython untrusted.py\n'
        mutants.append(workflow)
        for index, mutant in enumerate(mutants):
            with self.subTest(mutation=index), self.assertRaises(AssertionError):
                self.assert_observer_reusable(mutant)

    def test_public_queue_writer_only_runs_trusted_main_and_never_pr_context(self):
        workflow = self.load('estate-merge-conflicts.yml')
        self.assertEqual(set(workflow['on']), {'schedule', 'workflow_dispatch', 'push'})
        self.assertEqual(workflow['on']['push']['branches'], ['main'])
        self.assertIn("github.ref == 'refs/heads/main'", workflow['jobs']['public-estate']['if'])
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        self.assertEqual(workflow['jobs']['public-estate']['permissions'],
                         {'contents': 'write', 'pull-requests': 'read'})
        self.assertNotIn('write', workflow['jobs']['completion']['permissions'].values())
        text = (ROOT / '.github/workflows/estate-merge-conflicts.yml').read_text()
        self.assertIn('--public-owner edithatogo', text)
        self.assertNotIn('secrets.', str({key: value for key, value in workflow.items() if key != 'jobs'}))
        for name, job in workflow['jobs'].items():
            if name != 'security-observe':
                self.assertNotIn('secrets.', str(job), name)
        security = workflow['jobs']['security-observe']
        self.assertEqual(security['permissions'], {'contents': 'read'})
        self.assertIn("inputs.mode != 'security_observe'", workflow['jobs']['public-estate']['if'])
        self.assertNotIn('head.ref', text)
        self.assertNotIn('pull_request_target', text)


if __name__ == '__main__':
    unittest.main()
