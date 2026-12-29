"""Measure saved public scheduled conflict-observer reports without operational authority.

The caller supplies already witnessed native run metadata and original summary
bytes. A matching digest is integrity evidence, not provider authentication.
Samples are observations, not a complete schedule or continuous service history.
"""

import hashlib
import json
import re
import sys
from datetime import datetime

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


def summarize(rows):
    """Return aggregate measures over a bounded, explicitly supplied schedule sample."""
    _require(type(rows) is list and 0 < len(rows) <= MAX_RUNS)
    output = dict.fromkeys(('scheduled_runs', 'workflow_successes', 'observer_successes',
                            'missing_reports', 'partial_reports', 'complete_public_observations',
                            'detection_measured_runs', 'repository_observations',
                            'archived_repository_observations', 'pr_observations', 'preparations',
                            'api_requests', 'reported_deduplications', 'deduplication_known_results',
                            'unbound_results', 'unprocessed_snapshot_observations',
                            'queue_persistence_measured_runs', 'queue_persisted_runs'), 0)
    statuses, detections = dict.fromkeys(STATUSES, 0), dict.fromkeys(DETECTION, 0)
    run_ids, operations, pending = set(), set(), {}
    times, total_bytes = [], 0
    for row in rows:
        _require(type(row) is dict and set(row) == FIELDS
                 and type(row['run_id']) is int and 0 < row['run_id'] < 2**63
                 and row['run_id'] not in run_ids and type(row['attempt']) is int
                 and row['attempt'] == 1 and row['event'] == 'schedule'
                 and row['workflow_conclusion'] in CONCLUSIONS
                 and row['observer_conclusion'] in CONCLUSIONS)
        run_ids.add(row['run_id'])
        time = _stamp(row['created_at'])
        times.append(time)
        output['scheduled_runs'] += 1
        output['workflow_successes'] += row['workflow_conclusion'] == 'success'
        output['observer_successes'] += row['observer_conclusion'] == 'success'
        if row['summary_json'] is None:
            _require(row['summary_sha256'] is None)
            output['missing_reports'] += 1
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
    times.sort()
    repeated = [int((b - a).total_seconds()) for a, b in pending.values() if a != b]
    return {**output, 'schema_version': 1, 'scope': 'saved_public_schedule_sample',
            'result_counts': statuses, 'unique_operation_keys': len(operations),
            'detection_counts': detections if output['detection_measured_runs'] else None,
            'max_scheduled_gap_seconds': max((int((b - a).total_seconds())
                                               for a, b in zip(times, times[1:])), default=None),
            'repeated_pending_operations': len(repeated),
            'max_observed_pending_span_seconds': max(repeated, default=None),
            'publication_count': None, 'pending_age_verified': False,
            'sample_completeness_verified': False, 'provider_provenance_verified': False,
            'estate_service_qualified': False, 'private_estate_coverage': False,
            'write_authorized': False, 'merge_authorized': False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        _require(len(raw) <= MAX_BYTES)
        result = summarize(_json(raw))
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        print('{"status":"invalid_service_evidence"}')
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
