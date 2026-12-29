"""Review decoded CF-D3 fixture evidence without commissioning a conflict worker.

The existing claim ledger and role reassessment planner are advisory. A receipt
match never establishes live exclusivity, runtime qualification or admission.
This module has no acquisition, reservation, dispatch or publication operation.
"""

import re

from merge_conflict_controller import digest, operation_key, require_sha
from merge_conflict_handoff_check import FLAGS, _public_snapshot
from model_role_admission import reassessment_plan
from remediation_ledger import CLAIMANTS


REPLAY_DIGESTS = frozenset(('operation_key', 'policy_sha256', 'state_sha256',
                            'fresh_snapshot_sha256', 'residual_sha256', 'envelope_sha256',
                            'native_receipt_sha256', 'before_snapshot_sha256'))
REPLAY_FLAGS = FLAGS | {'atomic_freshness_verified', 'source_retention_guaranteed'}
REPLAY_FIELDS = REPLAY_DIGESTS | REPLAY_FLAGS | {'schema_version', 'status', 'queue_commit'}
CLAIM_FLAGS = frozenset(('evidence_authenticated', 'execution_authorized', 'inference_authorized',
                         'write_authorized', 'merge_authorized'))
CLAIM_FIELDS = CLAIM_FLAGS | {'schema_version', 'scope', 'disposition', 'reason',
                              'operation_key', 'fence', 'claimant'}
OPERATIONAL_HOLDS = ('live_conflict_claim_unqualified', 'conflict_runtime_unqualified',
                     'task_specific_model_admission_required', 'live_input_replay_unqualified')


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _digest(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _review_replay(receipt, expected_receipt_sha256, snapshot, policy_sha256):
    _require(type(receipt) is dict and set(receipt) == REPLAY_FIELDS
             and type(receipt['schema_version']) is int and receipt['schema_version'] == 1
             and receipt['status'] == 'retained_inputs_replayed'
             and all(receipt[key] is False for key in REPLAY_FLAGS)
             and all(_digest(receipt[key]) for key in REPLAY_DIGESTS), 'invalid_replay_receipt')
    require_sha(receipt['queue_commit'])
    _public_snapshot(snapshot)
    key = operation_key(snapshot, policy_sha256)
    snapshot_digest = digest(snapshot)
    _require(receipt['operation_key'] == key and receipt['policy_sha256'] == policy_sha256
             and receipt['fresh_snapshot_sha256'] == snapshot_digest
             and receipt['before_snapshot_sha256'] == snapshot_digest
             and digest(receipt) == expected_receipt_sha256, 'replay_binding_mismatch')
    return key


def _review_claim(claim, key):
    if claim is None:
        return 'hold_missing_claim'
    _require(type(claim) is dict and set(claim) == CLAIM_FIELDS
             and type(claim['schema_version']) is int and claim['schema_version'] == 1
             and claim['scope'] == 'synthetic' and all(claim[field] is False for field in CLAIM_FLAGS),
             'invalid_advisory_claim')
    if claim['disposition'] != 'current_advisory_claim':
        return 'hold_claim_not_current'
    _require(claim['reason'] == 'advisory_only' and claim['operation_key'] == key
             and type(claim['fence']) is int and 0 < claim['fence'] < 2**63
             and type(claim['claimant']) is str and claim['claimant'] in CLAIMANTS,
             'claim_binding_mismatch')
    # The incumbent report does not expose the reservation evidence digest or
    # authenticate the ledger; never describe this as a witnessed live claim.
    return 'reported_current_advisory_not_verified'


def review_execution_evidence(*, receipt, expected_receipt_sha256, snapshot, policy_sha256,
                              claim, registry, candidate, expected_candidate, prior, as_of,
                              scope='synthetic'):
    """Return fixture-only consistency and existing coding-role review status.

    Both observed and expected inputs are caller-supplied decoded evidence.
    Even a recent reported evaluation cannot admit a model or execute a claim.
    The task benchmark context and the per-operation replay are distinct.
    """
    _require(scope == 'synthetic', 'unsupported_scope')
    key = _review_replay(receipt, expected_receipt_sha256, snapshot, policy_sha256)
    claim_status = _review_claim(claim, key)
    _require((candidate is None) == (expected_candidate is None), 'incomplete_model_pair')
    _require(type(prior) is dict and prior.keys() <= {'coding'}, 'invalid_coding_history')
    current = {} if candidate is None else {'coding': {'candidate': candidate,
                                                        'expected': expected_candidate}}
    role = reassessment_plan(registry, current, prior, as_of=as_of, scope=scope)['roles']['coding']
    runtime_status = role['status']
    consistent = (claim_status == 'reported_current_advisory_not_verified'
                  and runtime_status == 'reported_recent_not_verified')
    return {'schema_version': 1, 'scope': scope,
            'status': 'fixture_evidence_consistent' if consistent else 'held',
            'operation_key': key, 'receipt_sha256': expected_receipt_sha256,
            'claim_status': claim_status, 'claim_report_sha256': digest(claim) if claim is not None else None,
            'runtime_status': runtime_status, 'model_binding_sha256': role['binding_sha256'],
            'role_policy_sha256': role['role_policy_sha256'], 'champion': None,
            'operational_holds': list(OPERATIONAL_HOLDS),
            **dict.fromkeys(sorted(CLAIM_FLAGS | {'live_claim_verified', 'runtime_qualified',
                                                  'admission_authorized'}), False)}
