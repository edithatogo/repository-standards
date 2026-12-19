"""Synthetic native-format fixtures test consistency, never PDF conformance."""

import copy
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import verify_latex_receipt as verifier
from verify_receipt import ReceiptError

REPOSITORY, REVISION, TREE = "owner/thesis", "a" * 40, "b" * 40
CONTRACT_REVISION, CONTRACT_SHA = "c" * 40, "d" * 64
NOW = datetime(2026, 12, 17, 10, tzinfo=UTC)
CUTOFF, DEADLINE = datetime(2026, 12, 15, tzinfo=UTC), datetime(2026, 12, 22, tzinfo=UTC)
GENERATED, STARTED = "2026-12-16T11:00:00Z", "2026-12-16T10:00:00Z"
SIDECAR = "latex-requirement-status.json"
PASS = ["source-and-artifact-integrity", "latex-native-verification", "latex-contract-normalization",
        "latex-metadata-rendering", "latex-same-toolchain-replay", "latex-provenance"]
SKIPS = {"full-contract-acceptance": "unexecuted", "institutional-approval": "unverified",
         "publication-rights": "unverified", "pdf-accessibility": "unverified",
         "independent-reproducibility": "unexecuted", "release-authorization": "unverified",
         "rendered-specimen-retention": "uncollected"}


def encoded(value):
    return json.dumps(value, sort_keys=True).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class LatexReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        self.cases = [{"id": "doctoral-monograph", "sha256": "1" * 64, "expected_result": "valid"},
                      {"id": "bad-month", "sha256": "2" * 64, "expected_result": "invalid"}]
        manifest = encoded({"schema_version": 1, "contract_version": "1.0.0", "fixtures": self.cases})
        self.fixture_path = self.root / "fixtures.json"
        self.fixture_path.write_bytes(manifest)
        self.fixture_sha = digest(manifest)
        pdf = b"%PDF-1.7 synthetic fixture, not native rendered evidence"
        self.payload = {"verification/Thesis.pdf": pdf, "replay-evidence/first.pdf": pdf,
                        "replay-evidence/second.pdf": pdf, "verification/empty.log": b""}
        base = {"schema_version": 1, "status": "passed", "pdf_sha256": digest(pdf),
                "pdf_bytes": len(pdf), "page_count": 20, "embedded_font_count": 5,
                "normalized_text_sha256": "3" * 64, "source_date_epoch": "1794700800"}
        self.reports = {key: copy.deepcopy(base) for key in
                        ("verification", "first_replay_report", "second_replay_report")}
        self.reports["first_replay_report"]["replay"] = {
            "status": "passed", "comparison": "normalized text and page count", "pdf_bytes_equal": True}
        self.reports["provenance"] = {
            "schema_version": 1, "status": "evidence-only", "scope": "same-run-validated-synthetic-PDF",
            "source_binding": "fresh-verified-clean-checkout", "source": {"revision": REVISION, "tracked_dirty": False},
            "sources": {name: "4" * 64 for name in verifier.SOURCE_FILES},
            "pdf": {"sha256": digest(pdf), "bytes": len(pdf), "page_count": 20, "normalized_text_sha256": "3" * 64},
            "font_inventory": {"count": 5, "sha256": "5" * 64},
            "tool_versions": {name: "synthetic 1.0" for name in verifier.VERSION_TOOLS},
            "source_date_epoch": "1794700800", "cross_environment_reproducible": False,
            "institutional_acceptance": False, "accessibility_conformance": "unverified", "human_review": "not-assessed",
        }
        observed = [{"id": "doctoral-monograph", "sha256": "1" * 64, "normalization": "executed-pass",
                     "diagnostic_codes": [], "rendering": "unexecuted"},
                    {"id": "bad-month", "sha256": "2" * 64, "normalization": "expected-invalid",
                     "error_code": "metadata.invalid", "rendering": "not-applicable"}]
        rendered = {"rendering": "executed-pass", "pdf_sha256": "6" * 64, "pdf_bytes": 12345,
                    "title_page": 1, "abstract_page": 2, "physical_pages": 4, "metadata_fields": 5}
        scope = ["metadata.title", "metadata.author.student_record_name", "metadata.degree.course",
                 "metadata.academic_units[0]", "metadata.submission.month", "metadata.abstract"]
        self.reports["contract"] = {
            "schema_version": 1, "scope": "latex-metadata-only-qualification-slice", "status": "passed",
            "latex_revision": REVISION, "upstream_revision": CONTRACT_REVISION, "contract_sha256": CONTRACT_SHA,
            "fixture_manifest_sha256": self.fixture_sha, "contract_version": "1.0.0", "adapter_version": "1.0.0",
            "contract_status": "candidate-schema-api", "institutional_approval": "unverified",
            "pdf_accessibility": "unverified", "publication_rights": "unverified", "full_contract_acceptance": "unexecuted",
            "input_cases": observed, "rendered_fixture": "doctoral-monograph", "rendered_fixture_sha256": "1" * 64,
            "rendered": rendered, "rendered_scope": scope,
            "not_qualified": ["bibliography", "publication-rights", "PDF/UA", "PDF/A", "declarations",
                              "complete-institutional-policy", "cross-engine"],
        }
        self.reports["accessibility"] = {"schema_version": 1, "status": "tagging-unqualified",
            "pdf_ua_qualified": False, "pdf_a_qualified": False, "requires_machine_validator": True,
            "requires_human_accessibility_review": True}
        self.reports["rights"] = {"contract_version": "1.0.0", "scope": "rights-preflight-only",
            "status": "plan-only", "release_authorized": False, "requires_output_scan": True}
        self.sidecar = {
            "schema_version": 1, "kind": "umthesis-latex-evidence", "overall_result": "partial",
            "source": {"repository": REPOSITORY, "revision": REVISION, "tree": TREE, "tracked_dirty": False},
            "generated_at": GENERATED,
            "execution": {"started_at": STARTED, "completed_at": GENERATED, "scope": "same-job-native-evidence"},
            "contract": {"revision": CONTRACT_REVISION, "manifest_sha256": CONTRACT_SHA,
                         "fixture_manifest_sha256": self.fixture_sha, "version": "1.0.0", "status": "candidate-schema-api"},
            "native": dict(verifier.NATIVE_PATHS), "normalization_cases": copy.deepcopy(observed),
            "rendered_specimen": {"fixture": "doctoral-monograph", "fixture_sha256": "1" * 64,
                "scope": scope, "observation": copy.deepcopy(rendered), "pdf_retention": "uncollected",
                "contract_pdf_retained": False},
            "unresolved_gates": [{"id": key, "status": status, "reason": "Requires separately qualified evidence."}
                                  for key, status in SKIPS.items()],
        }
        evidence = [SIDECAR, "verification/report.json", "contract/latex-native-report.json",
                    "contract/latex-native-report.json", "replay-evidence/first-report.json", "verification/provenance.json"]
        self.wrapper = {"schema_version": 1, "repository": REPOSITORY, "revision": REVISION,
            "generated_at": GENERATED, "result": "partial",
            "checks": [{"name": key, "result": "pass", "evidence": path} for key, path in zip(PASS, evidence)]
                + [{"name": key, "result": "skip", "evidence": SIDECAR,
                    "reason": "Requires separately qualified evidence."} for key in SKIPS]}
        self.write_bundle()

    def write_bundle(self):
        payload = {**self.payload, **{self.sidecar["native"][role]: encoded(value) for role, value in self.reports.items()}}
        for name, raw in payload.items():
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        self.sidecar["artifacts"] = [{"path": path, "sha256": digest(raw), "bytes": len(raw)} for path, raw in payload.items()]
        raw = encoded(self.sidecar)
        (self.bundle / SIDECAR).write_bytes(raw)
        self.wrapper["artifacts"] = [{"path": path, "sha256": digest(value)} for path, value in {**payload, SIDECAR: raw}.items()]
        self.write_wrapper()

    def write_wrapper(self):
        raw = encoded(self.wrapper)
        (self.bundle / "verification-receipt.json").write_bytes(raw)
        self.expected_digest = digest(raw)

    def rebind_raw(self, path, raw):
        (self.bundle / path).write_bytes(raw)
        for row in self.wrapper["artifacts"]:
            if row["path"] == path:
                row["sha256"] = digest(raw)
        self.write_wrapper()

    def inspect(self, **changes):
        kwargs = dict(expected_digest=self.expected_digest, repository=REPOSITORY, revision=REVISION, tree=TREE,
            required_checks=PASS + list(SKIPS), expected_cases=self.cases, contract_revision=CONTRACT_REVISION,
            contract_sha256=CONTRACT_SHA, fixture_manifest_sha256=self.fixture_sha, rendered_fixture="doctoral-monograph",
            not_before=CUTOFF, review_by=DEADLINE, now=NOW)
        kwargs.update(changes)
        return verifier.inspect_latex_bundle(self.bundle, **kwargs)

    def reject_changes(self, targets):
        for target, key, value in targets:
            old = copy.deepcopy(target[key])
            target[key] = value
            self.write_bundle()
            with self.subTest(key=key, value=value), self.assertRaises(ReceiptError):
                self.inspect()
            target[key] = old

    def test_consistent_native_observation_remains_partial_and_unprivileged(self):
        result = self.inspect()
        self.assertEqual(result["result"], "partial")
        self.assertEqual(result["check_count"], 13)
        self.assertEqual(result["normalization_results"], {"executed-pass": 1, "expected-invalid": 1})
        self.assertEqual(result["normalization_case_count"], 2)
        self.assertEqual(result["reported_rendered_specimen_count"], 1)
        self.assertEqual(result["unresolved_gates"], SKIPS)
        self.assertTrue(result["same_toolchain_pdf_bytes_equal"])
        for key in ("rendered_specimen_digest_verified", "source_checkout_verified", "provenance_verified",
                    "full_programme_qualified", "institutional_approval", "accessibility_qualified", "rights_cleared",
                    "independent_replay_qualified", "release_authorized", "reviewer_safe", "write_authorized"):
            self.assertFalse(result[key], key)

    def test_original_wrapper_and_artifact_digests_reject_tampering(self):
        old = self.expected_digest
        self.wrapper["generated_at"] = "2026-12-16T11:00:01Z"
        self.write_wrapper()
        with self.assertRaisesRegex(ReceiptError, "digest_mismatch"):
            self.inspect(expected_digest=old)
        (self.bundle / "verification/Thesis.pdf").write_bytes(b"changed private bytes")
        with self.assertRaisesRegex(ReceiptError, "artifact_digest_mismatch"):
            self.inspect()

    def test_independent_source_contract_and_case_expectations_cannot_be_replaced(self):
        for field, value in (("repository", "owner/other"), ("revision", "9" * 40), ("tree", "9" * 40),
                             ("contract_revision", "9" * 40), ("contract_sha256", "9" * 64),
                             ("fixture_manifest_sha256", "9" * 64), ("rendered_fixture", "bad-month"),
                             ("expected_cases", []), ("expected_cases", [self.cases[0], self.cases[0]])):
            with self.subTest(field=field), self.assertRaises(ReceiptError):
                self.inspect(**{field: value})

    def test_native_source_reports_must_agree_with_expected_clean_revision(self):
        self.reject_changes([(self.sidecar["source"], "revision", "9" * 40),
            (self.sidecar["source"], "tracked_dirty", True), (self.reports["contract"], "latex_revision", "9" * 40),
            (self.reports["provenance"]["source"], "revision", "9" * 40)])

    def test_numeric_aliases_do_not_substitute_for_native_booleans(self):
        self.reject_changes([(self.sidecar["source"], "tracked_dirty", 0),
            (self.reports["provenance"]["source"], "tracked_dirty", 0),
            (self.sidecar["rendered_specimen"], "contract_pdf_retained", 0),
            (self.sidecar["rendered_specimen"]["observation"], "title_page", True)])

    def test_case_inventory_duplicates_missing_rows_and_wrong_outcomes_fail(self):
        original = copy.deepcopy(self.reports["contract"]["input_cases"])
        candidates = [original[:-1], [original[0], original[0]],
                      [{**original[0], "sha256": "9" * 64}, original[1]],
                      [original[0], {**original[1], "normalization": "executed-pass"}]]
        for rows in candidates:
            self.reports["contract"]["input_cases"] = rows
            self.sidecar["normalization_cases"] = copy.deepcopy(rows)
            self.write_bundle()
            with self.subTest(rows=rows), self.assertRaises(ReceiptError):
                self.inspect()

    def test_aggregate_check_inventory_and_unresolved_gates_are_not_optional(self):
        with self.assertRaises(ReceiptError):
            self.inspect(required_checks=PASS)
        self.wrapper["checks"].append({"name": "unrelated", "result": "pass"})
        self.write_wrapper()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.wrapper["checks"].pop()
        self.wrapper["checks"][6]["result"] = "pass"
        self.write_wrapper()
        with self.assertRaisesRegex(ReceiptError, "native_gate_mismatch"):
            self.inspect()

    def test_native_pass_does_not_authorize_release_approval_or_retention(self):
        self.reject_changes([(self.reports["rights"], "release_authorized", True),
            (self.reports["accessibility"], "pdf_ua_qualified", True),
            (self.reports["provenance"], "institutional_acceptance", True),
            (self.reports["contract"], "full_contract_acceptance", "passed"),
            (self.sidecar["rendered_specimen"], "pdf_retention", "retained")])

    def test_native_pdf_and_provenance_must_match_actual_retained_bytes(self):
        self.reject_changes([(self.reports["verification"], "pdf_sha256", "9" * 64),
                             (self.reports["provenance"]["pdf"], "bytes", 9),
                             (self.reports["provenance"]["font_inventory"], "count", 9)])

    def test_replay_binary_mismatch_is_preserved_without_cross_environment_claim(self):
        raw = b"%PDF-1.7 different synthetic replay bytes"
        self.payload["replay-evidence/second.pdf"] = raw
        self.reports["second_replay_report"].update(pdf_sha256=digest(raw), pdf_bytes=len(raw))
        self.write_bundle()
        with self.assertRaisesRegex(ReceiptError, "native_replay_mismatch"):
            self.inspect()
        self.reports["first_replay_report"]["replay"]["pdf_bytes_equal"] = False
        self.write_bundle()
        result = self.inspect()
        self.assertFalse(result["same_toolchain_pdf_bytes_equal"])
        self.assertFalse(result["independent_replay_qualified"])
        self.assertEqual(result["result"], "partial")
        self.reports["second_replay_report"]["normalized_text_sha256"] = "9" * 64
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_execution_window_is_checked_against_caller_policy(self):
        with self.assertRaises(ReceiptError):
            self.inspect(now=datetime(2026, 12, 23, tzinfo=UTC))
        self.reject_changes([(self.sidecar["execution"], "started_at", "2026-12-14T10:00:00Z"),
                             (self.sidecar["execution"], "completed_at", "2026-12-16T10:59:59Z"),
                             (self.sidecar["execution"], "started_at", "2026-12-16T12:00:00Z")])

    def test_paths_duplicate_entries_unbound_evidence_and_missing_files_fail(self):
        original = copy.deepcopy(self.wrapper)
        for path in ("../private", "/tmp/private", "./verification/report.json", "verification//report.json",
                     "verification/../report.json", "verification\\report.json", "verification-receipt.json"):
            self.wrapper = copy.deepcopy(original)
            self.wrapper["artifacts"][0]["path"] = path
            self.write_wrapper()
            with self.subTest(path=path), self.assertRaises(ReceiptError):
                self.inspect()
        self.wrapper = copy.deepcopy(original)
        self.wrapper["artifacts"].append(copy.deepcopy(self.wrapper["artifacts"][0]))
        self.write_wrapper()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.write_bundle()
        self.wrapper["checks"][1]["evidence"] = "missing.json"
        self.write_wrapper()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.wrapper["checks"][1]["evidence"] = "verification/report.json"
        self.write_bundle()
        (self.bundle / "verification/Thesis.pdf").unlink()
        with self.assertRaises(ReceiptError):
            self.inspect()

    @unittest.skipUnless(hasattr(os, "symlink") and hasattr(os, "link"), "Filesystem links required")
    def test_links_and_nonregular_files_are_rejected_without_following(self):
        target = self.bundle / "verification/Thesis.pdf"
        raw = target.read_bytes()
        outside = self.root / "outside.pdf"
        outside.write_bytes(raw)
        target.unlink()
        target.symlink_to(outside)
        with self.assertRaises(ReceiptError):
            self.inspect()
        target.unlink()
        os.link(outside, target)
        with self.assertRaises(ReceiptError):
            self.inspect()
        target.unlink()
        if hasattr(os, "mkfifo"):
            os.mkfifo(target)
            with self.assertRaises(ReceiptError):
                self.inspect()
            target.unlink()
        target.write_bytes(raw)
        moved = self.root / "verification"
        (self.bundle / "verification").rename(moved)
        (self.bundle / "verification").symlink_to(moved, target_is_directory=True)
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_sidecar_json_and_resource_limits_are_fail_closed(self):
        raw = (self.bundle / SIDECAR).read_bytes()
        for changed in (b"[]", b"\xff", raw.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'),
                        raw.replace(b'"overall_result": "partial"', b'"overall_result": NaN')):
            self.rebind_raw(SIDECAR, changed)
            with self.assertRaises(ReceiptError):
                self.inspect()
        self.write_bundle()
        for key, value in (("MAX_ARTIFACTS", 2), ("MAX_ARTIFACT_BYTES", 8), ("MAX_BUNDLE_BYTES", 8), ("MAX_JSON_BYTES", 8)):
            with self.subTest(key=key), patch.object(verifier, key, value), self.assertRaises(ReceiptError):
                self.inspect()

    def test_canonical_case_manifest_must_match_its_independent_digest(self):
        self.assertEqual(verifier.read_expected_cases(self.fixture_path, self.fixture_sha), self.cases)
        self.fixture_path.write_bytes(b"{}")
        with self.assertRaisesRegex(ReceiptError, "fixture_manifest_digest_mismatch"):
            verifier.read_expected_cases(self.fixture_path, self.fixture_sha)

    def test_native_inventory_and_projection_cannot_hide_or_add_sidecars(self):
        original = copy.deepcopy(self.sidecar)
        variants = []
        for mode in ("missing", "duplicate", "bytes", "digest", "unbound", "unknown-profile"):
            changed = copy.deepcopy(original)
            if mode == "missing":
                changed["artifacts"].pop()
            elif mode == "duplicate":
                changed["artifacts"][-1] = copy.deepcopy(changed["artifacts"][0])
            elif mode == "bytes":
                changed["artifacts"][0]["bytes"] += 1
            elif mode == "digest":
                changed["artifacts"][0]["sha256"] = "9" * 64
            elif mode == "unbound":
                changed["native"]["contract"] = "private/missing.json"
            else:
                changed["kind"] = "future-native-evidence"
            variants.append((mode, changed))
        for mode, changed in variants:
            self.rebind_raw(SIDECAR, encoded(changed))
            with self.subTest(mode=mode), self.assertRaises(ReceiptError):
                self.inspect()

    def test_cli_keeps_partial_nonzero_and_redacts_invalid_payloads(self):
        args = [str(self.bundle), "--sha256", self.expected_digest, "--repository", REPOSITORY,
                "--revision", REVISION, "--tree", TREE, "--contract-revision", CONTRACT_REVISION,
                "--contract-sha256", CONTRACT_SHA, "--fixture-manifest-sha256", self.fixture_sha,
                "--fixtures", str(self.fixture_path), "--rendered-fixture", "doctoral-monograph",
                "--not-before", CUTOFF.isoformat(), "--review-by", DEADLINE.isoformat()]
        for key in PASS + list(SKIPS):
            args.extend(["--require-check", key])
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(verifier.main(args, now=NOW), 1)
        self.assertEqual(json.loads(output.getvalue())["result"], "partial")
        (self.bundle / "verification/Thesis.pdf").write_bytes(b"PRIVATE_SENTINEL")
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(verifier.main(args, now=NOW), 2)
        self.assertNotIn("PRIVATE_SENTINEL", output.getvalue())
        self.assertNotIn(str(self.bundle), output.getvalue())
        self.assertFalse(json.loads(output.getvalue())["write_authorized"])


if __name__ == "__main__":
    unittest.main()
