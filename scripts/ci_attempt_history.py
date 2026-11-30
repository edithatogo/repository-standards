"""Bounded retrospective CI attempt history; metadata observations, not causal diagnosis."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta

from inventory_coverage import CoverageError, _id, _matches, _pages, _time

MAX_PAGES = 5
MAX_PRIOR_PER_RUN = 4
MAX_HISTORY_READS = 100
FAILURES = ('failure', 'startup_failure', 'timed_out')
CATEGORIES = ('success', *FAILURES, 'cancelled', 'neutral', 'skipped', 'stale',
              'action_required', 'pending', 'unknown')
PENDING = ('queued', 'in_progress', 'waiting', 'requested', 'pending')


class HistoryError(ValueError):
    """Fixed reason, never provider payload."""


def _identity(row, repository, repository_id, cutoff):
    if not isinstance(row, dict) or not isinstance(row.get('repository'), dict):
        raise HistoryError('invalid_run')
    repo = row['repository']
    if (not _id(repo.get('id')) or repo['id'] != repository_id or repo.get('full_name') != repository
            or not all(_id(row.get(k)) for k in ('id', 'workflow_id', 'run_attempt'))
            or not _matches(row.get('head_sha'), r'[0-9a-f]{40}')
            or not _matches(row.get('event'), r'[a-z_]{1,60}')
            or not _time(row.get('created_at')) <= _time(row.get('updated_at')) <= cutoff):
        raise HistoryError('invalid_run')
    return (row['id'], row['workflow_id'], row['head_sha'], row['event'])


def _category(row):
    status, result = row.get('status'), row.get('conclusion')
    if status == 'completed' and result in CATEGORIES[:-2]:
        return result
    if status in PENDING and result is None:
        return 'pending'
    return 'unknown'


def collect(get, *, repository, repository_id, start, end, observed_at):
    """One run-creation cohort, observed retrospectively, with bounded prior attempts.

    Provider identity and transport are caller-trusted. Listing is not an atomic
    historical snapshot. Prior attempts are looked up by exact run and attempt;
    a changed reread invalidates that run's entire observed sequence.
    """
    if (not _matches(repository, r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}')
            or any(part in ('.', '..') for part in repository.split('/')) or not _id(repository_id)):
        raise HistoryError('invalid_repository')
    begin, finish, cutoff = map(_time, (start, end, observed_at))
    if not timedelta(0) < finish - begin <= timedelta(days=1) or finish > cutoff:
        raise HistoryError('invalid_window')
    prefix = f'repos/{repository}/actions/runs'
    rows = _pages(get, prefix, 'workflow_runs', {'created': f'{start}..{end}'}, MAX_PAGES)
    latest, attempts = Counter(), Counter()
    groups = defaultdict(set)
    failed_runs = set()
    expected = missing = unstable = recovered = reads = 0
    for row in sorted(rows, key=lambda r: r['id']):
        identity = _identity(row, repository, repository_id, cutoff)
        created = _time(row['created_at'])
        if not begin <= created <= finish:
            raise HistoryError('run_outside_window')
        count = row['run_attempt']
        expected += count
        current = _category(row)
        prior = []
        if count > 1 and count - 1 <= MAX_PRIOR_PER_RUN and reads + count <= MAX_HISTORY_READS:
            for attempt in range(1, count):
                reads += 1
                try:
                    item = get(f'{prefix}/{row["id"]}/attempts/{attempt}', {})
                    if (_identity(item, repository, repository_id, cutoff) != identity
                            or item['run_attempt'] != attempt or item.get('status') != 'completed'
                            or not created <= _time(item['created_at']) <= _time(item['updated_at']) <= _time(row['updated_at'])
                            or prior and _time(item['updated_at']) < prior[-1][1]):
                        raise HistoryError('prior_identity_or_time_mismatch')
                    prior.append((_category(item), _time(item['updated_at'])))
                except (CoverageError, HistoryError):
                    continue
            reads += 1
            try:
                fresh = get(f'{prefix}/{row["id"]}', {})
                if (_identity(fresh, repository, repository_id, cutoff) != identity
                        or any(fresh.get(k) != row.get(k) for k in ('run_attempt', 'status', 'conclusion', 'created_at', 'updated_at'))):
                    raise HistoryError('run_changed')
            except (CoverageError, HistoryError):
                unstable += 1
                missing += count - 1
                latest['unknown'] += 1
                continue
        missing += count - 1 - len(prior)
        labels = [label for label, _ in prior] + [current]
        latest[current] += 1
        attempts.update(labels)
        observed_failures = set(labels) & set(FAILURES)
        if observed_failures:
            failed_runs.add(row['id'])
            for label in observed_failures:
                groups[row['workflow_id'], label].add(row['id'])
        if current == 'success' and len(prior) == count - 1 and not ({'unknown', 'pending'} & set(labels)) and observed_failures:
            recovered += 1
    sizes = [len(ids) for ids in groups.values()]
    return {'schema_version': 1, 'scope': 'retrospective_run_creation_cohort',
            'window_start': start, 'window_end': end, 'observation_cutoff': observed_at,
            'listed_runs': len(rows), 'latest': {k: latest[k] for k in CATEGORIES},
            'expected_attempts_at_listing': expected, 'attempts': {k: attempts[k] for k in CATEGORIES},
            'missing_prior_attempts': missing, 'unstable_runs': unstable, 'history_reads': reads,
            'unobserved_attempts': expected - sum(attempts.values()),
            'attempt_history_complete': bool(rows) and not (missing or unstable or attempts['unknown'] or attempts['pending']),
            'distinct_failed_runs': len(failed_runs), 'failed_then_successful_runs': recovered,
            'recurring_workflow_failure_groups': sum(n >= 2 for n in sizes),
            'max_distinct_runs_per_failure_group': max(sizes, default=0),
            'input_provenance_verified': False, 'atomic_snapshot_verified': False,
            'causal_attribution_verified': False, 'write_authorized': False}


def main():
    from inventory_coverage import gh_get
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', type=int, required=True)
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    args = parser.parse_args()
    try:
        result = collect(gh_get, repository=args.repository, repository_id=args.repository_id,
                         start=args.start, end=args.end, observed_at=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'))
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0 if result['attempt_history_complete'] else 2
    except (CoverageError, HistoryError):
        print(json.dumps({'status': 'held_incomplete_observation', 'write_authorized': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
