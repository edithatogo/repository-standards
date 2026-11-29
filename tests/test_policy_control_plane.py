#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import urllib.error
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import audit_estate_conformance as audit
import simulate_policy_impact as impact


class PolicyTests(unittest.TestCase):
    def test_profile_inheritance(self) -> None:
        profiles = {"base": {"a": 1}, "child": {"extends": "base", "b": 2}}
        self.assertEqual(audit.inherited_profile("child", profiles), {"a": 1, "b": 2})

    def test_expired_exception_is_not_active(self) -> None:
        entry = {"exceptions": [{"control": "x", "review_after": "2000-01-01"}]}
        self.assertFalse(audit.active_exception(entry, "x"))
        self.assertEqual(audit.exception_dates(entry)[0], ["x"])

    def test_upcoming_exception_is_reported(self) -> None:
        review = (date.today() + timedelta(days=7)).isoformat()
        entry = {"exceptions": [{"control": "x", "review_after": review}]}
        self.assertEqual(audit.exception_dates(entry)[1], ["x"])

    def test_missing_or_invalid_review_after_date_is_expired(self) -> None:
        entry_missing = {"exceptions": [{"control": "x"}]}
        entry_invalid = {"exceptions": [{"control": "y", "review_after": "invalid-date"}]}

        self.assertEqual(audit.exception_dates(entry_missing)[0], ["x"])
        self.assertEqual(audit.exception_dates(entry_invalid)[0], ["y"])

    def test_exception_missing_review_after_is_not_active(self) -> None:
        entry = {"exceptions": [{"control": "x"}]}
        self.assertFalse(audit.active_exception(entry, "x"))

    def test_exception_malformed_review_after_is_not_active(self) -> None:
        entry = {"exceptions": [{"control": "x", "review_after": "not-a-date"}]}
        self.assertFalse(audit.active_exception(entry, "x"))

    def test_resolvable_pin_is_checked_not_inferred_from_shape(self) -> None:
        client = audit.GitHub("not-used")
        client.get = Mock(return_value=None)
        ref = "actions/example@" + "a" * 40
        self.assertFalse(client.action_ref_resolves(ref))

    def test_summary_has_stable_markers(self) -> None:
        row = {
            "repository": "owner/repo",
            "profile": "python",
            "violations": [],
            "unpinned_actions": [],
            "invalid_action_pins": [],
            "controls": {"workflow_present": True},
        }
        text = audit.summary_markdown([row], "test")
        self.assertTrue(text.startswith(audit.START))
        self.assertTrue(text.endswith(audit.END))

    def test_impact_profile_inheritance_terminates(self) -> None:
        profiles = {"base": {"supply_chain": "baseline"}, "child": {"extends": "base"}}
        profile = dict(profiles["child"])
        while "extends" in profile:
            parent = profile.pop("extends")
            profile = {**profiles[parent], **profile}
        self.assertEqual(profile["supply_chain"], "baseline")

    def test_branch_protection_counts_as_protection_profile(self) -> None:
        protection = {"required_status_checks": {"strict": True}}
        self.assertEqual(audit.protection_state([], protection), "present")
        self.assertEqual(audit.protection_state([], None), "absent")

    def test_protection_permission_denial_does_not_retry_or_sleep(self) -> None:
        error = urllib.error.HTTPError(
            "https://api.github.com/example", 403, "Forbidden", {}, None
        )
        self.addCleanup(error.close)
        client = audit.GitHub("not-used")
        with patch.object(audit.urllib.request, "urlopen", side_effect=error) as urlopen:
            with patch.object(audit.time, "sleep") as sleep:
                with self.assertRaises(urllib.error.HTTPError):
                    client.get("/example", tolerated={404}, fail_fast={403})
        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    def test_protection_denied_cannot_be_called_absent(self) -> None:
        self.assertEqual(
            audit.protection_state(
                [], None, branch_protection_accessible=False
            ),
            "unknown",
        )
        self.assertEqual(
            audit.protection_state(
                None, None, rulesets_accessible=False
            ),
            "unknown",
        )

    def test_protection_observed_trumps_other_denied_api(self) -> None:
        self.assertEqual(
            audit.protection_state(
                [{"id": 1}], None, branch_protection_accessible=False
            ),
            "present",
        )

    def test_no_protection_requires_two_conclusive_reads(self) -> None:
        self.assertEqual(
            audit.protection_state([], None),
            "absent",
        )

    def test_scan_failure_is_preserved_without_fabricated_controls(self) -> None:
        client = Mock()
        client.tree.side_effect = PermissionError("throttled")
        row = audit.audit_safely(
            client,
            {"repository": "owner/repo", "profile": "python", "default_branch": "main"},
            {"profiles": {}},
            {"files": []},
        )
        self.assertEqual(row["violations"], ["scan_unavailable"])
        self.assertEqual(row["controls"], {})


    def test_present_exact_match(self) -> None:
        self.assertTrue(audit.present({"makefile"}, ("makefile",)))
        self.assertFalse(audit.present({"makefile"}, ("justfile",)))

    def test_present_prefix_wildcard_match(self) -> None:
        self.assertTrue(audit.present({"docs/license"}, ("docs/*",)))
        self.assertTrue(audit.present({"a/b.txt"}, ("a/*",)))
        self.assertTrue(audit.present({"dir/a/b.txt"}, ("dir/*",)))
        self.assertFalse(audit.present({"dir/a/b.txt"}, ("a/*",)))
        self.assertFalse(audit.present({"directory/file.txt"}, ("dir/*",)))

    def test_present_preserves_case_insensitive_matching(self) -> None:
        for path in ("LICENSE", "LICENCE", "Makefile", "CHANGELOG.md"):
            with self.subTest(path=path):
                self.assertTrue(audit.present({path}, (path.lower(),)))
        self.assertTrue(audit.present({"A/B.TXT"}, ("a/b.txt",)))
        self.assertTrue(audit.present({"docs/guide.md"}, ("DOCS/*",)))
        self.assertTrue(audit.present({"DOCS/GUIDE.MD"}, ("docs/*",)))

    def test_present_preserves_suffix_matching(self) -> None:
        self.assertTrue(audit.present({"a/b.txt"}, ("b.txt",)))
        self.assertTrue(audit.present({"docs/LICENSE"}, ("license",)))

    def test_present_empty_inputs(self) -> None:
        self.assertFalse(audit.present(set(), ("makefile",)))
        self.assertFalse(audit.present({"makefile"}, ()))

    def test_present_no_match_returns_false(self) -> None:
        self.assertFalse(audit.present({"a/b.txt"}, ("missing.txt",)))


if __name__ == "__main__":
    unittest.main()
