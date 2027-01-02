"""Contracts for the advisory local PR evaluator, without model/network calls."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("local_llama_eval", ROOT / ".github/scripts/local_llama_eval.py")
evaluator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evaluator)


def response(content=None, finish="stop"):
    if content is None:
        content = {"correctness_status": "PASS", "correctness_note": "No material defect found."}
    return {"choices": [{"finish_reason": finish, "message": {"content": json.dumps(content)}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}


class LocalLlamaEvalTests(unittest.TestCase):
    def test_bounded_non_thinking_request_and_valid_assessment(self):
        with patch.object(evaluator, "request_model", return_value=response()) as request:
            result = evaluator.review(["README.md"], "+Document the existing command.\n")
        payload = request.call_args.args[0]
        self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(payload["max_tokens"], 192)
        self.assertEqual(payload["response_format"]["schema"]["additionalProperties"], False)
        self.assertEqual(result["overall_verdict"], "PASS")
        self.assertTrue(result["model_assessment_available"])
        self.assertTrue(result["complete_diff_reviewed"])
        self.assertEqual(result["model_usage"]["completion_tokens"], 20)

    def test_missing_or_invalid_model_fields_never_default_to_pass(self):
        invalid = [{}, [], {"correctness_status": "PASS"},
                   {"correctness_status": "APPROVE", "correctness_note": "Fine"},
                   {"correctness_status": "PASS", "correctness_note": " "},
                   {"correctness_status": "PASS", "correctness_note": "x" * 301}]
        for payload in invalid:
            with self.subTest(payload=payload), patch.object(evaluator, "request_model", return_value=response(payload)):
                result = evaluator.review(["README.md"], "+change\n")
            self.assertEqual(result["overall_verdict"], "WARN")
            self.assertFalse(result["model_assessment_available"])

    def test_incomplete_or_malformed_response_is_not_accepted(self):
        for payload in [response(finish="length"), {}, [], {"choices": [None]}, {"choices": [{"finish_reason": "stop"}]}]:
            with self.subTest(payload=payload), patch.object(evaluator, "request_model", return_value=payload):
                result = evaluator.review(["README.md"], "+change\n")
            self.assertEqual(result["model_reason"], "invalid_model_response")
            self.assertFalse(result["complete_diff_reviewed"])

    def test_duplicate_response_members_are_rejected_at_both_json_boundaries(self):
        nested = response()
        nested["choices"][0]["message"]["content"] = (
            '{"correctness_status":"FAIL","correctness_status":"PASS",'
            '"correctness_note":"Ambiguous response."}'
        )
        with patch.object(evaluator, "request_model", return_value=nested):
            result = evaluator.review(["README.md"], "+change\n")
        self.assertEqual(result["model_reason"], "invalid_model_response")
        self.assertFalse(result["model_assessment_available"])
        valid = json.dumps(response())[1:]
        connection = MagicMock()
        connection.getresponse.return_value.status = 200
        connection.getresponse.return_value.read.return_value = ('{"choices":[],' + valid).encode()
        with patch.object(evaluator.http.client, "HTTPConnection", return_value=connection):
            result = evaluator.review(["README.md"], "+change\n")
        self.assertEqual(result["model_reason"], "invalid_model_response")
        self.assertEqual(result["overall_verdict"], "WARN")
        connection.close.assert_called_once()

    def test_timeout_is_preserved_without_retry_or_budget_increase(self):
        with patch.object(evaluator, "request_model", side_effect=TimeoutError) as request:
            result = evaluator.review(["README.md"], "+change\n")
        request.assert_called_once()
        self.assertEqual(evaluator.REQUEST_SECONDS, 120)
        self.assertEqual(result["model_reason"], "request_timeout")
        self.assertFalse(result["model_assessment_available"])
        self.assertEqual(result["overall_verdict"], "WARN")

    def test_truncated_diff_cannot_claim_complete_review(self):
        with patch.object(evaluator, "request_model", return_value=response()):
            result = evaluator.review(["README.md"], "x" * (evaluator.DIFF_LIMIT + 1))
        self.assertTrue(result["model_assessment_available"])
        self.assertFalse(result["complete_diff_reviewed"])
        self.assertEqual(result["overall_verdict"], "WARN")

    def test_secret_pattern_is_not_sent_to_model(self):
        with patch.object(evaluator, "request_model") as request:
            result = evaluator.review(["README.md"], "+" + "AKIA" + "A" * 16)
        request.assert_not_called()
        self.assertEqual(result["hygiene_status"], "FAIL")
        self.assertEqual(result["overall_verdict"], "FAIL")

    def test_model_authored_note_is_not_retained_or_published(self):
        model_note = "source-snippet-must-not-escape-7c2a"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / "event.json"
            event.write_text(json.dumps({"pull_request": {"base": {"sha": "a" * 40}, "head": {"sha": "b" * 40}}}))
            step_summary = root / "step-summary.md"
            output = root / "outputs.jsonl"
            env = {"GITHUB_EVENT_PATH": str(event), "RUNNER_TEMP": directory,
                   "GITHUB_STEP_SUMMARY": str(step_summary), "GH_AW_SAFE_OUTPUTS": str(output)}
            with patch.dict(os.environ, env), \
                 patch.object(evaluator, "pr_diff", return_value=({}, ["README.md"], "+change\n")), \
                 patch.object(evaluator, "request_model", return_value=response({
                     "correctness_status": "WARN", "correctness_note": model_note,
                 })), contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(evaluator.main(), 0)
            receipt = json.loads((root / "agent-eval-gate-summary.json").read_text())
            self.assertEqual(receipt["model_status"], "WARN")
            self.assertEqual(receipt["model_note"], evaluator.MODEL_NOTE_NOT_PUBLISHED)
            published = [
                stdout.getvalue(),
                (root / "agent-eval-gate-summary.md").read_text(),
                step_summary.read_text(),
                output.read_text(),
                (root / "agent-eval-gate-summary.json").read_text(),
            ]
            for sink, content in enumerate(published):
                with self.subTest(sink=sink):
                    self.assertTrue(model_note not in content, f"model note leaked to output sink {sink}")

    def test_hygiene_renderer_emits_only_fixed_pattern_names(self):
        with patch.object(evaluator, "request_model", return_value=response()):
            result = evaluator.review(["README.md"], "+change\n")
        unexpected = "AKIA" + "A" * 16
        result["hygiene_pattern_labels"] = [unexpected, "GitHub token"]
        text = evaluator.markdown(result)
        self.assertIn("GitHub token", text)
        self.assertTrue(unexpected not in text, "Unrecognized value reached hygiene output")

    def test_git_failure_produces_unknown_receipt_without_fallback_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / "event.json"
            event.write_text(json.dumps({"pull_request": {"base": {"sha": "a" * 40}, "head": {"sha": "b" * 40}}}))
            env = {"GITHUB_EVENT_PATH": str(event), "RUNNER_TEMP": directory,
                   "GH_AW_SAFE_OUTPUTS": str(root / "outputs.jsonl")}
            with patch.dict(os.environ, env), patch.object(evaluator, "git", side_effect=subprocess.CalledProcessError(1, "git")), patch.object(evaluator, "request_model") as request, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(evaluator.main(), 0)
            request.assert_not_called()
            receipt = json.loads((root / "agent-eval-gate-summary.json").read_text())
            self.assertEqual(receipt["model_reason"], "diff_unavailable")
            self.assertEqual(receipt["hygiene_status"], "WARN")
            self.assertFalse(receipt["admission_authority"])
            outputs = (root / "outputs.jsonl").read_text().splitlines()
            self.assertEqual(len(outputs), 1)
            self.assertEqual(json.loads(outputs[0])["type"], "add_comment")
            self.assertEqual((root / "outputs.jsonl").stat().st_mode & 0o777, 0o600)

    def test_safe_output_append_rejects_symlink_without_touching_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "untouched.txt"
            target.write_text("unchanged\n")
            output = root / "outputs.jsonl"
            output.symlink_to(target)
            env = {"GITHUB_EVENT_PATH": str(root / "missing-event.json"),
                   "RUNNER_TEMP": directory, "GH_AW_SAFE_OUTPUTS": str(output)}
            with patch.dict(os.environ, env), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(OSError):
                    evaluator.main()
            self.assertEqual(target.read_text(), "unchanged\n")

    def test_event_revisions_are_validated_before_git(self):
        with patch.object(evaluator, "git") as git:
            with self.assertRaises(ValueError):
                evaluator.pr_diff({"pull_request": {"base": {"sha": "main"}, "head": {"sha": "b" * 40}}})
        git.assert_not_called()

    def test_exact_pr_diff_excludes_unrelated_new_base_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def run(*args):
                return subprocess.run(["git", "-C", directory, *args], check=True, capture_output=True, text=True).stdout.strip()
            def commit(message):
                run("add", ".")
                run("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", message)
                return run("rev-parse", "HEAD")
            run("init", "-q", "-b", "main")
            (root / "README.md").write_text("base\n")
            commit("base")
            run("checkout", "-qb", "candidate")
            (root / "README.md").write_text("candidate\n")
            head = commit("candidate")
            run("checkout", "-q", "main")
            (root / "unrelated.md").write_text("unrelated\n")
            base = commit("new main")
            run("checkout", "-q", "candidate")
            previous = Path.cwd()
            try:
                os.chdir(root)
                source, files, diff = evaluator.pr_diff({"pull_request": {"base": {"sha": base}, "head": {"sha": head}}})
            finally:
                os.chdir(previous)
            self.assertEqual(source, {"base_sha": base, "head_sha": head})
            self.assertEqual(files, ["README.md"])
            self.assertIn("+candidate", diff)
            self.assertNotIn("unrelated", diff)
            self.assertEqual(run("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
