"""Native CF-D composition; executor outputs and provider transport are fixtures.

These tests do not qualify a model, authenticate a service or grant admission.
"""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import local_agent_maintenance as maintenance
import maintenance_state as state
import merge_conflict_coding_executor as executor
import merge_conflict_github as github
import merge_conflict_proposal as proposal
import merge_conflict_retained_inputs as retained
from merge_conflict_controller import digest
from merge_conflict_handoff_check import HandoffError
from test_maintenance_state import Git, NOW
from test_model_role_admission import candidate
import test_merge_conflict_proposal as fixtures


class CodingExecutorTests(unittest.TestCase):
    def setUp(self):
        self.producer = fixtures.ProposalAdapterTests()
        self.producer.setUp()
        self.addCleanup(self.producer.doCleanups)
        self.producer.build()
        self.candidate = self.producer.destination('coding-candidate')
        self.evidence = self.producer.destination('coding-evidence')
        self.config = self.producer.destination('coding-config') / 'config.json'
        self.config.write_text(json.dumps({'agent': {}, 'model': {}, 'environment': {}, 'guardrails': {}}))
        self.config.chmod(0o600)
        self.model = candidate()
        self.model['model_id'] = maintenance.MODEL_TIERS['accurate'].model_repo
        self.runtime = {'executor': executor.executor_identity(self.config),
                        'model_id': self.model['model_id'], 'revision': self.model['revision'],
                        'qualification': 'authored_fixture_only'}
        self.model['runtime_receipt_sha256'] = digest(self.runtime)
        self.journal = Git(target=self.producer.snapshot['repository_id'])
        self.api = type('ReadOnlyFixture', (), {'token': 'fixture-only'})()
        self.calls = []
        self.workspaces = []
        self.response = {'schema_version': 1, 'status': 'candidate', 'content': '{"value":3}\n'}
        self.native = ExitStack()
        self.addCleanup(self.native.close)
        for mod in (retained, proposal):
            self.native.enter_context(patch.object(mod, '_read_queue',
                                                   side_effect=lambda *_: deepcopy(self.producer.state)))
            self.native.enter_context(patch.object(mod, 'observe',
                                                   side_effect=lambda *_: deepcopy(self.producer.snapshot)))
        self.native.enter_context(patch.object(github, 'observe',
                                               side_effect=lambda *_: deepcopy(self.producer.snapshot)))
        self.native.enter_context(patch.object(github, 'acquire', side_effect=self.producer.acquire))
        self.native.enter_context(patch.object(proposal, 'acquire', side_effect=self.producer.acquire))
        replay = retained.reacquire_public_handoff(self.api, **self.producer.args)
        self.args = dict(**self.producer.args, snapshot=deepcopy(self.producer.snapshot),
                         expected_replay_sha256=digest(replay), model=self.model,
                         runtime_receipt=self.runtime, config_path=self.config, now=NOW,
                         retention_directory=self.candidate, evidence_directory=self.evidence,
                         verifier=self.verify, verifier_identity='fixture-independent-oracle',
                         required_checks=('combined_value', 'preserve_sides'))

    def database(self):
        return state.Hosted(self.journal.store())

    def consumed(self):
        record, _ = self.database().reservation()
        self.assertEqual(record['state'], 'conflict_consumed')
        self.assertEqual(record['version'], 2)
        return record

    def agent(self, **kwargs):
        record = self.consumed()
        self.calls.append(kwargs)
        root = kwargs['cwd']
        self.workspaces.append(root)
        self.assertEqual(root.stat().st_mode & 0o777, 0o700)
        self.assertNotIn('token', kwargs)
        self.assertNotIn('fixture-only', repr(kwargs))
        self.assertFalse((root / '.git').exists())
        self.assertEqual((root / 'ancestor.json').read_bytes(), b'{"value":0}\n')
        self.assertEqual((root / 'head.json').read_bytes(), b'{"value":1}\n')
        self.assertEqual((root / 'base.json').read_bytes(), b'{"value":2}\n')
        config = json.loads(kwargs['config_path'].read_bytes())
        self.assertIn('untrusted data', config['agent']['system_template'])
        self.assertIn('result.json', kwargs['task'])
        self.assertEqual(record['binding']['model_sha256'], digest(self.model))
        (root / 'result.json').write_text(json.dumps(self.response))
        return dict(schema_version=1, status='Submitted', completed_cleanly=True,
                    model_alias=kwargs['model_alias'], endpoint=kwargs['endpoint'],
                    max_steps=kwargs['max_steps'], steps_used=2,
                    guardrail_block_count=0, guardrail_blocks=[])

    def verify(self, tree, files, read_blob):
        self.consumed()
        return {'combined_value': json.loads(read_blob('src/options.json')) == {'value': 3},
                'preserve_sides': read_blob('left.txt') == b'new left\n'
                and read_blob('right.txt') == b'new right\n'}

    def execute(self, callback=None, **changes):
        with patch.object(maintenance, 'run_agent', side_effect=callback or self.agent):
            result = executor.execute_handoff(self.database(), self.api, **{**self.args, **changes})
        for flag in executor.execution.AUTHORITY_FLAGS:
            self.assertIs(result[flag], False)
        self.assertTrue(all(not root.exists() for root in self.workspaces))
        return result

    def test_existing_executor_follows_sealed_claim_and_native_independent_receiving(self):
        before = self.producer.fixture.git('show-ref')
        result = self.execute()
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(result['receiving']['status'], 'verified_snapshot')
        self.assertEqual(self.producer.fixture.git('show-ref'), before)
        self.assertEqual(self.database().reservation()[0]['state'], 'conflict_finished')
        evidence = json.loads((self.evidence / 'coding-1.json').read_bytes())
        self.assertEqual(evidence['status'], 'candidate')
        self.assertEqual(evidence['model_sha256'], digest(self.model))
        self.assertEqual(evidence['response_sha256'], hashlib.sha256(b'{"value":3}\n').hexdigest())
        self.assertEqual(evidence['executor_sha256'], digest(self.runtime['executor']))
        self.assertFalse(evidence['model_execution_verified'])
        self.assertNotIn('"value"', json.dumps(evidence))
        self.assertEqual((self.evidence / 'coding-1.json').stat().st_mode & 0o777, 0o600)

    def test_premature_submission_gets_feedback_within_the_same_consumed_attempt(self):
        case = self
        token = 'COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'

        class Submitted(Exception):
            pass

        class Environment:
            def __init__(self, **config):
                self.config = SimpleNamespace(**config)

            def _check_finished(self, output):
                if output['returncode'] == 0 and output['output'].lstrip().splitlines()[:1] == [token]:
                    raise Submitted

        class Agent:
            def __init__(self, model, env, **config):
                self.env = env
                self.n_calls = 0

            def run(self, task, **context):
                case.consumed()
                cwd = Path(context['cwd'])
                case.calls.append(cwd)
                case.workspaces.append(cwd)
                output = cwd / 'result.json'
                for command, data in ((token, None), ('echo ' + token, '{}'),
                                      ('printf "\\n%s\\n" ' + token, json.dumps({
                                          **case.response, 'content': 'invalid candidate JSON'}))):
                    if data is not None:
                        output.write_text(data)
                    self.n_calls += 1
                    feedback = self.env.execute({'command': command})
                    case.assertEqual(feedback['returncode'], 1)
                    case.assertIn('result.json', feedback['output'])
                    case.assertNotIn('invalid candidate JSON', feedback['output'])
                output.write_text(json.dumps(case.response))
                self.n_calls += 1
                try:
                    self.env.execute({'command': 'echo ' + token})
                except Submitted:
                    return {'exit_status': 'Submitted'}
                case.fail('valid output did not submit')

        modules = {
            'yaml': SimpleNamespace(safe_load=json.loads),
            'minisweagent.environments.local': SimpleNamespace(LocalEnvironment=Environment, Submitted=Submitted),
            'minisweagent.models.litellm_textbased_model': SimpleNamespace(LitellmTextbasedModel=dict),
            'minisweagent.agents.default': SimpleNamespace(DefaultAgent=Agent),
        }
        with patch.object(maintenance.importlib, 'import_module', side_effect=modules.__getitem__):
            result = self.execute(callback=maintenance.run_agent)
            self.assertEqual(result['status'], 'completed')
            self.assertEqual(result['receiving']['status'], 'verified_snapshot')
            self.assertEqual(json.loads((self.evidence / 'coding-1.json').read_bytes())['steps_used'], 4)
            self.evidence = self.producer.destination('duplicate-after-feedback')
            self.args['evidence_directory'] = self.evidence
            self.assertEqual(self.execute(callback=maintenance.run_agent)['reason'], 'existing_claim')
        self.assertEqual(len(self.calls), 1)

    def test_duplicate_completion_never_reinvokes_executor(self):
        self.assertEqual(self.execute()['status'], 'completed')
        self.args['evidence_directory'] = self.producer.destination('coding-duplicate')
        result = self.execute()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'existing_claim')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.journal.store().read().events), 3)

    def test_stale_observation_stops_before_claim_and_executor(self):
        with patch.object(retained, 'observe', return_value=dict(self.producer.snapshot, draft=True)):
            with self.assertRaises(HandoffError):
                self.execute()
        self.assertEqual(self.calls, [])
        self.assertEqual(self.journal.store().read().events, [])

    def test_runtime_and_config_identity_drift_stops_before_claim(self):
        changed = deepcopy(self.runtime)
        changed['executor']['model_alias'] = 'different'
        with self.assertRaises(ValueError):
            self.execute(runtime_receipt=changed)
        self.config.write_text('{}')
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(self.calls, [])
        self.assertEqual(self.journal.store().read().events, [])

    def test_wrong_replay_identity_stops_before_claim(self):
        with self.assertRaises(ValueError):
            self.execute(expected_replay_sha256='f' * 64)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.journal.store().read().events, [])

    def test_invalid_verifier_contract_never_consumes_or_invokes(self):
        for changes in (dict(verifier=None), dict(required_checks=()),
                        dict(verifier_identity='not a valid label')):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.execute(**changes)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.journal.store().read().events, [])

    def test_invalid_handoff_never_consumes_or_invokes(self):
        envelope = deepcopy(self.args['envelope'])
        envelope['items'][0]['status'] = 'candidate'
        with self.assertRaises(HandoffError):
            self.execute(envelope=envelope)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.journal.store().read().events, [])

    def test_explicit_abstention_consumes_attempt_and_preserves_reason(self):
        self.response = {'schema_version': 1, 'status': 'abstain', 'content': None}
        result = self.execute()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['reason'], 'proposal_abstained')
        self.assertFalse(result['receiving_callback_invoked'])
        self.assertEqual(json.loads((self.evidence / 'coding-1.json').read_bytes())['status'], 'abstain')
        self.assertEqual(self.database().reservation()[0]['outcome'], 'failed')

    def test_invalid_output_is_not_accepted_even_after_submission(self):
        self.response = {'schema_version': 1, 'status': 'candidate', 'content': 'not json'}
        result = self.execute()
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['receiving_callback_invoked'])
        self.assertEqual(list(self.candidate.iterdir()), [])

    def test_guardrail_blocks_reject_valid_output(self):
        def blocked(**kwargs):
            return dict(self.agent(**kwargs), guardrail_block_count=1,
                        guardrail_blocks=[{'command': 'private fixture', 'reason': 'fixture'}])
        result = self.execute(callback=blocked)
        self.assertEqual(result['status'], 'failed')
        receipt = (self.evidence / 'coding-1.json').read_text()
        self.assertIn('executor_not_completed_cleanly', receipt)
        self.assertNotIn('private fixture', receipt)

    def test_incomplete_executor_refuses_even_well_formed_response(self):
        def unfinished(**kwargs):
            return dict(self.agent(**kwargs), status='LimitsExceeded', completed_cleanly=False)
        result = self.execute(callback=unfinished)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('executor_not_completed_cleanly', (self.evidence / 'coding-1.json').read_text())

    def test_oversized_output_refuses_before_native_assembly(self):
        def oversized(**kwargs):
            result = self.agent(**kwargs)
            (kwargs['cwd'] / 'result.json').write_bytes(b' ' * (executor.MAX_OUTPUT_BYTES + 1))
            return result
        result = self.execute(callback=oversized)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['receiving_callback_invoked'])
        self.assertEqual(list(self.candidate.iterdir()), [])

    def test_config_drift_during_executor_refuses_response(self):
        def changed(**kwargs):
            result = self.agent(**kwargs)
            original = json.loads(self.config.read_bytes())
            original['agent']['step_limit'] = 1
            self.config.write_text(json.dumps(original))
            return result
        result = self.execute(callback=changed)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('executor_identity_changed', (self.evidence / 'coding-1.json').read_text())

    def test_changed_input_and_unrequested_file_are_refused(self):
        def changed(**kwargs):
            result = self.agent(**kwargs)
            (kwargs['cwd'] / 'head.json').write_text('{"changed":true}')
            (kwargs['cwd'] / 'extra.txt').write_text('outside requested output')
            return result
        result = self.execute(callback=changed)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('executor_workspace_changed', (self.evidence / 'coding-1.json').read_text())

    def test_independent_behavior_rejects_semantically_wrong_candidate(self):
        self.response['content'] = '{"value":999}\n'
        result = self.execute()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['reason'], 'independent_receiving_refused')
        self.assertFalse(result['receiving']['checks']['combined_value'])
        self.assertTrue((self.candidate / 'candidate.bundle').is_file())

    def test_uncertain_consumption_never_calls_executor(self):
        database = self.database()
        original = database.conflict
        def uncertain(arguments):
            if arguments['state'] == 'conflict_consumed':
                self.journal.fail = ('before', 'POST /git/refs')
            return original(arguments)
        with patch.object(database, 'conflict', side_effect=uncertain), \
                patch.object(maintenance, 'run_agent', side_effect=self.agent):
            result = executor.execute_handoff(database, self.api, **self.args)
        self.assertEqual(result['reason'], 'consumption_unverified')
        self.assertEqual(self.calls, [])

    def test_cancellation_before_consumption_never_calls_executor(self):
        result = self.execute(cancelled=True)
        self.assertEqual(result['status'], 'not_started')
        self.assertEqual(self.calls, [])

    def test_ordinary_text_residual_is_refused_without_executor_call(self):
        self.producer.path = 'src/options.txt'
        self.producer.original = {'src/options.txt': b'old\n'}
        self.producer.head_files = {'src/options.txt': b'head\n'}
        self.producer.base_files = {'src/options.txt': b'base\n'}
        self.producer.fixture.output = self.producer.fixture.root / 'text-tree.json'
        self.producer.build()
        replay = retained.reacquire_public_handoff(self.api, **self.producer.args)
        self.args.update(**self.producer.args, snapshot=deepcopy(self.producer.snapshot),
                         expected_replay_sha256=digest(replay))
        with patch.object(maintenance, 'run_agent') as run:
            result = executor.execute_handoff(self.database(), self.api, **self.args)
        run.assert_not_called()
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['receiving_callback_invoked'])
        self.assertEqual(self.database().reservation()[0]['outcome'], 'failed')
        self.assertEqual(len(self.journal.store().read().events), 3)
        evidence = json.loads((self.evidence / 'coding-1.json').read_bytes())
        self.assertEqual(evidence['reason'], 'executor_json_input_required')
        self.assertEqual(list(self.candidate.iterdir()), [])


class JSONInputScopeTests(unittest.TestCase):
    """Benign format fixtures check the adapter before any executor invocation."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.config_path = self.root / 'config.json'
        self.config_path.write_text('{"agent":{},"model":{},"environment":{},"guardrails":{}}')
        self.identity, self.config = executor._configuration(self.config_path)
        self.sequence = 0

    def refuse(self, path, changed):
        self.sequence += 1
        evidence = self.root / str(self.sequence)
        evidence.mkdir(mode=0o700)
        sources = {'ancestor': b'{"value":0}\n', 'head': b'{"value":1}\n', 'base': b'{"value":2}\n'}
        sources.update(changed)
        request = dict(path=path, inputs=sources,
                       input_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
                       maximum_response_bytes=executor.repair.MAX_BYTES)
        with patch.object(maintenance, 'run_agent') as run:
            with self.assertRaises(ValueError):
                executor._run_proposal(request, identity=self.identity, config=self.config,
                    config_path=self.config_path, model_sha256='a' * 64,
                    evidence_directory=evidence, sequence=1)
        run.assert_not_called()
        receipt = json.loads((evidence / 'coding-1.json').read_bytes())
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['reason'], 'executor_json_input_required')
        self.assertIsNone(receipt['steps_used'])

    def test_json_bytes_with_non_json_extension_are_not_forwarded(self):
        self.refuse('src/options.txt', {})

    def test_each_source_must_be_a_supported_json_object(self):
        for name in executor.repair.INPUTS:
            for raw in (b'[]', b'null', b'"text"', b'1', b'true'):
                with self.subTest(source=name, raw=raw):
                    self.refuse('src/options.json', {name: raw})

    def test_malformed_and_duplicate_json_are_not_forwarded(self):
        for raw in (b'{"value":', b'{"value":1,"value":2}', b'{"value":NaN}', b'\xff'):
            with self.subTest(raw=raw):
                self.refuse('src/options.json', {'head': raw})

    def test_protected_json_path_is_not_forwarded(self):
        self.refuse('profiles/options.json', {})


if __name__ == '__main__':
    unittest.main()
