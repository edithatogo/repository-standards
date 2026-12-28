import copy
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from decision_systemone import build_request as build_decision_request
from issue_triage import prepare as prepare_decision
from issue_triage_rerank import MAX_RESPONSE_BYTES, evaluate, main, prepare
from merge_conflict_models import load_profiles


def snapshot():
    return {
        "scope": "synthetic", "repository_id": 123, "number": 7,
        "updated_at": "2026-12-28T03:00:00Z", "title": "Document option defaults",
        "body": "List the actual command defaults beside each documented option.",
        "form_kind": "blank", "native_disposition": "residual", "fresh": True,
        "inventory_complete": True, "privacy_cleared": True, "scope_authorized": True,
        "candidates": [
            {"number": 8, "title": "CLI reference defaults", "body": "Document every option default."},
            {"number": 9, "title": "Update tutorial", "body": "Add an installation walkthrough."},
            {"number": 10, "title": "Fix CLI parser", "body": "Repair invalid option handling."},
        ],
    }


def decision_response(state, *, duplicate=True):
    request = json.loads(prepare_decision(state)["request"])
    answers = {}
    for key, question in request["questions"].items():
        kind = question["type"]
        if kind == "noul":
            probability = 0.99
            if key == "injection_or_abuse" or key.startswith("duplicate_"):
                probability = 0.99 if duplicate and key == "duplicate_0" else 0.01
            answers[key] = {"type": kind, "noul": probability}
        elif kind == "choice":
            winner = "documentation" if key == "category" else "other"
            answers[key] = {"type": kind, "choice": winner,
                            "probabilities": {k: int(k == winner) for k in question["criteria"]}}
        else:
            legend = {str(i): value for i, value in enumerate(question["criteria"])}
            answers[key] = {"type": kind, "score": 1, "legend": legend,
                            "probabilities": {k: int(k == "1") for k in legend}}
    return json.dumps({"model": request["model"], "answers": answers,
                       "usage": {"input_tokens": 512, "output_tokens": 0}}).encode()


def saved_response(prepared, scores=("8.2", "1.0", "-2.0")):
    request = prepared["request"]
    return {
        "schema_version": 1, "request_sha256": prepared["request_sha256"],
        "model_id": request["model_id"], "revision": request["revision"],
        "score_kind": "raw_logit_difference",
        "scores": [{"number": pair["number"], "score": value}
                   for pair, value in zip(request["pairs"], scores)],
    }


class IssueTriageRerankTests(unittest.TestCase):
    def setUp(self):
        self.state = snapshot()
        self.raw_decision = decision_response(self.state)

    def prepare(self, **kwargs):
        return prepare(self.state, self.state, self.raw_decision, **kwargs)

    def evaluate(self, response, **kwargs):
        raw = response if type(response) is bytes else json.dumps(response).encode()
        return evaluate(self.state, self.state, self.raw_decision, raw, **kwargs)

    def assert_advisory(self, result):
        for field in ("model_executed", "identity_verified", "inference_authorized",
                      "promotion_authorized", "write_authorized", "close_authorized",
                      "relevance_calibrated", "factual_validation"):
            self.assertIs(result[field], False, field)
        self.assertEqual(result["model_calls"], 0)

    def test_native_holds_and_nonduplicate_decisions_do_not_load_profile(self):
        cases = [
            {**self.state, "native_disposition": "resolved"},
            {**self.state, "native_disposition": "hold"},
            {**self.state, "scope": "live"},
            {**self.state, "fresh": False},
            {**self.state, "inventory_complete": False},
            {**self.state, "form_kind": "documentation", "body": "Missing required headings"},
        ]
        with mock.patch("issue_triage_rerank.load_profiles", side_effect=AssertionError("profile read")):
            for state in cases:
                result = prepare(state, state, b"unused")
                self.assertEqual(result["max_candidate_pairs"], 0)
                self.assertNotIn("request", result)
                self.assert_advisory(result)
            result = prepare(self.state, self.state, decision_response(self.state, duplicate=False))
            self.assertEqual(result["disposition"], "not_applicable")
            self.assertEqual(result["decision"]["disposition"], "implementation_review")

    def test_preparation_uses_original_all_candidate_text_without_decision_hint(self):
        prepared = self.prepare()
        request = prepared["request"]
        self.assertEqual(prepared["max_candidate_pairs"], 3)
        self.assertEqual(request["query"], {"title": self.state["title"], "body": self.state["body"]})
        self.assertEqual(request["pairs"], self.state["candidates"])
        self.assertNotIn("duplicate_candidates", request)
        self.assertNotIn("probabilities", request)
        self.assertNotIn("rationale", request)
        self.assertEqual(request["decision_response_sha256"], hashlib.sha256(self.raw_decision).hexdigest())
        wire = json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
        self.assertEqual(prepared["request_sha256"], hashlib.sha256(wire).hexdigest())
        self.assertEqual(request["model_id"], "Qwen/Qwen3-Reranker-0.6B")
        self.assert_advisory(prepared)

    def test_agreement_disagreement_and_tie_preserve_original_advice(self):
        for scores, diagnostic, top in (
            (("8.2", "1", "-2"), "rank_agrees", [8]),
            (("1", "8.2", "-2"), "rank_disagrees", [9]),
            (("8.2", "8.20", "-2"), "tie", [8, 9]),
            (("-8", "-9", "-10"), "rank_agrees", [8]),
        ):
            with self.subTest(scores=scores):
                result = self.evaluate(saved_response(self.prepare(), scores))
                self.assertEqual(result["disposition"], "diagnostic")
                self.assertEqual(result["rank_diagnostic"], diagnostic)
                self.assertEqual(result["top_candidates"], top)
                self.assertEqual(result["decision"]["disposition"], "duplicate_review")
                self.assertEqual(result["decision"]["duplicate_candidates"], [8])
                self.assertEqual(result["reason"], "ranking_only_no_qualified_threshold")
                self.assertNotIn("request", result)
                self.assert_advisory(result)

    def test_single_candidate_cannot_establish_ranking_agreement(self):
        state = {**self.state, "candidates": self.state["candidates"][:1]}
        decision = decision_response(state)
        prepared = prepare(state, state, decision)
        for score in ("20", "-20"):
            result = evaluate(state, state, decision,
                              json.dumps(saved_response(prepared, (score,))).encode())
            self.assertEqual(result["rank_diagnostic"], "single_candidate_unqualified")
            self.assertEqual(result["top_candidates"], [8])
            self.assertEqual(result["decision"]["disposition"], "duplicate_review")
            self.assertEqual(result["reason"], "ranking_only_no_qualified_threshold")
            self.assert_advisory(result)

    def test_all_low_scores_do_not_become_calibrated_acceptance(self):
        result = self.evaluate(saved_response(self.prepare(), ("-100", "-200", "-300")))
        self.assertEqual(result["rank_diagnostic"], "rank_agrees")
        self.assertEqual(result["disposition"], "diagnostic")
        self.assertEqual(result["reason"], "ranking_only_no_qualified_threshold")
        self.assertEqual(result["decision"]["disposition"], "duplicate_review")
        self.assertNotIn("p_safe_ppm", result)
        self.assert_advisory(result)

    def test_input_order_in_response_cannot_control_ranking(self):
        record = saved_response(self.prepare())
        record["scores"].reverse()
        result = self.evaluate(record)
        self.assertEqual([item["number"] for item in result["ranking"]], [8, 9, 10])

    def test_close_decimal_scores_are_ranked_without_rounding(self):
        record = saved_response(self.prepare(), (
            "1.000000000000000000000000000001",
            "1.000000000000000000000000000002", "0"))
        result = self.evaluate(record)
        self.assertEqual(result["top_candidates"], [9])
        self.assertEqual(result["rank_diagnostic"], "rank_disagrees")

    def test_stale_and_rebound_source_or_decision_are_rejected(self):
        record = saved_response(self.prepare())
        changed = copy.deepcopy(self.state)
        changed["candidates"][0]["body"] += " Also update aliases."
        with mock.patch("issue_triage_rerank.load_profiles", side_effect=AssertionError("profile read")):
            result = prepare(self.state, changed, self.raw_decision)
        self.assertEqual(result["decision"]["reason"], "stale_snapshot")
        for state in (changed, {**self.state, "candidates": list(reversed(self.state["candidates"]))}):
            raw_decision = decision_response(state)
            result = evaluate(state, state, raw_decision, json.dumps(record).encode())
            self.assertEqual(result["reason"], "request_binding_mismatch")
        changed_decision = self.raw_decision + b" "
        result = evaluate(self.state, self.state, changed_decision, json.dumps(record).encode())
        self.assertEqual(result["reason"], "request_binding_mismatch")

    def test_decision_policy_and_request_changes_invalidate_saved_ranking(self):
        record = saved_response(self.prepare())
        # The same native response still qualifies, but under a different rule.
        with mock.patch.dict("issue_triage.THRESHOLDS", {"category": 900001}):
            result = self.evaluate(record)
            self.assertEqual(result["decision"]["disposition"], "duplicate_review")
            self.assertEqual(result["reason"], "request_binding_mismatch")

        # Equivalent decoded requests can still have different exact wire bytes.
        def reserialized_request(state, questions, *, model):
            return build_decision_request(state, questions, model=model) + b"\n"

        with mock.patch("issue_triage.build_request", side_effect=reserialized_request):
            result = self.evaluate(record)
            self.assertEqual(result["decision"]["disposition"], "duplicate_review")
            self.assertEqual(result["reason"], "request_binding_mismatch")

    def test_missing_duplicate_foreign_and_extra_scores_are_rejected(self):
        original = saved_response(self.prepare())
        variants = [original["scores"][:-1], original["scores"] * 2,
                    [{"number": 99, "score": "1"}, *original["scores"][1:]],
                    [*original["scores"], {"number": 99, "score": "1"}]]
        for scores in variants:
            result = self.evaluate({**original, "scores": scores})
            self.assertEqual(result["disposition"], "hold")
            self.assertEqual(result["reason"], "invalid_score_inventory")
            self.assert_advisory(result)

    def test_response_identity_shape_and_score_semantics_are_exact(self):
        original = saved_response(self.prepare())
        changes = ({"schema_version": True}, {"model_id": "other/model"},
                   {"revision": "0" * 40}, {"request_sha256": "0" * 64},
                   {"score_kind": "probability"}, {"confidence": 0.99})
        for update in changes:
            result = self.evaluate({**original, **update})
            self.assertEqual(result["disposition"], "hold")
            self.assert_advisory(result)

    def test_nonfinite_ambiguous_and_malformed_numbers_and_json_are_rejected(self):
        original = saved_response(self.prepare())
        for score in ("NaN", "Infinity", "-Infinity", "1e9999999", "", " 1", True, 0.99, "1" * 100):
            record = copy.deepcopy(original)
            record["scores"][0]["score"] = score
            self.assertEqual(self.evaluate(record)["reason"], "invalid_score")
        for raw in (b"{}", b"not-json", b'{"schema_version":1,"schema_version":1}',
                    b'{"x":NaN}', b"[" * 1500, b" " * (MAX_RESPONSE_BYTES + 1)):
            self.assertEqual(self.evaluate(raw)["disposition"], "hold")

    def test_missing_response_and_profile_problem_are_distinct_holds(self):
        result = evaluate(self.state, self.state, self.raw_decision, None)
        self.assertEqual(result["reason"], "missing_response")
        self.assert_advisory(result)
        profile = load_profiles()
        profile["candidates"] = [row for row in profile["candidates"] if row["id"] != "qwen_reranker_06b"]
        result = self.prepare(profile=profile)
        self.assertEqual(result["reason"], "reranker_profile_unavailable")
        self.assertNotIn("request", result)

    def test_cli_reads_explicit_inputs_and_writes_only_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path, fresh_path, decision_path, rerank_path = [root / name for name in (
                "snapshot.json", "fresh.json", "decision.json", "rerank.json")]
            state_path.write_text(json.dumps(self.state))
            fresh_path.write_text(json.dumps(self.state))
            decision_path.write_bytes(self.raw_decision)
            rerank_path.write_text(json.dumps(saved_response(self.prepare())))
            before = {path.name: path.read_bytes() for path in root.iterdir()}
            common = ["--snapshot", str(state_path), "--fresh-snapshot", str(fresh_path),
                      "--decision-response", str(decision_path)]
            for command in (["prepare", *common], ["evaluate", *common, "--rerank-response", str(rerank_path)]):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(command), 0)
                self.assert_advisory(json.loads(output.getvalue()))
            self.assertEqual({path.name: path.read_bytes() for path in root.iterdir()}, before)

    def test_cli_unreadable_input_is_a_fixed_failure_without_file_details(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "missing-private-source.json")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["prepare", "--snapshot", missing, "--fresh-snapshot", missing,
                             "--decision-response", missing])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(output.getvalue())["reason"], "unreadable_input")
            self.assertNotIn(missing, output.getvalue())

    def test_cli_reranker_file_failures_preserve_the_original_decision(self):
        prepared = self.prepare()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path, decision_path = root / "snapshot.json", root / "decision.json"
            state_path.write_text(json.dumps(self.state))
            decision_path.write_bytes(self.raw_decision)
            oversize = root / "oversize.json"
            oversize.write_bytes(b" " * (MAX_RESPONSE_BYTES + 1))
            empty = root / "empty.json"
            empty.write_bytes(b"")
            common = ["evaluate", "--snapshot", str(state_path), "--fresh-snapshot", str(state_path),
                      "--decision-response", str(decision_path)]
            for path, reason in ((root / "missing.json", "unreadable_input"),
                                 (root, "unreadable_input"),
                                 (oversize, "invalid_input_size"), (empty, "invalid_input_size")):
                with self.subTest(path=path.name):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(main([*common, "--rerank-response", str(path)]), 2)
                    result = json.loads(output.getvalue())
                    self.assertEqual(result["reason"], reason)
                    self.assertEqual(result["decision"], prepared["decision"])
                    self.assertEqual(result["request_sha256"], prepared["request_sha256"])
                    self.assertNotIn("request", result)
                    self.assert_advisory(result)


if __name__ == "__main__":
    unittest.main()
