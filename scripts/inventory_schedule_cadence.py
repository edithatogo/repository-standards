"""Advisory six-hour cadence from caller-supplied coverage workflow run metadata.

Creation timestamps are not intended cron slots. This offline assessor never
fetches an API, verifies source provenance, dispatches, stores or grants writes.
The caller independently retrieves a complete bounded provider catalogue;
missing rows and historical rerun attempts cannot be inferred as absent.
"""

from datetime import timedelta
import re

from inventory_coverage import INTERVAL, CoverageError, _time
from inventory_interval_history import MAX_INTERVALS, _bounds

WORKFLOW = ".github/workflows/inventory-telemetry-coverage.yml"
MAX_ATTEMPTS = MAX_INTERVALS * 4
FAILURES = {"failure", "cancelled", "timed_out", "action_required", "skipped",
            "neutral", "stale", "startup_failure"}
PENDING = {"queued", "in_progress", "waiting", "requested", "pending"}


class CadenceError(ValueError):
    """Fixed refusal reason; no raw source fields or run identities."""


def _require(ok, reason):
    if not ok:
        raise CadenceError(reason)


def _ident(value):
    return type(value) is int and 0 < value < 2**63


def _observed(row, repository, repository_id, workflow_id, lower, upper):
    _require(type(row) is dict and all(_ident(row.get(k)) for k in
             ("id", "run_attempt", "workflow_id")), "invalid_run_identity")
    source, head = row.get("repository"), row.get("head_repository")
    _require(type(source) is dict and type(head) is dict
             and _ident(source.get("id")) and source["id"] == repository_id
             and source.get("full_name") == repository and _ident(head.get("id"))
             and head["id"] == repository_id and row["workflow_id"] == workflow_id
             and row.get("path") == WORKFLOW and row.get("event") == "schedule"
             and row.get("head_branch") == "main" and type(row.get("head_sha")) is str
             and len(row["head_sha"]) == 40 and all(c in "0123456789abcdef" for c in row["head_sha"]),
             "invalid_run_identity")
    try:
        created = _time(row.get("created_at"))
    except CoverageError:
        raise CadenceError("invalid_creation_time") from None
    _require(lower <= created <= upper, "outside_horizon")
    state, outcome = row.get("status"), row.get("conclusion")
    _require(type(state) is str and
             ((state == "completed" and type(outcome) is str
               and outcome in ({"success"} | FAILURES))
              or (state in PENDING and outcome is None)), "invalid_run_state")
    return created


def assess_schedule_cadence(runs, *, start, end, repository, repository_id, workflow_id):
    """Return bounded aggregate creation buckets, not cron-slot completeness.

    Multiple attempts with one run ID count as one created run, using the
    largest observed attempt to describe current state. Earlier attempts
    are neither invented nor treated as an exhaustive history.
    """
    try:
        lower, upper, step = _bounds(start, end)
    except (ValueError, TypeError, CoverageError):
        raise CadenceError("invalid_horizon") from None
    _require(type(repository) is str
             and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is not None
             and _ident(repository_id) and _ident(workflow_id), "invalid_context")
    _require(type(runs) in (tuple, list) and len(runs) <= MAX_ATTEMPTS,
             "attempt_budget")
    runs_by_id = {}
    seen_attempts = set()
    for row in runs:
        created = _observed(row, repository, repository_id, workflow_id, lower, upper)
        run_id, attempt = row["id"], row["run_attempt"]
        _require((run_id, attempt) not in seen_attempts, "duplicate_run_attempt")
        seen_attempts.add((run_id, attempt))
        basis = (created, row["head_sha"])
        if run_id in runs_by_id:
            prior_basis, _, _ = runs_by_id[run_id]
            _require(basis == prior_basis, "conflicting_run_identity")
        if run_id not in runs_by_id or attempt > runs_by_id[run_id][1]:
            runs_by_id[run_id] = (basis, attempt, row["conclusion"] if row["status"] == "completed" else None)
    slots = []
    cursor = lower
    while cursor <= upper:
        finish = cursor + step - timedelta(seconds=1)
        slots.append({"start": cursor.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "end": finish.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "created_runs": 0, "latest_successes": 0,
                      "latest_failures": 0, "latest_nonfinal": 0})
        cursor += step
    creations = []
    for (created, _), _, conclusion in runs_by_id.values():
        slot = int((created - lower).total_seconds()) // INTERVAL
        counts = slots[slot]
        counts["created_runs"] += 1
        if conclusion == "success":
            counts["latest_successes"] += 1
        elif conclusion is None:
            counts["latest_nonfinal"] += 1
        else:
            counts["latest_failures"] += 1
        creations.append(created)
    review = []
    for row in slots:
        total = row["created_runs"]
        kinds = sum(row[k] > 0 for k in
                    ("latest_successes", "latest_failures", "latest_nonfinal"))
        if not total:
            status = "no_observed_creation"
        elif kinds > 1:
            status = "observed_mixed"
        elif row["latest_successes"]:
            status = "observed_success"
        elif row["latest_nonfinal"]:
            status = "observed_nonfinal"
        else:
            status = "observed_failure"
        row["status"] = status
        if status != "observed_success":
            review.append({"start": row["start"], "end": row["end"], "reason": status})
    creations.sort()
    gaps = [int((b - a).total_seconds()) for a, b in zip(creations, creations[1:])]
    return {"schema_version": 1, "scope": "caller_supplied_schedule_creation_metadata",
            "windows": slots, "created_runs": len(runs_by_id),
            "attempts_observed": len(runs), "review_windows": review,
            "observed_creation_gaps_over_nominal": sum(g > INTERVAL for g in gaps),
            "max_observed_creation_gap_seconds": max(gaps) if gaps else None,
            "missed_schedule_count": None,
            "intended_delivery_verified": False,
            "historical_attempts_complete": False,
            "provenance_authenticated": False,
            "catalogue_verification_authorized": False,
            "backfill_dispatch_authorized": False,
            "write_authorized": False}
