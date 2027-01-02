"""Audit GitHub Actions workflows for concurrency, permissions, path scoping, and cron stagger."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

MINUTE_ZERO_CRON_RE = re.compile(r"^0\s+")


def compute_staggered_cron(repo_name: str, weekday: int = 1) -> str:
    """Return a deterministic weekly cron spread across minute/hour by repo name hash."""
    digest = hashlib.sha256((repo_name or "default").encode("utf-8")).digest()
    minute = digest[0] % 60
    hour = digest[1] % 24
    return f"{minute} {hour} * * {weekday}"


def audit_workflow_file(path: Path, text: str, repo_name: str = "") -> list[dict[str, Any]]:
    """Inspect one workflow YAML and return structured hygiene findings."""
    findings: list[dict[str, Any]] = []
    name = path.name
    try:
        doc = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        return [{"file": name, "rule": "yaml-parse", "message": str(exc)}]
    if not isinstance(doc, dict):
        return findings

    on_block = doc.get("on") if "on" in doc else doc.get(True, {})
    if isinstance(on_block, str):
        on_keys = {on_block}
    elif isinstance(on_block, (list, dict)):
        on_keys = {str(k) for k in on_block}
    else:
        on_keys = set()

    jobs = doc.get("jobs") if isinstance(doc.get("jobs"), dict) else {}
    has_top_perms = "permissions" in doc
    all_jobs_have_perms = bool(jobs) and all(
        isinstance(j, dict) and "permissions" in j for j in jobs.values()
    )
    if not has_top_perms and not all_jobs_have_perms:
        findings.append(
            {
                "file": name,
                "rule": "missing-permissions",
                "message": "Workflow is missing explicit top-level or per-job permissions.",
            }
        )

    if "pull_request" in on_keys:
        concurrency = doc.get("concurrency")
        if not isinstance(concurrency, dict):
            findings.append(
                {
                    "file": name,
                    "rule": "missing-concurrency",
                    "message": "PR workflow lacks a concurrency group to protect the 20-job cap.",
                }
            )
        elif concurrency.get("cancel-in-progress") is not True:
            findings.append(
                {
                    "file": name,
                    "rule": "cancel-in-progress-false",
                    "message": "PR workflow should set concurrency.cancel-in-progress: true.",
                }
            )
        pr_cfg = on_block.get("pull_request") if isinstance(on_block, dict) else None
        if not isinstance(pr_cfg, dict) or not (
            pr_cfg.get("paths") or pr_cfg.get("paths-ignore")
        ):
            findings.append(
                {
                    "file": name,
                    "rule": "missing-pr-path-filter",
                    "message": "Consider adding paths or paths-ignore to avoid running on docs-only PRs.",
                }
            )

    if isinstance(on_block, dict) and isinstance(on_block.get("schedule"), list):
        for entry in on_block["schedule"]:
            cron = str(entry.get("cron", "")) if isinstance(entry, dict) else ""
            if MINUTE_ZERO_CRON_RE.match(cron.strip()):
                suggested = compute_staggered_cron(repo_name or path.parent.parent.parent.name)
                findings.append(
                    {
                        "file": name,
                        "rule": "un-staggered-cron",
                        "message": f"Cron {cron!r} fires at minute 0; suggested stagger: {suggested!r}.",
                    }
                )
    return findings


def audit_repo_ci(repo_dir: Path, repo_name: str = "") -> dict[str, Any]:
    """Audit all workflow YAML files in a repository."""
    wf_dir = repo_dir / ".github" / "workflows"
    findings: list[dict[str, Any]] = []
    files = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))) if wf_dir.is_dir() else []
    for path in files:
        findings.extend(
            audit_workflow_file(
                path,
                path.read_text(encoding="utf-8", errors="replace"),
                repo_name=repo_name or repo_dir.name,
            )
        )
    return {
        "repo": str(repo_dir),
        "workflows_checked": len(files),
        "finding_count": len(findings),
        "passed": len(findings) == 0,
        "findings": findings,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit GitHub Actions CI hygiene.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository directory")
    parser.add_argument("--repo-name", default="", help="Repository name for staggered cron hash")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    report = audit_repo_ci(args.repo.resolve(), repo_name=args.repo_name)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
