"""Explicit synthetic native Docker boundary canary; no model weights or inference."""

import hashlib
import json
import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from zipfile import ZipFile, ZipInfo

IMAGE = 'docker.io/library/python@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d'
FIXTURE_FIELDS = frozenset(('nonroot', 'no_capabilities', 'no_new_privileges', 'seccomp',
                            'root_readonly', 'input_readonly', 'scratch_writable_noexec',
                            'network_isolated', 'credential_names_absent', 'host_sentinel_absent',
                            'memory_limit', 'swap_limit', 'pid_limit', 'cpu_limit',
                            'complete_lock', 'missing_transitive_hash_refused', 'wrong_hash_refused'))


class CanaryError(ValueError):
    """Fixed error code; do not emit native output or environment values."""


class BoundaryError(CanaryError):
    def __init__(self, controls):
        super().__init__('native_boundary_unqualified')
        self.controls = controls


PROBE = r'''
import errno
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

if sys.argv[1:] == ['timeout']:
    child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'])
    print('READY', flush=True)
    time.sleep(60)
    raise SystemExit(3)
if sys.argv[1:] != ['probe']:
    raise SystemExit(2)

status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
result = {'nonroot': os.getuid() == os.geteuid() == os.getgid() == 65534,
          'no_capabilities': all(int(status[k].strip(), 16) == 0 for k in ('CapEff', 'CapPrm', 'CapBnd', 'CapAmb')),
          'no_new_privileges': status['NoNewPrivs'].strip() == '1',
          'seccomp': status['Seccomp'].strip() == '2',
          'root_readonly': bool(os.statvfs('/').f_flag & os.ST_RDONLY),
          'input_readonly': bool(os.statvfs('/input').f_flag & os.ST_RDONLY),
          'credential_names_absent': not any(any(s in k.upper() for s in ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY', 'CREDENTIAL')) for k in os.environ),
          'host_sentinel_absent': not Path('/input/../' + 'host-only-sentinel').exists()}
# Host-specific absolute fixture sentinel is not mounted. The path string is synthetic.
result['host_sentinel_absent'] = result['host_sentinel_absent'] and not Path(Path('/input/host-path.txt').read_text()).exists()
path = Path('/tmp/probe-exec')
path.write_text('#!/bin/sh\nexit 0\n')
path.chmod(0o755)
flags = os.statvfs('/tmp').f_flag
try:
    subprocess.run([str(path)], check=False, timeout=2)
    refused = False
except PermissionError:
    refused = True
result['scratch_writable_noexec'] = (path.is_file() and refused and bool(flags & os.ST_NOEXEC)
    and bool(flags & os.ST_NOSUID) and bool(flags & os.ST_NODEV) and not bool(flags & os.ST_RDONLY))
with socket.socket() as conn:
    conn.settimeout(1)
    try:
        conn.connect(('192.0.2.1', 9))
        no_route = False
    except OSError as error:
        no_route = error.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH)
result['network_isolated'] = no_route and {name for _, name in socket.if_nameindex()} == {'lo'}
cgroup = Path('/sys/fs/cgroup')
result['memory_limit'] = (cgroup / 'memory.max').read_text().strip() == '1073741824'
result['swap_limit'] = (cgroup / 'memory.swap.max').read_text().strip() == '0'
result['pid_limit'] = (cgroup / 'pids.max').read_text().strip() == '64'
quota, period = (cgroup / 'cpu.max').read_text().split()
result['cpu_limit'] = quota.isdecimal() and int(quota) == int(period) and int(period) > 0
for label, lock, code, marker in (
    ('complete_lock', 'complete.lock', 0, 'Would install fixture-alpha-1.0 fixture-beta-1.0'),
    ('missing_transitive_hash_refused', 'missing.lock', 1, 'Hashes are required'),
    ('wrong_hash_refused', 'wrong.lock', 1, 'DO NOT MATCH THE HASHES')):
    argv = [sys.executable, '-I', '-m', 'pip', '--isolated', 'install', '--dry-run', '--ignore-installed',
            '--no-cache-dir', '--require-hashes', '--no-index', '--only-binary=:all:',
            '--find-links', '/input/wheels', '-r', '/input/' + lock]
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    result[label] = proc.returncode == code and marker.lower() in (proc.stdout + proc.stderr).lower()
print(json.dumps(result, sort_keys=True), flush=True)
'''


def docker_args(name, root, mode):
    if (not isinstance(name, str) or not re.fullmatch(r'f06-runtime-[0-9a-f]{32}', name)
            or mode not in ('probe', 'timeout') or not isinstance(root, Path)
            or not root.is_absolute() or root == Path('/') or not root.is_dir()
            or root.resolve(strict=True) != root or ',' in str(root) or any(ord(c) < 32 for c in str(root))):
        raise CanaryError('invalid_fixture_context')
    return ['create', '--name', name, '--pull=never', '--platform=linux/amd64', '--network=none',
            '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges', '--user=65534:65534',
            '--pids-limit=64', '--memory=1g', '--memory-swap=1g', '--cpus=1', '--ipc=none',
            '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777',
            '--mount', f'type=bind,src={root},dst=/input,readonly', '--env', 'HOME=/tmp',
            '--env', 'PIP_CONFIG_FILE=/dev/null', '--env', 'PIP_DISABLE_PIP_VERSION_CHECK=1',
            '--env', 'HF_HUB_OFFLINE=1', '--env', 'TRANSFORMERS_OFFLINE=1',
            '--entrypoint', 'python', IMAGE, '-I', '/input/probe.py', mode]


def check_probe(value):
    if (not isinstance(value, dict) or set(value) != FIXTURE_FIELDS
            or any(type(v) is not bool for v in value.values())):
        raise CanaryError('native_boundary_invalid')
    if not all(value.values()):
        raise BoundaryError(dict(value))
    return True


def native_command(args, *, timeout=30):
    # Only trusted fixed commands and a bounded, synthetic child run; no model output.
    # Docker's local daemon is a trusted host dependency, not exposed in the container.
    env = {'PATH': '/usr/bin:/bin', 'HOME': '/nonexistent', 'LANG': 'C.UTF-8'}
    try:
        result = subprocess.run(['/usr/bin/docker', *args], env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
    except OSError:
        raise CanaryError('native_command_failed') from None
    if result.returncode or len(result.stdout) > 65536:
        raise CanaryError('native_command_failed')
    return result.stdout


def verify_image(*, command=native_command):
    observed = command(['image', 'inspect', '--format', '{{.Id}} {{.Os}} {{.Architecture}}', IMAGE]).strip()
    if observed != b'sha256:f4a31709c79ea38eafccf1234211e87d36625b5f9752d3df28319b43b48c0f23 linux amd64':
        raise CanaryError('image_identity_mismatch')
    return True


def cleanup(identifier, *, command=native_command):
    if not isinstance(identifier, str) or not re.fullmatch(r'[0-9a-f]{64}', identifier):
        raise CanaryError('invalid_container_identity')
    command(['rm', '-f', identifier])
    if command(['ps', '-aq', '--no-trunc', '--filter', 'id=' + identifier]).strip():
        raise CanaryError('container_cleanup_unverified')


def run_container(root, mode, *, command=native_command):
    name = 'f06-runtime-' + uuid.uuid4().hex
    raw = command(docker_args(name, root, mode))
    try:
        identifier = raw.strip().decode('ascii')
    except UnicodeError:
        raise CanaryError('invalid_container_identity') from None
    if not re.fullmatch(r'[0-9a-f]{64}', identifier):
        raise CanaryError('invalid_container_identity')
    try:
        if mode == 'timeout':
            try:
                command(['start', '--attach', identifier], timeout=5)
            except subprocess.TimeoutExpired as error:
                # The child's READY marker establishes execution before deadline,
                # not merely a Docker-client outage. Confirm it was still running.
                if error.output != b'READY\n' or command(['inspect', '--format', '{{.State.Running}}', identifier]).strip() != b'true':
                    raise CanaryError('timeout_control_unqualified') from None
                result = {'timed_out': True, 'cleanup_verified': True}
            else:
                raise CanaryError('timeout_control_completed')
        else:
            try:
                result = json.loads(command(['start', '--attach', identifier], timeout=100))
            except (ValueError, subprocess.TimeoutExpired):
                raise CanaryError('native_probe_failed') from None
            check_probe(result)
    finally:
        cleanup(identifier, command=command)
    return result


def make_fixture(root, sentinel):
    root.mkdir(mode=0o755)
    root.chmod(0o755)
    (root / 'probe.py').write_text(PROBE)
    (root / 'host-path.txt').write_text(str(sentinel))
    wheels = root / 'wheels'
    wheels.mkdir(mode=0o755)
    locks = []
    for name, dependency in (('fixture_alpha', 'fixture-beta==1.0'), ('fixture_beta', None)):
        wheel = wheels / f'{name}-1.0-py3-none-any.whl'
        info = name + '-1.0.dist-info'
        metadata = f'Metadata-Version: 2.1\nName: {name.replace("_", "-")}\nVersion: 1.0\n'
        if dependency:
            metadata += 'Requires-Dist: ' + dependency + '\n'
        with ZipFile(wheel, 'w') as archive:
            archive.writestr(ZipInfo(info + '/METADATA'), metadata + '\n')
            archive.writestr(ZipInfo(info + '/WHEEL'), 'Wheel-Version: 1.0\nGenerator: synthetic-fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
            archive.writestr(ZipInfo(info + '/RECORD'), '')
        locks.append(f'{name}==1.0 --hash=sha256:{hashlib.sha256(wheel.read_bytes()).hexdigest()}')
    (root / 'complete.lock').write_text('\n'.join(locks) + '\n')
    (root / 'missing.lock').write_text(locks[0] + '\n')
    (root / 'wrong.lock').write_text('\n'.join([locks[0], locks[1].rsplit(':', 1)[0] + ':' + '0'*64]) + '\n')
    for path in root.rglob('*'):
        if path.is_file():
            path.chmod(0o644)
        else:
            path.chmod(0o755)


def main():
    report = {'schema_version': 1, 'scope': 'synthetic_native_docker_canary', 'image': IMAGE,
              'model_executed': False, 'production_runtime_qualified': False, 'write_authorized': False,
              'native_controls_passed': False}
    try:
        report['image_identity_verified'] = verify_image()
        with tempfile.TemporaryDirectory(prefix='f06-runtime-') as directory:
            root = Path(directory)
            sentinel = root / 'host-only-sentinel'
            sentinel.write_text('synthetic only')
            make_fixture(root / 'input', sentinel)
            report['boundaries'] = run_container(root / 'input', 'probe')
            report['timeout_control'] = run_container(root / 'input', 'timeout')
            report['native_controls_passed'] = True
    except BoundaryError as error:
        report['boundaries'] = error.controls
        report['reason'] = 'native_boundary_unqualified'
    except (CanaryError, OSError, subprocess.TimeoutExpired):
        report['reason'] = 'native_canary_unqualified'
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report['native_controls_passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
