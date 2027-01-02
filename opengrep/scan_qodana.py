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
PYTHON_TRANSFORM = {
    "name": "python-wildcard-call-selector",
    "rule_id": "python_exec_rule-linux-command-wildcard-injection",
    "path": "python/exec/rule-linux-command-wildcard-injection.yml",
    "original_git_blob_sha1": "aa774d89ce7d7419d8970148fc6b1c47eecbc215",
    "original_sha256": "c78b58400f82dfb4b16f6d84549d0a587fc7ee00323159fdbee87e7991deb045",
    "before": r'''    patterns:
      - pattern-either:
          - pattern: |-
              os.$X("$CMD", ...)
          - pattern: |-
              subprocess.Popen("$CMD", shell=True, ...)
      - metavariable-regex:
          metavariable: $CMD
          regex: '(.*?)(\*|\?)'
      - pattern-not-inside: |-
          os.spawnvp(...)
    metavariable-regex:
      X: "(system|popen|popen2|popen3|popen4)"
''',
    "after": r'''    patterns:
      - pattern-either:
          - patterns:
              - pattern: |-
                  os.$X("$CMD", ...)
              - metavariable-regex:
                  metavariable: $X
                  regex: "(system|popen|popen2|popen3|popen4)"
          - pattern: |-
              subprocess.Popen("$CMD", shell=True, ...)
      - metavariable-regex:
          metavariable: $CMD
          regex: '(.*?)(\*|\?)'
      - pattern-not-inside: |-
          os.spawnvp(...)
''',
    "occurrences": 1,
    "derived_git_blob_sha1": "2b44d5e6a9d1db67b7613e726966ad8b9a0dbc05",
    "derived_sha256": "1af468e26295af00a2d736207de6550d972f9c031471832772e67cc713f71b5e",
    "tested_engines": ["1.33.1", "2.0.0", "2.1.0"],
}
MAX_DIAGNOSTIC_BYTES = 4 * 1024 * 1024
EXPERIMENTAL_OPTION_NOTICE = (
    "[WARNING]: !!! You're using one or more options starting with '--x-'. These options are not part "
    "of the opengrep API. They will change or will be removed without notice !!!"
)
UNSUPPORTED_VERSION_NOTICE = "[WARNING]: --disable-version-check is not supported by opengrep and has no effect"
OPTION_NOTICES = {
    "1.33.1": {EXPERIMENTAL_OPTION_NOTICE},
    "2.0.0": {EXPERIMENTAL_OPTION_NOTICE, UNSUPPORTED_VERSION_NOTICE},
    "2.1.0": {EXPERIMENTAL_OPTION_NOTICE, UNSUPPORTED_VERSION_NOTICE},
}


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


def verify_transform_binding(transform: dict, rules: list[dict]) -> None:
    original = next((rule for rule in rules if rule["id"] == transform["rule_id"]), None)
    if (type(transform["occurrences"]) is not int or transform["occurrences"] != 1
            or original is None or original["path"] != transform["path"]
            or original["git_blob_sha1"] != transform["original_git_blob_sha1"]
            or original["sha256"] != transform["original_sha256"]
            or original["languages"] != [PurePosixPath(transform["path"]).parts[0]]):
        raise QualificationError("Compatibility transformation is not bound to its original rule")


def stage_rules(bundle: Path, destination: Path, rules: list[dict], transforms: list[dict]) -> list[dict]:
    """Stage verified originals and caller-approved, hash-bound temporary derivatives."""
    by_rule = {transform["rule_id"]: transform for transform in transforms}
    if len(by_rule) != len(transforms):
        raise QualificationError("Duplicate staging transformation")
    for transform in transforms:
        verify_transform_binding(transform, rules)
    applied = []
    destination.mkdir(mode=0o700, parents=True)
    for rule in rules:
        content = regular_file(bundle, rule["path"]).read_bytes()
        target = destination.joinpath(*PurePosixPath(rule["path"]).parts)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(content)
        verify_record(destination, rule)
        transform = by_rule.get(rule["id"])
        if transform is None:
            continue
        before, after = transform["before"].encode("utf-8"), transform["after"].encode("utf-8")
        if content.count(before) != transform["occurrences"]:
            raise QualificationError("Compatibility transformation requires exactly one original block")
        target.write_bytes(content.replace(before, after, 1))
        verify_record(destination, {
            "path": rule["path"], "git_blob_sha1": transform["derived_git_blob_sha1"],
            "sha256": transform["derived_sha256"],
        })
        applied.append({key: transform[key] for key in (
            "name", "rule_id", "original_git_blob_sha1", "original_sha256",
            "derived_git_blob_sha1", "derived_sha256",
        )})
    return applied


def qualify_diagnostics(diagnostics: str, engine_version: str) -> int:
    """Reject incomplete analysis; count only exact version-bound option notices."""
    if not isinstance(diagnostics, str) or len(diagnostics.encode("utf-8")) > MAX_DIAGNOSTIC_BYTES:
        raise QualificationError("Scanner diagnostics exceed the bounded receipt budget")
    cleaned = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", diagnostics)
    accepted = 0
    for line in cleaned.splitlines():
        message = line.strip()
        message = re.sub(r"^\[\d+(?:\.\d+)?\]\s*(?=\[(?:WARNING|ERROR)\]|(?:WARNING|ERROR):)",
                         "", message, flags=re.IGNORECASE)
        if message in OPTION_NOTICES.get(engine_version, set()):
            accepted += 1
            continue
        if (re.match(r"^(?:\[(?:WARNING|ERROR)\](?=[:\s]|$)|(?:WARNING|ERROR):)", message, re.IGNORECASE)
                or re.search(r"\b(?:skipped|skipping|ignored|ignoring)\s+(?:an?\s+)?"
                             r"(?:unknown\s+)?field\b|\bfixpoint\s+timeout\b", message, re.IGNORECASE)):
            raise QualificationError("Scanner diagnostics report incomplete analysis")
    return accepted


def read_diagnostics(path: Path, engine_version: str) -> int:
    if path.stat().st_size > MAX_DIAGNOSTIC_BYTES:
        raise QualificationError("Scanner diagnostics exceed the bounded receipt budget")
    return qualify_diagnostics(path.read_text(encoding="utf-8"), engine_version)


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
        verify_transform_binding(PYTHON_TRANSFORM, rules)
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
            "--no-git-ignore", "--x-ignore-semgrepignore-files",
            "--", *targets]


def qualify_report(data: dict, *, exit_code: int, targets: list[str],
                   manifest: dict, engine_version: str) -> dict:
    if exit_code != 0:
        # subprocess.returncode is an integer; never echo arbitrary inputs.
        if type(exit_code) is int:
            raise QualificationError(f"Supplemental scanner returned nonzero exit code {exit_code}")
        raise QualificationError("Supplemental scanner returned an invalid exit code")
    if not isinstance(data, dict):
        raise QualificationError("Supplemental scanner report is not an object")
    if data.get("version") != engine_version:
        raise QualificationError("Supplemental scanner report engine version differs from the qualified pin")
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
        version_result = subprocess.run([str(args.engine), "--version"], env=env, check=True,
                                        capture_output=True, text=True, timeout=30)
        version = version_result.stdout.strip()
        if version != args.engine_version:
            raise QualificationError("Engine version differs from the caller's qualified pin")
        if version not in PYTHON_TRANSFORM["tested_engines"]:
            raise QualificationError("Python compatibility transformation is unqualified for this engine")
        version_notices = qualify_diagnostics(version_result.stderr or "", version)
        root = Path.cwd().resolve()
        targets = tracked_targets(root, args.source)
        with tempfile.TemporaryDirectory(prefix="qodana-opengrep-") as tmp:
            config = Path(tmp) / "rules"
            applied = stage_rules(BUNDLE, config, manifest["rules"], [PYTHON_TRANSFORM])
            report_path, diagnostic_path = Path(tmp) / "report.json", Path(tmp) / "diagnostics.txt"
            with report_path.open("wb") as report, diagnostic_path.open("wb") as diagnostics:
                scan = subprocess.run(scan_command(args.engine, BUNDLE, targets, config_directory=config), cwd=root,
                                      env=env, stdout=report, stderr=diagnostics, timeout=600)
            scan_notices = read_diagnostics(diagnostic_path, version)
            if report_path.stat().st_size > 64 * 1024 * 1024:
                raise QualificationError("Scanner report exceeds the bounded receipt budget")
            data = json.loads(report_path.read_text(encoding="utf-8"))
            receipt = qualify_report(data, exit_code=scan.returncode, targets=targets,
                                     manifest=manifest, engine_version=version)
            receipt["compatibility_transforms"] = applied
            receipt["accepted_option_notices"] = version_notices + scan_notices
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
