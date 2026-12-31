"""Bounded CF-D executor qualification on one authored JSON conflict.

The CLI requires the received owner/manual workflow and explicit opt-in. It uses
the already running pinned loopback model; it never downloads or starts one.
Source/provider/admission inputs are fixtures; handoff, native Git, persisted
sealed claims, run_agent, candidate retention and independent receiving use real
implementations. Local journal persistence grants no off-host durability credit.

Only this qualification harness imports existing test fixture builders, avoiding
a second provider/journal simulator. The production executor does not depend on
tests. This evidence grants no task, runtime, writer or service admission. The
invoking workflow owns the hard deadline, credential exclusion and cleanup.
"""
import argparse
import ast
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import time
from unittest.mock import patch

import conflict_coding_native as native
import conflict_journal_qualification as journal_qualification
import local_agent_maintenance as maintenance
import maintenance_state as state
import merge_conflict_batch as batch
import merge_conflict_coding_executor as executor
import merge_conflict_github as github
import merge_conflict_proposal as proposal
import merge_conflict_retained_inputs as retained
from bounded_process import ProcessError, run_bounded
from merge_conflict_controller import canonical, digest


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config/mini_swe_agent.yaml'
NOW = '2026-12-18T00:00:00Z'  # Authored journal clock, separate from runtime time.
MAX_EVIDENCE_BYTES = 2 * 1024 * 1024
AUTHORITY = tuple(sorted(executor.execution.AUTHORITY_FLAGS | frozenset(native.AUTHORITY)
                         | journal_qualification.AUTHORITY_FLAGS))
SOURCE_PATHS = tuple(sorted(set(native.EVALUATION_SOURCE_PATHS) | {
    'scripts/conflict_executor_qualification.py', 'scripts/local_agent_maintenance.py',
    'scripts/merge_conflict_coding_executor.py', 'scripts/merge_conflict_execution.py',
    'scripts/merge_conflict_claim.py', 'scripts/merge_conflict_controller.py',
    'scripts/merge_conflict_github.py', 'scripts/merge_conflict_tree.py',
    'scripts/merge_conflict_handoff_check.py', 'scripts/merge_conflict_proposal.py',
    'scripts/merge_conflict_retained_inputs.py', 'scripts/merge_conflict_execution_evidence.py',
    'scripts/merge_conflict_receiving.py', 'scripts/model_role_admission.py',
    'scripts/model_candidate_review.py', 'scripts/maintenance_state.py',
    'scripts/maintenance_capabilities.py', 'scripts/maintenance_inventory.py',
    'scripts/maintenance_profile.py', 'scripts/remediation_ledger.py',
    'scripts/remediation_plan_contract.py', 'config/mini_swe_agent.yaml',
    'tooling/local-agent/requirements.in', 'tooling/local-agent/requirements.txt',
    'profiles/maintenance-capabilities.json', 'profiles/cumulative-maintenance.json',
    'profiles/maintenance-sources.json',
    'tests/test_conflict_executor_qualification.py', 'tests/test_conflict_executor_installed.py',
    'tests/test_maintenance_state.py',
    'tests/test_merge_conflict_controller.py', 'tests/test_merge_conflict_github.py',
    'tests/test_merge_conflict_tree.py', 'tests/test_merge_conflict_proposal.py',
}))
FIXTURE = {
    'schema_version': 1, 'id': 'cf-d-independent-array-edits-v1',
    'scope': 'authored_source_provider_and_journal_only', 'path': 'src/options.json',
    'ancestor': '{"labels":[{"id":"a","text":"Alpha"},{"id":"b","text":"Beta"}]}\n',
    'head': '{"labels":[{"id":"a","text":"Aleph"},{"id":"b","text":"Beta"}]}\n',
    'base': '{"labels":[{"id":"a","text":"Alpha"},{"id":"b","text":"Bravo"}]}\n',
    'intent': 'Preserve independently edited label records in their original order.',
    'verifier': 'fixed-fixture-independent-receiver-v1',
    'required_checks': ['combined_labels', 'preserve_sides', 'complete_inventory'],
}


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _source_closure(seeds):
    """Bind local imports of the harness and reused fixtures, including lazy ones."""
    found = set(seeds)
    pending = [name for name in found if name.endswith('.py')]
    while pending:
        syntax = ast.parse(batch._read_path(ROOT / pending.pop(), MAX_EVIDENCE_BYTES))
        for node in ast.walk(syntax):
            modules = ([item.name for item in node.names] if isinstance(node, ast.Import) else
                       [node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            for module in modules:
                for folder in ('scripts', 'tests'):
                    name = folder + '/' + module.replace('.', '/') + '.py'
                    if (ROOT / name).is_file() and name not in found:
                        found.add(name)
                        pending.append(name)
                        _require(len(found) <= 256, 'source_closure_budget')
    return tuple(sorted(found))


SOURCE_PATHS = _source_closure(SOURCE_PATHS)


def model_spec():
    return json.loads((ROOT / 'managed-files/manifest.json').read_bytes())['local_agentic_maintenance']['tiers']['accurate']


def source_hashes():
    return {name: hashlib.sha256(batch._read_path(ROOT / name, MAX_EVIDENCE_BYTES)).hexdigest()
            for name in SOURCE_PATHS}


def _new_output(path):
    path = batch._path(Path(path).absolute())
    _require(not path.is_relative_to(ROOT), 'evidence_inside_source')
    parent = batch._directory(path.parent)
    try:
        try:
            os.mkdir(path.name, mode=0o700, dir_fd=parent)
        except FileExistsError:
            pass
    finally:
        os.close(parent)
    descriptor = batch._directory(path)
    try:
        info = batch._private_owner(descriptor)
        _require(not info.st_mode & 0o077 and not os.listdir(descriptor), 'evidence_not_empty_private_directory')
    finally:
        os.close(descriptor)
    return path


def _save(directory, name, value, *, raw=False):
    payload = value if raw else canonical(value)
    _require(type(payload) is bytes and len(payload) <= MAX_EVIDENCE_BYTES, 'evidence_byte_budget')
    descriptor = batch._directory(directory)
    try:
        batch._same_directory(directory, descriptor)
        with os.fdopen(os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                               0o600, dir_fd=descriptor), 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return hashlib.sha256(payload).hexdigest()


def check_context(execute):
    _require(execute is True, 'executor_execution_not_requested')
    _require(os.environ.get('EXECUTE_EXECUTOR') == 'true', 'executor_context_refused')
    native.check_collection_context('evaluation-v1')
    environment = dict(PATH='/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1',
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0')
    try:
        run_bounded(['git', '-C', str(ROOT), 'ls-files', '--error-unmatch', '--', *SOURCE_PATHS],
                    env=environment, limit=64 * 1024, timeout=10)
        run_bounded(['git', '-C', str(ROOT), 'diff', '--quiet', 'HEAD', '--', *SOURCE_PATHS],
                    env=environment, limit=128, timeout=10)
    except ProcessError:
        raise ValueError('executor_source_changed') from None


class ModelObserver:
    """Observe real LiteLLM calls; retain messages/options without key kwargs.

    Returned API objects are projected to JSON. These are not raw HTTP bytes.
    Observation never substitutes or corrects an answer.
    """
    def __init__(self, directory):
        self.directory = Path(directory)
        self.calls = 0
        self.completed = 0

    def observe(self, completion, *args, **kwargs):
        _require(not args and self.calls < maintenance.MODEL_TIERS['accurate'].max_steps,
                 'model_observation_budget')
        name = 'model-' + str(self.calls + 1)
        selected = {key: deepcopy(kwargs[key]) for key in (
            'model', 'messages', 'api_base', 'temperature', 'top_p', 'max_tokens',
            'stream', 'extra_body', 'drop_params') if key in kwargs}
        _require(selected.get('model') == 'openai/' + maintenance.MODEL_TIERS['accurate'].model_alias
                 and selected.get('api_base') == maintenance.DEFAULT_LOOPBACK_ENDPOINT
                 and type(selected.get('messages')) is list, 'model_observation_identity')
        _save(self.directory, name + '.request.json', selected)
        self.calls += 1
        try:
            response = completion(*args, **kwargs)
            projected = response.model_dump(mode='json') if hasattr(response, 'model_dump') else response
            _save(self.directory, name + '.response.json', projected)
            self.completed += 1
            return response
        except Exception:
            _save(self.directory, name + '.failure.json', {'reason': 'model_completion_unavailable'})
            raise


class _FixtureAPI:
    """Only fixed authored queue/observation data are reachable; no network."""
    token = 'fixture-read-only'

    def __init__(self, fixture):
        from test_merge_conflict_github import QueueTests
        rows = QueueTests().load_responses(state=fixture.state)
        prefix = '/repos/' + github.CENTRAL
        paths = (prefix, prefix + '/git/ref/heads/' + github.STATE_BRANCH,
                 prefix + '/git/commits/' + 'a' * 40,
                 prefix + '/git/trees/' + rows[3]['sha'],
                 prefix + '/git/blobs/' + rows[4]['sha'])
        self.rows = dict(zip(paths, rows, strict=True))
        self.observation = deepcopy(fixture.observation)
        owner, name = fixture.snapshot['repository'].split('/')
        self.variables = dict(owner=owner, name=name, number=fixture.snapshot['number'])
        self.reads = 0

    def request(self, method, path, body=None):
        _require(method == 'GET' and body is None and path in self.rows, 'fixture_transport_refused')
        self.reads += 1
        return deepcopy(self.rows[path])

    def graphql(self, query, variables):
        _require(query.startswith('query(') and variables == self.variables, 'fixture_transport_refused')
        self.reads += 1
        return deepcopy(self.observation)


def _model_binding(runtime):
    spec = model_spec()
    _require(runtime.get('model_id') == spec['model_repo']
             and runtime.get('revision') == spec['model_revision']
             and runtime.get('evidence_mode') in ('offline_fixture', 'native_local_agent'),
             'qualification_runtime_identity')
    declarations = {name: {'scope': 'authored_fixture_consistency_only',
                          'authenticated': False, 'purpose': name}
                    for name in ('rights', 'resource', 'policy', 'context')}
    model = dict(role='coding', model_id=spec['model_repo'], revision=spec['model_revision'],
                 asset_manifest_sha256=digest(spec), runtime_receipt_sha256=digest(runtime),
                 benchmark_spec_sha256=digest(FIXTURE),
                 **{name + '_receipt_sha256': digest(declarations[name]) for name in ('rights', 'resource')},
                 policy_sha256=digest(declarations['policy']), context_sha256=digest(declarations['context']))
    return model, declarations


def _verify(_tree, files, read_blob):
    # Oracle is never passed to the model. Only data is parsed; target scripts
    # and model-proposed checks are never executed.
    expected = {'labels': [{'id': 'a', 'text': 'Aleph'}, {'id': 'b', 'text': 'Bravo'}]}
    return dict(combined_labels=json.loads(read_blob(FIXTURE['path'])) == expected,
                preserve_sides=read_blob('left.txt') == b'new left\n'
                and read_blob('right.txt') == b'new right\n',
                complete_inventory=set(files) == {FIXTURE['path'], 'left.txt', 'right.txt', 'src', 'empty'}
                and files['empty'][1] == 'tree' and files['src'][1] == 'tree')


def inventory(directory):
    """Bounded digest inventory of original nested evidence; excludes itself."""
    rows = {}
    paths = sorted(directory.rglob('*'))
    _require(len(paths) <= 128, 'evidence_file_budget')
    for path in paths:
        _require(not path.is_symlink(), 'unsafe_evidence_path')
        if path.is_dir():
            continue
        if path.name == 'file-manifest.json' and path.parent == directory:
            continue
        raw = batch._read_path(path, MAX_EVIDENCE_BYTES)
        rows[str(path.relative_to(directory))] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    return dict(schema_version=1, scope='all_nested_original_evidence_except_this_manifest', files=rows,
                **dict.fromkeys(AUTHORITY, False))


def seal_output(directory):
    """Seal partial evidence too; a supervisor can call this after a timeout.

    An existing manifest is verified, never updated to hide changed evidence.
    """
    directory = batch._path(Path(directory).absolute())
    descriptor = batch._directory(directory)
    try:
        _require(not batch._private_owner(descriptor).st_mode & 0o077, 'unsafe_evidence_directory')
    finally:
        os.close(descriptor)
    value = inventory(directory)
    manifest = directory / 'file-manifest.json'
    if manifest.exists():
        _require(batch._read_path(manifest, MAX_EVIDENCE_BYTES) == canonical(value), 'evidence_changed')
    else:
        _save(directory, manifest.name, value)
    return value


def run_fixture(*, output_directory, runtime_receipt, config_path, observation=None):
    """Exercise the real composition with authored transports and a fixed oracle.

    Offline tests explicitly substitute run_agent. Native CLI never substitutes
    its result and requires observed completion calls for native credit.
    """
    from test_merge_conflict_proposal import ProposalAdapterTests

    output = _new_output(output_directory)
    source = source_hashes()
    runtime = deepcopy(runtime_receipt)
    model, declarations = _model_binding(runtime)
    if runtime['evidence_mode'] == 'native_local_agent' and observation is not None:
        _require(runtime.get('observation', {}).get('source_manifest_sha256') == digest(source),
                 'qualification_source_changed')
    _save(output, 'runtime.json', runtime)
    _save(output, 'source-manifest.json', source)
    _save(output, 'fixture.json', FIXTURE)
    _save(output, 'model-binding.json', dict(model=model, declarations=declarations))
    for folder in ('candidate', 'execution', 'duplicate-candidate', 'duplicate-execution', 'model-calls'):
        (output / folder).mkdir(mode=0o700)
    _require(observation is None or observation.directory == output / 'model-calls', 'observation_directory_mismatch')
    fixture = ProposalAdapterTests()
    fixture.setUp()
    calls = []
    try:
        fixture.original[fixture.path] = FIXTURE['ancestor'].encode()
        fixture.head_files[fixture.path] = FIXTURE['head'].encode()
        fixture.base_files[fixture.path] = FIXTURE['base'].encode()
        fixture.build()
        refs = fixture.fixture.git('show-ref')
        api = _FixtureAPI(fixture)
        journal = journal_qualification.NativeJournal.create(
            output / 'journal.git', target=fixture.snapshot['repository_id'])
        database = state.Hosted(journal.store())
        original_agent = maintenance.run_agent
        _save(output, 'provider-fixture.json', dict(scope='authored_read_only_transport',
              responses=api.rows, observation=api.observation))

        def observed_agent(**kwargs):
            _require(len(calls) == 0, 'executor_invocation_budget')
            record, _ = database.reservation()
            checkpoint = journal.store().read()
            before = dict(state=record['state'], version=record['version'],
                          event_count=len(checkpoint.events),
                          record=record, journal_head=checkpoint.head,
                          journal_events=checkpoint.events, seal_tags=deepcopy(journal.tags),
                          sealed_readback_verified=record['state'] == 'conflict_consumed'
                          and record['version'] == 2 and len(checkpoint.events) == 2
                          and len(journal.tags) == 3)
            folder = output / 'agent-1'
            folder.mkdir(mode=0o700)
            _save(folder, 'before.json', before)
            _require(before['sealed_readback_verified'], 'consumption_order_unverified')
            captured = dict(before=before, receipt=None)
            for name in ('ancestor.json', 'head.json', 'base.json', 'request.json', 'executor.json'):
                _save(folder, name, batch._read_path(kwargs['cwd'] / name, executor.MAX_OUTPUT_BYTES), raw=True)
            started = time.monotonic()
            calls.append(captured)
            try:
                captured['receipt'] = original_agent(**kwargs)
                _save(folder, 'receipt.json', captured['receipt'])
                return captured['receipt']
            except Exception:
                _save(folder, 'failure.json', {'reason': 'executor_unavailable'})
                raise
            finally:
                try:
                    result = batch._read_path(kwargs['cwd'] / 'result.json', executor.MAX_OUTPUT_BYTES)
                    _save(folder, 'result.json', result, raw=True)
                except (OSError, ValueError):
                    _save(folder, 'result-unavailable.json', {'reason': 'executor_result_unavailable'})
                _save(folder, 'timing.json', {'elapsed_seconds': round(time.monotonic() - started, 6)})

        with ExitStack() as stack:
            # Only acquisition transport is substituted. Queue validation,
            # observation normalization and native replay remain real code.
            stack.enter_context(patch.object(github, 'acquire', side_effect=fixture.acquire))
            stack.enter_context(patch.object(proposal, 'acquire', side_effect=fixture.acquire))
            replay = retained.reacquire_public_handoff(api, **fixture.args)
            _save(output, 'handoff.json', fixture.args['envelope'])
            _save(output, 'snapshot.json', fixture.snapshot)
            _save(output, 'replay.json', replay)
            args = dict(**fixture.args, snapshot=fixture.snapshot,
                        expected_replay_sha256=digest(replay), model=model, runtime_receipt=runtime,
                        config_path=config_path, now=NOW, verifier=_verify,
                        verifier_identity=FIXTURE['verifier'], required_checks=FIXTURE['required_checks'])
            stack.enter_context(patch.object(maintenance, 'run_agent', side_effect=observed_agent))
            first = executor.execute_handoff(database, api, **args,
                retention_directory=output / 'candidate', evidence_directory=output / 'execution')
            _save(output, 'first-execution.json', first)
            checkpoint = journal.store().read()
            reopened = journal_qualification.NativeJournal(
                output / 'journal.git', target=fixture.snapshot['repository_id'])
            local_journal_reopened = (reopened.store().read() == checkpoint
                                      and reopened.tags == journal.tags)
            _require(local_journal_reopened, 'persisted_journal_changed')
            journal = reopened
            database = state.Hosted(journal.store())
            before_duplicate = len(calls)
            duplicate = executor.execute_handoff(database, api, **args,
                retention_directory=output / 'duplicate-candidate', evidence_directory=output / 'duplicate-execution')
            _save(output, 'duplicate-execution.json', duplicate)

        checkpoint = journal.store().read()
        journal.git.required('fsck', '--full', '--strict')
        _save(output, 'journal.json', dict(scope='authored_local_git_provider', head=checkpoint.head,
              events=checkpoint.events, record=database.reservation()[0], tag_count=len(journal.tags),
              seal_tags=journal.tags, **dict.fromkeys(journal_qualification.AUTHORITY_FLAGS, False)))
        receiving = first.get('receiving') or {}
        receipts = [row['receipt'] for row in calls if type(row['receipt']) is dict]
        reported = sum(r['steps_used'] for r in receipts if type(r.get('steps_used')) is int)
        native_mode = runtime['evidence_mode'] == 'native_local_agent'
        observed = observation.calls if observation is not None else 0
        completed = observation.completed if observation is not None else 0
        accounting = not native_mode or 0 < observed == completed == reported <= maintenance.MODEL_TIERS['accurate'].max_steps
        process_before = runtime.get('observation', {}).get('server_process')
        process_after = native._process_identity(process_before['pid']) if native_mode and process_before else None
        stable_runtime = not native_mode or process_before is not None and process_after == process_before
        if native_mode and process_before:
            _save(output, 'runtime-after.json', dict(server_process=process_after,
                  resources=native._resources(process_before['pid']), server_identity_unchanged=stable_runtime))
        consumed = len(calls) == 1 and calls[0]['before']['sealed_readback_verified']
        excluded = (before_duplicate == len(calls) == 1 and duplicate.get('reason') == 'existing_claim'
                    and duplicate.get('proposal_callback_invoked') is False)
        unchanged = source == source_hashes() and refs == fixture.fixture.git('show-ref')
        passed = (first['status'] == 'completed' and first['terminal_persisted'] is True
                  and first['consumption_verified'] is True and consumed and excluded and accounting
                  and unchanged and stable_runtime and local_journal_reopened
                  and receiving.get('status') == 'verified_snapshot'
                  and bool(receiving.get('checks')) and all(receiving['checks'].values())
                  and all(first.get(flag) is False for flag in executor.execution.AUTHORITY_FLAGS))
        summary = dict(schema_version=1, qualification_scope='authored_fixture_executor_integration',
            status='passed' if passed else 'failed', execution_mode=runtime['evidence_mode'],
            fixture_sha256=digest(FIXTURE), runtime_sha256=digest(runtime),
            source_manifest_sha256=digest(source), source_file_count=len(source),
            execution_status=first['status'], execution_reason=first['reason'],
            executor_invocations=len(calls), fixture_executor_calls=0 if native_mode else len(calls),
            native_model_calls_observed=observed if native_mode else 0,
            model_calls_reported=reported,
            native_call_accounting_passed=accounting if native_mode else None,
            server_identity_unchanged=stable_runtime if native_mode else None,
            consumption_verified_before_executor=consumed, duplicate_excluded=excluded,
            local_journal_reopened=local_journal_reopened,
            source_and_refs_unchanged=unchanged, synthetic_provider_reads=api.reads,
            independent_checks=receiving.get('checks', {}),
            candidate_manifest_sha256=(first.get('candidate') or {}).get('manifest_sha256'),
            **dict.fromkeys(AUTHORITY, False))
        _save(output, 'summary.json', summary)
        return summary
    except Exception:
        _save(output, 'failure.json', dict(reason='qualification_unavailable', **dict.fromkeys(AUTHORITY, False)))
        raise
    finally:
        fixture.doCleanups()
        seal_output(output)


def _native_runtime(model_path, server_pid):
    observed = native._runtime(model_path, server_pid)
    # Direct-sampler decoding settings do not describe mini-swe-agent.
    observed.pop('sampling')
    observed.pop('sampling_sha256')
    observed.pop('source_sha256')
    observed['source_manifest_sha256'] = digest(source_hashes())
    observed['packages'] = {name: importlib.metadata.version(name)
                            for name in ('mini-swe-agent', 'litellm', 'PyYAML', 'Jinja2')}
    spec = model_spec()
    return dict(schema_version=1, evidence_mode='native_local_agent',
                model_id=spec['model_repo'], revision=spec['model_revision'],
                executor=executor.executor_identity(CONFIG), observation=observed,
                **dict.fromkeys(AUTHORITY, False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-directory', type=Path, required=True)
    parser.add_argument('--model-path', type=Path, required=True)
    parser.add_argument('--server-pid', type=int, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv)
    output = args.output_directory.absolute()
    owned_output, stage = False, 'output'
    try:
        output = _new_output(output)
        owned_output, stage = True, 'context'
        check_context(args.execute)
        stage = 'runtime'
        runtime = _native_runtime(args.model_path, args.server_pid)
        litellm = importlib.import_module('litellm')
        completion = litellm.completion
        observer = ModelObserver(output / 'model-calls')
        stage = 'fixture'
        with patch.object(litellm, 'completion', side_effect=lambda *a, **kw: observer.observe(completion, *a, **kw)):
            summary = run_fixture(output_directory=output, runtime_receipt=runtime,
                                  config_path=CONFIG, observation=observer)
        print(json.dumps(summary, sort_keys=True))
        return 0 if summary['status'] == 'passed' else 1
    except (ValueError, OSError, ImportError, AssertionError, KeyError, TypeError):
        failure = dict(schema_version=1, qualification_scope='authored_fixture_executor_integration',
                       status='failed', reason=stage + '_unavailable', **dict.fromkeys(AUTHORITY, False))
        try:
            if owned_output and not (output / 'file-manifest.json').exists():
                if not (output / 'failure.json').exists():
                    _save(output, 'failure.json', failure)
                seal_output(output)
        except (OSError, ValueError):
            pass  # Preserve existing evidence; never replace a prior result.
        print(json.dumps(failure, sort_keys=True))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
