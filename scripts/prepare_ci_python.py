"""Prepare one private copied CPython for the hosted validation jobs.

The caller trusts setup-python and the ephemeral runner. This copies that
interpreter; it does not authenticate its origin or change shared tool-cache
permissions. A failed preparation never exports the partial environment, which
is left in RUNNER_TEMP for the runner's normal cleanup and cannot be reused.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import venv


VERSION = (3, 15, 1)
MAX_EXECUTABLE_BYTES = 64 * 1024 * 1024
DESTINATION = 'standards-test-python'


def _absolute(value):
    if not value or any(char in value for char in '\r\n\0'):
        raise ValueError('invalid_ci_path')
    path = Path(value)
    if not path.is_absolute():
        raise ValueError('invalid_ci_path')
    return path


def _digest(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_EXECUTABLE_BYTES:
            raise ValueError('invalid_python_executable')
        raw = stream.read(MAX_EXECUTABLE_BYTES + 1)
        after = os.fstat(stream.fileno())
        if (len(raw) != before.st_size or before.st_size != after.st_size or
                before.st_mtime_ns != after.st_mtime_ns or
                before.st_ctime_ns != after.st_ctime_ns):
            raise ValueError('changed_python_executable')
        return hashlib.sha256(raw).hexdigest()


def _identity(metadata):
    # Reads may update access time; content, ownership and mutation metadata
    # must not change while the private copy is prepared.
    return (metadata.st_dev, metadata.st_ino, metadata.st_mode, metadata.st_uid,
            metadata.st_gid, metadata.st_nlink, metadata.st_size,
            metadata.st_mtime_ns, metadata.st_ctime_ns)


def prepare(*, with_pip=False):
    if (os.name != 'posix' or sys.implementation.name != 'cpython' or
            sys.version_info[:3] != VERSION or os.environ.get('GITHUB_ACTIONS') != 'true' or
            not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode)):
        raise ValueError('unsupported_ci_runtime')
    root = _absolute(os.environ.get('RUNNER_TEMP'))
    path_file = _absolute(os.environ.get('GITHUB_PATH'))
    if root.resolve(strict=True) != root or path_file.parent.resolve(strict=True) != path_file.parent:
        raise ValueError('linked_ci_path')
    root_stat = root.stat()
    if not stat.S_ISDIR(root_stat.st_mode) or root_stat.st_uid != os.geteuid():
        raise ValueError('invalid_ci_directory')
    path_descriptor = os.open(path_file, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        path_stat = os.fstat(path_descriptor)
        if (not stat.S_ISREG(path_stat.st_mode) or path_stat.st_nlink != 1 or
                path_stat.st_uid != os.geteuid()):
            raise ValueError('invalid_ci_command_file')
        source = Path(sys.executable).resolve(strict=True)
        source_stat = source.stat()
        source_parent_stat = source.parent.stat()
        source_digest = _digest(source)
        target = root / DESTINATION
        previous_umask = os.umask(0o077)
        try:
            # Atomic refusal of an existing directory or link, before venv can
            # reuse a destination. EnvBuilder never clears an existing tree.
            target.mkdir(mode=0o700)
            venv.EnvBuilder(with_pip=with_pip, symlinks=False).create(target)
        finally:
            os.umask(previous_umask)
        binary_dir = target / 'bin'
        copied = binary_dir / 'python'
        for directory in (target, binary_dir):
            metadata = directory.lstat()
            if (not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid() or
                    stat.S_IMODE(metadata.st_mode) != 0o700):
                raise ValueError('unsafe_copied_directory')
        metadata = copied.lstat()
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1 or
                metadata.st_uid != os.geteuid() or
                (metadata.st_dev, metadata.st_ino) == (source_stat.st_dev, source_stat.st_ino) or
                not metadata.st_mode & stat.S_IXUSR or copied.resolve(strict=True) != copied or
                _digest(copied) != source_digest):
            raise ValueError('unsafe_copied_executable')
        copied_descriptor = os.open(copied, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if _identity(os.fstat(copied_descriptor)) != _identity(metadata):
                raise ValueError('changed_copied_executable')
            os.fchmod(copied_descriptor, 0o700)
            if stat.S_IMODE(os.fstat(copied_descriptor).st_mode) != 0o700:
                raise ValueError('unsafe_copied_executable')
        finally:
            os.close(copied_descriptor)
        # Match the installer's isolated startup, without inheriting tool-cache
        # library search or Python import overrides. The fixed probe is tiny.
        probe = subprocess.run(
            [str(copied), '-I', '-S', '-B', '-c',
             'import sys; print(sys.version_info[:3]); print(sys.flags.isolated, '
             'sys.flags.no_site, sys.flags.dont_write_bytecode)'],
            env={'PATH': os.defpath, 'LC_ALL': 'C'}, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=15, check=False)
        if probe.returncode != 0 or probe.stdout != f'{VERSION}\n1 1 1\n'.encode('ascii'):
            raise ValueError('isolated_startup_failed')
        # Source modes and bytes stay unchanged; no shared-runtime chmod.
        if (_identity(source.stat()) != _identity(source_stat) or
                _identity(source.parent.stat()) != _identity(source_parent_stat) or
                _digest(source) != source_digest):
            raise ValueError('source_runtime_changed')
        exported = (str(binary_dir) + '\n').encode('utf-8')
        if os.write(path_descriptor, exported) != len(exported):
            raise OSError('incomplete_ci_path_export')
        return {'status': 'prepared', 'python_version': '.'.join(map(str, VERSION)),
                'python_sha256': source_digest, 'isolated_startup_verified': True,
                'pip_included': with_pip}
    finally:
        os.close(path_descriptor)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-pip', action='store_true',
                        help='include offline bundled pip for hash-locked policy dependencies')
    args = parser.parse_args(argv)
    try:
        receipt = prepare(with_pip=args.with_pip)
    except (OSError, ValueError, subprocess.SubprocessError):
        print(json.dumps({'status': 'held', 'reason': 'ci_runtime_preparation_failed'},
                         sort_keys=True))
        return 2
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
