#!/usr/bin/env python3
"""Bounded read-only GitHub inventory metadata acquisition; no archive or write authority."""

import argparse
import json
import os
import re
from datetime import UTC, datetime, timedelta

from bounded_process import ProcessError, run_bounded


WORKFLOW = '.github/workflows/pr-integration-plan.yml'
PAGE_SIZE = 100
MAX_PAGES = 5
MAX_RUN_REQUESTS = 20
MAX_RUN_ROWS = 2000
MAX_RUN_WINDOWS = 15
MAX_TARGET_RUNS = 50
MAX_RESPONSE = 16 * 1024 * 1024
INTERVAL = 6 * 3600
STATES = ('artifact_available', 'artifact_missing', 'artifact_expired', 'artifact_invalid',
          'artifact_unavailable', 'run_failed', 'run_pending', 'run_unknown')
ARTIFACT_UNAVAILABLE_REASONS = (
    'provider_unavailable', 'invalid_listing', 'listing_changed_or_budget',
    'incomplete_listing', 'invalid_or_duplicate_identity', 'listing_budget',
)


class CoverageError(ValueError):
    """Fixed reason, never raw provider output."""


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _time(value):
    if not _matches(value, r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z'):
        raise CoverageError('invalid_timestamp')
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise CoverageError('invalid_timestamp') from None


def _pages(get, path, field, query, max_pages):
    total, rows, seen = None, [], set()
    for page in range(1, max_pages + 1):
        result = get(path, dict(query, per_page=PAGE_SIZE, page=page))
        if not isinstance(result, dict):
            raise CoverageError('invalid_listing')
        count, batch = result.get('total_count'), result.get(field)
        if (type(count) is not int or not 0 <= count <= max_pages * PAGE_SIZE
                or total is not None and count != total or not isinstance(batch, list)):
            raise CoverageError('listing_changed_or_budget')
        total = count
        if len(batch) != min(PAGE_SIZE, total - len(rows)):
            raise CoverageError('incomplete_listing')
        for row in batch:
            if not isinstance(row, dict) or not _id(row.get('id')) or row['id'] in seen:
                raise CoverageError('invalid_or_duplicate_identity')
            seen.add(row['id'])
        rows.extend(batch)
        if len(rows) == total:
            return rows
    raise CoverageError('listing_budget')


def _target(row, repository, repository_id, workflow_id, start, end):
    repo = row.get('repository')
    if (not isinstance(repo, dict) or not _id(repo.get('id')) or repo['id'] != repository_id
            or repo.get('full_name') != repository or not start <= _time(row.get('created_at')) <= end
            or not _id(row.get('workflow_id')) or not isinstance(row.get('path'), str)):
        raise CoverageError('invalid_run_identity')
    by_id, by_path = row['workflow_id'] == workflow_id, row['path'] == WORKFLOW
    if by_id != by_path:
        raise CoverageError('workflow_identity_drift')
    if not by_id:
        return False
    head = row.get('head_repository')
    if (not isinstance(head, dict) or not _id(head.get('id')) or head['id'] != repository_id
            or row.get('head_branch') != 'main' or not _id(row.get('run_attempt'))
            or not _matches(row.get('head_sha'), r'[0-9a-f]{40}')
            or row.get('event') not in ('schedule', 'push', 'workflow_dispatch')):
        raise CoverageError('invalid_target_run')
    return True


def _run_listing(get, prefix, repository, repository_id, workflow_id, begin, finish, *,
                 target_workflow_only=False):
    """Partition verified run overflow only; all probes share one finite budget."""
    ledger = {'complete': False, 'requests': 0, 'rows_received': 0, 'windows': [],
              'max_requests': MAX_RUN_REQUESTS, 'max_rows': MAX_RUN_ROWS,
              'max_windows': MAX_RUN_WINDOWS, 'max_rows_per_window': MAX_PAGES * PAGE_SIZE}
    seen = set()
    workflow_path = f'{prefix}/workflows/{workflow_id}'
    runs_path = f'{workflow_path}/runs' if target_workflow_only else f'{prefix}/runs'

    def reserve_request():
        if ledger['requests'] >= MAX_RUN_REQUESTS:
            raise CoverageError('run_request_budget')
        ledger['requests'] += 1

    def check_sample(sample, by_id, phase):
        # Aggregate fixed categories only: never retain provider IDs or values.
        counts = {'phase': phase, 'sample_size': len(sample), 'missing': 0,
                  'state_changed': 0, 'updated_at_changed': 0, 'other_metadata_changed': 0}
        missing = object()
        state_fields = ('status', 'conclusion')
        classified_fields = {*state_fields, 'updated_at'}
        for original in sample:
            current = by_id.get(original['id'])
            if current is None:
                counts['missing'] += 1
            elif original != current:
                counts['state_changed'] += int(any(original.get(k, missing) != current.get(k, missing)
                                                   for k in state_fields))
                counts['updated_at_changed'] += int(original.get('updated_at', missing)
                                                     != current.get('updated_at', missing))
                counts['other_metadata_changed'] += int(
                    {k: v for k, v in original.items() if k not in classified_fields}
                    != {k: v for k, v in current.items() if k not in classified_fields})
        if any(counts[key] for key in ('missing', 'state_changed', 'updated_at_changed',
                                       'other_metadata_changed')):
            ledger['sample_diagnostic'] = counts
            raise CoverageError('run_listing_changed')

    def page(start, end, number, expected=None):
        if ledger['requests'] >= MAX_RUN_REQUESTS:
            raise CoverageError('run_request_budget')
        # Reserve a full page before issuing a request, including probes/rechecks.
        if ledger['rows_received'] + PAGE_SIZE > MAX_RUN_ROWS:
            raise CoverageError('run_row_budget')
        reserve_request()
        response = get(runs_path, {'created': f'{start}..{end}',
                                        'per_page': PAGE_SIZE, 'page': number})
        if not isinstance(response, dict):
            raise CoverageError('invalid_listing')
        total, batch = response.get('total_count'), response.get('workflow_runs')
        if not isinstance(batch, list) or len(batch) > PAGE_SIZE:
            raise CoverageError('incomplete_listing')
        ledger['rows_received'] += len(batch)
        if type(total) is not int or total < 0:
            raise CoverageError('invalid_listing_count')
        if expected is not None and total != expected:
            raise CoverageError('run_listing_changed')
        if len(batch) != min(PAGE_SIZE, max(0, total - (number - 1) * PAGE_SIZE)):
            raise CoverageError('incomplete_listing')
        identities = set()
        lower, upper = _time(start), _time(end)
        for row in batch:
            if not isinstance(row, dict) or not _id(row.get('id')) or row['id'] in identities:
                raise CoverageError('invalid_or_duplicate_identity')
            identities.add(row['id'])
            is_target = _target(row, repository, repository_id, workflow_id, lower, upper)
            if target_workflow_only and not is_target:
                raise CoverageError('workflow_identity_drift')
        return total, batch

    def window(lower, upper):
        if len(ledger['windows']) >= MAX_RUN_WINDOWS:
            raise CoverageError('run_window_budget')
        start, end = (value.strftime('%Y-%m-%dT%H:%M:%SZ') for value in (lower, upper))
        entry = {'start': start, 'end': end, 'status': 'pending'}
        ledger['windows'].append(entry)
        total, first = page(start, end, 1)
        entry['total_count'] = total
        if total > MAX_RUN_ROWS:
            raise CoverageError('run_row_budget')
        if total > MAX_PAGES * PAGE_SIZE:
            if lower == upper:
                raise CoverageError('unsplittable_run_window')
            entry['status'] = 'partitioned'
            seconds = int((upper - lower).total_seconds()) + 1
            # Counts requiring more than two leaves skip querying intermediate halves.
            parts = min(4 if total > 2 * MAX_PAGES * PAGE_SIZE else 2, seconds)
            offsets = [(seconds * i + parts - 1) // parts for i in range(parts + 1)]
            rows = []
            for first_second, after_last in zip(offsets, offsets[1:]):
                rows.extend(window(lower + timedelta(seconds=first_second),
                                   lower + timedelta(seconds=after_last - 1)))
            if len(rows) != total:
                raise CoverageError('run_listing_changed')
            by_id = {row['id']: row for row in rows}
            check_sample(first, by_id, 'initial')
            # A bounded final parent observation detects changes during subdivision.
            _, last = page(start, end, 1, total)
            check_sample(last, by_id, 'final')
            entry['status'] = 'partitioned_complete'
            return rows
        rows, batch = [], first
        for number in range(1, MAX_PAGES + 1):
            if number > 1:
                _, batch = page(start, end, number, total)
            for row in batch:
                if row['id'] in seen:
                    raise CoverageError('invalid_or_duplicate_identity')
                seen.add(row['id'])
            rows.extend(batch)
            if len(rows) == total:
                entry['status'] = 'complete'
                return rows
        raise CoverageError('listing_budget')

    try:
        if target_workflow_only:
            # Identity is verified even when the run listing is empty.
            # Charge the extra metadata GET against the same request budget.
            reserve_request()
            identity = get(workflow_path, {})
            if (not isinstance(identity, dict) or not _id(identity.get('id'))
                    or identity['id'] != workflow_id or identity.get('path') != WORKFLOW):
                raise CoverageError('workflow_identity_drift')
        rows = window(begin, finish)
    except CoverageError as error:
        for entry in ledger['windows']:
            if entry['status'] in ('pending', 'partitioned'):
                entry['status'] = 'incomplete'
        error.run_listing = ledger
        raise
    ledger['complete'] = True
    return rows, ledger


def _artifact_observation(get, prefix, row, repository_id, *, unavailable_reasons=None):
    status, conclusion = row.get('status'), row.get('conclusion')
    if status != 'completed':
        state = 'run_pending' if status in ('queued', 'in_progress', 'waiting', 'requested', 'pending') and conclusion is None else 'run_unknown'
        return state, None
    if conclusion != 'success':
        state = 'run_failed' if conclusion in ('failure', 'cancelled', 'timed_out', 'action_required',
            'neutral', 'skipped', 'stale', 'startup_failure') else 'run_unknown'
        return state, None
    try:
        artifacts = _pages(get, f"{prefix}/runs/{row['id']}/artifacts", 'artifacts', {}, 1)
    except CoverageError as error:
        if unavailable_reasons is not None:
            # Only the collector's fixed error codes may become public keys.
            # Never persist a provider response, identifier, or raw exception.
            reason = str(error)
            if reason not in ARTIFACT_UNAVAILABLE_REASONS:
                reason = 'other'
            unavailable_reasons[reason] = unavailable_reasons.get(reason, 0) + 1
        return 'artifact_unavailable', None
    expected = f"pr-integration-plan-{row['id']}-{row['run_attempt']}"
    matches = [a for a in artifacts if a.get('name') == expected]
    if not matches:
        return 'artifact_missing', None
    if len(matches) != 1:
        return 'artifact_invalid', None
    a = matches[0]
    arun = a.get('workflow_run')
    if (not isinstance(arun, dict) or any(not _id(arun.get(k)) for k in
            ('id', 'repository_id', 'head_repository_id')) or arun['id'] != row['id']
            or arun['repository_id'] != repository_id or arun['head_repository_id'] != repository_id
            or arun.get('head_branch') != 'main' or arun.get('head_sha') != row['head_sha']
            or type(a.get('expired')) is not bool or type(a.get('size_in_bytes')) is not int
            or not 0 < a['size_in_bytes'] <= 256 * 1024
            or not _matches(a.get('digest'), r'sha256:[0-9a-f]{64}')):
        return 'artifact_invalid', None
    return ('artifact_expired', None) if a['expired'] else ('artifact_available', a)


def observe(get, *, repository, repository_id, workflow_id, start, end,
            target_workflow_only=False):
    """Return the public report and private candidates from one bounded metadata pass."""
    if (not _matches(repository, r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
            or not _id(repository_id) or not _id(workflow_id)):
        raise CoverageError('invalid_trusted_identity')
    if type(target_workflow_only) is not bool:
        raise CoverageError('invalid_listing_scope')
    begin, finish = _time(start), _time(end)
    if not timedelta(0) < finish - begin <= timedelta(days=7):
        raise CoverageError('invalid_window')
    prefix = f'repos/{repository}/actions'
    rows, listing = _run_listing(get, prefix, repository, repository_id, workflow_id, begin, finish,
                                 target_workflow_only=target_workflow_only)
    target = [row for row in rows if _target(row, repository, repository_id, workflow_id, begin, finish)]
    if len(target) > MAX_TARGET_RUNS:
        error = CoverageError('target_run_budget')
        if target_workflow_only:
            error.budget_diagnostic = {'target_runs_observed': len(target),
                                       'max_target_runs': MAX_TARGET_RUNS}
        raise error
    states = dict.fromkeys(STATES, 0)
    unavailable_reasons = {}
    available, scheduled, candidates = [], [], []
    for row in target:
        state, artifact = _artifact_observation(
            get, prefix, row, repository_id,
            **({'unavailable_reasons': unavailable_reasons} if target_workflow_only else {}))
        states[state] += 1
        created = _time(row['created_at'])
        if row['event'] == 'schedule':
            scheduled.append(created)
        if state == 'artifact_available':
            available.append(created)
            candidates.append((row, artifact))
    scheduled.sort()
    gaps = [int((b - a).total_seconds()) for a, b in zip(scheduled, scheduled[1:])]
    report = {'schema_version': 1, 'window_start': start, 'window_end': end,
            'provider_runs': len(rows), 'target_runs': len(target), 'scheduled_runs': len(scheduled),
            'run_listing_complete': True, 'run_listing': listing,
            'artifact_listing_complete': not states['artifact_unavailable'],
            'states': states, 'all_target_runs_have_available_artifact': bool(target) and len(available) == len(target),
            'latest_available_run_age_seconds': int((finish - max(available)).total_seconds()) if available else None,
            'schedule_gaps': {'nominal_interval_seconds': INTERVAL, 'intervals': len(gaps),
                              'max_seconds': max(gaps) if gaps else None,
                              'over_nominal_interval': sum(g > INTERVAL for g in gaps), 'missed_schedule_count': None},
            'historical_attempts_complete': False, 'archive_bytes_verified': False,
            'attestation_verified': False, 'write_authorized': False}
    if target_workflow_only:
        # Version 2 denotes a different denominator, not an estate census.
        report.update(schema_version=2, run_listing_scope='target_workflow', provider_runs=None,
                      artifact_unavailable_reasons=unavailable_reasons)
    return report, candidates


def collect(get, **context):
    """Collect latest run attempts; scope-specific metadata only, not archive acceptance."""
    return observe(get, **context)[0]


def gh_read(path, query, limit, *, timeout=30):
    """Stream a fixed GET endpoint with an in-flight byte cap and process deadline."""
    if type(limit) is not int or not 0 < limit <= MAX_RESPONSE or not 0 < timeout <= 60:
        raise CoverageError('invalid_transport_budget')
    args = ['gh', 'api', '--hostname', 'github.com', '--method', 'GET', path]
    for key, value in query.items():
        args.extend(['-f', f'{key}={value}'])
    env = dict(os.environ, GH_PROMPT_DISABLED='1', GH_NO_UPDATE_NOTIFIER='1',
               GH_NO_EXTENSION_UPDATE_NOTIFIER='1')
    try:
        return run_bounded(args, env=env, limit=limit, timeout=timeout)
    except ProcessError:
        raise CoverageError('provider_unavailable') from None


def gh_get(path, query):
    """Only generated GET paths; provider stderr and bodies never enter error reports."""
    try:
        return json.loads(gh_read(path, query, MAX_RESPONSE))
    except (ValueError, RecursionError):
        raise CoverageError('provider_unavailable') from None


def closed_six_hour_window(now):
    """Select the last completed, nonoverlapping UTC six-hour interval."""
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise CoverageError('invalid_window')
    current = now.astimezone(UTC)
    boundary = current.replace(hour=(current.hour // 6) * 6,
                               minute=0, second=0, microsecond=0)
    begin, finish = boundary - timedelta(hours=6), boundary - timedelta(seconds=1)
    return tuple(value.strftime('%Y-%m-%dT%H:%M:%SZ') for value in (begin, finish))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--workflow-id', required=True, type=int)
    parser.add_argument('--start')
    parser.add_argument('--end')
    parser.add_argument('--target-workflow-only', action='store_true',
                        help='Observe only the identity-verified producer; no repository denominator.')
    parser.add_argument('--closed-six-hour-window', action='store_true',
                        help='Observe the last complete UTC six-hour interval (target scope only).')
    args = parser.parse_args(argv)
    now = datetime.now(UTC).replace(microsecond=0)
    validated_window = None
    try:
        if ((args.start is None) != (args.end is None)
                or args.start == '' or args.end == ''
                or args.closed_six_hour_window and args.start is not None):
            raise CoverageError('invalid_window')
        if args.closed_six_hour_window:
            if not args.target_workflow_only:
                raise CoverageError('invalid_listing_scope')
            start, end = closed_six_hour_window(now)
        else:
            start = args.start or (now - timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
            end = args.end or now.strftime('%Y-%m-%dT%H:%M:%SZ')
        begin, finish = _time(start), _time(end)
        if finish > now:
            raise CoverageError('future_window')
        if not timedelta(0) < finish - begin <= timedelta(days=7):
            raise CoverageError('invalid_window')
        validated_window = (start, end)
        report = collect(gh_get, repository=args.repository, repository_id=args.repository_id,
                         workflow_id=args.workflow_id, start=start, end=end,
                         target_workflow_only=args.target_workflow_only)
    except CoverageError as error:
        report = {'schema_version': 1, 'run_listing_complete': False,
                  'reason': str(error), 'write_authorized': False}
        if args.target_workflow_only:
            report.update(schema_version=2, run_listing_scope='target_workflow')
            if validated_window is not None:
                report.update(window_start=validated_window[0], window_end=validated_window[1])
            if hasattr(error, 'budget_diagnostic'):
                report['budget_diagnostic'] = error.budget_diagnostic
        if hasattr(error, 'run_listing'):
            report['run_listing'] = error.run_listing
        print(json.dumps(report))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['artifact_listing_complete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
