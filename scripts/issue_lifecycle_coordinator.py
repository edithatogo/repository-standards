#!/usr/bin/env python3
"""Continue one privately enrolled native issue without adding a PR publisher."""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat

import conductor_cycle as cycle
import issue_lifecycle as lifecycle
import issue_lifecycle_cycle as bridge
import issue_lifecycle_github as github
import maintenance_completion as completion
import remediation_ledger as ledger


ROOT = Path(__file__).resolve().parents[1]
CONFIG_FIELDS = {
    "schema_version", "repository", "repository_id", "issue_number", "claimant",
    "candidate_root", "database", "cycle_state", "work_item", "candidate_pr",
}


class CoordinatorError(ValueError):
    """Fixed diagnostic which never includes private configuration or exceptions."""


def _require(condition, reason):
    if not condition:
        raise CoordinatorError(reason)


def _absolute(value):
    _require(type(value) is str and 0 < len(value) <= 4096
             and not any(char in value for char in "\0\r\n"), "invalid_persistent_path")
    path = Path(value)
    _require(path.is_absolute() and ".." not in path.parts and str(path) == value,
             "invalid_persistent_path")
    for entry in (path, *path.parents):
        _require(not entry.is_symlink(), "linked_persistent_path")
    return path


def _private(path, *, directory=False):
    details = path.lstat()
    _require(details.st_uid == os.geteuid() and not details.st_mode & 0o077
             and (stat.S_ISDIR(details.st_mode) if directory else
                  stat.S_ISREG(details.st_mode) and details.st_nlink == 1),
             "private_coordinator_storage_required")


def _overlap(first, second):
    return first.is_relative_to(second) or second.is_relative_to(first)


def load_configuration(config_path, root=ROOT):
    """Read one private enrollment; validate identities and paths before writes."""
    _require(os.name == "posix", "qualified_posix_host_required")
    root = _absolute(str(root))
    config_path = _absolute(str(config_path))
    _require(root.is_dir() and config_path.parent.is_dir(), "persistent_directory_required")
    private = config_path.parent
    _private(private, directory=True)
    _private(config_path)
    config = lifecycle.load_json(config_path, limit=32768)
    _require(type(config) is dict and set(config) == CONFIG_FIELDS
             and type(config["schema_version"]) is int and config["schema_version"] == 1
             and config["repository"] == completion.REPO
             and type(config["repository_id"]) is int and config["repository_id"] == completion.REPO_ID
             and lifecycle.positive(config["issue_number"])
             and type(config["claimant"]) is str
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}", config["claimant"])
             and (config["candidate_pr"] is None or lifecycle.positive(config["candidate_pr"])),
             "invalid_issue_enrollment")
    paths = {key: _absolute(config[key]) for key in ("candidate_root", "database", "cycle_state", "work_item")}
    candidate = paths["candidate_root"]
    _require(candidate.is_dir() and not _overlap(root, candidate)
             and not _overlap(private, root) and not _overlap(private, candidate),
             "source_and_state_must_be_separate")
    for key in ("database", "cycle_state", "work_item"):
        path = paths[key]
        _require(path != private and path.is_relative_to(private) and path.parent.is_dir(),
                 "state_outside_private_root")
        for parent in (path.parent, *path.parent.parents):
            if parent.is_relative_to(private):
                _private(parent, directory=True)
        if path.exists():
            _private(path, directory=key == "cycle_state")
    _private(paths["work_item"])
    excluded = {paths["database"], *(paths["database"].with_name(paths["database"].name + suffix)
                                     for suffix in ("-journal", "-wal", "-shm"))}
    _require(paths["work_item"] != config_path and config_path not in excluded
             and paths["work_item"] not in excluded
             and all(not _overlap(paths["cycle_state"], path)
                     for path in (config_path, paths["work_item"], *excluded)), "state_paths_overlap")
    for sidecar in excluded - {paths["database"]}:
        if sidecar.exists() or sidecar.is_symlink():
            _private(sidecar)
    policy_path = cycle._path(root, lifecycle.POLICY_PATH)
    policy = lifecycle.validate_policy(lifecycle.load_json(policy_path))
    _require(policy["repository"] == config["repository"]
             and policy["repository_id"] == config["repository_id"], "policy_repository_mismatch")
    _require(Path(cycle._git(root, "rev-parse", "--show-toplevel")).resolve() == root
             and policy_path.read_bytes() == cycle._git(
                 root, "cat-file", "blob", "HEAD:" + lifecycle.POLICY_PATH, raw=True),
             "committed_policy_required")
    item = lifecycle.validate_work_item(lifecycle.load_json(paths["work_item"], limit=128 * 1024), policy)
    _require(item["schema_version"] == 2
             and all(item[key] == config[key] for key in ("repository", "repository_id", "issue_number")),
             "native_issue_enrollment_required")
    branch, _, common = cycle._identity(candidate, config["repository"])
    tooling_common = Path(cycle._git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    _require(branch == item["execution"]["branch"]
             and not _overlap(private, common) and not _overlap(private, tooling_common),
             "candidate_or_storage_identity_mismatch")
    native = cycle.load_config(candidate, item["execution"]["config_path"])
    _require(cycle._digest(native) == item["execution"]["config_digest"], "cycle_configuration_changed")
    return config, item, policy


def _now(clock):
    value = (clock() if callable(clock) else clock) if clock is not None else (
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    _require(lifecycle.utc(value), "invalid_coordinator_time")
    return value


def _record(config, item, policy, record):
    _require(type(record) is dict and record.get("work_item") == item
             and record.get("claimant") == config["claimant"]
             and record.get("max_attempts") == policy["max_attempts"]
             and all(record.get(key) == item[key] for key in
                     ("repository_id", "issue_id", "issue_number", "issue_digest", "source_sha", "policy_digest")),
             "enrollment_claim_mismatch")
    bound_pr = (record.get("receipt") or {}).get("pr")
    _require(bound_pr is None or config["candidate_pr"] in (None, bound_pr), "enrolled_candidate_changed")
    return record


def _summary(report, record, outcome, reason):
    result = {**report, "outcome": outcome, "reason": reason}
    if type(record) is dict:
        result.update(state=record["state"], attempts=record["attempts"],
                      retired=record["retired_at"] is not None)
        number = (record.get("receipt") or {}).get("pr")
        if lifecycle.positive(number):
            result["candidate_pr"] = number
    return result


def _admit_execution(config, item, policy, max_cycle_seconds):
    """Check a new execution's host budget before reserving or charging work."""
    _require(policy["execution_enabled"], "execution_disabled")
    if max_cycle_seconds is not None:
        native = cycle.load_config(Path(config["candidate_root"]), item["execution"]["config_path"])
        _require(cycle._digest(native) == item["execution"]["config_digest"], "cycle_configuration_changed")
        _require(native["limits"]["max_seconds"] <= max_cycle_seconds, "cycle_exceeds_host_budget")


def coordinate(config_path, *, root=ROOT, expected_issue=None, forbidden_roots=(),
               max_cycle_seconds=None, get=None, patch=None, now=None, adapter=None, check_runner=None):
    """Perform bounded state-directed continuation; never publish or replay work."""
    report = {"schema_version": 1, "outcome": "held", "reason": "coordinator_unavailable",
              "repository_id": None, "issue_id": None, "issue_number": None, "state": None,
              "attempts": 0, "candidate_pr": None, "execution_attempted": False,
              "closure_request_attempted": False, "completion_verified": False, "retired": False}
    record, config, item = None, None, None
    try:
        _require(max_cycle_seconds is None or lifecycle.positive(max_cycle_seconds), "invalid_cycle_time_budget")
        config, item, policy = load_configuration(config_path, root)
        _require(expected_issue is None or lifecycle.positive(expected_issue)
                 and expected_issue == config["issue_number"], "selected_issue_mismatch")
        _require(type(forbidden_roots) in (tuple, list), "invalid_host_storage_boundary")
        for value in forbidden_roots:
            ephemeral = _absolute(str(value))
            _require(not Path(config["candidate_root"]).is_relative_to(ephemeral)
                     and not Path(config_path).parent.is_relative_to(ephemeral), "ephemeral_coordinator_storage")
        report.update(**{key: item[key] for key in ("repository_id", "issue_id", "issue_number")},
                      candidate_pr=config["candidate_pr"])
        _now(now)
        _require(get is None and patch is None or callable(get) and callable(patch), "invalid_coordinator_transport")
        api = None
        native_transport = get is None
        if native_transport:
            from merge_conflict_github import API
            def transport(method, path, payload=None):
                nonlocal api
                if api is None:
                    api = API(os.environ.get("GH_TOKEN", ""))
                return api.request(method, path, payload)
            def get(path):
                return transport("GET", path)
            def patch(path, payload):
                return transport("PATCH", path, payload)
        def reset_reads():
            nonlocal api
            if native_transport:
                api = None
        def observe():
            # A long native cycle does not reuse an expired transport deadline.
            reset_reads()
            return github.observe_issue(get, policy, config["issue_number"])
        snapshot = observe()
        _require(snapshot["issue_id"] == item["issue_id"], "enrolled_issue_identity_changed")
        _require(completion.current(get, lifecycle.git_source(root)), "current_main_required")
        found = ledger.get_issue(config["database"], repository_id=item["repository_id"], issue_id=item["issue_id"])
        _require(found["outcome"] in ("found", "not_found"), "issue_ledger_unavailable")
        if found["outcome"] == "not_found":
            _admit_execution(config, item, policy, max_cycle_seconds)
            _require(lifecycle.same_version(item["snapshot"], snapshot), "enrolled_issue_changed")
            original = {key: deepcopy(value) for key, value in item.items() if key != "execution"}
            original["schema_version"] = 1
            _require(bridge.prepare_cycle(config["candidate_root"], original, policy,
                                          item["execution"]["config_path"]) == item, "prepared_cycle_changed")
            _require(not github.conflicting_candidates(get, policy, item), "existing_candidate_requires_reuse")
            reserved = lifecycle.claim(config["database"], item, policy, claimant=config["claimant"], now=_now(now))
            _require(reserved["outcome"] == "reserved", "issue_reservation_unavailable")
            record = reserved["record"]
        else:
            record = found["record"]
        _record(config, item, policy, record)
        if record["retired_at"] is not None and record["state"] != "closed":
            return _summary(report, record, "held", "enrollment_retired")
        if record["state"] == "held":
            return _summary(report, record, "held", "enrolled_claim_held")
        arguments = dict(observe=observe,
                         candidate_conflicts=lambda selected: github.conflicting_candidates(get, policy, selected),
                         now=lambda: _now(now))
        if record["state"] == "ready":
            _admit_execution(config, item, policy, max_cycle_seconds)
            report["execution_attempted"] = True
            result = bridge.execute_cycle(config["candidate_root"], config["database"], record,
                                          policy, config["cycle_state"], adapter=adapter,
                                          check_runner=check_runner, **arguments)
            record = _record(config, item, policy, result.get("record"))
            if result.get("outcome") != "candidate":
                return _summary(report, record, "held", "native_execution_held")
        elif record["state"] in ("implementing", "reviewing"):
            result = bridge.reconcile_cycle(config["candidate_root"], config["database"], record,
                                            policy, config["cycle_state"], **arguments)
            record = _record(config, item, policy, result.get("record"))
            if result.get("outcome") != "candidate":
                return _summary(report, record, "held", "native_reconciliation_required")
        if record["state"] == "awaiting_pr":
            if config["candidate_pr"] is None:
                return _summary(report, record, "awaiting_publisher", "existing_publisher_required")
            reset_reads()
            result = github.bind_candidate(get, policy, config["database"], record, config["candidate_pr"],
                                           now=_now(now), allow_merged_native=True)
            record = _record(config, item, policy, result["record"])
        _require(record["state"] in ("awaiting_receiving", "closure_ready", "closing", "closure_unknown", "closed"),
                 "unsupported_coordinator_state")
        try:
            revision = lifecycle.git_source(root)
            declaration = github.committed_declaration(root, revision, item["issue_id"])
        except lifecycle.LifecycleError as error:
            if str(error) == "explicit_closure_declaration_required":
                outcome = ("closure_unknown" if record["state"] in ("closing", "closure_unknown", "closed")
                           else "awaiting_declaration")
                return _summary(report, record, outcome, "reviewed_declaration_required")
            raise
        def verify(closed=False):
            reset_reads()
            ancestor, blob = github.source_readers(get, policy)
            return github.verify_closure(get, policy, revision, declaration,
                                         ancestor=ancestor, blob=blob, closed_readback=closed)
        if record["state"] in ("closing", "closure_unknown", "closed"):
            result = github.reconcile_closure(get, policy, config["database"], record,
                                              verify=lambda: verify(True), now=_now(now))
        else:
            if not policy["closure_enabled"]:
                return _summary(report, record, "held", "closure_disabled")
            if verify()["outcome"] != "verified":
                return _summary(report, record, "awaiting_receiving", "native_receiving_pending")
            def close_selected(path, payload):
                _require(path == "/repos/" + config["repository"] + f"/issues/{item['issue_number']}"
                         and payload == {"state": "closed", "state_reason": "completed"}, "unexpected_issue_mutation")
                report["closure_request_attempted"] = True
                return patch(path, payload)
            result = github.close_issue(get, close_selected, policy, config["database"], record,
                                        verify=verify, verify_closed=lambda: verify(True), now=_now(now))
        if result.get("record") is not None:
            record = _record(config, item, policy, result["record"])
        if result.get("outcome") != "closed" or result.get("completion_verified") is not True:
            return _summary(report, record, "closure_unknown", "closure_readback_required")
        _require(record["state"] == "closed", "closed_record_required")
        report["completion_verified"] = True
        if record["retired_at"] is None:
            retired = ledger.retire_issue(
                config["database"], repository_id=record["repository_id"], issue_id=record["issue_id"],
                claimant=record["claimant"], fence=record["fence"], expected_version=record["version"],
                reason="Independently verified issue completion", now=_now(now))
            _require(retired["outcome"] == "retired", "verified_retirement_pending")
            record = _record(config, item, policy, retired["record"])
        return _summary(report, record, "closed", "issue_completion_verified")
    except Exception as error:
        # Reload only this known claim; never change ownership to recover an error.
        if config is not None and item is not None:
            try:
                latest = ledger.get_issue(config["database"], repository_id=item["repository_id"], issue_id=item["issue_id"])
                if latest.get("outcome") == "found":
                    record = latest["record"]
            except Exception:
                pass  # Readback failure does not reveal private transport details.
        reason = str(error) if isinstance(error, CoordinatorError) else "coordinator_unavailable"
        outcome = "closure_unknown" if record is not None and record["state"] in ("closing", "closure_unknown") else "held"
        return _summary(report, record, outcome, reason)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    result = coordinate(args.config, root=args.root)
    print(json.dumps(result, sort_keys=True))
    return 2 if result["outcome"] in ("held", "closure_unknown") else 0


if __name__ == "__main__":
    raise SystemExit(main())
