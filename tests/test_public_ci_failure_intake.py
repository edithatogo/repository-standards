import unittest

from public_ci_failure_intake import inspect

REPO = {'id': 10, 'name': 'demo', 'full_name': 'edithatogo/demo',
        'visibility': 'public', 'private': False, 'archived': False, 'owner': {'login': 'edithatogo'}}
SHA = 'a' * 40
BASE = 'b' * 40


class IntakeTests(unittest.TestCase):
    def check(self, branches=None, prs=None, runs=None, jobs=None, repo=None):
        calls = []

        def get(path, **query):
            calls.append(path)
            return {'/repos/edithatogo/demo': repo or REPO,
                    '/repos/edithatogo/demo/branches': branches or [],
                    '/repos/edithatogo/demo/pulls': prs or [],
                    '/repos/edithatogo/demo/actions/runs': {'workflow_runs': runs or [], 'total_count': len(runs or [])},
                    '/repos/edithatogo/demo/actions/runs/4/attempts/1/jobs': {
                        'jobs': jobs or [], 'total_count': len(jobs or [])}}[path]

        return inspect(get, 'demo'), calls

    def run_row(self, **kw):
        return dict(id=4, workflow_id=7, run_attempt=1, event='push', head_sha=SHA,
                    head_branch='main', repository={'id': 10}, head_repository={'id': 10},
                    conclusion='failure', created_at='2026-12-11T00:00:00Z', **kw)

    def test_exact_branch_test_failure_and_safe_output(self):
        job = dict(id=9, conclusion='failure', steps=[{'name': 'Run unit tests', 'conclusion': 'failure'}])
        r, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                          runs=[self.run_row()], jobs=[job])
        self.assertEqual(r['subjects'][0]['runs'][0]['diagnosis'], 'test_step_failed')
        self.assertNotIn('Run unit tests', repr(r))
        self.assertFalse(r['write_authorized'])

    def test_fork_and_stale_results_never_enter_queue(self):
        r, calls = self.check(branches=[{'name': 'main', 'commit': {'sha': BASE}}],
                              runs=[self.run_row()], prs=[{'number': 3, 'draft': False,
                              'head': {'repo': {'id': 11}, 'sha': SHA, 'ref': 'main'},
                              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}])
        self.assertEqual(r['subjects'][0]['state'], 'no_exact_run_seen')
        self.assertEqual(r['subjects'][1]['state'], 'held_pr')
        self.assertFalse(any('/jobs' in c for c in calls))

    def test_private_rejected_before_branch_or_ci_reads(self):
        r, calls = self.check(repo={**REPO, 'private': True, 'visibility': 'private'})
        self.assertEqual(r['state'], 'excluded')
        self.assertEqual(len(calls), 1)

    def test_latest_success_supersedes_same_workflow_failure(self):
        new = {**self.run_row(), 'id': 5, 'conclusion': 'success'}
        r, calls = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                              runs=[self.run_row(), new])
        self.assertEqual(r['subjects'][0]['runs'][0]['conclusion'], 'success')
        self.assertFalse(any('/jobs' in c for c in calls))

    def test_manual_success_does_not_clear_push_failure(self):
        manual = {**self.run_row(), 'id': 5, 'event': 'workflow_dispatch',
                  'conclusion': 'success'}
        r, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                          runs=[self.run_row(), manual])
        self.assertEqual({row['event']: row['conclusion'] for row in r['subjects'][0]['runs']},
                         {'push': 'failure', 'workflow_dispatch': 'success'})

    def test_pr_requires_native_pr_number_head_and_base(self):
        pr = {'number': 3, 'draft': False, 'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        run = {**self.run_row(), 'event': 'pull_request', 'head_branch': 'feature',
               'pull_requests': [{'number': 3, 'head': {'sha': SHA, 'repo': {'id': 10}},
                                  'base': {'sha': BASE, 'ref': 'main', 'repo': {'id': 10}}}]}
        r, _ = self.check(prs=[pr], runs=[run])
        self.assertEqual(r['subjects'][0]['runs'][0]['diagnosis'], 'no_job_detail')
        run['pull_requests'][0]['base']['sha'] = SHA
        r, _ = self.check(prs=[pr], runs=[run])
        self.assertEqual(r['subjects'][0]['state'], 'no_exact_run_seen')
