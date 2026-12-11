#!/usr/bin/env python3
"""Validate an explicitly reviewed data-only immutable-Markdown declaration."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys


def literal_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError('paths must be nonempty literal relative paths')
    path = PurePosixPath(value)
    if (path.is_absolute() or value != path.as_posix() or '..' in path.parts
            or any(c in value for c in '\\*?[]{}')
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError('paths must be canonical relative literals without patterns')
    value.encode('utf-8')
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def tracked_bytes(root, path, inventory):
    entry = inventory.get(path)
    if entry is None or entry[0] not in ('100644', '100755') or entry[2] != '0':
        raise ValueError(f'{path}: expected a regular stage-zero tracked file')
    target = root
    for part in PurePosixPath(path).parts:
        target = target / part
        if target.is_symlink():
            raise ValueError(f'{path}: symlinks are not immutable-artifact declarations')
    if not stat.S_ISREG(target.stat().st_mode) or not target.resolve().is_relative_to(root):
        raise ValueError(f'{path}: expected a regular file inside the checkout')
    data = target.read_bytes()
    indexed = subprocess.check_output(['git', 'cat-file', 'blob', entry[1]], cwd=root)
    if data != indexed:
        raise ValueError(f'{path}: current content differs from the Git index')
    return data


def reviewed_files(root, inventory_path, declaration):
    inventory = {}
    for entry in inventory_path.read_bytes().split(b'\0'):
        if not entry:
            continue
        metadata, path = entry.split(b'\t', 1)
        fields = metadata.decode('ascii').split()
        path = os.fsdecode(path)
        if len(fields) != 3 or path in inventory:
            raise ValueError('invalid or unmerged tracked-file inventory')
        inventory[path] = fields
    declaration = literal_path(declaration)
    if not declaration.endswith('.json'):
        raise ValueError('the declaration must be a tracked JSON data file')
    document = json.loads(tracked_bytes(root, declaration, inventory).decode('utf-8'),
                          object_pairs_hook=unique_object)
    if (not isinstance(document, dict) or set(document) != {'schema_version', 'files'}
            or type(document['schema_version']) is not int or document['schema_version'] != 1
            or not isinstance(document['files'], list) or not document['files']):
        raise ValueError('expected schema_version 1 and a nonempty files list only')
    reviewed = []
    seen = set()
    for item in document['files']:
        if not isinstance(item, dict) or set(item) != {'path', 'sha256'}:
            raise ValueError('each immutable artifact must contain only path and sha256')
        path = literal_path(item['path'])
        digest = item['sha256']
        if path in seen:
            raise ValueError(f'{path}: duplicate immutable artifact')
        if not path.endswith(('.md', '.markdown')):
            raise ValueError(f'{path}: only Markdown artifacts can be declared')
        if (not isinstance(digest, str) or len(digest) != 64
                or any(c not in '0123456789abcdef' for c in digest)):
            raise ValueError(f'{path}: expected a lowercase SHA256 digest')
        data = tracked_bytes(root, path, inventory)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'{path}: SHA256 differs from the reviewed immutable bytes')
        seen.add(path)
        reviewed.append((path, digest))
    return reviewed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--declaration', required=True)
    args = parser.parse_args()
    try:
        reviewed = reviewed_files(args.root.resolve(), args.inventory, args.declaration)
    except (ValueError, OSError, UnicodeError, subprocess.CalledProcessError) as error:
        print(f'immutable Markdown: {error}', file=sys.stderr)
        return 2
    for path, digest in reviewed:
        print(f'markdownlint immutable (not linted): {path}@{digest}', file=sys.stderr)
        sys.stdout.buffer.write(os.fsencode(path) + b'\0')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
