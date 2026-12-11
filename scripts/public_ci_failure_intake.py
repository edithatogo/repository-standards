"""Read-only intake for existing F03 owners. No logs, artifacts, code or writes."""

import json
import os
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from maintenance_ci_recovery import valid_id, valid_sha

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


def safe_ref(value):
    return (isinstance(value, str) and REF.fullmatch(value) is not None
            and '..' not in value and '//' not in value and not value.endswith(('.', '/')))


def repo_id(row):
    if not isinstance(row, dict) or not isinstance(row.get('repo'), dict):
        return None
    return row['repo'].get('id')


def exact_run(run, subject, rid):
    if (not valid_id(run.get('id')) or not valid_id(run.get('workflow_id'))
            or not valid_id(run.get('run_attempt'))
            or (run.get('repository') or {}).get('id') != rid
            or (run.get('head_repository') or {}).get('id') != rid
            or run.get('head_sha') != subject['head_sha']
            or run.get('head_branch') != subject['ref']):
        return False
    if subject['kind'] == 'branch':
        return run.get('event') in BRANCH_EVENTS
    return run.get('event') == 'pull_request' and any(
        p.get('number') == subject['number']
        and repo_id(p.get('head')) == rid and repo_id(p.get('base')) == rid
        and p['head'].get('sha') == subject['head_sha']
        and p['base'].get('sha') == subject['base_sha']
        and p['base'].get('ref') == subject['base_ref']
        for p in run.get('pull_requests', []))


def diagnosis(jobs):
    failed = [j for j in jobs if j.get('conclusion') == 'failure']
    if not failed:
        return 'no_job_detail'
    if any(any(s.get('conclusion') == 'failure' and TEST_STEP.fullmatch(str(s.get('name', '')))
               for s in j.get('steps', [])) for j in failed):
        return 'test_step_failed'
    return 'startup_or_provider_hold' if all(not j.get('steps') for j in failed) else 'other_step_failed'


def inspect(get, name):
    if not REPO_NAME.fullmatch(name) or '..' in name:
        raise ValueError('invalid_repository_name')
    root = '/repos/' + OWNER + '/' + name
    out = {'schema_version': 1, 'write_authorized': False, 'rerun_authorized': False,
           'merge_authorized': False, 'repair_verified': False,
           'all_checks_green_verified': False, 'subjects': []}
    repo = get(root)
    rid = repo.get('id')
    if (repo.get('visibility') != 'public' or repo.get('private') is not False
            or repo.get('archived') is not False or not valid_id(rid)
            or (repo.get('owner') or {}).get('login') != OWNER
            or repo.get('full_name') != OWNER + '/' + name):
        return {**out, 'state': 'excluded'}

    out['repository'] = repo['full_name']
    out['repository_id'] = rid
    branches = get(root + '/branches', per_page=PAGE_SIZE)
    pulls = get(root + '/pulls', state='open', per_page=PAGE_SIZE)
    for row in branches:
        sha = (row.get('commit') or {}).get('sha')
        if safe_ref(row.get('name')) and valid_sha(sha):
            out['subjects'].append({'kind': 'branch', 'ref': row['name'], 'head_sha': sha})
    for row in pulls:
        if not valid_id(row.get('number')):
            continue
        head, base = row.get('head') or {}, row.get('base') or {}
        if (row.get('draft') is not False or repo_id(head) != rid or repo_id(base) != rid
                or not safe_ref(head.get('ref')) or not safe_ref(base.get('ref'))
                or not valid_sha(head.get('sha')) or not valid_sha(base.get('sha'))):
            out['subjects'].append({'kind': 'pr', 'number': row['number'], 'state': 'held_pr'})
        else:
            out['subjects'].append({'kind': 'pr', 'number': row['number'], 'ref': head['ref'],
                                    'head_sha': head['sha'], 'base_ref': base['ref'],
                                    'base_sha': base['sha']})
    runs = {}
    total = None
    consistent = True
    for p in range(1, MAX_RUNS // PAGE_SIZE + 1):
        page = get(root + '/actions/runs', per_page=PAGE_SIZE, page=p)
        if total is None:
            total = page['total_count']
        consistent &= total == page['total_count']
        for run in page['workflow_runs']:
            if valid_id(run.get('id')):
                consistent &= run['id'] not in runs or run == runs[run['id']]
                runs[run['id']] = run
        if len(page['workflow_runs']) < PAGE_SIZE or len(runs) >= total:
            break
    out['enumeration_complete'] = len(branches) < PAGE_SIZE and len(pulls) < PAGE_SIZE
    out['run_history_complete'] = consistent and len(runs) == total
    # The run list alone cannot certify every required check or the current branch tip.
    details = {}
    for subject in out['subjects']:
        if subject.get('state') == 'held_pr':
            continue
        latest = {}
        for run in runs.values():
            if exact_run(run, subject, rid):
                key = run['workflow_id'], run['event']
                previous = latest.get(key)
                order = lambda r: (str(r.get('created_at', '')), r['id'], r['run_attempt'])
                if previous is None or order(run) > order(previous):
                    latest[key] = run
        subject['state'] = 'exact_runs_observed' if latest else 'no_exact_run_seen'
        subject['runs'] = []
        for (wid, event), run in sorted(latest.items()):
            conclusion = run.get('conclusion')
            evidence = {'workflow_id': wid, 'run_id': run['id'], 'attempt': run['run_attempt'], 'event': event,
                        'conclusion': conclusion if conclusion in CONCLUSIONS else 'unknown'}
            if conclusion == 'failure':
                key = (run['id'], run['run_attempt'])
                if key not in details and len(details) < MAX_FAILED_DETAILS:
                    try:
                        jobs = get(f'{root}/actions/runs/{key[0]}/attempts/{key[1]}/jobs',
                                   per_page=PAGE_SIZE)
                        details[key] = (diagnosis(jobs['jobs'])
                                        if jobs['total_count'] == len(jobs['jobs'])
                                        else 'job_detail_incomplete')
                    except (URLError, KeyError, ValueError):
                        details[key] = 'job_detail_unavailable'
                evidence['diagnosis'] = details.get(key, 'job_detail_budget')
            elif conclusion == 'startup_failure':
                evidence['diagnosis'] = 'startup_or_provider_hold'
            subject['runs'].append(evidence)
    return {**out, 'state': 'observed'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get_public(path, **query):
    request = Request('https://api.github.com' + path + ('?' + urlencode(query) if query else ''),
                      headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'public-ci-intake'})
    if token := os.environ.get('GH_TOKEN'):
        request.add_header('Authorization', 'Bearer ' + token)
    with build_opener(NoRedirect).open(request, timeout=12) as response:
        return json.loads(response.read(10_000_000))


if __name__ == '__main__':
    try:
        print(json.dumps(inspect(get_public, os.environ['PUBLIC_CI_REPOSITORY']), sort_keys=True))
    except (KeyError, TypeError, ValueError, URLError):
        raise SystemExit('public_ci_intake_unavailable') from None
