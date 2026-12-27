"""Four immutable public Workbench nonidentifiers with native rejection controls."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import privacy_scan as scanner
import test_privacy_scan as fixtures

SOURCE_REPOSITORY = "edithatogo/searchright"
SOURCE_ORIGIN = "59f0e30553207fb0a96263695fdef4695e8f7920"
SOURCE_HEAD = "df23bc82035325b1676175f0607ade41986bcae6"
PREFIX = "benchmarks/workbench-public/"
SOURCE_CASES = (
    (
        (
            "be3c57407f041e0916e12215151b70e51da82e38",
            PREFIX + "editions/independent/results/AW.json",
            "CREDIT_CARD", 44, 3774, 3791,
            "492cadabd8a89cfb723df2f7f1bf6f71275c76475190f7d6f03b02830b8b33cf",
            "repository",
        ),
        "0b72409429658334702d6affb16d2c93fd2c4c612746891aeae0c1b8f0ea3f99",
    ),
    (
        (
            "abb39aa44c27a07849043dc949f65f89a54f96fd",
            PREFIX + "editions/independent/review/cases.csv",
            "CREDIT_CARD", 24, 27255, 27272,
            "492cadabd8a89cfb723df2f7f1bf6f71275c76475190f7d6f03b02830b8b33cf",
            "repository",
        ),
        "07418385e66611f15ac6bcc2652167a3fb954827ba18129a25fd461d474de331",
    ),
    (
        (
            "8c493a1aad80ac2085ec06dd8696bca175f50823",
            PREFIX + "editions/independent/review/cases.json",
            "CREDIT_CARD", 1157, 76315, 76332,
            "492cadabd8a89cfb723df2f7f1bf6f71275c76475190f7d6f03b02830b8b33cf",
            "repository",
        ),
        "ea608584607c21d1a4877c98dcbd1b822a1cdb693edd455d601acfb4d605416c",
    ),
    (
        (
            "366048b138803f33deba99059847f8e1e7bd6572",
            PREFIX + "editions/open-research/data/previous.json",
            "PHONE_NUMBER", 3827, 123677, 123687,
            "461d1c2f8ad861fadc5941ac15092af3eb65252d1bdad1998d5887359d14081f",
            "repository",
        ),
        "b73986be11c2fc897375a386c06995cf73b2e98bc01766a45ccccf906eb1c8b2",
    ),
)
IDENTITIES = frozenset(identity for identity, _ in SOURCE_CASES)
EXPECTED_OBSERVATIONS = {
    "base": sorted(IDENTITIES),
    "candidate": sorted(IDENTITIES),
}
# Selected, scanned, blocking, reviewed, advisory, skipped, omitted, complete.
EXPECTED_RESULTS = {
    "base": (4, 4, 4, 0, 2, 0, 0, True),
    "candidate": (4, 4, 0, 4, 2, 0, 0, True),
}


def report_counts(report):
    return tuple(report[key] for key in (
        "files_selected", "files_scanned", "blocking_findings",
        "reviewed_nonidentifier_count", "advisory_findings", "skipped_count",
        "findings_omitted", "coverage_complete",
    ))


def verified_base_lookups(observed, source_bytes):
    """Check both membership lookups against the pinned bytes before reporting blob identities."""
    fallbacks = []
    for identity in IDENTITIES:
        path, line = identity[1], identity[3]
        text = source_bytes[path].decode("utf-8-sig")
        raw_line = text.split("\n")[line - 1].rstrip("\r").encode("utf-8")
        fallbacks.append(("line:" + hashlib.sha256(raw_line).hexdigest(), *identity[1:]))
    if observed != sorted([*IDENTITIES, *fallbacks]):
        raise AssertionError("Pinned Workbench base lookup equality failed")
    return [value for value in observed if value in IDENTITIES]


def emit_verified_canary_receipt(observed, results) -> None:
    """Never turn assumed inventories or partial native results into success."""
    if observed != EXPECTED_OBSERVATIONS:
        raise AssertionError("Pinned Workbench canary identity equality failed")
    if results != EXPECTED_RESULTS:
        raise AssertionError("Pinned Workbench canary aggregate equality failed")
    print(json.dumps({
        "repository": SOURCE_REPOSITORY,
        "source_origin": SOURCE_ORIGIN,
        "source_head": SOURCE_HEAD,
        "scope": "four_exact_immutable_blobs",
        "files_selected": 4,
        "files_scanned": 4,
        "base": {"blocking": 4, "reviewed": 0, "advisory": 2},
        "candidate": {"blocking": 0, "reviewed": 4, "advisory": 2},
        "coverage_complete": True,
        "skipped": 0,
        "findings_omitted": 0,
    }, sort_keys=True), flush=True)


class MembershipObserver(set):
    """Observe actual scanner identities without changing set membership."""

    def __init__(self, values):
        super().__init__(values)
        self.observed = []

    def __contains__(self, value):
        self.observed.append(value)
        return super().__contains__(value)


class WorkbenchRegistryTests(unittest.TestCase):
    def test_base_requires_exactly_one_matching_line_lookup_after_each_blob_miss(self):
        raw = {}
        lines = []
        for identity in sorted(IDENTITIES):
            path, line = identity[1], identity[3]
            text = ("fixture " + str(line)).encode()
            raw[path] = b"\xef\xbb\xbf" + b"header\r\n" * (line - 1) + text + b"\r\ntrailer"
            lines.append(("line:" + hashlib.sha256(text).hexdigest(), *identity[1:]))
        observed = sorted([*IDENTITIES, *lines])
        self.assertEqual(verified_base_lookups(observed, raw), sorted(IDENTITIES))
        changed = ("line:" + "0" * 64, *lines[0][1:])
        for bad in (sorted(IDENTITIES), sorted([*IDENTITIES, *lines[1:]]),
                    sorted([*observed, lines[0]]), sorted([*IDENTITIES, changed, *lines[1:]]),
                    sorted([*lines, *sorted(IDENTITIES)[1:]])):
            with self.assertRaises(AssertionError):
                verified_base_lookups(bad, raw)

    def test_successful_blob_matches_must_not_do_fallback_lookups(self):
        extra = ("line:" + "a" * 64, *sorted(IDENTITIES)[0][1:])
        unexpected = dict(EXPECTED_OBSERVATIONS, candidate=sorted([*IDENTITIES, extra]))
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(AssertionError):
            emit_verified_canary_receipt(unexpected, EXPECTED_RESULTS)
        self.assertEqual(output.getvalue(), "")

    def test_only_the_four_observed_exact_identities_are_registered(self):
        actual = {
            identity for identity in scanner.load_privacy_reviews()
            if identity[1].startswith(PREFIX)
        }
        self.assertEqual(actual, IDENTITIES)

    def test_prior_256_records_order_and_existing_byte_bound_are_preserved(self):
        raw = scanner.TRUSTED_PRIVACY_REVIEWS.read_bytes()
        entries = json.loads(raw)["findings"]
        self.assertGreaterEqual(len(entries), 260)
        prior = json.dumps(entries[:256], sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True).encode()
        self.assertEqual(hashlib.sha256(prior).hexdigest(),
                         "3c487edbd3c7914199663094483974457600714f9d2f72296a0be977bedaf144")
        self.assertEqual(scanner.MAX_PRIVACY_REVIEW_BYTES, 256 * 1024)
        self.assertLessEqual(len(raw), scanner.MAX_PRIVACY_REVIEW_BYTES)


class WorkbenchReceiptTests(unittest.TestCase):
    def test_requested_canary_fails_without_native_presidio(self):
        # Reimport with the hosted request set and the native capability missing.
        # Missing capability must fail setUpClass before reading any source.
        with patch.object(fixtures, "HAS_PRESIDIO", False), patch.dict(
            os.environ, {"SEARCHRIGHT_WORKBENCH_REVIEW_ROOT": "/unread-requested-source"}
        ):
            spec = importlib.util.spec_from_file_location("workbench_missing_native", __file__)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(module.WorkbenchNativeSourceTests)
            result = unittest.TestResult()
            suite.run(result)
        self.assertFalse(result.wasSuccessful())
        self.assertEqual(result.skipped, [])
        self.assertEqual(len(result.errors), 1)
        self.assertIn("Requested Workbench canary requires native Presidio", result.errors[0][1])

    def test_only_verified_native_identities_and_counts_emit_fixed_receipt(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            emit_verified_canary_receipt(EXPECTED_OBSERVATIONS, EXPECTED_RESULTS)
        receipt = json.loads(output.getvalue())
        self.assertEqual(receipt["source_head"], SOURCE_HEAD)
        self.assertEqual(receipt["scope"], "four_exact_immutable_blobs")
        self.assertEqual(receipt["candidate"]["reviewed"], 4)
        for identity in IDENTITIES:
            self.assertNotIn(identity[6], output.getvalue())

    def test_missing_duplicate_changed_and_incomplete_results_emit_nothing(self):
        altered = list(EXPECTED_OBSERVATIONS["candidate"])
        altered[0] = (*altered[0][:6], "0" * 64, altered[0][7])
        cases = (
            ({}, EXPECTED_RESULTS, "identity"),
            ({**EXPECTED_OBSERVATIONS, "candidate": altered}, EXPECTED_RESULTS, "identity"),
            ({**EXPECTED_OBSERVATIONS, "base": []}, EXPECTED_RESULTS, "identity"),
            ({**EXPECTED_OBSERVATIONS, "candidate": sorted(IDENTITIES) * 2},
             EXPECTED_RESULTS, "identity"),
            (EXPECTED_OBSERVATIONS, {}, "aggregate"),
            (EXPECTED_OBSERVATIONS, {**EXPECTED_RESULTS, "candidate": (4, 4, 0, 0, 2, 0, 0, True)},
             "aggregate"),
            (EXPECTED_OBSERVATIONS, {**EXPECTED_RESULTS, "candidate": (4, 3, 0, 4, 2, 1, 0, False)},
             "aggregate"),
            (EXPECTED_OBSERVATIONS, {**EXPECTED_RESULTS, "candidate": "UNVERIFIED"}, "aggregate"),
        )
        for observed, results, failure in cases:
            with self.subTest(failure=failure):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    with self.assertRaises(AssertionError) as caught:
                        emit_verified_canary_receipt(observed, results)
                self.assertEqual(str(caught.exception),
                                 "Pinned Workbench canary " + failure + " equality failed")
                self.assertEqual(output.getvalue(), "")


@unittest.skipUnless(
    os.environ.get("SEARCHRIGHT_WORKBENCH_REVIEW_ROOT"),
    "Native pinned source canary not requested; set SEARCHRIGHT_WORKBENCH_REVIEW_ROOT",
)
class WorkbenchNativeSourceTests(fixtures.GitFixture):
    @classmethod
    def setUpClass(cls):
        if not fixtures.HAS_PRESIDIO:
            raise AssertionError("Requested Workbench canary requires native Presidio")
        root = Path(os.environ["SEARCHRIGHT_WORKBENCH_REVIEW_ROOT"]).resolve(strict=True)

        def source_git(*args):
            result = subprocess.run(
                ["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
                check=False, capture_output=True, timeout=30,
            )
            if result.returncode:
                raise AssertionError("Pinned Workbench source object unavailable")
            return result.stdout

        cls.source_bytes = {}
        for identity, digest in SOURCE_CASES:
            blob, path, _, line, start, end, span_digest, _ = identity
            for revision in (SOURCE_ORIGIN, SOURCE_HEAD):
                if source_git("rev-parse", revision + ":" + path).strip().decode() != blob:
                    raise AssertionError("Pinned Workbench source blob changed")
            raw = source_git("cat-file", "blob", blob)
            if hashlib.sha256(raw).hexdigest() != digest:
                raise AssertionError("Pinned Workbench source byte digest changed")
            text = raw.decode("utf-8-sig")
            if (hashlib.sha256(text[start:end].encode()).hexdigest() != span_digest
                    or text.count("\n", 0, start) + 1 != line):
                raise AssertionError("Pinned Workbench source span changed")
            cls.source_bytes[path] = raw
        cls.recognizers = scanner.build_recognizers()

    def setUp(self):
        super().setUp()
        self.base = self.git("rev-parse", "HEAD")
        for path, raw in self.source_bytes.items():
            self.put(path, raw)
        self.source_commit = self.commit()

    def scan(self, *, reviews=None, **options):
        observer = MembershipObserver(
            scanner.load_privacy_reviews() if reviews is None else reviews
        )
        with patch.object(scanner, "load_privacy_reviews", return_value=observer):
            report = scanner.scan_repository(self.root, recognizers=self.recognizers, **options)
        return sorted(observer.observed), report

    def assert_counts(self, report, expected):
        self.assertTrue(report_counts(report) == expected,
                        "Pinned Workbench native rejection counts changed")

    def test_actual_base_and_candidate_native_identities_and_coverage(self):
        reviewed = scanner.load_privacy_reviews()
        base_observed, base_report = self.scan(reviews=reviewed - IDENTITIES)
        candidate_observed, candidate_report = self.scan()
        emit_verified_canary_receipt(
            {"base": verified_base_lookups(base_observed, self.source_bytes),
             "candidate": candidate_observed},
            {"base": report_counts(base_report), "candidate": report_counts(candidate_report)},
        )

    def test_every_identity_coordinate_remains_required(self):
        reviewed = scanner.load_privacy_reviews()
        for identity, _ in SOURCE_CASES:
            replacements = ("0" * 40, identity[1] + ".unreviewed", "AU_TFN",
                            identity[3] + 1, identity[4] + 1, identity[5] + 1,
                            "0" * 64, "sensitive")
            for coordinate, replacement in enumerate(replacements):
                with self.subTest(path=identity[1], coordinate=coordinate):
                    changed = list(identity)
                    changed[coordinate] = replacement
                    findings = scanner.analyze_text(
                        self.source_bytes[identity[1]].decode("utf-8-sig"),
                        identity[1], self.recognizers, "repository", blob_oid=identity[0],
                        reviewed=(reviewed - {identity}) | {tuple(changed)},
                    )
                    counts = tuple(sum(item["count"] for item in findings
                                       if item["severity"] == severity)
                                   for severity in ("blocking", "reviewed_nonidentifier", "advisory"))
                    advisories = 2 if identity[1].endswith("/review/cases.json") else 0
                    self.assertTrue(counts == (1, 0, advisories),
                                    "Mismatched exact identity must remain blocking")

    def test_exact_staged_bytes_and_changed_committed_blobs_remain_blocking(self):
        self.git("reset", "--soft", self.base)
        observed, staged = self.scan(staged=True)
        self.assertEqual(observed, [])
        self.assert_counts(staged, EXPECTED_RESULTS["base"])
        self.git("reset", "--hard", self.source_commit)
        for path, raw in self.source_bytes.items():
            self.put(path, raw + b"\n")
        self.commit()
        _, changed = self.scan()
        self.assert_counts(changed, EXPECTED_RESULTS["base"])

    def test_same_bytes_at_other_paths_remain_blocking(self):
        for path, raw in self.source_bytes.items():
            self.put(path.replace("workbench-public/", "workbench-unreviewed/"), raw)
        self.commit()
        _, report = self.scan()
        self.assert_counts(report, (8, 8, 4, 4, 4, 0, 0, True))

    def test_sensitive_profile_retains_all_six_matches_as_blocking(self):
        _, report = self.scan(profile="sensitive")
        self.assert_counts(report, (4, 4, 6, 0, 0, 0, 0, True))

    def test_real_neighboring_synthetic_identifiers_are_never_reviewed(self):
        vectors = {entity: (context, value) for entity, context, value
                   in fixtures._generated_recognizer_vectors()}
        updated = []
        neighbors = []
        for identity, _ in (SOURCE_CASES[0], SOURCE_CASES[-1]):
            label, value = vectors[identity[2]]
            neighbors.append(value)
            self.put(identity[1], self.source_bytes[identity[1]]
                     + ("\n" + label + ": " + value + "\n").encode())
            updated.append((identity, (self.git("rev-parse", ":" + identity[1]), *identity[1:])))
        self.commit()
        _, actual = self.scan()
        self.assert_counts(actual, (4, 4, 4, 2, 2, 0, 0, True))

        # These two changed blobs are disposable controls, never registry entries.
        # Bind only their original source spans; actual adjacent native detections
        # must remain blocking even when a different span in the same blob is reviewed.
        fixture_reviews = scanner.load_privacy_reviews()
        for original, changed in updated:
            fixture_reviews.discard(original)
            fixture_reviews.add(changed)
        _, controlled = self.scan(reviews=fixture_reviews)
        self.assert_counts(controlled, (4, 4, 2, 4, 2, 0, 0, True))
        for report in (actual, controlled):
            self.assertTrue(all(value not in json.dumps(report) for value in neighbors),
                            "Matched values must not appear in reports")


if __name__ == "__main__":
    unittest.main()
