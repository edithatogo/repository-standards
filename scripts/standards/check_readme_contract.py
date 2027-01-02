"""Deterministic README section contract checker matching repository product metadata."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "installation": re.compile(r"^#{1,3}\s+(installation|install|setup)\b", re.IGNORECASE | re.MULTILINE),
    "usage": re.compile(r"^#{1,3}\s+(usage|quick ?start|getting started)\b", re.IGNORECASE | re.MULTILINE),
    "development": re.compile(r"^#{1,3}\s+(development|developing|contributing)\b", re.IGNORECASE | re.MULTILINE),
    "security": re.compile(r"^#{1,3}\s+security\b", re.IGNORECASE | re.MULTILINE),
    "license": re.compile(r"^#{1,3}\s+licen[cs]e\b", re.IGNORECASE | re.MULTILINE),
    "citation": re.compile(r"^#{1,3}\s+(citation|citing)\b", re.IGNORECASE | re.MULTILINE),
}
DEFAULT_REQUIRED_SECTIONS = tuple(SECTION_PATTERNS.keys())


def check_readme_text(
    text: str,
    required_sections: tuple[str, ...] = DEFAULT_REQUIRED_SECTIONS,
) -> dict[str, Any]:
    """Check README Markdown text for required section headings."""
    present: list[str] = []
    missing: list[str] = []
    for section in required_sections:
        pattern = SECTION_PATTERNS.get(section)
        if pattern and pattern.search(text or ""):
            present.append(section)
        else:
            missing.append(section)
    return {
        "present_sections": present,
        "missing_sections": missing,
        "passed": len(missing) == 0,
    }


def check_repo_readme(
    repo_dir: Path,
    required_sections: tuple[str, ...] = DEFAULT_REQUIRED_SECTIONS,
) -> dict[str, Any]:
    """Check root README.md in repo_dir."""
    readme_path = repo_dir / "README.md"
    if not readme_path.is_file():
        return {
            "repo": str(repo_dir),
            "has_readme": False,
            "present_sections": [],
            "missing_sections": list(required_sections),
            "passed": False,
        }
    res = check_readme_text(
        readme_path.read_text(encoding="utf-8", errors="replace"),
        required_sections=required_sections,
    )
    return {"repo": str(repo_dir), "has_readme": True, **res}


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check README required section headings.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository directory")
    parser.add_argument(
        "--required-section",
        action="append",
        default=[],
        choices=sorted(SECTION_PATTERNS.keys()),
        help="Required README section heading (repeatable; defaults to all sections)",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    required = tuple(args.required_section) if args.required_section else DEFAULT_REQUIRED_SECTIONS
    report = check_repo_readme(args.repo.resolve(), required_sections=required)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
