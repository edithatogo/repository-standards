"""Bounded central CI recovery and read-only consumer observation; no source or merge writes."""

import json
import os
import re
from datetime import UTC, datetime, timedelta
from urllib.request import HTTPRedirectHandler, build_opener

from _github_api import (
    ALLOWED_API_HOSTS,
    GitHubAPIClient,
    GitHubAPIError,
    resolve_github_token,
)

MAX_RESPONSE = 4 * 1024 * 1024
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


def valid_consumer(scope):
    """Accept only an explicit, reviewed public-estate workflow binding.

    The caller must obtain this binding from trusted reviewed configuration,
    never from the run or other provider-controlled content.
    """
    return (type(scope) is dict
            and set(scope) == {'repository', 'repository_id', 'default_branch',
                               'workflow_id', 'workflow_path', 'workflow_sha'}
            and type(scope['repository']) is str
            and re.fullmatch(r'edithatogo/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}', scope['repository']) is not None
            and '..' not in scope['repository']
            and valid_id(scope['repository_id'])
            and scope['default_branch'] in ('main', 'master')
            and valid_id(scope['workflow_id'])
            and type(scope['workflow_path']) is str
            and re.fullmatch(r'\.github/workflows/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}\.ya?ml',
                             scope['workflow_path']) is not None
            and '..' not in scope['workflow_path']
            and valid_sha(scope['workflow_sha']))


def identity(run, run_id, revision, *, repository=REPOSITORY, repository_id=REPOSITORY_ID,
             branch='main', workflows=WORKFLOWS):
    if not isinstance(run, dict) or not valid_id(run.get('id')) or run['id'] != run_id:
        return False
    for key in ('repository', 'head_repository'):
        repo = run.get(key)
        if (not isinstance(repo, dict) or not valid_id(repo.get('id')) or repo['id'] != repository_id
                or repo.get('full_name') != repository):
            return False
    workflow_id = run.get('workflow_id')
    return (valid_id(workflow_id) and workflow_id in workflows
            and run.get('path') == next(iter(workflows[workflow_id]))
            and run.get('head_branch') == branch and run.get('head_sha') == revision
            and run.get('event') in ('push', 'schedule') and valid_id(run.get('run_attempt')))


def current_main(get, revision, *, root=ROOT, branch='main'):
    ref = get(root + '/git/ref/heads/' + branch)
    return (isinstance(ref, dict) and ref.get('ref') == 'refs/heads/' + branch
            and isinstance(ref.get('object'), dict) and ref['object'].get('type') == 'commit'
            and ref['object'].get('sha') == revision)


def recover(get, post, *, run_id, revision, now, apply=False, expected_attempt=None, consumer=None):
    """One approved central retry, or a source-free hold. Consumers are read-only.

    A consumer binding is a trusted, reviewed input. Supply a GET-only client,
    post=None and apply=False. Eligibility is not permission to rerun.
    """
    report = {'schema_version': 1, 'scope': 'central_ci_startup_recovery',
              'source_write_authorized': False, 'merge_authorized': False,
              'repair_verified': False, 'request_attempted': False,
              'request_acknowledged': False}
    if consumer is not None:
        report.update(scope='consumer_ci_startup_observation', retry_authorized=False)

    def result(outcome, **fields):
        return {**report, 'outcome': outcome, **fields}

    if (not valid_id(run_id) or not valid_sha(revision) or type(apply) is not bool
            or (expected_attempt is not None and not valid_id(expected_attempt))
            or not isinstance(now, datetime) or now.utcoffset() != timedelta(0)):
        return result('held_invalid_context')
    repository, repository_id, branch, workflows = REPOSITORY, REPOSITORY_ID, 'main', WORKFLOWS
    if consumer is not None:
        if apply or post is not None or not valid_consumer(consumer):
            return result('held_invalid_context')
        consumer = dict(consumer)
        repository, repository_id = consumer['repository'], consumer['repository_id']
        branch = consumer['default_branch']
        workflows = {consumer['workflow_id']: {consumer['workflow_path']: consumer['workflow_sha']}}
        report['consumer'] = consumer
    root = '/repos/' + repository
    identity_scope = dict(repository=repository, repository_id=repository_id,
                          branch=branch, workflows=workflows)
    report.update(run_id=run_id, revision=revision, apply_enabled=apply)
    path = root + f'/actions/runs/{run_id}'
    try:
        if consumer is not None:
            repo = get(root)
            if (not isinstance(repo, dict) or not valid_id(repo.get('id')) or repo['id'] != repository_id
                    or repo.get('full_name') != repository or repo.get('private') is not False
                    or repo.get('default_branch') != branch):
                return result('held_scope')
        if not current_main(get, revision, root=root, branch=branch):
            return result('held_stale_main')
        run = get(path)
        if not identity(run, run_id, revision, **identity_scope):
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
        for name, sha in workflows[run['workflow_id']].items():
            blob = get(root + '/contents/' + name + '?ref=' + revision)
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
        if not apply and consumer is None:
            return result('eligible_observe_only')
        # Native attempts are the durable budget. Re-observe before eligibility
        # or mutation; this is not a provider-side compare-and-swap.
        if not current_main(get, revision, root=root, branch=branch) or get(path) != run:
            return result('held_state_changed')
        if consumer is not None:
            if get(root) != repo or get(path + '/attempts/1/jobs?per_page=1') != jobs:
                return result('held_state_changed')
            return result('eligible_observe_only')
        report['request_attempted'] = True
        try:
            post(run_id)
            report['request_acknowledged'] = True
        except (ValueError, OSError, GitHubAPIError):
            pass  # Ambiguous response: read back once, never repeat the POST.
        fresh = get(path)
        if identity(fresh, run_id, revision, **identity_scope) and fresh['run_attempt'] > attempt:
            return result('retry_observed', observed_attempt=fresh['run_attempt'])
        return result('held_retry_readback')
    except (ValueError, OSError, TypeError, KeyError, RecursionError, GitHubAPIError):
        return result('held_provider_unavailable')


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _build_client(raw_token):
    token = resolve_github_token(raw_token, env_vars=())
    if not isinstance(raw_token, str) or not token or any(ch.isspace() for ch in raw_token):
        raise ValueError('credential_unavailable')
    return GitHubAPIClient(
        token=token,
        timeout=20,
        max_retries=2,
        user_agent='standards-maintenance-ci-recovery',
        allowed_hosts=ALLOWED_API_HOSTS,
        max_response_bytes=MAX_RESPONSE,
        strict_json=True,
        opener=build_opener(_NoRedirect()).open,
    )


def main():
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
        client = _build_client(env.get('GH_TOKEN', ''))

        def post(run_id):
            # Mutation must never retry past TOCTOU revalidation; require 201.
            client.request_json(
                'POST',
                f'{ROOT}/actions/runs/{run_id}/rerun',
                payload={},
                timeout=20,
                max_retries=0,
                expected_statuses=frozenset({201}),
            )

        report = recover(lambda path: client.request_json('GET', path), post, run_id=run_id,
                         revision=env.get('GITHUB_SHA'), now=datetime.now(UTC),
                         apply=apply, expected_attempt=expected)
    except (ValueError, OSError, TypeError, KeyError, GitHubAPIError):
        report = {'schema_version': 1, 'scope': 'central_ci_startup_recovery',
                  'outcome': 'held_invalid_context', 'source_write_authorized': False,
                  'merge_authorized': False, 'repair_verified': False,
                  'request_attempted': False, 'request_acknowledged': False}
    print(json.dumps(report, sort_keys=True))
    # A hold is not a passing repair receipt; the workflow reports it as such.
    return 2 if report['outcome'].startswith('held') else 0


if __name__ == '__main__':
    raise SystemExit(main())
