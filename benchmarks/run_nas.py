#!/usr/bin/env python3
"""Sequential pleiadesnas runner executor using hermes-agent + ephemeral llama-server container."""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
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
    write_result_record,
)
from benchmarks.plan import build_plan

BENCH_CONTAINER = "llama-server-bench"
BENCH_PORT = 11438
MIN_AVAILABLE_RAM_GIB = 10.0


def _ssh(host: str, script: str, local_nas: bool = False, check: bool = True) -> subprocess.CompletedProcess[str]:
    if local_nas:
        return subprocess.run(["bash", "-lc", script], capture_output=True, text=True, check=check)
    return subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, "bash", "-s"],
        input=script,
        capture_output=True,
        text=True,
        check=check,
    )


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


def _check_nas_ram(host: str, local_nas: bool) -> float:
    proc = _ssh(host, "awk '/MemAvailable/ {printf \"%.2f\", $2/1048576}' /proc/meminfo", local_nas=local_nas)
    avail = float(proc.stdout.strip())
    if avail < MIN_AVAILABLE_RAM_GIB:
        raise RuntimeError(f"pleiadesnas MemAvailable too low: {avail:.2f} GiB < {MIN_AVAILABLE_RAM_GIB:.1f} GiB")
    return avail


REMOTE_RUNNER_DIR = "$HOME/.cache/rs-bench-runner"


def _sync_runner_to_nas(host: str, local_nas: bool, remote_dir: str = REMOTE_RUNNER_DIR) -> None:
    if local_nas:
        subprocess.run(["bash", "-lc", f'rm -rf "{remote_dir}" && mkdir -p "{remote_dir}"'], check=True)
        subprocess.run(["bash", "-lc", f'cp -r {shlex.quote(str(REPO_ROOT / "benchmarks"))} "{remote_dir}"'], check=True)
        return
    _ssh(host, f'rm -rf "{remote_dir}" && mkdir -p "{remote_dir}"', local_nas=False)
    tar_proc = subprocess.Popen(
        ["tar", "-czf", "-", "-C", str(REPO_ROOT), "benchmarks"],
        stdout=subprocess.PIPE,
    )
    ssh_proc = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", host, f'tar -xzf - -C "{remote_dir}"'],
        stdin=tar_proc.stdout,
        capture_output=True,
        text=True,
        check=True,
    )
    tar_proc.wait(timeout=30)
    if ssh_proc.returncode != 0:
        raise RuntimeError(f"Failed syncing runner to NAS: {ssh_proc.stderr}")


def _ensure_nas_model(host: str, local_nas: bool, model: dict[str, Any], models_dir: str) -> str:
    """Return container-visible path under /models/..., reusing matching SHA-256 GGUF if present."""
    fname = model["gguf_file"]
    expected = model["sha256"]
    mid = model["id"]
    url = f"https://huggingface.co/{model['hf_repo']}/resolve/{model['revision']}/{fname}"
    script = f"""set -euo pipefail
EXPECTED={shlex.quote(expected)}
FNAME={shlex.quote(fname)}
MODELS_DIR={shlex.quote(models_dir)}
EXISTING="$(find "$MODELS_DIR" -maxdepth 2 -name "$FNAME" -type f 2>/dev/null | head -n 1 || true)"
if [[ -n "$EXISTING" ]]; then
  ACTUAL="$(sha256sum "$EXISTING" | awk '{{print $1}}')"
  if [[ "$ACTUAL" == "$EXPECTED" ]]; then
    echo "REUSED:${{EXISTING#$MODELS_DIR/}}"
    exit 0
  fi
fi
DEST_DIR="$MODELS_DIR/benchmarks/{shlex.quote(mid)}"
DEST="$DEST_DIR/$FNAME"
if [[ -f "$DEST" ]]; then
  ACTUAL="$(sha256sum "$DEST" | awk '{{print $1}}')"
  if [[ "$ACTUAL" == "$EXPECTED" ]]; then
    echo "CACHED:benchmarks/{shlex.quote(mid)}/$FNAME"
    exit 0
  fi
  sudo -n rm -f "$DEST"
fi
sudo -n mkdir -p "$DEST_DIR"
TMP="$DEST.tmp"
sudo -n curl --fail --silent --show-error --location --retry 3 --max-time 1800 \
  --proto '=https' --proto-redir '=https' {shlex.quote(url)} -o "$TMP"
ACTUAL="$(sha256sum "$TMP" | awk '{{print $1}}')"
if [[ "$ACTUAL" != "$EXPECTED" ]]; then
  sudo -n rm -f "$TMP"
  echo "SHA256 mismatch: $ACTUAL != $EXPECTED" >&2
  exit 1
fi
sudo -n mv "$TMP" "$DEST"
sudo -n chmod 644 "$DEST"
echo "DOWNLOADED:benchmarks/{shlex.quote(mid)}/$FNAME"
"""
    proc = _ssh(host, script, local_nas=local_nas)
    for line in proc.stdout.splitlines():
        if line.startswith(("REUSED:", "CACHED:", "DOWNLOADED:")):
            rel = line.split(":", 1)[1].strip()
            print(f"NAS model {mid}: {line}", flush=True)
            return f"/models/{rel}"
    raise RuntimeError(f"Could not resolve NAS model path for {mid}: {proc.stdout} {proc.stderr}")


def _stop_nas_container(host: str, local_nas: bool) -> None:
    _ssh(host, f"docker rm -f {BENCH_CONTAINER} >/dev/null 2>&1 || true", local_nas=local_nas, check=False)


def _override_ctx_size(flags: list[str], ctx_size: str) -> list[str]:
    out: list[str] = []
    skip_next = False
    replaced = False
    for tok in flags:
        if skip_next:
            skip_next = False
            continue
        if tok in {"--ctx-size", "-c"}:
            out.extend(["--ctx-size", ctx_size])
            skip_next = True
            replaced = True
            continue
        out.append(tok)
    if not replaced:
        out.extend(["--ctx-size", ctx_size])
    return out


def _start_nas_container(
    host: str,
    local_nas: bool,
    image: str,
    models_dir: str,
    container_model_path: str,
    model: dict[str, Any],
    force_no_mtp: bool = False,
) -> bool:
    """Start ephemeral llama-server-bench on 127.0.0.1:11436. Return mtp_verified."""
    _stop_nas_container(host, local_nas)
    flags = _override_ctx_size(list(model["llama_server_flags"]), "65536")
    expect_mtp = bool(model["supports_mtp"]) and not force_no_mtp
    if force_no_mtp:
        flags = _replace_spec_type(flags, "none")

    server_args = [
        "--host",
        "0.0.0.0",
        "--port",
        "8080",
        "--model",
        container_model_path,
        "--alias",
        model["id"],
        "--threads",
        "8",
        "--threads-batch",
        "8",
        "--parallel",
        "1",
        "--jinja",
        "--chat-template-kwargs",
        '{"enable_thinking":false}',
        *flags,
    ]
    quoted_args = " ".join(shlex.quote(a) for a in server_args)
    script = f"""set -euo pipefail
docker run -d --name {BENCH_CONTAINER} \
  -p 127.0.0.1:{BENCH_PORT}:8080 \
  -v {shlex.quote(models_dir)}:/models:ro \
  -e LLAMA_ARG_LOG_VERBOSITY=4 \
  {shlex.quote(image)} {quoted_args} >/dev/null
for i in $(seq 1 45); do
  if curl -sf http://127.0.0.1:{BENCH_PORT}/health >/dev/null 2>&1; then
    echo "HEALTHY"
    docker logs {BENCH_CONTAINER} 2>&1 | tail -n 80
    exit 0
  fi
  sleep 2
done
echo "UNHEALTHY"
docker logs {BENCH_CONTAINER} 2>&1 | tail -n 80
exit 1
"""
    proc = _ssh(host, script, local_nas=local_nas, check=False)
    out = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0 or "HEALTHY" not in out:
        _stop_nas_container(host, local_nas)
        if expect_mtp:
            print(f"NAS MTP failed for {model['id']}; retrying with --spec-type none", flush=True)
            return _start_nas_container(
                host, local_nas, image, models_dir, container_model_path, model, force_no_mtp=True
            )
        raise RuntimeError(f"NAS llama-server failed for {model['id']}:\n{out[-1500:]}")
    return bool(expect_mtp and any(t in out.lower() for t in ("draft-mtp", "n_draft")))


def _run_nas_cell(
    host: str,
    local_nas: bool,
    cell: dict[str, Any],
    model: dict[str, Any],
    smoke: bool,
    remote_dir: str = REMOTE_RUNNER_DIR,
) -> dict[str, Any]:
    out_remote = f"{remote_dir}/out-{model['id']}-{cell['benchmark_id']}.json"
    smoke_flag = "--smoke" if smoke else ""
    if cell["benchmark_id"] == "bfcl-v4-subset":
        run_cmd = (
            f'PYTHONPATH="{remote_dir}" python3 "{remote_dir}/{cell["runner_script"]}" '
            f'--tasks "{remote_dir}/{cell["tasks_file"]}" '
            f"--endpoint http://127.0.0.1:{BENCH_PORT}/v1 "
            f"--model-alias {shlex.quote(model['id'])} "
            f'--out "{out_remote}" {smoke_flag}'
        )
    else:
        run_cmd = (
            f'PYTHONPATH="{remote_dir}" python3 "{remote_dir}/{cell["runner_script"]}" '
            f'--tasks "{remote_dir}/{cell["tasks_file"]}" '
            f"--harness hermes-agent "
            f"--endpoint http://127.0.0.1:{BENCH_PORT}/v1 "
            f"--model-alias {shlex.quote(model['id'])} "
            f"--max-steps {int(cell['max_steps'])} "
            f"--timeout-minutes {int(cell['timeout_minutes'])} "
            f'--out "{out_remote}" {smoke_flag}'
        )
    script = f'set -euo pipefail\nrm -f "{out_remote}"\n{run_cmd}\ncat "{out_remote}"\nrm -f "{out_remote}"\n'
    proc = _ssh(host, script, local_nas=local_nas)
    return json.loads(proc.stdout)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run sequential pleiadesnas benchmark cells via hermes-agent.")
    p.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX_PATH)
    p.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    p.add_argument("--host", default="pleiadesnas")
    p.add_argument("--local-nas", action="store_true", help="Run directly on pleiadesnas instead of via SSH")
    p.add_argument("--model", default="", help="Comma-separated model IDs filter")
    p.add_argument("--benchmark", default="", help="Comma-separated benchmark IDs filter")
    p.add_argument("--branch", default="benchmarks/local-model-runs")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-push", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    matrix = load_matrix(args.matrix)
    target_spec = matrix["targets"]["pleiadesnas"]
    models_by_id = {m["id"]: m for m in matrix["models"]}
    m_filter = {x.strip() for x in args.model.split(",") if x.strip()} or None
    b_filter = {x.strip() for x in args.benchmark.split(",") if x.strip()} or None

    plan = build_plan(
        matrix,
        results_dir=args.results_dir,
        target_filter="pleiadesnas",
        models_filter=m_filter,
        benchmarks_filter=b_filter,
        include_completed=args.smoke,
    )
    cells = plan["queues"]["pleiadesnas"]
    if not cells:
        print("No pleiadesnas cells to run.", flush=True)
        return 0
    if args.dry_run:
        print(json.dumps({"dry_run": True, "pleiadesnas_cells": cells}, indent=2))
        return 0

    avail_gib = _check_nas_ram(args.host, args.local_nas)
    print(f"pleiadesnas MemAvailable: {avail_gib:.2f} GiB", flush=True)
    _sync_runner_to_nas(args.host, args.local_nas)

    models_dir = target_spec["models_dir"]
    image = target_spec["llama_cpp_image"]
    current_model_id: str | None = None
    mtp_verified = False

    try:
        for cell in cells:
            model = models_by_id[cell["model_id"]]
            if current_model_id != model["id"]:
                container_model_path = _ensure_nas_model(args.host, args.local_nas, model, models_dir)
                mtp_verified = _start_nas_container(
                    args.host, args.local_nas, image, models_dir, container_model_path, model
                )
                current_model_id = model["id"]
                print(f"NAS container started for {model['id']} (mtp_verified={mtp_verified})", flush=True)

            t0 = time.monotonic()
            payload = _run_nas_cell(args.host, args.local_nas, cell, model, smoke=args.smoke)
            dt = round(time.monotonic() - t0, 2)
            rdir = args.results_dir / "_smoke" if args.smoke else args.results_dir
            dest = result_path(
                rdir,
                "pleiadesnas",
                cell["benchmark_id"],
                cell["benchmark_version"],
                model["id"],
            )
            write_result_record(
                dest,
                target_id="pleiadesnas",
                benchmark_id=cell["benchmark_id"],
                benchmark_version=cell["benchmark_version"],
                model=model,
                status="smoke" if args.smoke else "completed",
                metrics=payload["metrics"],
                tasks=payload["tasks"],
                runtime={
                    "harness": "hermes-agent",
                    "backend": "llama-server-docker",
                    "image": image,
                    "mtp_verified": mtp_verified,
                    "hardware": target_spec["hardware"],
                },
                smoke=args.smoke,
            )
            print(
                f"NAS wrote {dest} (pass_rate={payload['metrics']['pass_rate']}, "
                f"tool_validity={payload['metrics']['tool_call_validity']}, dt={dt}s)",
                flush=True,
            )
            if not args.no_push:
                msg = (
                    f"chore(bench): record pleiadesnas {cell['benchmark_id']} "
                    f"{cell['benchmark_version']} for {model['id']}"
                )
                git_commit_and_push_file(REPO_ROOT, dest, msg, args.branch)
    finally:
        _stop_nas_container(args.host, args.local_nas)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
