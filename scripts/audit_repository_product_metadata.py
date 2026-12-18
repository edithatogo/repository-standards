#!/usr/bin/env python3
"""Audit an owner's active GitHub repositories for product-metadata standards."""

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import local
from typing import Any

try:
    import _github_api as _gh
except ImportError:  # pragma: no cover - package import fallback
    from scripts import _github_api as _gh


API = _gh.DEFAULT_API_BASE
README_SECTIONS = {
    "installation": re.compile(r"^#{1,3}\s+(installation|install|setup)\b", re.I | re.M),
    "usage": re.compile(r"^#{1,3}\s+(usage|quick ?start|getting started)\b", re.I | re.M),
    "development": re.compile(r"^#{1,3}\s+(development|developing|contributing)\b", re.I | re.M),
    "security": re.compile(r"^#{1,3}\s+security\b", re.I | re.M),
    "license": re.compile(r"^#{1,3}\s+licen[cs]e\b", re.I | re.M),
    "citation": re.compile(r"^#{1,3}\s+(citation|citing)\b", re.I | re.M),
}
LICENSE_NAMES = re.compile(
    r"(^|/)(license|licence|copying|copyright)(\.[^/]+)?$", re.I
)
CITATION_NAMES = {"citation.cff", "citation.bib", "codemeta.json", ".zenodo.json"}
EXECUTABLE_MARKERS = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "cargo.toml",
    "package.json",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "gemfile",
    "mix.exs",
}
LOGGING_TERMS = re.compile(
    r"\b(structlog|logging|loguru|tracing|tracing-subscriber|pino|winston|"
    r"bunyan|serilog|nlog|slf4j|log4j|zap|zerolog)\b",
    re.I,
)
LOGGING_PATHS = re.compile(
    r"(^|/)(logging|logger|telemetry|observability)(\.|/)",
    re.I,
)
APP_TERMS = re.compile(
    r"\b(api|service|server|cli|command.line|pipeline|etl|daemon|worker|bot|"
    r"application|app|scraper|crawler|ingest)\b",
    re.I,
)


class GitHub:
    """GitHub REST and GraphQL client backed by ``_github_api``."""

    def __init__(self, token: str, *, api_base: str = API, opener: Any = None, sleep: Any = None) -> None:
        self.scope = "authenticated owner repositories"
        self._custom_opener = opener
        self._tls = local()
        self._api = _gh.GitHubAPIClient(
            token=token, api_base=api_base, timeout=60, max_retries=3,
            backoff_base=1.0, user_agent="repository-product-metadata-audit",
            opener=self._open, sleep=(sleep if sleep is not None else lambda s: time.sleep(s)),
        )
        self.headers = self._api.headers()

    def _open(self, request: Any, timeout: float = 60) -> Any:
        self._tls.last_error = None
        try:
            return (self._custom_opener or urlopen)(request, timeout=timeout)
        except (urllib.error.HTTPError, TimeoutError, urllib.error.URLError) as error:
            self._tls.last_error = error
            raise

    def _reraise_or_fallback(self, fallback: Exception | None = None) -> None:
        last_error = getattr(self._tls, "last_error", None)
        self._tls.last_error = None
        if last_error is not None:
            raise last_error from None
        if fallback is not None:
            raise fallback from None

    def get(self, path: str) -> Any:
        self._tls.last_error = None
        try:
            return self._api.request_json("GET", path)
        except _gh.GitHubAPIError as error:
            if error.status in {404, 409, 422}:
                self._tls.last_error = None
                return None
            self._reraise_or_fallback()
            raise

    def active_repositories(self, owner: str) -> list[dict[str, Any]]:
        repositories: list[dict[str, Any]] = []
        page = 1
        use_public_endpoint = False
        while True:
            parameters: dict[str, Any] = {
                "per_page": 100,
                "page": page,
                "sort": "full_name",
            }
            if use_public_endpoint:
                parameters["type"] = "owner"
                endpoint = f"/users/{quote(owner, safe='')}/repos"
            else:
                parameters["affiliation"] = "owner"
                endpoint = "/user/repos"
            query = urlencode(parameters)
            try:
                batch = self.get(f"{endpoint}?{query}") or []
            except (urllib.error.HTTPError, _gh.GitHubAPIError) as error:
                if getattr(error, "code", getattr(error, "status", None)) != 403 or use_public_endpoint:
                    raise
                repositories.clear()
                page = 1
                use_public_endpoint = True
                self.scope = "public-only owner repositories"
                continue
            repositories.extend(
                repository
                for repository in batch
                if repository["owner"]["login"].casefold() == owner.casefold()
                and not repository["fork"]
                and not repository["archived"]
            )
            if len(batch) < 100:
                break
            page += 1
        return sorted(repositories, key=lambda item: item["full_name"].casefold())

    def tree(self, repository: str, branch: str) -> list[dict[str, Any]]:
        result = self.get(f"/repos/{repository}/git/trees/{quote(branch, safe='')}?recursive=1")
        return [] if not result else result.get("tree", [])

    def text(self, repository: str, path: str, branch: str) -> str:
        result = self.get(f"/repos/{repository}/contents/{quote(path, safe='/')}?ref={quote(branch, safe='')}")
        if not result or result.get("encoding") != "base64":
            return ""
        return base64.b64decode(result["content"]).decode("utf-8", errors="replace")

    def graphql(self, query: str, variables: dict[str, str] | None = None) -> dict[str, Any]:
        self._tls.last_error = None
        try:
            return {"data": self._api.graphql(query, variables)}
        except _gh.GitHubAPIError:
            # Keep private server diagnostics out of audit exceptions.
            self._reraise_or_fallback(RuntimeError("GitHub GraphQL response unavailable"))
            raise


    def texts(self, repository: str, paths: list[str], branch: str) -> dict[str, str]:
        valid_paths = [p for p in paths if p]
        if not valid_paths:
            return {}

        owner, name = repository.split("/")

        query_parts = []
        aliases = []
        variable_definitions = ["$owner: String!", "$name: String!"]
        variables = {"owner": owner, "name": name}
        for i, path in enumerate(valid_paths):
            alias = f"f{i}"
            aliases.append((alias, path))
            variable = f"expression{i}"
            variable_definitions.append(f"${variable}: String!")
            variables[variable] = f"{branch}:{path}"
            query_parts.append(
                f"{alias}: object(expression: ${variable}) "
                "{ ... on Blob { text isTruncated } }"
            )

        query = f"""
        query ({', '.join(variable_definitions)}) {{
          repository(owner: $owner, name: $name) {{
            {' '.join(query_parts)}
          }}
        }}
        """

        result = self.graphql(query, variables)
        repo_data = result["data"].get("repository")
        if not isinstance(repo_data, dict):
            raise RuntimeError("GitHub GraphQL response unavailable")

        contents = {}
        for alias, path in aliases:
            if alias not in repo_data:
                raise RuntimeError("GitHub GraphQL response unavailable")
            file_data = repo_data[alias]
            if file_data is None:
                continue
            if (
                not isinstance(file_data, dict)
                or not isinstance(file_data.get("text"), str)
                or file_data.get("isTruncated") is not False
            ):
                raise RuntimeError("GitHub GraphQL response unavailable")
            contents[path.casefold()] = file_data["text"]

        return contents



def archetype(paths: set[str], description: str) -> str:
    lowered = {path.casefold() for path in paths}
    if "typst.toml" in lowered or any(path.endswith(".typ") for path in lowered):
        return "typesetting"
    if any(path.endswith(".tex") for path in lowered):
        return "typesetting"
    if "mkdocs.yml" in lowered or "docs" in {path.split("/", 1)[0] for path in lowered}:
        if not lowered.intersection(EXECUTABLE_MARKERS):
            return "documentation"
    if "data" in {path.split("/", 1)[0] for path in lowered} and (
        "dataset" in description.casefold() or "corpus" in description.casefold()
    ):
        return "data"
    if lowered.intersection(EXECUTABLE_MARKERS):
        return "software"
    return "documentation"


def _has_doi_reference(readme: str) -> bool:
    candidates = re.finditer(
        r"(?<![\w./:@-])(?:https?://[^\s<>()\[\]\"']+|"
        r"(?:dx\.)?doi\.org/[^\s<>()\[\]\"']+)",
        readme,
        re.I,
    )
    for match in candidates:
        candidate = match.group()
        if "://" not in candidate:
            candidate = "https://" + candidate
        try:
            url = urlsplit(candidate)
            if (
                url.scheme in {"http", "https"}
                and url.hostname in {"doi.org", "dx.doi.org"}
                and url.username is None
                and url.password is None
                and url.port in {None, 80, 443}
            ):
                return True
        except ValueError:
            continue
    return False


def badge_state(readme: str) -> dict[str, bool | int]:
    lowered = readme.casefold()
    badge_count = 0
    position = 0
    alt_end = url_end = marker_position = -1
    badge_marker = re.compile(r"badge|shields|actions", re.I)
    # Cache the next delimiter and marker while moving forward. This preserves
    # nested candidates without rescanning malformed remote Markdown.
    while True:
        start = readme.find("![", position)
        if start < 0:
            break
        position = start + 2
        if alt_end < position:
            alt_end = readme.find("]", position)
        if alt_end < 0:
            break
        if not readme.startswith("(", alt_end + 1):
            continue
        url_start = alt_end + 2
        if url_end < url_start:
            url_end = readme.find(")", url_start)
        if url_end < 0:
            break
        if marker_position < url_start:
            marker = badge_marker.search(readme, url_start)
            if marker is None:
                break
            marker_position = marker.start()
        if marker_position < url_end:
            badge_count += 1
            position = url_end + 1
    return {
        "count": badge_count,
        "ci": "actions/workflows" in lowered or "github/workflow/status" in lowered,
        "coverage": "codecov" in lowered or "coveralls" in lowered,
        "license": "license-" in lowered or "/license" in lowered,
        "citation": "citation.cff" in lowered
        or _has_doi_reference(readme)
        or "zenodo" in lowered,
        "version": "version-" in lowered
        or "/v/release" in lowered
        or "/v/tag" in lowered,
    }


def _manifest_state(files: dict[str, str], kind: str) -> tuple[str, str | None, bool]:
    pyproject = files.get("pyproject.toml", "")
    cargo = files.get("cargo.toml", "")
    package = files.get("package.json", "")
    typst = files.get("typst.toml", "")
    source = "not_applicable"
    manifest_version: str | None = None
    dynamic = False
    if pyproject:
        match = re.search(r'(?m)^\s*version\s*=\s*"([^"]+)"', pyproject)
        manifest_version = match.group(1) if match else None
        dynamic = bool(
            re.search(r'(?s)dynamic\s*=\s*\[[^\]]*"version"', pyproject)
            and re.search(r"hatch-vcs|setuptools[-_]scm|versioningit|pdm-backend", pyproject, re.I)
        )
        source = "git_tags_dynamic" if dynamic else "pyproject_manifest"
    elif cargo:
        match = re.search(r'(?m)^\s*version\s*=\s*"([^"]+)"', cargo)
        manifest_version = match.group(1) if match else None
        source = "cargo_manifest"
    elif package:
        try:
            manifest_version = json.loads(package).get("version")
        except json.JSONDecodeError:
            manifest_version = None
        source = "package_manifest"
    elif typst:
        match = re.search(r'(?m)^\s*version\s*=\s*"([^"]+)"', typst)
        manifest_version = match.group(1) if match else None
        source = "typst_manifest"
    elif kind in {"documentation", "typesetting", "data"}:
        source = "release_tags_or_doi"
    return source, manifest_version, dynamic


def version_state(files: dict[str, str], kind: str) -> dict[str, Any]:
    source, manifest_version, dynamic = _manifest_state(files, kind)
    citation = files.get("citation.cff", "")
    citation_match = re.search(r'(?m)^version:\s*["\']?([^"\'\s]+)', citation)
    citation_version = citation_match.group(1) if citation_match else None
    return {
        "source": source,
        "dynamic": dynamic,
        "manifest_version": manifest_version,
        "citation_version": citation_version,
        "drift": bool(
            manifest_version
            and citation_version
            and manifest_version != citation_version
        ),
    }


def audit_repository(client: GitHub, repository: dict[str, Any]) -> dict[str, Any]:
    full_name = repository["full_name"]
    branch = repository.get("default_branch") or "main"
    tree = client.tree(full_name, branch)
    paths = {item["path"] for item in tree if item.get("type") == "blob"}
    lowered_paths = {path.casefold(): path for path in paths}
    description = repository.get("description") or ""
    kind = archetype(paths, description)

    readme_path = next(
        (actual for lowered, actual in lowered_paths.items() if lowered in {"readme.md", "readme.rst", "readme"}),
        "",
    )
    candidate_names = [
        readme_path,
        lowered_paths.get("citation.cff", ""),
        lowered_paths.get("pyproject.toml", ""),
        lowered_paths.get("cargo.toml", ""),
        lowered_paths.get("package.json", ""),
        lowered_paths.get("typst.toml", ""),
    ]
    files = client.texts(full_name, candidate_names, branch)
    readme = files.get(readme_path.casefold(), "") if readme_path else ""
    badges = badge_state(readme)
    citation_files = sorted(
        path for path in paths if path.casefold().rsplit("/", 1)[-1] in CITATION_NAMES
    )
    license_files = sorted(path for path in paths if LICENSE_NAMES.search(path))
    executable = bool(lowered_paths.keys() & EXECUTABLE_MARKERS)
    logging_warranted = kind in {"software", "data"} and executable and bool(
        APP_TERMS.search(f"{repository['name']} {description}")
        or any(
            lowered.startswith(("src/", "app/", "cmd/", "scripts/"))
            for lowered in lowered_paths
        )
    )
    manifest_text = "\n".join(
        files.get(name, "")
        for name in ("pyproject.toml", "cargo.toml", "package.json")
    )
    logging_detected = bool(
        LOGGING_TERMS.search(manifest_text)
        or any(
            LOGGING_PATHS.search(path)
            for path in paths
        )
    )
    version = version_state(files, kind)
    citation_warranted = bool(paths) and kind in {
        "software",
        "data",
        "documentation",
        "typesetting",
    }
    readme_sections = {
        section: bool(pattern.search(readme))
        for section, pattern in README_SECTIONS.items()
    }
    gaps: list[str] = []
    if not readme_path:
        gaps.append("README missing")
    else:
        for section in ("usage", "development", "security", "license"):
            if not readme_sections[section]:
                gaps.append(f"README {section} section missing")
        if citation_warranted and not readme_sections["citation"]:
            gaps.append("README citation section missing")
        if not badges["ci"] and ".github/workflows" in {
            path.rsplit("/", 1)[0] for path in paths if "/" in path
        }:
            gaps.append("CI badge missing")
        if license_files and not badges["license"]:
            gaps.append("license badge missing")
        if citation_files and not badges["citation"]:
            gaps.append("citation badge missing")
    if not description.strip():
        gaps.append("GitHub description missing")
    if not repository.get("topics"):
        gaps.append("GitHub topics missing")
    if not license_files and repository.get("license") is None:
        gaps.append("license decision/file missing")
    if citation_warranted and not citation_files:
        gaps.append("citation metadata missing")
    if version["drift"]:
        gaps.append("manifest and citation versions disagree")
    if logging_warranted and not logging_detected:
        gaps.append("structured logging decision/implementation missing")

    return {
        "repository": full_name,
        "url": repository["html_url"],
        "visibility": repository.get("visibility"),
        "archetype": kind,
        "default_branch": branch,
        "description": description,
        "topics": repository.get("topics") or [],
        "readme": {
            "path": readme_path or None,
            "sections": readme_sections,
            "badges": badges,
        },
        "license": {
            "api_spdx": (repository.get("license") or {}).get("spdx_id"),
            "files": license_files,
            "present": bool(license_files or repository.get("license")),
        },
        "citation": {
            "warranted": citation_warranted,
            "files": citation_files,
            "present": bool(citation_files),
        },
        "versioning": version,
        "logging": {
            "warranted": logging_warranted,
            "detected": logging_detected,
        },
        "gaps": gaps,
    }


def markdown(rows: list[dict[str, Any]], scope: str) -> str:
    def count(predicate: Any) -> int:
        return sum(1 for row in rows if predicate(row))

    lines = [
        "# Repository product-metadata audit",
        "",
        f"Scope: **{scope}**.",
        "",
        f"Active, non-fork, non-archived repositories: **{len(rows)}**.",
        "",
        "## Summary",
        "",
        f"- Missing README: **{count(lambda row: not row['readme']['path'])}**",
        f"- Missing GitHub description: **{count(lambda row: not row['description'])}**",
        f"- Missing topics: **{count(lambda row: not row['topics'])}**",
        f"- Missing license decision/file: **{count(lambda row: not row['license']['present'])}**",
        f"- Citation warranted but absent: **{count(lambda row: row['citation']['warranted'] and not row['citation']['present'])}**",
        f"- Version drift detected: **{count(lambda row: row['versioning']['drift'])}**",
        f"- Logging warranted but not detected: **{count(lambda row: row['logging']['warranted'] and not row['logging']['detected'])}**",
        "",
        "## Repository findings",
        "",
        "| Repository | Archetype | Gaps |",
        "|---|---|---:|",
    ]
    for row in sorted(rows, key=lambda item: (-len(item["gaps"]), item["repository"])):
        lines.append(
            f"| [{row['repository']}]({row['url']}) | {row['archetype']} | "
            f"{len(row['gaps'])} |"
        )
    lines.extend(
        [
            "",
            "The machine-readable JSON contains the exact files, badge states, README",
            "sections, version sources, and logging applicability decisions.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    token = _gh.resolve_github_token(
        environ={k: os.environ.pop(k, "") for k in ("GITHUB_TOKEN", "GH_TOKEN")}
    )
    if not token:
        print("GITHUB_TOKEN or GH_TOKEN is required", file=sys.stderr)
        return 2
    client = GitHub(token)
    repositories = client.active_repositories(args.owner)
    with ThreadPoolExecutor(max_workers=12) as executor:
        rows = list(
            executor.map(
                lambda repository: audit_repository(client, repository),
                repositories,
            )
        )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "repository-product-metadata-audit.json").write_text(
        json.dumps(
            {
                "owner": args.owner,
                "scope": client.scope,
                "repositories": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (args.output_dir / "repository-product-metadata-audit.md").write_text(
        markdown(rows, client.scope),
        encoding="utf-8",
    )
    print(json.dumps({"repositories": len(rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
