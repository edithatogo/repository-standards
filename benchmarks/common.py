"""Shared helpers for the declarative local-model benchmarking pipeline."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX_PATH = REPO_ROOT / "benchmarks" / "matrix.yaml"
DEFAULT_SCHEMA_PATH = REPO_ROOT / "benchmarks" / "matrix.schema.json"
DEFAULT_RESULTS_DIR = REPO_ROOT / "benchmarks" / "results"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_matrix(matrix_path: Path = DEFAULT_MATRIX_PATH) -> dict[str, Any]:
    data = yaml.safe_load(matrix_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Matrix must be a YAML mapping: {matrix_path}")
    return data


def validate_loopback_endpoint(endpoint: str) -> str:
    parsed = urlsplit(endpoint)
    if parsed.scheme != "http" or parsed.hostname not in LOOPBACK_HOSTS:
        raise ValueError(f"Refusing non-loopback inference endpoint: {endpoint!r}")
    return endpoint.rstrip("/")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_gguf_file(path: Path, expected_sha256: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"GGUF file missing: {path}")
    with path.open("rb") as handle:
        magic = handle.read(4)
    if magic != b"GGUF":
        raise ValueError(f"Invalid GGUF magic header in {path}: {magic!r}")
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {path}: got {actual}, expected {expected_sha256}")


def result_path(
    results_dir: Path,
    target_id: str,
    benchmark_id: str,
    benchmark_version: str,
    model_id: str,
) -> Path:
    return results_dir / target_id / benchmark_id / benchmark_version / f"{model_id}.json"


def compute_composite_score(
    record: dict[str, Any],
    weights: dict[str, float],
    wall_clock_reference_seconds: float,
) -> float:
    metrics = record.get("metrics") or {}
    pass_rate = float(metrics.get("pass_rate", 0.0))
    tool_validity = float(metrics.get("tool_call_validity", 0.0))
    wall_s = max(float(metrics.get("wall_clock_seconds", wall_clock_reference_seconds)), 1.0)
    ref_s = max(float(wall_clock_reference_seconds), 1.0)
    timeouts = int(metrics.get("timeouts", 0))
    total_tasks = max(int(metrics.get("total_tasks", 1)), 1)
    timeout_penalty = timeouts / total_tasks
    efficiency = min(1.0, ref_s / (wall_s + ref_s * 0.25)) * max(0.0, 1.0 - 0.5 * timeout_penalty)
    oom_rate = float(metrics.get("oom_or_crash_rate", 0.0))
    stability = max(0.0, 1.0 - oom_rate)
    score = (
        weights.get("pass_rate", 0.5) * pass_rate
        + weights.get("tool_call_validity", 0.2) * tool_validity
        + weights.get("wall_clock_efficiency", 0.15) * efficiency
        + weights.get("stability", 0.15) * stability
    )
    return round(score, 4)


def write_result_record(
    path: Path,
    *,
    target_id: str,
    benchmark_id: str,
    benchmark_version: str,
    model: dict[str, Any],
    status: str,
    metrics: dict[str, Any],
    tasks: list[dict[str, Any]],
    runtime: dict[str, Any],
    smoke: bool = False,
) -> dict[str, Any]:
    record = {
        "schema_version": 1,
        "status": status,
        "smoke": smoke,
        "recorded_at": utc_now_iso(),
        "target": target_id,
        "benchmark_id": benchmark_id,
        "benchmark_version": benchmark_version,
        "model": {
            "id": model["id"],
            "hf_repo": model["hf_repo"],
            "gguf_file": model["gguf_file"],
            "revision": model["revision"],
            "sha256": model["sha256"],
            "quant": model["quant"],
            "tier": model["tier"],
            "supports_mtp": bool(model["supports_mtp"]),
        },
        "runtime": runtime,
        "metrics": metrics,
        "tasks": tasks,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def git_commit_and_push_file(
    repo_dir: Path,
    file_path: Path,
    commit_message: str,
    branch: str,
    max_retries: int = 4,
) -> None:
    rel = file_path.resolve().relative_to(repo_dir.resolve())
    for attempt in range(1, max_retries + 1):
        subprocess.run(["git", "add", str(rel)], cwd=repo_dir, check=True)
        diff = subprocess.run(
            ["git", "diff", "--cached", "--quiet"], cwd=repo_dir, check=False
        )
        if diff.returncode != 0:
            subprocess.run(["git", "commit", "-m", commit_message], cwd=repo_dir, check=True)
        pull = subprocess.run(
            ["git", "pull", "--rebase", "origin", branch],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if pull.returncode != 0:
            subprocess.run(["git", "rebase", "--abort"], cwd=repo_dir, check=False)
            if attempt == max_retries:
                raise RuntimeError(f"git pull --rebase failed: {pull.stderr}")
            time.sleep(2 * attempt)
            continue
        push = subprocess.run(
            ["git", "push", "origin", f"HEAD:{branch}"],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if push.returncode == 0:
            return
        if attempt == max_retries:
            raise RuntimeError(f"git push failed after {max_retries} attempts: {push.stderr}")
        time.sleep(2 * attempt)
