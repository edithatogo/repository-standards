"""Persistent advisory reservations; never an operation executor or writer grant."""

from functools import wraps
import json
import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
import re

from merge_conflict_controller import ControllerError, digest, operation_key

from remediation_plan_contract import MAX_PATHS, PlanError, inspect_plan, path_inventory, sha, timestamp


class HostedLedger:
    """Explicit backend selection. A path never falls through to a hosted store."""

    def issue(self, operation, arguments):
        raise NotImplementedError

    def delivery(self, arguments):
        raise NotImplementedError


def _hosted_only(repository_id):
    from maintenance_capabilities import load
    # Pausing dispatch must not transfer existing claims back to local clients.
    targets = load("profiles/maintenance-rollout.json")["targets"]
    return any(t["repository_id"] == repository_id for t in targets)


def _route_issue(operation):
    @wraps(operation)
    def route(database, **arguments):
        if isinstance(database, HostedLedger):
            return database.issue(operation.__name__, arguments)
        if operation.__name__ != "get_issue" and _hosted_only(arguments.get("repository_id")):
            return _issue_report(reason="hosted_ownership")
        return operation(database, **arguments)
    return route


DELIVERY_STATES = {"claimed": {"intent"}, "intent": {"branch"}, "branch": {"pr_intent"},
                   "pr_intent": {"published"}, "published": {"merge_intent", "retired"},
                   "merge_intent": {"retired"}}


def delivery_transition(database, **arguments):
    """Persist an F03 reservation/intent. Only a fresh CAS may perform a side effect."""
    if not isinstance(database, HostedLedger):
        raise PlanError("hosted_ledger_required")
    return database.delivery(arguments)


def reduce_delivery(current, *, repository_id, operation_key, claimant, fence, expected_version,
                    state, evidence_digest, publication=None):
    if (not _positive(repository_id) or not _digest(operation_key) or not _digest(evidence_digest)
            or claimant != "f03-hosted" or not _positive(fence) or type(expected_version) is not int):
        raise PlanError("invalid_delivery_claim")
    identity = dict(repository_id=repository_id, operation_key=operation_key, claimant=claimant, fence=fence)
    if not current:
        if expected_version != 0 or state != "claimed":
            raise PlanError("claim_required")
    elif (any(current[k] != v for k, v in identity.items()) or current["version"] != expected_version
          or state not in DELIVERY_STATES.get(current["state"], ())):
        raise PlanError("stale_delivery_claim")
    if state == "published":
        if (not isinstance(publication, dict) or set(publication) != {
                "operation_key", "repository_id", "head", "tree", "number", "installation_id", "author_id"}
                or publication["repository_id"] != repository_id or publication["operation_key"] != operation_key
                or not all(_positive(publication[f]) for f in ("number", "installation_id", "author_id"))
                or not sha(publication["head"]) or not sha(publication["tree"]) or digest(publication) != evidence_digest):
            raise PlanError("invalid_publication")
    elif publication is not None:
        raise PlanError("unexpected_publication")
    elif state == "merge_intent":
        publication = current["publication"]
    return {**identity, "version": expected_version + 1, "state": state,
            "evidence_digest": evidence_digest, "publication": publication}


# ponytail: one local SQLite database and a short write transaction; no distributed lease.
# Trusted caller owns the private database path and independently binds the numeric
# repository ID to the validated repository identity. No automatic expiry/release.
def record_plan(database, plan, *, repository_id, **context):
    if type(repository_id) is not int or not 0 < repository_id < 2**63:
        raise PlanError('invalid_repository_id')
    if _hosted_only(repository_id):
        raise PlanError("hosted_ownership")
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
            if _issue_active(db, repository_id):
                raise PlanError('issue_reservation_active')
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
    # Additive schema: preserve all existing native recovery columns.
    db.execute('''CREATE TABLE IF NOT EXISTS recovery_dispatches (
        fence INTEGER PRIMARY KEY NOT NULL REFERENCES recovery_claims(fence),
        candidate_tree TEXT NOT NULL, profile_digest TEXT NOT NULL,
        dispatch_digest TEXT NOT NULL UNIQUE, consumed_at TEXT NOT NULL,
        finished_at TEXT, outcome_digest TEXT UNIQUE, outcome_kind TEXT, outcome_observer TEXT,
        CHECK ((finished_at IS NULL AND outcome_digest IS NULL AND outcome_kind IS NULL
                 AND outcome_observer IS NULL)
            OR (finished_at IS NOT NULL AND outcome_digest IS NOT NULL
                AND outcome_kind IN ('completed', 'failed', 'not_started')
                AND outcome_observer IS NOT NULL))
        )''')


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
        if _hosted_only(repo):
            raise PlanError("hosted_ownership")
        with closing(sqlite3.connect(database, timeout=1)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS reservations (
                repository_id INTEGER NOT NULL, path TEXT NOT NULL COLLATE NOCASE,
                blob TEXT NOT NULL, plan_digest TEXT NOT NULL,
                PRIMARY KEY (repository_id, path))''')
            _recovery_schema(db)
            rows = _recovery_rows(db, repo)
            if _issue_active(db, repo):
                return _report(reason='issue_reservation_active')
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
    if _hosted_only(repo):
        raise PlanError("hosted_ownership")
    if not _positive(fence):
        raise PlanError('invalid_fence')
    rows = _recovery_rows(db, repo)
    row = next((r for r in rows if r[0] == fence and r[1] == key and r[2] == claimant), None)
    if row is None or clock < timestamp(row[5] or row[4]):
        raise PlanError('claim_not_current')
    if _additive_active(db, repo):
        raise PlanError('additive_reservation_present')
    if _issue_active(db, repo):
        raise PlanError('issue_reservation_active')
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


DISPATCH_TERMINALS = frozenset(('completed', 'failed', 'not_started'))


def _dispatch_identity(row, candidate_tree, profile_digest, consumed_at):
    if (not sha(candidate_tree) or candidate_tree == '0' * 40
            or not _digest(profile_digest)):
        raise PlanError('invalid_dispatch_identity')
    timestamp(consumed_at)
    return digest({'schema_version': 1, 'scope': 'synthetic_recovery_dispatch',
                   'fence': row[0], 'operation_key': row[1], 'claimant': row[2],
                   'reservation_evidence_sha256': row[3], 'candidate_tree': candidate_tree,
                   'profile_sha256': profile_digest, 'consumed_at': consumed_at})


def _dispatch_row(db, claim):
    """Read and validate the exact retained attempt, not an execution receipt."""
    attempt = db.execute('''SELECT candidate_tree, profile_digest, dispatch_digest,
                                   consumed_at, finished_at, outcome_digest, outcome_kind,
                                   outcome_observer FROM recovery_dispatches WHERE fence = ?''',
                         (claim[0],)).fetchone()
    if attempt is None:
        return None
    tree, profile, key, consumed, finished, outcome, kind, observer = attempt
    if (key != _dispatch_identity(claim, tree, profile, consumed)
            or timestamp(consumed) < timestamp(claim[4])):
        raise PlanError('invalid_dispatch_record')
    if finished is None:
        if any(value is not None for value in (outcome, kind, observer)) or claim[5] is not None:
            raise PlanError('invalid_dispatch_record')
    elif (timestamp(finished) < timestamp(consumed) or not _digest(outcome)
          or outcome in (key, claim[3]) or kind not in DISPATCH_TERMINALS
          or observer != 'independent-verifier'
          or (claim[5] is not None and (timestamp(claim[5]) < timestamp(finished)
                                        or claim[6:8] != (outcome, observer)))):
        raise PlanError('invalid_dispatch_record')
    return attempt


def _dispatch_report(disposition='held', *, reason='dispatch_unavailable', claim=None,
                     key=None, dispatch=None, consumed=False):
    return {**_report(disposition, reason=reason, key=key, row=claim),
            'dispatch_digest': dispatch, 'dispatch_consumed': consumed,
            'retry_authorized': False, 'dispatch_executed': False}


def consume_recovery_dispatch(database, *, snapshot, fresh, policy_digest, claimant, fence,
                              candidate_tree, profile_digest, now, scope):
    """Persist one fixture attempt before hypothetical execution; no execution grant.

    Uses the same private ledger and repository-wide claim. Reopening the
    database or changing the proposed candidate/profile cannot replenish the slot.
    The caller's evidence, candidate and clock are not independently authenticated.
    """
    try:
        key, clock = _context(snapshot, policy_digest, claimant, now, scope, fresh,
                              require_fresh=True)
        with closing(_existing_database(database)) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            claim = _find_claim(db, snapshot['repository_id'], key, claimant, fence, clock)
            if claim[5] is not None:
                return _dispatch_report(reason='claim_retired')
            if _dispatch_row(db, claim) is not None:
                return _dispatch_report(reason='dispatch_already_consumed')
            dispatch = _dispatch_identity(claim, candidate_tree, profile_digest, now)
            db.execute('''INSERT INTO recovery_dispatches
                (fence, candidate_tree, profile_digest, dispatch_digest, consumed_at)
                VALUES (?, ?, ?, ?, ?)''', (fence, candidate_tree, profile_digest, dispatch, now))
            _dispatch_row(db, claim)
        # No positive result is returned until commit succeeds.
        return _dispatch_report('dispatch_consumed_fixture', reason='advisory_only',
                                claim=claim, key=key, dispatch=dispatch, consumed=True)
    except (PlanError, ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError):
        return _dispatch_report()


def record_recovery_dispatch_outcome(database, *, snapshot, policy_digest, claimant, fence,
                                     dispatch_digest, outcome_digest, outcome_kind,
                                     closure_verified, closure_observer, now, scope):
    """Record a terminal synthetic observation, without releasing the fence.

    An unknown or lost result is not terminal evidence and must remain held.
    Verified closure is a fixture assertion, never operational authorization.
    """
    try:
        key, clock = _context(snapshot, policy_digest, claimant, now, scope)
        if (not _digest(dispatch_digest) or not _digest(outcome_digest)
                or type(outcome_kind) is not str or outcome_kind not in DISPATCH_TERMINALS
                or closure_verified is not True or closure_observer != 'independent-verifier'):
            return _dispatch_report(reason='dispatch_outcome_unverified')
        with closing(_existing_database(database)) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            claim = _find_claim(db, snapshot['repository_id'], key, claimant, fence, clock)
            attempt = _dispatch_row(db, claim)
            if (claim[5] is not None or attempt is None or attempt[2] != dispatch_digest
                    or outcome_digest in (claim[3], dispatch_digest)
                    or clock < timestamp(attempt[4] or attempt[3])):
                return _dispatch_report(reason='dispatch_outcome_identity')
            if attempt[4] is not None:
                if attempt[5:8] != (outcome_digest, outcome_kind, closure_observer):
                    return _dispatch_report(reason='dispatch_outcome_conflict')
                return _dispatch_report('dispatch_outcome_already_recorded', reason='identical_outcome',
                                        claim=claim, key=key, dispatch=dispatch_digest)
            changed = db.execute('''UPDATE recovery_dispatches
                SET finished_at = ?, outcome_digest = ?, outcome_kind = ?, outcome_observer = ?
                WHERE fence = ? AND finished_at IS NULL''',
                (now, outcome_digest, outcome_kind, closure_observer, fence))
            if changed.rowcount != 1:
                raise PlanError('dispatch_outcome_conflict')
            _dispatch_row(db, claim)
        return _dispatch_report('dispatch_outcome_recorded', reason='fixture_outcome_only',
                                claim=claim, key=key, dispatch=dispatch_digest)
    except (PlanError, ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError):
        return _dispatch_report()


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
            attempt = _dispatch_row(db, row)
            if attempt is not None and (attempt[4] is None or clock < timestamp(attempt[4])
                                        or attempt[5] != closure_digest
                                        or attempt[7] != closure_observer):
                return _report(reason='dispatch_closure_unverified')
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


# Issue work shares this private ledger and its repository ownership boundary.
# All clients must understand these exclusions before live worker qualification;
# older clients and a different database file do not share the lock.
MAX_ISSUE_WORK_BYTES = 128 * 1024
MAX_ISSUE_RECEIPT_BYTES = 32 * 1024
MAX_ISSUE_ATTEMPTS = 2
MAX_ISSUE_HISTORY = 10000
ISSUE_TRANSITIONS = {
    'ready': frozenset(('implementing', 'held')),
    'implementing': frozenset(('reviewing', 'held')),
    'reviewing': frozenset(('ready', 'awaiting_pr', 'held')),
    'awaiting_pr': frozenset(('awaiting_receiving', 'held')),
    'awaiting_receiving': frozenset(('closure_ready', 'held')),
    'closure_ready': frozenset(('closing', 'held')),
    'closing': frozenset(('closed', 'closure_unknown')),
    'closure_unknown': frozenset(('closed',)),
    'closed': frozenset(),
    'held': frozenset(),
}
ISSUE_COLUMNS = ('fence', 'repository_id', 'issue_id', 'issue_number', 'issue_digest',
                 'source_sha', 'policy_digest', 'claimant', 'work_item', 'work_item_digest',
                 'operation_key', 'state', 'version', 'attempts', 'max_attempts',
                 'created_at', 'updated_at', 'receipt', 'retired_at', 'retirement_reason')


def _issue_report(outcome='held', reason='issue_ledger_unavailable', record=None):
    return {'outcome': outcome, 'reason': reason, 'record': record,
            'evidence_authenticated': False, 'execution_authorized': False,
            'inference_authorized': False, 'write_authorized': False,
            'close_authorized': False}


def _issue_json(value, maximum):
    if type(value) is not dict:
        raise PlanError('invalid_issue_document')
    pending = [(value, 0)]
    while pending:
        item, depth = pending.pop()
        if depth > 32:
            raise PlanError('issue_document_budget')
        if type(item) is dict:
            if not all(type(key) is str for key in item):
                raise PlanError('invalid_issue_document')
            pending.extend((child, depth + 1) for child in item.values())
        elif type(item) is list:
            pending.extend((child, depth + 1) for child in item)
        elif type(item) not in (str, int, float, bool, type(None)):
            raise PlanError('invalid_issue_document')
    try:
        raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        raise PlanError('invalid_issue_document') from None
    if len(raw.encode('utf-8')) > maximum:
        raise PlanError('issue_document_budget')
    return raw


def _issue_document(raw, maximum):
    if type(raw) is not str or len(raw.encode('utf-8')) > maximum:
        raise PlanError('invalid_issue_ledger')
    value = json.loads(raw)
    if _issue_json(value, maximum) != raw:
        # The stored representation is canonical: duplicate keys and corrupt
        # documents cannot be silently normalised into a new work identity.
        raise PlanError('invalid_issue_ledger')
    return value


def _issue_claimant(value):
    return type(value) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}', value)


def _issue_key(row):
    return digest({name: row[name] for name in (
        'repository_id', 'issue_id', 'issue_number', 'issue_digest',
        'source_sha', 'policy_digest', 'work_item_digest')})


def _issue_path(database):
    """Keep the caller-owned database outside symlink and alias paths.

    The parent directory must remain trusted and exclusive to the coordinator.
    This is path validation, not an OS sandbox against a hostile directory owner.
    """
    path = Path(database).absolute()
    if '..' in path.parts:
        raise PlanError('unsafe_issue_database')
    for parent in path.parents:
        if not stat.S_ISDIR(parent.lstat().st_mode):
            raise PlanError('unsafe_issue_database')
    for target in (path, *(path.with_name(path.name + suffix)
                           for suffix in ('-journal', '-wal', '-shm'))):
        try:
            metadata = target.lstat()
        except FileNotFoundError:
            continue
        if target != path and stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 0:
            # SQLite may unlink a sidecar between lstat's lookup and sampling.
            # Recheck once; any replacement must still pass the alias checks.
            try:
                metadata = target.lstat()
            except FileNotFoundError:
                continue
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise PlanError('unsafe_issue_database')
    return path


def _issue_database(database, *, create=False, readonly=False):
    path = _issue_path(database)
    if create:
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR
                                 | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        except FileExistsError:
            pass
        else:
            os.close(descriptor)
        _issue_path(database)
    db = sqlite3.connect(path.as_uri() + ('?mode=ro' if readonly else '?mode=rw'),
                         uri=True, timeout=1)
    db.execute('PRAGMA foreign_keys=ON')
    return db


def _issue_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                      (name,)).fetchone() is not None


def _issue_schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS issue_claims (
        fence INTEGER PRIMARY KEY AUTOINCREMENT,
        repository_id INTEGER NOT NULL, issue_id INTEGER NOT NULL, issue_number INTEGER NOT NULL,
        issue_digest TEXT NOT NULL, source_sha TEXT NOT NULL, policy_digest TEXT NOT NULL,
        claimant TEXT NOT NULL, work_item TEXT NOT NULL, work_item_digest TEXT NOT NULL,
        operation_key TEXT NOT NULL UNIQUE, state TEXT NOT NULL,
        version INTEGER NOT NULL, attempts INTEGER NOT NULL, max_attempts INTEGER NOT NULL,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL, receipt TEXT,
        retired_at TEXT, retirement_reason TEXT,
        CHECK (version > 0 AND attempts >= 0 AND attempts <= max_attempts),
        CHECK ((retired_at IS NULL AND retirement_reason IS NULL)
            OR (retired_at IS NOT NULL AND retirement_reason IS NOT NULL)))''')
    db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS one_active_issue
                  ON issue_claims(repository_id) WHERE retired_at IS NULL''')
    db.execute('''CREATE INDEX IF NOT EXISTS issue_history
                  ON issue_claims(repository_id, issue_id, fence)''')
    db.execute('''CREATE TABLE IF NOT EXISTS issue_events (
        fence INTEGER NOT NULL REFERENCES issue_claims(fence), version INTEGER NOT NULL,
        kind TEXT NOT NULL, from_state TEXT, to_state TEXT NOT NULL,
        receipt TEXT, charged INTEGER NOT NULL, observed_at TEXT NOT NULL,
        PRIMARY KEY (fence, version))''')


def _issue_event(db, record):
    return db.execute('''SELECT kind, from_state, to_state, receipt, charged, observed_at
                         FROM issue_events WHERE fence = ? AND version = ?''',
                      (record['fence'], record['version'])).fetchone()


def _issue_record(db, row):
    record = dict(zip(ISSUE_COLUMNS, row, strict=True))
    if (not all(_positive(record[k]) for k in ('fence', 'repository_id', 'issue_id',
                                              'issue_number', 'version', 'max_attempts'))
            or record['max_attempts'] > MAX_ISSUE_ATTEMPTS
            or type(record['attempts']) is not int
            or not 0 <= record['attempts'] <= record['max_attempts']
            or record['state'] not in ISSUE_TRANSITIONS
            or not _issue_claimant(record['claimant']) or not sha(record['source_sha'])
            or not all(_digest(record[k]) for k in ('issue_digest', 'policy_digest',
                                                    'work_item_digest', 'operation_key'))):
        raise PlanError('invalid_issue_ledger')
    work_item = _issue_document(record['work_item'], MAX_ISSUE_WORK_BYTES)
    if digest(work_item) != record['work_item_digest'] or _issue_key(record) != record['operation_key']:
        raise PlanError('invalid_issue_ledger')
    created, updated = timestamp(record['created_at']), timestamp(record['updated_at'])
    if updated < created:
        raise PlanError('invalid_issue_ledger')
    if record['retired_at'] is None:
        if record['retirement_reason'] is not None:
            raise PlanError('invalid_issue_ledger')
    elif (timestamp(record['retired_at']) != updated
          or not _issue_reason(record['retirement_reason'])):
        raise PlanError('invalid_issue_ledger')
    event = _issue_event(db, record)
    if (event is None or event[0] not in ('reserve', 'transition', 'retire')
            or event[2] != record['state'] or event[5] != record['updated_at']
            or (event[0] == 'retire') != (record['retired_at'] is not None)):
        raise PlanError('invalid_issue_ledger')
    record['work_item'] = work_item
    record['receipt'] = (_issue_document(record['receipt'], MAX_ISSUE_RECEIPT_BYTES)
                         if record['receipt'] is not None else None)
    return record


def _issue_latest(db, repository_id, issue_id):
    if not _issue_table(db, 'issue_claims'):
        return None
    row = db.execute('SELECT ' + ','.join(ISSUE_COLUMNS)
                     + ' FROM issue_claims WHERE repository_id = ? AND issue_id = ?'
                       ' ORDER BY fence DESC LIMIT 1', (repository_id, issue_id)).fetchone()
    return _issue_record(db, row) if row else None


def _issue_active(db, repository_id):
    if not _issue_table(db, 'issue_claims'):
        return None
    rows = db.execute('SELECT ' + ','.join(ISSUE_COLUMNS)
                      + ' FROM issue_claims WHERE repository_id = ? AND retired_at IS NULL LIMIT 2',
                      (repository_id,)).fetchall()
    if len(rows) > 1:
        raise PlanError('invalid_issue_ledger')
    return _issue_record(db, rows[0]) if rows else None


def _issue_other_lane(db, repository_id):
    if _issue_table(db, 'reservations') and _additive_active(db, repository_id):
        raise PlanError('additive_reservation_present')
    if (_issue_table(db, 'recovery_claims')
            and any(row[5] is None for row in _recovery_rows(db, repository_id))):
        raise PlanError('recovery_reservation_active')


@_route_issue
def reserve_issue(database, *, repository_id, issue_id, issue_number, issue_digest,
                  source_sha, policy_digest, claimant, work_item, now, max_attempts=2):
    """Reserve immutable issue work; never expire, steal or replenish attempts.

    A changed revision may be reserved only after explicit retirement. Consumed
    attempts carry forward for that numeric issue identity. Remote observations
    and authorization remain the caller's responsibility.
    """
    try:
        if (not all(_positive(v) for v in (repository_id, issue_id, issue_number, max_attempts))
                or max_attempts > MAX_ISSUE_ATTEMPTS or not _issue_claimant(claimant)
                or not sha(source_sha) or not _digest(issue_digest) or not _digest(policy_digest)):
            raise PlanError('invalid_issue_identity')
        raw = _issue_json(work_item, MAX_ISSUE_WORK_BYTES)
        clock = timestamp(now)
        identity = dict(repository_id=repository_id, issue_id=issue_id, issue_number=issue_number,
                        issue_digest=issue_digest, source_sha=source_sha, policy_digest=policy_digest,
                        work_item_digest=digest(work_item))
        key = _issue_key(identity)
        with closing(_issue_database(database, create=True)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            active = _issue_active(db, repository_id)
            if active:
                if clock < timestamp(active['updated_at']):
                    raise PlanError('issue_clock_regressed')
                if (active['operation_key'] == key and active['claimant'] == claimant
                        and active['max_attempts'] == max_attempts):
                    return _issue_report('idempotent', 'identical_issue_reservation', active)
                raise PlanError('issue_reservation_active')
            _issue_other_lane(db, repository_id)
            previous = _issue_latest(db, repository_id, issue_id)
            attempts = 0
            if previous:
                if (clock < timestamp(previous['updated_at'])
                        or previous['issue_number'] != issue_number):
                    raise PlanError('stale_issue_identity')
                if previous['operation_key'] == key:
                    raise PlanError('issue_operation_retired')
                if previous['max_attempts'] != max_attempts:
                    raise PlanError('issue_budget_changed')
                attempts = previous['attempts']
                if attempts >= max_attempts:
                    raise PlanError('issue_attempt_budget')
            _issue_schema(db)
            count = db.execute('SELECT COUNT(*) FROM issue_claims WHERE repository_id = ?',
                               (repository_id,)).fetchone()[0]
            if count >= MAX_ISSUE_HISTORY:
                raise PlanError('issue_history_budget')
            cursor = db.execute('''INSERT INTO issue_claims
                (repository_id, issue_id, issue_number, issue_digest, source_sha, policy_digest,
                 claimant, work_item, work_item_digest, operation_key, state, version,
                 attempts, max_attempts, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', 1, ?, ?, ?, ?)''',
                (repository_id, issue_id, issue_number, issue_digest, source_sha, policy_digest,
                 claimant, raw, identity['work_item_digest'], key, attempts, max_attempts, now, now))
            db.execute('INSERT INTO issue_events VALUES (?, 1, ?, NULL, ?, NULL, 0, ?)',
                       (cursor.lastrowid, 'reserve', 'ready', now))
            record = _issue_latest(db, repository_id, issue_id)
        return _issue_report('reserved', 'issue_claim_recorded', record)
    except PlanError as error:
        return _issue_report(reason=str(error))
    except (ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError, RecursionError):
        return _issue_report()


@_route_issue
def get_issue(database, *, repository_id, issue_id):
    """Read the latest local issue claim without creating a database or tables."""
    try:
        if not _positive(repository_id) or not _positive(issue_id):
            raise PlanError('invalid_issue_identity')
        if not _issue_path(database).exists():
            return _issue_report('not_found', 'issue_not_recorded')
        with closing(_issue_database(database, readonly=True)) as db, db:
            db.execute('BEGIN')
            record = _issue_latest(db, repository_id, issue_id)
        return _issue_report('found', 'local_issue_record', record) if record else _issue_report(
            'not_found', 'issue_not_recorded')
    except PlanError as error:
        return _issue_report(reason=str(error))
    except (ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError, RecursionError):
        return _issue_report()


def _issue_current(db, repository_id, issue_id, claimant, fence, expected_version, now):
    if (not all(_positive(v) for v in (repository_id, issue_id, fence, expected_version))
            or not _issue_claimant(claimant)):
        raise PlanError('invalid_issue_claim')
    clock = timestamp(now)
    record = _issue_latest(db, repository_id, issue_id)
    if record is None or record['fence'] != fence or record['claimant'] != claimant:
        raise PlanError('issue_claim_not_current')
    if clock < timestamp(record['updated_at']):
        raise PlanError('issue_clock_regressed')
    _issue_other_lane(db, repository_id)
    return record


@_route_issue
def transition_issue(database, *, repository_id, issue_id, claimant, fence, expected_version,
                     expected_state, new_state, receipt, now, charge_attempt=False):
    """CAS one local state transition; only a new transition can claim dispatch.

    Entering implementing requires a persisted attempt charge. An idempotent
    reply acknowledges an earlier transition and must never trigger execution.
    An unknown closure can only receive a verified readback, never another close.
    """
    try:
        if (type(expected_state) is not str or expected_state not in ISSUE_TRANSITIONS
                or type(new_state) is not str or new_state not in ISSUE_TRANSITIONS[expected_state]
                or type(charge_attempt) is not bool):
            raise PlanError('invalid_issue_transition')
        if charge_attempt != (new_state == 'implementing'):
            raise PlanError('issue_attempt_charge_required')
        raw = _issue_json(receipt, MAX_ISSUE_RECEIPT_BYTES)
        with closing(_issue_database(database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            record = _issue_current(db, repository_id, issue_id, claimant, fence, expected_version, now)
            if record['retired_at'] is not None:
                raise PlanError('issue_claim_retired')
            event = _issue_event(db, record)
            if (record['version'] == expected_version + 1 and event[:5]
                    == ('transition', expected_state, new_state, raw, int(charge_attempt))):
                return _issue_report('idempotent', 'identical_issue_transition', record)
            if record['version'] != expected_version or record['state'] != expected_state:
                raise PlanError('stale_issue_transition')
            if (charge_attempt or new_state == 'ready') and record['attempts'] >= record['max_attempts']:
                raise PlanError('issue_attempt_budget')
            changed = db.execute('''UPDATE issue_claims
                SET state = ?, version = version + 1, attempts = attempts + ?, receipt = ?, updated_at = ?
                WHERE fence = ? AND version = ? AND state = ? AND retired_at IS NULL''',
                (new_state, int(charge_attempt), raw, now, fence, expected_version, expected_state))
            if changed.rowcount != 1:
                raise PlanError('stale_issue_transition')
            db.execute('INSERT INTO issue_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                       (fence, expected_version + 1, 'transition', expected_state,
                        new_state, raw, int(charge_attempt), now))
            record = _issue_latest(db, repository_id, issue_id)
        return _issue_report('transitioned', 'issue_state_recorded', record)
    except PlanError as error:
        return _issue_report(reason=str(error))
    except (ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError, RecursionError):
        return _issue_report()


def _issue_reason(value):
    return type(value) is str and 0 < len(value) <= 500 and value.isprintable() and bool(value.strip())


@_route_issue
def retire_issue(database, *, repository_id, issue_id, claimant, fence, expected_version,
                 reason, now, receipt=None):
    """Explicitly release completed or held local ownership, never in-flight work.

    Retirement retains all attempts and receipts. It cannot resolve a remote
    unknown outcome; the caller must first verify closure and record closed.
    """
    try:
        if not _issue_reason(reason):
            raise PlanError('invalid_issue_retirement_reason')
        raw = _issue_json(receipt, MAX_ISSUE_RECEIPT_BYTES) if receipt is not None else None
        with closing(_issue_database(database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            record = _issue_current(db, repository_id, issue_id, claimant, fence, expected_version, now)
            event = _issue_event(db, record)
            if record['retired_at'] is not None:
                if (record['version'] == expected_version + 1 and record['retirement_reason'] == reason
                        and event[0] == 'retire' and event[3] == raw):
                    return _issue_report('idempotent', 'identical_issue_retirement', record)
                raise PlanError('issue_claim_retired')
            if record['version'] != expected_version:
                raise PlanError('stale_issue_transition')
            if record['state'] in ('implementing', 'reviewing', 'closing', 'closure_unknown'):
                raise PlanError('issue_outcome_unresolved')
            changed = db.execute('''UPDATE issue_claims
                SET retired_at = ?, retirement_reason = ?, updated_at = ?, version = version + 1
                WHERE fence = ? AND version = ? AND retired_at IS NULL''',
                (now, reason, now, fence, expected_version))
            if changed.rowcount != 1:
                raise PlanError('stale_issue_transition')
            db.execute('INSERT INTO issue_events VALUES (?, ?, ?, ?, ?, ?, 0, ?)',
                       (fence, expected_version + 1, 'retire', record['state'], record['state'], raw, now))
            record = _issue_latest(db, repository_id, issue_id)
        return _issue_report('retired', 'issue_claim_retired', record)
    except PlanError as error:
        return _issue_report(reason=str(error))
    except (ControllerError, sqlite3.Error, OSError, OverflowError, TypeError, ValueError, RecursionError):
        return _issue_report()
