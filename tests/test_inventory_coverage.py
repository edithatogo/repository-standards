import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from unittest.mock import patch

import inventory_coverage as coverage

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


def other_runs(count=650, *, start=START, end=END):
    begin, finish = coverage._time(start), coverage._time(end)
    seconds = int((finish - begin).total_seconds())
    return [run(i + 1, (begin + timedelta(seconds=seconds * i // max(1, count - 1)))
                .strftime('%Y-%m-%dT%H:%M:%SZ'),
                workflow_id=99, path='.github/workflows/other.yml') for i in range(count)]


def budget_runs():
    """Synthetic records with only the retained 1,271-run aggregate distribution."""
    begin = coverage._time(START)
    rows = []
    for lower, upper, count in ((0, 43200, 55), (43201, 64800, 450),
                                (64801, 86400, 156), (86401, 129600, 141),
                                (129601, 172800, 469)):
        start, end = ((begin + timedelta(seconds=value)).strftime('%Y-%m-%dT%H:%M:%SZ')
                      for value in (lower, upper))
        batch = other_runs(count, start=start, end=end)
        for row in batch:
            row['id'] += len(rows)
        rows.extend(batch)
    return rows


class WindowAPI:
    """Finite synthetic provider; no network or production data."""

    def __init__(self, rows, change=None):
        self.rows = rows
        self.change = change
        self.calls = []

    def __call__(self, path, query):
        self.calls.append((path, dict(query)))
        if path != f'repos/{REPO}/actions/runs':
            raise AssertionError('unexpected artifact request')
        start, end = query['created'].split('..')
        selected = [row for row in self.rows if start <= row['created_at'] <= end]
        offset = (query['page'] - 1) * 100
        result = {'total_count': len(selected),
                  'workflow_runs': copy.deepcopy(selected[offset:offset + 100])}
        if self.change:
            self.change(query, result, len(self.calls))
        return result


class InventoryWindowTests(unittest.TestCase):
    def collect(self, provider, *, start=START, end=END):
        return collect(provider, repository=REPO, repository_id=RID,
                       workflow_id=WID, start=start, end=end)

    def test_exactly_500_uses_original_window_only(self):
        provider = WindowAPI(other_runs(500))
        result = self.collect(provider)
        self.assertEqual(result['provider_runs'], 500)
        self.assertEqual(len(provider.calls), 5)
        self.assertEqual({q['created'] for _, q in provider.calls}, {f'{START}..{END}'})
        self.assertEqual(result['run_listing']['rows_received'], 500)
        self.assertEqual(len(result['run_listing']['windows']), 1)

    def test_650_and_inclusive_boundary_seconds_are_complete_once(self):
        rows = other_runs()
        rows[324]['created_at'] = '2026-11-27T00:00:00Z'
        rows[325]['created_at'] = '2026-11-27T00:00:01Z'
        provider = WindowAPI(rows)
        result = self.collect(provider)
        self.assertEqual(result['provider_runs'], 650)
        self.assertEqual(result['target_runs'], 0)
        self.assertTrue(result['run_listing_complete'])
        self.assertFalse(result['write_authorized'])
        ledger = result['run_listing']
        self.assertEqual(ledger['requests'], 10)
        self.assertEqual(ledger['rows_received'], 850)
        self.assertEqual([(w['start'], w['end'], w['total_count']) for w in ledger['windows']], [
            (START, END, 650),
            (START, '2026-11-27T00:00:00Z', 325),
            ('2026-11-27T00:00:01Z', END, 325)])
        self.assertEqual([w['status'] for w in ledger['windows']],
                         ['partitioned_complete', 'complete', 'complete'])
        self.assertNotIn('head_sha', repr(ledger))
        self.assertNotIn('workflow_runs', repr(ledger))

    def test_nested_650_distribution_stays_within_global_limits(self):
        rows = []
        counts = (1, 1, 1, 0, 1, 26, 180, 440)
        begin = coverage._time(START)
        for index, count in enumerate(counts):
            at = (begin + timedelta(hours=6 * index, seconds=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
            offset = len(rows)
            rows.extend(run(offset + i + 1, at, workflow_id=99,
                            path='.github/workflows/other.yml') for i in range(count))
        provider = WindowAPI(rows)
        result = self.collect(provider)
        self.assertEqual(result['provider_runs'], 650)
        self.assertEqual(result['run_listing']['requests'], 15)
        self.assertEqual(result['run_listing']['rows_received'], 1250)
        self.assertEqual(len(result['run_listing']['windows']), 7)

    def test_retained_1271_distribution_fits_unchanged_budgets(self):
        provider = WindowAPI(budget_runs())
        rows, ledger = coverage._run_listing(provider, f'repos/{REPO}/actions',
            REPO, RID, WID, coverage._time(START), coverage._time(END))
        self.assertEqual(len(rows), 1271)
        self.assertEqual(len({row['id'] for row in rows}), 1271)
        self.assertTrue(ledger['complete'])
        self.assertEqual(ledger['requests'], 19)
        self.assertEqual(ledger['rows_received'], 1671)
        self.assertEqual((ledger['max_requests'], ledger['max_rows'], ledger['max_windows']),
                         (20, 2000, 15))
        self.assertEqual([w['total_count'] for w in ledger['windows']],
                         [1271, 55, 606, 450, 156, 141, 469])
        leaves = [w for w in ledger['windows'] if w['status'] == 'complete']
        self.assertEqual([(w['start'], w['end']) for w in leaves], [
            (START, '2026-11-26T12:00:00Z'),
            ('2026-11-26T12:00:01Z', '2026-11-26T18:00:00Z'),
            ('2026-11-26T18:00:01Z', '2026-11-27T00:00:00Z'),
            ('2026-11-27T00:00:01Z', '2026-11-27T12:00:00Z'),
            ('2026-11-27T12:00:01Z', END)])
        for window in ledger['windows']:
            if window['status'] == 'partitioned_complete':
                queries = [q for _, q in provider.calls
                           if q['created'] == f"{window['start']}..{window['end']}"]
                self.assertEqual([q['page'] for q in queries], [1, 1])

    def test_count_selects_two_or_four_windows_without_raising_caps(self):
        for count, windows in ((1000, 3), (1001, 5), (1500, 5), (1501, 5)):
            with self.subTest(count=count):
                provider = WindowAPI(other_runs(count))
                result = self.collect(provider)
                self.assertEqual(result['provider_runs'], count)
                self.assertEqual(len(result['run_listing']['windows']), windows)
                self.assertLessEqual(len(provider.calls), 20)
                self.assertLessEqual(result['run_listing']['rows_received'], 2000)

    def test_four_way_boundaries_include_each_second_once(self):
        end = '2026-11-26T00:00:04Z'
        provider = WindowAPI(other_runs(1001, end=end))
        result = self.collect(provider, end=end)
        leaves = result['run_listing']['windows'][1:]
        self.assertEqual([(w['start'], w['end']) for w in leaves], [
            (START, '2026-11-26T00:00:01Z'),
            ('2026-11-26T00:00:02Z', '2026-11-26T00:00:02Z'),
            ('2026-11-26T00:00:03Z', '2026-11-26T00:00:03Z'),
            (end, end)])
        self.assertEqual(sum(w['total_count'] for w in leaves), 1001)
        self.assertTrue(result['run_listing_complete'])
        self.assertFalse(result['write_authorized'])

    def test_large_count_in_short_window_still_rejects_unsplittable_second(self):
        for end in ('2026-11-26T00:00:01Z', '2026-11-26T00:00:02Z'):
            provider = WindowAPI(other_runs(1001, end=START))
            with self.subTest(end=end), self.assertRaisesRegex(
                    CoverageError, '^unsplittable_run_window$') as caught:
                self.collect(provider, end=end)
            self.assertEqual(len(provider.calls), 2)
            self.assertFalse(caught.exception.run_listing['complete'])

    def test_four_way_parent_conservation_and_final_diagnostics_still_fail_closed(self):
        for case in ('conservation', 'final_count', 'final_sample'):
            def change(query, result, call):
                if query['created'] == f'{START}..{END}':
                    if case == 'conservation' or case == 'final_count' and call > 1:
                        result['total_count'] += 1
                    elif case == 'final_sample' and call > 1:
                        result['workflow_runs'][0]['status'] = 'in_progress'
            provider = WindowAPI(budget_runs(), change)
            with self.subTest(case=case), self.assertRaisesRegex(
                    CoverageError, '^run_listing_changed$') as caught:
                self.collect(provider)
            self.assertFalse(caught.exception.run_listing['complete'])
            self.assertLessEqual(len(provider.calls), 19)
            if case == 'final_sample':
                self.assertEqual(caught.exception.run_listing['sample_diagnostic'], {
                    'phase': 'final', 'sample_size': 100, 'missing': 0,
                    'state_changed': 1, 'updated_at_changed': 0, 'other_metadata_changed': 0})

    def test_four_way_nonadjacent_duplicate_identity_is_rejected(self):
        rows = budget_runs()
        rows[-1]['id'] = rows[0]['id']
        provider = WindowAPI(rows)
        with self.assertRaisesRegex(CoverageError, '^invalid_or_duplicate_identity$'):
            self.collect(provider)

    def test_four_way_traversal_keeps_global_budget_failures_explicit(self):
        for name, limit, reason in (('MAX_RUN_REQUESTS', 18, 'run_request_budget'),
                                    ('MAX_RUN_ROWS', 1600, 'run_row_budget'),
                                    ('MAX_RUN_WINDOWS', 6, 'run_window_budget')):
            provider = WindowAPI(budget_runs())
            with self.subTest(name=name), patch.object(coverage, name, limit), self.assertRaisesRegex(
                    CoverageError, f'^{reason}$') as caught:
                self.collect(provider)
            ledger = caught.exception.run_listing
            self.assertFalse(ledger['complete'])
            self.assertLessEqual(ledger['requests'], ledger['max_requests'])
            self.assertLessEqual(ledger['rows_received'], ledger['max_rows'])
            self.assertLessEqual(len(ledger['windows']), ledger['max_windows'])

    def test_malformed_over_cap_signal_does_not_partition(self):
        for kind in ('short', 'duplicate', 'wrong_time', 'wrong_repository'):
            def change(query, result, call):
                if kind == 'short':
                    result['workflow_runs'].pop()
                elif kind == 'duplicate':
                    result['workflow_runs'][1] = result['workflow_runs'][0]
                elif kind == 'wrong_time':
                    result['workflow_runs'][0]['created_at'] = '2026-11-25T23:59:59Z'
                else:
                    result['workflow_runs'][0]['repository']['id'] = 9
            provider = WindowAPI(other_runs(), change)
            with self.subTest(kind=kind), self.assertRaises(CoverageError):
                self.collect(provider)
            self.assertEqual(len(provider.calls), 1)

    def test_invalid_counts_do_not_partition(self):
        for value in (True, -1, 650.0, '650', None):
            def change(query, result, call):
                result['total_count'] = value
            provider = WindowAPI(other_runs(), change)
            with self.subTest(value=value), self.assertRaises(CoverageError):
                self.collect(provider)
            self.assertEqual(len(provider.calls), 1)

    def test_later_over_cap_count_is_drift_not_overflow(self):
        def change(query, result, call):
            if query['page'] == 2:
                result['total_count'] = 650
        provider = WindowAPI(other_runs(200), change)
        with self.assertRaisesRegex(CoverageError, '^run_listing_changed$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 2)
        self.assertEqual({q['created'] for _, q in provider.calls}, {f'{START}..{END}'})

    def test_changing_child_count_is_rejected_without_retry(self):
        def change(query, result, call):
            if query['created'] != f'{START}..{END}' and query['page'] == 2:
                result['total_count'] += 1
        provider = WindowAPI(other_runs(), change)
        with self.assertRaisesRegex(CoverageError, '^run_listing_changed$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 3)

    def test_child_counts_must_sum_to_parent(self):
        for difference in (-1, 1):
            def change(query, result, call):
                if query['created'] == f'{START}..{END}':
                    result['total_count'] += difference
            provider = WindowAPI(other_runs(), change)
            with self.subTest(difference=difference), self.assertRaisesRegex(
                    CoverageError, '^run_listing_changed$'):
                self.collect(provider)

    def test_parent_sample_membership_and_metadata_must_survive(self):
        for field, value in (('id', 9999), ('run_attempt', 2),
                             ('updated_at', '2026-11-26T00:00:01Z'),
                             ('created_at', '2026-11-26T00:00:01Z'),
                             ('status', 'in_progress'), ('conclusion', 'failure')):
            def change(query, result, call):
                if query['created'] != f'{START}..{END}':
                    for row in result['workflow_runs']:
                        if row['id'] == 1:
                            row[field] = value
            provider = WindowAPI(other_runs(), change)
            with self.subTest(field=field), self.assertRaisesRegex(
                    CoverageError, '^run_listing_changed$'):
                self.collect(provider)

    def test_sample_diagnostics_distinguish_missing_and_changed_without_details(self):
        for case in ('missing', 'state', 'updated_at', 'other'):
            def change(query, result, call):
                if query['created'] != f'{START}..{END}':
                    for row in result['workflow_runs']:
                        if row['id'] == 1:
                            if case == 'missing':
                                row['id'] = 9999
                            elif case == 'state':
                                row['status'] = 'in_progress'
                            elif case == 'updated_at':
                                row['updated_at'] = '2026-11-26T00:00:01Z'
                            else:
                                row['private_marker'] = 'DO_NOT_EXPOSE'

            with self.subTest(case=case):
                provider = WindowAPI(other_runs(), change)
                with self.assertRaisesRegex(CoverageError, '^run_listing_changed$') as caught:
                    self.collect(provider)
                diagnostic = caught.exception.run_listing['sample_diagnostic']
                self.assertEqual(diagnostic, {
                    'phase': 'initial',
                    'sample_size': 100,
                    'missing': int(case == 'missing'),
                    'state_changed': int(case == 'state'),
                    'updated_at_changed': int(case == 'updated_at'),
                    'other_metadata_changed': int(case == 'other'),
                })
                self.assertNotIn('DO_NOT_EXPOSE', repr(caught.exception.run_listing))
                self.assertNotIn('private_marker', repr(caught.exception.run_listing))
                self.assertFalse(caught.exception.run_listing['complete'])

    def test_final_parent_recheck_has_a_distinct_diagnostic_phase(self):
        def change(query, result, call):
            if query['created'] == f'{START}..{END}' and call > 1:
                result['workflow_runs'][0]['conclusion'] = 'failure'

        provider = WindowAPI(other_runs(), change)
        with self.assertRaisesRegex(CoverageError, '^run_listing_changed$') as caught:
            self.collect(provider)
        diagnostic = caught.exception.run_listing['sample_diagnostic']
        self.assertEqual(diagnostic['phase'], 'final')
        self.assertEqual(diagnostic['state_changed'], 1)
        self.assertFalse(caught.exception.run_listing['complete'])

    def test_cli_retains_only_aggregate_sample_diagnostics(self):
        def change(query, result, call):
            if query['created'] != f'{START}..{END}':
                for row in result['workflow_runs']:
                    if row['id'] == 1:
                        row['status'] = 'in_progress'
                        row['private_marker'] = 'DO_NOT_EXPOSE'

        provider = WindowAPI(other_runs(), change)
        output = io.StringIO()
        with patch.object(coverage, 'gh_get', provider), redirect_stdout(output):
            code = coverage.main(['--repository', REPO, '--repository-id', str(RID),
                                  '--workflow-id', str(WID), '--start', START, '--end', END])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 2)
        self.assertFalse(result['run_listing_complete'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(result['reason'], 'run_listing_changed')
        diagnostic = result['run_listing']['sample_diagnostic']
        self.assertEqual(diagnostic['state_changed'], 1)
        self.assertEqual(diagnostic['other_metadata_changed'], 1)
        self.assertNotIn('DO_NOT_EXPOSE', output.getvalue())
        self.assertNotIn('private_marker', output.getvalue())

    def test_parent_count_and_metadata_rechecked_after_children(self):
        for field in ('total_count', 'run_attempt'):
            def change(query, result, call):
                if query['created'] == f'{START}..{END}' and call > 1:
                    if field == 'total_count':
                        result[field] += 1
                    else:
                        result['workflow_runs'][0][field] += 1
            provider = WindowAPI(other_runs(), change)
            with self.subTest(field=field), self.assertRaisesRegex(
                    CoverageError, '^run_listing_changed$'):
                self.collect(provider)
            self.assertEqual(len(provider.calls), 10)

    def test_duplicate_ids_between_pages_and_leaves_are_rejected(self):
        for duplicate_at in (100, 500):
            rows = other_runs()
            rows[duplicate_at]['id'] = rows[0]['id']
            provider = WindowAPI(rows)
            with self.subTest(duplicate_at=duplicate_at), self.assertRaisesRegex(
                    CoverageError, '^invalid_or_duplicate_identity$'):
                self.collect(provider)

    def test_child_row_must_belong_to_its_own_window(self):
        def change(query, result, call):
            if call == 2:
                result['workflow_runs'][0]['created_at'] = END
        provider = WindowAPI(other_runs(), change)
        with self.assertRaisesRegex(CoverageError, '^invalid_run_identity$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 2)

    def test_single_second_overflow_is_explicitly_incomplete(self):
        start, end = START, '2026-11-26T00:00:01Z'
        rows = other_runs(501, start=start, end=start)
        provider = WindowAPI(rows)
        with self.assertRaisesRegex(CoverageError, '^unsplittable_run_window$'):
            self.collect(provider, start=start, end=end)
        self.assertEqual(len(provider.calls), 2)

    def test_request_budget_is_global_and_stops_before_extra_call(self):
        provider = WindowAPI(other_runs())
        with patch.object(coverage, 'MAX_RUN_REQUESTS', 2), self.assertRaisesRegex(
                CoverageError, '^run_request_budget$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 2)

    def test_row_budget_includes_discarded_probes(self):
        provider = WindowAPI(other_runs())
        with patch.object(coverage, 'MAX_RUN_ROWS', 800), self.assertRaisesRegex(
                CoverageError, '^run_row_budget$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 8)

    def test_window_budget_is_global_and_stops_before_extra_call(self):
        provider = WindowAPI(other_runs())
        with patch.object(coverage, 'MAX_RUN_WINDOWS', 2), self.assertRaisesRegex(
                CoverageError, '^run_window_budget$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 5)

    def test_reported_count_beyond_global_row_cap_stops_early(self):
        def change(query, result, call):
            result['total_count'] = coverage.MAX_RUN_ROWS + 1
        provider = WindowAPI(other_runs(), change)
        with self.assertRaisesRegex(CoverageError, '^run_row_budget$'):
            self.collect(provider)
        self.assertEqual(len(provider.calls), 1)

    def test_cli_reports_incomplete_ledger_and_no_partial_success(self):
        provider = WindowAPI(other_runs())
        output = io.StringIO()
        with patch.object(coverage, 'gh_get', provider), patch.object(
                coverage, 'MAX_RUN_REQUESTS', 2), redirect_stdout(output):
            code = coverage.main(['--repository', REPO, '--repository-id', str(RID),
                                  '--workflow-id', str(WID), '--start', START, '--end', END])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 2)
        self.assertFalse(result['run_listing_complete'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(result['reason'], 'run_request_budget')
        self.assertEqual(result['run_listing']['requests'], 2)
        self.assertFalse(result['run_listing']['complete'])
        self.assertEqual(result['run_listing']['windows'][0]['status'], 'incomplete')
        self.assertNotIn('provider_runs', result)
        self.assertNotIn('head_sha', output.getvalue())


class TargetWorkflowCoverageTests(unittest.TestCase):
    """The 2,500-run aggregate must not force a narrow observation to enumerate it."""

    def provider(self, rows, *, identity=None):
        calls = []
        def get(path, query):
            calls.append(path)
            prefix = f'repos/{REPO}/actions'
            if path == f'{prefix}/workflows/{WID}':
                return {'id': WID, 'path': PATH} if identity is None else identity
            if path == f'{prefix}/workflows/{WID}/runs':
                offset = (query['page'] - 1) * 100
                return {'total_count': len(rows), 'workflow_runs': rows[offset:offset + 100]}
            if path == f'{prefix}/runs':
                return {'total_count': 2500, 'workflow_runs': [
                    run(i + 100, workflow_id=99, path='.github/workflows/other.yml')
                    for i in range(100)]}
            if path.endswith('/artifacts'):
                row = next(r for r in rows if str(r['id']) == path.split('/')[-2])
                return {'total_count': 1, 'artifacts': [artifact(row)]}
            raise AssertionError(path)
        return get, calls

    def collect_target(self, get):
        return collect(get, repository=REPO, repository_id=RID, workflow_id=WID,
                       start=START, end=END, target_workflow_only=True)

    def test_narrow_observation_is_complete_without_repository_denominator(self):
        get, calls = self.provider([run(1), run(2)])
        with self.assertRaisesRegex(CoverageError, '^run_row_budget$'):
            collect(get, repository=REPO, repository_id=RID, workflow_id=WID,
                    start=START, end=END)
        calls.clear()
        result = self.collect_target(get)
        self.assertEqual(result['schema_version'], 2)
        self.assertEqual(result['run_listing_scope'], 'target_workflow')
        self.assertIsNone(result['provider_runs'])
        self.assertEqual(result['target_runs'], 2)
        self.assertTrue(result['run_listing_complete'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['archive_bytes_verified'])
        self.assertNotIn(f'repos/{REPO}/actions/runs', calls)
        self.assertEqual(result['run_listing']['requests'], 2)
        self.assertEqual(result['run_listing']['max_requests'], 20)
        self.assertEqual(result['run_listing']['max_rows'], 2000)

    def test_identity_must_be_verified_even_for_empty_listing(self):
        for identity in ({'id': WID + 1, 'path': PATH},
                         {'id': WID, 'path': '.github/workflows/other.yml'}):
            with self.subTest(identity=identity):
                get, calls = self.provider([], identity=identity)
                with self.assertRaisesRegex(CoverageError, '^workflow_identity_drift$'):
                    self.collect_target(get)
                self.assertEqual(len(calls), 1)

    def test_other_workflow_rows_are_not_silently_filtered(self):
        get, calls = self.provider([run(1, workflow_id=99,
                                       path='.github/workflows/other.yml')])
        with self.assertRaisesRegex(CoverageError, '^workflow_identity_drift$') as caught:
            self.collect_target(get)
        self.assertFalse(caught.exception.run_listing['complete'])
        self.assertEqual(len(calls), 2)

    def test_empty_target_observation_is_not_artifact_acceptance(self):
        get, calls = self.provider([])
        result = self.collect_target(get)
        self.assertEqual(result['target_runs'], 0)
        self.assertIsNone(result['provider_runs'])
        self.assertFalse(result['all_target_runs_have_available_artifact'])
        self.assertEqual(len(calls), 2)

    def test_identity_request_counts_against_existing_hard_budget(self):
        get, calls = self.provider([run(1)])
        with patch.object(coverage, 'MAX_RUN_REQUESTS', 1):
            with self.assertRaisesRegex(CoverageError, '^run_request_budget$') as caught:
                self.collect_target(get)
        self.assertEqual(len(calls), 1)
        self.assertEqual(caught.exception.run_listing['requests'], 1)

    def test_cli_failure_preserves_narrow_scope_and_no_false_green(self):
        get, calls = self.provider([], identity={'id': WID + 1, 'path': PATH})
        output = io.StringIO()
        with patch.object(coverage, 'gh_get', get), redirect_stdout(output):
            code = coverage.main(['--repository', REPO, '--repository-id', str(RID),
                                  '--workflow-id', str(WID), '--start', START, '--end', END,
                                  '--target-workflow-only'])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 2)
        self.assertEqual(result['schema_version'], 2)
        self.assertEqual(result['run_listing_scope'], 'target_workflow')
        self.assertFalse(result['run_listing_complete'])
        self.assertFalse(result['write_authorized'])
        self.assertNotIn('provider_runs', result)


class ClosedInventoryIntervalTests(unittest.TestCase):
    def test_completed_utc_windows_cover_boundary_seconds_once(self):
        first = coverage.closed_six_hour_window(coverage._time('2026-12-06T08:13:59Z'))
        second = coverage.closed_six_hour_window(coverage._time('2026-12-06T12:00:00Z'))
        midnight = coverage.closed_six_hour_window(coverage._time('2026-12-06T00:00:00Z'))
        self.assertEqual(first, ('2026-12-06T00:00:00Z', '2026-12-06T05:59:59Z'))
        self.assertEqual(second, ('2026-12-06T06:00:00Z', '2026-12-06T11:59:59Z'))
        self.assertEqual(midnight, ('2026-12-05T18:00:00Z', '2026-12-05T23:59:59Z'))
        self.assertEqual(coverage._time(first[1]) + timedelta(seconds=1),
                         coverage._time(second[0]))
        self.assertEqual(coverage.closed_six_hour_window(
            coverage._time('2026-12-06T11:59:59Z')), first)

    def test_window_selection_must_not_override_explicit_backfill(self):
        for flags in (['--target-workflow-only', '--closed-six-hour-window',
                       '--start', START, '--end', END],
                      ['--closed-six-hour-window']):
            output = io.StringIO()
            with patch.object(coverage, 'gh_get', side_effect=AssertionError('provider called')), redirect_stdout(output):
                code = coverage.main(['--repository', REPO, '--repository-id', str(RID),
                                      '--workflow-id', str(WID), *flags])
            self.assertEqual(code, 2)
            result = json.loads(output.getvalue())
            self.assertFalse(result['run_listing_complete'])
            self.assertFalse(result['write_authorized'])

    def test_closed_interval_cli_collects_only_selected_window(self):
        start, end = '2026-11-26T00:00:00Z', '2026-11-26T05:59:59Z'
        row = run(1, at='2026-11-26T01:00:00Z')
        paths = []
        def get(path, query):
            paths.append(path)
            if path.endswith(f'/workflows/{WID}'):
                return {'id': WID, 'path': PATH}
            if path.endswith(f'/workflows/{WID}/runs'):
                self.assertEqual(query['created'], f'{start}..{end}')
                return {'total_count': 1, 'workflow_runs': [row]}
            if path.endswith('/runs/1/artifacts'):
                return {'total_count': 1, 'artifacts': [artifact(row)]}
            raise AssertionError(path)
        output = io.StringIO()
        with patch.object(coverage, 'closed_six_hour_window', return_value=(start, end)), patch.object(
                coverage, 'gh_get', get), redirect_stdout(output):
            code = coverage.main(['--repository', REPO, '--repository-id', str(RID),
                                  '--workflow-id', str(WID), '--target-workflow-only',
                                  '--closed-six-hour-window'])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual((result['window_start'], result['window_end']), (start, end))
        self.assertIsNone(result['provider_runs'])
        self.assertTrue(result['run_listing_complete'])
        self.assertEqual(result['target_runs'], 1)
        self.assertEqual(len(paths), 3)

    def test_over_target_budget_retains_aggregate_diagnostic_and_window(self):
        rows = [run(i + 1) for i in range(51)]
        get, calls = TargetWorkflowCoverageTests().provider(rows)
        output = io.StringIO()
        with patch.object(coverage, 'gh_get', get), redirect_stdout(output):
            code = coverage.main(['--repository', REPO, '--repository-id', str(RID),
                                  '--workflow-id', str(WID), '--target-workflow-only',
                                  '--start', START, '--end', END])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 2)
        self.assertFalse(result['run_listing_complete'])
        self.assertEqual(result['reason'], 'target_run_budget')
        self.assertEqual((result['window_start'], result['window_end']), (START, END))
        self.assertEqual(result['budget_diagnostic'],
                         {'target_runs_observed': 51, 'max_target_runs': 50})
        self.assertNotIn('provider_runs', result)
        self.assertFalse(result['write_authorized'])
        self.assertFalse(any(path.endswith('/artifacts') for path in calls))


class ArtifactListingDiagnosticsTests(unittest.TestCase):
    def test_narrow_report_reconciles_aggregate_unavailable_reasons(self):
        # Model the observed fifteen-run receiving report using fictional rows.
        rows = [run(i) for i in range(1, 16)]
        reasons = ["provider_unavailable"] * 4 + ["listing_changed_or_budget"] * 3 + [
            "incomplete_listing", "invalid_or_duplicate_identity", "PRIVATE_MARKER"]
        get, calls = TargetWorkflowCoverageTests().provider(rows)

        def provider(path, query):
            if path.endswith("/artifacts"):
                identifier = int(path.split("/")[-2])
                if identifier > 5:
                    calls.append(path)
                    raise CoverageError(reasons[identifier - 6])
            return get(path, query)

        result = collect(provider, repository=REPO, repository_id=RID, workflow_id=WID,
                         start=START, end=END, target_workflow_only=True)
        self.assertTrue(result["run_listing_complete"])
        self.assertFalse(result["artifact_listing_complete"])
        self.assertEqual(result["states"]["artifact_unavailable"], 10)
        self.assertEqual(result["states"]["artifact_available"], 5)
        self.assertEqual(result["artifact_unavailable_reasons"], {
            "provider_unavailable": 4, "listing_changed_or_budget": 3,
            "incomplete_listing": 1, "invalid_or_duplicate_identity": 1,
            "other": 1})
        self.assertNotIn("PRIVATE_MARKER", repr(result))
        self.assertEqual(sum(result["artifact_unavailable_reasons"].values()), 10)
        self.assertEqual(len(calls), 17)
        self.assertFalse(result["write_authorized"])

    def test_actual_malformed_artifact_listing_classified_without_raw_values(self):
        rows = [run(1), run(2), run(3)]
        get, _ = TargetWorkflowCoverageTests().provider(rows)

        def provider(path, query):
            if path.endswith("/runs/1/artifacts"):
                return {"total_count": 101, "artifacts": []}
            if path.endswith("/runs/2/artifacts"):
                return {"total_count": 2, "artifacts": [artifact(rows[1])]}
            if path.endswith("/runs/3/artifacts"):
                return {"total_count": 2, "artifacts": [
                    artifact(rows[2]), artifact(rows[2], name="PRIVATE_MARKER")]}
            return get(path, query)

        result = collect(provider, repository=REPO, repository_id=RID, workflow_id=WID,
                         start=START, end=END, target_workflow_only=True)
        self.assertEqual(result["artifact_unavailable_reasons"], {
            "listing_changed_or_budget": 1, "incomplete_listing": 1,
            "invalid_or_duplicate_identity": 1})
        self.assertNotIn("PRIVATE_MARKER", repr(result))

    def test_narrow_success_and_legacy_contract_preserve_distinctions(self):
        get, _ = TargetWorkflowCoverageTests().provider([run(1)])
        result = collect(get, repository=REPO, repository_id=RID, workflow_id=WID,
                         start=START, end=END, target_workflow_only=True)
        self.assertEqual(result["artifact_unavailable_reasons"], {})
        self.assertTrue(result["artifact_listing_complete"])
        legacy = report([run(1)], {1: CoverageError("provider_unavailable")})
        self.assertNotIn("artifact_unavailable_reasons", legacy)
        self.assertEqual(legacy["states"]["artifact_unavailable"], 1)
        self.assertFalse(legacy["artifact_listing_complete"])
