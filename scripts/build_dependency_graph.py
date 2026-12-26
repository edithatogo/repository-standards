"""Query and validate the estate dependency & toolchain graph.

Uses only the Python standard library. Live queries run batched GitHub GraphQL
requests (including `dependencyGraphManifests`) via `gh api graphql` on demand
so no private repository inventory snapshot is committed to this public repo.

`--offline-validate` validates `registry/toolchain-standards.json` and, when
`--graph-in` is provided, strictly validates a generated graph artifact.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

OWNER = "edithatogo"
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STANDARDS = ROOT / "registry" / "toolchain-standards.json"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RENOVATE_REF_RE = re.compile(r"^(?:github>|local>)?edithatogo/([A-Za-z0-9._-]+)")
_WORKFLOW_USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?edithatogo/([A-Za-z0-9._-]+)")

RENOVATE_CONFIG_FILES = (
    ("renovate_json", "renovate.json"),
    ("renovate_json5", "renovate.json5"),
    ("gh_renovate_json", ".github/renovate.json"),
    ("gh_renovate_json5", ".github/renovate.json5"),
    ("renovaterc", ".renovaterc"),
    ("renovaterc_json", ".renovaterc.json"),
    ("renovaterc_json5", ".renovaterc.json5"),
)

DEPENDABOT_CONFIG_FILES = (
    ("dependabot_yml", ".github/dependabot.yml"),
    ("dependabot_yaml", ".github/dependabot.yaml"),
)

ECOSYSTEM_FILES = {
    "pyproject": "python",
    "package_json": "javascript_typescript",
    "cargo_toml": "rust",
    "build_gradle": "jvm_android",
    "build_gradle_kts": "jvm_android",
    "go_mod": "go",
    "project_toml": "julia",
    "package_swift": "swift",
}

CONTROL_KEYS = (
    "biome",
    "deny_toml",
    "dependabot_yml",
    "merge_conflict_reconcile",
    "offline_ai_security",
    "pre_commit",
    "privacy_secrets",
    "renovate",
)


def _is_permanent_gql_error(text: str) -> bool:
    lower = text.lower()
    return any(
        marker in lower
        for marker in (
            "rate limit",
            "rate_limited",
            "http 429",
            "http 400",
            "http 401",
            "http 403",
            "http 404",
            "http 422",
            "bad credentials",
            "unauthorized",
            "forbidden",
            "insufficient_scopes",
            "not_found",
            "validation_error",
            "could not resolve",
            "doesn't exist",
        )
    )


def _redact_error(text: str) -> str:
    try:
        from _github_api import redact_secrets
    except ImportError:
        return re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9_]{6,}|github_pat_[A-Za-z0-9_]{10,})\b", "[REDACTED]", text)
    return redact_secrets(text)


def gql(query: str, retries: int = 4, hawkeye: bool = False, timeout: float = 60.0) -> dict[str, Any]:
    cmd = ["gh", "api", "graphql"]
    if hawkeye:
        cmd.extend(["-H", "Accept: application/vnd.github.hawkeye-preview+json"])
    cmd.extend(["-f", f"query={query}"])
    for attempt in range(retries):
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"gh api graphql timed out after {timeout}s") from exc
            time.sleep(min(16, 2 * (2 ** attempt)))
            continue
        if proc.returncode == 0:
            try:
                payload = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                if attempt == retries - 1:
                    raise RuntimeError(f"Invalid JSON from gh api graphql: {exc}") from exc
                time.sleep(min(16, 2 * (2 ** attempt)))
                continue
            if not isinstance(payload, dict):
                if attempt == retries - 1:
                    raise RuntimeError("Invalid GraphQL response payload")
                time.sleep(min(16, 2 * (2 ** attempt)))
                continue
            if "errors" in payload and not payload.get("data"):
                err_text = json.dumps(payload["errors"])
                if attempt == retries - 1 or _is_permanent_gql_error(err_text):
                    raise RuntimeError(f"GraphQL error: {_redact_error(err_text)}")
                time.sleep(min(16, 2 * (2 ** attempt)))
                continue
            data = payload.get("data")
            if not isinstance(data, dict):
                if attempt == retries - 1:
                    raise RuntimeError("Missing GraphQL data object")
                time.sleep(min(16, 2 * (2 ** attempt)))
                continue
            return data
        stderr = proc.stderr.strip()
        if attempt == retries - 1 or _is_permanent_gql_error(stderr):
            raise RuntimeError(_redact_error(stderr) or f"gh api graphql exited {proc.returncode}")
        time.sleep(min(16, 2 * (2 ** attempt)))
    raise RuntimeError("unreachable")


def detect_ecosystems(node: dict[str, Any]) -> list[str]:
    found: set[str] = set()
    for field, ecosystem in ECOSYSTEM_FILES.items():
        if node.get(field):
            found.add(ecosystem)
    return sorted(found)


def _strip_jsonc_and_normalize_json5(text: str) -> str:
    """Normalize common JSON5 (comments, single quotes, unquoted keys, trailing commas) to strict JSON."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        # Line comment
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        # Block comment
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        # Double-quoted string (preserve verbatim)
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n:
                c = text[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    i += 1
                    out.append(text[i])
                elif c == '"':
                    i += 1
                    break
                i += 1
            continue
        # Single-quoted string -> double-quoted JSON string
        if ch == "'":
            out.append('"')
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    if nxt == "'":
                        out.append("'")
                    elif nxt == '"':
                        out.append('\\"')
                    else:
                        out.append("\\" + nxt)
                    i += 2
                elif c == '"':
                    out.append('\\"')
                    i += 1
                elif c == "'":
                    out.append('"')
                    i += 1
                    break
                else:
                    out.append(c)
                    i += 1
            continue
        # Unquoted object key: identifier followed by ':'
        if ch.isalpha() or ch in ("_", "$"):
            start = i
            i += 1
            while i < n and (text[i].isalnum() or text[i] in ("_", "$")):
                i += 1
            ident = text[start:i]
            j = i
            while j < n and text[j] in (" ", "\t", "\r", "\n"):
                j += 1
            if j < n and text[j] == ":" and ident not in ("true", "false", "null"):
                prev_chars = "".join(out).rstrip()
                if not prev_chars or prev_chars[-1] in ("{", ","):
                    out.append(f'"{ident}"')
                    continue
            out.append(ident)
            continue
        out.append(ch)
        i += 1
    normalized = "".join(out)
    normalized = re.sub(r",(\s*[}\]])", r"\1", normalized)
    return normalized


def _parse_renovate_config(text: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        try:
            parsed = json.loads(_strip_jsonc_and_normalize_json5(text))
        except json.JSONDecodeError:
            return None
    return parsed if isinstance(parsed, dict) else None


def extract_renovate_extends_edges(repo_name: str, text: str, known_repos: set[str]) -> list[dict[str, str]]:
    """Extract internal preset edges strictly from Renovate `extends` entries."""
    if not text:
        return []
    parsed = _parse_renovate_config(text)
    extends: list[str] = []
    if parsed is not None and isinstance(parsed.get("extends"), list):
        extends = [item for item in parsed["extends"] if isinstance(item, str)]

    source = f"{OWNER}/{repo_name}"
    edges: set[tuple[str, str, str]] = set()
    for item in extends:
        m = _RENOVATE_REF_RE.match(item.strip())
        if not m:
            continue
        target = m.group(1).removesuffix(".git").split(":", 1)[0]
        if target and target.lower() != repo_name.lower() and target in known_repos:
            edges.add((source, f"{OWNER}/{target}", "renovate_preset"))
    return [{"from": s, "to": t, "kind": k} for s, t, k in sorted(edges)]


def extract_workflow_uses_edges(repo_name: str, text: str, known_repos: set[str]) -> list[dict[str, str]]:
    """Extract internal reusable-workflow edges strictly from `uses:` lines."""
    if not text:
        return []
    source = f"{OWNER}/{repo_name}"
    edges: set[tuple[str, str, str]] = set()
    for line in text.splitlines():
        m = _WORKFLOW_USES_RE.match(line)
        if not m:
            continue
        target = m.group(1).removesuffix(".git")
        if target and target.lower() != repo_name.lower() and target in known_repos:
            edges.add((source, f"{OWNER}/{target}", "workflow_reuse"))
    return [{"from": s, "to": t, "kind": k} for s, t, k in sorted(edges)]


def extract_manifest_edges(
    repo_name: str,
    manifests: list[dict[str, Any]],
    known_repos: set[str],
) -> list[dict[str, str]]:
    """Extract internal dependency edges from structured GitHub `dependencyGraphManifests`."""
    source = f"{OWNER}/{repo_name}"
    known_lower = {r.lower(): r for r in known_repos}
    edges: set[tuple[str, str, str]] = set()
    for manifest in manifests:
        deps = ((manifest.get("dependencies") or {}).get("nodes")) or []
        for dep in deps:
            target = None
            dep_repo = dep.get("repository")
            if isinstance(dep_repo, dict) and dep_repo.get("nameWithOwner"):
                nwo = str(dep_repo["nameWithOwner"]).strip()
                if "/" in nwo:
                    dep_owner, dep_name = nwo.split("/", 1)
                    if dep_owner.lower() == OWNER.lower():
                        target = known_lower.get(dep_name.lower())
            else:
                pkg = (dep.get("packageName") or "").strip()
                if pkg:
                    m = _RENOVATE_REF_RE.match(pkg)
                    if m:
                        cand = m.group(1).removesuffix(".git")
                        target = known_lower.get(cand.lower())
            if target and target.lower() != repo_name.lower():
                edges.add((source, f"{OWNER}/{target}", "manifest_dependency"))
    return [{"from": s, "to": t, "kind": k} for s, t, k in sorted(edges)]


def collect_repositories(public_only: bool = True) -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        after = f', after:"{cursor}"' if cursor else ""
        data = gql(
            f"""
            query {{
              user(login:"{OWNER}") {{
                repositories(first:100, ownerAffiliations:OWNER{after}) {{
                  pageInfo {{ hasNextPage endCursor }}
                  nodes {{ name isArchived isFork visibility isEmpty }}
                }}
              }}
            }}
            """
        )
        conn = data["user"]["repositories"]
        for n in conn["nodes"]:
            if n["isArchived"] or n["isFork"] or n["isEmpty"]:
                continue
            if public_only and (n.get("visibility") or "").upper() != "PUBLIC":
                continue
            repos.append(n)
        if not conn["pageInfo"]["hasNextPage"]:
            break
        cursor = conn["pageInfo"]["endCursor"]
    repos.sort(key=lambda x: x["name"].lower())
    return repos


def _paginate_manifest_deps(repo_name: str, manifest_node: dict[str, Any]) -> None:
    deps_conn = manifest_node.get("dependencies") or {}
    page_info = deps_conn.get("pageInfo") or {}
    cursor = page_info.get("endCursor")
    if not page_info.get("hasNextPage") or not cursor:
        return
    filename = manifest_node.get("filename") or ""
    if not filename:
        return
    nodes = list(deps_conn.get("nodes") or [])
    while page_info.get("hasNextPage") and cursor:
        data = gql(
            f"""
            query {{
              repository(owner:"{OWNER}", name:"{repo_name}") {{
                dependencyGraphManifests(first: 100) {{
                  nodes {{
                    filename
                    exceedsMaxSize
                    parseable
                    dependencies(first: 50, after: "{cursor}") {{
                      pageInfo {{ hasNextPage endCursor }}
                      nodes {{ packageName packageManager requirements repository {{ nameWithOwner }} }}
                    }}
                  }}
                }}
              }}
            }}
            """,
            hawkeye=True,
        )
        repo = data.get("repository")
        dgm = repo.get("dependencyGraphManifests") if isinstance(repo, dict) else None
        if not isinstance(dgm, dict):
            page_info = {**page_info, "hasNextPage": True, "endCursor": None}
            break
        manifests = dgm.get("nodes") or []
        match = next((m for m in manifests if m.get("filename") == filename), None)
        next_conn = match.get("dependencies") if isinstance(match, dict) else None
        if not isinstance(next_conn, dict):
            page_info = {**page_info, "hasNextPage": True, "endCursor": None}
            break
        nodes.extend(next_conn.get("nodes") or [])
        page_info = next_conn.get("pageInfo") or {"hasNextPage": True, "endCursor": None}
        cursor = page_info.get("endCursor")
    manifest_node["dependencies"] = {"nodes": nodes, "pageInfo": page_info}


def _paginate_manifests(repo_name: str, node: dict[str, Any]) -> None:
    conn = node.get("dependencyGraphManifests")
    if conn is None:
        return
    nodes = list(conn.get("nodes") or [])
    page_info = conn.get("pageInfo") or {}
    cursor = page_info.get("endCursor")
    while page_info.get("hasNextPage") and cursor:
        data = gql(
            f"""
            query {{
              repository(owner:"{OWNER}", name:"{repo_name}") {{
                dependencyGraphManifests(first: 10, after: "{cursor}") {{
                  pageInfo {{ hasNextPage endCursor }}
                  nodes {{
                    filename
                    exceedsMaxSize
                    parseable
                    dependencies(first: 50) {{
                      pageInfo {{ hasNextPage endCursor }}
                      nodes {{ packageName packageManager requirements repository {{ nameWithOwner }} }}
                    }}
                  }}
                }}
              }}
            }}
            """,
            hawkeye=True,
        )
        repo = data.get("repository")
        next_conn = repo.get("dependencyGraphManifests") if isinstance(repo, dict) else None
        if not isinstance(next_conn, dict):
            page_info = {**page_info, "hasNextPage": True, "endCursor": None}
            break
        nodes.extend(next_conn.get("nodes") or [])
        page_info = next_conn.get("pageInfo") or {"hasNextPage": True, "endCursor": None}
        cursor = page_info.get("endCursor")
    for manifest_node in nodes:
        _paginate_manifest_deps(repo_name, manifest_node)
    node["dependencyGraphManifests"] = {"nodes": nodes, "pageInfo": page_info}


def _fetch_repo_details(raw_repos: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    details_by_name: dict[str, dict[str, Any] | None] = {}
    renovate_fields = "\n".join(
        f'{alias}: object(expression:"HEAD:{path}") {{ ... on Blob {{ text }} }}'
        for alias, path in RENOVATE_CONFIG_FILES
    )
    dependabot_fields = "\n".join(
        f'{alias}: object(expression:"HEAD:{path}") {{ __typename }}'
        for alias, path in DEPENDABOT_CONFIG_FILES
    )
    for i in range(0, len(raw_repos), 2):
        chunk = raw_repos[i:i + 2]
        fields: list[str] = []
        for idx, rinfo in enumerate(chunk):
            name = rinfo["name"]
            fields.append(
                f"""
                r{idx}: repository(owner:"{OWNER}", name:"{name}") {{
                  name
                  visibility
                  defaultBranchRef {{ name }}
                  pyproject: object(expression:"HEAD:pyproject.toml") {{ __typename }}
                  package_json: object(expression:"HEAD:package.json") {{ __typename }}
                  cargo_toml: object(expression:"HEAD:Cargo.toml") {{ __typename }}
                  build_gradle: object(expression:"HEAD:build.gradle") {{ __typename }}
                  build_gradle_kts: object(expression:"HEAD:build.gradle.kts") {{ __typename }}
                  go_mod: object(expression:"HEAD:go.mod") {{ __typename }}
                  project_toml: object(expression:"HEAD:Project.toml") {{ __typename }}
                  package_swift: object(expression:"HEAD:Package.swift") {{ __typename }}
                  {renovate_fields}
                  {dependabot_fields}
                  merge_reconcile: object(expression:"HEAD:.github/workflows/merge-conflict-reconcile.yml") {{ ... on Blob {{ text }} }}
                  standards_automation: object(expression:"HEAD:.github/workflows/standards-automation.yml") {{ ... on Blob {{ text }} }}
                  repo_maintenance: object(expression:"HEAD:.github/workflows/repository-maintenance.yml") {{ ... on Blob {{ text }} }}
                  maintenance_ci: object(expression:"HEAD:.github/workflows/maintenance-ci.yml") {{ ... on Blob {{ text }} }}
                  privacy_secrets: object(expression:"HEAD:.github/workflows/privacy-secrets.yml") {{ __typename }}
                  offline_ai: object(expression:"HEAD:.github/workflows/offline-ai-security.yml") {{ __typename }}
                  deny_toml: object(expression:"HEAD:deny.toml") {{ __typename }}
                  biome_json: object(expression:"HEAD:biome.json") {{ __typename }}
                  pre_commit: object(expression:"HEAD:.pre-commit-config.yaml") {{ __typename }}
                  dependencyGraphManifests(first: 10) {{
                    pageInfo {{ hasNextPage endCursor }}
                    nodes {{
                      filename
                      exceedsMaxSize
                      parseable
                      dependencies(first: 50) {{
                        pageInfo {{ hasNextPage endCursor }}
                        nodes {{ packageName packageManager requirements repository {{ nameWithOwner }} }}
                      }}
                    }}
                  }}
                }}"""
            )
        try:
            data = gql("query {\n" + "\n".join(fields) + "\n}", hawkeye=True)
        except RuntimeError:
            # Retry one repo at a time and mark unrecoverable repos unavailable.
            data = {}
            for idx, (rinfo, field) in enumerate(zip(chunk, fields, strict=True)):
                try:
                    single = gql("query {\n" + field + "\n}", hawkeye=True)
                    data[f"r{idx}"] = single.get(f"r{idx}")
                except RuntimeError:
                    data[f"r{idx}"] = None
        for idx, rinfo in enumerate(chunk):
            node = data.get(f"r{idx}")
            if node is not None:
                try:
                    _paginate_manifests(rinfo["name"], node)
                except RuntimeError:
                    node = None
            details_by_name[rinfo["name"]] = node
    return details_by_name


def extract_third_party_variations(
    manifests_by_repo: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Return external packages whose GraphQL `requirements` vary across repos."""
    by_pkg: dict[tuple[str, str], dict[str, set[str]]] = {}
    for repo_full, manifests in manifests_by_repo.items():
        for manifest in manifests:
            for dep in (manifest.get("dependencies") or {}).get("nodes") or []:
                if not isinstance(dep, dict):
                    continue
                dep_repo = ((dep.get("repository") or {}).get("nameWithOwner") or "").strip()
                owner_prefix = f"{OWNER.lower()}/"
                if dep_repo.lower().startswith(owner_prefix):
                    continue
                name = str(dep.get("packageName") or "").strip()
                req = str(dep.get("requirements") or "").strip()
                mgr = str(dep.get("packageManager") or "UNKNOWN").strip()
                if not name or not req or name.lower().startswith(owner_prefix):
                    continue
                by_pkg.setdefault((mgr, name), {}).setdefault(req, set()).add(repo_full)
    variations: list[dict[str, Any]] = []
    for (mgr, name), req_map in sorted(by_pkg.items()):
        distinct_repos = {repo for repos in req_map.values() for repo in repos}
        if len(req_map) < 2 or len(distinct_repos) < 2:
            continue
        variations.append(
            {
                "package_manager": mgr,
                "package_name": name,
                "versions": {req: sorted(repos) for req, repos in sorted(req_map.items())},
            }
        )
    return variations


def build_graph(
    standards: dict[str, Any],
    raw_repos: list[dict[str, Any]] | None = None,
    repo_details: list[dict[str, Any] | None] | None = None,
    public_only: bool = True,
) -> dict[str, Any]:
    if raw_repos is None:
        raw_repos = collect_repositories(public_only=public_only)
    known_names = {r["name"] for r in raw_repos}

    if repo_details is None:
        details_map = _fetch_repo_details(raw_repos)
    else:
        details_map = {r["name"]: None for r in raw_repos}
        for item in repo_details:
            if item and item.get("name"):
                details_map[item["name"]] = item

    annotated_repos = {v["repository"] for v in standards.get("variations", [])}
    repositories_out: list[dict[str, Any]] = []
    all_edges: list[dict[str, str]] = []
    manifests_by_repo: dict[str, list[dict[str, Any]]] = {}
    unannotated_drift: list[dict[str, str]] = []
    eco_counts: Counter[str] = Counter()
    vis_counts: Counter[str] = Counter()
    unavailable_count = 0

    for rinfo in sorted(raw_repos, key=lambda x: x["name"].lower()):
        name = rinfo["name"]
        full = f"{OWNER}/{name}"
        node = details_map.get(name)
        if node is None:
            unavailable_count += 1
            vis = (rinfo.get("visibility") or "UNKNOWN").lower()
            vis_counts[vis] += 1
            repositories_out.append(
                {
                    "repository": full,
                    "visibility": vis,
                    "default_branch": "unknown",
                    "status": "unavailable",
                    "ecosystems": [],
                    "controls": {k: False for k in CONTROL_KEYS},
                    "has_variation_annotation": full in annotated_repos,
                }
            )
            continue

        vis = (node.get("visibility") or rinfo.get("visibility") or "UNKNOWN").lower()
        vis_counts[vis] += 1
        ecosystems = detect_ecosystems(node)
        for eco in ecosystems:
            eco_counts[eco] += 1

        ren_texts: list[str] = []
        has_renovate = False
        for alias, _ in RENOVATE_CONFIG_FILES:
            blob = node.get(alias)
            if blob is not None:
                has_renovate = True
                if isinstance(blob, dict) and blob.get("text"):
                    ren_texts.append(blob["text"])

        has_dependabot = any(node.get(alias) is not None for alias, _ in DEPENDABOT_CONFIG_FILES)
        wf_texts = [
            (node.get(alias) or {}).get("text") or ""
            for alias in ("merge_reconcile", "standards_automation", "repo_maintenance", "maintenance_ci")
        ]
        has_mc = bool(node.get("merge_reconcile")) or any(
            "reusable-merge-conflict-reconcile" in txt or "merge-conflict-reconcile.yml" in txt
            for txt in wf_texts
        )
        has_privacy = bool(node.get("privacy_secrets")) or any(
            "privacy-secrets" in txt for txt in wf_texts
        )
        controls = {
            "biome": bool(node.get("biome_json")),
            "deny_toml": bool(node.get("deny_toml")),
            "dependabot_yml": has_dependabot,
            "merge_conflict_reconcile": has_mc,
            "offline_ai_security": bool(node.get("offline_ai")),
            "pre_commit": bool(node.get("pre_commit")),
            "privacy_secrets": has_privacy,
            "renovate": has_renovate,
        }

        repositories_out.append(
            {
                "repository": full,
                "visibility": vis,
                "default_branch": (node.get("defaultBranchRef") or {}).get("name") or "main",
                "status": "observed",
                "ecosystems": ecosystems,
                "controls": controls,
                "has_variation_annotation": full in annotated_repos,
            }
        )

        for rtxt in ren_texts:
            if _parse_renovate_config(rtxt) is None:
                unannotated_drift.append(
                    {
                        "repository": full,
                        "issue": "renovate_parse_error",
                        "detail": "Could not parse Renovate config to extract preset edges",
                    }
                )
            else:
                all_edges.extend(extract_renovate_extends_edges(name, rtxt, known_names))
        for wtxt in wf_texts:
            all_edges.extend(extract_workflow_uses_edges(name, wtxt, known_names))
        dgm = node.get("dependencyGraphManifests")
        if dgm is None:
            unannotated_drift.append(
                {
                    "repository": full,
                    "issue": "incomplete_dependency_graph",
                    "detail": "dependencyGraphManifests was unavailable (null)",
                }
            )
            manifests = []
        else:
            manifests = dgm.get("nodes") or []
            manifests_by_repo[full] = manifests
            all_edges.extend(extract_manifest_edges(name, manifests, known_names))
            if (
                (dgm.get("pageInfo") or {}).get("hasNextPage")
                or any(
                    m.get("dependencies") is None
                    or ((m.get("dependencies") or {}).get("pageInfo") or {}).get("hasNextPage")
                    or m.get("exceedsMaxSize") is True
                    or m.get("parseable") is False
                    for m in manifests
                )
            ):
                unannotated_drift.append(
                    {
                        "repository": full,
                        "issue": "incomplete_dependency_graph",
                        "detail": "dependencyGraphManifests or dependencies pagination was incomplete, oversized, or unparseable",
                    }
                )

        if has_dependabot and has_renovate:
            unannotated_drift.append(
                {
                    "repository": full,
                    "issue": "dual_updater",
                    "detail": "Both Renovate config and .github/dependabot.yml/.yaml present",
                }
            )
        if has_dependabot and not has_renovate:
            unannotated_drift.append(
                {
                    "repository": full,
                    "issue": "dependabot_without_renovate",
                    "detail": "Dependabot config present without a supported Renovate config",
                }
            )
        if not has_mc:
            unannotated_drift.append(
                {
                    "repository": full,
                    "issue": "missing_merge_conflict_reconcile",
                    "detail": "Missing .github/workflows/merge-conflict-reconcile.yml",
                }
            )

    dedup_edges = sorted({(e["from"], e["to"], e["kind"]) for e in all_edges})
    edges_out = [{"from": a, "to": b, "kind": c} for a, b, c in dedup_edges]

    summary = {
        "total_repositories": len(repositories_out),
        "unavailable_repositories": unavailable_count,
        "by_visibility": dict(sorted(vis_counts.items())),
        "by_ecosystem": dict(sorted(eco_counts.items())),
        "control_coverage": {
            key: sum(1 for r in repositories_out if r["status"] == "observed" and r["controls"][key])
            for key in CONTROL_KEYS
        },
        "internal_edges": len(edges_out),
        "annotated_variations": len(standards.get("variations", [])),
        "unannotated_drift_count": len(unannotated_drift),
    }

    third_party_variations = extract_third_party_variations(manifests_by_repo)
    summary["third_party_variation_count"] = len(third_party_variations)
    return {
        "schema_version": 1,
        "owner": OWNER,
        "public_only": public_only,
        "generated_on": date.today().isoformat(),
        "summary": summary,
        "standards": standards.get("standards", {}),
        "variations": sorted(
            standards.get("variations", []),
            key=lambda v: (v["repository"].lower(), v["subject"]),
        ),
        "repositories": repositories_out,
        "edges": edges_out,
        "third_party_version_variations": third_party_variations,
        "unannotated_drift": sorted(
            unannotated_drift,
            key=lambda d: (d["issue"], d["repository"].lower()),
        ),
    }


def validate_standards(standards_path: Path) -> list[str]:
    if not standards_path.exists():
        return [f"missing standards file: {standards_path}"]
    try:
        standards = json.loads(standards_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"invalid JSON in {standards_path}: {exc}"]

    errors: list[str] = []
    if not isinstance(standards, dict):
        return ["standards root must be an object"]
    if standards.get("schema_version") != 1:
        errors.append("standards.schema_version must be 1")
    if not isinstance(standards.get("standards"), dict):
        errors.append("standards.standards must be an object")
    variations = standards.get("variations")
    if not isinstance(variations, list):
        errors.append("standards.variations must be a list")
        return errors

    for i, var in enumerate(variations):
        if not isinstance(var, dict):
            errors.append(f"variations[{i}] must be an object")
            continue
        for key in ("repository", "subject", "standard", "actual", "rationale", "owner", "review_after"):
            if not var.get(key) or not isinstance(var[key], str):
                errors.append(f"variations[{i}].{key} must be a non-empty string")
        ra = var.get("review_after", "")
        if isinstance(ra, str) and ra and not _DATE_RE.match(ra):
            errors.append(f"variations[{i}].review_after must be YYYY-MM-DD, got {ra!r}")
    return errors


def validate_standards_and_graph(standards_path: Path, graph_path: Path | None) -> list[str]:
    errors = validate_standards(standards_path)
    if graph_path is None:
        return errors
    if not graph_path.exists():
        return errors + [f"missing graph file: {graph_path}"]
    try:
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return errors + [f"invalid JSON in {graph_path}: {exc}"]

    if not isinstance(graph, dict):
        return errors + ["graph root must be an object"]
    if graph.get("schema_version") != 1:
        errors.append("graph.schema_version must be 1")
    for req_key in ("owner", "generated_on", "summary", "repositories", "edges", "unannotated_drift"):
        if req_key not in graph:
            errors.append(f"graph.{req_key} is required")

    if not isinstance(graph.get("owner"), str) or not graph.get("owner"):
        errors.append("graph.owner must be a non-empty string")
    if not isinstance(graph.get("generated_on"), str) or not _DATE_RE.match(graph.get("generated_on", "")):
        errors.append("graph.generated_on must be YYYY-MM-DD")

    repos = graph.get("repositories")
    edges = graph.get("edges")
    drift = graph.get("unannotated_drift")
    summary = graph.get("summary")

    if not isinstance(repos, list):
        errors.append("graph.repositories must be a list")
        repos = []
    if not isinstance(edges, list):
        errors.append("graph.edges must be a list")
        edges = []
    if not isinstance(drift, list):
        errors.append("graph.unannotated_drift must be a list")
    if not isinstance(summary, dict):
        errors.append("graph.summary must be an object")
        summary = {}
    else:
        for req_s in (
            "total_repositories",
            "unavailable_repositories",
            "by_visibility",
            "by_ecosystem",
            "control_coverage",
            "internal_edges",
            "annotated_variations",
            "unannotated_drift_count",
        ):
            if req_s not in summary:
                errors.append(f"graph.summary.{req_s} is required")

    repo_set: set[str] = set()
    for i, r in enumerate(repos):
        if not isinstance(r, dict):
            errors.append(f"repositories[{i}] must be an object")
            continue
        rname = r.get("repository")
        if not isinstance(rname, str) or not rname:
            errors.append(f"repositories[{i}].repository must be a non-empty string")
            continue
        repo_set.add(rname)
        if not isinstance(r.get("visibility"), str):
            errors.append(f"repositories[{i}].visibility must be a string")
        if r.get("status") not in ("observed", "unavailable"):
            errors.append(f"repositories[{i}].status must be 'observed' or 'unavailable'")
        if not isinstance(r.get("ecosystems"), list):
            errors.append(f"repositories[{i}].ecosystems must be a list")
        if not isinstance(r.get("controls"), dict):
            errors.append(f"repositories[{i}].controls must be an object")

    for i, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errors.append(f"edges[{i}] must be an object")
            continue
        if edge.get("from") not in repo_set or edge.get("to") not in repo_set:
            errors.append(f"edges[{i}] references unknown repository: {edge}")
        if not isinstance(edge.get("kind"), str) or not edge.get("kind"):
            errors.append(f"edges[{i}].kind must be a non-empty string")

    if summary.get("total_repositories") != len(repos):
        errors.append("summary.total_repositories does not match len(repositories)")
    if summary.get("internal_edges") != len(edges):
        errors.append("summary.internal_edges does not match len(edges)")
    return errors


def _is_under_registry(path: Path) -> bool:
    try:
        path.resolve().relative_to((ROOT / "registry").resolve())
        return True
    except ValueError:
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standards", type=Path, default=DEFAULT_STANDARDS)
    parser.add_argument("--graph-in", type=Path, default=None, help="Optional graph JSON to validate offline.")
    parser.add_argument("--graph-out", type=Path, default=None, help="Optional output path (stdout if omitted).")
    parser.add_argument("--include-private", action="store_true", help="Include private repos (refused inside registry/).")
    parser.add_argument("--offline-validate", action="store_true")
    args = parser.parse_args(argv)

    if args.offline_validate:
        errors = validate_standards_and_graph(args.standards, args.graph_in)
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        target = f"{args.standards} and {args.graph_in}" if args.graph_in else str(args.standards)
        print(f"OK: validated {target}")
        return 0

    if args.include_private and args.graph_out is not None and _is_under_registry(args.graph_out):
        print(
            "ERROR: refusing to write unredacted private repository details into registry/ (AGENTS.md privacy boundary).",
            file=sys.stderr,
        )
        return 2

    standards = json.loads(args.standards.read_text(encoding="utf-8"))
    graph = build_graph(standards, public_only=not args.include_private)
    payload = json.dumps(graph, indent=2, sort_keys=True) + "\n"
    if args.graph_out is not None:
        args.graph_out.parent.mkdir(parents=True, exist_ok=True)
        args.graph_out.write_text(payload, encoding="utf-8")
        errors = validate_standards_and_graph(args.standards, args.graph_out)
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        s = graph["summary"]
        print(
            f"Wrote {args.graph_out}: repos={s['total_repositories']} "
            f"unavailable={s['unavailable_repositories']} edges={s['internal_edges']} "
            f"drift={s['unannotated_drift_count']}"
        )
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
