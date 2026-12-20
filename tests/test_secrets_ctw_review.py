"""One retained-input checksum review, with native exact-identity controls."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase

SOURCE_REPOSITORY = "edithatogo/closer-to-whom"
SOURCE_BASE = "a2cb63f0ec7943a31bf8a560451690ec36822eec"
SOURCE_HEAD = "886b46438664990c25c46af374ca0beec2dce81f"
SOURCE_PATH = "conductor/receipts/CTW-080g-retained-verification-2026-12-20.json"
SOURCE_BLOB = "edad5e97add1953fb12805155a81e31ebae6d45e"
RULE = "generic-api-key"
LINE = 105
VALUE_DIGEST = "2761e53dd5bdba448ee565eefb854d901b81399a21921c5f78c63a15f40342ca"
IDENTITY = (SOURCE_HEAD, SOURCE_PATH, RULE, LINE, VALUE_DIGEST)


def emit_verified_canary_receipt(observed, code, summary) -> None:
    """Publish fixed aggregates only after exact identity and count equality."""
    if observed != [(*IDENTITY, SOURCE_BLOB)]:
        raise AssertionError("Pinned CTW canary identity equality failed")
    if (
        code,
        summary["detected_finding_count"],
        summary["reviewed_nonsecret_count"],
        summary["finding_count"],
    ) != (0, 1, 1, 0):
        raise AssertionError("Pinned CTW canary aggregate equality failed")
    print(
        json.dumps(
            {
                "repository": SOURCE_REPOSITORY,
                "source_base": SOURCE_BASE,
                "source_head": SOURCE_HEAD,
                "scope": "exact_commit_range",
                "detected_finding_count": 1,
                "reviewed_nonsecret_count": 1,
                "blocking_finding_count": 0,
            },
            sort_keys=True,
        ),
        flush=True,
    )


class CtwReviewRegistryTests(unittest.TestCase):
    def test_only_the_exact_original_identity_is_registered(self) -> None:
        matches = {
            item for item in scanner.load_reviewed_findings() if item[0] == SOURCE_HEAD
        }
        self.assertEqual(matches, {IDENTITY})

    def test_all_306_prior_records_remain_identical_and_in_order(self) -> None:
        entries = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_text())["findings"]
        original = json.dumps(entries[:306], sort_keys=True, separators=(",", ":"))
        self.assertEqual(
            hashlib.sha256(original.encode()).hexdigest(),
            "e0a85b1581b4ae11bbf22021069ea03027a4540abe7248c02853be1642f534c6",
        )


class CtwCanaryReceiptTests(unittest.TestCase):
    def test_only_exact_result_emits_the_fixed_receipt(self) -> None:
        output = io.StringIO()
        summary = {
            "detected_finding_count": 1,
            "reviewed_nonsecret_count": 1,
            "finding_count": 0,
        }
        with contextlib.redirect_stdout(output):
            emit_verified_canary_receipt([(*IDENTITY, SOURCE_BLOB)], 0, summary)
        result = json.loads(output.getvalue())
        self.assertEqual(result["source_base"], SOURCE_BASE)
        self.assertEqual(result["source_head"], SOURCE_HEAD)
        self.assertEqual(result["scope"], "exact_commit_range")
        self.assertEqual(result["blocking_finding_count"], 0)
        self.assertNotIn("observed", result)

    def test_unknown_missing_duplicate_or_failed_result_emits_nothing(self) -> None:
        exact = [(*IDENTITY, SOURCE_BLOB)]
        summary = {
            "detected_finding_count": 1,
            "reviewed_nonsecret_count": 1,
            "finding_count": 0,
        }
        cases = [
            ([], 0, summary, "identity"),
            (exact * 2, 0, summary, "identity"),
            ([(*IDENTITY, "UNREVIEWED_BLOB")], 0, summary, "identity"),
            ([("UNREVIEWED_COMMIT", *exact[0][1:])], 0, summary, "identity"),
            (exact, 1, summary, "aggregate"),
            (exact, 0, summary | {"finding_count": "UNREVIEWED_VALUE"}, "aggregate"),
            (exact, 0, summary | {"detected_finding_count": 2}, "aggregate"),
        ]
        for observed, code, result, failure in cases:
            with self.subTest(failure=failure):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    with self.assertRaises(AssertionError) as caught:
                        emit_verified_canary_receipt(observed, code, result)
                self.assertEqual(
                    str(caught.exception),
                    "Pinned CTW canary " + failure + " equality failed",
                )
                self.assertEqual(output.getvalue(), "")


@unittest.skipUnless(
    GITLEAKS_BINARY, "Verified Gitleaks binary not available; set GITLEAKS_BINARY"
)
class CtwSyntheticGitleaksTests(RepositoryCase):
    def test_exact_review_mismatches_staged_merge_projection_and_neighbor(self) -> None:
        # Invented checksum only; no production matched value is copied here.
        value = hashlib.sha256(b"invented aggregate vehicle-access bytes").hexdigest()
        target = self.root / SOURCE_PATH
        target.parent.mkdir(parents=True)
        target.write_text(
            "\n" * (LINE - 1) + '{"vehicle_access_sha256": "' + value + '"}\n'
        )
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented receipt checksum shape")
        commit = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        entry = {
            "commit": commit,
            "path": SOURCE_PATH,
            "rule_id": RULE,
            "line": LINE,
            "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
            "reason": "Invented aggregate checksum in a disposable regression repository.",
            "evidence_urls": ["https://github.com/example/project/commit/" + commit],
        }
        registry = self.directory / "ctw-reviews.json"

        def scan_with(entries, *, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                code, summary = self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"base": self.base}),
                )
            self.assertNotIn(value, json.dumps(summary))
            return (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            )

        self.assertEqual(scan_with([]), (1, 1, 0, 1))
        self.assertEqual(scan_with([entry]), (0, 1, 1, 0))
        for field, replacement in (
            ("commit", "f" * 40),
            ("path", "other.json"),
            ("rule_id", "github-pat"),
            ("line", LINE + 1),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(mismatched_field=field):
                self.assertEqual(
                    scan_with([entry | {field: replacement}]), (1, 1, 0, 1)
                )

        self.git("checkout", "--quiet", "-b", "synthetic-pr-merge", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", commit)
        self.assertEqual(scan_with([entry]), (1, 2, 1, 1))
        self.git("checkout", "--quiet", branch)
        self.git("branch", "-D", "synthetic-pr-merge")
        self.git("reset", "--soft", self.base)
        self.assertEqual(scan_with([entry], staged=True), (1, 1, 0, 1))
        self.git("reset", "--hard", commit)

        target.write_text(
            json.dumps(
                {"report_field": "vehicle_access_sha256", "sha256": value}, indent=2
            )
            + "\n"
        )
        self.git("add", ".")
        self.assertEqual(scan_with([entry], staged=True), (0, 0, 0, 0))
        self.git("commit", "--quiet", "-m", "Separate field label and content digest")
        self.assertEqual(scan_with([entry]), (0, 1, 1, 0))

        neighbor = hashlib.sha256(b"invented unreviewed neighbor pattern").hexdigest()
        (self.root / "neighbor.env").write_text("API_KEY=" + neighbor + "\n")
        self.git("add", "neighbor.env")
        self.git("commit", "--quiet", "-m", "Unreviewed adjacent credential pattern")
        self.assertEqual(scan_with([entry]), (1, 2, 1, 1))


@unittest.skipUnless(
    GITLEAKS_BINARY and os.environ.get("CTW_REVIEW_ROOT"),
    "Pinned public-source checkout not requested; set CTW_REVIEW_ROOT",
)
class CtwSourceCanaryTests(unittest.TestCase):
    def test_actual_original_range_matches_the_one_reviewed_identity(self) -> None:
        root = Path(os.environ["CTW_REVIEW_ROOT"]).resolve(strict=True)
        for args, expected in (
            (("rev-parse", "HEAD"), SOURCE_HEAD),
            (("rev-parse", "--is-shallow-repository"), "false"),
            (("for-each-ref", "--format=%(refname)"), ""),
            (("merge-base", SOURCE_BASE, SOURCE_HEAD), SOURCE_BASE),
        ):
            self.assertTrue(
                scanner.git_output(root, *args) == expected,
                "Pinned source scope changed",
            )
        observed = []
        original_matcher = scanner.is_reviewed_nonsecret

        def observe_known_public_value(finding, reviewed, *, enabled):
            if isinstance(finding, dict) and isinstance(finding.get("Secret"), str):
                try:
                    digest = hashlib.sha256(
                        finding["Secret"].encode("utf-8")
                    ).hexdigest()
                except UnicodeError:
                    digest = ""
                identity = (
                    finding.get("Commit"),
                    finding.get("File"),
                    finding.get("RuleID"),
                    finding.get("StartLine"),
                    digest,
                )
                if identity == IDENTITY:
                    self.assertLess(len(observed), 2, "Unexpected repeated candidate")
                    blob = scanner.git_output(
                        root, "rev-parse", SOURCE_HEAD + ":" + SOURCE_PATH
                    )
                    observed.append((*identity, blob))
            # The observer never admits a finding; production decides every result.
            return original_matcher(finding, reviewed, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", observe_known_public_value):
            code, summary = scanner.scan(
                root, base=SOURCE_BASE, head=SOURCE_HEAD, binary=GITLEAKS_BINARY
            )
        emit_verified_canary_receipt(observed, code, summary)


if __name__ == "__main__":
    unittest.main()
