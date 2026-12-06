"""Privacy-safe diagnostic regression for incomplete native PR observations."""

import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from merge_conflict_controller import ControllerError
from merge_conflict_github import discover, main
from test_merge_conflict_controller import fixture
from test_merge_conflict_github import FakeAPI, connection


class MetadataDiagnosticTests(unittest.TestCase):
    def api(self, pr):
        repo, _ = fixture()
        return FakeAPI([{'user': {'repositories': connection([
            dict(repo, pullRequests=connection([pr]))])}}])

    def failure(self, pr, path, kind):
        api = self.api(pr)
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        self.assertEqual(api.discovery_progress['metadata_fault'],
                         {'field': path, 'problem': kind, 'origin': 'nested_pr'})
        self.assertEqual(len(api.calls), 1)
        return api

    def test_null_head_repository_has_specific_diagnostic(self):
        _, pr = fixture()
        pr['headRepository'] = None
        self.failure(pr, 'headRepository', 'null')

    def test_missing_head_ref_has_specific_diagnostic(self):
        _, pr = fixture()
        del pr['headRef']
        self.failure(pr, 'headRef', 'missing')

    def test_null_nested_target_and_wrong_shape_are_distinct(self):
        _, pr = fixture()
        pr['baseRef']['target'] = None
        self.failure(pr, 'baseRef.target', 'null')
        _, pr = fixture()
        pr['headRef']['target'] = ['private-fixture-value']
        self.failure(pr, 'headRef.target', 'wrong_shape')

    def test_invalid_label_node_never_exposes_label_contents(self):
        _, pr = fixture()
        pr['labels']['nodes'] = [{'name': None, 'private': 'never-export-me'}]
        api = self.failure(pr, 'labels.nodes.name', 'null')
        self.assertNotIn('never-export-me', json.dumps(api.discovery_progress))
        self.assertNotIn('owner/project', json.dumps(api.discovery_progress))

    def test_continuation_origin_and_existing_error_preserved(self):
        repo, pr = fixture()
        bad = copy.deepcopy(pr)
        bad['number'] = 2
        del bad['headRepository']['databaseId']
        api = FakeAPI([{'user': {'repositories': connection([
            dict(repo, pullRequests=connection([pr], 'next'))])}},
            {'repository': {'pullRequests': connection([bad])}}])
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        self.assertEqual(api.discovery_progress['metadata_fault'],
                         {'field': 'headRepository.databaseId', 'problem': 'missing',
                          'origin': 'paged_pr'})
        self.assertEqual(api.discovery_progress['responses_received'], 2)
        self.assertEqual(len(api.calls), 2)

    def test_failed_inventory_does_not_prepare_or_publish(self):
        _, pr = fixture()
        pr['headRepository'] = None
        api = self.api(pr)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / 'report'
            # Use the existing controller error handling and report path.
            with patch('merge_conflict_github.API', return_value=api), \
                    patch('merge_conflict_github.prepare') as prepare, \
                    patch('merge_conflict_github.source_identity', return_value='a' * 64), \
                    patch('merge_conflict_github.QueueStore') as store, \
                    redirect_stdout(io.StringIO()):
                store.return_value.load.return_value = {'items': {}}
                result = main(['--public-owner', 'owner', '--persist-public-queue',
                               '--prepare-limit', '0', '--output', str(out)])
            report = json.loads((out / 'summary.json').read_text())
            self.assertEqual(result, 2)
            self.assertIs(report['coverage_complete'], False)
            self.assertEqual(report['results'], [])
            self.assertIsNone(report['queue_commit'])
            self.assertEqual(report['error'], 'incomplete_provider_metadata')
            self.assertEqual(report['discovery_progress']['metadata_fault']['field'],
                             'headRepository')
            prepare.assert_not_called()
            store.return_value.save.assert_not_called()

    def point_recheck(self, direct_change=None, target=None, second_change=None):
        repo, pr = fixture()
        initial = dict(pr, baseRef=None)
        direct = dict(initial, state='OPEN', baseRefName='main')
        direct.update(direct_change or {})
        second = copy.deepcopy(direct)
        second.update(second_change or {})
        api = FakeAPI([
            {'user': {'repositories': connection([
                dict(repo, pullRequests=connection([initial]))])}},
            {'repository': dict(repo, pullRequest=direct)},
            {'repository': dict(repo, pullRequest=second, namedTarget=target)},
        ])
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        fault = api.discovery_progress['metadata_fault']
        self.assertEqual(fault, {'field': 'baseRef', 'problem': 'null', 'origin': 'nested_pr'})
        return api

    def test_null_base_ref_point_read_and_missing_named_target_stay_held(self):
        api = self.point_recheck()
        self.assertEqual(len(api.calls), 3)
        self.assertEqual(api.discovery_progress['base_ref_recheck'],
                         'native_ref_null_named_target_unavailable')
        self.assertEqual(api.calls[1][1], {'owner': 'owner', 'name': 'project', 'number': 1})
        self.assertEqual(api.calls[2][1]['qualifiedName'], 'refs/heads/main')

    def test_named_target_alone_cannot_replace_null_native_ref(self):
        api = self.point_recheck(target={'name': 'main', 'target': {'oid': 'c' * 40}})
        self.assertEqual(api.discovery_progress['base_ref_recheck'],
                         'native_ref_null_named_target_present')
        self.assertEqual(len(api.calls), 3)
        self.assertNotIn('owner/project', json.dumps(api.discovery_progress))
        self.assertNotIn('c' * 40, json.dumps(api.discovery_progress))

    def test_complete_corroborated_point_read_is_diagnostic_not_admission(self):
        _, pr = fixture()
        api = self.point_recheck(direct_change={'baseRef': pr['baseRef']},
                                 target={'name': 'main', 'target': {'oid': 'c' * 40}})
        self.assertEqual(api.discovery_progress['base_ref_recheck'],
                         'native_ref_and_named_target_present')
        self.assertEqual(len(api.calls), 3)

    def test_point_identity_change_stops_without_a_target_read(self):
        api = self.point_recheck(direct_change={'headRefOid': 'd' * 40})
        self.assertEqual(api.discovery_progress['base_ref_recheck'], 'identity_changed')
        self.assertEqual(len(api.calls), 2)

    def test_target_read_drift_never_reports_corroboration(self):
        _, pr = fixture()
        api = self.point_recheck(direct_change={'baseRef': pr['baseRef']},
                                 target={'name': 'main', 'target': {'oid': 'c' * 40}},
                                 second_change={'headRefOid': 'd' * 40})
        self.assertEqual(api.discovery_progress['base_ref_recheck'], 'identity_changed')
        self.assertEqual(len(api.calls), 3)
