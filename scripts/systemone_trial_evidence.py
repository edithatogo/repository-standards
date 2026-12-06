"""Bind a synthetic trial manifest to exact evidence bytes and F07 provenance.

Producer provenance does not establish the truth of provider evidence, owner
approval, admission, or spending authority. No model transport or writer.
"""

import hashlib
import json
import re
from datetime import timedelta

from systemone_hosted_probe import DIRECT_ENDPOINT, MAX_EVIDENCE_AGE, RECEIPTS, _utc, plan_probe
from systemone_probe_campaign import READY, _sha, plan_campaign

MAX_ARTIFACT_BYTES = 64 * 1024
MAX_TOTAL_BYTES = 1024 * 1024
PRODUCER_REPOSITORY = 'edithatogo/repository-standards'
CONTEXT_FIELDS = {'producer_repository', 'producer_revision', 'workflow',
                  'expected_run_id', 'expected_run_attempt'}


class EvidenceHold(ValueError):
    """Fixed diagnostic, never receipt contents."""


def _require(condition, reason):
    if not condition:
        raise EvidenceHold(reason)


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build_bundle(*, expected_manifest_sha256, evidence_artifacts, valid_until,
                 observed_now, **cfg):
    """Produce exact canonical bytes for later independent attestation.

    The caller supplies the approved plan and private source artifacts. This
    binds their byte identities only; it does not interpret or certify them.
    """
    try:
        plan = plan_campaign(**cfg)
        _require(plan['manifest_sha256'] == expected_manifest_sha256, 'manifest_mismatch')
        planned, observed, expires = map(_utc, (plan['planned_at'], observed_now, valid_until))
        _require(planned <= observed < expires <= planned + timedelta(days=1), 'invalid_bundle_clock')
        selected = {m: row for m, row in plan['models'].items() if row['operation_key'] is not None}
        _require(bool(selected), 'no_eligible_operations')
        models, categories = {}, {}
        for model, row in selected.items():
            e = cfg['evidence_by_model'][model]
            current = plan_probe(model=model, evidence=e, approved_cap_microusd=row['available_before_microusd'],
                                 now=observed_now)
            _require(current['disposition'] == READY and current['evidence_sha256'] == row['evidence_sha256']
                     and expires <= _utc(e['valid_until'])
                     and expires <= _utc(e['observed_at']) + MAX_EVIDENCE_AGE, 'evidence_not_current')
            receipts = e['receipt_digests']
            _require(set(receipts) == RECEIPTS, 'invalid_receipt_inventory')
            for category, digest in receipts.items():
                _require(_sha(digest) and categories.setdefault(digest, category) == category,
                         'ambiguous_receipt_category')
            models[model] = {'operation_key': row['operation_key'], 'request_sha256': row['request_sha256'],
                             'evidence_sha256': row['evidence_sha256'], 'receipt_digests': receipts}
        _require(len({m['receipt_digests']['spend'] for m in models.values()}) == 1,
                 'single_allocation_required')
        _require(type(evidence_artifacts) is dict and set(evidence_artifacts) == set(categories),
                 'artifact_inventory_mismatch')
        total = 0
        for digest, raw in evidence_artifacts.items():
            _require(type(raw) is bytes and 0 < len(raw) <= MAX_ARTIFACT_BYTES, 'artifact_size')
            total += len(raw)
            _require(total <= MAX_TOTAL_BYTES and _digest(raw) == digest, 'artifact_digest_or_budget')
        bundle = {'schema_version': 1, 'scope': 'synthetic_trial_evidence', 'endpoint': DIRECT_ENDPOINT,
                  'campaign_id': plan['campaign_id'], 'manifest_sha256': expected_manifest_sha256,
                  'planned_at': plan['planned_at'], 'valid_until': valid_until,
                  'approved_cap_microusd': plan['approved_cap_microusd'], 'models': models}
        return json.dumps(bundle, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                          allow_nan=False).encode('ascii')
    except EvidenceHold:
        raise
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        raise EvidenceHold('invalid_bundle_context') from None


def _authenticate(raw, **context):
    # Use the existing independent F07 verification path, not a new signer.
    from attested_evidence import authenticate_bytes
    return authenticate_bytes(raw, **context)


def _producer_context(value):
    return (type(value) is dict and set(value) == CONTEXT_FIELDS and
            value['producer_repository'] == PRODUCER_REPOSITORY and
            type(value['producer_revision']) is str and
            re.fullmatch(r'[0-9a-f]{40}', value['producer_revision']) is not None and
            type(value['workflow']) is str and
            re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\.ya?ml', value['workflow']) is not None and
            all(type(value[k]) is int and 0 < value[k] < 2**63
                for k in ('expected_run_id', 'expected_run_attempt')))


def verify_bundle(raw, *, expected_bundle_sha256, producer_context, **cfg):
    """Authenticate exact bundle bytes using independently supplied run identity.

    The caller must provision the trusted producer context independently.
    No attestation is accepted as proof of a provider's terms or spending grant.
    """
    result = {'schema_version': 1, 'scope': 'synthetic_trial_evidence', 'disposition': 'hold',
              'producer_attestation_verified': False, 'producer_run_verified': False,
              'provider_evidence_verified': False, 'owner_approval_verified': False,
              'inference_authorized': False, 'write_authorized': False,
              'admission_authorized': False, 'reservation_released': False}
    try:
        expected = build_bundle(**cfg)
        _require(type(raw) is bytes and raw == expected and _sha(expected_bundle_sha256)
                 and _digest(raw) == expected_bundle_sha256, 'bundle_identity')
        _require(_producer_context(producer_context), 'producer_context')
        verified = _authenticate(raw, expected_digest=expected_bundle_sha256, **producer_context)
        _require(type(verified) is dict and verified.get('artifact_sha256') == expected_bundle_sha256
                 and verified.get('producer_attestation_verified') is True
                 and verified.get('producer_run_verified') is True, 'attestation_unverified')
        return {**result, 'disposition': 'producer_authenticated_for_review',
                'producer_attestation_verified': True, 'producer_run_verified': True,
                'bundle_sha256': expected_bundle_sha256}
    except EvidenceHold as error:
        return {**result, 'reason': str(error)}
    except (ValueError, TypeError, KeyError, OSError, ImportError, OverflowError, RecursionError):
        return {**result, 'reason': 'verification_unavailable'}
