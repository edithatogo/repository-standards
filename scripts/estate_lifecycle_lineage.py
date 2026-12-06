"""One explicitly selected F01 lineage observation; no approval or authority.

Use the existing bounded estate_evidence API transport. The caller independently
qualifies the snapshot schema, provenance, expected digest and credential scope.
Metadata and ref reads bracket a non-atomic observation window; no historic
ownership is inferred from the current non-fork flag. Results are private.
"""
from datetime import UTC, datetime
import hashlib
import re
from urllib.parse import quote

from estate_evidence import EvidenceError, SOURCE_REPOSITORY, canonical, stamp, validate_snapshot

MAX_ROWS = 10_000
MAX_BYTES = 16 * 1024 * 1024
SCOPE = 'credential_accessible_owned_including_forks_archived_disabled'
NAME = re.compile(r'[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}')


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{' + str(length) + '}', value) is not None


def _clock(clock):
    value = clock()
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise EvidenceError('invalid_lineage_time')
    return value.astimezone(UTC)


def _digest_matches(snapshot, expected):
    if not _hex(expected, 64):
        return False
    raw = canonical(snapshot)
    return len(raw) <= MAX_BYTES and hashlib.sha256(raw).hexdigest() == expected


def _target(snapshot, repository_id, owner, expected, now):
    if (not _id(repository_id) or not isinstance(owner, str)
            or re.fullmatch(r'[A-Za-z0-9-]{1,100}', owner) is None
            or not _digest_matches(snapshot, expected)
            or type(snapshot['schema_version']) is not int or snapshot['schema_version'] != 1
            or snapshot['source_repository'] != SOURCE_REPOSITORY
            or not _id(snapshot['source_run_id']) or snapshot['scope'] != SCOPE
            or snapshot['assurance'] != 'not_certified'
            or snapshot['discovery']['source'] not in ('authenticated_owned', 'installation_accessible_owned')
            or snapshot['discovery']['complete'] is not True or snapshot['discovery']['problems'] != []
            or not stamp(snapshot['generated_at']) <= now < stamp(snapshot['expires_at'])):
        raise EvidenceError('invalid_lineage_snapshot')
    rows = snapshot['repositories']
    if not isinstance(rows, list) or not 0 < len(rows) <= MAX_ROWS:
        raise EvidenceError('invalid_lineage_inventory')
    ids, names, selected = set(), set(), None
    for row in rows:
        meta = row['repository']
        rid, name = meta['id'], meta['full_name']
        if (not _id(rid) or rid in ids or not isinstance(name, str)
                or name.partition('/')[0].casefold() != owner.casefold()
                or name.casefold() in names):
            raise EvidenceError('invalid_lineage_inventory')
        ids.add(rid)
        names.add(name.casefold())
        if rid == repository_id:
            selected = row
    if selected is None:
        raise EvidenceError('unknown_lineage_target')
    validate_snapshot(snapshot, now)
    return selected


def _read(api, path):
    reply = api.get(path)
    if (type(reply.status) is not int or reply.status != 200 or reply.reason is not None
            or reply.more is not False or not isinstance(reply.value, dict)
            or 'errors' in reply.value):
        raise EvidenceError('lineage_read_unavailable')
    return reply.value


def _identity(meta, expected, owner):
    rid = expected['id']
    if (not _id(meta.get('id')) or meta['id'] != rid
            or meta.get('full_name') != expected['full_name']
            or meta['owner']['login'].casefold() != owner.casefold()
            or meta.get('default_branch') != expected['default_branch']
            or any(type(expected.get(key)) is not bool or meta.get(key) is not expected[key]
                   for key in ('private', 'fork', 'archived', 'disabled'))
            or meta.get('visibility') != ('private' if expected['private'] else 'public')):
        raise EvidenceError('lineage_metadata_mismatch')
    parent, source = meta.get('parent'), meta.get('source')
    if expected['fork']:
        if not isinstance(parent, dict) or not _id(parent.get('id')) or parent['id'] == rid:
            raise EvidenceError('lineage_parent_unknown')
        if source is not None and (not isinstance(source, dict) or not _id(source.get('id')) or source['id'] == rid):
            raise EvidenceError('lineage_root_unknown')
        return parent['id'], source['id'] if source is not None else None
    if parent is not None or source is not None:
        raise EvidenceError('lineage_metadata_mismatch')
    # This is an observation of current topology, not original lineage.
    return None, None


def _head(ref, branch, expected):
    if (ref.get('ref') != 'refs/heads/' + branch or ref['object'].get('type') != 'commit'
            or ref['object'].get('sha') != expected):
        raise EvidenceError('lineage_head_mismatch')


def observe_lineage(api, snapshot, *, repository_id, owner, expected_snapshot_sha256,
                    clock=lambda: datetime.now(UTC)):
    """At most four GET calls for a selected ID, using the existing API budget.

    Invalid snapshot context rejects before any read. Unavailable, conflicting,
    changed or unsupported observations hold, without raw provider content. The
    internal visibility case is held because F01 v1 cannot distinguish it.
    No caller, publication path, owner decision or writer is introduced here.
    """
    try:
        started = _clock(clock)
        row = _target(snapshot, repository_id, owner, expected_snapshot_sha256, started)
    except EvidenceError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError):
        raise EvidenceError('invalid_lineage_snapshot') from None
    result = dict(state='held', repository_id=repository_id, snapshot_sha256=expected_snapshot_sha256,
                  write_authorized=False, model_authorized=False, security_exemption=False,
                  snapshot_verified=False)
    meta = row['repository']
    name, branch, head = meta['full_name'], meta.get('default_branch'), row.get('source_sha')
    if (not NAME.fullmatch(name) or any(part in ('.', '..') for part in name.split('/'))
            or not isinstance(branch, str) or not 0 < len(branch) <= 255
            or any(ord(char) < 33 or ord(char) == 127 for char in branch)
            or any(part in ('', '.', '..') for part in branch.split('/'))
            or row.get('head_stable') is not True or row.get('empty') is not False
            or not _hex(head, 40) or meta.get('archived') is not False or meta.get('disabled') is not False):
        return dict(result, reason='lineage_target_unqualified')
    root = '/repos/' + name
    ref_path = root + '/git/ref/heads/' + quote(branch, safe='')
    try:
        first = _identity(_read(api, root), meta, owner)
        _head(_read(api, ref_path), branch, head)
        _head(_read(api, ref_path), branch, head)
        last = _identity(_read(api, root), meta, owner)
        finished = _clock(clock)
        if (first != last or not started <= finished < stamp(snapshot['expires_at'])
                or not _digest_matches(snapshot, expected_snapshot_sha256)):
            raise EvidenceError('lineage_observation_changed')
    except (EvidenceError, OSError, KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError):
        return dict(result, reason='lineage_unavailable_or_changed')
    return dict(result, state='observed', reason='lineage_metadata_and_head_observed', source_sha=head,
                completed_at=finished.isoformat(),
                observation=dict(repository_id=repository_id, upstream_id=first[0],
                                 fork=meta['fork'], visibility='private' if meta['private'] else 'public',
                                 archived=meta['archived'], disabled=meta['disabled'],
                                 observed_at=started.isoformat()))
