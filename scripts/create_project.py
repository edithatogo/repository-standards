#!/usr/bin/env python3
"""Create an agentic starter in a new directory without overwriting work."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from conductor_runtime import checked_path

ROOT = Path(__file__).resolve().parents[1]
AGENT_CONTEXT = '''\n## Agent-led development\n\nRead `conductor/index.md` and the active track before material work. One maintainer\nauthorizes outcomes; agents implement, validate and review within that authority.\nKeep mandatory human approvals at zero. Assign overlapping edits one owner.\nPreserve native checks, licences, privacy and publication decisions. Receive only\nthe reviewed commit after applicable checks, then reconcile the track.\nUse `python scripts/conductor_runtime.py check --track bootstrap` to verify the\ninstalled Conductor and context. The pinned official protocol is available through\n`python scripts/conductor_runtime.py prompt implement`.\n'''


def collect_files(root: Path, profile: str) -> dict[str, tuple[bytes, int]]:
    """Prepare all bytes before creating a destination; never follow source links."""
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
    context = {
        'index.md': '# Project context\n\n- [Product](product.md)\n- [Guidelines](product-guidelines.md)\n- [Technology](tech-stack.md)\n- [Workflow](workflow.md)\n- [Tracks](tracks.md)\n',
        'product.md': f'# Product\n\nThis is a {profile} starter. Record the actual user need and product boundary\nbefore adding application behavior. A passing starter is not a finished product.\n',
        'product-guidelines.md': '# Guidelines\n\nPrefer clear interfaces, existing tools, useful behavioral evidence and concise\ndurable context. Preserve licences and separate private inputs from public code.\n',
        'tech-stack.md': f'# Technology\n\nProfile: {profile}. The native manifests and lockfiles own dependency versions.\nUse BOOTSTRAP.md and the native verification command. Conductor is pinned in\ntooling/conductor-lock.json; update it with review and receiving checks.\n',
        'workflow.md': '# Workflow\n\nRead AGENTS.md and the active plan, define observable acceptance, implement in an\nisolated branch, run native checks, obtain independent agent review for material\nchanges, receive the checked commit and reconcile the plan. Existing owner\nauthorization persists; no second human reviewer is required.\n',
        'tracks.md': '# Tracks\n\n- [ ] [Initialize this project](tracks/bootstrap/index.md)\n',
        'tracks/bootstrap/index.md': '# Project initialization\n\n- [Specification](spec.md)\n- [Plan](plan.md)\n- [Metadata](metadata.json)\n',
        'tracks/bootstrap/spec.md': '# Specification\n\nDefine the real project, preserve the starter contracts and establish native\nvalidation before implementing domain behavior.\n',
        'tracks/bootstrap/plan.md': '# Plan\n\n- [ ] Define the product and acceptance criteria.\n- [ ] Rename package identity, source imports, documentation and locks together.\n- [ ] Run the native verification command and qualify changed dependencies.\n- [ ] Implement the first useful behavior with appropriate tests.\n- [ ] Receive reviewed changes and record actual main-branch verification.\n',
        'tracks/bootstrap/metadata.json': json.dumps({'track_id': 'bootstrap', 'type': 'feature', 'status': 'new', 'profile': profile}, indent=2) + '\n',
    }
    additions = {f'conductor/{name}': (text.encode(), 0o644) for name, text in context.items()}
    for name in ('scripts/conductor_runtime.py', 'tooling/conductor-lock.json'):
        additions[name] = (checked_path(root, name).read_bytes(), 0o644)
    for name in ('package.json', 'package-lock.json'):
        path = checked_path(root, f'tooling/conductor-cli/{name}')
        if path.is_file():
            additions[f'tooling/conductor-cli/{name}'] = (path.read_bytes(), 0o644)
        if profile in ('node', 'docs'):
            path = checked_path(root, f'tooling/npm-cli/{name}')
            additions[f'tooling/npm-cli/{name}'] = (path.read_bytes(), 0o644)
    if checked_path(root, 'LICENSE').is_file():
        additions['tooling/standards-LICENSE'] = (checked_path(root, 'LICENSE').read_bytes(), 0o644)
    additions['tooling/NOTICE.md'] = (b'# Tooling provenance\n\nThe Conductor runtime helper comes from edithatogo/repository-standards under\nApache-2.0 (standards-LICENSE). The starter retains its original root licence.\nThe official Conductor submodule retains its own Apache-2.0 licence and history.\n', 0o644)
    overlap = files.keys() & additions.keys()
    if overlap:
        raise ValueError(f'starter already owns generated context: {sorted(overlap)}')
    files.update(additions)
    return files


def create_project(root: Path, profile: str, destination: Path, *, initialize_conductor: bool = False) -> dict:
    """Materialize a new starter; optional Git initialization installs Conductor."""
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f'destination already exists: {destination}')
    if destination.resolve().is_relative_to(root.resolve()):
        raise ValueError('create the project outside the standards checkout')
    files = collect_files(root, profile)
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
    return {'profile': profile, 'files': len(files), 'conductor': 'installed_pinned' if initialize_conductor else 'requires_initialization',
            'sha256': {name: hashlib.sha256(data).hexdigest() for name, (data, _) in sorted(files.items())}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    parser.add_argument('destination', type=Path)
    parser.add_argument('--init-conductor', action='store_true', help='initialize a standalone Git repository and clone the pinned official extension')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    try:
        if args.dry_run:
            print(json.dumps({'profile': args.profile, 'planned_files': sorted(collect_files(ROOT, args.profile)), 'writes_performed': False}, indent=2))
        else:
            print(json.dumps(create_project(ROOT, args.profile, args.destination, initialize_conductor=args.init_conductor), indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'Starter creation failed: {error}\nExisting files were not overwritten; inspect any newly created destination before retrying.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
