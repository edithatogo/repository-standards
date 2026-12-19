"""Assemble exact offline proposals and run explicitly trusted Python checks.

No consumer code, command, plugin or validator is loaded from repository inputs.
The callable API is for a trusted supervising application, not a Python sandbox;
the supervisor must bound its execution. The CLI only assembles a candidate tree.
No checkout, remote freshness, general consumer-suite acceptance or writer is added.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from types import MappingProxyType

import merge_conflict_batch as batch
import merge_conflict_candidate as candidate
import merge_conflict_repair as repair


MAX_CHECKS = 32
MAX_READ_CALLS = 64
MAX_READ_BYTES = 4 * 1024 * 1024


class VerificationError(ValueError):
    """Fixed diagnostics, without source, local paths or callback output."""


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _label(value):
    return type(value) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', value) is not None


def _unchanged_refs(git, refs):
    if git.required('for-each-ref', '--format=%(refname) %(objectname)') != refs:
        raise VerificationError('local_refs_changed')


def _assemble(*, repo, head, base, allowed_paths, candidate_bytes, candidate_sha256):
    if (type(candidate_bytes) is not bytes or not 0 < len(candidate_bytes) <= batch.MAX_RESULT_BYTES
            or type(candidate_sha256) is not str or re.fullmatch(r'[0-9a-f]{64}', candidate_sha256) is None
            or _sha(candidate_bytes) != candidate_sha256):
        raise VerificationError('candidate_digest_mismatch')
    try:
        proposal = batch._json(candidate_bytes)
        target = {'head': head, 'base': base, 'allowed_paths': allowed_paths}
        if batch._receipt(proposal, target) != 'candidate':
            raise VerificationError('candidate_unavailable')
        if not candidate.valid_sha(head) or not candidate.valid_sha(base):
            raise VerificationError('invalid_revision')
        git = candidate._Git(candidate._store(repo))
        ancestor, inventories, refs = candidate._preflight(git, head, base)
        if proposal['ancestor_sha'] != ancestor:
            raise VerificationError('ancestor_binding_mismatch')
        code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z', head, base)
        if code == 0:
            tree = raw.split(b'\0', 1)[0].decode('ascii')
            if (not candidate.valid_sha(tree) or proposal['disposition'] != 'native_candidate_tree'
                    or proposal['native_tree_sha'] != tree):
                raise VerificationError('native_tree_binding_mismatch')
            paths = []
        elif code == 1:
            tree, paths = candidate._conflicts(raw)
            if proposal['disposition'] != 'repair_candidate' or proposal['conflicted_tree_sha'] != tree:
                raise VerificationError('native_tree_binding_mismatch')
        else:
            raise VerificationError('unsupported_native_result')
        replacements = {item['path']: item for item in proposal['candidate_files']}
        if set(replacements) != set(paths):
            raise VerificationError('conflict_path_mismatch')
        expected = candidate._tree(git, tree)
        candidate._blob_limits(git, (expected,), source_inventories=inventories)
        updates, total = [], 0
        for path in paths:
            if path not in expected or any(path not in inventory for inventory in inventories.values()):
                raise VerificationError('missing_conflict_stage')
            stages = {name: inventory[path] for name, inventory in inventories.items()}
            source = {name: candidate._blob(git, item) for name, item in stages.items()}
            checked = repair.validate_candidate(
                replacements[path], path=path, allowed_paths=allowed_paths, **source,
                modes=tuple(stages[name][0] for name in repair.INPUTS))
            if checked['disposition'] != 'candidate' or type(checked['candidate']['content']) is not str:
                raise VerificationError('candidate_validation_failed')
            content = checked['candidate']['content'].encode('utf-8')
            total += len(content)
            if total > candidate.MAX_PROPOSAL_BYTES:
                raise VerificationError('proposal_budget')
            oid = git.required('hash-object', '-w', '--stdin', data=content).strip().decode('ascii')
            actual = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content,
                                  usedforsecurity=False).hexdigest()
            if oid != actual or candidate._blob(git, ('100644', 'blob', oid)) != content:
                raise VerificationError('assembled_blob_mismatch')
            expected[path] = ('100644', 'blob', oid)
            updates.append(f'100644 {oid}\t{path}\0'.encode('utf-8'))
        # Native index operations preserve the whole merge tree without a checkout,
        # filters or a second hand-written tree builder. The index is private and
        # temporary, never the input store's or a consumer working clone's index.
        if updates:
            with tempfile.TemporaryDirectory(prefix='merge-verify-index-') as directory:
                git.env['GIT_INDEX_FILE'] = str(Path(directory) / 'index')
                index_options = ('-c', 'core.splitIndex=false', '-c', 'core.sparseCheckout=false',
                                 '-c', 'index.sparse=false', '-c', 'core.untrackedCache=false')
                try:
                    git.required(*index_options, 'read-tree', tree)
                    git.required(*index_options, 'update-index', '-z', '--index-info', data=b''.join(updates))
                    tree = git.required(*index_options, 'write-tree').strip().decode('ascii')
                finally:
                    git.env.pop('GIT_INDEX_FILE', None)
        if not candidate.valid_sha(tree) or candidate._tree(git, tree) != expected:
            raise VerificationError('assembled_tree_mismatch')
        candidate._blob_limits(git, (expected,), source_inventories=inventories)
        _unchanged_refs(git, refs)
    except VerificationError:
        raise
    except (candidate.CandidateError, batch.BatchError, repair.RepairRefusal,
            OSError, ValueError, TypeError, KeyError, RecursionError):
        raise VerificationError('candidate_assembly_refused') from None
    report = {
        'schema_version': 1, 'mode': 'offline_candidate_assembly', 'disposition': 'assembled',
        'reason': None, 'head_sha': head, 'base_sha': base, 'ancestor_sha': ancestor,
        'candidate_sha256': candidate_sha256, 'assembled_tree_sha': tree,
        'structural_validation_passed': True, 'requires_independent_verification': True,
        'remote_freshness_verified': False, 'evidence_authenticated': False,
        'consumer_suite_verified': False, 'sandbox_qualified': False,
        'write_authorized': False, 'merge_authorized': False,
    }
    return report, git, expected, refs


def assemble_candidate(**arguments):
    """Recompute the native merge and assemble a complete tree, without acceptance."""
    report, _, _, _ = _assemble(**arguments)
    return report


def verify_candidate(*, verifier, verifier_identity, required_checks, **arguments):
    """Run a caller-selected trusted callable on an immutable assembled-tree view.

    ``verifier(tree_sha, files, read_blob)`` returns exactly the declared check
    names with bool results. files maps paths to (mode, kind, blob_oid). read_blob
    returns bounded regular-file bytes; it never follows symlinks or executes code.
    The identity is caller-declared metadata, not authenticated source provenance.
    In-process Python is trusted and needs an external supervising deadline.
    Passing these checks does not establish the complete consumer suite or policy.
    """
    if (not callable(verifier) or not _label(verifier_identity)
            or type(required_checks) not in (list, tuple) or not 1 <= len(required_checks) <= MAX_CHECKS
            or not all(_label(name) for name in required_checks)
            or len(set(required_checks)) != len(required_checks)):
        raise VerificationError('invalid_verifier_contract')
    report, git, files, refs = _assemble(**arguments)
    report.update(mode='offline_declared_checks', disposition='hold',
                  verifier_identity=verifier_identity, verifier_identity_authenticated=False,
                  declared_checks_passed=False, checks={})
    calls, total = 0, 0

    def read_blob(path):
        nonlocal calls, total
        calls += 1
        if type(path) is not str or path not in files or calls > MAX_READ_CALLS:
            raise VerificationError('verifier_read_refused')
        mode, kind, oid = files[path]
        if mode not in ('100644', '100755') or kind != 'blob':
            raise VerificationError('verifier_read_refused')
        # The regular-file mode was checked above; reuse the existing size-bound
        # blob reader for both data and executable text, without executing either.
        try:
            raw = candidate._blob(git, ('100644', kind, oid))
        except candidate.CandidateError:
            raise VerificationError('verifier_read_refused') from None
        total += len(raw)
        if total > MAX_READ_BYTES:
            raise VerificationError('verifier_read_budget')
        return raw

    try:
        checks = verifier(report['assembled_tree_sha'], MappingProxyType(dict(files)), read_blob)
        if (type(checks) is not dict or set(checks) != set(required_checks)
                or any(type(result) is not bool for result in checks.values())):
            report['reason'] = 'invalid_verifier_result'
        else:
            report['checks'] = {name: checks[name] for name in sorted(required_checks)}
            passed = all(checks.values())
            report.update(disposition='checks_passed' if passed else 'checks_failed',
                          reason=None if passed else 'declared_check_failed', declared_checks_passed=passed)
    except VerificationError as error:
        # Preserve only the fixed reader codes. A trusted caller can also raise
        # VerificationError with private text, so never echo arbitrary messages.
        # Continue to the ref check even when a reader refuses access.
        code = error.args[0] if type(error) is VerificationError and len(error.args) == 1 else None
        report['reason'] = (code if type(code) is str and code in
                            ('verifier_read_refused', 'verifier_read_budget') else 'verifier_failed')
    except Exception:
        report['reason'] = 'verifier_failed'
    try:
        _unchanged_refs(git, refs)
    except (VerificationError, candidate.CandidateError):
        report.update(disposition='hold', reason='local_refs_changed', declared_checks_passed=False)
    return report


def run(*, repo, head, base, allowed_paths, candidate_path, candidate_sha256, output):
    """Assembly-only CLI transport; create one new private report outside inputs."""
    repo, candidate_path, output = (batch._path(path) for path in (repo, candidate_path, output))
    root = Path(__file__).absolute().parents[1]
    if (output == candidate_path or output.is_relative_to(root)
            or output.is_relative_to(repo) or repo.is_relative_to(output)):
        raise VerificationError('unsafe_output_location')
    try:
        parent = batch._directory(output.parent)
        try:
            batch._private_owner(parent)
            try:
                os.stat(output.name, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise VerificationError('output_already_exists')
            raw = batch._read_path(candidate_path, batch.MAX_RESULT_BYTES)
            report = assemble_candidate(repo=repo, head=head, base=base, allowed_paths=allowed_paths,
                                        candidate_bytes=raw, candidate_sha256=candidate_sha256)
            batch._same_directory(output.parent, parent)
            content = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode('utf-8')
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            with os.fdopen(os.open(output.name, flags, 0o600, dir_fd=parent), 'wb') as stream:
                stream.write(content)
        finally:
            os.close(parent)
    except VerificationError:
        raise
    except (batch.BatchError, OSError, ValueError):
        raise VerificationError('assembly_io_refused') from None
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repo', 'head', 'base', 'candidate-sha256', 'output'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--candidate', dest='candidate_path', required=True)
    parser.add_argument('--allow-path', dest='allowed_paths', action='append', default=[])
    arguments = parser.parse_args(argv)
    try:
        report = run(**vars(arguments))
    except (VerificationError, batch.BatchError):
        print(json.dumps({'disposition': 'hold', 'reason': 'candidate_assembly_refused',
                          'write_authorized': False, 'merge_authorized': False}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
