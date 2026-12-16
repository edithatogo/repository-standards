#!/usr/bin/env python3
"""Acquire and verify inventory ZIPs into a private ledger; no maintenance authority."""

import argparse
import json
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from inventory_coverage import CoverageError, _matches, _time, gh_get, gh_read, observe
from inventory_snapshot_ledger import MAX_ARCHIVE, SnapshotError, inspect_snapshot, record_snapshot, snapshot_history


# Reviewed component Git blobs, not a complete execution dependency closure.
# Metadata-only ingestion supports both reviewed producer generations without
# claiming signature verification. The signed consumer permits only the latter.
LEGACY_WORKFLOW_SHA = '45ff955b20a525265859f8d83c2694c681aa7970'
SIGNED_WORKFLOW_SHA = '055b592a37855995789daeb528558b1ba2732053'
PRODUCER_PINS = {
    '.github/workflows/pr-integration-plan.yml': (LEGACY_WORKFLOW_SHA, SIGNED_WORKFLOW_SHA),
    'scripts/pr_integration_plan.py': '27a07585bd9fcea7e7665154285a973b78ffa24e',
    'tests/test_pr_integration_plan.py': 'e8fe87cdbfae7e1fdeeffbb76e0b677860b60124',
}
STATES = ('inserted', 'unchanged', 'download_unavailable', 'archive_rejected',
          'producer_unverified', 'metadata_changed', 'metadata_unavailable',
          'snapshot_conflict', 'storage_failed')
RUN_FIELDS = ('id', 'run_attempt', 'workflow_id', 'path', 'event', 'head_branch',
              'head_sha', 'status', 'conclusion', 'created_at', 'run_started_at', 'updated_at')
ARTIFACT_FIELDS = ('id', 'name', 'expired', 'size_in_bytes', 'digest', 'created_at', 'workflow_run')


def _producer_pinned(get, repository, revision, pins):
    for path, expected in pins.items():
        approved = (expected,) if isinstance(expected, str) else expected
        source = get(f'repos/{repository}/contents/{path}', {'ref': revision})
        if (not isinstance(source, dict) or source.get('type') != 'file'
                or source.get('path') != path or source.get('sha') not in approved):
            return False
    return True


def _unchanged(run, artifact, refreshed_run, refreshed_artifact):
    if not isinstance(refreshed_run, dict) or not isinstance(refreshed_artifact, dict):
        return False
    if any(run.get(k) != refreshed_run.get(k) for k in RUN_FIELDS):
        return False
    for key, fields in (('repository', ('id', 'full_name')), ('head_repository', ('id',))):
        before, after = run.get(key), refreshed_run.get(key)
        if not isinstance(after, dict) or any(before.get(k) != after.get(k) for k in fields):
            return False
    return all(artifact.get(k) == refreshed_artifact.get(k) for k in ARTIFACT_FIELDS)


def ingest(get, download, db, *, repository, repository_id, workflow_id, start, end,
           producer_pins=PRODUCER_PINS):
    """Commit each valid snapshot; partial failure and exact duplicates stay explicit.

    get/download are independently trusted provider adapters. Never publish the
    private candidates, archive bytes or SQLite store. This verifies consistency
    against observed provider metadata, not producer signatures or full history.
    """
    if (not isinstance(producer_pins, dict) or set(producer_pins) != set(PRODUCER_PINS)
            or any(not (_matches(value, r'[0-9a-f]{40}') or
                        isinstance(value, tuple) and 1 <= len(value) <= 2 and
                        all(_matches(pin, r'[0-9a-f]{40}') for pin in value))
                   for value in producer_pins.values())):
        raise CoverageError('invalid_producer_pins')
    coverage, candidates = observe(get, repository=repository, repository_id=repository_id,
                                   workflow_id=workflow_id, start=start, end=end)
    counts = dict.fromkeys(STATES, 0)
    counts.update(eligible=len(candidates), downloaded=0, verified=0)
    pin_cache = {}
    prefix = f'repos/{repository}/actions'
    for run, artifact in candidates:
        revision = run['head_sha']
        try:
            if revision not in pin_cache:
                pin_cache[revision] = _producer_pinned(get, repository, revision, producer_pins)
            if not pin_cache[revision]:
                counts['producer_unverified'] += 1
                continue
        except CoverageError:
            counts['producer_unverified'] += 1
            continue
        try:
            raw = download(f"{prefix}/artifacts/{artifact['id']}/zip", MAX_ARCHIVE)
        except CoverageError:
            counts['download_unavailable'] += 1
            continue
        counts['downloaded'] += 1
        context = dict(run=run, artifact=artifact, repository=repository, repository_id=repository_id)
        try:
            inspect_snapshot(raw, **context)
        except SnapshotError:
            counts['archive_rejected'] += 1
            continue
        try:
            refreshed_run = get(f"{prefix}/runs/{run['id']}", {})
            refreshed_artifact = get(f"{prefix}/artifacts/{artifact['id']}", {})
        except CoverageError:
            counts['metadata_unavailable'] += 1
            continue
        if not _unchanged(run, artifact, refreshed_run, refreshed_artifact):
            counts['metadata_changed'] += 1
            continue
        try:
            inspect_snapshot(raw, run=refreshed_run, artifact=refreshed_artifact,
                             repository=repository, repository_id=repository_id)
        except SnapshotError:
            counts['metadata_changed'] += 1
            continue
        counts['verified'] += 1
        try:
            result = record_snapshot(db, raw, **context)
            counts['inserted' if result['inserted'] else 'unchanged'] += 1
        except SnapshotError as error:
            # The ledger sanitizes SQLite failures; a distinct conflicting
            # logical identity is never counted as an unchanged snapshot.
            key = 'snapshot_conflict' if str(error) == 'conflicting_snapshot_identity' else 'storage_failed'
            counts[key] += 1
    recorded = counts['inserted'] + counts['unchanged']
    return {'schema_version': 1, 'coverage': coverage, 'ingestion': counts,
            'all_eligible_archives_verified': bool(candidates) and counts['verified'] == len(candidates),
            'all_target_snapshots_recorded': bool(coverage['target_runs']) and recorded == coverage['target_runs'],
            'attestation_verified': False, 'production_persistence_verified': False,
            'historical_attempts_complete': False, 'write_authorized': False}


def canary(get, download, *, ingester=ingest, **context):
    """Qualify private file lifecycle within one runner, then delete its private data."""
    from inventory_private_store import StoreError, backup_store, open_store, restore_store

    with tempfile.TemporaryDirectory(prefix='inventory-canary-') as temporary:
        root = Path(temporary).resolve(strict=True)
        live, backups, restored = (root / name for name in ('live', 'backups', 'restored'))
        for directory in (live, backups, restored):
            directory.mkdir(mode=0o700)
        report = None
        recovery = {'reopen_verified': False, 'backup_restore_verified': False,
                    'snapshots': None, 'scope': 'ephemeral_runner'}
        try:
            with open_store(live) as db:
                report = ingester(get, download, db, **context)
                expected = snapshot_history(db, repository_id=context['repository_id'])
                recovery['snapshots'] = len(expected)
                receipt = backup_store(db, backups)
            with open_store(live) as db:
                if snapshot_history(db, repository_id=context['repository_id']) != expected:
                    raise StoreError('reopen_mismatch')
                recovery['reopen_verified'] = True
            restore_store(backups / 'inventory-backup.sqlite', restored, receipt['sha256'])
            with open_store(restored) as db:
                if snapshot_history(db, repository_id=context['repository_id']) != expected:
                    raise StoreError('restore_mismatch')
                recovery['backup_restore_verified'] = True
        except (StoreError, SnapshotError, OSError):
            if report is None:
                raise
            recovery['reason'] = 'local_recovery_failed'
        report['local_recovery'] = recovery
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--workflow-id', required=True, type=int)
    parser.add_argument('--start')
    parser.add_argument('--end')
    args = parser.parse_args(argv)
    from inventory_private_store import StoreError

    now = datetime.now(UTC).replace(microsecond=0)
    try:
        if (args.start is None) != (args.end is None):
            raise CoverageError('invalid_window')
        start = args.start or (now - timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
        end = args.end or now.strftime('%Y-%m-%dT%H:%M:%SZ')
        if _time(end) > now:
            raise CoverageError('future_window')
        result = canary(gh_get, lambda path, limit: gh_read(path, {}, limit),
                        repository=args.repository, repository_id=args.repository_id,
                        workflow_id=args.workflow_id, start=start, end=end)
    except (CoverageError, SnapshotError, StoreError, OSError):
        print(json.dumps({'schema_version': 1, 'collection_completed': False,
                          'reason': 'ingestion_canary_failed', 'attestation_verified': False,
                          'production_persistence_verified': False, 'write_authorized': False}))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if (result['all_target_snapshots_recorded']
                 and result['local_recovery']['backup_restore_verified']) else 2


if __name__ == '__main__':
    raise SystemExit(main())
