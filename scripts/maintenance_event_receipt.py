"""Run an existing maintenance event command and retain only bounded metadata."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import sys
import tempfile
import time

from issue_label_triage import TAXONOMY_LABELS
from maintenance_profile import PROFILE, ROOT, sha

LIMIT = 64 * 1024
JOBS = {"label": "issues", "observe-startup": "workflow_run", "startup": "workflow_run"}
ACTIONS = {"add_labels", "already_labeled", "no_match", "skipped_closed", "skipped_pull_request"}
OUTCOMES = {
    "eligible_observe_only", "successful_run_observed", "waiting", "retry_observed",
    "held_context", "held_target", "held_scope", "held_state_changed", "held_readback",
    "held_provider", "held_provider_unavailable", "held_unreviewed_workflow",
    "held_invalid_context", "held_stale_main", "held_invalid_time", "held_stale_run",
    "held_retry_budget", "held_not_startup_failure", "held_jobs_present_or_unknown",
}


def number(value):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,18}", value):
        raise ValueError("invalid identity")
    result = int(value)
    if result >= 2**63:
        raise ValueError("invalid identity")
    return result


def context(env, job, pin, head):
    policy = PROFILE["consumers"].get(env.get("GITHUB_REPOSITORY"))
    attempt = number(env.get("GITHUB_RUN_ATTEMPT"))
    if (not policy or job not in JOBS or env.get("GITHUB_JOB") != job
            or env.get("GITHUB_EVENT_NAME") != JOBS[job]
            or env.get("GITHUB_REF") != "refs/heads/main"
            or env.get("GITHUB_REPOSITORY_ID") != str(policy["repository_id"])
            or (job != "startup" and env.get("RETRY_ENABLED") == "true")
            or (job != "label" and attempt != 1)
            or sha(pin) != sha(head)):
        raise ValueError("invalid context")
    target = {"issue_number": number(env.get("ISSUE"))} if job == "label" else {
        "run_id": number(env.get("TARGET_RUN_ID")),
        "workflow_id": number(env.get("TARGET_WORKFLOW_ID")),
    }
    if job != "label":
        workflow = next((w for w in policy["workflows"] if w["workflow_id"] == target["workflow_id"]), None)
        if not workflow:
            raise ValueError("unreviewed target")
        target["workflow_blob"] = sha(workflow["workflow_sha"])
    return {
        "schema_version": 1, "scope": "maintenance_event",
        "repository": env["GITHUB_REPOSITORY"], "repository_id": policy["repository_id"],
        "revision": sha(env.get("GITHUB_SHA")), "producer": pin,
        "run_id": number(env.get("GITHUB_RUN_ID")), "attempt": attempt,
        "event": JOBS[job], "job": job, "target": target, "repair_verified": False,
    }


def labels(value):
    if (not isinstance(value, list) or len(value) > len(TAXONOMY_LABELS)
            or not all(isinstance(v, str) and v in TAXONOMY_LABELS for v in value)
            or len(set(value)) != len(value)):
        raise ValueError("invalid taxonomy labels")
    return sorted(value)


def project(report, bound):
    if not isinstance(report, dict):
        raise ValueError("missing report")
    if bound["job"] != "label":
        outcome = report.get("outcome")
        if (not isinstance(outcome, str) or outcome not in OUTCOMES
                or report.get("repair_verified") is not False
                or (bound["job"] == "observe-startup" and outcome == "retry_observed")):
            raise ValueError("invalid startup report")
        return {"outcome": outcome}
    issue = bound["target"]["issue_number"]
    rows, applied, errors = report.get("issues"), report.get("applied"), report.get("errors")
    if (report.get("schema_version") != "1.0" or report.get("repository") != bound["repository"]
            or report.get("mode") != "live" or report.get("apply") is not True
            or type(report.get("issue_filter")) is not int or report["issue_filter"] != issue
            or not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict)
            or not isinstance(applied, list) or len(applied) > 1
            or not isinstance(errors, list) or len(errors) > 16):
        raise ValueError("invalid issue report")
    row = rows[0]
    action = row.get("action")
    if (type(row.get("number")) is not int or row["number"] != issue
            or not isinstance(action, str) or action not in ACTIONS):
        raise ValueError("invalid issue identity")
    matched, missing = labels(row.get("matched_labels")), labels(row.get("missing_labels"))
    if (not set(missing) <= set(matched)
            or (action == "add_labels") != bool(missing)
            or (action == "already_labeled" and not matched)
            or (action in {"no_match", "skipped_closed", "skipped_pull_request"} and matched)):
        raise ValueError("contradictory issue report")
    acknowledged = []
    if applied:
        item = applied[0]
        if (not isinstance(item, dict) or type(item.get("number")) is not int
                or item["number"] != issue or item.get("status") != "applied"
                or action != "add_labels" or labels(item.get("added_labels")) != missing):
            raise ValueError("invalid label acknowledgement")
        acknowledged = missing
    if not errors and action == "add_labels" and not acknowledged:
        raise ValueError("missing label acknowledgement")
    return {"action": action, "matched_labels": matched, "missing_labels": missing,
            "acknowledged_labels": acknowledged, "created_labels": labels(report.get("created_labels")),
            "error_count": len(errors)}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate report field")
        result[key] = value
    return result


def receipt(env, job, pin, head, execution):
    result = context(env, job, pin, head)
    code, raw, error = execution
    result.update(operation_exit_code=code, result="failure")
    if error:
        if error not in {"output_limit", "timeout", "command_unavailable"}:
            raise ValueError("invalid execution diagnostic")
        result["diagnostic"] = error
    else:
        try:
            if len(raw) > LIMIT:
                raise ValueError("oversized report")
            result["observation"] = project(json.loads(raw, object_pairs_hook=unique), result)
            if code == 0 and not result["observation"].get("error_count", 0):
                result["result"] = "observed"
        except (ValueError, TypeError, KeyError, RecursionError):
            result["diagnostic"] = "invalid_report"
    return result, (0 if result["result"] == "observed" else code if 0 < code < 256 else 1)


def run(argv, *, timeout=180, limit=LIMIT):
    """Discard free-text stderr; never store the raw report outside bounded RAM."""
    try:
        process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return 127, b"", "command_unavailable"
    chunks, size, error = [], 0, None
    deadline = time.monotonic() + timeout
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        while selector.get_map() or process.poll() is None:
            if time.monotonic() >= deadline:
                error = "timeout"
                break
            for key, _ in selector.select(timeout=min(0.1, max(0, deadline - time.monotonic()))):
                block = os.read(key.fileobj.fileno(), min(65536, limit + 1 - size))
                if not block:
                    selector.unregister(key.fileobj)
                    continue
                size += len(block)
                if size > limit:
                    error = "output_limit"
                    break
                chunks.append(block)
            if error:
                break
    if error:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.stdout.close()
    code = process.wait()
    return code, b"" if error else b"".join(chunks), error


def output_path(path, env):
    path = path.absolute()
    temp = Path(env["RUNNER_TEMP"]).absolute()
    if (".." in path.parts or ".." in temp.parts or not path.is_relative_to(temp)
            or path == temp or path.is_relative_to(ROOT) or path.exists()):
        raise ValueError("invalid evidence destination")
    for candidate in (path, *path.parents):
        if candidate.is_symlink():
            raise ValueError("symlink evidence destination")
    if not path.parent.is_dir():
        raise ValueError("missing evidence directory")
    return path


def producer_head():
    return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                   text=True, stderr=subprocess.DEVNULL, timeout=10).strip()


def _write_receipt(handle, report):
    json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
    handle.write("\n")
    handle.flush()
    os.fsync(handle.fileno())


def _sync_directory(path):
    if os.name == "posix":
        descriptor = os.open(path, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", choices=JOBS, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        output = output_path(args.output, os.environ)
        head = producer_head()
        bound = context(os.environ, args.job, args.pin, head)
        command = [sys.executable, "-B", str(ROOT / "scripts" / (
            "issue_label_triage.py" if args.job == "label" else "maintenance_startup.py"))]
        if args.job == "label":
            command += ["--repo", bound["repository"], "--issue", str(bound["target"]["issue_number"]), "--apply"]
        descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            # Retain unknown completion before any label or retry operation.
            _write_receipt(handle, {**bound, "operation_exit_code": None, "result": "incomplete"})
            _sync_directory(output.parent)
            report, code = receipt(os.environ, args.job, args.pin, head, run(command))
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                                 prefix=".maintenance-event-", delete=False) as staged:
                    temporary = Path(staged.name)
                    _write_receipt(staged, report)
                if not os.path.samestat(os.fstat(handle.fileno()), output.stat(follow_symlinks=False)):
                    raise ValueError("evidence destination changed")
                os.replace(temporary, output)
                _sync_directory(output.parent)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        print(json.dumps({"result": report["result"], "operation_exit_code": report["operation_exit_code"]}))
        return code
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        print("Maintenance event evidence could not be bound or retained.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
