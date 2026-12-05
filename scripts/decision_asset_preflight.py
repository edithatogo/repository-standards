"""Fixed CPU decision-model metadata preflight; no asset acquisition or execution."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlencode

from bounded_process import ProcessError, run_bounded
from nli_asset_preflight import AssetError, MAX_METADATA, _verify_small, decode, get_public, require

MODEL_ID = 'LiquidAI/d1-2B-GGUF'
REVISION = '4a181094d1b6addfaa3a0956f78e7ab2aa406a0c'
Q4 = 'd1-2B-Q4_0.gguf'
Q8 = 'd1-2B-Q8_0.gguf'
ARCHIVE = 'llama-b11960-bin-ubuntu-x64.tar.gz'
RELEASE_URL = 'https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b11960'
DOWNLOAD_URL = 'https://github.com/ggml-org/llama.cpp/releases/download/b11960/' + ARCHIVE
MANIFEST = Path(__file__).resolve().parents[1] / 'tooling/decision-native-assets.sha256'
WEIGHTS = {
    Q4: (1049617728, '00156aa0184e1c1df7136b422813bf672cf718ac'),
    Q8: (1846240576, '49f77dd184a0a5e1261eaba0e839770c4aaa3989'),
}
DOCUMENTS = {
    'README.md': (6994, '78b682fba047d7c95f0f7a5990a88c58bbe2014e', None),
    'LICENSE': (10574, '25e731c697c4fe4c52ee654cedf7106a827748d2', None),
}
AUTHORITY = {name + '_authorized': False for name in
             ('download', 'inference', 'admission', 'promotion', 'write', 'merge')}

FAILURE_CODES = frozenset((
    'provider_unavailable', 'unexpected_status', 'invalid_transport',
    'invalid_metadata_size', 'duplicate_json_key', 'nonfinite_json', 'invalid_json',
    'small_file_size', 'small_file_identity', 'model_identity_or_access',
    'licence_or_format_metadata', 'invalid_tree', 'invalid_tree_identity',
    'asset_identity_or_size', 'asset_pointer_mismatch', 'document_identity',
    'runtime_release_identity', 'runtime_asset_identity', 'runtime_asset_digest_or_size',
    'invalid_pin_manifest',
))


def _reason(error, fallback):
    value = str(error)
    return value if value in FAILURE_CODES else fallback


def _hex(value, length):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{' + str(length) + '}', value) is not None


def load_pins():
    pins = {}
    try:
        with MANIFEST.open('rb') as stream:
            raw = stream.read(4097)
        require(0 < len(raw) <= 4096, 'invalid_pin_manifest')
        for line in raw.decode('ascii').splitlines():
            fields = line.split()
            require(len(fields) == 2 and _hex(fields[0], 64)
                    and fields[1] in (Q4, ARCHIVE) and fields[1] not in pins,
                    'invalid_pin_manifest')
            pins[fields[1]] = fields[0]
        require(set(pins) == {Q4, ARCHIVE}, 'invalid_pin_manifest')
        return pins
    except (OSError, UnicodeError):
        raise AssetError('invalid_pin_manifest') from None


def inspect_model(metadata, tree):
    """Match immutable public metadata, not downloaded assets or licence approval."""
    require(type(metadata) is dict and metadata.get('id') == MODEL_ID
            and metadata.get('sha') == REVISION and all(metadata.get(k) is False
            for k in ('private', 'gated', 'disabled')), 'model_identity_or_access')
    tags = metadata.get('tags')
    require(type(tags) is list and len(tags) <= 1000 and all(type(t) is str for t in tags)
            and [t for t in tags if t.startswith('license:')] == ['license:other']
            and 'gguf' in tags and 'decision-model' in tags and 'custom_code' not in tags,
            'licence_or_format_metadata')
    require(type(tree) is list and 0 < len(tree) <= 100, 'invalid_tree')
    rows = {}
    for row in tree:
        require(type(row) is dict and type(row.get('path')) is str
                and row['path'] not in rows, 'invalid_tree_identity')
        rows[row['path']] = row
    pins = load_pins()
    weights = {}
    for name, (size, oid) in WEIGHTS.items():
        row = rows.get(name)
        require(type(row) is dict and row.get('type') == 'file' and row.get('oid') == oid
                and type(row.get('size')) is int and row['size'] == size,
                'asset_identity_or_size')
        lfs = row.get('lfs')
        require(type(lfs) is dict and _hex(lfs.get('oid'), 64)
                and type(lfs.get('size')) is int and lfs['size'] == size,
                'asset_pointer_mismatch')
        require(name not in pins or lfs['oid'] == pins[name], 'asset_pointer_mismatch')
        weights[name] = {'filename': name, 'bytes': size, 'sha256': lfs['oid'],
                         'independent_pin_verified': name in pins}
    for name, (size, oid, _) in DOCUMENTS.items():
        row = rows.get(name)
        require(type(row) is dict and row.get('type') == 'file' and row.get('oid') == oid
                and type(row.get('size')) is int and row['size'] == size
                and row.get('lfs') is None, 'document_identity')
    return {'model_id': MODEL_ID, 'revision': REVISION,
            'q4': weights[Q4], 'q8': weights[Q8], 'declared_licence': 'LFM Open License v1.0',
            'metadata_verified': True, 'weights_downloaded': False,
            'licence_approved': False, **AUTHORITY}


def inspect_runtime(release):
    """Check the official release asset pointer and the reviewed archive digest."""
    require(type(release) is dict and release.get('tag_name') == 'b11960'
            and release.get('draft') is False and type(release.get('assets')) is list
            and 0 < len(release['assets']) <= 256, 'runtime_release_identity')
    names = set()
    matches = []
    for row in release['assets']:
        require(type(row) is dict and type(row.get('name')) is str
                and row['name'] not in names, 'runtime_asset_identity')
        names.add(row['name'])
        if row['name'] == ARCHIVE:
            matches.append(row)
    require(len(matches) == 1, 'runtime_asset_identity')
    row = matches[0]
    digest = load_pins()[ARCHIVE]
    require(row.get('state') == 'uploaded' and type(row.get('size')) is int
            and 0 < row['size'] <= 50000000 and row.get('browser_download_url') == DOWNLOAD_URL
            and row.get('digest') == 'sha256:' + digest, 'runtime_asset_digest_or_size')
    return {'tag': 'b11960', 'filename': ARCHIVE, 'sha256': digest,
            'bytes': row['size'], 'metadata_verified': True, 'archive_downloaded': False,
            'runtime_qualified': False, **AUTHORITY}


def get_release(url, limit):
    require(url == RELEASE_URL and type(limit) is int and 0 < limit <= MAX_METADATA,
            'invalid_transport')
    try:
        raw = run_bounded(['/usr/bin/curl', '--disable', '--silent', '--fail',
                           '--proto', '=https', '--connect-timeout', '5', '--max-time', '12',
                           '--max-filesize', str(limit), '--header', 'Accept: application/vnd.github+json',
                           '--write-out', '\n%{http_code}', url],
                          env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'},
                          limit=limit + 4, timeout=15)
    except ProcessError:
        raise AssetError('provider_unavailable') from None
    body, sep, status = raw.rpartition(b'\n')
    require(sep and status == b'200', 'unexpected_status')
    return body


def observe(hub, github, *, revision):
    """Read only fixed public metadata/small source documents, retain separate failures."""
    require(_hex(revision, 40), 'invalid_source_revision')
    api = f'https://huggingface.co/api/models/{MODEL_ID}'
    raw = f'https://huggingface.co/{MODEL_ID}/raw/{REVISION}'
    query = urlencode([('expand[]', key) for key in ('sha', 'private', 'gated', 'disabled', 'tags')])
    try:
        model = inspect_model(decode(hub(f'{api}/revision/{REVISION}?{query}', MAX_METADATA)),
                              decode(hub(f'{api}/tree/{REVISION}?recursive=false&expand=false', MAX_METADATA)))
        model['document_sha256'] = {
            name: _verify_small(hub(f'{raw}/{name}', MAX_METADATA), pin)
            for name, pin in DOCUMENTS.items()
        }
    except AssetError as error:
        model = {'metadata_verified': False, 'reason': _reason(error, 'model_metadata_or_source_unverified')}
    try:
        runtime = inspect_runtime(decode(github(RELEASE_URL, MAX_METADATA)))
    except AssetError as error:
        runtime = {'metadata_verified': False, 'reason': _reason(error, 'runtime_metadata_unverified')}
    return {'schema_version': 1, 'scope': 'public_metadata_only', 'source_revision': revision,
            'metadata_verified': model['metadata_verified'] and runtime['metadata_verified'],
            'model': model, 'runtime': runtime, 'weights_downloaded': False,
            'archive_downloaded': False, 'model_executed': False, 'licence_approved': False,
            'runtime_qualified': False, 'provenance_authenticated': False, **AUTHORITY}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    report = observe(get_public, get_release, revision=args.revision)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['metadata_verified'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
