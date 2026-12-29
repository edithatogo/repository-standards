"""One explicitly authorized synthetic CPU experiment, inside the isolated container."""

import hashlib
import http.client
import json
import os
import re
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from decision_native_batch import prepare_requests, evaluate_responses
from decision_reference_cohort import prepare_reference_requests, evaluate_reference_responses
from decision_conflict_cohort import prepare_conflict_requests, evaluate_conflict_responses
from decision_native_choice import ChoiceError, MAX_RESPONSE_BYTES, normalize_response

MODEL_ALIAS = 'liquid-d1-q4-research'
PORT = 18883
MAX_REQUESTS = 32
REFERENCE_REQUESTS = 128
CONFLICT_REQUESTS = 24
MAX_SECONDS = 420
EXPECTED_LIBRARIES = frozenset(('ld-linux-x86-64.so.2', 'libc.so.6', 'libcrypto.so.3',
                               'libgcc_s.so.1', 'libgomp.so.1', 'libm.so.6',
                               'libssl.so.3', 'libstdc++.so.6'))
ROOT = Path('/probe')
SERVER = Path('/runtime/llama-b11960/llama-server')
MODEL = Path('/model/d1-2B-Q4_0.gguf')
FIXTURE = ROOT / 'tests/fixtures/decision-maintenance-v1.json'
ENV = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': '/tmp', 'LC_ALL': 'C.UTF-8',
       'LD_LIBRARY_PATH': str(SERVER.parent), 'OMP_NUM_THREADS': '3',
       'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'}


class ProbeError(ValueError):
    """Fixed public diagnostic."""


def need(condition, reason):
    if not condition:
        raise ProbeError(reason)


def version_definitions(output):
    result = set()
    active = False
    for line in output.splitlines():
        if line.startswith('Version definition section'):
            active = True
            continue
        if line.startswith('Version ') and ' section ' in line:
            active = False
        if active:
            match = re.search(r'\bName:\s+([A-Za-z0-9][A-Za-z0-9._+\-]{0,254})\s*$', line)
            if match:
                result.add(match.group(1))
    return result


def _digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def isolation():
    status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines()
                  if ':' in line)
    cg = Path('/sys/fs/cgroup')
    quota, period = (cg / 'cpu.max').read_text().split()
    checks = {
        'nonroot': os.getuid() == os.geteuid() == os.getgid() == 65534,
        'no_capabilities': all(int(status[k].strip(), 16) == 0 for k in
                               ('CapEff', 'CapPrm', 'CapBnd', 'CapAmb')),
        'no_new_privileges': status['NoNewPrivs'].strip() == '1',
        'seccomp': status['Seccomp'].strip() == '2',
        'loopback_only': {name for _, name in socket.if_nameindex()} == {'lo'},
        'readonly_mounts': all(os.statvfs(path).f_flag & os.ST_RDONLY for path in
                               ('/', '/runtime', '/model', '/probe')),
        'scratch_noexec': bool(os.statvfs('/tmp').f_flag & os.ST_NOEXEC),
        'no_credentials': not any(any(word in k.upper() for word in
                                      ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY', 'CREDENTIAL'))
                                  for k in os.environ),
        'no_docker_socket': not Path('/var/run/docker.sock').exists(),
        'memory_limit': (cg / 'memory.max').read_text().strip() == '6442450944',
        'no_swap': (cg / 'memory.swap.max').read_text().strip() == '0',
        'pid_limit': (cg / 'pids.max').read_text().strip() == '128',
        'cpu_limit': quota.isdecimal() and period.isdecimal()
                     and int(quota) == 3 * int(period) and int(period) > 0,
    }
    return {key: bool(value) for key, value in checks.items()}


def check_base(requirements):
    """Static version-definition checks against the pinned image, not all symbols."""
    need(type(requirements) is dict and set(requirements) == EXPECTED_LIBRARIES,
         'unexpected_external_inventory')
    records = {}
    for name, versions in sorted(requirements.items()):
        path = (Path('/usr/lib/x86_64-linux-gnu') / name).resolve(strict=True)
        need(path.is_relative_to(Path('/usr/lib/x86_64-linux-gnu')) and path.is_file(),
             'base_library_unavailable')
        need(type(versions) is list and len(versions) <= 256 and all(
            isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+\-]{0,254}', v)
            for v in versions), 'unexpected_version_requirement')
        result = subprocess.run(['/usr/bin/readelf', '-W', '-V', str(path)],
                                env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=15, check=True)
        need(len(result.stdout) <= 2 * 1024 * 1024, 'base_version_output_bound')
        present = version_definitions(result.stdout.decode('ascii', errors='strict'))
        missing = sorted(set(versions) - present)
        records[name] = {'sha256': _digest(path), 'required_versions': versions,
                         'missing_versions': missing, 'version_definitions_match': not missing}
    return records


def post_local(body, timeout):
    connection = http.client.HTTPConnection('127.0.0.1', PORT, timeout=timeout)
    try:
        connection.request('POST', '/v1/systemone', body=body,
                           headers={'Content-Type': 'application/json', 'Connection': 'close'})
        response = connection.getresponse()
        if response.status == 200:
            return 'response', response.read(MAX_RESPONSE_BYTES + 1)
        return ('refused' if 400 <= response.status < 500 else 'unavailable'), None
    except (OSError, http.client.HTTPException):
        return 'unavailable', None
    finally:
        connection.close()


def collect(fixture, post, *, remaining, reference=False, conflict=False):
    """Exactly one fixed research cohort; no adaptive calls or retries."""
    need(type(reference) is type(conflict) is bool and not (reference and conflict),
         'invalid_research_cohort')
    plan = (prepare_conflict_requests() if conflict else prepare_reference_requests() if reference
            else prepare_requests(fixture))
    expected = CONFLICT_REQUESTS if conflict else REFERENCE_REQUESTS if reference else MAX_REQUESTS
    need(sum(map(len, plan.values())) == expected, 'fixture_request_budget')
    records = {arm: {} for arm in plan}
    timings = []
    failures = 0
    for arm, requests in plan.items():
        for key, body in requests.items():
            budget = remaining()
            if budget <= 0 or failures >= 3:
                break
            start = time.monotonic()
            status, raw = post(body, min(40, budget))
            timings.append(round((time.monotonic() - start) * 1000))
            row = {'request_sha256': hashlib.sha256(body).hexdigest(), 'status': status}
            if status == 'response':
                row['response'] = raw
                try:
                    normalize_response(raw, expected_model=MODEL_ALIAS)
                    failures = 0
                except ChoiceError:
                    failures += 1
            else:
                need(status in ('unavailable', 'refused'), 'invalid_transport_status')
                failures += 1
            records[arm][key] = row
        if remaining() <= 0 or failures >= 3:
            break
    result = (evaluate_conflict_responses(records, expected_model=MODEL_ALIAS) if conflict
              else evaluate_reference_responses(records, expected_model=MODEL_ALIAS) if reference
              else evaluate_responses(fixture, records, expected_model=MODEL_ALIAS))
    valid = sum(row['observation']['status'] == 'ok' for arm in result['receipts'].values()
                for row in arm.values())
    return {'attempted': len(timings), 'valid_responses': valid, 'complete': valid == expected,
            'request_elapsed_ms': timings, 'diagnostic': result,
            'promotion_authorized': False, 'write_authorized': False}


def wait_ready(process):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline and process.poll() is None:
        conn = http.client.HTTPConnection('127.0.0.1', PORT, timeout=2)
        try:
            conn.request('GET', '/health')
            response = conn.getresponse()
            if response.status == 200 and response.read(1025):
                return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(1)
    raise ProbeError('runtime_not_ready')


def run(report):
    requirements = json.loads((ROOT / 'requirements.json').read_text())
    reference = requirements.get('reference_cohort', False)
    conflict = requirements.get('conflict_cohort', False)
    need(type(reference) is type(conflict) is bool and not (reference and conflict),
         'invalid_research_cohort')
    report['reference_cohort'] = reference
    report['conflict_cohort'] = conflict
    report['isolation'] = isolation()
    need(all(report['isolation'].values()), 'isolation_unqualified')
    report['base_libraries'] = check_base(requirements['external_versions'])
    need(all(row['version_definitions_match'] for row in report['base_libraries'].values()),
         'base_version_requirements_unmet')
    need(_digest(SERVER) == requirements['server_sha256']
         and MODEL.stat().st_size == requirements['model_bytes']
         and _digest(MODEL) == requirements['model_sha256'], 'mounted_asset_identity')
    report['mounted_asset_bytes_verified'] = True
    # Trusted pinned loader, only within the checked container. This is a
    # workload-specific resolution check, not all optional plugin closure.
    loader = subprocess.run(['/lib64/ld-linux-x86-64.so.2', '--list', str(SERVER)],
                            env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=15)
    need(loader.returncode == 0 and len(loader.stdout) <= 65536
         and b'not found' not in loader.stdout, 'loader_resolution_failed')
    report['loader_list_passed'] = True
    report['loader_list_sha256'] = hashlib.sha256(loader.stdout).hexdigest()
    start = time.monotonic()
    with tempfile.TemporaryFile(mode='w+b') as log:
        process = subprocess.Popen([str(SERVER), '-m', str(MODEL), '--alias', MODEL_ALIAS,
                                    '--host', '127.0.0.1', '--port', str(PORT),
                                    '-c', '8192', '-b', '8192', '-ub', '8192',
                                    '-t', '3', '-ngl', '0', '-np', '1', '--jinja'],
                                   cwd=SERVER.parent, env=ENV, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=log)
        report['runtime_started'] = True
        try:
            wait_ready(process)
            report['load_elapsed_ms'] = round((time.monotonic() - start) * 1000)
            report['runtime_ready'] = True
            deadline = time.monotonic() + MAX_SECONDS
            report.update(collect(FIXTURE, post_local, remaining=lambda: deadline - time.monotonic(),
                                  reference=reference, conflict=conflict))
            report['actual_model_responses_observed'] = report['valid_responses'] > 0
            report['model_executed'] = report['actual_model_responses_observed']
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=8)
            report['process_reaped'] = process.poll() is not None
            # Only fixed diagnostics, never raw server logs.
            report['server_exit_code'] = process.returncode
            try:
                peak = Path('/sys/fs/cgroup/memory.peak').read_text().strip()
                report['cgroup_peak_bytes'] = int(peak) if peak.isdecimal() else None
            except OSError:
                report['cgroup_peak_bytes'] = None


def main():
    report = {'schema_version': 1, 'scope': 'owner_authorized_synthetic_cpu_research',
              'runtime_started': False, 'runtime_ready': False, 'model_executed': False,
              'complete': False, 'independent_labels_verified': False,
              'production_runtime_qualified': False, 'promotion_authorized': False,
              'write_authorized': False, 'merge_authorized': False}
    try:
        run(report)
    except ProbeError as error:
        report['reason'] = str(error)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError):
        report['reason'] = 'native_research_unqualified'
    print(json.dumps(report, sort_keys=True, separators=(',', ':')), flush=True)
    return 0 if report['complete'] and report.get('process_reaped') is True else 2


if __name__ == '__main__':
    raise SystemExit(main())
