"""Assess bounded aggregate interval receipts without authenticating their origin.

Inputs are exact JSON bytes and independently supplied SHA-256 digests for
one caller-approved target workflow. This is an advisory reconciliation,
not ingestion, producer authentication, storage, or permission to dispatch.
"""

from datetime import timedelta
import hashlib
import json
import re

from inventory_coverage import CoverageError, INTERVAL, MAX_TARGET_RUNS, STATES, _time


MAX_INTERVALS = 28
MAX_RECEIPTS = 112
MAX_RECEIPT_BYTES = 64 * 1024


class HistoryError(ValueError):
    """Fixed diagnostic only, never raw input."""


def _require(condition, reason):
    if not condition:
        raise HistoryError(reason)


def _pairs(items):
    result = {}
    for key, value in items:
        _require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _constant(_):
    raise HistoryError("nonfinite_json_constant")


def _timestamp(value):
    try:
        return _time(value)
    except CoverageError:
        raise HistoryError("invalid_interval") from None


def _format(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _bounds(start, end):
    lower, upper = _timestamp(start), _timestamp(end)
    step = timedelta(seconds=INTERVAL)
    duration = upper - lower + timedelta(seconds=1)
    _require(lower.hour % 6 == 0 and lower.minute == lower.second == 0
             and step <= duration <= MAX_INTERVALS * step
             and duration % step == timedelta(0), "invalid_interval")
    return lower, upper, step


def _decode(raw, expected):
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_RECEIPT_BYTES
             and type(expected) is str and re.fullmatch("[0-9a-f]{64}", expected)
             and hashlib.sha256(raw).hexdigest() == expected, "invalid_receipt_digest")
    try:
        report = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                            parse_constant=_constant)
    except HistoryError:
        raise
    except (UnicodeError, ValueError, RecursionError):
        raise HistoryError("invalid_receipt_json") from None
    _require(type(report) is dict and type(report.get("schema_version")) is int
             and report["schema_version"] == 2
             and report.get("run_listing_scope") == "target_workflow"
             and report.get("write_authorized") is False
             and type(report.get("run_listing_complete")) is bool,
             "invalid_receipt_scope")
    return report


def _projection(report):
    # Only fixed scalar aggregate semantics determine equality of observations.
    # A successful list with unavailable artifact metadata is incomplete.
    if not report["run_listing_complete"]:
        _require(not any(key in report for key in (
            "target_runs", "provider_runs", "scheduled_runs", "states",
            "artifact_listing_complete", "all_target_runs_have_available_artifact"))
            and type(report.get("reason")) is str
            and re.fullmatch("[a-z_]{1,64}", report["reason"]) is not None,
            "invalid_incomplete_receipt")
        ledger = report.get("run_listing")
        _require(ledger is None or type(ledger) is dict and ledger.get("complete") is False,
                 "invalid_incomplete_receipt")
        for key in ("historical_attempts_complete", "archive_bytes_verified", "attestation_verified"):
            _require(key not in report or report[key] is False, "invalid_receipt_scope")
        return ("incomplete", "listing_failed", report["reason"])

    _require("provider_runs" in report and report["provider_runs"] is None
             and type(report.get("run_listing")) is dict
             and report["run_listing"].get("complete") is True
             and all(report.get(key) is False for key in (
                 "historical_attempts_complete", "archive_bytes_verified", "attestation_verified")),
             "invalid_complete_receipt")
    n, scheduled = report.get("target_runs"), report.get("scheduled_runs")
    states = report.get("states")
    _require(type(n) is int and 0 <= n <= MAX_TARGET_RUNS
             and type(scheduled) is int and 0 <= scheduled <= n
             and type(states) is dict and set(states) == set(STATES)
             and all(type(v) is int and 0 <= v <= n for v in states.values())
             and sum(states.values()) == n, "invalid_receipt_counts")
    available = n > 0 and states["artifact_available"] == n
    complete = states["artifact_unavailable"] == 0
    _require(report.get("artifact_listing_complete") is complete
             and report.get("all_target_runs_have_available_artifact") is available,
             "invalid_receipt_counts")
    status = ("incomplete" if not complete else "empty" if n == 0
              else "observed" if available else "artifact_hold")
    return (status, n, scheduled, tuple(states[key] for key in STATES))


def assess_intervals(receipts, *, start, end):
    """Report gaps without summing repeated observations or choosing a winner.

    The caller supplies only previously acquired observations of the same
    approved workflow, and verifies the horizon has completed. The digest
    check establishes byte consistency with the supplied expectation, not
    authentic provenance. Conflicting observations require independent
    disposition; this function never initiates a re-run or writes a ledger.
    """
    lower, upper, step = _bounds(start, end)
    _require(type(receipts) in (list, tuple) and len(receipts) <= MAX_RECEIPTS,
             "receipt_budget")
    slots = {}
    cursor = lower
    while cursor <= upper:
        key = (_format(cursor), _format(cursor + step - timedelta(seconds=1)))
        slots[key] = []
        cursor += step
    seen, duplicates = set(), 0
    for receipt in receipts:
        _require(type(receipt) in (tuple, list) and len(receipt) == 2, "invalid_receipt")
        raw, digest = receipt
        report = _decode(raw, digest)
        key = (report.get("window_start"), report.get("window_end"))
        _require(all(type(value) is str for value in key) and key in slots,
                 "unexpected_interval")
        projection = _projection(report)
        if digest in seen:
            duplicates += 1
            continue
        seen.add(digest)
        slots[key].append(projection)
    intervals, backfill = [], []
    for (begin, finish), observations in slots.items():
        if not observations:
            status = "missing"
        elif len(set(observations)) != 1:
            status = "conflict"
        else:
            status = observations[0][0]
        intervals.append({"start": begin, "end": finish, "status": status,
                          "unique_receipts": len(observations)})
        if status in ("missing", "incomplete", "conflict"):
            backfill.append({"start": begin, "end": finish})
    return {
        "schema_version": 1, "scope": "caller_supplied_target_workflow_history",
        "intervals": intervals, "unique_receipts": len(seen),
        "duplicate_receipts": duplicates, "backfill_candidates": backfill,
        "all_intervals_have_consistent_metadata": not backfill,
        "all_intervals_have_available_artifacts": all(
            slot["status"] == "observed" for slot in intervals),
        "provenance_authenticated": False, "durable_storage_verified": False,
        "backfill_dispatch_authorized": False, "write_authorized": False,
    }
