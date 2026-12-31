"""Authored native-Git qualification with explicit offline executor substitutes."""
from copy import deepcopy
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import conflict_executor_qualification as qualification
import local_agent_maintenance as maintenance
import merge_conflict_coding_executor as executor


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.output = self.root / 'evidence'
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps({'agent': {}, 'model': {}, 'environment': {}, 'guardrails': {}}))
        self.runtime = {
            'executor': executor.executor_identity(self.config),
            'model_id': maintenance.MODEL_TIERS['accurate'].model_repo,
            'revision': qualification.model_spec()['model_revision'],
            'evidence_mode': 'offline_fixture',
        }
        self.response = {'schema_version': 1, 'status': 'candidate', 'content':
                         '{"labels":[{"id":"a","text":"Aleph"},{"id":"b","text":"Bravo"}]}\n'}
        self.calls = []

    def agent(self, **kwargs):
        self.calls.append(kwargs)
        cwd = kwargs['cwd']
        self.assertEqual(json.loads((cwd / 'ancestor.json').read_bytes()),
                         {'labels': [{'id': 'a', 'text': 'Alpha'}, {'id': 'b', 'text': 'Beta'}]})
        self.assertNotIn('Aleph', (cwd / 'base.json').read_text())
        self.assertNotIn('Bravo', (cwd / 'head.json').read_text())
        self.assertNotIn('token', kwargs)
        before = json.loads((self.output / 'agent-1/before.json').read_bytes())
        self.assertEqual((before['state'], before['version'], before['event_count']),
                         ('conflict_consumed', 2, 2))
        self.assertTrue(before['sealed_readback_verified'])
        (cwd / 'result.json').write_text(json.dumps(self.response))
        self.assertIs(kwargs['submission_check'](), True)
        return dict(schema_version=1, status='Submitted', completed_cleanly=True,
                    model_alias=kwargs['model_alias'], endpoint=kwargs['endpoint'],
                    max_steps=kwargs['max_steps'], steps_used=2,
                    guardrail_block_count=0, guardrail_blocks=[],
                    submission_check_enabled=True, submission_check_passed=True,
                    submission_rejection_count=0)

    def run_fixture(self, callback=None):
        with patch.object(maintenance, 'run_agent', side_effect=callback or self.agent):
            result = qualification.run_fixture(output_directory=self.output,
                runtime_receipt=self.runtime, config_path=self.config)
        for flag in qualification.AUTHORITY:
            self.assertIs(result[flag], False)
        self.assertEqual(result, json.loads((self.output / 'summary.json').read_bytes()))
        return result

    def test_real_handoff_journal_candidate_and_receiver_complete_with_distinct_fixture_counts(self):
        result = self.run_fixture()
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['execution_mode'], 'offline_fixture')
        self.assertEqual(result['executor_invocations'], 1)
        self.assertEqual(result['fixture_executor_calls'], 1)
        self.assertEqual(result['native_model_calls_observed'], 0)
        self.assertIsNone(result['native_call_accounting_passed'])
        self.assertEqual(result['model_calls_reported'], 2)
        self.assertTrue(result['consumption_verified_before_executor'])
        self.assertTrue(result['duplicate_excluded'])
        self.assertTrue(all(result['independent_checks'].values()))
        self.assertEqual(len(self.calls), 1)
        self.assertTrue((self.output / 'candidate/candidate.bundle').is_file())
        self.assertEqual(json.loads((self.output / 'agent-1/result.json').read_bytes()), self.response)
        self.assertEqual(json.loads((self.output / 'agent-1/receipt.json').read_bytes())['status'], 'Submitted')
        journal = json.loads((self.output / 'journal.json').read_bytes())
        self.assertEqual(len(journal['events']), 3)
        self.assertEqual(journal['record']['state'], 'conflict_finished')
        source = json.loads((self.output / 'source-manifest.json').read_bytes())
        self.assertIn('scripts/merge_conflict_coding_executor.py', source)
        self.assertIn('scripts/_github_api.py', source)
        self.assertEqual(result['source_manifest_sha256'], qualification.digest(source))
        self.assertNotIn('Aleph', json.dumps(result))
        self.assertTrue(all(path.stat().st_mode & 0o077 == 0 for path in self.output.rglob('*')))
        manifest = json.loads((self.output / 'file-manifest.json').read_bytes())
        self.assertIn('candidate/candidate.bundle', manifest['files'])
        self.assertIn('agent-1/result.json', manifest['files'])
        paths = {str(path.relative_to(self.output)) for path in self.output.rglob('*') if path.is_file()}
        self.assertEqual(set(manifest['files']), paths - {'file-manifest.json'})
        for name, row in manifest['files'].items():
            raw = (self.output / name).read_bytes()
            self.assertEqual(row, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        self.assertEqual(qualification.seal_output(self.output), manifest)

    def test_plausible_wrong_answer_retains_original_result_and_bundle_without_retry(self):
        self.response['content'] = '{"labels":[{"id":"a","text":"Aleph"},{"id":"b","text":"Beta"}]}'
        result = self.run_fixture()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['execution_reason'], 'independent_receiving_refused')
        self.assertFalse(result['independent_checks']['combined_labels'])
        self.assertTrue(result['duplicate_excluded'])
        self.assertEqual(len(self.calls), 1)
        self.assertTrue((self.output / 'candidate/candidate.bundle').is_file())
        self.assertEqual(json.loads((self.output / 'agent-1/result.json').read_bytes()), self.response)

    def test_executor_claim_is_retained_and_reopened_by_an_independent_process(self):
        result = self.run_fixture()
        self.assertTrue(result['local_journal_reopened'])
        journal = json.loads((self.output / 'journal.json').read_bytes())
        self.assertEqual(journal['scope'], 'authored_local_git_provider')
        self.assertIs(journal['off_host_durability_verified'], False)
        snapshot = json.loads((self.output / 'snapshot.json').read_bytes())
        program = '''import json, sys
from pathlib import Path
sys.path[:0] = [str(Path(sys.argv[1]) / name) for name in ('scripts', 'tests')]
from conflict_journal_qualification import NativeJournal
from maintenance_state import Hosted
api = NativeJournal(Path(sys.argv[2]), target=int(sys.argv[3]))
checkpoint = api.store().read()
api.git.required('fsck', '--full', '--strict')
print(json.dumps(dict(head=checkpoint.head, events=checkpoint.events,
                     record=Hosted(api.store()).reservation()[0], seal_tags=api.tags)))
'''
        raw = qualification.run_bounded(
            [sys.executable, '-I', '-S', '-B', '-c', program, str(qualification.ROOT),
             str(self.output / 'journal.git'), str(snapshot['repository_id'])],
            env={name: os.environ[name] for name in ('PATH', 'SYSTEMROOT', 'WINDIR') if name in os.environ},
            limit=qualification.MAX_EVIDENCE_BYTES, timeout=20)
        reopened = json.loads(raw)
        self.assertEqual(reopened, {name: journal[name] for name in reopened})
        self.assertEqual(reopened['record']['state'], 'conflict_finished')
        self.assertEqual(sum(row['arguments']['state'] == 'conflict_consumed'
                             for row in reopened['events']), 1)
        self.assertEqual(qualification.seal_output(self.output),
                         json.loads((self.output / 'file-manifest.json').read_bytes()))

    def test_abstention_is_negative_evidence_and_consumed_once(self):
        self.response = {'schema_version': 1, 'status': 'abstain', 'content': None}
        result = self.run_fixture()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['execution_reason'], 'proposal_abstained')
        self.assertEqual(result['independent_checks'], {})
        self.assertTrue(result['duplicate_excluded'])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(list((self.output / 'candidate').iterdir()), [])

    def test_unclean_executor_receipt_cannot_qualify_valid_candidate(self):
        def unclean(**kwargs):
            return dict(self.agent(**kwargs), completed_cleanly=False, status='StepLimitExceeded')
        result = self.run_fixture(unclean)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['execution_reason'], 'proposal_failed')
        self.assertTrue(result['duplicate_excluded'])
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(json.loads((self.output / 'agent-1/receipt.json').read_bytes())['completed_cleanly'])

    def test_exception_retains_consumed_attempt_and_fixed_diagnostic(self):
        def unavailable(**kwargs):
            raise RuntimeError('private runtime detail must not enter a public diagnostic')
        result = self.run_fixture(unavailable)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['executor_invocations'], 1)
        self.assertTrue(result['duplicate_excluded'])
        self.assertEqual(json.loads((self.output / 'agent-1/failure.json').read_bytes())['reason'],
                         'executor_unavailable')
        self.assertNotIn('private runtime detail', json.dumps(result))

    def test_existing_evidence_is_never_overwritten(self):
        self.output.mkdir(mode=0o700)
        marker = self.output / 'summary.json'
        marker.write_text('original')
        with patch.object(maintenance, 'run_agent') as agent, self.assertRaises(ValueError):
            qualification.run_fixture(output_directory=self.output,
                runtime_receipt=self.runtime, config_path=self.config)
        agent.assert_not_called()
        self.assertEqual(marker.read_text(), 'original')

    def test_loaded_maintenance_profile_changes_invalidate_source_manifest(self):
        original_read = qualification.batch._read_path
        baseline = qualification.source_hashes()
        for name in ('profiles/maintenance-capabilities.json', 'profiles/cumulative-maintenance.json',
                     'profiles/maintenance-sources.json'):
            with self.subTest(profile=name):
                def read(path, *args, **kwargs):
                    raw = original_read(path, *args, **kwargs)
                    return raw + b'\n' if path == qualification.ROOT / name else raw
                with patch.object(qualification.batch, '_read_path', side_effect=read):
                    changed = qualification.source_hashes()
                self.assertNotEqual(qualification.digest(baseline), qualification.digest(changed))
                self.assertEqual({key for key in changed if changed[key] != baseline[key]}, {name})

    def test_cli_preserves_preexisting_output_and_source_directory(self):
        self.output.mkdir(mode=0o700)
        marker = self.output / 'existing.json'
        marker.write_text('original')
        for output in (self.output, qualification.ROOT):
            with self.subTest(output=output), patch.object(qualification, '_native_runtime') as runtime, \
                    redirect_stdout(io.StringIO()):
                result = qualification.main(['--output-directory', str(output),
                    '--model-path', str(self.root / 'model'), '--server-pid', '3', '--execute'])
            self.assertEqual(result, 1)
            runtime.assert_not_called()
        self.assertEqual(list(self.output.iterdir()), [marker])

    def test_partial_failure_can_be_sealed_but_changed_evidence_cannot_be_resealed(self):
        self.output.mkdir(mode=0o700)
        raw = self.output / 'partial.json'
        raw.write_text('{"status":"interrupted"}')
        qualification.seal_output(self.output)
        raw.write_text('{"status":"passed"}')
        with self.assertRaisesRegex(ValueError, 'evidence_changed'):
            qualification.seal_output(self.output)

    def test_native_credit_requires_independent_model_call_observation(self):
        self.runtime['evidence_mode'] = 'native_local_agent'
        result = self.run_fixture()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['native_model_calls_observed'], 0)
        self.assertFalse(result['native_call_accounting_passed'])

    def test_execution_requires_explicit_flag_and_received_workflow_opt_in(self):
        with patch.dict('os.environ', {'EXECUTE_EXECUTOR': 'true'}, clear=True), \
                patch.object(qualification.native, 'check_collection_context') as context:
            with self.assertRaisesRegex(ValueError, 'executor_execution_not_requested'):
                qualification.check_context(False)
            context.assert_not_called()
        with patch.dict('os.environ', {}, clear=True), \
                patch.object(qualification.native, 'check_collection_context') as context:
            with self.assertRaisesRegex(ValueError, 'executor_context_refused'):
                qualification.check_context(True)
            context.assert_not_called()

    def test_passive_observer_retains_actual_messages_response_and_count(self):
        folder = self.root / 'calls'
        folder.mkdir(mode=0o700)
        observer = qualification.ModelObserver(folder)
        request = {'model': 'openai/qwen3.5-9b-mtp',
                   'messages': [{'role': 'user', 'content': 'authored fixture only'}],
                   'api_key': 'never-retain-this-value', 'api_base': maintenance.DEFAULT_LOOPBACK_ENDPOINT}
        response = {'choices': [{'message': {'role': 'assistant', 'content': 'authored output'}}]}
        calls = []
        def completion(**kwargs):
            calls.append(deepcopy(kwargs))
            return deepcopy(response)
        actual = observer.observe(completion, **request)
        self.assertEqual(actual, response)
        self.assertEqual(calls, [request])
        self.assertEqual(observer.calls, 1)
        self.assertEqual(observer.completed, 1)
        retained = (folder / 'model-1.request.json').read_text()
        self.assertIn('authored fixture only', retained)
        self.assertNotIn('never-retain-this-value', retained)
        self.assertEqual(json.loads((folder / 'model-1.response.json').read_bytes()), response)

    def test_refused_observation_does_not_count_an_unmade_model_call(self):
        folder = self.root / 'calls'
        folder.mkdir(mode=0o700)
        observer = qualification.ModelObserver(folder)
        with self.assertRaisesRegex(ValueError, 'model_observation_identity'):
            observer.observe(lambda **kwargs: self.fail('refused call reached model'),
                             model='unexpected', api_base=maintenance.DEFAULT_LOOPBACK_ENDPOINT,
                             messages=[{'role': 'user', 'content': 'authored'}])
        self.assertEqual((observer.calls, observer.completed), (0, 0))
        self.assertEqual(list(folder.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
