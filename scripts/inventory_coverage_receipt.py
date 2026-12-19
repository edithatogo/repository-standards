#!/usr/bin/env python3
"""Authenticate one completed coverage archive; preserve incomplete observations.

Use independently trusted provider adapters and the existing run-bound
attestation verifier. This is not persistent ingestion, repair authorization,
or proof that the collection is complete. Member bytes stay private.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import zipfile
import zlib

from attested_evidence import AttestationError, authenticate_bytes
from inventory_coverage import CoverageError, INTERVAL, _id, _matches, _pages, _time, gh_get, gh_read
from inventory_ingestion import _producer_pinned, _unchanged
from inventory_interval_history import (
    HistoryError, MAX_RECEIPT_BYTES, MAX_RECEIPTS, _bounds, _decode, _pairs, _projection,
    assess_intervals,
)
from inventory_signed_ingestion import SignedInventoryError, _positive, _negative_controls
from inventory_snapshot_ledger import MAX_ARCHIVE


WORKFLOW = ".github/workflows/inventory-telemetry-coverage.yml"
MEMBER = "inventory-coverage.json"
SELECTION_LIMIT = 2048
PRODUCER_PINS = {
    ".github/workflows/inventory-telemetry-coverage.yml": "ccdd8f6979d72e960dac57c962dd000e50a6f614",
    "scripts/inventory_coverage.py": "86b5442179f513358dbc33c7f7fb6564c6919dda",
    "scripts/bounded_process.py": "920ce8ee81d9bd5c15dbb5fa73e95926884c48eb",
    "tests/test_inventory_coverage.py": "7785e17e520f28e3a6f82a811f082294a67898de"
}


class CoverageReceiptError(ValueError):
    """Fixed reason without provider, credential or archive content."""


def _require(condition, reason):
    if not condition:
        raise CoverageReceiptError(reason)


def _run_identity(run, repository, repository_id, workflow_id, run_id):
    _require(type(run) is dict and _id(run.get("id")) and run["id"] == run_id
             and _id(run.get("run_attempt")) and _id(run.get("workflow_id"))
             and run["workflow_id"] == workflow_id and run.get("path") == WORKFLOW
             and run.get("head_branch") == "main"
             and _matches(run.get("head_sha"), r"[0-9a-f]{40}")
             and run.get("event") in ("push", "schedule", "workflow_dispatch")
             and run.get("status") == "completed"
             and run.get("conclusion") in ("success", "failure"),
             "invalid_coverage_run")
    repo, head = run.get("repository"), run.get("head_repository")
    _require(type(repo) is dict and _id(repo.get("id")) and repo["id"] == repository_id
             and repo.get("full_name") == repository
             and type(head) is dict and _id(head.get("id")) and head["id"] == repository_id,
             "invalid_coverage_run")


def _artifact_identity(artifact, run, repository_id, raw=None):
    _require(type(artifact) is dict and _id(artifact.get("id"))
             and artifact.get("name") == f"inventory-coverage-{run['id']}-{run['run_attempt']}"
             and artifact.get("expired") is False
             and type(artifact.get("size_in_bytes")) is int
             and 0 < artifact["size_in_bytes"] <= MAX_ARCHIVE
             and _matches(artifact.get("digest"), r"sha256:[0-9a-f]{64}"),
             "invalid_coverage_artifact")
    bound = artifact.get("workflow_run")
    _require(type(bound) is dict and all(_id(bound.get(key)) for key in (
                 "id", "repository_id", "head_repository_id"))
             and bound["id"] == run["id"] and bound["repository_id"] == repository_id
             and bound["head_repository_id"] == repository_id
             and bound.get("head_branch") == "main"
             and bound.get("head_sha") == run["head_sha"], "invalid_coverage_artifact")
    created, started, uploaded, finished = (
        _time(run["created_at"]), _time(run["run_started_at"]),
        _time(artifact["created_at"]), _time(run["updated_at"]))
    _require(created <= started <= uploaded <= finished, "invalid_coverage_artifact_time")
    if raw is not None:
        _require(type(raw) is bytes and len(raw) == artifact["size_in_bytes"]
                 and hashlib.sha256(raw).hexdigest() == artifact["digest"][7:],
                 "coverage_archive_digest_mismatch")
    return uploaded


def _member(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            _require(len(entries) == 1 and entries[0].filename == MEMBER
                     and not entries[0].is_dir() and not entries[0].flag_bits & 1
                     and 0 < entries[0].file_size <= MAX_RECEIPT_BYTES
                     and entries[0].compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                     "invalid_coverage_archive")
            with archive.open(entries[0]) as stream:
                value = stream.read(MAX_RECEIPT_BYTES + 1)
            _require(len(value) == entries[0].file_size <= MAX_RECEIPT_BYTES,
                     "invalid_coverage_archive")
            return value
    except CoverageReceiptError:
        raise
    except (ValueError, OSError, RuntimeError, EOFError, zipfile.BadZipFile, zlib.error):
        raise CoverageReceiptError("invalid_coverage_archive") from None


def _verify_coverage_run(get, download, *, repository, repository_id, workflow_id, run_id,
                        expected_run_attempt, expected_digest, verify=authenticate_bytes):
    """Return public aggregate verification and private JSON bytes/digest.

    Successful verification establishes exact source, artifact and producer
    run/attempt provenance only. The coverage result may itself be incomplete.
    Metadata is re-read after all native controls; no unsigned fallback.
    """
    _require(_matches(repository, r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
             and all(_id(v) for v in (repository_id, workflow_id, run_id, expected_run_attempt))
             and _matches(expected_digest, r"[0-9a-f]{64}"),
             "invalid_coverage_context")
    prefix = f"repos/{repository}/actions"
    try:
        run = get(f"{prefix}/runs/{run_id}", {})
        _run_identity(run, repository, repository_id, workflow_id, run_id)
        _require(run["run_attempt"] == expected_run_attempt, "selected_attempt_mismatch")
        artifacts = _pages(get, f"{prefix}/runs/{run_id}/artifacts", "artifacts", {}, 1)
        name = f"inventory-coverage-{run_id}-{run['run_attempt']}"
        matches = [a for a in artifacts if a.get("name") == name]
        _require(len(matches) == 1, "coverage_artifact_unavailable")
        artifact = matches[0]
        _artifact_identity(artifact, run, repository_id)
        _require(artifact["digest"] == "sha256:" + expected_digest,
                 "selected_archive_digest_mismatch")
        _require(_producer_pinned(get, repository, run["head_sha"], PRODUCER_PINS),
                 "coverage_producer_unverified")
        raw = download(f"{prefix}/artifacts/{artifact['id']}/zip", MAX_ARCHIVE)
        uploaded = _artifact_identity(artifact, run, repository_id, raw)
        member = _member(raw)
        digest = hashlib.sha256(member).hexdigest()
        data = _decode(member, digest)
        start, end, step = _bounds(data.get("window_start"), data.get("window_end"))
        _require((end - start).total_seconds() == INTERVAL - 1 and end < uploaded,
                 "invalid_coverage_interval")
        status = _projection(data)[0]
        complete = status != "incomplete"
        _require(complete == (run["conclusion"] == "success"),
                 "coverage_result_conclusion_mismatch")
        context = dict(expected_digest=artifact["digest"][7:], producer_repository=repository,
                       producer_revision=run["head_sha"], workflow=WORKFLOW.rsplit("/", 1)[1],
                       expected_run_id=run_id, expected_run_attempt=run["run_attempt"])
        _positive(verify, raw, context)
        controls = _negative_controls(verify, raw, context)
        refreshed_run = get(f"{prefix}/runs/{run_id}", {})
        refreshed_artifact = get(f"{prefix}/artifacts/{artifact['id']}", {})
        _require(_unchanged(run, artifact, refreshed_run, refreshed_artifact),
                 "coverage_metadata_changed")
        _run_identity(refreshed_run, repository, repository_id, workflow_id, run_id)
        _artifact_identity(refreshed_artifact, refreshed_run, repository_id, raw)
    except CoverageReceiptError:
        raise
    except (CoverageError, HistoryError, SignedInventoryError, AttestationError,
            KeyError, TypeError, ValueError, OSError):
        raise CoverageReceiptError("coverage_verification_unavailable") from None
    report = {
        "schema_version": 1, "scope": "explicit_completed_coverage_run",
        "window_start": data["window_start"], "window_end": data["window_end"],
        "interval_status": status, "artifact_metadata_complete": complete,
        "producer_attestation_verified": True, "producer_run_verified": True,
        "negative_controls": controls, "durable_storage_verified": False,
        "target_archive_bytes_verified": False, "backfill_dispatch_authorized": False,
        "write_authorized": False,
    }
    # Private retention context is created only after native verification and
    # refreshed metadata checks. Public verification retains its old contract.
    row = (repository_id, workflow_id, run_id, expected_run_attempt,
           repository, artifact["id"], run["head_sha"], expected_digest,
           digest, data["window_start"], data["window_end"], status, raw)
    return report, (member, digest), row


def verify_coverage_run(get, download, *, repository, repository_id, workflow_id, run_id,
                        expected_run_attempt, expected_digest, verify=authenticate_bytes):
    """Verify one selected run without retaining it or granting authority."""
    report, member, _ = _verify_coverage_run(
        get, download, repository=repository, repository_id=repository_id,
        workflow_id=workflow_id, run_id=run_id, expected_run_attempt=expected_run_attempt,
        expected_digest=expected_digest, verify=verify)
    return report, member


def ingest_coverage_run(db, get, download, *, repository, repository_id, workflow_id,
                        run_id, expected_run_attempt, expected_digest,
                        verify=authenticate_bytes):
    """Verify now, then atomically retain the exact ZIP in the upgraded store.

    Never accept a caller-supplied result/attestation boolean as a receipt.
    Provider adapters and verifier remain trusted inputs just as in the
    existing explicit-run verifier. No persistence service is provisioned.
    """
    from inventory_private_store import require_coverage_store

    require_coverage_store(db)
    report, _, row = _verify_coverage_run(
        get, download, repository=repository, repository_id=repository_id,
        workflow_id=workflow_id, run_id=run_id, expected_run_attempt=expected_run_attempt,
        expected_digest=expected_digest, verify=verify)
    require_coverage_store(db)
    try:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT * FROM coverage_receipts WHERE repository_id=? AND workflow_id=? "
            "AND run_id=? AND attempt=?", row[:4]).fetchone()
        if existing is not None:
            _require(tuple(existing) == row, "conflicting_coverage_identity")
            inserted = False
        else:
            db.execute("INSERT INTO coverage_receipts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
            inserted = True
        db.execute("COMMIT")
    except CoverageReceiptError:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    except sqlite3.Error:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise CoverageReceiptError("coverage_storage_refused") from None
    return {**report, "inserted": inserted, "local_retention_recorded": True}


def coverage_history(db, *, repository, repository_id, workflow_id, start, end):
    """Assess retained exact member bytes, not re-authenticated provenance.

    The caller supplies the independently approved producer and completed
    horizon. A retained record is not an externally protected storage anchor.
    Distinct run/attempt identities are retained; the existing assessor
    deduplicates member bytes and never replaces contradictory observations.
    """
    from inventory_private_store import require_coverage_store

    require_coverage_store(db)
    _require(_matches(repository, r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
             and _id(repository_id) and _id(workflow_id), "invalid_coverage_context")
    try:
        _bounds(start, end)
        _require(db.execute(
            "SELECT 1 FROM coverage_receipts WHERE repository_id=? AND workflow_id=? "
            "AND repository<>? LIMIT 1", (repository_id, workflow_id, repository)).fetchone() is None,
            "coverage_repository_identity_changed")
        rows = db.execute(
            "SELECT archive,archive_sha256,member_sha256,window_start,window_end,interval_status "
            "FROM coverage_receipts WHERE repository_id=? AND workflow_id=? AND repository=? "
            "AND window_start>=? AND window_end<=? ORDER BY window_start,run_id,attempt LIMIT ?",
            (repository_id, workflow_id, repository, start, end, MAX_RECEIPTS + 1)).fetchall()
        _require(len(rows) <= MAX_RECEIPTS, "coverage_history_budget")
        observations = []
        for raw, archive_digest, member_digest, begin, finish, status in rows:
            _require(type(raw) is bytes and 0 < len(raw) <= MAX_ARCHIVE
                     and hashlib.sha256(raw).hexdigest() == archive_digest,
                     "retained_archive_mismatch")
            member = _member(raw)
            data = _decode(member, member_digest)
            _require((data["window_start"], data["window_end"], _projection(data)[0]) ==
                     (begin, finish, status), "retained_projection_mismatch")
            observations.append((member, member_digest))
        result = assess_intervals(observations, start=start, end=end)
    except CoverageReceiptError:
        raise
    except (HistoryError, CoverageError, KeyError, TypeError, ValueError, sqlite3.Error):
        raise CoverageReceiptError("coverage_history_unavailable") from None
    return {**result, "retained_observations": len(rows),
            "stored_receipts_revalidated": True}


def retention_rehearsal(get, download, *, repository, repository_id, workflow_id,
                        run_id, expected_run_attempt, expected_digest,
                        verify=authenticate_bytes):
    """Qualify one selected signed archive in a disposable private store.

    The normal verifier remains read-only unless this explicit rehearsal is
    selected. Existing Linux store ownership, backup and restore controls are
    reused. Only aggregate success is returned; no DB or archive is published.
    This is not durable production storage, an anchor, or dispatch authority.
    """
    from inventory_private_store import (
        BACKUP_NAME, SCHEMA_VERSION, COVERAGE_SCHEMA_VERSION, StoreError,
        open_store, enable_coverage_history, backup_store, restore_store,
    )
    from inventory_snapshot_ledger import SnapshotError, snapshot_history

    try:
        with tempfile.TemporaryDirectory(prefix="coverage-retention-") as temporary:
            root = Path(temporary).resolve(strict=True)
            live, legacy, legacy_restored, saved, restored = (
                root / name for name in ("live", "legacy", "legacy-restored", "saved", "restored"))
            for directory in (live, legacy, legacy_restored, saved, restored):
                directory.mkdir(mode=0o700)

            def identity(db):
                rows = db.execute(
                    "SELECT * FROM coverage_receipts WHERE repository_id=? AND workflow_id=? "
                    "AND run_id=? AND attempt=? LIMIT 2",
                    (repository_id, workflow_id, run_id, expected_run_attempt)).fetchall()
                _require(len(rows) == 1 and rows[0][4] == repository
                         and rows[0][7] == expected_digest,
                         "retention_identity_mismatch")
                return tuple(rows[0])

            with open_store(live) as db:
                _require(db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION,
                         "retention_initial_schema")
                legacy_history = snapshot_history(db, repository_id=repository_id)
                old_backup = enable_coverage_history(db, legacy)
                _require(db.execute("PRAGMA user_version").fetchone()[0] == COVERAGE_SCHEMA_VERSION
                         and snapshot_history(db, repository_id=repository_id) == legacy_history,
                         "retention_migration_mismatch")
                result = ingest_coverage_run(
                    db, get, download, repository=repository, repository_id=repository_id,
                    workflow_id=workflow_id, run_id=run_id,
                    expected_run_attempt=expected_run_attempt, expected_digest=expected_digest,
                    verify=verify)
                _require(result["inserted"] is True and result["local_retention_recorded"] is True,
                         "retention_insert_mismatch")
                context = dict(repository=repository, repository_id=repository_id,
                               workflow_id=workflow_id, start=result["window_start"],
                               end=result["window_end"])
                expected = coverage_history(db, **context)
                _require(expected["retained_observations"] == 1
                         and expected["intervals"][0]["status"] == result["interval_status"],
                         "retention_history_mismatch")
                row = identity(db)
                backup = backup_store(db, saved)
            restore_store(legacy / BACKUP_NAME, legacy_restored, old_backup["sha256"])
            with open_store(legacy_restored) as db:
                _require(db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
                         and snapshot_history(db, repository_id=repository_id) == legacy_history,
                         "retention_pre_upgrade_restore_mismatch")
            with open_store(live) as db:
                _require(coverage_history(db, **context) == expected and identity(db) == row,
                         "retention_reopen_mismatch")
            restore_store(saved / BACKUP_NAME, restored, backup["sha256"])
            with open_store(restored) as db:
                _require(coverage_history(db, **context) == expected and identity(db) == row,
                         "retention_restore_mismatch")
            result["local_recovery"] = {
                "scope": "ephemeral_runner", "migration_verified": True,
                "pre_upgrade_restore_verified": True, "reopen_verified": True,
                "backup_restore_verified": True, "retained_observations": 1,
            }
        return result
    except CoverageReceiptError:
        raise
    except (StoreError, SnapshotError, sqlite3.Error, OSError, ValueError, TypeError, KeyError):
        raise CoverageReceiptError("retention_rehearsal_unavailable") from None


def read_selection(path):
    """A reviewed explicit selection, not discovery or permission to dispatch."""
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(SELECTION_LIMIT + 1)
        _require(0 < len(raw) <= SELECTION_LIMIT, "invalid_coverage_selection")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
        _require(type(value) is dict and set(value) == {
                     "run_id", "run_attempt", "archive_sha256"}
                 and _id(value["run_id"]) and _id(value["run_attempt"])
                 and _matches(value["archive_sha256"], r"[0-9a-f]{64}"),
                 "invalid_coverage_selection")
        return value
    except CoverageReceiptError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError):
        raise CoverageReceiptError("invalid_coverage_selection") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--repository-id", required=True, type=int)
    parser.add_argument("--workflow-id", required=True, type=int)
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--run-attempt", type=int)
    parser.add_argument("--archive-sha256")
    parser.add_argument("--selection")
    parser.add_argument("--retention-rehearsal", action="store_true",
                        help="Qualify ephemeral private retention and recovery; not deployment.")
    args = parser.parse_args(argv)
    try:
        explicit = (args.run_id, args.run_attempt, args.archive_sha256)
        if args.selection is not None:
            _require(all(v is None for v in explicit), "invalid_coverage_selection")
            selected = read_selection(args.selection)
        else:
            selected = dict(zip(("run_id", "run_attempt", "archive_sha256"), explicit))
        context = dict(repository=args.repository, repository_id=args.repository_id,
                       workflow_id=args.workflow_id, run_id=selected["run_id"],
                       expected_run_attempt=selected["run_attempt"],
                       expected_digest=selected["archive_sha256"])
        def download(path, limit):
            return gh_read(path, {}, limit)
        if args.retention_rehearsal:
            result = retention_rehearsal(gh_get, download, **context)
        else:
            result, _ = verify_coverage_run(gh_get, download, **context)
    except CoverageReceiptError as error:
        print(json.dumps({"schema_version": 1, "reason": str(error),
                          "producer_attestation_verified": False,
                          "producer_run_verified": False,
                          "artifact_metadata_complete": False,
                          "durable_storage_verified": False, "write_authorized": False}))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    # This job verifies an observation. It does not certify its data coverage.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
