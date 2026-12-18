#!/usr/bin/env python3
"""Canonical one-command validation runner for the policy control plane."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import platform
import queue
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from typing import Sequence

SCHEMA_VERSION = "1.0"
DEFAULT_MAX_WORKERS = 4
DEFAULT_MODULE_TIMEOUT_S = 180.0
DEFAULT_STATIC_TIMEOUT_S = 120.0
SLOWEST_LIMIT = 10

AUTHORITATIVE_JSON_FILES: tuple[str, ...] = (
    "profiles/archetype-profiles.json",
    "registry/repositories.json",
    "registry/canaries.json",
    "managed-files/manifest.json",
    "schemas/repository-entry.schema.json",
    "schemas/verification-receipt.schema.json",
    "schemas/estate-evidence.schema.json",
    "schemas/estate-evidence-public.schema.json",
    "registry/assurance-controls.json",
)

FAST_FALLBACK_MODULES: tuple[str, ...] = (
    "test_run_policy_gate.py",
    "test_community_standards.py",
    "test_integration_model_hold.py",
    "test_prepare_ci_python.py",
    "test_policy_control_plane.py",
)

# Known critical-path heavy modules scheduled first (LPT) so they overlap with
# smaller modules; printed output and JSON receipts remain alphabetically sorted.
PRIORITY_MODULES: tuple[str, ...] = (
    "test_merge_conflict_remote_transaction.py",
    "test_integration_model_timeout.py",
    "test_auto_update_prs_workflow.py",
    "test_merge_conflict_canary.py",
    "test_offline_image_qualification.py",
    "test_merge_conflict_tree.py",
    "test_merge_conflict_install.py",
    "test_merge_conflict_verify.py",
    "test_run_policy_gate.py",
    "test_release_supply_chain.py",
    "test_qodana_profiles.py",
    "test_merge_conflict_batch.py",
    "test_offline_policy_source.py",
    "test_secrets_scan.py",
    "test_universal_health_markdown.py",
    "test_public_ci_failure_intake.py",
    "test_queue_continuation_publication.py",
)

_RAN_RE = re.compile(r"^Ran\s+(\d+)\s+tests?\s+in\s+[0-9.]+s\s*$", re.MULTILINE)
_STAT_ITEM_RE = re.compile(r"\b(failures|errors|skipped|expected failures|unexpected successes)=(\d+)")
_MODULE_NAME_RE = re.compile(r"^test_[A-Za-z0-9_]+\.py$")


@dataclass(frozen=True)
class StaticCheckResult:
    name: str
    status: str
    duration_s: float
    detail: str = ""


@dataclass(frozen=True)
class ModuleResult:
    module: str
    status: str  # "pass", "fail", "crash", "timeout"
    returncode: int | None
    tests_run: int
    failures: int
    errors: int
    skipped: int
    duration_s: float
    stdout: str = ""
    stderr: str = ""
    detail: str = ""

    def to_receipt_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "module": self.module,
            "status": self.status,
            "returncode": self.returncode,
            "tests_run": self.tests_run,
            "failures": self.failures,
            "errors": self.errors,
            "skipped": self.skipped,
            "duration_s": round(self.duration_s, 4),
        }
        if self.detail:
            data["detail"] = self.detail
        return data

    def to_ipc_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_ipc_dict(cls, data: dict[str, object]) -> "ModuleResult":
        return cls(
            module=str(data["module"]),
            status=str(data["status"]),
            returncode=None if data.get("returncode") is None else int(data["returncode"]),
            tests_run=int(data["tests_run"]),
            failures=int(data["failures"]),
            errors=int(data["errors"]),
            skipped=int(data["skipped"]),
            duration_s=float(data["duration_s"]),
            stdout=str(data.get("stdout", "")),
            stderr=str(data.get("stderr", "")),
            detail=str(data.get("detail", "")),
        )


def default_workers() -> int:
    return max(1, min(os.cpu_count() or 1, DEFAULT_MAX_WORKERS))


def validate_workers(value: object) -> int:
    """Strictly validate worker count; reject booleans, non-integers, and <= 0."""
    if isinstance(value, bool):
        raise ValueError("workers must be a positive integer, not a boolean")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        text = value.strip()
        if not re.fullmatch(r"[+-]?\d+", text):
            raise ValueError(f"workers must be a positive integer, got {value!r}")
        parsed = int(text, 10)
    else:
        raise ValueError(f"workers must be a positive integer, got {type(value).__name__}")
    if parsed <= 0:
        raise ValueError(f"workers must be >= 1, got {parsed}")
    return parsed


def validate_timeout(value: object) -> float:
    """Strictly validate per-module timeout in seconds; reject booleans and <= 0."""
    if isinstance(value, bool):
        raise ValueError("timeout must be a positive number, not a boolean")
    if isinstance(value, (int, float)):
        parsed = float(value)
    elif isinstance(value, str):
        try:
            parsed = float(value.strip())
        except ValueError as exc:
            raise ValueError(f"timeout must be a positive number, got {value!r}") from exc
    else:
        raise ValueError(f"timeout must be a positive number, got {type(value).__name__}")
    if not (parsed > 0.0) or parsed != parsed or parsed == float("inf"):
        raise ValueError(f"timeout must be finite and > 0, got {value!r}")
    return parsed


def _parse_workers_arg(raw: str) -> int:
    try:
        return validate_workers(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _parse_timeout_arg(raw: str) -> float:
    try:
        return validate_timeout(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def discover_test_modules(tests_dir: Path) -> list[str]:
    """Return sorted test_*.py paths relative to tests_dir (matching unittest discover)."""
    if not tests_dir.is_dir():
        return []
    modules: list[str] = []

    def _walk(directory: Path) -> None:
        for entry in sorted(directory.iterdir(), key=lambda p: p.name):
            if entry.is_file() and entry.name.startswith("test_") and entry.name.endswith(".py"):
                modules.append(entry.relative_to(tests_dir).as_posix())
            elif entry.is_dir() and (entry / "__init__.py").is_file():
                _walk(entry)

    _walk(tests_dir)
    return sorted(modules)


def normalize_module_name(spec: str) -> str:
    """Normalize a user-provided module selector to a bare test_*.py filename."""
    cleaned = spec.strip().replace("\\", "/")
    if cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if cleaned.startswith("tests/"):
        cleaned = cleaned[len("tests/"):]
    if "/" in cleaned:
        raise ValueError(f"Invalid test module selector (nested path not allowed): {spec!r}")
    if cleaned.endswith(".py"):
        filename = cleaned
    else:
        if cleaned.startswith("tests."):
            cleaned = cleaned[len("tests."):]
        filename = f"{cleaned}.py"
    if not _MODULE_NAME_RE.fullmatch(filename):
        raise ValueError(f"Invalid test module selector: {spec!r}")
    return filename


def detect_fast_modules(root: Path, all_modules: Sequence[str]) -> list[str]:
    """Select targeted modules for --fast when --modules is not explicitly passed."""
    available = set(all_modules)
    selected: set[str] = set()
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        proc = None

    if proc is not None and proc.returncode == 0:
        for line in proc.stdout.splitlines():
            if len(line) < 4:
                continue
            path_part = line[3:].strip()
            if " -> " in path_part:
                path_part = path_part.split(" -> ", 1)[1].strip()
            path_part = path_part.strip('"')
            if path_part.startswith("tests/") and path_part.endswith(".py"):
                candidate = Path(path_part).name
                if candidate in available:
                    selected.add(candidate)
            elif path_part.startswith("scripts/") and path_part.endswith(".py"):
                stem = Path(path_part).stem
                for mod in all_modules:
                    if stem in mod:
                        selected.add(mod)

    if not selected:
        for fallback in FAST_FALLBACK_MODULES:
            if fallback in available:
                selected.add(fallback)
    if not selected and all_modules:
        selected.add(all_modules[0])
    return sorted(selected)


def resolve_target_modules(
    root: Path,
    tests_dir: Path,
    *,
    mode: str,
    requested_modules: Sequence[str] | None,
) -> list[str]:
    all_modules = discover_test_modules(tests_dir)
    if mode == "full":
        if requested_modules:
            raise ValueError("--modules cannot be combined with --full")
        if not all_modules:
            raise ValueError(f"No test_*.py modules discovered under {tests_dir}")
        return all_modules

    if requested_modules:
        available = set(all_modules)
        resolved: list[str] = []
        seen: set[str] = set()
        for raw in requested_modules:
            for piece in raw.split(","):
                piece = piece.strip()
                if not piece:
                    continue
                filename = normalize_module_name(piece)
                if filename not in available:
                    raise ValueError(f"Requested test module not found under {tests_dir}: {filename}")
                if filename not in seen:
                    seen.add(filename)
                    resolved.append(filename)
        if not resolved:
            raise ValueError("--modules did not specify any valid test module")
        return sorted(resolved)

    selected = detect_fast_modules(root, all_modules)
    if not selected:
        raise ValueError(f"No test_*.py modules discovered under {tests_dir}")
    return selected


def run_static_checks(
    root: Path,
    *,
    python_executable: str = sys.executable,
    json_files: Sequence[str] = AUTHORITATIVE_JSON_FILES,
    run_scientific_policy: bool = True,
    run_compileall: bool = True,
    timeout_s: float = DEFAULT_STATIC_TIMEOUT_S,
) -> list[StaticCheckResult]:
    """Run all authoritative pre-test static checks, failing closed on any error."""
    results: list[StaticCheckResult] = []

    for rel_path in json_files:
        t0 = time.perf_counter()
        target = root / rel_path
        check_name = f"json:{rel_path}"
        try:
            if not target.is_file():
                raise FileNotFoundError(f"Missing JSON file: {rel_path}")
            json.loads(target.read_text(encoding="utf-8"))
        except Exception as exc:
            results.append(
                StaticCheckResult(
                    name=check_name,
                    status="fail",
                    duration_s=round(time.perf_counter() - t0, 4),
                    detail=str(exc),
                )
            )
        else:
            results.append(
                StaticCheckResult(
                    name=check_name,
                    status="pass",
                    duration_s=round(time.perf_counter() - t0, 4),
                )
            )

    if run_scientific_policy:
        t0 = time.perf_counter()
        check_name = "scientific_ecosystem:profiles/scientific-native.json"
        cmd = [
            python_executable,
            str(root / "scripts" / "scientific_ecosystem.py"),
            "policy",
            str(root / "profiles" / "scientific-native.json"),
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            dt = round(time.perf_counter() - t0, 4)
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
                results.append(StaticCheckResult(name=check_name, status="fail", duration_s=dt, detail=detail))
            else:
                results.append(StaticCheckResult(name=check_name, status="pass", duration_s=dt))
        except subprocess.TimeoutExpired:
            results.append(
                StaticCheckResult(
                    name=check_name,
                    status="fail",
                    duration_s=round(time.perf_counter() - t0, 4),
                    detail=f"timed out after {timeout_s}s",
                )
            )
        except OSError as exc:
            results.append(
                StaticCheckResult(
                    name=check_name,
                    status="fail",
                    duration_s=round(time.perf_counter() - t0, 4),
                    detail=str(exc),
                )
            )

    if run_compileall:
        t0 = time.perf_counter()
        check_name = "compileall:scripts,tests"
        cmd = [python_executable, "-m", "compileall", "-q", "scripts", "tests"]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            dt = round(time.perf_counter() - t0, 4)
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
                results.append(StaticCheckResult(name=check_name, status="fail", duration_s=dt, detail=detail))
            else:
                results.append(StaticCheckResult(name=check_name, status="pass", duration_s=dt))
        except subprocess.TimeoutExpired:
            results.append(
                StaticCheckResult(
                    name=check_name,
                    status="fail",
                    duration_s=round(time.perf_counter() - t0, 4),
                    detail=f"timed out after {timeout_s}s",
                )
            )
        except OSError as exc:
            results.append(
                StaticCheckResult(
                    name=check_name,
                    status="fail",
                    duration_s=round(time.perf_counter() - t0, 4),
                    detail=str(exc),
                )
            )

    return results


def parse_unittest_stderr(stderr: str) -> tuple[bool, int, int, int, int]:
    """Parse unittest summary lines from stderr -> (found, run, failures, errors, skipped)."""
    ran_matches = list(_RAN_RE.finditer(stderr))
    if not ran_matches:
        return False, 0, 0, 0, 0
    last_ran = ran_matches[-1]
    tests_run = int(last_ran.group(1))
    tail = stderr[last_ran.end():]
    failures = 0
    errors = 0
    skipped = 0
    for key, val in _STAT_ITEM_RE.findall(tail):
        count = int(val)
        if key == "failures":
            failures += count
        elif key == "errors":
            errors += count
        elif key == "unexpected successes":
            failures += count
        elif key == "skipped":
            skipped += count
    return True, tests_run, failures, errors, skipped


def _classify_process_outcome(
    module: str,
    returncode: int,
    stdout: str,
    stderr: str,
    duration_s: float,
) -> ModuleResult:
    """Fail-closed classification shared by fork-worker and subprocess modes."""
    found, tests_run, failures, errors, skipped = parse_unittest_stderr(stderr)

    if returncode < 0:
        return ModuleResult(
            module=module,
            status="crash",
            returncode=returncode,
            tests_run=tests_run,
            failures=failures,
            errors=max(errors, 1),
            skipped=skipped,
            duration_s=duration_s,
            stdout=stdout,
            stderr=stderr,
            detail=f"subprocess terminated by signal {-returncode}",
        )

    if returncode != 0:
        status = "fail" if found else "crash"
        detail = "" if found else f"subprocess exited {returncode} without unittest summary"
        return ModuleResult(
            module=module,
            status=status,
            returncode=returncode,
            tests_run=tests_run,
            failures=failures,
            errors=errors if (failures or errors) else 1,
            skipped=skipped,
            duration_s=duration_s,
            stdout=stdout,
            stderr=stderr,
            detail=detail,
        )

    if not found:
        return ModuleResult(
            module=module,
            status="crash",
            returncode=returncode,
            tests_run=0,
            failures=0,
            errors=1,
            skipped=0,
            duration_s=duration_s,
            stdout=stdout,
            stderr=stderr,
            detail="subprocess exited 0 without unittest summary",
        )

    if failures > 0 or errors > 0:
        return ModuleResult(
            module=module,
            status="fail",
            returncode=returncode,
            tests_run=tests_run,
            failures=failures,
            errors=errors,
            skipped=skipped,
            duration_s=duration_s,
            stdout=stdout,
            stderr=stderr,
            detail="unittest reported failures/errors despite exit code 0",
        )

    return ModuleResult(
        module=module,
        status="pass",
        returncode=0,
        tests_run=tests_run,
        failures=0,
        errors=0,
        skipped=skipped,
        duration_s=duration_s,
        stdout=stdout,
        stderr=stderr,
    )


def build_worker_env(scripts_dir: Path, base_env: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ if base_env is None else base_env)
    scripts_str = str(scripts_dir)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if scripts_str not in parts:
            env["PYTHONPATH"] = f"{scripts_str}{os.pathsep}{existing}"
    else:
        env["PYTHONPATH"] = scripts_str
    return env


def run_test_module(
    module: str,
    *,
    root: Path,
    tests_dir: Path,
    scripts_dir: Path,
    python_executable: str = sys.executable,
    verbose: bool = False,
    timeout_s: float = DEFAULT_MODULE_TIMEOUT_S,
) -> ModuleResult:
    """Run one test module in a fresh subprocess (fallback / direct helper)."""
    rel = Path(module)
    start_dir = tests_dir / rel.parent if rel.parent != Path(".") else tests_dir
    cmd = [
        python_executable,
        "-m",
        "unittest",
        "discover",
        "-s",
        str(start_dir),
        "-t",
        str(tests_dir),
        "-p",
        rel.name,
    ]
    if verbose:
        cmd.append("-v")

    env = build_worker_env(scripts_dir)
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired as exc:
        dt = time.perf_counter() - t0
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return ModuleResult(
            module=module,
            status="timeout",
            returncode=None,
            tests_run=0,
            failures=0,
            errors=1,
            skipped=0,
            duration_s=dt,
            stdout=out,
            stderr=err,
            detail=f"subprocess timed out after {timeout_s}s",
        )
    except OSError as exc:
        dt = time.perf_counter() - t0
        return ModuleResult(
            module=module,
            status="crash",
            returncode=None,
            tests_run=0,
            failures=0,
            errors=1,
            skipped=0,
            duration_s=dt,
            detail=f"subprocess failed to launch: {exc}",
        )

    dt = time.perf_counter() - t0
    return _classify_process_outcome(module, proc.returncode, proc.stdout, proc.stderr, dt)


def _run_module_in_forked_child(
    module: str,
    *,
    root: Path,
    tests_dir: Path,
    scripts_dir: Path,
    verbose: bool,
    timeout_s: float,
) -> ModuleResult:
    """Fork a clean, isolated OS child process from a single-threaded worker to run one module."""
    rel = Path(module)
    start_dir = tests_dir / rel.parent if rel.parent != Path(".") else tests_dir
    with tempfile.TemporaryDirectory(prefix="policy-gate-mod-") as tmpdir:
        out_path = Path(tmpdir) / "stdout.txt"
        err_path = Path(tmpdir) / "stderr.txt"
        out_fd = os.open(out_path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        err_fd = os.open(err_path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        sys.stdout.flush()
        sys.stderr.flush()
        t0 = time.perf_counter()
        pid = os.fork()
        if pid == 0:
            try:
                os.setpgrp()
                os.chdir(str(root))
                devnull_fd = os.open(os.devnull, os.O_RDONLY)
                os.dup2(devnull_fd, 0)
                os.dup2(out_fd, 1)
                os.dup2(err_fd, 2)
                os.close(devnull_fd)
                os.close(out_fd)
                os.close(err_fd)
                # Match `PYTHONPATH=scripts python -m unittest discover -s <start> -t <tests> -p <name>`:
                # sys.path starts with [tests_dir, root, scripts_dir, ...] so top-level repo
                # packages (e.g. `opengrep`, `scripts`) and direct `scripts/` modules both resolve
                # even when PYTHONPATH is unset or --root points to a different directory.
                tests_str = str(tests_dir)
                root_str = str(root)
                scripts_str = str(scripts_dir)
                runner_dir_str = str(Path(__file__).resolve().parent)
                cleaned_path = [
                    entry
                    for entry in sys.path
                    if entry not in (tests_str, root_str, scripts_str)
                    and not (entry == runner_dir_str and runner_dir_str != scripts_str)
                ]
                sys.path[:] = [tests_str, root_str, scripts_str, *cleaned_path]
                sys.argv = [
                    "unittest",
                    "discover",
                    "-s",
                    str(start_dir),
                    "-t",
                    tests_str,
                    "-p",
                    rel.name,
                ]
                loader = unittest.TestLoader()
                suite = loader.discover(
                    start_dir=str(start_dir),
                    pattern=rel.name,
                    top_level_dir=tests_str,
                )
                runner = unittest.TextTestRunner(
                    stream=sys.stderr,
                    verbosity=2 if verbose else 1,
                )
                res = runner.run(suite)
                sys.stdout.flush()
                sys.stderr.flush()
                if not res.wasSuccessful():
                    os._exit(1)
                if res.testsRun == 0:
                    os._exit(5)
                os._exit(0)
            except BaseException:
                import traceback
                traceback.print_exc(file=sys.stderr)
                sys.stderr.flush()
                os._exit(1)

        os.close(out_fd)
        os.close(err_fd)
        deadline = time.monotonic() + timeout_s
        waitstatus: int | None = None
        poll_sleep = 0.002
        while True:
            wpid, status = os.waitpid(pid, os.WNOHANG)
            if wpid == pid:
                waitstatus = status
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except OSError:
                        pass
                try:
                    os.waitpid(pid, 0)
                except ChildProcessError:
                    pass
                dt = time.perf_counter() - t0
                stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
                stderr = err_path.read_text(encoding="utf-8", errors="replace") if err_path.exists() else ""
                return ModuleResult(
                    module=module,
                    status="timeout",
                    returncode=None,
                    tests_run=0,
                    failures=0,
                    errors=1,
                    skipped=0,
                    duration_s=dt,
                    stdout=stdout,
                    stderr=stderr,
                    detail=f"subprocess timed out after {timeout_s}s",
                )
            time.sleep(min(poll_sleep, remaining))
            if poll_sleep < 0.02:
                poll_sleep = min(0.02, poll_sleep * 1.5)

        dt = time.perf_counter() - t0
        stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
        stderr = err_path.read_text(encoding="utf-8", errors="replace") if err_path.exists() else ""
        assert waitstatus is not None
        if os.WIFSIGNALED(waitstatus):
            returncode = -os.WTERMSIG(waitstatus)
        elif os.WIFEXITED(waitstatus):
            returncode = os.WEXITSTATUS(waitstatus)
        else:
            returncode = 1
        return _classify_process_outcome(module, returncode, stdout, stderr, dt)


def _fork_worker_loop(
    root: Path,
    tests_dir: Path,
    scripts_dir: Path,
    verbose: bool,
    timeout_s: float,
) -> int:
    """Single-threaded worker loop reading module requests on stdin and replying JSON lines."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req = json.loads(line)
        module = str(req["module"])
        result = _run_module_in_forked_child(
            module,
            root=root,
            tests_dir=tests_dir,
            scripts_dir=scripts_dir,
            verbose=verbose,
            timeout_s=timeout_s,
        )
        sys.stdout.write(json.dumps(result.to_ipc_dict()) + "\n")
        sys.stdout.flush()
    return 0


def schedule_modules(modules: Sequence[str], tests_dir: Path) -> list[str]:
    """Order modules LPT-first for better multi-worker utilization; results are re-sorted later."""
    priority_index = {name: idx for idx, name in enumerate(PRIORITY_MODULES)}

    def sort_key(name: str) -> tuple[int, int, str]:
        if name in priority_index:
            return (0, priority_index[name], name)
        try:
            size = (tests_dir / name).stat().st_size
        except OSError:
            size = 0
        return (1, -size, name)

    return sorted(modules, key=sort_key)


def _run_parallel_fork_pool(
    ordered_modules: Sequence[str],
    *,
    root: Path,
    tests_dir: Path,
    scripts_dir: Path,
    max_workers: int,
    python_executable: str,
    verbose: bool,
    timeout_s: float,
) -> list[ModuleResult]:
    work_queue: queue.Queue[str] = queue.Queue()
    for mod in ordered_modules:
        work_queue.put(mod)

    env = build_worker_env(scripts_dir)
    worker_cmd = [
        python_executable,
        str(Path(__file__).resolve()),
        "--_fork-worker",
        "--root",
        str(root),
        "--timeout",
        str(timeout_s),
    ]
    if verbose:
        worker_cmd.append("--verbose")

    def _drive_worker() -> list[ModuleResult]:
        local_results: list[ModuleResult] = []
        proc: subprocess.Popen[str] | None = None

        def _ensure_proc() -> subprocess.Popen[str]:
            nonlocal proc
            if proc is None or proc.poll() is not None:
                proc = subprocess.Popen(
                    worker_cmd,
                    cwd=str(root),
                    env=env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            return proc

        try:
            while True:
                try:
                    mod = work_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    p = _ensure_proc()
                    assert p.stdin is not None and p.stdout is not None
                    p.stdin.write(json.dumps({"module": mod}) + "\n")
                    p.stdin.flush()
                    reply = p.stdout.readline()
                    if not reply:
                        err_text = p.stderr.read() if p.stderr is not None else ""
                        rc = p.wait(timeout=5)
                        proc = None
                        local_results.append(
                            ModuleResult(
                                module=mod,
                                status="crash",
                                returncode=rc,
                                tests_run=0,
                                failures=0,
                                errors=1,
                                skipped=0,
                                duration_s=0.0,
                                stderr=err_text,
                                detail=f"fork-worker exited unexpectedly (rc={rc})",
                            )
                        )
                    else:
                        local_results.append(ModuleResult.from_ipc_dict(json.loads(reply)))
                except Exception as exc:
                    if proc is not None:
                        try:
                            proc.kill()
                            proc.wait(timeout=5)
                        except Exception:
                            pass
                        proc = None
                    local_results.append(
                        ModuleResult(
                            module=mod,
                            status="crash",
                            returncode=None,
                            tests_run=0,
                            failures=0,
                            errors=1,
                            skipped=0,
                            duration_s=0.0,
                            detail=f"worker communication error: {exc}",
                        )
                    )
        finally:
            if proc is not None:
                try:
                    if proc.stdin is not None:
                        proc.stdin.close()
                    proc.wait(timeout=10)
                except Exception:
                    try:
                        proc.kill()
                        proc.wait(timeout=5)
                    except Exception:
                        pass
        return local_results

    collected: list[ModuleResult] = []
    if max_workers == 1:
        collected.extend(_drive_worker())
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(_drive_worker) for _ in range(max_workers)]
            for future in futures:
                collected.extend(future.result())
    return collected


def run_parallel_tests(
    modules: Sequence[str],
    *,
    root: Path,
    tests_dir: Path,
    scripts_dir: Path,
    workers: int,
    python_executable: str = sys.executable,
    verbose: bool = False,
    timeout_s: float = DEFAULT_MODULE_TIMEOUT_S,
) -> tuple[list[ModuleResult], float]:
    """Execute test modules across up to `workers` isolated OS processes and return sorted results."""
    validated_workers = validate_workers(workers)
    ordered = schedule_modules(modules, tests_dir)
    max_workers = min(validated_workers, max(1, len(ordered)))
    t0 = time.perf_counter()

    if hasattr(os, "fork") and ordered:
        collected = _run_parallel_fork_pool(
            ordered,
            root=root,
            tests_dir=tests_dir,
            scripts_dir=scripts_dir,
            max_workers=max_workers,
            python_executable=python_executable,
            verbose=verbose,
            timeout_s=timeout_s,
        )
    else:
        collected = []
        if max_workers == 1:
            for mod in ordered:
                collected.append(
                    run_test_module(
                        mod,
                        root=root,
                        tests_dir=tests_dir,
                        scripts_dir=scripts_dir,
                        python_executable=python_executable,
                        verbose=verbose,
                        timeout_s=timeout_s,
                    )
                )
        else:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = [
                    executor.submit(
                        run_test_module,
                        mod,
                        root=root,
                        tests_dir=tests_dir,
                        scripts_dir=scripts_dir,
                        python_executable=python_executable,
                        verbose=verbose,
                        timeout_s=timeout_s,
                    )
                    for mod in ordered
                ]
                for mod, future in zip(ordered, futures):
                    try:
                        collected.append(future.result())
                    except Exception as exc:
                        collected.append(
                            ModuleResult(
                                module=mod,
                                status="crash",
                                returncode=None,
                                tests_run=0,
                                failures=0,
                                errors=1,
                                skipped=0,
                                duration_s=0.0,
                                detail=f"worker future failed: {exc}",
                            )
                        )

    wall_s = time.perf_counter() - t0
    collected.sort(key=lambda item: item.module)
    return collected, wall_s


def build_receipt(
    *,
    mode: str,
    workers: int,
    python_executable: str,
    static_checks: Sequence[StaticCheckResult],
    module_results: Sequence[ModuleResult],
    test_wall_s: float,
    total_duration_s: float,
) -> dict[str, object]:
    sorted_modules = sorted(module_results, key=lambda r: r.module)
    static_ok = all(item.status == "pass" for item in static_checks)
    modules_passed = sum(1 for r in sorted_modules if r.status == "pass")
    modules_failed = len(sorted_modules) - modules_passed
    crashes = sum(1 for r in sorted_modules if r.status == "crash")
    timeouts = sum(1 for r in sorted_modules if r.status == "timeout")
    tests_run = sum(r.tests_run for r in sorted_modules)
    failures = sum(r.failures for r in sorted_modules)
    errors = sum(r.errors for r in sorted_modules)
    skipped = sum(r.skipped for r in sorted_modules)
    cpu_sum = sum(r.duration_s for r in sorted_modules)

    overall_pass = static_ok and modules_failed == 0 and len(sorted_modules) > 0
    slowest = sorted(sorted_modules, key=lambda r: (-r.duration_s, r.module))[:SLOWEST_LIMIT]

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": mode,
        "status": "pass" if overall_pass else "fail",
        "python_version": platform.python_version(),
        "python_executable": python_executable,
        "workers": workers,
        "total_duration_s": round(total_duration_s, 4),
        "static_checks": [asdict(item) for item in static_checks],
        "test_summary": {
            "modules_total": len(sorted_modules),
            "modules_passed": modules_passed,
            "modules_failed": modules_failed,
            "tests_run": tests_run,
            "failures": failures,
            "errors": errors,
            "skipped": skipped,
            "crashes": crashes,
            "timeouts": timeouts,
            "wall_duration_s": round(test_wall_s, 4),
            "cpu_sum_duration_s": round(cpu_sum, 4),
        },
        "modules": [r.to_receipt_dict() for r in sorted_modules],
        "slowest_modules": [
            {
                "module": r.module,
                "duration_s": round(r.duration_s, 4),
                "tests_run": r.tests_run,
                "status": r.status,
            }
            for r in slowest
        ],
    }


def write_json_receipt(path: Path, receipt: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def print_report(
    receipt: dict[str, object],
    module_results: Sequence[ModuleResult],
    *,
    verbose: bool = False,
) -> None:
    print(
        f"Policy gate ({receipt['mode']}): python={receipt['python_version']} "
        f"workers={receipt['workers']}"
    )
    print("Static checks:")
    for item in receipt["static_checks"]:  # type: ignore[union-attr]
        suffix = f" -- {item['detail']}" if item.get("detail") else ""
        print(f"  [{item['status'].upper()}] {item['name']} ({item['duration_s']:.3f}s){suffix}")

    if verbose:
        print("Test modules (sorted):")
        for res in sorted(module_results, key=lambda r: r.module):
            print(
                f"  [{res.status.upper()}] {res.module}: "
                f"ran={res.tests_run} skipped={res.skipped} ({res.duration_s:.3f}s)"
            )
            if res.stderr.strip():
                for line in res.stderr.rstrip().splitlines():
                    print(f"    {line}")

    failed_modules = [r for r in sorted(module_results, key=lambda r: r.module) if r.status != "pass"]
    if failed_modules:
        print(f"Failed modules ({len(failed_modules)}):")
        for res in failed_modules:
            header = f"--- {res.module} [{res.status.upper()} rc={res.returncode} {res.duration_s:.3f}s]"
            if res.detail:
                header += f" ({res.detail})"
            print(header)
            if res.stdout.strip():
                print(res.stdout.rstrip())
            if res.stderr.strip():
                print(res.stderr.rstrip())

    slowest = receipt["slowest_modules"]
    if slowest:
        print(f"Slowest modules (top {len(slowest)}):")
        for entry in slowest:  # type: ignore[union-attr]
            print(
                f"  {entry['duration_s']:7.3f}s  {entry['module']} "
                f"(tests={entry['tests_run']}, status={entry['status']})"
            )

    summary = receipt["test_summary"]
    print(
        f"Summary: status={receipt['status'].upper()} "
        f"modules={summary['modules_passed']}/{summary['modules_total']} "
        f"tests={summary['tests_run']} failures={summary['failures']} "
        f"errors={summary['errors']} skipped={summary['skipped']} "
        f"crashes={summary['crashes']} timeouts={summary['timeouts']} "
        f"test_wall={summary['wall_duration_s']:.2f}s "
        f"total={receipt['total_duration_s']:.2f}s"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run canonical policy-gate static checks and parallel unittest suite.",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--full",
        action="store_true",
        help="Run all static checks and 100%% of tests/test_*.py (default).",
    )
    mode_group.add_argument(
        "--fast",
        action="store_true",
        help="Run all static checks plus targeted or modified test modules for local iteration.",
    )
    parser.add_argument(
        "--modules",
        nargs="+",
        default=None,
        help="Explicit test module names/paths for --fast mode (e.g. test_run_policy_gate.py).",
    )
    parser.add_argument(
        "--workers",
        type=_parse_workers_arg,
        default=default_workers(),
        help=f"Number of parallel test worker processes (default: {default_workers()}).",
    )
    parser.add_argument(
        "--timeout",
        type=_parse_timeout_arg,
        default=DEFAULT_MODULE_TIMEOUT_S,
        help=f"Per-module subprocess timeout in seconds (default: {int(DEFAULT_MODULE_TIMEOUT_S)}).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write a structured deterministic JSON receipt.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory (defaults to parent of scripts/).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print per-module verbose unittest output in deterministic order.",
    )
    parser.add_argument(
        "--_fork-worker",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        workers = validate_workers(args.workers)
        timeout_s = validate_timeout(args.timeout)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    root = args.root.resolve()
    tests_dir = root / "tests"
    scripts_dir = root / "scripts"

    if getattr(args, "_fork_worker", False):
        return _fork_worker_loop(root, tests_dir, scripts_dir, args.verbose, timeout_s)

    if args.full and args.modules:
        print("ERROR: --modules cannot be combined with --full", file=sys.stderr)
        return 2

    mode = "fast" if (args.fast or args.modules) else "full"

    t_start = time.perf_counter()
    static_checks = run_static_checks(root, python_executable=sys.executable)
    static_ok = all(item.status == "pass" for item in static_checks)

    module_results: list[ModuleResult] = []
    test_wall_s = 0.0

    if static_ok:
        try:
            target_modules = resolve_target_modules(
                root,
                tests_dir,
                mode=mode,
                requested_modules=args.modules,
            )
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            total_s = time.perf_counter() - t_start
            receipt = build_receipt(
                mode=mode,
                workers=workers,
                python_executable=sys.executable,
                static_checks=static_checks,
                module_results=[],
                test_wall_s=0.0,
                total_duration_s=total_s,
            )
            if args.json_out is not None:
                write_json_receipt(args.json_out, receipt)
            return 2

        module_results, test_wall_s = run_parallel_tests(
            target_modules,
            root=root,
            tests_dir=tests_dir,
            scripts_dir=scripts_dir,
            workers=workers,
            python_executable=sys.executable,
            verbose=args.verbose,
            timeout_s=timeout_s,
        )

    total_s = time.perf_counter() - t_start
    receipt = build_receipt(
        mode=mode,
        workers=workers,
        python_executable=sys.executable,
        static_checks=static_checks,
        module_results=module_results,
        test_wall_s=test_wall_s,
        total_duration_s=total_s,
    )
    if args.json_out is not None:
        write_json_receipt(args.json_out, receipt)
    print_report(receipt, module_results, verbose=args.verbose)
    return 0 if receipt["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
