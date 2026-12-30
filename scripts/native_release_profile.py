"""Offline native F05 archive and exact-target aggregate verification.

Reuses F05 policy/inventory checks and held native-intake context validation.
All payloads are supplied bytes. Nothing is downloaded, extracted, executed,
signed or published. Byte-bound reported inventory is not proof of an actual
target build, complete dependencies/licences, native execution or release trust.
"""

from __future__ import annotations

import gzip
import io
import stat
import tarfile
import zipfile
import zlib

import fastjsonschema
import release_supply_chain as f05
from native_archive_intake import assess_intake
from sec21_artifact_transport import F05_MAX_BYTES, sha256, verify_transport

OPEN_GATES = (
    "native_execution",
    "immutable_artifact_transport",
    "inventory_completeness",
    "license_review",
    "independent_provenance_verification",
    "independent_rebuild",
    "minimum_runtime_and_package_lifecycle",
    "consumer_support_acceptance",
    "publication_authorization",
)


def _held():
    return {
        "status": "held",
        "publish_authorized": False,
        "write_authorized": False,
        "hosted_attestation_verified": False,
        "production_support_approved": False,
        "inventory_completeness_verified": False,
        "license_compliance_verified": False,
        "independent_reproducibility_verified": False,
        "slsa_level_claim": "none",
        "hosted_gates_open": list(OPEN_GATES),
    }


def _context(context, target):
    if not isinstance(context, dict) or set(context) != {"source", "run"}:
        raise f05.SupplyChainError("invalid_native_context")
    # Use the already received strict source, run/attempt and target contracts.
    candidate = {
        "schema_version": 1,
        "profile": "native_archive_intake_candidate",
        "source": context["source"],
        "run": context["run"],
        "required_targets": [target],
        "targets": [],
        "disposition": "held",
        "publish_authorized": False,
        "write_authorized": False,
        "hosted_attestation_verified": False,
    }
    try:
        assess_intake(candidate)
    except (ValueError, TypeError, KeyError):
        raise f05.SupplyChainError("invalid_native_context") from None
    return context["source"], context["run"]


def _file(files, filename, expected_digest, *, maximum=f05.MAX_BYTES):
    raw = files.get(filename)
    if not isinstance(raw, bytes) or not 0 < len(raw) <= maximum:
        raise f05.SupplyChainError("native_evidence_size_or_missing")
    if sha256(raw) != expected_digest:
        raise f05.SupplyChainError("native_evidence_digest_mismatch")
    return raw


def _archive_members(raw, archive_format, members):
    expected = {row["name"]: row for row in members}
    executables = [row for row in members if row["role"] == "executable"]
    if len(expected) != len(members) or len(executables) != 1:
        raise f05.SupplyChainError("native_archive_manifest_mismatch")
    if sum(row["size_bytes"] for row in members) > F05_MAX_BYTES:
        raise f05.SupplyChainError("native_archive_size")
    observed = set()

    def member(name, size, stream):
        if name not in expected or name in observed or size != expected[name]["size_bytes"]:
            raise f05.SupplyChainError("native_archive_member_mismatch")
        payload = stream.read(size + 1)
        if len(payload) != size or sha256(payload) != expected[name]["sha256"]:
            raise f05.SupplyChainError("native_archive_member_mismatch")
        observed.add(name)

    try:
        if archive_format == "zip":
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                entries = archive.infolist()
                if len(entries) != len(expected):
                    raise f05.SupplyChainError("native_archive_manifest_mismatch")
                for entry in entries:
                    mode = stat.S_IFMT(entry.external_attr >> 16)
                    if (
                        entry.filename not in expected
                        or entry.flag_bits & 1
                        or mode not in (0, stat.S_IFREG)
                        or entry.file_size != expected[entry.filename]["size_bytes"]
                    ):
                        raise f05.SupplyChainError("native_archive_member_mismatch")
                    with archive.open(entry) as stream:
                        member(entry.filename, entry.file_size, stream)
        else:
            # Bound the expanded tar container before parsing any member headers.
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                expanded = stream.read(F05_MAX_BYTES + 1)
            if len(expanded) > F05_MAX_BYTES:
                raise f05.SupplyChainError("native_archive_size")
            with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
                for entry in archive:
                    if (
                        not entry.isfile()
                        or entry.issparse()
                        or entry.name not in expected
                        or entry.size != expected[entry.name]["size_bytes"]
                    ):
                        raise f05.SupplyChainError("native_archive_member_mismatch")
                    with archive.extractfile(entry) as stream:
                        member(entry.name, entry.size, stream)
    except f05.SupplyChainError:
        raise
    except (
        OSError,
        EOFError,
        ValueError,
        RuntimeError,
        NotImplementedError,
        tarfile.TarError,
        zipfile.BadZipFile,
        zlib.error,
    ):
        raise f05.SupplyChainError("native_archive_unreadable") from None
    if observed != set(expected):
        raise f05.SupplyChainError("native_archive_manifest_mismatch")
    return executables[0], len(observed)


def verify_target_contract(
    raw,
    *,
    files,
    expected_digest,
    expected_context,
    expected_target,
    trusted_builder_ids,
    not_before,
    now,
):
    """Verify native F05 declarations and supplied bytes; retain every trust hold."""
    source, run = _context(expected_context, expected_target)
    result = f05.verify_release_contract(
        raw,
        expected_digest=expected_digest,
        expected_repository=source["repository"],
        expected_source_uri="https://github.com/" + source["repository"],
        expected_source_sha=source["commit"],
        trusted_builder_ids=trusted_builder_ids,
        not_before=not_before,
        now=now,
        schema_profile="native_binary_archive_v1",
    )
    document = f05.load_strict_json(raw)
    native = document["native"]
    artifact = document["artifacts"][0]
    inventory = native["inventory"]
    audit_inputs = native["audit_inputs"]
    integers = [native["run"]["id"], native["run"]["attempt"], audit_inputs["grype_exit_code"]]
    integers.extend(row["size_bytes"] for row in native["members"])
    if any(type(value) is not int for value in integers):
        raise f05.SupplyChainError("invalid_native_integer")
    if (
        document["release_tag"] != source["tag"]
        or document["source"]["ref"] != "refs/tags/" + source["tag"]
        or native["run"] != run
        or native["target"] != expected_target
    ):
        raise f05.SupplyChainError("native_context_mismatch")
    operating_system = (
        "windows"
        if "-windows-" in expected_target
        else "macos"
        if expected_target.endswith("-apple-darwin")
        else "linux"
        if "-linux-" in expected_target
        else None
    )
    if (
        native["os"] != operating_system
        or native["architecture"] != expected_target.split("-")[0]
        or native["abi"] != expected_target.split("-")[-1]
        or not native["minimum_runtime"].strip()
    ):
        raise f05.SupplyChainError("native_target_metadata_mismatch")
    if inventory["target"] != expected_target or inventory["archive_sha256"] != artifact["sha256"]:
        raise f05.SupplyChainError("native_inventory_binding_mismatch")
    if not artifact["name"].endswith("." + native["archive_format"]):
        raise f05.SupplyChainError("native_archive_format_mismatch")
    sbom = document["sbom"]
    license_report = inventory["license_report"]
    names = [
        artifact["name"],
        sbom["filename"],
        license_report["filename"],
        audit_inputs["report_filename"],
        audit_inputs["database_status_filename"],
    ]
    source_lock = inventory.get("source_lock_inventory")
    if source_lock is not None:
        names.append(source_lock["filename"])
    if not isinstance(files, dict) or len(set(names)) != len(names) or set(files) != set(names):
        raise f05.SupplyChainError("native_evidence_set_mismatch")
    archive = _file(files, artifact["name"], artifact["sha256"], maximum=F05_MAX_BYTES)
    if len(archive) != artifact["size_bytes"]:
        raise f05.SupplyChainError("native_archive_size_mismatch")
    executable, member_count = _archive_members(
        archive, native["archive_format"], native["members"]
    )
    sbom_doc = f05.load_strict_json(_file(files, sbom["filename"], sbom["sha256"]))
    license_doc = f05.load_strict_json(
        _file(files, license_report["filename"], license_report["sha256"])
    )
    if not isinstance(license_doc, dict):
        raise f05.SupplyChainError("native_license_report_invalid")
    if source_lock is not None:
        source_doc = f05.load_strict_json(
            _file(files, source_lock["filename"], source_lock["sha256"])
        )
        if not isinstance(source_doc, dict):
            raise f05.SupplyChainError("native_source_lock_inventory_invalid")
    report = f05.load_strict_json(
        _file(files, audit_inputs["report_filename"], document["dependency_audit"]["report_sha256"])
    )
    database = f05.load_strict_json(
        _file(
            files, audit_inputs["database_status_filename"], audit_inputs["database_status_sha256"]
        )
    )
    if not isinstance(report, dict) or not isinstance(database, dict):
        raise f05.SupplyChainError("native_audit_inputs_invalid")
    audit = document["dependency_audit"]
    try:
        observed = f05.verify_sbom_and_audit(
            sbom_doc=sbom_doc,
            grype_report=report,
            grype_exit_code=audit_inputs["grype_exit_code"],
            db_status=database,
            severity_cutoff=audit["severity_cutoff"],
            mode=audit["mode"],
            now=now,
        )
    except f05.SupplyChainError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError):
        raise f05.SupplyChainError("native_inventory_or_audit_invalid") from None
    descriptor = report.get("descriptor", {}) if isinstance(report, dict) else {}
    if (
        observed["sbom_format"] != sbom["format"]
        or observed["identified_packages"] != sbom["identified_packages"]
        or observed["outcome"] != audit["outcome"]
        or observed["blocking_matches"] != audit["blocking_matches"]
        or observed["matches"] != audit["total_matches"]
        or observed["database_built_at"] != audit["database_built_at"]
        or not isinstance(descriptor, dict)
        or descriptor.get("name") != "grype"
        or descriptor.get("version") != audit["scanner_version"]
    ):
        raise f05.SupplyChainError("native_inventory_or_audit_mismatch")
    return {
        **_held(),
        "profile": "native_binary_archive/v1",
        "contract_sha256": result["contract_sha256"],
        "target": expected_target,
        "archive_sha256": artifact["sha256"],
        "archive_size_bytes": len(archive),
        "member_sha256": executable["sha256"],
        "archive_members_verified": member_count,
        "inventory_sha256": sbom["sha256"],
        "inventory_evidence_class": inventory["evidence_class"],
        "inventory_known_gaps": list(inventory["known_gaps"]),
        "audit_outcome": observed["outcome"],
        "identified_packages": observed["identified_packages"],
        "unmatchable_components": observed["unmatchable_components"],
        "source_lock_inventory_sha256": source_lock["sha256"] if source_lock is not None else None,
        "evidence_class": "offline_byte_and_contract_consistency",
    }


def verify_aggregate_contract(
    raw, *, target_inputs, expected_digest, expected_context, trusted_builder_ids, not_before, now
):
    """Require exact caller-owned target membership and reverify every target's bytes."""
    if not isinstance(expected_context, dict) or set(expected_context) != {
        "source",
        "run",
        "required_targets",
    }:
        raise f05.SupplyChainError("invalid_native_context")
    document = f05.load_strict_json(raw)
    if sha256(raw) != expected_digest:
        raise f05.SupplyChainError("digest_mismatch")
    try:
        f05._compile_schema("native_binary_archive_aggregate_v1")(document)
        assess_intake(document["intake"], expected_context=expected_context)
    except (fastjsonschema.JsonSchemaException, ValueError, TypeError, KeyError):
        raise f05.SupplyChainError("invalid_native_aggregate") from None
    if type(document["schema_version"]) is not int:
        raise f05.SupplyChainError("invalid_native_integer")
    intake = document["intake"]
    required = set(expected_context["required_targets"])
    records = {row["target"]: row for row in intake["targets"]}
    if (
        not isinstance(target_inputs, dict)
        or set(target_inputs) != required
        or set(records) != required
    ):
        raise f05.SupplyChainError("native_aggregate_target_set_mismatch")
    results = []
    for target in sorted(required):
        payload = target_inputs[target]
        if not isinstance(payload, dict) or set(payload) != {"contract", "files"}:
            raise f05.SupplyChainError("invalid_native_target_input")
        row = records[target]
        result = verify_target_contract(
            payload["contract"],
            files=payload["files"],
            expected_digest=row["target_contract_sha256"],
            expected_context={"source": expected_context["source"], "run": expected_context["run"]},
            expected_target=target,
            trusted_builder_ids=trusted_builder_ids,
            not_before=not_before,
            now=now,
        )
        if any(
            row[key] != result[key]
            for key in ("archive_sha256", "archive_size_bytes", "member_sha256", "inventory_sha256")
        ):
            raise f05.SupplyChainError("native_aggregate_binding_mismatch")
        results.append(result)
    return {
        **_held(),
        "profile": "native_binary_archive_aggregate/v1",
        "contract_sha256": sha256(raw),
        "targets_verified": sorted(required),
        "targets": results,
        "evidence_class": "offline_byte_and_contract_consistency",
        "immutable_transport_verified": False,
    }


def verify_transported_aggregate_contract(
    raw, *, target_inputs, transport_inputs, expected_transports, expected_repository_id,
    expected_provider_head_sha, expected_standards_sha, expected_digest, expected_context,
    trusted_builder_ids, not_before, now,
):
    """Compose supplied transport/profile bytes without authenticating provider facts."""
    if not f05._is_valid_commit_sha(expected_standards_sha) or len(expected_standards_sha) != 40:
        raise f05.SupplyChainError("invalid_native_standards_identity")
    result = verify_aggregate_contract(
        raw, target_inputs=target_inputs, expected_digest=expected_digest,
        expected_context=expected_context, trusted_builder_ids=trusted_builder_ids,
        not_before=not_before, now=now,
    )
    required = set(result["targets_verified"])
    if (
        not isinstance(transport_inputs, dict) or set(transport_inputs) != required
        or not isinstance(expected_transports, dict) or set(expected_transports) != required
    ):
        raise f05.SupplyChainError("native_transport_target_set_mismatch")
    intake = f05.load_strict_json(raw)["intake"]
    records = {row["target"]: row for row in intake["targets"]}
    receipts = []
    for target in sorted(required):
        supplied, expected = transport_inputs[target], expected_transports[target]
        if not isinstance(supplied, dict) or set(supplied) != {"receipt", "archive", "metadata"}:
            raise f05.SupplyChainError("invalid_native_transport_input")
        if not isinstance(expected, dict) or set(expected) != {
            "receipt_sha256", "artifact_id", "archive_sha256", "archive_bytes",
            "payload_filename", "payload_sha256", "payload_bytes",
        }:
            raise f05.SupplyChainError("invalid_native_transport_expectation")
        if type(expected["archive_bytes"]) is not int:
            raise f05.SupplyChainError("invalid_native_transport_expectation")
        receipt = f05.load_strict_json(_file(supplied, "receipt", expected["receipt_sha256"]))
        try:
            payload, observed = verify_transport(
                supplied["archive"], supplied["metadata"], artifact_id=expected["artifact_id"],
                repository_id=expected_repository_id, head_sha=expected_provider_head_sha,
                run_id=expected_context["run"]["id"], run_attempt=expected_context["run"]["attempt"],
                archive_digest=expected["archive_sha256"], payload_digest=expected["payload_sha256"],
                filename=expected["payload_filename"], expected_size=expected["payload_bytes"],
                artifact_kind="native_binary_archive",
            )
        except ValueError:
            raise f05.SupplyChainError("native_transport_invalid") from None
        observed.update({
            "standards_sha": expected_standards_sha,
            "execution_class": "github_hosted_transport_only",
            "claim_boundary": "Artifact transport only; native members, profile/aggregate, inventory, provenance and publication remain unqualified.",
        })
        if (
            not isinstance(receipt, dict) or set(receipt) != set(observed)
            or any(type(receipt[key]) is not type(value) or receipt[key] != value
                   for key, value in observed.items())
        ):
            raise f05.SupplyChainError("native_transport_receipt_mismatch")
        row = records[target]
        profile = f05.load_strict_json(target_inputs[target]["contract"])
        artifact = profile["artifacts"][0]
        if (
            observed["archive_bytes"] != expected["archive_bytes"]
            or row["artifact_id"] != observed["artifact_id"]
            or row["transport_sha256"] != observed["archive_sha256"]
            or row["archive_sha256"] != observed["payload_sha256"]
            or row["archive_size_bytes"] != observed["payload_bytes"]
            or artifact["name"] != observed["payload_filename"]
            or target_inputs[target]["files"][artifact["name"]] != payload
        ):
            raise f05.SupplyChainError("native_transport_binding_mismatch")
        receipts.append({
            "target": target, "artifact_id": observed["artifact_id"],
            "receipt_sha256": expected["receipt_sha256"],
        })
    return {
        **result,
        "transport_receipt_consistency_verified": True,
        "transport_receipts": receipts,
        "evidence_class": "offline_transport_receipt_and_profile_consistency",
    }
