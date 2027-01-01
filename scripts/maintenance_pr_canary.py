#!/usr/bin/env python3
"""Read-only GitHub admission/readback for the single LIB02 publisher canary.

The maintained action owns all remote writes. This helper supplies a fixed
documentation oracle and observations, not a general publisher or merge gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any
from urllib.parse import urlencode

from _github_api import ALLOWED_API_HOSTS, GitHubAPIClient, GitHubAPIError, strict_json_loads
from local_agent_maintenance import validate_candidate_diff

ACTION = "peter-evans/create-pull-request@9f65713476493cc4f5e5936bffc153e912e103d6"
REPOSITORY = "edithatogo/repository-standards"
REPOSITORY_ID = 1318044577
OWNER_ID = 15080672
BRANCH = "agent/maintenance-lib02-publisher-canary"
DOC_PATH = "docs/maintenance-publisher-canary.md"
MARKER = "<!-- agent-thread:lib02-maintenance-publisher-canary -->"
COMMIT_MESSAGE = "chore(maintenance): qualify the LIB02 publisher\n\n" + MARKER
WORKFLOW = REPOSITORY + "/.github/workflows/agent-setup-validator.yml@refs/heads/main"


class CanaryError(ValueError):
    """Fixed reason codes, without provider response bodies or credentials."""


def require(condition: object, reason: str) -> None:
    if not condition:
        raise CanaryError(reason)


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=root,
        capture_output=True, text=True, timeout=30, check=True,
    )
    return result.stdout.strip()


def fixture_bytes(revision: str) -> bytes:
    require(revision in {"v1", "v2"}, "invalid_revision")
    return (
        "# Ordinary maintenance publisher canary\n\n"
        "This document is the fixed delivery fixture for LIB02 in the\n"
        "[mini-SWE qualification track](../conductor/tracks/mini_swe_agent_consolidation_20261231/plan.md).\n\n"
        "The canary checks one owned pull request, repeated delivery, exact published\n"
        "tree readback and protected receiving. It does not enable estate rollout or\n"
        "establish autonomous CI triggering, model repair correctness or conflict repair.\n\n"
        f"Fixture revision: {revision}.\n"
    ).encode("utf-8")


def validate_context(env: dict[str, str]) -> None:
    require(
        env.get("GITHUB_REPOSITORY") == REPOSITORY
        and env.get("GITHUB_REPOSITORY_ID") == str(REPOSITORY_ID)
        and env.get("GITHUB_ACTOR_ID") == str(OWNER_ID)
        and env.get("GITHUB_TRIGGERING_ACTOR") == "edithatogo"
        and env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and env.get("GITHUB_REF") == "refs/heads/main"
        and env.get("GITHUB_WORKFLOW_REF") == WORKFLOW,
        "canary_dispatch_context",
    )


def observe(api: Any) -> dict[str, Any]:
    prefix = "/repos/" + REPOSITORY
    repo = api.request_json("GET", prefix)
    require(
        repo.get("id") == REPOSITORY_ID and repo.get("full_name") == REPOSITORY
        and repo.get("owner", {}).get("id") == OWNER_ID
        and repo.get("owner", {}).get("login") == "edithatogo"
        and all(repo.get(key) is False for key in ("private", "fork", "archived", "disabled"))
        and repo.get("default_branch") == "main", "repository_identity",
    )
    base = api.request_json("GET", prefix + "/git/ref/heads/main")["object"]["sha"]
    refs = api.request_json("GET", prefix + "/git/matching-refs/heads/" + BRANCH)
    require(isinstance(refs, list), "branch_observation")
    heads = [ref for ref in refs if ref.get("ref") == "refs/heads/" + BRANCH]
    require(len(heads) <= 1, "branch_observation")
    head = heads[0]["object"]["sha"] if heads else ""
    query = urlencode({"state": "open", "head": "edithatogo:" + BRANCH, "per_page": 100})
    prs = api.request_json("GET", prefix + "/pulls?" + query)
    require(isinstance(prs, list) and len(prs) <= 1, "duplicate_pr")
    require(bool(head) == bool(prs), "branch_without_owned_pr")
    commit: dict[str, Any] = {}
    if prs:
        pr = prs[0]
        require(
            pr.get("state") == "open" and str(pr.get("body", "")).startswith(MARKER)
            and pr.get("user", {}).get("login") == "github-actions[bot]"
            and pr.get("head", {}).get("repo", {}).get("id") == REPOSITORY_ID
            and pr.get("base", {}).get("repo", {}).get("id") == REPOSITORY_ID
            and pr.get("head", {}).get("ref") == BRANCH
            and pr.get("base", {}).get("ref") == "main"
            and pr.get("head", {}).get("sha") == head, "pr_ownership",
        )
        commit = api.request_json("GET", prefix + "/commits/" + head)
        require(commit.get("sha") == head and MARKER in commit.get("commit", {}).get("message", ""), "branch_ownership")
    require(re.fullmatch(r"[0-9a-f]{40}", base) and (not head or re.fullmatch(r"[0-9a-f]{40}", head)), "remote_sha")
    return {"base_sha": base, "remote_head": head, "pr_number": prs[0]["number"] if prs else None, "commit": commit}


def candidate(root: Path, revision: str) -> dict[str, Any]:
    target = root / DOC_PATH
    require(not target.is_symlink() and not target.parent.is_symlink() and target.is_file(), "fixture_path")
    require(target.read_bytes() == fixture_bytes(revision), "fixture_bytes")
    diff = validate_candidate_diff(root, max_changed_files=1, max_diff_lines=40)
    require(diff["changed_files"] in ([], [DOC_PATH]), "candidate_paths")
    if not diff["changed_files"]:
        require(diff["reason"] == "empty_diff", "candidate_validation")
        return {"publish": False, "candidate_tree": git(root, "rev-parse", "HEAD^{tree}"), "patch_sha256": ""}
    require(diff["valid"] is True, "candidate_validation")
    git(root, "add", "--", DOC_PATH)
    return {"publish": True, "candidate_tree": git(root, "write-tree"), "patch_sha256": diff["patch_sha256"]}


def prepare(root: Path, api: Any, *, revision: str, source_sha: str) -> dict[str, Any]:
    content = fixture_bytes(revision)
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all"), "dirty_source")
    remote = observe(api)
    require(git(root, "rev-parse", "HEAD") == source_sha == remote["base_sha"], "source_base_moved")
    target = root / DOC_PATH
    require(not target.parent.is_symlink() and not target.is_symlink(), "fixture_path")
    if target.exists():
        require(target.is_file() and target.read_bytes() in (fixture_bytes("v1"), fixture_bytes("v2")), "existing_fixture_unowned")
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(content)
    admitted = candidate(root, revision)
    return {
        "schema_version": 1, "status": "prepared" if admitted["publish"] else "no_change",
        "repository": REPOSITORY, "repository_id": REPOSITORY_ID, "action": ACTION,
        "source_sha": source_sha, "base_sha": remote["base_sha"], "branch": BRANCH,
        "prior_head": remote["remote_head"], "prior_pr": remote["pr_number"],
        "revision": revision, "allowed_paths": [DOC_PATH],
        "fixture_sha256": hashlib.sha256(content).hexdigest(), **admitted,
        "token_kind": "GITHUB_TOKEN", "automatic_checks_verified": False,
        "protected_receiving_verified": False, "compare_and_swap_equivalent": False,
    }


def validate_receipt(receipt: dict[str, Any]) -> None:
    require(
        receipt.get("status") == "prepared" and receipt.get("publish") is True
        and receipt.get("repository") == REPOSITORY and receipt.get("repository_id") == REPOSITORY_ID
        and receipt.get("action") == ACTION and receipt.get("branch") == BRANCH
        and receipt.get("allowed_paths") == [DOC_PATH]
        and receipt.get("revision") in ("v1", "v2")
        and receipt.get("fixture_sha256") == hashlib.sha256(fixture_bytes(receipt.get("revision", ""))).hexdigest(),
        "validation_receipt",
    )


def validate_previous(receipt: dict[str, Any], previous: dict[str, Any]) -> None:
    require(
        previous.get("status") == "publication_verified"
        and all(previous.get(key) == receipt.get(key) for key in ("source_sha", "base_sha", "candidate_tree", "fixture_sha256", "action"))
        and re.fullmatch(r"[0-9a-f]{40}", previous.get("published_head", "")), "previous_receipt",
    )


def check(root: Path, api: Any, receipt: dict[str, Any], *, previous: dict[str, Any] | None = None) -> None:
    validate_receipt(receipt)
    require(git(root, "rev-parse", "HEAD") == receipt["source_sha"], "source_head_moved")
    if previous is not None:
        validate_previous(receipt, previous)
        # The action restores its starting checkout. Reconstruct only a clean
        # checkout; unexpected worktree bytes must still fail the fixed oracle.
        if not git(root, "status", "--porcelain=v1", "--untracked-files=all"):
            target = root / DOC_PATH
            require(not target.parent.is_symlink() and not target.is_symlink(), "fixture_path")
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(fixture_bytes(receipt["revision"]))
    actual = candidate(root, receipt["revision"])
    require(actual == {key: receipt[key] for key in actual}, "candidate_changed")
    remote = observe(api)
    require(remote["base_sha"] == receipt["base_sha"], "remote_base_moved")
    expected_head = previous["published_head"] if previous else receipt["prior_head"]
    expected_pr = previous["pr_number"] if previous else receipt["prior_pr"]
    require(remote["remote_head"] == expected_head and remote["pr_number"] == expected_pr, "remote_head_moved")
    if previous is not None:
        # Signed API publication leaves the action's unsigned local branch behind.
        # Discard only that disposable ref so replay fetches the verified remote
        # commit instead of signing the stale local commit a second time.
        require(git(root, "symbolic-ref", "--short", "HEAD") == "main", "replay_checkout")
        local_ref = "refs/heads/" + BRANCH
        refs = git(root, "for-each-ref", "--format=%(objectname) %(refname)", local_ref)
        for line in refs.splitlines():
            oid, ref = line.split(" ", 1)
            if ref == local_ref:
                git(root, "update-ref", "-d", local_ref, oid)


def verify(api: Any, receipt: dict[str, Any], *, head_sha: str, pr_number: str,
           operation: str, sign_commits: bool, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    validate_receipt(receipt)
    remote = observe(api)
    require(remote["base_sha"] == receipt["base_sha"], "remote_base_moved")
    require(head_sha and remote["remote_head"] == head_sha, "action_head_mismatch")
    require(str(remote["pr_number"]) == pr_number, "action_pr_mismatch")
    require(operation in {"created", "updated", "none"}, "action_operation")
    require(receipt["prior_pr"] in (None, remote["pr_number"]), "pr_identity_changed")
    commit = remote["commit"]
    require(commit["commit"]["tree"]["sha"] == receipt["candidate_tree"], "published_tree_mismatch")
    verified = commit["commit"].get("verification", {}).get("verified") is True
    require(not sign_commits or (verified and commit.get("author", {}).get("login") == "github-actions[bot]"), "signature_unverified")
    if previous is not None:
        validate_previous(receipt, previous)
        require(previous["published_head"] == head_sha and previous["pr_number"] == remote["pr_number"] and operation == "none", "replay_head_changed")
    return {**receipt, "status": "publication_verified", "published_head": head_sha,
            "pr_number": remote["pr_number"], "operation": operation,
            "signature_verified": verified, "sign_commits_requested": sign_commits,
            "replay_verified": previous is not None}


def read_receipt(path: Path, expected_digest: str) -> dict[str, Any]:
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected_digest, "receipt_digest_mismatch")
    value = strict_json_loads(raw, max_bytes=65536)
    require(isinstance(value, dict), "validation_receipt")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "check", "verify"))
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args(argv)
    directory = Path(os.environ["RUNNER_TEMP"]) / "lib02-publisher"
    directory.mkdir(exist_ok=True)
    try:
        validate_context(dict(os.environ))
        require(bool(os.environ.get("GH_TOKEN")), "token_missing")
        api = GitHubAPIClient(token=os.environ["GH_TOKEN"], allowed_hosts=ALLOWED_API_HOSTS,
                              strict_json=True, max_response_bytes=2 * 1024 * 1024)
        receipt_path = directory / "prepared.json"
        if args.phase == "prepare":
            result = prepare(Path.cwd(), api, revision=os.environ.get("CANARY_REVISION", ""), source_sha=os.environ.get("GITHUB_SHA", ""))
            (directory / "body.md").write_text(MARKER + "\n\nBounded LIB02 documentation publisher canary.\n\n"
                "Required checks and normal protected receiving remain mandatory.\n"
                "Repository-token publication does not qualify autonomous CI triggering.\n", encoding="utf-8")
            output_path = receipt_path
        else:
            receipt = read_receipt(receipt_path, os.environ.get("CANARY_RECEIPT_SHA256", ""))
            previous = read_receipt(directory / "first.json", os.environ.get("PREVIOUS_RECEIPT_SHA256", "")) if args.replay else None
            if args.phase == "check":
                check(Path.cwd(), api, receipt, previous=previous)
                return 0
            result = verify(api, receipt, head_sha=os.environ.get("PUBLISHED_HEAD", ""),
                            pr_number=os.environ.get("PUBLISHED_PR", ""), operation=os.environ.get("PUBLISHED_OPERATION", ""),
                            sign_commits=os.environ.get("SIGN_COMMITS") == "true", previous=previous)
            output_path = directory / ("replay.json" if args.replay else "first.json")
        result.update(run_id=os.environ.get("GITHUB_RUN_ID"), run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"), workflow_ref=os.environ.get("GITHUB_WORKFLOW_REF"))
        raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8")
        output_path.write_bytes(raw)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write(f"receipt_sha256={hashlib.sha256(raw).hexdigest()}\n")
            stream.write(f"publish={str(result['publish']).lower()}\n")
        print(json.dumps(result, sort_keys=True))
        return 0
    except (CanaryError, GitHubAPIError, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, CanaryError) else type(exc).__name__
        failure = {"status": "failed", "phase": args.phase, "replay": args.replay, "reason": reason,
                   "run_id": os.environ.get("GITHUB_RUN_ID"), "source_sha": os.environ.get("GITHUB_SHA")}
        (directory / "failure.json").write_text(json.dumps(failure, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(failure))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
