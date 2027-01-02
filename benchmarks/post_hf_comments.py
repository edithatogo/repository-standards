#!/usr/bin/env python3
"""Idempotently post local-model benchmark summaries to each model's Hugging Face discussions."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from benchmarks.common import DEFAULT_MATRIX_PATH, DEFAULT_RESULTS_DIR, load_matrix

DISCUSSION_TITLE = "[Benchmark] Local CPU/NAS Agentic Evaluation"
MARKER_PREFIX = "<!-- edithatogo-local-bench-v1 digest="
LEADERBOARD_URL = (
    "https://github.com/edithatogo/repository-standards/blob/main/benchmarks/LEADERBOARD.md"
)


def format_model_comment(
    hf_repo: str,
    model_rows: list[dict[str, Any]],
    matrix: dict[str, Any],
) -> tuple[str, str]:
    """Return (markdown_body, content_digest)."""
    first = model_rows[0]
    lines = [
        f"### Local CPU/NAS Agentic Benchmark Results — `{first['model_id']}`",
        "",
        f"- **Weights:** `{first['gguf_file']}` (`{first['quant']}`, revision `{first['revision'][:12]}`)",
        f"- **MTP speculative decoding:** {'verified (`draft-mtp`)' if any(r.get('mtp_verified') for r in model_rows) else ('disabled (`--spec-type none`)' if not first['supports_mtp'] else 'fallback to non-MTP')}",
        "- **Inference:** 100% local `llama.cpp` / `llama-server` (zero cloud LLMs)",
        "",
        "| Target | Harness / Hardware | Pass Rate | Tool Validity | Median s | tok/s | Delta vs Stock Qwen3.5 | Composite |",
        "| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in sorted(model_rows, key=lambda x: x["target"]):
        tspec = matrix["targets"][r["target"]]
        hw = tspec["hardware"]
        hw_label = f"{tspec['harness']} ({hw['cpu']}, {hw['ram_gb']} GB RAM)"
        delta = (
            f"{r['delta_vs_baseline']:+.4f}" if r.get("delta_vs_baseline") is not None else "baseline"
        )
        lines.append(
            f"| `{r['target']}` | {hw_label} | {r['pass_rate']:.1%} | "
            f"{r['tool_call_validity']:.1%} | {r['median_task_seconds']:.1f} | "
            f"{r['tokens_per_second']:.1f} | {delta} | **{r['composite_score']:.4f}** |"
        )
    lines.extend(
        [
            "",
            f"Full reproducible leaderboard, matrix pins, and task verifiers: {LEADERBOARD_URL}",
        ]
    )
    body_core = "\n".join(lines)
    digest = hashlib.sha256(f"{hf_repo}\n{body_core}".encode()).hexdigest()[:16]
    body = f"{body_core}\n\n{MARKER_PREFIX}{digest} -->\n"
    return body, digest


def post_comments(
    summary: dict[str, Any],
    matrix: dict[str, Any],
    api: Any,
    username: str,
    models_filter: set[str] | None = None,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    by_repo: dict[str, list[dict[str, Any]]] = {}
    for row in summary.get("rows") or []:
        if models_filter and row["model_id"] not in models_filter:
            continue
        by_repo.setdefault(row["hf_repo"], []).append(row)

    actions: list[dict[str, Any]] = []
    for hf_repo, rows in sorted(by_repo.items()):
        body, digest = format_model_comment(hf_repo, rows, matrix)
        marker = f"{MARKER_PREFIX}{digest} -->"
        existing_num: int | None = None
        already_posted = False

        try:
            discussions = list(
                api.get_repo_discussions(
                    repo_id=hf_repo,
                    repo_type="model",
                    author=username,
                    discussion_type="discussion",
                )
            )
        except TypeError:
            discussions = list(api.get_repo_discussions(repo_id=hf_repo, repo_type="model"))

        for disc in discussions:
            if getattr(disc, "title", "") == DISCUSSION_TITLE:
                existing_num = int(disc.num)
                if not dry_run:
                    details = api.get_discussion_details(repo_id=hf_repo, discussion_num=existing_num, repo_type="model")
                    for ev in getattr(details, "events", []) or []:
                        if marker in str(getattr(ev, "content", "")):
                            already_posted = True
                            break
                break

        if already_posted:
            action = "noop"
        elif existing_num is not None:
            action = "comment"
            if not dry_run:
                api.comment_discussion(
                    repo_id=hf_repo,
                    discussion_num=existing_num,
                    comment=body,
                    repo_type="model",
                )
        else:
            action = "create"
            if not dry_run:
                api.create_discussion(
                    repo_id=hf_repo,
                    title=DISCUSSION_TITLE,
                    description=body,
                    repo_type="model",
                )
        actions.append(
            {
                "hf_repo": hf_repo,
                "action": action,
                "digest": digest,
                "existing_discussion": existing_num,
                "dry_run": dry_run,
                "preview": body if dry_run else "",
            }
        )
    return actions


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Post benchmark results to Hugging Face model pages.")
    p.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX_PATH)
    p.add_argument("--summary", type=Path, default=DEFAULT_RESULTS_DIR / "summary.json")
    p.add_argument("--models", default="", help="Comma-separated model IDs filter")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    from huggingface_hub import HfApi  # noqa: PLC0415 - lazy import keeps repo tests offline

    matrix = load_matrix(args.matrix)
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    m_filter = {x.strip() for x in args.models.split(",") if x.strip()} or None
    api = HfApi()
    who = api.whoami()
    username = str(who["name"])
    results = post_comments(summary, matrix, api, username, models_filter=m_filter, dry_run=args.dry_run)
    print(json.dumps({"hf_user": username, "dry_run": args.dry_run, "actions": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
