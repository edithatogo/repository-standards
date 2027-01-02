#!/usr/bin/env python3
"""Aggregate benchmark results, render LEADERBOARD.md, and auto-promote winning models."""

from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
from pathlib import Path
from typing import Any

from benchmarks.common import (
    DEFAULT_MATRIX_PATH,
    DEFAULT_RESULTS_DIR,
    REPO_ROOT,
    compute_composite_score,
    load_matrix,
    utc_now_iso,
)

DEFAULT_LEADERBOARD_PATH = REPO_ROOT / "benchmarks" / "LEADERBOARD.md"
HERMES_DEFAULT_PATH = REPO_ROOT / "benchmarks" / "hermes-default-model.json"
TIER_TO_MAINTENANCE = {"primary": "accurate", "lightweight": "fast"}


def load_result_records(results_dir: Path, include_smoke: bool = False) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not results_dir.is_dir():
        return records
    for path in sorted(results_dir.rglob("*.json")):
        if path.name == "summary.json":
            continue
        if not include_smoke and "_smoke" in path.parts:
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict) or doc.get("schema_version") != 1:
            continue
        if doc.get("status") == "completed" or (include_smoke and doc.get("status") == "smoke"):
            records.append(doc)
    return records


def aggregate_summary(
    matrix: dict[str, Any],
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    scoring = matrix["scoring"]
    weights = scoring["weights"]
    ref_s = float(scoring["wall_clock_reference_seconds"])
    gates = scoring["stability_gates"]
    benches_by_key = {(b["id"], b["version"]): b for b in matrix["benchmarks"]}

    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for rec in records:
        key = (rec["target"], rec["model"]["tier"], rec["model"]["id"])
        grouped.setdefault(key, []).append(rec)

    baselines: dict[tuple[str, str], float] = {}
    rows: list[dict[str, Any]] = []

    for (target_id, tier, model_id), items in sorted(grouped.items()):
        expected_benches = [
            b for b in matrix["benchmarks"] if target_id in b["applicable_targets"]
        ]
        scores = []
        pass_rates = []
        tool_validities = []
        medians = []
        tps_vals = []
        oom_rates = []
        mtp_any = False
        per_bench: dict[str, Any] = {}
        model_meta = items[0]["model"]

        for rec in items:
            bkey = (rec["benchmark_id"], rec["benchmark_version"])
            bw = benches_by_key.get(bkey, {}).get("metric_weights", weights)
            sc = compute_composite_score(rec, bw, ref_s)
            m = rec["metrics"]
            scores.append(sc)
            pass_rates.append(float(m.get("pass_rate", 0.0)))
            tool_validities.append(float(m.get("tool_call_validity", 0.0)))
            medians.append(float(m.get("median_task_seconds", 0.0)))
            if float(m.get("tokens_per_second", 0.0)) > 0:
                tps_vals.append(float(m["tokens_per_second"]))
            oom_rates.append(float(m.get("oom_or_crash_rate", 0.0)))
            if (rec.get("runtime") or {}).get("mtp_verified"):
                mtp_any = True
            per_bench[rec["benchmark_id"]] = {
                "version": rec["benchmark_version"],
                "pass_rate": round(float(m.get("pass_rate", 0.0)), 4),
                "tool_call_validity": round(float(m.get("tool_call_validity", 0.0)), 4),
                "wall_clock_seconds": round(float(m.get("wall_clock_seconds", 0.0)), 2),
                "tokens_per_second": round(float(m.get("tokens_per_second", 0.0)), 2),
                "oom_or_crash_rate": round(float(m.get("oom_or_crash_rate", 0.0)), 4),
                "composite_score": sc,
            }

        completed_ratio = len(items) / max(len(expected_benches), 1)
        mean_oom = max(oom_rates) if oom_rates else 0.0
        mean_tc = statistics.mean(tool_validities) if tool_validities else 0.0
        composite = round(statistics.mean(scores), 4) if scores else 0.0
        gate_reasons: list[str] = []
        if mean_oom > float(gates["max_oom_or_crash_rate"]):
            gate_reasons.append(f"oom_rate {mean_oom:.2f} > {gates['max_oom_or_crash_rate']}")
        if mean_tc < float(gates["min_tool_call_validity"]):
            gate_reasons.append(f"tool_validity {mean_tc:.2f} < {gates['min_tool_call_validity']}")
        if completed_ratio < float(gates["min_benchmarks_completed_ratio"]):
            gate_reasons.append(
                f"coverage {completed_ratio:.2f} < {gates['min_benchmarks_completed_ratio']}"
            )

        is_baseline = any(
            m["id"] == model_id and m.get("is_baseline") for m in matrix["models"]
        )
        if is_baseline:
            baselines[(target_id, tier)] = composite

        rows.append(
            {
                "target": target_id,
                "tier": tier,
                "model_id": model_id,
                "hf_repo": model_meta["hf_repo"],
                "gguf_file": model_meta["gguf_file"],
                "revision": model_meta["revision"],
                "sha256": model_meta["sha256"],
                "quant": model_meta["quant"],
                "supports_mtp": bool(model_meta["supports_mtp"]),
                "mtp_verified": mtp_any,
                "is_baseline": is_baseline,
                "benchmarks_completed": len(items),
                "benchmarks_expected": len(expected_benches),
                "pass_rate": round(statistics.mean(pass_rates), 4),
                "tool_call_validity": round(mean_tc, 4),
                "median_task_seconds": round(statistics.median(medians), 2) if medians else 0.0,
                "tokens_per_second": round(statistics.mean(tps_vals), 2) if tps_vals else 0.0,
                "oom_or_crash_rate": round(mean_oom, 4),
                "composite_score": composite,
                "eligible_for_promotion": len(gate_reasons) == 0,
                "gate_reasons": gate_reasons,
                "per_benchmark": per_bench,
            }
        )

    for row in rows:
        base = baselines.get((row["target"], row["tier"]))
        row["delta_vs_baseline"] = round(row["composite_score"] - base, 4) if base is not None else None

    rows.sort(key=lambda r: (r["target"], r["tier"], -r["composite_score"], r["model_id"]))

    winners: dict[str, dict[str, dict[str, Any]]] = {}
    for target_id in matrix["targets"]:
        winners[target_id] = {}
        for tier in ("primary", "lightweight"):
            candidates = [
                r
                for r in rows
                if r["target"] == target_id and r["tier"] == tier and r["eligible_for_promotion"]
            ]
            if candidates:
                winners[target_id][tier] = candidates[0]

    return {
        "schema_version": 1,
        "generated_at": utc_now_iso(),
        "total_records": len(records),
        "rows": rows,
        "winners": winners,
    }


def render_leaderboard(summary: dict[str, Any], matrix: dict[str, Any]) -> str:
    lines = [
        "# Local-Model Benchmark Leaderboard",
        "",
        f"Generated: `{summary['generated_at']}` | Completed result records: `{summary['total_records']}`",
        "",
        "Composite score weights: "
        + ", ".join(f"`{k}={v}`" for k, v in matrix["scoring"]["weights"].items())
        + ".",
        "",
    ]
    for target_id, tspec in matrix["targets"].items():
        hw = tspec["hardware"]
        lines.extend(
            [
                f"## Target: `{target_id}` ({tspec['harness']})",
                "",
                f"- Hardware: `{hw['cpu']}`, `{hw['ram_gb']} GB RAM`, `{hw['accelerator']}`",
                f"- Backend: `{tspec['backend']}`",
                "",
            ]
        )
        for tier in ("primary", "lightweight"):
            tier_rows = [r for r in summary["rows"] if r["target"] == target_id and r["tier"] == tier]
            if not tier_rows:
                continue
            lines.extend(
                [
                    f"### Tier: `{tier}`",
                    "",
                    "| Model | Quant | MTP | Coverage | Pass Rate | Tool Validity | Median s | tok/s | Delta vs Baseline | Composite | Promotable |",
                    "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
                ]
            )
            winner = (summary.get("winners", {}).get(target_id) or {}).get(tier)
            for r in tier_rows:
                delta = f"{r['delta_vs_baseline']:+.4f}" if r["delta_vs_baseline"] is not None else "n/a"
                mtp = "verified" if r["mtp_verified"] else ("off" if not r["supports_mtp"] else "fallback")
                cov = f"{r['benchmarks_completed']}/{r['benchmarks_expected']}"
                badge = "winner" if winner and winner["model_id"] == r["model_id"] else ("yes" if r["eligible_for_promotion"] else "no")
                lines.append(
                    f"| `{r['model_id']}` | `{r['quant']}` | {mtp} | {cov} | "
                    f"{r['pass_rate']:.1%} | {r['tool_call_validity']:.1%} | "
                    f"{r['median_task_seconds']:.1f} | {r['tokens_per_second']:.1f} | "
                    f"{delta} | **{r['composite_score']:.4f}** | {badge} |"
                )
            lines.append("")
    return "\n".join(lines) + "\n"


def apply_promotions(
    summary: dict[str, Any],
    repo_root: Path = REPO_ROOT,
    dry_run: bool = False,
) -> list[str]:
    """Update default model references in repository-standards for eligible winners."""
    changes: list[str] = []
    winners = summary.get("winners") or {}

    gh_winners = winners.get("github-runner") or {}
    if gh_winners:
        manifest_path = repo_root / "managed-files" / "manifest.json"
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            tiers = manifest.get("local_agentic_maintenance", {}).get("tiers", {})
            updated_manifest = False
            for bench_tier, maint_tier in TIER_TO_MAINTENANCE.items():
                w = gh_winners.get(bench_tier)
                if not w or maint_tier not in tiers:
                    continue
                cur = tiers[maint_tier]
                if cur.get("model_repo") != w["hf_repo"] or cur.get("model_file") != w["gguf_file"]:
                    cur["model_repo"] = w["hf_repo"]
                    cur["model_file"] = w["gguf_file"]
                    cur["model_revision"] = w["revision"]
                    cur["model_sha256"] = w["sha256"]
                    cur["model_alias"] = w["model_id"]
                    updated_manifest = True
                    changes.append(f"github-runner/{bench_tier} -> {w['model_id']} ({w['hf_repo']})")
            if updated_manifest and not dry_run:
                manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        lam_path = repo_root / "scripts" / "local_agent_maintenance.py"
        if lam_path.is_file() and changes:
            text = lam_path.read_text(encoding="utf-8")
            for bench_tier, maint_tier in TIER_TO_MAINTENANCE.items():
                w = gh_winners.get(bench_tier)
                if not w:
                    continue
                pattern = re.compile(
                    rf'("{maint_tier}":\s*ModelTierSpec\(\s*tier="{maint_tier}",\s*'
                    rf'model_repo=")[^"]+(",\s*model_file=")[^"]+(",\s*model_alias=")[^"]+'
                )
                repl = rf'\g<1>{w["hf_repo"]}\g<2>{w["gguf_file"]}\g<3>{w["model_id"]}'
                text = pattern.sub(repl, text)
            if not dry_run:
                lam_path.write_text(text, encoding="utf-8")

        primary_w = gh_winners.get("primary")
        fast_w = gh_winners.get("lightweight")
        for cfg_path, target_w in [
            (repo_root / "config" / "mini_swe_agent.yaml", primary_w),
            *[(p, fast_w) for p in sorted((repo_root / "configs" / "mini-swe-agent").glob("*.yaml"))],
        ]:
            if target_w and cfg_path.is_file():
                raw = cfg_path.read_text(encoding="utf-8")
                new_raw = re.sub(
                    r"(model_name:\s*openai/)[A-Za-z0-9._-]+",
                    rf"\g<1>{target_w['model_id']}",
                    raw,
                )
                if new_raw != raw and not dry_run:
                    cfg_path.write_text(new_raw, encoding="utf-8")

    nas_winners = winners.get("pleiadesnas") or {}
    if nas_winners and (repo_root / "benchmarks").is_dir():
        hermes_path = repo_root / "benchmarks" / "hermes-default-model.json"
        doc = (
            json.loads(hermes_path.read_text(encoding="utf-8"))
            if hermes_path.is_file()
            else {"schema_version": 1, "target": "pleiadesnas", "harness": "hermes-agent", "tiers": {}}
        )
        updated_hermes = False
        for tier, w in nas_winners.items():
            cur = doc["tiers"].get(tier) or {}
            if cur.get("model_id") != w["model_id"] or cur.get("revision") != w["revision"]:
                doc["tiers"][tier] = {
                    "model_id": w["model_id"],
                    "hf_repo": w["hf_repo"],
                    "gguf_file": w["gguf_file"],
                    "revision": w["revision"],
                    "sha256": w["sha256"],
                    "quant": w["quant"],
                    "supports_mtp": bool(w["supports_mtp"]),
                }
                updated_hermes = True
                changes.append(f"pleiadesnas/{tier} -> {w['model_id']} ({w['hf_repo']})")
        if updated_hermes and not dry_run:
            hermes_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")

    return changes


def _open_or_update_pr(repo_root: Path, leaderboard_path: Path, changes: list[str]) -> None:
    branch = "chore/benchmark-leaderboard-and-promotion"
    subprocess.run(["git", "checkout", "-B", branch], cwd=repo_root, check=True)
    subprocess.run(["git", "add", "benchmarks/"], cwd=repo_root, check=True)
    if changes:
        for p in ("managed-files/manifest.json", "scripts/local_agent_maintenance.py", "config/mini_swe_agent.yaml", "configs/mini-swe-agent"):
            if (repo_root / p).exists():
                subprocess.run(["git", "add", p], cwd=repo_root, check=True)
    diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo_root, check=False)
    if diff.returncode == 0:
        print("No promotion or leaderboard changes to commit.", flush=True)
        return
    msg = "chore(bench): update leaderboard and promote winning local models"
    subprocess.run(["git", "commit", "-m", msg], cwd=repo_root, check=True)
    subprocess.run(["git", "push", "-u", "--force-with-lease", "origin", branch], cwd=repo_root, check=True)
    body = "Automated benchmark aggregation & promotion.\n\n" + (
        "\n".join(f"- {c}" for c in changes) if changes else "- Leaderboard refresh (no default model changes)."
    )
    existing = subprocess.run(
        ["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "number"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    prs = json.loads(existing.stdout or "[]")
    if prs:
        subprocess.run(
            ["gh", "pr", "edit", str(prs[0]["number"]), "--body", body],
            cwd=repo_root,
            check=True,
        )
    else:
        subprocess.run(
            ["gh", "pr", "create", "--base", "main", "--head", branch, "--title", msg, "--body", body],
            cwd=repo_root,
            check=True,
        )
    _ = leaderboard_path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Publish benchmark leaderboard and promote winning models.")
    p.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX_PATH)
    p.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    p.add_argument("--summary-out", type=Path, default=None)
    p.add_argument("--leaderboard-out", type=Path, default=DEFAULT_LEADERBOARD_PATH)
    p.add_argument("--include-smoke", action="store_true")
    p.add_argument("--apply-promotion", action="store_true")
    p.add_argument("--open-pr", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    matrix = load_matrix(args.matrix)
    records = load_result_records(args.results_dir, include_smoke=args.include_smoke)
    summary = aggregate_summary(matrix, records)
    leaderboard_md = render_leaderboard(summary, matrix)
    summary_out = args.summary_out or (args.results_dir / "summary.json")

    if not args.dry_run:
        summary_out.parent.mkdir(parents=True, exist_ok=True)
        summary_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        args.leaderboard_out.parent.mkdir(parents=True, exist_ok=True)
        args.leaderboard_out.write_text(leaderboard_md, encoding="utf-8")

    changes: list[str] = []
    if args.apply_promotion:
        changes = apply_promotions(summary, repo_root=REPO_ROOT, dry_run=args.dry_run)

    print(json.dumps({"total_records": len(records), "promotions": changes, "dry_run": args.dry_run}, indent=2))
    if args.open_pr and not args.dry_run:
        _open_or_update_pr(REPO_ROOT, args.leaderboard_out, changes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
