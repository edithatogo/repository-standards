"""Conventional Commits PR title validator and deterministic breaking-API detector."""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
from pathlib import Path
from typing import Any

CONVENTIONAL_TYPES = (
    "feat",
    "fix",
    "perf",
    "refactor",
    "docs",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)
CONVENTIONAL_TITLE_RE = re.compile(
    rf"^(?P<type>{'|'.join(CONVENTIONAL_TYPES)})"
    r"(?:\((?P<scope>[A-Za-z0-9._/-]+)\))?"
    r"(?P<bang>!)?"
    r":\s+(?P<subject>\S.*)$"
)
BREAKING_BODY_RE = re.compile(r"(?m)^BREAKING[ -]CHANGE:\s+\S")


def validate_conventional_title(title: str) -> dict[str, Any]:
    """Validate a PR title against Conventional Commits."""
    stripped = (title or "").strip()
    match = CONVENTIONAL_TITLE_RE.match(stripped)
    if not match:
        return {
            "valid": False,
            "title": stripped,
            "type": None,
            "scope": None,
            "breaking": False,
            "subject": None,
        }
    return {
        "valid": True,
        "title": stripped,
        "type": match.group("type"),
        "scope": match.group("scope"),
        "breaking": bool(match.group("bang")),
        "subject": match.group("subject"),
    }


def _extract_python_api(source: str) -> dict[str, Any]:
    tree = ast.parse(source)
    functions: dict[str, dict[str, Any]] = {}
    classes: dict[str, set[str]] = {}
    cli_flags: set[str] = set()

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith(
            "_"
        ):
            functions[node.name] = _extract_signature(node)
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            methods = {
                item.name
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                and not item.name.startswith("_")
            }
            classes[node.name] = methods

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
        ):
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("--"):
                    cli_flags.add(arg.value)

    return {"functions": functions, "classes": classes, "cli_flags": cli_flags}


def _extract_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, Any]:
    args = node.args
    pos_args = [a.arg for a in list(args.posonlyargs) + list(args.args)]
    n_defaults = len(args.defaults)
    required_pos = pos_args[: len(pos_args) - n_defaults] if n_defaults else pos_args
    kwonly_required = [
        a.arg for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=False) if d is None
    ]
    all_params = set(pos_args) | {a.arg for a in args.kwonlyargs}
    return {
        "required_pos": required_pos,
        "kwonly_required": set(kwonly_required),
        "all_params": all_params,
        "has_vararg": args.vararg is not None,
        "has_kwarg": args.kwarg is not None,
    }


def detect_python_breaking_changes(old_src: str, new_src: str, path: str) -> list[str]:
    """Detect removed/renamed public Python APIs, parameters, and CLI flags."""
    try:
        old_api = _extract_python_api(old_src)
        new_api = _extract_python_api(new_src) if new_src.strip() else {
            "functions": {},
            "classes": {},
            "cli_flags": set(),
        }
    except SyntaxError:
        return []

    findings: list[str] = []

    for fn_name, old_sig in sorted(old_api["functions"].items()):
        if fn_name not in new_api["functions"]:
            findings.append(f"{path}: removed public function `{fn_name}`")
            continue
        new_sig = new_api["functions"][fn_name]
        removed_params = sorted(old_sig["all_params"] - new_sig["all_params"])
        if removed_params and not new_sig["has_kwarg"]:
            findings.append(
                f"{path}: removed parameter(s) {removed_params} from `{fn_name}`"
            )
        if new_sig["required_pos"] != old_sig["required_pos"]:
            old_prefix = old_sig["required_pos"]
            new_prefix = new_sig["required_pos"]
            if len(new_prefix) > len(old_prefix) or any(
                a != b for a, b in zip(old_prefix, new_prefix, strict=False)
            ):
                findings.append(
                    f"{path}: incompatible required positional parameters in `{fn_name}`"
                )
        new_kwonly = sorted(new_sig["kwonly_required"] - old_sig["kwonly_required"])
        if new_kwonly:
            findings.append(
                f"{path}: added required keyword-only parameter(s) {new_kwonly} to `{fn_name}`"
            )

    for cls_name, old_methods in sorted(old_api["classes"].items()):
        if cls_name not in new_api["classes"]:
            findings.append(f"{path}: removed public class `{cls_name}`")
            continue
        removed_methods = sorted(old_methods - new_api["classes"][cls_name])
        for method in removed_methods:
            findings.append(f"{path}: removed public method `{cls_name}.{method}`")

    for flag in sorted(old_api["cli_flags"] - new_api["cli_flags"]):
        findings.append(f"{path}: removed CLI flag `{flag}`")

    return findings


def detect_json_schema_breaking_changes(old_text: str, new_text: str, path: str) -> list[str]:
    """Detect removed top-level schema properties or newly added required fields."""
    try:
        old_doc = json.loads(old_text)
        new_doc = json.loads(new_text) if new_text.strip() else {}
    except (ValueError, TypeError):
        return []
    if not isinstance(old_doc, dict) or not isinstance(new_doc, dict):
        return []

    findings: list[str] = []
    old_props = set((old_doc.get("properties") or {}).keys())
    new_props = set((new_doc.get("properties") or {}).keys())
    for prop in sorted(old_props - new_props):
        findings.append(f"{path}: removed schema property `{prop}`")

    old_req = set(old_doc.get("required") or [])
    new_req = set(new_doc.get("required") or [])
    for field in sorted(new_req - old_req):
        findings.append(f"{path}: added required schema field `{field}`")
    return findings


def _git_show(repo_dir: Path, ref: str, rel_path: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "show", f"{ref}:{rel_path}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout if proc.returncode == 0 else ""


def scan_git_diff(base_ref: str, head_ref: str, repo_dir: Path) -> list[str]:
    """Scan changed/deleted Python and JSON Schema files between two git refs."""
    diff_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "diff", "--name-status", f"{base_ref}...{head_ref}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if diff_proc.returncode != 0:
        return []

    findings: list[str] = []
    for line in diff_proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, rel_path = parts[0], parts[1]
        if status.startswith("A"):
            continue
        if rel_path.endswith(".py") and not Path(rel_path).name.startswith("test_"):
            old_src = _git_show(repo_dir, base_ref, rel_path)
            new_src = "" if status.startswith("D") else _git_show(repo_dir, head_ref, rel_path)
            findings.extend(detect_python_breaking_changes(old_src, new_src, rel_path))
        elif rel_path.endswith(".schema.json"):
            old_text = _git_show(repo_dir, base_ref, rel_path)
            new_text = "" if status.startswith("D") else _git_show(repo_dir, head_ref, rel_path)
            findings.extend(detect_json_schema_breaking_changes(old_text, new_text, rel_path))
    return findings


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate PR title & detect breaking API changes.")
    parser.add_argument("--title", default="", help="PR title string to validate")
    parser.add_argument("--title-file", type=Path, default=None, help="File containing PR title")
    parser.add_argument("--body", default="", help="PR body text (checked for BREAKING CHANGE:)")
    parser.add_argument("--base", default="origin/main", help="Base git ref")
    parser.add_argument("--head", default="HEAD", help="Head git ref")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository path")
    parser.add_argument("--check-title-only", action="store_true", help="Only validate PR title")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON result to file")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    title = args.title
    if args.title_file and args.title_file.is_file():
        title = args.title_file.read_text(encoding="utf-8").splitlines()[0]

    title_res = validate_conventional_title(title)
    breaking_declared = title_res["breaking"] or bool(BREAKING_BODY_RE.search(args.body or ""))
    findings = (
        [] if args.check_title_only else scan_git_diff(args.base, args.head, args.repo.resolve())
    )
    undeclared_breaking = bool(findings) and not breaking_declared
    passed = bool(title_res["valid"]) and not undeclared_breaking

    result = {
        "passed": passed,
        "title": title_res,
        "breaking_declared": breaking_declared,
        "breaking_findings": findings,
        "undeclared_breaking": undeclared_breaking,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(result, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
