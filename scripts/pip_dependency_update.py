"""Compare a bounded subset of pip hash-locked requirements, without resolving or installing."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
MAX_PACKAGES = 2000
MAX_HASHES = 20000
PIN = re.compile(r'([A-Za-z0-9](?:[A-Za-z0-9_.-]{0,99}[A-Za-z0-9])?)==([0-9][A-Za-z0-9.!+_-]{0,63})')
HASH = re.compile(r'--hash=sha256:([0-9a-f]{64})')
NUMERIC = re.compile(r'(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){1,2}')
KINDS = ('patch_component', 'minor_component', 'major_component', 'downgrade', 'other')


class LockReviewError(ValueError):
    """Fixed reason without requirement contents."""


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def parse_lock(raw):
    """Strict subset: exact pins and SHA-256 alternatives, no pip options or includes."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise LockReviewError('lock_budget')
    if re.search(rb'[^\x09\x0a\x0d\x20-\x7e]', raw) or b'\r' in raw.replace(b'\r\n', b''):
        raise LockReviewError('unsupported_encoding')
    rows, pending, total = {}, '', 0
    owners = {}
    for physical in raw.decode('ascii').splitlines():
        line = physical.strip(' \t')
        if not line or line.startswith('#'):
            if pending or '\\' in line:
                raise LockReviewError('unsupported_continuation')
            continue
        if pending and not physical.startswith((' ', '\t')):
            raise LockReviewError('unsupported_continuation')
        if physical.endswith((' \\', '\t\\')):
            segment = line[:-1].strip(' \t')
            if not segment or '\\' in segment:
                raise LockReviewError('unsupported_continuation')
            pending += segment + ' '
            continue
        if '\\' in line:
            raise LockReviewError('unsupported_continuation')
        tokens = (pending + line).split()
        pending = ''
        match = PIN.fullmatch(tokens[0])
        if not match or len(tokens) < 2:
            raise LockReviewError('unsupported_requirement')
        name = re.sub(r'[-_.]+', '-', match[1]).lower()
        version = match[2]
        hashes = set()
        for token in tokens[1:]:
            digest = HASH.fullmatch(token)
            if not digest or digest[1] in hashes:
                raise LockReviewError('invalid_hash_option')
            if owners.setdefault(digest[1], (name, version)) != (name, version):
                raise LockReviewError('ambiguous_digest_identity')
            hashes.add(digest[1])
            total += 1
            if total > MAX_HASHES:
                raise LockReviewError('hash_budget')
        if name in rows or len(rows) >= MAX_PACKAGES:
            raise LockReviewError('duplicate_or_excess_package')
        rows[name] = (version, frozenset(hashes))
    if pending or not rows:
        raise LockReviewError('incomplete_lock')
    return rows


def _kind(a, b):
    # Numeric release-component labels only; Python versions need not be SemVer.
    if not NUMERIC.fullmatch(a) or not NUMERIC.fullmatch(b):
        return 'other'
    x, y = (tuple(map(int, s.split('.'))) for s in (a, b))
    if len(x) != len(y) or x == y:
        return 'other'
    if y < x:
        return 'downgrade'
    return 'major_component' if x[0] != y[0] else 'minor_component' if x[1] != y[1] else 'patch_component'


def inspect(before, after, *, before_blob, after_blob):
    for raw, expected in ((before, before_blob), (after, after_blob)):
        if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES
                or not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{40}', expected)
                or blob(raw) != expected):
            raise LockReviewError('unverified_file_bytes')
    a, b = parse_lock(before), parse_lock(after)
    added, removed = b.keys()-a.keys(), a.keys()-b.keys()
    counts, holds, same_version = Counter(), set(), 0
    if any(not NUMERIC.fullmatch(version) for rows in (a, b) for version, _ in rows.values()):
        holds.add('non_numeric_version_present')
    if added or removed:
        holds.add('package_set_change')
    for name in a.keys() & b.keys():
        x, y = a[name], b[name]
        if x[0] == y[0]:
            same_version += x[1] != y[1]
        else:
            counts[_kind(x[0], y[0])] += 1
            if x[0].startswith('0.') or y[0].startswith('0.'):
                holds.add('zero_major_change')
    if same_version:
        holds.add('same_version_hash_change')
    for kind in ('major_component', 'downgrade', 'other'):
        if counts[kind]:
            holds.add(kind+'_change')
    def identities(rows):
        return {h: (n, version) for n, (version, hashes) in rows.items() for h in hashes}
    old_hashes, new_hashes = identities(a), identities(b)
    if any(old_hashes[h] != new_hashes[h] for h in old_hashes.keys() & new_hashes.keys()):
        holds.add('digest_reassigned')
    if a == b:
        holds.add('no_dependency_change')
    return {'schema_version': 1, 'mode': 'plan_only', 'kind': 'pip_hash_lock',
            'before_blob': before_blob, 'after_blob': after_blob, 'supplied_blob_bytes_match': True,
            'before_packages': len(a), 'after_packages': len(b), 'added_packages': len(added),
            'removed_packages': len(removed), 'version_changes': {k: counts[k] for k in KINDS},
            'version_change_count': sum(counts.values()), 'same_version_hash_changes': same_version,
            'hashes_added': len(new_hashes.keys()-old_hashes.keys()),
            'hashes_removed': len(old_hashes.keys()-new_hashes.keys()), 'holds': sorted(holds),
            'disposition': 'hold' if holds else 'inspect_dependency_delta',
            'source_provenance_verified': False, 'resolution_verified': False,
            'compatibility_verified': False, 'automerge_eligible': False, 'write_authorized': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ('before', 'after'):
        parser.add_argument('--'+side, type=Path, required=True)
        parser.add_argument('--'+side+'-blob', required=True)
    args = parser.parse_args()
    try:
        def read(path):
            with path.open('rb') as stream:
                return stream.read(MAX_BYTES + 1)
        print(json.dumps(inspect(read(args.before), read(args.after), before_blob=args.before_blob,
                                 after_blob=args.after_blob), sort_keys=True, indent=2))
        return 0
    except (LockReviewError, OSError):
        print(json.dumps({'status': 'held_invalid_input', 'automerge_eligible': False, 'write_authorized': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
