"""Exact synthetic OCR geometry reviews preserve identifier detection boundaries."""

from __future__ import annotations

import hashlib
import json
import unittest
from collections import Counter
from unittest.mock import patch

import privacy_scan
import test_privacy_scan as fixtures


PREFIX = "evaluation/blood-gas/thermal-development-v1/"
RUN_PREFIX = PREFIX + "run-20261213/"
PATH = RUN_PREFIX + "clean/evidence/ocr.tsv"
IDENTITY_INVENTORY_SHA256 = (
    "06eb11a29f37223f70255b621945495636ee155474b5f7e97d05679f101887b0"
)
COUNTS = {
    "blur": 1,
    "clean": 1,
    "faded": 1,
    "jpeg": 1,
    "local-fade-band": 1,
    "missing-pco2": 1,
    "missing-specimen": 1,
    "ph-injection": 1,
    "skew-left": 5,
    "skew-right": 4,
    "strong-fade": 1,
    "unrelated-text": 1,
}


class RcagentBloodGasPublishedReviewTests(unittest.TestCase):
    def test_only_the_19_reconciled_geometry_spans_are_registered(self):
        reviewed = sorted(
            item for item in privacy_scan.load_privacy_reviews()
            if item[1].startswith(PREFIX)
        )
        self.assertEqual(len(reviewed), 19)
        self.assertEqual(
            Counter(item[1] for item in reviewed),
            Counter({RUN_PREFIX + case + "/evidence/ocr.tsv": count
                     for case, count in COUNTS.items()}),
        )
        self.assertEqual({item[2] for item in reviewed}, {"AU_TFN"})
        self.assertEqual({item[7] for item in reviewed}, {"repository"})
        encoded = json.dumps(reviewed, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), IDENTITY_INVENTORY_SHA256)


@unittest.skipUnless(fixtures.HAS_PRESIDIO, "Presidio runtime unavailable")
class RcagentBloodGasReviewBehaviorTests(fixtures.GitFixture):
    def setUp(self):
        super().setUp()
        # Zero-input invented geometry, using the existing checksum-valid
        # synthetic detector vector. No source OCR, patient or tax data is read.
        parts = ("123", "456", "782")
        self.geometry = "\t".join(parts)
        self.ocr_text = " ".join(parts)
        header = "\t".join((
            "level", "page_num", "block_num", "par_num", "line_num", "word_num",
            "left", "top", "width", "height", "conf", "text",
        ))
        self.geometry_row = "\t".join((
            "5", "1", "1", "1", "1", "1", *parts, "18", "99.0", "pH",
        ))
        self.text_row = "\t".join((
            "5", "1", "1", "1", "2", "1", "10", "20", "30", "18", "99.0",
            self.ocr_text,
        ))
        self.text = header + "\n" + self.geometry_row + "\n" + self.text_row + "\n"
        self.put(PATH, self.text)
        self.commit()
        self.blob = self.git("rev-parse", "HEAD:" + PATH)
        self.recognizer = next(item for item in privacy_scan.build_recognizers()
                               if "AU_TFN" in item.supported_entities)
        matches = [item for item in self.recognizer.analyze(
            text=self.text, entities=self.recognizer.supported_entities, nlp_artifacts=None
        ) if item.score > 0]
        self.assertEqual(len(matches), 2)
        self.assertEqual({self.text[item.start:item.end] for item in matches},
                         {self.geometry, self.ocr_text})
        geometry = next(item for item in matches
                        if self.text[item.start:item.end] == self.geometry)
        self.assertEqual(self.geometry_row.split("\t")[6:9], list(parts))
        self.assertEqual(self.text_row.split("\t")[11], self.ocr_text)
        self.entry = {
            "blob": self.blob, "path": PATH, "entity": "AU_TFN", "line": 2,
            "start": geometry.start, "end": geometry.end,
            "value_sha256": hashlib.sha256(self.geometry.encode()).hexdigest(),
            "profile": "repository",
            "reason": "Generated geometry columns in a disposable synthetic OCR regression fixture.",
            "evidence_urls": ["https://github.com/example/project/commit/" + self.blob],
        }
        self.registry = self.root / "trusted-review.json"
        self.write_review()

    def write_review(self, **overrides):
        self.registry.write_text(json.dumps({
            "schema_version": 1, "findings": [{**self.entry, **overrides}],
        }))

    def scan(self, **kwargs):
        with patch.object(privacy_scan, "TRUSTED_PRIVACY_REVIEWS", self.registry):
            return privacy_scan.scan_repository(self.root, recognizers=[self.recognizer],
                                                **kwargs)

    def assert_counts(self, report, reviewed, blocking):
        self.assertEqual((report["reviewed_nonidentifier_count"],
                          report["blocking_findings"]), (reviewed, blocking))
        self.assertEqual(report["status"], "blocking_findings")
        self.assertEqual(report["advisory_findings"], 0)
        self.assertEqual((report["files_selected"], report["files_scanned"]), (1, 1))
        self.assertEqual(report["skipped_count"], 0)
        self.assertTrue(report["coverage_complete"])
        raw = json.dumps(report)
        for value in (self.geometry, self.ocr_text, self.geometry.replace("\t", "")):
            self.assertNotIn(value, raw)
            self.assertNotIn(json.dumps(value)[1:-1], raw)

    def test_real_registry_does_not_admit_different_bytes_at_a_reviewed_path(self):
        report = privacy_scan.scan_repository(self.root, recognizers=[self.recognizer])
        self.assert_counts(report, 0, 2)

    def test_exact_geometry_review_keeps_numeric_ocr_text_blocking(self):
        report = self.scan()
        self.assert_counts(report, 1, 1)
        self.assertEqual(report["findings"], [
            {"path": PATH, "line": 2, "entity": "AU_TFN",
             "severity": "reviewed_nonidentifier", "count": 1},
            {"path": PATH, "line": 3, "entity": "AU_TFN",
             "severity": "blocking", "count": 1},
        ])

    def test_identical_geometry_at_an_unreviewed_span_remains_blocking(self):
        self.put(PATH, self.text + self.geometry_row + "\n")
        self.commit()
        # Bind the changed blob only, retaining the originally reviewed span.
        self.write_review(blob=self.git("rev-parse", "HEAD:" + PATH))
        self.assert_counts(self.scan(), 1, 2)

    def test_changed_header_or_new_text_revokes_the_whole_blob_review(self):
        variants = {
            "same_length_header_change": self.text.replace("left", "xpos", 1),
            "new_ocr_text": self.text + self.text_row + "\n",
        }
        for name, text in variants.items():
            with self.subTest(name=name):
                self.put(PATH, text)
                self.commit()
                self.assert_counts(self.scan(), 0, 3 if name == "new_ocr_text" else 2)

    def test_identical_bytes_at_an_unreviewed_path_remain_blocking(self):
        other = PREFIX + "unreviewed/evidence/ocr.tsv"
        self.put(other, self.text)
        self.git("rm", "--", PATH)
        self.commit()
        self.assertEqual(self.git("rev-parse", "HEAD:" + other), self.blob)
        self.assert_counts(self.scan(), 0, 2)

    def test_changed_identity_fields_do_not_apply_the_review(self):
        variants = {
            "blob": "1" * 40,
            "path": PREFIX + "unreviewed/evidence/ocr.tsv",
            "entity": "CREDIT_CARD",
            "line": self.entry["line"] + 1,
            "start": self.entry["start"] + 1,
            "end": self.entry["end"] + 1,
            "value_sha256": "0" * 64,
        }
        for field, value in variants.items():
            with self.subTest(field=field):
                self.write_review(**{field: value})
                self.assert_counts(self.scan(), 0, 2)

    def test_sensitive_profile_blocks_and_cannot_be_registered_as_a_review(self):
        self.assert_counts(self.scan(profile="sensitive"), 0, 2)
        self.write_review(profile="sensitive")
        with self.assertRaisesRegex(privacy_scan.ScanError, "invalid_privacy_reviews"):
            self.scan(profile="sensitive")

    def test_staged_content_stays_blocking_even_with_an_exact_index_blob_review(self):
        self.put(PATH, self.text + "\n")
        self.write_review(blob=self.git("rev-parse", ":" + PATH))
        report = self.scan(staged=True)
        self.assertEqual(report["scope"], "staged")
        self.assert_counts(report, 0, 2)
