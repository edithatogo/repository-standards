#!/usr/bin/env python3
"""Run qualified local static profiles; acquisition and presentation are separate."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import subprocess
import sys
import tempfile
import time

# -I deliberately excludes the current directory. Load only this producer's code.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import security_opengrep
import security_opengrep_admissions as admissions
import security_reports as reports
import security_tooling as tooling

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "profiles/security-scanners.json"
PROFILES = {"workflow-security", "python-security", "python-style-preview"}
MAX_FILE = 8 * 1024 * 1024
MAX_REPORT = 16 * 1024 * 1024


class ScanError(ValueError):
    """Fixed public error; native diagnostics remain private and temporary."""


class SafeParser(argparse.ArgumentParser):
    def error(self, _message):
        raise ScanError("unavailable_input")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def regular(root: Path, name: str) -> Path:
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or str(path) != name or ".." in path.parts
            or "\\" in name or ":" in name or any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ScanError("unavailable_input")
    target = root.joinpath(*path.parts)
    if target.resolve(strict=True) != target.absolute() or not target.is_file():
        raise ScanError("unavailable_input")
    return target


def load_policy() -> dict:
    policy = reports.load_json(POLICY)
    if (not isinstance(policy, dict) or policy.get("schema_version") != 1
            or policy.get("execution") != "verified_local_inputs_only"
            or policy.get("tool_lock") != "tooling/security-scanners.lock.json"
            or set(policy.get("profiles", {})) != PROFILES
            or policy.get("limits") != {"jobs": 4, "timeout_seconds": 300,
                                        "target_count": 10000, "source_bytes": 268435456}):
        raise ScanError("unavailable_input")
    expected = {"workflow-security": ("workflows", ["zizmor", "ast-grep"]),
                "python-security": ("python", ["opengrep"]),
                "python-style-preview": ("python", ["ast-grep"])}
    for name, (scope, tools) in expected.items():
        profile = policy["profiles"][name]
        if (profile.get("inventory") != scope or profile.get("tools") != tools
                or set(profile.get("finding_policy", {})) != set(tools)
                or any(mode not in {"blocking", "advisory"} for mode in profile["finding_policy"].values())):
            raise ScanError("unavailable_input")
        for rule in profile.get("rules", {}).values():
            if digest(regular(ROOT, rule["path"]).read_bytes()) != rule["sha256"]:
                raise ScanError("unavailable_input")
    catalogue = policy.get("python_admissions")
    if (type(catalogue) is not dict or set(catalogue) != {"path", "sha256"}
            or catalogue["path"] != "profiles/opengrep-frozen-admissions.json"):
        raise ScanError("unavailable_input")
    catalogue_path = regular(ROOT, catalogue["path"])
    if catalogue_path.stat().st_size > admissions.MAX_BYTES:
        raise ScanError("unavailable_input")
    with catalogue_path.open("rb") as stream:
        catalogue_bytes = stream.read(admissions.MAX_BYTES + 1)
    if len(catalogue_bytes) > admissions.MAX_BYTES or digest(catalogue_bytes) != catalogue["sha256"]:
        raise ScanError("unavailable_input")
    return policy


def tracked_inventory(root: Path, kind: str, source: str = ".") -> dict:
    """Select regular tracked worktree bytes, without reading consumer configuration."""
    if kind not in {"python", "workflows"}:
        raise ScanError("unavailable_input")
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=root,
                                  text=True, timeout=30, stderr=subprocess.DEVNULL).strip()
    if Path(top) != root:
        raise ScanError("unavailable_input")
    source_path = PurePosixPath(source)
    if (not source or source.startswith("-") or source_path.is_absolute()
            or str(source_path) != source or ".." in source_path.parts
            or (kind == "workflows" and source != ".")):
        raise ScanError("unavailable_input")
    directory = root.joinpath(*source_path.parts)
    if directory.resolve(strict=True) != directory.absolute() or not directory.is_dir():
        raise ScanError("unavailable_input")
    listing = subprocess.run(["git", "ls-files", "--stage", "-z"], cwd=root,
                             capture_output=True, check=True, timeout=30).stdout
    if len(listing) > MAX_FILE:
        raise ScanError("unavailable_input")
    records, seen, total = [], set(), 0
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, raw = entry.split(b"\t", 1)
        mode, _oid, stage = metadata.decode("ascii").split()
        name = raw.decode("utf-8")
        if stage != "0" or name in seen:
            raise ScanError("unavailable_input")
        seen.add(name)
        if source != "." and not name.startswith(source + "/"):
            continue
        if kind == "python":
            selected = name.endswith((".py", ".pyi"))
        else:
            yaml = name.endswith((".yml", ".yaml"))
            selected = yaml and (
                name.startswith(".github/workflows/")
                or ("/.github/workflows/" in name and name.startswith("templates/"))
                or (name.startswith(".github/actions/") and PurePosixPath(name).name in {"action.yml", "action.yaml"})
                or name.startswith("managed-files/templates/")
            )
        if not selected:
            continue
        if mode not in {"100644", "100755"}:
            raise ScanError("unavailable_input")
        path = regular(root, name)
        if path.stat().st_size > MAX_FILE:
            raise ScanError("unavailable_input")
        content = path.read_bytes()
        total += len(content)
        records.append({"path": name, "sha256": digest(content), "bytes": len(content)})
        if total > 256 * 1024 * 1024 or len(records) > 10000:
            raise ScanError("unavailable_input")
    records.sort(key=lambda row: row["path"])
    encoded = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return {"targets": [row["path"] for row in records], "sha256": digest(encoded), "bytes": total}


def native_json(command: list[str], root: Path, timeout: int) -> tuple[object, str, int]:
    with tempfile.TemporaryDirectory(prefix="security-static-") as temporary:
        private = Path(temporary)
        if private.resolve().is_relative_to(root):
            raise ScanError("unavailable_input")
        env = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
               "TZ": "UTC", "TMPDIR": str(private), "XDG_CONFIG_HOME": str(private / "config"),
               "XDG_CACHE_HOME": str(private / "cache"), "NO_COLOR": "1"}
        output, diagnostic = private / "result.json", private / "diagnostic.txt"
        with output.open("wb") as stdout, diagnostic.open("wb") as stderr:
            result = security_opengrep.run_bounded(command, cwd=root, env=env, stdout=stdout,
                stderr=stderr, timeout=timeout, stdout_limit=MAX_REPORT, stderr_limit=4 * 1024 * 1024)
        if output.stat().st_size > MAX_REPORT or diagnostic.stat().st_size > 4 * 1024 * 1024:
            raise ScanError("invalid_report")
        return reports.load_json(output), diagnostic.read_text(encoding="utf-8"), result.returncode


def native_findings(name: str, data: object, targets: list[str], rule_id: str | None = None) -> tuple[list[dict], int]:
    if not isinstance(data, list):
        raise ScanError("invalid_report")
    findings, ignored = [], 0
    for item in data:
        if not isinstance(item, dict):
            raise ScanError("invalid_report")
        if name == "zizmor":
            if type(item.get("ignored")) is not bool:
                raise ScanError("invalid_report")
            if item["ignored"]:
                ignored += 1
                continue
            primary = [loc for loc in item["locations"] if loc["symbolic"]["kind"] == "Primary"]
            if len(primary) != 1:
                raise ScanError("invalid_report")
            location = primary[0]
            path = location["symbolic"]["key"]["Local"]["verbatim_path"]
            level = {"High": "error", "Medium": "warning", "Low": "note", "Informational": "note"}[item["determinations"]["severity"]]
            finding = {"rule_id": item["ident"], "severity": level, "path": path,
                       "line": location["concrete"]["location"]["start_point"]["row"] + 1}
        else:
            if item.get("ruleId") != rule_id:
                raise ScanError("invalid_report")
            finding = {"rule_id": item["ruleId"], "path": item["file"],
                       "severity": {"error": "error", "warning": "warning", "info": "note", "hint": "note"}[item["severity"]],
                       "line": item["range"]["start"]["line"] + 1}
        if finding["path"] not in targets:
            raise ScanError("invalid_report")
        findings.append(finding)
    return findings, ignored


def scan_profile(root: Path, profile_name: str, tool_dir: Path, *, source: str = ".", public_paths: bool = False,
                 enforce_admitted: bool = False, repository: str | None = None,
                 repository_id: int | None = None) -> list[dict]:
    root = root.absolute()
    if root.resolve(strict=True) != root:
        raise ScanError("unavailable_input")
    policy, lock = load_policy(), tooling.load_lock()
    profile = policy["profiles"][profile_name]
    if (type(enforce_admitted) is not bool
            or (enforce_admitted and profile_name != "python-security")
            or (not enforce_admitted and (repository is not None or repository_id is not None))):
        raise ScanError("unavailable_input")
    catalogue = policy["python_admissions"]
    admitted_consumer = None
    if enforce_admitted:
        pin = lock["tools"]["opengrep"]
        manifest = profile["rules"]["opengrep"]["sha256"]
        expected = {"engine": {"name": "opengrep", "version": pin["version"],
                               "sha256": pin["executable"]["sha256"]},
                    "rules": {"manifest_sha256": manifest,
                              "effective_sha256": security_opengrep.effective_rules_sha256(manifest)},
                    "producer_config_sha256": security_opengrep.review_configuration_sha256()}
        admitted_consumer = admissions.load_catalogue(
            regular(ROOT, catalogue["path"]), catalogue["sha256"], expected=expected,
            repository=repository, repository_id=repository_id, source=source)
    before = tracked_inventory(root, profile["inventory"], source)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, timeout=30).strip()
    configuration = {
        path: digest(regular(ROOT, path).read_bytes()) for path in (
            "profiles/security-scanners.json", "tooling/security-scanners.lock.json",
            "scripts/security_scanners.py", "scripts/security_tooling.py",
            "scripts/security_reports.py", "scripts/security_opengrep.py",
            "scripts/security_opengrep_review.py", "scripts/security_opengrep_admissions.py",
            "profiles/opengrep-frozen-admissions.json", "opengrep/scan_qodana.py")
    }
    source_identity = {"commit": commit, "inventory_sha256": before["sha256"],
                       "config_sha256": digest(json.dumps(configuration, sort_keys=True, separators=(",", ":")).encode())}
    results, deadline = [], time.monotonic() + policy["limits"]["timeout_seconds"]
    for name in profile["tools"]:
        pin = lock["tools"][name]
        rules = profile["rules"].get(name)
        tool = {"name": name, "version": pin["version"], "sha256": pin["executable"]["sha256"],
                "rules_sha256": rules["sha256"] if rules else pin["executable"]["sha256"]}
        if name == "opengrep":
            tool["rules_sha256"] = security_opengrep.effective_rules_sha256(rules["sha256"])
        selected = len(before["targets"])
        options = {"mode": profile["finding_policy"][name], "threshold": "warning", "public_paths": public_paths}
        if enforce_admitted:
            options.update(mode="blocking", admission={
                "kind": "producer_catalogue", "catalogue_sha256": catalogue["sha256"],
                "inactive_count": len(admitted_consumer["findings"])})
        if selected == 0:
            if enforce_admitted:
                context = admissions.ContextReader(root, security_opengrep.run_bounded, deadline)
                context.check_targets(before["targets"], source)
                context.recheck()
            results.append(reports.build_report(tool, source_identity, {"selected": 0, "scanned": 0, "skipped": 0},
                                                [], status="not_applicable", exit_code=None, **options))
            continue
        try:
            engine = tooling.verify_tool(name, tool_dir, lock)
            remaining = int(deadline - time.monotonic())
            if remaining < 1:
                raise ScanError("execution_failed")
            if name == "opengrep":
                data, receipt = security_opengrep.scan(root, engine, source, engine_sha256=tool["sha256"],
                    manifest_sha256=rules["sha256"], engine_version=pin["version"], timeout=remaining, jobs=4)
                if receipt["inventory_sha256"] != before["sha256"]:
                    raise ScanError("incomplete_coverage")
                findings = [{"rule_id": row["check_id"], "path": row["path"], "line": row["start"]["line"],
                             "severity": {"INFO": "note", "WARNING": "warning", "ERROR": "error"}[row["extra"]["severity"]]}
                            for row in data["results"]]
                if enforce_admitted:
                    counts, applied = admissions.match_admissions(
                        root, admitted_consumer, data, targets=before["targets"],
                        run_process=security_opengrep.run_bounded, deadline=deadline)
                    for finding, count in zip(findings, counts, strict=True):
                        finding["reviewed_not_applicable_count"] = count
                    options["admission"]["inactive_count"] = applied["inactive_admissions"]
                    if any(digest(regular(ROOT, path).read_bytes()) != identity
                           for path, identity in configuration.items()):
                        raise ScanError("unavailable_input")
                code, ignored = 0, 0
            else:
                if name == "zizmor":
                    command = [str(engine), "--offline", "--no-config", "--strict-collection", "--collect=all",
                               "--format=json-v1", "--no-exit-codes", "--no-progress", "--color=never", "--", *before["targets"]]
                else:
                    command = [str(engine), "scan", "--rule", str(regular(ROOT, rules["path"])),
                               "--custom-languages=ignore", "--json=compact", "--threads=4", "--inspect=entity",
                               "--no-ignore=hidden", "--no-ignore=dot", "--no-ignore=exclude",
                               "--no-ignore=global", "--no-ignore=parent", "--no-ignore=vcs",
                               "--", *before["targets"]]
                data, diagnostic, code = native_json(command, root, remaining)
                findings, ignored = native_findings(name, data, before["targets"], rules.get("rule_id") if rules else None)
                if (name == "zizmor" and code != 0) or (name == "ast-grep" and code not in (0, 1)):
                    raise ScanError("execution_failed")
                if name == "ast-grep":
                    counts = re.findall(r"^sg: summary\|file: scannedFileCount=(\d+),skippedFileCount=(\d+)$", diagnostic, re.M)
                    rule_counts = re.findall(r"^sg: summary\|rule: effectiveRuleCount=(\d+),skippedRuleCount=(\d+)$", diagnostic, re.M)
                    if counts != [(str(selected), "0")] or rule_counts != [("1", "0")]:
                        raise ScanError("incomplete_coverage")
            if tracked_inventory(root, profile["inventory"], source) != before:
                raise ScanError("incomplete_coverage")
            if time.monotonic() >= deadline:
                raise ScanError("execution_failed")
            result = reports.build_report(tool, source_identity, {"selected": selected, "scanned": selected, "skipped": 0},
                                          findings, exit_code=code, reviewed_count=ignored, **options)
        except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
            error_code = str(error) if isinstance(error, ScanError) and str(error) in reports.ERRORS else "execution_failed"
            if enforce_admitted:
                options["admission"]["inactive_count"] = len(admitted_consumer["findings"])
            result = reports.build_report(tool, source_identity, {"selected": selected, "scanned": 0, "skipped": selected},
                                          [], exit_code=2, status="error", error_code=error_code, **options)
        results.append(result)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(description=__doc__)
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", default=".")
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-paths", action="store_true", help="Only for independently classified public source coordinates")
    parser.add_argument("--enforce-admitted", action="store_true",
                        help="Explicitly enrolled Python policy from the received producer")
    parser.add_argument("--repository", help="Trusted consumer identity; never read from a declaration")
    parser.add_argument("--repository-id", type=int, help="Trusted numeric GitHub repository identity")
    started = time.monotonic()
    try:
        args = parser.parse_args(argv)
        output = args.output.absolute()
        if (output.resolve() != output or output.is_relative_to(args.root.resolve())
                or output.is_relative_to(ROOT)
                or any((output / name).exists() for name in ("reports.json", "results.sarif", "metrics.json"))):
            raise ScanError("unavailable_input")
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        result = scan_profile(args.root, args.profile, args.tools, source=args.source, public_paths=args.public_paths,
                              enforce_admitted=args.enforce_admitted, repository=args.repository,
                              repository_id=args.repository_id)
        reports.write_json(result, output / "reports.json", source_root=args.root)
        reports.write_json(reports.to_sarif(result), output / "results.sarif", source_root=args.root)
        reports.write_json({"profile": args.profile, "elapsed_seconds": round(time.monotonic() - started, 3),
                            "peak_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                            "rss_scope": "maximum single child; not aggregate job memory"},
                           output / "metrics.json", source_root=args.root)
        code = reports.gate_exit_code(result)
        print(json.dumps({"profile": args.profile, "reports": len(result), "gate_exit_code": code}, sort_keys=True))
        return code
    except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.SubprocessError):
        print('{"status":"error","error_code":"security_profile_incomplete"}')
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
