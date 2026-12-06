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
import zipfile
import zlib

from attested_evidence import AttestationError, authenticate_bytes
from inventory_coverage import CoverageError, INTERVAL, _id, _matches, _pages, _time, gh_get, gh_read
from inventory_ingestion import _producer_pinned, _unchanged
from inventory_interval_history import (
    HistoryError, MAX_RECEIPT_BYTES, _bounds, _decode, _pairs, _projection,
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


def verify_coverage_run(get, download, *, repository, repository_id, workflow_id, run_id,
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
    return {
        "schema_version": 1, "scope": "explicit_completed_coverage_run",
        "window_start": data["window_start"], "window_end": data["window_end"],
        "interval_status": status, "artifact_metadata_complete": complete,
        "producer_attestation_verified": True, "producer_run_verified": True,
        "negative_controls": controls, "durable_storage_verified": False,
        "target_archive_bytes_verified": False, "backfill_dispatch_authorized": False,
        "write_authorized": False,
    }, (member, digest)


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
    args = parser.parse_args(argv)
    try:
        explicit = (args.run_id, args.run_attempt, args.archive_sha256)
        if args.selection is not None:
            _require(all(v is None for v in explicit), "invalid_coverage_selection")
            selected = read_selection(args.selection)
        else:
            selected = dict(zip(("run_id", "run_attempt", "archive_sha256"), explicit))
        result, _ = verify_coverage_run(
            gh_get, lambda path, limit: gh_read(path, {}, limit),
            repository=args.repository, repository_id=args.repository_id,
            workflow_id=args.workflow_id, run_id=selected["run_id"],
            expected_run_attempt=selected["run_attempt"],
            expected_digest=selected["archive_sha256"])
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
