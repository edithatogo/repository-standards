"""Read-only branch update decisions. No API calls, writes or provider text in output."""

from __future__ import annotations

import sys
from typing import Any, BinaryIO, TextIO

import pr_automerge_guard as guard


# Use the REST listing's node ID to ask GitHub which contexts are required
# for this PR. Check the ID returned by the numbered PR lookup independently.
QUERY = """query($owner:String!, $name:String!, $number:Int!, $id:ID!) {
  repository(owner:$owner, name:$name, followRenames:false) {
    databaseId nameWithOwner isPrivate isFork isDisabled isArchived visibility
    defaultBranchRef { name target { oid } }
    pullRequest(number:$number) {
      %s
      %s
    }
  }
}""" % (guard.PR_FIELDS, guard.CHECK_FIELDS)


def decide(
    response: dict[str, Any], expected: dict[str, Any], number: int, node_id: str
) -> str:
    """Return a fixed skip reason or the exact pair of revisions eligible for refresh."""
    repo = response["data"]["repository"]
    pr = repo["pullRequest"]
    if (
        response.get("errors") is not None
        or type(repo["databaseId"]) is not int
        or repo["databaseId"] != expected["id"]
        or repo["nameWithOwner"] != expected["full_name"]
        or repo["visibility"] != "PUBLIC"
        or any(repo[k] is not False for k in ("isPrivate", "isFork", "isDisabled", "isArchived"))
        or type(pr["number"]) is not int
        or pr["number"] != number
        or not node_id
        or pr["id"] != node_id
    ):
        raise ValueError("identity")

    if pr["state"] != "OPEN" or pr["isDraft"] is not False or pr["isCrossRepository"] is not False:
        return "skip:not an open same-repository non-draft PR"
    request = pr["autoMergeRequest"]
    if request is None:
        return "skip:auto-merge is not enabled"
    if not isinstance(request["enabledAt"], str) or not request["enabledAt"].strip():
        raise ValueError("auto-merge")
    if pr["mergeable"] != "MERGEABLE" or pr["mergeStateStatus"] != "BEHIND":
        return "skip:not a mergeable behind branch"
    author = pr["author"]
    if not isinstance(author["login"], str) or not author["login"]:
        raise ValueError("author")
    if author["__typename"] != "User" or author["login"].casefold() != expected["owner"].casefold():
        return "skip:only owner PRs can be updated here"
    _, _, holds = guard.review_evidence(pr)
    if holds or pr["reviewDecision"] not in (None, "APPROVED"):
        return "skip:missing opt-in, hold or incomplete review"
    default = repo["defaultBranchRef"]
    if (
        not guard.live_branch_matches(pr, "baseRef")
        or not guard.live_branch_matches(pr, "headRef")
        or pr["baseRefName"] != default["name"]
        or pr["baseRefOid"] != default["target"]["oid"]
    ):
        return "skip:unverified default branch or change to a branch tip"

    head = pr["headRefOid"]
    (node,) = pr["commits"]["nodes"]
    commit = node["commit"]
    if commit["oid"] != head:
        raise ValueError("commit")
    rollup = commit["statusCheckRollup"]
    if rollup is None:
        return "skip:missing check rollup"
    if (
        guard.complete_check_page(rollup["contexts"]) is None
        or guard.complete_check_page(commit["checkSuites"]) is None
    ):
        raise ValueError("incomplete checks")
    if not guard.verified_required_checks(pr, node_id, head):
        return "skip:required checks or Actions suites have not passed"
    return f"merge:{head}:{pr['baseRefOid']}"


def main(args: list[str], source: BinaryIO, output: TextIO) -> int:
    if args == ["--query"]:
        print(QUERY, file=output)
        return 0
    try:
        raw, number, node_id = args
        expected = guard.strict_json_loads(raw)
        response = guard.strict_json_loads(source.read(guard.MAX_RESPONSE_BYTES + 1))
        print(decide(response, expected, int(number), node_id), file=output)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], sys.stdin.buffer, sys.stdout))
