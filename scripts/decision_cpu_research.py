"""Acquire pinned research assets and run a bounded, network-isolated CPU experiment."""

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from decision_asset_preflight import ARCHIVE, MODEL_ID, Q4, REVISION, WEIGHTS, load_pins
from decision_asset_snapshot import verify_snapshot
from decision_runtime_archive import download_archive, verify_archive, _member_name
from nli_asset_snapshot import _make_opener

ROOT = Path(__file__).resolve().parents[1]
IMAGE = 'docker.io/library/python@sha256:1e779b7cd34cfa31225685e16e8a09af62eebdc4901ad95e9858c4764338b596'
IMAGE_CONFIG = 'sha256:e42e087de056a377bf5a86d7232f81772108ed6a277ec716e7903617be331eb1'
WEIGHT_URL = f'https://huggingface.co/{MODEL_ID}/resolve/{REVISION}/{Q4}'
WEIGHT_CDNS = frozenset(('cas-bridge.xethub.hf.co', 'us.aws.cdn.hf.co',
                         'cdn-lfs.huggingface.co', 'cdn-lfs-us-1.huggingface.co',
                         'cdn-lfs-eu-1.huggingface.co'))
CHUNK = 1024 * 1024
SOURCE_FILES = ('scripts/decision_cpu_probe.py', 'scripts/decision_native_batch.py',
                'scripts/decision_native_choice.py', 'scripts/decision_maintenance_cohort.py',
                'scripts/decision_probability_evaluation.py', 'scripts/paired_maintenance_evaluation.py',
                'scripts/decision_reference_cohort.py', 'scripts/decision_conflict_cohort.py',
                'scripts/merge_conflict_repair.py', 'scripts/integration_baseline.py',
                'scripts/validation_scope.py',
                'tests/fixtures/decision-maintenance-v1.json')
DOCKER_ENV = {'PATH': '/usr/bin:/bin', 'HOME': '/nonexistent', 'LANG': 'C.UTF-8'}


class ResearchError(ValueError):
    """Fixed public diagnostic, never provider URL queries or local paths."""


def need(condition, reason):
    if not condition:
        raise ResearchError(reason)


def weight_url_allowed(value, *, initial):
    try:
        need(type(value) is str and 0 < len(value) <= 8192
             and all(32 < ord(c) < 127 for c in value), 'unsafe_weight_url')
        parsed = urllib.parse.urlsplit(value)
        need(parsed.scheme == 'https' and parsed.username is None and parsed.password is None
             and parsed.port in (None, 443) and not parsed.fragment and parsed.path.startswith('/')
             and (value == WEIGHT_URL if initial else parsed.hostname in WEIGHT_CDNS),
             'unsafe_weight_url')
    except ValueError:
        raise ResearchError('unsafe_weight_url') from None


def copy_exact(source, target, size, sha256, remaining):
    need(type(size) is int and 0 < size <= WEIGHTS[Q4][0]
         and re.fullmatch(r'[0-9a-f]{64}', sha256), 'weight_identity')
    digest = hashlib.sha256()
    total = 0
    while True:
        need(remaining() > 0, 'weight_deadline')
        chunk = source.read(min(CHUNK, size - total + 1))
        need(remaining() > 0 and type(chunk) is bytes, 'weight_stream')
        if not chunk:
            break
        total += len(chunk)
        need(total <= size, 'weight_size')
        digest.update(chunk)
        need(target.write(chunk) == len(chunk), 'weight_write')
    need(total == size and digest.hexdigest() == sha256, 'weight_bytes_unverified')


def download_weight(destination):
    opener = _make_opener()
    deadline = time.monotonic() + 480

    def remaining():
        return deadline - time.monotonic()

    url = WEIGHT_URL
    size = WEIGHTS[Q4][0]
    for attempt in range(4):
        weight_url_allowed(url, initial=attempt == 0)
        need(remaining() > 0, 'weight_deadline')
        request = urllib.request.Request(url, headers={
            'Accept-Encoding': 'identity', 'User-Agent': 'repository-standards-research/1',
        }, method='GET')
        try:
            response = opener.open(request, timeout=min(20, remaining()))
        except urllib.error.HTTPError as error:
            response = error
        except (OSError, ValueError):
            raise ResearchError('weight_unavailable') from None
        try:
            if response.status in (301, 302, 303, 307, 308):
                locations = response.headers.get_all('Location', [])
                need(attempt < 3 and len(locations) == 1 and 0 < len(locations[0]) <= 8192
                     and all(32 < ord(c) < 127 for c in locations[0]), 'weight_redirect')
                url = urllib.parse.urljoin(url, locations[0])
                weight_url_allowed(url, initial=False)
                continue
            need(response.status == 200, 'weight_status')
            encodings = response.headers.get_all('Content-Encoding', [])
            lengths = response.headers.get_all('Content-Length', [])
            need((not encodings or encodings == ['identity'])
                 and response.headers.get('Content-Range') is None
                 and (not lengths or lengths == [str(size)]), 'weight_response_shape')
            with destination.open('xb') as stream:
                copy_exact(response, stream, size, load_pins()[Q4], remaining)
            return
        finally:
            response.close()
    raise ResearchError('weight_redirect')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare_runtime(raw, destination, inventory):
    """Only an already validated archive in an exclusively owned staging directory."""
    need(not destination.exists(), 'runtime_destination')
    destination.mkdir(mode=0o700)
    expected = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        members = archive.getmembers()
        # The same immutable compressed bytes passed the complete member/link
        # checks in verify_archive. Python's data filter is a second boundary.
        archive.extractall(destination, members=members, filter='data')
        for member in members:
            if member.name in ('.', './'):
                continue
            name = _member_name(member.name)
            path = destination / name
            expected.add(name)
            for parent in Path(name).parents:
                if parent != Path('.'):
                    expected.add(parent.as_posix())
            info = path.lstat()
            if member.isdir():
                need(stat.S_ISDIR(info.st_mode), 'extracted_directory')
            elif member.issym():
                need(stat.S_ISLNK(info.st_mode) and os.readlink(path) == member.linkname
                     and path.resolve(strict=True).is_relative_to(destination), 'extracted_symlink')
            else:
                need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                     and info.st_size == member.size, 'extracted_file')
                with archive.extractfile(member) as stream:
                    expected_digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                need(digest(path) == expected_digest, 'extracted_hash')
                path.chmod(0o555 if member.mode & 0o111 else 0o444)
    actual = {path.relative_to(destination).as_posix() for path in destination.rglob('*')}
    need(expected == actual and inventory['server_member'] == 'llama-b11960/llama-server'
         and digest(destination / inventory['server_member']) == inventory['server_sha256'],
         'extracted_inventory')
    for path in sorted(destination.rglob('*'), key=lambda p: len(p.parts), reverse=True):
        if not path.is_symlink() and path.is_dir():
            path.chmod(0o555)
    destination.chmod(0o555)


def stage_probe(destination, requirements):
    destination.mkdir(mode=0o700)
    hashes = {}
    for name in SOURCE_FILES:
        source = ROOT / name
        need(source.is_file() and not source.is_symlink(), 'probe_source')
        raw = source.read_bytes()
        need(0 < len(raw) <= 262144, 'probe_source_bound')
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
        target.chmod(0o444)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    (destination / 'requirements.json').write_text(json.dumps(requirements, sort_keys=True))
    (destination / 'requirements.json').chmod(0o444)
    for path in destination.rglob('*'):
        if path.is_dir():
            path.chmod(0o555)
    destination.chmod(0o555)
    return hashes


def docker(args, *, timeout=30, check=True):
    result = subprocess.run(['/usr/bin/docker', *args], env=DOCKER_ENV, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
    need(len(result.stdout) <= 262144, 'container_output_bound')
    if check:
        need(result.returncode == 0, 'container_command_failed')
    return result


def verify_image():
    result = docker(['image', 'inspect', '--format', '{{.Id}} {{.Os}} {{.Architecture}}', IMAGE])
    need(result.stdout.strip().decode('ascii') == f'{IMAGE_CONFIG} linux amd64',
         'container_image_identity')


def run_container(runtime, model, probe, report):
    verify_image()
    report['image_identity_verified'] = True
    name = 'f06-research-' + uuid.uuid4().hex
    args = ['create', '--name', name, '--pull=never', '--platform=linux/amd64',
            '--network=none', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--user=65534:65534', '--pids-limit=128', '--memory=6g', '--memory-swap=6g',
            '--cpus=3', '--ipc=none', '--log-driver=none',
            '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777',
            '--env', 'HOME=/tmp', '--env', 'HF_HUB_OFFLINE=1',
            '--env', 'TRANSFORMERS_OFFLINE=1']
    expected = {}
    for source, target in ((runtime, '/runtime'), (model, '/model'), (probe, '/probe')):
        need(source.is_absolute() and ',' not in str(source), 'mount_path')
        expected[target] = str(source)
        args += ['--mount', f'type=bind,src={source},dst={target},readonly']
    args += ['--entrypoint', '/usr/local/bin/python', IMAGE, '-B', '/probe/scripts/decision_cpu_probe.py']
    identifier = docker(args).stdout.strip().decode('ascii')
    need(re.fullmatch(r'[0-9a-f]{64}', identifier), 'container_identity')
    try:
        info = json.loads(docker(['inspect', identifier]).stdout)
        need(type(info) is list and len(info) == 1, 'container_identity')
        item = info[0]
        host = item['HostConfig']
        config = item['Config']
        mounts = item['Mounts']
        need(item['Id'] == identifier and item['Image'] == IMAGE_CONFIG
             and item['Name'] == '/' + name and config['User'] == '65534:65534'
             and host['NetworkMode'] == 'none' and host['ReadonlyRootfs'] is True
             and host['Privileged'] is False and host['CapDrop'] == ['ALL']
             and not host.get('CapAdd') and host['SecurityOpt'] == ['no-new-privileges']
             and host['Memory'] == host['MemorySwap'] == 6442450944
             and host['NanoCpus'] == 3000000000 and host['PidsLimit'] == 128
             and host['IpcMode'] == 'none' and not host['PidMode']
             and len(mounts) == 3 and all(m['Type'] == 'bind' and m['RW'] is False
                and expected.get(m['Destination']) == m['Source'] for m in mounts),
             'container_controls')
        report['container_controls_verified'] = True
        observed = docker(['start', '--attach', identifier], timeout=570, check=False)
        result = json.loads(observed.stdout)
        need(type(result) is dict and result.get('scope') == 'owner_authorized_synthetic_cpu_research'
             and result.get('write_authorized') is False and result.get('promotion_authorized') is False,
             'container_receipt')
        report['probe'] = result
        report['container_exit_code'] = observed.returncode
        report['model_executed'] = result.get('model_executed') is True
        report['complete'] = observed.returncode == 0 and result.get('complete') is True
    finally:
        docker(['rm', '-f', identifier])
        need(not docker(['ps', '-aq', '--no-trunc', '--filter', 'id=' + identifier]).stdout.strip(),
             'container_cleanup_unverified')
        report['container_cleanup_verified'] = True


def run(report):
    verify_image()
    with tempfile.TemporaryDirectory(prefix='decision-research-') as directory:
        root = Path(directory).resolve()
        snapshot = root / 'snapshot'
        snapshot.mkdir(mode=0o700)
        report['stage'] = 'runtime_archive'
        raw = download_archive()
        archive = verify_archive(raw, with_dependencies=True)
        deps = archive['dependency_inventory']
        need(not any(row['non_origin_search_path'] for row in deps['elf_records'].values()),
             'runtime_search_path')
        (snapshot / ARCHIVE).write_bytes(raw)
        report['runtime_archive_verified'] = True
        report['archive_inventory_sha256'] = archive['inventory_sha256']
        report['stage'] = 'model_acquisition'
        download_weight(snapshot / Q4)
        report['snapshot'] = verify_snapshot(snapshot)
        report['model_weight_bytes_verified'] = True
        report['stage'] = 'immutable_staging'
        runtime = root / 'runtime'
        model = root / 'model'
        probe = root / 'probe'
        prepare_runtime(raw, runtime, archive)
        model.mkdir(mode=0o755)
        (snapshot / Q4).rename(model / Q4)
        (model / Q4).chmod(0o444)
        model.chmod(0o555)
        report['probe_source_sha256'] = stage_probe(probe, {
            'external_versions': deps['external_version_requirements'],
            'server_sha256': archive['server_sha256'],
            'model_bytes': WEIGHTS[Q4][0], 'model_sha256': load_pins()[Q4],
            'reference_cohort': report.get('reference_cohort', False),
            'conflict_cohort': report.get('conflict_cohort', False),
        })
        report['stage'] = 'isolated_cpu_probe'
        try:
            run_container(runtime, model, probe, report)
        finally:
            # Restore owned directory permissions only for TemporaryDirectory cleanup.
            for tree in (runtime, model, probe):
                for path in (tree, *tree.rglob('*')):
                    if path.is_dir() and not path.is_symlink():
                        path.chmod(0o700)
    report['temporary_snapshot_removed'] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--owner-research-run', action='store_true')
    cohort = parser.add_mutually_exclusive_group()
    cohort.add_argument('--reference-cohort', action='store_true')
    cohort.add_argument('--conflict-cohort', action='store_true')
    args = parser.parse_args()
    if not args.owner_research_run or not re.fullmatch(r'[0-9a-f]{40}', args.revision):
        raise SystemExit(2)
    report = {'schema_version': 1, 'scope': 'owner_authorized_synthetic_cpu_research',
              'source_revision': args.revision, 'image': IMAGE, 'image_config': IMAGE_CONFIG,
              'model_id': MODEL_ID, 'model_revision': REVISION, 'quantization': 'Q4_0',
              'owner_research_use_determination': True, 'independent_licence_review': False,
              'reference_cohort': args.reference_cohort, 'conflict_cohort': args.conflict_cohort,
              'model_weight_bytes_verified': False, 'runtime_archive_verified': False,
              'model_executed': False, 'complete': False, 'paid_inference_calls': 0,
              'production_runtime_qualified': False, 'promotion_authorized': False,
              'write_authorized': False, 'merge_authorized': False}
    try:
        run(report)
    except ResearchError as error:
        report['reason'] = str(error)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError):
        report['reason'] = 'research_execution_unqualified'
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['complete'] and report.get('container_cleanup_verified') and report.get(
        'temporary_snapshot_removed') else 2


if __name__ == '__main__':
    raise SystemExit(main())
