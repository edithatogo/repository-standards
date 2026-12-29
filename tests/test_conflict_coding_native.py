"""Collector contract tests; authored HTTP responses are not native model evidence."""
import base64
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
from bounded_process import ProcessTimeout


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
        cleanup = workflow.split("          python -B - <<'PY'\n", 1)[1].split('\n          PY', 1)[0]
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


if __name__ == '__main__':
    unittest.main()
