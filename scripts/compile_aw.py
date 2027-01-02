#!/usr/bin/env python3
"""Compile OneRose328/awesome-agentic-workflows templates to mini-swe-agent configs and workflows.

Reuses repository-standards' existing local LLM action (.github/actions/setup-local-llm),
pinned model manifest (managed-files/manifest.json), base agent config (config/mini_swe_agent.yaml),
and guarded runtime (scripts/local_agent_maintenance.py) without modifying SHA-pinned files.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shlex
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

PINNED_CREATE_GITHUB_APP_TOKEN = (
    "actions/create-github-app-token@"
    "acaece7d8da19e4b5d04e168913c70a76932682e"  # v3.5.0
)


def _maintenance_app_token_step(condition, step_id="maintenance-app-token"):
    # Skipped when vars.MAINTENANCE_APP_ID is unset, so deterministic
    # post-steps fall back to GH_PAT / GITHUB_TOKEN. owner without
    # repositories scopes the token to every installed repository,
    # unlocking cross-repo, workflow-file and CI-triggering writes.
    return {
        "name": "Mint maintenance GitHub App token",
        "id": step_id,
        "if": f"{condition} && vars.MAINTENANCE_APP_ID != ''",
        "uses": PINNED_CREATE_GITHUB_APP_TOKEN,
        "with": {
            "app-id": "${{ vars.MAINTENANCE_APP_ID }}",
            "private-key": "${{ secrets.MAINTENANCE_APP_PRIVATE_KEY }}",
            "owner": "${{ github.repository_owner }}",
        },
    }


def _maintenance_token_expr(step_id="maintenance-app-token", *, pat_fallback=False):
    fallback = "secrets.GH_PAT || github.token" if pat_fallback else "github.token"
    return "${{ steps." + step_id + ".outputs.token || " + fallback + " }}"


PROMPT_CHAR_LIMIT = 6000
MAX_SAFE_LABEL_COUNT = 5
PUBLISH_OUTPUTS = frozenset({"add-comment", "add-labels", "create-issue", "create-pull-request", "update-issue"})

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
2. You have a strict budget of {{ max_steps }} turns. Reserve the last two turns for the report and submission. Gather context quickly using targeted `rg`, `sed -n`, `jq`, or `head`/`tail` commands rather than dumping entire files.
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
2. You have a strict budget of {{ max_steps }} turns. Reserve the last two turns for validation, the report and submission. Investigate one evidenced defect; report uncertainty or no confirmed defect without inventing an edit. Gather context quickly using targeted `rg`, `sed -n`, or `git diff` commands rather than dumping entire files.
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
{% if n_model_calls is defined and max_steps is defined -%}
<budget>{{ n_model_calls }} of {{ max_steps }} model calls used; {{ max_steps - n_model_calls }} remain.</budget>
{% if max_steps - n_model_calls <= 2 -%}
<hint>Finish the required report and submit within the remaining calls. Preserve failed checks and uncertainty; do not claim an unverified repair.</hint>
{% endif -%}
{% endif -%}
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
    raw = raw.replace(
        f"uses: {PINNED_CREATE_GITHUB_APP_TOKEN}\n",
        f"uses: {PINNED_CREATE_GITHUB_APP_TOKEN} # v3.5.0\n",
    )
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
        if slug == "auto-triage" and has_labels:
            label_line = (
                f"\n- Use only exact `repository_labels` names from `$RUNNER_TEMP/context.json`; recommend at most {max_labels}."
                "\n- Always write the same JSON array to `$RUNNER_TEMP/agent_labels.json` and one exact `## Labels` section in the report."
                " Use an unfenced JSON array, including `[]` when no existing label fits."
                "\n- Keep all label recommendations in that section; queue and urgency classifications do not create label names."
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
    if slug == "auto-triage" and has_labels:
        labels_rule = (
            f" (and the identical JSON array of at most {max_labels} existing names in the report's `## Labels` section"
            " and `$RUNNER_TEMP/agent_labels.json`; write `[]` in both when no label fits)"
        )
    sys_tmpl = (
        EDIT_SYSTEM_TEMPLATE
        if mode == "edit"
        else REPORT_SYSTEM_TEMPLATE.format(labels_rule=labels_rule)
    )
    if slug == "setup-validator" and mode == "edit":
        sys_tmpl = sys_tmpl.replace(
            "8. Once validation passes and `$RUNNER_TEMP/agent_report.md` is written,",
            "8. If tracked files changed, relevant validation must pass before submission. "
            "If no setup defect is confirmed, leave tracked files unchanged and write a truthful "
            "unverified or no-confirmed-defect report; do not invent an edit or claim repair verification. "
            "Run software/setup checks only, never research acquisition or scientific analysis. "
            "Once this report is written to `$RUNNER_TEMP/agent_report.md`,",
        )
    agent["system_template"] = _LiteralStr(sys_tmpl.strip() + "\n")
    agent["instance_template"] = _LiteralStr(str(agent.get("instance_template", "")).strip() + "\n")
    agent["step_limit"] = int(tier_spec["max_steps"])
    agent["mode"] = "yolo"
    agent["confirm_exit"] = False
    if slug == "setup-validator" and mode == "edit":
        # Use the pinned runner's deterministic context selection. Unlike its
        # default compactor, this does not send an additional summary query.
        agent["context"] = {"context_class": "truncate", "threshold": 0.75, "keep_ratio": 0.5}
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
    if slug == "auto-triage" and has_labels:
        cfg["aw_template"]["label_limit"] = max_labels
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


RUNTIME_FILES = ("agent_workflow_runtime.sh", "agent_workflow_data.py")
RUNTIME_SNAPSHOT = "$RUNNER_TEMP_DIR/agent-workflow-runtime"


def _runtime_verification(directory: str) -> list[str]:
    """Bind extracted code to the workflow's reviewed source, before execution."""
    lines = [f'[[ -d "{directory}" && ! -L "{directory}" ]]']
    pairs = []
    for name in RUNTIME_FILES:
        path = f"{directory}/{name}"
        lines.append(f'[[ -f "{path}" && ! -L "{path}" ]]')
        digest = hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
        pairs.append(f'{digest} "{path}"')
    lines.append("printf '%s  %s\\n' " + " ".join(pairs) + " | sha256sum --check --status")
    return lines


def _runtime_script(operation: str, *arguments: str) -> str:
    directory = "$STANDARDS_TOOLING/scripts" if operation == "install" else RUNTIME_SNAPSHOT
    lines = ["set -euo pipefail"]
    if operation == "stop":
        # Preserve harmless cleanup after an install failure with no server PID.
        lines.append('[[ -f "$PID_FILE" ]] || exit 0')
    lines.extend(_runtime_verification(directory))
    if operation in {"run", "publish"}:
        lines.extend([
            '[[ "$WORKFLOW_SHA" =~ ^[0-9a-f]{40}$ && "$CONFIG_PATH" == "$STANDARDS_TOOLING/config/mini-swe-agent/"*.yaml ]]',
            '[[ -f "$CONFIG_PATH" && ! -L "$CONFIG_PATH" && -f "$STANDARDS_TOOLING/scripts/local_agent_maintenance.py" && ! -L "$STANDARDS_TOOLING/scripts/local_agent_maintenance.py" ]]',
            'git -C "$STANDARDS_TOOLING" diff --no-ext-diff --no-textconv --exit-code "$WORKFLOW_SHA" -- scripts/local_agent_maintenance.py "${CONFIG_PATH#"$STANDARDS_TOOLING/"}" >/dev/null',
        ])
    lines.append(f'bash "{directory}/agent_workflow_runtime.sh" ' + shlex.join((operation, *arguments)))
    if operation == "install":
        lines.extend(_runtime_verification(RUNTIME_SNAPSHOT))
    return "\n".join(lines) + "\n"


def _build_precheck_script(
    *,
    config_rel: str,
    context_kind: str,
    conflict_resolver: bool = False,
    accept_pr_target: bool = False,
    include_failed_checks: bool = False,
    slug: str = "",
) -> str:
    return _runtime_script(
        "prepare", slug, context_kind, str(conflict_resolver).lower(),
        str(accept_pr_target).lower(), str(include_failed_checks).lower(),
    )


def _build_publish_script(
    *,
    slug: str,
    title: str,
    context_kind: str,
    safe_outputs: dict[str, Any],
    conflict_resolver: bool = False,
) -> str:
    return _runtime_script(
        "publish", slug, title, context_kind, ",".join(sorted(safe_outputs.keys() & PUBLISH_OUTPUTS)),
        str(_safe_label_limit(safe_outputs)), str(conflict_resolver).lower(),
    )


def _build_publisher_canary_steps() -> list[dict[str, Any]]:
    selected = "inputs.publisher_canary != ''"
    canary_condition = "success() && " + selected + " && inputs.dry_run != true"
    publish = canary_condition + " && steps.canary_prepare.outputs.publish == 'true'"
    env = {
        "GH_TOKEN": _maintenance_token_expr("maintenance-app-token-canary"),
        "CANARY_REVISION": "${{ inputs.publisher_canary }}",
        "CANARY_RECEIPT_SHA256": "${{ steps.canary_prepare.outputs.receipt_sha256 }}",
        "SIGN_COMMITS": "${{ inputs.sign_commits == true && 'true' || 'false' }}",
    }
    steps: list[dict[str, Any]] = [
        {
            "name": "Prepare fixed publisher candidate", "id": "canary_prepare",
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
    steps.insert(
        0,
        _maintenance_app_token_step(
            canary_condition, step_id="maintenance-app-token-canary"
        ),
    )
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
                    "token": _maintenance_token_expr("maintenance-app-token-canary"), "branch": CANARY_BRANCH, "base": "main",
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
    triggers["workflow_call"]["secrets"] = {
        "MAINTENANCE_APP_PRIVATE_KEY": {"required": False}
    }
    if creates_pr:
        triggers["workflow_call"]["secrets"]["GH_PAT"] = {"required": False}

    checkout_with: dict[str, Any] = {
        "persist-credentials": False,
        "fetch-depth": fetch_depth,
        "path": "${{ inputs.publisher_canary != '' && '.' || '.agent-target' }}" if has_publisher_canary else ".agent-target",
    }
    tooling_config = "${{ github.workspace }}/.standards-tooling/" + config_rel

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
            "CONFIG_PATH": tooling_config,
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
        "id": "install",
        "shell": "bash",
        "env": {
            "RUNNER_TEMP_DIR": "${{ runner.temp }}",
            "WORKFLOW_SHA": "${{ job.workflow_sha }}",
            "WORKFLOW_REPOSITORY": "${{ job.workflow_repository }}",
            "WORKFLOW_FILE_PATH": "${{ job.workflow_file_path }}",
            "EXPECTED_WORKFLOW_FILE": f".github/workflows/agent-{slug}.yml",
        },
        "run": _LiteralStr(_runtime_script("install")),
    }

    local_llm_step: dict[str, Any] = {
        "name": "Start local llama-server (MTP)",
        "id": "local-llm",
        "uses": "./.standards-tooling/.github/actions/setup-local-llm",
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
            "WORKFLOW_SHA": "${{ job.workflow_sha }}",
            "LITELLM_LOCAL_MODEL_COST_MAP": "True",
            "ENDPOINT": "${{ steps.local-llm.outputs.endpoint }}",
            "MODEL_ALIAS": str(tier_spec["model_alias"]),
            "MAX_STEPS": str(tier_spec["max_steps"]),
            "REPO_NAME": "${{ github.repository }}",
            "CONFIG_PATH": tooling_config,
            "TASK_FILE": "${{ runner.temp }}/agent-task.txt",
            "RUNNER_TEMP_DIR": "${{ runner.temp }}",
        },
        "run": _LiteralStr(_runtime_script("run")),
    }
    if llm_if:
        local_llm_step["if"] = llm_if
        run_agent_step["if"] = llm_if

    publish_env: dict[str, str] = {
        "WORKFLOW_SHA": "${{ job.workflow_sha }}",
        "GH_TOKEN": _maintenance_token_expr(pat_fallback=creates_pr),
        "REPO_NAME": "${{ github.repository }}",
        "CONFIG_PATH": tooling_config,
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
            "name": "Checkout authoritative workflow tooling",
            "uses": PINNED_CHECKOUT,
            "with": {
                "repository": "edithatogo/repository-standards",
                "ref": "${{ job.workflow_sha }}",
                "path": ".standards-tooling",
                "persist-credentials": False,
                "submodules": False,
            },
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
            "env": {"PID_FILE": "${{ runner.temp }}/llama-server.pid", "RUNNER_TEMP_DIR": "${{ runner.temp }}"},
            "run": _LiteralStr(_runtime_script("stop")),
        },
        _maintenance_app_token_step(
            "success() && steps.prepare.outputs.needs_agent != 'false'"
        ),
        {
            "name": "Publish deterministic outputs",
            "id": "publish",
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
        {
            "name": "Summarize execution evidence",
            "id": "receipt",
            "if": "always() && steps.install.outcome == 'success'",
            "shell": "bash",
            "env": {
                "RUNNER_TEMP_DIR": "${{ runner.temp }}",
                "REPO_NAME": "${{ github.repository }}",
                "REPOSITORY_ID": "${{ github.repository_id }}",
                "WORKFLOW_SHA": "${{ job.workflow_sha }}",
                "WORKFLOW_REPOSITORY": "${{ job.workflow_repository }}",
                "WORKFLOW_FILE_PATH": "${{ job.workflow_file_path }}",
                "TARGET_HEAD": "${{ steps.install.outputs.target_head }}",
                "RUN_ID": "${{ github.run_id }}",
                "RUN_ATTEMPT": "${{ github.run_attempt }}",
                "AGENT_OUTCOME": "${{ steps.run-agent.outcome }}",
                "PUBLISH_OUTCOME": "${{ steps.publish.outcome }}",
                "DRY_RUN": "${{ inputs.dry_run == true && 'true' || 'false' }}",
            },
            "run": _LiteralStr(_runtime_script("receipt")),
        },
        {
            "name": "Retain execution summary",
            "if": "always() && steps.receipt.outcome == 'success'",
            "uses": PINNED_UPLOAD_ARTIFACT,
            "with": {
                "name": f"agent-execution-{slug}-${{{{ github.run_id }}}}-${{{{ github.run_attempt }}}}",
                "path": "${{ runner.temp }}/agent-execution-summary.json",
                "if-no-files-found": "error",
                "retention-days": 14,
            },
        },
    ]

    for step in steps:
        if "run" in step:
            step["working-directory"] = ".agent-target"
    if has_publisher_canary:
        for step in steps:
            if step["name"] not in {"Checkout repository", "Set up Python"}:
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
                "env": {
                    "STANDARDS_TOOLING": "${{ github.workspace }}/.standards-tooling",
                },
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
