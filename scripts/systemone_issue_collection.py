"""Export and replay the frozen D03 diagnostic using bounded local saved bytes.

No transport, model invocation, execution admission or provenance attestation is
provided. Source revisions and execution origins are caller declarations. File
digests establish byte association only, including for claimed runtime receipts.
"""

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from models_lang_decisions.contract import (
    ContractError, canonical_bytes, decode_object, request_bytes,
)

from issue_triage_native import MAX_SAVED_RESPONSE_BYTES
from issue_triage_rerank import MAX_RESPONSE_BYTES as MAX_RERANK_BYTES
from issue_triage_rerank import prepare_native
from systemone_issue_benchmark import (
    CohortError, build_cohort, evaluate_native, requests_for_native,
)


ROOT = Path(__file__).resolve().parent.parent
MAX_COLLECTION_BYTES = 2 * 1048576
MAX_INDEX_BYTES = 262144
MAX_RECEIPT_BYTES = 1048576
SOURCE_FILES = (
    "scripts/systemone_issue_collection.py", "scripts/systemone_issue_benchmark.py",
    "scripts/issue_triage_native.py", "scripts/issue_triage_rerank.py",
    "scripts/issue_triage.py", "scripts/decision_systemone.py",
    "scripts/paired_maintenance_evaluation.py", "scripts/issue_reranker_assets.py",
    "tooling/decision-native-assets.sha256",
)
CONTROLS = ("bug_missing", "native_duplicate", "stale", "privacy_hold")
FAILURES = ("invalid", "unavailable", "refused")
ORIGINS = ("authored_test_fixture", "caller_supplied_unverified", "claimed_native_execution")


class CollectionError(ValueError):
    """Fixed diagnostic without caller-controlled content."""


def _need(condition, reason):
    if not condition:
        raise CollectionError(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    try:
        return canonical_bytes(value)
    except (ContractError, TypeError, ValueError, RecursionError):
        raise CollectionError("invalid_json_object") from None


def _flags():
    return {"model_executed": False, "model_calls": 0, "inference_authorized": False,
            "execution_provenance_verified": False, "input_provenance_verified": False,
            "independent_labels_verified": False, "promotion_authorized": False,
            "write_authorized": False, "qualification_status": "unqualified"}


def _read(path, maximum):
    """Read a bounded plain file without following its final symlink."""
    try:
        path = Path(path)
        _need(not path.is_symlink(), "file_not_plain")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            _need(stat.S_ISREG(info.st_mode), "file_not_plain")
            _need(0 < info.st_size <= maximum, "file_size")
            raw = stream.read(maximum + 1)
        _need(0 < len(raw) <= maximum, "file_size")
        return raw
    except OSError:
        raise CollectionError("file_unavailable") from None


def _read_json(path, maximum):
    try:
        return decode_object(_read(path, maximum), maximum)
    except (ContractError, TypeError, ValueError, RecursionError):
        raise CollectionError("invalid_json_file") from None


def export_collection(identity, *, source_revision):
    """Freeze exact request wire strings; keep case metadata outside model text.

    source_revision is a declaration, not an authenticated checkout identity.
    Listed source-file hashes describe local bytes and are checked on replay.
    """
    _need(type(source_revision) is str
          and re.fullmatch(r"[0-9a-f]{40}", source_revision), "source_revision")
    try:
        cohort = build_cohort()
        prepared = requests_for_native(identity)
    except (CohortError, ContractError, KeyError, TypeError, ValueError):
        raise CollectionError("native_preparation") from None
    cases = cohort["cases"]
    controls = [key for key in cases if key not in prepared]
    requests = {}
    for key, plan in prepared.items():
        wire = request_bytes(plan["request"])
        requests[key] = {
            "request_utf8": wire.decode("utf-8"), "request_sha256": plan["request_sha256"],
            "snapshot_sha256": plan["snapshot_sha256"], "policy_sha256": plan["policy_sha256"],
            "native_identity_sha256": plan["native_identity_sha256"],
            "question_count": len(plan["request"]["questions"]),
            "candidate_count": len(cases[key]["snapshot"]["candidates"]),
        }
        _need(_sha(wire) == plan["request_sha256"], "request_wire_binding")
    counts = {"cases": len(cases), "requests": len(requests),
              "questions": sum(row["question_count"] for row in requests.values()),
              "controls": len(controls),
              "candidate_pairs": sum(row["candidate_count"] for row in requests.values())}
    _need(counts == {"cases": 14, "requests": 10, "questions": 111,
                     "controls": 4, "candidate_pairs": 1}
          and set(controls) == set(CONTROLS), "d03_denominators")
    body = {"schema_version": 1, "evidence_kind": "d03_native_request_collection",
            "scope": "synthetic", "fixture_sha256": cohort["fixture_sha256"],
            "label_origin": cohort["label_origin"], "native_identity": dict(identity),
            "source_revision": source_revision, "source_revision_verified": False,
            "source_files": {name: _sha(_read(ROOT / name, MAX_COLLECTION_BYTES))
                             for name in SOURCE_FILES},
            "counts": counts, "controls": controls, "requests": requests, **_flags()}
    result = {**body, "collection_sha256": _sha(_canonical(body))}
    _need(len(_canonical(result)) <= MAX_COLLECTION_BYTES, "collection_size")
    return result


def validate_collection(collection):
    """Recompute current source/fixture/wire bindings, without authenticating Git."""
    _need(type(collection) is dict, "collection_object")
    raw = _canonical(collection)
    _need(len(raw) <= MAX_COLLECTION_BYTES, "collection_size")
    expected = export_collection(collection.get("native_identity"),
                                 source_revision=collection.get("source_revision"))
    _need(raw == _canonical(expected), "collection_binding")
    return expected


def _check_records(records, expected, maximum):
    _need(type(records) is dict and records.keys() <= expected.keys(), "record_inventory")
    for key, record in records.items():
        _need(type(record) is dict, "record_fields")
        status = record.get("status")
        fields = {"status", "request_sha256"} | ({"response"} if status == "response" else set())
        _need(set(record) == fields and status in ("response", *FAILURES), "record_fields")
        _need(record["request_sha256"] == expected[key]["request_sha256"], "record_request_binding")
        if status == "response":
            _need(type(record["response"]) is bytes and 0 < len(record["response"]) <= maximum,
                  "saved_response_size")


def _record_digest(records):
    summaries = {}
    for key, row in records.items():
        summaries[key] = {"status": row["status"], "request_sha256": row["request_sha256"]}
        if row["status"] == "response":
            summaries[key]["saved_response_sha256"] = _sha(row["response"])
    return _sha(_canonical(summaries))


def prepare_reranks(collection, decision_records):
    """Prepare only second-stage work recomputed from valid saved decisions."""
    frozen = validate_collection(collection)
    _check_records(decision_records, frozen["requests"], MAX_SAVED_RESPONSE_BYTES)
    report = evaluate_native(decision_records, {}, identity=frozen["native_identity"])
    cases = build_cohort()["cases"]
    requests, blocked = {}, {}
    for key, row in report["case_results"].items():
        if row["rerank_status"] == "blocked":
            blocked[key] = row["rerank"]["reason"]
        elif row["rerank_status"] == "missing":
            state = cases[key]["snapshot"]
            prepared = prepare_native(state, state, decision_records[key]["response"],
                                      identity=frozen["native_identity"])
            _need(prepared["disposition"] == "prepared", "rerank_preparation_changed")
            requests[key] = {"request": prepared["request"],
                             "request_sha256": prepared["request_sha256"],
                             "candidate_pairs": prepared["max_candidate_pairs"]}
    return {"schema_version": 1, "evidence_kind": "d03_saved_decision_rerank_plan",
            "collection_sha256": frozen["collection_sha256"],
            "decision_records_sha256": _record_digest(decision_records),
            "eligible_cases": report["arms"]["decision_plus_reranker"]["reranker"]["eligible_cases"],
            "prepared_candidate_pairs": sum(row["candidate_pairs"] for row in requests.values()),
            "requests": requests, "blocked": blocked,
            "case_statuses": {key: {name: row[name] for name in ("decision_status", "rerank_status")}
                              for key, row in report["case_results"].items()}, **_flags()}


def _artifact(root, binding, maximum, used):
    _need(type(binding) is dict and set(binding) == {"path", "bytes", "sha256"}, "artifact_fields")
    name = binding["path"]
    _need(type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", name),
          "artifact_path")
    _need(name not in used, "repeated_artifact")
    used.add(name)
    _need(type(binding["bytes"]) is int and 0 < binding["bytes"] <= maximum, "artifact_size")
    _need(type(binding["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", binding["sha256"]),
          "artifact_digest")
    raw = _read(root / name, maximum)
    _need(len(raw) == binding["bytes"] and _sha(raw) == binding["sha256"], "artifact_binding")
    return raw


def import_records(collection, index, artifact_root, *, stage="decision", decision_records=None):
    """Bind local saved bytes to expected requests; preserve missing inventory.

    Return existing benchmark records plus a separate import receipt. An origin
    of claimed_native_execution requires a byte-bound receipt file, whose claims
    are not authenticated or interpreted here. Only flat, plain artifact files
    under the explicitly supplied root are read. No files are written.
    """
    frozen = validate_collection(collection)
    _need(stage in ("decision", "reranker"), "index_stage")
    if stage == "decision":
        _need(decision_records is None, "unexpected_decision_records")
        expected, maximum = frozen["requests"], MAX_SAVED_RESPONSE_BYTES
    else:
        _need(decision_records is not None, "decision_records_required")
        expected = prepare_reranks(frozen, decision_records)["requests"]
        maximum = MAX_RERANK_BYTES
    fields = {"schema_version", "evidence_kind", "collection_sha256", "stage",
              "record_origin", "execution_receipt", "records"}
    _need(type(index) is dict and set(index) == fields, "index_fields")
    _need(len(_canonical(index)) <= MAX_INDEX_BYTES, "index_size")
    _need(type(index["schema_version"]) is int and index["schema_version"] == 1
          and index["evidence_kind"] == "d03_saved_record_index" and index["stage"] == stage
          and index["collection_sha256"] == frozen["collection_sha256"], "index_binding")
    _need(index["record_origin"] in ORIGINS, "record_origin")
    claimed = index["record_origin"] == "claimed_native_execution"
    _need((index["execution_receipt"] is not None) == claimed, "execution_receipt_required")
    inventory = index["records"]
    _need(type(inventory) is dict and inventory.keys() <= expected.keys(), "record_inventory")
    try:
        root = Path(artifact_root)
        _need(not root.is_symlink() and root.is_dir(), "artifact_root")
        root = root.resolve(strict=True)
    except (OSError, TypeError, ValueError, RuntimeError):
        raise CollectionError("artifact_root") from None
    used, records, artifacts = set(), {}, {}
    if claimed:
        _artifact(root, index["execution_receipt"], MAX_RECEIPT_BYTES, used)
    for key, row in inventory.items():
        _need(type(row) is dict, "record_fields")
        status = row.get("status")
        fields = {"status", "request_sha256"} | ({"artifact"} if status == "response" else set())
        _need(set(row) == fields and status in ("response", *FAILURES), "record_fields")
        _need(row["request_sha256"] == expected[key]["request_sha256"], "record_request_binding")
        records[key] = {"status": status, "request_sha256": row["request_sha256"]}
        if status == "response":
            records[key]["response"] = _artifact(root, row["artifact"], maximum, used)
            artifacts[key] = dict(row["artifact"])
    _check_records(records, expected, maximum)
    return {"records": records, "receipt": {
        "schema_version": 1, "evidence_kind": "d03_saved_record_import",
        "collection_sha256": frozen["collection_sha256"], "stage": stage,
        "index_sha256": _sha(_canonical(index)), "index_digest_kind": "canonical_index_object",
        "records_sha256": _record_digest(records), "record_origin": index["record_origin"],
        "execution_receipt": dict(index["execution_receipt"]) if claimed else None,
        "response_artifacts": artifacts, "artifact_bytes_verified": True,
        "verified_artifacts": len(used), "records_digest_kind": "canonical_saved_record_bindings",
        "present_records": len(records), "absent_records": len(expected) - len(records), **_flags(),
    }}


def replay_collection(collection, decision_records, rerank_records):
    """Replay the same underlying cases; never convert a replay into execution."""
    frozen = validate_collection(collection)
    plan = prepare_reranks(frozen, decision_records)
    _check_records(rerank_records, plan["requests"], MAX_RERANK_BYTES)
    return {"schema_version": 1, "evidence_kind": "d03_saved_collection_replay",
            "collection_sha256": frozen["collection_sha256"],
            "decision_records_sha256": _record_digest(decision_records),
            "rerank_records_sha256": _record_digest(rerank_records),
            "evaluation": evaluate_native(decision_records, rerank_records,
                                          identity=frozen["native_identity"]), **_flags()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="Export exact frozen native requests without inference")
    export.add_argument("--identity", type=Path, required=True)
    export.add_argument("--source-revision", required=True)
    for name in ("prepare-reranks", "replay"):
        command = commands.add_parser(name, help="Import bounded local files and recompute existing policy")
        command.add_argument("--collection", type=Path, required=True)
        command.add_argument("--decision-index", type=Path, required=True)
        command.add_argument("--artifacts", type=Path, required=True)
        if name == "replay":
            command.add_argument("--rerank-index", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            result = export_collection(_read_json(args.identity, MAX_INDEX_BYTES),
                                       source_revision=args.source_revision)
        else:
            collection = _read_json(args.collection, MAX_COLLECTION_BYTES)
            decisions = import_records(collection, _read_json(args.decision_index, MAX_INDEX_BYTES), args.artifacts)
            imports = {"decision": decisions["receipt"]}
            if args.command == "prepare-reranks":
                result = prepare_reranks(collection, decisions["records"])
            else:
                reranks = {}
                if args.rerank_index:
                    imported = import_records(collection, _read_json(args.rerank_index, MAX_INDEX_BYTES),
                                              args.artifacts, stage="reranker", decision_records=decisions["records"])
                    reranks, imports["reranker"] = imported["records"], imported["receipt"]
                result = replay_collection(collection, decisions["records"], reranks)
            result["imports"] = imports
    except (CollectionError, CohortError, ContractError, OSError, TypeError, ValueError, RecursionError):
        print(json.dumps({"schema_version": 1, "status": "invalid", "reason": "collection_unverified", **_flags()}))
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=True, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
