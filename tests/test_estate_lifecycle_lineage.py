"""Bounded lineage collection with synthetic provider replies only."""
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
import unittest

from estate_evidence import EvidenceError, digest, empty_row, make_snapshot
from estate_lifecycle_lineage import observe_lineage

NOW = datetime(2026, 12, 6, 8, tzinfo=UTC)
HEAD = 'a' * 40
NAME = 'example/project'
BRANCH = 'release/current'


def fixture(*, fork=True, private=False):
    meta = dict(id=101, full_name=NAME, owner={'login': 'example'},
                private=private, fork=fork, archived=False, disabled=False,
                default_branch=BRANCH, created_at='2026-01-01T00:00:00Z',
                visibility='private' if private else 'public')
    if fork:
        meta['parent'] = {'id': 202}
        meta['source'] = {'id': 303}
    row = empty_row(meta, NOW - timedelta(minutes=1))
    row.update(source_sha=HEAD, head_stable=True, empty=False)
    snap = make_snapshot([row], dict(source='authenticated_owned', complete=True,
                                    problems=[], unobservable_owned_total=None),
                         dict(counts={}, unavailable=[]), NOW - timedelta(minutes=1),
                         'b' * 40, 1, [])
    ref = dict(ref='refs/heads/' + BRANCH, object={'type': 'commit', 'sha': HEAD})
    return snap, meta, ref


def reply(value=None, *, status=200, reason=None, more=False):
    return SimpleNamespace(status=status, reason=reason, more=more, value=value)


class API:
    def __init__(self, replies):
        self.replies = list(replies)
        self.paths = []

    def get(self, path):
        self.paths.append(path)
        if not self.replies:
            raise AssertionError('unexpected request')
        return self.replies.pop(0)


def api_for(meta, ref):
    return API([reply(deepcopy(meta)), reply(deepcopy(ref)),
                reply(deepcopy(ref)), reply(deepcopy(meta))])


def run(snap, api, **changes):
    args = dict(repository_id=101, owner='example',
                expected_snapshot_sha256=digest(snap), clock=lambda: NOW)
    return observe_lineage(api, snap, **(args | changes))


class LifecycleLineageTests(unittest.TestCase):
    def test_parent_is_direct_not_root_and_exact_head_is_bound(self):
        snap, meta, ref = fixture()
        api = api_for(meta, ref)
        result = run(snap, api)
        self.assertEqual(result['state'], 'observed')
        self.assertEqual(result['source_sha'], HEAD)
        self.assertEqual(result['snapshot_sha256'], digest(snap))
        self.assertEqual(result['observation']['upstream_id'], 202)
        self.assertEqual(result['observation']['observed_at'], NOW.isoformat())
        self.assertEqual(api.paths, ['/repos/example/project',
                                     '/repos/example/project/git/ref/heads/release%2Fcurrent',
                                     '/repos/example/project/git/ref/heads/release%2Fcurrent',
                                     '/repos/example/project'])
        self.assertNotIn('approved', result)
        for flag in ('write_authorized', 'model_authorized', 'security_exemption', 'snapshot_verified'):
            self.assertIs(result[flag], False)

    def test_nonfork_current_parent_absence_not_historical_ownership(self):
        snap, meta, ref = fixture(fork=False, private=True)
        result = run(snap, api_for(meta, ref))
        self.assertEqual(result['state'], 'observed')
        self.assertIsNone(result['observation']['upstream_id'])
        self.assertNotIn('origin', result['observation'])
        self.assertNotIn('approved', result)

    def test_missing_or_invalid_parent_on_fork_holds(self):
        for parent in (None, {}, {'id': True}, {'id': 101}, {'id': -1}):
            with self.subTest(parent=parent):
                snap, meta, ref = fixture()
                meta['parent'] = parent
                self.assertEqual(run(snap, api_for(meta, ref))['state'], 'held')
        snap, meta, ref = fixture()
        del meta['parent']
        self.assertEqual(run(snap, api_for(meta, ref))['state'], 'held')

    def test_nonfork_with_parent_or_source_conflict_holds(self):
        for key in ('parent', 'source'):
            snap, meta, ref = fixture(fork=False)
            meta[key] = {'id': 202}
            self.assertEqual(run(snap, api_for(meta, ref))['state'], 'held')

    def test_inconsistent_or_unavailable_metadata_holds_without_raw_error(self):
        for change in ({'id': 999}, {'id': True}, {'full_name': 'example/renamed'},
                       {'owner': {'login': 'other'}}, {'fork': False},
                       {'archived': True}, {'default_branch': 'main'},
                       {'visibility': 'internal'}, {'private': 0}, {'visibility': 'private'}):
            with self.subTest(change=change):
                snap, meta, ref = fixture()
                meta.update(change)
                result = run(snap, api_for(meta, ref))
                self.assertEqual(result['state'], 'held')
                self.assertNotIn('observation', result)
        snap, meta, ref = fixture()
        for status in (403, 404, 429):
            result = run(snap, API([reply({'message': 'sensitive'}, status=status)]))
            self.assertEqual(result['state'], 'held')
            self.assertNotIn('sensitive', str(result))

    def test_mid_observation_head_or_lineage_change_holds(self):
        snap, meta, ref = fixture()
        for changed_ref in (dict(ref, object={'type': 'commit', 'sha': 'c' * 40}),
                            dict(ref, ref='refs/heads/other'),
                            dict(ref, object={'type': 'tag', 'sha': HEAD})):
            api = API([reply(meta), reply(ref), reply(changed_ref), reply(meta)])
            self.assertEqual(run(snap, api)['state'], 'held')
        api = API([reply(meta), reply(ref), reply(ref), reply(dict(meta, parent={'id': 404}))])
        self.assertEqual(run(snap, api)['state'], 'held')

    def test_ineligible_or_unsafe_inventory_never_requests(self):
        for changes in ({'head_stable': False}, {'empty': True}, {'source_sha': None}):
            snap, meta, ref = fixture()
            snap['repositories'][0].update(changes)
            api = API([])
            self.assertEqual(run(snap, api)['state'], 'held')
            self.assertEqual(api.paths, [])
        snap, meta, ref = fixture()
        snap['repositories'][0]['repository']['full_name'] = 'example/..'
        api = API([])
        self.assertEqual(run(snap, api)['state'], 'held')
        self.assertEqual(api.paths, [])

    def test_partial_stale_or_unbound_snapshot_rejects_before_request(self):
        for change in ('partial', 'stale', 'digest', 'duplicate', 'boolean_version'):
            snap, meta, ref = fixture()
            kwargs = {}
            if change == 'partial':
                snap['discovery']['complete'] = False
            elif change == 'stale':
                snap['expires_at'] = NOW.isoformat()
            elif change == 'digest':
                kwargs['expected_snapshot_sha256'] = '0' * 64
            elif change == 'duplicate':
                snap['repositories'].append(deepcopy(snap['repositories'][0]))
            else:
                snap['schema_version'] = True
            api = API([])
            with self.assertRaises(EvidenceError):
                run(snap, api, **kwargs)
            self.assertEqual(api.paths, [])

    def test_expired_or_backward_clock_at_end_holds(self):
        for end in (NOW + timedelta(days=1), NOW - timedelta(seconds=1)):
            snap, meta, ref = fixture()
            times = iter([NOW, end])
            self.assertEqual(run(snap, api_for(meta, ref), clock=lambda: next(times))['state'], 'held')

    def test_unknown_selected_id_and_owner_mismatch_never_requests(self):
        snap, meta, ref = fixture()
        for kwargs in ({'repository_id': 999}, {'owner': 'other'}, {'repository_id': True}):
            api = API([])
            with self.assertRaises(EvidenceError):
                run(snap, api, **kwargs)
            self.assertEqual(api.paths, [])
