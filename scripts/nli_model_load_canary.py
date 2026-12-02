"""Load one fixed verified model in an offline container, then dispose of it.

Only trusted local source and Docker control the execution. There is no model,
command, provider, network, inference or retention option. A successful receipt
qualifies this load-only experiment, not model admission or production inference.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path

import bounded_process
import nli_asset_snapshot as snapshot
import nli_runtime_import_probe as imports
from runtime_isolation_canary import IMAGE, verify_image


ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'tooling/nli-runtime-candidate.lock'
MANIFEST = ROOT / 'tooling/integration-model.sha256'
LOCK_SHA256 = '9bc0a016dacca3f375e4d0d75098213b85a1b4c69e953e50f2bb2f2eae6277eb'
IMAGE_CONFIG = 'sha256:f4a31709c79ea38eafccf1234211e87d36625b5f9752d3df28319b43b48c0f23'
MAX_REPORT = 32 * 1024
CODE_FILES = ('nli_model_load_probe.py', 'nli_runtime_import_probe.py', 'integration_model_benchmark.py')
CONTAINER_ENV = ('HOME=/tmp', 'HF_HUB_OFFLINE=1', 'TRANSFORMERS_OFFLINE=1',
                 'HF_HUB_DISABLE_TELEMETRY=1', 'OPENBLAS_NUM_THREADS=1',
                 'OMP_NUM_THREADS=1', 'MKL_NUM_THREADS=1')
CONTAINER_CMD = ['-I', '-S', '-B', '/app/scripts/nli_model_load_probe.py',
                 'probe', '--root', '/installed', '--assets', '/assets',
                 '--lock', '/app/tooling/nli-runtime-candidate.lock',
                 '--manifest', '/app/tooling/integration-model.sha256']
SOURCE_FILES = tuple(sorted(set(snapshot.SOURCE_FILES) | {
    'scripts/nli_model_load_canary.py', 'scripts/nli_model_load_probe.py',
    'scripts/nli_model_load_evidence.py', 'scripts/nli_runtime_import_probe.py',
    'scripts/nli_wheel_lock_candidate.py', 'scripts/runtime_isolation_canary.py',
    'scripts/nli_asset_evidence.py', 'scripts/attested_evidence.py',
    'scripts/inventory_coverage.py', 'scripts/bounded_process.py',
    'tooling/nli-runtime-candidate.lock', 'tooling/nli-runtime-pins.txt',
    '.github/workflows/nli-wheel-lock-canary.yml',
}))
HOLDS = dict(snapshot.AUTHORITY, inference_executed=False, model_retained=False,
             licence_approved=False, production_runtime_qualified=False,
             provenance_authenticated=False)


class LoadError(ValueError):
    """Fixed redacted diagnostic."""


def require(condition, reason):
    if not condition:
        raise LoadError(reason)


def source_hashes():
    return {name: hashlib.sha256(snapshot._read_source(ROOT / name)).hexdigest()
            for name in SOURCE_FILES}


def _path(path):
    path = snapshot._path(path)
    require(',' not in str(path) and path.resolve(strict=True) == path, 'unsafe_mount_path')
    return path


def native(args, *, timeout=15):
    try:
        return bounded_process.run_bounded(
            ['/usr/bin/docker', *args],
            env={'PATH': '/usr/bin:/bin', 'HOME': '/nonexistent', 'LANG': 'C.UTF-8'},
            limit=MAX_REPORT, timeout=timeout)
    except ValueError:
        raise LoadError('native_command_failed') from None


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate_json_key')
            result[key] = value
        return result

    def nonfinite(_):
        raise LoadError('nonfinite_json')

    require(type(raw) is bytes and 0 < len(raw) <= MAX_REPORT, 'report_size')
    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)
    except (ValueError, RecursionError):
        raise LoadError('invalid_native_report') from None


def docker_args(name, installed, assets, owner):
    require(type(name) is str and re.fullmatch(r'nli-load-[1-9][0-9]{0,19}-[1-9][0-9]{0,9}', name),
            'invalid_container_name')
    require(snapshot._hex(owner, 32), 'invalid_container_owner')
    installed, assets = _path(installed), _path(assets)
    mounts = [(installed, '/installed'), (assets, '/assets'),
              (LOCK, '/app/tooling/nli-runtime-candidate.lock'),
              (MANIFEST, '/app/tooling/integration-model.sha256')]
    mounts += [(ROOT / 'scripts' / filename, '/app/scripts/' + filename) for filename in CODE_FILES]
    args = ['create', '--name', name, '--label', 'repository-standards.nli-load-owner=' + owner,
            '--pull=never', '--platform=linux/amd64',
            '--network=none', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--user=65534:65534', '--pids-limit=64', '--memory=1g', '--memory-swap=1g',
            '--cpus=1', '--ipc=none', '--log-driver=none',
            '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777']
    for name_value in CONTAINER_ENV:
        args += ['--env', name_value]
    for source, target in mounts:
        args += ['--mount', f'type=bind,src={_path(source)},dst={target},readonly']
    args += ['--entrypoint', 'python', IMAGE, *CONTAINER_CMD]
    return args


def _check_container(value, *, identifier, name, owner, installed, assets, completed, image_env):
    require(type(value) is list and len(value) == 1 and type(value[0]) is dict, 'container_identity')
    item = value[0]
    require(item.get('Id') == identifier and item.get('Name') == '/' + name
            and item.get('Image') == IMAGE_CONFIG, 'container_identity')
    host, config, state = (item.get(key, {}) for key in ('HostConfig', 'Config', 'State'))
    environment = config.get('Env')
    require(config.get('Entrypoint') == ['python'] and config.get('Cmd') == CONTAINER_CMD
            and type(environment) is list and all(type(row) is str and '=' in row for row in environment)
            and len({row.split('=', 1)[0] for row in environment}) == len(environment)
            and dict(row.split('=', 1) for row in environment)
            == dict(image_env, **dict(row.split('=', 1) for row in CONTAINER_ENV))
            and not any(any(token in row.split('=', 1)[0].upper()
                            for token in ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY', 'CREDENTIAL'))
                        for row in environment), 'container_command_or_environment')
    require(host.get('NetworkMode') == 'none' and host.get('ReadonlyRootfs') is True
            and host.get('Privileged') is False and host.get('CapDrop') == ['ALL']
            and host.get('CapAdd') in (None, []) and host.get('SecurityOpt') == ['no-new-privileges']
            and type(host.get('Memory')) is int and host['Memory'] == 1073741824
            and type(host.get('MemorySwap')) is int and host['MemorySwap'] == 1073741824
            and type(host.get('PidsLimit')) is int and host['PidsLimit'] == 64
            and type(host.get('NanoCpus')) is int and host['NanoCpus'] == 1000000000
            and host.get('IpcMode') == 'none' and host.get('PidMode') == ''
            and host.get('LogConfig', {}).get('Type') == 'none'
            and host.get('Tmpfs') == {'/tmp': 'rw,noexec,nosuid,nodev,size=128m,mode=1777'}
            and config.get('User') == '65534:65534'
            and config.get('Labels', {}).get('repository-standards.nli-load-owner') == owner,
            'container_controls')
    expected = {target: str(source) for source, target in
                [(installed, '/installed'), (assets, '/assets'),
                 (LOCK, '/app/tooling/nli-runtime-candidate.lock'),
                 (MANIFEST, '/app/tooling/integration-model.sha256')]
                + [(ROOT / 'scripts' / filename, '/app/scripts/' + filename) for filename in CODE_FILES]}
    mounts = item.get('Mounts')
    require(type(mounts) is list and len(mounts) == len(expected)
            and len({row.get('Destination') for row in mounts if type(row) is dict}) == len(expected)
            and all(type(row) is dict and row.get('Type') == 'bind' and row.get('RW') is False
                    and expected.get(row.get('Destination')) == row.get('Source') for row in mounts),
            'container_mounts')
    if completed:
        require(state.get('Status') == 'exited' and state.get('Running') is False
                and state.get('OOMKilled') is False and type(state.get('ExitCode')) is int
                and state['ExitCode'] == 0 and state.get('Error') == '', 'container_exit')
    else:
        require(state.get('Status') == 'created' and state.get('Running') is False, 'container_state')


def _remove(identifier, *, command):
    try:
        command(['rm', '-f', identifier])
        require(not command(['ps', '-aq', '--no-trunc', '--filter', 'id=' + identifier]).strip(),
                'container_cleanup_failed')
    except Exception:
        raise LoadError('container_cleanup_failed') from None


def _owned(value, *, identifier, name, owner):
    require(type(value) is list and len(value) == 1 and type(value[0]) is dict, 'container_ownership')
    item = value[0]
    require(item.get('Id') == identifier and item.get('Name') == '/' + name
            and item.get('Config', {}).get('Labels', {}).get('repository-standards.nli-load-owner') == owner,
            'container_ownership')


def _recover_remove(name, owner, *, command):
    """Recover our own create after a lost response; never remove a name alone."""
    try:
        raw = command(['ps', '-aq', '--no-trunc', '--filter', 'name=^/' + name + '$']).strip()
        if not raw:
            return
        identifier = raw.decode('ascii')
        require(snapshot._hex(identifier, 64), 'container_cleanup_failed')
        value = _json(command(['inspect', identifier]))
        _owned(value, identifier=identifier, name=name, owner=owner)
        _remove(identifier, command=command)
    except Exception:
        raise LoadError('container_cleanup_failed') from None


def load_snapshot(installed, assets, name, *, command=native):
    """Expose only a verified readonly view under the inaccessible private parent."""
    from nli_model_load_probe import verify_report

    descriptor = snapshot.verifier._open_asset_directory(assets)
    identifier = None
    create_attempted = False
    owner = secrets.token_hex(16)
    try:
        require(not command(['ps', '-aq', '--no-trunc', '--filter', 'name=^/' + name + '$']).strip(),
                'container_name_in_use')
        base = _json(command(['image', 'inspect', '--format', '{{json .Config.Env}}', IMAGE]))
        require(type(base) is list and all(type(row) is str and '=' in row for row in base)
                and len({row.split('=', 1)[0] for row in base}) == len(base), 'image_environment')
        image_env = dict(row.split('=', 1) for row in base)
        require(set(image_env).issubset({'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256',
                                        'PYTHON_PIP_VERSION', 'PYTHON_GET_PIP_URL', 'PYTHON_GET_PIP_SHA256'})
                and image_env.get('PYTHON_VERSION') == '3.12.16', 'image_environment')
        before = imports.inventory(installed)
        # The host parent stays 0700. UID65534 can access only the container's
        # readonly bind; no shared host cache or world-traversable parent exists.
        for filename in snapshot.verifier.ASSET_NAMES:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=descriptor)
            try:
                os.fchmod(fd, 0o444)
            finally:
                os.close(fd)
        os.fchmod(descriptor, 0o555)
        args = docker_args(name, installed, assets, owner)
        create_attempted = True
        raw = command(args)
        candidate = raw.strip().decode('ascii')
        require(re.fullmatch(r'[0-9a-f]{64}', candidate) is not None, 'container_identity')
        observed = _json(command(['inspect', candidate]))
        _owned(observed, identifier=candidate, name=name, owner=owner)
        identifier = candidate
        identity = dict(identifier=identifier, name=name, owner=owner, installed=installed,
                        assets=assets, image_env=image_env)
        _check_container(observed, **identity, completed=False)
        report = _json(command(['start', '--attach', identifier], timeout=90))
        _check_container(_json(command(['inspect', identifier])), **identity, completed=True)
        after = imports.inventory(installed)
        require(before == after, 'installed_tree_changed')
        verify_report(report, LOCK.read_bytes(), MANIFEST.read_bytes(), before)
        return {'report': report, 'installed_tree': before,
                'container': {'id': identifier, 'configuration_verified': True,
                              'exit_code': 0, 'oom_killed': False, 'removed': True}}
    finally:
        # Removal must finish before the acquisition owner releases model bytes.
        # Any cleanup failure overrides a nominal successful result.
        try:
            if identifier is not None and re.fullmatch(r'[0-9a-f]{64}', identifier):
                _remove(identifier, command=command)
            elif create_attempted:
                _recover_remove(name, owner, command=command)
        finally:
            try:
                os.fchmod(descriptor, 0o700)
            finally:
                os.close(descriptor)


def _receipt(revision):
    return {'schema_version': 1, 'scope': 'nli_model_load_canary', 'disposition': 'held', 'reason': None,
            'source_revision': revision if snapshot._hex(revision, 40) else None,
            'source_files_sha256': {}, 'image': IMAGE,
            'image_config': IMAGE_CONFIG, 'lock_sha256': LOCK_SHA256,
            'asset_snapshot': None, 'load': None, 'load_only_qualified': False, **HOLDS}


def validate_receipt(value, *, revision, sources):
    from nli_model_load_probe import verify_report

    require(type(value) is dict and set(value) == set(_receipt(revision)), 'load_receipt_shape')
    require(snapshot._hex(revision, 40) and set(sources) == set(SOURCE_FILES)
            and all(snapshot._hex(digest, 64) for digest in sources.values())
            and type(value['schema_version']) is int and value['schema_version'] == 1
            and value['scope'] == 'nli_model_load_canary' and value['disposition'] == 'loaded_and_released'
            and value['reason'] is None and value['source_revision'] == revision
            and value['source_files_sha256'] == sources and value['image'] == IMAGE
            and value['image_config'] == IMAGE_CONFIG and value['lock_sha256'] == LOCK_SHA256
            and value['load_only_qualified'] is True and all(value[key] is False for key in HOLDS),
            'load_receipt_binding')
    snapshot.validate_receipt(value['asset_snapshot'], revision=revision,
                              source_files_sha256={key: sources[key] for key in snapshot.SOURCE_FILES})
    load = value['load']
    require(type(load) is dict and set(load) == {'report', 'installed_tree', 'container'}, 'load_receipt_shape')
    container = load['container']
    require(type(container) is dict and set(container) == {'id', 'configuration_verified', 'exit_code', 'oom_killed', 'removed'}
            and snapshot._hex(container['id'], 64) and container['configuration_verified'] is True
            and type(container['exit_code']) is int and container['exit_code'] == 0
            and container['oom_killed'] is False and container['removed'] is True, 'container_receipt')
    verify_report(load['report'], LOCK.read_bytes(), MANIFEST.read_bytes(), load['installed_tree'])


def run(*, revision, temp_parent, installed, container_name, command=native):
    result = _receipt(revision)
    loaded = None
    cleanup_uncertain = False
    try:
        require(snapshot._hex(revision, 40), 'invalid_source_revision')
        parent, installed = _path(temp_parent), _path(installed)
        info = parent.stat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and not info.st_mode & 0o077, 'private_parent_required')
        require(not installed.is_relative_to(ROOT) and installed.is_dir()
                and installed.stat().st_uid == os.geteuid(), 'invalid_installed_tree')
        sources = source_hashes()
        require(sources['tooling/nli-runtime-candidate.lock'] == LOCK_SHA256, 'unqualified_runtime_lock')
        verify_image(command=command)
        result['source_files_sha256'] = sources

        def consume(assets):
            nonlocal loaded, cleanup_uncertain
            try:
                loaded = load_snapshot(installed, assets, container_name, command=command)
            except LoadError as error:
                cleanup_uncertain = str(error) == 'container_cleanup_failed'
                raise

        receipt = snapshot.run(revision=revision, temp_parent=parent, _consume_verified=consume)
        result['asset_snapshot'] = receipt
        snapshot.validate_receipt(receipt, revision=revision,
                                  source_files_sha256={key: sources[key] for key in snapshot.SOURCE_FILES})
        require(loaded is not None and source_hashes() == sources, 'load_or_source_unverified')
        result.update(load=loaded, disposition='loaded_and_released', load_only_qualified=True)
        validate_receipt(result, revision=revision, sources=sources)
    except Exception as error:
        result.update(disposition='held', load_only_qualified=False,
                      reason=str(error) if isinstance(error, LoadError) else 'model_load_unqualified')
        if result['asset_snapshot'] is not None:
            result['model_retained'] = result['asset_snapshot']['model_retained'] or cleanup_uncertain
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--temp-parent', type=Path, required=True)
    parser.add_argument('--installed', type=Path, required=True)
    parser.add_argument('--container-name', required=True)
    result = run(**vars(parser.parse_args(argv)))
    encoded = snapshot.canonical_json(result)
    if len(encoded) + 1 > MAX_REPORT:
        # A process-wide file-size rlimit would also cap the streamed model
        # assets. Bound this specific public output before writing any bytes.
        retained = result.get('model_retained') is not False
        result = _receipt(None)
        result.update(reason='report_size', model_retained=retained)
        encoded = snapshot.canonical_json(result)
    print(encoded.decode('utf-8'))
    return 0 if result['load_only_qualified'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
