"""Deterministic read-only duplicate conformance issue-tree detector (Issue #76).

Groups open issues by normalized canonical intent key without mutating GitHub state.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from typing import Any

PREFIX_RE = re.compile(r"^\s*(?:\[[^\]]+\]\s*)+")
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
STOPWORDS = frozenset({
    "a", "an", "and", "all", "are", "as", "at", "be", "by", "for", "from",
    "in", "is", "of", "on", "or", "the", "to", "with", "via",
})
PREFIX_TAG_RE = re.compile(r"\[([^\]]+)\]")


def canonical_intent_key(title: str) -> str:
    """Normalize an issue title into a canonical intent key for duplicate grouping."""
    stripped = PREFIX_RE.sub("", title.strip()).lower()
    tokens = [t for t in NON_ALNUM_RE.split(stripped) if t and t not in STOPWORDS]
    return "-".join(tokens)


def extract_domain_tags(title: str) -> list[str]:
    return sorted({m.group(1).strip().lower() for m in PREFIX_TAG_RE.finditer(title)})


def find_duplicate_groups(issues: list[dict[str, Any]]) -> dict[str, Any]:
    """Return deterministic duplicate-intent groups (advisory only; never auto-closes)."""
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for issue in issues:
        num = issue.get("number")
        title = str(issue.get("title", "")).strip()
        if not title or num is None or str(issue.get("state", "open")).lower() != "open":
            continue
        key = canonical_intent_key(title)
        if not key:
            continue
        buckets[key].append({
            "number": int(num),
            "title": title,
            "domain_tags": extract_domain_tags(title),
            "state": str(issue.get("state", "open")),
        })

    duplicates = []
    for key in sorted(buckets):
        members = sorted(buckets[key], key=lambda item: item["number"])
        if len(members) > 1:
            duplicates.append({
                "intent_key": key,
                "canonical_candidate": members[0]["number"],
                "members": members,
                "recommended_action": "owner_disposition_required",
                "auto_close": False,
            })

    return {
        "schema_version": 1,
        "status": "advisory_report_only",
        "auto_close": False,
        "total_issues_scanned": len(issues),
        "duplicate_group_count": len(duplicates),
        "duplicate_groups": duplicates,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Duplicate Conformance Issue Report (Advisory Only)",
        "",
        f"- Scanned: `{report['total_issues_scanned']}` issue(s)",
        f"- Duplicate intent groups: `{report['duplicate_group_count']}`",
        "- Auto-close enabled: `false` (owner disposition required)",
        "",
    ]
    if not report["duplicate_groups"]:
        lines.append("No duplicate canonical intent groups detected.")
        return "\n".join(lines) + "\n"
    for grp in report["duplicate_groups"]:
        nums = ", ".join(f"#{m['number']}" for m in grp["members"])
        lines.append(f"## `{grp['intent_key']}` (canonical candidate: #{grp['canonical_candidate']})")
        lines.append(f"- Members: {nums}")
        for m in grp["members"]:
            lines.append(f"  - #{m['number']}: {m['title']}")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Detect duplicate conformance issue trees (read-only).")
    parser.add_argument("--input", type=Path, default=None, help="JSON file of issues (defaults to stdin)")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)

    raw = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
    issues = json.loads(raw) if raw.strip() else []
    if not isinstance(issues, list):
        raise SystemExit("Expected JSON array of issue objects")
    report = find_duplicate_groups(issues)
    if args.format == "markdown":
        sys.stdout.write(render_markdown(report))
    else:
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
