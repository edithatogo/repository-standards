"""Measure saved public conflict-observer reports without operational authority.

The caller supplies already witnessed native run metadata and original summary
bytes. A matching digest is integrity evidence, not provider authentication.
Samples are observations, not a complete schedule or continuous service history.
Schedule-only input is the default; other witnessed event kinds require opt-in.
"""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime

from merge_conflict_controller import operation_key

MAX_RUNS = 100
MAX_BYTES = 16 * 1024 * 1024
MAX_ITEMS = 10000
CONCLUSIONS = frozenset(('success', 'failure', 'cancelled', 'timed_out', 'skipped',
                         'neutral', 'action_required', 'stale', 'startup_failure'))
DETECTION = ('clear', 'conflict', 'unknown', 'current_base_check_required')
STATUSES = ('clear', 'held', 'deferred', 'candidate_ready', 'agent_required', 'superseded')
PENDING = frozenset(('deferred', 'candidate_ready', 'agent_required'))
FIELDS = {'run_id', 'attempt', 'event', 'created_at', 'workflow_conclusion',
          'observer_conclusion', 'summary_json', 'summary_sha256'}
EVENTS = ('schedule', 'push', 'workflow_dispatch')
WINDOW_FIELDS = {'started_at', 'finished_at', 'elapsed_ns', 'timing_status', 'callback_status'}
MAX_PREPARATIONS = 4
MAX_OBSERVATIONS = 160


def _require(condition):
    if not condition:
        raise ValueError('invalid_service_evidence')


def _json(raw):
    def pairs(entries):
        result = {}
        for key, value in entries:
            _require(key not in result)
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('invalid_service_evidence')

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def _count(report, name, maximum=MAX_ITEMS):
    value = report.get(name)
    _require(type(value) is int and 0 <= value <= maximum)
    return value


def _stamp(value):
    _require(type(value) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value))
    return datetime.fromisoformat(value)


def _key(value):
    _require(type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value))
    return value


def _window(value, *, extra=()):
    _require(type(value) is dict and set(value) == WINDOW_FIELDS | set(extra)
             and value['callback_status'] in ('returned', 'raised')
             and value['timing_status'] in ('measured', 'clock_unavailable', 'clock_regressed'))
    started = None if value['started_at'] is None else _stamp(value['started_at'])
    finished = None if value['finished_at'] is None else _stamp(value['finished_at'])
    elapsed = value['elapsed_ns']
    if value['timing_status'] == 'measured':
        _require(type(elapsed) is int and 0 <= elapsed < 2**63
                 and started is not None and finished is not None and finished >= started)
        return started, finished
    _require(elapsed is None)
    return None


def _measurements(report, output):
    """Validate report-only callback windows and bind them to observed inputs.

    Initial observations are bounded by the discovery callback. Later exact
    keys must come from a refresh of an already known subject. Neither window
    is the provider's event time or proof of uninterrupted pending work.
    """
    if 'service_measurements' not in report:
        output['timing_unavailable_reports'] += 1
        return {}, []
    data = report['service_measurements']
    _require(type(data) is dict and set(data) == {'schema_version', 'discovery', 'observations',
             'preparations', 'dropped_observations', 'dropped_preparations'}
             and type(data['schema_version']) is int and data['schema_version'] == 1)
    output['measurement_reports'] += 1
    observations, preparations = data['observations'], data['preparations']
    _require(type(observations) is list and len(observations) <= MAX_OBSERVATIONS
             and type(preparations) is list and len(preparations) <= MAX_PREPARATIONS)
    dropped_observations = _count(data, 'dropped_observations', MAX_OBSERVATIONS)
    dropped_preparations = _count(data, 'dropped_preparations', MAX_PREPARATIONS)
    _require(len(preparations) + dropped_preparations == _count(report, 'preparations', MAX_PREPARATIONS))
    output['dropped_observation_measurements'] += dropped_observations
    output['dropped_preparation_measurements'] += dropped_preparations
    discovery = data['discovery']
    discovery_window = None if discovery is None else _window(discovery)
    initial = report.get('detections')
    _require(type(initial) is list and len(initial) <= MAX_ITEMS)
    known, windows = {}, {}
    for row in initial:
        _require(type(row) is dict and type(row.get('repository_id')) is int
                 and row['repository_id'] > 0 and type(row.get('number')) is int and row['number'] > 0)
        key = _key(row.get('operation_key'))
        _require(key not in known and key == operation_key(row, report.get('policy_sha256')))
        known[key] = (row['repository_id'], row['number'])
        if discovery_window is not None and discovery['callback_status'] == 'returned':
            windows[key] = discovery_window
    if discovery is None or discovery['callback_status'] != 'returned':
        _require(not initial and not observations and not preparations)
    all_windows = [] if discovery is None else [discovery]
    for row in observations:
        window = _window(row, extra=('operation_key', 'observed_key'))
        key = _key(row['operation_key'])
        _require(key in known)
        observed = row['observed_key']
        if row['callback_status'] == 'raised':
            _require(observed is None)
        elif observed is not None:
            _key(observed)
            _require(observed not in known or known[observed] == known[key])
            known[observed] = known[key]
            if window is not None:
                # One sample per exact operation per run: use its first
                # completed observation, retaining the original full window.
                windows.setdefault(observed, window)
        all_windows.append(row)
    elapsed, prepared_repositories = [], set()
    for row in preparations:
        _window(row, extra=('operation_key',))
        key = _key(row['operation_key'])
        _require(key in known and known[key][0] not in prepared_repositories)
        prepared_repositories.add(known[key][0])
        output['preparation_measurements'] += 1
        output['raised_preparation_callbacks'] += row['callback_status'] == 'raised'
        if row['elapsed_ns'] is None:
            output['unknown_preparation_measurements'] += 1
        else:
            elapsed.append(row['elapsed_ns'])
        all_windows.append(row)
    for row in all_windows:
        output['clock_unavailable_windows'] += row['timing_status'] == 'clock_unavailable'
        output['clock_regressed_windows'] += row['timing_status'] == 'clock_regressed'
    return windows, elapsed


def summarize(rows, *, include_observed_runs=False):
    """Measure a supplied sample; the default still accepts only schedule runs."""
    _require(type(rows) is list and 0 < len(rows) <= MAX_RUNS)
    _require(type(include_observed_runs) is bool)
    output = dict.fromkeys(('scheduled_runs', 'observed_runs', 'workflow_successes', 'observer_successes',
                            'missing_reports', 'partial_reports', 'complete_public_observations',
                            'detection_measured_runs', 'repository_observations',
                            'archived_repository_observations', 'pr_observations', 'preparations',
                            'api_requests', 'reported_deduplications', 'deduplication_known_results',
                            'unbound_results', 'unprocessed_snapshot_observations',
                            'queue_persistence_measured_runs', 'queue_persisted_runs',
                            'measurement_reports', 'timing_unavailable_reports',
                            'preparation_measurements', 'unknown_preparation_measurements',
                            'raised_preparation_callbacks', 'dropped_observation_measurements',
                            'dropped_preparation_measurements', 'clock_unavailable_windows',
                            'clock_regressed_windows'), 0)
    statuses, detections = dict.fromkeys(STATUSES, 0), dict.fromkeys(DETECTION, 0)
    events = dict.fromkeys(EVENTS, 0)
    run_ids, operations, pending = set(), set(), {}
    measured_pending, elapsed = {}, []
    times, total_bytes = [], 0
    for row in rows:
        _require(type(row) is dict and set(row) == FIELDS
                 and type(row['run_id']) is int and 0 < row['run_id'] < 2**63
                 and row['run_id'] not in run_ids and type(row['attempt']) is int
                 and row['attempt'] == 1
                 and row['event'] in (EVENTS if include_observed_runs else ('schedule',))
                 and row['workflow_conclusion'] in CONCLUSIONS
                 and row['observer_conclusion'] in CONCLUSIONS)
        run_ids.add(row['run_id'])
        time = _stamp(row['created_at'])
        if row['event'] == 'schedule':
            times.append(time)
            output['scheduled_runs'] += 1
        output['observed_runs'] += 1
        events[row['event']] += 1
        output['workflow_successes'] += row['workflow_conclusion'] == 'success'
        output['observer_successes'] += row['observer_conclusion'] == 'success'
        if row['summary_json'] is None:
            _require(row['summary_sha256'] is None)
            output['missing_reports'] += 1
            output['timing_unavailable_reports'] += 1
            continue
        raw = row['summary_json']
        _require(type(raw) is str and len(raw) <= MAX_BYTES)
        encoded = raw.encode('utf-8')
        total_bytes += len(encoded)
        _require(total_bytes <= MAX_BYTES and hashlib.sha256(encoded).hexdigest() == row['summary_sha256'])
        report = _json(raw)
        _require(type(report) is dict and type(report.get('schema_version')) is int
                 and report['schema_version'] == 1 and report.get('scope') == 'public_owner'
                 and all(report.get(k) is False for k in ('private_estate_coverage', 'model_execution',
                                                          'write_authorized', 'merge_authorized'))
                 and type(report.get('coverage_complete')) is bool
                 and type(report.get('enumeration_complete')) is bool)
        windows, durations = _measurements(report, output)
        elapsed.extend(durations)
        if (report['coverage_complete'] is not True or report['enumeration_complete'] is not True
                or row['observer_conclusion'] != 'success'):
            output['partial_reports'] += 1
            continue
        repos = _count(report, 'repositories_observed')
        archived = _count(report, 'archived_repositories_observed')
        prs = _count(report, 'open_prs_observed')
        snapshots = _count(report, 'repair_snapshots_observed')
        _require(archived <= repos and _count(report, 'unavailable_target_count') == 0
                 and snapshots == prs)
        results = report.get('results')
        _require(type(results) is list and len(results) <= snapshots)
        output['complete_public_observations'] += 1
        output['repository_observations'] += repos
        output['archived_repository_observations'] += archived
        output['pr_observations'] += prs
        output['preparations'] += _count(report, 'preparations')
        output['api_requests'] += _count(report, 'api_requests')
        output['unprocessed_snapshot_observations'] += snapshots - len(results)
        # Historical schema-1 reports predate detection-first and queue status.
        # Missing measurement must not turn into zero confirmed conflicts.
        if 'detection_complete' in report or 'detection_counts' in report:
            counts = report.get('detection_counts')
            _require(report.get('detection_complete') is True and type(counts) is dict
                     and set(counts) == set(DETECTION)
                     and sum(_count(counts, k) for k in DETECTION) == snapshots)
            output['detection_measured_runs'] += 1
            for key in DETECTION:
                detections[key] += counts[key]
        if 'queue_status' in report:
            output['queue_persistence_measured_runs'] += 1
            output['queue_persisted_runs'] += report['queue_status'] == 'persisted'
        seen = set()
        for result in results:
            _require(type(result) is dict and result.get('status') in STATUSES)
            status = result['status']
            statuses[status] += 1
            if 'deduplicated' in result:
                _require(type(result['deduplicated']) is bool)
                output['deduplication_known_results'] += 1
                output['reported_deduplications'] += result['deduplicated']
            key = result.get('key')
            if key is None:
                output['unbound_results'] += 1
                continue
            _require(type(key) is str and re.fullmatch(r'[0-9a-f]{64}', key) and key not in seen)
            seen.add(key)
            operations.add(key)
            if status in PENDING:
                first, last = pending.get(key, (time, time))
                pending[key] = min(first, time), max(last, time)
                if key in windows:
                    measured_pending.setdefault(key, []).append((time, windows[key][1]))
    times.sort()
    repeated = [int((b - a).total_seconds()) for a, b in pending.values() if a != b]
    measured_spans, clock_order_unknown = [], 0
    for samples in measured_pending.values():
        samples.sort()
        if any(b[1] < a[1] or (b[0] == a[0] and b[1] != a[1])
               for a, b in zip(samples, samples[1:])):
            clock_order_unknown += 1
        elif len(samples) > 1 and samples[-1][1] > samples[0][1]:
            measured_spans.append(int((samples[-1][1] - samples[0][1]).total_seconds()))
    return {**output, 'schema_version': 1,
            'scope': 'saved_public_observation_sample' if include_observed_runs else 'saved_public_schedule_sample',
            'event_counts': events,
            'result_counts': statuses, 'unique_operation_keys': len(operations),
            'detection_counts': detections if output['detection_measured_runs'] else None,
            'max_scheduled_gap_seconds': max((int((b - a).total_seconds())
                                               for a, b in zip(times, times[1:])), default=None),
            'repeated_pending_operations': len(repeated),
            'max_observed_pending_span_seconds': max(repeated, default=None),
            'observed_pending_span_basis': 'workflow_created_at_proxy',
            'measured_pending_span_basis': 'first_callback_completion_utc_per_run',
            'repeated_measured_pending_operations': len(measured_spans),
            'max_measured_pending_span_seconds': max(measured_spans, default=None),
            'pending_clock_order_unknown_operations': clock_order_unknown,
            'wall_clock_synchronization_verified': False,
            'preparation_elapsed_ns': {'samples': len(elapsed), 'total': sum(elapsed) if elapsed else None,
                                      'minimum': min(elapsed, default=None), 'maximum': max(elapsed, default=None)},
            'publication_count': None, 'pending_age_verified': False,
            'sample_completeness_verified': False, 'provider_provenance_verified': False,
            'estate_service_qualified': False, 'private_estate_coverage': False,
            'write_authorized': False, 'merge_authorized': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--include-observed-runs', action='store_true',
                        help='Also accept saved push and workflow_dispatch samples; never infer cadence.')
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        _require(len(raw) <= MAX_BYTES)
        result = summarize(_json(raw), include_observed_runs=args.include_observed_runs)
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        print('{"status":"invalid_service_evidence"}')
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
