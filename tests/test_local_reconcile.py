"""Local coordination must never become a consumer executor or a second writer."""
import copy
import contextlib
import io
import unittest
from unittest.mock import patch

import local_reconcile as local
import merge_conflict_github as github
from merge_conflict_controller import MAX_ATTEMPTS, empty_state, operation_key

OWNER = 'edithatogo'
REPO = OWNER + '/fixture'
POLICY = 'a' * 64
QUEUE = 'b' * 40


def snapshot(number=1, **extra):
    return {'repository': REPO, 'repository_id': 101, 'private': False,
            'archived': False, 'number': number, 'head_sha': '1' * 40,
            'head_ref_sha': '1' * 40, 'head_repository_id': 101,
            'pr_base_sha': '2' * 40, 'base_sha': '2' * 40, 'base_ref': 'main',
            'draft': False, 'hold_label': False, 'labels_incomplete': False,
            'mergeable': 'CONFLICTING', 'merge_state': 'DIRTY',
            'review_decision': None, **extra}


def repository(*rows, **extra):
    return {'nameWithOwner': REPO, 'databaseId': 101, 'isPrivate': False,
            'isArchived': False, 'observations': list(rows),
            'unavailable_targets': [], **extra}


def record(state, row, *, attempts=MAX_ATTEMPTS, status='deferred', reason='preparation_unavailable'):
    state['items'][operation_key(row, POLICY)] = {
        'snapshot': row, 'status': status, 'reason': reason, 'attempts': attempts,
        'fingerprints': [], 'policy_sha256': POLICY}


class LocalReconcileTests(unittest.TestCase):
    def plan(self, *rows, state=None, queue=QUEUE):
        return local.inspect_queue([repository(*rows)], state if state is not None else empty_state(),
                                   queue_commit=queue, policy_digest=POLICY)

    def test_canonical_eligibility_holds_and_no_authority(self):
        rows = [snapshot(1), snapshot(2, draft=True), snapshot(3, head_repository_id=999),
                snapshot(4, review_decision='CHANGES_REQUESTED'), snapshot(5, hold_label=True),
                snapshot(6, labels_incomplete=True), snapshot(7, head_ref_sha='3' * 40),
                snapshot(8, mergeable='UNKNOWN'),
                snapshot(9, mergeable='MERGEABLE', merge_state='CLEAN')]
        result = self.plan(*rows)
        self.assertEqual(result['disposition'], 'observed')
        self.assertEqual([r['route'] for r in result['items']],
                         ['central_preparation_required', 'held', 'held', 'held', 'held',
                          'held', 'held', 'deferred', 'clear'])
        self.assertEqual([r['reason'] for r in result['items'][1:7]],
                         ['draft', 'fork_requires_owner_route', 'changes_requested', 'explicit_hold',
                          'incomplete_labels', 'head_metadata_stale'])
        for flag in ('write_authorized', 'merge_authorized', 'execute_authorized',
                     'inference_authorized', 'consumer_suite_verified', 'freshness_verified',
                     'queue_write_authorized'):
            self.assertIs(result[flag], False)
        self.assertEqual(result['preparation_attempts'], 0)

    def test_existing_attempt_budget_and_base_identity_without_state_mutation(self):
        row = snapshot()
        state = empty_state()
        record(state, row)
        before = copy.deepcopy(state)
        report = self.plan(row, state=state)
        self.assertEqual(report['items'][0]['route'], 'hold_attempt_budget')
        self.assertEqual(report['items'][0]['recorded_attempts'], MAX_ATTEMPTS)
        new = self.plan(snapshot(base_sha='3' * 40), state=state)
        self.assertEqual(new['items'][0]['route'], 'central_preparation_required')
        self.assertEqual(new['items'][0]['recorded_attempts'], 0)
        self.assertEqual(state, before)

    def test_recorded_terminal_result_remains_advisory_and_new_hold_wins(self):
        row = snapshot()
        state = empty_state()
        record(state, row, status='agent_required', reason='qualified_agent_required')
        result = self.plan(row, state=state)
        self.assertEqual(result['items'][0]['route'], 'inspect_recorded_result')
        self.assertEqual(self.plan(snapshot(draft=True), state=state)['items'][0]['route'], 'held')
        self.assertEqual(self.plan(row, queue=None)['items'][0]['route'], 'hold_queue_unobserved')
        self.assertIsNone(self.plan(row, queue=None)['items'][0]['recorded_attempts'])

    def test_incomplete_or_private_inventory_fails_closed(self):
        for repo in (repository(snapshot(), isPrivate=True),
                     repository(snapshot(), snapshot()),
                     repository(snapshot(), unavailable_targets=[{'number': 2}]),
                     repository(snapshot(review_decision='bogus'))):
            with self.subTest(repo=repo):
                result = local.inspect_queue([repo], empty_state(), queue_commit=QUEUE,
                                             policy_digest=POLICY)
                self.assertEqual(result['disposition'], 'hold')
                self.assertEqual(result['items'], [])

    def test_native_transport_reuses_existing_queue_and_never_saves_or_prepares(self):
        state = empty_state()
        row = snapshot()
        with patch.object(github, 'discover', return_value=[repository(row)]) as discover, \
                patch.object(github, 'QueueStore') as store, \
                patch.object(github, 'source_identity', return_value=POLICY), \
                patch.object(github, 'prepare') as prepare, \
                patch.object(github, 'acquire') as acquire:
            store.return_value.load.return_value = state
            store.return_value.head = QUEUE
            result = local.collect(object(), repository=REPO)
        self.assertEqual(result['disposition'], 'observed')
        discover.assert_called_once()
        self.assertTrue(discover.call_args.kwargs['account_unavailable'])
        self.assertEqual(store.call_args.args[1], github.CENTRAL)
        store.return_value.load.assert_called_once_with()
        store.return_value.save.assert_not_called()
        prepare.assert_not_called()
        acquire.assert_not_called()

    def test_provider_error_is_sanitized_and_does_not_reset_queue(self):
        with patch.object(github, 'discover', side_effect=OSError('private raw provider data')):
            result = local.collect(object(), repository=REPO)
        self.assertEqual(result['disposition'], 'hold')
        self.assertNotIn('private raw provider data', str(result))
        self.assertEqual(result['items'], [])
        self.assertEqual(result['preparation_attempts'], 0)

    def test_read_only_transport_rejects_mutations_before_transport(self):
        api = local.ReadOnlyAPI('fixture-token')
        with patch.object(github.API, 'request', return_value={}) as request:
            for method, path, payload in (('POST', '/repos/example/repo/git/refs', {}),
                                          ('PATCH', '/repos/example/repo/git/refs/heads/main', {}),
                                          ('POST', '/graphql', {'query': 'mutation { x }'})):
                with self.assertRaisesRegex(ValueError, '^local_writer_refused$'):
                    api.request(method, path, payload)
            with self.assertRaisesRegex(ValueError, '^local_writer_refused$'):
                api.graphql_mutation('mutation($input:UpdateRefsInput!){updateRefs(input:$input){clientMutationId}}',
                                     {'input': {}})
            request.assert_not_called()
            api.request('GET', '/repos/example/repo')
            api.request('POST', '/graphql', {'query': 'query { viewer { login } }', 'variables': {}},
                        read_only_graphql=True)
            self.assertEqual(request.call_count, 2)

    def test_legacy_invocation_requires_explicit_scope_and_never_calls_provider(self):
        with patch.object(local, 'collect') as collect, contextlib.redirect_stderr(io.StringIO()):
            for args in ([], ['--dry-run'], ['--repository', 'other/repo'],
                         ['--public-owner', 'other'], ['--repository', REPO, '--apply']):
                with self.assertRaises(SystemExit):
                    local.main(args)
            collect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
