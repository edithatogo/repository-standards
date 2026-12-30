"""Inert native F05 profile fixtures: byte consistency never grants release trust."""

import copy
import datetime as dt
import gzip
import hashlib
import io
import json
import tarfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest.mock import patch

import native_release_profile as native
import release_supply_chain as f05
from pip_dependency_update import parse_lock
from sec21_artifact_transport import verify_transport

ROOT = Path(__file__).resolve().parents[1]
NOW = dt.datetime(2026, 12, 15, 1, tzinfo=dt.UTC)
NOT_BEFORE = dt.datetime(2026, 12, 14, tzinfo=dt.UTC)
SOURCE = {"repository": "owner/example", "commit": "a" * 40, "tag": "v1.2.3"}
RUN = {"id": 101, "attempt": 2}
BUILDER = "https://github.com/actions/runner/github-hosted"
STANDARDS = "d" * 40
PROVIDER_HEAD = "e" * 40
TARGETS = [
    "x86_64-unknown-linux-gnu",
    "aarch64-unknown-linux-gnu",
    "x86_64-unknown-linux-musl",
    "aarch64-unknown-linux-musl",
    "x86_64-apple-darwin",
    "aarch64-apple-darwin",
    "x86_64-pc-windows-msvc",
    "aarch64-pc-windows-msvc",
]


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def archive_bytes(members, archive_format):
    output = io.BytesIO()
    if archive_format == "zip":
        with zipfile.ZipFile(output, "w") as archive:
            for name, raw in members:
                info = zipfile.ZipInfo(name, (2026, 12, 15, 0, 0, 0))
                info.external_attr = 0o100644 << 16
                archive.writestr(info, raw)
        return output.getvalue()
    with tarfile.open(fileobj=output, mode="w") as archive:
        for name, raw in members:
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(raw))
    return gzip.compress(output.getvalue(), mtime=0)


def target_fixture(target=TARGETS[0], archive_format="tar.gz"):
    document = json.loads((ROOT / "tests/fixtures/release-supply-chain-v1.json").read_text())
    members = [
        ("example.exe" if "windows" in target else "example", b"INERT FIXTURE; NEVER EXECUTE\n"),
        ("LICENSE", b"Synthetic fixture licence record; no distribution claim.\n"),
    ]
    archive_name = f"example-{target}.{archive_format}"
    archive = archive_bytes(members, archive_format)
    sbom = encoded(
        {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "version": 1,
            "components": [
                {
                    "type": "library",
                    "name": "fixture-component",
                    "version": "1.0.0",
                    "purl": "pkg:cargo/fixture-component@1.0.0",
                    "licenses": [{"license": {"id": "MIT"}}],
                }
            ],
        }
    )
    report = encoded(
        {
            "matches": [],
            "ignoredMatches": [],
            "descriptor": {"name": "grype", "version": f05.GRYPE_TOOLS["grype"]["version"]},
        }
    )
    database = encoded({"built": "2026-12-14T12:00:00Z", "valid": True})
    licenses = encoded(
        {
            "evidence_class": "synthetic_fixture",
            "licenses": ["MIT"],
            "claim_boundary": "Inert reporting fixture; no actual build or licence acceptance.",
        }
    )
    document.update({"profile": "native_binary_archive/v1", "archetype": "native_binary_archive"})
    document["artifacts"] = [
        {
            "name": archive_name,
            "kind": "native_binary_archive",
            "sha256": digest(archive),
            "size_bytes": len(archive),
        }
    ]
    document["sbom"].update(
        {
            "filename": "built-inventory.cdx.json",
            "sha256": digest(sbom),
            "identified_packages": 1,
            "claim_boundary": "Synthetic target inventory; completeness unverified.",
        }
    )
    document["dependency_audit"].update(
        {"scanner_version": f05.GRYPE_TOOLS["grype"]["version"], "report_sha256": digest(report)}
    )
    document["provenance"].update(
        {
            "builder_id": BUILDER,
            "subject_digests": [{"name": archive_name, "sha256": digest(archive)}],
        }
    )
    document["reproducibility"] = {
        "status": "not_compared",
        "build_digests": [],
        "known_nondeterminism": [],
    }
    document["publication"].update(
        {"target_channel": "none", "explicit_authorization": False, "authorizer_role": "none"}
    )
    document["verification"]["hosted_gates_open"] = list(native.OPEN_GATES)
    document["native"] = {
        "target": target,
        "os": "windows" if "windows" in target else "macos" if "apple" in target else "linux",
        "architecture": target.split("-")[0],
        "abi": target.split("-")[-1],
        "minimum_runtime": "Unqualified synthetic fixture; no supported minimum runtime.",
        "archive_format": archive_format,
        "run": dict(RUN),
        "members": [
            {
                "name": name,
                "role": "executable" if index == 0 else "license",
                "sha256": digest(raw),
                "size_bytes": len(raw),
            }
            for index, (name, raw) in enumerate(members)
        ],
        "inventory": {
            "basis": "target_build",
            "evidence_class": "synthetic_fixture",
            "target": target,
            "archive_sha256": digest(archive),
            "known_gaps": ["No actual compiler or device execution."],
            "license_report": {"filename": "licenses.json", "sha256": digest(licenses)},
        },
        "audit_inputs": {
            "report_filename": "grype.json",
            "database_status_filename": "grype-db.json",
            "database_status_sha256": digest(database),
            "grype_exit_code": 0,
        },
    }
    files = {
        archive_name: archive,
        "built-inventory.cdx.json": sbom,
        "licenses.json": licenses,
        "grype.json": report,
        "grype-db.json": database,
    }
    return document, files


def verify_target(document, files, **options):
    raw = encoded(document)
    arguments = {
        "expected_digest": digest(raw),
        "expected_context": {"source": SOURCE, "run": RUN},
        "expected_target": document["native"]["target"],
        "trusted_builder_ids": [BUILDER],
        "not_before": NOT_BEFORE,
        "now": NOW,
    }
    arguments.update(options)
    return native.verify_target_contract(raw, files=files, **arguments)


def replace_archive(document, files, raw):
    artifact = document["artifacts"][0]
    artifact.update(sha256=digest(raw), size_bytes=len(raw))
    document["native"]["inventory"]["archive_sha256"] = digest(raw)
    document["provenance"]["subject_digests"][0]["sha256"] = digest(raw)
    files[artifact["name"]] = raw


def aggregate_fixture(targets=TARGETS):
    inputs, rows = {}, []
    for index, target in enumerate(targets):
        document, files = target_fixture(target, "zip" if "windows" in target else "tar.gz")
        raw = encoded(document)
        inputs[target] = {"contract": raw, "files": files}
        rows.append(
            {
                "target": target,
                "artifact_id": index + 1,
                "transport_sha256": "b" * 64,
                "archive_sha256": document["artifacts"][0]["sha256"],
                "archive_size_bytes": document["artifacts"][0]["size_bytes"],
                "member_sha256": document["native"]["members"][0]["sha256"],
                "inventory_sha256": document["sbom"]["sha256"],
                "target_contract_sha256": digest(raw),
            }
        )
    intake = {
        "schema_version": 1,
        "profile": "native_archive_intake_candidate",
        "source": dict(SOURCE),
        "run": dict(RUN),
        "required_targets": list(targets),
        "targets": rows,
        "disposition": "held",
        "publish_authorized": False,
        "write_authorized": False,
        "hosted_attestation_verified": False,
    }
    return {
        "schema_version": 1,
        "profile": "native_binary_archive_aggregate/v1",
        "intake": intake,
    }, inputs


def verify_aggregate(document, inputs, **options):
    raw = encoded(document)
    arguments = {
        "expected_digest": digest(raw),
        "expected_context": {"source": SOURCE, "run": RUN, "required_targets": TARGETS},
        "trusted_builder_ids": [BUILDER],
        "not_before": NOT_BEFORE,
        "now": NOW,
    }
    arguments.update(options)
    return native.verify_aggregate_contract(raw, target_inputs=inputs, **arguments)


class NativeTargetTests(unittest.TestCase):
    def test_native_consumer_lock_declares_profile_import_dependencies(self):
        # A developer's broader policy environment must not hide an incomplete
        # lock installed on its own by native-profile consumers.
        lines = (ROOT / "tooling/release-evidence-requirements.txt").read_bytes().splitlines()
        includes = [line for line in lines if line.startswith(b"-r ")]
        self.assertEqual(includes, [b"-r estate-evidence-requirements.txt"])
        native_lock = parse_lock(b"\n".join(line for line in lines if line not in includes))
        estate_lock = parse_lock((ROOT / "tooling/estate-evidence-requirements.txt").read_bytes())
        self.assertEqual(set(native_lock), {"pyyaml"})
        self.assertIn("fastjsonschema", estate_lock)

    def test_tar_and_zip_bind_real_inert_bytes_and_keep_every_authority_held(self):
        for archive_format in ("tar.gz", "zip"):
            document, files = target_fixture(archive_format=archive_format)
            before = copy.deepcopy(document)
            result = verify_target(document, files)
            self.assertEqual(document, before)
            self.assertEqual(result["archive_members_verified"], 2)
            self.assertEqual(result["inventory_evidence_class"], "synthetic_fixture")
            self.assertEqual(result["status"], "held")
            for flag in (
                "publish_authorized",
                "write_authorized",
                "hosted_attestation_verified",
                "production_support_approved",
                "inventory_completeness_verified",
                "license_compliance_verified",
            ):
                self.assertIs(result[flag], False)

    def test_native_is_explicit_and_old_v1_still_rejects_it(self):
        document, _ = target_fixture()
        raw = encoded(document)
        kwargs = {
            "expected_digest": digest(raw),
            "expected_repository": SOURCE["repository"],
            "expected_source_uri": "https://github.com/" + SOURCE["repository"],
            "expected_source_sha": SOURCE["commit"],
            "trusted_builder_ids": [BUILDER],
            "not_before": NOT_BEFORE,
            "now": NOW,
        }
        with self.assertRaises(f05.SupplyChainError):
            f05.verify_release_contract(raw, **kwargs)
        result = f05.verify_release_contract(
            raw,
            schema_profile="native_binary_archive_v1",
            hosted_attestation_verified=True,
            **kwargs,
        )
        self.assertEqual(result["archetype"], "native_binary_archive")
        self.assertFalse(result["hosted_attestation_verified"])
        self.assertFalse(result["publish_authorized"])

    def test_only_named_local_schema_profiles_are_allowed(self):
        document, _ = target_fixture()
        for profile in ("https://example.invalid/schema.json", "../schema.json", True, None):
            with self.subTest(profile=profile), self.assertRaises(f05.SupplyChainError):
                f05._compile_schema(profile)
        with patch("urllib.request.urlopen", side_effect=AssertionError("network forbidden")):
            f05._compile_schema("native_binary_archive_v1")(document)

    def test_declared_authority_cannot_override_offline_profile(self):
        for section, key, value in (
            ("publication", "publish_authorized", True),
            ("publication", "dry_run", False),
            ("verification", "status", "pass"),
            ("provenance", "signing_status", "verified_hosted"),
            ("provenance", "slsa_level_claim", "build_l3"),
        ):
            document, files = target_fixture()
            document[section][key] = value
            with self.subTest(key=key), self.assertRaises(f05.SupplyChainError):
                verify_target(document, files)

    def test_expected_context_and_inventory_binding_are_independent(self):
        document, files = target_fixture()
        for options in (
            {"expected_target": TARGETS[1]},
            {"expected_context": {"source": SOURCE, "run": {"id": 101, "attempt": 1}}},
        ):
            with self.subTest(options=options), self.assertRaises(f05.SupplyChainError):
                verify_target(document, files, **options)
        for key, value in (
            ("basis", "source_lock"),
            ("target", TARGETS[1]),
            ("archive_sha256", "c" * 64),
        ):
            candidate = copy.deepcopy(document)
            candidate["native"]["inventory"][key] = value
            with self.subTest(key=key), self.assertRaises(f05.SupplyChainError):
                verify_target(candidate, files)

    def test_actual_evidence_bytes_and_counts_must_match(self):
        document, files = target_fixture()
        for filename in files:
            changed = dict(files)
            changed[filename] += b"changed"
            with self.subTest(filename=filename), self.assertRaises(f05.SupplyChainError):
                verify_target(document, changed)
        document["sbom"]["identified_packages"] = 2
        with self.assertRaises(f05.SupplyChainError):
            verify_target(document, files)

    def test_archive_manifest_is_complete_and_exact(self):
        document, files = target_fixture()
        for members in (
            document["native"]["members"][:1],
            list(reversed(document["native"]["members"])) + [document["native"]["members"][0]],
        ):
            candidate = copy.deepcopy(document)
            candidate["native"]["members"] = members
            with self.assertRaises(f05.SupplyChainError):
                verify_target(candidate, files)
        candidate = copy.deepcopy(document)
        candidate["native"]["members"][0]["sha256"] = "c" * 64
        with self.assertRaises(f05.SupplyChainError):
            verify_target(candidate, files)

    def test_strict_numbers_and_unexpected_files_are_rejected(self):
        document, files = target_fixture()
        for value in (True, 101.0):
            candidate = copy.deepcopy(document)
            candidate["native"]["run"]["id"] = value
            with self.subTest(value=value), self.assertRaises(f05.SupplyChainError):
                verify_target(candidate, files)
        with self.assertRaises(f05.SupplyChainError):
            verify_target(document, {**files, "unreferenced.json": b"{}"})

    def test_nonobject_report_and_database_are_fixed_validation_failures(self):
        for filename in ("grype.json", "grype-db.json"):
            document, files = target_fixture()
            files[filename] = b"[]"
            if filename == "grype.json":
                document["dependency_audit"]["report_sha256"] = digest(files[filename])
            else:
                document["native"]["audit_inputs"]["database_status_sha256"] = digest(
                    files[filename]
                )
            with self.subTest(filename=filename), self.assertRaises(f05.SupplyChainError):
                verify_target(document, files)

    def test_nested_malformed_inventory_and_audit_have_fixed_errors(self):
        cases = (
            ("grype.json", {"matches": [None]}, "native_inventory_or_audit_invalid"),
            (
                "grype.json",
                {"matches": [{"vulnerability": None}]},
                "native_inventory_or_audit_invalid",
            ),
            (
                "built-inventory.cdx.json",
                {"spdxVersion": "SPDX-2.3", "packages": [None]},
                "native_inventory_or_audit_invalid",
            ),
            (
                "built-inventory.cdx.json",
                {"bomFormat": "CycloneDX", "components": [None]},
                "invalid_sbom_inventory",
            ),
            ("grype-db.json", {"built": 1, "valid": True}, "native_inventory_or_audit_invalid"),
        )
        for filename, malformed, reason in cases:
            document, files = target_fixture()
            files[filename] = encoded(malformed)
            if filename == "grype.json":
                document["dependency_audit"]["report_sha256"] = digest(files[filename])
            elif filename == "grype-db.json":
                document["native"]["audit_inputs"]["database_status_sha256"] = digest(
                    files[filename]
                )
            else:
                document["sbom"]["sha256"] = digest(files[filename])
                if "spdxVersion" in malformed:
                    document["sbom"]["format"] = "spdx"
            with (
                self.subTest(filename=filename, malformed=malformed),
                self.assertRaisesRegex(f05.SupplyChainError, "^" + reason + "$"),
            ):
                verify_target(document, files)

    def test_decompression_errors_have_fixed_unreadable_reason(self):
        for archive_format, operation in (
            ("tar.gz", "native_release_profile.gzip.GzipFile"),
            ("zip", "native_release_profile.zipfile.ZipFile.open"),
        ):
            document, files = target_fixture(archive_format=archive_format)
            with (
                self.subTest(archive_format=archive_format),
                patch(operation, side_effect=zlib.error("inert mocked decompressor failure")),
                self.assertRaisesRegex(f05.SupplyChainError, "^native_archive_unreadable$"),
            ):
                verify_target(document, files)

    def test_unreadable_archive_is_a_fixed_validation_failure(self):
        for archive_format in ("tar.gz", "zip"):
            document, files = target_fixture(archive_format=archive_format)
            replace_archive(document, files, b"NOT AN ARCHIVE")
            with (
                self.subTest(archive_format=archive_format),
                self.assertRaises(f05.SupplyChainError),
            ):
                verify_target(document, files)

    def test_link_members_are_rejected_without_extraction(self):
        document, files = target_fixture()
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w") as archive:
            info = tarfile.TarInfo("example")
            info.type = tarfile.SYMTYPE
            info.linkname = "UNUSED_FIXTURE_REFERENCE"
            archive.addfile(info)
        replace_archive(document, files, gzip.compress(output.getvalue(), mtime=0))
        with self.assertRaises(f05.SupplyChainError):
            verify_target(document, files)
        document, files = target_fixture(archive_format="zip")
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            info = zipfile.ZipInfo("example")
            info.external_attr = 0o120777 << 16
            archive.writestr(info, b"UNUSED_FIXTURE_REFERENCE")
            archive.writestr("LICENSE", b"fixture")
        replace_archive(document, files, output.getvalue())
        with self.assertRaises(f05.SupplyChainError):
            verify_target(document, files)

    def test_source_lock_inventory_is_separate_and_never_completeness_evidence(self):
        document, files = target_fixture()
        raw = encoded({"bomFormat": "CycloneDX", "components": [], "scope": "source-lock-only"})
        files["source-lock.cdx.json"] = raw
        document["native"]["inventory"]["source_lock_inventory"] = {
            "filename": "source-lock.cdx.json",
            "sha256": digest(raw),
        }
        result = verify_target(document, files)
        self.assertEqual(result["source_lock_inventory_sha256"], digest(raw))
        self.assertEqual(result["identified_packages"], 1)
        self.assertFalse(result["inventory_completeness_verified"])

    def test_actual_inventory_audit_is_reconciled_instead_of_trusting_clear_summary(self):
        document, files = target_fixture()
        report = json.loads(files["grype.json"])
        report["matches"] = [
            {
                "vulnerability": {"id": "CVE-2026-0001", "severity": "Critical"},
                "artifact": {"name": "fixture-component", "version": "1.0.0"},
            }
        ]
        files["grype.json"] = encoded(report)
        document["dependency_audit"]["report_sha256"] = digest(files["grype.json"])
        with self.assertRaises(f05.SupplyChainError):
            verify_target(document, files)

    def test_legacy_context_does_not_qualify_different_tag_platform_or_builder(self):
        for edit in (
            lambda d: d.update(release_tag="v1.2.4"),
            lambda d: d["source"].update(ref="refs/heads/main"),
            lambda d: d["native"].update(os="windows"),
            lambda d: d["native"].update(architecture="aarch64"),
            lambda d: d["native"].update(abi="musl"),
            lambda d: d["provenance"].update(builder_id="https://example.invalid/other-builder"),
            lambda d: d["verification"]["hosted_gates_open"].pop(),
        ):
            document, files = target_fixture()
            edit(document)
            with self.assertRaises(f05.SupplyChainError):
                verify_target(document, files)

    def test_resource_bound_and_no_network_execution_or_extraction(self):
        document, files = target_fixture()
        with patch.object(native, "F05_MAX_BYTES", 1024), self.assertRaises(f05.SupplyChainError):
            verify_target(document, files)
        forbidden = AssertionError("offline fixture unexpectedly performed an operation")
        with (
            patch("urllib.request.urlopen", side_effect=forbidden),
            patch("subprocess.run", side_effect=forbidden),
            patch.object(tarfile.TarFile, "extract", side_effect=forbidden),
            patch.object(zipfile.ZipFile, "extract", side_effect=forbidden),
            patch.object(f05, "authenticate_release_artifact", side_effect=forbidden),
        ):
            self.assertEqual(verify_target(document, files)["status"], "held")

    def test_strict_json_applies_to_actual_sidecars(self):
        for raw in (b'{"duplicate":1,"duplicate":2}', b'{"value":NaN}', b"[]"):
            document, files = target_fixture()
            files["licenses.json"] = raw
            document["native"]["inventory"]["license_report"]["sha256"] = digest(raw)
            with self.subTest(raw=raw), self.assertRaises(f05.SupplyChainError):
                verify_target(document, files)


class NativeAggregateTests(unittest.TestCase):
    def test_eight_exact_targets_are_bound_and_still_held(self):
        document, inputs = aggregate_fixture()
        before = copy.deepcopy(document)
        result = verify_aggregate(document, inputs)
        self.assertEqual(document, before)
        self.assertEqual(result["targets_verified"], sorted(TARGETS))
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["publish_authorized"])
        self.assertFalse(result["hosted_attestation_verified"])
        self.assertFalse(result["production_support_approved"])

    def test_missing_extra_duplicate_and_reused_contracts_fail_closed(self):
        document, inputs = aggregate_fixture()
        cases = []
        missing = copy.deepcopy(document)
        missing["intake"]["targets"].pop()
        cases.append((missing, inputs))
        duplicate = copy.deepcopy(document)
        duplicate["intake"]["targets"][1] = copy.deepcopy(duplicate["intake"]["targets"][0])
        cases.append((duplicate, inputs))
        cases.append((document, {**inputs, "riscv64gc-unknown-linux-gnu": inputs[TARGETS[0]]}))
        reused = dict(inputs)
        reused[TARGETS[1]] = inputs[TARGETS[0]]
        cases.append((document, reused))
        for candidate, payloads in cases:
            with self.assertRaises(f05.SupplyChainError):
                verify_aggregate(candidate, payloads)

    def test_each_aggregate_reference_must_match_the_verified_target(self):
        document, inputs = aggregate_fixture()
        for key in (
            "archive_sha256",
            "member_sha256",
            "inventory_sha256",
            "target_contract_sha256",
        ):
            candidate = copy.deepcopy(document)
            candidate["intake"]["targets"][0][key] = "c" * 64
            with self.subTest(key=key), self.assertRaises(f05.SupplyChainError):
                verify_aggregate(candidate, inputs)

    def test_independent_aggregate_context_is_required(self):
        document, inputs = aggregate_fixture()
        for context in (
            None,
            {},
            {"source": SOURCE, "run": RUN},
            {"source": SOURCE, "run": RUN, "required_targets": TARGETS[:-1]},
        ):
            with self.subTest(context=context), self.assertRaises(f05.SupplyChainError):
                verify_aggregate(document, inputs, expected_context=context)

    def test_target_order_does_not_change_membership(self):
        document, inputs = aggregate_fixture()
        document["intake"]["targets"].reverse()
        document["intake"]["required_targets"].reverse()
        self.assertEqual(verify_aggregate(document, inputs)["targets_verified"], sorted(TARGETS))


def transport_fixture(artifact_id, filename, payload):
    archive = archive_bytes([(filename, payload)], "zip")
    expected = {
        "artifact_id": artifact_id,
        "archive_sha256": digest(archive),
        "archive_bytes": len(archive),
        "payload_filename": filename,
        "payload_sha256": digest(payload),
        "payload_bytes": len(payload),
    }
    metadata = {
        "id": artifact_id,
        "name": f"f05-build-{RUN['id']}-{RUN['attempt']}-{filename}",
        "digest": "sha256:" + digest(archive),
        "size_in_bytes": len(archive),
        "expired": False,
        "workflow_run": {
            "id": RUN["id"],
            "repository_id": 77,
            "head_repository_id": 77,
            "head_sha": PROVIDER_HEAD,
        },
    }
    _, receipt = verify_transport(
        archive, metadata, artifact_id=artifact_id, run_id=RUN["id"],
        repository_id=77, head_sha=PROVIDER_HEAD,
        archive_digest=digest(archive), payload_digest=digest(payload),
        filename=filename, run_attempt=RUN["attempt"],
        artifact_kind="native_binary_archive", expected_size=len(payload),
    )
    receipt.update({
        "standards_sha": STANDARDS,
        "execution_class": "github_hosted_transport_only",
        "claim_boundary": "Artifact transport only; native members, profile/aggregate, inventory, provenance and publication remain unqualified.",
    })
    receipt_bytes = encoded(receipt)
    expected["receipt_sha256"] = digest(receipt_bytes)
    return {"receipt": receipt_bytes, "archive": archive, "metadata": metadata}, expected


def transported_aggregate_fixture(targets=(TARGETS[0], TARGETS[-1])):
    document, inputs = aggregate_fixture(targets)
    transports, expected = {}, {}
    for row in document["intake"]["targets"]:
        target = row["target"]
        artifact = json.loads(inputs[target]["contract"])["artifacts"][0]
        transports[target], expected[target] = transport_fixture(
            row["artifact_id"], artifact["name"], inputs[target]["files"][artifact["name"]]
        )
        row["transport_sha256"] = expected[target]["archive_sha256"]
    return document, inputs, transports, expected


def verify_transported_aggregate(document, inputs, transports, expected, **options):
    raw = encoded(document)
    arguments = {
        "expected_digest": digest(raw),
        "expected_context": {
            "source": SOURCE, "run": RUN, "required_targets": [TARGETS[0], TARGETS[-1]],
        },
        "expected_repository_id": 77,
        "expected_provider_head_sha": PROVIDER_HEAD,
        "expected_standards_sha": STANDARDS,
        "trusted_builder_ids": [BUILDER],
        "not_before": NOT_BEFORE,
        "now": NOW,
    }
    arguments.update(options)
    return native.verify_transported_aggregate_contract(
        raw, target_inputs=inputs, transport_inputs=transports,
        expected_transports=expected, **arguments,
    )


class NativeTransportAggregateTests(unittest.TestCase):
    def test_exact_eight_target_transport_and_profile_consistency_remains_held(self):
        document, inputs, transports, expected = transported_aggregate_fixture(TARGETS)
        before = copy.deepcopy((document, inputs, transports, expected))
        forbidden = AssertionError("offline composition unexpectedly performed an operation")
        with (
            patch("urllib.request.urlopen", side_effect=forbidden),
            patch("subprocess.run", side_effect=forbidden),
            patch.object(tarfile.TarFile, "extract", side_effect=forbidden),
            patch.object(zipfile.ZipFile, "extract", side_effect=forbidden),
            patch.object(f05, "authenticate_release_artifact", side_effect=forbidden),
        ):
            result = verify_transported_aggregate(
                document, inputs, transports, expected,
                expected_context={"source": SOURCE, "run": RUN, "required_targets": TARGETS},
            )
        self.assertEqual((document, inputs, transports, expected), before)
        self.assertEqual(result["targets_verified"], sorted(TARGETS))
        self.assertTrue(result["transport_receipt_consistency_verified"])
        self.assertEqual(result["evidence_class"], "offline_transport_receipt_and_profile_consistency")
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["slsa_level_claim"], "none")
        self.assertEqual(result["hosted_gates_open"], list(native.OPEN_GATES))
        for flag in (
            "publish_authorized", "write_authorized", "hosted_attestation_verified",
            "production_support_approved", "inventory_completeness_verified",
            "license_compliance_verified", "independent_reproducibility_verified",
            "immutable_transport_verified",
        ):
            self.assertIs(result[flag], False)
        self.assertEqual(
            result["transport_receipts"],
            [{"target": target, "artifact_id": expected[target]["artifact_id"],
              "receipt_sha256": expected[target]["receipt_sha256"]} for target in sorted(TARGETS)],
        )

    def test_transport_and_expectation_target_sets_are_exact(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        for source in ("transports", "expected"):
            original = transports if source == "transports" else expected
            for index, candidate in enumerate((None, {}, {TARGETS[0]: original[TARGETS[0]]},
                                               {**original, "riscv64gc-unknown-linux-gnu": original[TARGETS[0]]})):
                args = (candidate, expected) if source == "transports" else (transports, candidate)
                with self.subTest(source=source, case=index), self.assertRaises(f05.SupplyChainError):
                    verify_transported_aggregate(document, inputs, *args)

    def test_transport_input_and_expectation_fields_are_closed(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        for source in ("transports", "expected"):
            original = transports if source == "transports" else expected
            row = original[TARGETS[0]]
            for index, fields in enumerate((None, {}, {**row, "extra": True},
                                            *({key: value for key, value in row.items() if key != missing} for missing in row))):
                candidate = {**original, TARGETS[0]: fields}
                args = (candidate, expected) if source == "transports" else (transports, candidate)
                with self.subTest(source=source, case=index), self.assertRaises(f05.SupplyChainError):
                    verify_transported_aggregate(document, inputs, *args)

    def test_receipt_digest_is_independent_of_the_supplied_receipt(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        transports[TARGETS[0]]["receipt"] += b"\n"
        with self.assertRaisesRegex(f05.SupplyChainError, "native_evidence_digest_mismatch"):
            verify_transported_aggregate(document, inputs, transports, expected)

    def test_receipt_fields_must_match_the_reverified_transport_exactly(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        original = json.loads(transports[TARGETS[0]]["receipt"])
        variants = [[], {}, {**original, "extra": False},
                    {key: value for key, value in original.items() if key != "status"}]
        variants.extend({**original, key: value} for key, value in (
            ("status", "held"), ("schema_version", True), ("artifact_id", 1.0),
            ("run_id", 102), ("run_attempt", 3), ("repository_id", 78),
            ("provider_head_sha", "c" * 40), ("archive_sha256", "c" * 64),
            ("archive_bytes", float(original["archive_bytes"])),
            ("payload_filename", "other.tar.gz"), ("payload_sha256", "c" * 64),
            ("payload_bytes", float(original["payload_bytes"])),
            ("artifact_kind", "python_wheel"), ("disposition", "accepted"),
            ("hosted_attestation_verified", True), ("publish_authorized", True),
            ("write_authorized", True), ("native_members_verified", True),
            ("inventory_completeness_verified", True), ("production_support_approved", True),
            ("slsa_level_claim", "3"),
            ("standards_sha", "c" * 40), ("execution_class", "local"),
            ("claim_boundary", "Complete release qualification"),
        ))
        raws = [encoded(value) for value in variants]
        raws.append(b'{"schema_version":1,' + encoded(original)[1:])
        for index, raw in enumerate(raws):
            candidate, expectations = copy.deepcopy((transports, expected))
            candidate[TARGETS[0]]["receipt"] = raw
            expectations[TARGETS[0]]["receipt_sha256"] = digest(raw)
            with self.subTest(receipt_case=index), self.assertRaises(f05.SupplyChainError):
                verify_transported_aggregate(document, inputs, candidate, expectations)

    def test_independent_transport_expectations_are_enforced(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        original = expected[TARGETS[0]]
        for key, value in (
            ("artifact_id", 999), ("archive_sha256", "c" * 64),
            ("archive_bytes", original["archive_bytes"] + 1), ("archive_bytes", True),
            ("archive_bytes", float(original["archive_bytes"])),
            ("payload_filename", "other.tar.gz"), ("payload_sha256", "c" * 64),
            ("payload_bytes", original["payload_bytes"] + 1),
            ("receipt_sha256", "c" * 64),
        ):
            candidate = copy.deepcopy(expected)
            candidate[TARGETS[0]][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(f05.SupplyChainError):
                verify_transported_aggregate(document, inputs, transports, candidate)
        for repository_id in (78, True, 77.0):
            with self.subTest(repository_id=repository_id), self.assertRaises(f05.SupplyChainError):
                verify_transported_aggregate(
                    document, inputs, transports, expected, expected_repository_id=repository_id,
                )
        for key, value in (
            ("expected_provider_head_sha", SOURCE["commit"]),
            ("expected_provider_head_sha", None),
            ("expected_standards_sha", SOURCE["commit"]),
            ("expected_standards_sha", None), ("expected_standards_sha", "d" * 64),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(f05.SupplyChainError):
                verify_transported_aggregate(document, inputs, transports, expected, **{key: value})

    def test_original_outer_bytes_and_provider_metadata_are_rechecked(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        for group, key, value in (
            (None, "id", 999), (None, "size_in_bytes", 1),
            (None, "digest", "sha256:" + "c" * 64), (None, "expired", True),
            (None, "name", "f05-build-101-3-other.tar.gz"),
            ("workflow_run", "id", 102), ("workflow_run", "repository_id", 78),
            ("workflow_run", "head_repository_id", 78),
            ("workflow_run", "head_sha", "c" * 40),
        ):
            candidate = copy.deepcopy(transports)
            metadata = candidate[TARGETS[0]]["metadata"]
            (metadata[group] if group else metadata)[key] = value
            with self.subTest(group=group, key=key), self.assertRaises(f05.SupplyChainError):
                verify_transported_aggregate(document, inputs, candidate, expected)
        for key, value in (("archive", None), ("archive", transports[TARGETS[0]]["archive"] + b"x"),
                           ("metadata", None)):
            candidate = copy.deepcopy(transports)
            candidate[TARGETS[0]][key] = value
            with self.subTest(key=key), self.assertRaises(f05.SupplyChainError):
                verify_transported_aggregate(document, inputs, candidate, expected)

    def test_aggregate_intake_and_transport_identities_must_agree(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        for key, value in (("artifact_id", 999), ("transport_sha256", "c" * 64)):
            candidate = copy.deepcopy(document)
            candidate["intake"]["targets"][0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(f05.SupplyChainError, "native_transport_binding_mismatch"):
                verify_transported_aggregate(candidate, inputs, transports, expected)
        document["intake"]["targets"][1]["artifact_id"] = document["intake"]["targets"][0]["artifact_id"]
        with self.assertRaises(f05.SupplyChainError):
            verify_transported_aggregate(document, inputs, transports, expected)

    def test_consistent_transport_cannot_substitute_another_profile_payload_or_name(self):
        for replacement in ("name", "payload"):
            document, inputs, transports, expected = transported_aggregate_fixture()
            target = TARGETS[0]
            artifact = json.loads(inputs[target]["contract"])["artifacts"][0]
            filename = "renamed-fixture.tar.gz" if replacement == "name" else artifact["name"]
            payload = (archive_bytes([("example", b"SECOND INERT FIXTURE\n")], "tar.gz")
                       if replacement == "payload" else inputs[target]["files"][artifact["name"]])
            transports[target], expected[target] = transport_fixture(1, filename, payload)
            document["intake"]["targets"][0]["transport_sha256"] = expected[target]["archive_sha256"]
            with self.subTest(replacement=replacement), self.assertRaisesRegex(f05.SupplyChainError, "native_transport_binding_mismatch"):
                verify_transported_aggregate(document, inputs, transports, expected)

    def test_profile_member_evidence_is_reverified_in_the_composition(self):
        document, inputs, transports, expected = transported_aggregate_fixture()
        target = TARGETS[0]
        profile = json.loads(inputs[target]["contract"])
        profile["native"]["members"][0]["sha256"] = "c" * 64
        inputs[target]["contract"] = encoded(profile)
        document["intake"]["targets"][0]["target_contract_sha256"] = digest(inputs[target]["contract"])
        with self.assertRaises(f05.SupplyChainError):
            verify_transported_aggregate(document, inputs, transports, expected)


if __name__ == "__main__":
    unittest.main()
