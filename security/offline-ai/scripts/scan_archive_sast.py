"""Run strict OpenGrep and verify Workbench's reviewed local data flows."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryFile

WORKSPACE = Path("/work")
POLICY = Path(__file__).resolve().parents[1] / ".opengrep"
CALLER = b".github/workflows/offline-ai-security.yml"
CALLER_PIN = re.compile(
    rb"^(    uses: edithatogo/repository-standards/\.github/workflows/"
    rb"reusable-ai-sec-pipeline\.yml@)[0-9a-f]{40}$",
    re.MULTILINE,
)
COORDINATES = ("path", "rule_id", "start_line", "start_col", "end_line", "end_col")
LOCAL_FLOW_RULES = {"offline-python-raw-to-egress", "offline-ts-raw-to-egress"}
MAX_REPORT_BYTES = 16 * 1024 * 1024


class ScanError(ValueError):
    """An incomplete or inconsistent scan."""


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def checked_source(workspace):
    """Bind the clean Git tree with only the shared workflow SHA normalized."""
    git = ["git", "--no-replace-objects", "-C", str(workspace)]
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}

    def read(*args):
        return subprocess.check_output([*git, *args], env=environment,
                                       stderr=subprocess.DEVNULL, timeout=30)

    if read("status", "--porcelain=v1", "--untracked-files=all"):
        raise ScanError("source tree is dirty")
    records = read("ls-tree", "-r", "-z", "HEAD").split(b"\0")
    if not records[0]:
        raise ScanError("source tree is empty")
    caller, count = CALLER_PIN.subn(rb"\g<1><policy-pin>", (workspace / CALLER.decode()).read_bytes())
    if count != 1 or not any(record.partition(b"\t")[2] == CALLER for record in records):
        raise ScanError("caller pin is missing or ambiguous")
    tree = b"".join(
        record + b"\0" for record in records
        if record and record.partition(b"\t")[2] != CALLER
    )
    return sha256(tree + caller)


def target_digest(paths):
    if not isinstance(paths, list) or not paths or not all(isinstance(path, str) and path for path in paths):
        raise ScanError("no scan targets")
    if len(set(paths)) != len(paths):
        raise ScanError("duplicate scan targets")
    return sha256(json.dumps(sorted(paths), separators=(",", ":")).encode())


def identity(finding):
    start, end = finding["start"], finding["end"]
    return (finding["path"], finding["check_id"].rsplit(".", 1)[-1],
            start["line"], start["col"], end["line"], end["col"])


def review_identity(item):
    coordinate = tuple(item[key] for key in COORDINATES)
    path, rule, *position = coordinate
    if (not isinstance(path, str) or path.startswith("/") or ".." in path.split("/")
            or rule not in LOCAL_FLOW_RULES or any(type(value) is not int or value < 1 for value in position)):
        raise ScanError("invalid reviewed flow")
    return coordinate


def summarize(report, exit_code, receipt, source_sha, rule_sha):
    """Match reviewed locations only when source, rules and targets all agree."""
    findings = report["results"]
    paths = report["paths"]["scanned"]
    if report["errors"] != [] or not isinstance(findings, list) or exit_code != int(bool(findings)):
        raise ScanError("incomplete scanner result")
    scope = target_digest(paths)
    if (type(receipt["schema_version"]) is not int or receipt["schema_version"] != 1
            or not isinstance(receipt["reviewed"], list)):
        raise ScanError("invalid review receipt")
    reviewed = {review_identity(item) for item in receipt["reviewed"]}
    if len(reviewed) != len(receipt["reviewed"]):
        raise ScanError("duplicate reviewed flow")
    found = [identity(item) for item in findings]
    exact_scope = (receipt["source_sha256"], receipt["rules_sha256"], receipt["targets_sha256"]) == (
        source_sha, rule_sha, scope,
    )
    matched = reviewed.intersection(found) if exact_scope else set()
    if exact_scope and reviewed != matched:
        raise ScanError("reviewed flows were not reported")
    blocking = len(found) - len(matched)
    status = "clean"
    if not exact_scope:
        status = "scope_changed"
    elif blocking:
        status = "blocked"
    elif matched:
        status = "reviewed_local"
    return {
        "status": status,
        "files_scanned": len(paths),
        "detected": len(found),
        "reviewed_local": len(matched),
        "blocking": blocking,
        "review_matches_source_and_targets": exact_scope,
    }


def scan(workspace, policy):
    source = checked_source(workspace)
    rules = policy / "rules.yaml"
    rule_sha = sha256(rules.read_bytes())
    receipt = json.loads((policy / "archive-local-flows.json").read_bytes())
    with TemporaryFile() as output:
        result = subprocess.run(
            ["opengrep", "scan", "--strict", "--disable-nosem", "--taint-intrafile",
             "--timeout", "30", "--config", str(rules), "--error", "--exclude", ".git",
             "--json", "."],
            cwd=workspace, stdout=output, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            check=False, timeout=600,
        )
        if result.returncode not in (0, 1) or output.tell() > MAX_REPORT_BYTES:
            raise ScanError("scanner failed or exceeded its report limit")
        output.seek(0)
        report = json.load(output)
    if checked_source(workspace) != source:
        raise ScanError("source changed during scanning")
    return summarize(report, result.returncode, receipt, source, rule_sha)


if __name__ == "__main__":
    try:
        outcome = scan(WORKSPACE, POLICY)
    except ScanError as error:
        print(f"Security control failed: opengrep ({error})")
        raise SystemExit(2) from None
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("Security control failed: opengrep")
        raise SystemExit(2) from None
    print(json.dumps(outcome, sort_keys=True))
    raise SystemExit(0 if outcome["status"] in {"clean", "reviewed_local"} else 2)
