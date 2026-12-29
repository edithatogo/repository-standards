"""Residual attempt accounting on the existing private maintenance journal.

These transitions persist a bound claim and consume at most one attempt. They
do not authenticate model evidence, acquire source, invoke a runtime or grant
execution authority. The commissioned caller still owns those prerequisites.
"""
from copy import deepcopy

from merge_conflict_controller import digest
from merge_conflict_execution_evidence import _review_replay
from model_role_admission import review_candidate
from remediation_ledger import _digest, _positive
from remediation_plan_contract import timestamp

KIND = 'semantic_conflict'
CLAIMANT = 'f03-hosted'
MAX_START_CLAIMS = 2
BINDING_FIELDS = frozenset(('repository_id', 'operation_key', 'queue_commit',
                            'policy_sha256', 'replay_sha256', 'snapshot_sha256',
                            'residual_sha256', 'model_sha256'))
AUTHORITY_FLAGS = frozenset(('evidence_authenticated', 'execution_authorized',
                            'inference_authorized', 'write_authorized', 'merge_authorized'))
TRANSITIONS = {'conflict_claimed': {'conflict_consumed', 'conflict_finished'},
               'conflict_consumed': {'conflict_finished'},
               'conflict_finished': {'conflict_retired'}}
FIELDS = frozenset(('kind', 'repository_id', 'operation_key', 'claimant', 'fence', 'version',
                    'state', 'binding', 'created_at', 'updated_at', 'evidence_sha256', 'outcome',
                    'retry_of_sha256'))


def _require(condition):
    if not condition:
        raise ValueError('invalid_conflict_transition')


def validate_binding(binding):
    from maintenance_profile import sha

    _require(type(binding) is dict and set(binding) == BINDING_FIELDS
             and _positive(binding['repository_id'])
             and all(_digest(binding[field]) for field in BINDING_FIELDS - {'repository_id', 'queue_commit'}))
    sha(binding['queue_commit'])
    return binding


def work_binding(*, receipt, expected_receipt_sha256, snapshot, policy_sha256, model):
    """Bind reviewed CF-D2 replay and full coding identity without admitting either."""
    key = _review_replay(receipt, expected_receipt_sha256, snapshot, policy_sha256)
    checked = review_candidate(model, model)
    _require(model['role'] == 'coding' and checked['status'] == 'consistent_for_independent_review')
    return validate_binding(dict(repository_id=snapshot['repository_id'], operation_key=key,
                                 queue_commit=receipt['queue_commit'], policy_sha256=policy_sha256,
                                 replay_sha256=expected_receipt_sha256, snapshot_sha256=digest(snapshot),
                                 residual_sha256=receipt['residual_sha256'], model_sha256=digest(model)))


def reduce_claim(current, *, repository_id, operation_key, claimant, fence, expected_version,
                 state, binding, evidence_sha256, outcome, now, retry_of_sha256):
    """Pure journal transition. A consumed slot has no retry or expiry route."""
    validate_binding(binding)
    clock = timestamp(now)
    _require(repository_id == binding['repository_id'] and type(repository_id) is int
             and operation_key == binding['operation_key'] and claimant == CLAIMANT
             and _positive(fence) and type(expected_version) is int and expected_version >= 0
             and _digest(evidence_sha256) and type(state) is str
             and (retry_of_sha256 is None or _digest(retry_of_sha256)))
    if current is None:
        _require(expected_version == 0 and state == 'conflict_claimed' and outcome is None
                 and evidence_sha256 == binding['replay_sha256'])
        created = now
    else:
        _require(type(current) is dict and set(current) == FIELDS and current['kind'] == KIND
                 and all(current[field] == value for field, value in (
                     ('repository_id', repository_id), ('operation_key', operation_key),
                     ('claimant', claimant), ('fence', fence), ('binding', binding),
                     ('retry_of_sha256', retry_of_sha256)))
                 and current['version'] == expected_version
                 and state in TRANSITIONS.get(current['state'], ())
                 and clock >= timestamp(current['updated_at']))
        created = current['created_at']
        if state == 'conflict_consumed':
            _require(outcome is None)
        elif state == 'conflict_finished':
            _require(outcome in ('completed', 'failed', 'not_started')
                     and evidence_sha256 not in (current['evidence_sha256'], binding['replay_sha256'])
                     and (current['state'] == 'conflict_consumed' or outcome == 'not_started'))
        elif state == 'conflict_retired':
            _require(outcome == current['outcome'] and evidence_sha256 == current['evidence_sha256'])
    return dict(kind=KIND, repository_id=repository_id, operation_key=operation_key, claimant=claimant,
                fence=fence, version=expected_version + 1, state=state, binding=deepcopy(binding),
                created_at=created, updated_at=now, evidence_sha256=evidence_sha256, outcome=outcome,
                retry_of_sha256=retry_of_sha256)


def _report(status='held', record=None, *, persisted=False):
    return dict(status=status, record=deepcopy(record), transition_persisted=persisted,
                **dict.fromkeys(sorted(AUTHORITY_FLAGS), False))


def claim(database, *, binding, now, retry_of_sha256=None):
    """Reserve through an existing private store; never provision or initialize it."""
    from maintenance_state import Hosted

    try:
        _require(isinstance(database, Hosted))
        validate_binding(binding)
        timestamp(now)
        current, fence = database.reservation()
        if current is not None:
            _require(current.get('kind') == KIND and current['binding'] == binding
                     and timestamp(now) >= timestamp(current['updated_at'])
                     and current['retry_of_sha256'] == retry_of_sha256)
            return _report('already_claimed', current)
        result = database.conflict(dict(repository_id=binding['repository_id'],
                                         operation_key=binding['operation_key'], claimant=CLAIMANT,
                                         fence=fence, expected_version=0, state='conflict_claimed',
                                         binding=deepcopy(binding), evidence_sha256=binding['replay_sha256'],
                                         outcome=None, now=now, retry_of_sha256=retry_of_sha256))
        return _report('transition_recorded', result, persisted=True)
    except (ValueError, TypeError, KeyError, OSError):
        return _report()


def advance(database, record, *, state, evidence_sha256, now, outcome=None):
    """Persist exact-version attempt/terminal accounting; never execute the attempt."""
    from maintenance_state import Hosted

    try:
        _require(isinstance(database, Hosted) and type(record) is dict and set(record) == FIELDS
                 and record['kind'] == KIND)
        result = database.conflict(dict(repository_id=record['repository_id'],
                                         operation_key=record['operation_key'], claimant=record['claimant'],
                                         fence=record['fence'], expected_version=record['version'], state=state,
                                         binding=deepcopy(record['binding']), evidence_sha256=evidence_sha256,
                                         outcome=outcome, now=now, retry_of_sha256=record['retry_of_sha256']))
        return _report('transition_recorded', result, persisted=True)
    except (ValueError, TypeError, KeyError, OSError):
        return _report()
