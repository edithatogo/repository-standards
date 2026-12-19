"""Fixed offline uv lockfile fixture using the shared isolated F04 supervisor."""
import argparse
import base64
import errno
import hashlib
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

IMAGE = 'docker.io/library/python@sha256:3c5426211a36454d7a58b31e306cfefaac2c63b016e9f1a067b652ec602a4d15'
WHEEL_SHA256 = '82b46db718763bf742e986ebbc7a30ca33648957a0dcad34382970b992f5e900'
BINARY_SHA256 = '0f5df130fecf3c712e7c67fe1ea635b1d0a8d468242f8caaf4d364ecf31e04e8'
BINARY_SIZE = 54791872
MEMBER = 'uv-0.10.0.data/scripts/uv'
VERSION = '0.10.0'
ROOT = Path(__file__).resolve().parent.parent
CHECKER = 'scripts/merge_conflict_uv_canary.py'
CHECKS = ('seed_lock_valid', 'stale_locked_rejected', 'regeneration_succeeded', 'regeneration_repeatable',
          'missing_dependency_rejected', 'locked_install_verified', 'lock_unchanged',
          'independent_test_passed', 'negative_test_rejected')
FAILURES = frozenset(('container_controls', 'controls_unavailable', 'tool_binary_identity',
                      'tool_version', 'command_result', 'command_timeout', 'command_unavailable',
                      'seed_lock_failed', 'lockfile_size', 'locked_sync_failed', 'fixture_execution_failed'))
HOST_FAILURES = FAILURES | frozenset(('source_revision_mismatch', 'immutable_revision_required',
                                    'runtime_catalog_identity', 'unsafe_source', 'check_source_changed',
                                    'tool_archive_size', 'tool_archive_identity', 'tool_member_identity',
                                    'uv_fixture_identity', 'uv_checker_identity', 'uv_fixture_failed',
                                    'source_changed', 'runtime_image_identity', 'runtime_environment',
                                    'container_ownership', 'container_identity', 'container_controls',
                                    'container_command_or_environment', 'container_mounts',
                                    'container_exit', 'container_state', 'container_cleanup_failed',
                                    'container_probe_failed', 'invalid_native_report',
                                    'invalid_check_report', 'check_binding', 'check_inventory',
                                    'uv_report_identity', 'runtime_version_mismatch',
                                    'fixture_changed', 'process_unavailable', 'process_timeout'))
CONTROLS = ('python_runtime', 'nonroot', 'no_capabilities', 'no_new_privileges', 'seccomp',
            'private_pid_namespace', 'readonly_mounts', 'network_denied', 'credential_environment_absent',
            'memory_limit', 'swap_limit', 'pid_limit', 'cpu_limit')


class UvHold(ValueError):
    """Fixed diagnostic without dependency content or command output."""


def require(condition, reason):
    if not condition:
        raise UvHold(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def oid(kind, raw):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def wheel_name(version):
    return f'fixture_alpha-{version}-py3-none-any.whl'


FILES = ('before.toml', 'after.toml', wheel_name('1.0.0'), wheel_name('2.0.0'), 'uv')


def _wheel(version):
    dist = f'fixture_alpha-{version}.dist-info'
    content = {'fixture_alpha/__init__.py': f'VERSION = {version!r}\n'.encode(),
               f'{dist}/METADATA': f'Metadata-Version: 2.1\nName: fixture-alpha\nVersion: {version}\n'.encode(),
               f'{dist}/WHEEL': b'Wheel-Version: 1.0\nGenerator: fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n'}
    content[f'{dist}/RECORD'] = (''.join(
        f'{name},sha256={base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")},{len(raw)}\n'
        for name, raw in sorted(content.items())) + f'{dist}/RECORD,,\n').encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name, raw in sorted(content.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw)
    return output.getvalue()


def fixture_contents():
    contents = {}
    for name, version in [('before.toml', '1.0.0'), ('after.toml', '2.0.0')]:
        contents[name] = (f'[project]\nname="fixture-root"\nversion="1.0.0"\nrequires-python=">=3.13"\n'
                          f'dependencies=["fixture-alpha=={version}"]\n[tool.uv]\npackage=false\n').encode()
        contents[wheel_name(version)] = _wheel(version)
    return contents


def extract_tool(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 25 * 1024 * 1024,
            'tool_archive_size')
    raw = path.read_bytes()
    require(sha(raw) == WHEEL_SHA256, 'tool_archive_identity')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = [x for x in archive.infolist() if x.filename == MEMBER]
        require(len(members) == 1 and members[0].file_size == BINARY_SIZE, 'tool_member_identity')
        binary = archive.read(members[0])
    require(len(binary) == BINARY_SIZE and sha(binary) == BINARY_SHA256, 'tool_binary_identity')
    return binary


def build_snapshot(binary):
    require(type(binary) is bytes and len(binary) == BINARY_SIZE and sha(binary) == BINARY_SHA256,
            'tool_binary_identity')
    contents = {**fixture_contents(), 'uv': binary}
    files, tree = {}, bytearray()
    for name, raw in sorted(contents.items()):
        blob = oid('blob', raw)
        tree.extend((b'100755 ' if name == 'uv' else b'100644 ') + name.encode() + b'\0' + bytes.fromhex(blob))
        files[name] = {'blob': blob, 'bytes': len(raw), 'sha256': sha(raw)}
    return {'tree_sha': oid('tree', tree), 'files': files, 'contents': contents}


def read_snapshot(view, checker):
    require({p.name for p in view.iterdir()} == set(FILES) | {'inputs.json'}, 'fixture_inventory')
    manifest_raw = (view / 'inputs.json').read_bytes()
    require(len(manifest_raw) <= 8192, 'manifest_budget')
    manifest = json.loads(manifest_raw)
    contents = {}
    for name in FILES:
        path = view / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= (
            BINARY_SIZE if name == 'uv' else 4096), 'fixture_content')
        contents[name] = path.read_bytes()
    snapshot = build_snapshot(contents['uv'])
    expected = {'schema_version': 1, 'tree_sha': snapshot['tree_sha'], 'files': snapshot['files'],
                'check_source_sha256': sha(checker.read_bytes())}
    require(contents == snapshot['contents'] and manifest == expected and manifest_raw == canonical(expected),
            'fixture_binding')
    return snapshot, {'tree_sha': snapshot['tree_sha'], 'manifest_sha256': sha(manifest_raw),
                      'check_source_sha256': expected['check_source_sha256']}


def _valid_lock(raw, version):
    value = tomllib.loads(raw.decode('utf-8'))
    rows = value.get('package', [])
    if len(rows) != 2 or {row.get('name') for row in rows} != {'fixture-alpha', 'fixture-root'}:
        return False
    dep, root = ({row['name']: row for row in rows}[name] for name in ('fixture-alpha', 'fixture-root'))
    return (value.get('version') == 1 and value.get('requires-python') == '>=3.13'
            and dep.get('version') == version and dep.get('source') == {'registry': 'wheels'}
            and dep.get('wheels') == [{'path': wheel_name(version)}]
            and root.get('version') == '1.0.0' and root.get('source') == {'virtual': '.'}
            and root.get('dependencies') == [{'name': 'fixture-alpha'}]
            and root.get('metadata') == {'requires-dist': [{'name': 'fixture-alpha', 'specifier': '==' + version}]})


def run_fixture(tool, scratch):
    """Fixed command inventory, no arbitrary manifest, package or test input."""
    require(tool.is_file() and not tool.is_symlink() and tool.stat().st_size == BINARY_SIZE
            and sha(tool.read_bytes()) == BINARY_SHA256, 'tool_binary_identity')
    contents = fixture_contents()
    python = sys.executable
    env = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': str(scratch), 'TMPDIR': str(scratch),
           'LC_ALL': 'C', 'UV_PYTHON_DOWNLOADS': 'never', 'UV_NO_PROGRESS': '1'}

    def run(argv, cwd):
        result = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=10)
        require(len(result.stdout) + len(result.stderr) <= 65536 and result.returncode >= 0, 'command_result')
        return result

    version = run([str(tool), '--version'], scratch)
    require(version.returncode == 0 and version.stdout.split()[:2] == [b'uv', VERSION.encode()], 'tool_version')

    def workspace(name, manifest, lock=None, missing=False):
        root = scratch / name
        root.mkdir()
        (root / 'wheels').mkdir()
        (root / 'pyproject.toml').write_bytes(contents[manifest])
        for filename in (wheel_name('1.0.0'), wheel_name('2.0.0')):
            if not (missing and filename == wheel_name('2.0.0')):
                (root / 'wheels' / filename).write_bytes(contents[filename])
        if lock is not None:
            (root / 'uv.lock').write_bytes(lock)
        return root

    def command(root, *args):
        return run([str(tool), *args, '--offline', '--no-index', '--find-links', 'wheels',
                    '--no-config', '--no-cache', '--no-build', '--no-python-downloads',
                    '--python', python], root)

    def read_lock(root):
        file = root / 'uv.lock'
        require(file.is_file() and not file.is_symlink() and file.stat().st_size <= 16384, 'lockfile_size')
        return file.read_bytes()

    def unchanged(root, manifest):
        return ((root / 'pyproject.toml').read_bytes() == contents[manifest] and all(
            (root / 'wheels' / name).read_bytes() == contents[name]
            for name in (wheel_name('1.0.0'), wheel_name('2.0.0'))))

    seed = workspace('seed', 'before.toml')
    require(command(seed, 'lock').returncode == 0, 'seed_lock_failed')
    old = read_lock(seed)
    seed_valid = _valid_lock(old, '1.0.0') and unchanged(seed, 'before.toml')
    stale = workspace('stale', 'after.toml', old)
    rejection = command(stale, 'sync', '--locked', '--no-install-project')
    stale_refused = (rejection.returncode == 1 and b'needs to be updated' in rejection.stderr
                     and b'--locked' in rejection.stderr and read_lock(stale) == old)
    regenerated = []
    regen_ok = True
    for name in ('regen-a', 'regen-b'):
        root = workspace(name, 'after.toml', old)
        result = command(root, 'lock')
        raw = read_lock(root)
        regenerated.append(raw)
        regen_ok = regen_ok and result.returncode == 0 and _valid_lock(raw, '2.0.0') and unchanged(root, 'after.toml')
    missing = workspace('missing', 'after.toml', old, missing=True)
    absent = command(missing, 'lock')
    missing_refused = (absent.returncode == 1 and b'No solution found' in absent.stderr
                       and b'fixture-alpha==2.0.0' in absent.stderr and read_lock(missing) == old)
    fresh = workspace('fresh', 'after.toml', regenerated[0])
    synced = command(fresh, 'sync', '--locked', '--no-install-project')
    require(synced.returncode == 0, 'locked_sync_failed')
    assertion = ('import fixture_alpha,sys;from importlib.metadata import version;'
                 'assert fixture_alpha.VERSION==version("fixture-alpha")==sys.argv[1]')
    installed_python = str(fresh / '.venv/bin/python')
    positive = run([installed_python, '-I', '-B', '-c', assertion, '2.0.0'], fresh)
    negative = run([installed_python, '-I', '-B', '-c', assertion, '1.0.0'], fresh)
    return {'toolchain': {'python': '.'.join(map(str, sys.version_info[:3])), 'uv': VERSION},
            'lockfile_sha256': sha(regenerated[0]), 'checks': dict(zip(CHECKS, (
                seed_valid, stale_refused, regen_ok, regenerated[0] == regenerated[1], missing_refused,
                synced.returncode == 0, read_lock(fresh) == regenerated[0] and unchanged(fresh, 'after.toml'),
                positive.returncode == 0, negative.returncode == 1 and b'AssertionError' in negative.stderr)))}


def toolchain_valid(value):
    return type(value) is dict and value == {'python': '3.15.2', 'uv': VERSION}


def qualify_outcome(observed, tree_sha):
    return (type(observed) is dict and observed.get('tree_sha') == tree_sha
            and observed.get('runtime_image') == IMAGE
            and type(observed.get('runtime_image_id')) is str
            and re.fullmatch(r'sha256:[0-9a-f]{64}', observed['runtime_image_id']) is not None
            and observed.get('container_configuration_verified') is True
            and observed.get('container_removed') is True and 'failure' in observed and observed['failure'] is None
            and toolchain_valid(observed.get('toolchain'))
            and type(observed.get('lockfile_sha256')) is str
            and re.fullmatch(r'[0-9a-f]{64}', observed['lockfile_sha256']) is not None
            and all(type(observed.get(group)) is dict and set(observed[group]) == set(keys)
                    and all(value is True for value in observed[group].values())
                    for group, keys in [('checks', CHECKS), ('controls', CONTROLS)]))


def controls():
    status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
    mounts = {row.split()[4]: row.split()[5].split(',') for row in Path('/proc/self/mountinfo').read_text().splitlines()}
    group = Path('/sys/fs/cgroup')
    quota, period = map(int, (group / 'cpu.max').read_text().split())
    with socket.socket() as connection:
        connection.settimeout(0.25)
        network = connection.connect_ex(('192.0.2.1', 9)) == errno.ENETUNREACH
    return dict(zip(CONTROLS, (sys.version_info[:3] == (3, 15, 2), os.getuid() == os.geteuid() == 65534,
        all(int(status[k].strip(), 16) == 0 for k in ('CapEff', 'CapPrm', 'CapBnd', 'CapAmb')),
        status['NoNewPrivs'].strip() == '1', status['Seccomp'].strip() == '2', os.getpid() == 1,
        all('ro' in mounts.get(path, []) for path in ('/', '/candidate', '/check.py')),
        network and {name for _, name in socket.if_nameindex()} == {'lo'},
        not any(any(word in key.upper() for word in ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY', 'CREDENTIAL')) for key in os.environ),
        (group / 'memory.max').read_text().strip() == '268435456', (group / 'memory.swap.max').read_text().strip() == '0',
        (group / 'pids.max').read_text().strip() == '32', quota == period and period > 0)))


def safe_fixture_failure(error):
    if isinstance(error, UvHold) and str(error) in FAILURES:
        return str(error)
    if isinstance(error, subprocess.TimeoutExpired):
        return 'command_timeout'
    if isinstance(error, OSError):
        return 'command_unavailable'
    return 'fixture_execution_failed'


def observe_inside(view, checker):
    # Bind the report before any tool execution. A corrupt input cannot produce
    # a coherent receipt. Release the large validated binary before subprocesses.
    snapshot, expected = read_snapshot(view, checker)
    del snapshot
    observed = dict.fromkeys(CONTROLS, False)
    failure = None
    result = {'toolchain': None, 'lockfile_sha256': None, 'checks': dict.fromkeys(CHECKS, False)}
    try:
        observed = controls()
        require(set(observed) == set(CONTROLS) and all(type(v) is bool for v in observed.values()),
                'controls_unavailable')
    except (ValueError, OSError, KeyError, TypeError):
        observed = dict.fromkeys(CONTROLS, False)
        failure = 'controls_unavailable'
    if failure is None:
        if not all(observed.values()):
            failure = 'container_controls'
        else:
            try:
                with tempfile.TemporaryDirectory(dir='/tmp', prefix='uv-fixture-') as directory:
                    result = run_fixture(view / 'uv', Path(directory))
            except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
                failure = safe_fixture_failure(error)
    # Exit 0 denotes a completed *observation* protocol, not acceptance.
    # A bound failure has no asserted toolchain, lock, or passing task checks.
    return {'schema_version': 1, **expected, **result, 'controls': observed, 'failure': failure}


def inside():
    print(json.dumps(observe_inside(Path('/candidate'), Path(__file__)), sort_keys=True))
    return 0


def run(revision, wheel):
    import merge_conflict_external_check as external
    report = {'schema_version': 1, 'scope': 'fixed_synthetic_uv_lockfile', 'source_revision': revision,
              'passed': False, 'failure': None, 'stage': 'source_binding',
              'source_binding_verified_before': False, 'source_binding_verified_after': False,
              'consumer_suite_verified': False, 'sandbox_qualified': False,
              'evidence_authenticated': False, 'lockfile_regeneration_authorized': False,
              'write_authorized': False, 'merge_authorized': False, 'model_inference_executed': False}
    try:
        sources = external.source_binding(revision, profile='uv')
        checker = (ROOT / CHECKER).read_bytes()
        require(sha(checker) == sources[CHECKER], 'check_source_changed')
        report.update(source_sha256=sources, source_binding_verified_before=True, stage='tool_extraction')
        binary = extract_tool(wheel)
        report.update(tool_wheel_sha256=WHEEL_SHA256, tool_binary_sha256=BINARY_SHA256,
                      stage='fixture_materialization')
        snapshot = build_snapshot(binary)
        report['stage'] = 'container_execution'
        observed = external.execute(snapshot, checker, profile='uv')
        report.update(stage='outcome_verification', observation=observed)
        require(qualify_outcome(observed, snapshot['tree_sha']), 'uv_fixture_failed')
        report['stage'] = 'receiving_source_binding'
        require(external.source_binding(revision, profile='uv') == sources, 'source_changed')
        report.update(passed=True, source_binding_verified_after=True, stage='completed')
    except (external.ExternalCheckError, external.bounded_process.ProcessError, UvHold, OSError,
            ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        report['failure'] = (str(error) if isinstance(error, (external.ExternalCheckError,
                              external.bounded_process.ProcessError, UvHold)) and str(error) in HOST_FAILURES
                             else 'uv_synthetic_qualification_failed')
    return report


def main(argv=None):
    if sys.argv[1:] == ['--inside'] and argv is None:
        try:
            return inside()
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile):
            return 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--tool-wheel', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    from merge_conflict_canary import save_report
    result = run(args.revision, args.tool_wheel)
    save_report(args.output, result)
    print(json.dumps({'scope': result['scope'], 'passed': result['passed']}))
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
