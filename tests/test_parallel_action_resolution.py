"""Qualify concurrent pin resolution without contacting GitHub."""

from threading import Barrier
import json
import unittest
from unittest.mock import Mock

import audit_estate_conformance as audit


class ParallelActionResolutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.entry = {"repository": "example/project", "default_branch": "main", "profile": "example"}
        self.profiles = {"profiles": {"example": {}}, "supply_chain_profiles": {"baseline": []}}
        self.managed = {"files": []}

    def client(self, refs: list[str]) -> Mock:
        client = Mock()
        client.tree.return_value = [{"type": "blob", "mode": "100644", "path": ".github/workflows/ci.yml"}]
        client.text.return_value = json.dumps({
            "on": "push", "permissions": {"contents": "read"},
            "concurrency": {"group": "ci", "cancel-in-progress": True},
            "jobs": {"test": {"runs-on": "ubuntu-latest", "timeout-minutes": 10,
                              "steps": [{"uses": ref} for ref in refs]}},
        })
        client.texts.return_value = [client.text.return_value]
        client.get.return_value = []
        return client

    def test_resolutions_overlap_and_keep_input_result_order(self) -> None:
        good = "example/good@" + "a" * 40
        bad = "example/bad@" + "b" * 40
        client = self.client([good, bad, "example/floating@main"])
        rendezvous = Barrier(2, timeout=5)

        def resolve(ref: str) -> bool:
            rendezvous.wait()
            return ref == good

        client.action_ref_resolves.side_effect = resolve
        row = audit.audit_one(client, self.entry, self.profiles, self.managed)
        self.assertEqual(row["invalid_action_pins"], [bad])
        self.assertEqual(row["unpinned_actions"], ["example/floating@main"])
        self.assertEqual(client.action_ref_resolves.call_count, 2)

    def test_empty_pin_list_never_calls_the_resolver(self) -> None:
        client = self.client(["example/action@main"])
        row = audit.audit_one(client, self.entry, self.profiles, self.managed)
        client.action_ref_resolves.assert_not_called()
        self.assertEqual(row["invalid_action_pins"], [])

    def test_resolver_failure_preserves_unavailable_redacted_result(self) -> None:
        client = self.client(["example/action@" + "a" * 40])
        client.action_ref_resolves.side_effect = RuntimeError("synthetic private diagnostic")
        row = audit.audit_safely(client, self.entry, self.profiles, self.managed)
        self.assertEqual(row["controls"], {})
        self.assertEqual(row["violations"], ["scan_unavailable"])
        self.assertEqual(row["scan_error"], {"type": "RuntimeError", "status": None})
        self.assertNotIn("synthetic private diagnostic", str(row))


if __name__ == "__main__":
    unittest.main()
