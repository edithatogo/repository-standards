"""Bounded, unprofiled short-CLI observations for the existing paired evaluator.

Only trusted commands known not to spawn children are in scope. This is not
a process-group resource guard, profiler, source attestation or acceptance gate.
"""

import base64
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
import re
import sys
import time

from bounded_process import ProcessError, ProcessTimeout, run_bounded
from paired_performance_budget import MAX_NS, MAX_PAIRS, evaluate_budget

ARMS = ('baseline', 'candidate')
MAX_OUTPUT = 65536
MAX_BLOCK_SECONDS = 60
MAX_REPETITIONS = 15
SPEC_FIELDS = {
    'schema_version', 'run_id', 'attempt_id', 'block_id', 'context_sha256',
    'workload_sha256', 'protocol_sha256', 'expected_stdout_sha256',
    'repetitions', 'warmups', 'timeout_seconds', 'output_limit_bytes',
    'max_spread_basis_points', 'first_arm', 'arms',
}
ARM_FIELDS = {'source_revision', 'runtime_closure_sha256', 'argv', 'env', 'cwd'}
ROW_FIELDS = {
    'observation_id', 'sequence', 'arm', 'iteration', 'wall_ns', 'status',
    'returncode', 'stdout_sha256', 'stdout_bytes',
}
LIMITATIONS = [
    'trusted commands declared single-process; child spawning is not contained',
    'wall time includes launch, stdout capture, waiting and direct-child cleanup',
    'CPU time, RSS, process-tree memory and OOM cause are not measured',
    'stderr and partial stdout on transport failures are unavailable',
    'source, workload, runtime closure and lack of profiling are caller declarations',
    'byte-exact stdout matching is not scientific or numerical acceptance',
    'runner-block independence and hardware equivalence require external evidence',
]


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def _digest(value):
    return (type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None
            and bool(value.strip('0')))


def _text(value, limit):
    return type(value) is str and 0 < len(value) <= limit and '\0' not in value


def _validate_spec(spec):
    if type(spec) is not dict or set(spec) != SPEC_FIELDS or type(spec['schema_version']) is not int:
        raise ValueError('invalid_measurement_spec')
    if (spec['schema_version'] != 1 or not _text(spec['attempt_id'], 128)
            or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]*', spec['attempt_id']) is None
            or type(spec['run_id']) is not str or not spec['run_id'].startswith('sha256:')
            or not _digest(spec['run_id'][7:])):
        raise ValueError('invalid_measurement_identity')
    for field in ('block_id', 'context_sha256', 'workload_sha256',
                  'protocol_sha256', 'expected_stdout_sha256'):
        if not _digest(spec[field]):
            raise ValueError('invalid_measurement_identity')
    if spec['expected_stdout_sha256'] == _sha(b''):
        raise ValueError('empty_output_oracle')
    bounds = {'repetitions': (3, MAX_REPETITIONS), 'warmups': (0, 2),
              'timeout_seconds': (1, 5), 'output_limit_bytes': (1, MAX_OUTPUT),
              'max_spread_basis_points': (0, 10000)}
    for field, (low, high) in bounds.items():
        if type(spec[field]) is not int or not low <= spec[field] <= high:
            raise ValueError('invalid_measurement_budget')
    if (spec['repetitions'] % 2 != 1 or spec['first_arm'] not in ARMS
            or 2 * (spec['repetitions'] + spec['warmups']) * spec['timeout_seconds']
            > MAX_BLOCK_SECONDS):
        raise ValueError('invalid_measurement_budget')
    if type(spec['arms']) is not dict or set(spec['arms']) != set(ARMS):
        raise ValueError('invalid_measurement_arms')
    for arm in spec['arms'].values():
        if type(arm) is not dict or set(arm) != ARM_FIELDS:
            raise ValueError('invalid_measurement_arms')
        revision = arm['source_revision']
        if (type(revision) is not str or re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', revision) is None
                or not revision.strip('0') or not _digest(arm['runtime_closure_sha256'])):
            raise ValueError('invalid_measurement_identity')
        argv, env, cwd = arm['argv'], arm['env'], arm['cwd']
        if (type(argv) is not list or not 1 <= len(argv) <= 32
                or any(not _text(arg, 4096) for arg in argv)
                or sum(map(len, argv)) > 8192 or not os.path.isabs(argv[0])
                or type(env) is not dict or len(env) > 64
                or any(not _text(key, 128) or '=' in key or type(value) is not str
                       or len(value) > 4096 or '\0' in value for key, value in env.items())
                or sum(len(key) + len(value) for key, value in env.items()) > 8192
                or not _text(cwd, 1024) or not os.path.isabs(cwd)):
            raise ValueError('invalid_measurement_command')


def _schedule(spec):
    iterations = [*range(-spec['warmups'], 0), *range(spec['repetitions'])]
    first = ARMS.index(spec['first_arm'])
    return [(arm, iteration) for ordinal, iteration in enumerate(iterations)
            for arm in (ARMS[(first + ordinal) % 2], ARMS[(first + ordinal + 1) % 2])]


def _observation_id(spec, arm, iteration):
    return _sha(_canonical([spec['run_id'], spec['attempt_id'],
                            spec['block_id'], arm, iteration]))


def _header(spec):
    bindings = {}
    for name, arm in spec['arms'].items():
        command = {key: arm[key] for key in ('argv', 'env', 'cwd')}
        bindings[name] = {'source_revision': arm['source_revision'],
                          'runtime_closure_sha256': arm['runtime_closure_sha256'],
                          'command_sha256': _sha(_canonical(command))}
    return {
        'schema_version': 1, 'scope': 'bounded_short_cli_wall',
        'plan_sha256': _sha(_canonical(spec)),
        **{key: spec[key] for key in ('run_id', 'attempt_id', 'block_id',
                                     'context_sha256', 'workload_sha256', 'protocol_sha256')},
        'arm_bindings': bindings,
        'instrumentation': 'none_declared',
        'cpu_ns': None, 'peak_rss_bytes': None, 'memory_scope': 'not_measured',
        'provenance_verified': False, 'acceptance_authorized': False,
        'limitations': list(LIMITATIONS),
    }


def _python_instrumentation_active():
    if sys.gettrace() is not None or sys.getprofile() is not None:
        return True
    monitoring = getattr(sys, 'monitoring', None)
    return monitoring is not None and any(monitoring.get_tool(tool) is not None for tool in range(6))


def measure_block(spec):
    """Run a frozen AB/BA schedule, retaining failures and every raw observation.

    argv is an explicit list with an absolute executable; env is passed without
    inheriting os.environ. No shell, retries, profiler or network control is added.
    Hashing and base64 artifact encoding occur outside each measured interval.
    """
    _validate_spec(spec)
    if os.name != 'posix':
        raise ValueError('unsupported_measurement_platform')
    receipt = {**_header(spec), 'observations': [], 'stdout_artifacts': {},
               'collector_instrumentation_detected': _python_instrumentation_active()}
    for sequence, (name, iteration) in enumerate(_schedule(spec)):
        arm = spec['arms'][name]
        raw = None
        status = 'completed'
        started = time.perf_counter_ns()
        try:
            raw = run_bounded(arm['argv'], env=arm['env'], cwd=arm['cwd'],
                              limit=spec['output_limit_bytes'], timeout=spec['timeout_seconds'])
        except ProcessTimeout:
            status = 'timeout_unknown'
        except ProcessError:
            status = 'transport_unknown'
        elapsed = time.perf_counter_ns() - started
        digest = _sha(raw) if raw is not None else None
        if raw is not None:
            receipt['stdout_artifacts'][digest] = base64.b64encode(raw).decode('ascii')
            if digest != spec['expected_stdout_sha256']:
                status = 'output_mismatch'
        receipt['observations'].append({
            'observation_id': _observation_id(spec, name, iteration),
            'sequence': sequence, 'arm': name, 'iteration': iteration,
            'wall_ns': elapsed, 'status': status,
            'returncode': 0 if raw is not None else None,
            'stdout_sha256': digest, 'stdout_bytes': len(raw) if raw is not None else None,
        })
    receipt['collector_instrumentation_detected'] |= _python_instrumentation_active()
    return receipt


def _validate_receipt(spec, receipt):
    _validate_spec(spec)
    header = _header(spec)
    if (type(receipt) is not dict
            or set(receipt) != set(header) | {'observations', 'stdout_artifacts', 'collector_instrumentation_detected'}
            or type(receipt['collector_instrumentation_detected']) is not bool
            or _canonical({key: receipt[key] for key in header}) != _canonical(header)):
        raise ValueError('measurement_binding_mismatch')
    rows, artifacts = receipt['observations'], receipt['stdout_artifacts']
    schedule = _schedule(spec)
    if (type(rows) is not list or len(rows) != len(schedule)
            or type(artifacts) is not dict or len(artifacts) > len(schedule)):
        raise ValueError('incomplete_measurement_receipt')
    sizes = {}
    for digest, encoded in artifacts.items():
        if (not _digest(digest) or type(encoded) is not str
                or len(encoded) > 4 * ((spec['output_limit_bytes'] + 2) // 3)):
            raise ValueError('invalid_stdout_artifact')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, UnicodeEncodeError):
            raise ValueError('invalid_stdout_artifact') from None
        if (len(raw) > spec['output_limit_bytes'] or _sha(raw) != digest
                or base64.b64encode(raw).decode('ascii') != encoded):
            raise ValueError('invalid_stdout_artifact')
        sizes[digest] = len(raw)
    seen = set()
    referenced = set()
    for sequence, (row, (arm, iteration)) in enumerate(zip(rows, schedule, strict=True)):
        if (type(row) is not dict or set(row) != ROW_FIELDS
                or not _digest(row['observation_id']) or row['observation_id'] in seen):
            raise ValueError('duplicate_or_invalid_observation')
        seen.add(row['observation_id'])
        if (row['observation_id'] != _observation_id(spec, arm, iteration)
                or type(row['sequence']) is not int or row['sequence'] != sequence
                or row['arm'] != arm or type(row['iteration']) is not int or row['iteration'] != iteration
                or type(row['wall_ns']) is not int or not 0 < row['wall_ns'] <= MAX_NS):
            raise ValueError('invalid_observation_identity_or_time')
        status = row['status']
        if type(status) is not str or status not in (
                'completed', 'output_mismatch', 'timeout_unknown', 'transport_unknown'):
            raise ValueError('invalid_observation_status')
        if status in ('completed', 'output_mismatch'):
            digest = row['stdout_sha256']
            if (not _digest(digest) or digest not in sizes
                    or type(row['returncode']) is not int or row['returncode'] != 0
                    or type(row['stdout_bytes']) is not int or row['stdout_bytes'] != sizes[digest]
                    or (status == 'completed') != (digest == spec['expected_stdout_sha256'])):
                raise ValueError('invalid_observation_output')
            referenced.add(digest)
        elif any(row[key] is not None for key in ('returncode', 'stdout_sha256', 'stdout_bytes')):
            raise ValueError('unknown_failure_has_no_exit_or_output')
    if referenced != set(artifacts):
        raise ValueError('unreferenced_stdout_artifact')


def summarize_block(spec, receipt):
    """Reduce repetitions to ONE runner-block pair; never count them as pairs."""
    _validate_receipt(spec, receipt)
    rows = receipt['observations']
    reasons = []
    pair = None
    if any(row['status'] in ('timeout_unknown', 'transport_unknown') for row in rows):
        reasons.append('incomplete_execution')
    else:
        samples = {arm: sorted(row['wall_ns'] for row in rows
                               if row['arm'] == arm and row['iteration'] >= 0) for arm in ARMS}
        medians = {arm: values[len(values) // 2] for arm, values in samples.items()}
        stable = all((values[-1] - values[0]) * 10000
                     <= medians[arm] * spec['max_spread_basis_points']
                     for arm, values in samples.items())
        oracle = all(row['status'] == 'completed' for row in rows)
        if receipt['collector_instrumentation_detected']:
            reasons.append('collector_instrumented')
        if not stable:
            reasons.append('within_block_spread')
        if not oracle:
            reasons.append('stdout_oracle_mismatch')
        pair = {'pair_id': spec['block_id'],
                'baseline_context': spec['context_sha256'],
                'candidate_context': spec['context_sha256'],
                'baseline_ns': medians['baseline'], 'candidate_ns': medians['candidate'],
                'stable': stable and not receipt['collector_instrumentation_detected'], 'oracle_match': oracle}
    return {'schema_version': 1, 'pair': pair, 'rejection_reasons': reasons,
            'retained_observations': len(rows),
            'independent_blocks_verified': False, 'provenance_verified': False,
            'acceptance_authorized': False}


def evaluate_blocks(blocks, *, context_sha256, budget_basis_points, expected_pairs):
    """Reuse the existing advisory evaluator with a frozen comparison definition.

    Each item is (spec, receipt). Missing/failed blocks stay in the expected
    cohort; the caller must predeclare its size and verify runner independence.
    Shared run IDs across attempts are valid. Reused block IDs are not.
    """
    if type(blocks) is not list or len(blocks) > MAX_PAIRS:
        raise ValueError('invalid_measurement_blocks')
    seen, summaries, pairs = set(), [], []
    comparison = None
    for item in blocks:
        if type(item) not in (tuple, list) or len(item) != 2:
            raise ValueError('invalid_measurement_blocks')
        spec, receipt = item
        summary = summarize_block(spec, receipt)
        identity = _canonical({key: value for key, value in spec.items()
                               if key not in ('attempt_id', 'block_id', 'first_arm')})
        if spec['block_id'] in seen:
            raise ValueError('duplicate_runner_block')
        if spec['context_sha256'] != context_sha256 or comparison is not None and identity != comparison:
            raise ValueError('incomparable_measurement_blocks')
        seen.add(spec['block_id'])
        comparison = identity
        summaries.append(summary)
        if summary['pair'] is not None:
            pairs.append(summary['pair'])
    result = evaluate_budget(pairs, context_sha256=context_sha256,
                             budget_basis_points=budget_basis_points, expected_pairs=expected_pairs)
    if len(blocks) > expected_pairs:
        raise ValueError('invalid_measurement_cohort')
    return {**result, 'attempted_blocks': len(blocks), 'block_summaries': summaries}


DEFAULT_REQUIRED_STAGES = ('setup', 'parse', 'compute', 'export')
PROFILING_CONTAMINATION_MARKERS = (
    'profiler',
    'tracing',
    'coverage',
    'scalene',
    'cprofile',
    'py_spy',
    'py-spy',
    'memray',
    'tracemalloc',
    'yappi',
    'pyinstrument',
    'viztracer',
    'sys_monitoring',
    'PYTHONPROFILEIMPORTTIME',
)
_PROFILING_MARKER_RE = re.compile(
    r'profiler|tracing|coverage|scalene|cprofile|py[-_]spy|memray|'
    r'tracemalloc|yappi|pyinstrument|viztracer|sys[._]monitoring|'
    r'pythonprofileimporttime',
    re.IGNORECASE,
)
_STRING_SCAN_KEY_RE = re.compile(
    r'(?:^|_)(?:args|argv|cmd|cmdline|command|command_line|description|'
    r'env|environ|environment|env_vars|executable|instrument(?:ation|ed)?|'
    r'launcher|ld_preload|notes?|profil(?:e|ing)|python_flags|python_options|'
    r'pythonpath|runner|tools?|wrapper)(?:$|_)',
    re.IGNORECASE,
)
_ABSENCE_MARKERS = frozenset({'', 'none', 'false', 'off', 'disabled'})
_PYPERF_UNITS = {
    'second': 1_000_000_000,
    'seconds': 1_000_000_000,
    's': 1_000_000_000,
    'millisecond': 1_000_000,
    'milliseconds': 1_000_000,
    'ms': 1_000_000,
    'microsecond': 1_000,
    'microseconds': 1_000,
    'us': 1_000,
    'nanosecond': 1,
    'nanoseconds': 1,
    'ns': 1,
}
_STAGE_DURATION_UNITS = {
    'duration_ns': ('ns', 1),
    'duration_us': ('us', 1_000),
    'duration_ms': ('ms', 1_000_000),
    'duration_seconds': ('second', 1_000_000_000),
    'duration': ('unspecified', None),
}
_STAGE_WORK_COUNT_FIELDS = (
    'work_units',
    'items_processed',
    'records_processed',
    'rows_processed',
    'bytes_processed',
)
_STAGE_NAME_RE = re.compile(r'\A[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z', re.ASCII)
_ENV_KEY_RE = re.compile(r'\A[a-z][a-z0-9_]{0,63}\Z', re.ASCII)
_ENV_PLACEHOLDERS = frozenset({'unknown', 'n/a', 'na', 'none', 'any', 'unspecified', 'tbd'})
COMPARABLE_ENV_FIELDS = (
    'cpu_model',
    'architecture',
    'os',
    'python_version',
    'thread_count',
    'allocator',
)
MAX_PYPERF_BYTES = 4 * 1024 * 1024
MAX_PYPERF_BENCHMARKS = 64
MAX_PYPERF_RUNS = 256
MAX_PYPERF_VALUES = 1024
MAX_METADATA_DEPTH = 8


def _revision_digest(value):
    return (type(value) is str
            and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', value) is not None
            and bool(value.strip('0')))


def _strict_finite_number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _reject_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate_json_key')
        obj[key] = value
    return obj


def _reject_nonfinite_constant(_constant):
    raise ValueError('nonfinite_json_constant')


def _parse_finite_float(raw):
    try:
        value = float(raw)
    except (ValueError, OverflowError):
        raise ValueError('nonfinite_json_constant') from None
    if not math.isfinite(value):
        raise ValueError('nonfinite_json_constant')
    return value


def _load_pyperf_json(text):
    try:
        return json.loads(
            text,
            parse_float=_parse_finite_float,
            parse_constant=_reject_nonfinite_constant,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (RecursionError, OverflowError):
        raise ValueError('invalid_pyperf_payload') from None
    except ValueError as exc:
        if str(exc) in ('duplicate_json_key', 'nonfinite_json_constant'):
            raise
        raise ValueError('invalid_pyperf_payload') from None


def _to_nanoseconds(value, factor):
    try:
        scaled = Decimal(str(value)) * Decimal(factor)
    except (InvalidOperation, ValueError, OverflowError):
        raise ValueError('invalid_pyperf_value') from None
    if not scaled.is_finite():
        raise ValueError('invalid_pyperf_value')
    rounded = int(scaled.to_integral_value())
    if rounded > MAX_NS:
        raise ValueError('invalid_pyperf_value')
    return rounded


def _is_declared_absent(value):
    if value is False or value is None:
        return True
    return type(value) is str and value.strip().lower() in _ABSENCE_MARKERS


def _check_profiling_contamination(obj, *, depth=0, scan_strings=False, skip_keys=()):
    if depth > MAX_METADATA_DEPTH:
        raise ValueError('invalid_pyperf_metadata')
    if isinstance(obj, Mapping):
        for raw_key, raw_value in obj.items():
            if type(raw_key) is not str:
                raise ValueError('invalid_pyperf_metadata')
            if depth == 0 and raw_key in skip_keys:
                continue
            if _PROFILING_MARKER_RE.search(raw_key) is not None:
                if not _is_declared_absent(raw_value):
                    raise ValueError('profiling_contamination_detected')
                continue
            child_scan = scan_strings or _STRING_SCAN_KEY_RE.search(raw_key) is not None
            _check_profiling_contamination(
                raw_value, depth=depth + 1, scan_strings=child_scan
            )
    elif isinstance(obj, list):
        if len(obj) > MAX_PYPERF_VALUES:
            raise ValueError('invalid_pyperf_metadata')
        for item in obj:
            _check_profiling_contamination(
                item, depth=depth + 1, scan_strings=scan_strings
            )
    elif type(obj) is str:
        if scan_strings and _PROFILING_MARKER_RE.search(obj) is not None:
            raise ValueError('profiling_contamination_detected')
    elif obj is not None and type(obj) is not bool and not _strict_finite_number(obj):
        raise ValueError('invalid_pyperf_metadata')


def _validate_loops(mapping):
    for field in ('loops', 'inner_loops'):
        if field in mapping and (type(mapping[field]) is not int or mapping[field] < 1):
            raise ValueError('invalid_pyperf_loops')


def _validate_warmups(warmups):
    if warmups is None:
        return 0
    if type(warmups) is not list or len(warmups) > MAX_PYPERF_VALUES:
        raise ValueError('invalid_pyperf_warmups')
    run_warmups = 0
    for pair in warmups:
        if type(pair) not in (list, tuple) or len(pair) != 2:
            raise ValueError('invalid_pyperf_warmups')
        loops, wval = pair
        if type(loops) is not int or loops < 1:
            raise ValueError('invalid_pyperf_warmups')
        if not _strict_finite_number(wval) or wval < 0:
            raise ValueError('invalid_pyperf_warmups')
        run_warmups += 1
    return run_warmups


def _resolve_binding(top_meta, bench_meta, field, expected, validator):
    top_present = field in top_meta
    bench_present = field in bench_meta
    if not top_present and not bench_present:
        raise ValueError('pyperf_binding_mismatch')
    top_val = top_meta.get(field) if top_present else None
    bench_val = bench_meta.get(field) if bench_present else None
    if top_present and (not validator(top_val) or top_val != expected):
        raise ValueError('pyperf_binding_mismatch')
    if bench_present and (not validator(bench_val) or bench_val != expected):
        raise ValueError('pyperf_binding_mismatch')


def parse_pyperf_benchmark(payload, *, expected_workload_sha256, expected_source_revision):
    """Strictly parse a pyperf-format JSON payload into ONE grouped block summary.

    Repeated runs and iterations remain grouped inside this single block and are
    never emitted as independent matched pairs. Rejects malformed payloads, empty
    or zero-iteration benchmarks, non-finite/bool/negative values, profiling
    contamination markers, unknown units, and missing or mismatched workload or
    source bindings. Does not verify external provenance or authorize acceptance.
    """
    if not _digest(expected_workload_sha256) or not _revision_digest(expected_source_revision):
        raise ValueError('invalid_expected_binding')

    if type(payload) is bytes:
        if not payload or len(payload) > MAX_PYPERF_BYTES:
            raise ValueError('invalid_pyperf_payload')
        try:
            text = payload.decode('utf-8')
        except UnicodeDecodeError:
            raise ValueError('invalid_pyperf_payload') from None
        data = _load_pyperf_json(text)
    elif type(payload) is str:
        try:
            encoded_len = len(payload.encode('utf-8'))
        except UnicodeEncodeError:
            raise ValueError('invalid_pyperf_payload') from None
        if not payload or encoded_len > MAX_PYPERF_BYTES:
            raise ValueError('invalid_pyperf_payload')
        data = _load_pyperf_json(payload)
    elif isinstance(payload, Mapping):
        data = dict(payload)
    else:
        raise ValueError('invalid_pyperf_payload')

    if not isinstance(data, Mapping):
        raise ValueError('invalid_pyperf_payload')
    _check_profiling_contamination(data, skip_keys=('metadata', 'benchmarks'))
    top_meta_raw = data.get('metadata', {})
    if not isinstance(top_meta_raw, Mapping):
        raise ValueError('invalid_pyperf_metadata')
    _check_profiling_contamination(top_meta_raw)
    _validate_loops(top_meta_raw)

    benchmarks_raw = data.get('benchmarks')
    if type(benchmarks_raw) is not list or not 1 <= len(benchmarks_raw) <= MAX_PYPERF_BENCHMARKS:
        raise ValueError('empty_or_invalid_pyperf_benchmarks')

    parsed_benchmarks = []
    seen_names = set()
    total_runs = 0
    total_iterations = 0

    for entry in benchmarks_raw:
        if not isinstance(entry, Mapping):
            raise ValueError('invalid_pyperf_benchmark')
        _check_profiling_contamination(entry, skip_keys=('metadata', 'runs'))
        bench_meta = entry.get('metadata', {})
        if not isinstance(bench_meta, Mapping):
            raise ValueError('invalid_pyperf_metadata')
        _check_profiling_contamination(bench_meta)

        _resolve_binding(
            top_meta_raw, bench_meta, 'workload_sha256', expected_workload_sha256, _digest
        )
        _resolve_binding(
            top_meta_raw, bench_meta, 'source_revision', expected_source_revision, _revision_digest
        )

        if 'name' in bench_meta:
            name = bench_meta['name']
        elif 'name' in entry:
            name = entry['name']
        elif len(benchmarks_raw) == 1 and 'name' in top_meta_raw:
            name = top_meta_raw['name']
        else:
            name = None
        if not _text(name, 256) or name != name.strip() or name in seen_names:
            raise ValueError('invalid_or_duplicate_pyperf_benchmark')
        seen_names.add(name)

        if 'unit' in bench_meta:
            raw_unit = bench_meta['unit']
        elif 'unit' in top_meta_raw:
            raw_unit = top_meta_raw['unit']
        else:
            raw_unit = 'second'
        if type(raw_unit) is not str or raw_unit.lower() not in _PYPERF_UNITS:
            raise ValueError('invalid_pyperf_unit')
        unit_name = raw_unit.lower()
        factor = _PYPERF_UNITS[unit_name]

        _validate_loops(bench_meta)

        runs_raw = entry.get('runs')
        if type(runs_raw) is not list or not 1 <= len(runs_raw) <= MAX_PYPERF_RUNS:
            raise ValueError('empty_or_invalid_pyperf_runs')

        grouped_runs = []
        all_values = []
        all_values_ns = []
        warmup_count = 0

        for run_index, run in enumerate(runs_raw):
            if not isinstance(run, Mapping):
                raise ValueError('invalid_pyperf_run')
            _check_profiling_contamination(run, skip_keys=('metadata', 'values', 'warmups'))
            run_meta = run.get('metadata', {})
            if not isinstance(run_meta, Mapping):
                raise ValueError('invalid_pyperf_metadata')
            _check_profiling_contamination(run_meta)

            if 'workload_sha256' in run_meta and (
                not _digest(run_meta['workload_sha256'])
                or run_meta['workload_sha256'] != expected_workload_sha256
            ):
                raise ValueError('pyperf_binding_mismatch')
            if 'source_revision' in run_meta and (
                not _revision_digest(run_meta['source_revision'])
                or run_meta['source_revision'] != expected_source_revision
            ):
                raise ValueError('pyperf_binding_mismatch')

            _validate_loops(run_meta)
            _validate_loops(run)

            if 'values' not in run:
                run_warmups = _validate_warmups(run.get('warmups'))
                if run_warmups == 0:
                    raise ValueError('empty_or_zero_iteration_benchmark')
                warmup_count += run_warmups
                continue

            values = run.get('values')
            if type(values) is not list or not 1 <= len(values) <= MAX_PYPERF_VALUES:
                raise ValueError('empty_or_zero_iteration_benchmark')
            run_values = []
            run_values_ns = []
            for value in values:
                if not _strict_finite_number(value):
                    raise ValueError('invalid_pyperf_value')
                if value < 0:
                    raise ValueError('negative_pyperf_value')
                if value == 0:
                    raise ValueError('zero_pyperf_duration')
                ns = _to_nanoseconds(value, factor)
                if ns <= 0:
                    raise ValueError('zero_pyperf_duration')
                run_values.append(value)
                run_values_ns.append(ns)

            run_warmups = _validate_warmups(run.get('warmups'))

            warmup_count += run_warmups
            all_values.extend(run_values)
            all_values_ns.extend(run_values_ns)
            grouped_runs.append({
                'run_index': run_index,
                'iteration_count': len(run_values),
                'warmup_count': run_warmups,
                'values': run_values,
                'values_ns': run_values_ns,
            })

        if not all_values_ns:
            raise ValueError('empty_or_zero_iteration_benchmark')
        sorted_ns = sorted(all_values_ns)
        mid = len(sorted_ns) // 2
        if len(sorted_ns) % 2 == 1:
            median_ns = sorted_ns[mid]
        else:
            pair_sum = sorted_ns[mid - 1] + sorted_ns[mid]
            median_ns = pair_sum // 2 if pair_sum % 2 == 0 else pair_sum / 2
        total_runs += len(grouped_runs)
        total_iterations += len(all_values_ns)
        parsed_benchmarks.append({
            'name': name,
            'unit': unit_name,
            'run_count': len(grouped_runs),
            'iteration_count': len(all_values_ns),
            'warmup_count': warmup_count,
            'values': all_values,
            'values_ns': all_values_ns,
            'median_ns': median_ns,
            'min_ns': sorted_ns[0],
            'max_ns': sorted_ns[-1],
            'runs': grouped_runs,
        })

    return {
        'schema_version': 1,
        'source_format': 'pyperf',
        'workload_sha256': expected_workload_sha256,
        'source_revision': expected_source_revision,
        'block_count': 1,
        'independent_pairs_emitted': 0,
        'block_grouped': True,
        'benchmarks': parsed_benchmarks,
        'total_runs': total_runs,
        'total_iterations': total_iterations,
        'instrumentation': 'none_declared',
        'metadata_markers_clean': True,
        'provenance_verified': False,
        'independent_blocks_verified': False,
        'acceptance_authorized': False,
    }


def validate_stage_coverage(declared_stages, observed_stages):
    """Fail-closed check verifying every declared stage is present with valid duration.

    Accepts a non-empty list/tuple of unique stage names (for example
    ``DEFAULT_REQUIRED_STAGES = ('setup', 'parse', 'compute', 'export')``) and a
    mapping of ``stage_name -> duration`` or ``stage_name -> record``. Rejects
    missing stages, unknown/undeclared stages, non-finite/bool/negative durations,
    and empty-success, zero-work, or skipped indicators.
    """
    if type(declared_stages) not in (list, tuple) or not declared_stages:
        raise ValueError('invalid_declared_stages')
    declared = []
    declared_set = set()
    for stage in declared_stages:
        if type(stage) is not str or _STAGE_NAME_RE.fullmatch(stage) is None or stage in declared_set:
            raise ValueError('invalid_declared_stages')
        declared.append(stage)
        declared_set.add(stage)

    if not isinstance(observed_stages, Mapping):
        raise ValueError('invalid_observed_stages')
    observed_keys = set()
    for key in observed_stages:
        if type(key) is not str:
            raise ValueError('invalid_observed_stages')
        observed_keys.add(key)

    missing = [stage for stage in declared if stage not in observed_keys]
    if missing:
        raise ValueError('missing_required_stages')
    unknown = sorted(observed_keys - declared_set)
    if unknown:
        raise ValueError('unknown_observed_stages')

    stage_durations = {}
    stage_units = set()
    normalized_ns = {}
    all_convertible = True

    for stage in declared:
        record = observed_stages[stage]
        if _strict_finite_number(record):
            if record < 0:
                raise ValueError('negative_stage_duration')
            stage_durations[stage] = record
            stage_units.add('unspecified')
            all_convertible = False
            continue
        if not isinstance(record, Mapping):
            raise ValueError('invalid_stage_duration')

        if 'empty_success' in record and record['empty_success'] is not False:
            raise ValueError('empty_success_stage')
        if 'zero_work' in record and record['zero_work'] is not False:
            raise ValueError('zero_work_stage')
        if 'skipped' in record and record['skipped'] is not False:
            raise ValueError('skipped_stage')
        if 'status' in record and (type(record['status']) is not str or record['status'] != 'completed'):
            raise ValueError('incomplete_stage_status')

        for work_field in _STAGE_WORK_COUNT_FIELDS:
            if work_field in record:
                count = record[work_field]
                if type(count) is not int or count <= 0:
                    raise ValueError('zero_work_stage')

        present_duration_fields = [field for field in _STAGE_DURATION_UNITS if field in record]
        if len(present_duration_fields) != 1:
            raise ValueError('invalid_stage_duration')
        d_field = present_duration_fields[0]
        duration = record[d_field]
        if not _strict_finite_number(duration):
            raise ValueError('invalid_stage_duration')
        if duration < 0:
            raise ValueError('negative_stage_duration')

        unit, factor = _STAGE_DURATION_UNITS[d_field]
        stage_durations[stage] = duration
        stage_units.add(unit)
        if factor is None:
            all_convertible = False
        else:
            try:
                scaled = Decimal(str(duration)) * Decimal(factor)
            except (InvalidOperation, ValueError, OverflowError):
                raise ValueError('invalid_stage_duration') from None
            if not scaled.is_finite():
                raise ValueError('invalid_stage_duration')
            ns = int(scaled.to_integral_value())
            if ns > MAX_NS:
                raise ValueError('invalid_stage_duration')
            normalized_ns[stage] = ns

    return {
        'valid': True,
        'declared_stages': declared,
        'observed_stages': list(declared),
        'missing_stages': [],
        'unknown_stages': [],
        'stage_durations': stage_durations,
        'stage_durations_ns': normalized_ns if all_convertible else None,
        'total_duration_ns': sum(normalized_ns.values()) if all_convertible else None,
        'rejection_reasons': [],
        'provenance_verified': False,
        'acceptance_authorized': False,
    }


def _normalize_env(env, *, side):
    if not isinstance(env, Mapping):
        raise ValueError(f'invalid_environment:{side}')
    normalized = {}
    for key, value in env.items():
        if type(key) is not str or _ENV_KEY_RE.fullmatch(key) is None:
            raise ValueError(f'invalid_environment:{side}')
        if key == 'thread_count':
            if type(value) is not int or value < 1:
                raise ValueError('invalid_environment_field:thread_count')
            normalized[key] = value
        elif key in COMPARABLE_ENV_FIELDS:
            if (type(value) is not str or not 1 <= len(value) <= 256
                    or not value.isascii() or not value.isprintable()
                    or value != value.strip()
                    or value.lower() in _ENV_PLACEHOLDERS):
                raise ValueError(f'invalid_environment_field:{key}')
            normalized[key] = value
        else:
            if type(value) is bool:
                normalized[key] = value
            elif type(value) is int:
                normalized[key] = value
            elif type(value) is float:
                if not math.isfinite(value):
                    raise ValueError(f'invalid_environment_field:{key}')
                normalized[key] = value
            elif type(value) is str:
                if (not 1 <= len(value) <= 256 or not value.isascii()
                        or not value.isprintable() or value != value.strip()
                        or value.lower() in _ENV_PLACEHOLDERS):
                    raise ValueError(f'invalid_environment_field:{key}')
                normalized[key] = value
            else:
                raise ValueError(f'invalid_environment_field:{key}')
    for required in COMPARABLE_ENV_FIELDS:
        if required not in normalized:
            raise ValueError(f'missing_environment_field:{required}')
    return normalized


def assert_comparable_environment(baseline_env, candidate_env):
    """Fail-closed environment comparability check blocking cross-model/arch pooling.

    Requires ``cpu_model``, ``architecture``, ``os``, ``python_version``,
    ``thread_count``, and ``allocator`` (plus any extra declared environment keys)
    to be present, valid, non-placeholder, and strictly equal across both arms.
    """
    base = _normalize_env(baseline_env, side='baseline')
    cand = _normalize_env(candidate_env, side='candidate')
    all_keys = sorted(set(base) | set(cand))
    for key in all_keys:
        if key not in base or key not in cand:
            raise ValueError(f'incomparable_environment:{key}')
        if type(base[key]) is not type(cand[key]) or base[key] != cand[key]:
            raise ValueError(f'incomparable_environment:{key}')
    return {
        'comparable': True,
        'environment_sha256': _sha(_canonical(base)),
        'fields': dict(sorted(base.items())),
        'cross_architecture_pooling_blocked': True,
        'provenance_verified': False,
        'acceptance_authorized': False,
    }
