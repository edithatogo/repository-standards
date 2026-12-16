"""Assemble complete offline proposal trees without checkout, commits or ref writes.

The caller owns an isolated bare store exclusively for this invocation. Existing
candidate preparation and assembly retain separate bounded Git budgets; this is
not a remote freshness check, consumer verifier, publisher or model executor.
New blobs/trees may be written only to that disposable object store. Reports can
contain private paths and retain the source repository's access restrictions.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

import merge_conflict_candidate as offline
import merge_conflict_repair as repair


MAX_REPORT_BYTES = 4 * 1024 * 1024
MAX_INVENTORY_ENTRIES = 8192
MAX_PATH_BYTES = 4096
MAX_PATH_DEPTH = 64
SEMANTIC_REASONS = frozenset(('semantic_conflict', 'json_value_conflict', 'json_array_conflict'))
KNOWN_REFUSALS = SEMANTIC_REASONS | frozenset('''
git_input_budget git_timeout git_output_budget git_unavailable git_inspection_failed
unsafe_repository unsupported_repository_metadata repository_layout_required
repository_budget repository_unavailable unsafe_output invalid_tree_inventory
tree_budget invalid_tree_path invalid_conflict_inventory unsupported_conflict_inventory
invalid_conflict_path unsupported_conflict_kind incomplete_conflict_inventory
unsupported_mode content_budget blob_identity_mismatch incomplete_blob_inventory
repository_identity_mismatch bare_repository_required unsupported_git_configuration
commit_required invalid_merge_base ambiguous_merge_base hold_attributes invalid_revision
invalid_native_tree missing_conflict_stage candidate_validation_failed proposal_budget
unsupported_native_result local_refs_changed output_unavailable invalid_path
invalid_allowlist path_collision path_not_allowed protected_path invalid_encoding
binary_content conflict_markers json_depth duplicate_json_key json_number_budget
nonfinite_json invalid_json json_node_budget invalid_unicode empty_input
file_delete_modify json_delete_modify file_add_add unsupported_json_root
invalid_candidate_shape input_binding_mismatch invalid_candidate_content
content_binding_mismatch
'''.split())
RECEIPT_FIELDS = frozenset(('schema_version', 'mode', 'disposition', 'reason', 'head_sha',
                            'base_sha', 'ancestor_sha', 'native_tree_sha', 'conflicted_tree_sha',
                            'repaired_tree_sha', 'candidate_files',
                            'requires_independent_verification', 'remote_freshness_verified',
                            'write_authorized', 'merge_authorized'))


class TreeError(ValueError):
    """Fixed diagnostic without source content, command output or credentials."""


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _result(head, base, *, reason=None, category='hard'):
    return {'schema_version': 1, 'mode': 'offline_tree_proposal',
            'disposition': 'hold', 'method': None, 'reason': reason,
            'hold_category': category, 'head_sha': head if offline.valid_sha(head) else None,
            'base_sha': base if offline.valid_sha(base) else None,
            'ancestor_sha': None, 'candidate_tree_sha': None, 'conflicted_tree_sha': None,
            'candidate_files': [],
            'diff_against_head': [], 'diff_against_base': [], 'protected_changed_paths': [],
            'requires_protected_path_review': False,
            'requires_independent_verification': True, 'consumer_verification_passed': False,
            'remote_freshness_verified': False, 'model_inference_executed': False,
            'write_authorized': False, 'merge_authorized': False}


def _allowlist(paths):
    if type(paths) not in (list, tuple) or len(paths) > repair.MAX_PATHS:
        raise TreeError('invalid_allowlist')
    entries = [repair._path(path) for path in paths]
    folded = [path.casefold() for path in entries]
    if (len(set(folded)) != len(folded)
            or any(a.startswith(b + '/') for a in folded for b in folded if a != b)):
        raise TreeError('path_collision')
    return entries


def _check_receipt(value, head, base):
    if (type(value) is not dict or set(value) != RECEIPT_FIELDS
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or value['mode'] != 'offline_candidate'
            or value['head_sha'] != head or value['base_sha'] != base
            or value['requires_independent_verification'] is not True
            or any(value[key] is not False for key in
                   ('remote_freshness_verified', 'write_authorized', 'merge_authorized'))
            or value['repaired_tree_sha'] is not None
            or type(value['candidate_files']) is not list
            or len(value['candidate_files']) > offline.MAX_CONFLICTS):
        raise TreeError('invalid_candidate_receipt')
    if value['disposition'] == 'hold':
        if (type(value['reason']) is not str or value['reason'] not in KNOWN_REFUSALS
                or value['candidate_files'] or any(value[key] is not None for key in
                    ('ancestor_sha', 'native_tree_sha', 'conflicted_tree_sha'))):
            raise TreeError('invalid_candidate_receipt')
    elif value['disposition'] == 'native_candidate_tree':
        if (value['reason'] is not None or not offline.valid_sha(value['ancestor_sha'])
                or not offline.valid_sha(value['native_tree_sha'])
                or value['conflicted_tree_sha'] is not None or value['candidate_files']):
            raise TreeError('invalid_candidate_receipt')
    elif value['disposition'] == 'repair_candidate':
        if (value['reason'] is not None or not offline.valid_sha(value['ancestor_sha'])
                or not offline.valid_sha(value['conflicted_tree_sha'])
                or value['native_tree_sha'] is not None or not value['candidate_files']):
            raise TreeError('invalid_candidate_receipt')
    else:
        raise TreeError('invalid_candidate_receipt')


def _oid(raw):
    if not re.fullmatch(rb'[0-9a-f]{40}\n', raw):
        raise TreeError('invalid_tree_object')
    return raw[:-1].decode('ascii')


def _entries(raw, *, recursive):
    if raw and not raw.endswith(b'\0'):
        raise TreeError('invalid_complete_inventory')
    records = raw.split(b'\0')[:-1] if raw else []
    if len(records) > MAX_INVENTORY_ENTRIES:
        raise TreeError('complete_inventory_budget')
    result = {}
    for record in records:
        match = re.fullmatch(rb'(040000|100644|100755|120000) (tree|blob) ([0-9a-f]{40})\t(.+)', record)
        if match is None or (match[1] == b'040000') != (match[2] == b'tree'):
            raise TreeError('unsupported_complete_tree_entry')
        if len(match[4]) > MAX_PATH_BYTES:
            raise TreeError('complete_path_budget')
        try:
            path = match[4].decode('utf-8')
        except UnicodeError:
            raise TreeError('invalid_complete_tree_path') from None
        parts = path.split('/')
        if (len(parts) > MAX_PATH_DEPTH or any(part in ('', '.', '..') for part in parts)
                or not recursive and len(parts) != 1 or path in result):
            raise TreeError('invalid_complete_tree_path')
        result[path] = (match[1].decode('ascii'), match[2].decode('ascii'), match[3].decode('ascii'))
    return result


def _inventory(git, revision):
    return _entries(git.required('ls-tree', '-r', '-t', '-z', revision), recursive=True)


def _replace(git, original, replacements):
    """Rewrite only affected subtrees; preserve untouched entries, including empties."""
    grouped = {}
    for path, blob in replacements.items():
        first, separator, rest = path.partition('/')
        if separator:
            current = grouped.setdefault(first, {})
            if type(current) is not dict:
                raise TreeError('replacement_path_collision')
            current[rest] = blob
        elif first in grouped:
            raise TreeError('replacement_path_collision')
        else:
            grouped[first] = blob
    entries = _entries(git.required('ls-tree', '-z', original), recursive=False)
    for name, change in grouped.items():
        before = entries.get(name)
        if before is None:
            raise TreeError('replacement_path_missing')
        if type(change) is dict:
            if before[:2] != ('040000', 'tree'):
                raise TreeError('replacement_path_collision')
            entries[name] = ('040000', 'tree', _replace(git, before[2], change))
        else:
            if before[:2] != ('100644', 'blob'):
                raise TreeError('unsupported_replacement_mode')
            entries[name] = ('100644', 'blob', change)
    records = [f'{mode} {kind} {oid}\t{name}\0'.encode('utf-8')
               for name, (mode, kind, oid) in sorted(entries.items())]
    return _oid(git.required('mktree', '-z', data=b''.join(records)))


def _diff(before, after):
    return [{'path': path,
             'before': list(before[path]) if path in before else None,
             'after': list(after[path]) if path in after else None}
            for path in sorted(before.keys() | after.keys()) if before.get(path) != after.get(path)]


def _prepare(repo, head, base, allowed_paths, temporary_parent):
    if not offline.valid_sha(head) or not offline.valid_sha(base):
        raise TreeError('invalid_revision')
    allowed = _allowlist(allowed_paths)
    repository = offline._store(repo)
    git = offline._Git(repository)
    ancestor, inventories, refs = offline._preflight(git, head, base)
    with tempfile.TemporaryDirectory(prefix='tree-candidate-', dir=temporary_parent) as directory:
        proposal = offline.run(repo=repository, head=head, base=base,
                               allowed_paths=allowed, output=Path(directory) / 'candidate.json')
    _check_receipt(proposal, head, base)
    code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z', head, base)
    if code == 0:
        value = raw.split(b'\0', 1)[0]
        if not re.fullmatch(rb'[0-9a-f]{40}', value):
            raise TreeError('invalid_native_tree')
        native, conflicts = value.decode('ascii'), []
    elif code == 1:
        native, conflicts = offline._conflicts(raw)
    else:
        raise TreeError('unsupported_native_result')

    # Bound complete paths/directories before classifying semantic eligibility
    # or descending to rewrite subtrees. Leaf scans omit empty directories.
    _inventory(git, native)

    expected, arguments, refusals = {}, {}, []
    # Inspect every conflict even if the upstream candidate stopped at an early
    # semantic refusal. A later protected or malformed path must remain hard.
    for path in conflicts:
        if any(path not in inventory for inventory in inventories.values()):
            raise TreeError('missing_conflict_stage')
        stages = {name: inventory[path] for name, inventory in inventories.items()}
        arguments[path] = dict(path=path, allowed_paths=allowed,
                               modes=tuple(stages[name][0] for name in repair.INPUTS),
                               **{name: offline._blob(git, entry) for name, entry in stages.items()})
        result = repair.propose_repair(**arguments[path])
        if result['disposition'] == 'hold':
            refusals.append(result['reason'])
        else:
            expected[path] = result['candidate']

    if git.required('for-each-ref', '--format=%(refname) %(objectname)') != refs:
        raise TreeError('local_refs_changed')
    if refusals:
        if proposal['disposition'] != 'hold':
            raise TreeError('candidate_receipt_mismatch')
        hard = sorted(set(refusals) - SEMANTIC_REASONS)
        reason = hard[0] if hard else sorted(set(refusals))[0]
        result = _result(head, base, reason=reason, category='hard' if hard else 'semantic')
        result['ancestor_sha'] = ancestor
        return result
    if proposal['disposition'] == 'hold':
        return _result(head, base, reason=proposal['reason'])
    if proposal['ancestor_sha'] != ancestor:
        raise TreeError('candidate_identity_mismatch')

    if not conflicts:
        if proposal['disposition'] != 'native_candidate_tree' or proposal['native_tree_sha'] != native:
            raise TreeError('candidate_identity_mismatch')
        tree, method = native, 'native_git'
    else:
        if proposal['disposition'] != 'repair_candidate' or proposal['conflicted_tree_sha'] != native:
            raise TreeError('candidate_identity_mismatch')
        rows = proposal['candidate_files']
        if (len(rows) != len(conflicts) or any(type(row) is not dict for row in rows)
                or any(type(row.get('path')) is not str for row in rows)
                or [row['path'] for row in rows] != conflicts):
            raise TreeError('candidate_inventory_mismatch')
        total, replacements = 0, {}
        for row in rows:
            path = row['path']
            checked = repair.validate_candidate(row, **arguments[path])
            if checked['disposition'] != 'candidate':
                raise TreeError('candidate_envelope_mismatch')
            # This adapter assembles only the deterministic producer's exact
            # proposal, not arbitrary model output. This is not a task oracle.
            if checked['candidate'] != expected[path] or row['content'] is None:
                raise TreeError('deterministic_proposal_mismatch')
            data = row['content'].encode('utf-8')
            total += len(data)
            if total > offline.MAX_PROPOSAL_BYTES:
                raise TreeError('proposal_budget')
            oid = _oid(git.required('hash-object', '-w', '--stdin', data=data))
            actual = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()
            if oid != actual or offline._blob(git, ('100644', 'blob', oid)) != data:
                raise TreeError('replacement_blob_mismatch')
            replacements[path] = oid
        tree = _replace(git, native, replacements)
        expected_leaves = offline._tree(git, native)
        expected_leaves.update({path: ('100644', 'blob', blob) for path, blob in replacements.items()})
        if offline._tree(git, tree) != expected_leaves:
            raise TreeError('assembled_tree_mismatch')
        method = 'structured_repair'

    leaves = offline._tree(git, tree)
    offline._blob_limits(git, (leaves,), source_inventories=inventories)
    whole = _inventory(git, tree)
    diffs = {name: _diff(_inventory(git, revision), whole)
             for name, revision in (('head', head), ('base', base))}
    protected = sorted({row['path'] for rows in diffs.values() for row in rows
                        if repair._protected(row['path'])})
    if git.required('for-each-ref', '--format=%(refname) %(objectname)') != refs:
        raise TreeError('local_refs_changed')
    result = _result(head, base)
    result.update(disposition='candidate_tree', method=method, hold_category=None,
                  ancestor_sha=ancestor, candidate_tree_sha=tree,
                  conflicted_tree_sha=native if conflicts else None,
                  candidate_files=proposal['candidate_files'],
                  diff_against_head=diffs['head'], diff_against_base=diffs['base'],
                  protected_changed_paths=protected, requires_protected_path_review=bool(protected),
                  diff_scope='complete_tree_entries_including_directories',
                  candidate_receipt_sha256=_sha(_canonical(proposal)),
                  refs_sha256=_sha(refs))
    return result


def run(*, repo, head, base, allowed_paths, output):
    """Return and exclusively save an advisory whole-tree receipt outside the store.

    Candidate files retain the exact replacement envelopes so a receiver can
    reconstruct the proposal from the same head/base after this store is removed.
    Semantic holds indicate only a possible future proposal route. Consumer
    verification, actual remote freshness and separate writer gates still apply.
    Existing output, unsafe output, and failed output writes raise TreeError.
    """
    try:
        destination = offline._output(output, repo)
    except (offline.CandidateError, OSError, TypeError, ValueError):
        raise TreeError('unsafe_output') from None
    try:
        result = _prepare(repo, head, base, allowed_paths, destination.parent)
    except TreeError as error:
        result = _result(head, base, reason=str(error))
    except (offline.CandidateError, repair.RepairRefusal) as error:
        reason = str(error)
        result = _result(head, base, reason=reason if reason in KNOWN_REFUSALS else 'candidate_refused')
    except (OSError, TypeError, ValueError, KeyError, RecursionError):
        result = _result(head, base, reason='tree_preparation_failed')
    raw = _canonical(result) + b'\n'
    if len(raw) > MAX_REPORT_BYTES:
        result = _result(head, base, reason='report_budget')
        raw = _canonical(result) + b'\n'
    try:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        parent = os.open(destination.parent, flags)
        try:
            expected = os.stat(destination.parent, follow_symlinks=False)
            observed = os.fstat(parent)
            if ((expected.st_dev, expected.st_ino) != (observed.st_dev, observed.st_ino)
                    or not stat.S_ISDIR(observed.st_mode)):
                raise OSError('directory_changed')
            descriptor = os.open(destination.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=parent)
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(raw)
        finally:
            os.close(parent)
    except OSError:
        raise TreeError('output_unavailable') from None
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--base', required=True)
    parser.add_argument('--allow-path', action='append', default=[], dest='allowed_paths')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = run(**vars(args))
    except TreeError as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0 if result['disposition'] == 'candidate_tree' else 2


if __name__ == '__main__':
    raise SystemExit(main())
