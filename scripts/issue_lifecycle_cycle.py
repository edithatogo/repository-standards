"""Bind one issue claim to one native Conductor unit without adding a writer."""

from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path
import re
import subprocess

import conductor_cycle as cycle
import issue_lifecycle as lifecycle
from remediation_ledger import get_issue


EXECUTION_FIELDS = {
    "kind", "config_path", "config_digest", "unit_id", "unit", "phase", "branch",
    "plan_path", "plan_sha256", "pending_lines", "control_digest", "scope_digest", "owned_paths",
}


def _path(value):
    return (type(value) is str and re.fullmatch(r"[A-Za-z0-9_./-]{1,240}", value) is not None
            and all(part.lower() not in ("", ".", "..", ".git") for part in value.split("/")))


def validate_execution_contract(execution, item):
    """Validate the immutable JSON shape; native preparation proves its contents."""
    require = lifecycle.require
    require(type(execution) is dict and set(execution) == EXECUTION_FIELDS
            and execution["kind"] == "conductor_cycle", "invalid_cycle_contract")
    require(_path(execution["config_path"]) and _path(execution["plan_path"])
            and str(Path(execution["plan_path"]).parent) == "conductor/tracks/" + item["track"]
            and all(lifecycle.hexadecimal(execution[key]) for key in
                    ("config_digest", "plan_sha256", "control_digest", "scope_digest")),
            "invalid_cycle_contract")
    require(execution["unit"] in ("phase", "track")
            and type(execution["unit_id"]) is str
            and re.fullmatch(re.escape(item["track"]) + ":" + execution["unit"]
                             + r":[0-9a-f]{16}", execution["unit_id"])
            and (lifecycle.text(execution["phase"], 200, empty=False) if execution["unit"] == "phase"
                 else execution["phase"] is None)
            and _path(execution["branch"]) and execution["branch"] not in ("main", "master"),
            "invalid_cycle_selection")
    lines = execution["pending_lines"]
    require(type(lines) is list and 1 <= len(lines) <= 1000
            and all(type(line) is int and 1 <= line <= 1000000 for line in lines)
            and lines == sorted(set(lines)), "invalid_cycle_selection")
    paths = execution["owned_paths"]
    require(type(paths) is list and 2 <= len(paths) <= 21
            and all(_path(path) for path in paths)
            and paths == sorted(set(paths))
            and execution["plan_path"] in paths
            and set(paths) <= set(item["owned_paths"]) | {execution["plan_path"]}
            and bool(set(paths) & set(item["owned_paths"])), "cycle_scope_exceeds_issue")
    return execution


def prepare_cycle(root, item, policy, config_path):
    """Return a schema-v2 work item for one resolved unit; do not reserve or run it."""
    lifecycle.validate_work_item(item, policy)
    lifecycle.require(item["schema_version"] == 1, "patch_work_item_required_for_preparation")
    root = Path(root).resolve(strict=True)
    lifecycle.require(_path(config_path), "invalid_cycle_config_path")
    config = cycle.load_config(root, config_path)
    packet = cycle.plan_cycle(root, config_path)
    cycle._clean_execution_source(root)
    lifecycle.require(packet["status"] == "ready", "cycle_unit_not_ready")
    lifecycle.require(packet["base_sha"] == item["source_sha"]
                      and packet["repository"] == item["repository"]
                      and packet["track_id"] == item["track"]
                      and packet["package_id"] == item["package_id"], "cycle_context_mismatch")
    execution = {
        "kind": "conductor_cycle", "config_path": config_path,
        "config_digest": cycle._digest(config), "unit_id": packet["unit_id"],
        "unit": packet["scope"]["mode"], "phase": packet["scope"]["heading"],
        "branch": packet["branch"], "plan_path": packet["plan_path"],
        "plan_sha256": hashlib.sha256(cycle._read(root, packet["plan_path"])).hexdigest(),
        "pending_lines": packet["scope"]["pending_lines"],
        "control_digest": cycle._digest(packet["control_digests"]),
        "scope_digest": cycle._digest(packet["scope"]), "owned_paths": sorted(packet["owned_paths"]),
    }
    prepared = {**deepcopy(item), "schema_version": 2, "execution": execution}
    validate_execution_contract(execution, prepared)
    for relative in execution["owned_paths"]:
        target = root / relative
        lifecycle.require(not target.is_dir() and not target.is_symlink(),
                          "cycle_scope_requires_exact_files")
    lifecycle.validate_work_item(prepared, policy)
    return prepared


def _current(database, record):
    lifecycle.require(type(record) is dict and lifecycle.positive(record.get("repository_id"))
                      and lifecycle.positive(record.get("issue_id")), "invalid_issue_claim")
    observed = get_issue(database, repository_id=record["repository_id"], issue_id=record["issue_id"])
    lifecycle.require(observed["outcome"] == "found" and observed["record"] == record,
                      "issue_claim_not_current")
    return observed["record"]


def _starting_attempts(record, item):
    receipt = record.get("receipt")
    if receipt is None:
        return record["attempts"]
    lifecycle.require(type(receipt) is dict and receipt.get("executor") == "conductor_cycle"
                      and receipt.get("work_item_sha256") == lifecycle.digest(item)
                      and type(receipt.get("starting_attempts")) is int
                      and 0 <= receipt["starting_attempts"] <= record["attempts"],
                      "cycle_claim_binding_mismatch")
    return receipt["starting_attempts"]


def execution_binding(record, item, policy):
    """Reconstruct the same private native binding after a returned or lost call."""
    lifecycle.validate_work_item(item, policy)
    lifecycle.require(item["schema_version"] == 2
                      and record["work_item"] == item and record["retired_at"] is None
                      and all(record[key] == item[key] for key in
                              ("repository_id", "issue_id", "issue_number", "issue_digest",
                               "source_sha", "policy_digest"))
                      and record["max_attempts"] == policy["max_attempts"], "cycle_claim_binding_mismatch")
    binding = {
        "schema_version": 1, "executor": "issue_lifecycle",
        "repository": item["repository"], "repository_id": item["repository_id"],
        "track_id": item["track"], "package_id": item["package_id"],
        "issue_id": item["issue_id"], "issue_number": item["issue_number"],
        "issue_digest": item["issue_digest"], "work_item_sha256": lifecycle.digest(item),
        "policy_digest": item["policy_digest"], "claim_fence": record["fence"],
        "claimant": record["claimant"], "starting_attempts": _starting_attempts(record, item),
        "max_attempts": record["max_attempts"], "source_sha": item["source_sha"],
        "execution": deepcopy(item["execution"]),
        "issue_context": {"snapshot": deepcopy(item["snapshot"]), "acceptance": deepcopy(item["acceptance"])},
    }
    if record.get("receipt") is not None:
        lifecycle.require(record["receipt"].get("cycle_binding_sha256") == lifecycle.digest(binding),
                          "cycle_claim_binding_mismatch")
    return binding


def _time(now):
    value = now() if callable(now) else now
    lifecycle.require(lifecycle.utc(value), "invalid_cycle_observation_time")
    return value


def _fresh(item, policy, observe, candidate_conflicts):
    lifecycle.require(callable(observe), "live_issue_observation_required")
    snapshot = lifecycle.validate_snapshot(observe(), policy)
    hold = lifecycle.eligibility_hold(snapshot, policy)
    lifecycle.require(hold is None, hold[1] if hold else "issue_ineligible")
    lifecycle.require(lifecycle.same_version(item["snapshot"], snapshot), "issue_changed")
    lifecycle.require(callable(candidate_conflicts), "candidate_inventory_required")
    conflicts = candidate_conflicts(deepcopy(item))
    lifecycle.require(type(conflicts) is list
                      and all(lifecycle.positive(number) for number in conflicts), "invalid_candidate_inventory")
    lifecycle.require(not conflicts, "existing_candidate_requires_reuse")


def _packet_matches(packet, unit, item):
    execution = item["execution"]
    lifecycle.require(type(packet) is dict and type(unit) is dict
                      and all(packet.get(key) == expected for key, expected in (
                          ("repository", item["repository"]), ("track_id", item["track"]),
                          ("package_id", item["package_id"]), ("base_sha", item["source_sha"]),
                          ("unit_id", execution["unit_id"]), ("branch", execution["branch"]),
                          ("plan_path", execution["plan_path"])))
                      and cycle._digest(packet.get("scope")) == execution["scope_digest"]
                      and cycle._digest(packet.get("control_digests")) == execution["control_digest"]
                      and sorted(packet.get("owned_paths", [])) == execution["owned_paths"]
                      and unit.get("unit_id") == execution["unit_id"]
                      and unit.get("base_sha") == item["source_sha"]
                      and type(unit.get("attempts")) is int and unit["attempts"] >= 0,
                      "cycle_dispatch_binding_mismatch")


class _Admission:
    """One issue ledger is the authority for each native implementation charge."""

    def __init__(self, database, record, item, policy, binding, observe, conflicts, now):
        self.database, self.record, self.item, self.policy = database, record, item, policy
        self.binding, self.observe, self.conflicts, self.now = binding, observe, conflicts, now
        self.failure = None

    def __call__(self, role, packet, unit):
        try:
            self.record = _current(self.database, self.record)
            _packet_matches(packet, unit, self.item)
            ordinal = unit["attempts"] + 1
            lifecycle.require(role == ("implement" if ordinal == 1 else "repair"), "invalid_cycle_dispatch_role")
            lifecycle.require(self.record["attempts"] == self.binding["starting_attempts"] + ordinal - 1,
                              "cycle_dispatch_replayed")
            lifecycle.require(self.record["attempts"] < self.record["max_attempts"], "issue_attempt_budget")
            _fresh(self.item, self.policy, self.observe, self.conflicts)
            previous = self.record.get("receipt")
            summary = {
                "event": "cycle_dispatch_consumed", "executor": "conductor_cycle",
                "cycle_binding_sha256": lifecycle.digest(self.binding),
                "work_item_sha256": lifecycle.digest(self.item),
                "starting_attempts": self.binding["starting_attempts"], "cycle_attempt": ordinal,
                "unit_id": self.item["execution"]["unit_id"], "role": role,
            }
            if ordinal == 1:
                lifecycle.require(self.record["state"] == "ready" and previous is None,
                                  "cycle_dispatch_replayed")
            else:
                lifecycle.require(self.record["state"] == "implementing" and type(previous) is dict
                                  and previous.get("cycle_attempt") == ordinal - 1
                                  and previous.get("cycle_binding_sha256") == lifecycle.digest(self.binding),
                                  "cycle_dispatch_replayed")
                self.record = lifecycle.transition(self.database, self.record, "reviewing", previous, _time(self.now))
                self.record = lifecycle.transition(self.database, self.record, "ready", previous, _time(self.now))
            self.record = lifecycle.transition(self.database, self.record, "implementing", summary,
                                               _time(self.now), charge=True)
            return {
                "schema_version": 1, "execution_binding_sha256": lifecycle.digest(self.binding),
                "work_item_sha256": lifecycle.digest(self.item), "claim_fence": self.record["fence"],
                "claim_version": self.record["version"], "issue_attempt": self.record["attempts"],
                "cycle_attempt": ordinal, "role": role,
            }
        except Exception as error:
            self.failure = str(error) if isinstance(error, lifecycle.LifecycleError) else "cycle_admission_unavailable"
            raise


def _report(reason, record, *, outcome="held", **fields):
    return {"schema_version": 1, "outcome": outcome, "reason": reason, "record": record,
            "inference_verified": False, "write_authorized": False, "close_authorized": False,
            "receiving_verified": False, **fields}


def _hold(database, record, reason, now):
    try:
        record = _current(database, record)
        if record["state"] in ("implementing", "reviewing"):
            receipt = {**record["receipt"], "event": "cycle_held", "reason": reason}
            record = lifecycle.transition(database, record, "held", receipt, _time(now))
    except (ValueError, OSError, KeyError, TypeError):
        pass  # An unavailable/stale ledger is not a new dispatch or takeover.
    return _report(reason, record)


def _receive(root, state_dir, database, record, item, policy, binding, observe, conflicts, now, hosted=None):
    record = _current(database, record)
    _fresh(item, policy, observe, conflicts)
    evidence = cycle.candidate_evidence(root, item["execution"]["config_path"], state_dir, binding, hosted=hosted)
    lifecycle.require(type(evidence) is dict and evidence.get("status") == "verified"
                      and evidence.get("base_sha") == item["source_sha"]
                      and evidence.get("unit_id") == item["execution"]["unit_id"]
                      and evidence.get("work_item_sha256") == lifecycle.digest(item)
                      and evidence.get("execution_binding_sha256") == lifecycle.digest(binding)
                      and lifecycle.hexadecimal(evidence.get("candidate_head"), 40)
                      and lifecycle.hexadecimal(evidence.get("candidate_tree"), 40)
                      and type(evidence.get("attempts")) is int
                      and evidence["attempts"] > 0
                      and record["attempts"] == binding["starting_attempts"] + evidence["attempts"]
                      and all(evidence.get(key) is False for key in
                              ("receiving_verified", "merge_authorized", "write_authorized", "close_authorized")),
                      "invalid_native_cycle_evidence")
    for key in ("checks_sha256", "review_sha256", "receipt_sha256", "patch_sha256", "unit_sha256", "evidence_sha256"):
        lifecycle.require(lifecycle.hexadecimal(evidence.get(key)), "invalid_native_cycle_evidence")
    lifecycle.require(evidence["evidence_sha256"] == cycle._digest(
        {key: value for key, value in evidence.items() if key != "evidence_sha256"}), "invalid_native_cycle_evidence")
    _fresh(item, policy, observe, conflicts)
    record = _current(database, record)
    receipt = {
        "event": "native_cycle_candidate_verified", "executor": "conductor_cycle",
        "work_item_sha256": lifecycle.digest(item), "cycle_binding_sha256": lifecycle.digest(binding),
        "starting_attempts": binding["starting_attempts"], "cycle_attempt": evidence["attempts"],
        "candidate_head": evidence["candidate_head"], "candidate_tree": evidence["candidate_tree"],
        "unit_id": evidence["unit_id"],
        **{key: evidence[key] for key in
           ("checks_sha256", "review_sha256", "receipt_sha256", "patch_sha256", "unit_sha256", "evidence_sha256")},
    }
    if record["state"] == "implementing":
        record = lifecycle.transition(database, record, "reviewing", receipt, _time(now))
    lifecycle.require(record["state"] in ("reviewing", "awaiting_pr"), "cycle_candidate_not_reconcilable")
    if record["state"] == "reviewing":
        record = lifecycle.transition(database, record, "awaiting_pr", receipt, _time(now))
    else:
        lifecycle.require(record["receipt"] == receipt, "cycle_candidate_receipt_changed")
    return _report("native_cycle_candidate_ready_for_existing_writer", record, outcome="candidate",
                   cycle_evidence=evidence)


def execute_cycle(root, database, record, policy, state_dir, *, observe, candidate_conflicts, now,
                  adapter=None, check_runner=None):
    """Run one selected unit; the native cycle alone owns its repair loop."""
    admission = None
    try:
        record = _current(database, record)
        item = lifecycle.validate_work_item(record["work_item"], policy)
        lifecycle.require(item["schema_version"] == 2, "cycle_work_item_required")
        lifecycle.require(policy["execution_enabled"] is True, "execution_disabled")
        lifecycle.require(record["state"] == "ready" and record["receipt"] is None,
                          "existing_cycle_requires_reconciliation")
        binding = execution_binding(record, item, policy)
        original = {key: deepcopy(value) for key, value in item.items() if key != "execution"}
        original["schema_version"] = 1
        lifecycle.require(prepare_cycle(root, original, policy, item["execution"]["config_path"]) == item,
                          "cycle_contract_changed")
        _fresh(item, policy, observe, candidate_conflicts)
        admission = _Admission(database, record, item, policy, binding, observe, candidate_conflicts, now)
        returned = cycle.run_cycle(
            root, item["execution"]["config_path"], state_dir, execute=True,
            adapter=adapter, check_runner=check_runner,
            execution_binding=binding, before_dispatch=admission,
        )
        record = admission.record
        lifecycle.require(type(returned) is dict and returned.get("status") == "candidate_ready",
                          admission.failure or (returned.get("reason") if type(returned) is dict else None)
                          or "cycle_held")
        return _receive(root, state_dir, database, record, item, policy, binding,
                        observe, candidate_conflicts, now, adapter)
    except (ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
        reason = (admission.failure if admission is not None and admission.failure else
                  str(error) if isinstance(error, (lifecycle.LifecycleError, cycle.CycleError))
                  else "cycle_execution_unavailable")
        return (_hold(database, admission.record, reason, now) if admission is not None
                else _report(reason, record))


def reconcile_cycle(root, database, record, policy, state_dir, *, observe, candidate_conflicts, now, hosted=None):
    """Recover a completed native return; never dispatch or replenish an attempt."""
    try:
        record = _current(database, record)
        item = lifecycle.validate_work_item(record["work_item"], policy)
        lifecycle.require(item["schema_version"] == 2
                          and record["state"] in ("implementing", "reviewing", "awaiting_pr"),
                          "cycle_candidate_not_reconcilable")
        binding = execution_binding(record, item, policy)
        return _receive(root, state_dir, database, record, item, policy, binding,
                        observe, candidate_conflicts, now, hosted)
    except (ValueError, OSError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, (lifecycle.LifecycleError, cycle.CycleError)) else "cycle_evidence_unavailable"
        return _report(reason, record)
