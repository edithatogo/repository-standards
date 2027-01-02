"""Behavioral contracts for the static generated-workflow runtime."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

import agent_workflow_data
import compile_aw


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "scripts" / "agent_workflow_runtime.sh"

# Every Git/GitHub call must match a fixture; unexpected calls fail the test.
COMMAND_FIXTURE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = [Path(sys.argv[0]).name, *sys.argv[1:]]
record = {"args": args}
if "--input" in args:
    record["input"] = json.load(sys.stdin)
with Path(os.environ["COMMAND_LOG"]).open("a") as out:
    out.write(json.dumps(record) + "\\n")
for response in json.loads(Path(os.environ["COMMAND_RESPONSES"]).read_text()):
    if args[:len(response["args"])] == response["args"]:
        print(response.get("stdout", ""), end="")
        raise SystemExit(response.get("code", 0))
raise SystemExit("Unexpected fixture command: " + repr(args))
"""


class AgentWorkflowRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo with spaces"
        self.repo.mkdir()
        self.tooling = self.root / "producer with spaces"
        self.tooling.mkdir()
        self.runner = self.root / "runner with spaces"
        self.runner.mkdir()
        self.python = self.runner / "mswea-venv" / "bin" / "python"
        self.python.parent.mkdir(parents=True)
        self.python.write_text(
            "#!/usr/bin/env bash\nexec " + shlex.quote(sys.executable) + ' "$@"\n', encoding="utf-8"
        )
        self.python.chmod(0o755)
        self.config = self.tooling / "config/mini-swe-agent/fixture.yaml"
        self.config.parent.mkdir(parents=True)
        self.config.write_text(
            "aw_template:\n  task_prompt: Inspect this repository.\n", encoding="utf-8"
        )
        self.env = os.environ | {
            "RUNNER_TEMP_DIR": str(self.runner),
            "RUNNER_TEMP": str(self.runner),
            "CONFIG_PATH": str(self.config),
            "STANDARDS_TOOLING": str(self.tooling),
            "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
            "WORKFLOW_SHA": "a" * 40,
            "WORKFLOW_FILE_PATH": ".github/workflows/agent-fixture.yml",
            "EXPECTED_WORKFLOW_FILE": ".github/workflows/agent-fixture.yml",
            "TASK_FILE": str(self.runner / "task.txt"),
            "REPO_NAME": "owner/example",
            "EVENT_NAME": "schedule",
            "PR_NUMBER": "",
            "ISSUE_NUMBER": "",
            "DRY_RUN": "false",
            "GITHUB_OUTPUT": str(self.runner / "outputs"),
            "GITHUB_STEP_SUMMARY": str(self.runner / "summary"),
            "COMMAND_LOG": str(self.runner / "commands.jsonl"),
            "COMMAND_RESPONSES": str(self.runner / "responses.json"),
        }
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.env["PATH"] = str(self.bin) + os.pathsep + self.env["PATH"]
        self.responses = []
        for command in ("gh", "git"):
            self.fake_command(self.bin / command)
        self.respond([], code=91)

    def fake_command(self, path):
        path.write_text(
            COMMAND_FIXTURE.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1),
            encoding="utf-8",
        )
        path.chmod(0o755)

    def respond(self, args, stdout="", code=0):
        # Specific responses precede the rejecting catch-all.
        self.responses.insert(0, {"args": args, "stdout": stdout, "code": code})
        (self.runner / "responses.json").write_text(json.dumps(self.responses), encoding="utf-8")

    def calls(self):
        log = self.runner / "commands.jsonl"
        return [json.loads(row) for row in log.read_text().splitlines()] if log.exists() else []

    def run_runtime(self, *args):
        result = subprocess.run(
            ["bash", str(RUNTIME), *args],
            cwd=self.repo,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def run_wrapper(self, operation, *args, expected=0):
        result = subprocess.run(
            ["bash", "-c", compile_aw._runtime_script(operation, *args)],
            cwd=self.repo,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def snapshot(self):
        destination = self.runner / "agent-workflow-runtime"
        destination.mkdir()
        for name in compile_aw.RUNTIME_FILES:
            shutil.copyfile(ROOT / "scripts" / name, destination / name)
        return destination

    def test_setup_hydrates_context_and_removes_stale_outputs(self):
        (self.repo / "AGENTS.md").write_text("a" * 3100, encoding="utf-8")
        (self.repo / "README.md").write_text("Setup instructions\n", encoding="utf-8")
        skill = self.repo / ".agents/skills/example/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(
            "---\nname: example\ndescription: " + "d" * 210 + "\n---\n", encoding="utf-8"
        )
        registry = self.tooling / "config/workflow-pairing-registry.json"
        registry.parent.mkdir(exist_ok=True)
        registry.write_text(
            json.dumps({"agent_to_deterministic": {"agent-setup-validator.yml": "checks.yml"}}),
            encoding="utf-8",
        )
        for name in ("agent_report.md", "agent_labels.json", "pr.diff"):
            (self.runner / name).write_text("stale", encoding="utf-8")
        self.run_runtime("prepare", "setup-validator", "repo", "false", "false", "false")
        context = json.loads((self.runner / "context.json").read_text())
        self.assertEqual(context["repository"], "owner/example")
        self.assertEqual(context["preceding_deterministic_workflow"], "checks.yml")
        self.assertEqual(
            context["skills_index"],
            [
                {
                    "name": "example",
                    "description": "d" * 200,
                    "path": ".agents/skills/example/SKILL.md",
                }
            ],
        )
        self.assertEqual(len(context["agents_md"]), 3000)
        self.assertEqual(context["deterministic_scan"]["readme_head"], ["Setup instructions"])
        self.assertIn("Pre-hydrated deterministic_scan", (self.runner / "task.txt").read_text())
        self.assertEqual((self.runner / "outputs").read_text(), "needs_agent=true\n")
        self.assertTrue((self.runner / "tool_outputs").is_dir())
        for name in ("agent_report.md", "agent_labels.json", "pr.diff"):
            self.assertFalse((self.runner / name).exists())

    def test_large_setup_scan_keeps_valid_json_and_prioritizes_onboarding(self):
        for heading in ("## Local validation", "## Setup\n### Python environment", "## Reproduce software checks"):
            with self.subTest(heading=heading):
                (self.repo / "README.md").write_text(
                    "# Project\n" + "Background context.\n" * 140
                    + heading + "\nUse Python 3.12.16.\n```sh\npython -m venv .venv\n```\n"
                    + "## Research\nNo research execution is authorized.\n",
                    encoding="utf-8",
                )
                self.run_runtime("prepare", "setup-validator", "repo", "false", "false", "false")
                prompt = (self.runner / "task.txt").read_text()
                raw = prompt.split("```json\n", 1)[1].split("\n```", 1)[0]
                projected = json.loads(raw)
                self.assertLessEqual(len(raw), 1800)
                self.assertIn("python -m venv .venv", projected["readme_setup"])
                self.assertNotIn("## Research", projected["readme_setup"])
                self.assertEqual(projected["context_file"], "$RUNNER_TEMP/context.json")
                self.assertIn("readme_head", projected["omitted_fields"])
                context = json.loads((self.runner / "context.json").read_text())
                self.assertEqual(len(context["deterministic_scan"]["readme_head"]), 120)
        self.assertEqual(self.calls(), [])

    def test_submission_reuses_runner_hook_and_rejects_missing_or_invalid_report(self):
        source = self.tooling / "scripts/local_agent_maintenance.py"
        source.parent.mkdir(parents=True)
        source.write_text(
            "import json\n"
            "def run_agent(**kwargs):\n"
            "    assert kwargs['max_steps'] == 6\n"
            "    assert kwargs['model_alias'] == 'fixture-model'\n"
            "    assert kwargs['task'] == 'Bounded task'\n"
            "    try:\n"
            "        accepted = kwargs['submission_check']() is True\n"
            "    except Exception:\n"
            "        accepted = False\n"
            "    receipt = {'completed_cleanly': accepted, 'submission_check_enabled': True}\n"
            "    kwargs['receipt_out'].write_text(json.dumps(receipt))\n"
            "    return receipt\n",
            encoding="utf-8",
        )
        (self.runner / "task.txt").write_text("Bounded task", encoding="utf-8")
        self.env.update(ENDPOINT="http://127.0.0.1:8080/v1", MODEL_ALIAS="fixture-model", MAX_STEPS="6")
        report = self.runner / "agent_report.md"
        cases = ((None, False, "missing"), (b" \n", False, "empty"),
                 (b"x" * 60001, False, "oversized"), (b"\xff", False, "invalid_encoding"),
                 (b"Unverified setup; tracked files unchanged.\n", True, "ready"))
        for content, accepted, state in cases:
            with self.subTest(content_bytes=None if content is None else len(content)):
                report.unlink(missing_ok=True)
                if content is not None:
                    report.write_bytes(content)
                result = subprocess.run(
                    ["bash", str(RUNTIME), "run"], cwd=self.repo, env=self.env,
                    text=True, capture_output=True, check=False,
                )
                self.assertEqual(result.returncode, 0 if accepted else 1, result.stderr)
                receipt = json.loads((self.runner / "agent-receipt.json").read_text())
                self.assertTrue(receipt["submission_check_enabled"])
                self.assertEqual(receipt["completed_cleanly"], accepted)
                self.assertEqual(receipt["report_state"], state)
        report.unlink()
        report.symlink_to(self.runner / "task.txt")
        result = subprocess.run(["bash", str(RUNTIME), "run"], cwd=self.repo, env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads((self.runner / "agent-receipt.json").read_text())["report_state"], "symlink")
        self.assertEqual(self.calls(), [])

    def test_missing_report_and_dry_run_do_not_publish(self):
        for report in (None, "Review complete.\n"):
            with self.subTest(report=report):
                self.env["DRY_RUN"] = "true"
                if report is not None:
                    (self.runner / "agent_report.md").write_text(report, encoding="utf-8")
                self.run_runtime(
                    "publish",
                    "auto-label",
                    "Auto Label",
                    "issue",
                    "add-comment,add-labels",
                    "3",
                    "false",
                )
        self.assertEqual(
            (self.runner / "summary").read_text(),
            "No agent_report.md produced.\nReview complete.\n",
        )
        self.assertFalse((self.runner / "agent_report_marked.md").exists())
        self.assertEqual(self.calls(), [])

    def test_failed_runner_observes_report_without_replacing_its_failure(self):
        source = self.tooling / "scripts/local_agent_maintenance.py"
        source.parent.mkdir(parents=True)
        source.write_text(
            "import json, os\n"
            "def run_agent(**kwargs):\n"
            "    receipt = {'schema_version': 1, 'status': 'unknown', 'completed_cleanly': False,\n"
            "               'max_steps': 6, 'steps_used': 5, 'guardrail_block_count': 0,\n"
            "               'submission_check_enabled': True, 'submission_check_passed': False,\n"
            "               'submission_rejection_count': 0}\n"
            "    kwargs['receipt_out'].write_text(json.dumps(receipt))\n"
            "    if os.environ['FIXTURE_FAILURE'] == 'system_exit':\n"
            "        raise SystemExit(73)\n"
            "    raise RuntimeError('fixture context limit')\n",
            encoding="utf-8",
        )
        (self.runner / "task.txt").write_text("Bounded task", encoding="utf-8")
        self.env.update(ENDPOINT="http://127.0.0.1:8080/v1", MODEL_ALIAS="fixture-model", MAX_STEPS="6")
        report = self.runner / "agent_report.md"
        for failure, content, state, code in (("exception", None, "missing", 1),
                                             ("system_exit", "Unverified result.\n", "ready", 73)):
            with self.subTest(failure=failure):
                self.env["FIXTURE_FAILURE"] = failure
                report.unlink(missing_ok=True)
                if content is not None:
                    report.write_text(content, encoding="utf-8")
                result = subprocess.run(["bash", str(RUNTIME), "run"], cwd=self.repo, env=self.env,
                                        text=True, capture_output=True, check=False)
                self.assertEqual(result.returncode, code)
                receipt = json.loads((self.runner / "agent-receipt.json").read_text())
                self.assertEqual(receipt["report_state"], state)
                self.assertEqual(receipt["steps_used"], 5)
                self.assertEqual(receipt["status"], "unknown")
                self.assertFalse(receipt["completed_cleanly"])
                self.assertNotIn("fixture context limit", json.dumps(receipt))
        self.assertEqual(self.calls(), [])

    def test_failed_runner_preserves_absent_or_unreadable_json_receipts(self):
        source = self.tooling / "scripts/local_agent_maintenance.py"
        source.parent.mkdir(parents=True)
        source.write_text(
            "import os\n"
            "def run_agent(**kwargs):\n"
            "    payload = os.environ['FIXTURE_RECEIPT']\n"
            "    if payload != 'absent':\n"
            "        kwargs['receipt_out'].write_text(payload)\n"
            "    raise SystemExit(73)\n",
            encoding="utf-8",
        )
        (self.runner / "task.txt").write_text("Bounded task", encoding="utf-8")
        (self.runner / "agent_report.md").write_text("Unverified result.\n", encoding="utf-8")
        self.env.update(ENDPOINT="http://127.0.0.1:8080/v1", MODEL_ALIAS="fixture-model", MAX_STEPS="6")
        raw = self.runner / "agent-receipt.json"
        for payload in ("absent", "{not-json", "[]", "x" * 65537):
            with self.subTest(payload_bytes=len(payload)):
                raw.unlink(missing_ok=True)
                self.env["FIXTURE_RECEIPT"] = payload
                result = subprocess.run(["bash", str(RUNTIME), "run"], cwd=self.repo, env=self.env,
                                        text=True, capture_output=True, check=False)
                self.assertEqual(result.returncode, 73)
                if payload == "absent":
                    self.assertFalse(raw.exists())
                else:
                    self.assertEqual(raw.read_text(), payload)
        self.assertEqual(self.calls(), [])

    def test_pr_context_and_automatic_manual_gates(self):
        self.env["PR_NUMBER"] = "17"
        self.respond(
            ["gh", "pr", "view"],
            json.dumps({"comments": list(range(20)), "reviews": list(range(14))}),
        )
        for event, diff, expected in (
            ("pull_request", "", "false"),
            ("pull_request", "diff\n", "true"),
            ("workflow_dispatch", "", "true"),
            ("workflow_call", "", "true"),
        ):
            with self.subTest(event=event, diff=diff):
                self.env["EVENT_NAME"] = event
                self.respond(["gh", "pr", "diff"], diff)
                (self.runner / "outputs").unlink(missing_ok=True)
                self.run_runtime(
                    "prepare", "documentation-checker", "pr", "false", "false", "false"
                )
                ctx = json.loads((self.runner / "context.json").read_text())
                self.assertEqual(ctx["pull_request"]["comments"], list(range(5, 20)))
                self.assertEqual(ctx["pull_request"]["reviews"], list(range(4, 14)))
                self.assertEqual((self.runner / "outputs").read_text(), f"needs_agent={expected}\n")

    def test_issue_gate_and_recent_comments(self):
        self.respond(["gh", "issue", "view"], json.dumps({"comments": list(range(19))}))
        self.respond(["gh", "label", "list"], '["documentation"]')
        for event, number, expected in (
            ("issues", "", "false"),
            ("issues", "17", "true"),
            ("workflow_call", "", "true"),
        ):
            with self.subTest(event=event, number=number):
                self.env.update(EVENT_NAME=event, ISSUE_NUMBER=number)
                (self.runner / "outputs").unlink(missing_ok=True)
                self.run_runtime("prepare", "auto-triage", "issue", "false", "false", "false")
                ctx = json.loads((self.runner / "context.json").read_text())
                if number:
                    self.assertEqual(ctx["issue"]["comments"], list(range(4, 19)))
                else:
                    self.assertNotIn("issue", ctx)
                self.assertEqual("repository_labels" in ctx, expected == "true")
                self.assertEqual((self.runner / "outputs").read_text(), f"needs_agent={expected}\n")

    def test_triage_hydrates_the_live_label_catalogue_before_execution(self):
        self.env.update(EVENT_NAME="issues", ISSUE_NUMBER="17")
        self.respond(["gh", "issue", "view"], '{"number": 17, "comments": []}')
        self.respond(["gh", "label", "list"], '["documentation", "question"]')
        self.run_runtime("prepare", "auto-triage", "issue", "false", "false", "false")
        context = json.loads((self.runner / "context.json").read_text())
        self.assertEqual(context["repository_labels"], ["documentation", "question"])
        self.assertIn('"documentation"', (self.runner / "task.txt").read_text())
        self.assertIn("Repository label catalogue", (self.runner / "task.txt").read_text())
        commands = [call["args"] for call in self.calls()]
        self.assertEqual(commands[-1], ["gh", "label", "list", "-R", "owner/example", "--limit", "200",
                                       "--json", "name", "--jq", "[.[].name]"])

    def test_triage_holds_when_catalogue_cannot_be_observed_completely(self):
        self.env.update(EVENT_NAME="issues", ISSUE_NUMBER="17")
        self.respond(["gh", "issue", "view"], '{"number": 17, "comments": []}')
        cases = (("unavailable", "", 1), ("malformed", "{}", 0), ("duplicate", '["docs", "docs"]', 0),
                 ("nonstring", '[null]', 0), ("whitespace", '[" docs "]', 0),
                 ("read_limit", json.dumps([f"label-{i}" for i in range(200)]), 0),
                 ("context_limit", json.dumps([f"{i:03d}" + "x" * 47 for i in range(160)]), 0))
        for name, payload, code in cases:
            with self.subTest(name=name):
                (self.runner / "outputs").unlink(missing_ok=True)
                self.respond(["gh", "label", "list"], payload, code)
                result = subprocess.run(
                    ["bash", str(RUNTIME), "prepare", "auto-triage", "issue", "false", "false", "false"],
                    cwd=self.repo, env=self.env, text=True, capture_output=True, check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.runner / "outputs").exists())
                self.assertNotIn("repository_labels", json.loads((self.runner / "context.json").read_text()))
        self.assertFalse(any("POST" in c["args"] or "--add-label" in c["args"] for c in self.calls()))

    def test_triage_submission_binds_exact_report_and_output_labels(self):
        report = self.runner / "agent_report.md"
        labels = self.runner / "agent_labels.json"
        prefix = "# Issue Triage Report\n\n## Classification\n- Queue: support\n\n## Labels\n"
        cases = (
            (prefix + '["documentation"]\n\n## Notes\nSee README.md.\n', '["documentation"]', "ready"),
            (prefix + "[]\n", "[]", "ready"),
            (prefix + '["support"]\n', '["support"]', "invalid_labels"),
            (prefix + '["documentation"]\n', '["question"]', "invalid_labels"),
            (prefix + '["documentation", "documentation"]\n', '["documentation", "documentation"]', "invalid_labels"),
            (prefix + '["documentation", "question", "bug", "help"]\n',
             '["documentation", "question", "bug", "help"]', "invalid_labels"),
            (prefix + '["documentation"]\n', '[" documentation "]', "invalid_labels"),
            (prefix + '["documentation"]\n', '[null]', "invalid_labels"),
            (prefix + '["documentation"]\n', '{}', "invalid_labels"),
            (prefix + '["documentation"]\n', None, "invalid_labels"),
            (prefix + '["documentation"]\n', '"' + "x" * 16385 + '"', "invalid_labels"),
            (prefix + '```json\n["documentation"]\n```\n', '["documentation"]', "invalid_labels"),
            (prefix + '["documentation"]\n## Labels\n[]\n', '["documentation"]', "invalid_labels"),
            ("No labels section.\n", "[]", "invalid_labels"),
        )
        for text, wanted, expected in cases:
            with self.subTest(text=text[:100], wanted_bytes=None if wanted is None else len(wanted)):
                report.write_text(text, encoding="utf-8")
                labels.unlink(missing_ok=True)
                if wanted is not None:
                    labels.write_text(wanted, encoding="utf-8")
                self.assertEqual(agent_workflow_data.report_state(
                    report, repository_labels=("documentation", "question", "bug", "help"),
                    labels_path=labels, max_labels=3,
                ), expected)
        report.write_text(prefix + '["documentation"]\n', encoding="utf-8")
        labels.unlink()
        target = self.runner / "other.json"
        target.write_text('["documentation"]', encoding="utf-8")
        labels.symlink_to(target)
        self.assertEqual(agent_workflow_data.report_state(
            report, repository_labels=("documentation",), labels_path=labels,
        ), "invalid_labels")

    def test_triage_submission_captures_catalogue_before_agent_execution(self):
        source = self.tooling / "scripts/local_agent_maintenance.py"
        source.parent.mkdir(parents=True)
        source.write_text(
            "import json, os\n"
            "from pathlib import Path\n"
            "def run_agent(**kwargs):\n"
            "    assert kwargs['max_steps'] == 12\n"
            "    assert kwargs['model_alias'] == 'qwen3.5-4b-mtp'\n"
            "    folder = kwargs['receipt_out'].parent\n"
            "    context = json.loads((folder / 'context.json').read_text())\n"
            "    context['repository_labels'].append('support')\n"
            "    (folder / 'context.json').write_text(json.dumps(context))\n"
            "    wanted = os.environ['FIXTURE_LABELS']\n"
            "    (folder / 'agent_report.md').write_text('## Labels\\n' + wanted + '\\n')\n"
            "    (folder / 'agent_labels.json').write_text(wanted)\n"
            "    accepted = kwargs['submission_check']() is True\n"
            "    return {'completed_cleanly': accepted, 'submission_check_enabled': True}\n",
            encoding="utf-8",
        )
        self.config.write_text("aw_template:\n  name: auto-triage\n  label_limit: 3\n", encoding="utf-8")
        (self.runner / "task.txt").write_text("Bounded task", encoding="utf-8")
        self.env.update(ENDPOINT="http://127.0.0.1:8080/v1", MODEL_ALIAS="qwen3.5-4b-mtp", MAX_STEPS="12")
        for wanted, accepted in ((["documentation"], True), ([], True), (["support"], False)):
            with self.subTest(wanted=wanted):
                (self.runner / "context.json").write_text(json.dumps({
                    "repository": "owner/example", "repository_labels": ["documentation", "question"],
                }), encoding="utf-8")
                self.env["FIXTURE_LABELS"] = json.dumps(wanted)
                result = subprocess.run(["bash", str(RUNTIME), "run"], cwd=self.repo, env=self.env,
                                        text=True, capture_output=True, check=False)
                self.assertEqual(result.returncode, 0 if accepted else 1, result.stderr)
                receipt = json.loads((self.runner / "agent-receipt.json").read_text())
                self.assertTrue(receipt["submission_check_enabled"])
                self.assertEqual(receipt["completed_cleanly"], accepted)
                self.assertEqual(receipt["report_state"], "ready" if accepted else "invalid_labels")
        self.assertEqual(self.calls(), [])

    @unittest.skipUnless(shutil.which("jq"), "jq is required by the existing publisher")
    def test_triage_rejects_unsupported_report_labels_before_any_publication(self):
        self.env["ISSUE_NUMBER"] = "17"
        # FOUR-B-TAXONOMY-01: the actual published Labels array used these names.
        (self.runner / "agent_report.md").write_text(
            '# Issue Triage Report\n\n## Labels\n["support", "documentation", "low-priority"]\n',
            encoding="utf-8",
        )
        (self.runner / "agent_labels.json").write_text('["documentation"]', encoding="utf-8")
        self.respond(["gh", "api"], "[]")
        self.respond(["gh", "label", "list"], '["documentation", "question"]')
        self.respond(["gh", "issue", "edit"])
        result = subprocess.run(
            ["bash", str(RUNTIME), "publish", "auto-triage", "Auto Triage", "issue",
             "add-comment,add-labels", "3", "false"],
            cwd=self.repo, env=self.env, text=True, capture_output=True, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any("POST" in c["args"] or "PATCH" in c["args"]
                             or "--add-label" in c["args"] for c in self.calls()))
        self.assertFalse((self.runner / "summary").exists())

    @unittest.skipUnless(shutil.which("jq"), "jq is required by the existing publisher")
    def test_triage_rechecks_catalogue_before_comment_and_labels(self):
        self.env["ISSUE_NUMBER"] = "17"
        report = '# Issue Triage Report\n\n## Labels\n["documentation"]\n'
        (self.runner / "agent_report.md").write_text(report, encoding="utf-8")
        (self.runner / "agent_labels.json").write_text('["documentation"]', encoding="utf-8")
        # A formerly observed label was removed. No comment or label may be published.
        self.respond(["gh", "label", "list"], '["question"]')
        result = subprocess.run(
            ["bash", str(RUNTIME), "publish", "auto-triage", "Auto Triage", "issue",
             "add-comment,add-labels", "3", "false"],
            cwd=self.repo, env=self.env, text=True, capture_output=True, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.calls()), 1)
        self.assertFalse((self.runner / "summary").exists())
        self.respond(["gh", "label", "list"], '["documentation", "question"]')
        self.respond(["gh", "api"], "[]")
        self.respond(["gh", "issue", "edit"])
        self.run_runtime("publish", "auto-triage", "Auto Triage", "issue", "add-comment,add-labels", "3", "false")
        calls = [item["args"] for item in self.calls()]
        self.assertEqual(calls[1][:3], ["gh", "label", "list"])
        self.assertEqual([args[-1] for args in calls if "--add-label" in args], ["documentation"])
        self.assertEqual(sum(args[:4] == ["gh", "api", "-X", "POST"] for args in calls), 1)
        self.assertEqual((self.runner / "agent_report_marked.md").read_text(),
                         "<!-- agent-thread:agent-auto-triage-issue-17 -->\n\n" + report)

    def test_triage_empty_recommendations_are_valid_in_dry_run(self):
        self.env["DRY_RUN"] = "true"
        self.respond(["gh", "label", "list"], "[]")
        (self.runner / "agent_report.md").write_text("## Labels\n[]\n", encoding="utf-8")
        (self.runner / "agent_labels.json").write_text("[]", encoding="utf-8")
        self.run_runtime("publish", "auto-triage", "Auto Triage", "issue", "add-comment,add-labels", "3", "false")
        self.assertEqual((self.runner / "summary").read_text(), "## Labels\n[]\n")
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(self.calls()[0]["args"][:3], ["gh", "label", "list"])

    def test_ci_failure_filter_and_existing_observation_fallback(self):
        self.env.update(PR_NUMBER="17", EVENT_NAME="pull_request")
        self.respond(["gh", "pr", "view"], "{}")
        self.respond(["gh", "pr", "diff"], "diff\n")
        failed = [{"state": state} for state in ("failure", "FAIL", "ERROR", "TIMED_OUT") * 5]
        for checks, code, count in (
            ([{"state": "SUCCESS"}, None] + failed, 0, 15),
            ([], 0, 0),
            (failed, 1, 0),
        ):
            with self.subTest(code=code, count=count):
                self.respond(["gh", "pr", "checks"], json.dumps(checks), code)
                (self.runner / "outputs").unlink(missing_ok=True)
                self.run_runtime("prepare", "ci-failure-fixer", "pr", "false", "false", "true")
                ctx = json.loads((self.runner / "context.json").read_text())
                self.assertEqual(ctx["failed_checks"], failed[:count])
                self.assertEqual(
                    (self.runner / "outputs").read_text(),
                    f"needs_agent={str(bool(count)).lower()}\n",
                )

    def test_all_dependency_roles_preserve_scan_summary_and_api_fallback(self):
        (self.repo / "pyproject.toml").write_text("", encoding="utf-8")
        self.respond(["gh", "api"], code=1)
        for slug in ("cve-tracker", "dependency-update-summary", "dependency-vulnerability-alert"):
            with self.subTest(slug=slug):
                self.run_runtime("prepare", slug, "repo", "false", "false", "false")
                ctx = json.loads((self.runner / "context.json").read_text())
                self.assertEqual(
                    ctx["deterministic_scan"],
                    {
                        "dependabot_alerts": [],
                        "code_scanning_alerts": [],
                        "manifests": ["pyproject.toml"],
                    },
                )
                self.assertIn(
                    "Pre-hydrated deterministic_scan", (self.runner / "task.txt").read_text()
                )

    def test_conflict_context_uses_snapshot_after_checkout(self):
        self.snapshot()
        self.env["PR_NUMBER"] = "17"
        self.respond(
            ["gh", "pr", "view"], json.dumps({"baseRefName": "main", "headRefName": "topic"})
        )
        self.respond(["git", "fetch"])
        self.respond(["git", "checkout"])
        self.respond(["git", "merge"], code=1)
        self.respond(["git", "diff"], "--notes.md\ndocs/b.md\n")
        # There are no helper files in this checkout; the staged source remains available.
        self.run_wrapper("prepare", "merge-conflict-helper", "pr", "true", "false", "false")
        ctx = json.loads((self.runner / "context.json").read_text())
        self.assertEqual(ctx["conflicted_files"], ["--notes.md", "docs/b.md"])
        self.assertEqual(
            (self.runner / "outputs").read_text(),
            "has_conflicts=true\nbase_ref=main\nhead_ref=topic\nneeds_agent=true\n",
        )
        commands = [entry["args"] for entry in self.calls()]
        self.assertIn(["git", "checkout", "--detach", "origin/topic"], commands)
        self.assertIn(["git", "merge", "--no-commit", "--no-ff", "origin/main"], commands)

    def test_snapshot_mismatch_or_link_refuses_before_publication(self):
        snapshot = self.snapshot()
        (self.runner / "agent_report.md").write_text("Review complete.", encoding="utf-8")
        target = snapshot / "agent_workflow_data.py"
        target.write_text("# Different source revision\n", encoding="utf-8")
        self.run_wrapper(
            "publish", "fixture", "Fixture", "repo", "create-issue", "3", "false", expected=1
        )
        target.unlink()
        target.symlink_to(ROOT / "scripts/agent_workflow_data.py")
        self.run_wrapper(
            "publish", "fixture", "Fixture", "repo", "create-issue", "3", "false", expected=1
        )
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.runner / "summary").exists())

    def test_install_captures_verified_helpers_before_checkout_changes(self):
        scripts = self.tooling / "scripts"
        scripts.mkdir()
        for name in compile_aw.RUNTIME_FILES:
            shutil.copyfile(ROOT / "scripts" / name, scripts / name)
        (scripts / "local_agent_maintenance.py").write_text("# reviewed runtime\n")
        self.fake_command(self.bin / "python3")
        self.fake_command(self.python)
        self.respond(["python3", "-I", "-m", "venv"])
        self.respond(["python", "-m", "pip"])
        self.respond(["git", "-C", str(self.tooling), "rev-parse", "HEAD"], "a" * 40 + "\n")
        self.respond(["git", "rev-parse", "HEAD"], "b" * 40 + "\n")
        self.respond(["git", "-C", str(self.tooling), "diff"])
        self.run_wrapper("install")
        snapshot = self.runner / "agent-workflow-runtime"
        for name in compile_aw.RUNTIME_FILES:
            self.assertEqual((snapshot / name).read_bytes(), (scripts / name).read_bytes())
            self.assertEqual((snapshot / name).stat().st_mode & 0o777, 0o444)
            (scripts / name).unlink()
        self.env["DRY_RUN"] = "true"
        (self.runner / "agent_report.md").write_text("Review complete.\n", encoding="utf-8")
        self.run_wrapper("publish", "fixture", "Fixture", "repo", "create-issue", "3", "false")
        self.assertEqual((self.runner / "summary").read_text(), "Review complete.\n")
        self.assertEqual(
            [entry["args"][:4] for entry in self.calls()],
            [
                ["git", "-C", str(self.tooling), "rev-parse"],
                ["git", "rev-parse", "HEAD"],
                ["python3", "-I", "-m", "venv"],
                ["python", "-m", "pip", "install"],
                ["python", "-m", "pip", "check"],
                ["git", "-C", str(self.tooling), "diff"],
            ],
        )

    def test_install_rejects_missing_or_different_source_before_running(self):
        scripts = self.tooling / "scripts"
        scripts.mkdir()
        for name in compile_aw.RUNTIME_FILES:
            shutil.copyfile(ROOT / "scripts" / name, scripts / name)
        (scripts / "agent_workflow_data.py").write_text(
            "# A different revision\n", encoding="utf-8"
        )
        self.run_wrapper("install", expected=1)
        self.assertFalse((self.runner / "agent-workflow-runtime").exists())
        self.assertEqual(self.calls(), [])

    def test_install_rejects_wrong_producer_identity_before_dependencies(self):
        scripts = self.tooling / "scripts"
        scripts.mkdir()
        for name in compile_aw.RUNTIME_FILES:
            shutil.copyfile(ROOT / "scripts" / name, scripts / name)
        expected = self.env.copy()
        self.respond(["git", "-C", str(self.tooling), "rev-parse", "HEAD"], "b" * 40 + "\n")
        for field, value in (
            ("WORKFLOW_REPOSITORY", "owner/another"),
            ("WORKFLOW_FILE_PATH", ".github/workflows/another.yml"),
            ("WORKFLOW_SHA", "main"),
            ("WORKFLOW_SHA", "a" * 40),
        ):
            with self.subTest(field=field, value=value):
                self.env = expected | {field: value}
                self.run_wrapper("install", expected=1)
                self.assertFalse((self.runner / "agent-workflow-runtime").exists())
        self.assertFalse(any(call["args"][0].startswith("python") for call in self.calls()))

    def test_cleanup_without_pid_does_not_require_successful_install(self):
        self.env["PID_FILE"] = str(self.runner / "llama-server.pid")
        self.run_wrapper("stop")
        self.assertEqual(self.calls(), [])

    def test_publisher_requires_runtime_and_policy_from_the_workflow_commit(self):
        real_git = shutil.which("git", path=os.environ["PATH"])
        self.assertIsNotNone(real_git)
        (self.bin / "git").write_text(
            "#!/usr/bin/env bash\nexec " + shlex.quote(real_git) + ' "$@"\n'
        )
        source = self.tooling / "scripts/local_agent_maintenance.py"
        source.parent.mkdir()
        source.write_text("# reviewed runtime\n")

        def git(*arguments):
            return subprocess.check_output(
                [real_git, "-C", str(self.tooling), *arguments], text=True, stderr=subprocess.DEVNULL
            ).strip()

        git("init")
        git("add", ".")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "Reviewed producer")
        self.env["WORKFLOW_SHA"] = git("rev-parse", "HEAD")
        self.env["DRY_RUN"] = "true"
        self.snapshot()
        (self.runner / "agent_report.md").write_text("Review complete.\n")
        arguments = ("publish", "fixture", "Fixture", "repo", "create-issue", "3", "false")
        self.run_wrapper(*arguments)
        (self.runner / "summary").unlink()
        for path in (source, self.config):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b"# changed after prepare\n")
                self.run_wrapper(*arguments, expected=1)
                self.assertFalse((self.runner / "summary").exists())
                path.write_bytes(original)

    def test_run_preserves_arguments_and_removes_named_credentials(self):
        stripped = (
            "GH_TOKEN",
            "GITHUB_TOKEN",
            "GITHUB_PAT",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "OPENROUTER_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "HF_TOKEN",
            "HUGGING_FACE_HUB_TOKEN",
        )
        self.env.update({name: "fixture-only" for name in stripped})
        self.env.update(
            ENDPOINT="http://127.0.0.1:8080/v1", MODEL_ALIAS="fixture-model", MAX_STEPS="6"
        )
        self.python.write_text(
            "#!"
            + sys.executable
            + "\nimport json,os,sys\nfrom pathlib import Path\n"
            + "Path(os.environ['RUNNER_TEMP_DIR'], 'invocation.json').write_text(json.dumps({"
            + "'args':sys.argv[1:],'present':[k for k in "
            + repr(stripped)
            + " if k in os.environ]}))\n",
            encoding="utf-8",
        )
        self.run_runtime("run")
        invocation = json.loads((self.runner / "invocation.json").read_text())
        self.assertEqual(invocation["present"], [])
        self.assertEqual(
            invocation["args"],
            [
                str(ROOT / "scripts/agent_workflow_data.py"),
                "run-agent",
                "--",
                str(self.config),
                self.env["ENDPOINT"],
                "fixture-model",
                "6",
                "owner/example",
                self.env["TASK_FILE"],
                str(self.runner / "agent-receipt.json"),
                str(self.runner / "agent_report.md"),
            ],
        )

    @unittest.skipUnless(shutil.which("jq"), "jq is required by the existing publisher")
    def test_comment_upsert_and_existing_label_filters(self):
        self.env["ISSUE_NUMBER"] = "17"
        (self.runner / "agent_report.md").write_text("Review complete.\n", encoding="utf-8")
        (self.runner / "agent_labels.json").write_text(
            json.dumps([" bug ", "unknown", "bug", "docs", "help"]), encoding="utf-8"
        )
        self.respond(["gh", "api"], "[]")
        self.respond(["gh", "label", "list"], '["bug", "docs", "help"]')
        self.respond(["gh", "issue", "edit"])
        self.run_runtime(
            "publish", "auto-label", "Auto Label", "issue", "add-comment,add-labels", "2", "false"
        )
        marker = "<!-- agent-thread:agent-auto-label-issue-17 -->"
        self.assertEqual(
            (self.runner / "agent_report_marked.md").read_text(), marker + "\n\nReview complete.\n"
        )
        self.respond(
            ["gh", "api", "repos/owner/example/issues/17/comments?per_page=100"],
            json.dumps([{"id": 91, "body": marker}]),
        )
        self.run_runtime(
            "publish", "auto-label", "Auto Label", "issue", "add-comment", "3", "false"
        )
        commands = [entry["args"] for entry in self.calls()]
        self.assertTrue(any(args[:4] == ["gh", "api", "-X", "POST"] for args in commands))
        self.assertTrue(
            any(
                args[:5] == ["gh", "api", "-X", "PATCH", "repos/owner/example/issues/comments/91"]
                for args in commands
            )
        )
        self.assertEqual([args[-1] for args in commands if "--add-label" in args], ["bug", "docs"])
        self.assertEqual(sum(args[:4] == ["gh", "api", "-X", "POST"] for args in commands), 1)
        self.assertEqual(sum(args[:4] == ["gh", "api", "-X", "PATCH"] for args in commands), 1)

    @unittest.skipUnless(shutil.which("jq"), "jq is required by the existing publisher")
    def test_repo_comment_falls_back_to_stable_issue_upsert(self):
        (self.runner / "agent_report.md").write_text("Report\n", encoding="utf-8")
        self.respond(["gh", "issue", "list"], "[]")
        self.respond(["gh", "issue", "create"])
        title = 'Title with "quotes" and $literal'
        self.run_runtime("publish", "fixture", title, "repo", "add-comment", "3", "false")
        self.respond(
            ["gh", "issue", "list"],
            json.dumps([{"number": 41, "body": "<!-- agent-thread:agent-fixture-repo -->"}]),
        )
        self.respond(["gh", "issue", "edit"])
        self.run_runtime("publish", "fixture", title, "repo", "add-comment", "3", "false")
        commands = [entry["args"] for entry in self.calls()]
        self.assertTrue(
            any(args[:3] == ["gh", "issue", "create"] and title in args for args in commands)
        )
        self.assertTrue(any(args[:4] == ["gh", "issue", "edit", "41"] for args in commands))
        self.assertEqual(sum(args[:3] == ["gh", "issue", "create"] for args in commands), 1)
        self.assertEqual(sum(args[:3] == ["gh", "issue", "edit"] for args in commands), 1)

    def test_reviewer_and_milestone_selection_retains_limits(self):
        (self.runner / "agent_report.md").write_text("Report\n", encoding="utf-8")
        self.env["PR_NUMBER"] = "17"
        (self.runner / "agent_reviewers.json").write_text(
            '[" alice ", "unknown", 4, "bob"]', encoding="utf-8"
        )
        self.respond(["gh", "api"], '["alice", "bob"]')
        self.respond(["gh", "pr", "edit"], code=1)
        self.run_runtime(
            "publish", "auto-assign-reviewer", "Assign Reviewer", "pr", "", "3", "false"
        )
        self.env.update(PR_NUMBER="", ISSUE_NUMBER="17")
        (self.runner / "agent_milestone.txt").write_text(" Release 1 \n", encoding="utf-8")
        self.respond(["gh", "api"], '["Release 1"]')
        self.respond(["gh", "issue", "edit"], code=1)
        self.run_runtime("publish", "milestone-assigner", "Milestone", "issue", "", "3", "false")
        commands = [entry["args"] for entry in self.calls()]
        self.assertEqual([args[-1] for args in commands if "--add-reviewer" in args], ["alice"])
        self.assertEqual([args[-1] for args in commands if "--milestone" in args], ["Release 1"])

    def setup_pr_publication(self):
        (self.runner / "agent_report.md").write_text("Report\n", encoding="utf-8")
        self.fake_command(self.python)
        self.respond(["python", str(self.tooling / "scripts/local_agent_maintenance.py"), "check-diff"])
        self.respond(["git"])
        self.respond(["git", "status"], " M docs/a.md\n")
        self.respond(["gh"])
        self.respond(["gh", "pr", "list"], "https://example.invalid/pull/29\n")

    def test_unsigned_pr_reuses_branch_and_guard_precedes_writes(self):
        self.setup_pr_publication()
        self.run_runtime(
            "publish",
            "setup-validator",
            "Setup Validator",
            "repo",
            "create-pull-request",
            "3",
            "false",
        )
        commands = [entry["args"] for entry in self.calls()]
        self.assertEqual(
            commands[1][:3], ["python", str(self.tooling / "scripts/local_agent_maintenance.py"), "check-diff"]
        )
        self.assertIn(
            ["git", "push", "--force-with-lease", "origin", "agent-setup-validator-repo"], commands
        )
        self.assertFalse(any(args[:3] == ["gh", "pr", "create"] for args in commands))
        self.respond(["python", str(self.tooling / "scripts/local_agent_maintenance.py"), "check-diff"], code=1)
        before = len(self.calls())
        result = subprocess.run(
            [
                "bash",
                str(RUNTIME),
                "publish",
                "setup-validator",
                "Setup Validator",
                "repo",
                "create-pull-request",
                "3",
                "false",
            ],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(self.calls()) - before, 2)

    def test_clean_tree_does_not_create_pr(self):
        self.setup_pr_publication()
        self.respond(["git", "status"], "")
        self.run_runtime(
            "publish",
            "setup-validator",
            "Setup Validator",
            "repo",
            "create-pull-request",
            "3",
            "false",
        )
        self.assertEqual(
            [entry["args"] for entry in self.calls()], [["git", "status", "--porcelain"]]
        )

    def test_signed_pr_payload_preserves_literal_graphql_and_expected_head(self):
        self.setup_pr_publication()
        self.env["SIGN_COMMITS"] = "true"
        self.respond(["git", "rev-parse"], "base-oid\n")
        self.respond(["gh", "repo", "view"], "repo-node\n")
        self.respond(["git", "diff", "--name-only", "--diff-filter=AM"], "docs/a.md\n")
        self.respond(["git", "diff", "--name-only", "--diff-filter=D"], "docs/old.md\n")
        (self.repo / "docs").mkdir()
        (self.repo / "docs/a.md").write_bytes(b"new text\n")
        for remote, expected in (
            ("", "base-oid"),
            ("remote-oid\trefs/heads/agent-setup-validator-repo\n", "remote-oid"),
        ):
            with self.subTest(remote=remote):
                self.respond(["git", "ls-remote"], remote)
                self.run_runtime(
                    "publish",
                    "setup-validator",
                    "Setup Validator",
                    "repo",
                    "create-pull-request",
                    "3",
                    "false",
                )
                request = next(
                    entry["input"] for entry in reversed(self.calls()) if "input" in entry
                )
                self.assertIn("mutation($input:", request["query"])
                payload = request["variables"]["input"]
                self.assertEqual(payload["expectedHeadOid"], expected)
                self.assertEqual(
                    payload["fileChanges"],
                    {
                        "additions": [{"path": "docs/a.md", "contents": "bmV3IHRleHQK"}],
                        "deletions": [{"path": "docs/old.md"}],
                    },
                )
        commands = [entry["args"] for entry in self.calls()]
        self.assertTrue(
            any(any(arg.startswith("query=mutation($o:ID!") for arg in args) for args in commands)
        )
        self.assertFalse(any(args[:2] == ["git", "push"] for args in commands))

    def test_conflict_publisher_keeps_own_branch_and_base(self):
        self.setup_pr_publication()
        self.env.update(PR_NUMBER="17", BASE_REF="main")
        self.respond(["git", "grep"], code=1)
        self.respond(["gh", "pr", "list"], "")
        self.respond(["gh", "pr", "create"], "https://example.invalid/pull/29\n")
        self.run_runtime(
            "publish",
            "merge-conflict-helper",
            "Merge Conflict Helper",
            "pr",
            "create-pull-request",
            "3",
            "true",
        )
        commands = [entry["args"] for entry in self.calls()]
        self.assertIn(
            ["git", "push", "--force-with-lease", "origin", "agent/conflict-fix-pr-17"], commands
        )
        create = next(args for args in commands if args[:3] == ["gh", "pr", "create"])
        self.assertEqual(create[create.index("--base") + 1], "main")
        self.assertIn(
            "Candidate conflict-resolution PR: https://example.invalid/pull/29",
            (self.runner / "agent_report_marked.md").read_text(),
        )


if __name__ == "__main__":
    unittest.main()
