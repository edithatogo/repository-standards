"""Portable hosted proof: one reviewed Git object, never a copied native state directory."""
import base64
from datetime import UTC, datetime
import time

import conductor_cycle as cycle
import issue_lifecycle as lifecycle
from issue_lifecycle import require
import issue_lifecycle_cycle as bridge
import maintenance_capabilities as mc
from maintenance_state import CLAIMANT, oid
import remediation_ledger

NAME = "Conductor cycle"
EMAIL = "conductor-cycle@users.noreply.github.com"
MESSAGE = "Apply reviewed Conductor unit\n"
GIT_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "TZ": "UTC"}


def timestamp(epoch):
    return datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def checkout(root, target, execution):
    """Public-source-only checkout, with a clean Git environment and no runner credentials."""
    from maintenance_delivery import git_tree

    branch = execution["branch"]
    require(bridge._path(branch) and not branch.startswith("-") and branch != target.branch
            and all(r["type"] == "blob" and r["mode"] in ("100644", "100755") for r in target.items)
            and len(target.items) <= 2000 and sum(r["size"] for r in target.items) <= 2**20
            and git_tree(target.items, {}) == target.tree, "invalid_candidate_source")
    root.mkdir(mode=0o700)

    def git(*args):
        return cycle._git(root, "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                          "-c", "http.followRedirects=false", *args, env=GIT_ENV)

    git("init", "--template=", "--initial-branch=" + branch)
    git("config", "core.hooksPath", "/dev/null")
    git("remote", "add", "origin", "https://github.com/" + target.repository + ".git")
    git("fetch", "--depth=1", "--no-tags", "--no-recurse-submodules", "origin", target.revision)
    require(git("rev-parse", "FETCH_HEAD") == target.revision
            and git("rev-parse", "FETCH_HEAD^{tree}") == target.tree, "source_changed")
    git("reset", "--hard", "FETCH_HEAD")
    cycle._clean_execution_source(root)


def commit_local(root, base):
    """Collapse an unsuccessful checkpoint locally before the final check and review."""
    now = str(int(time.time())) + " +0000"
    env = {**GIT_ENV, **{f"GIT_{role}_{k}": v for role in ("AUTHOR", "COMMITTER")
                         for k, v in {"NAME": NAME, "EMAIL": EMAIL, "DATE": now}.items()}}
    amend = [] if cycle._git(root, "rev-parse", "HEAD") == base else ["--amend", "--reset-author"]
    cycle._git(root, "commit", *amend, "-m", MESSAGE, env=env)


def commit_id(base, tree, epoch):
    require(type(epoch) is int and 0 < epoch < 2**32, "invalid_checkpoint_date")
    ident = f"{NAME} <{EMAIL}> {epoch} +0000"
    raw = f"tree {tree}\nparent {base}\nauthor {ident}\ncommitter {ident}\n\n{MESSAGE}".encode()
    return oid("commit", raw)


def metadata(candidate):
    person = {"name": NAME, "email": EMAIL, "date": timestamp(candidate["epoch"])}
    return {"message": MESSAGE, "author": person, "committer": person}


def validate_portable(candidate, record):
    receipt = record["receipt"]
    require(set(candidate) == {"schema_version", "base", "head", "tree", "epoch", "binding_sha256",
                               "controls_sha256", "qualification_sha256", "files"}
            and candidate["schema_version"] == 1 and record["state"] == "awaiting_pr"
            and receipt["event"] == "native_cycle_candidate_verified"
            and 1 <= receipt["cycle_attempt"] <= record["attempts"] <= 2
            and candidate["base"] == record["source_sha"] and candidate["tree"] == receipt["candidate_tree"]
            and candidate["head"] == receipt["candidate_head"] == commit_id(
                candidate["base"], candidate["tree"], candidate["epoch"])
            and candidate["binding_sha256"] == receipt["cycle_binding_sha256"]
            and all(lifecycle.hexadecimal(candidate[k]) for k in
                    ("binding_sha256", "controls_sha256", "qualification_sha256")), "invalid_portable_proof")
    files = candidate["files"]
    require(type(files) is dict and 2 <= len(files) <= 10 and len(mc.canonical(files)) <= 256*1024
            and all(bridge._path(p) and lifecycle.text(v, 65536, empty=False) and "\0" not in v
                    for p, v in files.items()), "invalid_portable_files")


def capture(root, database, record, adapter):
    """Called only after native candidate_evidence in the original, still-bound job."""
    from conductor_hosted import HostedAdapter

    require(type(adapter) is HostedAdapter, "hosted_only")
    bridge._current(database, record)
    item, head = record["work_item"], record["receipt"]["candidate_head"]
    require(cycle._git(root, "rev-parse", "HEAD") == head, "stale_native_head")
    selected = item["execution"]
    paths = cycle._git(root, "diff", "--no-renames", "--name-only", "-z", item["source_sha"], head,
                       raw=True).decode().split("\0")[:-1]
    require(set(paths) <= set(selected["owned_paths"]) and selected["plan_path"] in paths,
            "invalid_candidate_scope")
    files = {p: cycle._git(root, "cat-file", "blob", head + ":" + p, raw=True).decode() for p in paths}
    candidate = {"schema_version": 1, "base": item["source_sha"], "head": head,
                 "tree": record["receipt"]["candidate_tree"], "files": files,
                 "epoch": int(cycle._git(root, "show", "-s", "--format=%ct", head)),
                 "binding_sha256": record["receipt"]["cycle_binding_sha256"],
                 "controls_sha256": mc.digest(selected),
                 "qualification_sha256": adapter.bind_runtime(root)["qualification"]}
    validate_portable(candidate, record)
    return database.save_candidate(record, candidate)


def execute(root, state, database, item, policy, adapter, *, observe, conflicts, now):
    """Never restart a consumed unit. Only the original job has the native locator."""
    adapter.bind_runtime(root)
    claim = lifecycle.claim(database, item, policy, claimant=CLAIMANT, now=now())
    record = claim["record"]
    require(claim["outcome"] in ("reserved", "idempotent") and record["state"] == "ready"
            and record["receipt"] is None, "unresolved_prior_execution")
    kwargs = dict(observe=observe, candidate_conflicts=conflicts, now=now)
    result = bridge.execute_cycle(root, database, record, policy, state, adapter=adapter,
                                  check_runner=adapter.check, **kwargs)
    require(result["outcome"] == "candidate", "incomplete_candidate")
    checked = bridge.reconcile_cycle(root, database, result["record"], policy, state, hosted=adapter, **kwargs)
    require(checked["outcome"] == "candidate" and checked["cycle_evidence"] == result["cycle_evidence"],
            "inconsistent_candidate")
    return capture(root, database, checked["record"], adapter)


def resume(get, contract, *, closed=False):
    """Reconstruct the original item only from matching live issue content and reviewed policy."""
    import issue_lifecycle_github as github

    unit, policy = contract["unit"], contract["policy"]
    snapshot = github.observe_issue(get, policy, unit["issue_number"], branch=contract["branch"])
    if closed and snapshot["state"] == "closed":
        snapshot = dict(snapshot, state="open", updated_at=unit["updated_at"])
    item = {**lifecycle.enroll(snapshot, policy, unit), "schema_version": 2, "execution": unit["execution"]}
    return lifecycle.validate_work_item(item, policy)


def current(database, item, *, waiting=False):
    result = remediation_ledger.get_issue(database, repository_id=item["repository_id"], issue_id=item["issue_id"])
    if waiting and result["outcome"] == "not_found":
        return None
    require(result["outcome"] == "found" and result["record"]["work_item"] == item, "no_active_candidate")
    if waiting and result["record"]["retired_at"] is not None:
        return None
    require(result["record"]["retired_at"] is None, "no_active_candidate")
    return result["record"]


def read_blob(get, repository, blob):
    data = get(f"/repos/{repository}/git/blobs/{blob}")
    require(data["sha"] == blob and data["encoding"] == "base64", "missing_source_blob")
    raw = base64.b64decode(data["content"].replace("\n", ""), validate=True)
    require(len(raw) <= 65536 and oid("blob", raw) == blob, "wrong_source_blob")
    return raw


def reconstruct(get, target, record, proof, contract):
    """Pure Git data verification. No checkout, patch command, test or model on the writer."""
    from maintenance_delivery import git_tree

    validate_portable(proof, record)
    item = record["work_item"]
    selection = item["execution"]
    binding = bridge.execution_binding(record, item, contract["policy"])
    require(selection == contract["unit"]["execution"] and proof["controls_sha256"] == mc.digest(selection)
            and proof["qualification_sha256"] == contract["runtime"]["qualification"]
            and mc.digest(binding) == proof["binding_sha256"]
            and target.revision == proof["base"] == contract["unit"]["source_sha"]
            and target.repository_id == item["repository_id"] and target.repository == item["repository"]
            and target.tree == git_tree(target.items, {}), "unbound_execution")
    entries = {r["path"]: r for r in target.items}
    plan = selection["plan_path"]
    files = {p: v.encode() for p, v in proof["files"].items()}
    require(plan in files and set(files) <= set(selection["owned_paths"]) and all(
        p == plan or p in item["owned_paths"] and lifecycle.allowed_path(p) for p in files), "candidate_scope")
    before = {}
    for path in files:
        row = entries[path]
        require(row["type"] == "blob" and row["mode"] == "100644", "candidate_mode_changed")
        before[path] = read_blob(get, target.repository, row["sha"])
        require(files[path] != before[path], "unexpected_empty_edit")
    require(mc.digest(before[plan]) == selection["plan_sha256"]
            and files[plan] == cycle._marked_bytes(before[plan], selection["pending_lines"], "x")
            and git_tree(target.items, files) == proof["tree"], "candidate_tree_changed")
    return before, files
