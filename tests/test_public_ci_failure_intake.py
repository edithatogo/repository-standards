import unittest
from urllib.parse import unquote

from public_ci_failure_intake import inspect, pages

REPO = {'id': 10, 'name': 'demo', 'full_name': 'edithatogo/demo',
        'visibility': 'public', 'private': False, 'archived': False, 'fork': False,
        'disabled': False, 'default_branch': 'main', 'owner': {'login': 'edithatogo'}}
SHA = 'a' * 40
BASE = 'b' * 40


class IntakeTests(unittest.TestCase):
    def check(self, branches=None, prs=None, runs=None, jobs=None, repo=None,
              refs=None, requests=None, respond=None, **options):
        calls = []
        requests = [] if requests is None else requests
        current = {row['name']: row['commit']['sha'] for row in branches or []}
        for pr in prs or []:
            for side in ('head', 'base'):
                current.setdefault(pr[side]['ref'], pr[side]['sha'])
        current.update(refs or {})
        ref_reads = {}

        def get(path, **query):
            calls.append(path)
            requests.append((path, query))
            if '/git/ref/heads/' in path:
                name = unquote(path.split('/git/ref/heads/', 1)[1])
                value = current[name]
                if isinstance(value, list):
                    index = ref_reads.get(name, 0)
                    ref_reads[name] = index + 1
                    value = value[min(index, len(value) - 1)]
                result = value if isinstance(value, dict) else {
                    'ref': 'refs/heads/' + name, 'object': {'type': 'commit', 'sha': value}}
            elif path.endswith('/actions/runs'):
                rows = [r for r in runs or [] if 'head_sha' not in query or r['head_sha'] == query['head_sha']]
                start = (query['page'] - 1) * query['per_page']
                result = {'workflow_runs': rows[start:start + query['per_page']], 'total_count': len(rows)}
            elif path.endswith('/jobs'):
                start = (query['page'] - 1) * query['per_page']
                result = {'jobs': (jobs or [])[start:start + query['per_page']], 'total_count': len(jobs or [])}
            elif path.endswith(('/branches', '/pulls')):
                rows = branches or [] if path.endswith('/branches') else prs or []
                start = (query['page'] - 1) * query['per_page']
                result = rows[start:start + query['per_page']]
            else:
                result = {'/repos/edithatogo/demo': repo or REPO}[path]
            return respond(path, query, result) if respond else result

        return inspect(get, 'demo', **options), calls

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

    def test_current_head_outside_global_history_window_is_observed(self):
        old = [{**self.run_row(), 'id': n + 100, 'head_sha': BASE, 'conclusion': 'success'}
               for n in range(400)]
        requests = []
        result, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                               runs=old + [self.run_row()], requests=requests)
        self.assertEqual(result['subjects'][0]['runs'][0]['run_id'], 4)
        queries = [query for path, query in requests if path.endswith('/actions/runs')]
        self.assertEqual([query['head_sha'] for query in queries], [SHA])
        self.assertFalse(result['run_history_complete'])
        self.assertFalse(result['snapshot_complete'])

    def test_shared_heads_are_read_once_without_cross_ref_attribution(self):
        requests = []
        result, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}},
                                        {'name': 'same/tree', 'commit': {'sha': SHA}}],
                               runs=[self.run_row()], requests=requests)
        self.assertEqual(len([path for path, _ in requests if path.endswith('/actions/runs')]), 1)
        self.assertEqual(result['subjects'][0]['runs'][0]['run_id'], 4)
        self.assertEqual(result['subjects'][1]['runs'], [])
        self.assertTrue(all(row['refs_stable'] for row in result['subjects']))
        self.assertTrue(any('same%2Ftree' in path for path, _ in requests))

    def test_default_and_pr_heads_precede_explicitly_deferred_branches(self):
        branches = [{'name': f'other-{n}', 'commit': {'sha': f'{n + 1:040x}'}} for n in range(40)]
        branches.append({'name': 'main', 'commit': {'sha': BASE}})
        pr = {'number': 3, 'draft': False, 'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        runs = [{**self.run_row(), 'id': n + 100, 'conclusion': 'success',
                 'head_branch': row['name'], 'head_sha': row['commit']['sha']} for n, row in enumerate(branches)]
        runs.append({**self.run_row(), 'event': 'pull_request', 'conclusion': 'success',
                     'head_branch': 'feature', 'pull_requests': [pr]})
        requests = []
        result, calls = self.check(branches=branches, prs=[pr], runs=runs, requests=requests)
        queries = [query['head_sha'] for path, query in requests if path.endswith('/actions/runs')]
        self.assertEqual(queries[:2], [BASE, SHA])
        self.assertEqual(result['subjects'][-1]['state'], 'exact_runs_observed')
        self.assertTrue(any(row['state'] == 'deferred_budget' for row in result['subjects'][:-2]))
        self.assertLessEqual(len(calls), 32)
        self.assertEqual(result['api_requests'], len(calls))
        self.assertTrue(result['diagnostic_budget_exhausted'])

    def test_stale_pr_base_is_held_before_ci_reads(self):
        pr = {'number': 3, 'draft': False, 'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        result, calls = self.check(prs=[pr], refs={'main': 'c' * 40})
        self.assertEqual(result['subjects'][0]['state'], 'held_refs')
        self.assertEqual(result['subjects'][0]['hold_reason'], 'base_ref_changed')
        self.assertFalse(any('/actions/' in path for path in calls))
        self.assertFalse(result['subjects'][0]['refs_stable'])

    def test_head_or_base_drift_after_reads_retains_only_historical_evidence(self):
        pr = {'number': 3, 'draft': False, 'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        run = {**self.run_row(), 'event': 'pull_request', 'head_branch': 'feature', 'pull_requests': [pr]}
        for ref, old, reason in [('feature', SHA, 'head_ref_changed'), ('main', BASE, 'base_ref_changed')]:
            with self.subTest(ref=ref):
                result, _ = self.check(prs=[pr], runs=[run], refs={ref: [old, 'c' * 40]})
                row = result['subjects'][0]
                self.assertEqual(row['state'], 'held_refs')
                self.assertEqual(row['hold_reason'], reason)
                self.assertFalse(row['refs_stable'])
                self.assertTrue(row['historical_only'])
                self.assertEqual(row['runs'][0]['run_id'], 4)
                self.assertFalse(result['write_authorized'])

    def test_invalid_native_ref_binding_cannot_qualify(self):
        for ref in [{'ref': 'refs/tags/main', 'object': {'type': 'commit', 'sha': SHA}},
                    {'ref': 'refs/heads/main', 'object': {'type': 'tag', 'sha': SHA}},
                    {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': True}}]:
            result, calls = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                                       refs={'main': ref})
            self.assertEqual(result['subjects'][0]['state'], 'held_refs')
            self.assertFalse(any('/actions/' in path for path in calls))

    def test_current_head_pagination_drift_holds_partial_observations(self):
        runs = [{**self.run_row(), 'id': n + 1, 'conclusion': 'success'} for n in range(101)]

        def changed(path, query, reply):
            if path.endswith('/actions/runs') and query['page'] == 2:
                return {**reply, 'total_count': 102}
            return reply

        result, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                               runs=runs, respond=changed)
        row = result['subjects'][0]
        self.assertEqual(row['state'], 'held_run_coverage')
        self.assertFalse(row['run_coverage']['complete'])
        self.assertFalse(result['all_checks_green_verified'])

    def test_post_read_refs_have_reserved_request_budget(self):
        runs = [{**self.run_row(), 'id': n + 1, 'workflow_id': n + 1} for n in range(8)]
        jobs = [{'id': n + 1} for n in range(401)]
        result, calls = self.check(branches=[{'name': 'main', 'commit': {'sha': SHA}}],
                                   runs=runs, jobs=jobs)
        self.assertLessEqual(len(calls), 32)
        self.assertEqual(calls[-1], '/repos/edithatogo/demo/git/ref/heads/main')
        self.assertTrue(result['subjects'][0]['refs_stable'])
        self.assertTrue(result['diagnostic_budget_exhausted'])


    def test_checkpoint_rotates_stable_inventory_under_existing_request_cap(self):
        branches = [{'name': f'branch-{n:02d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(40)]
        branches.append({'name': 'main', 'commit': {'sha': BASE}})
        seen, cursor = set(), None
        for _ in range(12):
            result, calls = self.check(branches=list(reversed(branches)),
                                       checkpoint_at='2026-12-12T00:00:00Z', continuation=cursor)
            self.assertLessEqual(len(calls), 32)
            self.assertEqual(result['api_requests'], len(calls))
            self.assertFalse(result['all_checks_green_verified'])
            self.assertFalse(result['write_authorized'])
            self.assertFalse(result['continuation_write_authorized'])
            visited = {row['ref'] for row in result['subjects'] if row.get('refs_stable')}
            self.assertTrue(visited)
            cursor = result['continuation_proposal']
            self.assertIsNotNone(cursor)
            self.assertEqual(result['continuation_status'], 'start' if not seen else 'resumed')
            seen.update(visited)
            if len(seen) == len(branches):
                break
        self.assertEqual(seen, {row['name'] for row in branches})

    def test_checkpoint_rejects_changed_inventory_or_policy(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}},
                    {'name': 'feature', 'commit': {'sha': SHA}}]
        first, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
        cursor = first['continuation_proposal']
        altered = [{**branches[0]}, {'name': 'feature', 'commit': {'sha': 'c' * 40}}]
        result, _ = self.check(branches=altered, checkpoint_at='2026-12-12T00:01:00Z',
                               continuation=cursor)
        self.assertEqual(result['continuation_status'], 'restart_inventory_changed')
        bad = {**cursor, 'policy_sha256': '0' * 64}
        result, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:01:00Z',
                               continuation=bad)
        self.assertEqual(result['continuation_status'], 'restart_identity_changed')

    def test_checkpoint_is_revalidated_against_live_refs(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}},
                    {'name': 'feature', 'commit': {'sha': SHA}}]
        first, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
        cursor = first['continuation_proposal']
        self.assertEqual(cursor['repositories'][0]['last_subject']['ref'], 'feature')
        result, calls = self.check(branches=branches, checkpoint_at='2026-12-12T00:01:00Z',
                                   continuation=cursor, refs={'feature': 'd' * 40})
        self.assertEqual(result['continuation_status'], 'restart_cursor_unverified')
        self.assertTrue(any('/git/ref/heads/feature' in call for call in calls))
        self.assertFalse(result['all_checks_green_verified'])

    def test_unobservable_inventory_cannot_publish_checkpoint(self):
        for branches in (
            [{'name': 'main', 'commit': {'sha': BASE}}, {'name': 'invalid', 'commit': {'sha': True}}],
            [{'name': 'feature', 'commit': {'sha': SHA}}],
            [{'name': 'main', 'commit': {'sha': BASE}}] * 2,
        ):
            with self.subTest(branches=branches):
                result, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
                self.assertEqual(result['continuation_status'], 'hold_inventory')
                self.assertIsNone(result['continuation_proposal'])
                self.assertFalse(result['enumeration_complete'])

    def test_checkpoint_uses_exact_pr_identity_and_includes_held_drafts(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}}]
        pr = {'number': 7, 'draft': False,
              'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        first, _ = self.check(branches=branches, prs=[pr], checkpoint_at='2026-12-12T00:00:00Z')
        cursor = first['continuation_proposal']
        self.assertEqual(cursor['repositories'][0]['last_subject'],
                         {'kind': 'pr', 'number': 7, 'ref': 'feature', 'head_sha': SHA,
                          'base_ref': 'main', 'base_sha': BASE})
        result, _ = self.check(branches=branches, prs=[{**pr, 'draft': True}],
                               checkpoint_at='2026-12-12T00:01:00Z', continuation=cursor)
        self.assertEqual(result['continuation_status'], 'restart_inventory_changed')
        self.assertEqual(result['subjects'][-1]['state'], 'held_pr')
        self.assertFalse(result['continuation_write_authorized'])

    def test_unobservable_pr_not_misclassified_as_known_fork(self):
        pr = {'number': 9, 'draft': False, 'head': {},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        result, _ = self.check(branches=[{'name': 'main', 'commit': {'sha': BASE}}],
                               prs=[pr], checkpoint_at='2026-12-12T00:00:00Z')
        self.assertEqual(result['subjects'][-1]['hold_reason'], 'unobservable')
        self.assertFalse(result['enumeration_complete'])
        self.assertIsNone(result['continuation_proposal'])

    def test_invalid_timestamp_and_future_checkpoint_do_not_resume(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}}]
        result, _ = self.check(branches=branches, checkpoint_at='2026-02-30T00:00:00Z')
        self.assertEqual(result['continuation_status'], 'hold_timestamp')
        self.assertIsNone(result['continuation_proposal'])
        first, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:02:00Z')
        result, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:01:00Z',
                               continuation=first['continuation_proposal'])
        self.assertEqual(result['continuation_status'], 'restart_cursor_future')

    def test_checkpoint_cannot_cross_repositories(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}}]
        first, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
        result, _ = self.check(branches=branches, repo={**REPO, 'id': 11},
                               checkpoint_at='2026-12-12T00:01:00Z',
                               continuation=first['continuation_proposal'])
        self.assertEqual(result['continuation_status'], 'restart_repository_missing')
