"""Keep fixture resource lifetimes independent of cyclic garbage collection."""

import sqlite3
import unittest
import urllib.error
from unittest.mock import patch


class FixtureResourceOwnershipTests(unittest.TestCase):
    def test_connections_close_before_scenario_returns(self):
        scenarios = (
            'test_inventory_snapshot_ledger.InventorySnapshotTests.test_durable_idempotence_and_conflicting_replay',
            'test_inventory_snapshot_ledger.InventorySnapshotTests.test_distinct_snapshots_are_time_series_not_cumulative_pr_counts',
            'test_inventory_snapshot_ledger.InventorySnapshotTests.test_same_archive_relabelled_as_another_run_is_refused',
            'test_inventory_snapshot_ledger.InventorySnapshotTests.test_same_observation_recompressed_and_relabelled_is_refused',
            'test_inventory_snapshot_ledger.InventorySnapshotTests.test_commit_is_durable_with_explicit_sqlite_autocommit',
            'test_inventory_private_store.InventoryPrivateStoreTests.test_unknown_schema_and_version_are_refused_without_migration',
            'test_inventory_private_store.InventoryPrivateStoreTests.test_unknown_backup_even_with_matching_hash_is_refused',
            'test_remediation_ledger.LedgerTests.test_locked_ledger_fails_closed',
        )
        connect = sqlite3.connect
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                connections = []

                def retain_connection(*args, **kwargs):
                    connection = connect(*args, **kwargs)
                    connections.append(connection)
                    return connection

                try:
                    # Holding references makes this check deterministic: a fixture
                    # must close its connections before cyclic GC can do so.
                    suite = unittest.defaultTestLoader.loadTestsFromName(scenario)
                    result = unittest.TestResult()
                    with patch.object(sqlite3, 'connect', side_effect=retain_connection):
                        suite.run(result)
                    self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
                    if result.skipped:
                        continue
                    self.assertTrue(connections)
                    for connection in connections:
                        with self.assertRaises(sqlite3.ProgrammingError):
                            _ = connection.in_transaction
                finally:
                    for connection in connections:
                        connection.close()

    def test_expected_http_error_response_is_closed_by_fixture(self):
        errors = []
        initialize = urllib.error.HTTPError.__init__

        def retain_error(error, *args, **kwargs):
            initialize(error, *args, **kwargs)
            errors.append(error)

        try:
            suite = unittest.defaultTestLoader.loadTestsFromName(
                'test_policy_control_plane.PolicyTests.test_protection_permission_denial_does_not_retry_or_sleep')
            result = unittest.TestResult()
            with patch.object(urllib.error.HTTPError, '__init__', retain_error):
                suite.run(result)
            self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
            self.assertTrue(errors)
            self.assertTrue(all(error.closed for error in errors))
        finally:
            for error in errors:
                error.close()
