#!/usr/bin/env python3
"""Offline work-package validation and context; no execution or readiness mutation."""

from __future__ import annotations

import argparse
from collections import deque
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from typing import Any

MAX_FILE_BYTES = 1_048_576
MAX_CONTEXT_BYTES = 4_194_304
MAX_PACKAGES = 100
MAX_RETAINED_PACKAGES = 1000
MAX_REGISTRY_BYTES = 16 * MAX_FILE_BYTES
RESERVED = {'active', 'review', 'held'}
STATUSES = RESERVED | {'planned', 'received'}
EVIDENCE_KINDS = {'implementation', 'execution', 'acceptance', 'receiving'}
AUTHORITY = {'write_authorized': False, 'scientific_acceptance': False,
             'remote_state_verified': False, 'status_mutation': False}
PACKAGE_FIELDS = {'id', 'objective', 'status', 'milestones', 'integrator', 'branch',
                  'pull_request', 'acceptance', 'context', 'writers', 'evidence', 'exclusions'}


def _text(value: Any, limit: int = 4096) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _strings(value: Any, minimum: int = 0, maximum: int = 1000) -> bool:
    return (isinstance(value, list) and minimum <= len(value) <= maximum
            and all(_text(item) for item in value) and len(set(value)) == len(value))


def _sha(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', value) is not None


def _literal_path(value: Any, prefix: bool = False) -> str:
    if (not _text(value, 1024) or value.startswith('/') or any(c in value for c in '\\:*?[]\x00\n\r')
            or value.endswith('/') and not prefix):
        raise ValueError('invalid literal repository path')
    normalized = value[:-1] if value.endswith('/') else value
    if any(part in ('', '.', '..', '.git') for part in normalized.split('/')):
        raise ValueError('invalid literal repository path')
    return normalized


def _path(root: Path, value: str, prefix: bool = False) -> Path:
    normalized = _literal_path(value, prefix)
    base = root.resolve(strict=True)
    if not base.is_dir():
        raise ValueError('root must be a directory')
    current = base
    for part in normalized.split('/'):
        current = current / part
        if current.is_symlink():
            raise ValueError('symlinks are not permitted')
    if not current.resolve().is_relative_to(base):
        raise ValueError('path leaves repository root')
    return current


def _read(root: Path, value: str) -> bytes:
    path = _path(root, value)
    if not path.is_file():
        raise ValueError('declared file is missing or not regular')
    with path.open('rb') as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError('declared file exceeds byte budget')
    return data


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=True).encode()).hexdigest()


def _unfinished_count(packages: list[Any]) -> int:
    return sum(not isinstance(package, dict) or package.get('status') != 'received'
               for package in packages)


def _manifest_errors(manifest: Any, root: Path | None = None) -> list[str]:
    errors: list[str] = []
    if (not isinstance(manifest, dict) or set(manifest) != {'schema_version', 'repository', 'packages'}
            or type(manifest.get('schema_version')) is not int or manifest['schema_version'] != 1
            or not isinstance(manifest.get('repository'), str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', manifest['repository'])
            or not isinstance(manifest.get('packages'), list)
            or not 1 <= len(manifest['packages']) <= MAX_RETAINED_PACKAGES
            or _unfinished_count(manifest['packages']) > MAX_PACKAGES):
        return ['invalid work-package manifest shape']
    seen: dict[str, set[Any]] = {'id': set(), 'branch': set(), 'pull_request': set()}
    for index, package in enumerate(manifest['packages']):
        label = f'package[{index}]'
        if not isinstance(package, dict) or set(package) != PACKAGE_FIELDS:
            errors.append(f'{label}: invalid package fields')
            continue
        if not isinstance(package['id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', package['id']):
            errors.append(f'{label}: invalid package identifier')
        else:
            label = package['id']
        if not isinstance(package['status'], str) or package['status'] not in STATUSES:
            errors.append(f'{label}: invalid status')
        for key in ('objective', 'integrator', 'branch'):
            if not _text(package[key]):
                errors.append(f'{label}: invalid {key}')
        branch = package['branch']
        if isinstance(branch, str) and (branch.startswith(('-', '/', '.')) or branch.endswith(('/', '.', '.lock'))
                or any(part in branch for part in ('..', '//', '@{'))
                or any(part.startswith('.') or part.endswith('.lock') for part in branch.split('/'))
                or re.search(r'[\s\\~^:?*\[\]\x00-\x1f]', branch)):
            errors.append(f'{label}: invalid branch')
        pr = package['pull_request']
        if pr is not None and (type(pr) is not int or pr <= 0):
            errors.append(f'{label}: invalid pull request')
        for key in seen:
            value = package[key]
            if value is not None and isinstance(value, (str, int)):
                if value in seen[key]:
                    name = 'package' if key == 'id' else key.replace('_', ' ')
                    errors.append(f'{label}: duplicate {name}')
                seen[key].add(value)
        for key in ('milestones', 'acceptance', 'context', 'exclusions'):
            if not _strings(package[key], minimum=0 if key == 'exclusions' else 1):
                errors.append(f'{label}: invalid {key}')
        writers = package['writers']
        if not isinstance(writers, list) or not 1 <= len(writers) <= 100:
            errors.append(f'{label}: invalid writers')
        else:
            owners = set()
            for writer in writers:
                if (not isinstance(writer, dict) or set(writer) != {'owner', 'paths'}
                        or not _text(writer['owner']) or not _strings(writer['paths'], 1)):
                    errors.append(f'{label}: invalid writer')
                    continue
                if writer['owner'] in owners:
                    errors.append(f'{label}: duplicate writer')
                owners.add(writer['owner'])
                for value in writer['paths']:
                    try:
                        _path(root, value, True) if root is not None else _literal_path(value, True)
                    except (ValueError, OSError):
                        errors.append(f'{label}: unsafe writer path')
        context = package['context']
        if _strings(context, 1):
            total = 0
            for value in context:
                try:
                    if root is None:
                        _literal_path(value)
                    else:
                        total += len(_read(root, value))
                        if total > MAX_CONTEXT_BYTES:
                            break
                except (ValueError, OSError):
                    errors.append(f'{label}: invalid context file {value}')
            if total > MAX_CONTEXT_BYTES:
                errors.append(f'{label}: context exceeds byte budget')
        evidence = package['evidence']
        if not isinstance(evidence, list) or len(evidence) > 1000:
            errors.append(f'{label}: invalid evidence list')
        else:
            identities = set()
            for item in evidence:
                required = {'kind', 'path', 'sha256'}
                if (not isinstance(item, dict) or not required <= set(item) <= required | {'source_sha'}
                        or not isinstance(item['kind'], str) or item['kind'] not in EVIDENCE_KINDS
                        or not isinstance(item['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', item['sha256'])
                        or 'source_sha' in item and not _sha(item['source_sha'])):
                    errors.append(f'{label}: invalid evidence entry')
                    continue
                try:
                    _path(root, item['path']) if root is not None else _literal_path(item['path'])
                except (ValueError, OSError):
                    errors.append(f'{label}: unsafe evidence path')
                    continue
                identity = (item['kind'], item['path'])
                if identity in identities:
                    errors.append(f'{label}: duplicate evidence')
                identities.add(identity)
            if package['status'] == 'received':
                sourced_kinds = {item.get('kind') for item in evidence if isinstance(item, dict)
                                 and isinstance(item.get('kind'), str) and _sha(item.get('source_sha'))}
                if not {'acceptance', 'receiving'} <= sourced_kinds:
                    errors.append(f'{label}: received package needs source-bound acceptance and receiving evidence')
    return sorted(set(errors))


def _graph(dag: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(dag, dict) or not isinstance(dag.get('milestones'), list) or len(dag['milestones']) > 10000:
        raise ValueError('invalid milestone graph')
    graph = {}
    for item in dag['milestones']:
        if (not isinstance(item, dict) or not _text(item.get('id'), 200)
                or not _text(item.get('status'), 100) or not _strings(item.get('requires'))):
            raise ValueError('invalid milestone graph entry')
        if item['id'] in graph:
            raise ValueError('duplicate milestone identifier')
        graph[item['id']] = item
    reverse: dict[str, list[str]] = {name: [] for name in graph}
    remaining = {name: len(item['requires']) for name, item in graph.items()}
    for name, item in graph.items():
        for prerequisite in item['requires']:
            if prerequisite not in graph:
                raise ValueError(f'unknown prerequisite: {prerequisite}')
            reverse[prerequisite].append(name)
    ready = deque(sorted(name for name, degree in remaining.items() if degree == 0))
    visited = 0
    while ready:
        name = ready.popleft()
        visited += 1
        for child in reverse[name]:
            remaining[child] -= 1
            if not remaining[child]:
                ready.append(child)
    if visited != len(graph):
        raise ValueError('milestone dependency cycle')
    return graph


def _snapshot_errors(snapshot: Any, repository: str) -> list[str]:
    if snapshot is None:
        return []
    required = {'repository', 'base_sha', 'head_sha', 'open_prs'}
    if (not isinstance(snapshot, dict) or not required <= set(snapshot) <= required | {'observed_at'}
            or snapshot['repository'] != repository or not _sha(snapshot['base_sha'])
            or not _sha(snapshot['head_sha']) or not isinstance(snapshot['open_prs'], list)
            or len(snapshot['open_prs']) > 1000
            or 'observed_at' in snapshot and not _text(snapshot['observed_at'], 100)):
        return ['invalid repository snapshot']
    numbers = set()
    for pr in snapshot['open_prs']:
        keys = {'number', 'head_sha', 'base_sha', 'files'}
        if (not isinstance(pr, dict) or not keys <= set(pr) <= keys | {'package_id'}
                or type(pr['number']) is not int or pr['number'] <= 0
                or not _sha(pr['head_sha']) or not _sha(pr['base_sha'])
                or not _strings(pr['files'], maximum=10000)
                or 'package_id' in pr and not _text(pr['package_id'], 100)):
            return ['invalid pull-request snapshot']
        if pr['number'] in numbers:
            return ['duplicate pull request in snapshot']
        numbers.add(pr['number'])
        try:
            for path in pr['files']:
                _literal_path(path)
        except ValueError:
            return ['unsafe pull-request snapshot path']
    return []


def _covers(owned: str, path: str) -> bool:
    return path == owned.rstrip('/') or owned.endswith('/') and path.startswith(owned)


def _overlap(left: str, right: str) -> bool:
    return _covers(left, right.rstrip('/')) or _covers(right, left.rstrip('/'))


def check_conflicts(manifest: Any, snapshot: Any = None, changed_paths: Any = None,
                    package_id: str | None = None) -> list[str]:
    """Check declared ownership and supplied observations; never acquire a lease."""
    errors = _manifest_errors(manifest)
    if errors:
        return errors
    errors += _snapshot_errors(snapshot, manifest['repository'])
    if errors:
        return errors
    packages = manifest['packages']
    reservations = [(p, w['owner'], path) for p in packages if p['status'] in RESERVED
                    for w in p['writers'] for path in w['paths']]
    for index, (package, owner, path) in enumerate(reservations):
        for other, other_owner, other_path in reservations[index + 1:]:
            if _overlap(path, other_path):
                errors.append(f"ownership overlap: {package['id']}:{owner}:{path} and {other['id']}:{other_owner}:{other_path}")
    for pr in (snapshot or {}).get('open_prs', []):
        for package in packages:
            if package['status'] not in RESERVED:
                continue
            paths = [path for writer in package['writers'] for path in writer['paths']]
            same_pr = package['pull_request'] == pr['number']
            if same_pr and pr.get('package_id', package['id']) != package['id']:
                errors.append(f"open PR {pr['number']}: package binding mismatch")
            for changed in pr['files']:
                owned = any(_covers(path, changed) for path in paths)
                if same_pr and not owned:
                    errors.append(f"open PR {pr['number']}: unowned changed path {changed}")
                elif not same_pr and owned:
                    errors.append(f"{package['id']}: open PR {pr['number']} overlaps {changed}")
    if changed_paths is not None:
        selected = next((p for p in packages if p['id'] == package_id), None)
        if selected is None or not _strings(changed_paths, maximum=10000):
            errors.append('changed paths require a valid package and unique path list')
        else:
            for value in changed_paths:
                try:
                    _literal_path(value)
                except ValueError:
                    errors.append('unsafe changed path')
                    continue
                if not any(_covers(path, value) for writer in selected['writers'] for path in writer['paths']):
                    errors.append(f'unowned changed path: {value}')
    return sorted(set(errors))


def validate_manifest(manifest: Any, dag: Any, root: Path, snapshot: Any = None) -> list[str]:
    """Validate contracts, context files, immutable evidence and supplied conflicts."""
    root = Path(root)
    errors = _manifest_errors(manifest, root)
    try:
        graph = _graph(dag)
    except ValueError as exc:
        errors.append(str(exc))
        graph = None
    if errors:
        return sorted(set(errors))
    for package in manifest['packages']:
        for milestone in package['milestones']:
            if graph is not None and milestone not in graph:
                errors.append(f"{package['id']}: unknown milestone {milestone}")
        for item in package['evidence']:
            try:
                if hashlib.sha256(_read(root, item['path'])).hexdigest() != item['sha256']:
                    errors.append(f"{package['id']}: evidence digest mismatch {item['path']}")
            except (ValueError, OSError):
                errors.append(f"{package['id']}: evidence missing or unreadable {item['path']}")
    return sorted(set(errors + check_conflicts(manifest, snapshot)))


def ready_milestones(dag: Any) -> list[str]:
    """Dependency readiness only; conditional/external/scientific gates are not cleared."""
    graph = _graph(dag)
    return sorted(name for name, item in graph.items()
                  if item['status'] in {'planned', 'pending', 'in_progress'}
                  and all(graph[dependency]['status'] == 'complete' for dependency in item['requires']))


def _snapshot_report(snapshot: Any) -> dict[str, Any]:
    observation = deepcopy(snapshot)
    if observation is not None:
        observation['open_prs'].sort(key=lambda item: item['number'])
        for pr in observation['open_prs']:
            pr['files'].sort()
    return {'status': 'supplied_unverified' if snapshot is not None else 'not_supplied',
            'freshness': 'unknown', 'observation': observation}


def resolve_context(manifest: Any, dag: Any, root: Path, package_id: str,
                    snapshot: Any = None) -> dict[str, Any]:
    """Produce a bounded packet of declared paths/hashes and relevant DAG ancestors."""
    errors = validate_manifest(manifest, dag, root, snapshot)
    if errors:
        raise ValueError('; '.join(errors))
    package = next((p for p in manifest['packages'] if p['id'] == package_id), None)
    if package is None:
        raise ValueError('unknown work package')
    graph = _graph(dag)
    ancestors: set[str] = set()
    pending = list(package['milestones'])
    while pending:
        name = pending.pop()
        if name not in ancestors:
            ancestors.add(name)
            pending.extend(graph[name]['requires'])
    context = []
    for path in sorted(package['context']):
        data = _read(Path(root), path)
        context.append({'path': path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    return {'schema_version': 1, 'repository': manifest['repository'], 'package': deepcopy(package),
            'input_digests': {'manifest_sha256': _digest(manifest), 'dag_sha256': _digest(dag)},
            'milestones': [deepcopy(graph[name]) for name in sorted(ancestors)],
            'dependency_ready': [name for name in ready_milestones(dag) if name in package['milestones']],
            'context': context, 'context_bytes': sum(row['bytes'] for row in context),
            'snapshot': _snapshot_report(snapshot), 'authority': dict(AUTHORITY)}


def reconcile_evidence(manifest: Any, root: Path, package_id: str | None = None,
                       snapshot: Any = None) -> dict[str, Any]:
    """Report immutable evidence integrity and declared source; make no status transition."""
    errors = _manifest_errors(manifest)
    if not errors:
        errors += _snapshot_errors(snapshot, manifest['repository'])
    if errors:
        raise ValueError('; '.join(errors))
    packages = [p for p in manifest['packages'] if package_id is None or p['id'] == package_id]
    if not packages:
        raise ValueError('unknown work package')
    rows = []
    for package in sorted(packages, key=lambda p: p['id']):
        for item in sorted(package['evidence'], key=lambda e: (e['kind'], e['path'])):
            path = _path(Path(root), item['path'])
            observed = None
            if not path.exists():
                integrity = 'missing'
            else:
                observed = hashlib.sha256(_read(Path(root), item['path'])).hexdigest()
                integrity = 'match' if observed == item['sha256'] else 'mismatch'
            binding = 'unknown'
            if snapshot is not None and 'source_sha' in item:
                binding = ('matches_snapshot_declaration' if item['source_sha'] == snapshot['head_sha']
                           else 'different_source')
            rows.append({'package_id': package['id'], **item, 'observed_sha256': observed,
                         'integrity': integrity, 'source_binding': binding})
    return {'schema_version': 1, 'repository': manifest['repository'], 'evidence': rows,
            'snapshot': _snapshot_report(snapshot), 'authority': dict(AUTHORITY),
            'proposed_status_transitions': [], 'meaning': 'integrity observations; acceptance remains external'}


def load_manifest(root: Path, manifest_path: str) -> dict[str, Any]:
    """Load a monolithic manifest or assemble one from a directory of package files."""
    raw = json.loads(_read(root, manifest_path))
    if not isinstance(raw, dict) or 'packages_dir' not in raw:
        return raw
    if (set(raw) != {'schema_version', 'repository', 'packages_dir'}
            or type(raw.get('schema_version')) is not int or raw['schema_version'] != 1
            or not isinstance(raw.get('repository'), str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', raw['repository'])):
        raise ValueError('invalid work-package manifest shape')
    normalized_dir = _literal_path(raw['packages_dir'])
    directory = _path(root, normalized_dir)
    if not directory.is_dir():
        raise ValueError('work-package directory is missing or not a directory')
    entries = sorted(directory.iterdir(), key=lambda p: p.name)
    if not 1 <= len(entries) <= MAX_RETAINED_PACKAGES:
        raise ValueError('invalid work-package manifest shape')
    packages: list[Any] = []
    total_bytes = 0
    for entry in entries:
        if entry.is_symlink() or not entry.is_file() or entry.suffix != '.json':
            raise ValueError('invalid work-package directory entry')
        data = _read(root, f'{normalized_dir}/{entry.name}')
        total_bytes += len(data)
        if total_bytes > MAX_REGISTRY_BYTES:
            raise ValueError('work-package registry exceeds byte budget')
        package = json.loads(data)
        if not isinstance(package, dict) or package.get('id') != entry.stem:
            raise ValueError(f'package filename mismatch: {entry.name}')
        packages.append(package)
    if _unfinished_count(packages) > MAX_PACKAGES:
        raise ValueError('invalid work-package manifest shape')
    return {
        'schema_version': raw['schema_version'],
        'repository': raw['repository'],
        'packages': packages,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('validate', 'context', 'ready', 'conflicts', 'reconcile'))
    parser.add_argument('package_id', nargs='?', help='Package ID for context or reconciliation')
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--manifest', required=True, help='Literal path relative to root')
    parser.add_argument('--dag', required=True, help='Literal path relative to root')
    parser.add_argument('--snapshot', help='Optional explicit local observation; no live fetch')
    parser.add_argument('--package')
    parser.add_argument('--changed-path', action='append')
    args = parser.parse_args(argv)
    try:
        if args.package_id and args.package and args.package_id != args.package:
            raise ValueError('conflicting package arguments')
        package_id = args.package_id or args.package
        manifest = load_manifest(args.root, args.manifest)
        dag = json.loads(_read(args.root, args.dag))
        snapshot = json.loads(_read(args.root, args.snapshot)) if args.snapshot else None
        errors = validate_manifest(manifest, dag, args.root, snapshot)
        if args.command == 'reconcile':
            report = reconcile_evidence(manifest, args.root, package_id, snapshot)
            report['errors'] = errors
        elif errors:
            report = {'errors': errors}
        elif args.command == 'context':
            report = resolve_context(manifest, dag, args.root, package_id, snapshot)
        elif args.command == 'ready':
            report = {'dependency_ready': ready_milestones(dag), 'authority': dict(AUTHORITY)}
        else:
            errors += check_conflicts(manifest, snapshot, args.changed_path, package_id)
            report = {'errors': sorted(set(errors)), 'authority': dict(AUTHORITY)}
        print(json.dumps(report, sort_keys=True, indent=2))
        integrity_failure = any(row['integrity'] != 'match' for row in report.get('evidence', []))
        return 1 if report.get('errors') or integrity_failure else 0
    except (ValueError, OSError) as exc:
        print(json.dumps({'errors': [str(exc)]}, sort_keys=True))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
