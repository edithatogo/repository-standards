"""Resolve and execute declarative .github/standards.json recipes in one pass."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
ALLOWED_KEYS = {
    "schema_version",
    "standards_ref",
    "profile",
    "recipes",
    "exclude_recipes",
    "overrides",
}
ALLOWED_OVERRIDES = {
    "release_mode",
    "frozen_paths",
    "required_check",
    "task_runner",
    "readme_required_sections",
    "publish_target",
}


def validate_manifest(manifest: dict[str, Any], catalog: dict[str, Any]) -> list[str]:
    """Validate a consumer .github/standards.json manifest against the central catalog."""
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]

    extra = sorted(set(manifest.keys()) - ALLOWED_KEYS)
    if extra:
        errors.append(f"unexpected top-level keys: {extra}")

    if manifest.get("schema_version") != 1:
        errors.append("schema_version must be 1")

    ref = manifest.get("standards_ref")
    if not isinstance(ref, str) or not SHA40_RE.match(ref):
        errors.append("standards_ref must be a 40-character lowercase hex commit SHA")

    profiles = catalog.get("profiles") or {}
    profile = manifest.get("profile")
    if profile not in profiles:
        errors.append(f"unknown profile: {profile!r}")

    known_recipes = set((catalog.get("recipes") or {}).keys())
    for field in ("recipes", "exclude_recipes"):
        val = manifest.get(field)
        if val is None:
            continue
        if not isinstance(val, list) or not all(isinstance(item, str) for item in val):
            errors.append(f"{field} must be a list of recipe slug strings")
            continue
        unknown = sorted(set(val) - known_recipes)
        if unknown:
            errors.append(f"{field} contains unknown recipe(s): {unknown}")

    overrides = manifest.get("overrides")
    if overrides is not None:
        if not isinstance(overrides, dict):
            errors.append("overrides must be an object")
        else:
            bad_ov = sorted(set(overrides.keys()) - ALLOWED_OVERRIDES)
            if bad_ov:
                errors.append(f"unexpected override keys: {bad_ov}")

    return errors


def resolve_plan(manifest: dict[str, Any], catalog: dict[str, Any]) -> dict[str, Any]:
    """Resolve enabled checks, workflows, and estate recipes from manifest + catalog."""
    errors = validate_manifest(manifest, catalog)
    if errors:
        raise ValueError("; ".join(errors))

    profile = manifest["profile"]
    base_slugs = list(catalog["profiles"][profile])
    extra_slugs = list(manifest.get("recipes") or [])
    excluded = set(manifest.get("exclude_recipes") or [])

    enabled_slugs = [
        slug for slug in dict.fromkeys(base_slugs + extra_slugs) if slug not in excluded
    ]
    recipes = catalog["recipes"]
    checks: list[dict[str, Any]] = []
    workflows: list[dict[str, Any]] = []
    estate: list[dict[str, Any]] = []

    for slug in enabled_slugs:
        spec = recipes[slug]
        entry = {"slug": slug, **spec}
        kind = spec["kind"]
        if kind == "check":
            checks.append(entry)
        elif kind == "workflow":
            workflows.append(entry)
        elif kind == "estate":
            estate.append(entry)

    return {
        "schema_version": 1,
        "standards_ref": manifest["standards_ref"],
        "profile": profile,
        "enabled_recipes": enabled_slugs,
        "checks": checks,
        "workflows": workflows,
        "estate": estate,
        "overrides": manifest.get("overrides") or {},
    }


def run_resolved_checks(
    plan: dict[str, Any],
    repo_dir: Path,
    standards_dir: Path,
) -> dict[str, Any]:
    """Execute all enabled kind=='check' recipes against repo_dir in a single pass."""
    results: list[dict[str, Any]] = []
    is_data_repo = plan.get("profile") == "data-pipeline"
    overrides = plan.get("overrides") or {}
    for check in plan["checks"]:
        script = standards_dir / check["entrypoint"]
        cmd = [sys.executable, str(script), "--repo", str(repo_dir)]
        if check["slug"] == "renovate-governance":
            cmd.extend(["--scope", "renovate"])
            for path_glob in overrides.get("frozen_paths") or []:
                if isinstance(path_glob, str):
                    cmd.extend(["--frozen-path", path_glob])
        elif check["slug"] == "reuse-fair2-hygiene":
            cmd.extend(["--scope", "rights"])
            if is_data_repo:
                cmd.append("--data-repo")
        elif check["slug"] == "readme-contract":
            for sec in overrides.get("readme_required_sections") or []:
                if isinstance(sec, str):
                    cmd.extend(["--required-section", sec])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        parsed: Any = None
        try:
            parsed = json.loads(proc.stdout) if proc.stdout.strip() else None
        except ValueError:
            parsed = {"raw": proc.stdout.strip()[:400]}
        results.append(
            {
                "slug": check["slug"],
                "advisory": bool(check.get("advisory", True)),
                "returncode": proc.returncode,
                "passed": proc.returncode == 0,
                "owning_issues": check.get("owning_issues", []),
                "output": parsed,
                "stderr": proc.stderr.strip()[:400] if proc.stderr else "",
            }
        )
    passed_count = sum(1 for r in results if r["passed"])
    return {
        "profile": plan["profile"],
        "standards_ref": plan["standards_ref"],
        "total_checks": len(results),
        "passed_checks": passed_count,
        "failed_checks": len(results) - passed_count,
        "results": results,
    }


def render_markdown_report(summary: dict[str, Any]) -> str:
    """Render a compact Markdown summary table of resolved recipe checks."""
    lines = [
        f"## Declarative Standards Recipe Report (`{summary['profile']}`)",
        "",
        f"- Pinned `standards_ref`: `{summary['standards_ref']}`",
        f"- Checks passed: **{summary['passed_checks']}/{summary['total_checks']}**",
        "",
        "| Recipe | Status | Advisory | Issues |",
        "| --- | :---: | :---: | --- |",
    ]
    for item in summary["results"]:
        status = "pass" if item["passed"] else "findings"
        adv = "yes" if item["advisory"] else "no"
        issues = ", ".join(f"#{n}" for n in item.get("owning_issues", [])) or "-"
        lines.append(f"| `{item['slug']}` | {status} | {adv} | {issues} |")
    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Resolve and run .github/standards.json recipes")
    parser.add_argument("--manifest", type=Path, required=True, help="Path to .github/standards.json")
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("profiles/standards-recipes.json"),
        help="Path to central recipe catalog",
    )
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository path")
    parser.add_argument(
        "--standards-dir",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Root of repository-standards checkout",
    )
    parser.add_argument("--run-checks", action="store_true", help="Execute resolved check scripts")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON output")
    parser.add_argument("--md-out", type=Path, default=None, help="Write Markdown report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    plan = resolve_plan(manifest, catalog)

    payload: dict[str, Any] = plan
    if args.run_checks:
        summary = run_resolved_checks(plan, args.repo.resolve(), args.standards_dir.resolve())
        payload = {"plan": plan, "execution": summary}
        if args.md_out:
            args.md_out.parent.mkdir(parents=True, exist_ok=True)
            args.md_out.write_text(render_markdown_report(summary), encoding="utf-8")

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
