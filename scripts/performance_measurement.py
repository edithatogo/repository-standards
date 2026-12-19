"""Bounded, unprofiled short-CLI observations for the existing paired evaluator.

Only trusted commands known not to spawn children are in scope. This is not
a process-group resource guard, profiler, source attestation or acceptance gate.
"""

import base64
import hashlib
import json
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
