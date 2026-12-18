import hashlib
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

from inventory_private_store import (
    APPLICATION_ID, BACKUP_NAME, DATABASE_NAME, MAX_BYTES, SCHEMA_VERSION,
    StoreError, backup_store, open_store, restore_store, supported,
)
from inventory_snapshot_ledger import MAX_HISTORY, record_snapshot, snapshot_history
from test_inventory_snapshot_ledger import context, fixture


@unittest.skipUnless(supported(), 'Descriptor-backed private storage required')
class InventoryPrivateStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve(strict=True)
        # Exact replay must reuse bytes: ZIP's default timestamp changes when
        # the fsynced capacity fixture spans a wall-clock timestamp boundary.
        self.snapshot_fixture = fixture()

    def directory(self, name):
        directory = self.root / name
        directory.mkdir(mode=0o700)
        return directory

    def populate(self, db):
        _, run, artifact, raw = self.snapshot_fixture
        return record_snapshot(db, raw, **context(run, artifact))

    def test_file_backed_reopen_idempotence_and_private_modes(self):
        directory = self.directory('store')
        with open_store(directory) as db:
            self.assertTrue(self.populate(db)['inserted'])
            self.assertEqual(db.execute('PRAGMA application_id').fetchone()[0], APPLICATION_ID)
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(db.execute('PRAGMA synchronous').fetchone()[0], 2)
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone()[0], 'delete')
            self.assertEqual(db.execute('PRAGMA trusted_schema').fetchone()[0], 0)
        self.assertEqual((directory / DATABASE_NAME).stat().st_mode & 0o777, 0o600)
        with open_store(directory) as db:
            self.assertFalse(self.populate(db)['inserted'])
            self.assertEqual(snapshot_history(db, repository_id=7)[0]['pr_count'], 2)

    def test_private_directory_uri_characters_are_literal(self):
        directory = self.directory('private #data ?mode=ro %20')
        with open_store(directory) as db:
            self.assertTrue(self.populate(db)['inserted'])
        with open_store(directory) as db:
            self.assertFalse(self.populate(db)['inserted'])

    @unittest.skipUnless(sys.platform == 'darwin', 'F_GETPATH is macOS-specific')
    def test_descriptor_identity_mismatch_precedes_sqlite_open(self):
        directory = self.directory('live')
        other = self.directory('other')
        with patch('fcntl.fcntl', return_value=os.fsencode(other)), \
                patch('sqlite3.connect') as connect, self.assertRaisesRegex(StoreError, 'identity_changed'):
            with open_store(directory):
                self.fail('unexpected store access')
        connect.assert_not_called()
        self.assertFalse((directory / DATABASE_NAME).exists())
        self.assertEqual(list(other.iterdir()), [])

    def test_requires_existing_absolute_private_directory(self):
        missing = self.root / 'absent'
        for directory in (missing, Path('relative')):
            with self.subTest(directory=directory), self.assertRaises(StoreError):
                with open_store(directory):
                    self.fail('unsafe directory accepted')
        self.assertFalse(missing.exists())
        public = self.directory('public')
        public.chmod(0o755)
        with self.assertRaises(StoreError):
            with open_store(public):
                self.fail('public directory accepted')
        self.assertFalse((public / DATABASE_NAME).exists())

    def test_directory_symlinks_including_ancestors_are_rejected(self):
        actual = self.directory('actual')
        link = self.root / 'link'
        link.symlink_to(actual, target_is_directory=True)
        nested = actual / 'nested'
        nested.mkdir(mode=0o700)
        for directory in (link, link / 'nested'):
            with self.subTest(directory=directory), self.assertRaises(StoreError):
                with open_store(directory):
                    self.fail('symlink directory accepted')

    def test_db_symlinks_hardlinks_and_public_files_are_rejected(self):
        outside = self.root / 'outside'
        outside.write_bytes(b'unchanged')
        outside.chmod(0o600)
        for kind in ('symlink', 'hardlink', 'public'):
            directory = self.directory(kind)
            target = directory / DATABASE_NAME
            if kind == 'symlink':
                target.symlink_to(outside)
            elif kind == 'hardlink':
                os.link(outside, target)
            else:
                target.write_bytes(b'unknown')
                target.chmod(0o644)
            with self.subTest(kind=kind), self.assertRaises(StoreError):
                with open_store(directory):
                    self.fail('unsafe database accepted')
        self.assertEqual(outside.read_bytes(), b'unchanged')

    def test_unsafe_sidecar_is_rejected_without_following_it(self):
        directory = self.directory('store')
        outside = self.root / 'outside'
        outside.write_bytes(b'unchanged')
        (directory / (DATABASE_NAME + '-journal')).symlink_to(outside)
        with self.assertRaises(StoreError):
            with open_store(directory):
                self.fail('unsafe journal accepted')
        self.assertEqual(outside.read_bytes(), b'unchanged')

    def test_overlapping_connections_fail_without_losing_committed_rows(self):
        directory = self.directory('store')
        with open_store(directory) as db:
            self.populate(db)
            with self.assertRaises(StoreError):
                with open_store(directory):
                    self.fail('overlapping managed connection accepted')
        with open_store(directory) as db:
            self.assertEqual(len(snapshot_history(db, repository_id=7)), 1)

    def test_backup_restore_roundtrip_is_private_and_independently_hashed(self):
        directory = self.directory('store')
        backups = self.directory('backups')
        restored = self.directory('restored')
        with open_store(directory) as db:
            self.populate(db)
            receipt = backup_store(db, backups)
        backup = backups / BACKUP_NAME
        self.assertEqual(receipt['sha256'], hashlib.sha256(backup.read_bytes()).hexdigest())
        self.assertEqual(receipt['size_in_bytes'], backup.stat().st_size)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        restored_receipt = restore_store(backup, restored, receipt['sha256'])
        self.assertEqual(restored_receipt, receipt)
        with open_store(restored) as db:
            self.assertFalse(self.populate(db)['inserted'])
            self.assertEqual(snapshot_history(db, repository_id=7)[0]['pr_count'], 2)

    def test_tampered_backup_does_not_create_destination(self):
        directory = self.directory('store')
        backups = self.directory('backups')
        restored = self.directory('restored')
        with open_store(directory) as db:
            receipt = backup_store(db, backups)
        backup = backups / BACKUP_NAME
        with backup.open('r+b') as stream:
            stream.seek(128)
            stream.write(b'TAMPER')
        with self.assertRaises(StoreError):
            restore_store(backup, restored, receipt['sha256'])
        self.assertFalse((restored / DATABASE_NAME).exists())
        self.assertEqual(list(restored.glob('.inventory-*.sqlite')), [])

    def test_backup_and_restore_never_replace_existing_destination(self):
        directory = self.directory('store')
        backups = self.directory('backups')
        with open_store(directory) as db:
            self.populate(db)
            receipt = backup_store(db, backups)
            original = (backups / BACKUP_NAME).read_bytes()
            with self.assertRaises(StoreError):
                backup_store(db, backups)
            self.assertEqual((backups / BACKUP_NAME).read_bytes(), original)
        original = (directory / DATABASE_NAME).read_bytes()
        with self.assertRaises(StoreError):
            restore_store(backups / BACKUP_NAME, directory, receipt['sha256'])
        self.assertEqual((directory / DATABASE_NAME).read_bytes(), original)

    def test_unknown_schema_and_version_are_refused_without_migration(self):
        for change in ('CREATE TABLE unexpected (private TEXT)', 'PRAGMA user_version=99'):
            directory = self.directory('schema' if change.startswith('CREATE') else 'version')
            with open_store(directory):
                pass
            target = directory / DATABASE_NAME
            with closing(sqlite3.connect(target)) as db, db:
                db.execute(change)
            original = target.read_bytes()
            with self.subTest(change=change), self.assertRaises(StoreError):
                with open_store(directory):
                    self.fail('unknown database accepted')
            self.assertEqual(target.read_bytes(), original)

    def test_unknown_backup_even_with_matching_hash_is_refused(self):
        backups = self.directory('backups')
        backup = backups / BACKUP_NAME
        with closing(sqlite3.connect(backup)) as db, db:
            db.execute('CREATE TABLE unexpected (value TEXT)')
        backup.chmod(0o600)
        restored = self.directory('restored')
        digest = hashlib.sha256(backup.read_bytes()).hexdigest()
        with self.assertRaises(StoreError):
            restore_store(backup, restored, digest)
        self.assertFalse((restored / DATABASE_NAME).exists())

    def test_backup_symlink_and_hardlink_inputs_are_refused(self):
        directory = self.directory('store')
        backups = self.directory('backups')
        with open_store(directory) as db:
            receipt = backup_store(db, backups)
        backup = backups / BACKUP_NAME
        for kind in ('symlink', 'hardlink'):
            link = backups / kind
            if kind == 'symlink':
                link.symlink_to(backup)
            else:
                os.link(backup, link)
            restored = self.directory('restored-' + kind)
            with self.subTest(kind=kind), self.assertRaises(StoreError):
                restore_store(link, restored, receipt['sha256'])
            self.assertFalse((restored / DATABASE_NAME).exists())

    def test_history_capacity_refuses_growth_but_allows_duplicate(self):
        directory = self.directory('store')
        with open_store(directory) as db:
            self.populate(db)
            rows = [(7, 100 + n, 1, 100 + n, f'{n:064x}', f'{n:040x}',
                     f'2026-01-01T00:00:{n:06d}+00:00', 0, '{}')
                    for n in range(MAX_HISTORY - 1)]
            db.executemany('INSERT INTO inventory_snapshots VALUES (?,?,?,?,?,?,?,?,?)', rows)
            self.assertFalse(self.populate(db)['inserted'])
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute('INSERT INTO inventory_snapshots VALUES (?,?,?,?,?,?,?,?,?)',
                           (7, 99999, 1, 99999, 'f' * 64, 'f' * 40, 'later', 0, '{}'))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM inventory_snapshots').fetchone()[0], MAX_HISTORY)

    def test_size_budget_and_uncommitted_backup_are_refused(self):
        directory = self.directory('oversized')
        target = directory / DATABASE_NAME
        with target.open('wb') as stream:
            stream.truncate(MAX_BYTES + 1)
        target.chmod(0o600)
        with self.assertRaises(StoreError):
            with open_store(directory):
                self.fail('oversize database accepted')
        active = self.directory('active')
        backups = self.directory('backups')
        with open_store(active) as db:
            db.execute('BEGIN IMMEDIATE')
            with self.assertRaises(StoreError):
                backup_store(db, backups)
            db.execute('ROLLBACK')
        self.assertFalse((backups / BACKUP_NAME).exists())
