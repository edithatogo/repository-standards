#!/usr/bin/env python3
"""Qualify one completed signed inventory run and ephemeral private recovery."""

import argparse
import hashlib
import json

from attested_evidence import AttestationError, authenticate_bytes
from inventory_coverage import (CoverageError, WORKFLOW, _artifact_observation, _id,
                                _matches, _target, _time, gh_get, gh_read)
from inventory_ingestion import (PRODUCER_PINS, SIGNED_WORKFLOW_SHA, _producer_pinned,
                                 _unchanged, canary)
from inventory_snapshot_ledger import MAX_ARCHIVE, SnapshotError, inspect_snapshot, record_snapshot


SIGNED_PRODUCER_PINS = dict(PRODUCER_PINS, **{WORKFLOW: SIGNED_WORKFLOW_SHA})


class SignedInventoryError(ValueError):
    """Fixed reason without private snapshot, provider or native CLI content."""


def _positive(verify, raw, context):
    result = verify(raw, **context)
    if (not isinstance(result, dict) or result.get('producer_attestation_verified') is not True
            or result.get('producer_run_verified') is not True
            or result.get('artifact_sha256') != context['expected_digest']):
        raise SignedInventoryError('incomplete_attestation_verification')


def _negative_controls(verify, raw, context):
    # Real signed bytes must verify natively and fail the certificate policy.
    # A native outage is not evidence of a wrong-attempt rejection.
    wrong_attempt = context['expected_run_attempt'] + 1
    if not _id(wrong_attempt):
        wrong_attempt = 1
    try:
        verify(raw, **dict(context, expected_run_attempt=wrong_attempt))
    except AttestationError as error:
        if str(error) != 'attestation_run_mismatch':
            raise SignedInventoryError('negative_control_attempt_unqualified') from None
    else:
        raise SignedInventoryError('negative_control_attempt_accepted')

    # Supply the mutated digest so this reaches the native verifier instead of
    # merely exercising its local expected-hash precondition. Native rejection
    # is bracketed by positives, but a transient lookup failure cannot be
    # distinguished from a subject rejection. Preserve that unknown explicitly.
    altered = raw + b'\n'
    try:
        verify(altered, **dict(context, expected_digest=hashlib.sha256(altered).hexdigest()))
    except AttestationError as error:
        if str(error) != 'attestation_unverified':
            raise SignedInventoryError('negative_control_bytes_unqualified') from None
    else:
        raise SignedInventoryError('negative_control_bytes_accepted')
    _positive(verify, raw, context)
    return {'wrong_attempt_rejected': True, 'altered_bytes_not_verified': True,
            'altered_bytes_failure_classified': False, 'positive_recheck_passed': True}


def ingest_signed(get, download, db, *, repository, repository_id, workflow_id, run_id,
                  producer_pins=SIGNED_PRODUCER_PINS, verify=authenticate_bytes):
    """Admit a selected run only after metadata, source and native signature checks.

    Provider adapters, verifier and source pins are independently trusted inputs.
    This explicit-run qualification makes no historical/discovery completeness
    claim and never falls back to unsigned ingestion. Verification controls run
    before any ledger mutation. No archive or row-level identities are returned.
    """
    if (not _matches(repository, r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
            or any(not _id(value) for value in (repository_id, workflow_id, run_id))):
        raise SignedInventoryError('invalid_trusted_identity')
    if (not isinstance(producer_pins, dict) or set(producer_pins) != set(PRODUCER_PINS)
            or any(not _matches(value, r'[0-9a-f]{40}') for value in producer_pins.values())):
        raise SignedInventoryError('invalid_signed_producer_pins')
    prefix = f'repos/{repository}/actions'
    run = get(f'{prefix}/runs/{run_id}', {})
    if not isinstance(run, dict) or not _id(run.get('id')) or run['id'] != run_id:
        raise SignedInventoryError('selected_run_mismatch')
    observed = _time(run.get('created_at'))
    if not _target(run, repository, repository_id, workflow_id, observed, observed):
        raise SignedInventoryError('selected_workflow_mismatch')
    state, artifact = _artifact_observation(get, prefix, run, repository_id)
    if state != 'artifact_available':
        raise SignedInventoryError('signed_candidate_unavailable')
    if not _producer_pinned(get, repository, run['head_sha'], producer_pins):
        raise SignedInventoryError('producer_unverified')
    raw = download(f"{prefix}/artifacts/{artifact['id']}/zip", MAX_ARCHIVE)
    metadata = dict(run=run, artifact=artifact, repository=repository, repository_id=repository_id)
    snapshot = inspect_snapshot(raw, **metadata)
    context = dict(expected_digest=snapshot['archive_sha256'], producer_repository=repository,
                   producer_revision=run['head_sha'], workflow=WORKFLOW.rsplit('/', 1)[1],
                   expected_run_id=run_id, expected_run_attempt=run['run_attempt'])
    _positive(verify, raw, context)
    controls = _negative_controls(verify, raw, context)
    # Verification can take minutes. Refresh after all native probes, before
    # recording, so an intervening rerun/expiration cannot relabel old evidence.
    refreshed_run = get(f'{prefix}/runs/{run_id}', {})
    refreshed_artifact = get(f"{prefix}/artifacts/{artifact['id']}", {})
    if not _unchanged(run, artifact, refreshed_run, refreshed_artifact):
        raise SignedInventoryError('metadata_changed')
    inspect_snapshot(raw, run=refreshed_run, artifact=refreshed_artifact,
                     repository=repository, repository_id=repository_id)
    result = record_snapshot(db, raw, **metadata)
    return {'schema_version': 1, 'scope': 'explicit_completed_producer_run',
            'ingestion': {'eligible': 1, 'downloaded': 1, 'verified': 1,
                          'inserted': int(result['inserted']), 'unchanged': int(not result['inserted'])},
            'all_target_snapshots_recorded': True, 'attestation_verified': True,
            'producer_run_verified': True, 'negative_controls': controls,
            'production_persistence_verified': False, 'historical_attempts_complete': False,
            'write_authorized': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--workflow-id', required=True, type=int)
    parser.add_argument('--run-id', required=True, type=int)
    args = parser.parse_args(argv)
    from inventory_private_store import StoreError

    try:
        result = canary(gh_get, lambda path, limit: gh_read(path, {}, limit), ingester=ingest_signed,
                        repository=args.repository, repository_id=args.repository_id,
                        workflow_id=args.workflow_id, run_id=args.run_id)
    except (CoverageError, SnapshotError, StoreError, AttestationError, SignedInventoryError, OSError) as error:
        print(json.dumps({'schema_version': 1, 'collection_completed': False,
                          'reason': 'signed_canary_unavailable' if isinstance(error, OSError) else str(error),
                          'attestation_verified': False, 'producer_run_verified': False,
                          'production_persistence_verified': False, 'write_authorized': False}))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if (result['attestation_verified'] and result['producer_run_verified']
                 and result['all_target_snapshots_recorded']
                 and result['local_recovery']['backup_restore_verified']) else 2


if __name__ == '__main__':
    raise SystemExit(main())
