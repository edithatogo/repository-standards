#!/usr/bin/env python3
"""Run complete, byte-pinned Qodana profiles with private advisory receipts."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

if __package__:
    from . import scan_qodana as shared
else:
    import scan_qodana as shared

QualificationError = shared.QualificationError
BUNDLE = shared.BUNDLE
MANIFEST = "all-manifest.json"
RULE_COUNT = 393
APPROVED_TRANSFORM = {
    "name": "csharp-lambda-expression-terminator",
    "rule_id": "csharp_crypto_rule-CertificateValidationDisabled",
    "path": "csharp/crypto/rule-CertificateValidationDisabled.yml",
    "original_git_blob_sha1": "9c1395916a63f81a598913a08188bedb5b573b33",
    "original_sha256": "d16c9c9b2eaa13d8f5117281583fcabaa59d10d75b25d2bf43a5ebeff0894db3",
    "before": '        - pattern: "(...) => true;"\n',
    "after": '        - pattern: "(...) => true"\n',
    "occurrences": 1,
    "derived_git_blob_sha1": "a00bafa792890739933887c97ba73bbfca69d575",
    "derived_sha256": "d5410e6ed8706a1e841b2ba74faefa293621b878229dbaa1c1dbaa7485a57502",
    "tested_engines": ["1.33.1", "2.0.0"],
}
# This contract belongs to the qualified, immutable source revision above.
PROFILE_CONTRACTS = {
    "python": (68, {"python"}, {".py", ".pyi"}),
    "javascript-typescript": (
        114, {"javascript", "typescript"},
        {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"},
    ),
    "c-cpp": (
        62, {"c", "cpp"},
        {".c", ".h", ".cpp", ".cc", ".cxx", ".C", ".hh", ".hpp", ".hxx", ".c++", ".h++"},
    ),
    "csharp": (30, {"csharp"}, {".cs"}),
    "go": (27, {"go"}, {".go"}),
    "java": (2, {"java"}, {".java"}),
    "scala": (85, {"scala"}, {".scala"}),
    "swift": (5, {"swift"}, {".swift"}),
}
LICENSE_PATHS = {
    "MIT": {"LICENSE"},
    "Apache-2.0": {"licenses/Apache-2.0.txt"},
    "GPL-2.0": {"licenses/GPL-2.0.txt"},
    "LGPL-3.0": {"rules/lgpl/LICENSE", "licenses/GPL-3.0.txt"},
    "LGPL-3.0-or-later+Commons-Clause-1.0": {"jetbrains/LICENSE", "licenses/GPL-3.0.txt"},
}


def _unique_strings(value: object, *, empty: bool = False) -> set[str]:
    if (not isinstance(value, list) or (not value and not empty)
            or any(not isinstance(item, str) or not item for item in value)
            or len(set(value)) != len(value)):
        raise QualificationError("Invalid or duplicate manifest list")
    return set(value)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise QualificationError("Duplicate manifest object key")
        result[key] = value
    return result


def _verify_record(root: Path, record: dict) -> None:
    if (not isinstance(record, dict) or not isinstance(record.get("path"), str)
            or not isinstance(record.get("git_blob_sha1"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", record["git_blob_sha1"])
            or not isinstance(record.get("sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
        raise QualificationError("Invalid file identity record")
    shared.verify_record(root, record)


def _expected_license(path: str) -> str:
    if path.startswith("jetbrains/"):
        return "LGPL-3.0-or-later+Commons-Clause-1.0"
    if path.startswith("rules/lgpl/"):
        return "LGPL-3.0"
    if path.startswith("c/"):
        return "GPL-2.0"
    if path.startswith("go/") and path != "go/crypto/rule-tlsversion.yml":
        return "Apache-2.0"
    if path.startswith(("python/", "javascript/", "csharp/", "scala/", "go/")):
        return "MIT"
    raise QualificationError("Rule path is outside the qualified source groups")


def _verify_transforms(transforms: object, rules: list[dict]) -> None:
    if (transforms != [APPROVED_TRANSFORM]
            or type(transforms[0]["occurrences"]) is not int):
        raise QualificationError("Missing or unqualified compatibility transformation")
    original = next((rule for rule in rules if rule["id"] == APPROVED_TRANSFORM["rule_id"]), None)
    if (original is None or original["path"] != APPROVED_TRANSFORM["path"]
            or original["git_blob_sha1"] != APPROVED_TRANSFORM["original_git_blob_sha1"]
            or original["sha256"] != APPROVED_TRANSFORM["original_sha256"]
            or original["languages"] != ["csharp"]):
        raise QualificationError("Compatibility transformation is not bound to its original rule")


def verify_bundle(root: Path = BUNDLE) -> dict:
    """Verify the whole pack, including profiles not selected for execution."""
    try:
        if root.is_symlink() or not root.is_dir():
            raise QualificationError("Invalid bundle directory")
        manifest = json.loads(
            shared.regular_file(root, MANIFEST).read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
        )
        if (type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
                or manifest["repository"] != "qodana/opengrep-sast-rules"
                or manifest["revision"] != shared.REVISION or manifest["git_tree"] != shared.TREE
                or manifest["mode"] != "supplemental-advisory"
                or type(manifest["rule_count"]) is not int or manifest["rule_count"] != RULE_COUNT):
            raise QualificationError("Unqualified all-language source or mode")
        legacy = manifest["python_manifest"]
        if legacy["path"] != "manifest.json":
            raise QualificationError("Missing legacy Python manifest identity")
        _verify_record(root, legacy)

        licenses = manifest["licenses"]
        required_licenses = set().union(*LICENSE_PATHS.values())
        if not isinstance(licenses, list) or len(licenses) != len(required_licenses) + 1:
            raise QualificationError("Incomplete licence and notice inventory")
        license_paths = set()
        for record in licenses:
            _verify_record(root, record)
            path, origin = record["path"], record["origin"]
            if (path in license_paths or not isinstance(origin, dict)
                    or not isinstance(origin.get("repository"), str) or not origin["repository"]
                    or not isinstance(origin.get("path"), str) or not origin["path"]
                    or record["kind"] != ("notice" if path == "NOTICE.md" else "license")):
                raise QualificationError("Invalid or duplicate licence provenance")
            if record["kind"] == "license" and (
                    not isinstance(origin.get("revision"), str)
                    or not re.fullmatch(r"[0-9a-f]{40}", origin["revision"])):
                raise QualificationError("Licence origin is not immutable")
            license_paths.add(path)
        if license_paths != required_licenses | {"NOTICE.md"}:
            raise QualificationError("Licence paths differ from the qualified inventory")

        rules = manifest["rules"]
        if not isinstance(rules, list) or len(rules) != RULE_COUNT:
            raise QualificationError("Incomplete global rule inventory")
        identifiers, paths = set(), set()
        all_languages = set().union(*(spec[1] for spec in PROFILE_CONTRACTS.values()))
        referenced_licenses = set()
        for rule in rules:
            _verify_record(root, rule)
            path, identifier = rule["path"], rule["id"]
            languages = _unique_strings(rule["languages"])
            required = _unique_strings(rule["license_paths"])
            if (PurePosixPath(path).suffix not in (".yml", ".yaml") or path in paths
                    or not isinstance(identifier, str) or not identifier or identifier in identifiers
                    or not languages <= all_languages
                    or rule["severity"] not in ("INFO", "WARNING", "ERROR")
                    or rule["license"] not in LICENSE_PATHS
                    or rule["license"] != _expected_license(path)
                    or required != LICENSE_PATHS[rule["license"]]):
                raise QualificationError("Invalid, duplicate or unqualified rule record")
            identifiers.add(identifier)
            paths.add(path)
            referenced_licenses.update(required)
        if referenced_licenses != required_licenses:
            raise QualificationError("Incomplete rule licence references")
        _verify_transforms(manifest["compatibility_transforms"], rules)

        profiles = manifest["profiles"]
        if not isinstance(profiles, dict) or set(profiles) != set(PROFILE_CONTRACTS):
            raise QualificationError("Incomplete profile inventory")
        assigned = set()
        for name, (count, languages, extensions) in PROFILE_CONTRACTS.items():
            profile = profiles[name]
            ids = _unique_strings(profile["rule_ids"])
            blocked = _unique_strings(profile["blocked_rule_ids"], empty=True)
            expected = {rule["id"] for rule in rules if set(rule["languages"]) <= languages}
            expected_transforms = {APPROVED_TRANSFORM["name"]} if name == "csharp" else set()
            if (len(ids) != count or ids != expected or assigned & ids
                    or _unique_strings(profile["languages"]) != languages
                    or _unique_strings(profile["extensions"]) != extensions
                    or type(profile["qualified"]) is not bool
                    or not profile["qualified"] or blocked
                    or _unique_strings(profile["compatibility_transform_names"], empty=True) != expected_transforms):
                raise QualificationError("Profile membership or qualification differs from the contract")
            assigned.update(ids)
        if assigned != identifiers:
            raise QualificationError("Profiles do not cover the complete unique rule inventory")
        ts_count = sum("typescript" in rule["languages"] for rule in rules)
        if (ts_count != 40
                or type(profiles["javascript-typescript"]["explicit_typescript_rule_count"]) is not int
                or profiles["javascript-typescript"]["explicit_typescript_rule_count"] != ts_count):
            raise QualificationError("TypeScript declaration inventory differs from the source")

        actual = set()
        for path in root.rglob("*"):
            if path.is_symlink():
                raise QualificationError("Symlink in the bundled inventory")
            if path.is_dir():
                continue
            if not path.is_file():
                raise QualificationError("Non-regular file in the bundled inventory")
            actual.add(path.relative_to(root).as_posix())
        if actual != paths | license_paths | {MANIFEST, legacy["path"]}:
            raise QualificationError("Physical bundle differs from the exact file inventory")
        return manifest
    except QualificationError:
        raise
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise QualificationError("Invalid or unreadable all-language manifest") from exc


def parse_selection(manifest: dict, selection: str) -> list[str] | None:
    if selection == "auto":
        return None
    names = [part.strip() for part in selection.split(",")]
    if (not names or any(name not in manifest["profiles"] for name in names)
            or len(set(names)) != len(names)):
        raise QualificationError("Expected auto or unique comma-separated profile names")
    for name in names:
        _require_qualified(manifest, name)
    return names


def _require_qualified(manifest: dict, name: str) -> None:
    if not manifest["profiles"][name]["qualified"]:
        raise QualificationError(
            f"Profile {name} is unqualified; no partial profile is accepted"
        )


def select_profiles(manifest: dict, targets: list[str],
                    requested: list[str] | None) -> tuple[dict[str, list[str]], list[str]]:
    selected, absent = {}, []
    for name in PROFILE_CONTRACTS if requested is None else requested:
        extensions = set(manifest["profiles"][name]["extensions"])
        matches = [target for target in targets if PurePosixPath(target).suffix in extensions]
        if not matches:
            absent.append(name)
            continue
        _require_qualified(manifest, name)
        selected[name] = matches
    if not selected:
        raise QualificationError("No tracked targets for the selected profiles")
    return selected, absent


def stage_profile(bundle: Path, destination: Path, rules: list[dict],
                  transforms: list[dict] | None = None) -> list[dict]:
    """Verify originals before applying the single approved temporary derivative."""
    selected_transform = any(rule["id"] == APPROVED_TRANSFORM["rule_id"] for rule in rules)
    if transforms is not None and transforms != [APPROVED_TRANSFORM]:
        raise QualificationError("Unqualified staging transformation")
    if selected_transform:
        _verify_transforms(transforms, rules)
    applied = []
    destination.mkdir(mode=0o700, parents=True)
    for rule in rules:
        content = shared.regular_file(bundle, rule["path"]).read_bytes()
        target = destination.joinpath(*PurePosixPath(rule["path"]).parts)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(content)
        _verify_record(destination, rule)
        if rule["id"] == APPROVED_TRANSFORM["rule_id"]:
            before = APPROVED_TRANSFORM["before"].encode("utf-8")
            after = APPROVED_TRANSFORM["after"].encode("utf-8")
            if content.count(before) != 1:
                raise QualificationError("Compatibility transformation requires exactly one original line")
            target.write_bytes(content.replace(before, after, 1))
            _verify_record(destination, {
                "path": rule["path"],
                "git_blob_sha1": APPROVED_TRANSFORM["derived_git_blob_sha1"],
                "sha256": APPROVED_TRANSFORM["derived_sha256"],
            })
            applied.append({key: APPROVED_TRANSFORM[key] for key in (
                "name", "rule_id", "original_git_blob_sha1", "original_sha256",
                "derived_git_blob_sha1", "derived_sha256",
            )})
    return applied


def profile_command(engine: Path, bundle: Path, config: Path, targets: list[str]) -> list[str]:
    command = shared.scan_command(engine, bundle, targets, config_directory=config)
    boundary = command.index("--")
    return command[:boundary] + [
        "--no-git-ignore", "--x-ignore-semgrepignore-files", "--jobs", "1",
    ] + command[boundary:]


def qualify_profile(data: dict, *, name: str, rules: list[dict], targets: list[str],
                    exit_code: int, engine_version: str) -> dict:
    try:
        receipt = shared.qualify_report(
            data, exit_code=exit_code, targets=targets,
            manifest={"rules": rules}, engine_version=engine_version,
        )
    except QualificationError as exc:
        raise QualificationError(f"Profile {name} failed receipt checks: {exc}") from exc
    return {
        "status": "completed", "rules_loaded": receipt["rules_loaded"],
        "declared_rule_language_counts": dict(sorted(Counter(
            language for rule in rules for language in rule["languages"]
        ).items())),
        "tracked_files": receipt["tracked_python_files"],
        "scanned_files": receipt["scanned_python_files"],
        "target_extension_counts": dict(sorted(Counter(
            PurePosixPath(target).suffix for target in targets
        ).items())),
        "advisory_findings": receipt["advisory_findings"], "analysis_errors": 0,
    }


def run_profiles(*, bundle: Path, manifest: dict, root: Path, selected: dict[str, list[str]],
                 engine: Path, engine_version: str, env: dict[str, str]) -> dict:
    if not selected:
        raise QualificationError("No profiles selected for execution")
    for name in selected:
        _require_qualified(manifest, name)
    receipts = {}
    with tempfile.TemporaryDirectory(prefix="qodana-profiles-") as temporary:
        workspace = Path(temporary)
        by_id = {rule["id"]: rule for rule in manifest["rules"]}
        for name, targets in selected.items():
            rules = [by_id[identifier] for identifier in manifest["profiles"][name]["rule_ids"]]
            directory = workspace / name
            config = directory / "rules"
            applied = stage_profile(bundle, config, rules, manifest["compatibility_transforms"])
            report_path, diagnostic_path = directory / "report.json", directory / "diagnostics.txt"
            with report_path.open("wb") as report, diagnostic_path.open("wb") as diagnostics:
                scan = subprocess.run(
                    profile_command(engine, bundle, config, targets), cwd=root, env=env,
                    stdout=report, stderr=diagnostics, timeout=600,
                )
            if report_path.stat().st_size > 64 * 1024 * 1024:
                raise QualificationError("Scanner report exceeds the bounded receipt budget")
            data = json.loads(report_path.read_text(encoding="utf-8"))
            receipts[name] = qualify_profile(
                data, name=name, rules=rules, targets=targets,
                exit_code=scan.returncode, engine_version=engine_version,
            )
            receipts[name]["compatibility_transforms"] = applied
    return receipts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--engine-version")
    parser.add_argument("--engine-sha256")
    parser.add_argument("--source", default=".")
    parser.add_argument("--profiles", default="auto", help="auto or comma-separated profile names")
    args = parser.parse_args(argv)
    try:
        manifest = verify_bundle(BUNDLE)
        requested = parse_selection(manifest, args.profiles)
        manifest_sha256 = hashlib.sha256((BUNDLE / MANIFEST).read_bytes()).hexdigest()
        if args.verify_only:
            print(json.dumps({
                "revision": shared.REVISION, "verified_rules": len(manifest["rules"]),
                "verified_licenses_and_notices": len(manifest["licenses"]),
                "manifest_sha256": manifest_sha256,
                "unqualified_profiles": [name for name, profile in manifest["profiles"].items()
                                         if not profile["qualified"]],
            }, sort_keys=True))
            return 0
        root = Path.cwd().resolve()
        extensions = tuple(sorted(set().union(*(spec[2] for spec in PROFILE_CONTRACTS.values()))))
        targets = shared.tracked_targets(root, args.source, extensions=extensions)
        selected, absent = select_profiles(manifest, targets, requested)
        if (args.engine is None or not args.engine.is_absolute() or args.engine.is_symlink()
                or not args.engine.is_file() or args.engine_version not in ("1.33.1", "2.0.0")
                or not re.fullmatch(r"[0-9a-f]{64}", args.engine_sha256 or "")):
            raise QualificationError("An absolute, digest-pinned qualified CLI and version are required")
        if hashlib.sha256(args.engine.read_bytes()).hexdigest() != args.engine_sha256:
            raise QualificationError("Engine digest does not match the caller's qualified pin")
        env = dict(os.environ, SEMGREP_SEND_METRICS="off", OPENGREP_SEND_METRICS="off",
                   OPENGREP_ENABLE_VERSION_CHECK="0", SEMGREP_ENABLE_VERSION_CHECK="0")
        for key in ("SEMGREP_APP_TOKEN", "OPENGREP_APP_TOKEN"):
            env.pop(key, None)
        version = subprocess.run(
            [str(args.engine), "--version"], env=env, check=True,
            capture_output=True, text=True, timeout=30,
        ).stdout.strip()
        if version != args.engine_version:
            raise QualificationError("Engine version differs from the caller's qualified pin")
        receipts = run_profiles(
            bundle=BUNDLE, manifest=manifest, root=root, selected=selected,
            engine=args.engine, engine_version=version, env=env,
        )
        print(json.dumps({
            "mode": "supplemental-advisory", "rules_revision": shared.REVISION,
            "engine_version": version, "engine_sha256": args.engine_sha256,
            "manifest_sha256": manifest_sha256, "bundled_rules": len(manifest["rules"]),
            "profiles": receipts, "not_applicable_no_targets": absent,
            "tracked_files": sum(item["tracked_files"] for item in receipts.values()),
            "scanned_files": sum(item["scanned_files"] for item in receipts.values()),
            "rules_loaded": sum(item["rules_loaded"] for item in receipts.values()),
            "advisory_findings": sum(item["advisory_findings"] for item in receipts.values()),
            "analysis_errors": 0, "historical_registry_parity": "unavailable",
            "semantic_detection_coverage": "not_established",
        }, sort_keys=True))
        return 0
    except QualificationError as exc:
        print(f"Qodana profiles incomplete: {exc}", file=sys.stderr)
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError):
        print("Qodana profiles incomplete: acquisition, execution or receipt failure", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
