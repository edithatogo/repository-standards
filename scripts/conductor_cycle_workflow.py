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

from prepare_ci_python import VERSION as QUALIFIED_PYTHON


ROOT = Path(__file__).resolve().parents[1]


class PreflightError(ValueError):
    """A fixed public reason, never an exception message from private input."""


def _directory(value: str) -> Path:
    if not value or any(c in value for c in '\r\n\0'):
        raise PreflightError('missing_persistent_directory')
    path = Path(value)
    try:
        if not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir():
            raise PreflightError('unsafe_persistent_directory')
    except OSError as error:
        raise PreflightError('persistent_directory_unavailable') from error
    return path


def _json(path: Path) -> dict:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_048_576:
            raise ValueError
        result = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(result, dict):
            raise ValueError
        return result
    except (OSError, ValueError) as error:
        raise PreflightError('invalid_workflow_input') from error


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(['git', '-C', str(root), *args], text=True,
                                   stderr=subprocess.DEVNULL, timeout=15).strip()


def check_request(env: dict[str, str]) -> tuple[str, str, str]:
    """Validate caller and public selectors without admitting a private job."""
    if (env.get('GITHUB_ACTIONS') != 'true' or
            env.get('GITHUB_EVENT_NAME') not in {'workflow_dispatch', 'schedule'}):
        raise PreflightError('untrusted_event')
    event = _json(Path(env.get('GITHUB_EVENT_PATH', '')))
    repository = event.get('repository')
    expected = env.get('CONDUCTOR_EXPECTED_REPOSITORY', '')
    if (not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', expected) or
            not isinstance(repository, dict) or repository.get('full_name') != expected or
            repository.get('fork') is not False or repository.get('private') is not False or
            repository.get('visibility') != 'public' or
            not isinstance(repository.get('default_branch'), str) or
            env.get('GITHUB_REF') != 'refs/heads/' + repository['default_branch']):
        raise PreflightError('untrusted_caller')
    mode = env.get('CONDUCTOR_CYCLE_MODE')
    if mode not in {'plan', 'run', 'status'}:
        raise PreflightError('invalid_cycle_mode')
    if not re.fullmatch(r'[0-9a-f]{40}', env.get('CONDUCTOR_EXPECTED_STANDARDS_REF', '')):
        raise PreflightError('unqualified_tooling_source')
    relative = env.get('CONDUCTOR_CONFIG_PATH', '')
    if (not relative or relative.startswith('/') or any(c in relative for c in '\\:*?[]\r\n\0') or
            any(part in {'', '.', '..', '.git'} for part in relative.split('/'))):
        raise PreflightError('invalid_configuration_path')
    return expected, mode, relative


def _declared(env: dict[str, str], kind: str) -> bool:
    value = env.get('CONDUCTOR_' + kind.upper() + '_DECLARED', '')
    if value not in {'', 'true', 'false'}:
        raise PreflightError('invalid_' + kind + '_declaration')
    return value == 'true'


def check_settings(env: dict[str, str], *, presence_only: bool = False) -> tuple[str, str, str]:
    """Require execution enrollment and declared or actual private paths."""
    expected, mode, relative = check_request(env)
    if env.get('CONDUCTOR_CYCLE_ENABLED') != 'true':
        raise PreflightError('cycle_not_enabled')
    roots = []
    for variable, kind in [('CONDUCTOR_CHECKOUT_ROOT', 'checkout'),
                           ('CONDUCTOR_STATE_ROOT', 'state')]:
        if presence_only:
            if not _declared(env, kind):
                raise PreflightError('missing_' + kind + '_declaration')
            continue
        value = env.get(variable, '')
        if not value:
            raise PreflightError('missing_' + kind + '_root')
        if (not value.startswith('/') or any(c in value for c in '\r\n\0') or
                any(part in {'', '.', '..'} for part in value.split('/')[1:])):
            raise PreflightError('invalid_' + kind + '_root')
        roots.append(Path(value))
    if roots and (roots[0].is_relative_to(roots[1]) or roots[1].is_relative_to(roots[0])):
        raise PreflightError('source_and_state_must_be_separate')
    return expected, mode, relative


def prepare(env: dict[str, str], tooling_root: Path = ROOT) -> tuple[list[str], Path]:
    """Return a fixed argv and stable private state namespace; no agent execution."""
    expected, mode, relative = check_settings(env)
    tooling_root = _directory(str(tooling_root))
    tooling_ref = env.get('CONDUCTOR_EXPECTED_STANDARDS_REF', '')
    if (_git(tooling_root, 'rev-parse', 'HEAD') != tooling_ref or
            _git(tooling_root, 'status', '--porcelain', '--untracked-files=all')):
        raise PreflightError('unqualified_tooling_source')
    root = _directory(env.get('CONDUCTOR_CHECKOUT_ROOT', ''))
    state_root = _directory(env.get('CONDUCTOR_STATE_ROOT', ''))
    if (root == tooling_root or root.is_relative_to(tooling_root) or
            tooling_root.is_relative_to(root) or state_root.is_relative_to(root) or
            root.is_relative_to(state_root) or state_root.is_relative_to(tooling_root) or
            tooling_root.is_relative_to(state_root)):
        raise PreflightError('source_and_state_must_be_separate')
    if os.name != 'posix' or state_root.stat().st_uid != os.geteuid() or state_root.stat().st_mode & 0o077:
        raise PreflightError('state_root_must_be_private')
    config_path = root
    for part in relative.split('/'):
        config_path /= part
        if config_path.is_symlink():
            raise PreflightError('linked_configuration_path')
    config = _json(config_path)
    if config.get('repository') != expected:
        raise PreflightError('consumer_repository_mismatch')
    package = config.get('package_id')
    budget = config.get('limits', {}).get('max_seconds') if isinstance(config.get('limits'), dict) else None
    if (not isinstance(package, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', package)
            or type(budget) is not int or not 1 <= budget <= 3000):
        raise PreflightError('invalid_workflow_package_or_budget')
    # Config renames and repeated jobs keep the same package budget and records.
    key = hashlib.sha256((expected + '\0' + package).encode()).hexdigest()
    directory = state_root / key
    if directory.is_symlink():
        raise PreflightError('linked_state_directory')
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.stat().st_uid != os.geteuid() or directory.stat().st_mode & 0o077:
        raise PreflightError('state_directory_must_be_private')
    command = [sys.executable, str(tooling_root / 'scripts/conductor_cycle.py'), mode,
               '--root', str(root), '--config', relative, '--state-dir', str(directory)]
    if mode == 'run':
        command.append('--execute')
    return command, directory


def _write_records(env: dict[str, str], records: dict[str, str]) -> None:
    for variable, record in records.items():
        if env.get(variable):
            try:
                with Path(env[variable]).open('a', encoding='utf-8') as output:
                    output.write(record)
            except OSError:
                # Never expose the output path through an exception.
                print('::warning::Conductor preflight summary could not be written.')


def report_commissioning(env: dict[str, str]) -> None:
    """Describe every declaration gap; private operational facts stay unknown."""
    declarations = {
        'cycle_enabled': env.get('CONDUCTOR_CYCLE_ENABLED') == 'true',
        'checkout_declared': _declared(env, 'checkout'),
        'state_declared': _declared(env, 'state'),
    }
    reasons = ('cycle_not_enabled', 'missing_checkout_declaration', 'missing_state_declaration')
    blockers = [reason for reason, declared in zip(reasons, declarations.values()) if not declared]
    requirements = [
        'consumer_runner_available', 'consumer_qualified_python', 'persistent_candidate_checkout',
        'private_durable_state', 'consumer_configuration_and_work_package',
        'qualified_model_runtime', 'receiving_acceptance',
    ]
    ready = not blockers
    result = {
        'stage': 'commissioning', 'status': 'commissioning_report_completed',
        'reason': 'execution_prerequisites_unverified', 'settings_ready': ready,
        'declarations': declarations, 'blockers': blockers,
        'unverified_requirements': requirements, 'execution_readiness': 'unverified',
        'controller_plan_executed': False, 'model_executed': False,
        'consumer_runner_verified': False, 'receiving_verified': False,
    }
    print(json.dumps(result, sort_keys=True))
    summary = (
        '### Conductor commissioning report completed\n\n'
        '**No controller plan or model was executed by this hosted job.**\n\n'
        '- Execution readiness: `unverified`\n'
        '- Controller plan executed: `false`\n'
        '- Model executed: `false`\n'
        '- Consumer runner qualified: `false`\n'
        '- Receiving verified: `false`\n'
        f'- Private job admitted by declarations: `{str(ready).lower()}`\n\n'
        '| Public declaration | Present and enabled |\n| --- | --- |\n' +
        ''.join(f'| `{key}` | `{str(value).lower()}` |\n' for key, value in declarations.items()) +
        '\n#### Declaration blockers\n\n' +
        (''.join(f'- `{reason}`\n' for reason in blockers) if blockers else '- None.\n') +
        '\n#### Unverified private and receiving requirements\n\n' +
        ''.join(f'- `{requirement}`: unknown\n' for requirement in requirements) +
        '\nCommission the existing consumer checkout, state and runtime before enabling execution. '
        'The config-path selector remains inside that private consumer checkout. '
        'A declaration does not establish runner availability or operational qualification.\n'
    )
    _write_records(env, {
        'GITHUB_OUTPUT': ('preflight_status=commissioning_report_completed\n'
                          'preflight_reason=execution_prerequisites_unverified\n'
                          f'settings_ready={str(ready).lower()}\n'),
        'GITHUB_STEP_SUMMARY': summary,
    })


def report_preflight(env: dict[str, str], stage: str, status: str, reason: str,
                     *, stdout: bool = True) -> None:
    """Retain a public stage outcome without paths, configuration or agent data."""
    if stdout:
        print(json.dumps({'stage': stage, 'status': status, 'reason': reason,
                          'model_executed': False, 'consumer_runner_verified': False,
                          'receiving_verified': False}, sort_keys=True))
    records = {
        'GITHUB_OUTPUT': (f'preflight_status={status}\npreflight_reason={reason}\n'
                          f'settings_ready={str(status == "settings_checked").lower()}\n'),
        'GITHUB_STEP_SUMMARY': (f'### Conductor preflight: {stage}\n\n'
                                f'- Status: `{status}`\n- Reason: `{reason}`\n'
                                '- Model executed: `false`\n'
                                '- Consumer runner qualified: `false`\n'
                                '- Receiving verified: `false`\n\n'
                                'This preflight does not establish an execution outcome.\n'),
    }
    _write_records(env, records)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    env = dict(os.environ)
    stage = 'settings' if args == ['--settings-only'] else 'runner'
    try:
        if args not in ([], ['--settings-only']):
            raise PreflightError('invalid_workflow_arguments')
        if sys.version_info[:3] != QUALIFIED_PYTHON:
            raise PreflightError('qualified_python_required')
        if stage == 'settings':
            if check_request(env)[1] == 'plan':
                report_commissioning(env)
                return 0
            check_settings(env, presence_only=True)
            report_preflight(env, stage, 'settings_checked', 'none')
            return 0
        command, _ = prepare(env)
        report_preflight(env, stage, 'runner_checked', 'none', stdout=False)
        # Replace the wrapper so workflow cancellation reaches the controller
        # directly; its runtime then cleans each owned child process group.
        os.execv(command[0], command)
    except PreflightError as error:
        report_preflight(env, stage, 'blocked', str(error))
        return 2
    except (OSError, ValueError, subprocess.SubprocessError):
        report_preflight(env, stage, 'blocked', 'workflow_preflight_failed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
