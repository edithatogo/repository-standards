"""One issue claim, a real Git candidate and native checks with synthetic agents."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import conductor_cycle as cycle
import conductor_cycle_runtime as runtime
import issue_lifecycle as lifecycle
import issue_lifecycle_cycle as bridge
from remediation_ledger import get_issue, retire_issue
import test_conductor_cycle as native_fixtures
import test_issue_lifecycle as issue_fixtures


class RecordedAdapter(runtime.CodexAdapter):
    """Write native process evidence; never invoke an inference executable."""

    def __init__(self, config, *, values=None, reviews=None, low_observation=False):
        super().__init__(config['runtime'], config['skills'])
        self.values = list(values or ['good\n'])
        self.reviews = list(reviews or ['complete'])
        self.low_observation = low_observation
        self.calls = []
        self.mutate = None

    def run(self, role, root, packet, output_dir, timeout_seconds):
        self.calls.append((role, deepcopy(packet)))
        bound = self.bind_runtime(root)
        protocol = self._protocol(root, role)[1]
        if role in ('implement', 'repair'):
            (root / 'value.txt').write_text(self.values.pop(0) if self.values else 'good\n')
            status = 'complete'
        else:
            status = self.reviews.pop(0) if self.reviews else 'complete'
        if self.mutate:
            self.mutate(role, root, packet)
        findings = []
        if status == 'changes_required' or role == 'review' and self.low_observation:
            findings.append({
                'id': 'fixture-observation', 'severity': 'high' if status == 'changes_required' else 'low',
                'path': 'value.txt', 'line': 1, 'criterion': 'The value is correct.',
                'evidence': 'Synthetic semantic observation.',
                'recommendation': 'Inspect the selected value.',
            })
        result = {
            'role': role, 'base_sha': packet['base_sha'], 'head_sha': packet['head_sha'],
            'status': status, 'summary': 'Synthetic agent; actual Git and checks.',
            'findings': findings, 'evidence': ['No model inference in this fixture.'],
        }
        _, output = runtime._output_directory(root, output_dir)
        log = b'Synthetic process; no model inference.\n'
        for name, content in (
            ('prompt.txt', b'Synthetic prompt fixture.\n'), ('process.log', log),
            ('schema.json', runtime._json_bytes(runtime.RESULT_SCHEMA)),
            ('invocation.json', runtime._json_bytes({
                'role': role, 'packet': packet, 'protocol': protocol, 'runtime': bound,
            })),
            ('result.json', runtime._json_bytes(result)),
            ('process.json', runtime._json_bytes({
                'status': 'passed', 'returncode': 0, 'timed_out': False, 'output_limited': False,
                'output_path': str(output / 'process.log'), 'output_sha256': hashlib.sha256(log).hexdigest(),
            })),
        ):
            runtime._write(output / name, content)
        return result


class IssueLifecycleCycleTests(unittest.TestCase):
    def setUp(self):
        self.native = native_fixtures.CycleTests()
        self.native.setUp()
        self.addCleanup(self.native.doCleanups)
        self.root, self.directory, self.state = self.native.root, self.native.directory, self.native.state
        executable = self.directory / 'codex'
        executable.write_text('#!/bin/sh\nexit 1\n')
        executable.chmod(0o755)
        self.native.config['runtime']['command'] = [str(executable)]
        self.native.save_config()
        self.native.checkpoint()
        self.policy = {**deepcopy(issue_fixtures.POLICY), 'repository': 'fixture/repo',
                       'execution_enabled': True}
        self.snapshot = {**issue_fixtures.IssueProvider().snapshot(), 'repository': 'fixture/repo'}
        self.proposal = {**issue_fixtures.proposal(), 'track': 'demo', 'package_id': 'WP-1',
                         'owned_paths': ['value.txt']}
        self.database = self.directory / 'issues.sqlite'
        self.conflicts = []
        self.inventories = []
        self.prepare()

    def prepare(self):
        self.base_item = lifecycle.assess(self.snapshot, self.proposal, self.policy,
                                         self.native.git('rev-parse', 'HEAD'))['work_item']
        self.item = bridge.prepare_cycle(self.root, self.base_item, self.policy, self.native.config_path)
        return self.item

    def claim(self, item=None):
        result = lifecycle.claim(self.database, item or self.item, self.policy,
                                 claimant='primary', now=issue_fixtures.NOW)
        self.assertEqual(result['outcome'], 'reserved', result)
        return result['record']

    def observe(self):
        return deepcopy(self.snapshot)

    def inventory(self, item):
        self.inventories.append(deepcopy(item))
        return list(self.conflicts)

    def current(self):
        return get_issue(self.database, repository_id=self.policy['repository_id'],
                         issue_id=self.snapshot['issue_id'])['record']

    def execute(self, adapter=None, record=None, **kwargs):
        return bridge.execute_cycle(
            self.root, self.database, record or self.claim(), self.policy, self.state,
            observe=self.observe, candidate_conflicts=self.inventory, now=issue_fixtures.NOW,
            adapter=adapter or RecordedAdapter(self.native.config), **kwargs,
        )

    def reconcile(self, record=None):
        return bridge.reconcile_cycle(
            self.root, self.database, record or self.current(), self.policy, self.state,
            observe=self.observe, candidate_conflicts=self.inventory, now=issue_fixtures.NOW,
        )

    def test_preparation_freezes_resolved_phase_and_keeps_exact_issue_scope(self):
        self.assertEqual(self.item['schema_version'], 2)
        self.assertEqual(self.item['owned_paths'], ['value.txt'])
        contract = self.item['execution']
        self.assertEqual(contract['phase'], 'Phase 1: behavior')
        self.assertEqual(contract['pending_lines'], [4, 5])
        self.assertEqual(contract['owned_paths'], ['conductor/tracks/demo/plan.md', 'value.txt'])
        self.assertEqual(contract['plan_sha256'], hashlib.sha256((self.native.track / 'plan.md').read_bytes()).hexdigest())
        self.assertFalse(self.database.exists())
        self.assertFalse(self.state.exists())
        self.assertEqual(self.native.git('status', '--porcelain'), '')

    def test_preparation_refuses_unowned_source_and_directory_prefixes(self):
        for paths in (['other.txt', 'conductor/tracks/demo/plan.md'],
                      ['value.txt', 'conductor/tracks/demo/'],
                      ['value.txt', 'conductor/tracks/demo/plan.md', 'check.py']):
            with self.subTest(paths=paths):
                item = deepcopy(self.item)
                item['execution']['owned_paths'] = sorted(paths)
                with self.assertRaises(lifecycle.LifecycleError):
                    lifecycle.validate_work_item(item, self.policy)

    def test_exact_native_candidate_is_received_without_remote_authority(self):
        adapter = RecordedAdapter(self.native.config)
        result = self.execute(adapter)
        self.assertEqual(result['outcome'], 'candidate', result)
        record, evidence = result['record'], result['cycle_evidence']
        self.assertEqual(record['state'], 'awaiting_pr')
        self.assertEqual(record['attempts'], 1)
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'review'])
        self.assertEqual(record['receipt']['candidate_head'], self.native.git('rev-parse', 'HEAD'))
        self.assertEqual(record['receipt']['candidate_tree'], self.native.git('rev-parse', 'HEAD^{tree}'))
        self.assertEqual(record['receipt']['work_item_sha256'], lifecycle.digest(self.item))
        self.assertEqual(record['receipt']['executor'], 'conductor_cycle')
        self.assertEqual(evidence['base_sha'], self.item['source_sha'])
        self.assertEqual(evidence['unit_id'], self.item['execution']['unit_id'])
        self.assertEqual(adapter.calls[0][1]['issue_context'],
                         {'snapshot': self.snapshot, 'acceptance': self.item['acceptance']})
        self.assertEqual(adapter.calls[0][1]['execution_binding_sha256'], record['receipt']['cycle_binding_sha256'])
        self.assertIn('+good', evidence['patch'])
        self.assertIn('- [ ] Document the capability', (self.native.track / 'plan.md').read_text())
        for name in ('inference_verified', 'write_authorized', 'close_authorized', 'receiving_verified'):
            self.assertIs(result[name], False)
        self.assertTrue(all(item == self.item for item in self.inventories))

    def test_failed_check_charges_one_more_issue_attempt_before_repair(self):
        adapter = RecordedAdapter(self.native.config, values=['bad\n', 'good\n'])
        result = self.execute(adapter)
        self.assertEqual(result['outcome'], 'candidate', result)
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'repair', 'review'])
        self.assertEqual(result['record']['attempts'], 2)
        self.assertEqual(result['cycle_evidence']['attempts'], 2)
        self.assertEqual(result['record']['receipt']['starting_attempts'], 0)

    def test_native_repair_budget_cannot_multiply_issue_budget(self):
        adapter = RecordedAdapter(self.native.config, values=['bad\n', 'worse\n', 'good\n'])
        result = self.execute(adapter)
        self.assertEqual(result['outcome'], 'held', result)
        self.assertEqual(result['reason'], 'issue_attempt_budget')
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'repair'])
        self.assertEqual(self.current()['attempts'], 2)
        self.assertEqual(self.current()['state'], 'held')

    def test_prior_retired_attempt_leaves_one_native_dispatch(self):
        old = self.claim(self.base_item)
        old = lifecycle.transition(self.database, old, 'implementing', {'event': 'old_dispatch'},
                                   issue_fixtures.NOW, charge=True)
        old = lifecycle.transition(self.database, old, 'held', {'event': 'old_attempt_finished'}, issue_fixtures.NOW)
        retired = retire_issue(self.database, repository_id=old['repository_id'], issue_id=old['issue_id'],
                               claimant=old['claimant'], fence=old['fence'], expected_version=old['version'],
                               reason='Replace with prepared native work.', now=issue_fixtures.NOW)
        self.assertEqual(retired['outcome'], 'retired')
        record = self.claim()
        self.assertEqual(record['attempts'], 1)
        adapter = RecordedAdapter(self.native.config, values=['bad\n', 'good\n'])
        result = self.execute(adapter, record)
        self.assertEqual(result['reason'], 'issue_attempt_budget', result)
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])
        self.assertEqual(self.current()['attempts'], 2)
        self.assertEqual(self.current()['receipt']['starting_attempts'], 1)

    def test_issue_edit_before_repair_prevents_another_charge(self):
        adapter = RecordedAdapter(self.native.config, values=['bad\n', 'good\n'])
        adapter.mutate = lambda role, *_: self.snapshot.update(body='Changed acceptance.') if role == 'implement' else None
        result = self.execute(adapter)
        self.assertEqual(result['reason'], 'issue_changed', result)
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])
        self.assertEqual(self.current()['attempts'], 1)

    def test_candidate_overlap_before_repair_prevents_another_charge(self):
        adapter = RecordedAdapter(self.native.config, values=['bad\n', 'good\n'])
        adapter.mutate = lambda role, *_: self.conflicts.append(42) if role == 'implement' else None
        result = self.execute(adapter)
        self.assertEqual(result['reason'], 'existing_candidate_requires_reuse', result)
        self.assertEqual([role for role, _ in adapter.calls], ['implement'])
        self.assertEqual(self.current()['attempts'], 1)

    def test_issue_label_hold_before_receiving_prevents_candidate_promotion(self):
        adapter = RecordedAdapter(self.native.config)
        adapter.mutate = lambda role, *_: self.snapshot['labels'].append('Agent:Hold') if role == 'review' else None
        result = self.execute(adapter)
        self.assertEqual(result['reason'], 'policy_label_hold', result)
        self.assertEqual(self.current()['state'], 'held')
        self.assertEqual(self.current()['attempts'], 1)

    def test_changed_config_or_claim_never_dispatches(self):
        record = self.claim()
        adapter = RecordedAdapter(self.native.config)
        substituted = deepcopy(record)
        substituted['work_item']['execution']['phase'] = 'Phase 2: documentation'
        result = self.execute(adapter, substituted)
        self.assertEqual(result['reason'], 'issue_claim_not_current', result)
        self.native.config['phase'] = 'Phase 2: documentation'
        self.native.save_config()
        result = self.execute(adapter, record)
        self.assertEqual(result['outcome'], 'held', result)
        self.assertEqual(adapter.calls, [])
        self.assertEqual(self.current(), record)

    def test_repeating_success_never_advances_to_next_phase(self):
        first = self.execute()
        self.assertEqual(first['outcome'], 'candidate', first)
        adapter = RecordedAdapter(self.native.config)
        result = self.execute(adapter, first['record'])
        self.assertEqual(result['reason'], 'existing_cycle_requires_reconciliation', result)
        self.assertEqual(adapter.calls, [])
        self.assertEqual(self.current(), first['record'])
        self.assertIn('- [ ] Document the capability', (self.native.track / 'plan.md').read_text())

    def test_lost_return_reconciles_native_receipt_without_new_dispatch(self):
        record = self.claim()
        adapter = RecordedAdapter(self.native.config)
        with patch.object(bridge, '_receive', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.execute(adapter, record)
        interrupted = self.current()
        self.assertEqual(interrupted['state'], 'implementing')
        self.assertEqual(interrupted['attempts'], 1)
        replay = self.execute(RecordedAdapter(self.native.config), interrupted)
        self.assertEqual(replay['reason'], 'existing_cycle_requires_reconciliation')
        self.assertEqual(self.current(), interrupted)
        with patch.object(cycle, 'run_cycle', side_effect=AssertionError('Reconciliation dispatched a model.')):
            result = self.reconcile(interrupted)
            repeat = self.reconcile()
        self.assertEqual(result['outcome'], 'candidate', result)
        self.assertEqual(repeat['record'], result['record'])
        self.assertEqual(self.current()['attempts'], 1)
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'review'])

    def test_lost_return_is_reconciled_from_serialized_state_in_fresh_process(self):
        adapter = RecordedAdapter(self.native.config)
        with patch.object(bridge, '_receive', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.execute(adapter)
        interrupted = self.current()
        retry_adapter = RecordedAdapter(self.native.config)
        retry = self.execute(retry_adapter, interrupted)
        self.assertEqual(retry['reason'], 'existing_cycle_requires_reconciliation')
        self.assertEqual(retry_adapter.calls, [])
        self.assertEqual(self.current(), interrupted)
        policy_path = self.directory / 'policy.json'
        policy_path.write_text(json.dumps(self.policy))
        program = '''
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import conductor_cycle
import issue_lifecycle_cycle
from remediation_ledger import get_issue
policy = json.loads(Path(sys.argv[5]).read_text())
record = get_issue(sys.argv[3], repository_id=policy['repository_id'], issue_id=123)['record']
def refuse_dispatch(*args, **kwargs):
    raise AssertionError('Reconciliation must not dispatch.')
conductor_cycle.run_cycle = refuse_dispatch
result = issue_lifecycle_cycle.reconcile_cycle(
    sys.argv[2], sys.argv[3], record, policy, sys.argv[4],
    observe=lambda: record['work_item']['snapshot'], candidate_conflicts=lambda item: [],
    now='2026-12-16T00:00:00Z',
)
print(json.dumps({'outcome': result['outcome'], 'reason': result['reason'], 'record': result['record']}))
'''
        process = subprocess.run(
            [sys.executable, '-B', '-c', program, str(Path(bridge.__file__).parent),
             str(self.root), str(self.database), str(self.state), str(policy_path)],
            check=True, text=True, capture_output=True, timeout=30,
        )
        recovered = json.loads(process.stdout)
        self.assertEqual(recovered['outcome'], 'candidate', recovered)
        self.assertEqual(recovered['record']['state'], 'awaiting_pr')
        self.assertEqual(recovered['record']['attempts'], 1)
        self.assertEqual(recovered['record'], self.current())
        self.assertEqual([role for role, _ in adapter.calls], ['implement', 'review'])

    def test_missing_native_result_cannot_be_reconciled_from_summary(self):
        with patch.object(bridge, '_receive', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.execute()
        result_files = list(self.state.rglob('result.json'))
        self.assertTrue(result_files)
        result_files[-1].unlink()
        before = self.current()
        result = self.reconcile()
        self.assertEqual(result['outcome'], 'held', result)
        self.assertEqual(self.current(), before)

    def test_interruption_after_issue_charge_does_not_replay_dispatch(self):
        record = self.claim()
        original = bridge._Admission.__call__
        def interrupt(admission, *arguments):
            original(admission, *arguments)
            raise KeyboardInterrupt()
        adapter = RecordedAdapter(self.native.config)
        with patch.object(bridge._Admission, '__call__', interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.execute(adapter, record)
        self.assertEqual(self.current()['attempts'], 1)
        self.assertEqual(adapter.calls, [])
        interrupted = self.current()
        repeated = self.execute(adapter, interrupted)
        self.assertEqual(repeated['outcome'], 'held', repeated)
        self.assertEqual(repeated['reason'], 'existing_cycle_requires_reconciliation')
        self.assertEqual(adapter.calls, [])
        self.assertEqual(self.current(), interrupted)

    def test_preflight_preserves_live_implementing_and_reviewing_claims(self):
        record = lifecycle.transition(self.database, self.claim(), 'implementing',
                                      {'event': 'another_live_dispatch'}, issue_fixtures.NOW, charge=True)
        for state in ('implementing', 'reviewing'):
            with self.subTest(state=state):
                if state == 'reviewing':
                    record = lifecycle.transition(self.database, record, state, record['receipt'], issue_fixtures.NOW)
                adapter = RecordedAdapter(self.native.config)
                result = self.execute(adapter, record)
                self.assertEqual(result['reason'], 'existing_cycle_requires_reconciliation')
                self.assertEqual(adapter.calls, [])
                self.assertEqual(self.current(), record)

    def test_low_native_observation_remains_in_distinct_review_evidence(self):
        result = self.execute(RecordedAdapter(self.native.config, low_observation=True))
        self.assertEqual(result['outcome'], 'candidate', result)
        self.assertEqual(result['cycle_evidence']['review']['findings'][0]['severity'], 'low')
        self.assertNotIn('worker', result)

    def test_patch_executor_cannot_consume_native_work_item(self):
        record = self.claim()
        with patch('issue_lifecycle_worker.run_round') as worker:
            result = lifecycle.execute(self.root, self.database, record, self.policy, {},
                                       observe=self.observe, now=issue_fixtures.NOW,
                                       candidate_conflicts=self.inventory)
        self.assertEqual(result['reason'], 'cycle_work_item_requires_native_cycle')
        self.assertEqual(self.current(), record)
        worker.assert_not_called()


if __name__ == '__main__':
    unittest.main()
