"""Bounded retrospective CI attempt history; metadata observations, not causal diagnosis."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from inventory_coverage import CoverageError, _id, _matches, _pages, _time

MAX_PAGES = 5
MAX_PRIOR_PER_RUN = 4
MAX_HISTORY_READS = 100
FAILURES = ('failure', 'startup_failure', 'timed_out')
CATEGORIES = ('success', *FAILURES, 'cancelled', 'neutral', 'skipped', 'stale',
              'action_required', 'pending', 'unknown')
PENDING = ('queued', 'in_progress', 'waiting', 'requested', 'pending')
MAX_RUNTIME_ATTEMPTS = 20
MAX_RUNTIME_READS = 100
CACHE_RESULTS = ('exact_hit', 'partial_hit', 'restored', 'miss', 'unknown', 'not_executed')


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


def _seconds(start, end, cutoff):
    try:
        begin, finish = _time(start), _time(end)
        if begin <= finish <= cutoff:
            return int((finish - begin).total_seconds())
    except CoverageError:
        pass
    return None


def _measured(values):
    known = [value for value in values if value is not None]
    return {'sum': sum(known) if known else None, 'known': len(known), 'total': len(values)}


def _step_selection(selection):
    if selection is None:
        return {}
    if not isinstance(selection, dict) or len(selection) > MAX_RUNTIME_ATTEMPTS:
        raise HistoryError('invalid_step_selection')
    for path, names in selection.items():
        if (not _matches(path, r'\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml')
                or not isinstance(names, list) or len(names) > 100
                or any(not isinstance(name, str) or not 1 <= len(name) <= 240
                       or any(ord(c) < 32 for c in name) for name in names)
                or len(names) != len(set(names))):
            raise HistoryError('invalid_step_selection')
    return selection


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise HistoryError('duplicate_runtime_manifest_key')
        result[key] = value
    return result


def measure_runtime(get, *, repository, repository_id, attempts, observed_at,
                    setup_steps=None, cache_steps=None, cache_results=None):
    """Measure a preselected public run/attempt cohort without imputing missing work.

    Each attempt declares run_id, run_attempt and head_sha. Exact step names are
    selected per workflow path before measurement; composite internals remain
    outside that scope. Cache results are optional caller-supplied observations
    keyed by ``job_id:step_number``, each with result and evidence_sha256. Missing
    observations stay unknown. Their authenticity is not established here.

    Runner seconds sum job started/completed intervals, including failed and
    cancelled executions. They are neither billable minutes nor workflow wall
    time. Job creation delay includes dependency/scheduling delay without causal
    attribution; queue time starts at job creation. Completed zero-job runs do
    not establish zero runner usage. Rereads detect changes, not atomicity.
    """
    if (not _matches(repository, r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}')
            or any(part in ('.', '..') for part in repository.split('/')) or not _id(repository_id)):
        raise HistoryError('invalid_repository')
    cutoff = _time(observed_at)
    if not isinstance(attempts, list) or not 0 < len(attempts) <= MAX_RUNTIME_ATTEMPTS:
        raise HistoryError('invalid_runtime_sample')
    seen = set()
    for item in attempts:
        if (not isinstance(item, dict) or set(item) != {'run_id', 'run_attempt', 'head_sha'}
                or not all(_id(item.get(k)) for k in ('run_id', 'run_attempt'))
                or not _matches(item.get('head_sha'), r'[0-9a-f]{40}')
                or (item['run_id'], item['run_attempt']) in seen):
            raise HistoryError('invalid_runtime_sample')
        seen.add((item['run_id'], item['run_attempt']))
    setup_steps, cache_steps = map(_step_selection, (setup_steps, cache_steps))
    cache_results = {} if cache_results is None else cache_results
    if not isinstance(cache_results, dict) or len(cache_results) > 2000:
        raise HistoryError('invalid_cache_observation')
    for key, result in cache_results.items():
        if (not _matches(key, r'[1-9][0-9]*:[1-9][0-9]*') or not isinstance(result, dict)
                or set(result) != {'result', 'evidence_sha256'}
                or result['result'] not in CACHE_RESULTS[:4]
                or not _matches(result['evidence_sha256'], r'[0-9a-f]{64}')):
            raise HistoryError('invalid_cache_observation')
    reads = 0

    def bounded_get(path, query):
        nonlocal reads
        if reads >= MAX_RUNTIME_READS:
            raise HistoryError('runtime_read_budget')
        reads += 1
        return get(path, query)

    results, used_cache, all_job_ids = [], set(), set()
    setup_values, cache_counts = [], Counter()
    unmatched_setup = unmatched_cache = 0
    for expected in attempts:
        path = f'repos/{repository}/actions/runs/{expected["run_id"]}/attempts/{expected["run_attempt"]}'
        try:
            run = bounded_get(path, {})
            identity = _identity(run, repository, repository_id, cutoff)
            if (run['repository'].get('private') is not False
                    or run['id'] != expected['run_id'] or run['run_attempt'] != expected['run_attempt']
                    or run['head_sha'] != expected['head_sha'] or run.get('status') != 'completed'
                    or not _matches(run.get('path'), r'\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml')):
                raise HistoryError('runtime_attempt_mismatch')
            origin = run['created_at'] if run['run_attempt'] == 1 else run.get('run_started_at')
            run_cutoff = _time(run['updated_at'])
            if _seconds(run['created_at'], origin, run_cutoff) is None:
                raise HistoryError('invalid_runtime_attempt_start')
            jobs = _pages(bounded_get, path + '/jobs', 'jobs', {}, MAX_PAGES)
            reread = _pages(bounded_get, path + '/jobs', 'jobs', {}, MAX_PAGES)
            fresh = bounded_get(path, {})
            if (_identity(fresh, repository, repository_id, cutoff) != identity or jobs != reread
                    or fresh['repository'].get('private') is not False
                    or any(fresh.get(k) != run.get(k) for k in
                           ('run_attempt', 'path', 'status', 'conclusion', 'created_at', 'updated_at',
                            'run_started_at'))):
                raise HistoryError('runtime_observation_changed')
            output_jobs, observed_setup, observed_cache = [], set(), set()
            run_setup, run_cache, run_used_cache = [], Counter(), set()
            for job in jobs:
                if (any(job.get(k) != run[k] for k in ('run_attempt', 'head_sha'))
                        or job.get('run_id') != run['id'] or job['id'] in all_job_ids
                        or not isinstance(job.get('steps'), list) or len(job['steps']) > 1000):
                    raise HistoryError('runtime_job_mismatch')
                step_numbers = set()
                for step in job['steps']:
                    if (not isinstance(step, dict) or not _id(step.get('number'))
                            or step['number'] in step_numbers or not isinstance(step.get('name'), str)):
                        raise HistoryError('invalid_runtime_steps')
                    step_numbers.add(step['number'])
                skipped = job.get('status') == 'completed' and job.get('conclusion') == 'skipped' and not job['steps']
                queue = _seconds(job.get('created_at'), job.get('started_at'), run_cutoff)
                duration = _seconds(job.get('started_at'), job.get('completed_at'), run_cutoff)
                if skipped:
                    duration, queue = 0, None
                elif job.get('status') != 'completed' or job.get('conclusion') == 'skipped' or queue is None:
                    duration = None
                created_delay = _seconds(origin, job.get('created_at'), run_cutoff)
                if not skipped and created_delay is None:
                    duration, queue = None, None
                selected_setup, selected_cache = [], []
                for step in job['steps']:
                    name = step['name']
                    executed = step.get('status') == 'completed' and step.get('conclusion') not in ('skipped', None)
                    if name in setup_steps.get(run['path'], []):
                        observed_setup.add(name)
                        seconds = _seconds(step.get('started_at'), step.get('completed_at'), run_cutoff) if executed else None
                        if step.get('status') == 'completed' and step.get('conclusion') == 'skipped':
                            seconds = 0
                        if executed and (_seconds(job.get('started_at'), step.get('started_at'), cutoff) is None
                                         or _seconds(step.get('completed_at'), job.get('completed_at'), cutoff) is None):
                            seconds = None
                        run_setup.append(seconds)
                        selected_setup.append({'number': step['number'], 'name': name, 'seconds': seconds,
                                               'conclusion': step.get('conclusion')})
                    if name in cache_steps.get(run['path'], []):
                        observed_cache.add(name)
                        key = f'{job["id"]}:{step["number"]}'
                        observation = cache_results.get(key)
                        if observation is not None and not executed:
                            raise HistoryError('cache_observation_without_execution')
                        not_executed = step.get('status') == 'completed' and step.get('conclusion') == 'skipped'
                        outcome = observation['result'] if observation else ('not_executed' if not_executed else 'unknown')
                        if observation:
                            run_used_cache.add(key)
                        run_cache[outcome] += 1
                        selected_cache.append({'number': step['number'], 'name': name, 'result': outcome,
                                               'evidence_sha256': observation['evidence_sha256'] if observation else None})
                output_jobs.append({'job_id': job['id'], 'name': job.get('name'), 'conclusion': _category(job),
                                    'runner_seconds': duration, 'queue_seconds': queue,
                                    'creation_delay_seconds': created_delay,
                                    'dependency_setup': selected_setup, 'cache': selected_cache})
            missing_setup = set(setup_steps.get(run['path'], [])) - observed_setup
            missing_cache = set(cache_steps.get(run['path'], [])) - observed_cache
            run_setup.extend([None] * len(missing_setup))
            starts = [job.get('started_at') for job, output in zip(jobs, output_jobs)
                      if output['runner_seconds'] is not None and output['conclusion'] != 'skipped']
            results.append({**expected, 'workflow': run['path'], 'conclusion': _category(run), 'held': False,
                            'workflow_updated_interval_seconds': _seconds(origin, run['updated_at'], cutoff),
                            'dispatch_to_first_runner_seconds': _seconds(origin, min(starts), cutoff) if starts else None,
                            'jobs': output_jobs})
            all_job_ids.update(job['id'] for job in jobs)
            setup_values.extend(run_setup)
            cache_counts.update(run_cache)
            cache_counts['unknown'] += len(missing_cache)
            used_cache.update(run_used_cache)
            unmatched_setup += len(missing_setup)
            unmatched_cache += len(missing_cache)
        except (CoverageError, HistoryError) as error:
            results.append({**expected, 'held': True, 'reason': str(error), 'conclusion': 'unknown', 'jobs': []})
    if set(cache_results) != used_cache:
        raise HistoryError('unbound_cache_observation')
    jobs = [job for result in results for job in result['jobs']]
    runner = _measured([job['runner_seconds'] for job in jobs])
    held = sum(result['held'] for result in results)
    counts = Counter(result['conclusion'] for result in results)
    job_counts = Counter(job['conclusion'] for job in jobs)
    return {'schema_version': 1, 'scope': 'fixed_attempt_runtime_sample', 'observation_cutoff': observed_at,
            'attempts': results, 'selected_attempts': len(attempts), 'held_attempts': held,
            'provider_reads': reads, 'outcomes': {category: counts[category] for category in CATEGORIES},
            'job_outcomes': {category: job_counts[category] for category in CATEGORIES},
            'empty_attempts': sum(not result['jobs'] for result in results if not result['held']),
            'runner_seconds': runner, 'runner_minutes': runner['sum'] / 60 if runner['sum'] is not None else None,
            'runner_measurement_complete': not held and bool(jobs) and runner['known'] == runner['total']
                                           and all(result['jobs'] for result in results),
            'job_queue_seconds': _measured([job['queue_seconds'] for job in jobs if job['conclusion'] != 'skipped']),
            'job_creation_delay_seconds': _measured([job['creation_delay_seconds'] for job in jobs]),
            'dependency_setup_seconds': _measured(setup_values),
            'step_measurement_scope': 'explicit_selected_step_names_only',
            'unmatched_setup_selectors': unmatched_setup, 'unmatched_cache_selectors': unmatched_cache,
            'cache_results': {key: cache_counts[key] for key in CACHE_RESULTS},
            'cache_scope_declared': bool(cache_steps), 'billable_minutes': None,
            'input_provenance_verified': False, 'atomic_snapshot_verified': False,
            'causal_attribution_verified': False, 'write_authorized': False}


def main():
    from inventory_coverage import gh_get
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', type=int, required=True)
    parser.add_argument('--start')
    parser.add_argument('--end')
    parser.add_argument('--runtime-sample', type=Path,
                        help='Bounded JSON manifest: attempts, setup_steps, cache_steps and cache_results')
    args = parser.parse_args()
    if args.runtime_sample and (args.start or args.end) or not args.runtime_sample and not (args.start and args.end):
        parser.error('supply either --start/--end or --runtime-sample')
    try:
        common = {'repository': args.repository, 'repository_id': args.repository_id,
                  'observed_at': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}
        if args.runtime_sample:
            with args.runtime_sample.open('rb') as stream:
                raw = stream.read(65537)
            if len(raw) > 65536:
                raise HistoryError('runtime_manifest_budget')
            manifest = json.loads(raw, object_pairs_hook=_unique_object)
            if (not isinstance(manifest, dict) or 'attempts' not in manifest
                    or set(manifest) - {'attempts', 'setup_steps', 'cache_steps', 'cache_results'}):
                raise HistoryError('invalid_runtime_manifest')
            result = measure_runtime(gh_get, **common, **manifest)
            complete = not result['held_attempts'] and result['runner_measurement_complete']
        else:
            result = collect(gh_get, **common, start=args.start, end=args.end)
            complete = result['attempt_history_complete']
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0 if complete else 2
    except (CoverageError, HistoryError, OSError, json.JSONDecodeError):
        print(json.dumps({'status': 'held_incomplete_observation', 'write_authorized': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
