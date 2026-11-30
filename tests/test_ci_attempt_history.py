import unittest
from ci_attempt_history import collect, HistoryError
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
