#!/usr/bin/env python3
"""Bounded read-only GitHub inventory metadata acquisition; no archive or write authority."""

import argparse
import json
import os
import re
import selectors
import subprocess
import time
from datetime import UTC, datetime, timedelta


WORKFLOW = '.github/workflows/pr-integration-plan.yml'
PAGE_SIZE = 100
MAX_PAGES = 5
MAX_TARGET_RUNS = 50
MAX_RESPONSE = 16 * 1024 * 1024
INTERVAL = 6 * 3600
STATES = ('artifact_available', 'artifact_missing', 'artifact_expired', 'artifact_invalid',
          'artifact_unavailable', 'run_failed', 'run_pending', 'run_unknown')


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


def _artifact_observation(get, prefix, row, repository_id):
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
    except CoverageError:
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


def observe(get, *, repository, repository_id, workflow_id, start, end):
    """Return the public report and private candidates from one bounded metadata pass."""
    if (not _matches(repository, r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
            or not _id(repository_id) or not _id(workflow_id)):
        raise CoverageError('invalid_trusted_identity')
    begin, finish = _time(start), _time(end)
    if not timedelta(0) < finish - begin <= timedelta(days=7):
        raise CoverageError('invalid_window')
    prefix = f'repos/{repository}/actions'
    rows = _pages(get, f'{prefix}/runs', 'workflow_runs', {'created': f'{start}..{end}'}, MAX_PAGES)
    target = [row for row in rows if _target(row, repository, repository_id, workflow_id, begin, finish)]
    if len(target) > MAX_TARGET_RUNS:
        raise CoverageError('target_run_budget')
    states = dict.fromkeys(STATES, 0)
    available, scheduled, candidates = [], [], []
    for row in target:
        state, artifact = _artifact_observation(get, prefix, row, repository_id)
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
            'run_listing_complete': True, 'artifact_listing_complete': not states['artifact_unavailable'],
            'states': states, 'all_target_runs_have_available_artifact': bool(target) and len(available) == len(target),
            'latest_available_run_age_seconds': int((finish - max(available)).total_seconds()) if available else None,
            'schedule_gaps': {'nominal_interval_seconds': INTERVAL, 'intervals': len(gaps),
                              'max_seconds': max(gaps) if gaps else None,
                              'over_nominal_interval': sum(g > INTERVAL for g in gaps), 'missed_schedule_count': None},
            'historical_attempts_complete': False, 'archive_bytes_verified': False,
            'attestation_verified': False, 'write_authorized': False}
    return report, candidates


def collect(get, **context):
    """Collect latest run attempts; public metadata-only contract remains unchanged."""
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
    deadline = time.monotonic() + timeout
    process = None
    try:
        process = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        content = bytearray()
        with selectors.DefaultSelector() as ready:
            ready.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not ready.select(remaining):
                    raise CoverageError('provider_unavailable')
                chunk = os.read(process.stdout.fileno(), min(65536, limit + 1 - len(content)))
                if not chunk:
                    break
                content.extend(chunk)
                if len(content) > limit:
                    raise CoverageError('provider_unavailable')
        remaining = deadline - time.monotonic()
        if remaining <= 0 or process.wait(timeout=remaining) != 0:
            raise CoverageError('provider_unavailable')
        return bytes(content)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise CoverageError('provider_unavailable') from None
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()


def gh_get(path, query):
    """Only generated GET paths; provider stderr and bodies never enter error reports."""
    try:
        return json.loads(gh_read(path, query, MAX_RESPONSE))
    except (ValueError, RecursionError):
        raise CoverageError('provider_unavailable') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--workflow-id', required=True, type=int)
    parser.add_argument('--start')
    parser.add_argument('--end')
    args = parser.parse_args(argv)
    now = datetime.now(UTC).replace(microsecond=0)
    try:
        if (args.start is None) != (args.end is None):
            raise CoverageError('invalid_window')
        start = args.start or (now - timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
        end = args.end or now.strftime('%Y-%m-%dT%H:%M:%SZ')
        if _time(end) > now:
            raise CoverageError('future_window')
        report = collect(gh_get, repository=args.repository, repository_id=args.repository_id,
                         workflow_id=args.workflow_id, start=start, end=end)
    except CoverageError as error:
        print(json.dumps({'schema_version': 1, 'run_listing_complete': False,
                          'reason': str(error), 'write_authorized': False}))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['artifact_listing_complete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
