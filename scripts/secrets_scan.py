"""Run the shared Gitleaks baseline without exposing matches or scanner logs.

Only the pinned tooling repository supplies scanner configuration. Repository
allowlists and inline suppression comments do not weaken this independent gate.
Reports exist only inside a private temporary directory and are removed on exit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import tomllib
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

TIMEOUT_SECONDS = 600
MAX_REPORT_BYTES = 64 * 1024 * 1024
MAX_SUMMARY_FINDINGS = 100
REVISION = re.compile(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})\Z")
RULE_ID = re.compile(r"[a-zA-Z0-9_-]{1,120}\Z")
TRUSTED_CONFIG = Path(__file__).resolve().parents[1] / "privacy" / "gitleaks.toml"
TRUSTED_REVIEWED_FINDINGS = (
    Path(__file__).resolve().parents[1] / "privacy" / "reviewed-findings.json"
)
TRUSTED_MERGE_COPIES = (
    Path(__file__).resolve().parents[1] / "privacy" / "reviewed-merge-copies.json"
)
MAX_REVIEW_REGISTRY_BYTES = 768 * 1024
MAX_MERGE_COPY_REGISTRY_BYTES = 560 * 1024
MAX_MERGE_SOURCE_BYTES = 1024 * 1024
PRIVATE_MATCH_PROCESSING = os.name == "posix"
OFFLINE_CONSUMER_MOUNT = Path("/work")
FindingIdentity = tuple[str, str, str, int, str]
MergeCopy = tuple[FindingIdentity, str, str, str, int]


class ScanError(Exception):
    """A fixed diagnostic code safe to include in public output."""


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ScanError("invalid_arguments")


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScanError("invalid_reviewed_findings")
        result[key] = value
    return result


def load_reviewed_findings() -> set[FindingIdentity]:
    """Read only the pinned tooling registry, afresh for every scan."""
    try:
        if TRUSTED_REVIEWED_FINDINGS.is_symlink():
            raise ScanError("invalid_reviewed_findings")
        with TRUSTED_REVIEWED_FINDINGS.open("rb") as source:
            raw = source.read(MAX_REVIEW_REGISTRY_BYTES + 1)
        if len(raw) > MAX_REVIEW_REGISTRY_BYTES:
            raise ScanError("invalid_reviewed_findings")
        registry = json.loads(raw, object_pairs_hook=unique_object)
    except OSError as error:
        raise ScanError("reviewed_findings_unavailable") from error
    except (ValueError, UnicodeError) as error:
        raise ScanError("invalid_reviewed_findings") from error
    if (
        not isinstance(registry, dict)
        or set(registry) != {"schema_version", "findings"}
        or type(registry["schema_version"]) is not int
        or registry["schema_version"] != 1
        or not isinstance(registry["findings"], list)
    ):
        raise ScanError("invalid_reviewed_findings")
    reviewed: set[FindingIdentity] = set()
    for entry in registry["findings"]:
        if not isinstance(entry, dict) or set(entry) != {
            "commit",
            "path",
            "rule_id",
            "line",
            "value_sha256",
            "reason",
            "evidence_urls",
        }:
            raise ScanError("invalid_reviewed_findings")
        commit, path, rule, line, digest = (
            entry["commit"],
            entry["path"],
            entry["rule_id"],
            entry["line"],
            entry["value_sha256"],
        )
        reason, urls = entry["reason"], entry["evidence_urls"]
        if (
            not isinstance(commit, str)
            or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit)
            or set(commit) == {"0"}
            or not isinstance(path, str)
            or not path
            or len(path) > 1024
            or str(PurePosixPath(path)) != path
            or PurePosixPath(path).is_absolute()
            or ".." in PurePosixPath(path).parts
            or any(ord(character) < 32 or character in "\\*?[]" for character in path)
            or re.match(r"^[a-zA-Z]:", path)
            or not isinstance(rule, str)
            or not RULE_ID.fullmatch(rule)
            or type(line) is not int
            or line < 1
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not isinstance(reason, str)
            or not 20 <= len(reason.strip()) <= 2048
            or not isinstance(urls, list)
            or not 1 <= len(urls) <= 8
            or any(
                not isinstance(url, str)
                or len(url) > 1024
                or not url.startswith(
                    ("https://github.com/", "https://api.github.com/")
                )
                or any(ord(character) < 32 for character in url)
                for url in urls
            )
        ):
            raise ScanError("invalid_reviewed_findings")
        identity = (commit, path, rule, line, digest)
        if identity in reviewed:
            raise ScanError("invalid_reviewed_findings")
        reviewed.add(identity)
    return reviewed


def finding_identity(finding: Any) -> FindingIdentity | None:
    """Keep the scanner's exact coordinates; matched bytes remain private."""
    if not isinstance(finding, dict):
        return None
    commit, path, rule, line, value = (
        finding.get("Commit"),
        finding.get("File"),
        finding.get("RuleID"),
        finding.get("StartLine"),
        finding.get("Secret"),
    )
    if (
        not all(isinstance(item, str) and item for item in (commit, path, rule, value))
        or type(line) is not int
        or line < 1
    ):
        return None
    try:
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    except UnicodeError:
        return None
    return (commit, path, rule, line, digest)


def is_reviewed_nonsecret(
    finding: Any, reviewed: set[FindingIdentity], *, enabled: bool
) -> bool:
    """Match raw scanner fields exactly; never normalize a finding into admission."""
    return enabled and finding_identity(finding) in reviewed


def load_reviewed_merge_copies(reviewed: set[FindingIdentity]) -> set[MergeCopy]:
    """Load explicit, whole-file merge provenance from the pinned producer only."""
    try:
        if TRUSTED_MERGE_COPIES.is_symlink():
            raise ScanError("invalid_reviewed_merge_copies")
        with TRUSTED_MERGE_COPIES.open("rb") as source:
            raw = source.read(MAX_MERGE_COPY_REGISTRY_BYTES + 1)
        if len(raw) > MAX_MERGE_COPY_REGISTRY_BYTES:
            raise ScanError("invalid_reviewed_merge_copies")
        registry = json.loads(raw, object_pairs_hook=unique_object)
    except OSError as error:
        raise ScanError("reviewed_merge_copies_unavailable") from error
    except (ValueError, UnicodeError) as error:
        raise ScanError("invalid_reviewed_merge_copies") from error
    if (not isinstance(registry, dict)
            or set(registry) != {"schema_version", "copies"}
            or type(registry["schema_version"]) is not int
            or registry["schema_version"] != 1
            or not isinstance(registry["copies"], list)):
        raise ScanError("invalid_reviewed_merge_copies")
    copies: set[MergeCopy] = set()
    origin_fields = ("commit", "path", "rule_id", "line", "value_sha256")
    for entry in registry["copies"]:
        if (not isinstance(entry, dict)
                or set(entry) != {"origin", "source_commit", "source_blob", "source_sha256",
                                  "source_line", "reason", "evidence_urls"}
                or not isinstance(entry["origin"], dict)
                or set(entry["origin"]) != set(origin_fields)):
            raise ScanError("invalid_reviewed_merge_copies")
        origin = tuple(entry["origin"][key] for key in origin_fields)
        source, blob, digest, line = (entry["source_commit"], entry["source_blob"],
                                      entry["source_sha256"], entry["source_line"])
        reason, urls = entry["reason"], entry["evidence_urls"]
        if (any(not isinstance(origin[index], str) for index in (0, 1, 2, 4))
                or type(origin[3]) is not int or origin not in reviewed
                or not all(isinstance(value, str) and re.fullmatch(
                    r"[0-9a-f]{40}|[0-9a-f]{64}", value) and set(value) != {"0"}
                    for value in (source, blob))
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                or type(line) is not int or line < 1
                or not isinstance(reason, str) or not 20 <= len(reason.strip()) <= 2048
                or not isinstance(urls, list) or not 1 <= len(urls) <= 8
                or any(not isinstance(url, str) or len(url) > 1024
                       or not url.startswith(("https://github.com/", "https://api.github.com/"))
                       or any(ord(char) < 32 for char in url) for url in urls)):
            raise ScanError("invalid_reviewed_merge_copies")
        copy = (origin, source, blob, digest, line)
        if copy in copies:
            raise ScanError("invalid_reviewed_merge_copies")
        copies.add(copy)
    return copies


def is_reviewed_merge_copy(
    finding: Any, copies: set[MergeCopy], root: Path, *, enabled: bool,
    offline_container: bool = False,
) -> bool:
    """Prove an unchanged reviewed blob in an actual descendant merge."""
    identity = finding_identity(finding) if enabled else None
    if identity is None:
        return False
    commit, path, rule, line, value_digest = identity
    candidates = [copy for copy in copies
                  if (copy[0][1], copy[0][2], copy[4], copy[0][4])
                  == (path, rule, line, value_digest)]
    if not candidates or not REVISION.fullmatch(commit):
        return False
    end, match = finding.get("EndLine"), finding.get("Match")
    if (type(end) is not int or end < line or not isinstance(match, str)
            or not match or finding["Secret"] not in match):
        return False
    options = {"offline_container": offline_container}
    try:
        if git_output(root, "rev-parse", "--is-shallow-repository", **options) != "false":
            return False
        parents = git_output(root, "show", "-s", "--format=%P", commit, **options).split()
        if len(parents) != 2 or any(not REVISION.fullmatch(parent) for parent in parents):
            return False
        for origin, source, blob, digest, _ in candidates:
            if source == commit:
                continue
            try:
                git_output(root, "merge-base", "--is-ancestor", origin[0], source, **options)
                git_output(root, "merge-base", "--is-ancestor", source, commit, **options)
                expected = f"100644 blob {blob}\t{path}\x00"
                if any(git_output(root, "ls-tree", "-z", ref, "--", path, **options)
                       != expected for ref in (source, commit)):
                    continue
                size = git_output(root, "cat-file", "-s", blob, **options)
                if not size.isascii() or not size.isdecimal() or not 0 < int(size) <= MAX_MERGE_SOURCE_BYTES:
                    continue
                raw = git_bytes(root, "cat-file", "blob", blob, **options)
                if len(raw) != int(size) or hashlib.sha256(raw).hexdigest() != digest:
                    continue
                lines = raw.decode("utf-8").splitlines(keepends=True)
                if end > len(lines):
                    continue
                region = "".join(lines[line - 1:end])
                offset = region.find(match)
                if offset >= 0 and "\n" not in region[:offset] and match.count("\n") == end - line:
                    return True
            except (ScanError, UnicodeError):
                continue
    except ScanError:
        return False
    return False



def is_reviewed_synthetic_merge_finding(
    finding: Any,
    reviewed: set[FindingIdentity],
    root: Path,
    *,
    enabled: bool,
    offline_container: bool = False,
) -> bool:
    """Admit exact reviewed findings duplicated only on a synthetic PR merge commit."""
    identity = finding_identity(finding) if enabled else None
    if identity is None:
        return False
    commit, path, rule, line, value_digest = identity
    candidates = [
        entry
        for entry in reviewed
        if entry[0] != commit
        and (entry[1], entry[2], entry[3], entry[4]) == (path, rule, line, value_digest)
    ]
    if not candidates or not REVISION.fullmatch(commit):
        return False
    end, match = finding.get("EndLine"), finding.get("Match")
    if (
        type(end) is not int
        or end < line
        or not isinstance(match, str)
        or not match
        or finding["Secret"] not in match
    ):
        return False
    try:
        if git_output(
            root, "rev-parse", "--is-shallow-repository", offline_container=offline_container
        ) != "false":
            return False
        parents = git_output(
            root, "show", "-s", "--format=%P", commit, offline_container=offline_container
        ).split()
        if len(parents) != 2 or any(not REVISION.fullmatch(parent) for parent in parents):
            return False
        message = git_output(
            root, "show", "-s", "--format=%B", commit, offline_container=offline_container
        ).strip()
        if message != f"Merge {parents[1]} into {parents[0]}":
            return False
        tree_entry = git_output(
            root, "ls-tree", "-z", commit, "--", path, offline_container=offline_container
        )
        if not tree_entry.startswith("100644 blob ") or not tree_entry.endswith(f"\t{path}\x00"):
            return False
        blob = tree_entry.removeprefix("100644 blob ").removesuffix(f"\t{path}\x00")
        if not REVISION.fullmatch(blob):
            return False
        expected = f"100644 blob {blob}\t{path}\x00"
        size = git_output(
            root, "cat-file", "-s", blob, offline_container=offline_container
        )
        if not size.isascii() or not size.isdecimal() or not 0 < int(size) <= MAX_MERGE_SOURCE_BYTES:
            return False
        raw = git_bytes(
            root, "cat-file", "blob", blob, offline_container=offline_container
        )
        if len(raw) != int(size):
            return False
        lines = raw.decode("utf-8").splitlines(keepends=True)
        if end > len(lines):
            return False
        region = "".join(lines[line - 1:end])
        offset = region.find(match)
        if offset < 0 or "\n" in region[:offset] or match.count("\n") != end - line:
            return False
        # privacy/reviewed-findings.json pins (commit, path, rule_id, line,
        # value_sha256) rather than a separate blob-level source_sha256.
        # Full-file identity between the synthetic merge commit and the
        # reviewed origin_commit is guaranteed by Git's content-addressed
        # tree entry (`100644 blob <oid>\t<path>\0`): any change to the file
        # bytes produces a different OID and fails the ls-tree equality check
        # below, while the raw read above confirms the exact match still lies
        # at line..end in a bounded UTF-8 regular file.
        for origin_commit, _, _, _, _ in candidates:
            try:
                git_output(
                    root, "merge-base", "--is-ancestor", origin_commit, commit,
                    offline_container=offline_container,
                )
                if git_output(
                    root, "ls-tree", "-z", origin_commit, "--", path,
                    offline_container=offline_container,
                ) == expected:
                    return True
            except ScanError:
                continue
    except (ScanError, UnicodeError):
        return False
    return False

def clean_environment(
    *,
    offline_container: bool = False,
    private_view: Path | None = None,
) -> dict[str, str]:
    env = dict(os.environ)
    for key in tuple(env):
        if key.startswith("GIT_CONFIG_") or key in {
            "GITLEAKS_CONFIG",
            "GITLEAKS_CONFIG_TOML",
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GH_TOKEN",
            "GITHUB_TOKEN",
        }:
            env.pop(key, None)
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_COUNT="2",
        GIT_CONFIG_KEY_0="core.hooksPath",
        GIT_CONFIG_VALUE_0=os.devnull,
        GIT_CONFIG_KEY_1="diff.external",
        GIT_CONFIG_VALUE_1="",
        GIT_TERMINAL_PROMPT="0",
        GIT_PAGER="cat",
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_REPLACE_OBJECTS="1",
    )
    if offline_container:
        env.update(
            GIT_CONFIG_COUNT="3",
            GIT_CONFIG_KEY_2="safe.directory",
            GIT_CONFIG_VALUE_2=str(OFFLINE_CONSUMER_MOUNT),
        )
        if private_view is not None:
            env.update(
                GIT_CONFIG_COUNT="4",
                GIT_CONFIG_KEY_3="safe.directory",
                GIT_CONFIG_VALUE_3=str(private_view),
            )
    return env


def git_bytes(
    root: Path,
    *args: str,
    offline_container: bool = False,
    private_view: Path | None = None,
) -> bytes:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=clean_environment(
                offline_container=offline_container,
                private_view=private_view,
            ),
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ScanError("git_unavailable") from error
    if result.returncode != 0:
        raise ScanError("git_validation_failed")
    return result.stdout


def git_output(
    root: Path,
    *args: str,
    offline_container: bool = False,
    private_view: Path | None = None,
) -> str:
    try:
        return git_bytes(root, *args, offline_container=offline_container,
                         private_view=private_view).decode("utf-8").removesuffix("\n").removesuffix("\r")
    except UnicodeError as error:
        raise ScanError("git_validation_failed") from error


def resolve_revision(
    root: Path,
    revision: str,
    *,
    allow_head: bool = False,
    offline_container: bool = False,
) -> str:
    if not REVISION.fullmatch(revision) and not (allow_head and revision == "HEAD"):
        raise ScanError("invalid_revision")
    resolved = git_output(
        root,
        "rev-parse",
        "--verify",
        "--end-of-options",
        revision + "^{commit}",
        offline_container=offline_container,
    )
    if not REVISION.fullmatch(resolved):
        raise ScanError("invalid_revision")
    return resolved


def safe_path(value: Any, root: Path) -> str:
    if not isinstance(value, str) or not value or len(value) > 1024:
        return "<invalid-path>"
    # Git paths use '/'. Reject traversal and Windows absolute paths as well.
    path = PurePosixPath(value)
    if path.is_absolute():
        try:
            path = PurePosixPath(Path(value).relative_to(root).as_posix())
        except ValueError:
            return "<outside-repository>"
    if (
        ".." in PurePosixPath(str(path).replace("\\", "/")).parts
        or re.match(r"^[a-zA-Z]:[\\/]", value)
        or value.startswith("\\")
    ):
        return "<outside-repository>"
    return str(path)


def summarise(findings: list[Any], root: Path) -> dict[str, Any]:
    safe: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for finding in findings:
        if not isinstance(finding, dict):
            raise ScanError("invalid_scanner_report")
        rule = finding.get("RuleID")
        if not isinstance(rule, str) or not RULE_ID.fullmatch(rule):
            rule = "<invalid-rule>"
        counts[rule] += 1
        if len(safe) < MAX_SUMMARY_FINDINGS:
            line = finding.get("StartLine")
            safe.append(
                {
                    "rule_id": rule,
                    "file": safe_path(finding.get("File"), root),
                    "line": line if type(line) is int and line > 0 else None,
                }
            )
    return {
        "scanner": "gitleaks",
        "status": "findings" if findings else "clean",
        "finding_count": len(findings),
        "counts_by_rule": dict(sorted(counts.items())),
        "findings": safe,
        "summary_truncated": len(findings) > MAX_SUMMARY_FINDINGS,
    }


def scan(
    root: Path,
    *,
    base: str | None = None,
    head: str = "HEAD",
    staged: bool = False,
    full_history: bool = False,
    binary: str = "gitleaks",
    config_path: Path = TRUSTED_CONFIG,
    offline_container: bool = False,
) -> tuple[int, dict[str, Any]]:
    if (staged and (base is not None or full_history)) or (
        base is not None and full_history
    ):
        raise ScanError("incompatible_scan_modes")
    try:
        root = root.resolve(strict=True)
        if not root.is_dir():
            raise ScanError("invalid_repository")
    except OSError as error:
        raise ScanError("invalid_repository") from error
    try:
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ScanError("trusted_configuration_unavailable") from error
    extension = config.get("extend", {})
    if not isinstance(extension, dict) or extension.get("useDefault") is not True:
        raise ScanError("default_rules_required")
    if extension.get("disabledRules") or extension.get("path"):
        raise ScanError("default_rules_required")
    reviewed = load_reviewed_findings()
    merge_copies = load_reviewed_merge_copies(reviewed)
    if offline_container and root != OFFLINE_CONSUMER_MOUNT:
        raise ScanError("invalid_offline_mount")
    if (
        git_output(
            root,
            "rev-parse",
            "--is-inside-work-tree",
            offline_container=offline_container,
        )
        != "true"
    ):
        raise ScanError("invalid_repository")

    mode = (
        "staged"
        if staged
        else "full_history"
        if full_history or base is None
        else "commit_range"
    )
    if staged:
        # Explicitly select staged diff mode rather than the working copy.
        scan_args = ["--pre-commit", "--staged"]
    elif full_history or base is None:
        resolve_revision(
            root, head, allow_head=True, offline_container=offline_container
        )
        if (
            git_output(
                root,
                "rev-parse",
                "--is-shallow-repository",
                offline_container=offline_container,
            )
            == "true"
        ):
            raise ScanError("full_history_requires_complete_clone")
        scan_args = [
            "--log-opts=--all --full-history --diff-merges=first-parent "
            "--no-ext-diff --no-textconv"
        ]
    else:
        tip = resolve_revision(
            root, head, allow_head=True, offline_container=offline_container
        )
        start = resolve_revision(root, base, offline_container=offline_container)
        # A..B visits every submitted commit, including subsequently deleted leaks.
        scan_args = [
            f"--log-opts=--full-history --diff-merges=first-parent "
            f"--no-ext-diff --no-textconv {start}..{tip}"
        ]

    with tempfile.TemporaryDirectory(prefix="secrets-scan-") as directory:
        private_dir = Path(directory)
        # Gitleaks 8.30.1 unconditionally loads source/.gitleaksignore even when
        # --gitleaks-ignore-path is provided. A private Git view reuses the exact
        # object database and index without copying or modifying the repository.
        # Neither the target's ignore file nor its inline allows can hide leaks.
        git_dir = git_output(
            root, "rev-parse", "--absolute-git-dir", offline_container=offline_container
        )
        if "\n" in git_dir or "\r" in git_dir:
            raise ScanError("unsupported_git_directory")
        view = private_dir / "repository"
        view.mkdir(mode=0o700)
        (view / ".git").write_text(f"gitdir: {git_dir}\n", encoding="utf-8")
        if (
            Path(
                git_output(
                    view,
                    "rev-parse",
                    "--absolute-git-dir",
                    offline_container=offline_container,
                    private_view=view,
                )
            ).resolve()
            != Path(git_dir).resolve()
        ):
            raise ScanError("git_view_validation_failed")
        report = private_dir / "report.json"
        ignore = private_dir / "empty-ignore"
        for path in (report, ignore):
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(descriptor)
        command = [
            binary,
            "git",
            *scan_args,
            "--config",
            str(config_path.resolve()),
            "--gitleaks-ignore-path",
            str(ignore),
            "--ignore-gitleaks-allow",
            # Exact reviewed fingerprints need the actual matched value internally.
            # Scanner streams never leave this process; the report is private and temporary.
            "--redact=0" if PRIVATE_MATCH_PROCESSING else "--redact=100",
            "--no-banner",
            "--no-color",
            "--log-level",
            "error",
            "--report-format",
            "json",
            "--report-path",
            str(report),
            "--timeout",
            str(TIMEOUT_SECONDS),
            str(view),
        ]
        try:
            result = subprocess.run(
                command,
                cwd=view,
                env=clean_environment(
                    offline_container=offline_container,
                    private_view=view,
                ),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=TIMEOUT_SECONDS + 30,
                **({"umask": 0o077} if PRIVATE_MATCH_PROCESSING else {}),
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise ScanError("scanner_unavailable_or_timed_out") from error
        if result.returncode not in (0, 1):
            raise ScanError("scanner_failed")
        try:
            attributes = report.lstat()
            if (
                not stat.S_ISREG(attributes.st_mode)
                or attributes.st_nlink != 1
                or (
                    PRIVATE_MATCH_PROCESSING
                    and stat.S_IMODE(attributes.st_mode) != 0o600
                )
            ):
                raise ScanError("unsafe_private_report")
            if attributes.st_size > MAX_REPORT_BYTES:
                raise ScanError("scanner_report_too_large")
            findings = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ScanError("invalid_scanner_report") from error
        if not isinstance(findings, list):
            raise ScanError("invalid_scanner_report")
        if result.returncode == 1 and not findings:
            raise ScanError("scanner_failed_without_findings")
        blocking = [
            finding
            for finding in findings
            if not is_reviewed_nonsecret(
                finding, reviewed, enabled=PRIVATE_MATCH_PROCESSING and not staged
            )
            and not is_reviewed_merge_copy(
                finding, merge_copies, root,
                enabled=PRIVATE_MATCH_PROCESSING and not staged,
                offline_container=offline_container,
            )
            and not is_reviewed_synthetic_merge_finding(
                finding, reviewed, root,
                enabled=PRIVATE_MATCH_PROCESSING and not staged,
                offline_container=offline_container,
            )
        ]
        summary = summarise(blocking, root)
        summary["detected_finding_count"] = len(findings)
        summary["reviewed_nonsecret_count"] = len(findings) - len(blocking)
        if findings and not blocking:
            summary["status"] = "reviewed_nonsecret"
        summary["mode"] = mode
        return (1 if blocking else 0), summary


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--base", help="Full base commit SHA; scans every commit in base..head"
    )
    parser.add_argument("--head", default="HEAD", help="HEAD or a full commit SHA")
    parser.add_argument(
        "--staged",
        action="store_true",
        help="Scan the staged index, including an initial commit",
    )
    parser.add_argument(
        "--full-history",
        action="store_true",
        help="Scan all locally reachable refs; requires a complete clone",
    )
    parser.add_argument(
        "--binary", default="gitleaks", help="Verified Gitleaks binary path"
    )
    try:
        args = parser.parse_args(argv)
        code, summary = scan(**vars(args))
    except ScanError as error:
        code, summary = (
            2,
            {"scanner": "gitleaks", "status": "error", "error": str(error)},
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        code, summary = (
            2,
            {"scanner": "gitleaks", "status": "error", "error": "scan_io_failed"},
        )
    print(json.dumps(summary, ensure_ascii=True, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
