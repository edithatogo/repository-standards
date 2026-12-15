#!/usr/bin/env python3
"""F02 deterministic risk-tiered ruleset policy renderer, merge-gate evaluator, and dry-run planner.

Offline, fail-closed policy evaluation reusing existing central profile loaders and
evidence hashing/schema validation. Never mutates GitHub repositories, weakens
stronger repository-local protections, or claims live enforcement acceptance.
"""

from __future__ import annotations

import argparse
from datetime import date
import functools
import json
from pathlib import Path
import re
from typing import Any

from audit_estate_conformance import active_exception, exception_dates, inherited_profile
from estate_evidence import digest, schema_check
from policy_validation_primitives import (
    PolicyValidationError,
    assert_closed_gate_prerequisites,
    require_bool,
    require_hex_sha40,
    require_nonbool_int,
    require_nonempty_str,
)

SCHEMA_VERSION = 1
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "enforcement-policy.schema.json"
RISK_TIER_ORDER = ("high_risk", "published", "baseline", "unclassified")
RISK_RANK = {tier: idx for idx, tier in enumerate(reversed(RISK_TIER_ORDER))}
VALID_VISIBILITIES = ("public", "private", "internal")
REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MAX_REPOSITORIES = 10_000
MAX_LIMIT = 100
MAX_INPUT_BYTES = 16 * 1024 * 1024

SUPPLY_CHAIN_TO_CHECKS = {
    "dependency_review": "dependency-review",
    "codeql": "codeql",
}

SKIPPED_OR_CANCELLED_CONCLUSIONS = frozenset({"skipped", "cancelled", "neutral"})
DEFAULT_PRECONDITIONS = (
    "verify exact repository identity and live default-branch ruleset readback",
    "verify canary allow and deny merge-gate outcomes on representative PRs",
    "preserve all repository-local stronger controls without silent downgrade",
    "confirm zero mandatory human approvals and audited owner recovery path",
)


class EnforcementPolicyError(ValueError):
    """Fixed fail-closed rejection reason without echoing untrusted input."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EnforcementPolicyError("duplicate_json_key")
        result[key] = value
    return result


def _load_json_bounded(path: Path) -> Any:
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_INPUT_BYTES + 1)
    except OSError as exc:
        raise EnforcementPolicyError("input_unreadable") from exc
    if len(raw) > MAX_INPUT_BYTES:
        raise EnforcementPolicyError("input_budget_exceeded")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise EnforcementPolicyError("invalid_json_input") from exc


def _valid_repo_name(value: Any) -> bool:
    if not isinstance(value, str) or REPO_PATTERN.fullmatch(value) is None:
        return False
    owner, name = value.split("/", 1)
    return owner not in (".", "..") and name not in (".", "..")


def _valid_sha(value: Any) -> bool:
    try:
        require_hex_sha40(value, "sha")
    except PolicyValidationError:
        return False
    return True


def _valid_positive_int(value: Any) -> bool:
    try:
        require_nonbool_int(value, "value", minimum=1)
    except PolicyValidationError:
        return False
    return True


def _valid_nonempty_str(value: Any, max_len: int = 120) -> bool:
    try:
        require_nonempty_str(value, "value", max_length=max_len, strip=True)
    except PolicyValidationError:
        return False
    return True


def _normalize_check_list(values: Any) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise EnforcementPolicyError("invalid_required_checks")
    cleaned: set[str] = set()
    for item in values:
        if not _valid_nonempty_str(item, 120):
            raise EnforcementPolicyError("invalid_required_check_name")
        cleaned.add(item.strip())
    return sorted(cleaned)


def _risk_from_label(label: Any, *, profile_name: str) -> str | None:
    if label is None:
        return None
    if label in RISK_TIER_ORDER:
        return str(label)
    if label == "none":
        return "unclassified" if profile_name == "empty-or-unclassified" else "baseline"
    raise EnforcementPolicyError("invalid_risk_tier")


def risk_tier_for_profile(profile_name: str, profile: dict[str, Any], entry: dict[str, Any]) -> str:
    """Resolve risk tier monotonically without weakening supply-chain posture."""
    if profile_name == "empty-or-unclassified":
        return "unclassified"
    candidates = [
        _risk_from_label(profile.get("supply_chain", "baseline"), profile_name=profile_name),
        _risk_from_label(entry.get("supply_chain_profile"), profile_name=profile_name),
        _risk_from_label(entry.get("risk"), profile_name=profile_name),
    ]
    resolved = [item for item in candidates if item is not None]
    if not resolved:
        return "baseline"
    return max(resolved, key=lambda tier: RISK_RANK[tier])


def _extract_defaults(profiles_doc: Any) -> tuple[dict[str, Any], dict[str, list[str]], dict[str, Any]]:
    if not isinstance(profiles_doc, dict):
        raise EnforcementPolicyError("invalid_profiles_document")
    defaults = profiles_doc.get("defaults")
    supply_profiles = profiles_doc.get("supply_chain_profiles")
    profiles = profiles_doc.get("profiles")
    if (
        not isinstance(defaults, dict)
        or not isinstance(supply_profiles, dict)
        or not isinstance(profiles, dict)
    ):
        raise EnforcementPolicyError("invalid_profiles_document")
    ruleset_defaults = defaults.get("ruleset")
    if not isinstance(ruleset_defaults, dict):
        raise EnforcementPolicyError("missing_ruleset_defaults")
    try:
        if require_bool(defaults.get("sole_developer"), "defaults.sole_developer") is not True:
            raise EnforcementPolicyError("sole_developer_policy_violation")
        require_nonbool_int(
            defaults.get("mandatory_human_approvals"),
            "defaults.mandatory_human_approvals",
            minimum=0,
            maximum=0,
        )
        require_nonbool_int(
            ruleset_defaults.get("required_human_approvals"),
            "defaults.ruleset.required_human_approvals",
            minimum=0,
            maximum=0,
        )
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("sole_developer_policy_violation") from exc
    try:
        assert_closed_gate_prerequisites(
            ruleset_defaults,
            required_gates=(
                "require_stable_automated_checks",
                "block_force_push",
                "block_branch_deletion",
                "require_conversation_resolution",
                "owner_recovery_path",
            ),
            closed_statuses=(),
        )
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("weakened_ruleset_defaults") from exc
    return ruleset_defaults, supply_profiles, profiles


def _resolve_profile_safe(profile_name: str, profiles: dict[str, Any]) -> dict[str, Any]:
    if profile_name not in profiles or not isinstance(profiles[profile_name], dict):
        raise EnforcementPolicyError("unknown_profile")
    seen: set[str] = set()
    cursor: str | None = profile_name
    while cursor is not None:
        if cursor in seen or cursor not in profiles or not isinstance(profiles[cursor], dict):
            raise EnforcementPolicyError("invalid_profile_inheritance")
        seen.add(cursor)
        parent = profiles[cursor].get("extends")
        if parent is not None and not isinstance(parent, str):
            raise EnforcementPolicyError("invalid_profile_inheritance")
        cursor = parent
    return inherited_profile(profile_name, profiles)


def render_ruleset_policy(
    entry: dict[str, Any],
    profiles_doc: dict[str, Any],
    *,
    existing_protection: dict[str, Any] | None = None,
    extra_required_checks: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically render a fail-closed F02 GitHub ruleset policy for one repository."""
    if not isinstance(entry, dict):
        raise EnforcementPolicyError("invalid_repository_entry")
    repo = entry.get("repository")
    if not _valid_repo_name(repo):
        raise EnforcementPolicyError("invalid_repository_name")
    try:
        if require_bool(entry.get("sole_developer"), "entry.sole_developer") is not True:
            raise EnforcementPolicyError("sole_developer_required")
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("sole_developer_required") from exc
    try:
        require_nonbool_int(
            entry.get("mandatory_human_approvals"),
            "entry.mandatory_human_approvals",
            minimum=0,
            maximum=0,
        )
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("nonzero_human_approvals_forbidden") from exc
    default_branch = entry.get("default_branch")
    if not _valid_nonempty_str(default_branch, 120):
        raise EnforcementPolicyError("invalid_default_branch")
    visibility = entry.get("visibility")
    if visibility not in VALID_VISIBILITIES:
        raise EnforcementPolicyError("invalid_visibility")
    profile_name = entry.get("profile")
    if not isinstance(profile_name, str) or not profile_name:
        raise EnforcementPolicyError("invalid_profile")

    _, supply_profiles, profiles = _extract_defaults(profiles_doc)
    resolved = _resolve_profile_safe(profile_name, profiles)
    risk_tier = risk_tier_for_profile(profile_name, resolved, entry)
    classification_required = (
        profile_name == "empty-or-unclassified"
        or resolved.get("workflow") == "classification_required"
    )

    baseline_checks: set[str] = set()
    workflow = resolved.get("workflow")
    if isinstance(workflow, str) and workflow and workflow != "classification_required":
        baseline_checks.add(workflow)
    if not classification_required:
        baseline_checks.add("privacy-secrets")

    profile_supply = resolved.get("supply_chain", "baseline")
    entry_supply = entry.get("supply_chain_profile")
    applicable_supply_keys: list[str] = []
    for candidate_key in (profile_supply, entry_supply):
        if candidate_key is None:
            continue
        if (
            not isinstance(candidate_key, str)
            or candidate_key not in supply_profiles
            or not isinstance(supply_profiles[candidate_key], list)
        ):
            raise EnforcementPolicyError("unknown_supply_chain_profile")
        if candidate_key not in applicable_supply_keys:
            applicable_supply_keys.append(candidate_key)

    tier_supply_key = "none" if risk_tier == "unclassified" else risk_tier
    if (
        tier_supply_key not in supply_profiles
        or not isinstance(supply_profiles[tier_supply_key], list)
    ):
        raise EnforcementPolicyError("unknown_supply_chain_profile")
    if tier_supply_key not in applicable_supply_keys:
        applicable_supply_keys.append(tier_supply_key)

    for supply_key in applicable_supply_keys:
        for control in supply_profiles[supply_key]:
            mapped = SUPPLY_CHAIN_TO_CHECKS.get(control)
            if mapped:
                baseline_checks.add(mapped)

    for ctx in _normalize_check_list(extra_required_checks):
        baseline_checks.add(ctx)

    protect_release_tags = risk_tier in ("published", "high_risk")
    require_signed_tags = risk_tier == "high_risk"
    require_signed_commits = False
    require_linear_history = False

    preserved_stronger_controls: list[str] = []
    policy_conflicts: list[str] = []

    if existing_protection is not None:
        if not isinstance(existing_protection, dict):
            raise EnforcementPolicyError("invalid_existing_protection")
        existing_checks = _normalize_check_list(existing_protection.get("required_status_checks"))
        for ctx in existing_checks:
            if ctx not in baseline_checks:
                baseline_checks.add(ctx)
                preserved_stronger_controls.append(f"required_check:{ctx}")
        if existing_protection.get("require_signed_commits") is True and not require_signed_commits:
            require_signed_commits = True
            preserved_stronger_controls.append("require_signed_commits")
        if existing_protection.get("require_linear_history") is True and not require_linear_history:
            require_linear_history = True
            preserved_stronger_controls.append("require_linear_history")
        if existing_protection.get("protect_release_tags") is True and not protect_release_tags:
            protect_release_tags = True
            preserved_stronger_controls.append("protect_release_tags")
        if existing_protection.get("require_signed_tags") is True and not require_signed_tags:
            require_signed_tags = True
            preserved_stronger_controls.append("require_signed_tags")
        if _valid_positive_int(existing_protection.get("required_human_approvals")):
            policy_conflicts.append("existing_human_approvals_conflict")

    preserved_stronger_controls.sort()
    policy_conflicts.sort()
    required_checks = sorted(baseline_checks)
    owner = repo.split("/", 1)[0]

    rules: list[dict[str, Any]] = [
        {"type": "deletion"},
        {"type": "non_fast_forward"},
        {
            "type": "pull_request",
            "parameters": {
                "required_approving_review_count": 0,
                "dismiss_stale_reviews_on_push": False,
                "require_code_owner_review": False,
                "require_last_push_approval": False,
                "required_review_thread_resolution": True,
            },
        },
        {
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": True,
                "do_not_enforce_on_create": False,
                "required_status_checks": [{"context": ctx} for ctx in required_checks],
            },
        },
    ]
    if require_signed_commits:
        rules.append({"type": "required_signatures"})
    if require_linear_history:
        rules.append({"type": "required_linear_history"})

    github_payload: dict[str, Any] = {
        "name": f"f02-{risk_tier}-{default_branch}",
        "target": "branch",
        "enforcement": "active",
        "conditions": {
            "ref_name": {
                "include": [f"refs/heads/{default_branch}"],
                "exclude": [],
            }
        },
        "bypass_actors": [
            {
                "actor_type": "RepositoryRole",
                "actor_id": 5,
                "bypass_mode": "always",
                "audit_required": True,
                "note": "Scoped repository-admin owner recovery path; no second-human dependency",
            }
        ],
        "rules": rules,
    }
    if protect_release_tags:
        github_payload["tag_protection"] = {
            "name": f"f02-{risk_tier}-release-tags",
            "target": "tag",
            "enforcement": "active",
            "conditions": {
                "ref_name": {
                    "include": ["refs/tags/v*"],
                    "exclude": [],
                }
            },
            "rules": [
                {"type": "deletion"},
                {"type": "update"},
                *(({"type": "required_signatures"},) if require_signed_tags else ()),
            ],
        }

    policy_body = {
        "schema_version": SCHEMA_VERSION,
        "repository": repo,
        "profile": profile_name,
        "default_branch": default_branch,
        "visibility": visibility,
        "risk_tier": risk_tier,
        "classification_required": classification_required,
        "controls": {
            "required_human_approvals": 0,
            "block_force_push": True,
            "block_branch_deletion": True,
            "require_conversation_resolution": True,
            "require_strict_status_checks": True,
            "required_status_checks": required_checks,
            "protect_release_tags": protect_release_tags,
            "require_signed_tags": require_signed_tags,
            "require_signed_commits": require_signed_commits,
            "require_linear_history": require_linear_history,
        },
        "owner_recovery": {
            "enabled": True,
            "mode": "repository_admin_audited_only",
            "allowed_actors": [owner],
            "audit_required": True,
        },
        "preserved_stronger_controls": preserved_stronger_controls,
        "policy_conflicts": policy_conflicts,
        "github_ruleset_payload": github_payload,
    }
    return {**policy_body, "policy_sha256": digest(policy_body)}


@functools.lru_cache(maxsize=8)
def _compile_policy_schema(resolved_path: str, mtime_ns: int) -> Any:
    import fastjsonschema

    schema = json.loads(Path(resolved_path).read_text(encoding="utf-8"))
    if re.search(r'"\$ref"\s*:\s*"(?!#)', json.dumps(schema)):
        raise EnforcementPolicyError("remote_schema_reference")
    subschema = {
        "$schema": schema.get("$schema", "http://json-schema.org/draft-07/schema#"),
        "definitions": schema.get("definitions", {}),
        "$ref": "#/definitions/ruleset_policy",
    }
    return fastjsonschema.compile(subschema, use_default=False)


def _validate_rendered_policy(policy: Any, *, schema_path: Path | None = None) -> bool:
    """Validate the complete rendered F02 policy contract before gate evaluation."""
    if not isinstance(policy, dict):
        return False
    target_schema = (schema_path or DEFAULT_SCHEMA_PATH).resolve()
    try:
        import fastjsonschema
    except ImportError:
        return False
    try:
        validator = _compile_policy_schema(str(target_schema), target_schema.stat().st_mtime_ns)
        validator(policy)
    except (fastjsonschema.JsonSchemaException, OSError, ValueError, KeyError, TypeError):
        return False

    try:
        require_nonbool_int(
            policy.get("schema_version"),
            "policy.schema_version",
            minimum=SCHEMA_VERSION,
            maximum=SCHEMA_VERSION,
        )
        require_bool(policy.get("classification_required"), "policy.classification_required")
    except PolicyValidationError:
        return False
    if (
        not _valid_repo_name(policy.get("repository"))
        or not _valid_nonempty_str(policy.get("profile"), 80)
        or not _valid_nonempty_str(policy.get("default_branch"), 120)
        or policy.get("visibility") not in VALID_VISIBILITIES
        or policy.get("risk_tier") not in RISK_TIER_ORDER
        or not isinstance(policy.get("github_ruleset_payload"), dict)
        or not isinstance(policy.get("policy_sha256"), str)
        or SHA256_PATTERN.fullmatch(policy["policy_sha256"]) is None
    ):
        return False

    controls = policy.get("controls")
    if not isinstance(controls, dict):
        return False
    try:
        require_nonbool_int(
            controls.get("required_human_approvals"),
            "controls.required_human_approvals",
            minimum=0,
            maximum=0,
        )
        assert_closed_gate_prerequisites(
            controls,
            required_gates=(
                "block_force_push",
                "block_branch_deletion",
                "require_conversation_resolution",
                "require_strict_status_checks",
            ),
            closed_statuses=(),
        )
        for bool_flag in (
            "protect_release_tags",
            "require_signed_tags",
            "require_signed_commits",
            "require_linear_history",
        ):
            require_bool(controls.get(bool_flag), f"controls.{bool_flag}")
    except PolicyValidationError:
        return False
    req_checks = controls.get("required_status_checks")
    if not isinstance(req_checks, list) or any(not _valid_nonempty_str(item, 120) for item in req_checks):
        return False

    owner_recovery = policy.get("owner_recovery")
    if not isinstance(owner_recovery, dict):
        return False
    try:
        assert_closed_gate_prerequisites(
            owner_recovery,
            required_gates=("enabled", "audit_required"),
            closed_statuses=(),
        )
    except PolicyValidationError:
        return False
    allowed_actors = owner_recovery.get("allowed_actors")
    if (
        owner_recovery.get("mode") != "repository_admin_audited_only"
        or not isinstance(allowed_actors, list)
        or not allowed_actors
        or any(not _valid_nonempty_str(actor, 100) for actor in allowed_actors)
    ):
        return False

    if any(not _valid_nonempty_str(item, 160) for item in policy.get("preserved_stronger_controls", [])):
        return False
    if any(not _valid_nonempty_str(item, 120) for item in policy.get("policy_conflicts", [])):
        return False
    return True


def evaluate_pr_merge_gate(policy: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    """Deterministically evaluate allow/deny merge-gate semantics for canary verification."""
    invalid_verdict = {
        "decision": "deny",
        "allowed": False,
        "reasons": ["invalid_gate_input"],
        "checked_contexts": [],
        "recovery_bypass_used": False,
        "bypass_audit_record": None,
        "required_human_approvals": 0,
    }
    if not _validate_rendered_policy(policy) or not isinstance(event, dict):
        return invalid_verdict
    controls = policy["controls"]
    owner_recovery = policy["owner_recovery"]

    action = event.get("action")
    actor = event.get("actor")
    head_sha = event.get("head_sha")
    if (
        action not in ("merge_pr", "force_push", "delete_branch")
        or not _valid_nonempty_str(actor, 100)
        or not _valid_sha(head_sha)
    ):
        return invalid_verdict

    reasons: list[str] = []
    checked_contexts: list[str] = []

    if action == "force_push":
        if controls.get("block_force_push") is True:
            reasons.append("force_push_blocked")
    elif action == "delete_branch":
        if controls.get("block_branch_deletion") is True:
            reasons.append("branch_deletion_blocked")
    else:
        checks = event.get("checks")
        try:
            require_nonbool_int(event.get("approval_count", 0), "event.approval_count", minimum=0)
        except PolicyValidationError:
            return invalid_verdict
        if not isinstance(checks, list):
            return invalid_verdict

        if controls.get("require_conversation_resolution") is True:
            if "unresolved_conversations" not in event or event.get("unresolved_conversations") is None:
                reasons.append("missing_conversation_resolution_observation")
            else:
                try:
                    unresolved = require_nonbool_int(
                        event.get("unresolved_conversations"),
                        "event.unresolved_conversations",
                        minimum=0,
                    )
                except PolicyValidationError:
                    return invalid_verdict
                if unresolved > 0:
                    reasons.append("unresolved_conversations_blocked")
        elif "unresolved_conversations" in event and event.get("unresolved_conversations") is not None:
            try:
                require_nonbool_int(
                    event.get("unresolved_conversations"),
                    "event.unresolved_conversations",
                    minimum=0,
                )
            except PolicyValidationError:
                return invalid_verdict
        if controls.get("require_strict_status_checks") is True and event.get("branch_up_to_date") is not True:
            reasons.append("stale_branch_behind_base")
        if controls.get("require_signed_commits") is True and event.get("signed_commits_verified") is not True:
            reasons.append("unsigned_commit_blocked")

        required_contexts = controls.get("required_status_checks", [])
        if not isinstance(required_contexts, list) or not required_contexts:
            reasons.append("missing_required_policy_checks")
        else:
            checks_by_context: dict[str, list[dict[str, Any]]] = {}
            for item in checks:
                if not isinstance(item, dict) or not _valid_nonempty_str(item.get("context"), 120):
                    return invalid_verdict
                checks_by_context.setdefault(item["context"].strip(), []).append(item)

            for ctx in required_contexts:
                checked_contexts.append(ctx)
                matching = checks_by_context.get(ctx, [])
                if not matching:
                    reasons.append(f"missing_required_check:{ctx}")
                    continue
                exact_head = [row for row in matching if row.get("head_sha") == head_sha]
                if not exact_head:
                    reasons.append(f"stale_check_sha:{ctx}")
                    continue
                # Evaluate the latest exact-head observation; fail closed on any non-success state.
                obs = exact_head[-1]
                status = obs.get("status")
                conclusion = obs.get("conclusion")
                if status != "completed":
                    reasons.append(f"check_not_completed:{ctx}:{status or 'unknown'}")
                elif conclusion in SKIPPED_OR_CANCELLED_CONCLUSIONS:
                    reasons.append(f"check_bypassed_skipped_or_cancelled:{ctx}:{conclusion}")
                elif conclusion != "success":
                    reasons.append(f"check_failed:{ctx}:{conclusion or 'unknown'}")

    bypass_requested = event.get("bypass_requested") is True
    if not reasons:
        return {
            "decision": "allow",
            "allowed": True,
            "reasons": [],
            "checked_contexts": checked_contexts,
            "recovery_bypass_used": False,
            "bypass_audit_record": None,
            "required_human_approvals": 0,
        }

    if bypass_requested:
        allowed_actors = owner_recovery.get("allowed_actors", [])
        audit_reason = event.get("recovery_audit_reason")
        ticket_ref = event.get("recovery_ticket_ref")
        if (
            owner_recovery.get("enabled") is True
            and isinstance(allowed_actors, list)
            and actor in allowed_actors
            and _valid_nonempty_str(audit_reason, 240)
            and _valid_nonempty_str(ticket_ref, 120)
        ):
            return {
                "decision": "allow_via_audited_recovery",
                "allowed": True,
                "reasons": [],
                "checked_contexts": checked_contexts,
                "recovery_bypass_used": True,
                "bypass_audit_record": {
                    "actor": actor,
                    "action": action,
                    "head_sha": head_sha,
                    "bypassed_reasons": list(reasons),
                    "recovery_audit_reason": audit_reason.strip(),
                    "recovery_ticket_ref": ticket_ref.strip(),
                },
                "required_human_approvals": 0,
            }
        reasons.append("unauthorized_bypass_blocked")

    return {
        "decision": "deny",
        "allowed": False,
        "reasons": reasons,
        "checked_contexts": checked_contexts,
        "recovery_bypass_used": False,
        "bypass_audit_record": None,
        "required_human_approvals": 0,
    }


def reconcile_privacy_status(privacy_status: dict[str, Any] | None) -> str:
    """Reconcile consumer privacy rollout without conflating PR/config with execution."""
    if privacy_status is None:
        return "unknown"
    if not isinstance(privacy_status, dict):
        return "unknown"
    state = privacy_status.get("state")
    if state == "executed_passed":
        if _valid_sha(privacy_status.get("head_sha")) and _valid_positive_int(privacy_status.get("run_id")):
            return "verified_executed"
        return "unverified_execution_evidence"
    if state == "executed_failed":
        return "executed_failed"
    if state == "configured_unexecuted":
        return "configured_not_executed"
    if state == "pr_open":
        return "pr_open_not_installed"
    if state == "blocked_installation":
        return "installation_blocked"
    if state == "absent":
        return "absent"
    return "unknown"


def _compute_drift_items(desired: dict[str, Any], observed: dict[str, Any]) -> list[str]:
    try:
        active = require_bool(observed.get("active"), "observed.active")
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("protection_active_state_unconfirmed") from exc
    if active is False:
        return ["protection_absent"]
    controls = desired["controls"]
    drift: list[str] = []
    try:
        require_nonbool_int(
            observed.get("required_human_approvals"),
            "observed.required_human_approvals",
            minimum=0,
            maximum=0,
        )
    except PolicyValidationError:
        drift.append("human_approval_nonzero")
    for flag in (
        "block_force_push",
        "block_branch_deletion",
        "require_conversation_resolution",
        "require_strict_status_checks",
        "protect_release_tags",
        "require_signed_tags",
        "require_signed_commits",
        "require_linear_history",
    ):
        if controls[flag] is True and observed.get(flag) is not True:
            drift.append(f"missing_control:{flag}")
    obs_checks = set(_normalize_check_list(observed.get("required_status_checks")))
    for ctx in controls["required_status_checks"]:
        if ctx not in obs_checks:
            drift.append(f"missing_required_check:{ctx}")
    return sorted(drift)


def evaluate_ruleset_drift(
    entry: dict[str, Any],
    profiles_doc: dict[str, Any],
    observed: dict[str, Any] | None,
    *,
    as_of: date | None = None,
    privacy_status: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate drift between desired F02 policy and observed live protection state."""
    today = as_of or date.today()
    privacy_gate = reconcile_privacy_status(privacy_status)
    expired_exceptions, upcoming_exceptions = exception_dates(entry, as_of=today)
    existing_for_render = (
        observed
        if isinstance(observed, dict) and observed.get("active") is True
        else None
    )
    policy = render_ruleset_policy(
        entry,
        profiles_doc,
        existing_protection=existing_for_render,
    )

    def _result(
        status: str,
        reason: str,
        *,
        blocker_kind: str | None = None,
        drift_items: list[str] | None = None,
    ) -> dict[str, Any]:
        return {
            "repository": policy["repository"],
            "profile": policy["profile"],
            "risk_tier": policy["risk_tier"],
            "status": status,
            "reason": reason,
            "blocker_kind": blocker_kind,
            "drift_items": sorted(drift_items or []),
            "expired_exceptions": sorted(expired_exceptions),
            "upcoming_exceptions": sorted(upcoming_exceptions),
            "preserved_stronger_controls": policy["preserved_stronger_controls"],
            "policy_conflicts": policy["policy_conflicts"],
            "privacy_gate_status": privacy_gate,
            "configuration_only": True,
            "live_enforcement_verified": False,
            "write_authorized": False,
            "_desired_policy": policy,
        }

    if isinstance(observed, dict) and (observed.get("archived") is True or observed.get("disabled") is True):
        return _result("not_applicable", "repository_archived_or_disabled")

    if policy["classification_required"]:
        return _result("held", "classification_required")

    if observed is None or not isinstance(observed, dict):
        return _result(
            "manual_external_blocker",
            "protection_observation_missing",
            blocker_kind="protection_observation_unavailable",
        )

    if observed.get("entitlement_blocked") is True:
        return _result(
            "manual_external_blocker",
            "plan_entitlement_does_not_support_rulesets",
            blocker_kind="plan_entitlement_unsupported",
        )

    rulesets_readable = observed.get("rulesets_readable")
    bp_readable = observed.get("branch_protection_readable")
    if rulesets_readable is False or bp_readable is False:
        if observed.get("http_status") in (401, 403):
            return _result(
                "manual_external_blocker",
                "github_app_lacks_administration_read",
                blocker_kind="github_app_admin_permission_limited",
            )
        return _result(
            "manual_external_blocker",
            "protection_read_incomplete",
            blocker_kind="protection_observation_unavailable",
        )

    try:
        assert_closed_gate_prerequisites(
            observed,
            required_gates=("rulesets_readable", "branch_protection_readable"),
            closed_statuses=(),
        )
    except PolicyValidationError:
        return _result(
            "manual_external_blocker",
            "protection_readability_unconfirmed",
            blocker_kind="protection_observation_unavailable",
        )

    try:
        require_bool(observed.get("active"), "observed.active")
    except PolicyValidationError:
        return _result(
            "manual_external_blocker",
            "protection_active_state_unconfirmed",
            blocker_kind="protection_observation_unavailable",
        )

    drift_items = _compute_drift_items(policy, observed)

    if not drift_items:
        if privacy_gate == "installation_blocked":
            return _result(
                "manual_external_blocker",
                "privacy_workflow_installation_blocked",
                blocker_kind="privacy_installation_blocked",
            )
        return _result("aligned", "configuration_aligned_not_live_canary_verified")

    if active_exception(entry, "ruleset", as_of=today):
        return _result(
            "exception_active",
            "active_dated_ruleset_exception",
            drift_items=drift_items,
        )

    if observed.get("admin_write_permitted") is False:
        return _result(
            "manual_external_blocker",
            "github_app_lacks_administration_write",
            blocker_kind="admin_write_permission_required",
            drift_items=drift_items,
        )

    return _result(
        "drifted",
        "ruleset_controls_drifted_or_absent",
        drift_items=drift_items,
    )


def _strip_internal(evaluation: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in evaluation.items() if not k.startswith("_")}


def generate_enforcement_plan(
    registry_doc: dict[str, Any],
    profiles_doc: dict[str, Any],
    observations_by_repo: dict[str, Any],
    *,
    as_of: date,
    limit: int = 25,
    privacy_by_repo: dict[str, Any] | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Generate a schema-validated, bounded, dry-run risk-tiered F02 enforcement plan."""
    try:
        require_nonbool_int(limit, "limit", minimum=1, maximum=MAX_LIMIT)
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("invalid_limit") from exc
    if not isinstance(as_of, date):
        raise EnforcementPolicyError("invalid_as_of_date")
    if not isinstance(registry_doc, dict) or not isinstance(registry_doc.get("repositories"), list):
        raise EnforcementPolicyError("invalid_registry_document")
    if not isinstance(observations_by_repo, dict):
        raise EnforcementPolicyError("invalid_observations_document")
    if privacy_by_repo is not None and not isinstance(privacy_by_repo, dict):
        raise EnforcementPolicyError("invalid_privacy_document")

    rows = registry_doc["repositories"]
    if len(rows) > MAX_REPOSITORIES:
        raise EnforcementPolicyError("repository_budget_exceeded")

    _extract_defaults(profiles_doc)
    seen: set[str] = set()
    aligned: list[dict[str, Any]] = []
    drifted_candidates: list[dict[str, Any]] = []
    blockers: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []
    held: list[dict[str, Any]] = []
    not_applicable: list[dict[str, Any]] = []

    tier_counts = {tier: 0 for tier in RISK_TIER_ORDER}
    privacy_counts: dict[str, int] = {}

    for entry in rows:
        if not isinstance(entry, dict) or not _valid_repo_name(entry.get("repository")):
            raise EnforcementPolicyError("invalid_repository_entry")
        repo_name = entry["repository"]
        folded = repo_name.casefold()
        if folded in seen:
            raise EnforcementPolicyError("duplicate_repository_entry")
        seen.add(folded)

        obs = observations_by_repo.get(repo_name)
        priv = privacy_by_repo.get(repo_name) if privacy_by_repo else None
        evaluation = evaluate_ruleset_drift(
            entry,
            profiles_doc,
            obs,
            as_of=as_of,
            privacy_status=priv,
        )
        tier_counts[evaluation["risk_tier"]] += 1
        pgate = evaluation["privacy_gate_status"]
        privacy_counts[pgate] = privacy_counts.get(pgate, 0) + 1

        status = evaluation["status"]
        if status == "aligned":
            aligned.append(_strip_internal(evaluation))
        elif status == "drifted":
            rollback_sha = digest(obs) if isinstance(obs, dict) and obs.get("active") is True else None
            drifted_candidates.append(
                {
                    "repository": evaluation["repository"],
                    "profile": evaluation["profile"],
                    "risk_tier": evaluation["risk_tier"],
                    "drift_items": evaluation["drift_items"],
                    "preserved_stronger_controls": evaluation["preserved_stronger_controls"],
                    "policy_conflicts": evaluation["policy_conflicts"],
                    "privacy_gate_status": evaluation["privacy_gate_status"],
                    "desired_policy": evaluation["_desired_policy"],
                    "rollback_snapshot_sha256": rollback_sha,
                    "preconditions": list(DEFAULT_PRECONDITIONS),
                    "write_authorized": False,
                }
            )
        elif status == "manual_external_blocker":
            blockers.append(_strip_internal(evaluation))
        elif status == "exception_active":
            exceptions.append(_strip_internal(evaluation))
        elif status == "held":
            held.append(_strip_internal(evaluation))
        elif status == "not_applicable":
            not_applicable.append(_strip_internal(evaluation))
        else:
            raise EnforcementPolicyError("unexpected_evaluation_status")

    tier_order_key = lambda item: (RISK_TIER_ORDER.index(item["risk_tier"]), item["repository"].casefold())
    drifted_candidates.sort(key=tier_order_key)
    aligned.sort(key=tier_order_key)
    blockers.sort(key=tier_order_key)
    exceptions.sort(key=tier_order_key)
    held.sort(key=tier_order_key)
    not_applicable.sort(key=tier_order_key)

    planned = drifted_candidates[:limit]
    deferred = max(0, len(drifted_candidates) - limit)

    body = {
        "schema_version": SCHEMA_VERSION,
        "mode": "dry_run",
        "write_authorized": False,
        "live_enforcement_verified": False,
        "human_approval_required": 0,
        "as_of": as_of.isoformat(),
        "batch_limit": limit,
        "repository_count": len(rows),
        "deferred_update_count": deferred,
        "counts": {
            "aligned": len(aligned),
            "drifted": len(drifted_candidates),
            "manual_external_blocker": len(blockers),
            "exception_active": len(exceptions),
            "held": len(held),
            "not_applicable": len(not_applicable),
            "by_risk_tier": tier_counts,
            "by_privacy_gate": dict(sorted(privacy_counts.items())),
        },
        "planned_dry_run_updates": planned,
        "aligned_repositories": aligned,
        "manual_external_blockers": blockers,
        "active_exceptions": exceptions,
        "held_repositories": held,
        "not_applicable_repositories": not_applicable,
    }
    payload = {**body, "plan_sha256": digest(body)}
    target_schema = schema_path or DEFAULT_SCHEMA_PATH
    schema_check(payload, target_schema)
    return payload


def _assert_disjoint_paths(inputs: list[Path], output: Path | None) -> None:
    if output is None:
        return
    all_paths = [*inputs, output]
    if len({p.resolve() for p in all_paths}) != len(all_paths) or any(
        a.exists() and b.exists() and a.samefile(b)
        for idx, a in enumerate(all_paths)
        for b in all_paths[idx + 1 :]
    ):
        raise EnforcementPolicyError("overlapping_input_or_output")


def _write_output(path: Path | None, payload: dict[str, Any]) -> None:
    rendered = json.dumps(payload, indent=2) + "\n"
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="F02 offline risk-tiered ruleset renderer, merge-gate simulator, and dry-run planner."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_render = sub.add_parser("render", help="Render desired F02 ruleset policy for one repository.")
    p_render.add_argument("--registry", type=Path, required=True)
    p_render.add_argument("--profiles", type=Path, required=True)
    p_render.add_argument("--repository", required=True)
    p_render.add_argument("--observed", type=Path)
    p_render.add_argument("--output", type=Path)

    p_gate = sub.add_parser("evaluate-gate", help="Evaluate a PR/branch event against a rendered F02 policy.")
    p_gate.add_argument("--policy", type=Path, required=True)
    p_gate.add_argument("--event", type=Path, required=True)
    p_gate.add_argument("--output", type=Path)

    p_plan = sub.add_parser("plan", help="Generate a schema-validated dry-run F02 enforcement plan.")
    p_plan.add_argument("--registry", type=Path, required=True)
    p_plan.add_argument("--profiles", type=Path, required=True)
    p_plan.add_argument("--observations", type=Path, required=True)
    p_plan.add_argument("--privacy", type=Path)
    p_plan.add_argument("--as-of", required=True, help="ISO date YYYY-MM-DD")
    p_plan.add_argument("--limit", type=int, default=25)
    p_plan.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            inputs = [args.registry, args.profiles] + ([args.observed] if args.observed else [])
            _assert_disjoint_paths(inputs, args.output)
            reg = _load_json_bounded(args.registry)
            profiles = _load_json_bounded(args.profiles)
            observed = _load_json_bounded(args.observed) if args.observed else None
            matches = [
                row
                for row in reg.get("repositories", [])
                if isinstance(row, dict) and row.get("repository") == args.repository
            ]
            if len(matches) != 1:
                raise EnforcementPolicyError("repository_not_found")
            payload = render_ruleset_policy(matches[0], profiles, existing_protection=observed)
            _write_output(args.output, payload)
            print(json.dumps({"repository": payload["repository"], "risk_tier": payload["risk_tier"], "policy_sha256": payload["policy_sha256"]}))
            return 0

        if args.command == "evaluate-gate":
            _assert_disjoint_paths([args.policy, args.event], args.output)
            policy = _load_json_bounded(args.policy)
            event = _load_json_bounded(args.event)
            verdict = evaluate_pr_merge_gate(policy, event)
            _write_output(args.output, verdict)
            print(json.dumps(verdict))
            return 0 if verdict["allowed"] else 1

        if args.command == "plan":
            inputs = [args.registry, args.profiles, args.observations] + ([args.privacy] if args.privacy else [])
            _assert_disjoint_paths(inputs, args.output)
            reg = _load_json_bounded(args.registry)
            profiles = _load_json_bounded(args.profiles)
            observations = _load_json_bounded(args.observations)
            privacy = _load_json_bounded(args.privacy) if args.privacy else None
            as_of = date.fromisoformat(args.as_of)
            payload = generate_enforcement_plan(
                reg,
                profiles,
                observations,
                as_of=as_of,
                limit=args.limit,
                privacy_by_repo=privacy,
            )
            _write_output(args.output, payload)
            print(
                json.dumps(
                    {
                        "mode": payload["mode"],
                        "write_authorized": payload["write_authorized"],
                        "live_enforcement_verified": payload["live_enforcement_verified"],
                        "repository_count": payload["repository_count"],
                        "counts": payload["counts"],
                        "plan_sha256": payload["plan_sha256"],
                    },
                    indent=2,
                )
            )
            return 0
        raise EnforcementPolicyError("unknown_command")
    except (ValueError, OSError, RecursionError) as exc:
        print(
            json.dumps(
                {
                    "mode": "dry_run",
                    "status": "held_invalid_input",
                    "reason": str(exc) if isinstance(exc, EnforcementPolicyError) else "validation_failed",
                    "write_authorized": False,
                    "live_enforcement_verified": False,
                }
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
