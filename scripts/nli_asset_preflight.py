"""Read-only exact-revision NLI asset metadata and small-file preflight."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlencode


MODEL = 'onnx/model_quint8_avx2.onnx'
PATHS = ('README.md', 'config.json', 'tokenizer.json', MODEL)
LABELS = {'0': 'contradiction', '1': 'entailment', '2': 'neutral'}
MAX_METADATA = 512 * 1024
MAX_FILE = 100_000_000


class AssetError(ValueError):
    """Fixed reason without raw provider text."""


def require(condition, reason):
    if not condition:
        raise AssetError(reason)


def read_pointers():
    result = {}
    path = Path(__file__).resolve().parents[1] / 'tooling/nli-asset-pointers.sha256'
    for line in path.read_text(encoding='ascii').splitlines():
        parts = line.split()
        require(len(parts) == 2 and re.fullmatch(r'[0-9a-f]{64}', parts[0]), 'invalid_pointer_manifest')
        digest, name = parts
        require(name not in result, 'invalid_pointer_manifest')
        result[name] = digest
    require(set(result) == {f'{label}/{MODEL}' for label in ('minilm', 'deberta_xsmall')}, 'invalid_pointer_manifest')
    return result


POINTERS = read_pointers()
CANDIDATES = {
    'minilm': {
        'id': 'cross-encoder/nli-MiniLM2-L6-H768',
        'revision': 'c847a3c0e1cad93a5343183ef183f3044e3fc7c2',
        'model_type': 'roberta', 'architecture': 'RobertaForSequenceClassification',
        'files': {
            'README.md': (2763, 'cf609d1df7483b82bf5f604c5a9a2adbbc2f0ef2', None),
            'config.json': (993, '418851572ff55c7e052549bacc27fa487e46fbd2', None),
            'tokenizer.json': (3558900, 'ae330112688a59a85b749e6740a91e9e8553ec47', None),
            MODEL: (82823063, '3a92041a3d610b877a3a5cf5da99f72695c95d80', POINTERS[f'minilm/{MODEL}']),
        },
    },
    'deberta_xsmall': {
        'id': 'cross-encoder/nli-deberta-v3-xsmall',
        'revision': 'a150876415327c80daeff35ca6f68f5ed8cf5c24',
        'model_type': 'deberta-v2', 'architecture': 'DebertaV2ForSequenceClassification',
        'files': {
            'README.md': (2871, '7a60c3d6be4a7f1ad72b7a599506b36012af5c44', None),
            'config.json': (1053, '855bc825dc75ef9bc0a33ca9619d2870531d4274', None),
            'tokenizer.json': (8656624, '12cc2e86bad0e731393847b017b32a7405ebd4f8', None),
            MODEL: (87377068, '12f5115103c3364b208a6595aa837ab8bf582ba3', POINTERS[f'deberta_xsmall/{MODEL}']),
        },
    },
}


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def _nonfinite(_):
    raise AssetError('nonfinite_json')


def decode(raw):
    require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_METADATA, 'invalid_metadata_size')
    try:
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
    except AssetError:
        raise
    except (ValueError, RecursionError):
        raise AssetError('invalid_json') from None


def _verify_small(raw, pin):
    size, oid, lfs = pin
    require(lfs is None and isinstance(raw, bytes) and len(raw) == size <= MAX_METADATA, 'small_file_size')
    digest = hashlib.sha1(b'blob ' + str(size).encode('ascii') + b'\0' + raw, usedforsecurity=False).hexdigest()
    require(digest == oid, 'small_file_identity')
    return hashlib.sha256(raw).hexdigest()


def inspect_candidate(expected, metadata, tree, card, config):
    """Compare independently observed metadata against fixed reviewed pins, never load weights."""
    require(isinstance(metadata, dict) and metadata.get('id') == expected['id']
            and metadata.get('sha') == expected['revision'] and all(metadata.get(k) is False
            for k in ('private', 'gated', 'disabled')), 'model_identity_or_access')
    tags = metadata.get('tags')
    require(isinstance(tags, list) and len(tags) <= 1000 and all(isinstance(t, str) for t in tags)
            and [t for t in tags if t.startswith('license:')] == ['license:apache-2.0']
            and 'onnx' in tags and 'custom_code' not in tags, 'licence_or_format_metadata')
    require(isinstance(tree, list) and 0 < len(tree) <= 100, 'invalid_tree')
    rows = {}
    for item in tree:
        require(isinstance(item, dict) and isinstance(item.get('path'), str)
                and item['path'] not in rows, 'invalid_tree_identity')
        rows[item['path']] = item
    for name, (size, oid, lfs) in expected['files'].items():
        row = rows.get(name)
        require(isinstance(row, dict) and row.get('type') == 'file' and row.get('oid') == oid
                and type(row.get('size')) is int and row['size'] == size and 0 < size <= MAX_FILE,
                'asset_identity_or_size')
        pointer = row.get('lfs')
        require((lfs is None and pointer is None) or (lfs is not None and isinstance(pointer, dict)
                and pointer.get('oid') == lfs and type(pointer.get('size')) is int
                and pointer['size'] == size), 'asset_pointer_mismatch')
    small = {name: _verify_small(raw, expected['files'][name])
             for name, raw in (('README.md', card), ('config.json', config))}
    # Interpret line endings only after the original bytes match the pinned Git blob.
    sections = card.replace(b'\r\n', b'\n').split(b'---\n', 2)
    require(len(sections) == 3 and not sections[0] and [line for line in sections[1].splitlines()
            if line.startswith(b'license:')] == [b'license: apache-2.0'], 'card_licence_mismatch')
    info = decode(config)
    require(isinstance(info, dict) and info.get('model_type') == expected['model_type']
            and info.get('architectures') == [expected['architecture']] and info.get('id2label') == LABELS
            and info.get('label2id') == {label: int(key) for key, label in LABELS.items()}
            and all(type(value) is int for value in info['label2id'].values())
            and 'auto_map' not in info, 'configuration_contract')
    return {'id': expected['id'], 'revision': expected['revision'], 'metadata_verified': True,
            'small_file_sha256': small, 'model_file_bytes': expected['files'][MODEL][0],
            'tokenizer_file_bytes': expected['files']['tokenizer.json'][0],
            'declared_licence': 'apache-2.0', 'configuration_label_mapping_verified': True,
            'separate_licence_file_observed': any(name.rsplit('/', 1)[-1].upper().startswith('LICENSE') for name in rows),
            'weights_downloaded': False, 'tokenizer_downloaded': False, 'model_executed': False,
            'licence_approved': False, 'admission_authorized': False, 'promotion_authorized': False}


def fetch_candidate(expected, get):
    model_id, revision = expected['id'], expected['revision']
    require(re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+', model_id)
            and re.fullmatch(r'[0-9a-f]{40}', revision), 'invalid_fixed_identity')
    api = f'https://huggingface.co/api/models/{model_id}'
    raw = f'https://huggingface.co/{model_id}/raw/{revision}'
    query = urlencode([('expand[]', field) for field in ('sha', 'private', 'gated', 'disabled', 'tags')])
    return inspect_candidate(expected, decode(get(f'{api}/revision/{revision}?{query}', MAX_METADATA)),
                             decode(get(f'{api}/tree/{revision}?recursive=true&expand=false', MAX_METADATA)),
                             get(f'{raw}/README.md', MAX_METADATA), get(f'{raw}/config.json', MAX_METADATA))


def get_public(url, limit):
    from bounded_process import ProcessError, run_bounded
    require(url.startswith('https://huggingface.co/') and 0 < limit <= MAX_METADATA, 'invalid_transport')
    try:
        output = run_bounded(['/usr/bin/curl', '--disable', '--silent', '--fail', '--proto', '=https',
                              '--connect-timeout', '5', '--max-time', '12', '--max-filesize', str(limit),
                              '--write-out', '\n%{http_code}', url], env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'},
                             limit=limit + 4, timeout=15)
    except ProcessError:
        raise AssetError('provider_unavailable') from None
    body, sep, status = output.rpartition(b'\n')
    require(sep and status == b'200', 'unexpected_status')
    return body


def main():
    results = {}
    for label, candidate in CANDIDATES.items():
        try:
            results[label] = fetch_candidate(candidate, get_public)
        except AssetError as exc:
            results[label] = {'metadata_verified': False, 'reason': str(exc)}
    complete = all(row['metadata_verified'] for row in results.values())
    print(json.dumps({'schema_version': 1, 'metadata_verified': complete, 'candidates': results,
                      'model_executed': False, 'admission_authorized': False, 'promotion_authorized': False,
                      'write_authorized': False}, sort_keys=True, indent=2))
    return 0 if complete else 2


if __name__ == '__main__':
    raise SystemExit(main())
