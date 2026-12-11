import unittest

from public_ci_failure_intake import inspect, pages

REPO = {'id': 10, 'name': 'demo', 'full_name': 'edithatogo/demo',
        'visibility': 'public', 'private': False, 'archived': False, 'fork': False,
        'disabled': False, 'owner': {'login': 'edithatogo'}}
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
                    status='completed', conclusion='failure', created_at='2026-12-11T00:00:00Z', **kw)

    def test_exact_branch_test_failure_and_safe_output(self):
        job = dict(id=9, run_id=4, run_attempt=1, head_sha=SHA,
                   check_run_url='https://api.github.com/repos/edithatogo/demo/check-runs/99',
                   conclusion='failure', steps=[{'number': 1, 'name': 'Run unit tests', 'conclusion': 'failure'}])
        r, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                          runs=[self.run_row()], jobs=[job])
        self.assertEqual(r['subjects'][0]['runs'][0]['diagnosis'], 'test_step_failed')
        self.assertNotIn('Run unit tests', repr(r))
        self.assertFalse(r['write_authorized'])
        self.assertEqual(r['subjects'][0]['runs'][0]['failed_checks'], [
            {'job_id': 9, 'check_run_id': 99, 'failed_step_numbers': [1]}])
        self.assertFalse(r['subjects'][0]['runs'][0]['workflow_revision_verified'])
        self.assertFalse(r['applicable_checks_complete'])

    def test_fork_and_disabled_repositories_are_classified_before_ci_reads(self):
        for field in ('fork', 'disabled', 'archived'):
            with self.subTest(field=field):
                result, calls = self.check(repo={**REPO, field: True})
                self.assertEqual(result['repository_state'], field)
                self.assertEqual(len(calls), 1)

    def test_foreign_job_identity_is_held_without_diagnostic_attribution(self):
        job = dict(id=9, run_id=999, run_attempt=99, head_sha=BASE,
                   check_run_url='https://api.github.com/repos/edithatogo/demo/check-runs/99',
                   conclusion='failure', steps=[{'number': 1, 'name': 'Run unit tests', 'conclusion': 'failure'}])
        result, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                               runs=[self.run_row()], jobs=[job])
        evidence = result['subjects'][0]['runs'][0]
        self.assertEqual(evidence['diagnosis'], 'job_identity_mismatch')
        self.assertEqual(evidence['failed_checks'], [])

    def test_check_namespace_and_attempt_types_cannot_alias(self):
        original = dict(id=9, run_id=4, run_attempt=1, head_sha=SHA,
                        check_run_url='https://api.github.com/repos/edithatogo/demo/check-runs/99',
                        conclusion='failure', steps=[{'number': 1, 'name': 'Run unit tests', 'conclusion': 'failure'}])
        for field, value in [('run_attempt', True), ('id', True),
                             ('check_run_url', 'https://example.com/repos/edithatogo/demo/check-runs/99'),
                             ('check_run_url', 'https://api.github.com/repos/edithatogo/other/check-runs/99')]:
            with self.subTest(field=field, value=value):
                result, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                                       runs=[self.run_row()], jobs=[{**original, field: value}])
                self.assertEqual(result['subjects'][0]['runs'][0]['diagnosis'], 'job_identity_mismatch')

    def test_pending_run_does_not_inherit_old_failure_details(self):
        result, calls = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                                   runs=[{**self.run_row(), 'status': 'queued', 'conclusion': None}])
        evidence = result['subjects'][0]['runs'][0]
        self.assertEqual(evidence['status'], 'queued')
        self.assertEqual(evidence['conclusion'], 'unknown')
        self.assertFalse(any('/jobs' in call for call in calls))
        self.assertFalse(result['all_checks_green_verified'])

    def test_multiple_pages_and_capped_continuation_remain_distinct(self):
        for count, complete in [(101, True), (401, False)]:
            calls = []
            source = [{'id': n + 1} for n in range(count)]

            def get(path, **query):
                calls.append(query['page'])
                start = (query['page'] - 1) * query['per_page']
                return {'jobs': source[start:start + query['per_page']], 'total_count': count}

            rows, coverage = pages(get, '/metadata', key='jobs')
            self.assertEqual(len(rows), min(count, 400))
            self.assertIs(coverage['complete'], complete)
            self.assertEqual(coverage['next_page'], None if complete else 5)
            self.assertEqual(calls, [1, 2] if complete else [1, 2, 3, 4])

    def test_pagination_drift_or_failure_never_claims_complete(self):
        first = [{'id': n + 1} for n in range(100)]
        for reason in ('duplicate', 'count_changed', 'unavailable'):
            def get(path, **query):
                if query['page'] == 1:
                    return {'jobs': first, 'total_count': 101}
                if reason == 'unavailable':
                    raise ValueError('untrusted provider diagnostic')
                return {'jobs': [{'id': 1 if reason == 'duplicate' else 101}],
                        'total_count': 102 if reason == 'count_changed' else 101}

            rows, coverage = pages(get, '/metadata', key='jobs')
            self.assertEqual(len(rows), 100)
            self.assertFalse(coverage['complete'])
            self.assertEqual(coverage['next_page'], 2)
            self.assertNotIn('untrusted', repr(coverage))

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
