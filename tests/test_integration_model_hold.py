"""Structural trigger-isolation checks, not native dispatch or sandbox evidence."""

from copy import deepcopy
import hashlib
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = '.github/workflows/local-integration-model-benchmark.yml'
POLICY_PATH = '.github/workflows/policy-gate.yml'
FIXTURE_PATH = 'tests/fixtures/held-cpu-benchmark.yml.txt'
FIXTURE_SHA256 = '80d9ec6b97b36cc58bc0ead635d3fc1d6c822a8dbabcc90af41bc12b235b473c'
TEST_FILES = (
    'test_integration_model_benchmark.py',
    'test_integration_model_timeout.py',
    'test_integration_model_hold.py',
)
REQUIRED_PATHS = {
    WORKFLOW_PATH, POLICY_PATH, FIXTURE_PATH,
    'scripts/integration_model_benchmark.py',
    *(f'tests/{name}' for name in TEST_FILES),
    'tooling/integration-model.sha256',
    'tooling/estate-evidence-requirements.txt',
    'tooling/community-bootstrap-build-requirements.txt',
    'tooling/community-bootstrap-requirements.txt',
}
TEST_COMMANDS = ''.join(
    f'PYTHONPATH=scripts python -m unittest discover -s tests -p {name} -v\n'
    for name in TEST_FILES
)


class IntegrationModelHoldTests(unittest.TestCase):
    def setUp(self):
        data = (ROOT / FIXTURE_PATH).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), FIXTURE_SHA256)
        fixture = yaml.safe_load(data)
        self.assertEqual(set(fixture), {'cpu-benchmark'})
        self.fixture = fixture['cpu-benchmark']
        self.workflow = yaml.safe_load((ROOT / WORKFLOW_PATH).read_text(encoding='utf-8'))
        policy = yaml.safe_load((ROOT / POLICY_PATH).read_text(encoding='utf-8'))
        # Reuse the reviewed policy toolchain as the authority; do not duplicate
        # its runtime version, action pins, dependency versions or hash locks.
        policy_steps = policy['jobs']['policy-gate']['steps']
        validation_index = next(
            index for index, step in enumerate(policy_steps)
            if step.get('name') == 'Validate policy control plane'
        )
        setup = policy_steps[:validation_index]
        # Only full/installed-tool qualification needs the private copied
        # interpreter. This held job runs the three model test modules below.
        # Exclude exactly that reviewed preparation, retaining exact equality
        # for every shared action, dependency command and other step.
        private_runtime = {
            'name': 'Prepare a private copied test interpreter',
            'run': 'python -I -S -B scripts/prepare_ci_python.py --with-pip',
        }
        # The full policy suite also tests the separate native bundle adapter.
        # This held integration-model job has no native-contract dependency.
        # Exclude only these exact reviewed source preparations, without adding
        # downloads, dependencies or execution to the held job itself.
        native_contract = [
            {
                'name': 'Check out the pinned shared native decision contract',
                'uses': next(step['uses'] for step in setup
                             if step.get('uses', '').startswith('actions/checkout@')),
                'with': {
                    'repository': 'edithatogo/models_lang',
                    'ref': 'ae72bcc2c39e2ea91319af5b11e29d69547ec987',
                    'path': '.generated/native-decision-runtime',
                    'persist-credentials': False,
                    'submodules': False,
                },
            },
            {
                'name': 'Install the shared stdlib contract for offline regressions',
                'run': (
                    'test "$(git -C .generated/native-decision-runtime rev-parse HEAD)" '
                    '= ae72bcc2c39e2ea91319af5b11e29d69547ec987\n'
                    'python -I -B scripts/install_verified_local_package.py \\\n'
                    '  --source .generated/native-decision-runtime \\\n'
                    '  --expected-commit ae72bcc2c39e2ea91319af5b11e29d69547ec987 \\\n'
                    '  --expected-tree 4adecb12e4d7957de24d6479dd5b721c35e892a0 \\\n'
                    '  --expected-package-sha256 '
                    'eca6c7fecab654ffbcbdf0784b75be6768709c1d5f1ec86f319c52ebf9f948fa\n'
                    'python -m pip check\n'
                ),
            },
        ]
        full_suite_only = [private_runtime, *native_contract]
        for step in full_suite_only:
            self.assertEqual(setup.count(step), 1)
        self.native_contract = native_contract
        self.policy_setup = [step for step in setup if step not in full_suite_only]

    def _assert_hold(self, workflow):
        self.assertEqual(set(workflow['jobs']), {'validation-only'})
        # Even a literal false job must not return to the executable file.
        # Keep the old timeout and trigger controls against the frozen job.
        self._assert_fixture(self.fixture)
        # PyYAML's YAML 1.1 loader decodes the unquoted Actions key "on" as True.
        event_key = 'on' if 'on' in workflow else True
        self.assertEqual(set(workflow),
                         {'name', event_key, 'permissions', 'concurrency', 'jobs'})
        events = workflow[event_key]
        self.assertEqual(set(events), {'pull_request', 'workflow_dispatch'})
        self.assertIsNone(events['workflow_dispatch'], 'dispatch has no enabling inputs')
        self.assertEqual(set(events['pull_request']), {'paths'})
        self.assertEqual(set(events['pull_request']['paths']), REQUIRED_PATHS)
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(workflow['concurrency'], {
            'group': 'integration-model-${{ github.ref }}', 'cancel-in-progress': True,
        })


        # The only executable job is the existing policy setup followed by these
        # three test modules. Exact step structure rejects added run/uses/env,
        # alternative checkout credentials, a model CLI, or reusable workflows.
        self.assertEqual(workflow['jobs']['validation-only'], {
            'runs-on': 'ubuntu-24.04',
            'timeout-minutes': 10,
            'steps': self.policy_setup + [{
                'name': 'Validate held model workflow without assets or inference',
                'run': TEST_COMMANDS,
            }],
        })

    def _assert_fixture(self, benchmark):
        self.assertIs(benchmark.get('if'), False)
        self.assertEqual(set(benchmark), {'if', 'runs-on', 'timeout-minutes', 'steps'})
        self.assertEqual(benchmark['runs-on'], 'ubuntu-24.04')
        self.assertEqual(benchmark['timeout-minutes'], 15)

    def _mutation(self):
        # Every negative control starts from a valid actual workflow, so an
        # unrelated pre-existing failure cannot make the mutation appear caught.
        self._assert_hold(self.workflow)
        return deepcopy(self.workflow)

    def test_constant_hold_covers_pull_requests_refreshes_and_dispatch(self):
        workflow = self._mutation()
        workflow['jobs']['cpu-benchmark'] = deepcopy(self.fixture)
        with self.assertRaises(AssertionError):
            self._assert_hold(workflow)

    def test_native_contract_preparation_does_not_expand_held_job(self):
        for step in self.native_contract:
            with self.subTest(step=step['name']):
                workflow = self._mutation()
                workflow['jobs']['validation-only']['steps'].append(deepcopy(step))
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)

    def test_missing_true_and_event_dependent_guards_are_rejected(self):
        for guard in (None, True, 0, '', '${{ true }}',
                      "github.event_name == 'workflow_dispatch'",
                      "${{ false || github.event_name == 'workflow_dispatch' }}",
                      '${{ inputs.enable_model }}'):
            with self.subTest(guard=guard):
                workflow = self._mutation()
                workflow['jobs']['cpu-benchmark'] = deepcopy(self.fixture)
                if guard is None:
                    del workflow['jobs']['cpu-benchmark']['if']
                else:
                    workflow['jobs']['cpu-benchmark']['if'] = guard
                with self.assertRaises(AssertionError):
                    self._assert_fixture(workflow['jobs']['cpu-benchmark'])
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)

    def test_enabling_dispatch_inputs_are_rejected(self):
        workflow = self._mutation()
        event_key = 'on' if 'on' in workflow else True
        workflow[event_key]['workflow_dispatch'] = {
            'inputs': {'enable_model': {'type': 'boolean', 'default': True}},
        }
        with self.assertRaises(AssertionError):
            self._assert_hold(workflow)

    def test_changed_benchmark_runner_is_rejected(self):
        workflow = self._mutation()
        workflow['jobs']['cpu-benchmark'] = {**self.fixture, 'runs-on': 'ubuntu-latest'}
        with self.assertRaises(AssertionError):
            self._assert_fixture(workflow['jobs']['cpu-benchmark'])
        with self.assertRaises(AssertionError):
            self._assert_hold(workflow)

    def test_enabling_environment_at_every_scope_is_rejected(self):
        for scope in ('workflow', 'benchmark', 'validation', 'step'):
            with self.subTest(scope=scope):
                workflow = self._mutation()
                targets = {
                    'workflow': workflow,
                    'benchmark': deepcopy(self.fixture),
                    'validation': workflow['jobs']['validation-only'],
                    'step': workflow['jobs']['validation-only']['steps'][-1],
                }
                targets[scope]['env'] = {'ENABLE_MODEL': 'true'}
                with self.assertRaises(AssertionError):
                    if scope == 'benchmark':
                        self._assert_fixture(targets[scope])
                    else:
                        self._assert_hold(workflow)

    def test_active_acquisition_loader_and_model_commands_are_rejected(self):
        for command in (
            'curl https://huggingface.co/example/model/resolve/main/model.onnx',
            'python -m pip install onnxruntime tokenizers',
            'python scripts/integration_model_benchmark.py --assets /tmp/model',
            'python -c "from integration_model_benchmark import main; main()"',
            'python -c "from semantic_benchmark import LocalNLI; LocalNLI()"',
        ):
            with self.subTest(command=command):
                workflow = self._mutation()
                workflow['jobs']['validation-only']['steps'].append({'run': command})
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)

    def test_reusable_calls_and_additional_jobs_are_rejected(self):
        for location in ('new-job', 'validation-job', 'step'):
            with self.subTest(location=location):
                workflow = self._mutation()
                call = {'uses': './.github/workflows/model-runtime.yml'}
                if location == 'new-job':
                    workflow['jobs']['model-runtime'] = call
                elif location == 'validation-job':
                    workflow['jobs']['validation-only'] = call
                else:
                    workflow['jobs']['validation-only']['steps'].append(call)
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)

    def test_write_permissions_and_persisted_credentials_are_rejected(self):
        for target in ('permissions', 'credentials', 'checkout-repository'):
            with self.subTest(target=target):
                workflow = self._mutation()
                checkout = next(
                    step for step in workflow['jobs']['validation-only']['steps']
                    if step.get('uses', '').startswith('actions/checkout@')
                )
                if target == 'permissions':
                    workflow['permissions']['contents'] = 'write'
                elif target == 'credentials':
                    checkout['with']['persist-credentials'] = True
                else:
                    checkout['with']['repository'] = 'example/model-runtime'
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)

    def test_unhashed_installation_and_broader_execution_are_rejected(self):
        for target in ('hashes', 'test-selection', 'skip-tests'):
            with self.subTest(target=target):
                workflow = self._mutation()
                steps = workflow['jobs']['validation-only']['steps']
                if target == 'hashes':
                    install = next(step for step in steps
                                   if step.get('name') == 'Install hash-verified policy tooling')
                    install['run'] = install['run'].replace('--require-hashes', '')
                elif target == 'test-selection':
                    steps[-1]['run'] = 'PYTHONPATH=scripts python -m unittest discover -s tests -v\n'
                else:
                    steps[-1]['if'] = '${{ false }}'
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)

    def test_hold_and_timeout_test_changes_trigger_validation(self):
        for test_file in ('test_integration_model_hold.py', 'test_integration_model_timeout.py',
                          FIXTURE_PATH.removeprefix('tests/')):
            with self.subTest(test_file=test_file):
                workflow = self._mutation()
                event_key = 'on' if 'on' in workflow else True
                workflow[event_key]['pull_request']['paths'].remove(f'tests/{test_file}')
                with self.assertRaises(AssertionError):
                    self._assert_hold(workflow)


if __name__ == '__main__':
    unittest.main()
