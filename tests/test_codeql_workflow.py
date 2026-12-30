"""Regression tests for path-scoped .github/workflows/codeql.yml."""

from __future__ import annotations

import importlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
CODEQL_WORKFLOW = ROOT / ".github" / "workflows" / "codeql.yml"

EXPECTED_CHECKOUT = (
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
)
EXPECTED_CODEQL_INIT = (
    "github/codeql-action/init@536ab0cf61cdc964bbc218ac93b5274e7c297b2c"
)
EXPECTED_CODEQL_ANALYZE = (
    "github/codeql-action/analyze@536ab0cf61cdc964bbc218ac93b5274e7c297b2c"
)
PINNED_USES_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$"
)
EXPRESSION_RE = re.compile(r"\$\{\{.*?\}\}")


def _strip_inline_comment(value: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(value):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or value[idx - 1].isspace():
                return value[:idx].rstrip()
    return value.rstrip()


def _parse_scalar(raw: str) -> object:
    val = _strip_inline_comment(raw.strip())
    if val == "":
        return None
    if val == "{}":
        return {}
    if val == "[]":
        return []
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    if (val.startswith('"') and val.endswith('"')) or (
        val.startswith("'") and val.endswith("'")
    ):
        return val[1:-1]
    if val == "true":
        return True
    if val == "false":
        return False
    if re.fullmatch(r"-?[0-9]+", val):
        return int(val)
    return val


def _parse_yaml_stdlib(text: str) -> dict[str, object]:
    """Minimal stdlib YAML-subset parser supporting workflow mappings, lists, and | blocks."""
    raw_lines = text.splitlines()

    def _next_non_empty(idx: int) -> int | None:
        while idx < len(raw_lines):
            stripped = raw_lines[idx].strip()
            if stripped and not stripped.startswith("#"):
                return idx
            idx += 1
        return None

    def _parse_block(idx: int, min_indent: int) -> tuple[object, int]:
        first = _next_non_empty(idx)
        if first is None:
            return {}, len(raw_lines)
        indent = len(raw_lines[first]) - len(raw_lines[first].lstrip(" "))
        if indent < min_indent:
            return {}, first
        if raw_lines[first].lstrip(" ").startswith("- "):
            return _parse_list(first, indent)
        return _parse_mapping(first, indent)

    def _parse_literal_scalar(idx: int, parent_indent: int) -> tuple[str, int]:
        lines: list[str] = []
        block_indent: int | None = None
        while idx < len(raw_lines):
            line = raw_lines[idx]
            if not line.strip():
                lines.append("")
                idx += 1
                continue
            cur_indent = len(line) - len(line.lstrip(" "))
            if cur_indent <= parent_indent:
                break
            if block_indent is None:
                block_indent = cur_indent
            lines.append(line[block_indent:] if len(line) >= block_indent else "")
            idx += 1
        while lines and lines[-1] == "":
            lines.pop()
        return "\n".join(lines) + "\n", idx

    def _split_key_val(content: str) -> tuple[str, str]:
        in_single = False
        in_double = False
        for pos, ch in enumerate(content):
            if ch == "'" and not in_double:
                in_single = not in_single
            elif ch == '"' and not in_single:
                in_double = not in_double
            elif ch == ":" and not in_single and not in_double:
                if pos + 1 == len(content) or content[pos + 1].isspace():
                    return content[:pos].strip(), content[pos + 1 :].strip()
        raise ValueError(f"Expected mapping key: value in {content!r}")

    def _parse_list(idx: int, list_indent: int) -> tuple[list[object], int]:
        items: list[object] = []
        while True:
            nxt = _next_non_empty(idx)
            if nxt is None:
                return items, len(raw_lines)
            line = raw_lines[nxt]
            cur_indent = len(line) - len(line.lstrip(" "))
            if cur_indent < list_indent:
                return items, nxt
            if cur_indent != list_indent or not line.lstrip(" ").startswith("- "):
                return items, nxt
            rest = line[list_indent + 2 :]
            idx = nxt + 1
            if ":" in rest and not rest.strip().startswith(("'", '"')):
                key, val_part = _split_key_val(rest)
                item: dict[str, object] = {}
                item_indent = list_indent + 2
                if val_part == "|":
                    val, idx = _parse_literal_scalar(idx, item_indent)
                elif val_part == "":
                    peek = _next_non_empty(idx)
                    if peek is not None and (
                        len(raw_lines[peek]) - len(raw_lines[peek].lstrip(" "))
                    ) > item_indent:
                        val, idx = _parse_block(idx, item_indent + 1)
                    else:
                        val = None
                else:
                    val = _parse_scalar(val_part)
                item[key] = val
                peek = _next_non_empty(idx)
                if peek is not None and (
                    len(raw_lines[peek]) - len(raw_lines[peek].lstrip(" "))
                ) == item_indent:
                    extra, idx = _parse_mapping(peek, item_indent)
                    item.update(extra)
                items.append(item)
            else:
                items.append(_parse_scalar(rest))

    def _parse_mapping(idx: int, map_indent: int) -> tuple[dict[str, object], int]:
        mapping: dict[str, object] = {}
        while True:
            nxt = _next_non_empty(idx)
            if nxt is None:
                return mapping, len(raw_lines)
            line = raw_lines[nxt]
            cur_indent = len(line) - len(line.lstrip(" "))
            if cur_indent < map_indent:
                return mapping, nxt
            if cur_indent != map_indent or line.lstrip(" ").startswith("- "):
                return mapping, nxt
            key, val_part = _split_key_val(line[map_indent:])
            idx = nxt + 1
            if val_part == "|":
                val, idx = _parse_literal_scalar(idx, map_indent)
            elif val_part == "":
                peek = _next_non_empty(idx)
                if peek is not None and (
                    len(raw_lines[peek]) - len(raw_lines[peek].lstrip(" "))
                ) > map_indent:
                    val, idx = _parse_block(idx, map_indent + 1)
                else:
                    val = None
            else:
                val = _parse_scalar(val_part)
            mapping[key] = val

    parsed, _ = _parse_block(0, 0)
    assert isinstance(parsed, dict)
    return parsed


def _load_workflow() -> dict[str, object]:
    raw = CODEQL_WORKFLOW.read_text(encoding="utf-8")
    try:
        yaml_mod = importlib.import_module("yaml")
    except ModuleNotFoundError:
        return _parse_yaml_stdlib(raw)
    data = yaml_mod.safe_load(raw)
    assert isinstance(data, dict)
    return data


def _get_on_block(workflow: dict[str, object]) -> dict[str, object]:
    if "on" in workflow:
        on_block = workflow["on"]
    elif True in workflow:
        on_block = workflow[True]
    else:
        raise AssertionError("Workflow missing top-level on: block")
    assert isinstance(on_block, dict)
    return on_block


def _extract_scope_python(workflow: dict[str, object]) -> str:
    jobs = workflow["jobs"]
    assert isinstance(jobs, dict)
    detect = jobs["detect-changes"]
    assert isinstance(detect, dict)
    steps = detect["steps"]
    assert isinstance(steps, list)
    scope_step = next(s for s in steps if isinstance(s, dict) and s.get("id") == "scope")
    run_text = scope_step["run"]
    assert isinstance(run_text, str)
    match = re.search(r"python3 - <<'PY'\n(.*?)\nPY\s*$", run_text, re.DOTALL)
    assert match is not None, "Expected embedded python3 heredoc in scope step"
    return textwrap.dedent(match.group(1))


class CodeQLWorkflowTests(unittest.TestCase):
    def test_full_scan_events_need_no_git_history(self) -> None:
        workflow = _load_workflow()
        checkout = workflow['jobs']['detect-changes']['steps'][0]
        self.assertEqual(checkout['with']['fetch-depth'],
                         "${{ (github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') && 1 || 0 }}")
        script = _extract_scope_python(workflow)
        with tempfile.TemporaryDirectory() as directory:
            for event in ('schedule', 'workflow_dispatch'):
                output = Path(directory) / event
                result = subprocess.run([sys.executable, '-c', script], cwd=directory,
                                        env={**os.environ, 'PATH': directory,
                                             'EVENT_NAME': event, 'GITHUB_OUTPUT': str(output)},
                                        text=True, capture_output=True, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(dict(line.split('=') for line in output.read_text().splitlines()),
                                 {language: 'true' for language in
                                  ('actions', 'python', 'javascript_typescript', 'rust')})

    def test_stdlib_parser_matches_pyyaml_when_available(self) -> None:
        raw = CODEQL_WORKFLOW.read_text(encoding="utf-8")
        stdlib_doc = _parse_yaml_stdlib(raw)
        try:
            yaml_mod = importlib.import_module("yaml")
        except ModuleNotFoundError:
            self.assertEqual(stdlib_doc.get("name"), "CodeQL")
            return
        pyyaml_doc = yaml_mod.safe_load(raw)
        if True in pyyaml_doc:
            pyyaml_doc = {("on" if k is True else k): v for k, v in pyyaml_doc.items()}
        self.assertEqual(stdlib_doc, pyyaml_doc)

    def test_triggers_and_anti_deadlock_invariants(self) -> None:
        workflow = _load_workflow()
        self.assertEqual(workflow.get("name"), "CodeQL")

        on_block = _get_on_block(workflow)
        self.assertEqual(
            set(on_block.keys()),
            {"push", "pull_request", "merge_group", "schedule", "workflow_dispatch"},
        )

        push_cfg = on_block["push"]
        self.assertEqual(push_cfg, {"branches": ["main"]})
        self.assertNotIn("paths", push_cfg)
        self.assertNotIn("paths-ignore", push_cfg)

        pr_cfg = on_block["pull_request"]
        self.assertEqual(pr_cfg, {"branches": ["main"]})
        self.assertNotIn("paths", pr_cfg)
        self.assertNotIn("paths-ignore", pr_cfg)

        self.assertEqual(on_block["merge_group"], {"types": ["checks_requested"]})

        schedule = on_block["schedule"]
        self.assertIsInstance(schedule, list)
        self.assertGreaterEqual(len(schedule), 1)
        self.assertIsInstance(schedule[0], dict)
        self.assertIn("cron", schedule[0])

    def test_top_level_permissions_and_pr_only_concurrency_cancel(self) -> None:
        workflow = _load_workflow()
        self.assertEqual(workflow.get("permissions"), {"contents": "read"})
        self.assertEqual(
            workflow.get("concurrency"),
            {
                "group": "codeql-v2-${{ github.ref }}",
                "cancel-in-progress": "${{ github.event_name == 'pull_request' }}",
            },
        )

    def test_required_check_matrix_fail_closed_and_optional_template_jobs(self) -> None:
        workflow = _load_workflow()
        jobs = workflow["jobs"]
        assert isinstance(jobs, dict)
        self.assertEqual(
            set(jobs.keys()),
            {
                "detect-changes",
                "analyze",
                "analyze-templates-js",
                "analyze-templates-rust",
            },
        )

        detect = jobs["detect-changes"]
        assert isinstance(detect, dict)
        scope_step = next(
            s
            for s in detect["steps"]
            if isinstance(s, dict) and s.get("id") == "scope"
        )
        self.assertEqual(
            scope_step.get("env"),
            {
                "EVENT_NAME": "${{ github.event_name }}",
                "BASE_SHA": "${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha }}",
                "HEAD_SHA": "${{ github.event.pull_request.head.sha || github.event.merge_group.head_sha }}",
                "PUSH_BEFORE": "${{ github.event.before }}",
                "PUSH_AFTER": "${{ github.sha }}",
            },
        )

        analyze = jobs["analyze"]
        assert isinstance(analyze, dict)
        self.assertEqual(analyze.get("name"), "Analyze (${{ matrix.language }})")
        self.assertEqual(analyze.get("needs"), "detect-changes")
        self.assertEqual(
            analyze.get("if"),
            "${{ !cancelled() }}",
            "Required checks must handle scope failures but stop after workflow cancellation",
        )
        self.assertEqual(
            analyze.get("strategy"),
            {"fail-fast": False, "matrix": {"language": ["actions", "python"]}},
        )

        steps = analyze["steps"]
        assert isinstance(steps, list)
        cond_fail = (
            "${{ needs.detect-changes.result != 'success' || "
            "(needs.detect-changes.outputs[matrix.language] != 'true' && "
            "needs.detect-changes.outputs[matrix.language] != 'false') }}"
        )
        cond_run = (
            "${{ needs.detect-changes.result == 'success' && "
            "needs.detect-changes.outputs[matrix.language] == 'true' }}"
        )
        cond_skip = (
            "${{ needs.detect-changes.result == 'success' && "
            "needs.detect-changes.outputs[matrix.language] == 'false' }}"
        )

        # Fail-closed guard must sit first now that harden-runner is removed.
        fail_step = steps[0]
        assert isinstance(fail_step, dict)
        self.assertEqual(fail_step.get("if"), cond_fail)
        self.assertEqual(
            fail_step.get("env"),
            {
                "DETECT_RESULT": "${{ needs.detect-changes.result }}",
                "LANG_DECISION": "${{ needs.detect-changes.outputs[matrix.language] }}",
                "LANG_NAME": "${{ matrix.language }}",
            },
        )
        fail_run = str(fail_step.get("run", ""))
        self.assertIn("::error::", fail_run)
        self.assertIn("exit 1", fail_run)

        guarded_scan_steps = [
            s
            for s in steps
            if isinstance(s, dict)
            and (
                str(s.get("uses", "")).startswith("actions/checkout@")
                or str(s.get("uses", "")).startswith("github/codeql-action/")
            )
        ]
        self.assertEqual(len(guarded_scan_steps), 3)
        for step in guarded_scan_steps:
            self.assertEqual(step.get("if"), cond_run)

        skip_steps = [
            s for s in steps if isinstance(s, dict) and s.get("if") == cond_skip
        ]
        self.assertEqual(len(skip_steps), 1)
        self.assertEqual(
            skip_steps[0].get("env"), {"LANG_NAME": "${{ matrix.language }}"}
        )

        js_job = jobs["analyze-templates-js"]
        assert isinstance(js_job, dict)
        self.assertEqual(js_job.get("name"), "Analyze (javascript-typescript)")
        self.assertEqual(js_job.get("needs"), "detect-changes")
        self.assertEqual(
            js_job.get("if"),
            "${{ needs.detect-changes.result == 'success' && "
            "needs.detect-changes.outputs.javascript_typescript == 'true' }}",
        )

        rust_job = jobs["analyze-templates-rust"]
        assert isinstance(rust_job, dict)
        self.assertEqual(rust_job.get("name"), "Analyze (rust)")
        self.assertEqual(rust_job.get("needs"), "detect-changes")
        self.assertEqual(
            rust_job.get("if"),
            "${{ needs.detect-changes.result == 'success' && "
            "needs.detect-changes.outputs.rust == 'true' }}",
        )

    def test_security_hygiene_pins_timeouts_and_no_run_interpolations(self) -> None:
        workflow = _load_workflow()
        jobs = workflow["jobs"]
        assert isinstance(jobs, dict)

        canonical_pins = {
            "actions/checkout": EXPECTED_CHECKOUT,
            "github/codeql-action/init": EXPECTED_CODEQL_INIT,
            "github/codeql-action/analyze": EXPECTED_CODEQL_ANALYZE,
        }

        for job_id, job in jobs.items():
            assert isinstance(job, dict)
            with self.subTest(job=job_id):
                timeout = job.get("timeout-minutes")
                self.assertIs(type(timeout), int)
                self.assertGreater(timeout, 0)
                self.assertIsInstance(job.get("permissions"), dict)

                steps = job["steps"]
                assert isinstance(steps, list)
                self.assertGreaterEqual(len(steps), 2)
                self.assertFalse(any(str(s.get("uses", "")).startswith("step-security/harden-runner@") for s in steps))

                for step in steps:
                    assert isinstance(step, dict)
                    uses = step.get("uses")
                    if isinstance(uses, str):
                        self.assertRegex(uses, PINNED_USES_RE)
                        action = uses.split("@", 1)[0]
                        self.assertIn(action, canonical_pins)
                        self.assertEqual(uses, canonical_pins[action])
                        if action == "actions/checkout":
                            with_cfg = step.get("with", {})
                            assert isinstance(with_cfg, dict)
                            self.assertIs(with_cfg.get("persist-credentials"), False)
                        elif action == "github/codeql-action/init":
                            with_cfg = step.get("with", {})
                            assert isinstance(with_cfg, dict)
                            self.assertEqual(with_cfg.get("build-mode"), "none")
                    run_block = step.get("run")
                    if isinstance(run_block, str):
                        self.assertIsNone(
                            EXPRESSION_RE.search(run_block),
                            f"Unsafe template interpolation in run block of {job_id}",
                        )

    def test_detect_changes_scope_classification_in_git_repo(self) -> None:
        workflow = _load_workflow()
        script_source = _extract_scope_python(workflow)

        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir) / "repo"
            repo.mkdir()
            git_env = {
                **os.environ,
                "GIT_AUTHOR_NAME": "Test User",
                "GIT_AUTHOR_EMAIL": "test@example.com",
                "GIT_COMMITTER_NAME": "Test User",
                "GIT_COMMITTER_EMAIL": "test@example.com",
            }

            def git(*args: str) -> str:
                proc = subprocess.run(
                    ["git", *args],
                    cwd=repo,
                    env=git_env,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                return proc.stdout.strip()

            git("init", "-b", "main")
            (repo / "README.md").write_text("initial\n", encoding="utf-8")
            git("add", "README.md")
            git("commit", "-m", "initial")
            base_sha = git("rev-parse", "HEAD")

            def run_scope(
                event: str,
                *,
                base: str = "",
                head: str = "",
                push_before: str = "",
                push_after: str = "",
            ) -> dict[str, str]:
                out_file = Path(tmpdir) / "github_output.txt"
                if out_file.exists():
                    out_file.unlink()
                env = {
                    **git_env,
                    "EVENT_NAME": event,
                    "BASE_SHA": base,
                    "HEAD_SHA": head,
                    "PUSH_BEFORE": push_before,
                    "PUSH_AFTER": push_after,
                    "GITHUB_OUTPUT": str(out_file),
                }
                proc = subprocess.run(
                    [sys.executable, "-c", script_source],
                    cwd=repo,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode, 0, f"scope script failed: {proc.stderr}"
                )
                parsed: dict[str, str] = {}
                for line in out_file.read_text(encoding="utf-8").splitlines():
                    k, v = line.split("=", 1)
                    parsed[k] = v
                return parsed

            def commit_files(
                files: list[str], label: str, *, from_rev: str | None = None
            ) -> str:
                if from_rev is not None:
                    git("checkout", "-f", from_rev)
                    git("clean", "-fd")
                for rel in files:
                    target = repo / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(f"change {label}\n", encoding="utf-8")
                git("add", "-A")
                git("commit", "-m", label)
                return git("rev-parse", "HEAD")

            change_cases = [
                (
                    "docs-only",
                    ["README.md", "docs/guide.md"],
                    {
                        "actions": "false",
                        "python": "false",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "workflow-only",
                    [".github/workflows/docs-ci.yml"],
                    {
                        "actions": "true",
                        "python": "false",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "action-only",
                    [".github/actions/check/action.yml"],
                    {
                        "actions": "true",
                        "python": "false",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "codeql-self-edit",
                    [".github/workflows/codeql.yml"],
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "python-file",
                    ["tools/helper.py"],
                    {
                        "actions": "false",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "pyproject-and-requirements",
                    ["pyproject.toml", "requirements-dev.txt"],
                    {
                        "actions": "false",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "scripts-dir",
                    ["scripts/run.sh"],
                    {
                        "actions": "false",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "tests-dir",
                    ["tests/fixture.json"],
                    {
                        "actions": "false",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                ),
                (
                    "js-ts-template",
                    ["templates/node/index.ts", "templates/node/package-lock.json"],
                    {
                        "actions": "false",
                        "python": "false",
                        "javascript_typescript": "true",
                        "rust": "false",
                    },
                ),
                (
                    "rust-template",
                    ["templates/rust/src/main.rs", "templates/rust/Cargo.toml"],
                    {
                        "actions": "false",
                        "python": "false",
                        "javascript_typescript": "false",
                        "rust": "true",
                    },
                ),
            ]

            for label, files, expected in change_cases:
                head_sha = commit_files(files, label, from_rev=base_sha)
                for event in ("pull_request", "merge_group"):
                    with self.subTest(case=label, event=event):
                        self.assertEqual(
                            run_scope(event, base=base_sha, head=head_sha),
                            expected,
                        )

            for event in ("pull_request", "merge_group"):
                for base, head in (("0" * 40, "1" * 40), ("", base_sha), (base_sha, "")):
                    with self.subTest(case="unavailable-range-fail-closed", event=event, base=base, head=head):
                        self.assertEqual(
                            run_scope(event, base=base, head=head),
                            {
                                "actions": "true",
                                "python": "true",
                                "javascript_typescript": "false",
                                "rust": "false",
                            },
                        )

            with self.subTest(case="merge-group-includes-earlier-queued-change"):
                queued_python = commit_files(
                    ["tools/queued.py"], "queue-python", from_rev=base_sha
                )
                group_head = commit_files(
                    ["docs/queued.md"], "queue-docs", from_rev=queued_python
                )
                self.assertEqual(
                    run_scope("merge_group", base=base_sha, head=group_head),
                    {
                        "actions": "false",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                )

            with self.subTest(case="push-docs-only"):
                after_sha = commit_files(["docs/notes.md"], "push-docs", from_rev=base_sha)
                self.assertEqual(
                    run_scope("push", push_before=base_sha, push_after=after_sha),
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "false",
                    },
                )

            with self.subTest(case="push-rust-change"):
                after_sha = commit_files(
                    ["templates/rust/Cargo.lock"], "push-rust", from_rev=base_sha
                )
                self.assertEqual(
                    run_scope("push", push_before=base_sha, push_after=after_sha),
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "false",
                        "rust": "true",
                    },
                )

            with self.subTest(case="push-multi-commit-js-then-readme"):
                commit1 = commit_files(
                    ["templates/node/app.js"], "push-multi-1-js", from_rev=base_sha
                )
                commit2 = commit_files(
                    ["README.md"], "push-multi-2-readme", from_rev=commit1
                )
                self.assertEqual(
                    run_scope("push", push_before=base_sha, push_after=commit2),
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "true",
                        "rust": "false",
                    },
                )

            with self.subTest(case="push-missing-before-fails-closed"):
                after_sha = commit_files(["docs/only.md"], "push-no-before", from_rev=base_sha)
                self.assertEqual(
                    run_scope("push", push_before="", push_after=after_sha),
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "true",
                        "rust": "true",
                    },
                )

            with self.subTest(case="push-all-zero-before-fails-closed"):
                after_sha = commit_files(["docs/zero.md"], "push-zero-before", from_rev=base_sha)
                self.assertEqual(
                    run_scope("push", push_before="0" * 40, push_after=after_sha),
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "true",
                        "rust": "true",
                    },
                )

            with self.subTest(case="push-unresolvable-before-fails-closed"):
                after_sha = commit_files(["docs/badref.md"], "push-bad-before", from_rev=base_sha)
                self.assertEqual(
                    run_scope("push", push_before="f" * 40, push_after=after_sha),
                    {
                        "actions": "true",
                        "python": "true",
                        "javascript_typescript": "true",
                        "rust": "true",
                    },
                )

            for full_event in ("schedule", "workflow_dispatch"):
                with self.subTest(case=full_event):
                    self.assertEqual(
                        run_scope(full_event),
                        {
                            "actions": "true",
                            "python": "true",
                            "javascript_typescript": "true",
                            "rust": "true",
                        },
                    )


if __name__ == "__main__":
    unittest.main()
