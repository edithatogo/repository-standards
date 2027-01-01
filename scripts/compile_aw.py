#!/usr/bin/env python3
"""Compile OneRose328/awesome-agentic-workflows templates to mini-swe-agent configs and workflows.

Reuses repository-standards' existing local LLM action (.github/actions/setup-local-llm),
pinned model manifest (managed-files/manifest.json), base agent config (config/mini_swe_agent.yaml),
and guarded runtime (scripts/local_agent_maintenance.py) without modifying SHA-pinned files.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import re
from typing import Any

import yaml

from maintenance_pr_canary import (
    ACTION as PINNED_CREATE_PULL_REQUEST,
    BRANCH as CANARY_BRANCH,
    COMMIT_MESSAGE as CANARY_COMMIT_MESSAGE,
    DOC_PATH as CANARY_DOC_PATH,
)


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "managed-files" / "manifest.json"
BASE_CONFIG_PATH = ROOT / "config" / "mini_swe_agent.yaml"

UPSTREAM_REPO = "OneRose328/awesome-agentic-workflows"
UPSTREAM_PINNED_REF = "00f7e9d076c6b157fc0ffba75f95696094f32a2d"

PINNED_CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
PINNED_SETUP_PYTHON = "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
PINNED_UPLOAD_ARTIFACT = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"

PROMPT_CHAR_LIMIT = 6000
MAX_SAFE_LABEL_COUNT = 5

ACCURATE_SLUGS = frozenset({
    "error-handling-reviewer",
    "breaking-change-detector",
    "api-consistency-checker",
    "architecture-reviewer",
    "complexity-analyzer",
    "performance-analyzer",
    "tech-debt-identifier",
    "code-review-assistant",
    "merge-conflict-helper",
    "accessibility-checker",
    "secret-leak-detector",
    "release-notes-generator",
    "migration-guide-generator",
    "ci-failure-fixer",
})

EXTRA_SAFE_OUTPUTS_BY_SLUG: dict[str, dict[str, Any]] = {
    "duplicate-detector": {"add-labels": {"max": 1}},
    "security-review-requester": {"add-labels": {"max": 2}},
}

REPO_RELEASE_SLUGS = frozenset({
    "migration-guide-generator",
    "release-checklist",
    "release-notes-generator",
})

REPO_WEEKLY_SCHEDULE_CRONS: dict[str, str] = {
    "cve-tracker": "13 7 * * 2",
    "dependency-update-summary": "29 7 * * 3",
    "dependency-vulnerability-alert": "43 7 * * 4",
    "setup-validator": "11 8 * * 5",
}

REPO_HISTORY_SLUGS = REPO_RELEASE_SLUGS | frozenset({
    "dependency-update-summary",
    "dependency-vulnerability-alert",
})

LABEL_GUARD_RE = re.compile(r"github\.event\.label\.name\s*==\s*'(agent:[a-z0-9-]+)'")

FORBIDDEN_PROMPT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("gh-aw directive", re.compile(r"\bgh[- ]aw\b", re.IGNORECASE)),
    ("safe-outputs directive", re.compile(r"\bsafe[- ]outputs?\b", re.IGNORECASE)),
    ("cloud API key env var", re.compile(r"\b(?:OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|OPENROUTER_API_KEY)\b")),
    ("cloud API URL", re.compile(r"https?://(?:api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com|openrouter\.ai)\b", re.IGNORECASE)),
)

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", re.DOTALL)
TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)

REPORT_SYSTEM_TEMPLATE = """You are an autonomous repository analysis agent running in a headless CI runner.
You have ONE tool: executing bash commands inside a `bash` code block.

STRICT EXECUTION RULES:
1. Output ONLY a single ```bash ... ``` block per turn. Do NOT write explanations, plans, or prose outside the code block.
2. You have a strict budget of {{ max_steps }} turns. Gather context quickly using targeted `rg`, `sed -n`, `jq`, or `head`/`tail` commands rather than dumping entire files.
3. Inspect `$RUNNER_TEMP/context.json` (which includes `agents_md`, `skills_index`, and PR/issue comments if available) plus `$RUNNER_TEMP/pr.diff` if present. Load a full `SKILL.md` only when relevant.
4. For verbose command output (>8k chars), write it to `$RUNNER_TEMP/tool_outputs/step.log` (`mkdir -p "$RUNNER_TEMP/tool_outputs"`) and inspect slices with `rg`/`sed -n`.
5. Do NOT modify tracked repository files. Do NOT call `gh`, `git push`, or external network endpoints.
6. Write your concise final Markdown report to `$RUNNER_TEMP/agent_report.md`{labels_rule}.
7. Once `$RUNNER_TEMP/agent_report.md` is written and non-empty, run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` as the sole command inside your final bash block.
"""

EDIT_SYSTEM_TEMPLATE = """You are an autonomous software maintenance agent running in a headless CI runner.
You have ONE tool: executing bash commands inside a `bash` code block.

STRICT EXECUTION RULES:
1. Output ONLY a single ```bash ... ``` block per turn. Do NOT write explanations, plans, or prose outside the code block.
2. You have a strict budget of {{ max_steps }} turns. Gather context quickly using targeted `rg`, `sed -n`, or `git diff` commands rather than dumping entire files.
3. Inspect `$RUNNER_TEMP/context.json` (which includes `agents_md`, `skills_index`, and PR/issue comments if available) before editing. Load a full `SKILL.md` only when relevant.
4. For verbose command output (>8k chars), write it to `$RUNNER_TEMP/tool_outputs/step.log` (`mkdir -p "$RUNNER_TEMP/tool_outputs"`) and inspect slices with `rg`/`sed -n`.
5. Make minimal, surgical edits using Python one-liners or `git apply`—never rewrite whole files unless they are under 50 lines.
6. Do NOT call `gh`, `git push`, or external network endpoints.
7. Run the relevant local validation command immediately after editing, then write a concise PR summary to `$RUNNER_TEMP/agent_report.md`.
8. Once validation passes and `$RUNNER_TEMP/agent_report.md` is written, run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` as the sole command inside your final bash block.
"""

OBSERVATION_TEMPLATE_WITH_ERROR_HOOK = """{% if output.exception_info -%}
<exception>{{ output.exception_info }}</exception>
{% endif -%}
<returncode>{{ output.returncode }}</returncode>
{% if output.returncode != 0 -%}
<hint>Command failed (rc={{ output.returncode }}). Diagnose the error concisely and adjust; do not repeat the identical failing command.</hint>
{% endif -%}
{% if output.output | length < 8000 -%}
<output>
{{ output.output -}}
</output>
{%- else -%}
<warning>Output truncated to fit the 16k CPU context window. Re-run redirecting verbose output to $RUNNER_TEMP/tool_outputs/step.log and inspect with rg/sed.</warning>
<output_head>
{{ output.output[:4000] }}
</output_head>
<elided_chars>{{ output.output | length - 8000 }}</elided_chars>
<output_tail>
{{ output.output[-4000:] }}
</output_tail>
{%- endif -%}
"""


class _LiteralStr(str):
    """YAML literal block scalar marker for readable multi-line prompts and scripts."""


class _Dumper(yaml.SafeDumper):
    pass


def _represent_literal_str(dumper: yaml.SafeDumper, data: _LiteralStr) -> yaml.ScalarNode:
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")


_Dumper.add_representer(_LiteralStr, _represent_literal_str)


def _dump_yaml(data: dict[str, Any]) -> str:
    return yaml.dump(
        data,
        Dumper=_Dumper,
        sort_keys=False,
        allow_unicode=False,
        width=120,
    )


def _dump_workflow_yaml(data: dict[str, Any]) -> str:
    raw = _dump_yaml(data)
    raw = raw.replace(
        f"uses: {PINNED_CHECKOUT}\n",
        f"uses: {PINNED_CHECKOUT} # v7.0.1\n",
    )
    raw = raw.replace(
        f"uses: {PINNED_SETUP_PYTHON}\n",
        f"uses: {PINNED_SETUP_PYTHON} # v7.1.0\n",
    )
    raw = raw.replace(f"uses: {PINNED_CREATE_PULL_REQUEST}\n", f"uses: {PINNED_CREATE_PULL_REQUEST} # v8.1.6\n")
    raw = raw.replace(f"uses: {PINNED_UPLOAD_ARTIFACT}\n", f"uses: {PINNED_UPLOAD_ARTIFACT} # v7.0.2\n")
    return raw


def load_manifest_tiers(manifest_path: Path = MANIFEST_PATH) -> dict[str, dict[str, Any]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tiers = manifest.get("local_agentic_maintenance", {}).get("tiers")
    if not isinstance(tiers, dict) or not {"accurate", "fast"}.issubset(tiers.keys()):
        raise ValueError(f"Missing required accurate/fast tiers in {manifest_path}")
    return tiers


def load_base_config(base_config_path: Path = BASE_CONFIG_PATH) -> dict[str, Any]:
    data = yaml.safe_load(base_config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Base config did not parse as a mapping: {base_config_path}")
    return copy.deepcopy(data)


def parse_template(markdown: str) -> tuple[dict[str, Any], str, dict[str, str]]:
    text = markdown.lstrip("\ufeff")
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError("Template is missing leading YAML frontmatter delimited by ---")
    fm_raw, body = match.group(1), match.group(2)
    fm = yaml.safe_load(fm_raw)
    if not isinstance(fm, dict):
        raise ValueError("Template frontmatter did not parse as a YAML mapping")

    title_match = TITLE_RE.search(body)
    if not title_match:
        raise ValueError("Template body is missing a top-level '# <Title>' heading")
    title = title_match.group(1).strip()

    sections: dict[str, str] = {}
    matches = list(SECTION_RE.finditer(body))
    for idx, sec in enumerate(matches):
        name = sec.group(1).strip().lower()
        start = sec.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        sections[name] = body[start:end].strip()

    return fm, title, sections


def extract_on_block(frontmatter: dict[str, Any]) -> dict[str, Any]:
    # PyYAML parses bare YAML 1.1 `on:` keys as boolean True.
    raw = frontmatter["on"] if "on" in frontmatter else frontmatter.get(True)
    if isinstance(raw, str):
        return {raw: {}}
    if isinstance(raw, list):
        return {str(item): {} for item in raw}
    if isinstance(raw, dict):
        return raw
    return {}


def rewrite_directives(text: str, *, mode: str, has_labels: bool, max_labels: int) -> str:
    report_target = "write the finding to $RUNNER_TEMP/agent_report.md"
    if mode == "edit":
        safe_phrase = "edit the relevant files and summarize the change in $RUNNER_TEMP/agent_report.md"
    elif has_labels:
        safe_phrase = (
            f"write the report to $RUNNER_TEMP/agent_report.md and write up to {max_labels} "
            "label strings as a JSON array to $RUNNER_TEMP/agent_labels.json"
        )
    else:
        safe_phrase = report_target

    rewritten = text
    rewritten = re.sub(
        r"\b(?:use|using)\s+safe[- ]outputs?\s+to\s+leave\s+one\s+([^.\n]+)",
        lambda m: f"{report_target} (formatted as a single {m.group(1).strip()})",
        rewritten,
        flags=re.IGNORECASE,
    )
    rewritten = re.sub(
        r"\b(?:use|using)\s+safe[- ]outputs?\s+to\b",
        safe_phrase + " to",
        rewritten,
        flags=re.IGNORECASE,
    )
    rewritten = re.sub(
        r"\b(?:use|using)\s+safe[- ]outputs?\b",
        safe_phrase,
        rewritten,
        flags=re.IGNORECASE,
    )
    rewritten = re.sub(
        r"\bsafe[- ]outputs?\b",
        "local output files ($RUNNER_TEMP/agent_report.md)",
        rewritten,
        flags=re.IGNORECASE,
    )
    rewritten = re.sub(
        r"\bgh[- ]aw\b",
        "mini-swe-agent",
        rewritten,
        flags=re.IGNORECASE,
    )
    return rewritten


def validate_prompt(prompt: str) -> None:
    if len(prompt) > PROMPT_CHAR_LIMIT:
        raise ValueError(
            f"Rendered prompt exceeds CPU prompt-eval budget: {len(prompt)} > {PROMPT_CHAR_LIMIT} chars"
        )
    for label, pattern in FORBIDDEN_PROMPT_PATTERNS:
        hit = pattern.search(prompt)
        if hit:
            raise ValueError(f"Rendered prompt contains forbidden {label}: {hit.group(0)!r}")


def select_tier(slug: str, safe_outputs: dict[str, Any], override: str) -> str:
    if override in ("fast", "accurate"):
        return override
    if override != "auto":
        raise ValueError(f"Invalid tier override: {override}")
    if "create-pull-request" in safe_outputs or slug in ACCURATE_SLUGS:
        return "accurate"
    return "fast"


def detect_context_kind(on_block: dict[str, Any]) -> str:
    if "pull_request" in on_block or "pull_request_target" in on_block:
        return "pr"
    if "issues" in on_block:
        return "issue"
    return "repo"


def build_task_prompt(
    title: str,
    sections: dict[str, str],
    *,
    mode: str,
    has_labels: bool,
    max_labels: int,
    slug: str = "",
) -> str:
    parts = [f"# {title}"]
    for key, heading in (
        ("purpose", "## Purpose"),
        ("instructions", "## Instructions"),
        ("expected output", "## Expected Output"),
    ):
        content = sections.get(key, "").strip()
        if content:
            parts.append(f"{heading}\n{content}")

    if mode == "edit":
        output_contract = (
            "## Local Output Contract\n"
            "- Read `$RUNNER_TEMP/context.json` (and `$RUNNER_TEMP/pr.diff` if present) before editing.\n"
            "- Edit tracked files minimally and run the relevant local check.\n"
            "- Write a concise Markdown PR summary to `$RUNNER_TEMP/agent_report.md`.\n"
            "- Do not call `gh`, `git push`, or external network services."
        )
    else:
        label_line = (
            f"\n- If recommending labels, write a JSON array of at most {max_labels} "
            "existing label strings to `$RUNNER_TEMP/agent_labels.json`."
            if has_labels
            else ""
        )
        extra_line = ""
        if slug == "auto-assign-reviewer":
            extra_line = "\n- Write a JSON array of suggested collaborator GitHub logins to `$RUNNER_TEMP/agent_reviewers.json`."
        elif slug == "milestone-assigner":
            extra_line = "\n- Write the exact open milestone title to `$RUNNER_TEMP/agent_milestone.txt`."
        output_contract = (
            "## Local Output Contract\n"
            "- Read `$RUNNER_TEMP/context.json` (and `$RUNNER_TEMP/pr.diff` if present) plus relevant repository files.\n"
            "- Write your final concise Markdown report to `$RUNNER_TEMP/agent_report.md`."
            f"{label_line}{extra_line}\n"
            "- Do not modify tracked repository files. Do not call `gh`, `git push`, or external network services."
        )
    parts.append(output_contract)

    raw_prompt = "\n\n".join(parts)
    prompt = rewrite_directives(raw_prompt, mode=mode, has_labels=has_labels, max_labels=max_labels)
    validate_prompt(prompt)
    return prompt


def _safe_label_limit(safe_outputs: dict[str, Any]) -> int:
    cfg = safe_outputs.get("add-labels")
    if isinstance(cfg, dict) and isinstance(cfg.get("max"), int) and cfg["max"] > 0:
        return min(cfg["max"], MAX_SAFE_LABEL_COUNT)
    return 3


def build_agent_config(
    *,
    slug: str,
    title: str,
    tier: str,
    tier_spec: dict[str, Any],
    base_config: dict[str, Any],
    safe_outputs: dict[str, Any],
    task_prompt: str,
    source_path: str,
) -> dict[str, Any]:
    mode = "edit" if "create-pull-request" in safe_outputs else "report"
    has_labels = "add-labels" in safe_outputs
    max_labels = _safe_label_limit(safe_outputs)

    cfg = copy.deepcopy(base_config)
    agent = dict(cfg.get("agent") or {})
    labels_rule = (
        f" (and, if applicable, up to {max_labels} labels as a JSON array to `$RUNNER_TEMP/agent_labels.json`)"
        if has_labels
        else ""
    )
    sys_tmpl = (
        EDIT_SYSTEM_TEMPLATE
        if mode == "edit"
        else REPORT_SYSTEM_TEMPLATE.format(labels_rule=labels_rule)
    )
    agent["system_template"] = _LiteralStr(sys_tmpl.strip() + "\n")
    agent["instance_template"] = _LiteralStr(str(agent.get("instance_template", "")).strip() + "\n")
    agent["step_limit"] = int(tier_spec["max_steps"])
    agent["mode"] = "yolo"
    agent["confirm_exit"] = False
    cfg["agent"] = agent

    model = dict(cfg.get("model") or {})
    model["model_name"] = f"openai/{tier_spec['model_alias']}"
    model["observation_template"] = _LiteralStr(OBSERVATION_TEMPLATE_WITH_ERROR_HOOK.strip() + "\n")
    if "format_error_template" in model:
        model["format_error_template"] = _LiteralStr(str(model["format_error_template"]).strip() + "\n")
    cfg["model"] = model

    cfg["aw_template"] = {
        "name": slug,
        "title": title,
        "tier": tier,
        "mode": mode,
        "safe_outputs": list(safe_outputs.keys()),
        "upstream_source": f"{UPSTREAM_REPO}@{UPSTREAM_PINNED_REF}:{source_path}",
        "task_prompt": _LiteralStr(task_prompt.strip() + "\n"),
    }
    return cfg


def _build_permissions(safe_outputs: dict[str, Any], *, needs_actions_read: bool = False) -> dict[str, str]:
    perms: dict[str, str] = {"contents": "read"}
    if "create-pull-request" in safe_outputs:
        perms["contents"] = "write"
        perms["pull-requests"] = "write"
    elif "add-comment" in safe_outputs or "add-labels" in safe_outputs:
        perms["pull-requests"] = "write"
        perms["issues"] = "write"
    if "create-issue" in safe_outputs or "update-issue" in safe_outputs:
        perms["issues"] = "write"
    if needs_actions_read:
        perms["actions"] = "read"
    return perms


def _repo_accepts_pr_target(context_kind: str, safe_outputs: dict[str, Any]) -> bool:
    return (
        context_kind == "repo"
        and "add-comment" in safe_outputs
        and "create-issue" not in safe_outputs
        and "create-pull-request" not in safe_outputs
    )


def _build_triggers(
    on_block: dict[str, Any],
    *,
    slug: str,
    context_kind: str,
    safe_outputs: dict[str, Any],
    trigger_mode: str,
) -> dict[str, Any]:
    inputs: dict[str, Any] = {}
    if context_kind == "pr" or _repo_accepts_pr_target(context_kind, safe_outputs):
        inputs["pr_number"] = {
            "description": "Pull request number to analyze (optional for manual or live runs)",
            "required": False,
            "type": "string",
            "default": "",
        }
    elif context_kind == "issue":
        inputs["issue_number"] = {
            "description": "Issue number to analyze (optional for manual or live runs)",
            "required": False,
            "type": "string",
            "default": "",
        }
    inputs["dry_run"] = {
        "description": "Preview only: write step summary without posting comments, labels, issues, or PRs",
        "required": False,
        "type": "boolean",
        "default": False,
    }
    if "create-pull-request" in safe_outputs and slug != "merge-conflict-helper":
        inputs["sign_commits"] = {
            "description": "Create candidate PR commits via signed GraphQL createCommitOnBranch API",
            "required": False,
            "type": "boolean",
            "default": False,
        }
    if slug == "setup-validator" and "create-pull-request" in safe_outputs:
        inputs["sign_commits"]["description"] = "Create verified bot-signed commits with the selected publisher"
        inputs["publisher_canary"] = {
            "description": "LIB02 manual publisher fixture: empty for normal agent, v1 or v2 for the bounded canary",
            "required": False,
            "type": "string",
            "default": "",
        }

    triggers: dict[str, Any] = {
        "workflow_dispatch": {"inputs": copy.deepcopy(inputs)},
        "workflow_call": {"inputs": copy.deepcopy(inputs)},
    }
    if trigger_mode == "live":
        if slug == "documentation-checker":
            triggers["pull_request"] = {
                "types": ["ready_for_review", "labeled"],
                "paths": ["docs/**", "README.md", "scripts/**"],
            }
        elif context_kind == "pr":
            triggers["pull_request"] = {"types": ["labeled"]}
        elif slug == "auto-triage":
            triggers["issues"] = {"types": ["opened"]}
        elif context_kind == "issue":
            triggers["issues"] = {"types": ["labeled"]}
        elif context_kind == "repo":
            if slug in REPO_RELEASE_SLUGS:
                triggers["release"] = {"types": ["published"]}
            elif slug in REPO_WEEKLY_SCHEDULE_CRONS:
                triggers["schedule"] = [{"cron": REPO_WEEKLY_SCHEDULE_CRONS[slug]}]
            elif _repo_accepts_pr_target(context_kind, safe_outputs):
                triggers["pull_request"] = {"types": ["labeled"]}
    elif trigger_mode == "upstream":
        for event_name in ("pull_request", "issues", "schedule"):
            if event_name in on_block:
                triggers[event_name] = copy.deepcopy(on_block[event_name])
    return triggers


def _build_job_if(
    *,
    slug: str,
    context_kind: str,
    safe_outputs: dict[str, Any],
    trigger_mode: str,
) -> str:
    base = "github.repository_owner == 'edithatogo' && github.event.repository.private == false"
    if trigger_mode == "live":
        if slug == "documentation-checker":
            return (
                f"{base} && (github.event_name != 'pull_request' || "
                "(github.event.pull_request.head.repo.fork == false && "
                f"(github.event.action == 'ready_for_review' || github.event.label.name == 'agent:{slug}')))"
            )
        if slug == "merge-conflict-helper":
            return (
                f"{base} && (github.event_name != 'pull_request' || "
                "(github.event.pull_request.head.repo.fork == false && "
                "(github.event.label.name == 'agent:merge-conflict-helper' || "
                "github.event.label.name == 'agent:resolve-conflicts')))"
            )
        if context_kind == "pr" or _repo_accepts_pr_target(context_kind, safe_outputs):
            return (
                f"{base} && (github.event_name != 'pull_request' || "
                "(github.event.pull_request.head.repo.fork == false && "
                f"github.event.label.name == 'agent:{slug}'))"
            )
        if slug == "auto-triage":
            return base
        if context_kind == "issue":
            return f"{base} && (github.event_name != 'issues' || github.event.label.name == 'agent:{slug}')"
        return base
    return (
        f"{base} && (github.event_name != 'pull_request' || "
        "github.event.pull_request.head.repo.fork == false)"
    )


def _build_precheck_script(
    *,
    config_rel: str,
    context_kind: str,
    conflict_resolver: bool = False,
    accept_pr_target: bool = False,
    include_failed_checks: bool = False,
    slug: str = "",
) -> str:
    lines = [
        "set -euo pipefail",
        'mkdir -p "$RUNNER_TEMP_DIR/tool_outputs"',
        'VENV_PY="$RUNNER_TEMP_DIR/mswea-venv/bin/python"',
        '"$VENV_PY" - "$CONFIG_PATH" "$TASK_FILE" "$RUNNER_TEMP_DIR/context.json" <<\'PY\'',
        "from pathlib import Path",
        "import json, os, re, sys, yaml",
        "cfg = yaml.safe_load(Path(sys.argv[1]).read_text(encoding='utf-8'))",
        "prompt = str(cfg['aw_template']['task_prompt']).strip()",
        "Path(sys.argv[2]).write_text(prompt + '\\n', encoding='utf-8')",
        "agents_path = Path('AGENTS.md')",
        "agents_md = agents_path.read_text(encoding='utf-8')[:3000] if agents_path.is_file() else ''",
        "skills_index = []",
        "for skill_file in sorted(Path('.agents/skills').glob('*/SKILL.md')):",
        "    raw = skill_file.read_text(encoding='utf-8', errors='replace')",
        "    m = re.match(r'\\A---\\r?\\n(.*?)\\r?\\n---', raw, re.DOTALL)",
        "    if not m:",
        "        continue",
        "    fm = yaml.safe_load(m.group(1)) or {}",
        "    if isinstance(fm, dict) and fm.get('name'):",
        "        skills_index.append({",
        "            'name': str(fm.get('name', '')),",
        "            'description': str(fm.get('description', '')).strip()[:200],",
        "            'path': str(skill_file),",
        "        })",
        "ctx = {",
        "    'repository': os.environ.get('REPO_NAME', ''),",
        "    'event_name': os.environ.get('EVENT_NAME', ''),",
        "    'pr_number': os.environ.get('PR_NUMBER', '').strip(),",
        "    'issue_number': os.environ.get('ISSUE_NUMBER', '').strip(),",
        "    'agents_md': agents_md,",
        "    'skills_index': skills_index,",
        "    'preceding_deterministic_workflow': (json.loads(Path('config/workflow-pairing-registry.json').read_text(encoding='utf-8')).get('agent_to_deterministic', {}).get('agent-" + slug + ".yml', '') if Path('config/workflow-pairing-registry.json').is_file() else ''),",
        "}",
        "Path(sys.argv[3]).write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
        "PY",
        'rm -f "$RUNNER_TEMP_DIR/agent_report.md" "$RUNNER_TEMP_DIR/agent_labels.json" "$RUNNER_TEMP_DIR/pr.diff"',
    ]
    if conflict_resolver:
        lines.extend([
            'HAS_CONFLICTS="false"',
            'BASE_REF=""',
            'HEAD_REF=""',
            'if [[ "$PR_NUMBER" =~ ^[0-9]+$ ]]; then',
            '  gh pr view "$PR_NUMBER" -R "$REPO_NAME" --json number,title,body,author,baseRefName,headRefName,files,labels,comments,reviews > "$RUNNER_TEMP_DIR/pr.json"',
            '  BASE_REF="$("$VENV_PY" -c \'import json,sys; print(json.load(open(sys.argv[1]))["baseRefName"])\' "$RUNNER_TEMP_DIR/pr.json")"',
            '  HEAD_REF="$("$VENV_PY" -c \'import json,sys; print(json.load(open(sys.argv[1]))["headRefName"])\' "$RUNNER_TEMP_DIR/pr.json")"',
            '  git fetch origin "$BASE_REF" "$HEAD_REF"',
            '  git checkout --detach "origin/${HEAD_REF}"',
            '  git merge --no-commit --no-ff "origin/${BASE_REF}" || true',
            '  CONFLICT_FILES="$(git diff --name-only --diff-filter=U)"',
            '  if [[ -n "$CONFLICT_FILES" ]]; then',
            '    HAS_CONFLICTS="true"',
            '  fi',
            '  python3 - "$RUNNER_TEMP_DIR/context.json" "$RUNNER_TEMP_DIR/pr.json" "$CONFLICT_FILES" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "ctx_path = Path(sys.argv[1])",
            "ctx = json.loads(ctx_path.read_text(encoding='utf-8'))",
            "pr = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))",
            "pr['comments'] = (pr.get('comments') or [])[-15:]",
            "pr['reviews'] = (pr.get('reviews') or [])[-10:]",
            "ctx['pull_request'] = pr",
            "ctx['conflicted_files'] = [line for line in sys.argv[3].splitlines() if line.strip()]",
            "ctx_path.write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
            "PY",
            '  rm -f "$RUNNER_TEMP_DIR/pr.json"',
            'fi',
            'printf "has_conflicts=%s\\n" "$HAS_CONFLICTS" >> "$GITHUB_OUTPUT"',
            'printf "base_ref=%s\\n" "$BASE_REF" >> "$GITHUB_OUTPUT"',
            'printf "head_ref=%s\\n" "$HEAD_REF" >> "$GITHUB_OUTPUT"',
            'printf "needs_agent=%s\\n" "$HAS_CONFLICTS" >> "$GITHUB_OUTPUT"',
        ])
    elif context_kind == "pr" or accept_pr_target:
        lines.extend([
            'if [[ "$PR_NUMBER" =~ ^[0-9]+$ ]]; then',
            '  gh pr view "$PR_NUMBER" -R "$REPO_NAME" --json number,title,body,author,baseRefName,headRefName,files,labels,comments,reviews > "$RUNNER_TEMP_DIR/pr.json"',
            '  gh pr diff "$PR_NUMBER" -R "$REPO_NAME" > "$RUNNER_TEMP_DIR/pr.diff"',
            '  python3 - "$RUNNER_TEMP_DIR/context.json" "$RUNNER_TEMP_DIR/pr.json" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "ctx_path = Path(sys.argv[1])",
            "ctx = json.loads(ctx_path.read_text(encoding='utf-8'))",
            "pr = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))",
            "pr['comments'] = (pr.get('comments') or [])[-15:]",
            "pr['reviews'] = (pr.get('reviews') or [])[-10:]",
            "ctx['pull_request'] = pr",
            "ctx_path.write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
            "PY",
            '  rm -f "$RUNNER_TEMP_DIR/pr.json"',
            'fi',
        ])
        if include_failed_checks:
            lines.extend([
                'if [[ "$PR_NUMBER" =~ ^[0-9]+$ ]]; then',
                '  gh pr checks "$PR_NUMBER" -R "$REPO_NAME" --json name,state,link > "$RUNNER_TEMP_DIR/pr_checks.json" || echo "[]" > "$RUNNER_TEMP_DIR/pr_checks.json"',
                '  python3 - "$RUNNER_TEMP_DIR/context.json" "$RUNNER_TEMP_DIR/pr_checks.json" <<\'PY\'',
                "import json, sys",
                "from pathlib import Path",
                "ctx_path = Path(sys.argv[1])",
                "ctx = json.loads(ctx_path.read_text(encoding='utf-8'))",
                "checks = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))",
                "ctx['failed_checks'] = [c for c in checks if isinstance(c, dict) and str(c.get('state', '')).upper() in ('FAILURE', 'FAIL', 'ERROR', 'TIMED_OUT')][:15]",
                "ctx_path.write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
                "PY",
                '  rm -f "$RUNNER_TEMP_DIR/pr_checks.json"',
                'fi',
            ])
    elif slug in ("cve-tracker", "dependency-vulnerability-alert", "dependency-update-summary"):
        lines.extend([
            'gh api "repos/${REPO_NAME}/dependabot/alerts?state=open&per_page=15" --jq "[.[] | {number, state, package: .dependency.package.name, severity: .security_advisory.severity, ghsa: .security_advisory.ghsa_id, summary: .security_advisory.summary}]" > "$RUNNER_TEMP_DIR/dep_alerts.json" 2>/dev/null || echo "[]" > "$RUNNER_TEMP_DIR/dep_alerts.json"',
            'gh api "repos/${REPO_NAME}/code-scanning/alerts?state=open&per_page=15" --jq "[.[] | {number, rule: .rule.id, severity: .rule.security_severity_level, path: .most_recent_instance.location.path}]" > "$RUNNER_TEMP_DIR/cs_alerts.json" 2>/dev/null || echo "[]" > "$RUNNER_TEMP_DIR/cs_alerts.json"',
            'python3 - "$RUNNER_TEMP_DIR/context.json" "$RUNNER_TEMP_DIR/dep_alerts.json" "$RUNNER_TEMP_DIR/cs_alerts.json" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "ctx_path = Path(sys.argv[1])",
            "ctx = json.loads(ctx_path.read_text(encoding='utf-8'))",
            "dep = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')) if Path(sys.argv[2]).is_file() else []",
            "cs = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8')) if Path(sys.argv[3]).is_file() else []",
            "manifests = sorted({str(p) for pat in ('pyproject.toml', 'package.json', 'Cargo.toml', '**/requirements*.txt') for p in Path('.').glob(pat) if '.git' not in p.parts})[:30]",
            "ctx['deterministic_scan'] = {'dependabot_alerts': dep, 'code_scanning_alerts': cs, 'manifests': manifests}",
            "ctx_path.write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
            "PY",
            'rm -f "$RUNNER_TEMP_DIR/dep_alerts.json" "$RUNNER_TEMP_DIR/cs_alerts.json"',
        ])
    elif slug == "setup-validator":
        lines.extend([
            'python3 - "$RUNNER_TEMP_DIR/context.json" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "ctx_path = Path(sys.argv[1])",
            "ctx = json.loads(ctx_path.read_text(encoding='utf-8'))",
            "readme = Path('README.md')",
            "top_files = sorted(p.name for p in Path('.').iterdir() if p.name != '.git')[:40]",
            "tooling = sorted(str(p) for p in Path('tooling').glob('*') if p.is_file())[:25] if Path('tooling').is_dir() else []",
            "ctx['deterministic_scan'] = {'top_level': top_files, 'tooling_files': tooling, 'has_pyproject': Path('pyproject.toml').is_file(), 'readme_head': readme.read_text(encoding='utf-8').splitlines()[:120] if readme.is_file() else []}",
            "ctx_path.write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
            "PY",
        ])
        lines.extend([
            'python3 - "$RUNNER_TEMP_DIR/context.json" "$TASK_FILE" <<\'PY\'',
            'import json, sys',
            'from pathlib import Path',
            "ctx = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))",
            "scan = ctx.get('deterministic_scan')",
            'if scan:',
            '    summary = json.dumps(scan, indent=2)[:1800]',
            '    tf = Path(sys.argv[2])',
            "    tf.write_text(tf.read_text(encoding='utf-8').rstrip() + '\\n\\n## Pre-hydrated deterministic_scan\\n```json\\n' + summary + '\\n```\\n', encoding='utf-8')",
            'PY',
        ])
    elif context_kind == "issue":
        lines.extend([
            'if [[ "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
            '  gh issue view "$ISSUE_NUMBER" -R "$REPO_NAME" --json number,title,body,author,labels,state,comments > "$RUNNER_TEMP_DIR/issue.json"',
            '  python3 - "$RUNNER_TEMP_DIR/context.json" "$RUNNER_TEMP_DIR/issue.json" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "ctx_path = Path(sys.argv[1])",
            "ctx = json.loads(ctx_path.read_text(encoding='utf-8'))",
            "issue = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))",
            "issue['comments'] = (issue.get('comments') or [])[-15:]",
            "ctx['issue'] = issue",
            "ctx_path.write_text(json.dumps(ctx, indent=2) + '\\n', encoding='utf-8')",
            "PY",
            '  rm -f "$RUNNER_TEMP_DIR/issue.json"',
            'fi',
        ])
    if not conflict_resolver:
        gate_lines: list[str] = []
        if include_failed_checks:
            gate_lines.extend([
                '  if ! python3 -c "import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get(\'failed_checks\') else 1)" "$RUNNER_TEMP_DIR/context.json"; then',
                '    NEEDS_AGENT="false"',
                '  fi',
            ])
        elif context_kind == "pr" or accept_pr_target:
            gate_lines.extend([
                '  if [[ ! -s "$RUNNER_TEMP_DIR/pr.diff" ]]; then',
                '    NEEDS_AGENT="false"',
                '  fi',
            ])
        elif context_kind == "issue":
            gate_lines.extend([
                '  if [[ ! "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
                '    NEEDS_AGENT="false"',
                '  fi',
            ])
        lines.append('NEEDS_AGENT="true"')
        if gate_lines:
            lines.append('if [[ "$EVENT_NAME" != "workflow_dispatch" && "$EVENT_NAME" != "workflow_call" ]]; then')
            lines.extend(gate_lines)
            lines.append('fi')
        lines.append('printf "needs_agent=%s\\n" "$NEEDS_AGENT" >> "$GITHUB_OUTPUT"')
    return "\n".join(lines) + "\n"


def _build_publish_script(
    *,
    slug: str,
    title: str,
    context_kind: str,
    safe_outputs: dict[str, Any],
    conflict_resolver: bool = False,
) -> str:
    max_labels = _safe_label_limit(safe_outputs)
    lines = [
        "set -euo pipefail",
        'REPORT_FILE="$RUNNER_TEMP_DIR/agent_report.md"',
        'LABELS_FILE="$RUNNER_TEMP_DIR/agent_labels.json"',
        'if [[ -s "$REPORT_FILE" ]]; then',
        '  cat "$REPORT_FILE" >> "$GITHUB_STEP_SUMMARY"',
        'else',
        '  echo "No agent_report.md produced." >> "$GITHUB_STEP_SUMMARY"',
        '  exit 0',
        'fi',
        'if [[ "$DRY_RUN" != "false" ]]; then',
        '  echo "Dry run enabled; report written to step summary only."',
        '  exit 0',
        'fi',
        f'if [[ "$PR_NUMBER" =~ ^[0-9]+$ ]]; then THREAD_ID="agent-{slug}-pr-${{PR_NUMBER}}"; '
        f'elif [[ "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then THREAD_ID="agent-{slug}-issue-${{ISSUE_NUMBER}}"; '
        f'else THREAD_ID="agent-{slug}-repo"; fi',
        'MARKER="<!-- agent-thread:${THREAD_ID} -->"',
        'MARKER_REPORT="$RUNNER_TEMP_DIR/agent_report_marked.md"',
        '{ printf "%s\\n\\n" "$MARKER"; cat "$REPORT_FILE"; } > "$MARKER_REPORT"',
        'upsert_comment() {',
        '  local target_num="$1"',
        '  local existing_id',
        '  existing_id="$(gh api "repos/${REPO_NAME}/issues/${target_num}/comments?per_page=100" | jq -r --arg marker "$MARKER" \'[.[] | select((.body // "") | contains($marker))] | .[0].id // empty\' || true)"',
        '  if [[ -n "$existing_id" ]]; then',
        '    gh api -X PATCH "repos/${REPO_NAME}/issues/comments/${existing_id}" -F body=@"$MARKER_REPORT" >/dev/null',
        '  else',
        '    gh api -X POST "repos/${REPO_NAME}/issues/${target_num}/comments" -F body=@"$MARKER_REPORT" >/dev/null',
        '  fi',
        '}',
    ]
    if "create-issue" in safe_outputs or _repo_accepts_pr_target(context_kind, safe_outputs):
        lines.extend([
            'upsert_issue() {',
            '  local issue_title="$1"',
            '  local existing_issue',
            '  existing_issue="$(gh issue list -R "$REPO_NAME" --state open --limit 100 --json number,body | jq -r --arg marker "$MARKER" \'[.[] | select((.body // "") | contains($marker))] | .[0].number // empty\' || true)"',
            '  if [[ -n "$existing_issue" ]]; then',
            '    gh issue edit "$existing_issue" -R "$REPO_NAME" --body-file "$MARKER_REPORT" >/dev/null',
            '  else',
            '    gh issue create -R "$REPO_NAME" --title "$issue_title" --body-file "$MARKER_REPORT" >/dev/null',
            '  fi',
            '}',
        ])
    if conflict_resolver:
        lines.extend([
            'if [[ -n "$(git status --porcelain)" && "$PR_NUMBER" =~ ^[0-9]+$ && -n "$BASE_REF" ]]; then',
            '  if git grep -nE \'^(<<<<<<<|=======|>>>>>>>)\' -- .; then',
            '    echo "::error::Unresolved conflict markers remain; refusing to publish candidate PR."',
            '    exit 1',
            '  fi',
            '  "$RUNNER_TEMP_DIR/mswea-venv/bin/python" scripts/local_agent_maintenance.py check-diff --repo-dir . --config "$CONFIG_PATH"',
            '  BRANCH="agent/conflict-fix-pr-${PR_NUMBER}"',
            '  git config user.name "github-actions[bot]"',
            '  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"',
            '  gh auth setup-git',
            '  git checkout -B "$BRANCH"',
            '  git add -A',
            '  git commit -m "chore(agent): resolve merge conflicts for PR #${PR_NUMBER}"',
            '  EXISTING_PR="$(gh pr list -R "$REPO_NAME" --state open --head "$BRANCH" --json url --jq ".[0].url // empty")"',
            '  git push --force-with-lease origin "$BRANCH"',
            '  if [[ -n "$EXISTING_PR" ]]; then',
            '    CANDIDATE_URL="$EXISTING_PR"',
            '  else',
            '    CANDIDATE_URL="$(gh pr create -R "$REPO_NAME" --base "$BASE_REF" --head "$BRANCH" --title "chore(agent): resolve conflicts for PR #${PR_NUMBER}" --body-file "$MARKER_REPORT")"',
            '  fi',
            '  printf "\\n\\nCandidate conflict-resolution PR: %s\\n" "$CANDIDATE_URL" >> "$MARKER_REPORT"',
            'fi',
        ])
    elif "create-pull-request" in safe_outputs:
        lines.extend([
            'if [[ -n "$(git status --porcelain)" ]]; then',
            '  "$RUNNER_TEMP_DIR/mswea-venv/bin/python" scripts/local_agent_maintenance.py check-diff --repo-dir . --config "$CONFIG_PATH"',
            '  BRANCH="$THREAD_ID"',
            '  git config user.name "github-actions[bot]"',
            '  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"',
            '  gh auth setup-git',
            '  git checkout -B "$BRANCH"',
            '  git add -A',
            f'  git commit -m "chore(agent): {slug}"',
            '  EXISTING_PR="$(gh pr list -R "$REPO_NAME" --state open --head "$BRANCH" --json url --jq ".[0].url // empty")"',
            '  if [[ "${SIGN_COMMITS:-false}" == "true" ]]; then',
            '    REMOTE_OID="$(git ls-remote origin "refs/heads/${BRANCH}" | awk \'{print $1}\')"',
            '    if [[ -z "$REMOTE_OID" ]]; then',
            '      BASE_OID="$(git rev-parse HEAD~1)"',
            '      REPO_NODE_ID="$(gh repo view "$REPO_NAME" --json id --jq .id)"',
            '      gh api graphql -f query="mutation($o:ID!,$r:String!,$oid:GitObjectID!){createRef(input:{repositoryId:$o,name:$r,oid:$oid}){ref{id}}}" -f o="$REPO_NODE_ID" -f r="refs/heads/${BRANCH}" -f oid="$BASE_OID" >/dev/null',
            '      EXPECTED_OID="$BASE_OID"',
            '    else',
            '      EXPECTED_OID="$REMOTE_OID"',
            '    fi',
            '    ADD_JSON="$(python3 -c "import base64,json,pathlib,subprocess; files=[f for f in subprocess.check_output([\x27git\x27,\x27diff\x27,\x27--name-only\x27,\x27--diff-filter=AM\x27,\x27HEAD~1\x27,\x27HEAD\x27],text=True).splitlines() if f]; print(json.dumps([{\x27path\x27:f,\x27contents\x27:base64.b64encode(pathlib.Path(f).read_bytes()).decode()} for f in files]))")"',
            '    DEL_JSON="$(python3 -c "import json,subprocess; files=[f for f in subprocess.check_output([\x27git\x27,\x27diff\x27,\x27--name-only\x27,\x27--diff-filter=D\x27,\x27HEAD~1\x27,\x27HEAD\x27],text=True).splitlines() if f]; print(json.dumps([{\x27path\x27:f} for f in files]))")"',
            '    gh api graphql --input - <<EOF >/dev/null',
            '{"query":"mutation($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}","variables":{"input":{"branch":{"repositoryNameWithOwner":"${REPO_NAME}","branchName":"${BRANCH}"},"expectedHeadOid":"${EXPECTED_OID}","message":{"headline":"chore(agent): ' + slug + '"},"fileChanges":{"additions":${ADD_JSON},"deletions":${DEL_JSON}}}}}',
            'EOF',
            '  else',
            '    git push --force-with-lease origin "$BRANCH"',
            '  fi',
            '  if [[ -z "$EXISTING_PR" ]]; then',
            f'    gh pr create -R "$REPO_NAME" --head "$BRANCH" --title "{title}" --body-file "$MARKER_REPORT"',
            '  fi',
            'fi',
        ])
    if "add-comment" in safe_outputs:
        if context_kind == "pr":
            lines.extend([
                'if [[ "$PR_NUMBER" =~ ^[0-9]+$ ]]; then',
                '  upsert_comment "$PR_NUMBER"',
                'fi',
            ])
        elif context_kind == "issue":
            lines.extend([
                'if [[ "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
                '  upsert_comment "$ISSUE_NUMBER"',
                'fi',
            ])
        elif _repo_accepts_pr_target(context_kind, safe_outputs):
            lines.extend([
                'if [[ "$PR_NUMBER" =~ ^[0-9]+$ ]]; then',
                '  upsert_comment "$PR_NUMBER"',
                'elif [[ "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
                '  upsert_comment "$ISSUE_NUMBER"',
                'else',
                f'  upsert_issue "{title}"',
                'fi',
            ])
    elif "update-issue" in safe_outputs:
        lines.extend([
            'if [[ "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
            '  upsert_comment "$ISSUE_NUMBER"',
            'fi',
        ])
    if "add-labels" in safe_outputs:
        target_cmd = "pr" if context_kind == "pr" else "issue"
        num_var = "PR_NUMBER" if context_kind == "pr" else "ISSUE_NUMBER"
        lines.extend([
            f'if [[ -s "$LABELS_FILE" && "${num_var}" =~ ^[0-9]+$ ]]; then',
            f'  MAX_LABELS={max_labels}',
            '  EXISTING_LABELS_FILE="$RUNNER_TEMP_DIR/existing_labels.json"',
            '  gh label list -R "$REPO_NAME" --limit 200 --json name --jq \'[.[].name]\' > "$EXISTING_LABELS_FILE"',
            '  mapfile -t LABELS < <(python3 - "$MAX_LABELS" "$LABELS_FILE" "$EXISTING_LABELS_FILE" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "max_n = int(sys.argv[1])",
            "data = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))",
            "existing = set(json.loads(Path(sys.argv[3]).read_text(encoding='utf-8')))",
            "if isinstance(data, list):",
            "    emitted = []",
            "    for item in data:",
            "        if isinstance(item, str) and item.strip() in existing and item.strip() not in emitted:",
            "            emitted.append(item.strip())",
            "        if len(emitted) >= max_n:",
            "            break",
            "    for label in emitted:",
            "        print(label)",
            "PY",
            '  )',
            '  for lbl in "${LABELS[@]}"; do',
            f'    gh {target_cmd} edit "${num_var}" -R "$REPO_NAME" --add-label "$lbl"',
            '  done',
            'fi',
        ])
    if "create-issue" in safe_outputs:
        if context_kind == "issue":
            lines.extend([
                'if [[ "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
                '  upsert_comment "$ISSUE_NUMBER"',
                'else',
                f'  upsert_issue "{title}"',
                'fi',
            ])
        else:
            lines.append(f'upsert_issue "{title}"')
    if slug == "auto-assign-reviewer":
        lines.extend([
            'REV_FILE="$RUNNER_TEMP_DIR/agent_reviewers.json"',
            'if [[ -s "$REV_FILE" && "$PR_NUMBER" =~ ^[0-9]+$ ]]; then',
            '  COLLABS_FILE="$RUNNER_TEMP_DIR/collabs.json"',
            '  gh api "repos/${REPO_NAME}/collaborators?per_page=100" --jq "[.[].login]" > "$COLLABS_FILE" || echo "[]" > "$COLLABS_FILE"',
            '  mapfile -t REVIEWERS < <(python3 - "$REV_FILE" "$COLLABS_FILE" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "wanted = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))",
            "allowed = set(json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')))",
            "if isinstance(wanted, list):",
            "    for login in wanted[:3]:",
            "        if isinstance(login, str) and login.strip() in allowed:",
            "            print(login.strip())",
            "PY",
            '  )',
            '  for rev in "${REVIEWERS[@]}"; do',
            '    gh pr edit "$PR_NUMBER" -R "$REPO_NAME" --add-reviewer "$rev" || true',
            '  done',
            'fi',
        ])
    if slug == "milestone-assigner":
        lines.extend([
            'MS_FILE="$RUNNER_TEMP_DIR/agent_milestone.txt"',
            'if [[ -s "$MS_FILE" && "$ISSUE_NUMBER" =~ ^[0-9]+$ ]]; then',
            '  MS_LIST="$RUNNER_TEMP_DIR/milestones.json"',
            '  gh api "repos/${REPO_NAME}/milestones?state=open&per_page=100" --jq "[.[].title]" > "$MS_LIST" || echo "[]" > "$MS_LIST"',
            '  MS_TITLE="$(python3 - "$MS_FILE" "$MS_LIST" <<\'PY\'',
            "import json, sys",
            "from pathlib import Path",
            "wanted = Path(sys.argv[1]).read_text(encoding='utf-8').strip()",
            "allowed = set(json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')))",
            "if wanted in allowed:",
            "    print(wanted)",
            "PY",
            '  )"',
            '  if [[ -n "$MS_TITLE" ]]; then',
            '    gh issue edit "$ISSUE_NUMBER" -R "$REPO_NAME" --milestone "$MS_TITLE" || true',
            '  fi',
            'fi',
        ])
    return "\n".join(lines) + "\n"


def _build_publisher_canary_steps() -> list[dict[str, Any]]:
    selected = "inputs.publisher_canary != ''"
    publish = "success() && " + selected + " && inputs.dry_run != true && steps.canary-prepare.outputs.publish == 'true'"
    env = {
        "GH_TOKEN": "${{ github.token }}",
        "CANARY_REVISION": "${{ inputs.publisher_canary }}",
        "CANARY_RECEIPT_SHA256": "${{ steps.canary-prepare.outputs.receipt_sha256 }}",
        "SIGN_COMMITS": "${{ inputs.sign_commits == true && 'true' || 'false' }}",
    }
    steps: list[dict[str, Any]] = [
        {
            "name": "Prepare fixed publisher candidate", "id": "canary-prepare",
            "if": selected, "shell": "bash",
            "env": {key: value for key, value in env.items() if key != "CANARY_RECEIPT_SHA256"},
            "run": "python3 scripts/maintenance_pr_canary.py prepare",
        },
        {
            "name": "Test publisher admission and readback independently",
            "if": selected, "shell": "bash", "env": {"PYTHONPATH": "scripts"},
            "run": "python3 -m unittest discover -s tests -p test_maintenance_pr_canary.py -v",
        },
    ]
    for phase in ("first", "replay"):
        replay = phase == "replay"
        phase_env = dict(env)
        if replay:
            phase_env["PREVIOUS_RECEIPT_SHA256"] = "${{ steps.canary-verify-first.outputs.receipt_sha256 }}"
        steps.extend([
            {
                "name": f"Recheck source and owned branch before {phase} publication",
                "if": publish, "shell": "bash", "env": phase_env,
                "run": "python3 scripts/maintenance_pr_canary.py check" + (" --replay" if replay else ""),
            },
            {
                "name": f"Publish fixed candidate ({phase})", "id": f"canary-publish-{phase}",
                "if": publish, "uses": PINNED_CREATE_PULL_REQUEST,
                "with": {
                    "token": "${{ github.token }}", "branch": CANARY_BRANCH, "base": "main",
                    "add-paths": CANARY_DOC_PATH, "delete-branch": False, "maintainer-can-modify": False,
                    "commit-message": _LiteralStr(CANARY_COMMIT_MESSAGE + "\n"),
                    "title": "chore(maintenance): qualify the LIB02 publisher",
                    "body-path": "${{ runner.temp }}/lib02-publisher/body.md",
                    "draft": True, "sign-commits": "${{ inputs.sign_commits }}",
                },
            },
            {
                "name": f"Verify remote candidate ({phase})", "id": f"canary-verify-{phase}",
                "if": publish, "shell": "bash",
                "env": {
                    **phase_env,
                    "PUBLISHED_HEAD": "${{ steps.canary-publish-" + phase + ".outputs.pull-request-head-sha }}",
                    "PUBLISHED_PR": "${{ steps.canary-publish-" + phase + ".outputs.pull-request-number }}",
                    "PUBLISHED_OPERATION": "${{ steps.canary-publish-" + phase + ".outputs.pull-request-operation }}",
                },
                "run": "python3 scripts/maintenance_pr_canary.py verify" + (" --replay" if replay else ""),
            },
        ])
    steps.append({
        "name": "Retain publisher canary receipts", "if": "always() && " + selected,
        "uses": PINNED_UPLOAD_ARTIFACT,
        "with": {"name": "lib02-publisher-${{ github.run_id }}-${{ github.run_attempt }}",
                 "path": "${{ runner.temp }}/lib02-publisher/", "retention-days": 30,
                 "if-no-files-found": "error"},
    })
    return steps


def build_workflow(
    *,
    slug: str,
    title: str,
    tier_spec: dict[str, Any],
    on_block: dict[str, Any],
    safe_outputs: dict[str, Any],
    config_rel: str,
    trigger_mode: str,
) -> dict[str, Any]:
    context_kind = detect_context_kind(on_block)
    accept_pr_target = _repo_accepts_pr_target(context_kind, safe_outputs)
    needs_actions_read = slug == "ci-failure-fixer"
    permissions = _build_permissions(safe_outputs, needs_actions_read=needs_actions_read)
    triggers = _build_triggers(
        on_block,
        slug=slug,
        context_kind=context_kind,
        safe_outputs=safe_outputs,
        trigger_mode=trigger_mode,
    )
    job_if = _build_job_if(
        slug=slug,
        context_kind=context_kind,
        safe_outputs=safe_outputs,
        trigger_mode=trigger_mode,
    )
    fetch_depth = 0 if (context_kind == "pr" or slug in REPO_HISTORY_SLUGS) else 1
    creates_pr = "create-pull-request" in safe_outputs
    has_publisher_canary = slug == "setup-validator" and creates_pr
    if creates_pr:
        triggers["workflow_call"]["secrets"] = {"GH_PAT": {"required": False}}

    checkout_with: dict[str, Any] = {
        "persist-credentials": False,
        "fetch-depth": fetch_depth,
    }

    pr_number_expr = (
        "${{ github.event.pull_request.number || inputs.pr_number || '' }}"
        if (context_kind == "pr" or accept_pr_target)
        else ""
    )
    issue_number_expr = (
        "${{ github.event.issue.number || inputs.issue_number || '' }}"
        if context_kind == "issue"
        else ""
    )

    conflict_resolver = slug == "merge-conflict-helper" and "create-pull-request" in safe_outputs
    llm_if = "steps.prepare.outputs.needs_agent != 'false'"

    prepare_step: dict[str, Any] = {
        "name": "Prepare context and task prompt",
        "id": "prepare",
        "shell": "bash",
        "env": {
            "GH_TOKEN": "${{ github.token }}",
            "REPO_NAME": "${{ github.repository }}",
            "EVENT_NAME": "${{ github.event_name }}",
            "CONFIG_PATH": config_rel,
            "TASK_FILE": "${{ runner.temp }}/agent-task.txt",
            "RUNNER_TEMP_DIR": "${{ runner.temp }}",
            "PR_NUMBER": pr_number_expr,
            "ISSUE_NUMBER": issue_number_expr,
        },
        "run": _LiteralStr(
            _build_precheck_script(
                config_rel=config_rel,
                context_kind=context_kind,
                conflict_resolver=conflict_resolver,
                accept_pr_target=accept_pr_target,
                include_failed_checks=(slug == "ci-failure-fixer"),
                slug=slug,
            )
        ),
    }

    install_venv_step: dict[str, Any] = {
        "name": "Install pinned local-agent venv",
        "shell": "bash",
        "env": {"RUNNER_TEMP_DIR": "${{ runner.temp }}"},
        "run": _LiteralStr(
            "\n".join([
                "set -euo pipefail",
                'VENV_DIR="${RUNNER_TEMP_DIR}/mswea-venv"',
                'python3 -I -m venv "$VENV_DIR"',
                '"$VENV_DIR/bin/python" -m pip install --disable-pip-version-check --no-input \\',
                "  --only-binary=:all: --require-hashes -r tooling/local-agent/requirements.txt",
                '"$VENV_DIR/bin/python" -m pip check',
            ]) + "\n"
        ),
    }

    local_llm_step: dict[str, Any] = {
        "name": "Start local llama-server (MTP)",
        "id": "local-llm",
        "uses": "./.github/actions/setup-local-llm",
        "with": {
            "model_repo": str(tier_spec["model_repo"]),
            "model_file": str(tier_spec["model_file"]),
            "model_alias": str(tier_spec["model_alias"]),
        },
    }
    run_agent_step: dict[str, Any] = {
        "name": "Run bounded mini-swe-agent loop",
        "id": "run-agent",
        "shell": "bash",
        "env": {
            "LITELLM_LOCAL_MODEL_COST_MAP": "True",
            "ENDPOINT": "${{ steps.local-llm.outputs.endpoint }}",
            "MODEL_ALIAS": str(tier_spec["model_alias"]),
            "MAX_STEPS": str(tier_spec["max_steps"]),
            "REPO_NAME": "${{ github.repository }}",
            "CONFIG_PATH": config_rel,
            "TASK_FILE": "${{ runner.temp }}/agent-task.txt",
            "RUNNER_TEMP_DIR": "${{ runner.temp }}",
        },
        "run": _LiteralStr(
            "\n".join([
                "set -euo pipefail",
                'VENV_DIR="${RUNNER_TEMP_DIR}/mswea-venv"',
                "env -u GH_TOKEN -u GITHUB_TOKEN -u GITHUB_PAT \\",
                "  -u OPENAI_API_KEY -u ANTHROPIC_API_KEY -u OPENROUTER_API_KEY \\",
                "  -u GEMINI_API_KEY -u GOOGLE_API_KEY -u HF_TOKEN -u HUGGING_FACE_HUB_TOKEN \\",
                '  "$VENV_DIR/bin/python" scripts/local_agent_maintenance.py run \\',
                '  --config "$CONFIG_PATH" \\',
                '  --endpoint "$ENDPOINT" \\',
                '  --model-alias "$MODEL_ALIAS" \\',
                '  --max-steps "$MAX_STEPS" \\',
                '  --repo-name "$REPO_NAME" \\',
                '  --cwd "." \\',
                '  --task-file "$TASK_FILE" \\',
                '  --receipt-out "${RUNNER_TEMP_DIR}/agent-receipt.json"',
            ]) + "\n"
        ),
    }
    if llm_if:
        local_llm_step["if"] = llm_if
        run_agent_step["if"] = llm_if

    publish_env: dict[str, str] = {
        "GH_TOKEN": "${{ secrets.GH_PAT || github.token }}" if creates_pr else "${{ github.token }}",
        "REPO_NAME": "${{ github.repository }}",
        "CONFIG_PATH": config_rel,
        "RUNNER_TEMP_DIR": "${{ runner.temp }}",
        "DRY_RUN": "${{ inputs.dry_run == true && 'true' || 'false' }}",
        "PR_NUMBER": pr_number_expr,
        "ISSUE_NUMBER": issue_number_expr,
    }
    if conflict_resolver:
        publish_env["BASE_REF"] = "${{ steps.prepare.outputs.base_ref }}"
    if creates_pr and not conflict_resolver:
        publish_env["SIGN_COMMITS"] = "${{ inputs.sign_commits == true && 'true' || 'false' }}"

    steps: list[dict[str, Any]] = [
        {
            "name": "Checkout repository",
            "uses": PINNED_CHECKOUT,
            "with": checkout_with,
        },
        {
            "name": "Set up Python",
            "uses": PINNED_SETUP_PYTHON,
            "with": {"python-version": "${{ inputs.publisher_canary != '' && '3.15.1' || '3.12' }}" if has_publisher_canary else "3.12"},
        },
        install_venv_step,
        prepare_step,
        local_llm_step,
        run_agent_step,
        {
            "name": "Stop local llama-server process",
            "if": "always()",
            "shell": "bash",
            "env": {"PID_FILE": "${{ runner.temp }}/llama-server.pid"},
            "run": _LiteralStr(
                "\n".join([
                    "set -euo pipefail",
                    'if [[ -f "$PID_FILE" ]]; then',
                    '  SERVER_PID="$(cat "$PID_FILE")"',
                    '  if [[ "$SERVER_PID" =~ ^[0-9]+$ ]] && kill -0 "$SERVER_PID" 2>/dev/null; then',
                    '    kill "$SERVER_PID" 2>/dev/null || true',
                    "    sleep 1",
                    '    kill -9 "$SERVER_PID" 2>/dev/null || true',
                    "  fi",
                    "fi",
                ]) + "\n"
            ),
        },
        {
            "name": "Publish deterministic outputs",
            "if": "success() && steps.prepare.outputs.needs_agent != 'false'",
            "shell": "bash",
            "env": publish_env,
            "run": _LiteralStr(
                _build_publish_script(
                    slug=slug,
                    title=title,
                    context_kind=context_kind,
                    safe_outputs=safe_outputs,
                    conflict_resolver=conflict_resolver,
                )
            ),
        },
    ]

    if has_publisher_canary:
        for step in steps[2:]:
            step["if"] = str(step.get("if", "success()")) + " && inputs.publisher_canary == ''"
        steps.extend(_build_publisher_canary_steps())

    return {
        "name": f"Agent: {title}",
        "on": triggers,
        "permissions": {},
        "concurrency": {
            "group": "${{ inputs.publisher_canary != '' && 'maintenance-lib02-publisher-canary' || format('agent-setup-validator-{0}', github.ref) }}" if has_publisher_canary else f"agent-{slug}-${{{{ github.event.pull_request.number || github.event.issue.number || github.ref }}}}",
            "cancel-in-progress": "${{ inputs.publisher_canary == '' }}" if has_publisher_canary else True,
        },
        "jobs": {
            "run-agent": {
                "name": title,
                "if": job_if,
                "runs-on": "ubuntu-latest",
                "timeout-minutes": 25,
                "permissions": permissions,
                "steps": steps,
            }
        },
    }


def compile_template(
    input_path: Path,
    *,
    name: str | None = None,
    tier_override: str = "auto",
    trigger_mode: str = "live",
    write_pr: bool = False,
    manifest_path: Path = MANIFEST_PATH,
    base_config_path: Path = BASE_CONFIG_PATH,
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    slug = (name or input_path.stem).strip().lower()
    if not SLUG_RE.match(slug):
        raise ValueError(f"Invalid template slug {slug!r}; expected lowercase alphanumeric and hyphens")

    markdown = input_path.read_text(encoding="utf-8")
    fm, title, sections = parse_template(markdown)
    on_block = extract_on_block(fm)
    safe_outputs = dict(fm.get("safe-outputs")) if isinstance(fm.get("safe-outputs"), dict) else {}
    for k, v in EXTRA_SAFE_OUTPUTS_BY_SLUG.get(slug, {}).items():
        safe_outputs.setdefault(k, v)
    if write_pr and "create-pull-request" not in safe_outputs:
        safe_outputs["create-pull-request"] = {"max": 1}
    tier = select_tier(slug, safe_outputs, tier_override)
    tiers = load_manifest_tiers(manifest_path)
    tier_spec = tiers[tier]
    base_config = load_base_config(base_config_path)

    mode = "edit" if "create-pull-request" in safe_outputs else "report"
    has_labels = "add-labels" in safe_outputs
    max_labels = _safe_label_limit(safe_outputs)
    task_prompt = build_task_prompt(
        title,
        sections,
        mode=mode,
        has_labels=has_labels,
        max_labels=max_labels,
        slug=slug,
    )

    config_rel = f"config/mini-swe-agent/{slug}.yaml"
    agent_cfg = build_agent_config(
        slug=slug,
        title=title,
        tier=tier,
        tier_spec=tier_spec,
        base_config=base_config,
        safe_outputs=safe_outputs,
        task_prompt=task_prompt,
        source_path=input_path.name,
    )
    workflow = build_workflow(
        slug=slug,
        title=title,
        tier_spec=tier_spec,
        on_block=on_block,
        safe_outputs=safe_outputs,
        config_rel=config_rel,
        trigger_mode=trigger_mode,
    )
    return slug, agent_cfg, workflow



def collect_trigger_labels(workflows_dir: Path) -> list[tuple[str, str]]:
    """Extract sorted unique (agent:* label, workflow filename) pairs from compiled workflows."""
    seen: dict[str, str] = {}
    for wf_path in sorted(workflows_dir.glob("agent-*.yml")):
        raw = wf_path.read_text(encoding="utf-8")
        for label in LABEL_GUARD_RE.findall(raw):
            seen.setdefault(label, wf_path.name)
    return sorted(seen.items())


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compile awesome-agentic-workflows templates for mini-swe-agent.")
    parser.add_argument("input", type=Path, nargs="?", default=None, help="Path to upstream gh-aw Markdown template")
    parser.add_argument("--list-labels", action="store_true", help="Print required agent:* trigger labels (label<TAB>workflow)")
    parser.add_argument("--name", default=None, help="Output slug (defaults to input filename stem)")
    parser.add_argument("--tier", choices=("auto", "fast", "accurate"), default="auto")
    parser.add_argument("--trigger", choices=("live", "dispatch-only", "upstream"), default="live")
    parser.add_argument("--write-pr", action="store_true", help="Enable edit mode with check-diff and candidate PR creation")
    parser.add_argument("--config-out", type=Path, default=None)
    parser.add_argument("--workflow-out", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Print compiled output summary without writing files")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.list_labels:
        for label, wf_name in collect_trigger_labels(ROOT / ".github" / "workflows"):
            print(f"{label}\t{wf_name}")
        return 0
    if args.input is None:
        raise SystemExit("input template path is required unless --list-labels is specified")
    slug, agent_cfg, workflow = compile_template(
        args.input,
        name=args.name,
        tier_override=args.tier,
        trigger_mode=args.trigger,
        write_pr=args.write_pr,
    )
    config_out = args.config_out or (ROOT / "config" / "mini-swe-agent" / f"{slug}.yaml")
    workflow_out = args.workflow_out or (ROOT / ".github" / "workflows" / f"agent-{slug}.yml")
    config_yaml = _dump_yaml(agent_cfg)
    workflow_yaml = _dump_workflow_yaml(workflow)

    if args.dry_run:
        summary = {
            "slug": slug,
            "tier": agent_cfg["aw_template"]["tier"],
            "mode": agent_cfg["aw_template"]["mode"],
            "step_limit": agent_cfg["agent"]["step_limit"],
            "model_name": agent_cfg["model"]["model_name"],
            "prompt_chars": len(str(agent_cfg["aw_template"]["task_prompt"])),
            "config_out": str(config_out),
            "workflow_out": str(workflow_out),
        }
        print(json.dumps(summary, indent=2))
        return 0

    config_out.parent.mkdir(parents=True, exist_ok=True)
    workflow_out.parent.mkdir(parents=True, exist_ok=True)
    config_out.write_text(config_yaml, encoding="utf-8")
    workflow_out.write_text(workflow_yaml, encoding="utf-8")
    print(f"Wrote {config_out}")
    print(f"Wrote {workflow_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
