#!/usr/bin/env python3
"""Qualify the pinned 2.1 parser against static controls and an unchanged receiver."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if __package__:
    from . import scan_qodana_profiles as profiles
else:
    import scan_qodana_profiles as profiles

shared = profiles.shared
ROOT = Path(__file__).resolve().parents[1]
RECEIVER = "14be4b96f8a0f1fec94d8d4d2cd0b12b9152e4b7"
ENGINES = {
    "2.0.0": (161274624, "37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0"),
    "2.1.0": (161695104, "d6a68a84c01a3d8ee933f60847decf1b4d0fd7791a26833b32b95922baf28974"),
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def error_type(error):
    kind = error.get("type")
    return kind[0] if isinstance(kind, list) and kind and isinstance(kind[0], str) else kind


def run(command, *, cwd, env):
    return subprocess.run(command, cwd=cwd, env=env, check=False, capture_output=True,
                          text=True, timeout=600, stdin=subprocess.DEVNULL)


def engine_identity(engine, version, env):
    size, digest = ENGINES[version]
    check(engine.is_absolute() and not engine.is_symlink() and engine.is_file(), "Invalid engine path")
    check(engine.stat().st_size == size and hashlib.sha256(engine.read_bytes()).hexdigest() == digest,
          "Engine bytes differ from the upstream release")
    result = run([str(engine), "--version"], cwd=ROOT, env=env)
    check(result.returncode == 0 and result.stdout.strip() == version, "Wrong engine version")
    shared.qualify_diagnostics(result.stderr, version)


def write_source(root, files, env):
    root.mkdir(mode=0o700)
    check(run(["git", "init", "-q"], cwd=root, env=env).returncode == 0, "Git initialization failed")
    for name, content in files.items():
        target = root / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    check(run(["git", "add", "-f", "--", *files], cwd=root, env=env).returncode == 0,
          "Fixture tracking failed")


def scan(engine, version, source, config, targets, rules, env):
    result = run(profiles.profile_command(engine, profiles.BUNDLE, config, targets), cwd=source, env=env)
    shared.qualify_diagnostics(result.stderr, version)
    check(len(result.stdout.encode()) <= 64 * 1024 * 1024, "Report exceeds budget")
    data = json.loads(result.stdout)
    receipt = shared.qualify_report(data, exit_code=result.returncode, targets=targets,
                                    manifest={"rules": rules}, engine_version=version)
    return data, receipt


def qualify(engine, previous, receiver, workspace, env):
    manifest = profiles.verify_bundle()
    by_id = {rule["id"]: rule for rule in manifest["rules"]}
    cases_root = ROOT / "opengrep/qualification/qodana-python-compatibility"

    # These files are scanner inputs, never imported, compiled or executed.
    syntax = {f"syntax.{extension}": "x = flag?.2:0;\ny = value?.field;\ny = value?.[0];\ny = value?.();\n"
              for extension in ("js", "ts")}
    source = workspace / "syntax"
    write_source(source, syntax, env)
    config = workspace / "syntax-rules"
    config.mkdir()
    syntax_rule = {"id": "conditional_decimal_control", "languages": ["javascript", "typescript"],
                   "pattern": "$C ? $T : $E", "message": "Static parser control", "severity": "INFO"}
    (config / "rule.yaml").write_text(json.dumps({"rules": [syntax_rule]}), encoding="utf-8")
    old = run(profiles.profile_command(previous, profiles.BUNDLE, config, list(syntax)), cwd=source, env=env)
    old_report = json.loads(old.stdout)
    old_errors = old_report.get("errors", [])
    print(json.dumps({"control": "old-parser-diagnostic", "exit_code": old.returncode,
                      "engine_version": old_report.get("version"),
                      "error_types": dict(Counter(error_type(error) for error in old_errors))}))
    check(old.returncode == 3 and old_report.get("version") == "2.0.0" and old_errors
          and all(error_type(error) == "PartialParsing" and error.get("code") == 3 for error in old_errors)
          and {error.get("path") for error in old_errors} == set(syntax),
          "The old engine did not reproduce the decimal-conditional parser failure")
    report, _ = scan(engine, "2.1.0", source, config, list(syntax), [syntax_rule], env)
    check(Counter((finding["path"], finding["start"]["line"]) for finding in report["results"])
          == Counter({(name, 1): 1 for name in syntax}),
          "Conditional and optional-chaining controls differ")
    print(json.dumps({"control": "decimal-conditional", "old_engine": "2.0.0", "old_exit": old.returncode,
                      "new_engine": "2.1.0", "conditional_matches": 2, "optional_chain_matches": 0}))

    cases = json.loads((cases_root / "input-cases.json").read_text())["cases"]
    for case in cases:
        check(hashlib.sha256(case["source"].encode()).hexdigest() == case["sha256"], "Changed Python fixture")
    source = workspace / "python-controls"
    write_source(source, {case["path"]: case["source"] for case in cases}, env)
    rule = by_id[shared.PYTHON_TRANSFORM["rule_id"]]
    config = workspace / "python-rules"
    shared.stage_rules(profiles.BUNDLE, config, [rule], [shared.PYTHON_TRANSFORM])
    report, _ = scan(engine, "2.1.0", source, config, [case["path"] for case in cases], [rule], env)
    actual = Counter(finding["path"] for finding in report["results"])
    check(all(actual[case["path"]] == case["expected_matches"] for case in cases), "Python selector regression")
    print(json.dumps({"control": "python-selector", "cases": len(cases), "matches": sum(actual.values())}))

    csharp = {"Predicates.cs": "using System;\nclass C {\n"
              "bool TrueMethod(int value) { return true; }\n"
              "bool FalseMethod(int value) { return false; }\n"
              "Func<int, bool> TrueLambda = value => true;\n"
              "Func<int, bool> FalseLambda = value => false;\n}\n"}
    source = workspace / "csharp-controls"
    write_source(source, csharp, env)
    rule = {"id": "csharp_predicate_shape", "languages": ["csharp"], "severity": "INFO",
            "message": "Static predicate shape control", "pattern-either": [
                {"pattern": "$RETURNTYPE $FUNC(...) { return true; }"}, {"pattern": "(...) => true"}]}
    config = workspace / "csharp-rules"
    config.mkdir()
    (config / "rule.yaml").write_text(json.dumps({"rules": [rule]}), encoding="utf-8")
    report, _ = scan(engine, "2.1.0", source, config, list(csharp), [rule], env)
    check(Counter((finding["path"], finding["start"]["line"]) for finding in report["results"])
          == Counter({("Predicates.cs", 3): 1, ("Predicates.cs", 5): 1}), "C# expression shape regression")
    print(json.dumps({"control": "csharp-expression", "positive_cases": 2, "negative_cases": 2}))

    samples = json.loads((cases_root / "all-profile-inputs.json").read_text())
    for item in samples.values():
        check(hashlib.sha256(item["text"].encode()).hexdigest() == item["sha256"], "Changed profile fixture")
    source = workspace / "all-profiles"
    files = {name: item["text"] for name, item in samples.items()}
    files.update({".gitignore": "python/\n", ".semgrepignore": "python/\n"})
    write_source(source, files, env)
    for helper, expected in (("scan_qodana_profiles.py", 393), ("scan_qodana.py", 68)):
        result = run([sys.executable, "-B", str(ROOT / "opengrep" / helper), "--engine", str(engine),
                      "--engine-version", "2.1.0", "--engine-sha256", ENGINES["2.1.0"][1]], cwd=source, env=env)
        check(result.returncode == 0, f"{helper} strict profile qualification failed")
        receipt = json.loads(result.stdout)
        check(receipt["rules_loaded"] == expected and receipt["analysis_errors"] == 0, "Incomplete profile rules")
        check(receipt["scanned_files" if expected == 393 else "scanned_python_files"] == (9 if expected == 393 else 1),
              "Incomplete profile files")
        print(json.dumps({"control": helper, **receipt}, sort_keys=True))

    result = run([sys.executable, "-B", str(ROOT / "opengrep/scan_qodana_profiles.py"),
                  "--engine", str(engine), "--engine-version", "2.1.0",
                  "--engine-sha256", ENGINES["2.1.0"][1]], cwd=receiver, env=env)
    check(result.returncode == 0, "Unchanged Workbench strict full-source qualification failed")
    receipt = json.loads(result.stdout)
    check((receipt["tracked_files"], receipt["scanned_files"], receipt["rules_loaded"], receipt["analysis_errors"])
          == (217, 217, 187, 0), "Unexpected Workbench source or rule inventory")
    print(json.dumps({"control": "workbench-full-source", "source_commit": RECEIVER, **receipt}, sort_keys=True))


def archive_policy():
    spec = importlib.util.spec_from_file_location("archive_sast", ROOT / "security/offline-ai/scripts/scan_archive_sast.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def finding_coordinates(finding, profile):
    """Copy only identifiers and checked coordinates after strict report validation."""
    positions = []
    for name in ("start", "end"):
        point = finding.get(name)
        check(isinstance(point, dict), "Missing finding coordinates")
        for key in ("line", "col"):
            check(type(point.get(key)) is int and point[key] > 0, "Invalid finding coordinate")
        positions.append((point["line"], point["col"]))
    check(positions[0] <= positions[1], "Reversed finding coordinates")
    return {"profile": profile, "path": finding["path"], "rule_id": finding["check_id"],
            "severity": finding["extra"]["severity"], "start_line": positions[0][0],
            "start_col": positions[0][1], "end_line": positions[1][0], "end_col": positions[1][1]}


def qodana_receipt(engine, receiver, destination, env):
    """Retain complete, explicitly unreviewed advisory metadata without raw reports."""
    check(not destination.is_symlink() and not destination.resolve().is_relative_to(receiver),
          "Diagnostic destination must be outside the receiver")
    module = archive_policy()
    source_sha = module.checked_source(receiver)
    manifest = profiles.verify_bundle()
    extensions = tuple(sorted(set().union(*(spec[2] for spec in profiles.PROFILE_CONTRACTS.values()))))
    targets = shared.tracked_targets(receiver, ".", extensions)
    selected, absent = profiles.select_profiles(manifest, targets, None)
    by_id = {rule["id"]: rule for rule in manifest["rules"]}
    receipts, findings, selected_rules = {}, [], {}
    with tempfile.TemporaryDirectory(prefix="qodana-advisories-") as temporary:
        for name, paths in selected.items():
            rules = [by_id[identifier] for identifier in manifest["profiles"][name]["rule_ids"]]
            config = Path(temporary) / name / "rules"
            transforms = profiles.stage_profile(profiles.BUNDLE, config, rules, manifest["compatibility_transforms"])
            data, _ = scan(engine, "2.1.0", receiver, config, paths, rules, env)
            receipts[name] = profiles.qualify_profile(data, name=name, rules=rules, targets=paths,
                                                     exit_code=0, engine_version="2.1.0")
            receipts[name]["compatibility_transforms"] = transforms
            findings.extend(finding_coordinates(finding, name) for finding in data["results"])
            selected_rules.update({rule["id"]: {key: rule[key] for key in
                                   ("path", "sha256", "git_blob_sha1", "severity")} for rule in rules})
    check(module.checked_source(receiver) == source_sha, "Receiver changed during advisory diagnostic")
    receipt = {"status": "unreviewed-advisories", "source_commit": RECEIVER, "source_sha256": source_sha,
               "engine_version": "2.1.0", "engine_sha256": ENGINES["2.1.0"][1], "exit_code": 0,
               "collector_sha256": module.sha256(Path(__file__).read_bytes()),
               "rules_revision": shared.REVISION,
               "manifest_sha256": module.sha256((profiles.BUNDLE / profiles.MANIFEST).read_bytes()),
               "targets_sha256": module.target_digest(targets), "scanned_paths": sorted(targets),
               "profiles": receipts, "not_applicable_no_targets": absent, "analysis_errors": 0,
               "rules": selected_rules,
               "findings": sorted(findings, key=lambda item: tuple(item[key] for key in
                           ("profile", "path", "rule_id", "start_line", "start_col", "end_line", "end_col"))),
               "files_sha256": {name: module.sha256(shared.regular_file(receiver, name).read_bytes()) for name in targets}}
    check(module.checked_source(receiver) == source_sha, "Receiver changed while hashing advisory inputs")
    with destination.open("x", encoding="utf-8") as output:
        output.write(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "source_commit": RECEIVER, "source_sha256": source_sha,
                      "files_scanned": len(targets), "findings": len(findings), "profiles": receipts}, sort_keys=True))


def offline_receipt(previous, receiver, destination, env):
    module = archive_policy()
    source_sha = module.checked_source(receiver)
    rules = ROOT / "security/offline-ai/.opengrep/rules.yaml"
    result = run([str(previous), "scan", "--strict", "--disable-nosem", "--taint-intrafile", "--timeout", "30",
                  "--config", str(rules), "--error", "--exclude", ".git", "--json", "."], cwd=receiver, env=env)
    check(len(result.stdout.encode()) <= module.MAX_REPORT_BYTES, "Offline report exceeds budget")
    report = json.loads(result.stdout)
    check(module.checked_source(receiver) == source_sha, "Receiver changed during offline diagnostic")
    findings = [dict(zip(module.COORDINATES, module.identity(item))) for item in report["results"]]
    paths = report["paths"]["scanned"]
    receipt = {"status": "unreviewed-diagnostic", "source_commit": RECEIVER, "source_sha256": source_sha,
               "engine_version": report["version"], "engine_sha256": ENGINES["2.0.0"][1], "exit_code": result.returncode,
               "rules_sha256": module.sha256(rules.read_bytes()), "targets_sha256": module.target_digest(paths),
               "scanned_paths": paths, "findings": findings,
               "error_types": dict(Counter(error_type(item) for item in report.get("errors", []))),
               "files_sha256": {name: module.sha256(shared.regular_file(receiver, name).read_bytes()) for name in paths}}
    check(module.checked_source(receiver) == source_sha, "Receiver changed while hashing offline inputs")
    destination.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": receipt["status"], "files_scanned": len(paths), "findings": len(findings),
                      "errors": receipt["error_types"], "exit_code": result.returncode, "source_sha256": source_sha}))
    check(result.returncode in (0, 1) and report["version"] == "2.0.0" and report.get("errors") == [],
          "Offline diagnostic was incomplete; retained metadata is not an accepted receipt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--receiver", type=Path, required=True)
    diagnostic = parser.add_mutually_exclusive_group()
    diagnostic.add_argument("--offline-receipt", type=Path)
    diagnostic.add_argument("--qodana-receipt", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="opengrep-2.1-") as temporary:
        workspace = Path(temporary)
        home = workspace / "home"
        home.mkdir(mode=0o700)
        env = {"PATH": os.environ["PATH"], "HOME": str(home), "TMPDIR": str(workspace),
               "XDG_CACHE_HOME": str(home / "cache"), "LANG": "C.UTF-8",
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
               "SEMGREP_SEND_METRICS": "off", "OPENGREP_SEND_METRICS": "off",
               "SEMGREP_ENABLE_VERSION_CHECK": "0", "OPENGREP_ENABLE_VERSION_CHECK": "0"}
        receiver = args.receiver.resolve()
        check(run(["git", "rev-parse", "HEAD"], cwd=receiver, env=env).stdout.strip() == RECEIVER,
              "Receiver commit differs from the qualification input")
        engine_identity(args.engine, "2.1.0", env)
        engine_identity(args.previous, "2.0.0", env)
        if args.offline_receipt:
            offline_receipt(args.previous, receiver, args.offline_receipt, env)
        elif args.qodana_receipt:
            qodana_receipt(args.engine, receiver, args.qodana_receipt, env)
        else:
            qualify(args.engine, args.previous, receiver, workspace, env)


if __name__ == "__main__":
    main()
