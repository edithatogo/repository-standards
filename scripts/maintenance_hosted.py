"""Trusted central entry point. Only fixed aggregate dispositions may leave this job."""
import argparse
from contextlib import contextmanager, ExitStack
from functools import lru_cache
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

import maintenance_capabilities as mc
import maintenance_credential as credential
from maintenance_credential import require
import maintenance_inventory as inventory
import maintenance_rollout as rollout
from maintenance_state import Hosted, PrivateRef, protection, witness
from maintenance_transaction import download_zip, verify_transaction
from merge_conflict_github import API


class GuardedAPI(API):
    """A token remains usable after policy changes; it is not authority to mutate."""

    def __init__(self, token, before_write):
        super().__init__(token)
        self.before_write = before_write

    def request(self, method, path, payload=None):
        if method != "GET":
            self.before_write()
        return super().request(method, path, payload)


class Session:
    """Separated Apps; the writer and issue closer are never in the same job."""

    def __init__(self, role, env):
        self.role = role
        self.config = rollout.policy()
        self.checkout = subprocess.check_output(["git", "-C", str(mc.ROOT), "rev-parse", "HEAD"], text=True).strip()
        token = env.pop("GH_TOKEN")
        self.reader = inventory._build_client(token)
        self.download = lambda identifier: download_zip(token, identifier)
        self.env = env
        credential.trusted(env, self.get, self.checkout)
        require(self.config["enabled"] and self.config["commission_sha256"])
        self.record = mc.strict_json_loads(env.pop("F03_COMMISSION"), max_bytes=65536)
        require(mc.digest(self.record) == self.config["commission_sha256"])
        from maintenance_metrics import promotion
        self.measurements = promotion(self.config, self.record)
        roles = ("state",) if role == "agent" or "recovery" in self.record else ("state", role)
        self.keys = {r: env.pop("F03_" + r.upper() + "_KEY") for r in roles}
        self.store_id, = self.record["apps"]["state"]["repository_ids"]
        self.verify()
        self.targets = [] if "recovery" in self.record else rollout.wave(self)

    def recover(self):
        """A recovery-only commission cannot run ordinary work, even on a repeat."""
        from maintenance_completion import positive, sha

        proof = self.record["recovery"]
        require(self.role == "writer" and self.env["GITHUB_EVENT_NAME"] == "schedule"
                and type(proof) is dict and set(proof) == {"repository_id", "head"}
                and positive(proof["repository_id"]) and sha(proof["head"])
                and any(t["repository_id"] == proof["repository_id"] and t["enabled"]
                        for t in self.config["targets"]))
        with self.ledger(proof["repository_id"]) as ledger:
            ledger.store.reconcile(expected_head=proof["head"])

    def get(self, path):
        return self.reader.request_json("GET", path, max_retries=0)

    @staticmethod
    def now():
        return int(time.time())

    def current(self):
        credential.trusted(self.env, self.get, self.checkout)
        record = self.record
        witness(record)
        require(self.config["enabled"] and mc.digest(record) == self.config["commission_sha256"]
                and rollout.healthy(record) and record["schema_version"] == 1 and record["producer"] == self.config["producer"]
                and 0 < record["observed_at"] <= self.now() < record["expires_at"] <= record["observed_at"] + 86400
                and rollout.GATES["propose"] <= set(record["gates"]))

    def verify(self):
        self.current()
        # An independently reviewed receiving canary, not an Actions variable.
        verify_transaction(self.get, self.record["canary"], download=self.download)
        self.current()

    def admit(self, role, repository_id, proposal):
        self.verify()
        if role == "state":
            return repository_id == self.store_id and proposal is None
        rule = next(t for t in self.targets if t["repository_id"] == repository_id)
        return (rule["enabled"] and role == self.role and
                (role == "close" and proposal is None or role == "writer" and proposal.plan["repository"] == rule["repository"]))

    @contextmanager
    def api(self, role, repository_id, proposal=None):
        scope = credential.scope_for(self.record["apps"], role, repository_id, self.keys[role])

        attest = getattr(self, "_attest", None)
        require(attest is not None)

        def before_write():
            require(getattr(self, "_attest", None) is attest)
            if role == "state":
                attest(repository_id, client=client)
            else:
                attest(self.store_id, repository_id)
            self.current()

        if role != "state":
            before_write()
        with credential.installation(role, scope, admit=self.admit, proposal=proposal) as token:
            client = GuardedAPI(token, before_write)
            yield client

    @contextmanager
    def ledger(self, target_id, *, work_item=None):
        def attest(store, target=target_id, *, client=None):
            require(store == self.store_id and target == target_id and self.now() < self.record["expires_at"])
            # Do not rotate or revoke a token inside its own pre-send guard.
            request = client.request if client is not None else send
            gates = protection(lambda path: request("GET", path), self.record, target_id)
            require(self.now() < self.record["expires_at"])
            return gates
        with ExitStack() as stack:
            # A repair can take longer than a single 600s transport lifetime.
            # Revoke before reacquisition, with at most six bounded contexts per unit.
            api, grants = None, 0

            def send(method, path, *args):
                nonlocal api, grants
                if api is None or time.monotonic() >= api.deadline - 30 or api.calls >= 150 or api.bytes >= 28*1024**2:
                    stack.close()
                    require(grants < 6)
                    api = stack.enter_context(self.api("state", self.store_id))
                    grants += 1
                return api.request(method, path, *args)

            # Immutable, content-addressed objects only. Never cache refs or repository identity.
            immutable = lru_cache(maxsize=32)(send)

            def request(method, path, *args):
                if method == "GET" and any(p in path for p in ("/git/commits/", "/git/trees/", "/git/blobs/")):
                    return immutable(method, path)
                return send(method, path, *args)

            cycle = None
            if self.env["GITHUB_EVENT_NAME"] == "schedule":
                cycle = {"run_id": int(self.env["GITHUB_RUN_ID"]), "revision": self.checkout}
            require(not hasattr(self, "_attest"))
            self._attest = attest
            try:
                yield Hosted(PrivateRef(request, repository=self.record["state_repository"], store_id=self.store_id,
                                        target_id=target_id, attest=attest), work_item=work_item, cycle=cycle)
            finally:
                del self._attest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["writer", "agent", "close"])
    role = parser.parse_args(argv).role
    try:
        session = Session(role, os.environ)
        if "recovery" in session.record:
            session.recover()
            print("F03 private checkpoint verified; no delivery, inference or closure.")
            return 0
        if role == "writer":
            from maintenance_delivery import scheduled
        elif role == "agent":
            from issue_lifecycle_workflow import scheduled_repair as scheduled
        else:
            from issue_lifecycle_coordinator import scheduled_closure as scheduled
        scheduled(session)
        if role == "writer" and session.measurements:
            print(mc.canonical(session.measurements).decode())
        print("F03 cycle reconciled; no implied receiving or closure success.")
        return 0
    except Exception:
        print("F03 held: independent commissioning, state or target evidence unavailable.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
