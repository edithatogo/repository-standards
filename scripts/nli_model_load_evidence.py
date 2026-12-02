"""Authenticate the fixed main-run load-only canary; grant no inference authority."""

import argparse
import json

import nli_asset_evidence as evidence
import nli_model_load_canary as canary


WORKFLOW = '.github/workflows/nli-wheel-lock-canary.yml'
MEMBERS = ('nli-model-load.json',)
HOLDS = {key: False for key in canary.HOLDS if key != 'provenance_authenticated'}


def verify_load(get, download, authenticate, **context):
    def validate(receipts):
        try:
            canary.validate_receipt(receipts[MEMBERS[0]], revision=context['revision'],
                                    sources=canary.source_hashes())
        except (ValueError, TypeError, KeyError):
            raise evidence.EvidenceError('load_receipt_invalid') from None

    binding = evidence.verify_archive(get, download, authenticate, validate, **context,
                                      workflow=WORKFLOW, producer_jobs=('candidate', 'attest'),
                                      artifact_prefix='nli-model-load', members=MEMBERS)
    return {'schema_version': 1, 'scope': 'signed_nli_model_load', 'reason': None,
            **binding, 'source_files_verified': True, 'load_receipt_verified': True,
            'load_only_qualified': True, **HOLDS}


def main(argv=None):
    from attested_evidence import authenticate_bytes
    from inventory_coverage import gh_get, gh_read

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--repository-id', required=True, type=int)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--run-id', required=True, type=int)
    parser.add_argument('--run-attempt', required=True, type=int)
    parser.add_argument('--artifact-id', required=True, type=int)
    parser.add_argument('--sha256', required=True)
    try:
        result = verify_load(gh_get, lambda path, limit: gh_read(path, {}, limit), authenticate_bytes,
                             **vars(parser.parse_args(argv)))
    except (ValueError, OSError, TypeError, RecursionError) as error:
        result = {'schema_version': 1, 'scope': 'signed_nli_model_load',
                  'reason': str(error) if isinstance(error, evidence.EvidenceError) else 'evidence_unavailable',
                  'producer_attestation_verified': False, 'producer_run_verified': False,
                  'source_files_verified': False, 'load_receipt_verified': False,
                  'load_only_qualified': False, **HOLDS}
        print(json.dumps(result, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
