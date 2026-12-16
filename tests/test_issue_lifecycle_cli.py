"""CLI action routing and default authority boundaries with a native-shaped provider."""

from contextlib import redirect_stdout
import copy
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import issue_lifecycle as lifecycle
import test_issue_lifecycle as fixtures
from remediation_ledger import get_issue


class IssueLifecycleCliTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / 'repository'
        self.root.mkdir()
        self.policy = copy.deepcopy(fixtures.POLICY)
        self.policy_path = self.directory / 'policy.json'
        self.config_path = self.directory / 'worker.json'
        self.config_path.write_text(json.dumps(fixtures.WORKER_CONFIG))
        self.database = self.directory / 'remediation.sqlite'
        self.provider = fixtures.IssueProvider()
        self.transport_calls = []

    def request(self, method, path, payload=None):
        self.transport_calls.append((method, path, payload))
        self.assertEqual(method, 'GET', 'This CLI smoke test has no remote write authority.')
        return self.provider.get(path)

    def call(self, action, *arguments):
        self.policy_path.write_text(json.dumps(self.policy))
        stdout = io.StringIO()
        with patch('merge_conflict_github.API', return_value=SimpleNamespace(request=self.request)), \
                redirect_stdout(stdout):
            code = lifecycle.main([action, '--root', str(self.root), '--policy', str(self.policy_path),
                                   *arguments])
        return code, json.loads(stdout.getvalue())

    def reserve(self):
        snapshot = self.provider.snapshot()
        item = lifecycle.assess(snapshot, fixtures.proposal(), self.policy, fixtures.SOURCE)['work_item']
        return lifecycle.claim(self.database, item, self.policy, claimant='primary', now=fixtures.NOW)['record']

    def selected(self, action, *arguments):
        return self.call(action, '--issue', '17', '--database', str(self.database), *arguments)

    def test_observe_default_output_excludes_issue_and_comment_text(self):
        self.provider.issue['body'] = 'private-observation-marker'
        self.provider.comments = [{
            'id': 7, 'body': 'private-comment-marker', 'updated_at': fixtures.NOW,
            'user': {'id': 9},
            'issue_url': 'https://api.github.com/repos/' + fixtures.REPO + '/issues/17',
        }]
        self.provider.issue['comments'] = 1
        code, output = self.call('observe', '--issue', '17')
        self.assertEqual(code, 0)
        self.assertEqual(output['issue_number'], 17)
        self.assertEqual(output['comments'], 1)
        self.assertNotIn('private-', json.dumps(output))
        self.assertFalse(output['worker_executed'])
        self.assertFalse(output['write_authorized'])
        self.assertFalse(output['close_authorized'])

    def test_supplied_assessment_never_claims_semantic_execution(self):
        snapshot = self.directory / 'snapshot.json'
        proposal = self.directory / 'proposal.json'
        snapshot.write_text(json.dumps(self.provider.snapshot()))
        proposal.write_text(json.dumps(fixtures.proposal()))
        self.transport_calls.clear()
        with patch('issue_lifecycle.git_source', return_value=fixtures.SOURCE), \
                patch('issue_lifecycle_worker.assess_issue') as worker:
            code, output = self.call('assess', '--snapshot', str(snapshot), '--proposal', str(proposal))
        self.assertEqual(code, 0)
        self.assertEqual(output['assessment_origin'], 'supplied_unverified')
        self.assertFalse(output['worker_executed'])
        self.assertEqual(output['work_item']['source_sha'], fixtures.SOURCE)
        worker.assert_not_called()
        self.assertEqual(self.transport_calls, [])

    def test_semantic_assessment_refuses_offline_snapshot_before_any_dispatch(self):
        with patch('issue_lifecycle_worker.assess_issue') as worker:
            code, output = self.call('assess-worker', '--snapshot', '/unread/offline.json',
                                     '--worker-config', str(self.config_path))
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'semantic_assessment_requires_live_issue')
        worker.assert_not_called()
        self.assertEqual(self.transport_calls, [])

    def test_default_policy_prevents_semantic_process_execution(self):
        with patch('issue_lifecycle_worker.invoke_worker') as worker:
            code, output = self.call('assess-worker', '--issue', '17',
                                     '--worker-config', str(self.config_path))
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'execution_disabled')
        self.assertFalse(output['worker_executed'])
        worker.assert_not_called()

    def test_semantic_assessment_preserves_case_insensitive_policy_holds_before_dispatch(self):
        import test_issue_lifecycle_worker as worker_fixtures
        fixture = worker_fixtures.IssueLifecycleWorkerTests(
            'test_handoff_uses_the_actual_pinned_protocol_and_keeps_issue_text_as_data')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.root
        self.config_path.write_text(json.dumps(fixture.config))
        self.policy['execution_enabled'] = True
        self.provider.issue['labels'] = [{'name': 'Agent:Hold'}]
        code, output = self.call('assess-worker', '--issue', '17',
                                 '--worker-config', str(self.config_path))
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'policy_label_hold')
        self.assertFalse(output['worker_executed'])
        self.assertEqual(fixture.trace(), [])

    def test_semantic_assessment_result_is_discarded_if_live_issue_changes(self):
        self.policy['execution_enabled'] = True
        def assess(*_):
            self.provider.issue['body'] = 'Changed after semantic assessment.'
            return {'outcome': 'assessed', 'work_item': {'untrusted': 'stale'}}
        with patch('issue_lifecycle_worker.assess_issue', side_effect=assess):
            code, output = self.call('assess-worker', '--issue', '17',
                                     '--worker-config', str(self.config_path))
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'issue_changed_during_assessment')
        self.assertNotIn('work_item', output)

    def test_default_run_keeps_durable_attempt_budget_unchanged(self):
        record = self.reserve()
        with patch('issue_lifecycle_worker.run_round') as worker:
            code, output = self.selected('run', '--worker-config', str(self.config_path))
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'execution_disabled')
        worker.assert_not_called()
        observed = get_issue(self.database, repository_id=fixtures.REPO_ID, issue_id=123)['record']
        self.assertEqual(observed, record)
        self.assertEqual(observed['attempts'], 0)

    def test_run_automatically_retries_only_up_to_policy_limit(self):
        self.policy['execution_enabled'] = True
        initial = self.reserve()
        calls = []
        def execute(root, database, record, policy, config, **kwargs):
            calls.append(copy.deepcopy(record))
            return {'outcome': 'fix', 'record': {**record, 'version': record['version'] + 1}}
        with patch('issue_lifecycle.execute', side_effect=execute):
            code, output = self.selected('run', '--worker-config', str(self.config_path))
        self.assertEqual(code, 0)
        self.assertEqual(output['outcome'], 'fix')
        self.assertEqual(len(calls), self.policy['max_attempts'])
        self.assertEqual(calls[0], initial)
        self.assertEqual(calls[1]['version'], initial['version'] + 1)

    def test_run_stops_on_ready_candidate_without_binding_or_closing_it(self):
        self.policy['execution_enabled'] = True
        record = self.reserve()
        with patch('issue_lifecycle.execute', return_value={'outcome': 'candidate', 'record': record}) as run, \
                patch('issue_lifecycle_github.bind_candidate') as bind, \
                patch('issue_lifecycle_github.close_issue') as close:
            code, output = self.selected('run', '--worker-config', str(self.config_path))
        self.assertEqual(code, 0)
        self.assertEqual(output['outcome'], 'candidate')
        self.assertEqual(run.call_count, 1)
        bind.assert_not_called()
        close.assert_not_called()

    def test_close_requires_explicit_apply_before_calling_writer_adapter(self):
        self.reserve()
        with patch('issue_lifecycle.git_source', return_value=fixtures.SOURCE), \
                patch('issue_lifecycle_github.committed_declaration', return_value={}), \
                patch('issue_lifecycle_github.source_readers', return_value=(None, None)), \
                patch('issue_lifecycle_github.close_issue') as close:
            code, output = self.selected('close')
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'explicit_apply_required')
        close.assert_not_called()

    def test_close_routes_distinct_open_and_closed_native_verifiers(self):
        self.reserve()
        verifier_modes = []
        def verify(*args, closed_readback=False, **kwargs):
            verifier_modes.append(closed_readback)
            return {'outcome': 'fixture', 'closed_readback': closed_readback}
        def close(get, write, policy, database, record, *, verify, verify_closed, now):
            self.assertFalse(verify()['closed_readback'])
            self.assertTrue(verify_closed()['closed_readback'])
            return {'outcome': 'held', 'reason': 'fixture_no_write'}
        with patch('issue_lifecycle.git_source', return_value=fixtures.SOURCE), \
                patch('issue_lifecycle_github.committed_declaration', return_value={}), \
                patch('issue_lifecycle_github.source_readers', return_value=(None, None)), \
                patch('issue_lifecycle_github.verify_closure', side_effect=verify), \
                patch('issue_lifecycle_github.close_issue', side_effect=close):
            code, output = self.selected('close', '--apply')
        self.assertEqual(code, 2)
        self.assertEqual(output['reason'], 'fixture_no_write')
        self.assertEqual(verifier_modes, [False, True])

    def test_reconciliation_uses_closed_native_evidence_without_writer(self):
        self.reserve()
        verifier_modes = []
        def verify(*args, closed_readback=False, **kwargs):
            verifier_modes.append(closed_readback)
            return {'outcome': 'closed', 'completion_verified': True}
        def reconcile(get, policy, database, record, *, verify, now):
            return verify()
        with patch('issue_lifecycle.git_source', return_value=fixtures.SOURCE), \
                patch('issue_lifecycle_github.committed_declaration', return_value={}), \
                patch('issue_lifecycle_github.source_readers', return_value=(None, None)), \
                patch('issue_lifecycle_github.verify_closure', side_effect=verify), \
                patch('issue_lifecycle_github.reconcile_closure', side_effect=reconcile), \
                patch('issue_lifecycle_github.close_issue') as close:
            code, output = self.selected('reconcile-close')
        self.assertEqual(code, 0)
        self.assertTrue(output['completion_verified'])
        self.assertEqual(verifier_modes, [True])
        close.assert_not_called()


if __name__ == '__main__':
    unittest.main()
