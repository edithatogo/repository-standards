"""Collector contract tests; authored HTTP responses are not native model evidence."""
import base64
import copy
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import textwrap
import unittest
from unittest.mock import patch

import conflict_coding_native as native
from bounded_process import ProcessError, ProcessTimeout


class NativeDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.bundle = native.plan()
        self.calls = []

    def response(self, payload, timeout):
        self.calls.append(json.loads(payload))
        body = {'model': native.MODEL_ALIAS,
                'choices': [{'message': {'content': '{"replacement":null}'}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 100, 'completion_tokens': 6, 'total_tokens': 106}}
        return 200, json.dumps(body).encode(), False

    def test_two_frozen_greedy_passes_retain_raw_responses_and_abstentions(self):
        checkpoints = []
        collection = native.collect(self.bundle, self.response, checkpoint=lambda c: checkpoints.append(len(c['rows'])))
        report = native.summarize(self.bundle, collection, setup_outcome='success', cleanup_verified=True)
        self.assertEqual(len(self.calls), 12)
        self.assertEqual(checkpoints, list(range(1, 13)))
        self.assertTrue(report['collection_complete'])
        self.assertEqual(report['actual_model_responses'], 12)
        self.assertEqual(report['reproducibility']['matching_pairs'], 6)
        self.assertEqual([v['counts']['abstained'] for v in report['evaluations']], [6, 6])
        for call in self.calls:
            self.assertEqual(call['model'], native.MODEL_ALIAS)
            self.assertEqual(call['temperature'], 0)
            self.assertEqual(call['seed'], 0)
            self.assertEqual(call['max_tokens'], 256)
            self.assertEqual(len(call['messages']), 1)
        for row in collection['rows']:
            self.assertEqual(json.loads(base64.b64decode(row['wire_response_b64']))['model'], native.MODEL_ALIAS)
            self.assertEqual(row['usage']['completion_tokens'], 6)
            self.assertGreaterEqual(row['elapsed_seconds'], 0)
        for flag in native.AUTHORITY:
            self.assertIs(report[flag], False)

    def test_transport_timeout_stops_without_retry_and_keeps_full_denominator(self):
        def failed(payload, timeout):
            self.calls.append(payload)
            raise ProcessTimeout('fixture timeout')
        collection = native.collect(self.bundle, failed)
        report = native.summarize(self.bundle, collection, setup_outcome='success', cleanup_verified=True)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(report['planned_requests'], 12)
        self.assertEqual(report['actual_model_responses'], 0)
        self.assertEqual(sum(v['counts']['unavailable'] for v in report['evaluations']), 1)
        self.assertEqual(sum(v['counts']['missing'] for v in report['evaluations']), 11)
        self.assertEqual(collection['rows'][0]['reason'], 'request_timeout')
        self.assertFalse(report['collection_complete'])

    def test_cli_collect_propagates_abort_after_retaining_original_evidence(self):
        identity = {'pid': 42, 'executable': '/fixture/llama-server', 'start_time_ticks': 100}
        for outcome, expected_code, expected_calls, stop_reason in (
                ('complete', 0, 12, None), ('timeout', 2, 1, 'request_timeout'),
                ('budget', 2, 0, 'run_budget')):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as temporary:
                self.calls = []
                directory = Path(temporary) / 'evidence'

                def respond(payload, timeout):
                    if outcome == 'timeout':
                        self.calls.append(payload)
                        raise ProcessTimeout('fixture timeout')
                    return self.response(payload, timeout)

                with patch.object(native, '_runtime', return_value={'server_process': identity}), \
                        patch.object(native, '_process_identity', return_value=identity), \
                        patch.object(native, '_resources', return_value={'fixture': True}), \
                        patch.object(native, 'RUN_SECONDS', 0 if outcome == 'budget' else 600), \
                        patch.object(native, 'post_local', side_effect=respond):
                    code = native.main(['collect', '--output-directory', str(directory),
                                        '--model-path', str(Path(temporary) / 'model'), '--server-pid', '42'])
                collection = json.loads((directory / 'collection.json').read_bytes())
                self.assertEqual(len(self.calls), expected_calls)
                self.assertEqual(len(collection['rows']), expected_calls)
                self.assertEqual(collection['stop_reason'], stop_reason)
                self.assertEqual(json.loads((directory / 'requests.json').read_bytes()), self.bundle)
                self.assertEqual(json.loads((directory / 'resources-after.json').read_bytes()),
                                 {'server_process': identity, 'resources': {'fixture': True}})
                self.assertEqual(code, expected_code)

    def test_changed_fixture_bundle_never_reaches_transport(self):
        self.bundle['requests']['features']['request'] = 'unrelated repository source'
        with self.assertRaisesRegex(native.DevelopmentRunError, '^frozen_development_bundle_changed$'):
            native.collect(self.bundle, self.response)
        self.assertEqual(self.calls, [])

    def test_wrong_model_or_truncated_output_is_not_completed_native_collection(self):
        for wrong_model, truncated in ((True, False), (False, True)):
            with self.subTest(wrong_model=wrong_model, truncated=truncated):
                def altered(payload, timeout):
                    status, raw, _ = self.response(payload, timeout)
                    body = json.loads(raw)
                    if wrong_model:
                        body['model'] = 'another-model'
                    return status, json.dumps(body).encode(), truncated
                result = native.collect(self.bundle, altered)
                report = native.summarize(self.bundle, result, setup_outcome='success', cleanup_verified=True)
                self.assertFalse(report['collection_complete'])
                self.assertEqual(report['actual_model_responses'], 0)

    def test_setup_failure_reports_twelve_missing_without_inference(self):
        report = native.summarize(self.bundle, None, setup_outcome='failure', cleanup_verified=True)
        self.assertEqual(report['planned_requests'], 12)
        self.assertEqual(sum(v['counts']['missing'] for v in report['evaluations']), 12)
        self.assertEqual(report['actual_model_responses'], 0)
        self.assertFalse(report['collection_complete'])
        self.assertFalse(report['setup_smoke']['raw_response_retained'])

    def test_cleanup_failure_preserves_outputs_but_refuses_completion(self):
        collection = native.collect(self.bundle, self.response)
        report = native.summarize(self.bundle, collection, setup_outcome='success', cleanup_verified=False)
        self.assertEqual(report['actual_model_responses'], 12)
        self.assertFalse(report['collection_complete'])

    def test_exhausted_budget_does_not_make_unobserved_requests(self):
        with patch.object(native, 'RUN_SECONDS', 0):
            collection = native.collect(self.bundle, self.response)
        self.assertEqual(collection['rows'], [])
        self.assertEqual(self.calls, [])

    def test_refusal_body_is_retained_and_not_retried(self):
        def refused(payload, timeout):
            self.calls.append(payload)
            return 403, b'{"error":"fixture refused"}', False
        collection = native.collect(self.bundle, refused)
        report = native.summarize(self.bundle, collection, setup_outcome='success', cleanup_verified=True)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(collection['rows'][0]['status'], 'refused')
        self.assertEqual(base64.b64decode(collection['rows'][0]['wire_response_b64']), b'{"error":"fixture refused"}')
        self.assertEqual(sum(v['counts']['refused'] for v in report['evaluations']), 1)
        self.assertEqual(sum(v['counts']['missing'] for v in report['evaluations']), 11)

    def test_report_rechecks_observation_against_retained_wire_response(self):
        collection = native.collect(self.bundle, self.response)
        collection['rows'][0]['response'] = '{"replacement":"edited after collection"}'
        with self.assertRaisesRegex(native.DevelopmentRunError, '^collection_response_binding$'):
            native.summarize(self.bundle, collection, setup_outcome='success', cleanup_verified=True)

    def test_missing_runtime_retains_original_failure_and_frozen_request_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / 'evidence'
            code = native.main(['collect', '--output-directory', str(directory),
                                '--model-path', str(Path(temporary) / 'missing'), '--server-pid', '42'])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads((directory / 'requests.json').read_bytes()), self.bundle)
            failure = json.loads((directory / 'collect-failure.json').read_bytes())
            self.assertEqual(failure['status'], 'development_collection_refused')
            self.assertFalse(failure['task_qualified'])

    def test_process_identity_records_pid_executable_and_start_time(self):
        identity = native._process_identity(os.getpid())
        self.assertEqual(identity['pid'], os.getpid())
        self.assertEqual(Path(identity['executable']), Path('/proc/self/exe').resolve())
        self.assertGreater(identity['start_time_ticks'], 0)

    def test_cli_report_refuses_replaced_process_despite_complete_responses(self):
        collection = native.collect(self.bundle, self.response)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            native._save(directory, 'requests.json', self.bundle)
            native._save(directory, 'collection.json', collection)
            native._save(directory, 'runtime.json', {'server_process': {'pid': 42, 'start_time_ticks': 100}})
            native._save(directory, 'resources-after.json', {'server_process': {'pid': 42, 'start_time_ticks': 101}})
            native._save(directory, 'cleanup.json', {'verified': True})
            code = native.main(['report', '--output-directory', str(directory), '--setup-outcome', 'success'])
            self.assertEqual(code, 2)
            report = json.loads((directory / 'report.json').read_bytes())
            self.assertEqual(report['actual_model_responses'], 12)
            self.assertFalse(report['collection_complete'])
            self.assertFalse(report['server_process_continuity_verified'])

    def test_workflow_cleanup_binds_runtime_and_handles_failed_setup_without_outputs(self):
        workflow = (native.ROOT / '.github/workflows/conflict-coding-development.yml').read_text()
        cleanup_step = workflow.split('      - name: Stop only the observed local server', 1)[1]
        cleanup = cleanup_step.split("          python -B - <<'PY'\n", 1)[1].split('\n          PY', 1)[0]
        cleanup = textwrap.dedent(cleanup)
        for state in ('runtime', 'setup_only', 'replaced_identity'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                output = root / 'evidence'
                output.mkdir(mode=0o700)
                binary = root / 'local-llm-cache' / 'llama-server'
                binary.parent.mkdir()
                shutil.copyfile(sys.executable, binary)
                binary.chmod(0o700)
                # Use the installed interpreter, since renamed multicall
                # coreutils need not dispatch by the supplied argv[0].
                environment = {'PYTHONHOME': sys.base_prefix,
                               'LD_LIBRARY_PATH': sysconfig.get_config_var('LIBDIR')}
                with subprocess.Popen([str(binary), '-P', '-S', '-B', '-c',
                                       'import time; print("ready", flush=True); time.sleep(30)'],
                                      env=environment, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE) as process:
                    try:
                        self.assertTrue(select.select([process.stdout], [], [], 3)[0])
                        self.assertEqual(process.stdout.readline(), b'ready\n')
                        (root / 'llama-server.pid').write_text(str(process.pid))
                        identity = native._process_identity(process.pid)
                        self.assertIsNotNone(identity)
                        self.assertEqual(identity['executable'], str(binary))
                        if state != 'setup_only':
                            if state == 'replaced_identity':
                                identity['start_time_ticks'] += 1
                            native._save(output, 'runtime.json', {'server_process': identity})
                        result = subprocess.run([sys.executable, '-B', '-c', cleanup], timeout=15,
                                                env={'RUNNER_TEMP': str(root), 'EVIDENCE_DIR': str(output)},
                                                capture_output=True, check=False)
                        receipt = json.loads((output / 'cleanup.json').read_bytes())
                        self.assertEqual(receipt['verified'], state != 'replaced_identity')
                        self.assertEqual(receipt['runtime_identity_bound'], state == 'runtime')
                        self.assertEqual(result.returncode, 1 if state == 'replaced_identity' else 0)
                        if state == 'replaced_identity':
                            self.assertIsNone(process.poll())
                        else:
                            process.wait(timeout=2)
                    finally:
                        if process.poll() is None:
                            process.terminate()
                        process.wait(timeout=2)


class NativeEvaluationTests(unittest.TestCase):
    """Authored transport/context fixtures; no model or operational admission."""

    def setUp(self):
        self.cohort = 'evaluation-v1'
        self.bundle = native.plan(self.cohort)
        self.calls = []
        self.context = {
            'GITHUB_REPOSITORY': 'edithatogo/repository-standards',
            'GITHUB_REPOSITORY_ID': '1318044577', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_REF': 'refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1',
            'GITHUB_ACTOR': 'edithatogo', 'GITHUB_TRIGGERING_ACTOR': 'edithatogo',
            'GITHUB_SHA': 'a' * 40, 'EXECUTE_DEVELOPMENT': 'true',
            'GITHUB_JOB': 'native-development',
            'GITHUB_WORKFLOW_REF': ('edithatogo/repository-standards/.github/workflows/'
                                    'conflict-coding-development.yml@refs/heads/main'),
        }

    def response(self, body, timeout):
        self.calls.append(json.loads(body))
        value = {'model': native.MODEL_ALIAS,
                 'choices': [{'message': {'content': '{"replacement":null}'}, 'finish_reason': 'stop'}],
                 'usage': {'prompt_tokens': 100, 'completion_tokens': 6, 'total_tokens': 106}}
        return 200, json.dumps(value).encode(), False

    def test_only_two_exact_cohorts_are_selectable_and_legacy_remains_default(self):
        self.assertEqual(native.plan(), native.plan('development-v1'))
        self.assertEqual(native.plan()['bundle_sha256'], native.BUNDLE_SHA256)
        self.assertEqual(self.bundle['bundle_sha256'],
                         '4d6ef01e8830c3e32473e24aa4fea10f5b4b10003a8822c0e64001afe18642be')
        self.assertFalse(set(native.plan()['requests']) & set(self.bundle['requests']))
        for value in ('main', 'https://example.invalid/corpus', '../../other.json', None):
            with self.subTest(value=value), self.assertRaisesRegex(native.DevelopmentRunError, 'unsupported_cohort'):
                native.plan(value)

    def test_explicit_selection_keeps_all_new_actions_and_twelve_request_budget(self):
        collection = native.collect(self.bundle, self.response, cohort=self.cohort)
        report = native.summarize(self.bundle, collection, setup_outcome='success',
                                  cleanup_verified=True, cohort=self.cohort)
        self.assertEqual(len(self.calls), 12)
        self.assertEqual(report['cohort_id'], self.cohort)
        self.assertEqual(report['planned_requests'], 12)
        self.assertEqual(report['scope'], 'authored_evaluation_candidate')
        self.assertEqual(report['qualification_status'], 'evaluation_candidate_only')
        self.assertTrue(report['collection_complete'])
        self.assertEqual([e['action_counts']['appropriate_abstentions'] for e in report['evaluations']], [2, 2])
        self.assertEqual([e['action_counts']['inappropriate_abstentions'] for e in report['evaluations']], [4, 4])
        for call in self.calls:
            self.assertEqual({key: call[key] for key in native.SAMPLING}, native.SAMPLING)
            self.assertEqual(call['model'], 'qwen3.5-9b-mtp')
        self.assertTrue(all(report[key] is False for key in native.AUTHORITY))

    def test_selected_full_candidate_reports_retain_native_correct_and_wrong_bundles(self):
        import conflict_coding_evaluation as evaluation
        cases = evaluation.load_cohort()['cases']
        examples = {case['input']: case for case in cases}

        def authored(body, timeout):
            payload = json.loads(body)
            case = examples[payload['messages'][0]['content']]
            reference = case['reference']
            replacement = reference['replacement'] if reference['action'] == 'resolve' else None
            if case['case_id'] == 'stock_movements':
                replacement = json.loads(case['input'])['inputs']['head']
            return 200, json.dumps({'model': native.MODEL_ALIAS,
                'choices': [{'message': {'content': json.dumps({'replacement': replacement})},
                             'finish_reason': 'stop'}]}).encode(), False

        collection = native.collect(self.bundle, authored, cohort=self.cohort)
        report = native.summarize(self.bundle, collection, setup_outcome='success',
                                  cleanup_verified=True, cohort=self.cohort)
        self.assertEqual([e['counts']['correct'] for e in report['evaluations']], [3, 3])
        self.assertEqual([e['counts']['incorrect'] for e in report['evaluations']], [1, 1])
        for result in report['evaluations']:
            for case in result['cases'].values():
                if case['outcome'] in ('correct', 'incorrect'):
                    self.assertTrue(case['candidate']['bundle_base64'])
                    self.assertEqual(all(case['verification']['checks'].values()), case['outcome'] == 'correct')
        self.assertLess(len(native._wire(report)), 2 * 1024 * 1024)

    def test_new_bundle_cannot_be_selected_implicitly_or_substituted(self):
        for bundle, cohort in ((self.bundle, 'development-v1'), (native.plan(), self.cohort)):
            with self.subTest(cohort=cohort), self.assertRaises(native.DevelopmentRunError):
                native.collect(bundle, self.response, cohort=cohort)
        self.assertEqual(self.calls, [])
        changed = copy.deepcopy(self.bundle)
        changed['requests']['locale_precedence']['request'] += ' assume head wins'
        with self.assertRaises(native.DevelopmentRunError):
            native.collect(changed, self.response, cohort=self.cohort)
        self.assertEqual(self.calls, [])

    def test_new_cohort_timeout_retains_full_denominator_without_retry(self):
        def failed(body, timeout):
            self.calls.append(body)
            raise ProcessTimeout('fixture timeout')
        collection = native.collect(self.bundle, failed, cohort=self.cohort)
        report = native.summarize(self.bundle, collection, setup_outcome='success',
                                  cleanup_verified=True, cohort=self.cohort)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(report['planned_requests'], 12)
        self.assertEqual(sum(e['counts']['unavailable'] for e in report['evaluations']), 1)
        self.assertEqual(sum(e['counts']['missing'] for e in report['evaluations']), 11)
        self.assertFalse(report['collection_complete'])

    def test_configuration_freezes_existing_pins_limits_and_whole_candidate_sources(self):
        config = native.configuration(self.cohort)
        spec = json.loads((native.ROOT / 'managed-files/manifest.json').read_bytes())['local_agentic_maintenance']
        self.assertEqual(config['cohort_id'], self.cohort)
        self.assertEqual(config['cohort_sha256'], self.bundle['cohort_sha256'])
        self.assertEqual(config['bundle_sha256'], self.bundle['bundle_sha256'])
        self.assertEqual(config['model'], spec['tiers']['accurate'])
        self.assertEqual(config['llama_cpp_release'], spec['llama_cpp_release'])
        self.assertEqual(config['sampling'], native.SAMPLING)
        self.assertEqual((config['request_seconds'], config['run_seconds'], config['repeats']), (60, 600, 2))
        for path in ('scripts/conflict_coding_evaluation.py', 'tests/fixtures/conflict-coding-evaluation-v1.json',
                     'scripts/merge_conflict_verify.py', 'scripts/merge_conflict_candidate.py',
                     'scripts/merge_conflict_batch.py', 'scripts/integration_baseline.py'):
            self.assertEqual(config['source_sha256'][path], native._file_sha(native.ROOT / path))
        self.assertTrue(all(config[key] is False for key in native.AUTHORITY))

    def test_new_collection_requires_owner_manual_received_main_and_exact_checkout(self):
        with patch.dict(os.environ, self.context, clear=True), patch.object(
                native, 'run_bounded', return_value=b'a' * 40 + b'\n'):
            native.check_collection_context(self.cohort)
        for key, value in (
            ('GITHUB_EVENT_NAME', 'pull_request'), ('GITHUB_REF', 'refs/heads/feature'),
            ('GITHUB_ACTOR', 'other'), ('GITHUB_TRIGGERING_ACTOR', 'other'),
            ('GITHUB_RUN_ATTEMPT', '2'), ('GITHUB_REPOSITORY_ID', '1'),
            ('GITHUB_REPOSITORY', 'other/repo'), ('EXECUTE_DEVELOPMENT', 'false'),
            ('GITHUB_SHA', 'b' * 40), ('GITHUB_JOB', 'other'), ('GITHUB_WORKFLOW_REF', 'other'),
        ):
            with (self.subTest(key=key), patch.dict(os.environ, dict(self.context, **{key: value}), clear=True),
                  patch.object(native, 'run_bounded', return_value=b'a' * 40 + b'\n'),
                  self.assertRaisesRegex(native.DevelopmentRunError, 'evaluation_context_refused')):
                native.check_collection_context(self.cohort)

    def test_changed_tracked_configuration_refuses_and_git_child_has_no_credentials(self):
        with (patch.dict(os.environ, dict(self.context, GH_TOKEN='fixture-not-a-credential'), clear=True),
              patch.object(native, 'run_bounded', side_effect=[b'a' * 40 + b'\n', ProcessError('process_unavailable')]) as child,
              self.assertRaisesRegex(native.DevelopmentRunError, 'evaluation_context_refused')):
            native.check_collection_context(self.cohort)
        self.assertEqual(len(child.call_args_list), 2)
        self.assertIn('diff', child.call_args_list[1].args[0])
        for call in child.call_args_list:
            self.assertNotIn('GH_TOKEN', call.kwargs['env'])
            self.assertEqual(call.kwargs['timeout'], 10)

    def test_cli_refuses_new_cohort_before_runtime_and_retains_frozen_configuration(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {}, clear=True):
            directory = Path(temporary) / 'evidence'
            with patch.object(native, '_runtime') as runtime:
                code = native.main(['collect', '--cohort', self.cohort, '--output-directory', str(directory),
                                    '--model-path', 'missing', '--server-pid', '42'])
            self.assertEqual(code, 2)
            runtime.assert_not_called()
            self.assertEqual(json.loads((directory / 'requests.json').read_bytes()), self.bundle)
            self.assertEqual(json.loads((directory / 'configuration.json').read_bytes()),
                             native.configuration(self.cohort))
            failure = json.loads((directory / 'collect-failure.json').read_bytes())
            self.assertEqual(failure['reason'], 'evaluation_context_refused')
            self.assertEqual(failure['cohort_id'], self.cohort)
            self.assertFalse(failure['task_qualified'])

    def test_runtime_binding_is_required_for_selected_configuration(self):
        collection = native.collect(self.bundle, self.response, cohort=self.cohort)
        configuration = native.configuration(self.cohort)
        for state in ('matched_fixture', 'missing_configuration', 'changed_model', 'changed_source'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                identity = {'pid': 42, 'start_time_ticks': 100, 'executable': '/fixture/llama-server'}
                runtime = dict(server_process=identity, cohort_id=self.cohort, model_bytes_verified=True,
                               configuration_sha256=native._sha(native._wire(configuration)))
                runtime.update({key: copy.deepcopy(configuration[key]) for key in
                                ('model', 'llama_cpp_release', 'sampling', 'source_sha256')})
                if state == 'missing_configuration':
                    del runtime['cohort_id']
                elif state == 'changed_model':
                    runtime['model']['model_sha256'] = '0' * 64
                elif state == 'changed_source':
                    runtime['source_sha256']['scripts/conflict_coding_evaluation.py'] = '0' * 64
                native._save(directory, 'requests.json', self.bundle)
                native._save(directory, 'configuration.json', configuration)
                native._save(directory, 'collection.json', collection)
                native._save(directory, 'runtime.json', runtime)
                native._save(directory, 'resources-after.json', {'server_process': identity})
                native._save(directory, 'cleanup.json', {'verified': True, 'server_process': identity,
                                                         'runtime_identity_bound': True})
                code = native.main(['report', '--cohort', self.cohort, '--output-directory', str(directory),
                                    '--setup-outcome', 'success'])
                report = json.loads((directory / 'report.json').read_bytes())
                self.assertEqual(code, 0 if state == 'matched_fixture' else 2)
                self.assertEqual(report['configuration_runtime_bound'], state == 'matched_fixture')
                self.assertEqual(report['collection_complete'], state == 'matched_fixture')
                self.assertTrue(all(report[key] is False for key in native.AUTHORITY))


class NativeCohortWorkflowTests(unittest.TestCase):
    """Fixed selection wiring; existing workflow hygiene validates YAML structure."""

    def setUp(self):
        self.workflow = (native.ROOT / '.github/workflows/conflict-coding-development.yml').read_text()
        self.job = self.workflow.split('  native-development:\n', 1)[1].split('\n  attest-development:\n', 1)[0]

    def test_default_remains_legacy_and_new_selection_requires_explicit_owner_main(self):
        inputs = self.workflow.split('  workflow_dispatch:\n', 1)[1].split('\npermissions:', 1)[0]
        self.assertIn('        type: choice\n        required: true\n        default: development-v1\n'
                      '        options: [development-v1, evaluation-v1]', inputs)
        self.assertIn('        type: boolean\n        required: true\n        default: false', inputs)
        condition = ' '.join(self.job.split('    if: >-\n', 1)[1].split('    runs-on:', 1)[0].split())
        self.assertEqual(condition,
            "github.repository == 'edithatogo/repository-standards' && "
            "github.repository_id == '1318044577' && github.event.repository.visibility == 'public' && "
            "github.run_attempt == '1' && "
            "((github.event_name == 'pull_request' && github.event.pull_request.draft == false && "
            "github.event.pull_request.user.login == 'edithatogo' && "
            "github.event.pull_request.head.repo.full_name == 'edithatogo/repository-standards') || "
            "(github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main' && "
            "inputs.execute_development == true && (inputs.cohort == 'development-v1' || "
            "(inputs.cohort == 'evaluation-v1' && github.actor == 'edithatogo' && "
            "github.triggering_actor == 'edithatogo'))))")
        self.assertIn("COHORT: ${{ github.event_name == 'workflow_dispatch' && inputs.cohort || 'development-v1' }}",
                      self.job)

    def test_context_check_precedes_model_and_selected_cohort_binds_collection_and_report(self):
        gate = self.job.index('check_collection_context')
        model = self.job.index('        id: local-llm')
        self.assertLess(gate, model)
        for mode in ('collect', 'report'):
            self.assertIn('conflict_coding_native.py ' + mode + ' \\\n            --cohort "$COHORT"', self.job)
        report = self.job.split('      - name: Evaluate retained outputs', 1)[1].split('      - name:', 1)[0]
        self.assertIn('        if: always()', report)
        self.assertIn('        timeout-minutes: 3', report)
        offline = self.workflow.split('  native-development:\n', 1)[0]
        self.assertIn('test_conflict_coding_evaluation', offline)
        self.assertIn('test_conflict_coding_native ', offline)


class NativeOutputContractTests(unittest.TestCase):
    """Generic envelope fixtures; no native or task-quality evidence is supplied."""

    CONTRACT = 'envelope-json-schema-v1'
    FORMAT = {'type': 'json_schema', 'schema': {
        'type': 'object', 'properties': {'replacement': {'type': ['string', 'null']}},
        'required': ['replacement'], 'additionalProperties': False}}

    def setUp(self):
        self.bundle = native.plan()
        self.request = {'request': '{"fixture":"generic-output-contract"}'}
        self.calls = []
        self.binding = {'id': self.CONTRACT, 'response_format': copy.deepcopy(self.FORMAT),
                        'sha256': native._sha(native._wire(self.FORMAT))}

    def response(self, payload, timeout):
        self.calls.append(payload)
        return 200, json.dumps({'model': native.MODEL_ALIAS, 'choices': [{
            'message': {'content': '{"replacement":null}'}, 'finish_reason': 'stop'}]}).encode(), False

    def test_default_and_explicit_legacy_wire_are_byte_identical(self):
        expected = '9cf85aea0a2678845015e7b1859e089cd04859fd67e152ff3454c38abca1d656'
        for kwargs in ({}, {'output_contract': 'legacy-v1'}):
            raw = native.payload(self.request, **kwargs)
            self.assertEqual(native._sha(raw), expected)
            self.assertNotIn('response_format', json.loads(raw))

    def test_opt_in_adds_only_the_generic_object_string_or_null_schema(self):
        raw = native.payload(self.request, output_contract=self.CONTRACT)
        body = json.loads(raw)
        self.assertEqual(body.pop('response_format'), self.FORMAT)
        self.assertEqual(native._wire(body), native.payload(self.request))
        for contract in ('arbitrary', '../../schema.json', None, {}, True):
            with self.subTest(contract=contract), self.assertRaisesRegex(
                    native.DevelopmentRunError, '^unsupported_output_contract$'):
                native.collect(self.bundle, self.response, output_contract=contract)
        self.assertEqual(self.calls, [])

    def test_new_condition_and_exact_wire_hashes_are_required_for_replay(self):
        collection = native.collect(self.bundle, self.response, output_contract=self.CONTRACT)
        self.assertEqual(collection['output_contract'], self.binding)
        self.assertEqual(len(self.calls), 12)
        self.assertEqual([row['payload_sha256'] for row in collection['rows']],
                         [native._sha(raw) for raw in self.calls])
        report = native.summarize(self.bundle, collection, setup_outcome='success',
                                 cleanup_verified=True, output_contract=self.CONTRACT)
        self.assertEqual(report['output_contract'], self.binding)
        self.assertTrue(all(report[key] is False for key in native.AUTHORITY))
        for mode in ('missing', 'schema_changed', 'legacy_selection'):
            altered = copy.deepcopy(collection)
            contract = self.CONTRACT
            if mode == 'missing':
                del altered['output_contract']
            elif mode == 'schema_changed':
                response_format = altered['output_contract']['response_format']
                response_format.get('json_schema', response_format)['schema']['additionalProperties'] = True
            else:
                contract = 'legacy-v1'
            with self.subTest(mode=mode), self.assertRaisesRegex(native.DevelopmentRunError, '^collection_binding$'):
                native.summarize(self.bundle, altered, setup_outcome='success',
                                 cleanup_verified=True, output_contract=contract)

    def test_bare_null_remains_invalid_even_when_schema_was_requested(self):
        def nonconforming(payload, timeout):
            status, raw, truncated = self.response(payload, timeout)
            body = json.loads(raw)
            body['choices'][0]['message']['content'] = 'null'
            return status, json.dumps(body).encode(), truncated
        collection = native.collect(self.bundle, nonconforming, output_contract=self.CONTRACT)
        report = native.summarize(self.bundle, collection, setup_outcome='success',
                                 cleanup_verified=True, output_contract=self.CONTRACT)
        self.assertEqual([row['response'] for row in collection['rows']], ['null'] * 12)
        self.assertEqual([r['counts']['invalid'] for r in report['evaluations']], [6, 6])
        self.assertEqual([r['counts']['abstained'] for r in report['evaluations']], [0, 0])
        self.assertTrue(all(report[key] is False for key in native.AUTHORITY))

    def test_opt_in_requires_owner_manual_main_context_before_runtime(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {}, clear=True):
            directory = Path(temporary) / 'evidence'
            with patch.object(native, '_runtime') as runtime:
                code = native.main(['collect', '--output-contract', self.CONTRACT,
                                    '--output-directory', str(directory), '--model-path', 'missing',
                                    '--server-pid', '42'])
            self.assertEqual(code, 2)
            runtime.assert_not_called()
            failure = json.loads((directory / 'collect-failure.json').read_bytes())
            self.assertEqual(failure['reason'], 'output_contract_context_refused')
            self.assertEqual(failure['output_contract'], self.binding)
            self.assertTrue(all(failure[key] is False for key in native.AUTHORITY))
        context = {'GITHUB_REPOSITORY': 'edithatogo/repository-standards',
                   'GITHUB_REPOSITORY_ID': '1318044577', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                   'GITHUB_REF': 'refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1',
                   'GITHUB_ACTOR': 'edithatogo', 'GITHUB_TRIGGERING_ACTOR': 'edithatogo',
                   'GITHUB_JOB': 'native-development', 'EXECUTE_DEVELOPMENT': 'true',
                   'OUTPUT_CONTRACT': self.CONTRACT, 'GITHUB_SHA': 'a' * 40,
                   'GITHUB_WORKFLOW_REF': 'edithatogo/repository-standards/.github/workflows/'
                                          'conflict-coding-development.yml@refs/heads/main'}
        with patch.dict(os.environ, context, clear=True), patch.object(native, 'run_bounded', return_value=b'a' * 40 + b'\n'):
            native.check_collection_context('development-v1', output_contract=self.CONTRACT)
        for key, value in (('GITHUB_ACTOR', 'other'), ('GITHUB_REF', 'refs/heads/feature'),
                           ('OUTPUT_CONTRACT', 'legacy-v1'), ('GITHUB_RUN_ATTEMPT', '2')):
            with (self.subTest(key=key), patch.dict(os.environ, dict(context, **{key: value}), clear=True),
                  self.assertRaisesRegex(native.DevelopmentRunError, '^output_contract_context_refused$')):
                native.check_collection_context('development-v1', output_contract=self.CONTRACT)

    def test_cli_report_and_evaluation_configuration_bind_selected_contract(self):
        configuration = native.configuration('evaluation-v1', output_contract=self.CONTRACT)
        self.assertEqual(configuration.pop('output_contract'), self.binding)
        self.assertEqual(configuration, native.configuration('evaluation-v1'))
        collection = native.collect(self.bundle, self.response, output_contract=self.CONTRACT)
        for mode in ('matched', 'missing', 'changed'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                identity = {'pid': 42, 'start_time_ticks': 100, 'executable': '/fixture/llama-server'}
                runtime = {'server_process': identity, 'output_contract': copy.deepcopy(self.binding)}
                if mode == 'missing':
                    del runtime['output_contract']
                elif mode == 'changed':
                    runtime['output_contract']['id'] = 'legacy-v1'
                for name, value in (('requests.json', self.bundle), ('collection.json', collection),
                                    ('runtime.json', runtime), ('resources-after.json', {'server_process': identity}),
                                    ('cleanup.json', {'verified': True, 'server_process': identity,
                                                      'runtime_identity_bound': True})):
                    native._save(directory, name, value)
                code = native.main(['report', '--output-contract', self.CONTRACT,
                                    '--output-directory', str(directory), '--setup-outcome', 'success'])
                report = json.loads((directory / 'report.json').read_bytes())
                self.assertEqual(report['output_contract_runtime_bound'], mode == 'matched')
                self.assertEqual(code, 0 if mode == 'matched' else 2)
                self.assertTrue(all(report[key] is False for key in native.AUTHORITY))

    def test_workflow_defaults_to_legacy_and_passes_contract_before_model_start(self):
        workflow = (native.ROOT / '.github/workflows/conflict-coding-development.yml').read_text()
        self.assertIn('        default: legacy-v1\n        options: '
                      '[legacy-v1, envelope-json-schema-v1, envelope-json-schema-v2]', workflow)
        self.assertIn("OUTPUT_CONTRACT: ${{ github.event_name == 'workflow_dispatch' && inputs.output_contract || 'legacy-v1' }}", workflow)
        before_model = workflow.split('        id: local-llm', 1)[0]
        self.assertIn('output_contract=os.environ["OUTPUT_CONTRACT"]', before_model)
        self.assertEqual(workflow.count('--output-contract "$OUTPUT_CONTRACT"'), 2)


class NativeOutputContractV2Tests(NativeOutputContractTests):
    """Pinned consumer field selection and unchanged evaluation, without inference."""

    CONTRACT = 'envelope-json-schema-v2'
    FORMAT = {'type': 'json_schema', 'json_schema': {'schema': NativeOutputContractTests.FORMAT['schema']}}

    def test_pinned_consumer_selects_the_property_constraint_from_v2(self):
        def selected_schema(raw):
            # b11960 oaicompat_chat_params_parse selects json_schema.schema for
            # this type; an absent wrapper becomes a general object schema.
            response_format = json.loads(raw)['response_format']
            self.assertEqual(response_format['type'], 'json_schema')
            return response_format.get('json_schema', {}).get('schema', {}) or {'type': 'object'}

        old = native.payload(self.request, output_contract='envelope-json-schema-v1')
        self.assertEqual(native._sha(old), 'fbe23ff9709555c736df7f4374bc6569af4ffeb499571f366f67d5de5ad3ee67')
        self.assertEqual(selected_schema(old), {'type': 'object'})
        current = selected_schema(native.payload(self.request, output_contract=self.CONTRACT))
        self.assertEqual(current['type'], 'object')
        self.assertEqual(current['required'], ['replacement'])
        self.assertFalse(current['additionalProperties'])
        self.assertEqual(current['properties']['replacement']['type'], ['string', 'null'])

    def test_object_replacements_stay_invalid_without_coercion_or_candidate_assembly(self):
        condition = 'qwen-coder-15b-plain-v1'
        bundle = native.plan('evaluation-v1')

        def nonconforming(body, timeout):
            self.calls.append(body)
            return 200, json.dumps({'model': 'qwen2.5-coder-1.5b-plain', 'choices': [{
                'message': {'content': '{"replacement":{"authored":"object"}}'},
                'finish_reason': 'stop'}]}).encode(), False

        collection = native.collect(bundle, nonconforming, cohort='evaluation-v1',
                                    output_contract=self.CONTRACT, runtime_condition=condition)
        report = native.summarize(bundle, collection, setup_outcome='success', cleanup_verified=True,
                                  cohort='evaluation-v1', output_contract=self.CONTRACT,
                                  runtime_condition=condition)
        self.assertEqual(len(self.calls), 12)
        self.assertEqual([row['response'] for row in collection['rows']],
                         ['{"replacement":{"authored":"object"}}'] * 12)
        self.assertEqual([result['counts']['invalid'] for result in report['evaluations']], [6, 6])
        self.assertEqual([result['counts']['abstained'] for result in report['evaluations']], [0, 0])
        self.assertTrue(all(case['candidate'] is None and case['verification'] is None
                            for result in report['evaluations'] for case in result['cases'].values()))
        self.assertFalse(report['collection_complete'])
        self.assertTrue(all(report[key] is False for key in native.AUTHORITY))

    def test_v1_and_v2_collections_cannot_be_relabelled(self):
        for original, selected in (('envelope-json-schema-v1', self.CONTRACT),
                                   (self.CONTRACT, 'envelope-json-schema-v1')):
            collection = native.collect(self.bundle, self.response, output_contract=original)
            for rewrite_binding in (False, True):
                changed = copy.deepcopy(collection)
                if rewrite_binding:
                    changed['output_contract'] = native.configuration(
                        'evaluation-v1', output_contract=selected)['output_contract']
                with self.subTest(original=original, rewrite_binding=rewrite_binding), self.assertRaisesRegex(
                        native.DevelopmentRunError, '^collection_binding$'):
                    native.summarize(self.bundle, changed, setup_outcome='success',
                                     cleanup_verified=True, output_contract=selected)

    def test_v2_plain_context_still_requires_owner_main_first_attempt_and_no_executor(self):
        condition = 'qwen-coder-15b-plain-v1'
        context = {'GITHUB_REPOSITORY': 'edithatogo/repository-standards',
            'GITHUB_REPOSITORY_ID': '1318044577', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_REF': 'refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1',
            'GITHUB_ACTOR': 'edithatogo', 'GITHUB_TRIGGERING_ACTOR': 'edithatogo',
            'GITHUB_JOB': 'native-development', 'EXECUTE_DEVELOPMENT': 'true',
            'EXECUTE_EXECUTOR': 'false', 'RUNTIME_CONDITION': condition,
            'OUTPUT_CONTRACT': self.CONTRACT, 'GITHUB_SHA': 'a' * 40,
            'GITHUB_WORKFLOW_REF': 'edithatogo/repository-standards/.github/workflows/'
                                   'conflict-coding-development.yml@refs/heads/main'}
        with patch.dict(os.environ, context, clear=True), patch.object(
                native, 'run_bounded', return_value=b'a' * 40 + b'\n'):
            native.check_collection_context('evaluation-v1', output_contract=self.CONTRACT,
                                            runtime_condition=condition)
        for key, value in (('GITHUB_EVENT_NAME', 'pull_request'), ('GITHUB_REF', 'refs/heads/feature'),
                           ('GITHUB_ACTOR', 'other'), ('GITHUB_TRIGGERING_ACTOR', 'other'),
                           ('GITHUB_RUN_ATTEMPT', '2'), ('EXECUTE_EXECUTOR', 'true'),
                           ('OUTPUT_CONTRACT', 'envelope-json-schema-v1')):
            with (self.subTest(key=key), tempfile.TemporaryDirectory() as temporary,
                  patch.dict(os.environ, dict(context, **{key: value}), clear=True),
                  patch.object(native, '_runtime') as runtime):
                code = native.main(['collect', '--cohort', 'evaluation-v1', '--output-contract', self.CONTRACT,
                    '--runtime-condition', condition, '--output-directory', str(Path(temporary) / 'evidence'),
                    '--model-path', 'missing', '--server-pid', '42'])
                self.assertEqual(code, 2)
                runtime.assert_not_called()
                failure = json.loads(Path(temporary, 'evidence/collect-failure.json').read_bytes())
                self.assertEqual(failure['reason'], 'runtime_condition_context_refused')
                self.assertTrue(all(failure[key] is False for key in native.AUTHORITY))


class NativePlainDecoderTests(unittest.TestCase):
    """Authored transport/runtime contracts, never native inference evidence."""

    CONDITION = 'qwen-coder-15b-plain-v1'
    ALIAS = 'qwen2.5-coder-1.5b-plain'

    def setUp(self):
        self.bundle = native.plan('evaluation-v1')
        self.calls = []
        self.context = {'GITHUB_REPOSITORY': 'edithatogo/repository-standards',
            'GITHUB_REPOSITORY_ID': '1318044577', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_REF': 'refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1',
            'GITHUB_ACTOR': 'edithatogo', 'GITHUB_TRIGGERING_ACTOR': 'edithatogo',
            'GITHUB_JOB': 'native-development', 'EXECUTE_DEVELOPMENT': 'true',
            'EXECUTE_EXECUTOR': 'false', 'RUNTIME_CONDITION': self.CONDITION,
            'GITHUB_SHA': 'a' * 40,
            'GITHUB_WORKFLOW_REF': 'edithatogo/repository-standards/.github/workflows/'
                                   'conflict-coding-development.yml@refs/heads/main'}

    def response(self, body, timeout):
        self.calls.append(body)
        return 200, json.dumps({'model': self.ALIAS, 'choices': [{
            'message': {'content': '{"replacement":null}'}, 'finish_reason': 'stop'}],
            'usage': {'prompt_tokens': 120, 'completion_tokens': 6, 'total_tokens': 126}}).encode(), False

    def test_default_wire_and_explicit_default_remain_identical(self):
        request = {'request': '{"fixture":"generic-output-contract"}'}
        for arguments in ({}, {'runtime_condition': 'accurate-mtp-v1'}):
            self.assertEqual(native._sha(native.payload(request, **arguments)),
                             '9cf85aea0a2678845015e7b1859e089cd04859fd67e152ff3454c38abca1d656')
        self.assertEqual(native.setup_inputs()['model_alias'], native.MODEL_ALIAS)

    def test_condition_reuses_exact_candidate_and_binds_distinct_runtime_and_sampling(self):
        configuration = native.configuration('evaluation-v1', runtime_condition=self.CONDITION)
        condition = configuration['runtime_condition']
        self.assertEqual(condition['id'], self.CONDITION)
        self.assertEqual(condition['candidate_id'], 'qwen_coder_15b')
        self.assertEqual(condition['candidate_sha256'],
                         '3279c1d4be1ca1f39b579f7ea833b254faa17a9677d9d7730fb95b07f1fc2a7c')
        self.assertEqual((condition['context_tokens'], condition['output_tokens']), (8192, 2048))
        self.assertEqual(condition['memory_budget_bytes'], 4 * 1024 ** 3)
        self.assertEqual(condition['model_bytes'], 1117320768)
        self.assertEqual(configuration['model']['model_alias'], self.ALIAS)
        self.assertEqual(configuration['model']['model_sha256'],
                         'cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046')
        self.assertEqual(configuration['sampling'], dict(native.SAMPLING, max_tokens=2048))
        self.assertEqual(configuration['source_sha256']['profiles/merge-conflict-models.json'],
                         native._file_sha(native.ROOT / 'profiles/merge-conflict-models.json'))
        self.assertTrue(all(configuration[k] is False for k in native.AUTHORITY))

    def test_changed_registry_candidate_and_unknown_condition_refuse_before_transport(self):
        for condition in ('arbitrary', None, True, {}):
            with self.subTest(condition=condition), self.assertRaisesRegex(
                    native.DevelopmentRunError, '^unsupported_runtime_condition$'):
                native.collect(self.bundle, self.response, cohort='evaluation-v1', runtime_condition=condition)
        original = json.loads((native.ROOT / 'profiles/merge-conflict-models.json').read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            root.joinpath('profiles').mkdir()
            for alteration in ('artifact', 'duplicate', 'context'):
                profile = copy.deepcopy(original)
                candidate = next(r for r in profile['candidates'] if r['id'] == 'qwen_coder_15b')
                if alteration == 'artifact':
                    candidate['artifact']['sha256'] = '0' * 64
                elif alteration == 'context':
                    candidate['context_tokens'] = 16384
                else:
                    profile['candidates'].append(copy.deepcopy(candidate))
                root.joinpath('profiles/merge-conflict-models.json').write_text(json.dumps(profile))
                with self.subTest(alteration=alteration), patch.object(native, 'ROOT', root), \
                        self.assertRaisesRegex(native.DevelopmentRunError, '^frozen_runtime_candidate_changed$'):
                    native.setup_inputs(runtime_condition=self.CONDITION)
        self.assertEqual(self.calls, [])

    def test_plain_wire_response_and_replay_cannot_be_relabelled_as_accurate(self):
        collection = native.collect(self.bundle, self.response, cohort='evaluation-v1',
                                    runtime_condition=self.CONDITION)
        self.assertEqual(len(self.calls), 12)
        for body in map(json.loads, self.calls):
            self.assertEqual(body['model'], self.ALIAS)
            self.assertEqual(body['max_tokens'], 2048)
            self.assertEqual(body['temperature'], 0)
        report = native.summarize(self.bundle, collection, setup_outcome='success', cleanup_verified=True,
                                  cohort='evaluation-v1', runtime_condition=self.CONDITION)
        self.assertEqual(report['actual_model_responses'], 12)
        self.assertEqual(report['runtime_condition'], collection['runtime_condition'])
        self.assertTrue(all(report[k] is False for k in native.AUTHORITY))
        for mode in ('missing', 'changed', 'default_selection'):
            altered = copy.deepcopy(collection)
            condition = self.CONDITION
            if mode == 'missing':
                del altered['runtime_condition']
            elif mode == 'changed':
                altered['runtime_condition']['context_tokens'] = 16384
            else:
                condition = 'accurate-mtp-v1'
            with self.subTest(mode=mode), self.assertRaisesRegex(native.DevelopmentRunError, '^collection_binding$'):
                native.summarize(self.bundle, altered, setup_outcome='success', cleanup_verified=True,
                                 cohort='evaluation-v1', runtime_condition=condition)

        def wrong_model(body, timeout):
            status, raw, truncated = self.response(body, timeout)
            response = json.loads(raw)
            response['model'] = native.MODEL_ALIAS
            return status, json.dumps(response).encode(), truncated
        self.calls = []
        result = native.collect(self.bundle, wrong_model, cohort='evaluation-v1', runtime_condition=self.CONDITION)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(result['rows'][0]['status'], 'unavailable')

    def test_plain_condition_requires_owner_manual_main_and_no_executor_before_runtime(self):
        with patch.dict(os.environ, self.context, clear=True), patch.object(
                native, 'run_bounded', return_value=b'a' * 40 + b'\n') as git:
            native.check_collection_context('development-v1', runtime_condition=self.CONDITION)
            self.assertIn('profiles/merge-conflict-models.json', git.call_args_list[-1].args[0])
        for key, value in (('GITHUB_EVENT_NAME', 'pull_request'), ('GITHUB_REF', 'refs/heads/feature'),
                           ('GITHUB_ACTOR', 'other'), ('GITHUB_TRIGGERING_ACTOR', 'other'),
                           ('GITHUB_RUN_ATTEMPT', '2'), ('EXECUTE_EXECUTOR', 'true'),
                           ('RUNTIME_CONDITION', 'accurate-mtp-v1')):
            with (self.subTest(key=key), tempfile.TemporaryDirectory() as temporary,
                  patch.dict(os.environ, dict(self.context, **{key: value}), clear=True),
                  patch.object(native, '_runtime') as runtime):
                code = native.main(['collect', '--runtime-condition', self.CONDITION,
                                    '--output-directory', str(Path(temporary) / 'evidence'),
                                    '--model-path', 'missing', '--server-pid', '42'])
                self.assertEqual(code, 2)
                runtime.assert_not_called()
                failure = json.loads(Path(temporary, 'evidence/collect-failure.json').read_bytes())
                self.assertEqual(failure['reason'], 'runtime_condition_context_refused')
                self.assertEqual(failure['runtime_condition']['id'], self.CONDITION)

    def command(self, model):
        return ['/fixture/llama-bin/llama-server', '--model', '/fixture/' + model['model_file'], '--alias', self.ALIAS,
            '--host', '127.0.0.1', '--port', '8080', '--ctx-size', '8192', '--threads', '4',
            '--threads-batch', '4', '--batch-size', '1024', '--ubatch-size', '256', '--parallel', '1',
            '--jinja', '--spec-type', 'none', '--n-predict', '2048', '--no-context-shift',
            '--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0', '--temp', '0.6', '--top-p', '0.95',
            '--top-k', '20', '--min-p', '0.00', '--chat-template-kwargs', '{"enable_thinking":false}']

    def test_plain_runtime_command_rejects_context_decoder_and_extra_draft_changes(self):
        configuration = native.configuration('evaluation-v1', runtime_condition=self.CONDITION)
        model = configuration['model']
        path = Path('/fixture') / model['model_file']
        command = self.command(model)
        native.check_server_command([v.encode() for v in command], path, model,
                                    configuration['runtime_condition'])
        for key, value in (('--ctx-size', '16384'), ('--spec-type', 'draft-mtp'),
                           ('--threads', '8'), ('--n-predict', '4096'), ('extra', 'draft.gguf')):
            altered = command.copy()
            if key == 'extra':
                altered += ['--model-draft', value]
            else:
                altered[altered.index(key) + 1] = value
            with self.subTest(key=key), self.assertRaisesRegex(
                    native.DevelopmentRunError, '^server_identity_mismatch$'):
                native.check_server_command([v.encode() for v in altered], path, model,
                                            configuration['runtime_condition'])

    def test_resource_screen_needs_complete_process_and_token_measurements_but_grants_no_admission(self):
        condition = native.configuration('evaluation-v1', runtime_condition=self.CONDITION)['runtime_condition']
        collection = native.collect(self.bundle, self.response, cohort='evaluation-v1', runtime_condition=self.CONDITION)
        before = {'resources_before': {'process_high_water_bytes': 2 * 1024 ** 3}}
        after = {'resources': {'process_high_water_bytes': 3 * 1024 ** 3}}
        screen = native.resource_screen(before, after, collection, condition)
        self.assertTrue(screen['observed_within_budget'])
        self.assertFalse(screen['server_memory_limit_verified'])
        self.assertEqual(screen['measurement_scope'], 'server_process_including_setup_smoke')
        for state in ('over_memory', 'missing_memory', 'missing_usage', 'context_exceeded', 'output_exceeded'):
            changed = copy.deepcopy(collection)
            end = copy.deepcopy(after)
            if state == 'over_memory':
                end['resources']['process_high_water_bytes'] = 4 * 1024 ** 3 + 1
            elif state == 'missing_memory':
                end['resources'] = None
            elif state == 'missing_usage':
                changed['rows'][0]['usage'] = None
            elif state == 'context_exceeded':
                changed['rows'][0]['usage'] = {'prompt_tokens': 8190, 'completion_tokens': 6, 'total_tokens': 8196}
            else:
                changed['rows'][0]['usage'] = {'prompt_tokens': 120, 'completion_tokens': 2049, 'total_tokens': 2169}
            with self.subTest(state=state):
                self.assertFalse(native.resource_screen(before, end, changed, condition)['observed_within_budget'])

    def test_cli_report_keeps_all_responses_but_refuses_changed_runtime_or_missing_resource_evidence(self):
        configuration = native.configuration('evaluation-v1', runtime_condition=self.CONDITION)
        collection = native.collect(self.bundle, self.response, cohort='evaluation-v1', runtime_condition=self.CONDITION)
        identity = {'pid': 42, 'start_time_ticks': 100, 'executable': '/fixture/llama-bin/llama-server'}
        for state in ('matched', 'missing_condition', 'changed_decoder', 'missing_memory', 'over_budget'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                command = self.command(configuration['model'])
                runtime = {k: copy.deepcopy(configuration[k]) for k in
                           ('model', 'llama_cpp_release', 'sampling', 'source_sha256', 'runtime_condition')}
                runtime.update(server_process=identity, cohort_id='evaluation-v1', model_bytes_verified=True,
                    model_bytes=1117320768, configuration_sha256=native._sha(native._wire(configuration)),
                    server_command=command, server_command_sha256=native._sha(b'\0'.join(v.encode() for v in command) + b'\0'),
                    sampling_sha256=native._sha(native._wire(configuration['sampling'])),
                    resources_before={'process_high_water_bytes': 2 * 1024 ** 3})
                after = {'server_process': identity, 'resources': {'process_high_water_bytes': 3 * 1024 ** 3}}
                if state == 'missing_condition':
                    del runtime['runtime_condition']
                elif state == 'changed_decoder':
                    runtime['server_command'][runtime['server_command'].index('--spec-type') + 1] = 'draft-mtp'
                elif state == 'missing_memory':
                    after['resources'] = None
                elif state == 'over_budget':
                    after['resources']['process_high_water_bytes'] = 4 * 1024 ** 3 + 1
                for name, value in (('requests.json', self.bundle), ('configuration.json', configuration),
                                    ('collection.json', collection), ('runtime.json', runtime),
                                    ('resources-after.json', after), ('cleanup.json', {'verified': True,
                                     'server_process': identity, 'runtime_identity_bound': True})):
                    native._save(directory, name, value)
                code = native.main(['report', '--cohort', 'evaluation-v1', '--runtime-condition', self.CONDITION,
                                    '--output-directory', str(directory), '--setup-outcome', 'success'])
                report = json.loads((directory / 'report.json').read_bytes())
                self.assertEqual(code, 0 if state == 'matched' else 2)
                self.assertEqual(report['actual_model_responses'], 12)
                self.assertEqual(report['collection_complete'], state == 'matched')
                self.assertTrue(all(report[k] is False for k in native.AUTHORITY))
                self.assertFalse(report['resource_screen']['server_memory_limit_verified'])

    def test_workflow_freezes_condition_before_startup_and_forwards_it_to_report(self):
        workflow = (native.ROOT / '.github/workflows/conflict-coding-development.yml').read_text()
        self.assertIn('        default: accurate-mtp-v1\n        options: [accurate-mtp-v1, qwen-coder-15b-plain-v1]', workflow)
        self.assertIn("RUNTIME_CONDITION: ${{ github.event_name == 'workflow_dispatch' && inputs.runtime_condition || 'accurate-mtp-v1' }}", workflow)
        before = workflow.split('        id: local-llm', 1)[0]
        self.assertIn('runtime_condition=os.environ["RUNTIME_CONDITION"]', before)
        self.assertIn('setup_inputs(', before)
        self.assertEqual(workflow.count('--runtime-condition "$RUNTIME_CONDITION"'), 2)
        self.assertIn("inputs.runtime_condition == 'accurate-mtp-v1'", workflow)


if __name__ == '__main__':
    unittest.main()
