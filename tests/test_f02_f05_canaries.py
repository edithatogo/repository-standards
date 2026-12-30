"""Security, structural, and executable tests for F02/F05 canaries and reusable identity binding."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

CHECKOUT_PIN = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
SETUP_PYTHON_PIN = "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
UPLOAD_ARTIFACT_PIN = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"


def load_workflow(filename: str) -> tuple[str, dict]:
    path = WORKFLOWS / filename
    text = path.read_text(encoding="utf-8")
    doc = yaml.load(text, Loader=yaml.BaseLoader)
    return text, doc


class CanaryWorkflowContractTests(unittest.TestCase):
    def test_reusable_f05_installs_complete_release_evidence_tooling(self) -> None:
        _, workflow = load_workflow("supply-chain-evidence.yml")
        steps = workflow["jobs"]["verify-contract"]["steps"]
        install = next(step for step in steps if step.get("name") == "Install hash-verified contract schema tooling")
        verify = next(step for step in steps if step.get("id") == "verify")
        self.assertIn(
            "--only-binary=:all: --require-hashes -r standards/tooling/release-evidence-requirements.txt",
            install["run"],
        )
        self.assertEqual(install["if"], verify["if"])
        self.assertLess(steps.index(install), steps.index(verify))

    def _assert_common_canary_invariants(
        self,
        filename: str,
        job_name: str,
        expected_paths: set[str],
        expected_unittest_target: str,
        expected_cli_script: str,
        expected_requirements: str,
    ) -> dict:
        text, doc = load_workflow(filename)
        self.assertEqual(doc["permissions"], {"contents": "read"})
        self.assertNotIn("zizmor: ignore", text)
        self.assertNotIn("secrets.", text)
        self.assertNotIn("pull_request_target", doc["on"])
        self.assertEqual(set(doc["on"]), {"pull_request", "workflow_dispatch"})
        pr_paths = set(doc["on"]["pull_request"]["paths"])
        self.assertTrue(
            expected_paths.issubset(pr_paths),
            f"Missing trigger paths in {filename}: {expected_paths - pr_paths}",
        )
        self.assertEqual(doc["concurrency"]["cancel-in-progress"], "true")
        self.assertIn("github.event.pull_request.number || github.ref", doc["concurrency"]["group"])

        self.assertEqual(set(doc["jobs"]), {job_name})
        job = doc["jobs"][job_name]
        self.assertEqual(job["permissions"], {"contents": "read"})
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertIn("timeout-minutes", job)
        self.assertNotIn("continue-on-error", job)

        steps = job["steps"]
        uses_list = [step["uses"] for step in steps if "uses" in step]
        self.assertEqual(
            uses_list,
            [CHECKOUT_PIN, SETUP_PYTHON_PIN, UPLOAD_ARTIFACT_PIN],
        )
        for step in steps:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^[\w./-]+@[0-9a-f]{40}$")
            if step.get("uses") == CHECKOUT_PIN:
                self.assertEqual(step["with"]["persist-credentials"], "false")
                self.assertEqual(step["with"]["submodules"], "false")
            if step.get("uses") == SETUP_PYTHON_PIN:
                self.assertEqual(step["with"]["python-version"], "3.15.1")
            if step.get("uses") == UPLOAD_ARTIFACT_PIN:
                self.assertEqual(step["if"], "always()")
                self.assertEqual(step["with"]["if-no-files-found"], "error")
                self.assertIn("github.run_id", step["with"]["name"])
                self.assertIn("github.run_attempt", step["with"]["name"])
            if "run" in step:
                self.assertNotIn("${{", step["run"])
                self.assertEqual(step.get("shell"), "bash")
                syntax = subprocess.run(
                    ["bash", "-n"],
                    input=step["run"],
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=5,
                )
                self.assertEqual(syntax.returncode, 0, syntax.stderr)

        run_blob = "\n".join(step["run"] for step in steps if "run" in step)
        self.assertIn("scripts/prepare_ci_python.py --with-pip", run_blob)
        self.assertIn(f"--only-binary=:all: --require-hashes -r {expected_requirements}", run_blob)
        self.assertIn(f"python -W error -m unittest -v {expected_unittest_target}", run_blob)
        self.assertIn(expected_cli_script, run_blob)
        return doc

    def test_central_required_contexts_are_real_pull_request_jobs(self) -> None:
        for filename, context in (("policy-gate.yml", "policy-gate"), ("privacy-secrets.yml", "privacy-and-secrets"),
                                  ("source-quality.yml", "dependency-review")):
            _, workflow = load_workflow(filename)
            self.assertFalse(workflow["on"]["pull_request"])
            self.assertIn("merge_group", workflow["on"])
            self.assertEqual(workflow["permissions"], {"contents": "read"})
            job = workflow["jobs"][context]
            self.assertEqual(job.get("name", context), context)
            self.assertNotIn("continue-on-error", job)
            if context != "dependency-review":
                self.assertNotIn("if", job)
        _, quality = load_workflow("source-quality.yml")
        job = quality["jobs"]["dependency-review"]
        self.assertEqual(job["if"], "github.event_name == 'pull_request' || github.event_name == 'merge_group'")
        review = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/dependency-review-action@"))
        self.assertNotIn("if", review)
        self.assertNotIn("continue-on-error", review)
        self.assertEqual(review["with"].get("warn-only", "false"), "false")
        self.assertEqual(review["with"].get("vulnerability-check", "true"), "true")
        self.assertEqual(set(review["with"]["fail-on-scopes"].split(", ")), {"runtime", "development", "unknown"})

    def test_f02_enforcement_canary_contract_and_executable_cli_evidence(self) -> None:
        doc = self._assert_common_canary_invariants(
            "f02-enforcement-canary.yml",
            "f02-enforcement-canary",
            {
                "schemas/enforcement-policy.schema.json",
                "scripts/f02_enforcement_policy.py",
                "tests/test_f02_enforcement_policy.py",
                ".github/workflows/f02-enforcement-canary.yml",
                "profiles/**",
            },
            "tests/test_f02_enforcement_policy.py",
            "f02_enforcement_policy.py",
            "tooling/estate-evidence-requirements.txt",
        )
        cli_step = next(
            step
            for step in doc["jobs"]["f02-enforcement-canary"]["steps"]
            if step.get("name", "").startswith("Exercise F02 CLI")
        )
        with tempfile.TemporaryDirectory(prefix="f02-canary-test-") as tmp:
            env = {
                **os.environ,
                "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}",
                "RUNNER_TEMP": tmp,
                "GITHUB_SHA": "a" * 40,
                "GITHUB_RUN_ID": "12345",
                "GITHUB_RUN_ATTEMPT": "1",
            }
            proc = subprocess.run(
                ["bash", "--noprofile", "--norc", "-c", cli_step["run"]],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            evidence_file = Path(tmp) / "f02-enforcement-canary" / "evidence.json"
            self.assertTrue(evidence_file.is_file())
            evidence = json.loads(evidence_file.read_text(encoding="utf-8"))
            self.assertIs(evidence["write_authorized"], False)
            self.assertIs(evidence["live_enforcement_verified"], False)
            self.assertEqual(evidence["cases"]["gate_allow_zero_approvals"]["decision"], "allow")
            self.assertEqual(evidence["cases"]["gate_deny_skipped_check"]["decision"], "deny")
            self.assertEqual(
                evidence["cases"]["gate_deny_missing_conversation_observation"]["decision"],
                "deny",
            )
            self.assertEqual(
                evidence["cases"]["plan_fail_closed_duplicate_json_key"]["reason"],
                "duplicate_json_key",
            )

    def test_f05_supply_chain_canary_contract_and_executable_cli_evidence(self) -> None:
        doc = self._assert_common_canary_invariants(
            "f05-supply-chain-canary.yml",
            "f05-supply-chain-canary",
            {
                "schemas/release-supply-chain-v1.schema.json",
                "scripts/release_supply_chain.py",
                "scripts/native_release_profile.py",
                "tests/test_release_supply_chain.py",
                "tests/fixtures/release-supply-chain*",
                ".github/workflows/f05-supply-chain-canary.yml",
                "tooling/release-evidence-requirements.txt",
                "tooling/estate-evidence-requirements.txt",
            },
            "tests/test_release_supply_chain.py",
            "release_supply_chain.py",
            "tooling/release-evidence-requirements.txt",
        )
        f05_runs = "\n".join(
            step["run"] for step in doc["jobs"]["f05-supply-chain-canary"]["steps"] if "run" in step
        )
        self.assertNotIn("tooling/community-bootstrap", f05_runs)
        self.assertIn("import release_supply_chain; import native_release_profile", f05_runs)
        cli_step = next(
            step
            for step in doc["jobs"]["f05-supply-chain-canary"]["steps"]
            if step.get("name", "").startswith("Exercise F05 CLI")
        )
        with tempfile.TemporaryDirectory(prefix="f05-canary-test-") as tmp:
            env = {
                **os.environ,
                "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}",
                "RUNNER_TEMP": tmp,
                "GITHUB_SHA": "b" * 40,
                "GITHUB_RUN_ID": "67890",
                "GITHUB_RUN_ATTEMPT": "2",
            }
            proc = subprocess.run(
                ["bash", "--noprofile", "--norc", "-c", cli_step["run"]],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            evidence_file = Path(tmp) / "f05-supply-chain-canary" / "evidence.json"
            self.assertTrue(evidence_file.is_file())
            evidence = json.loads(evidence_file.read_text(encoding="utf-8"))
            self.assertIs(evidence["write_authorized"], False)
            self.assertIs(evidence["publish_authorized"], False)
            self.assertIs(evidence["hosted_attestation_verified"], False)
            self.assertEqual(evidence["cases"]["fixture_offline_hold"]["returncode"], 1)
            self.assertEqual(evidence["cases"]["fixture_offline_hold"]["status"], "held")
            self.assertEqual(
                evidence["cases"]["negative_forged_hosted_pass"]["reason"],
                "unsupported_slsa_level_claim",
            )
            self.assertEqual(
                evidence["cases"]["negative_forged_offline_pass"]["reason"],
                "verification_status_mismatch",
            )
            self.assertEqual(
                evidence["cases"]["negative_digest_mismatch"]["reason"],
                "digest_mismatch",
            )
            self.assertEqual(
                evidence["cases"]["negative_mutable_toolchain"]["reason"],
                "mutable_toolchain_reference",
            )
            self.assertEqual(
                evidence["cases"]["negative_untrusted_pr_publication"]["reason"],
                "untrusted_pr_publication",
            )
            self.assertEqual(
                evidence["cases"]["negative_stale_vulnerability_db"]["reason"],
                "invalid_vulnerability_db",
            )


class ReusableMergeConflictIdentityGuardTests(unittest.TestCase):
    EXPECTED_REPO = "edithatogo/repository-standards"
    EXPECTED_FILE = ".github/workflows/reusable-merge-conflict-reconcile.yml"
    EXPECTED_PATH = f"{EXPECTED_REPO}/{EXPECTED_FILE}"

    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow_text, cls.doc = load_workflow(Path(cls.EXPECTED_FILE).name)
        cls.steps = cls.doc["jobs"]["reconcile"]["steps"]
        cls.guard_step = cls.steps[0]

    def _run_guard(self, **overrides: str) -> subprocess.CompletedProcess[str]:
        sha = "0123456789abcdef0123456789abcdef01234567"
        env = {
            "PATH": "/usr/bin:/bin",
            "STANDARDS_REVISION": sha,
            "WORKFLOW_REPOSITORY": self.EXPECTED_REPO,
            "WORKFLOW_FILE_PATH": self.EXPECTED_FILE,
            "WORKFLOW_SHA": sha,
            "WORKFLOW_REF": f"{self.EXPECTED_PATH}@{sha}",
            "CALLER_REPOSITORY": "edithatogo/consumer-repo",
            "CALLER_REF": "refs/heads/main",
            "CALLER_SHA": "f" * 40,
            **overrides,
        }
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-c", self.guard_step["run"]],
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )

    def test_identity_guard_structure_and_injection_hygiene(self) -> None:
        self.assertEqual(self.doc["permissions"], {"contents": "read", "pull-requests": "read"})
        self.assertNotIn("zizmor: ignore", self.workflow_text)
        self.assertNotIn("github.workflow_sha", self.workflow_text)
        self.assertEqual(self.guard_step["shell"], "bash")
        self.assertNotIn("${{", self.guard_step["run"])
        self.assertIn("LC_ALL=C", self.guard_step["run"])
        self.assertEqual(
            self.guard_step["env"],
            {
                "STANDARDS_REVISION": "${{ inputs.standards_revision }}",
                "WORKFLOW_REPOSITORY": "${{ job.workflow_repository }}",
                "WORKFLOW_FILE_PATH": "${{ job.workflow_file_path }}",
                "WORKFLOW_SHA": "${{ job.workflow_sha }}",
                "WORKFLOW_REF": "${{ job.workflow_ref }}",
                "CALLER_REPOSITORY": "${{ github.repository }}",
                "CALLER_REF": "${{ github.ref }}",
                "CALLER_SHA": "${{ github.sha }}",
                "EVENT_NAME": "${{ github.event_name }}",
                "EVENT_ACTION": "${{ github.event.action || '' }}",
                "EVENT_PR": "${{ github.event.pull_request.number || '' }}",
                "EVENT_PR_HEAD_SHA": "${{ github.event.pull_request.head.sha || '' }}",
                "EVENT_PR_BASE_REF": "${{ github.event.pull_request.base.ref || '' }}",
                "EVENT_PR_BASE_SHA": "${{ github.event.pull_request.base.sha || '' }}",
            },
        )
        syntax = subprocess.run(
            ["bash", "-n"],
            input=self.guard_step["run"],
            text=True,
            capture_output=True,
            check=False,
            timeout=5,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

    def test_identity_guard_accepts_pinned_remote_and_trusted_local_main_callers(self) -> None:
        sha = "abcdef0123456789abcdef0123456789abcdef01"
        # External consumer pinned by 40-hex SHA
        for ref in (f"{self.EXPECTED_PATH}@{sha}", f"{self.EXPECTED_PATH}@", self.EXPECTED_PATH):
            with self.subTest(caller="remote", ref=ref):
                res = self._run_guard(
                    STANDARDS_REVISION=sha,
                    WORKFLOW_SHA=sha,
                    WORKFLOW_REF=ref,
                    CALLER_REPOSITORY="edithatogo/consumer-repo",
                    CALLER_REF="refs/heads/feature",
                    CALLER_SHA="9" * 40,
                )
                self.assertEqual(res.returncode, 0, res.stderr)

        # Local caller (merge-conflict-reconcile.yml) on trusted main branch
        with self.subTest(caller="local_main"):
            res = self._run_guard(
                STANDARDS_REVISION=sha,
                WORKFLOW_SHA=sha,
                WORKFLOW_REF=f"{self.EXPECTED_PATH}@refs/heads/main",
                CALLER_REPOSITORY=self.EXPECTED_REPO,
                CALLER_REF="refs/heads/main",
                CALLER_SHA=sha,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_identity_guard_rejects_dual_pin_drift_forks_wrong_path_mutable_and_non_hex(self) -> None:
        sha = "0123456789abcdef0123456789abcdef01234567"
        other_sha = "b" * 40
        negative_cases = (
            # Dual-pin drift: caller uses @sha but passes different inputs.standards_revision
            ("dual_pin_drift_remote", {"STANDARDS_REVISION": other_sha}),
            (
                "dual_pin_drift_local",
                {
                    "STANDARDS_REVISION": other_sha,
                    "WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/heads/main",
                    "CALLER_REPOSITORY": self.EXPECTED_REPO,
                    "CALLER_REF": "refs/heads/main",
                    "CALLER_SHA": sha,
                },
            ),
            # Fork / wrong repository
            ("fork_repo_remote", {"WORKFLOW_REPOSITORY": "attacker/repository-standards"}),
            (
                "fork_repo_local",
                {
                    "WORKFLOW_REPOSITORY": "attacker/repository-standards",
                    "CALLER_REPOSITORY": "attacker/repository-standards",
                    "WORKFLOW_REF": f"attacker/repository-standards/{self.EXPECTED_FILE}@refs/heads/main",
                    "CALLER_SHA": sha,
                },
            ),
            ("empty_repo", {"WORKFLOW_REPOSITORY": ""}),
            # Wrong workflow file path
            ("wrong_file_path", {"WORKFLOW_FILE_PATH": ".github/workflows/other.yml"}),
            ("empty_file_path", {"WORKFLOW_FILE_PATH": ""}),
            # Non-hex / malformed SHAs (including matching malformed ref + input)
            ("empty_workflow_sha", {"WORKFLOW_SHA": ""}),
            ("branch_as_sha", {"WORKFLOW_SHA": "main", "STANDARDS_REVISION": "main", "WORKFLOW_REF": f"{self.EXPECTED_PATH}@main"}),
            ("short_sha_39", {"WORKFLOW_SHA": "a" * 39, "STANDARDS_REVISION": "a" * 39, "WORKFLOW_REF": f"{self.EXPECTED_PATH}@{'a' * 39}"}),
            ("long_sha_41", {"WORKFLOW_SHA": "a" * 41, "STANDARDS_REVISION": "a" * 41, "WORKFLOW_REF": f"{self.EXPECTED_PATH}@{'a' * 41}"}),
            ("uppercase_sha", {"WORKFLOW_SHA": "A" * 40, "STANDARDS_REVISION": "A" * 40, "WORKFLOW_REF": f"{self.EXPECTED_PATH}@{'A' * 40}"}),
            ("trailing_newline_sha", {"WORKFLOW_SHA": sha + "\n", "STANDARDS_REVISION": sha + "\n"}),
            ("shell_metachar_sha", {"WORKFLOW_SHA": "a" * 39 + ";", "STANDARDS_REVISION": "a" * 39 + ";"}),
            # Mutable refs from remote callers
            ("remote_refs_heads_main", {"WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/heads/main"}),
            ("remote_short_main", {"WORKFLOW_REF": f"{self.EXPECTED_PATH}@main"}),
            ("remote_tag_ref", {"WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/tags/v1"}),
            ("remote_pr_merge_ref", {"WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/pull/42/merge"}),
            ("remote_mismatched_ref_sha", {"WORKFLOW_REF": f"{self.EXPECTED_PATH}@{other_sha}"}),
            ("empty_workflow_ref", {"WORKFLOW_REF": ""}),
            # Local caller abuse (PR ref, feature branch, or mismatched caller SHA)
            (
                "local_pr_ref_disguised",
                {
                    "WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/heads/main",
                    "CALLER_REPOSITORY": self.EXPECTED_REPO,
                    "CALLER_REF": "refs/pull/42/merge",
                    "CALLER_SHA": sha,
                },
            ),
            (
                "local_feature_branch_ref",
                {
                    "WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/heads/feature",
                    "CALLER_REPOSITORY": self.EXPECTED_REPO,
                    "CALLER_REF": "refs/heads/feature",
                    "CALLER_SHA": sha,
                },
            ),
            (
                "local_main_mismatched_caller_sha",
                {
                    "WORKFLOW_REF": f"{self.EXPECTED_PATH}@refs/heads/main",
                    "CALLER_REPOSITORY": self.EXPECTED_REPO,
                    "CALLER_REF": "refs/heads/main",
                    "CALLER_SHA": other_sha,
                },
            ),
        )
        for label, overrides in negative_cases:
            with self.subTest(case=label):
                res = self._run_guard(**overrides)
                self.assertNotEqual(res.returncode, 0, f"Expected rejection for {label}")


class ReusableUVObserverIdentityGuardTests(ReusableMergeConflictIdentityGuardTests):
    EXPECTED_FILE = ".github/workflows/reusable-merge-conflict-reconcile-uv.yml"
    EXPECTED_PATH = f"{ReusableMergeConflictIdentityGuardTests.EXPECTED_REPO}/{EXPECTED_FILE}"

    def test_standard_workflow_cannot_supply_the_uv_identity(self) -> None:
        standard = ReusableMergeConflictIdentityGuardTests
        result = self._run_guard(
            WORKFLOW_FILE_PATH=standard.EXPECTED_FILE,
            WORKFLOW_REF=f"{standard.EXPECTED_PATH}@0123456789abcdef0123456789abcdef01234567",
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
