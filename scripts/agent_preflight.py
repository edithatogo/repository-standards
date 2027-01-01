#!/usr/bin/env python3
"""Deterministic, fail-closed pre-push preflight CLI for agents and maintainers.

Pure Python 3.11+ standard library. Runs fast targeted checks over changed files
(--changed-only) or full baseline verification (--full), catching common CI
failures before pushing:

  1. clean_stdlib_tests  -- runs touched tests under isolated stdlib Python
                            (-I -S -W error) for pure-stdlib modules, or under
                            isolated Python (-I -W error) with an allowlist
                            import guard (stdlib + repo-local + hash-verified
                            policy deps yaml/json5/fastjsonschema and the pinned
                            first-party models_lang_decisions) for dependency-
                            backed tests, always blocking unapproved imports
                            such as pytest.
  2. blob_pin_integrity  -- static Git blob SHA-1 check of declared PRODUCER_PINS
                            plus integrity test modules when control-plane paths
                            change.
  3. workflow_hygiene    -- pinned 40-hex action SHA verification plus workflow
                            trigger and pin-coherence test modules.
  4. conductor_coherence -- live Conductor audit (sync_conductor_views --check
                            and conductor_runtime.audit) plus Conductor test
                            modules when conductor/** changes.
  5. compileall_and_diff -- python -W error -m compileall -q and git diff --check.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
from typing import Sequence

SCHEMA_VERSION = "1.0"
TOOL_NAME = "agent_preflight"
DEFAULT_BASE_REF = "origin/main"
DEFAULT_TIMEOUT_S = 120.0

APPROVED_POLICY_THIRD_PARTY_MODULES: frozenset[str] = frozenset(
    {"yaml", "_yaml", "json5", "fastjsonschema", "models_lang_decisions"}
)

PIN_PRODUCER_SCRIPTS: tuple[str, ...] = (
    "scripts/inventory_coverage_receipt.py",
    "scripts/model_catalogue_evidence.py",
    "scripts/inventory_ingestion.py",
)

BLOB_PIN_INTEGRITY_TESTS: tuple[str, ...] = (
    "tests/test_inventory_coverage_receipt.py",
    "tests/test_model_catalogue_evidence.py",
    "tests/test_registry_integrity.py",
)

BLOB_PIN_TRIGGER_PREFIXES: tuple[str, ...] = (
    "scripts/",
    "registry/",
    "profiles/",
    "schemas/",
)

WORKFLOW_HYGIENE_TESTS: tuple[str, ...] = (
    "tests/test_ci_trigger_hygiene.py",
    "tests/test_pin_coherence.py",
    "tests/test_workflow_pin_coherence.py",
)

CONDUCTOR_COHERENCE_TESTS: tuple[str, ...] = (
    "tests/test_conductor_runtime.py",
    "tests/test_sync_conductor_views.py",
)

CORE_STDLIB_TESTS: tuple[str, ...] = (
    "tests/test_agent_preflight.py",
    "tests/test_policy_control_plane.py",
    "tests/test_conductor_runtime.py",
    "tests/test_sync_conductor_views.py",
    "tests/test_model_catalogue_evidence.py",
)

_USES_LINE_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^'\"#\s]+)['\"]?")
_PINNED_ACTION_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$"
)
_RAN_RE = re.compile(r"^Ran\s+(\d+)\s+tests?\s+in\s+[0-9.]+s\s*$", re.MULTILINE)
_TEST_FILE_RE = re.compile(r"^tests/(?:.+/)?test_[A-Za-z0-9_]+\.py$")

_ISOLATED_STDLIB_RUNNER = (
    "import sys, unittest\n"
    "scripts_dir, tests_dir, module_name = sys.argv[1], sys.argv[2], sys.argv[3]\n"
    "sys.path[:0] = [scripts_dir, tests_dir]\n"
    "suite = unittest.defaultTestLoader.loadTestsFromName(module_name)\n"
    "result = unittest.TextTestRunner(verbosity=1).run(suite)\n"
    "sys.exit(0 if result.wasSuccessful() else 1)\n"
)

_POLICY_GUARDED_RUNNER = (
    "import importlib.abc, sys, unittest\n"
    "from pathlib import Path\n"
    "scripts_dir, tests_dir, module_name = sys.argv[1], sys.argv[2], sys.argv[3]\n"
    "sys.path[:0] = [scripts_dir, tests_dir]\n"
    "APPROVED = frozenset({'yaml', '_yaml', 'json5', 'fastjsonschema', 'models_lang_decisions'})\n"
    "STDLIB = frozenset(sys.stdlib_module_names) | frozenset(sys.builtin_module_names)\n"
    "LOCAL_ROOTS = (Path(scripts_dir).resolve(), Path(tests_dir).resolve())\n"
    "REPO_ROOT = LOCAL_ROOTS[0].parent\n"
    "def _is_local_top(top):\n"
    "    for root in LOCAL_ROOTS:\n"
    "        if (root / f'{top}.py').is_file() or (root / top / '__init__.py').is_file():\n"
    "            return True\n"
    "    if top in ('scripts', 'tests') and (REPO_ROOT / top).is_dir():\n"
    "        return True\n"
    "    return False\n"
    "class _PolicyImportGuard(importlib.abc.MetaPathFinder):\n"
    "    def find_spec(self, fullname, path=None, target=None):\n"
    "        top = fullname.split('.', 1)[0]\n"
    "        if top in STDLIB or top in APPROVED or _is_local_top(top):\n"
    "            return None\n"
    "        if fullname in sys.modules:\n"
    "            return None\n"
    "        raise ModuleNotFoundError(\n"
    "            f'Blocked unapproved third-party import in policy-gate preflight: {fullname!r}',\n"
    "            name=fullname,\n"
    "        )\n"
    "sys.meta_path.insert(0, _PolicyImportGuard())\n"
    "suite = unittest.defaultTestLoader.loadTestsFromName(module_name)\n"
    "result = unittest.TextTestRunner(verbosity=1).run(suite)\n"
    "sys.exit(0 if result.wasSuccessful() else 1)\n"
)

_CONDUCTOR_RUNTIME_AUDIT_RUNNER = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "scripts_dir, root_dir = sys.argv[1], sys.argv[2]\n"
    "sys.path.insert(0, scripts_dir)\n"
    "import conductor_runtime\n"
    "errors = conductor_runtime.audit(Path(root_dir))\n"
    "print(json.dumps({'ok': len(errors) == 0, 'errors': errors}))\n"
    "sys.exit(0 if not errors else 1)\n"
)


class PreflightError(ValueError):
    """Deterministic configuration or repository inspection error."""


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # "pass", "fail", "not_applicable"
    applicable: bool
    duration_s: float
    detail: str = ""
    items: list[dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def git_blob_sha1(raw: bytes) -> str:
    """Return the Git blob SHA-1 digest for raw file bytes."""
    header = f"blob {len(raw)}\0".encode("ascii")
    return hashlib.sha1(header + raw, usedforsecurity=False).hexdigest()


def _path_within(candidate: Path, ancestor: Path) -> bool:
    try:
        candidate.relative_to(ancestor)
        return True
    except ValueError:
        return False


def validate_json_output_path(root: Path, json_path: str | Path) -> Path:
    """Validate --json destination before checks run; reject symlinks and repo paths."""
    raw = str(json_path).strip()
    if not raw or any(ch in raw for ch in ("\0", "\r", "\n")):
        raise PreflightError(f"Invalid --json output path: {json_path!r}")

    if not root.exists() or not root.is_dir():
        raise PreflightError(f"Repository root does not exist: {root}")
    root_real = root.resolve(strict=True)
    root_abs = Path(os.path.abspath(root))

    target = Path(raw)
    if not target.is_absolute():
        target = Path.cwd() / target
    target_abs = Path(os.path.abspath(target))

    # Reject symlink targets (including dangling symlinks and external aliases).
    if target.is_symlink():
        raise PreflightError(
            f"Refusing to write --json receipt through symlink: {json_path}"
        )

    # Reject directories.
    if target.exists() and target.is_dir():
        raise PreflightError(
            f"Refusing to write --json receipt to directory: {json_path}"
        )

    # Resolve all symlinked ancestors and leaf to verify source/report separation.
    target_real = target.resolve(strict=False)
    if _path_within(target_real, root_real) or _path_within(target_abs, root_abs):
        raise PreflightError(
            f"Refusing to write --json receipt inside repository root ({root_real}): {json_path}"
        )

    # Refuse overwriting hardlinked files that could alias a repository source file.
    if target.exists():
        try:
            st = target.stat()
        except OSError as exc:
            raise PreflightError(
                f"Cannot inspect --json output path {json_path}: {exc}"
            ) from exc
        if st.st_nlink > 1:
            raise PreflightError(
                f"Refusing to overwrite multi-link file with --json receipt: {json_path}"
            )

    return target_real


def write_json_receipt(
    root: Path,
    json_path: str | Path,
    receipt: dict[str, object],
) -> Path:
    """Validate destination and atomically write the JSON preflight receipt."""
    target_real = validate_json_output_path(root, json_path)
    target_real.parent.mkdir(parents=True, exist_ok=True)
    # Re-validate after parent creation to fail closed on any race/symlink alias.
    target_real = validate_json_output_path(root, target_real)
    payload = json.dumps(receipt, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=".agent_preflight_",
        suffix=".tmp",
        dir=str(target_real.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
        os.replace(tmp_path, target_real)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return target_real


def _normalize_rel_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def normalize_explicit_files(root: Path, files: Sequence[str]) -> list[str]:
    """Validate and normalize explicit file paths under root, failing closed on escape."""
    root_resolved = root.resolve()
    normalized: set[str] = set()
    for raw in files:
        if not raw or not raw.strip():
            raise PreflightError("Empty file path provided via --files")
        candidate = Path(raw.strip().replace("\\", "/"))
        if not candidate.parts or ".." in candidate.parts:
            raise PreflightError(f"Unsafe file path: {raw}")
        path = root_resolved / candidate
        try:
            lexical = path.relative_to(root_resolved).as_posix()
            resolved = path.resolve().relative_to(root_resolved).as_posix()
        except ValueError as exc:
            raise PreflightError(f"Path escapes repository root: {raw}") from exc
        # Resolve for containment, but don't route a linked action as its target.
        normalized.add(lexical if _is_action_path(lexical) else resolved)
    return sorted(normalized)


def _run_git(
    root: Path,
    args: Sequence[str],
    *,
    timeout_s: float = 30.0,
) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PreflightError(f"git {' '.join(args)} failed: {exc}") from exc


def _is_git_worktree(root: Path, *, timeout_s: float = 15.0) -> bool:
    proc = _run_git(root, ["rev-parse", "--is-inside-work-tree"], timeout_s=timeout_s)
    return proc.returncode == 0 and proc.stdout.strip() == b"true"


def _ref_exists(root: Path, ref: str, *, timeout_s: float = 15.0) -> bool:
    proc = _run_git(
        root,
        ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        timeout_s=timeout_s,
    )
    return proc.returncode == 0


def discover_changed_files(
    root: Path,
    *,
    base_ref: str = DEFAULT_BASE_REF,
    explicit_base_ref: bool = False,
    timeout_s: float = 30.0,
) -> tuple[list[str], str]:
    """Return sorted changed repo-relative paths from base_ref...HEAD + worktree/staged/untracked."""
    if not _is_git_worktree(root, timeout_s=timeout_s):
        raise PreflightError(f"Not a git worktree: {root}")

    effective_ref = base_ref
    if not _ref_exists(root, base_ref, timeout_s=timeout_s):
        if explicit_base_ref:
            raise PreflightError(
                f"Requested --base-ref does not resolve to a commit: {base_ref}"
            )
        if base_ref == DEFAULT_BASE_REF and _ref_exists(root, "main", timeout_s=timeout_s):
            effective_ref = "main"
        elif _ref_exists(root, "HEAD", timeout_s=timeout_s):
            effective_ref = "HEAD"
        else:
            raise PreflightError(f"Cannot resolve base ref {base_ref!r} or HEAD in {root}")

    changed: set[str] = set()
    # Keep raw paths (including non-ASCII names) and both sides of renames.
    diff = ["diff", "--name-only", "--no-renames", "-z"]
    commands = [
        diff,
        [*diff, "--cached"],
        ["ls-files", "--others", "--exclude-standard", "-z"],
    ]
    if effective_ref != "HEAD":
        commands.insert(0, [*diff, f"{effective_ref}...HEAD"])

    for args in commands:
        proc = _run_git(root, args, timeout_s=timeout_s)
        if proc.returncode != 0:
            raise PreflightError(
                f"git {' '.join(args)} exited {proc.returncode}: {os.fsdecode(proc.stderr).strip()}"
            )
        changed.update(os.fsdecode(path) for path in proc.stdout.split(b"\0") if path)

    return sorted(changed), effective_ref


def extract_producer_pins(script_path: Path) -> dict[str, tuple[str, ...]]:
    """Safely parse top-level PRODUCER_PINS mappings from a Python script via AST."""
    if not script_path.is_file():
        return {}
    tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=str(script_path))
    string_consts: dict[str, str] = {}

    def _resolve_str(node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name) and node.id in string_consts:
            return string_consts[node.id]
        return None

    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        name = target.id
        resolved_scalar = _resolve_str(node.value)
        if resolved_scalar is not None:
            string_consts[name] = resolved_scalar
            continue
        if name == "PRODUCER_PINS" and isinstance(node.value, ast.Dict):
            pins: dict[str, tuple[str, ...]] = {}
            for k_node, v_node in zip(node.value.keys, node.value.values):
                if k_node is None:
                    continue
                key = _resolve_str(k_node)
                if key is None:
                    continue
                val_scalar = _resolve_str(v_node)
                if val_scalar is not None:
                    pins[key] = (val_scalar,)
                elif isinstance(v_node, (ast.Tuple, ast.List)):
                    vals = [
                        resolved
                        for elt in v_node.elts
                        if (resolved := _resolve_str(elt)) is not None
                    ]
                    if vals:
                        pins[key] = tuple(vals)
            return pins
    return {}


def collect_all_producer_pins(
    root: Path,
    producer_scripts: Sequence[str] = PIN_PRODUCER_SCRIPTS,
) -> dict[str, list[dict[str, object]]]:
    """Collect declared PRODUCER_PINS indexed by pinned repository-relative path."""
    by_path: dict[str, list[dict[str, object]]] = {}
    for rel_script in producer_scripts:
        script_path = root / rel_script
        pins = extract_producer_pins(script_path)
        for pinned_path, allowed_shas in pins.items():
            by_path.setdefault(pinned_path, []).append(
                {
                    "producer": rel_script,
                    "allowed_shas": list(allowed_shas),
                }
            )
    return by_path


def _test_module_name(rel_path: str) -> str:
    cleaned = _normalize_rel_path(rel_path)
    if not cleaned.startswith("tests/") or not cleaned.endswith(".py"):
        raise PreflightError(f"Not a test Python file under tests/: {rel_path}")
    inner = cleaned[len("tests/") : -len(".py")]
    return inner.replace("/", ".")


def _extract_imported_targets(py_path: Path) -> tuple[set[str], set[str]]:
    """Return (top-level imported module names, local candidate module names) via AST."""
    if not py_path.is_file():
        return set(), set()
    try:
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return set(), set()
    tops: set[str] = set()
    local_candidates: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                tops.add(parts[0])
                if parts[0] in ("scripts", "tests") and len(parts) >= 2:
                    local_candidates.add(parts[1])
                else:
                    local_candidates.add(parts[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            parts = node.module.split(".")
            tops.add(parts[0])
            if parts[0] in ("scripts", "tests"):
                if len(parts) >= 2:
                    local_candidates.add(parts[1])
                else:
                    for alias in node.names:
                        if alias.name != "*":
                            local_candidates.add(alias.name)
            else:
                local_candidates.add(parts[0])
    return tops, local_candidates


def detect_approved_policy_deps(root: Path, test_rel_path: str) -> list[str]:
    """Inspect a test file and its local scripts/tests imports for approved policy deps."""
    scripts_dir = root / "scripts"
    tests_dir = root / "tests"
    start = root / test_rel_path
    visited: set[Path] = set()
    queue: list[Path] = [start]
    approved_needed: set[str] = set()

    while queue:
        current = queue.pop()
        if current in visited or not current.is_file():
            continue
        visited.add(current)
        tops, local_candidates = _extract_imported_targets(current)
        for top in tops:
            if top in APPROVED_POLICY_THIRD_PARTY_MODULES:
                approved_needed.add(top)
        for name in local_candidates:
            if name in APPROVED_POLICY_THIRD_PARTY_MODULES:
                continue
            for local_dir in (scripts_dir, tests_dir):
                for candidate in (local_dir / f"{name}.py", local_dir / name / "__init__.py"):
                    if candidate.is_file() and candidate not in visited:
                        queue.append(candidate)
    return sorted(approved_needed)


def _is_action_path(path: str) -> bool:
    return path in {".github", ".github/actions"} or path.startswith(".github/actions/")


def action_pin_targets(root: Path) -> list[Path]:
    """Include links as violations, never descend into them or read their targets."""
    github = root / ".github"
    if github.is_symlink():
        return [github]
    actions = github / "actions"
    if actions.is_symlink():
        return [actions]
    pending = [actions] if actions.is_dir() else []
    targets = []
    while pending:
        for path in pending.pop().iterdir():
            if path.is_symlink():
                targets.append(path)
                continue
            if path.name in {"action.yml", "action.yaml"}:
                targets.append(path)
            if path.is_dir():
                pending.append(path)
    return sorted(targets)


def classify_changed_files(
    changed_files: Sequence[str],
    *,
    root: Path,
    mode: str,
    pinned_paths: set[str] | None = None,
) -> dict[str, object]:
    """Classify changed files into deterministic check activation and targets."""
    if mode not in {"changed-only", "full"}:
        raise PreflightError(f"Unsupported mode: {mode!r}")

    root = root.resolve()
    # Callers supply Git paths or the output of normalize_explicit_files.
    normalized = sorted(set(changed_files))
    pins = pinned_paths if pinned_paths is not None else set(collect_all_producer_pins(root))
    modified_pinned_files = sorted(p for p in normalized if p in pins)

    check_actions = mode == "full" or any(map(_is_action_path, normalized))
    action_paths = action_pin_targets(root) if check_actions else []
    actions = [p.relative_to(root).as_posix() for p in action_paths]

    if mode == "full":
        touched_tests = [p for p in CORE_STDLIB_TESTS if (root / p).is_file()]
        touched_workflows = sorted(actions + [
            p.relative_to(root).as_posix()
            for p in root.glob(".github/workflows/*")
            if p.is_file() and p.suffix in {".yml", ".yaml"}
        ])
        compileall_targets = [d for d in ("scripts", "tests") if (root / d).exists()]
        return {
            "clean_stdlib_tests": bool(touched_tests),
            "blob_pin_integrity": True,
            "workflow_hygiene": True,
            "conductor_coherence": True,
            "compileall_and_diff": True,
            "touched_tests": touched_tests,
            "touched_workflows": touched_workflows,
            "compileall_targets": compileall_targets,
            "modified_pinned_files": modified_pinned_files,
        }

    # Hygiene reports links as failures. Don't let a later check read through
    # them (including a linked parent or bytecode cache) even on that failure.
    linked_actions = any(path.is_symlink() for path in action_paths)
    compileall_targets = []
    for rel in normalized:
        if not rel.endswith(".py") or (linked_actions and _is_action_path(rel)):
            continue
        path = root / rel
        if path.is_symlink() or path.resolve() != path:
            raise PreflightError(f"Linked Python path: {rel}")
        if path.is_file():
            compileall_targets.append(rel)
    touched_tests = [p for p in compileall_targets if _TEST_FILE_RE.fullmatch(p)]
    touched_workflows = sorted(actions + [
        p
        for p in normalized
        if p.startswith(".github/workflows/")
        and Path(p).suffix in {".yml", ".yaml"}
        and (root / p).is_file()
    ])

    blob_pin_triggered = bool(modified_pinned_files) or any(
        p.startswith(BLOB_PIN_TRIGGER_PREFIXES)
        or p in BLOB_PIN_INTEGRITY_TESTS
        or p in PIN_PRODUCER_SCRIPTS
        for p in normalized
    )
    workflow_triggered = check_actions or any(
        p.startswith(".github/workflows/") or p in WORKFLOW_HYGIENE_TESTS
        for p in normalized
    )
    conductor_triggered = any(
        p.startswith("conductor/") or p in CONDUCTOR_COHERENCE_TESTS
        for p in normalized
    )

    return {
        "clean_stdlib_tests": bool(touched_tests),
        "blob_pin_integrity": blob_pin_triggered,
        "workflow_hygiene": workflow_triggered,
        "conductor_coherence": conductor_triggered,
        "compileall_and_diff": True,
        "touched_tests": touched_tests,
        "touched_workflows": touched_workflows,
        "compileall_targets": compileall_targets,
        "modified_pinned_files": modified_pinned_files,
    }


def _clean_env(root: Path, *, isolated: bool) -> dict[str, str]:
    scripts_dir = str((root / "scripts").resolve())
    tests_dir = str((root / "tests").resolve())
    pythonpath = f"{scripts_dir}{os.pathsep}{tests_dir}"
    if isolated:
        env: dict[str, str] = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "PYTHONPATH": pythonpath,
        }
        for key in ("HOME", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL", "SYSTEMROOT"):
            if key in os.environ:
                env[key] = os.environ[key]
        return env

    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{pythonpath}{os.pathsep}{existing}" if existing else pythonpath
    return env


def _summarize_failure_output(stdout: str, stderr: str, *, limit: int = 800) -> str:
    combined = (stderr or stdout).strip()
    if not combined:
        return "no output captured"
    lines = combined.splitlines()
    tail = "\n".join(lines[-12:])
    if len(tail) > limit:
        return tail[-limit:]
    return tail


def _parse_tests_run(stderr: str) -> int | None:
    matches = _RAN_RE.findall(stderr)
    if not matches:
        return None
    return int(matches[-1])


def _run_test_process(
    root: Path, cmd: list[str], *, isolated: bool, timeout_s: float
) -> subprocess.CompletedProcess[str]:
    # Both runners import checkout modules. Ignore even pre-existing cache links.
    with tempfile.TemporaryDirectory(prefix="preflight-pyc-") as cache:
        return subprocess.run(
            [cmd[0], "-X", f"pycache_prefix={cache}", *cmd[1:]],
            cwd=str(root),
            env=_clean_env(root, isolated=isolated),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )


def run_isolated_stdlib_test(
    root: Path,
    test_rel_path: str,
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, object]:
    """Run one test module with strict policy-gate import isolation.

    - Pure-stdlib test modules run under `-I -S -W error` (zero site-packages).
    - Test modules that directly or transitively import hash-verified policy
      dependencies (`yaml`, `fastjsonschema`) or the pinned first-party native
      contract (`models_lang_decisions`) run under `-I -W error` with a
      `sys.meta_path` import guard that allows only stdlib, repo-local modules,
      and these explicitly approved dependencies, rejecting
      unapproved third-party packages such as `pytest`.
    """
    module_name = _test_module_name(test_rel_path)
    scripts_dir = str((root / "scripts").resolve())
    tests_dir = str((root / "tests").resolve())
    approved_deps = detect_approved_policy_deps(root, test_rel_path)

    if approved_deps:
        isolation_mode = "policy_guarded"
        cmd = [
            python_executable,
            "-I",
            "-W",
            "error",
            "-c",
            _POLICY_GUARDED_RUNNER,
            scripts_dir,
            tests_dir,
            module_name,
        ]
    else:
        isolation_mode = "stdlib_only"
        cmd = [
            python_executable,
            "-I",
            "-S",
            "-W",
            "error",
            "-c",
            _ISOLATED_STDLIB_RUNNER,
            scripts_dir,
            tests_dir,
            module_name,
        ]

    t0 = time.perf_counter()
    try:
        proc = _run_test_process(root, cmd, isolated=True, timeout_s=timeout_s)
    except subprocess.TimeoutExpired:
        return {
            "target": test_rel_path,
            "module": module_name,
            "isolation_mode": isolation_mode,
            "approved_deps": approved_deps,
            "status": "fail",
            "returncode": None,
            "tests_run": 0,
            "duration_s": round(time.perf_counter() - t0, 4),
            "detail": f"timed out after {timeout_s}s",
        }
    except OSError as exc:
        return {
            "target": test_rel_path,
            "module": module_name,
            "isolation_mode": isolation_mode,
            "approved_deps": approved_deps,
            "status": "fail",
            "returncode": None,
            "tests_run": 0,
            "duration_s": round(time.perf_counter() - t0, 4),
            "detail": f"failed to launch interpreter: {exc}",
        }

    duration_s = round(time.perf_counter() - t0, 4)
    tests_run = _parse_tests_run(proc.stderr)
    if proc.returncode == 0 and tests_run is not None and tests_run > 0:
        mode_desc = (
            f"isolated policy-guarded Python (-I -W error, approved={','.join(approved_deps)})"
            if approved_deps
            else "isolated stdlib Python (-I -S -W error)"
        )
        return {
            "target": test_rel_path,
            "module": module_name,
            "isolation_mode": isolation_mode,
            "approved_deps": approved_deps,
            "status": "pass",
            "returncode": 0,
            "tests_run": tests_run,
            "duration_s": duration_s,
            "detail": f"Ran {tests_run} tests under {mode_desc}",
        }

    detail = (
        "exited 0 without executing any unittest cases"
        if proc.returncode == 0
        else _summarize_failure_output(proc.stdout, proc.stderr)
    )
    return {
        "target": test_rel_path,
        "module": module_name,
        "isolation_mode": isolation_mode,
        "approved_deps": approved_deps,
        "status": "fail",
        "returncode": proc.returncode,
        "tests_run": tests_run or 0,
        "duration_s": duration_s,
        "detail": detail,
    }


def run_unittest_module(
    root: Path,
    test_rel_path: str,
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, object]:
    """Run one unittest module with PYTHONPATH=scripts:tests and -W error."""
    module_name = _test_module_name(test_rel_path)
    cmd = [python_executable, "-W", "error", "-m", "unittest", module_name]
    t0 = time.perf_counter()
    try:
        proc = _run_test_process(root, cmd, isolated=False, timeout_s=timeout_s)
    except subprocess.TimeoutExpired:
        return {
            "target": test_rel_path,
            "module": module_name,
            "status": "fail",
            "returncode": None,
            "tests_run": 0,
            "duration_s": round(time.perf_counter() - t0, 4),
            "detail": f"timed out after {timeout_s}s",
        }
    except OSError as exc:
        return {
            "target": test_rel_path,
            "module": module_name,
            "status": "fail",
            "returncode": None,
            "tests_run": 0,
            "duration_s": round(time.perf_counter() - t0, 4),
            "detail": f"failed to launch interpreter: {exc}",
        }

    duration_s = round(time.perf_counter() - t0, 4)
    tests_run = _parse_tests_run(proc.stderr)
    if proc.returncode == 0 and tests_run is not None and tests_run > 0:
        return {
            "target": test_rel_path,
            "module": module_name,
            "status": "pass",
            "returncode": 0,
            "tests_run": tests_run,
            "duration_s": duration_s,
            "detail": f"Ran {tests_run} tests (-W error)",
        }

    detail = (
        "exited 0 without executing any unittest cases"
        if proc.returncode == 0
        else _summarize_failure_output(proc.stdout, proc.stderr)
    )
    return {
        "target": test_rel_path,
        "module": module_name,
        "status": "fail",
        "returncode": proc.returncode,
        "tests_run": tests_run or 0,
        "duration_s": duration_s,
        "detail": detail,
    }


def check_clean_stdlib_tests(
    root: Path,
    routing: dict[str, object],
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> CheckResult:
    """(a) Execute targeted test modules with policy-gate import isolation."""
    t0 = time.perf_counter()
    if not routing["clean_stdlib_tests"]:
        return CheckResult(
            name="clean_stdlib_tests",
            status="not_applicable",
            applicable=False,
            duration_s=round(time.perf_counter() - t0, 4),
            detail="No tests/test_*.py files touched",
        )

    targets = list(routing["touched_tests"])
    items = [
        run_isolated_stdlib_test(
            root,
            rel_path,
            python_executable=python_executable,
            timeout_s=timeout_s,
        )
        for rel_path in targets
    ]
    failed = [item for item in items if item["status"] != "pass"]
    status = "fail" if failed else "pass"
    detail = (
        f"{len(failed)}/{len(items)} isolated test module(s) failed"
        if failed
        else f"{len(items)}/{len(items)} isolated test module(s) passed"
    )
    return CheckResult(
        name="clean_stdlib_tests",
        status=status,
        applicable=True,
        duration_s=round(time.perf_counter() - t0, 4),
        detail=detail,
        items=items,
    )


def verify_producer_blob_pins(
    root: Path,
    all_pins: dict[str, list[dict[str, object]]],
) -> list[dict[str, object]]:
    """Verify every declared PRODUCER_PINS file matches its committed Git blob SHA-1."""
    items: list[dict[str, object]] = []
    for rel_path in sorted(all_pins):
        target = root / rel_path
        declarations = all_pins[rel_path]
        if not target.is_file():
            items.append(
                {
                    "kind": "blob_pin",
                    "target": rel_path,
                    "status": "fail",
                    "detail": "Pinned producer file is missing on disk",
                    "producers": [d["producer"] for d in declarations],
                }
            )
            continue
        actual_sha = git_blob_sha1(target.read_bytes())
        mismatches = []
        for decl in declarations:
            allowed = list(decl["allowed_shas"])
            if actual_sha not in allowed:
                mismatches.append(
                    f"{decl['producer']} expects {allowed}, found {actual_sha}"
                )
        if mismatches:
            items.append(
                {
                    "kind": "blob_pin",
                    "target": rel_path,
                    "status": "fail",
                    "actual_sha": actual_sha,
                    "detail": "; ".join(mismatches),
                }
            )
        else:
            items.append(
                {
                    "kind": "blob_pin",
                    "target": rel_path,
                    "status": "pass",
                    "actual_sha": actual_sha,
                    "detail": "Git blob SHA-1 matches PRODUCER_PINS",
                }
            )
    return items


def check_blob_pin_integrity(
    root: Path,
    routing: dict[str, object],
    all_pins: dict[str, list[dict[str, object]]],
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> CheckResult:
    """(b) Verify declared producer blob pins and run integrity test modules."""
    t0 = time.perf_counter()
    if not routing["blob_pin_integrity"]:
        return CheckResult(
            name="blob_pin_integrity",
            status="not_applicable",
            applicable=False,
            duration_s=round(time.perf_counter() - t0, 4),
            detail="No scripts/, registry/, profiles/, schemas/, or pinned files touched",
        )

    items = verify_producer_blob_pins(root, all_pins)
    for test_rel in BLOB_PIN_INTEGRITY_TESTS:
        if (root / test_rel).is_file():
            result = run_unittest_module(
                root,
                test_rel,
                python_executable=python_executable,
                timeout_s=timeout_s,
            )
            result["kind"] = "integrity_test"
            items.append(result)

    failed = [item for item in items if item["status"] != "pass"]
    modified_pins = list(routing["modified_pinned_files"])
    pin_note = (
        f"; modified pinned files: {', '.join(modified_pins)}"
        if modified_pins
        else ""
    )
    status = "fail" if failed else "pass"
    detail = (
        f"{len(failed)}/{len(items)} blob-pin/integrity check(s) failed{pin_note}"
        if failed
        else f"{len(items)}/{len(items)} blob-pin/integrity check(s) passed{pin_note}"
    )
    return CheckResult(
        name="blob_pin_integrity",
        status=status,
        applicable=True,
        duration_s=round(time.perf_counter() - t0, 4),
        detail=detail,
        items=items,
    )


def verify_workflow_action_pins(
    root: Path,
    workflow_paths: Sequence[str],
) -> list[dict[str, object]]:
    """Check literal action pins before the structured workflow and composite tests."""
    items: list[dict[str, object]] = []
    root = root.resolve()
    for rel_path in workflow_paths:
        path = root / rel_path
        if not path.is_relative_to(root) or path.is_symlink() or path.resolve() != path or not path.is_file():
            items.append(
                {
                    "kind": "action_sha_syntax",
                    "target": rel_path,
                    "status": "fail",
                    "detail": "Missing or linked workflow or action manifest",
                }
            )
            continue
        violations: list[str] = []
        external_count = 0
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = _USES_LINE_RE.match(line)
            if not match:
                continue
            ref = match.group(1)
            if ref.startswith("./") or ref.startswith("docker://"):
                continue
            external_count += 1
            if not _PINNED_ACTION_RE.fullmatch(ref):
                violations.append(f"L{lineno}: {ref}")
        if violations:
            items.append(
                {
                    "kind": "action_sha_syntax",
                    "target": rel_path,
                    "status": "fail",
                    "external_uses": external_count,
                    "detail": "Unpinned or malformed action ref(s): " + ", ".join(violations),
                }
            )
        else:
            items.append(
                {
                    "kind": "action_sha_syntax",
                    "target": rel_path,
                    "status": "pass",
                    "external_uses": external_count,
                    "detail": f"All {external_count} external uses pinned to 40-char lowercase SHA",
                }
            )
    return items


def check_workflow_hygiene(
    root: Path,
    routing: dict[str, object],
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> CheckResult:
    """(c) Verify pinned action SHA syntax and run workflow hygiene test modules."""
    t0 = time.perf_counter()
    if not routing["workflow_hygiene"]:
        return CheckResult(
            name="workflow_hygiene",
            status="not_applicable",
            applicable=False,
            duration_s=round(time.perf_counter() - t0, 4),
            detail="No workflows or action manifests touched",
        )

    items = verify_workflow_action_pins(root, list(routing["touched_workflows"]))
    for test_rel in WORKFLOW_HYGIENE_TESTS:
        if (root / test_rel).is_file():
            result = run_unittest_module(
                root,
                test_rel,
                python_executable=python_executable,
                timeout_s=timeout_s,
            )
            result["kind"] = "workflow_test"
            items.append(result)

    failed = [item for item in items if item["status"] != "pass"]
    status = "fail" if failed else "pass"
    detail = (
        f"{len(failed)}/{len(items)} workflow hygiene check(s) failed"
        if failed
        else f"{len(items)}/{len(items)} workflow hygiene check(s) passed"
    )
    return CheckResult(
        name="workflow_hygiene",
        status=status,
        applicable=True,
        duration_s=round(time.perf_counter() - t0, 4),
        detail=detail,
        items=items,
    )


def run_sync_conductor_audit(
    root: Path,
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, object]:
    """Run live scripts/sync_conductor_views.py --check and propagate exact findings."""
    script_rel = "scripts/sync_conductor_views.py"
    script_path = root / script_rel
    cmd = [
        python_executable,
        "-W",
        "error",
        str(script_path),
        "--root",
        str(root),
        "--check",
        "--format",
        "json",
    ]
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            env=_clean_env(root, isolated=True),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "kind": "conductor_views_audit",
            "target": script_rel,
            "status": "fail",
            "returncode": None,
            "duration_s": round(time.perf_counter() - t0, 4),
            "findings": [],
            "detail": f"sync_conductor_views --check timed out after {timeout_s}s",
        }
    except OSError as exc:
        return {
            "kind": "conductor_views_audit",
            "target": script_rel,
            "status": "fail",
            "returncode": None,
            "duration_s": round(time.perf_counter() - t0, 4),
            "findings": [],
            "detail": f"failed to launch sync_conductor_views: {exc}",
        }

    duration_s = round(time.perf_counter() - t0, 4)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {
            "kind": "conductor_views_audit",
            "target": script_rel,
            "status": "fail",
            "returncode": proc.returncode,
            "duration_s": duration_s,
            "findings": [],
            "detail": (
                f"sync_conductor_views exited {proc.returncode} without valid JSON: "
                + _summarize_failure_output(proc.stdout, proc.stderr)
            ),
        }

    ok_flag = isinstance(payload, dict) and payload.get("ok") is True
    raw_findings = payload.get("findings") if isinstance(payload, dict) else None
    findings = raw_findings if isinstance(raw_findings, list) else []

    if proc.returncode == 0 and ok_flag and not findings:
        summary = payload.get("summary", {}) if isinstance(payload, dict) else {}
        total_tracks = summary.get("total_tracks", 0) if isinstance(summary, dict) else 0
        return {
            "kind": "conductor_views_audit",
            "target": script_rel,
            "status": "pass",
            "returncode": 0,
            "duration_s": duration_s,
            "findings": [],
            "detail": f"audit_conductor clean (0 findings across {total_tracks} track(s))",
        }

    counts = Counter(
        str(f.get("code", "unknown"))
        for f in findings
        if isinstance(f, dict)
    )
    code_summary = ", ".join(f"{code}={count}" for code, count in sorted(counts.items()))
    detail = (
        f"audit_conductor failed (rc={proc.returncode}, ok={ok_flag}, "
        f"{len(findings)} finding(s): {code_summary})"
        if code_summary
        else f"audit_conductor failed (rc={proc.returncode}, ok={ok_flag})"
    )
    return {
        "kind": "conductor_views_audit",
        "target": script_rel,
        "status": "fail",
        "returncode": proc.returncode,
        "duration_s": duration_s,
        "findings": findings,
        "detail": detail,
    }


def run_conductor_runtime_audit(
    root: Path,
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, object]:
    """Run live conductor_runtime.audit(root) and propagate exact installation/context errors."""
    script_rel = "scripts/conductor_runtime.py"
    cmd = [
        python_executable,
        "-I",
        "-S",
        "-W",
        "error",
        "-c",
        _CONDUCTOR_RUNTIME_AUDIT_RUNNER,
        str((root / "scripts").resolve()),
        str(root.resolve()),
    ]
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            env=_clean_env(root, isolated=True),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "kind": "conductor_runtime_audit",
            "target": script_rel,
            "status": "fail",
            "returncode": None,
            "duration_s": round(time.perf_counter() - t0, 4),
            "errors": [],
            "detail": f"conductor_runtime.audit timed out after {timeout_s}s",
        }
    except OSError as exc:
        return {
            "kind": "conductor_runtime_audit",
            "target": script_rel,
            "status": "fail",
            "returncode": None,
            "duration_s": round(time.perf_counter() - t0, 4),
            "errors": [],
            "detail": f"failed to launch conductor_runtime.audit: {exc}",
        }

    duration_s = round(time.perf_counter() - t0, 4)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {
            "kind": "conductor_runtime_audit",
            "target": script_rel,
            "status": "fail",
            "returncode": proc.returncode,
            "duration_s": duration_s,
            "errors": [],
            "detail": (
                f"conductor_runtime.audit exited {proc.returncode} without valid JSON: "
                + _summarize_failure_output(proc.stdout, proc.stderr)
            ),
        }

    errors = payload.get("errors") if isinstance(payload, dict) else None
    error_list = [str(e) for e in errors] if isinstance(errors, list) else []
    ok_flag = isinstance(payload, dict) and payload.get("ok") is True and not error_list

    if proc.returncode == 0 and ok_flag:
        return {
            "kind": "conductor_runtime_audit",
            "target": script_rel,
            "status": "pass",
            "returncode": 0,
            "duration_s": duration_s,
            "errors": [],
            "detail": "conductor_runtime.audit clean (0 errors)",
        }

    first_error = error_list[0] if error_list else _summarize_failure_output(proc.stdout, proc.stderr)
    return {
        "kind": "conductor_runtime_audit",
        "target": script_rel,
        "status": "fail",
        "returncode": proc.returncode,
        "duration_s": duration_s,
        "errors": error_list,
        "detail": f"conductor_runtime.audit failed ({len(error_list)} error(s)): {first_error}",
    }


def check_conductor_coherence(
    root: Path,
    routing: dict[str, object],
    *,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> CheckResult:
    """(d) Run live Conductor audits and Conductor test modules when conductor/** changes."""
    t0 = time.perf_counter()
    if not routing["conductor_coherence"]:
        return CheckResult(
            name="conductor_coherence",
            status="not_applicable",
            applicable=False,
            duration_s=round(time.perf_counter() - t0, 4),
            detail="No conductor/** files touched",
        )

    items: list[dict[str, object]] = []
    if (root / "conductor").is_dir():
        if (root / "scripts" / "sync_conductor_views.py").is_file():
            items.append(
                run_sync_conductor_audit(
                    root,
                    python_executable=python_executable,
                    timeout_s=timeout_s,
                )
            )
        if (root / "scripts" / "conductor_runtime.py").is_file():
            items.append(
                run_conductor_runtime_audit(
                    root,
                    python_executable=python_executable,
                    timeout_s=timeout_s,
                )
            )

    for test_rel in CONDUCTOR_COHERENCE_TESTS:
        if (root / test_rel).is_file():
            result = run_unittest_module(
                root,
                test_rel,
                python_executable=python_executable,
                timeout_s=timeout_s,
            )
            result["kind"] = "conductor_test"
            items.append(result)

    if not items:
        return CheckResult(
            name="conductor_coherence",
            status="fail",
            applicable=True,
            duration_s=round(time.perf_counter() - t0, 4),
            detail="Conductor changed but no Conductor audit scripts or test modules were found",
        )

    failed = [item for item in items if item["status"] != "pass"]
    status = "fail" if failed else "pass"
    detail = (
        f"{len(failed)}/{len(items)} Conductor coherence check(s) failed"
        if failed
        else f"{len(items)}/{len(items)} Conductor coherence check(s) passed"
    )
    return CheckResult(
        name="conductor_coherence",
        status=status,
        applicable=True,
        duration_s=round(time.perf_counter() - t0, 4),
        detail=detail,
        items=items,
    )


def check_compileall_and_diff(
    root: Path,
    routing: dict[str, object],
    *,
    effective_base_ref: str,
    explicit_files: bool,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> CheckResult:
    """(e) Run python -W error -m compileall -q and git diff --check."""
    t0 = time.perf_counter()
    items: list[dict[str, object]] = []

    compileall_targets = list(routing["compileall_targets"])
    if compileall_targets:
        c0 = time.perf_counter()
        try:
            # Don't read stale bytecode or write through checkout-controlled caches.
            with tempfile.TemporaryDirectory(prefix="preflight-pyc-") as cache:
                proc = subprocess.run(
                    [
                        python_executable, "-I", "-S", "-X", f"pycache_prefix={cache}",
                        "-W", "error", "-m", "compileall", "-q", "--", *compileall_targets,
                    ],
                    cwd=str(root),
                    capture_output=True,
                    text=True,
                    timeout=timeout_s,
                    check=False,
                )
            ok = proc.returncode == 0
            items.append(
                {
                    "kind": "compileall",
                    "targets": compileall_targets,
                    "status": "pass" if ok else "fail",
                    "returncode": proc.returncode,
                    "duration_s": round(time.perf_counter() - c0, 4),
                    "detail": (
                        f"Compiled {len(compileall_targets)} Python target(s) cleanly"
                        if ok
                        else _summarize_failure_output(proc.stdout, proc.stderr)
                    ),
                }
            )
        except (OSError, subprocess.SubprocessError) as exc:
            items.append(
                {
                    "kind": "compileall",
                    "targets": compileall_targets,
                    "status": "fail",
                    "returncode": None,
                    "duration_s": round(time.perf_counter() - c0, 4),
                    "detail": f"compileall failed: {exc}",
                }
            )
    else:
        items.append(
            {
                "kind": "compileall",
                "targets": [],
                "status": "pass",
                "returncode": 0,
                "duration_s": 0.0,
                "detail": "No touched Python files to compile",
            }
        )

    if _is_git_worktree(root, timeout_s=min(timeout_s, 30.0)):
        diff_specs: list[tuple[str, list[str]]] = [
            ("git_diff_check_worktree", ["diff", "--check"]),
            ("git_diff_check_cached", ["diff", "--cached", "--check"]),
        ]
        if (
            effective_base_ref
            and effective_base_ref != "HEAD"
            and _ref_exists(root, effective_base_ref)
        ):
            diff_specs.append(
                ("git_diff_check_branch", ["diff", "--check", f"{effective_base_ref}...HEAD"])
            )
        for label, args in diff_specs:
            d0 = time.perf_counter()
            proc = _run_git(root, args, timeout_s=min(timeout_s, 30.0))
            ok = proc.returncode == 0 and not proc.stdout.strip()
            items.append(
                {
                    "kind": label,
                    "status": "pass" if ok else "fail",
                    "returncode": proc.returncode,
                    "duration_s": round(time.perf_counter() - d0, 4),
                    "detail": (
                        "Clean whitespace check"
                        if ok
                        else _summarize_failure_output(os.fsdecode(proc.stdout), os.fsdecode(proc.stderr))
                    ),
                }
            )
    elif not explicit_files:
        items.append(
            {
                "kind": "git_diff_check",
                "status": "fail",
                "returncode": None,
                "duration_s": 0.0,
                "detail": f"Not a git worktree: {root}",
            }
        )

    failed = [item for item in items if item["status"] != "pass"]
    status = "fail" if failed else "pass"
    detail = (
        f"{len(failed)}/{len(items)} compileall/diff check(s) failed"
        if failed
        else f"{len(items)}/{len(items)} compileall/diff check(s) passed"
    )
    return CheckResult(
        name="compileall_and_diff",
        status=status,
        applicable=True,
        duration_s=round(time.perf_counter() - t0, 4),
        detail=detail,
        items=items,
    )


def run_preflight(
    root: Path,
    *,
    mode: str = "changed-only",
    files: Sequence[str] | None = None,
    base_ref: str = DEFAULT_BASE_REF,
    explicit_base_ref: bool = False,
    python_executable: str = sys.executable,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, object]:
    """Execute all applicable preflight checks and return a structured JSON receipt."""
    t0 = time.perf_counter()
    root_resolved = root.resolve()
    if not root_resolved.is_dir():
        raise PreflightError(f"Repository root does not exist: {root}")
    if timeout_s <= 0 or timeout_s != timeout_s or timeout_s == float("inf"):
        raise PreflightError(f"Invalid timeout: {timeout_s!r}")

    explicit_files = files is not None
    if mode == "full" and explicit_files:
        raise PreflightError("--files cannot be combined with --full")

    if explicit_files:
        changed_files = normalize_explicit_files(root_resolved, files or ())
        effective_base_ref = (
            base_ref
            if _is_git_worktree(root_resolved) and _ref_exists(root_resolved, base_ref)
            else "HEAD"
        )
    elif mode == "changed-only":
        changed_files, effective_base_ref = discover_changed_files(
            root_resolved,
            base_ref=base_ref,
            explicit_base_ref=explicit_base_ref,
            timeout_s=min(timeout_s, 30.0),
        )
    else:
        changed_files = []
        if _is_git_worktree(root_resolved):
            if _ref_exists(root_resolved, base_ref):
                effective_base_ref = base_ref
            elif explicit_base_ref:
                raise PreflightError(
                    f"Requested --base-ref does not resolve to a commit: {base_ref}"
                )
            elif base_ref == DEFAULT_BASE_REF and _ref_exists(root_resolved, "main"):
                effective_base_ref = "main"
            else:
                effective_base_ref = "HEAD"
        else:
            effective_base_ref = base_ref

    all_pins = collect_all_producer_pins(root_resolved)
    routing = classify_changed_files(
        changed_files,
        root=root_resolved,
        mode=mode,
        pinned_paths=set(all_pins),
    )

    checks = [
        check_clean_stdlib_tests(
            root_resolved,
            routing,
            python_executable=python_executable,
            timeout_s=timeout_s,
        ),
        check_blob_pin_integrity(
            root_resolved,
            routing,
            all_pins,
            python_executable=python_executable,
            timeout_s=timeout_s,
        ),
        check_workflow_hygiene(
            root_resolved,
            routing,
            python_executable=python_executable,
            timeout_s=timeout_s,
        ),
        check_conductor_coherence(
            root_resolved,
            routing,
            python_executable=python_executable,
            timeout_s=timeout_s,
        ),
        check_compileall_and_diff(
            root_resolved,
            routing,
            effective_base_ref=effective_base_ref,
            explicit_files=explicit_files,
            python_executable=python_executable,
            timeout_s=timeout_s,
        ),
    ]

    passed = all(c.status in {"pass", "not_applicable"} for c in checks) and any(
        c.applicable for c in checks
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": TOOL_NAME,
        "mode": mode,
        "base_ref": base_ref,
        "effective_base_ref": effective_base_ref,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python_executable": python_executable,
        "python_version": platform.python_version(),
        "changed_files": changed_files,
        "routing": {
            "clean_stdlib_tests": routing["clean_stdlib_tests"],
            "blob_pin_integrity": routing["blob_pin_integrity"],
            "workflow_hygiene": routing["workflow_hygiene"],
            "conductor_coherence": routing["conductor_coherence"],
            "compileall_and_diff": routing["compileall_and_diff"],
            "modified_pinned_files": routing["modified_pinned_files"],
        },
        "overall_status": "pass" if passed else "fail",
        "passed": passed,
        "total_duration_s": round(time.perf_counter() - t0, 4),
        "checks": [c.to_dict() for c in checks],
    }


def _format_summary(receipt: dict[str, object]) -> str:
    lines = [
        f"agent_preflight ({receipt['mode']}, base={receipt['effective_base_ref']}): "
        f"{str(receipt['overall_status']).upper()} in {receipt['total_duration_s']}s"
    ]
    changed = receipt["changed_files"]
    if isinstance(changed, list):
        lines.append(f"  changed_files: {len(changed)}")
    for check in receipt["checks"]:
        assert isinstance(check, dict)
        marker = {
            "pass": "PASS",
            "fail": "FAIL",
            "not_applicable": "N/A ",
        }.get(str(check["status"]), "FAIL")
        lines.append(
            f"  [{marker}] {check['name']:22s} ({check['duration_s']}s) - {check['detail']}"
        )
        if check["status"] == "fail":
            for item in check.get("items", []):
                if isinstance(item, dict) and item.get("status") == "fail":
                    target = item.get("target") or item.get("kind") or "item"
                    lines.append(f"         -> {target}: {item.get('detail', '')}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fast deterministic pre-push preflight CLI for agents and solo maintainers."
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--changed-only",
        action="store_true",
        help="Run only checks triggered by changed files (default).",
    )
    mode_group.add_argument(
        "--full",
        action="store_true",
        help="Run all preflight checks across the repository baseline.",
    )
    parser.add_argument(
        "--files",
        nargs="+",
        default=None,
        help="Explicit repo-relative file paths to classify instead of git diff.",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        default=None,
        help="Optional path outside the repository root to write the structured JSON receipt.",
    )
    parser.add_argument(
        "--base-ref",
        default=None,
        help=f"Git base ref for --changed-only diff (default: {DEFAULT_BASE_REF}).",
    )
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="Repository root directory (defaults to parent of scripts/).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_S,
        help=f"Per-subprocess timeout in seconds (default: {int(DEFAULT_TIMEOUT_S)}).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    mode = "full" if args.full else "changed-only"
    explicit_base_ref = args.base_ref is not None
    base_ref = args.base_ref if explicit_base_ref else DEFAULT_BASE_REF
    root_path = Path(args.root)

    try:
        # Validate --json destination BEFORE running checks so source files can never be touched.
        if args.json_path:
            validate_json_output_path(root_path, args.json_path)

        receipt = run_preflight(
            root_path,
            mode=mode,
            files=args.files,
            base_ref=base_ref,
            explicit_base_ref=explicit_base_ref,
            timeout_s=args.timeout,
        )
        if args.json_path:
            write_json_receipt(root_path, args.json_path, receipt)
    except PreflightError as exc:
        print(f"agent_preflight ERROR: {exc}", file=sys.stderr)
        return 2

    print(_format_summary(receipt))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
