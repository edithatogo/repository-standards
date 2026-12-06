#!/usr/bin/env python3
"""Audit GitHub community profiles, templates, and open security alerts across edithatogo repos."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

OWNER = "edithatogo"
STATE_DIR = Path(os.environ.get("HERMES_HOME", "/var/lib/hermesagent/hermes")) / "state"
STANDARDS_DIR = Path("/Volume1/AppData/hermesagent/repos/repository-standards")


def gh_json(args: list[str]):
    r = subprocess.run(
        ["gh", *args], text=True, capture_output=True, check=False, timeout=25
    )
    if r.returncode != 0 or not r.stdout.strip():
        return None
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def score_repo(repo_name: str, health: int, dep_alerts: int, cs_alerts: int) -> tuple:
    """Sort careops repos first, then security alerts, then lowest community health."""
    careops_tier = 0 if "careops" in repo_name.lower() else 1
    return (careops_tier, -(dep_alerts + cs_alerts), health, repo_name.lower())


def audit_repo(name: str) -> dict:
    prof = gh_json(["api", f"repos/{OWNER}/{name}/community/profile"]) or {}
    health = int(prof.get("health_percentage") or 0)
    files = prof.get("files") or {}
    missing = [
        k
        for k in (
            "readme",
            "license",
            "contributing",
            "code_of_conduct",
            "issue_template",
            "pull_request_template",
        )
        if not files.get(k)
    ]
    if not prof.get("description"):
        missing.append("description")

    dep = gh_json(
        ["api", f"repos/{OWNER}/{name}/dependabot/alerts?state=open&per_page=5"]
    )
    cs = gh_json(
        ["api", f"repos/{OWNER}/{name}/code-scanning/alerts?state=open&per_page=5"]
    )
    dep_cnt = len(dep) if isinstance(dep, list) else 0
    cs_cnt = len(cs) if isinstance(cs, list) else 0
    return {
        "repo": f"{OWNER}/{name}",
        "health": health,
        "missing": missing,
        "dependabot_open": dep_cnt,
        "code_scanning_open": cs_cnt,
    }


def self_test():
    assert score_repo("careops", 100, 0, 0) < score_repo("other-repo", 40, 3, 2)
    assert score_repo("a", 80, 2, 0) < score_repo("b", 50, 0, 0)
    print("SELF_TEST_OK")


def main():
    if "--self-test" in sys.argv:
        return self_test()
    repos = (
        gh_json(
            [
                "repo",
                "list",
                OWNER,
                "--no-archived",
                "--source",
                "--limit",
                "40",
                "--json",
                "name",
            ]
        )
        or []
    )
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda r: audit_repo(r["name"]), repos))
    needs = [
        r
        for r in results
        if r["health"] < 100
        or r["missing"]
        or r["dependabot_open"]
        or r["code_scanning_open"]
    ]
    needs.sort(
        key=lambda r: score_repo(
            r["repo"], r["health"], r["dependabot_open"], r["code_scanning_open"]
        )
    )

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "# GitHub Repo Hygiene & Security Audit",
        f"Updated: `{datetime.now(UTC).isoformat()}` | Audited: **{len(results)}** | Needs attention: **{len(needs)}**",
        "",
    ]
    for r in needs[:15]:
        lines.append(
            "- `{}`: health={}% missing={} dependabot={} code_scanning={}".format(
                r["repo"],
                r["health"],
                r["missing"],
                r["dependabot_open"],
                r["code_scanning_open"],
            )
        )
    (STATE_DIR / "REPO_HYGIENE.md").write_text("\n".join(lines) + "\n")

    for r in needs[:3]:
        print(
            "HYGIENE_REQUIRED {} health={}% missing={} dependabot={} code_scanning={}".format(
                r["repo"],
                r["health"],
                r["missing"],
                r["dependabot_open"],
                r["code_scanning_open"],
            )
        )


if __name__ == "__main__":
    main()
