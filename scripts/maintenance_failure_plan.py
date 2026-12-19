"""Bounded synthetic failure graph for F03 planning, not a scheduler or repair agent.

All observations, current identities, dependencies and fingerprints are caller
supplied fixture metadata. Matching fingerprints propose a shared failure
cluster; they do not prove causation, authenticated evidence or repair safety.
"""

from collections import defaultdict, deque
import re

from merge_conflict_controller import ControllerError, digest, operation_key, require_sha

MAX_ROWS = 256
MAX_DEPENDENCIES = 16
IDENTITY_FIELDS = frozenset(('repository_id', 'head_repository_id', 'number',
                             'head_sha', 'base_sha', 'base_ref', 'event', 'check_sha256'))
CAUSE_FIELDS = frozenset(('producer_sha256', 'failure_sha256', 'environment_sha256'))
ROW_FIELDS = frozenset(('identity', 'current', 'outcome', 'eligibility', 'cause', 'depends_on'))


class PlanError(ValueError):
    """Fixed diagnostic without source, logs or credentials."""


def _hash(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _positive(value):
    return type(value) is int and 0 < value < 2**63


def _identity(value):
    if type(value) is not dict or set(value) != IDENTITY_FIELDS:
        raise PlanError('invalid_identity')
    if not all(_positive(value[k]) for k in ('repository_id', 'head_repository_id')):
        raise PlanError('invalid_identity')
    number, event, ref = value['number'], value['event'], value['base_ref']
    if (type(ref) is not str or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}', ref) is None
            or '..' in ref or '//' in ref or ref.endswith(('/', '.'))
            or not _hash(value['check_sha256'])):
        raise PlanError('invalid_identity')
    try:
        require_sha(value['head_sha'])
        require_sha(value['base_sha'])
    except ControllerError:
        raise PlanError('invalid_revision') from None
    if number is None:
        if (event not in ('push', 'schedule', 'workflow_dispatch')
                or value['head_sha'] != value['base_sha']
                or value['head_repository_id'] != value['repository_id']):
            raise PlanError('invalid_default_branch_identity')
    elif not _positive(number) or event != 'pull_request':
        raise PlanError('invalid_pr_identity')
    return value


def failure_key(identity, policy_digest):
    """Bind check and event to the existing F03 exact operation identity."""
    value = _identity(identity)
    if not _hash(policy_digest):
        raise PlanError('invalid_policy_identity')
    return digest({'kind': 'default_branch' if value['number'] is None else 'pr',
                   'operation_key': operation_key(value, policy_digest),
                   'event': value['event'], 'check_sha256': value['check_sha256']})


def _subject(identity):
    return (identity['repository_id'], identity['number'],
            identity['base_ref'] if identity['number'] is None else None)


def _target(identity):
    return tuple(identity[key] for key in ('repository_id', 'number', 'head_repository_id',
                                            'head_sha', 'base_sha', 'base_ref'))


def _row(value, policy_digest):
    if type(value) is not dict or set(value) != ROW_FIELDS:
        raise PlanError('invalid_row')
    key = failure_key(value['identity'], policy_digest)
    if value['current'] is not None:
        _identity(value['current'])
    if (value['outcome'] not in ('failed', 'passed', 'unknown')
            or value['eligibility'] not in ('eligible', 'held', 'unknown')):
        raise PlanError('invalid_disposition')
    cause = value['cause']
    if cause is not None and (value['outcome'] != 'failed' or type(cause) is not dict
                              or set(cause) != CAUSE_FIELDS
                              or not all(_hash(v) for v in cause.values())):
        raise PlanError('invalid_fingerprint')
    deps = value['depends_on']
    if (type(deps) is not list or len(deps) > MAX_DEPENDENCIES
            or not all(_hash(v) for v in deps) or len(set(deps)) != len(deps)):
        raise PlanError('invalid_dependencies')
    return key, {**value, 'depends_on': sorted(deps)}


def _initial(row):
    identity = row['identity']
    if row['current'] != identity:
        return 'stale_or_missing_current'
    if (row['eligibility'] != 'eligible'
            or identity['head_repository_id'] != identity['repository_id']):
        return 'ineligible'
    if row['outcome'] == 'unknown':
        return 'unknown_outcome'
    if row['outcome'] == 'passed':
        return 'observed_pass'
    return 'missing_cause' if row['cause'] is None else 'eligible_failure'


def plan_failures(observations, *, policy_digest, scope):
    """Prioritise root clusters with bounded, explicit dependency edges.

    A current observed pass clears only its exact fixture dependency. Missing
    evidence, unresolved upstream work and cycles cannot produce a work root.
    Fan-out is the distinct target count in reachable eligible failures, not a
    causal estimate, verified recovery or authority to execute a proposal.
    """
    if scope != 'synthetic' or not _hash(policy_digest):
        raise PlanError('unsupported_scope_or_policy')
    if type(observations) is not list or len(observations) > MAX_ROWS:
        raise PlanError('observation_budget')
    rows, currents = {}, {}
    for item in observations:
        key, row = _row(item, policy_digest)
        if key in rows and rows[key] != row:
            raise PlanError('contradictory_observation')
        rows[key] = row
        identity, current = row['identity'], row['current']
        if current is not None and _subject(current) == _subject(identity):
            subject, target = _subject(current), _target(current)
            if subject in currents and currents[subject] != target:
                raise PlanError('contradictory_current_target')
            currents[subject] = target

    initial = {key: _initial(row) for key, row in rows.items()}
    children = {key: [] for key in rows}
    indegree = {}
    for key, row in rows.items():
        known = [dep for dep in row['depends_on'] if dep in rows]
        indegree[key] = len(known)
        for dep in known:
            children[dep].append(key)
    ready = deque(sorted(key for key, count in indegree.items() if count == 0))
    dispositions = {}
    while ready:
        key = ready.popleft()
        status = initial[key]
        if status in ('observed_pass', 'eligible_failure'):
            if any(dispositions.get(dep) != 'observed_pass' for dep in rows[key]['depends_on']):
                status = 'blocked_dependency'
            elif status == 'eligible_failure':
                status = 'eligible_root'
        dispositions[key] = status
        for child in sorted(children[key]):
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
    for key in rows:
        if key not in dispositions:
            dispositions[key] = 'cycle_or_blocked_by_cycle'

    groups = defaultdict(list)
    for key, status in dispositions.items():
        if status == 'eligible_root':
            row = rows[key]
            group = digest({'policy_sha256': policy_digest, 'cause': row['cause'],
                            'event': row['identity']['event'],
                            'check_sha256': row['identity']['check_sha256']})
            groups[group].append(key)

    clusters = []
    for group, roots in groups.items():
        affected = set(roots)
        visited = set(roots)
        pending = list(roots)
        while pending:
            for child in children[pending.pop()]:
                if (child in visited or dispositions[child] != 'blocked_dependency'
                        or initial[child] not in ('eligible_failure', 'observed_pass')):
                    continue
                # Traverse eligible blocked intermediates independently of
                # which failed targets count toward the potential blast radius.
                # A stale, held, unknown or cyclic node remains a boundary.
                visited.add(child)
                pending.append(child)
                if initial[child] == 'eligible_failure':
                    affected.add(child)
        targets = {_target(rows[key]['identity']) for key in affected}
        clusters.append({'cluster_key': group, 'root_keys': sorted(roots),
                         'affected_keys': sorted(affected),
                         'default_branch_root': any(rows[key]['identity']['number'] is None for key in roots),
                         'affected_repositories': len({target[0] for target in targets}),
                         'affected_targets': len(targets)})
    clusters.sort(key=lambda c: (-int(c['default_branch_root']), -c['affected_repositories'],
                                 -c['affected_targets'], c['cluster_key']))
    return {'scope': 'synthetic', 'policy_sha256': policy_digest,
            'dispositions': dict(sorted(dispositions.items())), 'clusters': clusters,
            'evidence_authenticated': False, 'inference_authorized': False,
            'write_authorized': False, 'merge_authorized': False, 'repair_verified': False}
