#!/usr/bin/env python3
"""Read-only local operator view of the existing public F03 proposal queue.

No consumer checkout, package execution, candidate preparation, local retry
ledger, queue mutation, model or PR publication. Existing F03 workers retain
all preparation and attempt ownership; this view cannot grant a dispatch.
"""

import argparse
import json
import os
import re

import merge_conflict_github as github
from merge_conflict_controller import (ControllerError, MAX_ATTEMPTS, PREPARED,
                                       disposition, operation_key, require_repo,
                                       require_sha, validate_state)

OWNER = 'edithatogo'


class ReadOnlyAPI(github.API):
    """Constrain the existing transport to native metadata reads."""

    def graphql_mutation(self, query, variables):
        raise ControllerError('local_writer_refused')

    def request(self, method, path, payload=None, *, read_only_graphql=False):
        if not ((method == 'GET' and payload is None and read_only_graphql is False)
                or (method == 'POST' and path == '/graphql' and read_only_graphql is True
                    and type(payload) is dict and set(payload) == {'query', 'variables'}
                    and type(payload['query']) is str
                    and re.match(r'\s*(?:query(?=[\s({])|\{)', payload['query']))):
            raise ControllerError('local_writer_refused')
        return super().request(method, path, payload, read_only_graphql=read_only_graphql)


def _report(status='hold', reason='local_observation_unavailable', **extra):
    return {'schema_version': 1, 'scope': 'public_local_advisory', 'disposition': status,
            'reason': reason, 'items': [], 'queue_commit': None, 'policy_sha256': None,
            'preparation_attempts': 0, 'write_authorized': False, 'merge_authorized': False,
            'execute_authorized': False, 'inference_authorized': False,
            'consumer_suite_verified': False, 'freshness_verified': False,
            'queue_write_authorized': False, **extra}


def _repo_name(value):
    name = require_repo(value)
    if name.split('/')[0].casefold() != OWNER:
        raise ControllerError('local_scope_refused')
    return name


def inspect_queue(repositories, state, *, queue_commit, policy_digest):
    """Project the canonical eligibility and exact recorded operation history.

    A provider observation and immutable queue read are not an atomic snapshot.
    No route is an authorization or a substitute for fresh central revalidation.
    Never mutate, prune, increment or save the caller's existing queue.
    """
    try:
        validate_state(state)
        if (type(repositories) is not list or len(repositories) > github.MAX_REPOSITORIES
                or type(policy_digest) is not str or not re.fullmatch(r'[0-9a-f]{64}', policy_digest)):
            raise ControllerError('invalid_local_context')
        if queue_commit is not None:
            require_sha(queue_commit)
        elif state['items'] or 'continuation' in state:
            raise ControllerError('queue_identity_missing')
        items, identities, names = [], set(), set()
        for repo in repositories:
            github._isolated_inventory(repo, OWNER)
            identity = repo['databaseId']
            name = repo['nameWithOwner']
            if identity in identities or name.casefold() in names or repo['unavailable_targets']:
                raise ControllerError('local_inventory_incomplete')
            identities.add(identity)
            names.add(name.casefold())
            for row in repo['observations']:
                status, reason = disposition(row)
                key = operation_key(row, policy_digest)
                previous = state['items'].get(key)
                attempts = None if queue_commit is None else previous['attempts'] if previous else 0
                if status == 'prepare':
                    if queue_commit is None:
                        status, reason = 'hold_queue_unobserved', 'queue_identity_missing'
                    elif previous and (previous.get('prepared_result') or (
                            previous['status'] in PREPARED and disposition(previous['snapshot'])[0] == 'prepare')):
                        status, reason = 'inspect_recorded_result', 'central_revalidation_required'
                    elif attempts >= MAX_ATTEMPTS:
                        status, reason = 'hold_attempt_budget', 'attempt_budget'
                    else:
                        status, reason = 'central_preparation_required', 'central_revalidation_required'
                items.append({'repository': name, 'repository_id': identity, 'number': row['number'],
                              'head_sha': row['head_sha'], 'base_sha': row['base_sha'],
                              'operation_key': key, 'recorded_attempts': attempts,
                              'route': status, 'reason': reason})
                if len(items) > github.MAX_PRS:
                    raise ControllerError('local_inventory_budget')
        return _report('observed', 'advisory_only', queue_commit=queue_commit,
                       policy_sha256=policy_digest,
                       items=sorted(items, key=lambda row: (row['repository'], row['number'])))
    except (ControllerError, ValueError, KeyError, TypeError, AttributeError, OSError, RecursionError):
        return _report()


def collect(api, *, repository=None, owner=None):
    """Reuse existing native discovery and immutable central queue loading only."""
    try:
        if (repository is None) == (owner is None) or (owner is not None and owner != OWNER):
            raise ControllerError('local_scope_refused')
        if repository is not None:
            _repo_name(repository)
        rows = github.discover(api, repository=repository, owner=owner, account_unavailable=True)
        if repository is not None and (len(rows) != 1 or
                rows[0]['nameWithOwner'].casefold() != repository.casefold()):
            raise ControllerError('local_scope_refused')
        store = github.QueueStore(api, github.CENTRAL)
        state = store.load()
        return inspect_queue(rows, state, queue_commit=store.head,
                             policy_digest=github.source_identity())
    except (ControllerError, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return _report()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument('--repository', help='Explicit public repository owned by edithatogo')
    scope.add_argument('--public-owner', choices=[OWNER])
    parser.add_argument('--dry-run', action='store_true', help='Compatibility flag; all invocations are read-only')
    args = parser.parse_args(argv)
    if args.repository:
        try:
            _repo_name(args.repository)
        except ControllerError:
            parser.error('repository must be in the explicit public owner scope')
    try:
        result = collect(ReadOnlyAPI(os.environ.get('GH_TOKEN', '')), repository=args.repository,
                         owner=args.public_owner)
    except (ControllerError, ValueError, OSError):
        result = _report()
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result['disposition'] == 'observed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
