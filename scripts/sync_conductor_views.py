#!/usr/bin/env python3
"""Deterministic, fail-closed Conductor view auditor, readiness reporter, and renderer.

Operationalizes AGENTS.md's single-readiness-record rule:
- Treats per-track ``conductor/tracks/<track_id>/metadata.json`` as the sole
  mutable readiness record.
- Audits status and metadata drift between per-track ``metadata.json`` files
  and optional ``conductor/tracks.md`` without fabricating live gate results or
  mutating external state.
- Emits deterministic JSON or Markdown readiness matrices across all tracks
  (highlighting F01-F07 frontier tracks and active tracks).
- Renders canonical ``conductor/tracks.md`` content cleanly from
  ``metadata.json``, never overwriting disk unless ``--write`` is explicitly
  passed alongside ``--render``.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from typing import Any

MAX_FILE_BYTES = 1_048_576
MAX_TRACKS = 500
MAX_STRING_LEN = 4096

VALID_STATUSES = ("new", "in_progress", "blocked", "completed")
STATUS_TO_CHECKBOX = {
    "new": " ",
    "in_progress": "~",
    "blocked": "!",
    "completed": "x",
}
CHECKBOX_TO_STATUS = {
    " ": "new",
    "~": "in_progress",
    "!": "blocked",
    "x": "completed",
    "X": "completed",
}

TRACK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
FRONTIER_RE = re.compile(r"^frontier_(\d{2})_")
DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BULLET_RE = re.compile(r"^\s*[-*]\s+\[([ xX~!])\]\s+(.*)$")
TRACK_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
PLAN_CHECKED_RE = re.compile(r"^\s*-\s+\[[xX]\]", re.MULTILINE)
PLAN_OPEN_RE = re.compile(r"^\s*-\s+\[[ ~!]\]", re.MULTILINE)

STRICT_INT_FIELDS = (
    "plan_tasks_completed",
    "plan_tasks_total",
    "starter_repositories_deployed",
    "starter_repositories_expected",
    "offline_plan_contract_local_tests_passed",
    "first_increment_local_test_count",
)

STRICT_BOOL_FIELDS = (
    "implementation_complete",
    "hosted_canary_verified",
    "estate_rollout_verified",
    "frontier_certified",
    "source_implementation_complete",
    "source_hosted_validation_passed",
    "source_local_validation_passed",
    "synthetic_pipeline_qualified",
    "central_policy_implemented",
    "consumer_runtime_accepted",
    "automatic_rollout",
    "live_inventory_verified",
    "public_attestation_verified",
    "public_issue_publication_verified",
    "shared_defaults_deployed",
    "write_activation_authorized",
    "live_lifecycle_admission_verified",
    "lifecycle_lineage_native_canary_verified",
    "offline_plan_contract_hosted_validation_passed",
    "first_increment_hosted_validation_passed",
    "local_verification_passed",
    "hosted_validation_passed",
    "live_release_tag_verified",
    "hosted_sigstore_oidc_attestation_verified",
    "hosted_grype_release_rescan_verified",
    "release_qualified",
    "memory_safety_qualified",
    "scientific_qualification_claimed",
    "inventory_complete",
    "consumer_execution_verified",
    "approved",
    "offline_deployment_accepted",
)

READINESS_MATRIX_FLAGS = (
    "implementation_complete",
    "hosted_canary_verified",
    "estate_rollout_verified",
    "frontier_certified",
)

STANDARD_TRACK_DOCS = ("index.md", "spec.md", "plan.md", "ledger.md")

PUB_PROFILE_KEYS = frozenset({"profile", "enabled", "receipt_path"})
PUB_RECEIPT_STATES = frozenset({
    "discovered", "held", "eligible", "planned", "rendered",
    "validated", "reviewed", "release_authorized", "released", "failed",
})
PUB_VALIDATED_STATES = frozenset({"validated", "reviewed", "release_authorized", "released"})
PUB_RELEASE_STATES = frozenset({"release_authorized", "released"})
PUB_CHECK_KEYS = (
    "citations",
    "numeric_parity",
    "figure_provenance",
    "layout",
    "accessibility",
    "audience_rights",
)
PUB_CHECK_VALUES = frozenset({"pass", "fail", "skipped", "unknown"})

AUTHORITY_READONLY = {
    "write_authorized": False,
    "live_gate_evaluated": False,
    "external_state_mutated": False,
    "status_mutated": False,
}


def _validate_publication_receipt_payload(receipt: Any) -> list[str]:
    """Validate core receipt invariants matching schemas/publication-review-receipt-v1.schema.json."""
    if not isinstance(receipt, dict):
        return ["publication_profile receipt must be a JSON object"]
    errors: list[str] = []
    ver = receipt.get("schema_version")
    if type(ver) is not int or ver != 1:
        errors.append("publication_profile receipt schema_version must be integer 1")
    receipt_id = receipt.get("receipt_id")
    if not isinstance(receipt_id, str) or not TRACK_ID_RE.fullmatch(receipt_id):
        errors.append("publication_profile receipt_id must be a valid identifier")
    state = receipt.get("state")
    if not isinstance(state, str) or state not in PUB_RECEIPT_STATES:
        errors.append("publication_profile receipt state is unsupported")
    if receipt.get("scientific_acceptance_inferred") is not False:
        errors.append("publication_profile receipt scientific_acceptance_inferred must be false")
    ra = receipt.get("release_authorized")
    if type(ra) is not bool:
        errors.append("publication_profile receipt release_authorized must be a boolean")
    elif isinstance(state, str) and state in PUB_RECEIPT_STATES and (state in PUB_RELEASE_STATES) != ra:
        errors.append("publication_profile receipt release_authorized conflicts with state")
    checks = receipt.get("validation_checks")
    if not isinstance(checks, dict) or set(checks.keys()) != set(PUB_CHECK_KEYS):
        errors.append("publication_profile receipt validation_checks must contain all required gate keys")
    else:
        for key in PUB_CHECK_KEYS:
            val = checks[key]
            if not isinstance(val, str) or val not in PUB_CHECK_VALUES:
                errors.append(f"publication_profile receipt validation_checks.{key} is invalid")
            elif isinstance(state, str) and state in PUB_VALIDATED_STATES and val != "pass":
                errors.append(f"publication_profile receipt validation_checks.{key} must pass for state {state}")
    shadow = receipt.get("editorial_shadow")
    if shadow is not None and (not isinstance(shadow, dict) or shadow.get("approval_granted") is not False):
        errors.append("publication_profile receipt editorial_shadow.approval_granted must be false")
    return errors


def _read_single_link_bounded_file(boundary: Path, rel_path: str, label: str) -> bytes:
    """Read a regular single-link file under boundary using per-component O_NOFOLLOW."""
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise ConductorSyncError(f"{label}: POSIX O_NOFOLLOW is required")
    parts = rel_path.split("/")
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise ConductorSyncError(f"{label}: invalid relative path")
    root_abs = boundary.resolve(strict=True)
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        fd = os.open(root_abs.anchor, dir_flags)
        try:
            for part in (*root_abs.parts[1:], *parts[:-1]):
                nxt = os.open(part, dir_flags, dir_fd=fd)
                os.close(fd)
                fd = nxt
            file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            os.close(fd)
            fd = file_fd
            meta = os.fstat(fd)
            if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1:
                raise ConductorSyncError(f"{label}: must be a regular single-link file")
            if meta.st_size > MAX_FILE_BYTES:
                raise ConductorSyncError(f"{label}: file exceeds {MAX_FILE_BYTES} bytes")
            with os.fdopen(fd, "rb", closefd=False) as handle:
                data = handle.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise ConductorSyncError(f"{label}: file exceeds {MAX_FILE_BYTES} bytes")
            return data
        finally:
            os.close(fd)
    except OSError as exc:
        raise ConductorSyncError(f"{label}: unavailable or symlinked ({exc})") from None


class ConductorSyncError(ValueError):
    """Raised when Conductor inputs or CLI options violate fail-closed rules."""


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    track_id: str | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "track_id": self.track_id,
            "message": self.message,
        }


@dataclass(frozen=True)
class TracksMdEntry:
    track_id: str
    checkbox: str
    status: str
    link_target: str
    line_number: int


@dataclass
class TrackRecord:
    track_id: str
    directory: str
    frontier_code: str | None = None
    title: str = ""
    track_type: str | None = None
    priority: str | None = None
    status: str | None = None
    checkbox: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    dependencies: list[str] = field(default_factory=list)
    readiness_flags: dict[str, bool | None] = field(default_factory=dict)
    open_gates_count: int = 0
    plan_tasks_checked: int | None = None
    plan_tasks_open: int | None = None
    linked_artifacts: list[str] = field(default_factory=list)
    entry_doc: str | None = None
    metadata_present: bool = False
    metadata_valid: bool = False
    tracks_md_status: str | None = None
    tracks_md_checkbox: str | None = None
    tracks_md_drift: bool = False
    publication_profile: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "track_id": self.track_id,
            "directory": self.directory,
            "frontier_code": self.frontier_code,
            "title": self.title,
            "type": self.track_type,
            "priority": self.priority,
            "status": self.status,
            "checkbox": self.checkbox,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "dependencies": list(self.dependencies),
            "readiness_flags": dict(self.readiness_flags),
            "open_gates_count": self.open_gates_count,
            "plan_tasks_checked": self.plan_tasks_checked,
            "plan_tasks_open": self.plan_tasks_open,
            "linked_artifacts": list(self.linked_artifacts),
            "entry_doc": self.entry_doc,
            "metadata_present": self.metadata_present,
            "metadata_valid": self.metadata_valid,
            "tracks_md_status": self.tracks_md_status,
            "tracks_md_checkbox": self.tracks_md_checkbox,
            "tracks_md_drift": self.tracks_md_drift,
        }
        if self.publication_profile is not None:
            payload["publication_profile"] = dict(self.publication_profile)
        return payload


@dataclass
class AuditResult:
    conductor_dir: str
    tracks_md_path: str | None
    tracks_md_present: bool
    tracks: list[TrackRecord]
    findings: list[Finding]

    @property
    def ok(self) -> bool:
        return len(self.findings) == 0

    @property
    def metadata_ok(self) -> bool:
        return not any(
            f.code in (
                "missing_metadata",
                "malformed_metadata",
                "unsafe_path",
                "dangling_dependency",
                "completed_with_open_plan_tasks",
                "missing_linked_artifact",
            )
            for f in self.findings
        )

    def summary_counts(self) -> dict[str, int]:
        by_status: dict[str, int] = {s: 0 for s in VALID_STATUSES}
        by_status["unknown"] = 0
        frontier_count = 0
        drift_count = 0
        malformed_count = 0
        missing_meta_count = 0
        for track in self.tracks:
            if track.frontier_code is not None:
                frontier_count += 1
            if track.status in by_status:
                by_status[track.status] += 1
            else:
                by_status["unknown"] += 1
            if track.tracks_md_drift:
                drift_count += 1
            if not track.metadata_present:
                missing_meta_count += 1
            elif not track.metadata_valid:
                malformed_count += 1
        return {
            "total_tracks": len(self.tracks),
            "frontier_tracks": frontier_count,
            "status_new": by_status["new"],
            "status_in_progress": by_status["in_progress"],
            "status_blocked": by_status["blocked"],
            "status_completed": by_status["completed"],
            "status_unknown": by_status["unknown"],
            "missing_metadata": missing_meta_count,
            "malformed_metadata": malformed_count,
            "tracks_md_drift": drift_count,
            "total_findings": len(self.findings),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "ok": self.ok,
            "metadata_ok": self.metadata_ok,
            "authority": dict(AUTHORITY_READONLY),
            "conductor_dir": self.conductor_dir,
            "tracks_md_path": self.tracks_md_path,
            "tracks_md_present": self.tracks_md_present,
            "summary": self.summary_counts(),
            "tracks": [t.to_dict() for t in self.tracks],
            "findings": [f.to_dict() for f in self.findings],
        }


def is_strict_int(value: Any) -> bool:
    """Return True iff value is an int and NOT a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def validate_track_id(value: Any) -> str:
    """Validate a single-segment Conductor track directory identifier."""
    if not isinstance(value, str) or not TRACK_ID_RE.fullmatch(value):
        raise ConductorSyncError(f"invalid track_id: {value!r}")
    if ".." in value or "/" in value or "\\" in value or "\x00" in value:
        raise ConductorSyncError(f"unsafe track_id: {value!r}")
    return value


def frontier_code_for(track_id: str) -> str | None:
    match = FRONTIER_RE.match(track_id)
    if match:
        return f"F{match.group(1)}"
    return None


def _parse_iso_timestamp(value: Any, field_name: str) -> tuple[str, date, datetime | None]:
    if not isinstance(value, str) or not value or len(value) > 64:
        raise ConductorSyncError(f"{field_name} must be a non-empty ISO-8601 string")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ConductorSyncError(f"{field_name} contains control characters")
    if DATE_ONLY_RE.fullmatch(value):
        try:
            parsed_date = date.fromisoformat(value)
        except ValueError as exc:
            raise ConductorSyncError(f"{field_name} is not a valid calendar date: {value!r}") from exc
        return value, parsed_date, None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed_dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ConductorSyncError(f"{field_name} is not a valid ISO-8601 timestamp: {value!r}") from exc
    return value, parsed_dt.date(), parsed_dt


def _load_strict_json_bytes(raw: bytes, label: str) -> Any:
    if not isinstance(raw, bytes) or not raw:
        raise ConductorSyncError(f"{label}: file is empty")
    if len(raw) > MAX_FILE_BYTES:
        raise ConductorSyncError(f"{label}: file exceeds {MAX_FILE_BYTES} bytes")

    def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, val in pairs:
            if key in result:
                raise ConductorSyncError(f"{label}: duplicate JSON key {key!r}")
            result[key] = val
        return result

    def _reject_constant(token: str) -> Any:
        raise ConductorSyncError(f"{label}: non-finite JSON constant {token!r}")

    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except ConductorSyncError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ConductorSyncError(f"{label}: invalid JSON ({exc})") from None


def _read_bounded_file(path: Path, boundary: Path, label: str) -> bytes:
    """Read a regular non-symlink file strictly inside boundary."""
    boundary_resolved = boundary.resolve(strict=True)
    if path.is_symlink():
        raise ConductorSyncError(f"{label}: symlinks are not permitted")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(boundary_resolved):
        raise ConductorSyncError(f"{label}: path escapes boundary")
    if not resolved.is_file():
        raise ConductorSyncError(f"{label}: not a regular file")
    with resolved.open("rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ConductorSyncError(f"{label}: file exceeds {MAX_FILE_BYTES} bytes")
    return data


def _extract_heading(track_dir: Path, conductor_root: Path) -> str:
    for candidate_name in ("index.md", "spec.md"):
        candidate = track_dir / candidate_name
        if not candidate.exists() or candidate.is_symlink() or not candidate.is_file():
            continue
        try:
            raw = _read_bounded_file(candidate, conductor_root, str(candidate.name))
            text = raw.decode("utf-8")
        except (ConductorSyncError, UnicodeDecodeError, OSError):
            continue
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("# "):
                heading = stripped[2:].strip()
                if heading:
                    return heading[:MAX_STRING_LEN]
    return ""


def _count_plan_tasks(track_dir: Path, conductor_root: Path) -> tuple[int | None, int | None]:
    plan_path = track_dir / "plan.md"
    if not plan_path.exists() or plan_path.is_symlink() or not plan_path.is_file():
        return None, None
    try:
        raw = _read_bounded_file(plan_path, conductor_root, "plan.md")
        text = raw.decode("utf-8")
    except (ConductorSyncError, UnicodeDecodeError, OSError):
        return None, None
    checked = len(PLAN_CHECKED_RE.findall(text))
    open_tasks = len(PLAN_OPEN_RE.findall(text))
    return checked, open_tasks


def _validate_relative_artifact(
    raw_ref: Any,
    base_dir: Path,
    boundary: Path,
    field_name: str,
    *,
    allow_parent_within_boundary: bool = True,
) -> tuple[str | None, str | None]:
    """Validate an artifact reference relative to base_dir inside boundary.

    Walks every path component to reject intermediate symlinks and boundary
    escapes. Returns (display_path, error_message).
    """
    if not isinstance(raw_ref, str) or not raw_ref.strip() or len(raw_ref) > 1024:
        return None, f"{field_name} must be a non-empty relative path string"
    if raw_ref.startswith("/") or "\\" in raw_ref or "\x00" in raw_ref:
        return None, f"{field_name} must be a repository-relative POSIX path: {raw_ref!r}"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw_ref):
        return None, f"{field_name} contains control characters"
    parts = raw_ref.split("/")
    if any(p == "" or p == "." for p in parts):
        return None, f"{field_name} contains empty or dot path segments: {raw_ref!r}"
    if not allow_parent_within_boundary and ".." in parts:
        return None, f"{field_name} must not contain parent traversal ('..'): {raw_ref!r}"

    boundary_resolved = boundary.resolve(strict=True)
    current = base_dir.resolve(strict=True)
    if not current.is_relative_to(boundary_resolved):
        return None, f"{field_name} base directory escapes boundary"
    for part in parts:
        if part == "..":
            current = current.parent
            if not current.is_relative_to(boundary_resolved):
                return None, f"{field_name} escapes boundary: {raw_ref!r}"
        else:
            current = current / part
            if current.is_symlink():
                return None, f"{field_name} traverses symlink component {part!r}: {raw_ref!r}"
    resolved = current.resolve()
    if not resolved.is_relative_to(boundary_resolved):
        return None, f"{field_name} escapes boundary: {raw_ref!r}"
    rel_display = resolved.relative_to(boundary_resolved).as_posix()
    if not resolved.exists():
        return rel_display, f"{field_name} target does not exist: {raw_ref!r}"
    return rel_display, None


def _count_open_gates(meta: dict[str, Any]) -> int:
    count = 0
    for list_key in ("open_external_gates", "remaining_gates"):
        val = meta.get(list_key)
        if isinstance(val, list):
            count += len(val)
    blockers = meta.get("blockers")
    if isinstance(blockers, list):
        for item in blockers:
            if isinstance(item, dict):
                if item.get("state", "open") != "closed":
                    count += 1
            else:
                count += 1
    return count


def _validate_metadata_object(
    meta: Any,
    dir_name: str,
    track_dir: Path,
    conductor_root: Path,
    repo_root: Path,
) -> tuple[TrackRecord, list[Finding]]:
    findings: list[Finding] = []
    record = TrackRecord(
        track_id=dir_name,
        directory=f"tracks/{dir_name}",
        frontier_code=frontier_code_for(dir_name),
        metadata_present=True,
        metadata_valid=False,
    )

    if not isinstance(meta, dict):
        findings.append(Finding(
            code="malformed_metadata",
            severity="error",
            track_id=dir_name,
            message="metadata.json root must be a JSON object",
        ))
        return record, findings

    errors: list[str] = []

    raw_track_id = meta.get("track_id")
    try:
        validated_id = validate_track_id(raw_track_id)
        if validated_id != dir_name:
            errors.append(
                f"track_id {validated_id!r} does not match directory {dir_name!r}"
            )
    except ConductorSyncError as exc:
        errors.append(str(exc))

    raw_status = meta.get("status")
    if not isinstance(raw_status, str) or raw_status not in VALID_STATUSES:
        errors.append(
            f"status must be one of {', '.join(VALID_STATUSES)}; got {raw_status!r}"
        )
    else:
        record.status = raw_status
        record.checkbox = STATUS_TO_CHECKBOX[raw_status]

    raw_type = meta.get("type")
    if raw_type is not None:
        if not isinstance(raw_type, str) or not raw_type.strip() or len(raw_type) > 128:
            errors.append(f"type must be a non-empty string; got {raw_type!r}")
        else:
            record.track_type = raw_type.strip()

    raw_priority = meta.get("priority")
    if raw_priority is not None:
        if not isinstance(raw_priority, str) or not raw_priority.strip() or len(raw_priority) > 32:
            errors.append(f"priority must be a non-empty string; got {raw_priority!r}")
        else:
            record.priority = raw_priority.strip()

    created_date: date | None = None
    created_dt: datetime | None = None
    updated_date: date | None = None
    updated_dt: datetime | None = None
    if "created_at" in meta and meta["created_at"] is not None:
        try:
            record.created_at, created_date, created_dt = _parse_iso_timestamp(meta["created_at"], "created_at")
        except ConductorSyncError as exc:
            errors.append(str(exc))
    if "updated_at" in meta and meta["updated_at"] is not None:
        try:
            record.updated_at, updated_date, updated_dt = _parse_iso_timestamp(meta["updated_at"], "updated_at")
        except ConductorSyncError as exc:
            errors.append(str(exc))
    if (
        created_dt is not None
        and updated_dt is not None
        and (created_dt.tzinfo is None) == (updated_dt.tzinfo is None)
    ):
        if updated_dt < created_dt:
            errors.append(
                f"updated_at ({record.updated_at}) precedes created_at ({record.created_at})"
            )
    elif created_date is not None and updated_date is not None and updated_date < created_date:
        errors.append(
            f"updated_at ({record.updated_at}) precedes created_at ({record.created_at})"
        )

    if "dependencies" in meta and meta["dependencies"] is not None:
        deps = meta["dependencies"]
        if not isinstance(deps, list):
            errors.append("dependencies must be a list of track_id strings")
        else:
            seen_deps: set[str] = set()
            valid_deps: list[str] = []
            for dep in deps:
                try:
                    dep_id = validate_track_id(dep)
                except ConductorSyncError:
                    errors.append(f"invalid dependency identifier: {dep!r}")
                    continue
                if dep_id == dir_name:
                    errors.append(f"track cannot depend on itself: {dep_id!r}")
                elif dep_id in seen_deps:
                    errors.append(f"duplicate dependency: {dep_id!r}")
                else:
                    seen_deps.add(dep_id)
                    valid_deps.append(dep_id)
            record.dependencies = valid_deps

    for int_field in STRICT_INT_FIELDS:
        if int_field in meta and meta[int_field] is not None:
            val = meta[int_field]
            if not is_strict_int(val) or val < 0:
                errors.append(f"{int_field} must be a non-negative integer (not bool); got {val!r}")

    completed_tasks = meta.get("plan_tasks_completed")
    total_tasks = meta.get("plan_tasks_total")
    if (
        is_strict_int(completed_tasks)
        and is_strict_int(total_tasks)
        and completed_tasks >= 0
        and total_tasks >= 0
        and completed_tasks > total_tasks
    ):
        errors.append(
            f"plan_tasks_completed ({completed_tasks}) exceeds plan_tasks_total ({total_tasks})"
        )

    if "related_issues" in meta and meta["related_issues"] is not None:
        issues = meta["related_issues"]
        if not isinstance(issues, list) or not all(is_strict_int(n) and n > 0 for n in issues):
            errors.append("related_issues must be a list of positive integers (not bool)")

    for key, val in meta.items():
        if isinstance(val, dict) and "pull_request" in val:
            pr_val = val["pull_request"]
            if isinstance(pr_val, bool):
                errors.append(f"{key}.pull_request must not be a boolean")
            elif isinstance(pr_val, int):
                if pr_val <= 0:
                    errors.append(f"{key}.pull_request must be positive; got {pr_val!r}")
            elif not isinstance(pr_val, str) or not pr_val.strip():
                errors.append(f"{key}.pull_request must be a positive integer or non-empty URL string")

    for bool_field in STRICT_BOOL_FIELDS:
        if bool_field in meta and meta[bool_field] is not None:
            if type(meta[bool_field]) is not bool:
                errors.append(f"{bool_field} must be a boolean; got {meta[bool_field]!r}")

    for list_field in ("open_external_gates", "remaining_gates", "blockers"):
        if list_field in meta and meta[list_field] is not None:
            if not isinstance(meta[list_field], list):
                errors.append(f"{list_field} must be a list")

    record.readiness_flags = {
        flag: meta[flag] if isinstance(meta.get(flag), bool) else None
        for flag in READINESS_MATRIX_FLAGS
    }
    record.open_gates_count = _count_open_gates(meta)

    raw_title = meta.get("title")
    raw_desc = meta.get("description")
    if isinstance(raw_title, str) and raw_title.strip():
        record.title = raw_title.strip()[:MAX_STRING_LEN]
    else:
        heading = _extract_heading(track_dir, conductor_root)
        if heading:
            record.title = heading
        elif isinstance(raw_desc, str) and raw_desc.strip():
            record.title = raw_desc.strip()[:MAX_STRING_LEN]
        else:
            record.title = dir_name

    artifacts: list[str] = []
    seen_artifacts: set[str] = set()
    for doc_name in STANDARD_TRACK_DOCS:
        doc_path = track_dir / doc_name
        if doc_path.exists():
            if doc_path.is_symlink():
                findings.append(Finding(
                    code="unsafe_path",
                    severity="error",
                    track_id=dir_name,
                    message=f"standard track document is a symlink: tracks/{dir_name}/{doc_name}",
                ))
            elif doc_path.is_file():
                rel = f"tracks/{dir_name}/{doc_name}"
                if rel not in seen_artifacts:
                    seen_artifacts.add(rel)
                    artifacts.append(rel)
                if record.entry_doc is None and doc_name in ("index.md", "spec.md"):
                    record.entry_doc = rel

    if record.entry_doc is None:
        record.entry_doc = f"tracks/{dir_name}/metadata.json"

    for key, val in sorted(meta.items()):
        if key.endswith("_record") and val is not None:
            rel_display, ref_err = _validate_relative_artifact(
                val, track_dir, conductor_root, f"metadata.{key}"
            )
            if ref_err is not None:
                code = (
                    "unsafe_path"
                    if ("escapes" in ref_err or "symlink" in ref_err or "POSIX" in ref_err)
                    else "missing_linked_artifact"
                )
                findings.append(Finding(
                    code=code,
                    severity="error",
                    track_id=dir_name,
                    message=ref_err,
                ))
            elif rel_display is not None and rel_display not in seen_artifacts:
                seen_artifacts.add(rel_display)
                artifacts.append(rel_display)

    receipt = meta.get("source_candidate_receipt")
    if "source_candidate_receipt" in meta and receipt is not None and not isinstance(receipt, dict):
        errors.append("source_candidate_receipt must be a JSON object")
    if isinstance(receipt, dict) and "artifacts" in receipt and receipt["artifacts"] is not None:
        if not isinstance(receipt["artifacts"], list):
            errors.append("source_candidate_receipt.artifacts must be a list of relative paths")
        else:
            for item in receipt["artifacts"]:
                rel_display, ref_err = _validate_relative_artifact(
                    item,
                    repo_root,
                    repo_root,
                    "source_candidate_receipt.artifacts",
                    allow_parent_within_boundary=False,
                )
                if ref_err is not None:
                    code = (
                        "unsafe_path"
                        if ("escapes" in ref_err or "symlink" in ref_err or "POSIX" in ref_err)
                        else "missing_linked_artifact"
                    )
                    findings.append(Finding(
                        code=code,
                        severity="error",
                        track_id=dir_name,
                        message=ref_err,
                    ))
                elif rel_display is not None and rel_display not in seen_artifacts:
                    seen_artifacts.add(rel_display)
                    artifacts.append(rel_display)

    if "publication_profile" in meta and meta["publication_profile"] is not None:
        pub_cfg = meta["publication_profile"]
        if not isinstance(pub_cfg, dict):
            errors.append("publication_profile must be a JSON object")
        else:
            pub_ok = True
            unknown_pub_keys = sorted(set(pub_cfg.keys()) - PUB_PROFILE_KEYS)
            if unknown_pub_keys:
                errors.append(
                    f"publication_profile contains unsupported keys: {', '.join(unknown_pub_keys)}"
                )
                pub_ok = False
            pub_profile = pub_cfg.get("profile")
            if (
                not isinstance(pub_profile, str)
                or not TRACK_ID_RE.fullmatch(pub_profile)
            ):
                errors.append(
                    f"publication_profile.profile must be a valid identifier; got {pub_profile!r}"
                )
                pub_ok = False
            pub_enabled = pub_cfg.get("enabled")
            if type(pub_enabled) is not bool:
                errors.append(
                    f"publication_profile.enabled must be a boolean; got {pub_enabled!r}"
                )
                pub_ok = False
            pub_summary: dict[str, Any] = {
                "profile": pub_profile,
                "enabled": pub_enabled,
            }
            receipt_rel = pub_cfg.get("receipt_path")
            if receipt_rel is not None:
                rel_display, ref_err = _validate_relative_artifact(
                    receipt_rel,
                    repo_root,
                    repo_root,
                    "publication_profile.receipt_path",
                    allow_parent_within_boundary=False,
                )
                if ref_err is not None:
                    pub_ok = False
                    code = (
                        "missing_linked_artifact"
                        if ref_err.startswith("publication_profile.receipt_path target does not exist:")
                        else "unsafe_path"
                    )
                    findings.append(Finding(
                        code=code,
                        severity="error",
                        track_id=dir_name,
                        message=ref_err,
                    ))
                elif rel_display is not None:
                    try:
                        rec_bytes = _read_single_link_bounded_file(
                            repo_root, rel_display, "publication_profile.receipt_path"
                        )
                        rec_obj = _load_strict_json_bytes(
                            rec_bytes, "publication_profile.receipt_path"
                        )
                        rec_errors = _validate_publication_receipt_payload(rec_obj)
                        if rec_errors:
                            errors.extend(rec_errors)
                            pub_ok = False
                        else:
                            pub_summary["receipt_path"] = rel_display
                            pub_summary["receipt_state"] = rec_obj["state"]
                            pub_summary["release_authorized"] = rec_obj["release_authorized"]
                            if rel_display not in seen_artifacts:
                                seen_artifacts.add(rel_display)
                                artifacts.append(rel_display)
                    except ConductorSyncError as exc:
                        errors.append(str(exc))
                        pub_ok = False
            if pub_ok:
                record.publication_profile = pub_summary

    record.linked_artifacts = artifacts

    checked_count, open_count = _count_plan_tasks(track_dir, conductor_root)
    record.plan_tasks_checked = checked_count
    record.plan_tasks_open = open_count
    if record.status == "completed":
        if open_count is not None and open_count > 0:
            findings.append(Finding(
                code="completed_with_open_plan_tasks",
                severity="error",
                track_id=dir_name,
                message=f"track status is 'completed' but plan.md still has {open_count} unfinished task(s)",
            ))
        elif (
            is_strict_int(completed_tasks)
            and is_strict_int(total_tasks)
            and completed_tasks < total_tasks
        ):
            findings.append(Finding(
                code="completed_with_open_plan_tasks",
                severity="error",
                track_id=dir_name,
                message=(
                    f"track status is 'completed' but plan_tasks_completed "
                    f"({completed_tasks}) < plan_tasks_total ({total_tasks})"
                ),
            ))

    for err in errors:
        findings.append(Finding(
            code="malformed_metadata",
            severity="error",
            track_id=dir_name,
            message=err,
        ))

    record.metadata_valid = len(errors) == 0
    return record, findings


def parse_tracks_md(
    text: str,
    conductor_root: Path,
) -> tuple[dict[str, TracksMdEntry], list[Finding]]:
    """Parse checkbox track entries (single-line or multi-line bullets) from tracks.md."""
    entries: dict[str, TracksMdEntry] = {}
    findings: list[Finding] = []
    lines = text.splitlines()
    i = 0
    n = len(lines)

    while i < n:
        match = BULLET_RE.match(lines[i])
        if not match:
            i += 1
            continue
        start_line = i + 1
        checkbox = match.group(1)
        block_lines = [match.group(2)]
        i += 1
        while i < n:
            nxt = lines[i]
            stripped = nxt.strip()
            if (
                not stripped
                or stripped.startswith("#")
                or stripped.startswith("|")
                or BULLET_RE.match(nxt)
                or re.match(r"^\s*[-*]\s+", nxt)
            ):
                break
            block_lines.append(nxt)
            i += 1

        block = "\n".join(block_lines)
        linked_track_targets: list[tuple[str, str]] = []
        for target in TRACK_LINK_RE.findall(block):
            clean_target = target.split("#", 1)[0].strip()
            if not clean_target.startswith("tracks/"):
                continue
            parts = clean_target.split("/")
            if len(parts) < 3 or any(p in ("", ".", "..") for p in parts):
                findings.append(Finding(
                    code="unsafe_path",
                    severity="error",
                    track_id=None,
                    message=f"tracks.md line {start_line}: unsafe track link {target!r}",
                ))
                continue
            track_id = parts[1]
            try:
                validate_track_id(track_id)
            except ConductorSyncError:
                findings.append(Finding(
                    code="unsafe_path",
                    severity="error",
                    track_id=None,
                    message=f"tracks.md line {start_line}: invalid track id in link {target!r}",
                ))
                continue
            linked_track_targets.append((track_id, clean_target))

        if not linked_track_targets:
            continue

        primary_track_id, primary_target = linked_track_targets[0]
        target_path = conductor_root
        has_symlink = False
        for seg in primary_target.split("/"):
            target_path = target_path / seg
            if target_path.is_symlink():
                has_symlink = True
                break
        if has_symlink or not target_path.resolve().is_relative_to(conductor_root.resolve()):
            findings.append(Finding(
                code="unsafe_path",
                severity="error",
                track_id=primary_track_id,
                message=(
                    f"tracks.md line {start_line}: link escapes conductor root "
                    f"or is symlink: {primary_target!r}"
                ),
            ))
            continue

        status = CHECKBOX_TO_STATUS[checkbox]
        if primary_track_id in entries:
            findings.append(Finding(
                code="duplicate_tracks_md_entry",
                severity="error",
                track_id=primary_track_id,
                message=(
                    f"duplicate checkbox entry for {primary_track_id!r} in tracks.md "
                    f"(lines {entries[primary_track_id].line_number} and {start_line})"
                ),
            ))
            continue

        entries[primary_track_id] = TracksMdEntry(
            track_id=primary_track_id,
            checkbox=checkbox,
            status=status,
            link_target=primary_target,
            line_number=start_line,
        )

    return entries, findings


def _track_sort_key(track: TrackRecord) -> tuple[int, int, str]:
    if track.frontier_code is not None:
        return (0, int(track.frontier_code[1:]), track.track_id)
    status_order = {"in_progress": 1, "blocked": 2, "new": 3, "completed": 4}
    rank = status_order.get(track.status or "", 5)
    return (1, rank, track.track_id)


def audit_conductor(
    conductor_dir: Path,
    *,
    tracks_md_path: Path | None = None,
    use_tracks_md: bool = True,
    require_tracks_md: bool = False,
    repo_root: Path | None = None,
) -> AuditResult:
    """Audit conductor/tracks/*/metadata.json and optional conductor/tracks.md."""
    if not conductor_dir.exists() or not conductor_dir.is_dir():
        raise ConductorSyncError(f"conductor directory does not exist: {conductor_dir}")
    if conductor_dir.is_symlink():
        raise ConductorSyncError(f"conductor directory must not be a symlink: {conductor_dir}")

    conductor_resolved = conductor_dir.resolve(strict=True)
    if repo_root is None:
        effective_repo_root = conductor_resolved.parent
    else:
        if not repo_root.exists() or not repo_root.is_dir():
            raise ConductorSyncError(f"repo root does not exist: {repo_root}")
        effective_repo_root = repo_root.resolve(strict=True)
        if not conductor_resolved.is_relative_to(effective_repo_root):
            raise ConductorSyncError("conductor directory escapes repository root")

    tracks_root = conductor_resolved / "tracks"
    if not tracks_root.exists() or not tracks_root.is_dir():
        raise ConductorSyncError(f"conductor tracks directory does not exist: {tracks_root}")
    if tracks_root.is_symlink():
        raise ConductorSyncError(f"conductor tracks directory must not be a symlink: {tracks_root}")

    findings: list[Finding] = []
    records_by_id: dict[str, TrackRecord] = {}

    children = sorted(tracks_root.iterdir(), key=lambda p: p.name)
    track_dirs = [child for child in children if child.is_dir() or child.is_symlink()]
    if len(track_dirs) > MAX_TRACKS:
        raise ConductorSyncError(f"track count exceeds bounded maximum ({MAX_TRACKS})")

    for child in track_dirs:
        name = child.name
        if child.is_symlink():
            findings.append(Finding(
                code="unsafe_path",
                severity="error",
                track_id=name,
                message=f"track entry is a symlink and cannot be trusted: tracks/{name}",
            ))
            continue
        try:
            validate_track_id(name)
        except ConductorSyncError as exc:
            findings.append(Finding(
                code="unsafe_path",
                severity="error",
                track_id=name,
                message=str(exc),
            ))
            continue

        meta_path = child / "metadata.json"
        if not meta_path.exists():
            record = TrackRecord(
                track_id=name,
                directory=f"tracks/{name}",
                frontier_code=frontier_code_for(name),
                title=_extract_heading(child, conductor_resolved) or name,
                readiness_flags={flag: None for flag in READINESS_MATRIX_FLAGS},
                metadata_present=False,
                metadata_valid=False,
            )
            for doc_name in STANDARD_TRACK_DOCS:
                dp = child / doc_name
                if dp.exists() and not dp.is_symlink() and dp.is_file():
                    rel = f"tracks/{name}/{doc_name}"
                    record.linked_artifacts.append(rel)
                    if record.entry_doc is None and doc_name in ("index.md", "spec.md"):
                        record.entry_doc = rel
            records_by_id[name] = record
            findings.append(Finding(
                code="missing_metadata",
                severity="error",
                track_id=name,
                message=f"missing metadata.json in tracks/{name}",
            ))
            continue

        try:
            raw = _read_bounded_file(meta_path, conductor_resolved, f"tracks/{name}/metadata.json")
            parsed = _load_strict_json_bytes(raw, f"tracks/{name}/metadata.json")
        except ConductorSyncError as exc:
            record = TrackRecord(
                track_id=name,
                directory=f"tracks/{name}",
                frontier_code=frontier_code_for(name),
                title=_extract_heading(child, conductor_resolved) or name,
                readiness_flags={flag: None for flag in READINESS_MATRIX_FLAGS},
                metadata_present=True,
                metadata_valid=False,
            )
            records_by_id[name] = record
            code = "unsafe_path" if ("symlink" in str(exc) or "escapes" in str(exc)) else "malformed_metadata"
            findings.append(Finding(
                code=code,
                severity="error",
                track_id=name,
                message=str(exc),
            ))
            continue

        record, track_findings = _validate_metadata_object(
            parsed, name, child, conductor_resolved, effective_repo_root
        )
        records_by_id[name] = record
        findings.extend(track_findings)

    for track_id, record in sorted(records_by_id.items()):
        for dep_id in record.dependencies:
            if dep_id not in records_by_id:
                findings.append(Finding(
                    code="dangling_dependency",
                    severity="error",
                    track_id=track_id,
                    message=f"dependency {dep_id!r} does not exist under conductor/tracks/",
                ))

    resolved_tracks_md: Path | None = None
    tracks_md_present = False
    if use_tracks_md:
        candidate_md = tracks_md_path if tracks_md_path is not None else (conductor_resolved / "tracks.md")
        if candidate_md.exists():
            if candidate_md.is_symlink():
                raise ConductorSyncError(f"tracks.md must not be a symlink: {candidate_md}")
            if not candidate_md.is_file():
                raise ConductorSyncError(f"tracks.md is not a regular file: {candidate_md}")
            md_resolved = candidate_md.resolve(strict=True)
            if tracks_md_path is None and not md_resolved.is_relative_to(conductor_resolved):
                raise ConductorSyncError("tracks.md escapes conductor directory")
            with md_resolved.open("rb") as handle:
                raw_md = handle.read(MAX_FILE_BYTES + 1)
            if len(raw_md) > MAX_FILE_BYTES:
                raise ConductorSyncError(f"tracks.md exceeds {MAX_FILE_BYTES} bytes")
            try:
                md_text = raw_md.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ConductorSyncError(f"tracks.md is not valid UTF-8: {exc}") from None
            resolved_tracks_md = md_resolved
            tracks_md_present = True

            md_entries, md_findings = parse_tracks_md(md_text, conductor_resolved)
            findings.extend(md_findings)

            for track_id, record in sorted(records_by_id.items()):
                entry = md_entries.get(track_id)
                if entry is None:
                    record.tracks_md_drift = True
                    findings.append(Finding(
                        code="missing_from_tracks_md",
                        severity="error",
                        track_id=track_id,
                        message=f"track {track_id!r} has no checkbox entry in tracks.md",
                    ))
                else:
                    record.tracks_md_status = entry.status
                    record.tracks_md_checkbox = entry.checkbox
                    target_file = conductor_resolved / entry.link_target
                    if not target_file.exists():
                        findings.append(Finding(
                            code="broken_tracks_md_link",
                            severity="error",
                            track_id=track_id,
                            message=f"tracks.md line {entry.line_number}: target does not exist: {entry.link_target}",
                        ))
                    if record.status is not None and entry.status != record.status:
                        record.tracks_md_drift = True
                        expected_box = STATUS_TO_CHECKBOX[record.status]
                        findings.append(Finding(
                            code="status_drift",
                            severity="error",
                            track_id=track_id,
                            message=(
                                f"status drift for {track_id!r}: metadata.json={record.status!r} ([{expected_box}]) "
                                f"but tracks.md line {entry.line_number} has [{entry.checkbox}] ({entry.status!r})"
                            ),
                        ))

            for md_track_id, entry in sorted(md_entries.items()):
                if md_track_id not in records_by_id:
                    findings.append(Finding(
                        code="orphan_tracks_md_entry",
                        severity="error",
                        track_id=md_track_id,
                        message=(
                            f"tracks.md line {entry.line_number} references {md_track_id!r} "
                            "which does not exist under conductor/tracks/"
                        ),
                    ))
        elif require_tracks_md:
            raise ConductorSyncError(f"tracks.md not found: {candidate_md}")

    ordered_tracks = sorted(records_by_id.values(), key=_track_sort_key)
    ordered_findings = sorted(
        findings,
        key=lambda f: (f.track_id or "", f.code, f.message),
    )
    return AuditResult(
        conductor_dir=str(conductor_resolved),
        tracks_md_path=str(resolved_tracks_md) if resolved_tracks_md is not None else None,
        tracks_md_present=tracks_md_present,
        tracks=ordered_tracks,
        findings=ordered_findings,
    )


def _md_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _format_bool(value: bool | None) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    return "unknown"


def render_readiness_markdown(result: AuditResult) -> str:
    """Render deterministic Markdown readiness matrix across all tracks."""
    counts = result.summary_counts()
    lines = [
        "# Conductor Readiness Matrix",
        "",
        "Derived read-only view from `conductor/tracks/*/metadata.json`. "
        "No live gate evaluation, write authority, or status mutation is claimed.",
        "",
        f"- Tracks discovered: **{counts['total_tracks']}** "
        f"(Frontier F01-F07: **{counts['frontier_tracks']}**, "
        f"in_progress: **{counts['status_in_progress']}**, "
        f"new: **{counts['status_new']}**, "
        f"blocked: **{counts['status_blocked']}**, "
        f"completed: **{counts['status_completed']}**, "
        f"unknown: **{counts['status_unknown']}**)",
        f"- Metadata integrity: missing=**{counts['missing_metadata']}**, "
        f"malformed=**{counts['malformed_metadata']}**, "
        f"tracks.md drift=**{counts['tracks_md_drift']}**, "
        f"total findings=**{counts['total_findings']}**",
        "",
    ]

    frontier = [t for t in result.tracks if t.frontier_code is not None]
    other = [t for t in result.tracks if t.frontier_code is None]

    def _emit_table(heading: str, rows: list[TrackRecord]) -> None:
        if not rows:
            return
        lines.extend([
            f"## {heading}",
            "",
            "| Code | Track ID | Priority | Status | Created | Updated | Impl | Canary | Estate | Cert | Open Gates | Linked Artifacts |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |",
        ])
        for t in rows:
            code = t.frontier_code or "-"
            prio = t.priority or "-"
            status_cell = t.status if t.status is not None else "missing_metadata"
            if t.tracks_md_drift:
                status_cell = f"{status_cell} (drift)"
            created = t.created_at or "unknown"
            updated = t.updated_at or "unknown"
            impl = _format_bool(t.readiness_flags.get("implementation_complete"))
            canary = _format_bool(t.readiness_flags.get("hosted_canary_verified"))
            estate = _format_bool(t.readiness_flags.get("estate_rollout_verified"))
            cert = _format_bool(t.readiness_flags.get("frontier_certified"))
            artifacts_str = ", ".join(f"`{a}`" for a in t.linked_artifacts[:4])
            if len(t.linked_artifacts) > 4:
                artifacts_str += f" (+{len(t.linked_artifacts) - 4})"
            if not artifacts_str:
                artifacts_str = "-"
            lines.append(
                f"| {_md_escape(code)} | `{_md_escape(t.track_id)}` | {_md_escape(prio)} | "
                f"{_md_escape(status_cell)} | {_md_escape(created)} | {_md_escape(updated)} | "
                f"{impl} | {canary} | {estate} | {cert} | {t.open_gates_count} | {artifacts_str} |"
            )
        lines.append("")

    _emit_table("Frontier Programme Tracks (F01-F07)", frontier)
    _emit_table("Other Tracks", other)

    if result.findings:
        lines.extend([
            "## Audit Findings",
            "",
            "| Code | Track ID | Detail |",
            "| --- | --- | --- |",
        ])
        for f in result.findings:
            tid = f"`{_md_escape(f.track_id)}`" if f.track_id else "-"
            lines.append(f"| `{_md_escape(f.code)}` | {tid} | {_md_escape(f.message)} |")
        lines.append("")

    return "\n".join(lines)


def render_canonical_tracks_md(result: AuditResult) -> str:
    """Generate canonical conductor/tracks.md from validated metadata.json records."""
    if not result.metadata_ok:
        raise ConductorSyncError(
            "refusing to render canonical tracks.md while track metadata is missing or malformed"
        )

    frontier = [t for t in result.tracks if t.frontier_code is not None]
    other = [t for t in result.tracks if t.frontier_code is None]

    lines = [
        "# Tracks",
        "",
        "<!-- Generated deterministically by scripts/sync_conductor_views.py from conductor/tracks/*/metadata.json. -->",
        "<!-- Derived view only: per-track metadata.json remains the single mutable readiness record. -->",
        "",
    ]

    def _emit_bullets(heading: str, rows: list[TrackRecord]) -> None:
        if not rows:
            return
        lines.extend([f"## {heading}", ""])
        for t in rows:
            box = STATUS_TO_CHECKBOX[t.status or "new"]
            prefix = f"{t.priority} " if t.priority else ""
            label = f"{prefix}{t.title}".strip()
            entry_link = t.entry_doc or f"tracks/{t.track_id}/metadata.json"
            dep_suffix = ""
            if t.dependencies:
                deps = ", ".join(f"`{d}`" for d in t.dependencies)
                dep_suffix = f"; depends on {deps}"
            lines.append(
                f"- [{box}] **{_md_escape(label)}** — [Track]({entry_link}){dep_suffix}."
            )
        lines.append("")

    _emit_bullets("Frontier control-plane programme", frontier)
    _emit_bullets("Active and retained tracks", other)

    lines.extend([
        "## Readiness summary",
        "",
        "| Code | Track ID | Status | Created | Updated | Open Gates |",
        "| --- | --- | --- | --- | --- | ---: |",
    ])
    for t in result.tracks:
        code = t.frontier_code or "-"
        lines.append(
            f"| {_md_escape(code)} | `{_md_escape(t.track_id)}` | {_md_escape(t.status or 'unknown')} | "
            f"{_md_escape(t.created_at or 'unknown')} | {_md_escape(t.updated_at or 'unknown')} | "
            f"{t.open_gates_count} |"
        )
    lines.append("")
    return "\n".join(lines)


PROTECTED_CONDUCTOR_FILENAMES = frozenset({
    "metadata.json",
    "plan.md",
    "spec.md",
    "index.md",
})


def _path_within(candidate: Path, ancestor: Path) -> bool:
    try:
        candidate.relative_to(ancestor)
        return True
    except ValueError:
        return False


def _canonical_target_path(target: Path) -> Path:
    if target.is_symlink():
        raise ConductorSyncError(f"refusing to write through symlink: {target}")
    if target.exists() and target.is_dir():
        raise ConductorSyncError(f"refusing to write output to directory: {target}")
    parent = target.parent
    if not parent.exists() or not parent.is_dir():
        raise ConductorSyncError(f"output parent directory does not exist: {parent}")
    return parent.resolve(strict=True) / target.name


def _aliases_path(target: Path, target_real: Path, protected: Path) -> bool:
    try:
        if protected.exists():
            protected_real = protected.resolve(strict=True)
        elif protected.parent.exists():
            protected_real = protected.parent.resolve(strict=True) / protected.name
        else:
            protected_real = protected.resolve(strict=False)
    except OSError:
        return False
    if target_real == protected_real:
        return True
    if target.exists() and protected.exists():
        try:
            return os.path.samefile(target, protected)
        except OSError:
            return False
    return False


def _collect_protected_conductor_files(
    conductor_real: Path,
    result: AuditResult | None,
    repo_root: Path | None,
) -> list[Path]:
    protected: list[Path] = []
    for name in ("index.md", "product.md", "tech-stack.md", "workflow.md", "product-guidelines.md"):
        candidate = conductor_real / name
        if candidate.exists():
            protected.append(candidate)

    tracks_dir = conductor_real / "tracks"
    if tracks_dir.exists() and tracks_dir.is_dir():
        try:
            for child in sorted(tracks_dir.iterdir(), key=lambda p: p.name):
                if child.is_dir() and not child.is_symlink():
                    for fname in PROTECTED_CONDUCTOR_FILENAMES:
                        fpath = child / fname
                        if fpath.exists():
                            protected.append(fpath)
        except OSError:
            pass

    if result is not None:
        base_roots = [conductor_real]
        if repo_root is not None and repo_root.exists():
            base_roots.append(repo_root.resolve(strict=False))
        for track in result.tracks:
            for rel in track.linked_artifacts:
                if not rel or rel.startswith("/") or ".." in Path(rel).parts:
                    continue
                for base in base_roots:
                    candidate = base / rel
                    if candidate.exists():
                        protected.append(candidate)
    return protected


def validate_output_destination(
    target: Path,
    *,
    mode: str,
    conductor_dir: Path,
    tracks_md_path: Path | None,
    result: AuditResult | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Fail closed if an output path would overwrite Conductor or repository source files."""
    target_real = _canonical_target_path(target)
    conductor_real = conductor_dir.resolve(strict=True)
    tracks_dir_real = conductor_real / "tracks"

    if repo_root is not None and repo_root.exists():
        git_dir = repo_root.resolve(strict=False) / ".git"
        if _path_within(target_real, git_dir):
            raise ConductorSyncError(f"refusing to write output inside .git directory: {target}")

    protected_files = _collect_protected_conductor_files(conductor_real, result, repo_root)

    if mode in ("check", "report"):
        if _path_within(target_real, conductor_real):
            raise ConductorSyncError(
                f"refusing to write --{mode} output inside Conductor directory "
                f"(source files are read-only): {target}"
            )
        if tracks_md_path is not None and _aliases_path(target, target_real, tracks_md_path):
            raise ConductorSyncError(
                f"refusing to overwrite tracks.md source with --{mode} output: {target}"
            )
        for protected in protected_files:
            if _aliases_path(target, target_real, protected):
                raise ConductorSyncError(
                    f"refusing to overwrite Conductor source artifact with --{mode} output: {target}"
                )
        return target_real

    if mode == "render":
        if _path_within(target_real, tracks_dir_real):
            raise ConductorSyncError(
                f"refusing to write rendered tracks.md inside tracks/ directory: {target}"
            )
        if target_real.name.lower() in PROTECTED_CONDUCTOR_FILENAMES:
            raise ConductorSyncError(
                f"refusing to overwrite protected Conductor source filename "
                f"{target_real.name!r} with rendered tracks.md: {target}"
            )
        for protected in protected_files:
            if _aliases_path(target, target_real, protected):
                raise ConductorSyncError(
                    f"refusing to overwrite Conductor source artifact with rendered tracks.md: {target}"
                )
        if _path_within(target_real, conductor_real):
            allowed_targets: list[Path] = [conductor_real / "tracks.md"]
            if tracks_md_path is not None:
                allowed_targets.append(tracks_md_path)
            if not any(_aliases_path(target, target_real, allowed) for allowed in allowed_targets):
                raise ConductorSyncError(
                    f"refusing to write rendered tracks.md to non-tracks.md path "
                    f"inside Conductor directory: {target}"
                )
        return target_real

    raise ConductorSyncError(f"unsupported output mode: {mode!r}")


def _atomic_write_text(target: Path, content: str) -> None:
    _canonical_target_path(target)
    parent = target.parent
    fd, tmp_name = tempfile.mkstemp(prefix=".tracks_sync_", suffix=".tmp", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Audit Conductor metadata/tracks.md drift, emit deterministic readiness "
            "matrices, and render canonical tracks.md content from metadata.json."
        )
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    parser.add_argument(
        "--conductor-dir",
        type=Path,
        default=None,
        help="Path to conductor/ directory (defaults to <root>/conductor).",
    )
    parser.add_argument(
        "--tracks-md",
        type=Path,
        default=None,
        help="Optional explicit path to tracks.md (defaults to <conductor-dir>/tracks.md).",
    )
    parser.add_argument(
        "--no-tracks-md",
        action="store_true",
        help="Skip comparing against tracks.md (audit metadata.json records only).",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check",
        action="store_true",
        help="Audit metadata integrity and tracks.md drift; exit 2 on any drift or malformed metadata.",
    )
    mode.add_argument(
        "--report",
        action="store_true",
        help="Emit a deterministic readiness matrix across all tracks.",
    )
    mode.add_argument(
        "--render",
        action="store_true",
        help="Render canonical conductor/tracks.md content from metadata.json to stdout.",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format for --check and --report (default: markdown).",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Explicitly write rendered tracks.md to disk (only valid with --render).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output path for --report or --render --write.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.write and not args.render:
        print("error: --write is only permitted together with --render", file=sys.stderr)
        return 2
    if args.no_tracks_md and args.tracks_md is not None:
        print("error: --no-tracks-md cannot be combined with --tracks-md", file=sys.stderr)
        return 2

    default_root = Path(__file__).resolve().parents[1]
    if args.conductor_dir is not None:
        conductor_dir = args.conductor_dir
        repo_root = args.root
    else:
        repo_root = args.root if args.root is not None else default_root
        conductor_dir = repo_root / "conductor"

    try:
        result = audit_conductor(
            conductor_dir,
            tracks_md_path=args.tracks_md,
            use_tracks_md=(not args.no_tracks_md) and (not args.render),
            require_tracks_md=(args.tracks_md is not None) and (not args.render),
            repo_root=repo_root,
        )

        if args.render:
            rendered = render_canonical_tracks_md(result)
            if args.write:
                target = args.output if args.output is not None else (
                    args.tracks_md if args.tracks_md is not None else (conductor_dir / "tracks.md")
                )
                validate_output_destination(
                    target,
                    mode="render",
                    conductor_dir=conductor_dir,
                    tracks_md_path=args.tracks_md,
                    result=result,
                    repo_root=repo_root,
                )
                _atomic_write_text(target, rendered)
                sys.stdout.write(rendered)
            else:
                if args.output is not None:
                    print("error: pass --write explicitly to write --render output to --output", file=sys.stderr)
                    return 2
                sys.stdout.write(rendered)
            return 0

        if args.format == "json":
            payload = json.dumps(result.to_dict(), indent=2, sort_keys=True) + "\n"
        else:
            payload = render_readiness_markdown(result)

        if args.output is not None:
            mode_name = "check" if args.check else "report"
            validate_output_destination(
                args.output,
                mode=mode_name,
                conductor_dir=conductor_dir,
                tracks_md_path=args.tracks_md,
                result=result,
                repo_root=repo_root,
            )
            _atomic_write_text(args.output, payload)
        else:
            sys.stdout.write(payload)

        if args.check:
            return 0 if result.ok else 2
        return 0 if result.metadata_ok else 2
    except ConductorSyncError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
