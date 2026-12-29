#!/usr/bin/env python3
"""Exercise a candidate npm distribution with isolated, repeatable fixtures.

This does not publish packages or change the source repository.  npm lifecycle
scripts are disabled; all commands and assertions are retained in JSON evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--npm", required=True, type=Path)
    parser.add_argument("--node", default="node")
    parser.add_argument("--label", required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    npm = args.npm.resolve()
    node = Path(shutil.which(args.node) or args.node).resolve()
    fixture = Path(tempfile.mkdtemp(prefix="repository-standards-npm-check-")) / args.label
    fixture.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env.update({
        "PATH": str(node.parent) + os.pathsep + env.get("PATH", ""),
        "npm_config_cache": str(fixture / "cache"),
        "npm_config_audit": "false",
        "npm_config_fund": "false",
        "npm_config_update_notifier": "false",
        "npm_config_ignore_scripts": "true",
    })
    report = {
        "label": args.label,
        "node": str(node),
        "npm_cli": str(npm),
        "npm_cli_sha256": hashlib.sha256(npm.read_bytes()).hexdigest(),
        "passed": False,
        "checks": [],
        "commands": [],
        "limitations": ["Does not run the full npm upstream suite", "Does not publish to a real registry"],
    }
    report_path = args.report.resolve() if args.report else fixture / "results.json"

    def save() -> None:
        report_path.write_text(json.dumps(report, indent=2) + "\n")

    def run(argv: list[str], cwd: Path, expected: int = 0) -> subprocess.CompletedProcess[str]:
        start = time.monotonic()
        result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
        report["commands"].append({
            "argv": argv, "cwd": str(cwd), "returncode": result.returncode,
            "expected_returncode": expected, "seconds": round(time.monotonic() - start, 3),
            "stdout": result.stdout, "stderr": result.stderr,
        })
        save()
        if result.returncode != expected:
            raise AssertionError((argv, result.returncode, result.stderr))
        return result

    def cli(*argv: str, cwd: Path, expected: int = 0) -> subprocess.CompletedProcess[str]:
        return run([str(node), str(npm), *argv], cwd, expected)

    def check(name: str, condition: bool = True) -> None:
        if not condition:
            raise AssertionError(name)
        report["checks"].append(name)
        save()

    def manifest(directory: Path, value: dict) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "package.json").write_text(json.dumps(value, indent=2) + "\n")

    def packed(output: str) -> list[dict]:
        # npm 12 returns a name-keyed object; older npm emitted an array.
        value = json.loads(output)
        return list(value.values()) if isinstance(value, dict) else value

    report["node_version"] = run([str(node), "--version"], fixture).stdout.strip()
    check("version command preserves npm 12.2.3", cli("--version", cwd=fixture).stdout.strip() == "12.2.3")
    blank = fixture / "blank"
    blank.mkdir()
    disabled = cli("init", "--yes", "--ignore-scripts", cwd=blank, expected=1)
    check("package initialization fails explicitly before writing a manifest",
          "EINITDISABLED" in disabled.stderr and not list(blank.iterdir()))
    resolution = run([str(node), "-e", """
const resolve = require("node:module").createRequire(process.argv[1]).resolve;
const pkg = require(resolve("init-package-json/package.json"));
if (pkg.name !== "@repository-standards/ci-init" || pkg.private !== true) process.exit(1);
try { resolve("promzard"); process.exit(1) }
catch (error) { if (error.code !== "MODULE_NOT_FOUND") throw error }
console.log("restricted");
""", str(npm)], blank)
    check("CLI resolves the reviewed adapter without promzard", resolution.stdout.strip() == "restricted")
    archives = []
    for patch in (0, 1):
        directory = fixture / ("package-" + str(patch))
        manifest(directory, {
            "name": "rs-cli-fixture", "version": "1.0." + str(patch),
            "main": "index.js", "bin": {"rs-cli-fixture": "bin.js"},
            "files": ["index.js", "bin.js"], "license": "MIT",
        })
        (directory / "index.js").write_text("module.exports = " + str(patch + 1) + ";\n")
        (directory / "bin.js").write_text("#!/usr/bin/env node\nconsole.log('fixture-v" + str(patch + 1) + "')\n")
        (directory / "bin.js").chmod(0o755)
        result = packed(cli("pack", "--json", "--ignore-scripts", cwd=directory).stdout)[0]
        check("pack preserves executable mode for version " + str(patch),
              any(file["path"] == "bin.js" and file["mode"] & 0o111 for file in result["files"]))
        archives.append(directory / result["filename"])

    diff = cli("diff", "--diff=" + str(archives[0]), "--diff=" + str(archives[1]), cwd=fixture).stdout
    check("diff extracts both source and executable files", "index.js" in diff and "bin.js" in diff)

    app = fixture / "app"
    manifest(app, {"name": "rs-fixture-app", "version": "1.0.0", "private": True})
    cli("install", "--ignore-scripts", "--save-exact", str(archives[0]), cwd=app)
    check("install extracts a local package", run([str(node), "-p", "require('rs-cli-fixture')"], app).stdout.strip() == "1")
    check("exec resolves installed executable", cli("exec", "--offline", "--", "rs-cli-fixture", cwd=app).stdout.strip() == "fixture-v1")
    locked = (app / "package-lock.json").read_bytes()
    cli("ci", "--offline", "--ignore-scripts", cwd=app)
    check("ci recreates package without changing lock", (app / "package-lock.json").read_bytes() == locked)

    registry = fixture / "registry-app"
    manifest(registry, {"name": "rs-registry-fixture", "version": "1.0.0", "private": True})
    cli("install", "--ignore-scripts", "--save-exact", "semver@7.7.4", cwd=registry)
    cli("cache", "verify", cwd=registry)
    cli("ci", "--offline", "--ignore-scripts", cwd=registry)
    check("registry install and offline ci reuse validated cache",
          run([str(node), "-p", "require('semver/package.json').version"], registry).stdout.strip() == "7.7.4")

    # Lock integrity must still be enforced after dependency replacement.
    corrupt = fixture / "bad-integrity"
    shutil.copytree(registry, corrupt, ignore=shutil.ignore_patterns("node_modules"))
    lock = json.loads((corrupt / "package-lock.json").read_text())
    lock["packages"]["node_modules/semver"]["integrity"] = "sha512-" + "A" * 86 + "=="
    (corrupt / "package-lock.json").write_text(json.dumps(lock, indent=2) + "\n")
    rejected_lock = (corrupt / "package-lock.json").read_bytes()
    rejected_manifest = (corrupt / "package.json").read_bytes()
    rejected = cli("ci", "--ignore-scripts", "--fetch-retries=0", cwd=corrupt, expected=1)
    check("ci rejects incorrect tarball integrity", "EINTEGRITY" in rejected.stderr)
    # Extraction streams before the final digest is known. Rejection must not
    # be confused with atomic filesystem rollback; never execute this tree.
    completion_lock = corrupt / "node_modules/.package-lock.json"
    report["failed_install_observation"] = {
        "package_manifest_leftover": (corrupt / "node_modules/semver/package.json").exists(),
        "completion_lock_present": completion_lock.exists(),
        "interpretation": "Rejected installation; any residual files are untrusted and never executed or reused.",
    }
    save()
    check("failed integrity preserves project inputs",
          (corrupt / "package-lock.json").read_bytes() == rejected_lock
          and (corrupt / "package.json").read_bytes() == rejected_manifest)
    check("failed integrity creates no successful installation lock", not completion_lock.exists())

    workspace = fixture / "workspaces"
    manifest(workspace, {"name": "rs-workspaces", "version": "1.0.0", "private": True, "workspaces": ["packages/*"]})
    alpha = workspace / "packages/alpha"
    manifest(alpha, {"name": "rs-workspace-alpha", "version": "1.0.0", "main": "index.js"})
    (alpha / "index.js").write_text("module.exports = 'alpha';\n")
    cli("install", "--ignore-scripts", cwd=workspace)
    cli("ci", "--offline", "--ignore-scripts", cwd=workspace)
    check("ci maintains workspace package links", run([str(node), "-p", "require('rs-workspace-alpha')"], workspace).stdout.strip() == "alpha")
    packed_workspace = packed(cli("pack", "--workspace=rs-workspace-alpha", "--json", "--ignore-scripts", cwd=workspace).stdout)
    check("pack selects workspace", packed_workspace[0]["name"] == "rs-workspace-alpha")

    prefix = fixture / "global-prefix"
    cli("install", "--global", "--prefix", str(prefix), "--ignore-scripts", str(archives[0]), cwd=fixture)
    check("global install creates runnable executable", run([str(prefix / "bin/rs-cli-fixture")], fixture).stdout.strip() == "fixture-v1")
    report["passed"] = True
    save()
    print(json.dumps({"passed": True, "node": report["node_version"], "checks": report["checks"], "report": str(report_path)}, indent=2))


if __name__ == "__main__":
    main()
