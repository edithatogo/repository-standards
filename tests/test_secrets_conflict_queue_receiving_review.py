"""Exact native identities for the retained conflict-queue merge receipt."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

import secrets_scan as scanner


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (
    "conductor/tracks/frontier_07_observability_certification_20261113/"
    "evidence/cf-f-20261230/pending-isolation.json"
)


class ConflictQueueReceivingReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = (ROOT / RECEIPT).read_bytes()
        line = self.raw.decode("utf-8").splitlines()[78].strip().rstrip(",")
        self.value = json.loads("{" + line + "}")["api_feature_head"]
        self.finding = {
            "Commit": "16751f504e433526d169b42bc059c35ac88ada58",
            "File": RECEIPT,
            "RuleID": "generic-api-key",
            "StartLine": 79,
            "Secret": self.value,
        }
        self.reviewed = scanner.load_reviewed_findings()

    def test_exact_immutable_receipt_and_value_provenance(self) -> None:
        self.assertEqual(
            hashlib.sha256(self.raw).hexdigest(),
            "eff5375549040f5494e072fadd0471dfc6652fbcb0929fddabe8e634599ca7ae",
        )
        self.assertEqual(
            hashlib.sha256(self.value.encode()).hexdigest(),
            "d70b00425ee6c9a6786d8a7844ac6ae4a2db96d1f35381f6881fc947f39c730c",
        )

    def test_exact_native_receiving_identity_is_reviewed(self) -> None:
        for commit in (
            "16751f504e433526d169b42bc059c35ac88ada58",
            "9cfee708fbe3a36490b890e0315947363d5364e0",
        ):
            with self.subTest(commit=commit):
                self.assertTrue(
                    scanner.is_reviewed_nonsecret(
                        self.finding | {"Commit": commit}, self.reviewed, enabled=True
                    )
                )

    def test_changed_coordinates_neighbor_and_disabled_admission_refuse(self) -> None:
        for field, changed in (
            ("Commit", "f" * 40),
            ("File", "unreviewed/receipt.json"),
            ("RuleID", "unreviewed-rule"),
            ("StartLine", 80),
            ("Secret", "independent invented neighboring value"),
        ):
            with self.subTest(field=field):
                self.assertFalse(
                    scanner.is_reviewed_nonsecret(
                        self.finding | {field: changed}, self.reviewed, enabled=True
                    )
                )
        self.assertFalse(
            scanner.is_reviewed_nonsecret(self.finding, self.reviewed, enabled=False)
        )


if __name__ == "__main__":
    unittest.main()
