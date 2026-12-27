#!/usr/bin/env python3
"""Inspect public PRs. A separate, selected manual operation can merge one owner PR."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import time

from _github_api import GitHubAPIClient, GitHubAPIError, parse_next_link
import pr_automerge_guard as guard

OWNER = "edithatogo"
OWNER_ID = 15080672
HOME = OWNER + "/repository-standards"
WORKFLOW = "estate-pr-automerge.yml"
MAX_PAGES = 20
RESERVE = 50
ALLOWED_BOTS = frozenset({"renovate", "dependabot"})
DEFAULT_MAX_ACTIONS = 10
MAX_ACTIONS_CAP = 50
BLOCKED_ALLOWED_ROLLUP_STATES = frozenset({"PENDING", "EXPECTED", "SUCCESS"})

# Only ask for an expanded check rollup on a candidate. Nested check suites,
# review comments and per-thread authors multiply GraphQL's requested cost.
REPOSITORY_FIELDS = """
  databaseId nameWithOwner isDisabled isPrivate isFork isArchived visibility
  autoMergeAllowed squashMergeAllowed defaultBranchRef { name target { oid } }
"""
PR_FIELDS = (
    guard.PR_FIELDS
    + """
  title mergeable reviewDecision
  files(first: 20) { totalCount pageInfo { hasNextPage } nodes { path } }
"""
)
PUBLIC_PRS = """
query($name: String!, $cursor: String) {
  rateLimit { remaining }
  repository(owner:"edithatogo", name:$name, followRenames:false) {
    %s
    pullRequests(states:OPEN, first:15, after:$cursor, orderBy:{field:CREATED_AT,direction:ASC}) {
      totalCount pageInfo { hasNextPage endCursor }
      nodes {
        %s
        commits(last:1) { nodes { commit { oid statusCheckRollup { state } } } }
      }
    }
  }
}
""" % (REPOSITORY_FIELDS, PR_FIELDS)
REFRESH = """
query($name: String!, $number: Int!, $id: ID!) {
  rateLimit { remaining }
  repository(owner:"edithatogo", name:$name, followRenames:false) {
    %s
    pullRequest(number:$number) {
      %s
      %s
    }
  }
}
""" % (REPOSITORY_FIELDS, PR_FIELDS, guard.CHECK_FIELDS)


class Hold(ValueError):
    """A local reason code. Never include upstream response text."""


class TimedAPI:
    """Leave time for the receipt even if a repository has many pages or candidates."""

    def __init__(self, api, *, deadline: float | None = None):
        self.api = api
        self.deadline = (time.monotonic() + 1500) if deadline is None else deadline

    def check(self):
        if time.monotonic() >= self.deadline:
            raise Hold("time_budget")

    def request_json(self, *args, **kwargs):
        self.check()
        return self.api.request_json(*args, **kwargs)

    def graphql(self, *args, **kwargs):
        self.check()
        return self.api.graphql(*args, **kwargs)


def inventory(api):
    rows = []
    for page in range(1, MAX_PAGES + 1):
        batch, headers = api.request_json(
            "GET",
            f"/users/{OWNER}/repos?type=owner&sort=full_name&direction=asc&per_page=100&page={page}",
            return_headers=True,
        )
        if not isinstance(batch, list) or len(batch) > 100:
            raise Hold("invalid_inventory_page")
        for r in batch:
            if (
                not isinstance(r, dict)
                or type(r.get("id")) is not int
                or r["id"] < 1
                or r.get("owner", {}).get("login") != OWNER
                or r["owner"].get("id") != OWNER_ID
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", r.get("name", ""))
                or r["name"] in {".", ".."}
                or r.get("full_name") != OWNER + "/" + r["name"]
                or r.get("private") is not False
                or r.get("visibility") != "public"
                or any(
                    type(r.get(k)) is not bool
                    for k in ("disabled", "archived", "fork", "has_pull_requests")
                )
            ):
                raise Hold("invalid_public_scope")
            rows.append(r)
        # Construct the next request locally instead of following a response URL.
        if not parse_next_link(headers.get("link")):
            break
    else:
        raise Hold("inventory_page_budget")
    owner = api.request_json("GET", f"/users/{OWNER}")
    if (
        owner.get("login") != OWNER
        or owner.get("id") != OWNER_ID
        or type(owner.get("public_repos")) is not int
        or len(rows) != owner["public_repos"]
    ):
        raise Hold("inventory_count_mismatch")
    if (
        not rows
        or len({r["id"] for r in rows}) != len(rows)
        or len({r["name"].casefold() for r in rows}) != len(rows)
    ):
        raise Hold("empty_or_duplicate_inventory")
    targets = [
        r for r in rows if not (r["archived"] or r["disabled"] or r["fork"]) and r["has_pull_requests"]
    ]
    return len(rows), sorted(targets, key=lambda r: r["id"])


def restore_cursor(api):
    """Read a scheduling hint, never a decision or consumer file, from the last schedule."""
    root = f"/repos/{HOME}/actions"
    runs = api.request_json(
        "GET", f"{root}/workflows/{WORKFLOW}/runs?event=schedule&branch=main&status=completed&per_page=1"
    )
    for run in runs["workflow_runs"]:
        if (
            run["event"] != "schedule"
            or run["head_branch"] != "main"
            or run["path"] != ".github/workflows/" + WORKFLOW
            or run["repository"]["full_name"] != HOME
            or run["head_repository"]["full_name"] != HOME
        ):
            raise Hold("unexpected_cursor_origin")
        artifacts = api.request_json("GET", f"{root}/runs/{int(run['id'])}/artifacts?per_page=100")
        prefix = f"public-pr-sweep-{run['id']}-{run['run_attempt']}-"
        for item in artifacts["artifacts"]:
            suffix = item["name"].removeprefix(prefix)
            if item["name"].startswith(prefix) and re.fullmatch("[0-9]{1,19}", suffix):
                return int(suffix)
    return 0


def read_repo(api, query, row, **variables):
    result = api.graphql(query, {"name": row["name"], **variables})
    remaining = result["rateLimit"]["remaining"]
    if type(remaining) is not int or remaining < RESERVE:
        raise Hold("rate_limit_reserve")
    r = result["repository"]
    if (
        r["databaseId"] != row["id"]
        or r["nameWithOwner"] != row["full_name"]
        or r["visibility"] != "PUBLIC"
        or r["isPrivate"] is not False
        or any(r[k] is not False for k in ("isDisabled", "isArchived", "isFork"))
        or r["defaultBranchRef"]["name"] != row["default_branch"]
    ):
        raise Hold("repository_scope_changed")
    return r


def pull_requests(api, row):
    cursor = count = snapshot = None
    prs = {}
    cursors = set()
    for _ in range(MAX_PAGES):
        meta = read_repo(api, PUBLIC_PRS, row, cursor=cursor)
        conn = meta.pop("pullRequests")
        if snapshot is None:
            snapshot, count = meta, conn["totalCount"]
        if (
            meta != snapshot
            or type(conn["totalCount"]) is not int
            or conn["totalCount"] != count
            or not isinstance(conn["nodes"], list)
            or len(conn["nodes"]) > 15
        ):
            raise Hold("changed_pr_inventory")
        for pr in conn["nodes"]:
            n = pr["number"]
            if type(n) is not int or n < 1 or n in prs or pr["state"] != "OPEN":
                raise Hold("invalid_pr_identity")
            prs[n] = pr
        info = conn["pageInfo"]
        if info["hasNextPage"] is False:
            if len(prs) != count:
                raise Hold("incomplete_pr_inventory")
            return meta, prs
        cursor = info["endCursor"]
        if (
            info["hasNextPage"] is not True
            or not isinstance(cursor, str)
            or not cursor
            or cursor in cursors
        ):
            raise Hold("invalid_pr_cursor")
        cursors.add(cursor)
    raise Hold("pr_page_budget")


def dependency_key(pr):
    """Exact file scope for advisory grouping. Never infer supersedence from PR order."""
    author = pr.get("author") or {}
    if author.get("__typename") != "Bot" or author.get("login") not in ALLOWED_BOTS:
        return None
    match = re.fullmatch(
        r"(?:(?:build|chore|fix)\(deps[^)]*\):\s*)?(?:bump|update(?: dependency)?)\s+"
        r"(\S+)(?: action)?(?: from \S+)? to \S+(?: \[security\])?",
        pr["title"],
        re.I,
    )
    files = pr.get("files") or {}
    if (
        not match
        or match[1].lower() in {"all", "the"}
        or not files.get("nodes")
        or files["pageInfo"]["hasNextPage"] is not False
        or files["totalCount"] != len(files["nodes"])
    ):
        return None
    return match[1].casefold(), pr["baseRefName"], tuple(sorted(f["path"] for f in files["nodes"]))


def candidate(row, meta, pr, *, refresh=False, duplicate_prs=frozenset()):
    # Renovate owns dependency policy. This controller never self-approves,
    # closes a PR, changes rules, resolves threads or competes for branch updates.
    author = pr.get("author") or {}
    author_type = author.get("__typename") if type(author) is dict else None
    author_login = author.get("login") if type(author) is dict else None
    is_owner = author_type == "User" and author_login == OWNER
    is_bot = author_type == "Bot" and author_login in ALLOWED_BOTS
    if (
        row["full_name"] == HOME
        or not (is_owner or is_bot)
        or pr["number"] in duplicate_prs
        or pr["mergeStateStatus"] not in ("CLEAN", "BLOCKED")
        or pr["mergeable"] != "MERGEABLE"
        or pr["reviewDecision"] not in (None, "APPROVED")
        or pr["baseRefOid"] != meta["defaultBranchRef"]["target"]["oid"]
    ):
        return None
    allowed, _, _ = guard.evaluate_repo_settings(meta, expected_repo=row["full_name"])
    decision, _ = guard.evaluate_pull_request(
        pr,
        expected_owner=OWNER,
        base_branch=row["default_branch"],
        required_label=None,
        allowed_bot_logins=ALLOWED_BOTS,
        repo_settings_eligible=allowed,
    )
    if not decision["eligible"]:
        return None
    commits = pr["commits"]["nodes"]
    if len(commits) != 1 or commits[0]["commit"]["oid"] != pr["headRefOid"]:
        return None
    if decision["action"] == "would_merge_clean":
        if refresh:
            if not guard.verified_required_checks(pr, pr["id"], pr["headRefOid"]):
                return None
        else:
            checks = commits[0]["commit"]["statusCheckRollup"]
            if not (checks and checks.get("state") == "SUCCESS"):
                return None
        return "would_merge_clean"
    if decision["action"] == "would_enable_auto_merge":
        checks = commits[0]["commit"]["statusCheckRollup"]
        if checks is not None and checks.get("state") not in BLOCKED_ALLOWED_ROLLUP_STATES:
            return None
        return "would_enable_auto_merge"
    return None


def inspect_repo(
    api, row, report, number, expected, apply, max_actions=DEFAULT_MAX_ACTIONS, *, write_api=None
):
    mutation_api = api if write_api is None else write_api
    meta, prs = pull_requests(api, row)
    if number and number not in prs:
        raise Hold("selected_pr_unavailable")
    groups = {}
    for pr in prs.values():
        key = dependency_key(pr)
        if key:
            groups.setdefault(key, []).append(pr["number"])
    duplicate_prs = set()
    for numbers in groups.values():
        if len(numbers) > 1:
            report["duplicate_groups"] += 1
            report["advisories"].append({"repository": row["full_name"], "related_prs": sorted(numbers)})
            duplicate_prs.update(numbers)
    for n, pr in prs.items():
        if number and number != n:
            continue
        report["prs_checked"] += 1
        planned = candidate(row, meta, pr, duplicate_prs=duplicate_prs)
        if not planned or (expected and expected != pr["headRefOid"]):
            continue
        if apply and (report["merged"] + report["enabled_auto_merge"]) >= max_actions:
            report["action_cap_reached"] = True
            return
        fresh = read_repo(api, REFRESH, row, number=n, id=pr["id"])
        current = fresh["pullRequest"]
        if (
            not current
            or current["id"] != pr["id"]
            or current["number"] != n
            or any(current[k] != pr[k] for k in ("baseRefOid", "headRefOid", "headRefName"))
        ):
            continue
        fresh_action = candidate(row, fresh, current, refresh=True, duplicate_prs=duplicate_prs)
        if not fresh_action or (
            fresh_action != planned
            and not (planned == "would_enable_auto_merge" and fresh_action == "would_merge_clean")
        ):
            continue
        report["eligible"].append(
            {"repository": row["full_name"], "pr": n, "head": pr["headRefOid"], "action": fresh_action}
        )
        if apply:
            head_oid = expected or pr["headRefOid"]
            if not guard.SHA_RE.fullmatch(head_oid):
                raise Hold("invalid_expected_head")
            if fresh_action == "would_merge_clean":
                try:
                    response = mutation_api.graphql(
                        guard.MERGE_CLEAN_PR_MUTATION,
                        {"pullRequestId": pr["id"], "expectedHeadOid": head_oid},
                        max_retries=0,
                    )
                except Hold:
                    raise
                except (GitHubAPIError, ValueError, AttributeError, LookupError, TypeError) as exc:
                    if isinstance(exc, GitHubAPIError) and limited(exc):
                        raise
                    raise Hold("mutation_outcome_unknown") from exc
                result = response["mergePullRequest"]["pullRequest"]
                if (
                    result["id"] != pr["id"]
                    or result["number"] != n
                    or result["merged"] is not True
                    or result["state"] != "MERGED"
                    or not guard.SHA_RE.fullmatch(result["mergeCommit"]["oid"])
                ):
                    raise Hold("merge_unconfirmed")
                report["merged"] += 1
            else:
                try:
                    response = mutation_api.graphql(
                        guard.ENABLE_AUTOMERGE_MUTATION,
                        {"pullRequestId": pr["id"], "expectedHeadOid": head_oid},
                        max_retries=0,
                    )
                except Hold:
                    raise
                except (GitHubAPIError, ValueError, AttributeError, LookupError, TypeError) as exc:
                    if isinstance(exc, GitHubAPIError) and limited(exc):
                        raise
                    raise Hold("mutation_outcome_unknown") from exc
                result = response["enablePullRequestAutoMerge"]["pullRequest"]
                req = result.get("autoMergeRequest")
                if (
                    result["id"] != pr["id"]
                    or result["number"] != n
                    or not isinstance(req, dict)
                    or req.get("mergeMethod") != guard.MERGE_METHOD
                ):
                    raise Hold("enable_automerge_unconfirmed")
                report["enabled_auto_merge"] += 1


def limited(exc):
    return (
        exc.status == 429
        or "rate limit" in exc.message.lower()
        or "rate_limited" in str(exc.errors).lower()
    )


def sweep(api, report, env, *, write_api=None):
    # Do not render potentially private manual selectors in the Actions preamble.
    if env.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and env.get("GITHUB_EVENT_PATH"):
        inputs = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))["inputs"]
        env = dict(
            env,
            PR_TARGET=inputs.get("repository", ""),
            PR_NUMBER=inputs.get("pull_request", ""),
            EXPECTED_HEAD=inputs.get("expected_head", ""),
            REPO_LIMIT=inputs.get("repo_limit", "0"),
            MAX_ACTIONS_PER_RUN=inputs.get(
                "max_actions", env.get("MAX_ACTIONS_PER_RUN", str(DEFAULT_MAX_ACTIONS))
            ),
        )

    event_name = env.get("GITHUB_EVENT_NAME", "")
    target = env.get("PR_TARGET", "")
    number = env.get("PR_NUMBER", "")
    expected = env.get("EXPECTED_HEAD", "")
    apply = env.get("APPLY_MODE", "false").lower() == "true"
    limit = env.get("REPO_LIMIT", "0")
    raw_max_actions = str(env.get("MAX_ACTIONS_PER_RUN", str(DEFAULT_MAX_ACTIONS)))
    if not re.fullmatch(r"[0-9]{1,3}", raw_max_actions):
        raise Hold("invalid_scope_or_apply")
    max_actions = int(raw_max_actions)
    valid_apply = False
    if apply:
        if event_name == "schedule" and not target and not number and not expected:
            valid_apply = True
        elif event_name == "workflow_dispatch":
            if target and number and expected:
                valid_apply = True
            elif not number and not expected:
                valid_apply = True
    if (
        env.get("PR_OWNER", OWNER) != OWNER
        or env.get("INCLUDE_PRIVATE", "false").lower() != "false"
        or not re.fullmatch(r"[0-9]{1,4}", limit)
        or max_actions < 1
        or max_actions > MAX_ACTIONS_CAP
        or (target and not guard.REPO_RE.fullmatch(target))
        or (target and not target.startswith(OWNER + "/"))
        or (number and (not target or not guard.PR_NUMBER_RE.fullmatch(number)))
        or (expected and (not number or not guard.SHA_RE.fullmatch(expected)))
        or (apply and not valid_apply)
    ):
        raise Hold("invalid_scope_or_apply")
    report["apply"] = apply
    api = TimedAPI(api)
    mutation_api = (
        api
        if (write_api is None or write_api is api.api)
        else TimedAPI(write_api, deadline=api.deadline)
    )
    total, rows = inventory(api)
    report.update(discovered=total, excluded=total - len(rows), deferred=len(rows))
    if target:
        rows = [r for r in rows if r["full_name"] == target]
        if len(rows) != 1:
            raise Hold("target_out_of_scope")
    elif event_name == "schedule":
        cursor = restore_cursor(api)
        offset = next((i for i, r in enumerate(rows) if r["id"] >= cursor), 0)
        rows = rows[offset:] + rows[:offset]
    count = min(len(rows), int(limit) or len(rows))
    report["selected"] = count
    for row in rows[:count]:
        report["next_id"] = row["id"]
        try:
            inspect_repo(
                api,
                row,
                report,
                int(number or "0"),
                expected,
                apply,
                max_actions,
                write_api=mutation_api,
            )
        except (GitHubAPIError, ValueError, AttributeError, LookupError, TypeError) as exc:
            # A broken repository must not starve later ones. Quota exhaustion
            # and ambiguous writes stop the entire attempt immediately.
            if (
                target
                or (isinstance(exc, GitHubAPIError) and limited(exc))
                or (
                    isinstance(exc, Hold)
                    and str(exc)
                    in {
                        "time_budget",
                        "rate_limit_reserve",
                        "merge_unconfirmed",
                        "enable_automerge_unconfirmed",
                        "mutation_outcome_unknown",
                    }
                )
            ):
                raise
            report["failed_ids"].append(row["id"])
            report["deferred"] -= 1
            continue
        if report["action_cap_reached"]:
            break
        report["visited"] += 1
        report["deferred"] -= 1
    remaining_idx = report["visited"] + len(report["failed_ids"])
    report["next_id"] = rows[remaining_idx]["id"] if remaining_idx < len(rows) else 0
    if report["failed_ids"]:
        raise Hold("incomplete_repository_reads")
    if apply and expected and (report["merged"] + report["enabled_auto_merge"]) != 1:
        raise Hold("selected_pr_ineligible")
    report["complete"] = True
    report["estate_complete"] = not target and not report["deferred"]


def main():
    report = dict(
        complete=False,
        estate_complete=False,
        apply=False,
        discovered=0,
        excluded=0,
        selected=0,
        visited=0,
        failed_ids=[],
        deferred=0,
        prs_checked=0,
        duplicate_groups=0,
        advisories=[],
        eligible=[],
        merged=0,
        enabled_auto_merge=0,
        action_cap_reached=False,
        next_id=0,
    )
    try:
        token = os.environ.get("GH_TOKEN", "").strip()
        if not token:
            raise Hold("missing_token")
        read_token = os.environ.get("READ_TOKEN", "").strip()
        client_kwargs = dict(
            max_retries=1,
            timeout=30,
            max_retry_after=15,
            max_response_bytes=8 * 1024 * 1024,
            allowed_hosts=guard.ALLOWED_API_HOSTS,
            strict_json=True,
        )
        write_api = GitHubAPIClient(token, **client_kwargs)
        read_api = (
            GitHubAPIClient(read_token, **client_kwargs)
            if read_token and read_token != token
            else write_api
        )
        sweep(read_api, report, os.environ, write_api=write_api)
    except Hold as exc:
        report["error"] = str(exc)
    except GitHubAPIError as exc:
        report["error"] = "rate_limit" if limited(exc) else "github_api_failure"
        report["http_status"] = exc.status
    except (ValueError, AttributeError, LookupError, TypeError, OSError):
        report["error"] = "unverified_response"
    payload = json.dumps(report, sort_keys=True)
    if out := os.environ.get("SWEEP_REPORT"):
        Path(out).write_text(payload + "\n", encoding="utf-8")
    if output := os.environ.get("GITHUB_OUTPUT"):
        with Path(output).open("a", encoding="utf-8") as handle:
            print(f"next_id={report['next_id']}", file=handle)
    print(payload)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
