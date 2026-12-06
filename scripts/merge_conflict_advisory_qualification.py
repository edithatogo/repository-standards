"""Opt-in public advisory qualification; no queue, preparation or mutation.

Only the trusted main/manual qualification caller supplies the actual API and
existing planners. Decoded fixture tests do not authenticate provider evidence.
The narrow transport interface is a capability boundary for these reviewed
callers, not a sandbox for untrusted Python.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
OWNER = 'edithatogo'
SCOPE = 'public_read_only_qualification'
CONTEXT = frozenset(('repository', 'ref', 'event', 'revision', 'run_id', 'run_attempt'))
AUTHORITY = ('write_authorized', 'merge_authorized', 'delete_authorized',
             'retarget_authorized', 'inference_authorized', 'evidence_authenticated',
             'remote_freshness_verified', 'queue_mutation_authorized')
HELD_REASONS = frozenset(('repository_has_unavailable_target', 'repository_archived',
                         'no_eligible_target', 'isolation_recheck_budget',
                         'repository_recheck_changed', 'repository_recheck_unavailable'))
ROOT = '/repos/' + REPOSITORY
GET_PATHS = frozenset((ROOT, *(ROOT + '/pulls?state=open&sort=created&direction=asc'
                               '&per_page=100&page=' + str(n) for n in (1, 2))))


def _positive(value):
    return type(value) is int and 0 < value < 2**63


def _hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _context_valid(context):
    return (type(context) is dict and set(context) == CONTEXT
            and context['repository'] == REPOSITORY and context['ref'] == 'refs/heads/main'
            and context['event'] == 'workflow_dispatch' and _hex(context['revision'], 40)
            and _positive(context['run_id']) and _positive(context['run_attempt']))


class ReadOnlyAPI:
    """Expose only the existing bounded read transport; never its token or writers."""

    def __init__(self, api):
        self._api = api

    @property
    def calls(self):
        return self._api.calls

    def request(self, method, path, payload=None):
        if method != 'GET' or payload is not None or path not in GET_PATHS:
            raise ValueError('read_only_transport')
        return self._api.request('GET', path)

    def graphql(self, query, variables):
        if (type(query) is not str
                or re.match(r'\s*(?:query(?=[\s({])|\{)', query) is None):
            raise ValueError('read_query_required')
        return self._api.graphql(query, variables)


def qualify(*, api, discover, isolate, observe_retention, context, policy_digest):
    """Exercise existing planners without accepting any proposal or writer authority."""
    report = dict.fromkeys(AUTHORITY, False)
    report.update(schema_version=1, scope=SCOPE, disposition='hold',
                  reason='invalid_context', enumerated_prs=None,
                  unavailable_targets=None, scoped_rechecks_passed=0,
                  retention_holds=None, repair_snapshot_coverage_complete=False,
                  enumeration_complete=False, retention_observed=False)
    if not _context_valid(context) or not _hex(policy_digest, 64):
        return report
    report.update(source_revision=context['revision'], run_id=context['run_id'],
                  run_attempt=context['run_attempt'], policy_sha256=policy_digest)
    reader = ReadOnlyAPI(api)
    try:
        repos = discover(reader, owner=OWNER, account_unavailable=True)
        if type(repos) is not list or not 1 <= len(repos) <= 1000:
            raise ValueError('invalid_census')
        identities = set()
        complete = unavailable = 0
        unavailable_repos = set()
        for repo in repos:
            identity = repo['databaseId']
            if (not _positive(identity) or identity in identities
                    or type(repo['observations']) is not list
                    or type(repo['unavailable_targets']) is not list):
                raise ValueError('invalid_census')
            identities.add(identity)
            complete += len(repo['observations'])
            unavailable += len(repo['unavailable_targets'])
            if repo['unavailable_targets']:
                unavailable_repos.add(identity)
        if complete + unavailable > 10000:
            raise ValueError('inventory_budget')
        rows, attempted = isolate(reader, repos, owner=OWNER, policy_digest=policy_digest)
        if type(rows) is not list or len(rows) != len(identities) or type(attempted) is not int:
            raise ValueError('invalid_isolation')
        observed = set()
        passed = failed = 0
        for row in rows:
            identity, status, reason = row['repository_id'], row['status'], row['reason']
            if not _positive(identity) or identity not in identities or identity in observed:
                raise ValueError('invalid_isolation')
            observed.add(identity)
            if status == 'scoped_recheck_passed' and reason == 'advisory_recheck_only':
                if identity in unavailable_repos:
                    raise ValueError('unavailable_candidate')
                passed += 1
            elif status == 'held' and reason in HELD_REASONS:
                if ((identity in unavailable_repos) != (reason == 'repository_has_unavailable_target')):
                    raise ValueError('unavailable_accounting')
                failed += reason in ('repository_recheck_changed', 'repository_recheck_unavailable')
            else:
                raise ValueError('invalid_isolation')
        if not 0 <= attempted <= 4 or attempted != passed + failed:
            raise ValueError('invalid_recheck_budget')
        report.update(enumeration_complete=True, enumerated_prs=complete + unavailable,
                      unavailable_targets=unavailable,
                      repair_snapshot_coverage_complete=unavailable == 0,
                      scoped_rechecks_passed=passed, scoped_rechecks_attempted=attempted,
                      scoped_rechecks_failed=failed)
        retained = observe_retention(get=lambda path: reader.request('GET', path),
                                     repository=REPOSITORY, repository_id=REPOSITORY_ID,
                                     default_branch='main', scope=SCOPE)
        if (type(retained) is not dict or retained.get('scope') != SCOPE
                or retained.get('disposition') != 'observed_public'
                or not all(retained.get(flag) is False for flag in AUTHORITY
                           if flag != 'queue_mutation_authorized')
                or type(retained.get('open_prs')) is not int or not 0 <= retained['open_prs'] <= 100
                or type(retained.get('automatic_deletion_enabled')) is not bool
                or not _hex(retained.get('inventory_sha256'), 64)
                or type(retained.get('retention_holds')) is not list
                or len(retained['retention_holds']) > retained['open_prs']):
            return dict(report, reason='retention_observation_held', api_requests=reader.calls)
        parents = [row['parent_number'] for row in retained['retention_holds']]
        if any(not _positive(n) for n in parents) or len(set(parents)) != len(parents):
            raise ValueError('invalid_retention_accounting')
        report.update(retention_observed=True, retention_open_prs=retained['open_prs'],
                      automatic_deletion_enabled=retained['automatic_deletion_enabled'],
                      retention_holds=len(parents),
                      retention_inventory_sha256=retained['inventory_sha256'],
                      api_requests=reader.calls)
        if failed or passed == 0:
            return dict(report, reason='isolation_not_qualified')
        return dict(report, disposition='observed_public_advisories', reason='advisory_only')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        return dict(report, reason='observation_held', api_requests=reader.calls)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    from merge_conflict_github import API, discover, isolated_repository_plan, source_identity
    from pr_stack_lifecycle import observe_stack_retention

    root = Path(__file__).resolve().parents[1]
    try:
        context = dict(repository=os.environ['GITHUB_REPOSITORY'], ref=os.environ['GITHUB_REF'],
                       event=os.environ['GITHUB_EVENT_NAME'], revision=os.environ['GITHUB_SHA'],
                       run_id=int(os.environ['GITHUB_RUN_ID']),
                       run_attempt=int(os.environ['GITHUB_RUN_ATTEMPT']))
        if not _context_valid(context):
            raise ValueError('invalid_context')
        checked_out = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                                              text=True, timeout=10).strip()
        if checked_out != context['revision']:
            raise ValueError('source_revision_mismatch')
        report = qualify(api=API(os.environ['GH_TOKEN']), discover=discover,
                         isolate=isolated_repository_plan, observe_retention=observe_stack_retention,
                         context=context, policy_digest=source_identity())
        report['producer_sha256'] = {
            path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in (
                'scripts/merge_conflict_advisory_qualification.py',
                'scripts/pr_stack_lifecycle.py',
                '.github/workflows/conflict-controller-qualification.yml')}
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write('\n')
        print(json.dumps(report, sort_keys=True))
        return 0 if report['disposition'] == 'observed_public_advisories' else 2
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        print('{"disposition":"hold","reason":"qualification_context_unavailable"}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
