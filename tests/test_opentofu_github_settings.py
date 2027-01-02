"""Tests for infra/github-settings OpenTofu configuration."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
TOFU_DIR = REPO / "infra" / "github-settings"


class OpenTofuGithubSettingsTests(unittest.TestCase):
    def test_opentofu_files_match_live_settings_contract(self) -> None:
        for name in (
            "versions.tf",
            "main.tf",
            "imports.tf",
            "README.md",
            ".terraform.lock.hcl",
            "tests/settings.tftest.hcl",
        ):
            self.assertTrue((TOFU_DIR / name).is_file(), f"Missing {name}")
        main_tf = (TOFU_DIR / "main.tf").read_text(encoding="utf-8")
        for name, value in (
            ("delete_branch_on_merge", "true"),
            ("allow_squash_merge", "true"),
            ("allow_merge_commit", "false"),
            ("allow_rebase_merge", "false"),
            ("required_linear_history", "true"),
            ("required_review_thread_resolution", "true"),
            ("strict_required_status_checks_policy", "true"),
            ("required_approving_review_count", "0"),
            ("prevent_destroy", "true"),
        ):
            self.assertRegex(main_tf, rf"\b{name}\s*=\s*{value}\b")
        gitignore = (REPO / ".gitignore").read_text(encoding="utf-8")
        for pattern in (".terraform/", "*.tfstate", "*.tfstate.*"):
            self.assertIn(pattern, gitignore)

    def test_native_plan_tests_and_readonly_lockfile_are_wired(self) -> None:
        workflow = (REPO / ".github/workflows/opentofu-validate.yml").read_text(encoding="utf-8")
        self.assertIn("tofu_version: '1.13.0'", workflow)
        self.assertIn("init -backend=false -lockfile=readonly", workflow)
        self.assertIn('tofu -chdir="$test_dir" test', workflow)
        self.assertIn(
            "cp infra/github-settings/{main.tf,versions.tf,.terraform.lock.hcl}", workflow
        )
        native_tests = (TOFU_DIR / "tests/settings.tftest.hcl").read_text(encoding="utf-8")
        self.assertIn('mock_provider "github"', native_tests)
        self.assertNotRegex(native_tests, r"command\s*=\s*apply")
        imports = (TOFU_DIR / "imports.tf").read_text(encoding="utf-8")
        self.assertRegex(imports, r'id\s*=\s*"repository-standards"')
        self.assertRegex(imports, r'id\s*=\s*"repository-standards:29688322"')
        versions = (TOFU_DIR / "versions.tf").read_text(encoding="utf-8")
        self.assertRegex(versions, r'owner\s*=\s*"edithatogo"')
        lockfile = (TOFU_DIR / ".terraform.lock.hcl").read_text(encoding="utf-8")
        self.assertRegex(lockfile, r'version\s*=\s*"6.13.0"')
        self.assertIn(
            "zh:5dd05dee677f6ebdbed00cbb1b9be444ab2d1062d345cbc9ec50a47cb41b8622",
            lockfile,
        )

    def test_audit_security_and_analysis_helper(self) -> None:
        import sys

        scripts_dir = str(REPO / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import f02_apply_settings as fas

        res = fas.audit_security_and_analysis(
            {
                "description": "Executable repo standards",
                "topics": ["github-actions", "security"],
                "security_and_analysis": {
                    "secret_scanning": {"status": "enabled"},
                    "secret_scanning_push_protection": {"status": "enabled"},
                    "dependabot_security_updates": {"status": "disabled"},
                },
            }
        )
        self.assertTrue(res["has_description"])
        self.assertEqual(res["topic_count"], 2)
        self.assertTrue(res["security_and_analysis"]["secret_scanning"])
        self.assertFalse(res["security_and_analysis"]["dependabot_security_updates"])


class OpenTofuInspectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        spec = importlib.util.spec_from_file_location(
            "inspect_settings", TOFU_DIR / "inspect_settings.py"
        )
        cls.inspection = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.inspection)

    def plan(self, actions=None):
        return {
            "complete": True,
            "resource_changes": [
                {
                    "address": address,
                    "change": {
                        "before": {field: numeric_id, "private_value": "do-not-publish"},
                        "after": {field: numeric_id, "private_value": "do-not-publish"},
                        "actions": actions or ["no-op"],
                    },
                }
                for address, (_, field, numeric_id) in self.inspection.IDENTITIES.items()
            ],
        }

    def test_summary_retains_only_identity_actions_and_scope(self) -> None:
        summary = self.inspection.summarize_plan(self.plan(), 0)
        self.assertEqual(summary["drift"], "none_for_managed_settings")
        self.assertEqual(summary["action_counts"], {"no-op": 2})
        self.assertNotIn("do-not-publish", json.dumps(summary))
        self.assertNotIn("private_value", json.dumps(summary))
        for resource in summary["resources"]:
            self.assertEqual(set(resource), {"address", "import_id", "numeric_id", "actions"})

    def test_drift_and_incomplete_native_evidence_fail_closed(self) -> None:
        drift_plan = self.plan(["update"])
        self.assertEqual(self.inspection.summarize_plan(drift_plan, 2)["drift"], "detected")
        invalid_plans = [
            (drift_plan, 0),
            (self.plan(), 2),
            ({**self.plan(), "complete": False}, 0),
            ({**self.plan(), "deferred_changes": [{"reason": "unknown"}]}, 0),
        ]
        wrong_identity = copy.deepcopy(self.plan())
        wrong_identity["resource_changes"][0]["change"]["before"]["repo_id"] = 1
        invalid_plans.append((wrong_identity, 0))
        extra_resource = copy.deepcopy(self.plan())
        extra_resource["resource_changes"].append({"address": "github_repository.other"})
        invalid_plans.append((extra_resource, 0))
        for plan, exit_code in invalid_plans:
            with self.subTest(plan=plan, exit_code=exit_code), self.assertRaises(ValueError):
                self.inspection.summarize_plan(plan, exit_code)

    def test_access_failure_publishes_unknown_without_private_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runner = root / "runner"
            runner.mkdir()
            output = root / "public.json"
            failure = subprocess.CompletedProcess([], 1, "private-token", "403 secret-state")
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "GITHUB_SHA": "a" * 40,
                        "GITHUB_TOKEN": "private-token",
                        "RUNNER_TEMP": str(runner),
                    },
                ),
                mock.patch.object(self.inspection.subprocess, "run", return_value=failure),
            ):
                self.assertEqual(self.inspection.inspect_settings(output), 1)
            summary = json.loads(output.read_text())
            self.assertEqual(summary["access_outcome"], "inaccessible_or_unobserved")
            self.assertEqual(summary["drift"], "unknown")
            self.assertFalse(summary["durable_backend_commissioned"])
            self.assertNotIn("private-token", output.read_text())
            self.assertNotIn("secret-state", output.read_text())
            self.assertEqual(list(runner.iterdir()), [])

    def test_observation_imports_only_disposable_state_and_propagates_drift(self) -> None:
        commands = []

        def native_command(command, **kwargs):
            commands.append(command[1:])
            self.assertNotIn("apply", command)
            self.assertEqual(kwargs["env"]["TF_DATA_DIR"], str(kwargs["cwd"] / ".terraform"))
            self.assertNotIn("TF_LOG", kwargs["env"])
            payload = ""
            if command[1] == "version":
                payload = json.dumps(
                    {
                        "terraform_version": "1.13.0",
                        "provider_selections": {
                            self.inspection.PROVIDER: "6.13.0",
                        },
                    }
                )
            elif command[1] == "show":
                payload = json.dumps(self.plan(["update"]))
            return subprocess.CompletedProcess(
                command, 2 if command[1] == "plan" else 0, payload, ""
            )

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "public.json"
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "GITHUB_SHA": "b" * 40,
                        "GITHUB_TOKEN": "read-token",
                        "TF_LOG": "TRACE",
                        "RUNNER_TEMP": temporary,
                    },
                ),
                mock.patch.object(self.inspection.subprocess, "run", side_effect=native_command),
            ):
                self.assertEqual(self.inspection.inspect_settings(output), 2)
            summary = json.loads(output.read_text())
            self.assertEqual(summary["drift"], "detected")
            self.assertTrue(summary["native_versions_verified"])
            self.assertFalse(summary["settings_apply_invoked"])
            self.assertEqual(
                {tuple(command[-2:]) for command in commands if command[0] == "import"},
                {(address, values[0]) for address, values in self.inspection.IDENTITIES.items()},
            )
            self.assertEqual(list(Path(temporary).iterdir()), [output])


if __name__ == "__main__":
    unittest.main()
