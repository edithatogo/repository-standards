#!/usr/bin/env python3
"""Deterministic, strictly additive GitHub issue label triage.

Pure stdlib Python classifier with zero LLM calls. Never modifies issue
titles, bodies, or open/closed state; only creates missing taxonomy labels
and adds missing labels idempotently when --apply is passed.

Taxonomy rules (evaluated deterministically on issue titles):
- "[Scorecard]" -> scorecard
- "[Conformance]" -> conformance
- "[Tooling]" -> tooling
- "[Typesetting standards]" -> conformance, documentation
  (+ dependencies when title mentions dependency/dependencies/renovate/dependabot)
- "[Repository product metadata]" -> conformance
  (+ documentation when title outside the bracket mentions readme/citation/metadata)
- "[Continuous conformance]" / "[Assurance]" -> conformance
  (+ documentation when title mentions citation/community health)
- "[Innovation]" -> conformance, tooling
- "[Provider rollout]" -> conformance, tooling
  (+ dependencies when title mentions renovate/dependabot)
- "Scientific ecosystem alignment" -> conformance
- "shared reasoning boundaries" / "rcagent" / "scanner qualification" -> frontier, tooling
- word-boundary regex \bF0[1-7]\b -> frontier
- "Dependency Dashboard" -> dependencies
- external-hold markers ("offline runner", "fork issues disabled",
  "owner and CI holds", "blocked GitHub action", "Enrol public") -> external-hold
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import socket
import sys
from typing import Any, Callable, Mapping, Sequence
import urllib.error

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
_HTTP_TIMEOUT_S = DEFAULT_TIMEOUT_SECONDS


@dataclass(frozen=True)
class LabelSpec:
    name: str
    color: str
    description: str


TAXONOMY_LABELS: Mapping[str, LabelSpec] = {
    "scorecard": LabelSpec(
        name="scorecard",
        color="1d76db",
        description="OpenSSF Scorecard finding or remediation",
    ),
    "conformance": LabelSpec(
        name="conformance",
        color="0e8a16",
        description="Estate conformance standard or audit tracking",
    ),
    "tooling": LabelSpec(
        name="tooling",
        color="5319e7",
        description="Shared CI, lint, or repository tooling",
    ),
    "documentation": LabelSpec(
        name="documentation",
        color="0075ca",
        description="Improvements or additions to documentation",
    ),
    "frontier": LabelSpec(
        name="frontier",
        color="006b75",
        description="Frontier programme track (F01-F07)",
    ),
    "dependencies": LabelSpec(
        name="dependencies",
        color="0366d6",
        description="Dependency updates and Renovate dashboard",
    ),
    "external-hold": LabelSpec(
        name="external-hold",
        color="d93f0b",
        description="Blocked by external runner, fork, owner, or upstream CI hold",
    ),
}

EXTERNAL_HOLD_MARKERS: tuple[str, ...] = (
    "offline runner",
    "fork issues disabled",
    "owner and CI holds",
    "blocked GitHub action",
    "Enrol public",
)

FRONTIER_TOOLING_MARKERS: tuple[str, ...] = (
    "shared reasoning boundaries",
    "rcagent",
    "scanner qualification",
)

_SCORECARD_RE = re.compile(r"\[scorecard\]", re.IGNORECASE)
_CONFORMANCE_RE = re.compile(r"\[conformance\]", re.IGNORECASE)
_TOOLING_RE = re.compile(r"\[tooling\]", re.IGNORECASE)
_TYPESETTING_STANDARDS_RE = re.compile(r"\[typesetting\s+standards\]", re.IGNORECASE)
_TYPESETTING_DEPS_RE = re.compile(
    r"\b(?:dependenc(?:y|ies)|renovate|dependabot)\b",
    re.IGNORECASE,
)
_REPO_PRODUCT_METADATA_RE = re.compile(r"\[repository\s+product\s+metadata\]", re.IGNORECASE)
_REPO_METADATA_DOCS_RE = re.compile(r"\b(?:readmes?|citations?|metadata)\b", re.IGNORECASE)
_CONTINUOUS_CONFORMANCE_RE = re.compile(r"\[continuous\s+conformance\]", re.IGNORECASE)
_ASSURANCE_RE = re.compile(r"\[assurance\]", re.IGNORECASE)
_ASSURANCE_DOCS_RE = re.compile(r"\b(?:citations?|community\s+health)\b", re.IGNORECASE)
_INNOVATION_RE = re.compile(r"\[innovation\]", re.IGNORECASE)
_PROVIDER_ROLLOUT_RE = re.compile(r"\[provider\s+rollout\]", re.IGNORECASE)
_PROVIDER_DEPS_RE = re.compile(r"\b(?:renovate|dependabot)\b", re.IGNORECASE)
_SCIENTIFIC_ECOSYSTEM_RE = re.compile(
    r"\bscientific\s+ecosystem\s+alignment\b",
    re.IGNORECASE,
)
_FRONTIER_TOOLING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (
        marker,
        re.compile(
            r"\b" + r"\s+".join(re.escape(part) for part in marker.split()) + r"\b",
            re.IGNORECASE,
        ),
    )
    for marker in FRONTIER_TOOLING_MARKERS
)
_FRONTIER_RE = re.compile(r"\bF0[1-7]\b")
_DEPENDENCY_DASHBOARD_RE = re.compile(r"dependency\s+dashboard", re.IGNORECASE)
_EXTERNAL_HOLD_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (marker, re.compile(re.escape(marker), re.IGNORECASE))
    for marker in EXTERNAL_HOLD_MARKERS
)


@dataclass(frozen=True)
class IssueInput:
    number: int
    title: str
    state: str = "open"
    labels: tuple[str, ...] = ()
    is_pull_request: bool = False


@dataclass(frozen=True)
class IssueTriageRecord:
    number: int
    title: str
    state: str
    existing_labels: tuple[str, ...]
    matched_labels: tuple[str, ...]
    matched_rules: tuple[str, ...]
    missing_labels: tuple[str, ...]
    action: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["existing_labels"] = list(self.existing_labels)
        payload["matched_labels"] = list(self.matched_labels)
        payload["matched_rules"] = list(self.matched_rules)
        payload["missing_labels"] = list(self.missing_labels)
        return payload


def parse_issue_number(raw: str | int | None) -> int | None:
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise ValueError("issue number must be a positive integer")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        if not re.fullmatch(r"\d+", text):
            raise ValueError(f"Invalid issue number: {raw!r}")
        value = int(text)
    else:
        raise ValueError(f"Invalid issue number: {raw!r}")
    if value <= 0:
        raise ValueError(f"Issue number must be positive: {value}")
    return value


def classify_title(title: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return deterministic (labels, matched_rules) for an issue title."""
    if not isinstance(title, str):
        return (), ()
    labels: list[str] = []
    rules: list[str] = []

    if _SCORECARD_RE.search(title):
        labels.append("scorecard")
        rules.append("bracket:[Scorecard]")
    if _CONFORMANCE_RE.search(title):
        labels.append("conformance")
        rules.append("bracket:[Conformance]")
    if _TOOLING_RE.search(title):
        labels.append("tooling")
        rules.append("bracket:[Tooling]")
    if _TYPESETTING_STANDARDS_RE.search(title):
        labels.extend(["conformance", "documentation"])
        rules.append("bracket:[Typesetting standards]")
        remainder = _TYPESETTING_STANDARDS_RE.sub(" ", title)
        if _TYPESETTING_DEPS_RE.search(remainder):
            labels.append("dependencies")
            rules.append("modifier:typesetting-dependencies")
    if _REPO_PRODUCT_METADATA_RE.search(title):
        labels.append("conformance")
        rules.append("bracket:[Repository product metadata]")
        remainder = _REPO_PRODUCT_METADATA_RE.sub(" ", title)
        if _REPO_METADATA_DOCS_RE.search(remainder):
            labels.append("documentation")
            rules.append("modifier:metadata-documentation")
    assurance_or_continuous = False
    if _CONTINUOUS_CONFORMANCE_RE.search(title):
        labels.append("conformance")
        rules.append("bracket:[Continuous conformance]")
        assurance_or_continuous = True
    if _ASSURANCE_RE.search(title):
        labels.append("conformance")
        rules.append("bracket:[Assurance]")
        assurance_or_continuous = True
    if assurance_or_continuous:
        remainder = _ASSURANCE_RE.sub(" ", _CONTINUOUS_CONFORMANCE_RE.sub(" ", title))
        if _ASSURANCE_DOCS_RE.search(remainder):
            labels.append("documentation")
            rules.append("modifier:assurance-documentation")
    if _INNOVATION_RE.search(title):
        labels.extend(["conformance", "tooling"])
        rules.append("bracket:[Innovation]")
    if _PROVIDER_ROLLOUT_RE.search(title):
        labels.extend(["conformance", "tooling"])
        rules.append("bracket:[Provider rollout]")
        remainder = _PROVIDER_ROLLOUT_RE.sub(" ", title)
        if _PROVIDER_DEPS_RE.search(remainder):
            labels.append("dependencies")
            rules.append("modifier:provider-dependencies")
    if _SCIENTIFIC_ECOSYSTEM_RE.search(title):
        labels.append("conformance")
        rules.append("phrase:Scientific ecosystem alignment")
    frontier_tooling_hits = [
        marker for marker, pattern in _FRONTIER_TOOLING_PATTERNS if pattern.search(title)
    ]
    if frontier_tooling_hits:
        labels.extend(["frontier", "tooling"])
        for marker in frontier_tooling_hits:
            rules.append(f"frontier-tooling:{marker}")
    if _FRONTIER_RE.search(title):
        labels.append("frontier")
        rules.append("token:F01-F07")
    if _DEPENDENCY_DASHBOARD_RE.search(title):
        labels.append("dependencies")
        rules.append("phrase:Dependency Dashboard")

    hold_hits = [
        marker for marker, pattern in _EXTERNAL_HOLD_PATTERNS if pattern.search(title)
    ]
    if hold_hits:
        labels.append("external-hold")
        for marker in hold_hits:
            rules.append(f"external-hold:{marker}")

    return tuple(sorted(set(labels))), tuple(rules)


def evaluate_issue(issue: IssueInput) -> IssueTriageRecord:
    if issue.is_pull_request:
        return IssueTriageRecord(
            number=issue.number,
            title=issue.title,
            state=issue.state,
            existing_labels=tuple(sorted(issue.labels)),
            matched_labels=(),
            matched_rules=(),
            missing_labels=(),
            action="skipped_pull_request",
        )
    if issue.state.lower() != "open":
        return IssueTriageRecord(
            number=issue.number,
            title=issue.title,
            state=issue.state,
            existing_labels=tuple(sorted(issue.labels)),
            matched_labels=(),
            matched_rules=(),
            missing_labels=(),
            action="skipped_closed",
        )

    matched_labels, matched_rules = classify_title(issue.title)
    existing_lower = {label.lower() for label in issue.labels}
    missing = tuple(label for label in matched_labels if label.lower() not in existing_lower)

    if not matched_labels:
        action = "no_match"
    elif not missing:
        action = "already_labeled"
    else:
        action = "add_labels"

    return IssueTriageRecord(
        number=issue.number,
        title=issue.title,
        state=issue.state,
        existing_labels=tuple(sorted(issue.labels)),
        matched_labels=matched_labels,
        matched_rules=matched_rules,
        missing_labels=missing,
        action=action,
    )


def plan_triage(
    issues: Sequence[IssueInput],
    existing_repo_labels: Sequence[str],
) -> tuple[list[IssueTriageRecord], list[str]]:
    records = [evaluate_issue(issue) for issue in sorted(issues, key=lambda i: i.number)]
    needed_labels: set[str] = set()
    for rec in records:
        if rec.action == "add_labels":
            needed_labels.update(rec.missing_labels)
    existing_lower = {lbl.lower() for lbl in existing_repo_labels}
    labels_to_create = sorted(
        lbl for lbl in needed_labels if lbl in TAXONOMY_LABELS and lbl.lower() not in existing_lower
    )
    return records, labels_to_create


def _escape_md(text: str) -> str:
    cleaned = re.sub(r"[\r\n\t]+", " ", text)
    return cleaned.replace("|", "\\|").replace("`", "\\`").replace("<", "&lt;").replace(">", "&gt;")


def render_markdown(report: Mapping[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        f"# Issue Label Triage: `{report['repository']}`",
        "",
        f"- **Mode:** `{report['mode']}` (apply=`{report['apply']}`)",
        f"- **Issues inspected:** `{counts['inspected']}` (skipped PRs: `{counts['skipped_pull_request']}`, skipped closed: `{counts['skipped_closed']}`)",
        f"- **Needs labels:** `{counts['add_labels']}`",
        f"- **Already labeled:** `{counts['already_labeled']}`",
        f"- **No taxonomy match:** `{counts['no_match']}`",
        f"- **Missing taxonomy labels to create:** `{len(report['labels_to_create'])}`",
        "",
    ]

    actionable = [item for item in report["issues"] if item["action"] == "add_labels"]
    if actionable:
        lines.extend(
            [
                f"## Issues Requiring Additive Labels ({len(actionable)})",
                "",
                "| Issue | Title | Missing Labels | Rules |",
                "| ---: | --- | --- | --- |",
            ]
        )
        for item in actionable:
            missing_str = ", ".join(f"`{lbl}`" for lbl in item["missing_labels"])
            rules_str = ", ".join(f"`{_escape_md(r)}`" for r in item["matched_rules"])
            lines.append(
                f"| #{item['number']} | {_escape_md(item['title'])} | {missing_str} | {rules_str} |"
            )
    else:
        lines.append("All matched open issues already carry their deterministic taxonomy labels.")

    if report["created_labels"]:
        lines.extend(["", "## Created Taxonomy Labels", ""])
        for lbl in report["created_labels"]:
            lines.append(f"- `{lbl}`")

    if report["applied"]:
        lines.extend(["", f"## Applied Label Additions ({len(report['applied'])})", ""])
        for entry in report["applied"]:
            added = ", ".join(f"`{lbl}`" for lbl in entry["added_labels"])
            lines.append(f"- #{entry['number']}: {added} (`{entry['status']}`)")

    if report["errors"]:
        lines.extend(["", f"## Errors ({len(report['errors'])})", ""])
        for err in report["errors"]:
            lines.append(
                f"- `{_escape_md(str(err.get('target', '')))}`: {_escape_md(str(err.get('error', '')))}"
            )

    lines.append("")
    return "\n".join(lines)


def _extract_label_names(raw_labels: Any) -> tuple[str, ...]:
    if not isinstance(raw_labels, list):
        return ()
    names: list[str] = []
    for item in raw_labels:
        if isinstance(item, str) and item.strip():
            names.append(item.strip())
        elif isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip():
            names.append(item["name"].strip())
    return tuple(sorted(set(names)))


def _parse_issue_dict(raw: Mapping[str, Any]) -> IssueInput:
    return IssueInput(
        number=int(raw["number"]),
        title=str(raw.get("title") or ""),
        state=str(raw.get("state") or "open"),
        labels=_extract_label_names(raw.get("labels", [])),
        is_pull_request=bool(raw.get("is_pull_request") or "pull_request" in raw),
    )


class GitHubIssueClient:
    """GitHub REST client for additive label triage backed by ``_github_api``."""

    def __init__(
        self,
        repo: str,
        token: str | None = None,
        api_base: str = DEFAULT_API_BASE,
        *,
        opener: Callable[..., Any] | None = None,
        sleep: Callable[[float], Any] | None = None,
    ) -> None:
        self.repo = validate_repo_slug(repo)
        self._token = token
        self.api_base = api_base.rstrip("/")
        self._api = GitHubAPIClient(
            token=token,
            api_base=self.api_base,
            timeout=_HTTP_TIMEOUT_S,
            user_agent="repository-standards-issue-label-triage",
            opener=opener,
            sleep=sleep,
        )

    def _headers(self) -> dict[str, str]:
        return self._api.headers()

    def _request_json(
        self,
        url: str,
        *,
        method: str = "GET",
        payload: Mapping[str, Any] | None = None,
    ) -> tuple[Any, dict[str, str]]:
        return self._api.request_json(method, url, payload=payload, return_headers=True)

    def _get_paginated(self, path: str) -> list[dict[str, Any]]:
        return self._api.get_paginated(path, page_fetcher=self._request_json)

    def list_repo_labels(self) -> list[str]:
        raw_labels = self._get_paginated(f"/repos/{self.repo}/labels?per_page=100")
        return sorted(
            {
                str(item["name"])
                for item in raw_labels
                if isinstance(item.get("name"), str) and item["name"].strip()
            }
        )

    def get_issue(self, number: int) -> IssueInput:
        data, _ = self._request_json(f"{self.api_base}/repos/{self.repo}/issues/{number}")
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected payload for issue #{number}")
        return _parse_issue_dict(data)

    def list_open_issues(self) -> list[IssueInput]:
        raw_issues = self._get_paginated(f"/repos/{self.repo}/issues?state=open&per_page=100")
        return [_parse_issue_dict(item) for item in raw_issues]

    def create_label(self, spec: LabelSpec) -> bool:
        """Create label; return True if created, False if already exists (HTTP 422)."""
        try:
            self._request_json(
                f"{self.api_base}/repos/{self.repo}/labels",
                method="POST",
                payload={
                    "name": spec.name,
                    "color": spec.color,
                    "description": spec.description,
                },
            )
            return True
        except GitHubAPIError as exc:
            if exc.status == 422:
                return False
            raise
        except urllib.error.HTTPError as exc:
            if exc.code == 422:
                return False
            raise

    def add_labels(self, issue_number: int, labels: Sequence[str]) -> None:
        """Strictly additive POST /issues/{number}/labels (never replaces or removes)."""
        if not labels:
            return
        self._request_json(
            f"{self.api_base}/repos/{self.repo}/issues/{issue_number}/labels",
            method="POST",
            payload={"labels": list(labels)},
        )


def load_fixture(path: Path) -> tuple[str, list[IssueInput], list[str]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Fixture JSON root must be an object")
    repository = str(raw.get("repository", "edithatogo/repository-standards"))
    existing_labels = list(_extract_label_names(raw.get("existing_labels", [])))
    issues = [
        _parse_issue_dict(item)
        for item in raw.get("issues", [])
        if isinstance(item, dict)
    ]
    return repository, issues, existing_labels


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic, strictly additive GitHub issue label triage."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--fixture-json",
        type=Path,
        help="Offline JSON fixture file for deterministic triage testing.",
    )
    source.add_argument(
        "--repo",
        help="GitHub repository slug (owner/name) for live REST API mode.",
    )
    parser.add_argument(
        "--issue",
        default=None,
        help="Optional single issue number to triage instead of all open issues.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create missing taxonomy labels and add missing labels to issues (default is dry-run).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Write machine-readable JSON triage report to this path.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=None,
        help="Write human-readable Markdown summary to this path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    socket.setdefaulttimeout(_HTTP_TIMEOUT_S)
    parser = build_parser()
    args = parser.parse_args(argv)
    issue_number = parse_issue_number(args.issue)

    client: GitHubIssueClient | None = None
    if args.fixture_json is not None:
        mode = "fixture"
        repository, issues, existing_repo_labels = load_fixture(args.fixture_json)
        if issue_number is not None:
            issues = [issue for issue in issues if issue.number == issue_number]
    else:
        mode = "live"
        repository = validate_repo_slug(args.repo)
        token = resolve_github_token(env_vars=("GH_TOKEN", "GITHUB_TOKEN"))
        if args.apply and not token:
            raise SystemExit("ERROR: --apply in live mode requires GH_TOKEN or GITHUB_TOKEN")
        client = GitHubIssueClient(repository, token=token)
        existing_repo_labels = client.list_repo_labels()
        if issue_number is not None:
            issues = [client.get_issue(issue_number)]
        else:
            issues = client.list_open_issues()

    records, labels_to_create = plan_triage(issues, existing_repo_labels)

    created_labels: list[str] = []
    applied: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    if args.apply:
        for label_name in labels_to_create:
            spec = TAXONOMY_LABELS[label_name]
            if mode == "fixture":
                created_labels.append(spec.name)
            elif client is not None:
                try:
                    if client.create_label(spec):
                        created_labels.append(spec.name)
                except GitHubAPIError as exc:
                    errors.append({"target": f"label:{spec.name}", "error": exc.message})
                except urllib.error.HTTPError as exc:
                    errors.append(
                        {
                            "target": f"label:{spec.name}",
                            "error": redact_secrets(f"HTTP {exc.code}: {exc.reason}"),
                        }
                    )
                except OSError as exc:
                    errors.append(
                        {"target": f"label:{spec.name}", "error": f"network error: {type(exc).__name__}"}
                    )

        for rec in records:
            if rec.action != "add_labels" or not rec.missing_labels:
                continue
            if mode == "fixture":
                applied.append(
                    {
                        "number": rec.number,
                        "added_labels": list(rec.missing_labels),
                        "status": "applied_fixture",
                    }
                )
            elif client is not None:
                try:
                    client.add_labels(rec.number, rec.missing_labels)
                    applied.append(
                        {
                            "number": rec.number,
                            "added_labels": list(rec.missing_labels),
                            "status": "applied",
                        }
                    )
                except GitHubAPIError as exc:
                    errors.append({"target": f"issue:#{rec.number}", "error": exc.message})
                except urllib.error.HTTPError as exc:
                    errors.append(
                        {
                            "target": f"issue:#{rec.number}",
                            "error": redact_secrets(f"HTTP {exc.code}: {exc.reason}"),
                        }
                    )
                except OSError as exc:
                    errors.append(
                        {"target": f"issue:#{rec.number}", "error": f"network error: {type(exc).__name__}"}
                    )

    counts = {
        "inspected": len(records),
        "add_labels": sum(1 for r in records if r.action == "add_labels"),
        "already_labeled": sum(1 for r in records if r.action == "already_labeled"),
        "no_match": sum(1 for r in records if r.action == "no_match"),
        "skipped_pull_request": sum(1 for r in records if r.action == "skipped_pull_request"),
        "skipped_closed": sum(1 for r in records if r.action == "skipped_closed"),
        "applied": len(applied),
        "created_labels": len(created_labels),
    }

    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "repository": repository,
        "mode": mode,
        "apply": bool(args.apply),
        "issue_filter": issue_number,
        "taxonomy_labels": {
            name: asdict(spec) for name, spec in sorted(TAXONOMY_LABELS.items())
        },
        "labels_to_create": labels_to_create,
        "created_labels": created_labels,
        "counts": counts,
        "issues": [rec.to_dict() for rec in records],
        "applied": applied,
        "errors": errors,
    }
    markdown = render_markdown(report)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    if args.markdown_out is not None:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(markdown, encoding="utf-8")

    if args.json_out is None and args.markdown_out is None:
        sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(
            f"Inspected {counts['inspected']} issues "
            f"(add_labels={counts['add_labels']}, already_labeled={counts['already_labeled']}, "
            f"applied={counts['applied']}, errors={len(errors)})\n"
        )

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
