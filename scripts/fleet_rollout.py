"""Dry-run-first multi-gitter traversal with independent per-target observations.

Receipts describe execution and provider state. Existing F03 receiving policy
still owns acceptance, rollback authority and promotion to another rollout wave.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.parse import quote

from _github_api import GitHubAPIError, resolve_github_token, strict_json_loads, validate_repo_slug
from issue_lifecycle_github import _pages
from local_agent_maintenance import _run_bash
from maintenance_ci_recovery import _build_client
from maintenance_completion import Hold, positive, require, sha

MAX_LOG = 4 * 1024 * 1024
SUCCESS = {"previewed", "no_change", "published"}
NATIVE_OUTCOMES = {
    "no data was changed": "no_change",
    "Skipping pushing changes because of dry run": "previewed",
    "the new branch already exists": "branch_conflict",
    "Creating pull request": "publication_attempted",
}


def build_command(*, repos, branch, commit_message, pr_title, script_path, apply, concurrency):
    if type(concurrency) is not int or not 1 <= concurrency <= 8:
        raise ValueError("concurrency must be between 1 and 8")
    if (type(repos) is not list or not 1 <= len(repos) <= 16
            or not all(isinstance(r, str) for r in repos)
            or len({r.casefold() for r in repos}) != len(repos)):
        raise ValueError("one to sixteen distinct repositories are required")
    for repo in repos:
        validate_repo_slug(repo)
    if (not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", branch)
            or ".." in branch or "//" in branch or branch.endswith(("/", ".", ".lock"))):
        raise ValueError("invalid rollout branch")
    cmd = ["multi-gitter", "run", script_path, "-B", branch,
           "-m", commit_message, "-t", pr_title, "-C", str(concurrency),
           "--skip-forks", "--merge-type", "squash", "--conflict-strategy", "skip",
           "--skip-pr=false", "--push-only=false", "--fork=false", "--pr-auto-merge=false",
           "--manual-commit=false"]
    cmd.append("--dry-run=false" if apply else "--dry-run")
    for repo in repos:
        cmd.extend(["-R", repo])
    return cmd


def clean_config():
    """Implicit native config can add repositories or replace publication defaults."""
    home = Path.home()
    directories = [Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "multi-gitter",
                   home / ".multi-gitter"]
    require(not any(path.is_file() for directory in directories for path in directory.glob("config*")),
            "implicit_multi_gitter_config")


def _pull(row, repo, repository_id, branch, default):
    require(positive(row["number"]) and row["state"] in {"open", "closed"}
            and row["head"]["repo"]["id"] == row["base"]["repo"]["id"] == repository_id
            and row["head"]["ref"] == branch and row["base"]["ref"] == default
            and sha(row["head"]["sha"]) and sha(row["base"]["sha"]), "wrong_pull_request")
    return {"number": row["number"], "url": f"https://github.com/{repo}/pull/{row['number']}",
            "state": row["state"], "head": row["head"]["sha"], "base": row["base"]["sha"]}


def inspect_target(get, repo, branch):
    """Read one explicit public identity; provider payloads never select new targets."""
    root = "/repos/" + validate_repo_slug(repo)
    meta = get(root)
    require(meta["full_name"] == repo and positive(meta["id"])
            and all(meta.get(k) is False for k in ("private", "archived", "disabled", "fork")),
            "ineligible_repository")
    default = meta["default_branch"]
    require(isinstance(default, str) and default and branch != default, "reserved_default_branch")
    base = get(root + "/branches/" + quote(default, safe=""))
    require(base["name"] == default and sha(base["commit"]["sha"]), "wrong_default_branch")
    revision = base["commit"]["sha"]
    commit = get(root + "/git/commits/" + revision)
    require(commit["sha"] == revision and sha(commit["tree"]["sha"]), "wrong_base_commit")
    try:
        feature = get(root + "/git/ref/heads/" + quote(branch, safe="/"))
        require(feature["ref"] == "refs/heads/" + branch and feature["object"]["type"] == "commit"
                and sha(feature["object"]["sha"]), "wrong_feature_ref")
        feature = feature["object"]["sha"]
    except GitHubAPIError as error:
        if error.status != 404:
            raise
        feature = None
    rows = _pages(get, root + "/pulls?state=all&head=" + quote(repo.split("/")[0] + ":" + branch, safe=""),
                  limit=100)
    pulls = [_pull(row, repo, meta["id"], branch, default) for row in rows]
    require(len({row["number"] for row in pulls}) == len(pulls), "ambiguous_pull_inventory")
    require(get(root + "/branches/" + quote(default, safe=""))["commit"]["sha"] == revision,
            "moving_default_branch")
    return {"repository": repo, "repository_id": meta["id"], "branch": default,
            "base": revision, "tree": commit["tree"]["sha"], "feature": feature,
            "pulls": sorted(pulls, key=lambda row: row["number"])}


def publication(get, before, branch, number, *, expected_head=None):
    """Observe a candidate and exact merge tree; receiving policy still owns acceptance."""
    require(positive(number) and (expected_head is None or sha(expected_head)), "invalid_candidate")
    repo, repo_id = before["repository"], before["repository_id"]
    root = "/repos/" + repo
    path = root + "/pulls/" + str(number)
    pr = get(path)
    observed = _pull(pr, repo, repo_id, branch, before["branch"])
    require(observed["number"] == number and (expected_head is None or observed["head"] == expected_head),
            "candidate_changed")
    commit = get(root + "/git/commits/" + observed["head"])
    require(commit["sha"] == observed["head"] and sha(commit["tree"]["sha"])
            and [row["sha"] for row in commit["parents"]] == [before["base"]], "candidate_base_changed")
    observed["tree"] = commit["tree"]["sha"]
    require(type(pr.get("merged")) is bool, "incomplete_merge_observation")
    observed.update(merged=pr["merged"], merge=pr.get("merge_commit_sha") if pr["merged"] else None,
                    receiving="awaiting_merge", rollback_base=before["base"], rollback="not_requested",
                    acceptance="not_evaluated")
    if pr["merged"]:
        require(pr["state"] == "closed" and sha(observed["merge"]), "invalid_merge")
        merged = get(root + "/git/commits/" + observed["merge"])
        require(merged["sha"] == observed["merge"] and sha(merged["tree"]["sha"]), "wrong_merge_commit")
        observed["receiving"] = ("merged_tree_matches" if merged["tree"]["sha"] == observed["tree"]
                                 else "merged_tree_differs")
        observed["received_tree"] = merged["tree"]["sha"]
    elif pr["state"] == "closed":
        observed["receiving"] = "closed_unmerged"
    fresh = get(path)
    require(_pull(fresh, repo, repo_id, branch, before["branch"]) ==
            {key: observed[key] for key in ("number", "url", "state", "head", "base")}
            and fresh.get("merged") == pr["merged"]
            and (not pr["merged"] or fresh.get("merge_commit_sha") == observed["merge"]), "candidate_changed")
    return observed


def native_outcomes(raw, repos):
    """Recognize native dispositions; script output is neither evidence nor instructions."""
    outcomes = dict.fromkeys(repos, "not_observed")
    try:
        require(len(raw) <= MAX_LOG, "incomplete_native_log")
        for line in raw.splitlines():
            row = strict_json_loads(line)
            repo = row.get("repo")
            if repo is None:
                continue
            require(repo in outcomes and isinstance(row.get("msg"), str), "unexpected_native_target")
            message = row["msg"]
            if message.startswith("Script output: "):
                continue
            if message in NATIVE_OUTCOMES:
                outcomes[repo] = NATIVE_OUTCOMES[message]
            elif message in {"Cloning and running script", "Pushing changes to remote"}:
                outcomes[repo] = "attempted"
            elif row.get("level") in {"info", "error", "fatal", "panic"}:
                outcomes[repo] = "unconfirmed"
    except (ValueError, KeyError, TypeError, AttributeError):
        return dict.fromkeys(repos, "incomplete_observation")
    return outcomes


def reconcile_target(get, before, branch, *, apply, native, expected=None, bind=None):
    after = inspect_target(get, before["repository"], branch)
    require((after["repository_id"], after["branch"]) == (before["repository_id"], before["branch"]),
            "target_identity_changed")
    new = [row for row in after["pulls"] if row["number"] not in {r["number"] for r in before["pulls"]}]
    result = {"current_base": after["base"], "feature": after["feature"], "native": native}
    if native == "branch_conflict":
        return dict(result, outcome="branch_conflict", observed_pull_requests=new)
    if expected or apply and len(new) == 1:
        require(apply and (expected is not None or len(new) == 1), "unexpected_publication")
        candidate = expected or {key: new[0][key] for key in ("number", "head")}
        if bind is not None:
            bind(candidate)
        observed = publication(get, before, branch, candidate["number"], expected_head=candidate["head"])
        require(observed["merged"] or after["feature"] == observed["head"], "candidate_ref_changed")
        outcome = {"merged_tree_differs": "receiving_tree_mismatch", "closed_unmerged": "closed_unmerged"}
        disposition = "published" if native == "publication_attempted" else "publication_unconfirmed"
        result.update(outcome=outcome.get(observed["receiving"], disposition), pull_request=observed,
                      candidate_binding={key: observed[key] for key in ("number", "head")})
    elif new or after["feature"] is not None:
        result["outcome"] = "unexpected_remote_state"
    elif after["base"] != before["base"]:
        result["outcome"] = "base_changed"
    elif native == "no_change" or not apply and native == "previewed":
        result["outcome"] = native
    else:
        result["outcome"] = native if native in {
            "not_observed", "incomplete_observation", "timed_out", "execution_failed"} else "unconfirmed"
    return result


def refresh(get, receipt, *, retain=None):
    """Read-only seam for the existing connector/client; a receipt grants no writes."""
    require(type(receipt) is dict and receipt.get("schema_version") == 2
            and type(receipt.get("apply")) is bool
            and type(receipt.get("targets")) is list
            and all(type(row) is dict for row in receipt["targets"]),
            "unsupported_receipt")
    build_command(repos=[row["repository"] for row in receipt["targets"]], branch=receipt["branch"],
                  concurrency=receipt["concurrency"], script_path="", commit_message="", pr_title="", apply=False)
    result = {key: receipt[key] for key in ("schema_version", "apply", "branch", "script_sha256", "concurrency")}
    retain = retain or (lambda report: None)
    result.update(observed_at=datetime.now(UTC).isoformat(), authority="observation_only",
                  outcome="incomplete", targets=[])
    if receipt.get("source_changed") is True:
        result["source_changed"] = True
    for row in receipt["targets"]:
        current = {"repository": row["repository"], "before": row.get("before"),
                   "outcome": "script_changed" if row.get("outcome") == "script_changed" else "not_observed",
                   "native": row.get("native", "not_observed")}
        try:
            binding = row.get("candidate_binding", row.get("pull_request"))
            if binding is not None:
                require(type(binding) is dict and positive(binding.get("number"))
                        and sha(binding.get("head")), "invalid_candidate")
                current["candidate_binding"] = {key: binding[key] for key in ("number", "head")}
        except Hold as error:
            current.update(outcome="held", reason=str(error))
        result["targets"].append(current)
    retain(result)
    for row, current in zip(receipt["targets"], result["targets"], strict=True):
        if current["outcome"] == "held":
            continue
        def bind(candidate):
            current["candidate_binding"] = candidate
            retain(result)
        try:
            require(type(row.get("before")) is dict and row["before"]["repository"] == row["repository"]
                    and sha(row["before"]["base"]) and sha(row["before"]["tree"]), "missing_baseline")
            current.update(reconcile_target(get, row["before"], receipt["branch"], apply=receipt["apply"],
                                            native=current["native"], expected=current.get("candidate_binding"),
                                            bind=bind))
        except ReceiptWriteError:
            raise
        except Hold as error:
            current.update(outcome="held", reason=str(error))
        except (GitHubAPIError, ValueError, KeyError, TypeError, OSError):
            current["outcome"] = "observation_unavailable"
        if row.get("outcome") == "script_changed":
            current["outcome"] = "script_changed"
        retain(result)
    del result["outcome"]
    retain(result)
    return result


def run_rollout(get, execute, *, repos, branch, commit_message, pr_title, script_path, apply, concurrency,
                retain=None):
    """One native traversal; independent targets retain partial/ambiguous outcomes."""
    build_command(repos=repos, branch=branch, commit_message=commit_message, pr_title=pr_title,
                  script_path=script_path, apply=apply, concurrency=concurrency)
    script = Path(script_path)
    require(script.is_file() and not script.is_symlink(), "invalid_script")
    retain = retain or (lambda report: None)
    report = {"schema_version": 2, "apply": apply, "branch": branch, "concurrency": concurrency,
              "script_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
              "observed_at": datetime.now(UTC).isoformat(), "authority": "observation_only",
              "outcome": "incomplete", "targets": [
                  {"repository": repo, "outcome": "not_observed"} for repo in repos]}
    retain(report)
    ready = []
    for row in report["targets"]:
        repo = row["repository"]
        try:
            before = inspect_target(get, repo, branch)
            row["before"] = before
            require(before["feature"] is None and not any(r["state"] == "open" for r in before["pulls"]),
                    "existing_branch_or_candidate")
            ready.append(row)
        except Hold as error:
            row.update(outcome="held", reason=str(error))
        except (GitHubAPIError, ValueError, KeyError, TypeError, OSError):
            row["outcome"] = "observation_unavailable"
        retain(report)
    if ready:
        cmd = build_command(repos=[r["repository"] for r in ready], branch=branch, commit_message=commit_message,
                            pr_title=pr_title, script_path=str(script.resolve()), apply=apply, concurrency=concurrency)
        for row in ready:
            row.update(outcome="execution_unconfirmed", native="not_observed")
        retain(report)
        try:
            code, raw, timed_out = execute(cmd)
        except (OSError, subprocess.SubprocessError):
            code, raw, timed_out = None, b"", False
        report.update(exit_code=code, timed_out=timed_out, native_log_within_limit=len(raw) <= MAX_LOG,
                      native_observation_sha256=hashlib.sha256(raw).hexdigest())
        outcomes = native_outcomes(raw, [r["repository"] for r in ready])
        for row in ready:
            native = "timed_out" if timed_out else "execution_failed" if code != 0 else outcomes[row["repository"]]
            row["native"] = native
        retain(report)
        for row in ready:
            native = row["native"]
            def bind(candidate):
                row["candidate_binding"] = candidate
                retain(report)
            try:
                row.update(reconcile_target(get, row["before"], branch, apply=apply, native=native, bind=bind))
            except ReceiptWriteError:
                raise
            except Hold as error:
                row.update(outcome="held", reason=str(error), native=native)
            except (GitHubAPIError, ValueError, KeyError, TypeError, OSError):
                row.update(outcome="observation_unavailable", native=native)
            retain(report)
        try:
            unchanged = hashlib.sha256(script.read_bytes()).hexdigest() == report["script_sha256"]
        except OSError:
            unchanged = False
        if not unchanged:
            report["source_changed"] = True
            for row in ready:
                row["outcome"] = "script_changed"
    del report["outcome"]
    retain(report)
    return report


class ReceiptWriteError(OSError):
    """A missing durable checkpoint must stop further traversal or observations."""


class _Receipt:
    """Reserve one private destination and atomically replace only our own file."""

    def __init__(self, path):
        self.path = path
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
            self.identity = self._identity(os.fstat(output.fileno()))
        self.data = None

    @staticmethod
    def _identity(value):
        if not stat.S_ISREG(value.st_mode):
            raise ReceiptWriteError("receipt_replaced")
        return value.st_dev, value.st_ino

    def write(self, report):
        temporary = None
        try:
            if self._identity(self.path.lstat()) != self.identity:
                raise ReceiptWriteError("receipt_replaced")
            data = (json.dumps(report, indent=2) + "\n").encode()
            if data == self.data:
                return
            with tempfile.NamedTemporaryFile(dir=self.path.parent, prefix=".fleet-receipt-", delete=False) as output:
                temporary = Path(output.name)
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
                identity = self._identity(os.fstat(output.fileno()))
            if self._identity(self.path.lstat()) != self.identity:
                raise ReceiptWriteError("receipt_replaced")
            os.replace(temporary, self.path)
            temporary = None
            self.identity = identity
            if os.name == "posix":
                directory = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            self.data = data
        except OSError as error:
            raise ReceiptWriteError("receipt_checkpoint_unavailable") from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", dest="repos")
    parser.add_argument("--script", help="Trusted deterministic script file")
    parser.add_argument("--branch")
    parser.add_argument("--commit-message")
    parser.add_argument("--pr-title")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--observe", type=Path, help="Refresh a previous receipt without running multi-gitter")
    parser.add_argument("--receipt", type=Path, required=True, help="Fresh private JSON output path")
    args = parser.parse_args(argv)
    if args.receipt.exists() or not 1 <= args.timeout <= 3600:
        parser.error("receipt must be a fresh path; timeout must be 1..3600 seconds")
    if args.observe and any((args.repos, args.script, args.branch, args.commit_message, args.pr_title, args.apply)):
        parser.error("--observe cannot be combined with execution arguments")
    if not args.observe and not all((args.repos, args.script, args.branch, args.commit_message, args.pr_title)):
        parser.error("execution requires --repo, --script, --branch, --commit-message and --pr-title")
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    output = _Receipt(args.receipt)
    report = {"schema_version": 2, "authority": "observation_only", "outcome": "incomplete"}
    output.write(report)
    def retain(value):
        nonlocal report
        output.write(value)
        report = value
    try:
        token = resolve_github_token()
        client = _build_client(token)
        def get(path):
            return client.request_json("GET", path, max_retries=0)
        if args.observe:
            report = refresh(get, strict_json_loads(args.observe.read_bytes(), max_bytes=MAX_LOG), retain=retain)
        else:
            clean_config()
            require(shutil.which("multi-gitter") is not None, "multi_gitter_unavailable")

            def execute(cmd):
                with tempfile.TemporaryDirectory(prefix="fleet-rollout-") as directory:
                    log = Path(directory) / "native.jsonl"
                    cmd += ["--log-format=json", "--log-level=info", "--log-file=" + str(log),
                            "--output=" + str(Path(directory) / "summary"), "--plain-output"]
                    try:
                        proc = _run_bash(shlex.join(cmd), str(Path.cwd()),
                                         dict(os.environ, GITHUB_TOKEN=token), args.timeout)
                        code, timed_out = proc.returncode, False
                    except subprocess.TimeoutExpired:
                        code, timed_out = None, True
                    with log.open("rb") if log.exists() else open(os.devnull, "rb") as stream:
                        raw = stream.read(MAX_LOG + 1)
                    return code, raw, timed_out

            report = run_rollout(get, execute, repos=args.repos, branch=args.branch,
                                 commit_message=args.commit_message, pr_title=args.pr_title,
                                 script_path=args.script, apply=args.apply, concurrency=args.concurrency,
                                 retain=retain)
    except ReceiptWriteError:
        print("fleet-rollout: receipt checkpoint unavailable; stopped", file=sys.stderr)
        return 1
    except Hold as error:
        report = dict(report, outcome="held", reason=str(error))
    except (GitHubAPIError, ValueError, KeyError, TypeError, OSError):
        report = dict(report, outcome="observation_unavailable")
    try:
        output.write(report)
    except ReceiptWriteError:
        print("fleet-rollout: receipt checkpoint unavailable; stopped", file=sys.stderr)
        return 1
    return 0 if (report.get("targets") and "outcome" not in report and report.get("source_changed") is not True
                 and all(r["outcome"] in SUCCESS for r in report["targets"])) else 1


if __name__ == "__main__":
    raise SystemExit(main())
