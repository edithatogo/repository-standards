#!/usr/bin/env python3
"""Run the existing verified MIT Python rules with local inputs and strict coverage.

``scan`` returns (private raw JSON, value-free receipt) for a trusted report
adapter. Findings remain advisory; the caller's shared policy owns its verdict.
The CLI prints only the receipt. It never acquires an engine or registry rules.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
# Load the producer's helper by path, including for the isolated direct CLI.
_REVIEW_SPEC = importlib.util.spec_from_file_location(
    "security_opengrep_review", ROOT / "scripts/security_opengrep_review.py")
if _REVIEW_SPEC is None or _REVIEW_SPEC.loader is None:
    raise RuntimeError("offline_opengrep_incomplete")
review = importlib.util.module_from_spec(_REVIEW_SPEC)
_REVIEW_SPEC.loader.exec_module(review)

_SPEC = importlib.util.spec_from_file_location(
    "security_qodana", ROOT / "opengrep/scan_qodana.py")
assert _SPEC and _SPEC.loader
qodana = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(qodana)
QualificationError = qodana.QualificationError
MAX_SOURCE_FILE_BYTES = 8 * 1024 * 1024
MAX_SOURCE_BYTES = 256 * 1024 * 1024
MAX_ENGINE_BYTES = 128 * 1024 * 1024
MAX_REPORT_BYTES = 64 * 1024 * 1024


class BoundedProcessError(ValueError):
    """A fixed-code execution failure without command or output contents."""


def run_bounded(command: list[str], *, cwd=None, env=None, timeout: float = 300,
                stdout=None, stderr=None, stdout_limit: int = MAX_REPORT_BYTES,
                stderr_limit: int = qodana.MAX_DIAGNOSTIC_BYTES,
                capture_output: bool = False, text: bool = False) -> subprocess.CompletedProcess:
    """Run a POSIX child with live, independent byte limits on both output pipes.

    Supplied sinks must be binary writable streams; otherwise output is captured
    privately. No output is inherited by the console. A limit or deadline failure
    kills the child's new process group and reaps the direct child before raising.
    Normal nonzero exit codes are returned for the caller's policy to classify.
    """
    if (os.name != "posix" or not isinstance(command, (list, tuple)) or not command
            or not all(isinstance(argument, str) for argument in command)
            or type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0
            or type(stdout_limit) is not int or stdout_limit < 0
            or type(stderr_limit) is not int or stderr_limit < 0
            or type(capture_output) is not bool or type(text) is not bool
            or (capture_output and (stdout is not None or stderr is not None))):
        raise BoundedProcessError("invalid_execution_configuration")
    process, completed = None, False
    selector = selectors.DefaultSelector()
    captures = {"stdout": bytearray(), "stderr": bytearray()}
    limits = {"stdout": stdout_limit, "stderr": stderr_limit}
    sinks = {"stdout": stdout, "stderr": stderr}
    counts = {"stdout": 0, "stderr": 0}
    deadline = time.monotonic() + timeout
    try:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
        for channel in ("stdout", "stderr"):
            selector.register(getattr(process, channel), selectors.EVENT_READ, channel)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise BoundedProcessError("timeout")
            for key, _events in selector.select(min(remaining, 0.25)):
                channel = key.data
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                counts[channel] += len(chunk)
                if counts[channel] > limits[channel]:
                    raise BoundedProcessError("output_limit")
                if sinks[channel] is None:
                    captures[channel].extend(chunk)
                else:
                    sinks[channel].write(chunk)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise BoundedProcessError("timeout")
        returncode = process.wait(timeout=remaining)
        completed = True
        values = {}
        for channel in ("stdout", "stderr"):
            value = bytes(captures[channel]) if sinks[channel] is None else None
            values[channel] = value.decode("utf-8") if text and value is not None else value
        return subprocess.CompletedProcess(command, returncode, **values)
    except BoundedProcessError:
        raise
    except subprocess.TimeoutExpired:
        raise BoundedProcessError("timeout") from None
    except (OSError, ValueError, TypeError):
        raise BoundedProcessError("execution_failed") from None
    finally:
        if process is not None:
            if not completed:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
        selector.close()


run_engine = run_bounded


def _file_sha256(path: Path, limit: int) -> tuple[str, int]:
    if path.stat().st_size > limit:
        raise QualificationError("Input exceeds the declared byte budget")
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            count += len(chunk)
            if count > limit:
                raise QualificationError("Input exceeds the declared byte budget")
            digest.update(chunk)
    return digest.hexdigest(), count


def inventory(root: Path, source: str = ".") -> dict:
    """Return private target names and a deterministic identity of their bytes.

    The scope is tracked worktree Python, not a claim about every language or
    staged Git blob. Missing/empty, symlinked or excessive inputs are errors.
    """
    root = Path(root).absolute()
    if root.resolve(strict=True) != root or not root.is_dir():
        raise QualificationError("Source root must be a physical directory")
    targets = qodana.tracked_targets(root, source)
    records, total = [], 0
    for target in targets:
        digest, size = _file_sha256(qodana.regular_file(root, target), MAX_SOURCE_FILE_BYTES)
        total += size
        if total > MAX_SOURCE_BYTES:
            raise QualificationError("Source inventory exceeds the declared byte budget")
        records.append({"path": target, "sha256": digest, "bytes": size})
    encoded = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return {"targets": targets, "sha256": hashlib.sha256(encoded.encode()).hexdigest(),
            "bytes": total}


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise QualificationError("Duplicate scanner JSON field")
        value[key] = item
    return value


def _reject_constant(_value):
    raise QualificationError("Non-finite scanner JSON number")


def effective_rules_sha256(manifest_sha256: str) -> str:
    effective = {"manifest_sha256": manifest_sha256,
                 "compatibility_transform": qodana.PYTHON_TRANSFORM}
    return hashlib.sha256(json.dumps(effective, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def review_configuration_sha256() -> str:
    """Bind review semantics and scan implementation to producer-owned bytes."""
    configuration = {
        name: _file_sha256(qodana.regular_file(ROOT, name), MAX_SOURCE_FILE_BYTES)[0]
        for name in ("scripts/security_opengrep.py", "scripts/security_opengrep_review.py",
                     "opengrep/scan_qodana.py")
    }
    return hashlib.sha256(json.dumps(configuration, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def scan(root: Path, engine: Path, source: str = ".", *, engine_sha256: str,
         manifest_sha256: str, engine_version: str = "1.33.1", timeout: int = 300,
         jobs: int = 4, reviewed_findings: str | None = None) -> tuple[dict, dict]:
    """Evaluate a pinned local engine/rule bundle; never print private results.

    The caller must supply external lock identities. Complete execution is
    distinct from findings and does not replace the incumbent registry gate.
    ``inventory`` rejects an empty scope; callers handle applicability first.
    Optional reviewed findings validate evidence only: raw results and policy
    remain unchanged, and a matching reference does not establish approval.
    """
    try:
        if (type(timeout) is not int or not 1 <= timeout <= 600
                or type(jobs) is not int or not 1 <= jobs <= 4
                or engine_version not in qodana.PYTHON_TRANSFORM["tested_engines"]
                or not isinstance(engine_sha256, str)
                or not re.fullmatch(r"[0-9a-f]{64}", engine_sha256)
                or not isinstance(manifest_sha256, str)
                or not re.fullmatch(r"[0-9a-f]{64}", manifest_sha256)):
            raise QualificationError("Invalid qualified scanner configuration")
        deadline = time.monotonic() + timeout

        def remaining() -> float:
            seconds = deadline - time.monotonic()
            if seconds <= 0:
                raise QualificationError("Scanner evaluation deadline exceeded")
            return seconds

        root, engine = Path(root).absolute(), Path(engine)
        if (not engine.is_absolute() or engine.resolve(strict=True) != engine
                or not engine.is_file() or not os.access(engine, os.X_OK)
                or _file_sha256(engine, MAX_ENGINE_BYTES)[0] != engine_sha256):
            raise QualificationError("Engine differs from the qualified identity")
        manifest_path = qodana.regular_file(qodana.BUNDLE, "manifest.json")
        if _file_sha256(manifest_path, 1024 * 1024)[0] != manifest_sha256:
            raise QualificationError("Rule manifest differs from the qualified identity")
        manifest = qodana.verify_bundle()
        before = inventory(root, source)
        review_configuration = review_configuration_sha256() if reviewed_findings is not None else None
        with tempfile.TemporaryDirectory(prefix="security-opengrep-") as temporary:
            private = Path(temporary)
            if private.resolve().is_relative_to(root):
                raise QualificationError("Private scanner state must be outside the source tree")
            settings, cache = private / "settings", private / "cache"
            settings.mkdir(mode=0o700)
            cache.mkdir(mode=0o700)
            env = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8",
                   "LC_ALL": "C.UTF-8", "TMPDIR": str(private), "TZ": "UTC",
                   "XDG_CONFIG_HOME": str(settings), "XDG_CACHE_HOME": str(cache),
                   "OPENGREP_LOG_FILE": str(private / "opengrep.log"),
                   "OPENGREP_VERSION_CACHE_PATH": str(cache / "opengrep-version"),
                   "SEMGREP_SEND_METRICS": "off", "OPENGREP_SEND_METRICS": "off",
                   "SEMGREP_ENABLE_VERSION_CHECK": "0", "OPENGREP_ENABLE_VERSION_CHECK": "0"}
            version = run_engine([str(engine), "--version"], cwd=root, env=env,
                                 capture_output=True, text=True, timeout=min(remaining(), 30),
                                 stdout_limit=65536, stderr_limit=65536)
            if version.returncode != 0 or version.stdout.strip() != engine_version:
                raise QualificationError("Engine version differs from the qualified identity")
            notices = qodana.qualify_diagnostics(version.stderr or "", engine_version)
            remaining()
            config = private / "rules"
            applied = qodana.stage_rules(qodana.BUNDLE, config, manifest["rules"],
                                        [qodana.PYTHON_TRANSFORM])
            command = qodana.scan_command(engine, qodana.BUNDLE, before["targets"],
                                         config_directory=config)
            position = command.index("--")
            command[position:position] = ["--jobs", str(jobs)]
            output, diagnostics = private / "report.json", private / "diagnostics.txt"
            with output.open("wb") as report, diagnostics.open("wb") as diagnostic:
                result = run_engine(command, cwd=root, env=env, stdout=report,
                                    stderr=diagnostic, timeout=remaining(),
                                    stdout_limit=MAX_REPORT_BYTES,
                                    stderr_limit=qodana.MAX_DIAGNOSTIC_BYTES)
            notices += qodana.read_diagnostics(diagnostics, engine_version)
            if output.stat().st_size > MAX_REPORT_BYTES:
                raise QualificationError("Scanner report exceeds the declared byte budget")
            data = json.loads(output.read_text(encoding="utf-8"),
                              object_pairs_hook=_unique_object, parse_constant=_reject_constant)
            receipt = qodana.qualify_report(data, exit_code=result.returncode,
                                           targets=before["targets"], manifest=manifest,
                                           engine_version=engine_version)
            if (inventory(root, source) != before
                    or _file_sha256(engine, MAX_ENGINE_BYTES)[0] != engine_sha256
                    or _file_sha256(manifest_path, 1024 * 1024)[0] != manifest_sha256):
                raise QualificationError("Qualified inputs changed during evaluation")
        receipt.update({"mode": "offline-python-advisory", "rules_license": "MIT",
                        "engine_sha256": engine_sha256, "manifest_sha256": manifest_sha256,
                        "inventory_sha256": before["sha256"], "source_bytes": before["bytes"],
                        "source_kind": "tracked-worktree", "skipped_files": 0,
                        "compatibility_transforms": applied, "accepted_option_notices": notices})
        if reviewed_findings is not None:
            expected = {
                "engine": {"name": "opengrep", "version": engine_version, "sha256": engine_sha256},
                "rules": {"manifest_sha256": manifest_sha256,
                          "effective_sha256": effective_rules_sha256(manifest_sha256)},
                "producer_config_sha256": review_configuration,
                "source_path": source, "inventory_sha256": before["sha256"],
            }
            receipt["review_evidence"] = review.validate_reviewed_findings(
                root, reviewed_findings, native_report=data, expected=expected,
                targets=before["targets"], run_process=run_bounded, timeout=remaining())
            if (inventory(root, source) != before
                    or review_configuration_sha256() != review_configuration
                    or _file_sha256(engine, MAX_ENGINE_BYTES)[0] != engine_sha256
                    or _file_sha256(manifest_path, 1024 * 1024)[0] != manifest_sha256):
                raise QualificationError("Qualified inputs changed during review validation")
        remaining()
        return data, receipt
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, RecursionError,
            subprocess.SubprocessError):
        # Raw report/diagnostic text and source names never enter public exceptions.
        raise QualificationError("offline_opengrep_incomplete") from None


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        raise QualificationError("invalid_cli_arguments")


def main(argv: list[str] | None = None) -> int:
    parser = SafeArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", default=".")
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--engine-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--engine-version", default="1.33.1")
    parser.add_argument("--reviewed-findings", help="Tracked v2 review evidence; never suppresses findings")
    try:
        args = parser.parse_args(argv)
        _, receipt = scan(args.root, args.engine, args.source, engine_sha256=args.engine_sha256,
                          manifest_sha256=args.manifest_sha256, engine_version=args.engine_version,
                          reviewed_findings=args.reviewed_findings)
        print(json.dumps(receipt, sort_keys=True, ensure_ascii=True))
        return 0
    except (OSError, ValueError, TypeError):
        print(json.dumps({"tool": "opengrep", "status": "error",
                          "error_code": "offline_opengrep_incomplete"}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
