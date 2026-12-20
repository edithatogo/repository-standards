"""One public tokenizer revision review with native exact-source controls."""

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

SOURCE_REPOSITORY = "edithatogo/rare-venomics"
SOURCE_BASE = "d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a"
SOURCE_HEAD = "c2740afb3f2f856f2084dc1cf34846ba551d22d3"
SOURCE_PATH = (
    "research/qualification/repository-routing-2026-12-17/"
    "continuation-2026-12-20.json"
)
SOURCE_BLOB = "eb80d8e722929018f2efeeb452863ecccc9f624e"
TEMPORARY_MERGE = "4e05bda0155993890b08eb9e2f337722ad6aa07b"
RULE = "generic-api-key"
LINE = 62
VALUE_DIGEST = "3123547237debc08ed35281678dfad2d81f33b79ca9ef2d5c8d7e047363dc482"
IDENTITY = (SOURCE_HEAD, SOURCE_PATH, RULE, LINE, VALUE_DIGEST)
MERGE_IDENTITY = (TEMPORARY_MERGE, SOURCE_PATH, RULE, LINE, VALUE_DIGEST)
EXPECTED_OBSERVATIONS = {
    "base": [(*IDENTITY, SOURCE_BLOB)],
    "candidate": [(*IDENTITY, SOURCE_BLOB)],
    "temporary_merge": sorted(
        [(*IDENTITY, SOURCE_BLOB), (*MERGE_IDENTITY, SOURCE_BLOB)]
    ),
}
EXPECTED_RESULTS = {
    "base": (1, 1, 0, 1),
    "candidate": (0, 1, 1, 0),
    "temporary_merge": (1, 2, 1, 1),
}


def emit_verified_canary_receipt(observed, results) -> None:
    """Emit fixed aggregates only after native identities and outcomes agree."""
    if observed != EXPECTED_OBSERVATIONS:
        raise AssertionError("Pinned routing canary identity equality failed")
    if results != EXPECTED_RESULTS:
        raise AssertionError("Pinned routing canary aggregate equality failed")
    print(
        json.dumps(
            {
                "repository": SOURCE_REPOSITORY,
                "source_base": SOURCE_BASE,
                "source_head": SOURCE_HEAD,
                "temporary_merge": TEMPORARY_MERGE,
                "scope": "exact_original_and_temporary_merge_ranges",
                "base": {"detected": 1, "reviewed": 0, "blocking": 1},
                "candidate": {"detected": 1, "reviewed": 1, "blocking": 0},
                "temporary_merge_result": {
                    "detected": 2,
                    "reviewed": 1,
                    "blocking": 1,
                },
            },
            sort_keys=True,
        ),
        flush=True,
    )


class RoutingReviewRegistryTests(unittest.TestCase):
    def test_only_the_original_occurrence_is_registered(self) -> None:
        matches = {
            identity
            for identity in scanner.load_reviewed_findings()
            if identity[0] in {SOURCE_HEAD, TEMPORARY_MERGE}
        }
        self.assertEqual(matches, {IDENTITY})

    def test_all_307_prior_records_remain_identical_and_ordered(self) -> None:
        entries = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_text())["findings"]
        self.assertGreaterEqual(len(entries), 308)
        prior = json.dumps(
            entries[:307], sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        self.assertEqual(
            hashlib.sha256(prior.encode()).hexdigest(),
            "bd1ba26142c14e10ea44186f22f7a404cf07b75b35e59db1c92d0debddaaac49",
        )


class RoutingCanaryReceiptTests(unittest.TestCase):
    def test_only_exact_native_results_emit_the_fixed_aggregate_receipt(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            emit_verified_canary_receipt(EXPECTED_OBSERVATIONS, EXPECTED_RESULTS)
        receipt = json.loads(output.getvalue())
        self.assertEqual(receipt["source_head"], SOURCE_HEAD)
        self.assertEqual(receipt["base"]["blocking"], 1)
        self.assertEqual(receipt["candidate"]["blocking"], 0)
        self.assertEqual(receipt["temporary_merge_result"]["blocking"], 1)
        self.assertNotIn("observed", receipt)
        self.assertNotIn("Secret", output.getvalue())
        self.assertNotIn(VALUE_DIGEST, output.getvalue())

    def test_unverified_missing_duplicate_or_failed_results_emit_nothing(self) -> None:
        changed = {
            **EXPECTED_OBSERVATIONS,
            "candidate": [(*IDENTITY, "UNREVIEWED_BLOB")],
        }
        cases = [
            ({}, EXPECTED_RESULTS, "identity"),
            (changed, EXPECTED_RESULTS, "identity"),
            (
                {**EXPECTED_OBSERVATIONS, "base": []},
                EXPECTED_RESULTS,
                "identity",
            ),
            (
                {**EXPECTED_OBSERVATIONS, "candidate": [(*IDENTITY, SOURCE_BLOB)] * 2},
                EXPECTED_RESULTS,
                "identity",
            ),
            (
                {
                    **EXPECTED_OBSERVATIONS,
                    "candidate": [("UNREVIEWED_COMMIT", *IDENTITY[1:], SOURCE_BLOB)],
                },
                EXPECTED_RESULTS,
                "identity",
            ),
            (EXPECTED_OBSERVATIONS, {}, "aggregate"),
            (
                EXPECTED_OBSERVATIONS,
                {**EXPECTED_RESULTS, "base": (0, 0, 0, 0)},
                "aggregate",
            ),
            (
                EXPECTED_OBSERVATIONS,
                {**EXPECTED_RESULTS, "candidate": (0, 2, 2, 0)},
                "aggregate",
            ),
            (
                EXPECTED_OBSERVATIONS,
                {**EXPECTED_RESULTS, "temporary_merge": (0, 2, 2, 0)},
                "aggregate",
            ),
            (
                EXPECTED_OBSERVATIONS,
                {**EXPECTED_RESULTS, "candidate": "UNREVIEWED_VALUE"},
                "aggregate",
            ),
        ]
        for observed, results, failure in cases:
            with self.subTest(failure=failure):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    with self.assertRaises(AssertionError) as caught:
                        emit_verified_canary_receipt(observed, results)
                self.assertEqual(
                    str(caught.exception),
                    "Pinned routing canary " + failure + " equality failed",
                )
                self.assertEqual(output.getvalue(), "")


@unittest.skipUnless(
    GITLEAKS_BINARY, "Verified Gitleaks binary not available; set GITLEAKS_BINARY"
)
class RoutingSyntheticGitleaksTests(RepositoryCase):
    def test_mismatches_staged_merge_same_value_other_file_and_neighbor(self) -> None:
        # Invented source revision only; the actual matched value is not copied.
        value = hashlib.sha256(
            b"invented public tokenizer source bytes"
        ).hexdigest()[:40]
        target = self.root / SOURCE_PATH
        target.parent.mkdir(parents=True)
        body = (
            "\n" * (LINE - 1)
            + '{"upstream_tokenizer_revision": "'
            + value
            + '"}\n'
        )
        target.write_text(body)
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented source revision receipt")
        commit = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        entry = {
            "commit": commit,
            "path": SOURCE_PATH,
            "rule_id": RULE,
            "line": LINE,
            "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
            "reason": "Invented source revision in a disposable regression repository.",
            "evidence_urls": ["https://github.com/example/project/commit/" + commit],
        }
        registry = self.directory / "routing-reviews.json"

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
            ("commit", TEMPORARY_MERGE),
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

        (self.root / "other-receipt.json").write_text(body)
        self.git("add", "other-receipt.json")
        self.git("commit", "--quiet", "-m", "Same unreviewed value at another path")
        self.assertEqual(scan_with([entry]), (1, 2, 1, 1))
        self.git("reset", "--hard", commit)

        neighbor = hashlib.sha256(
            b"invented unreviewed neighboring pattern"
        ).hexdigest()
        (self.root / "neighbor.env").write_text("API_KEY=" + neighbor + "\n")
        self.git("add", "neighbor.env")
        self.git("commit", "--quiet", "-m", "Unreviewed adjacent credential pattern")
        code, detected, reviewed, blocking = scan_with([entry])
        self.assertEqual((code, detected, reviewed, blocking), (1, 2, 1, 1))


@unittest.skipUnless(
    GITLEAKS_BINARY and os.environ.get("RARE_VENOMICS_ROUTING_REVIEW_ROOT"),
    "Pinned source not requested; set RARE_VENOMICS_ROUTING_REVIEW_ROOT",
)
class RoutingSourceCanaryTests(unittest.TestCase):
    def test_original_range_and_actual_temporary_merge_rejection(self) -> None:
        root = Path(os.environ["RARE_VENOMICS_ROUTING_REVIEW_ROOT"])
        root = root.resolve(strict=True)
        for args, expected in (
            (("rev-parse", "HEAD"), SOURCE_HEAD),
            (("rev-parse", "--is-shallow-repository"), "false"),
            (("for-each-ref", "--format=%(refname)"), ""),
            (("merge-base", SOURCE_BASE, SOURCE_HEAD), SOURCE_BASE),
            (("rev-parse", SOURCE_HEAD + ":" + SOURCE_PATH), SOURCE_BLOB),
            (("rev-parse", TEMPORARY_MERGE + ":" + SOURCE_PATH), SOURCE_BLOB),
            (
                ("show", "--no-patch", "--format=%P", TEMPORARY_MERGE),
                SOURCE_BASE + " " + SOURCE_HEAD,
            ),
        ):
            self.assertTrue(
                scanner.git_output(root, *args) == expected,
                "Pinned routing source scope changed",
            )
        reviewed = scanner.load_reviewed_findings()
        self.assertTrue(IDENTITY in reviewed, "Original routing review missing")
        self.assertTrue(
            MERGE_IDENTITY not in reviewed, "Temporary merge must remain unreviewed"
        )
        original_matcher = scanner.is_reviewed_nonsecret

        def scan_range(head, *, base_registry=False):
            observed = []

            def observe_known_public_value(finding, entries, *, enabled):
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
                    if identity in (IDENTITY, MERGE_IDENTITY):
                        self.assertLess(
                            len(observed), 2, "Unexpected repeated candidate"
                        )
                        blob = scanner.git_output(
                            root, "rev-parse", identity[0] + ":" + SOURCE_PATH
                        )
                        observed.append((*identity, blob))
                # Observation never admits a finding; the unchanged matcher decides.
                return original_matcher(finding, entries, enabled=enabled)

            registry_context = (
                patch.object(
                    scanner,
                    "load_reviewed_findings",
                    return_value=reviewed - {IDENTITY},
                )
                if base_registry
                else contextlib.nullcontext()
            )
            with (
                registry_context,
                patch.object(
                    scanner, "is_reviewed_nonsecret", observe_known_public_value
                ),
            ):
                code, summary = scanner.scan(
                    root, base=SOURCE_BASE, head=head, binary=GITLEAKS_BINARY
                )
            return sorted(observed), (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            )

        base_observed, base_result = scan_range(SOURCE_HEAD, base_registry=True)
        candidate_observed, candidate_result = scan_range(SOURCE_HEAD)
        merge_observed, merge_result = scan_range(TEMPORARY_MERGE)
        emit_verified_canary_receipt(
            {
                "base": base_observed,
                "candidate": candidate_observed,
                "temporary_merge": merge_observed,
            },
            {
                "base": base_result,
                "candidate": candidate_result,
                "temporary_merge": merge_result,
            },
        )


if __name__ == "__main__":
    unittest.main()
