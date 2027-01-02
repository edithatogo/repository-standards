#!/usr/bin/env python3
"""Deterministic migrator to the Astral Python stack (uv, ruff, ty).

Dry-run by default; pass --apply to mutate files. Skips non-Python
repositories and preserves repo-specific metadata, tests, and scripts.
"""

from __future__ import annotations

import argparse
import configparser
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

RUFF_PRE_COMMIT_REV = "580f4ecf88124e8226fb96231fe92f115d14b339"  # v0.17.8
UV_PRE_COMMIT_REV = "9c045ec19dc98040ec6b39dc18b1939e9640187a"  # 0.14.0
ASTRAL_WORKFLOW_FILENAME = "astral-python-ci.yml"

PYTHON_MARKERS = ("pyproject.toml", "setup.py", "requirements.txt", "Pipfile")
LEGACY_CONFIG_FILES = (
    ".flake8",
    "flake8.ini",
    ".isort.cfg",
    "mypy.ini",
    ".mypy.ini",
    "pyrightconfig.json",
)
LEGACY_LOCKFILES = ("poetry.lock", "Pipfile.lock")

LEGACY_TOOLS = (
    "black",
    "isort",
    "flake8",
    "mypy",
    "pyright",
    "basedpyright",
    "poetry",
    "pipenv",
)

LEGACY_DEP_RE = re.compile(
    r"""^\s*['"](?:black|isort|flake8|mypy|pyright|basedpyright|poetry|pipenv)(?:\[[^\]]*\])?(?:[<>!=~]=?[^'"]*)?['"]\s*,?\s*(?:#.*)?$""",
    re.IGNORECASE,
)
LEGACY_TOOL_SECTION_RE = re.compile(
    r"^\[{1,2}tool\.(black|isort|flake8|mypy|pyright|basedpyright)(?:\.[^\]]+)?\]{1,2}\s*$",
    re.IGNORECASE,
)
ANY_SECTION_RE = re.compile(r"^\[[^\]]+\]\s*$")
TYPE_CHECKER_RE = re.compile(
    r"^(\s*type-checker\s*:\s*)(?:['\"]?)(mypy|pyright|basedpyright)(?:['\"]?)(\s*(?:#.*)?)$"
)
LEGACY_PRE_COMMIT_REPOS = (
    "psf/black",
    "pycqa/isort",
    "pycqa/flake8",
    "pre-commit/mirrors-mypy",
    "robertcraigie/pyright-python",
    "astral-sh/ruff-pre-commit",
    "astral-sh/uv-pre-commit",
)


def is_python_repo(repo: Path) -> bool:
    return any((repo / marker).is_file() for marker in PYTHON_MARKERS)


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


def _extract_legacy_settings(repo: Path, parsed_toml: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    merged: dict[str, Any] = {}
    found: list[str] = []
    tool = parsed_toml.get("tool")
    if isinstance(tool, dict):
        for name in ("black", "isort", "flake8", "mypy", "pyright", "basedpyright"):
            sec = tool.get(name)
            if not isinstance(sec, dict):
                continue
            found.append(name)
            if "line_length" not in merged:
                ll = sec.get("line-length") or sec.get("line_length") or sec.get("max-line-length")
                if isinstance(ll, int):
                    merged["line_length"] = ll
            if "python_version" not in merged:
                pv = sec.get("python_version") or sec.get("pythonVersion")
                if isinstance(pv, str) and pv.strip():
                    merged["python_version"] = pv.strip()
            if "include" not in merged and isinstance(sec.get("include"), list):
                merged["include"] = sec["include"]
            if "exclude" not in merged:
                excl = sec.get("exclude")
                if isinstance(excl, list):
                    merged["exclude"] = excl
                elif isinstance(excl, str) and excl.strip():
                    merged["exclude"] = [excl.strip()]

    for rel in LEGACY_CONFIG_FILES:
        path = repo / rel
        if not path.is_file():
            continue
        found.append(rel)
        if rel == "pyrightconfig.json":
            try:
                cfg = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(cfg, dict):
                pv = cfg.get("pythonVersion")
                if isinstance(pv, str) and "python_version" not in merged:
                    merged["python_version"] = pv
                if isinstance(cfg.get("include"), list) and "include" not in merged:
                    merged["include"] = cfg["include"]
                if isinstance(cfg.get("exclude"), list) and "exclude" not in merged:
                    merged["exclude"] = cfg["exclude"]
        else:
            parser = configparser.ConfigParser()
            try:
                parser.read(path, encoding="utf-8")
            except (OSError, configparser.Error):
                continue
            if parser.has_section("flake8"):
                mll = parser.get("flake8", "max-line-length", fallback="").strip()
                if mll.isdigit() and "line_length" not in merged:
                    merged["line_length"] = int(mll)
                ign = parser.get("flake8", "ignore", fallback="").strip()
                if ign and "ignore" not in merged:
                    merged["ignore"] = [x.strip() for x in ign.split(",") if x.strip()]
            if parser.has_section("mypy"):
                pv = parser.get("mypy", "python_version", fallback="").strip()
                if pv and "python_version" not in merged:
                    merged["python_version"] = pv

    setup_cfg = repo / "setup.cfg"
    if setup_cfg.is_file():
        parser = configparser.ConfigParser()
        try:
            parser.read(setup_cfg, encoding="utf-8")
        except (OSError, configparser.Error):
            parser = configparser.ConfigParser()
        for sec in ("flake8", "isort", "mypy"):
            if parser.has_section(sec):
                found.append(f"setup.cfg:[{sec}]")
                if sec == "flake8":
                    mll = parser.get("flake8", "max-line-length", fallback="").strip()
                    if mll.isdigit() and "line_length" not in merged:
                        merged["line_length"] = int(mll)
                if sec == "mypy":
                    pv = parser.get("mypy", "python_version", fallback="").strip()
                    if pv and "python_version" not in merged:
                        merged["python_version"] = pv

    return merged, sorted(set(found))


def _strip_legacy_pyproject(
    text: str,
    *,
    add_ruff: bool,
    add_ty: bool,
    add_dev_group: bool,
    merged: dict[str, Any],
) -> tuple[str, bool]:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping = False
    changed = False

    for line in lines:
        stripped = line.strip()
        if LEGACY_TOOL_SECTION_RE.match(stripped):
            skipping = True
            changed = True
            continue
        if skipping and ANY_SECTION_RE.match(stripped):
            skipping = False
        if skipping:
            continue
        if LEGACY_DEP_RE.match(line):
            changed = True
            continue
        out.append(line)

    new_text = re.sub(r"\n{3,}", "\n\n", "".join(out))
    blocks: list[str] = []

    if add_dev_group:
        blocks.append(
            "[dependency-groups]\n"
            "dev = [\n"
            '  "ruff>=0.17.0,<1",\n'
            '  "ty>=1.5.0,<2",\n'
            "]\n"
        )

    if add_ruff:
        ruff_lines = ["[tool.ruff]"]
        if "line_length" in merged:
            ruff_lines.append(f"line-length = {merged['line_length']}")
        else:
            ruff_lines.append("line-length = 100")
        if "python_version" in merged:
            pv = merged["python_version"].replace(".", "")
            if pv.isdigit() and len(pv) >= 3:
                ruff_lines.append(f'target-version = "py{pv[:3]}"')
        ruff_lines.append("")
        ruff_lines.append("[tool.ruff.lint]")
        ruff_lines.append('select = ["E", "W", "F", "I", "UP", "B", "SIM"]')
        if merged.get("ignore"):
            ruff_lines.append(f"ignore = {_format_toml_value(merged['ignore'])}")
        blocks.append("\n".join(ruff_lines) + "\n")

    if add_ty:
        ty_lines: list[str] = []
        if merged.get("python_version"):
            ty_lines.append("[tool.ty.environment]")
            ty_lines.append(f"python-version = {_format_toml_value(merged['python_version'])}")
        if merged.get("include") or merged.get("exclude"):
            if ty_lines:
                ty_lines.append("")
            ty_lines.append("[tool.ty.src]")
            if merged.get("include"):
                ty_lines.append(f"include = {_format_toml_value([str(x) for x in merged['include']])}")
            if merged.get("exclude"):
                ty_lines.append(f"exclude = {_format_toml_value([str(x) for x in merged['exclude']])}")
        if not ty_lines:
            ty_lines.append("[tool.ty]")
            ty_lines.append("# Configured for Astral ty (1.5.0)")
        blocks.append("\n".join(ty_lines) + "\n")

    if blocks:
        if new_text and not new_text.endswith("\n"):
            new_text += "\n"
        if new_text:
            new_text += "\n"
        new_text += "\n".join(blocks)
        changed = True

    return new_text, changed


def _strip_legacy_setup_cfg(text: str) -> tuple[str, bool]:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping = False
    changed = False
    for line in lines:
        stripped = line.strip()
        if re.fullmatch(r"\[(flake8|isort|mypy)(?::[^\]]+)?\]", stripped, re.IGNORECASE):
            skipping = True
            changed = True
            continue
        if skipping and stripped.startswith("[") and stripped.endswith("]"):
            skipping = False
        if skipping:
            continue
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "".join(out)), changed


def _render_astral_pre_commit_blocks() -> str:
    return (
        f"- repo: https://github.com/astral-sh/ruff-pre-commit\n"
        f"  rev: {RUFF_PRE_COMMIT_REV} # v0.17.8\n"
        f"  hooks:\n"
        f"  - id: ruff-check\n"
        f"  - id: ruff-format\n"
        f"- repo: https://github.com/astral-sh/uv-pre-commit\n"
        f"  rev: {UV_PRE_COMMIT_REV} # 0.14.0\n"
        f"  hooks:\n"
        f"  - id: uv-lock\n"
    )


def _update_pre_commit_text(text: str) -> tuple[str, bool]:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping = False
    changed = False
    saw_ruff = False
    saw_uv = False
    for line in lines:
        m = re.match(r"^\s*-\s*repo:\s*(\S+)", line)
        if m:
            url = m.group(1).strip("'\"").lower().rstrip("/")
            if "astral-sh/ruff-pre-commit" in url:
                saw_ruff = True
            if "astral-sh/uv-pre-commit" in url:
                saw_uv = True
            if any(legacy in url for legacy in ("psf/black", "pycqa/isort", "pycqa/flake8", "pre-commit/mirrors-mypy", "robertcraigie/pyright-python")):
                skipping = True
                changed = True
                continue
            skipping = False
        if skipping:
            continue
        out.append(line)

    new_text = "".join(out)
    additions: list[str] = []
    if not saw_ruff:
        additions.append(
            f"- repo: https://github.com/astral-sh/ruff-pre-commit\n"
            f"  rev: {RUFF_PRE_COMMIT_REV} # v0.17.8\n"
            f"  hooks:\n"
            f"  - id: ruff-check\n"
            f"  - id: ruff-format\n"
        )
    if not saw_uv:
        additions.append(
            f"- repo: https://github.com/astral-sh/uv-pre-commit\n"
            f"  rev: {UV_PRE_COMMIT_REV} # 0.14.0\n"
            f"  hooks:\n"
            f"  - id: uv-lock\n"
        )
    if additions:
        if new_text and not new_text.endswith("\n"):
            new_text += "\n"
        new_text += "".join(additions)
        changed = True
    return new_text, changed


def _merge_vscode_extensions(repo: Path, *, apply: bool) -> bool:
    ext_path = repo / ".vscode" / "extensions.json"
    required = ["charliermarsh.ruff", "astral-sh.ty"]
    data: dict[str, Any] = {}
    if ext_path.is_file():
        try:
            loaded = json.loads(ext_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError):
            data = {}
    recs = data.get("recommendations")
    if not isinstance(recs, list):
        recs = []
    changed = False
    for ext in required:
        if ext not in recs:
            recs.append(ext)
            changed = True
    if changed and apply:
        data["recommendations"] = recs
        ext_path.parent.mkdir(parents=True, exist_ok=True)
        ext_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return changed


def _render_astral_workflow(standards_ref: str, owner: str = "edithatogo") -> str:
    return (
        "name: Astral Python CI\n"
        "on:\n"
        "  pull_request:\n"
        "    paths:\n"
        "      - '**/*.py'\n"
        "      - 'pyproject.toml'\n"
        "      - 'uv.lock'\n"
        "      - 'ty.toml'\n"
        "      - '.github/workflows/astral-python-ci.yml'\n"
        "  push:\n"
        "    branches: [main]\n"
        "    paths:\n"
        "      - '**/*.py'\n"
        "      - 'pyproject.toml'\n"
        "      - 'uv.lock'\n"
        "      - 'ty.toml'\n"
        "      - '.github/workflows/astral-python-ci.yml'\n"
        "permissions: {}\n"
        "concurrency:\n"
        "  group: astral-python-ci-${{ github.event.pull_request.number || github.ref }}\n"
        "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n"
        "jobs:\n"
        "  ci:\n"
        "    permissions:\n"
        "      contents: read\n"
        f"    uses: {owner}/repository-standards/.github/workflows/reusable-python-astral-ci.yml@{standards_ref}\n"
    )


def _run_verification(repo: Path) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    for name, cmd in (
        ("ruff_check", ["ruff", "check", "."]),
        ("ruff_format_check", ["ruff", "format", "--check", "."]),
        ("ty_check", ["ty", "check"]),
    ):
        proc = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, check=False)
        out = (proc.stdout + proc.stderr).strip()
        checks[name] = {
            "returncode": proc.returncode,
            "summary": out.splitlines()[-1] if out else "ok",
            "diagnostics_preview": out[:2000],
        }
    return checks


def migrate_repo(
    repo: Path,
    *,
    apply: bool = False,
    add_workflow: bool = False,
    add_pre_commit: bool = False,
    verify: bool = False,
    standards_ref: str = "",
    owner: str = "edithatogo",
) -> dict[str, Any]:
    repo = repo.resolve()
    summary: dict[str, Any] = {
        "repo": str(repo),
        "is_python": is_python_repo(repo),
        "apply": apply,
        "changed_files": [],
        "removed_files": [],
        "legacy_tools_found": [],
        "warnings": [],
    }
    if not summary["is_python"]:
        summary["warnings"].append("Not a Python repository; skipped.")
        return summary

    pyproject = repo / "pyproject.toml"
    parsed_toml: dict[str, Any] = {}
    raw_toml = ""
    if pyproject.is_file():
        raw_toml = pyproject.read_text(encoding="utf-8")
        try:
            parsed_toml = tomllib.loads(raw_toml)
        except tomllib.TOMLDecodeError as exc:
            summary["warnings"].append(f"Invalid pyproject.toml: {exc}")

    merged, legacy_found = _extract_legacy_settings(repo, parsed_toml)
    summary["legacy_tools_found"] = legacy_found

    tool_tbl = parsed_toml.get("tool") if isinstance(parsed_toml.get("tool"), dict) else {}
    has_ruff = "ruff" in tool_tbl or (repo / "ruff.toml").is_file() or (repo / ".ruff.toml").is_file()
    has_ty = "ty" in tool_tbl or (repo / "ty.toml").is_file()
    has_dep_groups = "dependency-groups" in parsed_toml

    if pyproject.is_file():
        new_toml, toml_changed = _strip_legacy_pyproject(
            raw_toml,
            add_ruff=not has_ruff,
            add_ty=not has_ty,
            add_dev_group=not has_dep_groups,
            merged=merged,
        )
        if toml_changed:
            summary["changed_files"].append("pyproject.toml")
            if apply:
                pyproject.write_text(new_toml, encoding="utf-8")
    else:
        summary["warnings"].append("No pyproject.toml found; create one via `uv init` before locking.")

    setup_cfg = repo / "setup.cfg"
    if setup_cfg.is_file():
        new_cfg, cfg_changed = _strip_legacy_setup_cfg(setup_cfg.read_text(encoding="utf-8"))
        if cfg_changed:
            summary["changed_files"].append("setup.cfg")
            if apply:
                setup_cfg.write_text(new_cfg, encoding="utf-8")

    for rel in LEGACY_CONFIG_FILES:
        cfg_file = repo / rel
        if cfg_file.is_file():
            summary["removed_files"].append(rel)
            if apply:
                cfg_file.unlink()

    if apply and pyproject.is_file():
        if shutil.which("uv") is None:
            summary["warnings"].append("uv executable not found on PATH; skipping `uv lock`.")
        else:
            lock_proc = subprocess.run(["uv", "lock"], cwd=repo, capture_output=True, text=True, check=False)
            summary["uv_lock_rc"] = lock_proc.returncode
            if lock_proc.returncode == 0:
                for lock_name in LEGACY_LOCKFILES:
                    lf = repo / lock_name
                    if lf.is_file():
                        summary["removed_files"].append(lock_name)
                        lf.unlink()
            else:
                summary["warnings"].append(f"uv lock failed; legacy lockfiles retained: {(lock_proc.stderr or lock_proc.stdout).strip()[:300]}")
    else:
        for lock_name in LEGACY_LOCKFILES:
            if (repo / lock_name).is_file():
                summary["warnings"].append(f"Would remove {lock_name} after successful `uv lock`.")

    pc_path = repo / ".pre-commit-config.yaml"
    if pc_path.is_file():
        new_pc, pc_changed = _update_pre_commit_text(pc_path.read_text(encoding="utf-8"))
        if pc_changed:
            summary["changed_files"].append(".pre-commit-config.yaml")
            if apply:
                pc_path.write_text(new_pc, encoding="utf-8")
    elif add_pre_commit:
        summary["changed_files"].append(".pre-commit-config.yaml")
        if apply:
            pc_path.write_text("repos:\n" + _render_astral_pre_commit_blocks(), encoding="utf-8")

    if _merge_vscode_extensions(repo, apply=apply):
        summary["changed_files"].append(".vscode/extensions.json")

    wf_dir = repo / ".github" / "workflows"
    has_astral_wf = False
    if wf_dir.is_dir():
        for wf in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
            text = wf.read_text(encoding="utf-8")
            if "reusable-python-astral-ci.yml" in text:
                has_astral_wf = True
            new_lines: list[str] = []
            wf_changed = False
            for line in text.splitlines(keepends=True):
                m = TYPE_CHECKER_RE.match(line.rstrip("\r\n"))
                if m:
                    eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
                    new_lines.append(f"{m.group(1)}ty{m.group(3)}{eol}")
                    wf_changed = True
                else:
                    new_lines.append(line)
            if wf_changed:
                summary["changed_files"].append(str(wf.relative_to(repo)))
                if apply:
                    wf.write_text("".join(new_lines), encoding="utf-8")

    if add_workflow and not has_astral_wf:
        if not re.fullmatch(r"[0-9a-f]{40}", standards_ref):
            raise ValueError("--standards-ref must be a full 40-character commit SHA when using --add-workflow")
        summary["changed_files"].append(f".github/workflows/{ASTRAL_WORKFLOW_FILENAME}")
        if apply:
            wf_dir.mkdir(parents=True, exist_ok=True)
            (wf_dir / ASTRAL_WORKFLOW_FILENAME).write_text(
                _render_astral_workflow(standards_ref, owner=owner),
                encoding="utf-8",
            )

    summary["changed_files"] = sorted(set(summary["changed_files"]))
    summary["removed_files"] = sorted(set(summary["removed_files"]))

    if verify:
        summary["verification"] = _run_verification(repo)

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Migrate a Python repository to the Astral stack (uv, ruff, ty).")
    parser.add_argument("--repo", default=".", help="Path to target repository")
    parser.add_argument("--apply", action="store_true", help="Apply edits (default is dry-run)")
    parser.add_argument("--add-workflow", action="store_true", help="Add .github/workflows/astral-python-ci.yml caller")
    parser.add_argument("--add-pre-commit", action="store_true", help="Create .pre-commit-config.yaml if missing")
    parser.add_argument("--verify", action="store_true", help="Run ruff check, ruff format --check, and ty check")
    parser.add_argument("--standards-ref", default="", help="40-char SHA of edithatogo/repository-standards")
    parser.add_argument("--owner", default="edithatogo", help="GitHub owner hosting repository-standards")
    args = parser.parse_args(argv)

    result = migrate_repo(
        Path(args.repo),
        apply=args.apply,
        add_workflow=args.add_workflow,
        add_pre_commit=args.add_pre_commit,
        verify=args.verify,
        standards_ref=args.standards_ref,
        owner=args.owner,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
