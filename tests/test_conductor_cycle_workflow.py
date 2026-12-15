"""Exercise the persistent-runner boundary without executing a model."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import fastjsonschema
import yaml

from conductor_cycle_workflow import prepare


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
            'full_name': 'example/consumer', 'default_branch': 'main', 'fork': False}}))
        self.env = {
            'GITHUB_ACTIONS': 'true', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_PATH': str(self.event),
            'CONDUCTOR_CYCLE_ENABLED': 'true', 'CONDUCTOR_CYCLE_MODE': 'plan',
            'CONDUCTOR_CONFIG_PATH': 'conductor/cycle.json',
            'CONDUCTOR_EXPECTED_REPOSITORY': 'example/consumer',
            'CONDUCTOR_CHECKOUT_ROOT': str(self.consumer),
            'CONDUCTOR_STATE_ROOT': str(self.state),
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

    def test_example_validates_and_contract_rejects_missing_checks(self):
        root = Path(__file__).resolve().parents[1]
        schema = json.loads((root / 'schemas/conductor-cycle-config-v1.schema.json').read_text())
        validate = fastjsonschema.compile(schema)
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
        self.assertIn('vars.CONDUCTOR_STATE_ROOT', step['env']['CONDUCTOR_STATE_ROOT'])
        self.assertFalse({'GH_TOKEN', 'GITHUB_TOKEN', 'OPENAI_API_KEY'} & set(step['env']))
        variables = {'CONDUCTOR_CYCLE_ENABLED': 'true',
                     'CONDUCTOR_CHECKOUT_ROOT': str(self.consumer),
                     'CONDUCTOR_STATE_ROOT': str(self.state)}
        inputs = {'mode': 'plan', 'config-path': 'conductor/cycle.json',
                  'standards-ref': self.sha}
        bindings = {'${{ github.repository }}': 'example/consumer'}
        bindings.update({'${{ vars.' + key + ' }}': value for key, value in variables.items()})
        bindings.update({'${{ inputs.' + key + ' }}': value for key, value in inputs.items()})
        actual = {key: value for key, value in self.env.items() if key.startswith('GITHUB_')}
        actual.update({key: bindings[value] for key, value in step['env'].items()})
        command, _ = prepare(actual, self.tooling)
        self.assertEqual(command[2], 'plan')


if __name__ == '__main__':
    unittest.main()
