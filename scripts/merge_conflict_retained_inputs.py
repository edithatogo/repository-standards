"""Explicit read-only reacquisition of one persisted public conflict handoff.

The caller supplies independently selected operation, policy, repository and
queue identities. Reuse the bounded provider reader and native resolver; no
workflow, credentials, model, durable reservation or publication is added.
The receipt brackets replay with observations, not an atomic provider lease.
"""

import hashlib
import tempfile
from pathlib import Path

from merge_conflict_controller import ControllerError, digest
from merge_conflict_github import CENTRAL, QueueStore, decode, observe, prepare, source_identity
from merge_conflict_handoff_check import HandoffError, check_public_handoff, check_public_handoff_inputs
from merge_conflict_tree import MAX_REPORT_BYTES


def _require(condition, reason):
    if not condition:
        raise HandoffError(reason)


def _read_queue(api, expected_commit):
    store = QueueStore(api, CENTRAL)
    state = store.load()
    _require(store.head is not None and store.head == expected_commit
             and store.loaded_digest == digest(state), 'queue_readback_changed')
    return state


def reacquire_public_handoff(api, *, envelope, expected_queue_commit, expected_policy_sha256,
                              expected_operation_key, expected_repository_id):
    """Reacquire an exact public owner-repository pair and independently replay.

    A trusted caller provides the existing bounded read transport and selects
    the expected identities outside the handoff. The current queue is loaded
    before and after one native preparation; missing or changed data fails
    closed. No caller-provided source paths or model outputs are accepted.
    Only source-free digests survive the private temporary preparation store.
    """
    binding = dict(envelope=envelope, expected_queue_commit=expected_queue_commit,
                   expected_policy_sha256=expected_policy_sha256,
                   expected_operation_key=expected_operation_key,
                   expected_repository_id=expected_repository_id)
    try:
        _require(source_identity() == expected_policy_sha256, 'producer_policy_changed')
        state = _read_queue(api, expected_queue_commit)
        # Select only from the validated independent queue, never a path or
        # repository supplied by the handoff itself.
        snapshot = state['items'][expected_operation_key]['snapshot']
        check_public_handoff_inputs(**binding, state=state, fresh_snapshot=snapshot)
        _require(snapshot['repository'].split('/')[0].casefold() == CENTRAL.split('/')[0],
                 'public_owner_scope_required')
        before = observe(api, snapshot)
        check_public_handoff_inputs(**binding, state=state, fresh_snapshot=before)
        with tempfile.TemporaryDirectory(prefix='conflict-reacquire-') as directory:
            output = Path(directory).resolve()
            residual = prepare(api, before, output)
            # Verify the actual assembler receipt, not merely the return value.
            # The producer owns this bounded, private output filename contract.
            name = digest({'repo': before['repository_id'], 'pr': before['number'],
                           'head': before['head_sha'], 'base': before['base_sha']}) + '.json'
            target = output / name
            _require(target.is_file() and not target.is_symlink(), 'native_receipt_unavailable')
            with target.open('rb') as stream:
                raw = stream.read(MAX_REPORT_BYTES + 1)
            _require(len(raw) <= MAX_REPORT_BYTES and digest(decode(raw)) == digest(residual),
                     'native_receipt_mismatch')
            # A deterministic candidate, hard hold, transport failure or
            # malformed semantic receipt cannot advance the agent route.
            check_public_handoff(**binding, state=state, fresh_snapshot=before, residual=residual)
            raw_digest = hashlib.sha256(raw).hexdigest()
        current = _read_queue(api, expected_queue_commit)
        after = observe(api, snapshot)
        _require(digest(current) == digest(state), 'queue_readback_changed')
        _require(digest(after) == digest(before), 'observation_changed')
        _require(source_identity() == expected_policy_sha256, 'producer_policy_changed')
        matched = check_public_handoff(**binding, state=current, fresh_snapshot=after, residual=residual)
        return dict(matched, status='retained_inputs_replayed',
                    envelope_sha256=digest(envelope), native_receipt_sha256=raw_digest,
                    before_snapshot_sha256=digest(before), atomic_freshness_verified=False,
                    source_retention_guaranteed=False)
    except HandoffError:
        raise
    except (ControllerError, KeyError, TypeError, ValueError, OSError, RecursionError):
        raise HandoffError('retained_input_unavailable') from None
