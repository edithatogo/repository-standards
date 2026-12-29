"""Exact source-generated token-digest reviews; optional replay keeps values private."""

import base64
import hashlib
import json
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_models_lang_metadata_review import (
    DIRECTORY as METADATA_DIRECTORY, KNOWN as METADATA_KNOWN,
    ORIGINAL as METADATA_COMMIT, REQUESTED, canonical, source_and_binary,
)

BASE = "1ee2f67deb6798800cc19b01cc382649e2216b90"
ORIGINAL = "977ef0482cc6451bf45bf7a95a4e1337d76a2ae9"
TEST_MERGE = "bb1b84ead42403dc8ce61554a1ed61035ed9ecff"
TREE = "776a6eeca49f747ffb4444bf80a7ea00620d7fec"
DIRECTORY = (
    "conductor/tracks/qualification-system_20261229/evidence/"
    "native-greedy-20261229/run-52484516541/"
)
RULE = "generic-api-key"
# Fingerprints of matched checksum strings, never matched strings themselves.
VALUE_DIGESTS = (
    "bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc",
    "2d53a5f787ed9a359b81c8877c9454ae47fbbf26d3c5e2ef052a503ce1defc21",
    "ffea302cff5ce9013a348886c87f45ae6f29430640670734956bfa7450c78dc4",
    "b744cc36cc78e34d785a68de53b4ad2783bf95dfd2ff1380cf033ee982d4920f",
)
# Complete file identity, byte count, and applicable value fingerprints.
FILES = (
    ("dflash2-receipt.json", "7232d0e4d3f20efd6c6428e4dd1a857c1d936083",
     "82c3a3427a611ed2a6981355465f0f36308e717b654234b425d1134863ef7beb", 19046,
     VALUE_DIGESTS),
    ("dspark-receipt.json", "154c1d80cfc75cea5c34f3020198d93086393d0f",
     "1b009874dfd3f056b7091bba254465b333f92fb3833d3a8682273079b31a38bd", 18268,
     VALUE_DIGESTS[:1]),
    ("native-summary.json", "3425100efbe3b5f656fa3d9a09de21d23724a977",
     "2e12310135428d00db12d09d423a151a6334220530d69cef23a7ba7f970aa5fe", 40866,
     VALUE_DIGESTS[1:]),
)
IDENTITIES = {
    (ORIGINAL, DIRECTORY + name, RULE, 1, value)
    for name, _, _, _, values in FILES for value in values
}
COPY_IDENTITIES = {
    ((ORIGINAL, DIRECTORY + name, RULE, 1, value), ORIGINAL, blob, digest, 1)
    for name, blob, digest, _, values in FILES for value in values
}
# Ordinal, exact wrapper SHA256/size, token count, value index, pair, arm.
# The complete wrapper also binds its raw-response hash and size.
RESPONSES = (
    (0, "4707ab8b6369d9ca8ed7bde77a597e133f39d6b58f62c65fff5b9f3acfc9bba6",
     3490, 24, 1, 0, "baseline"),
    (1, "4ebf04fb954ed3ad3121143a52d38cd33d305da144fea96e2295fe0c7cea2aa1",
     3546, 24, 1, 0, "accelerated"),
    (2, "c2bdf86bd5a3c962f024680c04ba215eb0d161195901783f9726fa09990d3d60",
     3259, 9, 2, 1, "accelerated"),
    (3, "bc5a625075ef8a8edb13b64f93ae5e2d05d247cad41c2eb8acb51a1ba2792bd3",
     3207, 9, 2, 1, "baseline"),
    (4, "b49e5ca7ed7d914950a89f9084bcc6dd8b8b3c3bc287cb4a1f5c44d2604bf532",
     3422, 19, 3, 2, "baseline"),
)


class ModelsLangNativeReviewRegistryTests(unittest.TestCase):
    def test_preserves_429_reviews_and_exact_eight_source_identities(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 437)
        self.assertEqual(hashlib.sha256(canonical(rows[:429])).hexdigest(),
                         "7944539f439a5c48c700ace4b40fff09051a1542a5fb32f66ccf774fadefee46")
        reviews = scanner.load_reviewed_findings()
        self.assertEqual({row for row in reviews if row[0] == ORIGINAL}, IDENTITIES)
        self.assertFalse(any(row[0] == TEST_MERGE for row in reviews))

    def test_preserves_five_copies_and_eight_exact_whole_file_bindings(self):
        rows = json.loads(scanner.TRUSTED_MERGE_COPIES.read_bytes())["copies"]
        self.assertGreaterEqual(len(rows), 13)
        self.assertEqual(hashlib.sha256(canonical(rows[:5])).hexdigest(),
                         "193c69cb700ca4b7f5fe2876f8a14173b137360fc5dbbe4fab529a628fa7b154")
        copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
        self.assertEqual({row for row in copies if row[0][0] == ORIGINAL}, COPY_IDENTITIES)


@unittest.skipUnless(REQUESTED, "Optional pinned models_lang source/native replay not requested")
class ModelsLangNativeReviewSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.binary = source_and_binary()

    def checked_bytes(self, revision, path, digest, size, blob=None):
        if blob is not None:
            self.assertEqual(scanner.git_output(self.source, "ls-tree", "-z", revision, "--", path),
                             "100644 blob " + blob + "\t" + path + "\0")
        raw = scanner.git_bytes(self.source, "show", revision + ":" + path)
        self.assertEqual(len(raw), size)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
        return raw

    def documents(self):
        return {name: json.loads(self.checked_bytes(ORIGINAL, DIRECTORY + name, digest, size, blob))
                for name, blob, digest, size, _ in FILES}

    def test_exact_source_and_two_parent_merge_bind_complete_files(self):
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P", ORIGINAL), BASE)
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P", TEST_MERGE),
                         BASE + " " + ORIGINAL)
        for revision in (ORIGINAL, TEST_MERGE):
            self.assertEqual(scanner.git_output(self.source, "rev-parse", revision + "^{tree}"), TREE)
            for name, blob, digest, size, fingerprints in FILES:
                with self.subTest(revision=revision, file=name):
                    raw = self.checked_bytes(revision, DIRECTORY + name, digest, size, blob)
                    self.assertEqual(len(raw.splitlines()), 1)
                    document = json.loads(raw)
                    self.assertEqual(document["admission"], "none")
                    if name == "native-summary.json":
                        values = {row["output_token_sha256"] for row in document["observations"]
                                  if row["status"] == "completed"}
                    else:
                        values = {document["target"]["tokenizer_sha256"]} | {
                            row[arm]["output_token_sha256"] for row in document["observations"]
                            for arm in ("baseline", "accelerated") if row[arm]["status"] == "completed"
                        }
                    self.assertEqual({hashlib.sha256(v.encode()).hexdigest() for v in values},
                                     set(fingerprints))

    def test_four_values_recompute_from_supplied_fields_and_returned_arrays(self):
        documents = self.documents()
        _, blob, digest, size, fingerprint, field_count, field_bytes = METADATA_KNOWN[2]
        metadata = json.loads(self.checked_bytes(
            METADATA_COMMIT, METADATA_DIRECTORY + "metadata-target.json", digest, size, blob))
        # This is the already received identical eleven-field manifest, not a
        # reconstruction of the withheld or missing input to a checksum.
        fields = metadata["tokenizer_witness"]["fields"]
        self.assertEqual((len(fields), len(canonical(fields))), (field_count, field_bytes))
        value = hashlib.sha256(canonical(fields)).hexdigest()
        self.assertTrue(value == metadata["tokenizer_witness"]["tokenizer_sha256"],
                        "Supplied field-manifest checksum differs")
        self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), fingerprint)
        self.assertEqual(fingerprint, VALUE_DIGESTS[0])
        for name in ("dflash2-receipt.json", "dspark-receipt.json"):
            self.assertTrue(value == documents[name]["target"]["tokenizer_sha256"],
                            "Received target checksum differs from supplied metadata")
        for ordinal, digest, size, token_count, value_index, pair, arm in RESPONSES:
            with self.subTest(ordinal=ordinal):
                path = DIRECTORY + f"arms/{ordinal:03d}/step-003.json"
                wrapper = json.loads(self.checked_bytes(ORIGINAL, path, digest, size))
                raw = base64.b64decode(wrapper["raw_response_base64"], validate=True)
                self.assertEqual(len(raw), wrapper["response_bytes"])
                self.assertEqual(hashlib.sha256(raw).hexdigest(), wrapper["response_sha256"])
                tokens = json.loads(raw)["tokens"]
                self.assertEqual(len(tokens), token_count)
                self.assertTrue(all(type(token) is int for token in tokens))
                value = hashlib.sha256(canonical(tokens)).hexdigest()
                self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), VALUE_DIGESTS[value_index])
                for row in (documents["native-summary.json"]["observations"][ordinal],
                            documents["dflash2-receipt.json"]["observations"][pair][arm]):
                    self.assertEqual(row["status"], "completed")
                    self.assertTrue(value == row["output_token_sha256"],
                                    "Supplied response-array checksum differs")
        self.assertEqual(documents["native-summary.json"]["observations"][5]["status"], "failed")
        self.assertEqual(documents["dflash2-receipt.json"]["observations"][2]["accelerated"]["status"],
                         "failed")

    def counts(self, head):
        observed = set()
        original_check = scanner.is_reviewed_nonsecret

        def observe(finding, reviews, *, enabled):
            observed.add(scanner.finding_identity(finding))
            return original_check(finding, reviews, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
            code, result = scanner.scan(self.source, base=BASE, head=head, binary=self.binary)
        expected = IDENTITIES
        if head == TEST_MERGE:
            expected = expected | {(TEST_MERGE, *row[1:]) for row in IDENTITIES}
        self.assertEqual(observed, expected)
        return (code, result["detected_finding_count"],
                result["reviewed_nonsecret_count"], result["finding_count"])

    def test_native_original_range_requires_eight_exact_reviews_for_twelve_occurrences(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - IDENTITIES), \
                patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - COPY_IDENTITIES):
            self.assertEqual(self.counts(ORIGINAL), (1, 12, 0, 12))
        self.assertEqual(self.counts(ORIGINAL), (0, 12, 12, 0))

    def test_native_merge_requires_separate_whole_file_copy_reviews(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - IDENTITIES), \
                patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - COPY_IDENTITIES):
            self.assertEqual(self.counts(TEST_MERGE), (1, 24, 0, 24))
        with patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - COPY_IDENTITIES):
            self.assertEqual(self.counts(TEST_MERGE), (1, 24, 12, 12))
        self.assertEqual(self.counts(TEST_MERGE), (0, 24, 24, 0))


if __name__ == "__main__":
    unittest.main()
