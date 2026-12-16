import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import unquote

from _github_api import GitHubAPIError
from merge_conflict_controller import canonical, digest, empty_state
from public_ci_failure_intake import MAX_RESPONSE, check_refs, get_public, inspect, pages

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
                value = pr.get(side)
                if isinstance(value, dict) and 'ref' in value and 'sha' in value:
                    current.setdefault(value['ref'], value['sha'])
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
        result, calls = self.check(branches=altered, checkpoint_at='2026-12-12T00:01:00Z',
                                   continuation=cursor)
        self.assertEqual(result['continuation_status'], 'restart_inventory_changed')
        self.assertFalse(result['cursor_refs_verified'])
        self.assertEqual(next(path for path in calls if '/git/ref/heads/' in path),
                         '/repos/edithatogo/demo/git/ref/heads/main')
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

    def independent_process(self, state_path, **fixture):
        """Each child reloads strict serialized state through the existing immutable loader.

        The native object responses are local fixtures; this is not live publication.
        No inherited credentials, network, model, consumer code or subprocess shell.
        """
        root = Path(__file__).resolve().parents[1]
        driver = r'''
import json, os, sys
from pathlib import Path
sys.path[:0] = [str(Path(sys.argv[1]) / 'scripts'), str(Path(sys.argv[1]) / 'tests')]
def no_network(event, args):
    if event.startswith('socket.'):
        raise AssertionError('network_forbidden')
sys.addaudithook(no_network)
from merge_conflict_controller import ControllerError, digest, validate_state
from merge_conflict_github import CENTRAL, QueueStore, decode
from test_merge_conflict_github import FakeAPI, QueueTests
from test_public_ci_failure_intake import IntakeTests
state = validate_state(decode(Path(sys.argv[2]).read_bytes()))
api = FakeAPI(QueueTests().load_responses(state))
store = QueueStore(api, CENTRAL)
loaded = store.load()
before = digest(loaded['items'])
fixture = decode(sys.stdin.buffer.read())
result, calls = IntakeTests().check(**fixture, continuation=loaded.get('continuation'))
candidate = None
publication_refusal = None
if result['continuation_proposal'] is not None:
    candidate = validate_state({'schema_version': 2, 'items': loaded['items'],
                                'continuation': result['continuation_proposal']})
    try:
        store.save(candidate)
    except ControllerError as error:
        publication_refusal = str(error)
assert all(method == 'GET' for method, *_ in api.calls)
assert digest(loaded['items']) == before
print(json.dumps({'pid': os.getpid(), 'result': result, 'candidate': candidate,
                  'items_digest': before, 'ref_reads': [path.rsplit('/heads/', 1)[-1]
                    for path in calls if '/git/ref/heads/' in path],
                  'publication_refusal': publication_refusal}))
'''
        process = subprocess.run(
            [sys.executable, '-I', '-B', '-c', driver, str(root), str(state_path)],
            input=canonical(fixture), capture_output=True, timeout=15,
            env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
        self.assertEqual(process.returncode, 0, process.stderr.decode())
        output = json.loads(process.stdout)
        self.assertLessEqual(output['result']['api_requests'], 32)
        for flag in ('repair_verified', 'all_checks_green_verified', 'write_authorized',
                     'merge_authorized', 'rerun_authorized', 'continuation_write_authorized'):
            self.assertIs(output['result'][flag], False)
        return output

    def test_two_independent_processes_resume_without_starving_stable_subjects(self):
        from test_merge_conflict_github import QueueTests
        branches = [{'name': f'branch-{n:02d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(12)] + [{'name': 'main', 'commit': {'sha': BASE}}]
        initial = QueueTests().state()
        charged = digest(initial['items'])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / 'queue.json'
            state_path.write_bytes(canonical(initial))
            first = self.independent_process(state_path, branches=branches,
                                             checkpoint_at='2026-12-12T00:00:00Z')
            state_path.write_bytes(canonical(first['candidate']))
            second = self.independent_process(state_path, branches=list(reversed(branches)),
                                              checkpoint_at='2026-12-12T00:01:00Z')
        self.assertNotEqual(first['pid'], second['pid'])
        self.assertEqual(first['result']['continuation_status'], 'start')
        self.assertEqual(second['result']['continuation_status'], 'resumed')
        self.assertEqual(first['result']['continuation_proposal']['repositories'][0]['last_subject']['ref'],
                         'branch-07')
        # First read checks the cursor; the next read serves the next pending subject.
        self.assertEqual(second['ref_reads'][:2], ['branch-07', 'branch-08'])
        seen = set()
        for output in (first, second):
            seen.update(row['ref'] for row in output['result']['subjects'] if row.get('refs_stable'))
            self.assertEqual(output['items_digest'], charged)
            self.assertEqual(output['candidate']['items'], initial['items'])
            self.assertEqual(output['publication_refusal'], 'queue_schema_migration_refused')
            self.assertTrue(any(row['state'] == 'deferred_budget'
                                for row in output['result']['subjects']))
        self.assertEqual(seen, {row['name'] for row in branches})
        self.assertEqual(empty_state()['schema_version'], 1)

    def test_independent_restart_invalidates_live_pr_head_and_base_drift(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}}]
        pr = {'number': 7, 'draft': False,
              'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / 'queue.json'
            state_path.write_bytes(canonical(empty_state()))
            first = self.independent_process(state_path, branches=branches, prs=[pr],
                                             checkpoint_at='2026-12-12T00:00:00Z')
            self.assertEqual(first['candidate']['continuation']['repositories'][0]['last_subject']['kind'], 'pr')
            state_path.write_bytes(canonical(first['candidate']))
            for ref, reason in [('feature', 'head_ref_changed'), ('main', 'base_ref_changed')]:
                with self.subTest(ref=ref):
                    restarted = self.independent_process(
                        state_path, branches=branches, prs=[pr], refs={ref: 'd' * 40},
                        checkpoint_at='2026-12-12T00:01:00Z')
                    self.assertNotEqual(first['pid'], restarted['pid'])
                    self.assertEqual(restarted['result']['continuation_status'], 'restart_cursor_unverified')
                    self.assertFalse(restarted['result']['cursor_refs_verified'])
                    self.assertEqual(restarted['result']['cursor_ref_hold'], reason)
                    subject = restarted['result']['subjects'][-1]
                    self.assertEqual(subject['state'], 'held_refs')
                    self.assertEqual(subject['hold_reason'], reason)
                    self.assertFalse(subject['refs_stable'])
                    self.assertTrue(subject['historical_only'])
                    self.assertEqual(subject['runs'], [])

    def inventory_churn_processes(self, *, with_pr):
        """A changing unrelated main/base must not replay the same scheduling prefix."""
        from test_merge_conflict_github import QueueTests
        branches = [{'name': f'branch-{n:02d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(40)]
        pr = {'number': 7, 'draft': False,
              'head': {'repo': {'id': 10}, 'sha': branches[0]['commit']['sha'], 'ref': 'branch-00'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        old_run = dict(self.run_row(), event='pull_request', head_sha=pr['head']['sha'],
                       head_branch='branch-00', conclusion='success', pull_requests=[copy.deepcopy(pr)])
        initial = QueueTests().state()
        seen, outputs, inventory_digests = set(), [], set()
        current_pr_rechecked = False
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / 'queue.json'
            state_path.write_bytes(canonical(initial))
            for minute in range(6):
                base = BASE if minute == 0 else f'{1000 + minute:040x}'
                current_pr = {**pr, 'base': {**pr['base'], 'sha': base}}
                output = self.independent_process(
                    state_path, branches=branches + [{'name': 'main', 'commit': {'sha': base}}],
                    prs=[current_pr] if with_pr else [], runs=[old_run] if with_pr else [],
                    checkpoint_at=f'2026-12-12T00:0{minute}:00Z')
                outputs.append(output)
                result = output['result']
                self.assertEqual(result['continuation_status'],
                                 'restart_inventory_changed' if minute else 'start')
                self.assertTrue(result['enumeration_complete'])
                self.assertEqual(output['candidate']['items'], initial['items'])
                self.assertEqual(output['publication_refusal'], 'queue_schema_migration_refused')
                row = output['candidate']['continuation']['repositories'][0]
                self.assertNotIn(row['inventory_sha256'], inventory_digests)
                inventory_digests.add(row['inventory_sha256'])
                self.assertTrue(any(subject.get('state') != 'deferred_budget'
                                    and all(subject.get(key) == value
                                            for key, value in row['last_subject'].items())
                                    for subject in result['subjects']))
                seen.update(subject['ref'] for subject in result['subjects']
                            if subject['kind'] == 'branch' and subject.get('refs_stable'))
                if with_pr:
                    observed_pr = next(subject for subject in result['subjects'] if subject['kind'] == 'pr')
                    if minute == 0:
                        self.assertEqual([run['run_id'] for run in observed_pr['runs']], [old_run['id']])
                    else:
                        self.assertEqual(observed_pr['runs'], [])
                        if observed_pr['refs_stable']:
                            self.assertEqual(observed_pr['state'], 'no_exact_run_seen')
                            current_pr_rechecked = True
                state_path.write_bytes(canonical(output['candidate']))
                if len(seen) == 41 and (not with_pr or current_pr_rechecked):
                    break
        self.assertEqual(len({output['pid'] for output in outputs}), len(outputs))
        self.assertEqual(len(seen), 41)
        if with_pr:
            self.assertTrue(current_pr_rechecked)
        return outputs

    def test_independent_restarts_progress_despite_unrelated_head_churn(self):
        outputs = self.inventory_churn_processes(with_pr=False)
        self.assertEqual(outputs[1]['ref_reads'][:2], ['branch-07', 'branch-08'])

    def test_independent_restarts_progress_without_accepting_old_pr_base_runs(self):
        self.inventory_churn_processes(with_pr=True)

    def test_restart_preserves_other_repository_rows_without_rebinding_policy(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}}]
        first, _ = self.check(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
        cursor = copy.deepcopy(first['continuation_proposal'])
        other = {**cursor['repositories'][0], 'repository_id': 20, 'repository': 'edithatogo/other'}
        cursor['repositories'].append(other)
        before = copy.deepcopy(cursor)
        result, _ = self.check(branches=branches, continuation=cursor,
                               checkpoint_at='2026-12-12T00:01:00Z')
        self.assertEqual(result['continuation_status'], 'resumed')
        self.assertIn(other, result['continuation_proposal']['repositories'])
        self.assertEqual(cursor, before)
        cursor['policy_sha256'] = '0' * 64
        changed, _ = self.check(branches=branches, continuation=cursor,
                                checkpoint_at='2026-12-12T00:01:00Z')
        self.assertEqual(changed['continuation_status'], 'restart_identity_changed')
        self.assertIsNone(changed['continuation_proposal'])

    def test_cached_failure_cannot_cross_contradictory_run_heads(self):
        branches = [{'name': 'main', 'commit': {'sha': SHA}},
                    {'name': 'feature', 'commit': {'sha': BASE}}]
        runs = [self.run_row(), dict(self.run_row(), head_sha=BASE, head_branch='feature')]
        job = dict(id=9, run_id=4, run_attempt=1, head_sha=SHA,
                   check_run_url='https://api.github.com/repos/edithatogo/demo/check-runs/99',
                   conclusion='failure', steps=[{'number': 1, 'name': 'Run unit tests', 'conclusion': 'failure'}])
        result, calls = self.check(branches=branches, runs=runs, jobs=[job])
        original, contradictory = [row['runs'][0] for row in result['subjects']]
        self.assertEqual(original['diagnosis'], 'test_step_failed')
        self.assertEqual(original['failed_checks'][0]['check_run_id'], 99)
        self.assertEqual(contradictory['diagnosis'], 'job_identity_mismatch')
        self.assertEqual(contradictory['failed_checks'], [])
        self.assertLessEqual(len(calls), 32)
        self.assertFalse(result['repair_verified'])

    def test_capped_inventory_and_no_progress_never_fabricate_a_checkpoint(self):
        branches = [{'name': f'branch-{n:03d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(400)] + [{'name': 'main', 'commit': {'sha': BASE}}]
        result, calls = self.check(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
        self.assertLessEqual(len(calls), 32)
        self.assertEqual(result['continuation_status'], 'hold_inventory')
        self.assertIsNone(result['continuation_proposal'])
        with patch('public_ci_failure_intake.MAX_REQUESTS', 3):
            result, _ = self.check(branches=[branches[-1]], checkpoint_at='2026-12-12T00:00:00Z')
        self.assertEqual(result['continuation_status'], 'hold_no_progress')
        self.assertIsNone(result['continuation_proposal'])

    def test_independent_restarts_do_not_starve_healthy_heads_after_unobservable_prefix(self):
        branches = [{'name': f'branch-{n:02d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(40)] + [{'name': 'main', 'commit': {'sha': BASE}}]
        refs = {f'branch-{n:02d}': {'ref': 'unobservable'} for n in range(30)}
        healthy = {'main'} | {f'branch-{n:02d}' for n in range(30, 40)}
        seen, pids, statuses = set(), set(), []
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / 'queue.json'
            state_path.write_bytes(canonical(empty_state()))
            for minute in range(4):
                output = self.independent_process(state_path, branches=branches, refs=refs,
                                                  checkpoint_at=f'2026-12-12T00:0{minute}:00Z')
                pids.add(output['pid'])
                result = output['result']
                statuses.append(result['continuation_status'])
                self.assertEqual(result['continuation_scope'], 'subject_attempts_only')
                seen.update(row['ref'] for row in result['subjects'] if row.get('refs_stable'))
                for row in result['subjects']:
                    if row['ref'] in refs and row['state'] != 'deferred_budget':
                        self.assertEqual(row['state'], 'held_refs')
                        self.assertEqual(row['hold_reason'], 'ref_unobservable')
                        self.assertFalse(row['refs_stable'])
                        self.assertEqual(row['runs'], [])
                self.assertIsNotNone(output['candidate'])
                state_path.write_bytes(canonical(output['candidate']))
                if seen == healthy:
                    break
        self.assertEqual(seen, healthy)
        self.assertEqual(len(pids), len(statuses))
        self.assertIn('restart_cursor_unverified', statuses)

    def test_get_public_enforces_strict_json_budget_path_and_no_retries(self):
        for bad_path in ('https://evil.example/repos', '//evil.example/repos', '/repos/../secret'):
            with self.subTest(bad_path=bad_path),                     patch('public_ci_failure_intake.build_opener',
                          side_effect=AssertionError('must_reject_before_transport')):
                with self.assertRaises(ValueError):
                    get_public(bad_path, token='')

        for label, body in (('duplicate_key', b'{"a": 1, "a": 2}'),
                            ('nonfinite', b'{"a": NaN}'),
                            ('oversize', b'{' + b' ' * MAX_RESPONSE + b'}')):
            with self.subTest(case=label):
                opener = SimpleNamespace(
                    open=lambda _req, timeout=6: contextlib.nullcontext(io.BytesIO(body))
                )
                with patch('public_ci_failure_intake.build_opener', return_value=opener):
                    with self.assertRaises(GitHubAPIError):
                        get_public('/repos/edithatogo/demo', token='')

        attempts = []
        def fail_503(req, timeout=6):
            attempts.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, 503, 'Unavailable', {}, io.BytesIO(b''))

        with patch('public_ci_failure_intake.build_opener', return_value=SimpleNamespace(open=fail_503)),                 patch('time.sleep', side_effect=AssertionError('must_not_retry')):
            with self.assertRaises(GitHubAPIError):
                get_public('/repos/edithatogo/demo', token='')
        self.assertEqual(len(attempts), 1)

    def test_pages_and_check_refs_handle_github_api_error_fail_closed(self):
        def failing_get(_path, **_query):
            raise GitHubAPIError('untrusted provider text', status=503)

        rows, coverage = pages(failing_get, '/metadata', key='jobs')
        self.assertEqual(rows, [])
        self.assertEqual(coverage['state'], 'unobservable')
        self.assertNotIn('untrusted', repr(coverage))

        reason = check_refs(
            failing_get,
            '/repos/edithatogo/demo',
            {'kind': 'branch', 'ref': 'main', 'head_sha': SHA},
        )
        self.assertEqual(reason, 'ref_unobservable')
