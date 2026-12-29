"""Prepare the fixed D03 Liquid bundle and native preflight without inference.

This adapter has no transport, invoker, admission or execution-mode option.
Saved file hashes bind bytes; declared source/runtime identities are not
authenticated execution evidence. The four zero-request controls stay excluded.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

import models_lang_decisions as native_package
from models_lang_decisions import contract as native_contract
from models_lang_decisions import cpu_admission as native_cpu_admission
from models_lang_decisions import runner as native_runner
from models_lang_decisions.contract import (
    MAX_REQUEST_BYTES, ContractError, canonical_bytes, decode_object, request_bytes,
    validate_bundle,
)

from systemone_issue_collection import MAX_COLLECTION_BYTES, CollectionError, validate_collection


PROTOCOL_ID = "d03-liquid-native-collection-preflight-v1"
ARTIFACT_NAMES = ("collection.json", "protocol.json", "bundle.json", "preflight.json", "manifest.json")
MAX_ARTIFACT_BYTES = 2 * 1048576
MAX_ARTIFACT_SET_BYTES = 8 * 1048576
NATIVE_REFERENCE = {
    "repository": "edithatogo/models_lang",
    "revision": "195c374eb6cdc585dcfae538a4bd41f3bc308fe8",
    "tree": "409d6754d6d7b9431671f04d5b8a5fe2bc8ffa62",
    "canonical_package_sha256": "e330ed4b9a75084535cdc317c3ce2389402475df15eb2f65376fd563f206bcea",
}
NATIVE_MODULE_SHA256 = {
    "__init__.py": "b68e447f4ae850306a3741aac6a164945e0becbac6af3d04fe0cda461725531c",
    "contract.py": "6c609bbb03a8cd9c11990f2f3f495d6c84760a7b428a0c5c1326f7d01502ca89",
    "runner.py": "960f5061878525a7237483c2d4914df9d068c6531420920011fa3703ef8d7cf2",
    "cpu_admission.py": "ebfb2291064f4d41e288c549e1004f1e43ce85740b5c4b0065ab118e5984c398",
}


class ExecutionBundleError(ValueError):
    """Fixed local diagnostic, without input content or private paths."""


def _need(condition, reason):
    if not condition:
        raise ExecutionBundleError(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _flags():
    return {"execution_enabled": False, "model_executed": False, "model_calls": 0,
            "inference_authorized": False, "execution_provenance_verified": False,
            "source_provenance_verified": False, "independent_labels_verified": False,
            "promotion_authorized": False, "write_authorized": False,
            "qualification_status": "unqualified", "tokenization_verified": False,
            "complete_input_tokens": None, "resource_fit": "unknown"}


def _read(path, maximum):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(Path(path), flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        _need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "plain_file_required")
        _need(0 < info.st_size <= maximum, "file_size")
        raw = stream.read(maximum + 1)
    _need(len(raw) == info.st_size and len(raw) <= maximum, "file_size")
    return raw


def _metadata_file(value):
    raw = canonical_bytes(value) + b"\n"
    _need(len(raw) <= MAX_ARTIFACT_BYTES, "artifact_size")
    return raw


def _native_identity():
    _need(native_package.__version__ == "0.2.0", "native_contract_version")
    modules = {"__init__.py": native_package, "contract.py": native_contract,
               "runner.py": native_runner, "cpu_admission.py": native_cpu_admission}
    observed = {name: _sha(_read(module.__file__, MAX_ARTIFACT_BYTES))
                for name, module in modules.items()}
    _need(observed == NATIVE_MODULE_SHA256, "native_contract_module_bytes")
    return {"distribution": "models-lang-decisions", "version": "0.2.0",
            "module_sha256": observed, "module_bytes_verified": True,
            "source_reference": dict(NATIVE_REFERENCE), "package_bytes_verified": False,
            "source_provenance_verified": False}


def _binding(raw):
    return {"bytes": len(raw), "sha256": _sha(raw), "digest_kind": "exact_file_bytes"}


def prepare_execution_bundle(collection):
    """Return five fixed filename-to-bytes artifacts; invoke no model or transport.

    The collection file uses canonical metadata serialization plus a newline.
    Its request_utf8 strings remain unchanged. The native bundle instead uses
    order-preserving serialization, including nested questions and options.
    """
    frozen = validate_collection(collection)
    identity = frozen["native_identity"]
    _need(identity.get("score_semantics") == "liquid_lfm3_median", "native_profile_required")
    native = _native_identity()
    adapter = {"path": "scripts/systemone_issue_execution_bundle.py",
               "sha256": _sha(_read(Path(__file__), MAX_ARTIFACT_BYTES)),
               "digest_kind": "exact_source_file_bytes", "source_provenance_verified": False}
    collection_raw = _metadata_file(frozen)
    collection_file_sha = _sha(collection_raw)
    rows = []
    for case_id, row in frozen["requests"].items():
        wire = row["request_utf8"].encode("utf-8")
        request = decode_object(wire, MAX_REQUEST_BYTES)
        _need(request_bytes(request) == wire and _sha(wire) == row["request_sha256"],
              "request_wire_identity")
        rows.append({"case_id": case_id, "request_sha256": row["request_sha256"],
                     **{key: row[key] for key in ("snapshot_sha256", "policy_sha256",
                                                 "native_identity_sha256")},
                     "request": request})
    _need(len(rows) == 10 and sum(len(row["request"]["questions"]) for row in rows) == 111
          and not set(frozen["controls"]) & {row["case_id"] for row in rows}, "d03_inventory")
    protocol = {
        "schema_version": 1, "evidence_kind": "d03_native_preflight_protocol",
        "protocol_id": PROTOCOL_ID, "data_class": "synthetic",
        "fixture": "collection.json", "fixture_sha256": collection_file_sha,
        "collection_sha256": frozen["collection_sha256"],
        "collection_digest_kind": "canonical_collection_metadata_without_self_digest",
        "collection_file_sha256": collection_file_sha,
        "consumer_fixture_sha256": frozen["fixture_sha256"],
        "consumer_source_revision": frozen["source_revision"], "source_revision_verified": False,
        "native_identity": dict(identity), "native_identity_provenance": "caller_declaration",
        "expected_requests": 10, "expected_questions": 111,
        "request_order": [row["case_id"] for row in rows],
        "excluded_controls": list(frozen["controls"]), "candidate_pairs": 1,
        "label_origin": frozen["label_origin"], "adapter": adapter, "native_contract": native,
        **_flags(),
    }
    protocol_raw = _metadata_file(protocol)
    protocol_file_sha = _sha(protocol_raw)
    bundle = validate_bundle({
        "schema_version": 2, "evidence_kind": "native_decision_request_bundle",
        "protocol_id": PROTOCOL_ID, "protocol_sha256": protocol_file_sha,
        "fixture_sha256": collection_file_sha, "candidate_id": identity["model_id"],
        "checkpoint_revision": identity["checkpoint_revision"],
        "model_alias": identity["model_alias"], "score_semantics": identity["score_semantics"],
        "data_class": "synthetic", "requests": rows,
    })
    bundle_raw = request_bytes(bundle) + b"\n"
    _need(len(bundle_raw) <= MAX_ARTIFACT_BYTES, "artifact_size")
    saved_bundle = validate_bundle(decode_object(bundle_raw, MAX_ARTIFACT_BYTES))
    for row in saved_bundle["requests"]:
        _need(request_bytes(row["request"]) == frozen["requests"][row["case_id"]]["request_utf8"].encode(),
              "saved_request_wire_identity")
    bundle_file_sha = _sha(bundle_raw)
    preflight = native_runner.run_bundle(
        saved_bundle, invoke=None, execution_mode="preflight",
        runtime={"declared_reference_sha256": identity["runtime_sha256"],
                 "actual_runtime_verified": False},
        provenance={"bundle_sha256": bundle_file_sha, "bundle_digest_kind": "exact_bundle_file_bytes",
                    "collection_file_sha256": collection_file_sha,
                    "collection_sha256": frozen["collection_sha256"],
                    "consumer_fixture_sha256": frozen["fixture_sha256"],
                    "consumer_source_revision": frozen["source_revision"],
                    "source_revision_verified": False, "adapter": adapter, "native_contract": native},
    )
    _need(preflight["execution_mode"] == "preflight" and preflight["inference_executed"] is False
          and preflight["attempted_requests"] == preflight["valid_responses"] == 0
          and len(preflight["records"]) == 10, "native_preflight_only")
    for record, row in zip(preflight["records"], rows):
        _need(record["case_id"] == row["case_id"]
              and record["request_sha256"] == row["request_sha256"]
              and record["status"] == "error" and record["error"] == "preflight_only"
              and all(record.get(key) is None for key in ("response", "raw_response", "normalized", "latency_ms")),
              "native_preflight_record")
    artifacts = {"collection.json": collection_raw, "protocol.json": protocol_raw,
                 "bundle.json": bundle_raw, "preflight.json": _metadata_file(preflight)}
    manifest = {
        "schema_version": 1, "evidence_kind": "d03_native_preflight_artifact_manifest",
        "status": "prepared_offline", "protocol_id": PROTOCOL_ID,
        "collection_sha256": frozen["collection_sha256"],
        "collection_digest_kind": "canonical_collection_metadata_without_self_digest",
        "collection_file_sha256": collection_file_sha,
        "consumer_fixture_sha256": frozen["fixture_sha256"],
        "native_fixture_sha256": collection_file_sha,
        "protocol_file_sha256": protocol_file_sha, "bundle_file_sha256": bundle_file_sha,
        "counts": dict(frozen["counts"]), "source_revision_verified": False,
        "adapter": adapter, "native_contract": native,
        "files": {name: _binding(raw) for name, raw in artifacts.items()},
        "manifest_self_digest_included": False, **_flags(),
    }
    artifacts["manifest.json"] = _metadata_file(manifest)
    _need(tuple(artifacts) == ARTIFACT_NAMES and sum(map(len, artifacts.values())) <= MAX_ARTIFACT_SET_BYTES,
          "artifact_inventory")
    return artifacts


def _write_artifacts(directory, artifacts):
    """Reserve a fresh directory; manifest is the last exclusively written file."""
    directory = Path(directory).absolute()
    _need(tuple(artifacts) == ARTIFACT_NAMES and all(type(raw) is bytes
          and 0 < len(raw) <= MAX_ARTIFACT_BYTES for raw in artifacts.values())
          and sum(map(len, artifacts.values())) <= MAX_ARTIFACT_SET_BYTES, "artifact_inventory")
    for path in (directory, *directory.parents):
        _need(not path.is_symlink(), "output_directory")
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name in ARTIFACT_NAMES:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(directory / name, flags, 0o600), "wb") as stream:
            stream.write(artifacts[name])
            stream.flush()
            os.fsync(stream.fileno())
    descriptor = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        collection = decode_object(_read(args.collection, MAX_COLLECTION_BYTES), MAX_COLLECTION_BYTES)
        artifacts = prepare_execution_bundle(collection)
        _write_artifacts(args.output_directory, artifacts)
        result = {"schema_version": 1, "status": "prepared_offline", "protocol_id": PROTOCOL_ID,
                  "manifest_file_sha256": _sha(artifacts["manifest.json"]),
                  "files": {name: _binding(raw) for name, raw in artifacts.items()}, **_flags()}
    except (ExecutionBundleError, CollectionError, ContractError, OSError, ValueError, TypeError,
            KeyError, RecursionError):
        print(json.dumps({"schema_version": 1, "status": "invalid",
                          "reason": "issue_execution_bundle_unverified", **_flags()}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
