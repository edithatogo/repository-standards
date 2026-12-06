"""Review a bounded npm lock delta without granting preparation or write authority."""
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

FIELDS = ('dependencies', 'optionalDependencies', 'peerDependencies', 'peerDependenciesMeta', 'engines')
NAME = re.compile(r'(?:@[a-z0-9_.-]+/)?[a-z0-9_.-]+', re.I)
VERSION = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def release_inventory(lock):
    require(isinstance(lock, dict) and lock.get('lockfileVersion') == 3
            and isinstance(lock.get('packages'), dict) and 0 < len(lock['packages']) <= 2000,
            'lock_shape')
    result = {}
    for path, entry in lock['packages'].items():
        if path == '':
            continue
        require(isinstance(path, str) and path.startswith('node_modules/') and '..' not in path.split('/')
                and isinstance(entry, dict), 'lock_path')
        name = entry.get('name', path.split('node_modules/')[-1])
        version, resolved, integrity = (entry.get(k) for k in ('version', 'resolved', 'integrity'))
        require(isinstance(name, str) and NAME.fullmatch(name) and isinstance(version, str)
                and VERSION.fullmatch(version) and isinstance(resolved, str) and isinstance(integrity, str)
                and integrity.startswith('sha512-'), 'release_identity')
        url = urlsplit(resolved)
        require(url.scheme == 'https' and url.netloc == 'registry.npmjs.org'
                and not url.query and not url.fragment, 'release_origin')
        identity = (name, version, resolved, integrity)
        metadata = {key: entry.get(key, {}) for key in FIELDS} | {'license': entry.get('license')}
        require(all(isinstance(metadata[k], dict) for k in FIELDS), 'release_metadata')
        require(identity not in result or result[identity] == metadata, 'conflicting_release')
        result[identity] = metadata
    return result


def review_delta(old, new, targets, fetch):
    """Compare exact release identities; authenticate new metadata via caller's public source."""
    require(old.get('packages', {}).get('', {}).get('dependencies') ==
            new.get('packages', {}).get('', {}).get('dependencies') == {'promptfoo': '0.125.1'}, 'root_changed')
    before, after = release_inventory(old), release_inventory(new)
    for name, version in targets.items():
        require({row[1] for row in after if row[0] == name} == {version}, 'target_not_resolved')
    retained = before.keys() & after.keys()
    require(all(before[k] == after[k] for k in retained), 'retained_metadata_changed')
    added = sorted(after.keys() - before.keys())
    require(len(added) <= 30, 'delta_budget')
    records = []
    for name, version, resolved, integrity in added:
        meta = fetch(name, version)
        recorded = after[(name, version, resolved, integrity)]
        require(isinstance(meta, dict) and meta.get('name') == name and meta.get('version') == version
                and isinstance(meta.get('dist'), dict) and meta['dist'].get('tarball') == resolved
                and meta['dist'].get('integrity') == integrity and meta.get('license') == recorded['license']
                and all(meta.get(k, {}) == recorded[k] for k in FIELDS), 'registry_mismatch')
        records.append({'name': name, 'version': version, 'resolved': resolved, 'integrity': integrity,
                        'metadata_sha256': hashlib.sha256(json.dumps(meta, sort_keys=True, separators=(',', ':'),
                                                                    allow_nan=False).encode()).hexdigest(),
                        'metadata_fields_matched': list(FIELDS) + ['license']})
    return {'schema_version': 1, 'kind': 'unreviewed-npm-lock-delta', 'reviewed': False,
            'qualified': False, 'retained_releases': len(retained), 'removed_releases': len(before.keys() - after.keys()),
            'unique_releases': len(after), 'changed_releases': records}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('registry_redirect')


def fetch_metadata(name, version):
    require(NAME.fullmatch(name) and VERSION.fullmatch(version), 'registry_identity')
    url = 'https://registry.npmjs.org/' + quote(name, safe='') + '/' + quote(version, safe='')
    with build_opener(ProxyHandler({}), NoRedirect()).open(url, timeout=15) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
        require(response.status == 200 and len(raw) <= 2 * 1024 * 1024, 'registry_response')
    return json.loads(raw)


def main():
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path)
    parser.add_argument('new', type=Path)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    targets = {'mongoose': '9.13.2', 'cross-spawn': '7.1.1', 'minimatch': '11.0.10'}
    manifest = json.loads(args.manifest.read_bytes())
    require(all(manifest.get('overrides', {}).get(k) == v for k, v in targets.items()), 'manifest_scope')
    receipt = review_delta(json.loads(args.old.read_bytes()), json.loads(args.new.read_bytes()), targets, fetch_metadata)
    receipt['observed_at'] = datetime.now(timezone.utc).isoformat()
    receipt['files'] = {p.name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                        for p in (args.new, args.manifest) for raw in (p.read_bytes(),)}
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError):
        raise SystemExit('Npm candidate review held') from None
