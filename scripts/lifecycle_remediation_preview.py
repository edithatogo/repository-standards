"""Opt-in private preview joining F01 evidence, lifecycle advice and F03 planning.

The caller supplies independently authenticated input digests and approval/lineage
records; this module checks binding and freshness, not authenticity or authority.
The existing name-only audit cannot qualify without independently bound IDs and
heads. No provider access, file writes, workflow activation or security bypass.
"""
from datetime import datetime, timedelta
import hashlib
import re

from estate_evidence import (SOURCE_REPOSITORY, canonical, stamp, validate_snapshot)
from plan_managed_remediation import MAX_AUDIT_BYTES, MAX_REPOSITORIES, PlanError, plan
from repository_lifecycle_admission import assess


SCOPE = 'credential_accessible_owned_including_forks_archived_disabled'


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def _bound(value, expected):
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected):
        raise PlanError('invalid_lifecycle_digest')
    raw = canonical(value)
    if len(raw) > MAX_AUDIT_BYTES or hashlib.sha256(raw).hexdigest() != expected:
        raise PlanError('lifecycle_digest_mismatch_or_budget')


def _indexed(rows, key):
    if not isinstance(rows, list) or len(rows) > MAX_REPOSITORIES:
        raise PlanError('invalid_lifecycle_rows')
    result = {}
    for row in rows:
        rid = key(row)
        if not _id(rid) or rid in result:
            raise PlanError('duplicate_or_invalid_lifecycle_id')
        result[rid] = row
    return result


def _advice(row, estate, binding, generated, now):
    """Return a bounded disposition, never infer lineage from a fork flag."""
    try:
        metadata = estate['repository']
        rid = row['repository_id']
        head = row['source_sha']
        if (not _id(rid) or not _sha(head) or metadata['id'] != rid
                or metadata['full_name'] != row['repository']
                or estate['source_sha'] != head or estate['head_stable'] is not True
                or estate['empty'] is not False or binding['source_sha'] != head):
            return 'hold'
        if not isinstance(binding['observation'], dict) or not isinstance(binding['approved'], dict):
            return 'hold'
        live = dict(binding['observation'])
        approved = dict(binding['approved'])
        if (not _id(live.get('repository_id')) or live['repository_id'] != rid
                or not _id(approved.get('repository_id')) or approved['repository_id'] != rid
                or any(type(metadata[k]) is not bool or live.get(k) is not metadata[k]
                       for k in ('archived', 'disabled', 'fork'))
                or type(metadata['private']) is not bool
                or live.get('visibility') != ('private' if metadata['private'] else 'public')):
            return 'hold'
        live['observed_at'] = stamp(live['observed_at'])
        approved['review_after'] = stamp(approved['review_after'])
        if not generated <= live['observed_at'] <= now:
            return 'hold'
        return assess(live, approved, now=now).disposition
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
        return 'hold'


def preview(audit, snapshot, bindings, *, expected_snapshot_sha256,
            expected_audit_sha256, expected_bindings_sha256, now, limit=25):
    """Restrict routine proposals before the existing planner; private return value.

    All three JSON-native inputs and expected digests must come from the caller's
    independent trust boundary. No authenticity, completeness beyond the declared
    scope, or live enforcement claim follows from matching digests. Old audit
    rows without explicit IDs and heads are held; never join by name alone.
    """
    try:
        if not isinstance(now, datetime) or now.utcoffset() is None:
            raise PlanError('invalid_lifecycle_time')
        _bound(audit, expected_audit_sha256)
        _bound(snapshot, expected_snapshot_sha256)
        _bound(bindings, expected_bindings_sha256)
        plan(audit, limit)  # Validate the full original batch before filtering.
        generated = stamp(snapshot['generated_at'])
        audit_at = stamp(audit['generated_at'])
        if (type(snapshot['schema_version']) is not int or snapshot['schema_version'] != 1
                or snapshot['source_repository'] != SOURCE_REPOSITORY or not _id(snapshot['source_run_id'])
                or snapshot['scope'] != SCOPE or snapshot['assurance'] != 'not_certified'
                or snapshot['discovery']['source'] not in ('authenticated_owned', 'installation_accessible_owned')
                or snapshot['discovery']['complete'] is not True or snapshot['discovery']['problems'] != []
                or not generated <= now < stamp(snapshot['expires_at'])
                or not now - timedelta(days=1) <= audit_at <= now):
            raise PlanError('invalid_lifecycle_snapshot_scope_or_time')
        inventory = _indexed(snapshot['repositories'], lambda row: row['repository']['id'])
        names = set()
        for row in inventory.values():
            name = row['repository']['full_name']
            if not isinstance(name, str) or not name or name.casefold() in names:
                raise PlanError('duplicate_or_invalid_lifecycle_name')
            names.add(name.casefold())
        if not inventory:
            raise PlanError('empty_lifecycle_inventory')
        validate_snapshot(snapshot, now)
        if (bindings['snapshot_sha256'] != expected_snapshot_sha256
                or bindings['audit_sha256'] != expected_audit_sha256):
            raise PlanError('unbound_lifecycle_records')
        by_id = _indexed(bindings['records'], lambda row: row['repository_id'])
        if not by_id.keys() <= inventory.keys():
            raise PlanError('unknown_lifecycle_binding')
        # Do not let repeated IDs pass under multiple names, even when held.
        _indexed([r for r in audit['repositories'] if _id(r.get('repository_id'))],
                 lambda row: row['repository_id'])
        eligible = []
        held = restricted = 0
        for row in audit['repositories']:
            rid = row.get('repository_id')
            decision = _advice(row, inventory.get(rid), by_id.get(rid), generated, now) if _id(rid) else 'hold'
            if decision == 'eligible_for_review':
                eligible.append(row)
            elif decision == 'restrict':
                restricted += 1
            else:
                held += 1
        result = plan({'repository_count': len(eligible), 'repositories': eligible}, limit)
        result['repository_count'] = len(audit['repositories'])
        result['held_repository_count'] += held + restricted
        result['lifecycle_preview'] = dict(held=held, restricted=restricted,
                                           passed_to_planner=len(eligible))
        result['model_authorized'] = False
        result['security_exemption'] = False
        return result
    except PlanError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        raise PlanError('invalid_lifecycle_preview_input') from None
