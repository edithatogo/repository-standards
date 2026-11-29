"""Authenticate exact evidence bytes with the installed trusted GitHub CLI.

Only non-reusable, main-branch GitHub-hosted producers are supported initially.
The caller must obtain the expected digest and producer identity independently.
No payload claims, current snapshot, authorization or scientific validity follow
from a producer attestation. The CLI installation/configuration is trusted.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from bounded_process import ProcessError, run_bounded


MAX_BYTES = 16 * 1024 * 1024
MAX_VERIFICATION_OUTPUT = 256 * 1024


class AttestationError(ValueError):
    """Fixed reason code without untrusted content or CLI output."""


def matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_json_key')
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError('nonfinite_json_constant')


def _verify_run(output, *, invocation, digest):
    """Use the verified certificate's OIDC identity, never workflow predicates."""
    if not isinstance(output, bytes) or not 0 < len(output) <= MAX_VERIFICATION_OUTPUT:
        raise AttestationError('attestation_result_invalid')
    try:
        results = json.loads(output, object_pairs_hook=_unique_pairs, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise AttestationError('attestation_result_invalid') from None
    if not isinstance(results, list) or not 0 < len(results) <= 10:
        raise AttestationError('attestation_result_invalid')
    matched = False
    for result in results:
        try:
            verified = result['verificationResult']
            certificate = verified['signature']['certificate']
            actual_invocation = certificate['runInvocationURI']
            subjects = verified['statement']['subject']
            if (not isinstance(actual_invocation, str) or not actual_invocation
                    or not isinstance(subjects, list) or not subjects
                    or any(not isinstance(subject, dict) or not isinstance(subject.get('digest'), dict)
                           for subject in subjects)):
                raise ValueError('invalid_verified_result')
        except (KeyError, TypeError, ValueError):
            raise AttestationError('attestation_result_invalid') from None
        if actual_invocation == invocation and any(subject['digest'].get('sha256') == digest
                                                   for subject in subjects):
            matched = True
    if not matched:
        raise AttestationError('attestation_run_mismatch')


def authenticate_bytes(raw, *, expected_digest, producer_repository, producer_revision, workflow,
                       expected_run_id=None, expected_run_attempt=None):
    run_bound = expected_run_id is not None or expected_run_attempt is not None
    if (not matches(expected_digest, r'[0-9a-f]{64}')
            or not matches(producer_repository, r'[A-Za-z0-9][A-Za-z0-9-]{0,99}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}')
            or not matches(producer_revision, r'[0-9a-f]{40}')
            or not matches(workflow, r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\.ya?ml')
            or (run_bound and any(type(value) is not int or not 0 < value < 2**63
                                  for value in (expected_run_id, expected_run_attempt)))):
        raise AttestationError('invalid_trusted_context')
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise AttestationError('artifact_size')
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_digest:
        raise AttestationError('digest_mismatch')
    try:
        with tempfile.TemporaryDirectory(prefix='evidence-verification-') as directory:
            artifact = Path(directory) / 'artifact.json'
            artifact.write_bytes(raw)
            args = ['gh', 'attestation', 'verify', str(artifact),
                    '--hostname', 'github.com', '--repo', producer_repository,
                    '--source-digest', producer_revision, '--signer-digest', producer_revision,
                    '--source-ref', 'refs/heads/main',
                    '--signer-workflow', f'{producer_repository}/.github/workflows/{workflow}',
                    '--cert-oidc-issuer', 'https://token.actions.githubusercontent.com',
                    '--predicate-type', 'https://slsa.dev/provenance/v1',
                    '--digest-alg', 'sha256', '--deny-self-hosted-runners', '--limit', '10']
            env = dict(os.environ, GH_HOST='github.com', GH_PROMPT_DISABLED='1',
                       GH_NO_UPDATE_NOTIFIER='1', GH_NO_EXTENSION_UPDATE_NOTIFIER='1')
            if run_bound:
                output = run_bounded(args + ['--format', 'json'], cwd=directory, env=env,
                                     limit=MAX_VERIFICATION_OUTPUT, timeout=120)
                invocation = (f'https://github.com/{producer_repository}/actions/runs/'
                              f'{expected_run_id}/attempts/{expected_run_attempt}')
                _verify_run(output, invocation=invocation, digest=digest)
            else:
                result = subprocess.run(args, cwd=directory, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=120, check=False)
                if result.returncode != 0:
                    raise AttestationError('attestation_unverified')
            if artifact.read_bytes() != raw:
                raise AttestationError('attestation_unverified')
    except (OSError, subprocess.SubprocessError, ProcessError):
        raise AttestationError('attestation_unverified') from None
    return {'artifact_sha256': digest, 'producer_attestation_verified': True,
            'producer_run_verified': run_bound, 'snapshot_verified': False, 'write_authorized': False}


def inspect_attested_receipt(raw, *, expected_digest, producer_repository, producer_revision,
                             workflow, repository, revision, required_checks, not_before, now):
    """Validate claims against trusted context, then authenticate those exact bytes."""
    from verify_receipt import inspect_receipt

    result = inspect_receipt(raw, expected_digest=expected_digest, repository=repository,
                             revision=revision, required_checks=required_checks,
                             not_before=not_before, now=now)
    return {**result, **authenticate_bytes(raw, expected_digest=expected_digest,
            producer_repository=producer_repository, producer_revision=producer_revision,
            workflow=workflow)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--producer-repository', required=True)
    parser.add_argument('--producer-revision', required=True)
    parser.add_argument('--workflow', required=True)
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--run-attempt', type=int)
    args = parser.parse_args(argv)
    try:
        with args.artifact.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        result = authenticate_bytes(raw, expected_digest=args.sha256,
                                    producer_repository=args.producer_repository,
                                    producer_revision=args.producer_revision, workflow=args.workflow,
                                    expected_run_id=args.run_id, expected_run_attempt=args.run_attempt)
    except (OSError, AttestationError) as error:
        print(json.dumps({'reason': str(error) if isinstance(error, AttestationError) else 'artifact_unavailable',
                          'producer_attestation_verified': False, 'producer_run_verified': False,
                          'snapshot_verified': False,
                          'write_authorized': False}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
