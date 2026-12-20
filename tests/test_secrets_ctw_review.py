"""Two exact retained-input checksum reviews with native blocking controls."""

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
RECEIVED_SOURCE_HEAD = "7e53e1d8485d0733cbcf39134ecc87956ac99348"
SOURCE_PATH = "conductor/receipts/CTW-080g-retained-verification-2026-12-20.json"
SOURCE_BLOB = "edad5e97add1953fb12805155a81e31ebae6d45e"
RULE = "generic-api-key"
LINE = 105
VALUE_DIGEST = "2761e53dd5bdba448ee565eefb854d901b81399a21921c5f78c63a15f40342ca"
IDENTITY = (SOURCE_HEAD, SOURCE_PATH, RULE, LINE, VALUE_DIGEST)
KNOWN_IDENTITIES = {
    SOURCE_HEAD: IDENTITY,
    RECEIVED_SOURCE_HEAD: (
        RECEIVED_SOURCE_HEAD,
        SOURCE_PATH,
        RULE,
        LINE,
        VALUE_DIGEST,
    ),
}


def known_source_identity(source_head):
    if not isinstance(source_head, str) or source_head not in KNOWN_IDENTITIES:
        raise AssertionError("Pinned CTW canary source equality failed")
    return KNOWN_IDENTITIES[source_head]


def emit_verified_canary_receipt(
    observed, code, summary, *, source_head=SOURCE_HEAD
) -> None:
    """Publish fixed aggregates only after exact identity and count equality."""
    expected_identity = known_source_identity(source_head)
    if observed != [(*expected_identity, SOURCE_BLOB)]:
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
                "source_head": expected_identity[0],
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

    def test_only_the_exact_received_main_identity_is_registered(self) -> None:
        matches = {
            item
            for item in scanner.load_reviewed_findings()
            if item[0] == RECEIVED_SOURCE_HEAD
        }
        self.assertEqual(matches, {KNOWN_IDENTITIES[RECEIVED_SOURCE_HEAD]})

    def test_all_307_prior_records_remain_identical_and_in_order(self) -> None:
        entries = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_text())["findings"]
        original = json.dumps(entries[:307], sort_keys=True, separators=(",", ":"))
        self.assertEqual(
            hashlib.sha256(original.encode()).hexdigest(),
            "bd1ba26142c14e10ea44186f22f7a404cf07b75b35e59db1c92d0debddaaac49",
        )


class CtwCanaryReceiptTests(unittest.TestCase):
    def test_only_exact_result_emits_the_fixed_receipt(self) -> None:
        summary = {
            "detected_finding_count": 1,
            "reviewed_nonsecret_count": 1,
            "finding_count": 0,
        }
        for source_head, identity in KNOWN_IDENTITIES.items():
            with self.subTest(source_head=source_head):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    emit_verified_canary_receipt(
                        [(*identity, SOURCE_BLOB)],
                        0,
                        summary,
                        source_head=source_head,
                    )
                self.assertEqual(
                    json.loads(output.getvalue()),
                    {
                        "repository": SOURCE_REPOSITORY,
                        "source_base": SOURCE_BASE,
                        "source_head": source_head,
                        "scope": "exact_commit_range",
                        "detected_finding_count": 1,
                        "reviewed_nonsecret_count": 1,
                        "blocking_finding_count": 0,
                    },
                )

    def test_unknown_missing_duplicate_or_failed_result_emits_nothing(self) -> None:
        summary = {
            "detected_finding_count": 1,
            "reviewed_nonsecret_count": 1,
            "finding_count": 0,
        }
        cases = [
            ("f" * 40, [(*IDENTITY, SOURCE_BLOB)], 0, summary, "source"),
        ]
        for source_head, identity in KNOWN_IDENTITIES.items():
            exact = [(*identity, SOURCE_BLOB)]
            other_identity = next(
                item for head, item in KNOWN_IDENTITIES.items() if head != source_head
            )
            cases.extend(
                (source_head, observed, code, result, failure)
                for observed, code, result, failure in (
                    ([], 0, summary, "identity"),
                    (exact * 2, 0, summary, "identity"),
                    ([(*identity, "UNREVIEWED_BLOB")], 0, summary, "identity"),
                    ([(*other_identity, SOURCE_BLOB)], 0, summary, "identity"),
                    (
                        [("UNREVIEWED_COMMIT", *exact[0][1:])],
                        0,
                        summary,
                        "identity",
                    ),
                    (exact, 1, summary, "aggregate"),
                    (
                        exact,
                        0,
                        summary | {"finding_count": "UNREVIEWED_VALUE"},
                        "aggregate",
                    ),
                    (exact, 0, summary | {"detected_finding_count": 2}, "aggregate"),
                )
            )
        for source_head, observed, code, result, failure in cases:
            with self.subTest(failure=failure):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    with self.assertRaises(AssertionError) as caught:
                        emit_verified_canary_receipt(
                            observed, code, result, source_head=source_head
                        )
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


class CtwSourceCanaryTests(unittest.TestCase):
    def assert_source_canary(self, environment_name, source_head) -> None:
        expected_identity = known_source_identity(source_head)
        expected_head = expected_identity[0]
        root = Path(os.environ[environment_name]).resolve(strict=True)
        for args, expected in (
            (("rev-parse", "HEAD"), expected_head),
            (("rev-parse", "--is-shallow-repository"), "false"),
            (("for-each-ref", "--format=%(refname)"), ""),
            (("merge-base", SOURCE_BASE, expected_head), SOURCE_BASE),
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
                if identity == expected_identity:
                    self.assertLess(len(observed), 2, "Unexpected repeated candidate")
                    blob = scanner.git_output(
                        root, "rev-parse", expected_head + ":" + SOURCE_PATH
                    )
                    observed.append((*identity, blob))
            # The observer never admits a finding; production decides every result.
            return original_matcher(finding, reviewed, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", observe_known_public_value):
            code, summary = scanner.scan(
                root, base=SOURCE_BASE, head=expected_head, binary=GITLEAKS_BINARY
            )
        emit_verified_canary_receipt(observed, code, summary, source_head=expected_head)

    @unittest.skipUnless(
        GITLEAKS_BINARY and os.environ.get("CTW_REVIEW_ROOT"),
        "Pinned original source not requested; set CTW_REVIEW_ROOT",
    )
    def test_actual_original_range_matches_the_one_reviewed_identity(self) -> None:
        self.assert_source_canary("CTW_REVIEW_ROOT", SOURCE_HEAD)

    @unittest.skipUnless(
        GITLEAKS_BINARY and os.environ.get("CTW_RECEIVED_REVIEW_ROOT"),
        "Pinned received source not requested; set CTW_RECEIVED_REVIEW_ROOT",
    )
    def test_actual_received_range_matches_the_one_reviewed_identity(self) -> None:
        self.assert_source_canary("CTW_RECEIVED_REVIEW_ROOT", RECEIVED_SOURCE_HEAD)


if __name__ == "__main__":
    unittest.main()
