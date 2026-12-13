#!/usr/bin/env python3
"""Verify pinned Conductor commands and inspect durable project context."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = ('setup', 'newTrack', 'implement', 'status', 'review', 'revert')
CONTEXT = ('index.md', 'product.md', 'product-guidelines.md', 'tech-stack.md', 'workflow.md', 'tracks.md')


def checked_path(root: Path, relative: str) -> Path:
    """Resolve a repository-owned path, refusing traversal and escaping symlinks."""
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f'path escapes the repository: {relative}')
    return resolved


def git(path: Path, *args: str) -> str:
    """Read bounded Git metadata; never mutate refs or invoke a shell."""
    return subprocess.check_output(
        ['git', '-C', str(path), *args], text=True,
        stderr=subprocess.PIPE, timeout=10,
    ).strip()


def link_errors(root: Path, index: Path) -> list[str]:
    errors = []
    try:
        index = checked_path(root, str(index.relative_to(root)))
    except ValueError as error:
        return [str(error)]
    if not index.is_file():
        return [f'missing context index: {index.relative_to(root)}']
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', index.read_text()):
        if target.startswith(('#', 'https://', 'http://', 'mailto:')):
            continue
        relative = target.split('#', 1)[0]
        try:
            path = checked_path(root, str(index.parent.relative_to(root) / relative))
            if not path.exists():
                errors.append(f'broken link in {index.relative_to(root)}: {target}')
        except ValueError as error:
            errors.append(str(error))
    return errors


def audit(root: Path = ROOT, track: str | None = None) -> list[str]:
    """Check the actual install and requested track without changing its status."""
    root = root.resolve()
    errors: list[str] = []
    try:
        lock = json.loads(checked_path(root, 'tooling/conductor-lock.json').read_text())
        if not isinstance(lock, dict):
            raise ValueError('Conductor lock must be a JSON object')
        commit = lock['commit']
        if not re.fullmatch(r'[0-9a-f]{40}', commit):
            raise ValueError('Conductor lock requires an immutable commit')
        module = checked_path(root, lock['path'])
        descriptor = json.loads(checked_path(root, str(module.relative_to(root) / 'gemini-extension.json')).read_text())
        if not isinstance(descriptor, dict):
            raise ValueError('Conductor descriptor must be a JSON object')
        if descriptor.get('name') != 'conductor' or descriptor.get('version') != lock['version']:
            errors.append('installed Conductor name/version differs from the lock')
        if git(module, 'rev-parse', 'HEAD') != commit:
            errors.append('installed Conductor commit differs from the lock')
        expected = f"160000 {commit} 0\t{lock['path']}"
        if git(root, 'ls-files', '--stage', '--', lock['path']) != expected:
            errors.append('Git submodule entry differs from the locked Conductor commit')
        if git(module, 'status', '--porcelain', '--untracked-files=all'):
            errors.append('installed Conductor checkout is modified')
        for command in COMMANDS:
            path = checked_path(root, str(module.relative_to(root) / 'commands/conductor' / f'{command}.toml'))
            prompt = tomllib.loads(path.read_text()).get('prompt')
            if not isinstance(prompt, str) or not prompt.strip():
                errors.append(f'Conductor command has no prompt: {command}')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        errors.append(f'Conductor installation unavailable: {error}; run git submodule update --init .repo-tools/conductor')

    for name in CONTEXT:
        try:
            path = checked_path(root, f'conductor/{name}')
            if not path.is_file() or not path.read_text().strip():
                errors.append(f'missing or empty context: conductor/{name}')
        except (OSError, ValueError) as error:
            errors.append(str(error))
    errors.extend(link_errors(root, root / 'conductor/index.md'))
    if track is not None:
        try:
            if not re.fullmatch(r'[A-Za-z0-9_-]+', track):
                raise ValueError('track must be a single directory identifier')
            folder = checked_path(root, f'conductor/tracks/{track}')
            for name in ('index.md', 'spec.md', 'plan.md', 'metadata.json'):
                if not checked_path(root, f'conductor/tracks/{track}/{name}').is_file():
                    errors.append(f'missing track file: {track}/{name}')
            metadata = json.loads(checked_path(root, f'conductor/tracks/{track}/metadata.json').read_text())
            if not isinstance(metadata, dict):
                raise ValueError('track metadata must be a JSON object')
            if metadata.get('track_id') != track:
                errors.append('track metadata identifier differs from its directory')
            if metadata.get('status') not in ('new', 'in_progress', 'blocked', 'completed'):
                errors.append('track has an unsupported status')
            plan = checked_path(root, f'conductor/tracks/{track}/plan.md').read_text()
            if metadata.get('status') == 'completed' and re.search(r'^\s*- \[[ ~!]\]', plan, re.MULTILINE):
                errors.append('completed track still contains unfinished tasks')
            if f'tracks/{track}/' not in checked_path(root, 'conductor/tracks.md').read_text():
                errors.append('track is absent from the tracks registry')
            errors.extend(link_errors(root, folder / 'index.md'))
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f'invalid track: {error}')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'status', 'prompt'))
    parser.add_argument('command', nargs='?', choices=COMMANDS)
    parser.add_argument('--track')
    args = parser.parse_args()
    errors = audit(ROOT, args.track)
    if errors:
        for error in errors:
            print(f'ERROR: {error}')
        return 1
    if args.action == 'prompt':
        if args.command is None:
            parser.error('prompt requires a command name')
        lock = json.loads(checked_path(ROOT, 'tooling/conductor-lock.json').read_text())
        path = checked_path(ROOT, f"{lock['path']}/commands/conductor/{args.command}.toml")
        print(tomllib.loads(path.read_text())['prompt'])
    elif args.action == 'status':
        print(checked_path(ROOT, 'conductor/tracks.md').read_text())
        if args.track:
            print(checked_path(ROOT, f'conductor/tracks/{args.track}/plan.md').read_text())
    else:
        print('Conductor installation and context checks passed; deployment status is recorded in each track.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
