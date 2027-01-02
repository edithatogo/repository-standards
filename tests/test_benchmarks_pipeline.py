"""Offline unit tests for the declarative local-model benchmarking pipeline."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmarks.common import (  # noqa: E402
    DEFAULT_MATRIX_PATH,
    DEFAULT_SCHEMA_PATH,
    load_matrix,
    result_path,
    validate_loopback_endpoint,
    write_result_record,
)
from benchmarks.plan import build_plan, validate_matrix  # noqa: E402
from benchmarks.post_hf_comments import DISCUSSION_TITLE, post_comments  # noqa: E402
from benchmarks.publish import (  # noqa: E402
    aggregate_summary,
    apply_promotions,
    render_leaderboard,
)
from benchmarks.runners.run_bfcl_subset import evaluate_bfcl_response  # noqa: E402


class BenchmarkPipelineTests(unittest.TestCase):
    def test_matrix_validates_against_schema(self) -> None:
        matrix = load_matrix(DEFAULT_MATRIX_PATH)
        self.assertEqual(validate_matrix(matrix, DEFAULT_SCHEMA_PATH), [])
        self.assertEqual(len(matrix["models"]), 5)
        self.assertEqual(len(matrix["benchmarks"]), 5)
        self.assertEqual(set(matrix["targets"].keys()), {"github-runner", "pleiadesnas"})

    def test_incremental_plan_skips_completed_and_backfills_new(self) -> None:
        matrix = load_matrix(DEFAULT_MATRIX_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            rdir = Path(tmp)
            p0 = build_plan(matrix, results_dir=rdir)
            self.assertEqual(p0["summary"]["per_target_missing"]["github-runner"], 20)
            self.assertEqual(p0["summary"]["per_target_missing"]["pleiadesnas"], 25)

            m0 = matrix["models"][0]
            dest = result_path(rdir, "github-runner", "bfcl-v4-subset", "v1", m0["id"])
            write_result_record(
                dest,
                target_id="github-runner",
                benchmark_id="bfcl-v4-subset",
                benchmark_version="v1",
                model=m0,
                status="completed",
                metrics={"pass_rate": 1.0, "tool_call_validity": 1.0, "wall_clock_seconds": 10.0, "oom_or_crash_rate": 0.0, "timeouts": 0, "total_tasks": 6},
                tasks=[],
                runtime={"harness": "mini-swe-agent", "mtp_verified": True},
            )
            # Smoke record must NOT mark a cell completed.
            smoke_dest = result_path(rdir, "pleiadesnas", "bfcl-v4-subset", "v1", m0["id"])
            write_result_record(
                smoke_dest,
                target_id="pleiadesnas",
                benchmark_id="bfcl-v4-subset",
                benchmark_version="v1",
                model=m0,
                status="smoke",
                metrics={"pass_rate": 1.0, "tool_call_validity": 1.0, "wall_clock_seconds": 5.0, "oom_or_crash_rate": 0.0, "timeouts": 0, "total_tasks": 1},
                tasks=[],
                runtime={"harness": "hermes-agent", "mtp_verified": True},
                smoke=True,
            )

            p1 = build_plan(matrix, results_dir=rdir)
            self.assertEqual(p1["summary"]["completed_cells"], 1)
            self.assertEqual(p1["summary"]["per_target_missing"]["github-runner"], 19)
            self.assertEqual(p1["summary"]["per_target_missing"]["pleiadesnas"], 25)

    def test_loopback_endpoint_guard(self) -> None:
        self.assertEqual(validate_loopback_endpoint("http://127.0.0.1:8080/v1/"), "http://127.0.0.1:8080/v1")
        with self.assertRaises(ValueError):
            validate_loopback_endpoint("https://api.openai.com/v1")

    def test_bfcl_evaluator(self) -> None:
        resp_ok = {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "list_pull_requests",
                                    "arguments": json.dumps(
                                        {"repo": "a/b", "state": "open", "limit": 5}
                                    ),
                                }
                            }
                        ]
                    }
                }
            ]
        }
        passed, valid, _ = evaluate_bfcl_response(
            resp_ok,
            {"mode": "tool_call", "name": "list_pull_requests", "args_exact": {"repo": "a/b", "state": "open", "limit": 5}},
        )
        self.assertTrue(passed and valid)

        resp_bad = {"choices": [{"message": {"tool_calls": [{"function": {"name": "x", "arguments": "{bad"}}]}}]}
        passed, valid, _ = evaluate_bfcl_response(resp_bad, {"mode": "tool_call", "name": "x"})
        self.assertFalse(passed)
        self.assertFalse(valid)

    def test_publish_scoring_gates_and_promotion(self) -> None:
        matrix = load_matrix(DEFAULT_MATRIX_PATH)
        m_base = matrix["models"][0]  # qwen3.5-9b-mtp
        m_win = matrix["models"][2]  # qwopus3.5-9b-coder-flash
        records = []
        for bench in matrix["benchmarks"]:
            if "github-runner" not in bench["applicable_targets"]:
                continue
            for model, pr in ((m_base, 0.50), (m_win, 1.00)):
                records.append(
                    {
                        "schema_version": 1,
                        "status": "completed",
                        "target": "github-runner",
                        "benchmark_id": bench["id"],
                        "benchmark_version": bench["version"],
                        "model": model,
                        "runtime": {"mtp_verified": True},
                        "metrics": {
                            "pass_rate": pr,
                            "tool_call_validity": 1.0,
                            "wall_clock_seconds": 60.0,
                            "median_task_seconds": 15.0,
                            "tokens_per_second": 18.0,
                            "timeouts": 0,
                            "total_tasks": 4,
                            "oom_or_crash_rate": 0.0,
                        },
                    }
                )
        summary = aggregate_summary(matrix, records)
        winner = summary["winners"]["github-runner"]["primary"]
        self.assertEqual(winner["model_id"], m_win["id"])
        self.assertGreater(winner["delta_vs_baseline"], 0.0)
        md = render_leaderboard(summary, matrix)
        self.assertIn(m_win["id"], md)

        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp)
            (fake / "managed-files").mkdir()
            (fake / "managed-files/manifest.json").write_text(
                json.dumps(
                    {
                        "local_agentic_maintenance": {
                            "tiers": {
                                "accurate": {"model_repo": "old/r", "model_file": "old.gguf"},
                                "fast": {"model_repo": "old/f", "model_file": "f.gguf"},
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            changes = apply_promotions(summary, repo_root=fake, dry_run=False)
            self.assertEqual(len(changes), 1)
            updated = json.loads((fake / "managed-files/manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                updated["local_agentic_maintenance"]["tiers"]["accurate"]["model_repo"],
                m_win["hf_repo"],
            )

    def test_hf_comment_idempotency(self) -> None:
        matrix = load_matrix(DEFAULT_MATRIX_PATH)
        summary = {
            "rows": [
                {
                    "target": "github-runner",
                    "tier": "primary",
                    "model_id": "qwen3.5-9b-mtp",
                    "hf_repo": "unsloth/Qwen3.5-9B-MTP-GGUF",
                    "gguf_file": "Qwen3.5-9B-Q4_K_M.gguf",
                    "revision": "9" * 40,
                    "quant": "Q4_K_M",
                    "supports_mtp": True,
                    "mtp_verified": True,
                    "pass_rate": 0.75,
                    "tool_call_validity": 0.95,
                    "median_task_seconds": 20.0,
                    "tokens_per_second": 14.5,
                    "delta_vs_baseline": 0.0,
                    "composite_score": 0.81,
                }
            ]
        }
        api = MagicMock()
        api.get_repo_discussions.return_value = []
        r1 = post_comments(summary, matrix, api, "edithatogo", dry_run=False)
        self.assertEqual(r1[0]["action"], "create")
        api.create_discussion.assert_called_once()

        marker_digest = r1[0]["digest"]
        api.reset_mock()
        api.get_repo_discussions.return_value = [SimpleNamespace(title=DISCUSSION_TITLE, num=7)]
        api.get_discussion_details.return_value = SimpleNamespace(
            events=[SimpleNamespace(content=f"<!-- edithatogo-local-bench-v1 digest={marker_digest} -->")]
        )
        r2 = post_comments(summary, matrix, api, "edithatogo", dry_run=False)
        self.assertEqual(r2[0]["action"], "noop")
        api.comment_discussion.assert_not_called()

        api.get_discussion_details.return_value = SimpleNamespace(events=[SimpleNamespace(content="old")])
        r3 = post_comments(summary, matrix, api, "edithatogo", dry_run=False)
        self.assertEqual(r3[0]["action"], "comment")
        api.comment_discussion.assert_called_once()

    def test_workflow_hygiene(self) -> None:
        raw = (ROOT / ".github/workflows/model-benchmark-suite.yml").read_text(encoding="utf-8")
        doc = yaml.safe_load(raw)
        self.assertEqual(doc["permissions"], {})
        self.assertIn("concurrency", doc)
        for job in doc["jobs"].values():
            for step in job["steps"]:
                self.assertNotIn("${{ inputs.", str(step.get("run", "")))
                uses = str(step.get("uses", ""))
                if uses and not uses.startswith("./"):
                    self.assertRegex(uses, r"@[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
