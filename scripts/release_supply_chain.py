#!/usr/bin/env python3
"""Offline F05 release supply-chain contract assembler and verifier.

Reuses existing repository-standards helpers for SBOM validation, Grype
vulnerability evaluation, immutable release asset selection, GitHub Actions SHA
pin validation, strict JSON/timestamp parsing, and hosted attestation delegation.

Offline contract verification checks schema, digest binding, provenance claims,
reproducibility accounting, and publication-separation rules. It never
establishes cryptographic provenance, a SLSA build level, or write/publish
authority without independent hosted verification.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import stat
from pathlib import Path

import fastjsonschema
from action_dependency_update import PIN as ACTION_SHA_PIN
from attested_evidence import AttestationError, authenticate_bytes
from grype_scan import (
    MAX_DB_AGE_HOURS,
    SEVERITIES,
    inventory_summary,
    validate_database,
)
from grype_scan import (
    TOOLS as GRYPE_TOOLS,
)
from grype_scan import (
    evaluate as evaluate_grype,
)
from policy_validation_primitives import (
    PolicyValidationError,
    assert_closed_gate_prerequisites,
    require_bool,
    require_hex_sha40,
    require_immutable_ref,
    require_nonbool_int,
    require_nonempty_str,
)
from released_sbom import select_asset as select_release_sbom_asset
from verify_receipt import ReceiptError, finite_float, matches, strict_pairs, timestamp

MAX_BYTES = 1024 * 1024
SCHEMA = Path(__file__).resolve().parents[1] / "schemas/release-supply-chain-v1.schema.json"
REPO_PATTERN = r"[A-Za-z0-9][A-Za-z0-9-]{0,99}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}"
SOURCE_URI_PATTERN = rf"https://github\.com/{REPO_PATTERN}"
SHA256_PATTERN = r"[0-9a-f]{64}"
BUILDER_URI_PATTERN = r"https://[^\s]{1,512}"
LOCAL_ACTION_PATTERN = r"\./[A-Za-z0-9_./-]{1,250}"
PR_TRIGGERS = frozenset({"pull_request", "pull_request_target"})
DEFAULT_HOSTED_GATES = (
    "live_release_tag_and_build",
    "hosted_sigstore_oidc_attestation",
    "hosted_grype_release_rescan",
    "downstream_canary_verification",
)


class SupplyChainError(ValueError):
    """Fixed reason code without untrusted contract or CLI content."""


def _parse_timestamp(value: object) -> dt.datetime:
    try:
        return timestamp(value)
    except ReceiptError:
        raise SupplyChainError("invalid_timestamp") from None


def _is_valid_commit_sha(value: object) -> bool:
    if not isinstance(value, str):
        return False
    if len(value) == 40:
        try:
            require_hex_sha40(value, "source_sha", reject_all_zero=True)
        except PolicyValidationError:
            return False
        return True
    return matches(value, SHA256_PATTERN) and bool(value.strip("0"))


def validate_immutable_toolchain_ref(ref: object) -> str:
    """Validate toolchain.immutable_ref against an explicit allowlist of immutable pin formats."""
    try:
        return require_immutable_ref(ref, "toolchain.immutable_ref")
    except PolicyValidationError:
        raise SupplyChainError("mutable_toolchain_reference") from None


def load_strict_json(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise SupplyChainError("contract_size")
    try:
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=strict_pairs,
            parse_float=finite_float,
            parse_constant=finite_float,
        )
    except ReceiptError as exc:
        raise SupplyChainError(str(exc)) from None
    except (UnicodeError, ValueError, RecursionError):
        raise SupplyChainError("invalid_json") from None
    return data


def _compile_schema(schema_profile: str = "release_supply_chain_v1"):
    profiles = {
        "release_supply_chain_v1": SCHEMA,
        "native_binary_archive_v1": SCHEMA.with_name("native-binary-archive-v1.schema.json"),
        "native_binary_archive_aggregate_v1": SCHEMA.with_name("native-binary-archive-aggregate-v1.schema.json"),
    }
    if not isinstance(schema_profile, str) or schema_profile not in profiles:
        raise SupplyChainError("unknown_schema_profile")
    try:
        schema = json.loads(profiles[schema_profile].read_text(encoding="utf-8"))
        references = {}
        if schema_profile != "release_supply_chain_v1":
            # Native profiles reuse fixed local field contracts, never a caller's URI.
            for filename in ("release-supply-chain-v1.schema.json", "native-archive-intake-v1.schema.json"):
                uri = "https://github.com/edithatogo/repository-standards/schemas/" + filename
                references[uri] = json.loads(SCHEMA.with_name(filename).read_text(encoding="utf-8"))
        for document in (schema, *references.values()):
            for ref in re.findall(r'"\$ref"\s*:\s*"([^\"]*)"', json.dumps(document)):
                if not ref.startswith("#") and ref.split("#", 1)[0] not in references:
                    raise SupplyChainError("remote_schema_reference")

        def resolve_local(uri):
            if uri not in references:
                raise SupplyChainError("remote_schema_reference")
            return references[uri]

        return fastjsonschema.compile(schema, handlers={"https": resolve_local}, use_default=False)
    except SupplyChainError:
        raise
    except (OSError, ValueError, RecursionError, fastjsonschema.JsonSchemaException):
        raise SupplyChainError("schema_validation_failed") from None


def _detect_sbom_format(document: dict) -> str:
    if document.get("bomFormat") == "CycloneDX":
        return "cyclonedx"
    if str(document.get("spdxVersion", "")).startswith("SPDX-"):
        return "spdx"
    if isinstance(document.get("schema"), dict) and "artifacts" in document:
        return "syft"
    raise SupplyChainError("invalid_sbom_inventory")


def verify_sbom_and_audit(
    *,
    sbom_doc: dict,
    grype_report: dict,
    grype_exit_code: int,
    db_status: dict,
    severity_cutoff: str,
    mode: str,
    now: dt.datetime,
    go_main_module: str = "",
) -> dict:
    """Validate SBOM inventory, Grype DB freshness, and Grype outcome via grype_scan."""
    if severity_cutoff not in SEVERITIES[1:] or mode not in ("advisory", "enforce"):
        raise SupplyChainError("invalid_audit_policy")
    try:
        sbom_format = _detect_sbom_format(sbom_doc) if isinstance(sbom_doc, dict) else ""
        if not sbom_format:
            raise ValueError("invalid sbom")
        inv = inventory_summary(sbom_doc, go_main_module)
    except (ValueError, TypeError, SupplyChainError):
        raise SupplyChainError("invalid_sbom_inventory") from None
    try:
        db_age = validate_database(db_status, now=now)
    except (ValueError, TypeError):
        raise SupplyChainError("invalid_vulnerability_db") from None
    try:
        verdict = evaluate_grype(grype_report, grype_exit_code, severity_cutoff, mode)
    except (ValueError, TypeError):
        raise SupplyChainError("vulnerability_policy_invalid") from None
    return {
        "sbom_format": sbom_format,
        "identified_packages": inv["identified_packages"],
        "unmatchable_components": inv["unmatchable_components"],
        "database_age_hours": db_age,
        "database_built_at": db_status["built"],
        **verdict,
    }


def verify_released_sbom_asset(release: dict, filename: str) -> dict:
    """Validate immutable published release SBOM asset metadata via released_sbom."""
    try:
        return select_release_sbom_asset(release, filename)
    except (ValueError, TypeError, KeyError):
        raise SupplyChainError("invalid_release_sbom_asset") from None


def authenticate_release_artifact(
    raw: bytes,
    *,
    expected_digest: str,
    producer_repository: str,
    producer_revision: str,
    workflow: str,
    expected_run_id: int | None = None,
    expected_run_attempt: int | None = None,
) -> dict:
    """Delegate cryptographic attestation verification to attested_evidence."""
    try:
        return authenticate_bytes(
            raw,
            expected_digest=expected_digest,
            producer_repository=producer_repository,
            producer_revision=producer_revision,
            workflow=workflow,
            expected_run_id=expected_run_id,
            expected_run_attempt=expected_run_attempt,
        )
    except AttestationError as exc:
        raise SupplyChainError(str(exc)) from None


def check_pinned_action_references(action_refs: list[str] | tuple[str, ...]) -> dict:
    """Verify every external GitHub Action reference uses an immutable 40-hex SHA pin."""
    if not isinstance(action_refs, (list, tuple)):
        raise SupplyChainError("invalid_action_references")
    unpinned: list[str] = []
    for ref in action_refs:
        try:
            require_nonempty_str(ref, "action_ref")
        except PolicyValidationError:
            raise SupplyChainError("invalid_action_references") from None
        if ref != ref.strip() or not ref.isprintable():
            raise SupplyChainError("invalid_action_references")
        if matches(ref, LOCAL_ACTION_PATTERN):
            segments = ref[2:].split("/")
            if ref.endswith("/") or any(seg in ("", ".", "..") for seg in segments):
                unpinned.append(ref)
            continue
        if ACTION_SHA_PIN.fullmatch(ref) is None:
            unpinned.append(ref)
            continue
        repo_part, sha_part = ref.rsplit("@", 1)
        if not sha_part.strip("0") or any(seg in ("", ".", "..") for seg in repo_part.split("/")):
            unpinned.append(ref)
    return {
        "all_actions_sha_pinned": len(unpinned) == 0,
        "checked_count": len(action_refs),
        "unpinned_references": unpinned,
    }


def compare_reproducible_builds(
    build_digests: list[str] | tuple[str, ...],
    known_nondeterminism: list[str] | tuple[str, ...] | None = None,
) -> dict:
    """Compare >=2 build digests and require documented causes for any divergence."""
    if (
        not isinstance(build_digests, (list, tuple))
        or len(build_digests) < 2
        or any(not matches(d, SHA256_PATTERN) for d in build_digests)
    ):
        raise SupplyChainError("invalid_reproducibility_evidence")
    if known_nondeterminism is not None and not isinstance(known_nondeterminism, (list, tuple)):
        raise SupplyChainError("invalid_reproducibility_evidence")
    notes = list(known_nondeterminism or [])
    for note in notes:
        try:
            require_nonempty_str(note, "known_nondeterminism")
        except PolicyValidationError:
            raise SupplyChainError("invalid_reproducibility_evidence") from None
    unique = set(build_digests)
    if len(unique) == 1:
        return {
            "status": "reproducible",
            "reproducible": True,
            "build_count": len(build_digests),
            "unique_digests": len(unique),
            "known_nondeterminism": notes,
        }
    if not notes:
        raise SupplyChainError("undocumented_build_nondeterminism")
    return {
        "status": "nondeterministic_documented",
        "reproducible": False,
        "build_count": len(build_digests),
        "unique_digests": len(unique),
        "known_nondeterminism": notes,
    }


def verify_provenance_envelope(
    *,
    provenance: dict,
    artifacts: list[dict],
    expected_source_uri: str,
    expected_source_sha: str,
    trusted_builder_ids: set[str] | tuple[str, ...] | list[str],
    now: dt.datetime,
    hosted_attestation_verified: bool = False,
) -> dict:
    """Enforce provenance negative controls and forbid unsupported SLSA claims."""
    if provenance.get("source_uri") != expected_source_uri:
        raise SupplyChainError("source_uri_mismatch")
    if provenance.get("source_digest") != expected_source_sha:
        raise SupplyChainError("source_digest_mismatch")
    if provenance.get("builder_id") not in set(trusted_builder_ids):
        raise SupplyChainError("builder_id_mismatch")

    signing_status = provenance.get("signing_status")
    if signing_status in ("unsigned", "tampered"):
        raise SupplyChainError("provenance_unsigned_or_tampered")
    if provenance.get("trust_revoked") is True or signing_status == "revoked_trust":
        raise SupplyChainError("signing_trust_revoked")
    if signing_status == "expired_trust":
        raise SupplyChainError("signing_trust_expired")
    not_before_raw = provenance.get("trust_not_before")
    not_after_raw = provenance.get("trust_not_after")
    trust_nb = _parse_timestamp(not_before_raw) if not_before_raw is not None else None
    trust_na = _parse_timestamp(not_after_raw) if not_after_raw is not None else None
    if trust_nb is not None and trust_na is not None and trust_nb > trust_na:
        raise SupplyChainError("signing_trust_expired")
    if trust_nb is not None and now < trust_nb:
        raise SupplyChainError("signing_trust_expired")
    if trust_na is not None and now > trust_na:
        raise SupplyChainError("signing_trust_expired")

    artifact_pairs = [(item["name"], item["sha256"]) for item in artifacts]
    subject_pairs = [(item["name"], item["sha256"]) for item in provenance["subject_digests"]]
    if (
        len({name for name, _ in artifact_pairs}) != len(artifact_pairs)
        or len({name for name, _ in subject_pairs}) != len(subject_pairs)
        or set(artifact_pairs) != set(subject_pairs)
    ):
        raise SupplyChainError("artifact_substitution")

    slsa_claim = provenance.get("slsa_level_claim", "none")
    hosted_ok = hosted_attestation_verified is True and signing_status == "verified_hosted"
    if slsa_claim != "none" and not hosted_ok:
        raise SupplyChainError("unsupported_slsa_level_claim")
    if signing_status == "verified_hosted" and not hosted_attestation_verified:
        raise SupplyChainError("unsupported_slsa_level_claim")

    return {
        "provenance_verified": hosted_ok,
        "signing_status": signing_status,
        "slsa_level_claim": slsa_claim,
        "subject_count": len(subject_pairs),
    }


def check_publication_authorization(
    publication: dict,
    *,
    dependency_audit_outcome: str,
    provenance_verified: bool,
    source_ref: str = "",
) -> dict:
    """Enforce build/validation separation from publication and explicit authorization."""
    if publication.get("stage_separated_from_validation") is not True:
        raise SupplyChainError("publication_not_separated")

    trigger = publication["trigger_event"]
    target_channel = publication["target_channel"]
    dry_run = publication["dry_run"]
    publish_authorized = publication["publish_authorized"]
    explicit_auth = publication["explicit_authorization"]
    role = publication["authorizer_role"]

    if (trigger in PR_TRIGGERS or source_ref.startswith("refs/pull/")) and (
        publish_authorized or not dry_run or target_channel != "none"
    ):
        raise SupplyChainError("untrusted_pr_publication")

    live_publish = (not dry_run and target_channel != "none") or publish_authorized
    if live_publish:
        if not explicit_auth or role == "none":
            raise SupplyChainError("missing_explicit_authorization")
        if dependency_audit_outcome in ("blocked", "error"):
            raise SupplyChainError("audit_blocks_publication")
        if not provenance_verified:
            raise SupplyChainError("unverified_provenance_blocks_publication")

    return {
        "stage_separated_from_validation": True,
        "dry_run": dry_run,
        "publish_authorized": bool(publish_authorized),
        "target_channel": target_channel,
    }


def _check_strict_integers(data: dict) -> None:
    try:
        require_nonbool_int(data.get("schema_version"), "schema_version")
        for item in data["artifacts"]:
            require_nonbool_int(item["size_bytes"], "artifacts.size_bytes")
        require_nonbool_int(data["sbom"]["identified_packages"], "sbom.identified_packages")
        audit = data["dependency_audit"]
        require_nonbool_int(audit["blocking_matches"], "dependency_audit.blocking_matches")
        require_nonbool_int(audit["total_matches"], "dependency_audit.total_matches")
    except PolicyValidationError:
        raise SupplyChainError("schema_validation_failed") from None


def _check_audit_consistency(audit: dict, now: dt.datetime, verified_at: dt.datetime) -> None:
    built_at = _parse_timestamp(audit["database_built_at"])
    try:
        db_age = validate_database({"built": audit["database_built_at"], "valid": True}, now=now)
    except ValueError:
        raise SupplyChainError("invalid_vulnerability_db") from None
    if db_age > MAX_DB_AGE_HOURS:
        raise SupplyChainError("invalid_vulnerability_db")
    recorded_age = audit["database_age_hours"]
    if recorded_age > MAX_DB_AGE_HOURS:
        raise SupplyChainError("invalid_vulnerability_db")
    if built_at <= verified_at:
        age_at_verify = (verified_at - built_at).total_seconds() / 3600.0
        if abs(recorded_age - age_at_verify) > 0.25:
            raise SupplyChainError("invalid_vulnerability_db")
    blocking = audit["blocking_matches"]
    total = audit["total_matches"]
    outcome = audit["outcome"]
    mode = audit["mode"]
    if blocking > total:
        raise SupplyChainError("audit_outcome_mismatch")
    if outcome == "pass" and (total != 0 or blocking != 0):
        raise SupplyChainError("audit_outcome_mismatch")
    if outcome == "blocked" and (mode != "enforce" or blocking == 0):
        raise SupplyChainError("audit_outcome_mismatch")
    if outcome == "findings" and (total == 0 or (mode == "enforce" and blocking > 0)):
        raise SupplyChainError("audit_outcome_mismatch")


def verify_release_contract(
    raw: bytes,
    *,
    expected_digest: str,
    expected_repository: str,
    expected_source_uri: str,
    expected_source_sha: str,
    trusted_builder_ids: list[str] | tuple[str, ...] | set[str],
    not_before: dt.datetime,
    now: dt.datetime,
    hosted_attestation_verified: bool = False,
    schema_profile: str = "release_supply_chain_v1",
) -> dict:
    """Validate an F05 release supply-chain contract against independently trusted context."""
    if schema_profile not in ("release_supply_chain_v1", "native_binary_archive_v1"):
        raise SupplyChainError("unknown_schema_profile")
    try:
        require_bool(hosted_attestation_verified, "hosted_attestation_verified")
    except PolicyValidationError:
        raise SupplyChainError("invalid_trusted_context") from None
    if schema_profile == "native_binary_archive_v1":
        # Native v1 is an offline contract profile even when a caller supplies True.
        hosted_attestation_verified = False
    if (
        not matches(expected_digest, SHA256_PATTERN)
        or not matches(expected_repository, REPO_PATTERN)
        or not matches(expected_source_uri, SOURCE_URI_PATTERN)
        or expected_source_uri != f"https://github.com/{expected_repository}"
        or not _is_valid_commit_sha(expected_source_sha)
        or not isinstance(trusted_builder_ids, (list, tuple, set))
        or not trusted_builder_ids
        or any(not matches(b, BUILDER_URI_PATTERN) for b in trusted_builder_ids)
    ):
        raise SupplyChainError("invalid_trusted_context")
    if (
        not isinstance(not_before, dt.datetime)
        or not isinstance(now, dt.datetime)
        or not_before.utcoffset() is None
        or now.utcoffset() is None
        or not_before > now
    ):
        raise SupplyChainError("invalid_freshness_policy")
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise SupplyChainError("contract_size")
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_digest:
        raise SupplyChainError("digest_mismatch")

    data = load_strict_json(raw)
    validate = _compile_schema(schema_profile)
    try:
        validate(data)
    except fastjsonschema.JsonSchemaException:
        raise SupplyChainError("schema_validation_failed") from None
    _check_strict_integers(data)

    if data["repository"] != expected_repository:
        raise SupplyChainError("repository_mismatch")
    if data["source"]["repository_uri"] != expected_source_uri:
        raise SupplyChainError("source_uri_mismatch")
    if data["source"]["commit_sha"] != expected_source_sha:
        raise SupplyChainError("source_digest_mismatch")
    validate_immutable_toolchain_ref(data["toolchain"]["immutable_ref"])

    verified_at = _parse_timestamp(data["verification"]["verified_at"])
    if not not_before <= verified_at <= now:
        raise SupplyChainError("outside_freshness_window")
    freshness_checked = _parse_timestamp(
        data["pinned_actions_monitoring"]["dependency_freshness_checked_at"]
    )
    if freshness_checked > now:
        raise SupplyChainError("outside_freshness_window")

    audit = data["dependency_audit"]
    _check_audit_consistency(audit, now, verified_at)

    provenance_result = verify_provenance_envelope(
        provenance=data["provenance"],
        artifacts=data["artifacts"],
        expected_source_uri=expected_source_uri,
        expected_source_sha=expected_source_sha,
        trusted_builder_ids=trusted_builder_ids,
        now=now,
        hosted_attestation_verified=hosted_attestation_verified,
    )

    repro = data["reproducibility"]
    if repro["status"] != "not_compared":
        compared = compare_reproducible_builds(
            repro["build_digests"], repro["known_nondeterminism"]
        )
        if compared["status"] != repro["status"]:
            raise SupplyChainError("invalid_reproducibility_evidence")
        if repro["status"] == "reproducible":
            artifact_hashes = {item["sha256"] for item in data["artifacts"]}
            if repro["build_digests"][0] not in artifact_hashes:
                raise SupplyChainError("invalid_reproducibility_evidence")
    elif len(set(repro["build_digests"])) > 1 and not repro["known_nondeterminism"]:
        raise SupplyChainError("undocumented_build_nondeterminism")

    pinning = data["pinned_actions_monitoring"]
    if pinning["all_actions_sha_pinned"] != (len(pinning["unpinned_references"]) == 0):
        raise SupplyChainError("pinned_actions_mismatch")

    verification = data["verification"]
    if verification["mode"] == "hosted_attested" and not hosted_attestation_verified:
        raise SupplyChainError("unsupported_slsa_level_claim")
    if verification["mode"] == "offline_contract_only" and not [
        gate for gate in verification["hosted_gates_open"] if gate.strip()
    ]:
        raise SupplyChainError("missing_open_hosted_gates")
    if verification["status"] == "pass":
        pass_gates = {
            "hosted_attestation_verified": hosted_attestation_verified,
            "verification_mode_hosted_attested": verification["mode"] == "hosted_attested",
            "provenance_verified": provenance_result["provenance_verified"],
            "signing_status_verified_hosted": provenance_result["signing_status"] == "verified_hosted",
            "hosted_gates_closed": not bool(verification["hosted_gates_open"]),
            "dependency_audit_clear": audit["outcome"] not in ("blocked", "error"),
            "all_actions_sha_pinned": pinning["all_actions_sha_pinned"],
        }
        try:
            assert_closed_gate_prerequisites(
                pass_gates,
                required_gates=(
                    "hosted_attestation_verified",
                    "verification_mode_hosted_attested",
                    "provenance_verified",
                    "signing_status_verified_hosted",
                    "hosted_gates_closed",
                    "dependency_audit_clear",
                    "all_actions_sha_pinned",
                ),
                closed_statuses=(),
            )
        except PolicyValidationError:
            raise SupplyChainError("verification_status_mismatch") from None
    if verification["mode"] == "hosted_attested":
        try:
            assert_closed_gate_prerequisites(
                provenance_result,
                required_gates=("provenance_verified",),
                closed_statuses=(),
            )
        except PolicyValidationError:
            raise SupplyChainError("verification_status_mismatch") from None

    pub_result = check_publication_authorization(
        data["publication"],
        dependency_audit_outcome=audit["outcome"],
        provenance_verified=provenance_result["provenance_verified"],
        source_ref=data["source"]["ref"],
    )

    return {
        "contract_sha256": digest,
        "repository": data["repository"],
        "release_tag": data["release_tag"],
        "archetype": data["archetype"],
        "mode": verification["mode"],
        "status": verification["status"],
        "audit_outcome": audit["outcome"],
        "reproducibility_status": repro["status"],
        "all_actions_sha_pinned": pinning["all_actions_sha_pinned"],
        "slsa_level_claim": provenance_result["slsa_level_claim"],
        "hosted_attestation_verified": provenance_result["provenance_verified"],
        "publish_authorized": pub_result["publish_authorized"],
        "hosted_gates_open": list(verification["hosted_gates_open"]),
        "write_authorized": False,
    }


def _normalize_target_parts(path: Path, error_code: str) -> tuple[str, tuple[str, ...]]:
    raw = str(path)
    if not raw or "\x00" in raw or raw.endswith("/"):
        raise SupplyChainError(error_code)
    if any(part == ".." for part in path.parts):
        raise SupplyChainError(error_code)
    target = path if path.is_absolute() else Path(os.path.join(Path.cwd(), path))
    parts = tuple(part for part in target.parts[1:] if part != ".")
    if not target.anchor or not parts:
        raise SupplyChainError(error_code)
    return target.anchor, parts


def _open_regular_nofollow(path: Path, *, error_code: str = "artifact_unavailable") -> tuple[int, os.stat_result]:
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise SupplyChainError(error_code)
    anchor, parts = _normalize_target_parts(path, error_code)
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
    try:
        cur_fd = os.open(anchor, dir_flags)
    except OSError:
        raise SupplyChainError(error_code) from None
    try:
        for part in parts[:-1]:
            try:
                nxt_fd = os.open(part, dir_flags, dir_fd=cur_fd)
            except OSError:
                raise SupplyChainError(error_code) from None
            os.close(cur_fd)
            cur_fd = nxt_fd
        try:
            file_fd = os.open(parts[-1], file_flags, dir_fd=cur_fd)
        except OSError:
            raise SupplyChainError(error_code) from None
    finally:
        os.close(cur_fd)
    try:
        st = os.fstat(file_fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise SupplyChainError(error_code)
        return file_fd, st
    except BaseException:
        os.close(file_fd)
        raise


def _read_regular_bytes(
    path: Path,
    *,
    max_bytes: int | None = None,
    error_code: str = "artifact_unavailable",
    size_error_code: str = "contract_size",
) -> bytes:
    fd, st = _open_regular_nofollow(path, error_code=error_code)
    try:
        if max_bytes is not None and st.st_size > max_bytes:
            raise SupplyChainError(size_error_code)
        chunks: list[bytes] = []
        total = 0
        while True:
            to_read = 65_536 if max_bytes is None else min(65_536, max_bytes + 1 - total)
            chunk = os.read(fd, to_read)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if max_bytes is not None and total > max_bytes:
                raise SupplyChainError(size_error_code)
        if total == 0:
            raise SupplyChainError(error_code)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _file_sha256(path: Path) -> tuple[str, int]:
    fd, _ = _open_regular_nofollow(path, error_code="artifact_unavailable")
    try:
        digest = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(fd, 65_536)
            if not chunk:
                break
            digest.update(chunk)
            total += len(chunk)
        if total == 0:
            raise SupplyChainError("artifact_unavailable")
        return digest.hexdigest(), total
    finally:
        os.close(fd)


def _write_new_regular_nofollow(path: Path, data: bytes) -> None:
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise SupplyChainError("output_unsafe")
    anchor, parts = _normalize_target_parts(path, "output_unsafe")
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        cur_fd = os.open(anchor, dir_flags)
    except OSError:
        raise SupplyChainError("output_unsafe") from None
    try:
        for part in parts[:-1]:
            try:
                nxt_fd = os.open(part, dir_flags, dir_fd=cur_fd)
            except FileNotFoundError:
                try:
                    os.mkdir(part, 0o755, dir_fd=cur_fd)
                    nxt_fd = os.open(part, dir_flags, dir_fd=cur_fd)
                except OSError:
                    raise SupplyChainError("output_unsafe") from None
            except OSError:
                raise SupplyChainError("output_unsafe") from None
            os.close(cur_fd)
            cur_fd = nxt_fd
        try:
            out_fd = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=cur_fd)
        except FileExistsError:
            raise SupplyChainError("output_exists") from None
        except OSError:
            raise SupplyChainError("output_unsafe") from None
    finally:
        os.close(cur_fd)
    try:
        view = memoryview(data)
        written = 0
        while written < len(view):
            n = os.write(out_fd, view[written:])
            if n <= 0:
                raise SupplyChainError("output_unsafe")
            written += n
    finally:
        os.close(out_fd)


def assemble_release_evidence(
    *,
    repository: str,
    release_tag: str,
    archetype: str,
    source_sha: str,
    source_ref: str,
    toolchain: dict,
    artifact_paths: list[Path],
    sbom_path: Path,
    grype_report_path: Path,
    grype_exit_code: int,
    db_status_path: Path,
    severity_cutoff: str,
    mode: str,
    builder_id: str,
    rollback: dict,
    action_refs: list[str],
    publication: dict,
    build_digests: list[str] | None = None,
    known_nondeterminism: list[str] | None = None,
    now: dt.datetime | None = None,
    go_main_module: str = "",
) -> dict:
    """Assemble an offline v1 release supply-chain contract from concrete local files."""
    if not matches(repository, REPO_PATTERN) or not _is_valid_commit_sha(source_sha):
        raise SupplyChainError("invalid_trusted_context")
    if not artifact_paths:
        raise SupplyChainError("artifact_unavailable")
    if not isinstance(publication, dict):
        raise SupplyChainError("invalid_publication_metadata")
    if now is not None and (not isinstance(now, dt.datetime) or now.utcoffset() is None):
        raise SupplyChainError("invalid_freshness_policy")

    observed = now if now is not None else dt.datetime.now(dt.UTC)
    observed_iso = observed.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    artifacts = []
    subjects = []
    seen_names: set[str] = set()
    for path in artifact_paths:
        item_path = Path(path)
        if item_path.name in seen_names:
            raise SupplyChainError("artifact_substitution")
        seen_names.add(item_path.name)
        digest, size = _file_sha256(item_path)
        artifacts.append(
            {
                "name": item_path.name,
                "kind": archetype,
                "sha256": digest,
                "size_bytes": size,
            }
        )
        subjects.append({"name": item_path.name, "sha256": digest})

    sbom_bytes = _read_regular_bytes(Path(sbom_path), max_bytes=MAX_BYTES)
    report_bytes = _read_regular_bytes(Path(grype_report_path), max_bytes=MAX_BYTES)
    db_bytes = _read_regular_bytes(Path(db_status_path), max_bytes=MAX_BYTES)
    sbom_sha = hashlib.sha256(sbom_bytes).hexdigest()
    report_sha = hashlib.sha256(report_bytes).hexdigest()

    sbom_doc = load_strict_json(sbom_bytes)
    grype_report = load_strict_json(report_bytes)
    db_status = load_strict_json(db_bytes)

    audit = verify_sbom_and_audit(
        sbom_doc=sbom_doc,
        grype_report=grype_report,
        grype_exit_code=grype_exit_code,
        db_status=db_status,
        severity_cutoff=severity_cutoff,
        mode=mode,
        now=observed,
        go_main_module=go_main_module,
    )
    pinning = check_pinned_action_references(action_refs)
    if build_digests:
        repro_res = compare_reproducible_builds(build_digests, known_nondeterminism)
        if repro_res["status"] == "reproducible":
            artifact_hashes = {item["sha256"] for item in artifacts}
            if build_digests[0] not in artifact_hashes:
                raise SupplyChainError("invalid_reproducibility_evidence")
        reproducibility = {
            "status": repro_res["status"],
            "build_digests": list(build_digests),
            "known_nondeterminism": list(repro_res["known_nondeterminism"]),
        }
    else:
        if known_nondeterminism is not None and not isinstance(known_nondeterminism, (list, tuple)):
            raise SupplyChainError("invalid_reproducibility_evidence")
        reproducibility = {
            "status": "not_compared",
            "build_digests": [],
            "known_nondeterminism": list(known_nondeterminism or []),
        }

    # Offline assembly never certifies SLSA levels or authorizes live publication.
    status = "fail" if audit["outcome"] in ("blocked", "error") or not pinning["all_actions_sha_pinned"] else "held"
    pub = dict(publication)
    pub["publish_authorized"] = False

    source_uri = f"https://github.com/{repository}"
    contract = {
        "schema_version": 1,
        "repository": repository,
        "release_tag": release_tag,
        "archetype": archetype,
        "source": {
            "repository_uri": source_uri,
            "commit_sha": source_sha,
            "ref": source_ref,
        },
        "toolchain": toolchain,
        "artifacts": artifacts,
        "sbom": {
            "format": audit["sbom_format"],
            "filename": Path(sbom_path).name,
            "sha256": sbom_sha,
            "identified_packages": audit["identified_packages"],
            "claim_boundary": "resolved package inventory validated via grype_scan; not runtime completeness or reachability",
        },
        "dependency_audit": {
            "scanner": "grype",
            "scanner_version": GRYPE_TOOLS["grype"]["version"],
            "mode": mode,
            "severity_cutoff": severity_cutoff,
            "outcome": audit["outcome"],
            "blocking_matches": audit["blocking_matches"],
            "total_matches": audit["matches"],
            "database_built_at": audit["database_built_at"],
            "database_age_hours": audit["database_age_hours"],
            "report_sha256": report_sha,
        },
        "provenance": {
            "predicate_type": "https://slsa.dev/provenance/v1",
            "builder_id": builder_id,
            "source_uri": source_uri,
            "source_digest": source_sha,
            "subject_digests": subjects,
            "signing_status": "unverified_offline",
            "slsa_level_claim": "none",
            "trust_revoked": False,
        },
        "reproducibility": reproducibility,
        "publication": pub,
        "rollback": rollback,
        "pinned_actions_monitoring": {
            "all_actions_sha_pinned": pinning["all_actions_sha_pinned"],
            "dependency_freshness_checked_at": observed_iso,
            "unpinned_references": pinning["unpinned_references"],
        },
        "verification": {
            "mode": "offline_contract_only",
            "status": status,
            "verified_at": observed_iso,
            "claim_boundary": "offline contract and digest consistency only; hosted OIDC/Sigstore attestation and live release rescan remain open",
            "hosted_gates_open": list(DEFAULT_HOSTED_GATES),
        },
    }
    validate = _compile_schema()
    try:
        validate(contract)
    except fastjsonschema.JsonSchemaException:
        raise SupplyChainError("schema_validation_failed") from None
    validate_immutable_toolchain_ref(contract["toolchain"]["immutable_ref"])
    return contract


def main(argv: list[str] | None = None, *, now: dt.datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    verify_cmd = sub.add_parser("verify", help="Verify an F05 release supply-chain contract JSON.")
    verify_cmd.add_argument("contract", type=Path)
    verify_cmd.add_argument("--sha256", required=True)
    verify_cmd.add_argument("--repository", required=True)
    verify_cmd.add_argument("--source-uri", required=True)
    verify_cmd.add_argument("--source-sha", required=True)
    verify_cmd.add_argument("--trusted-builder", action="append", required=True)
    verify_cmd.add_argument("--not-before", required=True)
    verify_cmd.add_argument("--hosted-attestation-verified", action="store_true", default=False)

    assemble_cmd = sub.add_parser("assemble", help="Assemble an offline F05 release contract JSON.")
    assemble_cmd.add_argument("--repository", required=True)
    assemble_cmd.add_argument("--release-tag", required=True)
    assemble_cmd.add_argument("--archetype", required=True)
    assemble_cmd.add_argument("--source-sha", required=True)
    assemble_cmd.add_argument("--source-ref", required=True)
    assemble_cmd.add_argument("--toolchain-json", type=Path, required=True)
    assemble_cmd.add_argument("--artifact", type=Path, action="append", required=True)
    assemble_cmd.add_argument("--sbom", type=Path, required=True)
    assemble_cmd.add_argument("--grype-report", type=Path, required=True)
    assemble_cmd.add_argument("--grype-exit-code", type=int, required=True)
    assemble_cmd.add_argument("--db-status", type=Path, required=True)
    assemble_cmd.add_argument("--severity-cutoff", choices=SEVERITIES[1:], default="critical")
    assemble_cmd.add_argument("--mode", choices=("advisory", "enforce"), default="enforce")
    assemble_cmd.add_argument("--builder-id", required=True)
    assemble_cmd.add_argument("--rollback-json", type=Path, required=True)
    assemble_cmd.add_argument("--publication-json", type=Path, required=True)
    assemble_cmd.add_argument("--action-ref", action="append", default=[])
    assemble_cmd.add_argument("--build-digest", action="append", default=[])
    assemble_cmd.add_argument("--nondeterminism-note", action="append", default=[])
    assemble_cmd.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)
    observed = now if now is not None else dt.datetime.now(dt.UTC)
    if args.command == "verify":
        try:
            raw = _read_regular_bytes(
                args.contract,
                max_bytes=MAX_BYTES,
                error_code="contract_unavailable",
                size_error_code="contract_size",
            )
            result = verify_release_contract(
                raw,
                expected_digest=args.sha256,
                expected_repository=args.repository,
                expected_source_uri=args.source_uri,
                expected_source_sha=args.source_sha,
                trusted_builder_ids=args.trusted_builder,
                not_before=_parse_timestamp(args.not_before),
                now=observed,
                hosted_attestation_verified=args.hosted_attestation_verified,
            )
        except (OSError, SupplyChainError) as error:
            print(
                json.dumps(
                    {
                        "mode": "offline_contract_only",
                        "status": "invalid",
                        "reason": str(error) if isinstance(error, SupplyChainError) else "contract_unavailable",
                        "hosted_attestation_verified": False,
                        "publish_authorized": False,
                        "write_authorized": False,
                    }
                )
            )
            return 2
        print(json.dumps(result))
        return 0 if result["status"] == "pass" else 1

    if args.command == "assemble":
        try:
            if os.path.lexists(args.output):
                raise SupplyChainError("output_exists")
            contract = assemble_release_evidence(
                repository=args.repository,
                release_tag=args.release_tag,
                archetype=args.archetype,
                source_sha=args.source_sha,
                source_ref=args.source_ref,
                toolchain=load_strict_json(_read_regular_bytes(args.toolchain_json, max_bytes=MAX_BYTES)),
                artifact_paths=args.artifact,
                sbom_path=args.sbom,
                grype_report_path=args.grype_report,
                grype_exit_code=args.grype_exit_code,
                db_status_path=args.db_status,
                severity_cutoff=args.severity_cutoff,
                mode=args.mode,
                builder_id=args.builder_id,
                rollback=load_strict_json(_read_regular_bytes(args.rollback_json, max_bytes=MAX_BYTES)),
                action_refs=args.action_ref,
                publication=load_strict_json(_read_regular_bytes(args.publication_json, max_bytes=MAX_BYTES)),
                build_digests=args.build_digest or None,
                known_nondeterminism=args.nondeterminism_note or None,
                now=observed,
            )
            rendered = (json.dumps(contract, indent=2, sort_keys=True) + "\n").encode("utf-8")
            _write_new_regular_nofollow(args.output, rendered)
            print(
                json.dumps(
                    {
                        "mode": contract["verification"]["mode"],
                        "status": contract["verification"]["status"],
                        "contract_sha256": hashlib.sha256(rendered).hexdigest(),
                        "hosted_attestation_verified": False,
                        "publish_authorized": False,
                        "write_authorized": False,
                    }
                )
            )
            return 1 if contract["verification"]["status"] == "fail" else 0
        except (OSError, SupplyChainError) as error:
            print(
                json.dumps(
                    {
                        "mode": "offline_contract_only",
                        "status": "invalid",
                        "reason": str(error) if isinstance(error, SupplyChainError) else "contract_unavailable",
                        "hosted_attestation_verified": False,
                        "publish_authorized": False,
                        "write_authorized": False,
                    }
                )
            )
            return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
