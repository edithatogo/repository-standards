"""Apply received, exact-context OpenGrep decisions without hiding observations.

The caller supplies a producer-owned, checksum-bound catalogue. Consumer files
and review URLs cannot grant authority. Whole-source v2 qualification remains
separate from this applicability check for previously received decisions.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

import security_opengrep_review as review


MAX_BYTES = 4 * 1024 * 1024
MAX_ENTRIES = 10000
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
ENTRY_KEYS = {"path", "finding_sha256", "rule_id", "severity", "source_sha256",
              "prerequisites", "inventory_prerequisites", "reason", "review_url"}
RULE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,255}")


class AdmissionError(ValueError):
    """Fixed diagnostic; catalogue and finding content remain private."""


def require(condition: bool) -> None:
    if not condition:
        raise AdmissionError("opengrep_admission_incomplete")


def sha256(value: object) -> str:
    require(isinstance(value, str) and review.SHA256.fullmatch(value) is not None)
    return value


def review_url(value: object) -> str:
    require(isinstance(value, str) and len(value) <= 2048
            and review.REVIEW_URL.fullmatch(value) is not None)
    return value


def scope_path(value: object) -> str:
    return "." if value == "." else review.relative_path(value)


def load_catalogue(path: Path, expected_sha256: str, *, expected: dict,
                   repository: str, repository_id: int, source: str) -> dict:
    """Validate a received producer catalogue; select one explicit enrollment."""
    sha256(expected_sha256)
    require(isinstance(repository, str) and REPOSITORY.fullmatch(repository) is not None
            and type(repository_id) is int and 0 < repository_id < 2**63)
    source = scope_path(source)
    path = path.absolute()
    require(path.resolve(strict=True) == path and path.is_file()
            and path.stat().st_nlink == 1 and path.stat().st_size <= MAX_BYTES)
    with path.open("rb") as stream:
        content = stream.read(MAX_BYTES + 1)
    require(len(content) <= MAX_BYTES and hashlib.sha256(content).hexdigest() == expected_sha256)
    document = json.loads(content.decode("utf-8"), object_pairs_hook=review._unique_object,
                          parse_constant=review._reject_constant)
    require(type(document) is dict and set(document) == {"schema_version", "qualification", "consumers"}
            and type(document["schema_version"]) is int and document["schema_version"] == 1)
    require(set(expected) == {"engine", "rules", "producer_config_sha256"}
            and document["qualification"] == expected)
    require(type(document["consumers"]) is list and len(document["consumers"]) <= 100)
    selected, identities, total = None, set(), 0
    for consumer in document["consumers"]:
        require(type(consumer) is dict and set(consumer) == {
            "repository", "repository_id", "source_path", "review_source", "findings"})
        name, number = consumer["repository"], consumer["repository_id"]
        require(isinstance(name, str) and REPOSITORY.fullmatch(name) is not None
                and type(number) is int and 0 < number < 2**63)
        scope = scope_path(consumer["source_path"])
        identity = (name, number, scope)
        require(identity not in identities)
        identities.add(identity)
        observation = consumer["review_source"]
        require(type(observation) is dict and set(observation) == {
            "commit", "inventory_sha256", "native_findings", "in_scope_findings", "review_url"})
        require(isinstance(observation["commit"], str)
                and review.GIT_OID.fullmatch(observation["commit"]) is not None)
        sha256(observation["inventory_sha256"])
        review_url(observation["review_url"])
        require(type(observation["native_findings"]) is int
                and type(observation["in_scope_findings"]) is int
                and 0 <= observation["in_scope_findings"] <= observation["native_findings"] <= MAX_ENTRIES)
        entries = consumer["findings"]
        require(type(entries) is list and len(entries) == observation["in_scope_findings"])
        total += len(entries)
        require(total <= MAX_ENTRIES)
        keys, hashes = [], set()
        for entry in entries:
            require(type(entry) is dict and set(entry) == ENTRY_KEYS)
            name = review.relative_path(entry["path"])
            require(name.endswith((".py", ".pyi")) and (scope == "." or name.startswith(scope + "/")))
            fingerprint = sha256(entry["finding_sha256"])
            sha256(entry["source_sha256"])
            require(fingerprint not in hashes)
            hashes.add(fingerprint)
            require(isinstance(entry["rule_id"], str) and RULE_ID.fullmatch(entry["rule_id"]) is not None
                    and entry["severity"] in {"WARNING", "ERROR"}
                    and isinstance(entry["reason"], str) and 0 < len(entry["reason"].strip()) <= 4096)
            review_url(entry["review_url"])
            require(type(entry["prerequisites"]) is list and len(entry["prerequisites"]) <= MAX_ENTRIES)
            paths = []
            for prerequisite in entry["prerequisites"]:
                require(type(prerequisite) is dict and set(prerequisite) == {"path", "sha256"})
                paths.append(review.relative_path(prerequisite["path"]))
                sha256(prerequisite["sha256"])
            require(paths == sorted(set(paths)) and name not in paths)
            inventories, inventory_keys = entry["inventory_prerequisites"], []
            require(type(inventories) is list and len(inventories) <= 20)
            for inventory in inventories:
                require(type(inventory) is dict and set(inventory) == {"scope", "kind", "sha256"}
                        and inventory["kind"] in {"python", "all"})
                inventory_keys.append((scope_path(inventory["scope"]), inventory["kind"]))
                sha256(inventory["sha256"])
            require(inventory_keys == sorted(set(inventory_keys)))
            keys.append((name, fingerprint))
        require(keys == sorted(keys))
        if identity == (repository, repository_id, source):
            selected = consumer
    require(selected is not None)
    return selected


class ContextReader:
    """Bounded, literal stage-zero reads for the admitted rationale context."""

    def __init__(self, root: Path, run_process, deadline: float):
        self.root = root.absolute()
        self.run_process = run_process
        self.deadline = deadline
        self.reads: dict[str, tuple[str, int]] = {}
        self.inventories: dict[tuple[str, str], str] = {}
        self.total = 0
        require(self.root.resolve(strict=True) == self.root and self.root.is_dir())
        require(self.git(["rev-parse", "--show-toplevel"], 8192).decode().strip() == str(self.root))
        self.indexed = self.index_entries()

    def git(self, arguments: list[str], limit: int) -> bytes:
        remaining = self.deadline - time.monotonic()
        require(remaining > 0)
        result = self.run_process(
            ["git", "--no-pager", "--no-replace-objects", "--no-lazy-fetch",
             "-c", "core.fsmonitor=false", *arguments], cwd=self.root,
            timeout=min(remaining, 30), capture_output=True,
            stdout_limit=limit, stderr_limit=65536,
            env={"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8",
                 "LC_ALL": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
                 "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_LAZY_FETCH": "1",
                 "GIT_TERMINAL_PROMPT": "0"})
        require(result.returncode == 0 and isinstance(result.stdout, bytes))
        return result.stdout

    def index_entries(self) -> dict[str, tuple[str, str]]:
        entries = {}
        for entry in self.git(["ls-files", "--stage", "-z"], review.MAX_FILE_BYTES).split(b"\0"):
            if not entry:
                continue
            metadata, raw = entry.split(b"\t", 1)
            name = review.relative_path(raw.decode("utf-8"))
            mode, oid, stage = metadata.decode("ascii").split()
            require(name not in entries and stage == "0" and review.GIT_OID.fullmatch(oid) is not None)
            entries[name] = (mode, oid)
        return entries

    def _read(self, name: str) -> tuple[str, int]:
        require(name in self.indexed and self.indexed[name][0] in {"100644", "100755"})
        path = self.root / review.relative_path(name)
        require(path.resolve(strict=True) == path and stat.S_ISREG(path.stat().st_mode)
                and path.stat().st_size <= review.MAX_FILE_BYTES)
        with path.open("rb") as stream:
            content = stream.read(review.MAX_FILE_BYTES + 1)
        require(len(content) <= review.MAX_FILE_BYTES)
        oid = self.indexed[name][1]
        size = self.git(["cat-file", "-s", oid], 64).strip()
        require(size.isdigit() and int(size) == len(content))
        require(self.git(["cat-file", "blob", oid], review.MAX_FILE_BYTES) == content)
        return hashlib.sha256(content).hexdigest(), len(content)

    def file_digest(self, name: str) -> str:
        require(time.monotonic() < self.deadline)
        if name not in self.reads:
            value = self._read(name)
            self.total += value[1]
            require(self.total <= review.MAX_SOURCE_BYTES and len(self.reads) < MAX_ENTRIES)
            self.reads[name] = value
        return self.reads[name][0]

    def check_targets(self, targets: list[str], scope: str) -> None:
        """Bind native coverage to this reader's literal stage-zero inventory."""
        require(time.monotonic() < self.deadline)
        scope = scope_path(scope)
        directory = self.root if scope == "." else self.root / scope
        require(directory.resolve(strict=True) == directory and directory.is_dir())
        expected = sorted(name for name in self.indexed
                          if name.endswith((".py", ".pyi"))
                          and (scope == "." or name.startswith(scope + "/")))
        require(targets == expected and len(expected) <= MAX_ENTRIES)
        for name in expected:
            self.file_digest(name)

    def inventory_digest(self, scope: str, kind: str) -> str:
        require(time.monotonic() < self.deadline)
        scope = scope_path(scope)
        require(kind in {"python", "all"})
        directory = self.root if scope == "." else self.root / scope
        require(directory.resolve(strict=True) == directory and directory.is_dir())
        key = (scope, kind)
        if key in self.inventories:
            return self.inventories[key]
        names = sorted(name for name in self.indexed
                       if (scope == "." or name.startswith(scope + "/"))
                       and (kind == "all" or name.endswith((".py", ".pyi"))))
        require(len(names) <= MAX_ENTRIES)
        records = [{"path": name, "sha256": self.file_digest(name)} for name in names]
        self.inventories[key] = hashlib.sha256(review.canonical(records)).hexdigest()
        require(time.monotonic() < self.deadline)
        return self.inventories[key]

    def recheck(self) -> None:
        current = self.index_entries()
        # A newly tracked prerequisite changes an inventory even if old files
        # are unchanged. Preserve the complete index observation for this step.
        require(current == self.indexed)
        for name, value in self.reads.items():
            require(self._read(name) == value)
        require(time.monotonic() < self.deadline)


def match_admissions(root: Path, consumer: dict, native_report: dict, *,
                     targets: list[str], run_process, deadline: float) -> tuple[list[int], dict]:
    """Return per-observation applicable counts after a complete native scan.

    The caller already qualified engine/rules/coverage. No result is removed;
    new/changed findings receive zero admitted occurrences. Fixed observations
    leave their received catalogue history inactive rather than blocking fixes.
    """
    findings = native_report.get("results")
    require(type(findings) is list and len(findings) <= MAX_ENTRIES)
    review.finding_inventory_sha256(findings)
    require(targets == sorted(set(targets)) and len(targets) <= MAX_ENTRIES)
    target_set = set(targets)
    indexed = {(entry["path"], entry["finding_sha256"]): entry for entry in consumer["findings"]}
    reader = ContextReader(root, run_process, deadline)
    reader.check_targets(targets, consumer["source_path"])
    counts = []
    for finding in findings:
        require(time.monotonic() < deadline)
        path = review.relative_path(finding["path"])
        severity = finding["extra"]["severity"]
        require(path in target_set and severity in {"INFO", "WARNING", "ERROR"})
        entry = indexed.get((path, review.native_finding_sha256(finding)))
        applicable = False
        if entry is not None:
            require(entry["rule_id"] == finding["check_id"] and entry["severity"] == severity)
            applicable = reader.file_digest(path) == entry["source_sha256"]
            if applicable:
                for prerequisite in entry["prerequisites"]:
                    applicable = (reader.file_digest(prerequisite["path"]) == prerequisite["sha256"]) and applicable
                for inventory in entry["inventory_prerequisites"]:
                    applicable = (reader.inventory_digest(inventory["scope"], inventory["kind"])
                                  == inventory["sha256"]) and applicable
        counts.append(int(applicable))
    reader.recheck()
    admitted = sum(counts)
    return counts, {"applied_admissions": admitted,
                    "inactive_admissions": len(consumer["findings"]) - admitted}
