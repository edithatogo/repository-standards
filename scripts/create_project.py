#!/usr/bin/env python3
"""Create an agentic starter in a new directory without overwriting work."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

from conductor_runtime import checked_path

ROOT = Path(__file__).resolve().parents[1]
_PUB_PROFILE_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
_PUB_PROFILE_MAX_BYTES = 1_048_576
AGENT_CONTEXT = '''\n## Agent-led development\n\nRead `conductor/index.md` and the active track before material work. One maintainer\nauthorizes outcomes; agents implement, validate and review within that authority.\nKeep mandatory human approvals at zero. Assign overlapping edits one owner.\nPreserve native checks, licences, privacy and publication decisions. Receive only\nthe reviewed commit after applicable checks, then reconcile the track.\nUse `python scripts/conductor_runtime.py check --track bootstrap` to verify the\ninstalled Conductor and context. The pinned official protocol is available through\n`python scripts/conductor_runtime.py prompt implement`.\n'''


def _reject_nonfinite_json(token: str) -> object:
    raise ValueError(f'non-finite JSON constant in publication profile: {token}')


def _resolve_publication_profile(root: Path, publication_profile: str) -> str:
    """Validate an opt-in publication profile ID against repo-owned profiles/continuous-publication.json."""
    if not isinstance(publication_profile, str) or not _PUB_PROFILE_ID_RE.fullmatch(publication_profile):
        raise ValueError(f'invalid publication profile identifier: {publication_profile!r}')
    if os.name != 'posix' or not hasattr(os, 'O_NOFOLLOW'):
        raise ValueError('POSIX O_NOFOLLOW is required to read publication profiles')
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, 'O_NONBLOCK', 0)
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        profiles_fd = os.open('profiles', dir_flags, dir_fd=root_fd)
        try:
            file_fd = os.open('continuous-publication.json', file_flags, dir_fd=profiles_fd)
            try:
                st = os.fstat(file_fd)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                    raise ValueError('publication profile must be a regular file with one link')
                if st.st_size > _PUB_PROFILE_MAX_BYTES:
                    raise ValueError('publication profile exceeds 1 MiB')
                chunks: list[bytes] = []
                total = 0
                while True:
                    chunk = os.read(file_fd, min(65_536, _PUB_PROFILE_MAX_BYTES + 1 - total))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    total += len(chunk)
                    if total > _PUB_PROFILE_MAX_BYTES:
                        raise ValueError('publication profile exceeds 1 MiB')
            finally:
                os.close(file_fd)
        finally:
            os.close(profiles_fd)
    finally:
        os.close(root_fd)
    raw = b''.join(chunks).decode('utf-8')
    doc = json.loads(raw, object_pairs_hook=_unique_json_object, parse_constant=_reject_nonfinite_json)
    if (not isinstance(doc, dict)
            or type(doc.get('schema_version')) is not int
            or doc['schema_version'] != 1
            or not isinstance(doc.get('profile_id'), str)
            or doc['profile_id'] != publication_profile):
        raise ValueError(f'unsupported or mismatched publication profile: {publication_profile!r}')
    return publication_profile


def _npm_relative_path(name: str) -> PurePosixPath:
    """Accept only canonical, checkout-relative manifest paths."""
    if not isinstance(name, str) or not name or '\\' in name or ':' in name:
        raise ValueError(f'invalid npm tooling path: {name!r}')
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or str(path) != name or any(part in ('.', '..') for part in path.parts):
        raise ValueError(f'invalid npm tooling path: {name!r}')
    if any(part in ('.git', '.venv', 'node_modules', '__pycache__') for part in path.parts):
        raise ValueError(f'npm tooling evidence contains runtime or Git state: {name}')
    return path


def _read_npm_file(root: Path, name: str) -> bytes:
    """Read one explicit regular file without traversing a linked directory."""
    relative = _npm_relative_path(name)
    path = root
    parts = ('tooling', 'npm-cli', *relative.parts)
    for index, part in enumerate(parts):
        path = path / part
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            raise ValueError(f'npm tooling contains a symlink: {path.relative_to(root)}')
        if index < len(parts) - 1:
            if not stat.S_ISDIR(metadata.st_mode):
                raise ValueError(f'npm tooling parent is not a directory: {path.relative_to(root)}')
        elif not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ValueError(f'npm tooling requires a regular file with one link: {name}')
    return path.read_bytes()


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate npm tooling manifest key: {key}')
        result[key] = value
    return result


def collect_npm_tooling(root: Path) -> dict[str, tuple[bytes, int]]:
    """Copy only the reviewed manifest's hash-verified npm distribution inputs."""
    manifest_bytes = _read_npm_file(root, 'backport-manifest.json')
    manifest = json.loads(manifest_bytes, object_pairs_hook=_unique_json_object)
    if (not isinstance(manifest, dict) or type(manifest.get('schema_version')) is not int
            or manifest['schema_version'] != 1):
        raise ValueError('npm tooling requires backport manifest schema_version 1')
    if manifest.get('qualification_status') != 'qualified':
        raise ValueError('npm tooling distribution must be qualified before starter generation')
    evidence = manifest.get('evidence_files')
    required = {'package.json', 'package-lock.json', 'audit_upstream_backport.py',
                'rebuild_distributions.py', 'README.md', 'upstream-release.json',
                'ci-init/package.json', 'ci-init/index.js',
                'build-tools/package.json', 'build-tools/package-lock.json'}
    if not isinstance(evidence, dict) or not required.issubset(evidence):
        raise ValueError('npm tooling manifest must hash its package files, advisory monitor, reconstruction recipe, README and release intent')
    hashes = dict(evidence)
    archives = set()
    for key in ('distribution', 'npm_distribution'):
        distribution = manifest.get(key)
        if not isinstance(distribution, dict):
            raise ValueError(f'npm tooling manifest requires {key}')
        if any(not isinstance(distribution.get(field), str) or not distribution[field]
               for field in ('name', 'version')):
            raise ValueError(f'npm tooling {key} requires package name and version')
        archive = distribution.get('archive')
        path = _npm_relative_path(archive)
        if len(path.parts) != 2 or path.parts[0] != 'vendor' or path.suffix != '.tgz':
            raise ValueError(f'npm tooling archive must be a vendor/*.tgz file: {archive}')
        if archive in archives:
            raise ValueError('npm tooling distributions must use separate archives')
        archives.add(archive)
        digest = distribution.get('sha256')
        if archive in hashes and hashes[archive] != digest:
            raise ValueError(f'conflicting npm tooling hashes: {archive}')
        hashes[archive] = digest
    files = {'tooling/npm-cli/backport-manifest.json': (manifest_bytes, 0o644)}
    for name, expected in sorted(hashes.items()):
        _npm_relative_path(name)
        if name == 'backport-manifest.json':
            raise ValueError('npm tooling manifest cannot hash itself')
        if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected):
            raise ValueError(f'invalid npm tooling SHA256: {name}')
        data = _read_npm_file(root, name)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f'npm tooling SHA256 mismatch: {name}')
        files[f'tooling/npm-cli/{name}'] = (data, 0o644)
    return files


def collect_files(
    root: Path,
    profile: str,
    *,
    publication_profile: str | None = None,
) -> dict[str, tuple[bytes, int]]:
    """Prepare all bytes before creating a destination; never follow source links."""
    resolved_pub = None if publication_profile is None else _resolve_publication_profile(root, publication_profile)
    lock = json.loads(checked_path(root, 'tooling/conductor-lock.json').read_text())
    if (not isinstance(lock, dict)
            or lock.get('repository') != 'https://github.com/gemini-cli-extensions/conductor'
            or lock.get('path') != '.repo-tools/conductor'
            or not isinstance(lock.get('commit'), str)
            or not re.fullmatch(r'[0-9a-f]{40}', lock['commit'])):
        raise ValueError('Conductor requires the official repository, fixed local path and immutable commit')
    catalogue = json.loads(checked_path(root, 'templates/catalog.json').read_text())
    entries = [item for item in catalogue['templates'] if item['id'] == profile]
    if len(entries) != 1:
        raise ValueError(f'unknown or ambiguous starter: {profile}')
    source = checked_path(root, entries[0]['path'])
    files = {}
    for path in sorted(source.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'starter contains a symlink: {path.relative_to(source)}')
        if path.is_file():
            relative = path.relative_to(source)
            if any(part in ('.git', '.venv', 'node_modules', '__pycache__', 'target') for part in relative.parts):
                raise ValueError(f'starter contains runtime or Git state: {relative}')
            files[str(relative)] = (path.read_bytes(), 0o755 if path.stat().st_mode & 0o111 else 0o644)
    original = files.get('AGENTS.md', (b'# Agent instructions\n', 0o644))[0]
    files['AGENTS.md'] = (original + AGENT_CONTEXT.encode(), 0o644)
    plan_text = '# Plan\n\n- [ ] Define the product and acceptance criteria.\n- [ ] Rename package identity, source imports, documentation and locks together.\n- [ ] Run the native verification command and qualify changed dependencies.\n- [ ] Implement the first useful behavior with appropriate tests.\n- [ ] Receive reviewed changes and record actual main-branch verification.\n'
    metadata: dict[str, object] = {'track_id': 'bootstrap', 'type': 'feature', 'status': 'new', 'profile': profile}
    if resolved_pub is not None:
        plan_text += f'- [ ] Qualify optional publication profile (`{resolved_pub}`) with immutable review receipts before any release authorization.\n'
        metadata['publication_profile'] = {'profile': resolved_pub, 'enabled': True}
    context = {
        'index.md': '# Project context\n\n- [Product](product.md)\n- [Guidelines](product-guidelines.md)\n- [Technology](tech-stack.md)\n- [Workflow](workflow.md)\n- [Tracks](tracks.md)\n',
        'product.md': f'# Product\n\nThis is a {profile} starter. Record the actual user need and product boundary\nbefore adding application behavior. A passing starter is not a finished product.\n',
        'product-guidelines.md': '# Guidelines\n\nPrefer clear interfaces, existing tools, useful behavioral evidence and concise\ndurable context. Preserve licences and separate private inputs from public code.\n',
        'tech-stack.md': f'# Technology\n\nProfile: {profile}. The native manifests and lockfiles own dependency versions.\nUse BOOTSTRAP.md and the native verification command. Conductor is pinned in\ntooling/conductor-lock.json; update it with review and receiving checks.\n',
        'workflow.md': '# Workflow\n\nRead AGENTS.md and the active plan, define observable acceptance, implement in an\nisolated branch, run native checks, obtain independent agent review for material\nchanges, receive the checked commit and reconcile the plan. Existing owner\nauthorization persists; no second human reviewer is required.\n',
        'tracks.md': '# Tracks\n\n- [ ] [Initialize this project](tracks/bootstrap/index.md)\n',
        'tracks/bootstrap/index.md': '# Project initialization\n\n- [Specification](spec.md)\n- [Plan](plan.md)\n- [Metadata](metadata.json)\n',
        'tracks/bootstrap/spec.md': '# Specification\n\nDefine the real project, preserve the starter contracts and establish native\nvalidation before implementing domain behavior.\n',
        'tracks/bootstrap/plan.md': plan_text,
        'tracks/bootstrap/metadata.json': json.dumps(metadata, indent=2) + '\n',
    }
    additions = {f'conductor/{name}': (text.encode(), 0o644) for name, text in context.items()}
    for name in ('scripts/conductor_runtime.py', 'tooling/conductor-lock.json'):
        additions[name] = (checked_path(root, name).read_bytes(), 0o644)
    for name in ('package.json', 'package-lock.json'):
        path = checked_path(root, f'tooling/conductor-cli/{name}')
        if path.is_file():
            additions[f'tooling/conductor-cli/{name}'] = (path.read_bytes(), 0o644)
    if profile in ('node', 'docs'):
        additions.update(collect_npm_tooling(root))
        additions['.gitattributes'] = (checked_path(root, '.gitattributes').read_bytes(), 0o644)
    if checked_path(root, 'LICENSE').is_file():
        additions['tooling/standards-LICENSE'] = (checked_path(root, 'LICENSE').read_bytes(), 0o644)
    additions['tooling/NOTICE.md'] = (b'# Tooling provenance\n\nThe Conductor runtime helper comes from edithatogo/repository-standards under\nApache-2.0 (standards-LICENSE). The starter retains its original root licence.\nThe official Conductor submodule retains its own Apache-2.0 licence and history.\n', 0o644)
    overlap = files.keys() & additions.keys()
    if overlap:
        raise ValueError(f'starter already owns generated context: {sorted(overlap)}')
    files.update(additions)
    return files


def create_project(
    root: Path,
    profile: str,
    destination: Path,
    *,
    initialize_conductor: bool = False,
    publication_profile: str | None = None,
) -> dict:
    """Materialize a new starter; optional Git initialization installs Conductor."""
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f'destination already exists: {destination}')
    if destination.resolve().is_relative_to(root.resolve()):
        raise ValueError('create the project outside the standards checkout')
    files = collect_files(root, profile, publication_profile=publication_profile)
    destination.mkdir(parents=True, exist_ok=False)
    for name, (data, mode) in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
    if initialize_conductor:
        lock = json.loads((destination / 'tooling/conductor-lock.json').read_text())
        subprocess.run(['git', 'init', '--quiet', '--initial-branch=main', str(destination)], check=True, timeout=30)
        subprocess.run(['git', '-C', str(destination), 'submodule', 'add', '--quiet', lock['repository'] + '.git', lock['path']], check=True, timeout=180)
        subprocess.run(['git', '-C', str(destination / lock['path']), 'checkout', '--quiet', '--detach', lock['commit']], check=True, timeout=30)
        subprocess.run(['git', '-C', str(destination), 'add', '--', '.gitmodules', lock['path']], check=True, timeout=30)
    receipt = {'profile': profile, 'files': len(files), 'conductor': 'installed_pinned' if initialize_conductor else 'requires_initialization',
               'sha256': {name: hashlib.sha256(data).hexdigest() for name, (data, _) in sorted(files.items())}}
    if publication_profile is not None:
        receipt['publication_profile'] = publication_profile
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    parser.add_argument('destination', type=Path)
    parser.add_argument('--init-conductor', action='store_true', help='initialize a standalone Git repository and clone the pinned official extension')
    parser.add_argument('--publication-profile', default=None, help='opt-in publication profile ID validated against profiles/continuous-publication.json')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.dry_run:
            payload: dict[str, object] = {
                'profile': args.profile,
                'planned_files': sorted(collect_files(ROOT, args.profile, publication_profile=args.publication_profile)),
                'writes_performed': False,
            }
            if args.publication_profile is not None:
                payload['publication_profile'] = args.publication_profile
            print(json.dumps(payload, indent=2))
        else:
            print(json.dumps(create_project(
                ROOT,
                args.profile,
                args.destination,
                initialize_conductor=args.init_conductor,
                publication_profile=args.publication_profile,
            ), indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Starter creation failed: {error}\nExisting files were not overwritten; inspect any newly created destination before retrying.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
