"""Read-only verification of a retained public conflict proposal snapshot.

Native bundle, source and complete-tree checks are independent of the producer's
receipt. The trusted caller supplies observed source identity, the expected
manifest digest, fresh observations and repository-owned behavioral checks.
Those callbacks and their declared identities are not authenticated or sandboxed
by this module. The supervisor retains runtime/resource and provenance duties.
Passing this boundary never commissions a writer or replaces protected receiving.
"""
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import re
import tempfile
from types import MappingProxyType

import merge_conflict_batch as batch
import merge_conflict_candidate as native
import merge_conflict_repair as repair
import merge_conflict_tree as tree
import merge_conflict_verify as verification
from merge_conflict_controller import ControllerError, digest, operation_key
from merge_conflict_handoff_check import HandoffError, _public_snapshot
from merge_conflict_proposal import (
    AUTHORITY_FLAGS as PROPOSAL_AUTHORITY_FLAGS,
    MAX_RETAINED_BUNDLE_BYTES, MAX_RETAINED_METADATA_BYTES, RETAINED_REF,
)


MAX_MANIFEST_BYTES = MAX_RETAINED_METADATA_BYTES
MAX_BUNDLE_BYTES = MAX_RETAINED_BUNDLE_BYTES
MANIFEST_FIELDS = frozenset(('schema_version', 'kind', 'repository_id', 'operation_key',
    'queue_commit', 'policy_sha256', 'head_sha', 'base_sha', 'ancestor_sha',
    'candidate_tree_sha', 'candidate_commit_sha', 'bundle_sha256', 'bundle_bytes',
    'proposal_receipt_sha256', 'proposal_receipt_bytes', 'candidate_envelopes_sha256', 'proposal_calls'))
AUTHORITY_FLAGS = PROPOSAL_AUTHORITY_FLAGS | frozenset((
    'writer_authorized', 'publication_authorized', 'independent_review_verified',
    'verifier_identity_authenticated', 'consumer_suite_verified'))


class ReceivingError(ValueError):
    """Fixed diagnostic without candidate contents or provider text."""


def _require(condition, reason):
    if not condition:
        raise ReceivingError(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _hex(value, length):
    return type(value) is str and re.fullmatch('[0-9a-f]{' + str(length) + '}', value) is not None


def _retained(directory, expected_digest):
    root = batch._path(directory)
    descriptor = batch._directory(root)
    try:
        batch._private_owner(descriptor)
        _require(set(os.listdir(descriptor)) == {'manifest.json', 'proposal.json', 'candidate.bundle'},
                 'incomplete_retention')
        raw = batch._read(descriptor, 'manifest.json', MAX_MANIFEST_BYTES, private=True)
        _require(_hex(expected_digest, 64) and _sha(raw) == expected_digest, 'manifest_digest_mismatch')
        manifest = batch._json(raw)
        _require(type(manifest) is dict and set(manifest) == MANIFEST_FIELDS
                 and type(manifest['schema_version']) is int and manifest['schema_version'] == 1
                 and manifest['kind'] == 'merge_conflict_candidate'
                 and type(manifest['repository_id']) is int and 0 < manifest['repository_id'] < 2**63
                 and type(manifest['bundle_bytes']) is int and 0 < manifest['bundle_bytes'] <= MAX_BUNDLE_BYTES
                 and type(manifest['proposal_receipt_bytes']) is int
                 and 0 < manifest['proposal_receipt_bytes'] <= MAX_MANIFEST_BYTES
                 and type(manifest['proposal_calls']) is int and 0 <= manifest['proposal_calls'] <= native.MAX_CONFLICTS
                 and all(_hex(manifest[k], 40) for k in ('queue_commit', 'head_sha', 'base_sha',
                    'ancestor_sha', 'candidate_tree_sha', 'candidate_commit_sha'))
                 and all(_hex(manifest[k], 64) for k in ('operation_key', 'policy_sha256',
                    'bundle_sha256', 'proposal_receipt_sha256', 'candidate_envelopes_sha256')),
                 'invalid_retention_manifest')
        bundle = batch._read(descriptor, 'candidate.bundle', MAX_BUNDLE_BYTES, private=True)
        _require(len(bundle) == manifest['bundle_bytes'] and _sha(bundle) == manifest['bundle_sha256'],
                 'bundle_digest_mismatch')
        raw = batch._read(descriptor, 'proposal.json', MAX_MANIFEST_BYTES, private=True)
        _require(len(raw) == manifest['proposal_receipt_bytes']
                 and _sha(raw) == manifest['proposal_receipt_sha256'], 'proposal_digest_mismatch')
        proposal = batch._json(raw)
        _require(type(proposal) is dict and type(proposal.get('schema_version')) is int
                 and proposal['schema_version'] == 1 and proposal.get('status') == 'proposal_prepared'
                 and proposal.get('requires_independent_verification') is True
                 and all(proposal.get(k) is False for k in PROPOSAL_AUTHORITY_FLAGS)
                 and all(type(proposal.get(k)) is type(manifest[k]) and proposal[k] == manifest[k]
                    for k in ('operation_key', 'policy_sha256',
                    'queue_commit', 'candidate_tree_sha', 'candidate_envelopes_sha256', 'proposal_calls',
                    'repository_id', 'head_sha', 'base_sha', 'ancestor_sha', 'candidate_commit_sha')),
                 'proposal_binding_mismatch')
        batch._same_directory(root, descriptor)
        return manifest, bundle
    finally:
        os.close(descriptor)


def _fresh(observe, snapshot, policy, report):
    try:
        current = observe()
        _public_snapshot(current)
    except Exception:
        raise ReceivingError('fresh_observation_unavailable_or_ineligible') from None
    _require(current['repository'] == snapshot['repository'], 'source_repository_changed')
    if operation_key(current, policy) != report['operation_key']:
        report.update(status='superseded', reason='source_superseded')
        return False
    report['last_snapshot_sha256'] = digest(current)
    return True


def _native(git, manifest, bundle_path):
    git.required('init', '--bare', '--initial-branch=main', '--template=', '--object-format=sha1')
    git.required('bundle', 'verify', str(bundle_path))
    heads = git.required('bundle', 'list-heads', str(bundle_path)).splitlines()
    _require(heads == [(manifest['candidate_commit_sha'] + ' ' + RETAINED_REF).encode()],
             'bundle_reference_mismatch')
    git.required('bundle', 'unbundle', str(bundle_path))
    commit = git.required('cat-file', 'commit', manifest['candidate_commit_sha'])
    headers = commit.split(b'\n\n', 1)[0].splitlines()
    _require([line for line in headers if line.startswith(b'tree ')]
             == [('tree ' + manifest['candidate_tree_sha']).encode()]
             and [line for line in headers if line.startswith(b'parent ')]
             == [('parent ' + manifest[key]).encode() for key in ('head_sha', 'base_sha')],
             'candidate_commit_mismatch')
    ancestor, sources, refs = native._preflight(git, manifest['head_sha'], manifest['base_sha'])
    _require(ancestor == manifest['ancestor_sha'], 'ancestor_binding_mismatch')
    whole = tree._inventory(git, manifest['candidate_tree_sha'])
    leaves = {p: entry for p, entry in whole.items() if entry[1] == 'blob'}
    native._blob_limits(git, (leaves,), source_inventories=sources)
    code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z',
                         manifest['head_sha'], manifest['base_sha'])
    envelopes = []
    if code == 0:
        expected = raw.split(b'\0', 1)[0].decode('ascii')
    elif code == 1:
        original, conflicts = native._conflicts(raw)
        tree._inventory(git, original)
        replacements = {}
        for path in conflicts:
            _require(path in leaves and all(path in stage for stage in sources.values()),
                     'missing_conflict_stage')
            inputs = {name: native._blob(git, sources[name][path]) for name in repair.INPUTS}
            raw = native._blob(git, leaves[path])
            result = repair.validate_candidate(repair._envelope(path, inputs, raw.decode('utf-8')),
                         path=path, allowed_paths=conflicts, **inputs,
                         modes=tuple(sources[name][path][0] for name in repair.INPUTS))
            _require(result['disposition'] == 'candidate', 'candidate_replacement_refused')
            envelopes.append(result['candidate'])
            replacements[path] = leaves[path][2]
        expected = tree._replace(git, original, replacements)
    else:
        raise ReceivingError('native_replay_failed')
    _require(expected == manifest['candidate_tree_sha'], 'candidate_tree_mismatch')
    _require(digest(envelopes) == manifest['candidate_envelopes_sha256'], 'candidate_envelopes_mismatch')
    protected = {row['path'] for revision in ('head_sha', 'base_sha')
                 for row in tree._diff(tree._inventory(git, manifest[revision]), whole)
                 if repair._protected(row['path'])}
    return whole, refs, protected


def _behavior(git, manifest, files, verifier, required, report):
    calls, total = 0, 0

    def read_blob(path):
        nonlocal calls, total
        calls += 1
        _require(type(path) is str and path in files and calls <= verification.MAX_READ_CALLS,
                 'verifier_read_refused')
        mode, kind, identity = files[path]
        _require(mode in ('100644', '100755') and kind == 'blob', 'verifier_read_refused')
        raw = native._blob(git, ('100644', kind, identity))
        total += len(raw)
        _require(total <= verification.MAX_READ_BYTES, 'verifier_read_budget')
        return raw

    try:
        checks = verifier(manifest['candidate_tree_sha'], MappingProxyType(dict(files)), read_blob)
    except Exception:
        raise ReceivingError('verifier_failed') from None
    _require(type(checks) is dict and set(checks) == set(required)
             and all(type(value) is bool for value in checks.values()), 'invalid_verifier_result')
    report['checks'] = {key: checks[key] for key in sorted(required)}
    report['behavioral_checks_passed'] = all(checks.values())
    _require(report['behavioral_checks_passed'], 'behavioral_check_failed')


def receive_candidate(*, retention_directory, expected_manifest_sha256, snapshot, policy_sha256,
                      queue_commit, observe, verifier, verifier_identity, required_checks,
                      reviewed_protected_paths=()):
    """Verify a retained snapshot without publishing, executing source or admitting a model.

    The trusted observer returns the existing normalized public snapshot. The
    trusted verifier receives (tree_sha, immutable_inventory, bounded_read_blob)
    and must return exactly the independently selected check names with booleans.
    Its caller owns isolation and source/provenance qualification. Supersession
    preserves the original retained bytes and any checks already completed.
    """
    report = dict(schema_version=1, mode='retained_candidate_receiving', status='hold', reason=None,
                  structural_verification_passed=False, behavioral_checks_passed=False,
                  freshness_bracket_matched=False, temporary_store_removed=False, checks={},
                  **dict.fromkeys(sorted(AUTHORITY_FLAGS), False))
    root = None
    try:
        _require(callable(observe) and callable(verifier) and verification._label(verifier_identity)
                 and type(required_checks) in (list, tuple) and 0 < len(required_checks) <= verification.MAX_CHECKS
                 and all(verification._label(k) for k in required_checks)
                 and len(set(required_checks)) == len(required_checks)
                 and type(reviewed_protected_paths) in (list, tuple)
                 and len(reviewed_protected_paths) <= tree.MAX_INVENTORY_ENTRIES
                 and all(type(p) is str for p in reviewed_protected_paths), 'invalid_verifier_contract')
        required_checks = tuple(required_checks)
        reviewed_protected_paths = tuple(reviewed_protected_paths)
        snapshot = deepcopy(snapshot)
        _public_snapshot(snapshot)
        manifest, bundle = _retained(retention_directory, expected_manifest_sha256)
        _require(manifest['repository_id'] == snapshot['repository_id']
                 and manifest['head_sha'] == snapshot['head_sha'] and manifest['base_sha'] == snapshot['base_sha']
                 and manifest['policy_sha256'] == policy_sha256 and manifest['queue_commit'] == queue_commit
                 and manifest['operation_key'] == operation_key(snapshot, policy_sha256), 'source_binding_mismatch')
        report.update({k: manifest[k] for k in ('operation_key', 'repository_id', 'head_sha', 'base_sha',
            'ancestor_sha', 'candidate_tree_sha', 'candidate_commit_sha', 'policy_sha256', 'queue_commit',
            'bundle_sha256', 'proposal_receipt_sha256')})
        report.update(manifest_sha256=expected_manifest_sha256, verifier_identity=verifier_identity)
        if not _fresh(observe, snapshot, policy_sha256, report):
            return report
        with tempfile.TemporaryDirectory(prefix='conflict-receiving-') as temporary:
            root = Path(temporary).resolve()
            store = root / 'objects.git'
            store.mkdir(mode=0o700)
            bundle_path = root / 'candidate.bundle'
            bundle_path.write_bytes(bundle)
            bundle_path.chmod(0o600)
            git = native._Git(store)
            files, refs, protected = _native(git, manifest, bundle_path)
            report.update(structural_verification_passed=True, protected_changed_path_count=len(protected))
            _require(set(reviewed_protected_paths) == protected, 'protected_path_review_required')
            _behavior(git, manifest, files, verifier, required_checks, report)
            verification._unchanged_refs(git, refs)
            if _fresh(observe, snapshot, policy_sha256, report):
                report.update(status='verified_snapshot', reason=None, freshness_bracket_matched=True)
    except ReceivingError as error:
        report.update(status='hold', reason=str(error))
    except (batch.BatchError, native.CandidateError, tree.TreeError, verification.VerificationError,
            ControllerError, HandoffError, KeyError, TypeError, ValueError, OSError, RecursionError):
        report.update(status='hold', reason='retained_candidate_verification_refused')
    finally:
        if root is not None:
            report['temporary_store_removed'] = not root.exists()
            if not report['temporary_store_removed']:
                report.update(status='hold', reason='temporary_cleanup_unverified', freshness_bracket_matched=False)
    return report
