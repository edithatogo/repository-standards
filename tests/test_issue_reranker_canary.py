"""Frozen-input and fake-runtime tests; no downloads, model or service execution."""

import copy
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import issue_reranker_canary as canary


class InputTests(unittest.TestCase):
    def setUp(self):
        self.condition = canary.read_json(canary.CONDITION_PATH)
        self.lock = canary.read_json(canary.ROOT / self.condition['runtime_lock']['path'])

    def test_frozen_authored_preparation_keeps_three_pairs_and_no_quality_claim(self):
        with mock.patch('subprocess.run', side_effect=AssertionError('no process')):
            condition, inputs, prepared = canary.load_inputs()
        self.assertTrue(condition['execution_enabled'])
        self.assertEqual(prepared['max_candidate_pairs'], 3)
        self.assertEqual([p['number'] for p in prepared['request']['pairs']], [8, 9, 10])
        self.assertFalse(inputs['fixture']['decision_model_executed'])
        self.assertFalse(inputs['fixture']['paired_evaluation'])
        self.assertEqual(prepared['request_sha256'], inputs['fixture']['prepared_request_sha256'])

    def test_changed_condition_rejected_before_preparation(self):
        with mock.patch.object(canary, 'file_sha256', return_value='a' * 64):
            with self.assertRaisesRegex(canary.CanaryError, '^condition_identity$'):
                canary.load_inputs()

    def test_requirements_preserve_all_forty_two_exact_wheels(self):
        rendered = canary.requirements(self.lock)
        self.assertEqual(len(rendered.splitlines()), 42)
        for row in self.lock['wheels']:
            self.assertIn(row['url'] + ' --hash=sha256:' + row['sha256'], rendered)
        self.assertNotIn('\npip ', '\n' + rendered)

    def test_duplicate_or_gpu_lock_member_rejected(self):
        for name in (self.lock['wheels'][1]['name'], 'nvidia-cuda-runtime-cu12', 'triton', 'pip'):
            changed = copy.deepcopy(self.lock)
            changed['wheels'][0]['name'] = name
            with self.subTest(name=name), self.assertRaises(canary.CanaryError):
                canary.validate_lock(changed)

    def _report(self):
        return {'install': [
            {'metadata': {'name': row['name'], 'version': row['version']},
             'download_info': {'url': row['url'], 'archive_info': {'hashes': {'sha256': row['sha256']}}}}
            for row in self.lock['wheels']]}

    def _installed(self, extra=None):
        rows = [SimpleNamespace(metadata={'Name': r['name']}, version=r['version'])
                for r in self.lock['wheels']]
        rows.append(SimpleNamespace(metadata={'Name': 'pip'}, version='99.0'))
        if extra:
            rows.append(SimpleNamespace(metadata={'Name': extra}, version='1'))
        return rows

    def test_runtime_closure_excludes_only_bootstrap_pip(self):
        with mock.patch.object(canary.importlib.metadata, 'distributions', return_value=self._installed()), \
                mock.patch.object(canary.platform, 'python_version', return_value='3.12.16'):
            receipt = canary.verify_install(self.lock, self._report(), self.condition['runtime_condition'])
        self.assertTrue(receipt['verified'])
        self.assertEqual(len(receipt['packages']), 42)
        self.assertEqual(receipt['bootstrap_excluded'], ['pip'])

    def test_install_hash_mismatch_and_unpinned_distribution_fail(self):
        report = self._report()
        report['install'][0]['download_info']['archive_info']['hashes']['sha256'] = 'b' * 64
        with self.assertRaisesRegex(canary.CanaryError, '^install_report_identity$'):
            canary.verify_install(self.lock, report, self.condition['runtime_condition'])
        with mock.patch.object(canary.importlib.metadata, 'distributions', return_value=self._installed('extra')), \
                mock.patch.object(canary.platform, 'python_version', return_value='3.12.16'):
            with self.assertRaisesRegex(canary.CanaryError, '^installed_runtime_closure$'):
                canary.verify_install(self.lock, self._report(), self.condition['runtime_condition'])

    def test_json_rejects_duplicate_and_nonfinite_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.json'
            for raw in ('{"a":1,"a":2}', '{"a":NaN}'):
                path.write_text(raw)
                with self.subTest(raw=raw), self.assertRaises(canary.CanaryError):
                    canary.read_json(path)

    def test_exclusive_receipt_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'receipt.json'
            canary.write_json(path, {'attempt': 1}, exclusive=True)
            with self.assertRaises(FileExistsError):
                canary.write_json(path, {'attempt': 2}, exclusive=True)
            self.assertEqual(canary.read_json(path), {'attempt': 1})

    def test_sorted_snapshot_changes_native_wire_and_cannot_reuse_saved_decision(self):
        from issue_triage_rerank import prepare_native
        _, inputs, _ = canary.load_inputs()
        fixture = inputs['fixture']
        reordered = json.loads(json.dumps(fixture['snapshot'], sort_keys=True))
        result = prepare_native(reordered, reordered, fixture['saved_decision_utf8'].encode(),
                                identity=fixture['identity'])
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'native_binding_mismatch')

    def test_bound_copy_preserves_original_json_bytes_and_key_order(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory) / 'input.json', Path(directory) / 'copy.json'
            raw = b'{"z": 1, "a": 2}\n'
            source.write_bytes(raw)
            canary.copy_bound_file(source, target, canary.sha256(raw))
            self.assertEqual(target.read_bytes(), raw)


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.evidence = self.root / 'evidence'
        self.evidence.mkdir()
        self.receipt_path = self.evidence / 'assets.json'
        condition = canary.read_json(canary.CONDITION_PATH)
        self.manifest = canary.read_json(canary.ROOT / condition['asset_manifest']['path'])
        self.payloads = {name: ('fake asset ' + name).encode() for name in self.manifest['assets']}
        for name, expected in self.manifest['assets'].items():
            expected.update(bytes=len(self.payloads[name]), sha256=canary.sha256(self.payloads[name]))

    def _result(self, command, options, *, code=0, status=b'200', payload=None):
        target = Path(command[command.index('--output') + 1])
        target.write_bytes(self.payloads[target.name] if payload is None else payload)
        options['stdout'].write(status)
        return SimpleNamespace(returncode=code, stderr=b'ignored credential and signed redirect URL')

    def test_success_preserves_exact_transport_limits_and_filters_environment(self):
        environment = {'HTTPS_PROXY': 'http://private-user:private-password@proxy.invalid:8080',
                       'NO_PROXY': 'localhost', 'CURL_CA_BUNDLE': '/private/trust.pem',
                       'SSL_CERT_DIR': '/private/certs', 'HF_TOKEN': 'hf-private-token',
                       'GITHUB_TOKEN': 'private-github-token', 'HOME': '/private/home',
                       'CURL_HOME': '/private/curl-config'}
        forwarded = canary.acquisition_environment(environment)
        self.assertEqual(set(forwarded), {'PATH', 'LANG', 'HTTPS_PROXY', 'NO_PROXY',
                                         'CURL_CA_BUNDLE', 'SSL_CERT_DIR'})
        seen = []

        def download(command, **options):
            row = self.manifest['assets'][Path(command[command.index('--output') + 1]).name]
            self.assertEqual(command[:2], ['/usr/bin/curl', '--disable'])
            for key, value in (('--proto', '=https'), ('--proto-redir', '=https'),
                               ('--retry', '0'), ('--connect-timeout', '20'),
                               ('--max-filesize', str(row['bytes'])), ('--write-out', '%{http_code}')):
                self.assertEqual(command[command.index(key) + 1], value)
            self.assertLessEqual(float(command[command.index('--max-time') + 1]), 180)
            self.assertGreater(options['timeout'], 0)
            self.assertLessEqual(options['timeout'], 180)
            self.assertEqual(options['env'], forwarded)
            self.assertEqual(options['stderr'], canary.subprocess.DEVNULL)
            self.assertEqual(options['stdin'], canary.subprocess.DEVNULL)
            for forbidden in ('--insecure', '-k', '--user', '--header', '--location-trusted', '--netrc'):
                self.assertNotIn(forbidden, command)
            before = canary.read_json(self.receipt_path)
            self.assertEqual(before['verified_files'], len(seen))
            self.assertEqual(before['files'][len(seen)]['status'], 'in_progress')
            seen.append(command)
            return self._result(command, options)

        with mock.patch.dict(canary.os.environ, environment, clear=True), \
                mock.patch.object(canary.subprocess, 'run', side_effect=download), \
                mock.patch('issue_reranker_assets.verify_assets', return_value={'model_bytes_verified': True}):
            report = canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        self.assertEqual(len(seen), 6)
        self.assertEqual(report, canary.read_json(self.receipt_path))
        self.assertTrue(report['verified'])
        self.assertEqual(report['verified_files'], 6)
        self.assertEqual({row['curl_exit_code'] for row in report['files']}, {0})
        self.assertEqual({row['http_status'] for row in report['files']}, {200})
        self.assertEqual({path.name for path in (self.root / 'assets').iterdir()}, set(self.payloads))
        self.assertEqual((self.root / 'assets').stat().st_mode & 0o777, 0o555)
        serialized = self.receipt_path.read_text()
        for value in environment.values():
            self.assertNotIn(value, serialized)
        self.assertNotIn('signed redirect', serialized)

    def test_nonzero_curl_exit_keeps_first_failed_asset_and_no_raw_diagnostics(self):
        private_output = b'https://private-user:private-password@cdn.invalid/file?signature=private-value'

        def download(command, **options):
            return self._result(command, options, code=22, status=b'403', payload=b'error')

        with mock.patch.object(canary.subprocess, 'run', side_effect=download) as process, \
                mock.patch('issue_reranker_assets.verify_assets') as verify:
            with self.assertRaisesRegex(canary.CanaryError, '^asset_acquisition_failed$'):
                canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        process.assert_called_once()
        verify.assert_not_called()
        report = canary.read_json(self.receipt_path)
        self.assertEqual(report['failed_asset'], next(iter(self.payloads)))
        self.assertEqual(report['attempted_files'], 1)
        self.assertEqual(report['verified_files'], 0)
        self.assertEqual(report['files'][0]['curl_exit_code'], 22)
        self.assertEqual(report['files'][0]['http_status'], 403)
        self.assertEqual(report['files'][0]['observed_bytes'], 5)
        self.assertTrue(all(row['status'] == 'not_attempted' for row in report['files'][1:]))
        self.assertLess(self.receipt_path.stat().st_size, 8192)
        # Even unexpected stdout cannot enter the receipt as text or a URL.
        with mock.patch.object(canary.subprocess, 'run', side_effect=lambda command, **options:
                               self._result(command, options, code=7, status=private_output, payload=b'')):
            with self.assertRaises(canary.CanaryError):
                canary.acquire_assets(self.manifest, self.root / 'other-assets',
                                      receipt_path=self.evidence / 'other.json')
        other = canary.read_json(self.evidence / 'other.json')
        self.assertIsNone(other['files'][0]['http_status'])
        self.assertNotIn('private-', (self.evidence / 'other.json').read_text())

    def test_small_git_file_avoids_redirect_body_without_relaxing_size_limit(self):
        seen = {}

        def download(command, **options):
            target = Path(command[command.index('--output') + 1])
            expected = self.manifest['assets'][target.name]
            url = command[-1]
            seen[target.name] = url
            self.assertEqual(command[command.index('--max-filesize') + 1], str(expected['bytes']))
            if target.name == 'generation_config.json' and '/resolve/' in url:
                return self._result(command, options, code=63, status=b'307', payload=b'')
            if expected.get('publisher_lfs_sha256'):
                self.assertIn('/resolve/' + self.manifest['revision'] + '/', url)
            return self._result(command, options)

        with mock.patch.object(canary.subprocess, 'run', side_effect=download), \
                mock.patch('issue_reranker_assets.verify_assets', return_value={'model_bytes_verified': True}):
            report = canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        self.assertTrue(report['verified'])
        self.assertEqual(report['verified_files'], 6)
        self.assertIn('/raw/' + self.manifest['revision'] + '/generation_config.json',
                      seen['generation_config.json'])
        self.assertIn('/resolve/', seen['tokenizer.json'])
        self.assertIn('/resolve/', seen['model.safetensors'])
        self.assertEqual([row['source_route'] for row in report['files']],
                         ['raw', 'raw', 'raw', 'raw', 'resolve', 'resolve'])

    def test_process_timeout_retains_numeric_partial_file_without_exception_text(self):
        secret = b'Authorization: Bearer hidden-token; https://cdn.invalid/?signature=hidden-value'

        def download(command, **options):
            self._result(command, options, status=b'000', payload=b'part')
            raise canary.subprocess.TimeoutExpired(command, options['timeout'], output=secret, stderr=secret)

        with mock.patch.object(canary.subprocess, 'run', side_effect=download):
            with self.assertRaisesRegex(canary.CanaryError, '^asset_acquisition_deadline$'):
                canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        report = canary.read_json(self.receipt_path)
        self.assertFalse(report['verified'])
        self.assertTrue(report['files'][0]['process_timeout'])
        self.assertIsNone(report['files'][0]['curl_exit_code'])
        self.assertIsNone(report['files'][0]['http_status'])
        self.assertEqual(report['files'][0]['observed_bytes'], 4)
        self.assertNotIn('hidden-', self.receipt_path.read_text())

    def test_oversized_and_incorrect_bytes_remain_integrity_failures(self):
        expected = next(iter(self.payloads.values()))
        for label, payload in (('oversized', expected + b'x'), ('wrong-digest', b'x' * len(expected))):
            path = self.evidence / (label + '.json')
            with self.subTest(label=label), \
                    mock.patch.object(canary.subprocess, 'run', side_effect=lambda command, **options:
                                      self._result(command, options, payload=payload)), \
                    mock.patch('issue_reranker_assets.verify_assets') as verify:
                with self.assertRaisesRegex(canary.CanaryError, '^asset_bytes_unverified$'):
                    canary.acquire_assets(self.manifest, self.root / label, receipt_path=path)
            verify.assert_not_called()
            report = canary.read_json(path)
            self.assertFalse(report['verified'])
            self.assertEqual(report['files'][0]['curl_exit_code'], 0)
            self.assertEqual(report['files'][0]['observed_bytes'], len(payload))
            self.assertEqual(report['verified_files'], 0)

    def test_partial_success_then_failure_preserves_completed_prefix(self):
        calls = []

        def download(command, **options):
            calls.append(command)
            if len(calls) == 1:
                return self._result(command, options)
            before = canary.read_json(self.receipt_path)
            self.assertEqual(before['files'][0]['status'], 'verified')
            return self._result(command, options, code=7, status=b'000', payload=b'part')

        with mock.patch.object(canary.subprocess, 'run', side_effect=download):
            with self.assertRaises(canary.CanaryError):
                canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        report = canary.read_json(self.receipt_path)
        self.assertEqual(len(calls), 2)
        self.assertEqual(report['attempted_files'], 2)
        self.assertEqual(report['verified_files'], 1)
        self.assertEqual(report['failed_asset'], list(self.payloads)[1])
        self.assertEqual([row['status'] for row in report['files']],
                         ['verified', 'failed', 'not_attempted', 'not_attempted', 'not_attempted', 'not_attempted'])

    def test_aggregate_budget_is_not_reset_for_each_asset(self):
        clock, observed = [100.0], []

        def download(command, **options):
            observed.append(options['timeout'])
            clock[0] += 100 if len(observed) == 1 else 81
            return self._result(command, options)

        with mock.patch.object(canary.time, 'monotonic', side_effect=lambda: clock[0]), \
                mock.patch.object(canary.subprocess, 'run', side_effect=download):
            with self.assertRaisesRegex(canary.CanaryError, '^asset_acquisition_deadline$'):
                canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        self.assertEqual(observed, [180, 80])
        self.assertEqual(canary.read_json(self.receipt_path)['verified_files'], 1)

    def test_receipt_persistence_time_reduces_the_remaining_transfer_budget(self):
        clock = [100.0]
        save = canary.write_json

        def persisted(path, report, **options):
            save(path, report, **options)
            if report['files'][0]['status'] == 'in_progress':
                clock[0] += 11

        def download(command, **options):
            self.assertEqual(options['timeout'], 169)
            self.assertEqual(float(command[command.index('--max-time') + 1]), 169)
            return self._result(command, options, code=22, status=b'403', payload=b'error')

        with mock.patch.object(canary.time, 'monotonic', side_effect=lambda: clock[0]), \
                mock.patch.object(canary, 'write_json', side_effect=persisted), \
                mock.patch.object(canary.subprocess, 'run', side_effect=download):
            with self.assertRaisesRegex(canary.CanaryError, '^asset_acquisition_failed$'):
                canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)

    def test_deadline_before_dispatch_records_zero_transport_attempts(self):
        clock = [100.0]
        save = canary.write_json

        def persisted(path, report, **options):
            save(path, report, **options)
            if report['files'][0]['status'] == 'in_progress':
                clock[0] += 181

        with mock.patch.object(canary.time, 'monotonic', side_effect=lambda: clock[0]), \
                mock.patch.object(canary, 'write_json', side_effect=persisted), \
                mock.patch.object(canary.subprocess, 'run') as process:
            with self.assertRaisesRegex(canary.CanaryError, '^asset_acquisition_deadline$'):
                canary.acquire_assets(self.manifest, self.root / 'assets', receipt_path=self.receipt_path)
        process.assert_not_called()
        report = canary.read_json(self.receipt_path)
        self.assertEqual(report['attempted_files'], 0)
        self.assertEqual(report['verified_files'], 0)
        self.assertFalse(report['files'][0]['attempted'])
        self.assertIsNone(report['files'][0]['curl_exit_code'])

    def test_controller_retains_first_failure_receipt_in_artifact_manifest(self):
        install, event = self.root / 'install.json', self.root / 'event.json'
        canary.write_json(install, {})
        canary.write_json(event, {})
        work = self.root / 'work'
        contract = self.root / 'contract'

        def download(command, **options):
            target = Path(command[command.index('--output') + 1])
            target.write_bytes(b'error')
            options['stdout'].write(b'403')
            return SimpleNamespace(returncode=22)

        with mock.patch.object(canary, 'verify_contract_source', return_value={'source': str(contract)}), \
                mock.patch.object(canary, 'verify_source_checkout', return_value='a' * 40), \
                mock.patch.dict(canary.os.environ, {'GITHUB_EVENT_PATH': str(event)}), \
                mock.patch.object(canary, 'github_context', return_value={'run_id': '123'}), \
                mock.patch.object(canary, 'verify_install', return_value={'verified': True}), \
                mock.patch.object(canary, 'hardware_preflight', return_value={'parent_netns': 'net:[1]'}), \
                mock.patch.object(canary.subprocess, 'run', side_effect=download), \
                mock.patch.object(canary, '_show', side_effect=AssertionError('no service after failed assets')):
            summary = canary.run_canary(work, install, contract)
        self.assertEqual(summary['stop_reason'], 'asset_acquisition_failed')
        self.assertFalse(summary['actual_native_observed'])
        self.assertEqual(canary.read_json(work / 'evidence/worker.json')['status'], 'not_started')
        acquired = canary.read_json(work / 'evidence/assets.json')
        self.assertEqual(acquired['files'][0]['curl_exit_code'], 22)
        manifest = canary.read_json(work / 'evidence/manifest.json')
        binding = next(row for row in manifest['files'] if row['name'] == 'assets.json')
        self.assertEqual(binding['sha256'], canary.file_sha256(work / 'evidence/assets.json'))


class ContextAndProgressTests(unittest.TestCase):
    def _context(self, input_name='execute_native_canary'):
        environment = {
            'GITHUB_REPOSITORY': 'edithatogo/repository-standards', 'GITHUB_REPOSITORY_ID': '1318044577',
            'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_REF': 'refs/heads/main',
            'GITHUB_RUN_ATTEMPT': '1', 'RUNNER_ENVIRONMENT': 'github-hosted',
            'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'X64', 'GITHUB_RUN_ID': '123', 'GITHUB_SHA': 'a' * 40,
            'GITHUB_WORKFLOW_REF': ('edithatogo/repository-standards/.github/workflows/'
                                    'qwen-reranker-cpu-canary.yml@refs/heads/main')}
        event = {'repository': {'id': 1318044577, 'full_name': 'edithatogo/repository-standards',
                                'visibility': 'public', 'private': False, 'fork': False,
                                'archived': False, 'default_branch': 'main'},
                 'inputs': {input_name: 'true'}}
        return event, environment

    def test_only_first_attempt_public_manual_main_context_passes(self):
        event, environment = self._context()
        self.assertEqual(canary.github_context(event, environment, 'a' * 40)['maximum_spend_usd'], 0)
        for key, value in (('GITHUB_EVENT_NAME', 'pull_request'), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('RUNNER_ENVIRONMENT', 'self-hosted'), ('GITHUB_REF', 'refs/heads/candidate')):
            with self.subTest(key=key), self.assertRaises(canary.CanaryError):
                canary.github_context(event, {**environment, key: value}, 'a' * 40)
        event['repository']['private'] = True
        with self.assertRaises(canary.CanaryError):
            canary.github_context(event, environment, 'a' * 40)

    def test_real_workflow_dispatch_input_and_job_gate_reach_controller(self):
        workflow = (canary.ROOT / '.github/workflows/qwen-reranker-cpu-canary.yml').read_text()
        dispatch = re.search(r'(?ms)^  workflow_dispatch:\n(.*?)(?=^  [a-z_-]+:|\Z)', workflow)
        self.assertIsNotNone(dispatch)
        names = re.findall(r'(?m)^      ([a-z_][a-z0-9_]*):\s*$', dispatch.group(1))
        self.assertEqual(len(names), 1)
        self.assertRegex(dispatch.group(1), r'(?m)^        type: boolean$')
        self.assertRegex(dispatch.group(1), r'(?m)^        default: false$')
        job = re.search(r'(?ms)^  native-functional-canary:\n(.*?)(?=^  [a-z_-]+:|\Z)', workflow)
        self.assertIsNotNone(job)
        gate = re.search(r'(?ms)^    if: >-\n(.*?)(?=^    [a-z_-]+:)', job.group(1))
        self.assertIsNotNone(gate)
        self.assertEqual(re.findall(r'\binputs\.([a-z_][a-z0-9_]*)\s*==\s*true\b', gate.group(1)), names)
        event, environment = self._context(names[0])
        self.assertEqual(canary.github_context(event, environment, 'a' * 40)['trigger'], 'workflow_dispatch')
        for inputs in ({}, {names[0]: 'false'}, {'execute_cpu_canary': 'true'}):
            with self.subTest(inputs=inputs), self.assertRaisesRegex(canary.CanaryError, '^explicit_dispatch_required$'):
                canary.github_context({**event, 'inputs': inputs}, environment, 'a' * 40)

    def _report(self):
        return {'runtime': {'worker_started_monotonic_ns': 100 * 10 ** 9,
                            'scoring_started_monotonic_ns': None,
                            'scoring_completed_monotonic_ns': None,
                            'active_forward_started_monotonic_ns': None}, 'progress': []}

    def _event(self, index, phase, second):
        event = {'phase': phase, 'pair_index': index, 'number': [8, 9, 10][index],
                 'attempted': index, 'completed': index, 'monotonic_ns': second * 10 ** 9}
        if phase == 'forward_start':
            event['next_attempt'] = index + 1
        else:
            event.update(attempted=index + 1, completed=index + 1)
        return event

    def test_progress_preserves_six_ordered_events_and_pending_attempt_is_not_completion(self):
        report = self._report()
        with mock.patch.object(canary.time, 'monotonic_ns', return_value=120 * 10 ** 9):
            canary.progress_update(report, self._event(0, 'forward_start', 101), [8, 9, 10])
            self.assertEqual(report['forward_attempt_ceiling'], 1)
            self.assertEqual(report['progress'][0]['attempted'], 0)
            self.assertIsNone(report['runtime']['scoring_completed_monotonic_ns'])
            canary.progress_update(report, self._event(0, 'forward_complete', 102), [8, 9, 10])
            for index in (1, 2):
                canary.progress_update(report, self._event(index, 'forward_start', 101 + index * 2), [8, 9, 10])
                canary.progress_update(report, self._event(index, 'forward_complete', 102 + index * 2), [8, 9, 10])
        self.assertEqual(len(report['progress']), 6)
        self.assertEqual(report['runtime']['scoring_completed_monotonic_ns'], 106 * 10 ** 9)
        self.assertIsNone(report['runtime']['active_forward_started_monotonic_ns'])

    def test_progress_rejects_skipped_pair_and_long_forward(self):
        with mock.patch.object(canary.time, 'monotonic_ns', return_value=170 * 10 ** 9):
            with self.assertRaisesRegex(canary.CanaryError, '^progress_order$'):
                canary.progress_update(self._report(), self._event(1, 'forward_start', 101), [8, 9, 10])
            report = self._report()
            # Use current time close to start; an active callback cannot hide a late forward.
            with mock.patch.object(canary.time, 'monotonic_ns', return_value=102 * 10 ** 9):
                canary.progress_update(report, self._event(0, 'forward_start', 101), [8, 9, 10])
            with self.assertRaisesRegex(canary.CanaryError, '^forward_deadline$'):
                canary.progress_update(report, self._event(0, 'forward_complete', 161), [8, 9, 10])

    def test_external_deadlines_cover_preparation_aggregate_and_changed_clocks(self):
        report, anchors = self._report(), {}
        self.assertEqual(canary.deadline_reason(report, 221 * 10 ** 9, 100 * 10 ** 9, anchors),
                         'preparation_deadline')
        report['runtime']['scoring_started_monotonic_ns'] = 101 * 10 ** 9
        self.assertEqual(canary.deadline_reason(report, 282 * 10 ** 9, 100 * 10 ** 9, anchors), 'scoring_deadline')
        report['runtime']['scoring_started_monotonic_ns'] = 102 * 10 ** 9
        with self.assertRaisesRegex(canary.CanaryError, '^worker_clock_changed$'):
            canary.deadline_reason(report, 283 * 10 ** 9, 100 * 10 ** 9, anchors)

    def test_service_command_limits_and_readonly_asset_scope(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(canary.os, 'getuid', return_value=1001):
            root = Path(directory)
            command = canary.service_command('qwen-reranker-123-1.service', root / 'work',
                                             root / 'venv/bin/python', root / 'contract')
        for item in ('--property=MemoryMax=6442450944', '--property=MemorySwapMax=0',
                     '--property=CPUQuota=300%', '--property=TasksMax=128',
                     '--property=RuntimeMaxSec=330', '--property=TimeoutStopSec=20',
                     '--property=PrivateNetwork=yes', '--property=KillMode=control-group'):
            self.assertIn(item, command)
        self.assertIn('--property=ReadWritePaths=' + str(root / 'work/evidence'), command)
        self.assertNotIn('--property=ReadWritePaths=' + str(root / 'work'), command)

    def test_source_revision_does_not_hide_dirty_source_bytes(self):
        responses = [SimpleNamespace(returncode=0, stdout='a' * 40 + '\n'),
                     SimpleNamespace(returncode=0, stdout=' M scripts/issue_reranker_native.py\n')]
        with mock.patch.object(canary, '_run', side_effect=responses):
            with self.assertRaisesRegex(canary.CanaryError, '^source_checkout_dirty$'):
                canary.verify_source_checkout('a' * 40)


class SupervisionTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.unit = 'qwen-reranker-123-1.service'
        self.invocation = 'a' * 32
        self.values = {'Id': self.unit, 'InvocationID': self.invocation, 'MainPID': '0',
                       'ExecMainPID': '42', 'ExecMainCode': '1', 'ExecMainStatus': '0',
                       'ExecMainStartTimestampMonotonic': '100000000',
                       'ExecMainExitTimestampMonotonic': '103000000',
                       'ActiveState': 'active', 'SubState': 'exited', 'Result': 'success'}
        self.reservation = {'condition_sha256': canary.CONDITION_SHA256, 'request_sha256': 'b' * 64,
                            'unit': self.unit, 'source_sha': 'c' * 40, 'parent_netns': 'net:[1]'}
        self.receipt = {**self.reservation, 'phase': 'worker_complete', 'status': 'passed',
                        'response_validated': True, 'runtime': {
                            'worker_started_monotonic_ns': 100 * 10 ** 9,
                            'scoring_started_monotonic_ns': 101 * 10 ** 9,
                            'scoring_completed_monotonic_ns': 102 * 10 ** 9,
                            'active_forward_started_monotonic_ns': None},
                        'terminal_memory': {'verified': True, 'properties': {}, 'invocation_id': self.invocation,
                                            'main_pid': 42, 'control_group': '/system.slice/' + self.unit,
                                            'parent_netns': 'net:[1]', 'observed_monotonic_ns': 102_500_000_000,
                                            'memory_events': {'oom': 0, 'oom_kill': 0}, 'memory_peak_bytes': 2000}}

    def test_pruned_cgroup_uses_identity_bound_preexit_sample(self):
        with mock.patch.object(canary, 'owned', return_value=True), \
                mock.patch.object(canary, '_counters', side_effect=FileNotFoundError), \
                mock.patch.object(canary, 'empty_group', return_value=True):
            proof = canary.terminal_memory(self.unit, self.work, self.receipt, self.values, self.values)
            self.assertTrue(proof['verified'])
            self.assertTrue(proof['kernel_cgroup_pruned'])
            self.assertEqual(proof['memory_peak_bytes'], 2000)
            changed = copy.deepcopy(self.receipt)
            changed['terminal_memory']['invocation_id'] = 'd' * 32
            with self.assertRaisesRegex(canary.CanaryError, '^terminal_memory_identity$'):
                canary.terminal_memory(self.unit, self.work, changed, self.values, self.values)

    def test_terminal_snapshot_after_exit_or_oom_does_not_pass(self):
        with mock.patch.object(canary, 'owned', return_value=True), \
                mock.patch.object(canary, '_counters', side_effect=FileNotFoundError), \
                mock.patch.object(canary, 'empty_group', return_value=True):
            for key, value in (('observed_monotonic_ns', 104 * 10 ** 9),
                               ('memory_events', {'oom': 1, 'oom_kill': 0})):
                changed = copy.deepcopy(self.receipt)
                changed['terminal_memory'][key] = value
                with self.subTest(key=key), self.assertRaises(canary.CanaryError):
                    canary.terminal_memory(self.unit, self.work, changed, self.values, self.values)

    def _monitor(self, work, *, cleanup=True, running=True, receipt=None, exit_status='0'):
        canary.write_json(work / 'evidence/worker.json', receipt or self.receipt)
        live = {**self.values, 'MainPID': '42', 'SubState': 'running'}
        end = {**self.values, 'ExecMainStatus': exit_status}
        sequence = [live, live, end] if running else [end, end]
        with mock.patch.object(canary, '_show', side_effect=sequence), \
                mock.patch.object(canary, 'owned', return_value=True), \
                mock.patch.object(canary, 'service_memory', return_value={'verified': True, 'memory_peak_bytes': 1000}), \
                mock.patch.object(canary, 'terminal_memory', return_value={'verified': True, 'memory_peak_bytes': 2000}), \
                mock.patch.object(canary, 'cleanup', return_value={'confirmed': cleanup}) as cleaned, \
                mock.patch.object(canary.time, 'monotonic_ns', return_value=104 * 10 ** 9), \
                mock.patch.object(canary.time, 'sleep'):
            result = canary.monitor_service(self.unit, work, self.reservation)
            cleaned.assert_called_once()
        return result

    def test_success_requires_running_observation_exit_zero_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'evidence').mkdir()
            self.assertEqual(self._monitor(work)['status'], 'passed')
            self.assertEqual(self._monitor(work, running=False)['status'], 'failed')
            self.assertEqual(self._monitor(work, exit_status='1')['status'], 'failed')
            self.assertEqual(self._monitor(work, cleanup=False)['stop_reason'], 'cleanup_not_confirmed')

    def test_worker_response_alone_and_wrong_receipt_binding_do_not_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'evidence').mkdir()
            changed = {**self.receipt, 'phase': 'forward_returned'}
            self.assertEqual(self._monitor(work, receipt=changed)['status'], 'failed')
            changed = {**self.receipt, 'request_sha256': 'e' * 64}
            self.assertEqual(self._monitor(work, receipt=changed)['stop_reason'], 'worker_receipt_binding')

    def _transition_inputs(self):
        _, _, prepared = canary.load_inputs()
        self.reservation['request_sha256'] = prepared['request_sha256']
        live = {**self.values, 'MainPID': '42', 'ControlPID': '0', 'SubState': 'running',
                'ExecMainCode': '0', 'ExecMainExitTimestampMonotonic': '0',
                'Description': canary.description(self.work), 'Transient': 'yes', 'LoadState': 'loaded',
                'User': '1001', 'Type': 'exec', 'ReadWritePaths': str(self.work / 'evidence'),
                'WorkingDirectory': str(canary.ROOT), 'ControlGroup': '/system.slice/' + self.unit,
                'ExecStart': '{ path=/usr/bin/env ; argv[]=/usr/bin/env '
                + str(canary.ROOT / 'scripts/issue_reranker_canary.py')
                + ' worker --work ' + str(self.work) + ' ; }',
                'MemoryAccounting': 'yes', 'MemoryMax': str(6 * canary.GIB), 'MemorySwapMax': '0',
                'CPUAccounting': 'yes', 'CPUQuotaPerSecUSec': '3s', 'TasksMax': '128',
                'RuntimeMaxUSec': '330s', 'TimeoutStopUSec': '20s', 'KillMode': 'control-group',
                'SendSIGKILL': 'yes', 'Restart': 'no', 'OOMPolicy': 'kill', 'RemainAfterExit': 'yes',
                'PrivateNetwork': 'yes', 'PrivateDevices': 'yes', 'NoNewPrivileges': 'yes',
                'ProtectSystem': 'strict', 'ReadOnlyPaths': str(self.work / 'assets') + ' ' + str(canary.ROOT)}
        end = {**live, 'MainPID': '0', 'SubState': 'exited', 'ExecMainCode': '1',
               'ExecMainStatus': '0', 'ExecMainExitTimestampMonotonic': '103000000'}
        sample = {**self.receipt['terminal_memory'], 'properties': live,
                  'memory_max_bytes': 6 * canary.GIB, 'memory_swap_max_bytes': 0,
                  'memory_current_bytes': 1000, 'memory_oom_group': 1, 'pids_max': 128,
                  'cgroup_events': {'populated': 1}, 'process_ids': [42], 'contained_process_ids': [42],
                  'network_namespace': 'net:[2]'}
        # The last external sample may legitimately follow the worker's own
        # pre-exit sample; the original hosted observations had this order.
        prior = {**sample, 'observed_monotonic_ns': 102_600_000_000}
        receipt = {**copy.deepcopy(self.receipt), **self.reservation, 'terminal_memory': sample,
                   'forward_attempt_ceiling': 3, 'progress': [],
                   'scorer': {'status': 'passed', 'phase': 'complete', 'attempted': 3,
                              'completed': 3, 'valid_scores': 3, 'model_loaded': True,
                              'tokenization_verified': True, 'request_sha256': prepared['request_sha256']}}
        for index, pair in enumerate(prepared['request']['pairs']):
            start = 101_000_000_000 + index * 400_000_000
            receipt['progress'].extend([
                {'phase': 'forward_start', 'pair_index': index, 'number': pair['number'],
                 'attempted': index, 'completed': index, 'next_attempt': index + 1, 'monotonic_ns': start},
                {'phase': 'forward_complete', 'pair_index': index, 'number': pair['number'],
                 'attempted': index + 1, 'completed': index + 1, 'monotonic_ns': start + 200_000_000},
            ])
        evidence = self.work / 'evidence'
        evidence.mkdir()
        request = prepared['request']
        canary.write_json(evidence / 'response.json', {
            'schema_version': 1, 'request_sha256': prepared['request_sha256'],
            'model_id': request['model_id'], 'revision': request['revision'], 'score_kind': request['score_kind'],
            'scores': [{'number': pair['number'], 'score': '0.5'} for pair in request['pairs']],
        })
        receipt['response_sha256'] = canary.file_sha256(evidence / 'response.json')
        failure = {**prior, 'verified': False, 'cgroup_events': {'populated': 0}, 'process_ids': [],
                   'process_inventory_count': 0, 'process_inventory_truncated': False}
        return live, end, prior, receipt, failure

    def _transition_monitor(self, live, refreshes, prior, receipt, failure, *, current_empty=True,
                            cleanup=True, running=True, start=103.0, reason='cgroup_process_inventory',
                            on_refresh=None):
        canary.write_json(self.work / 'evidence/worker.json', receipt)
        clock = SimpleNamespace(seconds=start)
        sequence = [live, live, live] if running else [live, live]
        before_refresh = len(sequence)
        sequence.extend(refreshes)
        manager_calls, resource_calls = [], []

        def show(_unit, timeout=2):
            manager_calls.append(timeout)
            if on_refresh and len(manager_calls) > before_refresh:
                on_refresh(len(manager_calls) - before_refresh)
            return copy.deepcopy(sequence.pop(0) if len(sequence) > 1 else sequence[0])

        def resource(_unit, _work, _namespace, properties=None, *, diagnostics=None):
            resource_calls.append(properties)
            if running and len(resource_calls) == 1:
                return copy.deepcopy(prior)
            if diagnostics is not None:
                diagnostics.update(copy.deepcopy(failure), observed_monotonic_ns=int(clock.seconds * 10 ** 9))
            raise canary.CanaryError(reason)

        def empty(_unit, *, observation=None):
            if observation is not None:
                observation.update(control_group='/system.slice/' + self.unit, cgroup_missing=False,
                                   cgroup_events={'populated': int(not current_empty)},
                                   process_ids=[] if current_empty else [42], empty=current_empty,
                                   observed_monotonic_ns=int(clock.seconds * 10 ** 9))
            return current_empty

        def sleep(seconds):
            clock.seconds += seconds

        with mock.patch.object(canary, '_show', side_effect=show), \
                mock.patch.object(canary.os, 'getuid', return_value=1001), \
                mock.patch.object(canary, 'service_memory', side_effect=resource), \
                mock.patch.object(canary, '_counters', side_effect=FileNotFoundError), \
                mock.patch.object(canary, 'empty_group', side_effect=empty), \
                mock.patch.object(canary, 'cleanup', return_value={'confirmed': cleanup}) as cleaned, \
                mock.patch.object(canary.time, 'monotonic', side_effect=lambda: clock.seconds), \
                mock.patch.object(canary.time, 'monotonic_ns', side_effect=lambda: int(clock.seconds * 10 ** 9)), \
                mock.patch.object(canary.time, 'sleep', side_effect=sleep), \
                mock.patch.object(canary.subprocess, 'run', side_effect=AssertionError('inert observations only')):
            result = canary.monitor_service(self.unit, self.work, self.reservation)
        self.assertEqual(result, canary.read_json(self.work / 'evidence/supervision.json'))
        return result, manager_calls, resource_calls, cleaned.call_args, clock.seconds

    def test_empty_completed_worker_waits_for_fresh_terminal_exit_and_retains_observations(self):
        live, end, prior, receipt, failure = self._transition_inputs()
        result, calls, resources, cleaned, _ = self._transition_monitor(
            live, [live, live, end], prior, receipt, failure)
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(len(resources), 2)
        self.assertEqual(result['resource_observation_failure']['process_ids'], [])
        self.assertEqual(result['resource_observation_failure']['reason'], 'cgroup_process_inventory')
        transition = result['terminal_transition']
        self.assertTrue(transition['eligible'])
        self.assertEqual(transition['status'], 'terminal_observed')
        self.assertEqual(len(transition['observations']), 3)
        self.assertTrue(all(row['group']['empty'] for row in transition['observations']))
        self.assertEqual([row['manager_properties']['SubState'] for row in transition['observations']],
                         ['running', 'running', 'exited'])
        self.assertTrue(all(0 < timeout <= 2 for timeout in calls[3:]))
        self.assertEqual(result['terminal_memory']['source'], 'worker_pre_exit_snapshot')
        self.assertEqual(result['observed_cgroup_peak_bytes'], 2000)
        self.assertTrue(cleaned.kwargs['positively_owned'])
        self.assertEqual(cleaned.kwargs['deadline'], 450)

    def test_terminal_wait_requires_all_prerequisites_and_cannot_hide_bad_inventory(self):
        changes = [
            ('incomplete', 'receipt', lambda row: row.update(phase='forward_returned')),
            ('unvalidated', 'receipt', lambda row: row.update(response_validated=False)),
            ('partial_scores', 'receipt', lambda row: row['scorer'].update(valid_scores=2)),
            ('missing_scorer', 'receipt', lambda row: row.update(scorer=None)),
            ('missing_progress', 'receipt', lambda row: row.update(progress=[])),
            ('foreign_snapshot', 'receipt', lambda row: row['terminal_memory'].update(invocation_id='d' * 32)),
            ('missing_snapshot', 'receipt', lambda row: row.pop('terminal_memory')),
            ('snapshot_after_now', 'receipt', lambda row: row['terminal_memory'].update(observed_monotonic_ns=999 * 10 ** 9)),
            ('duplicate', 'failure', lambda row: row.update(process_ids=[42, 42], process_inventory_count=2)),
            ('other_process', 'failure', lambda row: row.update(process_ids=[99], process_inventory_count=1)),
            ('oversized', 'failure', lambda row: row.update(process_ids=list(range(129)), process_inventory_count=129)),
            ('unknown', 'failure', lambda row: row.pop('process_ids')),
            ('oom', 'failure', lambda row: row.update(memory_events={'oom': 1, 'oom_kill': 0})),
            ('memory_limit', 'failure', lambda row: row.update(memory_max_bytes=7 * canary.GIB)),
        ]
        for name, target, change in changes:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                live, end, prior, receipt, failure = self._transition_inputs()
                change(receipt if target == 'receipt' else failure)
                result, _, _, _, _ = self._transition_monitor(live, [end], prior, receipt, failure)
                self.assertEqual(result['status'], 'failed')
                self.assertFalse(result.get('terminal_transition', {}).get('eligible', False))

    def test_terminal_wait_requires_prior_running_and_current_empty_group(self):
        for running, current_empty in ((False, True), (True, False)):
            with self.subTest(running=running), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                live, end, prior, receipt, failure = self._transition_inputs()
                result, _, _, _, _ = self._transition_monitor(
                    live, [end], prior, receipt, failure, running=running, current_empty=current_empty)
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['stop_reason'], 'terminal_transition_group_not_empty' if running
                                 else 'terminal_transition_requires_running')
                self.assertFalse(result['terminal_transition']['eligible'])

    def test_terminal_wait_cannot_pass_a_still_running_manager_or_extend_worker_deadline(self):
        for start, expected in ((103.0, 'terminal_transition_deadline'), (429.5, 'active_worker_deadline')):
            with self.subTest(start=start), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                live, _, prior, receipt, failure = self._transition_inputs()
                result, _, resources, cleaned, stopped = self._transition_monitor(
                    live, [live], prior, receipt, failure, start=start)
                transition = result['terminal_transition']
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['stop_reason'], expected)
                self.assertEqual(transition['stop_reason'], expected)
                self.assertLessEqual(len(transition['observations']), 9)
                self.assertLessEqual(stopped * 10 ** 9, transition['deadline_monotonic_ns'])
                self.assertLessEqual(transition['deadline_monotonic_ns'], 430 * 10 ** 9)
                self.assertLessEqual(transition['deadline_monotonic_ns'] - transition['started_monotonic_ns'],
                                     2 * 10 ** 9)
                self.assertEqual(len(resources), 2)
                self.assertEqual(cleaned.kwargs['deadline'], 450)

    def test_changed_manager_or_completed_receipt_stops_the_terminal_wait(self):
        for change in ('invocation', 'receipt', 'limits'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                live, end, prior, receipt, failure = self._transition_inputs()
                if change == 'invocation':
                    end['InvocationID'] = 'd' * 32
                elif change == 'limits':
                    end['MemoryMax'] = str(7 * canary.GIB)

                def changed_receipt(index):
                    if index == 2 and change == 'receipt':
                        changed = copy.deepcopy(receipt)
                        changed['runtime']['worker_started_monotonic_ns'] += 1
                        canary.write_json(self.work / 'evidence/worker.json', changed)

                result, _, _, cleaned, _ = self._transition_monitor(
                    live, [live, end], prior, receipt, failure, on_refresh=changed_receipt)
                expected = {'invocation': 'service_identity_changed', 'receipt': 'worker_receipt_changed',
                            'limits': 'manager_limits_unverified'}[change]
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['stop_reason'], expected)
                self.assertEqual(result['terminal_transition']['stop_reason'], expected)
                self.assertEqual(len(result['terminal_transition']['observations']), 2)
                self.assertEqual(cleaned.kwargs['positively_owned'], change != 'invocation')

    def test_terminal_wait_still_requires_exit_zero_memory_proof_and_cleanup(self):
        for change in ('exit_status', 'exit_timestamp', 'memory_proof', 'cleanup'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                self.work = Path(directory)
                live, end, prior, receipt, failure = self._transition_inputs()
                if change == 'exit_status':
                    end['ExecMainStatus'] = '1'
                elif change == 'exit_timestamp':
                    end['ExecMainExitTimestampMonotonic'] = '999000000'
                proof = canary.terminal_memory
                if change == 'memory_proof':
                    proof = mock.Mock(side_effect=canary.CanaryError('terminal_memory_limits'))
                with mock.patch.object(canary, 'terminal_memory', side_effect=proof):
                    result, _, _, _, _ = self._transition_monitor(
                        live, [end], prior, receipt, failure, cleanup=change != 'cleanup')
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['stop_reason'], {
                    'exit_status': 'worker_exit_or_receipt_failed', 'exit_timestamp': 'worker_clock_invalid',
                    'memory_proof': 'terminal_memory_limits', 'cleanup': 'cleanup_not_confirmed',
                }[change])

    def test_non_inventory_resource_failures_never_enter_terminal_wait(self):
        live, end, prior, receipt, failure = self._transition_inputs()
        result, calls, _, _, _ = self._transition_monitor(
            live, [end], prior, receipt, failure, reason='kernel_memory_unverified')
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['stop_reason'], 'kernel_memory_unverified')
        self.assertEqual(result['resource_observation_failure']['reason'], 'kernel_memory_unverified')
        self.assertNotIn('terminal_transition', result)
        self.assertEqual(len(calls), 3)

    def test_real_inventory_check_retains_bounded_failed_values_and_stays_fail_closed(self):
        live, _, _, _, _ = self._transition_inputs()
        for process_ids in ([], [42, 42], [99], list(range(1, 131))):
            values = {'memory.max': str(6 * canary.GIB), 'memory.swap.max': '0',
                      'memory.current': '1000', 'memory.peak': '2000', 'memory.oom.group': '1',
                      'pids.max': '128', 'memory.events': 'oom 0\noom_kill 0\n',
                      'cgroup.events': 'populated 0\n', 'cgroup.procs': '\n'.join(map(str, process_ids))}

            def read(path, *args, **kwargs):
                self.assertEqual(path.parent, Path('/sys/fs/cgroup/system.slice') / self.unit)
                return values[path.name]

            diagnostics = {}
            with self.subTest(process_ids=process_ids), \
                    mock.patch.object(Path, 'read_text', autospec=True, side_effect=read), \
                    mock.patch.object(canary.os, 'getuid', return_value=1001):
                with self.assertRaisesRegex(canary.CanaryError, '^cgroup_process_inventory$'):
                    canary.service_memory(self.unit, self.work, 'net:[1]', live, diagnostics=diagnostics)
            self.assertEqual(diagnostics['process_ids'], process_ids[:129])
            self.assertEqual(diagnostics['process_inventory_count'], len(process_ids))
            self.assertEqual(diagnostics['process_inventory_truncated'], len(process_ids) > 129)
            self.assertEqual(diagnostics['cgroup_events'], {'populated': 0})
            self.assertEqual(diagnostics['memory_events'], {'oom': 0, 'oom_kill': 0})
            self.assertFalse(diagnostics['verified'])

    def test_empty_group_observation_records_present_pruned_and_unknown_states(self):
        for populated, process_ids in ((0, []), (1, []), (0, [42])):
            observation = {}
            with self.subTest(populated=populated, process_ids=process_ids), \
                    mock.patch.object(canary, '_counters', return_value={'populated': populated}), \
                    mock.patch.object(Path, 'read_text', return_value='\n'.join(map(str, process_ids))):
                empty = canary.empty_group(self.unit, observation=observation)
            self.assertEqual(empty, populated == 0 and not process_ids)
            self.assertEqual(observation['empty'], empty)
            self.assertEqual(observation['process_ids'], process_ids)
            self.assertFalse(observation['cgroup_missing'])
        for group_exists in (False, True):
            observation = {}
            with self.subTest(group_exists=group_exists), \
                    mock.patch.object(canary, '_counters', side_effect=FileNotFoundError), \
                    mock.patch.object(Path, 'is_dir', return_value=True), \
                    mock.patch.object(Path, 'exists', return_value=group_exists):
                empty = canary.empty_group(self.unit, observation=observation)
            self.assertEqual(empty, not group_exists)
            self.assertEqual(observation['empty'], empty)
            self.assertEqual(observation['cgroup_missing'], not group_exists)
        observation = {}
        with mock.patch.object(canary, '_counters', side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                canary.empty_group(self.unit, observation=observation)
        self.assertFalse(observation['empty'])

    def test_unowned_service_is_never_stopped(self):
        with mock.patch.object(canary, '_run', side_effect=AssertionError('must not stop foreign unit')):
            result = canary.cleanup(self.unit, self.work, {}, positively_owned=False, deadline=1000)
        self.assertFalse(result['confirmed'])

    def test_artifact_manifest_only_selects_owned_small_receipts(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory)
            canary.write_json(evidence / 'summary.json', {'status': 'failed'})
            (evidence / 'model.safetensors').write_bytes(b'unselected fake bytes')
            canary.artifact_manifest(evidence)
            manifest = canary.read_json(evidence / 'manifest.json')
            self.assertEqual([r['name'] for r in manifest['files']], ['summary.json'])
            self.assertEqual(manifest['excluded'], ['model_assets', 'runtime_dependencies'])


class ControllerTests(unittest.TestCase):
    def _partial_receipt(self, receipt):
        receipt.update(runtime={'worker_started_monotonic_ns': 100 * 10 ** 9,
                                'scoring_started_monotonic_ns': None,
                                'scoring_completed_monotonic_ns': None,
                                'active_forward_started_monotonic_ns': None}, progress=[])
        with mock.patch.object(canary.time, 'monotonic_ns', return_value=107 * 10 ** 9):
            for index, phase, second in ((0, 'forward_start', 101), (0, 'forward_complete', 102),
                                         (1, 'forward_start', 103)):
                event = {'phase': phase, 'pair_index': index, 'number': [8, 9, 10][index],
                         'attempted': index, 'completed': index, 'monotonic_ns': second * 10 ** 9}
                if phase == 'forward_start':
                    event['next_attempt'] = index + 1
                else:
                    event.update(attempted=index + 1, completed=index + 1)
                canary.progress_update(receipt, event, [8, 9, 10])
        return receipt

    def test_watchdog_timeout_retains_completed_forward_without_final_scorer_receipt(self):
        contract_root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        contract = {'source': str(contract_root / 'authored-contract')}
        unit = 'qwen-reranker-123-1.service'
        live = {'Id': unit, 'InvocationID': 'b' * 32, 'MainPID': '42',
                'ExecMainStartTimestampMonotonic': '100000000',
                'ActiveState': 'active', 'SubState': 'running'}
        absent = {'LoadState': 'not-found', 'ActiveState': 'inactive'}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work, install, event_path = root / 'work', root / 'install.json', root / 'event.json'
            canary.write_json(install, {})
            canary.write_json(event_path, {})

            def launch(_command, _timeout):
                receipt = canary.read_json(work / 'evidence/worker.json')
                canary.write_json(work / 'evidence/worker.json', self._partial_receipt(receipt))
                return SimpleNamespace(returncode=0)

            with mock.patch.object(canary, 'verify_contract_source', return_value=contract), \
                    mock.patch.object(canary, 'verify_source_checkout', return_value='a' * 40), \
                    mock.patch.dict(canary.os.environ, {'GITHUB_EVENT_PATH': str(event_path)}), \
                    mock.patch.object(canary, 'github_context', return_value={'run_id': '123'}), \
                    mock.patch.object(canary, 'verify_install', return_value={'verified': True}), \
                    mock.patch.object(canary, 'hardware_preflight', return_value={'parent_netns': 'net:[1]'}), \
                    mock.patch.object(canary, 'acquire_assets', return_value={'verified': True}), \
                    mock.patch.object(canary, '_show', side_effect=[absent, live, live]), \
                    mock.patch.object(canary, 'empty_group', return_value=True), \
                    mock.patch.object(canary, 'owned', return_value=True), \
                    mock.patch.object(canary, 'service_command', return_value=['fake-launch']), \
                    mock.patch.object(canary, '_run', side_effect=launch), \
                    mock.patch.object(canary, 'cleanup', return_value={'confirmed': True}) as cleaned, \
                    mock.patch.object(canary.time, 'monotonic_ns', return_value=164 * 10 ** 9):
                summary = canary.run_canary(work, install, Path(contract['source']))
            cleaned.assert_called_once()
            self.assertEqual(summary['status'], 'failed')
            self.assertEqual(summary['stop_reason'], 'forward_deadline')
            self.assertTrue(summary['cleanup_confirmed'])
            self.assertTrue(summary['actual_native_observed'])
            self.assertEqual(summary['execution_observation_source'], 'validated_progress')
            self.assertEqual(summary['completed_forwards_lower_bound'], 1)
            self.assertEqual(summary['forward_attempt_ceiling'], 2)
            for name in ('attempted_forwards', 'completed_forwards', 'valid_scores'):
                self.assertIsNone(summary[name])
            self.assertFalse(summary['paired_evaluation'])
            self.assertFalse(summary['promotion_authorized'])
            self.assertFalse((work / 'evidence/response.json').exists())
            self.assertEqual(canary.read_json(work / 'evidence/summary.json'), summary)

    def test_scorer_counts_take_precedence_but_progress_is_validated(self):
        _, _, prepared = canary.load_inputs()
        reservation = {'condition_sha256': canary.CONDITION_SHA256,
                       'request_sha256': prepared['request_sha256'], 'unit': 'qwen-reranker-123-1.service',
                       'source_sha': 'a' * 40, 'parent_netns': 'net:[1]'}
        receipt = self._partial_receipt(dict(reservation))
        receipt['scorer'] = {'attempted': 2, 'completed': 1, 'valid_scores': 1,
                             'request_sha256': prepared['request_sha256']}
        with mock.patch.object(canary.time, 'monotonic_ns', return_value=164 * 10 ** 9):
            observed = canary.execution_observation(receipt, reservation, prepared)
            self.assertEqual(observed['execution_observation_source'], 'scorer_receipt')
            self.assertEqual(observed['attempted_forwards'], 2)
            self.assertEqual(observed['completed_forwards'], 1)
            self.assertEqual(observed['valid_scores'], 1)
            changed = copy.deepcopy(receipt)
            changed['progress'][1]['number'] = 99
            with self.assertRaisesRegex(canary.CanaryError, '^progress_candidate$'):
                canary.execution_observation(changed, reservation, prepared)
            changed = copy.deepcopy(receipt)
            changed['request_sha256'] = 'c' * 64
            with self.assertRaisesRegex(canary.CanaryError, '^worker_receipt_binding$'):
                canary.execution_observation(changed, reservation, prepared)
            pending_only = copy.deepcopy(receipt)
            pending_only.pop('scorer')
            pending_only['progress'] = pending_only['progress'][:1]
            pending_only['forward_attempt_ceiling'] = 1
            pending_only['runtime']['active_forward_started_monotonic_ns'] = 101 * 10 ** 9
            observed = canary.execution_observation(pending_only, reservation, prepared)
            self.assertFalse(observed['actual_native_observed'])
            self.assertEqual(observed['forward_attempt_ceiling'], 1)
            self.assertEqual(observed['completed_forwards_lower_bound'], 0)
            self.assertIsNone(observed['attempted_forwards'])

    def test_rejected_late_start_preserves_accepted_prefix_and_scorer_counts(self):
        _, _, prepared = canary.load_inputs()
        reservation = {'condition_sha256': canary.CONDITION_SHA256,
                       'request_sha256': prepared['request_sha256'], 'unit': 'qwen-reranker-123-1.service',
                       'source_sha': 'a' * 40, 'parent_netns': 'net:[1]'}
        receipt = self._partial_receipt(dict(reservation))
        receipt['progress'] = receipt['progress'][:2]
        receipt['runtime']['active_forward_started_monotonic_ns'] = None
        receipt.update(phase='forward_returned', forward_attempt_ceiling=1)
        accepted = copy.deepcopy(receipt)
        rejected = {'phase': 'forward_start', 'pair_index': 1, 'number': 9,
                    'attempted': 1, 'completed': 1, 'next_attempt': 2, 'monotonic_ns': 281 * 10 ** 9}
        with mock.patch.object(canary.time, 'monotonic_ns', return_value=281 * 10 ** 9):
            with self.assertRaisesRegex(canary.CanaryError, '^scoring_deadline$'):
                canary.progress_update(receipt, rejected, [8, 9, 10])
        self.assertEqual(receipt, accepted)
        receipt['scorer'] = {'status': 'failed', 'attempted': 1, 'completed': 1, 'valid_scores': 1,
                             'request_sha256': prepared['request_sha256']}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'worker.json'
            canary.write_json(path, receipt)
            with mock.patch.object(canary.time, 'monotonic_ns', return_value=282 * 10 ** 9):
                observed = canary.execution_observation(canary.read_json(path), reservation, prepared)
        self.assertTrue(observed['actual_native_observed'])
        self.assertEqual(observed['execution_observation_source'], 'scorer_receipt')
        self.assertEqual(observed['completed_forwards_lower_bound'], 1)
        self.assertEqual(observed['forward_attempt_ceiling'], 1)
        self.assertEqual(observed['attempted_forwards'], 1)
        self.assertEqual(observed['completed_forwards'], 1)
        self.assertEqual(observed['valid_scores'], 1)


class WorkerTests(unittest.TestCase):
    def test_fake_worker_keeps_typed_response_separate_and_preserves_partial_failure(self):
        import issue_reranker_native as native
        condition, _, prepared = canary.load_inputs()
        contract_root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        contract = {'source': str(contract_root / 'authored-contract'), 'commit': canary.CONTRACT_COMMIT,
                    'tree': canary.CONTRACT_TREE, 'package_sha256': canary.CONTRACT_PACKAGE_SHA256}
        reservation = {'condition_sha256': canary.CONDITION_SHA256, 'request_sha256': prepared['request_sha256'],
                       'unit': 'qwen-reranker-123-1.service', 'source_sha': 'a' * 40,
                       'parent_netns': 'net:[1]', 'contract_source': contract['source'], 'contract': contract}

        def fake_scorer(_prepared, _directory, *, runtime_condition, progress):
            self.assertEqual(runtime_condition, condition['runtime_condition'])
            for index, number in enumerate((8, 9, 10)):
                progress({'phase': 'forward_start', 'pair_index': index, 'number': number,
                          'attempted': index, 'completed': index, 'next_attempt': index + 1,
                          'monotonic_ns': canary.time.monotonic_ns()})
                if failure:
                    raise native.NativeRerankerError('fake_forward_error',
                                                     {'status': 'failed', 'attempted': 1,
                                                      'completed': 0, 'valid_scores': 0})
                progress({'phase': 'forward_complete', 'pair_index': index, 'number': number,
                          'attempted': index + 1, 'completed': index + 1,
                          'monotonic_ns': canary.time.monotonic_ns()})
            request = _prepared['request']
            response = {'schema_version': 1, 'request_sha256': _prepared['request_sha256'],
                        'model_id': request['model_id'], 'revision': request['revision'],
                        'score_kind': request['score_kind'],
                        'scores': [{'number': number, 'score': str(index)}
                                   for index, number in enumerate((8, 9, 10))]}
            return {'response': response, 'receipt': {'status': 'passed', 'phase': 'complete',
                    'attempted': 3, 'completed': 3, 'valid_scores': 3,
                    'model_loaded': True, 'tokenization_verified': True,
                    'request_sha256': _prepared['request_sha256']}}

        for failure in (False, True):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                evidence = work / 'evidence'
                evidence.mkdir()
                canary.write_json(evidence / 'reservation.json', reservation)
                canary.write_json(evidence / 'worker.json', {
                    **{k: reservation[k] for k in ('condition_sha256', 'request_sha256', 'unit',
                                                   'source_sha', 'parent_netns')},
                    **canary.FALSE_CLAIMS})
                canary.write_json(evidence / 'install-report.json', {})
                with mock.patch.object(canary, 'verify_contract_source', return_value=contract), \
                        mock.patch.object(canary, 'verify_install', return_value={'verified': True}), \
                        mock.patch.object(canary, 'verify_source_checkout', return_value='a' * 40), \
                        mock.patch.object(canary, 'service_memory', return_value={
                            'verified': True, 'main_pid': canary.os.getpid(), 'memory_peak_bytes': 1024}), \
                        mock.patch.object(native, 'score_prepared', side_effect=fake_scorer):
                    code = canary.worker(work)
                receipt = canary.read_json(evidence / 'worker.json')
                self.assertFalse(receipt['paired_evaluation'])
                self.assertFalse(receipt['independent_labels_verified'])
                if failure:
                    self.assertEqual(code, 2)
                    self.assertEqual(receipt['phase'], 'worker_failed')
                    self.assertEqual(receipt['scorer']['attempted'], 1)
                    self.assertEqual(receipt['scorer']['completed'], 0)
                    self.assertFalse((evidence / 'response.json').exists())
                else:
                    self.assertEqual(code, 0)
                    self.assertEqual(receipt['phase'], 'worker_complete')
                    response = canary.read_json(evidence / 'response.json')
                    self.assertEqual(set(response), {'schema_version', 'request_sha256', 'model_id',
                                                     'revision', 'score_kind', 'scores'})
                    self.assertEqual(receipt['response_sha256'], canary.file_sha256(evidence / 'response.json'))
                    replay = canary.read_json(evidence / 'consumer-replay.json')
                    self.assertEqual(replay['rank_diagnostic'], 'rank_disagrees')
                    self.assertEqual(replay['response_sha256'], canary.file_sha256(evidence / 'response.json'))


if __name__ == '__main__':
    unittest.main()
