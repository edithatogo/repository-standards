"""One producer source identity, received before the held consumer adopts it."""

from __future__ import annotations

import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY

SOURCE_BASE = "9668b9383fb2b6af8d76bbddc5c285ff2e686305"
SOURCE_HEAD = "cca3690b1301ed76f9af21768a6bb32a7779d4ba"
TESTED_MERGE = "019e8670138cefc9caa391fbc958d9712a452a11"
SOURCE_PATH = "privacy/glkvm-source-identity-review-20261229.json"
SOURCE_BLOB = "31ada5728c42ccd5f79ff0721724de949d16373e"
IDENTITY = (
    SOURCE_HEAD, SOURCE_PATH, "generic-api-key", 302,
    "3d3c82ec0392e4005bdfe6f129b44ca3525c79cc513065a6ad41ce40b0262a4e",
)


class ProducerPrerequisiteRegistryTests(unittest.TestCase):
    def test_only_the_original_producer_identity_is_registered(self) -> None:
        reviewed = scanner.load_reviewed_findings()
        self.assertIn(IDENTITY, reviewed)
        self.assertNotIn((TESTED_MERGE, *IDENTITY[1:]), reviewed)

    def test_prior_448_records_and_capacity_are_unchanged(self) -> None:
        raw = scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes()
        prior = json.dumps(
            json.loads(raw)["findings"][:448],
            sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        ).encode()
        self.assertEqual(
            hashlib.sha256(prior).hexdigest(),
            "b89bb2b9b972c7d305915a141daf68b5a3f74dfeabd4f2f1f73dcafa47a8642b",
        )
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 320 * 1024)
        self.assertLessEqual(len(raw), 320 * 1024)


@unittest.skipUnless(
    GITLEAKS_BINARY and os.environ.get("PRODUCER_SOURCE_REVIEW_ROOT"),
    "Pinned producer replay requires GITLEAKS_BINARY and PRODUCER_SOURCE_REVIEW_ROOT",
)
class ProducerPrerequisiteNativeTests(unittest.TestCase):
    def test_source_proof_and_original_merge_boundaries(self) -> None:
        root = Path(os.environ["PRODUCER_SOURCE_REVIEW_ROOT"]).resolve(strict=True)
        for commit in (SOURCE_HEAD, TESTED_MERGE):
            self.assertEqual(
                scanner.git_output(root, "rev-parse", commit + ":" + SOURCE_PATH),
                SOURCE_BLOB,
            )
        self.assertEqual(
            scanner.git_output(root, "show", "--no-patch", "--format=%P", TESTED_MERGE),
            SOURCE_BASE + " " + SOURCE_HEAD,
        )
        source = scanner.git_bytes(root, "cat-file", "blob", SOURCE_HEAD + ":scripts/secrets_scan.py")
        self.assertEqual(len(source), 25770)
        review = scanner.git_bytes(root, "cat-file", "blob", SOURCE_HEAD + ":" + SOURCE_PATH)
        value = json.loads(review)["unchanged_controls"]["scripts/secrets_scan.py"]
        self.assertTrue(value == hashlib.sha256(source).hexdigest(), "Source proof changed")
        self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), IDENTITY[4])

        reviewed = scanner.load_reviewed_findings()
        matcher = scanner.is_reviewed_nonsecret

        def observe_scope(head, with_review):
            identities = []

            def observe(finding, entries, *, enabled):
                identity = scanner.finding_identity(finding)
                if identity:
                    self.assertTrue(finding["Secret"] == value, "Unexpected private match")
                    identities.append(identity)
                return matcher(finding, entries, enabled=enabled)

            with (
                patch.object(scanner, "load_reviewed_findings", return_value=(
                    reviewed if with_review else reviewed - {IDENTITY}
                )),
                patch.object(scanner, "is_reviewed_nonsecret", observe),
            ):
                code, summary = scanner.scan(
                    root, base=SOURCE_BASE, head=head, binary=GITLEAKS_BINARY,
                )
            expected = {IDENTITY}
            if head == TESTED_MERGE:
                expected.add((TESTED_MERGE, *IDENTITY[1:]))
            self.assertEqual(len(identities), len(expected))
            self.assertEqual(set(identities), expected)
            return (code, summary["detected_finding_count"],
                    summary["reviewed_nonsecret_count"], summary["finding_count"])

        self.assertEqual(observe_scope(SOURCE_HEAD, False), (1, 1, 0, 1))
        self.assertEqual(observe_scope(SOURCE_HEAD, True), (0, 1, 1, 0))
        self.assertEqual(observe_scope(TESTED_MERGE, True), (1, 2, 1, 1))


if __name__ == "__main__":
    unittest.main()
