"""Exact review of the observed models_lang receiving squash, not future commits."""

import hashlib
import json
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_models_lang_native_token_review import (
    DIRECTORY, FILES, IDENTITIES, ORIGINAL, REQUESTED, canonical, source_and_binary,
)

RECEIVED = "6ac688654892db42626e9d4326c457c02ff1794a"
PARENT = "bd9799aa64b67fa271e9960a1ec30635b7ecc25c"
TREE = "53477cdd9f30b01bbb745b1515b4b4ec416bc3d9"
RECEIVED_IDENTITIES = {(RECEIVED, *row[1:]) for row in IDENTITIES}


class ModelsLangNativeReceivingRegistryTests(unittest.TestCase):
    def test_preserves_437_reviews_and_binds_only_eight_actual_squash_identities(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 445)
        self.assertEqual(hashlib.sha256(canonical(rows[:437])).hexdigest(),
                         "2a13372d7cdb8807271739f3369a1c56a3972229e407155627349b1c9d2cc1b9")
        reviews = scanner.load_reviewed_findings()
        self.assertEqual({row for row in reviews if row[0] == RECEIVED}, RECEIVED_IDENTITIES)
        copy_rows = json.loads(scanner.TRUSTED_MERGE_COPIES.read_bytes())["copies"]
        self.assertGreaterEqual(len(copy_rows), 13)
        self.assertEqual(hashlib.sha256(canonical(copy_rows[:13])).hexdigest(),
                         "358b9afc47d29994806b6f17e18e66ec07f17cf327637f6b96ef93963092d3e2")
        copies = scanner.load_reviewed_merge_copies(reviews)
        self.assertFalse(any(row[0][0] == RECEIVED for row in copies))
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)


@unittest.skipUnless(REQUESTED, "Optional pinned models_lang source/native replay not requested")
class ModelsLangNativeReceivingSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.binary = source_and_binary()

    def test_received_single_parent_tree_keeps_original_bytes_and_failed_arm(self):
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P", RECEIVED), PARENT)
        self.assertEqual(scanner.git_output(self.source, "rev-parse", RECEIVED + "^{tree}"), TREE)
        documents = {}
        for name, blob, digest, size, _ in FILES:
            path = DIRECTORY + name
            with self.subTest(file=name):
                for revision in (ORIGINAL, RECEIVED):
                    self.assertEqual(scanner.git_output(self.source, "ls-tree", "-z", revision, "--", path),
                                     "100644 blob " + blob + "\t" + path + "\0")
                original = scanner.git_bytes(self.source, "show", ORIGINAL + ":" + path)
                received = scanner.git_bytes(self.source, "show", RECEIVED + ":" + path)
                self.assertTrue(received == original, "Complete received file differs from reviewed source")
                self.assertEqual((len(received), hashlib.sha256(received).hexdigest()), (size, digest))
                documents[name] = json.loads(received)
                self.assertEqual(documents[name]["admission"], "none")
        self.assertEqual(documents["native-summary.json"]["observations"][5]["status"], "failed")
        self.assertEqual(documents["dflash2-receipt.json"]["observations"][2]["accelerated"]["status"],
                         "failed")
        for name in ("arms/005/supervision.json", "ledger/005.result.json"):
            path = DIRECTORY + name
            original = scanner.git_bytes(self.source, "show", ORIGINAL + ":" + path)
            received = scanner.git_bytes(self.source, "show", RECEIVED + ":" + path)
            self.assertTrue(received == original, "Failed-arm terminal bytes changed during receiving")
            document = json.loads(received)
            self.assertEqual((document["record"] if name.startswith("ledger/") else document)["status"],
                             "failed")

    def test_native_squash_needs_exact_reviews_and_cannot_use_existing_merge_copies(self):
        observed = set()
        original_check = scanner.is_reviewed_nonsecret

        def observe(finding, reviews, *, enabled):
            observed.add(scanner.finding_identity(finding))
            return original_check(finding, reviews, enabled=enabled)

        def counts():
            observed.clear()
            with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
                code, result = scanner.scan(self.source, base=PARENT, head=RECEIVED, binary=self.binary)
            self.assertEqual(observed, RECEIVED_IDENTITIES)
            return (code, result["detected_finding_count"],
                    result["reviewed_nonsecret_count"], result["finding_count"])

        reviews = scanner.load_reviewed_findings()
        # Keep every existing whole-file copy binding enabled. The actual
        # single-parent squash still needs its own eight exact identities.
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - RECEIVED_IDENTITIES):
            self.assertEqual(counts(), (1, 12, 0, 12))
        self.assertEqual(counts(), (0, 12, 12, 0))


if __name__ == "__main__":
    unittest.main()
