#!/usr/bin/env python3
"""Supervise one fixed synthetic check outside the installed Git verifier process."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import tempfile
import time
from types import MappingProxyType

import bounded_process
import merge_conflict_canary as canary
import merge_conflict_external_probe as probe


ROOT = Path(__file__).resolve().parents[1]
IMAGE = 'docker.io/library/python@sha256:3c5426211a36454d7a58b31e306cfefaac2c63b016e9f1a067b652ec602a4d15'
OWNER_LABEL = 'repository-standards.external-check-owner'
CHECKS, CONTROLS = probe.CHECKS, probe.CONTROLS
MAX_REPORT = 65536
CONTAINER_ENV = ('HOME=/tmp', 'TMPDIR=/tmp', 'PYTHONDONTWRITEBYTECODE=1',
                 'PYTHONNOUSERSITE=1', 'PYTHONSAFEPATH=1')
SOURCE_PATHS = tuple(sorted(set(canary.SOURCE_PATHS) | {
    'scripts/merge_conflict_external_check.py', 'scripts/merge_conflict_external_probe.py',
    'tests/test_merge_conflict_external_check.py',
    'tests/test_bounded_process.py',
    '.github/workflows/merge-conflict-qualification.yml',
    'security/offline-ai/provision/base-images.json',
}))


class ExternalCheckError(ValueError):
    """Fixed diagnostic without provider, candidate or environment contents."""


def require(condition, reason):
    if not condition:
        raise ExternalCheckError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _runtime(profile):
    """Only fixed, source-owned synthetic checkers are executable."""
    if profile == 'python':
        return {'image': IMAGE, 'entrypoint': 'python', 'checker': '/check.py',
                'args': ['-I', '-S', '-B', '/check.py'], 'environment': CONTAINER_ENV,
                'checks': CHECKS, 'controls': CONTROLS, 'timeout': 30}
    if profile == 'npm':
        import merge_conflict_npm_canary as npm
        return {'image': npm.IMAGE, 'entrypoint': 'node', 'checker': '/check.cjs',
                'args': ['/check.cjs'], 'environment': ('HOME=/tmp', 'TMPDIR=/tmp'),
                'checks': npm.CHECKS, 'controls': npm.CONTROLS, 'timeout': 90}
    if profile == 'uv':
        import merge_conflict_uv_canary as uv
        return {'image': uv.IMAGE, 'entrypoint': 'python', 'checker': '/check.py',
                'args': ['-I', '-S', '-B', '/check.py', '--inside'], 'environment': CONTAINER_ENV,
                'checks': uv.CHECKS, 'controls': uv.CONTROLS, 'timeout': 90}
    raise ExternalCheckError('runtime_profile')


def capture(tree_sha, files, read_blob):
    """Consume only the verifier's bounded immutable view, never consumer commands."""
    require(type(tree_sha) is str and re.fullmatch('[0-9a-f]{40}', tree_sha)
            and type(files) in (dict, MappingProxyType) and set(files) == probe.PATHS, 'fixture_inventory')
    contents, manifest, tree = {}, {}, bytearray()
    try:
        for name in sorted(probe.PATHS):
            entry = files[name]
            require(type(entry) is tuple and len(entry) == 3 and entry[:2] == ('100644', 'blob'),
                    'fixture_mode')
            raw = read_blob(name)
            require(type(raw) is bytes and len(raw) <= 4096, 'fixture_content_budget')
            oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            require(oid == entry[2], 'fixture_blob_identity')
            tree.extend(b'100644 ' + name.encode() + b'\0' + bytes.fromhex(oid))
            contents[name] = raw
            manifest[name] = {'blob': oid, 'bytes': len(raw), 'sha256': sha(raw)}
    except ExternalCheckError:
        raise
    except Exception:
        raise ExternalCheckError('fixture_unavailable') from None
    actual = hashlib.sha1(b'tree ' + str(len(tree)).encode() + b'\0' + tree).hexdigest()
    require(actual == tree_sha, 'fixture_tree_identity')
    return {'tree_sha': tree_sha, 'files': manifest, 'contents': contents}


def native(args, *, config, timeout=15):
    env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LC_ALL': 'C', 'HOME': str(config)}
    return bounded_process.run_bounded(['docker', '--config', str(config), *args],
                                       env=env, limit=MAX_REPORT, timeout=timeout)


def decoded(raw):
    try:
        require(type(raw) is bytes and len(raw) <= MAX_REPORT, 'invalid_native_report')
        return json.loads(raw, object_pairs_hook=probe.pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, RecursionError):
        raise ExternalCheckError('invalid_native_report') from None


def _report_fields(profile):
    _runtime(profile)
    fields = {'schema_version', 'tree_sha', 'manifest_sha256', 'check_source_sha256', 'checks', 'controls'}
    if profile == 'uv':
        return fields | {'toolchain', 'lockfile_sha256', 'failure'}
    return fields | {'toolchain', 'lockfile_sha256'} if profile == 'npm' else fields


def decode_report(raw, *, profile='python'):
    report = decoded(raw)
    require(type(report) is dict and set(report) == _report_fields(profile), 'invalid_check_report')
    return report


def verify_report(report, expected, *, profile='python'):
    runtime = _runtime(profile)
    require(type(report) is dict and set(report) == _report_fields(profile)
            and type(report.get('schema_version')) is int
            and report['schema_version'] == 1
            and all(report.get(key) == value for key, value in expected.items()), 'check_binding')
    checks, controls = report.get('checks'), report.get('controls')
    require(type(checks) is dict and set(checks) == set(runtime['checks'])
            and all(type(value) is bool for value in checks.values()), 'check_inventory')
    require(type(controls) is dict and set(controls) == set(runtime['controls'])
            and all(type(value) is bool for value in controls.values()), 'container_probe_failed')
    if profile == 'uv' and report['failure'] is not None:
        import merge_conflict_uv_canary as uv
        failure = report['failure']
        require(type(failure) is str and failure in uv.FAILURES
                and all(value is False for value in checks.values())
                and report['toolchain'] is None and report['lockfile_sha256'] is None,
                'uv_report_identity')
        require((failure == 'controls_unavailable' and not any(controls.values()))
                or (failure == 'container_controls' and not all(controls.values()))
                or (failure not in ('controls_unavailable', 'container_controls') and all(controls.values())),
                'uv_report_identity')
        return checks
    require(all(value is True for value in controls.values()), 'container_probe_failed')
    if profile == 'npm':
        import merge_conflict_npm_canary as npm
        require(npm.toolchain_valid(report['toolchain'])
                and type(report['lockfile_sha256']) is str
                and re.fullmatch('[0-9a-f]{64}', report['lockfile_sha256']), 'npm_report_identity')
    if profile == 'uv':
        import merge_conflict_uv_canary as uv
        require(uv.toolchain_valid(report['toolchain'])
                and type(report['lockfile_sha256']) is str
                and re.fullmatch('[0-9a-f]{64}', report['lockfile_sha256']), 'uv_report_identity')
    return checks


def container_args(name, owner, view, checker, *, deadline=False, profile='python'):
    runtime = _runtime(profile)
    require(not deadline or profile == 'python', 'unsupported_deadline_profile')
    require(re.fullmatch(r'merge-check-[a-z0-9-]{1,64}', name) is not None
            and re.fullmatch('[0-9a-f]{32}', owner) is not None, 'container_identity')
    args = ['create', '--name', name, '--label', OWNER_LABEL + '=' + owner,
            '--pull=never', '--platform=linux/amd64', '--network=none', '--read-only',
            '--cap-drop=ALL', '--security-opt=no-new-privileges', '--user=65534:65534',
            '--pids-limit=32', '--memory=256m', '--memory-swap=256m', '--cpus=1',
            '--ipc=none', '--log-driver=none',
            '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777']
    for value in runtime['environment']:
        args += ['--env', value]
    for source, target in [(view, '/candidate'), (checker, runtime['checker'])]:
        require(source.is_absolute() and source.resolve() == source, 'unsafe_fixture_path')
        args += ['--mount', f'type=bind,src={source},dst={target},readonly']
    return args + ['--entrypoint', runtime['entrypoint'], runtime['image'], *runtime['args']] + (
        ['--deadline'] if deadline else [])


def owned(value, identifier, name, owner):
    require(type(value) is list and len(value) == 1 and type(value[0]) is dict, 'container_ownership')
    item = value[0]
    config = item.get('Config')
    require(type(config) is dict and type(config.get('Labels')) is dict
            and item.get('Id') == identifier and item.get('Name') == '/' + name
            and config['Labels'].get(OWNER_LABEL) == owner,
            'container_ownership')
    return item


def inspect_container(value, *, identifier, name, owner, view, checker, image_id,
                      image_env, phase, deadline=False, profile='python'):
    runtime = _runtime(profile)
    require(not deadline or profile == 'python', 'unsupported_deadline_profile')
    item = owned(value, identifier, name, owner)
    host, config, state = (item.get(key, {}) for key in ('HostConfig', 'Config', 'State'))
    require(all(type(value) is dict for value in (host, config, state)), 'container_shape')
    require(item.get('Image') == image_id, 'container_image_identity')
    environment = config.get('Env')
    require(type(environment) is list and all(type(row) is str and '=' in row for row in environment)
            and len({row.split('=', 1)[0] for row in environment}) == len(environment)
            and dict(row.split('=', 1) for row in environment)
            == dict(image_env, **dict(row.split('=', 1) for row in runtime['environment']))
            and config.get('Entrypoint') == [runtime['entrypoint']]
            and config.get('Cmd') == runtime['args'] + (['--deadline'] if deadline else []),
            'container_command_or_environment')
    require(host.get('NetworkMode') == 'none' and host.get('ReadonlyRootfs') is True
            and host.get('Privileged') is False and host.get('CapDrop') == ['ALL']
            and host.get('CapAdd') in (None, []) and host.get('SecurityOpt') == ['no-new-privileges']
            and type(host.get('Memory')) is int and host['Memory'] == 268435456
            and type(host.get('MemorySwap')) is int and host['MemorySwap'] == 268435456
            and type(host.get('PidsLimit')) is int and host['PidsLimit'] == 32
            and type(host.get('NanoCpus')) is int and host['NanoCpus'] == 1000000000
            and host.get('IpcMode') == 'none' and host.get('PidMode') == ''
            and host.get('Devices') in (None, []) and host.get('DeviceRequests') in (None, [])
            and type(host.get('LogConfig')) is dict and host['LogConfig'].get('Type') == 'none'
            and host.get('Tmpfs') == {'/tmp': 'rw,noexec,nosuid,nodev,size=16m,mode=1777'}
            and config.get('User') == '65534:65534', 'container_controls')
    expected = {'/candidate': str(view), runtime['checker']: str(checker)}
    mounts = item.get('Mounts')
    require(type(mounts) is list and len(mounts) == 2
            and len({row.get('Destination') for row in mounts if type(row) is dict}) == 2
            and all(type(row) is dict and row.get('Type') == 'bind' and row.get('RW') is False
                    and expected.get(row.get('Destination')) == row.get('Source') for row in mounts),
            'container_mounts')
    require(phase in ('created', 'exited', 'running') and state.get('Status') == phase
            and state.get('Running') is (phase == 'running') and state.get('OOMKilled') is False,
            'container_state')
    if phase == 'exited':
        require(type(state.get('ExitCode')) is int and state['ExitCode'] == 0
                and state.get('Error') == '', 'container_exit')


def remove(identifier, *, command):
    try:
        command(['rm', '-f', identifier])
        require(not command(['ps', '-aq', '--no-trunc', '--filter', 'id=' + identifier]).strip(),
                'container_cleanup_failed')
    except Exception:
        raise ExternalCheckError('container_cleanup_failed') from None


def recover_remove(name, owner, *, command):
    try:
        raw = command(['ps', '-aq', '--no-trunc', '--filter', 'name=^/' + name + '$']).strip()
        if not raw:
            return
        identifier = raw.decode('ascii')
        require(re.fullmatch('[0-9a-f]{64}', identifier) is not None, 'container_cleanup_failed')
        owned(decoded(command(['inspect', identifier])), identifier, name, owner)
        remove(identifier, command=command)
    except Exception:
        raise ExternalCheckError('container_cleanup_failed') from None


def _image(command, *, profile='python'):
    runtime = _runtime(profile)
    image = runtime['image']
    value = decoded(command(['image', 'inspect', '--format', '{{json .}}', image]))
    require(type(value) is dict and type(value.get('Id')) is str
            and re.fullmatch(r'sha256:[0-9a-f]{64}', value['Id'])
            and type(value.get('RepoDigests')) is list
            and any(type(ref) is str and ref.split('@')[-1] == image.split('@')[-1]
                    and ref.split('@')[0] in (runtime['entrypoint'], image.split('@')[0])
                    for ref in value['RepoDigests']), 'runtime_image_identity')
    require(type(value.get('Config')) is dict, 'runtime_environment')
    environment = value['Config'].get('Env')
    require(type(environment) is list and all(type(row) is str and '=' in row for row in environment)
            and len({row.split('=', 1)[0] for row in environment}) == len(environment), 'runtime_environment')
    environment = dict(row.split('=', 1) for row in environment)
    if profile in ('python', 'uv'):
        require(set(environment) <= {'PATH', 'LANG', 'GPG_KEY', 'PYTHON_VERSION', 'PYTHON_SHA256',
                                     'PYTHON_PIP_VERSION', 'PYTHON_GET_PIP_URL', 'PYTHON_GET_PIP_SHA256'}
                and environment.get('PYTHON_VERSION') == '3.15.2', 'runtime_environment')
    else:
        require(set(environment) <= {'PATH', 'NODE_VERSION', 'YARN_VERSION'}
                and re.fullmatch(r'24\.\d+\.\d+', environment.get('NODE_VERSION', '')),
                'runtime_environment')
    return value['Id'], environment


def execute(snapshot, check_bytes, *, command=None, deadline=False, clock=time.monotonic, profile='python'):
    """One private materialization and owned container; no caller-supplied command CLI."""
    runtime = _runtime(profile)
    require(not deadline or profile == 'python', 'unsupported_deadline_profile')
    if profile == 'npm':
        import merge_conflict_npm_canary as npm
        require(snapshot == npm.build_snapshot(), 'npm_fixture_identity')
        require(check_bytes == (ROOT / npm.CHECKER).read_bytes(), 'npm_checker_identity')
    if profile == 'uv':
        import merge_conflict_uv_canary as uv
        try:
            require(snapshot == uv.build_snapshot(snapshot['contents']['uv']), 'uv_fixture_identity')
        except (uv.UvHold, KeyError, TypeError, ValueError):
            raise ExternalCheckError('uv_fixture_identity') from None
        require(check_bytes == (ROOT / uv.CHECKER).read_bytes(), 'uv_checker_identity')
    with tempfile.TemporaryDirectory(prefix='merge-external-check-') as directory:
        parent = Path(directory)
        view, checker, config = parent / 'view', parent / runtime['checker'].lstrip('/'), parent / 'docker'
        view.mkdir()
        config.mkdir(mode=0o700)
        manifest = {'schema_version': 1, 'tree_sha': snapshot['tree_sha'], 'files': snapshot['files'],
                    'check_source_sha256': sha(check_bytes)}
        raw = canonical(manifest)
        expected = {'tree_sha': snapshot['tree_sha'], 'manifest_sha256': sha(raw),
                    'check_source_sha256': sha(check_bytes)}
        payloads = {view / name: value for name, value in snapshot['contents'].items()}
        payloads.update({view / 'inputs.json': raw, checker: check_bytes})
        for path, data in payloads.items():
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o444), 'wb') as stream:
                stream.write(data)
            path.chmod(0o555 if profile == 'uv' and path == view / 'uv' else 0o444)
        view.chmod(0o555)
        if command is None:
            def command(args, *, timeout=15):
                return native(args, config=config, timeout=timeout)
        owner = secrets.token_hex(16)
        name = 'merge-check-' + owner
        identifier, attempted = None, False
        try:
            require(not command(['ps', '-aq', '--no-trunc', '--filter', 'name=^/' + name + '$']).strip(),
                    'container_name_in_use')
            image_id, image_env = _image(command, profile=profile)
            attempted = True
            identifier_raw = command(container_args(name, owner, view, checker, deadline=deadline, profile=profile))
            candidate = identifier_raw.strip().decode('ascii')
            require(re.fullmatch('[0-9a-f]{64}', candidate) is not None, 'container_identity')
            observed = decoded(command(['inspect', candidate]))
            owned(observed, candidate, name, owner)
            identifier = candidate
            identity = dict(identifier=identifier, name=name, owner=owner, view=view, checker=checker,
                            image_id=image_id, image_env=image_env, deadline=deadline, profile=profile)
            inspect_container(observed, **identity, phase='created')
            if deadline:
                start = clock()
                refused = False
                try:
                    command(['start', '--attach', identifier], timeout=2)
                except bounded_process.ProcessTimeout:
                    refused = True
                elapsed = clock() - start
                require(refused and 1.8 <= elapsed < 15, 'deadline_not_observed')
                inspect_container(decoded(command(['inspect', identifier])), **identity, phase='running')
                result = {**expected, 'deadline_cutoff_observed': True, 'elapsed_seconds': elapsed}
            else:
                raw_report = command(['start', '--attach', identifier], timeout=runtime['timeout'])
                report = decode_report(raw_report, profile=profile)
                inspect_container(decoded(command(['inspect', identifier])), **identity, phase='exited')
                checks = verify_report(report, expected, profile=profile)
                result = {**expected, 'checks': checks, 'controls': report['controls'],
                          'report_sha256': sha(raw_report)}
                if profile == 'npm':
                    require(report['toolchain']['node'] == 'v' + image_env['NODE_VERSION'], 'runtime_version_mismatch')
                    result.update(toolchain=report['toolchain'], lockfile_sha256=report['lockfile_sha256'])
                if profile == 'uv':
                    if report['failure'] is None:
                        require(report['toolchain']['python'] == image_env['PYTHON_VERSION'], 'runtime_version_mismatch')
                    result.update(toolchain=report['toolchain'], lockfile_sha256=report['lockfile_sha256'],
                                  failure=report['failure'])
            require(all(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
                        and path.read_bytes() == data for path, data in payloads.items()), 'fixture_changed')
            result.update(runtime_image=runtime['image'], runtime_image_id=image_id,
                          container_configuration_verified=True, container_removed=True)
            return result
        finally:
            try:
                if identifier is not None:
                    remove(identifier, command=command)
                elif attempted:
                    recover_remove(name, owner, command=command)
            finally:
                view.chmod(0o700)


def source_binding(revision, *, profile='python'):
    runtime = _runtime(profile)
    require(type(revision) is str and re.fullmatch('[0-9a-f]{40}', revision), 'immutable_revision_required')
    catalog = json.loads((ROOT / 'security/offline-ai/provision/base-images.json').read_bytes())
    require(catalog['python']['reference'] == IMAGE and catalog['python']['expected_version'] == '3.15.2',
            'runtime_catalog_identity')
    paths = SOURCE_PATHS
    if profile == 'npm':
        require(catalog['node']['reference'] == runtime['image'] and catalog['node']['expected_major'] == 24,
                'runtime_catalog_identity')
        paths = tuple(sorted(set(paths) | {'scripts/merge_conflict_npm_canary.py',
                                          'scripts/merge_conflict_npm_probe.cjs',
                                          'tests/test_merge_conflict_npm_canary.py',
                                          'tests/test_merge_conflict_npm_profile.py'}))
    if profile == 'uv':
        require(catalog['python']['reference'] == runtime['image'], 'runtime_catalog_identity')
        paths = tuple(sorted(set(paths) | {'scripts/merge_conflict_uv_canary.py',
                                          'tests/test_merge_conflict_uv_canary.py',
                                          'tests/test_merge_conflict_uv_profile.py'}))
    result = {}
    for name in paths:
        path = ROOT / name
        require(stat.S_ISREG(path.lstat().st_mode) and path.stat().st_nlink == 1, 'unsafe_source')
        raw = path.read_bytes()
        committed = subprocess.check_output(['git', '-C', str(ROOT), 'show', revision + ':' + name],
                                            env=canary._environment(), stderr=subprocess.DEVNULL, timeout=15)
        require(raw == committed, 'source_revision_mismatch')
        result[name] = sha(raw)
    return result


def run(revision):
    report = {'schema_version': 1, 'scope': 'fixed_synthetic_external_check', 'source_revision': revision,
              'passed': False, 'failure': None, 'consumer_suite_verified': False, 'sandbox_qualified': False,
              'evidence_authenticated': False, 'model_inference_executed': False,
              'write_authorized': False, 'merge_authorized': False}
    try:
        sources = source_binding(revision)
        report.update(source_sha256=sources, source_binding_verified_before=True,
                      source_binding_verified_after=False)
        require(os.environ.get('MERGE_CHECK_HOST_ONLY') == 'synthetic-host-marker', 'host_marker_missing')
        checker = (ROOT / 'scripts/merge_conflict_external_probe.py').read_bytes()
        require(sha(checker) == sources['scripts/merge_conflict_external_probe.py'], 'check_source_changed')
        executions, snapshots, failures = [], [], []
        report['external_checks'] = executions

        def external_oracle(tree, files, read_blob):
            snapshot = capture(tree, files, read_blob)
            try:
                observed = execute(snapshot, checker)
            except ExternalCheckError as error:
                failures.append(str(error))
                raise
            except bounded_process.ProcessError:
                failures.append('container_command_unavailable')
                raise
            snapshots.append(snapshot)
            executions.append(observed)
            return observed['checks']

        installed = canary.run_installed_canary(revision, verifier=external_oracle)
        report['installed_canary'] = installed
        require(installed['passed'] and installed.get('source_revision') == revision
                and installed.get('installed_form_verified') is True
                and installed.get('installation_released') is True
                and len(installed.get('checks', {})) == 24
                and all(value is True for value in installed['checks'].values())
                and len(executions) == 2,
                failures[0] if failures else 'installed_external_check_failed')
        # A type-confused state has a valid, independently bound Git tree but
        # must fail the external task oracle. It is still the fixed fixture.
        contents = dict(snapshots[0]['contents'], **{'state.json': b'{"alpha":true,"beta":2}\n'})
        entries, tree = {}, bytearray()
        for name, data in sorted(contents.items()):
            oid = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            entries[name] = ('100644', 'blob', oid)
            tree.extend(b'100644 ' + name.encode() + b'\0' + bytes.fromhex(oid))
        tree_sha = hashlib.sha1(b'tree ' + str(len(tree)).encode() + b'\0' + tree).hexdigest()
        rejected = execute(capture(tree_sha, entries, contents.__getitem__), checker)
        require(rejected['checks'] == {'state_intents': False, 'nonconflicting_files': True,
                                       'exact_inventory': True}, 'counterexample_not_rejected')
        deadline = execute(snapshots[0], checker, deadline=True)
        require(source_binding(revision) == sources, 'source_changed')
        report.update(passed=True, source_binding_verified_after=True,
                      external_checks=executions, rejected_counterexample=rejected,
                      deadline_probe=deadline, host_marker_present=True,
                      synthetic_container_controls_observed=True)
    except ExternalCheckError as error:
        report['failure'] = str(error)
    except (bounded_process.ProcessError, OSError, ValueError,
            KeyError, TypeError, subprocess.SubprocessError):
        report['failure'] = 'external_synthetic_qualification_failed'
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    result = run(args.revision)
    canary.save_report(args.output, result)
    print(json.dumps({'passed': result['passed'], 'scope': result['scope']}))
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
