"""Synthetic stack lifecycle inspection for the existing PR planning lane.

Reuse bounded native Git and the integration inventory limits. No provider
acquisition, branch mutation, cleanup, retargeting, model or execution
authority is implemented. The caller supplies a trusted disposable bare
store and decoded fixture observations; equality is not authentication.
"""

import re

from merge_conflict_candidate import CandidateError, _Git, _store
from merge_conflict_controller import (ControllerError, canonical, digest, operation_key,
                                       require_repo, require_sha)
from pr_integration_plan import MAX_INPUT_BYTES, MAX_PRS

ROW_FIELDS = frozenset(('number', 'head_repository_id', 'head_ref', 'head_sha',
                        'base_ref', 'base_sha', 'base_ref_sha', 'draft', 'held',
                        'checks_passed'))
SNAPSHOT_FIELDS = frozenset(('repository_id', 'default_branch', 'default_sha',
                             'inventory_complete', 'parent', 'open_prs', 'receipt'))
RECEIPT_FIELDS = frozenset(('tested_base_sha', 'tested_head_sha', 'receiving_commit_sha',
                            'tested_tree_sha', 'verified_fixture'))


class StackHold(ValueError):
    """Fixed diagnostic; do not expose provider values or native error output."""


def _require(condition, reason):
    if not condition:
        raise StackHold(reason)


def _positive(value):
    return type(value) is int and 0 < value < 2**63


def _branch(value):
    _require(type(value) is str and 1 <= len(value) <= 255
             and re.fullmatch(r'[A-Za-z0-9_./-]+', value) is not None
             and not value.startswith(('-', 'refs/'))
             and '..' not in value and not value.endswith('.')
             and not any(not part or part.startswith('.') or part.endswith('.lock')
                         for part in value.split('/')), 'invalid_branch_identity')
    return value


def _row(value, *, parent=False):
    expected = ROW_FIELDS | {'state'} if parent else ROW_FIELDS
    _require(type(value) is dict and set(value) == expected
             and _positive(value['number']) and _positive(value['head_repository_id'])
             and all(type(value[key]) is bool for key in ('draft', 'held', 'checks_passed')),
             'invalid_pr_identity')
    _branch(value['head_ref'])
    _branch(value['base_ref'])
    for key in ('head_sha', 'base_sha'):
        require_sha(value[key])
    if value['base_ref_sha'] is not None:
        require_sha(value['base_ref_sha'])
    if parent:
        _require(value['state'] in ('open', 'merged'), 'invalid_parent_state')


def _references(git):
    raw = git.required('for-each-ref', '--format=%(refname) %(objectname)')
    heads = {}
    for line in raw.splitlines():
        name, separator, sha = line.partition(b' ')
        _require(separator == b' ', 'invalid_native_refs')
        oid = require_sha(sha.decode('ascii'))
        if name.startswith(b'refs/heads/'):
            branch = name[len(b'refs/heads/'):].decode('utf-8')
            _require(branch not in heads, 'invalid_native_refs')
            heads[branch] = oid
    return raw, heads


def _dependents(parent, rows, repository_id):
    """Use exact repository and branch identity, not titles or PR ordering."""
    all_rows = {row['number']: row for row in rows}
    _require(len(all_rows) == len(rows), 'duplicate_pr')
    number = parent['number']
    if parent['state'] == 'open':
        _require(all_rows.get(number) == {key: parent[key] for key in ROW_FIELDS},
                 'open_parent_not_bound')
    else:
        _require(number not in all_rows, 'merged_parent_still_open')
        all_rows[number] = parent
    children = _dependency_graph(all_rows, repository_id)
    direct, downstream = _descendants(children, number)
    return all_rows, direct, downstream


def _dependency_graph(all_rows, repository_id):
    producers = {}
    for row in all_rows.values():
        if row['head_repository_id'] != repository_id:
            continue
        branch = row['head_ref']
        _require(branch not in producers, 'ambiguous_or_reused_head_branch')
        producers[branch] = row['number']
    children = {key: [] for key in all_rows}
    indegree = dict.fromkeys(all_rows, 0)
    for row in all_rows.values():
        producer = producers.get(row['base_ref'])
        if producer is not None:
            children[producer].append(row['number'])
            indegree[row['number']] += 1
    ready = [key for key, count in indegree.items() if count == 0]
    visited = 0
    while ready:
        key = ready.pop()
        visited += 1
        for child in children[key]:
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
    _require(visited == len(all_rows), 'stack_cycle')
    return children


def _descendants(children, number):
    direct = sorted(children[number])
    downstream = set(direct)
    pending = list(direct)
    while pending:
        for child in children[pending.pop()]:
            if child not in downstream:
                downstream.add(child)
                pending.append(child)
    return direct, sorted(downstream)


def _native_receiving(git, snapshot, parent):
    receipt = snapshot['receipt']
    _require(type(receipt) is dict and set(receipt) == RECEIPT_FIELDS
             and receipt['verified_fixture'] is True, 'receiving_evidence_missing')
    for key in RECEIPT_FIELDS - {'verified_fixture'}:
        require_sha(receipt[key])
    _require(receipt['tested_base_sha'] == parent['base_sha']
             and receipt['tested_head_sha'] == parent['head_sha'],
             'receiving_identity_mismatch')
    receiver = receipt['receiving_commit_sha']
    # Initially qualify only a native two-parent merge. Squash/rebase
    # equivalence requires a distinct independently qualified proof.
    parents = git.required('rev-list', '--parents', '-n', '1', receiver).decode('ascii').split()
    _require(parents == [receiver, parent['base_sha'], parent['head_sha']],
             'receiving_parents_mismatch')
    tree = git.required('rev-parse', receiver + '^{tree}').decode('ascii').strip()
    _require(tree == receipt['tested_tree_sha'], 'receiving_tree_mismatch')
    code, _ = git.call('merge-base', '--is-ancestor', receiver, snapshot['default_sha'])
    _require(code == 0, 'receiving_not_in_current_default')
    return receiver


def _same_merge_base(git, first, second, expected):
    code, raw = git.call('merge-base', '--all', first, second)
    return code == 0 and raw.decode('ascii').split() == [expected]


def plan_stack_lifecycle(*, repo, snapshot, fresh, policy_digest, scope):
    """Inspect an explicitly observed stack and its exact native receiving merge.

    Every open dependency blocks retirement, including draft/fork/held PRs.
    Only an eligible direct child with unchanged source and identical unique
    old/new comparison base may be proposed for retarget inspection. A new
    merge preview, current-base checks and independent acceptance are still
    required. No branch is changed and no action is approved.
    """
    report = {'schema_version': 1, 'scope': 'synthetic', 'retirement': 'hold',
              'reason': 'invalid_fixture', 'direct_dependents': [], 'descendants': [],
              'retargets': [], 'receiving_verified_fixture': False,
              'evidence_authenticated': False, 'remote_freshness_verified': False,
              'write_authorized': False, 'merge_authorized': False,
              'retarget_authorized': False, 'delete_authorized': False,
              'inference_authorized': False}
    try:
        _require(scope == 'synthetic' and type(snapshot) is dict
                 and set(snapshot) == SNAPSHOT_FIELDS and type(fresh) is dict
                 and snapshot['inventory_complete'] is True
                 and _positive(snapshot['repository_id'])
                 and type(policy_digest) is str
                 and re.fullmatch(r'[0-9a-f]{64}', policy_digest) is not None
                 and type(snapshot['open_prs']) is list
                 and len(snapshot['open_prs']) <= MAX_PRS, 'invalid_inventory')
        frozen = canonical(snapshot)
        _require(len(frozen) <= MAX_INPUT_BYTES and canonical(fresh) == frozen,
                 'inventory_changed_or_oversized')
        parent, rows = snapshot['parent'], snapshot['open_prs']
        identity = snapshot['repository_id']
        default = _branch(snapshot['default_branch'])
        current = require_sha(snapshot['default_sha'])
        _row(parent, parent=True)
        _require(parent['head_repository_id'] == identity
                 and parent['base_ref'] == default and parent['head_ref'] != default
                 and parent['base_ref_sha'] == current, 'unsupported_parent_scope')
        for row in rows:
            _row(row)
        all_rows, direct, descendants = _dependents(parent, rows, identity)
        git = _Git(_store(repo))
        before, refs = _references(git)
        _require(refs.get(default) == current, 'default_ref_changed')
        parent_tip = refs.get(parent['head_ref'])
        _require(parent_tip in (None, parent['head_sha']), 'parent_ref_changed')
        if parent['state'] == 'open':
            _require(parent_tip == parent['head_sha'] and parent['base_sha'] == current
                     and snapshot['receipt'] is None, 'open_parent_ref_changed')
        for row in rows:
            _require(refs.get(row['base_ref']) == row['base_ref_sha']
                     and (row['base_ref_sha'] is not None
                          or (row['base_ref'] == parent['head_ref']
                              and parent['state'] == 'merged')),
                     'pr_base_ref_changed_or_unavailable')
            if row['head_repository_id'] == identity:
                _require(refs.get(row['head_ref']) == row['head_sha'], 'pr_head_ref_changed')
        result = dict(report, direct_dependents=direct, descendants=descendants,
                      reason='dependent_prs_present' if descendants else 'parent_not_received')
        received = parent['state'] == 'merged'
        if received:
            _native_receiving(git, snapshot, parent)
            result['receiving_verified_fixture'] = True
            if not descendants:
                result.update(retirement='inspect_retirement' if parent_tip is not None
                              else 'already_absent', reason='no_dependents_observed')
        for number in descendants:
            child = all_rows[number]
            item = {'number': number, 'status': 'held', 'reason': 'parent_not_received',
                    'head_sha': child['head_sha'], 'old_live_base_sha': child['base_ref_sha'],
                    'proposed_base_sha': None, 'merge_base_sha': None}
            if received:
                if number not in direct:
                    item['reason'] = 'upstream_child_not_received'
                elif (child['draft'] or child['held'] or not child['checks_passed']
                      or child['head_repository_id'] != identity):
                    item['reason'] = 'child_ineligible'
                elif (child['base_sha'] != parent['head_sha']
                      or child['head_sha'] == parent['head_sha']
                      or not _same_merge_base(git, child['head_sha'], parent['head_sha'],
                                              parent['head_sha'])
                      or not _same_merge_base(git, child['head_sha'], current,
                                              parent['head_sha'])):
                    item['reason'] = 'comparison_base_not_preserved'
                else:
                    item.update(status='inspect_retarget', reason='same_comparison_base_fixture',
                                proposed_base_sha=current, merge_base_sha=parent['head_sha'],
                                operation_key=operation_key(
                                    {'repository_id': identity, 'head_repository_id': identity,
                                     'number': number, 'head_sha': child['head_sha'],
                                     'base_sha': current, 'base_ref': default}, policy_digest),
                                requires_fresh_merge_preview=True,
                                requires_independent_verification=True)
            result['retargets'].append(item)
        after, _ = _references(git)
        _require(after == before, 'native_refs_changed')
        return result
    except StackHold as error:
        return dict(report, reason=str(error))
    except (CandidateError, ControllerError, OSError, KeyError, TypeError, ValueError,
            AttributeError, OverflowError, RecursionError):
        return report

def _retention_inventory(get, root, repository, repository_id, default_branch):
    """Project only identity and dependency fields from a bounded REST census."""
    metadata = get(root)
    _require(type(metadata) is dict and _positive(metadata.get('id'))
             and metadata['id'] == repository_id
             and type(metadata.get('full_name')) is str
             and metadata['full_name'].casefold() == repository.casefold()
             and metadata.get('private') is False
             and metadata.get('archived') is False
             and metadata.get('disabled') is False
             and metadata.get('default_branch') == default_branch
             and type(metadata.get('delete_branch_on_merge')) is bool,
             'repository_context_changed')
    query = root + '/pulls?state=open&sort=created&direction=asc&per_page=100&page='
    page = get(query + '1')
    tail = get(query + '2')
    _require(type(page) is list and len(page) <= MAX_PRS
             and type(tail) is list and not tail
             and len(canonical(page)) <= MAX_INPUT_BYTES,
             'inventory_incomplete_or_oversized')
    rows = {}
    for item in page:
        _require(type(item) is dict and _positive(item.get('number'))
                 and item['number'] not in rows
                 and item.get('state') == 'open'
                 and type(item.get('draft')) is bool, 'invalid_pr_identity')
        base, head = item['base'], item['head']
        _require(type(base) is dict and type(head) is dict
                 and type(base.get('repo')) is dict and type(head.get('repo')) is dict
                 and _positive(base['repo'].get('id'))
                 and base['repo']['id'] == repository_id
                 and _positive(head['repo'].get('id')), 'invalid_pr_repository')
        number = item['number']
        rows[number] = {'number': number, 'draft': item['draft'],
                        'head_repository_id': head['repo']['id'],
                        'head_ref': _branch(head['ref']),
                        'head_sha': require_sha(head['sha']),
                        'base_ref': _branch(base['ref']),
                        'base_sha': require_sha(base['sha'])}
    return {'repository_id': repository_id, 'default_branch': default_branch,
            'automatic_deletion_enabled': metadata['delete_branch_on_merge'],
            'rows': [rows[number] for number in sorted(rows)]}


def observe_stack_retention(*, get, repository, repository_id, default_branch, scope):
    """Bounded read-only preflight for stack retention, separate from pinned producer.

    Two identical public repository/open-PR REST projections with empty
    continuation sentinel pages can expose dependency risks. The caller's GET
    transport must be independently bounded. Accept synthetic fixtures, or
    the explicitly scoped public read-only qualification of Repository
    Standards itself. Repeated reads are not atomic and cannot authenticate
    provider evidence, prove branch absence or grant permission.
    """
    report = {'schema_version': 1, 'scope': 'synthetic', 'disposition': 'hold',
              'reason': 'invalid_fixture', 'open_prs': None,
              'automatic_deletion_enabled': None, 'retention_holds': [],
              'inventory_sha256': None, 'evidence_authenticated': False,
              'remote_freshness_verified': False, 'delete_authorized': False,
              'retarget_authorized': False, 'write_authorized': False,
              'merge_authorized': False, 'inference_authorized': False}
    try:
        _require(scope in ('synthetic', 'public_read_only_qualification')
                 and callable(get) and _positive(repository_id), 'invalid_context')
        repository = require_repo(repository)
        _require('..' not in repository, 'invalid_repository')
        default_branch = _branch(default_branch)
        if scope == 'public_read_only_qualification':
            _require(repository == 'edithatogo/repository-standards'
                     and repository_id == 1318044577 and default_branch == 'main',
                     'invalid_public_qualification_scope')
            report['scope'] = scope
        root = '/repos/' + repository
        first = _retention_inventory(get, root, repository, repository_id, default_branch)
        fresh = _retention_inventory(get, root, repository, repository_id, default_branch)
        _require(canonical(first) == canonical(fresh), 'inventory_changed')
        rows = {row['number']: row for row in first['rows']}
        graph = _dependency_graph(rows, repository_id)
        holds = []
        for number in sorted(rows):
            if rows[number]['head_repository_id'] != repository_id:
                continue
            direct, descendants = _descendants(graph, number)
            if descendants:
                holds.append({'parent_number': number, 'direct_dependents': direct,
                              'descendants': descendants,
                              'reason': 'dependent_prs_present'})
        return dict(report, disposition=('observed_fixture' if scope == 'synthetic'
                                         else 'observed_public'), reason='bounded_readback_only',
                    open_prs=len(rows), automatic_deletion_enabled=first['automatic_deletion_enabled'],
                    retention_holds=holds, inventory_sha256=digest(first))
    except StackHold as error:
        return dict(report, reason=str(error))
    except (ControllerError, OSError, KeyError, TypeError, ValueError,
            AttributeError, OverflowError, RecursionError):
        return report
