"""Qualify the existing conflict journal on persistent, authored local Git stores.

This fixture-only harness reuses PrivateRef/Hosted, claim consumption, native
proposal retention and independent receiving. Provider metadata, admission and
the replacement are authored fixtures. Git objects, ref compare-and-swap,
filesystem persistence and separate-process reopening are real. No network,
model, credential, commissioned private repository or publisher is used.

Retained stores contain only these fixed public fixtures. This is component
durability evidence, not off-host durability, provider transaction qualification,
model performance, operational commissioning or publication authority.
"""
import argparse
import ast
import base64
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))

from bounded_process import run_bounded
import maintenance_state as state
import merge_conflict_batch as batch
import merge_conflict_candidate as native
import merge_conflict_execution as execution
import merge_conflict_receiving as receiving
from merge_conflict_controller import canonical
from test_maintenance_state import Git, GATES, NOW


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = '.github/workflows/conflict-controller-qualification.yml'
CASES = ('completed', 'abrupt_after_consumption', 'lost_acknowledgement',
         'unsealed_consumption', 'wrong_behavior', 'stale_input')
MAX_BYTES = 4 * 1024 * 1024
AUTHORITY_FLAGS = execution.AUTHORITY_FLAGS | frozenset((
    'live_private_state_qualified', 'provider_transaction_qualified', 'off_host_durability_verified'))


def _require(value, reason='native_journal_qualification_refused'):
    if not value:
        raise ValueError(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _private(directory, *, empty=False):
    path = batch._path(Path(directory).absolute())
    _require(not path.is_relative_to(ROOT), 'evidence_inside_source')
    descriptor = batch._directory(path)
    try:
        _require(not batch._private_owner(descriptor).st_mode & 0o077
                 and (not empty or not os.listdir(descriptor)), 'unsafe_evidence_directory')
    finally:
        os.close(descriptor)
    return path


def _save(directory, name, value):
    raw = canonical(value)
    _require(len(raw) <= MAX_BYTES)
    descriptor = batch._directory(_private(directory))
    try:
        batch._same_directory(directory, descriptor)
        with os.fdopen(os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                               0o600, dir_fd=descriptor), 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(descriptor)
        _require(batch._read(descriptor, name, MAX_BYTES, private=True) == raw)
    finally:
        os.close(descriptor)
    return _sha(raw)


def _load(path):
    return batch._json(batch._read_path(path, MAX_BYTES))


class NativeJournal(Git):
    """Existing fixed provider fixture, with real native objects and durable refs.

    Only the fixture's metadata/attestation is inherited. Every object/ref read
    comes from disk; every update uses native expected-old-OID compare-and-swap.
    This is not a GitHub API implementation or an operational state backend.
    Opening never provisions, repairs or initializes a missing journal.
    """

    def __init__(self, path, *, target, fault=None):
        self.path = _private(native._store(path))
        self.repo, self.target = 'edithatogo/synthetic-private', target
        self.prefix = '/repos/' + self.repo
        self.gates, self.fail, self.lock = set(GATES), None, threading.Lock()
        self.branch = 'refs/' + self.store().branch
        self.fault, self.updates, self.mutations = fault, 0, []
        self.fault_observation = dict(acknowledgement_lost=False, watermark_withheld=False)

    @property
    def git(self):
        # A model/proposal interval can exceed a Git operation's deadline. Each
        # invocation keeps the existing byte/10-second call limits; the trusted
        # caller owns the complete lifecycle's independent hard deadline.
        git = native._Git(self.path)
        git.env.update(GIT_AUTHOR_NAME='Journal fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                       GIT_COMMITTER_NAME='Journal fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid',
                       GIT_AUTHOR_DATE='2026-01-01T00:00:00Z', GIT_COMMITTER_DATE='2026-01-01T00:00:00Z')
        return git

    def command(self, *args, data=None):
        return self.git.required('-c', 'core.fsync=all', '-c', 'core.fsyncMethod=fsync', *args, data=data)

    @classmethod
    def create(cls, path, *, target, fault=None):
        path = Path(path)
        _private(path.parent)
        path.mkdir(mode=0o700)
        git = native._Git(path)
        # Git's numeric shared mode overrides the ambient mask for this store's
        # files/directories, including later objects and refs. Do not change the
        # process-wide mask: other journal writers may be running concurrently.
        git.required('init', '--bare', '--initial-branch=main', '--template=',
                     '--object-format=sha1', '--shared=0600')
        api = cls(path, target=target, fault=fault)
        raw = state.document(target, None, [])
        tree = api._tree(raw)
        head = api._commit([], tree, 'Authored journal genesis')
        api.command('update-ref', api.branch, head, '0' * 40)
        api.command('update-ref', 'refs/' + api.store().tags + '0', head, '0' * 40)
        _require(api.store().read() == state.Checkpoint(head, []))
        return api

    @property
    def head(self):
        return state.sha(self.command('rev-parse', '--verify', self.branch).decode().strip())

    @property
    def tags(self):
        raw = self.command('for-each-ref', '--format=%(refname) %(objectname)', 'refs/' + self.store().tags)
        return dict(line.decode().split(' ') for line in raw.splitlines())

    def _tree(self, raw):
        blob = self.command('hash-object', '-w', '--stdin', data=raw).decode().strip()
        _require(blob == state.oid('blob', raw))
        tree = self.command('mktree', '-z', data=f'100644 blob {blob}\t{state.FILE}\0'.encode()).decode().strip()
        _require(tree == state.tree_id(raw))
        return tree

    def _commit(self, parents, tree, message):
        args = [item for parent in parents for item in ('-p', state.sha(parent))]
        return state.sha(self.command('commit-tree', state.sha(tree), *args,
                                      data=(message + '\n').encode()).decode().strip())

    def _commit_row(self, revision):
        revision = state.sha(revision)
        raw = self.command('cat-file', 'commit', revision)
        headers = raw.split(b'\n\n', 1)[0].splitlines()
        tree, = [line[5:].decode() for line in headers if line.startswith(b'tree ')]
        parents = [dict(sha=line[7:].decode()) for line in headers if line.startswith(b'parent ')]
        return dict(sha=revision, tree=dict(sha=tree), parents=parents)

    def _request(self, method, path, body):
        _require(path.startswith(self.prefix))
        path = path.removeprefix(self.prefix)
        if method == 'GET':
            if path == '':
                return super()._request(method, self.prefix, body)
            if path == '/git/ref/' + self.store().branch:
                return dict(ref=self.branch, object=dict(type='commit', sha=self.head))
            if path == '/git/matching-refs/' + self.store().tags:
                return [dict(ref=name, object=dict(type='commit', sha=sha)) for name, sha in self.tags.items()]
            _, _, kind, revision = path.split('/')
            revision = state.sha(revision)
            if kind == 'commits':
                return self._commit_row(revision)
            if kind == 'trees':
                raw = self.command('ls-tree', '-z', revision)
                mode_kind_oid, name = raw.rstrip(b'\0').split(b'\t')
                mode, object_type, sha = mode_kind_oid.decode().split(' ')
                _require(name == state.FILE.encode())
                return dict(sha=revision, truncated=False,
                            tree=[dict(path=state.FILE, mode=mode, type=object_type, sha=sha)])
            if kind == 'blobs':
                raw = self.command('cat-file', 'blob', revision)
                return dict(sha=revision, encoding='base64', content=base64.b64encode(raw).decode())
        if method == 'POST' and path == '/git/trees':
            row, = body['tree']
            _require(set(row) == {'path', 'mode', 'type', 'content'} and
                     (row['path'], row['mode'], row['type']) == (state.FILE, '100644', 'blob'))
            return dict(sha=self._tree(row['content'].encode()))
        if method == 'POST' and path == '/git/commits':
            _require(set(body) == {'parents', 'tree', 'message'} and len(body['parents']) == 1)
            return dict(sha=self._commit(body['parents'], body['tree'], body['message']))
        if method == 'PATCH' and path == '/git/refs/' + self.store().branch:
            _require(set(body) == {'sha', 'force'} and body['force'] is False)
            row = self._commit_row(body['sha'])
            parent, = row['parents']
            self.command('update-ref', self.branch, row['sha'], parent['sha'])
            self.updates += 1
            self.mutations.append(dict(operation='update_journal', expected=parent['sha'], actual=row['sha']))
            if self.fault == 'lost_acknowledgement' and self.updates == 2:
                self.fault_observation['acknowledgement_lost'] = True
                raise TimeoutError
            return {}
        if method == 'POST' and path == '/git/refs':
            _require(set(body) == {'ref', 'sha'} and body['ref'].startswith('refs/' + self.store().tags))
            sequence = body['ref'].removeprefix('refs/' + self.store().tags)
            _require(sequence.isdecimal() and 0 <= int(sequence) <= 512)
            if self.fault == 'unsealed_consumption' and sequence == '2':
                self.fault_observation['watermark_withheld'] = True
                raise TimeoutError
            self.command('update-ref', body['ref'], state.sha(body['sha']), '0' * 40)
            self.mutations.append(dict(operation='create_watermark', sequence=int(sequence), actual=body['sha']))
            return {}
        raise ValueError('fixture_transport_refused')


def _checkpoint(api):
    checkpoint = api.store().read()
    record, next_fence = state.Hosted(api.store()).reservation()
    raw = api.command('show', checkpoint.head + ':' + state.FILE)
    return dict(head=checkpoint.head, tree=api._commit_row(checkpoint.head)['tree']['sha'],
                journal_sha256=_sha(raw), event_count=len(checkpoint.events), next_fence=next_fence,
                consumed_attempts=sum(event['arguments']['state'] == 'conflict_consumed'
                                      for event in checkpoint.events), record=record, watermarks=api.tags)


def _verifier(_tree, files, read_blob):
    return dict(preserve_sides=read_blob('left.txt') == b'new left\n'
                and read_blob('right.txt') == b'new right\n',
                combined_value=json.loads(read_blob('src/options.json')) == {'value': 3},
                complete_inventory=set(files) == {'left.txt', 'right.txt', 'src', 'src/options.json', 'empty'})


def _receive(directory, context, manifest):
    return receiving.receive_candidate(retention_directory=directory / 'candidate',
        expected_manifest_sha256=manifest, snapshot=context['snapshot'],
        policy_sha256=context['binding']['policy_sha256'], queue_commit=context['binding']['queue_commit'],
        observe=lambda: deepcopy(context['observed_snapshot']), verifier=_verifier,
        verifier_identity='post-exit-authored-independent-receiver-v1',
        required_checks=('preserve_sides', 'combined_value', 'complete_inventory'))


def _duplicate(directory, context):
    def forbidden():
        raise AssertionError('duplicate_callback_invoked')
    api = NativeJournal(directory / 'journal.git', target=context['binding']['repository_id'])
    evidence = directory / 'duplicate'
    evidence.mkdir(mode=0o700)
    result = execution.execute_candidate(state.Hosted(api.store()), binding=context['binding'], now=NOW,
        retention_directory=directory / 'candidate', evidence_directory=evidence,
        propose=forbidden, receive=lambda _: forbidden())
    _save(directory, 'duplicate-result.json', result)
    _save(directory, 'after-duplicate.json', _checkpoint(api))


def _produce(directory, case):
    from test_merge_conflict_execution import ExecutionTests

    fixture = ExecutionTests()
    fixture.setUp()
    try:
        api = NativeJournal.create(directory / 'journal.git', target=fixture.binding['repository_id'], fault=case)
        fixture.api = api
        fixture.candidate, fixture.evidence = directory / 'candidate', directory / 'execution'
        fixture.candidate.mkdir(mode=0o700)
        fixture.evidence.mkdir(mode=0o700)
        context = dict(binding=fixture.binding, snapshot=fixture.producer.snapshot,
                       observed_snapshot=deepcopy(fixture.producer.snapshot))
        if case == 'stale_input':
            context['observed_snapshot']['base_sha'] = 'f' * 40
        _save(directory, 'context.json', context)
        _save(directory, 'before.json', _checkpoint(api))
        fixture.producer.fixture.git('bundle', 'create', str(directory / 'authored-inputs.bundle'), '--all')
        if case == 'abrupt_after_consumption':
            def stop():
                fixture.assert_consumed()
                _save(directory, 'abrupt-exit.json', dict(checkpoint=_checkpoint(api), mutations=api.mutations,
                                                         exit_before_proposal=True))
                os._exit(0)  # Intentional process loss: no finally or terminal receipt runs.
            result = fixture.execute(propose=stop)
        elif case == 'wrong_behavior':
            result = fixture.execute(propose=lambda: fixture.producer.execute(
                lambda _: '{"value":4}\n', retention_directory=fixture.candidate))
        elif case == 'stale_input':
            result = fixture.execute(receive=lambda proposed: fixture.receive(
                proposed, observe=lambda: deepcopy(context['observed_snapshot'])))
        else:
            result = fixture.execute()
        _save(directory, 'producer-result.json', result)
        _save(directory, 'producer-observation.json', dict(mutations=api.mutations,
                                                         fault_observation=api.fault_observation))
    finally:
        fixture.doCleanups()


def _worker(directory, mode):
    directory = _private(directory)
    if mode == 'duplicate':
        _duplicate(directory, _load(directory / 'context.json'))
    else:
        _require(mode in CASES)
        _produce(directory, mode)


def _run_worker(directory, mode):
    environment = {name: os.environ[name] for name in ('PATH', 'SYSTEMROOT', 'WINDIR') if name in os.environ}
    run_bounded([sys.executable, '-I', '-S', '-B', str(Path(__file__).resolve()),
                 '--worker', mode, '--output-directory', str(directory)], env=environment,
                limit=1024, timeout=120, cwd=ROOT)


def qualify_case(directory, case):
    directory = _private(directory, empty=True)
    _require(case in CASES)
    _run_worker(directory, case)
    context = _load(directory / 'context.json')
    api = NativeJournal(directory / 'journal.git', target=context['binding']['repository_id'])
    producer = _load(directory / 'producer-result.json') if (directory / 'producer-result.json').exists() else None
    observation = (_load(directory / 'producer-observation.json') if producer else
                   dict(mutations=_load(directory / 'abrupt-exit.json')['mutations'], fault_observation={}))
    unsealed_read, recovery_mutations = None, []
    if case == 'unsealed_consumption':
        try:
            api.store().read()
        except state.Unavailable:
            unsealed_read = 'refused'
        _require(unsealed_read == 'refused')
        _save(directory, 'unsealed-observation.json', dict(head=api.head, watermarks=api.tags))
        api.store().reconcile(expected_head=api.head)
        recovery_mutations = api.mutations
    reopened = _checkpoint(api)
    _save(directory, 'after-reopen.json', reopened)
    receiver = None
    if producer and producer.get('candidate'):
        receiver = _receive(directory, context, producer['candidate']['manifest_sha256'])
        _save(directory, 'receiver-after-exit.json', receiver)
    _run_worker(directory, 'duplicate')
    duplicate = _load(directory / 'duplicate-result.json')
    after_duplicate = _load(directory / 'after-duplicate.json')
    expected_state = 'conflict_consumed' if case in ('abrupt_after_consumption', 'unsealed_consumption') else 'conflict_finished'
    checks = dict(native_reopen=True, exactly_one_consumption=reopened['consumed_attempts'] == 1,
                  expected_state=reopened['record']['state'] == expected_state,
                  duplicate_refused=duplicate['reason'] == 'existing_claim'
                  and duplicate['proposal_callback_invoked'] is False
                  and duplicate['receiving_callback_invoked'] is False,
                  original_journal_preserved=reopened == after_duplicate,
                  no_authority=all(duplicate[k] is False for k in execution.AUTHORITY_FLAGS))
    if case in ('completed', 'lost_acknowledgement'):
        checks.update(completed=producer['status'] == 'completed',
                      retained_candidate_reconstructed_after_exit=receiver['status'] == 'verified_snapshot')
    elif case in ('wrong_behavior', 'stale_input'):
        checks.update(negative_retained=producer['status'] == 'failed',
                      independent_refusal=receiver['status'] == ('hold' if case == 'wrong_behavior' else 'superseded'))
    elif case == 'abrupt_after_consumption':
        checks['no_terminal_after_process_loss'] = producer is None and not (directory / 'execution' / 'execution.json').exists()
    elif case == 'unsealed_consumption':
        checks.update(no_callback_before_seal=producer['proposal_callback_invoked'] is False,
                      only_existing_checkpoint_sealed=[r['operation'] for r in recovery_mutations] == ['create_watermark'])
    api.git.required('fsck', '--full', '--strict')
    result = dict(schema_version=1, case=case, scope='authored_local_git_journal_and_proposal_only',
        producer=producer, after_reopen=reopened, receiver_after_exit=receiver, duplicate=duplicate,
        mutations=observation['mutations'], fault_observation=observation['fault_observation'],
        unsealed_read=unsealed_read, recovery_mutations=recovery_mutations, checks=checks,
        new_model_calls=0, remote_requests=0, **dict.fromkeys(sorted(AUTHORITY_FLAGS), False))
    _save(directory, 'result.json', result)
    _require(all(checks.values()), 'native_journal_qualification_failed')
    return result


def _source_hashes():
    seeds = {WORKFLOW, 'scripts/conflict_journal_qualification.py',
             'tests/test_conflict_journal_qualification.py', 'tests/test_merge_conflict_execution.py',
             'profiles/maintenance-capabilities.json', 'profiles/cumulative-maintenance.json',
             'profiles/maintenance-sources.json'}
    pending = [name for name in seeds if name.endswith('.py')]
    while pending:
        syntax = ast.parse(batch._read_path(ROOT / pending.pop(), MAX_BYTES))
        for node in ast.walk(syntax):
            modules = ([item.name for item in node.names] if isinstance(node, ast.Import) else
                       [node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            for module in modules:
                for folder in ('scripts', 'tests'):
                    name = folder + '/' + module.replace('.', '/') + '.py'
                    if (ROOT / name).is_file() and name not in seeds:
                        seeds.add(name)
                        pending.append(name)
                        _require(len(seeds) <= 256)
    return {name: _sha(batch._read_path(ROOT / name, MAX_BYTES)) for name in sorted(seeds)}


def _new_output(directory):
    directory = batch._path(Path(directory).absolute())
    _require(not directory.is_relative_to(ROOT), 'evidence_inside_source')
    parent = batch._directory(directory.parent)
    try:
        os.mkdir(directory.name, mode=0o700, dir_fd=parent)
        os.fsync(parent)
        batch._same_directory(directory.parent, parent)
    finally:
        os.close(parent)
    return _private(directory, empty=True)


def qualify(directory):
    directory = _new_output(directory)
    sources = _source_hashes()
    report = dict(schema_version=1, mode='persistent_conflict_journal_qualification',
        scope='authored_local_git_journal_and_proposal_only', status='failed', cases={},
        python=sys.version, source_sha256=sources,
        hosted={key: os.environ.get(key) for key in ('GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT')},
        **dict.fromkeys(sorted(AUTHORITY_FLAGS), False))
    try:
        for case in CASES:
            output = directory / case
            output.mkdir(mode=0o700)
            result = qualify_case(output, case)
            report['cases'][case] = dict(checks=result['checks'], result_sha256=_sha((output / 'result.json').read_bytes()))
        _require(sources == _source_hashes(), 'qualification_source_changed')
        report['status'] = 'passed'
    finally:
        _save(directory, 'summary.json', report)
        inventory = {}
        for path in sorted(directory.rglob('*')):
            _require(not path.is_symlink())
            if path.is_file():
                _require(len(inventory) < 2048)
                raw = batch._read_path(path, MAX_BYTES)
                inventory[path.relative_to(directory).as_posix()] = dict(bytes=len(raw), sha256=_sha(raw))
        _save(directory, 'inventory.json', inventory)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-directory', required=True)
    parser.add_argument('--worker', choices=(*CASES, 'duplicate'), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    os.umask(0o077)
    try:
        if args.worker:
            _worker(args.output_directory, args.worker)
        else:
            qualify(args.output_directory)
        return 0
    except (ValueError, OSError, AssertionError, KeyError, TypeError):
        print('Persistent authored journal qualification failed; retained evidence grants no admission.')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
