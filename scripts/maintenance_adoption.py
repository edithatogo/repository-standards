"""Inert target resolution and preview. No checkout, consumer imports or write token."""
import argparse
from dataclasses import dataclass
from datetime import UTC, datetime
import os
from pathlib import Path
import re
import subprocess
import sys

from _github_api import strict_json_loads
import audit_estate_conformance as audit
import maintenance_capabilities as mc
import maintenance_profile as profile
import maintenance_inventory as inventory
import maintenance_rollout as rollout
from remediation_plan_contract import path_inventory


@dataclass(frozen=True)
class Binding:
    repository: str
    declaration: dict
    modules: dict
    controls: list
    blockers: list

    @property
    def producer(self):
        return self.declaration["standards_commit"]

    @property
    def local(self):
        return {name: spec["local"] for name, spec in self.modules.items() if "local" in spec}

    @property
    def jobs(self):
        return {name: spec for name, spec in self.modules.items()
                if spec["strategy"] == "managed_caller" and "local" not in spec}


def consumer(raw, approved):
    data = mc.validate("consumer", strict_json_loads(raw, max_bytes=8192))
    if (type(data["schema_version"]) is not int or
            profile.sha(data["standards_commit"]) not in approved or data["standards_commit"] == "0"*40):
        raise ValueError("unreviewed_producer")
    return data


def bind(entry, tree, files, raw, *, approved, required=(), disabled=(), local=None):
    """Bind a request to the *central* registry, approved pins and equivalent local jobs."""
    repo = entry["repository"]
    legacy = profile.PROFILE["consumers"].get(repo)
    if not legacy:
        data = consumer(raw, approved)
    else:
        if (raw is not None or entry["repository_id"] != legacy["repository_id"] or
                entry["profile"] != "rust" or entry["visibility"] != "public" or len(approved) != 1):
            raise ValueError("incompatible_legacy_binding")
        data = {"schema_version": 1, "standards_commit": profile.sha(next(iter(approved))),
                "capabilities": ["rust-v1"]}
    modules = mc.resolve(selected=data["capabilities"], parameters=data.get("parameters"),
                         required=required, disabled=disabled, legacy=bool(legacy))
    paths = {item["path"]: item["sha"] for item in tree
             if item["type"] == "blob" and item["mode"] in ("100644", "100755")}
    if entry["profile"] not in (profiles := mc.load("profiles/archetype-profiles.json")["profiles"]):
        raise ValueError("unclassified")
    applicability = audit.execution_applicability(tree, entry, audit.inherited_profile(entry["profile"], profiles))
    controls = applicability["required_controls"]
    workflow = "\n".join(b.decode("utf-8") for p, b in files.items()
                         if p in paths and p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml")))
    observed = audit.execution_controls(set(paths), workflow)
    blockers = ["missing_" + c for c in controls if not observed[c]]
    for name, spec in modules.items():
        if "root" in spec["parameters"] and spec["parameters"]["root"] not in paths:
            blockers.append("missing_document_root")
        if name in (local or {}):
            equivalent = local[name]
            if (spec["strategy"] != "managed_caller" or
                    type(equivalent.get("id")) is not int or equivalent["id"] < 1 or
                    not re.fullmatch(r"\.github/workflows/[a-zA-Z0-9_-]+\.ya?ml", equivalent["path"]) or
                    equivalent["path"] == mc.managed_path("managed_caller") or
                    paths.get(equivalent["path"]) != profile.sha(equivalent["blob"]) or not equivalent["jobs"]):
                blockers.append("unproven_local:" + name)
            else:
                spec["local"] = equivalent
    return Binding(repo, data, modules, controls, blockers)


def check_names(binding):
    return {name: (["coverage / test", spec["evidence"]] if name == "coverage" else [spec["evidence"]])
            for name, spec in binding.jobs.items()}


def local_receipts(get, target, binding, *, at_tip=False):
    """Preserved checks must be observed too; a green caller cannot vouch for them."""
    import maintenance_completion as native

    if not binding.local:
        return {}
    workflows = {k: {**spec, "jobs": {"push": spec["jobs"]}} for k, spec in binding.local.items()}
    scope = native.ReceivingTarget(target.repository, target.repository_id, target.branch, target.revision, workflows)
    keys = scope.keys("push")
    evidence = native.checks(get, "push", target.revision, keys, target=scope)
    if at_tip and not native.current(get, target.revision, target=scope):
        raise ValueError("moving_target")
    return {k: {**row, "contract": mc.digest(binding.local[k])} for k, row in zip(keys, evidence, strict=True)}


def received_run(get, target, binding, run_id):
    """Observe a current receiving run, including the exact rerun attempt."""
    if not re.fullmatch("[1-9][0-9]{0,18}", run_id):
        raise ValueError("invalid_run")
    local = local_receipts(get, target, binding)
    if not binding.jobs:
        if not local or int(run_id) != local[min(local)]["id"]:
            raise ValueError("missing_receiving_anchor")
        return {"schema_version": 1, "repository": target.repository, "revision": target.revision,
                "producer": binding.producer, "event": "push", "run_id": int(run_id),
                "attempt": local[min(local)]["attempt"], "local": local, "jobs": {}, "all_passed": True,
                "expected_skips": [], "unexpected_skips": []}
    path = f"/repos/{target.repository}/actions/runs/{run_id}"
    run = get(path)
    if (run["id"] != int(run_id) or run["repository"]["id"] != target.repository_id
            or run["head_repository"]["id"] != target.repository_id or run["head_sha"] != target.revision
            or run["head_branch"] != target.branch or run["event"] not in ("push", "workflow_dispatch")
            or run["path"] != mc.managed_path("managed_caller") or run["status"] != "completed"):
        raise ValueError("stale_run")
    attempt = run["run_attempt"]
    if type(attempt) is not int or attempt < 1:
        raise ValueError("invalid_attempt")
    response = get(f"{path}/attempts/{attempt}/jobs?per_page=100")
    jobs = response["jobs"]
    observed = {j["name"]: j["conclusion"] for j in jobs if j["run_id"] == run["id"]
                and j["run_attempt"] == attempt and j["head_sha"] == target.revision and j["status"] == "completed"}
    if not 0 < response["total_count"] == len(jobs) == len(observed) < 100:
        raise ValueError("incomplete_jobs")
    needs = {}
    for name, checks in check_names(binding).items():
        if run["event"] not in binding.jobs[name]["events"] and name in observed:
            checks = [name]  # A skipped reusable call has no child jobs.
        results = [observed.pop(check) for check in checks]
        needs[name] = {"result": next((r for r in results if r != "success"), "success")}
    if observed or get(path) != run or local and run["event"] != "push":
        raise ValueError("ambiguous_jobs")
    result = profile.receipt(target.repository, binding.producer, target.revision, needs,
                             run["event"], run["id"], attempt, binding=binding, branch=target.branch)
    result["all_passed"] = result["all_passed"] and run["conclusion"] == "success"
    result["local"] = local
    return result


def receiving(get, config, rule, target, entry):
    """Prove the prior render and every reviewed local workflow on the current default branch."""
    raw = target.files.get(mc.managed_path("received_declaration"))
    if raw is None:
        return None
    binding = bind(entry, target.items, target.files, raw, approved={r["commit"] for r in config["revisions"]},
                   required=rule["required"], disabled=rule["disabled"], local=rule["local"])
    rollout.pin_modules(config, binding)
    report, files = preview(target, binding, approve_oidc=rule["approve_oidc"],
                            local_renovate=rule.get("local_renovate"))
    if report["blockers"] or report["managed_drift"] or not (binding.jobs or binding.local):
        raise ValueError("unreceived_render")
    anchor = (mc.managed_path("managed_caller") if binding.jobs else binding.local[min(binding.local)]["path"])
    endpoint = f"/repos/{target.repository}/actions/runs?event=push&head_sha={target.revision}&per_page=100"
    runs = get(endpoint)
    if not 0 < runs["total_count"] == len(runs["workflow_runs"]) < 100:
        raise ValueError("incomplete_receiving_runs")
    run, = (r for r in runs["workflow_runs"] if r["path"] == anchor)
    receipt = received_run(get, target, binding, str(run["id"]))
    if (receipt["event"] != "push" or not receipt["all_passed"] or receipt["attempt"] != run["run_attempt"]
            or get(endpoint) != runs):
        raise ValueError("receiving_checks_failed")
    receipt["managed_sha256"] = {p: mc.digest(b) for p, b in files.items()}
    modules = {"central-observation", *binding.jobs, *receipt["local"]}
    if "renovate" in binding.modules:
        if rule.get("local_renovate"):
            receipt["local_renovate"] = rule["local_renovate"]
        modules.add("renovate")
    receipt["modules"] = sorted(modules)
    return receipt


def classify(target, output, *, received=None, proposals=()):
    """Three-way comparison. Only verifier-supplied past delivery hashes prove ownership."""
    prior = received or {}
    managed = {mc.managed_path(s) for s in ("received_declaration", "managed_caller", "preset_reference")}
    if set(prior) - managed or not all(re.fullmatch("[0-9a-f]{64}", h) for h in prior.values()):
        raise ValueError("unknown_ownership")
    items = {i["path"]: i for i in target.items if i["type"] != "tree"}
    paths = sorted(output.keys() | prior.keys())
    holds = set()
    try:
        path_inventory([i["path"] for i in target.items if i["type"] != "tree"] +
                       [p for p in paths if p not in items])
    except ValueError:
        holds.update(paths)
    preset = mc.managed_path("preset_reference")
    other_preset = rollout.renovate_paths(items) - {preset}
    changes = []
    for path in paths:
        actual = target.files.get(path)
        before = mc.digest(actual) if actual is not None else None
        after = mc.digest(output[path]) if path in output else None
        if path in holds or (path in items) != (actual is not None) or (
                path in items and (items[path]["type"], items[path]["mode"]) != ("blob", "100644")):
            action = "hold"
        elif path not in output:
            action = "preserve"
        elif path in prior and prior[path] != before:
            action = "hold"
        elif path == preset and (other_preset or before and path not in prior and before != after):
            action = "preserve" if path not in prior else "hold"
        elif before == after:
            action = "unchanged"
        elif before is None:
            action = "create"
        elif path in prior:
            action = "update"
        else:
            action = "hold"
        if action in ("create", "update") and any(path in pr for pr in proposals):
            action = "hold"
        changes.append({"path": path, "before": before, "after": before if action == "preserve" else after,
                        "action": action})
    return changes


def preview(target, binding, *, received=None, prior_permissions=None, approve_oidc=False, proposals=(),
            local_renovate=None):
    output = profile.render(target.repository, binding.producer, binding=binding, branch=target.branch)
    blockers = list(binding.blockers)
    if "renovate" in binding.modules and any(
            item["path"].casefold() in {".github/dependabot.yml", ".github/dependabot.yaml"}
            for item in target.items):
        blockers.append("dependency_owner_review")
    changes = classify(target, output, received=received, proposals=proposals)
    for item in changes:
        if item["path"] == mc.managed_path("preset_reference") and "renovate" in binding.modules:
            if local_renovate and rollout.reviewed_preset(target, local_renovate):
                if item["action"] != "hold" and item["path"] not in (received or {}):
                    item.update(action="preserve", after=item["before"])
                else:
                    blockers.append("ambiguous_renovate_ownership")
            elif local_renovate or item["action"] == "preserve":
                blockers.append("local_renovate_review")
        if item["action"] == "preserve":
            output.pop(item["path"], None)
        if item["action"] == "hold":
            blockers.append("ownership_or_drift")
    caller = mc.managed_path("managed_caller")
    if caller in output:
        for name, spec in binding.jobs.items():
            if spec["permissions"] != {"contents": "read"} and not (name == "coverage" and approve_oidc):
                blockers.append("permission_review")
            marker = ("/.github/workflows/" + profile.CALLS[name] + ".yml@" if name in profile.CALLS else
                      "/.github/actions/" + {"privacy": "privacy-secrets", "community": "community-standards"}[name] + "@")
            if any(marker.encode() in content for path, content in target.files.items()
                   if path.startswith(".github/workflows/") and path != caller):
                blockers.append("existing_local_job:" + name)
        if prior_permissions is not None and set(prior_permissions) - binding.jobs.keys():
            blockers.append("preserve_prior_jobs")
    changed = profile.drift(target.files, output)
    if not target.protected:
        blockers.append("branch_protection_unverified")
    if "community" in binding.modules and (not target.community or
            any(e["status"] != "pass" for e in target.community.values())):
        blockers.append("community_prerequisites")
    report = {"schema_version": 1, "write_authorized": False, "repository": target.repository,
              "repository_id": target.repository_id, "branch": target.branch, "tree": target.tree,
              "revision": target.revision, "producer": binding.producer, "managed_drift": changed,
              "modules": {k: v["reason"] for k, v in binding.modules.items()}, "checks": check_names(binding),
              "local_checks": {k: v["local"]["jobs"] for k, v in binding.modules.items() if "local" in v},
              "required_controls": binding.controls, "community": target.community,
              "permissions": {"before": prior_permissions if caller in target.files else {},
                              "after": {k: v["permissions"] for k, v in binding.jobs.items()}},
              "files": changes, "blockers": sorted(set(blockers))}
    return report, output


def suggestion(entry, pin, *, parameters=None, disabled=()):
    selected = entry["profile"]
    if selected not in mc.CATALOG["profiles"]:
        raise ValueError("unsupported_profile")
    return mc.canonical({"schema_version": 1, "standards_commit": pin,
                         "capabilities": [k for k in mc.CATALOG["profiles"][selected] if k not in disabled],
                         "parameters": parameters or {}})


def promote(config, target, entry, current):
    """Refresh the reviewed revision only, never silently widen a received selection."""
    rule = rollout.target_rule(config, target)
    if not rule or current.producer not in {r["commit"] for r in config["revisions"]}:
        raise ValueError("unknown_target_or_revision")
    data = {**current.declaration, "standards_commit": config["producer"]}
    result = bind(entry, target.items, target.files, mc.canonical(data), approved={config["producer"]},
                  required=rule["required"], disabled=rule["disabled"], local=rule["local"])
    rollout.pin_modules(config, result)
    return result


def inspect(get, entry, target, pin, state, args, config, rule):
    declaration = target.files.get(mc.managed_path("received_declaration"))
    observing = rule in config.get("observation", {}).get("rules", [])
    if observing and (declaration is not None or args.mode == "receipt"
                      or target.repository in profile.PROFILE["consumers"]):
        raise ValueError("observer_not_enrolled")
    producer = config["observation"]["producer"] if observing else config["producer"]
    approved = {r["commit"] for r in config["revisions"]}
    if declaration is None and target.repository not in profile.PROFILE["consumers"]:
        if observing or not producer:
            # Only a generated, non-publishable preview may use the working revision.
            approved = {producer or pin}
        if rule:
            declaration = mc.canonical({"schema_version": 1, "standards_commit": producer or pin,
                                        "capabilities": rule["capabilities"], "parameters": rule["parameters"]})
        else:
            declaration = suggestion(entry, config["producer"] or pin)
    if target.repository in profile.PROFILE["consumers"]:
        approved = {config["producer"] or pin}
    options = {key: rule[key] for key in ("required", "disabled", "local")} if rule else {}
    binding = bind(entry, target.items, target.files, declaration, approved=approved, **options)
    if not observing and binding.producer in {r["commit"] for r in config["revisions"]}:
        rollout.pin_modules(config, binding)
    before = prior = None
    if (not observing and args.mode in ("plan", "render") and rule and config["producer"]
            and binding.producer != config["producer"]
            and "rust-v1" not in binding.modules):
        previous = receiving(get, config, rule, target, entry)
        before = previous["managed_sha256"]
        prior = {k: v["permissions"] for k, v in binding.jobs.items()}
        binding = promote(config, target, entry, binding)
    report, output = preview(target, binding, approve_oidc=bool(rule and rule["approve_oidc"]),
                             received=before, prior_permissions=prior,
                             local_renovate=rule.get("local_renovate") if rule else None)
    report["stages"] = rollout.stages(config, target, binding, eligible=state == "eligible",
                                      now=int(datetime.now(UTC).timestamp()))
    if not producer:
        report["blockers"].append("unpromoted_preview")
    if not config["enabled"] or not rule or not rule["enabled"]:
        report["blockers"].append("observation_only")
    if state != "eligible":
        report["blockers"].append(state)
    if binding.local and args.mode != "receipt":
        # Existing checks on the target are a baseline, not receipt of our proposed caller.
        try:
            report["local_push"] = local_receipts(get, target, binding, at_tip=True)
        except (ValueError, TypeError, KeyError, AttributeError, OSError, inventory.GitHubAPIError):
            report["blockers"].append("unverified_local_push")
    if args.mode == "render":
        profile.write_fresh(args.output, output)
    if args.mode == "receipt":
        if report["managed_drift"]:
            raise ValueError("unreceived_output")
        report["receipt"] = received_run(get, target, binding, args.run_id)
        report["receipt"]["managed_sha256"] = {p: mc.digest(b) for p, b in output.items()}
    return report


def run(get, args, pin):
    if getattr(args, "component", "cumulative") == "pr-observer":
        import maintenance_observer_adoption

        return maintenance_observer_adoption.run(get, args, pin)
    registry = mc.load("registry/repositories.json")["repositories"]
    scope, states = inventory.discover(get, registry)
    if not scope["discovery_complete"]:
        raise ValueError("incomplete_inventory")
    entries = {r["repository"]: r for r in registry if r["visibility"] == "public"}
    config = rollout.policy()
    rules = {r["repository"]: r for r in config["targets"] + config.get("observation", {}).get("rules", [])}
    if args.target in ("public", "configured"):
        if args.mode != "plan":
            raise ValueError("plan_only")
        if args.target == "configured":
            candidates = list(rules)
        else:
            candidates = sorted(name for name in entries if states.get(name) in {
                "eligible", "registry_identity_review", "governance_review"}
                                and entries[name]["profile"] in mc.CATALOG["profiles"])
        index = datetime.now(UTC).date().toordinal() * 2 % max(len(candidates), 1)
        names = (candidates[index:] + candidates[:index])[:2]
    elif args.target in states and states[args.target] != "out_of_scope":
        names = [args.target]
    else:
        raise ValueError("unavailable_target")
    reports = []
    defaults = None
    for repo in names:
        state = states.get(repo)
        rule = rules.get(repo)
        if rule and (state not in ("eligible", "governance_review") or repo not in entries
                     or entries[repo].get("repository_id") != rule["repository_id"]
                     or entries[repo]["default_branch"] != rule["branch"]):
            # Do not probe a missing, renamed or replaced repo or fall back to a name-only match.
            reports.append({"blockers": ["unavailable_target"], "write_authorized": False})
            continue
        if repo not in entries:
            reports.append({"blockers": ["propose_registry_classification"], "write_authorized": False})
            continue
        try:
            entry = dict(entries[repo])
            # A live name match without registered ID is only a review lead.
            if "repository_id" not in entry:
                entry["repository_id"] = get("/repos/" + repo)["id"]
            if defaults is None:
                defaults = inventory.source(get, inventory.DEFAULTS, inventory.DEFAULTS_ID, "main", defaults=True)
            target = inventory.inspect_target(get, entry, defaults)
            reports.append(inspect(get, entry, target, pin, state, args, config, rule))
        except (ValueError, TypeError, KeyError, AttributeError, OSError, inventory.GitHubAPIError) as exc:
            code = str(exc) if isinstance(exc, ValueError) and str(exc) in {
                "observer_not_enrolled", "unsupported_profile", "unreviewed_producer", "unreceived_output", "stale_target",
                "parameter_mismatch", "incomplete_tree", "path_collision", "unsafe_source",
                "invalid_path_inventory", "snapshot_budget"} else "unverified_preview"
            reports.append({"blockers": [code], "write_authorized": False})
    return {"schema_version": 1, "mode": args.mode, "write_authorized": False, "reports": reports,
            "inventory": {"public": len(states), "eligible": sum(s == "eligible" for s in states.values())},
            "sample": {"evaluated": len(reports), "held": sum(bool(r["blockers"]) for r in reports),
                       "drift": sum(len(r.get("managed_drift", [])) for r in reports)
                                if all("managed_drift" in r for r in reports) else None}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "render", "check", "receipt"), default="plan", nargs="?")
    parser.add_argument("--component", choices=("cumulative", "pr-observer"), default="cumulative")
    parser.add_argument("--target", default="public")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--run-id", default="")
    args = parser.parse_args(argv)
    if (args.mode == "render") != bool(args.output) or (
            args.mode != "plan" and args.target in ("public", "configured")):
        parser.error("render requires a fresh --output; check, receipt and render require one public target")
    try:
        pin = profile.sha(subprocess.check_output(["git", "-C", str(mc.ROOT), "rev-parse", "HEAD"], text=True).strip())
        if args.component == "pr-observer" and subprocess.check_output(
                ["git", "-C", str(mc.ROOT), "status", "--porcelain", "--untracked-files=all",
                 "--ignore-submodules=none"], text=True).strip():
            print('{"blockers":["producer_checkout_dirty"],"write_authorized":false}')
            return 2
        client = inventory._build_client(os.environ["GH_TOKEN"])
        result = run(lambda path: client.request_json("GET", path, max_retries=0), args, pin)
    except (ValueError, TypeError, KeyError, AttributeError, OSError, inventory.GitHubAPIError, subprocess.SubprocessError):
        print('{"blockers":["inventory_unavailable"],"write_authorized":false}')
        return 2
    print(mc.canonical(result).decode())
    reports = result["reports"]
    print("Read-only maintenance preview: %d evaluated, %d held." % (
        len(reports), sum(bool(r["blockers"]) for r in reports)), file=sys.stderr)
    if not reports or any("files" not in r for r in reports):
        return int(args.mode != "plan")
    if args.component == "pr-observer" and args.mode == "check":
        return int(any(r["managed_drift"] or r["blockers"] for r in reports))
    return int(args.mode == "check" and bool(reports[0]["managed_drift"]) or
               args.mode == "receipt" and not reports[0]["receipt"]["all_passed"])


if __name__ == "__main__":
    raise SystemExit(main())
