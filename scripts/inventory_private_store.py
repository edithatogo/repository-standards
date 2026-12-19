"""Bounded private lifecycle for the aggregate inventory ledger on Linux and macOS.

Callers provision absolute, existing, owner-only directories. This module never
changes existing permissions, prunes rows, migrates unknown schemas or replaces
an existing database/backup. One managed connection holds an exclusive file lock.
Existing SQLite sidecars fail closed; recovery uses a verified backup in a fresh
directory. Ancestor namespaces must be trusted: SQLite canonicalizes descriptor
paths, so concurrent ancestor renames are not covered. Processes with the same
UID and unmanaged SQLite writers are also outside this boundary. Private storage
infrastructure and scheduled operation are not established by this component.
"""

from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import sys
import time

from inventory_snapshot_ledger import CREATE, MAX_HISTORY


DATABASE_NAME = 'inventory.sqlite'
BACKUP_NAME = 'inventory-backup.sqlite'
APPLICATION_ID = 0x494E5631
SCHEMA_VERSION = 1
COVERAGE_SCHEMA_VERSION = 2
MAX_COVERAGE_ROWS = 1000
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 10000
PAGE_SIZE = 4096
BUSY_TIMEOUT_MS = 1000
CAPACITY = f'''CREATE TRIGGER inventory_capacity BEFORE INSERT ON inventory_snapshots
BEGIN
    SELECT CASE WHEN (SELECT COUNT(*) FROM inventory_snapshots) >= {MAX_ROWS}
        THEN RAISE(ABORT, 'inventory_capacity') END;
    SELECT CASE WHEN (SELECT COUNT(*) FROM inventory_snapshots
        WHERE repository_id=NEW.repository_id) >= {MAX_HISTORY}
        THEN RAISE(ABORT, 'inventory_history_capacity') END;
END'''


# The existing v1 inventory snapshot table is unchanged. Explicit v2
# activation adds one bounded, private, exact-archive evidence table.
COVERAGE_CREATE = '''CREATE TABLE coverage_receipts (
    repository_id INTEGER NOT NULL CHECK(repository_id > 0),
    workflow_id INTEGER NOT NULL CHECK(workflow_id > 0),
    run_id INTEGER NOT NULL CHECK(run_id > 0),
    attempt INTEGER NOT NULL CHECK(attempt > 0),
    repository TEXT NOT NULL,
    artifact_id INTEGER NOT NULL UNIQUE CHECK(artifact_id > 0),
    producer_revision TEXT NOT NULL CHECK(length(producer_revision)=40),
    archive_sha256 TEXT NOT NULL CHECK(length(archive_sha256)=64),
    member_sha256 TEXT NOT NULL CHECK(length(member_sha256)=64),
    window_start TEXT NOT NULL CHECK(length(window_start)=20),
    window_end TEXT NOT NULL CHECK(length(window_end)=20),
    interval_status TEXT NOT NULL CHECK(interval_status IN
        ('observed','artifact_hold','incomplete','empty')),
    archive BLOB NOT NULL CHECK(typeof(archive)='blob' AND length(archive)
        BETWEEN 1 AND 262144),
    PRIMARY KEY (repository_id, workflow_id, run_id, attempt))'''
COVERAGE_CAPACITY = f'''CREATE TRIGGER coverage_capacity BEFORE INSERT ON coverage_receipts
BEGIN
    SELECT CASE WHEN (SELECT COUNT(*) FROM coverage_receipts) >= {MAX_COVERAGE_ROWS}
        THEN RAISE(ABORT, 'coverage_capacity') END;
END'''


class StoreError(ValueError):
    """Sanitized lifecycle rejection, without private paths or database contents."""


class _StoreConnection(sqlite3.Connection):
    managed = False


def supported():
    if sys.platform == 'darwin':
        return hasattr(fcntl, 'F_GETPATH')
    return os.name == 'posix' and Path('/proc/self/fd').is_dir()


@contextmanager
def _directory(directory):
    path = Path(directory)
    if not supported() or not path.is_absolute() or '..' in path.parts:
        raise StoreError('invalid_private_directory')
    fd = None
    try:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        fd = os.open('/', flags)
        for component in path.parts[1:]:
            child = os.open(component, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise StoreError('invalid_private_directory')
        yield fd
    except OSError:
        raise StoreError('private_directory_unavailable') from None
    finally:
        if fd is not None:
            os.close(fd)


def _check_file(fd, *, bounded=True):
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
            or (bounded and info.st_size > MAX_BYTES)):
        raise StoreError('unsafe_private_file')
    return info


def _file(directory_fd, name, *, create=False, writable=False):
    flags = (os.O_RDWR if writable else os.O_RDONLY) | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    if create:
        flags |= os.O_CREAT | os.O_EXCL
    fd = os.open(name, flags, 0o600, dir_fd=directory_fd)
    try:
        if create:
            os.fchmod(fd, 0o600)
        _check_file(fd)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _absent(directory_fd, name):
    try:
        os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise StoreError('destination_exists')


def _no_sidecars(directory_fd, name):
    for suffix in ('-journal', '-wal', '-shm'):
        try:
            _absent(directory_fd, name + suffix)
        except StoreError:
            raise StoreError('unexpected_sqlite_sidecar') from None


@contextmanager
def _locked(directory_fd):
    try:
        fd = _file(directory_fd, '.inventory.lock', create=True, writable=True)
    except FileExistsError:
        fd = _file(directory_fd, '.inventory.lock', writable=True)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StoreError('store_busy') from None
        yield
    finally:
        os.close(fd)


def _connect(directory_fd, name, *, readonly=False):
    mode = 'ro&immutable=1' if readonly else 'rw'
    # Validate via held descriptors without following input symlinks. SQLite
    # canonicalizes this URI, so the caller must trust the ancestor namespace.
    if sys.platform == 'darwin':
        # F_GETPATH returns the kernel path of the held descriptor. Verify the
        # directory identity before giving SQLite an escaped file URI.
        raw = fcntl.fcntl(directory_fd, fcntl.F_GETPATH, bytes(1024))
        directory = Path(os.fsdecode(raw.partition(b'\0')[0]))
        if (not directory.is_absolute() or directory.resolve(strict=True) != directory
                or not os.path.samestat(os.fstat(directory_fd), directory.lstat())):
            raise StoreError('store_identity_changed')
    else:
        directory = Path('/proc/self/fd') / str(directory_fd)
    uri = f'{(directory / name).as_uri()}?mode={mode}'
    db = sqlite3.connect(uri, uri=True, autocommit=True, timeout=BUSY_TIMEOUT_MS / 1000,
                         factory=_StoreConnection)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute(f'PRAGMA busy_timeout={BUSY_TIMEOUT_MS}')
        db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 64 * 1024)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES)
        if readonly:
            db.execute('PRAGMA query_only=ON')
        return db
    except BaseException:
        db.close()
        raise


def _schema(db):
    return db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name').fetchall()


def _expected_schema(version=SCHEMA_VERSION):
    reference = sqlite3.connect(':memory:')
    try:
        reference.execute(CREATE)
        reference.execute(CAPACITY)
        if version == COVERAGE_SCHEMA_VERSION:
            reference.execute(COVERAGE_CREATE)
            reference.execute(COVERAGE_CAPACITY)
        return _schema(reference)
    finally:
        reference.close()


def _validate(db):
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if (db.execute('PRAGMA application_id').fetchone()[0] != APPLICATION_ID
            or version not in (SCHEMA_VERSION, COVERAGE_SCHEMA_VERSION)
            or db.execute('PRAGMA page_size').fetchone()[0] != PAGE_SIZE
            or db.execute('PRAGMA page_count').fetchone()[0] > MAX_BYTES // PAGE_SIZE
            or _schema(db) != _expected_schema(version)):
        raise StoreError('unknown_store_schema')
    if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
        raise StoreError('store_integrity_failure')
    if (db.execute('SELECT COUNT(*) FROM inventory_snapshots').fetchone()[0] > MAX_ROWS
            or db.execute('SELECT 1 FROM inventory_snapshots GROUP BY repository_id '
                          'HAVING COUNT(*) > ? LIMIT 1', (MAX_HISTORY,)).fetchone() is not None):
        raise StoreError('store_capacity_exceeded')
    if (version == COVERAGE_SCHEMA_VERSION and
            db.execute('SELECT COUNT(*) FROM coverage_receipts').fetchone()[0] > MAX_COVERAGE_ROWS):
        raise StoreError('store_capacity_exceeded')
    return version


def _configure_writer(db):
    if db.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
        raise StoreError('unsupported_journal_mode')
    db.execute('PRAGMA synchronous=FULL')
    db.execute(f'PRAGMA max_page_count={MAX_BYTES // PAGE_SIZE}')


def _same_file(directory_fd, name, fd):
    current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
    opened = os.fstat(fd)
    return (current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino)


def _remove_created(directory_fd, name, fd):
    try:
        if _same_file(directory_fd, name, fd):
            os.unlink(name, dir_fd=directory_fd)
            os.fsync(directory_fd)
    except FileNotFoundError:
        pass


@contextmanager
def open_store(directory):
    """Open/create inventory.sqlite in an existing private directory, exclusively.

    The returned autocommit connection supports record_snapshot's explicit
    transactions. Capacity exhaustion rejects new rows; backups do not prune.
    Unknown or unversioned databases require a separately reviewed migration.
    """
    try:
        with _directory(directory) as directory_fd, _locked(directory_fd):
            _no_sidecars(directory_fd, DATABASE_NAME)
            created = False
            try:
                fd = _file(directory_fd, DATABASE_NAME, create=True, writable=True)
                created = True
            except FileExistsError:
                fd = _file(directory_fd, DATABASE_NAME, writable=True)
            db = None
            ready = False
            try:
                db = _connect(directory_fd, DATABASE_NAME)
                if created:
                    db.execute(f'PRAGMA page_size={PAGE_SIZE}')
                    _configure_writer(db)
                    db.execute('BEGIN IMMEDIATE')
                    db.execute(CREATE)
                    db.execute(CAPACITY)
                    db.execute(f'PRAGMA application_id={APPLICATION_ID}')
                    db.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
                    db.execute('COMMIT')
                _validate(db)
                _configure_writer(db)
                if not _same_file(directory_fd, DATABASE_NAME, fd):
                    raise StoreError('store_identity_changed')
                _check_file(fd)
                os.fsync(fd)
                os.fsync(directory_fd)
                ready = True
                db.managed = True
                yield db
            finally:
                if db is not None:
                    db.managed = False
                    db.close()
                if created and not ready:
                    _remove_created(directory_fd, DATABASE_NAME, fd)
                os.close(fd)
    except (OSError, sqlite3.Error):
        raise StoreError('private_store_failure') from None


def _receipt(fd):
    info = _check_file(fd)
    os.lseek(fd, 0, os.SEEK_SET)
    digest = hashlib.sha256()
    size = 0
    while chunk := os.read(fd, 64 * 1024):
        size += len(chunk)
        if size > MAX_BYTES:
            raise StoreError('store_capacity_exceeded')
        digest.update(chunk)
    if size != info.st_size or os.fstat(fd).st_mtime_ns != info.st_mtime_ns:
        raise StoreError('store_changed_during_read')
    return {'sha256': digest.hexdigest(), 'size_in_bytes': size}


@contextmanager
def _stage(directory_fd, target):
    _absent(directory_fd, target)
    _no_sidecars(directory_fd, target)
    name = '.inventory-' + secrets.token_hex(12) + '.sqlite'
    fd = _file(directory_fd, name, create=True, writable=True)
    try:
        yield name, fd
    finally:
        _remove_created(directory_fd, name, fd)
        os.close(fd)


def _publish(directory_fd, name, fd, target):
    _check_file(fd)
    if not _same_file(directory_fd, name, fd):
        raise StoreError('store_identity_changed')
    os.fsync(fd)
    # link is an atomic no-replace publication; cleanup removes the staging link.
    os.link(name, target, src_dir_fd=directory_fd, dst_dir_fd=directory_fd, follow_symlinks=False)
    os.fsync(directory_fd)


def backup_store(db, destination_dir):
    """Create an absent inventory-backup.sqlite, returning SHA-256 and byte size.

    The source must be inside open_store, without an active transaction. Use a
    distinct existing private destination directory; rotate backups explicitly.
    """
    if not isinstance(db, _StoreConnection) or not db.managed or db.in_transaction:
        raise StoreError('dedicated_committed_store_required')
    try:
        _validate(db)
        with _directory(destination_dir) as directory_fd, _locked(directory_fd):
            with _stage(directory_fd, BACKUP_NAME) as (name, fd):
                destination = _connect(directory_fd, name)
                started = time.monotonic()

                def progress(_status, _remaining, total):
                    if total > MAX_BYTES // PAGE_SIZE or time.monotonic() - started > 10:
                        raise StoreError('backup_budget_exceeded')

                try:
                    _configure_writer(destination)
                    db.backup(destination, pages=64, progress=progress, sleep=0.01)
                    _validate(destination)
                finally:
                    destination.close()
                _no_sidecars(directory_fd, name)
                receipt = _receipt(fd)
                _publish(directory_fd, name, fd, BACKUP_NAME)
            return receipt
    except (OSError, sqlite3.Error):
        raise StoreError('private_backup_failure') from None


def restore_store(backup_path, destination_dir, expected_sha256):
    """Restore exact verified backup bytes only into an absent inventory.sqlite.

    Independently supplied expected_sha256 binds the caller's chosen backup;
    it is an integrity expectation, not producer provenance or authorization.
    """
    if not isinstance(expected_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise StoreError('invalid_backup_digest')
    path = Path(backup_path)
    if not path.is_absolute() or '..' in path.parts:
        raise StoreError('invalid_backup_path')
    try:
        with _directory(path.parent) as source_directory, _directory(destination_dir) as destination:
            _no_sidecars(source_directory, path.name)
            source = _file(source_directory, path.name)
            try:
                with _locked(destination), _stage(destination, DATABASE_NAME) as (name, fd):
                    written = 0
                    while chunk := os.read(source, 64 * 1024):
                        written += len(chunk)
                        if written > MAX_BYTES:
                            raise StoreError('store_capacity_exceeded')
                        view = memoryview(chunk)
                        while view:
                            count = os.write(fd, view)
                            if count == 0:
                                raise StoreError('restore_write_failure')
                            view = view[count:]
                    receipt = _receipt(fd)
                    if receipt['sha256'] != expected_sha256:
                        raise StoreError('backup_digest_mismatch')
                    reader = _connect(destination, name, readonly=True)
                    try:
                        _validate(reader)
                    finally:
                        reader.close()
                    _publish(destination, name, fd, DATABASE_NAME)
                return receipt
            finally:
                os.close(source)
    except (OSError, sqlite3.Error):
        raise StoreError('private_restore_failure') from None


def require_coverage_store(db):
    """Only a committed, explicitly upgraded managed store admits coverage."""
    if not isinstance(db, _StoreConnection) or not db.managed or db.in_transaction:
        raise StoreError('dedicated_committed_store_required')
    try:
        if _validate(db) != COVERAGE_SCHEMA_VERSION:
            raise StoreError('coverage_schema_not_enabled')
    except sqlite3.Error:
        raise StoreError('private_store_failure') from None


def enable_coverage_history(db, backup_directory):
    """Back up exact v1 while locked; then atomically add the v2 schema.

    No migration on open, no automatic retry or deletion of either store or
    backup. All old v1 rows are preserved. Callers must retain the returned
    pre-upgrade backup digest independently. Same-UID writers and external
    rollback of storage remain outside this local qualification.
    """
    if not isinstance(db, _StoreConnection) or not db.managed or db.in_transaction:
        raise StoreError('dedicated_committed_store_required')
    try:
        if _validate(db) != SCHEMA_VERSION:
            raise StoreError('coverage_schema_upgrade_not_applicable')
        saved = backup_store(db, backup_directory)
        db.execute('BEGIN IMMEDIATE')
        try:
            db.execute(COVERAGE_CREATE)
            db.execute(COVERAGE_CAPACITY)
            db.execute(f'PRAGMA user_version={COVERAGE_SCHEMA_VERSION}')
            _validate(db)
            db.execute('COMMIT')
        except BaseException:
            if db.in_transaction:
                db.execute('ROLLBACK')
            raise
        return saved
    except sqlite3.Error:
        raise StoreError('coverage_schema_upgrade_failed') from None
