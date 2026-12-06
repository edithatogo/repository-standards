"""Read-only advisory qualification, using explicit dependency fixtures."""

import copy
import unittest

from merge_conflict_advisory_qualification import qualify


POLICY = 'a' * 64
SOURCE = 'b' * 40


class FakeAPI:
    def __init__(self):
        self.calls = 0
        self.methods = []

    def request(self, method, path):
        self.calls += 1
        self.methods.append(method)
        return {}

    def graphql(self, query, variables):
        self.calls += 1
        return {}


class AdvisoryQualificationTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeAPI()
        self.repos = [{'databaseId': 1, 'observations': [{}, {}],
                       'unavailable_targets': []},
                      {'databaseId': 2, 'observations': [],
                       'unavailable_targets': [{}]}]
        self.rows = [{'repository_id': 1, 'status': 'scoped_recheck_passed',
                      'reason': 'advisory_recheck_only'},
                     {'repository_id': 2, 'status': 'held',
                      'reason': 'repository_has_unavailable_target'}]
        self.attempted = 1
        self.retention = dict(scope='public_read_only_qualification',
                              disposition='observed_public', open_prs=3,
                              automatic_deletion_enabled=True,
                              retention_holds=[{'parent_number': 3}],
                              inventory_sha256='c' * 64,
                              evidence_authenticated=False, remote_freshness_verified=False,
                              delete_authorized=False, retarget_authorized=False,
                              write_authorized=False, merge_authorized=False,
                              inference_authorized=False)
        self.context = dict(repository='edithatogo/repository-standards',
                            ref='refs/heads/main', event='workflow_dispatch',
                            revision=SOURCE, run_id=10, run_attempt=1)

    def discover(self, api, **kwargs):
        self.assertEqual(kwargs, dict(owner='edithatogo', account_unavailable=True))
        api.graphql('query { viewer { login } }', {})
        return copy.deepcopy(self.repos)

    def isolate(self, api, repos, **kwargs):
        self.assertEqual(repos, self.repos)
        self.assertEqual(kwargs, dict(owner='edithatogo', policy_digest=POLICY))
        return copy.deepcopy(self.rows), self.attempted

    def observe(self, **kwargs):
        get = kwargs.pop('get')
        self.assertEqual(kwargs, dict(repository='edithatogo/repository-standards',
                                      repository_id=1318044577, default_branch='main',
                                      scope='public_read_only_qualification'))
        get('/repos/edithatogo/repository-standards')
        return copy.deepcopy(self.retention)

    def run_qualification(self, **kw):
        args = dict(api=self.api, discover=self.discover, isolate=self.isolate,
                    observe_retention=self.observe, context=self.context,
                    policy_digest=POLICY)
        args.update(kw)
        report = qualify(**args)
        for flag in ('write_authorized', 'merge_authorized', 'delete_authorized',
                     'retarget_authorized', 'inference_authorized',
                     'evidence_authenticated', 'queue_mutation_authorized'):
            self.assertIs(report[flag], False)
        return report

    def test_retention_risk_and_incomplete_repair_coverage_are_accounted(self):
        report = self.run_qualification()
        self.assertEqual(report['disposition'], 'observed_public_advisories')
        self.assertEqual(report['enumerated_prs'], 3)
        self.assertEqual(report['unavailable_targets'], 1)
        self.assertEqual(report['scoped_rechecks_passed'], 1)
        self.assertEqual(report['retention_holds'], 1)
        self.assertFalse(report['repair_snapshot_coverage_complete'])
        self.assertEqual(self.api.methods, ['GET'])
        self.assertNotIn('parent_number', repr(report))

    def test_scope_validation_precedes_provider_calls(self):
        for change in ({'repository': 'owner/other'}, {'ref': 'refs/heads/other'},
                       {'event': 'pull_request'}, {'run_id': True}, {'revision': 'invalid'}):
            with self.subTest(change=change):
                report = self.run_qualification(context=dict(self.context, **change))
                self.assertEqual(report['disposition'], 'hold')
                self.assertEqual(self.api.calls, 0)

    def test_no_exercised_isolation_or_changed_recheck_is_not_success(self):
        self.rows[0].update(status='held', reason='repository_recheck_changed')
        self.assertEqual(self.run_qualification()['disposition'], 'hold')
        self.rows[0].update(reason='no_eligible_target')
        self.attempted = 0
        self.assertEqual(self.run_qualification()['disposition'], 'hold')

    def test_retention_failure_or_authority_claim_is_not_success(self):
        original = copy.deepcopy(self.retention)
        for change in ({'disposition': 'hold'}, {'scope': 'synthetic'},
                       {'delete_authorized': True}, {'inventory_sha256': 'bad'},
                       {'automatic_deletion_enabled': None}):
            with self.subTest(change=change):
                self.retention = dict(original, **change)
                self.assertEqual(self.run_qualification()['disposition'], 'hold')

    def test_inconsistent_isolation_accounting_refused(self):
        for change in ('duplicate', 'missing', 'extra', 'attempted'):
            with self.subTest(change=change):
                self.rows = [{'repository_id': 1, 'status': 'scoped_recheck_passed',
                              'reason': 'advisory_recheck_only'},
                             {'repository_id': 2, 'status': 'held',
                              'reason': 'repository_has_unavailable_target'}]
                self.attempted = 1
                if change == 'duplicate':
                    self.rows[1]['repository_id'] = 1
                elif change == 'missing':
                    self.rows.pop()
                elif change == 'extra':
                    self.rows.append(dict(self.rows[0], repository_id=99))
                else:
                    self.attempted = 5
                self.assertEqual(self.run_qualification()['disposition'], 'hold')

    def test_proxy_refuses_mutation_without_forwarding(self):
        def bad_discover(api, **kw):
            api.request('PATCH', '/repos/edithatogo/repository-standards', {})
            raise AssertionError('mutation forwarded')
        self.assertEqual(self.run_qualification(discover=bad_discover)['disposition'], 'hold')
        self.assertEqual(self.api.calls, 0)

    def test_provider_error_is_source_free_hold(self):
        def unavailable(*args, **kw):
            raise OSError('private-error-text')
        report = self.run_qualification(discover=unavailable)
        self.assertEqual(report['disposition'], 'hold')
        self.assertNotIn('private-error-text', repr(report))
