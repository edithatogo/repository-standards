"""Unit tests for local-only OpenHands escalation guardrails."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import f02_apply_settings as f02  # noqa: E402
import fleet_rollout as fr  # noqa: E402
import local_agent_escalation as lae  # noqa: E402


class LocalEscalationTests(unittest.TestCase):
    def test_accepts_loopback_and_private_lan(self) -> None:
        self.assertEqual(
            lae.validate_local_endpoint("http://127.0.0.1:11434/v1"),
            "http://127.0.0.1:11434/v1",
        )
        self.assertEqual(
            lae.validate_local_endpoint("http://localhost:8000/v1"),
            "http://localhost:8000/v1",
        )
        self.assertEqual(
            lae.validate_local_endpoint("http://192.168.1.50:11434/v1"),
            "http://192.168.1.50:11434/v1",
        )
        self.assertEqual(
            lae.validate_local_endpoint("http://100.100.1.1:11434/v1"),
            "http://100.100.1.1:11434/v1",
        )

    def test_rejects_cloud_and_public_endpoints(self) -> None:
        for bad in (
            "https://api.openai.com/v1",
            "https://api.anthropic.com/v1",
            "https://openrouter.ai/api/v1",
            "https://example.com/v1",
            "http://8.8.8.8:11434/v1",
        ):
            with self.assertRaises(ValueError, msg=bad):
                lae.validate_local_endpoint(bad)

    def test_strips_github_tokens_from_sandbox_env(self) -> None:
        env = lae.build_sandbox_env(
            "http://127.0.0.1:11434/v1",
            "qwen3:8b",
            extra={
                "GH_TOKEN": "secret",
                "GITHUB_TOKEN": "secret",
                "LLM_BASE_URL": "https://api.openai.com/v1",
                "LLM_MODEL": "gpt-4o",
                "LLM_API_KEY": "sk-evil",
                "llm_base_url": "https://api.anthropic.com/v1",
                "SAFE_FLAG": "1",
            },
        )
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertEqual(env["LLM_BASE_URL"], "http://127.0.0.1:11434/v1")
        self.assertEqual(env["LLM_MODEL"], "qwen3:8b")
        self.assertEqual(env["LLM_API_KEY"], "local-only-no-cloud")
        self.assertNotIn("llm_base_url", env)
        self.assertEqual(env["SAFE_FLAG"], "1")

    def test_eligibility_requires_agent_required_status(self) -> None:
        self.assertFalse(lae.is_eligible_escalation({"status": "held", "repository": "a/b", "operation_key": "k"}))
        self.assertTrue(lae.is_eligible_escalation({"status": "agent-required", "repository": "a/b", "operation_key": "k"}))

    def test_fleet_rollout_defaults_to_dry_run(self) -> None:
        cmd = fr.build_command(
            repos=["edithatogo/a"],
            branch="chore/test",
            commit_message="m",
            pr_title="t",
            script_path="./run.sh",
            apply=False,
            concurrency=4,
        )
        self.assertIn("--dry-run", cmd)
        self.assertIn("--skip-forks", cmd)

    def test_f02_preserves_branch_retention_and_squash(self) -> None:
        self.assertIs(f02.STANDARD_REPO_PATCH["delete_branch_on_merge"], False)
        self.assertIs(f02.STANDARD_REPO_PATCH["allow_squash_merge"], True)


if __name__ == "__main__":
    unittest.main()
