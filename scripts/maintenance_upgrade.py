"""Opt-in handoff of an already published, independently reviewed pin upgrade."""
from dataclasses import asdict
import re
from urllib.parse import quote

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_completion as native
import maintenance_delivery as delivery
import maintenance_rollout as rollout
from maintenance_delivery import require
import pr_automerge_guard as guard


def protected_checks(get, scope, head, review):
    """Require every strict context in the reviewed inventory, from the Actions App."""
    names = [name for spec in scope.workflows.values() for name in spec["jobs"]["pull_request"]]
    expected = review.get("required_checks")
    require(type(expected) is list and expected and all(type(item) is str and item for item in expected)
            and len(expected) == len(set(expected))
            and set(expected) <= set(names) and len(names) == len(set(names)), "unknown_upgrade_context")
    rules = get(f"{scope.root}/rules/branches/{quote(scope.branch, safe='')}?per_page=100")
    require(type(rules) is list and 0 < len(rules) < 100, "unknown_upgrade_protection")
    # Bind non-status protections too. Page order is not an identity.
    rules_sha256 = mc.digest(sorted(rules, key=mc.canonical))
    require(review.get("rules_sha256") == rules_sha256, "changed_upgrade_rules")
    contexts = []
    for rule in rules:
        if rule["type"] == "required_status_checks":
            policy = rule["parameters"]
            require(policy["strict_required_status_checks_policy"] is True
                    and policy["required_status_checks"], "non_strict_upgrade_protection")
            for check in policy["required_status_checks"]:
                require(native.positive(check.get("integration_id")) and check["integration_id"] == 15368,
                        "unbound_upgrade_check")
                contexts.append(check["context"])
    require(sorted(contexts) == sorted(expected), "changed_upgrade_protection")

    rows = native.complete_list(get(f"{scope.root}/commits/{head}/check-runs?filter=all&per_page=100"), "check_runs")
    result = {}
    for name in names:
        matches = [row for row in rows if row["name"] == name]
        require(len(matches) == 1, "ambiguous_upgrade_check")
        check, = matches
        url = f"https://api.github.com{scope.root}/check-runs/{check['id']}"
        require(check.get("url") == url and check["head_sha"] == head
                and native.positive(check["app"]["id"]) and check["app"]["id"] == 15368
                and check["status"] == "completed" and check["conclusion"] == "success", "invalid_upgrade_check")
        result[name] = url
    return result, rules_sha256


def candidate_checks(get, current, proposal, review, pr):
    """Re-resolve PR jobs for the same target. Push-only upload is never required on a PR."""
    target = current["target"]
    config = current["config"]
    rule = rollout.target_rule(config, target)
    binding = adoption.bind(current["entry"], target.items, target.files,
                            target.files[mc.managed_path("received_declaration")],
                            approved={r["commit"] for r in config["revisions"]},
                            required=rule["required"], disabled=rule["disabled"], local=rule["local"])
    promoted = adoption.promote(config, target, current["entry"], binding)
    checks = adoption.check_names(promoted)
    workflows = {}
    caller = mc.managed_path("managed_caller")
    for name, spec in promoted.modules.items():
        if "pull_request" not in spec["events"]:
            continue
        if name in checks:
            path, wid, jobs = caller, review["caller_id"], checks[name]
        else:
            local = promoted.local[name]
            path, wid, jobs = local["path"], local["id"], local["jobs"]
        require(native.positive(wid), "unknown_workflow")
        workflow = workflows.setdefault(str(wid), {"id": wid, "path": path, "jobs": {"pull_request": []}})
        require(workflow["path"] == path, "ambiguous_workflow")
        workflow["jobs"]["pull_request"].extend(jobs)
    require(workflows and promoted.producer == proposal.plan["producer"], "missing_upgrade_checks")
    scope = native.ReceivingTarget(target.repository, target.repository_id, target.branch, target.revision, workflows)
    head = pr["head"]["sha"]
    urls, rules_sha256 = protected_checks(get, scope, head, review)
    seen = {}

    def bound_get(endpoint):
        # Bind the same job objects examined by native.checks, not a second jobs listing.
        result = get(endpoint)
        if "jobs" in result:
            for job in native.complete_list(result, "jobs"):
                name = job["name"]
                if name in urls:
                    require(name not in seen and job.get("check_run_url") == urls[name], "substituted_upgrade_check")
                    seen[name] = job["id"]
        return result

    runs = native.checks(bound_get, "pull_request", head, scope.keys("pull_request"), target=scope, pr=pr)
    require(runs and seen.keys() == urls.keys()
            and protected_checks(get, scope, head, review) == (urls, rules_sha256), "unstable_upgrade_checks")
    return {"runs": runs, "checks": urls, "jobs": seen, "rules_sha256": rules_sha256}


def audit_proof(audit, saved, commission, now):
    """Check the independent commission's aggregate and original draw, never receive its key."""
    from maintenance_metrics import count

    observed_at, expiry = commission.get("observed_at"), commission.get("expires_at")
    require(type(audit) is dict and audit.keys() == {
        "repository_id", "number", "draw_sha256", "ledger_sha256", "complete",
        "eligible", "sampled", "completed", "adverse", "oldest_pending_at"
    } and audit["complete"] is True and native.positive(observed_at) and observed_at <= now and native.positive(expiry)
            and all(native.positive(audit[k]) and audit[k] == getattr(saved, k) for k in ("repository_id", "number"))
            and all(type(audit[k]) is str and re.fullmatch("[0-9a-f]{64}", audit[k])
                    for k in ("draw_sha256", "ledger_sha256")), "unverified_owner_audit")
    eligible, sampled, completed, adverse = (count(audit[k]) for k in ("eligible", "sampled", "completed", "adverse"))
    require(completed <= sampled <= eligible and adverse == 0, "unsafe_owner_audit")
    oldest = audit["oldest_pending_at"]
    if sampled == completed:
        require(oldest is None, "ambiguous_owner_audit")
    else:
        require(native.positive(oldest) and oldest <= observed_at and now < oldest + 7*86400, "owner_audit_overdue")
        # Session.current rechecks this expiry inside GuardedAPI before the actual POST.
        require(expiry <= oldest + 7*86400, "owner_audit_expiry")
    require(now < expiry, "owner_audit_expiry")
    return {"sampled": int(audit["draw_sha256"], 16) < 2**256 // 10, "evidence_sha256": mc.digest(audit)}


def handoff(session, api, ledger, read, proposal, saved, review):
    """No auto-enable, self-review, label creation, force, bypass or second merge attempt."""
    get, plan = session.get, proposal.plan
    app = session.record["apps"]["writer"]
    reviewer = review["reviewer_id"]
    require(native.positive(reviewer) and reviewer != app["bot_id"] and plan["change_class"] == "upgrade",
            "independent_upgrade_review_required")
    path = f"/repos/{plan['repository']}/pulls/{saved.number}"

    def approval():
        rows = get(path + "/reviews?per_page=100")
        require(type(rows) is list and len(rows) < 100, "incomplete_reviews")
        decisions = [row for row in rows if row["user"]["id"] == reviewer and row["state"] != "COMMENTED"]
        if (not decisions or decisions[-1]["state"] != "APPROVED" or decisions[-1]["commit_id"] != saved.head
                or not native.positive(decisions[-1]["id"]) or any(r["state"] == "CHANGES_REQUESTED" for r in rows)):
            return None
        return decisions[-1]["id"]

    approved = approval()
    if not approved:
        return
    pr = get(path)
    checked = None

    def audit():
        return audit_proof(review.get("owner_audit"), saved, session.record, session.now())

    def verify(receipt):
        nonlocal checked
        current = read()
        delivery.validate(plan, session.now())
        fresh = delivery.prepare(now=session.now(), owned=receipt, **current)
        require(receipt == saved and fresh and fresh.plan["operation_key"] == receipt.operation_key
                and delivery.git_tree(current["target"].items, fresh.files) == receipt.tree, "stale_upgrade")
        jobs = candidate_checks(get, current, fresh, review, pr)
        require(jobs and (checked is None or checked == jobs)
                and approval() == approved and get(path) == pr, "upgrade_evidence_changed")
        checked = jobs
        return dict(installation_id=app["installation_id"], tree=saved.tree, operation_key=saved.operation_key,
                    checked_head=saved.head, reviewed_head=saved.head, reviewer_id=reviewer, review=approved, jobs=jobs,
                    owner_audit=audit())

    operation = delivery.app_operation(pr, plan, ledger, installation=app["installation_id"],
                                       author=app["bot_id"], verified=verify)

    scope = dict(repo=plan["repository"], base_branch=plan["default_branch"],
                 pr_number=saved.number, app_operation=operation)

    class Client:
        def execute(self, query, variables):
            if query == guard.REQUIRED_CHECKS_QUERY:
                require(variables == {"id": operation.pr_node_id}, "unbound_checks")
            elif query != guard.SINGLE_PR_QUERY:
                require(query == guard.MERGE_CLEAN_PR_MUTATION and variables == {
                    "pullRequestId": operation.pr_node_id, "expectedHeadOid": saved.head}, "unbound_merge")
                proof = verify(saved)
                active, _ = ledger.reservation()
                require(active and active["state"] == "published"
                        and active["publication"] == asdict(saved), "stale_publication")
                delivery.delivery_transition(ledger, **{k: active[k] for k in (
                    "repository_id", "operation_key", "claimant", "fence")},
                    expected_version=active["version"], state="merge_intent", evidence_digest=mc.digest(proof))
                # Reruns, protection/label changes and new review threads need
                # not change the head SHA. Intent is spent even on this hold.
                require(verify(saved) == proof, "upgrade_evidence_changed")
                latest = guard.run_guard(**scope, client=self, apply=False)
                require(not latest["errors"] and latest["summary"]["evaluated"] == 1
                        and latest["summary"]["would_merge_clean"] == 1, "guard_changed")
                delivery.validate(plan, session.now())
                require(audit() == proof["owner_audit"], "owner_audit_changed")
            result = api.request("POST", "/graphql", {"query": query, "variables": variables})
            require(not result.get("errors") and type(result.get("data")) is dict, "unknown_guard_outcome")
            return result["data"]

    outcome = guard.run_guard(**scope, client=Client(), apply=True)
    require(not outcome["errors"] and outcome["summary"]["evaluated"] == 1, "guard_hold")
