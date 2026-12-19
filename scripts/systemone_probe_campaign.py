"""Offline aggregate hosted-probe budget and accounting claims; no ledger or execution."""

import hashlib
import json
import re
from collections import Counter

from systemone_hosted_probe import (HOSTED_MODELS, MAX_MICROUSD, ProbeError,
                                    inspect_observation, plan_probe, probe_request)

PREFERRED = HOSTED_MODELS[0]
READY = 'consistent_for_independent_review'
RECORD_FIELDS = {'operation_key', 'observation', 'reported_billed_microusd',
                 'billing_receipt_sha256'}


class CampaignError(ValueError):
    """Fixed error code, never provider content."""


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True, allow_nan=False).encode('ascii')).hexdigest()


def _sha(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _money(value):
    return type(value) is int and 0 <= value <= MAX_MICROUSD


def plan_campaign(*, campaign_id, evidence_by_model=None, comparators=(), approved_cap_microusd=0, now):
    """Plan one fixed request per explicitly selected version in preferred order.

    A held preferred model never selects a comparator as a fallback. Candidate
    reservations are arithmetic proposals, not persisted or provider-enforced.
    Caller must retain the manifest digest separately; no authority follows.
    """
    if (not _sha(campaign_id) or not _money(approved_cap_microusd)
            or type(comparators) not in (list, tuple)
            or any(type(m) is not str or m not in HOSTED_MODELS[1:] for m in comparators)
            or len(set(comparators)) != len(comparators)):
        raise CampaignError('invalid_campaign')
    models = [m for m in HOSTED_MODELS if m == PREFERRED or m in comparators]
    if evidence_by_model is None:
        evidence_by_model = {}
    if type(evidence_by_model) is not dict or not evidence_by_model.keys() <= set(models):
        raise CampaignError('invalid_evidence_inventory')
    remaining = approved_cap_microusd
    rows = {}
    for model in models:
        if model != PREFERRED and rows[PREFERRED]['operation_key'] is None:
            row = {'disposition': 'hold_preferred_not_ready',
                   'request_sha256': hashlib.sha256(probe_request(model)).hexdigest(),
                   'evidence_sha256': None, 'candidate_reserved_microusd': 0,
                   'available_before_microusd': remaining, 'operation_key': None}
        else:
            try:
                plan = plan_probe(model=model, evidence=evidence_by_model.get(model),
                                  approved_cap_microusd=remaining, now=now)
            except ProbeError:
                raise CampaignError('invalid_probe_context') from None
            ready = plan['disposition'] == READY
            row = {'disposition': plan['disposition'], 'request_sha256': plan['request_sha256'],
                   'evidence_sha256': plan.get('evidence_sha256'),
                   'candidate_reserved_microusd': plan['candidate_reserved_microusd'] if ready else 0,
                   'available_before_microusd': remaining, 'operation_key': None}
            if ready:
                row['operation_key'] = _digest({'campaign_id': campaign_id, 'model': model,
                                                'planned_at': now, 'cap_microusd': approved_cap_microusd,
                                                'probe': row})
                remaining -= row['candidate_reserved_microusd']
        rows[model] = row
    manifest = {'schema_version': 1, 'scope': 'offline_synthetic_probe_campaign',
                'campaign_id': campaign_id, 'planned_at': now, 'preferred_model': PREFERRED,
                'model_order': models, 'approved_cap_microusd': approved_cap_microusd,
                'models': rows, 'candidate_reserved_microusd': approved_cap_microusd - remaining,
                'max_candidate_requests': sum(row['operation_key'] is not None for row in rows.values()),
                'reservation_recorded': False, 'evidence_authenticated': False,
                'inference_authorized': False, 'admission_authorized': False, 'write_authorized': False,
                'retry_authorized': False}
    return {**manifest, 'manifest_sha256': _digest(manifest)}


def reconcile_campaign(records, *, expected_manifest_sha256, campaign_id, evidence_by_model=None,
                       comparators=(), approved_cap_microusd=0, now):
    """Recompute the frozen plan and reconcile per-operation billing claims.

    This is not authenticated accounting. Neither matching hashes nor caller
    receipts establish terminal provider state, actual charges or a release of
    reserved budget. The existing F03 ledger owner must consume independently
    authenticated evidence before any real send, retirement or new reservation.
    """
    plan = plan_campaign(campaign_id=campaign_id, evidence_by_model=evidence_by_model,
                         comparators=comparators, approved_cap_microusd=approved_cap_microusd, now=now)
    if expected_manifest_sha256 != plan['manifest_sha256']:
        raise CampaignError('manifest_identity')
    selected = {m: row for m, row in plan['models'].items() if row['operation_key'] is not None}
    if type(records) is not dict or not records.keys() <= selected.keys():
        raise CampaignError('foreign_observations')
    observations = {}
    for model, row in selected.items():
        record = records.get(model)
        result = {'operation_key': row['operation_key'],
                  'reserved_microusd': row['candidate_reserved_microusd'],
                  'observation_status': 'missing' if model not in records else 'invalid',
                  'billing_status': 'unknown', 'reported_billed_microusd': None,
                  'billing_receipt_sha256': None, 'response_sha256': None}
        if (type(record) is dict and set(record) == RECORD_FIELDS
                and record['operation_key'] == row['operation_key']):
            report = inspect_observation(record['observation'], model=model,
                                         evidence=(evidence_by_model or {}).get(model),
                                         approved_cap_microusd=row['available_before_microusd'], now=now)
            result.update(observation_status=report['status'], response_sha256=report['response_sha256'])
            billed, receipt = record['reported_billed_microusd'], record['billing_receipt_sha256']
            if _money(billed) and _sha(receipt):
                result.update(billing_status='reported_unverified', reported_billed_microusd=billed,
                              billing_receipt_sha256=receipt)
        observations[model] = result
    counts = Counter(row['billing_receipt_sha256'] for row in observations.values()
                     if row['billing_receipt_sha256'] is not None)
    for row in observations.values():
        if counts[row['billing_receipt_sha256']] > 1:
            row.update(billing_status='duplicate_receipt', reported_billed_microusd=None,
                       billing_receipt_sha256=None)
    known = [row for row in observations.values() if row['reported_billed_microusd'] is not None]
    known_total = sum(row['reported_billed_microusd'] for row in known)
    unresolved = sum(row['reserved_microusd'] for row in observations.values()
                     if row['reported_billed_microusd'] is None)
    over = (known_total > approved_cap_microusd or
            any(row['reported_billed_microusd'] > row['reserved_microusd'] for row in known))
    complete = bool(selected) and len(known) == len(selected)
    if over:
        disposition = 'hold_reported_over_reservation'
    elif any(row['observation_status'] == 'hold_usage_over_cap' for row in observations.values()):
        disposition = 'hold_reported_usage_over_cap'
    elif not complete:
        disposition = 'hold_accounting_incomplete'
    else:
        disposition = 'claims_complete_unverified'
    return {'schema_version': 1, 'scope': plan['scope'], 'manifest_sha256': plan['manifest_sha256'],
            'disposition': disposition, 'models': observations,
            'known_reported_billed_microusd': known_total if known else None,
            'reported_total_billed_microusd': known_total if complete else None,
            'unreconciled_ceiling_microusd': unresolved, 'verified_actual_billed_microusd': None,
            'billing_authenticated': False, 'evidence_authenticated': False,
            'reservation_released': False, 'model_executed': False, 'retry_authorized': False,
            'inference_authorized': False, 'admission_authorized': False, 'write_authorized': False}
