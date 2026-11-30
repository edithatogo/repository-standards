"""Qualify installed locked wheels and native imports, without model inference."""

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import os
import re
import socket
import stat
import sys
from pathlib import Path


MAX_BYTES = 512 * 1024 * 1024
MAX_ENTRIES = 30000
MAX_LOCK = 8192
MAX_REPORT = 8192
CORE = ('numpy', 'onnxruntime', 'tokenizers')
FLAGS = ('isolated', 'site_disabled', 'nonroot', 'root_readonly', 'installed_readonly',
         'network_isolated', 'credential_names_absent', 'core_origin_verified',
         'numpy_abi', 'cpu_provider_available')


class ProbeError(ValueError):
    """Fixed reason, no installed paths or package-controlled output."""


def parse_lock(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_LOCK:
        raise ProbeError('invalid_lock_size')
    pins = {}
    for line in raw.splitlines():
        match = re.fullmatch(rb'([a-z0-9]+(?:-[a-z0-9]+)*)==([0-9][A-Za-z0-9.+!_-]{0,63}) --hash=sha256:[0-9a-f]{64}', line)
        if not match:
            raise ProbeError('invalid_lock_line')
        name, version = (v.decode('ascii') for v in match.groups())
        if name in pins:
            raise ProbeError('duplicate_pin')
        pins[name] = version
    return pins


def check_distributions(pins, distributions):
    actual = {}
    for name, version in distributions:
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', name):
            raise ProbeError('invalid_distribution')
        name = re.sub(r'[-_.]+', '-', name).lower()
        if name in actual or name not in pins or pins[name] != version:
            raise ProbeError('distribution_mismatch')
        actual[name] = version
    if actual != pins:
        raise ProbeError('distribution_inventory')
    return True


def inventory(root):
    """Check private stopped-container installation tree; do not follow links."""
    if not root.is_dir() or root.is_symlink() or root.resolve() != root.absolute():
        raise ProbeError('invalid_tree_root')
    files, entries, size = 0, 0, 0
    digest = hashlib.sha256()

    def onerror(_):
        raise ProbeError('inventory_unavailable')

    for parent, dirs, names in os.walk(root, followlinks=False, onerror=onerror):
        dirs.sort()
        names.sort()
        for name in dirs + names:
            path = Path(parent) / name
            meta = path.lstat()
            entries += 1
            if entries > MAX_ENTRIES:
                raise ProbeError('entry_budget')
            if name in dirs:
                if not stat.S_ISDIR(meta.st_mode):
                    raise ProbeError('invalid_directory')
                continue
            if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1:
                raise ProbeError('invalid_installed_file')
            files += 1
            size += meta.st_size
            if size > MAX_BYTES:
                raise ProbeError('byte_budget')
            with path.open('rb') as stream:
                checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
            record = [path.relative_to(root).as_posix(), meta.st_size, checksum]
            digest.update((json.dumps(record, ensure_ascii=True, separators=(',', ':')) + '\n').encode('ascii'))
    if not files:
        raise ProbeError('empty_installation')
    return {'files': files, 'bytes': size, 'sha256': digest.hexdigest()}


def verify_probe(report, raw, tree):
    pins = parse_lock(raw)
    expected = {'schema_version': 1, 'lock_sha256': hashlib.sha256(raw).hexdigest(),
                'tree': tree, 'distribution_count': 24, 'core_versions': {k: pins[k] for k in CORE},
                'flags': dict.fromkeys(FLAGS, True), 'model_executed': False,
                'production_runtime_qualified': False, 'write_authorized': False}
    if (len(pins) != 24 or not isinstance(report, dict) or report != expected
            or type(report['schema_version']) is not int or type(report['distribution_count']) is not int
            or any(type(v) is not bool for v in report['flags'].values())
            or any(report[k] is not False for k in ('model_executed', 'production_runtime_qualified', 'write_authorized'))
            or any(type(report['tree'][k]) is not int for k in ('files', 'bytes'))):
        raise ProbeError('import_receipt_mismatch')
    return True


def probe(root, raw):
    pins = parse_lock(raw)
    if len(pins) != 24 or not set(CORE) <= pins.keys():
        raise ProbeError('unexpected_lock')
    flags = {'isolated': sys.flags.isolated == 1 and sys.flags.ignore_environment == 1,
             'site_disabled': sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1,
             'nonroot': os.getuid() == os.geteuid() == os.getgid() == 65534,
             'root_readonly': bool(os.statvfs('/').f_flag & os.ST_RDONLY),
             'installed_readonly': bool(os.statvfs(root).f_flag & os.ST_RDONLY),
             'network_isolated': {name for _, name in socket.if_nameindex()} == {'lo'},
             'credential_names_absent': not any(any(s in key.upper() for s in ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY', 'CREDENTIAL')) for key in os.environ)}
    if not all(flags.values()):
        raise ProbeError('import_boundary_unqualified')
    tree = inventory(root)
    rows = [(d.metadata['Name'], d.version) for d in importlib.metadata.distributions(path=[str(root)])]
    check_distributions(pins, rows)
    # -I -S excludes site initialization, .pth processing and caller PYTHONPATH.
    # Standard-library paths keep precedence over the read-only install tree.
    sys.path.append(str(root))
    modules = {key: importlib.import_module(key) for key in CORE}
    flags['core_origin_verified'] = all(Path(module.__file__).resolve().is_relative_to(root) for module in modules.values())
    numpy = modules['numpy']
    flags['numpy_abi'] = int(numpy.array([1, 2, 3], dtype=numpy.int64).sum()) == 6
    flags['cpu_provider_available'] = 'CPUExecutionProvider' in modules['onnxruntime'].get_available_providers()
    return {'schema_version': 1, 'lock_sha256': hashlib.sha256(raw).hexdigest(),
            'tree': tree, 'distribution_count': len(rows),
            'core_versions': {k: module.__version__ for k, module in modules.items()},
            'flags': flags, 'model_executed': False, 'production_runtime_qualified': False,
            'write_authorized': False}


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProbeError('duplicate_json_key')
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('inventory', 'probe', 'verify'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    try:
        raw = args.lock.read_bytes()
        if args.mode == 'inventory':
            result = inventory(args.root)
        elif args.mode == 'probe':
            result = probe(args.root, raw)
            verify_probe(result, raw, result['tree'])
        else:
            with args.report.open('rb') as stream:
                payload = stream.read(MAX_REPORT + 1)
            if len(payload) > MAX_REPORT:
                raise ProbeError('report_budget')
            result = json.loads(payload, object_pairs_hook=unique_pairs)
            verify_probe(result, raw, inventory(args.root))
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except Exception:
        # Do not publish arbitrary package initialization exceptions or native logs.
        print(json.dumps({'qualification': 'held', 'model_executed': False,
                          'production_runtime_qualified': False, 'write_authorized': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
