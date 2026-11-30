import hashlib
import io
import json
import sqlite3
import unittest
import zipfile
from contextlib import closing

from inventory_snapshot_ledger import SnapshotError, inspect_snapshot, record_snapshot, snapshot_history


REV = 'a' * 40
REPO = 'example/project'


def archive(payload, *, filename='pr-integration-plan.json', extra=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as out:
        out.writestr(filename, json.dumps(payload) if not isinstance(payload, str) else payload)
        if extra:
            out.writestr('unexpected.txt', 'extra')
    return stream.getvalue()


def fixture():
    payload = {'schema_version': 1, 'mode': 'plan_only', 'write_authorized': False,
               'repository': REPO, 'scanner_revision': REV, 'observed_at': '2026-11-26T08:41:16+00:00',
               'pull_requests': [{'number': 1, 'base_sha': REV, 'head_sha': 'b' * 40, 'disposition': 'hold'},
                                 {'number': 2, 'base_sha': REV, 'head_sha': 'c' * 40, 'disposition': 'wait'}]}
    run = {'id': 11, 'run_attempt': 1, 'path': '.github/workflows/pr-integration-plan.yml',
           'event': 'schedule', 'head_branch': 'main', 'head_sha': REV, 'status': 'completed',
           'conclusion': 'success', 'repository': {'id': 7, 'full_name': REPO},
           'head_repository': {'id': 7}, 'run_started_at': '2026-11-26T08:40:00Z',
           'updated_at': '2026-11-26T08:42:00Z'}
    raw = archive(payload)
    artifact = {'id': 42, 'name': 'pr-integration-plan-11-1', 'expired': False,
                'size_in_bytes': len(raw), 'digest': 'sha256:' + hashlib.sha256(raw).hexdigest(),
                'created_at': '2026-11-26T08:41:20Z',
                'workflow_run': {'id': 11, 'repository_id': 7, 'head_repository_id': 7,
                                 'head_branch': 'main', 'head_sha': REV}}
    return payload, run, artifact, raw


def context(run, artifact):
    return {'run': run, 'artifact': artifact, 'repository': REPO, 'repository_id': 7}


def rebind(raw, artifact):
    return dict(artifact, size_in_bytes=len(raw), digest='sha256:' + hashlib.sha256(raw).hexdigest())


class InventorySnapshotTests(unittest.TestCase):
    def test_valid_receipt_retains_only_aggregate(self):
        _, run, artifact, raw = fixture()
        result = inspect_snapshot(raw, **context(run, artifact))
        self.assertEqual(result['pr_count'], 2)
        self.assertEqual(result['counts']['hold'], 1)
        self.assertEqual(result['counts']['wait'], 1)
        self.assertEqual(result['counts']['inspect_merge_candidate'], 0)
        self.assertNotIn('pull_requests', result)
        self.assertNotIn('head_sha', result)
        self.assertFalse(result['attestation_verified'])
        self.assertFalse(result['write_authorized'])

    def test_archive_digest_and_identity_must_match(self):
        _, run, artifact, raw = fixture()
        for changed in (dict(artifact, digest='sha256:' + '0' * 64),
                        dict(artifact, size_in_bytes=len(raw) + 1),
                        dict(artifact, name='pr-integration-plan-11-2'),
                        dict(artifact, expired=True),
                        dict(artifact, workflow_run=dict(artifact['workflow_run'], head_repository_id=99))):
            with self.subTest(changed=changed), self.assertRaises(SnapshotError):
                inspect_snapshot(raw, **context(run, changed))

    def test_wrong_run_branch_event_or_failure_cannot_be_ingested(self):
        _, run, artifact, raw = fixture()
        for changed in (dict(run, conclusion='failure'), dict(run, status='in_progress'),
                        dict(run, path='.github/workflows/other.yml'), dict(run, event='pull_request'),
                        dict(run, head_branch='feature'), dict(run, run_attempt=True),
                        dict(run, repository={'id': 7, 'full_name': 'example/other'})):
            with self.subTest(changed=changed), self.assertRaises(SnapshotError):
                inspect_snapshot(raw, **context(changed, artifact))

    def test_payload_not_allowed_to_claim_writes_or_different_revision(self):
        payload, run, artifact, _ = fixture()
        for changed in (dict(payload, write_authorized=True), dict(payload, scanner_revision='c' * 40),
                        dict(payload, repository='example/other'), dict(payload, schema_version=True),
                        dict(payload, observed_at='2026-11-26T08:43:00Z'),
                        dict(payload, observed_at='2026-11-26T08:41:21Z')):
            raw = archive(changed)
            with self.subTest(changed=changed), self.assertRaises(SnapshotError):
                inspect_snapshot(raw, **context(run, rebind(raw, artifact)))

    def test_reject_duplicates_unknown_dispositions_and_extra_fields(self):
        payload, run, artifact, _ = fixture()
        for prs in ([payload['pull_requests'][0]] * 2,
                    [dict(payload['pull_requests'][0], disposition='merged')],
                    [dict(payload['pull_requests'][0], number=True)],
                    [dict(payload['pull_requests'][0], title='private')],
                    [dict(payload['pull_requests'][0], number=i) for i in range(1, 102)]):
            raw = archive(dict(payload, pull_requests=prs))
            with self.subTest(size=len(prs)), self.assertRaises(SnapshotError):
                inspect_snapshot(raw, **context(run, rebind(raw, artifact)))

    def test_archive_is_single_bounded_json_not_extracted(self):
        payload, run, artifact, _ = fixture()
        for raw in (archive(payload, filename='../pr-integration-plan.json'),
                    archive(payload, extra=True), archive('x' * 200_000),
                    archive('{"schema_version": 1, "schema_version": 1}'), b'not a zip'):
            with self.subTest(size=len(raw)), self.assertRaises(SnapshotError):
                inspect_snapshot(raw, **context(run, rebind(raw, artifact)))

    def test_durable_idempotence_and_conflicting_replay(self):
        payload, run, artifact, raw = fixture()
        with closing(sqlite3.connect(':memory:')) as db, db:
            self.assertTrue(record_snapshot(db, raw, **context(run, artifact))['inserted'])
            self.assertFalse(record_snapshot(db, raw, **context(run, artifact))['inserted'])
            changed = archive(dict(payload, pull_requests=[]))
            with self.assertRaises(SnapshotError):
                record_snapshot(db, changed, **context(run, rebind(changed, artifact)))
            history = snapshot_history(db, repository_id=7)
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]['pr_count'], 2)
            self.assertNotIn('run_id', history[0])
            self.assertNotIn('archive_sha256', history[0])

    def test_distinct_snapshots_are_time_series_not_cumulative_pr_counts(self):
        payload, run, artifact, raw = fixture()
        with closing(sqlite3.connect(':memory:')) as db, db:
            record_snapshot(db, raw, **context(run, artifact))
            changed = archive(dict(payload, observed_at='2026-11-26T08:41:17Z', pull_requests=[]))
            later_run = dict(run, id=12)
            later_artifact = dict(rebind(changed, artifact), id=43, name='pr-integration-plan-12-1',
                                  workflow_run=dict(artifact['workflow_run'], id=12))
            record_snapshot(db, changed, **context(later_run, later_artifact))
            self.assertEqual([s['pr_count'] for s in snapshot_history(db, repository_id=7)], [2, 0])
            self.assertEqual(snapshot_history(db, repository_id=8), [])

    def test_same_archive_relabelled_as_another_run_is_refused(self):
        _, run, artifact, raw = fixture()
        with closing(sqlite3.connect(':memory:')) as db, db:
            record_snapshot(db, raw, **context(run, artifact))
            changed = dict(artifact, id=43, name='pr-integration-plan-12-1',
                           workflow_run=dict(artifact['workflow_run'], id=12))
            with self.assertRaises(SnapshotError):
                record_snapshot(db, raw, **context(dict(run, id=12), changed))
            self.assertEqual(len(snapshot_history(db, repository_id=7)), 1)

    def test_same_observation_recompressed_and_relabelled_is_refused(self):
        payload, run, artifact, raw = fixture()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_STORED) as out:
            out.writestr('pr-integration-plan.json', json.dumps(payload))
        changed = stream.getvalue()
        with closing(sqlite3.connect(':memory:')) as db, db:
            record_snapshot(db, raw, **context(run, artifact))
            new_artifact = dict(rebind(changed, artifact), id=43, name='pr-integration-plan-12-1',
                                workflow_run=dict(artifact['workflow_run'], id=12))
            with self.assertRaises(SnapshotError):
                record_snapshot(db, changed, **context(dict(run, id=12), new_artifact))
            self.assertEqual(len(snapshot_history(db, repository_id=7)), 1)

    def test_commit_is_durable_with_explicit_sqlite_autocommit(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        _, run, artifact, raw = fixture()
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'private.sqlite'
            db = sqlite3.connect(path, autocommit=True)
            try:
                record_snapshot(db, raw, **context(run, artifact))
                self.assertFalse(db.in_transaction)
            finally:
                db.close()
            with closing(sqlite3.connect(path)) as reader, reader:
                self.assertEqual(snapshot_history(reader, repository_id=7)[0]['pr_count'], 2)
