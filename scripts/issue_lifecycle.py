#!/usr/bin/env python3
"""F03 issue assessment and resumable work; authority stays in trusted adapters."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = "profiles/issue-lifecycle.json"
ACCEPTANCE_PATH = "profiles/issue-lifecycle-acceptance.json"
POLICY_FIELDS = {
    "schema_version", "repository", "repository_id", "max_attempts",
    "max_comments", "max_issue_bytes", "blocked_labels",
    "execution_enabled", "closure_enabled",
}
DISPOSITIONS = {
    "actionable", "already_addressed", "duplicate_candidate",
    "needs_information", "blocked", "continuing_tracker",
}
PROPOSAL_FIELDS = {
    "disposition", "reason", "track", "package_id", "owned_paths",
    "acceptance", "existing_pr",
}
SNAPSHOT_FIELDS = {
    "schema_version", "repository", "repository_id", "issue_id", "issue_number",
    "state", "updated_at", "title", "body", "labels", "comments",
}
ITEM_FIELDS = {
    "schema_version", "repository", "repository_id", "issue_id", "issue_number",
    "issue_digest", "source_sha", "policy_digest", "track", "package_id",
    "owned_paths", "acceptance", "snapshot", "existing_pr",
}
PROTECTED_PREFIXES = (
    ".git/", ".github/", ".repo-tools/", "conductor/", "profiles/", "schemas/",
    "security/", "privacy/", "tooling/",
)
PROTECTED_NAMES = {
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", "SECURITY.md", ".gitmodules",
    ".gitattributes", ".gitignore", "renovate.json", "package.json",
    "package-lock.json", "pyproject.toml", "uv.lock", "Cargo.toml", "Cargo.lock",
}
PROTECTED_CONTROLLERS = {
    "scripts/remediation_ledger.py", "scripts/maintenance_completion.py",
    "scripts/maintenance_track_patch.py", "scripts/conductor_runtime.py",
    "scripts/bounded_process.py", "scripts/conductor_cycle.py",
    "scripts/conductor_cycle_runtime.py", "scripts/conductor_cycle_workflow.py",
}
WORKER_FIELDS = {
    "schema_version", "outcome", "reason", "worker_dispatch_attempted", "worker_executed",
    "review_dispatch_attempted", "review_executed", "inference_verified",
    "write_authorized", "close_authorized", "checks", "implementation", "review",
    "patch", "patch_sha256", "candidate_tree",
}
WORKER_BINDING_FIELDS = {"schema_version", "request_id", "stage", "source_sha", "work_item_sha256"}


class LifecycleError(ValueError):
    """Fixed diagnostic: do not include provider text or private context."""


def require(condition, reason):
    if not condition:
        raise LifecycleError(reason)


def positive(value):
    return type(value) is int and 0 < value < 2**63


def digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
        allow_nan=False,
    ).encode()).hexdigest()


def hexadecimal(value, length=64):
    return type(value) is str and re.fullmatch("[0-9a-f]{" + str(length) + "}", value) is not None


def text(value, limit, *, empty=True):
    try:
        return type(value) is str and (empty or bool(value.strip())) and len(value.encode()) <= limit
    except UnicodeError:
        return False


def utc(value):
    if type(value) is not str or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        return True
    except ValueError:
        return False


def validate_policy(policy):
    require(type(policy) is dict and set(policy) == POLICY_FIELDS, "invalid_policy")
    require(type(policy["schema_version"]) is int and policy["schema_version"] == 1
            and type(policy["repository"]) is str
            and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", policy["repository"])
            and positive(policy["repository_id"])
            and type(policy["max_attempts"]) is int and 1 <= policy["max_attempts"] <= 2
            and type(policy["max_comments"]) is int and 0 <= policy["max_comments"] <= 1000
            and type(policy["max_issue_bytes"]) is int and 1 <= policy["max_issue_bytes"] <= 131072
            and all(type(policy[k]) is bool for k in ("execution_enabled", "closure_enabled")),
            "invalid_policy")
    labels = policy["blocked_labels"]
    require(type(labels) is list and len(labels) <= 30
            and all(text(label, 100, empty=False) for label in labels)
            and len(set(labels)) == len(labels), "invalid_policy")
    return policy


def validate_snapshot(snapshot, policy):
    validate_policy(policy)
    require(type(snapshot) is dict and set(snapshot) == SNAPSHOT_FIELDS, "invalid_snapshot")
    require(type(snapshot["schema_version"]) is int and snapshot["schema_version"] == 1
            and all(snapshot[k] == policy[k] for k in ("repository", "repository_id"))
            and positive(snapshot["repository_id"])
            and all(positive(snapshot[k]) for k in ("issue_id", "issue_number"))
            and snapshot["state"] in ("open", "closed") and utc(snapshot["updated_at"])
            and text(snapshot["title"], 1024, empty=False)
            and text(snapshot["body"], policy["max_issue_bytes"]), "invalid_snapshot")
    labels, comments = snapshot["labels"], snapshot["comments"]
    require(type(labels) is list and len(labels) <= 100
            and all(text(label, 100, empty=False) for label in labels)
            and len(set(labels)) == len(labels), "invalid_snapshot")
    require(type(comments) is list and len(comments) <= policy["max_comments"], "invalid_comments")
    ids = set()
    for comment in comments:
        require(type(comment) is dict and set(comment) == {"id", "user_id", "updated_at", "body"}
                and positive(comment["id"]) and comment["id"] not in ids
                and positive(comment["user_id"]) and utc(comment["updated_at"])
                and text(comment["body"], 65536), "invalid_comments")
        ids.add(comment["id"])
    require(len(json.dumps(snapshot, ensure_ascii=True).encode()) <= 512 * 1024, "snapshot_too_large")
    return snapshot


def issue_digest(snapshot):
    """Substantive identity; closing changes state/updated_at, never the content."""
    return digest({k: v for k, v in snapshot.items() if k not in ("state", "updated_at")})


def same_version(first, second):
    return (first["state"] == second["state"] == "open"
            and first["updated_at"] == second["updated_at"]
            and issue_digest(first) == issue_digest(second))


def eligibility_hold(snapshot, policy):
    """Apply the same deterministic exclusions to assessments and imported work."""
    if snapshot["state"] != "open":
        return "blocked", "issue_not_open"
    if snapshot["title"].strip().casefold() == "dependency dashboard":
        return "continuing_tracker", "dependency_dashboard"
    if ({label.casefold() for label in snapshot["labels"]}
            & {label.casefold() for label in policy["blocked_labels"]}):
        return "blocked", "policy_label_hold"
    return None


def allowed_path(value):
    if (type(value) is not str or re.fullmatch(r"[A-Za-z0-9_./-]{1,240}", value) is None
            or any(part in ("", ".", "..") for part in value.split("/"))
            or any(part.lower() == ".git" for part in value.split("/"))):
        return False
    return (value.lower() not in PROTECTED_CONTROLLERS
            and not value.lower().startswith(("scripts/issue_lifecycle", "tests/test_issue_lifecycle"))
            and not value.lower().startswith(tuple(x.lower() for x in PROTECTED_PREFIXES))
            and Path(value).name.lower() not in {x.lower() for x in PROTECTED_NAMES})


def validate_proposal(proposal):
    require(type(proposal) is dict and set(proposal) == PROPOSAL_FIELDS
            and type(proposal["disposition"]) is str and proposal["disposition"] in DISPOSITIONS
            and text(proposal["reason"], 4000, empty=False), "invalid_assessment")
    if proposal["disposition"] != "actionable":
        return proposal
    require(type(proposal["track"]) is str
            and re.fullmatch(r"[A-Za-z0-9_-]{1,120}", proposal["track"])
            and type(proposal["package_id"]) is str
            and re.fullmatch(r"[A-Za-z0-9_-]{1,120}", proposal["package_id"]), "invalid_work_package")
    paths = proposal["owned_paths"]
    require(type(paths) is list and 1 <= len(paths) <= 20
            and all(allowed_path(path) for path in paths)
            and len({p.lower() for p in paths}) == len(paths), "invalid_owned_paths")
    criteria = proposal["acceptance"]
    require(type(criteria) is list and 1 <= len(criteria) <= 8, "invalid_acceptance")
    ids = set()
    for criterion in criteria:
        require(type(criterion) is dict and set(criterion) == {"id", "description", "kind"}
                and type(criterion["id"]) is str
                and re.fullmatch(r"[a-z0-9-]{1,80}", criterion["id"])
                and criterion["id"] not in ids
                and text(criterion["description"], 500, empty=False)
                and criterion["kind"] in ("source", "operational"), "invalid_acceptance")
        ids.add(criterion["id"])
    require(proposal["existing_pr"] is None or positive(proposal["existing_pr"]), "invalid_existing_pr")
    return proposal


def assess(snapshot, proposal, policy, source_sha):
    """Validate supplied semantic assessment. This function never calls a model."""
    validate_snapshot(snapshot, policy)
    validate_proposal(proposal)
    require(snapshot["state"] == "open" and hexadecimal(source_sha, 40), "issue_or_source_ineligible")
    disposition, reason = proposal["disposition"], proposal["reason"]
    hold = eligibility_hold(snapshot, policy)
    if hold:
        disposition, reason = hold
    item = None
    if disposition == "actionable":
        item = {
            "schema_version": 1,
            **{k: snapshot[k] for k in ("repository", "repository_id", "issue_id", "issue_number")},
            "issue_digest": issue_digest(snapshot), "source_sha": source_sha,
            "policy_digest": digest(policy), "snapshot": snapshot,
            **{k: proposal[k] for k in ("track", "package_id", "owned_paths", "acceptance", "existing_pr")},
        }
    return {"schema_version": 1, "disposition": disposition, "reason": reason,
            "assessment_origin": "supplied_unverified", "work_item": item,
            "worker_executed": False, "write_authorized": False, "close_authorized": False}


def validate_work_item(item, policy):
    require(type(item) is dict and type(item.get("schema_version")) is int
            and item["schema_version"] in (1, 2)
            and set(item) == (ITEM_FIELDS if item["schema_version"] == 1 else ITEM_FIELDS | {"execution"}),
            "invalid_work_item")
    validate_snapshot(item["snapshot"], policy)
    hold = eligibility_hold(item["snapshot"], policy)
    require(hold is None, hold[1] if hold else "issue_ineligible")
    require(all(type(item[k]) is type(item["snapshot"][k]) and item[k] == item["snapshot"][k] for k in
                ("repository", "repository_id", "issue_id", "issue_number"))
            and item["issue_digest"] == issue_digest(item["snapshot"])
            and item["policy_digest"] == digest(policy)
            and hexadecimal(item["source_sha"], 40), "work_item_binding")
    validate_proposal({
        "disposition": "actionable", "reason": "Bound accepted work package.",
        **{k: item[k] for k in ("track", "package_id", "owned_paths", "acceptance", "existing_pr")},
    })
    if item["schema_version"] == 2:
        from issue_lifecycle_cycle import validate_execution_contract
        validate_execution_contract(item["execution"], item)
    return item


def source_checklist(body):
    """A whole source issue needs unique, explicit, independently scoped criteria."""
    lines = re.findall(r"^\s*[-*] \[[ xX]\] (.+)$", body, flags=re.MULTILINE)
    require(lines and len(lines) == len(set(lines)), "partial_issue_coverage")
    # Do not quietly omit alternative Markdown list styles or malformed boxes.
    candidates = re.findall(r"^\s*(?:[-*+]|\d+[.)])\s+\[.\]", body, flags=re.MULTILINE)
    require(len(candidates) == len(lines), "ambiguous_checklist")
    return set(lines)


def enroll(snapshot, policy, unit):
    """Match a reviewed unit; no issue title, label, or comment chooses paths or commands."""
    validate_snapshot(snapshot, policy)
    require(policy["execution_enabled"] and not eligibility_hold(snapshot, policy), "issue_ineligible")
    require({"agent:hold", "security", "umbrella"} <= {s.casefold() for s in policy["blocked_labels"]}
            and unit["coverage"] == "whole_issue" and unit["external_gates"] == []
            and unit["issue_id"] == snapshot["issue_id"] and unit["issue_number"] == snapshot["issue_number"]
            and unit["updated_at"] == snapshot["updated_at"] and unit["issue_digest"] == issue_digest(snapshot),
            "unreviewed_issue")
    proposal = validate_proposal(unit["proposal"])
    require(proposal["disposition"] == "actionable" and proposal["existing_pr"] is None
            and all(row["kind"] == "source" for row in proposal["acceptance"])
            and len(proposal["acceptance"]) == len(source_checklist(snapshot["body"]))
            and {row["description"] for row in proposal["acceptance"]} == source_checklist(snapshot["body"]),
            "unsupported_issue")
    return assess(snapshot, proposal, policy, unit["source_sha"])["work_item"]


def claim(database, item, policy, *, claimant, now):
    from remediation_ledger import reserve_issue
    validate_work_item(item, policy)
    return reserve_issue(
        database, **{k: item[k] for k in ("repository_id", "issue_id", "issue_number",
                                        "issue_digest", "source_sha", "policy_digest")},
        claimant=claimant, work_item=item, now=now, max_attempts=policy["max_attempts"],
    )


def transition(database, record, state, receipt, now, *, charge=False):
    from remediation_ledger import transition_issue
    result = transition_issue(
        database, repository_id=record["repository_id"], issue_id=record["issue_id"],
        claimant=record["claimant"], fence=record["fence"],
        expected_version=record["version"], expected_state=record["state"],
        new_state=state, receipt=receipt, now=now, charge_attempt=charge,
    )
    # An idempotent acknowledgement is never a fresh dispatch or write grant.
    require(result["outcome"] == "transitioned", result.get("reason") or "transition_not_fresh")
    return result["record"]


def _result(reason, record, *, outcome="held", **extra):
    return {"schema_version": 1, "outcome": outcome, "reason": reason, "record": record,
            "write_authorized": False, "close_authorized": False, **extra}


def _worker_binding(response, item, stage, fields):
    require(type(response) is dict and set(response) == WORKER_BINDING_FIELDS | fields
            and type(response["schema_version"]) is int and response["schema_version"] == 1
            and hexadecimal(response["request_id"], 32) and response["stage"] == stage
            and response["source_sha"] == item["source_sha"]
            and response["work_item_sha256"] == digest(item), "invalid_worker_binding")


def validate_worker_result(result, item, config):
    """Accept only the native worker's bounded evidence contract, never authority."""
    require(type(result) is dict
            and WORKER_FIELDS <= set(result) <= WORKER_FIELDS | {"private_diagnostics"}
            and type(result["schema_version"]) is int and result["schema_version"] == 1
            and result["outcome"] in ("pass", "fix", "held")
            and type(result["reason"]) is str
            and re.fullmatch(r"[a-z][a-z0-9_]{0,119}", result["reason"]), "invalid_worker_result")
    flags = ("worker_dispatch_attempted", "worker_executed",
             "review_dispatch_attempted", "review_executed")
    require(all(type(result[key]) is bool for key in flags)
            and all(result[key] is False for key in
                    ("inference_verified", "write_authorized", "close_authorized"))
            and (not result["worker_executed"] or result["worker_dispatch_attempted"])
            and (not result["review_dispatch_attempted"] or result["worker_executed"])
            and (not result["review_executed"] or result["review_dispatch_attempted"]),
            "invalid_worker_execution")
    checks = result["checks"]
    require(type(checks) is list and len(checks) <= 8, "invalid_worker_checks")
    commands, output_limit = [], 0
    if checks or result["outcome"] != "held" or "private_diagnostics" in result:
        from issue_lifecycle_worker import _configuration
        _, output_limit = _configuration(config)
        commands = config["validation_commands"]
        require(len(checks) <= len(commands), "invalid_worker_checks")
    for index, check in enumerate(checks):
        require(type(check) is dict and set(check) == {
            "index", "command_sha256", "returncode", "output_sha256", "output_bytes"}
            and type(check["index"]) is int and check["index"] == index
            and check["command_sha256"] == digest(commands[index])
            and type(check["returncode"]) is int and -(2**31) <= check["returncode"] < 2**31
            and hexadecimal(check["output_sha256"])
            and type(check["output_bytes"]) is int and 0 <= check["output_bytes"] <= output_limit,
            "invalid_worker_checks")
    implementation, review = result["implementation"], result["review"]
    if implementation is not None:
        _worker_binding(implementation, item, "implement", {"status"})
        require(implementation["status"] in ("candidate", "held") and result["worker_executed"],
                "invalid_worker_implementation")
    candidate = result["candidate_tree"] is not None
    if candidate:
        require(hexadecimal(result["candidate_tree"], 40)
                and text(result["patch"], 2 * 1024 * 1024, empty=False)
                and result["patch"].startswith("diff --git ") and "\x00" not in result["patch"]
                and hashlib.sha256(result["patch"].encode()).hexdigest() == result["patch_sha256"]
                and implementation is not None and implementation["status"] == "candidate",
                "invalid_candidate_identity")
    else:
        require(result["patch"] is result["patch_sha256"] is None and not checks,
                "invalid_candidate_identity")
    if review is not None:
        _worker_binding(review, item, "review", {"status", "candidate_tree", "findings"})
        require(candidate and result["review_executed"]
                and review["request_id"] != implementation["request_id"]
                and review["candidate_tree"] == result["candidate_tree"]
                and review["status"] in ("pass", "fix", "held")
                and type(review["findings"]) is list and len(review["findings"]) <= 32
                and all(text(finding, 4096, empty=False) for finding in review["findings"])
                and (not review["findings"] if review["status"] == "pass" else bool(review["findings"])),
                "invalid_worker_review")
    if "private_diagnostics" in result:
        require(bool(checks) and text(result["private_diagnostics"], 3 * checks[-1]["output_bytes"]),
                "invalid_worker_diagnostics")
    if result["outcome"] == "held":
        return result
    require(candidate and result["worker_dispatch_attempted"] and result["worker_executed"]
            and bool(checks), "invalid_worker_result")
    if result["outcome"] == "fix" and result["reason"] == "validation_failed":
        require(review is None and not result["review_dispatch_attempted"]
                and not result["review_executed"] and checks[-1]["returncode"] != 0
                and all(check["returncode"] == 0 for check in checks[:-1])
                and "private_diagnostics" in result, "invalid_worker_validation_failure")
    else:
        require(result["reason"] == "review_" + result["outcome"]
                and result["review_dispatch_attempted"] and result["review_executed"]
                and review is not None and review["status"] == result["outcome"]
                and len(checks) == len(commands) and all(check["returncode"] == 0 for check in checks)
                and "private_diagnostics" not in result, "invalid_worker_review")
    return result


def _repair_feedback(result):
    if result["reason"] == "validation_failed":
        diagnostics = result["private_diagnostics"]
        # Bound the JSON-encoded text, including escaping, inside the 32 KiB receipt.
        low, high = 0, len(diagnostics)
        while low < high:
            middle = (low + high + 1) // 2
            if len(json.dumps(diagnostics[:middle], ensure_ascii=True).encode()) <= 8000:
                low = middle
            else:
                high = middle - 1
        feedback = {"kind": "validation", "checks": result["checks"],
                    "diagnostics": diagnostics[:low], "diagnostics_truncated": low < len(diagnostics),
                    "diagnostics_sha256": hashlib.sha256(diagnostics.encode()).hexdigest()}
    else:
        feedback = {"kind": "review", "findings": result["review"]["findings"]}
    require(len(json.dumps(feedback, ensure_ascii=True).encode()) <= 16000, "feedback_too_large")
    return feedback


def execute(root, database, record, policy, worker_config, *, observe, now,
            candidate_conflicts=None, runner=None):
    """Consume one attempt before an actual bounded implement/review invocation."""
    from issue_lifecycle_worker import run_round
    from remediation_ledger import get_issue
    durable = None
    try:
        require(type(record) is dict and positive(record.get("repository_id"))
                and positive(record.get("issue_id")), "invalid_issue_claim")
        observed = get_issue(database, repository_id=record["repository_id"], issue_id=record["issue_id"])
        require(observed["outcome"] == "found", observed["reason"])
        durable = observed["record"]
        # The caller may carry an old receipt or a substituted work item. Neither
        # can borrow a current fence/version or inject feedback into a restart.
        require(digest(record) == digest(durable), "issue_claim_not_current")
        record = durable
        item = validate_work_item(record["work_item"], policy)
        require(item["schema_version"] == 1, "cycle_work_item_requires_native_cycle")
        require(all(record[key] == item[key] for key in
                    ("repository_id", "issue_id", "issue_number", "issue_digest", "source_sha", "policy_digest"))
                and record["max_attempts"] == policy["max_attempts"], "work_item_binding")
        if policy["execution_enabled"] is not True:
            return _result("execution_disabled", record)
        if record["state"] != "ready" or record["retired_at"] is not None:
            return _result("existing_work_requires_reconciliation", record)
        fresh = validate_snapshot(observe(), policy)
        hold = eligibility_hold(fresh, policy)
        if hold:
            return _result(hold[1], record)
        if not same_version(item["snapshot"], fresh):
            return _result("issue_changed", record)
        if candidate_conflicts is None:
            return _result("candidate_inventory_required", record)
        conflicts = candidate_conflicts(json.loads(json.dumps(item)))
        require(type(conflicts) is list, "invalid_candidate_inventory")
        if conflicts:
            return _result("existing_candidate_requires_reuse", record, candidates=conflicts)
        previous = record.get("receipt")
        record = transition(database, record, "implementing", {"event": "dispatch_consumed"}, now, charge=True)
    except (LifecycleError, ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, LifecycleError) else "execution_preflight_unavailable"
        if durable is not None:
            durable = get_issue(database, repository_id=durable["repository_id"],
                                issue_id=durable["issue_id"])["record"]
        return _result(reason, durable)
    try:
        result = (runner or run_round)(Path(root), json.loads(json.dumps(item)),
                                      json.loads(json.dumps(worker_config, allow_nan=False)),
                                      round_no=record["attempts"], feedback=previous)
        validate_worker_result(result, item, worker_config)
        fresh = validate_snapshot(observe(), policy)
        require(same_version(item["snapshot"], fresh), "issue_changed_after_execution")
        summary = {"event": "worker_returned", "result_sha256": digest(result),
                   "outcome": result["outcome"], "candidate_tree": result.get("candidate_tree"),
                   "patch_sha256": result.get("patch_sha256"), "checks_sha256": digest(result.get("checks"))}
        if result["outcome"] == "held":
            record = transition(database, record, "held", summary, now)
            return _result("worker_held", record, worker=result)
        if result["outcome"] == "fix":
            summary["feedback"] = _repair_feedback(result)
        record = transition(database, record, "reviewing", summary, now)
        if result["outcome"] == "fix":
            state = "ready" if record["attempts"] < record["max_attempts"] else "held"
            record = transition(database, record, state, summary, now)
            reason = ("validation_repairs_required" if result["reason"] == "validation_failed"
                      else "review_repairs_required")
            return _result(reason if state == "ready" else "attempt_budget_exhausted",
                           record, outcome="fix" if state == "ready" else "held", worker=result)
        record = transition(database, record, "awaiting_pr", summary, now)
        return _result("reviewed_candidate_ready_for_existing_writer", record,
                       outcome="candidate", worker=result)
    except (LifecycleError, ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, LifecycleError) else "worker_unavailable"
        try:
            record = transition(database, record, "held", {"event": "worker_failed", "reason": reason}, now)
        except LifecycleError:
            # A competing transition or unavailable ledger is not a new lease.
            record = get_issue(database, repository_id=record["repository_id"],
                               issue_id=record["issue_id"])["record"]
        return _result(reason, record)


def load_json(path, *, limit=512 * 1024):
    target = Path(path)
    require(target.is_file() and not target.is_symlink() and target.stat().st_size <= limit, "invalid_input_file")
    def unique(pairs):
        output = {}
        for key, value in pairs:
            require(key not in output, "duplicate_json_key")
            output[key] = value
        return output
    return json.loads(target.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(LifecycleError("invalid_json_number")))


def git_source(root):
    return subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        text=True, stderr=subprocess.PIPE, timeout=10,
    ).strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=(
        "observe", "assess", "assess-worker", "claim", "run", "status",
        "handoff", "bind-pr", "verify-close", "close", "reconcile-close", "retire",
        "prepare-cycle", "run-cycle", "reconcile-cycle",
    ))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--issue", type=int)
    parser.add_argument("--pr", type=int)
    parser.add_argument("--reason")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--proposal", type=Path)
    parser.add_argument("--work-item", type=Path)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--worker-config", type=Path)
    parser.add_argument("--cycle-config")
    parser.add_argument("--cycle-state", type=Path)
    parser.add_argument("--claimant", default="primary")
    parser.add_argument("--include-context", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        policy = validate_policy(load_json(args.policy or args.root / POLICY_PATH))
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        from issue_lifecycle_github import observe_issue, conflicting_candidates
        from remediation_ledger import get_issue
        from merge_conflict_github import API
        api = None
        def get(path):
            nonlocal api
            if api is None:
                api = API(os.environ.get("GH_TOKEN", ""))
            return api.request("GET", path)
        def observe():
            require(positive(args.issue), "issue_required")
            return observe_issue(get, policy, args.issue)
        if args.action in ("observe", "assess", "assess-worker"):
            require(args.action != "assess-worker" or args.snapshot is None,
                    "semantic_assessment_requires_live_issue")
            snapshot = load_json(args.snapshot) if args.snapshot else observe()
            validate_snapshot(snapshot, policy)
            if args.action == "observe":
                output = (snapshot if args.include_context else {
                    "schema_version": 1, "scope": "selected_public_issue_observation",
                    **{k: snapshot[k] for k in ("repository_id", "issue_id", "issue_number", "state")},
                    "issue_digest": issue_digest(snapshot), "comments": len(snapshot["comments"]),
                    "worker_executed": False, "write_authorized": False, "close_authorized": False,
                })
            elif args.action == "assess":
                require(args.proposal is not None, "assessment_proposal_required")
                output = assess(snapshot, load_json(args.proposal), policy, git_source(args.root))
            else:
                from issue_lifecycle_worker import assess_issue
                require(args.worker_config is not None, "qualified_worker_config_required")
                output = assess_issue(args.root, snapshot, policy, load_json(args.worker_config))
                require(same_version(snapshot, observe()), "issue_changed_during_assessment")
        elif args.action == "prepare-cycle":
            from issue_lifecycle_cycle import prepare_cycle
            require(args.work_item is not None, "work_item_required")
            require(args.cycle_config is not None, "cycle_config_required")
            item = validate_work_item(load_json(args.work_item), policy)
            fresh = observe_issue(get, policy, item["issue_number"])
            require(same_version(item["snapshot"], fresh), "issue_changed")
            prepared = prepare_cycle(args.root, item, policy, args.cycle_config)
            require(same_version(fresh, observe_issue(get, policy, item["issue_number"])),
                    "issue_changed_during_preparation")
            output = {"schema_version": 1, "outcome": "prepared", "work_item": prepared,
                      "worker_executed": False, "inference_verified": False,
                      "write_authorized": False, "close_authorized": False}
        else:
            require(args.database is not None, "private_durable_ledger_required")
            if args.action == "claim":
                require(args.work_item is not None, "work_item_required")
                item = load_json(args.work_item)
                fresh = observe_issue(get, policy, item["issue_number"])
                require(same_version(item["snapshot"], fresh), "issue_changed")
                output = claim(args.database, item, policy, claimant=args.claimant, now=now)
            else:
                require(positive(args.issue), "issue_required")
                snapshot = observe()
                found = get_issue(args.database, repository_id=policy["repository_id"], issue_id=snapshot["issue_id"])
                require(found["outcome"] == "found", "issue_claim_required")
                record = found["record"]
                if args.action == "status":
                    output = found
                elif args.action == "handoff":
                    from issue_lifecycle_worker import build_handoff
                    require(record["work_item"]["schema_version"] == 1,
                            "cycle_work_item_requires_native_cycle")
                    output = build_handoff(args.root, record["work_item"]["track"], record["work_item"])
                elif args.action == "run":
                    require(record["work_item"]["schema_version"] == 1,
                            "cycle_work_item_requires_native_cycle")
                    require(args.worker_config is not None, "qualified_worker_config_required")
                    config = load_json(args.worker_config)
                    for _ in range(policy["max_attempts"]):
                        output = execute(args.root, args.database, record, policy, config,
                                         observe=observe, now=now,
                                         candidate_conflicts=lambda item: conflicting_candidates(get, policy, item))
                        if output.get("outcome") != "fix":
                            break
                        record = output["record"]
                        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                elif args.action in ("run-cycle", "reconcile-cycle"):
                    from issue_lifecycle_cycle import execute_cycle, reconcile_cycle
                    require(args.cycle_state is not None, "private_cycle_state_required")
                    require(args.cycle_config is None, "cycle_config_override_forbidden")
                    operation = execute_cycle if args.action == "run-cycle" else reconcile_cycle
                    output = operation(
                        args.root, args.database, record, policy, args.cycle_state,
                        observe=observe,
                        candidate_conflicts=lambda item: conflicting_candidates(get, policy, item),
                        now=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    )
                elif args.action == "bind-pr":
                    from issue_lifecycle_github import bind_candidate
                    require(positive(args.pr), "candidate_pr_required")
                    output = bind_candidate(get, policy, args.database, record, args.pr, now=now)
                elif args.action == "retire":
                    from remediation_ledger import retire_issue
                    require(text(args.reason, 500, empty=False), "retirement_reason_required")
                    output = retire_issue(
                        args.database, repository_id=record["repository_id"], issue_id=record["issue_id"],
                        claimant=record["claimant"], fence=record["fence"], expected_version=record["version"],
                        reason=args.reason, now=now,
                    )
                else:
                    from issue_lifecycle_github import (
                        verify_closure, close_issue, reconcile_closure, committed_declaration, source_readers,
                    )
                    revision = git_source(args.root)
                    declaration = committed_declaration(args.root, revision, snapshot["issue_id"])
                    ancestor, blob = source_readers(get, policy)
                    def verify():
                        return verify_closure(
                            get, policy, revision, declaration, ancestor=ancestor, blob=blob,
                            closed_readback=args.action == "reconcile-close",
                        )

                    def verify_closed():
                        return verify_closure(
                            get, policy, revision, declaration, ancestor=ancestor, blob=blob, closed_readback=True,
                        )
                    if args.action == "verify-close":
                        output = verify()
                    elif args.action == "reconcile-close":
                        output = reconcile_closure(get, policy, args.database, record, verify=verify, now=now)
                    else:
                        require(args.apply, "explicit_apply_required")
                        def patch(path, payload):
                            require(api is not None, "read_transport_required")
                            return api.request("PATCH", path, payload)
                        output = close_issue(get, patch, policy, args.database, record,
                                             verify=verify, verify_closed=verify_closed, now=now)
        print(json.dumps(output, sort_keys=True, ensure_ascii=True))
        return 2 if output.get("outcome") in ("held", "closure_unknown") else 0
    except (LifecycleError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, LifecycleError) else "operation_unavailable"
        print(json.dumps({"outcome": "held", "reason": reason, "write_authorized": False, "close_authorized": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
