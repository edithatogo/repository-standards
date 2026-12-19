"""Read-only F03 admission checks on the two original central canary receipts."""
import os
import re
import tempfile

from bounded_process import run_bounded
import maintenance_capabilities as mc
import maintenance_completion as native
from maintenance_credential import require
from maintenance_state import oid
import merge_conflict_remote_transaction as remote
import nli_asset_evidence as archive

PATH = ".github/workflows/conflict-transaction-qualification.yml"
STEPS = {
    "Transaction boundary tests": ("Exercise native Git protocol and provider boundaries",),
    "Qualify read-token refusal": ("Verify a read-only token cannot create an owned fixture ref",
                                   "Preserve original denial receipt"),
    "Qualify owned synthetic refs": ("Qualify atomic update, stale refusal, compensation and cleanup",
                                    "Preserve original transaction receipt"),
}
WRITE_CHECKS = ("fresh_namespace_created", "candidate_applied_atomically", "repeat_apply_rejected",
                "forward_compensation_and_lost_response_reconciled", "compensation_restores_original_tree",
                "later_head_applied", "stale_compensation_rejected", "owned_base_advanced",
                "stale_base_rejected_atomically", "no_default_or_pr_ref_targeted")


def download_zip(token, identifier):
    """Only the central read token; no commission, App keys, ambient gh configuration or extraction."""
    require(native.positive(identifier))
    with tempfile.TemporaryDirectory() as directory:
        return run_bounded(["gh", "api", "--hostname", "github.com", "--method", "GET",
                            f"{native.ROOT}/actions/artifacts/{identifier}/zip"],
                           env={"PATH": os.environ["PATH"], "HOME": directory,
                                "GH_TOKEN": token, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"},
                           cwd=directory, limit=archive.MAX_ARCHIVE, timeout=30)


def _updates(operation, rows):
    require(mc.canonical(operation["ref_updates"]) == mc.canonical(rows)
            and operation["operation_sha256"] == mc.digest(rows)
            and native.positive(operation["readback_observations"]))


def _trace(data, status):
    trace = remote.github._bounded_http_trace(data.get("observed_http_status"), data.get("github_request_id"))
    require(trace["observed_http_status"] == status and trace["github_request_id"] is not None)


def _write(receipt, base, head):
    c = receipt["fixture_commits"]
    require(set(c) == {"ancestor", "base", "head", "candidate", "compensation", "later_head",
                       "later_base", "stale_base_target"} and all(remote.oid(v) for v in c.values())
            and len(set(c.values())) == len(c))
    b, h, candidate, undo = c["base"], c["head"], c["candidate"], c["compensation"]
    later, advanced, zero = c["later_head"], c["later_base"], remote.ZERO
    # The last stale probe must refuse a real move, not just an unchanged guard.
    commands = [(zero, b, zero, h), (b, b, h, candidate), (b, b, h, candidate),
                (b, b, candidate, undo), (b, b, undo, later), (b, b, candidate, undo),
                (b, advanced, later, later), (b, b, later, c["stale_base_target"]),
                (advanced, zero, later, zero)]
    for i, (op, (old, new, before, after)) in enumerate(zip(receipt["operations"], commands, strict=True), 1):
        _updates(op, [dict(name=base, beforeOid=old, afterOid=new, force=False),
                      dict(name=head, beforeOid=before, afterOid=after, force=False)])
        require(op["response_discarded_for_test"] is (i == 4))
        if i not in (3, 6, 8):
            require(op["outcome"] == "applied" and op["response_acknowledged"] is (i != 4)
                    and op["refusal"] is None and op["rejection_diagnostic"] is None)
            continue
        reason = remote.AtomicSession.mismatch
        diag = op["rejection_diagnostic"]
        require(type(diag) is dict and "companion" in diag)
        other = diag["companion"]
        _trace(op, 200)
        require(op["outcome"] == "rejected" and op["response_acknowledged"] is False
                and op["refusal"] == reason
                and diag == dict(phase="report", protocol="spokes_v2", reason=reason,
                                 stale_ref="base" if i == 8 else "head", companion=other)
                and (other in ("failed_ng", "push_ng", "atomic_ng", "mismatch_ng")
                     or (i != 8 and other == "current_guard_ok")))


def _receipt(data, kind, proof, sources):
    write = kind == "write"
    run = str(proof["id"])
    expected = remote.report("write_canary" if write else "read_token_denial", run, "1")
    checks = WRITE_CHECKS if write else ("read_token_ref_write_refused", "git_receive_pack_access_refused")
    expected.update(passed=True, cleanup_verified=True, source_binding_verified_after=True, source_sha256=sources,
                    source_revision=proof["revision"], remote_ref_transaction_verified=write,
                    transport=remote.AtomicSession.transport if write else remote.Session.transport,
                    checks=dict.fromkeys(checks, True))
    require(mc.canonical({key: data[key] for key in expected}) == mc.canonical(expected))
    base, head = data["fixture_refs"]
    require(re.fullmatch("refs/heads/automation/conflict-canary/" + run + "-1-[a-f0-9]{32}/base", base)
            and head == base.removesuffix("base") + "head")
    if write:
        _write(data, base, head)
    else:
        op, = data["operations"]
        _updates(op, [dict(name=head, beforeOid=remote.ZERO, afterOid=proof["revision"], force=False)])
        require(op["outcome"] == "rejected" and op["refusal"] == "graphql_forbidden"
                and op["refusal_status"] == 403 and op["response_acknowledged"] is False
                and data["git_discovery"]["refused"] is True)
        _trace(data["git_discovery"], 403)
    return base


def verify_transaction(get, proof, *, download):
    """The protected commission pins both native artifact IDs and original ZIP hashes."""
    revision, number = proof["revision"], proof["id"]
    require(proof["path"] == PATH and remote.oid(revision) and native.positive(number)
            and native.positive(proof["attempt"]) and proof["attempt"] == 1
            and set(proof.get("artifacts", {})) == {"denial", "write"} and callable(download))
    endpoint = f"{native.ROOT}/actions/runs/{number}"
    context = dict(run_id=number, run_attempt=1, revision=revision)
    run = get(endpoint)
    archive._run(run, workflow_id=438767012, workflow=PATH, **context)
    require(run["event"] == "workflow_dispatch" and run["status"] == "completed")
    jobs = native.complete_list(get(endpoint + "/attempts/1/jobs?per_page=100"), "jobs")
    require(len(jobs) == len(STEPS) and {j["name"] for j in jobs} == set(STEPS))
    for job in jobs:
        require(native.positive(job["run_id"]) and job["run_id"] == number
                and native.positive(job["run_attempt"]) and job["run_attempt"] == 1
                and job["head_sha"] == revision and job["status"] == "completed" and job["conclusion"] == "success")
        for name in STEPS[job["name"]]:
            step, = [s for s in job["steps"] if s["name"] == name]
            require(step["status"] == "completed" and step["conclusion"] == "success")
    cache, sources = {}, {}
    for name in remote.SOURCE_PATHS:
        raw = (mc.ROOT / name).read_bytes()
        require(native.reviewed_tree_blob(get, cache, revision, name) == oid("blob", raw))
        sources[name] = mc.digest(raw)
    seen, namespaces = {}, set()
    for kind in ("denial", "write"):
        pin = proof["artifacts"][kind]
        identifier, digest = pin["id"], pin["sha256"]
        require(native.positive(identifier) and re.fullmatch("[0-9a-f]{64}", digest))
        path = f"{native.ROOT}/actions/artifacts/{identifier}"
        metadata = get(path)
        size = archive._artifact(metadata, artifact_id=identifier, sha256=digest,
                                 artifact_prefix="conflict-transaction-" + kind, **context)
        seen[path] = mc.digest(metadata)
        raw = download(identifier)
        require(len(raw) == size and mc.digest(raw) == digest)
        receipt = archive._read_archive(raw, members=("receipt.json",))["receipt.json"]
        namespaces.add(_receipt(receipt, kind, proof, sources))
    require(len(namespaces) == len(seen) == 2 and all(mc.digest(get(p)) == d for p, d in seen.items())
            and get(endpoint) == run)
