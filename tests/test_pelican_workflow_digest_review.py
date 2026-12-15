"""Exact historical workflow-digest review without admitting other findings."""

from __future__ import annotations

import hashlib
import json
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


class PelicanWorkflowReviewRegistryTests(unittest.TestCase):
    def test_only_the_reviewed_historical_occurrence_is_registered(self) -> None:
        commit = "702ad2e9c91a49447d8c006592f1e4e278f43d98"
        expected = {
            (
                commit,
                "docs/evidence/community-bootstrap-2026-12-15-context.json",
                "generic-api-key",
                34,
                "5d5269d9880519f90fd3145941a07f0dc372b965d3649f38456c0bdbc7ba9b0d",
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
class WorkflowDigestGitleaksTests(RepositoryCase):
    def test_exact_history_projection_staged_and_merge_boundaries(self) -> None:
        # Invented source bytes and temporary commits; no production match is copied.
        source_path = ".github/workflows/privacy-secrets.yml"
        source = (
            "name: Synthetic workflow fixture\non: workflow_dispatch\n"
            "permissions:\n  contents: read\njobs: {}\n"
        )
        identifier = hashlib.sha256(source.encode()).hexdigest()
        path = "docs/evidence/workflow-context.json"
        document = {"inspected_files_sha256": {source_path: identifier}}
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
        self.git("commit", "--quiet", "-m", "Invented workflow-digest receipt")
        commit = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        entry = {
            "commit": commit,
            "path": path,
            "rule_id": "generic-api-key",
            "line": line,
            "value_sha256": hashlib.sha256(identifier.encode()).hexdigest(),
            "reason": "Invented public workflow digest used only in a temporary regression fixture.",
            "evidence_urls": ["https://github.com/example/project/commit/" + commit],
        }
        registry = self.directory / "workflow-digest-reviews.json"

        def scan_with(entries, *, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                return self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"full_history": True}),
                )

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

        # A synthetic PR merge repeats the finding under a distinct commit.
        # The historical admission must not also admit that occurrence.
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
        document["inspected_files_sha256"][source_path] = "sha256:" + identifier
        (self.root / path).write_text(json.dumps(document, indent=2) + "\n")
        self.git("add", path)
        code, summary = scan_with([entry], staged=True)
        self.assertEqual((code, summary["detected_finding_count"]), (0, 0))
        self.git("commit", "--quiet", "-m", "Explicit SHA-256 content identifier")
        code, summary = scan_with([entry])
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 1, 0),
        )

        (self.root / "neighbor.txt").write_text(
            "api_key = "
            + hashlib.sha256(b"unreviewed-workflow-neighbor").hexdigest()
            + "\n"
        )
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Additional unreviewed credential pattern")
        code, summary = scan_with([entry])
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (1, 1, 1),
        )
        self.assertNotIn(identifier, json.dumps(summary))


if __name__ == "__main__":
    unittest.main()
