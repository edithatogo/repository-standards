#!/usr/bin/env python3
"""Read-only central native-boundary checker for scientific-native consumers.

Inspects a structured consumer snapshot directory in strictly read-only mode:
never executes untrusted repository commands, never imports consumer code, and
never mutates consumer files or settings.

This checker validates central boundary declarations, static native source
hygiene, resolved dependency manifests/locks, built native artifact presence,
and provider revision/graph constraints. It does NOT grant runtime or
scientific acceptance (`runtime_acceptance_granted` is always ``False``).
"""

from __future__ import annotations

import argparse
from collections import deque
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
import re
import sys
import tomllib
from typing import Any

from policy_validation_primitives import (
    PolicyValidationError,
    assert_closed_gate_prerequisites,
    require_bool,
    require_hex_sha40,
    require_immutable_ref,
    require_nonbool_int,
    require_nonempty_str,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICY_PATH = REPO_ROOT / "profiles" / "scientific-native.json"
DEFAULT_ARCHETYPES_PATH = REPO_ROOT / "profiles" / "archetype-profiles.json"

SCHEMA_VERSION = 1
AUTHORITY = "central-readonly-boundary-check"
SCIENTIFIC_NATIVE_ARCHETYPE = "scientific-native"

DEFAULT_KNOWN_NON_SCIENTIFIC_ARCHETYPES = frozenset(
    {
        "generic-software",
        "python",
        "rust",
        "node",
        "go",
        "julia",
        "r",
        "powershell",
        "android",
        "polyglot-cli",
        "data-pipeline",
        "scheduled-data-collector",
        "documentation",
        "latex",
        "typst",
        "quarto",
        "research-paper",
        "repository-infrastructure",
        "empty-or-unclassified",
    }
)

NATIVE_SOURCE_SUFFIXES = frozenset({".rs", ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"})
DEFAULT_NATIVE_SOURCE_ROOTS = ("src", "crates", "rust")
VALID_ARTIFACT_KINDS = frozenset(
    {"native_binary", "native_extension", "cdylib", "wheel_native_ext"}
)
HEX_SHA256_RE = re.compile(r"\A[0-9a-f]{64}\Z", re.ASCII)

# Compiled binary format magic headers (ELF, Mach-O 32/64/universal, PE/DLL, WASM).
BINARY_MAGIC_PREFIXES = (
    b"\x7fELF",
    b"\xfe\xed\xfa\xce",
    b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf",
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",
    b"\xbe\xba\xfe\xca",
    b"MZ",
    b"\x00asm",
)

# Canonical ecosystem repositories mapped to capability names for manifest pin checks.
CANONICAL_ATLAS_CAPABILITIES: dict[str, dict[str, Any]] = {
    "atlas": {
        "repository": "edithatogo/global-medicines-atlas",
        "kind": "library",
        "owns": "medicines acquisition, identity, terminology and reviewed projections",
        "providers": [],
    },
    "reimbursement-atlas": {
        "repository": "edithatogo/reimbursement-atlas",
        "kind": "library",
        "owns": "reimbursement regulatory and funding evidence projections",
        "providers": [],
    },
}

DEFAULT_DATA_FLOW_PROVIDERS: dict[str, tuple[str, ...]] = {
    "innovate": ("atlas", "reimbursement-atlas"),
}

PYTHON_EXECUTABLES_RE = re.compile(
    r"(?:^|[/\\])(?:python(?:3(?:\.\d+)?)?|pypy3?|uv|pip3?|conda|mamba|poetry|virtualenv|ipython|pytest)(?:\.exe)?$",
    re.IGNORECASE,
)
SHELL_EXECUTABLES_RE = re.compile(
    r"(?:^|[/\\])(?:sh|bash|zsh|dash|ksh|cmd|powershell|pwsh)(?:\.exe)?$",
    re.IGNORECASE,
)
PYTHON_TOKEN_IN_SHELL_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:python3?(?:\.\d+)?|uv\s+run|pip3?\s+install|\.py\b)",
    re.IGNORECASE,
)
RUST_COMMAND_NEW_RE = re.compile(
    r"(?:(?:std|tokio|async_process|smol)::process::)?Command::new\s*\(([^\n;]{1,240})\)",
    re.MULTILINE,
)
QUOTED_LITERAL_RE = re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"')
ENV_PYTHON_RE = re.compile(
    r'(?:env!|option_env!|var|var_os)\s*\(\s*"[^"]*(?:PYTHON|UV|PIP|CONDA)[^"]*"\s*\)',
    re.IGNORECASE,
)
C_SHELL_CALL_RE = re.compile(
    r"\b(?:system|popen|_popen|execv|execvp|execve|execl|execlp)\s*\(([^\n;]{1,240})\)"
)
PYO3_MARKER_RE = re.compile(
    r"\b(?:pyo3|Python::with_gil|Python::attach|PyModule|#\[pyfunction\]|#\[pymodule\])\b"
)
PYO3_FORBIDDEN_CALL_RE = re.compile(
    r'(?:import(?:_bound)?\s*\(\s*"(?:subprocess|pandas|xarray)"\s*\)'
    r'|import(?:_bound)?\s*\(\s*"os"\s*\)[^;]{0,160}\b(?:system|popen|execv|spawn)\b'
    r'|\.(?:run|eval)(?:_bound)?\s*\([^;]{0,240}\b(?:subprocess|os\.system|os\.popen|pandas|xarray)\b)',
    re.DOTALL,
)
PEP508_REQ_RE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]+)\])?"
)
CARGO_GIT_DEP_RE = re.compile(
    r"(?P<dep>[A-Za-z0-9_-]+)\s*=\s*\{(?P<body>[^}]+)\}",
    re.MULTILINE,
)


def _normalize_pkg_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def _strip_c_rust_comments(source: str) -> str:
    """Strip // and /* ... */ comments while preserving quoted string literals."""
    out: list[str] = []
    i = 0
    n = len(source)
    in_string = False
    escape = False
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            depth = 1
            i += 2
            while i < n and depth > 0:
                if i + 1 < n and source[i] == "/" and source[i + 1] == "*":
                    depth += 1
                    i += 2
                elif i + 1 < n and source[i] == "*" and source[i + 1] == "/":
                    depth -= 1
                    i += 2
                else:
                    if source[i] == "\n":
                        out.append("\n")
                    i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _violation(
    code: str,
    check: str,
    message: str,
    *,
    path: str | None = None,
    detail: Mapping[str, Any] | None = None,
    severity: str = "error",
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "code": code,
        "check": check,
        "severity": severity,
        "path": path,
        "message": message,
    }
    if detail:
        item["detail"] = dict(detail)
    return item


def _safe_rel_path(root: Path, rel: str, field_name: str) -> Path:
    """Resolve a relative path strictly inside root, rejecting symlinks and traversal."""
    cleaned = require_nonempty_str(rel, field_name, max_length=512)
    if "\x00" in cleaned or cleaned.startswith(("/", "\\")):
        raise PolicyValidationError(f"{field_name}: unsafe_path")
    parts = Path(cleaned).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise PolicyValidationError(f"{field_name}: unsafe_path")
    root_resolved = root.resolve()
    cursor = root_resolved
    for part in parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise PolicyValidationError(f"{field_name}: symlink_not_allowed")
    resolved = cursor.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise PolicyValidationError(f"{field_name}: path_escapes_root") from exc
    return resolved


def _iter_safe_files(
    root: Path,
    target_dir: Path,
    violations: list[dict[str, Any]],
    check: str,
) -> list[Path]:
    """Iteratively walk target_dir inside root without following symlinks."""
    root_resolved = root.resolve()
    found: list[Path] = []
    stack: list[Path] = [target_dir]
    while stack:
        current = stack.pop()
        if current.is_symlink():
            violations.append(
                _violation(
                    "UNSAFE_PATH",
                    check,
                    "Symlink encountered inside read-only scan root.",
                    path=str(current.relative_to(root_resolved)),
                )
            )
            continue
        if not current.exists():
            continue
        if current.is_file():
            found.append(current)
            continue
        if current.is_dir():
            for child in sorted(current.iterdir(), reverse=True):
                if child.is_symlink():
                    violations.append(
                        _violation(
                            "UNSAFE_PATH",
                            check,
                            "Symlink encountered inside read-only scan root.",
                            path=str(child.relative_to(root_resolved)),
                        )
                    )
                    continue
                try:
                    child.resolve().relative_to(root_resolved)
                except ValueError:
                    violations.append(
                        _violation(
                            "UNSAFE_PATH",
                            check,
                            "Path resolves outside snapshot root.",
                            path=child.name,
                        )
                    )
                    continue
                if child.is_dir():
                    stack.append(child)
                elif child.is_file():
                    found.append(child)
    found.sort()
    return found


def _load_json_object(path: Path, field_name: str) -> dict[str, Any]:
    if path.is_symlink():
        raise PolicyValidationError(f"{field_name}: symlink_not_allowed")
    if not path.is_file():
        raise PolicyValidationError(f"{field_name}: missing_file")
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PolicyValidationError(f"{field_name}: malformed_json") from exc
    if not isinstance(data, dict):
        raise PolicyValidationError(f"{field_name}: expected_json_object")
    return data


def _load_known_non_scientific_archetypes(archetypes_path: Path | None) -> frozenset[str]:
    if archetypes_path is None or not archetypes_path.is_file():
        return DEFAULT_KNOWN_NON_SCIENTIFIC_ARCHETYPES
    data = _load_json_object(archetypes_path, "archetypes")
    profiles = data.get("profiles")
    if not isinstance(profiles, dict):
        return DEFAULT_KNOWN_NON_SCIENTIFIC_ARCHETYPES
    names = {
        str(k)
        for k in profiles
        if isinstance(k, str) and k and k != SCIENTIFIC_NATIVE_ARCHETYPE
    }
    return frozenset(names | set(DEFAULT_KNOWN_NON_SCIENTIFIC_ARCHETYPES))


def _check_hidden_python_subprocess(
    snapshot_root: Path,
    snapshot: Mapping[str, Any],
    runtime_contract: Mapping[str, Any],
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    check_name = "hidden_python_subprocess"
    violations: list[dict[str, Any]] = []

    scientific_engine = runtime_contract.get("scientific_engine")
    host_fallback = runtime_contract.get("host_fallback")
    enforced = scientific_engine == "rust-only" or host_fallback is False
    if not enforced:
        return (
            "unrun",
            {"status": "not_applicable", "files_scanned": 0, "violation_count": 0},
            violations,
        )

    allow_subprocesses = False
    if "allow_native_subprocesses" in snapshot:
        allow_subprocesses = require_bool(
            snapshot["allow_native_subprocesses"], "allow_native_subprocesses"
        )

    oracle_dirs: set[Path] = set()
    raw_oracle_paths = snapshot.get("isolated_oracle_paths", [])
    if not isinstance(raw_oracle_paths, list):
        raise PolicyValidationError("isolated_oracle_paths: expected_list")
    for idx, entry in enumerate(raw_oracle_paths):
        oracle_dirs.add(_safe_rel_path(snapshot_root, entry, f"isolated_oracle_paths[{idx}]"))

    scan_roots: list[Path] = []
    if "native_source_paths" in snapshot:
        raw_paths = snapshot["native_source_paths"]
        if not isinstance(raw_paths, list):
            raise PolicyValidationError("native_source_paths: expected_list")
        for idx, entry in enumerate(raw_paths):
            scan_roots.append(_safe_rel_path(snapshot_root, entry, f"native_source_paths[{idx}]"))
    else:
        for default_name in DEFAULT_NATIVE_SOURCE_ROOTS:
            candidate = snapshot_root / default_name
            if candidate.is_symlink():
                violations.append(
                    _violation(
                        "UNSAFE_PATH",
                        check_name,
                        "Symlink encountered in default native source directory.",
                        path=default_name,
                    )
                )
            elif candidate.exists():
                scan_roots.append(candidate)

    root_resolved = snapshot_root.resolve()
    files_to_scan: list[Path] = []
    seen_files: set[Path] = set()
    for scan_root in scan_roots:
        for file_path in _iter_safe_files(snapshot_root, scan_root, violations, check_name):
            if file_path.suffix.lower() not in NATIVE_SOURCE_SUFFIXES:
                continue
            if any(
                file_path == odir or odir in file_path.parents
                for odir in oracle_dirs
            ):
                continue
            if file_path not in seen_files:
                seen_files.add(file_path)
                files_to_scan.append(file_path)

    if not files_to_scan and not violations:
        violations.append(
            _violation(
                "MISSING_NATIVE_SOURCES",
                check_name,
                "Native-only runtime contract requires readable native source files to audit.",
            )
        )
        return (
            "unknown",
            {"status": "fail", "files_scanned": 0, "violation_count": len(violations)},
            violations,
        )

    for file_path in files_to_scan:
        rel_str = str(file_path.relative_to(root_resolved))
        try:
            raw_text = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            violations.append(
                _violation(
                    "UNREADABLE_NATIVE_SOURCE",
                    check_name,
                    "Native source file could not be read as UTF-8.",
                    path=rel_str,
                )
            )
            continue

        stripped = _strip_c_rust_comments(raw_text)
        has_pyo3 = PYO3_MARKER_RE.search(stripped) is not None

        # 1. Inspect Rust Command::new(...) calls
        for match in RUST_COMMAND_NEW_RE.finditer(stripped):
            arg_expr = match.group(1)
            line_no = stripped.count("\n", 0, match.start()) + 1
            literals = QUOTED_LITERAL_RE.findall(arg_expr)
            window = stripped[match.start() : min(len(stripped), match.end() + 260)]

            is_python_target = any(PYTHON_EXECUTABLES_RE.search(lit) for lit in literals) or (
                ENV_PYTHON_RE.search(arg_expr) is not None
            )
            is_shell_python = any(SHELL_EXECUTABLES_RE.search(lit) for lit in literals) and (
                PYTHON_TOKEN_IN_SHELL_RE.search(window) is not None
            )

            if is_python_target or is_shell_python:
                violations.append(
                    _violation(
                        "HIDDEN_PYTHON_SUBPROCESS",
                        check_name,
                        "Hidden Python or Python-tooling subprocess invocation detected in native execution path.",
                        path=rel_str,
                        detail={"line": line_no, "via_shell": bool(is_shell_python)},
                    )
                )
            elif not allow_subprocesses:
                violations.append(
                    _violation(
                        "UNDECLARED_SUBPROCESS_BRIDGE",
                        check_name,
                        "Undeclared subprocess invocation detected in native-only execution path.",
                        path=rel_str,
                        detail={"line": line_no},
                    )
                )

        # 2. Inspect C/C++ shell-out calls in native sources
        if file_path.suffix.lower() != ".rs":
            for match in C_SHELL_CALL_RE.finditer(stripped):
                arg_expr = match.group(1)
                line_no = stripped.count("\n", 0, match.start()) + 1
                literals = QUOTED_LITERAL_RE.findall(arg_expr)
                if any(
                    PYTHON_EXECUTABLES_RE.search(lit) or PYTHON_TOKEN_IN_SHELL_RE.search(lit)
                    for lit in literals
                ):
                    violations.append(
                        _violation(
                            "HIDDEN_PYTHON_SUBPROCESS",
                            check_name,
                            "Hidden Python subprocess invocation detected in native C/C++ source.",
                            path=rel_str,
                            detail={"line": line_no},
                        )
                    )
                elif not allow_subprocesses:
                    violations.append(
                        _violation(
                            "UNDECLARED_SUBPROCESS_BRIDGE",
                            check_name,
                            "Undeclared subprocess bridge detected in native C/C++ source.",
                            path=rel_str,
                            detail={"line": line_no},
                        )
                    )

        # 3. Inspect PyO3 fallback shell-out or forbidden runtime imports in Rust
        if has_pyo3:
            for match in PYO3_FORBIDDEN_CALL_RE.finditer(stripped):
                line_no = stripped.count("\n", 0, match.start()) + 1
                violations.append(
                    _violation(
                        "PYO3_FALLBACK_SHELLOUT",
                        check_name,
                        "PyO3 fallback shell-out or forbidden host-runtime dispatch detected in native code.",
                        path=rel_str,
                        detail={"line": line_no},
                    )
                )

    state = "fail" if violations else "pass"
    return (
        state,
        {
            "status": state,
            "files_scanned": len(files_to_scan),
            "violation_count": len(violations),
        },
        violations,
    )


def _parse_pep508_name_and_extras(spec: str) -> tuple[str | None, list[str]]:
    cleaned = spec.split(";", 1)[0].strip()
    if not cleaned or cleaned.startswith("#"):
        return None, []
    match = PEP508_REQ_RE.match(cleaned)
    if not match:
        return None, []
    pkg = _normalize_pkg_name(match.group(1))
    extras_raw = match.group(2) or ""
    extras = [_normalize_pkg_name(e) for e in extras_raw.split(",") if e.strip()]
    return pkg, extras


def _check_unsupported_tabular_dependencies(
    snapshot_root: Path,
    snapshot: Mapping[str, Any],
    runtime_contract: Mapping[str, Any],
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    check_name = "unsupported_tabular_dependencies"
    violations: list[dict[str, Any]] = []

    raw_forbidden = runtime_contract.get("unsupported_runtime_packages", [])
    if not isinstance(raw_forbidden, list):
        raise PolicyValidationError("runtime_contract.unsupported_runtime_packages: expected_list")
    forbidden = frozenset(
        _normalize_pkg_name(require_nonempty_str(p, "unsupported_runtime_packages"))
        for p in raw_forbidden
    )
    if not forbidden:
        return (
            "unrun",
            {
                "status": "not_applicable",
                "manifests_scanned": 0,
                "forbidden_packages": [],
                "violation_count": 0,
            },
            violations,
        )

    raw_oracle_extras = snapshot.get("isolated_oracle_extras", [])
    if not isinstance(raw_oracle_extras, list):
        raise PolicyValidationError("isolated_oracle_extras: expected_list")
    isolated_oracle_extras = frozenset(
        _normalize_pkg_name(require_nonempty_str(e, "isolated_oracle_extras"))
        for e in raw_oracle_extras
    )

    raw_oracle_files = snapshot.get("isolated_oracle_files", [])
    if not isinstance(raw_oracle_files, list):
        raise PolicyValidationError("isolated_oracle_files: expected_list")
    isolated_oracle_files = {
        _safe_rel_path(snapshot_root, f, f"isolated_oracle_files[{idx}]")
        for idx, f in enumerate(raw_oracle_files)
    }

    root_resolved = snapshot_root.resolve()
    manifests_scanned = 0
    project_name_norm: str | None = None
    supported_extras_from_pyproject: set[str] = set()

    # 1. Inspect pyproject.toml
    pyproject_path = snapshot_root / "pyproject.toml"
    if pyproject_path.is_symlink():
        violations.append(
            _violation(
                "UNSAFE_PATH",
                check_name,
                "pyproject.toml must not be a symlink.",
                path="pyproject.toml",
            )
        )
    elif pyproject_path.is_file():
        manifests_scanned += 1
        try:
            pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            violations.append(
                _violation(
                    "MALFORMED_DEPENDENCY_MANIFEST",
                    check_name,
                    "Failed to parse pyproject.toml as valid TOML.",
                    path="pyproject.toml",
                )
            )
            pyproject = {}

        project = pyproject.get("project", {})
        if isinstance(project, dict):
            if isinstance(project.get("name"), str) and project["name"].strip():
                project_name_norm = _normalize_pkg_name(project["name"])
            base_deps = project.get("dependencies", [])
            if isinstance(base_deps, list):
                for spec in base_deps:
                    if not isinstance(spec, str):
                        continue
                    pkg, _ = _parse_pep508_name_and_extras(spec)
                    if pkg in forbidden:
                        violations.append(
                            _violation(
                                "UNSUPPORTED_TABULAR_DEPENDENCY",
                                check_name,
                                f"Forbidden runtime dependency '{pkg}' declared in [project.dependencies].",
                                path="pyproject.toml",
                                detail={"package": pkg, "section": "project.dependencies"},
                            )
                        )

            opt_deps = project.get("optional-dependencies", {})
            if isinstance(opt_deps, dict):
                norm_opt: dict[str, list[str]] = {}
                for extra_key, specs in opt_deps.items():
                    if isinstance(extra_key, str) and isinstance(specs, list):
                        norm_opt[_normalize_pkg_name(extra_key)] = [
                            s for s in specs if isinstance(s, str)
                        ]

                if "supported_extras" in snapshot:
                    raw_sup = snapshot["supported_extras"]
                    if not isinstance(raw_sup, list):
                        raise PolicyValidationError("supported_extras: expected_list")
                    supported_extras = {
                        _normalize_pkg_name(require_nonempty_str(e, "supported_extras"))
                        for e in raw_sup
                    }
                else:
                    supported_extras = {
                        e for e in norm_opt if e not in isolated_oracle_extras
                    }
                supported_extras_from_pyproject = set(supported_extras)

                # Resolve direct and transitive intra-package extra inclusions via BFS
                for extra in sorted(supported_extras):
                    if extra not in norm_opt:
                        continue
                    queue: deque[tuple[str, list[str]]] = deque([(extra, [f"extra:{extra}"])])
                    visited_extras: set[str] = {extra}
                    while queue:
                        cur_extra, chain = queue.popleft()
                        for spec in norm_opt.get(cur_extra, []):
                            pkg, ref_extras = _parse_pep508_name_and_extras(spec)
                            if pkg is None:
                                continue
                            if pkg in forbidden:
                                code = (
                                    "UNSUPPORTED_TABULAR_DEPENDENCY"
                                    if len(chain) == 1
                                    else "UNSUPPORTED_TRANSITIVE_EXTRA"
                                )
                                violations.append(
                                    _violation(
                                        code,
                                        check_name,
                                        f"Forbidden package '{pkg}' reachable from supported extra '{extra}'.",
                                        path="pyproject.toml",
                                        detail={
                                            "package": pkg,
                                            "extra": extra,
                                            "chain": chain + [pkg],
                                        },
                                    )
                                )
                            if project_name_norm and pkg == project_name_norm:
                                for sub_extra in ref_extras:
                                    if sub_extra not in visited_extras and sub_extra in norm_opt:
                                        visited_extras.add(sub_extra)
                                        queue.append((sub_extra, chain + [f"extra:{sub_extra}"]))

    # 2. Inspect uv.lock for transitive dependency chains
    uv_lock_path = snapshot_root / "uv.lock"
    if uv_lock_path.is_symlink():
        violations.append(
            _violation(
                "UNSAFE_PATH",
                check_name,
                "uv.lock must not be a symlink.",
                path="uv.lock",
            )
        )
    elif uv_lock_path.is_file():
        manifests_scanned += 1
        try:
            lock_data = tomllib.loads(uv_lock_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            violations.append(
                _violation(
                    "MALFORMED_DEPENDENCY_MANIFEST",
                    check_name,
                    "Failed to parse uv.lock as valid TOML.",
                    path="uv.lock",
                )
            )
            lock_data = {}

        packages = lock_data.get("package", [])
        if isinstance(packages, list):
            pkg_entries: dict[str, list[dict[str, Any]]] = {}
            root_pkgs: set[str] = set()
            for entry in packages:
                if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                    continue
                pname = _normalize_pkg_name(entry["name"])
                pkg_entries.setdefault(pname, []).append(entry)
                src = entry.get("source")
                if isinstance(src, dict) and (
                    src.get("virtual") == "." or src.get("editable") == "."
                ):
                    root_pkgs.add(pname)
            if project_name_norm and project_name_norm in pkg_entries:
                root_pkgs.add(project_name_norm)

            def _extract_dep_targets(dep_list: Any) -> list[tuple[str, str | None]]:
                targets: list[tuple[str, str | None]] = []
                if not isinstance(dep_list, list):
                    return targets
                for item in dep_list:
                    if isinstance(item, dict) and isinstance(item.get("name"), str):
                        tname = _normalize_pkg_name(item["name"])
                        extra_val = item.get("extra")
                        textra = _normalize_pkg_name(extra_val) if isinstance(extra_val, str) else None
                        targets.append((tname, textra))
                    elif isinstance(item, str):
                        tname, _ = _parse_pep508_name_and_extras(item)
                        if tname:
                            targets.append((tname, None))
                return targets

            if root_pkgs:
                queue_lock: deque[tuple[str, str | None, list[str]]] = deque()
                visited_lock: set[tuple[str, str | None]] = set()
                for rpkg in sorted(root_pkgs):
                    queue_lock.append((rpkg, None, [rpkg]))
                    visited_lock.add((rpkg, None))
                    for entry in pkg_entries.get(rpkg, []):
                        opt_map = entry.get("optional-dependencies", {})
                        if isinstance(opt_map, dict):
                            for extra_name in sorted(opt_map):
                                if not isinstance(extra_name, str):
                                    continue
                                extra_norm = _normalize_pkg_name(extra_name)
                                if extra_norm in isolated_oracle_extras:
                                    continue
                                if (
                                    "supported_extras" in snapshot
                                    and extra_norm not in supported_extras_from_pyproject
                                ):
                                    continue
                                node = (rpkg, extra_norm)
                                if node not in visited_lock:
                                    visited_lock.add(node)
                                    queue_lock.append((rpkg, extra_norm, [f"{rpkg}[{extra_norm}]"]))

                reported_forbidden: set[tuple[str, tuple[str, ...]]] = set()
                while queue_lock:
                    cur_pkg, cur_extra, chain = queue_lock.popleft()
                    for entry in pkg_entries.get(cur_pkg, []):
                        if cur_extra is None:
                            edges = _extract_dep_targets(entry.get("dependencies", []))
                        else:
                            opt_map = entry.get("optional-dependencies", {})
                            edges = _extract_dep_targets(
                                opt_map.get(cur_extra, []) if isinstance(opt_map, dict) else []
                            )
                        for dep_name, dep_extra in edges:
                            next_chain = chain + (
                                [f"{dep_name}[{dep_extra}]"] if dep_extra else [dep_name]
                            )
                            if dep_name in forbidden:
                                key = (dep_name, tuple(next_chain))
                                if key not in reported_forbidden:
                                    reported_forbidden.add(key)
                                    violations.append(
                                        _violation(
                                            "UNSUPPORTED_TRANSITIVE_EXTRA",
                                            check_name,
                                            f"Forbidden package '{dep_name}' reached transitively in uv.lock.",
                                            path="uv.lock",
                                            detail={
                                                "package": dep_name,
                                                "chain": next_chain,
                                            },
                                        )
                                    )
                            next_node = (dep_name, dep_extra)
                            if next_node not in visited_lock:
                                visited_lock.add(next_node)
                                queue_lock.append((dep_name, dep_extra, next_chain))
            else:
                for pname in sorted(pkg_entries):
                    if pname in forbidden:
                        violations.append(
                            _violation(
                                "UNSUPPORTED_TRANSITIVE_EXTRA",
                                check_name,
                                f"Forbidden package '{pname}' present in uv.lock without isolated oracle boundary.",
                                path="uv.lock",
                                detail={"package": pname},
                            )
                        )

    # 3. Inspect requirements*.txt files (following -r / --requirement safely)
    req_files: list[Path] = []
    if "dependency_manifests" in snapshot:
        raw_dm = snapshot["dependency_manifests"]
        if not isinstance(raw_dm, list):
            raise PolicyValidationError("dependency_manifests: expected_list")
        for idx, rel in enumerate(raw_dm):
            p = _safe_rel_path(snapshot_root, rel, f"dependency_manifests[{idx}]")
            if p.name.endswith(".txt"):
                req_files.append(p)
    else:
        for child in sorted(snapshot_root.iterdir()):
            if child.name.startswith("requirements") and child.name.endswith(".txt"):
                if child.is_symlink():
                    violations.append(
                        _violation(
                            "UNSAFE_PATH",
                            check_name,
                            "Requirements manifest must not be a symlink.",
                            path=child.name,
                        )
                    )
                elif child.is_file() and child.resolve() not in isolated_oracle_files:
                    req_files.append(child.resolve())

    counted_req_files: set[Path] = set()
    seen_req_violations: set[tuple[str, str, int, tuple[str, ...]]] = set()

    def _scan_requirements_file(
        req_path: Path, trail: list[str], active_chain: frozenset[Path]
    ) -> None:
        nonlocal manifests_scanned
        if req_path in active_chain:
            return
        next_active = active_chain | {req_path}
        rel_str = str(req_path.relative_to(root_resolved))
        if req_path not in counted_req_files:
            counted_req_files.add(req_path)
            manifests_scanned += 1
        try:
            lines = req_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            violations.append(
                _violation(
                    "MALFORMED_DEPENDENCY_MANIFEST",
                    check_name,
                    "Requirements manifest could not be read as UTF-8.",
                    path=rel_str,
                )
            )
            return
        for line_no, raw_line in enumerate(lines, 1):
            line = raw_line.split("#", 1)[0].strip()
            if not line:
                continue
            if line.startswith(("-r ", "--requirement ")):
                inc_raw = line.split(None, 1)[1].strip()
                if not inc_raw or inc_raw.startswith(("/", "\\")) or ".." in Path(inc_raw).parts:
                    raise PolicyValidationError(f"requirements_include:{rel_str}:{line_no}: unsafe_path")
                inc_rel = str((req_path.parent / inc_raw).relative_to(root_resolved))
                inc_path = _safe_rel_path(
                    snapshot_root, inc_rel, f"requirements_include:{rel_str}:{line_no}"
                )
                if not inc_path.is_file():
                    violations.append(
                        _violation(
                            "MALFORMED_DEPENDENCY_MANIFEST",
                            check_name,
                            "Included requirements file does not exist.",
                            path=rel_str,
                            detail={"line": line_no, "include": inc_raw},
                        )
                    )
                    continue
                _scan_requirements_file(
                    inc_path, trail + [str(inc_path.relative_to(root_resolved))], next_active
                )
                continue
            if line.startswith("-"):
                continue
            pkg, _ = _parse_pep508_name_and_extras(line)
            if pkg in forbidden:
                code = (
                    "UNSUPPORTED_TABULAR_DEPENDENCY"
                    if len(trail) == 1
                    else "UNSUPPORTED_TRANSITIVE_EXTRA"
                )
                full_chain = trail + [pkg]
                dedup_key = (code, rel_str, line_no, tuple(full_chain))
                if dedup_key not in seen_req_violations:
                    seen_req_violations.add(dedup_key)
                    violations.append(
                        _violation(
                            code,
                            check_name,
                            f"Forbidden package '{pkg}' found in supported requirements manifest.",
                            path=rel_str,
                            detail={"package": pkg, "line": line_no, "chain": full_chain},
                        )
                    )

    for rf in req_files:
        if rf.is_file():
            rel_str = str(rf.relative_to(root_resolved))
            _scan_requirements_file(rf, [rel_str], frozenset())

    if manifests_scanned == 0 and not violations:
        violations.append(
            _violation(
                "MISSING_DEPENDENCY_MANIFESTS",
                check_name,
                "Supported dependency manifests or lockfiles are required to verify Polars/Arrow-only boundary.",
            )
        )
        return (
            "unknown",
            {
                "status": "fail",
                "manifests_scanned": 0,
                "forbidden_packages": sorted(forbidden),
                "violation_count": len(violations),
            },
            violations,
        )

    state = "fail" if violations else "pass"
    return (
        state,
        {
            "status": state,
            "manifests_scanned": manifests_scanned,
            "forbidden_packages": sorted(forbidden),
            "violation_count": len(violations),
        },
        violations,
    )


def _has_binary_magic(header: bytes) -> bool:
    return any(header.startswith(prefix) for prefix in BINARY_MAGIC_PREFIXES)


def _check_native_binary_artifacts(
    snapshot_root: Path,
    snapshot: Mapping[str, Any],
    runtime_contract: Mapping[str, Any],
    source_revision: str,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    check_name = "native_binary_artifacts"
    violations: list[dict[str, Any]] = []

    central_requires_native = runtime_contract.get("scientific_engine") == "rust-only"
    require_native = central_requires_native
    if "require_native_artifacts" in snapshot:
        requested_native = require_bool(
            snapshot["require_native_artifacts"], "require_native_artifacts"
        )
        if central_requires_native and not requested_native:
            violations.append(
                _violation(
                    "RUNTIME_CONTRACT_OVERRIDE_WEAKENED",
                    check_name,
                    "Consumer snapshot cannot disable require_native_artifacts when central policy requires rust-only execution.",
                    detail={"field": "require_native_artifacts"},
                )
            )
            require_native = True
        else:
            require_native = requested_native

    if not require_native:
        return (
            "unrun",
            {"status": "not_applicable", "artifacts_checked": 0, "violation_count": 0},
            violations,
        )

    raw_artifacts = snapshot.get("native_artifacts")
    if not isinstance(raw_artifacts, list) or not raw_artifacts:
        violations.append(
            _violation(
                "ABSENT_NATIVE_BINARY",
                check_name,
                "Native-runtime consumer requires at least one declared built Rust/native binary or extension artifact.",
            )
        )
        return (
            "fail",
            {"status": "fail", "artifacts_checked": 0, "violation_count": len(violations)},
            violations,
        )

    root_resolved = snapshot_root.resolve()
    checked = 0
    for idx, entry in enumerate(raw_artifacts):
        if not isinstance(entry, Mapping):
            raise PolicyValidationError(f"native_artifacts[{idx}]: expected_object")
        kind = require_nonempty_str(entry.get("kind"), f"native_artifacts[{idx}].kind")
        if kind not in VALID_ARTIFACT_KINDS:
            raise PolicyValidationError(f"native_artifacts[{idx}].kind: invalid_artifact_kind")
        rel_path_str = require_nonempty_str(entry.get("path"), f"native_artifacts[{idx}].path")
        artifact_path = _safe_rel_path(snapshot_root, rel_path_str, f"native_artifacts[{idx}].path")
        verify_header = True
        if "verify_binary_header" in entry:
            verify_header = require_bool(
                entry["verify_binary_header"], f"native_artifacts[{idx}].verify_binary_header"
            )
        expected_sha256: str | None = None
        if "sha256" in entry and entry["sha256"] is not None:
            raw_sha = require_nonempty_str(entry["sha256"], f"native_artifacts[{idx}].sha256")
            if HEX_SHA256_RE.fullmatch(raw_sha) is None:
                raise PolicyValidationError(f"native_artifacts[{idx}].sha256: invalid_sha256")
            expected_sha256 = raw_sha

        checked += 1
        rel_display = str(artifact_path.relative_to(root_resolved))
        missing_code = (
            "ABSENT_NATIVE_BINARY" if kind == "native_binary" else "MISSING_NATIVE_EXTENSION"
        )
        if not artifact_path.is_file():
            violations.append(
                _violation(
                    missing_code,
                    check_name,
                    f"Required {kind} artifact is absent from consumer snapshot.",
                    path=rel_display,
                    detail={"kind": kind},
                )
            )
            continue

        data = artifact_path.read_bytes()
        if not data:
            violations.append(
                _violation(
                    "EMPTY_NATIVE_ARTIFACT",
                    check_name,
                    f"Required {kind} artifact is empty (0 bytes).",
                    path=rel_display,
                    detail={"kind": kind},
                )
            )
            continue

        if verify_header:
            if artifact_path.suffix.lower() == ".py" or not _has_binary_magic(data[:8]):
                violations.append(
                    _violation(
                        "INVALID_NATIVE_ARTIFACT",
                        check_name,
                        f"Required {kind} artifact lacks a valid compiled binary header.",
                        path=rel_display,
                        detail={"kind": kind},
                    )
                )
                continue

        if expected_sha256 is not None:
            actual_sha256 = hashlib.sha256(data).hexdigest()
            if actual_sha256 != expected_sha256:
                violations.append(
                    _violation(
                        "INVALID_ARTIFACT_DIGEST",
                        check_name,
                        f"Required {kind} artifact SHA-256 digest does not match declared receipt.",
                        path=rel_display,
                        detail={
                            "kind": kind,
                            "expected_sha256": expected_sha256,
                            "actual_sha256": actual_sha256,
                        },
                    )
                )

    # Validate optional native execution receipt (unrun never becomes pass)
    native_exec_state = "unrun"
    receipt = snapshot.get("native_execution_receipt")
    if receipt is not None:
        if not isinstance(receipt, Mapping):
            raise PolicyValidationError("native_execution_receipt: expected_object")
        receipt_rev = require_hex_sha40(
            receipt.get("source_revision"),
            "native_execution_receipt.source_revision",
            reject_all_zero=True,
        )
        if receipt_rev != source_revision:
            violations.append(
                _violation(
                    "STALE_RECEIPT_REVISION",
                    check_name,
                    "Native execution receipt source_revision does not match snapshot source_revision.",
                    detail={
                        "snapshot_revision": source_revision,
                        "receipt_revision": receipt_rev,
                    },
                )
            )
        python_absent = require_bool(
            receipt.get("python_absent"), "native_execution_receipt.python_absent"
        )
        host_fallback_observed = require_bool(
            receipt.get("host_fallback_observed"),
            "native_execution_receipt.host_fallback_observed",
        )
        if not python_absent or host_fallback_observed:
            violations.append(
                _violation(
                    "NATIVE_EXECUTION_CONTRACT_VIOLATION",
                    check_name,
                    "Native execution receipt did not confirm Python-absent execution without host fallback.",
                    detail={
                        "python_absent": python_absent,
                        "host_fallback_observed": host_fallback_observed,
                    },
                )
            )
        gates = receipt.get("gates")
        if not isinstance(gates, Mapping) or not gates:
            violations.append(
                _violation(
                    "UNCLOSED_NATIVE_EXECUTION_GATE",
                    check_name,
                    "Native execution receipt must include a non-empty gates mapping closing native_binary_executed and no_host_fallback.",
                )
            )
        else:
            try:
                assert_closed_gate_prerequisites(
                    gates,
                    required_gates=("native_binary_executed", "no_host_fallback"),
                )
            except PolicyValidationError as exc:
                violations.append(
                    _violation(
                        "UNCLOSED_NATIVE_EXECUTION_GATE",
                        check_name,
                        f"Native execution receipt gate prerequisite not closed ({exc}).",
                    )
                )
        if not violations:
            native_exec_state = "pass"

    if violations:
        native_exec_state = "fail"

    check_status = "fail" if violations else "pass"
    return (
        native_exec_state,
        {
            "status": check_status,
            "artifacts_checked": checked,
            "violation_count": len(violations),
        },
        violations,
    )


def _build_policy_graph(
    policy: Mapping[str, Any],
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Build directed ownership graph (consumer -> providers) and repo->capability map."""
    raw_caps = policy.get("capabilities")
    if not isinstance(raw_caps, Mapping) or not raw_caps:
        raise PolicyValidationError("policy.capabilities: expected_nonempty_mapping")

    nodes: dict[str, dict[str, Any]] = {}
    repo_to_cap: dict[str, str] = {}

    for name, item in CANONICAL_ATLAS_CAPABILITIES.items():
        nodes[name] = {
            "kind": item["kind"],
            "repository": item["repository"],
            "providers": list(item["providers"]),
        }
        repo_to_cap[item["repository"].lower()] = name

    for name, item in raw_caps.items():
        if not isinstance(name, str) or not isinstance(item, Mapping):
            raise PolicyValidationError("policy.capabilities: invalid_capability_entry")
        kind = require_nonempty_str(item.get("kind"), f"policy.capabilities.{name}.kind")
        repo = require_nonempty_str(item.get("repository"), f"policy.capabilities.{name}.repository")
        providers = item.get("providers")
        if not isinstance(providers, list) or any(not isinstance(p, str) for p in providers):
            raise PolicyValidationError(f"policy.capabilities.{name}.providers: expected_str_list")
        merged_providers = list(providers)
        for extra_p in DEFAULT_DATA_FLOW_PROVIDERS.get(name, ()):
            if extra_p not in merged_providers:
                merged_providers.append(extra_p)
        nodes[name] = {
            "kind": kind,
            "repository": repo,
            "providers": merged_providers,
            "source_revision": item.get("source_revision"),
        }
        repo_to_cap[repo.lower()] = name

    adapters = policy.get("planned_adapters", [])
    if not isinstance(adapters, list):
        raise PolicyValidationError("policy.planned_adapters: expected_list")
    for idx, adapter in enumerate(adapters):
        if not isinstance(adapter, Mapping):
            raise PolicyValidationError(f"policy.planned_adapters[{idx}]: expected_object")
        consumer = require_nonempty_str(
            adapter.get("consumer"), f"policy.planned_adapters[{idx}].consumer"
        )
        provider = require_nonempty_str(
            adapter.get("provider"), f"policy.planned_adapters[{idx}].provider"
        )
        if consumer not in nodes or provider not in nodes:
            raise PolicyValidationError(f"policy.planned_adapters[{idx}]: unknown_capability")
        if provider not in nodes[consumer]["providers"]:
            nodes[consumer]["providers"].append(provider)

    return nodes, repo_to_cap


def _resolve_accepted_pins(
    policy: Mapping[str, Any],
    snapshot: Mapping[str, Any],
    external_accepted_pins: Mapping[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    """Combine accepted provider revision pins from policy, external file, and snapshot."""
    accepted: dict[str, dict[str, Any]] = {}

    def _merge_entry(provider: str, spec: Any, source_label: str) -> None:
        if isinstance(spec, str):
            rev = require_hex_sha40(spec, f"{source_label}.{provider}", reject_all_zero=True)
            accepted[provider] = {"accepted_revision": rev, "superseded_revisions": set()}
            return
        if not isinstance(spec, Mapping):
            raise PolicyValidationError(f"{source_label}.{provider}: expected_sha_or_mapping")
        rev = require_hex_sha40(
            spec.get("accepted_revision"),
            f"{source_label}.{provider}.accepted_revision",
            reject_all_zero=True,
        )
        raw_sup = spec.get("superseded_revisions", [])
        if not isinstance(raw_sup, list):
            raise PolicyValidationError(
                f"{source_label}.{provider}.superseded_revisions: expected_list"
            )
        sup_set = {
            require_hex_sha40(
                item,
                f"{source_label}.{provider}.superseded_revisions[{i}]",
                reject_all_zero=True,
            )
            for i, item in enumerate(raw_sup)
        }
        accepted[provider] = {"accepted_revision": rev, "superseded_revisions": sup_set}

    for cap_name, cap_data in policy.get("capabilities", {}).items():
        if isinstance(cap_data, Mapping) and isinstance(cap_data.get("source_revision"), str):
            try:
                rev = require_hex_sha40(
                    cap_data["source_revision"],
                    f"policy.capabilities.{cap_name}.source_revision",
                    reject_all_zero=True,
                )
                accepted[cap_name] = {"accepted_revision": rev, "superseded_revisions": set()}
            except PolicyValidationError:
                pass

    snap_accepted = snapshot.get("accepted_provider_pins")
    if snap_accepted is not None:
        if not isinstance(snap_accepted, Mapping):
            raise PolicyValidationError("accepted_provider_pins: expected_mapping")
        for provider, spec in snap_accepted.items():
            pname = require_nonempty_str(provider, "accepted_provider_pins.key")
            _merge_entry(pname, spec, "accepted_provider_pins")

    if external_accepted_pins is not None:
        raw_pins = external_accepted_pins.get("providers", external_accepted_pins)
        if not isinstance(raw_pins, Mapping):
            raise PolicyValidationError("external_accepted_pins: expected_mapping")
        for provider, spec in raw_pins.items():
            pname = require_nonempty_str(provider, "external_accepted_pins.key")
            _merge_entry(pname, spec, "external_accepted_pins")

    return accepted


def _check_provider_pins_and_graph(
    snapshot_root: Path,
    snapshot: Mapping[str, Any],
    policy: Mapping[str, Any],
    capability: str,
    source_revision: str,
    external_accepted_pins: Mapping[str, Any] | None,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    check_name = "provider_pins_and_graph"
    violations: list[dict[str, Any]] = []

    nodes, repo_to_cap = _build_policy_graph(policy)
    accepted_pins = _resolve_accepted_pins(policy, snapshot, external_accepted_pins)

    if capability not in nodes:
        violations.append(
            _violation(
                "UNKNOWN_PROVIDER_CAPABILITY",
                check_name,
                f"Consumer capability '{capability}' is not declared in central policy graph.",
                detail={"capability": capability},
            )
        )
        return (
            "fail",
            {
                "status": "fail",
                "pins_checked": 0,
                "graph_edges_checked": 0,
                "violation_count": len(violations),
            },
            violations,
        )

    declared_providers: list[str] = []
    raw_providers = snapshot.get("providers", [])
    if not isinstance(raw_providers, list):
        raise PolicyValidationError("providers: expected_list")
    for idx, prov in enumerate(raw_providers):
        declared_providers.append(require_nonempty_str(prov, f"providers[{idx}]"))

    raw_pins = snapshot.get("provider_pins", [])
    if not isinstance(raw_pins, list):
        raise PolicyValidationError("provider_pins: expected_list")

    pins_checked = 0
    pinned_providers: set[str] = set()
    for idx, pin_entry in enumerate(raw_pins):
        if not isinstance(pin_entry, Mapping):
            raise PolicyValidationError(f"provider_pins[{idx}]: expected_object")
        provider = require_nonempty_str(
            pin_entry.get("provider"), f"provider_pins[{idx}].provider"
        )
        if provider not in declared_providers:
            declared_providers.append(provider)
        pinned_providers.add(provider)
        pins_checked += 1

        if "ref" in pin_entry and pin_entry["ref"] is not None:
            try:
                require_immutable_ref(pin_entry["ref"], f"provider_pins[{idx}].ref")
            except PolicyValidationError:
                violations.append(
                    _violation(
                        "MUTABLE_PROVIDER_PIN",
                        check_name,
                        f"Provider '{provider}' uses a mutable or invalid reference pin.",
                        detail={"provider": provider},
                    )
                )

        raw_rev = pin_entry.get("revision")
        try:
            pinned_rev = require_hex_sha40(
                raw_rev, f"provider_pins[{idx}].revision", reject_all_zero=True
            )
        except PolicyValidationError:
            violations.append(
                _violation(
                    "MUTABLE_PROVIDER_PIN",
                    check_name,
                    f"Provider '{provider}' must pin an exact 40-hex immutable commit SHA.",
                    detail={"provider": provider},
                )
            )
            continue

        if provider in accepted_pins:
            acc = accepted_pins[provider]
            expected_rev = acc["accepted_revision"]
            if pinned_rev != expected_rev:
                if pinned_rev in acc["superseded_revisions"]:
                    violations.append(
                        _violation(
                            "STALE_PROVIDER_PIN",
                            check_name,
                            f"Provider '{provider}' pins a superseded stale revision.",
                            detail={
                                "provider": provider,
                                "pinned_revision": pinned_rev,
                                "accepted_revision": expected_rev,
                            },
                        )
                    )
                else:
                    violations.append(
                        _violation(
                            "WRONG_REVISION_PROVIDER_PIN",
                            check_name,
                            f"Provider '{provider}' pins a revision that does not match the accepted provider pin.",
                            detail={
                                "provider": provider,
                                "pinned_revision": pinned_rev,
                                "accepted_revision": expected_rev,
                            },
                        )
                    )
        else:
            violations.append(
                _violation(
                    "UNQUALIFIED_PROVIDER_PIN",
                    check_name,
                    f"Provider '{provider}' has no accepted provider pin on record.",
                    detail={"provider": provider, "pinned_revision": pinned_rev},
                )
            )

    # Scan Cargo.toml for git-pinned ecosystem provider references
    cargo_toml = snapshot_root / "Cargo.toml"
    if cargo_toml.is_symlink():
        violations.append(
            _violation(
                "UNSAFE_PATH",
                check_name,
                "Cargo.toml must not be a symlink.",
                path="Cargo.toml",
            )
        )
    elif cargo_toml.is_file():
        try:
            cargo_text = cargo_toml.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            cargo_text = ""
        for match in CARGO_GIT_DEP_RE.finditer(cargo_text):
            body = match.group("body")
            git_m = re.search(
                r'git\s*=\s*"https://github\.com/([^"\s]+?)(?:\.git)?"', body
            )
            if not git_m:
                continue
            repo_slug = git_m.group(1).lower()
            cap_for_repo = repo_to_cap.get(repo_slug)
            if cap_for_repo is None:
                continue
            pins_checked += 1
            pinned_providers.add(cap_for_repo)
            if cap_for_repo not in declared_providers:
                declared_providers.append(cap_for_repo)
            rev_m = re.search(r'rev\s*=\s*"([^"]+)"', body)
            branch_m = re.search(r'branch\s*=\s*"([^"]+)"', body)
            tag_m = re.search(r'tag\s*=\s*"([^"]+)"', body)
            if branch_m or tag_m or not rev_m:
                violations.append(
                    _violation(
                        "MUTABLE_PROVIDER_PIN",
                        check_name,
                        f"Cargo.toml references provider '{cap_for_repo}' without an exact immutable commit rev.",
                        path="Cargo.toml",
                        detail={"provider": cap_for_repo},
                    )
                )
                continue
            cargo_rev = rev_m.group(1)
            try:
                require_hex_sha40(cargo_rev, "Cargo.toml.rev", reject_all_zero=True)
            except PolicyValidationError:
                violations.append(
                    _violation(
                        "MUTABLE_PROVIDER_PIN",
                        check_name,
                        f"Cargo.toml provider '{cap_for_repo}' rev is not a full 40-hex commit SHA.",
                        path="Cargo.toml",
                        detail={"provider": cap_for_repo},
                    )
                )
                continue
            if cap_for_repo in accepted_pins:
                expected_rev = accepted_pins[cap_for_repo]["accepted_revision"]
                if cargo_rev != expected_rev:
                    code = (
                        "STALE_PROVIDER_PIN"
                        if cargo_rev in accepted_pins[cap_for_repo]["superseded_revisions"]
                        else "WRONG_REVISION_PROVIDER_PIN"
                    )
                    violations.append(
                        _violation(
                            code,
                            check_name,
                            f"Cargo.toml provider '{cap_for_repo}' rev does not match accepted pin.",
                            path="Cargo.toml",
                            detail={
                                "provider": cap_for_repo,
                                "pinned_revision": cargo_rev,
                                "accepted_revision": expected_rev,
                            },
                        )
                    )

    # Validate consumer receipts for stale or wrong revisions
    raw_receipts = snapshot.get("receipts", [])
    if not isinstance(raw_receipts, list):
        raise PolicyValidationError("receipts: expected_list")
    for idx, rec in enumerate(raw_receipts):
        if not isinstance(rec, Mapping):
            raise PolicyValidationError(f"receipts[{idx}]: expected_object")
        rec_rev = require_hex_sha40(
            rec.get("source_revision"),
            f"receipts[{idx}].source_revision",
            reject_all_zero=True,
        )
        if rec_rev != source_revision:
            violations.append(
                _violation(
                    "STALE_RECEIPT_REVISION",
                    check_name,
                    "Consumer receipt source_revision does not match current snapshot source_revision.",
                    detail={
                        "receipt_index": idx,
                        "snapshot_revision": source_revision,
                        "receipt_revision": rec_rev,
                    },
                )
            )
        if "provider" in rec and rec["provider"] is not None:
            rprov = require_nonempty_str(rec["provider"], f"receipts[{idx}].provider")
            rprov_rev = require_hex_sha40(
                rec.get("provider_revision"),
                f"receipts[{idx}].provider_revision",
                reject_all_zero=True,
            )
            if rprov in accepted_pins and rprov_rev != accepted_pins[rprov]["accepted_revision"]:
                code = (
                    "STALE_PROVIDER_PIN"
                    if rprov_rev in accepted_pins[rprov]["superseded_revisions"]
                    else "WRONG_REVISION_PROVIDER_PIN"
                )
                violations.append(
                    _violation(
                        code,
                        check_name,
                        f"Receipt for provider '{rprov}' references a stale or wrong provider revision.",
                        detail={
                            "provider": rprov,
                            "receipt_provider_revision": rprov_rev,
                            "accepted_revision": accepted_pins[rprov]["accepted_revision"],
                        },
                    )
                )

    # Reconcile every declared provider against validated revision pin evidence
    for prov in declared_providers:
        if prov not in pinned_providers:
            violations.append(
                _violation(
                    "MISSING_PROVIDER_PIN",
                    check_name,
                    f"Declared provider '{prov}' lacks revision pin evidence in provider_pins or Cargo.toml.",
                    detail={"consumer": capability, "provider": prov},
                )
            )

    # Merge consumer edges into directed ownership graph and check constraints
    graph_edges_checked = 0
    for prov in declared_providers:
        if prov not in nodes:
            violations.append(
                _violation(
                    "UNKNOWN_PROVIDER_CAPABILITY",
                    check_name,
                    f"Declared provider '{prov}' is not a known capability in the ownership graph.",
                    detail={"consumer": capability, "provider": prov},
                )
            )
            continue
        if prov not in nodes[capability]["providers"]:
            nodes[capability]["providers"].append(prov)

    for cname, cdata in nodes.items():
        for prov in cdata["providers"]:
            graph_edges_checked += 1
            if prov not in nodes:
                violations.append(
                    _violation(
                        "UNKNOWN_PROVIDER_CAPABILITY",
                        check_name,
                        f"Capability '{cname}' references unknown provider '{prov}'.",
                        detail={"consumer": cname, "provider": prov},
                    )
                )
                continue
            if cdata["kind"] == "library" and nodes[prov]["kind"] == "application":
                violations.append(
                    _violation(
                        "REVERSE_LIBRARY_APPLICATION_EDGE",
                        check_name,
                        f"Library '{cname}' must not depend on application '{prov}'.",
                        detail={"consumer": cname, "provider": prov},
                    )
                )

    # Deterministic DFS cycle detection across the directed ownership graph
    color: dict[str, int] = {}
    path_stack: list[str] = []
    reported_cycles: set[tuple[str, ...]] = set()

    def _dfs(node: str) -> None:
        color[node] = 1
        path_stack.append(node)
        for prov in nodes[node]["providers"]:
            if prov not in nodes:
                continue
            state = color.get(prov, 0)
            if state == 1:
                cycle_start = path_stack.index(prov)
                cycle = tuple(path_stack[cycle_start:] + [prov])
                if cycle not in reported_cycles:
                    reported_cycles.add(cycle)
                    violations.append(
                        _violation(
                            "OWNERSHIP_GRAPH_CYCLE",
                            check_name,
                            f"Circular dependency detected in directed ownership graph: {' -> '.join(cycle)}.",
                            detail={"cycle": list(cycle)},
                        )
                    )
            elif state == 0:
                _dfs(prov)
        path_stack.pop()
        color[node] = 2

    for node_name in sorted(nodes):
        if color.get(node_name, 0) == 0:
            _dfs(node_name)

    state = "fail" if violations else "pass"
    return (
        state,
        {
            "status": state,
            "pins_checked": pins_checked,
            "graph_edges_checked": graph_edges_checked,
            "violation_count": len(violations),
        },
        violations,
    )


def _check_release_evidence(
    snapshot: Mapping[str, Any],
    source_revision: str,
) -> tuple[str, list[dict[str, Any]]]:
    rel = snapshot.get("release_evidence")
    if rel is None:
        return "unrun", []
    if not isinstance(rel, Mapping):
        raise PolicyValidationError("release_evidence: expected_object")
    violations: list[dict[str, Any]] = []
    rel_rev = require_hex_sha40(
        rel.get("source_revision"), "release_evidence.source_revision", reject_all_zero=True
    )
    if rel_rev != source_revision:
        violations.append(
            _violation(
                "STALE_RECEIPT_REVISION",
                "release_evidence",
                "Release evidence source_revision does not match snapshot source_revision.",
                detail={"snapshot_revision": source_revision, "release_revision": rel_rev},
            )
        )
    gates = rel.get("gates")
    if gates is None:
        return ("fail" if violations else "unrun"), violations
    try:
        assert_closed_gate_prerequisites(
            gates,
            required_gates=("security", "build", "numerical", "consumer", "resource"),
        )
    except PolicyValidationError as exc:
        violations.append(
            _violation(
                "INVALID_RELEASE_EVIDENCE",
                "release_evidence",
                f"Release evidence qualification gates are not closed ({exc}).",
            )
        )
    return ("fail" if violations else "pass"), violations


def evaluate_consumer_snapshot(
    snapshot_target: str | Path,
    *,
    policy_path: str | Path | None = None,
    accepted_pins_path: str | Path | None = None,
    archetypes_path: str | Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Evaluate a consumer snapshot directory or manifest file in read-only mode.

    Returns ``(exit_code, report_dict)`` where exit code is:
      - ``0``: passed or not applicable (legacy/non-scientific archetype)
      - ``1``: one or more native-boundary violations found
      - ``2``: fail-closed input, schema, or safety error
    """
    base_report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "authority": AUTHORITY,
        "read_only": True,
        "runtime_acceptance_granted": False,
        "repository": None,
        "archetype": None,
        "capability": None,
        "source_revision": None,
        "applicable": False,
        "ok": False,
        "status": "error",
        "states": {
            "declared_policy": "unknown",
            "source_scan": "unrun",
            "resolved_dependency": "unrun",
            "native_execution": "unrun",
            "release_evidence": "unrun",
        },
        "checks": {},
        "violations": [],
    }

    target = Path(snapshot_target)
    if target.is_symlink():
        base_report["violations"] = [
            _violation("UNSAFE_PATH", "input", "Snapshot target must not be a symlink.")
        ]
        return 2, base_report

    if target.is_dir():
        snapshot_root = target
        manifest_path = target / "boundary-snapshot.json"
        if not manifest_path.exists():
            alt = target / "consumer-snapshot.json"
            if alt.exists():
                manifest_path = alt
    elif target.is_file():
        manifest_path = target
        snapshot_root = target.parent
    else:
        base_report["violations"] = [
            _violation("MISSING_SNAPSHOT", "input", "Consumer snapshot path does not exist.")
        ]
        return 2, base_report

    try:
        snapshot = _load_json_object(manifest_path, "snapshot")
        policy = _load_json_object(
            Path(policy_path) if policy_path is not None else DEFAULT_POLICY_PATH,
            "policy",
        )
        known_non_scientific = _load_known_non_scientific_archetypes(
            Path(archetypes_path) if archetypes_path is not None else DEFAULT_ARCHETYPES_PATH
        )
        external_pins: dict[str, Any] | None = None
        if accepted_pins_path is not None:
            external_pins = _load_json_object(Path(accepted_pins_path), "accepted_pins")

        require_nonbool_int(
            snapshot.get("schema_version"), "schema_version", minimum=1, maximum=1
        )
        repository = require_nonempty_str(snapshot.get("repository"), "repository", max_length=256)
        archetype = require_nonempty_str(snapshot.get("archetype"), "archetype", max_length=128)
        base_report["repository"] = repository
        base_report["archetype"] = archetype

        # Non-scientific / legacy archetypes remain completely unaffected.
        if archetype != SCIENTIFIC_NATIVE_ARCHETYPE:
            if archetype in known_non_scientific:
                base_report["applicable"] = False
                base_report["ok"] = True
                base_report["status"] = "not_applicable"
                base_report["states"] = {
                    "declared_policy": "not_applicable",
                    "source_scan": "unrun",
                    "resolved_dependency": "unrun",
                    "native_execution": "unrun",
                    "release_evidence": "unrun",
                }
                base_report["checks"] = {
                    "hidden_python_subprocess": {
                        "status": "not_applicable",
                        "files_scanned": 0,
                        "violation_count": 0,
                    },
                    "unsupported_tabular_dependencies": {
                        "status": "not_applicable",
                        "manifests_scanned": 0,
                        "forbidden_packages": [],
                        "violation_count": 0,
                    },
                    "native_binary_artifacts": {
                        "status": "not_applicable",
                        "artifacts_checked": 0,
                        "violation_count": 0,
                    },
                    "provider_pins_and_graph": {
                        "status": "not_applicable",
                        "pins_checked": 0,
                        "graph_edges_checked": 0,
                        "violation_count": 0,
                    },
                }
                return 0, base_report
            base_report["violations"] = [
                _violation(
                    "UNKNOWN_ARCHETYPE",
                    "declared_policy",
                    f"Unrecognized repository archetype '{archetype}'.",
                )
            ]
            return 2, base_report

        capability = require_nonempty_str(snapshot.get("capability"), "capability", max_length=128)
        source_revision = require_hex_sha40(
            snapshot.get("source_revision"), "source_revision", reject_all_zero=True
        )
        base_report["capability"] = capability
        base_report["source_revision"] = source_revision
        base_report["applicable"] = True

        policy_contracts = policy.get("runtime_contracts", {})
        if not isinstance(policy_contracts, Mapping):
            raise PolicyValidationError("policy.runtime_contracts: expected_mapping")
        central_contract: Mapping[str, Any] = policy_contracts.get(capability, {})
        if not isinstance(central_contract, Mapping):
            raise PolicyValidationError(f"policy.runtime_contracts.{capability}: expected_mapping")
        runtime_contract: dict[str, Any] = dict(central_contract)
        policy_override_violations: list[dict[str, Any]] = []

        contract_override = snapshot.get("runtime_contract")
        if contract_override is not None:
            if not isinstance(contract_override, Mapping):
                raise PolicyValidationError("runtime_contract: expected_mapping")

            for key in ("scientific_engine", "tabular_engine"):
                if key in contract_override:
                    central_val = central_contract.get(key)
                    raw_val = contract_override[key]
                    if raw_val is None:
                        if central_val is not None:
                            policy_override_violations.append(
                                _violation(
                                    "RUNTIME_CONTRACT_OVERRIDE_WEAKENED",
                                    "declared_policy",
                                    f"Consumer runtime_contract cannot clear central requirement '{key}'.",
                                    detail={"field": key, "central": central_val},
                                )
                            )
                    else:
                        override_val = require_nonempty_str(raw_val, f"runtime_contract.{key}")
                        if central_val is not None and override_val != central_val:
                            policy_override_violations.append(
                                _violation(
                                    "RUNTIME_CONTRACT_OVERRIDE_WEAKENED",
                                    "declared_policy",
                                    f"Consumer runtime_contract cannot override central '{key}' requirement.",
                                    detail={
                                        "field": key,
                                        "central": central_val,
                                        "override": override_val,
                                    },
                                )
                            )
                        elif central_val is None:
                            runtime_contract[key] = override_val

            for fb_key in ("host_fallback", "allow_host_fallback"):
                if fb_key in contract_override:
                    override_fb = require_bool(
                        contract_override[fb_key], f"runtime_contract.{fb_key}"
                    )
                    if central_contract.get("host_fallback") is False and override_fb is True:
                        policy_override_violations.append(
                            _violation(
                                "RUNTIME_CONTRACT_OVERRIDE_WEAKENED",
                                "declared_policy",
                                f"Consumer runtime_contract cannot enable {fb_key} when central policy forbids host fallback.",
                                detail={"field": fb_key, "central": False, "override": True},
                            )
                        )
                    elif fb_key == "host_fallback" and central_contract.get("host_fallback") is None:
                        runtime_contract["host_fallback"] = override_fb

            if "unsupported_runtime_packages" in contract_override:
                raw_u = contract_override["unsupported_runtime_packages"]
                if not isinstance(raw_u, list):
                    raise PolicyValidationError(
                        "runtime_contract.unsupported_runtime_packages: expected_list"
                    )
                override_pkgs = {
                    _normalize_pkg_name(
                        require_nonempty_str(
                            p, f"runtime_contract.unsupported_runtime_packages[{i}]"
                        )
                    )
                    for i, p in enumerate(raw_u)
                }
                central_raw_u = central_contract.get("unsupported_runtime_packages", [])
                central_pkgs = {
                    _normalize_pkg_name(p)
                    for p in central_raw_u
                    if isinstance(p, str) and p.strip()
                }
                removed_pkgs = sorted(central_pkgs - override_pkgs)
                if removed_pkgs:
                    policy_override_violations.append(
                        _violation(
                            "RUNTIME_CONTRACT_OVERRIDE_WEAKENED",
                            "declared_policy",
                            "Consumer runtime_contract cannot remove centrally forbidden runtime packages.",
                            detail={
                                "field": "unsupported_runtime_packages",
                                "removed_packages": removed_pkgs,
                            },
                        )
                    )
                # Preserve all central forbidden packages while permitting additive tightening.
                runtime_contract["unsupported_runtime_packages"] = sorted(
                    central_pkgs | override_pkgs
                )

        all_violations: list[dict[str, Any]] = list(policy_override_violations)

        src_state, src_summary, src_violations = _check_hidden_python_subprocess(
            snapshot_root, snapshot, runtime_contract
        )
        all_violations.extend(src_violations)

        dep_state, dep_summary, dep_violations = _check_unsupported_tabular_dependencies(
            snapshot_root, snapshot, runtime_contract
        )
        all_violations.extend(dep_violations)

        native_state, native_summary, native_violations = _check_native_binary_artifacts(
            snapshot_root, snapshot, runtime_contract, source_revision
        )
        all_violations.extend(native_violations)

        graph_state, graph_summary, graph_violations = _check_provider_pins_and_graph(
            snapshot_root,
            snapshot,
            policy,
            capability,
            source_revision,
            external_pins,
        )
        all_violations.extend(graph_violations)

        release_state, release_violations = _check_release_evidence(snapshot, source_revision)
        all_violations.extend(release_violations)

        all_violations.sort(
            key=lambda v: (
                v.get("check") or "",
                v.get("code") or "",
                v.get("path") or "",
                v.get("message") or "",
            )
        )

        declared_policy_state = "fail" if (policy_override_violations or graph_violations) else "pass"
        base_report["states"] = {
            "declared_policy": declared_policy_state,
            "source_scan": src_state,
            "resolved_dependency": dep_state,
            "native_execution": native_state,
            "release_evidence": release_state,
        }
        base_report["checks"] = {
            "hidden_python_subprocess": src_summary,
            "unsupported_tabular_dependencies": dep_summary,
            "native_binary_artifacts": native_summary,
            "provider_pins_and_graph": graph_summary,
        }
        base_report["violations"] = all_violations
        base_report["ok"] = len(all_violations) == 0
        base_report["status"] = "pass" if base_report["ok"] else "fail"
        return (0 if base_report["ok"] else 1), base_report

    except PolicyValidationError as exc:
        msg = str(exc)
        code = "INVALID_SNAPSHOT_SCHEMA"
        if "malformed_json" in msg:
            code = "MALFORMED_JSON"
        elif "missing_file" in msg:
            code = "MISSING_SNAPSHOT"
        elif "unsafe_path" in msg or "symlink" in msg or "escapes_root" in msg:
            code = "UNSAFE_PATH"
        base_report["violations"] = [_violation(code, "input", msg)]
        return 2, base_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only central native-boundary checker for scientific-native "
            "consumer snapshots (never executes consumer commands or mutates files)."
        )
    )
    parser.add_argument(
        "snapshot",
        help="Path to a consumer snapshot directory (containing boundary-snapshot.json) or snapshot JSON file.",
    )
    parser.add_argument(
        "--policy",
        default=str(DEFAULT_POLICY_PATH),
        help="Path to central scientific-native policy JSON (default: profiles/scientific-native.json).",
    )
    parser.add_argument(
        "--accepted-pins",
        default=None,
        help="Optional path to authoritative accepted provider pins JSON.",
    )
    parser.add_argument(
        "--archetypes",
        default=str(DEFAULT_ARCHETYPES_PATH),
        help="Path to archetype-profiles.json (default: profiles/archetype-profiles.json).",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="JSON output indentation (default: 2).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    rc, report = evaluate_consumer_snapshot(
        args.snapshot,
        policy_path=args.policy,
        accepted_pins_path=args.accepted_pins,
        archetypes_path=args.archetypes,
    )
    print(json.dumps(report, indent=args.indent, sort_keys=True))
    return rc


if __name__ == "__main__":
    sys.exit(main())
