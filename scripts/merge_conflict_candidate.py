"""Offline native Git and JSON conflict proposals; never check out or publish.

The operator supplies an isolated, exclusively owned bare object store containing
the exact commits. The output can contain source and must retain the source's
access restrictions. No fetching, model inference, test execution or ref updates
occur. The receiving verifier must establish remote freshness and run the
repository's independent tests before any later writer can consider a proposal.
"""

import argparse
import json
import os
import re
import selectors
import stat
import subprocess
import sys
import time
from pathlib import Path

from integration_baseline import valid_sha
from merge_conflict_repair import MAX_BYTES, propose_repair, validate_candidate


MAX_CAPTURE = 1024 * 1024
MAX_STORE_ENTRIES = 20000
MAX_TREE_ENTRIES = 4096
MAX_CONFLICTS = 16
MAX_PROPOSAL_BYTES = 512 * 1024


class CandidateError(ValueError):
    """Fixed diagnostic code, never Git stderr or source text."""


class _Git:
    def __init__(self, repo):
        self.repo = repo
        self.deadline = time.monotonic() + 60
        self.env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'WINDIR') if key in os.environ}
        self.env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1',
                        GIT_ATTR_NOSYSTEM='1', GIT_NO_LAZY_FETCH='1', LC_ALL='C')

    def call(self, *args, data=None):
        if data is not None and (type(data) is not bytes or len(data) > MAX_CAPTURE):
            raise CandidateError('git_input_budget')
        argv = ['git', '-C', str(self.repo), '--git-dir=' + str(self.repo),
                '-c', f'core.attributesFile={os.devnull}',
                '-c', f'core.hooksPath={os.devnull}', '-c', 'protocol.allow=never', *args]
        until = min(self.deadline, time.monotonic() + 10)
        output, total = bytearray(), 0
        try:
            with subprocess.Popen(argv, env=self.env, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
                try:
                    with selectors.DefaultSelector() as selector:
                        selector.register(process.stdout, selectors.EVENT_READ, 'stdout')
                        selector.register(process.stderr, selectors.EVENT_READ, 'stderr')
                        sent = 0
                        if data:
                            selector.register(process.stdin, selectors.EVENT_WRITE, 'stdin')
                        elif data is not None:
                            process.stdin.close()
                        while selector.get_map():
                            remaining = until - time.monotonic()
                            if remaining <= 0:
                                raise CandidateError('git_timeout')
                            for key, _ in selector.select(min(remaining, 0.1)):
                                if key.data == 'stdin':
                                    try:
                                        sent += os.write(key.fileobj.fileno(), data[sent:sent + 4096])
                                    except BrokenPipeError:
                                        sent = len(data)
                                    if sent == len(data):
                                        selector.unregister(key.fileobj)
                                        key.fileobj.close()
                                    continue
                                chunk = os.read(key.fileobj.fileno(), 8192)
                                if not chunk:
                                    selector.unregister(key.fileobj)
                                    continue
                                total += len(chunk)
                                if total > MAX_CAPTURE:
                                    raise CandidateError('git_output_budget')
                                if key.data == 'stdout':
                                    output.extend(chunk)
                        code = process.wait(timeout=max(0.001, until - time.monotonic()))
                except BaseException:
                    process.kill()
                    process.wait()
                    raise
        except (OSError, subprocess.TimeoutExpired):
            raise CandidateError('git_unavailable') from None
        return code, bytes(output)

    def required(self, *args, data=None):
        code, output = self.call(*args, data=data)
        if code:
            raise CandidateError('git_inspection_failed')
        return output


def _store(path):
    repo = Path(path).absolute()
    try:
        if not repo.is_dir() or repo.resolve(strict=True) != repo:
            raise CandidateError('unsafe_repository')
        forbidden = ('.git', 'commondir', 'objects/info/alternates', 'objects/info/http-alternates',
                     'info/attributes', 'info/grafts', 'shallow')
        if any((repo / name).exists() or (repo / name).is_symlink() for name in forbidden):
            raise CandidateError('unsupported_repository_metadata')
        # Git's discovery can accept a child directory or gitfile pointing to a
        # different bare store. Require the declared root to own its structure
        # before any Git call; the batch reuses this guard for every target.
        try:
            layout_valid = stat.S_ISREG((repo / 'HEAD').lstat().st_mode) and all(
                stat.S_ISDIR((repo / name).lstat().st_mode) for name in ('objects', 'refs'))
        except OSError:
            layout_valid = False
        if not layout_valid:
            raise CandidateError('repository_layout_required')
        pending, count = [repo], 0
        while pending:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    count += 1
                    if count > MAX_STORE_ENTRIES:
                        raise CandidateError('repository_budget')
                    if entry.is_symlink():
                        raise CandidateError('unsafe_repository')
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
                    elif not entry.is_file(follow_symlinks=False):
                        raise CandidateError('unsafe_repository')
    except OSError:
        raise CandidateError('repository_unavailable') from None
    return repo


def _output(path, repo):
    output = Path(path).absolute()
    try:
        if (not output.parent.is_dir() or output.resolve(strict=False) != output
                or output.exists() or output.is_relative_to(Path(repo).absolute())
                or output.is_relative_to(Path(repo).resolve(strict=False))):
            raise CandidateError('unsafe_output')
    except OSError:
        raise CandidateError('unsafe_output') from None
    return output


def _receipt(head, base, *, disposition='hold', reason=None, ancestor=None,
             tree=None, conflicted_tree=None, candidates=None):
    return {'schema_version': 1, 'mode': 'offline_candidate',
            'disposition': disposition, 'reason': reason,
            'head_sha': head if valid_sha(head) else None,
            'base_sha': base if valid_sha(base) else None,
            'ancestor_sha': ancestor, 'native_tree_sha': tree,
            'conflicted_tree_sha': conflicted_tree, 'repaired_tree_sha': None,
            'candidate_files': candidates or [],
            'requires_independent_verification': True, 'remote_freshness_verified': False,
            'write_authorized': False, 'merge_authorized': False}


def _tree(git, revision):
    raw = git.required('ls-tree', '-r', '-z', revision)
    if not raw.endswith(b'\0') and raw:
        raise CandidateError('invalid_tree_inventory')
    entries = raw.split(b'\0')[:-1]
    if len(entries) > MAX_TREE_ENTRIES:
        raise CandidateError('tree_budget')
    result = {}
    for entry in entries:
        match = re.fullmatch(rb'([0-7]{6}) (blob|commit) ([0-9a-f]{40})\t(.+)', entry)
        if match is None:
            raise CandidateError('invalid_tree_inventory')
        try:
            path = match[4].decode('utf-8')
        except UnicodeError:
            raise CandidateError('invalid_tree_path') from None
        if path in result:
            raise CandidateError('invalid_tree_inventory')
        result[path] = (match[1].decode(), match[2].decode(), match[3].decode())
    return result


def _conflicts(raw):
    """Parse documented NUL sections, not free-form conflict messages.

    https://git-scm.com/docs/git-merge-tree#OUTPUT
    An empty conflicted-file list never implies a clean merge. Only known
    content conflicts are supported; rename/directory/mode conflicts hold.
    """
    parts = raw.split(b'\0')
    if len(parts) < 4 or parts[-1] != b'' or not re.fullmatch(rb'[0-9a-f]{40}', parts[0]):
        raise CandidateError('invalid_conflict_inventory')
    index, paths = 1, []
    while index < len(parts) and parts[index]:
        try:
            paths.append(parts[index].decode('utf-8'))
        except UnicodeError:
            raise CandidateError('invalid_conflict_path') from None
        index += 1
    if not 0 < len(paths) <= MAX_CONFLICTS or len(set(paths)) != len(paths):
        raise CandidateError('unsupported_conflict_inventory')
    index += 1
    observed = set()
    while index < len(parts) - 1:
        if not re.fullmatch(rb'[1-9][0-9]*', parts[index]):
            raise CandidateError('invalid_conflict_inventory')
        count = int(parts[index])
        if count > MAX_CONFLICTS or index + count + 2 >= len(parts):
            raise CandidateError('invalid_conflict_inventory')
        try:
            related = [part.decode('utf-8') for part in parts[index + 1:index + 1 + count]]
        except UnicodeError:
            raise CandidateError('invalid_conflict_path') from None
        kind = parts[index + count + 1]
        # The subsequent free-form message is intentionally never interpreted.
        if kind == b'CONFLICT (contents)':
            if count != 1 or related[0] not in paths:
                raise CandidateError('unsupported_conflict_kind')
            observed.update(related)
        elif kind != b'Auto-merging':
            raise CandidateError('unsupported_conflict_kind')
        index += count + 3
    if index != len(parts) - 1 or observed != set(paths):
        raise CandidateError('incomplete_conflict_inventory')
    return parts[0].decode(), sorted(paths)


def _blob(git, item):
    mode, kind, oid = item
    if mode != '100644' or kind != 'blob':
        raise CandidateError('unsupported_mode')
    size_raw = git.required('cat-file', '-s', oid).strip()
    if not re.fullmatch(rb'[0-9]{1,10}', size_raw) or int(size_raw) > MAX_BYTES:
        raise CandidateError('content_budget')
    data = git.required('cat-file', 'blob', oid)
    if len(data) != int(size_raw):
        raise CandidateError('blob_identity_mismatch')
    return data


def _blob_limits(git, inventories, *, source_inventories=None):
    """Check all blob metadata; pass through only identical large regular files.

    Trusted callers may supply the ancestor/head/base inventories from preflight.
    Every large file must retain its exact path, mode and object in all three
    sources and every checked output. No large contents are extracted, and the
    default without source inventories retains the strict per-blob byte limit.
    """
    inventories = tuple(inventories)
    sources = tuple(source_inventories[name] for name in ('ancestor', 'head', 'base')) if source_inventories else ()
    unchanged = {path: item for path, item in sources[0].items()
                 if item[0] in ('100644', '100755') and item[1] == 'blob'
                 and all(source.get(path) == item for source in sources[1:])} if sources else {}
    identities = set()
    for inventory in inventories + sources:
        for mode, kind, oid in inventory.values():
            if kind != 'blob' or mode not in ('100644', '100755', '120000'):
                raise CandidateError('unsupported_mode')
            identities.add(oid)
    if not identities:
        return
    ordered = sorted(identities)
    raw = git.required('cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)',
                       data=('\n'.join(ordered) + '\n').encode('ascii'))
    rows = raw.splitlines()
    if len(rows) != len(ordered):
        raise CandidateError('incomplete_blob_inventory')
    oversized = set()
    for oid, row in zip(ordered, rows):
        match = re.fullmatch(rb'([0-9a-f]{40}) blob ([0-9]{1,10})', row)
        if match is None or match[1].decode('ascii') != oid:
            raise CandidateError('blob_identity_mismatch')
        if int(match[2]) > MAX_BYTES:
            oversized.add(oid)
    large_unchanged = {path: item for path, item in unchanged.items() if item[2] in oversized}
    for inventory in inventories + sources:
        if any(item[2] in oversized and large_unchanged.get(path) != item
               for path, item in inventory.items()):
            raise CandidateError('content_budget')
    for inventory in inventories:
        if any(inventory.get(path) != item for path, item in large_unchanged.items()):
            raise CandidateError('content_budget')


def _preflight(git, head, base):
    identity = git.required('rev-parse', '--path-format=absolute', '--absolute-git-dir', '--git-common-dir')
    if identity.splitlines() != [os.fsencode(git.repo), os.fsencode(git.repo)]:
        raise CandidateError('repository_identity_mismatch')
    if git.required('rev-parse', '--is-bare-repository').strip() != b'true':
        raise CandidateError('bare_repository_required')
    code, config = git.call('config', '--local', '--no-includes', '--name-only', '--get-regexp',
                            r'^(merge\.|include\.|includeif\.|diff\.|filter\.|core\.(attributesfile|fsmonitor)|extensions\.)')
    if code != 1 or config:
        raise CandidateError('unsupported_git_configuration')
    for revision in (head, base):
        if git.required('cat-file', '-t', revision).strip() != b'commit':
            raise CandidateError('commit_required')
    refs = git.required('for-each-ref', '--format=%(refname) %(objectname)')
    raw_bases = git.required('merge-base', '--all', head, base)
    if not re.fullmatch(rb'(?:[0-9a-f]{40}\n)+', raw_bases):
        raise CandidateError('invalid_merge_base')
    bases = raw_bases.decode('ascii').splitlines()
    if len(bases) != 1:
        raise CandidateError('ambiguous_merge_base')
    ancestor = bases[0]
    inventories = {name: _tree(git, revision)
                   for name, revision in (('ancestor', ancestor), ('head', head), ('base', base))}
    if any(path.rsplit('/', 1)[-1].casefold() == '.gitattributes'
           for inventory in inventories.values() for path in inventory):
        raise CandidateError('hold_attributes')
    _blob_limits(git, inventories.values(), source_inventories=inventories)
    return ancestor, inventories, refs


def _candidate(repo, head, base, allowed_paths):
    if not valid_sha(head) or not valid_sha(base):
        raise CandidateError('invalid_revision')
    repo = _store(repo)
    git = _Git(repo)
    ancestor, inventories, refs = _preflight(git, head, base)
    code, raw = git.call('merge-tree', '--write-tree', '--name-only', '--messages', '-z', head, base)
    if code == 0:
        raw_tree = raw.split(b'\0', 1)[0]
        if not re.fullmatch(rb'[0-9a-f]{40}', raw_tree):
            raise CandidateError('invalid_native_tree')
        tree = raw_tree.decode('ascii')
        merged_inventory = _tree(git, tree)
        _blob_limits(git, (merged_inventory,), source_inventories=inventories)
        result = _receipt(head, base, disposition='native_candidate_tree',
                          ancestor=ancestor, tree=tree)
    elif code == 1:
        tree, paths = _conflicts(raw)
        _blob_limits(git, (_tree(git, tree),), source_inventories=inventories)
        candidates, total = [], 0
        for path in paths:
            if any(path not in inventory for inventory in inventories.values()):
                raise CandidateError('missing_conflict_stage')
            stages = {name: inventory[path] for name, inventory in inventories.items()}
            source = {name: _blob(git, item) for name, item in stages.items()}
            arguments = dict(path=path, allowed_paths=allowed_paths, **source,
                             modes=tuple(stages[name][0] for name in ('ancestor', 'head', 'base')))
            proposed = propose_repair(**arguments)
            if proposed['disposition'] != 'candidate':
                raise CandidateError(proposed['reason'])
            validated = validate_candidate(proposed['candidate'], **arguments)
            if validated['disposition'] != 'candidate':
                raise CandidateError('candidate_validation_failed')
            candidate = validated['candidate']
            total += len(candidate['content'].encode('utf-8')) if candidate['content'] is not None else 0
            if total > MAX_PROPOSAL_BYTES:
                raise CandidateError('proposal_budget')
            candidates.append(candidate)
        result = _receipt(head, base, disposition='repair_candidate', ancestor=ancestor,
                          conflicted_tree=tree, candidates=candidates)
    else:
        raise CandidateError('unsupported_native_result')
    if git.required('for-each-ref', '--format=%(refname) %(objectname)') != refs:
        raise CandidateError('local_refs_changed')
    return result


def run(*, repo, head, base, allowed_paths, output):
    """Create a new private report outside the object store; holds contain no patch."""
    destination = _output(output, repo)
    try:
        result = _candidate(repo, head, base, allowed_paths)
    except CandidateError as error:
        result = _receipt(head, base, reason=str(error))
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf-8')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0)
    try:
        with os.fdopen(os.open(destination, flags, 0o600), 'wb') as stream:
            stream.write(raw)
    except OSError:
        raise CandidateError('output_unavailable') from None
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
        receipt = run(**vars(args))
    except CandidateError as error:
        print(str(error), file=sys.stderr)
        return 2
    return 2 if receipt['disposition'] == 'hold' else 0


if __name__ == '__main__':
    raise SystemExit(main())
