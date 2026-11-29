"""Bind read-only PR inventory archives to provider metadata and retain aggregate snapshots.

The caller supplies independently retrieved, trusted API metadata. Consistency
is not a producer attestation, evidence of repair outcomes or write authority.
Use a private, dedicated SQLite connection; no network or GitHub mutations.
"""

import hashlib
import io
import json
import re
import sqlite3
import zipfile
import zlib
from collections import Counter
from datetime import datetime


MAX_ARCHIVE = 256 * 1024
MAX_JSON = 128 * 1024
MAX_HISTORY = 1000
WORKFLOW = '.github/workflows/pr-integration-plan.yml'
DISPOSITIONS = ('hold', 'wait', 'inspect_conflict', 'inspect_base_update',
                'inspect_checks', 'inspect_merge_candidate')


class SnapshotError(ValueError):
    """Fixed rejection reason, never archive or metadata contents."""


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def _utc(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)', value):
        raise SnapshotError('invalid_utc_timestamp')
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise SnapshotError('invalid_utc_timestamp') from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SnapshotError('duplicate_json_key')
        result[key] = value
    return result


def _constant(_):
    raise SnapshotError('nonfinite_json_constant')


def _read(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if (len(entries) != 1 or entries[0].filename != 'pr-integration-plan.json'
                    or entries[0].is_dir() or entries[0].flag_bits & 1
                    or not 0 < entries[0].file_size <= MAX_JSON
                    or entries[0].compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise SnapshotError('invalid_archive_inventory')
            with archive.open(entries[0]) as stream:
                content = stream.read(MAX_JSON + 1)
            if len(content) > MAX_JSON or len(content) != entries[0].file_size:
                raise SnapshotError('invalid_archive_size')
        return json.loads(content.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_constant)
    except SnapshotError:
        raise
    except (ValueError, OSError, RuntimeError, EOFError, zipfile.BadZipFile, RecursionError, zlib.error):
        raise SnapshotError('invalid_archive') from None


def _metadata(raw, run, artifact, repository, repository_id):
    if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ARCHIVE
            or not _id(repository_id) or not isinstance(repository, str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository)
            or not isinstance(run, dict) or not isinstance(artifact, dict)):
        raise SnapshotError('invalid_context')
    rid, attempt, rev = run.get('id'), run.get('run_attempt'), run.get('head_sha')
    repo, head_repo = run.get('repository'), run.get('head_repository')
    if (not _id(rid) or not _id(attempt) or not _sha(rev)
            or run.get('path') != WORKFLOW or run.get('event') not in ('push', 'schedule', 'workflow_dispatch')
            or run.get('head_branch') != 'main' or run.get('status') != 'completed'
            or run.get('conclusion') != 'success' or not isinstance(repo, dict)
            or not isinstance(head_repo, dict) or not _id(repo.get('id')) or not _id(head_repo.get('id'))
            or repo['id'] != repository_id or head_repo['id'] != repository_id
            or repo.get('full_name') != repository):
        raise SnapshotError('invalid_run_identity')
    arun = artifact.get('workflow_run')
    if (not _id(artifact.get('id')) or artifact.get('name') != f'pr-integration-plan-{rid}-{attempt}'
            or artifact.get('expired') is not False or type(artifact.get('size_in_bytes')) is not int
            or artifact['size_in_bytes'] != len(raw) or not isinstance(arun, dict)
            or any(not _id(arun.get(k)) for k in ('id', 'repository_id', 'head_repository_id'))
            or arun['id'] != rid or arun['repository_id'] != repository_id
            or arun['head_repository_id'] != repository_id or arun.get('head_branch') != 'main'
            or arun.get('head_sha') != rev):
        raise SnapshotError('invalid_artifact_identity')
    digest = hashlib.sha256(raw).hexdigest()
    if artifact.get('digest') != 'sha256:' + digest:
        raise SnapshotError('archive_digest_mismatch')
    started, uploaded, finished = (_utc(run.get('run_started_at')), _utc(artifact.get('created_at')),
                                  _utc(run.get('updated_at')))
    if not started <= uploaded <= finished:
        raise SnapshotError('invalid_run_window')
    return rid, attempt, rev, digest, started, uploaded


def inspect_snapshot(raw, *, run, artifact, repository, repository_id):
    """Check a bounded archive against separately acquired run/artifact metadata."""
    rid, attempt, rev, digest, started, uploaded = _metadata(raw, run, artifact, repository, repository_id)
    data = _read(raw)
    if (not isinstance(data, dict) or set(data) != {'schema_version', 'mode', 'write_authorized',
            'repository', 'scanner_revision', 'observed_at', 'pull_requests'}
            or type(data['schema_version']) is not int or data['schema_version'] != 1
            or data['mode'] != 'plan_only' or data['write_authorized'] is not False
            or data['repository'] != repository or data['scanner_revision'] != rev):
        raise SnapshotError('invalid_payload_identity')
    observed = _utc(data['observed_at'])
    # Provider timestamps have second precision; permit only the upload second.
    if not started <= observed or observed.replace(microsecond=0) > uploaded:
        raise SnapshotError('outside_run_window')
    prs = data['pull_requests']
    if not isinstance(prs, list) or len(prs) > 100:
        raise SnapshotError('invalid_inventory_size')
    seen, counts = set(), Counter()
    for pr in prs:
        if (not isinstance(pr, dict) or set(pr) != {'number', 'base_sha', 'head_sha', 'disposition'}
                or not _id(pr['number']) or pr['number'] in seen or not _sha(pr['base_sha'])
                or not _sha(pr['head_sha']) or pr['disposition'] not in DISPOSITIONS):
            raise SnapshotError('invalid_pr_observation')
        seen.add(pr['number'])
        counts[pr['disposition']] += 1
    return {'repository_id': repository_id, 'run_id': rid, 'attempt': attempt,
            'artifact_id': artifact['id'], 'archive_sha256': digest, 'scanner_revision': rev,
            'observed_at': observed.isoformat(timespec='microseconds'), 'pr_count': len(prs),
            'counts': {name: counts[name] for name in DISPOSITIONS},
            'metadata_consistency_verified': True, 'attestation_verified': False, 'write_authorized': False}


CREATE = '''CREATE TABLE IF NOT EXISTS inventory_snapshots (
    repository_id INTEGER NOT NULL, run_id INTEGER NOT NULL, attempt INTEGER NOT NULL,
    artifact_id INTEGER NOT NULL UNIQUE, archive_sha256 TEXT NOT NULL UNIQUE,
    scanner_revision TEXT NOT NULL, observed_at TEXT NOT NULL, pr_count INTEGER NOT NULL,
    counts_json TEXT NOT NULL, PRIMARY KEY (repository_id, run_id, attempt),
    UNIQUE (repository_id, scanner_revision, observed_at))'''


def record_snapshot(db, raw, **context):
    """Append one snapshot atomically; conflicting identity/digest reuse is rejected."""
    snapshot = inspect_snapshot(raw, **context)
    if db.in_transaction:
        raise SnapshotError('dedicated_transaction_required')
    keys = ('repository_id', 'run_id', 'attempt', 'artifact_id', 'archive_sha256',
            'scanner_revision', 'observed_at', 'pr_count')
    row = tuple(snapshot[k] for k in keys) + (json.dumps(snapshot['counts'], sort_keys=True),)
    try:
        db.execute('BEGIN IMMEDIATE')
        db.execute(CREATE)
        existing = db.execute('SELECT * FROM inventory_snapshots WHERE repository_id=? AND run_id=? AND attempt=?',
                              row[:3]).fetchone()
        if existing is not None:
            if tuple(existing) != row:
                raise SnapshotError('conflicting_snapshot_identity')
            inserted = False
        else:
            db.execute('INSERT INTO inventory_snapshots VALUES (?,?,?,?,?,?,?,?,?)', row)
            inserted = True
        db.execute('COMMIT')
    except SnapshotError:
        if db.in_transaction:
            db.execute('ROLLBACK')
        raise
    except sqlite3.Error:
        if db.in_transaction:
            db.execute('ROLLBACK')
        raise SnapshotError('snapshot_storage_failure') from None
    return {**snapshot, 'inserted': inserted}


def snapshot_history(db, *, repository_id):
    """Return aggregate snapshots, not unique PR outcomes or cumulative counts."""
    if not _id(repository_id):
        raise SnapshotError('invalid_repository_identity')
    try:
        rows = db.execute('SELECT observed_at, pr_count, counts_json FROM inventory_snapshots '
                          'WHERE repository_id=? ORDER BY observed_at, run_id, attempt LIMIT ?',
                          (repository_id, MAX_HISTORY + 1)).fetchall()
    except sqlite3.Error:
        raise SnapshotError('snapshot_storage_failure') from None
    if len(rows) > MAX_HISTORY:
        raise SnapshotError('history_budget_exceeded')
    return [{'observed_at': timestamp, 'pr_count': count, 'counts': json.loads(counts)}
            for timestamp, count, counts in rows]
