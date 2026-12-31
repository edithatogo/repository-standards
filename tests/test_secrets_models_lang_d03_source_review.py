"""Exact public D03 source-checksum review; no production match is a fixture."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


SOURCE_HEAD = "9ee8170fe894ae5a2f21363f16d04560de5c098c"
SOURCE_BASE = "35af8227bc62824fd2170e3965dbfaaa98e7fe7c"
SOURCE_PATH = ("conductor/tracks/qualification-system_20261229/evidence/"
               "native-d03-52557266059/d03-native-52557266059-independent-verification.json")
SOURCE_BLOB = "be3957fca31c9a183cb65275c0d7c7f24c02d301"
SOURCE_SHA256 = "d052111dd0fe8ee060dd39df418cedaab0d33e5b52ae8b75a16f43c4a543e697"
VALUE_SHA256 = "e57390c57985360cd3d4ae24ef121d144dbfd665aed78420a858fd69069f2a77"
PRODUCER_PATH = "training/decision_models/liquid_prompt_tokens.py"
PRODUCER_BLOB = "4999d9885aa8e75d9296b6bf21a2bd175622738f"
BINARY_SHA256 = "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509"
IDENTITY = (SOURCE_HEAD, SOURCE_PATH, "generic-api-key", 884, VALUE_SHA256)
COPY = (IDENTITY, SOURCE_HEAD, SOURCE_BLOB, SOURCE_SHA256, 884)
SUPPLIED_SOURCE = os.environ.get("MODELS_LANG_D03_REVIEW_SOURCE")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def counts(code, result):
    return (code, result.get("detected_finding_count", result["finding_count"]),
            result.get("reviewed_nonsecret_count", 0), result["finding_count"])


class D03SourceRegistryTests(unittest.TestCase):
    def test_preserves_447_prior_reviews_and_adds_only_the_actual_original(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertGreaterEqual(len(rows), 448)
        self.assertEqual(hashlib.sha256(canonical(rows[:447])).hexdigest(),
                         "4090a5e8d0744a1352eabe7ed9fab3a75598126d1c709bc37ececf3c42e3b322")
        self.assertEqual({row for row in scanner.load_reviewed_findings()
                          if row[0] == SOURCE_HEAD}, {IDENTITY})
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertLessEqual(scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size, 768 * 1024)

    def test_preserves_14_copy_bindings_and_requires_the_complete_original_file(self):
        rows = json.loads(scanner.TRUSTED_MERGE_COPIES.read_bytes())["copies"]
        self.assertGreaterEqual(len(rows), 15)
        self.assertEqual(hashlib.sha256(canonical(rows[:14])).hexdigest(),
                         "c6e6872697715b11634bb2e5ab7dd49430ec71c8155da56e945ae7de8eb34058")
        copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
        self.assertEqual({row for row in copies if row[0][0] == SOURCE_HEAD}, {COPY})
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)
        self.assertEqual(scanner.MAX_MERGE_SOURCE_BYTES, 1024 * 1024)
        self.assertLessEqual(scanner.TRUSTED_MERGE_COPIES.stat().st_size, 560 * 1024)


@unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks binary required; set GITLEAKS_BINARY")
class D03SourceNativeControls(RepositoryCase):
    def setUp(self):
        super().setUp()
        self.value = hashlib.sha256(b"Entirely invented source-file fixture.\n").hexdigest()
        self.path = "invented-source-inventory.json"
        self.raw = json.dumps({"producer_source_files": {PRODUCER_PATH: self.value}}, indent=2).encode() + b"\n"
        (self.root / self.path).write_bytes(self.raw)
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Invented source-checksum receipt")
        self.origin = self.git("rev-parse", "HEAD")
        self.entry = {"commit": self.origin, "path": self.path, "rule_id": "generic-api-key",
                      "line": 3, "value_sha256": hashlib.sha256(self.value.encode()).hexdigest(),
                      "reason": "Checksum of invented source bytes in a temporary scanner fixture.",
                      "evidence_urls": ["https://github.com/example/project/commit/" + self.origin]}
        self.copy = {"origin": {key: self.entry[key] for key in
                                ("commit", "path", "rule_id", "line", "value_sha256")},
                     "source_commit": self.origin,
                     "source_blob": self.git("rev-parse", self.origin + ":" + self.path),
                     "source_sha256": hashlib.sha256(self.raw).hexdigest(), "source_line": 3,
                     "reason": "Complete invented receipt bound to its original fixture commit.",
                     "evidence_urls": self.entry["evidence_urls"]}
        self.registry = self.directory / "exact-reviews.json"
        self.enterContext(patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", self.registry))

    def run_scan(self, entries, copies=(), **options):
        self.registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
        self.merge_registry.write_text(json.dumps({"schema_version": 1, "copies": list(copies)}))
        code, result = self.scan(binary=GITLEAKS_BINARY, **options)
        self.assertNotIn(self.value, json.dumps(result))
        return counts(code, result)

    def test_exact_coordinates_and_staged_input_have_distinct_dispositions(self):
        self.assertEqual(self.run_scan([], base=self.base), (1, 1, 0, 1))
        self.assertEqual(self.run_scan([self.entry], base=self.base), (0, 1, 1, 0))
        for field, value in (("commit", "f" * 40), ("path", "other.json"),
                             ("rule_id", "github-pat"), ("line", 4), ("value_sha256", "0" * 64)):
            with self.subTest(field=field):
                self.assertEqual(self.run_scan([self.entry | {field: value}], base=self.base),
                                 (1, 1, 0, 1))
        self.git("reset", "--soft", self.base)
        self.assertEqual(self.run_scan([self.entry], [self.copy], staged=True), (1, 1, 0, 1))

    def test_two_parent_copy_is_explicit_and_squash_or_changed_file_still_blocks(self):
        self.git("checkout", "--quiet", "-b", "receiver", self.base)
        (self.root / "README.md").write_text("Independent receiving fixture.\n")
        self.git("add", "README.md")
        self.git("commit", "--quiet", "-m", "Receiving fixture branch")
        self.git("merge", "--quiet", "--no-ff", "--no-edit", self.origin)
        self.assertEqual(self.run_scan([self.entry], base=self.base), (1, 2, 1, 1))
        self.assertEqual(self.run_scan([self.entry], [self.copy], base=self.base), (0, 2, 2, 0))
        for field, value in (("source_commit", self.base), ("source_blob", "f" * 40),
                             ("source_sha256", "0" * 64), ("source_line", 4)):
            with self.subTest(field=field):
                self.assertEqual(self.run_scan([self.entry], [self.copy | {field: value}],
                                               base=self.base), (1, 2, 1, 1))
        self.git("checkout", "--quiet", "-b", "squash", self.base)
        self.git("merge", "--quiet", "--squash", self.origin)
        self.git("commit", "--quiet", "-m", "Unreviewed sole-parent squash fixture")
        self.assertEqual(self.run_scan([self.entry], [self.copy], base=self.base), (1, 1, 0, 1))
        self.git("checkout", "--quiet", "-b", "changed-source", self.origin)
        (self.root / self.path).write_bytes(self.raw + b"\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Changed complete file fixture")
        changed = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "-b", "changed-receiver", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", changed)
        self.assertEqual(self.run_scan([self.entry], [self.copy], base=self.base), (1, 2, 1, 1))

    def test_unreviewed_neighbor_remains_blocking(self):
        neighbor = "ghp_" + hashlib.sha256(b"Invented unreviewed neighboring fixture.").hexdigest()[:36]
        (self.root / "neighbor.txt").write_text("api_key = " + neighbor + "\n")
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Unreviewed synthetic neighboring value")
        self.assertEqual(self.run_scan([self.entry], [self.copy], base=self.base), (1, 2, 1, 1))


@unittest.skipUnless(SUPPLIED_SOURCE, "Optional exact public source replay not requested")
class D03SourceOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GITLEAKS_BINARY:
            raise AssertionError("Exact source replay requires verified Gitleaks")
        cls.root = Path(SUPPLIED_SOURCE).resolve()
        cls.binary = str(Path(GITLEAKS_BINARY).resolve())
        if hashlib.sha256(Path(cls.binary).read_bytes()).hexdigest() != BINARY_SHA256:
            raise AssertionError("Gitleaks binary identity mismatch")

    def test_public_source_bytes_reproduce_the_unmodified_receipt_field(self):
        self.assertEqual(scanner.git_output(self.root, "show", "-s", "--format=%P", SOURCE_HEAD), SOURCE_BASE)
        raw = scanner.git_bytes(self.root, "show", SOURCE_HEAD + ":" + SOURCE_PATH)
        self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (39480, SOURCE_SHA256))
        self.assertEqual(scanner.git_output(self.root, "rev-parse", SOURCE_HEAD + ":" + SOURCE_PATH), SOURCE_BLOB)
        code = scanner.git_bytes(self.root, "show", SOURCE_BASE + ":" + PRODUCER_PATH)
        self.assertEqual(len(code), 23716)
        self.assertEqual(scanner.git_output(self.root, "rev-parse", SOURCE_BASE + ":" + PRODUCER_PATH), PRODUCER_BLOB)
        value = hashlib.sha256(code).hexdigest()
        self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), VALUE_SHA256)
        self.assertTrue(json.loads(raw)["producer_source_files"][PRODUCER_PATH] == value,
                        "Public producer source digest differs")
        self.assertTrue(value in raw.decode().splitlines()[883], "Exact public receipt line differs")

    def observed_counts(self, root, base, head):
        observed = []
        actual = scanner.is_reviewed_nonsecret

        def observe(finding, reviews, *, enabled):
            observed.append(scanner.finding_identity(finding))
            return actual(finding, reviews, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
            code, result = scanner.scan(root, base=base, head=head, binary=self.binary)
        self.assertTrue(all(item[1:] == IDENTITY[1:] for item in observed), "Unexpected scanner identity")
        return counts(code, result), {item[0] for item in observed}

    def test_actual_original_range_requires_its_exact_review(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - {IDENTITY}), \
                patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - {COPY}):
            self.assertEqual(self.observed_counts(self.root, SOURCE_BASE, SOURCE_HEAD),
                             ((1, 1, 0, 1), {SOURCE_HEAD}))
        self.assertEqual(self.observed_counts(self.root, SOURCE_BASE, SOURCE_HEAD),
                         ((0, 1, 1, 0), {SOURCE_HEAD}))

    def test_actual_source_in_private_two_parent_fixture_requires_the_copy_binding(self):
        with tempfile.TemporaryDirectory(prefix="d03-review-merge-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet", str(root)], check=True, capture_output=True)
            objects = Path(scanner.git_output(self.root, "rev-parse", "--git-common-dir"))
            if not objects.is_absolute():
                objects = self.root / objects
            (root / ".git/objects/info/alternates").write_text(str(objects.resolve() / "objects") + "\n")
            environment = scanner.clean_environment() | {
                "GIT_AUTHOR_NAME": "Synthetic Scanner Fixture", "GIT_COMMITTER_NAME": "Synthetic Scanner Fixture",
                "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            }

            def commit(tree, *parents):
                command = ["git", "-C", str(root), "commit-tree", tree, "-m", "Private source copy fixture"]
                for parent in parents:
                    command.extend(("-p", parent))
                return subprocess.check_output(command, env=environment, stderr=subprocess.DEVNULL).decode().strip()

            receiver = commit(scanner.git_output(root, "rev-parse", SOURCE_BASE + "^{tree}"), SOURCE_BASE)
            merge = commit(scanner.git_output(root, "rev-parse", SOURCE_HEAD + "^{tree}"), receiver, SOURCE_HEAD)
            copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
            with patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - {COPY}):
                self.assertEqual(self.observed_counts(root, SOURCE_BASE, merge), ((1, 2, 1, 1), {SOURCE_HEAD, merge}))
            self.assertEqual(self.observed_counts(root, SOURCE_BASE, merge), ((0, 2, 2, 0), {SOURCE_HEAD, merge}))


if __name__ == "__main__":
    unittest.main()
