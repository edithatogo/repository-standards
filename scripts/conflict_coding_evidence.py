"""Authenticate an exact main-run development archive, never task admission.

The existing native GitHub attestation verifier owns signature verification.
This fixed producer receiver binds independently supplied run/source/artifact
identities to fresh provider metadata. Payloads are not parsed or executed;
their task results and operational acceptance require separate review.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
WORKFLOW = '.github/workflows/conflict-coding-development.yml'
JOBS = ('offline-contract', 'native-development', 'attest-development', 'verify-development')
MAX_ARCHIVE = 8 * 1024 * 1024
AUTHORITY = ('task_qualified', 'runtime_qualified', 'independent_labels_verified',
             'admission_authorized', 'live_execution_authorized', 'write_authorized', 'merge_authorized')


class EvidenceError(ValueError):
    """Fixed refusal reason; never provider output, input bytes or local paths."""


def _require(condition, reason):
    if not condition:
        raise EvidenceError(reason)


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _hex(value, length):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % length, value) is not None


def _retain(directory_fd, name, raw):
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory_fd)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _run(value, *, revision, run_id, run_attempt, workflow_id):
    _require(type(value) is dict, 'run_identity')
    for key in ('repository', 'head_repository'):
        repository = value.get(key)
        _require(type(repository) is dict and type(repository.get('id')) is int
                 and repository['id'] == REPOSITORY_ID and repository.get('full_name') == REPOSITORY,
                 'run_identity')
    _require(all(_id(value.get(key)) for key in ('id', 'run_attempt', 'workflow_id'))
             and value['id'] == run_id and value['run_attempt'] == run_attempt
             and value['workflow_id'] == workflow_id and value.get('path') == WORKFLOW
             and value.get('head_sha') == revision and value.get('head_branch') == 'main'
             and value.get('event') == 'workflow_dispatch', 'run_identity')
    _require((value.get('status') == 'in_progress' and value.get('conclusion') is None)
             or (value.get('status') == 'completed' and value.get('conclusion') in ('success', 'failure')),
             'run_not_eligible')


def _jobs(value, *, revision, run_id, run_attempt):
    _require(type(value) is dict and type(value.get('total_count')) is int
             and value['total_count'] == len(JOBS) and type(value.get('jobs')) is list
             and len(value['jobs']) == len(JOBS), 'jobs_incomplete')
    jobs = value['jobs']
    _require(all(type(job) is dict and _id(job.get('id')) and _id(job.get('run_id'))
                 and job['run_id'] == run_id and _id(job.get('run_attempt'))
                 and job['run_attempt'] == run_attempt and job.get('head_sha') == revision
                 and type(job.get('name')) is str for job in jobs)
             and len({job['id'] for job in jobs}) == len(JOBS)
             and {job['name'] for job in jobs} == set(JOBS), 'job_identity')
    selected = {job['name']: job for job in jobs}
    for name in JOBS[:-1]:
        allowed = ('success', 'failure') if name == 'native-development' else ('success',)
        _require(selected[name].get('status') == 'completed'
                 and selected[name].get('conclusion') in allowed, 'producer_job_incomplete')
    # A failed collection is retained as failure, never promoted by its signature.
    return {name: (selected[name]['id'], selected[name]['conclusion']) for name in JOBS[:-1]}


def _artifact(value, *, revision, run_id, run_attempt, artifact_id, sha256):
    _require(type(value) is dict, 'artifact_identity')
    run = value.get('workflow_run')
    _require(_id(value.get('id')) and value['id'] == artifact_id
             and value.get('name') == f'conflict-coding-development-{run_id}-{run_attempt}'
             and value.get('expired') is False and type(value.get('size_in_bytes')) is int
             and 0 < value['size_in_bytes'] <= MAX_ARCHIVE and value.get('digest') == 'sha256:' + sha256
             and type(run) is dict and all(_id(run.get(key)) for key in
                 ('id', 'repository_id', 'head_repository_id'))
             and run['id'] == run_id and run['repository_id'] == run['head_repository_id'] == REPOSITORY_ID
             and run.get('head_sha') == revision and run.get('head_branch') == 'main', 'artifact_identity')
    return value['size_in_bytes']


def verify_archive(get, download, authenticate, *, repository, repository_id, revision,
                   run_id, run_attempt, artifact_id, sha256):
    """Authenticate original bytes; trusted callbacks are not supplied by PR inputs.

    A signed archive can contain failed, partial or invalid results. No payload
    claim establishes inference, correctness, containment, admission or rights.
    The CLI uses the existing provider transport and native signature verifier.
    """
    _require(repository == REPOSITORY and type(repository_id) is int and repository_id == REPOSITORY_ID
             and _hex(revision, 40) and _hex(sha256, 64)
             and all(_id(value) for value in (run_id, run_attempt, artifact_id))
             and run_attempt == 1 and all(callable(fn) for fn in (get, download, authenticate)),
             'invalid_trusted_context')
    prefix = f'repos/{REPOSITORY}/actions'
    workflow = get(prefix + '/workflows/conflict-coding-development.yml', {})
    _require(type(workflow) is dict and _id(workflow.get('id'))
             and workflow.get('path') == WORKFLOW and workflow.get('state') == 'active', 'workflow_identity')
    context = dict(revision=revision, run_id=run_id, run_attempt=run_attempt)
    artifact_context = dict(context, artifact_id=artifact_id, sha256=sha256)
    run_path = prefix + f'/runs/{run_id}'
    jobs_path = run_path + f'/attempts/{run_attempt}/jobs'
    artifact_path = prefix + f'/artifacts/{artifact_id}'
    _run(get(run_path, {}), workflow_id=workflow['id'], **context)
    jobs = _jobs(get(jobs_path, {'per_page': 100, 'page': 1}), **context)
    size = _artifact(get(artifact_path, {}), **artifact_context)
    raw = download(artifact_path + '/zip', MAX_ARCHIVE)
    _require(type(raw) is bytes and len(raw) == size, 'archive_size')
    _require(hashlib.sha256(raw).hexdigest() == sha256, 'archive_digest_mismatch')
    try:
        verified = authenticate(raw, expected_digest=sha256, producer_repository=REPOSITORY,
                                producer_revision=revision, workflow=WORKFLOW.rsplit('/', 1)[1],
                                expected_run_id=run_id, expected_run_attempt=run_attempt)
    except ValueError:
        raise EvidenceError('archive_attestation_unverified') from None
    _require(type(verified) is dict and verified.get('producer_attestation_verified') is True
             and verified.get('producer_run_verified') is True
             and verified.get('artifact_sha256') == sha256, 'archive_attestation_unverified')
    _run(get(run_path, {}), workflow_id=workflow['id'], **context)
    _require(_jobs(get(jobs_path, {'per_page': 100, 'page': 1}), **context) == jobs, 'producer_jobs_changed')
    _require(_artifact(get(artifact_path, {}), **artifact_context) == size, 'artifact_changed')
    return dict(schema_version=1, scope='authenticated_conflict_development_archive',
                status='archive_authenticated', reason=None, producer_repository=REPOSITORY,
                producer_repository_id=REPOSITORY_ID, producer_revision=revision,
                producer_run_id=run_id, producer_run_attempt=run_attempt,
                artifact_id=artifact_id, archive_sha256=sha256, archive_bytes=size,
                native_job_id=jobs['native-development'][0],
                native_job_conclusion=jobs['native-development'][1],
                producer_attestation_verified=True, producer_run_verified=True,
                payload_evaluated=False, snapshot_verified=False, **dict.fromkeys(AUTHORITY, False))


def main(argv=None):
    from attested_evidence import authenticate_bytes
    from inventory_coverage import gh_get, gh_read

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repository', 'revision', 'sha256'):
        parser.add_argument('--' + name, required=True)
    for name in ('repository-id', 'run-id', 'run-attempt', 'artifact-id'):
        parser.add_argument('--' + name, required=True, type=int)
    parser.add_argument('--output-directory', required=True, type=Path)
    args = vars(parser.parse_args(argv))
    directory = args.pop('output_directory').absolute()
    trusted = False
    directory_fd = None
    retained = None
    try:
        _require(directory.resolve(strict=True) == directory, 'unsafe_output_directory')
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        owner = os.fstat(directory_fd)
        _require(owner.st_uid == os.getuid() and not owner.st_mode & 0o077
                 and not os.listdir(directory_fd), 'unsafe_output_directory')
        trusted = True

        def download(path, limit):
            nonlocal retained
            raw = gh_read(path, {}, limit)
            _retain(directory_fd, 'original.zip', raw)
            retained = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            return raw

        report = verify_archive(gh_get, download, authenticate_bytes, **args)
        code = 0
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as error:
        report = dict(schema_version=1, scope='authenticated_conflict_development_archive',
                      status='held', reason=str(error) if isinstance(error, EvidenceError) else 'evidence_unavailable',
                      producer_attestation_verified=False, producer_run_verified=False,
                      payload_evaluated=False, snapshot_verified=False, **dict.fromkeys(AUTHORITY, False))
        code = 2
    report.update(producer_repository=args['repository'] if args['repository'] == REPOSITORY else None,
                  producer_repository_id=args['repository_id'] if _id(args['repository_id']) else None,
                  producer_revision=args['revision'] if _hex(args['revision'], 40) else None,
                  producer_run_id=args['run_id'] if _id(args['run_id']) else None,
                  producer_run_attempt=args['run_attempt'] if _id(args['run_attempt']) else None,
                  artifact_id=args['artifact_id'] if _id(args['artifact_id']) else None,
                  expected_archive_sha256=args['sha256'] if _hex(args['sha256'], 64) else None)
    report['retained_original'] = retained
    raw = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    try:
        if trusted:
            _retain(directory_fd, 'verification.json', raw)
    finally:
        if directory_fd is not None:
            os.close(directory_fd)
    print(raw.decode(), end='')
    return code


if __name__ == '__main__':
    raise SystemExit(main())
