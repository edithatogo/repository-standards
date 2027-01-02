"""Unified solo-maintainer repo settings and default-branch rulesets-as-code enforcer."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

try:
    from estate.enforce_version_rulesets import (
        DEFAULT_REQUIRED_CHECK,
        build_squash_merge_payload,
        has_baseline_semver_tag,
    )
except ImportError:
    from scripts.estate.enforce_version_rulesets import (
        DEFAULT_REQUIRED_CHECK,
        build_squash_merge_payload,
        has_baseline_semver_tag,
    )

BASELINE_RULESET_NAME = "solo-maintainer-baseline"


def build_solo_repo_settings_payload() -> dict[str, Any]:
    """Combine squash-merge PR_TITLE with solo-maintainer branch hygiene settings."""
    payload = build_squash_merge_payload()
    payload.update(
        {
            "delete_branch_on_merge": True,
            "allow_auto_merge": True,
            "allow_update_branch": True,
        }
    )
    return payload


def build_solo_default_branch_ruleset(
    required_checks: list[str],
    name: str = BASELINE_RULESET_NAME,
) -> dict[str, Any]:
    """Build a default-branch ruleset with linear history, no force-push, and 0 approvals."""
    rules: list[dict[str, Any]] = [
        {"type": "deletion"},
        {"type": "non_fast_forward"},
        {"type": "required_linear_history"},
    ]
    if required_checks:
        rules.append(
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [{"context": chk} for chk in required_checks],
                },
            }
        )
    return {
        "name": name,
        "target": "branch",
        "enforcement": "active",
        "conditions": {
            "ref_name": {
                "include": ["~DEFAULT_BRANCH"],
                "exclude": [],
            }
        },
        "rules": rules,
    }


def _gh_api(args: list[str], payload: dict[str, Any] | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["gh", "api"] + args,
        input=json.dumps(payload) if payload is not None else None,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def process_repo(
    owner: str,
    repo: str,
    *,
    apply: bool,
    required_checks: list[str],
) -> dict[str, Any]:
    """Audit (and optionally enforce) solo-maintainer settings and baseline ruleset."""
    full_name = f"{owner}/{repo}"
    _, tags_out, _ = _gh_api([f"repos/{full_name}/tags?per_page=100", "--jq", ".[].name"])
    tags = [line.strip() for line in tags_out.splitlines() if line.strip()]
    has_tag = has_baseline_semver_tag(tags)
    actions: list[str] = []

    if apply:
        rc, _, err = _gh_api(
            ["-X", "PATCH", f"repos/{full_name}", "--input", "-"],
            build_solo_repo_settings_payload(),
        )
        if rc != 0:
            return {"repository": full_name, "has_baseline_tag": has_tag, "error": err.strip()}
        actions.append("updated repo settings")

        rs_rc, rs_out, _ = _gh_api([f"repos/{full_name}/rulesets"])
        existing_id = None
        if rs_rc == 0:
            for item in json.loads(rs_out or "[]"):
                if isinstance(item, dict) and item.get("name") == BASELINE_RULESET_NAME:
                    existing_id = item.get("id")
                    break
        rs_payload = build_solo_default_branch_ruleset(required_checks)
        if existing_id:
            rc, _, err = _gh_api(
                ["-X", "PUT", f"repos/{full_name}/rulesets/{existing_id}", "--input", "-"],
                rs_payload,
            )
            label = f"updated ruleset {BASELINE_RULESET_NAME}"
        else:
            rc, _, err = _gh_api(
                ["-X", "POST", f"repos/{full_name}/rulesets", "--input", "-"],
                rs_payload,
            )
            label = f"created ruleset {BASELINE_RULESET_NAME}"
        if rc != 0:
            return {"repository": full_name, "has_baseline_tag": has_tag, "error": err.strip()}
        actions.append(label)
    else:
        actions.append("dry-run: would enforce solo-maintainer settings and ruleset")

    return {
        "repository": full_name,
        "has_baseline_tag": has_tag,
        "actions": actions,
        "error": None,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Enforce solo-maintainer baseline settings/rulesets.")
    parser.add_argument("--owner", default="edithatogo", help="GitHub owner login")
    parser.add_argument("--repo", action="append", default=[], help="Target repo name (repeatable)")
    parser.add_argument("--apply", action="store_true", help="Apply changes (default: dry-run)")
    parser.add_argument(
        "--required-check",
        action="append",
        default=[],
        help="Required status check context (repeatable; defaults to PR Version Gate)",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON audit report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    checks = args.required_check or [DEFAULT_REQUIRED_CHECK]
    targets = sorted(set(args.repo))
    results = [
        process_repo(args.owner, name, apply=args.apply, required_checks=checks) for name in targets
    ]
    report = {"owner": args.owner, "applied": bool(args.apply), "total": len(results), "results": results}
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if not any(r.get("error") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
