#!/usr/bin/env python3
"""Verify and run the pinned Python supplement; findings remain advisory."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

REVISION = "ef50bd41b9200455901676fa816c9597e5b3b3a0"
TREE = "0ab2c1ac3db09fdee9204fc9f0d5b57e0bda57a0"
RULE_COUNT = 68
BUNDLE = Path(__file__).resolve().parent / "qodana"


class QualificationError(ValueError):
    """An incomplete or inconsistent scan cannot supply an advisory receipt."""


def regular_file(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if not relative or path.is_absolute() or ".." in path.parts or str(path) != relative:
        raise QualificationError("Noncanonical bundle or target path")
    target = root.joinpath(*path.parts)
    if any(root.joinpath(*path.parts[:n]).is_symlink() for n in range(1, len(path.parts) + 1)):
        raise QualificationError("Symlinks are outside the qualified source contract")
    if not target.is_file() or not target.resolve().is_relative_to(root.resolve()):
        raise QualificationError("Missing regular file in the qualified source boundary")
    return target


def verify_record(root: Path, record: dict) -> None:
    content = regular_file(root, record["path"]).read_bytes()
    git_blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
    if hashlib.sha256(content).hexdigest() != record["sha256"] or git_blob != record["git_blob_sha1"]:
        raise QualificationError("Pinned source digest mismatch")


def verify_bundle(root: Path = BUNDLE) -> dict:
    try:
        manifest = json.loads(regular_file(root, "manifest.json").read_text(encoding="utf-8"))
        if (manifest["schema_version"] != 1 or manifest["repository"] != "qodana/opengrep-sast-rules"
                or manifest["revision"] != REVISION or manifest["git_tree"] != TREE
                or manifest["scope"] != "python" or manifest["mode"] != "supplemental-advisory"):
            raise QualificationError("Unqualified rule source or scope")
        rules = manifest["rules"]
        if not isinstance(rules, list) or len(rules) != RULE_COUNT:
            raise QualificationError("Incomplete Python rule inventory")
        paths, identifiers = set(), set()
        for rule in rules:
            path, identifier = rule["path"], rule["id"]
            if (not isinstance(path, str) or not path.startswith("python/")
                    or PurePosixPath(path).suffix not in (".yml", ".yaml")
                    or path in paths or not isinstance(identifier, str) or not identifier
                    or identifier in identifiers or rule["languages"] != ["python"]
                    or rule["license"] != "MIT" or rule["copyright"] != "GitLab Inc."
                    or rule["severity"] not in ("INFO", "WARNING", "ERROR")):
                raise QualificationError("Invalid, duplicate or unqualified rule record")
            paths.add(path)
            identifiers.add(identifier)
            verify_record(root, rule)
        actual = set()
        for path in (root / "python").rglob("*"):
            if path.is_symlink():
                raise QualificationError("Symlink in the rule directory")
            if path.is_file():
                actual.add(path.relative_to(root).as_posix())
        if actual != paths:
            raise QualificationError("Rule directory differs from the exact manifest")
        if manifest["license"]["path"] != "LICENSE":
            raise QualificationError("Missing upstream licence identity")
        verify_record(root, manifest["license"])
        return manifest
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise QualificationError("Invalid or unreadable rule manifest") from exc


def tracked_targets(root: Path, source: str, extensions: tuple[str, ...] = (".py", ".pyi")) -> list[str]:
    requested = PurePosixPath(source)
    if (not source or source.startswith("-") or requested.is_absolute()
            or ".." in requested.parts or str(requested) != source):
        raise QualificationError("Invalid repository-relative source directory")
    directory = root.joinpath(*requested.parts)
    if (not directory.is_dir() or directory.resolve() != directory.absolute()
            or not directory.resolve().is_relative_to(root.resolve())):
        raise QualificationError("Source directory is absent or follows a symlink")
    listing = subprocess.run(
        ["git", "--literal-pathspecs", "ls-files", "--cached", "-z", "--", source], cwd=root,
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
    ).stdout
    if len(listing) > 8 * 1024 * 1024:
        raise QualificationError("Tracked inventory exceeds the bounded input budget")
    targets = []
    for raw in listing.split(b"\0"):
        if not raw:
            continue
        path = raw.decode("utf-8")
        if PurePosixPath(path).parts[:len(requested.parts)] != requested.parts:
            raise QualificationError("Tracked inventory escaped the selected source directory")
        if PurePosixPath(path).suffix not in extensions:
            continue
        regular_file(root, path)
        targets.append(path)
    if not targets or len(targets) > 10000 or len(set(targets)) != len(targets):
        raise QualificationError("Empty, duplicate or excessive Python target inventory")
    return sorted(targets)


def scan_command(engine: Path, bundle: Path, targets: list[str],
                 config_directory: Path | None = None) -> list[str]:
    return [str(engine), "scan", "--json", "--strict", "--time", "--verbose",
            "--disable-version-check", "--no-rewrite-rule-ids",
            "--config", str(bundle / "python" if config_directory is None else config_directory),
            "--", *targets]


def qualify_report(data: dict, *, exit_code: int, targets: list[str],
                   manifest: dict, engine_version: str) -> dict:
    if exit_code != 0 or not isinstance(data, dict) or data.get("version") != engine_version:
        raise QualificationError("Supplemental scanner failed or reported a different engine")
    results, errors = data.get("results"), data.get("errors")
    if not isinstance(results, list) or not isinstance(errors, list) or errors:
        raise QualificationError("Missing results or reported analysis errors")
    if data.get("skipped_rules") != []:
        raise QualificationError("Missing skipped-rule receipt or unevaluated rules")
    paths, timing = data.get("paths"), data.get("time")
    scanned = paths.get("scanned") if isinstance(paths, dict) else None
    skipped = paths.get("skipped") if isinstance(paths, dict) else None
    loaded = timing.get("rules") if isinstance(timing, dict) else None
    expected = {r["id"]: r for r in manifest["rules"]}
    if skipped != []:
        raise QualificationError("Missing skipped-path receipt or skipped explicit targets")
    if (not isinstance(scanned, list) or not scanned
            or any(not isinstance(p, str) for p in scanned)
            or len(set(scanned)) != len(scanned) or set(scanned) != set(targets)):
        raise QualificationError("Tracked Python coverage is incomplete or inconsistent")
    if (not isinstance(loaded, list) or any(not isinstance(r, str) for r in loaded)
            or len(set(loaded)) != len(loaded) or set(loaded) != set(expected)):
        raise QualificationError("Loaded rule inventory differs from the pinned manifest")
    for finding in results:
        if (not isinstance(finding, dict) or finding.get("check_id") not in expected
                or finding.get("path") not in scanned
                or not isinstance(finding.get("extra"), dict)
                or finding["extra"].get("severity") != expected[finding["check_id"]]["severity"]):
            raise QualificationError("Finding identity is outside the qualified inventory")
    return {"mode": "supplemental-advisory", "rules_revision": REVISION,
            "engine_version": engine_version, "rules_loaded": len(loaded),
            "tracked_python_files": len(targets), "scanned_python_files": len(scanned),
            "advisory_findings": len(results), "analysis_errors": 0,
            "historical_registry_parity": "unavailable"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--engine-version")
    parser.add_argument("--engine-sha256")
    parser.add_argument("--source", default=".")
    args = parser.parse_args(argv)
    try:
        manifest = verify_bundle()
        if args.verify_only:
            print(json.dumps({"revision": REVISION, "verified_rules": len(manifest["rules"])}))
            return 0
        if (args.engine is None or not args.engine.is_absolute() or args.engine.is_symlink()
                or not args.engine.is_file() or not args.engine_version
                or not re.fullmatch(r"[0-9a-f]{64}", args.engine_sha256 or "")):
            raise QualificationError("An absolute, digest-pinned CLI and version are required")
        if hashlib.sha256(args.engine.read_bytes()).hexdigest() != args.engine_sha256:
            raise QualificationError("Engine digest does not match the caller's qualified pin")
        env = dict(os.environ, SEMGREP_SEND_METRICS="off", OPENGREP_SEND_METRICS="off",
                   OPENGREP_ENABLE_VERSION_CHECK="0", SEMGREP_ENABLE_VERSION_CHECK="0")
        version = subprocess.run([str(args.engine), "--version"], env=env, check=True,
                                 capture_output=True, text=True, timeout=30).stdout.strip()
        if version != args.engine_version:
            raise QualificationError("Engine version differs from the caller's qualified pin")
        root = Path.cwd().resolve()
        targets = tracked_targets(root, args.source)
        with tempfile.TemporaryDirectory(prefix="qodana-opengrep-") as tmp:
            report_path, diagnostic_path = Path(tmp) / "report.json", Path(tmp) / "diagnostics.txt"
            with report_path.open("wb") as report, diagnostic_path.open("wb") as diagnostics:
                scan = subprocess.run(scan_command(args.engine, BUNDLE, targets), cwd=root,
                                      env=env, stdout=report, stderr=diagnostics, timeout=600)
            if report_path.stat().st_size > 64 * 1024 * 1024:
                raise QualificationError("Scanner report exceeds the bounded receipt budget")
            data = json.loads(report_path.read_text(encoding="utf-8"))
            receipt = qualify_report(data, exit_code=scan.returncode, targets=targets,
                                     manifest=manifest, engine_version=version)
        receipt["engine_sha256"] = args.engine_sha256
        receipt["manifest_sha256"] = hashlib.sha256((BUNDLE / "manifest.json").read_bytes()).hexdigest()
        print(json.dumps(receipt, sort_keys=True))
        return 0
    except QualificationError as exc:
        print(f"Qodana supplement incomplete: {exc}", file=sys.stderr)
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError):
        print("Qodana supplement incomplete: acquisition, execution or receipt failure", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
