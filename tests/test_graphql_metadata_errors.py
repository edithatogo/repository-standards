"""Incomplete metadata reads and lookalike DOI links are not valid evidence."""

import io
import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import audit_repository_product_metadata as audit


def response(body):
    return io.BytesIO(json.dumps(body).encode())


class GraphQLMetadataErrorTests(unittest.TestCase):
    def test_errors_only_and_partial_errors_are_redacted_and_rejected(self):
        marker = "private-remote-error-fixture"
        for body in (
            {"errors": [{"message": marker}]},
            {"data": {"repository": {"f0": {"text": "partial", "isTruncated": False}}},
             "errors": [{"message": marker}]},
        ):
            with self.subTest(body=body):
                with patch.object(audit, "urlopen", return_value=response(body)):
                    with self.assertRaisesRegex(RuntimeError, "unavailable") as raised:
                        audit.GitHub("").texts("owner/repo", ["README.md"], "main")
                self.assertNotIn(marker, str(raised.exception))

    def test_missing_or_malformed_data_and_truncated_blobs_are_rejected(self):
        bodies = [None, {}, [], {"data": None}, {"data": {}},
                  {"data": {"repository": None}},
                  {"data": {"repository": {}}}]
        for field in ({}, [], {"text": None, "isTruncated": False},
                      {"text": 7, "isTruncated": False},
                      {"text": "partial", "isTruncated": True}):
            bodies.append({"data": {"repository": {"f0": field}}})
        for body in bodies:
            with self.subTest(body=body):
                with patch.object(audit, "urlopen", return_value=response(body)):
                    with self.assertRaisesRegex(RuntimeError, "unavailable"):
                        audit.GitHub("").texts("owner/repo", ["README.md"], "main")

    def test_http_not_found_is_not_an_empty_successful_batch(self):
        error = HTTPError("https://api.github.com/graphql", 404, "fixture", {}, None)
        self.addCleanup(error.close)
        with patch.object(audit, "urlopen", side_effect=error), \
             patch.object(audit.time, "sleep") as sleep:
            with self.assertRaises(HTTPError):
                audit.GitHub("").texts("owner/repo", ["README.md"], "main")
        sleep.assert_not_called()

    def test_audit_does_not_emit_gaps_from_an_incomplete_batch(self):
        client = audit.GitHub("")
        client.tree = Mock(return_value=[{"path": "README.md", "type": "blob"}])
        repository = {"full_name": "owner/repo", "name": "repo", "default_branch": "main",
                      "html_url": "https://github.com/owner/repo"}
        body = {"errors": [{"message": "private-remote-error-fixture"}]}
        with patch.object(audit, "urlopen", return_value=response(body)):
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                audit.audit_repository(client, repository)


class DOIBadgeTests(unittest.TestCase):
    def test_real_doi_hosts_and_existing_bare_reference_are_preserved(self):
        for reference in (
            "https://doi.org/10.1234/record", "HTTP://DOI.ORG/10.1234/record",
            "https://dx.doi.org/10.1234/record", "doi.org/10.1234/record",
            "[DOI](https://doi.org/10.1234/record)",
        ):
            with self.subTest(reference=reference):
                self.assertTrue(audit.badge_state(reference)["citation"])

    def test_doi_substrings_in_other_hosts_paths_and_credentials_do_not_match(self):
        for reference in (
            "https://notdoi.org/10.1234/record",
            "https://doi.org.example.invalid/10.1234/record",
            "https://example.invalid/doi.org/10.1234/record",
            "https://example.invalid/?url=doi.org/10.1234/record",
            "https://doi.org@example.invalid/10.1234/record",
            "https://example.invalid@doi.org/10.1234/record",
            "example.invalid/doi.org/10.1234/record",
            "ssh://doi.org/10.1234/record",
        ):
            with self.subTest(reference=reference):
                self.assertFalse(audit.badge_state(reference)["citation"])


if __name__ == "__main__":
    unittest.main()
