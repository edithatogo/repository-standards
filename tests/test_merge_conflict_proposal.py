"""Native Git adapter tests with explicit synthetic replacement callbacks.

Provider transport/fetch and proposal output are fixtures. No model is invoked.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

import merge_conflict_proposal as proposal
from merge_conflict_controller import digest, empty_state, normalize, operation_key, reconcile
from merge_conflict_github import _agent_handoff, _agent_handoffs, source_identity
from merge_conflict_handoff_check import HandoffError
from merge_conflict_tree import run, _result
import test_merge_conflict_controller as controller_fixture
import test_merge_conflict_github as github_fixture
import test_merge_conflict_tree as tree_fixture


class ProposalAdapterTests(unittest.TestCase):
    def setUp(self):
        self.fixture = tree_fixture.TreeAdapterTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.destinations = []
        self.requests = []
        self.path = 'src/options.json'
        self.original = {self.path: b'{"value":0}\n', 'left.txt': b'old left\n', 'right.txt': b'old right\n'}
        self.head_files = {**self.original, self.path: b'{"value":1}\n', 'left.txt': b'new left\n'}
        self.base_files = {**self.original, self.path: b'{"value":2}\n', 'right.txt': b'new right\n'}

    def build(self, *, force_semantic=False):
        f = self.fixture
        self.ancestor = f.commit(self.original, empty_directory=True)
        self.head = f.commit(self.head_files, self.ancestor, empty_directory=True)
        self.base = f.commit(self.base_files, self.ancestor, empty_directory=True)
        f.refs(self.head, self.base)
        repo, pr = controller_fixture.fixture()
        repo['nameWithOwner'] = 'edithatogo/project'
        pr.update(headRefOid=self.head, baseRefOid=self.base, headRef={'target': {'oid': self.head}},
                  baseRef={'name': 'main', 'target': {'oid': self.base}}, state='OPEN')
        self.snapshot = normalize(repo, pr)
        self.policy = source_identity()
        key = operation_key(self.snapshot, self.policy)
        native = run(repo=f.repo, head=self.head, base=self.base, allowed_paths=list(self.original), output=f.output)
        if force_semantic:
            # A fabricated/stale producer classification must not cause the
            # adapter to ignore what the exact native replay actually finds.
            native = _result(self.head, self.base, reason='json_value_conflict', category='semantic')
            native['ancestor_sha'] = self.ancestor
        self.state = empty_state()
        outcome = reconcile(self.snapshot, observe=lambda _: self.snapshot, prepare=lambda _: native,
                            state=self.state, policy_digest=self.policy)
        envelope = _agent_handoffs()
        envelope['items'].append(_agent_handoff(self.snapshot, outcome, self.state, self.policy))
        envelope.update(queue_persistence_observed=True, queue_commit='a' * 40, state_sha256=digest(self.state))
        self.observation = {'repository': {**repo, 'pullRequest': pr}}
        self.args = dict(envelope=envelope, expected_queue_commit='a' * 40,
                         expected_policy_sha256=self.policy, expected_operation_key=key,
                         expected_repository_id=repo['databaseId'])

    def acquire(self, snapshot, destination, token):
        self.assertEqual(snapshot, self.snapshot)
        self.destinations.append(Path(destination))
        shutil.copytree(self.fixture.repo, destination)

    def replacement(self, request):
        self.assertTrue(self.destinations[-1].is_dir())
        self.requests.append(deepcopy(request))
        self.assertEqual(request['inputs'], {'ancestor': b'{"value":0}\n',
                                            'head': b'{"value":1}\n', 'base': b'{"value":2}\n'})
        return '{"value":3}\n'  # Authored fixture output, not model-generated.

    def execute(self, callback=None, *, after=None, before=None, state_after=None, policies=None,
                retention_directory=None):
        queue = github_fixture.QueueTests().load_responses(state=self.state)
        tail = github_fixture.QueueTests().load_responses(state=state_after or self.state)
        api = github_fixture.FakeAPI(queue + [before or self.observation] + tail + [after or self.observation])
        api.token = 'fixture-read-only'
        with patch.object(proposal, 'acquire', side_effect=self.acquire), \
                patch.object(proposal, 'source_identity', side_effect=policies or [self.policy, self.policy]):
            try:
                result = proposal.propose_public_handoff(
                    api, **self.args, propose=callback or self.replacement,
                    retention_directory=retention_directory)
            finally:
                self.assertTrue(all(not path.parent.exists() for path in self.destinations))
        self.assertEqual(api.responses, [])
        self.assertTrue(all(call[0] == 'GET' or call[0].startswith('query(') for call in api.calls))
        for flag in proposal.AUTHORITY_FLAGS:
            self.assertIs(result[flag], False)
        return result

    def test_actual_bytes_survive_callback_and_candidate_preserves_both_native_sides(self):
        self.build()
        before = self.fixture.git('show-ref')
        result = self.execute()
        expected = {**self.original, self.path: b'{"value":3}\n',
                    'left.txt': b'new left\n', 'right.txt': b'new right\n'}
        commit = self.fixture.commit(expected, self.head, self.base, empty_directory=True)
        self.assertEqual(result['candidate_tree_sha'], self.fixture.git('rev-parse', commit + '^{tree}'))
        self.assertEqual(self.fixture.git('show-ref'), before)
        self.assertEqual(result['status'], 'proposal_prepared')
        self.assertEqual(result['proposal_calls'], 1)
        self.assertTrue(result['temporary_store_removed'])
        self.assertTrue(result['freshness_bracket_matched'])
        self.assertNotIn('src/options.json', str(result))
        self.assertNotIn('"value"', str(result))

    def test_mixed_structural_and_semantic_conflicts_call_only_for_semantic_path(self):
        extra = 'src/automatic.json'
        self.original[extra] = b'{"a":0,"b":0}\n'
        self.head_files[extra] = b'{"a":1,"b":0}\n'
        self.base_files[extra] = b'{"a":0,"b":2}\n'
        self.build()
        result = self.execute()
        self.assertEqual(result['proposal_calls'], 1)
        self.assertEqual(result['conflicted_paths'], 2)
        self.assertEqual([r['path'] for r in self.requests], [self.path])

    def test_invalid_abstained_or_oversized_output_cleans_store(self):
        self.build()
        for value in (None, {}, 'not json', '{"a":1,"a":2}', '<<<<<<< conflict\n', 'x' * (128 * 1024 + 1)):
            with self.subTest(value_type=type(value).__name__), self.assertRaises(HandoffError):
                self.execute(lambda request, value=value: value)

    def test_callback_exception_is_fixed_diagnostic_with_cleanup(self):
        self.build()
        def failed(request):
            raise RuntimeError('private callback details must not escape')
        with self.assertRaisesRegex(HandoffError, '^proposal_callback_unavailable$'):
            self.execute(failed)

    def test_callback_cannot_change_original_input_binding(self):
        self.build()
        def mutate(request):
            request['inputs']['head'] = b'changed caller copy'
            request['path'] = 'another.json'
            return '{"value":3}\n'
        self.assertEqual(self.execute(mutate)['status'], 'proposal_prepared')

    def test_stale_before_acquisition_never_calls_proposal(self):
        self.build()
        changed = deepcopy(self.observation)
        changed['repository']['pullRequest']['isDraft'] = True
        with self.assertRaises(HandoffError):
            self.execute(before=changed)
        self.assertEqual(self.destinations, [])
        self.assertEqual(self.requests, [])

    def test_stale_postproposal_observation_or_queue_refuses_receipt(self):
        self.build()
        changed = deepcopy(self.observation)
        changed['repository']['pullRequest']['baseRef']['target']['oid'] = 'f' * 40
        with self.assertRaises(HandoffError):
            self.execute(after=changed)
        changed_state = deepcopy(self.state)
        changed_state['items'][self.args['expected_operation_key']]['attempts'] = 2
        with self.assertRaises(HandoffError):
            self.execute(state_after=changed_state)
        with self.assertRaises(HandoffError):
            self.execute(policies=[self.policy, 'f' * 64])

    def test_mixed_protected_conflict_prevents_any_callback(self):
        protected = 'tests/contract.json'
        self.original[protected] = b'{"value":0}\n'
        self.head_files[protected] = b'{"value":1}\n'
        self.base_files[protected] = b'{"value":2}\n'
        self.build(force_semantic=True)
        with self.assertRaises(HandoffError):
            self.execute()
        self.assertEqual(self.requests, [])

    def test_clear_native_pair_never_calls_proposal_even_if_handoff_claims_semantic(self):
        self.base_files[self.path] = self.original[self.path]
        self.build(force_semantic=True)
        with self.assertRaisesRegex(HandoffError, '^semantic_residual_required$'):
            self.execute()
        self.assertEqual(self.requests, [])

    def test_nonconflicting_protected_changes_remain_visible_for_independent_review(self):
        self.original['tests/check.json'] = b'{"unchanged":0}\n'
        self.head_files['tests/check.json'] = b'{"unchanged":0}\n'
        self.base_files['tests/check.json'] = b'{"unchanged":1}\n'
        self.build()
        result = self.execute()
        self.assertTrue(result['requires_protected_path_review'])
        self.assertGreater(result['protected_changed_path_count'], 0)
        self.assertFalse(result['consumer_verification_passed'])
        self.assertNotIn('tests/check.json', str(result))

    def destination(self, name='retained'):
        directory = self.fixture.root / name
        directory.mkdir(mode=0o700)
        return directory

    def test_retained_bundle_reconstructs_exact_candidate_and_sources_after_cleanup(self):
        self.build()
        directory = self.destination()
        before = self.fixture.git('show-ref')
        result = self.execute(retention_directory=directory)
        self.assertEqual({p.name for p in directory.iterdir()},
                         {'candidate.bundle', 'proposal.json', 'manifest.json'})
        manifest_bytes = (directory / 'manifest.json').read_bytes()
        manifest = json.loads(manifest_bytes)
        receipt_bytes = (directory / 'proposal.json').read_bytes()
        receipt = json.loads(receipt_bytes)
        bundle = (directory / 'candidate.bundle').read_bytes()
        self.assertEqual(result['retained_manifest_sha256'], hashlib.sha256(manifest_bytes).hexdigest())
        self.assertEqual(manifest['proposal_receipt_sha256'], hashlib.sha256(receipt_bytes).hexdigest())
        self.assertEqual(manifest['bundle_sha256'], hashlib.sha256(bundle).hexdigest())
        self.assertEqual(manifest['bundle_bytes'], len(bundle))
        self.assertEqual(manifest['proposal_receipt_bytes'], len(receipt_bytes))
        self.assertEqual(manifest['head_sha'], self.head)
        self.assertEqual(manifest['base_sha'], self.base)
        self.assertEqual(manifest['ancestor_sha'], self.ancestor)
        self.assertEqual(manifest['candidate_tree_sha'], result['candidate_tree_sha'])
        self.assertEqual(manifest['operation_key'], self.args['expected_operation_key'])
        self.assertEqual(receipt['candidate_commit_sha'], manifest['candidate_commit_sha'])
        self.assertEqual(receipt['candidate_tree_sha'], manifest['candidate_tree_sha'])
        self.assertTrue(result['candidate_retained'])
        self.assertNotIn('temporary_store_removed', receipt)
        for path in directory.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        verification = tree_fixture.TreeAdapterTests()
        verification.setUp()
        self.addCleanup(verification.doCleanups)
        verification.git('bundle', 'verify', str(directory / 'candidate.bundle'))
        verification.git('bundle', 'unbundle', str(directory / 'candidate.bundle'))
        commit = manifest['candidate_commit_sha']
        self.assertEqual(verification.git('show', '-s', '--format=%P', commit), self.head + ' ' + self.base)
        self.assertEqual(verification.git('rev-parse', commit + '^{tree}'), result['candidate_tree_sha'])
        self.assertEqual(verification.git('merge-base', self.head, self.base), self.ancestor)
        self.assertEqual(verification.git('show', commit + ':' + self.path), '{"value":3}')
        self.assertEqual(verification.git('show', commit + ':left.txt'), 'new left')
        self.assertEqual(verification.git('show', commit + ':right.txt'), 'new right')
        self.assertEqual(self.fixture.git('show-ref'), before)

    def test_retention_is_deterministic_and_preserves_existing_destinations(self):
        self.build()
        first = self.destination('first')
        second = self.destination('second')
        a = self.execute(retention_directory=first)
        b = self.execute(retention_directory=second)
        self.assertEqual(a['retained_manifest_sha256'], b['retained_manifest_sha256'])
        for path in first.iterdir():
            self.assertEqual(path.read_bytes(), (second / path.name).read_bytes())
        before = {p.name: p.read_bytes() for p in first.iterdir()}
        self.requests.clear()
        with self.assertRaisesRegex(HandoffError, '^unsafe_retention_directory$'):
            self.execute(retention_directory=first)
        self.assertEqual(self.requests, [])
        self.assertEqual(before, {p.name: p.read_bytes() for p in first.iterdir()})

    def test_unsafe_retention_path_is_rejected_before_any_proposal(self):
        self.build()
        directory = self.destination()
        link = self.fixture.root / 'linked'
        link.symlink_to(directory, target_is_directory=True)
        for path in (link, self.fixture.root / 'missing', directory / '..' / 'retained'):
            with self.subTest(path=str(path)), self.assertRaisesRegex(
                    HandoffError, '^unsafe_retention_directory$'):
                self.execute(retention_directory=path)
        self.assertEqual(self.requests, [])
        self.assertEqual(list(directory.iterdir()), [])

    def test_retention_budget_failure_leaves_no_completed_bundle(self):
        self.build()
        directory = self.destination()
        with patch.object(proposal, 'MAX_RETAINED_BUNDLE_BYTES', 64), \
                self.assertRaisesRegex(HandoffError, '^retained_bundle_budget$'):
            self.execute(retention_directory=directory)
        self.assertEqual(list(directory.iterdir()), [])

    def test_changed_inputs_leave_retention_destination_empty(self):
        self.build()
        directory = self.destination()
        changed = deepcopy(self.observation)
        changed['repository']['pullRequest']['baseRef']['target']['oid'] = 'f' * 40
        with self.assertRaises(HandoffError):
            self.execute(after=changed, retention_directory=directory)
        self.assertEqual(list(directory.iterdir()), [])

    def test_retention_directory_changed_during_proposal_is_not_overwritten(self):
        self.build()
        directory = self.destination()
        sentinel = directory / 'caller-data'

        def changed(request):
            result = self.replacement(request)
            sentinel.write_bytes(b'preserve caller data')
            return result

        with self.assertRaisesRegex(HandoffError, '^unsafe_retention_directory$'):
            self.execute(changed, retention_directory=directory)
        self.assertEqual(list(directory.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b'preserve caller data')

    def test_retention_sync_failure_removes_only_partial_owned_files(self):
        self.build()
        directory = self.destination()
        with patch.object(proposal.os, 'fsync', side_effect=OSError('fixture disk failure')), \
                self.assertRaises(HandoffError):
            self.execute(retention_directory=directory)
        self.assertEqual(list(directory.iterdir()), [])

    def test_retention_directory_must_be_private_for_independent_receiving(self):
        self.build()
        directory = self.destination()
        directory.chmod(0o755)
        with self.assertRaisesRegex(HandoffError, '^unsafe_retention_directory$'):
            self.execute(retention_directory=directory)
        self.assertEqual(self.requests, [])
        self.assertEqual(list(directory.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
