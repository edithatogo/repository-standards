"""Typed maintenance outcomes preserve source bindings and native patch gates."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from local_agent_maintenance import validate_candidate_diff
from local_semantic_output import decode, validate_output


class SemanticOutputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.repo / "README.md").write_text("Original\n", encoding="utf-8")
        self.git("add", "README.md")
        self.git("commit", "-qm", "Synthetic baseline")
        self.binding = {
            "repository_id": 123,
            "repository": "example/project",
            "source_sha": self.git("rev-parse", "HEAD").strip(),
            "work_item_id": "issue:7",
            "work_item_sha256": "a" * 64,
            "policy_sha256": "b" * 64,
        }
        self.verification = {
            "schema_version": 1,
            "repository": "example/project",
            "revision": self.binding["source_sha"],
            "generated_at": "2026-12-28T11:00:00Z",
            "result": "pass",
            "checks": [{"name": "native-tests", "result": "pass"}],
        }

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, capture_output=True, check=True, text=True
        ).stdout

    def proposal(self, kind, **extra):
        return {
            "schema_version": 1,
            "kind": kind,
            "binding": copy.deepcopy(self.binding),
            "summary": "Synthetic observation of the requested work item.",
            "evidence_sha256": [self.receipt_digest(self.verification)] if kind == "no_change" else ["c" * 64],
            **extra,
        }

    def receipt_digest(self, receipt):
        return hashlib.sha256(json.dumps(
            receipt, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode()).hexdigest()

    def validate(self, proposal, **extra):
        return validate_output(proposal, self.binding, self.repo, **extra)

    def test_assessment_is_valid_without_patch_and_has_no_authority(self):
        result = self.validate(self.proposal("assessment"))
        self.assertTrue(result["valid"])
        self.assertEqual(result["kind"], "assessment")
        self.assertEqual(result["patch_sha256"], "")
        for flag in ("semantic_accepted", "identity_verified", "inference_authorized",
                     "write_authorized", "merge_authorized", "close_authorized"):
            self.assertIs(result[flag], False)
        self.assertNotIn("summary", result)

    def test_empty_assessment_is_not_evidence_and_not_patch(self):
        for field, value in (("summary", "  "), ("evidence_sha256", [])):
            with self.subTest(field=field):
                proposal = self.proposal("assessment")
                proposal[field] = value
                self.assertFalse(self.validate(proposal)["valid"])
        result = self.validate(self.proposal("patch", patch_sha256="d" * 64))
        self.assertFalse(result["valid"])
        self.assertEqual(result["reason"], "invalid_patch")

    def test_patch_reuses_native_validator_and_exact_patch_digest(self):
        (self.repo / "README.md").write_text("Changed\n", encoding="utf-8")
        native = validate_candidate_diff(self.repo)
        proposal = self.proposal("patch", patch_sha256=native["patch_sha256"])
        result = self.validate(proposal)
        self.assertTrue(result["valid"])
        self.assertEqual(result["patch_sha256"], native["patch_sha256"])
        proposal["patch_sha256"] = "d" * 64
        self.assertEqual(self.validate(proposal)["reason"], "patch_binding_mismatch")

    def test_native_protected_path_rejection_survives_typed_envelope(self):
        path = self.repo / ".github/workflows/test.yml"
        path.parent.mkdir(parents=True)
        path.write_text("name: Test\n", encoding="utf-8")
        native = validate_candidate_diff(self.repo)
        self.assertFalse(native["valid"])
        result = self.validate(self.proposal("patch", patch_sha256=native["patch_sha256"]))
        self.assertEqual(result["reason"], "invalid_patch")

    def test_all_nonpatch_kinds_reject_worktree_mutations(self):
        (self.repo / "untracked.txt").write_text("Changed\n", encoding="utf-8")
        for kind, extra in (
            ("assessment", {}),
            ("disposition", {"disposition": "unknown", "decision_request_sha256": "d" * 64,
                             "decision_response_sha256": "e" * 64}),
            ("no_change", {}),
            ("abstain", {"reason": "insufficient_evidence"}),
        ):
            with self.subTest(kind=kind):
                result = self.validate(self.proposal(kind, **extra), verification=self.verification)
                self.assertEqual(result["reason"], "unexpected_mutation")

    def test_no_change_requires_passed_native_evidence_at_exact_source(self):
        proposal = self.proposal("no_change")
        self.assertEqual(self.validate(proposal)["reason"], "native_evidence_required")
        result = self.validate(proposal, verification=self.verification)
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_sha256"], hashlib.sha256(json.dumps(
            self.verification, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode()).hexdigest())
        for key, value in (("result", "partial"), ("revision", "f" * 40),
                           ("repository", "example/other"), ("checks", []),
                           ("checks", [{"name": "native-tests", "result": "skip"}]),
                           ("checks", [{"name": "native-tests", "result": "pass",
                                        "duration_seconds": -1}])):
            with self.subTest(key=key, value=value):
                receipt = {**self.verification, key: value}
                self.assertFalse(self.validate(proposal, verification=receipt)["valid"])

    def test_no_change_requires_cited_verification_digest(self):
        proposal = self.proposal("no_change")
        proposal["evidence_sha256"] = ["f" * 64]
        result = self.validate(proposal, verification=self.verification)
        self.assertFalse(result["valid"])
        self.assertEqual(result["reason"], "native_evidence_binding_mismatch")

    def test_no_change_explicitly_rejects_unsupported_native_receipt_fields(self):
        for key, value in (("seed", {}), ("seed", 1),
                           ("artifacts", [{"path": "result.json"}]), ("artifacts", []),
                           ("quality_metrics", {"line_coverage_percent": 101}),
                           ("quality_metrics", {})):
            with self.subTest(key=key, value=value):
                receipt = {**self.verification, key: value}
                proposal = self.proposal("no_change", evidence_sha256=[self.receipt_digest(receipt)])
                self.assertEqual(self.validate(proposal, verification=receipt)["reason"],
                                 "invalid_native_evidence")

    def test_no_change_requires_rfc3339_timestamp_syntax(self):
        for stamp in ("2026-12-28 11:00:00Z", "20261228T110000Z", "2026-W53-1T11:00:00Z",
                      "2026-12-28T11:00:00+10:30:00", "2026-12-28T11:00:00",
                      "2026-02-30T11:00:00Z"):
            with self.subTest(stamp=stamp):
                receipt = {**self.verification, "generated_at": stamp}
                proposal = self.proposal("no_change", evidence_sha256=[self.receipt_digest(receipt)])
                self.assertEqual(self.validate(proposal, verification=receipt)["reason"],
                                 "invalid_native_evidence")
        for stamp in ("2026-12-28T11:00:00.123456Z", "2026-12-28T21:00:00+10:00"):
            with self.subTest(stamp=stamp):
                receipt = {**self.verification, "generated_at": stamp}
                proposal = self.proposal("no_change", evidence_sha256=[self.receipt_digest(receipt)])
                self.assertTrue(self.validate(proposal, verification=receipt)["valid"])

    def test_every_binding_field_is_compared_to_fresh_expected_context(self):
        for field, value in (("repository_id", 456), ("repository", "example/other"),
                             ("source_sha", "f" * 40), ("work_item_id", "issue:8"),
                             ("work_item_sha256", "d" * 64), ("policy_sha256", "e" * 64)):
            with self.subTest(field=field):
                proposal = self.proposal("assessment")
                proposal["binding"][field] = value
                self.assertEqual(self.validate(proposal)["reason"], "stale_binding")

    def test_expected_context_must_match_observed_git_head(self):
        proposal = self.proposal("assessment")
        self.git("commit", "--allow-empty", "-qm", "Advance source")
        self.assertEqual(self.validate(proposal)["reason"], "source_head_mismatch")

    def test_disposition_retains_separate_native_decision_evidence(self):
        proposal = self.proposal("disposition", disposition="unknown",
                                 decision_request_sha256="d" * 64,
                                 decision_response_sha256="e" * 64)
        result = self.validate(proposal)
        self.assertTrue(result["valid"])
        self.assertEqual(result["disposition"], "unknown")
        proposal["decision_request_sha256"] = "invalid"
        self.assertFalse(self.validate(proposal)["valid"])

    def test_abstention_does_not_require_fabricated_evidence(self):
        proposal = self.proposal("abstain", reason="model_unavailable")
        proposal["evidence_sha256"] = []
        result = self.validate(proposal)
        self.assertTrue(result["valid"])
        self.assertEqual(result["abstention_reason"], "model_unavailable")

    def test_invalid_fields_and_boolean_numeric_identity_are_refused(self):
        for field, value in (("schema_version", True), ("kind", "success"),
                             ("close_authorized", True), ("summary", "x" * 4097),
                             ("evidence_sha256", ["c" * 64, "c" * 64])):
            with self.subTest(field=field):
                proposal = self.proposal("assessment")
                proposal[field] = value
                self.assertFalse(self.validate(proposal)["valid"])
        expected = {**self.binding, "repository_id": True}
        self.assertFalse(validate_output(self.proposal("assessment"), expected, self.repo)["valid"])

    def test_json_decoder_refuses_duplicate_keys_constants_and_oversize(self):
        for raw in (b'{"kind": "patch", "kind": "assessment"}', b'{"x":NaN}',
                    b'{"x":1e999}', b'[]', b' ' * 131073, b'\xff'):
            with self.subTest(raw=raw[:40]):
                with self.assertRaises(ValueError):
                    decode(raw)

    def test_cli_omits_proposal_text_without_changing_source(self):
        with tempfile.TemporaryDirectory() as packet:
            packet = Path(packet)
            proposal = packet / "proposal.json"
            binding = packet / "binding.json"
            proposal.write_text(json.dumps(self.proposal("assessment")), encoding="utf-8")
            binding.write_text(json.dumps(self.binding), encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "scripts/local_semantic_output.py"
            result = subprocess.run(
                [sys.executable, str(script), "--proposal", str(proposal),
                 "--binding", str(binding), "--repo-dir", str(self.repo)],
                capture_output=True, text=True, check=True,
            )
            receipt = json.loads(result.stdout)
            self.assertTrue(receipt["valid"])
            self.assertNotIn("summary", receipt)
            self.assertEqual(self.git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
