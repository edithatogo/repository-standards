"""Validate exact frozen-profile review evidence without suppressing findings.

This module consumes a native report already qualified by the producer. A
matching declaration is evidence of exact identities, not reviewer authority.
No source, finding, rule, severity, policy or alert state is changed.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import time


REVIEW_SCOPE = ["WARNING", "ERROR"]
MAX_DECLARATION_BYTES = 4 * 1024 * 1024
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_SOURCE_BYTES = 256 * 1024 * 1024
MAX_COUNT = 10000
SHA256 = re.compile(r"[0-9a-f]{64}")
GIT_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
REVIEW_URL = re.compile(
    r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/"
    r"(?:pull|issues)/[1-9][0-9]*#[A-Za-z0-9_.:/-]+"
)
DECLARATION_KEYS = {
    "schema_version", "engine", "rules", "producer_config_sha256",
    "source_path", "inventory_sha256", "files", "review_scope",
    "finding_inventory_sha256", "findings",
}


class ReviewError(ValueError):
    """Fixed diagnostic; declaration and native contents remain private."""


def require(condition: bool) -> None:
    if not condition:
        raise ReviewError("opengrep_review_incomplete")


def canonical(value: object) -> bytes:
    """Preserve the legacy complete-native-result serialization exactly."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def native_finding_sha256(finding: dict) -> str:
    require(type(finding) is dict)
    return hashlib.sha256(canonical(finding)).hexdigest()


def finding_inventory_sha256(findings: list[dict]) -> str:
    require(type(findings) is list and len(findings) <= MAX_COUNT)
    identities = sorted(native_finding_sha256(item) for item in findings)
    require(len(set(identities)) == len(identities))
    return hashlib.sha256(canonical(identities)).hexdigest()


def relative_path(value: object) -> str:
    require(isinstance(value, str) and 0 < len(value) <= 1024)
    path = PurePosixPath(value)
    require(not path.is_absolute() and str(path) == value and value != "."
            and ".." not in path.parts and "\\" not in value and ":" not in value
            and all(32 <= ord(char) != 127 and not 0xD800 <= ord(char) <= 0xDFFF
                    for char in value))
    return value


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value)
        value[key] = item
    return value


def _reject_constant(_value):
    raise ReviewError("opengrep_review_incomplete")


def validate_reviewed_findings(root: Path, declaration_path: str, *,
                               native_report: dict, expected: dict,
                               targets: list[str], run_process,
                               timeout: float) -> dict:
    """Match a stage-zero declaration to verified inputs; return safe counts.

    ``expected`` and ``targets`` come from the trusted producer, never from the
    declaration. ``run_process`` is the producer's bounded local process runner.
    WARNING/ERROR equality is mandatory. The all-severity inventory also binds
    INFO observations, without pretending those findings were dispositioned.
    """
    deadline = time.monotonic() + timeout

    def git(arguments: list[str], limit: int) -> bytes:
        remaining = deadline - time.monotonic()
        require(remaining > 0)
        result = run_process(
            ["git", "--no-pager", "--no-replace-objects", "--no-lazy-fetch",
             "-c", "core.fsmonitor=false", *arguments],
            cwd=root, timeout=min(remaining, 30), capture_output=True,
            stdout_limit=limit, stderr_limit=65536,
            env={"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8",
                 "LC_ALL": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
                 "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_LAZY_FETCH": "1",
                 "GIT_TERMINAL_PROMPT": "0"},
        )
        require(result.returncode == 0 and isinstance(result.stdout, bytes))
        return result.stdout

    root = Path(root).absolute()
    require(root.resolve(strict=True) == root and root.is_dir())
    require(git(["rev-parse", "--show-toplevel"], 8192).decode().strip() == str(root))
    declaration_path = relative_path(declaration_path)
    require(type(targets) is list and 0 < len(targets) <= MAX_COUNT)
    require(targets == sorted(set(relative_path(path) for path in targets)))
    require(declaration_path not in targets)
    wanted = set(targets) | {declaration_path}

    def index_entries() -> dict[str, tuple[str, str]]:
        entries = {}
        for entry in git(["ls-files", "--stage", "-z"], MAX_FILE_BYTES).split(b"\0"):
            if not entry:
                continue
            metadata, name = entry.split(b"\t", 1)
            path = name.decode("utf-8")
            if path not in wanted:
                continue
            mode, oid, stage = metadata.decode("ascii").split()
            require(path not in entries and stage == "0"
                    and mode in {"100644", "100755"} and GIT_OID.fullmatch(oid) is not None)
            entries[path] = (mode, oid)
        require(set(entries) == wanted)
        return entries

    indexed = index_entries()

    def tracked_bytes(name: str, limit: int) -> bytes:
        path = root.joinpath(*PurePosixPath(name).parts)
        require(path.resolve(strict=True) == path and path.is_file()
                and path.stat().st_size <= limit)
        with path.open("rb") as stream:
            content = stream.read(limit + 1)
        require(len(content) <= limit)
        oid = indexed[name][1]
        size = git(["cat-file", "-s", oid], 64).strip()
        require(size.isdigit() and int(size) == len(content))
        require(git(["cat-file", "blob", oid], limit) == content)
        return content

    declaration_bytes = tracked_bytes(declaration_path, MAX_DECLARATION_BYTES)
    document = json.loads(declaration_bytes.decode("utf-8"),
                          object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    require(type(document) is dict and set(document) == DECLARATION_KEYS)
    require(type(document["schema_version"]) is int and document["schema_version"] == 2)
    require(document["review_scope"] == REVIEW_SCOPE)
    require(set(expected) == {"engine", "rules", "producer_config_sha256", "source_path", "inventory_sha256"})
    for key, value in expected.items():
        require(document[key] == value)
    require(type(document["files"]) is list and len(document["files"]) == len(targets))
    records, total = [], 0
    for item in document["files"]:
        require(type(item) is dict and set(item) == {"path", "sha256"})
        path = relative_path(item["path"])
        require(path in targets and isinstance(item["sha256"], str)
                and SHA256.fullmatch(item["sha256"]) is not None)
        content = tracked_bytes(path, MAX_FILE_BYTES)
        total += len(content)
        require(total <= MAX_SOURCE_BYTES and hashlib.sha256(content).hexdigest() == item["sha256"])
        records.append({"path": path, "sha256": item["sha256"], "bytes": len(content)})
    require([item["path"] for item in records] == targets)
    inventory = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    require(hashlib.sha256(inventory).hexdigest() == expected["inventory_sha256"])
    require(native_report.get("version") == expected["engine"]["version"]
            and native_report.get("errors") == [] and native_report.get("skipped_rules") == [])
    paths = native_report.get("paths", {})
    require(type(paths) is dict and type(paths.get("scanned")) is list
            and all(isinstance(path, str) for path in paths["scanned"])
            and sorted(paths["scanned"]) == targets and paths.get("skipped") == [])
    findings = native_report.get("results")
    require(finding_inventory_sha256(findings) == document["finding_inventory_sha256"])
    observed = set()
    for finding in findings:
        path = relative_path(finding["path"])
        severity = finding["extra"]["severity"]
        require(path in targets and severity in {"INFO", "WARNING", "ERROR"})
        if severity in REVIEW_SCOPE:
            observed.add((path, native_finding_sha256(finding)))
    require(type(document["findings"]) is list and len(document["findings"]) <= MAX_COUNT)
    declared = set()
    for item in document["findings"]:
        require(type(item) is dict and set(item) == {"path", "finding_sha256", "reason", "review_url"})
        path = relative_path(item["path"])
        require(path in targets and isinstance(item["finding_sha256"], str)
                and SHA256.fullmatch(item["finding_sha256"]) is not None
                and isinstance(item["reason"], str) and 0 < len(item["reason"].strip()) <= 4096
                and isinstance(item["review_url"], str) and len(item["review_url"]) <= 2048
                and REVIEW_URL.fullmatch(item["review_url"]) is not None)
        key = (path, item["finding_sha256"])
        require(key not in declared)
        declared.add(key)
    require(declared == observed)
    require(index_entries() == indexed and tracked_bytes(declaration_path, MAX_DECLARATION_BYTES) == declaration_bytes)
    require(time.monotonic() < deadline)
    # Native fingerprints may include sensitive source values. Neither those
    # hashes nor declaration contents enter this printable receipt.
    return {"schema_version": 2, "status": "matched", "review_scope": list(REVIEW_SCOPE),
            "observed_findings": len(findings), "in_scope_findings": len(observed),
            "matched_declarations": len(declared), "undisposed_in_scope": 0,
            "undisposed_total": len(findings) - len(declared), "stale_declarations": 0,
            "review_scope_complete": True, "all_findings_reviewed": len(declared) == len(findings),
            "approval_verified": False, "gate_effect": "none"}
