"""Sequential, offline conflict proposals from an explicit local target manifest.

The caller owns each isolated bare store and a private output parent exclusively
for the complete run. No discovery, fetching, models, tests or writer are added.
Native clean candidates retain the candidate command's existing scope: the path
allowlist governs conflict repair, not every change in the proposed native tree.

The 240-second budget is a before-next-target launch cutoff, not a hard process
deadline. Each candidate retains its bounded store walk, 60-second Git budget and
10-second native-command limits. Trusted local filesystem operations and the
central implementation must remain available and unchanged during the run.
"""

import argparse
import hashlib
import json
import math
import os
import re
import stat
import time
from contextlib import ExitStack
from pathlib import Path

import integration_baseline as baseline
import merge_conflict_candidate as candidate
import merge_conflict_repair as repair


MAX_MANIFEST_BYTES = 64 * 1024
MAX_TARGETS = 4
MAX_RESULT_BYTES = 4 * 1024 * 1024
MAX_TOTAL_RESULT_BYTES = 16 * 1024 * 1024
MAX_SUMMARY_BYTES = 64 * 1024
MAX_IMPLEMENTATION_BYTES = 1024 * 1024
MAX_LAUNCH_SECONDS = 240
_clock = time.monotonic
AUTHORITY = {name + '_authorized': False for name in
             ('download', 'inference', 'admission', 'promotion', 'write', 'merge')}
STATES = ('candidate', 'hold', 'error', 'not_run')


class BatchError(ValueError):
    """A fixed, source-free diagnostic; invalid preflight creates no output."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BatchError('duplicate_json_key')
        result[key] = value
    return result


def _nonfinite(_):
    raise BatchError('nonfinite_json')


def _float(value):
    result = float(value)
    if not math.isfinite(result):
        raise BatchError('nonfinite_json')
    return result


def _json(raw):
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                          parse_constant=_nonfinite, parse_float=_float)
    except BatchError:
        raise
    except (ValueError, RecursionError):
        raise BatchError('invalid_json') from None


def _path(value):
    try:
        text = os.fspath(value)
    except TypeError:
        raise BatchError('invalid_absolute_path') from None
    if (type(text) is not str or not 1 <= len(text) <= 4096 or not text.startswith('/')
            or any(ord(char) < 32 or ord(char) == 127 for char in text)
            or any(part in ('', '.', '..') for part in text.split('/')[1:])):
        raise BatchError('invalid_absolute_path')
    try:
        if len(text.encode('utf-8')) > 4096:
            raise BatchError('invalid_absolute_path')
    except UnicodeError:
        raise BatchError('invalid_absolute_path') from None
    return Path(text)


def _directory(path):
    """Open an absolute directory one component at a time, never following links."""
    if not all(hasattr(os, name) for name in ('O_NOFOLLOW', 'O_DIRECTORY', 'O_NONBLOCK', 'geteuid')):
        raise BatchError('unsupported_filesystem_safety')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = None
    try:
        descriptor = os.open('/', flags)
        for part in path.parts[1:]:
            following = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        return descriptor
    except OSError:
        if descriptor is not None:
            os.close(descriptor)
        raise BatchError('unsafe_directory') from None


def _read(descriptor, name, maximum, *, private=False):
    """Bounded regular-file read anchored to an already validated directory."""
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(name, flags, dir_fd=descriptor), 'rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise BatchError('unsafe_input_file')
            if private and (before.st_uid != os.geteuid() or before.st_mode & 0o077 or before.st_nlink != 1):
                raise BatchError('unsafe_private_receipt')
            if before.st_size > maximum:
                raise BatchError('file_byte_budget')
            raw = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
            if len(raw) > maximum:
                raise BatchError('file_byte_budget')
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise BatchError('input_changed')
            return raw
    except OSError:
        raise BatchError('input_unavailable') from None


def _read_path(path, maximum):
    descriptor = _directory(path.parent)
    try:
        return _read(descriptor, path.name, maximum)
    finally:
        os.close(descriptor)


def _implementation():
    paths = [Path(__file__).absolute(), Path(candidate.__file__).absolute(),
             Path(repair.__file__).absolute(), Path(baseline.__file__).absolute()]
    expected = ('merge_conflict_batch.py', 'merge_conflict_candidate.py',
                'merge_conflict_repair.py', 'integration_baseline.py')
    if tuple(path.name for path in paths) != expected:
        raise BatchError('implementation_identity_unavailable')
    files = {name: _sha(_read_path(_path(path), MAX_IMPLEMENTATION_BYTES))
             for name, path in zip(expected, paths)}
    return files, paths


def _manifest(raw):
    if not 0 < len(raw) <= MAX_MANIFEST_BYTES:
        raise BatchError('manifest_byte_budget')
    value = _json(raw)
    if (type(value) is not dict or set(value) != {'schema_version', 'targets'}
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or type(value['targets']) is not list or not 1 <= len(value['targets']) <= MAX_TARGETS):
        raise BatchError('invalid_manifest')
    ids = set()
    for target in value['targets']:
        if type(target) is not dict or set(target) != {'id', 'repo', 'head', 'base', 'allowed_paths'}:
            raise BatchError('invalid_target_shape')
        identifier = target['id']
        if (type(identifier) is not str or re.fullmatch(r'[a-z][a-z0-9_]{0,63}', identifier) is None
                or identifier in ids):
            raise BatchError('invalid_target_id')
        ids.add(identifier)
        if not baseline.valid_sha(target['head']) or not baseline.valid_sha(target['base']):
            raise BatchError('invalid_revision')
        if type(target['repo']) is not str:
            raise BatchError('invalid_absolute_path')
        _path(target['repo'])
        paths = target['allowed_paths']
        if type(paths) is not list or len(paths) > repair.MAX_PATHS:
            raise BatchError('invalid_allowed_paths')
        try:
            folded = [repair._path(path).casefold() for path in paths]
        except repair.RepairRefusal:
            raise BatchError('invalid_allowed_paths') from None
        if (len(set(folded)) != len(folded)
                or any(other.startswith(path + '/') for path in folded for other in folded if path != other)):
            raise BatchError('allowed_path_collision')
    return value


def _same_directory(path, descriptor):
    other = _directory(path)
    try:
        first, second = os.fstat(descriptor), os.fstat(other)
        if (first.st_dev, first.st_ino) != (second.st_dev, second.st_ino):
            raise BatchError('directory_identity_changed')
    finally:
        os.close(other)


def _private_owner(descriptor):
    metadata = os.fstat(descriptor)
    if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022:
        raise BatchError('exclusive_directory_required')
    return metadata


def _preflight(manifest, manifest_path, output, source_paths, stack):
    stores, identities = [], set()
    for target in manifest['targets']:
        path = _path(target['repo'])
        if any(path == other or path.is_relative_to(other) or other.is_relative_to(path) for other in stores):
            raise BatchError('overlapping_repositories')
        descriptor = _directory(path)
        stack.callback(os.close, descriptor)
        metadata = _private_owner(descriptor)
        identity = (metadata.st_dev, metadata.st_ino)
        if identity in identities:
            raise BatchError('repository_alias')
        identities.add(identity)
        stores.append(path)
    if (any(output.is_relative_to(path) or path.is_relative_to(output) for path in stores)
            or output == manifest_path or manifest_path.is_relative_to(output)
            or any(output.is_relative_to(path.parent.parent) for path in source_paths)):
        raise BatchError('unsafe_output_location')
    parent = _directory(output.parent)
    stack.callback(os.close, parent)
    _private_owner(parent)
    try:
        os.stat(output.name, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        pass
    except OSError:
        raise BatchError('output_unavailable') from None
    else:
        raise BatchError('output_already_exists')
    # Reuse the candidate command's bounded symlink/metadata inspection for all
    # stores before creating any output. Git/commit inspection stays in run().
    for path in stores:
        try:
            candidate._store(path)
        except candidate.CandidateError:
            raise BatchError('unsafe_repository') from None
    return parent, stores


def _receipt(value, target):
    fields = {'schema_version', 'mode', 'disposition', 'reason', 'head_sha', 'base_sha',
              'ancestor_sha', 'native_tree_sha', 'conflicted_tree_sha', 'repaired_tree_sha',
              'candidate_files', 'requires_independent_verification', 'remote_freshness_verified',
              'write_authorized', 'merge_authorized'}
    if (type(value) is not dict or set(value) != fields or type(value['schema_version']) is not int
            or value['schema_version'] != 1 or value['mode'] != 'offline_candidate'
            or value['head_sha'] != target['head'] or value['base_sha'] != target['base']
            or value['requires_independent_verification'] is not True
            or any(value[key] is not False for key in ('remote_freshness_verified', 'write_authorized', 'merge_authorized'))
            or value['repaired_tree_sha'] is not None or type(value['candidate_files']) is not list):
        raise BatchError('invalid_candidate_receipt')
    disposition = value['disposition']
    if disposition == 'hold':
        if (value['candidate_files'] or type(value['reason']) is not str
                or re.fullmatch(r'[a-z][a-z0-9_]{0,63}', value['reason']) is None
                or any(value[key] is not None for key in ('ancestor_sha', 'native_tree_sha', 'conflicted_tree_sha'))):
            raise BatchError('invalid_candidate_receipt')
        return 'hold'
    if value['reason'] is not None or not baseline.valid_sha(value['ancestor_sha']):
        raise BatchError('invalid_candidate_receipt')
    if disposition == 'native_candidate_tree':
        if (not baseline.valid_sha(value['native_tree_sha']) or value['conflicted_tree_sha'] is not None
                or value['candidate_files']):
            raise BatchError('invalid_candidate_receipt')
    elif disposition == 'repair_candidate':
        if (value['native_tree_sha'] is not None or not baseline.valid_sha(value['conflicted_tree_sha'])
                or not 1 <= len(value['candidate_files']) <= candidate.MAX_CONFLICTS):
            raise BatchError('invalid_candidate_receipt')
        seen = set()
        for item in value['candidate_files']:
            if (type(item) is not dict or set(item) != {'path', 'input_sha256', 'content', 'content_sha256'}
                    or type(item['input_sha256']) is not dict or set(item['input_sha256']) != set(repair.INPUTS)
                    or any(type(digest) is not str or re.fullmatch(r'[0-9a-f]{64}', digest) is None
                           for digest in item['input_sha256'].values()) or type(item['content']) is not str):
                raise BatchError('invalid_candidate_receipt')
            try:
                repair._allowed(item['path'], target['allowed_paths'])
                content = item['content'].encode('utf-8')
            except (repair.RepairRefusal, UnicodeError):
                raise BatchError('invalid_candidate_receipt') from None
            if item['path'] in seen or len(content) > repair.MAX_BYTES or _sha(content) != item['content_sha256']:
                raise BatchError('invalid_candidate_receipt')
            seen.add(item['path'])
    else:
        raise BatchError('invalid_candidate_receipt')
    return 'candidate'


def _write_summary(descriptor, summary):
    raw = (json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf-8')
    if len(raw) > MAX_SUMMARY_BYTES:
        raise BatchError('summary_byte_budget')
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        with os.fdopen(os.open('summary.json', flags, 0o600, dir_fd=descriptor), 'wb') as stream:
            stream.write(raw)
    except OSError:
        raise BatchError('summary_unavailable') from None


def run(*, manifest_path, output_dir):
    """Write a new private batch directory; every declared target is accounted.

    Manifest/source hashes establish local byte identity only. They do not
    authenticate remote provenance, loaded runtime code or correctness. Input
    errors refuse the complete batch before any output or candidate execution.
    """
    manifest_path, output = _path(manifest_path), _path(output_dir)
    raw_manifest = _read_path(manifest_path, MAX_MANIFEST_BYTES)
    manifest = _manifest(raw_manifest)
    implementation, source_paths = _implementation()
    with ExitStack() as stack:
        parent, stores = _preflight(manifest, manifest_path, output, source_paths, stack)
        try:
            os.mkdir(output.name, mode=0o700, dir_fd=parent)
            descriptor = os.open(output.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, descriptor)
            os.fchmod(descriptor, 0o700)
        except OSError:
            raise BatchError('output_unavailable') from None
        rows = [{'id': target['id'], 'target_sha256': _sha(_canonical(target)),
                 'head_sha': target['head'], 'base_sha': target['base'], 'disposition': 'not_run',
                 'reason': 'not_started', 'receipt_sha256': None, 'receipt_bytes': 0}
                for target in manifest['targets']]
        total_bytes, stop_reason = 0, None
        deadline = _clock() + MAX_LAUNCH_SECONDS
        for target, repo, row in zip(manifest['targets'], stores, rows):
            if stop_reason is None and _clock() >= deadline:
                stop_reason = 'batch_launch_cutoff'
            if stop_reason is not None:
                row['reason'] = stop_reason
                continue
            try:
                _same_directory(output, descriptor)
                try:
                    returned = candidate.run(repo=repo, head=target['head'], base=target['base'],
                                             allowed_paths=target['allowed_paths'],
                                             output=output / (target['id'] + '.candidate.json'))
                except Exception:
                    # A dependency exception is never an allowed public reason,
                    # including one reusing this module's diagnostic class.
                    row.update(disposition='error', reason='candidate_error')
                    continue
                _same_directory(output, descriptor)
                remaining = min(MAX_RESULT_BYTES, MAX_TOTAL_RESULT_BYTES - total_bytes)
                raw = _read(descriptor, target['id'] + '.candidate.json', remaining, private=True)
                total_bytes += len(raw)
                receipt = _json(raw)
                if _canonical(receipt) != _canonical(returned):
                    raise BatchError('candidate_readback_mismatch')
                state = _receipt(receipt, target)
                row.update(disposition=state, reason='candidate_created' if state == 'candidate' else 'candidate_hold',
                           receipt_sha256=_sha(raw), receipt_bytes=len(raw))
            except BatchError as error:
                row.update(disposition='error', reason=str(error))
                if str(error) == 'file_byte_budget':
                    stop_reason = 'result_byte_budget'
            except Exception:
                # Includes unexpected dependency/runtime failures. Never echo
                # arbitrary exception text, Git stderr, repository paths/source.
                row.update(disposition='error', reason='candidate_error')
        try:
            current, _ = _implementation()
            if current != implementation:
                raise BatchError('implementation_changed')
            _same_directory(output, descriptor)
        except BatchError:
            for row in rows:
                if row['disposition'] == 'candidate':
                    row.update(disposition='error', reason='batch_identity_changed')
        counts = {state: sum(row['disposition'] == state for row in rows) for state in STATES}
        summary = {'schema_version': 1, 'mode': 'offline_candidate_batch',
                   'manifest_sha256': _sha(raw_manifest), 'implementation_files_sha256': implementation,
                   'implementation_sha256': _sha(_canonical(implementation)),
                   'disposition': 'candidates_produced' if counts['candidate'] == len(rows) else 'incomplete',
                   'counts': counts, 'targets': rows, 'requires_independent_verification': True,
                   'remote_freshness_verified': False, 'evidence_authenticated': False,
                   'authority': dict(AUTHORITY)}
        _write_summary(descriptor, summary)
        return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        summary = run(manifest_path=arguments.manifest, output_dir=arguments.output_dir)
    except BatchError as error:
        print(json.dumps({'schema_version': 1, 'mode': 'offline_candidate_batch', 'disposition': 'invalid',
                          'reason': str(error), 'evidence_authenticated': False, 'authority': AUTHORITY}, sort_keys=True))
        return 2
    print(json.dumps(summary, sort_keys=True, indent=2))
    return 0 if summary['disposition'] == 'candidates_produced' else 2


if __name__ == '__main__':
    raise SystemExit(main())
