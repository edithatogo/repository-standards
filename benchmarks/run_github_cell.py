#!/usr/bin/env python3
"""Sequential GitHub Actions runner executor for the local-model benchmark queue."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from benchmarks.common import (
    DEFAULT_MATRIX_PATH,
    DEFAULT_RESULTS_DIR,
    REPO_ROOT,
    git_commit_and_push_file,
    load_matrix,
    result_path,
    sha256_file,
    verify_gguf_file,
    write_result_record,
)

LLAMA_CPP_SHA256 = {
    "x64": "31cc3a6bc638ac6c48dc4b1b74888f1eaadf3d14227c1e5f67daf9a49541d97a",
    "arm64": "0065ecfbffe8a790bb0d28059a3320cdc8f723b7f3f248cdc8bfc04790927715",
}


def _arch() -> str:
    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        return "x64"
    if machine in {"aarch64", "arm64"}:
        return "arm64"
    raise RuntimeError(f"Unsupported architecture: {machine}")


def _ensure_llama_server(cache_root: Path, release: str) -> Path:
    arch = _arch()
    bin_dir = cache_root / f"llama-{release}-{arch}"
    server_bin = bin_dir / "llama-server"
    if server_bin.is_file() and os.access(server_bin, os.X_OK):
        return server_bin
    bin_dir.mkdir(parents=True, exist_ok=True)
    archive = cache_root / f"llama-{release}-bin-ubuntu-{arch}.tar.gz"
    url = f"https://github.com/ggml-org/llama.cpp/releases/download/{release}/{archive.name}"
    print(f"Downloading {url}", flush=True)
    subprocess.run(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "3",
            "--max-time",
            "300",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            url,
            "-o",
            str(archive),
        ],
        check=True,
    )
    expected = LLAMA_CPP_SHA256[arch]
    actual = sha256_file(archive)
    if actual != expected:
        raise ValueError(f"llama.cpp SHA-256 mismatch: {actual} != {expected}")
    subprocess.run(
        ["tar", "-xzf", str(archive), "--no-same-owner", "--strip-components=1", "-C", str(bin_dir)],
        check=True,
    )
    archive.unlink(missing_ok=True)
    return server_bin


def _download_model(model: dict[str, Any], models_dir: Path, max_bytes: int) -> Path:
    models_dir.mkdir(parents=True, exist_ok=True)
    dest = models_dir / model["gguf_file"]
    if dest.is_file():
        try:
            verify_gguf_file(dest, model["sha256"])
            return dest
        except ValueError:
            dest.unlink(missing_ok=True)
    # Remove any prior GGUF to stay within public runner disk / cache limits.
    for existing in models_dir.glob("*.gguf"):
        existing.unlink(missing_ok=True)
    tmp = dest.with_suffix(".gguf.tmp")
    tmp.unlink(missing_ok=True)
    url = f"https://huggingface.co/{model['hf_repo']}/resolve/{model['revision']}/{model['gguf_file']}"
    print(f"Downloading model {model['id']} from {url}", flush=True)
    subprocess.run(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "3",
            "--max-time",
            "900",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            url,
            "-o",
            str(tmp),
        ],
        check=True,
    )
    tmp.rename(dest)
    verify_gguf_file(dest, model["sha256"])
    size = dest.stat().st_size
    if size > max_bytes:
        dest.unlink(missing_ok=True)
        raise ValueError(f"Model {model['id']} ({size} B) exceeds cache limit ({max_bytes} B)")
    return dest


def _wait_health(port: int, timeout_s: int = 90) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request("GET", "/health")
            resp = conn.getresponse()
            resp.read()
            if resp.status == 200:
                return True
        except (OSError, TimeoutError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(2)
    return False


def _replace_spec_type(flags: list[str], new_spec: str) -> list[str]:
    out: list[str] = []
    skip_next = False
    for tok in flags:
        if skip_next:
            skip_next = False
            continue
        if tok in {"--spec-draft-n-max", "--spec-draft-p-min"}:
            skip_next = True
            continue
        if tok == "--spec-type":
            out.extend(["--spec-type", new_spec])
            skip_next = True
            continue
        out.append(tok)
    if "--spec-type" not in out:
        out.extend(["--spec-type", new_spec])
    return out


def _start_llama_server(
    server_bin: Path,
    model_path: Path,
    model: dict[str, Any],
    port: int,
    log_path: Path,
    force_no_mtp: bool = False,
) -> tuple[subprocess.Popen[bytes], bool]:
    flags = list(model["llama_server_flags"])
    expect_mtp = bool(model["supports_mtp"]) and not force_no_mtp
    if force_no_mtp:
        flags = _replace_spec_type(flags, "none")

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = str(server_bin.parent)
    env["LLAMA_ARG_LOG_VERBOSITY"] = "4"
    cmd = [
        str(server_bin),
        "--model",
        str(model_path),
        "--alias",
        model["id"],
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--threads",
        "4",
        "--threads-batch",
        "4",
        "--batch-size",
        "1024",
        "--ubatch-size",
        "256",
        "--parallel",
        "1",
        "--jinja",
        "--chat-template-kwargs",
        '{"enable_thinking":false}',
        *flags,
    ]
    log_file = log_path.open("wb")
    proc = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT, env=env)
    healthy = _wait_health(port, timeout_s=90)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    if not healthy:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        if expect_mtp:
            print(f"MTP startup failed for {model['id']}; retrying with --spec-type none", flush=True)
            return _start_llama_server(
                server_bin, model_path, model, port, log_path, force_no_mtp=True
            )
        raise RuntimeError(f"llama-server failed to start for {model['id']}:\n{log_text[-2000:]}")
    mtp_verified = bool(
        expect_mtp and any(tok in log_text.lower() for tok in ("draft-mtp", "n_draft"))
    )
    return proc, mtp_verified


def _stop_server(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Execute sequential github-runner benchmark cells.")
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX_PATH)
    p.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    p.add_argument(
        "--cache-dir",
        type=Path,
        default=Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "rs-bench-cache",
    )
    p.add_argument("--mini-swe-bin", default=shutil.which("mini-swe-agent") or "mini-swe-agent")
    p.add_argument("--max-cells", type=int, default=4)
    p.add_argument("--max-runtime-minutes", type=int, default=240)
    p.add_argument("--branch", default="benchmarks/local-model-runs")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--no-push", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    matrix = load_matrix(args.matrix)
    target_spec = matrix["targets"]["github-runner"]
    models_by_id = {m["id"]: m for m in matrix["models"]}
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    cells = list((plan.get("queues") or {}).get("github-runner") or [])
    if args.max_cells > 0:
        cells = cells[: args.max_cells]
    if not cells:
        print("No github-runner cells to run.", flush=True)
        return 0

    server_bin = _ensure_llama_server(args.cache_dir, target_spec["llama_cpp_release"])
    models_dir = args.cache_dir / "models"
    max_bytes = int(target_spec.get("cache_limit_bytes", 8000000000))
    port = 8080
    endpoint = f"http://127.0.0.1:{port}/v1"
    mini_cfg = REPO_ROOT / "benchmarks" / "configs" / "mini-swe-agent-bench.yaml"
    deadline = time.monotonic() + args.max_runtime_minutes * 60

    current_model_id: str | None = None
    proc: subprocess.Popen[bytes] | None = None
    mtp_verified = False
    executed = 0

    try:
        for cell in cells:
            if time.monotonic() >= deadline:
                print("Reached max_runtime_minutes budget; stopping cleanly for chain.", flush=True)
                break
            model = models_by_id[cell["model_id"]]
            if current_model_id != model["id"]:
                _stop_server(proc)
                proc = None
                model_path = _download_model(model, models_dir, max_bytes)
                log_path = args.cache_dir / f"llama-{model['id']}.log"
                proc, mtp_verified = _start_llama_server(server_bin, model_path, model, port, log_path)
                current_model_id = model["id"]
                print(f"Started {model['id']} (mtp_verified={mtp_verified})", flush=True)

            with tempfile.NamedTemporaryFile("r", suffix=".json", delete=False) as tf:
                out_tmp = Path(tf.name)
            try:
                runner = REPO_ROOT / cell["runner_script"]
                tasks_file = REPO_ROOT / cell["tasks_file"]
                if cell["benchmark_id"] == "bfcl-v4-subset":
                    cmd = [
                        sys.executable,
                        str(runner),
                        "--tasks",
                        str(tasks_file),
                        "--endpoint",
                        endpoint,
                        "--model-alias",
                        model["id"],
                        "--out",
                        str(out_tmp),
                    ]
                else:
                    cmd = [
                        sys.executable,
                        str(runner),
                        "--tasks",
                        str(tasks_file),
                        "--harness",
                        "mini-swe-agent",
                        "--endpoint",
                        endpoint,
                        "--model-alias",
                        model["id"],
                        "--max-steps",
                        str(cell["max_steps"]),
                        "--timeout-minutes",
                        str(cell["timeout_minutes"]),
                        "--mini-swe-bin",
                        args.mini_swe_bin,
                        "--mini-swe-config",
                        str(mini_cfg),
                        "--out",
                        str(out_tmp),
                    ]
                if args.smoke:
                    cmd.append("--smoke")
                env = dict(os.environ)
                env["PYTHONPATH"] = str(REPO_ROOT)
                subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=True)
                payload = json.loads(out_tmp.read_text(encoding="utf-8"))
            finally:
                out_tmp.unlink(missing_ok=True)

            rdir = args.results_dir / "_smoke" if args.smoke else args.results_dir
            dest = result_path(
                rdir,
                "github-runner",
                cell["benchmark_id"],
                cell["benchmark_version"],
                model["id"],
            )
            write_result_record(
                dest,
                target_id="github-runner",
                benchmark_id=cell["benchmark_id"],
                benchmark_version=cell["benchmark_version"],
                model=model,
                status="smoke" if args.smoke else "completed",
                metrics=payload["metrics"],
                tasks=payload["tasks"],
                runtime={
                    "harness": "mini-swe-agent",
                    "backend": "llama-server",
                    "llama_cpp_release": target_spec["llama_cpp_release"],
                    "mtp_verified": mtp_verified,
                    "hardware": target_spec["hardware"],
                },
                smoke=args.smoke,
            )
            executed += 1
            print(f"Wrote {dest} (pass_rate={payload['metrics']['pass_rate']})", flush=True)
            if not args.no_push:
                msg = (
                    f"chore(bench): record github-runner {cell['benchmark_id']} "
                    f"{cell['benchmark_version']} for {model['id']}"
                )
                git_commit_and_push_file(REPO_ROOT, dest, msg, args.branch)
    finally:
        _stop_server(proc)

    print(f"Executed {executed} github-runner cell(s).", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
