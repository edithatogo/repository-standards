"""Prepare and verify a candidate lock for the historical NLI wheel environment.

Never install/import a wheel or execute model inference. Caller supplies public
wheel bytes from a bounded binary-only acquisition on the target platform.
"""
import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path

MAX_METADATA = 2 * 1024 * 1024
MAX_WHEELS = 64
MAX_TOTAL = 512 * 1024 * 1024


class LockError(ValueError):
    """Fixed reason, never raw provider metadata."""


def canonical(name):
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', name):
        raise LockError('invalid_package')
    return re.sub(r'[-_.]+', '-', name).lower()


def parse_pins(text):
    if not isinstance(text, str) or not 0 < len(text) <= 8192:
        raise LockError('invalid_pin_input')
    pins = {}
    for line in text.splitlines():
        match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9_.-]{0,100})==([0-9][A-Za-z0-9.+!_-]{0,63})', line)
        if not match:
            raise LockError('invalid_pin')
        name = canonical(match[1])
        if name in pins:
            raise LockError('duplicate_pin')
        pins[name] = match[2]
    if not 0 < len(pins) <= MAX_WHEELS:
        raise LockError('pin_budget')
    return pins


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise LockError('duplicate_json_key')
        result[key] = value
    return result


def read_json(raw):
    if len(raw) > MAX_METADATA:
        raise LockError('metadata_budget')
    return json.loads(raw, object_pairs_hook=unique_pairs)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise LockError('metadata_redirect')


def published(name, version):
    if parse_pins(f'{name}=={version}') != {name: version}:
        raise LockError('invalid_release_identity')
    url = f'https://pypi.org/pypi/{name}/{version}/json'
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(urllib.request.Request(url, headers={'Accept': 'application/json'}), timeout=10) as response:
            return read_json(response.read(MAX_METADATA + 1))
    except (OSError, ValueError, RecursionError):
        raise LockError('metadata_unavailable') from None


def build_lock(pins, root, lookup=published):
    """Bind each exact wheel to independently acquired public release metadata."""
    if not root.is_dir() or root.is_symlink() or not 0 < len(pins) <= MAX_WHEELS:
        raise LockError('invalid_inventory')
    entries = list(root.iterdir())
    if len(entries) != len(pins):
        raise LockError('wheel_inventory')
    manifest, total = {}, 0
    for path in sorted(entries):
        # PEP 427 distribution/version fields are escaped with underscores; the
        # target pip resolver independently checks actual tags and metadata.
        match = re.fullmatch(r'([A-Za-z0-9_.]+)-([A-Za-z0-9_.!+]+)-(?:[A-Za-z0-9_.]+-){2,3}[A-Za-z0-9_.]+\.whl', path.name)
        if not match or not path.is_file() or path.is_symlink():
            raise LockError('invalid_wheel')
        name, version = canonical(match[1]), match[2]
        if pins.get(name) != version or name in manifest:
            raise LockError('unbound_wheel')
        size = path.stat().st_size
        total += size
        if size <= 0 or total > MAX_TOTAL:
            raise LockError('wheel_budget')
        with path.open('rb') as stream:
            sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        metadata = lookup(name, version)
        urls = metadata.get('urls') if isinstance(metadata, dict) else None
        if not isinstance(urls, list) or len(urls) > 2048:
            raise LockError('invalid_release_metadata')
        matches = [row for row in urls if isinstance(row, dict) and row.get('filename') == path.name]
        if len(matches) != 1:
            raise LockError('unbound_release_file')
        row = matches[0]
        digests = row.get('digests')
        if (row.get('packagetype') != 'bdist_wheel' or row.get('yanked') is not False
                or type(row.get('size')) is not int or row['size'] != size
                or not isinstance(digests, dict) or digests.get('sha256') != sha):
            raise LockError('release_file_mismatch')
        manifest[name] = {'version': version, 'filename': path.name, 'bytes': size, 'sha256': sha}
    if set(manifest) != set(pins):
        raise LockError('incomplete_wheel_inventory')
    lock = ''.join(f"{name}=={row['version']} --hash=sha256:{row['sha256']}\n"
                   for name, row in sorted(manifest.items()))
    return lock, manifest


def verify_resolution(report, manifest):
    rows = report.get('install') if isinstance(report, dict) else None
    if not isinstance(rows, list) or len(rows) != len(manifest) or not manifest:
        raise LockError('resolution_inventory')
    seen = set()
    for row in rows:
        try:
            meta, info = row['metadata'], row['download_info']
            name = canonical(meta['name'])
            expected = manifest[name]
            if (name in seen or meta['version'] != expected['version']
                    or info['url'] != 'file:///input/wheels/' + expected['filename']
                    or info['archive_info']['hashes']['sha256'] != expected['sha256']):
                raise LockError('resolution_mismatch')
            seen.add(name)
        except (KeyError, TypeError, IndexError):
            raise LockError('invalid_resolution') from None
    if seen != set(manifest):
        raise LockError('resolution_inventory')
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'verify'))
    parser.add_argument('--pins', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    receipt = {'schema_version': 1, 'scope': 'public_candidate_wheel_lock', 'model_executed': False,
               'packages_installed': False, 'production_runtime_qualified': False, 'write_authorized': False,
               'offline_resolution_verified': False}
    try:
        pins = parse_pins(args.pins.read_text(encoding='ascii'))
        if len(pins) != 24:
            raise LockError('historical_pin_count')
        if args.mode == 'prepare':
            lock, manifest = build_lock(pins, args.root / 'wheels')
            (args.root / 'requirements.lock').write_text(lock, encoding='ascii')
            (args.root / 'wheel-manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
            receipt.update(wheel_count=len(manifest), release_metadata_verified=True)
        else:
            manifest = read_json((args.root / 'wheel-manifest.json').read_bytes())
            if {name: row['version'] for name, row in manifest.items()} != pins:
                raise LockError('manifest_pin_mismatch')
            lock = (args.root / 'requirements.lock').read_bytes()
            expected = ''.join(f"{name}=={row['version']} --hash=sha256:{row['sha256']}\n"
                               for name, row in sorted(manifest.items())).encode('ascii')
            if lock != expected:
                raise LockError('lock_manifest_mismatch')
            verify_resolution(read_json((args.root / 'resolution.json').read_bytes()), manifest)
            receipt.update(wheel_count=len(manifest), offline_resolution_verified=True,
                           lock_sha256=hashlib.sha256(lock).hexdigest(), total_wheel_bytes=sum(r['bytes'] for r in manifest.values()))
    except (LockError, OSError, ValueError, TypeError, KeyError, RecursionError):
        receipt['reason'] = 'wheel_lock_unqualified'
    args.receipt.write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    return 2 if 'reason' in receipt else 0


if __name__ == '__main__':
    raise SystemExit(main())
