"""Bound the reviewed original greedy receipts without relaxing exact identity."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY


SOURCE = "bfa080443d75666719fc586b7cc2e08e61aedd5d"
BASE = "8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2"
TREE = "a097cca7a892f37b42c4733380a16650464b7d50"
DIRECTORY = ("conductor/tracks/qualification-system_20261229/evidence/"
             "native-greedy-20261230/run-52737469376/")
FINGERPRINTS = (
    "bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc",
    "2d53a5f787ed9a359b81c8877c9454ae47fbbf26d3c5e2ef052a503ce1defc21",
    "ffea302cff5ce9013a348886c87f45ae6f29430640670734956bfa7450c78dc4",
    "b744cc36cc78e34d785a68de53b4ad2783bf95dfd2ff1380cf033ee982d4920f",
)
FILES = (
    ("dflash2-receipt.json", "64f7c295da1414a5afba170ce21eff1b8016d1c5",
     "f25b4f354c931d37e6b8e30c7a13e1bdcb2b66cdced16874b660923f025ae18a", 19178, FINGERPRINTS),
    ("dspark-receipt.json", "5bcf6708f84c4f9a6b2d30e5e0411fa821b4d88a",
     "e924c66d19d66a5b2d54aaabae7bc8900b368a1993bc8d2183c743c32b4b5e5b", 18268, FINGERPRINTS[:1]),
    ("native-summary.json", "c37fa6c8a66fae0ecd1fd8e2b7ed05540896f24e",
     "21e3c2d427b067749be69e1e12ca34a21e5effbc86193195130a1c43769f6eae", 41117, FINGERPRINTS[1:]),
)
IDENTITIES = {(SOURCE, DIRECTORY + name, "generic-api-key", 1, value)
              for name, _, _, _, values in FILES for value in values}
COPIES = {(identity, SOURCE, blob, digest, 1)
          for name, blob, digest, _, values in FILES for value in values
          for identity in [(SOURCE, DIRECTORY + name, "generic-api-key", 1, value)]}
SOURCE_PATH = os.environ.get("MODELS_LANG_GREEDY_RECEIVING_SOURCE")
BINARY_SHA256 = "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class GreedyReceivingCapacityTests(unittest.TestCase):
    def check_limit(self, path, loader, bound, error):
        original = path.read_bytes()
        expected = loader()
        self.assertLessEqual(len(original), bound)
        with tempfile.TemporaryDirectory(prefix="greedy-review-capacity-") as directory:
            candidate = Path(directory) / "registry.json"
            attribute = ("TRUSTED_REVIEWED_FINDINGS" if path == scanner.TRUSTED_REVIEWED_FINDINGS
                         else "TRUSTED_MERGE_COPIES")
            with patch.object(scanner, attribute, candidate):
                candidate.write_bytes(original + b" " * (bound - len(original)))
                self.assertEqual(loader(), expected)
                candidate.write_bytes(candidate.read_bytes() + b" ")
                with self.assertRaisesRegex(scanner.ScanError, error):
                    loader()

    def test_exact_review_registry_remains_bounded(self):
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 736 * 1024)
        self.check_limit(scanner.TRUSTED_REVIEWED_FINDINGS, scanner.load_reviewed_findings,
                         736 * 1024, "invalid_reviewed_findings")

    def test_complete_file_copy_registry_remains_bounded(self):
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)
        reviewed = scanner.load_reviewed_findings()
        self.check_limit(scanner.TRUSTED_MERGE_COPIES,
                         lambda: scanner.load_reviewed_merge_copies(reviewed),
                         560 * 1024, "invalid_reviewed_merge_copies")
        self.assertEqual(scanner.MAX_MERGE_SOURCE_BYTES, 1024 * 1024)

    def test_all_452_preceding_reviews_and_15_copy_bindings_are_preserved(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        copies = json.loads(scanner.TRUSTED_MERGE_COPIES.read_bytes())["copies"]
        self.assertEqual(hashlib.sha256(canonical(rows[:452])).hexdigest(),
                         "867cc60faa87ebd5b0b4e14ad62e959b6c151bacbb66647a2f99719051b83608")
        self.assertEqual(hashlib.sha256(canonical(copies[:15])).hexdigest(),
                         "10c8cba16bf390cf64a4dfa2968a6312ef8052a9dc076684673a79d2a0b20ddd")

    def test_only_eight_observed_identities_and_eight_explicit_copies_are_added(self):
        reviews = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviews)
        self.assertEqual({row for row in reviews if row[0] == SOURCE}, IDENTITIES)
        self.assertEqual({row for row in copies if row[0][0] == SOURCE}, COPIES)
        self.assertEqual(len(IDENTITIES), 8)


@unittest.skipUnless(SOURCE_PATH, "Optional exact public receiving source replay not requested")
class GreedyReceivingSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GITLEAKS_BINARY:
            raise AssertionError("Exact source replay requires verified Gitleaks")
        cls.source, cls.binary = Path(SOURCE_PATH).resolve(), str(Path(GITLEAKS_BINARY).resolve())
        if hashlib.sha256(Path(cls.binary).read_bytes()).hexdigest() != BINARY_SHA256:
            raise AssertionError("Gitleaks binary identity differs")

    def test_exact_files_and_all_four_digests_reproduce_from_supplied_originals(self):
        self.assertEqual(scanner.git_output(self.source, "show", "-s", "--format=%P", SOURCE), BASE)
        self.assertEqual(scanner.git_output(self.source, "rev-parse", SOURCE + "^{tree}"), TREE)
        raw_archive = scanner.git_bytes(self.source, "show", SOURCE + ":" + DIRECTORY
                                        + "greedy-52737469376-original-byte-receiving.zip")
        self.assertEqual((len(raw_archive), hashlib.sha256(raw_archive).hexdigest()),
                         (412045, "1862318682691bc1b2388ecfadacb64698f3db8cbbe24143971927c322b5e458"))
        with zipfile.ZipFile(io.BytesIO(raw_archive)) as archive:
            documents = {}
            for name, blob, digest, size, _ in FILES:
                raw = scanner.git_bytes(self.source, "show", SOURCE + ":" + DIRECTORY + name)
                self.assertEqual(scanner.git_output(self.source, "ls-tree", "-z", SOURCE,
                                                     "--", DIRECTORY + name),
                                 "100644 blob " + blob + "\t" + DIRECTORY + name + "\0")
                self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (size, digest))
                self.assertTrue(raw == archive.read("originals/" + name), "Original receipt changed")
                self.assertEqual(len(raw.splitlines()), 1)
                documents[name] = json.loads(raw)
                self.assertEqual(documents[name]["admission"], "none")
            metadata = json.loads(archive.read("originals/metadata-target.json"))
            fields = metadata["tokenizer_witness"]["fields"]
            self.assertEqual((len(fields), len(canonical(fields))), (11, 1420))
            value = hashlib.sha256(canonical(fields)).hexdigest()
            self.assertTrue(value == metadata["tokenizer_witness"]["tokenizer_sha256"])
            self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), FINGERPRINTS[0])
            for name in ("dflash2-receipt.json", "dspark-receipt.json"):
                self.assertTrue(documents[name]["target"]["tokenizer_sha256"] == value)
            summary, portable = documents["native-summary.json"], documents["dflash2-receipt.json"]
            for ordinal, count, fingerprint in ((0, 24, 1), (1, 24, 1), (2, 9, 2),
                                                 (3, 9, 2), (4, 19, 3), (5, 19, 3)):
                worker = json.loads(archive.read(f"originals/arms/{ordinal:03d}/worker-result.json"))
                response = base64.b64decode(worker["raw_response_base64"], validate=True)
                self.assertEqual(hashlib.sha256(response).hexdigest(), worker["raw_response_sha256"])
                tokens = json.loads(response)["tokens"]
                self.assertEqual(len(tokens), count)
                self.assertTrue(all(type(token) is int and token >= 0 for token in tokens))
                value = hashlib.sha256(canonical(tokens)).hexdigest()
                self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), FINGERPRINTS[fingerprint])
                row = summary["observations"][ordinal]
                pair = next(p for p in portable["observations"] if p["pair_id"] == row["pair_id"])
                self.assertEqual(row["status"], "completed")
                self.assertTrue(row["output_token_sha256"] == value)
                self.assertTrue(pair[row["arm"]]["output_token_sha256"] == value)
            self.assertEqual(summary["observations"][6]["status"], "failed")
            self.assertEqual(len(summary["observations"]), 64)

    def observed_counts(self, root, head, expected, count):
        seen = []
        original = scanner.is_reviewed_nonsecret

        def observe(finding, entries, *, enabled):
            seen.append(scanner.finding_identity(finding))
            return original(finding, entries, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", side_effect=observe):
            code, result = scanner.scan(root, base=BASE, head=head, binary=self.binary)
        self.assertEqual(len(seen), count)
        self.assertEqual(set(seen), expected)
        return (code, result.get("detected_finding_count", result["finding_count"]),
                result.get("reviewed_nonsecret_count", 0), result["finding_count"])

    def test_actual_committed_occurrences_need_all_eight_exact_reviews(self):
        reviews = scanner.load_reviewed_findings()
        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - IDENTITIES), \
                patch.object(scanner, "load_reviewed_merge_copies", return_value=set()):
            self.assertEqual(self.observed_counts(self.source, SOURCE, IDENTITIES, 14), (1, 14, 0, 14))
        self.assertEqual(self.observed_counts(self.source, SOURCE, IDENTITIES, 14), (0, 14, 14, 0))

    def test_real_two_parent_merge_requires_exact_whole_file_bindings(self):
        with tempfile.TemporaryDirectory(prefix="greedy-receiving-merge-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet", str(root)], check=True, capture_output=True)
            common = Path(scanner.git_output(self.source, "rev-parse", "--git-common-dir"))
            if not common.is_absolute():
                common = self.source / common
            (root / ".git/objects/info/alternates").write_text(str(common.resolve() / "objects") + "\n")
            environment = scanner.clean_environment() | {
                "GIT_AUTHOR_NAME": "Synthetic Scanner Fixture", "GIT_COMMITTER_NAME": "Synthetic Scanner Fixture",
                "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}

            def commit(tree, *parents):
                args = ["git", "-C", str(root), "commit-tree", tree, "-m", "Private receiving fixture"]
                for parent in parents:
                    args.extend(("-p", parent))
                return subprocess.check_output(args, env=environment, stderr=subprocess.DEVNULL).decode().strip()

            receiver = commit(scanner.git_output(root, "rev-parse", BASE + "^{tree}"), BASE)
            merged = commit(TREE, receiver, SOURCE)
            expected = IDENTITIES | {(merged, *entry[1:]) for entry in IDENTITIES}
            reviews = scanner.load_reviewed_findings()
            copies = scanner.load_reviewed_merge_copies(reviews)
            with patch.object(scanner, "load_reviewed_merge_copies", return_value=copies - COPIES):
                self.assertEqual(self.observed_counts(root, merged, expected, 28), (1, 28, 14, 14))
            self.assertEqual(self.observed_counts(root, merged, expected, 28), (0, 28, 28, 0))


if __name__ == "__main__":
    unittest.main()
