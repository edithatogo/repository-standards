"""Aggregate registry scope from discovery and already-resolved identity matches.

This module performs no discovery, enrollment, policy conversion, or I/O. Counts
describe the observed inventory; incomplete discovery and name/alias matches
retain their original limitations. Neither names nor repository IDs are returned.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


SCOPES = ('active_nonfork', 'active_fork', 'archived', 'disabled')
REGISTRATION = ('registered', 'unregistered')
VISIBILITY = ('public', 'private')
BINDINGS = ('stable_id', 'name_or_alias')
COUNT_FIELDS = ('observed_total', 'eligible_total', 'matched_total',
                'unregistered_total', 'known_unavailable', 'duplicate_registry_entries')
SCOPE_FIELDS = (*COUNT_FIELDS, 'discovery_complete', 'visibility_totals',
                'by_scope', 'identity_binding')
RECONCILIATION_COUNTS = ('matched', 'unregistered', 'known_unavailable',
                         'duplicate_registry_entries')
NAME = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')


class RegistryReconciliationError(ValueError):
    """An invalid observation or aggregate, reported with a fixed safe code."""


def _count(value: Any, code: str = 'invalid_scope_count') -> int:
    if type(value) is not int or value < 0:
        raise RegistryReconciliationError(code)
    return value


def _positive_id(value: Any) -> bool:
    return type(value) is int and value > 0


def _name(value: Any) -> bool:
    return isinstance(value, str) and NAME.fullmatch(value) is not None


def _exact_keys(value: Any, keys: tuple[str, ...]) -> None:
    if not isinstance(value, Mapping) or set(value) != set(keys):
        raise RegistryReconciliationError('invalid_scope_shape')


def validate_scope_classification(
    value: Any,
    *,
    observed_total: int | None = None,
    eligible_total: int | None = None,
    matched_total: int | None = None,
    unregistered_total: int | None = None,
    private_total: int | None = None,
    discovery_complete: bool | None = None,
    known_unavailable: int | None = None,
    duplicate_registry_entries: int | None = None,
) -> None:
    """Check exact public shape, every partition, and optional external bindings.

    A valid aggregate is internally consistent, not proof of complete discovery
    or correct source identities. Callers holding private observations must also
    recompute and compare the classification before publishing it.
    """
    _exact_keys(value, SCOPE_FIELDS)
    if type(value['discovery_complete']) is not bool:
        raise RegistryReconciliationError('invalid_scope_complete')
    for key in COUNT_FIELDS:
        _count(value[key])

    _exact_keys(value['visibility_totals'], VISIBILITY)
    _exact_keys(value['identity_binding'], BINDINGS)
    for key in VISIBILITY:
        _count(value['visibility_totals'][key])
    for key in BINDINGS:
        _count(value['identity_binding'][key])

    _exact_keys(value['by_scope'], SCOPES)
    scope_totals = {scope: 0 for scope in SCOPES}
    registration_totals = {state: 0 for state in REGISTRATION}
    visibility_totals = {visibility: 0 for visibility in VISIBILITY}
    for scope in SCOPES:
        _exact_keys(value['by_scope'][scope], REGISTRATION)
        for state in REGISTRATION:
            cell = value['by_scope'][scope][state]
            _exact_keys(cell, VISIBILITY)
            for visibility in VISIBILITY:
                number = _count(cell[visibility])
                scope_totals[scope] += number
                registration_totals[state] += number
                visibility_totals[visibility] += number

    if (sum(scope_totals.values()) != value['observed_total']
            or scope_totals['active_nonfork'] != value['eligible_total']
            or registration_totals['registered'] != value['matched_total']
            or registration_totals['unregistered'] != value['unregistered_total']
            or value['matched_total'] + value['unregistered_total'] != value['observed_total']
            or visibility_totals != value['visibility_totals']
            or sum(value['visibility_totals'].values()) != value['observed_total']
            or sum(value['identity_binding'].values()) != value['matched_total']):
        raise RegistryReconciliationError('invalid_scope_partition')

    expected_counts = {
        'observed_total': observed_total,
        'eligible_total': eligible_total,
        'matched_total': matched_total,
        'unregistered_total': unregistered_total,
        'known_unavailable': known_unavailable,
        'duplicate_registry_entries': duplicate_registry_entries,
    }
    for key, expected in expected_counts.items():
        if expected is not None:
            if _count(expected, 'invalid_scope_binding') != value[key]:
                raise RegistryReconciliationError('invalid_scope_binding')
    if private_total is not None:
        if _count(private_total, 'invalid_scope_binding') != visibility_totals['private']:
            raise RegistryReconciliationError('invalid_scope_binding')
    if discovery_complete is not None:
        if (type(discovery_complete) is not bool
                or discovery_complete != value['discovery_complete']):
            raise RegistryReconciliationError('invalid_scope_binding')


def classify_registry_reconciliation(
    discovery: Mapping[str, Any], reconciliation: Mapping[str, Any]
) -> dict[str, Any]:
    """Classify the validated inventory and in-memory ID-to-registry-entry map.

    The map must come from the existing reconciliation before its entries are
    removed. An absent historical repository_id remains a name/alias match; a
    present invalid or conflicting ID is rejected instead of being downgraded.
    Disabled repositories take precedence over archived repositories, which take
    precedence over active forks. The remaining scope is active non-forks.
    """
    if not isinstance(discovery, Mapping) or not isinstance(reconciliation, Mapping):
        raise RegistryReconciliationError('invalid_reconciliation_input')
    rows = discovery.get('repositories')
    complete = discovery.get('complete')
    if not isinstance(rows, list) or type(complete) is not bool:
        raise RegistryReconciliationError('invalid_discovery')
    entries = reconciliation.get('entries')
    counts = reconciliation.get('counts')
    unavailable = reconciliation.get('unavailable', [])
    if (not isinstance(entries, Mapping) or not isinstance(counts, Mapping)
            or not isinstance(unavailable, list)):
        raise RegistryReconciliationError('invalid_reconciliation_input')
    recorded = {key: _count(counts.get(key), 'invalid_reconciliation_counts')
                for key in RECONCILIATION_COUNTS}
    if len(unavailable) != recorded['known_unavailable']:
        raise RegistryReconciliationError('invalid_reconciliation_counts')

    by_id: dict[int, Mapping[str, Any]] = {}
    by_name: dict[str, int] = {}
    for row in rows:
        if (not isinstance(row, Mapping) or not _positive_id(row.get('id'))
                or not _name(row.get('full_name'))
                or any(type(row.get(flag)) is not bool
                       for flag in ('private', 'fork', 'archived', 'disabled'))):
            raise RegistryReconciliationError('invalid_repository_observation')
        repo_id = row['id']
        name = row['full_name'].casefold()
        if repo_id in by_id:
            raise RegistryReconciliationError('duplicate_repository_id')
        if name in by_name:
            raise RegistryReconciliationError('duplicate_repository_name')
        by_id[repo_id] = row
        by_name[name] = repo_id

    identity_binding = {binding: 0 for binding in BINDINGS}
    registry_names: set[str] = set()
    for repo_id, entry in entries.items():
        if (not _positive_id(repo_id) or repo_id not in by_id
                or not isinstance(entry, Mapping) or not _name(entry.get('repository'))):
            raise RegistryReconciliationError('invalid_registry_match')
        name = entry['repository'].casefold()
        if name in registry_names:
            raise RegistryReconciliationError('duplicate_registry_identity')
        registry_names.add(name)
        binding = 'name_or_alias'
        if 'repository_id' in entry:
            if not _positive_id(entry['repository_id']) or entry['repository_id'] != repo_id:
                raise RegistryReconciliationError('conflicting_registry_identity')
            binding = 'stable_id'
        elif name in by_name and by_name[name] != repo_id:
            raise RegistryReconciliationError('conflicting_registry_identity')
        identity_binding[binding] += 1

    if (recorded['matched'] != len(entries)
            or recorded['unregistered'] != len(rows) - len(entries)):
        raise RegistryReconciliationError('invalid_reconciliation_counts')

    by_scope = {scope: {state: {visibility: 0 for visibility in VISIBILITY}
                        for state in REGISTRATION} for scope in SCOPES}
    visibility_totals = {visibility: 0 for visibility in VISIBILITY}
    for repo_id, row in by_id.items():
        if row['disabled']:
            scope = 'disabled'
        elif row['archived']:
            scope = 'archived'
        elif row['fork']:
            scope = 'active_fork'
        else:
            scope = 'active_nonfork'
        state = 'registered' if repo_id in entries else 'unregistered'
        visibility = 'private' if row['private'] else 'public'
        by_scope[scope][state][visibility] += 1
        visibility_totals[visibility] += 1

    result = {
        'discovery_complete': complete,
        'observed_total': len(rows),
        'eligible_total': sum(sum(cell.values()) for cell in by_scope['active_nonfork'].values()),
        'matched_total': len(entries),
        'unregistered_total': len(rows) - len(entries),
        'visibility_totals': visibility_totals,
        'known_unavailable': recorded['known_unavailable'],
        'duplicate_registry_entries': recorded['duplicate_registry_entries'],
        'by_scope': by_scope,
        'identity_binding': identity_binding,
    }
    validate_scope_classification(result)
    return result
