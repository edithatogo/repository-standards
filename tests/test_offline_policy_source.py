"""The qualification source may differ from HEAD only by its immutable pin."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPOSITORY = Path(__file__).resolve().parents[1]
SELECTOR = REPOSITORY / "security/offline-ai/provision/select_policy.py"
WORKFLOW = ".github/workflows/reusable-ai-sec-pipeline.yml"
FAILURE = "Runtime policy source verification failed\n"
ORIGINAL_PIN = "0" * 40
TEMPLATE = (
    "name: Fixture\njobs:\n  offline:\n    steps:\n"
    "      - uses: actions/checkout@" + "a" * 40 + "\n"
    "        with:\n          repository: owner/policy\n"
    "          ref: " + ORIGINAL_PIN + "\n"
    "      - run: docker run --entrypoint=bash --network none image /policy/run.sh\n"
)


class PolicySourceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="policy-source-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repository"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture.invalid")
        self.git("config", "core.hooksPath", "/dev/null")
        self.workflow = self.repo / WORKFLOW
        self.workflow.parent.mkdir(parents=True)
        self.workflow.write_text(TEMPLATE)
        (self.repo / "scanner.txt").write_text("committed policy\n")
        self.source = self.commit()
        self.attempt = 0

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args],
                                       stderr=subprocess.DEVNULL).decode().strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def head(self, content=None, pin=None):
        content = TEMPLATE if content is None else content
        pin = self.source if pin is None else pin
        self.workflow.write_text(content.replace(ORIGINAL_PIN, pin))
        return self.commit()

    def select(self):
        self.attempt += 1
        temporary = self.root / f"attempt-{self.attempt}"
        temporary.mkdir()
        output = temporary / "github-output"
        result = subprocess.run([sys.executable, "-I", str(SELECTOR), str(self.repo),
                                 str(temporary), str(output)], capture_output=True,
                                text=True, check=False, timeout=30)
        return result, output, temporary / "offline-qualified-policy"

    def assert_rejected(self):
        result, output, worktree = self.select()
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, FAILURE)
        self.assertFalse(output.exists())
        self.assertFalse(worktree.exists())

    def test_ref_only_change_is_accepted_and_exports_the_exact_source(self):
        head = self.head()
        result, output, worktree = self.select()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout + result.stderr, "")
        self.assertEqual(output.read_text(), f"path={worktree}\nsha={self.source}\n")
        self.assertEqual((worktree / WORKFLOW).read_bytes(), TEMPLATE.encode())
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_entrypoint_change_is_rejected(self):
        self.head(TEMPLATE.replace("--entrypoint=bash", "--entrypoint=true"))
        self.assert_rejected()

    def test_network_flag_change_is_rejected(self):
        self.head(TEMPLATE.replace("--network none", "--network host"))
        self.assert_rejected()

    def test_other_workflow_bytes_cannot_change_with_the_pin(self):
        for content in (TEMPLATE.replace("name: Fixture", "name: Other"),
                        TEMPLATE + "# changed comment\n", TEMPLATE.rstrip("\n"),
                        TEMPLATE.replace("ref: ", "ref:  ")):
            with self.subTest(content=content):
                self.head(content)
                self.assert_rejected()

    def test_extra_anchored_ref_in_head_is_rejected(self):
        self.head(TEMPLATE + "          ref: " + "b" * 40 + "\n")
        self.assert_rejected()

    def test_extra_ref_in_the_source_is_also_rejected(self):
        self.workflow.write_text(TEMPLATE + "          ref: " + "b" * 40 + "\n")
        self.source = self.commit()
        self.head(TEMPLATE)
        self.assert_rejected()

    def test_other_changed_paths_remain_rejected(self):
        (self.repo / "scanner.txt").write_text("different policy\n")
        self.head()
        self.assert_rejected()

    def test_existing_non_ancestor_pin_is_rejected(self):
        tree = self.git("rev-parse", self.source + "^{tree}")
        unrelated = self.git("commit-tree", tree, "-m", "unrelated source")
        self.head(pin=unrelated)
        self.assert_rejected()

    def test_mutable_or_malformed_pin_is_rejected(self):
        for pin in ("main", "a" * 39, "A" * 40, "a" * 41):
            with self.subTest(pin=pin):
                self.head(pin=pin)
                self.assert_rejected()

    def test_local_replace_ref_cannot_disguise_a_workflow_change(self):
        self.head(TEMPLATE.replace("--entrypoint=bash", "--entrypoint=true"))
        forged = self.git("commit-tree", self.git("rev-parse", "HEAD^{tree}"),
                          "-m", "replacement source")
        self.git("replace", self.source, forged)
        self.assert_rejected()

    def test_dirty_checkout_cannot_supply_uncommitted_selector_inputs(self):
        self.head()
        self.workflow.write_text(TEMPLATE.replace(ORIGINAL_PIN, self.source) + "# uncommitted\n")
        self.assert_rejected()
        self.git("restore", "--", WORKFLOW)
        (self.repo / "untracked-policy.txt").write_text("uncommitted\n")
        self.assert_rejected()

    def test_cli_failure_does_not_echo_source_or_arguments(self):
        result = subprocess.run([sys.executable, "-I", str(SELECTOR),
                                 "SYNTHETIC_PRIVATE_DIAGNOSTIC"], capture_output=True,
                                text=True, check=False, timeout=30)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, FAILURE)



class SelfBoundPolicySourceTests(unittest.TestCase):
    """Single-PR self-bound workflow identity must fail closed on every bypass."""

    @classmethod
    def setUpClass(cls):
        import yaml

        cls.workflow_path = REPOSITORY / WORKFLOW
        cls.workflow_bytes = cls.workflow_path.read_bytes()
        cls.workflow_text = cls.workflow_bytes.decode("utf-8")
        cls.document = yaml.load(cls.workflow_text, Loader=yaml.BaseLoader)
        cls.steps = cls.document["jobs"]["offline-security"]["steps"]
        cls.named = {step["name"]: step for step in cls.steps if "name" in step}

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="self-bound-policy-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repository"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture.invalid")
        self.git("config", "core.hooksPath", "/dev/null")
        self.workflow = self.repo / WORKFLOW
        self.workflow.parent.mkdir(parents=True)
        self.workflow.write_bytes(self.workflow_bytes)
        (self.repo / "scanner.txt").write_text("v1 policy\n", encoding="utf-8")
        self.initial = self.commit()
        self.attempt = 0

    def git(self, *args, cwd=None):
        target = self.repo if cwd is None else cwd
        return subprocess.check_output(
            ["git", "-C", str(target), *args], stderr=subprocess.DEVNULL
        ).decode().strip()

    def commit(self, message="fixture"):
        self.git("add", ".")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def select(self):
        self.attempt += 1
        temporary = self.root / f"attempt-{self.attempt}"
        temporary.mkdir()
        output = temporary / "github-output"
        result = subprocess.run(
            [sys.executable, "-I", str(SELECTOR), str(self.repo), str(temporary), str(output)],
            capture_output=True, text=True, check=False, timeout=30,
        )
        return result, output, temporary / "offline-qualified-policy"

    def assert_rejected(self):
        result, output, worktree = self.select()
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, FAILURE)
        self.assertFalse(output.exists())
        self.assertFalse(worktree.exists())

    def test_single_pr_policy_update_and_squash_require_zero_pin_followup(self):
        # Update policy data without touching any workflow SHA pin.
        (self.repo / "scanner.txt").write_text("v2 policy\n", encoding="utf-8")
        pr_head = self.commit("feat: single-PR policy update")
        result, output, worktree = self.select()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout + result.stderr, "")
        self.assertEqual(output.read_text(), f"path={worktree}\nsha={pr_head}\n")
        self.assertEqual((worktree / "scanner.txt").read_text(), "v2 policy\n")

        # Simulate a linear squash merge producing a brand-new commit SHA with the same tree.
        squashed = self.git("commit-tree", pr_head + "^{tree}", "-p", self.initial, "-m", "squash")
        self.git("checkout", "-q", "--detach", squashed)
        result2, output2, worktree2 = self.select()
        self.assertEqual(result2.returncode, 0, result2.stdout + result2.stderr)
        self.assertEqual(output2.read_text(), f"path={worktree2}\nsha={squashed}\n")
        self.assertEqual((worktree2 / "scanner.txt").read_text(), "v2 policy\n")

    def test_live_workflow_preserves_security_invariants_and_valid_shell(self):
        self.assertEqual(self.document["permissions"], {"contents": "read"})
        self.assertNotIn("zizmor: ignore", self.workflow_text)
        self.assertNotIn("github.workflow_sha", self.workflow_text)
        for step in self.steps:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^[\w/-]+@[0-9a-f]{40}$")
            if step.get("uses", "").startswith("actions/checkout@"):
                self.assertEqual(step["with"]["persist-credentials"], "false")
                self.assertEqual(step["with"]["submodules"], "false")
            if "run" in step:
                self.assertNotIn("${{", step["run"])
                check = subprocess.run(
                    ["bash", "-n"], input=step["run"], text=True,
                    capture_output=True, timeout=5,
                )
                self.assertEqual(check.returncode, 0, check.stderr)
        policy_checkout = self.named["Checkout central security policy without credentials"]
        self.assertEqual(policy_checkout["with"]["repository"], "edithatogo/repository-standards")
        self.assertEqual(policy_checkout["with"]["ref"], "${{ steps.policy_identity.outputs.sha }}")
        self.assertEqual(policy_checkout["with"]["path"], "policy")

    def _run_identity_guard(self, **overrides):
        step = self.named["Verify immutable central policy identity"]
        sha = "a" * 40
        expected_path = "edithatogo/repository-standards/.github/workflows/reusable-ai-sec-pipeline.yml"
        with tempfile.TemporaryDirectory(prefix="identity-guard-") as directory:
            output = Path(directory) / "github-output"
            env = {
                "PATH": "/usr/bin:/bin",
                "GITHUB_OUTPUT": str(output),
                "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
                "WORKFLOW_FILE_PATH": ".github/workflows/reusable-ai-sec-pipeline.yml",
                "WORKFLOW_SHA": sha,
                "WORKFLOW_REF": f"{expected_path}@{sha}",
                **overrides,
            }
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-c", step["run"]],
                env=env, capture_output=True, text=True, check=False, timeout=5,
            )
            emitted = output.read_text(encoding="utf-8") if output.exists() else ""
            return result, emitted

    def test_identity_guard_accepts_pinned_sha_workflow_ref_formats(self):
        sha = "0123456789abcdef0123456789abcdef01234567"
        expected_path = "edithatogo/repository-standards/.github/workflows/reusable-ai-sec-pipeline.yml"
        for ref in (f"{expected_path}@{sha}", f"{expected_path}@", expected_path):
            with self.subTest(ref=ref):
                result, emitted = self._run_identity_guard(WORKFLOW_SHA=sha, WORKFLOW_REF=ref)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(emitted, f"sha={sha}\n")

    def test_identity_guard_rejects_mutable_refs_forks_and_malformed_shas(self):
        expected_path = "edithatogo/repository-standards/.github/workflows/reusable-ai-sec-pipeline.yml"
        cases = (
            {"WORKFLOW_REF": f"{expected_path}@refs/heads/main"},
            {"WORKFLOW_REF": f"{expected_path}@main"},
            {"WORKFLOW_REF": f"{expected_path}@refs/tags/v1"},
            {"WORKFLOW_REF": f"{expected_path}@refs/pull/42/merge"},
            {"WORKFLOW_REF": f"{expected_path}@" + "b" * 40},
            {"WORKFLOW_REF": ""},
            {"WORKFLOW_REPOSITORY": "attacker/repository-standards"},
            {"WORKFLOW_REPOSITORY": "edithatogo/aegisworkbench"},
            {"WORKFLOW_REPOSITORY": ""},
            {"WORKFLOW_FILE_PATH": ".github/workflows/other.yml"},
            {"WORKFLOW_FILE_PATH": ""},
            {"WORKFLOW_SHA": ""},
            {"WORKFLOW_SHA": "main"},
            # A matching ref must never compensate for an invalid digest.
            {"WORKFLOW_SHA": "A" * 40, "WORKFLOW_REF": f"{expected_path}@" + "A" * 40},
            {"WORKFLOW_SHA": "a" * 39},
            {"WORKFLOW_SHA": "a" * 41},
            {"WORKFLOW_SHA": "A" * 40},
            {"WORKFLOW_SHA": "a" * 40 + "\n"},
            {"WORKFLOW_SHA": "a" * 39 + ";"},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides):
                result, emitted = self._run_identity_guard(**overrides)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(emitted, "")

    def test_post_checkout_guard_rejects_mismatched_dirty_or_replaced_policy(self):
        step = self.named["Verify checked-out policy identity"]
        with tempfile.TemporaryDirectory(prefix="checkout-guard-") as directory:
            workspace = Path(directory)
            policy = workspace / "policy"
            policy.mkdir()
            self.git("init", "-q", cwd=policy)
            self.git("config", "user.name", "fixture", cwd=policy)
            self.git("config", "user.email", "fixture.invalid", cwd=policy)
            (policy / "rule.txt").write_text("v1\n", encoding="utf-8")
            self.git("add", ".", cwd=policy)
            self.git("commit", "-qm", "v1", cwd=policy)
            sha1 = self.git("rev-parse", "HEAD", cwd=policy)

            def run_guard(policy_sha):
                return subprocess.run(
                    ["bash", "--noprofile", "--norc", "-c", step["run"]],
                    cwd=workspace,
                    env={"PATH": "/usr/bin:/bin", "POLICY_SHA": policy_sha},
                    capture_output=True, text=True, check=False, timeout=5,
                )

            self.assertEqual(run_guard(sha1).returncode, 0)
            self.assertNotEqual(run_guard("b" * 40).returncode, 0)
            self.assertNotEqual(run_guard("main").returncode, 0)

            # Dirty checkout must fail closed.
            (policy / "untracked.txt").write_text("tamper\n", encoding="utf-8")
            self.assertNotEqual(run_guard(sha1).returncode, 0)
            (policy / "untracked.txt").unlink()

            # A different HEAD commit must fail even if git replace aliases it.
            (policy / "rule.txt").write_text("v2\n", encoding="utf-8")
            self.git("commit", "-qam", "v2", cwd=policy)
            sha2 = self.git("rev-parse", "HEAD", cwd=policy)
            self.git("replace", sha2, sha1, cwd=policy)
            self.assertNotEqual(run_guard(sha1).returncode, 0)
            self.assertEqual(run_guard(sha2).returncode, 0)

    def test_selector_rejects_weakened_or_ambiguous_self_bound_workflows(self):
        mutations = (
            ("caller-workflow-sha", self.workflow_text.replace(
                "job.workflow_sha", "github.workflow_sha"
            )),
            ("mutable-ref", self.workflow_text.replace(
                "ref: ${{ steps.policy_identity.outputs.sha }}", "ref: main"
            )),
            ("github-sha-ref", self.workflow_text.replace(
                "ref: ${{ steps.policy_identity.outputs.sha }}", "ref: ${{ github.sha }}"
            )),
            ("foreign-repo", self.workflow_text.replace(
                "repository: edithatogo/repository-standards", "repository: attacker/repository-standards"
            )),
            ("persist-credentials", self.workflow_text.replace(
                "          ref: ${{ steps.policy_identity.outputs.sha }}\n          persist-credentials: false",
                "          ref: ${{ steps.policy_identity.outputs.sha }}\n          persist-credentials: true",
            )),
            ("submodules-enabled", self.workflow_text.replace(
                "          persist-credentials: false\n          submodules: false\n          path: policy",
                "          persist-credentials: false\n          submodules: true\n          path: policy",
            )),
            ("missing-post-verify", self.workflow_text.replace(
                "git --no-replace-objects -C policy rev-parse --verify 'HEAD^{commit}'",
                "echo skipped",
            )),
            ("conditional-identity", self.workflow_text.replace(
                "        id: policy_identity\n",
                "        id: policy_identity\n        if: false\n",
            )),
            ("continue-on-error", self.workflow_text.replace(
                "        id: policy_identity\n",
                "        id: policy_identity\n        continue-on-error: true\n",
            )),
            ("template-injection-in-run", self.workflow_text.replace(
                '[[ "$WORKFLOW_REPOSITORY" = "$expected_repo" ]]',
                '[[ "${{ job.workflow_repository }}" = "$expected_repo" ]]',
            )),
            ("mixed-pin-and-self-bound", self.workflow_text + "\n          ref: " + "c" * 40 + "\n"),
            ("emitted-ancestor-sha", self.workflow_text.replace(
                "printf 'sha=%s\\n' \"$WORKFLOW_SHA\" >> \"$GITHUB_OUTPUT\"",
                "printf 'sha=%s\\n' '" + "e" * 40 + "' >> \"$GITHUB_OUTPUT\"",
            )),
            ("appended-output-override", self.workflow_text.replace(
                "printf 'sha=%s\\n' \"$WORKFLOW_SHA\" >> \"$GITHUB_OUTPUT\"\n",
                "printf 'sha=%s\\n' \"$WORKFLOW_SHA\" >> \"$GITHUB_OUTPUT\"\n"
                "          printf 'sha=%s\\n' '" + "d" * 40 + "' >> \"$GITHUB_OUTPUT\"\n",
            )),
            ("commented-out-repo-guard", self.workflow_text.replace(
                '[[ "$WORKFLOW_REPOSITORY" = "$expected_repo" ]]',
                '# [[ "$WORKFLOW_REPOSITORY" = "$expected_repo" ]]',
            )),
            ("or-true-post-verify-bypass", self.workflow_text.replace(
                'test "$(git --no-replace-objects -C policy rev-parse --verify \'HEAD^{commit}\')" = "$POLICY_SHA"\n'
                '          test -z "$(git --no-replace-objects -C policy status --porcelain --untracked-files=all)"',
                'test "$(git --no-replace-objects -C policy rev-parse --verify \'HEAD^{commit}\')" = "$POLICY_SHA" || true\n'
                '          test -z "$(git --no-replace-objects -C policy status --porcelain --untracked-files=all)"',
            )),
            ("extra-checkout-option", self.workflow_text.replace(
                "          submodules: false\n          path: policy\n",
                "          submodules: false\n          path: policy\n          clean: false\n",
            )),
            ("missing-container-recheck", self.workflow_text.replace(
                '          test "$(git --no-replace-objects -C policy rev-parse --verify \'HEAD^{commit}\')" = "$POLICY_SHA"\n'
                '          archive_mount=()',
                '          archive_mount=()',
            )),
        )
        for label, mutated in mutations:
            with self.subTest(label=label):
                self.assertNotEqual(mutated, self.workflow_text, label)
                self.workflow.write_text(mutated, encoding="utf-8")
                self.commit(f"mutate {label}")
                self.assert_rejected()

    def test_selector_accepts_pinned_checkout_action_sha_bump(self):
        updated = self.workflow_text.replace(
            "uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n        with:\n          repository: edithatogo/repository-standards",
            "uses: actions/checkout@" + "f" * 40 + " # v7.0.2\n        with:\n          repository: edithatogo/repository-standards",
        )
        self.assertNotEqual(updated, self.workflow_text)
        self.workflow.write_text(updated, encoding="utf-8")
        head = self.commit("chore: bump checkout pin")
        result, output, worktree = self.select()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output.read_text(), f"path={worktree}\nsha={head}\n")

    def test_selector_rejects_dirty_checkout_in_self_bound_mode(self):
        (self.repo / "untracked.txt").write_text("dirty\n", encoding="utf-8")
        self.assert_rejected()

if __name__ == "__main__":
    unittest.main()
