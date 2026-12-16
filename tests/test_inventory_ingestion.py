import json
from pathlib import Path
import tempfile
import sqlite3
import unittest
from unittest.mock import patch

from inventory_coverage import CoverageError
from inventory_ingestion import canary, ingest
from inventory_private_store import StoreError
from inventory_snapshot_ledger import snapshot_history
from test_inventory_snapshot_ledger import archive, fixture, rebind


REPO = 'example/project'
START = '2026-11-26T00:00:00Z'
END = '2026-11-28T00:00:00Z'
PINS = {'.github/workflows/pr-integration-plan.yml': 'd' * 40,
        'scripts/pr_integration_plan.py': 'e' * 40,
        'tests/test_pr_integration_plan.py': 'f' * 40}


def sample(identifier=11):
    payload, row, artifact, _ = fixture()
    payload['observed_at'] = f'2026-11-26T08:41:{identifier:02d}Z'
    raw = archive(payload)
    row.update(id=identifier, workflow_id=22, created_at='2026-11-26T08:40:00Z')
    artifact.update(id=100 + identifier, name=f'pr-integration-plan-{identifier}-1')
    artifact['workflow_run']['id'] = identifier
    return row, rebind(raw, artifact), raw


class Provider:
    def __init__(self, *samples):
        self.samples = samples
        self.calls = []
        self.downloads = []
        self.run_total = len(samples)
        self.download_error = set()
        self.bad_bytes = set()
        self.rerun = set()
        self.pin_drift = False
        self.artifact_drift = set()

    def get(self, path, query):
        self.calls.append((path, query))
        prefix = f'repos/{REPO}/actions'
        if path == prefix + '/runs':
            return {'total_count': self.run_total, 'workflow_runs': [x[0] for x in self.samples]}
        if '/contents/' in path:
            source_path = path.split('/contents/')[1]
            return {'type': 'file', 'path': source_path,
                    'sha': '0' * 40 if self.pin_drift else PINS[source_path]}
        for row, artifact, _ in self.samples:
            if path == f"{prefix}/runs/{row['id']}/artifacts":
                return {'total_count': 1, 'artifacts': [artifact]}
            if path == f"{prefix}/runs/{row['id']}":
                return dict(row, run_attempt=2) if row['id'] in self.rerun else row
            if path == f"{prefix}/artifacts/{artifact['id']}":
                return dict(artifact, expired=True) if row['id'] in self.artifact_drift else artifact
        raise AssertionError(path)

    def download(self, path, limit):
        self.downloads.append(path)
        self.assert_fixed_path(path)
        for row, artifact, raw in self.samples:
            if path.endswith(f"/{artifact['id']}/zip"):
                if row['id'] in self.download_error:
                    raise CoverageError('private-provider-error-marker')
                return b'x' * len(raw) if row['id'] in self.bad_bytes else raw
        raise AssertionError(path)

    @staticmethod
    def assert_fixed_path(path):
        if not path.startswith(f'repos/{REPO}/actions/artifacts/'):
            raise AssertionError(path)


class InventoryIngestionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)

    def ingest(self, provider, **context):
        return ingest(provider.get, provider.download, self.db, repository=REPO,
                      repository_id=7, workflow_id=22, start=START, end=END,
                      producer_pins=PINS, **context)

    def test_verified_snapshot_is_committed_and_repeat_is_unchanged(self):
        provider = Provider(sample())
        first = self.ingest(provider)
        self.assertEqual(first['ingestion']['inserted'], 1)
        self.assertTrue(first['all_target_snapshots_recorded'])
        second = self.ingest(provider)
        self.assertEqual(second['ingestion']['unchanged'], 1)
        self.assertEqual(second['ingestion']['inserted'], 0)
        self.assertEqual(len(snapshot_history(self.db, repository_id=7)), 1)
        self.assertFalse(first['attestation_verified'])
        self.assertFalse(first['production_persistence_verified'])
        self.assertFalse(first['write_authorized'])
        for private in ('run_id', 'archive_sha256', 'pull_requests', 'private-provider-error-marker'):
            self.assertNotIn(private, json.dumps(first))

    def test_incomplete_listing_does_not_download_or_insert(self):
        provider = Provider(sample())
        provider.run_total = 2
        with self.assertRaises(CoverageError):
            self.ingest(provider)
        self.assertEqual(provider.downloads, [])
        self.assertEqual(self.db.execute('SELECT name FROM sqlite_master').fetchall(), [])

    def test_partial_failure_keeps_neighboring_commits_and_counts(self):
        provider = Provider(sample(11), sample(12), sample(13))
        provider.download_error.add(12)
        result = self.ingest(provider)
        self.assertEqual(result['ingestion']['inserted'], 2)
        self.assertEqual(result['ingestion']['download_unavailable'], 1)
        self.assertEqual(result['ingestion']['eligible'], 3)
        self.assertFalse(result['all_target_snapshots_recorded'])
        self.assertEqual(len(snapshot_history(self.db, repository_id=7)), 2)
        self.assertNotIn('private-provider-error-marker', json.dumps(result))

    def test_substituted_bytes_fail_without_insertion(self):
        provider = Provider(sample())
        provider.bad_bytes.add(11)
        result = self.ingest(provider)
        self.assertEqual(result['ingestion']['archive_rejected'], 1)
        self.assertEqual(result['ingestion']['verified'], 0)
        self.assertEqual(result['ingestion']['inserted'], 0)

    def test_changed_producer_pin_prevents_download(self):
        provider = Provider(sample())
        provider.pin_drift = True
        result = self.ingest(provider)
        self.assertEqual(result['ingestion']['producer_unverified'], 1)
        self.assertEqual(provider.downloads, [])
        self.assertFalse(result['all_target_snapshots_recorded'])

    def test_metadata_only_ingestion_accepts_two_reviewed_generations_without_promoting_trust(self):
        pins = dict(PINS)
        path = '.github/workflows/pr-integration-plan.yml'
        pins[path] = ('a' * 40, PINS[path])
        provider = Provider(sample())
        result = ingest(provider.get, provider.download, self.db, repository=REPO,
                        repository_id=7, workflow_id=22, start=START, end=END, producer_pins=pins)
        self.assertTrue(result['all_target_snapshots_recorded'])
        self.assertFalse(result['attestation_verified'])
        for value in ((), tuple('a' * 40 for _ in range(3)), ['a' * 40], ('bad',)):
            with self.subTest(value=value):
                pins[path] = value
                with self.assertRaises(CoverageError):
                    ingest(provider.get, provider.download, self.db, repository=REPO,
                           repository_id=7, workflow_id=22, start=START, end=END, producer_pins=pins)

    def test_rerun_or_artifact_expiry_during_download_cannot_commit(self):
        for attribute in ('rerun', 'artifact_drift'):
            with self.subTest(attribute=attribute):
                provider = Provider(sample())
                getattr(provider, attribute).add(11)
                result = self.ingest(provider)
                self.assertEqual(result['ingestion']['metadata_changed'], 1)
                self.assertEqual(result['ingestion']['inserted'], 0)

    def test_provider_download_url_is_ignored(self):
        row, artifact, raw = sample()
        artifact['archive_download_url'] = 'https://untrusted.example/credential-sink'
        provider = Provider((row, artifact, raw))
        self.assertTrue(self.ingest(provider)['all_target_snapshots_recorded'])
        self.assertEqual(provider.downloads, [f'repos/{REPO}/actions/artifacts/111/zip'])

    def test_storage_failure_is_distinct_from_invalid_archive(self):
        provider = Provider(sample())
        self.db.execute('PRAGMA query_only=ON')
        result = self.ingest(provider)
        self.assertEqual(result['ingestion']['storage_failed'], 1)
        self.assertEqual(result['ingestion']['archive_rejected'], 0)
        self.assertEqual(result['ingestion']['verified'], 1)
        self.assertFalse(result['all_target_snapshots_recorded'])

    def test_empty_and_failed_producer_windows_never_claim_complete_ingestion(self):
        for samples in ((), ((dict(sample()[0], conclusion='failure'), sample()[1], sample()[2]),)):
            with self.subTest(samples=len(samples)):
                provider = Provider(*samples)
                result = self.ingest(provider)
                self.assertFalse(result['all_target_snapshots_recorded'])
                self.assertFalse(result['all_eligible_archives_verified'])
                self.assertEqual(provider.downloads, [])

    def test_conflicting_same_run_does_not_replace_previous_snapshot(self):
        self.ingest(Provider(sample()))
        row, artifact, _ = sample()
        payload = fixture()[0]
        payload['observed_at'] = '2026-11-26T08:41:12Z'
        payload['pull_requests'] = []
        raw = archive(payload)
        provider = Provider((row, rebind(raw, artifact), raw))
        result = self.ingest(provider)
        self.assertEqual(result['ingestion']['snapshot_conflict'], 1)
        self.assertEqual(snapshot_history(self.db, repository_id=7)[0]['pr_count'], 2)

    def test_file_canary_checks_recovery_without_claiming_production_persistence(self):
        provider = Provider(sample())
        result = canary(provider.get, provider.download, repository=REPO, repository_id=7,
                        workflow_id=22, start=START, end=END, producer_pins=PINS)
        self.assertTrue(result['all_target_snapshots_recorded'])
        self.assertEqual(result['local_recovery'], {'reopen_verified': True,
                         'backup_restore_verified': True, 'snapshots': 1, 'scope': 'ephemeral_runner'})
        self.assertFalse(result['production_persistence_verified'])

    def test_canary_handles_aliased_system_temp_root(self):
        provider = Provider(sample())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / 'private'
            target.mkdir(mode=0o700)
            alias = root / 'alias'
            alias.symlink_to(target, target_is_directory=True)
            with patch.object(tempfile, 'tempdir', str(alias)):
                result = canary(provider.get, provider.download, repository=REPO, repository_id=7,
                                workflow_id=22, start=START, end=END, producer_pins=PINS)
            self.assertTrue(result['local_recovery']['backup_restore_verified'])
            self.assertEqual(list(target.iterdir()), [])

    def test_recovery_failure_keeps_committed_ingestion_accounting(self):
        provider = Provider(sample())
        with patch('inventory_private_store.backup_store', side_effect=StoreError('private-path-marker')):
            result = canary(provider.get, provider.download, repository=REPO, repository_id=7,
                            workflow_id=22, start=START, end=END, producer_pins=PINS)
        self.assertEqual(result['ingestion']['inserted'], 1)
        self.assertFalse(result['local_recovery']['backup_restore_verified'])
        self.assertEqual(result['local_recovery']['reason'], 'local_recovery_failed')
        self.assertNotIn('private-path-marker', json.dumps(result))


if __name__ == '__main__':
    unittest.main()
