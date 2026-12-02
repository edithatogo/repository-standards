"""Fixed standard-library oracle and boundary observations for an invented tree."""

import errno
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import time


CHECKS = ('state_intents', 'nonconflicting_files', 'exact_inventory')
CONTROLS = ('isolated_python', 'nonroot', 'no_capabilities', 'no_new_privileges',
            'seccomp', 'private_pid_namespace', 'readonly_mounts', 'network_denied',
            'credential_environment_absent', 'memory_limit', 'pid_limit', 'cpu_limit')
PATHS = frozenset(('state.json', 'head-only.txt', 'base-only.txt'))


def evaluate(contents):
    try:
        state = json.loads(contents.get('state.json', b''), object_pairs_hook=pairs)
    except (ValueError, UnicodeError):
        state = None
    return {
        'state_intents': (type(state) is dict and set(state) == {'alpha', 'beta'}
                          and all(type(state[name]) is int for name in state)
                          and state == {'alpha': 1, 'beta': 2}),
        'nonconflicting_files': (contents.get('head-only.txt') == b'head-side change\n'
                                and contents.get('base-only.txt') == b'base-side change\n'),
        'exact_inventory': set(contents) == PATHS,
    }


def pairs(rows):
    result = {}
    for key, value in rows:
        if key in result:
            raise ValueError('duplicate_key')
        result[key] = value
    return result


def controls():
    status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
    mounts = {row.split()[4]: row.split()[5].split(',')
              for row in Path('/proc/self/mountinfo').read_text().splitlines()}
    cgroup = Path('/sys/fs/cgroup')
    quota, period = (int(value) for value in (cgroup / 'cpu.max').read_text().split())
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(0.25)
        network_denied = connection.connect_ex(('192.0.2.1', 9)) == errno.ENETUNREACH
    return {
        'isolated_python': sys.flags.isolated == 1 and sys.flags.no_site == 1,
        'nonroot': os.getuid() == os.geteuid() == os.getgid() == os.getegid() == 65534,
        'no_capabilities': int(status['CapEff'].strip(), 16) == 0,
        'no_new_privileges': status['NoNewPrivs'].strip() == '1',
        'seccomp': status['Seccomp'].strip() == '2',
        'private_pid_namespace': os.getpid() == 1,
        'readonly_mounts': all('ro' in mounts.get(path, []) for path in ('/', '/candidate', '/check.py')),
        'network_denied': network_denied,
        'credential_environment_absent': not any(
            name in os.environ for name in ('MERGE_CHECK_HOST_ONLY', 'GITHUB_TOKEN', 'GH_TOKEN',
                                           'ACTIONS_RUNTIME_TOKEN', 'AWS_SECRET_ACCESS_KEY')),
        'memory_limit': (cgroup / 'memory.max').read_text().strip() == '268435456',
        'pid_limit': (cgroup / 'pids.max').read_text().strip() == '32',
        'cpu_limit': quota == period and period > 0,
    }


def main():
    if sys.argv[1:] == ['--deadline']:
        print('{"probe":"deadline_started"}', flush=True)
        time.sleep(30)
        return 1
    if sys.argv[1:]:
        return 2
    try:
        root = Path('/candidate')
        raw = (root / 'inputs.json').read_bytes()
        if len(raw) > 8192:
            raise ValueError('input_budget')
        manifest = json.loads(raw, object_pairs_hook=pairs)
        if set(manifest) != {'schema_version', 'tree_sha', 'files', 'check_source_sha256'}:
            raise ValueError('input_shape')
        if manifest['schema_version'] != 1 or set(manifest['files']) != PATHS:
            raise ValueError('input_shape')
        if {path.name for path in root.iterdir()} != PATHS | {'inputs.json'}:
            raise ValueError('input_inventory')
        contents, tree = {}, bytearray()
        for name in sorted(PATHS):
            data = (root / name).read_bytes()
            expected = manifest['files'][name]
            oid = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            if (len(data) > 4096 or len(data) != expected['bytes'] or oid != expected['blob']
                    or hashlib.sha256(data).hexdigest() != expected['sha256']):
                raise ValueError('input_identity')
            tree.extend(b'100644 ' + name.encode() + b'\0' + bytes.fromhex(oid))
            contents[name] = data
        tree_sha = hashlib.sha1(b'tree ' + str(len(tree)).encode() + b'\0' + tree).hexdigest()
        check_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        if tree_sha != manifest['tree_sha'] or check_sha != manifest['check_source_sha256']:
            raise ValueError('input_binding')
        report = {'schema_version': 1, 'tree_sha': tree_sha,
                  'manifest_sha256': hashlib.sha256(raw).hexdigest(),
                  'check_source_sha256': check_sha, 'checks': evaluate(contents),
                  'controls': controls()}
        print(json.dumps(report, sort_keys=True, separators=(',', ':')))
        return 0
    except (OSError, ValueError, KeyError, TypeError):
        print('External synthetic check failed', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
