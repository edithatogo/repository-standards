"""Exact public institutional ABN fragment; no personal TFN is reviewed."""

import hashlib
import json
import unittest
from unittest.mock import patch

import privacy_scan
import test_privacy_scan as fixtures


PATH = "docs/source-material/thesis-with-publication.md"
SOURCE_BLOB = "4a3dbbaa3e0db89bd6039a4f2c0683cc60e4648e"
FRAGMENT_SHA = "55c15f16e9ade3515f6ea4ca777f727662c71dce78fe1c8ae849d3ca32995c2a"


class PublicInstitutionalAbnRegistryTests(unittest.TestCase):
    def test_only_the_reviewed_public_source_span_is_admitted(self):
        identity = (SOURCE_BLOB, PATH, "AU_TFN", 443, 33613, 33624,
                    FRAGMENT_SHA, "repository")
        reviewed = privacy_scan.load_privacy_reviews()
        self.assertIn(identity, reviewed)
        self.assertEqual({item for item in reviewed if item[0] == SOURCE_BLOB
                          and item[1] == PATH}, {identity})


@unittest.skipUnless(fixtures.HAS_PRESIDIO, "Presidio runtime unavailable")
class PublicInstitutionalAbnRecognizerTests(fixtures.GitFixture):
    def test_public_abn_fragment_review_does_not_hide_a_neighboring_tfn(self):
        # Public corporate identifier, corroborated by TEQSA and the ABR.
        # The separate TFN-shaped value is the existing synthetic test vector.
        public_abn = " ".join(("84", "002", "705", "224"))
        synthetic_tfn = " ".join(("123", "456", "782"))
        text = "ABN: **" + public_abn + "**\nTFN: " + synthetic_tfn + "\n"
        self.put(PATH, text)
        self.commit()
        blob = self.git("rev-parse", "HEAD:" + PATH)
        recognizer = next(item for item in privacy_scan.build_recognizers()
                          if "AU_TFN" in item.supported_entities)
        matches = [item for item in recognizer.analyze(
            text=text, entities=recognizer.supported_entities, nlp_artifacts=None
        ) if item.score > 0]
        self.assertEqual(len(matches), 2)
        fragment = next(item for item in matches
                        if hashlib.sha256(text[item.start:item.end].encode()).hexdigest()
                        == FRAGMENT_SHA)
        self.assertEqual(text[fragment.start:fragment.end], public_abn[3:])
        self.assertNotEqual(blob, SOURCE_BLOB)

        # The real registry entry cannot exempt a different blob.
        baseline = privacy_scan.scan_repository(self.root, recognizers=[recognizer])
        self.assertEqual(baseline["blocking_findings"], 2)
        self.assertEqual(baseline["reviewed_nonidentifier_count"], 0)

        # Independently bind the disposable fixture to the actual recognized
        # span, to test the same exact-review mechanism on changed bytes.
        registry = self.root / "trusted-review.json"
        entry = {"blob": blob, "path": PATH, "entity": "AU_TFN", "line": 1,
                 "start": fragment.start, "end": fragment.end,
                 "value_sha256": FRAGMENT_SHA, "profile": "repository",
                 "reason": "Public institutional ABN fragment in a disposable test fixture.",
                 "evidence_urls": ["https://github.com/example/project/commit/" + blob]}
        registry.write_text(json.dumps({"schema_version": 1, "findings": [entry]}))
        with patch.object(privacy_scan, "TRUSTED_PRIVACY_REVIEWS", registry):
            report = privacy_scan.scan_repository(self.root, recognizers=[recognizer])
            sensitive = privacy_scan.scan_repository(
                self.root, profile="sensitive", recognizers=[recognizer])
        self.assertEqual(report["reviewed_nonidentifier_count"], 1)
        self.assertEqual(report["blocking_findings"], 1)
        self.assertEqual(sensitive["blocking_findings"], 2)
        self.assertNotIn(public_abn, json.dumps(report))
        self.assertNotIn(synthetic_tfn, json.dumps(report))
