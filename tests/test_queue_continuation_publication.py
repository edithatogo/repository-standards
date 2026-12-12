"""Offline QueueStore publication contracts using a temporary bare Git store."""

import base64
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from merge_conflict_controller import ControllerError, canonical, digest, empty_state
from merge_conflict_github import CENTRAL, STATE_BRANCH, QueueStore, TransportError
import test_merge_conflict_github as queue_fixtures
import test_public_ci_failure_intake as intake_fixtures


READER_FLOOR = 'd57861252f8256be16912dc27f4cf7c63f13203c'
BASE, SHA = intake_fixtures.BASE, intake_fixtures.SHA


class LocalGitAPI:
    """Only fixed queue endpoints; no remote, credentials, shell or consumer code."""

    def __init__(self, directory, initial=None):
        self.directory = Path(directory)
        self.calls = []
        self.race_state = None
        self.reject_patch = False
        self.corrupt_readback = False
        self.updated = False
        self.bad_tree_reply = False
        self.bad_commit_reply = False
        self.parents_override = None
        self.metadata = {'full_name': CENTRAL, 'private': False, 'archived': False,
                         'disabled': False, 'fork': False, 'owner': {'login': 'edithatogo'}}
        if initial is not None:
            self.git('init', '--bare', str(self.directory), outside=True)
            self.seed(initial)
            self.calls.clear()

    def git(self, *args, data=None, outside=False, check=True):
        env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8',
               'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
               'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_TERMINAL_PROMPT': '0',
               'GIT_AUTHOR_NAME': 'Queue fixture', 'GIT_COMMITTER_NAME': 'Queue fixture',
               'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
               'GIT_COMMITTER_EMAIL': 'fixture@example.invalid',
               'GIT_AUTHOR_DATE': '2000-01-01T00:00:00Z',
               'GIT_COMMITTER_DATE': '2000-01-01T00:00:00Z'}
        command = ['git'] + ([] if outside else ['--git-dir', str(self.directory)]) + list(args)
        result = subprocess.run(command, input=data, capture_output=True, env=env,
                                timeout=15, check=False)
        if check and result.returncode:
            raise AssertionError(result.stderr.decode())
        return result

    def head(self):
        return self.git('rev-parse', 'refs/heads/' + STATE_BRANCH).stdout.decode().strip()

    def state(self):
        return json.loads(self.git('show', self.head() + ':queue.json').stdout)

    def seed(self, state):
        old = self.git('rev-parse', '--verify', 'refs/heads/' + STATE_BRANCH, check=False)
        parent = old.stdout.decode().strip() if old.returncode == 0 else None
        raw = canonical(state)
        blob = self.git('hash-object', '-w', '--stdin', data=raw).stdout.decode().strip()
        tree = self.git('mktree', data=f'100644 blob {blob}\tqueue.json\n'.encode()).stdout.decode().strip()
        commit = self.git('commit-tree', tree, *(['-p', parent] if parent else []),
                          data=b'Fixture metadata\n').stdout.decode().strip()
        self.git('update-ref', 'refs/heads/' + STATE_BRANCH, commit, parent or '0' * 40)
        return commit

    def request(self, method, path, payload=None):
        self.calls.append((method, path, copy.deepcopy(payload)))
        prefix = '/repos/' + CENTRAL
        if not path.startswith(prefix):
            raise AssertionError('unexpected_repository')
        suffix = path[len(prefix):]
        if method == 'GET' and not suffix:
            return copy.deepcopy(self.metadata)
        if method == 'GET' and suffix == '/git/ref/heads/' + STATE_BRANCH:
            return {'object': {'type': 'commit', 'sha': self.head()}}
        if method == 'GET' and suffix.startswith('/git/commits/'):
            sha = suffix.rsplit('/', 1)[1]
            header, message = self.git('cat-file', 'commit', sha).stdout.decode().split('\n\n', 1)
            fields = header.splitlines()
            parents = [{'sha': row.split()[1]} for row in fields if row.startswith('parent ')]
            if self.bad_commit_reply:
                parents = []
            if self.parents_override is not None:
                parents = copy.deepcopy(self.parents_override)
            return {'sha': sha, 'tree': {'sha': fields[0].split()[1]}, 'parents': parents,
                    'message': message}
        if method == 'GET' and suffix.startswith('/git/trees/'):
            sha = suffix.rsplit('/', 1)[1]
            entries = []
            for row in self.git('ls-tree', '-z', sha).stdout.split(b'\0'):
                if not row:
                    continue
                identity, name = row.decode().split('\t')
                mode, kind, blob = identity.split()
                entries.append({'path': name, 'mode': mode, 'type': kind, 'sha': blob,
                                'size': int(self.git('cat-file', '-s', blob).stdout)})
            return {'sha': sha, 'tree': entries, 'truncated': False}
        if method == 'GET' and suffix.startswith('/git/blobs/'):
            sha = suffix.rsplit('/', 1)[1]
            raw = self.git('cat-file', 'blob', sha).stdout
            encoded = base64.b64encode(raw).decode()
            if self.corrupt_readback and self.updated:
                encoded = base64.b64encode(b'{}').decode()
            return {'sha': sha, 'size': len(raw), 'encoding': 'base64', 'content': encoded}
        if method == 'POST' and suffix == '/git/trees':
            self.assert_queue_leaf(payload)
            blob = self.git('hash-object', '-w', '--stdin',
                            data=payload['tree'][0]['content'].encode()).stdout.decode().strip()
            tree = self.git('mktree', data=f'100644 blob {blob}\tqueue.json\n'.encode()).stdout.decode().strip()
            return {'sha': 'f' * 40 if self.bad_tree_reply else tree}
        if method == 'POST' and suffix == '/git/commits':
            parents = [part for parent in payload['parents'] for part in ('-p', parent)]
            sha = self.git('commit-tree', payload['tree'], *parents,
                           data=payload['message'].encode()).stdout.decode().strip()
            return {'sha': sha}
        if method == 'PATCH' and suffix == '/git/refs/heads/' + STATE_BRANCH:
            if payload.get('force') is not False:
                raise AssertionError('force_forbidden')
            if self.reject_patch:
                raise TransportError('fixture_provider_refusal', 403)
            if self.race_state is not None:
                competing = self.race_state
                self.race_state = None
                self.seed(competing)
            old = self.head()
            if self.git('merge-base', '--is-ancestor', old, payload['sha'], check=False).returncode:
                raise TransportError('fixture_non_fast_forward', 422)
            self.git('update-ref', 'refs/heads/' + STATE_BRANCH, payload['sha'], old)
            self.updated = True
            return {'object': {'sha': payload['sha']}}
        raise AssertionError('unexpected_queue_operation')

    @staticmethod
    def assert_queue_leaf(payload):
        if (set(payload) != {'tree'} or len(payload['tree']) != 1
                or {k: payload['tree'][0][k] for k in ('path', 'mode', 'type')}
                != {'path': 'queue.json', 'mode': '100644', 'type': 'blob'}):
            raise AssertionError('queue_namespace_changed')


class ContinuationPublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.initial = queue_fixtures.QueueTests().state()
        self.api = LocalGitAPI(Path(self.temporary.name) / 'metadata.git', self.initial)
        self.store = QueueStore(self.api, CENTRAL)
        self.loaded = self.store.load()
        self.head = self.store.head

    def observation(self, previous=None, minute=0, **options):
        branches = options.pop('branches', [{'name': 'main', 'commit': {'sha': BASE}}])
        return intake_fixtures.IntakeTests().check(
            branches=branches, continuation=previous,
            checkpoint_at=f'2026-12-12T00:{minute:02d}:00Z', **options)[0]

    def publish(self, observation, **options):
        return self.store.publish_continuation(
            observation, expected_head=options.pop('expected_head', self.store.head),
            reader_revision=options.pop('reader_revision', READER_FLOOR),
            enabled=options.pop('enabled', True), **options)

    def test_explicit_operation_exists_without_changing_ordinary_save(self):
        self.assertTrue(callable(getattr(self.store, 'publish_continuation', None)),
                        'bounded continuation has no qualified publication operation')
        result = self.observation()
        candidate = {'schema_version': 2, 'items': self.loaded['items'],
                     'continuation': result['continuation_proposal']}
        before = len(self.api.calls)
        with self.assertRaisesRegex(ControllerError, 'queue_schema_migration_refused'):
            self.store.save(candidate)
        self.assertEqual(len(self.api.calls), before)
        self.assertEqual(empty_state()['schema_version'], 1)

    def test_persists_child_and_reader_floor_without_losing_mutated_caller_items(self):
        result = self.observation()
        self.loaded['items'].clear()
        receipt = self.publish(result)
        self.assertTrue(receipt['changed'])
        self.assertEqual(receipt['queue_commit'], self.api.head())
        self.assertEqual(receipt['parent_queue_commit'], self.head)
        self.assertEqual(self.api.state()['items'], self.initial['items'])
        self.assertEqual(self.api.state()['continuation'], result['continuation_proposal'])
        commit = self.api.request('GET', '/repos/' + CENTRAL + '/git/commits/' + self.api.head())
        self.assertEqual(commit['parents'], [{'sha': self.head}])
        self.assertIn(READER_FLOOR, commit['message'])
        self.assertEqual(receipt['required_reader_revision'], READER_FLOOR)
        self.assertEqual([call[2]['force'] for call in self.api.calls if call[0] == 'PATCH'], [False])

    def test_opt_in_floor_and_loaded_head_are_required_before_writes(self):
        result = self.observation()
        for options, reason in [
                ({'enabled': False}, 'continuation_publication_disabled'),
                ({'enabled': 1}, 'continuation_publication_disabled'),
                ({'reader_revision': 'e' * 40}, 'continuation_reader_floor_unqualified'),
                ({'expected_head': 'e' * 40}, 'queue_concurrent_update')]:
            with self.subTest(options=options):
                before = len(self.api.calls)
                with self.assertRaisesRegex(ControllerError, reason):
                    self.publish(result, **options)
                self.assertFalse(any(call[0] != 'GET' for call in self.api.calls[before:]))
        never_loaded = QueueStore(self.api, CENTRAL)
        with self.assertRaisesRegex(ControllerError, 'continuation_queue_load_required'):
            never_loaded.publish_continuation(result, expected_head=self.head,
                                              reader_revision=READER_FLOOR, enabled=True)

    def test_idempotent_receipt_rechecks_live_ref_and_creates_no_objects(self):
        result = self.observation()
        first = self.publish(result)
        before = len(self.api.calls)
        second = self.publish(result)
        self.assertFalse(second['changed'])
        self.assertEqual(second['queue_commit'], first['queue_commit'])
        self.assertTrue(self.api.calls[before:])
        self.assertTrue(all(call[0] == 'GET' for call in self.api.calls[before:]))
        changed = copy.deepcopy(self.api.state())
        next(iter(changed['items'].values()))['reason'] = 'concurrent_metadata'
        competing = self.api.seed(changed)
        with self.assertRaisesRegex(ControllerError, 'queue_concurrent_update'):
            self.publish(result)
        self.assertEqual(self.api.head(), competing)

    def test_concurrent_child_after_preflight_is_not_overwritten_or_retried(self):
        changed = copy.deepcopy(self.initial)
        next(iter(changed['items'].values()))['reason'] = 'concurrent_metadata'
        self.api.race_state = changed
        with self.assertRaises(TransportError):
            self.publish(self.observation())
        self.assertEqual(self.api.state(), changed)
        self.assertEqual(len([c for c in self.api.calls if c[0] == 'PATCH']), 1)
        self.assertIsNone(self.store.head)

    def test_provider_refusal_and_corrupt_receiving_blob_never_return_success(self):
        for fault in ('reject_patch', 'corrupt_readback'):
            with self.subTest(fault=fault):
                self.store.load()
                setattr(self.api, fault, True)
                with self.assertRaises(ControllerError):
                    self.publish(self.observation())
                setattr(self.api, fault, False)
                self.assertIsNone(self.store.head)
                if fault == 'reject_patch':
                    self.assertEqual(self.api.head(), self.head)

    def test_unqualified_observation_identity_and_private_destination_are_refused(self):
        original = self.observation()
        mutations = [
            lambda r: r.update(enumeration_complete=False),
            lambda r: r.update(repository_state='archived'),
            lambda r: r.update(continuation_scope='accepted_checks'),
            lambda r: r.update(continuation_input_sha256='0' * 64),
            lambda r: r.update(continuation_last_attempted=None),
            lambda r: r['continuation_proposal'].update(policy_sha256='0' * 64),
            lambda r: r.update(repair_verified=True),
        ]
        for mutate in mutations:
            result = copy.deepcopy(original)
            mutate(result)
            before = len(self.api.calls)
            with self.assertRaises(ControllerError):
                self.publish(result)
            self.assertTrue(all(c[0] == 'GET' for c in self.api.calls[before:]))
        for field in ('private', 'archived', 'disabled', 'fork'):
            self.api.metadata[field] = True
            with self.assertRaises(ControllerError):
                self.publish(original)
            self.api.metadata[field] = False
        self.assertEqual(self.api.head(), self.head)

    def test_wrong_created_object_identity_is_rejected_before_ref_mutation(self):
        for fault in ('bad_tree_reply', 'bad_commit_reply'):
            with self.subTest(fault=fault):
                self.store.load()
                before = len(self.api.calls)
                setattr(self.api, fault, True)
                with self.assertRaisesRegex(ControllerError, 'queue_publication_identity_mismatch'):
                    self.publish(self.observation())
                setattr(self.api, fault, False)
                self.assertFalse(any(c[0] == 'PATCH' for c in self.api.calls[before:]))
                self.assertEqual(self.api.head(), self.head)
                self.assertIsNone(self.store.head)

    def test_noop_receipt_rejects_malformed_parent_identity_and_arity(self):
        result = self.observation()
        accepted = self.publish(result)['queue_commit']
        for parents in ([{'sha': 'invalid-parent-identity'}], [],
                        [{'sha': self.head}, {'sha': self.head}]):
            with self.subTest(parents=parents):
                self.api.parents_override = None
                self.store.load()
                self.api.parents_override = parents
                before = len(self.api.calls)
                with self.assertRaises(ControllerError):
                    self.publish(result)
                self.assertTrue(all(c[0] == 'GET' for c in self.api.calls[before:]))
                self.assertEqual(self.api.head(), accepted)
                self.assertIsNone(self.store.head)

    def test_other_repository_history_and_monotonic_time_are_enforced(self):
        prior = self.observation()['continuation_proposal']
        other = copy.deepcopy(prior['repositories'][0])
        other.update(repository_id=99, repository='edithatogo/another')
        prior['repositories'].append(other)
        self.api.seed({'schema_version': 2, 'items': self.initial['items'], 'continuation': prior})
        self.store.load()
        result = self.observation(previous=prior, minute=1)
        mutations = [
            lambda r: r['continuation_proposal']['repositories'][0].update(inventory_sha256='f' * 64),
            lambda r: r['continuation_proposal']['repositories'][-1].update(
                observed_at='2026-12-11T23:59:59Z'),
        ]
        for mutate in mutations:
            bad = copy.deepcopy(result)
            mutate(bad)
            before = len(self.api.calls)
            with self.assertRaises(ControllerError):
                self.publish(bad)
            self.assertFalse(any(c[0] != 'GET' for c in self.api.calls[before:]))
        receipt = self.publish(result)
        self.assertTrue(receipt['changed'])
        stored = self.api.state()['continuation']
        self.assertIn(other, stored['repositories'])
        self.assertEqual(self.api.state()['items'], self.initial['items'])

    def test_old_policy_is_not_relabelled_and_stale_input_cannot_replace_newer_progress(self):
        first = self.observation()
        self.publish(first)
        prior = first['continuation_proposal']
        new = self.observation(previous=prior, minute=1)
        stale = self.observation(previous=prior, minute=2)
        self.publish(new)
        before = len(self.api.calls)
        with self.assertRaisesRegex(ControllerError, 'checkpoint_input_changed'):
            self.publish(stale)
        self.assertEqual(len(self.api.calls), before)
        state = self.api.state()
        state['continuation']['policy_sha256'] = 'f' * 64
        self.api.seed(state)
        self.store.load()
        with self.assertRaisesRegex(ControllerError, 'checkpoint_source_identity_mismatch'):
            self.publish(new)

    def test_deferred_subject_cannot_become_a_cursor_and_held_attempt_can(self):
        branches = [{'name': f'branch-{n:02d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(40)] + [{'name': 'main', 'commit': {'sha': BASE}}]
        result = self.observation(branches=branches)
        deferred = next(row for row in result['subjects'] if row['state'] == 'deferred_budget')
        subject = {key: deferred.get(key) for key in
                   ('kind', 'number', 'ref', 'head_sha', 'base_ref', 'base_sha')}
        result['continuation_proposal']['repositories'][0]['last_subject'] = subject
        result['continuation_last_attempted'] = subject
        with self.assertRaisesRegex(ControllerError, 'checkpoint_progress_missing'):
            self.publish(result)
        held = self.observation(refs={'main': 'd' * 40})
        self.assertEqual(held['subjects'][0]['state'], 'held_refs')
        self.assertTrue(self.publish(held)['changed'])
        self.assertFalse(held['repair_verified'])

    def test_ordinary_writers_preserve_promotion_and_cannot_replace_or_downgrade_it(self):
        self.publish(self.observation())
        state = self.api.state()
        checkpoint = copy.deepcopy(state['continuation'])
        next(iter(state['items'].values()))['reason'] = 'ordinary_item_update'
        self.store.save(state)
        self.assertEqual(self.api.state()['continuation'], checkpoint)
        for bad in (dict(state, schema_version=1),
                    {**state, 'continuation': {**checkpoint, 'collector_sha256': 'f' * 64}}):
            if bad['schema_version'] == 1:
                del bad['continuation']
            before = len(self.api.calls)
            with self.assertRaisesRegex(ControllerError, 'queue_schema_migration_refused'):
                self.store.save(bad)
            self.assertEqual(len(self.api.calls), before)

    def test_private_items_and_byte_budget_refuse_objects_before_publication(self):
        result = self.observation()
        with patch('merge_conflict_github.MAX_QUEUE_BYTES', len(canonical(self.initial))):
            before = len(self.api.calls)
            with self.assertRaisesRegex(ControllerError, 'queue_bytes_budget'):
                self.publish(result)
            self.assertEqual(len(self.api.calls), before)
        self.api.seed(queue_fixtures.QueueTests().state(private=True))
        self.store.load()
        before = len(self.api.calls)
        with self.assertRaisesRegex(ControllerError, 'private_queue_publication_refused'):
            self.publish(result)
        self.assertEqual(len(self.api.calls), before)

    def independent_process(self, **fixture):
        root = Path(__file__).resolve().parents[1]
        driver = r'''
import json, os, sys
from pathlib import Path
sys.path[:0] = [str(Path(sys.argv[1]) / 'scripts'), str(Path(sys.argv[1]) / 'tests')]
def no_network(event, args):
    if event.startswith('socket.'):
        raise AssertionError('network_forbidden')
sys.addaudithook(no_network)
from merge_conflict_controller import digest
from merge_conflict_github import CENTRAL, QueueStore
from test_queue_continuation_publication import LocalGitAPI, READER_FLOOR
from test_public_ci_failure_intake import IntakeTests
api = LocalGitAPI(sys.argv[2])
store = QueueStore(api, CENTRAL)
loaded = store.load()
old = store.head
fixture = json.loads(sys.stdin.buffer.read())
if 'replay_observation' in fixture:
    result, calls = fixture['replay_observation'], []
else:
    result, calls = IntakeTests().check(**fixture, continuation=loaded.get('continuation'))
receipt = store.publish_continuation(result, expected_head=old,
                                    reader_revision=READER_FLOOR, enabled=True)
verified = QueueStore(api, CENTRAL).load()
print(json.dumps({'pid': os.getpid(), 'old': old, 'result': result, 'receipt': receipt,
                  'items_digest': digest(verified['items']), 'metadata_calls': len(api.calls),
                  'state': verified, 'ref_reads': [p.rsplit('/heads/', 1)[-1]
                                                 for p in calls if '/git/ref/heads/' in p]}))
'''
        process = subprocess.run([sys.executable, '-I', '-B', '-c', driver, str(root),
                                  str(self.api.directory)], input=canonical(fixture),
                                 env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'},
                                 capture_output=True, timeout=30)
        self.assertEqual(process.returncode, 0, process.stderr.decode())
        output = json.loads(process.stdout)
        self.assertLessEqual(output['result']['api_requests'], 32)
        self.assertLessEqual(output['metadata_calls'], 24)
        self.assertEqual(output['items_digest'], digest(self.initial['items']))
        for flag in ('repair_verified', 'all_checks_green_verified', 'write_authorized',
                     'merge_authorized', 'rerun_authorized', 'continuation_write_authorized'):
            self.assertIs(output['result'][flag], False)
        return output

    def test_two_independent_processes_publish_and_resume_all_stable_subjects(self):
        branches = [{'name': f'branch-{n:02d}', 'commit': {'sha': f'{n + 1:040x}'}}
                    for n in range(12)] + [{'name': 'main', 'commit': {'sha': BASE}}]
        first = self.independent_process(branches=branches, checkpoint_at='2026-12-12T00:00:00Z')
        second = self.independent_process(branches=list(reversed(branches)),
                                          checkpoint_at='2026-12-12T00:01:00Z')
        self.assertNotEqual(first['pid'], second['pid'])
        self.assertEqual(second['old'], first['receipt']['queue_commit'])
        self.assertEqual(first['result']['continuation_status'], 'start')
        self.assertEqual(second['result']['continuation_status'], 'resumed')
        self.assertEqual(second['ref_reads'][:2], ['branch-07', 'branch-08'])
        reached = {row['ref'] for out in (first, second) for row in out['result']['subjects']
                   if row.get('refs_stable')}
        self.assertEqual(reached, {row['name'] for row in branches})

    def test_new_process_recognizes_already_published_state_without_another_commit(self):
        first = self.independent_process(branches=[{'name': 'main', 'commit': {'sha': BASE}}],
                                          checkpoint_at='2026-12-12T00:00:00Z')
        replay = self.independent_process(replay_observation=first['result'])
        self.assertNotEqual(first['pid'], replay['pid'])
        self.assertFalse(replay['receipt']['changed'])
        self.assertEqual(first['receipt']['queue_commit'], replay['receipt']['queue_commit'])

    def test_independent_persisted_restart_invalidates_pr_head_and_base_drift(self):
        branches = [{'name': 'main', 'commit': {'sha': BASE}}]
        pr = {'number': 7, 'draft': False,
              'head': {'repo': {'id': 10}, 'sha': SHA, 'ref': 'feature'},
              'base': {'repo': {'id': 10}, 'sha': BASE, 'ref': 'main'}}
        first = self.independent_process(branches=branches, prs=[pr],
                                          checkpoint_at='2026-12-12T00:00:00Z')
        for minute, (ref, reason) in enumerate(
                [('feature', 'head_ref_changed'), ('main', 'base_ref_changed')], 1):
            result = self.independent_process(branches=branches, prs=[pr], refs={ref: 'd' * 40},
                                              checkpoint_at=f'2026-12-12T00:0{minute}:00Z')
            self.assertNotEqual(result['pid'], first['pid'])
            self.assertEqual(result['result']['continuation_status'], 'restart_cursor_unverified')
            row = next(s for s in result['result']['subjects'] if s['kind'] == 'pr')
            self.assertEqual(row['hold_reason'], reason)
            self.assertFalse(row['refs_stable'])
            self.assertEqual(row['runs'], [])


if __name__ == '__main__':
    unittest.main()
