"""Exception decisions use one fresh date for each repository audit."""

from datetime import date
import unittest
from unittest.mock import Mock, patch

import audit_estate_conformance as audit


class ExceptionAuditClockTests(unittest.TestCase):
    def setUp(self) -> None:
        self.first = date(2026, 11, 29)
        self.next = date(2026, 11, 30)
        self.entry = {
            "repository": "example/project", "default_branch": "main",
            "profile": "example", "visibility": "private",
            "exceptions": [{"control": "agents", "review_after": self.first.isoformat()}],
        }

    def test_standalone_helpers_refresh_after_midnight(self) -> None:
        with patch.object(audit, "date") as clock:
            clock.fromisoformat.side_effect = date.fromisoformat
            clock.today.return_value = self.first
            self.assertTrue(audit.active_exception(self.entry, "agents"))
            self.assertEqual(audit.exception_dates(self.entry), ([], ["agents"]))
            clock.today.return_value = self.next
            self.assertFalse(audit.active_exception(self.entry, "agents"))
            self.assertEqual(audit.exception_dates(self.entry), (["agents"], []))

    def test_explicit_snapshot_keeps_boundary_consistent_without_clock_reads(self) -> None:
        with patch.object(audit, "date") as clock:
            clock.fromisoformat.side_effect = date.fromisoformat
            clock.today.side_effect = AssertionError("snapshot must avoid a second clock read")
            self.assertTrue(audit.active_exception(self.entry, "agents", as_of=self.first))
            self.assertEqual(audit.exception_dates(self.entry, as_of=self.first), ([], ["agents"]))

    def test_repeated_audits_refresh_once_each_after_midnight(self) -> None:
        client = Mock()
        client.tree.return_value = []
        client.texts.return_value = []
        client.get.return_value = []
        profiles = {"profiles": {"example": {}}, "supply_chain_profiles": {"baseline": []}}
        with patch.object(audit, "date") as clock:
            clock.fromisoformat.side_effect = date.fromisoformat
            clock.today.return_value = self.first
            before = audit.audit_one(client, self.entry, profiles, {"files": []})
            clock.today.return_value = self.next
            after = audit.audit_one(client, self.entry, profiles, {"files": []})
            self.assertEqual(clock.today.call_count, 2)
        self.assertNotIn("agents", before["violations"])
        self.assertEqual(before["expired_exceptions"], [])
        self.assertIn("agents", after["violations"])
        self.assertEqual(after["expired_exceptions"], ["agents"])


if __name__ == "__main__":
    unittest.main()
