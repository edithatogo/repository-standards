"""Compare exact Cargo file bytes for dependency review, never authorize integration."""

import argparse
import copy
import hashlib
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

from cargo_lock_sbom import CRATES_IO, generate


MAX_BYTES = 2 * 1024 * 1024
MAX_PACKAGES = 2000
MAX_EDGES = 20000
MAX_DECLARATIONS = 2000
SECTIONS = ('dependencies', 'dev-dependencies', 'build-dependencies')
KINDS = ('patch', 'minor', 'major', 'zero_major', 'downgrade', 'constraint_change', 'other')
VERSION = re.compile(r'([=~^]?)(0|[1-9][0-9]{0,8})(?:\.(0|[1-9][0-9]{0,8}))?(?:\.(0|[1-9][0-9]{0,8}))?')


class UpdateError(ValueError):
    """Fixed diagnostic; never raw package metadata."""


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def _decode(raw, expected):
    if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES
            or not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{40}', expected)
            or blob(raw) != expected):
        raise UpdateError('unverified_file_bytes')
    try:
        return tomllib.loads(raw.decode('utf-8'))
    except (ValueError, RecursionError):
        raise UpdateError('invalid_toml') from None


def _same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _kind(old, new, *, resolved=False):
    a, b = VERSION.fullmatch(old), VERSION.fullmatch(new)
    if not a or not b:
        return 'other'
    if a[1] != b[1] or sum(v is not None for v in a.groups()[1:]) != sum(v is not None for v in b.groups()[1:]):
        return 'constraint_change'
    if resolved and (a[1] or b[1] or a[4] is None or b[4] is None):
        return 'other'
    x, y = (tuple(int(v or 0) for v in m.groups()[1:]) for m in (a, b))
    if y < x:
        return 'downgrade'
    if y == x:
        return 'constraint_change'
    if x[0] != y[0]:
        return 'major'
    if x[0] == 0:
        return 'zero_major'
    return 'minor' if x[1] != y[1] else 'patch'


def _version_holds(counts, holds):
    for kind, reason in {'major': 'major_version_change', 'zero_major': 'zero_major_version_change',
                         'downgrade': 'downgrade', 'constraint_change': 'constraint_change',
                         'other': 'unsupported_version_change'}.items():
        if counts[kind]:
            holds.add(reason)


def _result(kind, before_blob, after_blob, counts, holds, **details):
    _version_holds(counts, holds)
    return {'schema_version': 1, 'mode': 'plan_only', 'kind': kind,
            'before_blob': before_blob, 'after_blob': after_blob,
            'supplied_blob_bytes_match': True, 'version_changes': {k: counts[k] for k in KINDS},
            'holds': sorted(holds), 'disposition': 'hold' if holds else 'inspect_dependency_delta',
            **details, 'source_provenance_verified': False, 'resolution_verified': False,
            'compatibility_verified': False, 'automerge_eligible': False, 'write_authorized': False}


def _slots(doc):
    result = {}
    contexts = [((), doc)]
    if isinstance(doc.get('workspace'), dict):
        contexts.append((('workspace',), doc['workspace']))
    targets = doc.get('target', {})
    if isinstance(targets, dict):
        contexts.extend((('target', name), value) for name, value in targets.items() if isinstance(value, dict))
    for prefix, table in contexts:
        for section in SECTIONS:
            entries = table.get(section)
            if isinstance(entries, dict):
                for alias, value in entries.items():
                    if len(result) >= MAX_DECLARATIONS:
                        raise UpdateError('declaration_budget')
                    result[(*prefix, section, alias)] = (entries, alias, value)
    return result


def _version(value):
    return value if isinstance(value, str) else value.get('version') if isinstance(value, dict) else None


def review_manifest(before, after, *, before_blob, after_blob):
    old, new = _decode(before, before_blob), _decode(after, after_blob)
    try:
        # Compare the remaining whole parsed document after removing only matched
        # version slots. Changes to source, features, package metadata and types remain.
        left, right = copy.deepcopy(old), copy.deepcopy(new)
        a, b = _slots(left), _slots(right)
        counts, holds = Counter(), {'manifest_only_resolution_unverified'}
        for key in a.keys() & b.keys():
            at, ak, av = a[key]
            bt, bk, bv = b[key]
            x, y = _version(av), _version(bv)
            if not isinstance(x, str) or not isinstance(y, str) or x == y or type(av) is not type(bv):
                continue
            counts[_kind(x, y)] += 1
            if isinstance(av, dict):
                if {'git', 'path', 'registry', 'registry-index', 'workspace'} & (av.keys() | bv.keys()):
                    holds.add('non_registry_version_change')
                av['version'] = bv['version'] = '<version-slot>'
            else:
                at[ak] = bt[bk] = '<version-slot>'
        if not _same(left, right):
            holds.add('non_version_change')
        if not counts:
            holds.add('no_version_change')
        return _result('cargo_manifest', before_blob, after_blob, counts, holds,
                       declared_version_change_count=sum(counts.values()))
    except RecursionError:
        raise UpdateError('manifest_complexity') from None


def _lock(raw, expected):
    parsed = _decode(raw, expected)
    packages = parsed.get('package')
    if (set(parsed) != {'version', 'package'} or type(parsed['version']) is not int
            or not isinstance(packages, list) or not 0 < len(packages) <= MAX_PACKAGES
            or any(not isinstance(p, dict) or not p.keys() <= {'name', 'version', 'source', 'checksum', 'dependencies'}
                   or not isinstance(p.get('dependencies', []), list)
                   or any(not isinstance(d, str) for d in p.get('dependencies', []))
                   or len(set(p.get('dependencies', []))) != len(p.get('dependencies', []))
                   or ('checksum' in p and (not isinstance(p.get('source'), str)
                       or not p['source'].startswith(('registry+', 'sparse+')))) for p in packages)
            or sum(len(p.get('dependencies', [])) for p in packages) > MAX_EDGES):
        raise UpdateError('unsupported_lock_or_budget')
    try:
        # Reuse the canonical complete package/edge resolver and checksum validator.
        report = generate(raw, 'dependency-review', expected)
    except (ValueError, TypeError, KeyError, RecursionError):
        raise UpdateError('invalid_resolved_inventory') from None
    components = {}
    by_ref = {}
    for row in report['components']:
        source = next(p['value'] for p in row['properties'] if p['name'] == 'cargo:source')
        key = (row['name'], row['version'], source)
        components[key] = row.get('hashes', [])
        by_ref[row['bom-ref']] = key
    edges = {(by_ref[row['ref']], by_ref[dep]) for row in report['dependencies'] for dep in row['dependsOn']}
    return parsed['version'], components, edges


def review_lock(before, after, *, before_blob, after_blob):
    fmt_a, a, ea = _lock(before, before_blob)
    fmt_b, b, eb = _lock(after, after_blob)
    removed, added = a.keys() - b.keys(), b.keys() - a.keys()
    counts, holds = Counter(), set()
    old_names, new_names = defaultdict(list), defaultdict(list)
    for key in a:
        old_names[key[0]].append(key)
    for key in b:
        new_names[key[0]].append(key)
    for name in {k[0] for k in removed | added}:
        old, new = old_names[name], new_names[name]
        if not old or not new:
            holds.add('unmatched_packages')
        elif len(old) != 1 or len(new) != 1:
            holds.add('ambiguous_package_transition')
        elif old[0][2] != new[0][2]:
            holds.add('source_change')
        elif old[0][2] != CRATES_IO:
            holds.add('non_registry_version_change')
        else:
            counts[_kind(old[0][1], new[0][1], resolved=True)] += 1
    checksum_changes = sum(a[k] != b[k] for k in a.keys() & b.keys())
    if checksum_changes:
        holds.add('same_identity_checksum_change')
    if fmt_a != fmt_b:
        holds.add('lock_format_change')
    if not counts:
        holds.add('no_classified_version_change')
    return _result('cargo_lock', before_blob, after_blob, counts, holds,
                   before_package_count=len(a), after_package_count=len(b),
                   removed_package_identities=len(removed), added_package_identities=len(added),
                   same_identity_checksum_changes=checksum_changes,
                   removed_resolution_edges=len(ea-eb), added_resolution_edges=len(eb-ea))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('manifest', 'lock'), required=True)
    for side in ('before', 'after'):
        parser.add_argument('--'+side, type=Path, required=True)
        parser.add_argument('--'+side+'-blob', required=True)
    args = parser.parse_args()
    try:
        def read(path):
            with path.open('rb') as stream:
                return stream.read(MAX_BYTES+1)
        result = (review_manifest if args.kind == 'manifest' else review_lock)(
            read(args.before), read(args.after), before_blob=args.before_blob, after_blob=args.after_blob)
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except (UpdateError, OSError):
        print(json.dumps({'status': 'held_invalid_input', 'automerge_eligible': False, 'write_authorized': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
