"""Require hosted exact-source coverage; generic discovery previously skipped five cases."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/privacy-guard-tests.yml"
SOURCE = "8a66f716147604cb2480d91886b415f8c298e343"
MERGE = "2b69ac7f8336a6fdbb1a9fa78b25329c2bd85b2e"
FETCH = "Fetch immutable Models Lang prompt evidence"
VERIFY = "Verify exact Models Lang source and copy boundaries"
RETAIN = "Retain Models Lang source-canary log and summary"
MODULES = ["test_secrets_models_lang_prompt_source_review", "test_secrets_merge_copies"]


class PromptSourceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.document = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        self.job = self.document["jobs"]["behavioral-tests"]
        self.steps = self.job["steps"]
        self.named = {step["name"]: step for step in self.steps if "name" in step}

    def step(self, name):
        self.assertIn(name, self.named, "Required exact-source coverage step is absent")
        return self.named[name]

    def test_existing_permissions_runtime_timeout_and_discovery_remain(self):
        self.assertEqual(self.document["permissions"], {"contents": "read"})
        self.assertEqual(set(self.document["jobs"]), {"behavioral-tests", "canary-scan"})
        self.assertEqual(self.job["runs-on"], "ubuntu-24.04")
        self.assertEqual(self.job["timeout-minutes"], "20")
        self.assertNotIn("env", self.job)
        pythons = [step["with"]["python-version"] for step in self.steps
                   if step.get("uses", "").startswith("actions/setup-python@")]
        self.assertEqual(pythons, ["3.15.1"])
        self.assertEqual(self.named["Install locked scanners"]["run"].strip(),
                         'bash privacy/install.sh "$(command -v python)" "$RUNNER_TEMP/privacy-guard"')
        discovery = self.named["Verify detection, reporting and failure behavior"]
        self.assertIn("-p 'test_privacy*.py'", discovery["run"])
        self.assertIn("-p 'test_secrets_*.py'", discovery["run"])
        self.assertNotIn("MODELS_LANG_PROMPT_REVIEW_SOURCE", discovery["env"])
        for step in self.steps:
            self.assertNotIn("continue-on-error", step)
            if "uses" in step:
                self.assertRegex(step["uses"], r"^[\w/-]+@[0-9a-f]{40}$")
            if step.get("uses", "").startswith("actions/checkout@"):
                self.assertEqual(step["with"]["persist-credentials"], "false")

    def test_explicit_source_and_binary_are_bound_after_generic_discovery(self):
        fetch, verify = self.step(FETCH), self.step(VERIFY)
        self.assertLess(self.steps.index(self.named["Verify detection, reporting and failure behavior"]),
                        self.steps.index(fetch))
        self.assertLess(self.steps.index(fetch), self.steps.index(verify))
        for step in (fetch, verify):
            self.assertEqual(step["env"]["MODELS_LANG_PROMPT_REVIEW_SOURCE"],
                             "${{ runner.temp }}/models-lang-prompt-review-source")
            self.assertEqual(step["env"]["GIT_CONFIG_GLOBAL"], "/dev/null")
            self.assertEqual(step["env"]["GIT_CONFIG_NOSYSTEM"], "1")
            self.assertEqual(step["env"]["GIT_TERMINAL_PROMPT"], "0")
            self.assertEqual(step["env"]["PROMPT_PRIVACY_LOG"],
                             "${{ runner.temp }}/models-lang-prompt-privacy.log")
            checked = subprocess.run(["bash", "-n"], input=step["run"], text=True,
                                     capture_output=True, timeout=5)
            self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(verify["env"]["PYTHONPATH"], "scripts:tests")
        self.assertEqual(verify["env"]["GITLEAKS_BINARY"],
                         "${{ runner.temp }}/privacy-guard/bin/gitleaks")
        self.assertIn('test -x "$GITLEAKS_BINARY"', verify["run"])
        self.assertIn('"$RUNNER_TEMP/privacy-guard/venv/bin/python"', verify["run"])
        self.assertIn("git diff --no-ext-diff --no-textconv --quiet HEAD", verify["run"])

    def fetch(self, *, unavailable=False, existing=False):
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            source = temporary / "source with spaces"
            if existing:
                source.mkdir()
            commands = temporary / "git-calls.jsonl"
            fake = temporary / "git"
            fake.write_text(
                f"#!{sys.executable}\n"
                "import json, os, sys\nfrom pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "with Path(os.environ['GIT_CALLS']).open('a') as stream:\n"
                "    stream.write(json.dumps(args) + '\\n')\n"
                "if 'init' in args:\n    Path(args[-1]).mkdir()\n"
                "if 'fetch' in args and os.environ['UNAVAILABLE'] == '1':\n"
                "    print('Inert public source unavailable', file=sys.stderr)\n    sys.exit(9)\n"
            )
            fake.chmod(0o755)
            environment = {**os.environ, "PATH": str(temporary) + os.pathsep + os.environ["PATH"],
                           "MODELS_LANG_PROMPT_REVIEW_SOURCE": str(source),
                           "PROMPT_PRIVACY_LOG": str(temporary / "source.log"),
                           "GIT_CALLS": str(commands), "UNAVAILABLE": "1" if unavailable else "0"}
            result = subprocess.run(["bash", "-c", self.step(FETCH)["run"]], env=environment,
                                    capture_output=True, text=True, timeout=10)
            calls = [json.loads(line) for line in commands.read_text().splitlines()] if commands.exists() else []
            log = temporary / "source.log"
            return result, calls, log.read_text() if log.exists() else ""

    def test_fetch_uses_only_immutable_public_refs_and_complete_history(self):
        result, calls, _ = self.fetch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 3)
        fetch = next(args for args in calls if "fetch" in args)
        self.assertEqual(fetch[fetch.index("fetch") + 1:],
                         ["--quiet", "--no-tags", "--no-recurse-submodules",
                          "https://github.com/edithatogo/models_lang.git", SOURCE, MERGE])
        self.assertNotIn("--depth", fetch)
        self.assertNotIn("--shallow-since", fetch)
        self.assertIn("core.hooksPath=/dev/null", fetch)
        checkout = next(args for args in calls if "checkout" in args)
        self.assertEqual(checkout[checkout.index("checkout") + 1:], ["--quiet", "--detach", SOURCE])

    def test_unavailable_merge_ref_fails_without_fallback_or_checkout(self):
        result, calls, log = self.fetch(unavailable=True)
        self.assertEqual(result.returncode, 9)
        self.assertEqual(len(calls), 2)
        self.assertFalse(any("checkout" in args for args in calls))
        self.assertIn("Inert public source unavailable", log)

    def test_fetch_refuses_an_existing_source_directory(self):
        result, calls, _ = self.fetch(existing=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls, [])

    def run_summary(self, *, tests=27, failures=0, errors=0, skipped=0, actual=None):
        code = self.step(VERIFY)["run"].split("<<'PY'", 1)[1].split("\n", 1)[1].rsplit("\nPY", 1)[0]
        # Exercise the actual workflow result gate with inert unittest outcomes.
        # No production test module, source checkout or scanner is executed here.
        stub = """import json, os, subprocess, unittest
from pathlib import Path
class Result:
    testsRun = int(os.environ['FIXTURE_TESTS'])
    failures = [('fixture', 'PRIVATE_FAILURE')] * int(os.environ['FIXTURE_FAILURES'])
    errors = [('fixture', 'PRIVATE_ERROR')] * int(os.environ['FIXTURE_ERRORS'])
    skipped = [('fixture', 'PRIVATE_SKIP')] * int(os.environ['FIXTURE_SKIPPED'])
    def wasSuccessful(self):
        return not self.failures and not self.errors
class Loader:
    def loadTestsFromNames(self, names):
        Path(os.environ['FIXTURE_MODULES']).write_text(json.dumps(names))
        return object()
class Runner:
    def __init__(self, **kwargs):
        pass
    def run(self, suite):
        return Result()
def checkout(args, **kwargs):
    if args != ['git', 'rev-parse', 'HEAD']:
        raise AssertionError('Unexpected metadata query')
    return os.environ['FIXTURE_CHECKOUT'] + '\\n'
unittest.defaultTestLoader = Loader()
unittest.TextTestRunner = Runner
subprocess.check_output = checkout
"""
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            summary, modules = temporary / "summary.json", temporary / "modules.json"
            environment = {**os.environ, "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "123",
                           "GITHUB_RUN_ATTEMPT": "1", "PROMPT_PRIVACY_SUMMARY": str(summary),
                           "FIXTURE_MODULES": str(modules), "FIXTURE_CHECKOUT": actual or "a" * 40,
                           "FIXTURE_TESTS": str(tests), "FIXTURE_FAILURES": str(failures),
                           "FIXTURE_ERRORS": str(errors), "FIXTURE_SKIPPED": str(skipped)}
            result = subprocess.run([sys.executable, "-I", "-c", stub + "\n" + code], env=environment,
                                    capture_output=True, text=True, timeout=10)
            return (result, json.loads(summary.read_bytes()) if summary.exists() else None,
                    json.loads(modules.read_bytes()) if modules.exists() else None)

    def test_exact_27_successes_produce_only_safe_counts_and_source_bindings(self):
        result, receipt, modules = self.run_summary()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(modules, MODULES)
        self.assertEqual(receipt["status"], "passed")
        self.assertEqual(receipt["producer_commit"], "a" * 40)
        self.assertEqual(receipt["source_commit"], SOURCE)
        self.assertEqual(receipt["test_merge"], MERGE)
        self.assertEqual(receipt["tests_run"], 27)
        self.assertEqual((receipt["failures"], receipt["errors"], receipt["skipped"]), (0, 0, 0))
        self.assertFalse(receipt["model_execution"])
        self.assertFalse(receipt["model_or_task_qualification"])

    def test_missing_tests_skips_failures_and_errors_fail_the_actual_result_gate(self):
        for changes in ({"tests": 26}, {"tests": 28}, {"skipped": 1}, {"failures": 1}, {"errors": 1}):
            with self.subTest(changes=changes):
                result, receipt, modules = self.run_summary(**changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(modules, MODULES)
                self.assertEqual(receipt["status"], "failed")
                self.assertNotIn("PRIVATE_", json.dumps(receipt))

    def test_checkout_identity_mismatch_cannot_receive_a_success_summary(self):
        result, receipt, modules = self.run_summary(actual="b" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(receipt)
        self.assertIsNone(modules)

    def test_artifact_is_pinned_and_contains_only_the_safe_log_and_summary(self):
        artifact = self.step(RETAIN)
        self.assertLess(self.steps.index(self.step(VERIFY)), self.steps.index(artifact))
        self.assertEqual(artifact["if"], "${{ always() }}")
        self.assertEqual(artifact["uses"], "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9")
        self.assertEqual(artifact["with"]["path"].splitlines(),
                         ["${{ runner.temp }}/models-lang-prompt-privacy.log",
                          "${{ runner.temp }}/models-lang-prompt-privacy-summary.json"])
        self.assertEqual(artifact["with"]["retention-days"], "7")
        self.assertEqual(artifact["with"]["if-no-files-found"], "error")


if __name__ == "__main__":
    unittest.main()
