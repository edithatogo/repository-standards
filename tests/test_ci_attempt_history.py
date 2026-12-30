import copy
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from ci_attempt_history import collect, HistoryError, main, measure_runtime
from inventory_coverage import CoverageError

START = '2026-11-29T09:00:00Z'
END = '2026-11-29T10:00:00Z'
AS_OF = '2026-11-29T11:00:00Z'
REPO = 'example/project'


def row(run=11, attempt=1, conclusion='failure', workflow=22, **changes):
    return dict({'id': run, 'workflow_id': workflow, 'head_sha': 'a'*40,
                 'event': 'push', 'run_attempt': attempt, 'status': 'completed',
                 'conclusion': conclusion, 'created_at': START, 'updated_at': END,
                 'repository': {'id': 7, 'full_name': REPO}}, **changes)


class Provider:
    def __init__(self, rows, history=None):
        self.rows = rows
        self.history = history or {}
        self.calls = []
        self.refresh = {}

    def get(self, path, query):
        self.calls.append((path, query))
        if path.endswith('/runs'):
            return {'total_count': len(self.rows), 'workflow_runs': self.rows}
        if '/attempts/' in path:
            run, attempt = map(int, path.split('/')[-3::2])
            if (run, attempt) not in self.history:
                raise CoverageError('provider_unavailable')
            return self.history[run, attempt]
        run = int(path.rsplit('/', 1)[-1])
        return self.refresh.get(run, next(x for x in self.rows if x['id'] == run))


def report(provider, **kwargs):
    return collect(provider.get, repository=REPO, repository_id=7,
                   start=START, end=END, observed_at=AS_OF, **kwargs)


class AttemptHistoryTests(unittest.TestCase):
    def test_recovery_does_not_erase_failure(self):
        p = Provider([row(attempt=2, conclusion='success')], {(11, 1): row()})
        r = report(p)
        self.assertEqual(r['latest']['success'], 1)
        self.assertEqual(r['attempts']['failure'], 1)
        self.assertEqual(r['attempts']['success'], 1)
        self.assertEqual(r['failed_then_successful_runs'], 1)
        self.assertTrue(r['attempt_history_complete'])
        self.assertFalse(r['causal_attribution_verified'])
        self.assertFalse(r['write_authorized'])

    def test_distinct_run_recurrence_not_multiple_attempts(self):
        p = Provider([row(attempt=2), row(12), row(13, workflow=23)], {(11, 1): row()})
        r = report(p)
        self.assertEqual(r['attempts']['failure'], 4)
        self.assertEqual(r['distinct_failed_runs'], 3)
        self.assertEqual(r['recurring_workflow_failure_groups'], 1)
        self.assertEqual(r['max_distinct_runs_per_failure_group'], 2)
        self.assertNotIn(REPO, repr(r))
        self.assertNotIn('a'*40, repr(r))

    def test_missing_attempt_not_recovery(self):
        r = report(Provider([row(attempt=2, conclusion='success')]))
        self.assertEqual(r['missing_prior_attempts'], 1)
        self.assertEqual(r['failed_then_successful_runs'], 0)
        self.assertFalse(r['attempt_history_complete'])

    def test_attempt_identity_mismatch_is_not_admitted(self):
        for other in (row(run=12), row(workflow=99), row(head_sha='b'*40), row(attempt=2),
                      row(repository={'id': 8, 'full_name': REPO}), row(event='schedule')):
            with self.subTest(other=other):
                r = report(Provider([row(attempt=2, conclusion='success')], {(11,1): other}))
                self.assertEqual(r['missing_prior_attempts'], 1)
                self.assertEqual(r['attempts']['failure'], 0)

    def test_run_race_discards_attempts(self):
        p = Provider([row(attempt=2, conclusion='success')], {(11,1): row()})
        p.refresh[11] = row(attempt=3, status='queued', conclusion=None)
        r = report(p)
        self.assertEqual(r['unstable_runs'], 1)
        self.assertEqual(sum(r['attempts'].values()), 0)
        self.assertFalse(r['attempt_history_complete'])
        self.assertEqual(r['latest']['unknown'], 1)

    def test_categories_preserve_unknown_and_non_failures(self):
        rows = [row(11, conclusion='startup_failure'), row(12, conclusion='timed_out'),
                row(13, conclusion='cancelled'), row(14, conclusion='neutral'),
                row(15, conclusion=None, status='queued'), row(16, conclusion='skipped'),
                row(17, conclusion='unexpected')]
        r = report(Provider(rows))
        for category in ('startup_failure', 'timed_out', 'cancelled', 'neutral', 'pending', 'skipped', 'unknown'):
            self.assertEqual(r['latest'][category], 1)
        self.assertEqual(r['distinct_failed_runs'], 2)
        self.assertFalse(r['attempt_history_complete'])

    def test_attempt_budget_explicitly_missing(self):
        p = Provider([row(attempt=9, conclusion='success')])
        r = report(p)
        self.assertEqual(r['missing_prior_attempts'], 8)
        self.assertFalse(r['attempt_history_complete'])
        self.assertEqual(len(p.calls), 1)

    def test_invalid_listing_and_future_observations_refused(self):
        for rows in ([row(), row()], [row(created_at='2026-11-28T09:00:00Z')],
                     [row(updated_at='2026-11-29T12:00:00Z')], [row(attempt=True)]):
            with self.subTest(rows=rows), self.assertRaises((HistoryError, CoverageError)):
                report(Provider(rows))

    def test_empty_observation_not_complete_coverage(self):
        r = report(Provider([]))
        self.assertEqual(r['listed_runs'], 0)
        self.assertFalse(r['attempt_history_complete'])

    def test_global_history_read_budget(self):
        rows = [row(run, attempt=5, conclusion='success') for run in range(1, 22)]
        history = {(run, attempt): row(run, attempt=attempt) for run in range(1, 22) for attempt in range(1, 5)}
        r = report(Provider(rows, history))
        self.assertEqual(r['history_reads'], 100)
        self.assertEqual(r['missing_prior_attempts'], 4)
        self.assertEqual(r['failed_then_successful_runs'], 20)
        self.assertFalse(r['attempt_history_complete'])

    def test_unknown_prior_outcome_never_establishes_complete_recovery(self):
        p = Provider([row(attempt=3, conclusion='success')],
                     {(11, 1): row(), (11, 2): row(attempt=2, conclusion='unexpected')})
        r = report(p)
        self.assertEqual(r['attempts']['failure'], 1)
        self.assertEqual(r['attempts']['unknown'], 1)
        self.assertEqual(r['failed_then_successful_runs'], 0)
        self.assertFalse(r['attempt_history_complete'])

    def test_repository_path_components_are_not_navigation(self):
        for repository in ('../project', 'example/..', './project', 'example/.'):
            with self.subTest(repository=repository), self.assertRaises(HistoryError):
                collect(Provider([]).get, repository=repository, repository_id=7,
                        start=START, end=END, observed_at=AS_OF)


class RuntimeProvider:
    def __init__(self, jobs, **run_changes):
        self.run = row(path='.github/workflows/ci.yml', **run_changes)
        self.run['repository']['private'] = False
        self.jobs = jobs
        self.reads = 0
        self.changed = False

    def get(self, path, query):
        self.reads += 1
        if path.endswith('/jobs'):
            return {'total_count': len(self.jobs), 'jobs': copy.deepcopy(self.jobs)}
        result = copy.deepcopy(self.run)
        if self.changed and self.reads > 2:
            result['conclusion'] = 'success'
        return result


def runtime_job(identifier=1, **changes):
    return dict({'id': identifier, 'run_id': 11, 'run_attempt': 1, 'head_sha': 'a'*40,
                 'name': 'test', 'status': 'completed', 'conclusion': 'success',
                 'created_at': '2026-11-29T09:01:00Z',
                 'started_at': '2026-11-29T09:02:00Z',
                 'completed_at': '2026-11-29T09:04:00Z',
                 'steps': [{'number': 1, 'name': 'Install dependencies',
                            'status': 'completed', 'conclusion': 'success',
                            'started_at': '2026-11-29T09:02:10Z',
                            'completed_at': '2026-11-29T09:02:40Z'}]}, **changes)


def runtime_report(provider, **kwargs):
    return measure_runtime(provider.get, repository=REPO, repository_id=7,
                           attempts=[{'run_id': 11, 'run_attempt': 1, 'head_sha': 'a'*40}],
                           observed_at=AS_OF, **kwargs)


class RuntimeMeasurementTests(unittest.TestCase):
    def test_parallel_execution_is_summed_separately_from_queue_and_wall_time(self):
        provider = RuntimeProvider([runtime_job(), runtime_job(2)], conclusion='success')
        result = runtime_report(provider, setup_steps={'.github/workflows/ci.yml': ['Install dependencies']})
        sample = result['attempts'][0]
        self.assertEqual(sample['workflow_updated_interval_seconds'], 3600)
        self.assertEqual(sample['dispatch_to_first_runner_seconds'], 120)
        self.assertEqual(result['runner_seconds'], {'sum': 240, 'known': 2, 'total': 2})
        self.assertEqual(result['runner_minutes'], 4)
        self.assertEqual(result['job_queue_seconds']['sum'], 120)
        self.assertEqual(result['job_creation_delay_seconds']['sum'], 120)
        self.assertEqual(result['dependency_setup_seconds']['sum'], 60)
        self.assertIsNone(result['billable_minutes'])
        self.assertFalse(result['causal_attribution_verified'])

    def test_unknown_times_are_not_zero_and_skipped_work_is_not_runner_time(self):
        jobs = [runtime_job(started_at=None), runtime_job(2, conclusion='skipped', steps=[])]
        result = runtime_report(RuntimeProvider(jobs))
        self.assertEqual(result['runner_seconds'], {'sum': 0, 'known': 1, 'total': 2})
        self.assertFalse(result['runner_measurement_complete'])
        self.assertIsNone(result['attempts'][0]['jobs'][0]['runner_seconds'])
        self.assertEqual(result['attempts'][0]['jobs'][1]['runner_seconds'], 0)
        self.assertIsNone(result['dependency_setup_seconds']['sum'])

    def test_invalid_negative_and_future_job_times_remain_unknown(self):
        for changes in ({'completed_at': '2026-11-29T09:01:59Z'},
                        {'created_at': '2026-11-29T09:03:00Z'},
                        {'completed_at': '2026-11-29T10:30:00Z'},
                        {'completed_at': '2026-11-29T12:00:00Z'}):
            with self.subTest(changes=changes):
                result = runtime_report(RuntimeProvider([runtime_job(**changes)]))
                self.assertIsNone(result['runner_seconds']['sum'])
                self.assertFalse(result['runner_measurement_complete'])

    def test_cancelled_jobs_count_executed_work_but_empty_cancelled_run_is_unknown(self):
        result = runtime_report(RuntimeProvider([runtime_job(conclusion='cancelled')], conclusion='cancelled'))
        self.assertEqual(result['outcomes']['cancelled'], 1)
        self.assertEqual(result['runner_seconds']['sum'], 120)
        empty = runtime_report(RuntimeProvider([], conclusion='cancelled'))
        self.assertIsNone(empty['runner_seconds']['sum'])
        self.assertFalse(empty['runner_measurement_complete'])

    def test_cache_results_require_selected_executed_step_and_evidence(self):
        kwargs = {'cache_steps': {'.github/workflows/ci.yml': ['Install dependencies']}}
        missing = runtime_report(RuntimeProvider([runtime_job()]), **kwargs)
        self.assertEqual(missing['cache_results']['unknown'], 1)
        hit = runtime_report(RuntimeProvider([runtime_job()]), **kwargs,
                             cache_results={'1:1': {'result': 'exact_hit', 'evidence_sha256': 'b'*64}})
        self.assertEqual(hit['cache_results']['exact_hit'], 1)
        self.assertEqual(hit['cache_results']['miss'], 0)
        with self.assertRaises(HistoryError):
            runtime_report(RuntimeProvider([runtime_job()]), **kwargs,
                           cache_results={'1:1': {'result': 'exact_hit', 'evidence_sha256': ''}})
        with self.assertRaises(HistoryError):
            runtime_report(RuntimeProvider([runtime_job()]), **kwargs,
                           cache_results={'99:1': {'result': 'miss', 'evidence_sha256': 'b'*64}})
        job = runtime_job()
        job['steps'][0].update(status='in_progress', conclusion=None)
        interrupted = runtime_report(RuntimeProvider([job]), **kwargs)
        self.assertEqual(interrupted['cache_results']['unknown'], 1)
        self.assertEqual(interrupted['cache_results']['not_executed'], 0)

    def test_missing_or_duplicate_selected_step_does_not_create_setup_success(self):
        kwargs = {'setup_steps': {'.github/workflows/ci.yml': ['Missing installation']}}
        result = runtime_report(RuntimeProvider([runtime_job()]), **kwargs)
        self.assertIsNone(result['dependency_setup_seconds']['sum'])
        self.assertEqual(result['unmatched_setup_selectors'], 1)
        job = runtime_job()
        job['steps'].append(copy.deepcopy(job['steps'][0]))
        result = runtime_report(RuntimeProvider([job]))
        self.assertEqual(result['held_attempts'], 1)

    def test_changed_source_or_jobs_are_held_and_not_credited(self):
        for provider in (RuntimeProvider([runtime_job(run_id=12)]),
                         RuntimeProvider([runtime_job()], head_sha='b'*40)):
            result = runtime_report(provider)
            self.assertEqual(result['held_attempts'], 1)
            self.assertIsNone(result['runner_seconds']['sum'])
        provider = RuntimeProvider([runtime_job()])
        provider.changed = True
        self.assertEqual(runtime_report(provider)['held_attempts'], 1)

    def test_private_or_unobserved_visibility_does_not_emit_job_metadata(self):
        for private in (None, True):
            provider = RuntimeProvider([runtime_job()])
            provider.run['repository']['private'] = private
            result = runtime_report(provider)
            self.assertEqual(result['held_attempts'], 1)
            self.assertNotIn('test', repr(result['attempts'][0]))

    def test_changed_attempt_start_or_visibility_on_reread_withholds_jobs(self):
        for change in ({'run_started_at': '2026-11-29T09:05:00Z'},
                       {'private': True}, {'private': None}):
            provider = RuntimeProvider([runtime_job()], run_started_at=START)

            def changing_read(path, query):
                result = provider.get(path, query)
                if provider.reads == 4:
                    if 'private' in change:
                        result['repository']['private'] = change['private']
                    else:
                        result.update(change)
                return result

            result = measure_runtime(changing_read, repository=REPO, repository_id=7,
                                     attempts=[{'run_id': 11, 'run_attempt': 1, 'head_sha': 'a'*40}],
                                     observed_at=AS_OF)
            with self.subTest(change=change):
                self.assertEqual(result['held_attempts'], 1)
                self.assertEqual(result['attempts'][0]['jobs'], [])
                self.assertIsNone(result['runner_minutes'])

    def test_duplicate_and_unbounded_manifest_is_refused_before_provider_reads(self):
        item = {'run_id': 11, 'run_attempt': 1, 'head_sha': 'a'*40}
        for attempts in ([], [item, item], [dict(item, run_id=n) for n in range(1, 22)]):
            provider = RuntimeProvider([])
            with self.subTest(attempts=len(attempts)), self.assertRaises(HistoryError):
                measure_runtime(provider.get, repository=REPO, repository_id=7,
                                attempts=attempts, observed_at=AS_OF)
            self.assertEqual(provider.reads, 0)

    def test_cli_rejects_duplicate_manifest_keys_without_network_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / 'sample.json'
            manifest.write_text('{"attempts": [], "attempts": []}')
            argv = ['ci_attempt_history', '--repository', REPO, '--repository-id', '7',
                    '--runtime-sample', str(manifest)]
            with mock.patch('sys.argv', argv), mock.patch('inventory_coverage.gh_get') as get:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(), 2)
                get.assert_not_called()

    def test_rerun_elapsed_time_starts_at_that_attempt_not_original_creation(self):
        job = runtime_job(run_attempt=2, created_at='2026-11-29T09:31:00Z',
                          started_at='2026-11-29T09:32:00Z', completed_at='2026-11-29T09:34:00Z', steps=[])
        provider = RuntimeProvider([job], attempt=2, run_started_at='2026-11-29T09:30:00Z')
        result = measure_runtime(provider.get, repository=REPO, repository_id=7,
                                 attempts=[{'run_id': 11, 'run_attempt': 2, 'head_sha': 'a'*40}],
                                 observed_at=AS_OF)
        self.assertEqual(result['attempts'][0]['workflow_updated_interval_seconds'], 1800)
        self.assertEqual(result['attempts'][0]['dispatch_to_first_runner_seconds'], 120)
        self.assertEqual(result['job_creation_delay_seconds']['sum'], 60)
