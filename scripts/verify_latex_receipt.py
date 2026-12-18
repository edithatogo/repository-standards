#!/usr/bin/env python3
"""Check the bounded LaTeX native projection using independent caller policy.

This read-only adapter reuses central receipt v1 and the confined artifact reader.
It checks bytes and selected native metadata, not producer authenticity, source
checkout contents, PDF semantics or human decisions. The metadata specimen is
reported by the native adapter but its PDF is not retained. Consistent evidence
therefore remains partial. Nothing from the bundle is executed or published.

Obtain the wrapper digest, source/tree, contract pins, canonical fixture manifest,
check inventory and time window independently of the bundle being inspected.
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from audit_community_bootstrap import EvidenceError, directory_descriptors
from verify_receipt import MAX_BYTES, ReceiptError, inspect_receipt, matches, timestamp, unique_names
from verify_typesetting_receipt import (
    MAX_ARTIFACTS, MAX_ARTIFACT_BYTES, MAX_BUNDLE_BYTES, MAX_JSON_BYTES,
    artifact_inventory, bound_artifact, object_value, read_regular,
    relative_path, require, strict_json,
)

MAX_CASES = 512
NATIVE_PATHS = {
    "verification": "verification/report.json", "pdf": "verification/Thesis.pdf",
    "provenance": "verification/provenance.json", "contract": "contract/latex-native-report.json",
    "first_replay_report": "replay-evidence/first-report.json",
    "first_replay_pdf": "replay-evidence/first.pdf",
    "second_replay_report": "replay-evidence/second-report.json",
    "second_replay_pdf": "replay-evidence/second.pdf",
    "accessibility": "a11y-readiness.json", "rights": "rights-preflight.json",
}
PASS_CHECKS = {
    "source-and-artifact-integrity": None,
    "latex-native-verification": "verification",
    "latex-contract-normalization": "contract",
    "latex-metadata-rendering": "contract",
    "latex-same-toolchain-replay": "first_replay_report",
    "latex-provenance": "provenance",
}
GATES = {
    "full-contract-acceptance": "unexecuted", "institutional-approval": "unverified",
    "publication-rights": "unverified", "pdf-accessibility": "unverified",
    "independent-reproducibility": "unexecuted", "release-authorization": "unverified",
    "rendered-specimen-retention": "uncollected",
}
RENDERED_SCOPE = ["metadata.title", "metadata.author.student_record_name",
                  "metadata.degree.course", "metadata.academic_units[0]",
                  "metadata.submission.month", "metadata.abstract"]
SOURCE_FILES = {".latexmkrc", "template/Thesis.cls", "example/Thesis.tex",
                "example/Bibliography.bib", "scripts/verify.py", "scripts/document_semantics.py"}
VERSION_TOOLS = {"lualatex", "latexmk", "biber", "makeglossaries", "qpdf", "pdfinfo", "pdffonts", "pdftotext"}


def version_one(value):
    require(type(value.get("schema_version")) is int and value["schema_version"] == 1,
            "unsupported_native_projection")


def positive_int(value):
    return type(value) is int and value > 0


def same_metadata(left, right):
    """Compare parsed JSON without Python's bool/int/float equality aliases."""
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def case_inventory(rows):
    require(isinstance(rows, list) and 0 < len(rows) <= MAX_CASES, "invalid_expected_cases")
    cases = {}
    for row in rows:
        row = object_value(row)
        key = row.get("id")
        require(matches(key, r"[A-Za-z0-9_.-]{1,64}") and key not in cases
                and matches(row.get("sha256"), r"[0-9a-f]{64}")
                and row.get("expected_result") in ("valid", "invalid"), "invalid_expected_cases")
        cases[key] = row
    return cases


def check_contract(report, sidecar, cases, *, revision, contract_revision,
                   contract_sha256, fixture_manifest_sha256, rendered_fixture):
    version_one(report)
    require(report.get("scope") == "latex-metadata-only-qualification-slice"
            and report.get("status") == "passed" and report.get("latex_revision") == revision,
            "native_contract_mismatch")
    expected = {"revision": contract_revision, "manifest_sha256": contract_sha256,
                "fixture_manifest_sha256": fixture_manifest_sha256,
                "version": "1.0.0", "status": "candidate-schema-api"}
    require(same_metadata(sidecar.get("contract"), expected)
            and report.get("upstream_revision") == contract_revision
            and report.get("contract_sha256") == contract_sha256
            and report.get("fixture_manifest_sha256") == fixture_manifest_sha256
            and report.get("contract_version") == report.get("adapter_version") == "1.0.0"
            and report.get("contract_status") == "candidate-schema-api", "native_contract_mismatch")
    for key in ("institutional_approval", "pdf_accessibility", "publication_rights"):
        require(report.get(key) == "unverified", "unsupported_native_claim")
    require(report.get("full_contract_acceptance") == "unexecuted"
            and report.get("rendered_scope") == RENDERED_SCOPE, "unsupported_native_claim")
    require(report.get("not_qualified") == ["bibliography", "publication-rights", "PDF/UA", "PDF/A",
            "declarations", "complete-institutional-policy", "cross-engine"], "unsupported_native_claim")
    rows = report.get("input_cases")
    require(isinstance(rows, list) and len(rows) == len(cases)
            and same_metadata(sidecar.get("normalization_cases"), rows), "native_case_mismatch")
    observed = {}
    for row in rows:
        row = object_value(row)
        key = row.get("id")
        require(key in cases and key not in observed and row.get("sha256") == cases[key]["sha256"],
                "native_case_mismatch")
        valid = cases[key]["expected_result"] == "valid"
        outcome = "executed-pass" if valid else "expected-invalid"
        require(row.get("normalization") == outcome
                and row.get("rendering") == ("unexecuted" if valid else "not-applicable"),
                "native_case_mismatch")
        if valid:
            codes = row.get("diagnostic_codes")
            require(isinstance(codes, list) and len(codes) <= MAX_CASES
                    and all(matches(code, r"[A-Za-z0-9_.-]{1,128}") for code in codes)
                    and len(codes) == len(set(codes)), "native_case_mismatch")
        else:
            require(matches(row.get("error_code"), r"[A-Za-z0-9_.-]{1,128}"), "native_case_mismatch")
        observed[key] = outcome
    require(set(observed) == set(cases) and rendered_fixture in cases
            and cases[rendered_fixture]["expected_result"] == "valid"
            and report.get("rendered_fixture") == rendered_fixture
            and report.get("rendered_fixture_sha256") == cases[rendered_fixture]["sha256"],
            "native_case_mismatch")
    rendered = object_value(report.get("rendered"))
    require(rendered.get("rendering") == "executed-pass"
            and positive_int(rendered.get("pdf_bytes"))
            and matches(rendered.get("pdf_sha256"), r"[0-9a-f]{64}")
            and type(rendered.get("title_page")) is int and rendered["title_page"] == 1
            and positive_int(rendered.get("physical_pages"))
            and positive_int(rendered.get("abstract_page"))
            and 1 < rendered["abstract_page"] <= rendered["physical_pages"]
            and type(rendered.get("metadata_fields")) is int and rendered["metadata_fields"] == 5,
            "native_rendering_mismatch")
    require(same_metadata(sidecar.get("rendered_specimen"), {
        "fixture": rendered_fixture, "fixture_sha256": cases[rendered_fixture]["sha256"],
        "scope": RENDERED_SCOPE, "observation": rendered, "pdf_retention": "uncollected",
        "contract_pdf_retained": False,
    }), "native_rendering_mismatch")
    return dict(sorted(Counter(observed.values()).items()))


def check_pdf(report, path, inventory, sizes, headers):
    version_one(report)
    require(report.get("status") == "passed" and report.get("pdf_sha256") == inventory[path]
            and type(report.get("pdf_bytes")) is int and report["pdf_bytes"] == sizes[path]
            and sizes[path] > 5 and headers[path] == b"%PDF-"
            and positive_int(report.get("page_count"))
            and positive_int(report.get("embedded_font_count"))
            and matches(report.get("normalized_text_sha256"), r"[0-9a-f]{64}")
            and matches(report.get("source_date_epoch"), r"[0-9]{1,20}"), "native_pdf_mismatch")


def check_native(reports, paths, inventory, sizes, headers, revision):
    for report, pdf in (("verification", "pdf"), ("first_replay_report", "first_replay_pdf"),
                        ("second_replay_report", "second_replay_pdf")):
        check_pdf(reports[report], paths[pdf], inventory, sizes, headers)
    native, first, second = (reports[key] for key in ("verification", "first_replay_report", "second_replay_report"))
    replay = object_value(first.get("replay"))
    byte_match = inventory[paths["first_replay_pdf"]] == inventory[paths["second_replay_pdf"]]
    require(replay.get("status") == "passed"
            and replay.get("comparison") == "normalized text and page count"
            and type(replay.get("pdf_bytes_equal")) is bool and replay["pdf_bytes_equal"] == byte_match
            and first["normalized_text_sha256"] == second["normalized_text_sha256"]
            and first["page_count"] == second["page_count"]
            and first["source_date_epoch"] == second["source_date_epoch"] == native["source_date_epoch"],
            "native_replay_mismatch")
    provenance = reports["provenance"]
    version_one(provenance)
    require(provenance.get("status") == "evidence-only"
            and provenance.get("scope") == "same-run-validated-synthetic-PDF"
            and provenance.get("source_binding") == "fresh-verified-clean-checkout"
            and same_metadata(provenance.get("source"), {"revision": revision, "tracked_dirty": False}),
            "native_source_mismatch")
    require(same_metadata(provenance.get("pdf"), {
        "sha256": native["pdf_sha256"], "bytes": native["pdf_bytes"],
        "page_count": native["page_count"], "normalized_text_sha256": native["normalized_text_sha256"],
    }) and provenance.get("source_date_epoch") == native["source_date_epoch"], "native_pdf_mismatch")
    sources, versions = object_value(provenance.get("sources")), object_value(provenance.get("tool_versions"))
    require(set(sources) == SOURCE_FILES and all(matches(value, r"[0-9a-f]{64}") for value in sources.values())
            and set(versions) == VERSION_TOOLS and all(isinstance(value, str) and 0 < len(value) <= 240
            and value.isprintable() for value in versions.values()), "native_provenance_mismatch")
    fonts = object_value(provenance.get("font_inventory"))
    require(type(fonts.get("count")) is int and fonts["count"] == native["embedded_font_count"]
            and matches(fonts.get("sha256"), r"[0-9a-f]{64}"), "native_provenance_mismatch")
    require(provenance.get("cross_environment_reproducible") is False
            and provenance.get("institutional_acceptance") is False
            and provenance.get("accessibility_conformance") == "unverified"
            and provenance.get("human_review") == "not-assessed", "unsupported_native_claim")
    accessibility, rights = reports["accessibility"], reports["rights"]
    version_one(accessibility)
    require(accessibility.get("status") == "tagging-unqualified"
            and accessibility.get("pdf_ua_qualified") is False and accessibility.get("pdf_a_qualified") is False
            and accessibility.get("requires_machine_validator") is True
            and accessibility.get("requires_human_accessibility_review") is True
            and rights.get("contract_version") == "1.0.0" and rights.get("scope") == "rights-preflight-only"
            and rights.get("status") in ("plan-only", "blocked") and rights.get("release_authorized") is False
            and rights.get("requires_output_scan") is True, "unsupported_native_claim")
    return byte_match


def inspect_latex_bundle(bundle_root, *, expected_digest, repository, revision, tree,
                         required_checks, expected_cases, contract_revision, contract_sha256,
                         fixture_manifest_sha256, rendered_fixture, not_before, review_by, now,
                         receipt_path="verification-receipt.json", sidecar_path="latex-requirement-status.json"):
    """Validate this native profile without granting publication or programme acceptance."""
    descriptors = []
    try:
        require(matches(tree, r"[0-9a-f]{40}") and matches(contract_revision, r"[0-9a-f]{40}")
                and matches(contract_sha256, r"[0-9a-f]{64}")
                and matches(fixture_manifest_sha256, r"[0-9a-f]{64}"), "invalid_expected_identity")
        cases = case_inventory(expected_cases)
        expected_checks = unique_names(required_checks)
        require(expected_checks == set(PASS_CHECKS) | set(GATES), "invalid_expected_checks")
        require(all(isinstance(value, datetime) and value.utcoffset() is not None
                    for value in (not_before, review_by, now)) and not_before <= now <= review_by,
                "invalid_freshness_policy")
        require(all(hasattr(os, name) for name in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")),
                "safe_reads_unavailable")
        root = Path(bundle_root)
        require(".." not in root.parts, "unsafe_bundle_root")
        receipt_path, sidecar_path = str(relative_path(receipt_path)), str(relative_path(sidecar_path))
        require(receipt_path != sidecar_path, "invalid_artifact_inventory")
        descriptors = directory_descriptors(root.absolute())
        fd = descriptors[-1]
        raw = read_regular(fd, receipt_path, limit=MAX_BYTES)
        central = inspect_receipt(raw, expected_digest=expected_digest, repository=repository,
                                  revision=revision, required_checks=required_checks,
                                  not_before=not_before, now=now)
        wrapper = object_value(strict_json(raw))
        require(central["result"] == "partial", "unsupported_native_claim")
        checks = {row["name"]: row for row in wrapper["checks"]}
        require(set(checks) == expected_checks, "native_check_mismatch")
        inventory = artifact_inventory(wrapper, receipt_path)
        require(len(inventory) <= MAX_ARTIFACTS, "artifact_count")
        bound_artifact(sidecar_path, inventory)
        captured, sizes, headers, total = {}, {}, {}, 0
        wanted = {sidecar_path} | {path for path in NATIVE_PATHS.values() if path.endswith(".json")}
        for name, sha256 in inventory.items():
            json_limit = name in wanted or name.endswith(".json")
            data = read_regular(fd, name, limit=MAX_JSON_BYTES if json_limit else MAX_ARTIFACT_BYTES)
            total += len(data)
            require(total <= MAX_BUNDLE_BYTES, "bundle_size")
            require(hashlib.sha256(data).hexdigest() == sha256, "artifact_digest_mismatch")
            sizes[name], headers[name] = len(data), data[:5]
            if name in wanted:
                captured[name] = object_value(strict_json(data))
        sidecar = captured[sidecar_path]
        version_one(sidecar)
        require(set(sidecar) == {"schema_version", "kind", "source", "generated_at", "execution",
                "overall_result", "contract", "native", "normalization_cases", "rendered_specimen",
                "unresolved_gates", "artifacts"} and sidecar.get("kind") == "umthesis-latex-evidence"
                and sidecar.get("overall_result") == "partial", "unsupported_native_projection")
        require(same_metadata(sidecar.get("source"), {"repository": repository, "revision": revision,
                "tree": tree, "tracked_dirty": False}), "native_source_mismatch")
        execution = object_value(sidecar.get("execution"))
        generated = timestamp(wrapper["generated_at"])
        require(set(execution) == {"started_at", "completed_at", "scope"}
                and execution.get("scope") == "same-job-native-evidence"
                and timestamp(sidecar.get("generated_at")) == generated
                and not_before <= timestamp(execution.get("started_at"))
                <= timestamp(execution.get("completed_at")) == generated <= now <= review_by,
                "native_freshness_mismatch")
        paths = object_value(sidecar.get("native"))
        require(paths == NATIVE_PATHS and sidecar_path not in paths.values(), "unsupported_native_projection")
        for path in paths.values():
            bound_artifact(path, inventory)
        declared = sidecar.get("artifacts")
        require(isinstance(declared, list) and len(declared) == len(inventory) - 1,
                "native_artifact_mismatch")
        seen = set()
        for row in declared:
            row = object_value(row)
            path = bound_artifact(row.get("path"), inventory)
            require(path != sidecar_path and path not in seen and row.get("sha256") == inventory[path]
                    and type(row.get("bytes")) is int and row["bytes"] == sizes[path], "native_artifact_mismatch")
            seen.add(path)
        require(seen == set(inventory) - {sidecar_path}, "native_artifact_mismatch")
        for name, role in PASS_CHECKS.items():
            require(checks[name]["result"] == "pass"
                    and checks[name].get("evidence") == (paths[role] if role else sidecar_path),
                    "native_check_mismatch")
        gates = sidecar.get("unresolved_gates")
        require(isinstance(gates, list) and len(gates) == len(GATES), "native_gate_mismatch")
        seen = set()
        for row in gates:
            row = object_value(row)
            key = row.get("id")
            reason = row.get("reason")
            require(set(row) == {"id", "status", "reason"} and key in GATES and key not in seen
                    and row.get("status") == GATES[key] and isinstance(reason, str)
                    and 0 < len(reason.strip()) <= 1024 and reason.isprintable()
                    and checks[key]["result"] == "skip" and checks[key].get("reason") == reason
                    and checks[key].get("evidence") == sidecar_path, "native_gate_mismatch")
            seen.add(key)
        reports = {role: captured[path] for role, path in paths.items() if path.endswith(".json")}
        outcomes = check_contract(reports["contract"], sidecar, cases, revision=revision,
            contract_revision=contract_revision, contract_sha256=contract_sha256,
            fixture_manifest_sha256=fixture_manifest_sha256, rendered_fixture=rendered_fixture)
        byte_match = check_native(reports, paths, inventory, sizes, headers, revision)
        return {
            "mode": "latex_linked_artifacts_only", "validation": "consistent", "result": "partial",
            "repository": repository, "revision": revision, "tree": tree,
            "receipt_sha256": expected_digest, "native_sidecar_sha256": inventory[sidecar_path],
            "check_count": central["check_count"], "artifact_count": len(inventory), "artifact_bytes": total,
            "artifact_digests_verified": True, "normalization_case_count": len(cases),
            "normalization_results": outcomes, "reported_rendered_specimen_count": 1,
            "rendered_specimen_pdf_retention": "uncollected", "rendered_specimen_digest_verified": False,
            "same_toolchain_pdf_bytes_equal": byte_match, "native_semantics": "bounded_projection_only",
            "native_time_binding": "exporter_job_window_not_intrinsic_reports", "unresolved_gates": dict(GATES),
            "source_checkout_verified": False, "provenance_verified": False, "full_programme_qualified": False,
            "institutional_approval": False, "accessibility_qualified": False, "rights_cleared": False,
            "independent_replay_qualified": False, "release_authorized": False, "reviewer_safe": False,
            "write_authorized": False,
        }
    except ReceiptError:
        raise
    except (OSError, EvidenceError):
        raise ReceiptError("bundle_unavailable") from None
    except (KeyError, TypeError, IndexError, ValueError, RecursionError):
        raise ReceiptError("native_projection_invalid") from None
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def read_expected_cases(path, expected_digest):
    """Read caller-owned canonical fixture inventory, never bundle-owned policy."""
    descriptors = []
    try:
        path = Path(path)
        require(".." not in path.parts and matches(expected_digest, r"[0-9a-f]{64}"), "invalid_expected_cases")
        descriptors = directory_descriptors(path.absolute().parent)
        raw = read_regular(descriptors[-1], path.name, limit=MAX_JSON_BYTES)
        require(hashlib.sha256(raw).hexdigest() == expected_digest, "fixture_manifest_digest_mismatch")
        manifest = object_value(strict_json(raw))
        version_one(manifest)
        require(manifest.get("contract_version") == "1.0.0", "invalid_expected_cases")
        case_inventory(manifest.get("fixtures"))
        return manifest["fixtures"]
    except (OSError, EvidenceError):
        raise ReceiptError("expected_cases_unavailable") from None
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def main(argv=None, *, now=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle_root", type=Path)
    for name in ("sha256", "repository", "revision", "tree", "contract-revision", "contract-sha256",
                 "fixture-manifest-sha256", "fixtures", "rendered-fixture", "not-before", "review-by"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--require-check", action="append", required=True)
    parser.add_argument("--receipt", default="verification-receipt.json")
    parser.add_argument("--sidecar", default="latex-requirement-status.json")
    args = parser.parse_args(argv)
    try:
        cases = read_expected_cases(args.fixtures, args.fixture_manifest_sha256)
        result = inspect_latex_bundle(args.bundle_root, expected_digest=args.sha256, repository=args.repository,
            revision=args.revision, tree=args.tree, required_checks=args.require_check, expected_cases=cases,
            contract_revision=args.contract_revision, contract_sha256=args.contract_sha256,
            fixture_manifest_sha256=args.fixture_manifest_sha256, rendered_fixture=args.rendered_fixture,
            not_before=timestamp(args.not_before), review_by=timestamp(args.review_by),
            now=now if now is not None else datetime.now(UTC), receipt_path=args.receipt, sidecar_path=args.sidecar)
    except ReceiptError as error:
        print(json.dumps({"mode": "latex_linked_artifacts_only", "result": "invalid", "reason": str(error),
                          "provenance_verified": False, "full_programme_qualified": False,
                          "release_authorized": False, "write_authorized": False}))
        return 2
    print(json.dumps(result))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
