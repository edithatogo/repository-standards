"""Read-only synthetic ledger checkpoint rehearsal; no dispatch or storage authority.

The expected latest checkpoint must be retained independently of this database.
A match establishes only equality with the supplied logical snapshot. It cannot
establish that the supplied checkpoint is latest, that the ledger has not been
cloned, or that a subsequent write is safe.
"""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from systemone_hosted_probe import HOSTED_MODELS, _utc
from systemone_probe_campaign import _money, _sha
from systemone_trial_ledger import NATIVE_COLUMNS

MAX_CAMPAIGNS = 256
MAX_OPERATIONS = MAX_CAMPAIGNS * len(HOSTED_MODELS)
MAX_CHECKPOINT_BYTES = 4096
TRIAL_COLUMNS = {
    'systemone_trial_campaigns': {'campaign_id', 'manifest_sha256', 'spend_sha256',
                                  'cap_microusd', 'planned_at'},
    'systemone_trial_operations': {'campaign_id', 'model', 'ordinal', 'operation_key',
                                   'reserved_microusd', 'phase', 'attempted_at',
                                   'finished_at', 'outcome_sha256'},
}


class CheckpointHold(ValueError):
    """Fixed diagnostic; no database path or row contents."""


def _require(condition, reason):
    if not condition:
        raise CheckpointHold(reason)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _inventory_in_transaction(db, captured):
    """Read the full logical inventory using the caller's existing transaction."""
    _require(db.in_transaction, 'transaction_required')
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1024 * 1024)
    db.execute('PRAGMA trusted_schema=OFF')
    for table, columns in {**NATIVE_COLUMNS, **TRIAL_COLUMNS}.items():
        kind = db.execute('SELECT type FROM sqlite_master WHERE name = ?', (table,)).fetchall()
        _require(kind == [('table',)], 'ledger_schema')
        _require({row[1] for row in db.execute('PRAGMA table_info(' + table + ')')} == columns,
                 'ledger_schema')
    campaigns = db.execute('SELECT campaign_id, manifest_sha256, spend_sha256, cap_microusd, '
                           'planned_at FROM systemone_trial_campaigns ORDER BY campaign_id LIMIT ?',
                           (MAX_CAMPAIGNS + 1,)).fetchall()
    operations = db.execute('SELECT campaign_id, model, ordinal, operation_key, reserved_microusd, '
                            'phase, attempted_at, finished_at, outcome_sha256 '
                            'FROM systemone_trial_operations ORDER BY campaign_id, ordinal LIMIT ?',
                            (MAX_OPERATIONS + 1,)).fetchall()
    _require(0 < len(campaigns) <= MAX_CAMPAIGNS and 0 < len(operations) <= MAX_OPERATIONS,
             'inventory_budget_or_empty')
    grouped, spend, keys = {}, set(), set()
    for campaign, manifest, allocation, cap, planned in campaigns:
        _require(all(_sha(v) for v in (campaign, manifest, allocation)) and campaign not in grouped
                 and allocation not in spend and _money(cap) and cap > 0 and _utc(planned) <= captured,
                 'invalid_campaign')
        spend.add(allocation)
        grouped[campaign] = []
    for operation in operations:
        campaign, model, ordinal, key, reserved, phase, attempted, finished, outcome = operation
        _require(campaign in grouped and model in HOSTED_MODELS and type(ordinal) is int
                 and _sha(key) and key not in keys and _money(reserved), 'invalid_operation')
        keys.add(key)
        grouped[campaign].append(operation)
    for campaign, _, _, cap, planned in campaigns:
        rows = grouped[campaign]
        _require(bool(rows) and [r[2] for r in rows] == list(range(len(rows)))
                 and [r[1] for r in rows] == [m for m in HOSTED_MODELS if m in {r[1] for r in rows}]
                 and rows[0][1] == HOSTED_MODELS[0] and sum(r[4] for r in rows) <= cap,
                 'operation_inventory')
        clock, previous_valid = _utc(planned), True
        for _, _, _, _, _, phase, attempted, finished, outcome in rows:
            if phase == 'reserved':
                _require(attempted is None and finished is None and outcome is None, 'invalid_phase')
            else:
                _require(previous_valid and clock <= _utc(attempted) <= captured, 'invalid_order_or_clock')
                clock = _utc(attempted)
                if phase == 'attempted':
                    _require(finished is None and outcome is None, 'invalid_phase')
                else:
                    _require(phase in ('valid', 'held') and clock <= _utc(finished) <= captured
                             and _sha(outcome), 'invalid_terminal')
                    clock = _utc(finished)
            previous_valid = phase == 'valid'
    return {'campaigns': campaigns, 'operations': operations}


def _checkpoint_in_transaction(db, *, ledger_id, sequence, predecessor_sha256, captured_at):
    """Canonical snapshot bytes within an already-open read or write transaction."""
    _require(_sha(ledger_id) and type(sequence) is int and 0 < sequence < 2**63
             and ((sequence == 1 and predecessor_sha256 is None) or
                  (sequence > 1 and _sha(predecessor_sha256))), 'anchor_context')
    inventory = _inventory_in_transaction(db, _utc(captured_at))
    return _canonical({'schema_version': 1, 'scope': 'synthetic_trial_checkpoint',
                       'ledger_id': ledger_id, 'sequence': sequence,
                       'predecessor_sha256': predecessor_sha256, 'captured_at': captured_at,
                       'inventory_sha256': _digest(_canonical(inventory)),
                       'campaign_count': len(inventory['campaigns']),
                       'operation_count': len(inventory['operations'])})


def build_checkpoint(database, *, ledger_id, sequence, predecessor_sha256, captured_at):
    """Construct a commitment to all trial rows, not to unrelated native rows."""
    try:
        # Read only, never initialize or hash a physical file excluding WAL.
        with closing(sqlite3.connect(Path(database).absolute().as_uri() + '?mode=ro',
                                     uri=True, timeout=1)) as db:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            return _checkpoint_in_transaction(db, ledger_id=ledger_id, sequence=sequence,
                                              predecessor_sha256=predecessor_sha256,
                                              captured_at=captured_at)
    except CheckpointHold:
        raise
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        raise CheckpointHold('ledger_or_context_invalid') from None


def compare_checkpoint(database, raw, *, expected_checkpoint_sha256, **context):
    """Compare against an independently retained exact checkpoint, without mutation."""
    result = {'schema_version': 1, 'scope': 'synthetic_trial_checkpoint', 'disposition': 'hold',
              'latest_anchor_verified': False, 'storage_identity_verified': False,
              'inference_authorized': False, 'write_authorized': False, 'retry_authorized': False,
              'reservation_released': False, 'admission_authorized': False}
    try:
        _require(type(raw) is bytes and 0 < len(raw) <= MAX_CHECKPOINT_BYTES
                 and _sha(expected_checkpoint_sha256) and _digest(raw) == expected_checkpoint_sha256,
                 'anchor_digest_mismatch')
        _require(build_checkpoint(database, **context) == raw, 'ledger_checkpoint_mismatch')
        return {**result, 'disposition': 'checkpoint_matches', 'checkpoint_sha256': expected_checkpoint_sha256}
    except CheckpointHold as error:
        return {**result, 'reason': str(error)}
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError):
        return {**result, 'reason': 'checkpoint_unavailable'}
