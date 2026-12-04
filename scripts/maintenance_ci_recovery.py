"""Bounded native CI recovery on reviewed central main; no source or merge writes."""

import json
import os
import re
from datetime import UTC, datetime, timedelta

REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
ROOT = '/repos/' + REPOSITORY
WORKFLOWS = {
    431362678: {
        '.github/workflows/pr-integration-plan.yml': '055b592a37855995789daeb528558b1ba2732053',
    },
    434488355: {
        '.github/workflows/model-catalogue-readiness.yml': '86320d8c600a73cc8517a1179e93d199ce1c656c',
    },
}


def valid_id(value):
    return type(value) is int and 0 < value < 2**63


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def identity(run, run_id, revision):
    if not isinstance(run, dict) or not valid_id(run.get('id')) or run['id'] != run_id:
        return False
    for key in ('repository', 'head_repository'):
        repo = run.get(key)
        if (not isinstance(repo, dict) or not valid_id(repo.get('id')) or repo['id'] != REPOSITORY_ID
                or repo.get('full_name') != REPOSITORY):
            return False
    workflow_id = run.get('workflow_id')
    return (valid_id(workflow_id) and workflow_id in WORKFLOWS
            and run.get('path') == next(iter(WORKFLOWS[workflow_id]))
            and run.get('head_branch') == 'main' and run.get('head_sha') == revision
            and run.get('event') in ('push', 'schedule') and valid_id(run.get('run_attempt')))


def current_main(get, revision):
    ref = get(ROOT + '/git/ref/heads/main')
    return (isinstance(ref, dict) and ref.get('ref') == 'refs/heads/main'
            and isinstance(ref.get('object'), dict) and ref['object'].get('type') == 'commit'
            and ref['object'].get('sha') == revision)


def recover(get, post, *, run_id, revision, now, apply=False, expected_attempt=None):
    """One approved startup retry, or a source-free hold. No blanket flaky-test retry."""
    report = {'schema_version': 1, 'scope': 'central_ci_startup_recovery',
              'source_write_authorized': False, 'merge_authorized': False,
              'repair_verified': False, 'request_attempted': False,
              'request_acknowledged': False}

    def result(outcome, **fields):
        return {**report, 'outcome': outcome, **fields}

    if (not valid_id(run_id) or not valid_sha(revision) or type(apply) is not bool
            or (expected_attempt is not None and not valid_id(expected_attempt))
            or not isinstance(now, datetime) or now.utcoffset() != timedelta(0)):
        return result('held_invalid_context')
    report.update(run_id=run_id, revision=revision, apply_enabled=apply)
    path = ROOT + f'/actions/runs/{run_id}'
    try:
        if not current_main(get, revision):
            return result('held_stale_main')
        run = get(path)
        if not identity(run, run_id, revision):
            return result('held_scope')
        attempt = run['run_attempt']
        report['observed_attempt'] = attempt
        if expected_attempt is not None and attempt != expected_attempt:
            return result('held_state_changed')
        stamp = run.get('updated_at')
        if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', stamp):
            return result('held_invalid_time')
        if not now - timedelta(hours=6) <= datetime.fromisoformat(stamp) <= now:
            return result('held_stale_run')
        for name, sha in WORKFLOWS[run['workflow_id']].items():
            blob = get(ROOT + '/contents/' + name + '?ref=' + revision)
            if (not isinstance(blob, dict) or blob.get('type') != 'file'
                    or blob.get('path') != name or blob.get('sha') != sha):
                return result('held_unreviewed_workflow')
        if run.get('status') != 'completed':
            return result('waiting')
        if run.get('conclusion') == 'success':
            return result('successful_run_observed')
        if attempt != 1:
            return result('held_retry_budget')
        if run.get('conclusion') != 'startup_failure':
            return result('held_not_startup_failure')
        # A full restart is justified only when the first attempt created no jobs.
        jobs = get(path + '/attempts/1/jobs?per_page=1')
        if (not isinstance(jobs, dict) or type(jobs.get('total_count')) is not int
                or jobs['total_count'] != 0 or jobs.get('jobs') != []):
            return result('held_jobs_present_or_unknown')
        if not apply:
            return result('eligible_observe_only')
        # Native attempts are the durable budget. Re-observe immediately before
        # mutation; this is not a provider-side compare-and-swap on attempt number.
        if not current_main(get, revision) or get(path) != run:
            return result('held_state_changed')
        report['request_attempted'] = True
        try:
            post(run_id)
            report['request_acknowledged'] = True
        except (ValueError, OSError):
            pass  # Ambiguous response: read back once, never repeat the POST.
        fresh = get(path)
        if identity(fresh, run_id, revision) and fresh['run_attempt'] > attempt:
            return result('retry_observed', observed_attempt=fresh['run_attempt'])
        return result('held_retry_readback')
    except (ValueError, OSError, TypeError, KeyError, RecursionError):
        return result('held_provider_unavailable')


def main():
    from urllib.error import HTTPError
    from urllib.request import Request
    from merge_conflict_github import API

    env = os.environ
    try:
        if (env.get('GITHUB_REPOSITORY') != REPOSITORY or env.get('GITHUB_REPOSITORY_ID') != str(REPOSITORY_ID)
                or env.get('GITHUB_REF') != 'refs/heads/main'
                or env.get('GITHUB_EVENT_NAME') not in ('workflow_run', 'workflow_dispatch')):
            raise ValueError('held_context')
        run_id = int(env.get('TARGET_RUN_ID', ''))
        event = env['GITHUB_EVENT_NAME']
        expected = int(env['TARGET_ATTEMPT']) if event == 'workflow_run' else None
        apply = (event == 'workflow_run' and env.get('GITHUB_RUN_ATTEMPT') == '1'
                 and env.get('RETRY_ENABLED') == 'true')
        api = API(env.get('GH_TOKEN', ''))

        def post(run_id):
            # Reuse the bounded client's fixed host and no-redirect opener.
            request = Request('https://api.github.com' + ROOT + f'/actions/runs/{run_id}/rerun',
                              data=b'{}', method='POST', headers={
                                  'Authorization': 'Bearer ' + api.token,
                                  'Accept': 'application/vnd.github+json',
                                  'X-GitHub-Api-Version': '2022-11-28',
                                  'Content-Type': 'application/json'})
            try:
                with api.opener.open(request, timeout=20) as response:
                    if response.status != 201:
                        raise ValueError('retry_unavailable')
            except HTTPError as error:
                error.close()
                raise ValueError('retry_unavailable') from None
            except OSError:
                raise ValueError('retry_unavailable') from None

        report = recover(lambda path: api.request('GET', path), post, run_id=run_id,
                         revision=env.get('GITHUB_SHA'), now=datetime.now(UTC),
                         apply=apply, expected_attempt=expected)
    except (ValueError, OSError, TypeError, KeyError):
        report = {'schema_version': 1, 'scope': 'central_ci_startup_recovery',
                  'outcome': 'held_invalid_context', 'source_write_authorized': False,
                  'merge_authorized': False, 'repair_verified': False,
                  'request_attempted': False, 'request_acknowledged': False}
    print(json.dumps(report, sort_keys=True))
    # A hold is not a passing repair receipt; the workflow reports it as such.
    return 2 if report['outcome'].startswith('held') else 0


if __name__ == '__main__':
    raise SystemExit(main())
