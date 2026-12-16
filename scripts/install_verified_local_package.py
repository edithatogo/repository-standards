#!/usr/bin/env python3
"""Fail-closed pure-stdlib installer for hash-verified local Python packages.

Verifies a checked-out local Git package against pinned commit SHA-1, tree
SHA-1, clean working tree status, zero-dependency pure-Python pyproject.toml
metadata, and a canonical SHA-256 digest of all packaged files before writing
a PEP 376/627 installation (package files + .dist-info with SHA-256 RECORD)
into the active interpreter's purelib (or an explicit --target directory).
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sysconfig
import tempfile
import tomllib
from typing import Sequence


SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DIST_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$")
VERSION_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)*(?:[A-Za-z0-9._+-]*)?$")
PKG_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
FORBIDDEN_SUFFIXES = frozenset({".so", ".pyd", ".dll", ".dylib", ".exe", ".pyc", ".pyo"})
MAX_FILE_BYTES = 16 * 1024 * 1024
GIT_TIMEOUT_S = 15


def _reject_control_chars(value: str, label: str) -> str:
    if not isinstance(value, str) or not value or any(ch in value for ch in "\r\n\0"):
        raise ValueError(f"invalid_{label}")
    return value


def _validate_hex(value: str, pattern: re.Pattern[str], label: str) -> str:
    cleaned = _reject_control_chars(value, label)
    if not pattern.fullmatch(cleaned):
        raise ValueError(f"invalid_{label}")
    return cleaned


def _ensure_real_dir(path: Path, label: str) -> Path:
    try:
        st = path.lstat()
    except OSError as exc:
        raise ValueError(f"missing_{label}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise ValueError(f"invalid_{label}")
    return path.resolve(strict=True)


def _assert_no_symlink_components(path: Path, root: Path) -> None:
    rel = path.relative_to(root)
    current = root
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink_not_allowed")


def _read_regular_file(path: Path, root: Path) -> bytes:
    _assert_no_symlink_components(path, root)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise ValueError("unreadable_package_file") from exc
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE_BYTES:
            raise ValueError("invalid_package_file")
        data = stream.read(MAX_FILE_BYTES + 1)
        if len(data) != st.st_size:
            raise ValueError("changed_package_file")
        return data


def _run_git(source: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(source), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=GIT_TIMEOUT_S,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError("git_verification_failed")
    return result.stdout


def verify_git_checkout(source: Path, *, expected_commit: str, expected_tree: str) -> None:
    actual_commit = _run_git(source, "rev-parse", "--verify", "HEAD^{commit}").strip()
    if not hmac.compare_digest(actual_commit, expected_commit):
        raise ValueError("commit_mismatch")
    actual_tree = _run_git(source, "rev-parse", "--verify", "HEAD^{tree}").strip()
    if not hmac.compare_digest(actual_tree, expected_tree):
        raise ValueError("tree_mismatch")
    status = _run_git(source, "status", "--porcelain=v1", "--untracked-files=all")
    if status.strip():
        raise ValueError("dirty_working_tree")


def _discover_packages(source: Path, pyproject: dict[str, object]) -> tuple[dict[str, Path], list[tuple[Path, Path]]]:
    tool_cfg = pyproject.get("tool")
    where_entries: list[str] = ["."]
    if isinstance(tool_cfg, dict):
        setuptools_cfg = tool_cfg.get("setuptools")
        if isinstance(setuptools_cfg, dict):
            packages_cfg = setuptools_cfg.get("packages")
            if isinstance(packages_cfg, dict):
                find_cfg = packages_cfg.get("find")
                if isinstance(find_cfg, dict) and "where" in find_cfg:
                    raw_where = find_cfg["where"]
                    if not isinstance(raw_where, list) or not raw_where:
                        raise ValueError("invalid_package_where")
                    where_entries = []
                    for item in raw_where:
                        entry = _reject_control_chars(str(item), "package_where")
                        rel_entry = Path(entry)
                        if rel_entry.is_absolute() or ".." in rel_entry.parts:
                            raise ValueError("invalid_package_where")
                        where_entries.append(entry)

    packages: dict[str, Path] = {}
    collected: list[tuple[Path, Path]] = []
    for entry in where_entries:
        base = source / entry
        _assert_no_symlink_components(base, source)
        if not base.is_dir():
            raise ValueError("missing_package_root")
        for child in sorted(base.iterdir(), key=lambda p: p.name):
            if child.name == "tests" or child.name.startswith("."):
                continue
            if child.is_symlink() or not child.is_dir():
                continue
            if not PKG_NAME_RE.fullmatch(child.name):
                continue
            init_file = child / "__init__.py"
            if init_file.is_symlink() or not init_file.is_file():
                continue
            if child.name in packages:
                raise ValueError("duplicate_package_name")
            packages[child.name] = child
            for item in sorted(child.rglob("*"), key=lambda p: p.relative_to(source).as_posix()):
                _assert_no_symlink_components(item, source)
                if item.is_dir():
                    if item.name == "__pycache__":
                        raise ValueError("forbidden_bytecode_directory")
                    continue
                if item.suffix.lower() in FORBIDDEN_SUFFIXES:
                    raise ValueError("forbidden_binary_artifact")
                rel_src = item.relative_to(source)
                rel_install = item.relative_to(base)
                collected.append((rel_src, rel_install))

    if not packages or not collected:
        raise ValueError("no_pure_python_packages_found")
    collected.sort(key=lambda pair: pair[0].as_posix())
    return packages, collected


def compute_canonical_package_sha256(
    pyproject_bytes: bytes,
    package_files: Sequence[tuple[Path, bytes]],
) -> str:
    digest = hashlib.sha256()
    entries: list[tuple[str, bytes]] = [("pyproject.toml", pyproject_bytes)]
    for rel_src, data in package_files:
        entries.append((rel_src.as_posix(), data))
    entries.sort(key=lambda item: item[0])
    for rel_posix, data in entries:
        digest.update(rel_posix.encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(len(data)).encode("ascii"))
        digest.update(b"\0")
        digest.update(data)
    return digest.hexdigest()


def _record_hash(data: bytes) -> str:
    raw = hashlib.sha256(data).digest()
    encoded = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    return f"sha256={encoded}"


def _build_metadata(project: dict[str, object]) -> tuple[str, str, bytes, bytes | None]:
    raw_name = project.get("name")
    raw_version = project.get("version")
    if not isinstance(raw_name, str) or not DIST_NAME_RE.fullmatch(raw_name):
        raise ValueError("invalid_project_name")
    if not isinstance(raw_version, str) or not VERSION_RE.fullmatch(raw_version):
        raise ValueError("invalid_project_version")

    dependencies = project.get("dependencies", [])
    if not isinstance(dependencies, list) or len(dependencies) != 0:
        raise ValueError("external_dependencies_not_allowed")

    lines = [
        "Metadata-Version: 2.1",
        f"Name: {raw_name}",
        f"Version: {raw_version}",
    ]
    description = project.get("description")
    if isinstance(description, str) and description:
        _reject_control_chars(description, "project_description")
        lines.append(f"Summary: {description}")
    requires_python = project.get("requires-python")
    if isinstance(requires_python, str) and requires_python:
        _reject_control_chars(requires_python, "requires_python")
        lines.append(f"Requires-Python: {requires_python}")
    metadata_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    entry_points_bytes: bytes | None = None
    scripts = project.get("scripts")
    if scripts is not None:
        if not isinstance(scripts, dict):
            raise ValueError("invalid_project_scripts")
        ep_lines = ["[console_scripts]"]
        for script_name, target in sorted(scripts.items()):
            _reject_control_chars(str(script_name), "script_name")
            _reject_control_chars(str(target), "script_target")
            ep_lines.append(f"{script_name} = {target}")
        if len(ep_lines) > 1:
            entry_points_bytes = ("\n".join(ep_lines) + "\n").encode("utf-8")

    return raw_name, raw_version, metadata_bytes, entry_points_bytes


def _verify_installed_record(target: Path, dist_info_dir: Path) -> int:
    record_path = dist_info_dir / "RECORD"
    raw = _read_regular_file(record_path, target).decode("utf-8")
    rows = list(csv.reader(io.StringIO(raw)))
    if not rows:
        raise ValueError("empty_installed_record")
    verified_files = 0
    for rel_str, hash_spec, size_spec in rows:
        if rel_str == f"{dist_info_dir.name}/RECORD":
            continue
        rel_path = Path(rel_str)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            raise ValueError("invalid_record_path")
        file_bytes = _read_regular_file(target / rel_path, target)
        if _record_hash(file_bytes) != hash_spec or str(len(file_bytes)) != size_spec:
            raise ValueError("installed_record_mismatch")
        verified_files += 1
    return verified_files


def install_verified_package(
    source_path: str | Path,
    *,
    expected_commit: str,
    expected_tree: str,
    expected_package_sha256: str,
    target_path: str | Path | None = None,
) -> dict[str, object]:
    commit_hex = _validate_hex(expected_commit, SHA1_RE, "expected_commit")
    tree_hex = _validate_hex(expected_tree, SHA1_RE, "expected_tree")
    pkg_sha256_hex = _validate_hex(expected_package_sha256, SHA256_RE, "expected_package_sha256")

    source_raw = _reject_control_chars(str(source_path), "source_path")
    source = _ensure_real_dir(Path(source_raw), "source_directory")

    if target_path is None:
        purelib = sysconfig.get_path("purelib")
        if not purelib:
            raise ValueError("missing_purelib")
        target_raw = _reject_control_chars(purelib, "target_path")
    else:
        target_raw = _reject_control_chars(str(target_path), "target_path")
    target = _ensure_real_dir(Path(target_raw), "target_directory")

    verify_git_checkout(source, expected_commit=commit_hex, expected_tree=tree_hex)

    pyproject_path = source / "pyproject.toml"
    pyproject_bytes = _read_regular_file(pyproject_path, source)
    pyproject = tomllib.loads(pyproject_bytes.decode("utf-8"))
    if not isinstance(pyproject, dict) or not isinstance(pyproject.get("project"), dict):
        raise ValueError("invalid_pyproject")

    name, version, metadata_bytes, entry_points_bytes = _build_metadata(pyproject["project"])
    packages, collected = _discover_packages(source, pyproject)

    loaded_files: list[tuple[Path, Path, bytes]] = []
    for rel_src, rel_install in collected:
        data = _read_regular_file(source / rel_src, source)
        loaded_files.append((rel_src, rel_install, data))

    actual_package_sha256 = compute_canonical_package_sha256(
        pyproject_bytes,
        [(rel_src, data) for rel_src, _, data in loaded_files],
    )
    if not hmac.compare_digest(actual_package_sha256, pkg_sha256_hex):
        raise ValueError("package_sha256_mismatch")

    dist_slug = re.sub(r"[-_.]+", "_", name).lower()
    dist_info_name = f"{dist_slug}-{version}.dist-info"
    top_names = sorted(packages.keys()) + [dist_info_name]
    for entry_name in top_names:
        dest = target / entry_name
        if dest.exists() or dest.is_symlink():
            raise ValueError("destination_already_exists")

    moved: list[Path] = []
    with tempfile.TemporaryDirectory(prefix=".verified-pkg-", dir=target) as stage_raw:
        stage = Path(stage_raw)
        record_rows: list[tuple[str, str, str]] = []

        for _, rel_install, data in loaded_files:
            dest_file = stage / rel_install
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            dest_file.write_bytes(data)
            os.chmod(dest_file, 0o644)
            record_rows.append((rel_install.as_posix(), _record_hash(data), str(len(data))))

        dist_stage = stage / dist_info_name
        dist_stage.mkdir(mode=0o755)
        wheel_bytes = (
            "Wheel-Version: 1.0\n"
            "Generator: install_verified_local_package\n"
            "Root-Is-Purelib: true\n"
            "Tag: py3-none-any\n"
        ).encode("utf-8")
        installer_bytes = b"install_verified_local_package\n"
        dist_files: list[tuple[str, bytes]] = [
            ("INSTALLER", installer_bytes),
            ("METADATA", metadata_bytes),
            ("WHEEL", wheel_bytes),
        ]
        if entry_points_bytes is not None:
            dist_files.append(("entry_points.txt", entry_points_bytes))

        for filename, payload in sorted(dist_files):
            file_path = dist_stage / filename
            file_path.write_bytes(payload)
            os.chmod(file_path, 0o644)
            record_rows.append((f"{dist_info_name}/{filename}", _record_hash(payload), str(len(payload))))

        record_rows.sort(key=lambda row: row[0])
        record_rows.append((f"{dist_info_name}/RECORD", "", ""))
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerows(record_rows)
        record_path = dist_stage / "RECORD"
        record_path.write_bytes(buf.getvalue().encode("utf-8"))
        os.chmod(record_path, 0o644)

        try:
            for entry_name in top_names:
                dest = target / entry_name
                os.replace(stage / entry_name, dest)
                moved.append(dest)
        except OSError:
            for path in reversed(moved):
                shutil.rmtree(path, ignore_errors=True)
            raise

    verified_count = _verify_installed_record(target, target / dist_info_name)
    return {
        "status": "installed",
        "distribution": name,
        "version": version,
        "packages": sorted(packages.keys()),
        "commit": commit_hex,
        "tree": tree_hex,
        "package_sha256": actual_package_sha256,
        "verified_files": verified_count,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="Local checked-out Git package directory.")
    parser.add_argument("--expected-commit", required=True, help="Pinned 40-char Git commit SHA.")
    parser.add_argument("--expected-tree", required=True, help="Pinned 40-char Git tree SHA.")
    parser.add_argument(
        "--expected-package-sha256",
        required=True,
        help="Pinned 64-char canonical SHA-256 of pyproject.toml and packaged files.",
    )
    parser.add_argument(
        "--target",
        default=None,
        help="Optional target site-packages directory (defaults to active purelib).",
    )
    args = parser.parse_args(argv)
    try:
        receipt = install_verified_package(
            args.source,
            expected_commit=args.expected_commit,
            expected_tree=args.expected_tree,
            expected_package_sha256=args.expected_package_sha256,
            target_path=args.target,
        )
    except (OSError, ValueError, subprocess.SubprocessError, tomllib.TOMLDecodeError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) and str(exc) else "verified_local_install_failed"
        print(json.dumps({"status": "held", "reason": reason}, sort_keys=True))
        return 2
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
