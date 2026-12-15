"""Behavioral, schema, and negative-control tests for F05 release supply-chain evidence."""

import copy
import datetime as dt
import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import fastjsonschema

import attested_evidence
import grype_scan
import release_supply_chain as rsc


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
        kwargs = dict(
            expected_digest=hashlib.sha256(raw).hexdigest(),
            expected_repository=REPOSITORY,
            expected_source_uri=SOURCE_URI,
            expected_source_sha=COMMIT_SHA,
            trusted_builder_ids=TRUSTED_BUILDERS,
            not_before=NOT_BEFORE,
            now=NOW,
            hosted_attestation_verified=False,
        )
        kwargs.update(options)
        return rsc.verify_release_contract(raw, **kwargs)

    def test_schema_has_no_remote_refs_and_accepts_canonical_fixture(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertNotRegex(json.dumps(schema), r'"\$ref"\s*:\s*"(?!#)')
        validate = fastjsonschema.compile(schema, use_default=False)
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
        kwargs = dict(
            expected_digest=hashlib.sha256(raw).hexdigest(),
            expected_repository=REPOSITORY,
            expected_source_uri=SOURCE_URI,
            expected_source_sha=COMMIT_SHA,
            trusted_builder_ids=TRUSTED_BUILDERS,
            not_before=NOT_BEFORE,
            now=NOW,
            hosted_attestation_verified=False,
        )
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
        kwargs = dict(
            expected_digest=hashlib.sha256(raw).hexdigest(),
            expected_repository=REPOSITORY,
            expected_source_uri=SOURCE_URI,
            expected_source_sha=COMMIT_SHA,
            trusted_builder_ids=TRUSTED_BUILDERS,
            not_before=NOT_BEFORE,
            now=NOW,
            hosted_attestation_verified=False,
        )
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

        with patch.object(
            attested_evidence.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)
        ):
            with self.assertRaisesRegex(rsc.SupplyChainError, "^attestation_unverified$"):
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
        kwargs = dict(
            expected_digest=hashlib.sha256(raw).hexdigest(),
            expected_repository=REPOSITORY,
            expected_source_uri=SOURCE_URI,
            expected_source_sha=COMMIT_SHA,
            trusted_builder_ids=TRUSTED_BUILDERS,
            not_before=NOT_BEFORE,
            now=NOW,
            hosted_attestation_verified=False,
        )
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

if __name__ == "__main__":
    unittest.main()
