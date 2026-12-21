import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import privacy_scan as scanner

BLOB = "df5aa86af5823ddf31f7e21710a24f26ceabd353"
PATH = "fixtures/connectivity-import/source-rows.json"
VALUE_SHA256 = "5b5a07329026411c045359bc8a8af9f3ebd4b27a02d6661c96a957a936ae8c04"
EXPECTED_SPANS = [
    (6, 290, 305),
    (19, 759, 774),
    (32, 1229, 1244),
    (45, 1695, 1710),
]


class DigitalEquityCoordinateReviewTests(unittest.TestCase):
    def test_four_tile_y_spans_are_reviewed_without_changing_prior_records(self):
        raw = (ROOT / "privacy" / "reviewed-privacy-findings.json").read_bytes()
        self.assertLessEqual(len(raw), scanner.MAX_PRIVACY_REVIEW_BYTES)
        registry = json.loads(raw)
        entries = registry["findings"]
        self.assertGreaterEqual(len(entries), 264)
        reviewed = scanner.load_privacy_reviews()
        for line, start, end in EXPECTED_SPANS:
            identity = (
                BLOB,
                PATH,
                "PHONE_NUMBER",
                line,
                start,
                end,
                VALUE_SHA256,
                "repository",
            )
            self.assertIn(identity, reviewed)

    def test_changed_blob_or_span_is_not_reviewed(self):
        reviewed = scanner.load_privacy_reviews()
        self.assertNotIn(
            (
                "0" * 40,
                PATH,
                "PHONE_NUMBER",
                6,
                290,
                305,
                VALUE_SHA256,
                "repository",
            ),
            reviewed,
        )
        self.assertNotIn(
            (
                BLOB,
                PATH,
                "PHONE_NUMBER",
                6,
                290,
                306,
                hashlib.sha256(b"different").hexdigest(),
                "repository",
            ),
            reviewed,
        )


if __name__ == "__main__":
    unittest.main()
