"""Permit one jobless startup retry for a centrally enrolled immutable caller."""
from datetime import UTC, datetime
import json
import os

from maintenance_ci_recovery import (
    GitHubAPIError, _build_client, current_main, identity, recover, valid_id, valid_sha,
)
from maintenance_profile import PROFILE


def retry(env, get, post, now):
    repo = env.get("GITHUB_REPOSITORY")
    profile = PROFILE["consumers"].get(repo)
    revision = env.get("GITHUB_SHA")
    if (not profile or env.get("GITHUB_REPOSITORY_ID") != str(profile["repository_id"])
            or not valid_sha(revision) or env.get("GITHUB_REF") != "refs/heads/main"
            or env.get("GITHUB_EVENT_NAME") != "workflow_run" or env.get("GITHUB_RUN_ATTEMPT") != "1"):
        return "held_context"
    target = next((w for w in profile["workflows"] if str(w["workflow_id"]) == env.get("TARGET_WORKFLOW_ID")), None)
    raw_id = env.get("TARGET_RUN_ID", "")
    if not target or not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id) > 19 or not valid_id(int(raw_id)):
        return "held_target"
    run_id = int(raw_id)
    root = "/repos/" + repo
    path = f"{root}/actions/runs/{run_id}"
    binding = {key: value for key, value in target.items() if key != "name"}
    binding.update(repository=repo, repository_id=profile["repository_id"], default_branch="main")
    if get(path).get("event") != "push":
        return "held_scope"
    result = recover(get, None, run_id=run_id, revision=revision, now=now, consumer=binding)
    if (result["outcome"] != "eligible_observe_only" or env.get("RETRY_ENABLED") != "true"
            or profile.get("startup_retry_qualified") is not True):
        return result["outcome"]

    # The shared observer never writes. This separate policy is limited to
    # approved public push jobs and a provider-persisted attempt budget.
    def matches(run):
        return (identity(run, run_id, revision, repository=repo, repository_id=profile["repository_id"],
                         workflows={target["workflow_id"]: {target["workflow_path"]: target["workflow_sha"]}})
                and run["event"] == "push")

    run = get(path)
    if (not matches(run) or run["run_attempt"] != 1 or run.get("status") != "completed"
            or run.get("conclusion") != "startup_failure" or not current_main(get, revision, root=root)):
        return "held_state_changed"
    try:
        post(path + "/rerun")
    except (OSError, GitHubAPIError, ValueError):
        pass  # Never resubmit an ambiguous mutation.
    after = get(path)
    return "retry_observed" if matches(after) and after["run_attempt"] == 2 else "held_readback"


def main():
    try:
        client = _build_client(os.getenv("GH_TOKEN"))
        outcome = retry(os.environ, lambda path: client.request_json("GET", path),
                        lambda path: client.request_json("POST", path, payload={}, max_retries=0,
                                                         expected_statuses=frozenset({201})),
                        datetime.now(UTC))
    except (OSError, GitHubAPIError, TypeError, ValueError, KeyError):
        outcome = "held_provider"
    print(json.dumps({"outcome": outcome, "repair_verified": False}))
    if os.getenv("RETRY_ENABLED") == "true":
        return int(outcome != "retry_observed")
    return int(outcome in ("held_context", "held_target", "held_provider", "held_provider_unavailable",
                           "held_scope", "held_unreviewed_workflow", "held_invalid_context"))


if __name__ == "__main__":
    raise SystemExit(main())
