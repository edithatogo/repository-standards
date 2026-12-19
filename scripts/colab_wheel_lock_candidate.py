"""Reuse the public-wheel verifier for one observed Colab dependency candidate."""
import argparse
import hashlib
import json
from pathlib import Path

from nli_wheel_lock_candidate import LockError, build_lock, parse_pins, published, read_json, verify_resolution

PINS_SHA256 = '4988395f2c718d4d24b299de0af4c9a740852df5c9eda4a089fc394d7cb6d0cd'


def read_pins(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS_SHA256:
        raise LockError('observed_pin_identity')
    pins = parse_pins(raw.decode('ascii'))
    if (len(pins) != 59 or pins.get('google-colab-cli') != '0.8.1'
            or pins.get('jupyter-kernel-client') != '0.9.0'):
        raise LockError('observed_pin_inventory')
    return pins


def receipt(**fields):
    return {'schema_version': 1, 'scope': 'colab_public_candidate_wheel_lock',
            'pins_sha256': PINS_SHA256, 'candidate_only': True,
            'packages_installed': False, 'packages_executed': False,
            'runtime_qualified': False, 'provider_allocation_authorized': False,
            'write_authorized': False, 'offline_resolution_verified': False,
            **fields}


def prepare(pins_file, root, lookup=published):
    lock, manifest = build_lock(read_pins(pins_file), root / 'wheels', lookup=lookup)
    (root / 'requirements.lock').write_text(lock, encoding='ascii')
    (root / 'wheel-manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
    return receipt(wheel_count=len(manifest), release_metadata_verified=True,
                   lock_sha256=hashlib.sha256(lock.encode('ascii')).hexdigest())


def verify(pins_file, root):
    pins = read_pins(pins_file)
    manifest = read_json((root / 'wheel-manifest.json').read_bytes())
    if {name: row['version'] for name, row in manifest.items()} != pins:
        raise LockError('manifest_pin_mismatch')
    lock = (root / 'requirements.lock').read_bytes()
    expected = ''.join(f"{name}=={row['version']} --hash=sha256:{row['sha256']}\n"
                       for name, row in sorted(manifest.items())).encode('ascii')
    if lock != expected:
        raise LockError('lock_manifest_mismatch')
    verify_resolution(read_json((root / 'resolution.json').read_bytes()), manifest)
    return receipt(wheel_count=len(manifest), offline_resolution_verified=True,
                   lock_sha256=hashlib.sha256(lock).hexdigest(),
                   total_wheel_bytes=sum(row['bytes'] for row in manifest.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'verify'))
    parser.add_argument('--pins', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = (prepare if args.mode == 'prepare' else verify)(args.pins, args.root)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError):
        result = receipt(reason='wheel_lock_unqualified')
    args.receipt.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    return 2 if 'reason' in result else 0


if __name__ == '__main__':
    raise SystemExit(main())
