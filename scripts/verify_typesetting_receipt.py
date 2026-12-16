#!/usr/bin/env python3
"""Consume a bounded UMTHESIS v1 projection and its hash-bound local artifacts.

This read-only bridge reuses the central v1 receipt validator. It verifies byte
identity and selected native metadata, not the producer, source checkout, PDF
semantics, institutional approval or rights. Uninterpreted sidecars remain
unsupported. Current UMTHESIS receipts can be consistent partial/fail results;
this consumer cannot promote either to programme acceptance.

Use an independently acquired wrapper digest, source identity, requirement/check
inventory and time window. Keep the input snapshot private and stable through
inspection. Nothing in the bundle is executed and no report is written.
"""

import argparse
import hashlib
import json
import os
import stat
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from audit_community_bootstrap import EvidenceError, directory_descriptors
from verify_receipt import (
    MAX_BYTES as MAX_RECEIPT_BYTES,
    ReceiptError,
    finite_float,
    inspect_receipt,
    matches,
    strict_pairs,
    timestamp,
    unique_names,
)

MAX_ARTIFACTS = 4096
MAX_ARTIFACT_BYTES = 32 * 1024 * 1024
MAX_BUNDLE_BYTES = 256 * 1024 * 1024
MAX_JSON_BYTES = 4 * 1024 * 1024
MAX_REQUIREMENTS = 512
BASE_CHECKS = frozenset((
    "source-and-artifact-integrity", "native-verification",
    "property-revision-binding",
))
REQUIREMENT_RESULTS = frozenset((
    "executed-pass", "executed-fail", "unexecuted", "blocked",
    "unsupported", "not-applicable", "human-review-required",
))


def require(condition, reason):
    if not condition:
        raise ReceiptError(reason)


def object_value(value):
    require(isinstance(value, dict), "native_projection_invalid")
    return value


def strict_json(raw):
    require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_JSON_BYTES, "json_size")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=strict_pairs,
                          parse_float=finite_float, parse_constant=finite_float)
    except ReceiptError:
        raise
    except (ValueError, RecursionError, UnicodeError):
        raise ReceiptError("invalid_json") from None


def relative_path(value):
    require(matches(value, r"[A-Za-z0-9._/-]{1,1024}"), "unsafe_artifact_path")
    parts = value.split("/")
    require(len(parts) <= 32 and all(part not in ("", ".", "..") and len(part) <= 255
                                    for part in parts), "unsafe_artifact_path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and str(path) == value, "unsafe_artifact_path")
    return path


def file_identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def read_regular(root_fd, relative, *, limit):
    """Capture bounded bytes through no-follow descriptors; reject link aliases."""
    path = relative_path(relative)
    descriptors = []
    parent = root_fd
    try:
        for component in path.parts[:-1]:
            parent = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             dir_fd=parent)
            descriptors.append(parent)
        descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=parent)
        descriptors.append(descriptor)
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "artifact_not_regular")
        require(0 <= before.st_size <= limit, "artifact_size")
        data = bytearray()
        while True:
            chunk = os.read(descriptor, min(65536, before.st_size - len(data) + 1))
            if not chunk:
                break
            data.extend(chunk)
            require(len(data) <= before.st_size, "artifact_changed")
        after = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        require(len(data) == before.st_size
                and file_identity(before) == file_identity(os.fstat(descriptor))
                and file_identity(before) == file_identity(after), "artifact_changed")
        return bytes(data)
    except OSError:
        raise ReceiptError("artifact_unavailable") from None
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def artifact_inventory(wrapper, receipt_path):
    entries = wrapper.get("artifacts")
    require(isinstance(entries, list) and 0 < len(entries) <= MAX_ARTIFACTS,
            "invalid_artifact_inventory")
    inventory = {}
    for entry in entries:
        entry = object_value(entry)
        name = str(relative_path(entry.get("path")))
        require(name != receipt_path and name not in inventory
                and matches(entry.get("sha256"), r"[0-9a-f]{64}"),
                "invalid_artifact_inventory")
        inventory[name] = entry["sha256"]
    return inventory


def bound_artifact(value, inventory):
    name = str(relative_path(value))
    require(name in inventory, "unbound_native_artifact")
    return name


def check_projection(wrapper, sidecar, captured, inventory, sizes, *, repository,
                     revision, tree, expected_requirements, not_before, review_by, now,
                     sidecar_path):
    """Check this native v1 projection without interpreting arbitrary sidecars."""
    require(type(sidecar.get("schema_version")) is int and sidecar["schema_version"] == 1
            and sidecar.get("artifact_kind") == "umthesis-requirement-evidence",
            "unsupported_native_projection")
    require(sidecar.get("privacy") == "internal-not-reviewer-safe",
            "unsupported_native_projection")
    for flag in ("full_programme_qualified", "institutional_approval", "blind_safe"):
        require(sidecar.get(flag) is False, "unsupported_native_claim")
    require(sidecar.get("overall_result") in ("partial", "fail")
            and sidecar["overall_result"] == wrapper["result"], "native_result_mismatch")

    identity = {"repository": repository, "revision": revision, "tree": tree}
    source = object_value(sidecar.get("source"))
    request = object_value(sidecar.get("request"))
    require(all(source.get(key) == value and request.get(key) == value
                for key, value in identity.items()) and source.get("dirty") is False,
            "native_source_mismatch")
    require(type(request.get("schema_version")) is int and request["schema_version"] == 1,
            "unsupported_native_projection")
    generated = timestamp(wrapper["generated_at"])
    require(timestamp(sidecar.get("generated_at")) == generated
            and timestamp(sidecar.get("review_by")) == review_by
            and generated <= now <= review_by, "native_freshness_mismatch")
    run = object_value(request.get("run"))
    require(timestamp(run.get("review_by")) == review_by, "native_freshness_mismatch")

    checks = {item["name"]: item for item in wrapper["checks"]}
    for item in checks.values():
        if "evidence" in item:
            require(item["evidence"] in inventory, "unbound_check_evidence")
    require(checks["source-and-artifact-integrity"]["result"] == "pass",
            "native_integrity_claim_mismatch")

    reports = {}
    for role in ("native", "properties"):
        description = object_value(sidecar.get(role))
        name = bound_artifact(description.get("artifact"), inventory)
        requested = object_value(request.get(role))
        require("artifacts/" + str(relative_path(requested.get("path"))) == name
                and requested.get("sha256") == inventory[name]
                and type(requested.get("schema_version")) is int
                and requested["schema_version"] == 1, "native_request_mismatch")
        report = object_value(strict_json(captured[name]))
        require(type(report.get("schema_version")) is int and report["schema_version"] == 1,
                "unsupported_native_projection")
        require(type(description.get("passed")) is bool
                and type(report.get("passed")) is bool
                and description["passed"] == report["passed"], "native_result_mismatch")
        reports[role] = report
    native, properties = reports["native"], reports["properties"]
    require(native.get("source_revision") == revision and native.get("source_dirty") is False,
            "native_source_mismatch")
    native_meta, property_meta = sidecar["native"], sidecar["properties"]
    require(type(native_meta.get("schema_version")) is int and native_meta["schema_version"] == 1,
            "unsupported_native_projection")
    started, finished = timestamp(native.get("started_at_utc")), timestamp(native.get("finished_at_utc"))
    require(not_before <= timestamp(run.get("not_before")) <= started <= finished <= generated
            and timestamp(native_meta.get("started_at")) == started
            and timestamp(native_meta.get("finished_at")) == finished, "native_freshness_mismatch")
    require(checks["native-verification"]["result"] == ("pass" if native["passed"] else "fail")
            and checks["native-verification"].get("evidence") == native_meta["artifact"],
            "native_result_mismatch")
    require(property_meta.get("exact_revision_execution") == "uncollected-legacy-report"
            and checks["property-revision-binding"]["result"] == "skip"
            and checks["property-revision-binding"].get("evidence") == property_meta["artifact"],
            "unsupported_property_binding")
    require(type(properties.get("seed")) is int and properties["seed"] >= 0
            and type(property_meta.get("seed")) is int
            and type(wrapper.get("seed")) is int
            and properties["seed"] == property_meta["seed"] == wrapper["seed"],
            "property_seed_mismatch")
    require(properties["passed"] or wrapper["result"] == "fail", "native_result_mismatch")

    requirements = sidecar.get("requirements")
    require(isinstance(requirements, list) and 0 < len(requirements) <= MAX_REQUIREMENTS,
            "invalid_requirement_inventory")
    results = {}
    for row in requirements:
        row = object_value(row)
        name = row.get("id")
        require(name in expected_requirements and name not in results,
                "invalid_requirement_inventory")
        require(row.get("programme_required") is True
                and row.get("expected") == "executed-pass"
                and row.get("full_requirement_qualified") is False,
                "unsupported_native_claim")
        outcome = row.get("result")
        require(outcome in REQUIREMENT_RESULTS, "unsupported_native_result")
        # A bounded executed-pass observation is still not whole-requirement acceptance.
        expected = "fail" if outcome == "executed-fail" else "skip"
        require(checks[name]["result"] == expected
                and checks[name].get("evidence") == sidecar_path, "native_result_mismatch")
        results[name] = outcome
    require(set(results) == expected_requirements, "invalid_requirement_inventory")

    declared = sidecar.get("artifacts")
    require(isinstance(declared, list) and len(declared) <= MAX_ARTIFACTS,
            "invalid_native_artifact_inventory")
    seen = set()
    for entry in declared:
        entry = object_value(entry)
        name = bound_artifact(entry.get("path"), inventory)
        require(name not in seen and entry.get("sha256") == inventory[name]
                and type(entry.get("bytes")) is int and entry["bytes"] == sizes[name],
                "native_artifact_mismatch")
        seen.add(name)
    # These two derived files belong to the central wrapper rather than its payload.
    require(seen == set(inventory) - {sidecar_path, "requirements.md"},
            "invalid_native_artifact_inventory")

    extras = sidecar.get("sidecars")
    requested_extras = request.get("sidecars")
    require(isinstance(extras, list) and isinstance(requested_extras, list)
            and len(extras) <= MAX_REQUIREMENTS and len(extras) == len(requested_extras),
            "invalid_sidecar_inventory")
    requests = {}
    for item in requested_extras:
        item = object_value(item)
        key = item.get("id")
        require(matches(key, r"[A-Za-z0-9_.-]{1,64}") and key not in requests,
                "invalid_sidecar_inventory")
        requests[key] = item
    seen_ids, seen_paths = set(), {sidecar_path, native_meta["artifact"], property_meta["artifact"]}
    required_unsupported = 0
    for item in extras:
        item = object_value(item)
        key = item.get("id")
        require(key in requests and key not in seen_ids
                and item.get("status") == "unsupported"
                and type(item.get("required")) is bool, "unsupported_native_sidecar")
        name = bound_artifact(item.get("artifact"), inventory)
        require(name not in seen_paths, "invalid_sidecar_inventory")
        wanted = requests[key]
        require(all(item.get(field) == wanted.get(field) for field in ("id", "role", "schema_version", "required"))
                and type(wanted.get("required")) is bool
                and matches(item.get("schema_version"), r"[0-9]+(?:\.[0-9]+){0,2}")
                and "artifacts/" + str(relative_path(wanted.get("path"))) == name
                and wanted.get("sha256") == inventory[name], "native_request_mismatch")
        seen_ids.add(key)
        seen_paths.add(name)
        required_unsupported += int(item["required"])
    return {
        "native_passed": native["passed"],
        "property_revision_binding": "uncollected",
        "requirement_count": len(results),
        "requirement_results": dict(sorted(Counter(results.values()).items())),
        "unsupported_sidecar_count": len(extras),
        "required_unsupported_sidecar_count": required_unsupported,
    }


def inspect_typesetting_bundle(bundle_root, *, expected_digest, repository, revision, tree,
                               required_checks, expected_requirements, not_before, review_by,
                               now, receipt_path="verification-receipt.json",
                               sidecar_path="requirement-status.json"):
    """Verify local linked bytes against caller-owned expectations; never authorize writes."""
    descriptors = []
    try:
        require(matches(tree, r"[0-9a-f]{40}"), "invalid_expected_identity")
        requirements = unique_names(expected_requirements)
        require(len(requirements) <= MAX_REQUIREMENTS
                and all(matches(name, r"[A-Z]{3}-[0-9]{2}") for name in requirements),
                "invalid_expected_requirements")
        require(BASE_CHECKS | requirements <= unique_names(required_checks),
                "invalid_expected_checks")
        require(isinstance(review_by, datetime) and isinstance(now, datetime)
                and isinstance(not_before, datetime)
                and review_by.utcoffset() is not None and now.utcoffset() is not None
                and not_before.utcoffset() is not None and not_before <= now <= review_by,
                "invalid_freshness_policy")
        require(all(hasattr(os, option) for option in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")),
                "safe_reads_unavailable")
        root = Path(bundle_root)
        require(".." not in root.parts, "unsafe_bundle_root")
        root = root.absolute()
        receipt_path, sidecar_path = str(relative_path(receipt_path)), str(relative_path(sidecar_path))
        require(receipt_path != sidecar_path, "invalid_artifact_inventory")
        descriptors = directory_descriptors(root)
        root_fd = descriptors[-1]
        raw = read_regular(root_fd, receipt_path, limit=MAX_RECEIPT_BYTES)
        central = inspect_receipt(raw, expected_digest=expected_digest, repository=repository,
                                  revision=revision, required_checks=required_checks,
                                  not_before=not_before, now=now)
        wrapper = object_value(strict_json(raw))
        inventory = artifact_inventory(wrapper, receipt_path)
        bound_artifact(sidecar_path, inventory)
        sidecar_raw = read_regular(root_fd, sidecar_path, limit=min(MAX_JSON_BYTES, MAX_ARTIFACT_BYTES))
        require(hashlib.sha256(sidecar_raw).hexdigest() == inventory[sidecar_path],
                "artifact_digest_mismatch")
        sidecar = object_value(strict_json(sidecar_raw))
        wanted = {sidecar_path}
        for role in ("native", "properties"):
            wanted.add(bound_artifact(object_value(sidecar.get(role)).get("artifact"), inventory))
        require(len(wanted) == 3, "invalid_sidecar_inventory")
        captured = {sidecar_path: sidecar_raw}
        sizes, total = {}, 0
        for name, expected in inventory.items():
            data = captured[name] if name in captured else read_regular(root_fd, name, limit=MAX_ARTIFACT_BYTES)
            total += len(data)
            require(total <= MAX_BUNDLE_BYTES, "bundle_size")
            require(hashlib.sha256(data).hexdigest() == expected, "artifact_digest_mismatch")
            sizes[name] = len(data)
            if name in wanted:
                captured[name] = data
        projection = check_projection(
            wrapper, sidecar, captured, inventory, sizes, repository=repository,
            revision=revision, tree=tree, expected_requirements=requirements,
            not_before=not_before, review_by=review_by, now=now, sidecar_path=sidecar_path,
        )
        return {
            "mode": "typesetting_linked_artifacts_only", "validation": "consistent",
            "repository": repository, "revision": revision, "tree": tree,
            "receipt_sha256": expected_digest, "native_sidecar_sha256": inventory[sidecar_path],
            "result": central["result"], "check_count": central["check_count"],
            "required_check_count": central["required_check_count"],
            "artifact_count": len(inventory), "artifact_bytes": total,
            "artifact_digests_verified": True, **projection,
            "native_semantics": "bounded_projection_only",
            "source_checkout_verified": False, "provenance_verified": False,
            "full_programme_qualified": False, "institutional_approval": False,
            "reviewer_safe": False, "write_authorized": False,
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


def main(argv=None, *, now=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle_root", type=Path)
    parser.add_argument("--sha256", required=True, help="Independent trusted central-wrapper digest")
    parser.add_argument("--repository", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--require-check", action="append", required=True)
    parser.add_argument("--requirement-id", action="append", required=True)
    parser.add_argument("--not-before", required=True)
    parser.add_argument("--review-by", required=True, help="Independently expected freshness deadline")
    parser.add_argument("--receipt", default="verification-receipt.json")
    parser.add_argument("--sidecar", default="requirement-status.json")
    args = parser.parse_args(argv)
    try:
        result = inspect_typesetting_bundle(
            args.bundle_root, expected_digest=args.sha256, repository=args.repository,
            revision=args.revision, tree=args.tree, required_checks=args.require_check,
            expected_requirements=args.requirement_id, not_before=timestamp(args.not_before),
            review_by=timestamp(args.review_by), now=now if now is not None else datetime.now(UTC),
            receipt_path=args.receipt, sidecar_path=args.sidecar,
        )
    except ReceiptError as error:
        print(json.dumps({"mode": "typesetting_linked_artifacts_only", "result": "invalid",
                          "reason": str(error), "provenance_verified": False,
                          "full_programme_qualified": False, "write_authorized": False}))
        return 2
    print(json.dumps(result))
    return 0 if result["result"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

