"""Collect a fixed authored conflict cohort on an explicitly pinned local condition.

This development collector accepts no repository input or provider endpoint.
The existing setup action owns acquisition/startup; its smoke is separate from
the twelve planned task requests. Exact outputs and failures remain evidence,
never task admission or permission to publish a repair. The original cohort is
the default. The proposed evaluation cohort requires explicit owner/manual/main
selection; a measurement does not admit its labels, split, runtime or model.
The separately frozen plain-decoder candidate uses the existing registry and
the same owner/manual/main boundary; the accurate-MTP default is unchanged.
"""
import argparse
import base64
from copy import deepcopy
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bounded_process import ProcessError, ProcessTimeout, run_bounded
import conflict_coding_development as development


ROOT = Path(__file__).resolve().parents[1]
MODEL_ALIAS = 'qwen3.5-9b-mtp'
BUNDLE_SHA256 = '08e0fbf81bdaaf4249e8a3b82c5676c03c7c4e677b1a090c67599cf7ee7f25c7'
EVALUATION_BUNDLE_SHA256 = '4d6ef01e8830c3e32473e24aa4fea10f5b4b10003a8822c0e64001afe18642be'
COHORTS = ('development-v1', 'evaluation-v1')
OUTPUT_CONTRACTS = ('legacy-v1', 'envelope-json-schema-v1', 'envelope-json-schema-v2')
RUNTIME_CONDITIONS = ('accurate-mtp-v1', 'qwen-coder-15b-plain-v1')
MODEL_PROFILE = 'profiles/merge-conflict-models.json'
PLAIN_CANDIDATE_SHA256 = '3279c1d4be1ca1f39b579f7ea833b254faa17a9677d9d7730fb95b07f1fc2a7c'
MAX_WIRE_BYTES = 64 * 1024
REQUEST_SECONDS = 60
RUN_SECONDS = 600
AUTHORITY = ('task_qualified', 'runtime_qualified', 'independent_labels_verified',
             'admission_authorized', 'live_execution_authorized', 'write_authorized', 'merge_authorized')
SAMPLING = dict(temperature=0, seed=0, top_k=1, top_p=1, min_p=0, max_tokens=256,
                stream=False, cache_prompt=False, chat_template_kwargs={'enable_thinking': False})
SOURCE_PATHS = ('scripts/conflict_coding_native.py', 'scripts/conflict_coding_development.py',
                'scripts/decision_conflict_cohort.py', 'scripts/merge_conflict_repair.py',
                'scripts/bounded_process.py', 'managed-files/manifest.json',
                '.github/actions/setup-local-llm/action.yml', '.github/workflows/conflict-coding-development.yml')
EVALUATION_SOURCE_PATHS = SOURCE_PATHS + (
    'scripts/conflict_coding_evaluation.py', 'tests/fixtures/conflict-coding-evaluation-v1.json',
    'scripts/merge_conflict_candidate.py', 'scripts/merge_conflict_batch.py',
    'scripts/merge_conflict_verify.py', 'scripts/integration_baseline.py',
)


class DevelopmentRunError(ValueError):
    """Fixed diagnostic, not provider output or source content."""


def _require(condition, reason):
    if not condition:
        raise DevelopmentRunError(reason)


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _output_contract(name):
    """Version a transport constraint, never normalize or regrade model output."""
    _require(type(name) is str and name in OUTPUT_CONTRACTS, 'unsupported_output_contract')
    if name == 'legacy-v1':
        return None
    response_format = {'type': 'json_schema', 'schema': {
        'type': 'object', 'properties': {'replacement': {'type': ['string', 'null']}},
        'required': ['replacement'], 'additionalProperties': False}}
    if name == 'envelope-json-schema-v2':
        # b11960 selects json_schema.schema for this response-format type.
        response_format = {'type': 'json_schema', 'json_schema': {'schema': response_format['schema']}}
    return dict(id=name, response_format=response_format, sha256=_sha(_wire(response_format)))


def _file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _runtime_condition(name):
    """Reference one existing candidate; this is a frozen experiment, not admission."""
    _require(type(name) is str and name in RUNTIME_CONDITIONS, 'unsupported_runtime_condition')
    if name == 'accurate-mtp-v1':
        return None
    raw = (ROOT / MODEL_PROFILE).read_bytes()
    profile = json.loads(raw)
    candidates = [r for r in profile['candidates'] if r['id'] == 'qwen_coder_15b']
    _require(len(candidates) == 1 and _sha(_wire(candidates[0])) == PLAIN_CANDIDATE_SHA256,
             'frozen_runtime_candidate_changed')
    candidate = candidates[0]
    artifact = candidate['artifact']
    model = dict(model_repo=artifact['model_id'], model_file=artifact['filename'],
                 model_revision=artifact['revision'], model_sha256=artifact['sha256'],
                 model_alias='qwen2.5-coder-1.5b-plain')
    return dict(id=name, candidate_id=candidate['id'], candidate_sha256=PLAIN_CANDIDATE_SHA256,
                profile_sha256=_sha(raw), source_model_id=candidate['model_id'],
                source_model_revision=candidate['revision'], model=model, model_bytes=artifact['bytes'],
                decoder='none', context_tokens=candidate['context_tokens'],
                output_tokens=candidate['output_tokens'], memory_budget_bytes=4 * 1024 ** 3)


def _model_spec(runtime_condition):
    condition = _runtime_condition(runtime_condition)
    spec = json.loads((ROOT / 'managed-files/manifest.json').read_bytes())['local_agentic_maintenance']
    if condition is not None:
        _require(spec['llama_cpp_release'] == 'b11960', 'frozen_runtime_condition_changed')
    return spec, spec['tiers']['accurate'] if condition is None else condition['model'], condition


def setup_inputs(*, runtime_condition='accurate-mtp-v1'):
    """Emit only pinned setup fields after the workflow's pre-model context check."""
    spec, model, _ = _model_spec(runtime_condition)
    result = {key: model[key] for key in ('model_repo', 'model_file', 'model_alias',
                                        'model_revision', 'model_sha256')} | {
        'llama_cpp_release': spec['llama_cpp_release'], 'runtime_condition': runtime_condition}
    _require(all(type(value) is str and 0 < len(value) <= 256 and '\n' not in value and '\r' not in value
                 for value in result.values()), 'setup_input_shape')
    return result


def _sampling(condition):
    return SAMPLING if condition is None else dict(SAMPLING, max_tokens=condition['output_tokens'])


def _source_paths(cohort, condition):
    paths = SOURCE_PATHS if cohort == 'development-v1' else EVALUATION_SOURCE_PATHS
    return paths if condition is None else paths + (MODEL_PROFILE,)


def _evaluator(cohort):
    if cohort == 'development-v1':
        return development
    if cohort == 'evaluation-v1':
        import conflict_coding_evaluation
        return conflict_coding_evaluation
    raise DevelopmentRunError('unsupported_cohort')


def plan(cohort='development-v1'):
    bundle = _evaluator(cohort).export_requests()
    expected = BUNDLE_SHA256 if cohort == 'development-v1' else EVALUATION_BUNDLE_SHA256
    _require(bundle['bundle_sha256'] == expected and len(bundle['requests']) == 6,
             'frozen_development_bundle_changed' if cohort == 'development-v1' else 'frozen_evaluation_bundle_changed')
    return bundle


def configuration(cohort, *, output_contract='legacy-v1', runtime_condition='accurate-mtp-v1'):
    """Freeze an explicit evaluation recipe, without scientific acceptance."""
    _require(cohort == 'evaluation-v1', 'unsupported_cohort')
    bundle = plan(cohort)
    spec, model, condition = _model_spec(runtime_condition)
    result = dict(schema_version=1, cohort_id=cohort, cohort_sha256=bundle['cohort_sha256'],
                bundle_sha256=bundle['bundle_sha256'], preparation_status=bundle['preparation_status'],
                model=model, llama_cpp_release=spec['llama_cpp_release'],
                sampling=_sampling(condition), request_seconds=REQUEST_SECONDS, run_seconds=RUN_SECONDS, repeats=2,
                hardware_backend_scope='per_run_observed_only',
                source_sha256={path: _file_sha(ROOT / path) for path in _source_paths(cohort, condition)},
                **dict.fromkeys(AUTHORITY, False))
    contract = _output_contract(output_contract)
    if contract is not None:
        result['output_contract'] = contract
    if condition is not None:
        result['runtime_condition'] = condition
    return result


def check_collection_context(cohort, *, output_contract='legacy-v1', runtime_condition='accurate-mtp-v1'):
    """Refuse the new cohort outside its fixed hosted context; this is not authentication."""
    _require(cohort in COHORTS, 'unsupported_cohort')
    contract = _output_contract(output_contract)
    condition = _runtime_condition(runtime_condition)
    if cohort == 'development-v1' and contract is None and condition is None:
        return
    reason = ('runtime_condition_context_refused' if condition is not None else
              'evaluation_context_refused' if contract is None else 'output_contract_context_refused')
    expected = dict(GITHUB_REPOSITORY='edithatogo/repository-standards', GITHUB_REPOSITORY_ID='1318044577',
                    GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REF='refs/heads/main',
                    GITHUB_RUN_ATTEMPT='1', GITHUB_ACTOR='edithatogo', GITHUB_TRIGGERING_ACTOR='edithatogo',
                    GITHUB_JOB='native-development', EXECUTE_DEVELOPMENT='true',
                    GITHUB_WORKFLOW_REF=('edithatogo/repository-standards/.github/workflows/'
                                         'conflict-coding-development.yml@refs/heads/main'))
    if contract is not None:
        expected['OUTPUT_CONTRACT'] = output_contract
    if condition is not None:
        expected.update(RUNTIME_CONDITION=runtime_condition, EXECUTE_EXECUTOR='false')
    _require(all(os.environ.get(key) == value for key, value in expected.items()), reason)
    revision = os.environ.get('GITHUB_SHA', '')
    _require(len(revision) == 40 and set(revision) <= set('0123456789abcdef'), reason)
    environment = dict(PATH='/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_TERMINAL_PROMPT='0')
    command = ['git', '-C', str(ROOT)]
    try:
        observed = run_bounded(command + ['rev-parse', 'HEAD'], env=environment, limit=128, timeout=10)
        _require(observed == (revision + '\n').encode('ascii'), reason)
        paths = EVALUATION_SOURCE_PATHS + ((MODEL_PROFILE,) if condition is not None else ())
        run_bounded(command + ['diff', '--quiet', 'HEAD', '--', *paths],
                    env=environment, limit=128, timeout=10)
    except ProcessError:
        raise DevelopmentRunError(reason) from None


def payload(request, *, output_contract='legacy-v1', runtime_condition='accurate-mtp-v1'):
    condition = _runtime_condition(runtime_condition)
    alias = MODEL_ALIAS if condition is None else condition['model']['model_alias']
    body = dict(model=alias, messages=[{'role': 'user', 'content': request['request']}], **_sampling(condition))
    contract = _output_contract(output_contract)
    if contract is not None:
        body['response_format'] = contract['response_format']
    raw = _wire(body)
    _require(len(raw) <= 16 * 1024, 'request_budget')
    return raw


def _post_worker(encoded):
    body = base64.b64decode(encoded, validate=True)
    _require(len(body) <= 16 * 1024, 'request_budget')
    connection = http.client.HTTPConnection('127.0.0.1', 8080, timeout=REQUEST_SECONDS)
    try:
        connection.request('POST', '/v1/chat/completions', body=body,
                           headers={'Content-Type': 'application/json', 'Connection': 'close'})
        response = connection.getresponse()
        raw = response.read(MAX_WIRE_BYTES + 1)
        return (str(response.status) + ' ' + str(int(len(raw) > MAX_WIRE_BYTES)) + '\n').encode() + raw[:MAX_WIRE_BYTES]
    finally:
        connection.close()


def post_local(body, seconds):
    # Reuse the existing monotonic child deadline and output cap. No proxy,
    # credential, redirect, retry or caller-selected network destination.
    command = ('import sys;sys.path.insert(0,sys.argv[1]);'
               'from conflict_coding_native import _post_worker;'
               'sys.stdout.buffer.write(_post_worker(sys.argv[2]))')
    raw = run_bounded([sys.executable, '-I', '-S', '-B', '-c', command,
                       str(ROOT / 'scripts'), base64.b64encode(body).decode('ascii')],
                      env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'},
                      limit=MAX_WIRE_BYTES + 32, timeout=seconds)
    header, body = raw.split(b'\n', 1)
    status, truncated = (int(value) for value in header.split())
    _require(100 <= status <= 599 and truncated in (0, 1), 'invalid_transport_receipt')
    return status, body, bool(truncated)


def _response(status, raw, truncated, *, runtime_condition='accurate-mtp-v1'):
    condition = _runtime_condition(runtime_condition)
    alias = MODEL_ALIAS if condition is None else condition['model']['model_alias']
    row = dict(status='unavailable', response=None, reason='invalid_response', finish_reason=None,
               usage=None, wire_response_b64=base64.b64encode(raw).decode('ascii'),
               retained_response_sha256=_sha(raw), wire_response_truncated=truncated)
    if status != 200:
        return dict(row, status='refused' if 400 <= status < 500 and status != 429 else 'unavailable',
                    reason='http_status', http_status=status)
    if truncated:
        return dict(row, reason='response_budget', http_status=status)
    try:
        value = json.loads(raw)
        choices = value['choices']
        _require(value['model'] == alias and type(choices) is list and len(choices) == 1,
                 'response_identity')
        content = choices[0]['message']['content']
        _require(type(content) is str and len(content.encode('utf-8')) <= development.MAX_RESPONSE_BYTES,
                 'response_shape')
        finish = choices[0]['finish_reason']
        _require(finish in ('stop', 'length'), 'response_finish')
        usage = value.get('usage')
        if not (type(usage) is dict and all(type(usage.get(k)) is int and usage[k] >= 0
                                          for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'))):
            usage = None
        elif usage is not None:
            usage = {k: usage[k] for k in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
        return dict(row, status='response', response=content, reason=None, finish_reason=finish,
                    usage=usage, http_status=status, response_sha256=_sha(content.encode('utf-8')))
    except (ValueError, KeyError, TypeError, UnicodeError, RecursionError):
        return dict(row, http_status=status)


def collect(bundle, post, *, checkpoint=None, cohort='development-v1', output_contract='legacy-v1',
            runtime_condition='accurate-mtp-v1'):
    _require(bundle == plan(cohort), 'frozen_development_bundle_changed')
    contract = _output_contract(output_contract)
    condition = _runtime_condition(runtime_condition)
    result = dict(schema_version=1, bundle_sha256=bundle['bundle_sha256'], rows=[], stop_reason=None)
    if contract is not None:
        result['output_contract'] = contract
    if condition is not None:
        result['runtime_condition'] = condition
    if cohort == 'evaluation-v1':
        result['cohort_id'] = cohort
    deadline = time.monotonic() + RUN_SECONDS
    cases = sorted(bundle['requests'])
    for repeat, order in enumerate((cases, list(reversed(cases)))):
        for case in order:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result['stop_reason'] = 'run_budget'
                return result
            request = bundle['requests'][case]
            body = payload(request, output_contract=output_contract, runtime_condition=runtime_condition)
            start = time.monotonic()
            try:
                status, raw, truncated = post(body, min(REQUEST_SECONDS, remaining))
                _require(type(raw) is bytes and len(raw) <= MAX_WIRE_BYTES
                         and type(truncated) is bool, 'invalid_transport_receipt')
                row = _response(status, raw, truncated, runtime_condition=runtime_condition)
            except (ProcessError, OSError, ValueError) as error:
                row = dict(status='unavailable', response=None, finish_reason=None, usage=None,
                           reason='request_timeout' if isinstance(error, ProcessTimeout) else 'transport_unavailable',
                           wire_response_b64=None, retained_response_sha256=None, wire_response_truncated=False)
            row.update(case=case, repeat=repeat, request_sha256=request['request_sha256'],
                       payload_sha256=_sha(body), elapsed_seconds=round(time.monotonic() - start, 6))
            result['rows'].append(row)
            if checkpoint is not None:
                checkpoint(deepcopy(result))
            if row['status'] != 'response':
                result['stop_reason'] = row['reason']
                return result  # Never issue another request after uncertain completion.
    return result


def summarize(bundle, collection, *, setup_outcome, cleanup_verified, cohort='development-v1',
              output_contract='legacy-v1', runtime_condition='accurate-mtp-v1'):
    _require(bundle == plan(cohort), 'frozen_development_bundle_changed')
    contract = _output_contract(output_contract)
    condition = _runtime_condition(runtime_condition)
    rows = [] if collection is None else collection['rows']
    _require(type(rows) is list and len(rows) <= 12
             and (collection is None or collection['bundle_sha256'] == bundle['bundle_sha256']),
             'collection_binding')
    _require(cohort == 'development-v1' or collection is None or collection.get('cohort_id') == cohort,
             'collection_binding')
    _require(collection is None or collection.get('output_contract') == contract, 'collection_binding')
    _require(collection is None or collection.get('runtime_condition') == condition, 'collection_binding')
    records, observations = [{}, {}], {}
    for row in rows:
        repeat, case = row['repeat'], row['case']
        _require(type(repeat) is int and repeat in (0, 1) and case in bundle['requests']
                 and case not in records[repeat]
                 and row['request_sha256'] == bundle['requests'][case]['request_sha256']
                 and row['payload_sha256'] == _sha(payload(bundle['requests'][case],
                                                          output_contract=output_contract,
                                                          runtime_condition=runtime_condition)), 'collection_binding')
        try:
            encoded = row['wire_response_b64']
            if encoded is None:
                _require(row['reason'] in ('request_timeout', 'transport_unavailable'), 'collection_response_binding')
                expected = dict(status='unavailable', response=None, finish_reason=None, usage=None,
                                reason=row['reason'], wire_response_b64=None,
                                retained_response_sha256=None, wire_response_truncated=False)
            else:
                raw = base64.b64decode(encoded, validate=True)
                _require(len(raw) <= MAX_WIRE_BYTES and type(row['http_status']) is int
                         and 100 <= row['http_status'] <= 599
                         and type(row['wire_response_truncated']) is bool, 'collection_response_binding')
                expected = _response(row['http_status'], raw, row['wire_response_truncated'],
                                     runtime_condition=runtime_condition)
            actual = {k: v for k, v in row.items()
                      if k not in ('case', 'repeat', 'request_sha256', 'payload_sha256', 'elapsed_seconds')}
            _require(actual == expected, 'collection_response_binding')
        except (ValueError, KeyError, TypeError):
            raise DevelopmentRunError('collection_response_binding') from None
        records[repeat][case] = {k: row[k] for k in ('request_sha256', 'status', 'response')}
        observations[repeat, case] = row
    evaluator = _evaluator(cohort)
    evaluations = [evaluator.evaluate_saved(r, expected_bundle_sha256=bundle['bundle_sha256']) for r in records]
    paired = [(observations.get((0, case)), observations.get((1, case))) for case in bundle['requests']]
    complete_pairs = [(a, b) for a, b in paired if a and b and a['status'] == b['status'] == 'response']
    responses = sum(r['status'] == 'response' for r in rows)
    complete = (len(rows) == responses == 12 and all(r['finish_reason'] == 'stop' for r in rows)
                and all(e['collection_complete'] for e in evaluations)
                and setup_outcome == 'success' and cleanup_verified is True)
    report = dict(schema_version=1, scope=evaluator.SCOPE,
                qualification_status='development_only' if cohort == 'development-v1' else 'evaluation_candidate_only',
                fixture_sha256=bundle['fixture_sha256'] if cohort == 'development-v1' else bundle['cohort_sha256'],
                bundle_sha256=bundle['bundle_sha256'],
                planned_requests=12, attempted_requests=len(rows), actual_model_responses=responses,
                collection_complete=complete, evaluations=evaluations,
                reproducibility=dict(planned_pairs=6, completed_pairs=len(complete_pairs),
                                     matching_pairs=sum(a['response'] == b['response'] for a, b in complete_pairs)),
                setup_smoke=dict(action_outcome=setup_outcome, raw_response_retained=False,
                                 included_in_task_counts=False), cleanup_verified=cleanup_verified,
                **dict.fromkeys(AUTHORITY, False))
    if cohort == 'evaluation-v1':
        report.update(cohort_id=cohort, cohort_sha256=bundle['cohort_sha256'],
                      preparation_status=bundle['preparation_status'],
                      configuration_sha256=_sha(_wire(configuration(cohort, output_contract=output_contract,
                                                                    runtime_condition=runtime_condition))))
    if contract is not None:
        report['output_contract'] = contract
    if condition is not None:
        report['runtime_condition'] = condition
    return report


def _process_identity(pid):
    try:
        _require(type(pid) is int and pid > 1, 'server_identity_mismatch')
        ticks = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return dict(pid=pid, start_time_ticks=int(ticks[19]),
                    executable=str(Path(f'/proc/{pid}/exe').resolve(strict=True)))
    except (OSError, ValueError, IndexError):
        return None


def _resources(pid):
    try:
        text = Path(f'/proc/{pid}/status').read_text()
        fields = dict(line.split(':', 1) for line in text.splitlines() if ':' in line)
        ticks = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return dict(process_rss_bytes=int(fields['VmRSS'].split()[0]) * 1024,
                    process_high_water_bytes=int(fields['VmHWM'].split()[0]) * 1024,
                    process_cpu_seconds=(int(ticks[11]) + int(ticks[12])) / os.sysconf('SC_CLK_TCK'),
                    measurement_scope='server_process_including_setup_smoke', kernel_cgroup_peak_bytes=None)
    except (OSError, ValueError, KeyError, IndexError):
        return None


def check_server_command(command, path, model, condition):
    if condition is not None:
        expected = ['--model', str(path), '--alias', model['model_alias'], '--host', '127.0.0.1',
            '--port', '8080', '--ctx-size', '8192', '--threads', '4', '--threads-batch', '4',
            '--batch-size', '1024', '--ubatch-size', '256', '--parallel', '1', '--jinja',
            '--spec-type', 'none', '--n-predict', '2048', '--no-context-shift',
            '--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0', '--temp', '0.6',
            '--top-p', '0.95', '--top-k', '20', '--min-p', '0.00',
            '--chat-template-kwargs', '{"enable_thinking":false}']
        _require(command == [str(path.parent / 'llama-bin/llama-server').encode()] +
                 [v.encode() for v in expected], 'server_identity_mismatch')
        return
    for flag, value in (('--model', str(path)), ('--alias', MODEL_ALIAS), ('--host', '127.0.0.1'),
                        ('--port', '8080'), ('--spec-type', 'draft-mtp')):
        key = flag.encode()
        _require(command.count(key) == 1 and command.index(key) + 1 < len(command)
                 and command[command.index(key) + 1] == value.encode(), 'server_identity_mismatch')


def resource_screen(runtime, after, collection, condition):
    """A measured screen against the existing budget, never enforced containment."""
    samples = [runtime.get('resources_before'), after.get('resources')]
    values = [sample.get('process_high_water_bytes') if type(sample) is dict else None for sample in samples]
    measured = all(type(value) is int and value > 0 for value in values)
    peak = max(values) if measured else None
    rows = [] if collection is None else collection['rows']
    usage = [row.get('usage') for row in rows]
    tokens_bound = len(usage) == 12 and all(
        type(item) is dict and all(type(item.get(key)) is int and item[key] >= 0
                                  for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'))
        and item['total_tokens'] == item['prompt_tokens'] + item['completion_tokens']
        and item['total_tokens'] <= condition['context_tokens']
        and item['completion_tokens'] <= condition['output_tokens'] for item in usage)
    return dict(memory_budget_bytes=condition['memory_budget_bytes'], process_high_water_bytes=peak,
                token_usage_bound=tokens_bound, measurement_scope='server_process_including_setup_smoke',
                observed_within_budget=measured and peak <= condition['memory_budget_bytes'] and tokens_bound,
                server_memory_limit_verified=False, kernel_cgroup_peak_bytes=None)


def _condition_runtime_bound(runtime, condition, cohort):
    try:
        command = runtime['server_command']
        path = Path(command[command.index('--model') + 1])
        check_server_command([v.encode() for v in command], path, condition['model'], condition)
        return (path.name == condition['model']['model_file'] and path.is_absolute()
                and runtime.get('runtime_condition') == condition and runtime.get('model') == condition['model']
                and runtime.get('model_bytes_verified') is True and runtime.get('model_bytes') == condition['model_bytes']
                and runtime.get('llama_cpp_release') == 'b11960'
                and runtime.get('sampling') == _sampling(condition)
                and runtime.get('sampling_sha256') == _sha(_wire(_sampling(condition)))
                and runtime.get('server_command_sha256') == _sha(b'\0'.join(v.encode() for v in command) + b'\0')
                and runtime.get('source_sha256') == {p: _file_sha(ROOT / p) for p in _source_paths(cohort, condition)})
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return False


def _runtime(model_path, pid, *, cohort='development-v1', output_contract='legacy-v1',
             runtime_condition='accurate-mtp-v1'):
    contract = _output_contract(output_contract)
    spec, model, condition = _model_spec(runtime_condition)
    path = Path(model_path).absolute()
    _require(path.resolve(strict=True) == path and path.is_file() and path.name == model['model_file']
             and (condition is not None or model['model_alias'] == MODEL_ALIAS)
             and _file_sha(path) == model['model_sha256']
             and (condition is None or path.stat().st_size == condition['model_bytes']),
             'model_identity_mismatch')
    binary = path.parent / 'llama-bin/llama-server'
    process = _process_identity(pid)
    _require(process is not None and process['executable'] == str(binary),
             'server_identity_mismatch')
    command = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')[:-1]
    check_server_command(command, path, model, condition)
    files = list(binary.parent.rglob('*'))
    _require(len(files) <= 256, 'runtime_inventory_budget')
    runtime = {}
    for item in sorted(files):
        resolved = item.resolve(strict=True)
        _require(resolved.is_relative_to(binary.parent) and (resolved.is_file() or resolved.is_dir()),
                 'runtime_inventory')
        if resolved.is_file():
            runtime[str(item.relative_to(binary.parent))] = dict(sha256=_file_sha(resolved), bytes=resolved.stat().st_size)
    result = dict(model=model, model_bytes=path.stat().st_size, model_bytes_verified=True,
                server_process=process,
                llama_cpp_release=spec['llama_cpp_release'], runtime_files=runtime,
                server_command=[value.decode('utf-8') for value in command],
                server_command_sha256=_sha(bytes([0]).join(command) + bytes([0])),
                sampling=_sampling(condition), sampling_sha256=_sha(_wire(_sampling(condition))),
                source_commit=subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip(),
                source_tree=subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD^{tree}'], text=True).strip(),
                source_sha256={p: _file_sha(ROOT / p) for p in _source_paths(cohort, condition)},
                runner=dict(python=sys.version, platform=sys.platform,
                            run_id=os.environ.get('GITHUB_RUN_ID'), run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT')),
                resources_before=_resources(pid), runtime_qualified=False,
                network_namespace_isolation_verified=False, server_memory_limit_verified=False)
    if cohort == 'evaluation-v1':
        result.update(cohort_id=cohort,
                      configuration_sha256=_sha(_wire(configuration(cohort, output_contract=output_contract,
                                                                    runtime_condition=runtime_condition))))
    if contract is not None:
        result['output_contract'] = contract
    if condition is not None:
        result['runtime_condition'] = condition
    return result


def _save(directory, name, value, *, replace=False):
    raw = _wire(value)
    _require(len(raw) <= 2 * 1024 * 1024, 'evidence_budget')
    target = directory / name
    temporary = directory / ('.' + name + '.tmp')
    with temporary.open('xb') as stream:
        os.chmod(temporary, 0o600)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if not replace:
        _require(not target.exists(), 'evidence_already_exists')
    os.replace(temporary, target)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('collect', 'report'))
    parser.add_argument('--cohort', choices=COHORTS, default='development-v1')
    parser.add_argument('--output-contract', choices=OUTPUT_CONTRACTS, default='legacy-v1')
    parser.add_argument('--runtime-condition', choices=RUNTIME_CONDITIONS, default='accurate-mtp-v1')
    parser.add_argument('--output-directory', type=Path, required=True)
    parser.add_argument('--model-path', type=Path)
    parser.add_argument('--server-pid', type=int)
    parser.add_argument('--setup-outcome', default='unknown')
    args = parser.parse_args(argv)
    directory = args.output_directory.absolute()
    directory_trusted = False
    bundle = None
    try:
        directory.mkdir(mode=0o700, parents=False, exist_ok=True)
        _require(directory.resolve(strict=True) == directory and directory.is_dir()
                 and directory.stat().st_uid == os.getuid() and not directory.stat().st_mode & 0o077,
                 'unsafe_evidence_directory')
        directory_trusted = True
        bundle = plan(args.cohort)
        if args.mode == 'collect':
            _require(not any(directory.iterdir()), 'evidence_already_exists')
            _save(directory, 'requests.json', bundle)
            if args.cohort == 'evaluation-v1':
                _save(directory, 'configuration.json', configuration(args.cohort, output_contract=args.output_contract,
                                                                    runtime_condition=args.runtime_condition))
            check_collection_context(args.cohort, output_contract=args.output_contract,
                                     runtime_condition=args.runtime_condition)
            runtime = _runtime(args.model_path, args.server_pid, cohort=args.cohort,
                               output_contract=args.output_contract, runtime_condition=args.runtime_condition)
            _save(directory, 'runtime.json', runtime)
            try:
                _require(_process_identity(args.server_pid) == runtime['server_process'], 'server_process_changed')
                collection = collect(bundle, post_local, checkpoint=lambda value:
                                     _save(directory, 'collection.json', value, replace=True), cohort=args.cohort,
                                     output_contract=args.output_contract, runtime_condition=args.runtime_condition)
                _save(directory, 'collection.json', collection, replace=True)
            finally:
                _save(directory, 'resources-after.json',
                      dict(server_process=_process_identity(args.server_pid), resources=_resources(args.server_pid)))
            return 0 if collection['stop_reason'] is None else 2
        request_path = directory / 'requests.json'
        if request_path.exists():
            _require(json.loads(request_path.read_bytes()) == bundle, 'retained_request_binding')
        else:
            _save(directory, 'requests.json', bundle)
        if args.cohort == 'evaluation-v1':
            expected_configuration = configuration(args.cohort, output_contract=args.output_contract,
                                                   runtime_condition=args.runtime_condition)
            configuration_path = directory / 'configuration.json'
            if configuration_path.exists():
                _require(json.loads(configuration_path.read_bytes()) == expected_configuration,
                         'retained_configuration_binding')
            else:
                _save(directory, 'configuration.json', expected_configuration)
        path = directory / 'collection.json'
        collection = json.loads(path.read_bytes()) if path.is_file() else None
        cleanup_path = directory / 'cleanup.json'
        cleanup = json.loads(cleanup_path.read_bytes()) if cleanup_path.is_file() else {}
        report = summarize(bundle, collection, setup_outcome=args.setup_outcome,
                           cleanup_verified=cleanup.get('verified') is True, cohort=args.cohort,
                           output_contract=args.output_contract, runtime_condition=args.runtime_condition)
        report['runtime_receipt_retained'] = (directory / 'runtime.json').is_file()
        runtime = json.loads((directory / 'runtime.json').read_bytes()) if report['runtime_receipt_retained'] else {}
        after_path = directory / 'resources-after.json'
        after = json.loads(after_path.read_bytes()) if after_path.is_file() else {}
        report['server_process_continuity_verified'] = (runtime.get('server_process') is not None
                                                       and after.get('server_process') == runtime['server_process'])
        report['cleanup_runtime_identity_bound'] = (runtime.get('server_process') is not None
                                                    and cleanup.get('server_process') == runtime['server_process']
                                                    and cleanup.get('runtime_identity_bound') is True)
        report['collection_complete'] &= (report['runtime_receipt_retained']
                                          and report['server_process_continuity_verified']
                                          and report['cleanup_runtime_identity_bound']
                                          and not (directory / 'collect-failure.json').exists())
        contract = _output_contract(args.output_contract)
        if contract is not None:
            report['output_contract_runtime_bound'] = runtime.get('output_contract') == contract
            report['collection_complete'] &= report['output_contract_runtime_bound']
        condition = _runtime_condition(args.runtime_condition)
        if condition is not None:
            report['runtime_condition_bound'] = _condition_runtime_bound(runtime, condition, args.cohort)
            report['resource_screen'] = resource_screen(runtime, after, collection, condition)
            report['collection_complete'] &= (report['runtime_condition_bound']
                                               and report['resource_screen']['observed_within_budget'])
        if args.cohort == 'evaluation-v1':
            report['configuration_runtime_bound'] = (runtime.get('cohort_id') == args.cohort
                and runtime.get('configuration_sha256') == report['configuration_sha256']
                and runtime.get('model_bytes_verified') is True
                and all(runtime.get(key) == expected_configuration[key] for key in
                        ('model', 'llama_cpp_release', 'sampling', 'source_sha256')))
            report['collection_complete'] &= report['configuration_runtime_bound']
        _save(directory, 'report.json', report)
        manifest = {p.name: dict(bytes=p.stat().st_size, sha256=_file_sha(p))
                    for p in sorted(directory.iterdir()) if p.is_file() and not p.is_symlink()}
        _save(directory, 'manifest.json', dict(schema_version=1, files=manifest))
        print(json.dumps({k: report[k] for k in ('planned_requests', 'attempted_requests',
                                               'actual_model_responses', 'collection_complete')}))
        return 0 if report['collection_complete'] else 2
    except (OSError, ValueError, KeyError, TypeError, IndexError, RecursionError, subprocess.SubprocessError) as error:
        failure = dict(schema_version=1, status='development_collection_refused', mode=args.mode,
                       reason=str(error) if isinstance(error, DevelopmentRunError) else 'runtime_or_evidence_unavailable',
                       exception_type=type(error).__name__, bundle_sha256=None if bundle is None else bundle['bundle_sha256'],
                       **dict.fromkeys(AUTHORITY, False))
        if args.cohort == 'evaluation-v1':
            failure['cohort_id'] = args.cohort
        contract = _output_contract(args.output_contract)
        if contract is not None:
            failure['output_contract'] = contract
        if args.runtime_condition != 'accurate-mtp-v1':
            failure['runtime_condition_id'] = args.runtime_condition
            try:
                failure['runtime_condition'] = _runtime_condition(args.runtime_condition)
            except (OSError, ValueError, KeyError, TypeError):
                pass  # A changed candidate still receives a fixed refusal, never reconstructed metadata.
        if directory_trusted:
            try:
                _save(directory, args.mode + '-failure.json', failure)
            except (OSError, ValueError):
                pass  # Keep the original failure; never replace another run's receipt.
        print(json.dumps(failure, sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
