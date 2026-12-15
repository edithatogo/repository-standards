#!/usr/bin/env python3
"""Verify pinned Conductor commands and inspect durable project context."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import tomllib
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = ('setup', 'newTrack', 'implement', 'status', 'review', 'revert')
CONTEXT = ('index.md', 'product.md', 'product-guidelines.md', 'tech-stack.md', 'workflow.md', 'tracks.md')
UPSTREAM = 'https://github.com/gemini-cli-extensions/conductor'
RELEASE_API = 'https://api.github.com/repos/gemini-cli-extensions/conductor/releases/tags/'


def checked_path(root: Path, relative: str) -> Path:
    """Resolve a repository-owned path, refusing traversal and escaping symlinks."""
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f'path escapes the repository: {relative}')
    return resolved


def git(path: Path, *args: str) -> str:
    """Run a bounded Git operation without a shell; only prepare-update mutates."""
    return subprocess.check_output(
        ['git', '-C', str(path), *args], text=True,
        stderr=subprocess.PIPE, timeout=60,
    ).strip()


def published_release(release: str) -> dict:
    """Read bounded metadata from the fixed official GitHub release endpoint."""
    request = Request(RELEASE_API + release, headers={'Accept': 'application/vnd.github+json',
                                                   'User-Agent': 'repository-standards-conductor'})
    with urlopen(request, timeout=30) as response:
        content = response.read(1024 * 1024 + 1)
    if len(content) > 1024 * 1024:
        raise ValueError('release metadata exceeds 1 MiB')
    return json.loads(content)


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


def installation_errors(root: Path, lock: dict) -> list[str]:
    """Bind the official release, index and clean installation."""
    if (not isinstance(lock, dict) or lock.get('repository') != UPSTREAM
            or lock.get('path') != '.repo-tools/conductor'):
        raise ValueError('Conductor requires the official repository and fixed local path')
    commit = lock['commit']
    if not isinstance(commit, str) or not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Conductor lock requires an immutable commit')
    module = checked_path(root, lock['path'])
    if git(module, 'remote', 'get-url', 'origin') not in (UPSTREAM, UPSTREAM + '.git'):
        raise ValueError('installed Conductor origin must be the official repository')
    descriptor = json.loads(checked_path(root, str(module.relative_to(root) / 'gemini-extension.json')).read_text())
    errors = []
    if not isinstance(descriptor, dict):
        raise ValueError('Conductor descriptor must be a JSON object')
    if descriptor.get('name') != 'conductor' or descriptor.get('version') != lock['version']:
        errors.append('installed Conductor name/version differs from the lock')
    if lock.get('release') != f"conductor-v{lock['version']}":
        errors.append('Conductor release differs from the locked version; prepare the complete update')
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
    return errors


def prepare_update(root: Path, release: str) -> dict:
    """Prepare one stable release locally; never commit, push or approve."""
    root = root.resolve()
    match = re.fullmatch(r'conductor-v(\d+\.\d+\.\d+)', release)
    if not match:
        raise ValueError('release must be a stable conductor-vMAJOR.MINOR.PATCH tag')
    version = match.group(1)
    lock_path = checked_path(root, 'tooling/conductor-lock.json')
    original = lock_path.read_bytes()
    lock = json.loads(original)
    # Renovate changes the requested release; the old version/commit must still
    # describe the actual installation before a candidate is prepared.
    baseline = dict(lock, release=f"conductor-v{lock['version']}")
    errors = installation_errors(root, baseline)
    if errors:
        raise ValueError('; '.join(errors))
    if lock['release'] not in (baseline['release'], release):
        raise ValueError('lock contains a different pending release')
    if tuple(map(int, version.split('.'))) < tuple(map(int, lock['version'].split('.'))):
        raise ValueError('automatic preparation does not downgrade Conductor')
    metadata = published_release(release)
    if (not isinstance(metadata, dict) or metadata.get('tag_name') != release
            or metadata.get('draft') is not False or metadata.get('prerelease') is not False):
        raise ValueError('candidate is not the requested published stable release')
    module = checked_path(root, lock['path'])
    git(module, 'fetch', '--no-tags', 'origin', f'refs/tags/{release}:refs/tags/{release}')
    commit = git(module, 'rev-parse', '--verify', f'refs/tags/{release}^{{commit}}')
    descriptor = json.loads(git(module, 'show', f'{commit}:gemini-extension.json'))
    if not isinstance(descriptor, dict) or descriptor.get('name') != 'conductor' or descriptor.get('version') != version:
        raise ValueError('candidate extension name/version differs from the published release')
    for command in COMMANDS:
        prompt = tomllib.loads(git(module, 'show', f'{commit}:commands/conductor/{command}.toml')).get('prompt')
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f'candidate Conductor command has no prompt: {command}')
    result = {'release': release, 'previous_commit': lock['commit'], 'commit': commit,
              'changed': commit != lock['commit'] or lock['version'] != version,
              'review_required': True, 'remote_writes': False}
    if not result['changed']:
        return result
    candidate = dict(lock, release=release, version=version, commit=commit,
                     observed_on=datetime.now(timezone.utc).date().isoformat(),
                     release_source=RELEASE_API + release)
    try:
        git(module, 'checkout', '--detach', commit)
        git(root, 'update-index', '--cacheinfo', f"160000,{commit},{lock['path']}")
        lock_path.write_text(json.dumps(candidate, indent=2) + '\n')
    except (OSError, subprocess.SubprocessError):
        # Only these two owned paths have changed; restore their prior state.
        git(module, 'checkout', '--detach', lock['commit'])
        git(root, 'update-index', '--cacheinfo', f"160000,{lock['commit']},{lock['path']}")
        lock_path.write_bytes(original)
        raise
    return result


def audit(root: Path = ROOT, track: str | None = None) -> list[str]:
    """Check the actual install and requested track without changing its status."""
    root = root.resolve()
    errors: list[str] = []
    try:
        lock = json.loads(checked_path(root, 'tooling/conductor-lock.json').read_text())
        errors.extend(installation_errors(root, lock))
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
    parser.add_argument('action', choices=('check', 'status', 'prompt', 'prepare-update'))
    parser.add_argument('command', nargs='?', choices=COMMANDS)
    parser.add_argument('--track')
    parser.add_argument('--release', help='published stable tag; defaults to the lock proposal')
    args = parser.parse_args()
    if args.action == 'prepare-update':
        try:
            release = args.release or json.loads(checked_path(ROOT, 'tooling/conductor-lock.json').read_text())['release']
            print(json.dumps(prepare_update(ROOT, release), indent=2))
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            parser.exit(1, f'Conductor update refused: {error}\n')
        return 0
    if args.release:
        parser.error('--release is only valid for prepare-update')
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
