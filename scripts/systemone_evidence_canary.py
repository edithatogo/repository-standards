"""Fixed synthetic System One evidence attestation canary; no inference or spending."""
import argparse
import hashlib
import json
import os
import re

from attested_evidence import AttestationError, authenticate_bytes
from decision_systemone import PREFERRED_MODEL
from systemone_hosted_probe import DIRECT_ENDPOINT, PROVIDER, RECEIPTS
from systemone_probe_campaign import plan_campaign
from systemone_trial_evidence import PRODUCER_REPOSITORY, build_bundle, verify_bundle

WORKFLOW = 'systemone-evidence-canary.yml'
NOW = '2026-12-06T05:00:00Z'
OBSERVED = '2026-12-06T05:10:00Z'
EXPIRES = '2026-12-06T06:00:00Z'
DENIED = ('provider_evidence_verified', 'owner_approval_verified', 'inference_authorized',
          'write_authorized', 'admission_authorized', 'reservation_released')


class CanaryError(ValueError):
    """Fixed diagnostic, never raw provider or verifier output."""


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _fixture_config(*, revision, run_id, run_attempt):
    if (type(revision) is not str or re.fullmatch(r'[0-9a-f]{40}', revision) is None
            or type(run_id) is not int or not 0 < run_id < 2**63
            or type(run_attempt) is not int or not 0 < run_attempt < 2**63 - 1):
        raise CanaryError('invalid_run_identity')
    # A different run, attempt or revision commits different bytes. Times,
    # prices and all receipts are invented fixture values, not observations.
    identity = f'{revision}:{run_id}:{run_attempt}'
    artifacts = {category: f'Synthetic source for {category}; {identity}'.encode('ascii')
                 for category in RECEIPTS}
    evidence = {'provider': PROVIDER, 'endpoint': DIRECT_ENDPOINT, 'model': PREFERRED_MODEL,
                'provider_version': 'synthetic-canary-1',
                'observed_at': '2026-12-06T04:00:00Z', 'valid_until': '2026-12-07T04:00:00Z',
                'input_price_microusd_per_million': 42000,
                'output_price_microusd_per_million': 0, 'max_billable_input_tokens': 4096,
                'receipt_digests': {category: _digest(raw) for category, raw in artifacts.items()}}
    cfg = {'campaign_id': _digest(('systemone-evidence-canary:' + identity).encode('ascii')),
           'evidence_by_model': {PREFERRED_MODEL: evidence}, 'approved_cap_microusd': 173,
           'now': NOW}
    plan = plan_campaign(**cfg)
    return {**cfg, 'expected_manifest_sha256': plan['manifest_sha256'],
            'evidence_artifacts': {_digest(raw): raw for raw in artifacts.values()},
            'valid_until': EXPIRES, 'observed_now': OBSERVED}


def produce(*, revision, run_id, run_attempt):
    """Build exact run-specific fabricated bytes without any external request."""
    return build_bundle(**_fixture_config(revision=revision, run_id=run_id,
                                         run_attempt=run_attempt))


def verify(*, revision, run_id, run_attempt, expected_digest):
    """Reconstruct, verify exact producer/run, require a wrong-attempt negative."""
    cfg = _fixture_config(revision=revision, run_id=run_id, run_attempt=run_attempt)
    raw = build_bundle(**cfg)
    digest = _digest(raw)
    if type(expected_digest) is not str or expected_digest != digest:
        raise CanaryError('producer_digest_mismatch')
    context = {'producer_repository': PRODUCER_REPOSITORY, 'producer_revision': revision,
               'workflow': WORKFLOW, 'expected_run_id': run_id, 'expected_run_attempt': run_attempt}

    def positive():
        result = verify_bundle(raw, expected_bundle_sha256=digest, producer_context=context, **cfg)
        if (type(result) is not dict or result.get('disposition') != 'producer_authenticated_for_review'
                or result.get('bundle_sha256') != digest
                or result.get('producer_attestation_verified') is not True
                or result.get('producer_run_verified') is not True
                or any(result.get(key) is not False for key in DENIED)):
            raise CanaryError('positive_verification_failed')

    positive()
    try:
        authenticate_bytes(raw, expected_digest=digest,
                           **{**context, 'expected_run_attempt': run_attempt + 1})
    except AttestationError as error:
        # A generic outage or an unclassified failure is not a qualified
        # negative. Require the verified certificate invocation mismatch.
        if str(error) != 'attestation_run_mismatch':
            raise CanaryError('wrong_attempt_unclassified') from None
    else:
        raise CanaryError('wrong_attempt_accepted')
    positive()
    return {'schema_version': 1, 'scope': 'synthetic_evidence_provenance_canary',
            'disposition': 'fixture_provenance_verified', 'bundle_sha256': digest,
            'producer_revision': revision, 'run_id': run_id, 'run_attempt': run_attempt,
            'producer_attestation_verified': True, 'producer_run_verified': True,
            'wrong_attempt_rejected': True, 'positive_recheck_passed': True,
            'producer_run_completed_verified': False, 'model_executed': False,
            'verified_actual_billed_microusd': None, **dict.fromkeys(DENIED, False)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('produce', 'verify'))
    args = parser.parse_args(argv)
    try:
        if (os.environ.get('GITHUB_REPOSITORY') != PRODUCER_REPOSITORY
                or os.environ.get('GITHUB_REF') != 'refs/heads/main'):
            raise CanaryError('protected_main_required')
        context = {'revision': os.environ.get('GITHUB_SHA'),
                   'run_id': int(os.environ.get('GITHUB_RUN_ID', '0')),
                   'run_attempt': int(os.environ.get('GITHUB_RUN_ATTEMPT', '0'))}
        if args.operation == 'produce':
            print(_digest(produce(**context)))
        else:
            print(json.dumps(verify(expected_digest=os.environ.get('EXPECTED_BUNDLE_SHA256'),
                                    **context), sort_keys=True, allow_nan=False))
    except (ValueError, TypeError, OSError, KeyError, ImportError, OverflowError):
        if args.operation == 'verify':
            print(json.dumps({'scope': 'synthetic_evidence_provenance_canary', 'disposition': 'hold',
                              'reason': 'canary_unverified', 'model_executed': False,
                              **dict.fromkeys(DENIED, False)}, sort_keys=True))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
