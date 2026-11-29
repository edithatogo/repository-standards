import unittest

from inventory_coverage import CoverageError, collect


REPO = 'example/project'
RID = 7
WID = 22
START = '2026-11-26T00:00:00Z'
END = '2026-11-28T00:00:00Z'
REV = 'a' * 40
PATH = '.github/workflows/pr-integration-plan.yml'


def run(identifier, at='2026-11-26T08:00:00Z', **changes):
    return dict(id=identifier, workflow_id=WID, path=PATH, created_at=at,
                run_started_at=at, updated_at=at, run_attempt=1, head_sha=REV,
                repository={'id': RID, 'full_name': REPO}, head_repository={'id': RID},
                event='schedule', head_branch='main', status='completed', conclusion='success') | changes


def artifact(row, **changes):
    return dict(id=1000 + row['id'], name=f"pr-integration-plan-{row['id']}-{row['run_attempt']}",
                expired=False, size_in_bytes=100, digest='sha256:' + 'b' * 64,
                workflow_run={'id': row['id'], 'repository_id': RID, 'head_repository_id': RID,
                              'head_branch': 'main', 'head_sha': REV}) | changes


def api(runs, artifacts, *, total=None):
    def get(path, query):
        if path == f'repos/{REPO}/actions/runs':
            assert query['created'] == f'{START}..{END}'
            assert query['per_page'] == 100
            offset = (query['page'] - 1) * 100
            return {'total_count': len(runs) if total is None else total,
                    'workflow_runs': runs[offset:offset + 100]}
        identifier = int(path.split('/')[-2])
        value = artifacts.get(identifier, [])
        if isinstance(value, Exception):
            raise value
        return {'total_count': len(value), 'artifacts': value}
    return get


def report(runs, artifacts, **kwargs):
    return collect(api(runs, artifacts, **kwargs), repository=REPO, repository_id=RID,
                   workflow_id=WID, start=START, end=END)


class InventoryCoverageTests(unittest.TestCase):
    def test_available_is_not_ingested_or_certified(self):
        a = run(1)
        r = report([a], {1: [artifact(a)]})
        self.assertEqual(r['states']['artifact_available'], 1)
        self.assertTrue(r['run_listing_complete'])
        self.assertTrue(r['artifact_listing_complete'])
        self.assertFalse(r['archive_bytes_verified'])
        self.assertFalse(r['write_authorized'])
        self.assertNotIn('run_id', repr(r))

    def test_all_status_classes_and_no_false_green(self):
        a, b, c, d, e, f, g = [run(i) for i in range(1, 8)]
        f['status'], f['conclusion'] = 'completed', 'failure'
        g['status'], g['conclusion'] = 'in_progress', None
        r = report([a, b, c, d, e, f, g], {1: [artifact(a)], 3: [artifact(c, expired=True)],
            4: [artifact(d, digest='invalid')], 5: CoverageError('provider_unavailable')})
        self.assertEqual(r['states'], {'artifact_available': 1, 'artifact_missing': 1,
            'artifact_expired': 1, 'artifact_invalid': 1, 'artifact_unavailable': 1,
            'run_failed': 1, 'run_pending': 1, 'run_unknown': 0})
        self.assertFalse(r['artifact_listing_complete'])
        self.assertFalse(r['all_target_runs_have_available_artifact'])

    def test_complete_pagination_filters_other_workflows(self):
        unrelated = [run(i, workflow_id=99, path='.github/workflows/other.yml') for i in range(1, 101)]
        a = run(101)
        r = report(unrelated + [a], {101: [artifact(a)]})
        self.assertEqual(r['provider_runs'], 101)
        self.assertEqual(r['target_runs'], 1)

    def test_partial_or_over_budget_listing_rejected(self):
        for count in (2, 501):
            with self.subTest(count=count), self.assertRaises(CoverageError):
                report([run(1)], {}, total=count)

    def test_duplicate_ids_across_listing_rejected(self):
        with self.assertRaises(CoverageError):
            report([run(1), run(1)], {})

    def test_workflow_identity_drift_rejected(self):
        with self.assertRaises(CoverageError):
            report([run(1, workflow_id=99)], {})
        with self.assertRaises(CoverageError):
            report([run(1, path='.github/workflows/other.yml')], {})

    def test_wrong_repository_or_branch_rejected(self):
        for changes in ({'head_branch': 'feature'}, {'head_repository': {'id': 9}},
                        {'repository': {'id': RID, 'full_name': 'example/other'}}):
            with self.subTest(changes=changes), self.assertRaises(CoverageError):
                report([run(1, **changes)], {})

    def test_artifact_ambiguity_and_wrong_run_are_invalid(self):
        a, b = run(1), run(2)
        r = report([a, b], {1: [artifact(a), artifact(a, id=2001)],
                            2: [artifact(b, workflow_run=artifact(a)['workflow_run'])]})
        self.assertEqual(r['states']['artifact_invalid'], 2)

    def test_cadence_gaps_are_not_missed_schedule_claims(self):
        a = run(1, '2026-11-26T01:00:00Z')
        b = run(2, '2026-11-26T13:00:00Z')
        c = run(3, '2026-11-26T15:00:00Z', event='push')
        r = report([c, a, b], {x['id']: [artifact(x)] for x in (a, b, c)})
        self.assertEqual(r['scheduled_runs'], 2)
        self.assertEqual(r['schedule_gaps']['max_seconds'], 43200)
        self.assertEqual(r['schedule_gaps']['over_nominal_interval'], 1)
        self.assertIsNone(r['schedule_gaps']['missed_schedule_count'])
        self.assertEqual(r['latest_available_run_age_seconds'], 33 * 3600)

    def test_empty_listing_is_unknown_freshness_not_success(self):
        r = report([], {})
        self.assertEqual(r['target_runs'], 0)
        self.assertFalse(r['all_target_runs_have_available_artifact'])
        self.assertIsNone(r['latest_available_run_age_seconds'])
        self.assertIsNone(r['schedule_gaps']['max_seconds'])

    def test_invalid_time_and_unbounded_windows_rejected(self):
        for start, end in ((END, START), (START, '2026-12-10T00:00:00Z'),
                           ('2026-11-26T00:00:00+00:00', END)):
            with self.subTest(start=start, end=end), self.assertRaises(CoverageError):
                collect(api([], {}), repository=REPO, repository_id=RID,
                        workflow_id=WID, start=start, end=end)
