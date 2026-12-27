import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = {
    ("apps/dashboard/public/data/licence_review_queue.csv", 5, 837, 843),
    ("data/derived/licence_review/licence_review_queue.csv", 5, 837, 843),
    ("data/derived/licence_review/licence_review_queue.jsonl", 4, 1408, 1414),
    ("data/derived/research_package/datapackage.json", 658, 22858, 22864),
    ("data/derived/research_package/ro-crate-metadata.json", 1295, 50139, 50145),
}


class ReimbursementByteSizeReviewTests(unittest.TestCase):
    def test_reviews_are_exact(self):
        data = json.loads((ROOT / "privacy/reviewed-privacy-findings.json").read_text())
        found = {
            (r["path"], r["line"], r["start"], r["end"])
            for r in data["findings"]
            if r["entity"] == "PHONE_NUMBER"
            and r["value_sha256"]
            == "944416528919d8bd703dab2416c33d6fb47c39cc459c6c0dca00735a85eaf78f"
        }
        self.assertTrue(SPECS <= found)


if __name__ == "__main__":
    unittest.main()
