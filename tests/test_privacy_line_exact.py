import json
import unittest
from pathlib import Path


class LineExactReviewTests(unittest.TestCase):
    def test_generated_package_reviews_are_line_exact(self):
        data = json.loads(Path("privacy/reviewed-privacy-findings.json").read_text())
        paths = {
            "data/derived/research_package/datapackage.json",
            "data/derived/research_package/ro-crate-metadata.json",
        }
        entries = [
            item
            for item in data["findings"]
            if item["path"] in paths and item["entity"] == "PHONE_NUMBER"
        ]
        self.assertEqual(len(entries), 2)
        for entry in entries:
            self.assertEqual(len(entry["line_sha256"]), 64)
            self.assertEqual(
                entry["value_sha256"],
                "944416528919d8bd703dab2416c33d6fb47c39cc459c6c0dca00735a85eaf78f",
            )


if __name__ == "__main__":
    unittest.main()
