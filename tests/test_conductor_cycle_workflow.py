"""Exercise the persistent-runner boundary without executing a model."""

import copy
from contextlib import redirect_stdout
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import fastjsonschema

from _schema_validation import compile_schema
import yaml

import conductor_cycle_workflow as workflow_runner
from conductor_cycle_workflow import prepare
from prepare_ci_python import VERSION as QUALIFIED_PYTHON


class CycleWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.tooling = self.base / 'tooling'
        self.tooling.mkdir()
        self.consumer = self.base / 'consumer'
        self.consumer.mkdir()
        self.state = self.base / 'private-state'
        self.state.mkdir(mode=0o700)
        self.git('init', '-q')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.tooling / 'source').write_text('trusted fixture\n')
        self.git('add', 'source')
        self.git('commit', '-qm', 'fixture')
        self.sha = self.git('rev-parse', 'HEAD')
        (self.consumer / 'conductor').mkdir()
        self.config = {'repository': 'example/consumer', 'package_id': 'WP-01',
                       'limits': {'max_seconds': 60}}
        self.write_config()
        self.event = self.base / 'event.json'
        self.event.write_text(json.dumps({'repository': {
            'full_name': 'example/consumer', 'default_branch': 'main', 'fork': False,
            'private': False, 'visibility': 'public'}}))
        self.env = {
            'GITHUB_ACTIONS': 'true', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_PATH': str(self.event),
            'CONDUCTOR_CYCLE_ENABLED': 'true', 'CONDUCTOR_CYCLE_MODE': 'plan',
            'CONDUCTOR_CONFIG_PATH': 'conductor/cycle.json',
            'CONDUCTOR_EXPECTED_REPOSITORY': 'example/consumer',
            'CONDUCTOR_CHECKOUT_ROOT': str(self.consumer),
            'CONDUCTOR_STATE_ROOT': str(self.state),
            'CONDUCTOR_CHECKOUT_DECLARED': 'true',
            'CONDUCTOR_STATE_DECLARED': 'true',
            'CONDUCTOR_EXPECTED_STANDARDS_REF': self.sha,
        }

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.tooling), *args],
                                       text=True, stderr=subprocess.PIPE).strip()

    def write_config(self):
        (self.consumer / 'conductor/cycle.json').write_text(json.dumps(self.config))

    def test_dispatch_preserves_checkout_and_durable_namespace(self):
        command, directory = prepare(self.env, self.tooling)
        self.assertEqual(command[:3], [sys.executable, str(self.tooling / 'scripts/conductor_cycle.py'), 'plan'])
        self.assertIn(str(self.consumer), command)
        self.assertTrue(directory.is_relative_to(self.state))
        self.assertNotIn('--execute', command)
        again, second = prepare(self.env, self.tooling)
        self.assertEqual((command, directory), (again, second))
        self.env['CONDUCTOR_CYCLE_MODE'] = 'run'
        running, third = prepare(self.env, self.tooling)
        self.assertIn('--execute', running)
        self.assertEqual(third, directory)

    def test_untrusted_event_disabled_and_other_branch_cannot_dispatch(self):
        for key, value in [('GITHUB_EVENT_NAME', 'pull_request'),
                           ('GITHUB_EVENT_NAME', 'pull_request_target'),
                           ('GITHUB_EVENT_NAME', 'workflow_run'),
                           ('GITHUB_REF', 'refs/heads/candidate'),
                           ('CONDUCTOR_CYCLE_ENABLED', 'false')]:
            with self.subTest(key=key, value=value):
                env = {**self.env, key: value}
                with self.assertRaises(ValueError):
                    prepare(env, self.tooling)

    def test_repository_mismatch_never_selects_neighbor(self):
        self.config['repository'] = 'example/other'
        self.write_config()
        with self.assertRaises(ValueError):
            prepare(self.env, self.tooling)

    def test_stale_tooling_or_modified_source_is_rejected(self):
        with self.assertRaises(ValueError):
            prepare({**self.env, 'CONDUCTOR_EXPECTED_STANDARDS_REF': '0' * 40}, self.tooling)
        (self.tooling / 'source').write_text('changed\n')
        with self.assertRaises(ValueError):
            prepare(self.env, self.tooling)

    def test_configuration_paths_and_durable_state_cannot_escape(self):
        for path in ('../outside.json', '/tmp/config.json', 'conductor/../cycle.json'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                prepare({**self.env, 'CONDUCTOR_CONFIG_PATH': path}, self.tooling)
        with self.assertRaises(ValueError):
            prepare({**self.env, 'CONDUCTOR_STATE_ROOT': str(self.consumer)}, self.tooling)
        # A tooling checkout cannot sit inside private durable state, even
        # when the consumer checkout is elsewhere.
        nested_tooling = self.state / 'tooling'
        self.tooling.rename(nested_tooling)
        with self.assertRaises(ValueError):
            prepare(self.env, nested_tooling)
        nested_tooling.rename(self.tooling)
        target = self.base / 'linked'
        target.symlink_to(self.consumer, target_is_directory=True)
        with self.assertRaises(ValueError):
            prepare({**self.env, 'CONDUCTOR_CHECKOUT_ROOT': str(target)}, self.tooling)

    def test_nonpersistent_or_excessive_budget_is_rejected(self):
        with self.assertRaises(ValueError):
            prepare({**self.env, 'CONDUCTOR_STATE_ROOT': ''}, self.tooling)
        self.config['limits']['max_seconds'] = 3301
        self.write_config()
        with self.assertRaises(ValueError):
            prepare(self.env, self.tooling)

    def invoke(self, args, env=None):
        output = io.StringIO()
        with mock.patch.dict(workflow_runner.os.environ, env or self.env, clear=True), \
                mock.patch.object(workflow_runner.sys, 'version_info', QUALIFIED_PYTHON), \
                redirect_stdout(output):
            status = workflow_runner.main(args)
        return status, json.loads(output.getvalue())

    def test_uncommissioned_plan_completes_a_report_without_selecting_a_runner(self):
        env = {**self.env, 'CONDUCTOR_CYCLE_ENABLED': '',
               'CONDUCTOR_CHECKOUT_DECLARED': 'false', 'CONDUCTOR_STATE_DECLARED': 'false'}
        with mock.patch.object(workflow_runner, 'prepare', side_effect=AssertionError('runner selected')):
            status, result = self.invoke(['--settings-only'], env)
        self.assertEqual(status, 0)
        self.assertEqual(result['status'], 'commissioning_report_completed')
        self.assertEqual(result['stage'], 'commissioning')
        self.assertEqual(result['blockers'], ['cycle_not_enabled', 'missing_checkout_declaration',
                                            'missing_state_declaration'])
        self.assertFalse(result['settings_ready'])
        self.assertFalse(result['controller_plan_executed'])
        self.assertFalse(result['model_executed'])

    def test_all_declaration_combinations_report_readiness_without_granting_execution(self):
        variables = ('CONDUCTOR_CYCLE_ENABLED', 'CONDUCTOR_CHECKOUT_DECLARED',
                     'CONDUCTOR_STATE_DECLARED')
        reasons = ('cycle_not_enabled', 'missing_checkout_declaration', 'missing_state_declaration')
        for enabled in itertools.product((False, True), repeat=3):
            declarations = {key: str(value).lower() for key, value in zip(variables, enabled)}
            for mode in ('plan', 'run', 'status'):
                with self.subTest(enabled=enabled, mode=mode):
                    env = {**self.env, **declarations, 'CONDUCTOR_CYCLE_MODE': mode}
                    with mock.patch.object(workflow_runner, 'prepare', side_effect=AssertionError('runner selected')):
                        status, result = self.invoke(['--settings-only'], env)
                    if mode == 'plan':
                        self.assertEqual(status, 0)
                        self.assertEqual(result['settings_ready'], all(enabled))
                        self.assertEqual(result['blockers'], [reason for reason, value in zip(reasons, enabled)
                                                              if not value])
                        self.assertEqual(result['execution_readiness'], 'unverified')
                        self.assertFalse(result['controller_plan_executed'])
                    else:
                        self.assertEqual(status, 0 if all(enabled) else 2)
                        self.assertEqual(result['status'], 'settings_checked' if all(enabled) else 'blocked')
                    for flag in ('consumer_runner_verified', 'model_executed', 'receiving_verified'):
                        self.assertFalse(result[flag])

    def test_settings_check_does_not_claim_remote_filesystem_or_runner_qualification(self):
        env = {key: value for key, value in self.env.items()
               if key not in {'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'}}
        with mock.patch.object(workflow_runner, 'prepare', side_effect=AssertionError('runner selected')):
            status, result = self.invoke(['--settings-only'], env)
        self.assertEqual(status, 0)
        self.assertEqual(result['status'], 'commissioning_report_completed')
        self.assertTrue(result['settings_ready'])
        self.assertEqual(result['unverified_requirements'], [
            'consumer_runner_available', 'consumer_qualified_python', 'persistent_candidate_checkout',
            'private_durable_state', 'consumer_configuration_and_work_package',
            'qualified_model_runtime', 'receiving_acceptance'])
        self.assertFalse(result['consumer_runner_verified'])
        self.assertFalse(result['model_executed'])
        self.assertFalse(result['receiving_verified'])
        self.assertNotIn(str(self.consumer), json.dumps(result))

    def test_settings_failure_identifies_the_missing_variable_without_its_value(self):
        for variable, reason in [('CONDUCTOR_CHECKOUT_DECLARED', 'missing_checkout_declaration'),
                                 ('CONDUCTOR_STATE_DECLARED', 'missing_state_declaration')]:
            with self.subTest(variable=variable):
                status, result = self.invoke(['--settings-only'],
                                             {**self.env, 'CONDUCTOR_CYCLE_MODE': 'run', variable: ''})
                self.assertEqual(status, 2)
                self.assertEqual(result['reason'], reason)

    def test_settings_reject_invalid_mode_ref_public_path_and_declarations(self):
        for variable, value in [('CONDUCTOR_CYCLE_MODE', 'execute'),
                                ('CONDUCTOR_EXPECTED_STANDARDS_REF', 'main'),
                                ('CONDUCTOR_CONFIG_PATH', '../private.json'),
                                ('CONDUCTOR_CHECKOUT_DECLARED', 'not-a-boolean'),
                                ('CONDUCTOR_STATE_DECLARED', '/private/path')]:
            with self.subTest(variable=variable, value=value):
                status, result = self.invoke(['--settings-only'], {**self.env, variable: value})
                self.assertEqual(status, 2)
                self.assertEqual(result['status'], 'blocked')

    def test_disabled_plan_still_rejects_untrusted_or_invalid_requests(self):
        invalid = (
            ('GITHUB_EVENT_NAME', 'pull_request', 'untrusted_event'),
            ('GITHUB_REF', 'refs/heads/candidate', 'untrusted_caller'),
            ('CONDUCTOR_CYCLE_MODE', 'execute', 'invalid_cycle_mode'),
            ('CONDUCTOR_EXPECTED_STANDARDS_REF', 'main', 'unqualified_tooling_source'),
            ('CONDUCTOR_CONFIG_PATH', '../private.json', 'invalid_configuration_path'),
        )
        for key, value, reason in invalid:
            with self.subTest(key=key):
                env = {**self.env, 'CONDUCTOR_CYCLE_ENABLED': '', key: value}
                status, result = self.invoke(['--settings-only'], env)
                self.assertEqual(status, 2)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['reason'], reason)

    def test_commissioning_report_retains_all_readiness_gaps_without_private_values(self):
        output = self.base / 'github-output'
        summary = self.base / 'github-summary'
        marker = 'private-service-root-not-for-public-output'
        env = {**self.env, 'CONDUCTOR_CYCLE_ENABLED': '',
               'CONDUCTOR_CHECKOUT_DECLARED': 'false', 'CONDUCTOR_STATE_DECLARED': 'false',
               'CONDUCTOR_CHECKOUT_ROOT': '/' + marker, 'CONDUCTOR_STATE_ROOT': '/' + marker,
               'GITHUB_OUTPUT': str(output), 'GITHUB_STEP_SUMMARY': str(summary)}
        with mock.patch.object(workflow_runner, 'prepare', side_effect=AssertionError('runner selected')), \
                mock.patch.object(workflow_runner, '_directory', side_effect=AssertionError('private path read')):
            status, result = self.invoke(['--settings-only'], env)
        self.assertEqual(status, 0)
        self.assertIn('settings_ready=false\n', output.read_text())
        self.assertIn('commissioning_report_completed', output.read_text())
        self.assertIn('No controller plan or model was executed', summary.read_text())
        self.assertIn('Execution readiness: `unverified`', summary.read_text())
        self.assertIn('Controller plan executed: `false`', summary.read_text())
        self.assertIn('Model executed: `false`', summary.read_text())
        for reason in result['blockers'] + result['unverified_requirements']:
            self.assertIn(reason, summary.read_text())
        self.assertNotIn(marker, json.dumps(result) + output.read_text() + summary.read_text())

    def test_configured_plan_outputs_only_declared_settings_readiness(self):
        output = self.base / 'github-output'
        status, result = self.invoke(['--settings-only'], {**self.env, 'GITHUB_OUTPUT': str(output)})
        self.assertEqual(status, 0)
        self.assertIn('settings_ready=true\n', output.read_text())
        self.assertTrue(result['settings_ready'])
        self.assertFalse(result['controller_plan_executed'])
        self.assertEqual(result['execution_readiness'], 'unverified')

    def test_nonpublic_or_unknown_caller_cannot_select_a_worker(self):
        public = json.loads(self.event.read_text())['repository']
        for values in ({'private': True}, {'private': 0}, {'visibility': 'internal'},
                       {'visibility': None}, {'fork': True}):
            with self.subTest(values=values):
                self.event.write_text(json.dumps({'repository': public | values}))
                status, result = self.invoke(['--settings-only'], self.env)
                self.assertEqual(status, 2)
                self.assertEqual(result['reason'], 'untrusted_caller')

    def test_nondefault_dispatch_is_explicitly_rejected_on_the_hosted_runner(self):
        with mock.patch.object(workflow_runner, 'prepare', side_effect=AssertionError('runner selected')):
            status, result = self.invoke(['--settings-only'],
                                         {**self.env, 'GITHUB_REF': 'refs/heads/candidate'})
        self.assertEqual(status, 2)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['reason'], 'untrusted_caller')

    def test_declarations_cannot_replace_private_service_paths(self):
        for variable, reason in [('CONDUCTOR_CHECKOUT_ROOT', 'missing_checkout_root'),
                                 ('CONDUCTOR_STATE_ROOT', 'missing_state_root')]:
            with self.subTest(variable=variable), self.assertRaisesRegex(ValueError, reason):
                prepare({**self.env, variable: ''}, self.tooling)
        for variable, value in [('CONDUCTOR_CHECKOUT_ROOT', 'relative/checkout'),
                                ('CONDUCTOR_STATE_ROOT', '/private/../state'),
                                ('CONDUCTOR_STATE_ROOT', str(self.consumer / 'state'))]:
            with self.subTest(variable=variable, value=value), self.assertRaises(ValueError):
                prepare({**self.env, variable: value}, self.tooling)

    def test_malformed_event_and_unexpected_errors_never_publish_input_contents(self):
        marker = 'private-provider-and-checkout-data'
        self.event.write_text(marker)
        status, result = self.invoke(['--settings-only'])
        self.assertEqual(status, 2)
        self.assertEqual(result['reason'], 'invalid_workflow_input')
        self.assertNotIn(marker, json.dumps(result))
        with mock.patch.object(workflow_runner, 'prepare', side_effect=ValueError(marker)):
            status, result = self.invoke([])
        self.assertEqual(status, 2)
        self.assertEqual(result['reason'], 'workflow_preflight_failed')
        self.assertNotIn(marker, json.dumps(result))

    def test_runner_preflight_keeps_exec_replacement_and_reports_only_its_own_stage(self):
        class ReplacedProcess(BaseException):
            pass

        output = self.base / 'github-output'
        summary = self.base / 'github-summary'
        env = {**self.env, 'GITHUB_OUTPUT': str(output), 'GITHUB_STEP_SUMMARY': str(summary)}
        command = ['python3.15', 'conductor_cycle.py', 'run', '--execute']
        with mock.patch.dict(workflow_runner.os.environ, env, clear=True), \
                mock.patch.object(workflow_runner.sys, 'version_info', QUALIFIED_PYTHON), \
                mock.patch.object(workflow_runner, 'prepare', return_value=(command, self.state)), \
                mock.patch.object(workflow_runner.os, 'execv', side_effect=ReplacedProcess) as execute, \
                self.assertRaises(ReplacedProcess):
            workflow_runner.main([])
        execute.assert_called_once_with(command[0], command)
        self.assertIn('preflight_status=runner_checked', output.read_text())
        self.assertIn('Model executed: `false`', summary.read_text())
        self.assertNotIn(str(self.consumer), summary.read_text())

    def test_unqualified_python_has_a_specific_failure(self):
        for version in ((3, 12, 0), (3, 15, 2)):
            with self.subTest(version=version):
                output = io.StringIO()
                with mock.patch.object(workflow_runner.sys, 'version_info', version), \
                        mock.patch.dict(workflow_runner.os.environ, self.env, clear=True), \
                        redirect_stdout(output):
                    status = workflow_runner.main(['--settings-only'])
                self.assertEqual(status, 2)
                self.assertEqual(json.loads(output.getvalue())['reason'], 'qualified_python_required')

    def test_example_validates_and_contract_rejects_missing_checks(self):
        root = Path(__file__).resolve().parents[1]
        schema = json.loads((root / 'schemas/conductor-cycle-config-v1.schema.json').read_text())
        validate = compile_schema(schema)
        config = json.loads((root / 'examples/conductor-cycle/config.json').read_text())
        validate(config)
        self.assertFalse(config['enabled'])
        broken = copy.deepcopy(config)
        broken['checks'] = []
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            validate(broken)
        broken = copy.deepcopy(config)
        broken['runtime']['command'] = ['codex', '--dangerously-bypass-approvals-and-sandbox']
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            validate(broken)
        broken = copy.deepcopy(config)
        broken.update(unit='track', phase='Phase 1: behavior')
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            validate(broken)

    def test_reusable_entry_does_not_add_write_tokens_or_ephemeral_state(self):
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root / '.github/workflows/reusable-conductor-cycle.yml').read_text())
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        job = workflow['jobs']['cycle']
        self.assertIn('self-hosted', job['runs-on'])
        self.assertIn('conductor-cycle', job['runs-on'])
        checkout = next(step for step in job['steps'] if step.get('uses', '').startswith('actions/checkout@'))
        self.assertIs(checkout['with']['persist-credentials'], False)
        step = job['steps'][-1]
        self.assertEqual(step['env']['CONDUCTOR_CYCLE_ENABLED'], '${{ vars.CONDUCTOR_CYCLE_ENABLED }}')
        self.assertFalse({'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'} & set(step['env']))
        self.assertFalse({'GH_TOKEN', 'GITHUB_TOKEN', 'OPENAI_API_KEY'} & set(step['env']))
        variables = {'CONDUCTOR_CYCLE_ENABLED': 'true'}
        inputs = {'mode': 'plan', 'config-path': 'conductor/cycle.json',
                  'standards-ref': self.sha}
        bindings = {'${{ github.repository }}': 'example/consumer',
                    '${{ job.workflow_sha }}': self.sha}
        bindings.update({'${{ vars.' + key + ' }}': value for key, value in variables.items()})
        bindings.update({'${{ inputs.' + key + ' }}': value for key, value in inputs.items()})
        # Only the qualified runner service supplies private absolute paths.
        actual = {key: value for key, value in self.env.items()
                  if key.startswith('GITHUB_') or
                  key in {'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'}}
        actual.update({key: bindings[value] for key, value in step['env'].items()})
        command, _ = prepare(actual, self.tooling)
        self.assertEqual(command[2], 'plan')
        self.assertEqual(command[command.index('--root') + 1], str(self.consumer))

    def test_hosted_settings_check_precedes_the_persistent_runner(self):
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root / '.github/workflows/reusable-conductor-cycle.yml').read_text())
        configuration = workflow['jobs']['configuration']
        self.assertEqual(QUALIFIED_PYTHON, (3, 15, 1))
        self.assertEqual(configuration['runs-on'], 'ubuntu-24.04')
        setup_python = next(step for step in configuration['steps']
                            if step.get('uses', '').startswith('actions/setup-python@'))
        self.assertEqual(setup_python['with']['python-version'],
                         '.'.join(map(str, QUALIFIED_PYTHON)))
        public = "github.event.repository.visibility == 'public' && github.event.repository.fork == false"
        self.assertEqual(configuration['if'], public)
        self.assertTrue(workflow['jobs']['cycle']['if'].startswith(public + ' &&'))
        self.assertEqual(configuration['outputs']['settings_ready'], '${{ steps.preflight.outputs.settings_ready }}')
        self.assertIn('--settings-only', configuration['steps'][-1]['run'])
        env = configuration['steps'][-1]['env']
        self.assertFalse({'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'} & set(env))
        self.assertEqual(env['CONDUCTOR_CHECKOUT_DECLARED'], "${{ vars.CONDUCTOR_CHECKOUT_ROOT != '' }}")
        self.assertEqual(env['CONDUCTOR_STATE_DECLARED'], "${{ vars.CONDUCTOR_STATE_ROOT != '' }}")
        # Actions prints step env/inputs before Python starts. No step or job
        # may bind a private absolute path through that public channel.
        self.assertFalse({'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'} & set(workflow.get('env', {})))
        for job in workflow['jobs'].values():
            self.assertFalse({'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'} & set(job.get('env', {})))
            for step in job['steps']:
                self.assertFalse({'CONDUCTOR_CHECKOUT_ROOT', 'CONDUCTOR_STATE_ROOT'} & set(step.get('env', {})))
        self.assertEqual(workflow['jobs']['cycle']['needs'], 'configuration')
        self.assertIn("needs.configuration.result == 'success'", workflow['jobs']['cycle']['if'])
        self.assertIn("needs.configuration.outputs.settings_ready == 'true'", workflow['jobs']['cycle']['if'])
        self.assertIn("vars.CONDUCTOR_CYCLE_ENABLED == 'true'", workflow['jobs']['cycle']['if'])

    def test_central_manual_caller_defaults_to_plan_and_binds_the_received_head(self):
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root / '.github/workflows/conductor-cycle.yml').read_text())
        triggers = workflow.get('on', workflow.get(True))
        self.assertEqual(set(triggers), {'workflow_dispatch'})
        self.assertEqual(triggers['workflow_dispatch']['inputs']['mode']['default'], 'plan')
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        job = workflow['jobs']['cycle']
        self.assertEqual(job['uses'], './.github/workflows/reusable-conductor-cycle.yml')
        self.assertEqual(job['with']['standards-ref'], '${{ github.sha }}')
        self.assertNotIn('secrets', job)
        self.assertNotIn('CONDUCTOR_CYCLE_ENABLED', job.get('if', ''))


class ToolingSourceBindingTests(unittest.TestCase):
    WORKFLOW_PATH = 'edithatogo/repository-standards/.github/workflows/reusable-conductor-cycle.yml'

    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.workflow = yaml.safe_load(
            (root / '.github/workflows/reusable-conductor-cycle.yml').read_text())
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = {
            'PATH': str(Path(sys.executable).parent) + os.pathsep + os.defpath,
            'STANDARDS_REF': '1' * 40,
            'WORKFLOW_SHA': '1' * 40,
            'WORKFLOW_REF': self.WORKFLOW_PATH + '@' + '1' * 40,
            'WORKFLOW_REPOSITORY': 'edithatogo/repository-standards',
            'WORKFLOW_FILE_PATH': '.github/workflows/reusable-conductor-cycle.yml',
            'CALLER_EVENT_NAME': 'workflow_dispatch',
            'CALLER_REPOSITORY': 'example/consumer',
            'CALLER_SHA': '3' * 40,
            'CALLER_REF': 'refs/heads/main',
            'CALLER_DEFAULT_BRANCH': 'main',
            'CALLER_FORK': 'false',
        }

    def assert_precheckout(self, changes, succeeds, reason=''):
        for name, job in self.workflow['jobs'].items():
            with self.subTest(job=name, changes=changes):
                step = job['steps'][0]
                self.assertIn('run', step)
                self.assertNotIn('continue-on-error', step)
                result = subprocess.run(
                    ['bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', step['run']],
                    cwd=self.temp.name, env={**self.env, **changes},
                    text=True, capture_output=True, check=False, timeout=10)
                self.assertEqual(result.returncode == 0, succeeds,
                                 result.stdout + result.stderr)
                if reason:
                    self.assertIn(reason, result.stdout + result.stderr)

    def test_pinned_consumers_keep_their_own_repository_commit_and_default_branch(self):
        self.assert_precheckout({}, True)
        # The reusable job's identity stays canonical when the calling consumer
        # has a different default branch. A schedule has no dispatch input scope.
        self.assert_precheckout({'CALLER_DEFAULT_BRANCH': 'trunk',
                                 'CALLER_REF': 'refs/heads/trunk',
                                 'CALLER_EVENT_NAME': 'schedule'}, True)

    def test_central_local_main_call_binds_caller_and_reusable_revision(self):
        self.assert_precheckout({
            'WORKFLOW_REF': self.WORKFLOW_PATH + '@refs/heads/main',
            'CALLER_REPOSITORY': 'edithatogo/repository-standards',
            'CALLER_SHA': self.env['WORKFLOW_SHA'],
        }, True)

    def test_workflow_selectors_require_literal_full_sha_or_the_bound_central_main_ref(self):
        selectors = [
            '', self.WORKFLOW_PATH, self.WORKFLOW_PATH + '@',
            '@' + '1' * 40,
            '.github/workflows/reusable-conductor-cycle.yml@' + '1' * 40,
            'example/other/.github/workflows/reusable-conductor-cycle.yml@' + '1' * 40,
            self.WORKFLOW_PATH + '@' + '2' * 40,
            self.WORKFLOW_PATH + '@' + '1' * 8,
            self.WORKFLOW_PATH + '@main',
            self.WORKFLOW_PATH + '@refs/heads/candidate',
            self.WORKFLOW_PATH + '@v1',
            self.WORKFLOW_PATH + '@refs/tags/v1',
        ]
        for selector in selectors:
            for caller in ({}, {'CALLER_REPOSITORY': 'edithatogo/repository-standards',
                                'CALLER_SHA': self.env['WORKFLOW_SHA']}):
                self.assert_precheckout({**caller, 'WORKFLOW_REF': selector},
                                        False, 'unqualified_workflow_ref')
        self.assert_precheckout({'WORKFLOW_REF': self.WORKFLOW_PATH + '@refs/heads/main'},
                                False, 'unqualified_workflow_ref')

    def test_central_main_exception_rejects_missing_or_mismatched_caller_identity(self):
        central = {
            'WORKFLOW_REF': self.WORKFLOW_PATH + '@refs/heads/main',
            'CALLER_REPOSITORY': 'edithatogo/repository-standards',
            'CALLER_SHA': self.env['WORKFLOW_SHA'],
        }
        for changed in [
            {'CALLER_REPOSITORY': ''},
            {'CALLER_REPOSITORY': 'example/consumer'},
            {'CALLER_SHA': ''},
            {'CALLER_SHA': '2' * 40},
            {'CALLER_DEFAULT_BRANCH': 'trunk', 'CALLER_REF': 'refs/heads/trunk'},
        ]:
            self.assert_precheckout({**central, **changed}, False, 'unqualified_workflow_ref')

    def test_immutable_input_cannot_select_another_tooling_commit(self):
        self.assert_precheckout({'STANDARDS_REF': '2' * 40}, False,
                                'standards_ref_mismatch')

    def test_missing_or_invalid_job_identity_has_no_input_fallback(self):
        for variable in ('WORKFLOW_SHA', 'WORKFLOW_REPOSITORY', 'WORKFLOW_FILE_PATH'):
            self.assert_precheckout({variable: ''}, False, 'unqualified_workflow_identity')
        for variable, value in [('WORKFLOW_SHA', 'main'),
                                ('WORKFLOW_REPOSITORY', 'example/consumer'),
                                ('WORKFLOW_FILE_PATH', '.github/workflows/conductor-cycle.yml')]:
            self.assert_precheckout({variable: value}, False, 'unqualified_workflow_identity')

    def test_invalid_input_is_rejected_without_becoming_an_execution_selector(self):
        for value in ('', 'main', '1' * 39, '1' * 41):
            self.assert_precheckout({'STANDARDS_REF': value}, False, 'standards_ref_mismatch')

    def test_unsupported_callers_are_rejected_before_any_checkout(self):
        for variable, value in [('CALLER_EVENT_NAME', 'pull_request'),
                                ('CALLER_EVENT_NAME', 'pull_request_target'),
                                ('CALLER_EVENT_NAME', 'workflow_run'),
                                ('CALLER_REF', 'refs/heads/candidate'),
                                ('CALLER_DEFAULT_BRANCH', ''),
                                ('CALLER_FORK', 'true'),
                                ('CALLER_FORK', '')]:
            self.assert_precheckout({variable: value}, False, 'untrusted_caller')

    def test_checkout_and_runtime_use_job_identity_after_the_inline_guard(self):
        expected_bindings = {
            'STANDARDS_REF': '${{ inputs.standards-ref }}',
            'WORKFLOW_SHA': '${{ job.workflow_sha }}',
            'WORKFLOW_REF': '${{ job.workflow_ref }}',
            'WORKFLOW_REPOSITORY': '${{ job.workflow_repository }}',
            'WORKFLOW_FILE_PATH': '${{ job.workflow_file_path }}',
            'CALLER_EVENT_NAME': '${{ github.event_name }}',
            'CALLER_REPOSITORY': '${{ github.repository }}',
            'CALLER_SHA': '${{ github.sha }}',
            'CALLER_REF': '${{ github.ref }}',
            'CALLER_DEFAULT_BRANCH': '${{ github.event.repository.default_branch }}',
            'CALLER_FORK': '${{ github.event.repository.fork }}',
        }
        for name, job in self.workflow['jobs'].items():
            with self.subTest(job=name):
                self.assertEqual(job['steps'][0]['env'], expected_bindings)
                self.assertNotIn('python', job['steps'][0]['run'].lower())
                runtime = job['steps'][-1]['run']
                self.assertIn('sys.version_info[:3] != (3, 15, 1)', runtime)
                self.assertIn('-m venv --without-pip .conductor-tooling/.venv', runtime)
                self.assertIn('.conductor-tooling/.venv/bin/python -B ', runtime)
                checkout = job['steps'][1]
                self.assertTrue(checkout['uses'].startswith('actions/checkout@'))
                self.assertEqual(checkout['with']['repository'], 'edithatogo/repository-standards')
                self.assertEqual(checkout['with']['ref'], '${{ job.workflow_sha }}')
                self.assertNotIn('continue-on-error', checkout)
                self.assertEqual(job['steps'][-1]['env']['CONDUCTOR_EXPECTED_STANDARDS_REF'],
                                 '${{ job.workflow_sha }}')


if __name__ == '__main__':
    unittest.main()
