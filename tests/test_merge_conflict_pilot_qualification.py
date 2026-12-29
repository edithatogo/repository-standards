"""Fixed public-pilot qualification; authored fixtures never establish admission."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import merge_conflict_pilot_qualification as pilot


def packed(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
    return stream.getvalue()


class PilotContractTests(unittest.TestCase):
    def request(self):
        inputs = {key: pilot.INPUTS[key] for key in ('ancestor', 'head', 'base')}
        return {'path': pilot.INPUT_PATH, 'inputs': inputs,
                'input_sha256': {key: hashlib.sha256(raw).hexdigest() for key, raw in inputs.items()},
                'maximum_response_bytes': 4096}

    def test_positive_and_wrong_three_passenger_callbacks_are_fixed(self):
        self.assertEqual(pilot.fixture_proposal('expected')(self.request()).encode(), pilot.INPUTS['expected'])
        wrong = pilot.fixture_proposal('wrong-base-edit')(self.request()).encode()
        self.assertEqual(wrong, pilot.INPUTS['head'])
        self.assertEqual(len(json.loads(wrong)['passengers']), 3)
        self.assertNotEqual(wrong, pilot.INPUTS['expected'])

    def test_unknown_path_source_digest_shape_or_budget_abstains(self):
        original = self.request()
        changes = [('path', 'fixtures/repair.json'), ('maximum_response_bytes', True),
                   ('maximum_response_bytes', 1), ('extra', 'not permitted')]
        variants = [dict(original, **{key: value}) for key, value in changes]
        item = deepcopy(original)
        item['inputs']['base'] += b' '
        variants.append(item)
        item = deepcopy(original)
        item['input_sha256']['head'] = '0' * 64
        variants.append(item)
        for request in variants:
            with self.subTest(request=request):
                self.assertIsNone(pilot.fixture_proposal('expected')(request))

    def test_invalid_variant_cannot_create_callback(self):
        with self.assertRaisesRegex(pilot.PilotError, '^fixture_variant$'):
            pilot.fixture_proposal('arbitrary-response')

    def test_reader_denies_writes_unrelated_repositories_and_queries(self):
        class Transport:
            token = 'do-not-export-this-token'
            def request(self, *args):
                raise AssertionError('must not reach transport')
            def graphql(self, *args):
                raise AssertionError('must not reach transport')
        reader = pilot.ReadOnlyAPI(Transport())
        self.assertEqual(reader.token, '')
        for method, path in [('PATCH', '/repos/' + pilot.CENTRAL + '/git/refs/heads/main'),
                             ('GET', '/repos/another/project'),
                             ('GET', '/repos/' + pilot.PILOT + '/pulls/1')]:
            with self.subTest(method=method, path=path), self.assertRaises(pilot.PilotError):
                reader.request(method, path)
        with self.assertRaises(pilot.PilotError):
            reader.graphql('mutation { arbitrary }', {})
        with self.assertRaises(pilot.PilotError):
            reader.graphql('query($owner:String!){repository(owner:$owner){id}}', {'owner': 'another'})


class OriginalArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.raw = packed({'agent-handoffs.json': b'{}', 'summary.json': b'{}'})
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        repository = {'id': pilot.CENTRAL_ID, 'full_name': pilot.CENTRAL, 'private': False}
        self.run = {'id': 71, 'run_attempt': 1, 'workflow_id': 72, 'path': pilot.ESTATE_WORKFLOW,
                    'repository': repository, 'head_repository': repository,
                    'head_sha': 'a' * 40, 'head_branch': 'main', 'event': 'workflow_dispatch',
                    'status': 'completed', 'conclusion': 'failure'}
        self.jobs = {'total_count': 1, 'jobs': [
            {'id': 73, 'run_id': 71, 'run_attempt': 1, 'head_sha': 'a' * 40,
             'name': 'public-estate', 'status': 'completed', 'conclusion': 'success',
             'steps': [{'name': 'Reconcile public repositories and persist the proposal queue',
                        'status': 'completed', 'conclusion': 'success'}]}]}
        self.artifact = {'id': 74, 'name': 'public-conflict-reconciliation-71-1',
                         'expired': False, 'size_in_bytes': len(self.raw), 'digest': 'sha256:' + self.sha256,
                         'workflow_run': {'id': 71, 'repository_id': pilot.CENTRAL_ID,
                                          'head_repository_id': pilot.CENTRAL_ID,
                                          'head_sha': 'a' * 40, 'head_branch': 'main'}}
        self.calls = []

    def get(self, path, query):
        self.calls.append(path)
        if path.endswith('/workflows/estate-merge-conflicts.yml'):
            return {'id': 72, 'path': pilot.ESTATE_WORKFLOW, 'state': 'active'}
        if path.endswith('/runs/71'):
            return deepcopy(self.run)
        if path.endswith('/attempts/1/jobs'):
            return deepcopy(self.jobs)
        if path.endswith('/artifacts/74'):
            return deepcopy(self.artifact)
        raise AssertionError(path)

    def read(self, raw=None):
        return pilot.read_artifact(self.get, lambda path, limit: self.raw if raw is None else raw,
                                   mode='prepare', run_id=71, artifact_id=74, sha256=self.sha256,
                                   output=self.root)

    def test_bound_original_and_public_job_survive_unrelated_run_failure(self):
        original = self.read()
        self.assertEqual(original['agent-handoffs.json'], b'{}')
        self.assertEqual((self.root / 'input-original.zip').read_bytes(), self.raw)
        metadata = json.loads((self.root / 'provider-metadata.json').read_bytes())
        self.assertEqual(metadata['artifact']['id'], 74)
        self.assertFalse(metadata['producer_attestation_verified'])

    def test_wrong_branch_attempt_or_job_never_accepts_archive(self):
        for key, value in [('head_branch', 'feature'), ('run_attempt', 2),
                           ('path', '.github/workflows/other.yml'), ('event', 'pull_request')]:
            original = deepcopy(self.run)
            self.run[key] = value
            with self.subTest(key=key), self.assertRaises(pilot.PilotError):
                self.read()
            self.run = original
        self.jobs['jobs'][0]['conclusion'] = 'skipped'
        with self.assertRaises(pilot.PilotError):
            self.read()

    def test_wrong_digest_is_retained_and_refused(self):
        with self.assertRaises(pilot.PilotError):
            self.read(b'changed')
        self.assertEqual((self.root / 'input-original.zip').read_bytes(), b'changed')

    def test_missing_member_is_refused(self):
        self.raw = packed({'agent-handoffs.json': b'{}'})
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.artifact.update(size_in_bytes=len(self.raw), digest='sha256:' + self.sha256)
        with self.assertRaises(pilot.PilotError):
            self.read()

    def test_archive_names_are_checked_without_extracting_them(self):
        raw = packed({'../outside': b'ignored', 'summary.json': b'{}', 'agent-handoffs.json': b'{}'})
        self.raw, self.sha256 = raw, hashlib.sha256(raw).hexdigest()
        self.artifact.update(size_in_bytes=len(raw), digest='sha256:' + self.sha256)
        with self.assertRaisesRegex(pilot.PilotError, '^archive_members$'):
            self.read()
        self.assertFalse((self.root.parent / 'outside').exists())

    def test_metadata_change_after_download_is_retained_and_refused(self):
        original = self.get
        def get(path, query):
            value = original(path, query)
            if path.endswith('/artifacts/74') and self.calls.count(path) > 1:
                value['expired'] = True
            return value
        self.get = get
        with self.assertRaises(pilot.PilotError):
            self.read()
        self.assertEqual((self.root / 'input-original.zip').read_bytes(), self.raw)


class ExecutionContextTests(unittest.TestCase):
    def test_only_owner_manual_main_first_attempt_is_eligible(self):
        env = dict(GITHUB_REPOSITORY=pilot.CENTRAL, GITHUB_REPOSITORY_ID=str(pilot.CENTRAL_ID),
                   GITHUB_REF='refs/heads/main', GITHUB_EVENT_NAME='workflow_dispatch',
                   GITHUB_RUN_ATTEMPT='1', GITHUB_ACTOR='edithatogo', QUALIFY_PILOT='true',
                   GITHUB_WORKFLOW_REF=pilot.CENTRAL + '/' + pilot.WORKFLOW + '@refs/heads/main',
                   GITHUB_SHA='a' * 40, GITHUB_RUN_ID='456')
        result = pilot.execution_context(env, 'a' * 40, 'b' * 40)
        self.assertEqual(result['source_revision'], 'a' * 40)
        for key, value in [('GITHUB_REF', 'refs/pull/10/merge'), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('GITHUB_ACTOR', 'someone-else'), ('QUALIFY_PILOT', 'false'),
                           ('GITHUB_REPOSITORY_ID', '123'), ('GITHUB_EVENT_NAME', 'pull_request')]:
            with self.subTest(key=key), self.assertRaises(pilot.PilotError):
                pilot.execution_context(dict(env, **{key: value}), 'a' * 40, 'b' * 40)
        with self.assertRaises(pilot.PilotError):
            pilot.execution_context(env, 'c' * 40, 'b' * 40)


TRUSTED_CHECKER = b'''import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PATHS = ('scripts/check_repair_fixture.py', 'scripts/route_boarding.py', 'scripts/check_route_boarding.py')
FROZEN = {path: (ROOT / path).read_bytes() for path in PATHS}
FixtureError = ValueError
class BOARDING:
    @staticmethod
    def board(raw):
        value = json.loads(raw)
        return dict(route=value['route'], boarded_passengers=value['passengers'],
                    boarded_count=len(value['passengers']), remaining_seats=value['capacity']-len(value['passengers']))
def verify_candidate(tree, files, read_blob):
    result = BOARDING.board(read_blob('routes/aurora.json'))
    return {'fictional-route-behavior': result['boarded_count'] == 3 and result['remaining_seats'] == 3
            and all(read_blob(path) == raw for path, raw in FROZEN.items())}
'''
FIXTURE_SOURCES = {'scripts/check_repair_fixture.py': b'# authored received rules\n',
                   'scripts/route_boarding.py': b'# authored received consumer\n',
                   'scripts/check_route_boarding.py': TRUSTED_CHECKER}


def fixture_closure():
    # These are authored local unit-test source identities, never live evidence.
    return {path: {'blob_sha': str(index) * 40, 'bytes': len(raw),
                   'sha256': hashlib.sha256(raw).hexdigest()}
            for index, (path, raw) in enumerate(FIXTURE_SOURCES.items(), 1)}


class FrozenVerifierTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.closure = fixture_closure()
        patcher = patch.object(pilot, 'SOURCE_CLOSURE', self.closure)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.requests = []

    def request(self, method, path):
        import base64
        self.requests.append((method, path))
        identity, raw = next((row, FIXTURE_SOURCES[name]) for name, row in self.closure.items()
                             if path.endswith('/' + row['blob_sha']))
        return {'sha': identity['blob_sha'], 'size': len(raw), 'encoding': 'base64',
                'content': base64.b64encode(raw).decode()}

    def test_all_received_sources_are_frozen_before_candidate_reads(self):
        verifier = pilot.freeze_verifier(self, self.root, 'initial')
        self.assertEqual(len(self.requests), 3)
        blobs = {**FIXTURE_SOURCES, pilot.INPUT_PATH: pilot.INPUTS['expected'],
                 'routes/aurora-notice.txt': pilot.INPUTS['head-notice'],
                 'routes/aurora-window.txt': pilot.INPUTS['base-window']}
        self.assertTrue(all(verifier('tree', {}, blobs.__getitem__).values()))
        blobs[pilot.INPUT_PATH] = pilot.INPUTS['head']
        result = verifier('tree', {}, blobs.__getitem__)
        self.assertTrue(result['fictional-route-behavior'])
        self.assertFalse(result['authored-aurora-merge-intent'])
        self.assertTrue(result['authored-aurora-unrelated-bytes'])
        blobs['scripts/route_boarding.py'] += b'# candidate change\n'
        self.assertFalse(verifier('tree', {}, blobs.__getitem__)['fictional-route-behavior'])

    def test_changed_received_source_is_refused_before_import(self):
        original = self.request
        def request(method, path):
            value = original(method, path)
            value['content'] = 'YmFk'
            return value
        self.request = request
        with self.assertRaisesRegex(pilot.PilotError, '^received_source_identity$'):
            pilot.freeze_verifier(self, self.root, 'initial')

    def test_advanced_verifier_requires_advanced_unrelated_bytes(self):
        verifier = pilot.freeze_verifier(self, self.root, 'advanced')
        blobs = {**FIXTURE_SOURCES, pilot.INPUT_PATH: pilot.INPUTS['expected'],
                 'routes/aurora-notice.txt': pilot.INPUTS['head-notice'],
                 'routes/aurora-window.txt': pilot.INPUTS['base-window']}
        self.assertFalse(verifier('tree', {}, blobs.__getitem__)['authored-aurora-unrelated-bytes'])
        blobs['routes/aurora-notice.txt'] = pilot.INPUTS['head-notice-advanced']
        self.assertTrue(all(verifier('tree', {}, blobs.__getitem__).values()))


class NativeWitnessTests(unittest.TestCase):
    def setUp(self):
        import base64
        import shutil
        import merge_conflict_proposal as proposal
        from merge_conflict_controller import empty_state, normalize, reconcile, operation_key, digest
        from merge_conflict_github import _agent_handoff, _agent_handoffs
        from merge_conflict_tree import run
        from test_merge_conflict_tree import TreeAdapterTests
        from test_merge_conflict_controller import fixture
        from test_merge_conflict_github import QueueTests
        self.fixture = TreeAdapterTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        f = self.fixture
        original = {**FIXTURE_SOURCES, pilot.INPUT_PATH: pilot.INPUTS['ancestor']}
        head_files = {**original, pilot.INPUT_PATH: pilot.INPUTS['head'],
                      'routes/aurora-notice.txt': pilot.INPUTS['head-notice']}
        base_files = {**original, pilot.INPUT_PATH: pilot.INPUTS['base'],
                      'routes/aurora-window.txt': pilot.INPUTS['base-window']}
        self.ancestor = f.commit(original)
        self.head = f.commit(head_files, self.ancestor)
        self.base = f.commit(base_files, self.ancestor)
        self.advanced = f.commit({**head_files, 'routes/aurora-notice.txt': pilot.INPUTS['head-notice-advanced']}, self.head)
        correct = {**head_files, pilot.INPUT_PATH: pilot.INPUTS['expected'],
                   'routes/aurora-window.txt': pilot.INPUTS['base-window']}
        expected = f.commit(correct, self.head, self.base)
        expected_advanced = f.commit({**correct, 'routes/aurora-notice.txt': pilot.INPUTS['head-notice-advanced']}, self.advanced, self.base)
        self.contract = {'ancestor_sha': self.ancestor,
                         'initial': f.git('rev-parse', self.head + '^{tree}'),
                         'advanced': f.git('rev-parse', self.advanced + '^{tree}'),
                         'base': f.git('rev-parse', self.base + '^{tree}'),
                         'candidate_initial': f.git('rev-parse', expected + '^{tree}'),
                         'candidate_advanced': f.git('rev-parse', expected_advanced + '^{tree}')}
        self.repo, self.pr = fixture(pilot.PILOT_PR)
        self.repo.update(nameWithOwner=pilot.PILOT, databaseId=pilot.PILOT_ID)
        self.pr.update(headRefOid=self.head, baseRefOid=self.base, headRef={'target': {'oid': self.head}},
                       headRepository={'databaseId': pilot.PILOT_ID}, state='OPEN',
                       baseRef={'name': 'main', 'target': {'oid': self.base}})
        self.snapshot = normalize(self.repo, self.pr)
        self.policy = pilot.source_identity()
        state = empty_state()
        residual = run(repo=f.repo, head=self.head, base=self.base,
                       allowed_paths=[pilot.INPUT_PATH], output=f.output)
        outcome = reconcile(self.snapshot, observe=lambda _: self.snapshot, prepare=lambda _: residual,
                            state=state, policy_digest=self.policy)
        self.state = state
        self.envelope = _agent_handoffs()
        self.envelope['items'].append(_agent_handoff(self.snapshot, outcome, state, self.policy))
        self.envelope.update(queue_commit='a' * 40, queue_persistence_observed=True, state_sha256=digest(state))
        self.members = {'agent-handoffs.json': json.dumps(self.envelope).encode(),
                        'summary.json': json.dumps({'scope': 'public_owner', 'queue_status': 'persisted',
                            'queue_commit': 'a' * 40, 'agent_handoffs': self.envelope,
                            'model_execution': False, 'write_authorized': False, 'merge_authorized': False}).encode()}
        responses = QueueTests().load_responses(state=state)
        prefix = '/repos/' + pilot.CENTRAL
        self.metadata = {prefix: responses[0], prefix + '/git/ref/heads/automation/merge-conflicts-state': responses[1],
                         prefix + '/git/commits/' + 'a' * 40: responses[2],
                         prefix + '/git/trees/' + responses[3]['sha']: responses[3],
                         prefix + '/git/blobs/' + responses[4]['sha']: responses[4]}
        self.closure = fixture_closure()
        for path, row in self.closure.items():
            raw = FIXTURE_SOURCES[path]
            self.metadata['/repos/' + pilot.PILOT + '/git/blobs/' + row['blob_sha']] = {
                'sha': row['blob_sha'], 'size': len(raw), 'encoding': 'base64',
                'content': base64.b64encode(raw).decode()}
        for revision, tree in ((self.head, self.contract['initial']), (self.base, self.contract['base']),
                               (self.advanced, self.contract['advanced'])):
            self.metadata['/repos/' + pilot.PILOT + '/git/commits/' + revision] = {'sha': revision, 'tree': {'sha': tree}}
        self.requests = []
        self.context = dict(source_revision='d' * 40, source_tree='e' * 40, run_id=81, run_attempt=1)
        for target, name, value in ((pilot, 'SOURCE_CLOSURE', self.closure), (pilot, 'TREE_CONTRACT', self.contract),
                                    (proposal, 'acquire', lambda snapshot, destination, token: shutil.copytree(f.repo, destination))):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def request(self, method, path):
        self.requests.append((method, path))
        self.assertEqual(method, 'GET')
        if path.endswith('/pulls/' + str(pilot.PILOT_PR)):
            repo = {'id': pilot.PILOT_ID, 'full_name': pilot.PILOT, 'private': False}
            return {'number': pilot.PILOT_PR, 'state': 'open', 'draft': False,
                    'title': 'Fictional Aurora manifest with 3 passengers', 'user': {'login': 'edithatogo'},
                    'head': {'sha': self.pr['headRefOid'], 'ref': pilot.HEAD_BRANCH, 'repo': repo},
                    'base': {'sha': self.base, 'ref': 'main', 'repo': repo}}
        return deepcopy(self.metadata[path])

    def graphql(self, query, variables):
        return {'repository': {**self.repo, 'pullRequest': deepcopy(self.pr)}}

    def execute(self, mode='prepare', members=None, output_name='witness'):
        root = self.fixture.root / output_name
        root.mkdir(mode=0o700)
        def read(*args, **kwargs):
            # Explicit offline transport fixture, never an actual provider receipt.
            pilot._write(root, 'provider-metadata.json', json.dumps({'run': {
                'head_sha': getattr(self, 'producer_revision', self.context['source_revision']), 'id': 81, 'run_attempt': 1}}).encode())
            return members or self.members
        with patch.object(pilot, 'read_artifact', side_effect=read):
            report = pilot.run_witness(self, None, None, mode=mode, run_id=81, artifact_id=82,
                                       sha256='f' * 64, output=root, context=self.context)
        return report, root

    def test_native_correct_and_wrong_candidates_keep_bundles_and_independent_checks(self):
        result, root = self.execute()
        self.assertEqual(result['status'], 'witness_verified', result)
        self.assertTrue(result['queue_unchanged'])
        self.assertEqual(result['authored_callback_calls'], 2)
        correct, wrong = (result['candidates'][key]['receiving'] for key in ('expected', 'wrong-base-edit'))
        self.assertEqual(correct['status'], 'verified_snapshot')
        self.assertEqual(correct['candidate_tree_sha'], self.contract['candidate_initial'])
        self.assertEqual((wrong['status'], wrong['reason']), ('hold', 'behavioral_check_failed'))
        self.assertTrue(wrong['checks']['fictional-route-behavior'])
        self.assertFalse(wrong['checks']['authored-aurora-merge-intent'])
        for variant in ('expected', 'wrong-base-edit'):
            self.assertGreater((root / variant / 'candidate.bundle').stat().st_size, 0)
        for flag in pilot.AUTHORITY:
            self.assertIs(result[flag], False)
        self.assertEqual(self.state, json.loads((root / 'queue-after.json').read_bytes()))

    def test_mismatched_real_queue_binding_refuses_before_callback(self):
        envelope = deepcopy(self.envelope)
        envelope['queue_commit'] = 'b' * 40
        summary = json.loads(self.members['summary.json'])
        summary.update(queue_commit='b' * 40, agent_handoffs=envelope)
        members = {'agent-handoffs.json': json.dumps(envelope).encode(), 'summary.json': json.dumps(summary).encode()}
        report, root = self.execute(members=members)
        self.assertEqual((report['status'], report['reason']), ('held', 'current_queue_required'))
        self.assertEqual(report['authored_callback_calls'], 0)
        self.assertFalse((root / 'expected').exists())

    def test_stale_mode_uses_retained_bundle_and_changed_live_head_without_proposal(self):
        prior, root = self.execute()
        self.assertEqual(prior['status'], 'witness_verified', prior)
        members = {'witness.json': (root / 'witness.json').read_bytes()}
        for name in ('manifest.json', 'proposal.json', 'candidate.bundle'):
            members['expected/' + name] = (root / 'expected' / name).read_bytes()
        self.pr['headRefOid'] = self.advanced
        self.pr['headRef']['target']['oid'] = self.advanced
        with patch.object(pilot, 'propose_public_handoff', side_effect=AssertionError('stale must not propose')):
            report, after = self.execute(mode='stale', members=members, output_name='stale')
        self.assertEqual(report['status'], 'stale_source_witnessed', report)
        self.assertEqual(report['receiving']['status'], 'superseded')
        self.assertEqual(report['authored_callback_calls'], 0)
        self.assertEqual((after / 'expected/candidate.bundle').read_bytes(), members['expected/candidate.bundle'])

    def stale_members(self):
        prior, root = self.execute()
        self.assertEqual(prior['status'], 'witness_verified', prior)
        members = {'witness.json': (root / 'witness.json').read_bytes()}
        for name in ('manifest.json', 'proposal.json', 'candidate.bundle'):
            members['expected/' + name] = (root / 'expected' / name).read_bytes()
        return members

    def test_stale_requires_actual_changed_head(self):
        members = self.stale_members()
        with patch.object(pilot, 'propose_public_handoff', side_effect=AssertionError('no proposal')):
            result, _ = self.execute(mode='stale', members=members, output_name='unchanged')
        self.assertEqual((result['status'], result['reason']), ('held', 'changed_head_required'))
        self.assertEqual(result['authored_callback_calls'], 0)

    def test_stale_original_with_authority_or_source_drift_is_refused(self):
        members = self.stale_members()
        for key, value in [('writer_authorized', True), ('source_sha256', {})]:
            changed = deepcopy(members)
            prior = json.loads(changed['witness.json'])
            prior[key] = value
            changed['witness.json'] = json.dumps(prior).encode()
            result, _ = self.execute(mode='stale', members=changed, output_name=key)
            self.assertEqual(result['reason'], 'prior_witness_binding')
            self.assertEqual(result['authored_callback_calls'], 0)

    def test_stale_bundle_corruption_is_not_evidence_of_supersession(self):
        members = self.stale_members()
        members['expected/candidate.bundle'] += b'changed'
        self.pr['headRefOid'] = self.advanced
        self.pr['headRef']['target']['oid'] = self.advanced
        result, _ = self.execute(mode='stale', members=members, output_name='corrupt')
        self.assertEqual((result['status'], result['reason']), ('held', 'stale_receiving_failed'))
        self.assertEqual(result['receiving']['status'], 'hold')
        self.assertEqual(result['authored_callback_calls'], 0)

    def test_queue_advance_after_receiving_keeps_candidates_but_holds_witness(self):
        original = pilot.receive_candidate
        def receive(**kwargs):
            result = original(**kwargs)
            if result['reason'] == 'behavioral_check_failed':
                prefix = '/repos/' + pilot.CENTRAL
                self.metadata[prefix + '/git/ref/heads/automation/merge-conflicts-state']['object']['sha'] = 'b' * 40
                self.metadata[prefix + '/git/commits/' + 'b' * 40] = dict(
                    self.metadata[prefix + '/git/commits/' + 'a' * 40], sha='b' * 40)
            return result
        with patch.object(pilot, 'receive_candidate', side_effect=receive):
            result, root = self.execute()
        self.assertEqual((result['status'], result['reason']), ('held', 'queue_changed'))
        self.assertEqual(result['authored_callback_calls'], 2)
        self.assertTrue((root / 'expected/candidate.bundle').exists())
        self.assertTrue((root / 'wrong-base-edit/candidate.bundle').exists())


    def test_stale_requires_same_received_supervisor_revision(self):
        members = self.stale_members()
        prior = json.loads(members['witness.json'])
        prior['context']['source_revision'] = '1' * 40
        members['witness.json'] = json.dumps(prior).encode()
        self.producer_revision = '1' * 40
        self.pr['headRefOid'] = self.advanced
        self.pr['headRef']['target']['oid'] = self.advanced
        result, _ = self.execute(mode='stale', members=members, output_name='source-drift')
        self.assertEqual((result['status'], result['reason']), ('held', 'prior_witness_binding'))
        self.assertEqual(result['authored_callback_calls'], 0)


    def test_final_seal_failure_never_claims_zero_after_actual_callbacks(self):
        for seal_target in ('api-observations.json', 'witness.json'):
            with self.subTest(seal_target=seal_target):
                import contextlib
                import time
                root = self.fixture.root / ('failed-seal-' + seal_target)
                environment = dict(GITHUB_REPOSITORY=pilot.CENTRAL, GITHUB_REPOSITORY_ID=str(pilot.CENTRAL_ID),
                    GITHUB_REF='refs/heads/main', GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_RUN_ATTEMPT='1',
                    GITHUB_ACTOR='edithatogo', QUALIFY_PILOT='true', GH_TOKEN='private-test-token',
                    GITHUB_WORKFLOW_REF=pilot.CENTRAL + '/' + pilot.WORKFLOW + '@refs/heads/main',
                    GITHUB_SHA=self.context['source_revision'], GITHUB_RUN_ID='81')
                self.deadline = time.monotonic() + 600
                original_write = pilot._write
                sealed_after_callbacks = []
                def write(directory, name, raw):
                    if name == seal_target and not sealed_after_callbacks:
                        self.assertTrue((root / 'expected/candidate.bundle').exists())
                        self.assertTrue((root / 'wrong-base-edit/candidate.bundle').exists())
                        sealed_after_callbacks.append(True)
                        if name == 'witness.json':
                            original_write(directory, name, raw)
                        raise OSError('controlled final seal failure')
                    return original_write(directory, name, raw)
                def read(*args, **kwargs):
                    return self.members
                printed = io.StringIO()
                with (patch.dict(pilot.os.environ, environment, clear=False),
                      patch.object(pilot, '_native_checkout', return_value=(self.context['source_revision'], self.context['source_tree'])),
                      patch.object(pilot, 'API', return_value=self),
                      patch.object(pilot, 'read_artifact', side_effect=read),
                      patch.object(pilot, '_write', side_effect=write),
                      contextlib.redirect_stdout(printed)):
                    code = pilot.main(['--mode', 'prepare', '--run-id', '81', '--artifact-id', '82',
                                       '--sha256', 'f' * 64, '--output-directory', str(root)])
                self.assertEqual(code, 2)
                self.assertEqual(sealed_after_callbacks, [True])
                receipt_name = 'seal-failure.json' if seal_target == 'witness.json' else 'witness.json'
                report = json.loads((root / receipt_name).read_bytes())
                if seal_target == 'witness.json':
                    self.assertEqual(json.loads((root / 'witness.json').read_bytes())['authored_callback_calls'], 2)
                self.assertIsNone(report['authored_callback_calls'])
                self.assertIs(report['callback_accounting_complete'], False)
                self.assertIsNone(json.loads(printed.getvalue())['authored_callback_calls'])
                self.assertNotIn('private-test-token', printed.getvalue())


class HostedEntryTests(unittest.TestCase):
    def test_invalid_context_retains_failure_without_provider_or_token_echo(self):
        import contextlib
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            printed = io.StringIO()
            with (patch.dict(pilot.os.environ, {'GH_TOKEN': 'private-test-token'}, clear=True),
                  patch.object(pilot, 'API', side_effect=AssertionError('no provider')),
                  contextlib.redirect_stdout(printed)):
                result = pilot.main(['--mode', 'prepare', '--run-id', '123', '--artifact-id', '456',
                                     '--sha256', 'a' * 64, '--output-directory', str(output)])
            self.assertEqual(result, 2)
            report = json.loads((output / 'witness.json').read_bytes())
            self.assertEqual(report['status'], 'held')
            self.assertNotIn('private-test-token', printed.getvalue())
            for flag in pilot.AUTHORITY:
                self.assertIs(report[flag], False)

    def test_workflow_has_explicit_owner_main_dispatch_and_read_permissions(self):
        try:
            import yaml
        except ImportError:
            self.skipTest('PyYAML required for workflow inspection')
        root = Path(pilot.__file__).resolve().parents[1]
        document = yaml.safe_load((root / pilot.WORKFLOW).read_text())
        triggers = document.get('on', document.get(True))
        self.assertIs(triggers['workflow_dispatch']['inputs']['qualify_pilot']['default'], False)
        job = document['jobs']['fixed-pilot-receiving']
        for guard in ("github.event_name == 'workflow_dispatch'", 'inputs.qualify_pilot == true',
                      "github.ref == 'refs/heads/main'", "github.actor == 'edithatogo'",
                      "github.repository == 'edithatogo/repository-standards'", "github.run_attempt == 1"):
            self.assertIn(guard, job['if'])
        self.assertEqual(job['permissions'], {'contents': 'read', 'pull-requests': 'read', 'actions': 'read'})
        run = next(step for step in job['steps'] if step.get('name') == 'Verify the fixed public pilot without publication')
        self.assertNotIn('${{', run['run'])
        self.assertIn('python -B -S scripts/merge_conflict_pilot_qualification.py', run['run'])
        upload = job['steps'][-1]
        self.assertEqual(upload['if'], 'always()')
        self.assertEqual(upload['with']['if-no-files-found'], 'error')
