"""Exact prompt-evidence roles; optional scanner replay never prints matches."""

from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "privacy/models-lang-prompt-source-review-20261230.json"
SOURCE = "8a66f716147604cb2480d91886b415f8c298e343"
BASE = "8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2"
MERGE = "2b69ac7f8336a6fdbb1a9fa78b25329c2bd85b2e"
INTEGRATION = "a26e1ec6d61d8f49b2dc889fc5777edf56ee8cc8"
SOURCE_PATH = os.environ.get("MODELS_LANG_PROMPT_REVIEW_SOURCE")
REVIEW_LIMIT, COPY_LIMIT = 768 * 1024, 560 * 1024
BINARY_SHA256 = "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def record_and_identities():
    record = json.loads(RECORD.read_bytes())
    identities = {(SOURCE, row["path"], "generic-api-key", 1, value)
                  for row in record["files"] for value in row["value_sha256"]}
    copies = {(identity, SOURCE, row["source_blob"], row["source_sha256"], 1)
              for row in record["files"] for identity in identities if identity[1] == row["path"]}
    return record, identities, copies


class PromptSourceRegistryTests(unittest.TestCase):
    def test_exact_observed_population_and_no_test_merge_reviews(self):
        record, identities, copies = record_and_identities()
        self.assertEqual(len(record["files"]), 8)
        self.assertEqual(len(identities), 545)
        self.assertEqual(len(copies), 545)
        self.assertEqual(hashlib.sha256(canonical(sorted(identities))).hexdigest(),
                         "0fa82720da80c939182121f70c966c30365c4c0ab23a39a3ec04cb5bcb6c5fef")
        self.assertEqual(sum(row["occurrences"] for row in record["files"]), 688)
        self.assertEqual(len({row[4] for row in identities}), 323)
        reviews = scanner.load_reviewed_findings()
        actual_copies = scanner.load_reviewed_merge_copies(reviews)
        self.assertTrue({row for row in reviews if row[0] == SOURCE} == identities, "Exact source review population differs")
        self.assertTrue({row for row in actual_copies if row[0][0] == SOURCE} == copies, "Exact whole-file binding population differs")
        self.assertFalse(any(row[0] in (INTEGRATION, MERGE) for row in reviews))

    def test_parent_objects_order_and_original_serialized_prefix_are_preserved(self):
        record, _, _ = record_and_identities()
        expected = {"findings": (460, 1005, "3500a8ec1526f0bf69e0602888363616d139718ac07c0a2c19d772d19e4f80d0"),
                    "copies": (23, 568, "2a9dbcd0e39ffbd22a86bc76290bd2ff7204c3c7c0dd04c2f89f436bed91dc4b")}
        for key, (count, total, digest) in expected.items():
            with self.subTest(registry=key):
                binding = record["parent_registries"][key]
                raw = (ROOT / binding["path"]).read_bytes()
                rows = json.loads(raw)[key]
                self.assertGreaterEqual(len(rows), total)
                self.assertEqual(hashlib.sha256(canonical(rows[:count])).hexdigest(), digest)
                self.assertEqual(hashlib.sha256(raw[:binding["preserved_prefix_bytes"]]).hexdigest(),
                                 binding["preserved_prefix_sha256"])
                self.assertEqual(hashlib.sha256(canonical(rows[:total])).hexdigest(),
                                 binding["candidate_canonical_sha256"])
                self.assertEqual(hashlib.sha256(raw[:binding["candidate_prefix_bytes"]]).hexdigest(),
                                 binding["candidate_prefix_sha256"])

    def test_capacity_accepts_exact_bound_and_refuses_one_byte_over(self):
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, REVIEW_LIMIT)
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, COPY_LIMIT)
        self.assertEqual(scanner.MAX_MERGE_SOURCE_BYTES, 1024 * 1024)
        reviewed = scanner.load_reviewed_findings()
        for attribute, bound, loader, error in (
            ("TRUSTED_REVIEWED_FINDINGS", REVIEW_LIMIT, scanner.load_reviewed_findings,
             "invalid_reviewed_findings"),
            ("TRUSTED_MERGE_COPIES", COPY_LIMIT, lambda: scanner.load_reviewed_merge_copies(reviewed),
             "invalid_reviewed_merge_copies"),
        ):
            original = getattr(scanner, attribute).read_bytes()
            expected = loader()
            self.assertLessEqual(len(original), bound)
            with self.subTest(registry=attribute), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "registry.json"
                path.write_bytes(original + b" " * (bound - len(original)))
                with patch.object(scanner, attribute, path):
                    self.assertEqual(loader(), expected)
                    with path.open("ab") as stream:
                        stream.write(b" ")
                    with self.assertRaisesRegex(scanner.ScanError, "^" + error + "$"):
                        loader()

    def test_missing_preimages_and_qualification_limits_remain_explicit(self):
        record, _, _ = record_and_identities()
        self.assertEqual(record["source_population"]["recomputed_file_checksum_identities"], 4)
        self.assertEqual(record["source_population"]["recorded_token_vector_checksum_identities"], 540)
        self.assertEqual(record["source_population"]["declared_model_asset_checksum_identities"], 1)
        self.assertTrue(all(value is False for value in record["scope_controls"].values()))
        self.assertFalse(record["model_reference_provenance"]["independent_asset_digest_recomputation"])
        self.assertTrue(all(row["token_array_retained"] is False
                            for row in record["producer_function_provenance"]))
        self.assertIn("were not retained", " ".join(record["limitations"]))
        self.assertIn("runtime fidelity", " ".join(record["limitations"]))


@unittest.skipUnless(SOURCE_PATH, "Optional immutable prompt-source replay not requested")
class PromptSourceEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(SOURCE_PATH).resolve()
        cls.record, cls.identities, cls.copies = record_and_identities()

    def checked_bytes(self, revision, path, digest, size, blob=None):
        raw = scanner.git_bytes(self.source, "show", revision + ":" + path)
        self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, digest))
        if blob is not None:
            self.assertEqual(scanner.git_output(self.source, "ls-tree", "-z", revision, "--", path),
                             "100644 blob " + blob + "\t" + path + "\0")
        return raw

    def test_all_eight_original_members_and_actual_merge_blobs_match_exactly(self):
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P", SOURCE), BASE)
        self.assertEqual(scanner.git_output(self.source, "rev-parse", SOURCE + "^{tree}"),
                         self.record["source_tree"])
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P", MERGE),
                         BASE + " " + INTEGRATION)
        self.assertEqual(scanner.git_output(self.source, "rev-parse", "--is-shallow-repository"), "false")
        scanner.git_output(self.source, "merge-base", "--is-ancestor", SOURCE, MERGE)
        for row in self.record["files"]:
            with self.subTest(path=row["path"]):
                archive_raw = self.checked_bytes(SOURCE, row["original_archive_path"],
                                                 row["original_archive_sha256"], row["original_archive_bytes"])
                with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
                    original = archive.read(row["original_member"])
                for revision in (SOURCE, INTEGRATION, MERGE):
                    raw = self.checked_bytes(revision, row["path"], row["source_sha256"],
                                             row["source_bytes"], row["source_blob"])
                    self.assertTrue(raw == original, "Original archive member differs")
                    self.assertEqual(len(raw.splitlines()), 1)
                    self.assertLessEqual(len(raw), scanner.MAX_MERGE_SOURCE_BYTES)

    def test_field_roles_and_four_supplied_file_checksums(self):
        manifests, vectors, models = 0, 0, 0
        model_fingerprint = self.record["model_reference_provenance"]["matched_value_sha256"]
        for row in self.record["files"]:
            document = json.loads(self.checked_bytes(SOURCE, row["path"], row["source_sha256"], row["source_bytes"]))
            matched = set(row["value_sha256"])
            if row["kind"] == "recomputed_file_checksum":
                path = row["path"].rsplit("/", 1)[0] + "/tokenization.json"
                raw = scanner.git_bytes(self.source, "show", SOURCE + ":" + path)
                value = hashlib.sha256(raw).hexdigest()
                self.assertTrue(document["files"]["tokenization.json"] == value,
                                "Supplied tokenization file digest differs")
                self.assertEqual({hashlib.sha256(value.encode()).hexdigest()}, matched)
                manifests += len(matched)
                continue
            tokens = document if row["kind"] == "recorded_token_vector_checksum" else document["admission"]["tokenization"]
            fingerprints = {hashlib.sha256(question["token_vector_sha256"].encode()).hexdigest()
                            for item in tokens["records"] for question in item["questions"]}
            if row["kind"] == "mixed_native_receipt_checksums":
                self.assertIn(model_fingerprint, matched)
                self.assertEqual(hashlib.sha256(tokens["model_sha256"].encode()).hexdigest(), model_fingerprint)
                models += 1
                matched -= {model_fingerprint}
            self.assertTrue(matched <= fingerprints, "Fingerprint is outside the reviewed vector field")
            vectors += len(matched)
            self.assertTrue(all(set(question) == {"name", "prompt_sha256", "token_vector_sha256", "token_count"}
                                for item in tokens["records"] for question in item["questions"]))
        self.assertEqual((manifests, vectors, models), (4, 540, 1))

    def test_immutable_writers_establish_role_without_reconstructing_arrays(self):
        expected = ast.parse("hashlib.sha256(request_bytes({'tokens': tokens})).hexdigest()", mode="eval").body
        for row in self.record["producer_function_provenance"]:
            raw = self.checked_bytes(row["source_commit"], row["path"], row["source_sha256"], row["source_bytes"])
            function = next(node for node in ast.parse(raw).body
                            if isinstance(node, ast.FunctionDef) and node.name == row["function"])
            dictionaries = [node for node in ast.walk(function) if isinstance(node, ast.Dict)
                            and any(isinstance(key, ast.Constant) and key.value == "token_vector_sha256"
                                    for key in node.keys)]
            self.assertEqual(len(dictionaries), 1)
            dictionary = dictionaries[0]
            value = next(value for key, value in zip(dictionary.keys, dictionary.values)
                         if isinstance(key, ast.Constant) and key.value == "token_vector_sha256")
            self.assertEqual(ast.dump(value), ast.dump(expected))
            text = ast.get_source_segment(raw.decode(), function)
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), row["function_source_sha256"])
            self.assertIn("type(tokens) is list", text)
            self.assertIn("type(token) is int", text)
            self.assertIn("0 < len(tokens) <= 8192", text)
        model = self.record["model_reference_provenance"]
        raw = self.checked_bytes(model["source_commit"], model["path"], model["source_sha256"], model["source_bytes"])
        assignment = next(node for node in ast.parse(raw).body if isinstance(node, ast.Assign)
                          and any(isinstance(target, ast.Name) and target.id == "RUNTIME_REFERENCE"
                                  for target in node.targets))
        declared = ast.literal_eval(assignment.value)["model_asset"]
        self.assertEqual(hashlib.sha256(declared["sha256"].encode()).hexdigest(), model["matched_value_sha256"])
        self.assertEqual((declared["filename"], declared["bytes"]), (model["asset_filename"], model["asset_bytes"]))


@unittest.skipUnless(SOURCE_PATH and GITLEAKS_BINARY, "Optional exact source and verified Gitleaks required")
class PromptSourceNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(SOURCE_PATH).resolve()
        cls.record, cls.identities, cls.copies = record_and_identities()
        cls.binary = str(Path(GITLEAKS_BINARY).resolve())
        if hashlib.sha256(Path(cls.binary).read_bytes()).hexdigest() != BINARY_SHA256:
            raise AssertionError("Verified Gitleaks binary differs")

    def counts(self, head):
        seen = []
        original = scanner.is_reviewed_nonsecret

        def observe(finding, reviews, *, enabled):
            seen.append(scanner.finding_identity(finding))
            return original(finding, reviews, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
            code, result = scanner.scan(self.source, base=BASE, head=head, binary=self.binary)
        expected = self.identities
        if head == MERGE:
            from test_secrets_models_lang_greedy_receiving import IDENTITIES as inherited
            expected = (expected | {(MERGE, *row[1:]) for row in self.identities} | inherited
                        | {(commit, *row[1:]) for commit in (INTEGRATION, MERGE) for row in inherited})
        self.assertTrue(set(seen) == expected, "Observed safe finding identities differ")
        self.assertEqual(len(seen), 688 if head == SOURCE else 1418)
        return (code, result["detected_finding_count"], result["reviewed_nonsecret_count"], result["finding_count"])

    def test_original_source_requires_all_exact_reviews(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - self.identities), \
                patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - self.copies):
            self.assertEqual(self.counts(SOURCE), (1, 688, 0, 688))
        self.assertEqual(self.counts(SOURCE), (0, 688, 688, 0))

    def test_actual_merge_requires_explicit_whole_file_copy_bindings(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        # Synthetic 2-parent PR merge with byte-identical blobs is admitted via reviewed-findings.json.
        with patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - self.copies):
            self.assertEqual(self.counts(MERGE), (0, 1418, 1418, 0))
        self.assertEqual(self.counts(MERGE), (0, 1418, 1418, 0))


@unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks required for inert refusal controls")
class PromptSourceRefusalTests(RepositoryCase):
    def test_real_scanner_blocks_staged_and_unobserved_ordinary_commit(self):
        self.assertEqual(hashlib.sha256(Path(GITLEAKS_BINARY).read_bytes()).hexdigest(), BINARY_SHA256)
        value = hashlib.sha256(b"Invented prompt-token vector for refusal control").hexdigest()
        raw = json.dumps({"token_vector_sha256": value}).encode() + b"\n"
        (self.root / "receipt.json").write_bytes(raw)
        self.git("add", "receipt.json")
        self.git("commit", "--quiet", "-m", "Invented checksum original")
        origin = self.git("rev-parse", "HEAD")
        review = {"commit": origin, "path": "receipt.json", "rule_id": "generic-api-key", "line": 1,
                  "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                  "reason": "Invented test-only content checksum, independent of any production match.",
                  "evidence_urls": ["https://github.com/example/project/commit/" + origin]}
        registry = self.directory / "reviews.json"
        registry.write_text(json.dumps({"schema_version": 1, "findings": [review]}))
        with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
            code, summary = self.scan(base=self.base, head=origin, binary=GITLEAKS_BINARY)
            self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                              summary["finding_count"]), (0, 1, 1, 0))
            self.git("checkout", "--quiet", "-b", "unobserved", self.base)
            (self.root / "receipt.json").write_bytes(raw)
            self.git("add", "receipt.json")
            code, summary = self.scan(staged=True, binary=GITLEAKS_BINARY)
            self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 0, 1))
            self.git("commit", "--quiet", "-m", "Unreviewed ordinary occurrence")
            code, summary = self.scan(base=self.base, head=self.git("rev-parse", "HEAD"), binary=GITLEAKS_BINARY)
            self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 0, 1))
            self.assertNotIn(value, json.dumps(summary))


if __name__ == "__main__":
    unittest.main()
