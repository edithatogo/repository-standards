"""F03 reader compatibility: populated continuation, no new state writer."""
import copy
import json
import unittest

import local_reconcile as local
import merge_conflict_controller as controller
import merge_conflict_github as github
import test_merge_conflict_github as fixture
import test_local_reconcile as local_fixture


def populated(items=None):
    return {'schema_version': 2, 'items': {} if items is None else items,
            'continuation': {
                'collector_sha256': 'a' * 64, 'policy_sha256': 'b' * 64,
                'last_repository_id': 101,
                'repositories': [
                    {'repository_id': 101, 'repository': 'edithatogo/fixture',
                     'inventory_sha256': 'c' * 64, 'observed_at': '2026-12-12T00:00:00Z',
                     'last_subject': {'kind': 'pr', 'number': 7, 'ref': 'fix/example',
                                      'head_sha': 'd' * 40, 'base_ref': 'main',
                                      'base_sha': 'e' * 40}},
                    {'repository_id': 102, 'repository': 'edithatogo/example',
                     'inventory_sha256': 'f' * 64, 'observed_at': '2026-12-12T00:01:00Z',
                     'last_subject': {'kind': 'branch', 'number': None, 'ref': 'main',
                                      'head_sha': '1' * 40, 'base_ref': None,
                                      'base_sha': None}}]}}


class ContinuationCompatibilityTests(unittest.TestCase):
    def store(self, state, extra=()):
        responses = fixture.QueueTests().load_responses(state) + list(extra)
        api = fixture.FakeAPI(responses)
        return github.QueueStore(api, github.CENTRAL), api

    def test_legacy_default_is_exact_and_populated_v2_is_readable(self):
        self.assertEqual(controller.empty_state(), {'schema_version': 1, 'items': {}})
        state = populated()
        before = copy.deepcopy(state)
        self.assertEqual(controller.validate_state(state), before)
        self.assertEqual(state, before)

    def test_reject_unknown_versions_and_non_integer_versions(self):
        for version in (True, False, 1.0, 2.0, 3, '2'):
            with self.subTest(version=version), self.assertRaises(controller.ControllerError):
                controller.validate_state({'schema_version': version, 'items': {}})

    def test_populated_continuation_validation_is_strict(self):
        mutations = (
            lambda c: c.update(collector_sha256='main'),
            lambda c: c.update(policy_sha256='x' * 64),
            lambda c: c.update(last_repository_id=True),
            lambda c: c.update(last_repository_id=999),
            lambda c: c.update(repositories=[]),
            lambda c: c['repositories'].append(copy.deepcopy(c['repositories'][0])),
            lambda c: c['repositories'][1].update(repository='EDITHATOGO/FIXTURE'),
            lambda c: c['repositories'][0].update(repository='other/project'),
            lambda c: c['repositories'][0].update(repository_id=0),
            lambda c: c['repositories'][0].update(observed_at='2026-02-30T00:00:00Z'),
            lambda c: c['repositories'][0].update(inventory_sha256='x'),
            lambda c: c['repositories'][0]['last_subject'].update(number=True),
            lambda c: c['repositories'][0]['last_subject'].update(ref='fix/../other'),
            lambda c: c['repositories'][0]['last_subject'].update(base_sha=None),
            lambda c: c['repositories'][1]['last_subject'].update(base_ref='main'),
            lambda c: c['repositories'][1]['last_subject'].update(number=1),
            lambda c: c.update(extra='unexpected'),
        )
        for i, mutate in enumerate(mutations):
            state = populated()
            mutate(state['continuation'])
            with self.subTest(case=i), self.assertRaises(controller.ControllerError):
                controller.validate_state(state)

    def test_loaded_populated_state_noop_and_ordinary_update_preserve_checkpoint(self):
        original = populated(fixture.QueueTests().state()['items'])
        store, api = self.store(original, [
            {'sha': 'b' * 40}, {'sha': 'c' * 40},
            {'object': {'sha': 'a' * 40}}, {},
            {'object': {'sha': 'c' * 40, 'type': 'commit'}}])
        state = store.load()
        self.assertEqual(store.save(state), 'a' * 40)
        self.assertEqual(len(api.calls), 5)
        row = local_fixture.snapshot()
        controller.reconcile(row, observe=lambda _: row,
                             prepare=lambda _: {'disposition': 'deferred', 'reason': 'acquisition_timeout'},
                             state=state, policy_digest=local_fixture.POLICY)
        self.assertEqual(store.save(state), 'c' * 40)
        uploaded = json.loads(api.calls[5][2]['tree'][0]['content'])
        self.assertEqual(uploaded, state)
        self.assertEqual(uploaded['continuation'], original['continuation'])
        for key, item in original['items'].items():
            self.assertEqual(uploaded['items'][key], item)
        self.assertEqual(api.calls[6][2]['parents'], ['a' * 40])
        self.assertEqual(api.calls[8][2], {'sha': 'c' * 40, 'force': False})
        self.assertEqual(store.save(state), 'c' * 40)
        self.assertEqual(len(api.calls), 10)

    def test_reader_only_refuses_new_v2_or_schema_promotion(self):
        state = populated()
        api = fixture.FakeAPI([])
        with self.assertRaises(controller.ControllerError):
            github.QueueStore(api, github.CENTRAL).save(state)
        self.assertEqual(api.calls, [])
        store, api = self.store(controller.empty_state())
        store.load()
        with self.assertRaises(controller.ControllerError):
            store.save(state)
        self.assertEqual(len(api.calls), 5)

    def test_loaded_v2_refuses_downgrade_or_checkpoint_replacement_before_write(self):
        for change in ('downgrade', 'replace', 'remove'):
            store, api = self.store(populated())
            state = store.load()
            if change == 'downgrade':
                state = controller.empty_state()
            elif change == 'replace':
                state['continuation']['last_repository_id'] = 102
            else:
                del state['continuation']
            with self.subTest(change=change), self.assertRaises(controller.ControllerError):
                store.save(state)
            self.assertEqual(len(api.calls), 5)

    def test_policy_revision_does_not_erase_charged_history_or_reuse_old_candidate(self):
        row = local_fixture.snapshot()
        state = populated()
        calls = []
        def prepare(value):
            calls.append(value)
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'f' * 40}
        old_policy, new_policy = '3' * 64, '4' * 64
        controller.reconcile(row, observe=lambda _: row, prepare=prepare, state=state,
                             policy_digest=old_policy)
        original = copy.deepcopy(state)
        controller.reconcile(row, observe=lambda _: row, prepare=prepare, state=state,
                             policy_digest=new_policy)
        old_key = controller.operation_key(row, old_policy)
        self.assertEqual(state['items'][old_key], original['items'][old_key])
        self.assertEqual(state['items'][old_key]['attempts'], 1)
        self.assertEqual(state['continuation'], original['continuation'])
        self.assertEqual(len(calls), 2)
        controller.validate_state(state)

    def test_local_view_reads_v2_without_mutation_or_authority(self):
        state = populated()
        row = local_fixture.snapshot()
        before = copy.deepcopy(state)
        report = local.inspect_queue([local_fixture.repository(row)], state,
                                     queue_commit=local_fixture.QUEUE,
                                     policy_digest=local_fixture.POLICY)
        self.assertEqual(report['disposition'], 'observed')
        self.assertEqual(report['items'][0]['recorded_attempts'], 0)
        self.assertFalse(report['queue_write_authorized'])
        self.assertFalse(report['execute_authorized'])
        self.assertEqual(state, before)
        self.assertEqual(local.inspect_queue([local_fixture.repository(row)], state,
                                             queue_commit=None,
                                             policy_digest=local_fixture.POLICY)['disposition'], 'hold')


if __name__ == '__main__':
    unittest.main()
