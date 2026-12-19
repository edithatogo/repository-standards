"""Trusted rollout ceilings. Only a fresh, independent observation can advance a stage."""
from dataclasses import dataclass
import re

import maintenance_capabilities as mc
import maintenance_profile as profile

STAGES = ("observe", "propose", "maintain", "repair", "close")
GATES = {
    "propose": {"producer_received", "canary", "state_recovery", "delivery_scope", "zero_cost"},
    "maintain": {"receiving_checks", "reviewed_ownership"},
    "repair": {"model_admitted", "containment", "reviewer_admitted", "issue_enrollment"},
    "close": {"closure_scope", "independent_acceptance"},
}


def policy(data=None):
    config = mc.validate("rollout", mc.load("profiles/maintenance-rollout.json") if data is None else data)
    approved = {profile.sha(row["commit"]) for row in config["revisions"]}
    if (len(approved) != len(config["revisions"]) or "0"*40 in approved
            or (config["enabled"] or config["producer"] is not None) and config["producer"] not in approved
            or any(set(row["pins"].values()) - approved for row in config["revisions"])):
        raise ValueError("unapproved_promotion")
    # Only targets own hosted claims, even while paused. Observers cannot share
    # their identity or join a cohort; they are used by the inert preview only.
    ids = {r["repository_id"] for r in config["targets"]}
    observation = config.get("observation", {})
    targets = config["targets"] + observation.get("rules", [])
    if (observation.get("producer") == "0"*40
            or len({r["repository_id"] for r in targets}) != len(targets)
            or len({r["repository"].casefold() for r in targets}) != len(targets)
            or any(set(m["cohort"]) - ids for m in config["modules"].values())):
        raise ValueError("ambiguous_cohort")
    for rule in targets:
        resolved = mc.resolve(selected=rule["capabilities"], required=rule["required"],
                              disabled=rule["disabled"], parameters=rule["parameters"])
        if set(rule["local"]) - resolved.keys() or type(rule["repository_id"]) is not int:
            raise ValueError("invalid_target")
    return config


def target_rule(config, target):
    return next((r for r in config["targets"] if (r["repository_id"], r["repository"], r["branch"]) ==
                 (target.repository_id, target.repository, target.branch)), None)


def pin_modules(config, binding):
    revision, = (row for row in config["revisions"] if row["commit"] == binding.producer)
    for name, spec in binding.jobs.items():
        if len(config["revisions"]) > 1 and name not in revision["pins"]:
            raise ValueError("missing_module_promotion")
        spec["pin"] = revision["pins"].get(name, binding.producer)


@dataclass(frozen=True)
class Observation:
    """Built by the trusted verifier, never deserialized from a request or PR."""
    repository_id: int
    revision: str
    tree: str
    policy_digest: str
    observed_at: int
    gates: frozenset
    receipt: dict | None = None


def renovate_paths(paths):
    return {p for p in paths if re.fullmatch(
        r"(?:\.github/)?(?:renovate\.json5?|\.renovaterc(?:\.json5?)?)", p, re.I)}


def reviewed_preset(target, local):
    """A local provider remains local, even if its bytes match a generated preset."""
    items = {row["path"]: row for row in target.items}
    if not local or renovate_paths(items) != {local["path"]}:
        return False
    row = items[local["path"]]
    return row["type"] == "blob" and row["mode"] == "100644" and row["sha"] == local["blob"]


def received(target, binding, evidence, *, local_renovate=None):
    receipt = evidence.receipt
    if not receipt or receipt.get("event") != "push" or receipt.get("all_passed") is not True:
        return False
    if (receipt.get("repository") != target.repository or receipt.get("revision") != target.revision
            or receipt.get("producer") != binding.producer
            or any(type(receipt.get(k)) is not int or receipt[k] < 1 for k in ("run_id", "attempt"))):
        return False
    local = receipt.get("local", {})
    if not isinstance(local, dict) or local.keys() != binding.local.keys():
        return False
    for name, spec in binding.local.items():
        proof = local[name]
        if (proof.get("contract") != mc.digest(spec) or
                any(type(proof.get(k)) is not int or proof[k] < 1 for k in ("id", "attempt"))):
            return False
    hashes = receipt.get("managed_sha256", {})
    declaration = mc.managed_path("received_declaration")
    preset = mc.managed_path("preset_reference")
    if "renovate" in binding.modules:
        if local_renovate:
            if (preset in hashes or receipt.get("local_renovate") != local_renovate
                    or not reviewed_preset(target, local_renovate)):
                return False
        elif preset not in hashes:
            return False
    if (declaration not in hashes or binding.jobs and mc.managed_path("managed_caller") not in hashes
            or any(p not in target.files or mc.digest(target.files[p]) != h for p, h in hashes.items())):
        return False
    return (mc.strict_json_loads(target.files[declaration]) == binding.declaration and
            receipt.get("jobs") == {name: "success" for name in binding.jobs})


def stages(config, target, binding, *, eligible, now, observation=None):
    """Calculate ceilings, not write authority. A failed prerequisite stops the chain."""
    result = dict.fromkeys(binding.modules, "observe")
    rule = target_rule(config, target)
    if (not eligible or not target.protected or binding.blockers or not config["enabled"] or not rule
            or not rule["enabled"] or not observation or not 0 <= now - observation.observed_at <= 900
            or (observation.repository_id, observation.revision, observation.tree, observation.policy_digest) !=
               (target.repository_id, target.revision, target.tree, mc.digest(config))):
        return result
    allowed = mc.resolve(selected=rule["capabilities"], required=rule["required"],
                         disabled=rule["disabled"], parameters=rule["parameters"])
    if (binding.modules.keys() - allowed.keys() or set(rule["required"]) - binding.modules.keys()
            or any(spec["parameters"] != allowed[k]["parameters"] for k, spec in binding.modules.items())
            or binding.producer not in {r["commit"] for r in config["revisions"]}):
        return result
    has_declaration = mc.managed_path("received_declaration") in target.files
    if not has_declaration and binding.producer != config["producer"]:
        return result
    verified = has_declaration and received(target, binding, observation, local_renovate=rule.get("local_renovate"))
    for name in binding.modules:
        module = config["modules"][name]
        if target.repository_id not in module["cohort"]:
            continue
        for stage in STAGES[1:STAGES.index(module["maximum"]) + 1]:
            if not GATES[stage] <= observation.gates or stage == "maintain" and not verified:
                break
            if stage == "repair" and name not in ("conductor-repair", "verified-closure"):
                break
            if stage == "close" and (name != "verified-closure" or result["conductor-repair"] != "repair"):
                break
            result[name] = stage
    for name, spec in binding.modules.items():
        for dep in spec["dependencies"]:
            cap = STAGES.index(result[dep])
            if cap < STAGES.index("maintain"):
                result[name] = STAGES[min(cap, STAGES.index(result[name]))]
    return result


STOP_SIGNALS = {"incorrect_write", "false_closure", "privacy_risk", "spend_risk", "regression", "unverified_state"}
ISSUE_MODULES = {"conductor-repair", "verified-closure"}


def healthy(record):
    # No missing -> false conversion. The independent commissioning reader
    # must positively account for every stop signal before any App is used.
    flags = record["risks"]
    return type(flags) is dict and flags.keys() == STOP_SIGNALS and all(v is False for v in flags.values())


def natural(get, stamp, record):
    """Recheck reviewed work, not just a green job or the runs that earned pilot status."""
    import maintenance_completion as native
    from remediation_plan_contract import timestamp

    after, until = record.get("pilots_received_at"), record.get("observed_at")
    reviewed = record.get("reviewed_retirements")
    if not (native.positive(after) and native.positive(until) and after < until
            and type(reviewed) is list and stamp["retirement_sha256"] in reviewed):
        return False

    endpoint = native.ROOT + f"/actions/runs/{stamp['run_id']}"
    run = get(endpoint)
    if not (native.positive(run["id"]) and run["event"] == "schedule" and run["head_branch"] == "main"
            and run["workflow_id"] == 438583437 and run["path"] == ".github/workflows/estate-merge-conflicts.yml"
            and run["id"] == stamp["run_id"] and type(run["run_attempt"]) is int and run["run_attempt"] == 1
            and run["head_sha"] == stamp["revision"] and native.same_repo(run["repository"])
            and native.same_repo(run["head_repository"]) and run["status"] == "completed"
            and run["conclusion"] == "success"):
        return False
    # Creation, not just completion, must follow both pilots. Don't count
    # changes to the native run since the independent reader's observation.
    created = timestamp(run["created_at"]).timestamp()
    if not after < created <= timestamp(run["updated_at"]).timestamp() <= until:
        return False
    jobs = native.complete_list(get(endpoint + "/attempts/1/jobs?per_page=100"), "jobs")
    matching = [job for job in jobs if job["name"] == "modular-maintenance / " + stamp["job"]]
    if len(matching) != 1:
        return False
    job, = matching
    steps = [s for s in job.get("steps", [])
             if s["name"] == "Recheck central authority and use single-repository grants"]
    return (job["status"] == "completed" and job["conclusion"] == "success"
            and job["head_sha"] == run["head_sha"] and native.positive(job["run_id"]) and job["run_id"] == run["id"]
            and type(job["run_attempt"]) is int and job["run_attempt"] == 1 and len(steps) == 1
            and steps[0]["status"] == "completed" and steps[0]["conclusion"] == "success"
            and get(endpoint) == run)


def wave(session):
    """One shared, deterministic two-target window across all three jobs.

    Only actual retirements from the independent pilot journals can count.
    Promotion evidence narrows, never extends, the reviewed per-module cohorts.
    """
    if not session.config["enabled"]:
        return []
    record = session.record
    pilots = record["pilots"]  # reviewed IDs, docs first, then mixed
    rules = {t["repository_id"]: t for t in session.config["targets"]}
    if not (healthy(record) and type(pilots) is list and 1 <= len(pilots) <= 2
            and all(type(n) is int and n in rules for n in pilots) and len(set(pilots)) == len(pilots)):
        raise ValueError("rollout_paused")
    gates = set(record["gates"])
    window = pilots[:1]
    if "docs_pilot_received" in gates:
        window = pilots[:]
    if len(window) == 2 and "mixed_pilot_received" in gates and len(rules) > 2:
        cycles = {name: set() for name in session.config["modules"]}
        for target_id in pilots:
            with session.ledger(target_id) as ledger:
                stamps = ledger.cycles()
            for stamp in stamps[-8:]:
                if (stamp["run_id"] < int(session.env["GITHUB_RUN_ID"])
                        and stamp["producer"] == session.config["producer"] and natural(session.get, stamp, record)):
                    for name in stamp["modules"]:
                        cycles[name].add(stamp["run_id"])
        for repo_id, rule in rules.items():
            if repo_id in pilots or not rule["enabled"]:
                continue
            modules = mc.resolve(selected=rule["capabilities"], required=rule["required"],
                                 disabled=rule["disabled"], parameters=rule["parameters"])
            if all(len(cycles[name]) >= 2 for name in modules):
                window.append(repo_id)
    eligible = [rules[n] for n in window if rules[n]["enabled"]]
    number = int(session.env["GITHUB_RUN_NUMBER"])
    if number <= 0:
        raise ValueError("invalid_cycle")
    start = (number - 1) * 2 % max(1, len(eligible))
    return (eligible[start:] + eligible[:start])[:2]
