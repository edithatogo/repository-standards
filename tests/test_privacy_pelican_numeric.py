"""Exact artwork geometry and acquisition byte counts retain privacy boundaries."""

import hashlib
import json
import unittest
from unittest.mock import patch

import privacy_scan
import test_privacy_scan as fixtures


PREFIX = "data/candidates/licensed-history/"
ARCHIVE_PATH = "data/sources/simon-archive-2026-12-15.json"
IDENTITY_INVENTORY_SHA256 = (
    "b3c77c58b22ead47b92be5d8d3651d8dd029a96029ba44a018cf482caccdaf01"
)


def _geometry_fixtures():
    """Format fixed public drawing coordinates; never ingest runtime data.

    The complete excerpt bytes still reach the real recognizers in disposable
    repositories. Coordinate arrays avoid storing detector-positive fixture
    strings in the producer source without adding any scanner exception.
    """
    paths = (
        ("M{} {} Q{} {} {} {} Q{} {} {} {} Z",
         (225, 95, 260, 95, 270, 105, 260, 115, 225, 110)),
        ("M{},{} Q{},{} {},{} Q{},{} {},{}",
         (295, 155, 310, 130, 315, 110, 318, 95, 310, 85)),
        ("M{},{} Q{},{} {},{}", (290, 115, 320, 130, 345, 138)),
        ("M{} {} C {} {} {} {} {} {} C {} {} {} {} {} {} C {} {} {} {} {} {} Z",
         (358, 250, 410, 238, 462, 268, 496, 306, 490, 318, 470, 316,
          452, 304, 418, 282, 384, 278, 352, 274)),
    )
    return tuple('<path d="' + template.format(*coordinates) + '"/>'
                 for template, coordinates in paths)


GEOMETRY = _geometry_fixtures()
CASES = (
    (PREFIX + "Qwen3.6-27B-PRISM-PRO-DQ-code.svg", "AU_TFN",
     GEOMETRY[0],
     "58752dcae4fd111f4f516ddd7cfb19d761c9a6a74a56213e6592c56736fe55ec"),
    (PREFIX + "Qwen3.6-27B-Q4KM.svg", "PHONE_NUMBER",
     GEOMETRY[1],
     "df4d91ffe3a0ebfbd9a0a229005bd4eb12e0ee4d0f604b4400ba56e4ce48e777"),
    (PREFIX + "Qwen3.6-35B-A3B-UD-IQ4_XS.svg", "PHONE_NUMBER",
     GEOMETRY[2],
     "23370ae7cd0e9cc0abd29151aff5b85911777f771cf510ad8691ea6950dc0386"),
    (PREFIX + "Qwen4-35B-A3B-NVFP4-KVFP8.svg", "AU_TFN",
     GEOMETRY[3],
     "58092c12aa436b7697d858ebc12203290e27a6f911ea14f85d95eb875824f0fe"),
    (ARCHIVE_PATH, "PHONE_NUMBER", '"byte_length": 133639,',
     "4a68fc94b9b2e0632aef6956f2d7445c617831e704d50b67ab0b163a2f8a3d5e"),
)


class PelicanPublishedReviewTests(unittest.TestCase):
    def test_only_the_five_reconciled_numeric_spans_are_registered(self):
        reviewed = sorted(
            item for item in privacy_scan.load_privacy_reviews()
            if item[1].startswith(PREFIX) or item[1] == ARCHIVE_PATH
        )
        self.assertEqual(len(reviewed), 5)
        self.assertEqual({(item[1], item[2]) for item in reviewed},
                         {(path, entity) for path, entity, _, _ in CASES})
        encoded = json.dumps(reviewed, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), IDENTITY_INVENTORY_SHA256)


@unittest.skipUnless(fixtures.HAS_PRESIDIO, "Presidio runtime unavailable")
class PelicanNumericReviewBehaviorTests(fixtures.GitFixture):
    def assert_review_boundary(self, case):
        path, entity, body, digest = case
        # Disposable excerpts, not the complete reviewed source blobs. Neighbor
        # controls use the existing synthetic TFN or ACMA fictional phone vector.
        neighbor = (" ".join(("123", "456", "782")) if entity == "AU_TFN"
                    else "+61 " + "491 " + "570 " + "006")
        label = "TFN" if entity == "AU_TFN" else "Phone"
        text = body + "\r\n" + label + ": " + neighbor + "\r\n"
        self.put(path, text.encode())
        self.commit()
        recognizer = next(item for item in privacy_scan.build_recognizers()
                          if entity in item.supported_entities)
        matches = [item for item in recognizer.analyze(
            text=text, entities=recognizer.supported_entities, nlp_artifacts=None
        ) if item.score > 0]
        self.assertEqual(len(matches), 2)
        numeric = next(item for item in matches
                       if hashlib.sha256(text[item.start:item.end].encode()).hexdigest()
                       == digest)

        def assert_counts(report, reviewed, blocking):
            self.assertEqual((report["reviewed_nonidentifier_count"],
                              report["blocking_findings"]), (reviewed, blocking))
            self.assertTrue(report["coverage_complete"])
            self.assertEqual((report["files_selected"], report["files_scanned"]), (1, 1))
            for value in (neighbor, text[numeric.start:numeric.end]):
                self.assertNotIn(value, json.dumps(report))

        # The published exact-source entries cannot admit these different bytes.
        assert_counts(privacy_scan.scan_repository(self.root, recognizers=[recognizer]), 0, 2)
        entry = {
            "blob": self.git("rev-parse", "HEAD:" + path), "path": path,
            "entity": entity, "line": 1, "start": numeric.start, "end": numeric.end,
            "value_sha256": digest, "profile": "repository",
            "reason": "Numeric geometry or byte count in a disposable regression fixture.",
            "evidence_urls": ["https://github.com/example/project/commit/" + "1" * 40],
        }
        registry = self.root / "trusted-review.json"

        def write_review():
            registry.write_text(json.dumps({"schema_version": 1, "findings": [entry]}))

        write_review()
        with patch.object(privacy_scan, "TRUSTED_PRIVACY_REVIEWS", registry):
            assert_counts(privacy_scan.scan_repository(self.root, recognizers=[recognizer]), 1, 1)
            assert_counts(privacy_scan.scan_repository(
                self.root, recognizers=[recognizer], profile="sensitive"), 0, 2)

            # Even an exact index-blob review does not apply to staged content.
            self.put(path, (text + "\n").encode())
            entry["blob"] = self.git("rev-parse", ":" + path)
            write_review()
            assert_counts(privacy_scan.scan_repository(
                self.root, recognizers=[recognizer], staged=True), 0, 2)

            # A newly repeated numeric span remains blocking after reviewing only
            # the first span in the changed fixture blob.
            self.put(path, (text + body + "\n").encode())
            self.commit()
            assert_counts(privacy_scan.scan_repository(self.root, recognizers=[recognizer]), 0, 3)
            entry["blob"] = self.git("rev-parse", "HEAD:" + path)
            write_review()
            assert_counts(privacy_scan.scan_repository(self.root, recognizers=[recognizer]), 1, 2)

    def test_quadratic_beak_geometry_keeps_neighboring_identifier_blocking(self):
        self.assert_review_boundary(CASES[0])

    def test_quadratic_neck_geometry_keeps_neighboring_contact_blocking(self):
        self.assert_review_boundary(CASES[1])

    def test_quadratic_pouch_geometry_keeps_neighboring_contact_blocking(self):
        self.assert_review_boundary(CASES[2])

    def test_cubic_body_geometry_keeps_neighboring_identifier_blocking(self):
        self.assert_review_boundary(CASES[3])

    def test_acquisition_byte_length_keeps_neighboring_contact_blocking(self):
        self.assert_review_boundary(CASES[4])
