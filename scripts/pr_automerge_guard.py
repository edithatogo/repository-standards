#!/usr/bin/env python3
"""Fail-closed solo-maintainer opt-in auto-merge guard.

Evaluates open pull requests against strict repository and PR eligibility gates
and, only when explicitly invoked with ``--apply``:
- calls GitHub's GraphQL ``enablePullRequestAutoMerge`` mutation
  with ``expectedHeadOid`` and ``mergeMethod: SQUASH`` when the PR is blocked, or
- executes a protected ``mergePullRequest`` mutation bound strictly to
  ``expectedHeadOid`` (``mergeMethod: SQUASH``) when the PR is already in
  ``CLEAN`` merge state (or when ``enablePullRequestAutoMerge`` returns
  GitHub's ``"Pull request is in clean status"`` error and a fresh read agrees).

Both mutations require a fresh eligible snapshot with matching live branch tips,
verified Actions suites and successful required checks.
This is not an atomic base lease; strict native protections must remain in force.

Never force-merges, never bypasses branch protection or required status checks,
and never resolves review threads.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any, Callable

from _github_api import (
    ALLOWED_API_HOSTS,
    DEFAULT_TIMEOUT_SECONDS,
    GitHubAPIClient,
    GitHubAPIError,
    resolve_github_token,
    strict_json_loads as _shared_strict_json_loads,
    validate_api_url,
)

SCHEMA_VERSION = 1
DEFAULT_API_URL = "https://api.github.com/graphql"
DEFAULT_BASE_BRANCH = "main"
REQUIRED_LABEL = "automerge"
MERGE_METHOD = "SQUASH"
CLEAN_MERGE_STATE = "CLEAN"
CLEAN_STATUS_ERROR_MARKER = "pull request is in clean status"
REQUEST_TIMEOUT_SECONDS = DEFAULT_TIMEOUT_SECONDS
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_PR_PAGES = 5

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
PR_NUMBER_RE = re.compile(r"^[1-9][0-9]{0,18}$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

PR_FIELDS = """
id
number
state
isDraft
isCrossRepository
baseRefName
baseRef { name prefix target { oid } }
headRef { name prefix target { oid } }
headRefOid
mergeStateStatus
mergeable
reviewDecision
author { login __typename ... on Bot { id } }
headRefName
baseRefOid
labels(first: 50) {
  pageInfo { hasNextPage }
  nodes { name }
}
reviewThreads(first: 100) {
  pageInfo { hasNextPage }
  nodes { isResolved }
}
autoMergeRequest {
  enabledAt
  mergeMethod
}
""".strip()

REPOSITORY_FIELDS = """
    nameWithOwner
    isArchived
    isPrivate
    visibility
    isDisabled
    isFork
    autoMergeAllowed
    squashMergeAllowed
    defaultBranchRef { name }
""".strip()

OPEN_PRS_QUERY = f"""
query($owner: String!, $repo: String!, $cursor: String) {{
  repository(owner: $owner, name: $repo, followRenames: false) {{
    {REPOSITORY_FIELDS}
    pullRequests(
      states: OPEN
      first: 100
      after: $cursor
      orderBy: {{field: CREATED_AT, direction: ASC}}
    ) {{
      pageInfo {{
        hasNextPage
        endCursor
      }}
      nodes {{
        {PR_FIELDS}
      }}
    }}
  }}
}}
""".strip()

SINGLE_PR_QUERY = f"""
query($owner: String!, $repo: String!, $number: Int!) {{
  repository(owner: $owner, name: $repo, followRenames: false) {{
    {REPOSITORY_FIELDS}
    pullRequest(number: $number) {{
      {PR_FIELDS}
    }}
  }}
}}
""".strip()

ENABLE_AUTOMERGE_MUTATION = """
mutation($pullRequestId: ID!, $expectedHeadOid: GitObjectID!) {
  enablePullRequestAutoMerge(input: {pullRequestId: $pullRequestId, mergeMethod: SQUASH, expectedHeadOid: $expectedHeadOid}) {
    pullRequest {
      id
      number
      autoMergeRequest {
        enabledAt
        mergeMethod
      }
    }
  }
}
""".strip()

MERGE_CLEAN_PR_MUTATION = """
mutation($pullRequestId: ID!, $expectedHeadOid: GitObjectID!) {
  mergePullRequest(input: {pullRequestId: $pullRequestId, mergeMethod: SQUASH, expectedHeadOid: $expectedHeadOid}) {
    pullRequest {
      id
      number
      merged
      state
      mergeCommit {
        oid
      }
    }
  }
}
""".strip()

# Only GitHub Actions (app 15368). Other apps can leave empty, queued suites
# indefinitely. Their actual checks are still required to pass in the rollup.
CHECK_FIELDS = """
commits(last:1) { nodes { commit { oid
checkSuites(first:100, filterBy:{appId:15368}) {
  totalCount pageInfo { hasNextPage }
  nodes { status conclusion }
}
statusCheckRollup {
  state
  contexts(first:100) {
    totalCount pageInfo { hasNextPage }
    nodes {
      __typename
      ... on CheckRun { status conclusion isRequired(pullRequestId:$id) }
      ... on StatusContext { state isRequired(pullRequestId:$id) }
    }
  }
} } } }
""".strip()

REQUIRED_CHECKS_QUERY = """
query($id: ID!) {
  node(id:$id) {
    ... on PullRequest { id headRefOid %s }
  }
}
""".strip() % CHECK_FIELDS

READ_ONLY_QUERIES = frozenset({OPEN_PRS_QUERY, SINGLE_PR_QUERY, REQUIRED_CHECKS_QUERY})
ALLOWED_MUTATIONS = frozenset({ENABLE_AUTOMERGE_MUTATION, MERGE_CLEAN_PR_MUTATION})


class GuardAPIError(RuntimeError):
    """Sanitized API transport or GraphQL error that never carries secrets."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def strict_json_loads(raw: bytes | str) -> Any:
    """Parse JSON strictly, rejecting duplicate object keys and non-finite numbers."""
    return _shared_strict_json_loads(raw, max_bytes=MAX_RESPONSE_BYTES)


def _is_clean_status_graphql_error(errors: Any) -> bool:
    """Return True iff every GraphQL error explicitly reports clean PR status."""
    if type(errors) is not list or not errors:
        return False
    return all(
        type(item) is dict
        and type(item.get("message")) is str
        and item["message"].casefold() == CLEAN_STATUS_ERROR_MARKER
        and item.get("type", "UNPROCESSABLE") == "UNPROCESSABLE"
        and item.get("path", ["enablePullRequestAutoMerge"]) == ["enablePullRequestAutoMerge"]
        for item in errors
    )


def validate_repo_and_owner(repo: str, owner: str | None = None) -> tuple[str, str, str]:
    """Validate repository ``owner/name`` and ensure expected owner matches repo owner."""
    if not isinstance(repo, str) or not REPO_RE.fullmatch(repo):
        raise ValueError("invalid_repository")
    repo_owner, repo_name = repo.split("/", 1)
    if not OWNER_RE.fullmatch(repo_owner):
        raise ValueError("invalid_repository_owner")
    expected_owner = repo_owner if owner is None or owner == "" else owner
    if not isinstance(expected_owner, str) or not OWNER_RE.fullmatch(expected_owner):
        raise ValueError("invalid_expected_owner")
    if expected_owner != repo_owner:
        raise ValueError("owner_repository_mismatch")
    return repo_owner, repo_name, expected_owner


def parse_pr_number(raw: str | int | None) -> int | None:
    """Validate optional PR number as a strict positive integer."""
    if raw is None or raw == "":
        return None
    if type(raw) is int:
        if raw < 1:
            raise ValueError("invalid_pr_number")
        return raw
    if isinstance(raw, str) and PR_NUMBER_RE.fullmatch(raw):
        return int(raw)
    raise ValueError("invalid_pr_number")


def _validate_api_url(api_url: str) -> str:
    return validate_api_url(api_url, allowed_hosts=ALLOWED_API_HOSTS)


def _map_api_error(query: str, exc: GitHubAPIError) -> GuardAPIError:
    if exc.error_code == "graphql_errors":
        if query == ENABLE_AUTOMERGE_MUTATION and _is_clean_status_graphql_error(exc.errors):
            return GuardAPIError("graphql_pr_in_clean_status")
        return GuardAPIError("graphql_errors")
    if exc.error_code in {
        "response_too_large",
        "invalid_json_response",
        "invalid_graphql_payload",
        "missing_graphql_data",
        "request_timeout",
        "network_error",
        "transport_os_error",
    }:
        return GuardAPIError(exc.error_code)
    if exc.status is not None:
        if exc.status in (401, 403):
            return GuardAPIError(f"http_{exc.status}_unauthorized")
        if exc.status == 429:
            return GuardAPIError("http_429_rate_limited")
        if exc.error_code == f"http_{exc.status}_unexpected":
            return GuardAPIError(exc.error_code)
        return GuardAPIError(f"http_{exc.status}_error")
    return GuardAPIError(exc.error_code or "transport_os_error")


class GitHubGraphQLClient:
    """HTTPS GraphQL client backed by ``_github_api`` with strict operation allowlist."""

    def __init__(
        self,
        token: str,
        *,
        allow_mutations: bool = False,
        api_url: str = DEFAULT_API_URL,
        timeout: int = REQUEST_TIMEOUT_SECONDS,
        opener: Callable[..., Any] | None = None,
        sleep: Callable[[float], Any] | None = None,
    ) -> None:
        if not isinstance(token, str) or not token.strip():
            raise ValueError("missing_github_token")
        self._token = token.strip()
        self._allow_mutations = bool(allow_mutations)
        self._api_url = _validate_api_url(api_url)
        self._timeout = int(timeout)
        self._api = GitHubAPIClient(
            token=self._token,
            api_base=self._api_url,
            timeout=self._timeout,
            user_agent="repository-standards-pr-automerge-guard/1",
            allowed_hosts=ALLOWED_API_HOSTS,
            max_response_bytes=MAX_RESPONSE_BYTES,
            strict_json=True,
            opener=opener,
            sleep=sleep,
        )

    def execute(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        """Execute an allowlisted GraphQL query or mutation."""
        if query in READ_ONLY_QUERIES:
            is_mutation = False
        elif query in ALLOWED_MUTATIONS:
            if not self._allow_mutations:
                raise ValueError("mutations_not_authorized")
            is_mutation = True
        else:
            raise ValueError("disallowed_graphql_operation")

        try:
            return self._api.graphql(
                query,
                variables,
                graphql_url=self._api_url,
                max_retries=(0 if is_mutation else None),
            )
        except GitHubAPIError as exc:
            raise _map_api_error(query, exc) from None


def _extract_strict_bool_setting(
    repo_data: dict[str, Any], primary_key: str, fallback_key: str
) -> bool | None:
    has_primary = primary_key in repo_data
    has_fallback = fallback_key in repo_data
    if has_primary and has_fallback:
        p_val = repo_data[primary_key]
        f_val = repo_data[fallback_key]
        if type(p_val) is bool and type(f_val) is bool and p_val is f_val:
            return p_val
        return None
    if has_primary:
        val = repo_data[primary_key]
        return val if type(val) is bool else None
    if has_fallback:
        val = repo_data[fallback_key]
        return val if type(val) is bool else None
    return None


def evaluate_repo_settings(
    repo_data: Any, expected_repo: str, *, expected_default: str | None = None
) -> tuple[bool, list[str], dict[str, Any]]:
    """Fail-closed validation of repository identity and auto-merge / squash settings."""
    reasons: list[str] = []
    if type(repo_data) is not dict:
        reasons.append("invalid_repository_payload")
        return (
            False,
            reasons,
            {
                "allow_auto_merge": None,
                "allow_squash_merge": None,
                "eligible": False,
                "is_archived": None,
                "name_with_owner": None,
                "reasons": list(reasons),
            },
        )

    name_with_owner = repo_data.get("nameWithOwner")
    if (
        type(name_with_owner) is not str
        or name_with_owner.casefold() != expected_repo.casefold()
    ):
        reasons.append("repository_identity_mismatch")

    if expected_default is not None:
        default_ref = repo_data.get("defaultBranchRef")
        if type(default_ref) is not dict or default_ref.get("name") != expected_default:
            reasons.append("default_branch_changed")

    is_archived = repo_data.get("isArchived")
    if is_archived is not False:
        reasons.append("repository_archived_or_unknown")
    if repo_data.get("visibility") != "PUBLIC" or any(
        repo_data.get(field) is not False for field in ("isPrivate", "isDisabled", "isFork")
    ):
        reasons.append("repository_outside_public_scope")

    allow_auto_merge = _extract_strict_bool_setting(
        repo_data, "autoMergeAllowed", "allow_auto_merge"
    )
    if allow_auto_merge is not True:
        reasons.append("repo_auto_merge_disabled")

    allow_squash_merge = _extract_strict_bool_setting(
        repo_data, "squashMergeAllowed", "allow_squash_merge"
    )
    if allow_squash_merge is not True:
        reasons.append("repo_squash_merge_disabled")

    eligible = len(reasons) == 0
    summary = {
        "allow_auto_merge": allow_auto_merge,
        "allow_squash_merge": allow_squash_merge,
        "eligible": eligible,
        "is_archived": is_archived if type(is_archived) is bool else None,
        "name_with_owner": name_with_owner if type(name_with_owner) is str else None,
        "reasons": list(reasons),
    }
    return eligible, reasons, summary


@dataclass(frozen=True)
class VerifiedAppOperation:
    """Verifier-only binding, not accepted from the PR, CLI, label or environment."""
    repository: str
    installation_id: int
    author_node_id: str
    pr_node_id: str
    number: int
    base: str
    head: str
    operation_key: str
    change_class: str
    checked_head: str
    reviewed_head: str

    def matches(self, pr, owner):
        author = pr.get("author")
        return (self.change_class == "upgrade" and self.repository.startswith(owner + "/")
                and type(self.installation_id) is int and self.installation_id > 0
                and type(author) is dict and author.get("__typename") == "Bot"
                and self.author_node_id and author.get("id") == self.author_node_id
                and pr.get("id") == self.pr_node_id and pr.get("number") == self.number
                and re.fullmatch("[0-9a-f]{64}", self.operation_key)
                and pr.get("headRefName") == "automation/f03-maintenance/" + self.operation_key
                and SHA_RE.fullmatch(self.base) and pr.get("baseRefOid") == self.base
                and self.head == self.checked_head == self.reviewed_head == pr.get("headRefOid")
                and pr.get("mergeStateStatus") == CLEAN_MERGE_STATE)


def live_branch_matches(pr: dict[str, Any], field: str) -> bool:
    """PR OIDs can lag the branch tips even after the base has advanced."""
    ref = pr.get(field)
    name = pr.get(field + "Name")
    oid = pr.get(field + "Oid")
    return (
        type(name) is str and bool(name.strip())
        and type(oid) is str and bool(SHA_RE.fullmatch(oid)) and oid != "0" * 40
        and type(ref) is dict and ref.get("prefix") == "refs/heads/"
        and ref.get("name") == name and type(ref.get("target")) is dict
        and ref["target"].get("oid") == oid
    )


def complete_check_page(page: Any) -> list[dict[str, Any]] | None:
    """Reject incomplete or malformed evidence for either bounded connection."""
    if not isinstance(page, dict) or not isinstance(page.get("pageInfo"), dict):
        return None
    nodes = page.get("nodes")
    if (page["pageInfo"].get("hasNextPage") is not False or not isinstance(nodes, list)
            or type(page.get("totalCount")) is not int or page["totalCount"] != len(nodes)
            or len(nodes) > 100 or not all(isinstance(node, dict) for node in nodes)):
        return None
    return nodes


def native_suites_pass(suites: Any) -> bool:
    """A workflow startup failure can have no jobs and no rollup context."""
    nodes = complete_check_page(suites)
    return nodes is not None and all(
        suite.get("status") == "COMPLETED"
        and suite.get("conclusion") in ("SUCCESS", "NEUTRAL", "SKIPPED")
        for suite in nodes
    )


def required_checks_pass(rollup: Any) -> bool:
    """Require a complete green rollup and at least one actually passing required check."""
    if not isinstance(rollup, dict) or rollup.get("state") != "SUCCESS":
        return False
    nodes = complete_check_page(rollup.get("contexts"))
    if nodes is None:
        return False
    required = False
    for check in nodes:
        if type(check.get("isRequired")) is not bool:
            return False
        required |= check["isRequired"]
        if check.get("__typename") == "StatusContext":
            if check.get("state") != "SUCCESS":
                return False
        elif check.get("__typename") == "CheckRun" and check.get("status") == "COMPLETED":
            allowed = ("SUCCESS",) if check["isRequired"] else ("SUCCESS", "NEUTRAL", "SKIPPED")
            if check.get("conclusion") not in allowed:
                return False
        else:
            return False
    return required


def verified_required_checks(pr: Any, pr_id: str, head: str) -> bool:
    """Bind required checks to the same PR and commit as the planned merge."""
    if not isinstance(pr, dict) or pr.get("id") != pr_id or pr.get("headRefOid") != head:
        return False
    try:
        (node,) = pr["commits"]["nodes"]
        commit = node["commit"]
        return (commit["oid"] == head and native_suites_pass(commit["checkSuites"])
                and required_checks_pass(commit["statusCheckRollup"]))
    except (KeyError, TypeError, ValueError):
        return False


def review_evidence(
    pr: dict[str, Any], required_label: str | None = REQUIRED_LABEL,
) -> tuple[list[str], int | None, list[str]]:
    """Use the same label and unresolved thread holds for every PR writer."""
    reasons: list[str] = []
    labels_list: list[str] = []
    labels_obj = pr.get("labels")
    if (
        type(labels_obj) is not dict
        or type(labels_obj.get("pageInfo")) is not dict
        or type(labels_obj["pageInfo"].get("hasNextPage")) is not bool
        or type(labels_obj.get("nodes")) is not list
        or not all(
            type(node) is dict and type(node.get("name")) is str
            for node in labels_obj["nodes"]
        )
    ):
        reasons.append("invalid_labels")
    else:
        labels_list = sorted({node["name"] for node in labels_obj["nodes"]})
        if labels_obj["pageInfo"]["hasNextPage"] is True:
            reasons.append("labels_truncated")
        if any(label.casefold() in {"agent:hold", "hold", "do not merge", "do-not-merge", "blocked"}
               for label in labels_list):
            reasons.append("merge_on_hold")
        if (
            required_label is not None
            and required_label not in labels_list
            and labels_obj["pageInfo"]["hasNextPage"] is False
        ):
            reasons.append("missing_automerge_label")

    unresolved_count: int | None = None
    threads_obj = pr.get("reviewThreads")
    if (
        type(threads_obj) is not dict
        or type(threads_obj.get("pageInfo")) is not dict
        or type(threads_obj["pageInfo"].get("hasNextPage")) is not bool
        or type(threads_obj.get("nodes")) is not list
        or not all(
            type(node) is dict and type(node.get("isResolved")) is bool
            for node in threads_obj["nodes"]
        )
    ):
        reasons.append("invalid_review_threads")
    elif threads_obj["pageInfo"]["hasNextPage"] is not False:
        reasons.append("review_threads_truncated")
    else:
        unresolved_count = sum(
            1 for node in threads_obj["nodes"] if node["isResolved"] is False
        )
        if unresolved_count > 0:
            reasons.append("unresolved_review_threads")
    return labels_list, unresolved_count, reasons


def evaluate_pull_request(
    pr: Any,
    *,
    expected_owner: str,
    base_branch: str = DEFAULT_BASE_BRANCH,
    required_label: str | None = REQUIRED_LABEL,
    allowed_bot_logins: frozenset[str] = frozenset(),
    repo_settings_eligible: bool = True,
    repo_settings_reasons: tuple[str, ...] | list[str] = (),
    app_operation: VerifiedAppOperation | None = None,
) -> tuple[dict[str, Any], str | None]:
    """Evaluate one PR record fail-closed.

    Returns ``(decision_record, pull_request_node_id_or_None)``.
    The node ID is returned only when the PR is eligible.
    """
    reasons: list[str] = []
    if type(pr) is not dict:
        return (
            {
                "action": "skip",
                "author": None,
                "eligible": False,
                "head_sha": None,
                "labels": [],
                "merge_state_status": None,
                "number": None,
                "reasons": ["invalid_pr_payload"],
                "unresolved_review_threads": None,
            },
            None,
        )

    number = pr.get("number")
    valid_number = number if (type(number) is int and number > 0) else None
    if valid_number is None:
        reasons.append("invalid_pr_number")

    pr_id = pr.get("id")
    valid_id = pr_id if (type(pr_id) is str and bool(pr_id.strip())) else None
    if valid_id is None:
        reasons.append("missing_pr_id")

    head_sha = pr.get("headRefOid")
    valid_head_sha = (
        head_sha if (type(head_sha) is str and bool(SHA_RE.fullmatch(head_sha))) else None
    )
    if valid_head_sha is None:
        reasons.append("invalid_head_sha")

    raw_merge_state = pr.get("mergeStateStatus")
    merge_state_status = (
        raw_merge_state
        if (type(raw_merge_state) is str and bool(raw_merge_state.strip()))
        else None
    )

    if pr.get("state") != "OPEN":
        reasons.append("state_not_open")

    if pr.get("isDraft") is not False:
        reasons.append("pr_is_draft")

    if pr.get("baseRefName") != base_branch:
        reasons.append("base_branch_mismatch")

    if not live_branch_matches(pr, "baseRef"):
        reasons.append("base_tip_unverified")
    if not live_branch_matches(pr, "headRef"):
        reasons.append("head_tip_unverified")
    if merge_state_status not in (CLEAN_MERGE_STATE, "BLOCKED"):
        reasons.append("merge_state_not_actionable")
    if pr.get("mergeable") != "MERGEABLE":
        reasons.append("mergeability_unverified")
    if "reviewDecision" not in pr or pr["reviewDecision"] not in (None, "APPROVED"):
        reasons.append("review_not_clear")

    if pr.get("isCrossRepository") is not False:
        reasons.append("cross_repository_pr")

    author_obj = pr.get("author")
    author_login = (
        author_obj.get("login")
        if (type(author_obj) is dict and type(author_obj.get("login")) is str)
        else None
    )
    if app_operation is not None:
        if (type(app_operation) is not VerifiedAppOperation or not author_login
                or not app_operation.matches(pr, expected_owner)):
            reasons.append("unverified_app_operation")
    else:
        is_owner = (
            author_login is not None
            and author_login == expected_owner
            and author_obj.get("__typename") == "User"
        )
        is_allowed_bot = (
            bool(allowed_bot_logins)
            and type(author_obj) is dict
            and author_obj.get("__typename") == "Bot"
            and author_login in allowed_bot_logins
        )
        if not (is_owner or is_allowed_bot):
            reasons.append("author_not_owner")

    labels_list, unresolved_count, review_holds = review_evidence(pr, required_label)
    reasons.extend(review_holds)

    if "autoMergeRequest" not in pr:
        reasons.append("automerge_state_unknown")
    elif pr["autoMergeRequest"] is not None:
        reasons.append("automerge_already_enabled")

    if not repo_settings_eligible:
        for reason in repo_settings_reasons:
            if reason not in reasons:
                reasons.append(reason)
        if not repo_settings_reasons and "repo_settings_ineligible" not in reasons:
            reasons.append("repo_settings_ineligible")

    eligible = len(reasons) == 0
    if not eligible:
        planned_action = "skip"
    elif merge_state_status == CLEAN_MERGE_STATE:
        planned_action = "would_merge_clean"
    else:
        planned_action = "would_enable_auto_merge"

    decision = {
        "action": planned_action,
        "author": author_login,
        "eligible": eligible,
        "head_sha": valid_head_sha,
        "labels": labels_list,
        "merge_state_status": merge_state_status,
        "number": valid_number,
        "reasons": reasons,
        "unresolved_review_threads": unresolved_count,
    }
    return decision, (valid_id if eligible else None)


def _fetch_repository_and_prs(
    client: GitHubGraphQLClient,
    *,
    owner: str,
    repo_name: str,
    pr_number: int | None,
) -> tuple[Any, list[Any], bool]:
    if pr_number is not None:
        data = client.execute(
            SINGLE_PR_QUERY,
            {"owner": owner, "repo": repo_name, "number": pr_number},
        )
        repo_data = data.get("repository")
        if type(repo_data) is not dict:
            raise GuardAPIError("repository_not_found")
        pr_node = repo_data.get("pullRequest")
        if pr_node is None:
            raise GuardAPIError("pull_request_not_found")
        if type(pr_node) is not dict or pr_node.get("number") != pr_number:
            raise GuardAPIError("pull_request_mismatch")
        return repo_data, [pr_node], False

    all_nodes: list[Any] = []
    cursor: str | None = None
    repo_data: Any = None
    incomplete_listing = False

    for _page in range(MAX_PR_PAGES):
        data = client.execute(
            OPEN_PRS_QUERY,
            {"owner": owner, "repo": repo_name, "cursor": cursor},
        )
        current_repo = data.get("repository")
        if type(current_repo) is not dict:
            raise GuardAPIError("repository_not_found")
        if repo_data is None:
            repo_data = current_repo
        pr_conn = current_repo.get("pullRequests")
        if type(pr_conn) is not dict:
            raise GuardAPIError("invalid_pull_requests_connection")
        nodes = pr_conn.get("nodes")
        page_info = pr_conn.get("pageInfo")
        if (
            type(nodes) is not list
            or type(page_info) is not dict
            or type(page_info.get("hasNextPage")) is not bool
        ):
            raise GuardAPIError("invalid_pull_requests_page")
        all_nodes.extend(nodes)
        if page_info["hasNextPage"] is False:
            break
        end_cursor = page_info.get("endCursor")
        if type(end_cursor) is not str or not end_cursor:
            incomplete_listing = True
            break
        cursor = end_cursor
    else:
        incomplete_listing = True

    return repo_data, all_nodes, incomplete_listing


def _fresh_checks_pass(client: GitHubGraphQLClient, pr_id: str, expected_head_oid: str) -> bool:
    if not isinstance(expected_head_oid, str) or not SHA_RE.fullmatch(expected_head_oid):
        raise GuardAPIError("invalid_expected_head_oid")
    checks = client.execute(REQUIRED_CHECKS_QUERY, {"id": pr_id})
    return verified_required_checks(checks.get("node"), pr_id, expected_head_oid)


def _enable_automerge(
    client: GitHubGraphQLClient, *, pr_id: str, pr_number: int, expected_head_oid: str
) -> bool:
    if not _fresh_checks_pass(client, pr_id, expected_head_oid):
        raise GuardAPIError("required_checks_unverified")
    data = client.execute(
        ENABLE_AUTOMERGE_MUTATION, {"pullRequestId": pr_id, "expectedHeadOid": expected_head_oid}
    )
    payload = data.get("enablePullRequestAutoMerge")
    if type(payload) is not dict:
        return False
    pr_obj = payload.get("pullRequest")
    if type(pr_obj) is not dict:
        return False
    if pr_obj.get("id") != pr_id or pr_obj.get("number") != pr_number:
        return False
    req = pr_obj.get("autoMergeRequest")
    return type(req) is dict and req.get("mergeMethod") == MERGE_METHOD


def _merge_clean_pr(
    client: GitHubGraphQLClient,
    *,
    pr_id: str,
    pr_number: int,
    expected_head_oid: str,
) -> bool:
    """Execute a protected squash merge bound strictly to ``expectedHeadOid``."""
    if not _fresh_checks_pass(client, pr_id, expected_head_oid):
        raise GuardAPIError("required_checks_unverified")
    data = client.execute(
        MERGE_CLEAN_PR_MUTATION,
        {"pullRequestId": pr_id, "expectedHeadOid": expected_head_oid},
    )
    payload = data.get("mergePullRequest")
    if type(payload) is not dict:
        return False
    pr_obj = payload.get("pullRequest")
    if type(pr_obj) is not dict:
        return False
    if pr_obj.get("id") != pr_id or pr_obj.get("number") != pr_number:
        return False
    return pr_obj.get("merged") is True and pr_obj.get("state") == "MERGED"


def _apply_decision(
    client: GitHubGraphQLClient,
    *,
    decision: dict[str, Any],
    node_id: str | None,
    original: dict[str, Any],
    refresh: Callable[[dict[str, Any], str], bool],
    errors: list[str],
) -> None:
    pr_num = decision["number"]
    head_sha = decision["head_sha"]
    if node_id is None or pr_num is None or head_sha is None:
        decision["action"] = "error"
        decision["reasons"].append("apply_precondition_failed")
        errors.append(f"pr_{pr_num}_apply_precondition_failed")
        return

    def still_eligible(state: str) -> bool:
        try:
            if refresh(original, state):
                return True
        except GuardAPIError as exc:
            decision["action"] = "error"
            decision["reasons"].append(f"refresh_{exc.code}")
            errors.append(f"pr_{pr_num}_refresh_{exc.code}")
        else:
            decision["action"] = "skip"
            decision["reasons"].append("pr_eligibility_changed")
        decision["eligible"] = False
        return False

    def _run_protected_clean_merge() -> None:
        if not still_eligible(CLEAN_MERGE_STATE):
            return
        try:
            merged = _merge_clean_pr(
                client,
                pr_id=node_id,
                pr_number=pr_num,
                expected_head_oid=head_sha,
            )
        except GuardAPIError as exc:
            decision["action"] = "error"
            decision["reasons"].append(f"merge_clean_pr_{exc.code}")
            errors.append(f"pr_{pr_num}_merge_clean_pr_{exc.code}")
            return
        if merged:
            decision["action"] = "merged_clean_pr"
        else:
            decision["action"] = "error"
            decision["reasons"].append("merge_clean_pr_unconfirmed")
            errors.append(f"pr_{pr_num}_merge_clean_pr_unconfirmed")

    if decision["merge_state_status"] == CLEAN_MERGE_STATE:
        _run_protected_clean_merge()
        return

    if not still_eligible("BLOCKED"):
        return
    try:
        confirmed = _enable_automerge(
            client, pr_id=node_id, pr_number=pr_num, expected_head_oid=head_sha
        )
    except GuardAPIError as exc:
        if exc.code == "graphql_pr_in_clean_status":
            _run_protected_clean_merge()
            return
        if exc.code == "required_checks_unverified":
            # A blocked PR may still be running checks. Wait for the next sweep.
            decision.update(eligible=False, action="skip")
            decision["reasons"].append(exc.code)
            return
        decision["action"] = "error"
        decision["reasons"].append(f"enable_automerge_{exc.code}")
        errors.append(f"pr_{pr_num}_{exc.code}")
        return

    if confirmed:
        decision["action"] = "enabled_auto_merge"
    else:
        decision["action"] = "error"
        decision["reasons"].append("enable_automerge_unconfirmed")
        errors.append(f"pr_{pr_num}_enable_automerge_unconfirmed")


def validate_allowed_bot_logins(raw: Any) -> frozenset[str]:
    """Validate an allowlist of explicit GitHub Bot logins."""
    if raw is None:
        return frozenset()
    if not isinstance(raw, (frozenset, set, list, tuple)):
        raise ValueError("invalid_allowed_bot")
    bots: set[str] = set()
    for item in raw:
        if not isinstance(item, str) or not item or not OWNER_RE.fullmatch(item):
            raise ValueError("invalid_allowed_bot")
        bots.add(item)
    return frozenset(bots)


def _check_selection(apply: bool, required_label: str | None, bots: frozenset[str]) -> None:
    """Keep wider label and author discovery available for read-only comparisons."""
    if apply and (required_label != REQUIRED_LABEL or bots):
        raise ValueError("selection_preview_only")


def run_guard(
    *,
    repo: str,
    owner: str | None = None,
    base_branch: str = DEFAULT_BASE_BRANCH,
    required_label: str | None = REQUIRED_LABEL,
    allowed_bot_logins: frozenset[str] | set[str] | list[str] | tuple[str, ...] = frozenset(),
    pr_number: int | None = None,
    apply: bool = False,
    client: GitHubGraphQLClient,
    app_operation: VerifiedAppOperation | None = None,
) -> dict[str, Any]:
    """Run the full fail-closed evaluation and optional auto-merge / clean-merge action."""
    repo_owner, repo_name, expected_owner = validate_repo_and_owner(repo, owner)
    target_pr = parse_pr_number(pr_number)
    if app_operation is not None and (type(app_operation) is not VerifiedAppOperation
                                      or target_pr != app_operation.number or repo != app_operation.repository):
        raise ValueError("unbound_app_operation")
    if not isinstance(base_branch, str) or not base_branch.strip():
        raise ValueError("invalid_base_branch")
    if required_label is not None and (not isinstance(required_label, str) or not required_label.strip()):
        raise ValueError("invalid_required_label")
    allowed_bots = validate_allowed_bot_logins(allowed_bot_logins)
    _check_selection(apply, required_label, allowed_bots)

    errors: list[str] = []
    decisions: list[dict[str, Any]] = []
    incomplete_listing = False
    repo_settings_summary: dict[str, Any] = {
        "allow_auto_merge": None,
        "allow_squash_merge": None,
        "eligible": False,
        "is_archived": None,
        "name_with_owner": None,
        "reasons": [],
    }

    try:
        repo_data, pr_nodes, incomplete_listing = _fetch_repository_and_prs(
            client,
            owner=repo_owner,
            repo_name=repo_name,
            pr_number=target_pr,
        )
        repo_ok, repo_reasons, repo_settings_summary = evaluate_repo_settings(
            repo_data, f"{repo_owner}/{repo_name}", expected_default=base_branch
        )

        def evaluate(node, ok, reasons):
            return evaluate_pull_request(
                node,
                expected_owner=expected_owner,
                base_branch=base_branch,
                required_label=required_label,
                allowed_bot_logins=allowed_bots,
                repo_settings_eligible=ok,
                repo_settings_reasons=reasons,
                app_operation=app_operation,
            )

        def refresh(original, state):
            # A previous merge in this same listing can invalidate later PRs.
            current_repo, (current,), _ = _fetch_repository_and_prs(
                client, owner=repo_owner, repo_name=repo_name, pr_number=original["number"]
            )
            ok, reasons, _ = evaluate_repo_settings(
                current_repo, repo, expected_default=base_branch
            )
            current_decision, current_id = evaluate(current, ok, reasons)
            return (
                current_id == original["id"]
                and current_decision["merge_state_status"] == state
                and all(current[key] == original[key] for key in ("baseRefOid", "headRefOid", "headRefName"))
            )

        evaluated_pairs = [(*evaluate(node, repo_ok, repo_reasons), node) for node in pr_nodes]

        # Deterministic ordering by PR number (invalid/None numbers sort last).
        evaluated_pairs.sort(
            key=lambda item: (
                item[0]["number"] is None,
                item[0]["number"] if item[0]["number"] is not None else 0,
                item[0]["head_sha"] or "",
            )
        )

        for decision, node_id, original in evaluated_pairs:
            if decision["eligible"] and incomplete_listing:
                decision.update(eligible=False, action="skip", reasons=["incomplete_pr_listing"])
            if decision["eligible"] and apply:
                _apply_decision(
                    client,
                    decision=decision,
                    node_id=node_id,
                    original=original,
                    refresh=refresh,
                    errors=errors,
                )
            decisions.append(decision)
    except GuardAPIError as exc:
        errors.append(exc.code)

    if incomplete_listing:
        errors.append("incomplete_pr_listing")

    summary = {
        "eligible": sum(1 for d in decisions if d["eligible"]),
        "enabled_auto_merge": sum(
            1 for d in decisions if d["action"] == "enabled_auto_merge"
        ),
        "errors": len(errors),
        "evaluated": len(decisions),
        "merged_clean_pr": sum(
            1 for d in decisions if d["action"] == "merged_clean_pr"
        ),
        "skipped": sum(1 for d in decisions if d["action"] == "skip"),
        "would_enable_auto_merge": sum(
            1 for d in decisions if d["action"] == "would_enable_auto_merge"
        ),
        "would_merge_clean": sum(
            1 for d in decisions if d["action"] == "would_merge_clean"
        ),
    }

    return {
        "allowed_bot_logins": sorted(allowed_bots),
        "base_branch": base_branch,
        "decisions": decisions,
        "errors": errors,
        "incomplete_listing": incomplete_listing,
        "merge_method": MERGE_METHOD,
        "mode": "apply" if apply else "dry_run",
        "pr_filter": target_pr,
        "repo_settings": repo_settings_summary,
        "repository": f"{repo_owner}/{repo_name}",
        "repository_owner": expected_owner,
        "required_label": required_label,
        "schema_version": SCHEMA_VERSION,
        "summary": summary,
    }


def render_receipt(receipt: dict[str, Any]) -> str:
    """Serialize decision receipt as canonical deterministic JSON."""
    return json.dumps(receipt, indent=2, sort_keys=True) + "\n"


def _write_receipt(output_path: Path | None, receipt: dict[str, Any]) -> None:
    if output_path is None:
        return
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_receipt(receipt), encoding="utf-8")


def _empty_summary(error_count: int) -> dict[str, int]:
    return {
        "eligible": 0,
        "enabled_auto_merge": 0,
        "errors": error_count,
        "evaluated": 0,
        "merged_clean_pr": 0,
        "skipped": 0,
        "would_enable_auto_merge": 0,
        "would_merge_clean": 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fail-closed solo-maintainer opt-in auto-merge guard."
    )
    parser.add_argument(
        "--repo",
        required=True,
        help="Target repository in owner/name format (e.g. edithatogo/repository-standards).",
    )
    parser.add_argument(
        "--owner",
        default="",
        help="Expected solo-maintainer login (defaults to repository owner; must match).",
    )
    parser.add_argument(
        "--base-branch",
        default=DEFAULT_BASE_BRANCH,
        help="Required PR base branch (default: main).",
    )
    parser.add_argument(
        "--label",
        default=REQUIRED_LABEL,
        help="Use automerge to apply. Other labels are for read-only comparison.",
    )
    parser.add_argument(
        "--no-required-label",
        action="store_true",
        help="Preview without the opt-in label. Hold labels still block eligibility. Read-only.",
    )
    parser.add_argument(
        "--allow-bot",
        action="append",
        default=[],
        help="Preview an explicit GitHub Bot login alongside the owner. Repeatable and read-only.",
    )
    parser.add_argument(
        "--pr-number",
        default="",
        help="Optional positive PR number to evaluate exclusively.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Enable auto-merge or squash-merge clean eligible PRs; default is dry-run.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the deterministic JSON decision receipt.",
    )
    parser.add_argument(
        "--token-env",
        default="GITHUB_TOKEN",
        help="Primary environment variable holding the GitHub API token (default: GITHUB_TOKEN).",
    )
    args = parser.parse_args(argv)
    effective_label: str | None = None if args.no_required_label else args.label

    try:
        repo_owner, repo_name, expected_owner = validate_repo_and_owner(
            args.repo, args.owner or None
        )
        pr_num = parse_pr_number(args.pr_number or None)
        allowed_bots = validate_allowed_bot_logins(args.allow_bot)
        _check_selection(args.apply, effective_label, allowed_bots)
    except ValueError as exc:
        failure = {
            "allowed_bot_logins": [],
            "base_branch": args.base_branch,
            "decisions": [],
            "errors": [str(exc)],
            "incomplete_listing": False,
            "merge_method": MERGE_METHOD,
            "mode": "apply" if args.apply else "dry_run",
            "pr_filter": None,
            "repo_settings": {
                "allow_auto_merge": None,
                "allow_squash_merge": None,
                "eligible": False,
                "is_archived": None,
                "name_with_owner": None,
                "reasons": [str(exc)],
            },
            "repository": args.repo,
            "repository_owner": args.owner,
            "required_label": effective_label,
            "schema_version": SCHEMA_VERSION,
            "summary": _empty_summary(1),
        }
        _write_receipt(args.output, failure)
        print(f"pr-automerge-guard error: {exc}")
        return 2

    token = resolve_github_token(env_vars=(args.token_env, "GH_TOKEN")) or ""
    if not token.strip():
        failure = {
            "allowed_bot_logins": sorted(allowed_bots),
            "base_branch": args.base_branch,
            "decisions": [],
            "errors": ["missing_github_token"],
            "incomplete_listing": False,
            "merge_method": MERGE_METHOD,
            "mode": "apply" if args.apply else "dry_run",
            "pr_filter": pr_num,
            "repo_settings": {
                "allow_auto_merge": None,
                "allow_squash_merge": None,
                "eligible": False,
                "is_archived": None,
                "name_with_owner": None,
                "reasons": ["missing_github_token"],
            },
            "repository": f"{repo_owner}/{repo_name}",
            "repository_owner": expected_owner,
            "required_label": effective_label,
            "schema_version": SCHEMA_VERSION,
            "summary": _empty_summary(1),
        }
        _write_receipt(args.output, failure)
        print("pr-automerge-guard error: missing_github_token")
        return 1

    client = GitHubGraphQLClient(token, allow_mutations=args.apply)
    receipt = run_guard(
        repo=f"{repo_owner}/{repo_name}",
        owner=expected_owner,
        base_branch=args.base_branch,
        required_label=effective_label,
        allowed_bot_logins=allowed_bots,
        pr_number=pr_num,
        apply=args.apply,
        client=client,
    )
    _write_receipt(args.output, receipt)

    summary = receipt["summary"]
    print(
        f"pr-automerge-guard ({receipt['mode']}): "
        f"evaluated={summary['evaluated']} eligible={summary['eligible']} "
        f"would_enable_auto_merge={summary['would_enable_auto_merge']} "
        f"would_merge_clean={summary['would_merge_clean']} "
        f"enabled_auto_merge={summary['enabled_auto_merge']} "
        f"merged_clean_pr={summary['merged_clean_pr']} "
        f"skipped={summary['skipped']} errors={summary['errors']}"
    )
    return 1 if summary["errors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
