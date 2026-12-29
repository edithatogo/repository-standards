"""Match public conflict handoffs to independently obtained decoded evidence.

This is an offline consistency check, not a provenance verifier, executor,
reservation, or admission decision. Callers must establish the origin of the
queue readback, current observation and reacquired native assembler receipt.
"""
import re

from merge_conflict_controller import (
    ControllerError, MAX_ITEMS, digest, disposition, eligible_semantic_residual,
    operation_key, require_repo, require_sha, validate_state,
)


class HandoffError(ValueError):
    """Fixed diagnostic; never include source, credentials or raw evidence."""


FLAGS = frozenset(('execution_claimed', 'inference_authorized',
                   'write_authorized', 'merge_authorized'))
ENVELOPE = FLAGS | {'schema_version', 'status', 'queue_persistence_observed',
                    'queue_commit', 'state_sha256', 'items'}
ITEM = FLAGS | {'operation_key', 'policy_sha256', 'snapshot', 'status', 'reason',
                'next_action', 'evidence_reacquisition_required', 'admission_holds'}
HOLDS = ['conflict_consumer_unqualified', 'model_admission_required',
         'isolated_runtime_required', 'durable_execution_claim_required']
BOOLEAN_FIELDS = {'private', 'archived', 'draft', 'hold_label', 'labels_incomplete'}
REVISION_FIELDS = {'head_sha', 'head_ref_sha', 'pr_base_sha', 'base_sha'}
ID_FIELDS = {'repository_id', 'number', 'head_repository_id'}
SNAPSHOT = BOOLEAN_FIELDS | REVISION_FIELDS | ID_FIELDS | {
    'repository', 'base_ref', 'mergeable', 'merge_state', 'review_decision'}


def _check(condition, reason):
    if not condition:
        raise HandoffError(reason)


def _shape(value, fields, reason):
    _check(type(value) is dict and set(value) == fields, reason)


def _public_snapshot(value):
    _shape(value, SNAPSHOT, 'invalid_snapshot')
    require_repo(value['repository'])
    for field in REVISION_FIELDS:
        require_sha(value[field])
    _check(all(type(value[field]) is bool for field in BOOLEAN_FIELDS)
           and value['private'] is False
           and all(type(value[field]) is int and 1 <= value[field] < 2**63 for field in ID_FIELDS)
           and type(value['base_ref']) is str and 1 <= len(value['base_ref']) <= 255
           and not any(ord(char) < 32 for char in value['base_ref'])
           and type(value['mergeable']) is str and type(value['merge_state']) is str
           and value['review_decision'] in (None, 'APPROVED', 'REVIEW_REQUIRED', 'CHANGES_REQUESTED'),
           'invalid_snapshot')
    _check(disposition(value)[0] == 'prepare', 'snapshot_not_eligible')


def _residual(value, snapshot):
    # Require the actual v1 assembler hold shape, not a permissive category label.
    _check(eligible_semantic_residual(value), 'residual_not_semantic')
    expected = {'schema_version': 1, 'mode': 'offline_tree_proposal', 'disposition': 'hold',
                'method': None, 'reason': value['reason'], 'hold_category': 'semantic',
                'head_sha': snapshot['head_sha'], 'base_sha': snapshot['base_sha'],
                'ancestor_sha': require_sha(value.get('ancestor_sha')),
                'candidate_tree_sha': None, 'conflicted_tree_sha': None, 'candidate_files': [],
                'diff_against_head': [], 'diff_against_base': [], 'protected_changed_paths': [],
                'requires_protected_path_review': False, 'requires_independent_verification': True,
                'consumer_verification_passed': False, 'remote_freshness_verified': False,
                'model_inference_executed': False, 'write_authorized': False, 'merge_authorized': False}
    _check(digest(value) == digest(expected), 'invalid_residual_binding')


def check_public_handoff_inputs(*, envelope, state, expected_queue_commit, expected_policy_sha256,
                                expected_operation_key, expected_repository_id, fresh_snapshot):
    """Validate decoded handoff bindings before reacquiring any source."""
    try:
        _shape(envelope, ENVELOPE, 'invalid_envelope')
        _check(type(envelope['schema_version']) is int and envelope['schema_version'] == 1
               and envelope['status'] == 'pending_admission'
               and all(envelope[field] is False for field in FLAGS)
               and envelope['queue_persistence_observed'] is True
               and envelope['queue_commit'] == require_sha(expected_queue_commit)
               and type(envelope['items']) is list and len(envelope['items']) <= MAX_ITEMS,
               'invalid_envelope')
        validate_state(state)
        _check(all(row['snapshot']['private'] is False for row in state['items'].values())
               and digest(state) == envelope['state_sha256'], 'queue_binding_mismatch')
        _check(type(expected_repository_id) is int and 1 <= expected_repository_id < 2**63
               and type(expected_operation_key) is str
               and re.fullmatch(r'[0-9a-f]{64}', expected_operation_key) is not None,
               'invalid_expected_scope')
        selected, seen = None, set()
        for item in envelope['items']:
            _shape(item, ITEM, 'invalid_item')
            _public_snapshot(item['snapshot'])
            key = operation_key(item['snapshot'], expected_policy_sha256)
            _check(item['operation_key'] == key and key not in seen
                   and item['policy_sha256'] == expected_policy_sha256
                   and item['status'] == 'pending_admission'
                   and item['reason'] == 'qualified_agent_required'
                   and item['next_action'] == 'agent_admission'
                   and item['evidence_reacquisition_required'] is True
                   and item['admission_holds'] == HOLDS
                   and all(item[field] is False for field in FLAGS), 'invalid_item')
            seen.add(key)
            if key == expected_operation_key:
                selected = item
        _check(selected is not None, 'handoff_missing')
        row = state['items'].get(expected_operation_key)
        _check(row is not None and row['status'] == 'agent_required'
               and row['reason'] == 'qualified_agent_required' and row['attempts'] > 0
               and row['policy_sha256'] == expected_policy_sha256
               and row.get('prepared_result', {'status': 'agent_required',
                       'reason': 'qualified_agent_required'}) == {
                           'status': 'agent_required', 'reason': 'qualified_agent_required'},
               'queue_item_not_current')
        for snapshot in (selected['snapshot'], row['snapshot'], fresh_snapshot):
            _public_snapshot(snapshot)
            _check(snapshot['repository_id'] == expected_repository_id
                   and snapshot['repository'] == selected['snapshot']['repository']
                   and operation_key(snapshot, expected_policy_sha256) == expected_operation_key,
                   'operation_binding_mismatch')
        return {'schema_version': 1, 'status': 'inputs_matched',
                'operation_key': expected_operation_key, 'policy_sha256': expected_policy_sha256,
                'queue_commit': expected_queue_commit, 'state_sha256': digest(state),
                'fresh_snapshot_sha256': digest(fresh_snapshot),
                **dict.fromkeys(sorted(FLAGS), False)}
    except HandoffError:
        raise
    except (ControllerError, KeyError, TypeError, ValueError, RecursionError):
        raise HandoffError('invalid_handoff_evidence') from None


def check_public_handoff(*, envelope, state, expected_queue_commit, expected_policy_sha256,
                         expected_operation_key, expected_repository_id, fresh_snapshot, residual):
    """Return a non-authorizing receipt for one exact public operation or raise.

    Only callers with separately witnessed data may use a matching result as
    consistency evidence. No network, repository checkout, claims or execution.
    """
    receipt = check_public_handoff_inputs(
        envelope=envelope, state=state, expected_queue_commit=expected_queue_commit,
        expected_policy_sha256=expected_policy_sha256, expected_operation_key=expected_operation_key,
        expected_repository_id=expected_repository_id, fresh_snapshot=fresh_snapshot)
    try:
        _residual(residual, fresh_snapshot)
        return dict(receipt, status='evidence_matched', residual_sha256=digest(residual))
    except HandoffError:
        raise
    except (ControllerError, KeyError, TypeError, ValueError, RecursionError):
        raise HandoffError('invalid_handoff_evidence') from None
