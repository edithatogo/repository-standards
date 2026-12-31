"""Native persisted journal qualification never admits a live provider or model."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import conflict_journal_qualification as qualification
import maintenance_state as state
import merge_conflict_claim as claims


class PersistentJournalQualificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='conflict-journal-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def case(self, name):
        directory = self.root / name
        directory.mkdir(mode=0o700)
        result = qualification.qualify_case(directory, name)
        self.assertTrue(all(result['checks'].values()), result)
        for field in qualification.AUTHORITY_FLAGS:
            self.assertIs(result[field], False)
        self.assertEqual(result['new_model_calls'], 0)
        self.assertEqual(result['remote_requests'], 0)
        self.assertEqual(result['scope'], 'authored_local_git_journal_and_proposal_only')
        self.assertEqual(json.loads((directory / 'result.json').read_bytes()), result)
        return directory, result

    def test_success_survives_producer_exit_and_independent_reconstruction(self):
        directory, result = self.case('completed')
        self.assertEqual(result['producer']['status'], 'completed')
        self.assertEqual(result['after_reopen']['consumed_attempts'], 1)
        self.assertEqual(result['after_reopen']['record']['state'], 'conflict_finished')
        self.assertEqual(result['receiver_after_exit']['status'], 'verified_snapshot')
        self.assertEqual(result['duplicate']['reason'], 'existing_claim')
        self.assertFalse(result['duplicate']['proposal_callback_invoked'])
        original = directory / 'candidate' / 'candidate.bundle'
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),
                         result['receiver_after_exit']['bundle_sha256'])
        api = qualification.NativeJournal(directory / 'journal.git', target=12)
        api.git.required('fsck', '--full', '--strict')
        self.assertEqual(api.store().read().head, result['after_reopen']['head'])

    def test_abrupt_exit_after_consumption_cannot_replenish_or_resume(self):
        directory, result = self.case('abrupt_after_consumption')
        self.assertTrue((directory / 'abrupt-exit.json').is_file())
        self.assertFalse((directory / 'execution' / 'execution.json').exists())
        self.assertIsNone(result['producer'])
        self.assertEqual(result['after_reopen']['record']['state'], 'conflict_consumed')
        self.assertEqual(result['after_reopen']['consumed_attempts'], 1)
        self.assertEqual(result['duplicate']['reason'], 'existing_claim')
        self.assertFalse(result['duplicate']['proposal_callback_invoked'])
        self.assertIsNone(result['receiver_after_exit'])

    def test_lost_acknowledgement_uses_native_readback_without_second_update(self):
        _, result = self.case('lost_acknowledgement')
        self.assertEqual(result['producer']['status'], 'completed')
        self.assertTrue(result['fault_observation']['acknowledgement_lost'])
        updates = [row for row in result['mutations'] if row['operation'] == 'update_journal']
        self.assertEqual(len(updates), 3)
        self.assertEqual(result['after_reopen']['event_count'], 3)
        self.assertEqual(result['after_reopen']['consumed_attempts'], 1)

    def test_unsealed_consumption_holds_until_reconciled_without_execution(self):
        _, result = self.case('unsealed_consumption')
        self.assertEqual(result['producer']['reason'], 'consumption_unverified')
        self.assertFalse(result['producer']['proposal_callback_invoked'])
        self.assertEqual(result['unsealed_read'], 'refused')
        self.assertEqual(result['after_reopen']['record']['state'], 'conflict_consumed')
        self.assertEqual(result['after_reopen']['consumed_attempts'], 1)
        self.assertEqual(result['duplicate']['reason'], 'existing_claim')
        self.assertEqual([row['operation'] for row in result['recovery_mutations']], ['create_watermark'])

    def test_wrong_behavior_and_stale_inputs_remain_failed_with_retained_bytes(self):
        for name, receiver_status in (('wrong_behavior', 'hold'), ('stale_input', 'superseded')):
            with self.subTest(name=name):
                directory, result = self.case(name)
                self.assertEqual(result['producer']['status'], 'failed')
                self.assertEqual(result['after_reopen']['record']['outcome'], 'failed')
                self.assertEqual(result['after_reopen']['consumed_attempts'], 1)
                self.assertEqual(result['receiver_after_exit']['status'], receiver_status)
                self.assertTrue((directory / 'candidate' / 'candidate.bundle').is_file())
                self.assertFalse(result['duplicate']['proposal_callback_invoked'])

    def test_missing_and_rolled_back_store_never_become_empty_claims(self):
        missing = self.root / 'missing.git'
        with self.assertRaises((ValueError, OSError)):
            qualification.NativeJournal(missing, target=12)
        self.assertFalse(missing.exists())
        directory, result = self.case('completed')
        api = qualification.NativeJournal(directory / 'journal.git', target=12)
        original = json.loads((directory / 'before.json').read_bytes())['head']
        api.git.required('update-ref', api.branch, original, result['after_reopen']['head'])
        with self.assertRaises(state.Unavailable):
            qualification.NativeJournal(directory / 'journal.git', target=12).store().read()

    def test_runner_temp_may_be_shared_but_new_output_must_be_private_and_exclusive(self):
        self.root.chmod(0o755)
        path = self.root / 'new-evidence'
        self.assertEqual(qualification._new_output(path), path)
        self.assertEqual(path.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(FileExistsError):
            qualification._new_output(path)
        with self.assertRaises(ValueError):
            qualification._new_output(qualification.ROOT / 'forbidden-test-evidence')

    def test_two_native_writers_cannot_both_receive_the_same_checkpoint(self):
        path = self.root / 'race.git'
        qualification.NativeJournal.create(path, target=12)
        barrier = threading.Barrier(2)
        results = []
        binding = dict(repository_id=12, operation_key='1' * 64, queue_commit='2' * 40,
                       **dict.fromkeys(('policy_sha256', 'replay_sha256', 'snapshot_sha256',
                                        'residual_sha256', 'model_sha256'), '3' * 64))
        class RacingJournal(qualification.NativeJournal):
            def _request(self, method, request_path, body):
                if method == 'PATCH':
                    barrier.wait(timeout=10)
                return super()._request(method, request_path, body)
        def reserve():
            try:
                api = RacingJournal(path, target=12)
                results.append(claims.claim(state.Hosted(api.store()), binding=binding, now=qualification.NOW))
            except Exception as error:
                results.append(type(error).__name__)
        threads = [threading.Thread(target=reserve) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(sorted(row['status'] for row in results), ['held', 'transition_recorded'])
        checkpoint = qualification.NativeJournal(path, target=12).store().read()
        self.assertEqual(len(checkpoint.events), 1)
        winner, = [row for row in results if row['status'] == 'transition_recorded']
        self.assertEqual(state.replay(12, checkpoint.events)[0], winner['record'])

    def test_separate_journal_requests_keep_bounded_git_after_a_proposal_interval(self):
        api = qualification.NativeJournal.create(self.root / 'elapsed.git', target=12)
        before = api.store().read()
        # The trusted proposal caller owns the overall deadline. An idle interval
        # must not reuse an already expired per-operation native Git budget.
        with patch.object(qualification.native.time, 'monotonic', return_value=time.monotonic() + 61):
            self.assertEqual(api.store().read(), before)

    def test_git_outputs_stay_private_under_the_ambient_shared_process_mask(self):
        previous = os.umask(0o022)
        try:
            path = self.root / 'private.git'
            api = qualification.NativeJournal.create(path, target=12)
            binding = dict(repository_id=12, operation_key='1' * 64, queue_commit='2' * 40,
                           **dict.fromkeys(('policy_sha256', 'replay_sha256', 'snapshot_sha256',
                                            'residual_sha256', 'model_sha256'), '3' * 64))
            result = claims.claim(state.Hosted(api.store()), binding=binding, now=qualification.NOW)
            self.assertEqual(result['status'], 'transition_recorded')
            self.assertEqual(os.umask(0o022), 0o022, 'library call changed the process-wide mask')
            self.assertEqual([p.relative_to(path).as_posix() for p in path.rglob('*')
                              if p.stat().st_mode & 0o077], [])
        finally:
            os.umask(previous)

    def test_workflow_runs_bounded_credential_free_fixture_and_retains_original_store(self):
        import yaml
        document = yaml.load((qualification.ROOT / qualification.WORKFLOW).read_bytes(), Loader=yaml.BaseLoader)
        job = document['jobs']['persistent-journal-qualification']
        self.assertEqual(job['permissions'], {'contents': 'read'})
        self.assertEqual(job['timeout-minutes'], '8')
        serialized = json.dumps(job)
        for token in ('secrets.', 'github.token', 'GH_TOKEN', 'F03_', 'id-token:', 'contents: write'):
            self.assertNotIn(token, serialized)
        steps = job['steps']
        self.assertEqual(steps[0]['with']['persist-credentials'], 'false')
        run = next(step for step in steps if step.get('name') == 'Qualify persistent authored proposal lifecycle')
        self.assertIn('scripts/conflict_journal_qualification.py', run['run'])
        self.assertIn('python -I -S -B', run['run'])
        upload = steps[-1]
        self.assertEqual(upload['if'], 'always()')
        self.assertEqual(upload['with']['if-no-files-found'], 'error')
        self.assertEqual(upload['with']['retention-days'], '30')
        for name in ('scripts/conflict_journal_qualification.py', 'tests/test_conflict_journal_qualification.py',
                     'scripts/maintenance_state.py', 'tests/test_maintenance_state.py'):
            self.assertIn(name, document['on']['pull_request']['paths'])


if __name__ == '__main__':
    unittest.main()
