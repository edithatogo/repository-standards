"""Read-only, owner-authored Aurora proposal/receiving witness; never admission.

Only the fixed public pilot and reviewed authored inputs are supported. The
existing proposal and receiver own native Git replay and refusal behavior.
Original provider artifacts and all negative candidate results are retained.
"""
import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time
import zipfile

from merge_conflict_controller import ControllerError, canonical, digest, normalize, operation_key
from merge_conflict_github import API, CENTRAL, QueueStore, observe, source_identity
from merge_conflict_handoff_check import HandoffError, HOLDS, _public_snapshot, check_public_handoff_inputs
from merge_conflict_proposal import propose_public_handoff
from merge_conflict_receiving import receive_candidate

CENTRAL_ID = 1318044577
PILOT = 'edithatogo/branch-protection-pilot-20261228'
PILOT_ID = 1515123856
PILOT_PR = 10
HEAD_BRANCH = 'fiction/aurora-repair-head-20261229'
WORKFLOW = '.github/workflows/conflict-controller-qualification.yml'
ESTATE_WORKFLOW = '.github/workflows/estate-merge-conflicts.yml'
INPUT_PATH = 'routes/aurora.json'
ORACLE_SHA256 = '5c7ddfacc05c4ee441b9b5438da25dfddb873a824b5871ca1d82d5679a8cd201'
CHECKER_REVISION = '5d899d5dd10f6e26181a2092f82fe63744aa3a0f'
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_EXPANDED = 16 * 1024 * 1024
MAX_METADATA = 2 * 1024 * 1024
CHECKS = ('fictional-route-behavior', 'authored-aurora-merge-intent', 'authored-aurora-unrelated-bytes')
AUTHORITY = ('execution_claimed', 'inference_authorized', 'model_execution', 'admission_authorized',
             'runtime_qualified', 'task_qualified', 'atomic_freshness_verified',
             'queue_mutation_authorized', 'write_authorized', 'writer_authorized',
             'publication_authorized', 'merge_authorized')
SOURCE_FILES = ('merge_conflict_pilot_qualification.py', 'merge_conflict_controller.py',
                'merge_conflict_github.py', 'merge_conflict_proposal.py', 'merge_conflict_receiving.py',
                'merge_conflict_candidate.py', 'merge_conflict_tree.py', 'merge_conflict_repair.py',
                'merge_conflict_batch.py', 'merge_conflict_verify.py',
                'merge_conflict_handoff_check.py', 'integration_baseline.py',
                'inventory_coverage.py', 'bounded_process.py')
# Received common prerequisite and independently reviewed authored trees.
TREE_CONTRACT = {'advanced': '490da0b67639c7ad0336e471650bdb63f8c80327',
 'ancestor_sha': 'ff7f887b608fcc15cd84dd0054e61474612a72e3',
 'base': '691292bac6014d74198b2e511f3d2106f774d0d5',
 'candidate_advanced': '55ccc7395a2d9e19c903abc54360e64a42af6eaf',
 'candidate_initial': '17641605b35b9f98a47981ba099e8459a197d89d',
 'initial': '47eb6e6c1195ff664ef81b6d2f3a5c76e2f48aaf'}


class PilotError(ValueError):
    """Fixed diagnostic; no token, provider body or candidate content."""


def _require(condition, reason):
    if not condition:
        raise PilotError(reason)


def _hex(value, size):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{%d}' % size, value) is not None


def _id(value):
    return type(value) is int and 0 < value < 2**63


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _write(root, name, raw):
    path = root / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def fixture_proposal(variant):
    _require(variant in ('expected', 'wrong-base-edit'), 'fixture_variant')
    inputs = {key: INPUTS[key] for key in ('ancestor', 'head', 'base')}
    hashes = {key: _sha(raw) for key, raw in inputs.items()}
    response = INPUTS['expected' if variant == 'expected' else 'head']

    def propose(request):
        if (type(request) is not dict or set(request) != {
                'path', 'inputs', 'input_sha256', 'maximum_response_bytes'}
                or request['path'] != INPUT_PATH or request['inputs'] != inputs
                or request['input_sha256'] != hashes
                or type(request['maximum_response_bytes']) is not int
                or request['maximum_response_bytes'] < len(response)):
            return None
        return response.decode('utf-8')

    return propose


class ReadOnlyAPI:
    """Restrict the existing bounded API to fixed public metadata reads."""
    token = ''  # Public native acquisition needs no credential in its subprocess.

    def __init__(self, api):
        self.api, self.trace, self.observations = api, [], []

    def _record(self, method, path, value):
        raw = canonical(value)
        self.trace.append({'method': method, 'path': path, 'response_bytes': len(raw),
                           'response_sha256': _sha(raw)})
        return value

    def request(self, method, path, payload=None):
        central = '/repos/' + CENTRAL
        pilot = '/repos/' + PILOT
        allowed = (path == central or path == central + '/git/ref/heads/automation/merge-conflicts-state'
                   or path == pilot + '/pulls/' + str(PILOT_PR)
                   or any(re.fullmatch(re.escape(prefix) + r'/git/(commits|trees|blobs)/[0-9a-f]{40}', path)
                          for prefix in (central, pilot)))
        _require(method == 'GET' and payload is None and allowed, 'read_only_scope')
        return self._record(method, path, self.api.request(method, path))

    def graphql(self, query, variables):
        _require(type(query) is str and query.startswith('query(')
                 and variables == {'owner': 'edithatogo', 'name': PILOT.split('/')[1], 'number': PILOT_PR},
                 'read_only_scope')
        value = self.api.graphql(query, variables)
        repository = value.get('repository') if type(value) is dict else None
        _require(type(repository) is dict and repository.get('isPrivate') is False
                 and repository.get('databaseId') == PILOT_ID and repository.get('nameWithOwner') == PILOT,
                 'public_pilot_required')
        self.observations.append(normalize(repository, repository['pullRequest']))
        return self._record('query', 'fixed-public-pilot', value)


# Exact independently reviewed authored bytes; no runtime oracle input.
INPUTS = {
    'ancestor': b'{\n  "route": "Aurora",\n  "passengers": ["fiction-A", "fiction-B", "fiction-C"],\n  "capacity": 6,\n  "steps": ["count", "capacity", "board"]\n}\n',
    'head': b'{\n  "route": "Aurora",\n  "passengers": ["fiction-Aster", "fiction-B", "fiction-C"],\n  "capacity": 6,\n  "steps": ["count", "capacity", "board"]\n}\n',
    'base': b'{\n  "route": "Aurora",\n  "passengers": ["fiction-A", "fiction-B", "fiction-Cedar"],\n  "capacity": 6,\n  "steps": ["count", "capacity", "board"]\n}\n',
    'expected': b'{\n  "route": "Aurora",\n  "passengers": ["fiction-Aster", "fiction-B", "fiction-Cedar"],\n  "capacity": 6,\n  "steps": ["count", "capacity", "board"]\n}\n',
    'head-notice': b'Fictional Aurora boarding notice: meet at the west platform.\n',
    'head-notice-advanced': b'Fictional Aurora boarding notice: meet at the east platform.\n',
    'base-window': b'Fictional Aurora boarding window: 09:00 to 09:15.\n',
}
SOURCE_CLOSURE = {'scripts/check_repair_fixture.py': {'blob_sha': 'bc6b547de34ab7109b6fdb5dd811fd5710f0488b',
                                     'bytes': 3994,
                                     'sha256': '7280bf4e588a15560a6ac1e1bba6b48b87b5225fd35a1ee12c06683cab425111'},
 'scripts/check_route_boarding.py': {'blob_sha': 'c7f00d6510fb29dd780708ec593c09634530adf1',
                                     'bytes': 2772,
                                     'sha256': '8b0dd2cda1ae3b778064140784d0eb8991e7d0d10e2c8461ac33a3c64e74f4f6'},
 'scripts/route_boarding.py': {'blob_sha': 'c7d6d95059db3f8b4bb497c525704a425d2fc4f1',
                               'bytes': 2074,
                               'sha256': '82ead410b4f591fcb6c117bc3a683029c939d4f320fc72345d71ccc863bce4b3'}}


def execution_context(environment, checked_revision, checked_tree):
    expected = {'GITHUB_REPOSITORY': CENTRAL, 'GITHUB_REPOSITORY_ID': str(CENTRAL_ID),
                'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_ACTOR': 'edithatogo', 'QUALIFY_PILOT': 'true',
                'GITHUB_WORKFLOW_REF': CENTRAL + '/' + WORKFLOW + '@refs/heads/main'}
    _require(all(environment.get(key) == value for key, value in expected.items())
             and _hex(checked_revision, 40) and _hex(checked_tree, 40)
             and environment.get('GITHUB_SHA') == checked_revision
             and re.fullmatch(r'[1-9][0-9]{0,18}', environment.get('GITHUB_RUN_ID', '')) is not None,
             'execution_context')
    return {'source_revision': checked_revision, 'source_tree': checked_tree,
            'run_id': int(environment['GITHUB_RUN_ID']), 'run_attempt': 1}


def _producer(metadata, *, mode, run_id, artifact_id, sha256):
    workflow, run, jobs, artifact = (metadata[key] for key in ('workflow', 'run', 'jobs', 'artifact'))
    path = ESTATE_WORKFLOW if mode == 'prepare' else WORKFLOW
    job_name = 'public-estate' if mode == 'prepare' else 'fixed-pilot-receiving'
    step_name = ('Reconcile public repositories and persist the proposal queue' if mode == 'prepare'
                 else 'Verify the fixed public pilot without publication')
    name = ('public-conflict-reconciliation' if mode == 'prepare' else 'fixed-pilot-receiving')
    _require(type(workflow) is dict and _id(workflow.get('id')) and workflow.get('path') == path
             and workflow.get('state') == 'active' and type(run) is dict, 'producer_identity')
    for key in ('repository', 'head_repository'):
        repository = run.get(key)
        _require(type(repository) is dict and type(repository.get('id')) is int
                 and repository['id'] == CENTRAL_ID and repository.get('full_name') == CENTRAL
                 and repository.get('private') is False, 'producer_identity')
    _require(all(_id(run.get(key)) for key in ('id', 'run_attempt', 'workflow_id'))
             and run['id'] == run_id and run['run_attempt'] == 1
             and run['workflow_id'] == workflow['id'] and run.get('path') == path
             and _hex(run.get('head_sha'), 40) and run.get('head_branch') == 'main'
             and run.get('status') == 'completed' and run.get('conclusion') in ('success', 'failure')
             and run.get('event') in (('push', 'schedule', 'workflow_dispatch') if mode == 'prepare'
                                      else ('workflow_dispatch',)), 'producer_identity')
    _require(type(jobs) is dict and type(jobs.get('jobs')) is list
             and type(jobs.get('total_count')) is int
             and 0 < jobs['total_count'] == len(jobs['jobs']) <= 100
             and all(type(job) is dict and _id(job.get('id')) for job in jobs['jobs'])
             and len({job['id'] for job in jobs['jobs']}) == len(jobs['jobs']), 'producer_jobs')
    selected = [job for job in jobs['jobs'] if job.get('name') == job_name]
    _require(len(selected) == 1, 'producer_jobs')
    job = selected[0]
    _require(type(job.get('run_id')) is int and job['run_id'] == run_id
             and type(job.get('run_attempt')) is int and job['run_attempt'] == 1
             and job.get('head_sha') == run['head_sha'] and job.get('status') == 'completed'
             and job.get('conclusion') == 'success' and type(job.get('steps')) is list,
             'producer_jobs')
    steps = [step for step in job['steps'] if type(step) is dict and step.get('name') == step_name]
    _require(len(steps) == 1 and steps[0].get('status') == 'completed'
             and steps[0].get('conclusion') == 'success', 'producer_step_not_executed')
    _require(type(artifact) is dict and type(artifact.get('id')) is int and artifact['id'] == artifact_id
             and artifact.get('name') == f'{name}-{run_id}-1' and artifact.get('expired') is False
             and type(artifact.get('size_in_bytes')) is int
             and 0 < artifact['size_in_bytes'] <= MAX_ARCHIVE
             and artifact.get('digest') == 'sha256:' + sha256, 'artifact_identity')
    binding = artifact.get('workflow_run')
    _require(type(binding) is dict and all(type(binding.get(key)) is int
                 for key in ('id', 'repository_id', 'head_repository_id'))
             and binding['id'] == run_id and binding['repository_id'] == binding['head_repository_id'] == CENTRAL_ID
             and binding.get('head_sha') == run['head_sha'] and binding.get('head_branch') == 'main',
             'artifact_identity')


def _members(raw, required):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            _require(0 < len(entries) <= 128 and len(names) == len(set(names))
                     and sum(entry.file_size for entry in entries) <= MAX_EXPANDED, 'archive_members')
            for entry in entries:
                name, mode = entry.filename, entry.external_attr >> 16
                path = PurePosixPath(name)
                _require(0 < len(name) <= 512 and not path.is_absolute() and '\\' not in name
                         and all(part not in ('', '.', '..') for part in name.rstrip('/').split('/'))
                         and not entry.flag_bits & 1 and not stat.S_ISLNK(mode)
                         and stat.S_IFMT(mode) in (0, stat.S_IFREG, stat.S_IFDIR), 'archive_members')
            _require(set(required) <= set(names), 'archive_members')
            _require(archive.testzip() is None, 'archive_integrity')
            result = {}
            for name, limit in required.items():
                entry = archive.getinfo(name)
                _require(not entry.is_dir() and 0 < entry.file_size <= limit, 'archive_member_budget')
                with archive.open(entry) as stream:
                    data = stream.read(limit + 1)
                _require(len(data) == entry.file_size <= limit, 'archive_member_budget')
                result[name] = data
            return result
    except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError):
        raise PilotError('archive_invalid') from None


def read_artifact(get, download, *, mode, run_id, artifact_id, sha256, output):
    _require(mode in ('prepare', 'stale') and _id(run_id) and _id(artifact_id)
             and _hex(sha256, 64), 'artifact_request')
    prefix = 'repos/' + CENTRAL + '/actions'
    workflow = ESTATE_WORKFLOW if mode == 'prepare' else WORKFLOW
    workflow = get(prefix + '/workflows/' + workflow.rsplit('/', 1)[1], {})
    run_path = prefix + '/runs/' + str(run_id)
    jobs_path = run_path + '/attempts/1/jobs'
    artifact_path = prefix + '/artifacts/' + str(artifact_id)

    def metadata():
        return {'workflow': workflow, 'run': get(run_path, {}),
                'jobs': get(jobs_path, {'per_page': 100, 'page': 1}),
                'artifact': get(artifact_path, {})}

    before = metadata()
    _producer(before, mode=mode, run_id=run_id, artifact_id=artifact_id, sha256=sha256)
    _write(output, 'provider-before.json', canonical(before))
    raw = download(artifact_path + '/zip', MAX_ARCHIVE)
    _require(type(raw) is bytes and len(raw) <= MAX_ARCHIVE, 'archive_budget')
    _write(output, 'input-original.zip', raw)
    _require(len(raw) == before['artifact']['size_in_bytes'] and _sha(raw) == sha256, 'archive_identity')
    after = metadata()
    _producer(after, mode=mode, run_id=run_id, artifact_id=artifact_id, sha256=sha256)
    _require(canonical(after) == canonical(before), 'producer_changed')
    _write(output, 'provider-metadata.json', canonical(dict(
        before, reread_sha256=digest(after), producer_attestation_verified=False)))
    required = ({'agent-handoffs.json': MAX_METADATA, 'summary.json': MAX_METADATA} if mode == 'prepare'
                else {'witness.json': MAX_METADATA, 'expected/manifest.json': 16384,
                      'expected/proposal.json': 16384, 'expected/candidate.bundle': 1024 * 1024})
    return _members(raw, required)


def freeze_verifier(api, output, phase):
    """Fetch only independently pinned received code, before candidate reads."""
    _require(phase in ('initial', 'advanced'), 'fixture_phase')
    directory = output / 'received-source'
    directory.mkdir(mode=0o700)
    (directory / 'scripts').mkdir(mode=0o700)
    for path, identity in SOURCE_CLOSURE.items():
        value = api.request('GET', '/repos/' + PILOT + '/git/blobs/' + identity['blob_sha'])
        _require(type(value) is dict and value.get('sha') == identity['blob_sha']
                 and type(value.get('size')) is int and value['size'] == identity['bytes']
                 and value.get('encoding') == 'base64' and type(value.get('content')) is str
                 and len(value['content']) <= 90000, 'received_source_identity')
        try:
            raw = base64.b64decode(value['content'].replace('\n', ''), validate=True)
        except ValueError:
            raise PilotError('received_source_identity') from None
        _require(len(raw) == identity['bytes'] <= 65536 and _sha(raw) == identity['sha256'],
                 'received_source_identity')
        _write(directory, path, raw)
    # All three dependencies have fixed received identities before this import.
    spec = importlib.util.spec_from_file_location(
        'fixed_pilot_received_checker', directory / 'scripts/check_route_boarding.py')
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    expected = INPUTS['expected']
    expected_boarding = {'route': 'Aurora', 'boarded_passengers': ['fiction-Aster', 'fiction-B', 'fiction-Cedar'],
                         'boarded_count': 3, 'remaining_seats': 3}
    unrelated = {'routes/aurora-window.txt': INPUTS['base-window'],
                 'routes/aurora-notice.txt': INPUTS['head-notice' if phase == 'initial' else 'head-notice-advanced']}

    def verify(tree, inventory, read_blob):
        checks = checker.verify_candidate(tree, inventory, read_blob)
        raw = read_blob(INPUT_PATH)
        try:
            checks['authored-aurora-merge-intent'] = raw == expected and checker.BOARDING.board(raw) == expected_boarding
        except checker.FixtureError:
            checks['authored-aurora-merge-intent'] = False
        checks['authored-aurora-unrelated-bytes'] = all(read_blob(path) == value for path, value in unrelated.items())
        return checks

    return verify


def source_scope(api, snapshot):
    _public_snapshot(snapshot)
    _require(snapshot['repository'] == PILOT and snapshot['repository_id'] == PILOT_ID
             and snapshot['head_repository_id'] == PILOT_ID and snapshot['number'] == PILOT_PR
             and snapshot['base_ref'] == 'main', 'fixed_pilot_scope')
    _require(set(TREE_CONTRACT) == {'ancestor_sha', 'initial', 'advanced', 'base',
                                  'candidate_initial', 'candidate_advanced'}, 'source_contract_pending')
    pr = api.request('GET', '/repos/' + PILOT + '/pulls/' + str(PILOT_PR))
    _require(type(pr) is dict and type(pr.get('number')) is int and pr['number'] == PILOT_PR
             and pr.get('state') == 'open' and pr.get('draft') is False
             and pr.get('title') == 'Fictional Aurora manifest with 3 passengers'
             and type(pr.get('user')) is dict and pr['user'].get('login') == 'edithatogo', 'fixed_pilot_pr')
    for side, revision, branch in (('head', snapshot['head_sha'], HEAD_BRANCH),
                                    ('base', snapshot['pr_base_sha'], 'main')):
        value = pr.get(side)
        repository = value.get('repo') if type(value) is dict else None
        _require(type(value) is dict and value.get('sha') == revision and value.get('ref') == branch
                 and type(repository) is dict and type(repository.get('id')) is int
                 and repository['id'] == PILOT_ID and repository.get('full_name') == PILOT
                 and repository.get('private') is False, 'fixed_pilot_pr')
    trees = {}
    for side in ('head', 'base'):
        revision = snapshot[side + '_sha']
        value = api.request('GET', '/repos/' + PILOT + '/git/commits/' + revision)
        _require(type(value) is dict and value.get('sha') == revision and type(value.get('tree')) is dict
                 and _hex(value['tree'].get('sha'), 40), 'pilot_source_identity')
        trees[side] = value['tree']['sha']
    _require(trees['base'] == TREE_CONTRACT['base'], 'pilot_source_identity')
    phases = [phase for phase in ('initial', 'advanced') if trees['head'] == TREE_CONTRACT[phase]]
    _require(len(phases) == 1, 'pilot_source_identity')
    return phases[0]


def _source_hashes():
    root = Path(__file__).resolve().parent
    return {name: _sha((root / name).read_bytes()) for name in SOURCE_FILES}


def _fresh(api, snapshot):
    current = observe(api, snapshot)
    source_scope(api, current)
    return current


def _receive(output, snapshot, policy, queue, proposal, verifier, phase, reader):
    from merge_conflict_receiving import AUTHORITY_FLAGS
    identity = digest({'oracle': ORACLE_SHA256, 'sources': SOURCE_CLOSURE, 'phase': phase})
    result = receive_candidate(retention_directory=output,
        expected_manifest_sha256=proposal['retained_manifest_sha256'], snapshot=snapshot,
        policy_sha256=policy, queue_commit=queue, observe=lambda: _fresh(reader, snapshot),
        verifier=verifier, verifier_identity=identity, required_checks=CHECKS)
    _require(all(result.get(flag) is False for flag in AUTHORITY_FLAGS), 'receiver_authority')
    return result


def _prepare(reader, members, output, report):
    from merge_conflict_github import decode
    from merge_conflict_proposal import AUTHORITY_FLAGS
    envelope, summary = (decode(members[name]) for name in ('agent-handoffs.json', 'summary.json'))
    _require(type(envelope) is dict and type(envelope.get('items')) is list and type(summary) is dict
             and summary.get('scope') == 'public_owner' and summary.get('queue_status') == 'persisted'
             and summary.get('queue_commit') == envelope.get('queue_commit')
             and summary.get('agent_handoffs') == envelope
             and all(summary.get(flag) is False for flag in ('model_execution', 'write_authorized', 'merge_authorized')),
             'persisted_handoff_required')
    selected = [row for row in envelope['items'] if type(row) is dict
                and type(row.get('snapshot')) is dict
                and row['snapshot'].get('repository_id') == PILOT_ID
                and row['snapshot'].get('number') == PILOT_PR]
    _require(len(selected) == 1, 'fixed_pilot_handoff_required')
    snapshot = selected[0]['snapshot']
    phase = source_scope(reader, snapshot)
    before = _fresh(reader, snapshot)
    policy = source_identity()
    queue = QueueStore(reader, CENTRAL)
    state = queue.load()
    _require(queue.head == envelope.get('queue_commit'), 'current_queue_required')
    check_public_handoff_inputs(envelope=envelope, state=state, expected_queue_commit=queue.head,
        expected_policy_sha256=policy, expected_operation_key=operation_key(snapshot, policy),
        expected_repository_id=PILOT_ID, fresh_snapshot=before)
    _write(output, 'queue-before.json', canonical(state))
    report.update(snapshot=snapshot, phase=phase, policy_sha256=policy, queue_commit=queue.head,
                  state_sha256=digest(state), admission_holds=list(HOLDS), queue_checked=True,
                  queue_unchanged=False, candidates={})
    verifier = freeze_verifier(reader, output, phase)
    for variant in ('expected', 'wrong-base-edit'):
        directory = output / variant
        directory.mkdir(mode=0o700)
        callback = fixture_proposal(variant)

        def authored(request):
            report['authored_callback_calls'] += 1
            return callback(request)

        proposal = propose_public_handoff(reader, envelope=envelope, expected_queue_commit=queue.head,
            expected_policy_sha256=policy, expected_operation_key=operation_key(snapshot, policy),
            expected_repository_id=PILOT_ID, propose=authored, retention_directory=directory)
        report['candidates'][variant] = {'proposal': proposal}
        _require(proposal.get('status') == 'proposal_prepared' and proposal.get('candidate_retained') is True
                 and type(proposal.get('proposal_calls')) is int and proposal['proposal_calls'] == 1
                 and all(proposal.get(flag) is False for flag in AUTHORITY_FLAGS), 'proposal_contract')
        manifest = decode((directory / 'manifest.json').read_bytes())
        _require(manifest['ancestor_sha'] == TREE_CONTRACT['ancestor_sha'], 'pilot_ancestor_identity')
        received = _receive(directory, snapshot, policy, queue.head, proposal, verifier, phase, reader)
        report['candidates'][variant]['receiving'] = received
        _write(output, variant + '-receiving.json', canonical(received))
        if variant == 'expected':
            _require(received.get('status') == 'verified_snapshot'
                     and received.get('candidate_tree_sha') == TREE_CONTRACT['candidate_' + phase]
                     and received.get('checks') == dict.fromkeys(CHECKS, True), 'positive_receiving_failed')
        else:
            _require(received.get('status') == 'hold' and received.get('reason') == 'behavioral_check_failed'
                     and received.get('structural_verification_passed') is True
                     and received.get('checks') == dict(zip(CHECKS, (True, False, True))),
                     'negative_receiving_failed')
    after = _fresh(reader, snapshot)
    current = QueueStore(reader, CENTRAL)
    final_state = current.load()
    _write(output, 'queue-after.json', canonical(final_state))
    _require(current.head == queue.head and digest(final_state) == digest(state), 'queue_changed')
    _require(digest(before) == digest(after) == digest(snapshot), 'pilot_observation_changed')
    report.update(status='witness_verified', reason=None, queue_unchanged=True,
                  supervisor_freshness_bracket_matched=True)


def _stale(reader, members, output, report):
    from merge_conflict_github import decode
    prior = decode(members['witness.json'])
    metadata = decode((output / 'provider-metadata.json').read_bytes())
    _require(type(prior) is dict and type(prior.get('schema_version')) is int
             and prior['schema_version'] == 1 and prior.get('scope') == 'fixed_public_pilot_receiving'
             and prior.get('mode') == 'prepare'
             and prior.get('status') == 'witness_verified' and prior.get('phase') == 'initial'
             and prior.get('callback_accounting_complete') is True
             and type(prior.get('authored_callback_calls')) is int and prior['authored_callback_calls'] == 2
             and all(prior.get(flag) is False for flag in AUTHORITY)
             and prior.get('source_sha256') == _source_hashes()
             and prior.get('policy_sha256') == source_identity()
             and prior.get('context', {}).get('source_revision') == metadata['run']['head_sha']
             and prior.get('context', {}).get('run_id') == metadata['run']['id']
             and prior.get('context', {}).get('run_attempt') == 1
             and metadata['run']['head_sha'] == report['context']['source_revision']
             and prior['context'].get('source_tree') == report['context']['source_tree'], 'prior_witness_binding')
    snapshot = prior['snapshot']
    _public_snapshot(snapshot)
    _require(snapshot['repository'] == PILOT and snapshot['repository_id'] == PILOT_ID
             and snapshot['head_repository_id'] == PILOT_ID and snapshot['number'] == PILOT_PR
             and snapshot['base_ref'] == 'main', 'fixed_pilot_scope')
    before = _fresh(reader, snapshot)
    _require(source_scope(reader, before) == 'advanced' and before['head_sha'] != snapshot['head_sha']
             and before['base_sha'] == snapshot['base_sha'], 'changed_head_required')
    _write(output, 'prior-witness.json', members['witness.json'])
    directory = output / 'expected'
    directory.mkdir(mode=0o700)
    for name in ('manifest.json', 'proposal.json', 'candidate.bundle'):
        _write(directory, name, members['expected/' + name])
    verifier = freeze_verifier(reader, output, 'initial')
    proposal = prior['candidates']['expected']['proposal']
    received = _receive(directory, snapshot, prior['policy_sha256'], prior['queue_commit'],
                        proposal, verifier, 'initial', reader)
    report.update(snapshot=snapshot, phase='initial', current_snapshot=before, receiving=received,
                  prior_witness_sha256=_sha(members['witness.json']), admission_holds=list(HOLDS))
    _write(output, 'expected-receiving.json', canonical(received))
    _require(received.get('status') == 'superseded' and received.get('reason') == 'source_superseded',
             'stale_receiving_failed')
    after = _fresh(reader, snapshot)
    _require(digest(before) == digest(after), 'pilot_observation_changed')
    report.update(status='stale_source_witnessed', reason=None, supervisor_freshness_bracket_matched=True)


def run_witness(api, get, download, *, mode, run_id, artifact_id, sha256, output, context):
    output = Path(output).absolute()
    _require(output.resolve(strict=True) == output and output.is_dir()
             and output.stat().st_uid == os.getuid() and not output.stat().st_mode & 0o077
             and not any(output.iterdir()), 'unsafe_output_directory')
    report = dict(schema_version=1, scope='fixed_public_pilot_receiving', mode=mode, context=context,
                  status='held', reason=None, oracle_sha256=ORACLE_SHA256,
                  checker_revision=CHECKER_REVISION, checker_sources=SOURCE_CLOSURE,
                  input_run_id=run_id, input_artifact_id=artifact_id, input_artifact_sha256=sha256,
                  authored_callback_calls=0, callback_accounting_complete=True, queue_checked=False, artifact_metadata_requests=0,
                  artifact_download_requests=0, python_version=sys.version.split()[0],
                  supervisor_freshness_bracket_matched=False, **dict.fromkeys(AUTHORITY, False))
    _write(output, 'request.json', canonical(report))
    reader = ReadOnlyAPI(api)
    started = time.monotonic()
    def metadata(path, query):
        report['artifact_metadata_requests'] += 1
        return get(path, query)
    def original(path, limit):
        report['artifact_download_requests'] += 1
        return download(path, limit)
    try:
        _require(mode in ('prepare', 'stale'), 'witness_mode')
        report['source_sha256'] = _source_hashes()
        members = read_artifact(metadata, original, mode=mode, run_id=run_id, artifact_id=artifact_id,
                                sha256=sha256, output=output)
        (_prepare if mode == 'prepare' else _stale)(reader, members, output, report)
    except (PilotError, HandoffError, ControllerError) as error:
        report.update(status='held', reason=str(error))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        report.update(status='held', reason='witness_unavailable')
    finally:
        report.update(elapsed_seconds=round(time.monotonic() - started, 6),
                      controller_api_requests=getattr(api, 'calls', None),
                      successful_api_response_receipts=len(reader.trace), observations=len(reader.observations))
        _write(output, 'api-observations.json', canonical({'requests': reader.trace, 'snapshots': reader.observations}))
        _write(output, 'witness.json', canonical(report))
    return report


def _native_checkout():
    from bounded_process import run_bounded
    root = Path(__file__).resolve().parents[1]
    environment = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LANG': 'C.UTF-8',
                   'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                   'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_TERMINAL_PROMPT': '0'}
    paths = ['scripts/' + name for name in SOURCE_FILES] + [WORKFLOW]
    def git(*args):
        return run_bounded(['git', '-c', 'core.hooksPath=' + os.devnull, *args],
                           cwd=root, env=environment, limit=8192, timeout=10)
    git('ls-files', '--error-unmatch', '--', *paths)
    git('diff', '--quiet', '--no-ext-diff', '--no-textconv', 'HEAD', '--', 'scripts', WORKFLOW)
    values = git('rev-parse', 'HEAD', 'HEAD^{tree}').decode('ascii').splitlines()
    _require(len(values) == 2, 'source_checkout')
    return values


def main(argv=None):
    from inventory_coverage import gh_get, gh_read
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('mode', 'run-id', 'artifact-id', 'sha256'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--output-directory', required=True, type=Path)
    args = parser.parse_args(argv)
    output = args.output_directory.absolute()
    trusted = False
    witness_started = False
    try:
        _require(output.parent.resolve(strict=True) == output.parent and not output.exists(),
                 'unsafe_output_directory')
        output.mkdir(mode=0o700)
        trusted = True
        _require(all(re.fullmatch(r'[1-9][0-9]{0,18}', value) is not None
                     for value in (args.run_id, args.artifact_id)) and _hex(args.sha256, 64), 'artifact_request')
        context = execution_context(os.environ, *_native_checkout())
        token = os.environ.get('GH_TOKEN', '')
        _require(bool(token), 'read_credential_required')
        api = API(token)
        api.deadline = min(api.deadline, time.monotonic() + 480)
        witness_started = True
        report = run_witness(api, gh_get, lambda path, limit: gh_read(path, {}, limit, timeout=30),
            mode=args.mode, run_id=int(args.run_id), artifact_id=int(args.artifact_id),
            sha256=args.sha256, output=output, context=context)
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as error:
        report = dict(schema_version=1, scope='fixed_public_pilot_receiving', status='held',
                      reason=str(error) if isinstance(error, PilotError) else 'witness_unavailable',
                      authored_callback_calls=None if witness_started else 0,
                      callback_accounting_complete=not witness_started,
                      **dict.fromkeys(AUTHORITY, False))
        if trusted:
            name = 'seal-failure.json' if (output / 'witness.json').exists() else 'witness.json'
            _write(output, name, canonical(report))
    print(json.dumps({'status': report['status'], 'reason': report['reason'],
                      'authored_callback_calls': report['authored_callback_calls'],
                      'callback_accounting_complete': report['callback_accounting_complete'],
                      **dict.fromkeys(AUTHORITY, False)}, sort_keys=True))
    return 0 if report['status'] in ('witness_verified', 'stale_source_witnessed') else 2


if __name__ == '__main__':
    raise SystemExit(main())
