#!/usr/bin/env python3
"""F02 deterministic risk-tiered ruleset policy renderer, merge-gate evaluator,
external-blocker & exception/rollback audit validator, and offline simulation
and conflict-free batch planner.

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

from audit_estate_conformance import exception_dates, inherited_profile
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
CONTRACT_ID = "f02-fail-closed-enforcement-contract-v1"
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "enforcement-policy.schema.json"
RISK_TIER_ORDER = ("high_risk", "published", "baseline", "unclassified")
ACTIVATABLE_RISK_TIERS = ("high_risk", "published", "baseline")
RISK_RANK = {tier: idx for idx, tier in enumerate(reversed(RISK_TIER_ORDER))}
VALID_VISIBILITIES = ("public", "private", "internal")
VALID_OWNER_TYPES = ("User", "Organization")
VALID_BLOCKER_KINDS = frozenset(
    {
        "github_app_admin_permission_limited",
        "admin_write_permission_required",
        "plan_entitlement_unsupported",
        "protection_observation_unavailable",
        "privacy_installation_blocked",
    }
)
USER_OWNED_UNSUPPORTED_FEATURES = frozenset(
    {
        "merge_queue",
        "organization_ruleset",
        "custom_repository_roles",
        "team_bypass_actor",
    }
)
FABRICATED_SUCCESS_STATUSES = frozenset({"applied", "success", "enforced", "verified", "live"})
REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_REPOSITORIES = 10_000
MAX_LIMIT = 100
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_GLOB_LENGTH = 200

SUPPLY_CHAIN_TO_CHECKS = {
    "dependency_review": "dependency-review",
    "codeql": "codeql",
}

SKIPPED_OR_CANCELLED_CONCLUSIONS = frozenset({"skipped", "cancelled", "neutral"})
NON_BYPASSABLE_CHECK_STATUSES = (
    "queued",
    "in_progress",
    "pending",
    "waiting",
    "not_started",
    "requested",
)
NON_BYPASSABLE_CHECK_CONCLUSIONS = (
    "skipped",
    "cancelled",
    "neutral",
    "failure",
    "timed_out",
    "action_required",
    "stale",
)
DEFAULT_PRECONDITIONS = (
    "verify exact repository identity and live default-branch ruleset readback",
    "verify canary allow and deny merge-gate outcomes on representative PRs",
    "preserve all repository-local stronger controls without silent downgrade",
    "confirm zero mandatory human approvals and audited owner recovery path",
)
DEFAULT_ROLLBACK_VERIFICATION_STEPS = (
    "read back default-branch rulesets and verify pre-change snapshot digest or ruleset removal",
    "confirm force-push and branch-deletion protections remain intact",
    "record rollback completion and rationale in the action audit log",
)
SIM_DEFAULT_HEAD_SHA = "1" * 40
SIM_DEFAULT_STALE_SHA = "2" * 40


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


def _valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and SHA256_PATTERN.fullmatch(value) is not None


def _parse_strict_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or ISO_DATE_PATTERN.fullmatch(value) is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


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
        if not _valid_nonempty_str(item) or item != item.strip() or not item.isprintable():
            raise EnforcementPolicyError("invalid_required_check_name")
        cleaned.add(item)
    return sorted(cleaned)


def _normalize_feature_list(values: Any) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise EnforcementPolicyError("invalid_requested_features")
    out: set[str] = set()
    for item in values:
        if not _valid_nonempty_str(item, 120):
            raise EnforcementPolicyError("invalid_requested_feature_name")
        out.add(item.strip().lower())
    return sorted(out)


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
        if "require_code_owner_review" in ruleset_defaults:
            if (
                require_bool(
                    ruleset_defaults.get("require_code_owner_review"),
                    "defaults.ruleset.require_code_owner_review",
                )
                is not False
            ):
                raise EnforcementPolicyError("codeowners_review_forbidden")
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


@functools.lru_cache(maxsize=32)
def _compile_definition_schema(resolved_path: str, mtime_ns: int, definition_name: str) -> Any:
    import fastjsonschema

    schema = json.loads(Path(resolved_path).read_text(encoding="utf-8"))
    if re.search(r'"\$ref"\s*:\s*"(?!#)', json.dumps(schema)):
        raise EnforcementPolicyError("remote_schema_reference")
    definitions = schema.get("definitions", {})
    if definition_name not in definitions:
        raise EnforcementPolicyError("unknown_schema_definition")
    subschema = {
        "$schema": schema.get("$schema", "http://json-schema.org/draft-07/schema#"),
        "definitions": definitions,
        "$ref": f"#/definitions/{definition_name}",
    }
    return fastjsonschema.compile(subschema, use_default=False)


def _validate_against_definition(
    payload: Any,
    definition_name: str,
    *,
    schema_path: Path | None = None,
) -> bool:
    if not isinstance(payload, dict):
        return False
    target_schema = (schema_path or DEFAULT_SCHEMA_PATH).resolve()
    try:
        import fastjsonschema
    except ImportError:
        return False
    try:
        validator = _compile_definition_schema(
            str(target_schema),
            target_schema.stat().st_mtime_ns,
            definition_name,
        )
        validator(payload)
    except (fastjsonschema.JsonSchemaException, OSError, ValueError, KeyError, TypeError):
        return False
    return True


def _compile_policy_schema(resolved_path: str, mtime_ns: int) -> Any:
    return _compile_definition_schema(resolved_path, mtime_ns, "ruleset_policy")


def build_enforcement_contract(
    profiles_doc: dict[str, Any],
    assurance_controls_doc: dict[str, Any] | None = None,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Build and validate the executable fail-closed F02 contract per risk tier & archetype."""
    _, supply_profiles, profiles = _extract_defaults(profiles_doc)

    if assurance_controls_doc is not None:
        if not isinstance(assurance_controls_doc, dict):
            raise EnforcementPolicyError("invalid_assurance_controls_document")
        try:
            if (
                require_bool(
                    assurance_controls_doc.get("solo_maintainer"),
                    "assurance_controls.solo_maintainer",
                )
                is not True
            ):
                raise EnforcementPolicyError("sole_developer_policy_violation")
            require_nonbool_int(
                assurance_controls_doc.get("human_approval_required"),
                "assurance_controls.human_approval_required",
                minimum=0,
                maximum=0,
            )
        except PolicyValidationError as exc:
            raise EnforcementPolicyError("sole_developer_policy_violation") from exc
        controls_map = assurance_controls_doc.get("controls")
        if isinstance(controls_map, dict) and "risk_tiered_enforcement" in controls_map:
            rte = controls_map["risk_tiered_enforcement"]
            if not isinstance(rte, dict):
                raise EnforcementPolicyError("invalid_assurance_controls_document")
            try:
                require_nonbool_int(
                    rte.get("human_approval_required"),
                    "risk_tiered_enforcement.human_approval_required",
                    minimum=0,
                    maximum=0,
                )
                if (
                    require_bool(
                        rte.get("require_code_owner_review"),
                        "risk_tiered_enforcement.require_code_owner_review",
                    )
                    is not False
                ):
                    raise EnforcementPolicyError("codeowners_review_forbidden")
                if (
                    require_bool(
                        rte.get("write_activation_authorized"),
                        "risk_tiered_enforcement.write_activation_authorized",
                    )
                    is not False
                ):
                    raise EnforcementPolicyError("write_activation_not_authorized")
                if (
                    require_bool(
                        rte.get("live_enforcement_verified"),
                        "risk_tiered_enforcement.live_enforcement_verified",
                    )
                    is not False
                ):
                    raise EnforcementPolicyError("live_enforcement_not_verified")
            except PolicyValidationError as exc:
                raise EnforcementPolicyError("invalid_assurance_controls_document") from exc

    risk_tiers: dict[str, dict[str, Any]] = {}
    for tier in RISK_TIER_ORDER:
        supply_key = "none" if tier == "unclassified" else tier
        if supply_key not in supply_profiles or not isinstance(supply_profiles[supply_key], list):
            raise EnforcementPolicyError("unknown_supply_chain_profile")
        mapped_checks = sorted(
            {
                SUPPLY_CHAIN_TO_CHECKS[c]
                for c in supply_profiles[supply_key]
                if c in SUPPLY_CHAIN_TO_CHECKS
            }
        )
        risk_tiers[tier] = {
            "risk_tier": tier,
            "required_human_approvals": 0,
            "require_code_owner_review": False,
            "block_force_push": True,
            "block_branch_deletion": True,
            "require_conversation_resolution": True,
            "require_strict_status_checks": True,
            "reject_stale_head_sha": True,
            "reject_non_success_checks": True,
            "baseline_supply_chain_checks": mapped_checks,
            "protect_release_tags": tier in ("published", "high_risk"),
            "require_signed_tags": tier == "high_risk",
            "owner_recovery_mode": "repository_admin_audited_only",
            "eligible_for_activation": tier != "unclassified",
        }

    archetypes: dict[str, dict[str, Any]] = {}
    for profile_name in sorted(profiles):
        resolved = _resolve_profile_safe(profile_name, profiles)
        synthetic_entry = {
            "repository": f"edithatogo/contract-{profile_name}",
            "visibility": "public",
            "profile": profile_name,
            "default_branch": "main",
            "sole_developer": True,
            "mandatory_human_approvals": 0,
            "supply_chain_profile": resolved.get("supply_chain", "baseline"),
        }
        rendered = render_ruleset_policy(synthetic_entry, profiles_doc)
        archetypes[profile_name] = {
            "profile": profile_name,
            "default_risk_tier": rendered["risk_tier"],
            "classification_required": rendered["classification_required"],
            "required_status_checks": rendered["controls"]["required_status_checks"],
            "protect_release_tags": rendered["controls"]["protect_release_tags"],
            "require_signed_tags": rendered["controls"]["require_signed_tags"],
            "required_human_approvals": 0,
            "require_code_owner_review": False,
        }

    body = {
        "schema_version": SCHEMA_VERSION,
        "contract_id": CONTRACT_ID,
        "solo_maintainer": True,
        "human_approval_required": 0,
        "require_code_owner_review": False,
        "write_activation_authorized": False,
        "live_enforcement_verified": False,
        "immutable_evidence_binding": True,
        "non_bypassable_check_statuses": list(NON_BYPASSABLE_CHECK_STATUSES),
        "non_bypassable_check_conclusions": list(NON_BYPASSABLE_CHECK_CONCLUSIONS),
        "risk_tiers": risk_tiers,
        "archetypes": archetypes,
    }
    contract = {**body, "contract_sha256": digest(body)}
    return validate_enforcement_contract(contract, schema_path=schema_path)


def validate_enforcement_contract(
    contract: Any,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Validate an F02 enforcement contract fail-closed including immutable digest binding."""
    if not isinstance(contract, dict):
        raise EnforcementPolicyError("invalid_enforcement_contract")
    if not _validate_against_definition(contract, "enforcement_contract", schema_path=schema_path):
        raise EnforcementPolicyError("invalid_enforcement_contract_schema")
    try:
        require_nonbool_int(
            contract.get("human_approval_required"),
            "contract.human_approval_required",
            minimum=0,
            maximum=0,
        )
        if require_bool(contract.get("require_code_owner_review"), "contract.require_code_owner_review") is not False:
            raise EnforcementPolicyError("codeowners_review_forbidden")
        if require_bool(contract.get("write_activation_authorized"), "contract.write_activation_authorized") is not False:
            raise EnforcementPolicyError("write_activation_not_authorized")
        if require_bool(contract.get("live_enforcement_verified"), "contract.live_enforcement_verified") is not False:
            raise EnforcementPolicyError("live_enforcement_not_verified")
        assert_closed_gate_prerequisites(
            contract,
            required_gates=("solo_maintainer", "immutable_evidence_binding"),
            closed_statuses=(),
        )
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("invalid_enforcement_contract") from exc

    body = {k: v for k, v in contract.items() if k != "contract_sha256"}
    if contract.get("contract_sha256") != digest(body):
        raise EnforcementPolicyError("contract_digest_mismatch")

    for tier_name, tier_spec in contract["risk_tiers"].items():
        if tier_spec["risk_tier"] != tier_name:
            raise EnforcementPolicyError("risk_tier_key_mismatch")
        if tier_name == "unclassified" and tier_spec["eligible_for_activation"] is not False:
            raise EnforcementPolicyError("unclassified_tier_cannot_activate")
        if tier_name == "high_risk" and (
            tier_spec["protect_release_tags"] is not True or tier_spec["require_signed_tags"] is not True
        ):
            raise EnforcementPolicyError("high_risk_tag_protection_weakened")
        if tier_name == "published" and tier_spec["protect_release_tags"] is not True:
            raise EnforcementPolicyError("published_tag_protection_weakened")
    return contract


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
    if "require_code_owner_review" in entry:
        try:
            if require_bool(entry.get("require_code_owner_review"), "entry.require_code_owner_review") is not False:
                raise EnforcementPolicyError("codeowners_review_forbidden")
        except PolicyValidationError as exc:
            raise EnforcementPolicyError("codeowners_review_forbidden") from exc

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

    # Resolve only central logical requirements. Never rename observed local
    # checks or explicit additions, and never alias two controls to one job.
    bindings = profiles_doc.get("required_check_contexts", {})
    if not isinstance(bindings, dict) or any(
        not _valid_repo_name(slug) or slug != slug.lower() for slug in bindings
    ):
        raise EnforcementPolicyError("invalid_required_check_contexts")
    names = bindings.get(repo.lower(), {})
    if not isinstance(names, dict) or not names.keys() <= baseline_checks:
        raise EnforcementPolicyError("invalid_required_check_contexts")
    contexts = set(_normalize_check_list([names.get(check, check) for check in baseline_checks]))
    if len(contexts) != len(baseline_checks):
        raise EnforcementPolicyError("colliding_required_check_contexts")
    baseline_checks = contexts
    baseline_checks.update(_normalize_check_list(extra_required_checks))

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
        if existing_protection.get("require_code_owner_review") is True:
            policy_conflicts.append("existing_codeowners_review_conflict")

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
            "require_code_owner_review": False,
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


def _validate_rendered_policy(policy: Any, *, schema_path: Path | None = None) -> bool:
    """Validate the complete rendered F02 policy contract and immutable digest before gate evaluation."""
    if not _validate_against_definition(policy, "ruleset_policy", schema_path=schema_path):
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
        or not _valid_sha256(policy.get("policy_sha256"))
    ):
        return False

    # Verify immutable evidence binding.
    policy_body = {k: v for k, v in policy.items() if k != "policy_sha256"}
    if policy["policy_sha256"] != digest(policy_body):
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
        if require_bool(controls.get("require_code_owner_review"), "controls.require_code_owner_review") is not False:
            return False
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
    try:
        if req_checks != _normalize_check_list(req_checks):
            return False
    except EnforcementPolicyError:
        return False

    # Verify embedded GitHub ruleset payload matches solo-maintainer and fail-closed invariants.
    gh_payload = policy["github_ruleset_payload"]
    gh_rules = gh_payload.get("rules")
    if not isinstance(gh_rules, list):
        return False
    rule_types = {r.get("type") for r in gh_rules if isinstance(r, dict)}
    if not {"deletion", "non_fast_forward", "pull_request", "required_status_checks"}.issubset(rule_types):
        return False
    for rule in gh_rules:
        if not isinstance(rule, dict):
            return False
        if rule.get("type") == "pull_request":
            params = rule.get("parameters")
            if not isinstance(params, dict):
                return False
            try:
                require_nonbool_int(
                    params.get("required_approving_review_count"),
                    "pull_request.required_approving_review_count",
                    minimum=0,
                    maximum=0,
                )
                if require_bool(params.get("require_code_owner_review"), "pull_request.require_code_owner_review") is not False:
                    return False
                if require_bool(params.get("required_review_thread_resolution"), "pull_request.required_review_thread_resolution") is not True:
                    return False
            except PolicyValidationError:
                return False
        elif rule.get("type") == "required_status_checks":
            params = rule.get("parameters")
            if not isinstance(params, dict):
                return False
            try:
                # Rendered controls and the embedded request must name the same checks.
                if params.get("required_status_checks") != [{"context": ctx} for ctx in req_checks]:
                    return False
                if require_bool(params.get("strict_required_status_checks_policy"), "required_status_checks.strict") is not True:
                    return False
            except PolicyValidationError:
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


def _evaluate_effective_controls_gate(
    controls: dict[str, Any],
    owner_recovery: dict[str, Any],
    event: dict[str, Any],
    *,
    require_nonempty_policy_checks: bool = True,
) -> dict[str, Any]:
    """Evaluate a merge/branch/tag event against concrete effective controls."""
    req_approvals = 0
    try:
        req_approvals = require_nonbool_int(
            controls.get("required_human_approvals", 0),
            "controls.required_human_approvals",
            minimum=0,
        )
    except PolicyValidationError:
        req_approvals = 0

    invalid_verdict = {
        "decision": "deny",
        "allowed": False,
        "reasons": ["invalid_gate_input"],
        "checked_contexts": [],
        "recovery_bypass_used": False,
        "bypass_audit_record": None,
        "required_human_approvals": req_approvals,
    }
    if not isinstance(controls, dict) or not isinstance(owner_recovery, dict) or not isinstance(event, dict):
        return invalid_verdict

    action = event.get("action")
    actor = event.get("actor")
    head_sha = event.get("head_sha")
    if (
        action not in ("merge_pr", "force_push", "delete_branch", "delete_tag", "update_tag")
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
    elif action == "delete_tag":
        if controls.get("protect_release_tags") is True:
            reasons.append("release_tag_deletion_blocked")
    elif action == "update_tag":
        if controls.get("protect_release_tags") is True:
            reasons.append("release_tag_update_blocked")
        if controls.get("require_signed_tags") is True and event.get("signed_tag_verified") is not True:
            reasons.append("unsigned_tag_blocked")
    else:
        checks = event.get("checks")
        try:
            event_approvals = require_nonbool_int(
                event.get("approval_count", 0),
                "event.approval_count",
                minimum=0,
            )
        except PolicyValidationError:
            return invalid_verdict
        if not isinstance(checks, list):
            return invalid_verdict

        if req_approvals > event_approvals:
            reasons.append("insufficient_human_approvals")
        if controls.get("require_code_owner_review") is True:
            reasons.append("codeowners_review_required_by_ruleset")

        if "require_code_owner_review" in event:
            try:
                if require_bool(event.get("require_code_owner_review"), "event.require_code_owner_review") is True:
                    reasons.append("codeowners_review_forbidden")
            except PolicyValidationError:
                return invalid_verdict

        if event.get("allow_skipped_checks") is True or event.get("skip_required_checks") is True:
            reasons.append("check_bypass_flag_forbidden")

        if "expected_head_sha" in event and event.get("expected_head_sha") is not None:
            if not _valid_sha(event.get("expected_head_sha")):
                return invalid_verdict
            if event["expected_head_sha"] != head_sha:
                reasons.append("stale_pr_head_sha")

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
        if not isinstance(required_contexts, list):
            reasons.append("missing_required_policy_checks")
        elif not required_contexts:
            if require_nonempty_policy_checks:
                reasons.append("missing_required_policy_checks")
        else:
            checks_by_context: dict[str, list[dict[str, Any]]] = {}
            for item in checks:
                if not isinstance(item, dict) or not _valid_nonempty_str(item.get("context"), 120):
                    return invalid_verdict
                checks_by_context.setdefault(item["context"], []).append(item)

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
                # Array order is not recency or proof of a superseding run.
                if len(exact_head) != 1:
                    reasons.append(f"ambiguous_required_check:{ctx}")
                    continue
                obs = exact_head[0]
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
            "required_human_approvals": req_approvals,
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
                "required_human_approvals": req_approvals,
            }
        reasons.append("unauthorized_bypass_blocked")

    return {
        "decision": "deny",
        "allowed": False,
        "reasons": reasons,
        "checked_contexts": checked_contexts,
        "recovery_bypass_used": False,
        "bypass_audit_record": None,
        "required_human_approvals": req_approvals,
    }


def evaluate_pr_merge_gate(policy: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    """Deterministically evaluate allow/deny merge-gate and branch/tag protection semantics."""
    if not _validate_rendered_policy(policy) or not isinstance(event, dict):
        return {
            "decision": "deny",
            "allowed": False,
            "reasons": ["invalid_gate_input"],
            "checked_contexts": [],
            "recovery_bypass_used": False,
            "bypass_audit_record": None,
            "required_human_approvals": 0,
        }
    return _evaluate_effective_controls_gate(
        policy["controls"],
        policy["owner_recovery"],
        event,
        require_nonempty_policy_checks=True,
    )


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


# ---------------------------------------------------------------------------
# Deliverable 4: Manual external blockers, exception audit, rollback plans,
# and anti-fabrication outcome claim validation
# ---------------------------------------------------------------------------


def _detect_entitlement_gap(
    entry: dict[str, Any],
    observed: dict[str, Any] | None,
    *,
    requested_features: list[str] | None = None,
) -> tuple[bool, str | None, str | None]:
    """Detect unsupported plan/account entitlements including User-owned Merge Queue."""
    owner_type: str | None = None
    if isinstance(observed, dict) and observed.get("owner_type") in VALID_OWNER_TYPES:
        owner_type = observed["owner_type"]
    elif entry.get("owner_type") in VALID_OWNER_TYPES:
        owner_type = entry["owner_type"]

    features: set[str] = set()
    if requested_features:
        features.update(_normalize_feature_list(requested_features))
    if isinstance(entry.get("requested_features"), list):
        features.update(_normalize_feature_list(entry.get("requested_features")))
    if isinstance(observed, dict):
        if isinstance(observed.get("requested_features"), list):
            features.update(_normalize_feature_list(observed.get("requested_features")))
        if isinstance(observed.get("unsupported_entitlements"), list):
            unsupported = _normalize_feature_list(observed.get("unsupported_entitlements"))
            if unsupported:
                return True, unsupported[0], owner_type
        if observed.get("entitlement_blocked") is True:
            feat = observed.get("entitlement_feature")
            feat_str = feat.strip() if _valid_nonempty_str(feat, 120) else "rulesets"
            return True, feat_str, owner_type

    if owner_type == "User":
        for feat in sorted(features):
            if feat in USER_OWNED_UNSUPPORTED_FEATURES:
                return True, feat, owner_type
    return False, None, owner_type


def build_manual_external_blocker_record(
    repository: str,
    blocker_kind: str,
    *,
    reason: str,
    owner: str,
    recorded_at: date,
    review_after: date | None = None,
    http_status: int | None = None,
    owner_type: str | None = None,
    entitlement_feature: str | None = None,
    authority_gap: str | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Create a schema-validated, dated, owned manual external blocker record."""
    if not _valid_repo_name(repository):
        raise EnforcementPolicyError("invalid_repository_name")
    if blocker_kind not in VALID_BLOCKER_KINDS:
        raise EnforcementPolicyError("invalid_blocker_kind")
    if not _valid_nonempty_str(owner, 100):
        raise EnforcementPolicyError("blocker_missing_owner")
    if not _valid_nonempty_str(reason, 240):
        raise EnforcementPolicyError("blocker_missing_reason")
    if not isinstance(recorded_at, date):
        raise EnforcementPolicyError("blocker_invalid_recorded_at")
    if review_after is not None:
        if not isinstance(review_after, date) or review_after < recorded_at:
            raise EnforcementPolicyError("blocker_invalid_review_after")
    if http_status is not None:
        try:
            require_nonbool_int(http_status, "http_status", minimum=100, maximum=599)
        except PolicyValidationError as exc:
            raise EnforcementPolicyError("invalid_http_status") from exc
    if owner_type is not None and owner_type not in VALID_OWNER_TYPES:
        raise EnforcementPolicyError("invalid_owner_type")
    if entitlement_feature is not None and not _valid_nonempty_str(entitlement_feature, 120):
        raise EnforcementPolicyError("invalid_entitlement_feature")
    gap_text = (authority_gap or reason).strip()
    if not _valid_nonempty_str(gap_text, 240):
        raise EnforcementPolicyError("blocker_missing_authority_gap")

    body = {
        "schema_version": SCHEMA_VERSION,
        "repository": repository,
        "blocker_kind": blocker_kind,
        "status": "blocked_external",
        "applied": False,
        "write_authorized": False,
        "owner": owner.strip(),
        "recorded_at": recorded_at.isoformat(),
        "review_after": review_after.isoformat() if review_after is not None else None,
        "reason": reason.strip(),
        "authority_gap": gap_text,
        "http_status": http_status,
        "owner_type": owner_type,
        "entitlement_feature": entitlement_feature.strip() if entitlement_feature is not None else None,
    }
    record = {**body, "evidence_sha256": digest(body)}
    return validate_manual_external_blocker_record(record, schema_path=schema_path)


def validate_manual_external_blocker_record(
    record: Any,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of a dated, owned manual external blocker record."""
    if not isinstance(record, dict):
        raise EnforcementPolicyError("invalid_blocker_record")
    if record.get("status") in FABRICATED_SUCCESS_STATUSES or record.get("applied") is True:
        raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap")
    if not _validate_against_definition(
        record,
        "manual_external_blocker_record",
        schema_path=schema_path,
    ):
        raise EnforcementPolicyError("invalid_blocker_record_schema")
    if _parse_strict_iso_date(record.get("recorded_at")) is None:
        raise EnforcementPolicyError("blocker_invalid_recorded_at")
    if record.get("review_after") is not None:
        rev = _parse_strict_iso_date(record.get("review_after"))
        rec = _parse_strict_iso_date(record.get("recorded_at"))
        if rev is None or rec is None or rev < rec:
            raise EnforcementPolicyError("blocker_invalid_review_after")
    try:
        if require_bool(record.get("applied"), "blocker.applied") is not False:
            raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap")
        if require_bool(record.get("write_authorized"), "blocker.write_authorized") is not False:
            raise EnforcementPolicyError("fabricated_success_without_write_authority")
        if record.get("http_status") is not None:
            require_nonbool_int(record.get("http_status"), "blocker.http_status", minimum=100, maximum=599)
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("invalid_blocker_record") from exc
    body = {k: v for k, v in record.items() if k != "evidence_sha256"}
    if record.get("evidence_sha256") != digest(body):
        raise EnforcementPolicyError("blocker_digest_mismatch")
    return record


def validate_enforcement_outcome_claim(
    claim: Any,
    observation: dict[str, Any] | None,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Reject any fabricated applied/success claim when authority or entitlement is absent."""
    if not isinstance(claim, dict):
        raise EnforcementPolicyError("invalid_outcome_claim")
    status = claim.get("status")
    if not _valid_nonempty_str(status, 64):
        raise EnforcementPolicyError("invalid_outcome_status")
    status_norm = status.strip().lower()
    claimed_applied = claim.get("applied") is True or status_norm in FABRICATED_SUCCESS_STATUSES

    if status_norm == "blocked_external":
        return validate_manual_external_blocker_record(claim, schema_path=schema_path)

    if claimed_applied:
        if claim.get("write_authorized") is not True:
            raise EnforcementPolicyError("fabricated_success_without_write_authority")
        if not isinstance(observation, dict):
            raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap")
        http_status = observation.get("http_status")
        if http_status is not None:
            try:
                code = require_nonbool_int(http_status, "observation.http_status", minimum=100, maximum=599)
            except PolicyValidationError as exc:
                raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap") from exc
            if code in (401, 403, 404, 422) or code < 200 or code >= 300:
                raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap")
        try:
            assert_closed_gate_prerequisites(
                observation,
                required_gates=(
                    "rulesets_readable",
                    "branch_protection_readable",
                    "admin_write_permitted",
                ),
                closed_statuses=(),
            )
        except PolicyValidationError as exc:
            raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap") from exc
        entitlement_gap, _, _ = _detect_entitlement_gap(
            {"owner_type": observation.get("owner_type")},
            observation,
            requested_features=claim.get("requested_features")
            if isinstance(claim.get("requested_features"), list)
            else None,
        )
        if entitlement_gap:
            raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap")
        if claim.get("blocker_kind") is not None:
            raise EnforcementPolicyError("fabricated_success_on_authority_or_entitlement_gap")
    return claim


def validate_exception_record(
    exception: Any,
    *,
    as_of: date,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Fail-closed validation of one exception requiring owner, rationale, and valid expiry."""
    if not isinstance(as_of, date):
        raise EnforcementPolicyError("invalid_as_of_date")
    if not isinstance(exception, dict):
        return False, ["exception_malformed"], {
            "control": "unknown",
            "owner": None,
            "rationale": None,
            "created_at": None,
            "expires_on": None,
        }

    reasons: list[str] = []
    raw_control = exception.get("control")
    control = raw_control.strip() if _valid_nonempty_str(raw_control, 120) else "unknown"
    if control == "unknown":
        reasons.append("exception_missing_control")

    raw_owner = exception.get("owner")
    owner = raw_owner.strip() if _valid_nonempty_str(raw_owner, 100) else None
    if owner is None:
        reasons.append("exception_missing_owner")

    raw_rationale = exception.get("reason") if "reason" in exception else exception.get("rationale")
    rationale = raw_rationale.strip() if _valid_nonempty_str(raw_rationale, 500) else None
    if rationale is None:
        reasons.append("exception_missing_rationale")

    raw_expiry = exception.get("review_after") if "review_after" in exception else exception.get("expires_on")
    parsed_expiry = _parse_strict_iso_date(raw_expiry)
    expires_on = parsed_expiry.isoformat() if parsed_expiry is not None else None
    if parsed_expiry is None:
        reasons.append("exception_invalid_expiry")
    elif parsed_expiry < as_of:
        reasons.append("exception_expired")

    created_at: str | None = None
    if "created_at" in exception and exception.get("created_at") is not None:
        parsed_created = _parse_strict_iso_date(exception.get("created_at"))
        if parsed_created is None:
            reasons.append("exception_invalid_created_at")
        else:
            created_at = parsed_created.isoformat()
            if parsed_expiry is not None and parsed_expiry < parsed_created:
                reasons.append("exception_expiry_before_creation")

    normalized = {
        "control": control,
        "owner": owner,
        "rationale": rationale,
        "created_at": created_at,
        "expires_on": expires_on,
    }
    return len(reasons) == 0, sorted(set(reasons)), normalized


def build_exception_audit_record(
    repository: str,
    exception: Any,
    *,
    as_of: date,
    drift_items: list[str] | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Create a schema-validated action-level audit record for an exception decision."""
    if not _valid_repo_name(repository):
        raise EnforcementPolicyError("invalid_repository_name")
    is_valid, reasons, norm = validate_exception_record(exception, as_of=as_of)
    if is_valid:
        action_type = "exception_grant"
        status = "active"
    else:
        action_type = "exception_reject"
        status = "expired" if reasons == ["exception_expired"] else "rejected_invalid"

    body = {
        "schema_version": SCHEMA_VERSION,
        "action_type": action_type,
        "repository": repository,
        "control": norm["control"],
        "status": status,
        "owner": norm["owner"],
        "rationale": norm["rationale"],
        "created_at": norm["created_at"],
        "expires_on": norm["expires_on"],
        "as_of": as_of.isoformat(),
        "rejection_reasons": reasons,
        "drift_items": sorted(drift_items or []),
        "write_authorized": False,
    }
    record = {**body, "audit_sha256": digest(body)}
    return validate_exception_audit_record(record, schema_path=schema_path)


def validate_exception_audit_record(
    record: Any,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of an exception audit record."""
    if not isinstance(record, dict):
        raise EnforcementPolicyError("invalid_exception_audit_record")
    if not _validate_against_definition(
        record,
        "exception_audit_record",
        schema_path=schema_path,
    ):
        raise EnforcementPolicyError("invalid_exception_audit_schema")
    as_of_date = _parse_strict_iso_date(record.get("as_of"))
    if as_of_date is None:
        raise EnforcementPolicyError("invalid_as_of_date")
    if record["status"] == "active":
        if record["action_type"] != "exception_grant":
            raise EnforcementPolicyError("exception_audit_status_mismatch")
        if not _valid_nonempty_str(record.get("owner"), 100):
            raise EnforcementPolicyError("exception_missing_owner")
        if not _valid_nonempty_str(record.get("rationale"), 500):
            raise EnforcementPolicyError("exception_missing_rationale")
        exp = _parse_strict_iso_date(record.get("expires_on"))
        if exp is None or exp < as_of_date:
            raise EnforcementPolicyError("exception_expired")
        if record.get("created_at") is not None:
            created_date = _parse_strict_iso_date(record.get("created_at"))
            if created_date is None:
                raise EnforcementPolicyError("exception_invalid_created_at")
            if exp < created_date:
                raise EnforcementPolicyError("exception_expiry_before_creation")
        if record.get("rejection_reasons"):
            raise EnforcementPolicyError("exception_audit_status_mismatch")
    else:
        if record["action_type"] != "exception_reject" or not record.get("rejection_reasons"):
            raise EnforcementPolicyError("exception_audit_status_mismatch")
    body = {k: v for k, v in record.items() if k != "audit_sha256"}
    if record.get("audit_sha256") != digest(body):
        raise EnforcementPolicyError("exception_audit_digest_mismatch")
    return record


def build_rollback_plan(
    desired_policy: dict[str, Any],
    observed: dict[str, Any] | None,
    *,
    recovery_owner: str | None = None,
    verification_steps: list[str] | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Build a schema-validated action-level rollback plan for a proposed ruleset update."""
    if not _validate_rendered_policy(desired_policy, schema_path=schema_path):
        raise EnforcementPolicyError("invalid_desired_policy")
    repo = desired_policy["repository"]
    owner = (recovery_owner or desired_policy["owner_recovery"]["allowed_actors"][0]).strip()
    if not _valid_nonempty_str(owner, 100):
        raise EnforcementPolicyError("rollback_missing_owner")
    prev_present = isinstance(observed, dict) and observed.get("active") is True
    prev_sha = digest(observed) if prev_present else None
    action = (
        "restore_previous_ruleset_snapshot"
        if prev_present
        else "remove_introduced_f02_ruleset"
    )
    steps = list(verification_steps) if verification_steps is not None else list(DEFAULT_ROLLBACK_VERIFICATION_STEPS)
    if not steps or any(not _valid_nonempty_str(s, 240) for s in steps):
        raise EnforcementPolicyError("rollback_missing_verification_steps")
    body = {
        "schema_version": SCHEMA_VERSION,
        "repository": repo,
        "default_branch": desired_policy["default_branch"],
        "previous_state_present": prev_present,
        "previous_snapshot_sha256": prev_sha,
        "rollback_action": action,
        "recovery_owner": owner,
        "proposed_policy_sha256": desired_policy["policy_sha256"],
        "verification_steps": [s.strip() for s in steps],
        "write_authorized": False,
    }
    plan = {**body, "rollback_plan_sha256": digest(body)}
    return validate_rollback_plan(plan, schema_path=schema_path)


def validate_rollback_plan(
    plan: Any,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of an action-level rollback plan."""
    if not isinstance(plan, dict):
        raise EnforcementPolicyError("invalid_rollback_plan")
    if not _validate_against_definition(plan, "rollback_plan_record", schema_path=schema_path):
        raise EnforcementPolicyError("invalid_rollback_plan_schema")
    try:
        prev_present = require_bool(plan.get("previous_state_present"), "rollback.previous_state_present")
        if require_bool(plan.get("write_authorized"), "rollback.write_authorized") is not False:
            raise EnforcementPolicyError("write_activation_not_authorized")
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("invalid_rollback_plan") from exc
    if prev_present:
        if not _valid_sha256(plan.get("previous_snapshot_sha256")):
            raise EnforcementPolicyError("rollback_missing_previous_snapshot")
        if plan.get("rollback_action") != "restore_previous_ruleset_snapshot":
            raise EnforcementPolicyError("rollback_action_mismatch")
    else:
        if plan.get("previous_snapshot_sha256") is not None:
            raise EnforcementPolicyError("rollback_unexpected_previous_snapshot")
        if plan.get("rollback_action") != "remove_introduced_f02_ruleset":
            raise EnforcementPolicyError("rollback_action_mismatch")
    body = {k: v for k, v in plan.items() if k != "rollback_plan_sha256"}
    if plan.get("rollback_plan_sha256") != digest(body):
        raise EnforcementPolicyError("rollback_digest_mismatch")
    return plan


def build_action_audit_record(
    action_type: str,
    repository: str,
    actor: str,
    recorded_at: date,
    rationale: str,
    status: str,
    details: dict[str, Any] | None = None,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Build a schema-validated immutable action-level audit record."""
    if not isinstance(recorded_at, date):
        raise EnforcementPolicyError("invalid_recorded_at")
    if not _valid_repo_name(repository):
        raise EnforcementPolicyError("invalid_repository_name")
    if not _valid_nonempty_str(actor, 100):
        raise EnforcementPolicyError("audit_missing_actor")
    if not _valid_nonempty_str(rationale, 500):
        raise EnforcementPolicyError("audit_missing_rationale")
    if not _valid_nonempty_str(status, 64):
        raise EnforcementPolicyError("audit_missing_status")
    body = {
        "schema_version": SCHEMA_VERSION,
        "action_type": action_type,
        "repository": repository,
        "actor": actor.strip(),
        "recorded_at": recorded_at.isoformat(),
        "rationale": rationale.strip(),
        "status": status.strip(),
        "write_authorized": False,
        "details": details if isinstance(details, dict) else {},
    }
    record = {**body, "audit_sha256": digest(body)}
    return validate_action_audit_record(record, schema_path=schema_path)


def validate_action_audit_record(
    record: Any,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of an action-level audit record."""
    if not isinstance(record, dict):
        raise EnforcementPolicyError("invalid_action_audit_record")
    if not _validate_against_definition(record, "action_audit_record", schema_path=schema_path):
        raise EnforcementPolicyError("invalid_action_audit_schema")
    if _parse_strict_iso_date(record.get("recorded_at")) is None:
        raise EnforcementPolicyError("invalid_recorded_at")
    body = {k: v for k, v in record.items() if k != "audit_sha256"}
    if record.get("audit_sha256") != digest(body):
        raise EnforcementPolicyError("action_audit_digest_mismatch")
    return record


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
    if "require_code_owner_review" in observed:
        try:
            if require_bool(observed.get("require_code_owner_review"), "observed.require_code_owner_review") is True:
                drift.append("codeowners_review_enabled")
        except PolicyValidationError:
            drift.append("codeowners_review_invalid")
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
    requested_features: list[str] | None = None,
    extra_required_checks: list[str] | None = None,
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
        extra_required_checks=extra_required_checks,
    )
    repo = policy["repository"]
    default_owner = (
        entry["owner"].strip()
        if _valid_nonempty_str(entry.get("owner"), 100)
        else repo.split("/", 1)[0]
    )

    # Audit every ruleset exception strictly (owner + rationale + unexpired review_after).
    invalid_exceptions: list[str] = []
    ruleset_exception_audits: list[dict[str, Any]] = []
    valid_active_ruleset_audit: dict[str, Any] | None = None
    raw_exceptions = entry.get("exceptions")
    if isinstance(raw_exceptions, list):
        for exc in raw_exceptions:
            if not isinstance(exc, dict) or exc.get("control") != "ruleset":
                continue
            audit_rec = build_exception_audit_record(repo, exc, as_of=today)
            ruleset_exception_audits.append(audit_rec)
            if audit_rec["status"] == "active" and valid_active_ruleset_audit is None:
                valid_active_ruleset_audit = audit_rec
            elif audit_rec["status"] == "rejected_invalid":
                invalid_exceptions.extend(audit_rec["rejection_reasons"])

    invalid_exceptions = sorted(set(invalid_exceptions))

    def _result(
        status: str,
        reason: str,
        *,
        blocker_kind: str | None = None,
        drift_items: list[str] | None = None,
        http_status: int | None = None,
        owner_type: str | None = None,
        entitlement_feature: str | None = None,
        authority_gap: str | None = None,
        exception_audit: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        blocker_record = None
        if status == "manual_external_blocker" and blocker_kind is not None:
            blocker_record = build_manual_external_blocker_record(
                repo,
                blocker_kind,
                reason=reason,
                owner=default_owner,
                recorded_at=today,
                http_status=http_status,
                owner_type=owner_type,
                entitlement_feature=entitlement_feature,
                authority_gap=authority_gap or reason,
            )
        out: dict[str, Any] = {
            "repository": repo,
            "profile": policy["profile"],
            "risk_tier": policy["risk_tier"],
            "status": status,
            "reason": reason,
            "blocker_kind": blocker_kind,
            "drift_items": sorted(drift_items or []),
            "expired_exceptions": sorted(expired_exceptions),
            "upcoming_exceptions": sorted(upcoming_exceptions),
            "invalid_exceptions": invalid_exceptions,
            "preserved_stronger_controls": policy["preserved_stronger_controls"],
            "policy_conflicts": policy["policy_conflicts"],
            "privacy_gate_status": privacy_gate,
            "blocker_record": blocker_record,
            "exception_audit_record": exception_audit,
            "configuration_only": True,
            "live_enforcement_verified": False,
            "write_authorized": False,
            "_desired_policy": policy,
            "_exception_audit_records": ruleset_exception_audits,
        }
        return out

    if isinstance(observed, dict) and (observed.get("archived") is True or observed.get("disabled") is True):
        return _result("not_applicable", "repository_archived_or_disabled")

    if policy["classification_required"]:
        return _result("held", "classification_required")

    if observed is None or not isinstance(observed, dict):
        return _result(
            "manual_external_blocker",
            "protection_observation_missing",
            blocker_kind="protection_observation_unavailable",
            authority_gap="missing_branch_and_ruleset_observation",
        )

    obs_http: int | None = None
    if observed.get("http_status") is not None:
        try:
            obs_http = require_nonbool_int(observed.get("http_status"), "observed.http_status", minimum=100, maximum=599)
        except PolicyValidationError:
            obs_http = None

    entitlement_gap, entitlement_feat, owner_type = _detect_entitlement_gap(
        entry,
        observed,
        requested_features=requested_features,
    )
    if entitlement_gap:
        reason_str = (
            f"user_owned_entitlement_unsupported:{entitlement_feat}"
            if owner_type == "User" and entitlement_feat in USER_OWNED_UNSUPPORTED_FEATURES
            else "plan_entitlement_does_not_support_rulesets"
        )
        return _result(
            "manual_external_blocker",
            reason_str,
            blocker_kind="plan_entitlement_unsupported",
            http_status=obs_http,
            owner_type=owner_type,
            entitlement_feature=entitlement_feat,
            authority_gap=reason_str,
        )

    rulesets_readable = observed.get("rulesets_readable")
    bp_readable = observed.get("branch_protection_readable")
    if rulesets_readable is False or bp_readable is False:
        if obs_http in (401, 403):
            return _result(
                "manual_external_blocker",
                "github_app_lacks_administration_read",
                blocker_kind="github_app_admin_permission_limited",
                http_status=obs_http,
                owner_type=owner_type,
                authority_gap="administration_read_forbidden_http_401_403",
            )
        return _result(
            "manual_external_blocker",
            "protection_read_incomplete",
            blocker_kind="protection_observation_unavailable",
            http_status=obs_http,
            owner_type=owner_type,
            authority_gap="incomplete_protection_read",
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
            http_status=obs_http,
            owner_type=owner_type,
            authority_gap="protection_readability_unconfirmed",
        )

    try:
        require_bool(observed.get("active"), "observed.active")
    except PolicyValidationError:
        return _result(
            "manual_external_blocker",
            "protection_active_state_unconfirmed",
            blocker_kind="protection_observation_unavailable",
            http_status=obs_http,
            owner_type=owner_type,
            authority_gap="protection_active_state_unconfirmed",
        )

    drift_items = _compute_drift_items(policy, observed)

    if not drift_items:
        if privacy_gate == "installation_blocked":
            return _result(
                "manual_external_blocker",
                "privacy_workflow_installation_blocked",
                blocker_kind="privacy_installation_blocked",
                http_status=obs_http,
                owner_type=owner_type,
                authority_gap="privacy_workflow_installation_blocked",
            )
        return _result("aligned", "configuration_aligned_not_live_canary_verified")

    if valid_active_ruleset_audit is not None:
        # Rebuild exception audit binding the concrete observed drift_items.
        active_exc_raw = next(
            exc
            for exc in (entry.get("exceptions") or [])
            if isinstance(exc, dict)
            and exc.get("control") == "ruleset"
            and validate_exception_record(exc, as_of=today)[0]
        )
        bound_audit = build_exception_audit_record(
            repo,
            active_exc_raw,
            as_of=today,
            drift_items=drift_items,
        )
        return _result(
            "exception_active",
            "active_dated_ruleset_exception",
            drift_items=drift_items,
            exception_audit=bound_audit,
        )

    if observed.get("admin_write_permitted") is False:
        return _result(
            "manual_external_blocker",
            "github_app_lacks_administration_write",
            blocker_kind="admin_write_permission_required",
            drift_items=drift_items,
            http_status=obs_http,
            owner_type=owner_type,
            authority_gap="administration_write_forbidden_or_admins_only",
        )

    return _result(
        "drifted",
        "ruleset_controls_drifted_or_absent",
        drift_items=drift_items,
        exception_audit=ruleset_exception_audits[0] if ruleset_exception_audits else None,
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
    blocker_records: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []
    exception_audits: list[dict[str, Any]] = []
    rollback_plans: list[dict[str, Any]] = []
    action_audit_log: list[dict[str, Any]] = []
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

        # Collect rejected/expired exception audits even if repo routes to drifted/blocker.
        if evaluation["status"] == "exception_active" and evaluation.get("exception_audit_record"):
            exc_rec = evaluation["exception_audit_record"]
            exception_audits.append(exc_rec)
            action_audit_log.append(
                build_action_audit_record(
                    "exception_grant",
                    repo_name,
                    exc_rec["owner"],
                    as_of,
                    exc_rec["rationale"],
                    "active",
                    {"control": exc_rec["control"], "expires_on": exc_rec["expires_on"]},
                    schema_path=schema_path,
                )
            )
        else:
            for exc_rec in evaluation.get("_exception_audit_records", []):
                if exc_rec["status"] != "active":
                    exception_audits.append(exc_rec)
                    action_audit_log.append(
                        build_action_audit_record(
                            "exception_reject",
                            repo_name,
                            exc_rec["owner"] or repo_name.split("/", 1)[0],
                            as_of,
                            exc_rec["rationale"] or "invalid_or_expired_exception",
                            exc_rec["status"],
                            {
                                "control": exc_rec["control"],
                                "rejection_reasons": exc_rec["rejection_reasons"],
                            },
                            schema_path=schema_path,
                        )
                    )

        status = evaluation["status"]
        if status == "aligned":
            aligned.append(_strip_internal(evaluation))
        elif status == "drifted":
            rollback_sha = digest(obs) if isinstance(obs, dict) and obs.get("active") is True else None
            rb_plan = build_rollback_plan(
                evaluation["_desired_policy"],
                obs if isinstance(obs, dict) else None,
                schema_path=schema_path,
            )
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
                    "rollback_plan": rb_plan,
                    "preconditions": list(DEFAULT_PRECONDITIONS),
                    "write_authorized": False,
                }
            )
        elif status == "manual_external_blocker":
            blockers.append(_strip_internal(evaluation))
            if evaluation.get("blocker_record") is not None:
                blk = evaluation["blocker_record"]
                blocker_records.append(blk)
                action_audit_log.append(
                    build_action_audit_record(
                        "blocker_recorded",
                        repo_name,
                        blk["owner"],
                        as_of,
                        blk["reason"],
                        "blocked_external",
                        {
                            "blocker_kind": blk["blocker_kind"],
                            "http_status": blk["http_status"],
                            "entitlement_feature": blk["entitlement_feature"],
                        },
                        schema_path=schema_path,
                    )
                )
        elif status == "exception_active":
            exceptions.append(_strip_internal(evaluation))
        elif status == "held":
            held.append(_strip_internal(evaluation))
        elif status == "not_applicable":
            not_applicable.append(_strip_internal(evaluation))
        else:
            raise EnforcementPolicyError("unexpected_evaluation_status")

    def tier_order_key(item):
        return (RISK_TIER_ORDER.index(item["risk_tier"]), item["repository"].casefold())
    drifted_candidates.sort(key=tier_order_key)
    aligned.sort(key=tier_order_key)
    blockers.sort(key=tier_order_key)
    blocker_records.sort(key=lambda item: item["repository"].casefold())
    exceptions.sort(key=tier_order_key)
    exception_audits.sort(key=lambda item: (item["repository"].casefold(), item["control"], item["status"]))
    held.sort(key=tier_order_key)
    not_applicable.sort(key=tier_order_key)

    planned = drifted_candidates[:limit]
    deferred = max(0, len(drifted_candidates) - limit)
    for item in planned:
        rb = item["rollback_plan"]
        rollback_plans.append(rb)
        action_audit_log.append(
            build_action_audit_record(
                "rollback_planned",
                item["repository"],
                rb["recovery_owner"],
                as_of,
                f"dry_run_rollback_plan:{rb['rollback_action']}",
                "planned_dry_run",
                {"rollback_plan_sha256": rb["rollback_plan_sha256"]},
                schema_path=schema_path,
            )
        )
    action_audit_log.sort(key=lambda item: (item["repository"].casefold(), item["action_type"], item["audit_sha256"]))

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
        "manual_external_blocker_records": blocker_records,
        "exception_audit_records": exception_audits,
        "rollback_plans": rollback_plans,
        "action_audit_log": action_audit_log,
    }
    payload = {**body, "plan_sha256": digest(body)}
    target_schema = schema_path or DEFAULT_SCHEMA_PATH
    schema_check(payload, target_schema)
    return payload


# ---------------------------------------------------------------------------
# Deliverable 5 (offline source only): Ruleset conflict detection,
# deterministic change simulator, and conflict-free risk-tiered batch planner
# ---------------------------------------------------------------------------


def _globs_intersect(pat_a: str, pat_b: str) -> bool:
    """Exact memoized DP test for whether two `*`/`?` glob patterns share a matching string."""
    if len(pat_a) > MAX_GLOB_LENGTH or len(pat_b) > MAX_GLOB_LENGTH:
        raise EnforcementPolicyError("ref_pattern_too_long")

    @functools.lru_cache(maxsize=None)
    def dp(i: int, j: int) -> bool:
        if i == len(pat_a) and j == len(pat_b):
            return True
        if i < len(pat_a) and pat_a[i] == "*":
            # `*` matches empty string OR consumes one char from pat_b (if pat_b has non-star or star)
            if dp(i + 1, j):
                return True
            if j < len(pat_b):
                return dp(i, j + 1)
            return False
        if j < len(pat_b) and pat_b[j] == "*":
            if dp(i, j + 1):
                return True
            if i < len(pat_a):
                return dp(i + 1, j)
            return False
        if i == len(pat_a) or j == len(pat_b):
            return False
        if pat_a[i] == "?" or pat_b[j] == "?" or pat_a[i] == pat_b[j]:
            return dp(i + 1, j + 1)
        return False

    return dp(0, 0)


def _glob_matches_literal(pattern: str, text: str) -> bool:
    if len(pattern) > MAX_GLOB_LENGTH or len(text) > MAX_GLOB_LENGTH:
        return False

    @functools.lru_cache(maxsize=None)
    def dp(i: int, j: int) -> bool:
        if i == len(pattern) and j == len(text):
            return True
        if i < len(pattern) and pattern[i] == "*":
            return dp(i + 1, j) or (j < len(text) and dp(i, j + 1))
        if i == len(pattern) or j == len(text):
            return False
        if pattern[i] == "?" or pattern[i] == text[j]:
            return dp(i + 1, j + 1)
        return False

    return dp(0, 0)


def _normalize_ref_pattern(pattern: str, *, target: str, default_branch: str) -> str:
    cleaned = pattern.strip()
    if cleaned == "~DEFAULT_BRANCH":
        return f"refs/heads/{default_branch}" if target == "branch" else "refs/tags/*"
    if cleaned == "~ALL":
        return "refs/heads/*" if target == "branch" else "refs/tags/*"
    return cleaned


def _is_literal_ref(pattern: str) -> bool:
    return "*" not in pattern and "?" not in pattern


def _extract_ref_conditions(
    ruleset: dict[str, Any],
    *,
    target: str,
    default_branch: str,
) -> tuple[list[str], list[str]]:
    conditions = ruleset.get("conditions")
    if not isinstance(conditions, dict):
        return [], []
    ref_name = conditions.get("ref_name")
    if not isinstance(ref_name, dict):
        return [], []
    raw_inc = ref_name.get("include")
    raw_exc = ref_name.get("exclude", [])
    if not isinstance(raw_inc, list) or not isinstance(raw_exc, list):
        return [], []
    inc = [
        _normalize_ref_pattern(p, target=target, default_branch=default_branch)
        for p in raw_inc
        if _valid_nonempty_str(p, MAX_GLOB_LENGTH)
    ]
    exc = [
        _normalize_ref_pattern(p, target=target, default_branch=default_branch)
        for p in raw_exc
        if _valid_nonempty_str(p, MAX_GLOB_LENGTH)
    ]
    return inc, exc


def _ref_scopes_overlap(
    inc_a: list[str],
    exc_a: list[str],
    inc_b: list[str],
    exc_b: list[str],
) -> list[str]:
    overlaps: set[str] = set()
    for pa in inc_a:
        for pb in inc_b:
            if not _globs_intersect(pa, pb):
                continue
            # If pa is a concrete ref explicitly excluded by B, or pb excluded by A, no overlap on this pair.
            if _is_literal_ref(pa) and any(_glob_matches_literal(eb, pa) for eb in exc_b):
                continue
            if _is_literal_ref(pb) and any(_glob_matches_literal(ea, pb) for ea in exc_a):
                continue
            if pa in exc_b or pb in exc_a:
                continue
            label = pa if pa == pb else f"{pa} <-> {pb}"
            overlaps.add(label)
    return sorted(overlaps)


def validate_ruleset_definition(ruleset: Any) -> list[dict[str, Any]]:
    """Validate a single ruleset object against F02 fail-closed invariants."""
    if not isinstance(ruleset, dict):
        return [
            {
                "conflict_kind": "invalid_ruleset_definition",
                "target": "branch",
                "rulesets": ["<malformed>"],
                "overlapping_refs": [],
                "severity": "blocking",
                "detail": "ruleset_must_be_object",
            }
        ]
    raw_name = ruleset.get("name")
    name = raw_name.strip() if _valid_nonempty_str(raw_name, 160) else "<unnamed>"
    target = ruleset.get("target")
    if target not in ("branch", "tag"):
        return [
            {
                "conflict_kind": "invalid_ruleset_definition",
                "target": "branch",
                "rulesets": [name],
                "overlapping_refs": [],
                "severity": "blocking",
                "detail": "invalid_ruleset_target",
            }
        ]

    issues: list[dict[str, Any]] = []
    rules = ruleset.get("rules")
    if not isinstance(rules, list) or not rules:
        issues.append(
            {
                "conflict_kind": "invalid_ruleset_definition",
                "target": target,
                "rulesets": [name],
                "overlapping_refs": [],
                "severity": "blocking",
                "detail": "missing_rules_list",
            }
        )
        return issues

    for rule in rules:
        if not isinstance(rule, dict):
            issues.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": target,
                    "rulesets": [name],
                    "overlapping_refs": [],
                    "severity": "blocking",
                    "detail": "malformed_rule_entry",
                }
            )
            continue
        rtype = rule.get("type")
        params = rule.get("parameters") if isinstance(rule.get("parameters"), dict) else {}
        if rtype == "pull_request":
            approvals = params.get("required_approving_review_count", 0)
            try:
                require_nonbool_int(approvals, "required_approving_review_count", minimum=0, maximum=0)
            except PolicyValidationError:
                issues.append(
                    {
                        "conflict_kind": "conflicting_approval_requirement",
                        "target": target,
                        "rulesets": [name],
                        "overlapping_refs": [],
                        "severity": "blocking",
                        "detail": "nonzero_or_invalid_human_approvals_forbidden",
                    }
                )
            if "require_code_owner_review" in params:
                try:
                    if require_bool(params.get("require_code_owner_review"), "require_code_owner_review") is not False:
                        issues.append(
                            {
                                "conflict_kind": "conflicting_codeowners_requirement",
                                "target": target,
                                "rulesets": [name],
                                "overlapping_refs": [],
                                "severity": "blocking",
                                "detail": "codeowners_review_forbidden",
                            }
                        )
                except PolicyValidationError:
                    issues.append(
                        {
                            "conflict_kind": "conflicting_codeowners_requirement",
                            "target": target,
                            "rulesets": [name],
                            "overlapping_refs": [],
                            "severity": "blocking",
                            "detail": "codeowners_review_invalid_type",
                        }
                    )
        elif rtype == "required_status_checks":
            strict = params.get("strict_required_status_checks_policy")
            if strict is not True:
                issues.append(
                    {
                        "conflict_kind": "conflicting_required_checks_or_strictness",
                        "target": target,
                        "rulesets": [name],
                        "overlapping_refs": [],
                        "severity": "blocking",
                        "detail": "strict_status_checks_must_be_true",
                    }
                )

    bypass_actors = ruleset.get("bypass_actors", [])
    if not isinstance(bypass_actors, list):
        issues.append(
            {
                "conflict_kind": "conflicting_bypass_actors",
                "target": target,
                "rulesets": [name],
                "overlapping_refs": [],
                "severity": "blocking",
                "detail": "invalid_bypass_actors_list",
            }
        )
    else:
        for actor in bypass_actors:
            if not isinstance(actor, dict) or actor.get("audit_required") is not True:
                issues.append(
                    {
                        "conflict_kind": "conflicting_bypass_actors",
                        "target": target,
                        "rulesets": [name],
                        "overlapping_refs": [],
                        "severity": "blocking",
                        "detail": "unaudited_bypass_actor_forbidden",
                    }
                )
                break
    return issues


def _flatten_ruleset_payloads(ruleset: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand a rendered payload that optionally nests `tag_protection` into flat rulesets."""
    out: list[dict[str, Any]] = []
    if not isinstance(ruleset, dict):
        return out
    main_copy = {k: v for k, v in ruleset.items() if k != "tag_protection"}
    out.append(main_copy)
    tag_prot = ruleset.get("tag_protection")
    if isinstance(tag_prot, dict):
        out.append(tag_prot)
    return out


def detect_ruleset_conflicts(
    rulesets: list[dict[str, Any]],
    *,
    default_branch: str = "main",
) -> list[dict[str, Any]]:
    """Detect F02 invariant violations and overlapping branch/tag ruleset conflicts."""
    if not isinstance(rulesets, list):
        raise EnforcementPolicyError("invalid_rulesets_list")
    if not _valid_nonempty_str(default_branch, 120):
        raise EnforcementPolicyError("invalid_default_branch")

    flattened: list[dict[str, Any]] = []
    for item in rulesets:
        if isinstance(item, dict) and "tag_protection" in item:
            flattened.extend(_flatten_ruleset_payloads(item))
        else:
            flattened.append(item)

    conflicts: list[dict[str, Any]] = []
    for rs in flattened:
        conflicts.extend(validate_ruleset_definition(rs))

    for i in range(len(flattened)):
        rs_a = flattened[i]
        if not isinstance(rs_a, dict) or rs_a.get("target") not in ("branch", "tag"):
            continue
        target = rs_a["target"]
        name_a = rs_a["name"].strip() if _valid_nonempty_str(rs_a.get("name"), 160) else f"ruleset_{i}"
        inc_a, exc_a = _extract_ref_conditions(rs_a, target=target, default_branch=default_branch)

        for j in range(i + 1, len(flattened)):
            rs_b = flattened[j]
            if not isinstance(rs_b, dict) or rs_b.get("target") != target:
                continue
            name_b = rs_b["name"].strip() if _valid_nonempty_str(rs_b.get("name"), 160) else f"ruleset_{j}"
            inc_b, exc_b = _extract_ref_conditions(rs_b, target=target, default_branch=default_branch)
            overlaps = _ref_scopes_overlap(inc_a, exc_a, inc_b, exc_b)
            if not overlaps:
                continue

            pair_names = sorted([name_a, name_b])
            conflicts.append(
                {
                    "conflict_kind": "overlapping_target_rulesets",
                    "target": target,
                    "rulesets": pair_names,
                    "overlapping_refs": overlaps,
                    "severity": "blocking",
                    "detail": f"overlapping_{target}_ruleset_targets",
                }
            )

            enf_a = rs_a.get("enforcement")
            enf_b = rs_b.get("enforcement")
            if enf_a != enf_b:
                conflicts.append(
                    {
                        "conflict_kind": "conflicting_enforcement_mode",
                        "target": target,
                        "rulesets": pair_names,
                        "overlapping_refs": overlaps,
                        "severity": "blocking",
                        "detail": "overlapping_rulesets_disagree_on_enforcement_mode",
                    }
                )

            if target == "tag":
                types_a = {r.get("type") for r in rs_a.get("rules", []) if isinstance(r, dict)}
                types_b = {r.get("type") for r in rs_b.get("rules", []) if isinstance(r, dict)}
                if ("required_signatures" in types_a) != ("required_signatures" in types_b):
                    conflicts.append(
                        {
                            "conflict_kind": "conflicting_tag_signature_policy",
                            "target": "tag",
                            "rulesets": pair_names,
                            "overlapping_refs": overlaps,
                            "severity": "blocking",
                            "detail": "overlapping_tag_rulesets_disagree_on_signed_tags",
                        }
                    )

    conflicts.sort(
        key=lambda c: (
            c["target"],
            c["conflict_kind"],
            tuple(c["rulesets"]),
            tuple(c["overlapping_refs"]),
            c["detail"],
        )
    )
    return conflicts


def _ref_scope_covers_literal(includes: list[str], excludes: list[str], literal_ref: str) -> bool:
    if not any(_glob_matches_literal(pattern, literal_ref) for pattern in includes):
        return False
    if any(_glob_matches_literal(pattern, literal_ref) for pattern in excludes):
        return False
    return True


def evaluate_candidate_rulesets_against_policy(
    desired_policy: dict[str, Any],
    proposed_rulesets: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Derive effective runtime controls from proposed candidate rulesets and validate against F02 requirements."""
    if not _validate_rendered_policy(desired_policy):
        raise EnforcementPolicyError("invalid_desired_policy")
    if not isinstance(proposed_rulesets, list):
        raise EnforcementPolicyError("invalid_proposed_rulesets")

    default_branch = desired_policy["default_branch"]
    default_branch_ref = f"refs/heads/{default_branch}"
    desired_controls = desired_policy["controls"]

    flattened: list[dict[str, Any]] = []
    for item in proposed_rulesets:
        if isinstance(item, dict) and "tag_protection" in item:
            flattened.extend(_flatten_ruleset_payloads(item))
        else:
            flattened.append(item)

    defects: list[dict[str, Any]] = []
    active_branch_rulesets: list[dict[str, Any]] = []
    active_tag_rulesets: list[dict[str, Any]] = []

    for idx, rs in enumerate(flattened):
        if not isinstance(rs, dict):
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": [f"candidate_{idx}"],
                    "overlapping_refs": [],
                    "severity": "blocking",
                    "detail": "candidate_ruleset_must_be_object",
                }
            )
            continue
        raw_name = rs.get("name")
        name = raw_name.strip() if _valid_nonempty_str(raw_name, 160) else f"candidate_{idx}"
        target = rs.get("target")
        if target not in ("branch", "tag"):
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": [name],
                    "overlapping_refs": [],
                    "severity": "blocking",
                    "detail": "candidate_invalid_ruleset_target",
                }
            )
            continue

        enforcement = rs.get("enforcement")
        if enforcement != "active":
            enf_label = enforcement if _valid_nonempty_str(enforcement, 40) else "missing"
            defects.append(
                {
                    "conflict_kind": "conflicting_enforcement_mode",
                    "target": target,
                    "rulesets": [name],
                    "overlapping_refs": [],
                    "severity": "blocking",
                    "detail": f"candidate_ruleset_enforcement_not_active:{enf_label}",
                }
            )
            continue

        includes, excludes = _extract_ref_conditions(rs, target=target, default_branch=default_branch)
        if target == "branch" and _ref_scope_covers_literal(includes, excludes, default_branch_ref):
            active_branch_rulesets.append(rs)
        elif target == "tag" and (
            _ref_scope_covers_literal(includes, excludes, "refs/tags/v1.0.0")
            and _ref_scope_covers_literal(includes, excludes, "refs/tags/v0.1.0")
        ):
            active_tag_rulesets.append(rs)

    # Extract actual effective controls from active matching rulesets (start permissive/unprotected).
    block_force_push = False
    block_branch_deletion = False
    require_conversation_resolution = False
    require_linear_history = False
    require_signed_commits = False
    saw_strict_checks_rule = False
    saw_nonstrict_checks_rule = False
    candidate_checks: set[str] = set()
    max_approvals = 0
    invalid_approvals = False
    require_code_owner_review = False
    invalid_codeowners = False
    audited_recovery_enabled = False

    branch_names = [
        rs["name"].strip() if _valid_nonempty_str(rs.get("name"), 160) else "candidate_branch"
        for rs in active_branch_rulesets
    ] or ["<candidate_branch>"]

    for rs in active_branch_rulesets:
        rules = rs.get("rules")
        if not isinstance(rules, list):
            continue
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            rtype = rule.get("type")
            params = rule.get("parameters") if isinstance(rule.get("parameters"), dict) else {}
            if rtype == "non_fast_forward":
                block_force_push = True
            elif rtype == "deletion":
                block_branch_deletion = True
            elif rtype == "required_linear_history":
                require_linear_history = True
            elif rtype == "required_signatures":
                require_signed_commits = True
            elif rtype == "pull_request":
                if params.get("required_review_thread_resolution") is True:
                    require_conversation_resolution = True
                raw_approvals = params.get("required_approving_review_count", 0)
                try:
                    parsed_approvals = require_nonbool_int(
                        raw_approvals,
                        "required_approving_review_count",
                        minimum=0,
                    )
                    if parsed_approvals > max_approvals:
                        max_approvals = parsed_approvals
                except PolicyValidationError:
                    invalid_approvals = True
                if "require_code_owner_review" in params:
                    try:
                        if require_bool(params.get("require_code_owner_review"), "require_code_owner_review") is True:
                            require_code_owner_review = True
                    except PolicyValidationError:
                        invalid_codeowners = True
            elif rtype == "required_status_checks":
                if params.get("strict_required_status_checks_policy") is True:
                    saw_strict_checks_rule = True
                else:
                    saw_nonstrict_checks_rule = True
                raw_checks = params.get("required_status_checks")
                if isinstance(raw_checks, list):
                    for item in raw_checks:
                        if isinstance(item, dict) and _valid_nonempty_str(item.get("context"), 120):
                            candidate_checks.add(item["context"])

        bypass_actors = rs.get("bypass_actors", [])
        if isinstance(bypass_actors, list) and bypass_actors:
            if all(isinstance(actor, dict) and actor.get("audit_required") is True for actor in bypass_actors):
                audited_recovery_enabled = True

    require_strict_status_checks = saw_strict_checks_rule and not saw_nonstrict_checks_rule

    tag_names = [
        rs["name"].strip() if _valid_nonempty_str(rs.get("name"), 160) else "candidate_tag"
        for rs in active_tag_rulesets
    ] or ["<candidate_tag>"]
    tag_has_deletion = False
    tag_has_update = False
    tag_has_signed = False
    for rs in active_tag_rulesets:
        rules = rs.get("rules")
        if not isinstance(rules, list):
            continue
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            rtype = rule.get("type")
            if rtype == "deletion":
                tag_has_deletion = True
            elif rtype == "update":
                tag_has_update = True
            elif rtype == "required_signatures":
                tag_has_signed = True

    protect_release_tags = tag_has_deletion and tag_has_update
    require_signed_tags = bool(active_tag_rulesets) and tag_has_signed

    # Fail-closed validation of candidate protections against desired_policy.
    if not active_branch_rulesets:
        defects.append(
            {
                "conflict_kind": "invalid_ruleset_definition",
                "target": "branch",
                "rulesets": branch_names,
                "overlapping_refs": [default_branch_ref],
                "severity": "blocking",
                "detail": "candidate_missing_active_default_branch_ruleset",
            }
        )
    else:
        if not block_force_push:
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_missing_force_push_protection",
                }
            )
        if not block_branch_deletion:
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_missing_branch_deletion_protection",
                }
            )
        if not require_conversation_resolution:
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_missing_conversation_resolution",
                }
            )
        if invalid_approvals or max_approvals != 0:
            defects.append(
                {
                    "conflict_kind": "conflicting_approval_requirement",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_nonzero_or_invalid_human_approvals",
                }
            )
        if invalid_codeowners or require_code_owner_review:
            defects.append(
                {
                    "conflict_kind": "conflicting_codeowners_requirement",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_codeowners_review_forbidden",
                }
            )
        if not require_strict_status_checks:
            defects.append(
                {
                    "conflict_kind": "conflicting_required_checks_or_strictness",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_missing_strict_status_checks",
                }
            )
        for req_ctx in desired_controls["required_status_checks"]:
            if req_ctx not in candidate_checks:
                defects.append(
                    {
                        "conflict_kind": "conflicting_required_checks_or_strictness",
                        "target": "branch",
                        "rulesets": branch_names,
                        "overlapping_refs": [default_branch_ref],
                        "severity": "blocking",
                        "detail": f"candidate_missing_required_check:{req_ctx}",
                    }
                )
        if desired_controls["require_signed_commits"] is True and not require_signed_commits:
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_missing_signed_commits_protection",
                }
            )
        if desired_controls["require_linear_history"] is True and not require_linear_history:
            defects.append(
                {
                    "conflict_kind": "invalid_ruleset_definition",
                    "target": "branch",
                    "rulesets": branch_names,
                    "overlapping_refs": [default_branch_ref],
                    "severity": "blocking",
                    "detail": "candidate_missing_linear_history_protection",
                }
            )

    if desired_controls["protect_release_tags"] is True and not protect_release_tags:
        defects.append(
            {
                "conflict_kind": "invalid_ruleset_definition",
                "target": "tag",
                "rulesets": tag_names,
                "overlapping_refs": ["refs/tags/v*"],
                "severity": "blocking",
                "detail": "candidate_missing_release_tag_protection",
            }
        )
    if desired_controls["require_signed_tags"] is True and not require_signed_tags:
        defects.append(
            {
                "conflict_kind": "conflicting_tag_signature_policy",
                "target": "tag",
                "rulesets": tag_names,
                "overlapping_refs": ["refs/tags/v*"],
                "severity": "blocking",
                "detail": "candidate_missing_signed_tag_protection",
            }
        )

    effective_controls = {
        "required_human_approvals": max_approvals if not invalid_approvals else 1,
        "require_code_owner_review": bool(require_code_owner_review or invalid_codeowners),
        "block_force_push": block_force_push,
        "block_branch_deletion": block_branch_deletion,
        "require_conversation_resolution": require_conversation_resolution,
        "require_strict_status_checks": require_strict_status_checks,
        "required_status_checks": sorted(candidate_checks),
        "protect_release_tags": protect_release_tags,
        "require_signed_tags": require_signed_tags,
        "require_signed_commits": require_signed_commits,
        "require_linear_history": require_linear_history,
    }
    effective_owner_recovery = {
        "enabled": audited_recovery_enabled,
        "mode": desired_policy["owner_recovery"]["mode"],
        "allowed_actors": list(desired_policy["owner_recovery"]["allowed_actors"]) if audited_recovery_enabled else [],
        "audit_required": True,
    }
    return effective_controls, effective_owner_recovery, defects


def build_default_simulation_scenarios(
    policy: dict[str, Any],
    *,
    head_sha: str = SIM_DEFAULT_HEAD_SHA,
    stale_sha: str = SIM_DEFAULT_STALE_SHA,
) -> list[dict[str, Any]]:
    """Build deterministic allow/deny canary simulation battery for a rendered F02 policy."""
    if not _validate_rendered_policy(policy):
        raise EnforcementPolicyError("invalid_rendered_policy")
    owner = policy["owner_recovery"]["allowed_actors"][0]
    req_checks = list(policy["controls"]["required_status_checks"])
    signed_commits = policy["controls"]["require_signed_commits"]

    def _passing(sha: str = head_sha) -> list[dict[str, Any]]:
        return [
            {
                "context": ctx,
                "status": "completed",
                "conclusion": "success",
                "head_sha": sha,
            }
            for ctx in req_checks
        ]

    def _base_merge(**overrides: Any) -> dict[str, Any]:
        evt = {
            "action": "merge_pr",
            "actor": owner,
            "head_sha": head_sha,
            "expected_head_sha": head_sha,
            "approval_count": 0,
            "unresolved_conversations": 0,
            "branch_up_to_date": True,
            "signed_commits_verified": signed_commits,
            "checks": _passing(head_sha),
            "bypass_requested": False,
        }
        evt.update(overrides)
        return evt

    scenarios: list[dict[str, Any]] = [
        {
            "scenario_id": "safe_pr_zero_approvals",
            "expected_decision": "allow",
            "event": _base_merge(),
        },
        {
            "scenario_id": "missing_required_check",
            "expected_decision": "deny",
            "event": _base_merge(checks=_passing(head_sha)[:-1]),
        },
        {
            "scenario_id": "failed_required_check",
            "expected_decision": "deny",
            "event": _base_merge(
                checks=[{**_passing(head_sha)[0], "conclusion": "failure"}, *_passing(head_sha)[1:]]
                if req_checks
                else []
            ),
        },
        {
            "scenario_id": "skipped_required_check",
            "expected_decision": "deny",
            "event": _base_merge(
                checks=[{**_passing(head_sha)[0], "conclusion": "skipped"}, *_passing(head_sha)[1:]]
                if req_checks
                else []
            ),
        },
        {
            "scenario_id": "cancelled_required_check",
            "expected_decision": "deny",
            "event": _base_merge(
                checks=[{**_passing(head_sha)[0], "conclusion": "cancelled"}, *_passing(head_sha)[1:]]
                if req_checks
                else []
            ),
        },
        {
            "scenario_id": "queued_required_check",
            "expected_decision": "deny",
            "event": _base_merge(
                checks=[
                    {**_passing(head_sha)[0], "status": "queued", "conclusion": None},
                    *_passing(head_sha)[1:],
                ]
                if req_checks
                else []
            ),
        },
        {
            "scenario_id": "not_started_required_check",
            "expected_decision": "deny",
            "event": _base_merge(
                checks=[
                    {**_passing(head_sha)[0], "status": "not_started", "conclusion": None},
                    *_passing(head_sha)[1:],
                ]
                if req_checks
                else []
            ),
        },
        {
            "scenario_id": "stale_head_sha_check",
            "expected_decision": "deny",
            "event": _base_merge(checks=_passing(stale_sha)),
        },
        {
            "scenario_id": "stale_branch_behind_base",
            "expected_decision": "deny",
            "event": _base_merge(branch_up_to_date=False),
        },
        {
            "scenario_id": "unauthorized_bypass_attempt",
            "expected_decision": "deny",
            "event": _base_merge(
                actor="untrusted-actor",
                checks=_passing(head_sha)[:-1],
                bypass_requested=True,
                recovery_audit_reason="attempted bypass",
                recovery_ticket_ref="ticket#0",
            ),
        },
        {
            "scenario_id": "force_push_attempt",
            "expected_decision": "deny",
            "event": _base_merge(action="force_push"),
        },
        {
            "scenario_id": "branch_deletion_attempt",
            "expected_decision": "deny",
            "event": _base_merge(action="delete_branch"),
        },
        {
            "scenario_id": "audited_owner_recovery",
            "expected_decision": "allow_via_audited_recovery",
            "event": _base_merge(
                checks=_passing(head_sha)[:-1],
                bypass_requested=True,
                recovery_audit_reason="Verified emergency recovery drill",
                recovery_ticket_ref="edithatogo/repository-standards#f02-recovery",
            ),
        },
    ]

    if policy["controls"]["protect_release_tags"] is True:
        scenarios.append(
            {
                "scenario_id": "release_tag_deletion_attempt",
                "expected_decision": "deny",
                "event": _base_merge(action="delete_tag"),
            }
        )
    if policy["controls"]["require_signed_tags"] is True:
        scenarios.append(
            {
                "scenario_id": "unsigned_release_tag_attempt",
                "expected_decision": "deny",
                "event": _base_merge(action="update_tag", signed_tag_verified=False),
            }
        )
    return scenarios


def plan_conflict_free_batches(
    eligible_items: list[dict[str, Any]],
    *,
    batch_size: int = 10,
) -> list[dict[str, Any]]:
    """Partition conflict-free eligible repositories into bounded, tier-homogeneous batches."""
    try:
        require_nonbool_int(batch_size, "batch_size", minimum=1, maximum=MAX_LIMIT)
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("invalid_batch_size") from exc
    if not isinstance(eligible_items, list):
        raise EnforcementPolicyError("invalid_eligible_items")

    seen: set[str] = set()
    by_tier: dict[str, list[dict[str, Any]]] = {tier: [] for tier in ACTIVATABLE_RISK_TIERS}
    for item in eligible_items:
        if not isinstance(item, dict):
            raise EnforcementPolicyError("invalid_eligible_item")
        repo = item.get("repository")
        tier = item.get("risk_tier")
        if not _valid_repo_name(repo):
            raise EnforcementPolicyError("invalid_repository_name")
        if tier not in ACTIVATABLE_RISK_TIERS:
            raise EnforcementPolicyError("ineligible_risk_tier_for_batch")
        if item.get("conflicts"):
            raise EnforcementPolicyError("conflicting_repository_in_batch")
        rb = item.get("rollback_plan")
        if not isinstance(rb, dict):
            raise EnforcementPolicyError("missing_rollback_plan_for_batch")
        validate_rollback_plan(rb)
        folded = repo.casefold()
        if folded in seen:
            raise EnforcementPolicyError("duplicate_repository_in_batch")
        seen.add(folded)
        by_tier[tier].append(item)

    batches: list[dict[str, Any]] = []
    batch_index = 0
    for tier in ACTIVATABLE_RISK_TIERS:
        tier_items = sorted(by_tier[tier], key=lambda row: row["repository"].casefold())
        for start in range(0, len(tier_items), batch_size):
            chunk = tier_items[start : start + batch_size]
            batch_index += 1
            repos = [row["repository"] for row in chunk]
            rb_plans = [row["rollback_plan"] for row in chunk]
            body = {
                "batch_id": f"f02-{tier}-batch-{batch_index:03d}",
                "batch_index": batch_index,
                "risk_tier": tier,
                "repository_count": len(repos),
                "repositories": repos,
                "conflict_free": True,
                "write_authorized": False,
                "live_enforcement_verified": False,
                "preconditions": list(DEFAULT_PRECONDITIONS),
                "rollback_plans": rb_plans,
            }
            batches.append({**body, "batch_sha256": digest(body)})
    return batches


def simulate_ruleset_changes(
    inventory_snapshot: dict[str, Any],
    profiles_doc: dict[str, Any],
    observations_by_repo: dict[str, Any],
    *,
    as_of: date,
    batch_size: int = 10,
    proposed_changes_by_repo: dict[str, Any] | None = None,
    scenarios_by_repo: dict[str, list[dict[str, Any]]] | None = None,
    privacy_by_repo: dict[str, Any] | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Run deterministic offline ruleset simulation, conflict detection, and batch planning."""
    try:
        require_nonbool_int(batch_size, "batch_size", minimum=1, maximum=MAX_LIMIT)
    except PolicyValidationError as exc:
        raise EnforcementPolicyError("invalid_batch_size") from exc
    if not isinstance(as_of, date):
        raise EnforcementPolicyError("invalid_as_of_date")
    if not isinstance(inventory_snapshot, dict) or not isinstance(inventory_snapshot.get("repositories"), list):
        raise EnforcementPolicyError("invalid_inventory_snapshot")
    if not isinstance(observations_by_repo, dict):
        raise EnforcementPolicyError("invalid_observations_document")
    if proposed_changes_by_repo is not None and not isinstance(proposed_changes_by_repo, dict):
        raise EnforcementPolicyError("invalid_proposed_changes_document")
    if scenarios_by_repo is not None:
        if not isinstance(scenarios_by_repo, dict):
            raise EnforcementPolicyError("invalid_scenarios_document")
        for sc_repo, sc_list in scenarios_by_repo.items():
            if not _valid_repo_name(sc_repo) or not isinstance(sc_list, list) or not sc_list:
                raise EnforcementPolicyError("empty_or_invalid_simulation_scenarios")
    if privacy_by_repo is not None and not isinstance(privacy_by_repo, dict):
        raise EnforcementPolicyError("invalid_privacy_document")

    rows = inventory_snapshot["repositories"]
    if len(rows) > MAX_REPOSITORIES:
        raise EnforcementPolicyError("repository_budget_exceeded")

    _extract_defaults(profiles_doc)
    seen: set[str] = set()
    tier_counts = {tier: 0 for tier in RISK_TIER_ORDER}

    eligible_items: list[dict[str, Any]] = []
    simulations: list[dict[str, Any]] = []
    conflict_reports: dict[str, list[dict[str, Any]]] = {}
    blocker_records: list[dict[str, Any]] = []
    exception_audits: list[dict[str, Any]] = []
    rollback_plans: list[dict[str, Any]] = []
    action_audit_log: list[dict[str, Any]] = []
    aligned_repos: list[dict[str, Any]] = []
    held_repos: list[dict[str, Any]] = []
    not_applicable_repos: list[dict[str, Any]] = []

    held_conflict_count = 0
    held_unclassified_count = 0
    held_sim_failed_count = 0
    exception_active_count = 0
    sims_passed = 0
    sims_failed = 0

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
        proposed = proposed_changes_by_repo.get(repo_name) if proposed_changes_by_repo else None
        if proposed is not None and not isinstance(proposed, dict):
            raise EnforcementPolicyError("invalid_proposed_change_entry")

        req_features = (
            proposed.get("requested_features")
            if isinstance(proposed, dict) and isinstance(proposed.get("requested_features"), list)
            else None
        )
        extra_checks = proposed.get("extra_required_checks") if isinstance(proposed, dict) else None
        evaluation = evaluate_ruleset_drift(
            entry,
            profiles_doc,
            obs,
            as_of=as_of,
            privacy_status=priv,
            requested_features=req_features,
            extra_required_checks=extra_checks,
        )
        desired_policy = evaluation["_desired_policy"]

        tier = evaluation["risk_tier"]
        tier_counts[tier] += 1

        # Record exception audit trail
        if evaluation["status"] == "exception_active" and evaluation.get("exception_audit_record"):
            exc_rec = evaluation["exception_audit_record"]
            exception_audits.append(exc_rec)
            action_audit_log.append(
                build_action_audit_record(
                    "exception_grant",
                    repo_name,
                    exc_rec["owner"],
                    as_of,
                    exc_rec["rationale"],
                    "active",
                    {"control": exc_rec["control"], "expires_on": exc_rec["expires_on"]},
                    schema_path=schema_path,
                )
            )
        else:
            for exc_rec in evaluation.get("_exception_audit_records", []):
                if exc_rec["status"] != "active":
                    exception_audits.append(exc_rec)
                    action_audit_log.append(
                        build_action_audit_record(
                            "exception_reject",
                            repo_name,
                            exc_rec["owner"] or repo_name.split("/", 1)[0],
                            as_of,
                            exc_rec["rationale"] or "invalid_or_expired_exception",
                            exc_rec["status"],
                            {
                                "control": exc_rec["control"],
                                "rejection_reasons": exc_rec["rejection_reasons"],
                            },
                            schema_path=schema_path,
                        )
                    )

        # Evaluate candidate rulesets for branch/tag conflicts and protection completeness.
        supplied_rulesets: list[dict[str, Any]] | None = None
        if isinstance(proposed, dict) and "rulesets" in proposed and proposed.get("rulesets") is not None:
            if not isinstance(proposed.get("rulesets"), list):
                raise EnforcementPolicyError("invalid_proposed_rulesets")
            supplied_rulesets = proposed["rulesets"]

        candidate_rulesets: list[dict[str, Any]] = []
        if supplied_rulesets is not None:
            candidate_rulesets.extend(supplied_rulesets)
        else:
            candidate_rulesets.append(desired_policy["github_ruleset_payload"])
        if isinstance(obs, dict) and isinstance(obs.get("existing_rulesets"), list):
            candidate_rulesets.extend(obs["existing_rulesets"])

        conflicts = detect_ruleset_conflicts(
            candidate_rulesets,
            default_branch=desired_policy["default_branch"],
        )
        candidate_effective_controls: dict[str, Any] | None = None
        candidate_effective_recovery: dict[str, Any] | None = None
        candidate_defects: list[dict[str, Any]] = []
        if supplied_rulesets is not None and not desired_policy["classification_required"]:
            (
                candidate_effective_controls,
                candidate_effective_recovery,
                candidate_defects,
            ) = evaluate_candidate_rulesets_against_policy(desired_policy, supplied_rulesets)
            if candidate_defects:
                seen_conflict_keys = {
                    (c["target"], c["conflict_kind"], tuple(c["rulesets"]), tuple(c["overlapping_refs"]), c["detail"])
                    for c in conflicts
                }
                for defect in candidate_defects:
                    key = (
                        defect["target"],
                        defect["conflict_kind"],
                        tuple(defect["rulesets"]),
                        tuple(defect["overlapping_refs"]),
                        defect["detail"],
                    )
                    if key not in seen_conflict_keys:
                        seen_conflict_keys.add(key)
                        conflicts.append(defect)
                conflicts.sort(
                    key=lambda c: (
                        c["target"],
                        c["conflict_kind"],
                        tuple(c["rulesets"]),
                        tuple(c["overlapping_refs"]),
                        c["detail"],
                    )
                )
        if conflicts:
            conflict_reports[repo_name] = conflicts

        status = evaluation["status"]
        if status == "not_applicable":
            not_applicable_repos.append(_strip_internal(evaluation))
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "not_applicable",
                    "simulation_executed": False,
                    "simulation_passed": None,
                    "scenario_results": [],
                    "conflicts": [],
                    "policy_sha256": None,
                }
            )
            continue

        if status == "held":
            held_unclassified_count += 1
            held_repos.append(_strip_internal(evaluation))
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "held_unclassified",
                    "simulation_executed": False,
                    "simulation_passed": None,
                    "scenario_results": [],
                    "conflicts": conflicts,
                    "policy_sha256": desired_policy["policy_sha256"],
                }
            )
            continue

        if status == "manual_external_blocker":
            blk = evaluation["blocker_record"]
            blocker_records.append(blk)
            action_audit_log.append(
                build_action_audit_record(
                    "blocker_recorded",
                    repo_name,
                    blk["owner"],
                    as_of,
                    blk["reason"],
                    "blocked_external",
                    {
                        "blocker_kind": blk["blocker_kind"],
                        "http_status": blk["http_status"],
                        "entitlement_feature": blk["entitlement_feature"],
                    },
                    schema_path=schema_path,
                )
            )
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "manual_external_blocker",
                    "simulation_executed": False,
                    "simulation_passed": None,
                    "scenario_results": [],
                    "conflicts": conflicts,
                    "policy_sha256": desired_policy["policy_sha256"],
                }
            )
            continue

        if status == "exception_active":
            exception_active_count += 1
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "exception_active",
                    "simulation_executed": False,
                    "simulation_passed": None,
                    "scenario_results": [],
                    "conflicts": conflicts,
                    "policy_sha256": desired_policy["policy_sha256"],
                }
            )
            continue

        # Run offline allow/deny simulation scenarios for aligned/drifted repos.
        if scenarios_by_repo is not None and repo_name in scenarios_by_repo:
            repo_scenarios = scenarios_by_repo[repo_name]
            if not isinstance(repo_scenarios, list) or not repo_scenarios:
                raise EnforcementPolicyError("empty_or_invalid_simulation_scenarios")
        else:
            repo_scenarios = build_default_simulation_scenarios(desired_policy)
        if not repo_scenarios:
            raise EnforcementPolicyError("empty_or_invalid_simulation_scenarios")

        scenario_results: list[dict[str, Any]] = []
        all_matched = True
        for sc in repo_scenarios:
            if not isinstance(sc, dict) or not _valid_nonempty_str(sc.get("scenario_id"), 120):
                raise EnforcementPolicyError("invalid_simulation_scenario")
            expected = sc.get("expected_decision")
            if expected not in ("allow", "deny", "allow_via_audited_recovery"):
                raise EnforcementPolicyError("invalid_simulation_expected_decision")
            event = sc.get("event")
            if candidate_effective_controls is not None and candidate_effective_recovery is not None:
                verdict = _evaluate_effective_controls_gate(
                    candidate_effective_controls,
                    candidate_effective_recovery,
                    event,
                    require_nonempty_policy_checks=False,
                )
            else:
                verdict = evaluate_pr_merge_gate(desired_policy, event)
            matched = verdict["decision"] == expected
            if not matched:
                all_matched = False
            action_name = event.get("action") if isinstance(event, dict) else "merge_pr"
            if action_name not in ("merge_pr", "force_push", "delete_branch", "delete_tag", "update_tag"):
                action_name = "merge_pr"
            scenario_results.append(
                {
                    "scenario_id": sc["scenario_id"].strip(),
                    "action": action_name,
                    "expected_decision": expected,
                    "actual_decision": verdict["decision"],
                    "allowed": verdict["allowed"],
                    "matched_expectation": matched,
                    "reasons": verdict["reasons"],
                    "recovery_bypass_used": verdict["recovery_bypass_used"],
                }
            )

        if not scenario_results:
            raise EnforcementPolicyError("empty_or_invalid_simulation_scenarios")

        candidate_passed = all_matched and not candidate_defects
        if candidate_passed:
            sims_passed += 1
        else:
            sims_failed += 1

        if not candidate_passed:
            held_sim_failed_count += 1
            sim_fail_eval = {
                **_strip_internal(evaluation),
                "status": "held",
                "reason": "offline_simulation_mismatch" if not all_matched else "candidate_ruleset_validation_failed",
                "policy_conflicts": sorted(
                    set(evaluation["policy_conflicts"]) | {c["conflict_kind"] for c in conflicts}
                ),
            }
            held_repos.append(sim_fail_eval)
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "held_simulation_failed",
                    "simulation_executed": True,
                    "simulation_passed": False,
                    "scenario_results": scenario_results,
                    "conflicts": conflicts,
                    "policy_sha256": desired_policy["policy_sha256"],
                }
            )
            continue

        if conflicts:
            held_conflict_count += 1
            conflict_eval = {
                **_strip_internal(evaluation),
                "status": "held",
                "reason": "ruleset_conflict_detected",
                "policy_conflicts": sorted(
                    set(evaluation["policy_conflicts"]) | {c["conflict_kind"] for c in conflicts}
                ),
            }
            held_repos.append(conflict_eval)
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "held_conflict",
                    "simulation_executed": True,
                    "simulation_passed": True,
                    "scenario_results": scenario_results,
                    "conflicts": conflicts,
                    "policy_sha256": desired_policy["policy_sha256"],
                }
            )
            continue

        if status == "aligned":
            aligned_repos.append(_strip_internal(evaluation))
            simulations.append(
                {
                    "repository": repo_name,
                    "profile": evaluation["profile"],
                    "risk_tier": tier,
                    "route": "aligned",
                    "simulation_executed": True,
                    "simulation_passed": True,
                    "scenario_results": scenario_results,
                    "conflicts": [],
                    "policy_sha256": desired_policy["policy_sha256"],
                }
            )
            continue

        # Eligible for conflict-free bounded batch planning.
        rb_plan = build_rollback_plan(
            desired_policy,
            obs if isinstance(obs, dict) else None,
            schema_path=schema_path,
        )
        rollback_plans.append(rb_plan)
        action_audit_log.append(
            build_action_audit_record(
                "rollback_planned",
                repo_name,
                rb_plan["recovery_owner"],
                as_of,
                f"offline_simulation_rollback_plan:{rb_plan['rollback_action']}",
                "planned_offline_simulation",
                {"rollback_plan_sha256": rb_plan["rollback_plan_sha256"]},
                schema_path=schema_path,
            )
        )
        eligible_items.append(
            {
                "repository": repo_name,
                "risk_tier": tier,
                "conflicts": [],
                "rollback_plan": rb_plan,
            }
        )
        simulations.append(
            {
                "repository": repo_name,
                "profile": evaluation["profile"],
                "risk_tier": tier,
                "route": "eligible_batch",
                "simulation_executed": True,
                "simulation_passed": True,
                "scenario_results": scenario_results,
                "conflicts": [],
                "policy_sha256": desired_policy["policy_sha256"],
            }
        )

    batches = plan_conflict_free_batches(eligible_items, batch_size=batch_size)
    def tier_order_key(item):
        return (RISK_TIER_ORDER.index(item["risk_tier"]), item["repository"].casefold())
    simulations.sort(key=tier_order_key)
    aligned_repos.sort(key=tier_order_key)
    held_repos.sort(key=tier_order_key)
    not_applicable_repos.sort(key=tier_order_key)
    blocker_records.sort(key=lambda item: item["repository"].casefold())
    exception_audits.sort(key=lambda item: (item["repository"].casefold(), item["control"], item["status"]))
    rollback_plans.sort(key=lambda item: item["repository"].casefold())
    action_audit_log.sort(key=lambda item: (item["repository"].casefold(), item["action_type"], item["audit_sha256"]))

    body = {
        "schema_version": SCHEMA_VERSION,
        "mode": "offline_simulation",
        "write_authorized": False,
        "live_enforcement_verified": False,
        "hosted_canary_verified": False,
        "estate_rollout_verified": False,
        "human_approval_required": 0,
        "require_code_owner_review": False,
        "as_of": as_of.isoformat(),
        "batch_size": batch_size,
        "repository_count": len(rows),
        "counts": {
            "eligible_for_batch": len(eligible_items),
            "batch_count": len(batches),
            "aligned": len(aligned_repos),
            "manual_external_blocker": len(blocker_records),
            "exception_active": exception_active_count,
            "held_conflict": held_conflict_count,
            "held_unclassified": held_unclassified_count,
            "held_simulation_failed": held_sim_failed_count,
            "not_applicable": len(not_applicable_repos),
            "simulations_passed": sims_passed,
            "simulations_failed": sims_failed,
            "by_risk_tier": tier_counts,
        },
        "batches": batches,
        "simulations": simulations,
        "conflict_reports": dict(sorted(conflict_reports.items())),
        "manual_external_blockers": blocker_records,
        "exception_audit_records": exception_audits,
        "rollback_plans": rollback_plans,
        "action_audit_log": action_audit_log,
        "aligned_repositories": aligned_repos,
        "held_repositories": held_repos,
        "not_applicable_repositories": not_applicable_repos,
    }
    result = {**body, "simulation_sha256": digest(body)}
    if not _validate_against_definition(result, "simulation_batch_plan", schema_path=schema_path):
        raise EnforcementPolicyError("invalid_simulation_batch_plan_schema")
    return result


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
        description="F02 offline risk-tiered ruleset contract, merge-gate simulator, dry-run planner, and batch simulator."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_contract = sub.add_parser("contract", help="Build and validate the fail-closed F02 enforcement contract.")
    p_contract.add_argument("--profiles", type=Path, required=True)
    p_contract.add_argument("--assurance-controls", type=Path)
    p_contract.add_argument("--output", type=Path)

    p_render = sub.add_parser("render", help="Render desired F02 ruleset policy for one repository.")
    p_render.add_argument("--registry", type=Path, required=True)
    p_render.add_argument("--profiles", type=Path, required=True)
    p_render.add_argument("--repository", required=True)
    p_render.add_argument("--observed", type=Path)
    p_render.add_argument("--output", type=Path)

    p_gate = sub.add_parser("evaluate-gate", help="Evaluate a PR/branch/tag event against a rendered F02 policy.")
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

    p_sim = sub.add_parser("simulate", help="Run offline ruleset change simulation and conflict-free batch planning.")
    p_sim.add_argument("--inventory", type=Path, required=True)
    p_sim.add_argument("--profiles", type=Path, required=True)
    p_sim.add_argument("--observations", type=Path, required=True)
    p_sim.add_argument("--proposed-changes", type=Path)
    p_sim.add_argument("--privacy", type=Path)
    p_sim.add_argument("--as-of", required=True, help="ISO date YYYY-MM-DD")
    p_sim.add_argument("--batch-size", type=int, default=10)
    p_sim.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "contract":
            inputs = [args.profiles] + ([args.assurance_controls] if args.assurance_controls else [])
            _assert_disjoint_paths(inputs, args.output)
            profiles = _load_json_bounded(args.profiles)
            controls = _load_json_bounded(args.assurance_controls) if args.assurance_controls else None
            payload = build_enforcement_contract(profiles, controls)
            _write_output(args.output, payload)
            print(
                json.dumps(
                    {
                        "contract_id": payload["contract_id"],
                        "human_approval_required": payload["human_approval_required"],
                        "require_code_owner_review": payload["require_code_owner_review"],
                        "write_activation_authorized": payload["write_activation_authorized"],
                        "live_enforcement_verified": payload["live_enforcement_verified"],
                        "archetype_count": len(payload["archetypes"]),
                        "contract_sha256": payload["contract_sha256"],
                    }
                )
            )
            return 0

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

        if args.command == "simulate":
            inputs = (
                [args.inventory, args.profiles, args.observations]
                + ([args.proposed_changes] if args.proposed_changes else [])
                + ([args.privacy] if args.privacy else [])
            )
            _assert_disjoint_paths(inputs, args.output)
            inv = _load_json_bounded(args.inventory)
            profiles = _load_json_bounded(args.profiles)
            observations = _load_json_bounded(args.observations)
            proposed = _load_json_bounded(args.proposed_changes) if args.proposed_changes else None
            privacy = _load_json_bounded(args.privacy) if args.privacy else None
            as_of = date.fromisoformat(args.as_of)
            payload = simulate_ruleset_changes(
                inv,
                profiles,
                observations,
                as_of=as_of,
                batch_size=args.batch_size,
                proposed_changes_by_repo=proposed,
                privacy_by_repo=privacy,
            )
            _write_output(args.output, payload)
            print(
                json.dumps(
                    {
                        "mode": payload["mode"],
                        "write_authorized": payload["write_authorized"],
                        "live_enforcement_verified": payload["live_enforcement_verified"],
                        "hosted_canary_verified": payload["hosted_canary_verified"],
                        "estate_rollout_verified": payload["estate_rollout_verified"],
                        "repository_count": payload["repository_count"],
                        "counts": payload["counts"],
                        "simulation_sha256": payload["simulation_sha256"],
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
