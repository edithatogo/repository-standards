"""Native mixed-primitive triage preserves observations and advisory boundaries."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from models_lang_decisions.contract import canonical_bytes, request_bytes

import issue_triage_native as native
from decision_asset_preflight import MODEL_ID, REVISION
from decision_candidate_trial import CHECKPOINTS
from decision_cpu_probe import MODEL_ALIAS
from issue_triage import prepare as legacy_prepare, recommend as legacy_recommend
from test_issue_triage import SNAPSHOT, response as legacy_response


IDENTITY = {"model_id": MODEL_ID, "model_alias": MODEL_ALIAS,
            "checkpoint_revision": REVISION, "runtime_sha256": "a" * 64}
MEDIAN_IDENTITY = {**IDENTITY, "score_semantics": "liquid_lfm3_median"}
SEVERITY_PROBABILITIES = {"0": 0.05, "1": 0.55, "2": 0.30, "3": 0.10, "4": 0.0}


def saved_record(snapshot=SNAPSHOT, *, identity=IDENTITY, **answers):
    prepared = native.prepare(snapshot, identity=identity)
    response = json.loads(legacy_response(legacy_prepare(snapshot), **answers))
    response["model"] = identity["model_alias"]
    response["usage"] = {"input_tokens": 512, "output_tokens": 3, "total_tokens": 515}
    return {"schema_version": 2 if "score_semantics" in identity else 1,
            "evidence_kind": "native_issue_triage_response",
            "identity": dict(identity),
            **{key: prepared[key] for key in ("request_sha256", "snapshot_sha256", "policy_sha256")},
            "response": response}


def encode(record):
    return (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode()


class NativeIssueTriageTests(unittest.TestCase):
    def evaluate(self, record, *, snapshot=SNAPSHOT, fresh=None, identity=IDENTITY):
        return native.recommend(snapshot, snapshot if fresh is None else fresh,
                                encode(record), identity=identity)

    def test_native_export_preserves_all_questions_order_and_original_state(self):
        prepared = native.prepare(SNAPSHOT, identity=IDENTITY)
        legacy = legacy_prepare(SNAPSHOT)
        old_request = json.loads(legacy["request"])
        request = prepared["request"]
        self.assertEqual(request["model"], MODEL_ALIAS)
        self.assertEqual(request["state"], old_request["state"])
        self.assertEqual(request["questions"], old_request["questions"])
        self.assertEqual(list(request["questions"]), list(old_request["questions"]))
        self.assertEqual(len(request["questions"]), 11 + len(SNAPSHOT["candidates"]))
        self.assertEqual({q["type"] for q in request["questions"].values()},
                         {"choice", "noul", "score"})
        self.assertEqual(prepared["policy_sha256"], legacy["policy_sha256"])
        self.assertEqual(prepared["request_sha256"], hashlib.sha256(request_bytes(request)).hexdigest())
        self.assertEqual(prepared["native_identity"], IDENTITY)
        self.assertEqual(prepared["native_identity_sha256"],
                         hashlib.sha256(canonical_bytes(IDENTITY)).hexdigest())
        self.assertEqual(prepared["max_fixture_requests"], 1)
        for field in ("model_executed", "inference_executed", "inference_authorized",
                      "identity_verified", "promotion_authorized", "write_authorized", "close_authorized"):
            self.assertIs(prepared[field], False)

    def test_three_candidate_questions_remain_bounded_without_truncation(self):
        snapshot = copy.deepcopy(SNAPSHOT)
        snapshot["candidates"] += [
            {"number": 9, "title": "Second prior issue", "body": "Different scope"},
            {"number": 10, "title": "Third prior issue", "body": "Similar scope"},
        ]
        prepared = native.prepare(snapshot, identity=IDENTITY)
        self.assertEqual(len(prepared["request"]["questions"]), 14)
        self.assertEqual(json.loads(prepared["request"]["state"])["candidates"], snapshot["candidates"])
        snapshot["candidates"].append({"number": 11, "title": "Fourth", "body": "Too many"})
        self.assertEqual(native.prepare(snapshot, identity=IDENTITY)["reason"], "invalid_snapshot")

    def test_deterministic_exits_and_synthetic_guard_precede_identity_processing(self):
        for field, value in (("native_disposition", "resolved"), ("native_disposition", "hold"),
                             ("fresh", False), ("inventory_complete", False),
                             ("scope_authorized", False), ("privacy_cleared", False),
                             ("scope", "live")):
            with self.subTest(field=field):
                prepared = native.prepare({**SNAPSHOT, field: value}, identity=None)
                self.assertEqual(prepared["max_fixture_requests"], 0)
                self.assertNotIn("request", prepared)
                self.assertNotEqual(prepared["reason"], "invalid_native_identity")
                self.assertFalse(prepared["inference_authorized"])
        missing = {**SNAPSHOT, "form_kind": "bug", "body": "### Version or commit\n1.0"}
        self.assertEqual(native.prepare(missing, identity=None)["disposition"],
                         "native_request_information")

    def test_explicit_alias_and_checkpoint_reuse_existing_candidate_sources(self):
        with self.assertRaises(TypeError):
            native.prepare(SNAPSHOT)
        for model, revision in CHECKPOINTS.items():
            with self.subTest(model=model):
                identity = {**IDENTITY, "model_id": model, "model_alias": model,
                            "checkpoint_revision": revision}
                result = native.prepare(SNAPSHOT, identity=identity)
                self.assertEqual(result["disposition"], "fixture_residual")
                self.assertEqual(result["request"]["model"], model)
                if model.startswith("nvidia/"):
                    self.assertEqual(result["request"]["read_kwargs"],
                                     {"decision_attention_layout": "state_sees_own_question"})
                self.assertEqual(result["qualification_status"], "unqualified")

    def test_unknown_or_malformed_identity_cannot_select_fallback_model(self):
        variants = [{}, None, {**IDENTITY, "extra": False}]
        for key, value in (("model_id", "unknown/decision"), ("model_alias", "d1.3-ultra"),
                           ("checkpoint_revision", "b" * 40), ("runtime_sha256", "missing"),
                           ("runtime_sha256", True)):
            variants.append({**IDENTITY, key: value})
        for identity in variants:
            with self.subTest(identity=identity):
                result = native.prepare(SNAPSHOT, identity=identity)
                self.assertEqual(result["reason"], "invalid_native_identity")
                self.assertEqual(result["max_fixture_requests"], 0)
                self.assertNotIn("request", result)

    def test_legacy_four_field_preparation_and_result_bytes_are_unchanged(self):
        prepared = native.prepare(SNAPSHOT, identity=IDENTITY)
        result = self.evaluate(saved_record())
        self.assertEqual(hashlib.sha256(canonical_bytes(prepared)).hexdigest(),
                         "bac500ced81f96a5ee7703063f74a629dbba07bec354ab5d49249f39733320fb")
        self.assertEqual(hashlib.sha256(canonical_bytes(result)).hexdigest(),
                         "393443b5124e9130ab331bcfa42b0c0346f43bab50001d0fe95de799595cd560")

    def test_explicit_profile_binds_identity_without_changing_request_or_policy(self):
        legacy = native.prepare(SNAPSHOT, identity=IDENTITY)
        for profile in ("expectation", "liquid_lfm3_median"):
            identity = {**IDENTITY, "score_semantics": profile}
            with self.subTest(profile=profile):
                prepared = native.prepare(SNAPSHOT, identity=identity)
                self.assertEqual(prepared["disposition"], "fixture_residual")
                self.assertEqual(set(prepared), set(legacy))
                self.assertEqual(prepared["request"], legacy["request"])
                self.assertEqual(request_bytes(prepared["request"]), request_bytes(legacy["request"]))
                for key in ("request_sha256", "snapshot_sha256", "policy_sha256"):
                    self.assertEqual(prepared[key], legacy[key])
                self.assertEqual(prepared["native_identity"], identity)
                self.assertEqual(prepared["native_identity_sha256"],
                                 hashlib.sha256(canonical_bytes(identity)).hexdigest())
                self.assertNotEqual(prepared["native_identity_sha256"], legacy["native_identity_sha256"])

    def test_liquid_median_preserves_evidence_and_existing_probability_policy(self):
        record = saved_record(duplicate=0.97)
        record.update(schema_version=2, identity=dict(MEDIAN_IDENTITY))
        record["response"]["answers"]["severity"].update(
            score=1, probabilities=dict(SEVERITY_PROBABILITIES), confidence=0.321,
        )
        before = copy.deepcopy(record)
        raw = encode(record)
        result = native.recommend(SNAPSHOT, SNAPSHOT, raw, identity=MEDIAN_IDENTITY)
        self.assertEqual(result["disposition"], "duplicate_review")
        self.assertEqual(result["duplicate_candidates"], [8])
        self.assertEqual(result["priority"], "routine_or_unknown")
        answer = result["native_answers"]["severity"]
        self.assertEqual(answer["score"], 1)
        self.assertEqual(answer["score_semantics"], "liquid_lfm3_median")
        self.assertAlmostEqual(answer["derived_expectation"], 1.45)
        self.assertEqual(answer["probabilities"], SEVERITY_PROBABILITIES)
        self.assertEqual(answer["provider_confidence"], 0.321)
        self.assertEqual(result["source_response"], record["response"])
        self.assertEqual(result["native_usage"], record["response"]["usage"])
        self.assertEqual(result["saved_response_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["response_sha256"],
                         hashlib.sha256(canonical_bytes(record["response"])).hexdigest())
        self.assertEqual(record, before)
        legacy = copy.deepcopy(record)
        legacy.update(schema_version=1, identity=dict(IDENTITY))
        legacy["response"]["answers"]["severity"]["score"] = 1.45
        reference = self.evaluate(legacy)
        for key in ("disposition", "reason", "category", "priority", "duplicate_candidates"):
            self.assertEqual(result[key], reference[key])
        for field in ("identity_verified", "inference_executed", "inference_authorized",
                      "promotion_authorized", "write_authorized", "close_authorized"):
            self.assertFalse(result[field])

    def test_explicit_expectation_requires_v2_and_retains_expectation_readout(self):
        identity = {**IDENTITY, "score_semantics": "expectation"}
        record = saved_record()
        record.update(schema_version=2, identity=identity)
        record["response"]["answers"]["severity"].update(
            score=1.45, probabilities=dict(SEVERITY_PROBABILITIES),
        )
        result = self.evaluate(record, identity=identity)
        self.assertEqual(result["disposition"], "implementation_review")
        self.assertEqual(result["native_answers"]["severity"]["score"], 1.45)
        self.assertNotIn("derived_expectation", result["native_answers"]["severity"])
        self.assertNotIn("score_semantics", result["native_answers"]["severity"])
        record["schema_version"] = 1
        self.assertEqual(self.evaluate(record, identity=identity)["reason"], "invalid_native_response")

    def test_envelope_version_binds_profile_even_when_mean_equals_median(self):
        for identity, expected in ((IDENTITY, 1), (MEDIAN_IDENTITY, 2),
                                   ({**IDENTITY, "score_semantics": "expectation"}, 2)):
            record = saved_record()  # Point mass at 3: mean and median are equal.
            record["identity"] = dict(identity)
            with self.subTest(identity=identity):
                record["schema_version"] = expected
                self.assertEqual(self.evaluate(record, identity=identity)["disposition"],
                                 "implementation_review")
                for version in (3 - expected, 0, 3, True):
                    record["schema_version"] = version
                    result = self.evaluate(record, identity=identity)
                    self.assertEqual(result["reason"], "invalid_native_response")
                    self.assertFalse(result["inference_executed"])

    def test_invalid_profiles_and_non_liquid_median_identity_hold(self):
        invalid = [{**IDENTITY, "score_semantics": value}
                   for value in (None, True, "", "median", "unknown", [])]
        invalid.append({**MEDIAN_IDENTITY, "extra": "field"})
        for model, revision in CHECKPOINTS.items():
            identity = {**IDENTITY, "model_id": model, "model_alias": model,
                        "checkpoint_revision": revision}
            invalid.append({**identity, "score_semantics": "liquid_lfm3_median"})
            expected = native.prepare(SNAPSHOT, identity={**identity, "score_semantics": "expectation"})
            self.assertEqual(expected["disposition"], "fixture_residual")
        for identity in invalid:
            with self.subTest(identity=identity):
                result = native.recommend(SNAPSHOT, SNAPSHOT, b"not JSON", identity=identity)
                self.assertEqual(result["reason"], "invalid_native_identity")
                self.assertEqual(result["max_fixture_requests"], 0)
                self.assertNotIn("request", result)

    def test_saved_or_provider_profile_cannot_change_caller_semantics(self):
        record = saved_record()
        record.update(schema_version=2, identity=dict(MEDIAN_IDENTITY))
        # Equal mean and median cannot hide a changed identity binding.
        expectation = {**IDENTITY, "score_semantics": "expectation"}
        self.assertEqual(self.evaluate(record, identity=expectation)["reason"], "native_identity_mismatch")
        changed = copy.deepcopy(record)
        changed["identity"]["score_semantics"] = "unknown"
        self.assertEqual(self.evaluate(changed, identity=MEDIAN_IDENTITY)["reason"], "native_identity_mismatch")
        record["response"]["score_semantics"] = "expectation"
        record["response"]["answers"]["severity"].update(
            score=1, probabilities=dict(SEVERITY_PROBABILITIES), score_semantics="expectation",
        )
        median = self.evaluate(record, identity=MEDIAN_IDENTITY)
        self.assertEqual(median["disposition"], "implementation_review")
        self.assertEqual(median["native_answers"]["severity"]["score_semantics"], "liquid_lfm3_median")
        self.assertEqual(median["source_response"], record["response"])
        record.update(schema_version=1, identity=dict(IDENTITY))
        record["response"]["score_semantics"] = "liquid_lfm3_median"
        record["response"]["answers"]["severity"]["score_semantics"] = "liquid_lfm3_median"
        result = self.evaluate(record)
        self.assertEqual(result["reason"], "invalid_native_response")
        self.assertEqual(result["source_response"], record["response"])

    def test_native_mixed_response_retains_nonzero_usage_confidence_and_original_evidence(self):
        record = saved_record(duplicate=0.97)
        for answer in record["response"]["answers"].values():
            answer.pop("type")
            answer.pop("legend", None)
            answer["confidence"] = 0.123
        raw = encode(record)
        result = native.recommend(SNAPSHOT, SNAPSHOT, raw, identity=IDENTITY)
        self.assertEqual(result["disposition"], "duplicate_review")
        self.assertEqual(result["duplicate_candidates"], [8])
        self.assertEqual(result["native_usage"], record["response"]["usage"])
        self.assertEqual(result["native_usage"]["output_tokens"], 3)
        self.assertEqual(result["native_answers"]["duplicate_0"]["probabilities"]["true"], 0.97)
        self.assertEqual(result["native_answers"]["category"]["provider_confidence"], 0.123)
        self.assertEqual(result["source_response"], record["response"])
        self.assertEqual(result["saved_response_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["response_sha256"],
                         hashlib.sha256(canonical_bytes(record["response"])).hexdigest())
        self.assertEqual(result["response_digest_kind"], "canonical_native_response_object")
        self.assertFalse(result["identity_verified"])
        self.assertFalse(result["close_authorized"])

    def test_missing_usage_is_preserved_without_fabricated_counters(self):
        record = saved_record()
        del record["response"]["usage"]
        result = self.evaluate(record)
        self.assertEqual(result["disposition"], "implementation_review")
        self.assertEqual(result["native_usage"], {})
        self.assertNotIn("usage", result["source_response"])

    def test_legacy_zero_output_contract_is_not_relaxed_for_native_support(self):
        raw = json.loads(legacy_response(legacy_prepare(SNAPSHOT)))
        raw["usage"]["output_tokens"] = 3
        result = legacy_recommend(SNAPSHOT, SNAPSHOT, encode(raw))
        self.assertEqual(result["reason"], "invalid_response")
        self.assertEqual(self.evaluate(saved_record())["native_usage"]["output_tokens"], 3)

    def test_native_and_legacy_frontends_share_advisory_disposition_policy(self):
        for options in ({}, {"category": "documentation"}, {"duplicate": 0.97},
                        {"complete": 0.05}, {"complete": 0.5}, {"abuse": 0.95},
                        {"abuse": 0.5}, {"category": "question"}, {"category": "spam"}):
            with self.subTest(options=options):
                native_result = self.evaluate(saved_record(**options))
                common = legacy_recommend(SNAPSHOT, SNAPSHOT,
                                          legacy_response(legacy_prepare(SNAPSHOT), **options))
                for key in ("disposition", "reason", "category", "priority", "duplicate_candidates"):
                    self.assertEqual(native_result.get(key), common.get(key))
                self.assertIn("native_answers", native_result)
                self.assertEqual(native_result["native_usage"]["output_tokens"], 3)

    def test_provider_confidence_does_not_change_disposition_or_probabilities(self):
        record = saved_record(duplicate=0.97)
        before = self.evaluate(record)
        for answer in record["response"]["answers"].values():
            answer["confidence"] = 0.001
        after = self.evaluate(record)
        self.assertEqual(before["disposition"], after["disposition"])
        self.assertEqual(before["duplicate_candidates"], after["duplicate_candidates"])
        for key in before["native_answers"]:
            self.assertEqual(before["native_answers"][key]["probabilities"],
                             after["native_answers"][key]["probabilities"])

    def test_native_noul_complement_rounding_does_not_cross_existing_policy_boundaries(self):
        cases = (
            ({"duplicate": 0.15000000000000002}, "duplicate_0", "uncertain_duplicate"),
            ({"abuse": 0.10000000000000002}, "injection_or_abuse", "uncertain_content_safety"),
            ({"complete": 0.15000000000000002}, "complete_standard_update", "uncertain_completeness"),
        )
        for options, question, reason in cases:
            with self.subTest(options=options):
                record = saved_record(**options)
                result = self.evaluate(record)
                legacy = legacy_recommend(SNAPSHOT, SNAPSHOT,
                                          legacy_response(legacy_prepare(SNAPSHOT), **options))
                self.assertEqual(legacy["disposition"], "maintainer_review")
                self.assertEqual(legacy["reason"], reason)
                self.assertEqual(result["disposition"], legacy["disposition"])
                self.assertEqual(result["reason"], legacy["reason"])
                probability = record["response"]["answers"][question]["noul"]
                self.assertEqual(result["native_answers"][question]["noul"], probability)
                self.assertEqual(result["native_answers"][question]["probabilities"],
                                 {"true": probability, "false": 1 - probability})
                self.assertEqual(result["source_response"], record["response"])

    def test_tied_choice_keeps_unknown_policy_and_native_probabilities(self):
        record = saved_record()
        answer = record["response"]["answers"]["category"]
        answer["probabilities"] = {key: 0.5 if key in ("standard_update", "bug") else 0.0
                                   for key in answer["probabilities"]}
        result = self.evaluate(record)
        self.assertEqual(result["disposition"], "maintainer_review")
        self.assertEqual(result["reason"], "uncertain_or_sensitive_category")
        self.assertEqual(result["native_answers"]["category"]["probabilities"]["bug"], 0.5)

    def test_tolerated_near_argmax_choice_is_not_silently_relabelled(self):
        record = saved_record()
        answer = record["response"]["answers"]["category"]
        answer["probabilities"] = {key: 0.0 for key in answer["probabilities"]}
        answer["probabilities"].update(standard_update=0.499999, bug=0.500001)
        result = self.evaluate(record)
        self.assertEqual(result["disposition"], "hold")
        self.assertEqual(result["reason"], "native_choice_not_exact_argmax")
        self.assertEqual(result["native_answers"]["category"]["choice"], "standard_update")
        self.assertEqual(result["source_response"], record["response"])
        self.assertEqual(result["native_usage"]["output_tokens"], 3)

    def test_stale_snapshot_and_changed_candidate_hold_before_using_saved_response(self):
        for update in ("title", "updated_at", "candidate"):
            with self.subTest(update=update):
                fresh = copy.deepcopy(SNAPSHOT)
                if update == "candidate":
                    fresh["candidates"][0]["body"] = "Changed candidate scope"
                elif update == "updated_at":
                    fresh[update] = "2026-12-07T03:00:00Z"
                else:
                    fresh[update] = "Changed issue"
                result = self.evaluate(saved_record(), fresh=fresh)
                self.assertEqual(result["reason"], "stale_snapshot")
                self.assertFalse(result["write_authorized"])

    def test_every_saved_binding_is_checked_against_fresh_preparation(self):
        for key in ("request_sha256", "snapshot_sha256", "policy_sha256"):
            with self.subTest(key=key):
                record = saved_record()
                record[key] = "b" * 64
                self.assertEqual(self.evaluate(record)["reason"], "native_binding_mismatch")
        for key, value in (("model_id", "unknown/model"), ("model_alias", "different-alias"),
                           ("checkpoint_revision", "b" * 40), ("runtime_sha256", "b" * 64)):
            with self.subTest(key=key):
                record = saved_record()
                record["identity"][key] = value
                self.assertEqual(self.evaluate(record)["reason"], "native_identity_mismatch")
        record = saved_record()
        self.assertEqual(self.evaluate(record, identity={**IDENTITY, "runtime_sha256": "b" * 64})["reason"],
                         "native_identity_mismatch")

    def test_response_shape_model_probability_and_usage_failures_remain_holds(self):
        for field in ("schema", "extra", "model", "missing_answer", "probability", "usage", "score"):
            with self.subTest(field=field):
                record = saved_record()
                response = record["response"]
                if field == "schema":
                    record["schema_version"] = True
                elif field == "extra":
                    record["inference_authorized"] = True
                elif field == "model":
                    response["model"] = "d1.3-ultra"
                elif field == "missing_answer":
                    response["answers"].pop("category")
                elif field == "probability":
                    response["answers"]["duplicate_0"]["noul"] = 1.1
                elif field == "usage":
                    response["usage"]["output_tokens"] = True
                elif field == "score":
                    response["answers"]["severity"]["score"] = 0
                result = self.evaluate(record)
                self.assertEqual(result["disposition"], "hold")
                self.assertFalse(result["identity_verified"])
                self.assertFalse(result["inference_executed"])

    def test_invalid_json_duplicate_keys_and_oversize_input_are_bounded(self):
        for raw in (b'{"schema_version":1,"schema_version":1}', b'{"x":NaN}',
                    b'{"x":1e999}', b'[]', b'\xff', b' ' * (native.MAX_SAVED_RESPONSE_BYTES + 1)):
            with self.subTest(raw=raw[:40]):
                result = native.recommend(SNAPSHOT, SNAPSHOT, raw, identity=IDENTITY)
                self.assertEqual(result["disposition"], "hold")
                self.assertEqual(result["reason"], "invalid_native_response")

    def test_cli_prepares_and_evaluates_saved_native_data_without_writing_inputs(self):
        script = Path(__file__).resolve().parents[1] / "scripts/issue_triage_native.py"
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            snapshot, identity, saved = (directory / name for name in
                                         ("snapshot.json", "identity.json", "saved.json"))
            snapshot.write_bytes(encode(SNAPSHOT))
            identity.write_bytes(encode(IDENTITY))
            saved.write_bytes(encode(saved_record(duplicate=0.97)))
            originals = {path: path.read_bytes() for path in (snapshot, identity, saved)}
            prepare = subprocess.run([sys.executable, str(script), "prepare", "--snapshot", str(snapshot),
                                      "--identity", str(identity)], capture_output=True, text=True, check=True)
            prepared = json.loads(prepare.stdout)
            self.assertEqual(prepared["request"]["model"], MODEL_ALIAS)
            self.assertEqual(hashlib.sha256(request_bytes(prepared["request"])).hexdigest(),
                             prepared["request_sha256"])
            evaluate = subprocess.run([sys.executable, str(script), "evaluate", "--snapshot", str(snapshot),
                                       "--fresh-snapshot", str(snapshot), "--identity", str(identity),
                                       "--saved-response", str(saved)], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(evaluate.stdout)["disposition"], "duplicate_review")
            self.assertEqual({path: path.read_bytes() for path in originals}, originals)

    def test_cli_input_errors_have_fixed_diagnostics_and_nonzero_exit(self):
        script = Path(__file__).resolve().parents[1] / "scripts/issue_triage_native.py"
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            snapshot, identity = directory / "snapshot.json", directory / "identity.json"
            snapshot.write_bytes(encode(SNAPSHOT))
            identity.write_bytes(b'{"model_id":"first","model_id":"second"}')
            result = subprocess.run([sys.executable, str(script), "prepare", "--snapshot", str(snapshot),
                                     "--identity", str(identity)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            receipt = json.loads(result.stdout)
            self.assertEqual(receipt["disposition"], "hold")
            self.assertEqual(receipt["reason"], "invalid_input")
            self.assertNotIn("first", result.stdout)


if __name__ == "__main__":
    unittest.main()
