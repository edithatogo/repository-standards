#!/usr/bin/env python3
"""Advisory estate-wide FAIR software sweep: howfairis 0.15.0, FAIR-BioRS v2.0.0, and FAIR²."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

OWNER_DEFAULT = "edithatogo"

EXCLUDED_NAMES = {
    ".github",
    "renovate-config",
    "repository-standards",
    "authentext-distribution",
    "maintenance-enforcement-canary",
    "mergeability-observer-pilot-20261228",
    "branch-protection-pilot-20261228",
    "edithatogo.r-universe.dev",
    "ecosystem-docs",
    "research-skills",
    "scholarly-publishing-agents",
    "ollama-old",
    "tutorial-health-gt-archives",
    "medical-council-appointments-evidence",
    "arxiv-latex-template",
}
EXCLUDED_PREFIXES = (
    "homebrew-",
    "scoop-",
    "template-solo-",
    "unimelb-thesis-template-",
)
EXCLUDED_ARCHETYPES = {"docs-template", "typesetting-template", "empty"}
EXCLUDED_PROFILES = {"repository-infrastructure", "latex", "typst"}

FAIR2_APPLICABLE_PROFILES = {"data-pipeline", "scheduled-data-collector"}
FAIR2_APPLICABLE_ARCHETYPES = {"data-config"}
FAIR2_CANDIDATE_FILES = {"croissant.json", "fair2.jsonld", "metadata.jsonld", "datapackage.json"}

DEP_MANIFEST_FILES = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "cargo.toml",
    "package.json",
    "description",
    "project.toml",
    "go.mod",
}
CHANGELOG_FILES = {"changelog.md", "changelog.rst", "changelog", "changelog.txt"}
README_FILES = {"readme.md", "readme.rst", "readme", "readme.txt"}

BADGE_URL_RE = re.compile(r"https://img\.shields\.io/badge/fair--software\.eu-[^\s\)\"']+")


def is_fair2_applicable_entry(entry: dict[str, Any]) -> bool:
    return (
        entry.get("profile") in FAIR2_APPLICABLE_PROFILES
        or entry.get("archetype") in FAIR2_APPLICABLE_ARCHETYPES
    )


def select_target_repos(
    entries: list[dict[str, Any]],
    owner: str = OWNER_DEFAULT,
    repo_filter: str | None = None,
) -> list[str]:
    """Select active public non-fork software/research/data repos from registry entries."""
    selected: list[str] = []
    prefix = f"{owner}/"
    for entry in entries:
        full_name = entry.get("repository") or ""
        if not full_name.startswith(prefix):
            continue
        name = full_name[len(prefix) :]
        if repo_filter and name != repo_filter:
            continue
        if entry.get("visibility") != "public":
            continue
        if entry.get("archived") or entry.get("is_archived") or entry.get("fork") or entry.get("is_fork"):
            continue
        if entry.get("disabled") or entry.get("is_disabled"):
            continue

        fair_cfg = entry.get("fair_software")
        fair_enabled = isinstance(fair_cfg, dict) and bool(fair_cfg.get("enabled"))
        if not fair_enabled:
            if name in EXCLUDED_NAMES or name.startswith(EXCLUDED_PREFIXES):
                continue
            if entry.get("support_status") == "unsupported":
                continue
            if entry.get("archetype") in EXCLUDED_ARCHETYPES:
                continue
            if entry.get("profile") in EXCLUDED_PROFILES:
                continue
        selected.append(full_name)
    return sorted(set(selected), key=str.lower)


def evaluate_fair_biors(root_files: set[str], has_spdx_license: bool) -> dict[str, Any]:
    """Check the 6 automated root-level artifacts from FAIR-BioRS Guidelines v2.0.0."""
    lower = {f.lower() for f in root_files}
    checks = {
        "license": bool(has_spdx_license or any(f.startswith(("license", "licence")) for f in lower)),
        "dependencies_manifest": bool(lower & DEP_MANIFEST_FILES),
        "readme": bool(lower & README_FILES),
        "changelog": bool(lower & CHANGELOG_FILES),
        "citation_cff": "citation.cff" in lower,
        "codemeta_json": "codemeta.json" in lower,
    }
    return {"score": sum(1 for v in checks.values() if v), "total": len(checks), "checks": checks}


def evaluate_fair2(
    root_files: set[str],
    jsonld_texts: dict[str, str],
    applicable: bool,
) -> dict[str, Any]:
    """Check preview FAIR² metadata markers on dataset/pipeline repositories."""
    lower = {f.lower() for f in root_files}
    detected = sorted(lower & FAIR2_CANDIDATE_FILES)
    if not applicable and not detected:
        return {"applicable": False, "score": None, "total": 6, "checks": None, "files": []}

    combined = "\n".join(jsonld_texts.values()).lower()

    def contains_schema_org(value: Any) -> bool:
        if isinstance(value, dict):
            return any(contains_schema_org(item) for item in value.values())
        if isinstance(value, list):
            return any(contains_schema_org(item) for item in value)
        if not isinstance(value, str):
            return False
        try:
            parsed = urlsplit(value)
            hostname = parsed.hostname
        except ValueError:
            return False
        return parsed.scheme in {"http", "https"} and hostname in {"schema.org", "www.schema.org"}

    schema_org = False
    for text in jsonld_texts.values():
        try:
            document = json.loads(text)
        except json.JSONDecodeError:
            continue
        if contains_schema_org(document):
            schema_org = True
            break

    checks = {
        "jsonld_context": '"@context"' in combined or "'@context'" in combined,
        "schema_org": schema_org,
        "croissant": "mlcommons.org/croissant" in combined or "sc:dataset" in combined or "cr:" in combined,
        "croissant_rai": "mlcommons.org/croissant/rai" in combined or '"rai:' in combined,
        "prov_o": "www.w3.org/ns/prov" in combined or '"prov:' in combined,
        "qudt_or_credit": "qudt" in combined or "casrai.org/credit" in combined or '"credit:' in combined,
    }
    return {
        "applicable": True,
        "score": sum(1 for v in checks.values() if v),
        "total": len(checks),
        "checks": checks,
        "files": detected,
    }


def _validate_allowed_https_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {"api.github.com", "raw.githubusercontent.com"}:
        raise ValueError(f"Disallowed URL host or scheme: {url}")
    return url


def _github_get_json(url: str) -> Any:
    import requests

    _validate_allowed_https_url(url)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "edithatogo-estate-fair-sweep/1.0"}
    apikey = os.getenv("APIKEY_GITHUB", "")
    if ":" in apikey:
        _, token = apikey.split(":", 1)
        if token:
            headers["Authorization"] = f"Bearer {token}"
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.json()


def _fetch_root_files_and_jsonld(full_name: str) -> tuple[set[str], dict[str, str]]:
    import requests

    root_files: set[str] = set()
    jsonld_texts: dict[str, str] = {}
    try:
        items = _github_get_json(f"https://api.github.com/repos/{full_name}/contents")
        if not isinstance(items, list):
            return root_files, jsonld_texts
        for item in items:
            if not isinstance(item, dict) or "name" not in item:
                continue
            name = item["name"]
            root_files.add(name)
            dl_url = item.get("download_url")
            if name.lower() in FAIR2_CANDIDATE_FILES and dl_url and (item.get("size") or 0) <= 512_000:
                try:
                    _validate_allowed_https_url(dl_url)
                    resp = requests.get(
                        dl_url,
                        headers={"User-Agent": "edithatogo-estate-fair-sweep/1.0"},
                        timeout=15,
                    )
                    resp.raise_for_status()
                    jsonld_texts[name] = resp.text[:512_000]
                except (requests.RequestException, ValueError):
                    pass
    except (requests.RequestException, ValueError):
        pass
    return root_files, jsonld_texts


def check_repo_with_howfairis(full_name: str, fair2_applicable: bool = False) -> dict[str, Any]:
    """Run howfairis 0.15.0 + FAIR-BioRS v2.0.0 + FAIR² checks on a GitHub repository."""
    from howfairis import Checker, Repo

    url = f"https://github.com/{full_name}"
    repo = Repo(url)
    checker = Checker(repo, is_quiet=True)
    compliance = checker.check_five_recommendations()
    readme_text = checker.readme.text or ""
    expected_url = compliance.badge_image_url()
    match = BADGE_URL_RE.search(readme_text)
    current_url = match.group(0) if match else None

    root_files, jsonld_texts = _fetch_root_files_and_jsonld(full_name)
    fair_biors = evaluate_fair_biors(root_files, has_spdx_license=bool(compliance.license))
    fair2 = evaluate_fair2(root_files, jsonld_texts, applicable=fair2_applicable)

    return {
        "repository": full_name,
        "url": url,
        "compliance": {
            "repository": bool(compliance.repository),
            "license": bool(compliance.license),
            "registry": bool(compliance.registry),
            "citation": bool(compliance.citation),
            "checklist": bool(compliance.checklist),
        },
        "score": int(compliance.count(True)),
        "badge_present": current_url is not None,
        "badge_matches": current_url == expected_url,
        "fair_biors": fair_biors,
        "fair2": fair2,
        "error": None,
    }


def run_sweep(
    targets: list[str],
    checker_fn: Callable[..., dict[str, Any]] = check_repo_with_howfairis,
    limit: int = 0,
    fair2_map: dict[str, bool] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate targets sequentially, capturing per-repo errors without aborting."""
    chosen = targets[:limit] if limit > 0 else targets
    results: list[dict[str, Any]] = []
    for full_name in chosen:
        try:
            if fair2_map is not None:
                results.append(checker_fn(full_name, fair2_applicable=fair2_map.get(full_name, False)))
            else:
                results.append(checker_fn(full_name))
        except Exception as exc:
            results.append(
                {
                    "repository": full_name,
                    "url": f"https://github.com/{full_name}",
                    "compliance": None,
                    "score": None,
                    "badge_present": False,
                    "badge_matches": False,
                    "fair_biors": None,
                    "fair2": None,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
    return results


def render_markdown_summary(results: list[dict[str, Any]]) -> str:
    """Render a concise Markdown summary table for CI step summaries and artifacts."""
    scored = [r for r in results if r.get("compliance") is not None]
    errors = [r for r in results if r.get("error")]
    keys = ("repository", "license", "registry", "citation", "checklist")

    lines = [
        "## Estate FAIR Software Sweep (howfairis 0.15.0 + FAIR-BioRS v2.0.0 + FAIR²)",
        "",
        f"- Repositories evaluated: **{len(results)}**",
        f"- Scored: **{len(scored)}**, Errors: **{len(errors)}**",
    ]
    if scored:
        avg = sum(r["score"] for r in scored) / len(scored)
        breakdown = ", ".join(
            f"{k}: {sum(1 for r in scored if r['compliance'][k])}/{len(scored)}" for k in keys
        )
        lines.append(f"- howfairis average: **{avg:.2f}/5** ({breakdown})")
        biors_rows = [r["fair_biors"] for r in scored if isinstance(r.get("fair_biors"), dict)]
        if biors_rows:
            bavg = sum(b["score"] for b in biors_rows) / len(biors_rows)
            lines.append(f"- FAIR-BioRS v2.0.0 automated average: **{bavg:.2f}/6**")
        fair2_rows = [
            r["fair2"] for r in scored
            if isinstance(r.get("fair2"), dict) and r["fair2"].get("applicable")
        ]
        if fair2_rows:
            favg = sum(f["score"] for f in fair2_rows) / len(fair2_rows)
            lines.append(f"- FAIR² preview applicable: **{len(fair2_rows)}** repos (avg **{favg:.2f}/6**)")

    lines.extend(
        [
            "",
            "| Repository | howfairis | Repo | Lic | Reg | Cit | Chk | Badge | FAIR-BioRS | FAIR² | Error |",
            "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |",
        ]
    )
    for row in results:
        comp = row.get("compliance")
        if comp is None:
            err = str(row.get("error") or "unknown").replace("|", "\\|")[:80]
            lines.append(f"| {row['repository']} | ERR | - | - | - | - | - | - | - | - | {err} |")
            continue

        def dot(key: str) -> str:
            return "●" if comp.get(key) else "○"

        badge = "ok" if row.get("badge_matches") else ("drift" if row.get("badge_present") else "missing")
        biors = row.get("fair_biors")
        biors_str = f"{biors['score']}/{biors['total']}" if isinstance(biors, dict) else "-"
        f2 = row.get("fair2")
        f2_str = f"{f2['score']}/{f2['total']}" if (isinstance(f2, dict) and f2.get("applicable")) else "n/a"
        lines.append(
            f"| {row['repository']} | {row['score']}/5 | {dot('repository')} | {dot('license')} | "
            f"{dot('registry')} | {dot('citation')} | {dot('checklist')} | {badge} | {biors_str} | {f2_str} | - |"
        )
    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Advisory estate-wide FAIR sweep")
    parser.add_argument("--registry", type=Path, required=True, help="Path to registry/repositories.json")
    parser.add_argument("--owner", default=OWNER_DEFAULT, help="GitHub owner prefix to select")
    parser.add_argument("--repo", default="", help="Optional single repository name filter")
    parser.add_argument("--limit", type=int, default=0, help="Maximum repositories to evaluate (0 = all)")
    parser.add_argument("--json-out", type=Path, default=None, help="Output path for JSON results")
    parser.add_argument("--md-out", type=Path, default=None, help="Output path for Markdown summary")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.limit < 0:
        print("ERROR: --limit must be >= 0", file=sys.stderr)
        return 2
    data = json.loads(args.registry.read_text(encoding="utf-8"))
    entries = data.get("repositories", data) if isinstance(data, dict) else data
    if not isinstance(entries, list):
        print("ERROR: registry must contain a list of repository entries", file=sys.stderr)
        return 2

    repo_filter = args.repo.strip() or None
    targets = select_target_repos(entries, owner=args.owner, repo_filter=repo_filter)
    fair2_map = {e["repository"]: is_fair2_applicable_entry(e) for e in entries if e.get("repository")}
    results = run_sweep(targets, limit=args.limit, fair2_map=fair2_map)
    markdown = render_markdown_summary(results)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(markdown, encoding="utf-8")

    print(markdown, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
