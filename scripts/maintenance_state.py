"""Private, witnessed, append-only F03 state. Never initialize on a missing read.

One pre-provisioned ref per numeric target. The separate commissioning reader
must independently attest Actions-off, immutable version tags, local exclusion
and zero incremental cost; the data token cannot inspect or set those controls.
"""
import base64
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import secrets
import tempfile

import maintenance_capabilities as mc
from maintenance_inventory import OWNER_ID
from maintenance_profile import sha
import remediation_ledger as ledger

MAX_BYTES = 1024 * 1024
FILE = "journal-v1.json"
CLAIMANT = "f03-hosted"
ISSUE_OPS = {"reserve_issue": "reserved", "transition_issue": "transitioned", "retire_issue": "retired"}


class Unavailable(ValueError):
    pass


def check(value):
    if not value:
        raise Unavailable("unverified_private_state")


def oid(kind, raw):
    return hashlib.sha1(f"{kind} {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()


def tree_id(raw):
    return oid("tree", b"100644 " + FILE.encode() + b"\0" + bytes.fromhex(oid("blob", raw)))


@dataclass(frozen=True)
class Checkpoint:
    head: str
    events: list


def document(repository_id, parent, events):
    body = {"schema_version": 1, "repository_id": repository_id, "parent": parent, "events": events}
    raw = mc.canonical({**body, "sha256": mc.digest(body)})
    check(len(events) <= 512 and len(raw) <= MAX_BYTES)
    return raw


GATES = frozenset({"actions_disabled", "protected_tags", "no_force_or_delete", "zero_cost",
                   "state_app_verified", "local_ownership_excluded", "rollback_tested"})


def witness(record):
    """Review input bound by the protected commission digest, not an extra worker credential."""
    proof = record.get("state_proof")
    check(type(proof) is dict and "state_gates" not in record)
    apps, reader = record["apps"], proof["reader"]
    store, = apps["state"]["repository_ids"]
    check(ledger._positive(store) and ledger._positive(proof["repository_id"]) and proof["repository_id"] == store
          and ledger._positive(proof["observed_at"]) and proof["observed_at"] == record["observed_at"]
          and proof["actions_enabled"] is False and reader["repository_ids"] == [store]
          and ledger._positive(reader["repository_ids"][0])
          and reader["permissions"] == {"metadata": "read", "administration": "read"})
    for field in ("app_id", "installation_id"):
        check(ledger._positive(reader[field]) and all(reader[field] != app[field] for app in apps.values()))
    evidence = proof["evidence"]
    check(evidence.keys() == {"zero_cost", "local_ownership_excluded", "rollback_tested"}
          and all(ledger._digest(d) for d in evidence.values()))
    check(proof["branch"]["id"] != proof["tag"]["id"])
    for target, pattern, guard in (("branch", "refs/heads/f03-state-v1/*", "non_fast_forward"),
                                   ("tag", "refs/tags/f03-watermark-v1/*/*", "update")):
        rule = proof[target]
        check(ledger._positive(rule["id"]) and rule["source"] == record["state_repository"]
              and rule["source_type"] == "Repository" and rule["target"] == target
              and rule["enforcement"] == "active" and rule["bypass_actors"] == []
              and rule["conditions"] == {"ref_name": {"include": [pattern], "exclude": []}}
              and {r["type"] for r in rule["rules"]} >= {"deletion", guard}
              and type(rule["updated_at"]) is str and rule["updated_at"])


def private_store(meta, prefix, store_id, branch):
    check(ledger._positive(meta["id"]) and meta["id"] == store_id
          and meta["private"] is True and meta["visibility"] == "private"
          and prefix == "/repos/" + meta["full_name"] and meta["owner"]["id"] == OWNER_ID
          and meta["fork"] is False and meta["archived"] is False and meta["disabled"] is False
          and "heads/" + meta["default_branch"] != branch)


def protection(get, record, target_id):
    """Compare current metadata with both admin observations; never cache mutable controls."""
    witness(record)
    for target in ("branch", "tag"):
        expected = record["state_proof"][target]
        path = f"/repos/{record['state_repository']}/rulesets/{expected['id']}"
        live = get(path)
        # GitHub can hide bypass actors from the data token. Require the reviewed
        # empty list, unchanged ruleset timestamp and no caller bypass in all cases.
        check(live.get("current_user_can_bypass") == "never" and live.get("bypass_actors", []) == [])
        check(all(mc.canonical(live.get(key)) == mc.canonical(expected[key]) for key in
                  ("id", "source", "source_type", "target", "enforcement", "conditions", "rules", "updated_at")))
    prefix = "/repos/" + record["state_repository"]
    private_store(get(prefix), prefix, record["state_proof"]["repository_id"], f"heads/f03-state-v1/{target_id}")
    return GATES


class PrivateRef:
    """Git data API. Only the independent commissioning path may create genesis."""

    def __init__(self, request, *, repository, store_id, target_id, attest):
        check(re.fullmatch(r"edithatogo/[a-zA-Z0-9_-]+", repository) and ledger._positive(store_id)
              and ledger._positive(target_id) and store_id != target_id)
        self.request, self.attest = request, attest
        self.prefix = "/repos/" + repository
        self.store_id, self.repository_id = store_id, target_id
        self.branch = f"heads/f03-state-v1/{target_id}"
        self.tags = f"tags/f03-watermark-v1/{target_id}/"

    def _get(self, path):
        return self.request("GET", self.prefix + path)

    def _head(self):
        private_store(self._get(""), self.prefix, self.store_id, self.branch)
        check(self.attest(self.store_id, self.repository_id) == GATES)
        ref = self._get("/git/ref/" + self.branch)
        check(ref["ref"] == "refs/" + self.branch and ref["object"]["type"] == "commit")
        return sha(ref["object"]["sha"])

    def _tags(self):
        refs = self._get("/git/matching-refs/" + self.tags)
        prefix = "refs/" + self.tags
        ids = {r["ref"]: sha(r["object"]["sha"]) for r in refs if r["object"]["type"] == "commit"}
        check(0 < len(refs) == len(ids) <= 513 and set(ids) == {prefix + str(i) for i in range(len(ids))})
        return [ids[prefix + str(i)] for i in range(len(ids))]

    def _commit(self, head):
        commit = self._get("/git/commits/" + head)
        check(commit["sha"] == head and len(commit["parents"]) <= 1)
        parent = sha(commit["parents"][0]["sha"]) if commit["parents"] else None
        return parent, sha(commit["tree"]["sha"])

    def _load(self, head):
        parent, tree = self._commit(head)
        listing = self._get("/git/trees/" + tree)
        check(listing["sha"] == tree and listing["truncated"] is False)
        item, = listing["tree"]
        check((item["path"], item["mode"], item["type"]) == (FILE, "100644", "blob"))
        blob = self._get("/git/blobs/" + sha(item["sha"]))
        check(blob["sha"] == item["sha"] and blob["encoding"] == "base64")
        raw = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
        check(oid("blob", raw) == item["sha"] and tree_id(raw) == tree)
        events = mc.strict_json_loads(raw, max_bytes=MAX_BYTES)["events"]
        check(type(events) is list and document(self.repository_id, parent, events) == raw)
        return parent, events

    def read(self):
        head, tags = self._head(), self._tags()
        check(head == tags[-1])
        parent, events = self._load(head)
        check(len(events) == len(tags) - 1 and parent == (tags[-2] if events else None))
        if events:
            check(mc.canonical(self._load(parent)[1]) == mc.canonical(events[:-1]))
        check(self._head() == head)
        return Checkpoint(head, events)

    def _seal(self, head, events):
        name = "refs/" + self.tags + str(len(events))
        try:
            self.request("POST", self.prefix + "/git/refs", {"ref": name, "sha": head})
        except Exception:
            pass  # Never retry an ambiguous POST. Independent readback or hold.
        check(self.read() == Checkpoint(head, events))

    def reconcile(self, *, expected_head):
        """Seal at most one persisted transition. Never retry the original operation."""
        head, tags = self._head(), self._tags()
        check(head == expected_head)
        parent, events = self._load(head)
        sealed = head == tags[-1]
        ancestors = tags[:-1] if sealed else tags
        check(len(events) == len(ancestors) and parent == (ancestors[-1] if ancestors else None))
        # Recovery only: reconstruct every prefix tree from the reviewed document.
        # One commit lookup per ancestor; no download of prior journals.
        previous = None
        for i, commit in enumerate(ancestors):
            tree = tree_id(document(self.repository_id, previous, events[:i]))
            check(self._commit(commit) == (previous, tree))
            previous = commit
        replay(self.repository_id, events)
        check(tags == self._tags() and head == self._head())
        if not sealed:
            self._seal(head, events)
            check(self._tags() == tags + [head])
        return Checkpoint(head, events)

    def append(self, previous, event):
        events = previous.events + [event]
        raw = document(self.repository_id, previous.head, events)
        tree = self.request("POST", self.prefix + "/git/trees",
                            {"tree": [{"path": FILE, "mode": "100644", "type": "blob", "content": raw.decode()}]})
        check(tree["sha"] == tree_id(raw))
        commit = self.request("POST", self.prefix + "/git/commits", {
            "parents": [previous.head], "tree": tree["sha"], "message": "F03 transition " + mc.digest(raw)})
        head = sha(commit["sha"])
        check(self._load(head) == (previous.head, events) and self._head() == previous.head)
        try:
            self.request("PATCH", self.prefix + "/git/refs/" + self.branch, {"sha": head, "force": False})
        except Exception:
            pass
        check(self._head() == head)
        self._seal(head, events)


def _receipt(data):
    """No free-form issue text, worker output, URLs, credentials or workspace paths."""
    check(type(data) is dict)
    for key, value in data.items():
        if key in {"event", "role", "executor", "reason"}:
            check(re.fullmatch("[a-z][a-z0-9_]{0,95}", value))
        elif key == "unit_id":
            check(re.fullmatch(r"[a-zA-Z0-9_-]{1,100}:(phase|track):[a-f0-9]{16}", value))
        elif key in {"pr", "starting_attempts", "cycle_attempt"}:
            check(type(value) is int and 0 <= value < 2**63)
        elif key in {"request_attempted", "request_acknowledged", "closure_observed", "completion_verified"}:
            check(type(value) is bool)
        elif key in {"head", "candidate_head", "candidate_tree", "revision", "verified_revision", "observed_merge_sha"}:
            sha(value)
        else:
            check(key.endswith("_sha256") and ledger._digest(value))


def link(record, kind):
    """Link a delivery to one exact issue version. Never take a second independent claim."""
    state = {"repair": "awaiting_pr", "acceptance": "awaiting_receiving"}[kind]
    check(record and record["state"] == state and record["claimant"] == CLAIMANT and record["retired_at"] is None)
    return {**{k: record[k] for k in ("issue_id", "fence", "version")}, "kind": kind,
            "receipt_sha256": mc.digest(record["receipt"])}


def replay(repository_id, events, pending=None):
    """Replay validated commands, not side effects. SQLite exists only within this call."""
    current = active_issue = None
    operations, attached, candidates, nonces = set(), set(), set(), set()
    result = None
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory).resolve() / "claims.db"
        for i, event in enumerate(events + ([pending] if pending else [])):
            check(set(event) - {"cycle"} == {"nonce", "operation", "arguments"} and ledger._digest(event["nonce"]))
            check(event["nonce"] not in nonces)
            nonces.add(event["nonce"])
            op, args = event["operation"], event["arguments"]
            if "cycle" in event:
                from maintenance_rollout import ISSUE_MODULES
                stamp = event["cycle"]
                check(set(stamp) == {"run_id", "revision", "producer", "job", "modules"}
                      and ledger._positive(stamp["run_id"]) and sha(stamp["revision"]) and sha(stamp["producer"])
                      and stamp["modules"] and stamp["modules"] == sorted(set(stamp["modules"]))
                      and set(stamp["modules"]) <= mc.CATALOG["modules"].keys() - {"rust-v1"})
                if op == "retire_issue":
                    check(stamp["job"] == "close" and set(stamp["modules"]) == ISSUE_MODULES)
                else:
                    check(op == "delivery" and args["state"] == "retired" and stamp["job"] == "deliver"
                          and not ISSUE_MODULES.intersection(stamp["modules"]))
            check(args["repository_id"] == repository_id)
            if op == "candidate":
                from maintenance_candidate import validate_portable
                check(not current and set(args) == {"repository_id", "link", "candidate"}
                      and args["link"] == link(active_issue, "repair")
                      and active_issue["fence"] not in candidates)
                validate_portable(args["candidate"], active_issue)
                candidates.add(active_issue["fence"])
                result = args["candidate"]
                continue
            if op == "delivery":
                fields = dict(args)
                association = fields.pop("link", None)
                if args["state"] == "claimed":
                    check(not current and args["fence"] == i+1 and args["operation_key"] not in operations)
                    if active_issue:
                        check(association and association == link(active_issue, association["kind"])
                              and active_issue["fence"] in candidates and mc.digest(association) not in attached)
                        attached.add(mc.digest(association))
                    else:
                        check(association is None)
                    operations.add(args["operation_key"])
                else:
                    check(association is None)
                result = ledger.reduce_delivery(current, **fields)
                current = None if result["state"] == "retired" else result
                continue
            check(op in ISSUE_OPS or op == "get_issue" and event is pending)
            if op != "get_issue":
                check(not current and args["claimant"] == CLAIMANT)
            if op == "reserve_issue":
                check(set(args["work_item"]) == {"digest"} and ledger._digest(args["work_item"]["digest"]))
            if args.get("receipt") is not None:
                _receipt(args["receipt"])
            if op == "retire_issue":
                check(active_issue and active_issue["state"] == "closed"
                      and active_issue["receipt"]["completion_verified"] is True
                      and args["reason"] == "Independently verified issue completion")
            result = getattr(ledger, op).__wrapped__(database, **args)
            if result["outcome"] != ISSUE_OPS.get(op):
                check(event is pending)
                return current, result
            active_issue = result["record"] if op != "retire_issue" else None
    return current, result


class Hosted(ledger.HostedLedger):
    def __init__(self, store, *, work_item=None, cycle=None):
        self.store = store
        self.item = work_item
        self.cycle = cycle
        self.received = None

    def cycles(self):
        checkpoint = self.store.read()
        replay(self.store.repository_id, checkpoint.events)
        # Bind independent review to the whole retirement (target, operation,
        # evidence, nonce and cycle), without changing the sealed journal.
        return [{**e["cycle"], "retirement_sha256": mc.digest(e)}
                for e in checkpoint.events if "cycle" in e]

    def _apply(self, operation, args):
        checkpoint = self.store.read()
        event = {"nonce": secrets.token_hex(32), "operation": operation, "arguments": args}
        if self.cycle and self.received and (
                operation == "retire_issue" or operation == "delivery" and args["state"] == "retired"):
            event["cycle"] = {**self.cycle, **self.received}
        _, result = replay(self.store.repository_id, checkpoint.events, event)
        if operation == "candidate":
            self.store.append(checkpoint, event)
            return result
        if operation != "delivery" and result["record"]:
            check(self.item is not None and result["record"]["work_item"] == {"digest": mc.digest(self.item)})
        if operation == "delivery" or operation in ISSUE_OPS and result["outcome"] == ISSUE_OPS[operation]:
            self.store.append(checkpoint, event)
        return result

    def issue(self, operation, arguments):
        try:
            args = dict(arguments)
            if operation == "reserve_issue":
                self.item = args["work_item"]
                args["work_item"] = {"digest": mc.digest(self.item)}
            result = self._apply(operation, args)
            record = result["record"]
            if record:
                check(self.item is not None and record["work_item"]["digest"] == mc.digest(self.item))
                record.update(work_item=self.item, work_item_digest=mc.digest(self.item))
                record["operation_key"] = ledger._issue_key(record)
            return result
        except Exception:
            return ledger._issue_report(reason="hosted_ledger_unavailable")

    def delivery(self, arguments):
        return self._apply("delivery", arguments)

    def save_candidate(self, record, candidate):
        check(self.item == record["work_item"])
        return self._apply("candidate", {"repository_id": self.store.repository_id,
                                         "link": link(record, "repair"), "candidate": candidate})

    def history(self, record):
        """Recover only the actual publications of this fenced issue, including retired ones."""
        checkpoint = self.store.read()
        replay(self.store.repository_id, checkpoint.events)
        check(record["repository_id"] == self.store.repository_id and record["work_item"] == self.item)
        result, associations = {}, {}
        for event in checkpoint.events:
            args = event["arguments"]
            reference = args.get("link")
            if reference and (reference["issue_id"], reference["fence"]) == (record["issue_id"], record["fence"]):
                if event["operation"] == "candidate":
                    result["candidate"] = args["candidate"]
                else:
                    associations[args["operation_key"]] = reference["kind"]
            if args.get("publication") and args["operation_key"] in associations:
                result[associations[args["operation_key"]]] = args["publication"]
        return result

    def reservation(self):
        checkpoint = self.store.read()
        return replay(self.store.repository_id, checkpoint.events)[0], len(checkpoint.events) + 1
