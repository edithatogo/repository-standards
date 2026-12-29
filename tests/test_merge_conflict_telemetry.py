"""Authored clock/provider fixtures; no network, inference or performance claims."""

import copy
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

import conflict_service_metrics as metrics
import merge_conflict_github as hosted
from merge_conflict_controller import ControllerError, canonical, empty_state, validate_state
from test_merge_conflict_controller import POLICY
import test_merge_conflict_fairness as fairness
from test_conflict_service_metrics import row as legacy_row


class Clock:
    def __init__(self, offset=0):
        self.nanoseconds = offset * 1_000_000_000

    def advance(self, seconds):
        self.nanoseconds += seconds * 1_000_000_000

    def now(self, _zone):
        return datetime(2026, 12, 29, tzinfo=timezone.utc) + timedelta(
            seconds=self.nanoseconds // 1_000_000_000)


def sweep(*, offset=0, state=None, repositories=None, limit=4, idle_seconds=100,
          prepare_error=None, observe_current=None, clock_error=False, regress=False,
          wall_clock_error=False, wall_clock_regress=False, save_error=None,
          discovery_error=None, observation_error=None):
    clock = Clock(offset)
    state = copy.deepcopy(empty_state() if state is None else state)
    repositories = copy.deepcopy(repositories or [fairness.repository(1)])
    api, calls, saved = SimpleNamespace(calls=0), [], []

    def discover(*args, **kwargs):
        clock.advance(5)
        api.calls += 1
        if discovery_error:
            raise discovery_error
        return repositories

    def load():
        clock.advance(idle_seconds)
        return state

    def save(value, **options):
        if save_error:
            raise save_error
        saved.append(copy.deepcopy(value))
        return 'f' * 40

    def prepare(_api, snapshot, output):
        calls.append(copy.deepcopy(snapshot))
        clock.advance(7)
        if prepare_error:
            raise prepare_error
        return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}

    def observe(_api, snapshot):
        clock.advance(3)
        api.calls += 1
        if observation_error:
            raise observation_error
        return snapshot if observe_current is None else observe_current(snapshot)

    def monotonic():
        return clock.nanoseconds
    if clock_error:
        def monotonic():
            raise OSError('authored clock unavailable')
    if regress:
        values = iter((100, 90, 100, 90, 100, 90))
        def monotonic():
            return next(values)
    now = clock.now
    if wall_clock_error:
        def now(_zone):
            raise OSError('authored wall clock unavailable')
    if wall_clock_regress:
        values = iter((20, 0, 20, 0, 20, 0))
        def now(_zone):
            return datetime(2026, 12, 29, tzinfo=timezone.utc) + timedelta(seconds=next(values))
    with tempfile.TemporaryDirectory() as temporary:
        output = Path(temporary) / 'report'
        with (patch.object(hosted, 'API', return_value=api),
              patch.object(hosted, 'source_identity', return_value=POLICY),
              patch.object(hosted, 'discover', side_effect=discover),
              patch.object(hosted, 'QueueStore', return_value=SimpleNamespace(load=load, save=save)),
              patch.object(hosted, 'prepare', side_effect=prepare),
              patch.object(hosted, 'observe', side_effect=observe),
              patch.object(hosted, 'datetime', SimpleNamespace(now=now)),
              patch.object(hosted.time, 'monotonic_ns', side_effect=monotonic),
              redirect_stdout(io.StringIO())):
            code = hosted.main(['--public-owner', 'owner', '--persist-public-queue',
                                '--fair-preparation', '--prepare-limit', str(limit),
                                '--output', str(output)])
        report = json.loads((output / 'summary.json').read_bytes())
    return SimpleNamespace(code=code, report=report, state=state, calls=calls, saved=saved)


def report_row(report, run_id=1, event='schedule', created_at='2026-12-29T00:00:00Z'):
    raw = json.dumps(report, sort_keys=True)
    return dict(run_id=run_id, attempt=1, event=event, created_at=created_at,
                workflow_conclusion='success', observer_conclusion='success',
                summary_json=raw, summary_sha256=hashlib.sha256(raw.encode()).hexdigest())


class ControllerMeasurementTests(unittest.TestCase):
    def test_actual_callbacks_have_separate_monotonic_intervals(self):
        result = sweep()
        self.assertEqual(result.code, 0)
        timing = result.report.get('service_measurements')
        self.assertIsNotNone(timing)
        self.assertEqual(timing['schema_version'], 1)
        self.assertEqual(timing['discovery']['elapsed_ns'], 5_000_000_000)
        self.assertEqual(timing['preparations'][0]['elapsed_ns'], 7_000_000_000)
        self.assertEqual(timing['observations'][0]['elapsed_ns'], 3_000_000_000)
        self.assertEqual(timing['preparations'][0]['callback_status'], 'returned')
        self.assertEqual(timing['preparations'][0]['timing_status'], 'measured')
        self.assertEqual(timing['preparations'][0]['operation_key'], result.report['results'][0]['key'])
        self.assertEqual(result.report['preparations'], len(result.calls))
        self.assertEqual(result.report['api_requests'], 2)

    def test_clock_and_startup_delays_never_change_queue_attempts_or_fifo(self):
        first = sweep(offset=0, idle_seconds=100)
        second = sweep(offset=600, idle_seconds=1000)
        self.assertEqual(canonical(first.state), canonical(second.state))
        self.assertEqual(first.calls, second.calls)
        self.assertEqual(first.saved, second.saved)
        self.assertEqual(first.report['results'], second.report['results'])
        self.assertNotEqual(first.report.get('service_measurements'), second.report.get('service_measurements'))
        validate_state(first.state)
        self.assertNotIn(b'service_measurements', canonical(first.state))
        self.assertEqual(set(first.state), {'schema_version', 'items', 'preparation_queue'})
        self.assertEqual(next(iter(first.state['items'].values()))['attempts'], 1)

    def test_duplicate_completed_work_preserves_charges_and_has_no_preparation_timer(self):
        first = sweep()
        second = sweep(offset=300, state=first.state)
        self.assertEqual(second.calls, [])
        self.assertEqual(second.state['items'], first.state['items'])
        self.assertTrue(second.report['results'][0]['deduplicated'])
        self.assertEqual(second.report['service_measurements']['preparations'], [])

    def test_budget_deferral_has_no_timer_or_extra_attempt(self):
        result = sweep(repositories=[fairness.repository(1, (1, 2)), fairness.repository(2)], limit=1)
        self.assertEqual(len(result.calls), 1)
        self.assertEqual(len(result.report['service_measurements']['preparations']), 1)
        self.assertEqual(sum(item['attempts'] for item in result.state['items'].values()), 1)
        self.assertEqual(sum(item['reason'] == 'sweep_preparation_budget'
                             for item in result.report['results']), 2)

    def test_raised_preparation_keeps_original_result_and_measures_the_call(self):
        result = sweep(prepare_error=ControllerError('acquisition_unavailable'))
        self.assertEqual(len(result.calls), 1)
        self.assertEqual(result.report['results'][0]['reason'], 'acquisition_unavailable')
        timing = result.report['service_measurements']['preparations'][0]
        self.assertEqual(timing['callback_status'], 'raised')
        self.assertEqual(timing['elapsed_ns'], 7_000_000_000)
        self.assertEqual(next(iter(result.state['items'].values()))['attempts'], 1)

    def test_unavailable_or_regressing_clock_never_blocks_work_or_invents_zero(self):
        baseline = sweep()
        for options, reason in (({'clock_error': True}, 'clock_unavailable'),
                                ({'regress': True}, 'clock_regressed'),
                                ({'wall_clock_error': True}, 'clock_unavailable'),
                                ({'wall_clock_regress': True}, 'clock_regressed')):
            with self.subTest(reason=reason):
                result = sweep(**options)
                self.assertEqual(result.calls, baseline.calls)
                self.assertEqual(canonical(result.state), canonical(baseline.state))
                timing = result.report['service_measurements']['preparations'][0]
                self.assertEqual(timing['timing_status'], reason)
                self.assertIsNone(timing['elapsed_ns'])

    def test_changed_observation_records_both_exact_operation_identities(self):
        newer = fairness.repository(1, generation=2)['observations'][0]
        result = sweep(observe_current=lambda snapshot: newer, limit=1)
        observed = result.report['service_measurements']['observations'][0]
        prepared = result.report['service_measurements']['preparations'][0]
        self.assertEqual(observed['operation_key'], prepared['operation_key'])
        self.assertNotEqual(observed['observed_key'], observed['operation_key'])
        self.assertEqual(observed['observed_key'], result.report['results'][0]['key'])
        self.assertEqual(len(result.calls), 1)

    def test_callback_value_exception_identity_and_cancellation_are_preserved(self):
        value, calls = object(), []

        def returned():
            calls.append('returned')
            return value

        with patch.object(hosted.time, 'monotonic_ns', side_effect=RuntimeError('clock unavailable')):
            record = {}
            self.assertIs(hosted._measure_service_call(record, returned), value)
            self.assertEqual(record['callback_status'], 'returned')
            for error in (ControllerError('original_failure'), KeyboardInterrupt()):
                def raised():
                    calls.append('raised')
                    raise error

                record = {}
                with self.assertRaises(type(error)) as caught:
                    hosted._measure_service_call(record, raised)
                self.assertIs(caught.exception, error)
                self.assertEqual(record['callback_status'], 'raised')
                self.assertIsNone(record['elapsed_ns'])
        self.assertEqual(calls, ['returned', 'raised', 'raised'])

    def test_discovery_and_refresh_errors_keep_the_original_accounting(self):
        discovery = sweep(discovery_error=ControllerError('discovery_failed'))
        self.assertEqual(discovery.code, 2)
        self.assertEqual(discovery.report['error'], 'discovery_failed')
        self.assertEqual(discovery.calls, [])
        self.assertEqual(discovery.saved, [])
        self.assertEqual(discovery.report['service_measurements']['discovery']['callback_status'], 'raised')
        refresh = sweep(observation_error=ControllerError('observation_failed'))
        self.assertEqual(len(refresh.calls), 1)
        self.assertEqual(next(iter(refresh.state['items'].values()))['attempts'], 1)
        self.assertEqual(refresh.report['results'][0]['reason'], 'observation_failed')
        record = refresh.report['service_measurements']['observations'][0]
        self.assertEqual(record['callback_status'], 'raised')
        self.assertIsNone(record['observed_key'])

    def test_refresh_measurements_obey_the_existing_api_budget(self):
        repository = fairness.repository(1, range(1, 201))
        for snapshot in repository['observations']:
            snapshot.update(mergeable='UNKNOWN', merge_state='UNKNOWN')
        result = sweep(repositories=[repository])
        self.assertEqual(result.calls, [])
        self.assertEqual(result.report['api_requests'], hosted.MAX_REQUESTS - 8)
        self.assertEqual(len(result.report['service_measurements']['observations']), hosted.MAX_REQUESTS - 9)
        self.assertEqual(result.report['service_measurements']['dropped_observations'], 0)
        self.assertEqual(sum(row['attempts'] for row in result.state['items'].values()), 0)


class ServiceMeasurementTests(unittest.TestCase):
    def test_legacy_reports_remain_timing_unknown(self):
        result = metrics.summarize([legacy_row()])
        self.assertEqual(result['measurement_reports'], 0)
        self.assertEqual(result['timing_unavailable_reports'], 1)
        self.assertEqual(result['preparation_elapsed_ns'], {'samples': 0, 'total': None,
                                                          'minimum': None, 'maximum': None})
        self.assertIsNone(result['max_measured_pending_span_seconds'])
        self.assertFalse(result['pending_age_verified'])

    def test_real_observation_span_is_separate_from_run_creation_and_backlog_age(self):
        first = sweep(offset=0)
        second = sweep(offset=300, state=first.state)
        rows = [report_row(first.report), report_row(second.report, 2, created_at='2026-12-29T00:10:00Z')]
        result = metrics.summarize(rows)
        self.assertEqual(result['measurement_reports'], 2)
        self.assertEqual(result['preparation_elapsed_ns'], {'samples': 1, 'total': 7_000_000_000,
            'minimum': 7_000_000_000, 'maximum': 7_000_000_000})
        self.assertEqual(result['max_measured_pending_span_seconds'], 300)
        self.assertEqual(result['max_observed_pending_span_seconds'], 600)
        self.assertEqual(result['observed_pending_span_basis'], 'workflow_created_at_proxy')
        self.assertFalse(result['pending_age_verified'])
        self.assertFalse(result['estate_service_qualified'])

    def test_unknown_old_timing_is_never_backfilled_from_a_new_sample(self):
        actual = sweep()
        earlier = copy.deepcopy(actual.report)
        earlier.pop('service_measurements', None)
        result = metrics.summarize([report_row(earlier), report_row(actual.report, 2)])
        self.assertEqual(result['measurement_reports'], 1)
        self.assertEqual(result['timing_unavailable_reports'], 1)
        self.assertIsNone(result['max_measured_pending_span_seconds'])

    def test_explicit_observation_mode_keeps_schedule_push_and_manual_denominators_distinct(self):
        report = sweep().report
        rows = [report_row(report, index, event) for index, event in
                enumerate(('push', 'workflow_dispatch', 'schedule'), 1)]
        with self.assertRaises(ValueError):
            metrics.summarize(rows)
        result = metrics.summarize(rows, include_observed_runs=True)
        self.assertEqual(result['observed_runs'], 3)
        self.assertEqual(result['scheduled_runs'], 1)
        self.assertEqual(result['event_counts'], {'push': 1, 'workflow_dispatch': 1, 'schedule': 1})
        self.assertIsNone(result['max_scheduled_gap_seconds'])
        self.assertEqual(result['scope'], 'saved_public_observation_sample')

    def test_invalid_measurement_values_and_foreign_operations_are_refused(self):
        for kind in ('negative', 'boolean', 'foreign_key', 'count', 'stamp', 'false_unknown'):
            report = copy.deepcopy(sweep().report)
            timing = report.get('service_measurements')
            self.assertIsNotNone(timing)
            record = timing['preparations'][0]
            if kind == 'negative':
                record['elapsed_ns'] = -1
            elif kind == 'boolean':
                record['elapsed_ns'] = True
            elif kind == 'foreign_key':
                record['operation_key'] = '0' * 64
            elif kind == 'count':
                report['preparations'] += 1
            elif kind == 'stamp':
                record['finished_at'] = 'not-a-time'
            else:
                record['timing_status'] = 'clock_unavailable'
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                metrics.summarize([report_row(report)])

    def test_clock_failure_is_unknown_and_raised_callbacks_remain_in_measurements(self):
        unknown = metrics.summarize([report_row(sweep(clock_error=True).report)])
        self.assertEqual(unknown['preparation_measurements'], 1)
        self.assertEqual(unknown['unknown_preparation_measurements'], 1)
        self.assertIsNone(unknown['preparation_elapsed_ns']['total'])
        failed = metrics.summarize([report_row(sweep(prepare_error=ControllerError('acquisition_unavailable')).report)])
        self.assertEqual(failed['raised_preparation_callbacks'], 1)
        self.assertEqual(failed['preparation_elapsed_ns']['samples'], 1)

    def test_partial_queue_failure_keeps_callback_measurements_without_coverage_credit(self):
        sample = sweep(save_error=ControllerError('queue_write_failed'))
        self.assertEqual(sample.code, 2)
        result = metrics.summarize([report_row(sample.report)])
        self.assertEqual(result['partial_reports'], 1)
        self.assertEqual(result['complete_public_observations'], 0)
        self.assertEqual(result['preparations'], 0)
        self.assertEqual(result['preparation_measurements'], 1)
        self.assertEqual(result['preparation_elapsed_ns']['total'], 7_000_000_000)
        self.assertIsNone(result['max_measured_pending_span_seconds'])

    def test_cross_run_clock_regression_does_not_become_a_positive_wait(self):
        first = sweep(offset=600)
        second = sweep(offset=300, state=first.state)
        result = metrics.summarize([report_row(first.report),
            report_row(second.report, 2, created_at='2026-12-29T00:20:00Z')])
        self.assertEqual(result['pending_clock_order_unknown_operations'], 1)
        self.assertIsNone(result['max_measured_pending_span_seconds'])
        self.assertFalse(result['wall_clock_synchronization_verified'])

    def test_explicit_cli_mode_uses_the_same_original_saved_report(self):
        raw = json.dumps([report_row(sweep().report, event='push')]).encode()
        output = io.StringIO()
        with patch.object(metrics.sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(raw))), redirect_stdout(output):
            code = metrics.main(['--include-observed-runs'])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())['event_counts']['push'], 1)


if __name__ == '__main__':
    unittest.main()
