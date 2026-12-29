"""Keep reacquired inputs alive through a bounded proposal and native tree check.

The injected proposal callable is trusted infrastructure, not repository code.
It receives bounded copies of exact source bytes, never a token or store path.
This adapter bounds call count and input/output size; it cannot interrupt an
arbitrary Python callable. The future admitted runtime must supply its own
process deadline, resource limits and isolation. No runtime is provided here.

Only the private temporary bare store and an optional caller-owned empty
retention directory are changed. Retained native objects contain source and
replacement bytes. They do not admit a model, verify behavior or authorize
execution/publication. The caller must independently satisfy those gates and
provide durable access-controlled storage beyond the local retention receipt.
"""
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import tempfile

import merge_conflict_candidate as native
import merge_conflict_repair as repair
import merge_conflict_tree as tree
from merge_conflict_controller import ControllerError, digest
from merge_conflict_github import CENTRAL, acquire, decode, observe, source_identity
from merge_conflict_handoff_check import HandoffError, check_public_handoff, check_public_handoff_inputs
from merge_conflict_retained_inputs import _read_queue, _require

AUTHORITY_FLAGS = frozenset(('evidence_authenticated', 'execution_claimed', 'inference_authorized',
                            'runtime_verified', 'consumer_verification_passed', 'atomic_freshness_verified',
                            'source_retention_guaranteed', 'write_authorized', 'merge_authorized'))
MAX_RETAINED_BUNDLE_BYTES = native.MAX_CAPTURE
MAX_RETAINED_METADATA_BYTES = 16 * 1024
RETAINED_REF = 'refs/retention/candidate'


def _retention_destination(path):
    """Open an exclusively caller-owned, existing empty directory without links."""
    descriptor = None
    try:
        directory = Path(path).absolute()
        _require(directory != Path(directory.anchor) and directory.resolve(strict=True) == directory,
                 'unsafe_retention_directory')
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(descriptor)
        _require(info.st_uid == os.getuid() and not info.st_mode & 0o077
                 and not os.listdir(descriptor), 'unsafe_retention_directory')
        current = directory.stat(follow_symlinks=False)
        _require((info.st_dev, info.st_ino) == (current.st_dev, current.st_ino),
                 'unsafe_retention_directory')
        return directory, descriptor
    except (OSError, TypeError, ValueError):
        if descriptor is not None:
            os.close(descriptor)
        raise HandoffError('unsafe_retention_directory') from None


def _retain_candidate(git, directory, *, snapshot, ancestor, refs, result):
    """Retain one bounded native bundle, then write the manifest completion marker.

    The existing native Git capture/deadline ceiling also bounds complete source
    histories. Large histories are refused, never truncated into a usable bundle.
    The synthetic commit is only an export root, not a publication candidate.
    """
    directory, descriptor = _retention_destination(directory)
    created = []
    try:
        _require(not directory.is_relative_to(git.repo.parent), 'unsafe_retention_directory')
        commit_bytes = (f"tree {result['candidate_tree_sha']}\nparent {snapshot['head_sha']}\n"
                        f"parent {snapshot['base_sha']}\n"
                        'author Conflict proposal <proposal@example.invalid> 0 +0000\n'
                        'committer Conflict proposal <proposal@example.invalid> 0 +0000\n\n'
                        'Retained conflict proposal.\n').encode('ascii')
        commit = tree._oid(git.required('hash-object', '-t', 'commit', '-w', '--stdin', data=commit_bytes))
        git.required('update-ref', '--no-deref', RETAINED_REF, commit, '0' * 40)
        try:
            bundle = git.required('-c', 'pack.threads=1', 'bundle', 'create', '--version=2', '-', RETAINED_REF)
        except native.CandidateError as exc:
            if str(exc) == 'git_output_budget':
                raise HandoffError('retained_bundle_budget') from None
            raise
        finally:
            git.required('update-ref', '--no-deref', '-d', RETAINED_REF, commit)
        _require(0 < len(bundle) <= MAX_RETAINED_BUNDLE_BYTES, 'retained_bundle_budget')
        _require(git.required('for-each-ref', '--format=%(refname) %(objectname)') == refs,
                 'local_refs_changed')
        receipt = dict(result, repository_id=snapshot['repository_id'], head_sha=snapshot['head_sha'],
                       base_sha=snapshot['base_sha'], ancestor_sha=ancestor, candidate_commit_sha=commit)
        raw_receipt = tree._canonical(receipt)
        manifest = dict(schema_version=1, kind='merge_conflict_candidate',
                        **{key: receipt[key] for key in (
                            'repository_id', 'operation_key', 'queue_commit', 'policy_sha256',
                            'head_sha', 'base_sha', 'ancestor_sha', 'candidate_tree_sha',
                            'candidate_commit_sha', 'candidate_envelopes_sha256', 'proposal_calls')},
                        bundle_sha256=hashlib.sha256(bundle).hexdigest(), bundle_bytes=len(bundle),
                        proposal_receipt_sha256=hashlib.sha256(raw_receipt).hexdigest(),
                        proposal_receipt_bytes=len(raw_receipt))
        raw_manifest = tree._canonical(manifest)
        _require(max(len(raw_receipt), len(raw_manifest)) <= MAX_RETAINED_METADATA_BYTES,
                 'retained_metadata_budget')
        for name, raw in (('candidate.bundle', bundle), ('proposal.json', raw_receipt),
                          ('manifest.json', raw_manifest)):
            output = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=descriptor)
            with os.fdopen(output, 'wb') as stream:
                info = os.fstat(stream.fileno())
                created.append((name, info.st_dev, info.st_ino))
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        os.fsync(descriptor)
        current = directory.stat(follow_symlinks=False)
        opened = os.fstat(descriptor)
        _require(directory.resolve(strict=True) == directory
                 and (opened.st_dev, opened.st_ino) == (current.st_dev, current.st_ino),
                 'unsafe_retention_directory')
        return dict(result, candidate_commit_sha=commit, candidate_retained=True,
                    retained_manifest_sha256=hashlib.sha256(raw_manifest).hexdigest(),
                    retained_bundle_sha256=manifest['bundle_sha256'])
    except BaseException:
        # Remove only files created by this invocation, never pre-existing data
        # or a replaced file. Without the last manifest there is no complete packet.
        for name, device, inode in reversed(created):
            try:
                info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                if (info.st_dev, info.st_ino) == (device, inode):
                    os.unlink(name, dir_fd=descriptor)
            except OSError:
                pass
        raise
    finally:
        os.close(descriptor)


def _replacement(propose, path, arguments):
    sources = {name: arguments[name] for name in repair.INPUTS}
    request = dict(path=path, inputs=deepcopy(sources),
                   input_sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
                   maximum_response_bytes=repair.MAX_BYTES)
    try:
        content = propose(request)
    except Exception:
        raise HandoffError('proposal_callback_unavailable') from None
    _require(content is not None, 'proposal_abstained')
    _require(type(content) is str and len(content) <= repair.MAX_BYTES, 'proposal_response_budget_or_type')
    raw = content.encode('utf-8')
    _require(len(raw) <= repair.MAX_BYTES, 'proposal_response_budget_or_type')
    checked = repair.validate_candidate(repair._envelope(path, sources, content), **arguments)
    _require(checked['disposition'] == 'candidate', 'proposal_validation_failed')
    return checked['candidate']


def _candidate(git, *, native_tree, paths, inventories, refs, propose):
    arguments, candidates, semantic = {}, {}, []
    for path in paths:
        _require(all(path in inventory for inventory in inventories.values()), 'missing_conflict_stage')
        stages = {name: inventory[path] for name, inventory in inventories.items()}
        arguments[path] = dict(path=path, allowed_paths=paths,
                               modes=tuple(stages[name][0] for name in repair.INPUTS),
                               **{name: native._blob(git, entry) for name, entry in stages.items()})
        proposed = repair.propose_repair(**arguments[path])
        if proposed['disposition'] == 'candidate':
            candidates[path] = proposed['candidate']
        else:
            _require(proposed['reason'] in tree.SEMANTIC_REASONS, 'hard_conflict_remains')
            semantic.append(path)
    # Every path is inspected before the first proposal callback. A later hard
    # conflict cannot be hidden by an earlier eligible semantic residual.
    _require(0 < len(semantic) <= native.MAX_CONFLICTS, 'semantic_residual_required')
    for path in semantic:
        candidates[path] = _replacement(propose, path, arguments[path])
    replacements, total = {}, 0
    for path in paths:
        checked = repair.validate_candidate(candidates[path], **arguments[path])
        _require(checked['disposition'] == 'candidate' and checked['candidate']['content'] is not None,
                 'proposal_validation_failed')
        raw = checked['candidate']['content'].encode('utf-8')
        total += len(raw)
        _require(total <= native.MAX_PROPOSAL_BYTES, 'proposal_budget')
        blob = tree._oid(git.required('hash-object', '-w', '--stdin', data=raw))
        _require(native._blob(git, ('100644', 'blob', blob)) == raw, 'replacement_blob_mismatch')
        replacements[path] = blob
    candidate = tree._replace(git, native_tree, replacements)
    expected = native._tree(git, native_tree)
    expected.update({path: ('100644', 'blob', blob) for path, blob in replacements.items()})
    _require(native._tree(git, candidate) == expected, 'assembled_tree_mismatch')
    native._blob_limits(git, (expected,), source_inventories=inventories)
    tree._inventory(git, candidate)
    _require(git.required('for-each-ref', '--format=%(refname) %(objectname)') == refs, 'local_refs_changed')
    return candidate, len(semantic), digest([candidates[path] for path in paths])


def propose_public_handoff(api, *, envelope, expected_queue_commit, expected_policy_sha256,
                            expected_operation_key, expected_repository_id, propose,
                            retention_directory=None):
    """Reacquire, propose and validate one exact public handoff in a scoped store.

The callback is not an admission token or executable model adapter. Independent
claim/runtime checks belong to the caller. An optional existing empty retention
directory receives bounded native objects before temporary source cleanup. Tests
use authored replacements, real native Git and mocked transport only.
"""
    binding = dict(envelope=envelope, expected_queue_commit=expected_queue_commit,
                   expected_policy_sha256=expected_policy_sha256,
                   expected_operation_key=expected_operation_key,
                   expected_repository_id=expected_repository_id)
    try:
        _require(callable(propose), 'proposal_callback_required')
        if retention_directory is not None:
            retention_directory, descriptor = _retention_destination(retention_directory)
            os.close(descriptor)
        _require(source_identity() == expected_policy_sha256, 'producer_policy_changed')
        state = _read_queue(api, expected_queue_commit)
        snapshot = state['items'][expected_operation_key]['snapshot']
        check_public_handoff_inputs(**binding, state=state, fresh_snapshot=snapshot)
        _require(snapshot['repository'].split('/')[0].casefold() == CENTRAL.split('/')[0],
                 'public_owner_scope_required')
        before = observe(api, snapshot)
        check_public_handoff_inputs(**binding, state=state, fresh_snapshot=before)
        with tempfile.TemporaryDirectory(prefix='conflict-proposal-') as directory:
            root = Path(directory).resolve()
            store = root / 'objects.git'
            acquire(before, store, api.token)
            git = native._Git(native._store(store))
            ancestor, inventories, refs = native._preflight(git, before['head_sha'], before['base_sha'])
            code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z',
                                 before['head_sha'], before['base_sha'])
            _require(code == 1, 'semantic_residual_required')
            native_tree, paths = native._conflicts(raw)
            tree._inventory(git, native_tree)
            residual_path = root / 'residual.json'
            residual = tree.run(repo=store, head=before['head_sha'], base=before['base_sha'],
                                allowed_paths=paths, output=residual_path)
            raw_receipt = residual_path.read_bytes()
            _require(len(raw_receipt) <= tree.MAX_REPORT_BYTES
                     and digest(decode(raw_receipt)) == digest(residual), 'native_receipt_mismatch')
            matched = check_public_handoff(**binding, state=state, fresh_snapshot=before, residual=residual)
            _require(residual['ancestor_sha'] == ancestor, 'ancestor_binding_mismatch')
            candidate, calls, candidate_digest = _candidate(
                git, native_tree=native_tree, paths=paths, inventories=inventories, refs=refs, propose=propose)
            whole = tree._inventory(git, candidate)
            diffs = [row for revision in (before['head_sha'], before['base_sha'])
                     for row in tree._diff(tree._inventory(git, revision), whole)]
            protected = {row['path'] for row in diffs if repair._protected(row['path'])}
            current = _read_queue(api, expected_queue_commit)
            after = observe(api, snapshot)
            _require(digest(current) == digest(state), 'queue_readback_changed')
            _require(digest(after) == digest(before), 'observation_changed')
            _require(source_identity() == expected_policy_sha256, 'producer_policy_changed')
            check_public_handoff(**binding, state=current, fresh_snapshot=after, residual=residual)
            result = dict(matched, status='proposal_prepared', candidate_tree_sha=candidate,
                          native_receipt_sha256=hashlib.sha256(raw_receipt).hexdigest(),
                          candidate_envelopes_sha256=candidate_digest, proposal_calls=calls,
                          conflicted_paths=len(paths), protected_changed_path_count=len(protected),
                          requires_protected_path_review=bool(protected),
                          requires_independent_verification=True, freshness_bracket_matched=True,
                          **dict.fromkeys(sorted(AUTHORITY_FLAGS - matched.keys()), False))
            if retention_directory is not None:
                result = _retain_candidate(git, retention_directory, snapshot=before,
                                           ancestor=ancestor, refs=refs, result=result)
        _require(not root.exists(), 'temporary_cleanup_unverified')
        return dict(result, temporary_store_removed=True)
    except HandoffError:
        raise
    except (ControllerError, native.CandidateError, tree.TreeError, repair.RepairRefusal,
            KeyError, TypeError, ValueError, OSError, RecursionError):
        raise HandoffError('proposal_input_or_native_validation_failed') from None
