"""Behavioral, schema, and negative-control tests for F05 release supply-chain evidence."""

import base64
import copy
import datetime as dt
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import attested_evidence
import fastjsonschema

from _schema_validation import compile_schema
import grype_scan
import release_supply_chain as rsc
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas/release-supply-chain-v1.schema.json"
FIXTURE_PATH = ROOT / "tests/fixtures/release-supply-chain-v1.json"

NOW = dt.datetime(2026, 12, 15, 1, 0, 0, tzinfo=dt.UTC)
NOT_BEFORE = dt.datetime(2026, 12, 14, 0, 0, 0, tzinfo=dt.UTC)
REPOSITORY = "owner/example"
SOURCE_URI = "https://github.com/owner/example"
COMMIT_SHA = "a" * 40
TRUSTED_BUILDERS = (
    "https://github.com/slsa-framework/slsa-github-generator/.github/workflows/generator_generic_slsa3.yml",
    "https://github.com/actions/runner/github-hosted",
)


def load_fixture(**overrides):
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    for key, value in overrides.items():
        data[key] = value
    return data


def sample_cyclonedx(version="2.14.1"):
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "components": [
            {
                "type": "library",
                "name": "requests",
                "version": version,
                "purl": f"pkg:pypi/requests@{version}",
            }
        ],
    }


def sample_spdx(version="1.4.0"):
    return {
        "spdxVersion": "SPDX-2.3",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": "example-sbom",
        "packages": [
            {
                "name": "serde",
                "SPDXID": "SPDXRef-Package-serde",
                "versionInfo": version,
                "externalRefs": [
                    {
                        "referenceCategory": "PACKAGE-MANAGER",
                        "referenceType": "purl",
                        "referenceLocator": f"pkg:cargo/serde@{version}",
                    }
                ],
            }
        ],
    }


def sample_grype_report(severity=None):
    return {
        "matches": []
        if severity is None
        else [
            {
                "vulnerability": {"id": "CVE-2026-0001", "severity": severity},
                "artifact": {"name": "requests", "version": "2.14.1"},
            }
        ],
        "ignoredMatches": [],
        "descriptor": {"name": "grype", "version": grype_scan.TOOLS["grype"]["version"]},
    }


class SchemaAndFixtureTests(unittest.TestCase):
    def verify(self, candidate=None, *, raw=None, **options):
        if raw is None:
            doc = load_fixture() if candidate is None else candidate
            raw = json.dumps(doc).encode("utf-8")
        kwargs = {
            "expected_digest": hashlib.sha256(raw).hexdigest(),
            "expected_repository": REPOSITORY,
            "expected_source_uri": SOURCE_URI,
            "expected_source_sha": COMMIT_SHA,
            "trusted_builder_ids": TRUSTED_BUILDERS,
            "not_before": NOT_BEFORE,
            "now": NOW,
            "hosted_attestation_verified": False,
        }
        kwargs.update(options)
        return rsc.verify_release_contract(raw, **kwargs)

    def test_schema_has_no_remote_refs_and_accepts_canonical_fixture(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertNotRegex(json.dumps(schema), r'"\$ref"\s*:\s*"(?!#)')
        validate = compile_schema(schema)
        fixture = load_fixture()
        validate(fixture)
        result = self.verify(fixture)
        self.assertEqual(result["mode"], "offline_contract_only")
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["hosted_attestation_verified"])
        self.assertFalse(result["publish_authorized"])
        self.assertFalse(result["write_authorized"])

    def test_all_six_declared_archetypes_validate(self):
        channel_by_archetype = {
            "python_wheel": "pypi",
            "rust_crate": "crates_io",
            "node_package": "npm",
            "container_image": "oci_registry",
            "data_release": "zenodo_doi",
            "documentation": "docs_site",
        }
        for archetype, channel in channel_by_archetype.items():
            with self.subTest(archetype=archetype):
                doc = load_fixture(archetype=archetype)
                doc["artifacts"][0]["kind"] = archetype
                doc["publication"]["target_channel"] = channel
                result = self.verify(doc)
                self.assertEqual(result["archetype"], archetype)
                self.assertFalse(result["write_authorized"])

    def test_schema_rejects_unknown_fields_and_bad_types(self):
        unknown_top = load_fixture(unexpected="value")
        bad_version = load_fixture(schema_version=True)
        empty_rollback = load_fixture()
        empty_rollback["rollback"]["instructions"] = []
        for candidate in (unknown_top, bad_version, empty_rollback):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(
                rsc.SupplyChainError, "^schema_validation_failed$"
            ):
                self.verify(candidate)

    def test_strict_json_and_size_bounds_enforced(self):
        for raw, reason in (
            (b'{"schema_version":1,"schema_version":1}', "duplicate_json_key"),
            (b"[]", "schema_validation_failed"),
            (b"\xff", "invalid_json"),
            (b"{", "invalid_json"),
            (
                json.dumps(load_fixture())
                .replace("12.0", "NaN")
                .encode("utf-8"),
                "nonfinite_number",
            ),
            (b" " * (rsc.MAX_BYTES + 1), "contract_size"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(
                rsc.SupplyChainError, f"^{reason}$"
            ):
                self.verify(raw=raw)


class ProvenanceNegativeControlTests(unittest.TestCase):
    def verify(self, candidate=None, **options):
        doc = load_fixture() if candidate is None else candidate
        raw = json.dumps(doc).encode("utf-8")
        kwargs = {
            "expected_digest": hashlib.sha256(raw).hexdigest(),
            "expected_repository": REPOSITORY,
            "expected_source_uri": SOURCE_URI,
            "expected_source_sha": COMMIT_SHA,
            "trusted_builder_ids": TRUSTED_BUILDERS,
            "not_before": NOT_BEFORE,
            "now": NOW,
            "hosted_attestation_verified": False,
        }
        kwargs.update(options)
        return rsc.verify_release_contract(raw, **kwargs)

    def test_contract_digest_mismatch_is_rejected(self):
        doc = load_fixture()
        with self.assertRaisesRegex(rsc.SupplyChainError, "^digest_mismatch$"):
            self.verify(doc, expected_digest="0" * 64)

    def test_artifact_substitution_is_rejected(self):
        # 1. Swapped artifact digest
        swapped = load_fixture()
        swapped["artifacts"][0]["sha256"] = "f" * 64
        # 2. Extra unattested artifact
        extra = load_fixture()
        extra["artifacts"].append(
            {
                "name": "evil.whl",
                "kind": "python_wheel",
                "sha256": "e" * 64,
                "size_bytes": 128,
            }
        )
        # 3. Subject name mismatch
        renamed = load_fixture()
        renamed["provenance"]["subject_digests"][0]["name"] = "other-1.2.3.whl"
        for candidate in (swapped, extra, renamed):
            with self.subTest(candidate=candidate["artifacts"]), self.assertRaisesRegex(
                rsc.SupplyChainError, "^artifact_substitution$"
            ):
                self.verify(candidate)

    def test_wrong_source_uri_and_source_digest_are_rejected(self):
        wrong_uri = load_fixture()
        wrong_uri["provenance"]["source_uri"] = "https://github.com/attacker/example"
        with self.assertRaisesRegex(rsc.SupplyChainError, "^source_uri_mismatch$"):
            self.verify(wrong_uri)

        wrong_src_block = load_fixture()
        wrong_src_block["source"]["repository_uri"] = "https://github.com/attacker/example"
        with self.assertRaisesRegex(rsc.SupplyChainError, "^source_uri_mismatch$"):
            self.verify(wrong_src_block)

        wrong_sha = load_fixture()
        wrong_sha["provenance"]["source_digest"] = "b" * 40
        with self.assertRaisesRegex(rsc.SupplyChainError, "^source_digest_mismatch$"):
            self.verify(wrong_sha)

        zero_sha = load_fixture()
        zero_sha["source"]["commit_sha"] = "0" * 40
        zero_sha["provenance"]["source_digest"] = "0" * 40
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_trusted_context$"):
            self.verify(zero_sha, expected_source_sha="0" * 40)

    def test_mismatched_builder_id_is_rejected(self):
        doc = load_fixture()
        doc["provenance"]["builder_id"] = "https://github.com/untrusted/builder/.github/workflows/build.yml"
        with self.assertRaisesRegex(rsc.SupplyChainError, "^builder_id_mismatch$"):
            self.verify(doc)

    def test_unsigned_and_tampered_provenance_are_rejected(self):
        for status in ("unsigned", "tampered"):
            doc = load_fixture()
            doc["provenance"]["signing_status"] = status
            with self.subTest(status=status), self.assertRaisesRegex(
                rsc.SupplyChainError, "^provenance_unsigned_or_tampered$"
            ):
                self.verify(doc)

    def test_expired_and_revoked_signing_trust_are_rejected(self):
        revoked_flag = load_fixture()
        revoked_flag["provenance"]["trust_revoked"] = True
        revoked_status = load_fixture()
        revoked_status["provenance"]["signing_status"] = "revoked_trust"
        for candidate in (revoked_flag, revoked_status):
            with self.assertRaisesRegex(rsc.SupplyChainError, "^signing_trust_revoked$"):
                self.verify(candidate)

        expired_status = load_fixture()
        expired_status["provenance"]["signing_status"] = "expired_trust"
        expired_after = load_fixture()
        expired_after["provenance"]["trust_not_after"] = "2026-12-15T00:59:59Z"
        not_yet_valid = load_fixture()
        not_yet_valid["provenance"]["trust_not_before"] = "2026-12-15T01:00:01Z"
        for candidate in (expired_status, expired_after, not_yet_valid):
            with self.assertRaisesRegex(rsc.SupplyChainError, "^signing_trust_expired$"):
                self.verify(candidate)

    def test_unsupported_slsa_level_claims_rejected_offline_and_allowed_when_hosted_verified(self):
        for claim in ("build_l1", "build_l2", "build_l3"):
            doc = load_fixture()
            doc["provenance"]["slsa_level_claim"] = claim
            with self.subTest(claim=claim), self.assertRaisesRegex(
                rsc.SupplyChainError, "^unsupported_slsa_level_claim$"
            ):
                self.verify(doc, hosted_attestation_verified=False)

        # Even if document claims verified_hosted, caller must pass hosted_attestation_verified=True
        spoofed = load_fixture()
        spoofed["provenance"]["signing_status"] = "verified_hosted"
        spoofed["provenance"]["slsa_level_claim"] = "build_l3"
        spoofed["verification"]["mode"] = "hosted_attested"
        spoofed["verification"]["status"] = "pass"
        spoofed["verification"]["hosted_gates_open"] = []
        with self.assertRaisesRegex(rsc.SupplyChainError, "^unsupported_slsa_level_claim$"):
            self.verify(spoofed, hosted_attestation_verified=False)

        # When caller independently established hosted attestation, verified_hosted + build_l3 is accepted
        verified = copy.deepcopy(spoofed)
        verified["publication"]["dry_run"] = False
        verified["publication"]["publish_authorized"] = True
        result = self.verify(verified, hosted_attestation_verified=True)
        self.assertTrue(result["hosted_attestation_verified"])
        self.assertTrue(result["publish_authorized"])
        self.assertFalse(result["write_authorized"])
        self.assertEqual(result["slsa_level_claim"], "build_l3")


class ReproducibilityTests(unittest.TestCase):
    def test_identical_builds_are_reproducible(self):
        res = rsc.compare_reproducible_builds(["4" * 64, "4" * 64])
        self.assertEqual(res["status"], "reproducible")
        self.assertTrue(res["reproducible"])

    def test_divergent_builds_require_documented_nondeterminism(self):
        with self.assertRaisesRegex(rsc.SupplyChainError, "^undocumented_build_nondeterminism$"):
            rsc.compare_reproducible_builds(["4" * 64, "5" * 64], [])
        res = rsc.compare_reproducible_builds(
            ["4" * 64, "5" * 64],
            ["zip mtime headers vary across build hosts until SOURCE_DATE_EPOCH is pinned"],
        )
        self.assertEqual(res["status"], "nondeterministic_documented")
        self.assertFalse(res["reproducible"])

    def test_invalid_or_single_build_digest_rejected(self):
        for digests in ([], ["4" * 64], ["not-a-digest", "4" * 64]):
            with self.subTest(digests=digests), self.assertRaisesRegex(
                rsc.SupplyChainError, "^invalid_reproducibility_evidence$"
            ):
                rsc.compare_reproducible_builds(digests)


class PublicationSeparationTests(unittest.TestCase):
    def verify(self, candidate, **options):
        raw = json.dumps(candidate).encode("utf-8")
        kwargs = {
            "expected_digest": hashlib.sha256(raw).hexdigest(),
            "expected_repository": REPOSITORY,
            "expected_source_uri": SOURCE_URI,
            "expected_source_sha": COMMIT_SHA,
            "trusted_builder_ids": TRUSTED_BUILDERS,
            "not_before": NOT_BEFORE,
            "now": NOW,
            "hosted_attestation_verified": False,
        }
        kwargs.update(options)
        return rsc.verify_release_contract(raw, **kwargs)

    def test_publication_must_stay_separate_from_validation(self):
        doc = load_fixture()
        doc["publication"]["stage_separated_from_validation"] = False
        with self.assertRaisesRegex(rsc.SupplyChainError, "^publication_not_separated$"):
            self.verify(doc)

    def test_untrusted_pr_cannot_publish_or_target_release_channel(self):
        for trigger in ("pull_request", "pull_request_target"):
            doc = load_fixture()
            doc["publication"]["trigger_event"] = trigger
            doc["publication"]["target_channel"] = "pypi"
            with self.subTest(trigger=trigger), self.assertRaisesRegex(
                rsc.SupplyChainError, "^untrusted_pr_publication$"
            ):
                self.verify(doc)

        # PR dry-run validation with no target channel is allowed
        pr_dry = load_fixture()
        pr_dry["publication"].update(
            trigger_event="pull_request",
            target_channel="none",
            explicit_authorization=False,
            authorizer_role="none",
            dry_run=True,
            publish_authorized=False,
        )
        res = self.verify(pr_dry)
        self.assertFalse(res["publish_authorized"])

    def test_live_release_or_doi_requires_explicit_authorization_and_hosted_verification(self):
        doc = load_fixture(archetype="data_release")
        doc["artifacts"][0]["kind"] = "data_release"
        doc["provenance"]["signing_status"] = "verified_hosted"
        doc["verification"]["mode"] = "hosted_attested"
        doc["verification"]["status"] = "pass"
        doc["verification"]["hosted_gates_open"] = []
        doc["publication"].update(
            target_channel="zenodo_doi",
            dry_run=False,
            publish_authorized=True,
            explicit_authorization=False,
            authorizer_role="none",
        )
        with self.assertRaisesRegex(rsc.SupplyChainError, "^missing_explicit_authorization$"):
            self.verify(doc, hosted_attestation_verified=True)

        # Offline unverified provenance cannot authorize live publication even with explicit authorization
        offline_live = load_fixture()
        offline_live["publication"].update(dry_run=False, publish_authorized=True)
        with self.assertRaisesRegex(rsc.SupplyChainError, "^unverified_provenance_blocks_publication$"):
            self.verify(offline_live, hosted_attestation_verified=False)

    def test_blocked_dependency_audit_prevents_publication(self):
        doc = load_fixture()
        doc["dependency_audit"].update(outcome="blocked", blocking_matches=1, total_matches=1)
        doc["provenance"]["signing_status"] = "verified_hosted"
        doc["verification"]["mode"] = "hosted_attested"
        doc["verification"]["status"] = "fail"
        doc["verification"]["hosted_gates_open"] = []
        doc["publication"].update(dry_run=False, publish_authorized=True)
        with self.assertRaisesRegex(rsc.SupplyChainError, "^audit_blocks_publication$"):
            self.verify(doc, hosted_attestation_verified=True)


class ReuseAndAssemblerTests(unittest.TestCase):
    def test_pinned_action_references_reuse_sha_pin_rule(self):
        good = [
            f"actions/checkout@{'a' * 40}",
            f"anchore/sbom-action@{'b' * 40}",
            "./.github/actions/grype-scan",
        ]
        res = rsc.check_pinned_action_references(good)
        self.assertTrue(res["all_actions_sha_pinned"])
        self.assertEqual(res["unpinned_references"], [])

        bad = [f"actions/checkout@{'a' * 40}", "actions/upload-artifact@v7", "owner/repo@main"]
        res_bad = rsc.check_pinned_action_references(bad)
        self.assertFalse(res_bad["all_actions_sha_pinned"])
        self.assertEqual(res_bad["unpinned_references"], ["actions/upload-artifact@v7", "owner/repo@main"])

    def test_sbom_and_grype_verification_reuses_grype_scan_controls(self):
        db = {"built": "2026-12-14T12:00:00Z", "valid": True}
        for sbom_doc, expected_fmt in ((sample_cyclonedx(), "cyclonedx"), (sample_spdx(), "spdx")):
            res = rsc.verify_sbom_and_audit(
                sbom_doc=sbom_doc,
                grype_report=sample_grype_report(),
                grype_exit_code=0,
                db_status=db,
                severity_cutoff="critical",
                mode="enforce",
                now=NOW,
            )
            self.assertEqual(res["sbom_format"], expected_fmt)
            self.assertEqual(res["identified_packages"], 1)
            self.assertEqual(res["outcome"], "pass")

        # Unresolved SBOM rejected via grype_scan.inventory_summary
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_sbom_inventory$"):
            rsc.verify_sbom_and_audit(
                sbom_doc=sample_cyclonedx(version=">=2.14"),
                grype_report=sample_grype_report(),
                grype_exit_code=0,
                db_status=db,
                severity_cutoff="critical",
                mode="enforce",
                now=NOW,
            )

        # Stale DB rejected via grype_scan.validate_database
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_vulnerability_db$"):
            rsc.verify_sbom_and_audit(
                sbom_doc=sample_cyclonedx(),
                grype_report=sample_grype_report(),
                grype_exit_code=0,
                db_status={"built": "2026-11-01T00:00:00Z", "valid": True},
                severity_cutoff="critical",
                mode="enforce",
                now=NOW,
            )

        # Suppressed matches rejected via grype_scan.evaluate
        suppressed = sample_grype_report()
        suppressed["ignoredMatches"] = sample_grype_report("Critical")["matches"]
        with self.assertRaisesRegex(rsc.SupplyChainError, "^vulnerability_policy_invalid$"):
            rsc.verify_sbom_and_audit(
                sbom_doc=sample_cyclonedx(),
                grype_report=suppressed,
                grype_exit_code=0,
                db_status=db,
                severity_cutoff="critical",
                mode="enforce",
                now=NOW,
            )

        # Critical vulnerability in enforce mode yields blocked
        blocked = rsc.verify_sbom_and_audit(
            sbom_doc=sample_cyclonedx(),
            grype_report=sample_grype_report("Critical"),
            grype_exit_code=2,
            db_status=db,
            severity_cutoff="critical",
            mode="enforce",
            now=NOW,
        )
        self.assertEqual(blocked["outcome"], "blocked")
        self.assertEqual(blocked["blocking_matches"], 1)

    def test_released_sbom_consumption_delegates_to_released_sbom_select_asset(self):
        release = {
            "id": 99,
            "published_at": "2026-12-14T00:00:00Z",
            "draft": False,
            "prerelease": False,
            "assets": [
                {
                    "id": 42,
                    "name": "example-1.2.3.cdx.json",
                    "size": 120,
                    "digest": "sha256:" + "5" * 64,
                }
            ],
        }
        selected = rsc.verify_released_sbom_asset(release, "example-1.2.3.cdx.json")
        self.assertEqual(selected["id"], 42)

        bad_release = copy.deepcopy(release)
        bad_release["draft"] = True
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_release_sbom_asset$"):
            rsc.verify_released_sbom_asset(bad_release, "example-1.2.3.cdx.json")

    def test_authenticate_release_artifact_delegates_to_attested_evidence(self):
        raw = b"wheel-bytes-fixture"
        digest = hashlib.sha256(raw).hexdigest()
        with patch.object(
            attested_evidence.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)
        ) as mock_run:
            result = rsc.authenticate_release_artifact(
                raw,
                expected_digest=digest,
                producer_repository=REPOSITORY,
                producer_revision=COMMIT_SHA,
                workflow="supply-chain-evidence.yml",
            )
        mock_run.assert_called_once()
        self.assertTrue(result["producer_attestation_verified"])
        self.assertFalse(result["write_authorized"])

        with (
            patch.object(
                attested_evidence.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)
            ),
            self.assertRaisesRegex(rsc.SupplyChainError, "^attestation_unverified$"),
        ):
            rsc.authenticate_release_artifact(
                raw,
                expected_digest=digest,
                producer_repository=REPOSITORY,
                producer_revision=COMMIT_SHA,
                workflow="supply-chain-evidence.yml",
            )

    def test_assemble_and_verify_roundtrip_plus_cli_no_untrusted_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "example-1.2.3-py3-none-any.whl"
            artifact.write_bytes(b"deterministic wheel payload")
            artifact_sha = hashlib.sha256(artifact.read_bytes()).hexdigest()

            sbom_path = root / "example-1.2.3.cdx.json"
            sbom_path.write_text(json.dumps(sample_cyclonedx()), encoding="utf-8")
            report_path = root / "grype-report.json"
            report_path.write_text(json.dumps(sample_grype_report()), encoding="utf-8")
            db_path = root / "db-status.json"
            db_path.write_text(
                json.dumps({"built": "2026-12-14T12:00:00Z", "valid": True}), encoding="utf-8"
            )

            contract = rsc.assemble_release_evidence(
                repository=REPOSITORY,
                release_tag="v1.2.3",
                archetype="python_wheel",
                source_sha=COMMIT_SHA,
                source_ref="refs/tags/v1.2.3",
                toolchain={
                    "immutable_ref": "python:3.15.2@sha256:" + "1" * 64,
                    "lockfile_sha256": "2" * 64,
                    "components": [{"name": "python", "version": "3.15.2", "digest_sha256": "3" * 64}],
                },
                artifact_paths=[artifact],
                sbom_path=sbom_path,
                grype_report_path=report_path,
                grype_exit_code=0,
                db_status_path=db_path,
                severity_cutoff="critical",
                mode="enforce",
                builder_id=TRUSTED_BUILDERS[0],
                rollback={
                    "strategy": "yank_and_republish_patch",
                    "instructions": ["Yank affected wheel and cut patch release."],
                    "yank_or_revoke_supported": True,
                },
                action_refs=[f"actions/checkout@{'a' * 40}"],
                publication={
                    "stage_separated_from_validation": True,
                    "trigger_event": "release",
                    "explicit_authorization": True,
                    "authorizer_role": "repository_owner",
                    "target_channel": "pypi",
                    "dry_run": True,
                    "publish_authorized": False,
                },
                build_digests=[artifact_sha, artifact_sha],
                now=NOW,
            )

            self.assertEqual(contract["provenance"]["slsa_level_claim"], "none")
            self.assertEqual(contract["verification"]["mode"], "offline_contract_only")
            self.assertEqual(contract["verification"]["status"], "held")
            self.assertEqual(contract["artifacts"][0]["sha256"], artifact_sha)

            contract_path = root / "release-contract.json"
            raw = (json.dumps(contract, indent=2) + "\n").encode("utf-8")
            contract_path.write_bytes(raw)
            contract_sha = hashlib.sha256(raw).hexdigest()

            out = io.StringIO()
            with redirect_stdout(out):
                code = rsc.main(
                    [
                        "verify",
                        str(contract_path),
                        "--sha256",
                        contract_sha,
                        "--repository",
                        REPOSITORY,
                        "--source-uri",
                        SOURCE_URI,
                        "--source-sha",
                        COMMIT_SHA,
                        "--trusted-builder",
                        TRUSTED_BUILDERS[0],
                        "--not-before",
                        NOT_BEFORE.isoformat(),
                    ],
                    now=NOW,
                )
            # Offline held contract returns 1 (coherent non-pass/held), never 0 without hosted verification
            self.assertEqual(code, 1)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["status"], "held")
            self.assertFalse(payload["write_authorized"])

            # Invalid/tampered contract returns 2 and never echoes untrusted content
            tampered = copy.deepcopy(contract)
            tampered["release_tag"] = "SECRET-UNTRUSTED-MARKER"
            tampered["provenance"]["builder_id"] = "https://evil.invalid/SECRET-UNTRUSTED-MARKER"
            bad_raw = json.dumps(tampered).encode("utf-8")
            bad_path = root / "bad-contract.json"
            bad_path.write_bytes(bad_raw)
            err_out = io.StringIO()
            with redirect_stdout(err_out):
                bad_code = rsc.main(
                    [
                        "verify",
                        str(bad_path),
                        "--sha256",
                        hashlib.sha256(bad_raw).hexdigest(),
                        "--repository",
                        REPOSITORY,
                        "--source-uri",
                        SOURCE_URI,
                        "--source-sha",
                        COMMIT_SHA,
                        "--trusted-builder",
                        TRUSTED_BUILDERS[0],
                        "--not-before",
                        NOT_BEFORE.isoformat(),
                    ],
                    now=NOW,
                )
            self.assertEqual(bad_code, 2)
            self.assertNotIn("SECRET-UNTRUSTED-MARKER", err_out.getvalue())
            self.assertEqual(json.loads(err_out.getvalue())["reason"], "builder_id_mismatch")



class AdversarialHardeningTests(unittest.TestCase):
    def verify(self, candidate, **options):
        raw = json.dumps(candidate).encode("utf-8")
        kwargs = {
            "expected_digest": hashlib.sha256(raw).hexdigest(),
            "expected_repository": REPOSITORY,
            "expected_source_uri": SOURCE_URI,
            "expected_source_sha": COMMIT_SHA,
            "trusted_builder_ids": TRUSTED_BUILDERS,
            "not_before": NOT_BEFORE,
            "now": NOW,
            "hosted_attestation_verified": False,
        }
        kwargs.update(options)
        return rsc.verify_release_contract(raw, **kwargs)

    def test_mutable_toolchain_references_are_rejected(self):
        mutable_refs = (
            "latest",
            "main",
            "stable",
            "canary",
            "refs/heads/main",
            "refs/tags/v1.2.3",
            "python:latest",
            "python:3.15.2",
            "ghcr.io/owner/img:main",
            "ghcr.io/owner/toolchain:canary",
            "ghcr.io/owner/toolchain:1.2.3",
            "python:latest@sha256:" + "1" * 64,
            "ghcr.io/owner/toolchain@sha256:" + "0" * 64,
            "python:3.15.2@sha256:not-a-hex-digest",
            "refs/heads/main@sha256:" + "1" * 64,
            "https://github.com/owner/toolchain",
            "https://github.com/owner/toolchain@main",
            "https://github.com/owner/toolchain@v1.2.3",
            "https://github.com/owner/toolchain@" + "0" * 40,
            "http://github.com/owner/toolchain@" + "a" * 40,
            "owner/toolchain@main",
            "python:3.15.2@sha256:" + "1" * 64 + " ",
        )
        for ref in mutable_refs:
            doc = load_fixture()
            doc["toolchain"]["immutable_ref"] = ref
            with self.subTest(ref=ref), self.assertRaisesRegex(
                rsc.SupplyChainError, "^mutable_toolchain_reference$"
            ):
                self.verify(doc)

    def test_valid_immutable_toolchain_references_are_accepted(self):
        immutable_refs = (
            "python:3.15.2@sha256:" + "1" * 64,
            "ghcr.io/owner/toolchain@sha256:" + "1" * 64,
            "ghcr.io/owner/toolchain:1.2.3@sha256:" + "1" * 64,
            "localhost:5000/owner/toolchain:2.0@sha512:" + "a" * 128,
            "https://github.com/owner/toolchain@" + "a" * 40,
            "git+https://github.com/owner/toolchain.git@" + "b" * 64,
            "https://releases.example.org/toolchains/python-3.15.2.tar.gz@sha256:" + "c" * 64,
            "owner/toolchain@" + "a" * 40,
        )
        for ref in immutable_refs:
            doc = load_fixture()
            doc["toolchain"]["immutable_ref"] = ref
            with self.subTest(ref=ref):
                result = self.verify(doc)
                self.assertEqual(result["status"], "held")

    def test_assemble_rejects_mutable_toolchain_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "example-1.2.3-py3-none-any.whl"
            artifact.write_bytes(b"wheel payload")
            sbom_path = root / "example-1.2.3.cdx.json"
            sbom_path.write_text(json.dumps(sample_cyclonedx()), encoding="utf-8")
            report_path = root / "grype-report.json"
            report_path.write_text(json.dumps(sample_grype_report()), encoding="utf-8")
            db_path = root / "db-status.json"
            db_path.write_text(json.dumps({"built": "2026-12-14T12:00:00Z", "valid": True}), encoding="utf-8")
            for bad_ref in ("refs/heads/main", "ghcr.io/owner/toolchain:canary"):
                with self.subTest(ref=bad_ref), self.assertRaisesRegex(
                    rsc.SupplyChainError, "^mutable_toolchain_reference$"
                ):
                    rsc.assemble_release_evidence(
                        repository=REPOSITORY,
                        release_tag="v1.2.3",
                        archetype="python_wheel",
                        source_sha=COMMIT_SHA,
                        source_ref="refs/tags/v1.2.3",
                        toolchain={
                            "immutable_ref": bad_ref,
                            "lockfile_sha256": "2" * 64,
                            "components": [{"name": "python", "version": "3.15.2", "digest_sha256": "3" * 64}],
                        },
                        artifact_paths=[artifact],
                        sbom_path=sbom_path,
                        grype_report_path=report_path,
                        grype_exit_code=0,
                        db_status_path=db_path,
                        severity_cutoff="critical",
                        mode="enforce",
                        builder_id=TRUSTED_BUILDERS[0],
                        rollback={
                            "strategy": "yank_and_republish_patch",
                            "instructions": ["Yank affected wheel and cut patch release."],
                            "yank_or_revoke_supported": True,
                        },
                        action_refs=[f"actions/checkout@{'a' * 40}"],
                        publication={
                            "stage_separated_from_validation": True,
                            "trigger_event": "release",
                            "explicit_authorization": True,
                            "authorizer_role": "repository_owner",
                            "target_channel": "pypi",
                            "dry_run": True,
                            "publish_authorized": False,
                        },
                        now=NOW,
                    )

    def test_passing_status_requires_hosted_mode_verified_provenance_and_closed_gates(self):
        # 1. Mutating only verification.status to "pass" on the offline fixture must fail closed
        #    even when hosted_attestation_verified=True (both API and CLI).
        only_pass = load_fixture()
        only_pass["verification"]["status"] = "pass"
        with self.assertRaisesRegex(rsc.SupplyChainError, "^verification_status_mismatch$"):
            self.verify(only_pass, hosted_attestation_verified=True)

        with tempfile.TemporaryDirectory() as tmp:
            contract_path = Path(tmp) / "only-pass.json"
            raw = json.dumps(only_pass).encode("utf-8")
            contract_path.write_bytes(raw)
            out = io.StringIO()
            with redirect_stdout(out):
                code = rsc.main(
                    [
                        "verify",
                        str(contract_path),
                        "--sha256",
                        hashlib.sha256(raw).hexdigest(),
                        "--repository",
                        REPOSITORY,
                        "--source-uri",
                        SOURCE_URI,
                        "--source-sha",
                        COMMIT_SHA,
                        "--trusted-builder",
                        TRUSTED_BUILDERS[0],
                        "--not-before",
                        NOT_BEFORE.isoformat(),
                        "--hosted-attestation-verified",
                    ],
                    now=NOW,
                )
            self.assertEqual(code, 2)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["status"], "invalid")
            self.assertEqual(payload["reason"], "verification_status_mismatch")
            self.assertFalse(payload["hosted_attestation_verified"])

        # 2. Hosted mode + closed gates + pass status with unverified_offline signing fails closed.
        unverified_signing = load_fixture()
        unverified_signing["verification"].update(
            mode="hosted_attested", status="pass", hosted_gates_open=[]
        )
        with self.assertRaisesRegex(rsc.SupplyChainError, "^verification_status_mismatch$"):
            self.verify(unverified_signing, hosted_attestation_verified=True)

        # 3. Hosted mode + verified_hosted signing + pass status with open hosted gates fails closed.
        open_gate = load_fixture()
        open_gate["provenance"]["signing_status"] = "verified_hosted"
        open_gate["verification"].update(
            mode="hosted_attested",
            status="pass",
            hosted_gates_open=["downstream_canary_verification"],
        )
        with self.assertRaisesRegex(rsc.SupplyChainError, "^verification_status_mismatch$"):
            self.verify(open_gate, hosted_attestation_verified=True)

        # 4. Offline mode + verified_hosted signing + pass status fails closed.
        offline_mode_pass = load_fixture()
        offline_mode_pass["provenance"]["signing_status"] = "verified_hosted"
        offline_mode_pass["verification"].update(
            mode="offline_contract_only",
            status="pass",
            hosted_gates_open=["live_release_tag_and_build"],
        )
        with self.assertRaisesRegex(rsc.SupplyChainError, "^verification_status_mismatch$"):
            self.verify(offline_mode_pass, hosted_attestation_verified=True)

        # 5. Hosted mode + held status with unverified_offline signing fails closed.
        hosted_unverified_held = load_fixture()
        hosted_unverified_held["verification"].update(
            mode="hosted_attested", status="held", hosted_gates_open=[]
        )
        with self.assertRaisesRegex(rsc.SupplyChainError, "^verification_status_mismatch$"):
            self.verify(hosted_unverified_held, hosted_attestation_verified=True)

        # 6. Coherent hosted-verified contract passes API and CLI with exit code 0.
        coherent_pass = load_fixture()
        coherent_pass["provenance"]["signing_status"] = "verified_hosted"
        coherent_pass["verification"].update(
            mode="hosted_attested", status="pass", hosted_gates_open=[]
        )
        res = self.verify(coherent_pass, hosted_attestation_verified=True)
        self.assertEqual(res["mode"], "hosted_attested")
        self.assertEqual(res["status"], "pass")
        self.assertTrue(res["hosted_attestation_verified"])
        self.assertEqual(res["hosted_gates_open"], [])
        self.assertFalse(res["write_authorized"])

        with tempfile.TemporaryDirectory() as tmp:
            contract_path = Path(tmp) / "coherent-pass.json"
            raw = json.dumps(coherent_pass).encode("utf-8")
            contract_path.write_bytes(raw)
            out = io.StringIO()
            with redirect_stdout(out):
                code = rsc.main(
                    [
                        "verify",
                        str(contract_path),
                        "--sha256",
                        hashlib.sha256(raw).hexdigest(),
                        "--repository",
                        REPOSITORY,
                        "--source-uri",
                        SOURCE_URI,
                        "--source-sha",
                        COMMIT_SHA,
                        "--trusted-builder",
                        TRUSTED_BUILDERS[0],
                        "--not-before",
                        NOT_BEFORE.isoformat(),
                        "--hosted-attestation-verified",
                    ],
                    now=NOW,
                )
            self.assertEqual(code, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["status"], "pass")
            self.assertTrue(payload["hosted_attestation_verified"])

    def test_stale_future_and_naive_timestamps_are_rejected(self):
        for bad_ts, reason in (
            ("2026-12-13T23:59:59Z", "outside_freshness_window"),
            ("2026-12-15T01:00:01Z", "outside_freshness_window"),
            ("2026-12-15T00:00:00", "schema_validation_failed"),
            ("2026-12-15T00:00:00.0000001Z", "invalid_timestamp"),
        ):
            doc = load_fixture()
            doc["verification"]["verified_at"] = bad_ts
            with self.subTest(ts=bad_ts), self.assertRaisesRegex(
                rsc.SupplyChainError, f"^{reason}$"
            ):
                self.verify(doc)

    def test_spoofed_audit_outcome_inconsistent_with_match_counts_fails(self):
        pass_with_matches = load_fixture()
        pass_with_matches["dependency_audit"].update(outcome="pass", blocking_matches=1, total_matches=1)

        findings_blocking_enforce = load_fixture()
        findings_blocking_enforce["dependency_audit"].update(
            mode="enforce", outcome="findings", blocking_matches=1, total_matches=2
        )

        blocked_zero = load_fixture()
        blocked_zero["dependency_audit"].update(
            mode="enforce", outcome="blocked", blocking_matches=0, total_matches=0
        )

        for candidate in (pass_with_matches, findings_blocking_enforce, blocked_zero):
            with self.subTest(audit=candidate["dependency_audit"]), self.assertRaisesRegex(
                rsc.SupplyChainError, "^audit_outcome_mismatch$"
            ):
                self.verify(candidate)

    def test_offline_contract_cannot_omit_open_hosted_gates(self):
        doc = load_fixture()
        doc["verification"]["hosted_gates_open"] = []
        with self.assertRaisesRegex(rsc.SupplyChainError, "^missing_open_hosted_gates$"):
            self.verify(doc)

    def test_reproducible_digests_must_bind_to_declared_artifact(self):
        doc = load_fixture()
        doc["reproducibility"]["build_digests"] = ["9" * 64, "9" * 64]
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_reproducibility_evidence$"):
            self.verify(doc)

    def test_pull_request_source_ref_blocks_live_release_even_with_release_event(self):
        doc = load_fixture()
        doc["source"]["ref"] = "refs/pull/42/merge"
        doc["publication"]["target_channel"] = "github_release"
        with self.assertRaisesRegex(rsc.SupplyChainError, "^untrusted_pr_publication$"):
            self.verify(doc)

    def test_cli_assemble_then_verify_roundtrip_and_existing_output_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "crate-0.1.0.crate"
            artifact.write_bytes(b"rust crate archive bytes")
            artifact_sha = hashlib.sha256(artifact.read_bytes()).hexdigest()

            sbom = root / "crate.spdx.json"
            sbom.write_text(json.dumps(sample_spdx()), encoding="utf-8")
            report = root / "grype.json"
            report.write_text(json.dumps(sample_grype_report()), encoding="utf-8")
            db = root / "db.json"
            db.write_text(json.dumps({"built": "2026-12-14T12:00:00Z", "valid": True}), encoding="utf-8")
            toolchain = root / "toolchain.json"
            toolchain.write_text(
                json.dumps(
                    {
                        "immutable_ref": "rust:1.86.0@sha256:" + "1" * 64,
                        "lockfile_sha256": "2" * 64,
                        "components": [{"name": "rustc", "version": "1.86.0", "digest_sha256": "3" * 64}],
                    }
                ),
                encoding="utf-8",
            )
            rollback = root / "rollback.json"
            rollback.write_text(
                json.dumps(
                    {
                        "strategy": "cargo_yank_and_patch",
                        "instructions": ["Run cargo yank --vers 0.1.0 and release 0.1.1."],
                        "yank_or_revoke_supported": True,
                    }
                ),
                encoding="utf-8",
            )
            publication = root / "publication.json"
            publication.write_text(
                json.dumps(
                    {
                        "stage_separated_from_validation": True,
                        "trigger_event": "release",
                        "explicit_authorization": True,
                        "authorizer_role": "signed_tag",
                        "target_channel": "crates_io",
                        "dry_run": True,
                        "publish_authorized": False,
                    }
                ),
                encoding="utf-8",
            )
            output = root / "assembled.json"

            assemble_args = [
                "assemble",
                "--repository", REPOSITORY,
                "--release-tag", "v0.1.0",
                "--archetype", "rust_crate",
                "--source-sha", COMMIT_SHA,
                "--source-ref", "refs/tags/v0.1.0",
                "--toolchain-json", str(toolchain),
                "--artifact", str(artifact),
                "--sbom", str(sbom),
                "--grype-report", str(report),
                "--grype-exit-code", "0",
                "--db-status", str(db),
                "--builder-id", TRUSTED_BUILDERS[0],
                "--rollback-json", str(rollback),
                "--publication-json", str(publication),
                "--action-ref", f"actions/checkout@{'a' * 40}",
                "--build-digest", artifact_sha,
                "--build-digest", artifact_sha,
                "--output", str(output),
            ]
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(rsc.main(assemble_args, now=NOW), 0)
            assembled = json.loads(out.getvalue())
            self.assertEqual(assembled["status"], "held")
            self.assertFalse(assembled["write_authorized"])

            # Existing output cannot be overwritten silently
            out_dup = io.StringIO()
            with redirect_stdout(out_dup):
                self.assertEqual(rsc.main(assemble_args, now=NOW), 2)
            self.assertEqual(json.loads(out_dup.getvalue())["reason"], "output_exists")

            # Verify assembled file via CLI
            verify_out = io.StringIO()
            with redirect_stdout(verify_out):
                self.assertEqual(
                    rsc.main(
                        [
                            "verify",
                            str(output),
                            "--sha256", assembled["contract_sha256"],
                            "--repository", REPOSITORY,
                            "--source-uri", SOURCE_URI,
                            "--source-sha", COMMIT_SHA,
                            "--trusted-builder", TRUSTED_BUILDERS[0],
                            "--not-before", NOT_BEFORE.isoformat(),
                        ],
                        now=NOW,
                    ),
                    1,
                )
            verified = json.loads(verify_out.getvalue())
            self.assertEqual(verified["archetype"], "rust_crate")
            self.assertEqual(verified["reproducibility_status"], "reproducible")
            self.assertFalse(verified["publish_authorized"])


SUPPLY_CHAIN_WORKFLOW_PATH = ROOT / ".github" / "workflows" / "supply-chain-evidence.yml"
SLSA_TEMPLATE_PATH = ROOT / "managed-files" / "templates" / "slsa-verification.yml"
ASSURANCE_SCORECARDS_DOC_PATH = ROOT / "docs" / "assurance-scorecards.md"

CANONICAL_WORKFLOW_PINS = {
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/setup-python": "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
    "anchore/sbom-action": "dfcb83b97731532d72be422cbc51ee64adb6fd56",
    "actions/attest-build-provenance": "4d101475d8b20a2381f78447822ac1eab6504dd8",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "slsa-framework/slsa-verifier/actions/installer": "ea584f4502babc6f60d9bc799dbbb13c1caa9ee6",
}


def _load_yaml_doc(path: Path) -> tuple[str, dict]:
    text = path.read_text(encoding="utf-8")
    return text, yaml.load(text, Loader=yaml.BaseLoader)


def _find_step(job: dict, name: str) -> dict:
    for step in job["steps"]:
        if step.get("name") == name:
            return step
    raise AssertionError(f"Step {name!r} not found")


def _fresh_contract_doc(**overrides) -> dict:
    now = dt.datetime.now(dt.UTC).replace(microsecond=0)
    doc = load_fixture()
    doc["dependency_audit"]["database_built_at"] = (now - dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["dependency_audit"]["database_age_hours"] = 1.0
    doc["provenance"]["trust_not_before"] = (now - dt.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["provenance"]["trust_not_after"] = (now + dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["pinned_actions_monitoring"]["dependency_freshness_checked_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["verification"]["verified_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    for key, value in overrides.items():
        doc[key] = value
    return doc


def _build_signed_dsse_envelope(
    *,
    artifact_sha256: str,
    builder_id: str,
    source_sha: str,
    signatures=None,
) -> dict:
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [
            {
                "name": "dist/example-0.1.0.tar.gz",
                "digest": {"sha256": artifact_sha256},
            }
        ],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "https://slsa-framework.github.io/github-actions-buildtypes/workflow/v1",
                "resolvedDependencies": [
                    {
                        "uri": SOURCE_URI,
                        "digest": {"gitCommit": source_sha},
                    }
                ],
            },
            "runDetails": {
                "builder": {"id": builder_id},
            },
        },
    }
    payload = base64.b64encode(json.dumps(statement).encode("utf-8")).decode("ascii")
    return {
        "payloadType": "application/vnd.in-toto+json",
        "payload": payload,
        "signatures": [{"sig": "MEUCIQDfaketestsignaturevalue=="}] if signatures is None else signatures,
    }


def _env_with_current_python(extra: dict[str, str]) -> dict[str, str]:
    py_dir = str(Path(sys.executable).parent)
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([py_dir, env.get("PATH", "")])
    env.update(extra)
    return env


class SupplyChainEvidenceWorkflowTests(unittest.TestCase):
    def test_workflow_security_permissions_concurrency_pins_and_invocation(self):
        text, doc = _load_yaml_doc(SUPPLY_CHAIN_WORKFLOW_PATH)
        self.assertEqual(set(doc["on"]), {"workflow_call"})
        self.assertNotIn("pull_request_target", doc["on"])
        self.assertEqual(doc["permissions"], {"contents": "read"})
        self.assertEqual(doc["concurrency"]["cancel-in-progress"], "false")
        self.assertNotIn("zizmor: ignore", text)
        self.assertNotIn("secrets.", text)
        non_comment_text = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        )
        self.assertNotIn("--hosted-attestation-verified", non_comment_text)
        self.assertIn("scripts/release_supply_chain.py", text)
        self.assertNotIn("actions/attest-build-provenance", text)

        inputs = doc["on"]["workflow_call"]["inputs"]
        self.assertEqual(inputs["artifact-path"]["required"], "true")
        for name in ("artifact-id", "artifact-archive-sha256", "artifact-sha256"):
            self.assertEqual(inputs[name]["required"], "true")
        self.assertEqual(inputs["retain-inventory"]["default"], "false")
        for opt_name in ("contract-path", "contract-sha256", "trusted-builder-id", "not-before", "standards-ref"):
            self.assertIn(opt_name, inputs)
            self.assertEqual(inputs[opt_name]["required"], "false")

        self.assertEqual(set(doc["jobs"]), {"verify-contract", "evidence"})
        verify_job = doc["jobs"]["verify-contract"]
        evidence_job = doc["jobs"]["evidence"]

        self.assertEqual(verify_job["permissions"], {"contents": "read"})
        self.assertEqual(verify_job["runs-on"], "ubuntu-24.04")
        self.assertIn("timeout-minutes", verify_job)
        self.assertNotIn("continue-on-error", verify_job)

        self.assertEqual(evidence_job["needs"], "verify-contract")
        self.assertEqual(
            evidence_job["permissions"],
            {"contents": "read", "actions": "read"},
        )
        self.assertEqual(evidence_job["runs-on"], "ubuntu-24.04")
        self.assertIn("timeout-minutes", evidence_job)
        self.assertNotIn("continue-on-error", evidence_job)

        self.assertEqual(evidence_job["if"], "github.event_name != 'pull_request_target'")
        central_checkouts = [
            step["with"]
            for job in (verify_job, evidence_job)
            for step in job["steps"]
            if step.get("with", {}).get("repository") == "edithatogo/repository-standards"
        ]
        self.assertEqual(len(central_checkouts), 2)
        for checkout in central_checkouts:
            self.assertEqual(checkout["ref"], "${{ job.workflow_sha }}")
            self.assertEqual(checkout["persist-credentials"], "false")

        for job_name, job in doc["jobs"].items():
            for step in job["steps"]:
                if "uses" in step:
                    action, sep, ref = step["uses"].partition("@")
                    self.assertEqual(sep, "@", f"Unpinned action in {job_name}: {step['uses']}")
                    self.assertRegex(ref, r"^[0-9a-f]{40}$")
                    self.assertIn(action, CANONICAL_WORKFLOW_PINS)
                    self.assertEqual(ref, CANONICAL_WORKFLOW_PINS[action])
                    if action == "actions/checkout":
                        self.assertEqual(step.get("with", {}).get("persist-credentials"), "false")
                        self.assertEqual(step.get("with", {}).get("submodules"), "false")
                if "run" in step:
                    self.assertNotIn("${{", step["run"], f"Template expression in run step {step.get('name')}")
                    syntax = subprocess.run(
                        ["bash", "-n"],
                        input=step["run"],
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(syntax.returncode, 0, syntax.stderr)

    def test_guard_step_validates_trigger_inputs_and_pinned_workflow_identity(self):
        _, doc = _load_yaml_doc(SUPPLY_CHAIN_WORKFLOW_PATH)
        guard_run = _find_step(doc["jobs"]["verify-contract"], "Validate trigger boundary, inputs, and central workflow identity")["run"]
        wf_sha = "b" * 40
        base_env = {
            "EVENT_NAME": "push",
            "ARTIFACT_PATH": "example-1.2.3-py3-none-any.whl",
            "ARTIFACT_ID": "101",
            "ARCHIVE_DIGEST": "d" * 64,
            "PAYLOAD_DIGEST": "e" * 64,
            "CONTRACT_PATH": "",
            "CONTRACT_SHA256": "",
            "TRUSTED_BUILDER_ID": TRUSTED_BUILDERS[0],
            "STANDARDS_REF": "",
            "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
            "WORKFLOW_FILE_PATH": ".github/workflows/supply-chain-evidence.yml",
            "WORKFLOW_SHA": wf_sha,
            "WORKFLOW_REF": f"edithatogo/repository-standards/.github/workflows/supply-chain-evidence.yml@{wf_sha}",
            "CALLER_REPOSITORY": REPOSITORY,
            "CALLER_REF": "refs/tags/v0.1.0",
            "CALLER_SHA": COMMIT_SHA,
        }

        with tempfile.TemporaryDirectory() as tmp:
            gh_out = Path(tmp) / "github_output.txt"
            env = {**os.environ, **base_env, "GITHUB_OUTPUT": str(gh_out)}
            ok_skip = subprocess.run(["bash", "-c", guard_run], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(ok_skip.returncode, 0, ok_skip.stderr)
            self.assertIn("verify_contract=false", gh_out.read_text(encoding="utf-8"))

            gh_out.write_text("", encoding="utf-8")
            contract_inputs = {
                "CONTRACT_PATH": "evidence/contract.json",
                "CONTRACT_SHA256": "c" * 64,
                "STANDARDS_REF": wf_sha,
            }
            env_contract = {**env, **contract_inputs}
            ok_verify = subprocess.run(["bash", "-c", guard_run], env=env_contract, capture_output=True, text=True, check=False)
            self.assertEqual(ok_verify.returncode, 0, ok_verify.stderr)
            out_text = gh_out.read_text(encoding="utf-8")
            self.assertIn("verify_contract=true", out_text)
            self.assertIn(f"standards_sha={wf_sha}", out_text)

            longest = {**env_contract, "TRUSTED_BUILDER_ID": "https://" + "a" * 512}
            boundary = subprocess.run(["bash", "-c", guard_run], env=longest, capture_output=True, text=True, check=False)
            self.assertEqual(boundary.returncode, 0, boundary.stderr)

            bad_cases = [
                {**contract_inputs, "TRUSTED_BUILDER_ID": "https://" + "a" * 513},
                {**contract_inputs, "TRUSTED_BUILDER_ID": "https://"},
                {**contract_inputs, "TRUSTED_BUILDER_ID": "https://a b"},
                {"EVENT_NAME": "pull_request_target"},
                {"ARTIFACT_ID": ""},
                {"ARCHIVE_DIGEST": ""},
                {"PAYLOAD_DIGEST": ""},
                {"WORKFLOW_REPOSITORY": "other/repo"},
                {"WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/supply-chain-evidence.yml@refs/heads/main"},
                {"ARTIFACT_PATH": "../outside.tar.gz"},
                {"CONTRACT_SHA256": "c" * 64},
                {"CONTRACT_PATH": "../escape.json", "CONTRACT_SHA256": "c" * 64},
                {"CONTRACT_PATH": "evidence/contract.json", "CONTRACT_SHA256": "not-a-sha"},
                {"CONTRACT_PATH": "evidence/contract.json", "CONTRACT_SHA256": "c" * 64, "STANDARDS_REF": "d" * 40},
                {
                    "CONTRACT_PATH": "evidence/contract.json",
                    "CONTRACT_SHA256": "c" * 64,
                    "WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/supply-chain-evidence.yml@refs/heads/main",
                },
                {
                    "CONTRACT_PATH": "evidence/contract.json",
                    "CONTRACT_SHA256": "c" * 64,
                    "WORKFLOW_REPOSITORY": "untrusted/repository-standards",
                },
            ]
            for overrides in bad_cases:
                bad_env = {**env, **overrides}
                proc = subprocess.run(["bash", "-c", guard_run], env=bad_env, capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 2, f"Expected rc=2 for {overrides}, got {proc.returncode}")

    def test_offline_contract_verification_step_positive_and_negative_controls(self):
        _, doc = _load_yaml_doc(SUPPLY_CHAIN_WORKFLOW_PATH)
        verify_run = _find_step(
            doc["jobs"]["verify-contract"],
            "Verify F05 release supply-chain contract (offline fail-closed)",
        )["run"]

        def run_step(contract_doc: dict, *, sha_override=None, event_name="push", use_symlink=False, payload_override=None):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                caller_dir = root / "caller" / "evidence"
                caller_dir.mkdir(parents=True)
                (root / "standards").symlink_to(ROOT)
                runner_temp = root / "runner_temp"
                runner_temp.mkdir()

                raw = json.dumps(contract_doc, indent=2).encode("utf-8")
                real_contract = caller_dir / "real-contract.json"
                real_contract.write_bytes(raw)
                if use_symlink:
                    target = caller_dir / "contract.json"
                    target.symlink_to(real_contract)
                    rel_path = "evidence/contract.json"
                else:
                    rel_path = "evidence/real-contract.json"

                digest = hashlib.sha256(raw).hexdigest() if sha_override is None else sha_override
                env = _env_with_current_python(
                    {
                        "CONTRACT_PATH": rel_path,
                        "CONTRACT_SHA256": digest,
                        "ARTIFACT_PATH": contract_doc["artifacts"][0]["name"],
                        "PAYLOAD_DIGEST": payload_override or contract_doc["artifacts"][0]["sha256"],
                        "GITHUB_OUTPUT": str(runner_temp / "github-output"),
                        "EXPECTED_REPOSITORY": REPOSITORY,
                        "EXPECTED_SOURCE_SHA": COMMIT_SHA,
                        "TRUSTED_BUILDER_ID": TRUSTED_BUILDERS[0],
                        "NOT_BEFORE": (dt.datetime.now(dt.UTC) - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "EVENT_NAME": event_name,
                        "RUNNER_TEMP": str(runner_temp),
                    }
                )
                proc = subprocess.run(
                    ["bash", "-c", verify_run],
                    cwd=root,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                receipt_path = runner_temp / "f05-contract-verification.json"
                receipt = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.is_file() else None
                return proc, receipt

        # Positive control: coherent offline contract passes offline check while staying held / non-publishing.
        proc, receipt = run_step(_fresh_contract_doc())
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt["mode"], "offline_contract_only")
        self.assertEqual(receipt["status"], "held")
        self.assertFalse(receipt["hosted_attestation_verified"])
        self.assertFalse(receipt["publish_authorized"])
        self.assertFalse(receipt["write_authorized"])
        self.assertEqual(receipt["slsa_level_claim"], "none")
        self.assertTrue(receipt["all_actions_sha_pinned"])
        self.assertTrue(receipt["hosted_gates_open"])
        self.assertEqual(receipt["expected_build_sha256"], _fresh_contract_doc()["artifacts"][0]["sha256"])
        self.assertEqual(receipt["expected_build_size"], _fresh_contract_doc()["artifacts"][0]["size_bytes"])

        # A valid held contract is not evidence for a different build subject.
        mismatch, mismatch_receipt = run_step(_fresh_contract_doc(), payload_override="9" * 64)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIsNone(mismatch_receipt)

        # Negative control 1: tampered contract digest fails closed.
        proc_bad_sha, receipt_bad_sha = run_step(_fresh_contract_doc(), sha_override="0" * 64)
        self.assertNotEqual(proc_bad_sha.returncode, 0)
        self.assertIsNone(receipt_bad_sha)

        # Negative control 2: untrusted PR publication fails closed.
        pr_pub = _fresh_contract_doc()
        pr_pub["publication"]["trigger_event"] = "pull_request"
        pr_pub["publication"]["publish_authorized"] = True
        pr_pub["publication"]["dry_run"] = False
        pr_pub["publication"]["target_channel"] = "github_release"
        proc_pr_pub, receipt_pr_pub = run_step(pr_pub)
        self.assertNotEqual(proc_pr_pub.returncode, 0)
        self.assertIsNone(receipt_pr_pub)

        # Negative control 3: fabricated SLSA level claim without hosted attestation fails closed.
        slsa_claim = _fresh_contract_doc()
        slsa_claim["provenance"]["slsa_level_claim"] = "SLSA_BUILD_L3"
        proc_slsa, receipt_slsa = run_step(slsa_claim)
        self.assertNotEqual(proc_slsa.returncode, 0)
        self.assertIsNone(receipt_slsa)

        # Negative control 4: unsigned provenance fails closed.
        unsigned_doc = _fresh_contract_doc()
        unsigned_doc["provenance"]["signing_status"] = "unsigned"
        proc_unsigned, receipt_unsigned = run_step(unsigned_doc)
        self.assertNotEqual(proc_unsigned.returncode, 0)
        self.assertIsNone(receipt_unsigned)

        # Negative control 5: unpinned action fails closed.
        unpinned = _fresh_contract_doc()
        unpinned["pinned_actions_monitoring"]["all_actions_sha_pinned"] = False
        unpinned["pinned_actions_monitoring"]["unpinned_references"] = ["actions/checkout@v7"]
        proc_unpinned, _ = run_step(unpinned)
        self.assertNotEqual(proc_unpinned.returncode, 0)

        # Negative control 6: blocked vulnerability audit fails closed.
        blocked_audit = _fresh_contract_doc()
        blocked_audit["dependency_audit"]["outcome"] = "blocked"
        blocked_audit["dependency_audit"]["blocking_matches"] = 1
        blocked_audit["dependency_audit"]["total_matches"] = 1
        proc_blocked, _ = run_step(blocked_audit)
        self.assertNotEqual(proc_blocked.returncode, 0)

        # Negative control 7: symlinked contract path and pull_request_target event fail closed.
        proc_symlink, _ = run_step(_fresh_contract_doc(), use_symlink=True)
        self.assertNotEqual(proc_symlink.returncode, 0)
        proc_prt, _ = run_step(_fresh_contract_doc(), event_name="pull_request_target")
        self.assertNotEqual(proc_prt.returncode, 0)

    def test_assurance_scorecards_documents_wired_f05_claim_boundary(self):
        doc_text = ASSURANCE_SCORECARDS_DOC_PATH.read_text(encoding="utf-8")
        self.assertIn(".github/workflows/supply-chain-evidence.yml", doc_text)
        self.assertIn("managed-files/templates/slsa-verification.yml", doc_text)
        self.assertIn("scripts/release_supply_chain.py", doc_text)
        self.assertIn("offline_contract_only", doc_text)
        self.assertIn("hosted_attestation_verified", doc_text)


class SlsaVerificationTemplateTests(unittest.TestCase):
    def test_template_security_permissions_pins_and_separation(self):
        text, doc = _load_yaml_doc(SLSA_TEMPLATE_PATH)
        self.assertEqual(set(doc["on"]), {"workflow_call"})
        self.assertNotIn("pull_request_target", doc["on"])
        self.assertEqual(doc["permissions"], {"contents": "read"})
        self.assertEqual(doc["concurrency"]["cancel-in-progress"], "false")
        self.assertNotIn("zizmor: ignore", text)
        self.assertNotIn("secrets.", text)
        self.assertIn("slsa-verifier", text)

        inputs = doc["on"]["workflow_call"]["inputs"]
        for req_name in ("artifact", "artifact-sha256", "provenance", "source-uri", "source-sha"):
            self.assertIn(req_name, inputs)
            self.assertEqual(inputs[req_name]["required"], "true")
        for opt_name in ("builder-id", "source-tag", "contract-path"):
            self.assertIn(opt_name, inputs)
            self.assertEqual(inputs[opt_name]["required"], "false")

        self.assertEqual(set(doc["jobs"]), {"verify"})
        verify_job = doc["jobs"]["verify"]
        self.assertEqual(verify_job["permissions"], {"contents": "read"})
        self.assertEqual(verify_job["runs-on"], "ubuntu-24.04")
        self.assertIn("timeout-minutes", verify_job)
        self.assertNotIn("continue-on-error", verify_job)

        for step in verify_job["steps"]:
            if "uses" in step:
                action, sep, ref = step["uses"].partition("@")
                self.assertEqual(sep, "@", f"Unpinned action in slsa template: {step['uses']}")
                self.assertRegex(ref, r"^[0-9a-f]{40}$")
                self.assertIn(action, CANONICAL_WORKFLOW_PINS)
                self.assertEqual(ref, CANONICAL_WORKFLOW_PINS[action])
                if action == "actions/checkout":
                    self.assertEqual(step.get("with", {}).get("persist-credentials"), "false")
                    self.assertEqual(step.get("with", {}).get("submodules"), "false")
            if "run" in step:
                self.assertNotIn("${{", step["run"], f"Template expression in run step {step.get('name')}")
                syntax = subprocess.run(
                    ["bash", "-n"],
                    input=step["run"],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(syntax.returncode, 0, syntax.stderr)

    def test_preverify_step_positive_and_negative_controls(self):
        _, doc = _load_yaml_doc(SLSA_TEMPLATE_PATH)
        preverify_run = _find_step(
            doc["jobs"]["verify"],
            "Pre-verify artifact digest, source SHA, builder ID, and signed provenance envelope",
        )["run"]

        def run_preverify(
            *,
            artifact_bytes=b"deterministic-release-artifact",
            artifact_sha_override=None,
            source_uri=SOURCE_URI,
            source_sha=COMMIT_SHA,
            builder_id=TRUSTED_BUILDERS[0],
            envelope_override=None,
            contract_doc=None,
            event_name="workflow_call",
            symlink_provenance=False,
        ):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                dist = root / "dist"
                dist.mkdir()
                artifact = dist / "release.tar.gz"
                artifact.write_bytes(artifact_bytes)
                actual_sha = hashlib.sha256(artifact_bytes).hexdigest()
                expected_sha = actual_sha if artifact_sha_override is None else artifact_sha_override

                envelope = (
                    _build_signed_dsse_envelope(
                        artifact_sha256=actual_sha,
                        builder_id=builder_id,
                        source_sha=source_sha,
                    )
                    if envelope_override is None
                    else envelope_override
                )
                real_prov = dist / "real.intoto.jsonl"
                real_prov.write_text(json.dumps(envelope), encoding="utf-8")
                if symlink_provenance:
                    prov_target = dist / "release.intoto.jsonl"
                    prov_target.symlink_to(real_prov)
                    prov_rel = "dist/release.intoto.jsonl"
                else:
                    prov_rel = "dist/real.intoto.jsonl"

                contract_rel = ""
                if contract_doc is not None:
                    contract_path = dist / "contract.json"
                    contract_path.write_text(json.dumps(contract_doc), encoding="utf-8")
                    contract_rel = "dist/contract.json"

                env = _env_with_current_python(
                    {
                        "EVENT_NAME": event_name,
                        "ARTIFACT_PATH": "dist/release.tar.gz",
                        "ARTIFACT_SHA256": expected_sha,
                        "PROVENANCE_PATH": prov_rel,
                        "SOURCE_URI": source_uri,
                        "SOURCE_SHA": source_sha,
                        "SOURCE_TAG": "v0.1.0",
                        "BUILDER_ID": builder_id,
                        "CONTRACT_PATH": contract_rel,
                    }
                )
                return subprocess.run(
                    ["bash", "-c", preverify_run],
                    cwd=root,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )

        # Positive control without contract.
        ok = run_preverify()
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

        # Positive control with aligned F05 v1 contract.
        art_bytes = b"contract-bound-release-artifact"
        art_sha = hashlib.sha256(art_bytes).hexdigest()
        aligned_contract = _fresh_contract_doc()
        aligned_contract["artifacts"][0]["sha256"] = art_sha
        aligned_contract["provenance"]["subject_digests"][0]["sha256"] = art_sha
        ok_contract = run_preverify(artifact_bytes=art_bytes, contract_doc=aligned_contract)
        self.assertEqual(ok_contract.returncode, 0, ok_contract.stdout + ok_contract.stderr)

        # Negative control 1: tampered artifact bytes / digest mismatch.
        bad_digest = run_preverify(artifact_sha_override="f" * 64)
        self.assertNotEqual(bad_digest.returncode, 0)
        self.assertIn("artifact_digest_mismatch", bad_digest.stderr)

        # Negative control 2: unsigned provenance envelope (empty signatures).
        unsigned_env = _build_signed_dsse_envelope(
            artifact_sha256=hashlib.sha256(b"deterministic-release-artifact").hexdigest(),
            builder_id=TRUSTED_BUILDERS[0],
            source_sha=COMMIT_SHA,
            signatures=[],
        )
        bad_unsigned = run_preverify(envelope_override=unsigned_env)
        self.assertNotEqual(bad_unsigned.returncode, 0)
        self.assertIn("unsigned_provenance_envelope", bad_unsigned.stderr)

        # Negative control 3: blank signature string.
        blank_sig_env = _build_signed_dsse_envelope(
            artifact_sha256=hashlib.sha256(b"deterministic-release-artifact").hexdigest(),
            builder_id=TRUSTED_BUILDERS[0],
            source_sha=COMMIT_SHA,
            signatures=[{"sig": "   "}],
        )
        bad_blank_sig = run_preverify(envelope_override=blank_sig_env)
        self.assertNotEqual(bad_blank_sig.returncode, 0)
        self.assertIn("unsigned_provenance_envelope", bad_blank_sig.stderr)

        # Negative control 4: provenance subject digest mismatch (tampered payload).
        tampered_subj_env = _build_signed_dsse_envelope(
            artifact_sha256="1" * 64,
            builder_id=TRUSTED_BUILDERS[0],
            source_sha=COMMIT_SHA,
        )
        bad_subj = run_preverify(envelope_override=tampered_subj_env)
        self.assertNotEqual(bad_subj.returncode, 0)
        self.assertIn("provenance_subject_digest_mismatch", bad_subj.stderr)

        # Negative control 5: untrusted builder ID in provenance.
        wrong_builder_env = _build_signed_dsse_envelope(
            artifact_sha256=hashlib.sha256(b"deterministic-release-artifact").hexdigest(),
            builder_id="https://evil.example/untrusted-builder",
            source_sha=COMMIT_SHA,
        )
        bad_builder = run_preverify(envelope_override=wrong_builder_env)
        self.assertNotEqual(bad_builder.returncode, 0)
        self.assertIn("provenance_builder_id_mismatch", bad_builder.stderr)

        # Negative control 6: source commit SHA mismatch in provenance.
        wrong_sha_env = _build_signed_dsse_envelope(
            artifact_sha256=hashlib.sha256(b"deterministic-release-artifact").hexdigest(),
            builder_id=TRUSTED_BUILDERS[0],
            source_sha="b" * 40,
        )
        bad_sha = run_preverify(envelope_override=wrong_sha_env)
        self.assertNotEqual(bad_sha.returncode, 0)
        self.assertIn("provenance_source_sha_mismatch", bad_sha.stderr)

        # Negative control 7: all-zero commit SHA rejected.
        zero_sha = run_preverify(source_sha="0" * 40)
        self.assertNotEqual(zero_sha.returncode, 0)
        self.assertIn("invalid_source_sha", zero_sha.stderr)

        # Negative control 8: contract signing_status=unsigned or publication not separated.
        bad_contract_unsigned = copy.deepcopy(aligned_contract)
        bad_contract_unsigned["provenance"]["signing_status"] = "unsigned"
        res_cu = run_preverify(artifact_bytes=art_bytes, contract_doc=bad_contract_unsigned)
        self.assertNotEqual(res_cu.returncode, 0)
        self.assertIn("contract_provenance_status_rejected", res_cu.stderr)

        bad_contract_pub = copy.deepcopy(aligned_contract)
        bad_contract_pub["publication"]["stage_separated_from_validation"] = False
        res_cp = run_preverify(artifact_bytes=art_bytes, contract_doc=bad_contract_pub)
        self.assertNotEqual(res_cp.returncode, 0)
        self.assertIn("contract_publication_not_separated", res_cp.stderr)

        # Negative control 9: symlinked provenance and pull_request_target event.
        res_sym = run_preverify(symlink_provenance=True)
        self.assertNotEqual(res_sym.returncode, 0)
        self.assertIn("symlink_provenance_rejected", res_sym.stderr)
        res_prt = run_preverify(event_name="pull_request_target")
        self.assertNotEqual(res_prt.returncode, 0)
        self.assertIn("untrusted_pull_request_target", res_prt.stderr)

        # Multi-material / resolvedDependencies source-URI + commit binding controls (PR #520 review):
        default_art_sha = hashlib.sha256(b"deterministic-release-artifact").hexdigest()

        def wrap_statement(predicate_type: str, predicate: dict) -> dict:
            stmt = {
                "_type": "https://in-toto.io/Statement/v1",
                "subject": [{"name": "dist/release.tar.gz", "digest": {"sha256": default_art_sha}}],
                "predicateType": predicate_type,
                "predicate": predicate,
            }
            return {
                "payloadType": "application/vnd.in-toto+json",
                "payload": base64.b64encode(json.dumps(stmt).encode("utf-8")).decode("ascii"),
                "signatures": [{"sig": "MEUCIQDfaketestsignaturevalue=="}],
            }

        # Positive multi-dependency SLSA v1.0: authoritative source-uri carries expected source-sha alongside other deps.
        multi_dep_ok = wrap_statement(
            "https://slsa.dev/provenance/v1",
            {
                "buildDefinition": {
                    "buildType": "https://slsa-framework.github.io/github-actions-buildtypes/workflow/v1",
                    "resolvedDependencies": [
                        {
                            "uri": f"git+{SOURCE_URI}.git@refs/tags/v0.1.0",
                            "digest": {"gitCommit": COMMIT_SHA},
                        },
                        {
                            "uri": "git+https://github.com/other/dependency@refs/tags/v2.0.0",
                            "digest": {"gitCommit": "d" * 40},
                        },
                    ],
                },
                "runDetails": {"builder": {"id": TRUSTED_BUILDERS[0]}},
            },
        )
        res_multi_ok = run_preverify(envelope_override=multi_dep_ok)
        self.assertEqual(res_multi_ok.returncode, 0, res_multi_ok.stdout + res_multi_ok.stderr)

        # Positive multi-material SLSA v0.2: configSource and matching material carry expected source-sha alongside other materials.
        v02_ok = wrap_statement(
            "https://slsa.dev/provenance/v0.2",
            {
                "builder": {"id": TRUSTED_BUILDERS[0]},
                "invocation": {
                    "configSource": {
                        "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                        "digest": {"sha1": COMMIT_SHA},
                        "entryPoint": ".github/workflows/release.yml",
                    }
                },
                "materials": [
                    {
                        "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                        "digest": {"sha1": COMMIT_SHA},
                    },
                    {
                        "uri": "git+https://github.com/other/tool@refs/tags/v1.0.0",
                        "digest": {"sha1": "e" * 40},
                    },
                ],
            },
        )
        res_v02_ok = run_preverify(envelope_override=v02_ok)
        self.assertEqual(res_v02_ok.returncode, 0, res_v02_ok.stdout + res_v02_ok.stderr)

        # Adversarial negative control A (SLSA v1.0): unrelated dependency carries expected source-sha
        # while authoritative source-uri entry carries a DIFFERENT commit SHA -> MUST fail closed.
        multi_dep_spoof = wrap_statement(
            "https://slsa.dev/provenance/v1",
            {
                "buildDefinition": {
                    "buildType": "https://slsa-framework.github.io/github-actions-buildtypes/workflow/v1",
                    "resolvedDependencies": [
                        {
                            "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                            "digest": {"gitCommit": "b" * 40},
                        },
                        {
                            "uri": "git+https://github.com/other/dependency@refs/tags/v1.0.0",
                            "digest": {"gitCommit": COMMIT_SHA},
                        },
                    ],
                },
                "runDetails": {"builder": {"id": TRUSTED_BUILDERS[0]}},
            },
        )
        res_spoof_v1 = run_preverify(envelope_override=multi_dep_spoof)
        self.assertNotEqual(res_spoof_v1.returncode, 0)
        self.assertIn("provenance_source_sha_mismatch", res_spoof_v1.stderr)

        # Adversarial negative control B (SLSA v0.2): unrelated material carries expected source-sha
        # while configSource and source-uri material carry a DIFFERENT commit SHA -> MUST fail closed.
        v02_spoof = wrap_statement(
            "https://slsa.dev/provenance/v0.2",
            {
                "builder": {"id": TRUSTED_BUILDERS[0]},
                "invocation": {
                    "configSource": {
                        "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                        "digest": {"sha1": "b" * 40},
                    }
                },
                "materials": [
                    {
                        "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                        "digest": {"sha1": "b" * 40},
                    },
                    {
                        "uri": "git+https://github.com/other/dependency@refs/tags/v1.0.0",
                        "digest": {"sha1": COMMIT_SHA},
                    },
                ],
            },
        )
        res_spoof_v02 = run_preverify(envelope_override=v02_spoof)
        self.assertNotEqual(res_spoof_v02.returncode, 0)
        self.assertIn("provenance_source_sha_mismatch", res_spoof_v02.stderr)

        # Adversarial negative control C: source-uri entry absent; only unrelated repo carries source-sha -> MUST fail closed.
        missing_source_uri_env = wrap_statement(
            "https://slsa.dev/provenance/v1",
            {
                "buildDefinition": {
                    "resolvedDependencies": [
                        {
                            "uri": f"git+{SOURCE_URI}-fork@refs/tags/v0.1.0",
                            "digest": {"gitCommit": COMMIT_SHA},
                        }
                    ]
                },
                "runDetails": {"builder": {"id": TRUSTED_BUILDERS[0]}},
            },
        )
        res_missing_uri = run_preverify(envelope_override=missing_source_uri_env)
        self.assertNotEqual(res_missing_uri.returncode, 0)
        self.assertIn("provenance_source_uri_missing", res_missing_uri.stderr)

        # Adversarial negative control D: conflicting duplicate source-uri entries (one matching, one mismatched) -> MUST fail closed.
        conflicting_source_env = wrap_statement(
            "https://slsa.dev/provenance/v1",
            {
                "buildDefinition": {
                    "resolvedDependencies": [
                        {
                            "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                            "digest": {"gitCommit": COMMIT_SHA},
                        },
                        {
                            "uri": f"{SOURCE_URI}.git",
                            "digest": {"gitCommit": "c" * 40},
                        },
                    ]
                },
                "runDetails": {"builder": {"id": TRUSTED_BUILDERS[0]}},
            },
        )
        res_conflict = run_preverify(envelope_override=conflicting_source_env)
        self.assertNotEqual(res_conflict.returncode, 0)
        self.assertIn("provenance_source_sha_mismatch", res_conflict.stderr)

        # Adversarial negative control E: SLSA v0.2 configSource points to a different repository -> MUST fail closed.
        bad_cfg_uri = wrap_statement(
            "https://slsa.dev/provenance/v0.2",
            {
                "builder": {"id": TRUSTED_BUILDERS[0]},
                "invocation": {
                    "configSource": {
                        "uri": "git+https://github.com/evil/repo@refs/tags/v0.1.0",
                        "digest": {"sha1": COMMIT_SHA},
                    }
                },
                "materials": [
                    {
                        "uri": f"git+{SOURCE_URI}@refs/tags/v0.1.0",
                        "digest": {"sha1": COMMIT_SHA},
                    }
                ],
            },
        )
        res_bad_cfg = run_preverify(envelope_override=bad_cfg_uri)
        self.assertNotEqual(res_bad_cfg.returncode, 0)
        self.assertIn("provenance_config_source_uri_mismatch", res_bad_cfg.stderr)

    def test_slsa_verifier_step_uses_env_bound_args_and_fails_closed(self):
        _, doc = _load_yaml_doc(SLSA_TEMPLATE_PATH)
        verify_run = _find_step(doc["jobs"]["verify"], "Verify SLSA provenance cryptographically")["run"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            log_file = root / "argv.json"
            stub = bin_dir / "slsa-verifier"
            stub.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, sys\n"
                "with open(os.environ['STUB_LOG'], 'w', encoding='utf-8') as fh:\n"
                "    json.dump(sys.argv[1:], fh)\n"
                "raise SystemExit(int(os.environ.get('STUB_RC', '0')))\n",
                encoding="utf-8",
            )
            stub.chmod(0o755)

            env = _env_with_current_python(
                {
                    "PATH": os.pathsep.join([str(bin_dir), os.environ.get("PATH", "")]),
                    "STUB_LOG": str(log_file),
                    "STUB_RC": "0",
                    "ARTIFACT_PATH": "dist/app$(echo pwn).tar.gz",
                    "PROVENANCE_PATH": "dist/app.intoto.jsonl",
                    "SOURCE_URI": SOURCE_URI,
                    "SOURCE_TAG": "v0.1.0",
                    "BUILDER_ID": TRUSTED_BUILDERS[0],
                }
            )
            ok = subprocess.run(["bash", "-c", verify_run], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            argv = json.loads(log_file.read_text(encoding="utf-8"))
            self.assertEqual(
                argv,
                [
                    "verify-artifact",
                    "dist/app$(echo pwn).tar.gz",
                    "--provenance-path",
                    "dist/app.intoto.jsonl",
                    "--source-uri",
                    SOURCE_URI,
                    "--builder-id",
                    TRUSTED_BUILDERS[0],
                    "--source-tag",
                    "v0.1.0",
                ],
            )

            # Negative control: non-zero slsa-verifier exit fails closed.
            fail = subprocess.run(
                ["bash", "-c", verify_run],
                env={**env, "STUB_RC": "1"},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(fail.returncode, 1)


class HardeningRegressionTests(unittest.TestCase):
    def test_cli_verify_and_read_reject_symlink_hardlink_fifo_parent_symlink_and_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = load_fixture()
            raw = json.dumps(doc).encode("utf-8")
            digest = hashlib.sha256(raw).hexdigest()
            real = root / "contract.json"
            real.write_bytes(raw)

            def cli_verify(target: Path) -> tuple[int, dict]:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = rsc.main(
                        [
                            "verify",
                            str(target),
                            "--sha256",
                            digest,
                            "--repository",
                            REPOSITORY,
                            "--source-uri",
                            SOURCE_URI,
                            "--source-sha",
                            COMMIT_SHA,
                            "--trusted-builder",
                            TRUSTED_BUILDERS[0],
                            "--not-before",
                            "2026-12-14T00:00:00Z",
                        ],
                        now=NOW,
                    )
                return rc, json.loads(buf.getvalue())

            # Leaf symlink rejected.
            sym = root / "contract-link.json"
            sym.symlink_to(real)
            rc, res = cli_verify(sym)
            self.assertEqual(rc, 2)
            self.assertEqual(res["reason"], "contract_unavailable")

            # Hardlink rejected.
            hl = root / "contract-hardlink.json"
            os.link(real, hl)
            try:
                rc, res = cli_verify(hl)
                self.assertEqual(rc, 2)
                self.assertEqual(res["reason"], "contract_unavailable")
            finally:
                hl.unlink()

            # Parent symlink rejected.
            real_dir = root / "real-dir"
            real_dir.mkdir()
            (real_dir / "contract.json").write_bytes(raw)
            sym_dir = root / "sym-dir"
            sym_dir.symlink_to(real_dir, target_is_directory=True)
            rc, res = cli_verify(sym_dir / "contract.json")
            self.assertEqual(rc, 2)
            self.assertEqual(res["reason"], "contract_unavailable")

            # FIFO rejected without blocking.
            fifo = root / "contract.fifo"
            os.mkfifo(fifo)
            rc, res = cli_verify(fifo)
            self.assertEqual(rc, 2)
            self.assertEqual(res["reason"], "contract_unavailable")

            # Oversize file rejected before unbounded load.
            big = root / "big.json"
            big.write_bytes(b" " * (rsc.MAX_BYTES + 1))
            rc, res = cli_verify(big)
            self.assertEqual(rc, 2)
            self.assertEqual(res["reason"], "contract_size")

            # assemble --output refuses symlinked parent directory.
            out_dir = root / "out-real"
            out_dir.mkdir()
            out_sym = root / "out-sym"
            out_sym.symlink_to(out_dir, target_is_directory=True)
            with self.assertRaisesRegex(rsc.SupplyChainError, "^output_unsafe$"):
                rsc._write_new_regular_nofollow(out_sym / "out.json", b"{}\n")
            self.assertFalse((out_dir / "out.json").exists())

            # _write_new_regular_nofollow refuses overwriting existing file.
            existing = out_dir / "existing.json"
            existing.write_bytes(b"keep")
            with self.assertRaisesRegex(rsc.SupplyChainError, "^output_exists$"):
                rsc._write_new_regular_nofollow(existing, b"new")
            self.assertEqual(existing.read_bytes(), b"keep")

    def test_action_pins_audit_repro_and_input_validation_hardening(self):
        # L1: zero SHA and dot/empty segments rejected.
        for bad_ref in (
            "owner/repo@" + "0" * 40,
            "owner/../repo@" + "a" * 40,
            "owner/./repo@" + "a" * 40,
            "./.",
            "./foo//bar",
            "./foo/",
        ):
            with self.subTest(bad_ref=bad_ref):
                res = rsc.check_pinned_action_references([bad_ref])
                self.assertFalse(res["all_actions_sha_pinned"])
                self.assertEqual(res["unpinned_references"], [bad_ref])

        # L2: database_age_hours mismatch and 7-digit fractional timestamps rejected.
        bad_age = load_fixture()
        bad_age["dependency_audit"]["database_age_hours"] = 0.0
        raw_age = json.dumps(bad_age).encode("utf-8")
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_vulnerability_db$"):
            rsc.verify_release_contract(
                raw_age,
                expected_digest=hashlib.sha256(raw_age).hexdigest(),
                expected_repository=REPOSITORY,
                expected_source_uri=SOURCE_URI,
                expected_source_sha=COMMIT_SHA,
                trusted_builder_ids=TRUSTED_BUILDERS,
                not_before=NOT_BEFORE,
                now=NOW,
            )

        bad_ts = load_fixture()
        bad_ts["dependency_audit"]["database_built_at"] = "2026-12-14T12:00:00.0000001Z"
        raw_ts = json.dumps(bad_ts).encode("utf-8")
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_timestamp$"):
            rsc.verify_release_contract(
                raw_ts,
                expected_digest=hashlib.sha256(raw_ts).hexdigest(),
                expected_repository=REPOSITORY,
                expected_source_uri=SOURCE_URI,
                expected_source_sha=COMMIT_SHA,
                trusted_builder_ids=TRUSTED_BUILDERS,
                not_before=NOT_BEFORE,
                now=NOW,
            )

        # L3: non-list known_nondeterminism and divergent not_compared digests rejected.
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_reproducibility_evidence$"):
            rsc.compare_reproducible_builds(["a" * 64, "b" * 64], "oops")  # type: ignore[arg-type]

        bad_repro = load_fixture()
        bad_repro["reproducibility"] = {
            "status": "not_compared",
            "build_digests": ["1" * 64, "2" * 64],
            "known_nondeterminism": [],
        }
        raw_repro = json.dumps(bad_repro).encode("utf-8")
        with self.assertRaisesRegex(rsc.SupplyChainError, "^undocumented_build_nondeterminism$"):
            rsc.verify_release_contract(
                raw_repro,
                expected_digest=hashlib.sha256(raw_repro).hexdigest(),
                expected_repository=REPOSITORY,
                expected_source_uri=SOURCE_URI,
                expected_source_sha=COMMIT_SHA,
                trusted_builder_ids=TRUSTED_BUILDERS,
                not_before=NOT_BEFORE,
                now=NOW,
            )

        # L5: expected_source_uri must match expected_repository; non-dict publication and naive now rejected.
        valid_raw = json.dumps(load_fixture()).encode("utf-8")
        with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_trusted_context$"):
            rsc.verify_release_contract(
                valid_raw,
                expected_digest=hashlib.sha256(valid_raw).hexdigest(),
                expected_repository=REPOSITORY,
                expected_source_uri="https://github.com/other/repo",
                expected_source_sha=COMMIT_SHA,
                trusted_builder_ids=TRUSTED_BUILDERS,
                not_before=NOT_BEFORE,
                now=NOW,
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            art = root / "app.whl"
            art.write_bytes(b"payload")
            sbom = root / "sbom.json"
            sbom.write_text(json.dumps(sample_spdx()), encoding="utf-8")
            rep = root / "grype.json"
            rep.write_text(json.dumps(sample_grype_report()), encoding="utf-8")
            db = root / "db.json"
            db.write_text(json.dumps({"built": "2026-12-14T23:00:00Z", "valid": True}), encoding="utf-8")
            base_kwargs = {
                "repository": REPOSITORY,
                "release_tag": "v1.0.0",
                "archetype": "python_wheel",
                "source_sha": COMMIT_SHA,
                "source_ref": "refs/tags/v1.0.0",
                "toolchain": load_fixture()["toolchain"],
                "artifact_paths": [art],
                "sbom_path": sbom,
                "grype_report_path": rep,
                "grype_exit_code": 0,
                "db_status_path": db,
                "severity_cutoff": "critical",
                "mode": "enforce",
                "builder_id": TRUSTED_BUILDERS[0],
                "rollback": load_fixture()["rollback"],
                "action_refs": ["actions/checkout@" + "a" * 40],
                "publication": load_fixture()["publication"],
                "now": NOW,
            }
            with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_publication_metadata$"):
                rsc.assemble_release_evidence(**{**base_kwargs, "publication": "abc"})  # type: ignore[arg-type]
            with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_freshness_policy$"):
                rsc.assemble_release_evidence(**{**base_kwargs, "now": dt.datetime(2026, 12, 15, 1, 0, 0)})
            with self.assertRaisesRegex(rsc.SupplyChainError, "^invalid_reproducibility_evidence$"):
                rsc.assemble_release_evidence(**{**base_kwargs, "build_digests": ["9" * 64, "9" * 64]})

    def test_slsa_template_and_evidence_workflow_hardening(self):
        # M3 & M4: slsa-verification.yml rejects hardlinks, bad dsseEnvelope, bad predicateType, and weak contracts.
        wf = yaml.safe_load(SLSA_TEMPLATE_PATH.read_text(encoding="utf-8"))
        preverify_run = _find_step(
            wf["jobs"]["verify"],
            "Pre-verify artifact digest, source SHA, builder ID, and signed provenance envelope",
        )["run"]
        art_bytes = b"hardened-release-artifact"
        art_sha = hashlib.sha256(art_bytes).hexdigest()

        def run_case(
            *,
            contract_doc: dict | None = None,
            contract_sha: str = "",
            envelope_doc: dict | None = None,
            hardlink_artifact: bool = False,
        ) -> subprocess.CompletedProcess[str]:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                dist = root / "dist"
                dist.mkdir()
                art = dist / "release.tar.gz"
                if hardlink_artifact:
                    outside = root / "outside.bin"
                    outside.write_bytes(art_bytes)
                    os.link(outside, art)
                else:
                    art.write_bytes(art_bytes)
                env_payload = (
                    _build_signed_dsse_envelope(
                        artifact_sha256=art_sha,
                        builder_id=TRUSTED_BUILDERS[0],
                        source_sha=COMMIT_SHA,
                    )
                    if envelope_doc is None
                    else envelope_doc
                )
                (dist / "prov.intoto.jsonl").write_text(json.dumps(env_payload), encoding="utf-8")
                contract_rel = ""
                if contract_doc is not None:
                    (dist / "contract.json").write_text(json.dumps(contract_doc), encoding="utf-8")
                    contract_rel = "dist/contract.json"
                env = _env_with_current_python(
                    {
                        "EVENT_NAME": "workflow_dispatch",
                        "ARTIFACT_PATH": "dist/release.tar.gz",
                        "ARTIFACT_SHA256": art_sha,
                        "PROVENANCE_PATH": "dist/prov.intoto.jsonl",
                        "SOURCE_URI": SOURCE_URI,
                        "SOURCE_SHA": COMMIT_SHA,
                        "SOURCE_TAG": "v0.1.0",
                        "BUILDER_ID": TRUSTED_BUILDERS[0],
                        "CONTRACT_PATH": contract_rel,
                        "CONTRACT_SHA256": contract_sha,
                    }
                )
                return subprocess.run(
                    ["bash", "-c", preverify_run],
                    cwd=root,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )

        # Hardlink rejected.
        hl_res = run_case(hardlink_artifact=True)
        self.assertNotEqual(hl_res.returncode, 0)
        self.assertIn("unsafe_artifact_file", hl_res.stderr)

        # Non-dict dsseEnvelope rejected.
        bad_env = run_case(envelope_doc={"dsseEnvelope": "not-a-dict", "signatures": [{"sig": "abc"}]})
        self.assertNotEqual(bad_env.returncode, 0)
        self.assertIn("invalid_provenance_envelope", bad_env.stderr)

        # Bogus predicateType rejected.
        bad_stmt = {
            "_type": "https://in-toto.io/Statement/v1",
            "subject": [{"name": "dist/release.tar.gz", "digest": {"sha256": art_sha}}],
            "predicateType": "https://evil.example/not-slsa",
            "predicate": {"runDetails": {"builder": {"id": TRUSTED_BUILDERS[0]}}},
        }
        bad_pred = run_case(
            envelope_doc={
                "payloadType": "application/vnd.in-toto+json",
                "payload": base64.b64encode(json.dumps(bad_stmt).encode("utf-8")).decode("ascii"),
                "signatures": [{"sig": "MEUCIQDfaketestsignaturevalue=="}],
            }
        )
        self.assertNotEqual(bad_pred.returncode, 0)
        self.assertIn("invalid_provenance_predicate_type", bad_pred.stderr)

        def base_contract() -> dict:
            c = _fresh_contract_doc()
            c["artifacts"][0]["sha256"] = art_sha
            c["provenance"]["subject_digests"][0]["sha256"] = art_sha
            return c

        # Weak/spoofed contract fields rejected.
        mutations = [
            (lambda c: c.__setitem__("schema_version", True), "contract_schema_version_mismatch"),
            (lambda c: c["provenance"].__setitem__("signing_status", "bogus_status"), "contract_provenance_status_rejected"),
            (lambda c: c["provenance"].__setitem__("trust_not_after", "2020-01-01T00:00:00Z"), "contract_trust_window_invalid"),
            (lambda c: c["dependency_audit"].__setitem__("outcome", "blocked"), "contract_audit_blocked"),
            (lambda c: c["pinned_actions_monitoring"].__setitem__("all_actions_sha_pinned", False), "contract_actions_unpinned"),
            (lambda c: c["verification"].__setitem__("status", "fail"), "contract_verification_failed"),
        ]
        for mutate, expected_err in mutations:
            c = base_contract()
            mutate(c)
            res = run_case(contract_doc=c)
            self.assertNotEqual(res.returncode, 0, expected_err)
            self.assertIn(expected_err, res.stderr)

        # Optional CONTRACT_SHA256 mismatch rejected.
        mismatch = run_case(contract_doc=base_contract(), contract_sha="0" * 64)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIn("contract_digest_mismatch", mismatch.stderr)

        # Explicit RFC 3339 timezone offsets match scripts/verify_receipt.py behavior.
        now_utc = dt.datetime.now(dt.UTC).replace(microsecond=0)
        plus_10 = dt.timezone(dt.timedelta(hours=10))
        offset_ok_contract = base_contract()
        offset_ok_contract["provenance"]["trust_not_before"] = (now_utc - dt.timedelta(hours=2)).isoformat()
        offset_ok_contract["provenance"]["trust_not_after"] = (now_utc + dt.timedelta(days=30)).astimezone(plus_10).isoformat()
        offset_ok = run_case(contract_doc=offset_ok_contract)
        self.assertEqual(offset_ok.returncode, 0, offset_ok.stdout + offset_ok.stderr)

        for bad_field, bad_ts in (
            ("trust_not_after", "2020-01-01T00:00:00+00:00"),
            ("trust_not_after", (now_utc - dt.timedelta(minutes=5)).astimezone(plus_10).isoformat()),
            ("trust_not_before", "2026-12-26T00:00:00+25:00"),
        ):
            bad_offset_contract = base_contract()
            bad_offset_contract["provenance"][bad_field] = bad_ts
            bad_offset_res = run_case(contract_doc=bad_offset_contract)
            self.assertNotEqual(bad_offset_res.returncode, 0, f"{bad_field}={bad_ts}")
            self.assertIn("contract_trust_window_invalid", bad_offset_res.stderr)

        # L4: supply-chain-evidence.yml rejects leading slash on ARTIFACT_PATH and allows a valid wheel basename with consecutive dots.
        ev_wf = yaml.safe_load(SUPPLY_CHAIN_WORKFLOW_PATH.read_text(encoding="utf-8"))
        guard_run = _find_step(ev_wf["jobs"]["verify-contract"], "Validate trigger boundary, inputs, and central workflow identity")["run"]
        with tempfile.TemporaryDirectory() as tmp:
            gh_out = Path(tmp) / "out.txt"
            gh_out.write_text("", encoding="utf-8")
            base_ev_env = _env_with_current_python(
                {
                    "EVENT_NAME": "workflow_dispatch",
                    "ARTIFACT_PATH": "/etc/passwd",
                    "ARTIFACT_ID": "101",
                    "ARCHIVE_DIGEST": "d" * 64,
                    "PAYLOAD_DIGEST": "e" * 64,
                    "CONTRACT_PATH": "",
                    "CONTRACT_SHA256": "",
                    "TRUSTED_BUILDER_ID": TRUSTED_BUILDERS[0],
                    "STANDARDS_REF": "",
                    "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
                    "WORKFLOW_FILE_PATH": ".github/workflows/supply-chain-evidence.yml",
                    "WORKFLOW_SHA": "a" * 40,
                    "WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/supply-chain-evidence.yml@" + "a" * 40,
                    "GITHUB_OUTPUT": str(gh_out),
                }
            )
            bad_abs = subprocess.run(["bash", "-c", guard_run], env=base_ev_env, capture_output=True, text=True, check=False)
            self.assertEqual(bad_abs.returncode, 2)

            ok_dots = subprocess.run(
                ["bash", "-c", guard_run],
                env={**base_ev_env, "ARTIFACT_PATH": "foo..bar-1.2.3-py3-none-any.whl"},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ok_dots.returncode, 0, ok_dots.stdout + ok_dots.stderr)


if __name__ == "__main__":
    unittest.main()
