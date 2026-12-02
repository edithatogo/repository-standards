"""Install the fixed offline conflict tools from explicitly pinned local source.

No acquisition, hooks, PATH changes, repository enrollment, model code or writer.
Use a trusted checkout/interpreter; local digests do not authenticate their origin.
"""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys


if __name__ == '__main__':
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        print('{"disposition":"refused","reason":"isolated_python_required"}')
        raise SystemExit(2)
    # This is the operator-selected trusted source, never a consumer or cwd.
    # Standard-library paths retain precedence; site and PYTHONPATH are disabled.
    sys.path.append(str(Path(__file__).absolute().parent))

import bounded_process
import merge_conflict_launch as launch


InstallError = launch.InstallError
SOURCE_PATHS = (*launch.PAYLOAD_PATHS, 'scripts/merge_conflict_install.py')


def _git(root, executable, *args, limit=16384):
    try:
        return bounded_process.run_bounded(
            [str(executable), '--no-pager', '-C', str(root), '-c', 'protocol.allow=never',
             '-c', 'core.hooksPath=' + os.devnull, *args],
            env=launch._environment(executable), limit=limit, timeout=10)
    except bounded_process.ProcessError:
        raise InstallError('source_git_unavailable') from None


def _source(root, revision, executable):
    root = launch._path(root)
    if not launch._hex(revision, 40):
        raise InstallError('immutable_revision_required')
    with ExitStack() as stack:
        descriptor = launch._directory(root)
        stack.callback(os.close, descriptor)
        launch._owner(descriptor)
        scripts = launch._directory(root / 'scripts')
        stack.callback(os.close, scripts)
        launch._owner(scripts)
        actual = _git(root, executable, 'rev-parse', '--show-toplevel').decode('utf-8').strip()
        commit = _git(root, executable, 'rev-parse', '--verify', revision + '^{commit}').decode('ascii').strip()
        tree = _git(root, executable, 'rev-parse', '--verify', revision + '^{tree}').decode('ascii').strip()
        if actual != str(root) or commit != revision or not launch._hex(tree, 40):
            raise InstallError('source_revision_mismatch')
        entries = _git(root, executable, 'ls-tree', '-z', revision, '--', *SOURCE_PATHS).split(b'\0')
        objects = {}
        for entry in entries:
            if not entry:
                continue
            metadata, name = entry.decode('utf-8').split('\t')
            mode, kind, blob = metadata.split(' ')
            if mode != '100644' or kind != 'blob' or not launch._hex(blob, 40) or name in objects:
                raise InstallError('invalid_source_tree')
            objects[name] = blob
        if set(objects) != set(SOURCE_PATHS):
            raise InstallError('incomplete_source_tree')
        payloads, total = {}, 0
        for path in SOURCE_PATHS:
            raw = launch._read(scripts, Path(path).name, launch.MAX_FILE_BYTES, private=False)
            expected = _git(root, executable, 'cat-file', 'blob', objects[path], limit=launch.MAX_FILE_BYTES)
            total += len(raw)
            if total > launch.MAX_TOTAL_BYTES or raw != expected or launch._blob(raw) != objects[path]:
                raise InstallError('source_revision_mismatch')
            payloads[path] = raw
        # The installer and its already imported helpers must be the same bytes
        # that the caller selected. This is still an explicitly trusted bootstrap.
        for module in (sys.modules[__name__], launch, bounded_process):
            path = Path(module.__file__).absolute()
            supplied = payloads['scripts/' + path.name]
            local = launch._directory(path.parent)
            try:
                if launch._read(local, path.name, launch.MAX_FILE_BYTES, private=False) != supplied:
                    raise InstallError('executed_source_mismatch')
            finally:
                os.close(local)
        return tree, payloads


def _write_file(descriptor, name, raw):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(name, flags, 0o600, dir_fd=descriptor), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fchmod(stream.fileno(), 0o400)


def _identity(metadata):
    return metadata.st_dev, metadata.st_ino


def _open_created(parent, name, expected):
    opened = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        if _identity(os.fstat(opened)) != _identity(expected):
            raise InstallError('installation_changed')
        return opened
    except BaseException:
        os.close(opened)
        raise


def _cleanup(parent, name, created, descriptor, scripts_created, scripts):
    """Remove only our fixed new files, through held descriptors, on failure."""
    try:
        if descriptor is not None:
            if scripts_created is not None:
                if scripts is not None:
                    for path in launch.PAYLOAD_PATHS:
                        try:
                            os.unlink(Path(path).name, dir_fd=scripts)
                        except FileNotFoundError:
                            pass
                observed = os.stat('scripts', dir_fd=descriptor, follow_symlinks=False)
                if _identity(observed) != _identity(scripts_created):
                    raise InstallError('installation_cleanup_failed')
                os.rmdir('scripts', dir_fd=descriptor)
            try:
                os.unlink('installation.json', dir_fd=descriptor)
            except FileNotFoundError:
                pass
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if _identity(current) != _identity(created):
            raise InstallError('installation_cleanup_failed')
        os.rmdir(name, dir_fd=parent)
    except OSError:
        raise InstallError('installation_cleanup_failed') from None


def install(*, source_root, revision, destination, git_path):
    source_root, destination = launch._path(source_root), launch._path(destination)
    if destination.is_relative_to(source_root) or source_root.is_relative_to(destination):
        raise InstallError('unsafe_installation_location')
    try:
        git_path = launch._path(git_path).resolve(strict=True)
        runtime = launch.runtime_identity(git_path, bounded_process)
        tree, sources = _source(source_root, revision, git_path)
        manifest = {'schema_version': 1, 'scope': 'central_conflict_installation',
                    'source_revision': revision, 'source_tree': tree,
                    'installer_sha256': launch._sha(sources['scripts/merge_conflict_install.py']),
                    'files': {path: {'bytes': len(sources[path]), 'sha256': launch._sha(sources[path]),
                                     'git_blob': launch._blob(sources[path])} for path in launch.PAYLOAD_PATHS},
                    'runtime': runtime, 'evidence_authenticated': False, 'authority': dict(launch.AUTHORITY)}
        launch._manifest(manifest)
        raw = launch._canonical(manifest) + b'\n'
        if len(raw) > launch.MAX_MANIFEST_BYTES:
            raise InstallError('manifest_byte_budget')
        with ExitStack() as stack:
            parent = launch._directory(destination.parent)
            stack.callback(os.close, parent)
            launch._owner(parent)
            try:
                os.mkdir(destination.name, 0o700, dir_fd=parent)
            except FileExistsError:
                raise InstallError('installation_already_exists') from None
            try:
                created = os.stat(destination.name, dir_fd=parent, follow_symlinks=False)
            except OSError:
                raise InstallError('installation_cleanup_failed') from None
            descriptor, scripts, scripts_created = None, None, None
            try:
                descriptor = _open_created(parent, destination.name, created)
                stack.callback(os.close, descriptor)
                os.fchmod(descriptor, 0o700)
                os.mkdir('scripts', 0o700, dir_fd=descriptor)
                scripts_created = os.stat('scripts', dir_fd=descriptor, follow_symlinks=False)
                scripts = _open_created(descriptor, 'scripts', scripts_created)
                stack.callback(os.close, scripts)
                os.fchmod(scripts, 0o700)
                for path in launch.PAYLOAD_PATHS:
                    _write_file(scripts, Path(path).name, sources[path])
                _write_file(descriptor, 'installation.json', raw)
                launch.verify_installation(destination, launch._sha(raw))
            except BaseException:
                _cleanup(parent, destination.name, created, descriptor, scripts_created, scripts)
                raise
        return {'schema_version': 1, 'scope': 'central_conflict_installation', 'disposition': 'installed',
                'source_revision': revision, 'source_tree': tree, 'manifest_sha256': launch._sha(raw),
                'payload_files': len(launch.PAYLOAD_PATHS), 'python_version': runtime['python']['version'],
                'git_version': runtime['git']['version'],
                'runtime_binary_sha256': {name: record['sha256'] for name, record in runtime.items()},
                'evidence_authenticated': False,
                'authority': dict(launch.AUTHORITY)}
    except (ValueError, TypeError, KeyError, OSError, RecursionError) as error:
        if isinstance(error, InstallError):
            raise
        raise InstallError('installation_unavailable') from None


def main(argv=None):
    try:
        parser = launch._Parser(description=__doc__)
        parser.add_argument('--source-root', required=True)
        parser.add_argument('--revision', required=True)
        parser.add_argument('--destination', required=True)
        parser.add_argument('--git', dest='git_path', required=True)
        args = parser.parse_args(argv)
        receipt = install(**vars(args))
        print(json.dumps(receipt, sort_keys=True))
        return 0
    except InstallError as error:
        report = launch._failure(str(error))
        report['scope'] = 'central_conflict_installation'
        print(json.dumps(report, sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
