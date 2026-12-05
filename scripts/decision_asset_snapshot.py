"""Offline verification of an already-supplied fixed native decision snapshot."""

import argparse
import json
import os
import re
import stat
from pathlib import Path

from decision_asset_preflight import ARCHIVE, AUTHORITY, MODEL_ID, Q4, REVISION, WEIGHTS, load_pins
from integration_model_benchmark import _asset_identity, _hash_asset, _open_asset_directory

# Q4 size is publisher-pinned; archive size independently observed in #304.
EXPECTED_BYTES = {Q4: WEIGHTS[Q4][0], ARCHIVE: 22686210}


class SnapshotError(ValueError):
    """Fixed diagnostic, never local paths or file contents."""


def _require(condition):
    if not condition:
        raise SnapshotError('snapshot_bytes_unverified')


def _inventory(descriptor):
    with os.scandir(descriptor) as entries:
        names = {entry.name for entry in entries}
    _require(names == set(EXPECTED_BYTES))


def _stat(descriptor, name):
    info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
             and info.st_size == EXPECTED_BYTES[name])
    return info


def verify_snapshot(directory):
    """Verify fixed file identities and exact bytes, not provenance or execution.

    The caller must maintain exclusive ownership and a trusted read-only view
    through any later load. This check neither acquires assets nor establishes
    the integrity of a subsequently extracted runtime tree.
    """
    descriptor = None
    try:
        pins = load_pins()
        _require(set(pins) == set(EXPECTED_BYTES) == {Q4, ARCHIVE})
        root = Path(directory).absolute()
        _require(root != Path(root.anchor) and '..' not in root.parts)
        descriptor = _open_asset_directory(root)
        identity = _asset_identity(os.fstat(descriptor))
        _inventory(descriptor)
        before = {name: _stat(descriptor, name) for name in pins}
        for name, digest in pins.items():
            _require(_hash_asset(descriptor, name, before[name]) == digest)
        _inventory(descriptor)
        for name, info in before.items():
            _require(_asset_identity(_stat(descriptor, name)) == _asset_identity(info))
        _require(_asset_identity(os.fstat(descriptor)) == identity)
        current = _open_asset_directory(root)
        try:
            _require(_asset_identity(os.fstat(current)) == identity)
        finally:
            os.close(current)
        return {'schema_version': 1, 'scope': 'offline_fixed_asset_bytes',
                'model_id': MODEL_ID, 'model_revision': REVISION, 'runtime_tag': 'b11960',
                'assets_verified': True,
                'assets': {name: {'bytes': EXPECTED_BYTES[name], 'sha256': pins[name]}
                           for name in pins},
                'provenance_authenticated': False, 'licence_approved': False,
                'runtime_qualified': False, 'model_executed': False, **AUTHORITY}
    except (OSError, ValueError, TypeError, AttributeError, NotImplementedError):
        raise SnapshotError('snapshot_bytes_unverified') from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.revision):
        raise SystemExit(2)
    try:
        report = verify_snapshot(args.snapshot)
    except SnapshotError:
        report = {'schema_version': 1, 'scope': 'offline_fixed_asset_bytes',
                  'assets_verified': False, 'reason': 'snapshot_bytes_unverified',
                  'provenance_authenticated': False, 'licence_approved': False,
                  'runtime_qualified': False, 'model_executed': False, **AUTHORITY}
    report['source_revision'] = args.revision
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['assets_verified'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
