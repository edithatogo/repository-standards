"""Hosted integration boundaries using public fixtures and the real local queue."""

import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qsl, unquote

import yaml

import merge_conflict_github as runtime
from merge_conflict_controller import ControllerError, digest
from public_ci_failure_intake import get_public
import test_merge_conflict_github as queue_fixtures
from test_queue_continuation_publication import LocalGitAPI


REVISION = 'b' * 40
CONTEXT = {'source_revision': REVISION, 'run_id': 19, 'run_attempt': 1,
           'event': 'workflow_dispatch', 'required_reader_revision': runtime.CONTINUATION_READER_REVISION}
ROOT = Path(__file__).resolve().parents[1]


class QueueAPI:
    def __init__(self, local, public=None):
        self.local, self.calls, self.source = local, 0, REVISION
        self.public = public or PublicMetadata()

    def request(self, method, path, payload=None):
        self.calls += 1
        if method == 'GET' and path == '/repos/' + runtime.CENTRAL + '/git/ref/heads/main':
            return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': self.source}}
        route, _, encoded = path.partition('?')
        if method == 'GET' and (route == '/repos/' + runtime.CENTRAL
                or route.endswith(('/branches', '/pulls', '/actions/runs'))
                or ('/git/ref/heads/' in route and not route.endswith(runtime.STATE_BRANCH))):
            query = {key: int(value) if key in ('page', 'per_page') else value
                     for key, value in parse_qsl(encoded)}
            return self.public.get(route, token='', **query)
        return self.local.request(method, path, payload)


class PublicMetadata:
    def __init__(self):
        self.calls = []
        self.private = False
        self.fail_runs = False
        self.metadata_reads = 0
        self.collection_error = None
        self.branches = [{'name': 'main', 'commit': {'sha': REVISION}}] + [
            {'name': f'branch-{number:02d}', 'commit': {'sha': f'{number + 1:040x}'}}
            for number in range(12)]

    def get(self, path, *, token=None, **query):
        if token != '' or not path.startswith('/repos/' + runtime.CENTRAL):
            raise AssertionError('anonymous_central_reads_required')
        self.calls.append((path, query))
        if path == '/repos/' + runtime.CENTRAL:
            self.metadata_reads += 1
            if self.metadata_reads == 2 and self.collection_error is not None:
                raise self.collection_error
            return {'id': 1318044577, 'full_name': runtime.CENTRAL,
                    'owner': {'login': 'edithatogo'}, 'visibility': 'public',
                    'private': self.private, 'archived': False, 'disabled': False,
                    'fork': False, 'default_branch': 'main'}
        if path.endswith('/branches'):
            return copy.deepcopy(self.branches)
        if path.endswith('/pulls'):
            return []
        if '/git/ref/heads/' in path:
            ref = unquote(path.split('/git/ref/heads/', 1)[1])
            sha = next(row['commit']['sha'] for row in self.branches if row['name'] == ref)
            return {'ref': 'refs/heads/' + ref, 'object': {'type': 'commit', 'sha': sha}}
        if path.endswith('/actions/runs'):
            if self.fail_runs:
                raise runtime.TransportError('api_rate_limited', 403)
            return {'total_count': 0, 'workflow_runs': []}
        raise AssertionError('unexpected_public_endpoint')


class CentralContinuationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.initial = queue_fixtures.QueueTests().state()
        self.local = LocalGitAPI(self.root / 'metadata.git', self.initial)
        self.public = PublicMetadata()
        self.counter = 0

    def run_pilot(self, *, flags=(), context=CONTEXT, expected=None, api=None):
        self.counter += 1
        output = self.root / str(self.counter)
        argv = ['--public-owner', 'edithatogo', '--persist-public-queue', '--prepare-limit', '0',
                '--publish-central-ci-continuation', '--expected-queue-head', expected or self.local.head(),
                '--output', str(output), *flags]
        with patch.object(runtime, 'continuation_context', return_value=context), \
                patch.object(runtime, 'API', return_value=api or QueueAPI(self.local, self.public)), \
                patch('public_ci_failure_intake.get_public', side_effect=AssertionError('no_transport_fallback')), \
                patch.object(runtime, 'prepare', side_effect=AssertionError('no_preparation')), \
                patch.object(runtime, 'discover', side_effect=AssertionError('no_second_discovery')), \
                contextlib.redirect_stdout(io.StringIO()):
            code = runtime.main(argv)
        path = output / 'continuation.json'
        return code, json.loads(path.read_text()) if path.exists() else {}

    def test_two_independent_loads_resume_and_preserve_conflict_history(self):
        first_head = self.local.head()
        code, first = self.run_pilot()
        self.assertEqual(code, 0)
        self.assertTrue(first['metadata_persistence_verified'])
        self.assertFalse(first['replay']['changed'])
        self.assertEqual(first['publication']['parent_queue_commit'], first_head)
        self.assertEqual(self.local.state()['items'], self.initial['items'])
        with patch.object(runtime, 'continuation_context', return_value=CONTEXT):
            readback = runtime.verify_continuation_receipt(first, QueueAPI(self.local))
        self.assertTrue(readback['metadata_readback_verified'])
        code, second = self.run_pilot(context={**CONTEXT, 'run_id': 20})
        self.assertEqual(code, 0)
        self.assertEqual(second['expected_queue_head'], first['publication']['queue_commit'])
        self.assertEqual(second['input_continuation_sha256'], first['publication']['continuation_sha256'])
        self.assertEqual(second['intake']['continuation_status'], 'resumed')
        def attempted(receipt):
            return {row['ref'] for row in receipt['intake']['subjects']
                    if row['state'] != 'deferred_budget'}
        self.assertEqual(attempted(first) | attempted(second), {row['name'] for row in self.public.branches})
        self.assertNotEqual(second['intake']['continuation_last_attempted'],
                            first['intake']['continuation_last_attempted'])
        self.assertEqual(second['items_sha256'], digest(self.initial['items']))
        self.assertLessEqual(first['public_api_requests'], 32)
        self.assertLessEqual(second['public_api_requests'], 32)
        for receipt in (first, second, readback):
            self.assertFalse(receipt['repair_verified'])
            self.assertFalse(receipt['merge_authorized'])
            self.assertFalse(receipt['all_checks_green_verified'])

    def test_stale_expected_queue_is_denied_before_collection_or_mutation(self):
        code, receipt = self.run_pilot(expected='f' * 40)
        self.assertEqual(code, 2)
        self.assertEqual(receipt['error'], 'queue_concurrent_update')
        self.assertFalse(any(path.endswith(('/branches', '/pulls', '/actions/runs'))
                             for path, _ in self.public.calls))
        self.assertFalse(any(method != 'GET' for method, _, _ in self.local.calls))

    def test_source_ref_drift_and_scope_mismatch_never_publish(self):
        api = QueueAPI(self.local)
        api.source = 'e' * 40
        code, receipt = self.run_pilot(api=api)
        self.assertEqual(code, 2)
        self.assertEqual(receipt['error'], 'continuation_source_changed')
        for flags in (['--prepare-limit', '1'], ['--public-owner', 'other'], ['--isolate-complete-targets']):
            with self.subTest(flags=flags):
                code, _ = self.run_pilot(flags=flags)
                self.assertEqual(code, 2)
        self.assertFalse(any(method != 'GET' for method, _, _ in self.local.calls))

    def test_private_target_and_provider_failure_never_become_green(self):
        self.public.private = True
        code, receipt = self.run_pilot()
        self.assertEqual(code, 2)
        self.assertEqual(receipt['error'], 'public_queue_required')
        self.assertFalse(any(method != 'GET' for method, _, _ in self.local.calls))
        self.public.private = False
        self.public.fail_runs = True
        code, receipt = self.run_pilot()
        # The commissioning mode must establish actual native read capability,
        # even when the collector can propose a held-read scheduling cursor.
        self.assertEqual(code, 2)
        self.assertEqual(receipt['error'], 'continuation_public_read_qualification_held')
        self.assertFalse(receipt['public_read_qualified'])
        self.assertEqual(receipt['first_public_read_failure'],
                         {'stage': 'run_inventory', 'kind': 'provider_refused', 'http_status': 403})
        self.assertFalse(any(method != 'GET' for method, _, _ in self.local.calls))
        self.assertFalse(receipt['coverage_complete'])
        self.assertFalse(receipt['intake']['run_history_complete'])
        self.assertTrue(any(row['state'] == 'held_run_coverage' for row in receipt['intake']['subjects']))

    def test_first_collection_failure_keeps_sanitized_kind_and_actual_count(self):
        for error, kind, status in (
                (runtime.TransportError('api_rate_limited', 403), 'provider_refused', 403),
                (URLError('untrusted diagnostic sentinel'), 'transport_unavailable', None),
                (ValueError('untrusted diagnostic sentinel'), 'invalid_response', None)):
            with self.subTest(kind=kind):
                self.public = PublicMetadata()
                self.public.collection_error = error
                code, receipt = self.run_pilot()
                self.assertEqual(code, 2)
                self.assertEqual(receipt['public_api_requests'], 1)
                self.assertEqual(receipt['public_transport_requests'], 1)
                self.assertEqual(receipt['metadata_api_requests'], 6)
                self.assertEqual(receipt['total_api_requests'], 7)
                self.assertEqual(receipt['first_public_read_failure'],
                                 {'stage': 'repository_metadata', 'kind': kind, 'http_status': status})
                self.assertNotIn('untrusted diagnostic sentinel', json.dumps(receipt))
                self.assertFalse(receipt['metadata_persistence_verified'])
        self.assertFalse(any(method != 'GET' for method, _, _ in self.local.calls))

    def test_transport_attempts_are_distinct_from_collector_calls(self):
        class RetriedAPI(QueueAPI):
            def request(self, method, path, payload=None):
                if '/actions/runs?' in path:
                    self.calls += 2
                return super().request(method, path, payload)
        code, receipt = self.run_pilot(api=RetriedAPI(self.local, self.public))
        self.assertEqual(code, 0)
        self.assertGreater(receipt['public_transport_requests'], receipt['public_api_requests'])
        self.assertEqual(receipt['total_api_requests'],
                         receipt['metadata_api_requests'] + receipt['public_transport_requests'])
        self.assertTrue(receipt['public_read_qualified'])

    def test_malformed_actions_response_never_qualifies_or_publishes(self):
        responses = (
            {'total_count': 0, 'workflow_runs': 'not-an-inventory'},
            {'total_count': True, 'workflow_runs': []},
            {'total_count': 0, 'workflow_runs': [{'id': 1}]},
            {'total_count': 1, 'workflow_runs': [{}]},
            {'total_count': 2, 'workflow_runs': [{'id': 1}, {'id': 1}]},
        )
        for response in responses:
            with self.subTest(response=response):
                class MalformedAPI(QueueAPI):
                    def request(self, method, path, payload=None):
                        if '/actions/runs?' in path:
                            self.calls += 1
                            return response
                        return super().request(method, path, payload)
                head = self.local.head()
                code, receipt = self.run_pilot(api=MalformedAPI(self.local, self.public))
                self.assertEqual(code, 2)
                self.assertEqual(receipt['public_actions_reads'], 0)
                self.assertFalse(receipt['public_read_qualified'])
                self.assertFalse(receipt['metadata_persistence_verified'])
                self.assertEqual(receipt['first_public_read_failure'],
                                 {'stage': 'run_inventory', 'kind': 'invalid_response', 'http_status': None})
                self.assertEqual(self.local.head(), head)
        self.assertFalse(any(method != 'GET' for method, _, _ in self.local.calls))

    def test_valid_capped_actions_pages_can_persist_without_coverage_claim(self):
        class CappedAPI(QueueAPI):
            def request(self, method, path, payload=None):
                if '/actions/runs?' in path:
                    self.calls += 1
                    query = dict(parse_qsl(path.partition('?')[2]))
                    first = (int(query['page']) - 1) * 100 + 1
                    # Valid page identities are sufficient for reading; the
                    # collector separately admits exact run/head/event evidence.
                    return {'total_count': 1000, 'workflow_runs': [
                        {'id': number} for number in range(first, first + 100)]}
                return super().request(method, path, payload)
        code, receipt = self.run_pilot(api=CappedAPI(self.local, self.public))
        self.assertEqual(code, 0)
        self.assertTrue(receipt['public_read_qualified'])
        self.assertTrue(receipt['metadata_persistence_verified'])
        self.assertTrue(any(row['state'] == 'capped'
                            for row in receipt['intake']['coverage']['current_heads'].values()))
        self.assertFalse(receipt['coverage_complete'])
        self.assertFalse(receipt['intake']['run_history_complete'])
        self.assertFalse(receipt['repair_verified'])

    def test_current_queue_drift_invalidates_fresh_readback(self):
        code, receipt = self.run_pilot()
        self.assertEqual(code, 0)
        self.local.seed(self.local.state())
        with patch.object(runtime, 'continuation_context', return_value=CONTEXT), \
                self.assertRaisesRegex(ControllerError, 'continuation_readback_mismatch'):
            runtime.verify_continuation_receipt(receipt, QueueAPI(self.local))

    def test_source_identity_change_is_held_without_reset(self):
        self.assertEqual(self.run_pilot()[0], 0)
        state = self.local.state()
        state['continuation']['collector_sha256'] = 'f' * 64
        self.local.seed(state)
        head = self.local.head()
        code, receipt = self.run_pilot()
        self.assertEqual(code, 2)
        self.assertEqual(receipt['intake']['continuation_status'], 'restart_identity_changed')
        self.assertEqual(self.local.head(), head)

    def test_self_observed_queue_drift_does_not_inherit_stable_refs(self):
        # Our own changing branch remains inventoried and explicitly held.
        self.public.branches = self.public.branches[:9] + [
            {'name': runtime.STATE_BRANCH, 'commit': {'sha': self.local.head()}}] + self.public.branches[9:]
        code, first = self.run_pilot()
        self.assertEqual(code, 0)
        row = next(row for row in self.public.branches if row['name'] == runtime.STATE_BRANCH)
        row['commit']['sha'] = self.local.head()
        code, second = self.run_pilot(context={**CONTEXT, 'run_id': 20})
        self.assertEqual(code, 0)
        self.assertEqual(second['intake']['continuation_status'], 'restart_inventory_changed')
        metadata = next(row for row in second['intake']['subjects'] if row['ref'] == runtime.STATE_BRANCH)
        self.assertEqual(metadata['state'], 'held_metadata_ref')
        self.assertEqual(metadata['hold_reason'], 'controller_state_branch')
        self.assertNotEqual(second['intake']['continuation_last_attempted']['ref'], runtime.STATE_BRANCH)
        def attempted(receipt):
            return {row['ref'] for row in receipt['intake']['subjects']
                    if row['state'] not in ('deferred_budget', 'held_metadata_ref')}
        self.assertEqual(attempted(first) | attempted(second),
                         {row['name'] for row in self.public.branches if row['name'] != runtime.STATE_BRANCH})
        self.assertFalse(second['coverage_complete'])
        self.assertFalse(second['repair_verified'])


class HostedContextTests(unittest.TestCase):
    def environment(self):
        return {'GITHUB_REPOSITORY': runtime.CENTRAL, 'GITHUB_REPOSITORY_ID': '1318044577',
                'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_SHA': REVISION, 'GITHUB_RUN_ID': '19',
                'GITHUB_WORKFLOW_REF': runtime.CENTRAL
                + '/.github/workflows/estate-merge-conflicts.yml@refs/heads/main'}

    def test_wrong_event_ref_repository_attempt_and_workflow_refuse_before_git(self):
        for key, value in [('GITHUB_EVENT_NAME', 'schedule'), ('GITHUB_EVENT_NAME', 'push'),
                           ('GITHUB_EVENT_NAME', 'pull_request_target'), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('GITHUB_REPOSITORY', 'edithatogo/fyi-cli'), ('GITHUB_REPOSITORY_ID', '1'),
                           ('GITHUB_REF', 'refs/heads/candidate'), ('GITHUB_WORKFLOW_REF', 'other')]:
            with self.subTest(key=key, value=value), \
                    patch.dict(os.environ, {**self.environment(), key: value}, clear=True), \
                    patch.object(runtime.subprocess, 'run', side_effect=AssertionError('not admitted')), \
                    self.assertRaisesRegex(ControllerError, 'continuation_execution_context_refused'):
                runtime.continuation_context()

    def test_actual_checkout_ancestry_and_clean_helpers_are_required(self):
        good = SimpleNamespace(returncode=0, stdout=(REVISION + '\n').encode())
        bad = SimpleNamespace(returncode=1, stdout=b'')
        cases = [([bad], 'continuation_source_unbound'),
                 ([good, bad], 'continuation_reader_floor_unqualified'),
                 ([good, good, bad], 'continuation_source_unbound')]
        for responses, reason in cases:
            with self.subTest(reason=reason), patch.dict(os.environ, self.environment(), clear=True), \
                    patch.object(runtime.subprocess, 'run', side_effect=responses), \
                    self.assertRaisesRegex(ControllerError, reason):
                runtime.continuation_context()

    def test_anonymous_transport_never_copies_queue_token(self):
        response = contextlib.nullcontext(io.BytesIO(b'{}'))
        opener = SimpleNamespace(open=lambda request, timeout: self.capture(request, response))
        with patch.dict(os.environ, {'GH_TOKEN': 'fixture-secret-not-a-credential'}), \
                patch('public_ci_failure_intake.build_opener', return_value=opener):
            self.assertEqual(get_public('/repos/' + runtime.CENTRAL, token=''), {})
        self.assertFalse(self.request.has_header('Authorization'))

    def capture(self, request, response):
        self.request = request
        return response

    def test_workflow_keeps_existing_schedule_permissions_and_excludes_other_writes(self):
        workflow = yaml.load((ROOT / '.github/workflows/estate-merge-conflicts.yml').read_text(),
                             Loader=yaml.BaseLoader)
        self.assertEqual(workflow['on']['schedule'], [{'cron': '41 */6 * * *'}])
        self.assertEqual(workflow['concurrency']['group'], "${{ inputs.mode == 'ci_diagnosis' && 'ci-diagnosis-preflight' || 'estate-merge-conflict-reconciliation' }}")
        self.assertEqual(workflow['on']['workflow_dispatch']['inputs']['mode']['default'], 'reconcile')
        for name in ('public-estate', 'completion', 'completion-publish'):
            self.assertIn("inputs.mode != 'public_ci_continuation'", workflow['jobs'][name]['if'])
        job = workflow['jobs']['public-ci-continuation']
        self.assertEqual(job['permissions'], workflow['jobs']['public-estate']['permissions'])
        self.assertIn("github.event_name == 'workflow_dispatch'", job['if'])
        self.assertIn('github.run_attempt == 1', job['if'])
        self.assertNotIn('secrets.', json.dumps(job))
        checkout = job['steps'][0]['with']
        self.assertEqual(checkout, {'ref': '${{ github.sha }}', 'fetch-depth': '0',
                                    'persist-credentials': 'false'})


if __name__ == '__main__':
    unittest.main()
