"""Hybrid deterministic + local-agentic migration tool for dynamic VCS versioning."""

from __future__ import annotations

import argparse
import email
import json
import os
import re
import subprocess
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

STATIC_VERSION_RE = re.compile(r'(?m)^version\s*=\s*["\']([^"\']+)["\']\s*$')
DYNAMIC_LINE_RE = re.compile(r"(?m)^dynamic\s*=\s*\[(?P<items>[^\]]*)\]")
DUNDER_VERSION_RE = re.compile(
    r'(?m)^__version__\s*=\s*["\'](\d+\.\d+\.\d+[^"\']*)["\']\s*$'
)
PEP440_LIKE_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?(?:[a-zA-Z0-9._+-]+)?$")

STRIPPED_ENV_VARS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GITHUB_PAT",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
)


def detect_ecosystem(repo_dir: Path) -> str:
    """Detect primary packaging ecosystem from root manifests."""
    if (repo_dir / "pyproject.toml").is_file() or (repo_dir / "setup.py").is_file():
        return "python"
    if (repo_dir / "Cargo.toml").is_file():
        return "rust"
    if (repo_dir / "package.json").is_file():
        return "node"
    if (repo_dir / "go.mod").is_file():
        return "go"
    return "generic"


def _has_v_tag(repo_dir: Path) -> bool:
    if not (repo_dir / ".git").exists():
        return False
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "tag", "-l", "v*"],
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(proc.returncode == 0 and proc.stdout.strip())


def _find_hardcoded_version_files(repo_dir: Path) -> list[str]:
    matches: list[str] = []
    for rel_root in (repo_dir / "src", repo_dir):
        if not rel_root.is_dir():
            continue
        pattern = "**/__init__.py" if rel_root.name == "src" else "*/__init__.py"
        for path in sorted(rel_root.glob(pattern)):
            if path.is_file() and DUNDER_VERSION_RE.search(
                path.read_text(encoding="utf-8", errors="replace")
            ):
                matches.append(str(path.relative_to(repo_dir)))
    return sorted(set(matches))


def audit_repo(repo_dir: Path) -> dict[str, Any]:
    """Audit repository versioning posture and determine if agent fallback is needed."""
    ecosystem = detect_ecosystem(repo_dir)
    pyproject_path = repo_dir / "pyproject.toml"
    static_version: str | None = None
    fallback_reasons: list[str] = []
    has_setup_py = (repo_dir / "setup.py").is_file()

    if has_setup_py:
        fallback_reasons.append("legacy setup.py present")

    if pyproject_path.is_file():
        content = pyproject_path.read_text(encoding="utf-8", errors="replace")
        proj_section = _extract_toml_section(content, "project")
        if proj_section is not None:
            match = STATIC_VERSION_RE.search(proj_section)
            if match:
                static_version = match.group(1)
        elif has_setup_py:
            fallback_reasons.append("pyproject.toml missing [project] table")
        if "hatchling" not in content and "setuptools" not in content and static_version:
            fallback_reasons.append("unsupported build backend for automatic fast-path")
    elif ecosystem != "python":
        fallback_reasons.append(f"non-Python ecosystem ({ecosystem})")

    hardcoded_files = _find_hardcoded_version_files(repo_dir)
    if any(Path(f).name != "__init__.py" for f in hardcoded_files):
        fallback_reasons.append("custom version module detected")

    wf_dir = repo_dir / ".github" / "workflows"
    return {
        "repo": str(repo_dir),
        "ecosystem": ecosystem,
        "static_pyproject_version": static_version,
        "hardcoded_version_files": hardcoded_files,
        "has_setup_py": has_setup_py,
        "has_pr_gate_workflow": (wf_dir / "pr-gate.yml").is_file(),
        "has_release_workflow": (wf_dir / "release.yml").is_file(),
        "has_v_tag": _has_v_tag(repo_dir),
        "needs_agent_fallback": bool(fallback_reasons),
        "fallback_reasons": fallback_reasons,
    }


def _extract_toml_section(content: str, section: str) -> str | None:
    pattern = re.compile(rf"(?ms)^\[{re.escape(section)}\]\s*\n(.*?)(?=^\[|\Z)")
    match = pattern.search(content)
    return match.group(1) if match else None


def _replace_toml_section(content: str, section: str, new_body: str) -> str:
    pattern = re.compile(rf"(?ms)(^\[{re.escape(section)}\]\s*\n)(.*?)(?=^\[|\Z)")
    return pattern.sub(lambda m: m.group(1) + new_body, content, count=1)


def migrate_pyproject_dynamic(content: str) -> tuple[str, str, bool]:
    """Deterministically convert a PEP 621 hatchling/setuptools pyproject.toml to VCS versioning."""
    proj_body = _extract_toml_section(content, "project")
    build_body = _extract_toml_section(content, "build-system")
    if proj_body is None or build_body is None:
        return content, "", False

    if "hatchling" in build_body:
        backend = "hatch-vcs"
        vcs_pkg = "hatch-vcs"
        tool_block = '\n[tool.hatch.version]\nsource = "vcs"\n'
        tool_marker = "[tool.hatch.version]"
    elif "setuptools" in build_body:
        backend = "setuptools-scm"
        vcs_pkg = "setuptools-scm"
        tool_block = "\n[tool.setuptools_scm]\n"
        tool_marker = "[tool.setuptools_scm]"
    else:
        return content, "", False

    if not STATIC_VERSION_RE.search(proj_body):
        return content, backend, False

    new_proj = STATIC_VERSION_RE.sub("", proj_body, count=1)
    new_proj = re.sub(r"\n{3,}", "\n\n", new_proj)
    dyn_match = DYNAMIC_LINE_RE.search(new_proj)
    if dyn_match:
        if '"version"' not in dyn_match.group("items") and "'version'" not in dyn_match.group(
            "items"
        ):
            items = dyn_match.group("items").strip()
            updated = f'dynamic = [{items}, "version"]' if items else 'dynamic = ["version"]'
            new_proj = DYNAMIC_LINE_RE.sub(updated, new_proj, count=1)
    else:
        new_proj = new_proj.rstrip() + '\ndynamic = ["version"]\n\n'

    new_build = build_body
    if vcs_pkg not in new_build:
        req_match = re.search(r"(?s)(requires\s*=\s*\[)(.*?)(\])", new_build)
        if req_match:
            inner = req_match.group(2).rstrip()
            sep = ", " if inner and not inner.endswith(",") else ""
            replacement = f'{req_match.group(1)}{inner}{sep}"{vcs_pkg}"{req_match.group(3)}'
            new_build = new_build[: req_match.start()] + replacement + new_build[req_match.end() :]

    updated = _replace_toml_section(content, "project", new_proj)
    updated = _replace_toml_section(updated, "build-system", new_build)
    if tool_marker not in updated:
        updated = updated.rstrip() + "\n" + tool_block
    return updated, backend, True


def migrate_init_version(content: str, package_name: str) -> tuple[str, bool]:
    """Replace a simple hardcoded __version__ string with importlib.metadata lookup."""
    if not DUNDER_VERSION_RE.search(content):
        return content, False
    replacement = (
        "from importlib.metadata import PackageNotFoundError, version as _pkg_version\n\n"
        "try:\n"
        f'    __version__ = _pkg_version("{package_name}")\n'
        "except PackageNotFoundError:\n"
        '    __version__ = "0.0.0+unknown"'
    )
    updated = DUNDER_VERSION_RE.sub(replacement, content, count=1)
    return updated, updated != content


def run_agentic_fallback(
    repo_dir: Path,
    config_path: Path,
    endpoint: str,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> int:
    """Invoke mini-swe-agent (Qwen3.5-9B, step_limit=6) with cloud/GitHub tokens stripped."""
    env = {k: v for k, v in os.environ.items() if k not in STRIPPED_ENV_VARS}
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    env["OPENAI_API_BASE"] = endpoint
    cmd = [
        "mini-swe-agent",
        "--config",
        str(config_path),
        "--model",
        "openai/qwen3.5-9b-mtp",
        "--task",
        (
            "Migrate this repository to dynamic VCS versioning "
            "(hatch-vcs or setuptools-scm plus importlib.metadata.version) "
            "and verify the built artifact version."
        ),
        "--yolo",
    ]
    exec_fn = runner or subprocess.run
    proc = exec_fn(cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True, check=False)
    return int(proc.returncode)


def verify_build_version(repo_dir: Path, ecosystem: str) -> tuple[bool, str]:
    """Run uv build --sdist --wheel and confirm a valid VCS-derived wheel version."""
    if ecosystem != "python":
        return True, f"build verification skipped for non-Python ecosystem ({ecosystem})"
    dist_dir = repo_dir / "dist"
    proc = subprocess.run(
        ["uv", "build", "--sdist", "--wheel", "--out-dir", str(dist_dir)],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return False, proc.stderr.strip() or proc.stdout.strip() or "uv build failed"
    wheels = sorted(dist_dir.glob("*.whl"))
    if not wheels:
        return False, "no wheel artifact produced"
    with zipfile.ZipFile(wheels[-1]) as zf:
        meta_names = [n for n in zf.namelist() if n.endswith(".dist-info/METADATA")]
        if not meta_names:
            return False, "wheel missing METADATA"
        msg = email.message_from_bytes(zf.read(meta_names[0]))
        ver = (msg.get("Version") or "").strip()
    if not PEP440_LIKE_RE.match(ver):
        return False, f"invalid wheel Version metadata: {ver!r}"
    return True, ver


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migrate a repository to dynamic VCS versioning.")
    parser.add_argument("--repo", type=Path, required=True, help="Target repository directory")
    parser.add_argument("--apply", action="store_true", help="Write changes (default: dry-run)")
    parser.add_argument(
        "--allow-agent", action="store_true", help="Invoke mini-swe-agent fallback when needed"
    )
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1", help="llama-server URL")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("configs/mini-swe-agent/migrate-vcs-version.yaml"),
        help="mini-swe-agent config for Qwen3.5-9B migration",
    )
    parser.add_argument("--skip-build-check", action="store_true", help="Skip uv build check")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_dir = args.repo.resolve()
    audit = audit_repo(repo_dir)
    actions: list[str] = []
    agent_rc: int | None = None
    build_ok = True
    build_detail = "skipped"

    if args.apply and not audit["needs_agent_fallback"]:
        pyproject_path = repo_dir / "pyproject.toml"
        if pyproject_path.is_file():
            orig = pyproject_path.read_text(encoding="utf-8")
            updated, backend, changed = migrate_pyproject_dynamic(orig)
            if changed:
                pyproject_path.write_text(updated, encoding="utf-8")
                actions.append(f"migrated pyproject.toml to {backend}")
            pkg_match = re.search(r'(?m)^name\s*=\s*["\']([^"\']+)["\']', orig)
            pkg_name = pkg_match.group(1) if pkg_match else repo_dir.name
            for rel in audit["hardcoded_version_files"]:
                fpath = repo_dir / rel
                f_updated, f_changed = migrate_init_version(
                    fpath.read_text(encoding="utf-8"), pkg_name
                )
                if f_changed:
                    fpath.write_text(f_updated, encoding="utf-8")
                    actions.append(f"migrated {rel} to importlib.metadata.version")
    elif args.apply and audit["needs_agent_fallback"] and args.allow_agent:
        agent_rc = run_agentic_fallback(repo_dir, args.config.resolve(), args.endpoint)
        actions.append(f"invoked mini-swe-agent fallback (rc={agent_rc})")

    if args.apply and not args.skip_build_check and (agent_rc in (None, 0)):
        build_ok, build_detail = verify_build_version(repo_dir, audit["ecosystem"])

    report = {
        "audit": audit,
        "applied": bool(args.apply),
        "actions": actions,
        "agent_rc": agent_rc,
        "build_ok": build_ok,
        "build_detail": build_detail,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if (build_ok and agent_rc in (None, 0)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
