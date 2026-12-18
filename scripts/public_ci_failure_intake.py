"""Read-only intake for existing F03 owners. No logs, artifacts, code or writes."""

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, build_opener

from _github_api import (
    ALLOWED_API_HOSTS,
    GitHubAPIClient,
    GitHubAPIError,
    resolve_github_token,
)
from maintenance_ci_recovery import valid_id, valid_sha
from merge_conflict_controller import digest, validate_continuation
from merge_conflict_github import CENTRAL, STATE_BRANCH, ControllerError

OWNER = 'edithatogo'
REPO_NAME = re.compile(r'(?:[A-Za-z0-9_-]|\.[A-Za-z0-9_-])[A-Za-z0-9_.-]{0,98}')
REF = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}')
TEST_STEP = re.compile(r'^(?:run\s+)?(?:unit|integration|regression|e2e|domain|smoke) tests$',
                       re.IGNORECASE)
BRANCH_EVENTS = frozenset(('push', 'schedule', 'workflow_dispatch'))
CONCLUSIONS = frozenset(('success', 'failure', 'startup_failure', 'cancelled',
                         'timed_out', 'skipped', 'neutral', 'action_required', 'stale'))
PAGE_SIZE = 100
MAX_RUNS = 4 * PAGE_SIZE
MAX_FAILED_DETAILS = 8
MAX_PAGES = MAX_RUNS // PAGE_SIZE
MAX_REQUESTS = 32
MAX_RESPONSE = 4 * 1024 * 1024
STATUSES = frozenset(('queued', 'in_progress', 'completed', 'waiting', 'pending', 'requested'))


def pages(get, path, *, key=None, identity='id', **query):
    """Bound one collection; a continuation is evidence of a cap, not a snapshot."""
    rows, seen, total = [], set(), None
    state, next_page = 'capped', 1
    for page_number in range(1, MAX_PAGES + 1):
        try:
            response = get(path, per_page=PAGE_SIZE, page=page_number, **query)
            batch = response[key] if key else response
            count = response['total_count'] if key else None
            if (not isinstance(batch, list) or len(batch) > PAGE_SIZE
                    or (key and (type(count) is not int or count < 0))
                    or (total is not None and total != count)):
                raise ValueError('inconsistent_page')
            total = count
            identifiers = [row[identity] for row in batch]
            if (len(set(identifiers)) != len(identifiers)
                    or any(value in seen for value in identifiers)):
                raise ValueError('duplicate_page_identity')
            seen.update(identifiers)
            rows.extend(batch)
            next_page = page_number + 1
            if len(batch) < PAGE_SIZE or (total is not None and len(rows) >= total):
                state = 'complete' if total is None or len(rows) == total else 'inconsistent'
                next_page = None
                break
        except (URLError, TimeoutError, KeyError, TypeError, ValueError, ControllerError, GitHubAPIError):
            state, next_page = 'unobservable', page_number
            break
    return rows, {'state': state, 'complete': state == 'complete', 'count': len(rows),
                  'reported_total': total, 'next_page': next_page}


def safe_ref(value):
    return (isinstance(value, str) and REF.fullmatch(value) is not None
            and '..' not in value and not value.endswith(('.', '/'))
            and all(part and not part.startswith('.') and not part.endswith('.lock')
                    for part in value.split('/')))


def checkpoint_subject(subject):
    return {key: subject.get(key) for key in
            ('kind', 'number', 'ref', 'head_sha', 'base_ref', 'base_sha')}


def checkpoint_identity():
    """Bind proposals to trusted collector and reader bytes, never consumer code."""
    root = Path(__file__).resolve().parent
    return {
        'collector_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'policy_sha256': digest({
            'trusted_helpers': {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                for name in ('_github_api.py', 'merge_conflict_controller.py',
                                             'merge_conflict_github.py', 'maintenance_ci_recovery.py')},
            'requests': MAX_REQUESTS, 'pages': MAX_PAGES, 'failed_details': MAX_FAILED_DETAILS,
            'branch_events': sorted(BRANCH_EVENTS), 'scope': 'owned_public_subject_attempts_v1'}),
    }


def valid_checkpoint_time(value):
    if (type(value) is not str or re.fullmatch(
            r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value) is None):
        return False
    try:
        datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError:
        return False
    return True


def publication_continuation(observation, previous):
    """Validate an in-process collector proposal, not an uploaded authority claim.

    The explicit QueueStore operation owns its opt-in, loaded state and ref
    fence. An observation cannot authorize a write or replace conflict items.
    """
    flags = ('write_authorized', 'rerun_authorized', 'merge_authorized',
             'repair_verified', 'all_checks_green_verified', 'continuation_write_authorized')
    if (type(observation) is not dict or observation.get('state') != 'observed'
            or observation.get('repository_state') != 'enabled'
            or observation.get('enumeration_complete') is not True
            or observation.get('continuation_scope') != 'subject_attempts_only'
            or any(observation.get(flag) is not False for flag in flags)):
        raise ControllerError('checkpoint_observation_required')
    proposal = validate_continuation(observation.get('continuation_proposal'))
    identity = checkpoint_identity()
    if any(proposal[key] != value for key, value in identity.items()):
        raise ControllerError('checkpoint_source_identity_mismatch')
    if previous is not None:
        validate_continuation(previous)
        if any(previous[key] != value for key, value in identity.items()):
            raise ControllerError('checkpoint_source_identity_mismatch')
    # A replay of the already stored value is idempotent. Any change must bind
    # the precise continuation that this collector execution actually consumed.
    if (proposal != previous
            and observation.get('continuation_input_sha256') != digest(previous)):
        raise ControllerError('checkpoint_input_changed')
    selected = next(row for row in proposal['repositories']
                    if row['repository_id'] == proposal['last_repository_id'])
    if (selected['repository_id'] != observation.get('repository_id')
            or selected['repository'] != observation.get('repository')):
        raise ControllerError('checkpoint_repository_mismatch')
    previous_rows = {row['repository_id']: row for row in previous['repositories']} if previous else {}
    other_rows = {row['repository_id']: row for row in proposal['repositories']
                  if row['repository_id'] != selected['repository_id']}
    if other_rows != {key: row for key, row in previous_rows.items()
                      if key != selected['repository_id']}:
        raise ControllerError('checkpoint_unrelated_repository_changed')
    old = previous_rows.get(selected['repository_id'])
    if old is not None and selected['observed_at'] < old['observed_at']:
        raise ControllerError('checkpoint_time_regressed')
    attempted = observation.get('continuation_last_attempted')
    subjects = observation.get('subjects')
    if (attempted != selected['last_subject'] or type(subjects) is not list
            or not any(type(row) is dict and checkpoint_subject(row) == attempted
                       and row.get('state') in ('held_refs', 'exact_runs_observed',
                                                'no_exact_run_seen', 'held_run_coverage')
                       for row in subjects)):
        raise ControllerError('checkpoint_progress_missing')
    # Detach caller-owned containers before the persistence transaction begins.
    return json.loads(json.dumps(proposal))


def repo_id(row):
    if not isinstance(row, dict) or not isinstance(row.get('repo'), dict):
        return None
    value = row['repo'].get('id')
    return value if valid_id(value) else None


def exact_run(run, subject, rid):
    if (not isinstance(run, dict) or not valid_id(run.get('id')) or not valid_id(run.get('workflow_id'))
            or not valid_id(run.get('run_attempt'))
            or any(not isinstance(run.get(field), dict)
                   or not valid_id(run[field].get('id')) or run[field]['id'] != rid
                   for field in ('repository', 'head_repository'))
            or run.get('head_sha') != subject['head_sha']
            or run.get('head_branch') != subject['ref']):
        return False
    if subject['kind'] == 'branch':
        return run.get('event') in BRANCH_EVENTS
    return run.get('event') == 'pull_request' and isinstance(run.get('pull_requests'), list) and any(
        isinstance(p, dict) and valid_id(p.get('number')) and p['number'] == subject['number']
        and repo_id(p.get('head')) == rid and repo_id(p.get('base')) == rid
        and p['head'].get('sha') == subject['head_sha']
        and p['base'].get('sha') == subject['base_sha']
        and p['base'].get('ref') == subject['base_ref']
        for p in run.get('pull_requests', []))


def check_refs(get, root, subject):
    """Recheck native live refs; PR base metadata alone can lag the target branch."""
    refs = [('head', subject['ref'], subject['head_sha'])]
    if subject['kind'] == 'pr':
        refs.append(('base', subject['base_ref'], subject['base_sha']))
    try:
        for kind, name, sha in refs:
            row = get(root + '/git/ref/heads/' + quote(name, safe=''))
            if (not isinstance(row, dict) or row.get('ref') != 'refs/heads/' + name
                    or not isinstance(row.get('object'), dict)
                    or row['object'].get('type') != 'commit' or not valid_sha(row['object'].get('sha'))):
                return 'ref_unobservable'
            if row['object']['sha'] != sha:
                return kind + '_ref_changed'
    except (URLError, TimeoutError, KeyError, TypeError, ValueError, ControllerError, GitHubAPIError):
        return 'ref_unobservable'
    return None


def diagnosis(jobs, run, repository):
    check_prefix = f'https://api.github.com/repos/{repository}/check-runs/'
    identifiers, checks = set(), set()
    for job in jobs:
        if not isinstance(job, dict) or not isinstance(job.get('steps', []), list):
            return {'diagnosis': 'job_identity_mismatch', 'failed_checks': []}
        check = str(job.get('check_run_url', ''))
        check_id = check.removeprefix(check_prefix)
        if (not valid_id(job.get('id')) or job['id'] in identifiers
                or not valid_id(job.get('run_id')) or not valid_id(job.get('run_attempt'))
                or job.get('run_id') != run['id'] or job.get('run_attempt') != run['run_attempt']
                or job.get('head_sha') != run['head_sha']
                or not check.startswith(check_prefix) or re.fullmatch(r'[1-9][0-9]{0,18}', check_id) is None
                or int(check_id) in checks or any(not isinstance(s, dict) for s in job.get('steps', []))):
            return {'diagnosis': 'job_identity_mismatch', 'failed_checks': []}
        identifiers.add(job['id'])
        checks.add(int(check_id))
    failed = [j for j in jobs if j.get('conclusion') == 'failure']
    if not failed:
        return {'diagnosis': 'no_job_detail', 'failed_checks': []}
    original = [{'job_id': j['id'], 'check_run_id': int(j['check_run_url'].removeprefix(check_prefix)),
                 'failed_step_numbers': [s['number'] for s in j.get('steps', [])
                                         if s.get('conclusion') == 'failure' and valid_id(s.get('number'))]}
                for j in failed]
    if any(any(s.get('conclusion') == 'failure' and TEST_STEP.fullmatch(str(s.get('name', '')))
               for s in j.get('steps', [])) for j in failed):
        reason = 'test_step_failed'
    else:
        reason = 'startup_or_provider_hold' if all(not j.get('steps') for j in failed) else 'other_step_failed'
    return {'diagnosis': reason, 'failed_checks': original}


def inspect(get, name, *, continuation=None, checkpoint_at=None):
    if not REPO_NAME.fullmatch(name) or '..' in name:
        raise ValueError('invalid_repository_name')
    root = '/repos/' + OWNER + '/' + name
    out = {'schema_version': 1, 'write_authorized': False, 'rerun_authorized': False,
           'merge_authorized': False, 'repair_verified': False,
           'all_checks_green_verified': False, 'subjects': [],
           'continuation_write_authorized': False, 'continuation_proposal': None,
           'continuation_input_sha256': None, 'continuation_last_attempted': None,
           'continuation_status': 'not_requested', 'continuation_scope': 'subject_attempts_only',
           'cursor_refs_verified': False, 'cursor_ref_hold': None}
    provider, calls, reserved = get, 0, 0

    def bounded_get(path, **query):
        nonlocal calls
        if calls >= MAX_REQUESTS - reserved:
            raise ValueError('request_budget')
        calls += 1
        return provider(path, **query)

    get = bounded_get
    repo = get(root)
    rid = repo.get('id')
    if (repo.get('visibility') != 'public' or repo.get('private') is not False
            or not valid_id(rid)
            or (repo.get('owner') or {}).get('login') != OWNER
            or repo.get('full_name') != OWNER + '/' + name):
        return {**out, 'state': 'excluded', 'repository_state': 'private_or_unobservable',
                'api_requests': calls}

    for field in ('archived', 'disabled', 'fork'):
        if repo.get(field) is not False:
            return {**out, 'state': 'excluded',
                    'repository_state': field if repo.get(field) is True else 'unobservable',
                    'api_requests': calls}

    out['repository'] = repo['full_name']
    out['repository_id'] = rid
    out['repository_state'] = 'enabled'
    out['default_branch'] = repo.get('default_branch') if safe_ref(repo.get('default_branch')) else None
    branches, branch_coverage = pages(get, root + '/branches', identity='name')
    pulls, pr_coverage = pages(get, root + '/pulls', state='open', sort='created', direction='asc', identity='number')
    inventory, inventory_valid = [], out['default_branch'] is not None
    for row in branches:
        commit = row.get('commit') if isinstance(row, dict) else None
        sha = commit.get('sha') if isinstance(commit, dict) else None
        if isinstance(row, dict) and safe_ref(row.get('name')) and valid_sha(sha):
            subject = {'kind': 'branch', 'ref': row['name'], 'head_sha': sha}
            if repo['full_name'] == CENTRAL and row['name'] == STATE_BRANCH:
                # Inventory our metadata branch, but do not schedule it as
                # consumer CI: every checkpoint publication changes its head.
                subject.update(state='held_metadata_ref', hold_reason='controller_state_branch')
            out['subjects'].append(subject)
            inventory.append(checkpoint_subject(subject))
        else:
            inventory_valid = False
    if not any(subject['ref'] == out['default_branch'] for subject in out['subjects']):
        inventory_valid = False
    for row in pulls:
        if not isinstance(row, dict) or not valid_id(row.get('number')):
            inventory_valid = False
            continue
        head = row.get('head') if isinstance(row.get('head'), dict) else {}
        base = row.get('base') if isinstance(row.get('base'), dict) else {}
        complete = (type(row.get('draft')) is bool and repo_id(head) is not None
                    and repo_id(base) == rid and safe_ref(head.get('ref')) and safe_ref(base.get('ref'))
                    and valid_sha(head.get('sha')) and valid_sha(base.get('sha')))
        if not complete:
            inventory_valid = False
        subject = {'kind': 'pr', 'number': row['number'], 'ref': head.get('ref'),
                   'head_sha': head.get('sha'), 'base_ref': base.get('ref'), 'base_sha': base.get('sha')}
        if complete:
            inventory.append({**subject, 'draft': row['draft'],
                              'head_repository_id': repo_id(head), 'base_repository_id': repo_id(base)})
        if not complete or row['draft'] or repo_id(head) != rid:
            reason = ('unobservable' if not complete else 'draft' if row['draft'] else 'fork')
            out['subjects'].append({'kind': 'pr', 'number': row['number'], 'state': 'held_pr',
                                    'hold_reason': reason})
        else:
            out['subjects'].append(subject)
    out['coverage'] = {'branches': branch_coverage, 'pull_requests': pr_coverage, 'current_heads': {}}
    out['enumeration_complete'] = inventory_valid and branch_coverage['complete'] and pr_coverage['complete']
    out['run_history_complete'] = False
    out['run_query_scope'] = 'current_heads'
    out['snapshot_complete'] = False
    out['applicable_checks_complete'] = False
    out['ci_configuration_state'] = 'unobservable'
    # A checkpoint rotates a complete inventory after exact cursor matching; it conveys no CI acceptance.
    def priority(subject):
        return (0 if subject['kind'] == 'branch' and subject['ref'] == out['default_branch']
                else 1 if subject['kind'] == 'pr' else 2,
                subject.get('number', 0), subject.get('ref', ''))

    ordered = sorted((subject for subject in out['subjects']
                      if subject.get('state') not in ('held_pr', 'held_metadata_ref')),
                     key=priority)
    identity, previous_rows, proposal_allowed = None, [], False
    inventory_sha = digest({'repository_id': rid, 'repository': repo['full_name'],
                            'default_branch': out['default_branch'],
                            'subjects': sorted(inventory, key=lambda row: (
                                row['kind'], row.get('number') or 0, row['ref']))})
    if checkpoint_at is not None or continuation is not None:
        if not valid_checkpoint_time(checkpoint_at):
            out['continuation_status'] = 'hold_timestamp'
        elif not out['enumeration_complete']:
            out['continuation_status'] = 'hold_inventory'
        else:
            identity = checkpoint_identity()
            proposal_allowed = True
            out['continuation_status'] = 'start'
            if continuation is not None:
                try:
                    validate_continuation(continuation)
                except (ControllerError, KeyError, TypeError, ValueError):
                    out['continuation_status'], proposal_allowed = 'hold_continuation', False
                else:
                    if any(continuation[key] != value for key, value in identity.items()):
                        # Other repositories cannot be rebound to new policy bytes without observations.
                        out['continuation_status'], proposal_allowed = 'restart_identity_changed', False
                    else:
                        previous_rows = continuation['repositories']
                        prior = next((row for row in previous_rows if row['repository_id'] == rid
                                      and row['repository'] == repo['full_name']), None)
                        if prior is None:
                            out['continuation_status'] = 'restart_repository_missing'
                        elif prior['observed_at'] > checkpoint_at:
                            out['continuation_status'], proposal_allowed = 'restart_cursor_future', False
                        else:
                            inventory_changed = prior['inventory_sha256'] != inventory_sha
                            cursor = prior['last_subject']
                            index = next((i for i, subject in enumerate(ordered)
                                          if checkpoint_subject(subject) == cursor), None)
                            if index is None:
                                out['continuation_status'] = 'restart_cursor_unverified'
                            else:
                                reason = check_refs(get, root, cursor)
                                out['cursor_refs_verified'] = reason is None
                                out['cursor_ref_hold'] = reason
                                # The cursor schedules attempts; it never carries CI acceptance.
                                # Ref failure invalidates evidence but must not replay a held prefix forever.
                                ordered = ordered[index + 1:] + ordered[:index + 1]
                                out['continuation_status'] = ('restart_cursor_unverified' if reason else 'resumed')
                            if inventory_changed:
                                # A changed generation invalidates inventory evidence, not an exact
                                # surviving attempt position. Never rebind a changed/absent cursor.
                                out['continuation_status'] = 'restart_inventory_changed'

    heads, details, deferred, last_attempted = {}, {}, False, None
    for subject in ordered:
        subject.update(state='deferred_budget', refs_stable=False, historical_only=True, runs=[])
        sha = subject['head_sha']
        ref_count = 2 if subject['kind'] == 'pr' else 1
        if MAX_REQUESTS - calls < 2 * ref_count + int(sha not in heads):
            deferred = True
            continue
        reason = check_refs(get, root, subject)
        last_attempted = checkpoint_subject(subject)
        if reason:
            subject.update(state='held_refs', hold_reason=reason)
            continue
        # Preserve enough calls for fresh refs even when run/job pagination fills the budget.
        reserved = ref_count
        if sha not in heads:
            heads[sha] = pages(get, root + '/actions/runs', key='workflow_runs', head_sha=sha)
            out['coverage']['current_heads'][sha] = heads[sha][1]
        runs, run_coverage = heads[sha]
        subject['run_coverage'] = run_coverage
        latest = {}
        for run in runs:
            if exact_run(run, subject, rid):
                key = run['workflow_id'], run['event']
                previous = latest.get(key)
                def order(r):
                    return (str(r.get('created_at', '')), r['id'], r['run_attempt'])
                if previous is None or order(run) > order(previous):
                    latest[key] = run
        subject['state'] = 'exact_runs_observed' if latest else 'no_exact_run_seen'
        if not run_coverage['complete']:
            subject.update(state='held_run_coverage', hold_reason=run_coverage['state'])
        for (wid, event), run in sorted(latest.items()):
            conclusion = run.get('conclusion')
            evidence = {'workflow_id': wid, 'run_id': run['id'], 'attempt': run['run_attempt'], 'event': event,
                        'conclusion': conclusion if conclusion in CONCLUSIONS else 'unknown',
                        'status': run.get('status') if run.get('status') in STATUSES else 'unknown',
                        'head_sha': run['head_sha'], 'ref': run['head_branch'],
                        'workflow_revision_verified': False,
                        'url': f'https://github.com/{out["repository"]}/actions/runs/{run["id"]}/attempts/{run["run_attempt"]}'}
            path = run.get('path')
            evidence['workflow_path'] = path if isinstance(path, str) and re.fullmatch(
                r'\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml', path) else None
            if conclusion == 'failure' and run.get('status') == 'completed':
                # A contradictory head observation cannot inherit already validated job details.
                key = (run['id'], run['run_attempt'], run['head_sha'])
                if key not in details and len(details) < MAX_FAILED_DETAILS:
                    jobs, coverage = pages(get, f'{root}/actions/runs/{key[0]}/attempts/{key[1]}/jobs', key='jobs')
                    details[key] = (diagnosis(jobs, run, out['repository']) if coverage['complete']
                                    else {'diagnosis': 'job_detail_incomplete', 'failed_checks': []})
                    details[key]['job_coverage'] = coverage
                evidence.update(details.get(key, {'diagnosis': 'job_detail_budget', 'failed_checks': []}))
            elif conclusion == 'failure':
                evidence.update(diagnosis='run_state_unobservable', failed_checks=[])
            elif conclusion == 'startup_failure':
                evidence['diagnosis'] = 'startup_or_provider_hold'
            subject['runs'].append(evidence)
        reserved = 0
        reason = check_refs(get, root, subject)
        if reason:
            subject.update(state='held_refs', hold_reason=reason)
        else:
            subject.update(refs_stable=True, historical_only=False)
    if proposal_allowed and last_attempted is not None:
        proposal = {**identity, 'last_repository_id': rid, 'repositories': [
            row for row in previous_rows
            if row['repository_id'] != rid and row['repository'].casefold() != repo['full_name'].casefold()]
            + [{'repository_id': rid, 'repository': repo['full_name'], 'inventory_sha256': inventory_sha,
                'observed_at': checkpoint_at, 'last_subject': last_attempted}]}
        try:
            validate_continuation(proposal)
        except ControllerError:
            out['continuation_status'] = 'hold_checkpoint_capacity'
        else:
            out['continuation_proposal'] = proposal
            out['continuation_input_sha256'] = digest(continuation)
            out['continuation_last_attempted'] = dict(last_attempted)
    elif proposal_allowed and out['continuation_status'] in ('start', 'resumed'):
        out['continuation_status'] = 'hold_no_progress'
    return {**out, 'state': 'observed', 'api_requests': calls,
            'diagnostic_budget_exhausted': deferred or len(details) >= MAX_FAILED_DETAILS or calls >= MAX_REQUESTS}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get_public(path, *, token=None, **query):
    if not isinstance(path, str) or not path.startswith('/') or path.startswith('//') or '..' in path:
        raise ValueError('invalid_api_path')
    # An explicit empty token selects public anonymous reads without mutating
    # the process environment used by the separate central metadata writer.
    if token is None:
        resolved_token = resolve_github_token(env_vars=('GH_TOKEN',))
    elif token:
        resolved_token = resolve_github_token(token, env_vars=())
    else:
        resolved_token = None
    client = GitHubAPIClient(
        token=resolved_token,
        timeout=6,
        max_retries=0,
        user_agent='public-ci-intake',
        allowed_hosts=ALLOWED_API_HOSTS,
        max_response_bytes=MAX_RESPONSE,
        strict_json=True,
        opener=build_opener(NoRedirect).open,
    )
    result = client.request_json('GET', path + ('?' + urlencode(query) if query else ''))
    if result is None:
        raise ValueError('empty_response')
    return result


if __name__ == '__main__':
    try:
        print(json.dumps(inspect(get_public, os.environ['PUBLIC_CI_REPOSITORY']), sort_keys=True))
    except (KeyError, TypeError, ValueError, URLError, TimeoutError, ControllerError, GitHubAPIError):
        raise SystemExit('public_ci_intake_unavailable') from None
