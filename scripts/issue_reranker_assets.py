"""Inspect the pinned Qwen sidecar or verify supplied bytes; never run a model.

The existing model catalogue owns candidate identity and admission. Publisher
LFS digests describe expected bytes, not downloaded weights or an authenticated
runtime. Even matching local files leave native execution and task qualification
on hold. No network, model loader, dependency installation or output writer is
present in this module.
"""

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from integration_model_benchmark import _asset_identity, _hash_asset, _open_asset_directory
from issue_triage_rerank import CANDIDATE_ID, INSTRUCTION, SCORE_KIND
from merge_conflict_models import AUTHORITY, ModelProfileError, digest, load_profiles, validate_profiles


MODULE_PATH = Path(__file__).resolve()
DEFAULT_MANIFEST_PATH = MODULE_PATH.parents[1] / 'profiles/qwen-reranker-06b-manifest.json'
MAX_MANIFEST_BYTES = 65536
WEIGHTS = 'model.safetensors'
EXPECTED_BYTES = {'config.json': 727, 'generation_config.json': 214,
                  'tokenizer_config.json': 9706, 'chat_template.jinja': 741,
                  'tokenizer.json': 11422654, WEIGHTS: 1191588280}
SOURCE_BYTES = {'README.md': 14742, '1_LogitScore/config.json': 57}
PREFIX = ('<|im_start|>system\nJudge whether the Document meets the requirements based on '
          'the Query and the Instruct provided. Note that the answer can only be "yes" '
          'or "no".<|im_end|>\n<|im_start|>user\n')
SUFFIX = '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
PROMPT = {'strategy': 'readme_explicit_prefix_body_suffix', 'source_file': 'README.md',
          'publisher_template_file': 'chat_template.jinja', 'prefix': PREFIX,
          'body_format': '<Instruct>: {instruction}\n<Query>: {query}\n<Document>: {document}',
          'suffix': SUFFIX, 'instruction': INSTRUCTION, 'max_context_tokens': 2048,
          'padding_side': 'left', 'add_special_tokens': False, 'truncation': False,
          'generic_chat_template_allowed': False}
SCORING = {'kind': SCORE_KIND, 'positive_token': {'text': 'yes', 'id': 9693},
           'negative_token': {'text': 'no', 'id': 2152}, 'position': 'final_input_token',
           'output_transform': 'identity', 'generation': False, 'qualified_threshold': None}
RUNTIME = {'identity': 'unknown', 'family': 'transformers_local',
           'loader': 'AutoModelForCausalLM', 'tokenizer_loader': 'AutoTokenizer_fast_only',
           'device': 'cpu', 'python_version': None,
           'packages': {'transformers': None, 'torch': None, 'tokenizers': None, 'safetensors': None},
           'lock_sha256': None, 'compute_dtype': None, 'declared_checkpoint_dtype': 'bfloat16',
           'publisher_hints': {'transformers_minimum': '4.51.0', 'configuration_saved_with': '4.51.3'}}


class RerankerAssetError(ValueError):
    """Fixed diagnostic without local paths, source contents or provider errors."""


def _require(condition):
    if not condition:
        raise RerankerAssetError('reranker_manifest_unverified')


def _hex(value, length):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{' + str(length) + '}', value) is not None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result)
        result[key] = value
    return result


def _nonfinite(_):
    raise RerankerAssetError('reranker_manifest_unverified')


def _manifest_snapshot(manifest):
    """Freeze caller input so subsequent I/O cannot change report bindings."""
    try:
        _require(type(manifest) is dict)
        raw = json.dumps(manifest, sort_keys=True, allow_nan=False).encode('utf-8')
        _require(0 < len(raw) <= MAX_MANIFEST_BYTES)
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise RerankerAssetError('reranker_manifest_unverified') from None


def _lfs_pointer_oid(asset):
    pointer = ('version https://git-lfs.github.com/spec/v1\noid sha256:' + asset['sha256']
               + '\nsize ' + str(asset['bytes']) + '\n').encode('ascii')
    return hashlib.sha1(b'blob ' + str(len(pointer)).encode('ascii') + b'\0' + pointer).hexdigest()


def load_manifest(path=DEFAULT_MANIFEST_PATH):
    """Read one bounded regular JSON file without following symlinks."""
    directory_fd = descriptor = None
    try:
        path = Path(path).absolute()
        _require('..' not in path.parts and bool(path.name))
        directory_fd = _open_asset_directory(path.parent)
        before = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
        _require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                 and 0 < before.st_size <= MAX_MANIFEST_BYTES)
        descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=directory_fd)
        _require(_asset_identity(os.fstat(descriptor)) == _asset_identity(before))
        chunks, total = [], 0
        while chunk := os.read(descriptor, before.st_size - total + 1):
            total += len(chunk)
            _require(total <= before.st_size)
            chunks.append(chunk)
        _require(total == before.st_size
                 and _asset_identity(os.fstat(descriptor)) == _asset_identity(before))
        value = json.loads(b''.join(chunks).decode('utf-8'), object_pairs_hook=_pairs,
                           parse_constant=_nonfinite)
        _require(type(value) is dict)
        return value
    except (OSError, ValueError, TypeError, AttributeError, NotImplementedError,
            RecursionError, OverflowError):
        raise RerankerAssetError('reranker_manifest_unverified') from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if directory_fd is not None:
            os.close(directory_fd)


def _base_report():
    return {'schema_version': 1, 'scope': 'reranker_asset_manifest', 'disposition': 'hold',
            'manifest_valid': False, 'verification_scope': 'not_checked',
            'metadata_bytes_verified': False, 'model_bytes_verified': False,
            'model_executed': False, 'runtime_qualified': False, 'identity_verified': False,
            'provenance_authenticated': False, 'licence_approved': False,
            'relevance_calibrated': False, 'factual_validation': False,
            'tokenization_verified': False, **AUTHORITY}


def validate_manifest(manifest=None, *, profile=None):
    """Validate preparation policy against the existing catalogue, not admission.

    SHA256 fields are the reviewed sidecar's expected-byte claims. This function
    performs no local asset checks and authenticates neither publisher identity
    nor caller-supplied metadata. Bind manifest_sha256 to any subsequent request.
    Runtime package versions intentionally remain unknown, distinct from the
    publisher's minimum/saved-version hints.
    """
    try:
        manifest = _manifest_snapshot(load_manifest() if manifest is None else manifest)
        profile = load_profiles() if profile is None else profile
        _require(type(manifest) is dict and not validate_profiles(profile))
        fields = {'schema_version', 'candidate_id', 'model_id', 'revision', 'admission_status',
                  'declared_license', 'source_metadata', 'scoring', 'prompt', 'runtime',
                  'assets', 'source_evidence'}
        _require(set(manifest) == fields and type(manifest['schema_version']) is int
                 and manifest['schema_version'] == 1 and manifest['candidate_id'] == CANDIDATE_ID)
        candidate = next(row for row in profile['candidates'] if row['id'] == CANDIDATE_ID)
        _require(candidate['kind'] == 'reranking' and candidate['roles'] == ['reranking']
                 and candidate['intended_runtime'] == 'transformers_local'
                 and candidate['model_id'] == manifest['model_id'] == 'Qwen/Qwen3-Reranker-0.6B'
                 and candidate['revision'] == manifest['revision'] and _hex(manifest['revision'], 40)
                 and candidate['context_tokens'] == manifest['prompt']['max_context_tokens'] == 2048
                 and candidate['output_tokens'] == 0
                 and candidate['admission_status'] == manifest['admission_status'] == 'not_admitted'
                 and candidate['declared_license'] == manifest['declared_license'] == 'apache-2.0')
        _require(digest(manifest['prompt']) == digest(PROMPT)
                 and digest(manifest['scoring']) == digest(SCORING)
                 and digest(manifest['runtime']) == digest(RUNTIME))
        api = 'https://huggingface.co/api/models/' + manifest['model_id']
        sources = {'model_url': api + '/revision/' + manifest['revision'],
                   'tree_url': api + '/tree/' + manifest['revision'] + '?recursive=true&expand=true',
                   'visibility': 'public', 'gated': False, 'disabled': False}
        _require(digest(manifest['source_metadata']) == digest(sources))
        _require(type(manifest['assets']) is dict and set(manifest['assets']) == set(EXPECTED_BYTES))
        asset_fields = {'bytes', 'sha256', 'git_blob_oid', 'publisher_lfs_sha256',
                        'preparation_verified_sha256'}
        for name, asset in manifest['assets'].items():
            _require(type(asset) is dict and set(asset) == asset_fields
                     and type(asset['bytes']) is int and asset['bytes'] == EXPECTED_BYTES[name]
                     and _hex(asset['sha256'], 64) and _hex(asset['git_blob_oid'], 40))
            _require(asset['publisher_lfs_sha256'] == (
                asset['sha256'] if name in (WEIGHTS, 'tokenizer.json') else None))
            if asset['publisher_lfs_sha256'] is not None:
                _require(asset['git_blob_oid'] == _lfs_pointer_oid(asset))
            _require(asset['preparation_verified_sha256'] == (
                None if name == WEIGHTS else asset['sha256']))
        evidence = manifest['source_evidence']
        _require(type(evidence) is dict and set(evidence) == set(SOURCE_BYTES))
        for name, item in evidence.items():
            _require(type(item) is dict and set(item) == {'bytes', 'sha256', 'git_blob_oid'}
                     and type(item['bytes']) is int and item['bytes'] == SOURCE_BYTES[name]
                     and _hex(item['sha256'], 64) and _hex(item['git_blob_oid'], 40))
        return {**_base_report(), 'manifest_valid': True, 'manifest_sha256': digest(manifest),
                'profile_sha256': digest(profile), 'prompt_sha256': digest(manifest['prompt']),
                'candidate_id': CANDIDATE_ID, 'model_id': manifest['model_id'],
                'revision': manifest['revision'], 'score_kind': SCORE_KIND,
                'max_context_tokens': 2048, 'runtime_identity': 'unknown',
                'admission_status': 'not_admitted',
                'hold_reasons': ['runtime_identity_unknown', 'model_not_admitted',
                                 'native_task_qualification_missing', 'local_asset_bytes_unverified']}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, StopIteration,
            RecursionError, OverflowError, ModelProfileError):
        raise RerankerAssetError('reranker_manifest_unverified') from None


def _inventory(descriptor, names):
    observed = set()
    with os.scandir(descriptor) as entries:
        for entry in entries:
            _require(entry.name in names and entry.name not in observed)
            observed.add(entry.name)
    _require(observed == names)


def _stat(descriptor, name, expected_bytes):
    info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == expected_bytes)
    return info


def verify_assets(directory, *, manifest=None, profile=None, metadata_only=False):
    """Hash an exact, already-supplied snapshot; never download or load it.

    Metadata-only mode requires exactly the five non-weight files. Full mode
    requires all six selected files. The caller must retain exclusive ownership
    and a trusted read-only view through any later use; a finished byte check
    cannot protect later reads or qualify an inference runtime.
    """
    manifest = _manifest_snapshot(load_manifest() if manifest is None else manifest)
    report = validate_manifest(manifest, profile=profile)
    descriptor = None
    try:
        _require(type(metadata_only) is bool)
        names = set(EXPECTED_BYTES) - ({WEIGHTS} if metadata_only else set())
        root = Path(directory).absolute()
        _require(root != Path(root.anchor) and '..' not in root.parts)
        descriptor = _open_asset_directory(root)
        identity = _asset_identity(os.fstat(descriptor))
        _inventory(descriptor, names)
        before = {name: _stat(descriptor, name, EXPECTED_BYTES[name]) for name in sorted(names)}
        for name, info in before.items():
            _require(_hash_asset(descriptor, name, info) == manifest['assets'][name]['sha256'])
        _inventory(descriptor, names)
        for name, info in before.items():
            _require(_asset_identity(_stat(descriptor, name, EXPECTED_BYTES[name]))
                     == _asset_identity(info))
        _require(_asset_identity(os.fstat(descriptor)) == identity)
        current = _open_asset_directory(root)
        try:
            _require(_asset_identity(os.fstat(current)) == identity)
        finally:
            os.close(current)
        holds = [reason for reason in report['hold_reasons'] if reason != 'local_asset_bytes_unverified']
        if metadata_only:
            holds.append('model_bytes_unverified')
        return {**report, 'verification_scope': 'metadata_only' if metadata_only else 'full_snapshot',
                'metadata_bytes_verified': True, 'model_bytes_verified': not metadata_only,
                'verified_assets': {name: {'bytes': EXPECTED_BYTES[name],
                                          'sha256': manifest['assets'][name]['sha256']}
                                    for name in sorted(names)}, 'hold_reasons': holds}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, NotImplementedError):
        raise RerankerAssetError('reranker_asset_bytes_unverified') from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--asset-dir', type=Path,
                        help='Already-supplied exact snapshot; no acquisition or inference')
    parser.add_argument('--metadata-only', action='store_true',
                        help='Require exactly the five selected non-weight files')
    args = parser.parse_args(argv)
    report = _base_report()
    try:
        manifest = load_manifest()
        if args.asset_dir is not None:
            report = verify_assets(args.asset_dir, manifest=manifest, metadata_only=args.metadata_only)
        elif args.metadata_only:
            raise RerankerAssetError('reranker_asset_bytes_unverified')
        else:
            report = validate_manifest(manifest)
    except RerankerAssetError as exc:
        print(json.dumps({**report, 'reason': str(exc)}, sort_keys=True, indent=2))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
