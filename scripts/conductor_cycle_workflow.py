#!/usr/bin/env python3
"""Bind the reusable workflow to a trusted caller and durable consumer checkout.

This wrapper provisions no runner, provider, credentials, checkout or remote
writer. The operator supplies the isolated checkout and private state root.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def _directory(value: str) -> Path:
    if not value or any(c in value for c in '\r\n\0'):
        raise ValueError('missing_persistent_directory')
    path = Path(value)
    if not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir():
        raise ValueError('unsafe_persistent_directory')
    return path


def _json(path: Path) -> dict:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_048_576:
        raise ValueError('invalid_workflow_input')
    result = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(result, dict):
        raise ValueError('invalid_workflow_input')
    return result


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(['git', '-C', str(root), *args], text=True,
                                   stderr=subprocess.DEVNULL, timeout=15).strip()


def prepare(env: dict[str, str], tooling_root: Path = ROOT) -> tuple[list[str], Path]:
    """Return a fixed argv and stable private state namespace; no agent execution."""
    if (env.get('GITHUB_ACTIONS') != 'true' or
            env.get('CONDUCTOR_CYCLE_ENABLED') != 'true' or
            env.get('GITHUB_EVENT_NAME') not in {'workflow_dispatch', 'schedule'}):
        raise ValueError('caller_not_enabled')
    event = _json(Path(env.get('GITHUB_EVENT_PATH', '')))
    repository = event.get('repository')
    expected = env.get('CONDUCTOR_EXPECTED_REPOSITORY', '')
    if (not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', expected) or
            not isinstance(repository, dict) or repository.get('full_name') != expected or
            repository.get('fork') is not False or
            not isinstance(repository.get('default_branch'), str) or
            env.get('GITHUB_REF') != 'refs/heads/' + repository['default_branch']):
        raise ValueError('untrusted_caller')
    mode = env.get('CONDUCTOR_CYCLE_MODE')
    if mode not in {'plan', 'run', 'status'}:
        raise ValueError('invalid_cycle_mode')
    tooling_root = _directory(str(tooling_root))
    tooling_ref = env.get('CONDUCTOR_EXPECTED_STANDARDS_REF', '')
    if (not re.fullmatch(r'[0-9a-f]{40}', tooling_ref) or
            _git(tooling_root, 'rev-parse', 'HEAD') != tooling_ref or
            _git(tooling_root, 'status', '--porcelain', '--untracked-files=all')):
        raise ValueError('unqualified_tooling_source')
    root = _directory(env.get('CONDUCTOR_CHECKOUT_ROOT', ''))
    state_root = _directory(env.get('CONDUCTOR_STATE_ROOT', ''))
    if (root == tooling_root or root.is_relative_to(tooling_root) or
            tooling_root.is_relative_to(root) or state_root.is_relative_to(root) or
            root.is_relative_to(state_root) or state_root.is_relative_to(tooling_root) or
            tooling_root.is_relative_to(state_root)):
        raise ValueError('source_and_state_must_be_separate')
    if os.name != 'posix' or state_root.stat().st_uid != os.geteuid() or state_root.stat().st_mode & 0o077:
        raise ValueError('state_root_must_be_private')
    relative = env.get('CONDUCTOR_CONFIG_PATH', '')
    if (not relative or relative.startswith('/') or any(c in relative for c in '\\:*?[]\r\n\0') or
            any(part in {'', '.', '..', '.git'} for part in relative.split('/'))):
        raise ValueError('invalid_configuration_path')
    config_path = root
    for part in relative.split('/'):
        config_path /= part
        if config_path.is_symlink():
            raise ValueError('linked_configuration_path')
    config = _json(config_path)
    if config.get('repository') != expected:
        raise ValueError('consumer_repository_mismatch')
    package = config.get('package_id')
    budget = config.get('limits', {}).get('max_seconds') if isinstance(config.get('limits'), dict) else None
    if (not isinstance(package, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', package)
            or type(budget) is not int or not 1 <= budget <= 3000):
        raise ValueError('invalid_workflow_package_or_budget')
    # Config renames and repeated jobs keep the same package budget and records.
    key = hashlib.sha256((expected + '\0' + package).encode()).hexdigest()
    directory = state_root / key
    if directory.is_symlink():
        raise ValueError('linked_state_directory')
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.stat().st_uid != os.geteuid() or directory.stat().st_mode & 0o077:
        raise ValueError('state_directory_must_be_private')
    command = [sys.executable, str(tooling_root / 'scripts/conductor_cycle.py'), mode,
               '--root', str(root), '--config', relative, '--state-dir', str(directory)]
    if mode == 'run':
        command.append('--execute')
    return command, directory


def main() -> int:
    try:
        if sys.version_info[:3] != (3, 15, 2):
            raise ValueError('qualified_python_required')
        command, _ = prepare(dict(os.environ))
        # Replace the wrapper so workflow cancellation reaches the controller
        # directly; its runtime then cleans each owned child process group.
        os.execv(command[0], command)
    except (OSError, ValueError, subprocess.SubprocessError):
        print(json.dumps({'status': 'blocked', 'reason': 'workflow_preflight_failed'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
