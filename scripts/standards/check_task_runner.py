"""Verify uniform 5-target task runner contract (fmt, lint, test, build, check)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

REQUIRED_TARGETS = ("fmt", "lint", "test", "build", "check")
JUST_RECIPE_RE = re.compile(r"(?m)^([a-z][a-z0-9_-]*)(?:\s+[^:=]+)?\s*:(?!=)")
MAKE_TARGET_RE = re.compile(r"(?m)^([a-z][a-z0-9_-]*)\s*:")

STARTER_JUSTFILES = {
    "python": (
        "default: check\n\n"
        "fmt:\n    uv run ruff format .\n\n"
        "lint:\n    uv run ruff check .\n\n"
        "test:\n    uv run pytest\n\n"
        "build:\n    uv build\n\n"
        "check: fmt lint test build\n"
    ),
    "rust": (
        "default: check\n\n"
        "fmt:\n    cargo fmt --all -- --check\n\n"
        "lint:\n    cargo clippy --all-targets -- -D warnings\n\n"
        "test:\n    cargo test\n\n"
        "build:\n    cargo build --release\n\n"
        "check: fmt lint test build\n"
    ),
    "node": (
        "default: check\n\n"
        "fmt:\n    pnpm exec biome format .\n\n"
        "lint:\n    pnpm exec biome check .\n\n"
        "test:\n    pnpm test\n\n"
        "build:\n    pnpm build\n\n"
        "check: fmt lint test build\n"
    ),
    "julia": (
        "default: check\n\n"
        "fmt:\n    @echo 'format manually or with JuliaFormatter'\n\n"
        "lint:\n    @echo 'lint placeholder'\n\n"
        "test:\n    julia --project=. -e 'using Pkg; Pkg.test()'\n\n"
        "build:\n    julia --project=. -e 'using Pkg; Pkg.precompile()'\n\n"
        "check: fmt lint test build\n"
    ),
}


def parse_task_targets(repo_dir: Path) -> tuple[str | None, set[str]]:
    """Parse recipe/target names from justfile or Makefile."""
    for name in ("justfile", "Justfile"):
        path = repo_dir / name
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            return name, set(JUST_RECIPE_RE.findall(text))
    makefile = repo_dir / "Makefile"
    if makefile.is_file():
        text = makefile.read_text(encoding="utf-8", errors="replace")
        return "Makefile", set(MAKE_TARGET_RE.findall(text))
    return None, set()


def render_starter_justfile(ecosystem: str) -> str:
    """Return a minimal 5-target starter justfile for the given ecosystem."""
    return STARTER_JUSTFILES.get(ecosystem, STARTER_JUSTFILES["python"])


def _detect_ecosystem(repo_dir: Path) -> str:
    if (repo_dir / "pyproject.toml").is_file():
        return "python"
    if (repo_dir / "Cargo.toml").is_file():
        return "rust"
    if (repo_dir / "package.json").is_file():
        return "node"
    if (repo_dir / "Project.toml").is_file():
        return "julia"
    return "python"


def check_task_runner(repo_dir: Path) -> dict[str, Any]:
    """Check whether repo exposes all 5 standard task targets."""
    runner, present = parse_task_targets(repo_dir)
    missing = [target for target in REQUIRED_TARGETS if target not in present]
    return {
        "repo": str(repo_dir),
        "runner": runner,
        "present_targets": sorted(present & set(REQUIRED_TARGETS)),
        "missing_targets": missing,
        "passed": len(missing) == 0,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check 5-target task runner contract.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository directory")
    parser.add_argument("--scaffold", action="store_true", help="Print or write starter justfile")
    parser.add_argument("--apply", action="store_true", help="Write starter justfile if missing")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_dir = args.repo.resolve()
    report = check_task_runner(repo_dir)
    if args.scaffold and report["runner"] is None:
        content = render_starter_justfile(_detect_ecosystem(repo_dir))
        if args.apply:
            (repo_dir / "justfile").write_text(content, encoding="utf-8")
            report = check_task_runner(repo_dir)
            report["scaffolded"] = True
        else:
            report["scaffold_preview"] = content
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
