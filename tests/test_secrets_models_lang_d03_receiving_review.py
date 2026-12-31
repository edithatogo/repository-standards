"""Admit only the observed D03 receiving checksum; retain existing scanner gates."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_models_lang_d03_source_review import (
    BINARY_SHA256,
    PRODUCER_BLOB,
    PRODUCER_PATH,
    SOURCE_BASE,
    SOURCE_BLOB,
    SOURCE_HEAD,
    SOURCE_PATH,
    SOURCE_SHA256,
    SUPPLIED_SOURCE,
    VALUE_SHA256,
    canonical,
    counts,
)
from test_secrets_scan import GITLEAKS_BINARY

RECEIVED = "8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2"
TREE = "393110bf3b89666db8817a2acd7937bd4419fa2b"
IDENTITY = (RECEIVED, SOURCE_PATH, "generic-api-key", 884, VALUE_SHA256)


class D03ReceivingRegistryTests(unittest.TestCase):
    def test_received_occurrence_is_exact_and_preserves_all_451_prior_reviews(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 452)
        self.assertEqual(
            hashlib.sha256(canonical(rows[:451])).hexdigest(),
            "696b2c27d1ba60bbf92d13c621d0a4bce7eda70ac15cfd8b883cdfac9b64aaf8",
        )
        reviews = scanner.load_reviewed_findings()
        self.assertEqual({row for row in reviews if row[0] == RECEIVED}, {IDENTITY})
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertLessEqual(scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size, 768 * 1024)

    def test_receiving_squash_does_not_gain_a_merge_copy_binding(self):
        reviews = scanner.load_reviewed_findings()
        self.assertIn(IDENTITY, reviews)
        self.assertFalse(any(row[0][0] == RECEIVED
                             for row in scanner.load_reviewed_merge_copies(reviews)))
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)
        self.assertEqual(scanner.MAX_MERGE_SOURCE_BYTES, 1024 * 1024)


@unittest.skipUnless(SUPPLIED_SOURCE, "Optional exact public source replay not requested")
class D03ReceivingSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GITLEAKS_BINARY:
            raise AssertionError("Exact receiving replay requires verified Gitleaks")
        cls.root = Path(SUPPLIED_SOURCE).resolve()
        cls.binary = str(Path(GITLEAKS_BINARY).resolve())
        if hashlib.sha256(Path(cls.binary).read_bytes()).hexdigest() != BINARY_SHA256:
            raise AssertionError("Gitleaks binary identity mismatch")

    def test_actual_squash_preserves_receipt_and_independently_reproduces_source_digest(self):
        self.assertEqual(scanner.git_output(self.root, "show", "-s", "--format=%P", RECEIVED),
                         SOURCE_BASE)
        self.assertEqual(scanner.git_output(self.root, "rev-parse", RECEIVED + "^{tree}"), TREE)
        original = scanner.git_bytes(self.root, "show", SOURCE_HEAD + ":" + SOURCE_PATH)
        received = scanner.git_bytes(self.root, "show", RECEIVED + ":" + SOURCE_PATH)
        self.assertTrue(received == original, "Original receipt changed in receiving squash")
        self.assertEqual((len(received), hashlib.sha256(received).hexdigest()), (39480, SOURCE_SHA256))
        self.assertEqual(scanner.git_output(self.root, "rev-parse", RECEIVED + ":" + SOURCE_PATH),
                         SOURCE_BLOB)
        code = scanner.git_bytes(self.root, "show", SOURCE_BASE + ":" + PRODUCER_PATH)
        self.assertEqual(len(code), 23716)
        self.assertEqual(scanner.git_output(self.root, "rev-parse", SOURCE_BASE + ":" + PRODUCER_PATH),
                         PRODUCER_BLOB)
        value = hashlib.sha256(code).hexdigest()
        self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), VALUE_SHA256)
        self.assertTrue(json.loads(received)["producer_source_files"][PRODUCER_PATH] == value,
                        "Public source does not reproduce received inventory field")
        self.assertTrue(value in received.decode().splitlines()[883], "Receipt line changed")

    def test_actual_squash_stays_blocked_without_its_one_exact_review(self):
        reviews = scanner.load_reviewed_findings()
        observed = set()
        original_check = scanner.is_reviewed_nonsecret

        def observe(finding, entries, *, enabled):
            observed.add(scanner.finding_identity(finding))
            return original_check(finding, entries, enabled=enabled)

        def run():
            observed.clear()
            with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
                code, result = scanner.scan(self.root, base=SOURCE_BASE, head=RECEIVED,
                                            binary=self.binary)
            self.assertEqual(observed, {IDENTITY})
            return counts(code, result)

        # Keep every existing merge-copy review enabled. A sole-parent receiving
        # occurrence needs its own exact review; copying source bytes is insufficient.
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - {IDENTITY}):
            self.assertEqual(run(), (1, 1, 0, 1))
        self.assertEqual(run(), (0, 1, 1, 0))


if __name__ == "__main__":
    unittest.main()
