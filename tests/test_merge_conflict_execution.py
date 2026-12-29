"""Local composition uses real native bundles and the existing sealed-journal fixture.

Transport, coding identity and replacement callbacks are synthetic test inputs.
No model admission, inference or commissioned hosted execution is demonstrated.
"""
from copy import deepcopy
import hashlib
import json
import unittest
from unittest.mock import patch

import maintenance_state as state
import merge_conflict_execution as execution
import merge_conflict_receiving as receiving
from merge_conflict_controller import digest
from test_maintenance_state import Git, NOW
import test_merge_conflict_proposal as producer_fixture


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.producer = producer_fixture.ProposalAdapterTests()
        self.producer.setUp()
        self.addCleanup(self.producer.doCleanups)
        self.producer.build()
        self.candidate = self.producer.destination('candidate')
        self.evidence = self.producer.destination('execution')
        self.binding = dict(repository_id=self.producer.snapshot['repository_id'],
            operation_key=self.producer.args['expected_operation_key'],
            queue_commit=self.producer.args['expected_queue_commit'],
            policy_sha256=self.producer.policy, snapshot_sha256=digest(self.producer.snapshot),
            replay_sha256=digest({'fixture_replay': True}),
            residual_sha256=digest(json.loads(self.producer.fixture.output.read_bytes())),
            model_sha256=digest({'fixture_identity_not_admission': True}))
        self.api = Git(target=self.binding['repository_id'])
        self.calls = []

    def database(self):
        return state.Hosted(self.api.store())

    def assert_consumed(self):
        record, _ = self.database().reservation()
        self.assertEqual(record['state'], 'conflict_consumed')
        self.assertEqual(record['version'], 2)
        self.assertEqual(len(self.api.store().read().events), 2)
        self.assertEqual(len(self.api.tags), 3)

    def propose(self):
        self.calls.append('proposal')
        self.assert_consumed()
        def replacement(request):
            self.calls.append('replacement')
            self.assert_consumed()
            return self.producer.replacement(request)
        return self.producer.execute(replacement, retention_directory=self.candidate)

    def verifier(self, tree, files, read_blob):
        self.calls.append('behavior')
        self.assert_consumed()
        return {'preserve_sides': read_blob('left.txt') == b'new left\n'
                and read_blob('right.txt') == b'new right\n',
                'combined_value': json.loads(read_blob('src/options.json')) == {'value': 3}}

    def receive(self, proposal, *, observe=None):
        self.calls.append('receiving')
        self.assert_consumed()
        return receiving.receive_candidate(
            retention_directory=self.candidate,
            expected_manifest_sha256=proposal['retained_manifest_sha256'],
            snapshot=self.producer.snapshot, policy_sha256=self.producer.policy,
            queue_commit=self.producer.args['expected_queue_commit'],
            observe=observe or (lambda: deepcopy(self.producer.snapshot)), verifier=self.verifier,
            verifier_identity='fixture-independent-oracle',
            required_checks=('preserve_sides', 'combined_value'))

    def execute(self, **changes):
        result = execution.execute_candidate(self.database(), binding=self.binding, now=NOW,
            retention_directory=self.candidate, evidence_directory=self.evidence,
            propose=changes.pop('propose', self.propose),
            receive=changes.pop('receive', self.receive), **changes)
        for key in execution.AUTHORITY_FLAGS:
            self.assertIs(result[key], False)
        return result

    def terminal(self, outcome):
        record, _ = self.database().reservation()
        raw = (self.evidence / 'execution.json').read_bytes()
        self.assertEqual(record['state'], 'conflict_finished')
        self.assertEqual(record['outcome'], outcome)
        self.assertEqual(record['evidence_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(json.loads(raw)['outcome'], outcome)
        self.assertEqual((self.evidence / 'execution.json').stat().st_mode & 0o777, 0o600)
        return json.loads(raw)

    def test_native_proposal_and_receiving_follow_sealed_consumption(self):
        result = self.execute()
        self.assertEqual(result['status'], 'completed')
        self.assertTrue(result['terminal_persisted'])
        self.assertEqual(self.calls, ['proposal', 'replacement', 'receiving', 'behavior'])
        receipt = self.terminal('completed')
        self.assertTrue(receipt['consumption_verified'])
        self.assertTrue(receipt['proposal_callback_invoked'])
        self.assertTrue(receipt['receiving_callback_invoked'])
        self.assertEqual(receipt['candidate']['manifest_sha256'], result['candidate']['manifest_sha256'])
        self.assertEqual(receipt['receiving']['status'], 'verified_snapshot')
        self.assertEqual(set(p.name for p in self.candidate.iterdir()),
                         {'candidate.bundle', 'manifest.json', 'proposal.json'})
        consume = (self.evidence / 'consume.json').read_bytes()
        events = self.api.store().read().events
        self.assertEqual(events[1]['arguments']['evidence_sha256'], hashlib.sha256(consume).hexdigest())

    def test_reinstantiation_never_repeats_completed_or_consumed_callbacks(self):
        self.execute()
        count = len(self.calls)
        self.evidence = self.producer.destination('duplicate')
        duplicate = self.execute()
        self.assertEqual(duplicate['status'], 'held')
        self.assertEqual(duplicate['reason'], 'existing_claim')
        self.assertEqual(len(self.calls), count)
        self.assertEqual(len(self.api.store().read().events), 3)

    def test_ambiguous_consume_does_not_invoke_or_retry_callbacks(self):
        database = self.database()
        original = database.conflict
        def ambiguous(arguments):
            if arguments['state'] == 'conflict_consumed':
                self.api.fail = ('before', 'POST /git/refs')
            return original(arguments)
        with patch.object(database, 'conflict', side_effect=ambiguous):
            result = execution.execute_candidate(database, binding=self.binding, now=NOW,
                retention_directory=self.candidate, evidence_directory=self.evidence,
                propose=self.propose, receive=self.receive)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'consumption_unverified')
        self.assertFalse(result['terminal_persisted'])
        self.assertEqual(self.calls, [])
        self.api.fail = None
        self.api.store().reconcile(expected_head=self.api.head)
        self.evidence = self.producer.destination('after-recovery')
        again = self.execute()
        self.assertEqual(again['reason'], 'existing_claim')
        self.assertEqual(self.calls, [])
        self.assertEqual(len(self.api.store().read().events), 2)

    def test_consumption_readback_failure_never_enters_proposal(self):
        database = self.database()
        original = database.reservation
        count = 0
        def readback():
            nonlocal count
            count += 1
            if count == 3:
                raise OSError('unavailable readback')
            return original()
        with patch.object(database, 'reservation', side_effect=readback):
            result = execution.execute_candidate(database, binding=self.binding, now=NOW,
                retention_directory=self.candidate, evidence_directory=self.evidence,
                propose=self.propose, receive=self.receive)
        self.assertEqual(result['reason'], 'consumption_unverified')
        self.assertEqual(self.calls, [])
        self.assertEqual(self.database().reservation()[0]['state'], 'conflict_consumed')

    def test_positive_prestart_cancellation_seals_not_started(self):
        result = self.execute(cancelled=True)
        self.assertEqual(result['status'], 'not_started')
        self.assertEqual(self.calls, [])
        receipt = self.terminal('not_started')
        self.assertFalse(receipt['consumption_verified'])
        self.assertFalse((self.evidence / 'consume.json').exists())
        self.assertEqual(len(self.api.store().read().events), 2)

    def test_callback_failure_consumes_one_attempt_and_preserves_fixed_reason(self):
        def fail():
            self.calls.append('proposal')
            self.assert_consumed()
            raise RuntimeError('private callback details must not escape')
        result = self.execute(propose=fail)
        self.assertEqual(result['status'], 'failed')
        receipt = self.terminal('failed')
        self.assertEqual(receipt['reason'], 'proposal_failed')
        self.assertNotIn('private callback', json.dumps(receipt))
        self.assertEqual(self.calls, ['proposal'])

    def test_explicit_native_proposal_abstention_is_retained_without_replenishing_attempt(self):
        def abstain():
            self.assert_consumed()
            return self.producer.execute(lambda request: None, retention_directory=self.candidate)
        result = self.execute(propose=abstain)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(self.terminal('failed')['reason'], 'proposal_abstained')
        self.assertFalse(result['receiving_callback_invoked'])

    def test_keyboard_cancellation_seals_failure_before_propagating(self):
        def cancel():
            self.assert_consumed()
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.execute(propose=cancel)
        receipt = self.terminal('failed')
        self.assertEqual(receipt['reason'], 'proposal_cancelled')
        self.assertTrue(receipt['consumption_verified'])

    def test_candidate_metadata_without_retained_bytes_cannot_finish(self):
        result = self.execute(propose=lambda: self.producer.execute())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['reason'], 'candidate_retention_unverified')
        self.assertEqual(self.calls, [])
        self.terminal('failed')

    def test_corrupted_retained_bytes_prevent_receiving(self):
        def corrupted():
            result = self.propose()
            path = self.candidate / 'candidate.bundle'
            path.write_bytes(path.read_bytes() + b'changed')
            return result
        result = self.execute(propose=corrupted)
        self.assertEqual(result['reason'], 'candidate_retention_unverified')
        self.assertEqual(self.calls, ['proposal', 'replacement'])
        self.terminal('failed')

    def test_proposal_snapshot_residual_and_returned_binding_match_the_claim(self):
        for index, field in enumerate(('fresh_snapshot_sha256', 'residual_sha256', 'queue_commit')):
            self.api = Git(target=self.binding['repository_id'])
            self.candidate = self.producer.destination('source-candidate-' + str(index))
            self.evidence = self.producer.destination('source-evidence-' + str(index))
            def changed():
                result = self.propose()
                result[field] = 'f' * (40 if field == 'queue_commit' else 64)
                return result
            with self.subTest(field=field):
                result = self.execute(propose=changed)
                self.assertEqual(result['status'], 'failed')
                self.assertFalse(result['receiving_callback_invoked'])
                self.terminal('failed')

    def test_independent_behavioral_rejection_preserves_candidate_and_negative_checks(self):
        with patch.object(self, 'verifier', return_value={'preserve_sides': True, 'combined_value': False}):
            result = self.execute()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['reason'], 'independent_receiving_refused')
        receipt = self.terminal('failed')
        self.assertFalse(receipt['receiving']['checks']['combined_value'])
        self.assertEqual(receipt['receiving']['reason'], 'behavioral_check_failed')
        self.assertEqual(receipt['candidate']['bundle_sha256'],
                         hashlib.sha256((self.candidate / 'candidate.bundle').read_bytes()).hexdigest())

    def test_receiver_error_keeps_retained_candidate_reference(self):
        def unavailable(proposal):
            raise RuntimeError('private receiver details')
        result = self.execute(receive=unavailable)
        self.assertEqual(result['reason'], 'receiving_failed')
        receipt = self.terminal('failed')
        self.assertIsNotNone(receipt['candidate'])
        self.assertNotIn('private receiver', json.dumps(receipt))

    def test_superseded_receiving_remains_failed_with_original_candidate_retained(self):
        changed = dict(self.producer.snapshot, base_sha='f' * 40)
        result = self.execute(receive=lambda proposal: self.receive(proposal, observe=lambda: changed))
        self.assertEqual(result['status'], 'failed')
        receipt = self.terminal('failed')
        self.assertEqual(receipt['receiving']['status'], 'superseded')
        self.assertEqual(receipt['receiving']['reason'], 'source_superseded')
        self.assertFalse(receipt['receiving']['freshness_bracket_matched'])
        self.assertIsNotNone(receipt['candidate'])

    def test_wrong_receiving_identity_or_authority_never_completes(self):
        original = self.receive
        changes = ({'candidate_tree_sha': 'f' * 40}, {'writer_authorized': True},
                   {'last_snapshot_sha256': 'e' * 64}, {'temporary_store_removed': False},
                   {'checks': {}}, {'private_callback_output': 'not retained'},
                   {'verifier_identity': 'not a valid identity\n'},
                   {'protected_changed_path_count': 'not a count'})
        for index, change in enumerate(changes):
            self.api = Git(target=self.binding['repository_id'])
            self.candidate = self.producer.destination('candidate-negative-' + str(index))
            self.evidence = self.producer.destination('evidence-negative-' + str(index))
            def wrong(proposal):
                return {**original(proposal), **change}
            with self.subTest(change=change):
                result = self.execute(receive=wrong)
                self.assertEqual(result['status'], 'failed')
                self.terminal('failed')

    def test_candidate_removed_during_receiving_cannot_finish_successfully(self):
        original = self.receive
        def removed(proposal):
            result = original(proposal)
            (self.candidate / 'candidate.bundle').unlink()
            return result
        result = self.execute(receive=removed)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['reason'], 'candidate_retention_unverified')
        self.assertEqual(self.terminal('failed')['receiving']['status'], 'verified_snapshot')

    def test_lost_consume_acknowledgement_requires_successful_sealed_readback(self):
        database = self.database()
        original = database.conflict
        def lost_ack(arguments):
            if arguments['state'] == 'conflict_consumed':
                self.api.fail = ('after', 'PATCH /git/refs/' + self.api.store().branch)
            return original(arguments)
        with patch.object(database, 'conflict', side_effect=lost_ack):
            result = execution.execute_candidate(database, binding=self.binding, now=NOW,
                retention_directory=self.candidate, evidence_directory=self.evidence,
                propose=self.propose, receive=self.receive)
        self.api.fail = None
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(self.calls.count('replacement'), 1)
        self.terminal('completed')

    def test_terminal_sealing_failure_preserves_receipt_and_never_retries_execution(self):
        database = self.database()
        original = database.conflict
        def unavailable(arguments):
            if arguments['state'] == 'conflict_finished':
                self.api.fail = ('before', 'POST /git/refs')
            return original(arguments)
        with patch.object(database, 'conflict', side_effect=unavailable):
            result = execution.execute_candidate(database, binding=self.binding, now=NOW,
                retention_directory=self.candidate, evidence_directory=self.evidence,
                propose=self.propose, receive=self.receive)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'terminal_unverified')
        self.assertFalse(result['terminal_persisted'])
        self.assertEqual(json.loads((self.evidence / 'execution.json').read_bytes())['outcome'], 'completed')
        self.api.fail = None
        self.api.store().reconcile(expected_head=self.api.head)
        count = len(self.calls)
        self.evidence = self.producer.destination('terminal-retry')
        self.assertEqual(self.execute()['reason'], 'existing_claim')
        self.assertEqual(len(self.calls), count)

    def test_unsafe_evidence_destination_refuses_before_claim(self):
        self.evidence.chmod(0o755)
        result = self.execute()
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['reason'], 'invalid_execution_contract')
        self.assertEqual(self.calls, [])
        self.assertEqual(self.api.store().read().events, [])


if __name__ == '__main__':
    unittest.main()
