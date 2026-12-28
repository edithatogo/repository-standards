#!/usr/bin/env python3
"""Deterministic read-only stale issue and pull request audit.

Pure stdlib Python tool supporting offline fixture evaluation (--fixture-json)
and live GitHub REST API mode (--repo). Strictly read-only: never modifies,
labels, comments on, or closes any issue or pull request.

Classification categories:
- keep_exempt_label: carries an exempt governance/hold label.
- keep_recent: last update timestamp is strictly newer than stale_days.
- review_missing_timestamp: updated_at is missing or unparseable (fail-closed).
- stale_candidate_pr: open PR inactive >= stale_days with no exempt label.
- stale_candidate_issue: open issue inactive >= stale_days with no exempt label.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

from _github_api import (
    DEFAULT_API_BASE,
    DEFAULT_TIMEOUT_SECONDS,
    GitHubAPIClient,
    GitHubAPIError,
    redact_secrets,
    resolve_github_token,
    validate_repo_slug,
)

SCHEMA_VERSION = "1.0"
DEFAULT_STALE_DAYS = 90
DEFAULT_MAX_PAGES = 20
DEFAULT_EXEMPT_LABELS: frozenset[str] = frozenset(
    {
        "conformance",
        "do-not-merge",
        "external-hold",
        "frontier",
        "hold",
        "manual-review",
        "pinned",
        "scientific-hold",
        "security",
    }
)
CLASSIFICATIONS: tuple[str, ...] = (
    "keep_exempt_label",
    "keep_recent",
    "review_missing_timestamp",
    "stale_candidate_pr",
    "stale_candidate_issue",
)


@dataclass(frozen=True)
class ItemInput:
    number: int
    kind: str  # "issue" or "pr"
    title: str
    updated_at: str | None
    labels: tuple[str, ...]
    draft: bool = False


@dataclass(frozen=True)
class ItemAuditRecord:
    number: int
    kind: str
    title: str
    updated_at: str | None
    age_days: float | None
    labels: tuple[str, ...]
    draft: bool
    classification: str
    reason: str


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _escape_md(text: str) -> str:
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def normalize_api_item(raw: Mapping[str, Any]) -> ItemInput:
    number = raw.get("number")
    if type(number) is not int or number <= 0:
        raise ValueError(f"Invalid issue/PR number: {number!r}")
    is_pr = "pull_request" in raw and isinstance(raw.get("pull_request"), Mapping)
    labels_raw = raw.get("labels") or []
    labels: list[str] = []
    if isinstance(labels_raw, list):
        for entry in labels_raw:
            if isinstance(entry, str) and entry.strip():
                labels.append(entry.strip())
            elif isinstance(entry, Mapping):
                name = entry.get("name")
                if isinstance(name, str) and name.strip():
                    labels.append(name.strip())
    title = raw.get("title")
    return ItemInput(
        number=number,
        kind="pr" if is_pr else "issue",
        title=title.strip() if isinstance(title, str) else "",
        updated_at=raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
        labels=tuple(sorted(set(labels))),
        draft=bool(raw.get("draft")) if is_pr else False,
    )


def classify_item(
    item: ItemInput,
    *,
    now: datetime,
    stale_days: int = DEFAULT_STALE_DAYS,
    exempt_labels: frozenset[str] = DEFAULT_EXEMPT_LABELS,
) -> ItemAuditRecord:
    if item.kind not in {"issue", "pr"}:
        raise ValueError(f"Unsupported item kind: {item.kind!r}")
    if stale_days < 1:
        raise ValueError("stale_days must be >= 1")

    lower_exempt = {lbl.lower() for lbl in exempt_labels}
    matched_exempt = sorted(lbl for lbl in item.labels if lbl.lower() in lower_exempt)
    updated_dt = _parse_iso_utc(item.updated_at)
    age_days: float | None = None
    if updated_dt is not None:
        age_days = max(0.0, (now.astimezone(timezone.utc) - updated_dt).total_seconds() / 86400.0)

    if matched_exempt:
        return ItemAuditRecord(
            number=item.number,
            kind=item.kind,
            title=item.title,
            updated_at=item.updated_at,
            age_days=round(age_days, 2) if age_days is not None else None,
            labels=item.labels,
            draft=item.draft,
            classification="keep_exempt_label",
            reason=f"exempt label(s): {', '.join(matched_exempt)}",
        )

    if age_days is None:
        return ItemAuditRecord(
            number=item.number,
            kind=item.kind,
            title=item.title,
            updated_at=item.updated_at,
            age_days=None,
            labels=item.labels,
            draft=item.draft,
            classification="review_missing_timestamp",
            reason="missing or unparseable updated_at timestamp (fail-closed)",
        )

    if age_days < stale_days:
        return ItemAuditRecord(
            number=item.number,
            kind=item.kind,
            title=item.title,
            updated_at=item.updated_at,
            age_days=round(age_days, 2),
            labels=item.labels,
            draft=item.draft,
            classification="keep_recent",
            reason=f"inactive {age_days:.2f}d < threshold {stale_days}d",
        )

    classification = "stale_candidate_pr" if item.kind == "pr" else "stale_candidate_issue"
    return ItemAuditRecord(
        number=item.number,
        kind=item.kind,
        title=item.title,
        updated_at=item.updated_at,
        age_days=round(age_days, 2),
        labels=item.labels,
        draft=item.draft,
        classification=classification,
        reason=f"inactive {age_days:.2f}d >= threshold {stale_days}d with no exempt label",
    )


def evaluate_items(
    items: Sequence[ItemInput],
    *,
    repo: str,
    now: datetime,
    stale_days: int = DEFAULT_STALE_DAYS,
    exempt_labels: frozenset[str] = DEFAULT_EXEMPT_LABELS,
) -> dict[str, Any]:
    records = sorted(
        (
            classify_item(item, now=now, stale_days=stale_days, exempt_labels=exempt_labels)
            for item in items
        ),
        key=lambda rec: (rec.kind, rec.number),
    )
    counts = {category: 0 for category in CLASSIFICATIONS}
    for rec in records:
        counts[rec.classification] += 1
    stale_candidates = [
        asdict(rec)
        for rec in records
        if rec.classification in {"stale_candidate_issue", "stale_candidate_pr"}
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "read_only_audit",
        "repo": repo,
        "evaluated_at": now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "stale_days": stale_days,
        "exempt_labels": sorted(exempt_labels),
        "total_open_items": len(records),
        "counts": counts,
        "stale_candidates": stale_candidates,
        "items": [asdict(rec) for rec in records],
    }


def render_markdown(report: Mapping[str, Any]) -> str:
    lines = [
        f"# Stale Issue and PR Audit: `{_escape_md(str(report['repo']))}`",
        "",
        f"- Mode: `{report['mode']}` (zero mutations performed)",
        f"- Evaluated at: `{report['evaluated_at']}`",
        f"- Threshold: `{report['stale_days']}` days",
        f"- Total open items: `{report['total_open_items']}`",
        "",
        "## Summary",
        "",
        "| Classification | Count |",
        "| --- | ---: |",
    ]
    counts = report["counts"]
    for category in CLASSIFICATIONS:
        lines.append(f"| `{category}` | {counts[category]} |")

    candidates = report["stale_candidates"]
    lines.extend(["", f"## Stale Candidates ({len(candidates)})", ""])
    if candidates:
        lines.append("| # | Kind | Age (days) | Labels | Title |")
        lines.append("| ---: | --- | ---: | --- | --- |")
        for rec in candidates:
            labels = ", ".join(rec["labels"]) or "-"
            age = "unknown" if rec["age_days"] is None else f"{rec['age_days']:.1f}"
            lines.append(
                f"| #{rec['number']} | `{rec['kind']}` | {age} | "
                f"{_escape_md(labels)} | {_escape_md(rec['title'])} |"
            )
    else:
        lines.append("No stale issues or PRs exceed the configured threshold.")
    return "\n".join(lines) + "\n"


def _load_fixture(path: Path) -> tuple[str, datetime, list[ItemInput]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("Fixture JSON must be an object")
    repo = str(payload.get("repo") or "fixture/repo")
    now = _parse_iso_utc(payload.get("now"))
    if now is None:
        raise ValueError("Fixture JSON must provide an ISO-8601 'now' timestamp")
    raw_items = payload.get("items")
    if not isinstance(raw_items, list):
        raise ValueError("Fixture JSON 'items' must be a list")
    items = [normalize_api_item(entry) for entry in raw_items if isinstance(entry, Mapping)]
    return repo, now, items


def _fetch_open_items(repo: str, api_base: str, token: str) -> list[ItemInput]:
    validate_repo_slug(repo)
    client = GitHubAPIClient(api_base=api_base, token=token, timeout=DEFAULT_TIMEOUT_SECONDS)
    raw_items = client.get_paginated(
        f"/repos/{repo}/issues?state=open&per_page=100",
        max_pages=DEFAULT_MAX_PAGES,
    )
    return [normalize_api_item(entry) for entry in raw_items]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--repo", help="GitHub repository slug (owner/repo)")
    source.add_argument("--fixture-json", type=Path, help="Offline fixture JSON path")
    parser.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)
    parser.add_argument("--api-base", default=DEFAULT_API_BASE)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--markdown-out", type=Path, default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.stale_days < 1:
        print("ERROR: --stale-days must be >= 1", file=sys.stderr)
        return 2
    token = ""
    try:
        if args.fixture_json is not None:
            repo, now, items = _load_fixture(args.fixture_json)
        else:
            token = resolve_github_token()
            if not token:
                print("ERROR: missing GitHub token in GH_TOKEN/GITHUB_TOKEN", file=sys.stderr)
                return 2
            repo = args.repo
            now = datetime.now(timezone.utc)
            items = _fetch_open_items(repo, args.api_base, token)
        report = evaluate_items(items, repo=repo, now=now, stale_days=args.stale_days)
        markdown = render_markdown(report)
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if args.markdown_out is not None:
            args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
            args.markdown_out.write_text(markdown, encoding="utf-8")
        if args.json_out is None and args.markdown_out is None:
            print(markdown, end="")
        return 0
    except (GitHubAPIError, OSError, ValueError) as exc:
        print(f"ERROR: {redact_secrets(str(exc), token)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
