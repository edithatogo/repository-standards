"""Unit tests for scripts/compile_aw.py and committed agent-*.yml templates."""

from __future__ import annotations

from pathlib import Path
import ast
import hashlib
import json
import os
import re
import shlex
import subprocess
import tempfile
import unittest

import yaml

import compile_aw
import local_agent_maintenance


ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config" / "mini-swe-agent"
WORKFLOWS_DIR = ROOT / ".github" / "workflows"

PR_COMMENT_TEMPLATE = """---
on:
  pull_request:
    types: [opened, synchronize]
permissions:
  contents: read
  pull-requests: read
tools:
  github:
    toolsets: [pull_requests]
network: defaults
safe-outputs:
  add-comment:
    max: 1
---

# Documentation Checker

## Purpose
Checks whether pull requests update relevant documentation.

## Trigger
Run on pull requests.

## Instructions
1. Review changed files in the pull request diff.
2. Use safe outputs to leave one concise comment listing any missing doc updates.

## Expected Output
- Short Markdown checklist of doc gaps.

## Customization Notes
- Adjust doc paths to match your repository.
"""

ISSUE_TRIAGE_TEMPLATE = """---
on:
  issues:
    types: [opened, edited]
permissions:
  issues: read
safe-outputs:
  add-labels:
    max: 3
  add-comment:
    max: 1
---

# Auto Triage

## Purpose
Classifies incoming issues.

## Trigger
Run when an issue is opened.

## Instructions
1. Read the issue details.
2. Use safe outputs to apply labels and add a clarification comment if needed.

## Expected Output
- Triage decision with labels.

## Customization Notes
- Customize label names.
"""

FILE_EDIT_TEMPLATE = """---
on:
  workflow_dispatch: {}
permissions:
  contents: read
safe-outputs:
  create-pull-request:
    max: 1
---

# Setup Validator

## Purpose
Fixes minor setup doc issues.

## Trigger
Run manually.

## Instructions
1. Check local setup instructions.
2. Use safe outputs to propose a minimal fix.

## Expected Output
- Clean minimal diff and summary.

## Customization Notes
- None.
"""

PINNED_SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$")


def _activation_guard_value(expression: str, context: dict) -> bool:
    """Evaluate this compiler's typed guard subset; actionlint checks its syntax."""
    tree = ast.parse(expression.replace("&&", "and").replace("||", "or"), mode="eval")

    def value(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name) and node.id in {"true", "false"}:
            return node.id == "true"
        if isinstance(node, ast.Attribute):
            return context.get(ast.unparse(node))
        if isinstance(node, ast.BoolOp):
            return (all if isinstance(node.op, ast.And) else any)(value(part) for part in node.values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = value(node.left), value(node.comparators[0])
            if isinstance(node.ops[0], ast.Eq):
                return left == right
            if isinstance(node.ops[0], ast.NotEq):
                return left != right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            args = [value(arg) for arg in node.args]
            if node.func.id == "toJSON" and len(args) == 1:
                return json.dumps(args[0], separators=(",", ":"))
            if node.func.id == "format":
                return args[0].format(*args[1:])
        raise AssertionError(f"Unsupported activation expression: {ast.dump(node)}")

    return bool(value(tree.body))


def _owner_dispatch_context(**changes):
    context = {
        "github.repository_owner": "edithatogo", "github.event.repository.private": False,
        "github.actor": "edithatogo", "github.event_name": "workflow_dispatch",
        "github.actor_id": "42", "github.repository_owner_id": "42",
        "github.triggering_actor": "edithatogo",
        "github.repository_id": "1318044577", "github.ref": "refs/heads/main",
        "github.event.repository.default_branch": "main", "inputs.dry_run": True,
        "inputs.publisher_canary": "", "inputs.issue_number": "",
    }
    context.update(changes)
    return context


def _runtime_arguments(workflow: dict, operation: str) -> list[str]:
    for step in workflow["jobs"]["run-agent"]["steps"]:
        for line in str(step.get("run", "")).splitlines():
            if line.startswith("bash ") and "agent_workflow_runtime.sh" in line:
                args = shlex.split(line)[2:]
                if args[0] == operation:
                    return args
    raise AssertionError(f"Missing runtime operation: {operation}")


def _assert_workflow_hygiene(testcase: unittest.TestCase, workflow: dict, raw: str) -> None:
    on_block = workflow["on"] if "on" in workflow else workflow.get(True)
    testcase.assertIsInstance(on_block, dict)
    testcase.assertEqual(workflow.get("permissions"), {})

    concurrency = workflow.get("concurrency")
    testcase.assertIsInstance(concurrency, dict)
    testcase.assertTrue(str(concurrency.get("group", "")).strip())
    if "publisher_canary" in (on_block.get("workflow_dispatch") or {}).get("inputs", {}):
        testcase.assertEqual(concurrency.get("cancel-in-progress"), "${{ inputs.publisher_canary == '' }}")
    else:
        testcase.assertIs(concurrency.get("cancel-in-progress"), True)

    jobs = workflow.get("jobs")
    testcase.assertIsInstance(jobs, dict)
    testcase.assertEqual(len(jobs), 1, "Generated workflows must run in a single job")

    job = next(iter(jobs.values()))
    testcase.assertEqual(job.get("runs-on"), "ubuntu-latest")
    testcase.assertIsInstance(job.get("timeout-minutes"), int)
    testcase.assertGreater(job["timeout-minutes"], 0)
    testcase.assertIsInstance(job.get("permissions"), dict)

    steps = job.get("steps", [])
    uses_list = [s["uses"] for s in steps if "uses" in s]
    testcase.assertIn("./.standards-tooling/.github/actions/setup-local-llm", uses_list)
    for uses in uses_list:
        if uses.startswith("./"):
            continue
        testcase.assertRegex(uses, PINNED_SHA_RE, f"Action must be pinned to 40-char SHA: {uses}")

    for step in steps:
        run_script = step.get("run", "")
        testcase.assertNotIn("${{ github.event.", run_script)
        testcase.assertNotIn("${{ inputs.", run_script)

    checkout = next(s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@"))
    testcase.assertIs(checkout["with"]["persist-credentials"], False)
    tooling = next(s for s in steps if s.get("name") == "Checkout authoritative workflow tooling")
    testcase.assertEqual(tooling["with"]["repository"], "edithatogo/repository-standards")
    testcase.assertEqual(tooling["with"]["ref"], "${{ job.workflow_sha }}")
    testcase.assertEqual(tooling["with"]["path"], ".standards-tooling")
    testcase.assertIs(tooling["with"]["persist-credentials"], False)
    testcase.assertIs(tooling["with"]["submodules"], False)
    for step in steps:
        if "run" in step and "agent-workflow-runtime" in step["run"]:
            testcase.assertEqual(step["working-directory"], ".agent-target")
    install = next(s for s in steps if s.get("id") == "install")
    testcase.assertEqual(install["env"]["WORKFLOW_SHA"], "${{ job.workflow_sha }}")
    testcase.assertEqual(install["env"]["WORKFLOW_REPOSITORY"], "${{ job.workflow_repository }}")
    testcase.assertEqual(install["env"]["WORKFLOW_FILE_PATH"], "${{ job.workflow_file_path }}")

    declared_inputs = set((on_block.get("workflow_dispatch") or {}).get("inputs", {}).keys())
    call_inputs = set((on_block.get("workflow_call") or {}).get("inputs", {}).keys())
    testcase.assertEqual(declared_inputs, call_inputs, "workflow_dispatch and workflow_call inputs must match")
    for inp_ref in re.findall(r"\binputs\.([A-Za-z0-9_]+)", raw):
        testcase.assertIn(inp_ref, declared_inputs, f"Undeclared input reference: inputs.{inp_ref}")

    testcase.assertEqual(_runtime_arguments(workflow, "run"), ["run"])
    for name in compile_aw.RUNTIME_FILES:
        digest = hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
        testcase.assertIn(digest, raw, f"Workflow must bind the current {name} source")
    testcase.assertNotIn("safe-outputs", raw.lower())


class CompileAwTests(unittest.TestCase):
    def test_manual_dispatch_rejects_non_owner_rerun_and_numeric_identity(self):
        for slug, template, selected in (
            ("documentation-checker", FILE_EDIT_TEMPLATE, {}),
            ("auto-triage", ISSUE_TRIAGE_TEMPLATE, {"inputs.dry_run": False, "inputs.issue_number": "974"}),
            ("setup-validator", FILE_EDIT_TEMPLATE, {"inputs.dry_run": False, "inputs.publisher_canary": "v1"}),
        ):
            _, _, workflow, _ = self._compile_text(template, name=slug)
            guard = workflow["jobs"]["run-agent"]["if"]
            self.assertTrue(_activation_guard_value(guard, _owner_dispatch_context(**selected)))
            for changes in (
                {"github.actor_id": "43"}, {"github.triggering_actor": "github-actions[bot]"},
                {"github.actor_id": None}, {"github.repository_owner_id": None},
                {"github.actor_id": None, "github.repository_owner_id": None},
                {"github.triggering_actor": None},
            ):
                with self.subTest(slug=slug, changes=changes):
                    self.assertFalse(_activation_guard_value(guard, _owner_dispatch_context(**(selected | changes))))

    def test_all_generated_activation_modes_require_owner_manual_preview(self):
        fixture = json.loads((ROOT / "tests/fixtures/agent-workflow-inputs.json").read_text())
        tiers = compile_aw.load_manifest_tiers(compile_aw.MANIFEST_PATH)
        for slug, original in fixture["workflows"].items():
            metadata = yaml.safe_load((CONFIG_DIR / f"{slug}.yaml").read_text())["aw_template"]
            for mode in ("live", "upstream", "dispatch-only"):
                with self.subTest(slug=slug, mode=mode):
                    inputs = {**original, "trigger_mode": mode}
                    workflow = compile_aw.build_workflow(
                        slug=slug, title=metadata["title"], tier_spec=tiers[metadata["tier"]],
                        config_rel=f"config/mini-swe-agent/{slug}.yaml", **inputs,
                    )
                    self.assertEqual(set(workflow["on"]), {"workflow_dispatch", "workflow_call"})
                    for event in ("workflow_dispatch", "workflow_call"):
                        self.assertIs(workflow["on"][event]["inputs"]["dry_run"]["default"], True)
                    guard = workflow["jobs"]["run-agent"]["if"]
                    self.assertTrue(_activation_guard_value(guard, _owner_dispatch_context()))
                    for changes in (
                        {"inputs.dry_run": None}, {"inputs.dry_run": False},
                        {"github.actor": "github-actions[bot]"}, {"github.actor": "another-user"},
                        {"github.event.repository.private": True}, {"github.repository_owner": "another-owner"},
                        *({"github.event_name": name} for name in
                          ("pull_request", "issues", "schedule", "release", "workflow_run", "workflow_call")),
                    ):
                        self.assertFalse(_activation_guard_value(guard, _owner_dispatch_context(**changes)), changes)
                    self.assertNotIn("label.name", guard)
                    self.assertNotIn("ready_for_review", guard)

    def test_only_existing_setup_canary_and_bound_triage_can_publish(self):
        _, _, setup, _ = self._compile_text(FILE_EDIT_TEMPLATE, name="setup-validator")
        setup_guard = setup["jobs"]["run-agent"]["if"]
        for revision in ("v1", "v2"):
            self.assertTrue(_activation_guard_value(setup_guard, _owner_dispatch_context(
                **{"inputs.dry_run": False, "inputs.publisher_canary": revision})))
        for revision in (None, "", "v3", "unknown"):
            self.assertFalse(_activation_guard_value(setup_guard, _owner_dispatch_context(
                **{"inputs.dry_run": False, "inputs.publisher_canary": revision})))
        _, _, triage, _ = self._compile_text(ISSUE_TRIAGE_TEMPLATE, name="auto-triage")
        guard = triage["jobs"]["run-agent"]["if"]
        selected = {"inputs.dry_run": False, "inputs.issue_number": "974"}
        self.assertTrue(_activation_guard_value(guard, _owner_dispatch_context(**selected)))
        for changes in (
            {"inputs.dry_run": None}, {"inputs.dry_run": "false"}, {"inputs.issue_number": ""},
            {"inputs.issue_number": None},
            {"github.repository_id": "2"}, {"github.ref": "refs/heads/candidate"},
            {"github.actor": "github-actions[bot]"}, {"github.event_name": "issues"},
            {"github.event_name": "workflow_run"},
        ):
            self.assertFalse(_activation_guard_value(guard, _owner_dispatch_context(**(selected | changes))), changes)
        self.assertFalse(_activation_guard_value(guard, _owner_dispatch_context(
            **{"inputs.dry_run": False, "inputs.pr_number": "975"})))
        _, _, changed_capabilities, _ = self._compile_text(
            ISSUE_TRIAGE_TEMPLATE, name="auto-triage", write_pr=True)
        self.assertFalse(_activation_guard_value(changed_capabilities["jobs"]["run-agent"]["if"],
                                                _owner_dispatch_context(**selected)))

    def test_manual_triage_positive_integer_guard_precedes_model_preparation(self):
        _, _, workflow, _ = self._compile_text(ISSUE_TRIAGE_TEMPLATE, name="auto-triage")
        steps = workflow["jobs"]["run-agent"]["steps"]
        validation = next(step for step in steps if step.get("id") == "qualification-target")
        self.assertEqual(validation["env"], {"ISSUE_NUMBER": "${{ inputs.issue_number }}"})
        for identifier in ("install", "prepare", "local-llm", "run-agent", "publish"):
            self.assertLess(steps.index(validation), next(i for i, step in enumerate(steps)
                                                         if step.get("id") == identifier))
        for target in ("", "0", "-1", "+1", "01", "1.0", "1e2", "true", "issue-974", " 974", "974 ", "974\n2"):
            with self.subTest(target=target):
                completed = subprocess.run(["bash", "-c", str(validation["run"])],
                                           env={**os.environ, "ISSUE_NUMBER": target}, capture_output=True, text=True)
                self.assertNotEqual(completed.returncode, 0)
        for target in ("1", "974"):
            completed = subprocess.run(["bash", "-c", str(validation["run"])],
                                       env={**os.environ, "ISSUE_NUMBER": target}, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)

    def _compile_text(
        self,
        text: str,
        *,
        name: str,
        tier: str = "auto",
        trigger: str = "live",
        write_pr: bool = False,
    ) -> tuple[str, dict, dict, str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"{name}.md"
            path.write_text(text, encoding="utf-8")
            slug, cfg, wf = compile_aw.compile_template(
                path,
                tier_override=tier,
                trigger_mode=trigger,
                write_pr=write_pr,
            )
            wf_raw = compile_aw._dump_workflow_yaml(wf)
            return slug, cfg, wf, wf_raw

    def test_pr_comment_template_parses_yaml11_on_and_strips_sections(self):
        slug, cfg, wf, raw = self._compile_text(PR_COMMENT_TEMPLATE, name="documentation-checker")
        self.assertEqual(slug, "documentation-checker")
        self.assertEqual(cfg["aw_template"]["tier"], "fast")
        self.assertEqual(cfg["aw_template"]["mode"], "report")
        self.assertEqual(cfg["agent"]["step_limit"], 12)
        self.assertEqual(cfg["model"]["model_name"], "openai/qwen3.5-4b-mtp")

        prompt = str(cfg["aw_template"]["task_prompt"])
        self.assertIn("## Purpose", prompt)
        self.assertIn("## Instructions", prompt)
        self.assertIn("## Expected Output", prompt)
        self.assertNotIn("## Trigger", prompt)
        self.assertNotIn("## Customization Notes", prompt)
        self.assertNotIn("safe outputs", prompt.lower())
        self.assertNotIn("gh-aw", prompt.lower())
        self.assertLessEqual(len(prompt), compile_aw.PROMPT_CHAR_LIMIT)

        _assert_workflow_hygiene(self, wf, raw)
        self.assertIn("workflow_dispatch", wf["on"])
        self.assertIn("workflow_call", wf["on"])
        self.assertNotIn("pull_request", wf["on"])
        self.assertIn("pr_number", wf["on"]["workflow_dispatch"]["inputs"])
        self.assertTrue(wf["on"]["workflow_dispatch"]["inputs"]["dry_run"]["default"])
        self.assertNotIn("agent:documentation-checker", wf["jobs"]["run-agent"]["if"])
        self.assertNotIn("ready_for_review", wf["jobs"]["run-agent"]["if"])

        checkout = wf["jobs"]["run-agent"]["steps"][0]
        self.assertIs(checkout["with"]["persist-credentials"], False)

    def test_issue_triage_and_upstream_trigger_mode(self):
        slug, cfg, wf, raw = self._compile_text(
            ISSUE_TRIAGE_TEMPLATE,
            name="auto-triage",
            trigger="upstream",
        )
        self.assertEqual(slug, "auto-triage")
        self.assertEqual(cfg["aw_template"]["tier"], "fast")
        self.assertEqual(cfg["aw_template"]["label_limit"], 3)
        self.assertIn("$RUNNER_TEMP/agent_labels.json", str(cfg["aw_template"]["task_prompt"]))
        self.assertIn("repository_labels", str(cfg["aw_template"]["task_prompt"]))
        self.assertIn("one exact `## Labels` section", str(cfg["aw_template"]["task_prompt"]))
        self.assertIn("write `[]` in both", str(cfg["agent"]["system_template"]))
        self.assertEqual(cfg["agent"]["step_limit"], 12)
        self.assertEqual(cfg["agent"]["wall_time_limit_seconds"], 900)
        self.assertEqual(cfg["agent"]["cost_limit"], 0.0)
        self.assertEqual(cfg["model"]["model_name"], "openai/qwen3.5-4b-mtp")
        self.assertEqual(wf["jobs"]["run-agent"]["timeout-minutes"], 25)
        self.assertNotIn("issues", wf["on"])
        self.assertIn("workflow_dispatch", wf["on"])
        _assert_workflow_hygiene(self, wf, raw)
        self.assertEqual(_runtime_arguments(wf, "publish")[3:6],
                         ["issue", "add-comment,add-labels", "3"])

    def test_tier_routing_and_override(self):
        _, heavy_cfg, _, _ = self._compile_text(PR_COMMENT_TEMPLATE, name="error-handling-reviewer")
        self.assertEqual(heavy_cfg["aw_template"]["tier"], "accurate")
        self.assertEqual(heavy_cfg["agent"]["step_limit"], 6)
        self.assertEqual(heavy_cfg["model"]["model_name"], "openai/qwen3.5-9b-mtp")

        _, override_cfg, _, _ = self._compile_text(
            PR_COMMENT_TEMPLATE,
            name="documentation-checker",
            tier="accurate",
        )
        self.assertEqual(override_cfg["aw_template"]["tier"], "accurate")
        self.assertEqual(override_cfg["agent"]["step_limit"], 6)

    def test_setup_no_edit_completion_does_not_relax_other_edit_agents(self):
        _, setup, _, _ = self._compile_text(FILE_EDIT_TEMPLATE, name="setup-validator")
        _, other, _, _ = self._compile_text(FILE_EDIT_TEMPLATE, name="ci-failure-fixer")
        prompt = setup["agent"]["system_template"]
        self.assertIn("If tracked files changed, relevant validation must pass", prompt)
        self.assertIn("leave tracked files unchanged", prompt)
        self.assertIn("do not invent an edit or claim repair verification", prompt)
        self.assertIn("never research acquisition or scientific analysis", prompt)
        self.assertEqual(other["agent"]["system_template"], compile_aw.EDIT_SYSTEM_TEMPLATE.strip() + "\n")
        self.assertNotIn("context", other["agent"])
        self.assertEqual(setup["agent"]["context"],
                         {"context_class": "truncate", "threshold": 0.75, "keep_ratio": 0.5})
        self.assertEqual(setup["agent"]["step_limit"], 6)
        self.assertEqual(setup["agent"]["wall_time_limit_seconds"], 900)

    def test_file_edit_template_routes_to_accurate_and_validates_config(self):
        _, cfg, wf, raw = self._compile_text(FILE_EDIT_TEMPLATE, name="setup-validator")
        self.assertEqual(cfg["aw_template"]["tier"], "accurate")
        self.assertEqual(cfg["aw_template"]["mode"], "edit")
        self.assertEqual(wf["jobs"]["run-agent"]["permissions"]["contents"], "write")
        self.assertEqual(_runtime_arguments(wf, "publish")[3:],
                         ["repo", "create-pull-request", "3", "false"])
        self.assertNotIn("pr_number", wf["on"]["workflow_dispatch"]["inputs"])
        self.assertNotIn("issue_number", wf["on"]["workflow_dispatch"]["inputs"])
        _assert_workflow_hygiene(self, wf, raw)

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "setup-validator.yaml"
            cfg_path.write_text(compile_aw._dump_yaml(cfg), encoding="utf-8")
            loaded = local_agent_maintenance._load_yaml_config(cfg_path)
            guardrails = local_agent_maintenance._extract_guardrails(loaded)
            self.assertIn("GH_TOKEN", guardrails["stripped_env_vars"])
            self.assertTrue(guardrails["blocked_command_patterns"])

    def test_publisher_canary_is_opt_in_and_excludes_the_agent_and_legacy_writer(self):
        _, _, workflow, raw = self._compile_text(FILE_EDIT_TEMPLATE, name="setup-validator")
        self.assertEqual(workflow["on"]["workflow_dispatch"]["inputs"]["publisher_canary"]["default"], "")
        steps = workflow["jobs"]["run-agent"]["steps"]
        for name in ("Install pinned local-agent venv", "Prepare context and task prompt",
                     "Start local llama-server (MTP)", "Run bounded mini-swe-agent loop",
                     "Publish deterministic outputs"):
            self.assertIn("inputs.publisher_canary == ''", next(s for s in steps if s["name"] == name)["if"])
        actions = [s for s in steps if str(s.get("uses", "")).startswith("peter-evans/create-pull-request@")]
        self.assertEqual(len(actions), 2)
        for action in actions:
            self.assertEqual(action["uses"], compile_aw.PINNED_CREATE_PULL_REQUEST)
            self.assertEqual(action["with"]["token"], "${{ github.token }}")
            self.assertEqual(action["with"]["branch"], "agent/maintenance-lib02-publisher-canary")
            self.assertEqual(action["with"]["base"], "main")
            self.assertEqual(action["with"]["add-paths"], "docs/maintenance-publisher-canary.md")
            self.assertIs(action["with"]["delete-branch"], False)
            self.assertIs(action["with"]["maintainer-can-modify"], False)
            self.assertIn("steps.canary-prepare.outputs.publish == 'true'", action["if"])
            self.assertIn("inputs.dry_run != true", action["if"])
            self.assertNotIn("branch-suffix", action["with"])
        self.assertIn("inputs.publisher_canary == ''", workflow["concurrency"]["cancel-in-progress"])
        self.assertIn("maintenance-lib02-publisher-canary", workflow["concurrency"]["group"])
        self.assertIn("if: always() && inputs.publisher_canary != ''", raw)
        _, _, other, _ = self._compile_text(FILE_EDIT_TEMPLATE, name="documentation-checker")
        self.assertNotIn("publisher_canary", other["on"]["workflow_dispatch"]["inputs"])

    def test_committed_setup_validator_matches_the_generator(self):
        cfg = yaml.safe_load((CONFIG_DIR / "setup-validator.yaml").read_text(encoding="utf-8"))
        self.assertEqual(cfg["agent"]["context"],
                         {"context_class": "truncate", "threshold": 0.75, "keep_ratio": 0.5})
        self.assertEqual(cfg["model"]["context_window"], 16384)
        self.assertEqual(cfg["agent"]["step_limit"], 12)
        self.assertEqual(cfg["agent"]["wall_time_limit_seconds"], 900)
        metadata = cfg["aw_template"]
        expected = compile_aw.build_workflow(
            slug=metadata["name"], title=metadata["title"],
            tier_spec=compile_aw.load_manifest_tiers(compile_aw.MANIFEST_PATH)[metadata["tier"]],
            on_block={"workflow_dispatch": {}},
            safe_outputs={key: {} for key in metadata["safe_outputs"]},
            config_rel="config/mini-swe-agent/setup-validator.yaml", trigger_mode="live",
        )
        self.assertEqual((WORKFLOWS_DIR / "agent-setup-validator.yml").read_text(encoding="utf-8"),
                         compile_aw._dump_workflow_yaml(expected))

    def test_all_committed_workflows_match_pinned_template_inputs(self):
        fixture = json.loads((ROOT / "tests/fixtures/agent-workflow-inputs.json").read_text(encoding="utf-8"))
        self.assertEqual(fixture["upstream_ref"], compile_aw.UPSTREAM_PINNED_REF)
        self.assertEqual(set(fixture["workflows"]),
                         {p.stem.removeprefix("agent-") for p in WORKFLOWS_DIR.glob("agent-*.yml")})
        tiers = compile_aw.load_manifest_tiers(compile_aw.MANIFEST_PATH)
        for slug, inputs in fixture["workflows"].items():
            with self.subTest(slug=slug):
                metadata = yaml.safe_load((CONFIG_DIR / f"{slug}.yaml").read_text(encoding="utf-8"))["aw_template"]
                expected = compile_aw.build_workflow(
                    slug=slug, title=metadata["title"], tier_spec=tiers[metadata["tier"]],
                    config_rel=f"config/mini-swe-agent/{slug}.yaml", **inputs,
                )
                self.assertEqual((WORKFLOWS_DIR / f"agent-{slug}.yml").read_text(encoding="utf-8"),
                                 compile_aw._dump_workflow_yaml(expected))

    def test_write_pr_flag_and_merge_conflict_resolver(self):
        slug, cfg, wf, raw = self._compile_text(
            PR_COMMENT_TEMPLATE,
            name="merge-conflict-helper",
            write_pr=True,
        )
        self.assertEqual(slug, "merge-conflict-helper")
        self.assertEqual(cfg["aw_template"]["tier"], "accurate")
        self.assertEqual(cfg["aw_template"]["mode"], "edit")
        self.assertEqual(cfg["agent"]["mode"], "yolo")
        self.assertIs(cfg["agent"]["confirm_exit"], False)
        self.assertEqual(wf["jobs"]["run-agent"]["permissions"]["contents"], "write")
        self.assertNotIn("agent:resolve-conflicts", wf["jobs"]["run-agent"]["if"])
        self.assertEqual(_runtime_arguments(wf, "prepare"),
                         ["prepare", "merge-conflict-helper", "pr", "true", "false", "false"])
        self.assertEqual(_runtime_arguments(wf, "publish")[-1], "true")
        _assert_workflow_hygiene(self, wf, raw)

    def test_phase1_phase2_hooks_emitted(self):
        _, cfg, wf, raw = self._compile_text(PR_COMMENT_TEMPLATE, name="documentation-checker", write_pr=True)
        self.assertIn("tool_outputs", cfg["agent"]["system_template"])
        self.assertIn("skills_index", cfg["agent"]["system_template"])
        self.assertIn("Command failed (rc={{ output.returncode }})", cfg["model"]["observation_template"])
        self.assertEqual(_runtime_arguments(wf, "prepare"),
                         ["prepare", "documentation-checker", "pr", "false", "false", "false"])
        self.assertEqual(_runtime_arguments(wf, "publish")[4], "add-comment,create-pull-request")
        self.assertIn("# v7.0.1", raw)
        self.assertIn("# v7.1.0", raw)
        self.assertIn("$RUNNER_TEMP_DIR/agent-workflow-runtime/agent_workflow_runtime.sh", raw)
        self.assertIn("sha256sum --check --status", raw)
        self.assertLess(
            raw.index("Install pinned local-agent venv"),
            raw.index("Prepare context and task prompt"),
        )

    def test_validate_prompt_rejects_forbidden_tokens(self):
        with self.assertRaises(ValueError):
            compile_aw.validate_prompt("Use gh-aw to post comments")
        with self.assertRaises(ValueError):
            compile_aw.validate_prompt("Use safe-outputs to label")
        with self.assertRaises(ValueError):
            compile_aw.validate_prompt("Call https://api.openai.com/v1/chat/completions")
        with self.assertRaises(ValueError):
            compile_aw.validate_prompt("x" * (compile_aw.PROMPT_CHAR_LIMIT + 1))

    def test_publisher_serializes_only_recognized_exact_capability_keys(self):
        script = compile_aw._build_publish_script(
            slug="fixture", title="Fixture", context_kind="pr",
            safe_outputs={"annotation,add-comment": {}, "update-issue": {}, "unknown": {}},
        )
        call = next(line for line in script.splitlines() if line.startswith("bash "))
        self.assertEqual(shlex.split(call)[6], "update-issue")

    def test_committed_generated_artifacts_pass_hygiene(self):
        configs = sorted(CONFIG_DIR.glob("*.yaml")) if CONFIG_DIR.exists() else []
        for cfg_path in configs:
            loaded = local_agent_maintenance._load_yaml_config(cfg_path)
            self.assertIn("aw_template", loaded, f"Missing aw_template in {cfg_path.name}")
            compile_aw.validate_prompt(str(loaded["aw_template"]["task_prompt"]))
            local_agent_maintenance._extract_guardrails(loaded)

        workflows = sorted(WORKFLOWS_DIR.glob("agent-*.yml"))
        self.assertGreaterEqual(len(workflows), 38)
        self.assertFalse((WORKFLOWS_DIR / "agent-stale-issue-closer.yml").exists())
        for wf_path in workflows:
            raw = wf_path.read_text(encoding="utf-8")
            wf = yaml.safe_load(raw)
            _assert_workflow_hygiene(self, wf, raw)
            on_block = wf["on"] if "on" in wf else wf.get(True)
            self.assertTrue(on_block["workflow_dispatch"]["inputs"]["dry_run"]["default"], wf_path.name)
            live_triggers = set(on_block.keys()) - {"workflow_dispatch", "workflow_call"}
            self.assertFalse(live_triggers, f"{wf_path.name} has automatic triggers: {sorted(live_triggers)}")
            publish_args = _runtime_arguments(wf, "publish")
            capabilities = set(publish_args[4].split(","))
            self.assertTrue(capabilities & {"add-comment", "update-issue", "create-issue", "create-pull-request", "add-labels"})
            if "create-pull-request" in capabilities:
                self.assertIn(
                    "GH_PAT",
                    ((on_block.get("workflow_call") or {}).get("secrets") or {}),
                    f"{wf_path.name} must declare workflow_call.secrets.GH_PAT",
                )
                self.assertIn("secrets.GH_PAT || github.token", raw, wf_path.name)
            slug = wf_path.stem.removeprefix("agent-")
            if slug in compile_aw.REPO_HISTORY_SLUGS:
                self.assertIn("fetch-depth: 0", raw, f"{wf_path.name} must use fetch-depth: 0")
            if "sign_commits" in (on_block["workflow_dispatch"]["inputs"] or {}):
                self.assertIn("create-pull-request", capabilities)
                self.assertEqual(publish_args[-1], "false", "Conflict publishing stays separate")

    def test_repo_context_live_triggers_and_idempotent_writes(self):
        repo_comment_tmpl = """---
on:
  workflow_dispatch: {}
permissions:
  contents: read
safe-outputs:
  add-comment:
    max: 1
---

# Secret Leak Detector

## Purpose
Scan diffs or repo for leaked secrets.

## Instructions
1. Inspect diff or repo and report findings.

## Expected Output
- Findings list.
"""
        _, _, wf, raw = self._compile_text(repo_comment_tmpl, name="secret-leak-detector")
        _assert_workflow_hygiene(self, wf, raw)
        self.assertNotIn("pull_request", wf["on"])
        self.assertIn("pr_number", wf["on"]["workflow_dispatch"]["inputs"])
        self.assertNotIn("agent:secret-leak-detector", wf["jobs"]["run-agent"]["if"])
        self.assertIn("github.event_name == 'workflow_dispatch'", wf["jobs"]["run-agent"]["if"])
        self.assertEqual(_runtime_arguments(wf, "prepare")[2:5], ["repo", "false", "true"])
        self.assertEqual(_runtime_arguments(wf, "publish")[2:5], ["Secret Leak Detector", "repo", "add-comment"])

        repo_issue_tmpl = """---
on:
  workflow_dispatch: {}
permissions:
  contents: read
safe-outputs:
  create-issue:
    max: 1
---

# Release Notes Generator

## Purpose
Draft release notes.

## Instructions
1. Summarize changes since previous release.

## Expected Output
- Draft release notes.
"""
        _, _, wf, raw = self._compile_text(repo_issue_tmpl, name="release-notes-generator")
        _assert_workflow_hygiene(self, wf, raw)
        self.assertNotIn("release", wf["on"])
        self.assertEqual(_runtime_arguments(wf, "publish")[2:5], ["Release Notes Generator", "repo", "create-issue"])
        self.assertNotIn("pr_number", wf["on"]["workflow_dispatch"]["inputs"])

        _, _, wf, raw = self._compile_text(repo_issue_tmpl, name="cve-tracker")
        _assert_workflow_hygiene(self, wf, raw)
        self.assertNotIn("schedule", wf["on"])

        _, _, wf, raw = self._compile_text(FILE_EDIT_TEMPLATE, name="setup-validator", write_pr=True)
        _assert_workflow_hygiene(self, wf, raw)
        self.assertNotIn("schedule", wf["on"])
        self.assertNotIn("pr_number", wf["on"]["workflow_dispatch"]["inputs"])
        self.assertNotIn("issue_number", wf["on"]["workflow_dispatch"]["inputs"])
        self.assertIn("GH_PAT", wf["on"]["workflow_call"]["secrets"])
        self.assertIn("secrets.GH_PAT || github.token", raw)
        self.assertEqual(wf["jobs"]["run-agent"]["steps"][0]["with"]["fetch-depth"], 1)

    def test_collect_trigger_labels_and_history_depth(self):
        labels = dict(compile_aw.collect_trigger_labels(WORKFLOWS_DIR))
        self.assertEqual(labels, {}, "Labels do not activate the held generated fleet")
        self.assertIn("release-notes-generator", compile_aw.REPO_HISTORY_SLUGS)
        self.assertIn("dependency-update-summary", compile_aw.REPO_HISTORY_SLUGS)



    def test_phase5d_mutations_ci_fixer_and_sign_commits(self):
        for slug in ("auto-assign-reviewer", "milestone-assigner"):
            workflow = yaml.safe_load((WORKFLOWS_DIR / f"agent-{slug}.yml").read_text(encoding="utf-8"))
            self.assertEqual(_runtime_arguments(workflow, "publish")[1], slug)
        for slug, limit in (("duplicate-detector", "1"), ("security-review-requester", "2")):
            workflow = yaml.safe_load((WORKFLOWS_DIR / f"agent-{slug}.yml").read_text(encoding="utf-8"))
            args = _runtime_arguments(workflow, "publish")
            self.assertIn("add-labels", args[4].split(","))
            self.assertEqual(args[5], limit)
        cff = (WORKFLOWS_DIR / "agent-ci-failure-fixer.yml").read_text(encoding="utf-8")
        workflow = yaml.safe_load(cff)
        self.assertEqual(_runtime_arguments(workflow, "prepare")[-1], "true")
        self.assertIn("actions: read", cff)
        self.assertIn("create-pull-request", _runtime_arguments(workflow, "publish")[4])
        self.assertIn("sign_commits", cff)
        mch = (WORKFLOWS_DIR / "agent-merge-conflict-helper.yml").read_text(encoding="utf-8")
        self.assertNotIn("sign_commits", mch)



    def test_phase6_prescan_and_upsert_comment_arg_hardening(self):
        for fname in (
            "agent-cve-tracker.yml",
            "agent-dependency-vulnerability-alert.yml",
            "agent-dependency-update-summary.yml",
        ):
            raw = (WORKFLOWS_DIR / fname).read_text(encoding="utf-8")
            workflow = yaml.safe_load(raw)
            self.assertEqual(_runtime_arguments(workflow, "prepare")[1:3],
                             [Path(fname).stem.removeprefix("agent-"), "repo"])
        sv = (WORKFLOWS_DIR / "agent-setup-validator.yml").read_text(encoding="utf-8")
        self.assertEqual(_runtime_arguments(yaml.safe_load(sv), "prepare")[1:3], ["setup-validator", "repo"])


    def test_no_empty_if_fi_in_agent_workflows(self):
        import re as _re
        for wf_path in sorted(WORKFLOWS_DIR.glob("agent-*.yml")):
            doc = yaml.safe_load(wf_path.read_text(encoding="utf-8")) or {}
            for job in (doc.get("jobs") or {}).values():
                for step in (job.get("steps") or []):
                    run_script = str(step.get("run", ""))
                    if not run_script:
                        continue
                    parsed = subprocess.run(["bash", "-n"], input=run_script, text=True, capture_output=True)
                    self.assertEqual(parsed.returncode, 0, f"{wf_path.name}: {parsed.stderr}")
                    self.assertIsNone(
                        _re.search(r"\bthen\s*\n\s*fi\b", run_script),
                        f"{wf_path.name} step {step.get('name')!r} has an empty if/then/fi block",
                    )
                    shell_only = _re.sub(r"<<-?['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?\n.*?\n[ \t]*\1\b", "", run_script, flags=_re.S)
                    if_count = len(_re.findall(r"(?m)^\s*if\b", shell_only))
                    fi_count = len(_re.findall(r"(?m)(?:^\s*|;\s*)fi\b", shell_only))
                    self.assertEqual(
                        if_count,
                        fi_count,
                        f"{wf_path.name} step {step.get('name')!r} has unbalanced if ({if_count}) vs fi ({fi_count})",
                    )

    def test_static_runtime_parses_as_bash(self):
        result = subprocess.run(["bash", "-n", str(ROOT / "scripts/agent_workflow_runtime.sh")],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
