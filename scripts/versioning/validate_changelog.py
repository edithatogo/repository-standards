"""Anti-hallucination validator for agent-enriched release changelogs."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SHA_TOKEN_RE = re.compile(r"\b[0-9a-f]{7,40}\b")
BACKTICK_RE = re.compile(r"`([^`\n]{2,80})`")
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_./-]*$")


def extract_candidate_shas(text: str) -> set[str]:
    """Return hex tokens that look like git commit SHAs (contain at least one digit)."""
    return {
        tok
        for tok in SHA_TOKEN_RE.findall((text or "").lower())
        if any(ch.isdigit() for ch in tok)
    }


def extract_backtick_symbols(text: str) -> set[str]:
    """Return backticked identifiers or relative paths from markdown text."""
    symbols: set[str] = set()
    for token in BACKTICK_RE.findall(text or ""):
        cleaned = token.strip().rstrip("()")
        if IDENT_RE.match(cleaned) and not extract_candidate_shas(cleaned):
            symbols.add(cleaned)
    return symbols


def verify_changelog_grounding(
    summary_md: str,
    valid_shas: set[str],
    valid_corpus: str,
) -> tuple[bool, list[str]]:
    """Verify every referenced commit SHA and backticked symbol exists in git history."""
    issues: list[str] = []
    lower_shas = {sha.lower() for sha in valid_shas if sha}
    lower_corpus = (valid_corpus or "").lower()

    for sha in sorted(extract_candidate_shas(summary_md)):
        if not any(full.startswith(sha) for full in lower_shas):
            issues.append(f"ungrounded commit SHA: `{sha}`")

    for symbol in sorted(extract_backtick_symbols(summary_md)):
        if symbol.lower() not in lower_corpus:
            issues.append(f"ungrounded symbol or path: `{symbol}`")

    return len(issues) == 0, issues


def collect_git_grounding(
    repo_dir: Path,
    prev_tag: str,
    head_ref: str = "HEAD",
) -> tuple[set[str], str]:
    """Collect commit SHAs, messages, changed paths, and diff text for a git range."""
    rev_range = f"{prev_tag}..{head_ref}" if prev_tag else head_ref
    log_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "log", "--format=%H%n%B", rev_range],
        capture_output=True,
        text=True,
        check=False,
    )
    sha_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "log", "--format=%H", rev_range],
        capture_output=True,
        text=True,
        check=False,
    )
    files_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "log", "--name-only", "--format=", rev_range],
        capture_output=True,
        text=True,
        check=False,
    )
    valid_shas = {line.strip().lower() for line in sha_proc.stdout.splitlines() if line.strip()}
    corpus = f"{log_proc.stdout}\n{files_proc.stdout}"
    return valid_shas, corpus


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify changelog summary grounding against git log")
    parser.add_argument("--summary", type=Path, required=True, help="Path to generated summary md")
    parser.add_argument("--prev-tag", default="", help="Previous SemVer tag (empty = full history)")
    parser.add_argument("--head", default="HEAD", help="Head git ref")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository path")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional JSON output path")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if not args.summary.is_file():
        print(f"ERROR: summary file not found: {args.summary}", file=sys.stderr)
        return 2
    summary_md = args.summary.read_text(encoding="utf-8")
    valid_shas, corpus = collect_git_grounding(args.repo.resolve(), args.prev_tag, args.head)
    ok, issues = verify_changelog_grounding(summary_md, valid_shas, corpus)
    payload = {"grounded": ok, "issues": issues, "valid_sha_count": len(valid_shas)}
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
