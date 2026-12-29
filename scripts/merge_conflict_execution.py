"""Compose commissioned callbacks behind existing sealed conflict accounting.

This callable-only boundary neither admits a model nor authenticates the caller,
runtime, observer or verifier. An already-commissioned supervisor owns those
gates, deadlines, isolation and durable restricted storage. No workflow or CLI
activates it. Tests use native Git fixtures, never qualified model inference.

Only a newly sealed claim may be consumed here. Consumption and its readback
precede every proposal callback; existing or ambiguous claims never resume.
Local evidence is retained before terminal sealing. Abrupt process loss can
leave a consumed attempt without terminal evidence, but never enables retry.
"""
from copy import deepcopy
import hashlib
import os

import merge_conflict_batch as batch
import merge_conflict_claim as claims
import merge_conflict_proposal as proposal_contract
import merge_conflict_receiving as receiving
import merge_conflict_verify as verification
from maintenance_state import Hosted
from merge_conflict_controller import canonical
from remediation_plan_contract import timestamp


MAX_EVIDENCE_BYTES = 16 * 1024
AUTHORITY_FLAGS = claims.AUTHORITY_FLAGS | receiving.AUTHORITY_FLAGS | frozenset((
    'admission_verified', 'model_execution_verified', 'runtime_qualified'))
RECEIVING_FIELDS = receiving.AUTHORITY_FLAGS | frozenset((
    'schema_version', 'mode', 'status', 'reason', 'structural_verification_passed',
    'behavioral_checks_passed', 'freshness_bracket_matched', 'temporary_store_removed',
    'checks', 'operation_key', 'repository_id', 'head_sha', 'base_sha', 'ancestor_sha',
    'candidate_tree_sha', 'candidate_commit_sha', 'policy_sha256', 'queue_commit',
    'bundle_sha256', 'proposal_receipt_sha256', 'manifest_sha256', 'verifier_identity',
    'last_snapshot_sha256', 'protected_changed_path_count'))


def _require(condition):
    if not condition:
        raise ValueError('execution_contract_refused')


def _bytes(value):
    raw = canonical(value)
    _require(0 < len(raw) <= MAX_EVIDENCE_BYTES)
    return raw


def _write(directory, descriptor, name, value):
    """Create one immutable local receipt, sync it, and verify its original bytes."""
    raw = _bytes(value)
    batch._same_directory(directory, descriptor)
    info = batch._private_owner(descriptor)
    _require(not info.st_mode & 0o077)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(name, flags, 0o600, dir_fd=descriptor), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.fsync(descriptor)
    _require(batch._read(descriptor, name, MAX_EVIDENCE_BYTES, private=True) == raw)
    batch._same_directory(directory, descriptor)
    return hashlib.sha256(raw).hexdigest()


def _readback(database, transition, state):
    _require(transition['status'] == 'transition_recorded'
             and transition['transition_persisted'] is True
             and all(transition[k] is False for k in claims.AUTHORITY_FLAGS))
    record = transition['record']
    _require(type(record) is dict and record['state'] == state
             and database.reservation()[0] == record)
    return deepcopy(record)


def _candidate(directory, proposed, binding):
    _bytes(proposed)
    _require(type(proposed) is dict and proposed.get('status') == 'proposal_prepared'
             and proposed.get('candidate_retained') is True
             and proposed.get('temporary_store_removed') is True
             and proposed.get('requires_independent_verification') is True
             and all(proposed.get(k) is False for k in proposal_contract.AUTHORITY_FLAGS))
    manifest, _ = receiving._retained(directory, proposed['retained_manifest_sha256'])
    _require(manifest['repository_id'] == binding['repository_id']
             and all(manifest[k] == proposed[k] == binding[k]
                     for k in ('operation_key', 'queue_commit', 'policy_sha256'))
             and proposed['fresh_snapshot_sha256'] == binding['snapshot_sha256']
             and proposed['residual_sha256'] == binding['residual_sha256']
             and all(proposed[k] == manifest[k] for k in ('candidate_tree_sha', 'candidate_commit_sha'))
             and proposed['retained_bundle_sha256'] == manifest['bundle_sha256'])
    return dict(manifest, manifest_sha256=proposed['retained_manifest_sha256'])


def _receiving(value):
    """Retain only the existing bounded, source-free receiver contract."""
    _bytes(value)
    _require(type(value) is dict and set(value) <= RECEIVING_FIELDS
             and type(value.get('schema_version')) is int and value['schema_version'] == 1
             and value.get('mode') == 'retained_candidate_receiving'
             and value.get('status') in ('hold', 'superseded', 'verified_snapshot')
             and (value.get('reason') is None or verification._label(value['reason']))
             and all(value.get(k) is False for k in receiving.AUTHORITY_FLAGS)
             and all(type(value.get(k)) is bool for k in ('structural_verification_passed',
                 'behavioral_checks_passed', 'freshness_bracket_matched', 'temporary_store_removed'))
             and type(value.get('checks')) is dict and len(value['checks']) <= verification.MAX_CHECKS
             and all(verification._label(k) and type(v) is bool for k, v in value['checks'].items()))
    for key in ('operation_key', 'policy_sha256', 'bundle_sha256', 'proposal_receipt_sha256',
                'manifest_sha256', 'last_snapshot_sha256'):
        _require(key not in value or receiving._hex(value[key], 64))
    for key in ('head_sha', 'base_sha', 'ancestor_sha', 'candidate_tree_sha',
                'candidate_commit_sha', 'queue_commit'):
        _require(key not in value or receiving._hex(value[key], 40))
    _require(('repository_id' not in value or type(value['repository_id']) is int
              and 0 < value['repository_id'] < 2**63)
             and ('verifier_identity' not in value or verification._label(value['verifier_identity']))
             and ('protected_changed_path_count' not in value
                  or type(value['protected_changed_path_count']) is int
                  and 0 <= value['protected_changed_path_count'] <= receiving.tree.MAX_INVENTORY_ENTRIES))
    return deepcopy(value)


def _verified(value, candidate, binding):
    _require(all(value.get(k) == candidate[k] for k in (
        'repository_id', 'operation_key', 'queue_commit', 'policy_sha256', 'head_sha', 'base_sha',
        'ancestor_sha', 'candidate_tree_sha', 'candidate_commit_sha', 'bundle_sha256',
        'proposal_receipt_sha256', 'manifest_sha256'))
        and value.get('last_snapshot_sha256') == binding['snapshot_sha256'])
    return (value['status'] == 'verified_snapshot' and value['reason'] is None
            and all(value[k] is True for k in ('structural_verification_passed',
                'behavioral_checks_passed', 'freshness_bracket_matched', 'temporary_store_removed'))
            and bool(value['checks']) and all(value['checks'].values()))


def execute_candidate(database, *, binding, now, retention_directory, evidence_directory,
                      propose, receive, cancelled=False):
    """Consume once, invoke a retained proposal, and independently receive its bytes.

    The proposal closure returns ``propose_public_handoff`` metadata and the
    receiving closure takes a copy of it, returning ``receive_candidate`` output.
    Those callbacks are trusted commissioned infrastructure, not repository code.
    Their reported identity is not authenticated here. The caller supplies an
    existing empty private evidence directory separate from candidate storage.
    No consumed, existing, ambiguous or terminal claim is retried or retired.
    Cancellation before consumption is positively not-started; any callback
    cancellation consumes the attempt and is re-raised after best-effort sealing.
    """
    report = dict(schema_version=1, mode='conflict_execution_composition', outcome='unknown',
        reason='invalid_execution_contract', binding=None, consumption_verified=False,
        proposal_callback_invoked=False, receiving_callback_invoked=False,
        candidate=None, receiving=None, **dict.fromkeys(sorted(AUTHORITY_FLAGS), False))
    descriptor, record, interrupted = None, None, None
    evidence_sha256, terminal_persisted = None, False
    try:
        _require(isinstance(database, Hosted) and callable(propose) and callable(receive)
                 and type(cancelled) is bool)
        binding = deepcopy(claims.validate_binding(binding))
        timestamp(now)
        directory, retained = batch._path(evidence_directory), batch._path(retention_directory)
        _require(not directory.is_relative_to(retained) and not retained.is_relative_to(directory))
        descriptor = batch._directory(directory)
        info = batch._private_owner(descriptor)
        _require(not info.st_mode & 0o077 and not os.listdir(descriptor))
        report['binding'] = binding
        transition = claims.claim(database, binding=binding, now=now)
        if transition['status'] != 'transition_recorded':
            report['reason'] = 'existing_claim' if transition['status'] == 'already_claimed' else 'claim_unverified'
        else:
            report['reason'] = 'claim_unverified'
            record = _readback(database, transition, 'conflict_claimed')
            if cancelled:
                report.update(outcome='not_started', reason='cancelled_before_consumption')
            else:
                report['reason'] = 'consumption_unverified'
                intent = dict(schema_version=1, mode='conflict_consumption_intent', binding=binding,
                              fence=record['fence'], claim_version=record['version'])
                intent_sha256 = _write(directory, descriptor, 'consume.json', intent)
                transition = claims.advance(database, record, state='conflict_consumed',
                                            evidence_sha256=intent_sha256, now=now)
                # Ambiguous consumption must never be closed as not-started.
                record = None
                record = _readback(database, transition, 'conflict_consumed')
                report['consumption_verified'] = True
                stage = 'proposal'
                try:
                    report['proposal_callback_invoked'] = True
                    proposed = propose()
                    stage = 'candidate_retention'
                    report['candidate'] = _candidate(retained, proposed, binding)
                    proposed = deepcopy(proposed)
                    stage = 'receiving'
                    report['receiving_callback_invoked'] = True
                    received = receive(proposed)
                    stage = 'receiving_binding'
                    report['receiving'] = _receiving(received)
                    stage = 'candidate_retention'
                    _require(_candidate(retained, proposed, binding) == report['candidate'])
                    stage = 'receiving_binding'
                    if received['status'] != 'verified_snapshot':
                        report.update(outcome='failed', reason='independent_receiving_refused')
                    elif _verified(report['receiving'], report['candidate'], binding):
                        report.update(outcome='completed', reason=None)
                    else:
                        report.update(outcome='failed', reason='independent_receiving_refused')
                except BaseException as error:
                    reasons = {'candidate_retention': 'candidate_retention_unverified',
                               'receiving_binding': 'receiving_binding_mismatch'}
                    reason = reasons.get(stage, stage + ('_failed' if isinstance(error, Exception) else '_cancelled'))
                    if (stage == 'proposal' and isinstance(error, proposal_contract.HandoffError)
                            and str(error) == 'proposal_abstained'):
                        reason = 'proposal_abstained'
                    report.update(outcome='failed', reason=reason)
                    if not isinstance(error, Exception):
                        interrupted = error
    except Exception:
        pass  # Fixed stage diagnostic only; preserve any known claim and negative evidence.
    finally:
        if descriptor is not None:
            try:
                evidence_sha256 = _write(directory, descriptor, 'execution.json', report)
                if record is not None and report['outcome'] in ('completed', 'failed', 'not_started'):
                    transition = claims.advance(database, record, state='conflict_finished',
                        evidence_sha256=evidence_sha256, outcome=report['outcome'], now=now)
                    record = _readback(database, transition, 'conflict_finished')
                    terminal_persisted = True
            except Exception:
                pass
            finally:
                os.close(descriptor)
    if interrupted is not None:
        raise interrupted
    status = report['outcome'] if terminal_persisted else 'held'
    reason = report['reason'] if terminal_persisted or report['outcome'] == 'unknown' else 'terminal_unverified'
    return dict(report, status=status, reason=reason, evidence_sha256=evidence_sha256,
                terminal_persisted=terminal_persisted, record=record)
