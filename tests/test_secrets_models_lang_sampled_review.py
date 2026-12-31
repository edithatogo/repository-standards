"""Exact public tokenizer-checksum reviews; original matches stay private."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


ORIGINAL = "25ebac672b4c5d819e8a4b0453def8e7834f47c7"
ORIGINAL_BASE = "8d3661f98bd821644538a2691ce97b222ee51e01"
RECEIVED = "c4225a078815e13e730fc2e433786dc5a529d874"
RECEIVED_BASE = "13bf4bf3c01f5048d6af091e31e5ce62c699196a"
SOURCE_PATH = ("conductor/tracks/qualification-system_20261229/evidence/"
               "native-sampled-20261229/run-52515117129/receipt.json")
SOURCE_BLOB = "fba51b872250d6e944d374e54749797fb69f6b7c"
SOURCE_SHA256 = "6986af38ddba2281c8cac8f2b84d3f415000fe8157b5bc2e08421691d911ffa0"
VALUE_SHA256 = "bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc"
ARCHIVE_SHA256 = "31679ca0ce6cc467df8a8381fe17773af7a620f114812c12743ab9d5459a6396"
METADATA_SHA256 = "af8825a2686e52b4b4be61b0ee57ebbd186eaa5934a9ca1b67db82f908dd0256"
BINARY_SHA256 = "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509"
IDENTITIES = {(head, SOURCE_PATH, "generic-api-key", 1, VALUE_SHA256)
              for head in (ORIGINAL, RECEIVED)}
COPY = ((RECEIVED, SOURCE_PATH, "generic-api-key", 1, VALUE_SHA256),
        RECEIVED, SOURCE_BLOB, SOURCE_SHA256, 1)
SOURCE_ENV = ("MODELS_LANG_SAMPLED_ORIGINAL_SOURCE", "MODELS_LANG_SAMPLED_RECEIVED_SOURCE",
              "MODELS_LANG_SAMPLED_ARCHIVE")
REQUESTED = any(os.environ.get(name) for name in SOURCE_ENV)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def counts(code, result):
    return (code, result.get("detected_finding_count", result["finding_count"]),
            result.get("reviewed_nonsecret_count", 0), result["finding_count"])


class SampledReviewRegistryTests(unittest.TestCase):
    def test_preserves_445_prior_reviews_and_adds_two_exact_observed_identities(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 447)
        self.assertEqual(hashlib.sha256(canonical(rows[:445])).hexdigest(),
                         "7e871fb5693474c13e891d908e30d62572867bd182f56fb315e7ae540cb25267")
        actual = {row for row in scanner.load_reviewed_findings()
                  if row[0] in (ORIGINAL, RECEIVED)}
        self.assertEqual(actual, IDENTITIES)
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertLessEqual(scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size, 768 * 1024)

    def test_preserves_13_copy_bindings_and_adds_only_exact_received_file_copy(self):
        rows = json.loads(scanner.TRUSTED_MERGE_COPIES.read_bytes())["copies"]
        self.assertGreaterEqual(len(rows), 14)
        self.assertEqual(hashlib.sha256(canonical(rows[:13])).hexdigest(),
                         "358b9afc47d29994806b6f17e18e66ec07f17cf327637f6b96ef93963092d3e2")
        copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
        self.assertEqual({row for row in copies if row[0][0] in (ORIGINAL, RECEIVED)}, {COPY})
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)
        self.assertLessEqual(scanner.TRUSTED_MERGE_COPIES.stat().st_size, 560 * 1024)


@unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks binary unavailable; set GITLEAKS_BINARY")
class SampledReviewNativeControls(RepositoryCase):
    def setUp(self):
        super().setUp()
        # Entirely invented source metadata; no production matched value is copied.
        fields = [{"key": "tokenizer.synthetic_fixture", "size_bytes": 19,
                   "sha256": hashlib.sha256(b"invented tokenizer field").hexdigest()}]
        self.value = hashlib.sha256(canonical(fields)).hexdigest()
        self.path = "sampled-receipt.json"
        body = {"verifier_witnesses": [{"saved_transaction_witness": {
            "tokenizer_sha256": self.value}} for _ in range(70)]}
        self.raw = canonical(body) + b"\n"
        (self.root / self.path).write_bytes(self.raw)
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Invented repeated metadata checksum")
        self.origin = self.git("rev-parse", "HEAD")
        self.entry = {"commit": self.origin, "path": self.path, "rule_id": "generic-api-key",
                      "line": 1, "value_sha256": hashlib.sha256(self.value.encode()).hexdigest(),
                      "reason": "Checksum of invented tokenizer metadata in a temporary fixture.",
                      "evidence_urls": ["https://github.com/example/project/commit/" + self.origin]}
        self.registry = self.directory / "reviewed-findings.json"
        self.enterContext(patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", self.registry))

    def run_scan(self, entries, **options):
        self.registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
        code, result = self.scan(binary=GITLEAKS_BINARY, **options)
        # Even a test failure must not publish the invented match via summaries.
        self.assertNotIn(self.value, json.dumps(result))
        return counts(code, result)

    def test_repeated_findings_require_every_exact_coordinate_and_staged_still_blocks(self):
        self.assertEqual(self.run_scan([], base=self.base), (1, 70, 0, 70))
        self.assertEqual(self.run_scan([self.entry], base=self.base), (0, 70, 70, 0))
        for field, value in (("commit", "f" * 40), ("path", "other.json"),
                             ("rule_id", "github-pat"), ("line", 2), ("value_sha256", "0" * 64)):
            with self.subTest(field=field):
                self.assertEqual(self.run_scan([self.entry | {field: value}], base=self.base),
                                 (1, 70, 0, 70))
        self.git("reset", "--soft", self.base)
        self.assertEqual(self.run_scan([self.entry], staged=True), (1, 70, 0, 70))

    def test_unreviewed_neighbor_and_ordinary_copy_are_not_implicitly_admitted(self):
        # A second invented credential-shaped value is deliberately unreviewed.
        neighbor = "ghp_" + hashlib.sha256(b"invented unreviewed neighbor").hexdigest()[:36]
        (self.root / "neighbor.txt").write_text("api_key = " + neighbor + "\n")
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Invented unreviewed neighbor")
        self.assertEqual(self.run_scan([self.entry], base=self.base), (1, 71, 70, 1))
        self.git("checkout", "--quiet", "-b", "ordinary-copy", self.base)
        (self.root / self.path).write_bytes(self.raw)
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Unreviewed identical ordinary copy")
        self.assertEqual(self.run_scan([self.entry], base=self.base), (1, 70, 0, 70))


@unittest.skipUnless(REQUESTED, "Optional exact supplied models_lang source/archive replay not requested")
class SampledReviewSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all(os.environ.get(name) for name in SOURCE_ENV) or not GITLEAKS_BINARY:
            raise AssertionError("Exact source/archive replay requires all three paths and verified Gitleaks")
        cls.original, cls.received, cls.archive = (Path(os.environ[name]).resolve() for name in SOURCE_ENV)
        cls.binary = str(Path(GITLEAKS_BINARY).resolve())
        if hashlib.sha256(Path(cls.binary).read_bytes()).hexdigest() != BINARY_SHA256:
            raise AssertionError("Exact Gitleaks binary identity mismatch")

    def test_supplied_manifest_reproduces_all_observed_fields_and_original_failure(self):
        self.assertEqual(hashlib.sha256(self.archive.read_bytes()).hexdigest(), ARCHIVE_SHA256)
        with zipfile.ZipFile(self.archive) as archive:
            metadata_raw = archive.read("metadata-target.json")
            original_raw = archive.read("receipt.json")
        self.assertEqual((len(metadata_raw), hashlib.sha256(metadata_raw).hexdigest()),
                         (2827, METADATA_SHA256))
        metadata = json.loads(metadata_raw)["tokenizer_witness"]
        self.assertEqual((len(metadata["fields"]), len(canonical(metadata["fields"]))), (11, 1420))
        public_path = ("conductor/tracks/qualification-system_20261229/evidence/"
                       "native-load-20261229/run-52465040043/metadata-target.json")
        public_raw = scanner.git_bytes(self.original, "show",
                                       "8ffde4a5804272590d04ef2583d061f25ed71a6a:" + public_path)
        self.assertEqual((len(public_raw), hashlib.sha256(public_raw).hexdigest()),
                         (2252, "98e5a0aad13ddf011e20512c53b4fe72d8ce6fd18706ed7410ba55fc2acc311b"))
        self.assertTrue(json.loads(public_raw)["tokenizer_witness"]["fields"] == metadata["fields"],
                        "Public supplied field manifest differs from sampled archive")
        value = hashlib.sha256(canonical(metadata["fields"])).hexdigest()
        self.assertTrue(value == metadata["tokenizer_sha256"], "Supplied metadata derivation differs")
        self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), VALUE_SHA256)
        for root, head, parent in ((self.original, ORIGINAL, ORIGINAL_BASE),
                                   (self.received, RECEIVED, RECEIVED_BASE)):
            with self.subTest(revision=head):
                self.assertEqual(scanner.git_output(root, "show", "-s", "--format=%P", head), parent)
                self.assertEqual(scanner.git_output(root, "ls-tree", "-z", head, "--", SOURCE_PATH),
                                 "100644 blob " + SOURCE_BLOB + "\t" + SOURCE_PATH + "\0")
                raw = scanner.git_bytes(root, "show", head + ":" + SOURCE_PATH)
                self.assertTrue(raw == original_raw, "Original archive/received complete receipt differ")
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (235222, SOURCE_SHA256))
                self.assertEqual(len(raw.splitlines()), 1)
                receipt = json.loads(raw)
                self.assertEqual((receipt["status"], receipt["admission"]), ("failed", "none"))
                self.assertEqual(receipt["failure"], "ValueError: native resource observation unavailable")
                witnesses = receipt["verifier_witnesses"]
                self.assertEqual(len(witnesses), 70)
                self.assertTrue(all(row["saved_transaction_witness"]["tokenizer_sha256"] == value
                                    for row in witnesses), "Supplied tokenizer witness differs")

    def observed_counts(self, root, base, head, identities, occurrences):
        observed = []
        actual = scanner.is_reviewed_nonsecret

        def observe(finding, reviews, *, enabled):
            observed.append(scanner.finding_identity(finding))
            return actual(finding, reviews, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
            code, result = scanner.scan(root, base=base, head=head, binary=self.binary)
        self.assertEqual(len(observed), occurrences)
        self.assertEqual(set(observed), identities)
        return counts(code, result)

    def test_actual_original_and_squash_each_require_their_own_observed_identity(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        for root, base, head in ((self.original, ORIGINAL_BASE, ORIGINAL),
                                 (self.received, RECEIVED_BASE, RECEIVED)):
            with self.subTest(revision=head):
                identities = {(head, SOURCE_PATH, "generic-api-key", 1, VALUE_SHA256)}
                with patch.object(scanner, "load_reviewed_findings", return_value=reviews - identities), \
                        patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - {COPY}):
                    self.assertEqual(self.observed_counts(root, base, head, identities, 70), (1, 70, 0, 70))
                self.assertEqual(self.observed_counts(root, base, head, identities, 70), (0, 70, 70, 0))

    def test_new_two_parent_merge_requires_separately_bound_complete_file(self):
        with tempfile.TemporaryDirectory(prefix="sampled-reviewed-merge-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet", str(root)], check=True, capture_output=True)
            objects = Path(scanner.git_output(self.received, "rev-parse", "--git-common-dir"))
            if not objects.is_absolute():
                objects = self.received / objects
            (root / ".git/objects/info/alternates").write_text(str(objects.resolve() / "objects") + "\n")
            environment = scanner.clean_environment() | {
                "GIT_AUTHOR_NAME": "Synthetic Scanner Fixture", "GIT_COMMITTER_NAME": "Synthetic Scanner Fixture",
                "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            }

            def commit(tree, *parents):
                command = ["git", "-C", str(root), "commit-tree", tree, "-m", "Private scanner copy fixture"]
                for parent in parents:
                    command.extend(("-p", parent))
                return subprocess.check_output(command, env=environment, stderr=subprocess.DEVNULL).decode().strip()

            receiver = commit(scanner.git_output(root, "rev-parse", RECEIVED_BASE + "^{tree}"), RECEIVED_BASE)
            merge = commit(scanner.git_output(root, "rev-parse", RECEIVED + "^{tree}"), receiver, RECEIVED)
            identities = {(head, SOURCE_PATH, "generic-api-key", 1, VALUE_SHA256) for head in (RECEIVED, merge)}
            reviews = scanner.load_reviewed_findings()
            copies = scanner.load_reviewed_merge_copies(reviews)
            with patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - {COPY}):
                self.assertEqual(self.observed_counts(root, RECEIVED_BASE, merge, identities, 140),
                                 (1, 140, 70, 70))
            self.assertEqual(self.observed_counts(root, RECEIVED_BASE, merge, identities, 140),
                             (0, 140, 140, 0))


if __name__ == "__main__":
    unittest.main()
