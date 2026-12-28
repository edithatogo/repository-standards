#!/usr/bin/env python3
"""Observe repository maintenance and prepare bounded, unexecuted agent handoffs."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import json
import os
import re
import selectors
import signal

# Fixed, read-only Git/GitHub commands; no shell or PR code.
import subprocess  # nosec B404
import sys
import tempfile
import time
import zipfile
import zlib
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from operator import itemgetter
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import quote

from _github_api import GitHubAPIError

STANDARDS_REPOSITORY = "edithatogo/repository-standards"
MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_CONFIG_BYTES = 65536
MAX_ENROLLMENT_BYTES = 16 * 1024 * 1024
MAX_ENROLLMENTS = 500
MAX_ARTIFACT_BYTES = 512 * 1024
MAX_PRS = 100
MAX_RUNS_PER_SUBJECT = 8
MAX_CURSOR_ARCHIVE_BYTES = 1024 * 1024
MAX_CURSOR_RUNS = 20
MAX_CURSOR_PROBES = 3
MAX_OBSERVATION_READS = 80
MAX_OBSERVATION_SECONDS = 420
WORKFLOW_PATH = ".github/workflows/repository-maintenance.yml"
OBSERVER_EVENTS = frozenset({"push", "schedule", "workflow_dispatch", "workflow_run"})
SHA = re.compile(r"[0-9a-f]{40}")
PR_FIELDS = (
    "number,isDraft,isCrossRepository,baseRefName,baseRefOid,headRefName,headRefOid,"
    "labels,reviewDecision,mergeable,mergeStateStatus,statusCheckRollup"
)
TASK_CLASSES = {
    "inspect_checks": "ci_failure_inspection",
    "inspect_conflict": "merge_conflict_inspection",
    "inspect_base_update": "base_update_inspection",
    "inspect_merge_candidate": "merge_candidate_inspection",
}


class ObservationError(ValueError):
    """A fixed diagnostic code, never provider text or subprocess output."""


class ReadBudget:
    """One outer budget includes cursor lookup, both intake passes and ref checks."""

    def __init__(self, get: Callable[..., Any], archive: Callable[[int], bytes]) -> None:
        self.provider = get
        self.archive_reader = archive
        self.requests = 0
        self.reserve = 0
        self.deadline = time.monotonic() + MAX_OBSERVATION_SECONDS
        self.exhausted: str | None = None

    def charge(self) -> None:
        if self.requests >= MAX_OBSERVATION_READS - self.reserve:
            self.exhausted = "observation_request_budget"
            raise ObservationError(self.exhausted)
        if time.monotonic() >= self.deadline:
            self.exhausted = "observation_time_budget"
            raise ObservationError(self.exhausted)
        self.requests += 1

    def get(self, path: str, **query: Any) -> Any:
        self.charge()
        return self.provider(path, **query)

    def archive(self, artifact_id: int) -> bytes:
        self.charge()
        return self.archive_reader(artifact_id)


def decode_json(raw: bytes, maximum: int = MAX_INPUT_BYTES) -> Any:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= maximum:
        raise ObservationError("input_size")

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ObservationError("duplicate_json_key")
            result[key] = value
        return result

    def constant(_: str) -> None:
        raise ObservationError("nonfinite_json")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ObservationError("invalid_json") from None


@dataclass(frozen=True)
class ObserverContext:
    """One immutable, centrally enrolled consumer; no process-wide target state."""

    repository: str
    repository_id: int
    default_branch: str
    standards_revision: str
    track: str
    max_prs_per_run: int
    max_repair_iterations: int
    preservation_directives: tuple[str, ...]

    @property
    def name(self) -> str:
        return self.repository.split("/", 1)[1]


def _bounded_text(value: Any, maximum: int) -> bool:
    return (isinstance(value, str) and 0 < len(value) <= maximum
            and all(32 <= ord(char) != 127 for char in value))


def validate_config(
    config: Any,
    enrollment: Any,
    *,
    repository: str,
    repository_id: int,
    default_branch: str,
    standards_revision: str,
) -> ObserverContext:
    """Bind inert consumer data to central policy and the native caller identity."""
    if not isinstance(config, dict) or not isinstance(enrollment, dict):
        raise ObservationError("configuration_shape")
    if (
        not isinstance(repository, str)
        or re.fullmatch(r"edithatogo/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", repository) is None
        or ".." in repository
        or type(repository_id) is not int
        or not 0 < repository_id < 2**63
        or not isinstance(default_branch, str)
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", default_branch) is None
        or ".." in default_branch
        or any(part in ("", ".") or part.endswith(".lock") for part in default_branch.split("/"))
        or not isinstance(standards_revision, str)
        or SHA.fullmatch(standards_revision) is None
        or standards_revision == "0" * 40
        or set(enrollment) != {
            "repository_id", "default_branch", "agent", "dependency_updates",
            "required_checks", "preservation_directives", "schedule", "wakeup_workflows",
        }
    ):
        raise ObservationError("configuration_identity_or_authority")
    expected = {
        "schema_version": 1,
        "repository": repository,
        **{key: value for key, value in enrollment.items() if key not in {"schedule", "wakeup_workflows"}},
        "standards": {"repository": STANDARDS_REPOSITORY, "revision": standards_revision},
    }
    encoded = encode(config)
    if len(encoded) > MAX_CONFIG_BYTES:
        raise ObservationError("configuration_size")
    # JSON equality preserves Boolean/integer distinctions lost by Python's ==.
    if encoded != encode(expected):
        raise ObservationError("configuration_enrollment_changed")
    agent = config.get("agent")
    directives = config.get("preservation_directives")
    checks = config.get("required_checks")
    updates = config.get("dependency_updates")
    if (
        type(config.get("schema_version")) is not int
        or config["schema_version"] != 1
        or type(config.get("repository_id")) is not int
        or config["repository_id"] != repository_id
        or config.get("default_branch") != default_branch
        or not isinstance(agent, dict)
        or set(agent) != {"mode", "track", "max_prs_per_run", "max_repair_iterations"}
        or agent.get("mode") != "handoff_only"
        or not isinstance(agent.get("track"), str)
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}", agent["track"]) is None
        or any(type(agent.get(field)) is not int or not 1 <= agent[field] <= 2
               for field in ("max_prs_per_run", "max_repair_iterations"))
        or not isinstance(directives, list)
        or not 1 <= len(directives) <= 16
        or any(not _bounded_text(item, 1000) for item in directives)
        or len(set(directives)) != len(directives)
        or not isinstance(checks, list)
        or not 1 <= len(checks) <= 50
        or any(not _bounded_text(item, 120) for item in checks)
        or len(set(checks)) != len(checks)
        or not isinstance(updates, dict)
        or set(updates) != {"owner", "preset", "automerge_scope", "native_required_checks"}
        or updates.get("owner") != "renovate"
        or updates.get("native_required_checks") is not True
        or not _bounded_text(updates.get("preset"), 200)
        or not _bounded_text(updates.get("automerge_scope"), 200)
    ):
        raise ObservationError("configuration_identity_or_authority")
    return ObserverContext(repository, repository_id, default_branch, standards_revision,
                           agent["track"], agent["max_prs_per_run"], agent["max_repair_iterations"],
                           tuple(directives))


def read_regular_json(root: Path, relative: str, maximum: int = MAX_CONFIG_BYTES) -> Any:
    """Read a bounded ordinary file without following a consumer-owned symlink."""
    path = root
    if root.is_symlink():
        raise ObservationError("configuration_path")
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise ObservationError("configuration_path")
    if not path.is_file():
        raise ObservationError("configuration_path")
    with path.open("rb") as stream:
        return decode_json(stream.read(maximum + 1), maximum)


def load_enrollments(root: Path) -> dict[str, Any]:
    """Bound the complete registry independently of one consumer's small config."""
    data = read_regular_json(root, "profiles/maintenance-observers.json", MAX_ENROLLMENT_BYTES)
    if (not isinstance(data, dict) or set(data) != {"schema_version", "consumers"}
            or type(data.get("schema_version")) is not int or data["schema_version"] != 1
            or not isinstance(data.get("consumers"), dict)
            or not 1 <= len(data["consumers"]) <= MAX_ENROLLMENTS):
        raise ObservationError("enrollment_shape")
    return data["consumers"]


def run_bounded(
    command: list[str],
    *,
    cwd: Path | None = None,
    maximum: int = MAX_INPUT_BYTES,
    timeout: float = 30,
) -> bytes:
    """Run fixed read commands without a shell, bounding time and captured stdout."""
    environment = {
        key: os.environ[key]
        for key in ("PATH", "SYSTEMROOT", "WINDIR", "SSL_CERT_FILE", "GH_TOKEN")
        if key in os.environ
    }
    environment.update(
        GH_HOST="github.com",
        GH_PROMPT_DISABLED="1",
        GH_NO_UPDATE_NOTIFIER="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_REPLACE_OBJECTS="1",
        LC_ALL="C",
    )
    process = None
    output = bytearray()
    deadline = time.monotonic() + timeout
    try:
        # Callers supply fixed read-only argv; captured output and time are bounded.
        process = subprocess.Popen(  # nosec B603
            command,
            cwd=cwd,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        if process.stdout is None:
            raise ObservationError("command_unavailable")
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                if time.monotonic() >= deadline:
                    raise ObservationError("command_timeout")
                for key, _ in selector.select(min(0.1, max(0, deadline - time.monotonic()))):
                    chunk = os.read(key.fileobj.fileno(), min(8192, maximum + 1 - len(output)))
                    if not chunk:
                        selector.unregister(key.fileobj)
                    output.extend(chunk)
                    if len(output) > maximum:
                        raise ObservationError("command_output_budget")
        if process.wait(timeout=max(0.001, deadline - time.monotonic())):
            raise ObservationError("command_unavailable")
    except subprocess.TimeoutExpired:
        raise ObservationError("command_timeout") from None
    except (OSError, subprocess.SubprocessError):
        raise ObservationError("command_unavailable") from None
    finally:
        if process is not None:
            if process.poll() is None:
                # The process may exit between poll and group termination.
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            if process.stdout is not None:
                process.stdout.close()
    return bytes(output)


def local_revision(root: Path) -> str:
    raw = run_bounded(["git", "rev-parse", "--verify", "HEAD"], cwd=root, maximum=128)
    revision = raw.decode("ascii", errors="replace").strip()
    if SHA.fullmatch(revision) is None:
        raise ObservationError("checkout_revision")
    return revision


def load_standards(root: Path, expected_revision: str) -> tuple[ModuleType, ModuleType]:
    root = root.resolve()
    if local_revision(root) != expected_revision:
        raise ObservationError("standards_revision_changed")
    dirty = run_bounded(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=root)
    if dirty:
        raise ObservationError("standards_checkout_changed")
    scripts = root / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        names = (
            "pr_integration_plan",
            "public_ci_failure_intake",
            "maintenance_ci_recovery",
            "merge_conflict_controller",
            "merge_conflict_github",
            "_github_api",
        )
        modules = [importlib.import_module(name) for name in names]
        if any(
            Path(module.__file__ or "").resolve() != scripts / (name + ".py")
            for name, module in zip(names, modules, strict=True)
        ):
            raise ObservationError("standards_import_origin")
    except ImportError:
        raise ObservationError("standards_import_unavailable") from None
    finally:
        sys.path.remove(str(scripts))
    return modules[0], modules[1]


def read_inventory(config: ObserverContext) -> bytes:
    return run_bounded(
        [
            "gh",
            "pr",
            "list",
            "--repo",
            config.repository,
            "--state",
            "open",
            "--limit",
            "101",
            "--json",
            PR_FIELDS,
        ]
    )


def read_cursor_archive(config: ObserverContext, artifact_id: int) -> bytes:
    if type(artifact_id) is not int or not 0 < artifact_id < 2**63:
        raise ObservationError("cursor_artifact_identity")
    return run_bounded(
        [
            "gh",
            "api",
            "--method",
            "GET",
            f"/repos/{config.repository}/actions/artifacts/{artifact_id}/zip",
        ],
        maximum=MAX_CURSOR_ARCHIVE_BYTES,
        timeout=20,
    )


def cursor_packet(raw: bytes, config: ObserverContext) -> dict[str, Any]:
    """Read two bounded JSON files in memory; never extract or execute an artifact."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_CURSOR_ARCHIVE_BYTES:
        raise ObservationError("cursor_archive_size")
    names = {"maintenance-receipt.json", "agent-work-queue.json"}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            if (
                len(members) != 2
                or {item.filename for item in members} != names
                or any(
                    item.is_dir()
                    or item.flag_bits & 1
                    or item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or not 0 < item.file_size <= MAX_ARTIFACT_BYTES
                    for item in members
                )
            ):
                raise ObservationError("cursor_archive_members")
            payloads = {}
            for name in names:
                with archive.open(name) as stream:
                    payloads[name] = stream.read(MAX_ARTIFACT_BYTES + 1)
            receipt = decode_json(payloads["maintenance-receipt.json"], MAX_ARTIFACT_BYTES)
            queue = decode_json(payloads["agent-work-queue.json"], MAX_ARTIFACT_BYTES)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error, EOFError):
        raise ObservationError("cursor_archive_invalid") from None
    if (
        not isinstance(receipt, dict)
        or not isinstance(queue, dict)
        or type(receipt.get("schema_version")) is not int
        or receipt["schema_version"] != 1
        or receipt.get("repository") != config.repository
        or type(receipt.get("repository_id")) is not int
        or receipt["repository_id"] != config.repository_id
        or receipt.get("mode") != "observe_only"
        or receipt.get("standards_revision") != config.standards_revision
        or not isinstance(receipt.get("source_revision"), str)
        or SHA.fullmatch(receipt["source_revision"]) is None
        or any(receipt.get(key) != value for key, value in authority().items())
        or queue.get("receipt_sha256")
        != hashlib.sha256(payloads["maintenance-receipt.json"]).hexdigest()
    ):
        raise ObservationError("cursor_packet_identity")
    cursor = receipt.get("pr_position_cursor")
    if (
        not isinstance(cursor, dict)
        or set(cursor) != {"schema_version", "mode", "last_attempted_pr", "cycle_ceiling_pr"}
        or type(cursor["schema_version"]) is not int
        or cursor["schema_version"] != 2
        or cursor["mode"] != "scheduling_only"
    ):
        raise ObservationError("cursor_packet_position")
    position, ceiling = cursor["last_attempted_pr"], cursor["cycle_ceiling_pr"]
    if (position is None and ceiling is not None) or (
        position is not None
        and (
            any(type(value) is not int or not 0 < value < 2**63 for value in (position, ceiling))
            or position > ceiling
        )
    ):
        raise ObservationError("cursor_packet_position")
    return {"position": position, "ceiling": ceiling, "source_revision": receipt["source_revision"]}


def restore_position(
    get: Callable[..., Any],
    archive_reader: Callable[[int], bytes],
    config: ObserverContext,
    source_revision: str,
    *,
    scheduling: dict[str, Any] | None = None,
) -> tuple[int | None, int | None, str]:
    """Restore scheduling position from this workflow's own trusted default-branch runs only."""
    root = "/repos/" + config.repository
    state, probes = "missing", 0
    stage = "runs"
    try:
        response = get(
            root + "/actions/workflows/repository-maintenance.yml/runs",
            branch=config.default_branch,
            status="completed",
            per_page=MAX_CURSOR_RUNS,
            page=1,
        )
        runs = response.get("workflow_runs") if isinstance(response, dict) else None
        if not isinstance(runs, list) or len(runs) > MAX_CURSOR_RUNS:
            raise ObservationError("cursor_run_inventory")
        for run in runs:
            stage = "runs"
            if not isinstance(run, dict) or any(
                type(run.get(field)) is not int or not 0 < run[field] < 2**63
                for field in ("id", "run_attempt")
            ):
                continue
            if (
                run.get("path") != WORKFLOW_PATH
                or run.get("head_branch") != config.default_branch
                or run.get("event") not in OBSERVER_EVENTS
                or run.get("status") != "completed"
                or run.get("conclusion") != "success"
                or not isinstance(run.get("head_sha"), str)
                or SHA.fullmatch(run["head_sha"]) is None
                or any(
                    not isinstance(run.get(field), dict) or run[field].get("id") != config.repository_id
                    for field in ("repository", "head_repository")
                )
            ):
                continue
            if probes >= MAX_CURSOR_PROBES:
                break
            probes += 1
            stage = "artifacts"
            artifacts = get(root + f"/actions/runs/{run['id']}/artifacts", per_page=100, page=1)
            entries = artifacts.get("artifacts") if isinstance(artifacts, dict) else None
            if (
                not isinstance(entries, list)
                or len(entries) > 100
                or type(artifacts.get("total_count")) is not int
                or artifacts["total_count"] != len(entries)
            ):
                state = "invalid"
                continue
            expected_name = f"repository-maintenance-{run['id']}-{run['run_attempt']}"
            matches = [
                item
                for item in entries
                if isinstance(item, dict) and item.get("name") == expected_name
            ]
            if not matches:
                continue
            if len(matches) != 1:
                state = "invalid"
                continue
            artifact = matches[0]
            if (
                type(artifact.get("id")) is not int
                or not 0 < artifact["id"] < 2**63
                or artifact.get("expired") is not False
                or type(artifact.get("size_in_bytes")) is not int
                or not 0 < artifact["size_in_bytes"] <= MAX_CURSOR_ARCHIVE_BYTES
            ):
                state = "invalid"
                continue
            stage = "download"
            raw = archive_reader(artifact["id"])
            try:
                packet = cursor_packet(raw, config)
            except (OSError, ValueError, KeyError, TypeError):
                state = "invalid"
                continue
            # The observer checks out the fresh default branch, which can advance after the event.
            # Bind the saved source to its ancestry, not to a possibly older event SHA.
            if packet["source_revision"] != source_revision:
                stage = "comparison"
                comparison = get(
                    root + f"/compare/{packet['source_revision']}...{source_revision}", per_page=1
                )
                if (
                    not isinstance(comparison, dict)
                    or comparison.get("status") != "ahead"
                    or comparison.get("behind_by") != 0
                    or not isinstance(comparison.get("base_commit"), dict)
                    or comparison["base_commit"].get("sha") != packet["source_revision"]
                    or not isinstance(comparison.get("merge_base_commit"), dict)
                    or comparison["merge_base_commit"].get("sha") != packet["source_revision"]
                ):
                    state = "invalid"
                    continue
            if packet["position"] is not None:
                return packet["position"], packet["ceiling"], "restored"
    except (GitHubAPIError, OSError, ValueError, KeyError, TypeError) as error:
        status = None
        if isinstance(error, GitHubAPIError):
            status = error.status
        elif isinstance(error, OSError):
            status = getattr(error, "code", None)
        # Only the initial workflow lookup may be absent on first deployment.
        if stage == "runs" and type(status) is int and status == 404:
            return None, None, "missing"
        if scheduling is not None:
            failure: dict[str, Any] = {"stage": stage}
            if type(status) is int and 400 <= status <= 599:
                failure["http_status"] = status
            scheduling["cursor_failure"] = failure
        return None, None, "unavailable"
    return None, None, state


def authority() -> dict[str, Any]:
    return {
        "write_authorized": False,
        "rerun_authorized": False,
        "merge_authorized": False,
        "inference_authorized": False,
        "agent_execution_status": "not_executed",
        "repair_verified": False,
        "all_checks_green_verified": False,
    }


def base_receipt(config: ObserverContext | None, source_revision: str | None) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "mode": "observe_only",
        "repository": config.repository if config else None,
        "repository_id": config.repository_id if config else None,
        "source_revision": source_revision,
        "standards_revision": config.standards_revision if config else None,
        "observed_at": datetime.now(UTC).isoformat(),
        **authority(),
        "state": "held",
        "holds": [],
        "snapshot_complete": False,
        "applicable_checks_complete": False,
        "pr_inventory": {
            "state": "unobservable",
            "complete": False,
            "count": None,
            "maximum": MAX_PRS,
        },
        "ci_inventory_complete": False,
        "pull_requests": [],
        "default_branch_diagnostics": [],
        "pr_position_cursor": {
            "schema_version": 2,
            "mode": "scheduling_only",
            "last_attempted_pr": None,
            "cycle_ceiling_pr": None,
        },
        "scheduling": {
            "cursor_state": "unavailable",
            "selected_pr": None,
            "intake_passes": 0,
            "hint_origin": "none",
            "ci_evidence_reused": False,
            "api_reads": 0,
        },
    }


def queue_document(
    config: ObserverContext | None, receipt: dict[str, Any], tasks: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "mode": "handoff_only",
        "repository": config.repository if config else None,
        "repository_id": config.repository_id if config else None,
        "source_revision": receipt["source_revision"],
        "standards_revision": config.standards_revision if config else None,
        "receipt_sha256": hashlib.sha256(encode(receipt)).hexdigest(),
        **authority(),
        "track": config.track if config else None,
        "maximum_tasks": config.max_prs_per_run if config else 0,
        "max_repair_iterations": config.max_repair_iterations if config else 0,
        "preservation_directives": list(config.preservation_directives) if config else [],
        "tasks": tasks,
    }


def live_identity(get: Callable[..., Any], source_revision: str, config: ObserverContext) -> None:
    metadata = get("/repos/" + config.repository)
    if (
        not isinstance(metadata, dict)
        or type(metadata.get("id")) is not int
        or metadata["id"] != config.repository_id
        or metadata.get("full_name") != config.repository
        or metadata.get("default_branch") != config.default_branch
        or metadata.get("private") is not False
        or metadata.get("visibility") != "public"
        or any(metadata.get(key) is not False for key in ("archived", "disabled", "fork"))
    ):
        raise ObservationError("repository_identity_changed")
    branch = get("/repos/" + config.repository + "/git/ref/heads/" + quote(config.default_branch, safe=""))
    if (
        not isinstance(branch, dict)
        or branch.get("ref") != "refs/heads/" + config.default_branch
        or not isinstance(branch.get("object"), dict)
        or branch["object"].get("type") != "commit"
        or branch["object"].get("sha") != source_revision
    ):
        raise ObservationError("default_branch_revision_changed")


def run_diagnostics(subject: dict[str, Any], intake: ModuleType) -> list[dict[str, Any]]:
    diagnostics = []
    for run in subject.get("runs", [])[:MAX_RUNS_PER_SUBJECT]:
        if not isinstance(run, dict) or any(
            type(run.get(key)) is not int or not 0 < run[key] < 2**63
            for key in ("workflow_id", "run_id", "attempt")
        ):
            continue
        diagnostics.append(
            {
                "workflow_id": run["workflow_id"],
                "run_id": run["run_id"],
                "attempt": run["attempt"],
                "conclusion": run.get("conclusion")
                if run.get("conclusion") in intake.CONCLUSIONS
                else "unknown",
                "status": run.get("status") if run.get("status") in intake.STATUSES else "unknown",
                "diagnosis": run.get("diagnosis")
                if run.get("diagnosis")
                in {
                    "job_identity_mismatch",
                    "no_job_detail",
                    "test_step_failed",
                    "other_step_failed",
                    "startup_or_provider_hold",
                    "job_detail_incomplete",
                    "job_detail_budget",
                    "run_state_unobservable",
                }
                else "unclassified",
            }
        )
    return diagnostics


def ci_binding(row: dict[str, Any], subjects: list[Any]) -> tuple[str, dict[str, Any] | None]:
    matches = [
        item
        for item in subjects
        if isinstance(item, dict)
        and item.get("kind") == "pr"
        and item.get("number") == row["number"]
    ]
    if len(matches) != 1:
        return "unobserved", None
    subject = matches[0]
    if subject.get("head_sha") != row["head_sha"] or subject.get("base_sha") != row["base_sha"]:
        return "revision_changed", None
    if subject.get("refs_stable") is not True or subject.get("historical_only") is not False:
        return "refs_unverified", None
    if (
        not isinstance(subject.get("run_coverage"), dict)
        or subject["run_coverage"].get("complete") is not True
    ):
        return "run_coverage_incomplete", None
    if subject.get("state") == "no_exact_run_seen" or not subject.get("runs"):
        return "no_exact_run_seen", subject
    if subject.get("state") != "exact_runs_observed":
        return "unobserved", None
    return "exact_runs_observed", subject


def valid_intake(ci: Any, config: ObserverContext) -> bool:
    return (
        isinstance(ci, dict)
        and ci.get("state") == "observed"
        and ci.get("repository") == config.repository
        and type(ci.get("repository_id")) is int
        and ci["repository_id"] == config.repository_id
        and all(
            ci.get(key) is False
            for key in (
                "write_authorized",
                "rerun_authorized",
                "merge_authorized",
                "repair_verified",
                "all_checks_green_verified",
                "continuation_write_authorized",
            )
        )
        and isinstance(ci.get("subjects"), list)
    )


def selected_subject(ci: dict[str, Any], number: int | None) -> dict[str, Any] | None:
    rows = [
        row
        for row in ci.get("subjects", [])
        if isinstance(row, dict) and row.get("kind") == "pr" and row.get("number") == number
    ]
    return rows[0] if len(rows) == 1 else None


def subject_attempted(subject: dict[str, Any] | None) -> bool:
    return subject is not None and subject.get("state") in {
        "held_refs",
        "exact_runs_observed",
        "no_exact_run_seen",
        "held_run_coverage",
    }


def focus_hint(ci: dict[str, Any], number: int, intake: ModuleType, config: ObserverContext) -> dict[str, Any] | None:
    """Construct a fresh scheduling hint, never a claimed collector publication."""
    if ci.get("enumeration_complete") is not True or selected_subject(ci, number) is None:
        return None
    try:
        proposal = intake.validate_continuation(ci.get("continuation_proposal"))
        identity = intake.checkpoint_identity()
        if any(proposal[key] != value for key, value in identity.items()):
            return None
        if (
            len(proposal["repositories"]) != 1
            or proposal["repositories"][0]["repository_id"] != config.repository_id
            or proposal["repositories"][0]["repository"] != config.repository
        ):
            return None
        eligible = [
            row
            for row in ci["subjects"]
            if isinstance(row, dict)
            and row.get("kind") == "pr"
            and row.get("state") != "held_pr"
            and type(row.get("number")) is int
            and row["number"] < number
        ]
        if eligible:
            predecessor = max(eligible, key=itemgetter("number"))
        else:
            predecessors = [
                row
                for row in ci["subjects"]
                if isinstance(row, dict)
                and row.get("kind") == "branch"
                and row.get("ref") == config.default_branch
            ]
            if len(predecessors) != 1:
                return None
            predecessor = predecessors[0]
        hint = json.loads(json.dumps(proposal))
        hint["repositories"][0]["last_subject"] = intake.checkpoint_subject(predecessor)
        # The central reader explicitly accepts position hints without provenance.
        # It rechecks the live cursor and every inspected head/base; old CI is never supplied.
        return intake.validate_continuation(hint)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def collect(
    config: ObserverContext,
    source_revision: str,
    planner: ModuleType,
    intake: ModuleType,
    get: Callable[..., Any],
    inventory_reader: Callable[[], bytes] | None = None,
    archive_reader: Callable[[int], bytes] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Use central policies; this adapter only binds and sanitizes their observations."""
    if not isinstance(config, ObserverContext):
        raise ObservationError("configuration_context")
    if SHA.fullmatch(source_revision) is None:
        raise ObservationError("checkout_revision")
    inventory_reader = inventory_reader or (lambda: read_inventory(config))
    archive_reader = archive_reader or (lambda artifact_id: read_cursor_archive(config, artifact_id))
    budget = ReadBudget(get, archive_reader)
    get = budget.get
    receipt = base_receipt(config, source_revision)
    live_identity(get, source_revision, config)
    raw = inventory_reader()
    inventory = decode_json(raw)
    if not isinstance(inventory, list) or len(inventory) > MAX_PRS + 1:
        raise ObservationError("pr_inventory_shape")
    if len(inventory) == MAX_PRS + 1:
        receipt["pr_inventory"].update(state="capped", count=MAX_PRS + 1)
        receipt["holds"].append("pr_inventory_overflow")
        return receipt, queue_document(config, receipt, [])
    # The source parser remains authoritative; never silently truncate 101 rows to 100.
    try:
        plan = planner.plan(planner.load_observations(raw), config.default_branch)
    except (ValueError, KeyError, TypeError):
        raise ObservationError("pr_observation_invalid") from None
    if plan.get("mode") != "plan_only" or plan.get("write_authorized") is not False:
        raise ObservationError("planner_authority_changed")
    receipt["pr_inventory"].update(state="complete", complete=True, count=len(inventory))
    # Reserve final source-ref checks even when lookup or central diagnostics reach a cap.
    budget.reserve = 2
    # With no open PRs there is no scheduling decision or position to advance.
    # Continue collecting live CI and checking the source even on an empty cycle.
    if not inventory and not plan["pull_requests"]:
        position, ceiling, cursor_state = None, None, "not_needed"
    else:
        position, ceiling, cursor_state = restore_position(
            get, budget.archive, config, source_revision, scheduling=receipt["scheduling"]
        )
    receipt["pr_position_cursor"].update(last_attempted_pr=position, cycle_ceiling_pr=ceiling)
    receipt["scheduling"]["cursor_state"] = cursor_state
    if cursor_state == "unavailable":
        receipt["holds"].append("pr_position_cursor_unavailable")
    candidates = sorted(
        row["number"] for row in plan["pull_requests"] if row["disposition"] in TASK_CLASSES
    )
    remaining = [
        number
        for number in candidates
        if position is not None and ceiling is not None and position < number <= ceiling
    ]
    # Freeze this cycle's upper boundary so a stream of newer PRs cannot postpone
    # returning to older ones. Refresh the ceiling only when the finite cycle wraps.
    selected = remaining[0] if remaining else candidates[0] if candidates else None
    next_ceiling = ceiling if remaining or not candidates else candidates[-1]
    receipt["scheduling"]["selected_pr"] = selected
    checkpoint_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        receipt["scheduling"]["intake_passes"] = 1
        ci = intake.inspect(get, config.name, checkpoint_at=checkpoint_at)
        if (
            selected is not None
            and budget.exhausted is None
            and valid_intake(ci, config)
            and not subject_attempted(selected_subject(ci, selected))
        ):
            hint = focus_hint(ci, selected, intake, config)
            if hint is not None:
                receipt["scheduling"].update(
                    intake_passes=2, hint_origin="fresh_inventory_scheduling_only"
                )
                # Replace all earlier CI observations, rather than carrying acceptance across passes.
                ci = intake.inspect(
                    get, config.name, continuation=hint, checkpoint_at=checkpoint_at
                )
    except (GitHubAPIError, OSError, ValueError, KeyError, TypeError, AttributeError):
        ci = {}
    if budget.exhausted is not None:
        # Central catches provider errors as held refs, even when this outer budget
        # prevented the call. Such a held state cannot prove a subject was attempted.
        receipt["holds"].append(budget.exhausted)
        ci = {}
    if not valid_intake(ci, config):
        receipt["holds"].append("ci_observation_unavailable")
        ci = {"subjects": [], "enumeration_complete": False}
    elif selected is not None and subject_attempted(selected_subject(ci, selected)):
        # Numeric scheduling progress survives ref changes; no previous CI evidence is accepted.
        receipt["pr_position_cursor"].update(
            last_attempted_pr=selected, cycle_ceiling_pr=next_ceiling
        )
    receipt["ci_inventory_complete"] = ci.get("enumeration_complete") is True
    if not receipt["ci_inventory_complete"]:
        receipt["holds"].append("ci_inventory_incomplete")
    tasks = []
    for row in plan["pull_requests"]:
        binding, subject = ci_binding(row, ci["subjects"])
        observation = {
            "number": row["number"],
            "head_sha": row["head_sha"],
            "base_sha": row["base_sha"],
            "disposition": row["disposition"],
            "ci_binding": binding,
            "diagnostics": run_diagnostics(subject, intake) if subject else [],
            "applicable_checks_complete": False,
        }
        receipt["pull_requests"].append(observation)
        if (
            row["disposition"] not in TASK_CLASSES
            or subject is None
            or not receipt["ci_inventory_complete"]
        ):
            continue
        task_class = (
            "ci_coverage_inspection"
            if binding == "no_exact_run_seen"
            else TASK_CLASSES[row["disposition"]]
        )
        task = {
            "repository": config.repository if config else None,
            "repository_id": config.repository_id if config else None,
            "source_revision": source_revision,
            "standards_revision": config.standards_revision,
            "number": row["number"],
            "head_sha": row["head_sha"],
            "base_sha": row["base_sha"],
            "disposition": row["disposition"],
            "task_class": task_class,
            "ci_binding": binding,
            **authority(),
        }
        task["task_id"] = hashlib.sha256(encode(task)).hexdigest()
        tasks.append(task)
    for subject in ci["subjects"]:
        if (
            isinstance(subject, dict)
            and subject.get("kind") == "branch"
            and subject.get("ref") == config.default_branch
            and subject.get("head_sha") == source_revision
            and subject.get("refs_stable") is True
            and subject.get("historical_only") is False
        ):
            receipt["default_branch_diagnostics"] = run_diagnostics(subject, intake)
            break
    # A changed default branch invalidates this collector's trusted source binding.
    budget.reserve = 0
    live_identity(get, source_revision, config)
    receipt["scheduling"]["api_reads"] = budget.requests
    receipt["state"] = "held" if receipt["holds"] else "observed"
    priorities = {
        name: index for index, name in enumerate(("ci_coverage_inspection", *TASK_CLASSES.values()))
    }
    tasks.sort(
        key=lambda task: (
            task["number"] != selected,
            priorities[task["task_class"]],
            task["number"],
        )
    )
    if cursor_state == "unavailable":
        tasks = []
    return receipt, queue_document(config, receipt, tasks[: config.max_prs_per_run])


def encode(value: Any) -> bytes:
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    if len(raw) > MAX_ARTIFACT_BYTES:
        raise ObservationError("artifact_budget")
    return raw


def write_artifacts(directory: Path, receipt: dict[str, Any], queue: dict[str, Any]) -> None:
    payloads = [
        ("maintenance-receipt.json", encode(receipt)),
        ("agent-work-queue.json", encode(queue)),
    ]
    directory.mkdir(parents=True, exist_ok=True)
    for name, raw in payloads:
        with tempfile.NamedTemporaryFile(
            dir=directory, prefix=".maintenance-", delete=False
        ) as output:
            staging = Path(output.name)
            output.write(raw)
        try:
            staging.replace(directory / name)
        finally:
            staging.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consumer-root", type=Path, required=True)
    parser.add_argument("--standards-root", type=Path, required=True)
    parser.add_argument("--standards-revision", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--repository-id", type=int, required=True)
    parser.add_argument("--default-branch", required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/repository-maintenance"))
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args(argv)
    root = args.consumer_root
    config = None
    source_revision = None
    try:
        # The shared workflow binds this source to its own immutable workflow SHA.
        # Consumer content is inert configuration and Git metadata, never imports.
        if Path(__file__).resolve().parents[1] != args.standards_root.resolve():
            raise ObservationError("standards_executable_origin")
        planner, intake = load_standards(args.standards_root, args.standards_revision)
        enrollment = load_enrollments(args.standards_root).get(args.repository)
        raw = read_regular_json(root, ".github/repository-maintenance.json")
        config = validate_config(raw, enrollment, repository=args.repository,
                                 repository_id=args.repository_id,
                                 default_branch=args.default_branch,
                                 standards_revision=args.standards_revision)
        source_revision = local_revision(root)
        if args.validate_only:
            print("MAINTENANCE_CONFIGURATION_OK")
            return 0
        if run_bounded(
            ["git", "status", "--porcelain", "--untracked-files=all", "--",
             ".github/repository-maintenance.json", WORKFLOW_PATH], cwd=root,
        ):
            raise ObservationError("consumer_source_changed")
        receipt, queue = collect(config, source_revision, planner, intake, intake.get_public)
        code = 0
    except (GitHubAPIError, OSError, ValueError, KeyError, TypeError) as error:
        # Keep provider and subprocess prose out of logs and public artifacts.
        print("Repository maintenance observation unavailable; no action was authorized.")
        receipt = base_receipt(config, source_revision)
        receipt["holds"] = [str(error) if isinstance(error, ObservationError) else "observation_unavailable"]
        queue = queue_document(config, receipt, [])
        code = 1
    write_artifacts(args.output_dir, receipt, queue)
    print(f"Repository maintenance: {receipt['state']}; {len(queue['tasks'])} unexecuted handoffs.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
