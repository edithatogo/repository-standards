"""Build and validate the personal estate dependency & toolchain graph.

Uses only the Python standard library. Live collection runs batched GitHub
GraphQL queries through `gh api graphql` with zero third-party dependencies.
`--offline-validate` checks schema, referential integrity, and variation
metadata with zero network access.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any

OWNER = "edithatogo"
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STANDARDS = ROOT / "registry" / "toolchain-standards.json"
DEFAULT_GRAPH_OUT = ROOT / "registry" / "toolchain-dependency-graph.json"
DEFAULT_DOC_OUT = ROOT / "docs" / "estate-dependency-graph.md"

_INTERNAL_REPO_RE = re.compile(r"(?:github>|github\.com/)?edithatogo/([A-Za-z0-9._-]+)")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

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


def gql(query: str, retries: int = 3) -> dict[str, Any]:
    for attempt in range(retries):
        proc = subprocess.run(
            ["gh", "api", "graphql", "-f", f"query={query}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            payload = json.loads(proc.stdout)
            if "errors" in payload and not payload.get("data"):
                raise RuntimeError(f"GraphQL error: {payload['errors']}")
            return payload["data"]
        if attempt == retries - 1:
            raise RuntimeError(proc.stderr.strip() or f"gh api graphql exited {proc.returncode}")
        time.sleep(2)
    raise RuntimeError("unreachable")


def detect_ecosystems(node: dict[str, Any]) -> list[str]:
    found: set[str] = set()
    for field, ecosystem in ECOSYSTEM_FILES.items():
        if node.get(field):
            found.add(ecosystem)
    return sorted(found)


def extract_internal_edges(repo_name: str, texts: dict[str, str], known_repos: set[str]) -> list[dict[str, str]]:
    edges: set[tuple[str, str, str]] = set()
    source = f"{OWNER}/{repo_name}"
    for kind, content in texts.items():
        if not content:
            continue
        for match in _INTERNAL_REPO_RE.finditer(content):
            target_name = match.group(1).removesuffix(".git").rstrip(".,;:)'\"`]")
            if not target_name or target_name.lower() == repo_name.lower():
                continue
            if target_name in known_repos:
                edges.add((source, f"{OWNER}/{target_name}", kind))
    return [
        {"from": src, "to": dst, "kind": kind}
        for src, dst, kind in sorted(edges)
    ]


def collect_repositories() -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        after = f', after:"{cursor}"' if cursor else ""
        data = gql(
            f"""
            query {{
              viewer {{
                repositories(first:100, ownerAffiliations:OWNER{after}) {{
                  pageInfo {{ hasNextPage endCursor }}
                  nodes {{ name isArchived isFork visibility isEmpty }}
                }}
              }}
            }}
            """
        )
        conn = data["viewer"]["repositories"]
        for n in conn["nodes"]:
            if not n["isArchived"] and not n["isFork"] and not n["isEmpty"]:
                repos.append(n)
        if not conn["pageInfo"]["hasNextPage"]:
            break
        cursor = conn["pageInfo"]["endCursor"]
    repos.sort(key=lambda x: x["name"].lower())
    return repos


def build_graph(standards: dict[str, Any], raw_repos: list[dict[str, Any]] | None = None,
                repo_details: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    if raw_repos is None:
        raw_repos = collect_repositories()
    known_names = {r["name"] for r in raw_repos}

    if repo_details is None:
        repo_details = []
        for i in range(0, len(raw_repos), 15):
            chunk = raw_repos[i:i + 15]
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
                      renovate_json: object(expression:"HEAD:renovate.json") {{ ... on Blob {{ text }} }}
                      gh_renovate_json: object(expression:"HEAD:.github/renovate.json") {{ ... on Blob {{ text }} }}
                      dependabot_yml: object(expression:"HEAD:.github/dependabot.yml") {{ __typename }}
                      merge_reconcile: object(expression:"HEAD:.github/workflows/merge-conflict-reconcile.yml") {{ ... on Blob {{ text }} }}
                      privacy_secrets: object(expression:"HEAD:.github/workflows/privacy-secrets.yml") {{ __typename }}
                      offline_ai: object(expression:"HEAD:.github/workflows/offline-ai-security.yml") {{ __typename }}
                      deny_toml: object(expression:"HEAD:deny.toml") {{ __typename }}
                      biome_json: object(expression:"HEAD:biome.json") {{ __typename }}
                      pre_commit: object(expression:"HEAD:.pre-commit-config.yaml") {{ __typename }}
                      pkg_text: object(expression:"HEAD:package.json") {{ ... on Blob {{ text }} }}
                      pyproj_text: object(expression:"HEAD:pyproject.toml") {{ ... on Blob {{ text }} }}
                      cargo_text: object(expression:"HEAD:Cargo.toml") {{ ... on Blob {{ text }} }}
                    }}"""
                )
            data = gql("query {\n" + "\n".join(fields) + "\n}")
            for val in data.values():
                if val:
                    repo_details.append(val)

    repo_details.sort(key=lambda x: x["name"].lower())

    annotated_repos = {v["repository"] for v in standards.get("variations", [])}
    repositories_out: list[dict[str, Any]] = []
    all_edges: list[dict[str, str]] = []
    unannotated_drift: list[dict[str, str]] = []
    eco_counts: Counter[str] = Counter()
    vis_counts: Counter[str] = Counter()

    for node in repo_details:
        name = node["name"]
        full = f"{OWNER}/{name}"
        vis = (node.get("visibility") or "UNKNOWN").lower()
        vis_counts[vis] += 1
        ecosystems = detect_ecosystems(node)
        for eco in ecosystems:
            eco_counts[eco] += 1

        ren_text = (node.get("renovate_json") or {}).get("text") or (node.get("gh_renovate_json") or {}).get("text") or ""
        has_renovate = bool(node.get("renovate_json") or node.get("gh_renovate_json"))
        has_dependabot = bool(node.get("dependabot_yml"))
        mc_text = (node.get("merge_reconcile") or {}).get("text") or ""
        has_mc = bool(node.get("merge_reconcile"))
        has_privacy = bool(node.get("privacy_secrets"))
        has_offline_ai = bool(node.get("offline_ai"))
        has_deny = bool(node.get("deny_toml"))
        has_biome = bool(node.get("biome_json"))
        has_pre_commit = bool(node.get("pre_commit"))

        controls = {
            "renovate": has_renovate,
            "dependabot_yml": has_dependabot,
            "merge_conflict_reconcile": has_mc,
            "privacy_secrets": has_privacy,
            "offline_ai_security": has_offline_ai,
            "deny_toml": has_deny,
            "biome": has_biome,
            "pre_commit": has_pre_commit,
        }

        repositories_out.append(
            {
                "repository": full,
                "visibility": vis,
                "default_branch": (node.get("defaultBranchRef") or {}).get("name") or "main",
                "ecosystems": ecosystems,
                "controls": controls,
                "has_variation_annotation": full in annotated_repos,
            }
        )

        edges = extract_internal_edges(
            name,
            {
                "renovate_preset": ren_text,
                "workflow_reuse": mc_text,
                "manifest_dependency": "\n".join(
                    [
                        (node.get("pkg_text") or {}).get("text") or "",
                        (node.get("pyproj_text") or {}).get("text") or "",
                        (node.get("cargo_text") or {}).get("text") or "",
                    ]
                ),
            },
            known_names,
        )
        all_edges.extend(edges)

        if has_dependabot and has_renovate:
            unannotated_drift.append(
                {
                    "repository": full,
                    "issue": "dual_updater",
                    "detail": "Both renovate.json and .github/dependabot.yml present",
                }
            )
        if has_dependabot and not has_renovate:
            unannotated_drift.append(
                {
                    "repository": full,
                    "issue": "dependabot_without_renovate",
                    "detail": ".github/dependabot.yml present without renovate.json",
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

    # Deduplicate edges deterministically
    dedup_edges = sorted(
        {(e["from"], e["to"], e["kind"]) for e in all_edges}
    )
    edges_out = [{"from": a, "to": b, "kind": c} for a, b, c in dedup_edges]

    summary = {
        "total_repositories": len(repositories_out),
        "by_visibility": dict(sorted(vis_counts.items())),
        "by_ecosystem": dict(sorted(eco_counts.items())),
        "control_coverage": {
            key: sum(1 for r in repositories_out if r["controls"][key])
            for key in sorted(repositories_out[0]["controls"].keys()) if repositories_out
        },
        "internal_edges": len(edges_out),
        "annotated_variations": len(standards.get("variations", [])),
        "unannotated_drift_count": len(unannotated_drift),
    }

    return {
        "schema_version": 1,
        "owner": OWNER,
        "generated_on": date.today().isoformat(),
        "summary": summary,
        "standards": standards.get("standards", {}),
        "variations": sorted(standards.get("variations", []), key=lambda v: (v["repository"].lower(), v["subject"])),
        "repositories": repositories_out,
        "edges": edges_out,
        "unannotated_drift": sorted(unannotated_drift, key=lambda d: (d["issue"], d["repository"].lower())),
    }


def validate_standards_and_graph(standards_path: Path, graph_path: Path) -> list[str]:
    errors: list[str] = []
    if not standards_path.exists():
        return [f"missing standards file: {standards_path}"]
    if not graph_path.exists():
        return [f"missing graph file: {graph_path}"]

    standards = json.loads(standards_path.read_text(encoding="utf-8"))
    graph = json.loads(graph_path.read_text(encoding="utf-8"))

    if standards.get("schema_version") != 1:
        errors.append("standards.schema_version must be 1")
    if graph.get("schema_version") != 1:
        errors.append("graph.schema_version must be 1")

    for i, var in enumerate(standards.get("variations", [])):
        for key in ("repository", "subject", "standard", "actual", "rationale", "owner", "review_after"):
            if not var.get(key) or not isinstance(var[key], str):
                errors.append(f"variations[{i}].{key} must be a non-empty string")
        ra = var.get("review_after", "")
        if ra and not _DATE_RE.match(ra):
            errors.append(f"variations[{i}].review_after must be YYYY-MM-DD, got {ra!r}")

    repo_set = {r["repository"] for r in graph.get("repositories", [])}
    for i, edge in enumerate(graph.get("edges", [])):
        if edge.get("from") not in repo_set or edge.get("to") not in repo_set:
            errors.append(f"edges[{i}] references unknown repository: {edge}")

    if graph.get("summary", {}).get("total_repositories") != len(repo_set):
        errors.append("summary.total_repositories does not match len(repositories)")
    if graph.get("summary", {}).get("internal_edges") != len(graph.get("edges", [])):
        errors.append("summary.internal_edges does not match len(edges)")
    return errors


def render_markdown(graph: dict[str, Any]) -> str:
    s = graph["summary"]
    lines: list[str] = [
        "# Estate Dependency & Toolchain Graph",
        "",
        f"Generated: `{graph['generated_on']}` | Owner: `{graph['owner']}` | "
        f"Unarchived source repos: **{s['total_repositories']}**",
        "",
        "Source policy: [`registry/toolchain-standards.json`](../registry/toolchain-standards.json) | "
        "Machine-readable graph: [`registry/toolchain-dependency-graph.json`](../registry/toolchain-dependency-graph.json)",
        "",
        "## Summary",
        "",
        f"- **Visibility**: {', '.join(f'`{k}`: {v}' for k, v in s['by_visibility'].items())}",
        f"- **Internal cross-repo edges**: **{s['internal_edges']}**",
        f"- **Annotated variations**: **{s['annotated_variations']}**",
        f"- **Detected drift items**: **{s['unannotated_drift_count']}**",
        "",
        "## Ecosystem Counts",
        "",
        "| Ecosystem | Repositories |",
        "|---|---:|",
    ]
    for eco, cnt in s["by_ecosystem"].items():
        lines.append(f"| `{eco}` | {cnt} |")

    lines.extend([
        "",
        "## Control Coverage",
        "",
        "| Control | Present | Coverage |",
        "|---|---:|---:|",
    ])
    total = max(1, s["total_repositories"])
    for ctrl, cnt in s["control_coverage"].items():
        lines.append(f"| `{ctrl}` | {cnt} / {s['total_repositories']} | {100.0 * cnt / total:.1f}% |")

    # Mermaid hub summary (counts by target repo + edge kind to stay compact and readable)
    hub_counts: Counter[tuple[str, str]] = Counter()
    for e in graph["edges"]:
        hub_counts[(e["to"], e["kind"])] += 1

    lines.extend([
        "",
        "## Shared Internal Dependency Hubs",
        "",
        "```mermaid",
        "flowchart LR",
    ])
    for idx, ((target, kind), count) in enumerate(sorted(hub_counts.items(), key=lambda x: (-x[1], x[0]))[:15]):
        tname = target.split("/", 1)[-1]
        lines.append(f'  n{idx}["{kind} ({count} repos)"] --> h{idx}["{tname}"]')
    lines.append("```")

    lines.extend([
        "",
        "## Annotated Variations",
        "",
        "| Repository | Subject | Actual | Rationale | Review After |",
        "|---|---|---|---|---|",
    ])
    for v in graph["variations"]:
        lines.append(
            f"| `{v['repository']}` | `{v['subject']}` | {v['actual']} | {v['rationale']} | `{v['review_after']}` |"
        )

    drift_by_issue: Counter[str] = Counter(d["issue"] for d in graph["unannotated_drift"])
    lines.extend([
        "",
        "## Drift Summary",
        "",
        "| Issue | Count |",
        "|---|---:|",
    ])
    for issue, cnt in sorted(drift_by_issue.items()):
        lines.append(f"| `{issue}` | {cnt} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standards", type=Path, default=DEFAULT_STANDARDS)
    parser.add_argument("--graph-out", type=Path, default=DEFAULT_GRAPH_OUT)
    parser.add_argument("--doc-out", type=Path, default=DEFAULT_DOC_OUT)
    parser.add_argument("--offline-validate", action="store_true")
    args = parser.parse_args(argv)

    if args.offline_validate:
        errors = validate_standards_and_graph(args.standards, args.graph_out)
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print(f"OK: validated {args.standards} and {args.graph_out}")
        return 0

    standards = json.loads(args.standards.read_text(encoding="utf-8"))
    graph = build_graph(standards)
    args.graph_out.parent.mkdir(parents=True, exist_ok=True)
    args.graph_out.write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.doc_out.parent.mkdir(parents=True, exist_ok=True)
    args.doc_out.write_text(render_markdown(graph), encoding="utf-8")

    errors = validate_standards_and_graph(args.standards, args.graph_out)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    s = graph["summary"]
    print(
        f"Wrote {args.graph_out} and {args.doc_out}: "
        f"repos={s['total_repositories']} edges={s['internal_edges']} "
        f"variations={s['annotated_variations']} drift={s['unannotated_drift_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
