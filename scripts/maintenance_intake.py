"""Project a same-run public maintenance inventory to inert, source-bound issue leads."""
from collections import Counter
from http.client import HTTPException
import json
import os
import re
import sys
from urllib.parse import quote

import issue_lifecycle as lifecycle
from issue_label_triage import classify_title
from issue_lifecycle import positive, require
from issue_lifecycle_github import _pages
import maintenance_inventory as inventory
from maintenance_capabilities import load

READ_ERRORS = inventory.READ_ERRORS + (HTTPException,)
POLICY = lifecycle.validate_policy(load(lifecycle.POLICY_PATH))
# Accept whole local references, not a substring of a URL or traversal.
TRACK = (r"(?:\./)?conductor/tracks/[A-Za-z0-9][A-Za-z0-9_-]{0,119}"
         r"(?:/(?:[A-Za-z0-9_-]{1,120}\.(?:md|json))?)?")
TRACK_REFERENCE = re.compile(
    rf"(?<!\S)(?:{TRACK}|`{TRACK}`|(?:\[[^\[\]\n]{{1,120}}\])?\({TRACK}\))[.,;:]?(?!\S)"
)
# Exact checklist text, not substring matching or commands selected by issue authors.
RECIPES = {
    "Keep solo operation: no approval/CODEOWNERS/team gate; retain owner recovery.": "ruleset",
    "Remove .github/dependabot.yml only after Renovate is confirmed healthy, avoiding an update-coverage gap or competing bots.": "dependency_owner_review",
    "Add a ruleset blocking force-push/deletion and requiring only stable checks after inventorying bots.": "ruleset",
    "Resolve setting failures; add canonical agent/security/contribution context, one-command validation, and a drift receipt.": "community",
    "Grant the hosted Renovate app access to this repository and verify its Dependency Dashboard or first pull request.": "renovate_health",
    "Inherit github>edithatogo/renovate-config; retain any justified repository-specific overrides.": "renovate",
    "Keep zero mandatory human approvals; use required automated checks as the merge gate.": "ruleset",
    "Confirm applicability and document exclusions.": "execution_applicability",
    "Add warranted deterministic, replayable suites with bounded runtime and thresholds.": "execution_controls",
    "Add least-privilege, concurrency, immutable actions, updates, linting, and applicable gates.": "workflow_controls",
    "Keep PR checks fast; schedule expensive lanes and retain evidence.": "workflow_controls",
    "Produce real test coverage, upload with Codecov OIDC (id-token: write), and verify both the Codecov repository and commit status are active.": "coverage",
    "Record Codecov as not applicable unless executable tests are added; do not upload fabricated or empty coverage.": "execution_applicability",
}


class IncompleteItems(lifecycle.LifecycleError):
    def __init__(self, counts):
        super().__init__("incomplete")
        self.counts = counts


def checklist(repo, body):
    body = body.replace("\r\n", "\n")
    try:
        lifecycle.source_checklist(body)
    except lifecycle.LifecycleError:
        return {"route": "checklist_review"}
    pending = re.findall(r"^\s*[-*] \[ \] (.+)$", body, re.MULTILINE)
    recipes = [RECIPES[item] for item in pending if item in RECIPES]
    related = [int(match[1]) for item in pending
               if (match := re.fullmatch(r"#([1-9][0-9]{0,9})", item.removeprefix(repo)))]
    return {"route": "quality", "recipes": sorted(set(recipes)), "related": sorted(related),
            "pending": len(pending), "unmapped": len(pending) - len(recipes) - len(related)}


def route(repo, issue):
    labels = {label["name"].casefold() for label in issue["labels"]}
    title, body = issue["title"], issue["body"] or ""
    inferred, _ = classify_title(title)
    hold = lifecycle.eligibility_hold({**issue, "labels": labels}, POLICY)
    blocked = {"external-hold", "blocked-external", "status:blocked", "blocked"}
    blockers = issue["issue_dependencies_summary"]["blocked_by"]
    children = issue["sub_issues_summary"]["total"]
    parent = issue.get("parent_issue_url")
    require(all(type(n) is int and n >= 0 for n in (blockers, children))
            and (parent is None or isinstance(parent, str) and parent), "malformed")
    if blockers or issue["locked"] or blocked.intersection(labels.union(inferred)) or (hold and hold[0] == "blocked"):
        return {"route": "held"}
    if hold:
        return {"route": hold[1]}
    author = (issue["user"] or {}).get("id")
    if not positive(author):
        return {"route": "author_review"}
    if "ci-failure" in labels:
        prefix = re.escape("https://github.com/" + repo + "/actions/runs/")
        runs = set(re.findall(r"(?<!\S)" + prefix + r"([1-9][0-9]{0,17})(?=\s|$)", body))
        if author == 41898282 and len(runs) == 1:
            return {"route": "ci_recovery", "run_id": int(runs.pop())}
        return {"route": "ci_review"}
    if author == inventory.OWNER_ID:
        if title.startswith("[Quality frontier] "):
            return checklist(repo, body)
        if title == "Testing: adopt bounded test-acceleration profiles":
            return {"route": "test_acceleration"}
    if labels.intersection({"conductor", "conductor-track", "type:track", "track"}):
        return {"route": "conductor"}
    if labels.intersection({"type:implementation", "type:validation"}):
        return {"route": "package_review"}
    if inferred:
        return {"route": "taxonomy", "matched": list(inferred)}
    if parent or children:
        result = {"route": "linked_work"}
        # Never follow supplied URLs or project the identity of a different repository.
        prefix = "https://api.github.com/repos/" + repo + "/issues/"
        if parent and (match := re.fullmatch(re.escape(prefix) + r"([1-9][0-9]{0,17})", parent)):
            result["parent"] = int(match[1])
        if children:
            result["children"] = children
        return result
    if author == inventory.OWNER_ID and TRACK_REFERENCE.search(body):
        return {"route": "conductor"}
    return {"route": "residual"}


def observe(get, entry, revision):
    repo = entry["repository"]
    path = "/repos/" + repo

    def metadata():
        meta = get(path)
        state = inventory.eligibility(meta, entry, complete=True)
        require(state in inventory.OBSERVABLE and type(meta["has_issues"]) is bool, "scope")
        return state, meta["open_issues_count"], meta["has_issues"]

    scope, count, enabled = metadata()
    if not enabled:
        return {"repository_id": entry["repository_id"], "scope": "issues_disabled", "leads": []}
    rows = _pages(get, path + "/issues?state=open&sort=created&direction=asc", limit=500)
    require(type(count) is int and count >= 0, "incomplete")
    counts = {"expected": count, "observed": len(rows),
              "unique_ids": len({r["id"] for r in rows}),
              "unique_numbers": len({r["number"] for r in rows})}
    if len(set(counts.values())) != 1:
        raise IncompleteItems(counts)
    leads = []
    for issue in rows:
        require(positive(issue["id"]) and positive(issue["number"]) and issue["state"] == "open"
                and issue["repository_url"] == "https://api.github.com" + path, "identity")
        if "pull_request" in issue:
            continue
        require(isinstance(issue["labels"], list) and isinstance(issue["title"], str)
                and isinstance(issue["updated_at"], str) and issue["updated_at"]
                and type(issue["locked"]) is bool and (issue["body"] is None or isinstance(issue["body"], str)),
                "malformed")
        leads.append({"id": issue["id"], "number": issue["number"],
                      "version": lifecycle.digest([issue[k] for k in (
                          "updated_at", "title", "body", "labels", "locked", "user")] + [
                          issue.get("parent_issue_url"), issue["sub_issues_summary"],
                          issue["issue_dependencies_summary"]]), **route(repo, issue)})
    branch = get(path + "/branches/" + quote(entry["default_branch"], safe=""))
    require(branch["name"] == entry["default_branch"] and branch["commit"]["sha"] == revision
            and metadata() == (scope, count, enabled), "changed")
    return {"repository_id": entry["repository_id"], "revision": revision, "scope": scope, "leads": leads}


def collect(get, registry, report, producer):
    require(report["producer"] == inventory.sha(producer) and report["write_authorized"] is False
            and report["public_scope"]["discovery_complete"] is True, "invalid_inventory")
    public = {r["repository"]: r for r in registry if r["visibility"] == "public" and positive(r.get("repository_id"))}
    observations = report["observations"]
    selected = {r["repository"]: inventory.sha(r["revision"]) for r in observations if r["state"] == "observed"}
    require(observations and len(selected) == sum(r["state"] == "observed" for r in observations)
            and selected.keys() <= public.keys(), "invalid_selection")
    targets, failures = [], []
    omitted = len(observations) - len(selected)
    for name, revision in selected.items():
        try:
            targets.append(observe(get, public[name], revision))
        except READ_ERRORS as exc:
            reason = str(exc) if isinstance(exc, lifecycle.LifecycleError) else "read_failed"
            failure = {"repository_id": public[name]["repository_id"], "reason": reason}
            if isinstance(exc, IncompleteItems):
                failure["counts"] = exc.counts
            failures.append(failure)
    routes = Counter(lead["route"] for t in targets for lead in t["leads"])
    return {"schema_version": 1, "producer": producer, "targets": targets, "routes": routes,
            "failures": failures, "inventory_skips": omitted, "unknown": omitted + len(failures),
            "write_authorized": False, "model_authorized": False}


def main():
    try:
        client = inventory._build_client(os.environ["GH_TOKEN"])
        report = collect(lambda path: client.request_json("GET", path, max_retries=0),
                         load("registry/repositories.json")["repositories"], json.load(sys.stdin),
                         os.environ["GITHUB_SHA"])
    except READ_ERRORS:
        print(json.dumps({"schema_version": 1, "error": "intake_unavailable",
                          "write_authorized": False, "model_authorized": False}))
        print("Issue intake unavailable: check inventory and reader.", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    print(f"Public intake: {len(report['targets'])} repositories, {sum(report['routes'].values())} issues, "
          f"{report['unknown']} unknown. Observation only.", file=sys.stderr)
    for name, count in sorted(report["routes"].items()):
        print(f"- {name}: {count}", file=sys.stderr)
    return int(bool(report["unknown"]))


if __name__ == "__main__":
    raise SystemExit(main())
