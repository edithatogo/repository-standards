#!/usr/bin/env python3
"""Analyze an estate dependency graph artifact for drift, gaps, and rollout waves.

Pure stdlib-only deterministic analyzer consuming the JSON emitted by
`scripts/build_dependency_graph.py` and `registry/toolchain-standards.json`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
DEFAULT_STANDARDS = Path(__file__).resolve().parents[2] / "registry" / "toolchain-standards.json"

DATA_LEGACY_PKGS = frozenset({"pandas", "openpyxl", "xlrd"})
DATA_CANONICAL_PKGS = frozenset({"polars", "pyarrow", "duckdb"})
HIGH_SIGNAL_PIP_SPREAD = frozenset(
    {"ruff", "ty", "pytest", "coverage", "hypothesis", "pydantic", "numpy", "pyarrow", "polars"}
)


def _norm_pkg(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def analyze_graph(
    graph: dict[str, Any],
    standards: dict[str, Any],
    *,
    batch_size: int = 5,
) -> dict[str, Any]:
    py_std = (standards.get("standards") or {}).get("ecosystems", {}).get("python", {})
    retired_set = {_norm_pkg(x) for x in py_std.get("retired", [])}
    friction_plugins = [_norm_pkg(x) for x in py_std.get("pytest_friction_plugins", [])]

    variations = graph.get("third_party_version_variations") or []
    repo_packages: dict[str, set[str]] = defaultdict(set)
    retired_findings: list[dict[str, Any]] = []
    version_spread: list[dict[str, Any]] = []
    unpinned_actions: list[dict[str, Any]] = []
    repo_scores: dict[str, int] = defaultdict(int)
    repo_reasons: dict[str, list[str]] = defaultdict(list)

    for entry in variations:
        if not isinstance(entry, dict):
            continue
        mgr = str(entry.get("package_manager") or "").upper()
        raw_name = str(entry.get("package_name") or "")
        versions = entry.get("versions") or {}
        if not isinstance(versions, dict):
            continue

        all_repos: set[str] = set()
        for ver, repos in versions.items():
            if not isinstance(repos, list):
                continue
            ver_str = str(ver)
            for repo in repos:
                repo_str = str(repo)
                all_repos.add(repo_str)
                if mgr == "PIP":
                    repo_packages[repo_str].add(_norm_pkg(raw_name))
                elif mgr == "ACTIONS" and not SHA40_RE.fullmatch(ver_str):
                    unpinned_actions.append(
                        {"action": raw_name, "ref": ver_str, "repository": repo_str}
                    )
                    repo_scores[repo_str] += 3
                    repo_reasons[repo_str].append(f"unpinned:{raw_name}@{ver_str}")

        if mgr == "PIP":
            pkg = _norm_pkg(raw_name)
            if pkg in retired_set:
                sorted_repos = sorted(all_repos)
                retired_findings.append(
                    {
                        "package": pkg,
                        "repo_count": len(sorted_repos),
                        "distinct_versions": len(versions),
                        "repositories": sorted_repos,
                    }
                )
                for repo_str in sorted_repos:
                    repo_scores[repo_str] += 4
                    repo_reasons[repo_str].append(f"retired:{pkg}")
            if pkg in HIGH_SIGNAL_PIP_SPREAD and len(versions) >= 3:
                top = sorted(versions.items(), key=lambda kv: -len(kv[1]))[:4]
                version_spread.append(
                    {
                        "package_manager": mgr,
                        "package": pkg,
                        "repo_count": len(all_repos),
                        "distinct_versions": len(versions),
                        "top_versions": [{"version": v, "count": len(rs)} for v, rs in top],
                    }
                )
        elif mgr == "ACTIONS" and len(versions) >= 3:
            top = sorted(versions.items(), key=lambda kv: -len(kv[1]))[:4]
            version_spread.append(
                {
                    "package_manager": mgr,
                    "package": raw_name,
                    "repo_count": len(all_repos),
                    "distinct_versions": len(versions),
                    "top_versions": [{"version": v, "count": len(rs)} for v, rs in top],
                }
            )

    retired_findings.sort(key=lambda x: (-x["repo_count"], x["package"]))
    version_spread.sort(key=lambda x: (-x["distinct_versions"], -x["repo_count"], x["package"]))
    unpinned_actions.sort(key=lambda x: (x["repository"], x["action"], x["ref"]))

    # Include unannotated drift from build_dependency_graph.py in priority score.
    unannotated_drift = graph.get("unannotated_drift") or []
    for item in unannotated_drift:
        if isinstance(item, dict) and item.get("repository"):
            repo_str = str(item["repository"])
            repo_scores[repo_str] += 5
            repo_reasons[repo_str].append(f"drift:{item.get('issue', 'unknown')}")

    # Dependency & data-plane gaps across observed Python repos.
    data_plane_gaps: list[str] = []
    httpx_without_respx: list[str] = []
    pydantic_without_polyfactory: list[str] = []
    pytest_plugin_gaps: dict[str, list[str]] = defaultdict(list)

    for repo_str, pkgs in sorted(repo_packages.items()):
        if (pkgs & DATA_LEGACY_PKGS) and not (pkgs & DATA_CANONICAL_PKGS):
            data_plane_gaps.append(repo_str)
            repo_scores[repo_str] += 2
            repo_reasons[repo_str].append("gap:data_plane")
        if "httpx" in pkgs and "respx" not in pkgs:
            httpx_without_respx.append(repo_str)
        if "pydantic" in pkgs and "polyfactory" not in pkgs:
            pydantic_without_polyfactory.append(repo_str)
        if "pytest" in pkgs:
            for plugin in friction_plugins:
                if plugin not in pkgs:
                    pytest_plugin_gaps[plugin].append(repo_str)

    # Identify Python repos eligible for rollout waves.
    python_repos = {
        str(r["repository"])
        for r in (graph.get("repositories") or [])
        if isinstance(r, dict)
        and r.get("status") == "observed"
        and "python" in (r.get("ecosystems") or [])
    }
    scored_repos = sorted(
        (
            {
                "repository": repo_str,
                "score": score,
                "reasons": sorted(set(repo_reasons[repo_str])),
            }
            for repo_str, score in repo_scores.items()
            if score > 0 and (not python_repos or repo_str in python_repos)
        ),
        key=lambda x: (-x["score"], x["repository"]),
    )

    waves: list[list[str]] = []
    size = max(1, batch_size)
    for i in range(0, len(scored_repos), size):
        waves.append([item["repository"] for item in scored_repos[i : i + size]])

    return {
        "schema_version": 1,
        "generated_on": graph.get("generated_on"),
        "owner": graph.get("owner"),
        "summary": {
            "retired_packages_active": len(retired_findings),
            "unpinned_action_refs": len(unpinned_actions),
            "high_spread_packages": len(version_spread),
            "unannotated_drift": len(unannotated_drift),
            "data_plane_gaps": len(data_plane_gaps),
            "httpx_without_respx": len(httpx_without_respx),
            "pydantic_without_polyfactory": len(pydantic_without_polyfactory),
            "prioritized_python_repos": len(scored_repos),
            "wave_count": len(waves),
            "batch_size": size,
        },
        "retired_findings": retired_findings,
        "unpinned_actions": unpinned_actions,
        "version_spread": version_spread,
        "unannotated_drift": unannotated_drift,
        "gaps": {
            "data_plane_missing_arrow_polars_duckdb": data_plane_gaps,
            "httpx_without_respx": httpx_without_respx,
            "pydantic_without_polyfactory": pydantic_without_polyfactory,
            "pytest_friction_plugins_missing_counts": {
                k: len(v) for k, v in sorted(pytest_plugin_gaps.items())
            },
        },
        "prioritized_repos": scored_repos,
        "waves": waves,
    }


def render_markdown(advisory: dict[str, Any]) -> str:
    s = advisory["summary"]
    lines = [
        "# Estate Dependency Advisory",
        "",
        f"Graph date: `{advisory.get('generated_on')}` | Owner: `{advisory.get('owner')}`",
        "",
        "| Metric | Count |",
        "| --- | ---: |",
        f"| Retired Python packages still active | {s['retired_packages_active']} |",
        f"| Unpinned GitHub Action references | {s['unpinned_action_refs']} |",
        f"| High-spread PIP/Actions packages (>=3 versions) | {s['high_spread_packages']} |",
        f"| Unannotated graph drift | {s['unannotated_drift']} |",
        f"| Data-plane gaps (pandas/openpyxl without polars/pyarrow/duckdb) | {s['data_plane_gaps']} |",
        f"| `httpx` repos missing `respx` | {s['httpx_without_respx']} |",
        f"| `pydantic` repos missing `polyfactory` | {s['pydantic_without_polyfactory']} |",
        "",
    ]

    if advisory["retired_findings"]:
        lines.append("## Retired Packages Still Active")
        lines.append("")
        for item in advisory["retired_findings"]:
            sample = ", ".join(item["repositories"][:5])
            more = f" (+{item['repo_count'] - 5} more)" if item["repo_count"] > 5 else ""
            lines.append(
                f"- `{item['package']}`: **{item['repo_count']}** repos "
                f"({item['distinct_versions']} versions) — {sample}{more}"
            )
        lines.append("")

    if advisory["unpinned_actions"]:
        lines.append("## Unpinned GitHub Actions (Non-SHA)")
        lines.append("")
        for item in advisory["unpinned_actions"][:20]:
            lines.append(f"- `{item['repository']}`: `{item['action']}@{item['ref']}`")
        if len(advisory["unpinned_actions"]) > 20:
            lines.append(f"- ... (+{len(advisory['unpinned_actions']) - 20} more)")
        lines.append("")

    if advisory["waves"]:
        lines.append(f"## Prioritized Rollout Waves (batch size {s['batch_size']})")
        lines.append("")
        for idx, wave in enumerate(advisory["waves"][:5], 1):
            lines.append(f"{idx}. " + ", ".join(f"`{r}`" for r in wave))
        lines.append("")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph-in", type=Path, required=True)
    parser.add_argument("--standards", type=Path, default=DEFAULT_STANDARDS)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--md-out", type=Path, default=None)
    parser.add_argument("--batch-size", type=int, default=5)
    args = parser.parse_args(argv)

    graph = json.loads(args.graph_in.read_text(encoding="utf-8"))
    standards = json.loads(args.standards.read_text(encoding="utf-8"))
    advisory = analyze_graph(graph, standards, batch_size=args.batch_size)
    md = render_markdown(advisory)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(advisory, indent=2) + "\n", encoding="utf-8")
    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(md, encoding="utf-8")
    if args.json_out is None and args.md_out is None:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
