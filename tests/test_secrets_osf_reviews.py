"""Exact OSF public-source reviews and unchanged secret-detection boundaries."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, GITLEAKS_BINARY, RepositoryCase

SOURCE_HEAD = "47db49e1d7b655a5521b3fe17cce49ccb0b2b5ab"
SOURCE_REPOSITORY = "edithatogo/osf-cli-go"
RULE = "generic-api-key"
# Provenance-derived candidates; the opt-in source canary verifies actual
# scanner commit identities before producer or consumer acceptance.
KNOWN = (
    (
        "b52a0f42e299f1e4a2298e374f796fc868193d7c",
        "docs/cross-provider-sandbox-validation-evidence.md",
        8,
        "77fb5478d50073b2723aa28c249f7f5dffe1f43b6a5eefde571673b8877d2d07",
        "8e9625de00f2be1a0b32c7e1781a816776d08acb",
    ),
    (
        "cee7faf47886b48d2c97d24ac2ace4f21b3c06f9",
        "conductor/parallelization.md",
        16,
        "baa4ea670be96b4958a26991df6bd2677891be324308b48590940db40d123706",
        "dd6750cb542845a4b40d416c093044601b7221d8",
    ),
    (
        "70da99df559c77220770c56fb318091fe649258b",
        "conductor/tech-stack.md",
        13,
        "baa4ea670be96b4958a26991df6bd2677891be324308b48590940db40d123706",
        "b1047bef9ffa2ba6e7fd9b9e7a44e080ac165aab",
    ),
    (
        "881fbe18c48d05411e0aba35ce9e80a1de0bcd0e",
        "internal/auth/auth_test.go",
        179,
        "9bbe3fbdd4e24582c788005b59003b286b3ba9cb68f80c4d2fd15369fce432a7",
        "12caf782b8bb4115536973c891fe6c22ea80e0b7",
    ),
    (
        "881fbe18c48d05411e0aba35ce9e80a1de0bcd0e",
        "internal/auth/auth_test.go",
        256,
        "ec79368555e778e127381c7e4e51f85046a1920994ad3205828b64185936fa13",
        "12caf782b8bb4115536973c891fe6c22ea80e0b7",
    ),
)


def emit_verified_canary_receipt(observed, code, summary) -> None:
    """Emit only fixed aggregates after proving the exact scanner result."""
    expected = {
        (commit, path, RULE, line, digest, blob)
        for commit, path, line, digest, blob in KNOWN
    }
    # Equality stays in memory. Assertion diagnostics must not render an
    # unexpected identity or scanner value when this boundary fails.
    if len(observed) != 5 or set(observed) != expected:
        raise AssertionError("Pinned source canary identity equality failed")
    if (
        code,
        summary["detected_finding_count"],
        summary["reviewed_nonsecret_count"],
        summary["finding_count"],
    ) != (0, 5, 5, 0):
        raise AssertionError("Pinned source canary aggregate equality failed")
    print(
        json.dumps(
            {
                "repository": SOURCE_REPOSITORY,
                "source_head": SOURCE_HEAD,
                "scope": "complete_ancestry_of_pinned_commit_only",
                "detected_finding_count": 5,
                "reviewed_nonsecret_count": 5,
                "blocking_finding_count": 0,
            },
            sort_keys=True,
        ),
        flush=True,
    )


class OsfCanaryReceiptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.observed = [
            (commit, path, RULE, line, digest, blob)
            for commit, path, line, digest, blob in KNOWN
        ]
        self.summary = {
            "detected_finding_count": 5,
            "reviewed_nonsecret_count": 5,
            "finding_count": 0,
        }

    def test_exact_result_emits_only_proven_aggregate_receipt(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            emit_verified_canary_receipt(self.observed, 0, self.summary)
        self.assertEqual(
            json.loads(output.getvalue()),
            {
                "repository": SOURCE_REPOSITORY,
                "source_head": SOURCE_HEAD,
                "scope": "complete_ancestry_of_pinned_commit_only",
                "detected_finding_count": 5,
                "reviewed_nonsecret_count": 5,
                "blocking_finding_count": 0,
            },
        )

    def test_identity_mismatch_has_fixed_diagnostic_and_no_receipt(self) -> None:
        changed = list(self.observed)
        changed[0] = ("INVENTED_UNREVIEWED_IDENTITY", *changed[0][1:])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(AssertionError) as caught:
                emit_verified_canary_receipt(changed, 0, self.summary)
        self.assertEqual(str(caught.exception), "Pinned source canary identity equality failed")
        self.assertEqual(output.getvalue(), "")

    def test_missing_or_duplicate_identity_still_blocks(self) -> None:
        for observed in (self.observed[:-1], self.observed + self.observed[:1]):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                with self.assertRaisesRegex(AssertionError, "^Pinned source canary identity equality failed$"):
                    emit_verified_canary_receipt(observed, 0, self.summary)
            self.assertEqual(output.getvalue(), "")

    def test_failed_or_unknown_aggregate_cannot_be_logged(self) -> None:
        cases = [
            (1, self.summary),
            (0, self.summary | {"finding_count": 1}),
            (0, self.summary | {"finding_count": "INVENTED_UNREVIEWED_VALUE"}),
        ]
        for code, summary in cases:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                with self.assertRaises(AssertionError) as caught:
                    emit_verified_canary_receipt(self.observed, code, summary)
            self.assertEqual(str(caught.exception), "Pinned source canary aggregate equality failed")
            self.assertEqual(output.getvalue(), "")


class OsfReviewRegistryTests(unittest.TestCase):
    def test_only_the_five_exact_candidates_are_registered(self) -> None:
        expected = {
            (commit, path, RULE, line, digest)
            for commit, path, line, digest, _blob in KNOWN
        }
        commits = {item[0] for item in KNOWN}
        actual = {
            identity
            for identity in scanner.load_reviewed_findings()
            if identity[0] in commits
        }
        self.assertEqual(actual, expected)
        entries = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_text())["findings"]
        for entry in entries:
            if entry["commit"] in commits:
                self.assertTrue(
                    any(
                        url.startswith(
                            "https://github.com/" + SOURCE_REPOSITORY + "/blob/"
                        )
                        for url in entry["evidence_urls"]
                    )
                )

    def test_all_299_prior_records_remain_semantically_identical(self) -> None:
        entries = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_text())["findings"]
        original = json.dumps(entries[:299], sort_keys=True, separators=(",", ":"))
        self.assertEqual(
            hashlib.sha256(original.encode()).hexdigest(),
            "32b1438457cbb6e9a6a713a08ac13e05313446ddd5914c79abd7ffe59acfc1c4",
        )

    def test_registry_hard_cap_accepts_exact_limit_and_rejects_one_more(self) -> None:
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, EXPECTED_REVIEW_REGISTRY_BYTES)
        with tempfile.TemporaryDirectory(prefix="osf-review-boundary-") as directory:
            path = Path(directory) / "reviews.json"
            body = b'{"schema_version":1,"findings":[]}'
            padded = body + b" " * (scanner.MAX_REVIEW_REGISTRY_BYTES - len(body))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", path):
                path.write_bytes(padded)
                self.assertEqual(scanner.load_reviewed_findings(), set())
                path.write_bytes(padded + b" ")
                with self.assertRaisesRegex(
                    scanner.ScanError, "invalid_reviewed_findings"
                ):
                    scanner.load_reviewed_findings()


@unittest.skipUnless(
    GITLEAKS_BINARY, "Verified Gitleaks binary not available; set GITLEAKS_BINARY"
)
class OsfSyntheticGitleaksTests(RepositoryCase):
    def test_exact_reviews_mismatches_staged_merge_and_unreviewed_neighbor(self) -> None:
        # Invented inputs only. No original matched value is copied into the test.
        identifier = "fixture_" + hashlib.sha256(b"invented-copy-request").hexdigest()
        package_path = "internal/" + hashlib.sha256(b"invented-package").hexdigest()[:12]
        short_token = "".join(chr(97 + i) + str((i * 3 + 1) % 10) for i in range(12))
        long_token = "".join(chr(65 + i) + str((i * 7 + 3) % 10) for i in range(17))
        tick = chr(96)
        samples = (
            (
                KNOWN[0][1], 8, identifier,
                "- Idempotency key: " + identifier,
            ),
            (
                KNOWN[1][1], 16, package_path,
                "- Agent B owns OSF API client and fixtures: " + tick
                + package_path + tick + ", API fixtures, API client tests.",
            ),
            (
                KNOWN[2][1], 13, package_path,
                "- Future API client package: " + tick + package_path + tick + ".",
            ),
            (KNOWN[3][1], 179, short_token, '\ttoken := "' + short_token + '"'),
            (KNOWN[4][1], 256, long_token, '\tlongToken := "' + long_token + '"'),
        )
        documents: dict[str, list[str]] = {}
        for relative, line, _value, text in samples:
            document = documents.setdefault(relative, [])
            document.extend([""] * (line - len(document)))
            document[line - 1] = text
        for relative, document in documents.items():
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("\n".join(document) + "\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented public-source field shapes")
        commit = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        entries = [
            {
                "commit": commit,
                "path": relative,
                "rule_id": RULE,
                "line": line,
                "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                "reason": "Invented public-source fixture in a disposable regression repository.",
                "evidence_urls": ["https://github.com/example/project/commit/" + commit],
            }
            for relative, line, value, _text in samples
        ]
        registry = self.directory / "osf-reviews.json"

        def scan_with(reviews, *, staged=False):
            registry.write_text(
                json.dumps({"schema_version": 1, "findings": reviews}),
                encoding="utf-8",
            )
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                code, summary = self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"full_history": True}),
                )
            rendered = json.dumps(summary)
            for _relative, _line, value, _text in samples:
                self.assertNotIn(value, rendered)
            return code, summary

        code, summary = scan_with([])
        self.assertEqual((code, summary["finding_count"]), (1, 5))
        code, summary = scan_with(entries)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 5, 0),
        )
        for index, entry in enumerate(entries):
            for field, replacement in (
                ("commit", "f" * 40),
                ("path", "other.txt"),
                ("rule_id", "github-pat"),
                ("line", entry["line"] + 1),
                ("value_sha256", "0" * 64),
            ):
                with self.subTest(candidate=index, mismatched_field=field):
                    altered = [
                        item | {field: replacement} if position == index else item
                        for position, item in enumerate(entries)
                    ]
                    code, summary = scan_with(altered)
                    self.assertEqual(
                        (
                            code,
                            summary["reviewed_nonsecret_count"],
                            summary["finding_count"],
                        ),
                        (1, 4, 1),
                    )

        # Repeated content in a separate merge commit is not the same identity.
        self.git("checkout", "--quiet", "-b", "synthetic-pr-merge", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", commit)
        code, summary = scan_with(entries)
        self.assertEqual(
            (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            ),
            (1, 10, 5, 5),
        )
        self.git("checkout", "--quiet", branch)
        self.git("branch", "-D", "synthetic-pr-merge")

        self.git("reset", "--soft", self.base)
        code, summary = scan_with(entries, staged=True)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (1, 0, 5),
        )
        self.git("reset", "--hard", commit)

        neighbor = hashlib.sha256(b"unreviewed-osf-credential-pattern").hexdigest()
        (self.root / "neighbor.env").write_text("API_KEY=" + neighbor + "\n")
        self.git("add", "neighbor.env")
        self.git("commit", "--quiet", "-m", "Unreviewed adjacent credential pattern")
        code, summary = scan_with(entries)
        self.assertEqual(
            (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            ),
            (1, 6, 5, 1),
        )
        self.assertNotIn(neighbor, json.dumps(summary))


@unittest.skipUnless(
    GITLEAKS_BINARY and os.environ.get("OSF_REVIEW_ROOT"),
    "Pinned public-source checkout not requested; set OSF_REVIEW_ROOT",
)
class OsfSourceCanaryTests(unittest.TestCase):
    def test_actual_scanner_identities_match_the_reviewed_public_source(self) -> None:
        root = Path(os.environ["OSF_REVIEW_ROOT"]).resolve(strict=True)
        self.assertTrue(
            scanner.git_output(root, "rev-parse", "HEAD") == SOURCE_HEAD,
            "Pinned source checkout changed",
        )
        self.assertTrue(
            scanner.git_output(root, "rev-parse", "--is-shallow-repository") == "false",
            "Pinned source ancestry is incomplete",
        )
        # The workflow fetches one immutable commit into a new repository.
        # No remote branch or tag may silently broaden this qualification scope.
        self.assertTrue(
            scanner.git_output(root, "for-each-ref", "--format=%(refname)") == "",
            "Unexpected refs broadened the pinned source scope",
        )
        candidates = {
            (path, RULE, line, digest)
            for _commit, path, line, digest, _blob in KNOWN
        }
        observed = []
        original_matcher = scanner.is_reviewed_nonsecret

        def observe_known_public_values(finding, reviewed, *, enabled):
            if isinstance(finding, dict):
                value, commit = finding.get("Secret"), finding.get("Commit")
                if isinstance(value, str) and isinstance(commit, str):
                    try:
                        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
                    except UnicodeError:
                        digest = ""
                    key = (
                        finding.get("File"),
                        finding.get("RuleID"),
                        finding.get("StartLine"),
                        digest,
                    )
                    if key in candidates and re.fullmatch(r"[0-9a-f]{40}", commit):
                        self.assertLess(len(observed), 10, "Unexpected repeated candidates")
                        blob = scanner.git_output(root, "rev-parse", commit + ":" + key[0])
                        self.assertTrue(
                            re.fullmatch(r"[0-9a-f]{40}", blob) is not None,
                            "Invalid canary source blob identity",
                        )
                        observed.append((commit, *key, blob))
            # Observation cannot change admission: every result is still decided
            # by the existing trusted registry and production exact matcher.
            return original_matcher(finding, reviewed, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", observe_known_public_values):
            code, summary = scanner.scan(root, full_history=True, binary=GITLEAKS_BINARY)
        emit_verified_canary_receipt(observed, code, summary)


if __name__ == "__main__":
    unittest.main()
