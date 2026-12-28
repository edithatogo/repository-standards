"""Replay the native decision envelope through the existing reranker boundary."""

import copy
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import local_agent_maintenance as maintenance
from issue_triage_native import prepare as prepare_native_decision
from issue_triage_rerank import evaluate_native, prepare_native
from test_issue_triage_rerank import decision_response, saved_response, snapshot


IDENTITY = {
    "model_id": "LiquidAI/d1-2B-GGUF",
    "model_alias": "liquid-d1-q4-research",
    "checkpoint_revision": "4a181094d1b6addfaa3a0956f78e7ab2aa406a0c",
    "runtime_sha256": "31cc3a6bc638ac6c48dc4b1b74888f1eaadf3d14227c1e5f67daf9a49541d97a",
}


def native_envelope(state, identity=IDENTITY, *, duplicate=True):
    prepared = prepare_native_decision(state, identity=identity)
    response = json.loads(decision_response(state, duplicate=duplicate))
    response["model"] = prepared["request"]["model"]
    response["usage"] = {"input_tokens": 512, "output_tokens": 14, "total_tokens": 526}
    return json.dumps({
        "schema_version": 1, "evidence_kind": "native_issue_triage_response",
        "identity": identity, "request_sha256": prepared["request_sha256"],
        "snapshot_sha256": prepared["snapshot_sha256"],
        "policy_sha256": prepared["policy_sha256"], "response": response,
    }).encode()


class NativeIssueRerankTests(unittest.TestCase):
    def test_native_values_and_original_decision_survive_reranking(self):
        state = snapshot()
        raw = native_envelope(state)
        prepared = prepare_native(state, state, raw, identity=IDENTITY)
        self.assertEqual(prepared["disposition"], "prepared")
        self.assertEqual(prepared["request"]["pairs"], state["candidates"])
        self.assertEqual(prepared["request"]["decision_native_identity"], IDENTITY)
        self.assertEqual(prepared["decision"]["native_usage"]["output_tokens"], 14)
        result = evaluate_native(state, state, raw,
                                 json.dumps(saved_response(prepared)).encode(), identity=IDENTITY)
        self.assertEqual(result["rank_diagnostic"], "rank_agrees")
        self.assertEqual(result["decision"], prepared["decision"])
        self.assertFalse(result["model_executed"])
        self.assertFalse(result["identity_verified"])
        self.assertFalse(result["write_authorized"])

    def test_runtime_change_requires_a_fresh_rerank_response(self):
        state = snapshot()
        old = prepare_native(state, state, native_envelope(state), identity=IDENTITY)
        changed = {**IDENTITY, "runtime_sha256": "b" * 64}
        result = evaluate_native(state, state, native_envelope(state, changed),
                                 json.dumps(saved_response(old)).encode(), identity=changed)
        self.assertEqual(result["disposition"], "hold")
        self.assertEqual(result["reason"], "request_binding_mismatch")
        self.assertEqual(result["decision"]["native_identity"], changed)
        self.assertEqual(result["decision"]["native_usage"]["output_tokens"], 14)

    def test_saved_envelope_bytes_and_asset_manifest_are_both_bound(self):
        state = snapshot()
        raw = native_envelope(state)
        old = prepare_native(state, state, raw, identity=IDENTITY)
        response = json.dumps(saved_response(old)).encode()
        result = evaluate_native(state, state, raw + b" ", response, identity=IDENTITY)
        self.assertEqual(result["reason"], "request_binding_mismatch")
        self.assertEqual(result["decision"]["response_sha256"], old["decision"]["response_sha256"])
        self.assertNotEqual(result["decision"]["saved_response_sha256"],
                            old["decision"]["saved_response_sha256"])
        changed = {**old["asset_preparation"], "manifest_sha256": "c" * 64}
        with mock.patch("issue_reranker_assets.validate_manifest", return_value=changed):
            result = evaluate_native(state, state, raw, response, identity=IDENTITY)
        self.assertEqual(result["reason"], "request_binding_mismatch")

    def test_invalid_manifest_holds_with_original_native_decision(self):
        from issue_reranker_assets import RerankerAssetError

        state = snapshot()
        raw = native_envelope(state)
        with mock.patch("issue_reranker_assets.validate_manifest",
                        side_effect=RerankerAssetError("invalid_manifest")):
            result = prepare_native(state, state, raw, identity=IDENTITY)
        self.assertEqual(result["reason"], "reranker_manifest_unavailable")
        self.assertEqual(result["decision"]["disposition"], "duplicate_review")
        self.assertEqual(result["decision"]["native_usage"]["output_tokens"], 14)

    def test_stale_native_decision_and_nonduplicate_skip_reranker(self):
        state = snapshot()
        fresh = copy.deepcopy(state)
        fresh["body"] += " Include command aliases."
        with mock.patch("issue_triage_rerank.load_profiles", side_effect=AssertionError("profile read")):
            result = prepare_native(state, fresh, native_envelope(state), identity=IDENTITY)
            self.assertEqual(result["disposition"], "hold")
            self.assertEqual(result["reason"], "stale_snapshot")
            result = prepare_native(state, state, native_envelope(state, duplicate=False),
                                    identity=IDENTITY)
            self.assertEqual(result["disposition"], "not_applicable")
            self.assertEqual(result["decision"]["disposition"], "implementation_review")

    def test_invalid_rerank_preserves_native_evidence(self):
        state = snapshot()
        result = evaluate_native(state, state, native_envelope(state), b"{}", identity=IDENTITY)
        self.assertEqual(result["disposition"], "hold")
        self.assertEqual(result["decision"]["disposition"], "duplicate_review")
        self.assertEqual(result["decision"]["native_usage"]["total_tokens"], 526)
        self.assertIn("native_answers", result["decision"])

    def test_maintenance_cli_replays_native_decision_then_reranks_without_inference(self):
        state = snapshot()
        raw = native_envelope(state)
        prepared = prepare_native(state, state, raw, identity=IDENTITY)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {
                "snapshot.json": json.dumps(state).encode(),
                "identity.json": json.dumps(IDENTITY).encode(),
                "decision.json": raw,
                "rerank.json": json.dumps(saved_response(prepared)).encode(),
            }
            for name, data in files.items():
                (root / name).write_bytes(data)
            shared = ["--snapshot", str(root / "snapshot.json")]
            native = ["--identity", str(root / "identity.json")]
            commands = [
                ["triage-native", "prepare", *shared, *native],
                ["triage-native", "evaluate", *shared, *native,
                 "--fresh-snapshot", str(root / "snapshot.json"),
                 "--saved-response", str(root / "decision.json")],
                ["triage-rerank", "evaluate", *shared,
                 "--fresh-snapshot", str(root / "snapshot.json"),
                 "--native-identity", str(root / "identity.json"),
                 "--decision-response", str(root / "decision.json"),
                 "--rerank-response", str(root / "rerank.json")],
            ]
            reports = []
            with mock.patch.object(maintenance, "run_agent", side_effect=AssertionError("coding inference")):
                for command in commands:
                    stream = io.StringIO()
                    with contextlib.redirect_stdout(stream):
                        self.assertEqual(maintenance.main(command), 0)
                    reports.append(json.loads(stream.getvalue()))
            self.assertIn("request", reports[0])
            self.assertEqual(reports[1]["native_usage"]["output_tokens"], 14)
            self.assertEqual(reports[2]["rank_diagnostic"], "rank_agrees")
            self.assertEqual(reports[2]["decision"]["native_usage"]["output_tokens"], 14)
            self.assertEqual({name: (root / name).read_bytes() for name in files}, files)


if __name__ == "__main__":
    unittest.main()
