"""Exact historical provenance review, with native scanner boundary controls."""

from __future__ import annotations

import hashlib
import json
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


class PublishedNativeReviewTests(unittest.TestCase):
    def test_only_original_intake_occurrence_is_admitted(self) -> None:
        commit = "9f834da083e66b1c52d44324e8724234b6301b47"
        temporary_merge = "7118121b6b18ccf4474c33dcf8b7fe93ea12f334"
        path = (
            "research/qualification/envenomation-omics-intake-2026-12-18/"
            "native-hook-review-f4.json"
        )
        identity = (
            commit,
            path,
            "generic-api-key",
            78,
            "29ec5c1c4a15658b0c57b7f2c80933bf221c813d6fed1aa19a06fab63f98dd04",
        )
        reviewed = scanner.load_reviewed_findings()
        self.assertEqual({entry for entry in reviewed if entry[0] == commit}, {identity})
        self.assertNotIn((temporary_merge, *identity[1:]), reviewed)
        for index, replacement in enumerate(
            ("0" * 40, "another-receipt.json", "github-pat", 1, "0" * 64)
        ):
            changed = list(identity)
            changed[index] = replacement
            self.assertNotIn(tuple(changed), reviewed)


@unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks binary is unavailable")
class NativeProvenanceReviewTests(RepositoryCase):
    def setUp(self) -> None:
        super().setUp()
        self.value = hashlib.sha1(b"synthetic-intake-native-review-provenance").hexdigest()
        self.path = "research/qualification/intake/native-hook-review.json"
        self.source = self.root / self.path
        self.source.parent.mkdir(parents=True)
        self.source.write_text(
            json.dumps(
                {"base_observations": {"current_run_api_pr_base": self.value}},
                indent=2,
            )
            + "\n"
        )
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented provenance receipt")
        self.original = self.git("rev-parse", "HEAD")
        self.entry = {
            "commit": self.original,
            "path": self.path,
            "rule_id": "generic-api-key",
            "line": 3,
            "value_sha256": hashlib.sha256(self.value.encode()).hexdigest(),
            "reason": "Invented public-provenance fixture in a temporary repository.",
            "evidence_urls": [
                "https://github.com/example/project/commit/" + self.original
            ],
        }
        self.registry = self.directory / "reviewed.json"

    def scan_records(self, records: list[dict], *, staged: bool = False) -> tuple[int, dict]:
        self.registry.write_text(json.dumps({"schema_version": 1, "findings": records}))
        with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", self.registry):
            result = self.scan(
                binary=GITLEAKS_BINARY,
                **({"staged": True} if staged else {"full_history": True}),
            )
        self.assertNotIn(self.value, json.dumps(result[1]))
        return result

    def test_exact_history_all_identity_axes_and_neighbor(self) -> None:
        code, summary = self.scan_records([])
        self.assertEqual((code, summary["finding_count"]), (1, 1))
        code, summary = self.scan_records([self.entry])
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (0, 1))
        self.assertEqual(summary["status"], "reviewed_nonsecret")
        for field, replacement in (
            ("commit", "f" * 40),
            ("path", "another-receipt.json"),
            ("rule_id", "github-pat"),
            ("line", 1),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(mismatched_field=field):
                code, summary = self.scan_records([dict(self.entry, **{field: replacement})])
                self.assertEqual((code, summary["finding_count"]), (1, 1))
                self.assertEqual(summary["reviewed_nonsecret_count"], 0)

        current = json.loads(self.source.read_text())
        current["base_observations"] = {"observed_base_revision": self.value}
        self.source.write_text(json.dumps(current, indent=2) + "\n")
        self.git("add", ".")
        code, summary = self.scan_records([self.entry], staged=True)
        self.assertEqual((code, summary["detected_finding_count"]), (0, 0))
        self.git("commit", "--quiet", "-m", "Explicit current provenance representation")
        code, summary = self.scan_records([self.entry])
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (0, 1))
        self.assertEqual(summary["detected_finding_count"], 1)

        neighbor = "ghp_" + hashlib.sha256(b"synthetic-intake-neighbor").hexdigest()[:36]
        (self.root / "neighbor.txt").write_text(neighbor + "\n")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Unreviewed synthetic neighboring pattern")
        code, summary = self.scan_records([self.entry])
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (1, 1))
        self.assertEqual(summary["finding_count"], 1)
        self.assertNotIn(neighbor, json.dumps(summary))

    def test_staged_copy_never_uses_historical_admission(self) -> None:
        self.git("reset", "--soft", self.base)
        code, summary = self.scan_records([self.entry], staged=True)
        self.assertEqual((code, summary["finding_count"]), (1, 1))
        self.assertEqual(summary["reviewed_nonsecret_count"], 0)

    def test_receiving_merge_never_inherits_original_admission(self) -> None:
        self.git("branch", "provenance", self.original)
        self.git("reset", "--hard", self.base)
        (self.root / "main.txt").write_text("Independent receiving branch change.\n")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Synthetic receiving branch")
        self.git("merge", "--quiet", "--no-ff", "provenance", "-m", "Synthetic merge")
        code, summary = self.scan_records([self.entry])
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (1, 1))
        self.assertEqual(summary["detected_finding_count"], 2)
        self.assertEqual(summary["finding_count"], 1)
