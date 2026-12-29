#!/usr/bin/env python3
"""Bounded read-only public repository hygiene observations, not conformance."""

import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

OWNER = "edithatogo"
STATE_DIR = Path(os.environ.get("HERMES_HOME", "/var/lib/hermesagent/hermes")) / "state"
REPO_LIMIT = 40
ALERT_LIMIT = 5
PROFILE_FIELDS = (
    "readme",
    "license",
    "contributing",
    "code_of_conduct",
    "issue_template",
    "pull_request_template",
)


def gh_json(args: list[str]):
    try:
        result = subprocess.run(
            ["gh", *args], text=True, capture_output=True, check=False, timeout=25
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        return json.loads(result.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        # Never expose raw provider errors, which may contain private material.
        return None


def score_repo(
    repo_name: str, health: int | None, dep_alerts: int | None, cs_alerts: int | None
) -> tuple:
    """Sort careops first; unknown observations require attention, not a zero score."""
    careops_tier = 0 if "careops" in repo_name.lower() else 1
    unknown = any(value is None for value in (health, dep_alerts, cs_alerts))
    observed_alerts = sum(value for value in (dep_alerts, cs_alerts) if value is not None)
    return (careops_tier, not unknown, -observed_alerts,
            health if health is not None else -1, repo_name.lower())


def alert_observation(value):
    """A full bounded page establishes a lower bound, not an exact total."""
    if (type(value) is not list or len(value) > ALERT_LIMIT
            or any(type(item) is not dict for item in value)):
        return None, "unknown"
    return len(value), "lower_bound" if len(value) == ALERT_LIMIT else "observed"


def audit_repo(name: str) -> dict:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in {".", ".."}:
        raise ValueError("invalid repository name")
    prof = gh_json(["api", f"repos/{OWNER}/{name}/community/profile"])
    if (type(prof) is dict and type(prof.get("health_percentage")) is int
            and 0 <= prof["health_percentage"] <= 100 and type(prof.get("files")) is dict):
        health = prof["health_percentage"]
        missing = [key for key in PROFILE_FIELDS if not prof["files"].get(key)]
        if not prof.get("description"):
            missing.append("description")
        profile_status = "observed"
    else:
        health, missing, profile_status = None, None, "unknown"

    dep_cnt, dep_status = alert_observation(gh_json(
        ["api", f"repos/{OWNER}/{name}/dependabot/alerts?state=open&per_page={ALERT_LIMIT}"]
    ))
    cs_cnt, cs_status = alert_observation(gh_json(
        ["api", f"repos/{OWNER}/{name}/code-scanning/alerts?state=open&per_page={ALERT_LIMIT}"]
    ))
    return {
        "repo": f"{OWNER}/{name}",
        "health": health,
        "missing": missing,
        "profile_status": profile_status,
        "dependabot_open": dep_cnt,
        "dependabot_status": dep_status,
        "code_scanning_open": cs_cnt,
        "code_scanning_status": cs_status,
    }


def observation_unknown(row):
    return any(row[key] == "unknown" for key in (
        "profile_status", "dependabot_status", "code_scanning_status"
    ))


def needs_attention(row):
    return bool(observation_unknown(row) or row["health"] < 100 or row["missing"]
                or row["dependabot_open"] or row["code_scanning_open"])


def describe(row):
    def alerts(name):
        n, status = row[f"{name}_open"], row[f"{name}_status"]
        return "unknown" if status == "unknown" else f">={n}" if status == "lower_bound" else str(n)

    health = "unknown" if row["health"] is None else f"{row['health']}%"
    missing = "unknown" if row["missing"] is None else str(row["missing"])
    return (f"{row['repo']} health={health} missing={missing} "
            f"dependabot={alerts('dependabot')} code_scanning={alerts('code_scanning')}")


def self_test():
    checks = (
        score_repo("careops", 100, 0, 0) < score_repo("other-repo", 40, 3, 2),
        score_repo("a", 80, 2, 0) < score_repo("b", 50, 0, 0),
        alert_observation(None) == (None, "unknown"),
        alert_observation([]) == (0, "observed"),
    )
    if not all(checks):
        raise RuntimeError("HYGIENE_SELF_TEST_FAILED")
    print("SELF_TEST_OK")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    repos = gh_json([
        "repo", "list", OWNER, "--no-archived", "--source", "--visibility", "public",
        "--limit", str(REPO_LIMIT), "--json", "name",
    ])
    valid = (type(repos) is list and len(repos) <= REPO_LIMIT and all(
        type(row) is dict and isinstance(row.get("name"), str)
        and re.fullmatch(r"[A-Za-z0-9_.-]+", row["name"]) and row["name"] not in {".", ".."}
        for row in repos
    ))
    if valid:
        valid = len({row["name"].casefold() for row in repos}) == len(repos)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    report = STATE_DIR / "REPO_HYGIENE.md"
    header = ["# GitHub Repo Hygiene & Security Audit", f"Updated: `{datetime.now(UTC).isoformat()}`"]
    if not valid:
        report.write_text("\n".join(header + ["Inventory: unknown; no clean or complete estate claim.\n"]), encoding="utf-8")
        print("HYGIENE_INCOMPLETE inventory_unknown")
        return 2
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda row: audit_repo(row["name"]), repos))
    needs = sorted((row for row in results if needs_attention(row)), key=lambda row: score_repo(
        row["repo"], row["health"], row["dependabot_open"], row["code_scanning_open"]
    ))
    unknown = sum(observation_unknown(row) for row in results)
    bounded = len(repos) == REPO_LIMIT
    lines = header + [
        f"Audited: **{len(results)}** | Needs attention: **{len(needs)}** | Unknown observations: **{unknown}**",
        "Scope: bounded public source repositories; not an estate-wide conformance result.",
        "Inventory cap reached; remaining repositories not observed." if bounded else "Inventory below requested cap.",
        f"Alert counts at the {ALERT_LIMIT}-item page limit are lower bounds.",
        "",
    ]
    lines.extend("- " + describe(row) for row in needs)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for row in needs[:3]:
        print("HYGIENE_REQUIRED " + describe(row))
    if unknown or bounded:
        print(f"HYGIENE_INCOMPLETE unknown={unknown} inventory_cap_reached={bounded}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
