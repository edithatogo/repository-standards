"""Exact public metadata reviews; optional native replay keeps matched bytes private."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, RepositoryCase


BASE = "5283a57a15b4ccd49cf71257a57f9d15f67b8011"
ORIGINAL = "8ffde4a5804272590d04ef2583d061f25ed71a6a"
HEAD = "a90badbd1d8af74c05c94433406f94ecad551a27"
TEST_MERGE = "823fea73798f5fbf3d14ea90fc664ec5a4d3253d"
RECEIVED = "c58832d5e77fe39bb196272fde285c0f97eb4e6f"
DIRECTORY = (
    "conductor/tracks/qualification-system_20261229/evidence/"
    "native-load-20261229/run-52465040043/"
)
RULE = "generic-api-key"
PREFIX_SHA256 = "9eada53ea66922fa0faff9fb060f40df5320f92f08796277edf694f916f671f0"
RECEIVED_PREFIX_SHA256 = "2582da5f18956e964277b3600ebbbf5652f692e47b1c0249c4a97ecff0f4d97b"
# Role, complete Git blob, complete-file SHA256, bytes, matched-value SHA256,
# number of retained tokenizer fields, canonical field-manifest bytes.
KNOWN = (
    ("dflash2", "bfb53356154d8d116a41579364d37a7bc97acdb4",
     "4aef8ebe2ed67beebb1feb88a8e54779fba2992ae0dcad743f5269f3bee52ebb", 2395,
     "6e5d7ef4991814b2d2226effca58cd3daf02599de95f4bf2e859f0e0a201b570", 12, 1551),
    ("dspark", "7603933de3b883fbc6738ba3d50821c65b15d946",
     "3255a774cd967805fac5e9b7a455b5eb4c683ae1a13a747dc90164e0882257ff", 2393,
     "6e5d7ef4991814b2d2226effca58cd3daf02599de95f4bf2e859f0e0a201b570", 12, 1551),
    ("target", "611384743e6e03608476fade66f6b1c39b97dfca",
     "98e5a0aad13ddf011e20512c53b4fe72d8ce6fd18706ed7410ba55fc2acc311b", 2252,
     "bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc", 11, 1420),
)
PATHS = {DIRECTORY + "metadata-" + row[0] + ".json" for row in KNOWN}
IDENTITIES = {
    (ORIGINAL, DIRECTORY + "metadata-" + role + ".json", RULE, 1, value_digest)
    for role, _, _, _, value_digest, _, _ in KNOWN
}
RECEIVED_IDENTITIES = {(RECEIVED, *row[1:]) for row in IDENTITIES}
SOURCE = os.environ.get("MODELS_LANG_REVIEW_SOURCE")
BINARY = os.environ.get("MODELS_LANG_REVIEW_BINARY")
REQUESTED = bool(SOURCE or BINARY)
HISTORICAL = "04cbc7b54fa040915b73a12a01d933a3662caf95"
HISTORICAL_PARENT = "79dab9f39b391d5264f71ff1691892a334d96f92"
HISTORICAL_PATH = (
    "conductor/tracks/local-model-qualification_20261108/evidence/"
    "lfm3-gguf-preflight-20261224/observed-reader-library-metadata.json"
)
HISTORICAL_BLOB = "066a47c9efb86303395ceb48d951b0a344c3e130"
FULL_HISTORY_MAIN = "6e12697f63e663822db5fb1ed1d46d2974b7966b"
HISTORICAL_ROWS = ((183, KNOWN[2]), (265, KNOWN[0]), (347, KNOWN[1]))
HISTORICAL_IDENTITIES = {
    (HISTORICAL, HISTORICAL_PATH, RULE, line, known[4])
    for line, known in HISTORICAL_ROWS
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def source_and_binary():
    if not SOURCE or not BINARY:
        raise AssertionError("Requested models_lang review needs both source and verified binary")
    source, binary = Path(SOURCE).resolve(strict=True), Path(BINARY).resolve(strict=True)
    if not source.is_dir() or not binary.is_file():
        raise AssertionError("Requested models_lang review capabilities are unavailable")
    version = subprocess.run(
        [str(binary), "version"], capture_output=True, check=True, timeout=10,
        env=scanner.clean_environment(),
    )
    if version.stdout.decode().strip() != "8.30.1":
        raise AssertionError("The source canary requires verified Gitleaks 8.30.1")
    if scanner.git_output(source, "rev-parse", "--is-shallow-repository") != "false":
        raise AssertionError("The source canary requires complete Git ancestry")
    return source, str(binary)


class ModelsLangMetadataRegistryTests(unittest.TestCase):
    def test_preserves_426_records_and_reviews_only_three_historical_coordinates(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 429)
        self.assertEqual(hashlib.sha256(canonical(rows[:426])).hexdigest(),
                         "407d82f72922b77de8d8254a2a8c6b14e22eaa0305ba23a615c326a6e9b079fe")
        reviews = scanner.load_reviewed_findings()
        self.assertEqual({row for row in reviews if row[0] == HISTORICAL},
                         HISTORICAL_IDENTITIES)
        self.assertFalse(any(row[0] in HISTORICAL_IDENTITIES
                             for row in scanner.load_reviewed_merge_copies(reviews)))
        self.assertLessEqual(scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size,
                             EXPECTED_REVIEW_REGISTRY_BYTES)

    def test_preserves_423_records_and_binds_the_actual_squash_only(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 426)
        self.assertEqual(hashlib.sha256(canonical(rows[:423])).hexdigest(), RECEIVED_PREFIX_SHA256)
        actual = {row for row in scanner.load_reviewed_findings()
                  if row[0] == RECEIVED and row[1] in PATHS}
        self.assertEqual(actual, RECEIVED_IDENTITIES)
        copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
        self.assertFalse(any(row[0] in RECEIVED_IDENTITIES for row in copies))

    def test_preserves_420_records_and_the_three_original_identities(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 423)
        self.assertEqual(hashlib.sha256(canonical(rows[:420])).hexdigest(), PREFIX_SHA256)
        actual = {row for row in scanner.load_reviewed_findings()
                  if row[0] == ORIGINAL and row[1] in PATHS}
        self.assertEqual(actual, IDENTITIES)
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, EXPECTED_REVIEW_REGISTRY_BYTES)
        self.assertLessEqual(scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size,
                             EXPECTED_REVIEW_REGISTRY_BYTES)

    def test_merge_reviews_bind_only_the_three_complete_original_files(self):
        expected = {
            ((ORIGINAL, DIRECTORY + "metadata-" + role + ".json", RULE, 1, value_digest),
             ORIGINAL, blob, source_digest, 1)
            for role, blob, source_digest, _, value_digest, _, _ in KNOWN
        }
        actual = {row for row in scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
                  if row[0][0] == ORIGINAL and row[0][1] in PATHS}
        self.assertEqual(actual, expected)
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)
        self.assertLessEqual(scanner.TRUSTED_MERGE_COPIES.stat().st_size, 560 * 1024)


@unittest.skipUnless(REQUESTED, "Optional pinned models_lang source/native replay not requested")
class ModelsLangMetadataSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.binary = source_and_binary()

    def test_historical_manifest_reproduces_exact_line_values_and_rejects_changed_identity(self):
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P",
                                            HISTORICAL), HISTORICAL_PARENT)
        self.assertEqual(scanner.git_output(self.source, "rev-parse",
                                            HISTORICAL + ":" + HISTORICAL_PATH), HISTORICAL_BLOB)
        raw = scanner.git_bytes(self.source, "show", HISTORICAL + ":" + HISTORICAL_PATH)
        self.assertEqual(len(raw), 26365)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "06d5e08d85a0dbaf214a95e88d32b947b3cb491ccbcf52e5adfbf9af595cb473")
        document = json.loads(raw)
        self.assertIs(document["model_loaded"], False)
        self.assertEqual(document["inference_attempts"], 0)
        self.assertEqual(document["admission"], "none")
        reviews = scanner.load_reviewed_findings()
        for asset, (line, known) in zip(document["assets"], HISTORICAL_ROWS, strict=True):
            with self.subTest(line=line):
                witness = asset["tokenizer_witness"]
                fields, value = witness["fields"], witness["tokenizer_sha256"]
                self.assertEqual(len(fields), known[5])
                self.assertEqual(len(canonical(fields)), known[6])
                self.assertTrue(hashlib.sha256(canonical(fields)).hexdigest() == value,
                                "Historical field-manifest digest differs")
                self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), known[4])
                self.assertTrue(value.encode() in raw.splitlines()[line - 1])
                finding = dict(Commit=HISTORICAL, File=HISTORICAL_PATH, RuleID=RULE,
                               StartLine=line, EndLine=line, Secret=value, Match=value)
                self.assertTrue(scanner.is_reviewed_nonsecret(finding, reviews, enabled=True))
                self.assertFalse(scanner.is_reviewed_nonsecret(finding, reviews, enabled=False))
                for key, changed in {"Commit": FULL_HISTORY_MAIN, "File": HISTORICAL_PATH + ".other",
                                     "RuleID": "another-rule", "StartLine": line + 1,
                                     "Secret": value + "0"}.items():
                    self.assertFalse(scanner.is_reviewed_nonsecret(
                        {**finding, key: changed}, reviews, enabled=True))
                self.assertFalse(scanner.is_reviewed_nonsecret(
                    {key: value for key, value in finding.items() if key != "Commit"},
                    reviews, enabled=True))

    def test_native_full_history_keeps_other_ref_findings_and_needs_exact_reviews(self):
        # Fix the two observed public refs without importing unrelated local branches.
        with tempfile.TemporaryDirectory(prefix="models-lang-full-history-") as directory:
            root = Path(directory)
            for args in (("init", "--quiet"),
                         ("fetch", "--quiet", "--no-tags", str(self.source),
                          FULL_HISTORY_MAIN + ":refs/heads/current",
                          HISTORICAL + ":refs/heads/historical"),
                         ("symbolic-ref", "HEAD", "refs/heads/current")):
                subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                               check=True, timeout=60, env=scanner.clean_environment())
            observed = set()
            original_check = scanner.is_reviewed_nonsecret

            def observe(finding, reviews, *, enabled):
                observed.add(scanner.finding_identity(finding))
                return original_check(finding, reviews, enabled=enabled)

            def counts():
                observed.clear()
                with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
                    code, result = scanner.scan(root, full_history=True, binary=self.binary)
                self.assertEqual(result["mode"], "full_history")
                self.assertEqual(observed, RECEIVED_IDENTITIES | HISTORICAL_IDENTITIES)
                return (code, result["detected_finding_count"],
                        result["reviewed_nonsecret_count"], result["finding_count"])

            reviews = scanner.load_reviewed_findings()
            with patch.object(scanner, "load_reviewed_findings",
                              return_value=reviews - HISTORICAL_IDENTITIES):
                self.assertEqual(counts(), (1, 6, 3, 3))
            self.assertEqual(counts(), (0, 6, 6, 0))

    def test_exact_public_bytes_reproduce_field_manifests_and_scanner_coordinates(self):
        def git(*args):
            return scanner.git_output(self.source, *args)

        self.assertEqual(git("show", "-s", "--format=%P", ORIGINAL), BASE)
        self.assertEqual(git("show", "-s", "--format=%P", RECEIVED), BASE)
        self.assertEqual(git("show", "-s", "--format=%P", TEST_MERGE), BASE + " " + HEAD)
        self.assertEqual(git("merge-base", ORIGINAL, HEAD), ORIGINAL)
        for role, blob, source_digest, size, value_digest, field_count, field_bytes in KNOWN:
            path = DIRECTORY + "metadata-" + role + ".json"
            with self.subTest(role=role):
                for revision in (ORIGINAL, HEAD, TEST_MERGE, RECEIVED):
                    self.assertEqual(git("rev-parse", revision + ":" + path), blob)
                    self.assertEqual(git("ls-tree", "-z", revision, "--", path),
                                     "100644 blob " + blob + "\t" + path + "\0")
                raw = scanner.git_bytes(self.source, "show", ORIGINAL + ":" + path)
                self.assertEqual(len(raw), size)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), source_digest)
                document = json.loads(raw)
                fields = document["tokenizer_witness"]["fields"]
                self.assertEqual(len(fields), field_count)
                self.assertEqual(len(canonical(fields)), field_bytes)
                value = document["tokenizer_witness"]["tokenizer_sha256"]
                self.assertTrue(hashlib.sha256(canonical(fields)).hexdigest() == value,
                                "Retained tokenizer manifest digest differs")
                self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), value_digest)
                self.assertEqual(len(raw.splitlines()), 1)
                self.assertTrue(value.encode() in raw.splitlines()[0])
                self.assertEqual(document["evidence_kind"], "observed_read_only_gguf_metadata")
                self.assertIs(document["model_loaded"], False)
                self.assertEqual(document["inference_attempts"], 0)
                self.assertEqual(document["admission"], "none")

    def test_identity_changes_disabled_review_and_missing_commit_are_rejected(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        for role, _, _, _, _, _, _ in KNOWN:
            path = DIRECTORY + "metadata-" + role + ".json"
            raw = scanner.git_bytes(self.source, "show", ORIGINAL + ":" + path)
            value = json.loads(raw)["tokenizer_witness"]["tokenizer_sha256"]
            finding = dict(Commit=ORIGINAL, File=path, RuleID=RULE, StartLine=1,
                           EndLine=1, Secret=value, Match=value)
            self.assertTrue(scanner.is_reviewed_nonsecret(finding, reviews, enabled=True))
            self.assertFalse(scanner.is_reviewed_nonsecret(finding, reviews, enabled=False))
            changes = {"Commit": BASE, "File": path + ".other", "RuleID": "another-rule",
                       "StartLine": 2, "Secret": value + "0"}
            for key, changed in changes.items():
                with self.subTest(role=role, changed_field=key):
                    self.assertFalse(scanner.is_reviewed_nonsecret(
                        {**finding, key: changed}, reviews, enabled=True))
            without_commit = {k: v for k, v in finding.items() if k != "Commit"}
            self.assertFalse(scanner.is_reviewed_nonsecret(without_commit, reviews, enabled=True))
            merged = {**finding, "Commit": TEST_MERGE}
            self.assertTrue(scanner.is_reviewed_merge_copy(merged, copies, self.source, enabled=True))
            for changed in ({"Commit": ORIGINAL}, {"Commit": ""}, {"File": path + ".other"},
                            {"RuleID": "another-rule"}, {"StartLine": 2}, {"Secret": value + "0"}):
                self.assertFalse(scanner.is_reviewed_merge_copy(
                    {**merged, **changed}, copies, self.source, enabled=True))
            self.assertFalse(scanner.is_reviewed_merge_copy(merged, copies, self.source, enabled=False))
            related = {row for row in copies if row[0][1] == path}
            wrong_hash = {(origin, source, blob, "0" * 64, line)
                          for origin, source, blob, _, line in related}
            self.assertFalse(scanner.is_reviewed_merge_copy(
                merged, wrong_hash, self.source, enabled=True))
            wrong_blob = {(origin, source, "f" * 40, digest, line)
                          for origin, source, _, digest, line in related}
            self.assertFalse(scanner.is_reviewed_merge_copy(
                merged, wrong_blob, self.source, enabled=True))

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
        elif head == RECEIVED:
            expected = RECEIVED_IDENTITIES
        self.assertEqual(observed, expected)
        return (code, result["detected_finding_count"],
                result["reviewed_nonsecret_count"], result["finding_count"])

    def test_native_original_range_has_three_exact_reviews(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - IDENTITIES), \
                patch.object(scanner, "load_reviewed_merge_copies",
                             return_value={row for row in copies if row[0] not in IDENTITIES}):
            self.assertEqual(self.counts(HEAD), (1, 3, 0, 3))
        self.assertEqual(self.counts(HEAD), (0, 3, 3, 0))

    def test_native_merge_needs_three_separate_whole_file_copy_reviews(self):
        copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
        with patch.object(scanner, "load_reviewed_merge_copies",
                          return_value={row for row in copies if row[0] not in IDENTITIES}):
            self.assertEqual(self.counts(TEST_MERGE), (1, 6, 3, 3))
        self.assertEqual(self.counts(TEST_MERGE), (0, 6, 6, 0))

    def test_native_squash_needs_three_exact_actual_commit_reviews(self):
        reviews = scanner.load_reviewed_findings()
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - RECEIVED_IDENTITIES):
            self.assertEqual(self.counts(RECEIVED), (1, 3, 0, 3))
        self.assertEqual(self.counts(RECEIVED), (0, 3, 3, 0))


@unittest.skipUnless(REQUESTED, "Optional pinned models_lang source/native replay not requested")
class ModelsLangMetadataStagedTests(RepositoryCase):
    def test_identical_staged_receipts_remain_three_blocking_findings(self):
        source, binary = source_and_binary()
        for role, blob, _, _, _, _, _ in KNOWN:
            path = DIRECTORY + "metadata-" + role + ".json"
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(scanner.git_bytes(source, "cat-file", "blob", blob))
            self.git("add", "--", path)
        code, result = scanner.scan(self.root, staged=True, binary=binary)
        self.assertEqual((code, result["detected_finding_count"],
                          result["reviewed_nonsecret_count"], result["finding_count"]),
                         (1, 3, 0, 3))


if __name__ == "__main__":
    unittest.main()
