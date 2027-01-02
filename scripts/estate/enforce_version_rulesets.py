"""Idempotent GitHub squash-merge, ruleset, and baseline SemVer tag auditor/enforcer."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

SEMVER_TAG_RE = re.compile(r"^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?$")
DEFAULT_REQUIRED_CHECK = "Deterministic PR Version Gate"
RULESET_NAME = "dynamic-versioning-pr-gate"


def has_baseline_semver_tag(tags: list[str]) -> bool:
    """Return True if at least one valid vX.Y.Z SemVer tag exists."""
    return any(SEMVER_TAG_RE.match(tag.strip()) for tag in tags if tag)


def build_squash_merge_payload() -> dict[str, Any]:
    """Enforce squash-merge using PR_TITLE so main stays Conventional Commit compliant."""
    return {
        "allow_squash_merge": True,
        "allow_merge_commit": False,
        "allow_rebase_merge": False,
        "squash_merge_commit_title": "PR_TITLE",
    }


def build_version_ruleset_payload(
    required_check: str = DEFAULT_REQUIRED_CHECK,
    name: str = RULESET_NAME,
) -> dict[str, Any]:
    """Build a GitHub Repository Ruleset payload requiring the deterministic PR version gate."""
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
        "rules": [
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [{"context": required_check}],
                },
            }
        ],
    }


def _gh_api(args: list[str], payload: dict[str, Any] | None = None) -> tuple[int, str, str]:
    cmd = ["gh", "api"] + args
    proc = subprocess.run(
        cmd,
        input=json.dumps(payload) if payload is not None else None,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _list_public_active_repos(owner: str, repo_filter: set[str]) -> list[str]:
    rc, out, err = _gh_api(
        [
            f"users/{owner}/repos?type=owner&per_page=100",
            "--paginate",
            "--jq",
            ".[] | select(.private == false and .fork == false and .archived == false and .disabled == false) | .name",
        ]
    )
    if rc != 0:
        raise RuntimeError(f"failed to list repos for {owner}: {err.strip()}")
    names = sorted({line.strip() for line in out.splitlines() if line.strip()})
    if repo_filter:
        names = [name for name in names if name in repo_filter]
    return names


def process_repo(
    owner: str,
    repo: str,
    *,
    apply: bool,
    required_check: str,
) -> dict[str, Any]:
    """Audit (and optionally update) squash-merge, ruleset, and baseline SemVer tag."""
    full_name = f"{owner}/{repo}"
    _, tags_out, _ = _gh_api([f"repos/{full_name}/tags?per_page=100", "--jq", ".[].name"])
    tags = [line.strip() for line in tags_out.splitlines() if line.strip()]
    has_tag = has_baseline_semver_tag(tags)
    actions: list[str] = []

    if apply:
        rc, _, err = _gh_api(
            ["-X", "PATCH", f"repos/{full_name}", "--input", "-"],
            build_squash_merge_payload(),
        )
        if rc != 0:
            return {"repository": full_name, "has_baseline_tag": has_tag, "error": err.strip()}
        actions.append("configured squash-merge PR_TITLE")

        rs_rc, rs_out, _ = _gh_api([f"repos/{full_name}/rulesets"])
        existing_id = None
        if rs_rc == 0:
            for item in json.loads(rs_out or "[]"):
                if isinstance(item, dict) and item.get("name") == RULESET_NAME:
                    existing_id = item.get("id")
                    break
        rs_payload = build_version_ruleset_payload(required_check)
        if existing_id:
            rc, _, err = _gh_api(
                ["-X", "PUT", f"repos/{full_name}/rulesets/{existing_id}", "--input", "-"],
                rs_payload,
            )
            action = f"updated ruleset {RULESET_NAME}"
        else:
            rc, _, err = _gh_api(
                ["-X", "POST", f"repos/{full_name}/rulesets", "--input", "-"],
                rs_payload,
            )
            action = f"created ruleset {RULESET_NAME}"
        if rc != 0:
            return {"repository": full_name, "has_baseline_tag": has_tag, "error": err.strip()}
        actions.append(action)
    else:
        actions.append("dry-run: would enforce squash-merge PR_TITLE and ruleset")

    return {
        "repository": full_name,
        "has_baseline_tag": has_tag,
        "missing_baseline_tag": not has_tag,
        "actions": actions,
        "error": None,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Enforce squash-merge PR_TITLE and version rulesets")
    parser.add_argument("--owner", default="edithatogo", help="GitHub owner login")
    parser.add_argument("--repo", action="append", default=[], help="Target repo name (repeatable)")
    parser.add_argument("--apply", action="store_true", help="Apply changes (default: dry-run)")
    parser.add_argument(
        "--required-check",
        default=DEFAULT_REQUIRED_CHECK,
        help="Required status check context name",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON audit report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repos = _list_public_active_repos(args.owner, set(args.repo))
    results = [
        process_repo(args.owner, name, apply=args.apply, required_check=args.required_check)
        for name in repos
    ]
    missing_tags = [r["repository"] for r in results if r.get("missing_baseline_tag")]
    report = {
        "owner": args.owner,
        "applied": bool(args.apply),
        "total": len(results),
        "missing_baseline_tag_count": len(missing_tags),
        "missing_baseline_tags": missing_tags,
        "results": results,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if not any(r.get("error") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
