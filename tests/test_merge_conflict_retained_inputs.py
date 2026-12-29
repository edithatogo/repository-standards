"""Bounded read-only reacquisition, with real native replay in the integration test."""

import copy
import json
import shutil
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import merge_conflict_retained_inputs as retained
import test_merge_conflict_handoff_check as handoff_fixture
from merge_conflict_controller import digest, operation_key
from merge_conflict_handoff_check import HandoffError


class RetainedInputTests(unittest.TestCase):
    def setUp(self):
        fixture = handoff_fixture.HandoffEvidenceTests()
        fixture.setUp()
        args = fixture.args
        self.snap = args.pop('fresh_snapshot')
        self.residual = args.pop('residual')
        self.state = args.pop('state')
        self.key = args['expected_operation_key']
        self.snap['repository'] = 'edithatogo/project'
        self.state['items'][self.key]['snapshot']['repository'] = self.snap['repository']
        args['envelope']['items'][0]['snapshot']['repository'] = self.snap['repository']
        args['envelope']['state_sha256'] = digest(self.state)
        self.args = args
        self.api = object()
        self.directories = []

    def replay(self, *, states=None, heads=None, snapshots=None, policies=None, native=None):
        states = [self.state, self.state] if states is None else states
        heads = [self.args['expected_queue_commit']] * 2 if heads is None else heads
        snapshots = [self.snap, self.snap] if snapshots is None else snapshots
        policies = [self.args['expected_policy_sha256']] * 2 if policies is None else policies
        stores = []
        for state, head in zip(states, heads):
            stores.append(SimpleNamespace(head=head, loaded_digest=digest(state),
                                          load=lambda state=state: copy.deepcopy(state)))

        def prepare(api, snapshot, directory):
            self.directories.append(directory)
            result = self.residual if native is None else native
            target = directory / (digest({'repo': snapshot['repository_id'], 'pr': snapshot['number'],
                                          'head': snapshot['head_sha'], 'base': snapshot['base_sha']}) + '.json')
            target.write_text(json.dumps(result))
            return copy.deepcopy(result)

        with patch.object(retained, 'QueueStore', side_effect=stores), \
                patch.object(retained, 'source_identity', side_effect=policies), \
                patch.object(retained, 'observe', side_effect=copy.deepcopy(snapshots)), \
                patch.object(retained, 'prepare', side_effect=prepare):
            return retained.reacquire_public_handoff(self.api, **self.args)

    def test_matching_inputs_return_source_free_non_authorizing_receipt(self):
        result = self.replay()
        self.assertEqual(result['status'], 'retained_inputs_replayed')
        self.assertEqual(result['operation_key'], self.key)
        self.assertEqual(result['residual_sha256'], digest(self.residual))
        self.assertEqual(result['envelope_sha256'], digest(self.args['envelope']))
        self.assertEqual(result['fresh_snapshot_sha256'], digest(self.snap))
        for flag in ('execution_claimed', 'inference_authorized', 'write_authorized',
                     'merge_authorized', 'atomic_freshness_verified', 'source_retention_guaranteed'):
            self.assertIs(result[flag], False)
        self.assertNotIn('snapshot', result)
        self.assertNotIn('residual', result)
        self.assertEqual(len(self.directories), 1)
        self.assertFalse(self.directories[0].exists())

    def test_missing_or_changed_queue_ref_prevents_acquisition(self):
        for head in (None, 'f' * 40):
            with self.subTest(head=head):
                with self.assertRaises(HandoffError):
                    self.replay(heads=[head])
        self.assertEqual(self.directories, [])

    def test_policy_mismatch_prevents_acquisition(self):
        with self.assertRaises(HandoffError):
            self.replay(policies=['f' * 64])
        self.assertEqual(self.directories, [])

    def test_wrong_owner_or_private_scope_prevents_acquisition(self):
        for changed in (dict(repository='other/project'), dict(private=True)):
            with self.subTest(changed=changed):
                original = copy.deepcopy(self.state)
                self.state['items'][self.key]['snapshot'].update(changed)
                self.args['envelope']['state_sha256'] = digest(self.state)
                with self.assertRaises(HandoffError):
                    self.replay()
                self.state = original
        self.assertEqual(self.directories, [])

    def test_new_hold_before_replay_prevents_acquisition(self):
        with self.assertRaises(HandoffError):
            self.replay(snapshots=[dict(self.snap, hold_label=True)])
        self.assertEqual(self.directories, [])

    def test_changed_queue_during_replay_refuses_receipt(self):
        with self.assertRaises(HandoffError):
            self.replay(heads=[self.args['expected_queue_commit'], 'f' * 40])
        self.assertFalse(self.directories[0].exists())

    def test_changed_pr_during_replay_refuses_receipt(self):
        for changed in (dict(base_sha='f' * 40), dict(draft=True), dict(private=True)):
            with self.subTest(changed=changed):
                with self.assertRaises(HandoffError):
                    self.replay(snapshots=[self.snap, dict(self.snap, **changed)])
        self.assertTrue(all(not path.exists() for path in self.directories))

    def test_policy_changed_during_replay_refuses_receipt(self):
        with self.assertRaises(HandoffError):
            self.replay(policies=[self.args['expected_policy_sha256'], 'f' * 64])
        self.assertFalse(self.directories[0].exists())

    def test_deterministic_candidate_or_hard_hold_is_not_a_replayed_residual(self):
        for changed in (dict(disposition='candidate_tree'), dict(hold_category='hard'),
                        dict(reason='protected_path'), dict(ancestor_sha=None)):
            with self.subTest(changed=changed):
                with self.assertRaises(HandoffError):
                    self.replay(native=dict(self.residual, **changed))

    def test_missing_native_receipt_is_refused(self):
        with patch.object(retained, 'QueueStore', return_value=SimpleNamespace(
                head=self.args['expected_queue_commit'], loaded_digest=digest(self.state),
                load=lambda: self.state)), \
                patch.object(retained, 'source_identity', return_value=self.args['expected_policy_sha256']), \
                patch.object(retained, 'observe', return_value=self.snap), \
                patch.object(retained, 'prepare', return_value=self.residual):
            with self.assertRaises(HandoffError):
                retained.reacquire_public_handoff(self.api, **self.args)

    def test_mismatched_native_receipt_is_refused(self):
        def prepare(api, snapshot, directory):
            target = directory / (digest({'repo': snapshot['repository_id'], 'pr': snapshot['number'],
                                          'head': snapshot['head_sha'], 'base': snapshot['base_sha']}) + '.json')
            target.write_text(json.dumps(dict(self.residual, reason='protected_path')))
            return self.residual

        with patch.object(retained, 'QueueStore', return_value=SimpleNamespace(
                head=self.args['expected_queue_commit'], loaded_digest=digest(self.state),
                load=lambda: self.state)), \
                patch.object(retained, 'source_identity', return_value=self.args['expected_policy_sha256']), \
                patch.object(retained, 'observe', return_value=self.snap), \
                patch.object(retained, 'prepare', side_effect=prepare):
            with self.assertRaisesRegex(HandoffError, 'native_receipt_mismatch'):
                retained.reacquire_public_handoff(self.api, **self.args)

    def test_same_commit_but_changed_queue_bytes_refuse_receipt(self):
        changed = copy.deepcopy(self.state)
        changed['items'][self.key]['attempts'] = 2
        with self.assertRaises(HandoffError):
            self.replay(states=[self.state, changed])
        self.assertFalse(self.directories[0].exists())

    def test_malformed_handoff_prevents_acquisition(self):
        self.args['envelope']['items'] *= 2
        with self.assertRaises(HandoffError):
            self.replay()
        self.assertEqual(self.directories, [])


class NativeRetainedInputTests(unittest.TestCase):
    def test_actual_producer_queue_and_native_resolver_replay(self):
        # Provider transport and remote fetch are the only replaced boundaries.
        from merge_conflict_controller import empty_state, normalize, reconcile
        from merge_conflict_github import _agent_handoff, _agent_handoffs, source_identity
        from merge_conflict_tree import run
        import test_merge_conflict_controller as controller_fixture
        import test_merge_conflict_github as github_fixture
        import test_merge_conflict_tree as tree_fixture

        fixture = tree_fixture.TreeAdapterTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        path = 'src/options.json'
        ancestor = fixture.commit({path: b'{"a":0}\n'})
        head = fixture.commit({path: b'{"a":1}\n'}, ancestor)
        base = fixture.commit({path: b'{"a":2}\n'}, ancestor)
        fixture.refs(head, base)
        repo, pr = controller_fixture.fixture()
        repo['nameWithOwner'] = 'edithatogo/project'
        pr.update(headRefOid=head, baseRefOid=base, headRef={'target': {'oid': head}},
                  baseRef={'name': 'main', 'target': {'oid': base}}, state='OPEN')
        snapshot = normalize(repo, pr)
        policy = source_identity()
        key = operation_key(snapshot, policy)
        native = run(repo=fixture.repo, head=head, base=base, allowed_paths=[path],
                     output=fixture.output)
        self.assertEqual(native['hold_category'], 'semantic')
        state = empty_state()
        outcome = reconcile(snapshot, observe=lambda _: snapshot, prepare=lambda _: native,
                            state=state, policy_digest=policy)
        envelope = _agent_handoffs()
        envelope['items'].append(_agent_handoff(snapshot, outcome, state, policy))
        queue = github_fixture.QueueTests().load_responses(state=state)
        envelope.update(queue_persistence_observed=True, queue_commit='a' * 40,
                        state_sha256=digest(state))
        observation = {'repository': {**repo, 'pullRequest': pr}}
        api = github_fixture.FakeAPI(queue + [observation] + queue + [observation])
        api.token = 'fixture-read-only'

        def acquire(snap, destination, token):
            self.assertEqual(snap, snapshot)
            shutil.copytree(fixture.repo, destination)

        with patch('merge_conflict_github.acquire', side_effect=acquire):
            receipt = retained.reacquire_public_handoff(
                api, envelope=envelope, expected_queue_commit='a' * 40,
                expected_policy_sha256=policy, expected_operation_key=key,
                expected_repository_id=repo['databaseId'])
        self.assertEqual(receipt['residual_sha256'], digest(native))
        self.assertEqual(receipt['status'], 'retained_inputs_replayed')
        self.assertEqual(api.responses, [])
        self.assertTrue(all(call[0] == 'GET' or call[0].startswith('query(') for call in api.calls))
        self.assertEqual(fixture.git('rev-parse', 'refs/heads/main'), base)
        self.assertEqual(fixture.git('rev-parse', 'refs/heads/feature'), head)


if __name__ == '__main__':
    unittest.main()
