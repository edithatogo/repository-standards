"""Reviewed source digests must not admit different findings or staged values."""
import json
from pathlib import Path
import unittest

import secrets_scan as scanner

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = "conductor/tracks/template_consolidation_20261212/publication-security-review.json"
SOURCE_COMMIT = "f246172d5a8d5f5a743beb4c5b02516b1d94f8ae"
LOCATIONS = (
    (33, "publishing/arxiv/.github/workflows/privacy-secrets.yml"),
    (40, "publishing/arxiv-latex/.github/workflows/privacy-secrets.yml"),
    (43, "publishing/project-pages/overlay/.github/workflows/privacy-secrets.yml"),
)


class TemplateReviewAdmissionTests(unittest.TestCase):
    def test_reviewed_originals_require_every_coordinate_and_value(self):
        data = json.loads((ROOT / RECEIPT).read_text())
        reviewed = scanner.load_reviewed_findings()
        for line, path in LOCATIONS:
            identifier = data["file_digests"][path]
            self.assertRegex(identifier, r"^sha256:[0-9a-f]{64}$")
            finding = {"Commit": SOURCE_COMMIT, "File": RECEIPT,
                       "RuleID": "generic-api-key", "StartLine": line,
                       "Secret": identifier.removeprefix("sha256:")}
            with self.subTest(path=path):
                self.assertTrue(scanner.is_reviewed_nonsecret(finding, reviewed, enabled=True))
                self.assertFalse(scanner.is_reviewed_nonsecret(finding, reviewed, enabled=False))
                for field, replacement in (
                    ("Commit", "0" * 40), ("File", "other.json"),
                    ("RuleID", "github-pat"), ("StartLine", line + 1),
                    ("Secret", "unreviewed-neighbor"), ("Commit", ""),
                ):
                    self.assertFalse(scanner.is_reviewed_nonsecret(
                        {**finding, field: replacement}, reviewed, enabled=True))

    def test_current_receipt_uses_explicit_content_identifiers(self):
        data = json.loads((ROOT / RECEIPT).read_text())
        self.assertNotIn("file_sha256", data)
        self.assertEqual(len(data["file_digests"]), 17)
        for identifier in data["file_digests"].values():
            self.assertRegex(identifier, r"^sha256:[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
