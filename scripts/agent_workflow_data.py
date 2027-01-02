#!/usr/bin/env python3
"""Static context and output-data operations for the generated agent workflows.

Hydration and agent execution use the pinned local-agent venv. The remaining
data operations preserve the former stdlib-only interpreter contract.
"""

import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def hydrate(config_path, task_path, context_path, slug):
    import yaml

    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    registry = Path(os.environ.get("STANDARDS_TOOLING", ".")) / "config/workflow-pairing-registry.json"
    prompt = str(cfg["aw_template"]["task_prompt"]).strip()
    Path(task_path).write_text(prompt + "\n", encoding="utf-8")
    agents_path = Path("AGENTS.md")
    agents_md = agents_path.read_text(encoding="utf-8")[:3000] if agents_path.is_file() else ""
    skills_index = []
    for skill_file in sorted(Path(".agents/skills").glob("*/SKILL.md")):
        raw = skill_file.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"\A---\r?\n(.*?)\r?\n---", raw, re.DOTALL)
        if not m:
            continue
        fm = yaml.safe_load(m.group(1)) or {}
        if isinstance(fm, dict) and fm.get("name"):
            skills_index.append(
                {
                    "name": str(fm.get("name", "")),
                    "description": str(fm.get("description", "")).strip()[:200],
                    "path": str(skill_file),
                }
            )
    ctx = {
        "repository": os.environ.get("REPO_NAME", ""),
        "event_name": os.environ.get("EVENT_NAME", ""),
        "pr_number": os.environ.get("PR_NUMBER", "").strip(),
        "issue_number": os.environ.get("ISSUE_NUMBER", "").strip(),
        "agents_md": agents_md,
        "skills_index": skills_index,
        "preceding_deterministic_workflow": (
            json.loads(registry.read_text(encoding="utf-8"))
            .get("agent_to_deterministic", {})
            .get("agent-" + slug + ".yml", "")
            if registry.is_file()
            else ""
        ),
    }
    Path(context_path).write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def conflict(context_path, pr_path, conflict_files):
    ctx_path = Path(context_path)
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    pr = json.loads(Path(pr_path).read_text(encoding="utf-8"))
    pr["comments"] = (pr.get("comments") or [])[-15:]
    pr["reviews"] = (pr.get("reviews") or [])[-10:]
    ctx["pull_request"] = pr
    ctx["conflicted_files"] = [line for line in conflict_files.splitlines() if line.strip()]
    ctx_path.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def pr(context_path, pr_path):
    ctx_path = Path(context_path)
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    pr = json.loads(Path(pr_path).read_text(encoding="utf-8"))
    pr["comments"] = (pr.get("comments") or [])[-15:]
    pr["reviews"] = (pr.get("reviews") or [])[-10:]
    ctx["pull_request"] = pr
    ctx_path.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def checks(context_path, checks_path):
    ctx_path = Path(context_path)
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    checks = json.loads(Path(checks_path).read_text(encoding="utf-8"))
    ctx["failed_checks"] = [
        c
        for c in checks
        if isinstance(c, dict)
        and str(c.get("state", "")).upper() in ("FAILURE", "FAIL", "ERROR", "TIMED_OUT")
    ][:15]
    ctx_path.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def dependencies(context_path, dependabot_path, scanning_path):
    ctx_path = Path(context_path)
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    dep = (
        json.loads(Path(dependabot_path).read_text(encoding="utf-8"))
        if Path(dependabot_path).is_file()
        else []
    )
    cs = (
        json.loads(Path(scanning_path).read_text(encoding="utf-8"))
        if Path(scanning_path).is_file()
        else []
    )
    manifests = sorted(
        {
            str(p)
            for pat in ("pyproject.toml", "package.json", "Cargo.toml", "**/requirements*.txt")
            for p in Path(".").glob(pat)
            if ".git" not in p.parts
        }
    )[:30]
    ctx["deterministic_scan"] = {
        "dependabot_alerts": dep,
        "code_scanning_alerts": cs,
        "manifests": manifests,
    }
    ctx_path.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def setup(context_path):
    ctx_path = Path(context_path)
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    readme = Path("README.md")
    readme_text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    setup_section = ""
    headings = list(re.finditer(r"(?m)^(#{1,6})[ \t]+([^\n]+)", readme_text))
    for index, heading in enumerate(headings):
        if not re.search(
            r"(?i)\b(setup|installation|getting started|quickstart|development|validation|contributing|software checks)\b",
            heading.group(2),
        ):
            continue
        boundary = next(
            (candidate.start() for candidate in headings[index + 1 :]
             if len(candidate.group(1)) <= len(heading.group(1))),
            len(readme_text),
        )
        setup_section = readme_text[heading.start():boundary]
        break
    top_files = sorted(p.name for p in Path(".").iterdir() if p.name != ".git")[:40]
    tooling = (
        sorted(str(p) for p in Path("tooling").glob("*") if p.is_file())[:25]
        if Path("tooling").is_dir()
        else []
    )
    ctx["deterministic_scan"] = {
        "readme_setup": setup_section[:1200],
        "readme_setup_truncated": len(setup_section) > 1200,
        "top_level": top_files,
        "tooling_files": tooling,
        "has_pyproject": Path("pyproject.toml").is_file(),
        "readme_head": readme_text.splitlines()[:120],
    }
    ctx_path.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def task_scan(context_path, task_path):
    ctx = json.loads(Path(context_path).read_text(encoding="utf-8"))
    scan = ctx.get("deterministic_scan")
    if scan:
        summary = {"context_file": "$RUNNER_TEMP/context.json", "omitted_fields": list(scan)}
        for name, value in scan.items():
            candidate = summary | {name: value}
            candidate["omitted_fields"] = [key for key in scan if key not in candidate]
            if len(json.dumps(candidate, indent=2)) <= 1800:
                summary = candidate
        tf = Path(task_path)
        tf.write_text(
            tf.read_text(encoding="utf-8").rstrip()
            + "\n\n## Pre-hydrated deterministic_scan\n```json\n"
            + json.dumps(summary, indent=2)
            + "\n```\n",
            encoding="utf-8",
        )


REPORT_STATES = ("missing", "symlink", "not_regular", "oversized", "invalid_encoding", "empty", "ready", "unavailable")


def report_state(report):
    """Inspect the bounded output contract without retaining model-authored content."""
    try:
        if report.is_symlink():
            return "symlink"
        if not report.exists():
            return "missing"
        if not report.is_file():
            return "not_regular"
        with report.open("rb") as stream:
            content = stream.read(60001)
        if len(content) > 60000:
            return "oversized"
        return "ready" if content.decode("utf-8").strip() else "empty"
    except UnicodeError:
        return "invalid_encoding"
    except OSError:
        return "unavailable"


def run_agent(config_path, endpoint, model_alias, max_steps, repository, task_path, receipt_path, report_path):
    # Reuse the received runner and its submission hook; the generated wrapper
    # verifies this helper and the producer runner before the editable phase.
    sys.path.insert(0, str(Path(os.environ["STANDARDS_TOOLING"]) / "scripts"))
    from local_agent_maintenance import run_agent as execute

    report = Path(report_path)

    def report_ready():
        return report_state(report) == "ready"

    receipt = execute(
        config_path=Path(config_path), endpoint=endpoint, model_alias=model_alias,
        max_steps=int(max_steps), repo_name=repository, cwd=Path.cwd(),
        task=Path(task_path).read_text(encoding="utf-8"), receipt_out=Path(receipt_path),
        submission_check=report_ready,
    )
    receipt["report_state"] = report_state(report)
    Path(receipt_path).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    raise SystemExit(0 if receipt["completed_cleanly"] is True else 1)


def issue(context_path, issue_path):
    ctx_path = Path(context_path)
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    issue = json.loads(Path(issue_path).read_text(encoding="utf-8"))
    issue["comments"] = (issue.get("comments") or [])[-15:]
    ctx["issue"] = issue
    ctx_path.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")


def labels(max_labels, labels_path, existing_path):
    max_n = int(max_labels)
    data = json.loads(Path(labels_path).read_text(encoding="utf-8"))
    existing = set(json.loads(Path(existing_path).read_text(encoding="utf-8")))
    if isinstance(data, list):
        emitted = []
        for item in data:
            if isinstance(item, str) and item.strip() in existing and item.strip() not in emitted:
                emitted.append(item.strip())
            if len(emitted) >= max_n:
                break
        for label in emitted:
            print(label)


def reviewers(reviewers_path, collaborators_path):
    wanted = json.loads(Path(reviewers_path).read_text(encoding="utf-8"))
    allowed = set(json.loads(Path(collaborators_path).read_text(encoding="utf-8")))
    if isinstance(wanted, list):
        for login in wanted[:3]:
            if isinstance(login, str) and login.strip() in allowed:
                print(login.strip())


def milestone(milestone_path, milestones_path):
    wanted = Path(milestone_path).read_text(encoding="utf-8").strip()
    allowed = set(json.loads(Path(milestones_path).read_text(encoding="utf-8")))
    if wanted in allowed:
        print(wanted)


def pr_ref(key, pr_path):
    print(json.loads(Path(pr_path).read_text(encoding="utf-8"))[key])


def has_failed_checks(context_path):
    if not json.loads(Path(context_path).read_text(encoding="utf-8")).get("failed_checks"):
        raise SystemExit(1)


def execution_receipt(raw_path, output_path):
    """Retain execution metadata without agent content or repair/receiving claims."""
    patterns = {
        "REPO_NAME": r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}",
        "REPOSITORY_ID": r"[1-9][0-9]{0,19}",
        "WORKFLOW_REPOSITORY": r"edithatogo/repository-standards",
        "WORKFLOW_SHA": r"[0-9a-f]{40}",
        "WORKFLOW_FILE_PATH": r"\.github/workflows/agent-[a-z0-9][a-z0-9-]{0,99}\.yml",
        "TARGET_HEAD": r"(?:[0-9a-f]{40})?",
        "RUN_ID": r"[1-9][0-9]{0,19}",
        "RUN_ATTEMPT": r"[1-9][0-9]{0,9}",
        "AGENT_OUTCOME": r"(?:success|failure|cancelled|skipped)?",
        "PUBLISH_OUTCOME": r"(?:success|failure|cancelled|skipped)?",
        "DRY_RUN": r"true|false",
    }
    values = {key: os.environ.get(key, "") for key in patterns}
    for key, pattern in patterns.items():
        if not re.fullmatch(pattern, values[key]):
            raise ValueError(f"Invalid execution identity field: {key}")
    state, agent = "malformed", None
    counts = ("max_steps", "steps_used", "guardrail_block_count", "submission_rejection_count")
    flags = ("completed_cleanly", "submission_check_enabled", "submission_check_passed")
    try:
        with Path(raw_path).open("rb") as stream:
            payload = stream.read(65537)
        if len(payload) > 65536:
            raise ValueError("Oversized raw receipt")
        raw = json.loads(payload)
        if (
            not isinstance(raw, dict)
            or type(raw.get("schema_version")) is not int or raw["schema_version"] != 1
            or raw.get("status") not in (
                "Submitted", "LimitsExceeded", "TimeExceeded", "RepeatedFormatError", "unknown"
            )
            or any(type(raw.get(key)) is not bool for key in flags)
            or any(type(raw.get(key)) is not int or not 0 <= raw[key] <= 50 for key in counts)
            or not 1 <= raw["max_steps"] or raw["steps_used"] > raw["max_steps"]
            or raw["completed_cleanly"] != (raw["status"] == "Submitted")
            or (raw["submission_check_passed"] and not raw["submission_check_enabled"])
        ):
            raise ValueError("Invalid raw receipt")
        observed = {key: raw[key] for key in ("status", *flags, *counts)}
        # Older receipts lack these observations; never backfill invented zeros.
        if "action_diagnostics" in raw:
            diagnostics = raw["action_diagnostics"]
            if (
                not isinstance(diagnostics, dict)
                or set(diagnostics) != {"attempted", "command_attempted", "unsuccessful_result", "timed_out"}
                or any(type(value) is not int or not 0 <= value <= 50 for value in diagnostics.values())
                or not diagnostics["timed_out"] <= diagnostics["unsuccessful_result"] <= diagnostics["command_attempted"] <= diagnostics["attempted"] <= raw["steps_used"]
            ):
                raise ValueError("Invalid action diagnostics")
            observed["action_diagnostics"] = diagnostics
        if "report_state" in raw:
            if raw["report_state"] not in REPORT_STATES:
                raise ValueError("Invalid report state")
            observed["report_state"] = raw["report_state"]
        agent = observed
        state = "valid"
    except FileNotFoundError:
        state = "missing"
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        pass
    receipt = {
        "schema_version": 1, "scope": "execution_only",
        "repository": values["REPO_NAME"], "repository_id": int(values["REPOSITORY_ID"]),
        "workflow_repository": values["WORKFLOW_REPOSITORY"],
        "workflow_sha": values["WORKFLOW_SHA"], "workflow_file_path": values["WORKFLOW_FILE_PATH"],
        "initial_checkout_head": values["TARGET_HEAD"] or None,
        "run_id": int(values["RUN_ID"]), "run_attempt": int(values["RUN_ATTEMPT"]),
        "agent_outcome": values["AGENT_OUTCOME"] or "unknown",
        "publish_outcome": values["PUBLISH_OUTCOME"] or "unknown",
        "dry_run": values["DRY_RUN"] == "true",
        "raw_receipt_state": state, "agent": agent,
        "repair_verified": False, "receiving_verified": False,
    }
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def commit_payload(repository, branch, expected_oid, slug):
    additions = subprocess.check_output(
        ["git", "diff", "--name-only", "--diff-filter=AM", "HEAD~1", "HEAD"],
        text=True,
    ).splitlines()
    deletions = subprocess.check_output(
        ["git", "diff", "--name-only", "--diff-filter=D", "HEAD~1", "HEAD"],
        text=True,
    ).splitlines()
    print(
        json.dumps(
            {
                "query": "mutation($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}",
                "variables": {
                    "input": {
                        "branch": {"repositoryNameWithOwner": repository, "branchName": branch},
                        "expectedHeadOid": expected_oid,
                        "message": {"headline": "chore(agent): " + slug},
                        "fileChanges": {
                            "additions": [
                                {
                                    "path": f,
                                    "contents": base64.b64encode(Path(f).read_bytes()).decode(),
                                }
                                for f in additions
                                if f
                            ],
                            "deletions": [{"path": f} for f in deletions if f],
                        },
                    }
                },
            }
        )
    )


OPERATIONS = {
    "hydrate": hydrate,
    "conflict": conflict,
    "pr": pr,
    "checks": checks,
    "dependencies": dependencies,
    "setup": setup,
    "task-scan": task_scan,
    "run-agent": run_agent,
    "issue": issue,
    "labels": labels,
    "reviewers": reviewers,
    "milestone": milestone,
    "pr-ref": pr_ref,
    "has-failed-checks": has_failed_checks,
    "execution-receipt": execution_receipt,
    "commit-payload": commit_payload,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=OPERATIONS)
    parser.add_argument("arguments", nargs="*")
    args = parser.parse_args()
    OPERATIONS[args.operation](*args.arguments)


if __name__ == "__main__":
    main()
