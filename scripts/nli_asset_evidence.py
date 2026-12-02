"""Authenticate the exact main-run NLI asset receipt without granting model authority.

The verification job runs inside the producer workflow. Its two prerequisite
jobs must have succeeded in the selected attempt; the whole run may still be
in progress. Native certificate verification binds the unchanged archive to
that exact run, attempt, main source revision and reviewed signer workflow.
Only small receipts are read, and only after their original ZIP authenticates.
"""

import argparse
import hashlib
import io
import json
import re
import stat
import zipfile
import zlib

import nli_asset_snapshot as snapshot
from nli_asset_preflight import CANDIDATES, MODEL


REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
WORKFLOW = '.github/workflows/nli-asset-preflight.yml'
MAX_ARCHIVE = 128 * 1024
MAX_JSON = 32 * 1024
MAX_JOBS = 16
MEMBERS = ('nli-asset-preflight.json', 'nli-asset-snapshot.json')
HOLDS = {
    'model_retained': False, 'model_executed': False, 'runtime_qualified': False,
    'licence_approved': False, 'download_authorized': False, 'inference_authorized': False,
    'admission_authorized': False, 'promotion_authorized': False,
    'write_authorized': False, 'merge_authorized': False,
}


class EvidenceError(ValueError):
    """A fixed refusal reason without provider, model or private-path content."""


def _require(condition, reason):
    if not condition:
        raise EvidenceError(reason)


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _shape(value, fields):
    return type(value) is dict and set(value) == set(fields)


def _workflow(value, *, workflow=WORKFLOW):
    _require(isinstance(value, dict) and _id(value.get('id'))
             and value.get('path') == workflow and value.get('state') == 'active',
             'workflow_identity')
    return value['id']


def _run(value, *, workflow_id, revision, run_id, run_attempt, workflow=WORKFLOW):
    _require(isinstance(value, dict), 'run_identity')
    for field in ('repository', 'head_repository'):
        repo = value.get(field)
        _require(isinstance(repo, dict) and _id(repo.get('id'))
                 and repo['id'] == REPOSITORY_ID and repo.get('full_name') == REPOSITORY,
                 'run_identity')
    _require(all(_id(value.get(key)) for key in ('id', 'run_attempt', 'workflow_id'))
             and value['id'] == run_id and value['run_attempt'] == run_attempt
             and value['workflow_id'] == workflow_id and value.get('path') == workflow
             and value.get('head_sha') == revision and value.get('head_branch') == 'main'
             and value.get('event') in ('push', 'workflow_dispatch'), 'run_identity')
    _require((value.get('status') == 'in_progress' and value.get('conclusion') is None)
             or (value.get('status') == 'completed' and value.get('conclusion') == 'success'),
             'run_not_eligible')


def _jobs(value, *, revision, run_id, run_attempt, producer_jobs=('preflight', 'attest')):
    _require(isinstance(value, dict), 'jobs_incomplete')
    count, jobs = value.get('total_count'), value.get('jobs')
    _require(type(count) is int and 2 <= count <= MAX_JOBS
             and isinstance(jobs, list) and len(jobs) == count, 'jobs_incomplete')
    _require(all(isinstance(job, dict) and _id(job.get('id'))
                 and _id(job.get('run_id')) and job['run_id'] == run_id
                 and _id(job.get('run_attempt')) and job['run_attempt'] == run_attempt
                 and job.get('head_sha') == revision
                 and isinstance(job.get('name'), str) and 0 < len(job['name']) <= 100
                 for job in jobs)
             and len({job['id'] for job in jobs}) == count, 'job_identity')
    for name in producer_jobs:
        selected = [job for job in jobs if job['name'] == name]
        _require(len(selected) == 1 and selected[0].get('status') == 'completed'
                 and selected[0].get('conclusion') == 'success', 'producer_job_unsuccessful')


def _artifact(value, *, revision, run_id, run_attempt, artifact_id, sha256, artifact_prefix='nli-asset-preflight'):
    _require(isinstance(value, dict), 'artifact_identity')
    run = value.get('workflow_run')
    _require(_id(value.get('id')) and value['id'] == artifact_id
             and value.get('name') == f'{artifact_prefix}-{run_id}-{run_attempt}'
             and value.get('expired') is False
             and type(value.get('size_in_bytes')) is int and 0 < value['size_in_bytes'] <= MAX_ARCHIVE
             and value.get('digest') == 'sha256:' + sha256
             and isinstance(run, dict) and all(_id(run.get(field)) for field in
                                              ('id', 'repository_id', 'head_repository_id'))
             and run['id'] == run_id and run['repository_id'] == REPOSITORY_ID
             and run['head_repository_id'] == REPOSITORY_ID
             and run.get('head_sha') == revision and run.get('head_branch') == 'main',
             'artifact_identity')
    return value['size_in_bytes']


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def _nonfinite(_):
    raise EvidenceError('nonfinite_json')


def _read_archive(raw, *, members=MEMBERS):
    """Read two regular JSON members in memory; never extract archive paths."""
    _require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_ARCHIVE, 'archive_size')
    result = {}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            _require(len(entries) == len(members)
                     and {entry.filename for entry in entries} == set(members), 'archive_inventory')
            for entry in entries:
                _require(entry.orig_filename == entry.filename and not entry.is_dir()
                         and not entry.flag_bits & 1 and not entry.external_attr & 0x10
                         and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                         and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                         and 0 < entry.file_size <= MAX_JSON
                         and 0 < entry.compress_size <= MAX_ARCHIVE, 'archive_inventory')
                with archive.open(entry) as stream:
                    content = stream.read(MAX_JSON + 1)
                _require(len(content) == entry.file_size and len(content) <= MAX_JSON, 'archive_size')
                value = json.loads(content.decode('utf-8'), object_pairs_hook=_unique,
                                   parse_constant=_nonfinite)
                _require(type(value) is dict, 'receipt_shape')
                result[entry.filename] = value
    except EvidenceError:
        raise
    except (ValueError, OSError, RuntimeError, EOFError, zipfile.BadZipFile, RecursionError, zlib.error):
        raise EvidenceError('invalid_archive') from None
    return result


def _metadata(value):
    fields = ('schema_version', 'metadata_verified', 'candidates', 'model_executed',
              'admission_authorized', 'promotion_authorized', 'write_authorized')
    _require(_shape(value, fields) and type(value['schema_version']) is int
             and value['schema_version'] == 1 and value['metadata_verified'] is True
             and all(value[field] is False for field in
                     ('model_executed', 'admission_authorized', 'promotion_authorized', 'write_authorized'))
             and _shape(value['candidates'], CANDIDATES), 'metadata_receipt_invalid')
    row_fields = ('id', 'revision', 'metadata_verified', 'small_file_sha256', 'model_file_bytes',
                  'tokenizer_file_bytes', 'declared_licence', 'configuration_label_mapping_verified',
                  'separate_licence_file_observed', 'weights_downloaded', 'tokenizer_downloaded',
                  'model_executed', 'licence_approved', 'admission_authorized', 'promotion_authorized')
    for label, pin in CANDIDATES.items():
        row = value['candidates'][label]
        _require(_shape(row, row_fields) and row['id'] == pin['id'] and row['revision'] == pin['revision']
                 and row['metadata_verified'] is True and row['configuration_label_mapping_verified'] is True
                 and row['declared_licence'] == 'apache-2.0'
                 and type(row['separate_licence_file_observed']) is bool
                 and type(row['model_file_bytes']) is int and row['model_file_bytes'] == pin['files'][MODEL][0]
                 and type(row['tokenizer_file_bytes']) is int
                 and row['tokenizer_file_bytes'] == pin['files']['tokenizer.json'][0]
                 and _shape(row['small_file_sha256'], ('README.md', 'config.json'))
                 and all(_matches(digest, r'[0-9a-f]{64}') for digest in row['small_file_sha256'].values())
                 and all(row[field] is False for field in
                         ('weights_downloaded', 'tokenizer_downloaded', 'model_executed', 'licence_approved',
                          'admission_authorized', 'promotion_authorized')), 'metadata_receipt_invalid')
    minilm = value['candidates']['minilm']
    config = next(row for row in snapshot.expected_files() if row['path'] == 'config.json')
    _require(minilm['small_file_sha256']['config.json'] == config['sha256'], 'metadata_config_mismatch')
    return hashlib.sha256(snapshot.canonical_json(minilm)).hexdigest()


def verify_archive(get, download, authenticate, validate, *, repository, repository_id, revision,
                   run_id, run_attempt, artifact_id, sha256, workflow=WORKFLOW,
                   producer_jobs=('preflight', 'attest'), artifact_prefix='nli-asset-preflight', members=MEMBERS):
    """Shared authentication, bounded parsing and fresh recheck for fixed consumers.

    Policy arguments are supplied by reviewed code, never receipt or CLI inputs.
    Only the two exact repository-owned canaries are supported.
    """
    policy = (workflow, producer_jobs, artifact_prefix, members)
    _require(policy in ((WORKFLOW, ('preflight', 'attest'), 'nli-asset-preflight', MEMBERS),
                        ('.github/workflows/nli-wheel-lock-canary.yml', ('candidate', 'attest'),
                         'nli-model-load', ('nli-model-load.json',))), 'unsupported_evidence_policy')
    _require(repository == REPOSITORY and type(repository_id) is int and repository_id == REPOSITORY_ID
             and _matches(revision, r'[0-9a-f]{40}') and _matches(sha256, r'[0-9a-f]{64}')
             and all(_id(value) for value in (run_id, run_attempt, artifact_id)), 'invalid_trusted_context')
    prefix = f'repos/{repository}/actions'
    workflow_id = _workflow(get(f'{prefix}/workflows/{workflow.rsplit("/", 1)[1]}', {}), workflow=workflow)
    run_context = dict(revision=revision, run_id=run_id, run_attempt=run_attempt)
    artifact_context = dict(run_context, artifact_id=artifact_id, sha256=sha256, artifact_prefix=artifact_prefix)
    run_path = f'{prefix}/runs/{run_id}'
    jobs_path = f'{run_path}/attempts/{run_attempt}/jobs'
    artifact_path = f'{prefix}/artifacts/{artifact_id}'
    run = get(run_path, {})
    _run(run, workflow_id=workflow_id, workflow=workflow, **run_context)
    _jobs(get(jobs_path, {'per_page': 100, 'page': 1}), producer_jobs=producer_jobs, **run_context)
    size = _artifact(get(artifact_path, {}), **artifact_context)
    raw = download(f'{artifact_path}/zip', MAX_ARCHIVE)
    _require(isinstance(raw, bytes) and len(raw) == size and 0 < len(raw) <= MAX_ARCHIVE, 'archive_size')
    _require(hashlib.sha256(raw).hexdigest() == sha256, 'archive_digest_mismatch')
    try:
        verified = authenticate(raw, expected_digest=sha256, producer_repository=repository,
                                producer_revision=revision, workflow=workflow.rsplit('/', 1)[1],
                                expected_run_id=run_id, expected_run_attempt=run_attempt)
    except ValueError:
        raise EvidenceError('asset_attestation_unverified') from None
    _require(isinstance(verified, dict) and verified.get('producer_attestation_verified') is True
             and verified.get('producer_run_verified') is True and verified.get('artifact_sha256') == sha256,
             'asset_attestation_unverified')

    validate(_read_archive(raw, members=members))

    # A rerun or expired/replaced artifact cannot qualify using observations
    # made before signature verification. Success of the current verifier is
    # intentionally not a prerequisite for that verifier's own receipt.
    refreshed = get(run_path, {})
    _run(refreshed, workflow_id=workflow_id, workflow=workflow, **run_context)
    _require(refreshed['event'] == run['event'], 'run_changed')
    _jobs(get(jobs_path, {'per_page': 100, 'page': 1}), producer_jobs=producer_jobs, **run_context)
    _require(_artifact(get(artifact_path, {}), **artifact_context) == size, 'artifact_changed')
    return {'producer_run_id': run_id, 'producer_run_attempt': run_attempt, 'producer_revision': revision,
            'artifact_id': artifact_id, 'archive_sha256': sha256,
            'producer_attestation_verified': True, 'producer_run_verified': True}


def verify_snapshot(get, download, authenticate, *, repository, repository_id, revision,
                    run_id, run_attempt, artifact_id, sha256):
    """Authenticate exact provider bytes before validating any payload claims."""
    def validate(receipts):
        metadata_digest = _metadata(receipts[MEMBERS[0]])
        receipt = receipts[MEMBERS[1]]
        try:
            snapshot.validate_receipt(receipt, revision=revision, source_files_sha256=snapshot.source_hashes())
        except ValueError:
            raise EvidenceError('snapshot_receipt_invalid') from None
        _require(receipt['metadata_receipt_sha256'] == metadata_digest, 'metadata_receipt_mismatch')

    binding = verify_archive(get, download, authenticate, validate, repository=repository,
                             repository_id=repository_id, revision=revision, run_id=run_id,
                             run_attempt=run_attempt, artifact_id=artifact_id, sha256=sha256)
    return {'schema_version': 1, 'scope': 'signed_nli_asset_snapshot', 'reason': None,
            **binding,
            'source_files_verified': True, 'asset_receipt_verified': True, **HOLDS}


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
    args = parser.parse_args(argv)
    try:
        result = verify_snapshot(gh_get, lambda path, limit: gh_read(path, {}, limit), authenticate_bytes,
                                 **vars(args))
    except (ValueError, OSError, TypeError, RecursionError) as exc:
        result = {'schema_version': 1, 'scope': 'signed_nli_asset_snapshot',
                  'reason': str(exc) if isinstance(exc, EvidenceError) else 'evidence_unavailable',
                  'producer_attestation_verified': False, 'producer_run_verified': False,
                  'source_files_verified': False, 'asset_receipt_verified': False, **HOLDS}
        print(json.dumps(result, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
