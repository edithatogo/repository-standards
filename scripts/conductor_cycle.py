#!/usr/bin/env python3
"""Execute one Conductor unit on an isolated branch with durable repair bounds.

Agents propose edits and findings. This controller observes checks and owns
local task markers/checkpoints; hosted acceptance and reception stay external.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
import uuid

import work_packages as packages


CONFIG_FIELDS = {'schema_version', 'enabled', 'repository', 'track_id', 'unit', 'phase',
                 'package_manifest', 'dependency_graph', 'package_id', 'checks', 'limits',
                 'skills', 'runtime'}
CONTEXT_FILES = ('AGENTS.md', 'conductor/index.md', 'conductor/product.md',
                 'conductor/product-guidelines.md', 'conductor/tech-stack.md',
                 'conductor/workflow.md', 'conductor/tracks.md')
TASK = re.compile(r'^(\s*(?:[-*+]|\d+[.)])\s+\[)([ xX~!\-])(\]\s+.+?)(?:\r?\n)?$')
IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}')
MAX_STATE_BYTES = 8 * 1024 * 1024
MAX_AGENT_SECONDS = 7200
MAX_SNAPSHOT_ENTRIES = 100000
MAX_SNAPSHOT_BYTES = 128 * 1024 * 1024
PLATFORM_FILES = ('scripts/conductor_cycle.py', 'scripts/conductor_cycle_runtime.py',
                  'scripts/conductor_cycle_workflow.py',
                  '.github/workflows/reusable-conductor-cycle.yml')


class CycleError(ValueError):
    """A fixed reason code without private command or source contents."""


def _digest(value):
    raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True,
                                                          separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def _text(value, limit=4096):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit and '\0' not in value


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _path(root, relative):
    # Both modules are delivered together at the same immutable revision.
    try:
        return packages._path(root, relative)
    except (OSError, ValueError, TypeError):
        raise CycleError('unsafe_repository_path') from None


def _read(root, relative):
    try:
        return packages._read(root, relative)
    except (OSError, ValueError, TypeError):
        raise CycleError('invalid_context_file') from None


def _json(root, relative):
    try:
        return json.loads(_read(root, relative))
    except (UnicodeError, json.JSONDecodeError):
        raise CycleError('invalid_json_context') from None


def load_config(root, config_path):
    """Validate the v1 configuration without executing its declared commands."""
    root = Path(root).resolve(strict=True)
    value = _json(root, config_path)
    if (not isinstance(value, dict) or set(value) != CONFIG_FIELDS
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or type(value['enabled']) is not bool
            or not isinstance(value['repository'], str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', value['repository'])
            or not isinstance(value['track_id'], str)
            or not re.fullmatch(r'[A-Za-z0-9_-]+', value['track_id'])
            or not isinstance(value['package_id'], str)
            or not IDENTIFIER.fullmatch(value['package_id'])
            or value['unit'] not in ('phase', 'track')
            or value['phase'] is not None and not _text(value['phase'], 200)
            or value['unit'] == 'track' and value['phase'] is not None):
        raise CycleError('invalid_cycle_config')
    for key in ('package_manifest', 'dependency_graph'):
        _path(root, value[key])
    limits = value['limits']
    if (not isinstance(limits, dict) or set(limits) != {'max_repair_rounds', 'max_seconds'}
            or not _integer(limits['max_repair_rounds'], 0, 10)
            or not _integer(limits['max_seconds'], 1, 10800)):
        raise CycleError('invalid_cycle_limits')
    if not isinstance(value['checks'], list) or not 1 <= len(value['checks']) <= 20:
        raise CycleError('invalid_cycle_checks')
    names = set()
    for check in value['checks']:
        if (not isinstance(check, dict) or set(check) != {'id', 'argv', 'timeout_seconds'}
                or not isinstance(check['id'], str) or not IDENTIFIER.fullmatch(check['id'])
                or check['id'] in names or not isinstance(check['argv'], list)
                or not 1 <= len(check['argv']) <= 100
                or not all(_text(arg, 4096) for arg in check['argv'])
                or not _integer(check['timeout_seconds'], 1, 3600)):
            raise CycleError('invalid_cycle_checks')
        names.add(check['id'])
    skills = value['skills']
    if not isinstance(skills, dict):
        raise CycleError('invalid_cycle_skills')
    if skills.get('mode') == 'repository' and set(skills) == {'mode', 'implement', 'review'}:
        for role in ('implement', 'review'):
            _path(root, skills[role])
            if not str(skills[role]).endswith('/SKILL.md') or not _read(root, skills[role]).strip():
                raise CycleError('invalid_cycle_skills')
    elif skills != {'mode': 'pinned_conductor'}:
        raise CycleError('invalid_cycle_skills')
    runtime = value['runtime']
    if (not isinstance(runtime, dict) or set(runtime) != {'command'}
            or not isinstance(runtime['command'], list) or len(runtime['command']) != 1
            or not _text(runtime['command'][0], 4096)
            or Path(runtime['command'][0]).name not in {'codex', 'codex.exe'}):
        raise CycleError('invalid_cycle_runtime')
    return value


def _git(root, *args, raw=False):
    try:
        result = subprocess.run(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(root), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        raise CycleError('git_command_failed') from None
    if result.returncode or len(result.stdout) > 16 * 1024 * 1024:
        raise CycleError('git_command_failed')
    return result.stdout if raw else result.stdout.decode('utf-8').strip()


def _identity(root, repository):
    if Path(_git(root, 'rev-parse', '--show-toplevel')).resolve() != root:
        raise CycleError('root_must_be_repository_top_level')
    branch = _git(root, 'symbolic-ref', '--quiet', '--short', 'HEAD')
    if branch in {'main', 'master'}:
        raise CycleError('isolated_candidate_branch_required')
    remote = _git(root, 'remote', 'get-url', 'origin')
    expected = {f'https://github.com/{repository}', f'https://github.com/{repository}.git',
                f'git@github.com:{repository}', f'git@github.com:{repository}.git',
                f'ssh://git@github.com/{repository}', f'ssh://git@github.com/{repository}.git'}
    if remote not in expected:
        raise CycleError('repository_identity_mismatch')
    common = Path(_git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')).resolve(strict=True)
    return branch, _git(root, 'rev-parse', 'HEAD'), common


def _link(root, index_path, labels, default):
    raw = _read(root, index_path).decode('utf-8')
    found = [target.split('#', 1)[0] for label, target in re.findall(r'\[([^\]]+)\]\(([^)]+)\)', raw)
             if label.strip().lower() in labels]
    if len(found) > 1:
        raise CycleError('ambiguous_track_artifact')
    if not found:
        return default
    relative = str(Path(index_path).parent / found[0])
    _path(root, relative)
    return relative


def _parse_plan(text, mode, selected_phase):
    lines = text.splitlines(keepends=True)
    headings, tasks = [], []
    fence = None
    for number, line in enumerate(lines, 1):
        marker = re.match(r'^\s{0,3}(`{3,}|~{3,})', line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        heading = re.match(r'^##\s+(.+?)\s*#*\s*$', line)
        if heading:
            headings.append((number, heading.group(1)))
        task = TASK.match(line)
        if task:
            tasks.append({'line': number, 'status': task.group(2).lower(),
                          'text': task.group(3)[2:].strip()})
        elif re.match(r'^\s*(?:[-*+]|\d+[.)])\s+\[.\]', line):
            raise CycleError('unsupported_task_marker')
    if fence is not None or not tasks:
        raise CycleError('invalid_plan_structure')
    phases, names = [], set()
    for position, (start, heading) in enumerate(headings):
        if not re.match(r'^Phase\b', heading, flags=re.IGNORECASE):
            continue
        if heading in names:
            raise CycleError('duplicate_phase_heading')
        names.add(heading)
        end = headings[position + 1][0] - 1 if position + 1 < len(headings) else len(lines)
        phase_tasks = [task for task in tasks if start < task['line'] <= end]
        if not phase_tasks:
            raise CycleError('phase_has_no_tasks')
        phases.append({'mode': 'phase', 'heading': heading, 'start_line': start,
                       'end_line': end, 'tasks': phase_tasks})
    if mode == 'track':
        scope = {'mode': 'track', 'heading': None, 'start_line': 1,
                 'end_line': len(lines), 'tasks': tasks}
    else:
        if not phases or sum(len(phase['tasks']) for phase in phases) != len(tasks):
            raise CycleError('phase_headings_required_for_all_tasks')
        pending = [phase for phase in phases if any(task['status'] not in {'x', '-'} for task in phase['tasks'])]
        if selected_phase is not None:
            scope = next((phase for phase in phases if phase['heading'] == selected_phase), None)
            if scope is None:
                raise CycleError('unknown_selected_phase')
            if pending and scope != pending[0] and scope in pending:
                raise CycleError('earlier_phase_unfinished')
        else:
            scope = pending[0] if pending else phases[-1]
    scope = deepcopy(scope)
    scope['task_lines'] = [task['line'] for task in scope['tasks']]
    scope['pending_lines'] = [task['line'] for task in scope['tasks'] if task['status'] not in {'x', '-'}]
    scope['plan_write_policy'] = 'controller_only'
    return scope


def _normalized_plan(raw):
    result = []
    for line in raw.decode('utf-8').splitlines(keepends=True):
        match = TASK.match(line)
        if match:
            ending = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
            line = match.group(1) + ' ' + match.group(3) + ending
        result.append(line)
    return ''.join(result).encode('utf-8')


def _controls(root, config_path, config, packet, *, normalize_plan=False):
    paths = set(CONTEXT_FILES) | set(packet['track_files'].values())
    paths.update(relative for relative in PLATFORM_FILES if (root / relative).exists())
    paths.update((config_path, config['package_manifest'], config['dependency_graph']))
    paths.update(path for path in packet['context_paths']
                 if not any(packages._covers(owned, path) for owned in packet['owned_paths']))
    if config['skills']['mode'] == 'repository':
        paths.update(config['skills'][role] for role in ('implement', 'review'))
    digests = {}
    for relative in sorted(paths):
        raw = _read(root, relative)
        if normalize_plan and relative == packet['plan_path']:
            raw = _normalized_plan(raw)
        digests[relative] = _digest(raw)
    try:
        manifest = packages.load_manifest(root, config['package_manifest'])
    except (OSError, ValueError, TypeError):
        raise CycleError('protected_context_changed') from None
    digests['manifest_contents'] = _digest(manifest)
    return digests


def plan_cycle(root, config_path):
    """Resolve one unit and declared ownership without invoking agents."""
    root = Path(root).resolve(strict=True)
    config = load_config(root, config_path)
    branch, head, _ = _identity(root, config['repository'])
    try:
        manifest = packages.load_manifest(root, config['package_manifest'])
        context = packages.resolve_context(manifest, _json(root, config['dependency_graph']), root, config['package_id'])
    except (OSError, ValueError, TypeError):
        raise CycleError('invalid_package_context') from None
    package = context['package']
    if manifest['repository'] != config['repository'] or package['branch'] != branch:
        raise CycleError('package_identity_mismatch')
    if len(package['writers']) != 1:
        raise CycleError('one_package_writer_required')
    track = f"conductor/tracks/{config['track_id']}"
    index = f'{track}/index.md'
    track_files = {'index': index,
                   'spec': _link(root, index, {'spec', 'specification'}, f'{track}/spec.md'),
                   'plan': _link(root, index, {'plan', 'implementation plan'}, f'{track}/plan.md'),
                   'metadata': _link(root, index, {'metadata'}, f'{track}/metadata.json')}
    metadata = _json(root, track_files['metadata'])
    if (not isinstance(metadata, dict) or metadata.get('track_id') != config['track_id']
            or metadata.get('status') not in ('new', 'in_progress', 'blocked', 'completed')
            or f"tracks/{config['track_id']}/" not in _read(root, 'conductor/tracks.md').decode('utf-8')):
        raise CycleError('invalid_track_context')
    scope = _parse_plan(_read(root, track_files['plan']).decode('utf-8'), config['unit'], config['phase'])
    paths = package['writers'][0]['paths']
    if not any(packages._covers(path, track_files['plan']) for path in paths):
        raise CycleError('plan_marker_ownership_required')
    status, reason = 'ready', None
    if not scope['pending_lines']:
        status, reason = 'awaiting_receiving', 'no_incomplete_tasks'
    elif metadata['status'] in {'blocked', 'completed'} or any(task['status'] == '!' for task in scope['tasks']):
        status, reason = 'blocked', 'track_or_task_blocked'
    elif package['status'] not in {'active', 'review'}:
        status, reason = 'blocked', 'package_not_active'
    else:
        milestones = {item['id']: item for item in context['milestones']}
        selected = set(package['milestones'])
        eligible = bool(context['dependency_ready'])
        for identifier in selected:
            milestone = milestones[identifier]
            eligible &= milestone['status'] in {'planned', 'pending', 'in_progress', 'complete'}
            eligible &= all(dependency in selected or milestones[dependency]['status'] == 'complete'
                            for dependency in milestone['requires'])
        if not eligible:
            status, reason = 'blocked', 'dependency_not_ready'
    packet = {'schema_version': 1, 'status': status, 'reason': reason,
              'repository': config['repository'], 'track_id': config['track_id'],
              'package_id': config['package_id'], 'branch': branch,
              'unit_id': f"{config['track_id']}:{scope['mode']}:{_digest(scope['heading'])[:16]}",
              'base_sha': head, 'head_sha': head, 'plan_path': track_files['plan'],
              'track_files': track_files, 'scope': scope, 'owned_paths': paths,
              'acceptance': package['acceptance'], 'exclusions': package['exclusions'],
              'context_paths': sorted(set(package['context']) | set(CONTEXT_FILES) | set(track_files.values())),
              'findings': [], 'checks': [], 'remote_state_verified': False,
              'plan_write_policy': 'controller_only'}
    packet['control_digests'] = _controls(root, config_path, config, packet, normalize_plan=True)
    packet['protected_paths'] = [path for path in packet['control_digests'] if path != 'manifest_contents']
    return packet


def _safe_directory(path, root, *, create=False):
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        if current.is_symlink():
            raise CycleError('unsafe_state_directory')
    if absolute.is_relative_to(root) or root.is_relative_to(absolute):
        raise CycleError('state_must_be_outside_checkout')
    if create:
        absolute.mkdir(parents=True, exist_ok=True, mode=0o700)
    if absolute.exists() and not absolute.is_dir():
        raise CycleError('unsafe_state_directory')
    if absolute.exists() and os.name == 'posix' and absolute.stat().st_mode & 0o077:
        raise CycleError('state_directory_must_be_private')
    return absolute


def _atomic(path, raw):
    if path.is_symlink() or path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise CycleError('unsafe_state_file')
    temporary = path.parent / f'.{path.name}.{uuid.uuid4().hex}.tmp'
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        if os.name == 'posix':
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if temporary.exists():
            temporary.unlink()


def _save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode('utf-8')
    if len(raw) > MAX_STATE_BYTES:
        raise CycleError('state_size_limit')
    _atomic(path, raw)


def _load_state(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > MAX_STATE_BYTES:
        raise CycleError('invalid_state_file')
    try:
        value = json.loads(path.read_bytes())
    except (OSError, ValueError):
        raise CycleError('invalid_state_file') from None
    if not isinstance(value, dict):
        raise CycleError('invalid_state_file')
    return value


def _validate_ledger(ledger):
    """Reject malformed execution history before deriving any public receipt."""
    def revision(value):
        return isinstance(value, str) and re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', value)

    if (type(ledger.get('schema_version')) is not int or ledger['schema_version'] != 1
            or not all(_text(ledger.get(key)) for key in ('repository', 'track_id', 'package_id', 'branch'))
            or not all(revision(ledger.get(key)) for key in ('base_sha', 'head_sha'))
            or not all(isinstance(ledger.get(key), str) and re.fullmatch(r'[0-9a-f]{64}', ledger[key])
                       for key in ('config_digest', 'contract_digest'))
            or not isinstance(ledger.get('units'), list)):
        raise CycleError('invalid_persistent_state')
    previous, identifiers = ledger['base_sha'], set()
    for number, unit in enumerate(ledger['units']):
        if (not isinstance(unit, dict) or not _text(unit.get('unit_id'))
                or unit['unit_id'] in identifiers
                or not isinstance(unit.get('status'), str)
                or unit['status'] not in {'running', 'held', 'candidate_ready'}
                or number < len(ledger['units']) - 1 and unit['status'] != 'candidate_ready'
                or unit.get('reason') is not None and not _text(unit['reason'])
                or not all(revision(unit.get(key)) for key in ('base_sha', 'head_sha'))
                or unit['base_sha'] != previous
                or not _integer(unit.get('attempts'), 0, 11)
                or not _integer(unit.get('repair_rounds'), 0, 10)
                or unit['attempts'] != unit['repair_rounds'] + 1 and
                   (unit['attempts'] != 0 or unit['repair_rounds'] != 0)
                or not isinstance(unit.get('checks'), list)
                or 'review' not in unit):
            raise CycleError('invalid_persistent_state')
        identifiers.add(unit['unit_id'])
        previous = unit['head_sha']
    if previous != ledger['head_sha']:
        raise CycleError('invalid_persistent_state')


def _validate_persistent_contract(ledger, config, branch):
    if (ledger['config_digest'] != _digest(config)
            or ledger['repository'] != config['repository']
            or ledger['package_id'] != config['package_id']
            or ledger['track_id'] != config['track_id'] or ledger['branch'] != branch):
        raise CycleError('persistent_contract_changed')


def _validate_ready_evidence(ledger, config):
    """Bind saved successful units to the checks and reviews actually recorded."""
    if not ledger['units']:
        raise CycleError('invalid_candidate_readiness')
    for unit in ledger['units']:
        if (unit['status'] != 'candidate_ready' or unit.get('reason') is not None
                or unit['attempts'] == 0 or unit['repair_rounds'] > config['limits']['max_repair_rounds']
                or len(unit['checks']) != len(config['checks'])):
            raise CycleError('invalid_candidate_readiness')
        for observed, declared in zip(unit['checks'], config['checks']):
            if (not isinstance(observed, dict) or observed.get('id') != declared['id']
                    or observed.get('stage') != 'candidate-head' or observed.get('head_sha') != unit['head_sha']
                    or observed.get('status') != 'passed' or type(observed.get('returncode')) is not int
                    or observed['returncode'] != 0 or observed.get('timed_out') is not False
                    or observed.get('output_limited') is not False):
                raise CycleError('invalid_candidate_readiness')
        try:
            _validate_result(unit['review'], 'review', unit)
        except CycleError:
            raise CycleError('invalid_candidate_readiness') from None
        if unit['review']['status'] != 'complete':
            raise CycleError('invalid_candidate_readiness')
    binding = ledger['units'][-1].get('acceptance_binding')
    if binding is None:
        raise CycleError('acceptance_binding_missing')
    digests = {'source_sha256', 'git_controls_sha256', 'index_entries_sha256'}
    if (not isinstance(binding, dict) or set(binding) != digests | {'schema_version'}
            or type(binding['schema_version']) is not int or binding['schema_version'] != 1
            or not all(isinstance(binding[key], str) and re.fullmatch(r'[0-9a-f]{64}', binding[key])
                       for key in digests)):
        raise CycleError('invalid_candidate_readiness')


@contextmanager
def _writer_lock(common):
    lock = common / 'conductor-cycle.lock'
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise CycleError('conductor_writer_lock_held') from None
    identity = lock.stat().st_ino
    try:
        yield
    finally:
        if lock.is_dir() and not lock.is_symlink() and lock.stat().st_ino == identity:
            lock.rmdir()


def _state_key(config):
    return _digest([config['repository'], config['package_id'], config['track_id']])[:24]


def _state_paths(root, config, state_dir, common, *, create=False):
    directory = _safe_directory(state_dir, root, create=create)
    if directory.is_relative_to(common) or common.is_relative_to(directory):
        raise CycleError('state_must_be_outside_git_metadata')
    key = _state_key(config)
    location = common / f'conductor-cycle-{key}.json'
    state = directory / f'cycle-{key}.json'
    if location.exists() or location.is_symlink():
        binding = _load_state(location)
        if binding != {'schema_version': 1, 'state_path': str(state)}:
            raise CycleError('state_directory_changed')
        if not state.is_file():
            raise CycleError('persistent_state_missing')
    elif state.exists() or state.is_symlink():
        raise CycleError('unbound_state_file')
    return directory, state, location


def _changed_paths(root):
    tracked = _git(root, 'diff', '--no-ext-diff', '--no-textconv', '--name-only', '--no-renames', '-z', 'HEAD', raw=True)
    untracked = _git(root, 'ls-files', '--others', '--exclude-standard', '-z', raw=True)
    try:
        return sorted(set(part.decode('utf-8') for part in (tracked + untracked).split(b'\0') if part))
    except UnicodeError:
        raise CycleError('unsupported_changed_path') from None


def _candidate_repositories(root):
    """Include initialized, pinned submodules without treating their data as loose files."""
    repositories = [root]
    for repository in repositories:
        entries = _git(repository, 'ls-files', '--stage', '-v', '-z', raw=True).split(b'\0')
        for entry in filter(None, entries):
            header, path = entry.split(b'\t', 1)
            flag, mode, revision, stage = header.split()
            if flag != b'H' or stage != b'0':
                raise CycleError('index_visibility_override')
            if mode != b'160000':
                continue
            module = _path(repository, path.decode('utf-8'))
            if not (module / '.git').exists():
                continue
            if _git(module, 'rev-parse', 'HEAD') != revision.decode('ascii'):
                raise CycleError('submodule_revision_changed')
            if len(repositories) >= 100 or module in repositories:
                raise CycleError('submodule_inventory_limit')
            repositories.append(module)
    return repositories


def _files_snapshot(root, budget, *, metadata=False, indexes=()):
    """Read all bytes, including ignored files, without following filesystem links.

    Git object data is immutable and can be large: fingerprint its filesystem
    identity rather than rehashing history. Mutable controls are hashed. Index
    cache bytes are handled separately through their logical entries and flags.
    """
    if root.is_symlink() or not root.is_dir():
        raise CycleError('unsafe_candidate_entry')
    def unavailable(_error):
        raise CycleError('candidate_snapshot_unavailable')
    result = {}
    for directory, directories, files in os.walk(root, followlinks=False, onerror=unavailable):
        directories.sort()
        files.sort()
        for name in directories + files:
            path = Path(directory) / name
            details = path.lstat()
            relative = path.relative_to(root).as_posix()
            budget[0] += 1
            if budget[0] > MAX_SNAPSHOT_ENTRIES:
                raise CycleError('candidate_snapshot_limit')
            mode = stat.S_IMODE(details.st_mode)
            if stat.S_ISLNK(details.st_mode):
                record = ('link', mode, os.readlink(path))
            elif stat.S_ISDIR(details.st_mode):
                record = ('directory', mode)
                if not metadata and name == '.git':
                    directories.remove(name)
            elif stat.S_ISREG(details.st_mode):
                if path in indexes:
                    record = ('index', mode)
                elif metadata and 'objects' in path.relative_to(root).parts[:-1] and name != 'alternates':
                    record = ('object', mode, details.st_dev, details.st_ino, details.st_size,
                              details.st_mtime_ns, details.st_ctime_ns)
                else:
                    header = f'blob {details.st_size}\0'.encode('ascii')
                    digests = ([hashlib.sha256()] if metadata else
                               [hashlib.sha1(header), hashlib.sha256(header)])
                    size = 0
                    with path.open('rb') as stream:
                        for chunk in iter(lambda: stream.read(65536), b''):
                            size += len(chunk)
                            budget[1] += len(chunk)
                            if budget[1] > MAX_SNAPSHOT_BYTES:
                                raise CycleError('candidate_snapshot_limit')
                            for digest in digests:
                                digest.update(chunk)
                    if size != details.st_size:
                        raise CycleError('candidate_changed_during_snapshot')
                    record = ('file', mode, *(digest.hexdigest() for digest in digests))
            else:
                raise CycleError('unsafe_candidate_entry')
            result[relative] = record
    return result


def _index_entries(repository):
    # -v retains assume-unchanged/skip-worktree flags, but excludes mutable stat
    # cache fields that ordinary read-only `git status` can refresh.
    return _git(repository, 'ls-files', '--stage', '-v', '-z', raw=True)


def _operation_snapshot(root):
    repositories = _candidate_repositories(root)
    directories, indexes = set(), set()
    for repository in repositories:
        for flag in ('--git-dir', '--git-common-dir'):
            directories.add(Path(_git(repository, 'rev-parse', '--path-format=absolute', flag)).resolve(strict=True))
        indexes.add(Path(_git(repository, 'rev-parse', '--path-format=absolute', '--git-path', 'index')))
    control_roots = sorted(directories)
    directories = sorted(path for path in directories
                         if not any(path != other and path.is_relative_to(other) for other in directories))
    budget = [0, 0]
    return {'repositories': repositories, 'directories': directories, 'indexes': indexes,
            'control_roots': control_roots,
            'source': _files_snapshot(root, budget),
            'metadata': {str(path): _files_snapshot(path, budget, metadata=True, indexes=indexes)
                         for path in directories},
            'entries': {str(repository): _index_entries(repository) for repository in repositories},
            'replace_refs': {str(repository): _git(repository, 'for-each-ref',
                                                 '--format=%(refname) %(objectname)', 'refs/replace/', raw=True)
                             for repository in repositories}}


def _acceptance_binding(snapshot):
    """Retain review-time source and execution controls, excluding Git bookkeeping.

    Fetches, unrelated refs/reflogs, immutable object additions and ordinary
    index stat-cache refreshes do not change the accepted candidate. Local
    configuration, hooks, attributes, exclusions and replacement/ancestry
    controls do. External host configuration remains operator-owned.
    """
    controls = {}
    worktree_roots = {path.parent for path in snapshot['indexes']}
    worktree_names = {'HEAD', 'index', 'config.worktree', 'commondir', 'gitdir'}
    names = {'config', 'shallow', 'hooks', 'info',
             'objects/info/alternates', 'objects/info/http-alternates'}
    for control_root in snapshot['control_roots']:
        container = next(path for path in snapshot['directories'] if control_root.is_relative_to(path))
        prefix = control_root.relative_to(container).as_posix()
        prefix = '' if prefix == '.' else prefix + '/'
        for relative, observed in snapshot['metadata'][str(container)].items():
            if not relative.startswith(prefix):
                continue
            name = relative[len(prefix):]
            if (name in names or name.startswith(('hooks/', 'info/'))
                    or name in worktree_names and control_root in worktree_roots):
                controls[str(container / relative)] = observed
    return {'schema_version': 1, 'source_sha256': _digest(snapshot['source']),
            'git_controls_sha256': _digest({'files': controls, 'replace_refs': {
                path: _digest(refs) for path, refs in snapshot['replace_refs'].items()}}),
            'index_entries_sha256': _digest({path: _digest(entries)
                                             for path, entries in snapshot['entries'].items()})}


def _check_acceptance_binding(ledger, snapshot):
    if _acceptance_binding(snapshot) != ledger['units'][-1]['acceptance_binding']:
        raise CycleError('candidate_changed_since_review')


def _operation_changes(root, before):
    """Inspect raw controls before running Git against potentially changed config."""
    budget = [0, 0]
    source = _files_snapshot(root, budget)
    changes = {path for path in before['source'].keys() | source.keys()
               if before['source'].get(path) != source.get(path)}
    if any('.git' in Path(path).parts for path in changes):
        raise CycleError('agent_changed_git_controls')
    for path in before['directories']:
        if _files_snapshot(path, budget, metadata=True, indexes=before['indexes']) != before['metadata'][str(path)]:
            raise CycleError('agent_changed_git_controls')
    for repository in before['repositories']:
        if _index_entries(repository) != before['entries'][str(repository)]:
            raise CycleError('agent_changed_git_controls')
        if repository != root and any(path == repository.relative_to(root).as_posix()
                                      or path.startswith(repository.relative_to(root).as_posix() + '/')
                                      for path in changes):
            raise CycleError('submodule_source_changed')
    for path in changes:
        previous, current = before['source'].get(path), source.get(path)
        if (current and current[0] == 'file' and (not previous or previous[1] != current[1])
                and current[1] not in (0o644, 0o755)):
            raise CycleError('unrepresentable_permission_change')
    # New/deleted parent directories are represented by their files in Git.
    # Empty directories and mode changes remain visible and cannot be published.
    changes = {path for path in changes if not (
        (before['source'].get(path) is None and source[path][0] == 'directory'
         or source.get(path) is None and before['source'][path][0] == 'directory')
        and any(other.startswith(path + '/') and
                (source.get(other) or before['source'][other])[0] != 'directory'
                for other in changes))}
    return changes


def _committed_source_matches(repository):
    """Prove checkout bytes against Git objects without trusting index stat caches."""
    source = _files_snapshot(repository, [0, 0])
    for entry in filter(None, _git(repository, 'ls-tree', '-r', '-z', 'HEAD', raw=True).split(b'\0')):
        header, raw_path = entry.split(b'\t', 1)
        mode, kind, revision = header.split()
        if mode == b'160000':
            continue  # Initialized modules are separately bound and checked.
        path = raw_path.decode('utf-8')
        actual = source.get(path)
        expected = revision.decode('ascii')
        if actual and kind == b'blob' and mode in (b'100644', b'100755') and actual[0] == 'file':
            content = actual[2] if len(expected) == 40 else actual[3]
            if content == expected and bool(actual[1] & 0o100) == (mode == b'100755'):
                continue
        elif actual and kind == b'blob' and mode == b'120000' and actual[0] == 'link':
            target = os.fsencode(actual[2])
            content = f'blob {len(target)}\0'.encode('ascii') + target
            if hashlib.new('sha1' if len(expected) == 40 else 'sha256', content).hexdigest() == expected:
                continue
        raise CycleError('candidate_bytes_differ_from_commit')


def _clean_execution_source(root):
    # Unlike status --porcelain, this includes ignored inputs and empty loose
    # directories. An unversioned helper must never make a candidate pass.
    for repository in _candidate_repositories(root):
        if _git(repository, 'ls-files', '--others', '--directory', '-z', raw=True):
            raise CycleError('unversioned_candidate_input')
        if _git(repository, 'status', '--porcelain', '--untracked-files=all', '--ignore-submodules=none'):
            raise CycleError('clean_candidate_required')
        _committed_source_matches(repository)


def _tree_signature(root):
    return _digest(_files_snapshot(root, [0, 0]))


def _scope_check(root, config_path, config, packet, expected_controls, expected_head, *, base_sha=None,
                 observed_paths=()):
    if _git(root, 'rev-parse', 'HEAD') != expected_head or _git(root, 'symbolic-ref', '--short', 'HEAD') != packet['branch']:
        raise CycleError('agent_changed_git_identity')
    try:
        if _controls(root, config_path, config, packet) != expected_controls:
            raise CycleError('protected_context_changed')
    except CycleError:
        raise CycleError('protected_context_changed') from None
    changed = sorted(set(_changed_paths(root)) | set(observed_paths))
    if _git(root, 'ls-files', '--others', '--ignored', '--exclude-standard', '--directory', '-z', raw=True):
        raise CycleError('ignored_candidate_input')
    if base_sha is not None:
        committed = _git(root, 'diff', '--name-only', '--no-renames', '-z', base_sha, expected_head, raw=True)
        try:
            changed = sorted(set(changed) | {path.decode('utf-8') for path in committed.split(b'\0') if path})
        except UnicodeError:
            raise CycleError('unsupported_changed_path') from None
    for relative in changed:
        path = _path(root, relative)
        if path.exists() and (not path.is_file() or not stat.S_ISREG(path.lstat().st_mode)):
            raise CycleError('unsupported_changed_file_type')
        if not any(packages._covers(owned, relative) for owned in packet['owned_paths']):
            raise CycleError('unowned_changed_path')
        if (relative in PLATFORM_FILES or relative.startswith('.github/') or Path(relative).name == 'AGENTS.md'):
            if relative in PLATFORM_FILES or relative not in packet['owned_paths']:
                raise CycleError('protected_platform_path')
    manifest = packages.load_manifest(root, config['package_manifest'])
    if packages.check_conflicts(manifest, changed_paths=changed, package_id=config['package_id']):
        raise CycleError('ownership_conflict')
    return changed


def _mark(root, packet, marker, before_write=None):
    path = _path(root, packet['plan_path'])
    previous = path.read_bytes()
    lines = previous.decode('utf-8').splitlines(keepends=True)
    for number in packet['scope']['pending_lines']:
        match = TASK.match(lines[number - 1])
        if match is None:
            raise CycleError('protected_context_changed')
        ending = '\r\n' if lines[number - 1].endswith('\r\n') else '\n' if lines[number - 1].endswith('\n') else ''
        lines[number - 1] = match.group(1) + marker + match.group(3) + ending
    updated = ''.join(lines).encode('utf-8')
    if before_write is not None:
        before_write(previous, updated)
    path.write_bytes(updated)
    return _digest(updated)


def _hold_markers(root, unit):
    """Reopen only controller-known task markers; preserve a changed plan."""
    guard = unit.get('plan_guard')
    if not guard or unit.get('status') == 'candidate_ready':
        return
    try:
        if _digest(_read(root, guard['path'])) not in guard['digests']:
            unit['plan_reconciliation'] = 'protected_plan_changed'
            return
        packet = {'plan_path': guard['path'], 'scope': {'pending_lines': guard['pending_lines']}}
        digest = _mark(root, packet, '!')
        guard['digests'] = [digest]
        unit['plan_reconciliation'] = 'held_markers_restored'
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        unit['plan_reconciliation'] = 'plan_unavailable'


def _validate_result(result, role, packet):
    from conductor_cycle_runtime import validate_result
    try:
        validate_result(result, role=role, base_sha=packet['base_sha'], head_sha=packet['head_sha'])
    except ValueError:
        if isinstance(result, dict) and (result.get('base_sha') != packet['base_sha']
                                        or result.get('head_sha') != packet['head_sha']):
            raise CycleError('agent_result_binding_mismatch') from None
        raise CycleError('invalid_agent_result') from None
    if result['status'] == 'complete' and (not result['evidence'] or any(
            finding['severity'] in {'critical', 'high', 'medium'} for finding in result['findings'])):
        raise CycleError('contradictory_agent_result')


def _receipt(ledger, unit=None, reason=None, status=None):
    unit = unit if unit is not None else ledger['units'][-1] if ledger['units'] else None
    return {'schema_version': 1, 'status': status or (unit['status'] if unit else 'awaiting_receiving'),
            'reason': reason if reason is not None else unit.get('reason') if unit else 'no_incomplete_tasks',
            'repository': ledger['repository'], 'track_id': ledger['track_id'], 'package_id': ledger['package_id'],
            'unit_id': unit['unit_id'] if unit else None, 'base_sha': unit['base_sha'] if unit else ledger['base_sha'],
            'head_sha': ledger['head_sha'], 'repair_rounds': unit['repair_rounds'] if unit else 0,
            'attempts': unit['attempts'] if unit else 0, 'receiving_verified': False,
            'merge_authorized': False, 'track_completed': False, 'remote_state_verified': False}


def run_cycle(root, config_path, state_dir, *, execute=False, adapter=None, check_runner=None):
    """Execute one unit; preserve rejected work and never replay interruptions.

    Adapter/check injection supports qualification fixtures. Production uses
    separate Codex sessions and real bounded commands, with no shell expansion.
    """
    root = Path(root).resolve(strict=True)
    config = load_config(root, config_path)
    if execute is not True or not config['enabled']:
        raise CycleError('execution_not_enabled')
    branch, head, common = _identity(root, config['repository'])
    with _writer_lock(common):
        # Identity must be observed after obtaining the common-directory lock.
        branch, head, locked_common = _identity(root, config['repository'])
        if locked_common != common:
            raise CycleError('repository_identity_changed')
        directory, state_path, location = _state_paths(root, config, state_dir, common, create=True)
        ledger = _load_state(state_path) if state_path.exists() else None
        if ledger is not None:
            _validate_ledger(ledger)
            _validate_persistent_contract(ledger, config, branch)
            if ledger['units'] and ledger['units'][-1]['status'] != 'candidate_ready':
                last = ledger['units'][-1]
                if last['status'] != 'held':
                    last.update(status='held', reason='interrupted_attempt_requires_reconciliation')
                    _hold_markers(root, last)
                    _save(state_path, ledger)
                return _receipt(ledger)
            if ledger['head_sha'] != head:
                raise CycleError('candidate_head_changed')
        if _git(root, 'status', '--porcelain', '--untracked-files=all'):
            raise CycleError('clean_candidate_required')
        _clean_execution_source(root)
        packet = plan_cycle(root, config_path)
        if ledger is not None and ledger['contract_digest'] != _digest(packet['control_digests']):
            raise CycleError('persistent_context_changed')
        if ledger is not None and ledger['units']:
            _validate_ready_evidence(ledger, config)
            _check_acceptance_binding(ledger, _operation_snapshot(root))
        if ledger is None:
            ledger = {'schema_version': 1, 'repository': config['repository'], 'track_id': config['track_id'],
                      'package_id': config['package_id'], 'branch': branch, 'base_sha': head, 'head_sha': head,
                      'config_digest': _digest(config), 'contract_digest': _digest(packet['control_digests']),
                      'units': []}
            _save(state_path, ledger)
            _save(location, {'schema_version': 1, 'state_path': str(state_path)})
        if packet['status'] != 'ready':
            if config['phase'] is not None:
                accepted = next((unit for unit in ledger['units'] if unit['unit_id'] == packet['unit_id']
                                 and unit['status'] == 'candidate_ready'), None)
                if accepted:
                    return _receipt(ledger, accepted)
            return _receipt(ledger, reason=packet['reason'], status=packet['status'])
        if any(unit['unit_id'] == packet['unit_id'] for unit in ledger['units']):
            raise CycleError('accepted_unit_reopened')
        if adapter is None or check_runner is None:
            from conductor_cycle_runtime import CodexAdapter, run_check
            adapter = adapter or CodexAdapter(config['runtime'], config['skills'])
            check_runner = check_runner or run_check
        bind_runtime = getattr(adapter, 'bind_runtime', None)
        if callable(bind_runtime):
            try:
                ledger['runtime_binding'] = bind_runtime(root, expected=ledger.get('runtime_binding'))
            except ValueError:
                raise CycleError('invalid_runtime_binding') from None
            _save(state_path, ledger)
        unit = {'unit_id': packet['unit_id'], 'base_sha': head, 'head_sha': head, 'status': 'running',
                'reason': None, 'attempts': 0, 'repair_rounds': 0, 'spent_seconds': 0,
                'calls': [], 'checks': [], 'review': None, 'findings': [], 'fingerprints': []}
        ledger['units'].append(unit)
        _save(state_path, ledger)
        unit_dir = directory / f"cycle-{_state_key(config)}" / _digest(unit['unit_id'])[:24]
        _safe_directory(unit_dir, root)
        if unit_dir.exists():
            raise CycleError('unit_output_directory_exists')
        _safe_directory(unit_dir, root, create=True)
        started = time.monotonic()
        observed_changes = set()
        git_controls_trusted = True
        review_snapshot = None

        def persist():
            unit['spent_seconds'] = time.monotonic() - started
            if git_controls_trusted:
                unit['head_sha'] = ledger['head_sha'] = _git(root, 'rev-parse', 'HEAD')
            _save(state_path, ledger)

        def mark(marker):
            def reserve(previous, updated):
                # Either side of an interrupted marker write is controller-owned.
                # This reservation also permits safe reconciliation after restart.
                unit['plan_guard'] = {'path': packet['plan_path'],
                                      'pending_lines': packet['scope']['pending_lines'],
                                      'digests': [_digest(previous), _digest(updated)]}
                _save(state_path, ledger)
            _mark(root, packet, marker, reserve)

        def invoke(name, operation, timeout=None):
            nonlocal observed_changes, git_controls_trusted, review_snapshot
            remaining = config['limits']['max_seconds'] - (time.monotonic() - started)
            if remaining < 1:
                raise CycleError('time_budget_exhausted')
            allocated = min(int(remaining), timeout or MAX_AGENT_SECONDS)
            output = unit_dir / f"{len(unit['calls']) + 1:03d}-{name}"
            call = {'name': name, 'status': 'running', 'reserved_seconds': allocated,
                    'output_dir': str(output)}
            unit['calls'].append(call)
            # Reservation is durable before invocation. A killed controller
            # cannot reset its attempt budget in a later scheduled run.
            unit['spent_seconds'] = time.monotonic() - started + allocated
            _save(state_path, ledger)
            before = _operation_snapshot(root)
            git_controls_trusted = False
            try:
                result = operation(output, allocated)
            finally:
                # No persist() or Git command may run until raw metadata has
                # been checked, including when the operation raises.
                observed_changes = _operation_changes(root, before)
                git_controls_trusted = True
            if observed_changes and name not in {'implement', 'repair'}:
                raise CycleError('review_mutated_candidate' if name == 'review'
                                 else 'verification_mutated_candidate')
            if name == 'review':
                review_snapshot = before
            call['status'] = 'returned'
            persist()
            return result

        def verify(stage):
            observations = []
            for check in config['checks']:
                result = invoke(f"{stage}-{check['id']}",
                                lambda output, timeout, check=check: check_runner(check['argv'], root, output, timeout),
                                check['timeout_seconds'])
                if (not isinstance(result, dict) or result.get('status') not in {'passed', 'failed', 'timed_out', 'output_limit'}
                        or type(result.get('timed_out')) is not bool or type(result.get('output_limited')) is not bool
                        or result.get('status') == 'passed' and (type(result.get('returncode')) is not int or result['returncode'] != 0
                            or result['timed_out'] or result['output_limited'])):
                    raise CycleError('invalid_check_observation')
                observations.append({'id': check['id'], 'stage': stage,
                                     'head_sha': _git(root, 'rev-parse', 'HEAD'), **result})
            unit['checks'] = observations
            packet['checks'] = observations
            persist()
            return all(result['status'] == 'passed' for result in observations)

        def checkpoint():
            changed = _changed_paths(root)
            if changed:
                _git(root, 'add', '--all', '--', *changed)
                _git(root, '-c', 'user.name=Conductor cycle', '-c', 'user.email=conductor-cycle@users.noreply.github.com',
                     'commit', '-m', f"feat(conductor): checkpoint {config['track_id']} {packet['scope']['heading'] or 'track'}")
            if _git(root, 'status', '--porcelain', '--untracked-files=all'):
                raise CycleError('checkpoint_left_dirty_worktree')
            _clean_execution_source(root)
            persist()

        try:
            role = 'implement'
            while True:
                if role == 'repair':
                    if unit['repair_rounds'] >= config['limits']['max_repair_rounds']:
                        raise CycleError('repair_budget_exhausted')
                    unit['repair_rounds'] += 1
                unit['attempts'] += 1
                mark('~')
                expected = _controls(root, config_path, config, packet)
                packet['head_sha'] = _git(root, 'rev-parse', 'HEAD')
                packet['findings'] = unit['findings']
                persist()
                result = invoke(role, lambda output, timeout: adapter.run(role, root, deepcopy(packet), output, timeout))
                _scope_check(root, config_path, config, packet, expected, packet['head_sha'],
                             observed_paths=observed_changes)
                _validate_result(result, role, packet)
                unit['findings'] = result['findings']
                if result['status'] == 'blocked':
                    unit['findings'] = result['findings']
                    raise CycleError('implementer_blocked')
                checks_pass = verify('working-tree')
                _scope_check(root, config_path, config, packet, expected, packet['head_sha'])
                if checks_pass and result['status'] == 'complete':
                    mark('x')
                    expected = _controls(root, config_path, config, packet)
                    checkpoint()
                    packet['head_sha'] = _git(root, 'rev-parse', 'HEAD')
                    _scope_check(root, config_path, config, packet, expected, packet['head_sha'], base_sha=unit['base_sha'])
                    if verify('candidate-head'):
                        review = invoke('review', lambda output, timeout: adapter.run('review', root, deepcopy(packet), output, timeout))
                        _scope_check(root, config_path, config, packet, expected, packet['head_sha'])
                        _validate_result(review, 'review', packet)
                        unit['review'] = review
                        unit['findings'] = review['findings']
                        if review['status'] == 'complete':
                            unit['acceptance_binding'] = _acceptance_binding(review_snapshot)
                            unit.update(status='candidate_ready', reason=None)
                            persist()
                            receipt = _receipt(ledger, unit)
                            _save(unit_dir / 'receipt.json', receipt)
                            _atomic(unit_dir / 'candidate.patch', _git(root, 'diff', '--binary', '--no-ext-diff', '--no-textconv',
                                                                   ledger['base_sha'], 'HEAD', raw=True))
                            return receipt
                        if review['status'] == 'blocked':
                            raise CycleError('reviewer_blocked')
                fingerprint = _digest({'tree': _tree_signature(root), 'findings': unit['findings'],
                                       'checks': [{k: item.get(k) for k in ('id', 'status', 'output_sha256')}
                                                  for item in unit['checks']]})
                if fingerprint in unit['fingerprints']:
                    raise CycleError('no_progress')
                unit['fingerprints'].append(fingerprint)
                role = 'repair'
                persist()
        except Exception as error:
            _hold_markers(root, unit)
            unit.update(status='held', reason=str(error) if isinstance(error, CycleError) else 'execution_failed')
            persist()
            receipt = _receipt(ledger, unit)
            _save(unit_dir / 'receipt.json', receipt)
            return receipt


def status_cycle(root, config_path, state_dir):
    """Inspect saved history and freshly verify readiness without changing it."""
    root = Path(root).resolve(strict=True)
    config = load_config(root, config_path)
    branch, head, common = _identity(root, config['repository'])
    _, state_path, _ = _state_paths(root, config, state_dir, common)
    if not state_path.exists():
        return {'schema_version': 1, 'status': 'not_started', 'receiving_verified': False,
                'merge_authorized': False, 'track_completed': False, 'candidate_verified': False}
    ledger = _load_state(state_path)
    _validate_ledger(ledger)
    result = _receipt(ledger)
    result.update(candidate_verified=False, recorded_status=result['status'], recorded_reason=result['reason'])
    try:
        _validate_persistent_contract(ledger, config, branch)
        # Held and interrupted work can have provisional edits. Inspection must
        # preserve its diagnostics and budgets without reconciling or replaying it.
        if result['status'] != 'candidate_ready':
            return result
        lock = common / 'conductor-cycle.lock'
        if lock.exists() or lock.is_symlink():
            raise CycleError('conductor_writer_lock_held')
        if ledger['head_sha'] != head:
            raise CycleError('candidate_head_changed')
        _validate_ready_evidence(ledger, config)
        before = _operation_snapshot(root)
        _clean_execution_source(root)
        packet = plan_cycle(root, config_path)
        if ledger['contract_digest'] != _digest(packet['control_digests']):
            raise CycleError('persistent_context_changed')
        _check_acceptance_binding(ledger, before)
        if _operation_changes(root, before):
            raise CycleError('candidate_changed_during_status')
        if (_identity(root, config['repository']) != (branch, head, common)
                or _load_state(state_path) != ledger or lock.exists() or lock.is_symlink()):
            raise CycleError('candidate_changed_during_status')
        result['candidate_verified'] = True
    except CycleError as error:
        result.update(status='held', reason=str(error))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'run', 'status'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--config', required=True, help='literal path relative to the candidate root')
    parser.add_argument('--state-dir', type=Path)
    parser.add_argument('--execute', action='store_true', help='request configured inference and local edits')
    args = parser.parse_args(argv)
    try:
        if args.action == 'plan':
            result = plan_cycle(args.root, args.config)
        else:
            if args.state_dir is None:
                raise CycleError('state_directory_required')
            result = (run_cycle(args.root, args.config, args.state_dir, execute=args.execute)
                      if args.action == 'run' else status_cycle(args.root, args.config, args.state_dir))
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as error:
        result = {'schema_version': 1, 'status': 'held',
                  'reason': str(error) if isinstance(error, CycleError) else 'invalid_execution_context',
                  'receiving_verified': False, 'merge_authorized': False, 'track_completed': False}
        if args.action == 'status':
            result['candidate_verified'] = False
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] in {'ready', 'candidate_ready', 'awaiting_receiving', 'not_started'} else 2


if __name__ == '__main__':
    raise SystemExit(main())
