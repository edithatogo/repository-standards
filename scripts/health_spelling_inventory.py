#!/usr/bin/env python3
"""Bind the pinned native spelling census to every tracked regular path."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

# typos 1.36.2 deliberately omits these potential configuration basenames.
# They remain explicit unscanned bodies, not successful spelling checks.
NATIVE_CONFIG_NAMES = frozenset(('typos.toml', '_typos.toml', '.typos.toml',
                                 'Cargo.toml', 'pyproject.toml'))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate spelling-census JSON key')
        result[key] = value
    return result


def validate_census(indexed, report):
    expected = set()
    for entry in indexed.split(b'\0'):
        if not entry:
            continue
        try:
            metadata, raw_path = entry.split(b'\t', 1)
            mode, oid, stage = metadata.decode('ascii').split()
        except (ValueError, UnicodeError) as error:
            raise ValueError('invalid tracked spelling inventory') from error
        if mode == '160000':
            continue  # The entrypoint separately requires its exact reviewed pin.
        path = os.fsdecode(raw_path)
        if (mode not in ('100644', '100755') or stage != '0'
                or not re.fullmatch('[0-9a-f]{40}', oid) or path in expected):
            raise ValueError('invalid or duplicate tracked spelling path')
        expected.add(path)
    native_config = {path for path in expected
                     if PurePosixPath(path).name in NATIVE_CONFIG_NAMES}
    observed = {}
    for line in report.splitlines():
        item = json.loads(line, object_pairs_hook=unique_object)
        if (not isinstance(item, dict) or set(item) != {'type', 'path'}
                or item['type'] not in ('file', 'binary_file')
                or not isinstance(item['path'], str)):
            raise ValueError('unexpected native spelling census record')
        path = item['path'].removeprefix('./')
        if path in observed:
            raise ValueError('duplicate native spelling census path')
        observed[path] = item['type']
    if set(observed) != expected - native_config:
        raise ValueError('native spelling census differs from tracked regular paths')
    return {'files': sorted(path for path, kind in observed.items() if kind == 'file'),
            'binary_files': sorted(path for path, kind in observed.items()
                                   if kind == 'binary_file'),
            'native_config': sorted(native_config)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--census', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = validate_census(args.inventory.read_bytes(), args.census.read_text())
    except (ValueError, OSError, UnicodeError) as error:
        print(f'spelling inventory: {error}', file=sys.stderr)
        return 2
    print('typos coverage: %s native file paths, %s binary bodies not spellchecked, '
          '%s native configuration bodies not spellchecked' % (
              len(result['files']), len(result['binary_files']), len(result['native_config'])))
    for kind in ('binary_files', 'native_config'):
        for path in result[kind]:
            print('typos %s: %s' % (kind, json.dumps(path)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
