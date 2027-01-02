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
import tempfile

MODULE = Path(__file__).resolve().parent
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
        "repository": "edithatogo/repository-standards",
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
        "access_outcome": "not_attempted",
        "phase": "preflight",
    }
    status = 1
    previous_umask = os.umask(0o077)
    try:
        if not receipt["source_commit"] or not os.environ.get("GITHUB_TOKEN"):
            receipt["access_outcome"] = "missing_source_or_read_token"
            return status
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
