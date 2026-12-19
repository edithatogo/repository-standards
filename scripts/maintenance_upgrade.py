"""Opt-in handoff of an already published, independently reviewed pin upgrade."""
from dataclasses import asdict

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_completion as native
import maintenance_delivery as delivery
import maintenance_rollout as rollout
from maintenance_delivery import require
import pr_automerge_guard as guard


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
    return native.checks(get, "pull_request", pr["head"]["sha"], scope.keys("pull_request"), target=scope, pr=pr)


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
                    checked_head=saved.head, reviewed_head=saved.head, reviewer_id=reviewer, review=approved, jobs=jobs)

    operation = delivery.app_operation(pr, plan, ledger, installation=app["installation_id"],
                                       author=app["bot_id"], verified=verify)

    scope = dict(repo=plan["repository"], base_branch=plan["default_branch"],
                 pr_number=saved.number, app_operation=operation)

    class Client:
        def execute(self, query, variables):
            if query != guard.SINGLE_PR_QUERY:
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
            result = api.request("POST", "/graphql", {"query": query, "variables": variables})
            require(not result.get("errors") and type(result.get("data")) is dict, "unknown_guard_outcome")
            return result["data"]

    outcome = guard.run_guard(**scope, client=Client(), apply=True)
    require(not outcome["errors"] and outcome["summary"]["evaluated"] == 1, "guard_hold")
