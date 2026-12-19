import unittest
import contextlib
import io
import json
import os
import sys
import urllib.error
from types import SimpleNamespace
from unittest.mock import patch
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import yaml

from _github_api import GitHubAPIError
from maintenance_ci_recovery import ROOT, REPOSITORY, REPOSITORY_ID, WORKFLOWS, recover, main

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
REVISION = 'a' * 40
RUN = 123


class Provider:
    def __init__(self):
        identity = {'id': REPOSITORY_ID, 'full_name': REPOSITORY}
        workflow_id = next(iter(WORKFLOWS))
        self.run = {'id': RUN, 'workflow_id': workflow_id, 'path': next(iter(WORKFLOWS[workflow_id])),
                    'repository': identity, 'head_repository': identity, 'head_sha': REVISION,
                    'head_branch': 'main', 'event': 'schedule', 'status': 'completed',
                    'conclusion': 'startup_failure', 'run_attempt': 1,
                    'updated_at': '2026-12-04T11:55:00Z'}
        self.jobs = {'total_count': 0, 'jobs': []}
        self.head = REVISION
        self.pin = True
        self.posts = []
        self.reads = 0
        self.change = False
        self.lose_response = False

    def get(self, path):
        if path == ROOT + '/git/ref/heads/main':
            return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': self.head}}
        if path == ROOT + f'/actions/runs/{RUN}':
            self.reads += 1
            if self.change and self.reads == 2:
                self.run['run_attempt'] = 2
            return deepcopy(self.run)
        if path == ROOT + f'/actions/runs/{RUN}/attempts/1/jobs?per_page=1':
            return self.jobs
        for paths in WORKFLOWS.values():
            for name, sha in paths.items():
                if path == ROOT + '/contents/' + name + '?ref=' + REVISION:
                    return {'type': 'file', 'path': name, 'sha': sha if self.pin else 'b' * 40}
        raise AssertionError(path)

    def post(self, run_id):
        self.posts.append(run_id)
        self.run.update(run_attempt=2, status='queued', conclusion=None)
        if self.lose_response:
            raise ValueError('untrusted provider text')

    def recover(self, **kwargs):
        return recover(self.get, self.post, run_id=RUN, revision=REVISION, now=NOW,
                       **({'apply': True, 'expected_attempt': 1} | kwargs))


class RecoveryTests(unittest.TestCase):
    def test_startup_failure_with_no_jobs_requests_one_retry_and_observes_attempt(self):
        p = Provider()
        receipt = p.recover()
        self.assertEqual(receipt['outcome'], 'retry_observed')
        self.assertEqual(p.posts, [RUN])
        self.assertFalse(receipt['repair_verified'])
        self.assertFalse(receipt['source_write_authorized'])
        self.assertEqual(p.recover(expected_attempt=2)['outcome'], 'waiting')
        self.assertEqual(p.posts, [RUN])

    def test_held_inputs_never_retry(self):
        for field, value in [('event', 'pull_request_target'), ('event', 'workflow_run'),
                             ('head_sha', 'b' * 40), ('head_branch', 'feature'),
                             ('head_repository', {'id': 1}), ('workflow_id', 99),
                             ('path', '.github/workflows/unreviewed.yml'), ('id', True),
                             ('run_attempt', True), ('conclusion', 'failure'),
                             ('conclusion', 'cancelled'), ('updated_at', '2026-12-03T12:00:00Z')]:
            with self.subTest(field=field, value=value):
                p = Provider()
                p.run[field] = value
                self.assertTrue(p.recover()['outcome'].startswith('held'))
                self.assertEqual(p.posts, [])

    def test_incomplete_jobs_stale_main_and_changed_workflow_are_held(self):
        for field, value in [('jobs', {'total_count': 1, 'jobs': []}),
                             ('jobs', {'total_count': 1, 'jobs': [{'id': 456}]}),
                             ('head', 'b' * 40), ('pin', False)]:
            with self.subTest(field=field):
                p = Provider()
                setattr(p, field, value)
                self.assertTrue(p.recover()['outcome'].startswith('held'))
                self.assertEqual(p.posts, [])

    def test_observation_only_and_changed_attempt_do_not_write(self):
        p = Provider()
        self.assertEqual(p.recover(apply=False)['outcome'], 'eligible_observe_only')
        self.assertEqual(p.posts, [])
        p = Provider()
        p.change = True
        self.assertEqual(p.recover()['outcome'], 'held_state_changed')
        self.assertEqual(p.posts, [])

    def test_lost_response_is_reconciled_without_resending(self):
        p = Provider()
        p.lose_response = True
        receipt = p.recover()
        self.assertEqual(receipt['outcome'], 'retry_observed')
        self.assertFalse(receipt['request_acknowledged'])
        self.assertNotIn('untrusted provider text', str(receipt))
        self.assertEqual(p.posts, [RUN])

    def test_unknown_mutation_readback_is_held_without_retry(self):
        p = Provider()
        def unavailable(run_id):
            p.posts.append(run_id)
            raise ValueError('ambiguous response')
        p.post = unavailable
        receipt = p.recover()
        self.assertEqual(receipt['outcome'], 'held_retry_readback')
        self.assertEqual(p.posts, [RUN])
        self.assertTrue(receipt['request_attempted'])
        self.assertFalse(receipt['request_acknowledged'])

    def test_invalid_context_receipt_keeps_core_fields(self):
        with patch.dict(sys.modules, {'merge_conflict_github': SimpleNamespace(API=None)}), \
                patch.dict(os.environ, {'GITHUB_REPOSITORY': 'unapproved/repository'}, clear=True), \
                contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(), 2)
        report = json.loads(stream.getvalue())
        self.assertEqual(report['scope'], 'central_ci_startup_recovery')
        self.assertEqual(report['outcome'], 'held_invalid_context')
        self.assertIs(report['request_acknowledged'], False)
        self.assertIs(report['request_attempted'], False)

    def test_completed_retry_is_reported_without_claiming_attribution(self):
        for conclusion, outcome in [('success', 'successful_run_observed'), ('failure', 'held_retry_budget')]:
            with self.subTest(conclusion=conclusion):
                p = Provider()
                p.run.update(run_attempt=2, conclusion=conclusion)
                receipt = p.recover(expected_attempt=2)
                self.assertEqual(receipt['outcome'], outcome)
                self.assertFalse(receipt['repair_verified'])
                self.assertEqual(p.posts, [])

    def test_recover_handles_github_api_error_fail_closed(self):
        p = Provider()
        p.get = lambda _path: (_ for _ in ()).throw(GitHubAPIError('untrusted diagnostic', status=503))
        receipt = p.recover()
        self.assertEqual(receipt['outcome'], 'held_provider_unavailable')
        self.assertNotIn('untrusted diagnostic', str(receipt))
        self.assertFalse(receipt['request_attempted'])

        p = Provider()
        def post_api_error(run_id):
            p.posts.append(run_id)
            p.run.update(run_attempt=2, status='queued', conclusion=None)
            raise GitHubAPIError('ambiguous gateway text', status=503)
        p.post = post_api_error
        receipt = p.recover()
        self.assertEqual(receipt['outcome'], 'retry_observed')
        self.assertFalse(receipt['request_acknowledged'])
        self.assertNotIn('ambiguous gateway text', str(receipt))
        self.assertEqual(p.posts, [RUN])

    def test_main_rerun_post_never_retries_on_transient_errors_and_requires_201(self):
        class _FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 4, 12, 0, tzinfo=UTC)
        env = {
            'GITHUB_REPOSITORY': REPOSITORY,
            'GITHUB_REPOSITORY_ID': str(REPOSITORY_ID),
            'GITHUB_REF': 'refs/heads/main',
            'GITHUB_EVENT_NAME': 'workflow_run',
            'GITHUB_RUN_ATTEMPT': '1',
            'GITHUB_SHA': REVISION,
            'TARGET_RUN_ID': str(RUN),
            'TARGET_ATTEMPT': '1',
            'RETRY_ENABLED': 'true',
            'GH_TOKEN': 'dummy-tok',
        }

        class _Resp:
            def __init__(self, status, body=b''):
                self.status = status
                self._body = body
                self.headers = {}

            def read(self, _n=-1):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        cases = [
            ('http_503', lambda url: urllib.error.HTTPError(url, 503, 'Unavailable', {}, io.BytesIO(b'')), False, 'held_retry_readback', 2),
            ('http_429', lambda url: urllib.error.HTTPError(url, 429, 'Too Many', {'Retry-After': '1'}, io.BytesIO(b'')), False, 'held_retry_readback', 2),
            ('timeout', lambda _url: TimeoutError('timed out'), False, 'held_retry_readback', 2),
            ('http_200', lambda _url: _Resp(200, b'{}'), False, 'held_retry_readback', 2),
            ('http_201', lambda _url: _Resp(201, b''), True, 'retry_observed', 0),
        ]

        for label, post_behavior, expected_ack, expected_outcome, expected_rc in cases:
            with self.subTest(case=label):
                p = Provider()
                post_calls = []

                def open_req(req, timeout=20):
                    url = req.full_url
                    method = req.get_method()
                    if method == 'POST':
                        post_calls.append(url)
                        outcome = post_behavior(url)
                        if isinstance(outcome, BaseException):
                            raise outcome
                        if outcome.status == 201:
                            p.run.update(run_attempt=2, status='queued', conclusion=None)
                        return outcome
                    path = url.removeprefix('https://api.github.com')
                    return _Resp(200, json.dumps(p.get(path)).encode('utf-8'))

                fake_opener = SimpleNamespace(open=open_req)
                with patch.dict(os.environ, env, clear=True),                         patch('maintenance_ci_recovery.build_opener', return_value=fake_opener),                         patch('maintenance_ci_recovery.datetime', _FixedDateTime),                         patch('time.sleep', side_effect=AssertionError('must_not_sleep_on_post')),                         contextlib.redirect_stdout(io.StringIO()) as stream:
                    rc = main()
                report = json.loads(stream.getvalue())
                self.assertEqual(rc, expected_rc)
                self.assertEqual(len(post_calls), 1)
                self.assertEqual(report['outcome'], expected_outcome)
                self.assertIs(report['request_attempted'], True)
                self.assertIs(report['request_acknowledged'], expected_ack)


class WorkflowBoundaryTests(unittest.TestCase):
    def test_recovery_has_only_trusted_main_code_and_bounded_native_authority(self):
        path = Path(__file__).resolve().parents[1] / '.github/workflows/maintenance-ci-recovery.yml'
        raw = path.read_text()
        data = yaml.load(raw, Loader=yaml.BaseLoader)
        self.assertEqual(set(data['on']), {'workflow_run', 'workflow_dispatch'})
        self.assertEqual(data['on']['workflow_run'], {
            'workflows': ['Pull request integration plan', 'Model catalogue readiness'],
            'types': ['completed'], 'branches': ['main'],
        })
        self.assertEqual(data['permissions'], {'contents': 'read'})
        self.assertEqual(set(data['jobs']), {'observe', 'recover', 'observe-public-tests'})
        public = data['jobs']['observe-public-tests']
        self.assertEqual(public['permissions'], {'contents': 'read', 'actions': 'read'})
        self.assertIn("github.event_name == 'workflow_dispatch'", public['if'])
        self.assertIn("github.ref == 'refs/heads/main'", public['if'])
        self.assertIn("inputs.run_id == ''", public['if'])
        self.assertNotIn('${{', public['steps'][2]['run'])
        self.assertIn('public_ci_failure_intake.py', public['steps'][2]['run'])
        self.assertEqual(public['steps'][0]['with']['persist-credentials'], 'false')
        observe = data['jobs']['observe']
        self.assertEqual(observe['permissions'], {'contents': 'read', 'actions': 'read'})
        self.assertEqual(observe['steps'][2]['env']['RETRY_ENABLED'], 'false')
        self.assertIn("vars.MAINTENANCE_CI_RETRY_ENABLED != 'true'", observe['if'])
        self.assertIn("github.event_name == 'workflow_dispatch'", observe['if'])
        self.assertIn("github.run_attempt != 1", observe['if'])
        self.assertIn("github.event.workflow_run.run_attempt != 1", observe['if'])
        self.assertIn("github.event.workflow_run.conclusion != 'startup_failure'", observe['if'])
        job = data['jobs']['recover']
        self.assertEqual(job['permissions'], {'contents': 'read', 'actions': 'write'})
        self.assertIn("github.event_name == 'workflow_run'", job['if'])
        self.assertIn("vars.MAINTENANCE_CI_RETRY_ENABLED == 'true'", job['if'])
        self.assertIn("github.run_attempt == 1", job['if'])
        self.assertIn("github.event.workflow_run.run_attempt == 1", job['if'])
        self.assertIn("github.event.workflow_run.conclusion == 'startup_failure'", job['if'])
        self.assertEqual(observe['steps'][0:2], job['steps'][0:2])
        self.assertEqual(observe['steps'][2]['run'], job['steps'][2]['run'])
        self.assertEqual(observe['steps'][3], job['steps'][3])
        self.assertIn("github.ref == 'refs/heads/main'", job['if'])
        self.assertIn("github.repository == 'edithatogo/repository-standards'", job['if'])
        self.assertEqual(data['concurrency']['cancel-in-progress'], 'false')
        self.assertNotIn('secrets.', raw)
        self.assertEqual(len(job['steps']), 4)
        checkout, setup, execute, upload = job['steps']
        self.assertEqual(checkout['with'], {'ref': '${{ github.sha }}', 'persist-credentials': 'false'})
        self.assertTrue(setup['uses'].startswith('actions/setup-python@'))
        self.assertEqual(execute['env']['RETRY_ENABLED'], '${{ vars.MAINTENANCE_CI_RETRY_ENABLED }}')
        self.assertEqual(execute['env']['GH_TOKEN'], '${{ github.token }}')
        self.assertNotIn('${{', execute['run'])
        self.assertIn('python scripts/maintenance_ci_recovery.py', execute['run'])
        self.assertEqual(upload['if'], 'always()')
        self.assertEqual(upload['with']['path'], '${{ runner.temp }}/maintenance-ci-recovery.json')


# All consumer identities below are synthetic. No live workflow ID is admitted.
CONSUMER = {
    'repository': 'edithatogo/synthetic-ci-canary',
    'repository_id': 12345,
    'default_branch': 'master',
    'workflow_id': 54321,
    'workflow_path': '.github/workflows/pr-integration-plan.yml',
    'workflow_sha': 'c' * 40,
}


class ConsumerProvider(Provider):
    def __init__(self):
        super().__init__()
        self.scope = dict(CONSUMER)
        self.root = '/repos/' + self.scope['repository']
        identity = {'id': self.scope['repository_id'], 'full_name': self.scope['repository']}
        self.repository = {**identity, 'default_branch': 'master', 'private': False}
        self.run.update(repository=identity, head_repository=deepcopy(identity),
                        head_branch='master', workflow_id=self.scope['workflow_id'],
                        path=self.scope['workflow_path'])
        self.requests = []
        self.jobs_reads = 0
        self.change_jobs = False

    def get(self, path):
        self.requests.append(path)
        if path == self.root:
            return deepcopy(self.repository)
        if path == self.root + '/git/ref/heads/master':
            return {'ref': 'refs/heads/master', 'object': {'type': 'commit', 'sha': self.head}}
        if path == self.root + f'/actions/runs/{RUN}':
            return super().get(ROOT + f'/actions/runs/{RUN}')
        if path == self.root + f'/actions/runs/{RUN}/attempts/1/jobs?per_page=1':
            self.jobs_reads += 1
            if self.change_jobs and self.jobs_reads == 2:
                return {'total_count': 1, 'jobs': [{'id': 1}]}
            return self.jobs
        if path == self.root + '/contents/' + self.scope['workflow_path'] + '?ref=' + REVISION:
            return {'type': 'file', 'path': self.scope['workflow_path'],
                    'sha': self.scope['workflow_sha'] if self.pin else 'b' * 40}
        raise AssertionError(path)

    def observe(self, **kwargs):
        return recover(self.get, None, run_id=RUN, revision=REVISION, now=NOW,
                       **({'consumer': self.scope, 'expected_attempt': 1} | kwargs))


class ConsumerObservationTests(unittest.TestCase):
    def test_exact_consumer_startup_failure_is_observation_only(self):
        p = ConsumerProvider()
        receipt = p.observe()
        self.assertEqual(receipt['outcome'], 'eligible_observe_only')
        self.assertEqual(receipt['scope'], 'consumer_ci_startup_observation')
        self.assertEqual(receipt['consumer'], CONSUMER)
        self.assertEqual(receipt['revision'], REVISION)
        self.assertEqual(receipt['observed_attempt'], 1)
        for field in ('apply_enabled', 'retry_authorized', 'source_write_authorized',
                      'merge_authorized', 'repair_verified', 'request_attempted',
                      'request_acknowledged'):
            self.assertIs(receipt[field], False)
        self.assertEqual(p.posts, [])
        self.assertEqual(p.reads, 2)
        self.assertEqual(p.jobs_reads, 2)
        self.assertTrue(all(path.startswith(p.root) for path in p.requests))

    def test_consumer_cannot_enable_central_writer(self):
        p = ConsumerProvider()
        result = recover(p.get, p.post, run_id=RUN, revision=REVISION, now=NOW,
                         consumer=p.scope, apply=True, expected_attempt=1)
        self.assertEqual(result['outcome'], 'held_invalid_context')
        self.assertFalse(result['request_attempted'])
        self.assertFalse(result['retry_authorized'])
        self.assertEqual(p.requests, [])
        self.assertEqual(p.posts, [])

    def test_malformed_scope_is_rejected_before_any_provider_access(self):
        for scope in ({}, {**CONSUMER, 'repository': 'other/consumer'},
                      {**CONSUMER, 'repository': 'edithatogo/../other'},
                      {**CONSUMER, 'repository_id': True},
                      {**CONSUMER, 'default_branch': 'feature'},
                      {**CONSUMER, 'workflow_id': 0},
                      {**CONSUMER, 'workflow_path': '.github/workflows/../other.yml'},
                      {**CONSUMER, 'workflow_sha': 'main'},
                      {**CONSUMER, 'apply': True}):
            with self.subTest(scope=scope):
                p = ConsumerProvider()
                result = p.observe(consumer=scope)
                self.assertEqual(result['outcome'], 'held_invalid_context')
                self.assertNotIn('consumer', result)
                self.assertEqual(p.requests, [])
                self.assertEqual(p.posts, [])

    def test_consumer_ref_and_repository_identity_and_visibility_are_required(self):
        for field, value in [('id', 9), ('full_name', 'other/repo'),
                             ('private', True), ('private', None),
                             ('default_branch', 'main')]:
            with self.subTest(field=field, value=value):
                p = ConsumerProvider()
                p.repository[field] = value
                self.assertEqual(p.observe()['outcome'], 'held_scope')
        p = ConsumerProvider()
        p.head = 'd' * 40
        self.assertEqual(p.observe()['outcome'], 'held_stale_main')

    def test_consumer_reuses_run_pin_freshness_attempt_and_zero_job_gates(self):
        for field, value, expected in (
            ('repository', {'id': 99}, 'held_scope'),
            ('head_repository', {'id': 99}, 'held_scope'),
            ('head_branch', 'feature', 'held_scope'),
            ('head_sha', 'd' * 40, 'held_scope'),
            ('workflow_id', 99, 'held_scope'),
            ('path', '.github/workflows/unreviewed.yml', 'held_scope'),
            ('event', 'pull_request', 'held_scope'),
            ('updated_at', '2026-12-03T12:00:00Z', 'held_stale_run'),
            ('conclusion', 'failure', 'held_not_startup_failure'),
            ('conclusion', 'cancelled', 'held_not_startup_failure'),
            ('run_attempt', 2, 'held_state_changed'),
        ):
            with self.subTest(field=field, value=value):
                p = ConsumerProvider()
                p.run[field] = value
                self.assertEqual(p.observe()['outcome'], expected)
                self.assertEqual(p.posts, [])
        p = ConsumerProvider()
        p.pin = False
        self.assertEqual(p.observe()['outcome'], 'held_unreviewed_workflow')
        p = ConsumerProvider()
        p.jobs = {'total_count': 1, 'jobs': []}
        self.assertEqual(p.observe()['outcome'], 'held_jobs_present_or_unknown')

    def test_consumer_rechecks_candidate_before_emitting_eligibility(self):
        for field in ('change', 'change_jobs'):
            with self.subTest(field=field):
                p = ConsumerProvider()
                setattr(p, field, True)
                self.assertEqual(p.observe()['outcome'], 'held_state_changed')
                self.assertEqual(p.posts, [])

    def test_consumer_provider_failure_is_a_hold_without_leaking_text(self):
        p = ConsumerProvider()
        def unavailable(_path):
            raise ValueError('untrusted provider diagnostic')
        p.get = unavailable
        receipt = p.observe()
        self.assertEqual(receipt['outcome'], 'held_provider_unavailable')
        self.assertNotIn('untrusted provider diagnostic', str(receipt))
        self.assertFalse(receipt['request_attempted'])


if __name__ == '__main__':
    unittest.main()
