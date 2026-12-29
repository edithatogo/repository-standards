#!/usr/bin/env python3
"""Prepare and verify the public inert SBOM qualification; never install packages."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import dependency_snapshot as snapshot


def prepare(directory: Path, source_sha: str) -> None:
    snapshot.require(re.fullmatch(r"[0-9a-f]{40}", source_sha) is not None, "invalid_canary_source")
    directory = snapshot.new_directory(directory)
    fixture = {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
               "components": [{"type": "library", "name": "log4j-core", "version": "2.14.1",
                               "purl": "pkg:maven/org.apache.logging.log4j/log4j-core@2.14.1"}]}
    snapshot.write_json(directory / "fixture.cdx.json", fixture)
    snapshot.write_json(directory / "qualification-input.json", {
        "source_sha": source_sha, "started_monotonic": time.monotonic(),
        "fixture_sha256": hashlib.sha256(snapshot.canonical(fixture)).hexdigest(),
        "classification": "public_package_metadata_only", "packages_installed": False,
    })


def verify(directory: Path, source_sha: str, first_exit: str, second_exit: str) -> dict:
    directory = snapshot._path(directory)
    inputs = snapshot.read_json(directory / "qualification-input.json")
    snapshot.require(inputs["source_sha"] == source_sha and first_exit == "0" and second_exit == "1", "canary_gate_mismatch")
    acquisition = snapshot.read_json(directory / "acquisition.json")
    digest = acquisition["snapshot_sha256"]
    manifest = snapshot.validate_snapshot(directory / "snapshot", digest)
    profile = snapshot.load_profile()
    receipts = []
    normalized = []
    for name, mode, purpose, outcome in (("first", "advisory", "current", "findings"),
                                         ("second", "enforce", "replay", "blocked")):
        run = directory / name
        receipt = snapshot.read_json(run / "policy.json")
        snapshot.require(receipt["execution"] == "completed" and receipt["outcome"] == outcome
                         and receipt["mode"] == mode and receipt["purpose"] == purpose
                         and receipt["source_sha"] == source_sha and receipt["snapshot_sha256"] == digest
                         and receipt["inventory_sha256"] == inputs["fixture_sha256"]
                         and receipt["inventory_scope"] == "qualification-fixture"
                         and receipt["identified_packages"] == 1 and receipt["blocking_matches"] > 0
                         and receipt["scanner_exit_code"] == 2 and receipt["network_isolated"] is True
                         and receipt["current_exposure"] == (purpose == "current")
                         and receipt["release_authorized"] is False and receipt["artifact_binding_verified"] is False
                         and receipt["reachability"] == "unknown" and receipt["inventory_completeness"] == "unknown",
                         "canary_receipt_mismatch")
        raw = snapshot.read_json(run / "report.json", profile["limits"]["report_bytes"])
        snapshot.verify_policy_receipt(receipt, raw, {
            "tool": manifest["tool"], "tool_sha256": profile["grype_binary_sha256"],
            "database_sha256": manifest["installed"]["6/vulnerability.db"]["sha256"],
            "config_sha256": manifest["config_sha256"], "profile_sha256": manifest["profile_sha256"],
        })
        expected = {"snapshot_sha256": digest, "inventory_sha256": inputs["fixture_sha256"],
                    "config_sha256": manifest["config_sha256"], **snapshot.normalized_findings(raw)}
        actual = snapshot.read_json(run / "normalized-results.json", profile["limits"]["report_bytes"])
        snapshot.require(actual == expected and len(actual["matches"]) == receipt["matches"], "canary_native_projection_mismatch")
        for file, key in (("report.json", "report_sha256"), ("normalized-results.json", "normalized_results_sha256")):
            snapshot.require(snapshot.file_identity(run / file, profile["limits"]["report_bytes"])["sha256"] == receipt[key],
                             "canary_report_digest_mismatch")
        normalized.append(receipt["normalized_results_sha256"])
        receipts.append(receipt)
    original_digest = snapshot.file_identity(directory / "first/policy.json", snapshot.MAX_JSON)["sha256"]
    snapshot.require(normalized[0] == normalized[1] and receipts[0]["assessed_at"] == receipts[1]["assessed_at"]
                     and receipts[1].get("replay_of_receipt_sha256") == original_digest
                     and receipts[1].get("original_result_reproduced") is True, "canary_replay_mismatch")
    observations = [acquisition, *receipts]
    result = {"schema_version": 1, "source_sha": source_sha, "scope": "public_inert_sbom_fixture",
              "snapshot_sha256": digest, "database_archive_sha256": manifest["files"]["database.archive"]["sha256"],
              "database_sha256": receipts[0]["database_sha256"], "database_built": manifest["database"]["built"],
              "snapshot_retained_bytes": manifest["retained_bytes"], "fixture_sha256": inputs["fixture_sha256"],
              "tool": manifest["tool"], "network_denied_evaluations": 2, "normalized_repeat_equal": True,
              "normalized_results_sha256": normalized[0], "identified_packages": 1,
              "matches": receipts[0]["matches"], "blocking_matches": receipts[0]["blocking_matches"],
              "native_findings_exit": 2, "advisory_gate_exit": 0, "enforced_gate_exit": 1,
              "replay_is_current_exposure": False, "release_authorized": False, "consumer_rollout_verified": False,
              "acquisition_seconds": acquisition["elapsed_seconds"],
              "evaluation_seconds": [item["elapsed_seconds"] for item in receipts],
              "sampled_peak_file_bytes": max(item["sampled_peak_file_bytes"] for item in observations),
              "peak_child_rss_kib": max(item["peak_child_rss_kib"] for item in observations),
              "peak_parent_rss_kib": max(item["peak_parent_rss_kib"] for item in observations),
              "elapsed_seconds_before_artifact_upload": round(time.monotonic() - inputs["started_monotonic"], 3),
              "resource_scope": "Stage/native-loop file samples and wrapper/largest-child RSS; not total runner peaks."}
    snapshot.write_json(directory / "qualification.json", result)
    return result


def main() -> int:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "verify"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--first-exit", default="")
    parser.add_argument("--second-exit", default="")
    args = parser.parse_args()
    try:
        if args.operation == "prepare":
            prepare(args.directory, args.source_sha)
        else:
            result = verify(args.directory, args.source_sha, args.first_exit, args.second_exit)
            print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError):
        print("Dependency snapshot qualification failed; retained evidence requires review", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
