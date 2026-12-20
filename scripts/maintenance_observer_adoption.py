"""Render and verify the read-only PR observer through the existing adoption CLI.

This component does not enroll an F03 writer, change settings, execute consumer
code or publish a branch. Existing files are proposed for review, never replaced.
"""
from datetime import UTC, datetime
import json
import re
from urllib.parse import quote

import maintenance_capabilities as mc
import maintenance_inventory as inventory
import maintenance_profile as profile
import repository_maintenance as runtime
from remediation_plan_contract import path_inventory

CONFIG = ".github/repository-maintenance.json"
WORKFLOW = ".github/workflows/repository-maintenance.yml"
REUSABLE = ".github/workflows/reusable-repository-maintenance.yml"
PRODUCER = "edithatogo/repository-standards"
PRODUCER_ID = 1318044577
JOB = "observe / Maintenance observer"
REQUIRED_STEPS = frozenset({"Verify shared source and caller identity",
                            "Observe current repository metadata",
                            "Retain bounded maintenance observations"})
EVENTS = frozenset({"push", "schedule", "workflow_dispatch", "workflow_run"})
OBSERVER_WORKFLOWS = frozenset({"Repository maintenance", "Reusable repository maintenance",
                                "Merge conflict reconciliation", "Reusable merge conflict reconciliation",
                                "Estate merge conflict reconciliation"})


def _positive(value):
    return type(value) is int and value > 0


def _text(value, maximum=200):
    return isinstance(value, str) and 0 < len(value) <= maximum and all(
        ord(char) >= 32 and ord(char) != 127 for char in value)


def _strings(value, maximum=64, length=200):
    return (isinstance(value, list) and 0 < len(value) <= maximum
            and all(_text(item, length) for item in value) and len(value) == len(set(value)))


def _config(repository, spec, pin):
    config = {"schema_version": 1, "repository": repository,
              **{key: value for key, value in spec.items() if key not in {"schedule", "wakeup_workflows"}},
              "standards": {"repository": PRODUCER, "revision": pin}}
    runtime.validate_config(config, spec, repository=repository, repository_id=spec.get("repository_id"),
                            default_branch=spec.get("default_branch"), standards_revision=pin)
    return config


def policies():
    consumers = runtime.load_enrollments(mc.ROOT)
    for repository, spec in consumers.items():
        if not isinstance(spec, dict):
            raise ValueError("invalid_observer_profile")
        # This synthetic identity only checks the shared inert configuration
        # contract. The actual producer pin is validated again by render().
        _config(repository, spec, "1" * 40)
        if (not _strings(spec["wakeup_workflows"], maximum=32)
                or any(name in OBSERVER_WORKFLOWS or any(char in name for char in "*?[]+!")
                       for name in spec["wakeup_workflows"])
                or not _text(spec["schedule"], 100)
                or not re.fullmatch(r"[0-9*/,\-]+(?: [0-9*/,\-]+){4}", spec["schedule"])):
            raise ValueError("invalid_observer_profile")
    if len({item["repository_id"] for item in consumers.values()}) != len(consumers):
        raise ValueError("duplicate_observer_identity")
    return consumers


def render(repository, pin):
    """Return canonical inert files for one explicitly enrolled public consumer."""
    profile.sha(pin)
    if pin == "0" * 40:
        raise ValueError("invalid_observer_producer")
    policy = policies().get(repository)
    if policy is None:
        raise ValueError("unenrolled_observer")
    config = _config(repository, policy, pin)
    revision = PRODUCER + "/" + REUSABLE + "@" + pin
    workflow = "\n".join([
        "name: Repository maintenance", "", "on:", "  pull_request:", "    paths:",
        "      - " + json.dumps(CONFIG), "      - " + json.dumps(WORKFLOW),
        "  push:", "    branches: " + json.dumps([policy["default_branch"]]),
        "  schedule:", "    - cron: " + json.dumps(policy["schedule"]),
        "  workflow_run: # zizmor: ignore[dangerous-triggers] Wakeup only; immutable producer reads current public metadata.",
        "    workflows: " + json.dumps(policy["wakeup_workflows"]), "    types: [completed]",
        "  workflow_dispatch:", "", "permissions:", "  contents: read", "  actions: read",
        "  checks: read", "  pull-requests: read", "  statuses: read", "",
        "concurrency:",
        "  group: repository-maintenance-${{ github.event_name == 'pull_request' && github.event.pull_request.number || 'observer' }}",
        "  cancel-in-progress: false", "", "jobs:", "  validate:",
        "    if: github.event_name == 'pull_request'", "    uses: " + revision,
        "    with:", "      standards_revision: " + pin, "      mode: validate", "",
        "  observe:", "    if: github.event_name != 'pull_request'",
        "    uses: " + revision, "    with:", "      standards_revision: " + pin,
        "      mode: observe", "",
    ])
    return {CONFIG: (json.dumps(config, indent=2, ensure_ascii=True) + "\n").encode(),
            WORKFLOW: workflow.encode()}


def _identity(target, entry, policy):
    if (target.repository != entry["repository"] or target.repository_id != policy["repository_id"]
            or entry.get("repository_id") != target.repository_id
            or target.branch != policy["default_branch"] or entry["default_branch"] != target.branch
            or entry["visibility"] != "public"):
        raise ValueError("observer_identity_changed")


def preview(target, entry, pin):
    policy = policies().get(target.repository)
    if policy is None:
        raise ValueError("unenrolled_observer")
    _identity(target, entry, policy)
    output = render(target.repository, pin)
    items = {item["path"]: item for item in target.items if item["type"] != "tree"}
    path_inventory([*items, *(path for path in output if path not in items)])
    changes = []
    for path, content in output.items():
        current = target.files.get(path)
        if ((path in items) != (current is not None) or path in items
                and (items[path]["type"], items[path]["mode"]) != ("blob", "100644")):
            raise ValueError("unsafe_observer_source")
        changes.append({"path": path, "before": mc.digest(current) if current is not None else None,
                        "after": mc.digest(content), "action": "unchanged" if current == content else
                        "create" if current is None else "review_update"})
    return {"schema_version": 1, "component": "pr-observer", "write_authorized": False,
            "repository": target.repository, "repository_id": target.repository_id,
            "branch": target.branch, "revision": target.revision, "tree": target.tree, "producer": pin,
            "managed_drift": profile.drift(target.files, output), "files": changes,
            "required_checks": policy["required_checks"], "settings_changed": False,
            "native_checks_verified": False, "agent_mode": "handoff_only",
            "blockers": [] if target.protected else ["branch_protection_unverified"]}, output


def received_producer(get, pin):
    """Bind a pin to fresh default-branch history with at most five public reads."""
    root = "/repos/" + PRODUCER

    def snapshot():
        meta = get(root)
        if (not inventory.active_public(meta) or meta["full_name"] != PRODUCER
                or meta["id"] != PRODUCER_ID):
            raise ValueError("producer_identity")
        name = meta["default_branch"]
        if (not _text(name, 120) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", name)
                or ".." in name
                or any(part in {"", "."} or part.endswith(".lock") for part in name.split("/"))):
            raise ValueError("producer_branch")
        branch = get(root + "/branches/" + quote(name, safe=""))
        revision = profile.sha(branch["commit"]["sha"])
        tree = profile.sha(branch["commit"]["commit"]["tree"]["sha"])
        if branch["name"] != name or "0" * 40 in {revision, tree}:
            raise ValueError("producer_branch")
        return {"repository": PRODUCER, "repository_id": PRODUCER_ID, "default_branch": name,
                "revision": revision, "tree": tree}

    try:
        profile.sha(pin)
        if pin == "0" * 40:
            raise ValueError("producer_pin")
        observed = snapshot()
        relation = "identical"
        if pin != observed["revision"]:
            comparison = get(root + f"/compare/{pin}...{observed['revision']}?per_page=1")
            if (comparison.get("status") != "ahead" or not _positive(comparison.get("ahead_by"))
                    or type(comparison.get("behind_by")) is not int or comparison["behind_by"] != 0
                    or comparison.get("base_commit", {}).get("sha") != pin
                    or comparison.get("merge_base_commit", {}).get("sha") != pin):
                raise ValueError("producer_ancestry")
            relation = "ancestor"
        if snapshot() != observed:
            raise ValueError("moving_producer")
    except (ValueError, TypeError, KeyError, AttributeError, OSError, inventory.GitHubAPIError):
        raise ValueError("unverified_observer_producer") from None
    return {**observed, "pin": pin, "relation": relation}


def _current(get, target):
    root = "/repos/" + target.repository
    meta = get(root)
    branch = get(root + "/branches/" + quote(target.branch, safe=""))
    if (not inventory.active_public(meta) or meta["id"] != target.repository_id
            or meta["full_name"] != target.repository or meta["default_branch"] != target.branch
            or branch["name"] != target.branch or branch["commit"]["sha"] != target.revision
            or branch["commit"]["commit"]["tree"]["sha"] != target.tree
            or branch["protected"] is not True):
        raise ValueError("moving_observer_target")


def received_run(get, target, pin, run_id):
    """Verify current observer reception; this does not accept native product checks."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[1-9][0-9]{0,18}", run_id):
        raise ValueError("invalid_observer_run")
    output = render(target.repository, pin)
    if profile.drift(target.files, output):
        raise ValueError("unreceived_observer_output")
    root = "/repos/" + target.repository
    path = root + "/actions/runs/" + run_id
    run = get(path)
    expected_reference = PRODUCER + "/" + REUSABLE + "@" + pin
    references = run.get("referenced_workflows")
    if (type(run.get("id")) is not int or run["id"] != int(run_id)
            or run["repository"]["id"] != target.repository_id
            or run["head_repository"]["id"] != target.repository_id
            or run["head_sha"] != target.revision or run["head_branch"] != target.branch
            or run["path"] != WORKFLOW or run["event"] not in EVENTS
            or run["status"] != "completed" or run["conclusion"] != "success"
            or not _positive(run.get("workflow_id")) or not _positive(run.get("run_attempt"))
            or not isinstance(references, list) or len(references) != 1
            or references[0].get("path") != expected_reference or references[0].get("sha") != pin):
        raise ValueError("unverified_observer_run")
    workflow = get(root + "/actions/workflows/" + str(run["workflow_id"]))
    if (workflow["id"] != run["workflow_id"] or workflow["path"] != WORKFLOW
            or workflow["state"] != "active"):
        raise ValueError("unverified_observer_workflow")
    jobs_path = path + "/attempts/" + str(run["run_attempt"]) + "/jobs?per_page=100"
    response = get(jobs_path)
    jobs = response["jobs"]
    if (not isinstance(jobs, list) or type(response["total_count"]) is not int
            or response["total_count"] != len(jobs) or not 1 <= len(jobs) <= 2):
        raise ValueError("incomplete_observer_jobs")
    observed = {}
    for job in jobs:
        if (not _positive(job["id"]) or not _positive(job["run_attempt"])
                or job["name"] in observed or job["run_id"] != run["id"]
                or job["run_attempt"] != run["run_attempt"] or job["head_sha"] != target.revision
                or job["status"] != "completed"):
            raise ValueError("unverified_observer_job")
        observed[job["name"]] = job
    observer = observed.pop(JOB, None)
    if observer is None or observer["conclusion"] != "success" or any(
            name not in {"validate", "validate / Maintenance observer"} or job["conclusion"] != "skipped"
            for name, job in observed.items()):
        raise ValueError("unverified_observer_job")
    steps = observer["steps"]
    if not isinstance(steps, list) or not steps or len(steps) > 40:
        raise ValueError("unverified_observer_steps")
    for name in REQUIRED_STEPS:
        matching = [step for step in steps if step["name"] == name]
        if len(matching) != 1 or matching[0]["status"] != "completed" or matching[0]["conclusion"] != "success":
            raise ValueError("unverified_observer_steps")
    if get(path) != run or get(jobs_path) != response:
        raise ValueError("changing_observer_run")
    _current(get, target)
    return {"schema_version": 1, "component": "pr-observer", "repository": target.repository,
            "repository_id": target.repository_id, "revision": target.revision, "tree": target.tree,
            "producer": pin, "event": run["event"], "run_id": run["id"], "attempt": run["run_attempt"],
            "workflow_id": run["workflow_id"], "job_id": observer["id"], "all_passed": True,
            "observation_received": True, "native_checks_verified": False, "write_authorized": False,
            "managed_sha256": {name: mc.digest(content) for name, content in output.items()}}


def run(get, args, pin):
    """Read-only component of the existing CLI, using its public inventory boundary."""
    policy = policies()
    registry = mc.load("registry/repositories.json")["repositories"]
    scope, states = inventory.discover(get, registry)
    if not scope["discovery_complete"]:
        raise ValueError("incomplete_inventory")
    if args.target in ("public", "configured"):
        if args.mode != "plan":
            raise ValueError("plan_only")
        candidates = sorted(policy)
        index = datetime.now(UTC).date().toordinal() * 2 % len(candidates)
        names = (candidates[index:] + candidates[:index])[:2]
    elif args.target in policy:
        names = [args.target]
    else:
        raise ValueError("unenrolled_observer")
    entries = {row["repository"]: row for row in registry if row["visibility"] == "public"}
    reports = []
    defaults = None
    for repository in names:
        entry = entries.get(repository)
        spec = policy[repository]
        if (not entry or states.get(repository) not in {"eligible", "governance_review"}
                or entry.get("repository_id") != spec["repository_id"]
                or entry["default_branch"] != spec["default_branch"]):
            reports.append({"blockers": ["unavailable_target"], "write_authorized": False})
            continue
        try:
            if defaults is None:
                defaults = inventory.source(get, inventory.DEFAULTS, inventory.DEFAULTS_ID, "main", defaults=True)
            target = inventory.inspect_target(get, entry, defaults)
            report, output = preview(target, entry, pin)
            # Explicit observer enrollment only qualifies this read-only component.
            # General repository governance remains separately visible and unchanged.
            report["repository_governance"] = states[repository]
            if args.mode == "receipt":
                if report["blockers"]:
                    raise ValueError("observer_prerequisites_unverified")
                report["receipt"] = {**received_run(get, target, pin, args.run_id),
                                     "repository_governance": states[repository]}
            report["producer_reception"] = received_producer(get, pin)
            if args.mode == "receipt":
                # Preserve the consumer's final currentness check after the new producer reads.
                _current(get, target)
            if args.mode == "render":
                profile.write_fresh(args.output, output)
            reports.append(report)
        except (ValueError, TypeError, KeyError, AttributeError, OSError, inventory.GitHubAPIError) as exc:
            code = ("unverified_observer_producer" if isinstance(exc, ValueError)
                    and str(exc) == "unverified_observer_producer" else "unverified_observer_preview")
            reports.append({"blockers": [code], "write_authorized": False})
    return {"schema_version": 1, "component": "pr-observer", "mode": args.mode,
            "write_authorized": False, "reports": reports,
            "inventory": {"public": len(states), "eligible": sum(state == "eligible" for state in states.values())},
            "sample": {"evaluated": len(reports), "held": sum(bool(report["blockers"]) for report in reports),
                       "drift": sum(len(report["managed_drift"]) for report in reports)
                       if all("managed_drift" in report for report in reports) else None}}
