"""Qualify Actions admission without live APIs or model inference."""

from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import issue_lifecycle_workflow as workflow


class IssueWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir='/tmp')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve(strict=True)
        self.workspace = self.base / 'actions-workspace'
        self.workspace.mkdir()
        self.tooling = self.workspace / '.issue-tooling'
        self.tooling.mkdir()
        self.runner_temp = self.base / 'actions-temp'
        self.runner_temp.mkdir()
        self.private = self.base / 'private-coordinator'
        self.private.mkdir(mode=0o700)
        self.config = self.private / 'enrollment.json'
        self.config.write_text('{"fixture": "private configuration"}\n')
        self.config.chmod(0o600)
        self.git('init', '-q')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'maintenance.auto', 'false')
        self.git('config', 'gc.auto', '0')
        (self.tooling / 'source').write_text('Immutable trusted fixture.\n')
        self.git('add', 'source')
        self.git('commit', '-qm', 'Fixture source')
        self.sha = self.git('rev-parse', 'HEAD')
        self.event = self.runner_temp / 'event.json'
        self.payload = {'repository': {
            'id': workflow.REPOSITORY_ID, 'full_name': workflow.REPOSITORY,
            'default_branch': 'main', 'fork': False,
        }, 'inputs': {'mode': 'issue_execute', 'issue_number': '123'}}
        self.write_event()
        self.env = {
            'GITHUB_ACTIONS': 'true', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_EVENT_PATH': str(self.event), 'GITHUB_REPOSITORY': workflow.REPOSITORY,
            'GITHUB_REPOSITORY_ID': str(workflow.REPOSITORY_ID), 'GITHUB_REF': 'refs/heads/main',
            'GITHUB_SHA': self.sha, 'GITHUB_WORKSPACE': str(self.workspace),
            'RUNNER_ENVIRONMENT': 'self-hosted', 'RUNNER_OS': 'Linux',
            'RUNNER_TEMP': str(self.runner_temp), 'ISSUE_LIFECYCLE_ENABLED': 'true',
            'ISSUE_LIFECYCLE_MODE': 'issue_execute', 'ISSUE_NUMBER': '123',
            'ISSUE_LIFECYCLE_CONFIG_PATH': str(self.config),
            'ISSUE_LIFECYCLE_EXPECTED_STANDARDS_REF': self.sha,
        }
        self.summary = {
            'schema_version': 1, 'outcome': 'awaiting_publisher', 'reason': 'native_candidate_ready',
            'repository_id': workflow.REPOSITORY_ID, 'issue_id': 991, 'issue_number': 123,
            'state': 'awaiting_pr', 'attempts': 1, 'candidate_pr': None,
            'execution_attempted': True, 'closure_request_attempted': False,
            'completion_verified': False, 'retired': False,
        }

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.tooling), *args],
                                       text=True, stderr=subprocess.PIPE).strip()

    def write_event(self):
        self.event.write_text(json.dumps(self.payload))

    def enroll_native_fixture(self, *, execution_enabled=True, max_seconds=120):
        import issue_lifecycle as lifecycle
        import issue_lifecycle_cycle as bridge
        from test_conductor_cycle import CycleTests
        from test_issue_lifecycle import IssueProvider, POLICY, proposal
        from test_issue_lifecycle_cycle import RecordedAdapter

        native = CycleTests()
        native.setUp()
        self.addCleanup(native.doCleanups)
        native.git('remote', 'set-url', 'origin', 'https://github.com/' + workflow.REPOSITORY + '.git')
        native.manifest['repository'] = native.config['repository'] = workflow.REPOSITORY
        (native.root / 'conductor/work-packages.json').write_text(json.dumps(native.manifest))
        executable = native.directory / 'codex'
        executable.write_text('#!/bin/sh\nexit 97\n')
        executable.chmod(0o755)
        native.config['runtime']['command'] = [str(executable)]
        native.config['limits']['max_seconds'] = max_seconds
        native.save_config()
        native.checkpoint()
        policy = {**deepcopy(POLICY), 'execution_enabled': execution_enabled, 'closure_enabled': True}
        provider = IssueProvider()
        selected = {**proposal(), 'track': 'demo', 'package_id': 'WP-1', 'owned_paths': ['value.txt']}
        item = lifecycle.assess(provider.snapshot(), selected, policy,
                                native.git('rev-parse', 'HEAD'))['work_item']
        item = bridge.prepare_cycle(native.root, item, policy, native.config_path)
        (self.tooling / 'profiles').mkdir()
        (self.tooling / lifecycle.POLICY_PATH).write_text(json.dumps(policy))
        self.git('add', 'profiles')
        self.git('commit', '-qm', 'Reviewed fixture activation policy')
        revision = self.git('rev-parse', 'HEAD')
        self.env.update(GITHUB_SHA=revision, ISSUE_LIFECYCLE_EXPECTED_STANDARDS_REF=revision,
                        ISSUE_NUMBER=str(item['issue_number']))
        self.payload['inputs']['issue_number'] = str(item['issue_number'])
        self.write_event()
        work_item = self.private / 'work-item.json'
        work_item.write_text(json.dumps(item))
        work_item.chmod(0o600)
        config = {'schema_version': 1, 'repository': workflow.REPOSITORY,
                  'repository_id': workflow.REPOSITORY_ID, 'issue_number': item['issue_number'],
                  'claimant': 'workflow-fixture', 'candidate_root': str(native.root),
                  'database': str(self.private / 'issues.sqlite'),
                  'cycle_state': str(self.private / 'native-state'),
                  'work_item': str(work_item), 'candidate_pr': None}
        self.config.write_text(json.dumps(config))
        calls = []

        def get(path):
            calls.append(path)
            prefix = '/repos/' + workflow.REPOSITORY
            if path == prefix + '/git/ref/heads/main':
                return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': revision}}
            if path.startswith(prefix + '/pulls?state=open'):
                return []
            return provider.get(path)

        def unexpected_write(*args):
            self.fail('Fixture issue without a received PR attempted a remote write')

        adapter = RecordedAdapter(native.config)
        return native, config, item, get, unexpected_write, adapter, calls

    def test_trusted_dispatch_selects_only_persistent_enrollment(self):
        request = workflow.prepare(self.env, self.tooling)
        self.assertEqual(request, {
            'config_path': self.config, 'root': self.tooling, 'expected_issue': 123,
            'forbidden_roots': (self.workspace, self.runner_temp),
        })
        self.assertEqual(request, workflow.prepare(self.env, self.tooling))
        self.assertEqual(sorted(path.name for path in self.private.iterdir()), ['enrollment.json'])

    def test_schedule_uses_enrolled_issue_without_dispatch_override(self):
        self.env.update(GITHUB_EVENT_NAME='schedule', ISSUE_LIFECYCLE_MODE='', ISSUE_NUMBER='')
        self.payload.pop('inputs')
        self.write_event()
        self.assertIsNone(workflow.prepare(self.env, self.tooling)['expected_issue'])
        for changes in ({'ISSUE_NUMBER': '123'}, {'ISSUE_LIFECYCLE_MODE': 'issue_execute'}):
            with self.subTest(changes=changes), self.assertRaises(workflow.WorkflowError):
                workflow.prepare({**self.env, **changes}, self.tooling)

    def test_untrusted_events_and_uncommissioned_host_never_dispatch(self):
        cases = [
            ('GITHUB_ACTIONS', 'false'), ('ISSUE_LIFECYCLE_ENABLED', 'false'),
            ('GITHUB_EVENT_NAME', 'pull_request'), ('GITHUB_EVENT_NAME', 'pull_request_target'),
            ('GITHUB_EVENT_NAME', 'workflow_run'), ('GITHUB_REF', 'refs/heads/candidate'),
            ('GITHUB_REPOSITORY', 'other/repository'), ('GITHUB_REPOSITORY_ID', '42'),
            ('RUNNER_ENVIRONMENT', 'github-hosted'), ('RUNNER_OS', 'Windows'),
            ('ISSUE_LIFECYCLE_MODE', 'issue_observe'), ('ISSUE_NUMBER', '124'),
            ('ISSUE_NUMBER', '123;echo private'),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                def unexpected(**kwargs):
                    self.fail('Untrusted admission reached the coordinator')
                result = workflow.run({**self.env, key: value}, self.tooling, coordinator=unexpected)
                self.assertEqual(result['outcome'], 'held')
                self.assertFalse(result['execution_attempted'])
                self.assertFalse(result['closure_request_attempted'])

    def test_event_repository_identity_and_mode_are_independent_requirements(self):
        original = deepcopy(self.payload)
        for key, value in (('id', True), ('id', workflow.REPOSITORY_ID + 1),
                           ('full_name', 'other/repository'), ('default_branch', 'master'), ('fork', True)):
            with self.subTest(key=key, value=value):
                self.payload = deepcopy(original)
                self.payload['repository'][key] = value
                self.write_event()
                with self.assertRaises(workflow.WorkflowError):
                    workflow.prepare(self.env, self.tooling)
        self.payload = deepcopy(original)
        self.payload['inputs']['mode'] = 'issue_observe'
        self.write_event()
        with self.assertRaises(workflow.WorkflowError):
            workflow.prepare(self.env, self.tooling)

    def test_duplicate_or_oversized_event_is_not_accepted(self):
        raw = self.event.read_text()
        self.event.write_text(raw[:-1] + ', "inputs": {"mode":"issue_execute","issue_number":"123"}}')
        with self.assertRaisesRegex(workflow.WorkflowError, 'invalid_event'):
            workflow.prepare(self.env, self.tooling)
        self.event.write_text(' ' * (workflow.MAX_EVENT_BYTES + 1))
        with self.assertRaisesRegex(workflow.WorkflowError, 'invalid_event'):
            workflow.prepare(self.env, self.tooling)

    def test_exact_tooling_head_and_clean_source_are_required(self):
        for changes in ({'GITHUB_SHA': 'f' * 40},
                        {'ISSUE_LIFECYCLE_EXPECTED_STANDARDS_REF': 'f' * 40},
                        {'GITHUB_SHA': 'main', 'ISSUE_LIFECYCLE_EXPECTED_STANDARDS_REF': 'main'}):
            with self.subTest(changes=changes), self.assertRaises(workflow.WorkflowError):
                workflow.prepare({**self.env, **changes}, self.tooling)
        (self.tooling / 'source').write_text('Changed after checkout.\n')
        with self.assertRaisesRegex(workflow.WorkflowError, 'unqualified_tooling_source'):
            workflow.prepare(self.env, self.tooling)
        (self.tooling / 'source').write_text('Immutable trusted fixture.\n')
        (self.tooling / 'untracked').write_text('Unreceived helper.\n')
        with self.assertRaisesRegex(workflow.WorkflowError, 'unqualified_tooling_source'):
            workflow.prepare(self.env, self.tooling)

    def test_ambient_git_directory_cannot_replace_verified_tooling(self):
        with patch.dict(os.environ, {'GIT_DIR': '/absent/private/foreign.git',
                                     'GIT_WORK_TREE': '/absent/private/foreign'}):
            self.assertEqual(workflow.prepare(self.env, self.tooling)['root'], self.tooling)

    def test_private_configuration_and_parent_modes_are_required(self):
        for target, mode in ((self.config, 0o644), (self.private, 0o755), (self.private, 0o500)):
            with self.subTest(target=target.name, mode=mode):
                previous = target.stat().st_mode & 0o777
                target.chmod(mode)
                with self.assertRaisesRegex(workflow.WorkflowError, 'private_enrollment_required'):
                    workflow.prepare(self.env, self.tooling)
                target.chmod(previous)

    def test_linked_configuration_and_ancestor_aliases_are_rejected(self):
        alias = self.base / 'enrollment-alias'
        alias.symlink_to(self.private, target_is_directory=True)
        with self.assertRaisesRegex(workflow.WorkflowError, 'linked_host_path'):
            workflow.prepare({**self.env, 'ISSUE_LIFECYCLE_CONFIG_PATH': str(alias / self.config.name)}, self.tooling)
        linked = self.private / 'linked.json'
        linked.symlink_to(self.config)
        with self.assertRaisesRegex(workflow.WorkflowError, 'linked_host_path'):
            workflow.prepare({**self.env, 'ISSUE_LIFECYCLE_CONFIG_PATH': str(linked)}, self.tooling)
        hardlink = self.private / 'hardlink.json'
        os.link(self.config, hardlink)
        with self.assertRaisesRegex(workflow.WorkflowError, 'invalid_host_path'):
            workflow.prepare(self.env, self.tooling)

    def test_ephemeral_or_checkout_enrollment_is_refused(self):
        for parent in (self.workspace, self.runner_temp, self.tooling):
            with self.subTest(parent=parent.name):
                private = parent / 'private'
                private.mkdir(mode=0o700)
                config = private / 'enrollment.json'
                config.write_text('{}')
                config.chmod(0o600)
                with self.assertRaises(workflow.WorkflowError):
                    workflow.prepare({**self.env, 'ISSUE_LIFECYCLE_CONFIG_PATH': str(config)}, self.tooling)
        for value in ('relative/enrollment.json', str(self.private / '..' / 'enrollment.json')):
            with self.subTest(value=value), self.assertRaises(workflow.WorkflowError):
                workflow.prepare({**self.env, 'ISSUE_LIFECYCLE_CONFIG_PATH': value}, self.tooling)

    def test_workflow_projects_only_public_typed_summary(self):
        secret = 'PRIVATE_BODY_TOKEN_AND_PROVIDER_EXCEPTION'
        result = {**self.summary, 'reason': secret, 'work_item': {'body': secret},
                  'candidate_patch': secret, 'configuration_path': str(self.config)}
        output, errors = io.StringIO(), io.StringIO()
        def coordinate(**request):
            self.assertEqual(request['config_path'], self.config)
            print(secret)
            print(secret, file=sys.stderr)
            return result
        with redirect_stdout(output), redirect_stderr(errors):
            public = workflow.run(self.env, self.tooling, coordinator=coordinate)
        self.assertEqual(output.getvalue(), '')
        self.assertEqual(errors.getvalue(), '')
        self.assertEqual(public['outcome'], 'awaiting_publisher')
        self.assertEqual(public['reason'], 'candidate_awaiting_existing_writer')
        self.assertEqual(public['attempts'], 1)
        self.assertNotIn(secret, json.dumps(public))
        self.assertNotIn(str(self.private), json.dumps(public))
        self.assertEqual(set(public), set(workflow._held('fixture')))

    def test_private_errors_and_malformed_summary_cannot_escape(self):
        secret = 'PRIVATE_BODY_TOKEN_AND_PROVIDER_EXCEPTION'
        def failed(**request):
            raise ValueError(secret)
        public = workflow.run(self.env, self.tooling, coordinator=failed)
        self.assertEqual(public['reason'], 'coordinator_unavailable')
        self.assertNotIn(secret, json.dumps(public))
        for change in ({'outcome': secret}, {'outcome': []}, {'state': secret}, {'repository_id': True},
                       {'issue_number': secret}, {'attempts': 3}, {'completion_verified': 'true'},
                       {'outcome': 'closed', 'completion_verified': False}):
            with self.subTest(change=change):
                public = workflow.public_summary({**self.summary, **change})
                self.assertEqual(public['outcome'], 'held')
                self.assertEqual(public['reason'], 'invalid_coordinator_summary')
                self.assertNotIn(secret, json.dumps(public))

    def test_changed_job_identity_keeps_same_coordinator_paths(self):
        calls = []
        def coordinate(**request):
            calls.append(request)
            return self.summary
        first = workflow.run({**self.env, 'GITHUB_RUN_ID': '1', 'GITHUB_RUN_ATTEMPT': '1'},
                             self.tooling, coordinator=coordinate)
        second = workflow.run({**self.env, 'GITHUB_RUN_ID': '2', 'GITHUB_RUN_ATTEMPT': '3'},
                              self.tooling, coordinator=coordinate)
        self.assertEqual(first['outcome'], 'awaiting_publisher')
        self.assertEqual(second['outcome'], first['outcome'])
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(calls[0]['config_path'], self.config)
        self.assertEqual(calls[0]['max_cycle_seconds'], 3000)

    def test_real_coordinator_keeps_ledger_and_attempts_across_jobs(self):
        from functools import partial
        from issue_lifecycle_coordinator import coordinate
        from remediation_ledger import get_issue
        from test_issue_lifecycle import NOW
        native, config, item, get, write, adapter, _ = self.enroll_native_fixture(max_seconds=3000)
        coordinator = partial(coordinate, get=get, patch=write, now=NOW, adapter=adapter)
        first = workflow.run({**self.env, 'GITHUB_RUN_ID': '1'}, self.tooling, coordinator=coordinator)
        self.assertEqual(first['outcome'], 'awaiting_publisher', first)
        self.assertTrue(first['execution_attempted'])
        database = Path(config['database'])
        saved_database = database.read_bytes()
        second = workflow.run({**self.env, 'GITHUB_RUN_ID': '2', 'GITHUB_RUN_ATTEMPT': '3'},
                              self.tooling, coordinator=coordinator)
        self.assertEqual(second['outcome'], 'awaiting_publisher', second)
        self.assertFalse(second['execution_attempted'])
        self.assertEqual(first['attempts'], second['attempts'])
        self.assertEqual(second['attempts'], 1)
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'review'])
        self.assertEqual(database.read_bytes(), saved_database)
        record = get_issue(database, repository_id=workflow.REPOSITORY_ID,
                           issue_id=item['issue_id'])['record']
        self.assertEqual((record['state'], record['attempts']), ('awaiting_pr', 1))
        self.assertIn('- [ ] Document the capability', (native.track / 'plan.md').read_text())

    def test_workflow_rejects_oversized_cycle_before_claim_or_attempt(self):
        from functools import partial
        import issue_lifecycle as lifecycle
        from issue_lifecycle_coordinator import coordinate
        from remediation_ledger import get_issue
        from test_issue_lifecycle import NOW
        native, config, item, get, write, adapter, _ = self.enroll_native_fixture(max_seconds=3001)
        coordinator = partial(coordinate, get=get, patch=write, now=NOW, adapter=adapter)
        database, state = Path(config['database']), Path(config['cycle_state'])
        head, plan = native.git('rev-parse', 'HEAD'), (native.track / 'plan.md').read_bytes()
        config_bytes = self.config.read_bytes()
        first = workflow.run(self.env, self.tooling, coordinator=coordinator)
        self.assertEqual(first['outcome'], 'held', first)
        self.assertEqual(first['reason'], 'coordinator_held')
        self.assertFalse(first['execution_attempted'])
        self.assertFalse(first['closure_request_attempted'])
        self.assertFalse(database.exists())
        self.assertFalse(state.exists())
        self.assertEqual(adapter.calls, [])

        policy = json.loads((self.tooling / lifecycle.POLICY_PATH).read_bytes())
        reserved = lifecycle.claim(database, item, policy, claimant=config['claimant'], now=NOW)
        self.assertEqual(reserved['outcome'], 'reserved', reserved)
        before = get_issue(database, repository_id=workflow.REPOSITORY_ID,
                           issue_id=item['issue_id'])['record']
        self.assertEqual((before['state'], before['attempts']), ('ready', 0))
        saved_database = database.read_bytes()
        second = workflow.run(self.env, self.tooling, coordinator=coordinator)
        self.assertEqual(second['outcome'], 'held', second)
        self.assertFalse(second['execution_attempted'])
        self.assertFalse(second['closure_request_attempted'])
        self.assertEqual(get_issue(database, repository_id=workflow.REPOSITORY_ID,
                                   issue_id=item['issue_id'])['record'], before)
        self.assertEqual(database.read_bytes(), saved_database)
        self.assertFalse(state.exists())
        self.assertEqual(adapter.calls, [])
        self.assertEqual(self.config.read_bytes(), config_bytes)
        self.assertEqual(native.git('rev-parse', 'HEAD'), head)
        self.assertEqual((native.track / 'plan.md').read_bytes(), plan)

    def test_workflow_preserves_completed_large_budget_history(self):
        from functools import partial
        from issue_lifecycle_coordinator import coordinate
        from remediation_ledger import get_issue
        from test_issue_lifecycle import NOW
        _, config, item, get, write, adapter, _ = self.enroll_native_fixture(max_seconds=10800)
        coordinator = partial(coordinate, get=get, patch=write, now=NOW, adapter=adapter)
        # A non-Actions host can have completed a larger, independently bounded unit.
        accepted = coordinator(config_path=self.config, root=self.tooling)
        self.assertEqual(accepted['outcome'], 'awaiting_publisher', accepted)
        database = Path(config['database'])
        before = get_issue(database, repository_id=workflow.REPOSITORY_ID,
                           issue_id=item['issue_id'])['record']
        saved_database, calls = database.read_bytes(), deepcopy(adapter.calls)
        with patch('issue_lifecycle_cycle.execute_cycle', side_effect=AssertionError('unexpected execution')):
            with patch.object(adapter, 'run', side_effect=AssertionError('unexpected agent dispatch')):
                observed = workflow.run(self.env, self.tooling, coordinator=coordinator)
        self.assertEqual(observed['outcome'], 'awaiting_publisher', observed)
        self.assertFalse(observed['execution_attempted'])
        self.assertFalse(observed['closure_request_attempted'])
        self.assertEqual(get_issue(database, repository_id=workflow.REPOSITORY_ID,
                                   issue_id=item['issue_id'])['record'], before)
        self.assertEqual(database.read_bytes(), saved_database)
        self.assertEqual(adapter.calls, calls)

    def test_real_coordinator_honors_committed_disabled_policy(self):
        from functools import partial
        from issue_lifecycle_coordinator import coordinate
        from test_issue_lifecycle import NOW
        _, config, _, get, write, adapter, _ = self.enroll_native_fixture(execution_enabled=False)
        public = workflow.run(self.env, self.tooling,
                              coordinator=partial(coordinate, get=get, patch=write, now=NOW, adapter=adapter))
        self.assertEqual(public['outcome'], 'held')
        self.assertFalse(public['execution_attempted'])
        self.assertFalse(Path(config['database']).exists())
        self.assertEqual(adapter.calls, [])

    def test_real_coordinator_refuses_unready_or_escaped_enrollment_before_dispatch(self):
        from functools import partial
        from issue_lifecycle_coordinator import coordinate
        from test_issue_lifecycle import NOW
        native, config, _, get, write, adapter, calls = self.enroll_native_fixture()
        coordinator = partial(coordinate, get=get, patch=write, now=NOW, adapter=adapter)
        for key, value in (('database', str(self.runner_temp / 'issues.sqlite')),
                           ('cycle_state', str(self.runner_temp / 'native-state')),
                           ('candidate_root', str(self.tooling))):
            with self.subTest(key=key):
                self.config.write_text(json.dumps({**config, key: value}))
                result = workflow.run(self.env, self.tooling, coordinator=coordinator)
                self.assertEqual(result['outcome'], 'held')
                self.assertFalse(result['execution_attempted'])
                self.assertEqual(calls, [])
                self.assertEqual(adapter.calls, [])
                self.assertFalse(Path(config['database']).exists())
        self.config.write_text(json.dumps(config))
        native.config['limits']['max_seconds'] -= 1
        native.save_config()
        result = workflow.run(self.env, self.tooling, coordinator=coordinator)
        self.assertEqual(result['outcome'], 'held')
        self.assertFalse(result['execution_attempted'])
        self.assertEqual(calls, [])
        self.assertEqual(adapter.calls, [])
        self.assertFalse(Path(config['database']).exists())

    def test_isolated_python_cli_imports_only_verified_tooling(self):
        scripts = self.tooling / 'scripts'
        scripts.mkdir()
        wrapper = scripts / 'issue_lifecycle_workflow.py'
        wrapper.write_bytes(Path(workflow.__file__).read_bytes())
        (scripts / 'issue_lifecycle_coordinator.py').write_text(
            'def coordinate(config_path, *, root, expected_issue, forbidden_roots, max_cycle_seconds):\n'
            '    assert expected_issue == 123\n'
            '    assert max_cycle_seconds == 3000\n'
            '    assert len(forbidden_roots) == 2\n'
            '    assert config_path.is_file()\n'
            f'    return {self.summary!r}\n')
        self.git('add', 'scripts')
        self.git('commit', '-qm', 'Synthetic coordinator and actual wrapper')
        revision = self.git('rev-parse', 'HEAD')
        untrusted = self.base / 'ambient-python'
        untrusted.mkdir()
        marker = self.base / 'ambient-imported'
        injected = f'from pathlib import Path\nPath({str(marker)!r}).write_text("unexpected")\n'
        (untrusted / 'sitecustomize.py').write_text(injected)
        (untrusted / 'issue_lifecycle_coordinator.py').write_text(injected)
        env = {'PATH': os.environ.get('PATH', os.defpath), 'LANG': 'C.UTF-8', **self.env,
               'GITHUB_SHA': revision, 'ISSUE_LIFECYCLE_EXPECTED_STANDARDS_REF': revision,
               'PYTHONPATH': str(untrusted)}
        result = subprocess.run([sys.executable, '-I', '-B', str(wrapper)], env=env,
                                cwd=self.workspace, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertEqual(json.loads(result.stdout)['outcome'], 'awaiting_publisher')
        self.assertFalse(marker.exists())
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_main_uses_documented_python_and_failure_exit(self):
        self.assertEqual(workflow.QUALIFIED_PYTHON, (3, 15, 1))
        output = io.StringIO()
        with patch.object(workflow.sys, 'version_info', (3, 15, 2)), patch.object(workflow, 'run') as run:
            with redirect_stdout(output):
                status = workflow.main()
        run.assert_not_called()
        self.assertEqual(status, 2)
        self.assertEqual(json.loads(output.getvalue())['reason'], 'qualified_python_required')
        with patch.object(workflow.sys, 'version_info', workflow.QUALIFIED_PYTHON):
            for outcome, status in (('awaiting_publisher', 0), ('held', 2), ('closure_unknown', 2)):
                with self.subTest(outcome=outcome), patch.object(workflow, 'run', return_value={'outcome': outcome}):
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(workflow.main(), status)

    def test_existing_estate_job_matches_wrapper_and_private_output_contract(self):
        import yaml
        root = Path(__file__).resolve().parents[1]
        document = yaml.safe_load((root / '.github/workflows/estate-merge-conflicts.yml').read_text())
        events = document.get('on', document.get(True))
        self.assertEqual(events['schedule'], [{'cron': '41 */6 * * *'}])
        self.assertIn('issue_execute', events['workflow_dispatch']['inputs']['mode']['options'])
        self.assertEqual(document['concurrency'], {
            'group': "${{ inputs.mode == 'ci_diagnosis' && 'ci-diagnosis-preflight' || 'estate-merge-conflict-reconciliation' }}", 'cancel-in-progress': False})
        job = document['jobs']['issue-execute']
        self.assertEqual(job['runs-on'], ['self-hosted', 'linux', 'conductor-cycle'])
        self.assertEqual(job['permissions'], {
            'contents': 'read', 'actions': 'read', 'pull-requests': 'read', 'issues': 'write'})
        self.assertLessEqual(job['timeout-minutes'], 55)
        for gate in ("github.repository == 'edithatogo/repository-standards'",
                     "github.ref == 'refs/heads/main'", "vars.ISSUE_LIFECYCLE_ENABLED == 'true'",
                     "vars.ISSUE_LIFECYCLE_CONFIG_PATH != ''", "github.event_name == 'schedule'",
                     "github.event_name == 'workflow_dispatch'", "inputs.mode == 'issue_execute'"):
            self.assertIn(gate, job['if'])
        checkout = next(step for step in job['steps'] if step.get('uses', '').startswith('actions/checkout@'))
        self.assertRegex(checkout['uses'], r'^actions/checkout@[0-9a-f]{40}$')
        self.assertEqual(checkout['with']['ref'], '${{ github.sha }}')
        self.assertEqual(checkout['with']['path'], '.issue-tooling')
        self.assertIs(checkout['with']['submodules'], True)
        self.assertIs(checkout['with']['persist-credentials'], False)
        self.assertFalse(any('upload-artifact' in step.get('uses', '') for step in job['steps']))
        step = next(step for step in job['steps'] if 'issue_lifecycle_workflow.py' in step.get('run', ''))
        self.assertIn('python3.15 -I -B .issue-tooling/scripts/issue_lifecycle_workflow.py', step['run'])
        self.assertEqual(step['env']['GH_TOKEN'], '${{ github.token }}')
        bindings = {'${{ github.token }}': 'fixture-token', '${{ github.sha }}': self.sha,
                    '${{ inputs.mode }}': 'issue_execute', '${{ inputs.issue_number }}': '123',
                    '${{ vars.ISSUE_LIFECYCLE_ENABLED }}': 'true',
                    '${{ vars.ISSUE_LIFECYCLE_CONFIG_PATH }}': str(self.config)}
        actual = {**self.env, **{key: bindings[value] for key, value in step['env'].items()}}
        self.assertEqual(workflow.prepare(actual, self.tooling)['config_path'], self.config)


if __name__ == '__main__':
    unittest.main()
