"""Synthetic consume-once System One extension of the existing F03 SQLite ledger.

Only the caller's existing private ledger is opened; no network, credential,
model execution, lease, writer or spend authority. SQLite state is not
externally authenticated and requires an exclusively controlled database.
"""

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from systemone_hosted_probe import inspect_observation, plan_probe, _utc
from systemone_probe_campaign import plan_campaign, READY, _sha

NATIVE_COLUMNS = {
    'reservations': {'repository_id', 'path', 'blob', 'plan_digest'},
    'recovery_claims': {'fence', 'repository_id', 'operation_key', 'claimant',
                        'evidence_digest', 'created_at', 'retired_at', 'closure_digest',
                        'closure_observer'},
}
TABLES = ('systemone_trial_campaigns', 'systemone_trial_operations')


class TrialHold(ValueError):
    """Fixed diagnostic; never provider data or database paths."""


def _require(condition, reason):
    if not condition:
        raise TrialHold(reason)


def _report(disposition='hold', reason='ledger_or_context_invalid', **fields):
    return {'schema_version': 1, 'scope': 'synthetic', 'disposition': disposition,
            'reason': reason, 'inference_authorized': False, 'write_authorized': False,
            'retry_authorized': False, 'admission_authorized': False,
            'reservation_released': False, 'verified_actual_billed_microusd': None,
            'evidence_authenticated': False, 'model_executed': False, **fields}


@contextmanager
def _transaction(database, *, initialize=False):
    # Existing F03 store, same BEGIN IMMEDIATE boundary, no new DB or native writes.
    with closing(sqlite3.connect(Path(database).absolute().as_uri() + '?mode=rw',
                                 uri=True, timeout=1)) as db, db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        for table, names in NATIVE_COLUMNS.items():
            cols = db.execute('PRAGMA table_info(' + table + ')').fetchall()
            _require({row[1] for row in cols} == names, 'existing_ledger_required')
        existing = {row[0] for row in db.execute(
            'SELECT name FROM sqlite_master WHERE type = ? AND name IN (?, ?)',
            ('table', *TABLES))}
        if not existing and initialize:
            db.execute('''CREATE TABLE systemone_trial_campaigns (
                campaign_id TEXT PRIMARY KEY NOT NULL, manifest_sha256 TEXT NOT NULL,
                spend_sha256 TEXT NOT NULL UNIQUE, cap_microusd INTEGER NOT NULL,
                planned_at TEXT NOT NULL)''')
            db.execute('''CREATE TABLE systemone_trial_operations (
                campaign_id TEXT NOT NULL REFERENCES systemone_trial_campaigns(campaign_id),
                model TEXT NOT NULL, ordinal INTEGER NOT NULL, operation_key TEXT NOT NULL UNIQUE,
                reserved_microusd INTEGER NOT NULL, phase TEXT NOT NULL,
                attempted_at TEXT, finished_at TEXT, outcome_sha256 TEXT,
                PRIMARY KEY (campaign_id, model), UNIQUE(campaign_id, ordinal),
                CHECK (phase IN ('reserved', 'attempted', 'valid', 'held')),
                CHECK ((phase = 'reserved' AND attempted_at IS NULL AND finished_at IS NULL AND outcome_sha256 IS NULL)
                    OR (phase = 'attempted' AND attempted_at IS NOT NULL AND finished_at IS NULL AND outcome_sha256 IS NULL)
                    OR (phase IN ('valid', 'held') AND attempted_at IS NOT NULL AND finished_at IS NOT NULL AND outcome_sha256 IS NOT NULL)))''')
        else:
            _require(existing == set(TABLES), 'trial_ledger_incomplete')
        yield db


def _context(expected_manifest_sha256, cfg):
    plan = plan_campaign(**cfg)
    _require(plan['manifest_sha256'] == expected_manifest_sha256, 'manifest_mismatch')
    selected = [(m, row) for m, row in plan['models'].items() if row['operation_key'] is not None]
    _require(bool(selected) and selected[0][0] == plan['preferred_model'], 'no_eligible_trial')
    spend = {cfg['evidence_by_model'][m]['receipt_digests']['spend'] for m, _ in selected}
    _require(len(spend) == 1 and _sha(next(iter(spend))), 'single_allocation_required')
    campaign = (plan['campaign_id'], plan['manifest_sha256'], next(iter(spend)),
                plan['approved_cap_microusd'], plan['planned_at'])
    entries = [(m, i, row['operation_key'], row['candidate_reserved_microusd'])
               for i, (m, row) in enumerate(selected)]
    return plan, campaign, entries


def _campaign_row(db, campaign):
    return db.execute('SELECT campaign_id, manifest_sha256, spend_sha256, cap_microusd, planned_at '
                      'FROM systemone_trial_campaigns WHERE campaign_id = ?', (campaign[0],)).fetchone()


def _rows(db, campaign, entries):
    _require(_campaign_row(db, campaign) == campaign, 'campaign_mismatch')
    rows = db.execute('SELECT model, ordinal, operation_key, reserved_microusd, phase, attempted_at, '
                      'finished_at, outcome_sha256 FROM systemone_trial_operations WHERE campaign_id = ? '
                      'ORDER BY ordinal LIMIT 5', (campaign[0],)).fetchall()
    _require([r[:4] for r in rows] == entries, 'operation_inventory_mismatch')
    clock = _utc(campaign[4])
    previous_valid = True
    for _, _, _, _, phase, attempted, finished, outcome in rows:
        if phase == 'reserved':
            _require(attempted is None and finished is None and outcome is None, 'invalid_phase')
        else:
            _require(previous_valid and _utc(attempted) >= clock, 'invalid_order_or_clock')
            clock = _utc(attempted)
            if phase == 'attempted':
                _require(finished is None and outcome is None, 'invalid_phase')
            else:
                _require(phase in ('valid', 'held') and _utc(finished) >= clock and _sha(outcome),
                         'invalid_terminal')
                clock = _utc(finished)
        previous_valid = phase == 'valid'
    return rows


def _operation(rows, model, operation_key):
    row = next((r for r in rows if r[0] == model and r[2] == operation_key), None)
    _require(row is not None, 'operation_mismatch')
    return row


def reserve_campaign(database, *, expected_manifest_sha256, **cfg):
    """Reserve a fixed synthetic allocation once; no budget recycling on replay."""
    try:
        plan, campaign, entries = _context(expected_manifest_sha256, cfg)
        with _transaction(database, initialize=True) as db:
            if _campaign_row(db, campaign) is not None:
                _rows(db, campaign, entries)
                return _report('already_reserved', 'identical_manifest', manifest_sha256=campaign[1])
            db.execute('INSERT INTO systemone_trial_campaigns VALUES (?, ?, ?, ?, ?)', campaign)
            db.executemany('INSERT INTO systemone_trial_operations VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, NULL)',
                           [(campaign[0], *entry, 'reserved') for entry in entries])
            _rows(db, campaign, entries)
        return _report('reserved_fixture', 'advisory_only', manifest_sha256=campaign[1],
                       reserved_microusd=plan['candidate_reserved_microusd'])
    except TrialHold as error:
        return _report(reason=str(error))
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return _report()


def _consume_transition(db, *, plan, campaign, entries, model, operation_key, observed_now, cfg):
    rows = _rows(db, campaign, entries)
    row = _operation(rows, model, operation_key)
    clock = _utc(observed_now)
    _require(row[4] == 'reserved' and all(r[4] == 'valid' for r in rows[:row[1]]),
             'already_consumed_or_prior_not_valid')
    _require(clock >= _utc(campaign[4]) and all(clock >= _utc(r[6]) for r in rows[:row[1]]),
             'clock_regressed')
    current = plan_probe(model=model, evidence=cfg['evidence_by_model'][model],
                         approved_cap_microusd=plan['models'][model]['available_before_microusd'],
                         now=observed_now)
    _require(current['disposition'] == READY and current['evidence_sha256'] ==
             plan['models'][model]['evidence_sha256'] and
             current['candidate_reserved_microusd'] == row[3], 'fresh_evidence_required')
    updated = db.execute('UPDATE systemone_trial_operations SET phase = ?, attempted_at = ? '
                         'WHERE campaign_id = ? AND operation_key = ? AND phase = ?',
                         ('attempted', observed_now, campaign[0], operation_key, 'reserved'))
    _require(updated.rowcount == 1, 'consume_conflict')
    _rows(db, campaign, entries)
    return _report('consumed_fixture', 'no_send_authority', operation_key=operation_key,
                   reserved_microusd=row[3])


def _outcome_transition(db, *, plan, campaign, entries, model, operation_key, observed_now,
                        cfg, observation):
    rows = _rows(db, campaign, entries)
    row = _operation(rows, model, operation_key)
    _require(row[4] == 'attempted' and _utc(observed_now) >= _utc(row[5]), 'not_current_attempt')
    report = inspect_observation(observation, model=model, evidence=cfg['evidence_by_model'][model],
                                 approved_cap_microusd=plan['models'][model]['available_before_microusd'],
                                 now=observed_now)
    phase = ('valid' if report['qualification_disposition'] == READY and
             report['status'] == 'valid_contract_observation' and
             report.get('expected_winners_match') is True and
             report['estimated_microusd'] is not None and report['estimated_microusd'] <= row[3]
             else 'held')
    receipt = hashlib.sha256(json.dumps({'operation_key': operation_key, 'observed_at': observed_now,
                                         'report': report}, sort_keys=True, separators=(',', ':'),
                                        allow_nan=False).encode('ascii')).hexdigest()
    updated = db.execute('UPDATE systemone_trial_operations SET phase = ?, finished_at = ?, outcome_sha256 = ? '
                         'WHERE campaign_id = ? AND operation_key = ? AND phase = ?',
                         (phase, observed_now, receipt, campaign[0], operation_key, 'attempted'))
    _require(updated.rowcount == 1, 'outcome_conflict')
    _rows(db, campaign, entries)
    return _report('fixture_' + phase, 'unverified_fixture_observation', operation_key=operation_key,
                   reserved_microusd=row[3], outcome_sha256=receipt, observation_status=report['status'])


def _apply_transition(database, *, transition, model, operation_key, observed_now,
                      expected_manifest_sha256, cfg, transition_args):
    """Existing unanchored path remains a synthetic fixture, never a send gate."""
    try:
        plan, campaign, entries = _context(expected_manifest_sha256, cfg)
        with _transaction(database) as db:
            result = transition(db, plan=plan, campaign=campaign, entries=entries, model=model,
                                operation_key=operation_key, observed_now=observed_now,
                                cfg=cfg, **transition_args)
        return result
    except TrialHold as error:
        return _report(reason=str(error))
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return _report()


def consume_once(database, *, model, operation_key, observed_now, expected_manifest_sha256, **cfg):
    """Consume the fixture slot durably before a hypothetical send; no actual send."""
    return _apply_transition(database, transition=_consume_transition, model=model,
                             operation_key=operation_key, observed_now=observed_now,
                             expected_manifest_sha256=expected_manifest_sha256,
                             cfg=cfg, transition_args={})


def record_outcome(database, *, model, operation_key, observed_now, observation,
                   expected_manifest_sha256, **cfg):
    """Record a fabricated observation once; keep the entire allocation reserved."""
    return _apply_transition(database, transition=_outcome_transition, model=model,
                             operation_key=operation_key, observed_now=observed_now,
                             expected_manifest_sha256=expected_manifest_sha256,
                             cfg=cfg, transition_args={'observation': observation})


def _anchored_transition(database, *, transition, model, operation_key, observed_now,
                         expected_manifest_sha256, anchor_raw, expected_checkpoint_sha256,
                         anchor_context, cfg, transition_args):
    """Verify and advance a supplied checkpoint in the same SQLite transaction.

    The checkpoint remains an unauthenticated external claim. The successor
    must be independently retained; failure to do so is a hold, not a retry.
    """
    flags = {'latest_anchor_verified': False, 'storage_identity_verified': False,
             'external_anchor_update_required': False}
    try:
        # Lazy import: checkpoint shares this module's native schema contract.
        from systemone_trial_checkpoint import _checkpoint_in_transaction, MAX_CHECKPOINT_BYTES
        _require(type(anchor_context) is dict and set(anchor_context) ==
                 {'ledger_id', 'sequence', 'predecessor_sha256', 'captured_at'}, 'anchor_context')
        _require(type(anchor_raw) is bytes and 0 < len(anchor_raw) <= MAX_CHECKPOINT_BYTES
                 and _sha(expected_checkpoint_sha256) and
                 hashlib.sha256(anchor_raw).hexdigest() == expected_checkpoint_sha256,
                 'anchor_digest_mismatch')
        _require(_utc(anchor_context['captured_at']) <= _utc(observed_now), 'anchor_clock_regressed')
        plan, campaign, entries = _context(expected_manifest_sha256, cfg)
        with _transaction(database) as db:
            _require(_checkpoint_in_transaction(db, **anchor_context) == anchor_raw,
                     'ledger_checkpoint_mismatch')
            result = transition(db, plan=plan, campaign=campaign, entries=entries, model=model,
                                operation_key=operation_key, observed_now=observed_now,
                                cfg=cfg, **transition_args)
            successor = _checkpoint_in_transaction(
                db, ledger_id=anchor_context['ledger_id'], sequence=anchor_context['sequence'] + 1,
                predecessor_sha256=expected_checkpoint_sha256, captured_at=observed_now)
            successor_digest = hashlib.sha256(successor).hexdigest()
            successor_json = successor.decode('ascii')
        # Return only after successful commit. If successor construction fails,
        # the context manager rolls back the state transition as well.
        return {**result, **flags, 'external_anchor_update_required': True,
                'anchor_before_sha256': expected_checkpoint_sha256,
                'next_checkpoint_sha256': successor_digest, 'next_checkpoint_json': successor_json}
    except TrialHold as error:
        return _report(reason=str(error), **flags)
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, ImportError, OverflowError, RecursionError):
        return _report(**flags)


def consume_anchored_once(database, *, model, operation_key, observed_now,
                          expected_manifest_sha256, anchor_raw, expected_checkpoint_sha256,
                          anchor_context, **cfg):
    """Synthetic atomic checkpoint-bound consume, with no dispatch authority."""
    return _anchored_transition(database, transition=_consume_transition, model=model,
                                operation_key=operation_key, observed_now=observed_now,
                                expected_manifest_sha256=expected_manifest_sha256,
                                anchor_raw=anchor_raw, expected_checkpoint_sha256=expected_checkpoint_sha256,
                                anchor_context=anchor_context, cfg=cfg, transition_args={})


def record_anchored_outcome(database, *, model, operation_key, observed_now, observation,
                            expected_manifest_sha256, anchor_raw, expected_checkpoint_sha256,
                            anchor_context, **cfg):
    """Synthetic atomic checkpoint-bound terminal recording, with no refund."""
    return _anchored_transition(database, transition=_outcome_transition, model=model,
                                operation_key=operation_key, observed_now=observed_now,
                                expected_manifest_sha256=expected_manifest_sha256,
                                anchor_raw=anchor_raw, expected_checkpoint_sha256=expected_checkpoint_sha256,
                                anchor_context=anchor_context, cfg=cfg,
                                transition_args={'observation': observation})
