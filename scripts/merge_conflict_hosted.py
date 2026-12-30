"""Commissioned residual execution on the existing F03 maintenance plane.

An optional ``F03_COMMISSION.conflicts`` map selects reviewed central JSON
qualifications by repository ID. No entry means no conflict work. Its values
are {revision, path, blob_sha, sha256}; qualification and these executable
sources must already be in reviewed main history, with the pointer protected
by the existing expiring commission. This module does not create admission.

Operational prerequisites remain separate: independently accepted conflict
quality/abstention evidence and rights; a measured image fitting the unchanged
4-GiB sandbox and implementing /opt/f03/worker; a distinct independently
qualified checker image; and a reviewed, protected, create-only evidence tag
namespace in the existing private store. Original run/artifact identities and
all qualification receipt digests are retained. A signed failed development
archive, synthetic registry, matching hashes or local tests satisfy none of
these gates. Session.verify still requires the exact transaction canary.

Only replacement text crosses the coding boundary. Neither model receives
credentials, executable commands, a Git object store, or the private ledger. Native
receiving remains mandatory; verified candidate bytes are remotely retained
before terminal success. Terminal evidence is then retained separately. A
crash can leave a consumed attempt without terminal evidence, never a retry.
Preclaim authentication failures return a hold without copying their partial
download to the private store; the original provider artifact remains its source.
Each private archive is capped at 2 MiB. Coding has at most four calls and
300 seconds in total; the independent checker has one call of at most 300 seconds.
Publication, PR mutation and merge remain separate commissioned operations.
"""
import base64
from copy import deepcopy
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time
import zipfile

import conductor_hosted as isolation
import conflict_coding_evidence as provenance
import maintenance_capabilities as mc
import maintenance_completion as completion
from maintenance_state import oid, OWNER_ID
import merge_conflict_claim as claims
import merge_conflict_execution as execution
import merge_conflict_github as github
import merge_conflict_proposal as proposal
import merge_conflict_receiving as receiving
import merge_conflict_repair as repair
import merge_conflict_retained_inputs as retained
from merge_conflict_verify import _label, MAX_READ_CALLS, MAX_READ_BYTES
from model_role_admission import review_candidate


NAMESPACE = 'f03-conflict-evidence-v1'
MAX_RETAINED_BYTES = 2 * 1024 * 1024
MAX_REPLY_BYTES = 6 * repair.MAX_BYTES + 64
GATES = frozenset({'conflict_task_admitted', 'independent_labels_accepted', 'rights_accepted',
                  'github_hosted_linux', 'zero_cost', 'containment_tested', 'cleanup_tested',
                  'image_integrity', 'resource_budget_measured', 'independent_checker_accepted',
                  'private_retention_readback_tested'})
SOURCES = tuple('scripts/' + name + '.py' for name in (
    'merge_conflict_hosted', 'merge_conflict_claim', 'merge_conflict_execution',
    'merge_conflict_proposal', 'merge_conflict_receiving', 'merge_conflict_retained_inputs',
    'conductor_hosted', 'conductor_cycle_runtime', 'maintenance_hosted', 'maintenance_state',
    'conflict_coding_evidence', 'attested_evidence', 'inventory_coverage', 'bounded_process'))


def _need(value):
    if not value:
        raise ValueError('residual_commission_or_evidence_unavailable')


def _shape(value, fields):
    _need(type(value) is dict and set(value) == set(fields))


def runtime_binding(task):
    """Bind the actual fixed sandbox argv and stdin protocol, not an image label."""
    return mc.digest({'protocol': 1, 'images': task['images'], 'seconds': task['seconds'],
                      'max_calls': task['max_calls'],
                      'sandbox': {role: isolation.sandbox(image, 'f03-' + '0' * 32)
                                  for role, image in task['images'].items()}})


def _pointer(pointer):
    _shape(pointer, ('revision', 'path', 'blob_sha', 'sha256'))
    _need(provenance._hex(pointer['revision'], 40) and provenance._hex(pointer['blob_sha'], 40)
          and provenance._hex(pointer['sha256'], 64)
          and type(pointer['path']) is str
          and re.fullmatch(r'conductor/[A-Za-z0-9_./-]{1,180}\.json', pointer['path'])
          and all(p not in ('', '.', '..') for p in pointer['path'].split('/')))


def _qualification(session, target_id, pointer):
    session.verify()
    _pointer(pointer)
    root = '/repos/' + github.CENTRAL
    ancestry = session.get(root + '/compare/' + pointer['revision'] + '...' + session.checkout)
    _need(ancestry['status'] in ('ahead', 'identical')
          and ancestry['merge_base_commit']['sha'] == pointer['revision'])
    cache = {}
    _need(completion.reviewed_tree_blob(session.get, cache, pointer['revision'], pointer['path'])
          == pointer['blob_sha'])
    _need(all(completion.reviewed_tree_blob(session.get, cache, pointer['revision'], path)
              == oid('blob', (mc.ROOT / path).read_bytes()) for path in SOURCES))
    blob = session.get(root + '/git/blobs/' + pointer['blob_sha'])
    _need(blob['sha'] == pointer['blob_sha'] and blob['encoding'] == 'base64'
          and type(blob['content']) is str and len(blob['content']) <= 65536)
    raw = base64.b64decode(blob['content'].replace('\n', ''), validate=True)
    _need(oid('blob', raw) == pointer['blob_sha'] and mc.digest(raw) == pointer['sha256'])
    task = mc.strict_json_loads(raw, max_bytes=32768)
    _shape(task, ('schema_version', 'task', 'repository', 'repository_id', 'base_ref', 'policy_sha256',
                  'model', 'images', 'seconds', 'max_calls', 'runtime_sha256', 'model_bytes',
                  'peak_memory_bytes', 'checks', 'gates', 'evidence', 'retention'))
    target, = [t for t in session.config['targets'] if t['repository_id'] == target_id and t['enabled']]
    _need(type(task['schema_version']) is int and task['schema_version'] == 1
          and task['task'] == 'semantic_conflict' and type(task['repository_id']) is int
          and task['repository_id'] == target_id and task['repository'] == target['repository']
          and task['base_ref'] == target['branch']
          and task['policy_sha256'] == github.source_identity())
    _need(review_candidate(task['model'], task['model'])['status'] == 'consistent_for_independent_review'
          and task['model']['role'] == 'coding')
    _shape(task['images'], ('coding', 'check'))
    _need(all(type(image) is str and re.fullmatch(isolation.IMAGE, image)
              and image.startswith('ghcr.io/edithatogo/') and '..' not in image
              for image in task['images'].values())
          and len({image.split('@')[-1] for image in task['images'].values()}) == 2
          and type(task['seconds']) is int and 1 <= task['seconds'] <= 300
          and type(task['max_calls']) is int and 1 <= task['max_calls'] <= 4
          and task['max_calls'] * task['seconds'] <= 300
          and task['runtime_sha256'] == runtime_binding(task)
          and type(task['model_bytes']) is int and type(task['peak_memory_bytes']) is int
          and 0 < task['model_bytes'] <= task['peak_memory_bytes'] <= 4 * 1024 ** 3
          and type(task['checks']) is list and 1 <= len(task['checks']) <= 8
          and all(_label(c) for c in task['checks']) and len(set(task['checks'])) == len(task['checks'])
          and type(task['gates']) is list and len(task['gates']) == len(GATES)
          and set(task['gates']) == GATES)
    evidence = task['evidence']
    hashes = ('archive_sha256', 'admission_receipt_sha256', 'runtime_receipt_sha256',
              'resource_receipt_sha256', 'verifier_receipt_sha256', 'retention_receipt_sha256')
    _shape(evidence, ('producer_repository', 'producer_repository_id', 'producer_revision',
                      'producer_run_id', 'producer_run_attempt', 'artifact_id', *hashes))
    _need(evidence['producer_repository'] == provenance.REPOSITORY
          and type(evidence['producer_repository_id']) is int
          and evidence['producer_repository_id'] == provenance.REPOSITORY_ID
          and provenance._hex(evidence['producer_revision'], 40)
          and all(provenance._id(evidence[k]) for k in ('producer_run_id', 'producer_run_attempt', 'artifact_id'))
          and evidence['producer_run_attempt'] == 1
          and all(provenance._hex(evidence[k], 64) for k in hashes)
          and all(evidence[k] == task['model'][k] for k in ('runtime_receipt_sha256', 'resource_receipt_sha256')))
    store = task['retention']
    _shape(store, ('repository', 'repository_id', 'namespace', 'maximum_bytes'))
    _need(store['repository'] == session.record['state_repository']
          and type(store['repository_id']) is int and store['repository_id'] == session.store_id
          and store['namespace'] == NAMESPACE and type(store['maximum_bytes']) is int
          and store['maximum_bytes'] == MAX_RETAINED_BYTES)
    session.verify()
    return task


class _ReadOnly(github.API):
    def request(self, method, path, payload=None, **options):
        _need(method == 'GET' or method == 'POST' and path == '/graphql'
              and options.get('read_only_graphql') is True)
        return super().request(method, path, payload, **options)


def _reader(session):
    # The existing central read token stays in the trusted Git transport only.
    return _ReadOnly(session.reader._token)


def _authenticate(session, task):
    """Reauthenticate original archive bytes using the existing fixed receiver.

    The read credential is confined to this trusted subprocess environment;
    Session has removed it from the parent environment and neither image gets it.
    Authentication and a successful collection still do not grant task admission.
    """
    context = task['evidence']
    session.verify()
    with tempfile.TemporaryDirectory(prefix='f03-conflict-auth-') as temporary:
        root = Path(temporary)
        output = root / 'received'
        output.mkdir(mode=0o700)
        command = [sys.executable, str(mc.ROOT / 'scripts/conflict_coding_evidence.py')]
        for flag, field in (('repository', 'producer_repository'), ('repository-id', 'producer_repository_id'),
                            ('revision', 'producer_revision'), ('run-id', 'producer_run_id'),
                            ('run-attempt', 'producer_run_attempt'), ('artifact-id', 'artifact_id'),
                            ('sha256', 'archive_sha256')):
            command += ['--' + flag, str(context[field])]
        command += ['--output-directory', str(output)]
        process = isolation.runtime._process(command, mc.ROOT, root, 300,
                    environment={'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': str(root),
                                 'GH_TOKEN': session.reader._token, 'GH_HOST': 'github.com',
                                 'GH_PROMPT_DISABLED': '1', 'GH_NO_UPDATE_NOTIFIER': '1'})
        _need(process['status'] == 'passed')
        raw = _read(output / 'verification.json', 32768)
        checked = mc.strict_json_loads(raw, max_bytes=32768)
        archive = _read(output / 'original.zip', MAX_RETAINED_BYTES)
        _need(checked['scope'] == 'authenticated_conflict_development_archive'
              and checked['status'] == 'archive_authenticated' and checked['reason'] is None
              and checked['producer_attestation_verified'] is True and checked['producer_run_verified'] is True
              and checked['native_job_conclusion'] == 'success'
              and all(checked[field] == context[field] for field in (
                  'producer_repository', 'producer_repository_id', 'producer_revision',
                  'producer_run_id', 'producer_run_attempt', 'artifact_id', 'archive_sha256'))
              and all(checked[flag] is False for flag in provenance.AUTHORITY)
              and mc.digest(archive) == context['archive_sha256'])
        session.verify()
        return {'original.zip': archive, 'verification.json': raw}


def _read(path, maximum):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        _need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
              and not info.st_mode & 0o077 and 0 <= info.st_size <= maximum)
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
        _need(len(raw) == info.st_size and all(getattr(after, name) == getattr(info, name)
              for name in ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')))
        return raw


def _write(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


class Worker:
    """Concrete image transport; a model can return only one replacement or null."""
    def __init__(self, session, task, directory):
        self.session, self.task, self.directory = session, deepcopy(task), directory
        self.calls, self.staged = 0, set()

    def _invoke(self, role, request):
        self.session.verify()
        self.calls += 1
        _need(self.calls <= self.task['max_calls'] + (role == 'check'))
        image = self.task['images'][role]
        raw = mc.canonical(request)
        _need(len(raw) <= isolation.runtime.MAX_PROMPT_BYTES)
        output = self.directory / str(self.calls)
        output.mkdir(mode=0o700)
        _write(output / 'input.json', raw)
        started = time.monotonic()
        receipt = {'image': image, 'request_sha256': mc.digest(raw), 'status': 'unverified',
                   'runtime_sha256': self.task['runtime_sha256'],
                   'model_sha256': mc.digest(self.task['model']), 'process': None}
        try:
            if image not in self.staged:
                isolation.stage(image)
                self.staged.add(image)
            self.session.verify()
            process = isolation.isolated(image, raw, output, self.task['seconds'])
            receipt['process'] = {key: process[key] for key in
                                  ('status', 'returncode', 'timed_out', 'output_limited', 'output_sha256')}
            wire = _read(output / 'process.log', MAX_REPLY_BYTES)
            _need(process['status'] == 'passed' and process['output_sha256'] == mc.digest(wire))
            self.session.verify()
            result = mc.strict_json_loads(wire, max_bytes=MAX_REPLY_BYTES)
            receipt['status'] = 'response_received'
            return result
        finally:
            receipt['elapsed_seconds'] = round(time.monotonic() - started, 6)
            # Preserve bounded exact failed output too. Oversize stdout keeps an
            # explicit prefix plus full observed digest; it is never a reply.
            log = output / 'process.log'
            if log.exists():
                wire = _read(log, isolation.runtime.MAX_OUTPUT_BYTES)
                receipt.update(stdout_bytes=len(wire), stdout_sha256=mc.digest(wire),
                               stdout_truncated=len(wire) > MAX_REPLY_BYTES)
                _write(output / 'stdout.bin', wire[:MAX_REPLY_BYTES])
            _write(output / 'invocation.json', mc.canonical(receipt))

    def propose(self, request):
        _shape(request, ('path', 'inputs', 'input_sha256', 'maximum_response_bytes'))
        _shape(request['inputs'], repair.INPUTS)
        _shape(request['input_sha256'], repair.INPUTS)
        _need(type(request['path']) is str and len(request['path']) <= 240
              and all(part not in ('', '.', '..') for part in request['path'].split('/'))
              and not any(ord(c) < 32 for c in request['path'])
              and type(request['maximum_response_bytes']) is int
              and request['maximum_response_bytes'] == repair.MAX_BYTES
              and all(type(raw) is bytes and len(raw) <= repair.MAX_BYTES
                      and mc.digest(raw) == request['input_sha256'][key]
                      for key, raw in request['inputs'].items()))
        reply = self._invoke('coding', {'role': 'semantic_conflict', 'input': {
            **request, 'inputs': {key: value.decode('utf-8') for key, value in request['inputs'].items()}}})
        _shape(reply, ('replacement',))
        value = reply['replacement']
        _need(value is None or type(value) is str and len(value.encode()) <= request['maximum_response_bytes'])
        return value

    def verify(self, tree, inventory, read_blob):
        _need(all(kind == 'tree' and mode == '040000' or kind == 'blob' and mode in ('100644', '100755')
                  for mode, kind, _ in inventory.values()))
        blobs = {path: entry for path, entry in inventory.items() if entry[1] == 'blob'}
        _need(len(blobs) <= MAX_READ_CALLS)
        files, total = {}, 0
        for path, (mode, kind, _) in sorted(blobs.items()):
            raw = read_blob(path)
            total += len(raw)
            _need(total <= MAX_READ_BYTES and b'\0' not in raw)
            files[path] = {'mode': mode, 'text': raw.decode('utf-8')}
        reply = self._invoke('check', {'role': 'semantic_conflict_check', 'tree': tree,
                                      'checks': self.task['checks'], 'files': files})
        _shape(reply, ('checks',))
        _shape(reply['checks'], self.task['checks'])
        _need(all(type(value) is bool for value in reply['checks'].values()))
        return reply['checks']


def _archive(directory):
    names = ['qualification.json', 'qualification-pointer.json', 'replay.json', 'receiving.json',
             'original.zip', 'verification.json']
    names += ['candidate/' + name for name in ('candidate.bundle', 'manifest.json', 'proposal.json')]
    names += ['evidence/' + name for name in ('consume.json', 'execution.json')]
    names += [f'runtime/{i}/{name}' for i in range(1, 6)
              for name in ('input.json', 'stdout.bin', 'invocation.json')]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name in names:
            path = directory / name
            if path.exists():
                archive.writestr(zipfile.ZipInfo(name), _read(path, MAX_RETAINED_BYTES))
                _need(buffer.tell() <= MAX_RETAINED_BYTES - 8192)
    raw = buffer.getvalue()
    _need(0 < len(raw) <= MAX_RETAINED_BYTES)
    return raw


def _retain(session, task, binding, directory, phase):
    """Create-only immutable objects in the already commissioned private store.

    This namespace needs its own reviewed retention/ruleset qualification.
    Journal refs, watermark tags and consumer repositories are never changed.
    """
    raw = _archive(directory)
    blob_sha = oid('blob', raw)
    name = 'conflict-evidence.zip'
    entry = {'path': name, 'mode': '100644', 'type': 'blob', 'sha': blob_sha}
    tree_sha = oid('tree', b'100644 ' + name.encode() + b'\0' + bytes.fromhex(blob_sha))
    ref = ('tags/' + NAMESPACE + '/' + str(task['repository_id']) + '/'
           + binding['operation_key'] + '/' + phase + '-' + mc.digest(raw))
    prefix = '/repos/' + task['retention']['repository']
    session.verify()

    with session.api('state', session.store_id) as api:
        def request(method, path, body=None):
            return api.request(method, prefix + path, body) if body is not None else api.request(method, prefix + path)

        def private():
            meta = request('GET', '')
            _need(meta['id'] == session.store_id and meta['full_name'] == task['retention']['repository']
                  and meta['owner']['id'] == OWNER_ID and meta['private'] is True
                  and meta['visibility'] == 'private'
                  and all(meta[k] is False for k in ('fork', 'archived', 'disabled')))

        private()
        try:
            existing = request('GET', '/git/ref/' + ref)
        except github.TransportError as error:
            if error.status != 404:
                raise
            existing = None
        if existing is None:
            _need(request('POST', '/git/blobs', {'encoding': 'base64',
                  'content': base64.b64encode(raw).decode()})['sha'] == blob_sha)
            _need(request('POST', '/git/trees', {'tree': [entry]})['sha'] == tree_sha)
            commit_sha = request('POST', '/git/commits', {
                'message': 'Retain commissioned conflict evidence', 'tree': tree_sha, 'parents': []})['sha']
            _need(provenance._hex(commit_sha, 40))
            try:
                request('POST', '/git/refs', {'ref': 'refs/' + ref, 'sha': commit_sha})
            except (ValueError, OSError):
                pass  # An ambiguous create gets one readback, never a repeated write.
            existing = request('GET', '/git/ref/' + ref)
            _need(existing['object']['sha'] == commit_sha)
        _need(existing['ref'] == 'refs/' + ref and existing['object']['type'] == 'commit'
              and provenance._hex(existing['object']['sha'], 40))
        commit_sha = existing['object']['sha']
        commit = request('GET', '/git/commits/' + commit_sha)
        _need(commit['sha'] == commit_sha and commit['tree']['sha'] == tree_sha and commit['parents'] == [])
        tree = request('GET', '/git/trees/' + tree_sha)
        _need(tree['sha'] == tree_sha and tree['truncated'] is False and len(tree['tree']) == 1
              and all(tree['tree'][0][k] == value for k, value in entry.items()))
        blob = request('GET', '/git/blobs/' + blob_sha)
        _need(blob['sha'] == blob_sha and blob['encoding'] == 'base64'
              and type(blob['content']) is str and len(blob['content']) <= 4 * MAX_RETAINED_BYTES // 3 + 65536)
        _need(base64.b64decode(blob['content'].replace('\n', ''), validate=True) == raw)
        _need(request('GET', '/git/ref/' + ref) == existing)
        private()
    session.verify()


def scheduled_residual(session):
    """Handle at most one commissioned queue residual; False permits issue work.

    Absent/empty configuration is a no-op. Present malformed or unavailable
    qualifications fail closed. True means the conflict slot was handled or
    already reserved, not that a candidate passed or may be published.
    """
    if 'conflicts' not in session.record:
        return False
    try:
        packets = session.record['conflicts']
        _need(type(packets) is dict and len(packets) <= 16)
        if not packets:
            return False
        _need(session.role == 'agent' and all(type(k) is str and re.fullmatch('[1-9][0-9]{0,18}', k)
                                             for k in packets))
        enrolled = {t['repository_id'] for t in session.config['targets'] if t['enabled']}
        active = {t['repository_id'] for t in session.targets}
        for key, pointer in packets.items():
            _need(provenance._id(int(key)) and int(key) in enrolled)
            _pointer(pointer)
        tasks = {int(key): _qualification(session, int(key), pointer) for key, pointer in packets.items()
                 if int(key) in active}
        if not tasks:
            return False
        api = _reader(session)
        store = github.QueueStore(api, github.CENTRAL)
        queue = store.load()
        for key, row in sorted(queue['items'].items()):
            snapshot = row['snapshot']
            task = tasks.get(snapshot['repository_id'])
            if (task is None or row['policy_sha256'] != task['policy_sha256']
                    or snapshot['base_ref'] != task['base_ref']
                    or snapshot['repository'] != task['repository']):
                continue
            item = github._agent_handoff(snapshot, dict(row, key=key), queue, task['policy_sha256'])
            if item is None:
                continue
            envelope = github._agent_handoffs()
            envelope.update(queue_persistence_observed=True, queue_commit=store.head,
                            state_sha256=store.loaded_digest, items=[item])
            expected = dict(envelope=envelope, expected_queue_commit=store.head,
                            expected_policy_sha256=task['policy_sha256'], expected_operation_key=key,
                            expected_repository_id=task['repository_id'])
            replay = retained.reacquire_public_handoff(api, **expected)
            binding = claims.work_binding(receipt=replay, expected_receipt_sha256=mc.digest(replay),
                snapshot=snapshot, policy_sha256=task['policy_sha256'], model=task['model'])
            session.verify()
            with session.ledger(task['repository_id']) as ledger:
                current, _ = ledger.reservation()
                if current is not None:
                    # Preserve another maintenance operation's reservation.
                    return current.get('kind') == claims.KIND
                authenticated = _authenticate(session, task)
                with tempfile.TemporaryDirectory(prefix='f03-conflict-') as temporary:
                    root = Path(temporary)
                    candidate, evidence, runtime = (root / name for name in ('candidate', 'evidence', 'runtime'))
                    for directory in (candidate, evidence, runtime):
                        directory.mkdir(mode=0o700)
                    for name, value in (('qualification.json', task),
                                        ('qualification-pointer.json', packets[str(task['repository_id'])]),
                                        ('replay.json', replay)):
                        _write(root / name, mc.canonical(value))
                    for name, raw in authenticated.items():
                        _write(root / name, raw)
                    worker = Worker(session, task, runtime)

                    def propose():
                        session.verify()
                        return proposal.propose_public_handoff(_reader(session), **expected, propose=worker.propose,
                                                               retention_directory=candidate)

                    def receive(proposed):
                        session.verify()
                        result = receiving.receive_candidate(retention_directory=candidate,
                            expected_manifest_sha256=proposed['retained_manifest_sha256'], snapshot=snapshot,
                            policy_sha256=task['policy_sha256'], queue_commit=store.head,
                            observe=lambda: github.observe(_reader(session), snapshot), verifier=worker.verify,
                            verifier_identity='conflict-check-' + mc.digest(task['images']['check'])[:32],
                            required_checks=tuple(task['checks']))
                        _write(root / 'receiving.json', mc.canonical(result))
                        # Successful terminal sealing follows this durable
                        # readback of candidate, stdout and independent checks.
                        _retain(session, task, binding, root, 'candidate')
                        return result

                    try:
                        result = execution.execute_candidate(ledger, binding=binding,
                            now=datetime.fromtimestamp(session.now(), timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z'),
                            retention_directory=candidate, evidence_directory=evidence,
                            propose=propose, receive=receive)
                    finally:
                        _retain(session, task, binding, root, 'terminal')
                    _need(result['terminal_persisted'])
            return True
        return False
    except Exception:
        raise ValueError('residual_execution_held') from None
