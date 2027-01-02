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

    def test_hosted_inspection_uses_only_existing_read_app_configuration(self) -> None:
        workflow = (REPO / ".github/workflows/opentofu-validate.yml").read_text(encoding="utf-8")
        job = workflow.split("  inspect-live-settings:", 1)[1]
        self.assertIn("python3 -I scripts/estate_audit_credential.py settings-inspect", job)
        self.assertIn("ESTATE_AUDIT_AUTH_MODE: app", job)
        for name in (
            "ESTATE_AUDIT_APP_ID",
            "ESTATE_AUDIT_INSTALLATION_ID",
            "ESTATE_AUDIT_INSTALLATION_SELECTION",
        ):
            self.assertIn(name + ": ${{ vars." + name + " }}", job)
        for name in ("ESTATE_AUDIT_APP_PRIVATE_KEY", "ESTATE_AUDIT_REPOSITORY_IDS"):
            self.assertIn(name + ": ${{ secrets." + name + " }}", job)
        for forbidden in (
            "GITHUB_TOKEN:",
            "GH_TOKEN:",
            "GH_PAT",
            "ESTATE_AUDIT_TOKEN:",
            "contents: write",
            "pull-requests: write",
        ):
            self.assertNotIn(forbidden, job)
        self.assertIn("github.event.repository.default_branch", job)
        self.assertIn("github.repository == 'edithatogo/repository-standards'", job)


class OpenTofuInspectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        spec = importlib.util.spec_from_file_location(
            "inspect_settings", TOFU_DIR / "inspect_settings.py"
        )
        cls.inspection = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.inspection)

    def setUp(self) -> None:
        self.api = mock.Mock()
        self.metadata = {
            "id": 1318044577,
            "full_name": "edithatogo/repository-standards",
            "private": False,
            **{
                name: False if name.startswith(("allow_", "delete_")) else "PRIVATE-MESSAGE"
                for name in self.inspection.MERGE_FIELDS
            },
        }
        self.api.request_json.return_value = self.metadata
        patcher = mock.patch.object(self.inspection, "_build_client", return_value=self.api)
        self.build_client = patcher.start()
        self.addCleanup(patcher.stop)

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
            self.assertEqual(
                set(resource),
                {
                    "address",
                    "import_id",
                    "numeric_id",
                    "actions",
                    "changed_public_attributes",
                    "unassessed_change_count",
                },
            )
            self.assertEqual(resource["changed_public_attributes"], [])
            self.assertEqual(resource["unassessed_change_count"], 0)

    def test_changed_public_names_never_expose_values_or_unlisted_keys(self) -> None:
        plan = self.plan()
        change = plan["resource_changes"][0]["change"]
        change["actions"] = ["update"]
        change["before"].update(allow_auto_merge=False, description="private-old-value")
        change["after"].update(allow_auto_merge=True, description="private-new-value")
        change["before"]["private_value"] = "old-secret"
        change["after"]["private_value"] = "new-secret"
        change["after"]["secret-key-do-not-publish"] = {"nested-secret": "secret-value"}
        change["after"]["security_and_analysis"] = [{"secret_scanning": "sensitive-value"}]
        summary = self.inspection.summarize_plan(plan, 2)
        resource = summary["resources"][0]
        self.assertEqual(resource["changed_public_attributes"], ["allow_auto_merge", "description"])
        self.assertEqual(resource["unassessed_change_count"], 3)
        self.assertEqual(summary["drift"], "detected")
        serialized = json.dumps(summary)
        for forbidden in (
            "private-old-value",
            "private-new-value",
            "private_value",
            "old-secret",
            "new-secret",
            "secret-key-do-not-publish",
            "nested-secret",
            "secret-value",
            "security_and_analysis",
            "secret_scanning",
            "sensitive-value",
            "before",
            "after",
        ):
            self.assertNotIn(forbidden, serialized)

    def test_unknown_or_sensitive_changes_are_counted_without_publishing_names(self) -> None:
        plan = self.plan()
        change = plan["resource_changes"][0]["change"]
        change["actions"] = ["update"]
        change["before"].update(description="old-secret", topics=["old-topic"], archived=False)
        change["after"].update(description="new-secret", topics=[None], archived=True)
        change["after_unknown"] = {"topics": [True], "unlisted-unknown": True}
        change["before_sensitive"] = {"description": True}
        change["after_sensitive"] = {"archived": True}
        resource = self.inspection.summarize_plan(plan, 2)["resources"][0]
        self.assertEqual(resource["changed_public_attributes"], [])
        self.assertEqual(resource["unassessed_change_count"], 4)
        for name in ("description", "topics", "archived", "unlisted-unknown"):
            self.assertNotIn(name, json.dumps(resource))

    def test_rule_changes_publish_only_top_level_public_names(self) -> None:
        plan = self.plan()
        change = plan["resource_changes"][1]["change"]
        change["actions"] = ["update"]
        change["before"]["rules"] = [{"private_nested_name": "old-private-value"}]
        change["after"]["rules"] = [{"private_nested_name": "new-private-value"}]
        resource = self.inspection.summarize_plan(plan, 2)["resources"][1]
        self.assertEqual(resource["changed_public_attributes"], ["rules"])
        self.assertEqual(resource["unassessed_change_count"], 0)
        self.assertNotIn("private", json.dumps(resource))

    def test_malformed_unknown_and_sensitive_masks_fail_closed(self) -> None:
        for mask_name in ("after_unknown", "before_sensitive", "after_sensitive"):
            for bad in ([], True, {"description": "not-a-boolean"}, {"topics": [1]}):
                with self.subTest(mask=mask_name, value=bad), self.assertRaises(ValueError):
                    plan = self.plan(["update"])
                    plan["resource_changes"][0]["change"][mask_name] = bad
                    self.inspection.summarize_plan(plan, 2)

    def test_empty_unknown_masks_do_not_invent_unassessed_changes(self) -> None:
        plan = self.plan()
        plan["resource_changes"][0]["change"]["after_unknown"] = {
            "absent_false": False,
            "absent_list": [],
            "absent_object": {},
        }
        resource = self.inspection.summarize_plan(plan, 0)["resources"][0]
        self.assertEqual(resource["changed_public_attributes"], [])
        self.assertEqual(resource["unassessed_change_count"], 0)

    def test_presence_probe_is_fixed_get_and_never_publishes_values(self) -> None:
        self.metadata["credential-shaped-private-key"] = "PRIVATE-TOKEN"
        self.metadata.pop("allow_auto_merge")
        projection = self.inspection.repository_field_presence("WORKFLOW-TOKEN")
        self.build_client.assert_called_once_with("WORKFLOW-TOKEN")
        self.api.request_json.assert_called_once_with(
            "GET",
            "/repos/edithatogo/repository-standards",
            max_retries=0,
            max_response_bytes=64 * 1024,
            expected_statuses=frozenset({200}),
        )
        self.assertEqual(projection["missing"], ["allow_auto_merge"])
        self.assertEqual(projection["invalid"], [])
        self.assertEqual(
            projection["present"], sorted(self.inspection.MERGE_FIELDS - {"allow_auto_merge"})
        )
        self.assertEqual(projection["status"], "incomplete")
        for forbidden in (
            "PRIVATE-MESSAGE",
            "credential-shaped-private-key",
            "PRIVATE-TOKEN",
            "WORKFLOW-TOKEN",
        ):
            self.assertNotIn(forbidden, json.dumps(projection))

    def test_null_wrong_type_or_empty_merge_fields_are_unobserved(self) -> None:
        self.assertEqual(
            self.inspection.repository_field_presence("WORKFLOW-TOKEN")["status"], "complete"
        )  # False flags are observed, not missing.
        for name in sorted(self.inspection.MERGE_FIELDS):
            invalid_values = (
                (None, 0, 1, "false", {}, [])
                if name.startswith(("allow_", "delete_"))
                else (None, "", "  ", False, 1, {}, [])
            )
            for value in invalid_values:
                with self.subTest(name=name, value=value):
                    self.api.request_json.return_value = {**self.metadata, name: value}
                    projection = self.inspection.repository_field_presence("WORKFLOW-TOKEN")
                    self.assertEqual(projection["status"], "incomplete")
                    self.assertEqual(projection["invalid"], [name])
                    self.assertEqual(projection["missing"], [])
                    self.assertEqual(projection["present"], sorted(self.inspection.MERGE_FIELDS))
                    self.assertNotIn("PRIVATE-MESSAGE", json.dumps(projection))

    def test_presence_failure_and_wrong_identity_do_not_claim_fields_missing(self) -> None:
        cases = [
            self.inspection.GitHubAPIError("private diagnostics WORKFLOW-TOKEN", status=403),
            {**self.metadata, "id": 1},
            {**self.metadata, "full_name": "unrelated/repository"},
            {**self.metadata, "private": True},
            [],
        ]
        for response in cases:
            with self.subTest(response=response):
                self.api.request_json.side_effect = (
                    response if isinstance(response, Exception) else None
                )
                self.api.request_json.return_value = response
                projection = self.inspection.repository_field_presence("WORKFLOW-TOKEN")
                self.assertIn(projection["status"], {"unavailable", "identity_mismatch"})
                self.assertIsNone(projection["present"])
                self.assertIsNone(projection["missing"])
                self.assertIsNone(projection["invalid"])
                self.assertNotIn("private diagnostics", json.dumps(projection))
                self.assertNotIn("WORKFLOW-TOKEN", json.dumps(projection))

    def test_incomplete_presence_preserves_native_drift_and_rejects_clean_claim(self) -> None:
        for native_exit, invalid in ((0, False), (2, False), (0, True), (2, True)):
            with (
                self.subTest(native_exit=native_exit, invalid=invalid),
                tempfile.TemporaryDirectory() as temporary,
            ):
                self.api.request_json.return_value = {
                    "id": 1318044577,
                    "full_name": "edithatogo/repository-standards",
                    "private": False,
                }
                if invalid:
                    self.api.request_json.return_value = {**self.metadata, "allow_auto_merge": None}
                plan = self.plan(["update"] if native_exit == 2 else ["no-op"])

                def native_command(command, **kwargs):
                    self.assertEqual(kwargs["env"]["GITHUB_TOKEN"], "WORKFLOW-TOKEN")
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
                        payload = json.dumps(plan)
                    return subprocess.CompletedProcess(
                        command, native_exit if command[1] == "plan" else 0, payload, ""
                    )

                output = Path(temporary) / "public.json"
                with (
                    mock.patch.dict(
                        os.environ,
                        {
                            "GITHUB_SHA": "b" * 40,
                            "GITHUB_TOKEN": "WORKFLOW-TOKEN",
                            "GH_TOKEN": "OTHER-TOKEN",
                            "RUNNER_TEMP": temporary,
                        },
                    ),
                    mock.patch.object(
                        self.inspection.subprocess, "run", side_effect=native_command
                    ),
                ):
                    self.assertEqual(self.inspection.inspect_settings(output), native_exit or 1)
                self.build_client.assert_called_with("WORKFLOW-TOKEN")
                receipt = json.loads(output.read_text())
                self.assertEqual(receipt["plan_exit_code"], native_exit)
                self.assertEqual(
                    receipt["drift"], "detected" if native_exit else "none_for_managed_settings"
                )
                self.assertEqual(receipt["drift_scope"], "native_provider_plan")
                self.assertEqual(receipt["access_outcome"], "incomplete_repository_observation")
                self.assertEqual(
                    receipt["repository_field_presence"]["missing"],
                    [] if invalid else sorted(self.inspection.MERGE_FIELDS),
                )
                self.assertEqual(
                    receipt["repository_field_presence"]["invalid"],
                    ["allow_auto_merge"] if invalid else [],
                )
                self.assertNotIn("WORKFLOW-TOKEN", output.read_text())
                self.assertNotIn("OTHER-TOKEN", output.read_text())
                self.assertEqual(list(Path(temporary).iterdir()), [output])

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
