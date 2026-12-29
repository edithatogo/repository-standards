"""One frozen authored Qwen scorer canary on a public, isolated CPU runner.

Planning and requirements rendering perform no inference. Only the explicit
main-branch manual controller can acquire assets and start the bounded worker.
Observed scorer execution never becomes independent labels or model admission.
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
CONDITION_PATH = ROOT / 'profiles/qwen-reranker-cpu-condition.json'
CONDITION_ID = 'qwen_reranker_06b_cpu_functional_v1'
PURPOSE = 'authored_reranker_functional_canary'
CONDITION_SHA256 = 'b4817436c9bd5f39f8d6071113614780e72748ba634be7c7cc0debeda16b8942'
LOCK_SHA256 = '1af6b68c25efb3e4919a4bc73b01523ca9cd11a415045166de1780884fd3c9d2'
CONTRACT_COMMIT = '195c374eb6cdc585dcfae538a4bd41f3bc308fe8'
CONTRACT_TREE = '409d6754d6d7b9431671f04d5b8a5fe2bc8ffa62'
CONTRACT_PACKAGE_SHA256 = 'e330ed4b9a75084535cdc317c3ce2389402475df15eb2f65376fd563f206bcea'
GIB = 1024 ** 3
MAX_JSON_BYTES = 2 * 1024 ** 2
POLL_SECONDS = 0.25
TERMINAL_TRANSITION_SECONDS = 2
TERMINAL_TRANSITION_OBSERVATIONS = 9
BUDGETS = {
    'max_candidate_forwards': 3, 'max_complete_input_tokens': 2048,
    'per_forward_seconds': 60, 'scoring_seconds': 180,
    'preparation_seconds': 120, 'active_worker_seconds': 330,
    'cleanup_seconds': 20, 'memory_max_bytes': 6 * GIB, 'swap_max_bytes': 0,
    'cpu_threads': 3, 'asset_acquisition_seconds': 180,
    'min_available_memory_bytes': 8 * GIB, 'min_disk_free_bytes': 6 * GIB,
    'maximum_spend_usd': 0,
}
FALSE_CLAIMS = {
    'decision_model_executed': False, 'paired_evaluation': False,
    'independent_labels_verified': False, 'semantic_accuracy_evaluated': False,
    'reranker_benefit_evaluated': False, 'promotion_authorized': False,
    'write_authorized': False, 'qualification_status': 'unqualified',
}


class CanaryError(ValueError):
    """Fixed diagnostic; no provider body, signed URL or private exception text."""


def need(value, reason):
    if not value:
        raise CanaryError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(',', ':'), allow_nan=False).encode()


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def read_json(path):
    path = Path(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
         and 0 < info.st_size <= MAX_JSON_BYTES, 'invalid_receipt_file')
    with path.open('rb') as stream:
        raw = stream.read(MAX_JSON_BYTES + 1)
    need(len(raw) == info.st_size, 'receipt_file_changed')
    value = json.loads(raw, object_pairs_hook=_pairs,
                       parse_constant=lambda _: need(False, 'nonfinite_json'))
    need(type(value) is dict, 'object_required')
    return value


def write_json(path, value, *, exclusive=False):
    path = Path(path)
    raw = canonical(value) + b'\n'
    need(len(raw) <= MAX_JSON_BYTES, 'receipt_size_limit')
    if exclusive:
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def copy_bound_file(source, destination, expected_sha256=None):
    """Retain original frozen input/install bytes, including insertion order."""
    source = plain_path(Path(source).absolute())
    info = source.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
         and 0 < info.st_size <= MAX_JSON_BYTES, 'input_copy_bound')
    raw = source.read_bytes()
    need(len(raw) == info.st_size and (expected_sha256 is None or sha256(raw) == expected_sha256),
         'input_copy_identity')
    with Path(destination).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def plain_path(value):
    path = Path(value)
    need(path.is_absolute() and '..' not in path.parts
         and re.fullmatch(r'/[A-Za-z0-9_./-]+', str(path)), 'invalid_runner_path')
    for parent in (path, *path.parents):
        need(not parent.is_symlink(), 'runner_symlink')
    return path


def normalized_name(name):
    need(type(name) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', name),
         'invalid_distribution_name')
    return re.sub(r'[-_.]+', '-', name.lower())


def validate_lock(lock):
    need(lock.get('evidence_kind') == 'cpu_runtime_wheel_lock'
         and type(lock.get('wheels')) is list and len(lock['wheels']) == 42,
         'runtime_lock_inventory')
    wheels = {}
    for row in lock['wheels']:
        need(type(row) is dict and set(row) == {'name', 'version', 'url', 'sha256'},
             'runtime_wheel_fields')
        name = normalized_name(row['name'])
        parsed = urlsplit(row['url'])
        need(name not in wheels and name != 'pip' and not name.startswith('nvidia-')
             and name != 'triton' and type(row['version']) is str
             and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.+_-]*', row['version'])
             and parsed.scheme == 'https' and not parsed.username and not parsed.password
             and parsed.port in (None, 443) and not parsed.query and not parsed.fragment
             and parsed.hostname in ('files.pythonhosted.org', 'download.pytorch.org',
                                     'download-r2.pytorch.org')
             and parsed.path.endswith('.whl') and not any(c.isspace() for c in row['url'])
             and re.fullmatch(r'[0-9a-f]{64}', row['sha256']), 'runtime_wheel_identity')
        wheels[name] = row
    return wheels


def verify_contract_source(source):
    """Use the received package verifier without installing a distribution."""
    from install_verified_local_package import (
        _discover_packages, _read_regular_file, compute_canonical_package_sha256,
        verify_git_checkout,
    )
    source = plain_path(Path(source).absolute())
    verify_git_checkout(source, expected_commit=CONTRACT_COMMIT, expected_tree=CONTRACT_TREE)
    project = _read_regular_file(source / 'pyproject.toml', source)
    _, files = _discover_packages(source, tomllib.loads(project.decode()))
    digest = compute_canonical_package_sha256(
        project, [(rel, _read_regular_file(source / rel, source)) for rel, _ in files])
    need(digest == CONTRACT_PACKAGE_SHA256, 'contract_package_identity')
    package_root = source / 'src'
    for name, module in tuple(sys.modules.items()):
        if name == 'models_lang_decisions' or name.startswith('models_lang_decisions.'):
            need(Path(module.__file__).resolve().is_relative_to(package_root),
                 'contract_already_loaded_elsewhere')
    sys.dont_write_bytecode = True
    if str(package_root) not in sys.path:
        sys.path.insert(0, str(package_root))
    return {'source': str(source), 'commit': CONTRACT_COMMIT, 'tree': CONTRACT_TREE,
            'package_sha256': digest}


def load_inputs(condition_path=CONDITION_PATH):
    """Validate frozen bytes before any acquisition, runtime import or launch."""
    need(file_sha256(condition_path) == CONDITION_SHA256, 'condition_identity')
    condition = read_json(condition_path)
    need(condition['schema_version'] == 1 and condition['condition_id'] == CONDITION_ID
         and condition['purpose'] == PURPOSE and type(condition['execution_enabled']) is bool
         and condition['repository'] == {'full_name': 'edithatogo/repository-standards', 'id': 1318044577}
         and condition['budgets'] == BUDGETS
         and condition['qualification_status'] == 'unqualified', 'condition_policy')
    inputs = {}
    for name in ('fixture', 'asset_manifest', 'runtime_lock'):
        binding = condition[name]
        relative = Path(binding['path'])
        need(not relative.is_absolute() and '..' not in relative.parts, 'input_path')
        path = plain_path(ROOT / relative)
        need(file_sha256(path) == binding['sha256'], 'input_identity')
        inputs[name] = read_json(path)
    need(condition['runtime_lock']['sha256'] == LOCK_SHA256, 'runtime_lock_identity')
    wheels = validate_lock(inputs['runtime_lock'])
    runtime = condition['runtime_condition']
    need(runtime == {'python_version': '3.12.16',
                     'packages': {name: row['version'] for name, row in wheels.items()},
                     'lock_sha256': LOCK_SHA256, 'threads': 3,
                     'attention_backend': 'sdpa', 'compute_dtype': 'float32'}, 'runtime_condition')
    fixture = inputs['fixture']
    need(fixture['schema_version'] == 1 and fixture['purpose'] == PURPOSE
         and fixture['decision_origin'] == 'authored_test_fixture'
         and fixture['decision_model_executed'] is False and fixture['paired_evaluation'] is False,
         'fixture_origin')
    source = fixture['source']
    need(source['repository'] == 'edithatogo/repository-standards'
         and re.fullmatch(r'[0-9a-f]{40}', source['revision'])
         and type(source['files']) is dict and bool(source['files']), 'fixture_source')
    for name, expected in source['files'].items():
        relative = Path(name)
        need(not relative.is_absolute() and '..' not in relative.parts
             and file_sha256(plain_path(ROOT / relative)) == expected, 'fixture_source_bytes')
    from issue_reranker_assets import validate_manifest
    from issue_triage_rerank import prepare_native
    validate_manifest(inputs['asset_manifest'])
    prepared = prepare_native(fixture['snapshot'], fixture['snapshot'],
                              fixture['saved_decision_utf8'].encode(), identity=fixture['identity'])
    need(prepared['disposition'] == 'prepared'
         and prepared['request'] == fixture['prepared_request']
         and prepared['request_sha256'] == fixture['prepared_request_sha256']
         and prepared['max_candidate_pairs'] == 3, 'fixture_preparation')
    return condition, inputs, prepared


def requirements(lock):
    return ''.join(f"{row['name']} @ {row['url']} --hash=sha256:{row['sha256']}\n"
                   for row in validate_lock(lock).values())


def verify_install(lock, report, runtime):
    wheels = validate_lock(lock)
    need(type(report.get('install')) is list, 'install_report_missing')
    observed = {}
    for row in report['install']:
        metadata, download = row['metadata'], row['download_info']
        name = normalized_name(metadata['name'])
        need(name not in observed and name in wheels, 'install_report_inventory')
        expected = wheels[name]
        need(metadata['version'] == expected['version']
             and unquote(download['url']) == unquote(expected['url'])
             and download['archive_info']['hashes']['sha256'] == expected['sha256'],
             'install_report_identity')
        observed[name] = metadata['version']
    expected_versions = {name: row['version'] for name, row in wheels.items()}
    installed = {}
    for item in importlib.metadata.distributions():
        name = normalized_name(item.metadata['Name'])
        need(name not in installed, 'installed_distribution_duplicate')
        installed[name] = item.version
    need(observed == expected_versions
         and {k: v for k, v in installed.items() if k != 'pip'} == expected_versions
         and platform.python_version() == runtime['python_version'], 'installed_runtime_closure')
    return {'verified': True, 'python_version': platform.python_version(),
            'packages': observed, 'bootstrap_excluded': ['pip'], 'lock_sha256': LOCK_SHA256}


def github_context(event, environment, checked_out_sha):
    expected = {
        'GITHUB_REPOSITORY': 'edithatogo/repository-standards',
        'GITHUB_REPOSITORY_ID': '1318044577', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
        'GITHUB_REF': 'refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1',
        'RUNNER_ENVIRONMENT': 'github-hosted', 'RUNNER_OS': 'Linux', 'RUNNER_ARCH': 'X64',
        'GITHUB_WORKFLOW_REF': ('edithatogo/repository-standards/.github/workflows/'
                                'qwen-reranker-cpu-canary.yml@refs/heads/main'),
    }
    need(all(environment.get(k) == v for k, v in expected.items()), 'public_manual_context')
    repository = event.get('repository', {})
    need(repository.get('id') == 1318044577
         and repository.get('full_name') == 'edithatogo/repository-standards'
         and repository.get('private') is False and repository.get('visibility') == 'public'
         and repository.get('fork') is False and repository.get('archived') is False
         and repository.get('default_branch') == 'main', 'repository_context')
    need(event.get('inputs', {}).get('execute_native_canary') in (True, 'true'),
         'explicit_dispatch_required')
    run_id, source = environment.get('GITHUB_RUN_ID', ''), environment.get('GITHUB_SHA', '')
    need(re.fullmatch(r'[1-9][0-9]*', run_id) and re.fullmatch(r'[0-9a-f]{40}', source)
         and source == checked_out_sha, 'checkout_identity')
    return {'repository': 'edithatogo/repository-standards', 'repository_id': 1318044577,
            'repository_visibility': 'public', 'route': 'github_standard_public',
            'runner_environment': 'github-hosted', 'runner_label': 'ubuntu-24.04',
            'run_id': run_id, 'run_attempt': 1, 'trigger': 'workflow_dispatch',
            'ref': 'refs/heads/main', 'source_sha': source, 'maximum_spend_usd': 0}


def _integer(value):
    need(type(value) is str and value.strip().isdigit(), 'integer_observation_missing')
    return int(value.strip())


def _counters(path):
    result = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        need(len(parts) == 2 and parts[0] not in result, 'counter_observation_missing')
        result[parts[0]] = _integer(parts[1])
    return result


def hardware_preflight(work):
    """Account for all visible ancestor caps, requiring the initial cgroup root."""
    need(platform.machine() == 'x86_64'
         and os.readlink('/proc/self/ns/cgroup') == 'cgroup:[4026531835]', 'host_cgroup_namespace')
    mount = Path('/sys/fs/cgroup')
    mounts = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left, separator, right = line.partition(' - ')
        fields = left.split()
        if separator and len(fields) >= 6 and fields[4] == str(mount):
            mounts.append((fields[3], right.split()[0]))
        need(not (len(fields) >= 6 and fields[4].startswith(str(mount) + '/')), 'nested_cgroup_mount')
    need(mounts == [('/', 'cgroup2')]
         and 'memory' in (mount / 'cgroup.controllers').read_text().split(), 'host_cgroup_root')
    membership = Path('/proc/self/cgroup').read_text().splitlines()
    need(len(membership) == 1 and membership[0].startswith('0::/'), 'host_cgroup_membership')
    group = Path(membership[0][3:])
    need('..' not in group.parts and len(group.parts) <= 33, 'host_cgroup_membership')
    meminfo = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == 'kB':
            meminfo[parts[0].rstrip(':')] = _integer(parts[1]) * 1024
    available = meminfo['MemAvailable']
    observations = []
    node = mount / str(group).lstrip('/')
    while node != mount:
        limit = (node / 'memory.max').read_text().strip()
        current = _integer((node / 'memory.current').read_text())
        need(limit == 'max' or limit.isdigit(), 'host_memory_limit')
        numeric = None if limit == 'max' else int(limit)
        if numeric is not None:
            available = min(available, max(0, numeric - current))
        observations.append({'group': str(node.relative_to(mount)), 'maximum': numeric, 'current': current})
        node = node.parent
    need(not (mount / 'memory.max').exists() and not (mount / 'memory.current').exists(),
         'host_memory_root_ambiguous')
    disk = shutil.disk_usage(work).free
    netns = os.readlink('/proc/self/ns/net')
    need(re.fullmatch(r'net:\[\d+\]', netns)
         and available >= BUDGETS['min_available_memory_bytes']
         and disk >= BUDGETS['min_disk_free_bytes'], 'host_capacity')
    return {'verified': True, 'architecture': 'x86_64', 'accounting_complete': True,
            'effective_available_memory_bytes': available, 'disk_free_bytes': disk,
            'parent_netns': netns, 'ancestor_memory': observations}


ACQUISITION_ENV_KEYS = (
    'CURL_CA_BUNDLE', 'SSL_CERT_FILE', 'SSL_CERT_DIR',
    'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY',
    'http_proxy', 'https_proxy', 'all_proxy', 'no_proxy',
)


def acquisition_environment(environment=None):
    """Retain transport routing and trust settings, without provider credentials."""
    environment = os.environ if environment is None else environment
    result = {'PATH': '/usr/bin:/bin', 'LANG': 'C'}
    for name in ACQUISITION_ENV_KEYS:
        if name in environment:
            value = environment[name]
            need(type(value) is str and len(value) <= 8192 and '\x00' not in value,
                 'asset_transport_environment')
            result[name] = value
    return result


def acquire_assets(manifest, directory, *, receipt_path):
    """One anonymous pass; retain bounded numeric diagnostics even on failure."""
    began = time.monotonic()
    deadline = began + BUDGETS['asset_acquisition_seconds']
    need(type(manifest['assets']) is dict and 0 < len(manifest['assets']) <= 6, 'asset_inventory')
    records = []
    for name, expected in manifest['assets'].items():
        need(type(name) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}', name),
             'asset_filename')
        records.append({'name': name, 'bytes': expected['bytes'], 'sha256': expected['sha256'],
                        'source_route': 'resolve' if expected.get('publisher_lfs_sha256') else 'raw',
                        'status': 'not_attempted', 'attempted': False, 'curl_exit_code': None,
                        'http_status': None, 'observed_bytes': None, 'stop_reason': None})
    report = {'schema_version': 1, 'scope': 'qwen_asset_acquisition', 'status': 'in_progress',
              'verified': False, 'condition_sha256': CONDITION_SHA256,
              'model_id': manifest['model_id'], 'revision': manifest['revision'],
              'maximum_seconds': BUDGETS['asset_acquisition_seconds'], 'retries': 0,
              'inherited_transport_settings': [], 'files': records, 'failed_asset': None,
              'stop_reason': None, 'attempted_files': 0, 'verified_files': 0, 'elapsed_seconds': 0}
    write_json(receipt_path, report, exclusive=True)
    current, target, asset_started = None, None, None
    try:
        environment = acquisition_environment()
        report['inherited_transport_settings'] = sorted(set(environment) - {'PATH', 'LANG'})
        directory.mkdir(mode=0o700)
        for record in records:
            current = record
            target = directory / record['name']
            remaining = deadline - time.monotonic()
            need(remaining > 0, 'asset_acquisition_deadline')
            url = ('https://huggingface.co/' + manifest['model_id'] + '/' + record['source_route'] + '/'
                   + manifest['revision'] + '/' + record['name'])
            command = ['/usr/bin/curl', '--disable', '--fail', '--silent', '--location',
                       '--proto', '=https', '--proto-redir', '=https', '--retry', '0',
                       '--connect-timeout', '20', '--max-time', str(max(0.001, remaining)),
                       '--max-filesize', str(record['bytes']), '--output', str(target),
                       '--write-out', '%{http_code}', url]
            asset_started = time.monotonic()
            record['status'] = 'in_progress'
            write_json(receipt_path, report)
            # Only a fixed numeric write-out is read, never stderr, headers or a
            # redirect URL. A temporary descriptor also bounds captured RAM.
            with tempfile.TemporaryFile(dir=directory) as diagnostic:
                try:
                    remaining = deadline - time.monotonic()
                    need(remaining > 0, 'asset_acquisition_deadline')
                    command[command.index('--max-time') + 1] = str(max(0.001, remaining))
                    record['attempted'] = True
                    report['attempted_files'] += 1
                    result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=diagnostic,
                                            stderr=subprocess.DEVNULL, timeout=remaining,
                                            check=False, env=environment)
                    record['curl_exit_code'] = result.returncode
                finally:
                    diagnostic.seek(0)
                    status = diagnostic.read(4)
                    if re.fullmatch(rb'[1-5][0-9]{2}', status):
                        record['http_status'] = int(status)
            need(time.monotonic() <= deadline, 'asset_acquisition_deadline')
            need(result.returncode == 0, 'asset_acquisition_failed')
            info = target.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                 and info.st_size == record['bytes']
                 and file_sha256(target) == record['sha256'], 'asset_bytes_unverified')
            target.chmod(0o444)
            record.update(status='verified', observed_bytes=info.st_size,
                          elapsed_seconds=time.monotonic() - asset_started)
            report['verified_files'] += 1
            write_json(receipt_path, report)
            current, target, asset_started = None, None, None
        directory.chmod(0o555)
        from issue_reranker_assets import verify_assets
        verified = verify_assets(directory, manifest=manifest)
        need(verified['model_bytes_verified'] is True, 'asset_snapshot_unverified')
        need(time.monotonic() <= deadline, 'asset_acquisition_deadline')
        report.update(status='passed', verified=True, asset_verification=verified)
    except (Exception, KeyboardInterrupt) as error:
        reason = ('asset_acquisition_deadline' if isinstance(error, subprocess.TimeoutExpired)
                  else str(error) if isinstance(error, CanaryError) else 'asset_acquisition_failed')
        report.update(status='failed', stop_reason=reason,
                      failed_asset=current['name'] if current else None)
        if current is not None:
            current.update(status='failed', stop_reason=reason,
                           process_timeout=isinstance(error, subprocess.TimeoutExpired))
            if asset_started is not None:
                current['elapsed_seconds'] = time.monotonic() - asset_started
            if target is not None:
                try:
                    info = target.lstat()
                    if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                        current['observed_bytes'] = info.st_size
                except OSError:
                    pass
        raise CanaryError(reason) from None
    finally:
        report['elapsed_seconds'] = time.monotonic() - began
        write_json(receipt_path, report)
    return report


PROPERTIES = (
    'Id', 'Description', 'Transient', 'LoadState', 'ActiveState', 'SubState',
    'MainPID', 'ControlPID', 'ExecMainPID', 'ExecMainCode', 'ExecMainStatus',
    'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic', 'Result',
    'ControlGroup', 'User', 'Type', 'MemoryAccounting', 'MemoryMax', 'MemorySwapMax',
    'CPUAccounting', 'CPUQuotaPerSecUSec', 'TasksMax', 'RuntimeMaxUSec', 'TimeoutStopUSec',
    'KillMode', 'SendSIGKILL', 'Restart', 'OOMPolicy', 'RemainAfterExit',
    'PrivateNetwork', 'PrivateDevices', 'NoNewPrivileges', 'ProtectSystem',
    'ReadWritePaths', 'ReadOnlyPaths', 'WorkingDirectory', 'ExecStart', 'InvocationID',
)


def _unit(value):
    need(type(value) is str and re.fullmatch(r'qwen-reranker-[1-9][0-9]*-1\.service', value),
         'unit_identity')
    return value


def description(work):
    return 'repository-standards authored Qwen canary ' + str(work)


def service_command(unit, work, python, contract_source):
    unit, work = _unit(unit), plain_path(work)
    python, contract_source = plain_path(python), plain_path(contract_source)
    need(os.getuid() > 0, 'worker_uid')
    evidence = work / 'evidence'
    environment = {
        'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'HOME': str(evidence),
        'TMPDIR': str(evidence), 'PYTHONPATH': str(ROOT / 'scripts') + ':' + str(contract_source / 'src'),
        'PYTHONDONTWRITEBYTECODE': '1', 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
        'HF_HUB_DISABLE_IMPLICIT_TOKEN': '1', 'HF_HUB_DISABLE_TELEMETRY': '1',
        'TOKENIZERS_PARALLELISM': 'false', 'OMP_NUM_THREADS': '3', 'MKL_NUM_THREADS': '3',
    }
    properties = {
        'Type': 'exec', 'User': str(os.getuid()), 'WorkingDirectory': str(ROOT),
        'Slice': 'system.slice', 'MemoryAccounting': 'yes', 'MemoryMax': str(6 * GIB),
        'MemorySwapMax': '0', 'CPUAccounting': 'yes', 'CPUQuota': '300%', 'TasksMax': '128',
        'RuntimeMaxSec': '330', 'TimeoutStopSec': '20', 'KillMode': 'control-group',
        'SendSIGKILL': 'yes', 'Restart': 'no', 'OOMPolicy': 'kill', 'RemainAfterExit': 'yes',
        'PrivateNetwork': 'yes', 'PrivateDevices': 'yes', 'NoNewPrivileges': 'yes',
        'ProtectSystem': 'strict', 'ReadWritePaths': str(evidence),
        'ReadOnlyPaths': ' '.join((str(work / 'assets'), str(ROOT), str(contract_source))),
        'StandardOutput': 'append:' + str(evidence / 'worker.log'),
        'StandardError': 'append:' + str(evidence / 'worker.log'),
    }
    return ['sudo', '-n', '/usr/bin/systemd-run', '--system', '--no-ask-password',
            '--unit=' + unit, '--description=' + description(work), '--expand-environment=no',
            *('--property=' + key + '=' + value for key, value in properties.items()),
            '/usr/bin/env', '-i', *(key + '=' + value for key, value in environment.items()),
            str(python), '-B', str(ROOT / 'scripts/issue_reranker_canary.py'),
            'worker', '--work', str(work)]


def _run(argv, timeout=2):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False,
                          env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})


def verify_source_checkout(expected_sha=None):
    result = _run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], 5)
    source = result.stdout.strip()
    need(result.returncode == 0 and re.fullmatch(r'[0-9a-f]{40}', source)
         and (expected_sha is None or source == expected_sha), 'source_checkout_identity')
    status = _run(['git', '-C', str(ROOT), 'status', '--porcelain=v1', '--untracked-files=all'], 5)
    need(status.returncode == 0 and not status.stdout.strip(), 'source_checkout_dirty')
    return source


def _show(unit, timeout=2):
    result = _run(['/usr/bin/systemctl', 'show', _unit(unit), '--no-pager', '--all',
                   *('--property=' + key for key in PROPERTIES)], timeout)
    values = {}
    for line in result.stdout.splitlines():
        key, separator, value = line.partition('=')
        need(separator and key not in values, 'manager_property_shape')
        values[key] = value
    need(result.returncode == 0 or (result.returncode == 1 and values.get('LoadState') == 'not-found'),
         'manager_observation_failed')
    need(values.get('Id') == unit and values.get('ActiveState'), 'manager_identity_missing')
    return values


def _seconds(text):
    if text.isdigit():
        return int(text) / 1_000_000
    factors = {'us': 1e-6, 'ms': 1e-3, 's': 1, 'min': 60, 'h': 3600}
    matches = list(re.finditer(r'(\d+(?:\.\d+)?)(us|ms|min|s|h)', text))
    need(matches and ''.join(m.group(0) for m in matches) == text.replace(' ', ''), 'manager_clock_missing')
    return sum(float(m.group(1)) * factors[m.group(2)] for m in matches)


def owned(values, unit, work):
    return (values.get('Id') == unit and values.get('Transient') == 'yes'
            and values.get('Description') == description(work) and os.getuid() > 0
            and values.get('User') == str(os.getuid()) and values.get('Type') == 'exec'
            and values.get('ReadWritePaths') == str(work / 'evidence')
            and values.get('WorkingDirectory') == str(ROOT)
            and values.get('ControlGroup') in ('', '/system.slice/' + unit)
            and 'path=/usr/bin/env ;' in values.get('ExecStart', '')
            and (str(ROOT / 'scripts/issue_reranker_canary.py') + ' worker --work ' + str(work) + ' ;')
            in values.get('ExecStart', '')
            and re.fullmatch(r'[0-9a-f]{32}', values.get('InvocationID', '')) is not None)


def service_limits(values, work):
    expected = {
        'MemoryAccounting': 'yes', 'MemoryMax': str(6 * GIB), 'MemorySwapMax': '0', 'CPUAccounting': 'yes',
        'TasksMax': '128', 'KillMode': 'control-group', 'SendSIGKILL': 'yes',
        'Restart': 'no', 'OOMPolicy': 'kill', 'RemainAfterExit': 'yes',
        'PrivateNetwork': 'yes', 'PrivateDevices': 'yes', 'NoNewPrivileges': 'yes',
        'ProtectSystem': 'strict',
    }
    need(all(values.get(k) == v for k, v in expected.items())
         and _seconds(values['RuntimeMaxUSec']) == 330
         and _seconds(values['TimeoutStopUSec']) == 20
         and _seconds(values['CPUQuotaPerSecUSec']) == 3, 'manager_limits_unverified')
    readonly = values.get('ReadOnlyPaths', '').split()
    need(str(work / 'assets') in readonly and str(ROOT) in readonly, 'readonly_assets_unverified')


def service_memory(unit, work, parent_netns, properties=None, *, diagnostics=None):
    values = _show(unit) if properties is None else properties
    diagnostics = {} if diagnostics is None else diagnostics
    diagnostics.update(verified=False, properties=values, observed_monotonic_ns=time.monotonic_ns())
    pid = _integer(values.get('MainPID'))
    group = '/system.slice/' + _unit(unit)
    need(pid > 0 and owned(values, unit, work), 'worker_identity_missing')
    need(values.get('ActiveState') == 'active' and values.get('SubState') == 'running'
         and values.get('ControlGroup') == group, 'manager_limits_unverified')
    service_limits(values, work)
    leaf = Path('/sys/fs/cgroup') / group.lstrip('/')
    maximum = _integer((leaf / 'memory.max').read_text())
    swap = _integer((leaf / 'memory.swap.max').read_text())
    current = _integer((leaf / 'memory.current').read_text())
    peak = _integer((leaf / 'memory.peak').read_text())
    oom_group = _integer((leaf / 'memory.oom.group').read_text())
    tasks = _integer((leaf / 'pids.max').read_text())
    events, state = _counters(leaf / 'memory.events'), _counters(leaf / 'cgroup.events')
    process_ids = [_integer(p) for p in (leaf / 'cgroup.procs').read_text().split()]
    diagnostics.update(main_pid=pid, control_group=group, invocation_id=values['InvocationID'],
                       memory_max_bytes=maximum, memory_swap_max_bytes=swap,
                       memory_current_bytes=current, memory_peak_bytes=peak,
                       memory_oom_group=oom_group, pids_max=tasks, memory_events=events, cgroup_events=state,
                       process_ids=process_ids[:129], process_inventory_count=len(process_ids),
                       process_inventory_truncated=len(process_ids) > 129,
                       observed_monotonic_ns=time.monotonic_ns())
    need(pid in process_ids and len(process_ids) <= 128
         and len(process_ids) == len(set(process_ids)), 'cgroup_process_inventory')
    seen, pending = set(), [pid]
    while pending:
        child = pending.pop()
        if child in seen:
            continue
        seen.add(child)
        need(len(seen) <= 128, 'process_tree_limit')
        proc = Path('/proc') / str(child)
        need((proc / 'cgroup').read_text().strip() == '0::' + group, 'process_outside_cgroup')
        thread_paths = list((proc / 'task').iterdir())
        need(len(thread_paths) <= 128, 'thread_limit')
        for thread in thread_paths:
            pending.extend(_integer(p) for p in (thread / 'children').read_text().split())
    need(set(process_ids) <= seen, 'foreign_cgroup_process')
    namespace = os.readlink('/proc/' + str(pid) + '/ns/net')
    need(re.fullmatch(r'net:\[\d+\]', parent_netns)
         and re.fullmatch(r'net:\[\d+\]', namespace) and namespace != parent_netns,
         'network_isolation_unverified')
    need(maximum == 6 * GIB and swap == 0 and oom_group == 1 and tasks == 128
         and state.get('populated') == 1 and 0 <= current <= peak <= maximum
         and all(type(events.get(k)) is int and events[k] == 0 for k in ('oom', 'oom_kill')),
         'kernel_memory_unverified')
    return {'verified': True, 'main_pid': pid, 'control_group': group,
            'invocation_id': values['InvocationID'], 'properties': values,
            'memory_max_bytes': maximum, 'memory_swap_max_bytes': swap,
            'memory_current_bytes': current, 'memory_peak_bytes': peak,
            'memory_events': events, 'cgroup_events': state, 'process_ids': process_ids,
            'contained_process_ids': sorted(seen), 'network_namespace': namespace,
            'parent_netns': parent_netns, 'observed_monotonic_ns': time.monotonic_ns()}


def terminal(values):
    return values.get('MainPID') == '0' and (values.get('ActiveState') in ('failed', 'inactive')
                                           or values.get('SubState') == 'exited')


def empty_group(unit, *, observation=None):
    leaf = Path('/sys/fs/cgroup/system.slice') / _unit(unit)
    observation = {} if observation is None else observation
    observation.update(control_group='/system.slice/' + unit, empty=False,
                       observed_monotonic_ns=time.monotonic_ns())
    try:
        state = _counters(leaf / 'cgroup.events')
        process_ids = [_integer(p) for p in (leaf / 'cgroup.procs').read_text().split()]
        empty = state.get('populated') == 0 and not process_ids
        observation.update(cgroup_missing=False, cgroup_events=state, process_ids=process_ids[:129],
                           process_inventory_count=len(process_ids),
                           process_inventory_truncated=len(process_ids) > 129, empty=empty,
                           observed_monotonic_ns=time.monotonic_ns())
        return empty
    except FileNotFoundError:
        parent_exists, group_exists = leaf.parent.is_dir(), leaf.exists()
        empty = parent_exists and not group_exists
        observation.update(cgroup_missing=not group_exists, parent_exists=parent_exists, empty=empty,
                           observed_monotonic_ns=time.monotonic_ns())
        return empty


def clock_ns(value, now):
    need(type(value) is int and 0 < value <= now, 'worker_clock_invalid')
    return value


def deadline_reason(receipt, now, service_started, anchors):
    if now - service_started >= 330 * 10 ** 9:
        return 'active_worker_deadline'
    runtime = receipt.get('runtime', {})
    worker = runtime.get('worker_started_monotonic_ns')
    if worker is None:
        return None if now - service_started < 10 * 10 ** 9 else 'worker_start_missing'
    worker = clock_ns(worker, now)
    need(worker >= service_started - 100_000_000, 'worker_clock_precedes_service')
    first, completed = runtime.get('scoring_started_monotonic_ns'), runtime.get('scoring_completed_monotonic_ns')
    for field in ('worker_started_monotonic_ns', 'scoring_started_monotonic_ns',
                  'scoring_completed_monotonic_ns'):
        value = runtime.get(field)
        if value is None:
            need(field not in anchors, 'worker_clock_cleared')
        else:
            clock_ns(value, now)
            need(anchors.get(field, value) == value, 'worker_clock_changed')
            anchors[field] = value
    if first is None:
        need(completed is None and runtime.get('active_forward_started_monotonic_ns') is None,
             'scoring_clock_without_start')
        return 'preparation_deadline' if now - worker >= 120 * 10 ** 9 else None
    need(first >= worker, 'scoring_before_worker')
    if first - worker > 120 * 10 ** 9:
        return 'preparation_deadline'
    end = now if completed is None else clock_ns(completed, now)
    need(end >= first, 'scoring_completion_clock')
    if end - first >= 180 * 10 ** 9:
        return 'scoring_deadline'
    active = runtime.get('active_forward_started_monotonic_ns')
    if active is not None:
        need(completed is None and clock_ns(active, now) >= first, 'active_forward_clock')
        if now - active >= 60 * 10 ** 9:
            return 'forward_deadline'
    return None


def terminal_memory(unit, work, receipt, initial, values):
    sample = receipt.get('terminal_memory')
    need(type(sample) is dict and sample.get('verified') is True, 'terminal_memory_missing')
    need(owned(sample.get('properties', {}), unit, work)
         and sample.get('invocation_id') == initial.get('InvocationID') == values.get('InvocationID')
         and str(sample.get('main_pid')) == values.get('ExecMainPID')
         and sample.get('control_group') == '/system.slice/' + unit
         and sample.get('parent_netns') == receipt.get('parent_netns'), 'terminal_memory_identity')
    exited = _integer(values.get('ExecMainExitTimestampMonotonic')) * 1000
    observed = clock_ns(sample.get('observed_monotonic_ns'), exited)
    runtime = receipt['runtime']
    need(observed >= clock_ns(runtime['worker_started_monotonic_ns'], exited)
         and observed >= clock_ns(runtime['scoring_completed_monotonic_ns'], exited),
         'terminal_memory_order')
    leaf = Path('/sys/fs/cgroup/system.slice') / unit
    result = {'source': 'worker_pre_exit_snapshot', 'kernel_cgroup_pruned': False,
              'worker_snapshot': sample, 'manager_exit_monotonic_ns': exited}
    try:
        events = _counters(leaf / 'memory.events')
        peak = _integer((leaf / 'memory.peak').read_text())
        result['source'] = 'live_terminal_cgroup'
    except FileNotFoundError:
        need(empty_group(unit), 'terminal_memory_incomplete')
        events, peak = sample.get('memory_events'), sample.get('memory_peak_bytes')
        result['kernel_cgroup_pruned'] = True
    need(type(events) is dict and all(type(events.get(k)) is int and events[k] == 0
                                    for k in ('oom', 'oom_kill'))
         and type(peak) is int and 0 < peak <= 6 * GIB, 'terminal_memory_limits')
    return {**result, 'verified': True, 'memory_events': events, 'memory_peak_bytes': peak}


def cleanup(unit, work, initial, *, positively_owned, deadline):
    report = {'confirmed': False, 'forced_kill': False, 'errors': []}
    started = time.monotonic()
    deadline = min(deadline, started + 20)
    if not positively_owned:
        absent = (initial is not None and initial.get('LoadState') == 'not-found'
                  and initial.get('ActiveState') == 'inactive' and empty_group(unit))
        return {**report, 'confirmed': absent, 'unit_absent': absent,
                'errors': [] if absent else ['unit_ownership_unconfirmed']}
    try:
        result = _run(['sudo', '-n', '/usr/bin/systemctl', 'stop', '--no-block', unit],
                      min(2, max(0.001, deadline - time.monotonic())))
        if result.returncode:
            report['errors'].append('stop_request_nonzero')
    except (OSError, subprocess.SubprocessError):
        report['errors'].append('stop_request_failed')
    reset = False
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        if remaining < 5 and not report['forced_kill']:
            try:
                _run(['sudo', '-n', '/usr/bin/systemctl', 'kill', '--kill-whom=all', '--signal=SIGKILL', unit],
                     min(1, max(0.001, remaining)))
            except (OSError, subprocess.SubprocessError):
                report['errors'].append('forced_kill_request_failed')
            report['forced_kill'] = True
        try:
            values = _show(unit, min(1, max(0.001, deadline - time.monotonic())))
            report['after_stop'] = values
            if values.get('LoadState') != 'not-found':
                need(owned(values, unit, work)
                     and values.get('InvocationID') == initial.get('InvocationID'), 'cleanup_identity_changed')
            empty = empty_group(unit)
            report['cgroup_empty'] = empty
            no_pids = all(values.get(k, '0') == '0' for k in ('MainPID', 'ControlPID'))
            if values.get('ActiveState') == 'inactive' and values.get('SubState') == 'dead' and no_pids and empty:
                report['confirmed'] = True
                break
            if values.get('ActiveState') == 'failed' and no_pids and empty and not reset:
                _run(['sudo', '-n', '/usr/bin/systemctl', 'reset-failed', unit], min(1, remaining))
                reset = True
        except (OSError, ValueError, subprocess.SubprocessError):
            if len(report['errors']) < 8:
                report['errors'].append('cleanup_observation_failed')
        time.sleep(min(POLL_SECONDS, max(0, deadline - time.monotonic())))
    return {**report, 'elapsed_seconds': time.monotonic() - started}


def verify_worker_binding(receipt, reservation):
    for name in ('condition_sha256', 'request_sha256', 'unit', 'source_sha', 'parent_netns'):
        need(receipt.get(name) == reservation[name], 'worker_receipt_binding')


def _memory_within_limits(sample):
    fields = ('memory_max_bytes', 'memory_swap_max_bytes', 'memory_current_bytes', 'memory_peak_bytes')
    events = sample.get('memory_events')
    return (all(type(sample.get(name)) is int for name in fields)
            and sample['memory_max_bytes'] == 6 * GIB and sample['memory_swap_max_bytes'] == 0
            and 0 <= sample['memory_current_bytes'] <= sample['memory_peak_bytes'] <= 6 * GIB
            and sample['memory_peak_bytes'] > 0 and type(events) is dict
            and all(type(events.get(name)) is int and events[name] == 0 for name in ('oom', 'oom_kill')))


def terminal_transition(unit, work, reservation, initial, started, anchors, report):
    """Observe an already completed, empty worker; never retry a failed active check."""
    failure = report['resource_observation_failure']
    began = clock_ns(failure['failed_monotonic_ns'], time.monotonic_ns())
    deadline = min(began + TERMINAL_TRANSITION_SECONDS * 10 ** 9, started + 330 * 10 ** 9)
    transition = {'status': 'failed', 'eligible': False, 'stop_reason': None,
                  'started_monotonic_ns': began, 'deadline_monotonic_ns': deadline,
                  'limit_seconds': TERMINAL_TRANSITION_SECONDS,
                  'maximum_observations': TERMINAL_TRANSITION_OBSERVATIONS, 'observations': []}
    report['terminal_transition'] = transition
    try:
        prior = report.get('last_resource_observation')
        need(type(prior) is dict and prior.get('verified') is True, 'terminal_transition_requires_running')
        need(failure.get('reason') == 'cgroup_process_inventory' and failure.get('process_ids') == []
             and type(failure.get('process_inventory_count')) is int and failure['process_inventory_count'] == 0
             and failure.get('process_inventory_truncated') is False, 'terminal_transition_inventory')
        need(_memory_within_limits(failure) and failure.get('memory_oom_group') == 1
             and failure.get('pids_max') == 128 and type(failure.get('cgroup_events')) is dict
             and type(failure['cgroup_events'].get('populated')) is int
             and failure['cgroup_events']['populated'] in (0, 1), 'terminal_transition_resources')
        receipt = read_json(work / 'evidence/worker.json')
        verify_worker_binding(receipt, reservation)
        report['worker_phase'] = receipt.get('phase')
        _, _, prepared = load_inputs()
        need(prepared['request_sha256'] == reservation['request_sha256'], 'worker_inputs_changed')
        observed = execution_observation(receipt, reservation, prepared)
        scorer = receipt.get('scorer', {})
        need(type(scorer) is dict and receipt.get('phase') == 'worker_complete' and receipt.get('status') == 'passed'
             and receipt.get('response_validated') is True and scorer.get('status') == 'passed'
             and scorer.get('phase') == 'complete' and scorer.get('model_loaded') is True
             and scorer.get('tokenization_verified') is True
             and all(observed.get(name) == 3 for name in ('attempted_forwards', 'completed_forwards',
                     'valid_scores', 'completed_forwards_lower_bound', 'forward_attempt_ceiling')),
             'terminal_transition_worker_incomplete')
        need(file_sha256(work / 'evidence/response.json') == receipt.get('response_sha256'),
             'response_file_changed')
        sample = receipt.get('terminal_memory')
        need(type(sample) is dict and sample.get('verified') is True, 'terminal_memory_missing')
        pid = sample.get('main_pid')
        need(type(pid) is int and pid > 0 and pid == prior.get('main_pid') == failure.get('main_pid')
             and all(row.get('invocation_id') == initial['InvocationID']
                     and row.get('control_group') == '/system.slice/' + unit for row in (sample, prior, failure))
             and all(type(row.get('properties')) is dict and owned(row['properties'], unit, work)
                     and row['properties'].get('InvocationID') == initial['InvocationID']
                     and row['properties'].get('MainPID') == str(pid)
                     and row['properties'].get('ExecMainStartTimestampMonotonic')
                     == initial['ExecMainStartTimestampMonotonic'] for row in (sample, prior, failure)),
             'terminal_memory_identity')
        namespace = sample.get('network_namespace')
        need(sample.get('parent_netns') == prior.get('parent_netns') == reservation['parent_netns']
             and type(namespace) is str and re.fullmatch(r'net:\[\d+\]', namespace) is not None
             and namespace == prior.get('network_namespace') and namespace != reservation['parent_netns'],
             'terminal_memory_identity')
        need(_memory_within_limits(sample) and _memory_within_limits(prior), 'terminal_memory_limits')
        service_limits(sample['properties'], work)
        service_limits(prior['properties'], work)
        now = time.monotonic_ns()
        sampled = clock_ns(sample.get('observed_monotonic_ns'), now)
        need(sampled >= clock_ns(receipt['runtime']['scoring_completed_monotonic_ns'], now)
             and clock_ns(prior.get('observed_monotonic_ns'), now)
             >= clock_ns(receipt['runtime']['worker_started_monotonic_ns'], now), 'terminal_memory_order')
        receipt_sha = sha256(canonical(receipt))
        transition['worker_receipt_object_sha256'] = receipt_sha
        for _ in range(TERMINAL_TRANSITION_OBSERVATIONS):
            now = time.monotonic_ns()
            reason = deadline_reason(receipt, now, started, anchors)
            need(reason is None, reason or 'worker_deadline')
            need(now < deadline, 'terminal_transition_deadline')
            observation = {'observed_monotonic_ns': now, 'manager_properties': {}, 'group': {}}
            transition['observations'].append(observation)
            values = _show(unit, min(1, (deadline - now) / 10 ** 9))
            observation.update(manager_properties=values, observed_monotonic_ns=time.monotonic_ns())
            report['final_properties'] = values
            need(owned(values, unit, work) and values['InvocationID'] == initial['InvocationID']
                 and values.get('ExecMainStartTimestampMonotonic') == initial['ExecMainStartTimestampMonotonic'],
                 'service_identity_changed')
            need(values.get('ExecMainPID') == str(pid) and values.get('MainPID') in ('0', str(pid)),
                 'terminal_memory_identity')
            service_limits(values, work)
            refreshed = read_json(work / 'evidence/worker.json')
            verify_worker_binding(refreshed, reservation)
            need(sha256(canonical(refreshed)) == receipt_sha, 'worker_receipt_changed')
            need(empty_group(unit, observation=observation['group']), 'terminal_transition_group_not_empty')
            now = time.monotonic_ns()
            reason = deadline_reason(refreshed, now, started, anchors)
            need(reason is None, reason or 'worker_deadline')
            need(now < deadline, 'terminal_transition_deadline')
            transition['eligible'] = True
            if terminal(values):
                clock_ns(_integer(values.get('ExecMainExitTimestampMonotonic')) * 1000, now)
                need(values.get('ControlPID') == '0' and values.get('Result') == 'success'
                     and values.get('ExecMainCode') == '1' and values.get('ExecMainStatus') == '0',
                     'worker_exit_or_receipt_failed')
                transition['status'] = 'terminal_observed'
                return values, refreshed
            time.sleep(min(POLL_SECONDS, (deadline - now) / 10 ** 9))
        raise CanaryError('terminal_transition_observation_limit')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        transition['stop_reason'] = (str(error) if isinstance(error, CanaryError)
                                     else 'terminal_transition_observation_failed')
        raise


def monitor_service(unit, work, reservation):
    report = {'schema_version': 1, 'scope': 'qwen_cpu_supervision', 'status': 'failed',
              'stop_reason': None, 'unit': unit, 'observed_cgroup_peak_bytes': None,
              'sampling_interval_seconds': POLL_SECONDS, **FALSE_CLAIMS}
    initial, started, positively_owned = None, None, False
    observed_running, anchors = False, {}
    began = time.monotonic()
    try:
        initial = _show(unit)
        report['initial_properties'] = initial
        positively_owned = owned(initial, unit, work)
        need(positively_owned, 'unit_ownership_unconfirmed')
        started = _integer(initial['ExecMainStartTimestampMonotonic']) * 1000
        clock_ns(started, time.monotonic_ns())
        while True:
            values = _show(unit)
            report['final_properties'] = values
            if not owned(values, unit, work) or values['InvocationID'] != initial['InvocationID']:
                positively_owned = False
                raise CanaryError('service_identity_changed')
            receipt = read_json(work / 'evidence/worker.json')
            verify_worker_binding(receipt, reservation)
            report['worker_phase'] = receipt.get('phase')
            reason = deadline_reason(receipt, time.monotonic_ns(), started, anchors)
            if reason:
                report['stop_reason'] = reason
                break
            if not terminal(values):
                diagnostics = {}
                try:
                    observation = service_memory(unit, work, reservation['parent_netns'], values,
                                                 diagnostics=diagnostics)
                except (OSError, ValueError) as error:
                    reason = str(error) if isinstance(error, CanaryError) else 'resource_observation_unavailable'
                    diagnostics.update(reason=reason, failed_monotonic_ns=time.monotonic_ns())
                    report['resource_observation_failure'] = diagnostics
                    if reason != 'cgroup_process_inventory':
                        raise
                    values, receipt = terminal_transition(unit, work, reservation, initial, started, anchors, report)
                else:
                    observed_running = True
                    report['last_resource_observation'] = observation
                    report['observed_cgroup_peak_bytes'] = max(report['observed_cgroup_peak_bytes'] or 0,
                                                              observation['memory_peak_bytes'])
                    time.sleep(POLL_SECONDS)
                    continue
            proof = terminal_memory(unit, work, receipt, initial, values)
            report['terminal_memory'] = proof
            report['observed_cgroup_peak_bytes'] = max(report['observed_cgroup_peak_bytes'] or 0,
                                                      proof['memory_peak_bytes'])
            reason = deadline_reason(receipt, time.monotonic_ns(), started, anchors)
            need(reason is None, reason or 'worker_deadline')
            passed = (observed_running and values.get('Result') == 'success'
                      and values.get('ExecMainCode') == '1' and values.get('ExecMainStatus') == '0'
                      and receipt.get('phase') == 'worker_complete' and receipt.get('status') == 'passed'
                      and receipt.get('response_validated') is True)
            report['status'] = 'passed' if passed else 'failed'
            report['stop_reason'] = None if passed else 'worker_exit_or_receipt_failed'
            break
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        report['stop_reason'] = str(error) if isinstance(error, CanaryError) else 'supervision_observation_failed'
        if report['stop_reason'] == 'service_identity_changed':
            positively_owned = False
    finally:
        deadline = started / 10 ** 9 + 350 if started is not None else time.monotonic() + 20
        try:
            report['cleanup'] = cleanup(unit, work, initial, positively_owned=positively_owned, deadline=deadline)
        except (OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt):
            report['cleanup'] = {'confirmed': False, 'errors': ['cleanup_observation_failed']}
        report['cleanup_confirmed'] = report['cleanup']['confirmed']
        if not report['cleanup_confirmed']:
            report['status'], report['stop_reason'] = 'failed', 'cleanup_not_confirmed'
        report['elapsed_seconds'] = time.monotonic() - began
        write_json(work / 'evidence/supervision.json', report)
    return report


def _apply_progress(report, event, candidate_numbers, now):
    need(type(event) is dict and event.get('phase') in ('forward_start', 'forward_complete'), 'progress_phase')
    index = event.get('pair_index')
    need(type(index) is int and 0 <= index < 3 and event.get('number') == candidate_numbers[index],
         'progress_candidate')
    need(all(type(event.get(name)) is int for name in ('attempted', 'completed')), 'progress_counts')
    timestamp = clock_ns(event.get('monotonic_ns'), now)
    runtime, events = report['runtime'], report['progress']
    need(timestamp >= runtime['worker_started_monotonic_ns']
         and (not events or timestamp >= events[-1]['monotonic_ns']), 'progress_clock')
    expected_index = len(events) // 2
    expected_phase = 'forward_start' if len(events) % 2 == 0 else 'forward_complete'
    need(index == expected_index and event['phase'] == expected_phase, 'progress_order')
    if expected_phase == 'forward_start':
        need(event.get('attempted') == index and event.get('completed') == index
             and event.get('next_attempt') == index + 1, 'progress_counts')
        if runtime['scoring_started_monotonic_ns'] is None:
            runtime['scoring_started_monotonic_ns'] = timestamp
        runtime['active_forward_started_monotonic_ns'] = timestamp
        report['phase'] = 'forward_in_progress'
        report['forward_attempt_ceiling'] = index + 1
    else:
        need(event.get('attempted') == index + 1 and event.get('completed') == index + 1,
             'progress_counts')
        need(timestamp - runtime['active_forward_started_monotonic_ns'] < 60 * 10 ** 9,
             'forward_deadline')
        runtime['active_forward_started_monotonic_ns'] = None
        if index == 2:
            runtime['scoring_completed_monotonic_ns'] = timestamp
        report['phase'] = 'forward_returned'
    events.append(dict(event))
    reason = deadline_reason(report, now, runtime['worker_started_monotonic_ns'], {})
    need(reason is None, reason or 'progress_deadline')


def progress_update(report, event, candidate_numbers):
    """Persist the pre-call boundary without inventing an actually completed call."""
    pending = {**report, 'runtime': dict(report['runtime']), 'progress': list(report['progress'])}
    _apply_progress(pending, event, candidate_numbers, time.monotonic_ns())
    # A rejected callback leaves the last accepted event and clocks untouched.
    report.update(pending)


def execution_observation(receipt, reservation, prepared):
    """Keep exact scorer counts distinct from bounds left by a killed worker."""
    verify_worker_binding(receipt, reservation)
    events = receipt.get('progress', [])
    need(type(events) is list and len(events) <= 6, 'progress_collection')
    runtime = receipt.get('runtime', {})
    need(type(runtime) is dict, 'worker_runtime')
    replayed = {'runtime': {
        'worker_started_monotonic_ns': runtime.get('worker_started_monotonic_ns'),
        'scoring_started_monotonic_ns': None, 'scoring_completed_monotonic_ns': None,
        'active_forward_started_monotonic_ns': None}, 'progress': [], 'forward_attempt_ceiling': 0}
    now = time.monotonic_ns()
    numbers = [pair['number'] for pair in prepared['request']['pairs']]
    for event in events:
        need(type(event) is dict, 'progress_phase')
        timestamp = clock_ns(event.get('monotonic_ns'), now)
        clock_ns(runtime.get('worker_started_monotonic_ns'), timestamp)
        # Recheck each historical callback at its own recorded boundary. A later
        # watchdog timeout cannot erase a forward that had already returned.
        _apply_progress(replayed, event, numbers, timestamp)
    if events:
        need(all(runtime.get(name) == value for name, value in replayed['runtime'].items()),
             'progress_runtime_binding')
    ceiling = replayed['forward_attempt_ceiling']
    need(receipt.get('forward_attempt_ceiling', 0) == ceiling, 'progress_attempt_ceiling')
    completed = sum(event['phase'] == 'forward_complete' for event in replayed['progress'])
    result = {'attempted_forwards': None, 'completed_forwards': None, 'valid_scores': None,
              'completed_forwards_lower_bound': completed, 'forward_attempt_ceiling': ceiling,
              'actual_native_observed': completed > 0,
              'execution_observation_source': 'validated_progress' if events else 'none'}
    scorer = receipt.get('scorer')
    if scorer is not None:
        need(type(scorer) is dict and all(type(scorer.get(name)) is int
                                        for name in ('attempted', 'completed', 'valid_scores')),
             'scorer_counts')
        attempted, returned, valid = (scorer[name] for name in ('attempted', 'completed', 'valid_scores'))
        need(0 <= valid <= returned <= attempted <= ceiling and returned >= completed, 'scorer_counts')
        need(attempted == 0 or scorer.get('request_sha256') == prepared['request_sha256'],
             'scorer_request_binding')
        result.update(attempted_forwards=attempted, completed_forwards=returned, valid_scores=valid,
                      actual_native_observed=returned > 0, execution_observation_source='scorer_receipt')
    return result


def worker(work):
    work = plain_path(Path(work).absolute())
    started = time.monotonic_ns()
    evidence = work / 'evidence'
    reservation = read_json(evidence / 'reservation.json')
    report = read_json(evidence / 'worker.json')
    verify_worker_binding(report, reservation)
    report.update(status='failed', phase='preparing', progress=[], forward_attempt_ceiling=0,
                  response_validated=False, runtime={
                      'worker_started_monotonic_ns': started,
                      'scoring_started_monotonic_ns': None, 'scoring_completed_monotonic_ns': None,
                      'active_forward_started_monotonic_ns': None})
    write_json(evidence / 'worker.json', report)
    try:
        contract = verify_contract_source(reservation['contract_source'])
        need(contract == reservation['contract'], 'worker_contract_changed')
        condition, inputs, prepared = load_inputs()
        need(file_sha256(CONDITION_PATH) == reservation['condition_sha256']
             and prepared['request_sha256'] == reservation['request_sha256'], 'worker_inputs_changed')
        verify_source_checkout(reservation['source_sha'])
        installed = verify_install(inputs['runtime_lock'], read_json(evidence / 'install-report.json'),
                                   condition['runtime_condition'])
        report['installed_runtime'] = installed
        report['initial_memory'] = service_memory(reservation['unit'], work, reservation['parent_netns'])
        need(report['initial_memory']['main_pid'] == os.getpid(), 'worker_main_pid')
        write_json(evidence / 'worker.json', report)
        from issue_reranker_native import NativeRerankerError, score_prepared

        def progress(event):
            progress_update(report, event, [pair['number'] for pair in prepared['request']['pairs']])
            write_json(evidence / 'worker.json', report)

        try:
            scored = score_prepared(prepared, work / 'assets',
                                    runtime_condition=condition['runtime_condition'], progress=progress)
        except NativeRerankerError as error:
            report['scorer'] = error.receipt
            raise CanaryError('native_scorer_failed') from None
        report['scorer'] = scored['receipt']
        scorer = scored['receipt']
        need(scorer.get('status') == 'passed' and scorer.get('phase') == 'complete'
             and scorer.get('attempted') == scorer.get('completed') == scorer.get('valid_scores') == 3
             and scorer.get('model_loaded') is True and scorer.get('tokenization_verified') is True
             and scorer.get('request_sha256') == prepared['request_sha256']
             and len(report['progress']) == 6, 'scorer_completion_unverified')
        response = scored['response']
        from issue_triage_rerank import evaluate_native
        fixture = inputs['fixture']
        write_json(evidence / 'response.json', response, exclusive=True)
        saved_response = (evidence / 'response.json').read_bytes()
        replay = evaluate_native(fixture['snapshot'], fixture['snapshot'], fixture['saved_decision_utf8'].encode(),
                                 saved_response, identity=fixture['identity'])
        need(replay['disposition'] == 'diagnostic' and replay['decision'] == prepared['decision'],
             'consumer_response_replay_failed')
        write_json(evidence / 'consumer-replay.json', replay, exclusive=True)
        report.update(response_validated=True, response_sha256=file_sha256(evidence / 'response.json'))
        reason = deadline_reason(report, time.monotonic_ns(), started, {})
        need(reason is None, reason or 'worker_deadline')
        report['terminal_memory'] = service_memory(reservation['unit'], work, reservation['parent_netns'])
        report.update(status='passed', phase='worker_complete', reason=None)
    except (Exception, KeyboardInterrupt) as error:
        report.update(status='failed', phase='worker_failed',
                      reason=str(error) if isinstance(error, CanaryError) else 'worker_execution_failed')
    finally:
        write_json(evidence / 'worker.json', report)
    return 0 if report['status'] == 'passed' else 2


ARTIFACT_FILES = (
    'reservation.json', 'condition.json', 'fixture.json', 'runtime-lock.json', 'asset-manifest.json',
    'install-report.json', 'context.json', 'assets.json', 'worker.json', 'supervision.json',
    'response.json', 'consumer-replay.json', 'summary.json', 'worker.log',
)


def artifact_manifest(evidence):
    records = []
    for name in ARTIFACT_FILES:
        path = evidence / name
        if not path.exists():
            continue
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
             and info.st_size <= MAX_JSON_BYTES, 'artifact_file_bound')
        records.append({'name': name, 'bytes': info.st_size, 'sha256': file_sha256(path)})
    write_json(evidence / 'manifest.json', {'schema_version': 1, 'files': records,
                                           'excluded': ['model_assets', 'runtime_dependencies']}, exclusive=True)


def run_canary(work, install_report, contract_source):
    contract = verify_contract_source(contract_source)
    condition, inputs, prepared = load_inputs()
    need(condition['execution_enabled'] is True, 'execution_disabled')
    source = verify_source_checkout()
    event = read_json(os.environ['GITHUB_EVENT_PATH'])
    context = github_context(event, os.environ, source)
    installed_report = read_json(install_report)
    installed = verify_install(inputs['runtime_lock'], installed_report, condition['runtime_condition'])
    work = plain_path(Path(work).absolute())
    need(not work.exists() and not work.is_relative_to(ROOT), 'exclusive_external_work_directory')
    capacity = hardware_preflight(work.parent)
    work.mkdir(mode=0o700)
    evidence = work / 'evidence'
    evidence.mkdir(mode=0o700)
    unit = _unit('qwen-reranker-' + context['run_id'] + '-1.service')
    reservation = {'schema_version': 1, 'condition_sha256': CONDITION_SHA256,
                   'request_sha256': prepared['request_sha256'], 'unit': unit,
                   'source_sha': source, 'parent_netns': capacity['parent_netns'],
                   'contract_source': str(plain_path(Path(contract_source).absolute())),
                   'contract': contract, 'runner_context': context, 'capacity': capacity,
                   'installed_runtime': installed, **FALSE_CLAIMS}
    write_json(evidence / 'reservation.json', reservation, exclusive=True)
    copy_bound_file(CONDITION_PATH, evidence / 'condition.json', CONDITION_SHA256)
    for key, name in (('fixture', 'fixture.json'), ('runtime_lock', 'runtime-lock.json'),
                      ('asset_manifest', 'asset-manifest.json')):
        binding = condition[key]
        copy_bound_file(ROOT / binding['path'], evidence / name, binding['sha256'])
    copy_bound_file(install_report, evidence / 'install-report.json')
    write_json(evidence / 'context.json', context, exclusive=True)
    initial_worker = {k: reservation[k] for k in ('condition_sha256', 'request_sha256', 'unit', 'source_sha', 'parent_netns')}
    write_json(evidence / 'worker.json', {**initial_worker, 'status': 'not_started', 'phase': 'reserved',
                                         'runtime': {}, 'progress': [], **FALSE_CLAIMS}, exclusive=True)
    summary = {'schema_version': 1, 'scope': PURPOSE, 'status': 'failed', 'stop_reason': None,
               'condition_sha256': CONDITION_SHA256, 'fixture_sha256': condition['fixture']['sha256'],
               'request_sha256': prepared['request_sha256'], 'planned_forwards': 3,
               'actual_native_observed': False, 'supervision_passed': False, **FALSE_CLAIMS}
    attempted_service, launch_passed = False, False
    try:
        acquire_assets(inputs['asset_manifest'], work / 'assets', receipt_path=evidence / 'assets.json')
        prior = _show(unit)
        need(prior.get('LoadState') == 'not-found' and prior.get('ActiveState') == 'inactive'
             and empty_group(unit), 'service_already_exists')
        command = service_command(unit, work, Path(sys.executable).absolute(), Path(contract['source']))
        attempted_service = True
        launched = _run(command, 20)
        launch_passed = launched.returncode == 0
        if not launch_passed:
            summary['stop_reason'] = 'service_launch_failed'
    except (Exception, KeyboardInterrupt) as error:
        summary['stop_reason'] = str(error) if isinstance(error, CanaryError) else 'controller_preparation_failed'
    finally:
        if attempted_service:
            try:
                supervision = monitor_service(unit, work, reservation)
                summary['supervision_passed'] = supervision['status'] == 'passed'
                summary['cleanup_confirmed'] = supervision['cleanup_confirmed']
                summary['verified_kernel_peak_bytes'] = supervision['observed_cgroup_peak_bytes']
                worker_receipt = read_json(evidence / 'worker.json')
                summary.update(execution_observation(worker_receipt, reservation, prepared))
                if launch_passed and supervision['status'] == 'passed':
                    response = read_json(evidence / 'response.json')
                    need(file_sha256(evidence / 'response.json') == worker_receipt['response_sha256'],
                         'response_file_changed')
                    need(response['request_sha256'] == prepared['request_sha256'], 'response_identity_changed')
                    summary.update(status='passed', stop_reason=None)
                elif summary['stop_reason'] is None:
                    summary['stop_reason'] = supervision['stop_reason']
            except (Exception, KeyboardInterrupt) as error:
                summary.update(status='failed', stop_reason=(str(error) if isinstance(error, CanaryError)
                                                            else 'final_evidence_failed'))
        write_json(evidence / 'summary.json', summary, exclusive=True)
        artifact_manifest(evidence)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'requirements', 'run', 'worker'):
        child = commands.add_parser(name)
        if name != 'worker':
            child.add_argument('--contract-source', type=Path, required=True)
        if name in ('run', 'worker'):
            child.add_argument('--work', type=Path, required=True)
        if name == 'run':
            child.add_argument('--install-report', type=Path, required=True)
        if name == 'requirements':
            child.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'worker':
            return worker(args.work)
        if args.command == 'run':
            result = run_canary(args.work, args.install_report, args.contract_source)
            print(json.dumps(result, sort_keys=True, allow_nan=False))
            return 0 if result['status'] == 'passed' else 2
        contract = verify_contract_source(args.contract_source)
        condition, inputs, prepared = load_inputs()
        if args.command == 'requirements':
            with args.output.open('x', encoding='utf-8') as output:
                output.write(requirements(inputs['runtime_lock']))
        print(json.dumps({'schema_version': 1, 'scope': PURPOSE, 'mode': args.command,
                          'execution_enabled': condition['execution_enabled'], 'contract': contract,
                          'planned_forwards': 3, 'request_sha256': prepared['request_sha256'],
                          'condition_sha256': CONDITION_SHA256, 'budgets': BUDGETS,
                          'model_executed': False, **FALSE_CLAIMS}, sort_keys=True))
        return 0
    except (Exception, KeyboardInterrupt) as error:
        reason = str(error) if isinstance(error, CanaryError) else 'canary_preflight_failed'
        print(json.dumps({'status': 'failed', 'reason': reason, **FALSE_CLAIMS}, sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
