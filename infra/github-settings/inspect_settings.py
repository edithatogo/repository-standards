#!/usr/bin/env python3
"""Observe fixed GitHub resources with native OpenTofu in disposable local state.

Only the allowlisted receipt is public. Native logs, state and saved plans stay
inside a private temporary directory and are removed when the inspection ends.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

MODULE = Path(__file__).resolve().parent
sys.path.insert(0, str(MODULE.parents[1] / "scripts"))
from _github_api import GitHubAPIError  # noqa: E402
from maintenance_ci_recovery import _build_client  # noqa: E402

REPOSITORY = "edithatogo/repository-standards"
PROVIDER = "registry.opentofu.org/integrations/github"
IDENTITIES = {
    "github_repository.repository_standards": ("repository-standards", "repo_id", 1318044577),
    "github_repository_ruleset.main": ("repository-standards:29688322", "ruleset_id", 29688322),
}
ACTION_SEQUENCES = {
    ("no-op",),
    ("create",),
    ("read",),
    ("update",),
    ("delete",),
    ("delete", "create"),
    ("create", "delete"),
}
MERGE_FIELDS = frozenset(
    {
        "allow_auto_merge",
        "allow_merge_commit",
        "allow_rebase_merge",
        "allow_squash_merge",
        "allow_update_branch",
        "delete_branch_on_merge",
        "merge_commit_message",
        "merge_commit_title",
        "squash_merge_commit_message",
        "squash_merge_commit_title",
    }
)
# Only fixed, public setting names may leave the private native plan. Never emit
# provider-selected keys, nested paths, before/after values or sensitive masks.
PUBLIC_SETTINGS = {
    "github_repository.repository_standards": frozenset(
        {
            "name",
            "description",
            "homepage_url",
            "visibility",
            "has_issues",
            "has_wiki",
            "has_projects",
            "has_discussions",
            "has_downloads",
            "is_template",
            "archived",
            "allow_squash_merge",
            "allow_merge_commit",
            "allow_rebase_merge",
            "allow_auto_merge",
            "allow_update_branch",
            "delete_branch_on_merge",
            "allow_forking",
            "squash_merge_commit_title",
            "squash_merge_commit_message",
            "merge_commit_title",
            "merge_commit_message",
            "web_commit_signoff_required",
            "default_branch",
            "topics",
        }
    ),
    "github_repository_ruleset.main": frozenset(
        {
            "name",
            "repository",
            "target",
            "enforcement",
            "conditions",
            "rules",
            "bypass_actors",
        }
    ),
}


def repository_field_presence(token: str) -> dict:
    """Read with the provider's token; retain fixed names, never metadata values."""
    unavailable = {"status": "unavailable", "present": None, "missing": None, "invalid": None}
    try:
        metadata = _build_client(token).request_json(
            "GET",
            "/repos/" + REPOSITORY,
            max_retries=0,
            max_response_bytes=64 * 1024,
            expected_statuses=frozenset({200}),
        )
        if (
            not isinstance(metadata, dict)
            or metadata.get("id") != IDENTITIES["github_repository.repository_standards"][2]
            or metadata.get("full_name") != REPOSITORY
            or metadata.get("private") is not False
        ):
            return {**unavailable, "status": "identity_mismatch"}
        present = sorted(name for name in MERGE_FIELDS if name in metadata)
        missing = sorted(MERGE_FIELDS - set(present))
        invalid = []
        for name in present:
            value = metadata[name]
            observed = (
                type(value) is bool
                if name.startswith(("allow_", "delete_"))
                else isinstance(value, str) and bool(value.strip())
            )
            if not observed:
                invalid.append(name)
        return {
            "status": "incomplete" if missing or invalid else "complete",
            "present": present,
            "missing": missing,
            "invalid": invalid,
        }
    except (GitHubAPIError, ValueError, KeyError, TypeError, OSError):
        return unavailable


def ruleset_bypass_observation(token: str) -> dict:
    """Report actual field visibility; never disclose or synthesize bypass actors."""
    unknown = {"status": "unknown", "field_present": None, "reason": "request_unavailable"}
    try:
        metadata = _build_client(token).request_json(
            "GET",
            "/repos/" + REPOSITORY + "/rulesets/29688322",
            max_retries=0,
            max_response_bytes=64 * 1024,
            expected_statuses=frozenset({200}),
        )
        if (
            not isinstance(metadata, dict)
            or type(metadata.get("id")) is not int
            or metadata["id"] != IDENTITIES["github_repository_ruleset.main"][2]
            or metadata.get("source") != REPOSITORY
            or metadata.get("source_type") != "Repository"
            or metadata.get("target") != "branch"
        ):
            return {**unknown, "reason": "identity_mismatch"}
        if "bypass_actors" not in metadata:
            return {**unknown, "field_present": False, "reason": "field_missing"}
        if not isinstance(metadata["bypass_actors"], list):
            return {**unknown, "field_present": True, "reason": "invalid_field_type"}
        return {"status": "observed", "field_present": True, "reason": None}
    except (GitHubAPIError, ValueError, KeyError, TypeError, OSError):
        return unknown


def _marked(value) -> bool:
    """A native unknown/sensitive mask has boolean leaves, possibly nested."""
    if type(value) is bool:
        return value
    if isinstance(value, dict):
        return any([_marked(child) for child in value.values()])
    if isinstance(value, list):
        return any([_marked(child) for child in value])
    raise ValueError("Invalid native unknown/sensitive mask")


def changed_attributes(change: dict, address: str) -> dict:
    """Count top-level changes; publish only allowlisted, known public names."""
    before, after = change["before"], change["after"]
    masks = [
        change.get(name, {})
        for name in (
            "after_unknown",
            "before_sensitive",
            "after_sensitive",
        )
    ]
    if not all(isinstance(value, dict) for value in (before, after, *masks)):
        raise ValueError("Invalid native attribute observation")
    for mask in masks:
        _marked(mask)
    names = set(before) | set(after) | {name for name, mask in masks[0].items() if _marked(mask)}
    public = []
    unassessed = 0
    for name in names:
        unknown = _marked(masks[0].get(name, False))
        different = (
            name not in before
            or name not in after
            or type(before[name]) is not type(after[name])
            or before[name] != after[name]
        )
        if not different and not unknown:
            continue
        if (
            name in PUBLIC_SETTINGS[address]
            and not unknown
            and not any(_marked(mask.get(name, False)) for mask in masks[1:])
        ):
            public.append(name)
        else:
            unassessed += 1
    return {
        "changed_public_attributes": sorted(public),
        "unassessed_change_count": unassessed,
    }


def summarize_plan(document: dict, exit_code: int) -> dict:
    """Project only fixed identities and native actions; reject incomplete plans."""
    if (
        document.get("errored")
        or document.get("complete") is False
        or document.get("deferred_changes")
    ):
        raise ValueError("Incomplete native plan")
    changes = document["resource_changes"]
    if len(changes) != len(IDENTITIES) or {item["address"] for item in changes} != set(IDENTITIES):
        raise ValueError("Unexpected resource scope")
    resources = []
    counts: Counter[str] = Counter()
    for item in sorted(changes, key=lambda entry: entry["address"]):
        address = item["address"]
        import_id, identity_field, numeric_id = IDENTITIES[address]
        change = item["change"]
        if (
            change["before"][identity_field] != numeric_id
            or change["after"][identity_field] != numeric_id
        ):
            raise ValueError("Resource identity is unobserved or incorrect")
        actions = tuple(change["actions"])
        if actions not in ACTION_SEQUENCES:
            raise ValueError("Unknown native plan action")
        counts.update(actions)
        resources.append(
            {
                "address": address,
                "import_id": import_id,
                "numeric_id": numeric_id,
                "actions": list(actions),
                **changed_attributes(change, address),
            }
        )
    drift = counts["no-op"] != len(IDENTITIES)
    if exit_code != (2 if drift else 0):
        raise ValueError("Plan exit code and native actions disagree")
    return {
        "resources": resources,
        "action_counts": dict(sorted(counts.items())),
        "drift": "detected" if drift else "none_for_managed_settings",
        "access_outcome": "managed_resources_observed",
        "plan_exit_code": exit_code,
    }


def inspect_settings(output: Path) -> int:
    source = os.environ.get("GITHUB_SHA", "")
    receipt = {
        "schema_version": 1,
        "source_commit": source if re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", source) else None,
        "repository": REPOSITORY,
        "opentofu_version": "1.13.0",
        "github_provider_version": "6.13.0",
        "native_versions_verified": False,
        "provider_lock_sha256": hashlib.sha256(
            (MODULE / ".terraform.lock.hcl").read_bytes()
        ).hexdigest(),
        "state_scope": "disposable_local_inspection",
        "durable_backend_commissioned": False,
        "settings_apply_invoked": False,
        "security_and_analysis": "not_assessed",
        "drift": "unknown",
        "drift_scope": "native_provider_plan",
        "access_outcome": "not_attempted",
        "repository_field_presence": {
            "status": "not_attempted",
            "present": None,
            "missing": None,
            "invalid": None,
        },
        "ruleset_bypass_observation": {
            "status": "unknown",
            "field_present": None,
            "reason": "not_attempted",
        },
        "phase": "preflight",
    }
    status = 1
    previous_umask = os.umask(0o077)
    try:
        if not receipt["source_commit"] or not os.environ.get("GITHUB_TOKEN"):
            receipt["access_outcome"] = "missing_source_or_token"
            return status
        if (
            os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_REPOSITORY_ID") != "1318044577"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_EVENT_NAME") not in {"push", "schedule", "workflow_dispatch"}
        ):
            receipt["access_outcome"] = "untrusted_inspection_context"
            return status
        receipt["phase"] = "repository_metadata"
        receipt["repository_field_presence"] = repository_field_presence(os.environ["GITHUB_TOKEN"])
        receipt["phase"] = "ruleset_metadata"
        receipt["ruleset_bypass_observation"] = ruleset_bypass_observation(
            os.environ["GITHUB_TOKEN"]
        )
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("TF_CLI_ARGS", "TF_LOG"))
        }
        environment.update(TF_IN_AUTOMATION="true", TF_INPUT="false")
        with tempfile.TemporaryDirectory(
            prefix="github-settings-", dir=os.environ.get("RUNNER_TEMP")
        ) as temporary:
            workspace = Path(temporary)
            environment["TF_DATA_DIR"] = str(workspace / ".terraform")
            environment["TF_WORKSPACE"] = "default"
            for name in ("versions.tf", "main.tf", "imports.tf", ".terraform.lock.hcl"):
                shutil.copyfile(MODULE / name, workspace / name)
            commands = [
                (
                    "init",
                    [
                        "init",
                        "-input=false",
                        "-lockfile=readonly",
                        f"-backend-config=path={workspace / 'settings.tfstate'}",
                    ],
                ),
                ("versions", ["version", "-json"]),
                *[
                    (
                        f"import_{address.split('.')[0]}",
                        ["import", "-input=false", "-lock-timeout=30s", address, details[0]],
                    )
                    for address, details in IDENTITIES.items()
                ],
                (
                    "plan",
                    [
                        "plan",
                        "-input=false",
                        "-lock-timeout=30s",
                        "-detailed-exitcode",
                        "-out=settings.tfplan",
                    ],
                ),
                ("show", ["show", "-json", "settings.tfplan"]),
            ]
            plan_exit = None
            for phase, arguments in commands:
                receipt["phase"] = phase
                result = subprocess.run(
                    ["tofu", *arguments],
                    cwd=workspace,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )
                (workspace / f"{phase}.log").write_text(
                    result.stdout + result.stderr, encoding="utf-8"
                )
                if result.returncode not in ({0, 2} if phase == "plan" else {0}):
                    receipt["native_exit_code"] = result.returncode
                    receipt["access_outcome"] = (
                        "inaccessible_or_unobserved"
                        if re.search(
                            r"\b(401|403|404)\b|bad credentials|resource not accessible|requires authentication",
                            result.stderr + result.stdout,
                            re.I,
                        )
                        else "provider_or_cli_error"
                    )
                    return status
                if phase == "versions":
                    versions = json.loads(result.stdout)
                    if (
                        versions["terraform_version"] != "1.13.0"
                        or versions["provider_selections"][PROVIDER] != "6.13.0"
                    ):
                        raise ValueError("Unexpected native tool versions")
                    receipt["native_versions_verified"] = True
                elif phase == "plan":
                    plan_exit = result.returncode
                elif phase == "show":
                    receipt.update(summarize_plan(json.loads(result.stdout), plan_exit))
                    receipt["phase"] = "complete"
                    status = plan_exit
                    if receipt["repository_field_presence"]["status"] != "complete":
                        receipt["access_outcome"] = "incomplete_repository_observation"
                        status = plan_exit or 1
                    elif receipt["ruleset_bypass_observation"]["status"] != "observed":
                        receipt["access_outcome"] = "incomplete_ruleset_observation"
                        status = plan_exit or 1
    except subprocess.TimeoutExpired:
        receipt["access_outcome"] = "native_command_timeout"
    except (OSError, ValueError, KeyError, TypeError):
        receipt["access_outcome"] = "invalid_or_unavailable_native_evidence"
    finally:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.umask(previous_umask)
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    raise SystemExit(inspect_settings(parser.parse_args().output))
