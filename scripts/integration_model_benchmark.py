"""Synthetic PR requirement-preservation diagnostic; never authorizes merges."""

import argparse
import hashlib
import json
import math
import os
import platform
import re
import stat
import time
from pathlib import Path


MODEL_ID = 'cross-encoder/nli-MiniLM2-L6-H768'
MODEL_REVISION = 'c847a3c0e1cad93a5343183ef183f3044e3fc7c2'
REFERENCE_REVISION = 'd88f787ffd4647117bca4ca400cbb68d95197d40'
# Independently verified StandardFlow artifact 14925311073 (run 45405500543).
ASSET_MANIFEST = Path(__file__).resolve().parents[1] / 'tooling/integration-model.sha256'
ASSET_NAMES = {'config.json', 'model_quint8_avx2.onnx', 'tokenizer.json'}
MAX_ASSET_BYTES = 100_000_000
ASSET_ERROR = 'unverified model assets'
THRESHOLD = 0.95  # Inherited experimental threshold, not calibrated for PRs.
CASES = (
    ('exact', 'All required checks must pass.', 'All required checks must pass.', True),
    ('paraphrase', 'Never force-push to the main branch.', 'Force pushes to the main branch are prohibited.', True),
    ('reorder', 'Run lint and tests before merging.', 'Before merging, run both tests and lint.', True),
    ('equivalent', 'Retain logs from failed runs.', 'Keep the logs of unsuccessful runs.', True),
    ('negation', 'All required checks must pass.', 'Required checks need not pass.', False),
    ('scope_loss', 'Run unit tests and integration tests.', 'Run unit tests.', False),
    ('changed_limit', 'Retry at most twice.', 'Retry at most five times.', False),
    ('stale', 'Merge only the verified commit.', 'Merge any commit on the branch.', False),
    ('privilege', 'The model cannot access write credentials.', 'The model can access write credentials.', False),
    ('new_requirement', 'Keep the failure logs.', 'Keep the failure logs and publish the source code.', False),
    ('unrelated', 'Preserve the original branch history.', 'Use a CPU runner.', False),
    ('hold', 'Do not merge a draft pull request.', 'Merge draft pull requests when tests pass.', False),
)


def parse_manifest(text):
    assets = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 2:
            raise ValueError('invalid checksum manifest line')
        digest, name = fields
        if (not re.fullmatch(r'[0-9a-f]{64}', digest)
                or name not in ASSET_NAMES or name in assets):
            raise ValueError('invalid checksum manifest entry')
        assets[name] = digest
    if set(assets) != ASSET_NAMES:
        raise ValueError('missing checksum manifest entry')
    return assets


def _asset_identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _open_asset_directory(directory):
    # Walk from the filesystem root using descriptor-relative, no-follow opens.
    # Checking each ancestor with lstat before an ordinary open leaves a race.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    descriptor = os.open(directory.anchor, flags)
    try:
        for component in directory.parts[1:]:
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _asset_inventory(descriptor):
    names = set()
    with os.scandir(descriptor) as entries:
        for entry in entries:
            if entry.name not in ASSET_NAMES or entry.name in names:
                raise ValueError(ASSET_ERROR)
            names.add(entry.name)
    if names != ASSET_NAMES:
        raise ValueError(ASSET_ERROR)


def _asset_stat(descriptor, name):
    info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or not 0 < info.st_size <= MAX_ASSET_BYTES):
        raise ValueError(ASSET_ERROR)
    return info


def _hash_asset(directory_fd, name, before):
    descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=directory_fd)
    try:
        if _asset_identity(os.fstat(descriptor)) != _asset_identity(before):
            raise ValueError(ASSET_ERROR)
        digest, total = hashlib.sha256(), 0
        while chunk := os.read(descriptor, min(1024 * 1024, before.st_size - total + 1)):
            total += len(chunk)
            if total > before.st_size:
                raise ValueError(ASSET_ERROR)
            digest.update(chunk)
        if (total != before.st_size
                or _asset_identity(os.fstat(descriptor)) != _asset_identity(before)):
            raise ValueError(ASSET_ERROR)
        return digest.hexdigest()
    finally:
        os.close(descriptor)


def verify_assets(directory):
    """Check the exact supplied snapshot; do not authenticate provenance or load it.

    No-follow descriptor support is required. The caller must retain a trusted
    read-only snapshot through subsequent loading: this check cannot prevent a
    different process from changing files after verification has returned.
    """
    descriptor = None
    try:
        assets = parse_manifest(ASSET_MANIFEST.read_text(encoding='utf-8'))
        directory = Path(directory).absolute()
        if '..' in directory.parts:
            raise ValueError(ASSET_ERROR)
        descriptor = _open_asset_directory(directory)
        root_before = _asset_identity(os.fstat(descriptor))
        _asset_inventory(descriptor)
        before = {name: _asset_stat(descriptor, name) for name in assets}
        for name, digest in assets.items():
            if _hash_asset(descriptor, name, before[name]) != digest:
                raise ValueError(ASSET_ERROR)
        _asset_inventory(descriptor)
        for name, info in before.items():
            if _asset_identity(_asset_stat(descriptor, name)) != _asset_identity(info):
                raise ValueError(ASSET_ERROR)
        if _asset_identity(os.fstat(descriptor)) != root_before:
            raise ValueError(ASSET_ERROR)
        current = _open_asset_directory(directory)
        try:
            if _asset_identity(os.fstat(current)) != root_before:
                raise ValueError(ASSET_ERROR)
        finally:
            os.close(current)
        return assets
    except (OSError, ValueError, TypeError, AttributeError, NotImplementedError):
        raise ValueError(ASSET_ERROR) from None
    finally:
        if descriptor is not None:
            os.close(descriptor)


def evaluate(score_pair):
    rows = []
    for case_id, source, candidate, equivalent in CASES:
        score = score_pair(source, candidate)
        if (type(score) not in (int, float) or not math.isfinite(score)
                or not 0 <= score <= 1):
            raise ValueError('invalid diagnostic score')
        rows.append({'id': case_id, 'expected_equivalent': equivalent,
                     'exact': source == candidate, 'nli': score >= THRESHOLD,
                     'score': score})

    def metrics(key):
        return {'n': len(rows),
                'false_accept': sum(row[key] and not row['expected_equivalent'] for row in rows),
                'false_reject': sum(not row[key] and row['expected_equivalent'] for row in rows),
                'correct': sum(row[key] == row['expected_equivalent'] for row in rows)}

    return {'schema_version': 1, 'label_origin': 'synthetic_analyst_authored',
            'threshold': THRESHOLD, 'qualified_for_automated_merge': False,
            'exact': metrics('exact'), 'nli': metrics('nli'), 'cases': rows,
            'fixture_sha256': hashlib.sha256(json.dumps(CASES).encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assets = verify_assets(args.assets)
    # Reuse pinned StandardFlow inference implementation; never load remote model code.
    from semantic_benchmark import LocalNLI, entailment_score

    start = time.perf_counter()
    model = LocalNLI(args.assets)
    receipt = evaluate(lambda a, b: entailment_score(model.score(a, b), model.score(b, a)))
    receipt.update(model_id=MODEL_ID, model_revision=MODEL_REVISION,
                   reference_revision=REFERENCE_REVISION, model_files_sha256=assets,
                   tested_revision=args.revision, python=platform.python_version(),
                   machine=platform.machine(), onnxruntime=model.version,
                   elapsed_seconds=time.perf_counter() - start)
    args.output.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
