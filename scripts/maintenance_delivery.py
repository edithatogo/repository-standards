"""F03 modular delivery. Plans and GitHub payloads are data, never authority."""
from dataclasses import asdict, dataclass, field
import time

import maintenance_adoption as adoption
import maintenance_capabilities as mc
import maintenance_inventory as inventory
import maintenance_rollout as rollout
from pr_overlap_check import PullRequestFiles, analyze_overlaps
from maintenance_profile import sha
from maintenance_state import CLAIMANT, oid
from remediation_ledger import delivery_transition
from remediation_plan_contract import path_inventory
from work_packages import check_conflicts

PREFIX = "automation/f03-maintenance/"
TTL = 900


class Hold(ValueError):
    """A fixed disposition, not an exception containing a provider response."""


def require(test, code):
    if not test:
        raise Hold(code)


def policy_digest(config):
    # Only the reviewed policy, not its expiring observation packet, defines a
    # logical change. Each write separately checks the fresh commission and App.
    return mc.digest({k: v for k, v in config.items() if k != "commission_sha256"})


def key(plan):
    return mc.digest({k: v for k, v in plan.items() if k not in {"issued_at", "expires_at", "operation_key"}})


def validate(plan, now):
    mc.validate("plan", plan)
    require(plan["issued_at"] <= now < plan["expires_at"] == plan["issued_at"] + TTL, "expired_plan")
    require(("issue_binding" in plan) == (plan["change_class"] not in {"adoption", "upgrade"}), "issue_binding")
    paths = [r["path"] for r in plan["paths"]]
    path_inventory(paths)
    require(paths == sorted(paths) and all((r["action"] == "create") == (r["before"] is None)
                                          and r["after"] != r["before"] for r in plan["paths"]), "path_mismatch")
    require(key(plan) == plan["operation_key"], "invalid_key")
    return plan


@dataclass(frozen=True)
class OpenPR:
    number: int
    base: str
    base_sha: str
    head: str
    head_sha: str
    head_repository_id: int
    author_id: int
    paths: tuple
    body: str | None = field(default=None, repr=False)


def open_prs(get, target):
    """Bounded two-pass inventory, including renamed paths and fork proposals."""
    prefix = "/repos/" + target.repository + "/pulls"
    query = prefix + "?state=open&per_page=100"

    def index():
        rows = get(query)
        require(isinstance(rows, list) and len(rows) <= 20, "incomplete_pr_inventory")
        refs = {r["number"]: (r["base"]["sha"], r["head"]["sha"], r["body"]) for r in rows if
                r["state"] == "open" and r["base"]["repo"]["id"] == target.repository_id
                and type(r["number"]) is int and r["number"] > 0}
        require(len(refs) == len(rows), "ambiguous_pr_inventory")
        return refs

    refs = index()
    prs = []
    for number, identity in refs.items():
        path = prefix + "/" + str(number)
        pr = get(path)
        base, head = pr["base"], pr["head"]
        require(pr["number"] == number and pr["state"] == "open" and base["repo"]["id"] == target.repository_id
                and (base["sha"], head["sha"], pr["body"]) == identity, "stale_pr")
        rows = get(path + "/files?per_page=100")
        require(0 < len(rows) == pr["changed_files"] < 100 and
                len({r["filename"] for r in rows}) == len(rows), "incomplete_pr_files")
        paths = {r["filename"] for r in rows} | {r["previous_filename"] for r in rows if r["status"] == "renamed"}
        prs.append(OpenPR(number, base["ref"], base["sha"], head["ref"], head["sha"],
                          head["repo"]["id"], pr["user"]["id"], tuple(sorted(paths)), pr["body"]))
    require(refs == index(), "moving_pr_inventory")
    return tuple(prs)


@dataclass(frozen=True)
class Published:
    """From the private ledger + independently verified App installation, never a PR label."""
    operation_key: str
    repository_id: int
    number: int
    head: str
    tree: str
    installation_id: int
    author_id: int


def conflicts(plan, prs, *, owned=None, packages=()):
    paths = [r["path"] for r in plan["paths"]]
    branch = PREFIX + plan["operation_key"]
    require(branch != plan["default_branch"], "reserved_default")
    number = None
    if owned:
        require((owned.operation_key, owned.repository_id) == (plan["operation_key"], plan["repository_id"]),
                "different_maintenance_operation")
        number = owned.number
    snapshot = {"repository": plan["repository"], "base_sha": plan["base"], "head_sha": plan["base"], "open_prs": []}
    others = []
    for pr in prs:
        if pr.number == number:
            require(pr.head == branch and pr.head_sha == owned.head and pr.base == plan["default_branch"]
                    and pr.base_sha == plan["base"] and pr.head_repository_id == plan["repository_id"]
                    and pr.author_id == owned.author_id and sorted(pr.paths) == paths, "stale_owned_pr")
        else:
            require(not pr.head.startswith(PREFIX), "existing_maintenance_pr")
            others.append(PullRequestFiles(pr.number, tuple(p.casefold() for p in pr.paths)))
        snapshot["open_prs"].append({"number": pr.number, "files": list(pr.paths), "base_sha": pr.base_sha,
                                     "head_sha": pr.head_sha})
    require(not owned or any(p.number == number for p in prs), "missing_owned_pr")
    package = {"id": "F03", "integrator": "F03", "objective": "managed maintenance", "branch": branch,
               "status": "active", "pull_request": number, "writers": [{"owner": "F03", "paths": paths}],
               "milestones": ["receive"], "acceptance": plan["verification"]["checks"], "evidence": [],
               "exclusions": [], "context": [mc.managed_path("received_declaration")]}
    manifest = {"schema_version": 1, "repository": plan["repository"], "packages": [*packages, package]}
    errors = check_conflicts(manifest, snapshot, paths, "F03")
    overlaps = analyze_overlaps(others, candidate_files=[p.casefold() for p in paths])
    require(not errors and not overlaps["summary"]["has_candidate_overlaps"], "overlapping_work")
    return number


@dataclass(frozen=True)
class Proposal:
    plan: dict
    files: dict
    existing: int | None


def prepare(*, target, entry, state, config, observation, prs, now, owned=None, packages=()):
    """Rebuild from trusted policy and current provider reads. No input patch or plan paths."""
    rollout.policy(config)
    rule = rollout.target_rule(config, target)
    require(state == "eligible" and rule and target.repository_id == entry.get("repository_id")
            and target.repository == entry["repository"] and target.branch == entry["default_branch"],
            "ineligible_target")
    raw = target.files.get(mc.managed_path("received_declaration"))
    adopting = raw is None
    if adopting:
        raw = mc.canonical({"schema_version": 1, "standards_commit": config["producer"],
                            "capabilities": rule["capabilities"], "parameters": rule["parameters"]})
    binding = adoption.bind(entry, target.items, target.files, raw, approved={r["commit"] for r in config["revisions"]},
                            required=rule["required"], disabled=rule["disabled"], local=rule["local"])
    rollout.pin_modules(config, binding)
    stages = rollout.stages(config, target, binding, eligible=True, now=now, observation=observation)
    required = "propose" if adopting else "maintain"
    require(all(rollout.STAGES.index(s) >= rollout.STAGES.index(required) for s in stages.values()), "rollout_hold")
    proposed = binding if adopting else adoption.promote(config, target, entry, binding)
    before = None if adopting else observation.receipt["managed_sha256"]
    previous = {} if adopting else {k: v["permissions"] for k, v in binding.jobs.items()}
    report, files = adoption.preview(target, proposed, received=before, prior_permissions=previous,
                                     approve_oidc=rule["approve_oidc"], local_renovate=rule.get("local_renovate"))
    require(not report["blockers"], "blocked_preview")
    changes = [r for r in report["files"] if r["action"] in ("create", "update")]
    if not changes:
        return None
    checks = sorted({job for jobs in [*report["checks"].values(), *report["local_checks"].values()] for job in jobs})
    plan = {"schema_version": 1, "write_authorized": False, "change_class": "adoption" if adopting else "upgrade",
            "repository": target.repository, "repository_id": target.repository_id, "default_branch": target.branch,
            "base": target.revision, "tree": target.tree, "producer": proposed.producer,
            "received_producer": None if adopting else binding.producer, "policy_digest": policy_digest(config),
            "declaration_digest": mc.digest(proposed.declaration), "received_declaration": None if adopting else mc.digest(raw),
            "paths": changes, "verification": {"checks": checks, "controls": sorted(report["required_controls"]),
                                               "events": ["pull_request", "push"]},
            "issued_at": now, "expires_at": now + TTL}
    plan["operation_key"] = key(plan)
    validate(plan, now)
    number = conflicts(plan, prs, owned=owned, packages=packages)
    return Proposal(plan, {r["path"]: files[r["path"]] for r in changes}, number)


def issue_proposal(current, contract, kind, files, *, now, owned, before=None, evidence=None):
    """Plan an issue-specific operation; never accept a provider-supplied plan."""
    from issue_lifecycle_workflow import received_policy

    stage = {"bootstrap": "maintain", "repair": "repair", "acceptance": "close"}[kind]
    received_policy(current, contract, now, stage=stage)
    target = current["target"]
    raw = target.files[mc.managed_path("received_declaration")]
    declaration = mc.strict_json_loads(raw)
    producer = declaration["standards_commit"]
    prior = before or {}
    paths = {i["path"]: i for i in target.items}
    path_inventory(sorted(set(paths) | set(files)))
    require(set(prior) <= set(files) and 1 <= len(files) <= 10, "issue_scope")
    changes = []
    for path, content in sorted(files.items()):
        require(content and len(content) <= 65536 and b"\0" not in content and
                (path in prior) == (path in paths), "issue_file_ownership")
        if path in prior:
            require(paths[path]["mode"] == "100644" and paths[path]["type"] == "blob"
                    and paths[path]["sha"] == oid("blob", prior[path]), "unreviewed_source")
        changes.append({"path": path, "before": mc.digest(prior[path]) if path in prior else None,
                        "after": mc.digest(content), "action": "update" if path in prior else "create"})
    checks = sorted({job for spec in contract["workflows"].values()
                     for names in spec["jobs"].values() for job in names})
    plan = {"schema_version": 1, "write_authorized": False, "change_class": kind,
            "repository": target.repository, "repository_id": target.repository_id, "default_branch": target.branch,
            "base": target.revision, "tree": target.tree, "producer": producer, "received_producer": producer,
            "policy_digest": policy_digest(current["config"]), "declaration_digest": mc.digest(declaration),
            "received_declaration": mc.digest(raw), "paths": changes,
            "issue_binding": mc.digest({"contract": contract, "evidence": evidence}),
            "verification": {"checks": checks, "controls": [], "events": ["pull_request", "push"]},
            "issued_at": now, "expires_at": now + TTL}
    plan["operation_key"] = key(plan)
    validate(plan, now)
    from issue_lifecycle_github import links_issue
    unit = contract["unit"]
    for pr in current["prs"]:
        if not owned or pr.number != owned.number:
            require(not links_issue(pr.body, target.repository, unit["issue_number"]), "competing_issue_pr")
            if kind == "repair":
                require(not set(unit["execution"]["owned_paths"]).intersection(pr.paths), "competing_issue_pr")
    packages = current.get("packages", ())
    if kind == "repair":
        # This is the selected package's one publication, not a parallel implementation.
        selected, = (p for p in packages if p["id"] == contract["unit"]["proposal"]["package_id"])
        require(selected["branch"] == contract["unit"]["execution"]["branch"]
                and selected["pull_request"] in (None, owned.number if owned else None)
                and len(selected["writers"]) == 1 and set(files) <= set(selected["writers"][0]["paths"]),
                "package_mismatch")
        packages = [p for p in packages if p != selected]
    number = conflicts(plan, current["prs"], owned=owned, packages=packages)
    return Proposal(plan, files, number)


def bootstrap(contract, *, now, owned=None, **current):
    """Only offer reviewed, literal missing prerequisites. Never mutate existing context."""
    import issue_lifecycle as lifecycle

    bundle = contract["bootstrap"]
    require(current["target"].revision == bundle["base"], "stale_bootstrap")
    proposal = lifecycle.validate_proposal(contract["unit"]["proposal"])
    require(proposal["disposition"] == "actionable", "missing_assessment")
    track = "conductor/tracks/" + proposal["track"] + "/"
    allowed = {"conductor/work-packages.json", "conductor/dependencies.json", "conductor/cycle.json",
               *{track + name for name in ("index.md", "spec.md", "plan.md", "metadata.json")}}
    require(bundle["files"].keys() <= allowed and bundle["files"], "invalid_bootstrap")
    files = {p: text.encode() for p, text in bundle["files"].items()}
    for p, raw in files.items():
        if p.endswith(".json"):
            data = mc.strict_json_loads(raw)
            if p == "conductor/cycle.json":
                require(data["runtime"] == {"command": ["f03-hosted"]} and data["track_id"] == proposal["track"]
                        and data["repository"] == current["target"].repository
                        and data["package_id"] == proposal["package_id"], "unsafe_bootstrap")
    return issue_proposal(current, contract, "bootstrap", files, now=now, owned=owned)


def refresh(original, read, *, now):
    """No cached target, policy, patch or PR inventory across a write boundary."""
    validate(original, now)
    rebuilt = prepare(now=now, **read())
    require(rebuilt and key(rebuilt.plan) == original["operation_key"], "stale_plan")
    return rebuilt


def git_tree(items, replacements):
    """Git SHA-1 of the complete proposed tree, preserving every unrelated mode."""
    leaves = {i["path"]: (i["mode"], sha(i["sha"])) for i in items if i["type"] != "tree"}
    leaves.update({path: ("100644", oid("blob", data)) for path, data in replacements.items()})
    path_inventory(list(leaves))
    root = {}
    for path, leaf in leaves.items():
        directory = root
        *parts, name = path.split("/")
        for part in parts:
            directory = directory.setdefault(part, {})
        directory[name] = leaf

    def build(directory):
        entries = []
        for name, value in directory.items():
            child = isinstance(value, dict)
            mode, identity = ("40000", build(value)) if child else value
            entries.append((name + ("/" if child else ""), f"{mode} {name}\0".encode() + bytes.fromhex(identity)))
        return oid("tree", b"".join(raw for _, raw in sorted(entries)))
    return build(root)


def published(plan, ledger, *, installation, author):
    active, _ = ledger.reservation()
    require(active and active["state"] == "published" and active["operation_key"] == plan["operation_key"],
            "unrecorded_publication")
    receipt = Published(**active["publication"])
    require((receipt.repository_id, receipt.installation_id, receipt.author_id) ==
            (plan["repository_id"], installation, author), "writer_changed")
    return receipt


def branch_evidence(tree, head, installation, author):
    return {"tree": tree, "head": head, "installation_id": installation, "author_id": author}


def provisional(get, active, initial, app):
    """Reconcile a killed PR POST by readback. Never adopt a branch by name alone."""
    target = initial["target"]
    key = active["operation_key"]
    matches = [pr for pr in initial["prs"] if pr.head == PREFIX + key]
    require(len(matches) == 1, "pr_unknown")
    pr = matches[0]
    require(active["repository_id"] == pr.head_repository_id == target.repository_id
            and pr.author_id == app["bot_id"] and pr.base == target.branch
            and pr.base_sha == target.revision, "unverified_author")
    head = sha(pr.head_sha)
    commit = get(f"/repos/{target.repository}/git/commits/{head}")
    tree = sha(commit["tree"]["sha"])
    binding = branch_evidence(tree, head, app["installation_id"], pr.author_id)
    require(commit["sha"] == head and [p["sha"] for p in commit["parents"]] == [target.revision]
            and active["evidence_digest"] == mc.digest(binding), "branch_changed")
    # publish() still re-verifies the ref, tree, paths, PR and operation before saving a receipt.
    return Published(key, target.repository_id, pr.number, **binding)


def publish(plan, ledger, *, read, request, installation, author, clock=time.time, issue=None, rebuild=prepare,
            issue_record=None, candidate_proof=None):
    """Publish once; an interrupted write can only be reconciled by exact independent reads."""
    validate(plan, int(clock()))
    operation = plan["operation_key"]
    repo_id = plan["repository_id"]
    branch = PREFIX + operation
    prefix = "/repos/" + plan["repository"]
    ref = "refs/heads/" + branch
    require(plan["default_branch"] != branch and all(type(v) is int and v > 0 for v in (author, installation)),
            "unexpected_writer")
    from maintenance_state import link

    association = None
    if plan["change_class"] in ("repair", "acceptance"):
        require(issue_record and issue == issue_record["issue_number"], "issue_claim_required")
        association = link(issue_record, plan["change_class"])
    require((plan["change_class"] == "repair") == (candidate_proof is not None), "candidate_proof_required")
    record, fence = ledger.reservation()
    if record:
        require(record["operation_key"] == operation and record["repository_id"] == repo_id, "another_claim")
        fence = record["fence"]

    def advance(state, evidence):
        nonlocal record
        record = delivery_transition(ledger, repository_id=repo_id, operation_key=operation, claimant=CLAIMANT,
                                     fence=fence, expected_version=record["version"] if record else 0,
                                     state=state, evidence_digest=mc.digest(evidence),
                                     publication=evidence if state == "published" else None,
                                     **({"link": association} if state == "claimed" and association else {}))

    def fresh(owned=None):
        current = read()
        now = int(clock())
        validate(plan, now)
        result = rebuild(**{**current, "owned": owned}, now=now)
        require(result and key(result.plan) == operation and
                {p: mc.digest(b) for p, b in result.files.items()} ==
                {r["path"]: r["after"] for r in plan["paths"]}, "stale_publication")
        target = current["target"]
        require(git_tree(target.items, {}) == plan["tree"], "incomplete_base_tree")
        tree = git_tree(target.items, result.files)
        require(not candidate_proof or candidate_proof["tree"] == tree, "candidate_tree_changed")
        return result, tree

    def get(path):
        return request("GET", prefix + path)

    def head():
        refs = get("/git/matching-refs/heads/" + branch)
        if refs == []:
            return None
        require(len(refs) == 1 and refs[0]["ref"] == ref and refs[0]["object"]["type"] == "commit", "ambiguous_ref")
        return sha(refs[0]["object"]["sha"])

    def commit(identity, tree):
        data = get("/git/commits/" + identity)
        require(not candidate_proof or identity == candidate_proof["head"], "candidate_identity_changed")
        require(data["sha"] == identity and data["tree"]["sha"] == tree and
                [p["sha"] for p in data["parents"]] == [plan["base"]], "candidate_changed")

    if record and record["state"] == "published":
        receipt = published(plan, ledger, installation=installation, author=author)
        _, tree = fresh(receipt)
        require(receipt.head == head() and tree == receipt.tree, "stale_publication")
        commit(receipt.head, tree)
        return receipt
    if not record:
        fresh()
        require(head() is None, "unowned_ref")
        advance("claimed", {"operation": operation})
    if record["state"] == "claimed":
        proposal, tree = fresh()
        require(not proposal.existing and not head(), "preexisting_branch")
        advance("intent", {"tree": tree, "base": plan["base"]})
        created = request("POST", prefix + "/git/trees", {"base_tree": plan["tree"], "tree": [
            {"path": p, "mode": "100644", "type": "blob", "content": b.decode("utf-8")}
            for p, b in sorted(proposal.files.items())]})
        require(created["sha"] == tree, "tree_mismatch")
        details = {"message": "Apply reviewed F03 proposal " + operation}
        if candidate_proof:
            from maintenance_candidate import metadata
            details = metadata(candidate_proof)
        response = request("POST", prefix + "/git/commits", {"tree": tree, "parents": [plan["base"]], **details})
        candidate = sha(response["sha"])
        commit(candidate, tree)
        fresh()
        require(head() is None, "branch_race")
        try:
            request("POST", prefix + "/git/refs", {"ref": ref, "sha": candidate})
        except Exception:
            pass
        require(head() == candidate, "branch_unknown")
        commit(candidate, tree)
        advance("branch", branch_evidence(tree, candidate, installation, author))
    require(record["state"] in ("branch", "pr_intent"), "write_outcome_unknown")
    candidate = head()
    require(candidate, "branch_missing")
    tree = sha(get("/git/commits/" + candidate)["tree"]["sha"])
    binding = branch_evidence(tree, candidate, installation, author)
    require(record["evidence_digest"] == mc.digest(binding), "branch_changed")
    commit(candidate, tree)
    if record["state"] == "branch":
        require(fresh()[1] == tree and head() == candidate, "candidate_changed")
        advance("pr_intent", binding)
        body = "F03 proposal " + operation + ". Normal receiving checks and protections apply."
        if issue is not None:
            require(type(issue) is int and issue > 0, "invalid_reference")
            body += f"\n\nRefs #{issue}."
        require(fresh()[1] == tree and head() == candidate, "candidate_changed")
        try:
            request("POST", prefix + "/pulls", {"title": "Apply reviewed maintenance changes",
                    "body": body, "base": plan["default_branch"], "head": branch})
        except Exception:
            pass
    # No retry when a POST times out or an earlier run persisted intent.
    matching = [p for p in read()["prs"] if p.head == branch]
    require(len(matching) == 1, "pr_unknown")
    receipt = Published(operation, repo_id, matching[0].number, candidate, tree, installation, author)
    require(fresh(receipt)[1] == tree and head() == candidate, "pr_changed")
    advance("published", asdict(receipt))
    return receipt


def app_operation(pr, plan, ledger, *, installation, author, verified):
    """Only an independent observer can bind a guarded upgrade to the actual App."""
    from pr_automerge_guard import VerifiedAppOperation

    receipt = published(plan, ledger, installation=installation, author=author)
    require(plan["change_class"] == "upgrade" and pr["user"]["id"] == receipt.author_id
            and pr["number"] == receipt.number and pr["head"]["sha"] == receipt.head
            and pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"] == receipt.repository_id
            and pr["base"]["sha"] == plan["base"] and pr["base"]["ref"] == plan["default_branch"]
            and pr["head"]["ref"] == PREFIX + receipt.operation_key, "invalid_app_candidate")
    proof = verified(receipt)
    require(proof["installation_id"] == installation and proof["tree"] == receipt.tree
            and proof["operation_key"] == receipt.operation_key and proof["reviewer_id"] != author
            and proof["checked_head"] == proof["reviewed_head"] == receipt.head, "stale_checks_or_review")
    return VerifiedAppOperation(plan["repository"], installation, pr["user"]["node_id"], pr["node_id"],
                                receipt.number, plan["base"], receipt.head, receipt.operation_key,
                                plan["change_class"], proof["checked_head"], proof["reviewed_head"])


def observe(session, rule):
    session.verify()
    get = session.get
    repo = rule["repository"]
    registry = mc.load("registry/repositories.json")["repositories"]
    _, states = inventory.discover(get, registry)
    require(states.get(repo) == "eligible", "inventory_hold")
    entry, = (e for e in registry if e["repository"] == repo)
    defaults = inventory.source(get, inventory.DEFAULTS, inventory.DEFAULTS_ID, "main", defaults=True)
    target = inventory.inspect_target(get, entry, defaults)
    require(rollout.target_rule(session.config, target) == rule, "target_changed")
    packages = inventory.packages(get, target, session.record["packages"][str(target.repository_id)])
    receipt = adoption.receiving(get, session.config, rule, target, entry)
    gates = set(session.record["gates"]) - {"receiving_checks", "reviewed_ownership"}
    if receipt:
        gates.update(rollout.GATES["maintain"])
    proof = rollout.Observation(target.repository_id, target.revision, target.tree,
                                mc.digest(session.config), session.now(), frozenset(gates), receipt)
    return dict(target=target, entry=entry, state=states[repo], config=session.config, observation=proof,
                prs=open_prs(get, target), packages=packages)


def retire(ledger, active, get, current):
    """Require successful receiving checks on the exact integration and the current tip."""
    target, receipt = current["target"], current["observation"].receipt
    saved = Published(**active["publication"])
    require(receipt and receipt["all_passed"] is True and receipt["event"] == "push"
            and receipt["revision"] == target.revision and saved.repository_id == target.repository_id,
            "receiving_required")
    prefix = "/repos/" + target.repository
    pr = get(prefix + "/pulls/" + str(saved.number))
    require(pr["number"] == saved.number and pr["merged"] is True and pr["state"] == "closed"
            and pr["user"]["id"] == saved.author_id and pr["base"]["ref"] == target.branch
            and pr["base"]["repo"]["id"] == pr["head"]["repo"]["id"] == target.repository_id
            and pr["head"]["sha"] == saved.head and pr["head"]["ref"] == PREFIX + saved.operation_key,
            "unverified_integration")
    merge = sha(pr["merge_commit_sha"])
    commit = get(prefix + "/git/commits/" + merge)
    require(commit["sha"] == merge and commit["tree"]["sha"] == saved.tree, "merge_tree_changed")
    integrated = receipt
    if target.revision != merge:
        compare = get(prefix + "/compare/" + merge + "..." + target.revision)
        require(compare["status"] == "ahead" and compare["merge_base_commit"]["sha"] == merge, "not_received")
        # A later green tip cannot vouch for M or grant it additional capabilities.
        defaults = inventory.source(get, inventory.DEFAULTS, inventory.DEFAULTS_ID, "main", defaults=True)
        entry, config = current["entry"], current["config"]
        source = inventory.inspect_target(get, entry, defaults, integration=(target.revision, merge, saved.tree))
        integrated = adoption.receiving(get, config, rollout.target_rule(config, source), source, entry)
    require(integrated and integrated["revision"] == merge and integrated["event"] == "push"
            and integrated["all_passed"] is True, "integration_receiving_required")
    if ledger.cycle:
        ledger.received = {"producer": integrated["producer"], "job": "deliver", "modules": integrated["modules"]}
    return delivery_transition(ledger, **{k: active[k] for k in ("repository_id", "operation_key", "claimant", "fence")},
                               state="retired", expected_version=active["version"],
                               evidence_digest=mc.digest({"merge": merge, "receipt": integrated, "tip": mc.digest(receipt)}))


def deliver_repair(session, contract, initial, ledger, read, owned, item):
    import maintenance_candidate as candidate

    record = candidate.current(ledger, item)
    proof = ledger.history(record)["candidate"]

    def rebuild(*, now, owned=None, **current):
        require(candidate.resume(session.get, contract) == item and candidate.current(ledger, item) == record,
                "issue_changed")
        before, files = candidate.reconstruct(session.get, current["target"], record, proof, contract)
        return issue_proposal(current, contract, "repair", files, before=before, evidence=mc.digest(proof),
                              now=now, owned=owned)
    proposal = rebuild(**initial, now=session.now(), owned=owned)
    app = session.record["apps"]["writer"]
    with session.api("writer", item["repository_id"], proposal) as api:
        return publish(proposal.plan, ledger, read=read, request=api.request, clock=session.now,
                       installation=app["installation_id"], author=app["bot_id"], rebuild=rebuild,
                       issue=item["issue_number"], issue_record=record, candidate_proof=proof)


def deliver_acceptance(session, contract, initial, ledger, read, owned, record):
    """The verifier must have separately bound a received repair. Never amend it."""
    import issue_lifecycle_github as github
    import maintenance_completion as completion

    app = session.record["apps"]["writer"]

    def rebuild(*, now, owned=None, **current):
        target = completion.receiving_target(current["target"], contract)
        report = github.verify_consumer(session.get, contract["policy"], ledger, record, target, app, committed=False)
        return issue_proposal(current, contract, "acceptance", report["files"], now=now, owned=owned,
                              evidence=mc.digest(report["criteria"]))

    proposal = rebuild(**initial, now=session.now(), owned=owned)
    with session.api("writer", record["repository_id"], proposal) as api:
        return publish(proposal.plan, ledger, read=read, request=api.request, clock=session.now,
                       installation=app["installation_id"], author=app["bot_id"], rebuild=rebuild,
                       issue=record["issue_number"], issue_record=record)


def deliver(session, rule):
    def read():
        return observe(session, rule)
    app = session.record["apps"]["writer"]
    repo_id = rule["repository_id"]
    initial = read()
    with session.ledger(repo_id) as ledger:
        active, _ = ledger.reservation()
        owned = None
        if active and active["state"] == "pr_intent":
            owned = provisional(session.get, active, initial, app)
        if active and active["state"] in {"published", "merge_intent"}:
            owned = Published(**active["publication"])
            require(owned.installation_id == app["installation_id"] and owned.author_id == app["bot_id"],
                    "writer_changed")
            if not any(pr.number == owned.number for pr in initial["prs"]):
                return retire(ledger, active, session.get, initial)
            require(active["state"] != "merge_intent", "merge_requires_reconciliation")
        rebuild = prepare
        contract = session.record.get("issues", {}).get(str(repo_id))
        if contract and contract.get("bootstrap"):
            from functools import partial
            rebuild = partial(bootstrap, contract)
        elif contract:
            import maintenance_candidate as candidate
            item = candidate.resume(session.get, contract, closed=True)
            ledger.item = item
            record = candidate.current(ledger, item, waiting=True)
            if not record or record["state"] in {"ready", "implementing", "reviewing"}:
                require(not active, "unbound_reservation")
                return None  # The agent may not have started or captured its result yet.
            history = ledger.history(record)
            if record["state"] == "awaiting_pr":
                if "candidate" not in history or (not active and "repair" in history):
                    require(not active, "missing_proof")
                    return None
                return deliver_repair(session, contract, initial, ledger, read, owned, item)
            if record["state"] == "awaiting_receiving" and (active or "acceptance" not in history):
                return deliver_acceptance(session, contract, initial, ledger, read, owned, record)
            return None
        proposal = rebuild(**initial, now=session.now(), owned=owned)
        if proposal is None:
            require(not active, "pending_reservation")
            return None
        with session.api("writer", repo_id, proposal) as api:
            saved = publish(proposal.plan, ledger, read=read, request=api.request, clock=session.now,
                            installation=app["installation_id"], author=app["bot_id"], rebuild=rebuild)
            review = session.record.get("upgrade_reviews", {}).get(str(repo_id))
            if review and owned and proposal.plan["change_class"] == "upgrade":
                from maintenance_upgrade import handoff
                handoff(session, api, ledger, read, proposal, saved, review)
            return saved


def scheduled(session):
    for rule in session.targets:
        deliver(session, rule)
