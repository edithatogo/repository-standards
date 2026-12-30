"""Native integration; image replies and commissioning are synthetic fixtures.

These tests neither admit a model nor qualify an image or a private store.
"""
import base64
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import maintenance_capabilities as mc
import maintenance_state as state
import merge_conflict_hosted as hosted
import merge_conflict_proposal as proposal
import merge_conflict_retained_inputs as replay
from merge_conflict_controller import digest
from merge_conflict_github import TransportError
from model_role_admission import DIGESTS
from test_maintenance_state import Git, NOW
import test_merge_conflict_github as github_fixture
import test_merge_conflict_proposal as native_fixture


class EvidenceGit(Git):
    """Existing private journal fake, plus immutable evidence objects."""
    def _request(self, method, path, body):
        short = path.removeprefix(self.prefix)
        if method == 'GET' and short.startswith('/git/matching-refs/'):
            prefix = 'refs/' + short.removeprefix('/git/matching-refs/')
            return [{'ref': k, 'object': {'type': 'commit', 'sha': v}}
                    for k, v in self.tags.items() if k.startswith(prefix)]
        if method == 'GET' and short.startswith('/git/ref/tags/'):
            ref = 'refs/' + short.removeprefix('/git/ref/')
            if ref not in self.tags:
                raise TransportError('api_unavailable', 404)
            return {'ref': ref, 'object': {'type': 'commit', 'sha': self.tags[ref]}}
        if method == 'POST' and short == '/git/blobs':
            raw = base64.b64decode(body['content'], validate=True)
            sha = state.oid('blob', raw)
            self.blobs[sha] = {'sha': sha, 'size': len(raw), 'encoding': 'base64',
                               'content': body['content']}
            return {'sha': sha}
        if method == 'POST' and short == '/git/trees' and 'sha' in body['tree'][0]:
            entry, = body['tree']
            raw = b'100644 ' + entry['path'].encode() + b'\0' + bytes.fromhex(entry['sha'])
            sha = state.oid('tree', raw)
            self.trees[sha] = {'sha': sha, 'truncated': False, 'tree': [deepcopy(entry)]}
            return {'sha': sha}
        return super()._request(method, path, body)


class HostedTests(unittest.TestCase):
    def setUp(self):
        self.producer = native_fixture.ProposalAdapterTests()
        self.producer.setUp()
        self.addCleanup(self.producer.doCleanups)
        self.producer.build()
        self.git = EvidenceGit(target=self.producer.snapshot['repository_id'])
        self.images = {'coding': 'ghcr.io/edithatogo/coding@sha256:' + '1' * 64,
                       'check': 'ghcr.io/edithatogo/check@sha256:' + '2' * 64}
        self.task = {
            'schema_version': 1, 'task': 'semantic_conflict',
            'repository': self.producer.snapshot['repository'],
            'repository_id': self.producer.snapshot['repository_id'],
            'base_ref': 'main',
            'policy_sha256': self.producer.policy,
            'model': {'role': 'coding', 'model_id': 'fixture/coding', 'revision': 'b' * 40,
                      **dict.fromkeys(DIGESTS, 'c' * 64)},
            'images': self.images, 'seconds': 30, 'max_calls': 4,
            'model_bytes': 1024, 'peak_memory_bytes': 2048,
            'checks': ['preserve_sides', 'combined_value'], 'gates': sorted(hosted.GATES),
            'evidence': {'producer_repository': 'edithatogo/repository-standards',
                         'producer_repository_id': 1318044577,
                         'producer_revision': 'e' * 40, 'producer_run_id': 10,
                         'producer_run_attempt': 1, 'artifact_id': 20,
                         'archive_sha256': 'a' * 64,
                         'admission_receipt_sha256': 'd' * 64,
                         'runtime_receipt_sha256': 'c' * 64,
                         'resource_receipt_sha256': 'c' * 64,
                         'verifier_receipt_sha256': 'f' * 64,
                         'retention_receipt_sha256': 'a' * 64},
            'retention': {'repository': self.git.repo, 'repository_id': 53,
                          'namespace': hosted.NAMESPACE,
                          'maximum_bytes': hosted.MAX_RETAINED_BYTES},
        }
        self.task['runtime_sha256'] = hosted.runtime_binding(self.task)
        self.pointer = {'revision': 'd' * 40, 'path': 'conductor/qualification/conflicts.json',
                        'blob_sha': '', 'sha256': ''}
        self.record = {'state_repository': self.git.repo,
                       'conflicts': {str(self.git.target): self.pointer}}
        self.repin()
        self.verifications = 0
        self.invocations = []
        self.reply = {'replacement': '{"value":3}\n'}
        self.cleanup_failure = False
        self.raw_reply = None
        self.session = SimpleNamespace(
            role='agent', record=self.record, store_id=53, checkout='f' * 40,
            reader=SimpleNamespace(_token='fixture-read-token'),
            targets=[{'repository_id': self.git.target, 'repository': self.task['repository'],
                      'branch': 'main', 'enabled': True}], verify=self.verify, get=self.get,
            ledger=self.ledger, api=self.api,
            now=lambda: int(datetime.fromisoformat(NOW.replace('Z', '+00:00')).timestamp()))
        self.session.config = {'targets': deepcopy(self.session.targets)}

    def repin(self):
        self.qualification = mc.canonical(self.task)
        self.pointer.update(blob_sha=state.oid('blob', self.qualification),
                            sha256=hashlib.sha256(self.qualification).hexdigest())

    def verify(self):
        self.verifications += 1

    def get(self, path):
        root = '/repos/edithatogo/repository-standards'
        if path == root + '/compare/' + self.pointer['revision'] + '...' + self.session.checkout:
            return {'status': 'ahead', 'merge_base_commit': {'sha': self.pointer['revision']}}
        if path == root + '/git/commits/' + self.pointer['revision']:
            return {'sha': self.pointer['revision'], 'tree': {'sha': 'a' * 40}}
        if path == root + '/git/trees/' + 'a' * 40 + '?recursive=1':
            rows = [{'path': p, 'mode': '100644', 'type': 'blob',
                     'sha': state.oid('blob', (mc.ROOT / p).read_bytes())} for p in hosted.SOURCES]
            rows.append({'path': self.pointer['path'], 'mode': '100644', 'type': 'blob',
                         'sha': self.pointer['blob_sha']})
            return {'sha': 'a' * 40, 'truncated': False, 'tree': rows}
        if path == root + '/git/blobs/' + self.pointer['blob_sha']:
            return {'sha': self.pointer['blob_sha'], 'encoding': 'base64',
                    'content': base64.b64encode(self.qualification).decode(),
                    'size': len(self.qualification)}
        raise AssertionError('unexpected qualification read')

    @contextmanager
    def ledger(self, target):
        self.assertEqual(target, self.git.target)
        yield state.Hosted(self.git.store())

    @contextmanager
    def api(self, role, repository_id):
        self.assertEqual((role, repository_id), ('state', 53))
        yield self.git

    def prepare(self, api, snapshot, directory):
        raw = self.producer.fixture.output.read_bytes()
        name = digest({'repo': snapshot['repository_id'], 'pr': snapshot['number'],
                       'head': snapshot['head_sha'], 'base': snapshot['base_sha']}) + '.json'
        (directory / name).write_bytes(raw)
        return json.loads(raw)

    def invoke(self, image, payload, output, seconds):
        current, _ = state.Hosted(self.git.store()).reservation()
        self.assertEqual(current['state'], 'conflict_consumed')
        request = json.loads(payload)
        self.invocations.append(request)
        self.assertNotIn('token', payload.decode())
        if request['role'] == 'semantic_conflict':
            self.assertEqual(image, self.images['coding'])
            self.assertEqual(request['input']['path'], self.producer.path)
            self.assertEqual(request['input']['inputs'],
                             {'ancestor': '{"value":0}\n', 'head': '{"value":1}\n',
                              'base': '{"value":2}\n'})
            raw = self.raw_reply if self.raw_reply is not None else mc.canonical(self.reply)
        else:
            self.assertEqual(image, self.images['check'])
            self.assertEqual(request['role'], 'semantic_conflict_check')
            files = request['files']
            raw = mc.canonical({'checks': {
                'preserve_sides': files['left.txt']['text'] == 'new left\n'
                                  and files['right.txt']['text'] == 'new right\n',
                'combined_value': json.loads(files[self.producer.path]['text']) == {'value': 3}}})
        target = output / 'process.log'
        target.write_bytes(raw)
        target.chmod(0o600)
        if self.cleanup_failure:
            raise ValueError('container_cleanup_unverified')
        return {'status': 'passed', 'output_sha256': hashlib.sha256(raw).hexdigest(),
                'returncode': 0, 'timed_out': False, 'output_limited': False}

    def run_supervisor(self, *, stale=False):
        queue = github_fixture.QueueTests().load_responses(state=self.producer.state)
        observation = deepcopy(self.producer.observation)
        if stale:
            observation['repository']['pullRequest']['isDraft'] = True
        responses = (queue + queue + [observation] + queue + [observation]
                     + queue + [observation] + queue + [observation] + [observation] * 2)
        api = github_fixture.FakeAPI(responses)
        api.token = 'fixture-read-only'
        with patch.object(hosted, '_reader', return_value=api), \
                patch.object(hosted, '_authenticate', return_value={
                    'original.zip': b'fixture-original', 'verification.json': b'{"fixture_only":true}'}), \
                patch.object(replay, 'prepare', side_effect=self.prepare), \
                patch.object(proposal, 'acquire', side_effect=self.producer.acquire), \
                patch.object(hosted.isolation, 'stage') as stage, \
                patch.object(hosted.isolation, 'isolated', side_effect=self.invoke):
            result = hosted.scheduled_residual(self.session)
        return result, stage

    def archives(self):
        results = []
        for ref, commit in self.git.tags.items():
            if not ref.startswith('refs/tags/' + hosted.NAMESPACE + '/'):
                continue
            tree = self.git.trees[self.git.commits[commit]['tree']['sha']]['tree']
            raw = base64.b64decode(self.git.blobs[tree[0]['sha']]['content'])
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                results.append({p: archive.read(p) for p in archive.namelist()})
        return results

    def test_absent_configuration_is_clean_noop(self):
        del self.record['conflicts']
        with patch.object(hosted, '_reader') as reader:
            self.assertIs(hosted.scheduled_residual(self.session), False)
        reader.assert_not_called()

    def test_native_execution_consumes_before_each_image_and_retains_original_identity(self):
        original = state.Hosted.conflict

        def transition(database, arguments):
            if arguments['state'] == 'conflict_finished' and arguments['outcome'] == 'completed':
                retained, = self.archives()
                self.assertIn('candidate/candidate.bundle', retained)
                self.assertEqual(json.loads(retained['receiving.json'])['status'], 'verified_snapshot')
                self.assertIn('runtime/2/invocation.json', retained)
            return original(database, arguments)

        with patch.object(state.Hosted, 'conflict', new=transition):
            result, stage = self.run_supervisor()
        self.assertIs(result, True)
        self.assertEqual(stage.call_count, 2)
        self.assertEqual([r['role'] for r in self.invocations],
                         ['semantic_conflict', 'semantic_conflict_check'])
        record, _ = state.Hosted(self.git.store()).reservation()
        self.assertEqual((record['state'], record['outcome']), ('conflict_finished', 'completed'))
        retained = self.archives()
        self.assertEqual(len(retained), 2)
        self.assertTrue(any('candidate/candidate.bundle' in r for r in retained))
        terminal, = [r for r in retained if 'evidence/execution.json' in r]
        self.assertEqual(json.loads(terminal['qualification.json']), self.task)
        self.assertEqual(json.loads(terminal['qualification.json'])['evidence'], self.task['evidence'])
        self.assertEqual(hashlib.sha256(terminal['evidence/execution.json']).hexdigest(),
                         record['evidence_sha256'])

    def test_existing_claim_cannot_repeat_inference(self):
        self.run_supervisor()
        first = len(self.invocations)
        result, stage = self.run_supervisor()
        self.assertIs(result, True)
        self.assertEqual(len(self.invocations), first)
        stage.assert_not_called()

    def test_malformed_or_incomplete_qualification_fails_before_claim(self):
        for field in ('model', 'evidence', 'images', 'retention', 'checks'):
            task = deepcopy(self.task)
            del self.task[field]
            self.repin()
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_supervisor()
            self.task = task
            self.repin()
        self.assertEqual(state.Hosted(self.git.store()).reservation()[0], None)
        self.assertFalse(self.invocations)

    def test_large_model_cannot_enter_existing_four_gib_sandbox(self):
        self.task['model_bytes'] = 6 * 1024 ** 3
        self.task['peak_memory_bytes'] = 7 * 1024 ** 3
        self.repin()
        with self.assertRaises(ValueError):
            self.run_supervisor()
        self.assertFalse(self.invocations)

    def test_stale_observation_never_consumes_or_runs_model(self):
        with self.assertRaises(ValueError):
            self.run_supervisor(stale=True)
        self.assertEqual(state.Hosted(self.git.store()).reservation()[0], None)
        self.assertFalse(self.invocations)

    def test_null_and_bad_output_remain_failed_consumed_attempts(self):
        for raw in (b'{"replacement":null}', b'{"replacement":"{}","extra":1}',
                    b'{"replacement":"{}","replacement":"{}"}',
                    b'x' * (hosted.MAX_REPLY_BYTES + 1)):
            with self.subTest(size=len(raw)):
                self.git = EvidenceGit(target=self.producer.snapshot['repository_id'])
                self.raw_reply = raw
                self.invocations.clear()
                self.run_supervisor()
                record, _ = state.Hosted(self.git.store()).reservation()
                self.assertEqual((record['state'], record['outcome']), ('conflict_finished', 'failed'))
                self.assertEqual(len(self.invocations), 1)

    def test_cleanup_failure_never_becomes_success_or_retry(self):
        self.cleanup_failure = True
        self.run_supervisor()
        record, _ = state.Hosted(self.git.store()).reservation()
        self.assertEqual((record['state'], record['outcome']), ('conflict_finished', 'failed'))
        self.run_supervisor()
        self.assertEqual(len(self.invocations), 1)

    def test_mixed_conflicts_invoke_coding_only_for_semantic_path(self):
        path = 'src/automatic.json'
        self.producer.original[path] = b'{"a":0,"b":0}\n'
        self.producer.head_files[path] = b'{"a":1,"b":0}\n'
        self.producer.base_files[path] = b'{"a":0,"b":2}\n'
        self.producer.fixture.output.unlink()
        self.producer.build()
        self.run_supervisor()
        coding = [r for r in self.invocations if r['role'] == 'semantic_conflict']
        self.assertEqual([r['input']['path'] for r in coding], ['src/options.json'])
        self.assertEqual(json.loads(self.invocations[-1]['files'][path]['text']), {'a': 1, 'b': 2})

    def test_deterministic_candidate_does_not_use_agent_slot(self):
        path = self.producer.path
        self.producer.original[path] = b'{"a":0,"b":0}\n'
        self.producer.head_files[path] = b'{"a":1,"b":0}\n'
        self.producer.base_files[path] = b'{"a":0,"b":2}\n'
        self.producer.fixture.output.unlink()
        self.producer.build()
        result, stage = self.run_supervisor()
        self.assertIs(result, False)
        stage.assert_not_called()
        self.assertFalse(self.invocations)

    def test_fabricated_semantic_classification_cannot_override_hard_hold(self):
        path = '.github/workflows/untrusted.yml'
        self.producer.original[path] = b'a: 0\n'
        self.producer.head_files[path] = b'a: 1\n'
        self.producer.base_files[path] = b'a: 2\n'
        self.producer.fixture.output.unlink()
        self.producer.build(force_semantic=True)
        with self.assertRaises(ValueError):
            self.run_supervisor()
        self.assertFalse(self.invocations)
        self.assertIsNone(state.Hosted(self.git.store()).reservation()[0])

    def test_remote_retention_refusal_prevents_positive_terminal(self):
        original = hosted._retain

        def refuse_candidate(session, task, binding, directory, phase):
            if phase == 'candidate':
                raise ValueError('fixture_remote_readback_failure')
            return original(session, task, binding, directory, phase)

        with patch.object(hosted, '_retain', side_effect=refuse_candidate):
            self.run_supervisor()
        record, _ = state.Hosted(self.git.store()).reservation()
        self.assertEqual((record['state'], record['outcome']), ('conflict_finished', 'failed'))
        terminal, = self.archives()
        self.assertEqual(json.loads(terminal['evidence/execution.json'])['outcome'], 'failed')

    def test_wrong_branch_does_not_consume_an_attempt(self):
        self.task['base_ref'] = 'release'
        self.session.targets[0]['branch'] = 'release'
        self.session.config['targets'][0]['branch'] = 'release'
        self.repin()
        result, stage = self.run_supervisor()
        self.assertIs(result, False)
        stage.assert_not_called()
        self.assertIsNone(state.Hosted(self.git.store()).reservation()[0])

    def test_same_id_with_repository_name_drift_is_not_replayed(self):
        row, = self.producer.state['items'].values()
        row['snapshot']['repository'] = 'edithatogo/renamed-project'
        with patch.object(hosted.retained, 'reacquire_public_handoff') as replay_call:
            result, stage = self.run_supervisor()
        self.assertIs(result, False)
        replay_call.assert_not_called()
        stage.assert_not_called()

    def test_commission_outside_current_wave_does_not_block_active_target(self):
        for number in (101, 102, 103):
            self.session.config['targets'].append({'repository_id': number, 'repository': f'edithatogo/fixture{number}',
                                                   'branch': 'main', 'enabled': True})
            self.record['conflicts'][str(number)] = deepcopy(self.pointer)
        result, _ = self.run_supervisor()
        self.assertIs(result, True)
        self.assertEqual(len(self.invocations), 2)

    def test_unknown_or_malformed_out_of_wave_commission_is_refused(self):
        self.record['conflicts']['999'] = deepcopy(self.pointer)
        with self.assertRaises(ValueError):
            self.run_supervisor()
        self.session.config['targets'].append({'repository_id': 999, 'repository': 'edithatogo/fixture999',
                                               'branch': 'main', 'enabled': True})
        self.record['conflicts']['999']['sha256'] = None
        with self.assertRaises(ValueError):
            self.run_supervisor()
        self.assertFalse(self.invocations)

    def test_expiry_during_staging_prevents_container_start(self):
        def expire(image):
            self.session.verify = lambda: (_ for _ in ()).throw(ValueError('fixture_expiry'))

        def invoke_after_stage(image, payload, output, seconds):
            self.fail('expired commission started a container')

        invoke = hosted.Worker._invoke

        def boundary(worker, role, request):
            with patch.object(hosted.isolation, 'stage', side_effect=expire), \
                    patch.object(hosted.isolation, 'isolated', side_effect=invoke_after_stage):
                return invoke(worker, role, request)

        with patch.object(hosted.Worker, '_invoke', new=boundary), self.assertRaises(ValueError):
            self.run_supervisor()
        self.assertFalse(self.invocations)

    def test_wrong_input_digest_never_reaches_image(self):
        worker = hosted.Worker(self.session, self.task, self.producer.destination('direct-worker'))
        inputs = dict.fromkeys(('ancestor', 'head', 'base'), b'{}')
        request = {'path': 'src/options.json', 'inputs': inputs,
                   'input_sha256': dict.fromkeys(inputs, 'f' * 64),
                   'maximum_response_bytes': hosted.repair.MAX_BYTES}
        with patch.object(worker, '_invoke') as invoke, self.assertRaises(ValueError):
            worker.propose(request)
        invoke.assert_not_called()

    def test_archive_reauthentication_uses_only_trusted_child_credentials(self):
        original = b'fixture original archive'
        self.task['evidence']['archive_sha256'] = mc.digest(original)
        report = {key: value for key, value in self.task['evidence'].items()
                  if key.startswith('producer_') or key in ('artifact_id', 'archive_sha256')}
        report.update(scope='authenticated_conflict_development_archive', status='archive_authenticated',
                      reason=None, producer_attestation_verified=True, producer_run_verified=True,
                      native_job_conclusion='success', **dict.fromkeys(hosted.provenance.AUTHORITY, False))

        def authenticate_process(command, cwd, output, seconds, *, environment):
            self.assertEqual(command[1], str(mc.ROOT / 'scripts/conflict_coding_evidence.py'))
            self.assertEqual(environment['GH_TOKEN'], 'fixture-read-token')
            self.assertNotIn('fixture-read-token', command)
            self.assertFalse(any(key.startswith('F03_') for key in environment))
            destination = Path(command[command.index('--output-directory') + 1])
            hosted._write(destination / 'verification.json', mc.canonical(report))
            hosted._write(destination / 'original.zip', original)
            return {'status': 'passed'}

        with patch.object(hosted.isolation.runtime, '_process', side_effect=authenticate_process):
            result = hosted._authenticate(self.session, self.task)
            self.assertEqual(result['original.zip'], original)
            report['native_job_conclusion'] = 'failure'
            with self.assertRaises(ValueError):
                hosted._authenticate(self.session, self.task)
        self.assertFalse(self.invocations)


if __name__ == '__main__':
    unittest.main()
