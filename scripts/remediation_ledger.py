"""Persistent advisory reservations; never an operation executor or writer grant."""

import sqlite3
from contextlib import closing
from pathlib import Path
import re

from merge_conflict_controller import ControllerError, operation_key

from remediation_plan_contract import MAX_PATHS, PlanError, inspect_plan, path_inventory, sha, timestamp


# ponytail: one local SQLite database and a short write transaction; no distributed lease.
# Trusted caller owns the private database path and independently binds the numeric
# repository ID to the validated repository identity. No automatic expiry/release.
def record_plan(database, plan, *, repository_id, **context):
    if type(repository_id) is not int or not 0 < repository_id < 2**63:
        raise PlanError('invalid_repository_id')
    checked = inspect_plan(plan, **context, seen_keys=set())
    additions = {row['path']: row['blob'] for row in plan['additions']}
    try:
        with closing(sqlite3.connect(database, timeout=1)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS reservations (
                repository_id INTEGER NOT NULL, path TEXT NOT NULL COLLATE NOCASE,
                blob TEXT NOT NULL, plan_digest TEXT NOT NULL,
                PRIMARY KEY (repository_id, path))''')
            _recovery_schema(db)
            if any(row[5] is None for row in _recovery_rows(db, repository_id)):
                raise PlanError('recovery_reservation_active')
            rows = db.execute('SELECT path, blob FROM reservations WHERE repository_id = ? LIMIT ?',
                              (repository_id, MAX_PATHS + 1)).fetchall()
            path_inventory([path for path, _ in rows])
            if any(not sha(blob) for _, blob in rows):
                raise PlanError('invalid_ledger_record')
            recorded = dict(rows)
            duplicates = set(additions) & set(recorded)
            if any(recorded[path] != additions[path] for path in duplicates):
                raise PlanError('operation_conflict')
            new_paths = sorted(set(additions) - duplicates)
            path_inventory([*recorded, *new_paths])
            if duplicates and new_paths:
                raise PlanError('partial_overlap')
            if new_paths:
                db.executemany('INSERT INTO reservations VALUES (?, ?, ?, ?)',
                               [(repository_id, path, additions[path], checked['idempotency_key'])
                                for path in new_paths])
    except (sqlite3.Error, OSError, OverflowError):
        raise PlanError('ledger_unavailable') from None
    return {**checked, 'disposition': 'recorded' if new_paths else 'already_recorded',
            'operation_executed': False, 'write_authorized': False}


# The original additive reservations and recovery reservations use the same
# database and BEGIN IMMEDIATE boundary. Old binaries do not participate in
# the new exclusion protocol. All clients must be upgraded before qualification.
RECOVERY_FIELDS = frozenset(('repository_id', 'head_repository_id', 'number',
                             'head_sha', 'base_sha', 'base_ref'))
CLAIMANTS = frozenset(('primary', 'standby', 'consumer'))
MAX_RECOVERY_HISTORY = 10000


def _digest(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _positive(value):
    return type(value) is int and 0 < value < 2**63


def _recovery_key(snapshot, policy_digest):
    if (type(snapshot) is not dict or set(snapshot) != RECOVERY_FIELDS
            or not _positive(snapshot['repository_id'])
            or not _positive(snapshot['head_repository_id'])
            or snapshot['head_repository_id'] != snapshot['repository_id']
            or not all(sha(snapshot[k]) for k in ('head_sha', 'base_sha'))
            or not _digest(policy_digest)):
        raise PlanError('invalid_recovery_identity')
    number, ref = snapshot['number'], snapshot['base_ref']
    if (type(ref) is not str or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}', ref) is None
            or '..' in ref or '//' in ref or ref.endswith(('/', '.'))
            or (number is None and snapshot['head_sha'] != snapshot['base_sha'])
            or (number is not None and not _positive(number))):
        raise PlanError('invalid_recovery_identity')
    return operation_key(snapshot, policy_digest)


def _recovery_schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS recovery_claims (
        fence INTEGER PRIMARY KEY AUTOINCREMENT,
        repository_id INTEGER NOT NULL,
        operation_key TEXT NOT NULL UNIQUE,
        claimant TEXT NOT NULL,
        evidence_digest TEXT NOT NULL,
        created_at TEXT NOT NULL,
        retired_at TEXT,
        closure_digest TEXT UNIQUE,
        closure_observer TEXT,
        CHECK ((retired_at IS NULL AND closure_digest IS NULL AND closure_observer IS NULL)
            OR (retired_at IS NOT NULL AND closure_digest IS NOT NULL AND closure_observer IS NOT NULL))
        )''')
    db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS one_active_recovery
                  ON recovery_claims(repository_id) WHERE retired_at IS NULL''')


def _recovery_rows(db, repository_id):
    rows = db.execute('''SELECT fence, operation_key, claimant, evidence_digest,
                                created_at, retired_at, closure_digest, closure_observer
                         FROM recovery_claims WHERE repository_id = ?
                         ORDER BY fence LIMIT ?''',
                      (repository_id, MAX_RECOVERY_HISTORY + 1)).fetchall()
    if len(rows) > MAX_RECOVERY_HISTORY:
        raise PlanError('recovery_history_budget')
    active = 0
    for fence, key, claimant, evidence, created, retired, closure, observer in rows:
        if (not _positive(fence) or not _digest(key) or claimant not in CLAIMANTS
                or not _digest(evidence)):
            raise PlanError('invalid_recovery_ledger')
        start = timestamp(created)
        if retired is None:
            active += 1
            if closure is not None or observer is not None:
                raise PlanError('invalid_recovery_ledger')
        elif (not _digest(closure) or closure == evidence or observer != 'independent-verifier'
              or timestamp(retired) < start):
            raise PlanError('invalid_recovery_ledger')
    if active > 1:
        raise PlanError('invalid_recovery_ledger')
    return rows


def _report(disposition='held', *, reason='recovery_unavailable', key=None, row=None):
    return {'schema_version': 1, 'scope': 'synthetic', 'disposition': disposition,
            'reason': reason, 'operation_key': key,
            'fence': row[0] if row is not None else None,
            'claimant': row[2] if row is not None else None,
            'evidence_authenticated': False, 'execution_authorized': False,
            'inference_authorized': False, 'write_authorized': False,
            'merge_authorized': False}


def _context(snapshot, policy_digest, claimant, now, scope, fresh=None, *, require_fresh=False):
    if scope != 'synthetic' or type(claimant) is not str or claimant not in CLAIMANTS:
        raise PlanError('invalid_recovery_context')
    key = _recovery_key(snapshot, policy_digest)
    if require_fresh and _recovery_key(fresh, policy_digest) != key:
        raise PlanError('stale_recovery_identity')
    return key, timestamp(now)


def _existing_database(database, *, readonly=False):
    # The caller owns the private database directory; never create a database
    # for a check/retirement and never treat absence as an empty valid claim.
    path = Path(database).absolute()
    return sqlite3.connect(path.as_uri() + ('?mode=ro' if readonly else '?mode=rw'),
                           uri=True, timeout=1)


def _additive_active(db, repository_id):
    return db.execute('SELECT 1 FROM reservations WHERE repository_id = ? LIMIT 1',
                      (repository_id,)).fetchone() is not None


def reserve_recovery(database, *, snapshot, fresh, policy_digest, evidence_digest,
                     claimant, now, scope):
    """Record at most one repository-wide advisory claim, not an executable lease.

    Explicit retirement is required; elapsed time or a restarted process never
    grants a takeover. An identical replay returns the original fence only.
    """
    try:
        key, clock = _context(snapshot, policy_digest, claimant, now, scope, fresh,
                              require_fresh=True)
        if not _digest(evidence_digest):
            raise PlanError('invalid_recovery_evidence')
        repo = snapshot['repository_id']
        with closing(sqlite3.connect(database, timeout=1)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS reservations (
                repository_id INTEGER NOT NULL, path TEXT NOT NULL COLLATE NOCASE,
                blob TEXT NOT NULL, plan_digest TEXT NOT NULL,
                PRIMARY KEY (repository_id, path))''')
            _recovery_schema(db)
            rows = _recovery_rows(db, repo)
            if _additive_active(db, repo):
                return _report(reason='additive_reservation_present')
            for row in rows:
                if clock < timestamp(row[5] or row[4]):
                    return _report(reason='clock_regressed')
                if row[1] == key:
                    if (row[5] is None and row[2] == claimant and row[3] == evidence_digest):
                        return _report('already_reserved', reason='identical_replay', key=key, row=row)
                    return _report(reason='operation_already_claimed_or_retired')
            if any(row[5] is None for row in rows):
                return _report(reason='recovery_reservation_active')
            if len(rows) >= MAX_RECOVERY_HISTORY:
                return _report(reason='recovery_history_budget')
            cursor = db.execute('''INSERT INTO recovery_claims
                (repository_id, operation_key, claimant, evidence_digest, created_at)
                VALUES (?, ?, ?, ?, ?)''', (repo, key, claimant, evidence_digest, now))
            return _report('reserved', reason='advisory_only', key=key,
                           row=(cursor.lastrowid, key, claimant))
    except (PlanError, ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError):
        return _report()


def _find_claim(db, repo, key, claimant, fence, clock):
    if not _positive(fence):
        raise PlanError('invalid_fence')
    rows = _recovery_rows(db, repo)
    row = next((r for r in rows if r[0] == fence and r[1] == key and r[2] == claimant), None)
    if row is None or clock < timestamp(row[5] or row[4]):
        raise PlanError('claim_not_current')
    if _additive_active(db, repo):
        raise PlanError('additive_reservation_present')
    return row


def check_recovery(database, *, snapshot, fresh, policy_digest, claimant, fence, now, scope):
    """Observe the exact current local claim. This is not a provider-side fence."""
    try:
        key, clock = _context(snapshot, policy_digest, claimant, now, scope, fresh,
                              require_fresh=True)
        with closing(_existing_database(database, readonly=True)) as db, db:
            db.execute('BEGIN')
            row = _find_claim(db, snapshot['repository_id'], key, claimant, fence, clock)
            if row[5] is not None:
                return _report(reason='claim_retired')
            return _report('current_advisory_claim', reason='advisory_only', key=key, row=row)
    except (PlanError, ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError):
        return _report()


def retire_recovery(database, *, snapshot, policy_digest, claimant, fence,
                    closure_digest, closure_verified, closure_observer, now, scope):
    """Retain a closure record; never automatically release or reset an operation.

    The independent observer and verification values are unauthenticated
    synthetic inputs. A future live executor needs independently authenticated
    terminal evidence and provider-side non-overwrite/transaction acceptance.
    """
    try:
        key, clock = _context(snapshot, policy_digest, claimant, now, scope)
        if (closure_verified is not True or not _digest(closure_digest)
                or closure_observer != 'independent-verifier'):
            return _report(reason='closure_unverified')
        with closing(_existing_database(database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = _find_claim(db, snapshot['repository_id'], key, claimant, fence, clock)
            if closure_digest == row[3]:
                return _report(reason='closure_not_independent')
            if row[5] is not None:
                if row[6:8] == (closure_digest, closure_observer):
                    return _report('already_retired', reason='identical_closure', key=key, row=row)
                return _report(reason='closure_conflict')
            db.execute('''UPDATE recovery_claims
                          SET retired_at = ?, closure_digest = ?, closure_observer = ?
                          WHERE fence = ? AND retired_at IS NULL''',
                       (now, closure_digest, closure_observer, fence))
            return _report('retired', reason='fixture_closure_recorded', key=key, row=row)
    except (PlanError, ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError):
        return _report()
