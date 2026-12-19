"""Exact catalogue-receipt digest review with unchanged scanner boundaries."""

from __future__ import annotations

import hashlib
import json
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


class CatalogueReceiptReviewRegistryTests(unittest.TestCase):
    def test_only_the_reviewed_historical_occurrence_is_registered(self) -> None:
        commit = "cb37131b1daad796d1e028c5967430b6e26d327e"
        expected = {
            (
                commit,
                "research/qualification/searchright-catalogue-2026-12-18/"
                "shared-history-review-receiving.json",
                "generic-api-key",
                61,
                "0d360461c51c57c62946e1b941c358ba1656303243b20084b3210bbd9e53855d",
            )
        }
        actual = {
            identity
            for identity in scanner.load_reviewed_findings()
            if identity[0] == commit
        }
        self.assertEqual(actual, expected)


@unittest.skipUnless(
    GITLEAKS_BINARY, "Verified Gitleaks binary not available; set GITLEAKS_BINARY"
)
class CatalogueDigestGitleaksTests(RepositoryCase):
    def test_exact_history_review_staged_merge_and_content_id_boundaries(self) -> None:
        # Invented source bytes only; no production matched digest is copied.
        source_path = "scripts/tests/test_history_secrets.py"
        source = (
            '"""Synthetic source-integrity fixture."""\n'
            "def source_identity():\n"
            '    return "public synthetic code"\n'
        )
        identifier = hashlib.sha256(source.encode()).hexdigest()
        path = "research/qualification/synthetic/catalogue-receiving.json"
        document = {"source_hashes": {source_path: identifier}}
        body = json.dumps(document, indent=2) + "\n"
        line = next(
            number
            for number, text in enumerate(body.splitlines(), 1)
            if json.dumps(identifier) in text
        )
        for relative, text in ((source_path, source), (path, body)):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented source-digest receipt")
        commit = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        entry = {
            "commit": commit,
            "path": path,
            "rule_id": "generic-api-key",
            "line": line,
            "value_sha256": hashlib.sha256(identifier.encode()).hexdigest(),
            "reason": "Invented source-file checksum in a temporary catalogue-receipt fixture.",
            "evidence_urls": ["https://github.com/example/project/commit/" + commit],
        }
        registry = self.directory / "catalogue-digest-reviews.json"

        def scan_with(entries, *, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                code, summary = self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"full_history": True}),
                )
            self.assertNotIn(identifier, json.dumps(summary))
            return code, summary

        code, summary = scan_with([])
        self.assertEqual((code, summary["finding_count"]), (1, 1))
        code, summary = scan_with([entry])
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 1, 0),
        )
        for field, replacement in (
            ("commit", "f" * 40),
            ("path", "other.json"),
            ("rule_id", "github-pat"),
            ("line", line + 1),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(mismatched_field=field):
                code, summary = scan_with([entry | {field: replacement}])
                self.assertEqual(
                    (
                        code,
                        summary["reviewed_nonsecret_count"],
                        summary["finding_count"],
                    ),
                    (1, 0, 1),
                )

        # Identical content at a distinct synthetic merge needs its own review.
        self.git("checkout", "--quiet", "-b", "synthetic-pr-merge", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", commit)
        self.assertNotEqual(self.git("rev-parse", "HEAD"), commit)
        code, summary = scan_with([entry])
        self.assertEqual(
            (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            ),
            (1, 2, 1, 1),
        )
        self.git("checkout", "--quiet", branch)
        self.git("branch", "-D", "synthetic-pr-merge")

        self.git("reset", "--soft", self.base)
        code, summary = scan_with([entry], staged=True)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (1, 0, 1),
        )
        self.git("reset", "--hard", commit)
        neutral = {
            "source_files": [
                {"path": source_path, "content_id": "sha256:" + identifier}
            ]
        }
        (self.root / path).write_text(
            json.dumps(neutral, indent=2) + "\n", encoding="utf-8"
        )
        self.git("add", path)
        code, summary = scan_with([entry], staged=True)
        self.assertEqual((code, summary["detected_finding_count"]), (0, 0))
        self.git(
            "commit", "--quiet", "-m", "Explicit source path and content identifier"
        )
        code, summary = scan_with([entry])
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 1, 0),
        )

        neighbor = hashlib.sha256(b"unreviewed-catalogue-digest-neighbor").hexdigest()
        (self.root / "neighbor.txt").write_text("api_key = " + neighbor + "\n")
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Additional unreviewed credential pattern")
        code, summary = scan_with([entry])
        self.assertEqual(
            (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            ),
            (1, 2, 1, 1),
        )
        self.assertNotIn(neighbor, json.dumps(summary))


if __name__ == "__main__":
    unittest.main()
