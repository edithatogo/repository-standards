"""Drift inspection feeding the scheduled registry-settings apply.

Partition 2 (registry settings). This entrypoint is safe to run on a
schedule: it first inspects every registry repository (merge settings and
rulesets) against registry/github-settings.json, then decides:

* apply  -- only when an app token is present in GITHUB_APP_TOKEN, the
  inspection completed for every registry repository, and drift exists;
* plan   -- otherwise, when a read token is available for `tofu plan`;
* inspect-- otherwise (no token at all).

It never applies with the workflow GITHUB_TOKEN, never prints a token, and
fails closed: incomplete inspection or a failed plan prevents apply.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "registry" / "repositories.json"
SETTINGS = ROOT / "registry" / "github-settings.json"
MODULE = ROOT / "infra" / "github-settings"
NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
MERGE_KEYS = (
    "allow_squash_merge",
    "allow_merge_commit",
    "allow_rebase_merge",
    "allow_auto_merge",
    "allow_update_branch",
    "delete_branch_on_merge",
    "squash_merge_commit_title",
    "squash_merge_commit_message",
)


def decide_action(app_token_present, inspection_complete, drift_count):
    if not inspection_complete:
        return "inspect"
    if app_token_present and drift_count > 0:
        return "apply"
    if app_token_present:
        return "plan"
    return "plan-or-inspect"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def registry_names(registry, owner):
    names = []
    for entry in registry.get("repositories", []):
        full = str(entry.get("repository", ""))
        name = full.removeprefix(owner + "/")
        if full == owner + "/" + name and NAME.match(name):
            names.append(name)
    return sorted(set(names))


def api_get(path, token):
    request = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def inspect_repository(owner, name, token, defaults):
    repo = api_get(f"/repos/{owner}/{name}", token)
    rulesets = api_get(f"/repos/{owner}/{name}/rulesets", token)
    drift = []
    for key in MERGE_KEYS:
        if repo.get(key) != defaults["merge"].get(key):
            drift.append(f"merge.{key}")
    managed = defaults["ruleset"]["name"]
    if name == "repository-standards":
        managed = "f02-default-branch-protection"
    if not any(item.get("name") == managed for item in rulesets):
        drift.append("ruleset.missing:" + managed)
    return {"repository": name, "drift": drift, "rulesets": [r.get("name") for r in rulesets]}


def inspect_all(owner, names, token, defaults):
    results = []
    errors = []
    for name in names:
        try:
            results.append(inspect_repository(owner, name, token, defaults))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            errors.append({"repository": name, "error": type(exc).__name__})
    return results, errors


def run_tofu(action, token):
    env = dict(os.environ)
    env["GITHUB_TOKEN"] = token
    env.pop("GITHUB_APP_TOKEN", None)
    init = subprocess.run(["tofu", "init", "-input=false"], cwd=MODULE, env=env, check=False)
    if init.returncode != 0:
        return init.returncode
    args = ["tofu", action, "-input=false"]
    if action == "apply":
        args.append("-auto-approve")
    return subprocess.run(args, cwd=MODULE, env=env, check=False).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="registry-settings-inspection.json")
    parser.add_argument("--inspect-only", action="store_true")
    args = parser.parse_args(argv)
    settings = load_json(SETTINGS)
    owner = settings["owner"]
    names = registry_names(load_json(REGISTRY), owner)
    app_token = os.environ.get("GITHUB_APP_TOKEN", "")
    read_token = app_token or os.environ.get("GITHUB_TOKEN", "")
    if not read_token:
        print("inspect: no token available; no plan or apply attempted")
        return 0
    results, errors = inspect_all(owner, names, read_token, settings["defaults"])
    drift_count = sum(len(item["drift"]) for item in results)
    complete = not errors and len(results) == len(names)
    action = decide_action(bool(app_token), complete, drift_count)
    report = {
        "owner": owner,
        "repositories_inspected": len(results),
        "repositories_total": len(names),
        "inspection_complete": complete,
        "drift_count": drift_count,
        "errors": errors,
        "decision": action,
        "results": results,
    }
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"inspected {len(results)}/{len(names)} repositories; drift={drift_count}; decision={action}")
    if args.inspect_only or action == "inspect":
        return 0 if complete else 1
    if action == "apply":
        return run_tofu("apply", app_token)
    return run_tofu("plan", read_token)


if __name__ == "__main__":
    sys.exit(main())
