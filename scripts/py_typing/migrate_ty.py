#!/usr/bin/env python3
"""Deterministic migrator from mypy/pyright/basedpyright to Astral ty (1.5.0).

Dry-run by default; pass --apply to mutate files. Designed for non-fork
Python repositories in the edithatogo GitHub estate.
"""

from __future__ import annotations

import argparse
import configparser
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

TY_WORKFLOW_FILENAME = "ty-check.yml"
LEGACY_CONFIG_FILES = ("mypy.ini", ".mypy.ini", "pyrightconfig.json")
LEGACY_DEP_RE = re.compile(
    r"""^\s*['"](?:mypy|pyright|basedpyright)(?:\[[^\]]*\])?(?:[<>!=~]=?[^'"]*)?['"]\s*,?\s*(?:#.*)?$""",
    re.IGNORECASE,
)
TOOL_SECTION_RE = re.compile(r"^\[{1,2}tool\.(mypy|pyright|basedpyright)(?:\.[^\]]+)?\]{1,2}\s*$", re.IGNORECASE)
ANY_SECTION_RE = re.compile(r"^\[[^\]]+\]\s*$")
TYPE_CHECKER_RE = re.compile(r"^(\s*type-checker\s*:\s*)(?:['\"]?)(mypy|pyright|basedpyright)(?:['\"]?)(\s*(?:#.*)?)$")


def _format_toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(_format_toml_value(item) for item in value) + "]"
    return json.dumps(str(value))


def _render_ty_section(extracted: dict[str, Any]) -> str:
    lines: list[str] = []
    env_cfg: dict[str, Any] = {}
    src_cfg: dict[str, Any] = {}

    py_ver = extracted.get("python_version")
    if isinstance(py_ver, str) and py_ver.strip():
        env_cfg["python-version"] = py_ver.strip()

    include = extracted.get("include")
    if isinstance(include, list) and include:
        src_cfg["include"] = [str(x) for x in include]

    exclude = extracted.get("exclude")
    if isinstance(exclude, list) and exclude:
        src_cfg["exclude"] = [str(x) for x in exclude]

    if not env_cfg and not src_cfg:
        lines.append("[tool.ty]")
        lines.append("# Configured for Astral ty (1.5.0)")
        return "\n".join(lines) + "\n"

    if env_cfg:
        lines.append("[tool.ty.environment]")
        for k, v in env_cfg.items():
            lines.append(f"{k} = {_format_toml_value(v)}")
    if src_cfg:
        if lines:
            lines.append("")
        lines.append("[tool.ty.src]")
        for k, v in src_cfg.items():
            lines.append(f"{k} = {_format_toml_value(v)}")
    return "\n".join(lines) + "\n"


def _extract_from_pyproject(data: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    extracted: dict[str, Any] = {}
    legacy_tools: list[str] = []
    tool = data.get("tool")
    if not isinstance(tool, dict):
        return extracted, legacy_tools

    for name in ("mypy", "pyright", "basedpyright"):
        section = tool.get(name)
        if not isinstance(section, dict):
            continue
        legacy_tools.append(name)
        if "python_version" not in extracted:
            pv = section.get("python_version") or section.get("pythonVersion")
            if isinstance(pv, str) and pv.strip():
                extracted["python_version"] = pv.strip()
        if "include" not in extracted and isinstance(section.get("include"), list):
            extracted["include"] = section["include"]
        if "exclude" not in extracted:
            excl = section.get("exclude")
            if isinstance(excl, list):
                extracted["exclude"] = excl
            elif isinstance(excl, str) and excl.strip():
                extracted["exclude"] = [excl.strip()]
    return extracted, legacy_tools


def _extract_from_standalone(repo: Path) -> tuple[dict[str, Any], list[Path]]:
    extracted: dict[str, Any] = {}
    found: list[Path] = []
    for rel in LEGACY_CONFIG_FILES:
        path = repo / rel
        if not path.is_file():
            continue
        found.append(path)
        if rel == "pyrightconfig.json":
            try:
                cfg = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(cfg, dict):
                pv = cfg.get("pythonVersion")
                if isinstance(pv, str) and "python_version" not in extracted:
                    extracted["python_version"] = pv
                if isinstance(cfg.get("include"), list) and "include" not in extracted:
                    extracted["include"] = cfg["include"]
                if isinstance(cfg.get("exclude"), list) and "exclude" not in extracted:
                    extracted["exclude"] = cfg["exclude"]
        else:
            parser = configparser.ConfigParser()
            try:
                parser.read(path, encoding="utf-8")
            except (OSError, configparser.Error):
                continue
            if parser.has_section("mypy"):
                pv = parser.get("mypy", "python_version", fallback="").strip()
                if pv and "python_version" not in extracted:
                    extracted["python_version"] = pv
                excl = parser.get("mypy", "exclude", fallback="").strip()
                if excl and "exclude" not in extracted:
                    extracted["exclude"] = [excl]
    return extracted, found


def _strip_legacy_pyproject_text(text: str, add_ty_block: str | None) -> tuple[str, bool]:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping_section = False
    changed = False

    for line in lines:
        stripped = line.strip()
        if TOOL_SECTION_RE.match(stripped):
            skipping_section = True
            changed = True
            continue
        if skipping_section and ANY_SECTION_RE.match(stripped):
            skipping_section = False
        if skipping_section:
            continue
        if LEGACY_DEP_RE.match(line):
            changed = True
            continue
        out.append(line)

    new_text = "".join(out)
    new_text = re.sub(r"\n{3,}", "\n\n", new_text)
    if add_ty_block:
        if new_text and not new_text.endswith("\n"):
            new_text += "\n"
        if new_text:
            new_text += "\n"
        new_text += add_ty_block
        changed = True
    return new_text, changed


def _render_ty_workflow(standards_ref: str, owner: str = "edithatogo") -> str:
    return (
        "name: Python Typing (ty)\n"
        "on:\n"
        "  pull_request:\n"
        "    paths:\n"
        "      - '**/*.py'\n"
        "      - 'pyproject.toml'\n"
        "      - 'ty.toml'\n"
        "      - '.github/workflows/ty-check.yml'\n"
        "  push:\n"
        "    branches: [main]\n"
        "    paths:\n"
        "      - '**/*.py'\n"
        "      - 'pyproject.toml'\n"
        "      - 'ty.toml'\n"
        "      - '.github/workflows/ty-check.yml'\n"
        "permissions: {}\n"
        "concurrency:\n"
        "  group: ty-check-${{ github.event.pull_request.number || github.ref }}\n"
        "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n"
        "jobs:\n"
        "  ty:\n"
        "    permissions:\n"
        "      contents: read\n"
        f"    uses: {owner}/repository-standards/.github/workflows/reusable-ty-check.yml@{standards_ref}\n"
    )


def migrate_repo(
    repo: Path,
    *,
    apply: bool = False,
    add_workflow: bool = False,
    standards_ref: str = "",
    owner: str = "edithatogo",
) -> dict[str, Any]:
    repo = repo.resolve()
    summary: dict[str, Any] = {
        "repo": str(repo),
        "apply": apply,
        "changed_files": [],
        "removed_files": [],
        "warnings": [],
        "legacy_tools_found": [],
    }

    extracted_standalone, standalone_files = _extract_from_standalone(repo)
    pyproject = repo / "pyproject.toml"
    has_ty_config = (repo / "ty.toml").is_file()
    pyproject_extracted: dict[str, Any] = {}
    legacy_tools: list[str] = []

    if pyproject.is_file():
        raw_toml = pyproject.read_text(encoding="utf-8")
        try:
            parsed = tomllib.loads(raw_toml)
        except tomllib.TOMLDecodeError as exc:
            summary["warnings"].append(f"Invalid pyproject.toml: {exc}")
            parsed = {}
        tool_table = parsed.get("tool")
        if isinstance(tool_table, dict) and "ty" in tool_table:
            has_ty_config = True
        pyproject_extracted, legacy_tools = _extract_from_pyproject(parsed)
        summary["legacy_tools_found"] = sorted(set(legacy_tools + [f.name for f in standalone_files]))

        merged = {**extracted_standalone, **pyproject_extracted}
        add_ty_block = None
        if not has_ty_config and (legacy_tools or standalone_files):
            add_ty_block = _render_ty_section(merged)

        new_toml, changed = _strip_legacy_pyproject_text(raw_toml, add_ty_block)
        if changed:
            summary["changed_files"].append("pyproject.toml")
            if apply:
                pyproject.write_text(new_toml, encoding="utf-8")
    elif standalone_files:
        summary["legacy_tools_found"] = sorted(f.name for f in standalone_files)
        if not has_ty_config:
            summary["warnings"].append("No pyproject.toml found; create ty.toml or pyproject.toml manually.")

    for cfg_file in standalone_files:
        summary["removed_files"].append(cfg_file.name)
        if apply:
            cfg_file.unlink()

    wf_dir = repo / ".github" / "workflows"
    has_ty_workflow = False
    if wf_dir.is_dir():
        for wf in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
            text = wf.read_text(encoding="utf-8")
            if "reusable-ty-check.yml" in text or re.search(r"type-checker\s*:\s*['\"]?ty['\"]?", text) or "ty check" in text:
                has_ty_workflow = True
            new_lines: list[str] = []
            wf_changed = False
            for line in text.splitlines(keepends=True):
                m = TYPE_CHECKER_RE.match(line.rstrip("\r\n"))
                if m:
                    eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
                    new_lines.append(f"{m.group(1)}ty{m.group(3)}{eol}")
                    wf_changed = True
                    has_ty_workflow = True
                else:
                    new_lines.append(line)
            if wf_changed:
                rel = str(wf.relative_to(repo))
                summary["changed_files"].append(rel)
                if apply:
                    wf.write_text("".join(new_lines), encoding="utf-8")

    if add_workflow and not has_ty_workflow:
        if not re.fullmatch(r"[0-9a-f]{40}", standards_ref):
            raise ValueError("--standards-ref must be a full 40-character commit SHA when using --add-workflow")
        target_wf = wf_dir / TY_WORKFLOW_FILENAME
        summary["changed_files"].append(f".github/workflows/{TY_WORKFLOW_FILENAME}")
        if apply:
            wf_dir.mkdir(parents=True, exist_ok=True)
            target_wf.write_text(_render_ty_workflow(standards_ref, owner=owner), encoding="utf-8")

    summary["changed_files"] = sorted(set(summary["changed_files"]))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Migrate a Python repository from mypy/pyright to Astral ty.")
    parser.add_argument("--repo", default=".", help="Path to target repository")
    parser.add_argument("--apply", action="store_true", help="Apply edits (default is dry-run)")
    parser.add_argument("--add-workflow", action="store_true", help="Add thin .github/workflows/ty-check.yml caller if missing")
    parser.add_argument("--standards-ref", default="", help="40-char SHA of edithatogo/repository-standards")
    parser.add_argument("--owner", default="edithatogo", help="GitHub owner hosting repository-standards")
    args = parser.parse_args(argv)

    result = migrate_repo(
        Path(args.repo),
        apply=args.apply,
        add_workflow=args.add_workflow,
        standards_ref=args.standards_ref,
        owner=args.owner,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
