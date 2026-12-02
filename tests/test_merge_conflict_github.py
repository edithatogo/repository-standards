"""Provider pagination, visibility and queue concurrency contracts; no network."""

import base64
import copy
import io
import unittest
import urllib.error
from unittest.mock import patch

from merge_conflict_controller import ControllerError, empty_state, normalize, reconcile
from merge_conflict_github import (API, CENTRAL, MAX_RESPONSE, QueueStore, TransportError,
    _connection, canonical, decode, discover, observe)
from test_merge_conflict_controller import POLICY, fixture


def connection(nodes, cursor=None):
    return {'nodes': nodes, 'pageInfo': {'hasNextPage': cursor is not None, 'endCursor': cursor}}


class FakeAPI:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def graphql(self, query, variables):
        self.calls.append((query, variables))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return copy.deepcopy(result)

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return copy.deepcopy(result)


class DiscoveryTests(unittest.TestCase):
    def test_repository_pagination_and_nested_pr_pagination_both_complete(self):
        repo, pr = fixture()
        first = dict(repo, pullRequests=connection([pr], 'pr-page-2'))
        extra = dict(pr, number=2)
        second = dict(repo, databaseId=13, nameWithOwner='owner/second', pullRequests=connection([]))
        api = FakeAPI([
            {'user': {'repositories': connection([first], 'repo-page-2')}},
            {'repository': {'pullRequests': connection([extra])}},
            {'user': {'repositories': connection([second])}},
        ])
        result = discover(api, owner='owner')
        self.assertEqual([len(x['observations']) for x in result], [2, 0])
        self.assertEqual(api.calls[1][1]['cursor'], 'pr-page-2')
        self.assertEqual(api.calls[2][1]['cursor'], 'repo-page-2')
        self.assertTrue(all('search(' not in call[0] for call in api.calls))

    def test_missing_page_is_failure_not_zero_pr_success(self):
        repo, pr = fixture()
        first = dict(repo, pullRequests=connection([pr], 'more'))
        api = FakeAPI([{'user': {'repositories': connection([first])}}, TransportError('api_unavailable', 404)])
        with self.assertRaises(TransportError):
            discover(api, owner='owner')

    def test_public_discovery_refuses_private_and_nonowner_rows(self):
        repo, _ = fixture()
        for change in ({'isPrivate': True}, {'nameWithOwner': 'other/project'}):
            first = dict(repo, pullRequests=connection([]), **change)
            with self.subTest(change=change), self.assertRaises(ControllerError):
                discover(FakeAPI([{'user': {'repositories': connection([first])}}]), owner='owner')

    def test_single_repository_can_observe_private_data_without_public_queue(self):
        repo, pr = fixture()
        repo['isPrivate'] = True
        api = FakeAPI([{'repository': repo}, {'repository': {'pullRequests': connection([pr])}}])
        rows = discover(api, repository='owner/project')
        self.assertTrue(rows[0]['observations'][0]['private'])

    def test_cursor_cycle_and_duplicate_pr_are_refused(self):
        with self.assertRaises(ControllerError):
            _connection(connection([], 'same'), {'same'})
        repo, pr = fixture()
        api = FakeAPI([{'repository': repo}, {'repository': {'pullRequests': connection([pr, pr])}}])
        with self.assertRaises(ControllerError):
            discover(api, repository='owner/project')

    def test_observation_resolves_new_base_and_closed_pr_is_not_repaired(self):
        repo, pr = fixture()
        snapshot = normalize(repo, pr)
        pr['baseRef']['target']['oid'] = 'f' * 40
        pr['state'] = 'OPEN'
        fresh = observe(FakeAPI([{'repository': dict(repo, pullRequest=pr)}]), snapshot)
        self.assertEqual(fresh['base_sha'], 'f' * 40)
        pr['state'] = 'CLOSED'
        with self.assertRaises(ControllerError):
            observe(FakeAPI([{'repository': dict(repo, pullRequest=pr)}]), snapshot)


class QueueTests(unittest.TestCase):
    def state(self, private=False):
        repo, pr = fixture()
        snap = normalize(dict(repo, isPrivate=private), pr)
        state = empty_state()
        reconcile(snap, observe=lambda _: snap, prepare=lambda _: {'disposition': 'hold', 'reason': 'protected_path'},
                  state=state, policy_digest=POLICY)
        return state

    def test_private_queue_fails_before_any_remote_write(self):
        api = FakeAPI([])
        with self.assertRaises(ControllerError):
            QueueStore(api, CENTRAL).save(self.state(private=True))
        self.assertEqual(api.calls, [])

    def test_cannot_select_default_or_other_repository_for_queue(self):
        with self.assertRaises(ControllerError):
            QueueStore(FakeAPI([]), 'owner/project')

    def test_changed_queue_ref_is_not_overwritten_or_blindly_retried(self):
        api = FakeAPI([{'sha': 'a' * 40}, {'sha': 'b' * 40}, {'object': {'sha': 'd' * 40}}])
        store = QueueStore(api, CENTRAL)
        store.head = 'c' * 40
        with self.assertRaisesRegex(ControllerError, 'queue_concurrent_update'):
            store.save(self.state())
        self.assertFalse(any(call[0] == 'PATCH' for call in api.calls))
        self.assertEqual(api.calls[1][2]['parents'], ['c' * 40])

    def test_same_loaded_queue_avoids_empty_progress_commits(self):
        state = self.state()
        api = FakeAPI([{'private': False}, {'object': {'sha': 'a' * 40}},
                       {'encoding': 'base64', 'content': base64.b64encode(canonical(state)).decode()}])
        store = QueueStore(api, CENTRAL)
        loaded = store.load()
        self.assertEqual(store.save(loaded), 'a' * 40)
        self.assertEqual(len(api.calls), 3)

    def test_nonfastforward_server_rejection_has_no_force_fallback(self):
        api = FakeAPI([{'sha': 'a' * 40}, {'sha': 'b' * 40}, {'object': {'sha': 'c' * 40}},
                       TransportError('api_unavailable', 422)])
        store = QueueStore(api, CENTRAL)
        store.head = 'c' * 40
        with self.assertRaises(TransportError):
            store.save(self.state())
        self.assertEqual(api.calls[-1][2], {'sha': 'b' * 40, 'force': False})
        self.assertTrue(api.calls[-1][1].endswith('/git/refs/heads/automation/merge-conflicts-state'))


class TransportTests(unittest.TestCase):
    def test_gateway_failure_retries_only_read_operations_with_finite_budget(self):
        class Opener:
            def __init__(self):
                self.calls = 0
            def open(self, *args, **kwargs):
                self.calls += 1
                if self.calls < 3:
                    raise urllib.error.HTTPError('https://api.github.com/graphql', 502, 'fixture', {}, None)
                return io.BytesIO(b'{"data":{"user":{}}}')
        opener = Opener()
        with patch('merge_conflict_github.time.sleep') as sleep:
            api = API('invented-fixture-token', opener=opener)
            self.assertEqual(api.graphql('query{viewer{login}}', {}), {'user': {}})
            self.assertEqual(api.calls, 3)
            self.assertEqual([x.args[0] for x in sleep.call_args_list], [1, 2])
        opener = Opener()
        with patch('merge_conflict_github.time.sleep') as sleep:
            api = API('invented-fixture-token', opener=opener)
            with self.assertRaises(TransportError) as caught:
                api.request('POST', '/repos/owner/project/git/commits', {'tree': 'a' * 40})
            self.assertEqual(caught.exception.status, 502)
            self.assertEqual(api.calls, 1)
            sleep.assert_not_called()

    def test_json_duplicates_and_nonfinite_values_fail(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            with self.assertRaises(ControllerError):
                decode(raw)

    def test_response_budget_is_enforced_during_read(self):
        class Opener:
            def open(self, *args, **kwargs):
                return io.BytesIO(b'x' * (MAX_RESPONSE + 10))
        with self.assertRaisesRegex(TransportError, 'api_bytes_budget'):
            API('invented-fixture-token', opener=Opener()).request('GET', '/repos/owner/project')

    def test_graphql_partial_errors_fail_closed(self):
        api = API('invented-fixture-token')
        with patch.object(api, 'request', return_value={'data': {'user': {}}, 'errors': [{'message': 'private'}]}):
            with self.assertRaisesRegex(TransportError, 'graphql_incomplete'):
                api.graphql('query{viewer{login}}', {})


if __name__ == '__main__':
    unittest.main()
