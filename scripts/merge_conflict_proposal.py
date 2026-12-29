"""Keep reacquired inputs alive through a bounded proposal and native tree check.

The injected proposal callable is trusted infrastructure, not repository code.
It receives bounded copies of exact source bytes, never a token or store path.
This adapter bounds call count and input/output size; it cannot interrupt an
arbitrary Python callable. The future admitted runtime must supply its own
process deadline, resource limits and isolation. No runtime is provided here.

Only the private temporary bare store is changed. Returned metadata does not
retain source or replacement text, admit a model, verify behavior or authorize
execution/publication. The caller must independently satisfy those gates.
"""
from copy import deepcopy
import hashlib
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
                            expected_operation_key, expected_repository_id, propose):
    """Reacquire, propose and validate one exact public handoff in a scoped store.

The callback is not an admission token or executable model adapter. Independent
claim/runtime checks belong to the caller. Tests use authored replacement
functions, with real native Git acquisition/assembly and mocked transport only.
"""
    binding = dict(envelope=envelope, expected_queue_commit=expected_queue_commit,
                   expected_policy_sha256=expected_policy_sha256,
                   expected_operation_key=expected_operation_key,
                   expected_repository_id=expected_repository_id)
    try:
        _require(callable(propose), 'proposal_callback_required')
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
        _require(not root.exists(), 'temporary_cleanup_unverified')
        return dict(result, temporary_store_removed=True)
    except HandoffError:
        raise
    except (ControllerError, native.CandidateError, tree.TreeError, repair.RepairRefusal,
            KeyError, TypeError, ValueError, OSError, RecursionError):
        raise HandoffError('proposal_input_or_native_validation_failed') from None
