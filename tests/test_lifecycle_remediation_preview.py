"""Synthetic, offline qualification; no repository, model or write authority."""
from copy import deepcopy
from datetime import UTC, datetime, timedelta
import unittest

from estate_evidence import digest, empty_row, make_snapshot
from lifecycle_remediation_preview import preview
from plan_managed_remediation import PlanError

NOW = datetime(2026, 12, 6, 8, tzinfo=UTC)
HEAD = 'a' * 40


def fixtures():
    repos, audit_rows, records = [], [], []
    for rid, name in ((101, 'example/active'), (102, 'example/reference')):
        repo = dict(id=rid, full_name=name, private=True, fork=False,
                    archived=False, disabled=False, default_branch='main',
                    created_at='2026-01-01T00:00:00+00:00')
        row = empty_row(repo, NOW - timedelta(minutes=5))
        row.update(source_sha=HEAD, head_stable=True, empty=False)
        repos.append(row)
        audit_rows.append(dict(repository=name, repository_id=rid, source_sha=HEAD,
                               violations=['agents', 'managed:AGENTS.md'],
                               controls={'agents': False, 'managed:AGENTS.md': False}))
        records.append(dict(repository_id=rid, source_sha=HEAD,
                            observation=dict(repository_id=rid, upstream_id=None, fork=False,
                                             visibility='private', archived=False, disabled=False,
                                             observed_at=NOW.isoformat()),
                            approved=dict(repository_id=rid, upstream_id=None if rid == 101 else 202,
                                          origin='owned' if rid == 101 else 'fork',
                                          disposition='active_owned_product' if rid == 101 else 'reference_only',
                                          owner_approved=True, expected_fork=False,
                                          expected_visibility='private', evidence='synthetic-only',
                                          review_after=(NOW + timedelta(days=1)).isoformat())))
    snapshot = make_snapshot(repos, dict(source='authenticated_owned', complete=True,
                                         problems=[], unobservable_owned_total=None),
                             dict(counts={}, unavailable=[]), NOW - timedelta(minutes=5),
                             'b' * 40, 1, [])
    audit = dict(generated_at=NOW.isoformat(), repository_count=2, repositories=audit_rows)
    bindings = dict(snapshot_sha256=digest(snapshot), audit_sha256=digest(audit), records=records)
    return audit, snapshot, bindings


def run(audit, snapshot, bindings, *, rebind=True, **kw):
    if rebind:
        bindings.update(snapshot_sha256=digest(snapshot), audit_sha256=digest(audit))
    return preview(audit, snapshot, bindings, now=NOW, limit=1,
                   **(dict(expected_snapshot_sha256=digest(snapshot),
                           expected_audit_sha256=digest(audit),
                           expected_bindings_sha256=digest(bindings)) | kw))


class LifecycleRemediationPreviewTests(unittest.TestCase):
    def test_reference_is_restricted_active_is_only_a_proposal(self):
        a, s, b = fixtures()
        r = run(a, s, b)
        self.assertEqual(r['repository_count'], 2)
        self.assertEqual(r['held_repository_count'], 1)
        self.assertEqual(r['total_candidates'], 1)
        self.assertEqual(r['lifecycle_preview']['restricted'], 1)
        self.assertEqual(r['bounded_operations'][0]['repository'], 'example/active')
        self.assertFalse(r['bounded_operations'][0]['automerge_eligible'])
        for key in ('write_authorized', 'model_authorized', 'security_exemption', 'snapshot_verified'):
            self.assertIs(r[key], False)

    def test_legacy_name_only_audit_rows_are_held(self):
        a, s, b = fixtures()
        for row in a['repositories']:
            del row['repository_id']
            del row['source_sha']
        r = run(a, s, b)
        self.assertEqual(r['total_candidates'], 0)
        self.assertEqual(r['held_repository_count'], 2)

    def test_identity_or_head_mismatch_holds(self):
        for change in ({'repository_id': 102}, {'source_sha': 'c' * 40},
                       {'repository': 'example/recreated'}):
            with self.subTest(change=change):
                a, s, b = fixtures()
                a['repositories'][0].update(change)
                # A duplicate explicit ID is an invalid batch, not a name-based match.
                if change.get('repository_id') == 102:
                    with self.assertRaises(PlanError):
                        run(a, s, b)
                else:
                    self.assertEqual(run(a, s, b)['total_candidates'], 0)

    def test_missing_lineage_or_conflicting_visibility_holds(self):
        for change in ('upstream_id', 'visibility', 'source_sha'):
            with self.subTest(change=change):
                a, s, b = fixtures()
                record = b['records'][0]
                if change == 'upstream_id':
                    del record['observation'][change]
                elif change == 'visibility':
                    record['observation'][change] = 'public'
                else:
                    record[change] = 'c' * 40
                self.assertEqual(run(a, s, b)['total_candidates'], 0)

    def test_digest_mismatch_and_unbound_sidecar_reject_batch(self):
        for key in ('expected_snapshot_sha256', 'expected_audit_sha256', 'expected_bindings_sha256'):
            with self.subTest(key=key):
                with self.assertRaises(PlanError):
                    run(*fixtures(), **{key: '0' * 64})
        a, s, b = fixtures()
        b['audit_sha256'] = '0' * 64
        with self.assertRaises(PlanError):
            run(a, s, b, rebind=False)

    def test_partial_stale_and_duplicate_snapshot_reject_batch(self):
        for change in ('partial', 'stale', 'duplicate', 'duplicate_name'):
            with self.subTest(change=change):
                a, s, b = fixtures()
                if change == 'partial':
                    s['discovery']['complete'] = False
                elif change == 'stale':
                    s['expires_at'] = (NOW - timedelta(seconds=1)).isoformat()
                elif change == 'duplicate':
                    s['repositories'].append(deepcopy(s['repositories'][0]))
                else:
                    s['repositories'][1]['repository']['full_name'] = 'Example/ACTIVE'
                with self.assertRaises(PlanError):
                    run(a, s, b)

    def test_duplicate_or_missing_binding(self):
        a, s, b = fixtures()
        b['records'].append(deepcopy(b['records'][0]))
        with self.assertRaises(PlanError):
            run(a, s, b)
        a, s, b = fixtures()
        b['records'].pop(0)
        self.assertEqual(run(a, s, b)['total_candidates'], 0)

    def test_existing_planner_still_holds_inconsistent_control(self):
        a, s, b = fixtures()
        a['repositories'][0]['controls']['agents'] = True
        r = run(a, s, b)
        self.assertEqual(r['total_candidates'], 0)
        self.assertEqual(r['held_repository_count'], 2)

    def test_stale_or_future_lineage_is_held(self):
        for observed in (NOW - timedelta(hours=1), NOW + timedelta(seconds=1)):
            with self.subTest(observed=observed):
                a, s, b = fixtures()
                b['records'][0]['observation']['observed_at'] = observed.isoformat()
                self.assertEqual(run(a, s, b)['total_candidates'], 0)

    def test_nonobject_lifecycle_records_do_not_coerce(self):
        for key in ('observation', 'approved'):
            with self.subTest(key=key):
                a, s, b = fixtures()
                b['records'][0][key] = list(b['records'][0][key].items())
                self.assertEqual(run(a, s, b)['total_candidates'], 0)

    def test_boolean_snapshot_version_is_not_integer_schema_version(self):
        a, s, b = fixtures()
        s['schema_version'] = True
        with self.assertRaises(PlanError):
            run(a, s, b)

    def test_unstable_or_empty_snapshot_row_is_held(self):
        for key, value in (('head_stable', False), ('empty', True), ('empty', None)):
            with self.subTest(key=key, value=value):
                a, s, b = fixtures()
                s['repositories'][0][key] = value
                self.assertEqual(run(a, s, b)['total_candidates'], 0)
