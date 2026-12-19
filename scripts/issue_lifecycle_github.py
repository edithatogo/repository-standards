"""Native GitHub observation, candidate binding, and evidence-gated issue closure."""

from __future__ import annotations

import re
import subprocess

import maintenance_completion as completion
from issue_lifecycle import (
    ACCEPTANCE_PATH, LifecycleError, digest, hexadecimal, issue_digest,
    positive, require, same_version, transition, validate_policy,
    validate_snapshot, validate_work_item,
)


def _pages(get, path, *, limit=1000):
    rows = []
    for page in range(1, limit // 100 + 2):
        batch = get(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        require(type(batch) is list and len(batch) <= 100
                and all(type(row) is dict for row in batch), "incomplete_inventory")
        rows.extend(batch)
        require(len(rows) <= limit, "inventory_limit")
        if len(batch) < 100:
            return rows
    raise LifecycleError("incomplete_inventory")


def _snapshot(get, policy, number):
    prefix = "/repos/" + policy["repository"]
    issue = get(prefix + f"/issues/{number}")
    require(type(issue) is dict and issue.get("number") == number
            and positive(issue.get("id")) and "pull_request" not in issue
            and issue.get("repository_url") == "https://api.github.com" + prefix,
            "wrong_issue")
    require(issue.get("body") is None or type(issue["body"]) is str, "invalid_issue_body")
    count = issue.get("comments")
    require(type(count) is int and 0 <= count <= policy["max_comments"], "incomplete_comments")
    comments = _pages(get, prefix + f"/issues/{number}/comments", limit=policy["max_comments"])
    require(len(comments) == count, "incomplete_comments")
    require(all(comment.get("issue_url") == "https://api.github.com" + prefix + f"/issues/{number}"
                and type(comment.get("user")) is dict
                and (comment.get("body") is None or type(comment["body"]) is str)
                for comment in comments), "wrong_comment_issue")
    require(type(issue.get("labels")) is list
            and all(type(label) is dict and type(label.get("name")) is str
                    for label in issue["labels"]), "invalid_labels")
    result = {
        "schema_version": 1, "repository": policy["repository"],
        "repository_id": policy["repository_id"], "issue_id": issue["id"],
        "issue_number": number, "state": issue.get("state"),
        "updated_at": issue.get("updated_at"), "title": issue.get("title"),
        "body": issue.get("body") or "", "labels": sorted(label["name"] for label in issue["labels"]),
        "comments": sorted([{
            "id": comment.get("id"), "user_id": comment.get("user", {}).get("id"),
            "updated_at": comment.get("updated_at"), "body": comment.get("body") or "",
        } for comment in comments], key=lambda row: row["id"] if positive(row["id"]) else 0),
    }
    return validate_snapshot(result, policy)


def observe_issue(get, policy, number, *, branch="main"):
    """Read a complete bounded issue twice, including every comment."""
    validate_policy(policy)
    require(positive(number), "invalid_issue_number")
    repo = get("/repos/" + policy["repository"])
    require(type(repo) is dict and repo.get("id") == policy["repository_id"]
            and repo.get("full_name") == policy["repository"]
            and repo.get("private") is False and repo.get("archived") is False
            and repo.get("disabled") is False and repo.get("default_branch") == branch,
            "repository_ineligible")
    first = _snapshot(get, policy, number)
    second = _snapshot(get, policy, number)
    require(first == second, "issue_changed")
    return second


def _candidate_version(pr, policy, number):
    """Fields which determine a candidate's identity, diff, and issue linkage."""
    require(type(pr) is dict and positive(pr.get("id")) and pr.get("number") == number
            and pr.get("state") == "open" and type(pr.get("head")) is dict
            and type(pr.get("base")) is dict and type(pr["base"].get("repo")) is dict
            and pr["base"]["repo"].get("id") == policy["repository_id"]
            and hexadecimal(pr["head"].get("sha"), 40)
            and hexadecimal(pr["base"].get("sha"), 40)
            and type(pr["base"].get("ref")) is str and pr["base"]["ref"]
            and (pr.get("body") is None or type(pr["body"]) is str), "invalid_candidate_inventory")
    count = pr.get("changed_files")
    # GitHub exposes at most 3,000 files for one pull request. A larger diff
    # cannot prove absence of overlap and must hold dispatch.
    require(type(count) is int and 0 <= count <= 3000, "incomplete_candidate_files")
    return (pr["id"], number, pr["head"]["sha"], pr["base"]["sha"],
            pr["base"]["ref"], pr.get("body") or "", count)


def links_issue(body, repo, issue):
    """Same candidate exclusion during enrollment and at each publication boundary."""
    require(body is None or type(body) is str, "invalid_candidate_inventory")
    number = str(issue)
    repository = re.escape(repo)
    references = (r"#" + number, repository + r"#" + number,
                  r"https?://github\.com/" + repository + r"/issues/" + number)
    return re.search(r"(?<![\w./-])(?:" + "|".join(references) + r")(?![\w])",
                     body or "", flags=re.IGNORECASE) is not None


def conflicting_candidates(get, policy, item):
    """Detect overlapping open PRs before dispatch; an existing candidate is reused."""
    validate_work_item(item, policy)
    owned = set(item["owned_paths"])
    if item["schema_version"] == 2:
        # The selected plan remains controller-owned, but another PR changing it
        # still conflicts with this native cycle's exclusive work package.
        owned.add(item["execution"]["plan_path"])
    root = "/repos/" + policy["repository"]
    pulls = _pages(get, root + "/pulls?state=open")
    require(all(positive(pr.get("number")) for pr in pulls)
            and len({pr["number"] for pr in pulls}) == len(pulls), "invalid_candidate_inventory")
    conflicts = []
    for pr in pulls:
        path = root + f"/pulls/{pr['number']}"
        detail = get(path)
        before = _candidate_version(detail, policy, pr["number"])
        files = _pages(get, path + "/files", limit=3000)
        require(len(files) == detail["changed_files"], "incomplete_candidate_files")
        require(all(type(row.get("filename")) is str and row["filename"]
                    and (row.get("previous_filename") is None
                         or (type(row["previous_filename"]) is str and row["previous_filename"]))
                    for row in files)
                and len({row["filename"] for row in files}) == len(files), "invalid_candidate_inventory")
        require(_candidate_version(get(path), policy, pr["number"]) == before, "candidate_changed")
        paths = {row["filename"] for row in files}
        previous = {row.get("previous_filename") for row in files}
        overlap = bool(owned & (paths | previous))
        linked = links_issue(detail.get("body"), policy["repository"], item["issue_number"])
        if overlap or linked or pr["number"] == item["existing_pr"]:
            conflicts.append(pr["number"])
    # Existing work is never dispatched again, even if its head happens to match.
    if item["existing_pr"] is not None and item["existing_pr"] not in {pr["number"] for pr in pulls}:
        raise LifecycleError("existing_candidate_unavailable")
    return conflicts


def _oracle_scope(policy, target):
    if target is None:
        require(policy["repository"] == completion.REPO
                and policy["repository_id"] == completion.REPO_ID, "source_oracle_scope")
        return "main"
    require(isinstance(target, completion.ReceivingTarget)
            and target.repository == policy["repository"] != completion.REPO
            and target.repository_id == policy["repository_id"] != completion.REPO_ID, "source_oracle_scope")
    return target.branch


def writer_publication(get, database, record, target, app, kind):
    """Discover the PR only from the independently read, issue-linked writer journal."""
    from maintenance_delivery import PREFIX, Published

    history = database.history(record)
    saved = Published(**history[kind])
    require(saved.installation_id == app["installation_id"] and saved.author_id == app["bot_id"]
            and saved.repository_id == record["repository_id"] == target.repository_id
            and target.repository_id in app["repository_ids"], "wrong_writer")
    commit = get(target.root + "/git/commits/" + saved.head)
    require(commit["sha"] == saved.head and commit["tree"]["sha"] == saved.tree, "wrong_published_tree")
    if kind == "repair":
        require(saved.head == history["candidate"]["head"] and saved.tree == history["candidate"]["tree"],
                "wrong_candidate_proof")
    pr = get(target.root + f"/pulls/{saved.number}")
    require(pr["number"] == saved.number and pr["user"]["id"] == saved.author_id
            and pr["head"]["sha"] == saved.head and pr["head"]["ref"] == PREFIX + saved.operation_key
            and pr["base"]["ref"] == target.branch
            and all(completion.same_repo(pr[k]["repo"], target) for k in ("head", "base")), "wrong_publication")
    return saved


def bind_candidate(get, policy, database, record, number=None, *, now, allow_merged_native=False,
                   target=None, app=None):
    """Bind a PR created by the existing writer to the exact reviewed candidate tree."""
    _persisted_record(database, record)
    item = validate_work_item(record["work_item"], policy)
    branch = _oracle_scope(policy, target)
    if target:
        require(number is None and item["schema_version"] == 2 and allow_merged_native is True,
                "writer_receipt_required")
        number = writer_publication(get, database, record, target, app, "repair").number
    require(type(allow_merged_native) is bool, "invalid_candidate_binding_mode")
    require(record["state"] == "awaiting_pr" and positive(number), "candidate_not_ready")
    require(same_version(item["snapshot"], observe_issue(get, policy, item["issue_number"], branch=branch)),
            "issue_changed")
    prefix = "/repos/" + policy["repository"]
    pr = get(prefix + f"/pulls/{number}")

    def identity(candidate):
        require(type(candidate) is dict and type(candidate.get("head")) is dict
                and type(candidate.get("base")) is dict
                and type(candidate["head"].get("repo")) is dict
                and type(candidate["base"].get("repo")) is dict, "invalid_candidate")
        return (candidate.get("number"), candidate.get("state"), candidate.get("merged"),
                candidate.get("merge_commit_sha"), candidate["head"].get("sha"),
                candidate["head"]["repo"].get("id"), candidate["base"]["repo"].get("id"),
                candidate["base"].get("ref"))

    before = identity(pr)
    received = (allow_merged_native and item["schema_version"] == 2
                and pr.get("state") == "closed" and pr.get("merged") is True
                and hexadecimal(pr.get("merge_commit_sha"), 40))
    require(pr.get("number") == number and (pr.get("state") == "open" or received)
            and pr["head"]["repo"].get("id") == policy["repository_id"]
            and pr["base"]["repo"].get("id") == policy["repository_id"]
            and pr["base"].get("ref") == branch
            and hexadecimal(pr["head"].get("sha"), 40), "invalid_candidate")
    if item["schema_version"] == 2:
        native = record["receipt"]
        require(native.get("executor") == "conductor_cycle"
                and native.get("work_item_sha256") == digest(item)
                and hexadecimal(native.get("cycle_binding_sha256"), 64),
                "native_cycle_receipt_required")
        require(hexadecimal(native.get("candidate_head"), 40)
                and pr["head"]["sha"] == native["candidate_head"],
                "candidate_head_mismatch")
    commit = get(prefix + "/git/commits/" + pr["head"]["sha"])
    require(commit.get("sha") == pr["head"]["sha"]
            and hexadecimal(commit.get("tree", {}).get("sha"), 40)
            and commit["tree"]["sha"] == record["receipt"].get("candidate_tree"), "candidate_tree_mismatch")
    if allow_merged_native:
        require(identity(get(prefix + f"/pulls/{number}")) == before, "candidate_changed")
        require(same_version(item["snapshot"], observe_issue(get, policy, item["issue_number"], branch=branch)),
                "issue_changed")
        if target:
            writer_publication(get, database, record, target, app, "repair")
    receipt = {**record["receipt"], "event": "candidate_bound", "pr": number, "head": pr["head"]["sha"]}
    if received:
        # This observation only recovers a missed binding wake-up. The existing
        # receiving and whole-issue oracle remains the sole closure authority.
        receipt.update(event="received_candidate_bound", observed_merge_sha=pr["merge_commit_sha"])
    if target:
        require(received, "repair_not_received")
        # A separate verifier freezes the complete proof, not the model or publisher.
        report = verify_consumer(get, policy, database, record, target, app, committed=False)
        receipt.update(declaration_sha256=report["declaration_sha256"],
                       repair_checks_sha256=digest(report["criteria"]))
    record = transition(database, record, "awaiting_receiving", receipt, now)
    return {"outcome": "bound", "record": record, "write_authorized": False, "close_authorized": False}


DECLARATION_FIELDS = {
    "schema_version", "repository_id", "issue_id", "issue_number", "issue_digest",
    "issue_updated_at", "coverage", "track", "external_gates", "criteria",
}


def validate_declaration(declaration, policy, *, target=None):
    require(type(declaration) is dict and set(declaration) == DECLARATION_FIELDS
            and type(declaration["schema_version"]) is int and declaration["schema_version"] == 1
            and declaration["repository_id"] == policy["repository_id"]
            and positive(declaration["issue_id"]) and positive(declaration["issue_number"])
            and hexadecimal(declaration["issue_digest"]) and declaration["coverage"] == "whole_issue"
            and type(declaration["track"]) is str
            and re.fullmatch(r"[A-Za-z0-9_-]{1,120}", declaration["track"])
            and declaration["external_gates"] == [], "invalid_closure_declaration")
    criteria = declaration["criteria"]
    require(type(criteria) is list and 1 <= len(criteria) <= 8, "invalid_closure_declaration")
    for criterion in criteria:
        completion.task_valid(criterion, target=target)
        require(criterion["issue"] == declaration["issue_number"], "wrong_criterion_issue")
    require(len({c["id"] for c in criteria}) == len(criteria)
            and len({c["line"] for c in criteria}) == len(criteria), "invalid_closure_declaration")
    return declaration


def verify_closure(get, policy, revision, declaration, *, ancestor, blob, closed_readback=False, target=None):
    """Use the existing native source oracle; model statements never prove completion."""
    result = {"schema_version": 1, "outcome": "held", "write_authorized": False,
              "close_authorized": False, "operational_acceptance_verified": False}
    try:
        validate_policy(policy)
        branch = _oracle_scope(policy, target)
        validate_declaration(declaration, policy, target=target)
        require(hexadecimal(revision, 40) and (not target or target.revision == revision)
                and completion.current(get, revision, target=target), "stale_main")
        snapshot = observe_issue(get, policy, declaration["issue_number"], branch=branch)
        require(snapshot["state"] == ("closed" if closed_readback else "open")
                and snapshot["issue_id"] == declaration["issue_id"]
                and issue_digest(snapshot) == declaration["issue_digest"]
                and (closed_readback or snapshot["updated_at"] == declaration["issue_updated_at"]),
                "issue_changed")
        require(not {label.casefold() for label in snapshot["labels"]}
                & {label.casefold() for label in policy["blocked_labels"]}
                and snapshot["title"].strip().casefold() != "dependency dashboard", "continuing_issue")
        # Whole-issue scope is explicitly declared in reviewed source. Exact checkbox
        # coverage rejects omitted subcriteria; prose/operational trackers remain held.
        lines = re.findall(r"^\s*[-*] \[[ xX]\] (.+)$", snapshot["body"], flags=re.MULTILINE)
        require(lines and len(lines) == len(set(lines))
                and set(lines) == {c["line"] for c in declaration["criteria"]}, "partial_issue_coverage")
        rows, verified = [], {}
        for criterion in declaration["criteria"]:
            key = digest({k: criterion[k] for k in ("pr", "head", "paths", "pr_checks", "receiving_checks")})
            if key not in verified:
                verified[key] = completion.verify_source(get, ancestor, blob, revision, criterion, target=target)
            source = verified[key]
            rows.append({**{k: criterion[k] for k in ("id", "pr", "head")}, **source})
        require(snapshot == observe_issue(get, policy, declaration["issue_number"], branch=branch), "issue_changed")
        if closed_readback:
            metadata = get((target.root if target else completion.ROOT) + f"/issues/{snapshot['issue_number']}")
            require(metadata.get("id") == snapshot["issue_id"] and metadata.get("state") == "closed"
                    and metadata.get("state_reason") == "completed"
                    and metadata.get("updated_at") == snapshot["updated_at"], "closure_not_observed")
        require(completion.current(get, revision, target=target), "stale_main")
        result.update(outcome="verified", repository_id=policy["repository_id"],
                      issue_id=snapshot["issue_id"], issue_number=snapshot["issue_number"],
                      issue_digest=issue_digest(snapshot), issue_updated_at=snapshot["updated_at"],
                      revision=revision, track=declaration["track"], criteria=rows,
                      declaration_sha256=digest(declaration), snapshot=snapshot,
                      closed_readback=closed_readback)
    except (LifecycleError, completion.Hold) as error:
        result["reason"] = str(error)
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RecursionError):
        result["reason"] = "native_evidence_unavailable"
    return result


def source_readers(get, policy, *, target=None):
    _oracle_scope(policy, target)
    root = target.root if target else completion.ROOT
    cache = {}
    def ancestor(first, last):
        if first == last:
            return True
        compare = get(root + "/compare/" + first + "..." + last)
        return (compare.get("status") in ("ahead", "identical")
                and compare.get("base_commit", {}).get("sha") == first
                and compare.get("merge_base_commit", {}).get("sha") == first)
    def blob(revision, path):
        return completion.reviewed_tree_blob(get, cache, revision, path, target=target)
    return ancestor, blob


def verify_consumer(get, policy, database, record, target, app, *, committed, closed=False):
    """Reconstruct whole-issue proof independently. No new instructions from GitHub."""
    from issue_lifecycle import source_checklist
    import maintenance_capabilities as mc
    from maintenance_candidate import read_blob
    from maintenance_state import oid

    _oracle_scope(policy, target)
    _persisted_record(database, record)
    item = validate_work_item(record["work_item"], policy)
    history = database.history(record)
    repair = writer_publication(get, database, record, target, app, "repair")
    snapshot = item["snapshot"]
    require(item["schema_version"] == 2 and all(c["kind"] == "source" for c in item["acceptance"])
            and source_checklist(snapshot["body"]) == {c["description"] for c in item["acceptance"]},
            "unsupported_issue")
    paths = sorted(history["candidate"]["files"])
    declaration = {**{k: item[k] for k in ("repository_id", "issue_id", "issue_number", "issue_digest", "track")},
        "schema_version": 1, "issue_updated_at": snapshot["updated_at"], "coverage": "whole_issue",
        "external_gates": [], "criteria": [
            {"id": c["id"], "issue": item["issue_number"], "line": c["description"],
             "pr": repair.number, "head": repair.head, "paths": paths,
             "pr_checks": target.keys("pull_request"), "receiving_checks": target.keys("push")}
            for c in item["acceptance"]]}
    path = mc.managed_path("issue_evidence_create_only") + f"/{item['issue_id']}.json"
    raw = mc.canonical(declaration) + b"\n"
    ancestor, blob = source_readers(get, policy, target=target)
    revision = target.revision
    require(all(blob(repair.head, p) == oid("blob", text.encode())
                for p, text in history["candidate"]["files"].items()), "unreviewed_source")
    report = verify_closure(get, policy, revision, declaration, ancestor=ancestor, blob=blob,
                            closed_readback=closed, target=target)
    require(report["outcome"] == "verified", "receiving_not_verified")
    if record["state"] != "awaiting_pr":
        receipt = record["receipt"]
        _report_matches(report, item, receipt, closed=closed)
        require(report["declaration_sha256"] == receipt["declaration_sha256"]
                and digest(report["criteria"]) == receipt["repair_checks_sha256"]
                and all(row["merged_revision"] == receipt["observed_merge_sha"] for row in report["criteria"]),
                "receiving_proof_changed")
    if not committed:
        require(not closed and record["state"] in ("awaiting_pr", "awaiting_receiving"), "invalid_verifier_state")
        return {**report, "files": {path: raw}}
    require(record["state"] != "awaiting_pr", "unbound_candidate")
    followup = writer_publication(get, database, record, target, app, "acceptance")
    require(repair.number != followup.number and repair.head != followup.head
            and read_blob(get, target.repository, blob(revision, path)) == raw, "wrong_declaration")
    task = dict(declaration["criteria"][0], id="acceptance", pr=followup.number, head=followup.head, paths=[path])
    evidence = completion.verify_source(get, ancestor, blob, revision, task, target=target)
    require(evidence["merged_revision"] != receipt["observed_merge_sha"]
            and ancestor(receipt["observed_merge_sha"], followup.head)
            and completion.current(get, revision, target=target), "stale_declaration")
    if record["state"] in ("closure_ready", "closing", "closure_unknown", "closed"):
        require(receipt["acceptance_sha256"] == digest(evidence), "acceptance_changed")
    return {**report, "acceptance": evidence}


def committed_declaration(root, revision, issue_id):
    """Load only a regular file in a committed, later native-checked revision."""
    from merge_conflict_github import decode
    require(hexadecimal(revision, 40) and positive(issue_id), "invalid_manifest_revision")
    def git(*argv):
        return subprocess.check_output(["git", "-C", str(root), *argv],
                                       stderr=subprocess.PIPE, timeout=10)
    entry = git("ls-tree", revision, "--", ACCEPTANCE_PATH).decode().strip()
    require(entry.startswith("100644 blob ") and entry.endswith("\t" + ACCEPTANCE_PATH), "invalid_manifest_file")
    size = git("cat-file", "-s", revision + ":" + ACCEPTANCE_PATH).decode().strip()
    require(size.isdigit() and int(size) <= 256 * 1024, "invalid_manifest_file")
    manifest = decode(git("show", revision + ":" + ACCEPTANCE_PATH))
    require(type(manifest) is dict and set(manifest) == {"schema_version", "issues"}
            and type(manifest["schema_version"]) is int and manifest["schema_version"] == 1
            and type(manifest["issues"]) is list and len(manifest["issues"]) <= 100
            and all(type(row) is dict for row in manifest["issues"]), "invalid_manifest")
    matches = [row for row in manifest["issues"] if row.get("issue_id") == issue_id]
    require(len(matches) == 1, "explicit_closure_declaration_required")
    return matches[0]


def _report_matches(report, item, receipt, *, closed=False):
    require(type(report) is dict and report.get("outcome") == "verified"
            and report.get("closed_readback") is closed
            and all(report.get(key) == item[key] for key in (
                "repository_id", "issue_id", "issue_number", "issue_digest", "track")),
            "closure_evidence_mismatch")
    criteria = report.get("criteria")
    require(type(criteria) is list and len(criteria) == len(item["acceptance"])
            and all(type(row) is dict for row in criteria)
            and {row.get("id") for row in criteria} == {row["id"] for row in item["acceptance"]}
            and all(row["kind"] == "source" for row in item["acceptance"])
            and all(row.get("pr") == receipt.get("pr") and row.get("head") == receipt.get("head")
                    for row in criteria), "partial_work_item_coverage")


def _persisted_record(database, record):
    from remediation_ledger import get_issue
    fresh = get_issue(database, repository_id=record["repository_id"], issue_id=record["issue_id"])
    require(fresh.get("outcome") == "found" and fresh.get("record") == record, "stale_issue_record")
    return record


def reconcile_closure(get, policy, database, record, *, verify, now):
    """Read-only recovery after uncertain PATCH; never repeats or reverses a write."""
    _persisted_record(database, record)
    item = validate_work_item(record["work_item"], policy)
    result = {"outcome": "closure_unknown", "request_attempted": False,
              "request_acknowledged": False, "closure_observed": False,
              "completion_verified": False, "atomic_compare_and_swap": False}
    if record["state"] not in ("closing", "closure_unknown", "closed"):
        return {**result, "outcome": "held", "reason": "no_closure_intent"}
    try:
        report = verify()
        _report_matches(report, item, record["receipt"], closed=True)
        require(report["declaration_sha256"] == record["receipt"].get("declaration_sha256"),
                "closure_declaration_changed")
        receipt = {**record["receipt"], "event": "closure_readback_verified",
                   "verified_revision": report["revision"], "completion_verified": True}
        if record["state"] != "closed":
            record = transition(database, record, "closed", receipt, now)
        result.update(outcome="closed", closure_observed=True, completion_verified=True,
                      record=record, reason="independent_readback_verified")
    except (LifecycleError, ValueError, KeyError, TypeError, OSError, AttributeError):
        result["reason"] = "closure_still_unverified"
    return result


def close_issue(get, patch, policy, database, record, *, verify, verify_closed, now, target=None):
    """Issue-only mutation, at most once per durable claim. REST PATCH has no CAS."""
    _persisted_record(database, record)
    item = validate_work_item(record["work_item"], policy)
    result = {"outcome": "held", "request_attempted": False, "request_acknowledged": False,
              "closure_observed": False, "completion_verified": False,
              "atomic_compare_and_swap": False}
    if not policy["closure_enabled"]:
        return {**result, "reason": "closure_disabled"}
    if record["state"] in ("closing", "closure_unknown", "closed"):
        return {**result, "outcome": "closure_unknown", "reason": "readback_reconciliation_required"}
    require(callable(verify) and callable(verify_closed), "closure_verifier_required")
    require(record["state"] in ("awaiting_receiving", "closure_ready"), "candidate_not_received")
    report = verify()
    _report_matches(report, item, record["receipt"])
    branch = _oracle_scope(policy, target)
    fresh = observe_issue(get, policy, item["issue_number"], branch=branch)
    require(same_version(report["snapshot"], fresh)
            and completion.current(get, report["revision"], target=target), "closure_evidence_stale")
    receipt = {**record["receipt"], "event": "closure_verified", "revision": report["revision"],
               "declaration_sha256": report["declaration_sha256"],
               "criteria_sha256": digest(report["criteria"])}
    if target:
        receipt["acceptance_sha256"] = digest(report["acceptance"])
    if record["state"] == "awaiting_receiving":
        record = transition(database, record, "closure_ready", receipt, now)
    else:
        require(record["receipt"].get("declaration_sha256") == report["declaration_sha256"],
                "closure_declaration_changed")
    receipt = {**receipt, "event": "close_intent_persisted"}
    record = transition(database, record, "closing", receipt, now)
    path = "/repos/" + policy["repository"] + f"/issues/{item['issue_number']}"
    try:
        if target:
            require(verify() == report, "receiving_changed_after_intent")
            _persisted_record(database, record)
        fresh = observe_issue(get, policy, item["issue_number"], branch=branch)
        require(same_version(report["snapshot"], fresh)
                and completion.current(get, report["revision"], target=target), "issue_changed_after_intent")
        result["request_attempted"] = True
        response = patch(path, {"state": "closed", "state_reason": "completed"})
        result["request_acknowledged"] = (
            type(response) is dict and response.get("id") == item["issue_id"]
            and response.get("number") == item["issue_number"]
            and response.get("state") == "closed" and response.get("state_reason") == "completed"
        )
        after = observe_issue(get, policy, item["issue_number"], branch=branch)
        metadata = get(path)
        result["closure_observed"] = (
            after["state"] == "closed" and metadata.get("id") == item["issue_id"]
            and metadata.get("number") == item["issue_number"] and metadata.get("state") == "closed"
            and metadata.get("state_reason") == "completed"
            and metadata.get("updated_at") == after["updated_at"]
        )
        require(result["request_acknowledged"] and result["closure_observed"]
                and issue_digest(after) == item["issue_digest"], "closure_not_observed")
        # The issue readback alone cannot prove receiving checks remain valid.
        # Fetch the entire native source/merge/check proof again after PATCH.
        closed_report = verify_closed()
        _report_matches(closed_report, item, record["receipt"], closed=True)
        require(closed_report["declaration_sha256"] == receipt["declaration_sha256"],
                "closure_declaration_changed")
        require(closed_report["revision"] == report["revision"], "closure_revision_changed")
        result["completion_verified"] = True
        receipt.update(verified_revision=closed_report["revision"],
                       readback_criteria_sha256=digest(closed_report["criteria"]))
    except (LifecycleError, ValueError, OSError, KeyError, TypeError, AttributeError):
        # Even a request which raises may have succeeded remotely. Never retry it.
        result["reason"] = "closure_outcome_unverified"
    result["outcome"] = "closed" if result["completion_verified"] else "closure_unknown"
    receipt.update(event=result["outcome"], **{k: result[k] for k in (
        "request_attempted", "request_acknowledged", "closure_observed", "completion_verified")})
    record = transition(database, record, result["outcome"], receipt, now)
    return {**result, "record": record}
