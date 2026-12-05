import unittest
import contextlib
import io
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import yaml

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
        self.assertEqual(set(data['jobs']), {'observe', 'recover'})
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

if __name__ == '__main__':
    unittest.main()
