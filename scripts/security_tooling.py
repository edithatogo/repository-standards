#!/usr/bin/env python3
"""Acquire locked CLI assets separately from offline executable verification.

Neither operation executes a scanner. A corrupt existing tool is an error;
acquisition never silently replaces it. Outputs stay outside source control.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import signal
import stat
import sys
import tarfile
import tempfile
import threading
from urllib.parse import urlsplit
import urllib.request
import zipfile


DEFAULT_LOCK = Path(__file__).resolve().parents[1] / "tooling/security-scanners.lock.json"
MAX_LOCK_BYTES = 64 * 1024
MAX_ASSET_BYTES = 128 * 1024 * 1024
MAX_EXPANDED_BYTES = 256 * 1024 * 1024
DOWNLOAD_TIMEOUT_SECONDS = 120.0
TOOLS = frozenset({"zizmor", "ast-grep", "opengrep", "pinact"})


class ToolingError(ValueError):
    """An input identity, acquisition or filesystem contract was not satisfied."""


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ToolingError("duplicate_lock_key")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ToolingError("nonfinite_lock_value")


def _path(path: Path) -> Path:
    path = Path(os.path.abspath(path))
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ToolingError("symlink_in_tool_path")
    return path


def _read_regular(path: Path, limit: int) -> bytes:
    path = _path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
            raise ToolingError("nonregular_or_oversized_tool_input")
        content = stream.read(limit + 1)
    if len(content) > limit:
        raise ToolingError("oversized_tool_input")
    return content


def _identity(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _size(value: object) -> bool:
    return type(value) is int and 0 < value <= MAX_ASSET_BYTES


def validate_lock(lock: object) -> dict:
    if (not isinstance(lock, dict) or type(lock.get("schema_version")) is not int
            or lock["schema_version"] != 1 or lock.get("platform") != "linux-x86_64"
            or not isinstance(lock.get("tools"), dict) or set(lock["tools"]) != TOOLS):
        raise ToolingError("invalid_security_tool_lock")
    for name, tool in lock["tools"].items():
        if not isinstance(tool, dict):
            raise ToolingError("invalid_tool_record")
        asset, executable = tool.get("asset"), tool.get("executable")
        repo, version, revision = tool.get("repository"), tool.get("version"), tool.get("revision")
        if (not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
                or not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version)
                or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision)
                or not isinstance(tool.get("license"), str)
                or tool["license"] not in {"MIT", "LGPL-2.1"}
                or tool.get("license_url") != f"https://github.com/{repo}/blob/{revision}/LICENSE"
                or type(tool.get("optional")) is not bool
                or not isinstance(asset, dict) or not isinstance(executable, dict)):
            raise ToolingError("invalid_tool_provenance")
        release = tool.get("release_url")
        if (not isinstance(release, str)
                or release not in {f"https://github.com/{repo}/releases/tag/{version}",
                                   f"https://github.com/{repo}/releases/tag/v{version}"}):
            raise ToolingError("invalid_tool_release")
        tag = release.rsplit("/", 1)[1]
        url = asset.get("url")
        prefix = f"https://github.com/{repo}/releases/download/{tag}/"
        if (not isinstance(url, str) or not url.startswith(prefix)
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", url[len(prefix):])
                or not _identity(asset.get("sha256")) or not _size(asset.get("size"))
                or not _identity(executable.get("sha256")) or not _size(executable.get("size"))
                or not isinstance(asset.get("format"), str)
                or asset["format"] not in {"raw", "tar.gz", "zip"}):
            raise ToolingError("invalid_tool_asset")
        member = asset.get("member")
        if asset["format"] == "raw":
            if member is not None or asset["sha256"] != executable["sha256"] or asset["size"] != executable["size"]:
                raise ToolingError("invalid_raw_asset_binding")
        elif (not isinstance(member, str) or not member
              or PurePosixPath(member).is_absolute() or ".." in PurePosixPath(member).parts
              or str(PurePosixPath(member)) != member or "\\" in member):
            raise ToolingError("invalid_archive_member")
        if (name == "pinact") != tool["optional"]:
            raise ToolingError("invalid_optional_tool_boundary")
    return lock


def load_lock(path: Path = DEFAULT_LOCK) -> dict:
    try:
        value = json.loads(_read_regular(path, MAX_LOCK_BYTES), object_pairs_hook=_unique_pairs,
                           parse_constant=_reject_constant)
        return validate_lock(value)
    except ToolingError:
        raise
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        raise ToolingError("unreadable_security_tool_lock") from None


def _tool(name: str, lock: dict | None) -> dict:
    if platform.system() != "Linux" or platform.machine().lower() not in {"x86_64", "amd64"}:
        raise ToolingError("unsupported_tool_platform")
    if not isinstance(name, str) or name not in TOOLS:
        raise ToolingError("unknown_tool")
    return validate_lock(lock if lock is not None else load_lock())["tools"][name]


def verify_tool(name: str, tool_dir: Path, lock: dict | None = None) -> Path:
    """Verify local bytes only: no network access, execution or cache repair."""
    record = _tool(name, lock)
    path = _path(Path(tool_dir) / name)
    try:
        content = _read_regular(path, record["executable"]["size"])
    except OSError as error:
        raise ToolingError("missing_or_unreadable_tool") from error
    if (len(content) != record["executable"]["size"]
            or hashlib.sha256(content).hexdigest() != record["executable"]["sha256"]):
        raise ToolingError("executable_digest_mismatch")
    if not path.stat().st_mode & stat.S_IXUSR:
        raise ToolingError("tool_is_not_executable")
    return path


class _HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ToolingError("non_https_asset_redirect")
        return super().redirect_request(request, fp, code, message, headers, newurl)


@contextmanager
def _download_deadline():
    """Interrupt blocking acquisition; never replace a caller's active timer."""
    if threading.current_thread() is not threading.main_thread():
        raise ToolingError("unsupported_download_context")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise ToolingError("download_timer_in_use")

    def expired(_signum, _frame):
        raise ToolingError("asset_download_budget_exceeded")

    previous_handler = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, DOWNLOAD_TIMEOUT_SECONDS)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)


def _download(asset: dict, destination: Path) -> None:
    with _download_deadline():
        opener = urllib.request.build_opener(_HTTPSRedirect())
        request = urllib.request.Request(asset["url"], headers={"User-Agent": "repository-standards-security/1"})
        total, digest = 0, hashlib.sha256()
        with opener.open(request, timeout=30) as response, destination.open("xb") as output:
            if urlsplit(response.geturl()).scheme != "https":
                raise ToolingError("non_https_asset_response")
            while block := response.read(min(1024 * 1024, asset["size"] + 1 - total)):
                total += len(block)
                if total > asset["size"]:
                    raise ToolingError("asset_download_budget_exceeded")
                output.write(block)
                digest.update(block)
        if total != asset["size"] or digest.hexdigest() != asset["sha256"]:
            raise ToolingError("asset_digest_mismatch")


def _extract(asset_path: Path, record: dict, destination: Path) -> None:
    """Read only the named regular member; never extract archive paths to disk."""
    asset = record["asset"]
    limit = record["executable"]["size"]
    content = None
    if asset["format"] == "raw":
        content = _read_regular(asset_path, limit)
    elif asset["format"] == "zip":
        with zipfile.ZipFile(asset_path) as archive:
            entries = archive.infolist()
            if len(entries) > 128 or sum(item.file_size for item in entries) > MAX_EXPANDED_BYTES:
                raise ToolingError("archive_budget_exceeded")
            selected = [item for item in entries if item.filename == asset["member"]]
            if (len(selected) != 1 or selected[0].is_dir() or selected[0].file_size != limit
                    or stat.S_IFMT(selected[0].external_attr >> 16) not in {0, stat.S_IFREG}):
                raise ToolingError("invalid_executable_member")
            with archive.open(selected[0]) as stream:
                content = stream.read(limit + 1)
    else:
        count = expanded = 0
        with tarfile.open(asset_path, mode="r|gz") as archive:
            for member in archive:
                count += 1
                expanded += member.size
                if count > 128 or expanded > MAX_EXPANDED_BYTES:
                    raise ToolingError("archive_budget_exceeded")
                if member.name != asset["member"]:
                    continue
                if content is not None or not member.isfile() or member.size != limit:
                    raise ToolingError("invalid_executable_member")
                stream = archive.extractfile(member)
                if stream is None:
                    raise ToolingError("missing_executable_member")
                with stream:
                    content = stream.read(limit + 1)
    if (content is None or len(content) != limit
            or hashlib.sha256(content).hexdigest() != record["executable"]["sha256"]):
        raise ToolingError("executable_digest_mismatch")
    with destination.open("xb") as output:
        output.write(content)
    destination.chmod(0o500)


def acquire_tool(name: str, tool_dir: Path, lock: dict | None = None) -> Path:
    """Acquire missing tools on the main thread; present tools must match the lock.

    Connected acquisition requires an unused realtime signal timer so its total
    download deadline cannot interfere with another timer owned by the caller.
    """
    record = _tool(name, lock)
    directory = _path(Path(tool_dir))
    if directory.is_relative_to(DEFAULT_LOCK.parents[1]):
        raise ToolingError("tool_directory_inside_source")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = _path(directory / name)
    if target.exists():
        return verify_tool(name, directory, lock)
    try:
        with tempfile.TemporaryDirectory(prefix=f".{name}-", dir=directory) as temporary:
            folder = Path(temporary)
            asset, binary = folder / "asset", folder / "binary"
            _download(record["asset"], asset)
            _extract(asset, record, binary)
            # Atomic no-clobber publication also preserves a concurrently created target.
            os.link(binary, target)
        return verify_tool(name, directory, lock)
    except (OSError, EOFError, tarfile.TarError, zipfile.BadZipFile) as error:
        raise ToolingError("tool_acquisition_failed") from error


def main(argv: list[str] | None = None) -> int:
    class SafeParser(argparse.ArgumentParser):
        def error(self, _message):
            raise ToolingError("invalid_arguments")

    parser = SafeParser(description=__doc__)
    parser.add_argument("operation", choices=("acquire", "verify"))
    parser.add_argument("--tool", action="append", choices=sorted(TOOLS), required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK)
    try:
        args = parser.parse_args(argv)
        lock = load_lock(args.lock)
        operation = acquire_tool if args.operation == "acquire" else verify_tool
        for name in sorted(set(args.tool)):
            operation(name, args.directory, lock)
            tool = lock["tools"][name]
            print(json.dumps({"tool": name, "version": tool["version"],
                              "sha256": tool["executable"]["sha256"], "status": "verified"}, sort_keys=True))
        return 0
    except (ToolingError, OSError, ValueError, TypeError, RecursionError):
        print(json.dumps({"tool": "security-tooling", "status": "error"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
