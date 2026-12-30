"""GitHub discovery and durable public proposal queue for the F03 controller.

This controller performs no PR branch writes, PR merges, test execution or
inference. Its only optional remote mutation is its dedicated metadata branch.
The shared API transport also exposes a one-attempt mutation primitive for the
separate fixed synthetic canary. A repository's code and PR payloads are never
executed by a credential-bearing runner.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import selectors
import signal
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from merge_conflict_controller import (ControllerError, SCHEMA, CONTINUATION_SCHEMA, FAIR_PREPARATION_SCHEMA,
    MAX_SERVICE_TICKET,
    canonical, digest, empty_state, detection, disposition, fair_preparation_plan, normalize, operation_key,
    reconcile, record_preparation_service, require_repo, require_sha, rollout_priority, validate_state)


MAX_RESPONSE = 4 * 1024 * 1024
MAX_QUEUE_BYTES = 2 * 1024 * 1024
MAX_TRANSFER = 32 * 1024 * 1024
MAX_REQUESTS = 160
MAX_REPOSITORIES = 1000
MAX_PRS = 10000
MAX_PACK_BYTES = 256 * 1024 * 1024
MAX_PREPARE = 4
STATE_BRANCH = 'automation/merge-conflicts-state'
STATE_PATH = 'queue.json'
CENTRAL = 'edithatogo/repository-standards'
# Accepted schema-2 reader floor. The hosted wrapper also binds the actual
# checkout; this constant alone is not evidence of installed-reader admission.
CONTINUATION_READER_REVISION = 'd57861252f8256be16912dc27f4cf7c63f13203c'
PR_FIELDS = '''number isDraft headRefOid baseRefOid mergeable mergeStateStatus reviewDecision
  headRepository { databaseId }
  headRef { target { oid } }
  baseRef { name target { oid } }
  labels(first:50) { nodes { name } pageInfo { hasNextPage } }'''
REPO_FIELDS = '''databaseId nameWithOwner isPrivate isArchived
  defaultBranchRef { name target { oid } }'''
PAGE_FIELDS = 'pageInfo { hasNextPage endCursor }'


def _bounded_http_trace(status, request_id):
    # Only a narrow native request-ID format is retained. Missing, duplicate,
    # malformed or future unsupported formats remain unknown, never raw text.
    return {'observed_http_status': status if type(status) is int and 100 <= status <= 599 else None,
            'github_request_id': request_id if (type(request_id) is str and len(request_id) <= 84
                and re.fullmatch(r'[0-9A-Fa-f]{1,16}(?::[0-9A-Fa-f]{1,16}){4}', request_id)) else None}


def _response_trace(response):
    headers = getattr(response, 'headers', None)
    get_all = getattr(headers, 'get_all', None)
    values = get_all('X-GitHub-Request-Id', []) if callable(get_all) else []
    return _bounded_http_trace(getattr(response, 'status', None),
                               values[0] if type(values) is list and len(values) == 1 else None)


class TransportError(ControllerError):
    def __init__(self, code, status=None, *, observed_http_status=None, github_request_id=None):
        super().__init__(code)
        self.status = status
        trace = _bounded_http_trace(observed_http_status, github_request_id)
        self.observed_http_status = trace['observed_http_status']
        self.github_request_id = trace['github_request_id']


class MutationResponseError(TransportError):
    """Bounded response retained only for a caller's exact rejection predicate.

    The exception text is fixed. Never print the response or accept an unknown
    GraphQL error as proof that a mutation's precondition was evaluated.
    """

    def __init__(self, response, *, observed_http_status=None, github_request_id=None):
        super().__init__('graphql_incomplete', observed_http_status=observed_http_status,
                         github_request_id=github_request_id)
        self.status = self.observed_http_status
        self.response = response


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ControllerError('duplicate_json_key')
            result[key] = value
        return result
    def constant(_):
        raise ControllerError('nonfinite_json')
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (ValueError, UnicodeError, RecursionError):
        raise ControllerError('invalid_json') from None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        raise TransportError('redirect_refused')


class API:
    def __init__(self, token, *, opener=None):
        if type(token) is not str or not token or any(char.isspace() for char in token):
            raise TransportError('credential_unavailable')
        self.token, self.calls, self.bytes = token, 0, 0
        self.deadline = time.monotonic() + 600
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    def request(self, method, path, payload=None, *, read_only_graphql=False, include_link=False,
                include_trace=False):
        if (not path.startswith('/') or path.startswith('//') or '..' in path
                or method not in ('GET', 'POST', 'PATCH')
                or type(read_only_graphql) is not bool
                or type(include_link) is not bool or (include_link and method != 'GET')
                or type(include_trace) is not bool or (include_trace and (
                    method != 'POST' or path != '/graphql' or read_only_graphql or include_link))
                or (read_only_graphql and (
                    method != 'POST' or path != '/graphql' or type(payload) is not dict
                    or set(payload) != {'query', 'variables'} or type(payload.get('query')) is not str
                    or re.match(r'\s*(?:query(?=[\s({])|\{)', payload['query']) is None))):
            raise TransportError('invalid_api_request')
        raw = canonical(payload) if payload is not None else None
        request = urllib.request.Request('https://api.github.com' + path, data=raw, method=method,
            headers={'Accept': 'application/vnd.github+json', 'Authorization': 'Bearer ' + self.token,
                     'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'standards-conflict-controller',
                     'Content-Type': 'application/json'})
        # Reads may retry a bounded transient gateway response. Mutations never
        # do: an ambiguous response must be reconciled against remote truth.
        attempts = 3 if method == 'GET' or read_only_graphql else 1
        for attempt in range(attempts):
            if self.calls >= MAX_REQUESTS or time.monotonic() >= self.deadline:
                raise TransportError('api_budget')
            self.calls += 1
            trace = {}
            try:
                with self.opener.open(request, timeout=min(30, max(1, self.deadline - time.monotonic()))) as response:
                    trace = _response_trace(response) if include_trace else {}
                    output = response.read(MAX_RESPONSE + 1)
                    self.bytes += len(output)
                    if len(output) > MAX_RESPONSE or self.bytes > MAX_TRANSFER:
                        raise TransportError('api_bytes_budget', **trace)
                    try:
                        value = decode(output)
                    except ControllerError as error:
                        if include_trace:
                            raise TransportError(str(error), **trace) from None
                        raise
                    if include_trace:
                        return value, trace
                    return (value, response.headers.get('Link', '')) if include_link else value
            except urllib.error.HTTPError as error:
                status = error.code
                trace = _response_trace(error)
                error.close()
                if status in (502, 503, 504) and attempt + 1 < attempts:
                    time.sleep(attempt + 1)
                    continue
                # No raw response, repository name or credential in diagnostics.
                raise TransportError('api_rate_limited' if status in (429, 403) else 'api_unavailable',
                                     status, **trace) from None
            except (urllib.error.URLError, TimeoutError, OSError):
                raise TransportError('api_transport_unavailable', **trace) from None

    def graphql(self, query, variables):
        # Only an explicit query (or GraphQL's anonymous query shorthand) may
        # use transport retries. Multiple unnamed operations are rejected by
        # GraphQL; no operationName is forwarded to select a hidden mutation.
        if type(query) is not str or re.match(r'\s*(?:query(?=[\s({])|\{)', query) is None:
            raise TransportError('read_query_required')
        response = self.request('POST', '/graphql', {'query': query, 'variables': variables},
                                read_only_graphql=True)
        if type(response) is not dict or response.get('errors') or type(response.get('data')) is not dict:
            raise TransportError('graphql_incomplete')
        return response['data']

    def graphql_mutation(self, query, variables):
        """One attempt only; a caller must reconcile an ambiguous remote result."""
        if type(query) is not str or re.match(r'\s*mutation(?=[\s({])', query) is None:
            raise TransportError('mutation_required')
        response, trace = self.request('POST', '/graphql', {'query': query, 'variables': variables},
                                       include_trace=True)
        if (type(response) is dict and type(response.get('errors')) is list and response['errors']
                and all(type(error) is dict and error.get('type') == 'FORBIDDEN'
                        for error in response['errors'])):
            raise TransportError('graphql_forbidden', 403, **trace)
        if type(response) is not dict or response.get('errors') or type(response.get('data')) is not dict:
            raise MutationResponseError(response, **trace)
        return response['data']


def _connection(value, seen):
    try:
        nodes, page = value['nodes'], value['pageInfo']
        if type(nodes) is not list or type(page['hasNextPage']) is not bool:
            raise ControllerError('invalid_pagination')
        cursor = page.get('endCursor') if page['hasNextPage'] else None
        if page['hasNextPage'] and (type(cursor) is not str or not cursor or cursor in seen):
            raise ControllerError('pagination_cycle')
        if cursor:
            seen.add(cursor)
        return nodes, cursor
    except (KeyError, TypeError):
        raise ControllerError('incomplete_pagination') from None


def _discovery_page(api, query, variables, *, phase, shapes):
    """Reduce a timed-out read at the same cursor; never accept partial data.

    Each shape still uses API's finite read retries and shared request/time/byte
    budgets. Authentication, rate limits, malformed data and GraphQL errors do
    not authorize a smaller-query retry. No identifiers enter diagnostics.
    """
    for index, shape in enumerate(shapes):
        previous = getattr(api, 'discovery_progress', {})
        api.discovery_progress = {
            'phase': phase, **shape,
            'responses_received': previous.get('responses_received', 0),
            'page_reductions': previous.get('page_reductions', 0) + (index > 0),
        }
        try:
            data = api.graphql(query, {**variables, **shape})
        except TransportError as error:
            if error.status not in (502, 503, 504) or index + 1 == len(shapes):
                raise
        else:
            api.discovery_progress['responses_received'] += 1
            return data


def _metadata_fault(repository, pr):
    """Describe an observed shape defect without exporting provider values.

    Called only after the existing normalizer refused incomplete metadata.
    Paths and categories are fixed literals, not exception text, label values,
    repository names, PR numbers or other provider-controlled identifiers.
    This is diagnostic only; it does not repair or accept the observation.
    """
    def shape(root, path, expected, *, prefix=''):
        value = root
        traversed = prefix
        for key in path:
            traversed = f'{traversed}.{key}' if traversed else key
            if type(value) is not dict:
                return {'field': traversed, 'problem': 'wrong_shape'}
            if key not in value:
                return {'field': traversed, 'problem': 'missing'}
            value = value[key]
            if value is None:
                return {'field': traversed, 'problem': 'null'}
        if type(value) is not expected:
            return {'field': traversed, 'problem': 'wrong_shape'}
        return None

    if type(pr) is not dict:
        return {'field': 'pullRequest', 'problem': 'null' if pr is None else 'wrong_shape'}
    if type(repository) is not dict:
        return {'field': 'repository', 'problem': 'null' if repository is None else 'wrong_shape'}

    for path, expected in (
            (('labels',), dict), (('labels', 'nodes'), list)):
        fault = shape(pr, path, expected)
        if fault is not None:
            return fault
    for label in pr['labels']['nodes']:
        if type(label) is not dict:
            return {'field': 'labels.nodes', 'problem': 'null' if label is None else 'wrong_shape'}
        fault = shape(label, ('name',), str, prefix='labels.nodes')
        if fault is not None:
            return fault
    for path, expected in (
            (('labels', 'pageInfo'), dict), (('labels', 'pageInfo', 'hasNextPage'), bool),
            (('baseRef',), dict), (('baseRef', 'name'), str),
            (('baseRef', 'target'), dict), (('baseRef', 'target', 'oid'), str),
            (('headRef',), dict), (('headRef', 'target'), dict),
            (('headRef', 'target', 'oid'), str),
            (('headRepository',), dict), (('headRepository', 'databaseId'), int),
            (('headRefOid',), str), (('baseRefOid',), str),
            (('number',), int), (('isDraft',), bool),
            (('mergeable',), str), (('mergeStateStatus',), str)):
        fault = shape(pr, path, expected)
        if fault is not None:
            return fault
    for key, expected in (('nameWithOwner', str), ('databaseId', int),
                          ('isPrivate', bool), ('isArchived', bool)):
        fault = shape(repository, (key,), expected, prefix='repository')
        if fault is not None:
            return fault
    return {'field': 'unknown', 'problem': 'unclassified'}


def _base_ref_recheck(api, repository, pr):
    """Bounded diagnostic-only readback of an explicitly null native baseRef.

    The independently named ref is not a substitute for the PR's native
    binding (it could have been recreated). Even complete corroboration
    leaves the original incomplete inventory refused in this increment.
    """
    repo_keys = ('databaseId', 'nameWithOwner', 'isPrivate', 'isArchived')
    extras = ('state', 'baseRefName')
    try:
        owner, name = require_repo(repository['nameWithOwner']).split('/')
        number = pr['number']
        if type(number) is not int or number < 1:
            return 'invalid_point_metadata'
        require_sha(pr['headRefOid'])
        require_sha(pr['baseRefOid'])
        require_sha(pr['headRef']['target']['oid'])
        if type(pr['headRepository']['databaseId']) is not int or pr['headRepository']['databaseId'] < 1:
            return 'invalid_point_metadata'
        repo_identity = canonical({key: repository[key] for key in repo_keys})
        initial_identity = canonical({key: value for key, value in pr.items() if key != 'baseRef'})
        variables = {'owner': owner, 'name': name, 'number': number}
        point_fields = ' pullRequest(number:$number){' + PR_FIELDS + ' state baseRefName}'
        query = ('query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){'
                 + REPO_FIELDS + point_fields + '}}')
        point = api.graphql(query, variables)['repository']
        direct = point['pullRequest']
        if (canonical({key: point[key] for key in repo_keys}) != repo_identity
                or direct['state'] != 'OPEN'
                or canonical({key: value for key, value in direct.items()
                              if key != 'baseRef' and key not in extras}) != initial_identity):
            return 'identity_changed'
        # GraphQL variables bind the qualified ref; never interpolate a
        # provider-supplied branch into a query or a transport URL.
        base_name = direct['baseRefName']
        if (type(base_name) is not str or not 1 <= len(base_name) <= 255
                or not re.fullmatch(r'[A-Za-z0-9_./-]+', base_name)
                or '..' in base_name
                or any(not part or part.startswith('.') or part.endswith('.lock')
                       for part in base_name.split('/'))
                or base_name.endswith('.')):
            return 'invalid_point_metadata'
        query = ('query($owner:String!,$name:String!,$number:Int!,$qualifiedName:String!){'
                 'repository(owner:$owner,name:$name){' + REPO_FIELDS + point_fields
                 + ' namedTarget:ref(qualifiedName:$qualifiedName){name target{oid}}}}')
        confirmation = api.graphql(query, {**variables, 'qualifiedName': 'refs/heads/' + base_name})['repository']
        if (canonical({key: confirmation[key] for key in repo_keys}) != repo_identity
                or canonical(confirmation['pullRequest']) != canonical(direct)):
            return 'identity_changed'
        target = confirmation['namedTarget']
        if target is None:
            return ('native_ref_null_named_target_unavailable' if direct['baseRef'] is None
                    else 'named_target_inconsistent')
        if target['name'] != base_name:
            return 'named_target_inconsistent'
        target_sha = require_sha(target['target']['oid'])
        if direct['baseRef'] is None:
            return 'native_ref_null_named_target_present'
        normalized = normalize(point, direct)
        return ('native_ref_and_named_target_present'
                if normalized['base_ref'] == base_name and normalized['base_sha'] == target_sha
                else 'named_target_inconsistent')
    except TransportError:
        return 'recheck_unavailable'
    except (ControllerError, KeyError, TypeError, ValueError, AttributeError):
        return 'invalid_point_metadata'


UNAVAILABLE_BASE_EVIDENCE = 'native_ref_null_named_target_unavailable'


def _unavailable_target_record(repository, pr):
    """Account for one corroborated unavailable ref, never fabricate a snapshot.

    Called only after the native PR and named-ref readbacks agree. Other
    malformed or ambiguous fields cannot become an enumerated exception.
    The record intentionally lacks head/base pair and operation-key fields.
    """
    def positive(value):
        return type(value) is int and 0 < value < 2**63

    try:
        labels = pr['labels']
        if (pr['baseRef'] is not None
                or not all(positive(value) for value in
                           (repository['databaseId'], pr['number'],
                            pr['headRepository']['databaseId']))
                or type(repository['isPrivate']) is not bool
                or repository['isArchived'] is not False
                or type(pr['isDraft']) is not bool
                or type(labels['nodes']) is not list
                or len(labels['nodes']) > 50
                or labels['pageInfo']['hasNextPage'] is not False
                or any(type(label) is not dict or type(label.get('name')) is not str
                       or not label['name'] for label in labels['nodes'])
                or pr['mergeable'] not in ('CONFLICTING', 'MERGEABLE', 'UNKNOWN')
                or pr['mergeStateStatus'] not in ('BEHIND', 'BLOCKED', 'CLEAN', 'DIRTY',
                                                  'DRAFT', 'HAS_HOOKS', 'UNKNOWN', 'UNSTABLE')
                or pr['reviewDecision'] not in (None, 'APPROVED', 'CHANGES_REQUESTED',
                                                 'REVIEW_REQUIRED')):
            raise ControllerError('unavailable_target_metadata_invalid')
        head = require_sha(pr['headRefOid'])
        if require_sha(pr['headRef']['target']['oid']) != head:
            raise ControllerError('unavailable_target_head_stale')
        require_sha(pr['baseRefOid'])
        return {'repository': require_repo(repository['nameWithOwner']),
                'repository_id': repository['databaseId'], 'number': pr['number'],
                'status': 'held', 'reason': 'base_reference_unavailable',
                'reference_evidence': UNAVAILABLE_BASE_EVIDENCE}
    except (KeyError, TypeError, AttributeError):
        raise ControllerError('unavailable_target_metadata_invalid') from None


def _pull_pages(api, repository, first=None, *, unavailable_targets=None):
    owner, name = require_repo(repository['nameWithOwner']).split('/')
    cursor, seen, observations, numbers = None, set(), [], set()
    while True:
        origin = 'nested_pr' if first is not None else 'paged_pr'
        if first is not None:
            connection, first = first, None
        else:
            query = ('query($owner:String!,$name:String!,$cursor:String,$page_size:Int!){repository(owner:$owner,name:$name){'
                     'pullRequests(first:$page_size,states:OPEN,after:$cursor,orderBy:{field:CREATED_AT,direction:ASC}){'
                     'nodes{' + PR_FIELDS + '}' + PAGE_FIELDS + '}}}')
            data = _discovery_page(api, query, {'owner': owner, 'name': name, 'cursor': cursor},
                                   phase='pull_requests',
                                   shapes=tuple({'page_size': size} for size in (25, 5, 1)))
            connection = data['repository']['pullRequests']
        nodes, cursor = _connection(connection, seen)
        for node in nodes:
            unavailable = False
            try:
                row = normalize(repository, node)
            except ControllerError as error:
                corroboration = None
                if str(error) == 'incomplete_provider_metadata':
                    fault = _metadata_fault(repository, node)
                    api.discovery_progress['metadata_fault'] = {**fault, 'origin': origin}
                    if fault == {'field': 'baseRef', 'problem': 'null'}:
                        corroboration = _base_ref_recheck(api, repository, node)
                        api.discovery_progress['base_ref_recheck'] = corroboration
                if unavailable_targets is None or corroboration != UNAVAILABLE_BASE_EVIDENCE:
                    raise
                row = _unavailable_target_record(repository, node)
                unavailable = True
            if row['number'] in numbers:
                raise ControllerError('duplicate_pull_request')
            numbers.add(row['number'])
            if unavailable:
                unavailable_targets.append(row)
            else:
                observations.append(row)
            if len(numbers) > MAX_PRS:
                raise ControllerError('pull_request_budget')
        if cursor is None:
            return observations


def discover(api, *, repository=None, owner=None, account_unavailable=False):
    """Enumerate the requested scope; strict callers require full snapshots.

    Explicit accounting mode separates corroborated unavailable references
    from normal observations. It does not confer repair-snapshot coverage,
    eligibility, or permission to prune/publish. All other failures hold.
    """
    if type(account_unavailable) is not bool:
        raise ControllerError('invalid_discovery_accounting_mode')

    def pull_observations(repo, first=None):
        unavailable = [] if account_unavailable else None
        rows = _pull_pages(api, repo, first, unavailable_targets=unavailable)
        if account_unavailable:
            repo['unavailable_targets'] = unavailable
        return rows

    if repository is not None:
        org, name = require_repo(repository).split('/')
        data = api.graphql('query($owner:String!,$name:String!){repository(owner:$owner,name:$name){'
                           + REPO_FIELDS + '}}', {'owner': org, 'name': name})
        repo = data['repository']
        if not repo or repo['nameWithOwner'].casefold() != repository.casefold():
            raise ControllerError('repository_unavailable')
        repo['observations'] = pull_observations(repo)
        return [repo]
    if type(owner) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', owner):
        raise ControllerError('invalid_owner')
    repos, ids, seen, cursor, total = [], set(), set(), None, 0
    query = ('query($owner:String!,$cursor:String,$page_size:Int!,$initial_pr_size:Int!){user(login:$owner){repositories(first:$page_size,after:$cursor,'
             'ownerAffiliations:[OWNER],privacy:PUBLIC,orderBy:{field:NAME,direction:ASC}){nodes{'
             + REPO_FIELDS + ' pullRequests(first:$initial_pr_size,states:OPEN,orderBy:{field:CREATED_AT,direction:ASC}){'
             'nodes{' + PR_FIELDS + '}' + PAGE_FIELDS + '}}' + PAGE_FIELDS + '}}}')
    while True:
        data = _discovery_page(api, query, {'owner': owner, 'cursor': cursor},
                               phase='repositories', shapes=tuple(
                                   {'page_size': repos, 'initial_pr_size': prs}
                                   for repos, prs in ((5, 25), (2, 5), (1, 1))))
        nodes, cursor = _connection(data['user']['repositories'], seen)
        for repo in nodes:
            require_repo(repo['nameWithOwner'])
            if (repo['isPrivate'] is not False or repo['nameWithOwner'].split('/')[0].casefold() != owner.casefold()
                    or repo['databaseId'] in ids):
                raise ControllerError('repository_scope_mismatch')
            ids.add(repo['databaseId'])
            first = repo.pop('pullRequests')
            if repo['isArchived']:
                repo['observations'] = []
                if account_unavailable:
                    repo['unavailable_targets'] = []
            else:
                repo['observations'] = pull_observations(repo, first)
            total += len(repo['observations']) + len(repo.get('unavailable_targets', []))
            repos.append(repo)
            if len(repos) > MAX_REPOSITORIES or total > MAX_PRS:
                raise ControllerError('discovery_budget')
        if cursor is None:
            return sorted(repos, key=rollout_priority)


def _isolated_inventory(repo, owner):
    """Validate a complete public repository snapshot for advisory comparison."""
    try:
        name = require_repo(repo['nameWithOwner'])
        identity = repo['databaseId']
        if (type(identity) is not int or not 0 < identity < 2**63
                or name.split('/')[0].casefold() != owner.casefold()
                or repo['isPrivate'] is not False
                or type(repo['isArchived']) is not bool
                or type(repo['observations']) is not list
                or len(repo['observations']) > MAX_PRS):
            raise ControllerError('isolated_inventory_invalid')
        seen = set()
        for row in repo['observations']:
            if (type(row) is not dict or row['repository'] != name
                    or type(row['repository_id']) is not int or row['repository_id'] != identity
                    or row['private'] is not False or row['archived'] is not repo['isArchived']
                    or type(row['number']) is not int or not 0 < row['number'] < 2**63
                    or row['number'] in seen
                    or type(row['head_repository_id']) is not int
                    or not 0 < row['head_repository_id'] < 2**63
                    or any(type(row[key]) is not bool for key in
                           ('draft', 'hold_label', 'labels_incomplete'))
                    or row['mergeable'] not in ('CONFLICTING', 'MERGEABLE', 'UNKNOWN')
                    or row['merge_state'] not in ('BEHIND', 'BLOCKED', 'CLEAN', 'DIRTY',
                                                   'DRAFT', 'HAS_HOOKS', 'UNKNOWN', 'UNSTABLE')
                    or row['review_decision'] not in (None, 'APPROVED', 'CHANGES_REQUESTED',
                                                      'REVIEW_REQUIRED')
                    or type(row['base_ref']) is not str
                    or not 1 <= len(row['base_ref']) <= 255
                    or any(ord(ch) < 32 for ch in row['base_ref'])):
                raise ControllerError('isolated_inventory_invalid')
            for field in ('head_sha', 'head_ref_sha', 'base_sha', 'pr_base_sha'):
                require_sha(row[field])
            seen.add(row['number'])
        held = repo.get('unavailable_targets', [])
        if type(held) is not list or len(held) + len(seen) > MAX_PRS:
            raise ControllerError('isolated_inventory_invalid')
        for row in held:
            if (type(row) is not dict or row['repository'] != name
                    or type(row['repository_id']) is not int or row['repository_id'] != identity
                    or type(row['number']) is not int or not 0 < row['number'] < 2**63
                    or row['number'] in seen or row['status'] != 'held'
                    or row['reason'] != 'base_reference_unavailable'
                    or row['reference_evidence'] != UNAVAILABLE_BASE_EVIDENCE):
                raise ControllerError('isolated_inventory_invalid')
            seen.add(row['number'])
        # Compare exact decoded observations, including all veto metadata.
        return canonical({'identity': identity, 'name': name,
                          'archived': repo['isArchived'],
                          'default_ref': repo.get('defaultBranchRef'),
                          'observations': sorted(repo['observations'], key=lambda r: r['number'])})
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ControllerError('isolated_inventory_invalid') from None


def isolated_repository_plan(api, repositories, *, owner, policy_digest):
    """Recheck bounded, unaffected repositories; never execute proposals.

    Complete estate enumeration is a caller precondition. A fresh strict
    repository census must match the entire initial normalized inventory,
    not merely a candidate's head/base. This is same-provider readback, not
    independently authenticated or atomic evidence. No queue load/save,
    preparer, reconciler, model call or authority follows from this plan.
    """
    if (type(owner) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', owner)
            or type(repositories) is not list or len(repositories) > MAX_REPOSITORIES
            or type(policy_digest) is not str
            or not re.fullmatch(r'[0-9a-f]{64}', policy_digest)):
        raise ControllerError('invalid_isolation_context')
    # Validate the full initial scope before making any fresh reads.
    originals, identities, names = [], set(), set()
    for repo in repositories:
        inventory = _isolated_inventory(repo, owner)
        identity, name = repo['databaseId'], repo['nameWithOwner']
        if identity in identities or name.casefold() in names:
            raise ControllerError('isolated_inventory_invalid')
        identities.add(identity)
        names.add(name.casefold())
        originals.append((repo, inventory))

    records = []
    attempted = 0
    stopped = False
    for repo, inventory in originals:
        record = {'repository': repo['nameWithOwner'], 'repository_id': repo['databaseId'],
                  'status': 'held', 'reason': None, 'candidate_number': None}
        records.append(record)
        if repo.get('unavailable_targets'):
            record['reason'] = 'repository_has_unavailable_target'
            continue
        if repo['isArchived']:
            record['reason'] = 'repository_archived'
            continue
        eligible = sorted((row for row in repo['observations']
                           if disposition(row)[0] == 'prepare'),
                          key=lambda row: (row['mergeable'] != 'CONFLICTING', row['number']))
        if not eligible:
            record['reason'] = 'no_eligible_target'
            continue
        if stopped or attempted >= MAX_PREPARE:
            record['reason'] = 'isolation_recheck_budget'
            continue
        attempted += 1
        try:
            fresh = discover(api, repository=record['repository'])
            if (type(fresh) is not list or len(fresh) != 1
                    or fresh[0].get('unavailable_targets')
                    or _isolated_inventory(fresh[0], owner) != inventory):
                record['reason'] = 'repository_recheck_changed'
                continue
        except TransportError as error:
            record['reason'] = 'repository_recheck_unavailable'
            if (error.status in (401, 403, 429, 502, 503, 504)
                    or str(error) in ('api_budget', 'api_bytes_budget', 'api_rate_limited',
                                      'credential_unavailable', 'api_transport_unavailable')):
                stopped = True
            continue
        except (ControllerError, OSError, KeyError, TypeError, ValueError, AttributeError):
            record['reason'] = 'repository_recheck_unavailable'
            continue
        candidate = eligible[0]
        record.update(status='scoped_recheck_passed', reason='advisory_recheck_only',
                      candidate_number=candidate['number'],
                      head_sha=candidate['head_sha'], base_sha=candidate['base_sha'],
                      operation_key=operation_key(candidate, policy_digest),
                      policy_sha256=policy_digest)
    return records, attempted


def observe(api, snapshot):
    owner, name = require_repo(snapshot['repository']).split('/')
    data = api.graphql('query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){'
                      + REPO_FIELDS + ' pullRequest(number:$number){' + PR_FIELDS + ' state}}}',
                      {'owner': owner, 'name': name, 'number': snapshot['number']})
    repo = data['repository']
    if repo['pullRequest']['state'] != 'OPEN':
        raise ControllerError('pull_request_no_longer_open')
    fresh = normalize(repo, repo['pullRequest'])
    if fresh['repository_id'] != snapshot['repository_id'] or fresh['private'] != snapshot['private']:
        raise ControllerError('repository_identity_changed')
    return fresh


def utc_day():
    return datetime.now(timezone.utc).date().toordinal()


def repository_order(snapshots, *, run_number, wakeup, focus_pr, limit):
    """Rotate proposal slots without treating event metadata as authority.

    Ordinary wakeups advance with the caller's run number. Daily catch-up uses a
    separate day cursor, so skipped self-trigger runs cannot lock the run-number
    sequence onto the same subset forever. There is no durable private ledger.
    """
    ordered = sorted(snapshots, key=lambda row: (row['mergeable'] != 'CONFLICTING', row['number']))
    eligible = [row for row in ordered if disposition(row)[0] in ('prepare', 'deferred')]
    others = [row for row in ordered if disposition(row)[0] not in ('prepare', 'deferred')]
    daily = wakeup == 'schedule' or run_number is None
    cursor = utc_day() if daily else run_number - 1
    offset = (cursor * max(1, limit)) % len(eligible) if eligible else 0
    selected = eligible[offset:] + eligible[:offset]
    # Only a PR-target wakeup can nominate a PR, and only an actually discovered
    # open PR participates. All controller eligibility/freshness checks remain.
    focus = focus_pr if wakeup == 'pull_request_target' else None
    if focus is not None:
        selected = [row for row in selected if row['number'] == focus] + [
            row for row in selected if row['number'] != focus]
    return selected + others, {
        'mode': 'daily_rotation' if daily else 'run_rotation',
        'offset': offset, 'eligible_observations': len(eligible),
        'focus_pr': focus if any(row['number'] == focus for row in selected) else None,
        'durable_attempt_ledger': False,
    }


def _disk_bytes(root):
    count, size = 0, 0
    for directory, folders, files in os.walk(root, followlinks=False):
        count += len(folders) + len(files)
        if count > 20000:
            raise ControllerError('acquisition_entries_budget')
        for name in files:
            item = Path(directory) / name
            if item.is_symlink():
                raise ControllerError('acquisition_unsafe_store')
            try:
                size += item.stat().st_size
            except FileNotFoundError:
                continue  # Git can rename an in-flight pack; next pass counts it.
            if size > MAX_PACK_BYTES:
                raise ControllerError('acquisition_bytes_budget')
    return size


def acquire(snapshot, destination, token):
    """Complete exact-revision fetch, no shallow/partial tricks, no persisted token.

    The transport has its own time/output/disk bounds before the stricter offline
    engine inspects content. No PR tree is checked out; no hooks or filters run.
    """
    repo = require_repo(snapshot['repository'])
    head, base = require_sha(snapshot['head_sha']), require_sha(snapshot['base_sha'])
    destination = Path(destination)
    if destination.exists() or destination.parent.resolve() != destination.parent:
        raise ControllerError('acquisition_destination')
    env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'WINDIR') if key in os.environ}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0',
               GIT_NO_REPLACE_OBJECTS='1', GIT_ATTR_NOSYSTEM='1', LC_ALL='C')
    try:
        init = subprocess.run(['git', '-c', 'core.hooksPath=' + os.devnull, 'init', '--bare',
                               '--template=', '--object-format=sha1', str(destination)],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.SubprocessError):
        raise ControllerError('acquisition_init_failed') from None
    if init.returncode:
        raise ControllerError('acquisition_init_failed')
    if snapshot['private']:
        header = base64.b64encode(('x-access-token:' + token).encode()).decode()
        env.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.https://github.com/.extraheader',
                   GIT_CONFIG_VALUE_0='AUTHORIZATION: basic ' + header)
    argv = ['git', '-C', str(destination), '-c', 'core.hooksPath=' + os.devnull,
            '-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always',
            '-c', 'http.followRedirects=false', '-c', 'credential.helper=',
            '-c', 'fetch.fsckObjects=true', '-c', 'transfer.fsckObjects=true',
            '-c', 'fetch.recurseSubmodules=false', 'fetch', '--no-tags', '--no-write-fetch-head',
            '--no-recurse-submodules', 'https://github.com/' + repo + '.git', head, base]
    process, until, captured = None, time.monotonic() + 90, 0
    try:
        process = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            selector.register(process.stderr, selectors.EVENT_READ)
            while selector.get_map():
                if time.monotonic() >= until:
                    raise ControllerError('acquisition_timeout')
                _disk_bytes(destination)
                for key, _ in selector.select(0.2):
                    chunk = os.read(key.fileobj.fileno(), 8192)
                    if not chunk:
                        selector.unregister(key.fileobj)
                    captured += len(chunk)
                    if captured > 1024 * 1024:
                        raise ControllerError('acquisition_output_budget')
        if process.wait(timeout=max(0.001, until - time.monotonic())):
            raise ControllerError('acquisition_unavailable')
        _disk_bytes(destination)
    except (OSError, subprocess.SubprocessError):
        raise ControllerError('acquisition_unavailable') from None
    finally:
        if process is not None:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            process.stdout.close()
            process.stderr.close()


def prepare(api, snapshot, output_directory):
    from merge_conflict_candidate import CandidateError, _Git, _conflicts, _preflight, _store
    from merge_conflict_tree import TreeError, run as assemble
    key = digest({'repo': snapshot['repository_id'], 'pr': snapshot['number'],
                  'head': snapshot['head_sha'], 'base': snapshot['base_sha']})
    try:
        with tempfile.TemporaryDirectory(prefix='conflict-objects-') as directory:
            store = Path(directory) / 'objects.git'
            acquire(snapshot, store, api.token)
            git = _Git(_store(store))
            _preflight(git, snapshot['head_sha'], snapshot['base_sha'])
            code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z',
                                 snapshot['head_sha'], snapshot['base_sha'])
            paths = _conflicts(raw)[1] if code == 1 else []
            if code not in (0, 1):
                raise ControllerError('unsupported_native_result')
            # This exact list permits a proposal. It does not enroll paths for a
            # writer; the repair engine still vetoes protected or unsafe paths.
            result = assemble(repo=store, head=snapshot['head_sha'], base=snapshot['base_sha'],
                              allowed_paths=paths, output=Path(output_directory) / (key + '.json'))
            return result
    except (ControllerError, CandidateError, TreeError) as error:
        if str(error) in ('acquisition_unavailable', 'acquisition_timeout', 'git_unavailable',
                          'api_unavailable', 'api_rate_limited', 'api_transport_unavailable'):
            return {'disposition': 'deferred', 'reason': str(error)}
        return {'disposition': 'hold', 'hold_category': 'hard', 'reason': str(error)}


class QueueStore:
    """Dedicated public metadata branch; no default/PR branch update capability.

    Every update is a new child of the observed queue commit, force=false. A
    competing child makes the update non-fast-forward and is not retried blindly.
    """
    def __init__(self, api, repository):
        self.api, self.repository = api, require_repo(repository)
        if self.repository != CENTRAL:
            raise ControllerError('queue_repository_not_authorized')
        self.prefix = '/repos/' + self.repository
        self.publication = None
        self._publication_uncertain = False
        self._reset_loaded()

    def _reset_loaded(self):
        self.head, self.loaded_digest = None, None
        self.loaded_schema = SCHEMA
        self.loaded_continuation_digest = None
        self.loaded_preparation_digest = None
        self._loaded_state, self._loaded_commit = None, None

    def load(self):
        self._reset_loaded()
        metadata = self.api.request('GET', self.prefix)
        if type(metadata) is not dict or metadata.get('private') is not False:
            raise ControllerError('public_queue_required')
        try:
            ref = self.api.request('GET', self.prefix + '/git/ref/heads/' + STATE_BRANCH)
        except TransportError as error:
            if error.status == 404:
                self._publication_uncertain = False
                return empty_state()
            raise
        if (type(ref) is not dict or type(ref.get('object')) is not dict
                or ref['object'].get('type') != 'commit'):
            raise ControllerError('invalid_queue_ref')
        head = require_sha(ref['object'].get('sha'))
        # Contents API omits inline content above 1 MiB. Resolve the immutable
        # commit's sole regular leaf and fetch its Git blob within our unchanged
        # 2-MiB decoded cap; never follow a response URL or a moving branch here.
        commit = self.api.request('GET', self.prefix + '/git/commits/' + head)
        if (type(commit) is not dict or commit.get('sha') != head
                or type(commit.get('tree')) is not dict):
            raise ControllerError('invalid_queue_commit')
        tree_sha = require_sha(commit['tree'].get('sha'))
        tree = self.api.request('GET', self.prefix + '/git/trees/' + tree_sha)
        if (type(tree) is not dict or tree.get('sha') != tree_sha
                or tree.get('truncated') is not False or type(tree.get('tree')) is not list
                or len(tree['tree']) != 1):
            raise ControllerError('invalid_queue_tree')
        entry = tree['tree'][0]
        if (type(entry) is not dict or entry.get('path') != STATE_PATH
                or entry.get('mode') != '100644' or entry.get('type') != 'blob'
                or type(entry.get('size')) is not int or entry['size'] < 0):
            raise ControllerError('invalid_queue_tree')
        size = entry['size']
        if size > MAX_QUEUE_BYTES:
            raise ControllerError('queue_bytes_budget')
        blob_sha = require_sha(entry.get('sha'))
        tree_raw = b'100644 ' + STATE_PATH.encode('ascii') + b'\0' + bytes.fromhex(blob_sha)
        if hashlib.sha1(b'tree ' + str(len(tree_raw)).encode('ascii') + b'\0' + tree_raw,
                        usedforsecurity=False).hexdigest() != tree_sha:
            raise ControllerError('invalid_queue_tree')
        blob = self.api.request('GET', self.prefix + '/git/blobs/' + blob_sha)
        if (type(blob) is not dict or blob.get('sha') != blob_sha
                or type(blob.get('size')) is not int or blob['size'] != size
                or blob.get('encoding') != 'base64' or type(blob.get('content')) is not str):
            raise ControllerError('invalid_queue_content')
        encoded = blob['content'].replace('\n', '')
        if len(encoded) > 4 * ((MAX_QUEUE_BYTES + 2) // 3):
            raise ControllerError('queue_bytes_budget')
        if len(encoded) != 4 * ((size + 2) // 3):
            raise ControllerError('invalid_queue_content')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except ValueError:
            raise ControllerError('invalid_queue_content') from None
        if len(raw) > MAX_QUEUE_BYTES:
            raise ControllerError('queue_bytes_budget')
        if (len(raw) != size or hashlib.sha1(
                b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                usedforsecurity=False).hexdigest() != blob_sha):
            raise ControllerError('invalid_queue_content')
        state = validate_state(decode(raw))
        self.head, self.loaded_digest = head, digest(state)
        self._loaded_state, self._loaded_commit = canonical(state), canonical(commit)
        self.loaded_schema = state['schema_version']
        if 'continuation' in state:
            self.loaded_continuation_digest = digest(state['continuation'])
        if self.loaded_schema == FAIR_PREPARATION_SCHEMA:
            self.loaded_preparation_digest = digest(state['preparation_queue'])
        self._publication_uncertain = False
        return state

    def save(self, state, *, fair_preparation=False):
        validate_state(state)
        # An explicit central caller may introduce the independent scheduling
        # queue. Existing CI continuation is preserved exactly through that
        # migration. Ordinary callers cannot promote/downgrade either schema.
        migration = (fair_preparation is True and state['schema_version'] == FAIR_PREPARATION_SCHEMA
                     and self.loaded_schema in (SCHEMA, CONTINUATION_SCHEMA))
        if ((state['schema_version'] != self.loaded_schema and not migration)
                or (digest(state['continuation']) if 'continuation' in state else None)
                    != self.loaded_continuation_digest
                or (state['schema_version'] == FAIR_PREPARATION_SCHEMA
                    and fair_preparation is not True
                    and digest(state['preparation_queue']) != self.loaded_preparation_digest)):
            raise ControllerError('queue_schema_migration_refused')
        sha = self._publish_state(state, 'Reconcile public merge conflict proposal queue')
        self.loaded_schema = state['schema_version']
        if self.loaded_schema == FAIR_PREPARATION_SCHEMA:
            self.loaded_preparation_digest = digest(state['preparation_queue'])
        return sha

    def publish_continuation(self, observation, *, expected_head, reader_revision, enabled=False):
        """Explicit metadata-only publication, default denied.

        The caller must be trusted central code. Opt-in and the required reader
        floor are preconditions, not evidence of live deployment authority.
        """
        if enabled is not True:
            raise ControllerError('continuation_publication_disabled')
        reader_fields = {'required_reader_revision': CONTINUATION_READER_REVISION}
        if self.loaded_schema == FAIR_PREPARATION_SCHEMA:
            context = continuation_context(reader_schema=FAIR_PREPARATION_SCHEMA)
            reader_fields = {key: context[key] for key in
                             ('required_reader_revision', 'required_reader_schema',
                              'required_reader_source_sha256')}
        if reader_revision != reader_fields['required_reader_revision']:
            raise ControllerError('continuation_reader_floor_unqualified')
        if self.head is None or self._loaded_state is None:
            raise ControllerError('continuation_queue_load_required')
        if require_sha(expected_head) != self.head:
            raise ControllerError('queue_concurrent_update')
        loaded = validate_state(decode(self._loaded_state))
        if digest(loaded) != self.loaded_digest:
            raise ControllerError('continuation_queue_load_required')
        # Lazy import avoids a module cycle and keeps collector validation in
        # the existing collector, rather than introducing another intake path.
        from public_ci_failure_intake import publication_continuation
        proposal = publication_continuation(observation, loaded.get('continuation'))
        candidate = {'schema_version': CONTINUATION_SCHEMA,
                     'items': loaded['items'], 'continuation': proposal}
        if loaded['schema_version'] == FAIR_PREPARATION_SCHEMA:
            candidate.update(schema_version=FAIR_PREPARATION_SCHEMA,
                             preparation_queue=loaded['preparation_queue'])
        validate_state(candidate)
        if any(item['snapshot']['private'] for item in candidate['items'].values()):
            raise ControllerError('private_queue_publication_refused')
        if len(canonical(candidate)) > MAX_QUEUE_BYTES:
            raise ControllerError('queue_bytes_budget')
        metadata = self.api.request('GET', self.prefix)
        if (type(metadata) is not dict or metadata.get('full_name') != CENTRAL
                or type(metadata.get('owner')) is not dict
                or metadata['owner'].get('login') != 'edithatogo'
                or any(metadata.get(key) is not False
                       for key in ('private', 'archived', 'disabled', 'fork'))):
            raise ControllerError('public_queue_required')
        ref = self.api.request('GET', self.prefix + '/git/ref/heads/' + STATE_BRANCH)
        if (type(ref) is not dict or type(ref.get('object')) is not dict
                or ref['object'].get('type') != 'commit'
                or ref['object'].get('sha') != expected_head):
            raise ControllerError('queue_concurrent_update')
        changed = digest(candidate) != self.loaded_digest
        message = ('Publish bounded public CI continuation\n\n'
                   'Required schema-2 reader rollback floor: ' + reader_revision)
        if self.loaded_schema == FAIR_PREPARATION_SCHEMA:
            message = ('Publish bounded public CI continuation\n\n'
                       'Required reader schema: 3\n'
                       'Required reader revision: ' + reader_revision + '\n'
                       'Required reader source SHA-256: ' + reader_fields['required_reader_source_sha256'])
        try:
            sha = self._publish_state(candidate, message, verify_commit=True) if changed else expected_head
            # Ref identity alone does not establish the contents or parent of
            # the receiving object. Reload through the same strict Git reader.
            received = QueueStore(self.api, self.repository)
            state = received.load()
            if received.head != sha or canonical(state) != canonical(candidate):
                raise ControllerError('queue_receiving_content_mismatch')
            commit = decode(received._loaded_commit)
            parents = commit.get('parents')
            # Queue writers produce a single child. A no-op must not turn an
            # unchecked parent string or unexpected merge/root into a receipt.
            if (type(parents) is not list or len(parents) != 1
                    or type(parents[0]) is not dict
                    or type(commit.get('message')) is not str):
                raise ControllerError('queue_receiving_commit_mismatch')
            parent_sha = require_sha(parents[0].get('sha'))
            if changed and (parent_sha != expected_head or commit['message'].rstrip('\n') != message):
                raise ControllerError('queue_receiving_commit_mismatch')
            final = self.api.request('GET', self.prefix + '/git/ref/heads/' + STATE_BRANCH)
            if (type(final) is not dict or type(final.get('object')) is not dict
                    or final['object'].get('type') != 'commit'
                    or final['object'].get('sha') != sha):
                raise ControllerError('queue_receiving_identity_mismatch')
        except (ControllerError, KeyError, TypeError, ValueError, OSError):
            # A lost response or mismatched readback requires a fresh load.
            # Never retry a possibly successful metadata mutation blindly.
            self._reset_loaded()
            raise
        self.head, self.loaded_digest = received.head, received.loaded_digest
        self.loaded_schema = received.loaded_schema
        self.loaded_continuation_digest = received.loaded_continuation_digest
        self.loaded_preparation_digest = received.loaded_preparation_digest
        self._loaded_state, self._loaded_commit = received._loaded_state, received._loaded_commit
        return {'queue_commit': sha, 'expected_queue_head': expected_head,
                'parent_queue_commit': parent_sha,
                'state_sha256': self.loaded_digest, 'continuation_sha256': digest(proposal),
                **reader_fields, 'changed': changed,
                'metadata_persistence_verified': True, 'repair_verified': False,
                'consumer_write_authorized': False, 'rerun_authorized': False,
                'merge_authorized': False}

    def _publish_state(self, state, message, *, verify_commit=False):
        if self._publication_uncertain:
            raise ControllerError('queue_reload_required')
        self.publication = None
        if any(item['snapshot']['private'] for item in state['items'].values()):
            raise ControllerError('private_queue_publication_refused')
        state_digest = digest(state)
        if self.head and state_digest == self.loaded_digest:
            return self.head
        raw = canonical(state)
        if len(raw) > MAX_QUEUE_BYTES:
            raise ControllerError('queue_bytes_budget')
        tree = self.api.request('POST', self.prefix + '/git/trees', {'tree': [
            {'path': STATE_PATH, 'mode': '100644', 'type': 'blob', 'content': raw.decode()}]})
        if verify_commit:
            blob_sha = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw,
                                    usedforsecurity=False).hexdigest()
            tree_raw = b'100644 ' + STATE_PATH.encode() + b'\0' + bytes.fromhex(blob_sha)
            expected_tree = hashlib.sha1(b'tree ' + str(len(tree_raw)).encode() + b'\0' + tree_raw,
                                         usedforsecurity=False).hexdigest()
            if type(tree) is not dict or tree.get('sha') != expected_tree:
                raise ControllerError('queue_publication_identity_mismatch')
        commit = self.api.request('POST', self.prefix + '/git/commits', {
            'message': message,
            'tree': require_sha(tree['sha']), 'parents': [self.head] if self.head else []})
        sha = require_sha(commit['sha'])
        if verify_commit:
            created = self.api.request('GET', self.prefix + '/git/commits/' + sha)
            if (type(created) is not dict or created.get('sha') != sha
                    or type(created.get('tree')) is not dict
                    or created['tree'].get('sha') != expected_tree
                    or type(created.get('parents')) is not list
                    or len(created['parents']) != 1
                    or type(created['parents'][0]) is not dict
                    or created['parents'][0].get('sha') != self.head
                    or type(created.get('message')) is not str
                    or created['message'].rstrip('\n') != message):
                raise ControllerError('queue_publication_identity_mismatch')
        parent = self.head
        if parent:
            # This preflight is diagnostic; no-overwrite comes from the server's
            # fast-forward test on the newly created child, not this read alone.
            ref = self.api.request('GET', self.prefix + '/git/ref/heads/' + STATE_BRANCH)
            if ref['object']['sha'] != parent:
                raise ControllerError('queue_concurrent_update')
        self.publication = {'parent_queue_commit': parent, 'candidate_queue_commit': sha,
                            'candidate_queue_tree': require_sha(tree['sha']),
                            'observed_heads': [], 'status': 'unverified',
                            'scope': 'queue_ref_identity_only'}
        try:
            if parent:
                self.api.request('PATCH', self.prefix + '/git/refs/heads/' + STATE_BRANCH,
                                 {'sha': sha, 'force': False})
            else:
                self.api.request('POST', self.prefix + '/git/refs',
                                 {'ref': 'refs/heads/' + STATE_BRANCH, 'sha': sha})
            for attempt in range(3):
                current = self.api.request('GET', self.prefix + '/git/ref/heads/' + STATE_BRANCH)
                try:
                    if (type(current) is not dict or type(current.get('object')) is not dict
                            or current['object'].get('type') != 'commit'):
                        raise ControllerError('queue_receiving_identity_mismatch')
                    observed = require_sha(current['object']['sha'])
                except (ControllerError, KeyError, TypeError):
                    observed = None
                self.publication['observed_heads'].append(observed)
                if observed == sha:
                    break
                # Only a still-observed old parent permits another bounded read.
                # Never repeat a mutation, adopt a different writer's head or
                # infer success from a later descendant or elapsed time.
                if parent is None or observed != parent or attempt == 2:
                    raise ControllerError('queue_receiving_identity_mismatch')
                time.sleep(attempt + 1)
        except (ControllerError, KeyError, TypeError, ValueError, OSError):
            self._reset_loaded()
            self._publication_uncertain = True
            raise
        self.publication['status'] = 'identity_verified'
        self.head = sha
        self.loaded_digest = state_digest
        self._loaded_state, self._loaded_commit = raw, None
        return sha


def source_identity():
    root = Path(__file__).resolve().parent
    files = ('merge_conflict_controller.py', 'merge_conflict_github.py', 'merge_conflict_tree.py',
             'merge_conflict_candidate.py', 'merge_conflict_repair.py', 'integration_baseline.py')
    return digest({name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files})


def continuation_context(*, reader_schema=CONTINUATION_SCHEMA):
    """Admit only the received central manual workflow, never triggering code."""
    if type(reader_schema) is not int or reader_schema not in (CONTINUATION_SCHEMA, FAIR_PREPARATION_SCHEMA):
        raise ControllerError('continuation_reader_floor_unqualified')
    expected = {'GITHUB_REPOSITORY': CENTRAL, 'GITHUB_REPOSITORY_ID': '1318044577',
                'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_WORKFLOW_REF': CENTRAL
                + '/.github/workflows/estate-merge-conflicts.yml@refs/heads/main'}
    if any(os.environ.get(key) != value for key, value in expected.items()):
        raise ControllerError('continuation_execution_context_refused')
    revision = require_sha(os.environ.get('GITHUB_SHA'))
    run_id = os.environ.get('GITHUB_RUN_ID', '')
    if re.fullmatch(r'[1-9][0-9]{0,18}', run_id) is None:
        raise ControllerError('continuation_execution_context_refused')
    root = Path(__file__).resolve().parents[1]
    environment = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LANG': 'C.UTF-8',
                   'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
                   'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_TERMINAL_PROMPT': '0'}
    def git(*args):
        return subprocess.run(['git', *args], cwd=root, env=environment, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=15, check=False)
    head = git('rev-parse', 'HEAD')
    if head.returncode or head.stdout.decode().strip() != revision:
        raise ControllerError('continuation_source_unbound')
    if git('merge-base', '--is-ancestor', CONTINUATION_READER_REVISION, revision).returncode:
        raise ControllerError('continuation_reader_floor_unqualified')
    paths = ('scripts/merge_conflict_github.py', 'scripts/merge_conflict_controller.py',
             'scripts/public_ci_failure_intake.py', 'scripts/maintenance_ci_recovery.py',
             'scripts/merge_conflict_tree.py', 'scripts/merge_conflict_candidate.py',
             'scripts/merge_conflict_repair.py', 'scripts/integration_baseline.py',
             'scripts/local_reconcile.py', '.github/workflows/estate-merge-conflicts.yml',
             '.github/workflows/conflict-controller-qualification.yml')
    if git('diff', '--quiet', '--no-ext-diff', 'HEAD', '--', *paths).returncode:
        raise ControllerError('continuation_source_unbound')
    context = {'source_revision': revision, 'run_id': int(run_id), 'run_attempt': 1,
               'event': 'workflow_dispatch', 'required_reader_revision': CONTINUATION_READER_REVISION}
    if reader_schema == FAIR_PREPARATION_SCHEMA:
        context.update(required_reader_revision=revision, required_reader_schema=FAIR_PREPARATION_SCHEMA,
                       required_reader_source_sha256=source_identity())
    return context


def _continuation_source_ref(api, revision):
    ref = api.request('GET', '/repos/' + CENTRAL + '/git/ref/heads/main')
    if (type(ref) is not dict or ref.get('ref') != 'refs/heads/main'
            or type(ref.get('object')) is not dict or ref['object'].get('type') != 'commit'
            or ref['object'].get('sha') != revision):
        raise ControllerError('continuation_source_changed')


def verify_continuation_receipt(receipt, api):
    """Read-only fresh-process verification of this job's normalized receipt."""
    schema = receipt.get('required_reader_schema', CONTINUATION_SCHEMA) if type(receipt) is dict else CONTINUATION_SCHEMA
    context = continuation_context(reader_schema=schema)
    if (type(receipt) is not dict or receipt.get('metadata_persistence_verified') is not True
            or any(receipt.get(key) != value for key, value in context.items())):
        raise ControllerError('continuation_receipt_unbound')
    _continuation_source_ref(api, context['source_revision'])
    store = QueueStore(api, CENTRAL)
    state = store.load()
    publication = receipt.get('publication')
    if (type(publication) is not dict or store.head != publication.get('queue_commit')
            or digest(state) != publication.get('state_sha256')
            or digest(state.get('continuation')) != publication.get('continuation_sha256')
            or digest(state['items']) != receipt.get('items_sha256')
            or state['schema_version'] != schema
            or any(publication.get(key) != value for key, value in context.items()
                   if key.startswith('required_reader_'))):
        raise ControllerError('continuation_readback_mismatch')
    commit = decode(store._loaded_commit)
    parents = commit.get('parents')
    if (type(parents) is not list or len(parents) != 1 or type(parents[0]) is not dict
            or parents[0].get('sha') != publication.get('parent_queue_commit')
            or (publication.get('changed') is True
                and parents[0].get('sha') != receipt.get('expected_queue_head'))):
        raise ControllerError('continuation_readback_mismatch')
    final = api.request('GET', '/repos/' + CENTRAL + '/git/ref/heads/' + STATE_BRANCH)
    if (type(final) is not dict or type(final.get('object')) is not dict
            or final['object'].get('type') != 'commit' or final['object'].get('sha') != store.head):
        raise ControllerError('continuation_readback_mismatch')
    return {**context, 'queue_commit': store.head, 'state_sha256': digest(state),
            'continuation_sha256': digest(state['continuation']),
            'items_sha256': digest(state['items']), 'metadata_readback_verified': True,
            'api_requests': api.calls, 'repair_verified': False, 'consumer_write_authorized': False,
            'merge_authorized': False, 'all_checks_green_verified': False}


def _run_continuation(args):
    """One bounded central pilot on the existing queue; no conflict preparation."""
    api, created_output = None, False
    report = {'schema_version': 1, 'scope': 'central_public_ci_continuation',
              'stage': 'validation', 'public_api_requests': 0, 'public_transport_requests': 0,
              'public_actions_reads': 0, 'public_read_failures': 0,
              'first_public_read_failure': None, 'public_read_qualified': False,
              'metadata_persistence_verified': False, 'coverage_complete': False,
              'repair_verified': False, 'consumer_write_authorized': False,
              'rerun_authorized': False, 'merge_authorized': False,
              'all_checks_green_verified': False, 'model_execution': False}
    try:
        if (args.public_owner != 'edithatogo' or args.repository or not args.persist_public_queue
                or args.prepare_limit != 0 or args.isolate_complete_targets
                or args.fair_preparation
                or any(value is not None for value in (args.run_number, args.wakeup, args.focus_pr))):
            raise ControllerError('invalid_continuation_scope')
        expected_head = require_sha(args.expected_queue_head)
        if args.output.exists() or args.output.parent.resolve() != args.output.parent:
            raise ControllerError('unsafe_output')
        args.output.mkdir(mode=0o700)
        created_output = True
        report['stage'] = 'source_context'
        context = continuation_context()
        report.update(context)
        api = API(os.environ.get('GH_TOKEN', ''))
        _continuation_source_ref(api, context['source_revision'])
        report['stage'] = 'queue_load'
        store = QueueStore(api, CENTRAL)
        state = store.load()
        if store.head is None or store.head != expected_head:
            raise ControllerError('queue_concurrent_update')
        if state['schema_version'] == FAIR_PREPARATION_SCHEMA:
            context = continuation_context(reader_schema=FAIR_PREPARATION_SCHEMA)
            report.update(context)
        report.update(expected_queue_head=expected_head, items_sha256=digest(state['items']),
                      records=len(state['items']), input_continuation_sha256=digest(state.get('continuation')))
        report['stage'] = 'collector_import'
        from public_ci_failure_intake import inspect

        def collect(path, **query):
            # Reuse the existing credential/transport without expanding its
            # grant or falling back to anonymous/provider-specific authority.
            prefix = '/repos/' + CENTRAL
            suffix = path.removeprefix(prefix) if path.startswith(prefix) else None
            stage = ('repository_metadata' if suffix == '' else
                     'branch_inventory' if suffix == '/branches' else
                     'pr_inventory' if suffix == '/pulls' else
                     'subject_ref' if suffix and suffix.startswith('/git/ref/heads/') else
                     'run_inventory' if suffix == '/actions/runs' else
                     'job_inventory' if suffix and re.fullmatch(
                         r'/actions/runs/[1-9][0-9]*/attempts/[1-9][0-9]*/jobs', suffix) else None)
            if stage is None:
                raise ControllerError('continuation_collection_scope_refused')
            report['stage'] = stage
            report['public_api_requests'] += 1
            before = api.calls
            try:
                result = api.request('GET', path + ('?' + urllib.parse.urlencode(query) if query else ''))
                if stage in ('run_inventory', 'job_inventory'):
                    key = 'workflow_runs' if stage == 'run_inventory' else 'jobs'
                    batch = result.get(key) if type(result) is dict else None
                    total = result.get('total_count') if type(result) is dict else None
                    if (type(batch) is not list or len(batch) > query.get('per_page', 100)
                            or type(total) is not int or total < len(batch)
                            or any(type(row) is not dict or type(row.get('id')) is not int
                                   or row['id'] <= 0 for row in batch)
                            or len({row['id'] for row in batch}) != len(batch)):
                        raise ValueError('invalid_actions_page')
                    report['public_actions_reads'] += 1
                return result
            except (ControllerError, KeyError, TypeError, ValueError, OSError) as error:
                status = error.status if isinstance(error, TransportError) else None
                # HTTP 403 alone does not distinguish permissions from quota.
                kind = ('provider_refused' if status in (401, 403) else
                        'rate_limited' if status == 429 else
                        'http_unavailable' if status is not None else
                        'transport_unavailable' if isinstance(error, (TransportError, OSError)) else
                        'invalid_response')
                report['public_read_failures'] += 1
                if report['first_public_read_failure'] is None:
                    report['first_public_read_failure'] = {'stage': stage, 'kind': kind, 'http_status': status}
                raise
            finally:
                report['public_transport_requests'] += api.calls - before

        observation = inspect(collect, 'repository-standards', continuation=state.get('continuation'),
                              checkpoint_at=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
        report['intake'] = observation
        report['public_read_qualified'] = (report['public_read_failures'] == 0
                                           and report['public_actions_reads'] > 0)
        if not report['public_read_qualified']:
            raise ControllerError('continuation_public_read_qualification_held')
        if observation.get('continuation_proposal') is None:
            raise ControllerError('continuation_collection_held')
        report['stage'] = 'source_recheck'
        _continuation_source_ref(api, context['source_revision'])
        report['stage'] = 'publication'
        publication = store.publish_continuation(
            observation, expected_head=expected_head, reader_revision=context['required_reader_revision'],
            enabled=True)
        report['publication'] = publication
        # A replay is only attempted after an unambiguous verified publication.
        # It must not create another commit or consume another intake budget.
        report['stage'] = 'idempotent_replay'
        replay = store.publish_continuation(
            observation, expected_head=publication['queue_commit'],
            reader_revision=context['required_reader_revision'], enabled=True)
        if replay['changed'] or replay['queue_commit'] != publication['queue_commit']:
            raise ControllerError('continuation_replay_mismatch')
        report.update(replay=replay, metadata_persistence_verified=True, stage='complete')
    except (ControllerError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
        report['error'] = str(error) if isinstance(error, ControllerError) else 'continuation_unavailable'
    if api is not None:
        report['metadata_api_requests'] = api.calls - report['public_transport_requests']
        report['total_api_requests'] = api.calls
    if created_output:
        with (args.output / 'continuation.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write('\n')
    print(json.dumps({key: report.get(key) for key in
                     ('metadata_persistence_verified', 'expected_queue_head', 'publication',
                      'public_api_requests', 'public_transport_requests', 'metadata_api_requests',
                      'total_api_requests', 'public_actions_reads', 'public_read_qualified',
                      'first_public_read_failure', 'stage', 'error', 'repair_verified')}))
    return 0 if report['metadata_persistence_verified'] else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument('--repository')
    scope.add_argument('--public-owner')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--persist-public-queue', action='store_true')
    parser.add_argument('--fair-preparation', action='store_true',
                        help='explicit public queue schema-3 scheduling; central persistent scope only')
    parser.add_argument('--publish-central-ci-continuation', action='store_true',
                        help='explicit central-only hosted metadata qualification; no consumer writes')
    parser.add_argument('--expected-queue-head')
    parser.add_argument('--isolate-complete-targets', action='store_true',
                        help='read-only scoped recheck plan; requires public owner and zero preparation')
    parser.add_argument('--prepare-limit', type=int, default=MAX_PREPARE)
    parser.add_argument('--run-number', type=int)
    parser.add_argument('--wakeup', choices=('pull_request_target', 'push', 'workflow_run',
                                           'workflow_dispatch', 'schedule'))
    parser.add_argument('--focus-pr', type=lambda value: int(value) if value else None)
    args = parser.parse_args(argv)
    previous_umask = os.umask(0o077)
    try:
        if args.publish_central_ci_continuation:
            return _run_continuation(args)
        return _run(args)
    finally:
        os.umask(previous_umask)


def _result_next_action(outcome):
    """Describe the next held stage without authorizing it."""
    status = outcome['status']
    if status == 'deferred':
        return ('refresh_metadata' if outcome.get('reason') in
                ('mergeability_unknown', 'provider_state_inconsistent', 'freshness_unverified')
                else 'retry_reconciliation')
    return {'clear': 'none', 'held': 'hold',
            'candidate_ready': 'independent_verification',
            'agent_required': 'agent_admission'}.get(status, 'hold')


def _agent_handoffs():
    """A metadata envelope, never an executor reservation or admission receipt."""
    return {'schema_version': 1, 'status': 'pending_admission',
            'queue_persistence_observed': False, 'queue_commit': None, 'state_sha256': None,
            'execution_claimed': False, 'inference_authorized': False,
            'write_authorized': False, 'merge_authorized': False, 'items': []}


def _agent_handoff(snapshot, outcome, state, policy_digest):
    """Bind a final eligible semantic request to its matching current queue item.

    Schema 1 retains the completed status, not the entire assembler receipt.
    The future admitted receiver must reacquire exact inputs and verify that
    evidence independently before obtaining a durable execution claim.
    """
    if (outcome['status'] != 'agent_required'
            or outcome.get('reason') != 'qualified_agent_required'
            or disposition(snapshot)[0] != 'prepare'):
        return None
    key = operation_key(snapshot, policy_digest)
    item = state['items'].get(key)
    if (outcome.get('key') != key or item is None
            or item['status'] != 'agent_required' or item['reason'] != 'qualified_agent_required'
            or item['policy_sha256'] != policy_digest
            or operation_key(item['snapshot'], policy_digest) != key):
        return None
    return {'operation_key': key, 'policy_sha256': policy_digest, 'snapshot': dict(snapshot),
            'status': 'pending_admission', 'reason': 'qualified_agent_required',
            'next_action': 'agent_admission', 'evidence_reacquisition_required': True,
            'admission_holds': ['conflict_consumer_unqualified', 'model_admission_required',
                                'isolated_runtime_required', 'durable_execution_claim_required'],
            'execution_claimed': False, 'inference_authorized': False,
            'write_authorized': False, 'merge_authorized': False}


def _service_clock():
    """Best-effort local clocks; their availability cannot select or stop work."""
    stamp, nanoseconds = None, None
    try:
        stamp = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
    except Exception:
        pass
    try:
        value = time.monotonic_ns()
        if type(value) is int:
            nanoseconds = value
    except Exception:
        pass
    return stamp, nanoseconds


def _measure_service_call(record, callback):
    """Retain this callback's window without altering its value or exception.

    UTC bounds describe the local observation window, not provider event time
    or continuous backlog age. Monotonic values never cross a run boundary.
    """
    started, before = _service_clock()
    record.update(started_at=started, callback_status='raised')
    try:
        value = callback()
        record['callback_status'] = 'returned'
        return value
    finally:
        finished, after = _service_clock()
        status, elapsed = 'clock_unavailable', None
        if started is not None and finished is not None and before is not None and after is not None:
            if finished < started or after < before:
                status = 'clock_regressed'
            else:
                status, elapsed = 'measured', after - before
        record.update(finished_at=finished, elapsed_ns=elapsed, timing_status=status)


def _service_record(measurements, kind, snapshot, policy_digest):
    # These arrays are report-only. Reaching their bound must not skip a call,
    # consume a ticket, or change the durable queue's schema or exact bytes.
    record = {'operation_key': _service_key(snapshot, policy_digest)}
    limit = MAX_PREPARE if kind == 'preparations' else MAX_REQUESTS
    if kind == 'observations':
        record['observed_key'] = None
    if len(measurements[kind]) < limit:
        measurements[kind].append(record)
    else:
        measurements['dropped_' + kind] += 1
    return record


def _service_key(snapshot, policy_digest):
    try:
        return operation_key(snapshot, policy_digest)
    except Exception:
        # A malformed callback result still follows the controller's original
        # validation/error path. Telemetry must not replace that outcome.
        return None


def _run(args):
    created_output = False
    api = None
    report = {'schema_version': 1, 'scope': 'repository' if args.repository else 'public_owner',
              'coverage_complete': False, 'enumeration_complete': False,
              'detection_complete': False, 'detections': [],
              'detection_counts': {name: 0 for name in
                                   ('conflict', 'clear', 'unknown', 'current_base_check_required')},
              'preparations': 0,
              'queue_status': 'pending_detection' if args.persist_public_queue else 'not_requested',
              'agent_handoffs': _agent_handoffs(),
              'private_estate_coverage': False, 'unavailable_targets': [],
              'unavailable_target_count': None, 'isolated_targets': [],
              'isolated_execution_authorized': False,
              'write_authorized': False, 'merge_authorized': False, 'model_execution': False,
              'results': [], 'rollout': [], 'queue_commit': None,
              'service_measurements': {'schema_version': 1, 'discovery': None,
                  'observations': [], 'preparations': [],
                  'dropped_observations': 0, 'dropped_preparations': 0}}
    measurements = report['service_measurements']
    try:
        if args.expected_queue_head is not None:
            raise ControllerError('invalid_continuation_scope')
        if not 0 <= args.prepare_limit <= MAX_PREPARE or (args.persist_public_queue and args.repository):
            raise ControllerError('invalid_scope_or_budget')
        if args.fair_preparation and (not args.public_owner or not args.persist_public_queue
                                      or args.isolate_complete_targets):
            raise ControllerError('invalid_fair_preparation_scope')
        if (args.isolate_complete_targets
                and (not args.public_owner or args.persist_public_queue or args.prepare_limit != 0)):
            raise ControllerError('invalid_isolation_scope')
        if args.output.exists() or args.output.parent.resolve() != args.output.parent:
            raise ControllerError('unsafe_output')
        args.output.mkdir(mode=0o700)
        created_output = True
        if (any(value is not None and not 1 <= value < 2**63
                for value in (args.run_number, args.focus_pr))
                or (args.public_owner and any(value is not None
                    for value in (args.run_number, args.wakeup, args.focus_pr)))):
            raise ControllerError('invalid_scheduling_context')
        api = API(os.environ.get('GH_TOKEN', ''))
        policy_digest = source_identity()
        report['policy_sha256'] = policy_digest
        measurements['discovery'] = {}
        repositories = _measure_service_call(measurements['discovery'], lambda: discover(
            api, repository=args.repository, owner=args.public_owner, account_unavailable=True))
        if args.public_owner and any(repo['isPrivate'] is not False for repo in repositories):
            raise ControllerError('private_public_report_refused')
        unavailable = [row for repo in repositories for row in repo.get('unavailable_targets', [])]
        unavailable.sort(key=lambda row: (row['repository_id'], row['number']))
        snapshots = sum(len(repo['observations']) for repo in repositories)
        report.update(enumeration_complete=True, repositories_observed=len(repositories),
                      archived_repositories_observed=sum(repo['isArchived'] for repo in repositories),
                      open_prs_observed=snapshots + len(unavailable),
                      repair_snapshots_observed=snapshots,
                      unavailable_targets=unavailable,
                      unavailable_target_count=len(unavailable))
        # Detection is independent of both repair eligibility and the durable
        # ledger. A later queue failure cannot erase the completed observation.
        report['detections'] = [detection(snapshot, policy_digest) for repo in repositories
                                for snapshot in repo['observations']]
        for row in report['detections']:
            report['detection_counts'][row['classification']] += 1
        report['detection_complete'] = not unavailable
        if args.isolate_complete_targets:
            targets, attempted = isolated_repository_plan(
                api, repositories, owner=args.public_owner, policy_digest=policy_digest)
            report.update(isolated_targets=targets, isolation_rechecks_attempted=attempted,
                          preparations=0, policy_sha256=policy_digest)
        # A fully enumerated, corroborated held PR is not a full repair
        # snapshot. Preserve the original preparation/publication gate, and
        # leave the entire prior queue (including uncharged history) intact.
        if unavailable:
            raise ControllerError('repair_snapshot_coverage_incomplete')
        report['coverage_complete'] = True
        if args.isolate_complete_targets:
            if any(row['reason'] in ('repository_recheck_unavailable', 'repository_recheck_changed')
                   for row in report['isolated_targets']):
                raise ControllerError('isolated_recheck_incomplete')
        else:
            store = None
            if args.persist_public_queue:
                report['queue_status'] = 'loading'
                store = QueueStore(api, CENTRAL)
                state = store.load()
                report['queue_status'] = 'loaded'
            else:
                state = empty_state()
                report['queue_status'] = 'ephemeral'
            if store:
                # Regenerate only obsolete, unattempted observations. Charged attempts
                # and results survive head/policy rollbacks and PR reopenings. Full
                # prior queues also remain immutable parents; existing hard limits stay.
                active = {operation_key(snapshot, policy_digest) for repo in repositories
                          if not repo['isArchived'] for snapshot in repo['observations']}
                previous_count = len(state['items'])
                state['items'] = {key: item for key, item in state['items'].items()
                                  if key in active or item['attempts'] or item['fingerprints']
                                  or 'prepared_result' in item}
                report['queue_pruned_items'] = previous_count - len(state['items'])
            if args.fair_preparation:
                preparation_queue, repositories = fair_preparation_plan(repositories, state, policy_digest)
                slots = min(args.prepare_limit, len(preparation_queue['repositories']))
                # Reserve both service tickets before reconciliation charges any
                # attempts. A scheduling-budget refusal is not a preparer call.
                if preparation_queue['next_ticket'] > MAX_SERVICE_TICKET - 2 * slots:
                    raise ControllerError('preparation_ticket_budget')
                state.update(schema_version=FAIR_PREPARATION_SCHEMA,
                             preparation_queue=preparation_queue)
                report['selection'] = {'mode': 'durable_fifo_preparation',
                    'repositories_waiting': len(preparation_queue['repositories']),
                    'subjects_waiting': sum(len(row['subjects']) for row in preparation_queue['repositories']),
                    'durable_attempt_ledger': True, 'cursor_persistence_observed': False}
            remaining = args.prepare_limit
            # Central sweeps use at most one preparation per repository, even when
            # that leaves capacity unused. Repository callers retain their rotation.
            prepared_repositories = set()
            handoff_keys = set()
            def refresh(current):
                # Retain room for the queue's bounded write/readback transaction.
                if api.calls >= MAX_REQUESTS - 8:
                    raise ControllerError('sweep_refresh_budget')
                record = _service_record(measurements, 'observations', current, policy_digest)
                fresh = _measure_service_call(record, lambda: observe(api, current))
                record['observed_key'] = _service_key(fresh, policy_digest)
                return fresh
            for repo in repositories:
                if args.public_owner and repo['isPrivate']:
                    raise ControllerError('private_public_report_refused')
                if repo['isArchived']:
                    continue
                priority = rollout_priority(repo)[0]
                report['rollout'].append({'repository': repo['nameWithOwner'],
                                          'repository_id': repo['databaseId'], 'priority': priority})
                if args.repository:
                    observations, report['selection'] = repository_order(
                        repo['observations'], run_number=args.run_number, wakeup=args.wakeup,
                        focus_pr=args.focus_pr, limit=args.prepare_limit)
                else:
                    observations = (repo['observations'] if args.fair_preparation else
                                    sorted(repo['observations'], key=lambda row: (
                                        row['mergeable'] != 'CONFLICTING', row['number'])))
                for snapshot in observations:
                    def candidate(current):
                        nonlocal remaining
                        if remaining == 0 or (args.public_owner and
                                              current['repository_id'] in prepared_repositories):
                            # Either capacity limit leaves unprocessed work deferred
                            # without consuming an attempt or recording a hard hold.
                            raise ControllerError('sweep_preparation_budget')
                        if args.fair_preparation:
                            record_preparation_service(state['preparation_queue'], current)
                        remaining -= 1
                        report['preparations'] += 1
                        prepared_repositories.add(current['repository_id'])
                        record = _service_record(measurements, 'preparations', current, policy_digest)
                        return _measure_service_call(record, lambda: prepare(api, current, args.output))
                    try:
                        outcome = reconcile(snapshot, observe=refresh,
                                            prepare=candidate, state=state, policy_digest=policy_digest)
                    except ControllerError as error:
                        outcome = {'status': 'deferred', 'reason': str(error)}
                    final = outcome.pop('snapshot', snapshot)
                    report['results'].append({'repository': final['repository'], 'number': final['number'],
                                              'head_sha': final['head_sha'], 'base_sha': final['base_sha'],
                                              'pr_base_sha': final['pr_base_sha'],
                                              'initial_head_sha': snapshot['head_sha'],
                                              'initial_base_sha': snapshot['base_sha'], **outcome,
                                              'next_action': _result_next_action(outcome)})
                    handoff = _agent_handoff(final, outcome, state, policy_digest)
                    if handoff is not None and handoff['operation_key'] not in handoff_keys:
                        report['agent_handoffs']['items'].append(handoff)
                        handoff_keys.add(handoff['operation_key'])
            if store:
                report['queue_status'] = 'saving'
                try:
                    report['queue_commit'] = require_sha(store.save(state, fair_preparation=True)
                        if args.fair_preparation else store.save(state))
                finally:
                    if getattr(store, 'publication', None) is not None:
                        report['queue_publication'] = store.publication
                report['queue_status'] = 'persisted'
                if args.fair_preparation:
                    report['selection']['cursor_persistence_observed'] = True
                # A successful save observes metadata persistence. It does not
                # authenticate residual evidence or reserve any executor call.
                report['agent_handoffs'].update(queue_persistence_observed=True,
                    queue_commit=report['queue_commit'], state_sha256=digest(state))
        report['api_requests'] = api.calls
    except (ControllerError, KeyError, TypeError, OSError) as error:
        report['coverage_complete'] = False
        report['queue_status'] = {'pending_detection': 'blocked', 'loading': 'load_failed',
                                  'saving': 'save_failed', 'loaded': 'reconciliation_failed'}.get(
                                      report['queue_status'], report['queue_status'])
        report['error'] = str(error) if isinstance(error, ControllerError) else 'controller_unavailable'
        if isinstance(error, TransportError):
            report['http_status'] = error.status
        if api is not None:
            report['api_requests'] = api.calls
    if api is not None and hasattr(api, 'discovery_progress'):
        report['discovery_progress'] = api.discovery_progress
    if created_output:
        for name, value in (('summary.json', report), ('agent-handoffs.json', report['agent_handoffs'])):
            target = args.output / name
            with target.open('x', encoding='utf-8') as stream:
                json.dump(value, stream, sort_keys=True, indent=2)
                stream.write('\n')
            target.chmod(0o600)
    # Source-free summary only. Detailed results remain at the caller's visibility.
    counts = {}
    for item in report['results']:
        counts[item['status']] = counts.get(item['status'], 0) + 1
    print(json.dumps({'coverage_complete': report['coverage_complete'],
                      'enumeration_complete': report['enumeration_complete'],
                      'detection_complete': report['detection_complete'],
                      'detection_counts': report['detection_counts'],
                      'queue_status': report['queue_status'],
                      'agent_handoff_count': len(report['agent_handoffs']['items']),
                      'unavailable_target_count': report['unavailable_target_count'],
                      'counts': counts,
                      'error': report.get('error'), 'http_status': report.get('http_status'),
                      'api_requests': report.get('api_requests'), 'queue_commit': report['queue_commit']}))
    return 0 if report['coverage_complete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
