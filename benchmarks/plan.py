#!/usr/bin/env python3
"""Validate benchmarks/matrix.yaml and compute incremental per-target execution queues."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from benchmarks.common import (
    DEFAULT_MATRIX_PATH,
    DEFAULT_RESULTS_DIR,
    DEFAULT_SCHEMA_PATH,
    load_matrix,
    result_path,
)

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SHA64_RE = re.compile(r"^[0-9a-f]{64}$")
ENDPOINT_RE = re.compile(r"^http://127\.0\.0\.1:[0-9]+/v1$")
VER_RE = re.compile(r"^v[0-9]+$")


def validate_matrix(matrix: dict[str, Any], schema_path: Path = DEFAULT_SCHEMA_PATH) -> list[str]:
    """Validate matrix.yaml structurally (and with jsonschema if installed)."""
    errors: list[str] = []
    if schema_path.is_file():
        try:
            import jsonschema  # type: ignore[import-untyped]

            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validator = jsonschema.Draft202012Validator(schema)
            for err in sorted(validator.iter_errors(matrix), key=lambda e: list(e.path)):
                loc = ".".join(str(p) for p in err.path) or "<root>"
                errors.append(f"{loc}: {err.message}")
            if errors:
                return errors
        except ImportError:
            pass

    if matrix.get("schema_version") != 1:
        errors.append("schema_version must be 1")

    targets = matrix.get("targets") or {}
    if not isinstance(targets, dict) or not targets:
        errors.append("targets must be a non-empty mapping")
        return errors
    for tid, tspec in targets.items():
        if tspec.get("max_parallel") != 1:
            errors.append(f"target {tid}: max_parallel must be 1")
        if not ENDPOINT_RE.match(str(tspec.get("endpoint", ""))):
            errors.append(f"target {tid}: endpoint must be loopback http://127.0.0.1:<port>/v1")

    model_ids: set[str] = set()
    for model in matrix.get("models") or []:
        mid = str(model.get("id", ""))
        if not mid or mid in model_ids:
            errors.append(f"duplicate or missing model id: {mid!r}")
        model_ids.add(mid)
        if not SHA40_RE.match(str(model.get("revision", ""))):
            errors.append(f"model {mid}: revision must be 40-char lowercase hex")
        if not SHA64_RE.match(str(model.get("sha256", ""))):
            errors.append(f"model {mid}: sha256 must be 64-char lowercase hex")
        if model.get("tier") not in {"primary", "lightweight"}:
            errors.append(f"model {mid}: invalid tier {model.get('tier')!r}")
        for t in model.get("enabled_targets") or []:
            if t not in targets:
                errors.append(f"model {mid}: unknown enabled_target {t!r}")

    bench_ids: set[tuple[str, str]] = set()
    for bench in matrix.get("benchmarks") or []:
        bid = str(bench.get("id", ""))
        bver = str(bench.get("version", ""))
        if not bid or not VER_RE.match(bver):
            errors.append(f"benchmark {bid!r}: invalid id or version {bver!r}")
        if (bid, bver) in bench_ids:
            errors.append(f"duplicate benchmark ({bid}, {bver})")
        bench_ids.add((bid, bver))
        for t in bench.get("applicable_targets") or []:
            if t not in targets:
                errors.append(f"benchmark {bid}: unknown applicable_target {t!r}")

    scoring = matrix.get("scoring") or {}
    if not isinstance(scoring.get("weights"), dict) or not isinstance(
        scoring.get("stability_gates"), dict
    ):
        errors.append("scoring.weights and scoring.stability_gates are required")

    return errors


def is_cell_completed(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and doc.get("status") == "completed" and not doc.get("smoke")


def build_plan(
    matrix: dict[str, Any],
    results_dir: Path = DEFAULT_RESULTS_DIR,
    target_filter: str = "all",
    models_filter: set[str] | None = None,
    benchmarks_filter: set[str] | None = None,
    include_completed: bool = False,
) -> dict[str, Any]:
    """Compute missing (target, benchmark, model) cells grouped per target and sorted by model."""
    errors = validate_matrix(matrix)
    if errors:
        raise ValueError("Invalid matrix.yaml:\n  - " + "\n  - ".join(errors))

    targets = list(matrix["targets"].keys())
    if target_filter != "all":
        if target_filter not in matrix["targets"]:
            raise ValueError(f"Unknown target: {target_filter!r}")
        targets = [target_filter]

    queues: dict[str, list[dict[str, Any]]] = {tid: [] for tid in targets}
    total_cells = 0
    completed_cells = 0

    for tid in targets:
        cells: list[dict[str, Any]] = []
        for model in matrix["models"]:
            if models_filter and model["id"] not in models_filter:
                continue
            if tid not in model["enabled_targets"]:
                continue
            for bench in matrix["benchmarks"]:
                if benchmarks_filter and bench["id"] not in benchmarks_filter:
                    continue
                if tid not in bench["applicable_targets"]:
                    continue
                total_cells += 1
                rpath = result_path(results_dir, tid, bench["id"], bench["version"], model["id"])
                done = is_cell_completed(rpath)
                if done:
                    completed_cells += 1
                if done and not include_completed:
                    continue
                cells.append(
                    {
                        "target": tid,
                        "model_id": model["id"],
                        "model_tier": model["tier"],
                        "benchmark_id": bench["id"],
                        "benchmark_version": bench["version"],
                        "runner_script": bench["runner_script"],
                        "tasks_file": bench.get("tasks_file", ""),
                        "timeout_minutes": bench["timeout_minutes"],
                        "max_steps": bench["max_steps"],
                        "result_path": str(rpath),
                    }
                )
        # Sort by (model_id, benchmark_id) so one loaded GGUF runs all its benchmarks before swap.
        cells.sort(key=lambda c: (c["model_id"], c["benchmark_id"]))
        queues[tid] = cells

    missing_cells = sum(len(v) for v in queues.values())
    return {
        "schema_version": 1,
        "queues": queues,
        "summary": {
            "total_cells": total_cells,
            "completed_cells": completed_cells,
            "missing_cells": missing_cells,
            "per_target_missing": {tid: len(v) for tid, v in queues.items()},
        },
    }


def _parse_csv_set(raw: str | None) -> set[str] | None:
    if not raw:
        return None
    vals = {item.strip() for item in raw.split(",") if item.strip()}
    return vals or None


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Validate matrix.yaml and plan incremental benchmark runs.")
    p.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX_PATH)
    p.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH)
    p.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    p.add_argument("--target", default="all")
    p.add_argument("--models", default="", help="Comma-separated model IDs filter")
    p.add_argument("--benchmarks", default="", help="Comma-separated benchmark IDs filter")
    p.add_argument("--include-completed", action="store_true", help="Include completed cells (e.g. smoke)")
    p.add_argument("--validate-only", action="store_true")
    p.add_argument("--out", type=Path, default=None)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    matrix = load_matrix(args.matrix)
    errors = validate_matrix(matrix, schema_path=args.schema)
    if errors:
        print(json.dumps({"valid": False, "errors": errors}, indent=2))
        return 1
    if args.validate_only:
        print(
            json.dumps(
                {
                    "valid": True,
                    "targets": list(matrix["targets"].keys()),
                    "models": len(matrix["models"]),
                    "benchmarks": len(matrix["benchmarks"]),
                },
                indent=2,
            )
        )
        return 0

    plan = build_plan(
        matrix,
        results_dir=args.results_dir,
        target_filter=args.target,
        models_filter=_parse_csv_set(args.models),
        benchmarks_filter=_parse_csv_set(args.benchmarks),
        include_completed=args.include_completed,
    )
    text = json.dumps(plan, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
