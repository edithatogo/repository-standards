"""Verify a private central installation and run its existing offline commands.

Invoke the trusted launcher with a trusted CPython 3.15.2 using -I -S -B.
The externally supplied manifest digest binds local bytes. It does not authenticate
the already executing launcher, interpreter, operating system or source publisher.
The caller must own the installation and its inputs exclusively for the run.
"""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import types


PYTHON_VERSION = '3.15.2'
MIN_GIT = (2, 38, 0)
MAX_MANIFEST_BYTES = 16 * 1024
MAX_FILE_BYTES = 128 * 1024
MAX_TOTAL_BYTES = 512 * 1024
MAX_BINARY_BYTES = 64 * 1024 * 1024
PAYLOAD_PATHS = ('scripts/bounded_process.py', 'scripts/integration_baseline.py',
                 'scripts/merge_conflict_repair.py', 'scripts/merge_conflict_candidate.py',
                 'scripts/merge_conflict_batch.py', 'scripts/merge_conflict_verify.py',
                 'scripts/merge_conflict_launch.py')
AUTHORITY = {name + '_authorized': False for name in
             ('download', 'inference', 'admission', 'promotion', 'write', 'merge')}


class InstallError(ValueError):
    """Fixed diagnostic without source, local paths or native-command output."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def _hex(value, length):
    return type(value) is str and re.fullmatch('[0-9a-f]{' + str(length) + '}', value) is not None


def _path(value):
    try:
        text = os.fspath(value)
        if (type(text) is not str or not text.startswith('/') or len(text.encode('utf-8')) > 4096
                or any(ord(char) < 32 or ord(char) == 127 for char in text)
                or any(part in ('', '.', '..') for part in text.split('/')[1:])):
            raise InstallError('invalid_absolute_path')
        return Path(text)
    except (TypeError, UnicodeError):
        raise InstallError('invalid_absolute_path') from None


def _directory(path):
    if (os.name != 'posix' or not all(hasattr(os, name) for name in
            ('O_NOFOLLOW', 'O_DIRECTORY', 'O_NONBLOCK', 'geteuid'))):
        raise InstallError('unsupported_filesystem_safety')
    descriptor = None
    try:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        descriptor = os.open('/', flags)
        for part in _path(path).parts[1:]:
            following = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        return descriptor
    except (OSError, InstallError):
        if descriptor is not None:
            os.close(descriptor)
        raise InstallError('unsafe_directory') from None


def _owner(descriptor, *, private=False):
    metadata = os.fstat(descriptor)
    if (metadata.st_uid != os.geteuid() or metadata.st_mode & (0o077 if private else 0o022)):
        raise InstallError('exclusive_directory_required')
    return metadata


def _read(descriptor, name, maximum, *, private):
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(name, flags, dir_fd=descriptor), 'rb') as stream:
            before = os.fstat(stream.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_uid != os.geteuid() or before.st_mode & 0o022
                    or (private and stat.S_IMODE(before.st_mode) != 0o400)):
                raise InstallError('unsafe_installation_file')
            if not 0 < before.st_size <= maximum:
                raise InstallError('file_byte_budget')
            raw = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
            if (len(raw) != before.st_size or len(raw) > maximum
                    or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                    != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
                raise InstallError('file_changed')
            return raw
    except OSError:
        raise InstallError('installation_file_unavailable') from None


def _inventory(descriptor, expected):
    seen = set()
    with os.scandir(descriptor) as entries:
        for entry in entries:
            if entry.name not in expected or entry.name in seen:
                raise InstallError('unexpected_installation_file')
            seen.add(entry.name)
    if seen != set(expected):
        raise InstallError('incomplete_installation')


def _pairs(items):
    result = {}
    for name, value in items:
        if name in result:
            raise InstallError('duplicate_manifest_key')
        result[name] = value
    return result


def _json(raw):
    def reject(_):
        raise InstallError('invalid_manifest')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=reject)
    except (ValueError, RecursionError, UnicodeError):
        raise InstallError('invalid_manifest') from None


def _binary(path):
    """Identify an explicitly selected local executable, not its publisher."""
    path = _path(path)
    descriptor = _directory(path.parent)
    try:
        if os.fstat(descriptor).st_mode & 0o022:
            raise InstallError('unsafe_runtime_directory')
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path.name, flags, dir_fd=descriptor), 'rb') as stream:
            before = os.fstat(stream.fileno())
            if (not stat.S_ISREG(before.st_mode) or not before.st_mode & 0o111
                    or before.st_mode & 0o022
                    or not 0 < before.st_size <= MAX_BINARY_BYTES):
                raise InstallError('unsafe_runtime_binary')
            digest, count = hashlib.sha256(), 0
            while chunk := stream.read(min(65536, MAX_BINARY_BYTES + 1 - count)):
                digest.update(chunk)
                count += len(chunk)
                if count > MAX_BINARY_BYTES:
                    raise InstallError('runtime_byte_budget')
            after = os.fstat(stream.fileno())
            if (count != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                    != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
                raise InstallError('runtime_changed')
            return {'bytes': count, 'sha256': digest.hexdigest()}
    except OSError:
        raise InstallError('runtime_unavailable') from None
    finally:
        os.close(descriptor)


def _environment(git_path):
    return {'PATH': str(git_path.parent), 'LC_ALL': 'C', 'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_TERMINAL_PROMPT': '0',
            'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_ATTR_NOSYSTEM': '1', 'GIT_NO_LAZY_FETCH': '1'}


def runtime_identity(git_path, bounded):
    if sys.implementation.name != 'cpython' or sys.version.split()[0] != PYTHON_VERSION:
        raise InstallError('qualified_python_required')
    try:
        python_path = Path(sys.executable).resolve(strict=True)
        git_path = _path(git_path)
        if git_path.name != 'git':
            raise InstallError('explicit_git_binary_required')
        python = {'implementation': 'cpython', 'version': PYTHON_VERSION, **_binary(python_path)}
        native = _binary(git_path)
        raw = bounded.run_bounded([str(git_path), '--version'], env=_environment(git_path),
                                  limit=256, timeout=5)
        match = re.fullmatch(rb'git version ([0-9]+)\.([0-9]+)\.([0-9]+)(?:[ .][^\r\n]*)?\n', raw)
        if match is None or tuple(int(part) for part in match.groups()) < MIN_GIT:
            raise InstallError('qualified_git_required')
        version = '.'.join(part.decode('ascii') for part in match.groups())
        return {'python': python, 'git': {'path': str(git_path), 'version': version, **native}}
    except (OSError, ValueError) as error:
        if isinstance(error, InstallError):
            raise
        raise InstallError('runtime_probe_failed') from None


def _manifest(value):
    fields = {'schema_version', 'scope', 'source_revision', 'source_tree', 'installer_sha256',
              'files', 'runtime', 'evidence_authenticated', 'authority'}
    if (type(value) is not dict or set(value) != fields
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or value['scope'] != 'central_conflict_installation'
            or not _hex(value['source_revision'], 40) or not _hex(value['source_tree'], 40)
            or not _hex(value['installer_sha256'], 64)
            or value['evidence_authenticated'] is not False
            or type(value['authority']) is not dict or set(value['authority']) != set(AUTHORITY)
            or any(item is not False for item in value['authority'].values())
            or type(value['files']) is not dict or set(value['files']) != set(PAYLOAD_PATHS)
            or type(value['runtime']) is not dict or set(value['runtime']) != {'python', 'git'}):
        raise InstallError('invalid_manifest')
    for record in value['files'].values():
        if (type(record) is not dict or set(record) != {'bytes', 'sha256', 'git_blob'}
                or type(record['bytes']) is not int or not 0 < record['bytes'] <= MAX_FILE_BYTES
                or not _hex(record['sha256'], 64) or not _hex(record['git_blob'], 40)):
            raise InstallError('invalid_manifest')
    for name, record in value['runtime'].items():
        fields = {'version', 'sha256', 'bytes', 'implementation' if name == 'python' else 'path'}
        if (type(record) is not dict or set(record) != fields or not _hex(record['sha256'], 64)
                or type(record['bytes']) is not int or not 0 < record['bytes'] <= MAX_BINARY_BYTES
                or type(record['version']) is not str
                or re.fullmatch(r'[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}', record['version']) is None):
            raise InstallError('invalid_manifest')
        if name == 'python' and (record['implementation'] != 'cpython' or record['version'] != PYTHON_VERSION):
            raise InstallError('invalid_manifest')
        if name == 'git':
            _path(record['path'])
            if Path(record['path']).name != 'git' or tuple(map(int, record['version'].split('.'))) < MIN_GIT:
                raise InstallError('invalid_manifest')


def verify_installation(root, expected_digest):
    if not _hex(expected_digest, 64):
        raise InstallError('installation_digest_required')
    root = _path(root)
    with ExitStack() as stack:
        descriptor = _directory(root)
        stack.callback(os.close, descriptor)
        original = _owner(descriptor, private=True)
        _inventory(descriptor, {'scripts', 'installation.json'})
        raw = _read(descriptor, 'installation.json', MAX_MANIFEST_BYTES, private=True)
        if _sha(raw) != expected_digest:
            raise InstallError('installation_digest_mismatch')
        manifest = _json(raw)
        _manifest(manifest)
        if _canonical(manifest) + b'\n' != raw:
            raise InstallError('noncanonical_manifest')
        scripts = _directory(root / 'scripts')
        stack.callback(os.close, scripts)
        _owner(scripts, private=True)
        _inventory(scripts, {Path(path).name for path in PAYLOAD_PATHS})
        payloads, total = {}, 0
        for path in PAYLOAD_PATHS:
            content = _read(scripts, Path(path).name, MAX_FILE_BYTES, private=True)
            total += len(content)
            record = {'bytes': len(content), 'sha256': _sha(content), 'git_blob': _blob(content)}
            if total > MAX_TOTAL_BYTES or record != manifest['files'][path]:
                raise InstallError('installation_source_mismatch')
            payloads[path] = content
        current = _directory(root)
        try:
            observed = os.fstat(current)
            if (original.st_dev, original.st_ino) != (observed.st_dev, observed.st_ino):
                raise InstallError('installation_changed')
        finally:
            os.close(current)
    return manifest, payloads


def _load(root, path, raw):
    name = Path(path).stem
    if name in sys.modules:
        raise InstallError('ambient_module_present')
    module = types.ModuleType(name)
    module.__file__ = str(root / path)
    module.__package__ = ''
    sys.modules[name] = module
    # Execute exactly the bounded bytes already checked, without an import path
    # pointing at the installation, current directory or any consumer repository.
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    return module


class _Parser(argparse.ArgumentParser):
    def error(self, _message):
        raise InstallError('invalid_arguments')


def _failure(reason):
    return {'schema_version': 1, 'scope': 'central_conflict_execution', 'disposition': 'refused',
            'reason': reason, 'evidence_authenticated': False, 'authority': dict(AUTHORITY)}


def main(argv=None):
    try:
        if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
            raise InstallError('isolated_python_required')
        arguments = sys.argv[1:] if argv is None else argv
        if len(arguments) > 256 or sum(len(item.encode('utf-8')) for item in arguments) > 65536:
            raise InstallError('argument_budget')
        parser = _Parser(description=__doc__)
        parser.add_argument('--installation-sha256', required=True)
        commands = parser.add_subparsers(dest='command', required=True, parser_class=_Parser)
        single = commands.add_parser('candidate')
        for name in ('repo', 'head', 'base', 'output'):
            single.add_argument('--' + name, required=True)
        single.add_argument('--allow-path', dest='allowed_paths', action='append', default=[])
        batch = commands.add_parser('batch')
        batch.add_argument('--manifest', required=True)
        batch.add_argument('--output-dir', required=True)
        assembly = commands.add_parser('assemble')
        for name in ('repo', 'head', 'base', 'candidate-sha256', 'output'):
            assembly.add_argument('--' + name, required=True)
        assembly.add_argument('--candidate', dest='candidate_path', required=True)
        assembly.add_argument('--allow-path', dest='allowed_paths', action='append', default=[])
        args = parser.parse_args(arguments)
        root = _path(Path(__file__).absolute().parents[1])
        manifest, payloads = verify_installation(root, args.installation_sha256)
        output = _path(args.output_dir if args.command == 'batch' else args.output)
        if output.is_relative_to(root) or root.is_relative_to(output):
            raise InstallError('unsafe_output_location')
        bounded = _load(root, PAYLOAD_PATHS[0], payloads[PAYLOAD_PATHS[0]])
        git_path = _path(manifest['runtime']['git']['path'])
        if runtime_identity(git_path, bounded) != manifest['runtime']:
            raise InstallError('runtime_identity_mismatch')
        os.environ.clear()
        os.environ.update(_environment(git_path))
        loaded = {Path(path).stem: _load(root, path, payloads[path]) for path in PAYLOAD_PATHS[1:-1]}
        try:
            if args.command == 'candidate':
                result = loaded['merge_conflict_candidate'].run(
                    repo=_path(args.repo), head=args.head, base=args.base,
                    allowed_paths=args.allowed_paths, output=output)
                accepted = result['disposition'] in ('native_candidate_tree', 'repair_candidate')
            elif args.command == 'batch':
                result = loaded['merge_conflict_batch'].run(manifest_path=_path(args.manifest), output_dir=output)
                accepted = result['disposition'] == 'candidates_produced'
            else:
                result = loaded['merge_conflict_verify'].run(
                    repo=_path(args.repo), head=args.head, base=args.base,
                    allowed_paths=args.allowed_paths, candidate_path=_path(args.candidate_path),
                    candidate_sha256=args.candidate_sha256, output=output)
                accepted = result['disposition'] == 'assembled'
        except (ValueError, TypeError, KeyError, OSError):
            raise InstallError(args.command + '_refused') from None
        disposition = ('assembled' if args.command == 'assemble' else 'candidate') if accepted else 'incomplete'
        report = {'schema_version': 1, 'scope': 'central_conflict_execution',
                  'disposition': disposition, 'reason': None,
                  'source_revision': manifest['source_revision'], 'installation_sha256': args.installation_sha256,
                  'evidence_authenticated': False, 'authority': dict(AUTHORITY)}
        print(json.dumps(report, sort_keys=True))
        return 0 if accepted else 2
    except (ValueError, TypeError, KeyError, OSError, RecursionError) as error:
        reason = str(error) if isinstance(error, InstallError) else 'installation_unavailable'
        print(json.dumps(_failure(reason), sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
