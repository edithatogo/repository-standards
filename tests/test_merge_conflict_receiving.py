"""Receiving checks use actual retained Git bundles; callbacks are fixture oracles."""
from copy import deepcopy
import hashlib
import json
import unittest

import merge_conflict_receiving as receiving
from merge_conflict_controller import canonical, operation_key
import test_merge_conflict_tree as fixture
import test_merge_conflict_proposal as producer_fixture


class RetainedReceivingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture.TreeAdapterTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.directory = self.fixture.root / 'retained'
        self.directory.mkdir(mode=0o700)
        self.original = {'src/options.json': b'{"value":0}\n',
                         'left.txt': b'old left\n', 'right.txt': b'old right\n'}
        self.head_files = {**self.original, 'src/options.json': b'{"value":1}\n',
                           'left.txt': b'new left\n'}
        self.base_files = {**self.original, 'src/options.json': b'{"value":2}\n',
                           'right.txt': b'new right\n'}
        self.result_files = {**self.head_files, 'src/options.json': b'{"value":3}\n',
                             'right.txt': b'new right\n'}
        self.checked = []

    def build(self, *, files=None, parents=None):
        f = self.fixture
        self.ancestor = f.commit(self.original, empty_directory=True)
        self.head = f.commit(self.head_files, self.ancestor, empty_directory=True)
        self.base = f.commit(self.base_files, self.ancestor, empty_directory=True)
        self.commit = f.commit(files or self.result_files, *(parents or (self.head, self.base)),
                               empty_directory=True)
        self.tree = f.git('rev-parse', self.commit + '^{tree}')
        f.git('update-ref', 'refs/retention/candidate', self.commit)
        f.git('bundle', 'create', str(self.directory / 'candidate.bundle'),
              'refs/retention/candidate')
        self.snapshot = dict(repository='edithatogo/project', repository_id=42,
                             private=False, archived=False, number=7, head_sha=self.head,
                             head_ref_sha=self.head, head_repository_id=42,
                             pr_base_sha=self.base, base_sha=self.base, base_ref='main',
                             draft=False, hold_label=False, labels_incomplete=False,
                             mergeable='CONFLICTING', merge_state='DIRTY', review_decision=None)
        self.policy, self.queue = 'b' * 64, 'c' * 40
        key = operation_key(self.snapshot, self.policy)
        content = (files or self.result_files)['src/options.json']
        envelopes = [{'path': 'src/options.json', 'content': content.decode(),
                      'content_sha256': hashlib.sha256(content).hexdigest(),
                      'input_sha256': {name: hashlib.sha256(values['src/options.json']).hexdigest()
                          for name, values in (('ancestor', self.original), ('head', self.head_files),
                                               ('base', self.base_files))}}]
        envelope_digest = hashlib.sha256(canonical(envelopes)).hexdigest()
        proposal = {'schema_version': 1, 'status': 'proposal_prepared',
                    'operation_key': key, 'policy_sha256': self.policy, 'queue_commit': self.queue,
                    'candidate_tree_sha': self.tree, 'candidate_envelopes_sha256': envelope_digest,
                    'candidate_commit_sha': self.commit, 'repository_id': 42,
                    'head_sha': self.head, 'base_sha': self.base, 'ancestor_sha': self.ancestor,
                    'proposal_calls': 1, 'requires_independent_verification': True,
                    **dict.fromkeys(receiving.PROPOSAL_AUTHORITY_FLAGS, False)}
        raw = canonical(proposal)
        (self.directory / 'proposal.json').write_bytes(raw)
        bundle = (self.directory / 'candidate.bundle').read_bytes()
        self.manifest = dict(schema_version=1, kind='merge_conflict_candidate', repository_id=42,
                             operation_key=key, queue_commit=self.queue, policy_sha256=self.policy,
                             head_sha=self.head, base_sha=self.base, ancestor_sha=self.ancestor,
                             candidate_tree_sha=self.tree, candidate_commit_sha=self.commit,
                             bundle_sha256=hashlib.sha256(bundle).hexdigest(), bundle_bytes=len(bundle),
                             proposal_receipt_sha256=hashlib.sha256(raw).hexdigest(),
                             proposal_receipt_bytes=len(raw),
                             candidate_envelopes_sha256=envelope_digest, proposal_calls=1)
        self.save_manifest()
        for path in self.directory.iterdir():
            path.chmod(0o600)

    def save_manifest(self):
        raw = canonical(self.manifest)
        (self.directory / 'manifest.json').write_bytes(raw)
        (self.directory / 'manifest.json').chmod(0o600)
        self.manifest_digest = hashlib.sha256(raw).hexdigest()

    def verifier(self, tree, files, read_blob):
        self.checked.append(tree)
        self.assertEqual(tree, self.tree)
        self.assertIn('empty', files)
        with self.assertRaises(TypeError):
            files['unrelated'] = ('100644', 'blob', 'f' * 40)
        return {'preserve_sides': read_blob('left.txt') == b'new left\n'
                and read_blob('right.txt') == b'new right\n',
                'combined_value': json.loads(read_blob('src/options.json')) == {'value': 3}}

    def receive(self, **changes):
        options = dict(retention_directory=self.directory,
                       expected_manifest_sha256=self.manifest_digest, snapshot=self.snapshot,
                       policy_sha256=self.policy, queue_commit=self.queue,
                       observe=lambda: deepcopy(self.snapshot), verifier=self.verifier,
                       verifier_identity='fixture-independent-oracle',
                       required_checks=('preserve_sides', 'combined_value'))
        options.update(changes)
        result = receiving.receive_candidate(**options)
        for name in receiving.AUTHORITY_FLAGS:
            self.assertIs(result[name], False)
        self.assertTrue(all(path.exists() for path in self.directory.iterdir()))
        return result

    def test_actual_bundle_replays_full_tree_and_separate_behavioral_checks(self):
        self.build()
        before = {p.name: p.read_bytes() for p in self.directory.iterdir()}
        result = self.receive()
        self.assertEqual(result['status'], 'verified_snapshot')
        self.assertTrue(result['structural_verification_passed'])
        self.assertTrue(result['behavioral_checks_passed'])
        self.assertTrue(result['freshness_bracket_matched'])
        self.assertTrue(result['temporary_store_removed'])
        self.assertEqual(result['candidate_tree_sha'], self.tree)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.directory.iterdir()})
        self.assertEqual(self.checked, [self.tree])

    def test_actual_producer_retention_is_consumed_after_producer_cleanup(self):
        producer = producer_fixture.ProposalAdapterTests()
        producer.setUp()
        self.addCleanup(producer.doCleanups)
        producer.build()
        directory = producer.destination()
        result = producer.execute(retention_directory=directory)
        self.tree = result['candidate_tree_sha']
        received = receiving.receive_candidate(
            retention_directory=directory, expected_manifest_sha256=result['retained_manifest_sha256'],
            snapshot=producer.snapshot, policy_sha256=producer.policy,
            queue_commit=producer.args['expected_queue_commit'], observe=lambda: deepcopy(producer.snapshot),
            verifier=self.verifier, verifier_identity='fixture-independent-oracle',
            required_checks=('preserve_sides', 'combined_value'))
        self.assertEqual(received['status'], 'verified_snapshot')
        self.assertEqual(received['candidate_commit_sha'], result['candidate_commit_sha'])
        self.assertTrue(result['temporary_store_removed'])
        self.assertTrue(received['temporary_store_removed'])
        self.assertTrue(received['behavioral_checks_passed'])
        for name in receiving.AUTHORITY_FLAGS:
            self.assertIs(received[name], False)

    def test_wrong_manifest_or_bundle_digest_never_reaches_behavior(self):
        self.build()
        result = self.receive(expected_manifest_sha256='a' * 64)
        self.assertEqual(result['reason'], 'manifest_digest_mismatch')
        bundle = self.directory / 'candidate.bundle'
        bundle.write_bytes(bundle.read_bytes() + b'changed')
        self.assertEqual(self.receive()['reason'], 'bundle_digest_mismatch')
        self.assertEqual(self.checked, [])

    def test_wrong_source_binding_is_a_hold(self):
        self.build()
        snapshot = dict(self.snapshot, number=8)
        result = self.receive(snapshot=snapshot, observe=lambda: snapshot)
        self.assertEqual(result['reason'], 'source_binding_mismatch')
        self.assertEqual(self.checked, [])

    def test_candidate_with_unrelated_changes_is_rejected_natively(self):
        self.build(files={**self.result_files, 'left.txt': b'lost head change\n'})
        result = self.receive()
        self.assertEqual(result['reason'], 'candidate_tree_mismatch')
        self.assertFalse(result['structural_verification_passed'])
        self.assertEqual(self.checked, [])

    def test_wrong_candidate_parents_are_rejected(self):
        self.build()
        changed = self.fixture.commit(self.result_files, self.base, self.head, empty_directory=True)
        (self.directory / 'candidate.bundle').unlink()
        self.fixture.git('update-ref', 'refs/retention/candidate', changed)
        self.fixture.git('bundle', 'create', str(self.directory / 'candidate.bundle'),
                         'refs/retention/candidate')
        bundle = (self.directory / 'candidate.bundle').read_bytes()
        (self.directory / 'candidate.bundle').chmod(0o600)
        self.manifest.update(candidate_commit_sha=changed, bundle_bytes=len(bundle),
                             bundle_sha256=hashlib.sha256(bundle).hexdigest())
        proposal_path = self.directory / 'proposal.json'
        proposal = json.loads(proposal_path.read_bytes())
        proposal['candidate_commit_sha'] = changed
        raw = canonical(proposal)
        proposal_path.write_bytes(raw)
        self.manifest.update(proposal_receipt_sha256=hashlib.sha256(raw).hexdigest(),
                             proposal_receipt_bytes=len(raw))
        self.save_manifest()
        self.assertEqual(self.receive()['reason'], 'candidate_commit_mismatch')

    def test_same_tree_invented_ancestor_does_not_receive(self):
        self.build()
        self.manifest['ancestor_sha'] = self.head
        proposal_path = self.directory / 'proposal.json'
        proposal = json.loads(proposal_path.read_bytes())
        proposal['ancestor_sha'] = self.head
        raw = canonical(proposal)
        proposal_path.write_bytes(raw)
        self.manifest.update(proposal_receipt_sha256=hashlib.sha256(raw).hexdigest(),
                             proposal_receipt_bytes=len(raw))
        self.save_manifest()
        self.assertEqual(self.receive()['reason'], 'ancestor_binding_mismatch')

    def test_failed_or_missing_behavioral_check_preserves_negative_result(self):
        self.build()
        result = self.receive(verifier=lambda *args: {'preserve_sides': True, 'combined_value': False})
        self.assertEqual(result['status'], 'hold')
        self.assertEqual(result['reason'], 'behavioral_check_failed')
        self.assertTrue(result['structural_verification_passed'])
        self.assertFalse(result['behavioral_checks_passed'])
        self.assertEqual(result['checks']['combined_value'], False)
        self.assertEqual(self.receive(verifier=lambda *args: {'preserve_sides': True})['reason'],
                         'invalid_verifier_result')

    def test_superseded_before_verification_skips_behavior(self):
        self.build()
        changed = dict(self.snapshot, base_sha='f' * 40)
        result = self.receive(observe=lambda: changed)
        self.assertEqual(result['status'], 'superseded')
        self.assertEqual(result['reason'], 'source_superseded')
        self.assertFalse(result['freshness_bracket_matched'])
        self.assertEqual(self.checked, [])

    def test_superseded_after_checks_retains_results_without_receiving(self):
        self.build()
        observations = iter((self.snapshot, dict(self.snapshot, head_sha='f' * 40,
                                                  head_ref_sha='f' * 40)))
        result = self.receive(observe=lambda: next(observations))
        self.assertEqual(result['status'], 'superseded')
        self.assertTrue(result['structural_verification_passed'])
        self.assertTrue(result['behavioral_checks_passed'])
        self.assertFalse(result['freshness_bracket_matched'])

    def test_new_hold_or_unknown_metadata_never_counts_as_fresh(self):
        self.build()
        for changes in ({'draft': True}, {'hold_label': True}, {'mergeable': 'UNKNOWN'},
                        {'review_decision': 'CHANGES_REQUESTED'}, {'private': True}):
            with self.subTest(changes=changes):
                result = self.receive(observe=lambda: dict(self.snapshot, **changes))
                self.assertEqual(result['status'], 'hold')
                self.assertFalse(result['freshness_bracket_matched'])
        self.assertEqual(self.checked, [])

    def test_protected_changes_require_exact_independent_review_scope(self):
        self.original['tests/check.json'] = b'{"oracle":0}\n'
        self.head_files['tests/check.json'] = b'{"oracle":0}\n'
        self.base_files['tests/check.json'] = b'{"oracle":1}\n'
        self.result_files['tests/check.json'] = b'{"oracle":1}\n'
        self.build()
        result = self.receive()
        self.assertEqual(result['reason'], 'protected_path_review_required')
        self.assertEqual(self.checked, [])
        result = self.receive(reviewed_protected_paths=('tests', 'tests/check.json'))
        self.assertEqual(result['status'], 'verified_snapshot')

    def test_proposal_receipt_digest_and_authority_are_not_trusted(self):
        self.build()
        path = self.directory / 'proposal.json'
        path.write_bytes(path.read_bytes() + b' ')
        self.assertEqual(self.receive()['reason'], 'proposal_digest_mismatch')
        proposal = json.loads(path.read_bytes())
        proposal['write_authorized'] = True
        raw = canonical(proposal)
        path.write_bytes(raw)
        self.manifest['proposal_receipt_sha256'] = hashlib.sha256(raw).hexdigest()
        self.manifest['proposal_receipt_bytes'] = len(raw)
        self.save_manifest()
        self.assertEqual(self.receive()['reason'], 'proposal_binding_mismatch')

    def test_envelope_digest_is_recomputed_from_actual_candidate_and_source(self):
        self.build()
        path = self.directory / 'proposal.json'
        proposal = json.loads(path.read_bytes())
        proposal['candidate_envelopes_sha256'] = 'f' * 64
        raw = canonical(proposal)
        path.write_bytes(raw)
        self.manifest.update(candidate_envelopes_sha256='f' * 64,
                             proposal_receipt_sha256=hashlib.sha256(raw).hexdigest(),
                             proposal_receipt_bytes=len(raw))
        self.save_manifest()
        result = self.receive()
        self.assertEqual(result['reason'], 'candidate_envelopes_mismatch')
        self.assertEqual(self.checked, [])

    def test_verifier_exception_has_fixed_diagnostic(self):
        self.build()
        def fail(*args):
            raise RuntimeError('private source must not escape')
        result = self.receive(verifier=fail)
        self.assertEqual(result['reason'], 'verifier_failed')
        self.assertNotIn('private source', str(result))

    def test_observer_exception_cannot_supply_diagnostic_text(self):
        self.build()
        def fail():
            raise receiving.ReceivingError('private observation must not escape')
        result = self.receive(observe=fail)
        self.assertEqual(result['reason'], 'fresh_observation_unavailable_or_ineligible')
        self.assertNotIn('private observation', str(result))

    def test_verifier_cannot_change_the_selected_check_names(self):
        self.build()
        required = ['preserve_sides', 'combined_value']
        def changed(*args):
            required.clear()
            return {}
        result = self.receive(required_checks=required, verifier=changed)
        self.assertEqual(result['reason'], 'invalid_verifier_result')
        self.assertFalse(result['behavioral_checks_passed'])


if __name__ == '__main__':
    unittest.main()
