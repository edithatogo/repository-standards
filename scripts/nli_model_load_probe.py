"""Load the fixed MiniLM assets in an observed isolated runtime, without inference.

The host owns the read-only mounts, installation inventory and container lifecycle.
This receipt records loading and observed controls; it grants no model authority.
"""

import argparse
import contextlib
import hashlib
import importlib
import json
import math
import os
import re
import resource
import stat
import sys
import time
from pathlib import Path

# The isolated CLI mounts only these reviewed scripts. Keep stdlib precedence;
# -I -S must not enable site initialization or caller-controlled PYTHONPATH.
if __name__ == '__main__':
    sys.path.append(str(Path(__file__).resolve().parent))

import integration_model_benchmark as asset_verifier
import nli_runtime_import_probe as runtime_probe


MODEL_ID = asset_verifier.MODEL_ID
MODEL_REVISION = asset_verifier.MODEL_REVISION
ASSET_SIZES = {'config.json': 993, 'tokenizer.json': 3558900,
               'model_quint8_avx2.onnx': 82823063}
MAX_REPORT = 32768
MAX_MANIFEST = 4096
MAX_LOAD_NS = 120_000_000_000
MEMORY_LIMIT = 1024 * 1024 * 1024
CGROUP_ROOT = Path('/sys/fs/cgroup')
FLAGS = ('assets_readonly', 'scratch_writable_noexec_nosuid_nodev',
         'no_capabilities', 'no_new_privileges', 'seccomp',
         'cgroup_namespace_root', 'pid_namespace_init')
AUTHORITY = ('download_authorized', 'inference_authorized', 'admission_authorized',
             'promotion_authorized', 'write_authorized', 'merge_authorized')
OPTIONS = {'providers': ['CPUExecutionProvider'], 'graph_optimization': 'ORT_DISABLE_ALL',
           'execution_mode': 'ORT_SEQUENTIAL', 'intra_op_threads': 1, 'inter_op_threads': 1,
           'custom_ops_registered': False, 'optimized_model_written': False}


class LoadProbeError(ValueError):
    """Fixed failure reason; package text and model paths must never escape."""


def _need(condition):
    if not condition:
        raise LoadProbeError('load_unqualified')


def _keys(value, names):
    _need(type(value) is dict and set(value) == set(names))


def _integer(value, lower, upper):
    _need(type(value) is int and lower <= value <= upper)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result)
        result[key] = value
    return result


def _constant(_):
    raise LoadProbeError('load_unqualified')


def _finite(text):
    value = float(text)
    _need(math.isfinite(value))
    return value


def decode_report(raw):
    """Decode bounded UTF-8 JSON, refusing duplicate keys and nonfinite numbers."""
    try:
        _need(type(raw) is bytes and 0 < len(raw) <= MAX_REPORT)
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                           parse_constant=_constant, parse_float=_finite)
        _need(type(value) is dict)
        return value
    except Exception:
        raise LoadProbeError('load_unqualified') from None


def _read(path, limit):
    with Path(path).open('rb') as stream:
        raw = stream.read(limit + 1)
    _need(0 < len(raw) <= limit)
    return raw


def _read_regular(path, limit):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        _need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit)
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        _need(len(raw) == info.st_size and len(raw) <= limit)
        return raw
    finally:
        os.close(descriptor)


def _manifest(raw):
    _need(type(raw) is bytes and 0 < len(raw) <= MAX_MANIFEST)
    return asset_verifier.parse_manifest(raw.decode('utf-8'))


def _decimal(text):
    _need(type(text) is str and re.fullmatch(r'0|[1-9][0-9]{0,19}', text) is not None)
    return int(text)


def _boundary_flags(assets):
    status = {}
    for line in _read('/proc/self/status', 16384).decode('ascii').splitlines():
        key, separator, value = line.partition(':')
        if separator:
            _need(key not in status)
            status[key] = value.strip()
    capabilities = ('CapEff', 'CapPrm', 'CapBnd', 'CapAmb')
    no_capabilities = all(re.fullmatch(r'0{1,16}', status.get(key, '')) is not None
                          for key in capabilities)
    scratch = os.statvfs('/tmp').f_flag
    restrictions = os.ST_NOEXEC | os.ST_NOSUID | os.ST_NODEV
    return {'assets_readonly': bool(os.statvfs(assets).f_flag & os.ST_RDONLY),
            'scratch_writable_noexec_nosuid_nodev': not bool(scratch & os.ST_RDONLY)
            and scratch & restrictions == restrictions,
            'no_capabilities': no_capabilities,
            'no_new_privileges': status.get('NoNewPrivs') == '1',
            'seccomp': status.get('Seccomp') == '2',
            'cgroup_namespace_root': _read('/proc/self/cgroup', 4096).strip() == b'0::/',
            'pid_namespace_init': os.getpid() == 1}


def _validate_flags(flags):
    _keys(flags, FLAGS)
    _need(all(value is True for value in flags.values()))


def _validate_cgroup(value):
    _keys(value, ('memory_max_bytes', 'memory_swap_max_bytes', 'cpu_max', 'pids_max',
                  'memory_peak_bytes', 'memory_current_bytes', 'memory_events'))
    _integer(value['memory_max_bytes'], MEMORY_LIMIT, MEMORY_LIMIT)
    _integer(value['memory_swap_max_bytes'], 0, 0)
    _integer(value['pids_max'], 64, 64)
    _keys(value['cpu_max'], ('quota_us', 'period_us'))
    _integer(value['cpu_max']['quota_us'], 1000, 1_000_000)
    _integer(value['cpu_max']['period_us'], 1000, 1_000_000)
    _need(value['cpu_max']['quota_us'] == value['cpu_max']['period_us'])
    _integer(value['memory_peak_bytes'], 1, MEMORY_LIMIT)
    _integer(value['memory_current_bytes'], 1, value['memory_peak_bytes'])
    _keys(value['memory_events'], ('oom', 'oom_kill', 'oom_group_kill'))
    for counter in value['memory_events'].values():
        _integer(counter, 0, 0)


def _cgroup():
    def read(name):
        return _read(CGROUP_ROOT / name, 4096).decode('ascii').strip()

    cpu = read('cpu.max').split()
    _need(len(cpu) == 2)
    events = {}
    for line in read('memory.events').splitlines():
        fields = line.split()
        _need(len(fields) == 2 and re.fullmatch('[a-z_]{1,32}', fields[0]) is not None
              and fields[0] not in events)
        events[fields[0]] = _decimal(fields[1])
    observed = {'memory_max_bytes': _decimal(read('memory.max')),
                'memory_swap_max_bytes': _decimal(read('memory.swap.max')),
                'cpu_max': dict(zip(('quota_us', 'period_us'), map(_decimal, cpu))),
                'pids_max': _decimal(read('pids.max')),
                'memory_current_bytes': _decimal(read('memory.current')),
                'memory_peak_bytes': _decimal(read('memory.peak')),
                'memory_events': {key: events[key] for key in ('oom', 'oom_kill', 'oom_group_kill')}}
    _validate_cgroup(observed)
    return observed


def _dimension(value):
    if value is None:
        return
    if type(value) is int:
        _integer(value, 1, 1_000_000)
    else:
        _need(type(value) is str and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,63}', value) is not None)


def _validate_interface(interface):
    _keys(interface, ('inputs', 'outputs'))
    inputs, outputs = interface['inputs'], interface['outputs']
    _need(type(inputs) is list and len(inputs) in (2, 3)
          and type(outputs) is list and len(outputs) == 1)
    for row in inputs + outputs:
        _keys(row, ('name', 'type', 'shape'))
        _need(type(row['name']) is str and type(row['type']) is str
              and type(row['shape']) is list and len(row['shape']) == 2)
        for dimension in row['shape']:
            _dimension(dimension)
    _need([row['name'] for row in inputs] in (
        ['input_ids', 'attention_mask'], ['input_ids', 'attention_mask', 'token_type_ids']))
    _need(all(row['type'] == 'tensor(int64)' for row in inputs))
    output = outputs[0]
    _need(output['name'] == 'logits' and output['type'] == 'tensor(float)')
    _integer(output['shape'][1], 3, 3)


def _interface(session):
    inputs, outputs = session.get_inputs(), session.get_outputs()
    _need(type(inputs) is list and len(inputs) in (2, 3)
          and type(outputs) is list and len(outputs) == 1)
    rows = [{'name': item.name, 'type': item.type, 'shape': item.shape} for item in inputs]
    order = {'input_ids': 0, 'attention_mask': 1, 'token_type_ids': 2}
    _need(all(type(row['name']) is str and row['name'] in order for row in rows))
    result = {'inputs': sorted(rows, key=lambda row: order[row['name']]),
              'outputs': [{'name': item.name, 'type': item.type, 'shape': item.shape} for item in outputs]}
    _validate_interface(result)
    return result


def _tree(tree):
    _keys(tree, ('files', 'bytes', 'sha256'))
    _integer(tree['files'], 1, runtime_probe.MAX_ENTRIES)
    _integer(tree['bytes'], 1, runtime_probe.MAX_BYTES)
    _need(type(tree['sha256']) is str and re.fullmatch('[0-9a-f]{64}', tree['sha256']) is not None)


def verify_report(report, lock_raw, manifest_raw, installed_tree):
    """Validate a success receipt against host-supplied source manifests and tree.

    This is structural/equality verification, not receipt authentication. The host
    must obtain these bytes from its isolated process and bind the signed source.
    """
    try:
        if type(report) is bytes:
            report = decode_report(report)
        else:
            # Bound decoded callers too; reject NaN and non-JSON structures.
            report = decode_report(json.dumps(report, allow_nan=False, separators=(',', ':')).encode('utf-8'))
        _keys(report, ('schema_version', 'mode', 'model_id', 'model_revision', 'lock_sha256',
                      'asset_manifest_sha256', 'assets', 'import_probe', 'options', 'interface',
                      'metrics', 'cgroup', 'flags', 'load_only_qualified', 'inference_executed',
                      'model_loaded', 'tokenizer_loaded', 'licence_approved',
                      'production_runtime_qualified', 'authority'))
        _integer(report['schema_version'], 1, 1)
        _need(report['mode'] == 'minilm_load_only' and report['model_id'] == MODEL_ID
              and report['model_revision'] == MODEL_REVISION)
        pins = runtime_probe.parse_lock(lock_raw)
        _need(len(pins) == 24 and set(runtime_probe.CORE) <= pins.keys())
        manifest = _manifest(manifest_raw)
        _need(report['lock_sha256'] == hashlib.sha256(lock_raw).hexdigest()
              and report['asset_manifest_sha256'] == hashlib.sha256(manifest_raw).hexdigest())
        _keys(report['assets'], ASSET_SIZES)
        for name, size in ASSET_SIZES.items():
            asset = report['assets'][name]
            _keys(asset, ('bytes', 'sha256'))
            _integer(asset['bytes'], size, size)
            _need(asset['sha256'] == manifest[name])
        _tree(installed_tree)
        runtime_probe.verify_probe(report['import_probe'], lock_raw, installed_tree)
        _keys(report['options'], OPTIONS)
        _need(report['options'] == OPTIONS)
        for key in ('intra_op_threads', 'inter_op_threads'):
            _integer(report['options'][key], 1, 1)
        _need(report['options']['custom_ops_registered'] is False
              and report['options']['optimized_model_written'] is False)
        _validate_interface(report['interface'])
        _keys(report['metrics'], ('load_duration_ns', 'ru_maxrss_kib'))
        _integer(report['metrics']['load_duration_ns'], 1, MAX_LOAD_NS)
        _integer(report['metrics']['ru_maxrss_kib'], 1, MEMORY_LIMIT // 1024)
        _validate_cgroup(report['cgroup'])
        _validate_flags(report['flags'])
        _need(report['load_only_qualified'] is True and report['model_loaded'] is True
              and report['tokenizer_loaded'] is True and all(report[key] is False for key in (
            'inference_executed', 'licence_approved', 'production_runtime_qualified')))
        _keys(report['authority'], AUTHORITY)
        _need(all(value is False for value in report['authority'].values()))
        return True
    except Exception:
        raise LoadProbeError('load_unqualified') from None


@contextlib.contextmanager
def _quiet_native():
    """Suppress package-controlled Python output and native stdout/stderr bytes."""
    saved = []
    with open(os.devnull, 'w') as sink:
        try:
            for target in (1, 2):
                saved.append((target, os.dup(target)))
                os.dup2(sink.fileno(), target)
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                yield
        finally:
            for target, original in reversed(saved):
                try:
                    os.dup2(original, target)
                finally:
                    os.close(original)


def _assets(assets, manifest_raw):
    expected = _manifest(manifest_raw)
    _need(_read_regular(asset_verifier.ASSET_MANIFEST, MAX_MANIFEST) == manifest_raw)
    _need(assets.is_absolute() and '..' not in assets.parts)
    descriptor = asset_verifier._open_asset_directory(assets)
    try:
        asset_verifier._asset_inventory(descriptor)
        for name, size in ASSET_SIZES.items():
            _need(asset_verifier._asset_stat(descriptor, name).st_size == size)
    finally:
        os.close(descriptor)
    _need(asset_verifier.verify_assets(assets) == expected)
    # Only parse the small, already hash-bound configuration; no remote code.
    config = decode_report(_read_regular(assets / 'config.json', ASSET_SIZES['config.json']))
    _need(config.get('model_type') == 'roberta'
          and config.get('architectures') == ['RobertaForSequenceClassification']
          and config.get('id2label') == {'0': 'contradiction', '1': 'entailment', '2': 'neutral'}
          and config.get('label2id') == {'contradiction': 0, 'entailment': 1, 'neutral': 2}
          and all(type(value) is int for value in config['label2id'].values())
          and 'auto_map' not in config)
    return {name: {'bytes': size, 'sha256': expected[name]} for name, size in ASSET_SIZES.items()}


def probe(installed, assets, lock_raw, manifest_raw):
    """Verify assets, observe containment, and load CPU session/tokenizer only."""
    try:
        installed, assets = Path(installed), Path(assets)
        pins = runtime_probe.parse_lock(lock_raw)
        _need(len(pins) == 24 and set(runtime_probe.CORE) <= pins.keys())
        flags = _boundary_flags(assets)
        _validate_flags(flags)
        _cgroup()
        verified_assets = _assets(assets, manifest_raw)
        with _quiet_native():
            imported = runtime_probe.probe(installed, lock_raw)
            _tree(imported['tree'])
            runtime_probe.verify_probe(imported, lock_raw, imported['tree'])
            ort = importlib.import_module('onnxruntime')
            tokenizers = importlib.import_module('tokenizers')
            options = ort.SessionOptions()
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
            options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            options.intra_op_num_threads = 1
            options.inter_op_num_threads = 1
            options.optimized_model_filepath = ''
            start = time.monotonic_ns()
            session = ort.InferenceSession(str(assets / 'model_quint8_avx2.onnx'),
                                           sess_options=options, providers=['CPUExecutionProvider'])
            _need(session.get_providers() == ['CPUExecutionProvider'])
            interface = _interface(session)
            tokenizer = tokenizers.Tokenizer.from_file(str(assets / 'tokenizer.json'))
            _need(tokenizer is not None)
            elapsed = time.monotonic_ns() - start
            # Retain both loaded objects while measuring the process/cgroup peak.
            metrics = {'load_duration_ns': elapsed,
                       'ru_maxrss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
            cgroup = _cgroup()
            _validate_flags(_boundary_flags(assets))
        report = {'schema_version': 1, 'mode': 'minilm_load_only', 'model_id': MODEL_ID,
                  'model_revision': MODEL_REVISION, 'lock_sha256': hashlib.sha256(lock_raw).hexdigest(),
                  'asset_manifest_sha256': hashlib.sha256(manifest_raw).hexdigest(),
                  'assets': verified_assets, 'import_probe': imported, 'options': dict(OPTIONS),
                  'interface': interface, 'metrics': metrics, 'cgroup': cgroup, 'flags': flags,
                  'load_only_qualified': True, 'inference_executed': False,
                  'model_loaded': True, 'tokenizer_loaded': True,
                  'licence_approved': False, 'production_runtime_qualified': False,
                  'authority': dict.fromkeys(AUTHORITY, False)}
        verify_report(report, lock_raw, manifest_raw, imported['tree'])
        return report
    except Exception:
        raise LoadProbeError('load_unqualified') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('probe',))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = probe(args.root, args.assets, _read_regular(args.lock, runtime_probe.MAX_LOCK),
                       _read_regular(args.manifest, MAX_MANIFEST))
        code = 0
    except Exception:
        result = {'schema_version': 1, 'mode': 'minilm_load_only', 'qualification': 'held',
                  'reason': 'load_unqualified', 'load_only_qualified': False,
                  'model_loaded': False, 'tokenizer_loaded': False,
                  'inference_executed': False, 'licence_approved': False,
                  'production_runtime_qualified': False, 'authority': dict.fromkeys(AUTHORITY, False)}
        code = 2
    print(json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
