"""Offline D03 collection boundaries; fabricated saved bytes are never observations."""

import copy
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from models_lang_decisions.contract import request_bytes

from issue_triage_rerank import prepare_native
from systemone_issue_benchmark import build_cohort, requests_for_native
from systemone_issue_collection import (
    CollectionError, export_collection, import_records, main, prepare_reranks,
    replay_collection, validate_collection,
)
from test_issue_triage_native_rerank import MEDIAN_IDENTITY, native_envelope
from test_issue_triage_rerank import saved_response


SOURCE = "3008994c03eb57472baa63f842b61853dad8ae0f"


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.identity = dict(MEDIAN_IDENTITY)
        self.collection = export_collection(self.identity, source_revision=SOURCE)
        self.cases = build_cohort()["cases"]
        self.requests = requests_for_native(self.identity)
        for target in ("models_lang_decisions.runner.local_transport",
                       "models_lang_decisions.runner.run_bundle",
                       "local_agent_maintenance.run_agent"):
            self.enterContext(mock.patch(target, side_effect=AssertionError("collection invoked a model")))

    def artifact(self, name, raw):
        (self.root / name).write_bytes(raw)
        return {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def index(self, records=None, stage="decision", origin="authored_test_fixture", receipt=None):
        return {"schema_version": 1, "evidence_kind": "d03_saved_record_index",
                "collection_sha256": self.collection["collection_sha256"], "stage": stage,
                "record_origin": origin, "execution_receipt": receipt, "records": records or {}}

    def decision(self, key, *, duplicate=False):
        raw = native_envelope(self.cases[key]["snapshot"], self.identity, duplicate=duplicate)
        return {"status": "response", "request_sha256": self.requests[key]["request_sha256"],
                "artifact": self.artifact(key + ".json", raw)}, raw

    def imported(self, index, **kwargs):
        return import_records(self.collection, index, self.root, **kwargs)

    def test_export_preserves_exact_wire_order_and_excludes_reference_metadata(self):
        # Outer JSON sorting must not reorder questions/options inside the wire string.
        decoded = json.loads(json.dumps(self.collection, sort_keys=True, ensure_ascii=True))
        validate_collection(decoded)
        self.assertEqual(decoded["counts"], {"cases": 14, "requests": 10, "questions": 111,
                                              "controls": 4, "candidate_pairs": 1})
        self.assertEqual(set(decoded["controls"]),
                         {"bug_missing", "native_duplicate", "stale", "privacy_hold"})
        self.assertEqual(set(decoded["requests"]), set(self.requests))
        for key, row in decoded["requests"].items():
            wire = row["request_utf8"].encode("utf-8")
            self.assertEqual(wire, request_bytes(self.requests[key]["request"]))
            self.assertEqual(hashlib.sha256(wire).hexdigest(), row["request_sha256"])
            state = json.loads(json.loads(wire)["state"])
            self.assertEqual(set(state), {"title", "body", "candidates"})
            self.assertFalse({"case_id", "labels", "family", "split", "truth"} & state.keys())
        self.assertFalse(decoded["source_revision_verified"])
        self.assertFalse(decoded["model_executed"])
        self.assertFalse(decoded["inference_authorized"])

    def test_changed_or_augmented_collection_is_rejected(self):
        edits = [lambda value: value["counts"].update(requests=8),
                 lambda value: value["requests"]["bug_complete"].update(request_utf8="{}"),
                 lambda value: value["source_files"].update({"invented.py": "a" * 64}),
                 lambda value: value.update(model_executed=True),
                 lambda value: value.update(schema_version=True)]
        for change in edits:
            value = copy.deepcopy(self.collection)
            change(value)
            with self.subTest(change=change), self.assertRaises(CollectionError):
                validate_collection(value)

    def test_absent_and_explicit_failures_keep_separate_denominators(self):
        statuses = dict(zip(("bug_complete", "standard_complete", "doc_complete"),
                            ("invalid", "unavailable", "refused")))
        index = self.index({key: {"status": status, "request_sha256": self.requests[key]["request_sha256"]}
                            for key, status in statuses.items()})
        imported = self.imported(index)
        report = replay_collection(self.collection, imported["records"], {})
        self.assertEqual(report["evaluation"]["arms"]["decision_only"]["counts"],
                         {"valid": 0, "missing": 7, "invalid": 1, "unavailable": 1, "refused": 1})
        self.assertEqual(imported["receipt"]["absent_records"], 7)
        self.assertEqual(prepare_reranks(self.collection, imported["records"])["requests"], {})

    def test_import_preserves_original_bytes_and_does_not_attest_execution(self):
        row, raw = self.decision("doc_complete")
        raw = b" \n" + raw + b"\n\n"
        row["artifact"] = self.artifact("doc_complete.json", raw)
        receipt = self.artifact("producer-receipt.json", b'{"claimed_execution":true}\n')
        imported = self.imported(self.index({"doc_complete": row}, origin="claimed_native_execution",
                                            receipt=receipt))
        self.assertEqual(imported["records"]["doc_complete"]["response"], raw)
        self.assertTrue(imported["receipt"]["artifact_bytes_verified"])
        self.assertEqual(imported["receipt"]["verified_artifacts"], 2)
        self.assertEqual(imported["receipt"]["record_origin"], "claimed_native_execution")
        self.assertFalse(imported["receipt"]["execution_provenance_verified"])
        self.assertFalse(imported["receipt"]["model_executed"])
        self.assertFalse(replay_collection(self.collection, imported["records"], {})["model_executed"])

    def test_claimed_execution_requires_bound_receipt_but_authored_origin_stays_authored(self):
        with self.assertRaises(CollectionError):
            self.imported(self.index(origin="claimed_native_execution"))
        receipt = self.imported(self.index())["receipt"]
        self.assertEqual(receipt["record_origin"], "authored_test_fixture")
        self.assertIsNone(receipt["execution_receipt"])
        with self.assertRaises(CollectionError):
            self.imported(self.index(origin="verified_execution"))

    def test_bound_malformed_response_is_counted_invalid_not_missing(self):
        key = "doc_complete"
        row = {"status": "response", "request_sha256": self.requests[key]["request_sha256"],
               "artifact": self.artifact("malformed.json", b"{not-json}")}
        imported = self.imported(self.index({key: row}))
        report = replay_collection(self.collection, imported["records"], {})["evaluation"]
        self.assertEqual(report["arms"]["decision_only"]["counts"]["invalid"], 1)
        self.assertEqual(report["arms"]["decision_only"]["counts"]["missing"], 9)

    def test_inventory_request_and_collection_bindings_reject_before_import(self):
        row, _ = self.decision("doc_complete")
        indexes = [self.index({"stale": row}), self.index({"foreign": row})]
        wrong_request = copy.deepcopy(row)
        wrong_request["request_sha256"] = "a" * 64
        indexes.append(self.index({"doc_complete": wrong_request}))
        wrong_collection = self.index({"doc_complete": row})
        wrong_collection["collection_sha256"] = "a" * 64
        indexes.append(wrong_collection)
        extra = self.index({"doc_complete": row})
        extra["execution_verified"] = True
        indexes.append(extra)
        for index in indexes:
            with self.subTest(index=index), self.assertRaises(CollectionError):
                self.imported(index)

    def test_artifact_digest_size_and_presence_are_required(self):
        row, _ = self.decision("doc_complete")
        for field, value in (("sha256", "a" * 64), ("bytes", row["artifact"]["bytes"] + 1),
                             ("bytes", True), ("bytes", 2 ** 24), ("path", "missing.json")):
            changed = copy.deepcopy(row)
            changed["artifact"][field] = value
            with self.subTest(field=field), self.assertRaises(CollectionError):
                self.imported(self.index({"doc_complete": changed}))

    def test_artifacts_are_plain_flat_files_inside_declared_root(self):
        row, _ = self.decision("doc_complete")
        (self.root / "linked.json").symlink_to(self.root / "doc_complete.json")
        for name in ("../doc_complete.json", "/tmp/doc_complete.json", "sub/doc_complete.json", "linked.json"):
            changed = copy.deepcopy(row)
            changed["artifact"]["path"] = name
            with self.subTest(name=name), self.assertRaises(CollectionError):
                self.imported(self.index({"doc_complete": changed}))

    def test_only_valid_duplicate_decisions_prepare_second_stage(self):
        duplicate, _ = self.decision("semantic_duplicate", duplicate=True)
        ordinary, _ = self.decision("doc_complete")
        imported = self.imported(self.index({"semantic_duplicate": duplicate, "doc_complete": ordinary}))
        plan = prepare_reranks(self.collection, imported["records"])
        self.assertEqual(set(plan["requests"]), {"semantic_duplicate"})
        self.assertEqual(plan["eligible_cases"], 1)
        self.assertEqual(plan["prepared_candidate_pairs"], 1)
        self.assertEqual(plan["case_statuses"]["doc_complete"]["rerank_status"], "not_applicable")
        state = self.cases["semantic_duplicate"]["snapshot"]
        expected = prepare_native(state, state, imported["records"]["semantic_duplicate"]["response"],
                                  identity=self.identity)
        self.assertEqual(plan["requests"]["semantic_duplicate"]["request"], expected["request"])
        raw = json.dumps(saved_response(expected, ("-100",))).encode()
        index = self.index({"semantic_duplicate": {"status": "response",
                           "request_sha256": expected["request_sha256"],
                           "artifact": self.artifact("rerank.json", raw)}}, stage="reranker")
        ranking = self.imported(index, stage="reranker", decision_records=imported["records"])
        result = replay_collection(self.collection, imported["records"], ranking["records"])
        row = result["evaluation"]["case_results"]["semantic_duplicate"]
        self.assertEqual(row["rerank"]["rank_diagnostic"], "single_candidate_unqualified")
        self.assertEqual(row["rerank"]["decision"], row["decision"])
        self.assertFalse(result["evaluation"]["reranker_benefit_evaluated"])

    def test_ineligible_second_stage_and_authored_functional_request_are_rejected(self):
        ordinary, _ = self.decision("doc_complete")
        decisions = self.imported(self.index({"doc_complete": ordinary}))["records"]
        index = self.index({"semantic_duplicate": {"status": "invalid", "request_sha256": "a" * 64}},
                           stage="reranker")
        with self.assertRaises(CollectionError):
            self.imported(index, stage="reranker", decision_records=decisions)
        duplicate, _ = self.decision("semantic_duplicate", duplicate=True)
        decisions = self.imported(self.index({"semantic_duplicate": duplicate}))["records"]
        index["records"]["semantic_duplicate"]["request_sha256"] = (
            "29fbda01ea93cb6a0b3b0650e998e0c7c7bf804613b5c16b7818df0f3e4aa099")
        with self.assertRaises(CollectionError):
            self.imported(index, stage="reranker", decision_records=decisions)

    def test_blocked_preparation_preserves_eligibility_without_emitting_request(self):
        from issue_reranker_assets import RerankerAssetError

        duplicate, _ = self.decision("semantic_duplicate", duplicate=True)
        decisions = self.imported(self.index({"semantic_duplicate": duplicate}))["records"]
        with mock.patch("issue_reranker_assets.validate_manifest",
                        side_effect=RerankerAssetError("fixture_unavailable")):
            plan = prepare_reranks(self.collection, decisions)
            report = replay_collection(self.collection, decisions, {})
        self.assertEqual(plan["eligible_cases"], 1)
        self.assertEqual(plan["requests"], {})
        self.assertEqual(plan["case_statuses"]["semantic_duplicate"]["rerank_status"], "blocked")
        self.assertEqual(report["evaluation"]["case_results"]["semantic_duplicate"]["decision"]["disposition"],
                         "duplicate_review")

    def test_missing_and_explicit_second_stage_failures_remain_distinct(self):
        duplicate, _ = self.decision("semantic_duplicate", duplicate=True)
        decisions = self.imported(self.index({"semantic_duplicate": duplicate}))["records"]
        plan = prepare_reranks(self.collection, decisions)
        missing = replay_collection(self.collection, decisions, {})["evaluation"]
        self.assertEqual(missing["arms"]["decision_plus_reranker"]["reranker"]["counts"]["missing"], 1)
        request_digest = plan["requests"]["semantic_duplicate"]["request_sha256"]
        for status in ("invalid", "unavailable", "refused"):
            index = self.index({"semantic_duplicate": {"status": status, "request_sha256": request_digest}},
                               stage="reranker")
            with self.subTest(status=status):
                reranks = self.imported(index, stage="reranker", decision_records=decisions)["records"]
                result = replay_collection(self.collection, decisions, reranks)["evaluation"]
                self.assertEqual(result["arms"]["decision_plus_reranker"]["reranker"]["counts"][status], 1)
                self.assertEqual(result["case_results"]["semantic_duplicate"]["decision"]["disposition"],
                                 "duplicate_review")

    def test_empty_collection_replay_is_valid_zero_call_missing_evidence(self):
        plan = prepare_reranks(self.collection, {})
        self.assertEqual(plan["eligible_cases"], 0)
        self.assertEqual(plan["requests"], {})
        result = replay_collection(self.collection, {}, {})
        self.assertEqual(result["evaluation"]["arms"]["decision_only"]["counts"]["missing"], 10)
        self.assertFalse(result["model_executed"])
        self.assertFalse(result["write_authorized"])

    def test_cli_roundtrip_and_duplicate_json_keys_fail_closed(self):
        identity_path = self.root / "identity.json"
        identity_path.write_text(json.dumps(self.identity))
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(["export", "--identity", str(identity_path), "--source-revision", SOURCE]), 0)
        collection_path = self.root / "collection.json"
        collection_path.write_text(stream.getvalue())
        index_path = self.root / "index.json"
        index_path.write_text(json.dumps(self.index()))
        for command in ("prepare-reranks", "replay"):
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(main([command, "--collection", str(collection_path),
                                      "--decision-index", str(index_path), "--artifacts", str(self.root)]), 0)
            self.assertFalse(json.loads(stream.getvalue())["model_executed"])
        identity_path.write_text('{"model_id":"one","model_id":"two"}')
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(["export", "--identity", str(identity_path), "--source-revision", SOURCE]), 1)
        self.assertEqual(json.loads(stream.getvalue())["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
