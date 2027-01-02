"""Single-source metadata drift check and sync for CITATION.cff and codemeta.json."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

CFF_VERSION_RE = re.compile(r'(?m)^(version:\s*["\']?)([^"\'\s]+)(["\']?\s*)$')


def _latest_v_tag(repo_dir: Path) -> str | None:
    if not (repo_dir / ".git").exists():
        return None
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "tag", "-l", "v*", "--sort=-v:refname"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return proc.stdout.splitlines()[0].strip()


def detect_authoritative_metadata(repo_dir: Path) -> dict[str, Any]:
    """Read authoritative name, version, description, and license from real manifests/tags."""
    name: str | None = None
    version: str | None = None
    description: str | None = None
    lic: str | None = None

    pyproject = repo_dir / "pyproject.toml"
    cargo = repo_dir / "Cargo.toml"
    if pyproject.is_file():
        try:
            proj = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project") or {}
            name = proj.get("name") or name
            version = proj.get("version") or version
            description = proj.get("description") or description
            raw_lic = proj.get("license")
            if isinstance(raw_lic, str):
                lic = raw_lic
            elif isinstance(raw_lic, dict) and isinstance(raw_lic.get("text"), str):
                lic = raw_lic["text"]
        except (ValueError, OSError):
            pass
    elif cargo.is_file():
        try:
            pkg = tomllib.loads(cargo.read_text(encoding="utf-8")).get("package") or {}
            name = pkg.get("name") or name
            raw_ver = pkg.get("version")
            if isinstance(raw_ver, str):
                version = raw_ver
            description = pkg.get("description") or description
            raw_lic = pkg.get("license")
            if isinstance(raw_lic, str):
                lic = raw_lic
        except (ValueError, OSError):
            pass

    tag = _latest_v_tag(repo_dir)
    if not version and tag:
        version = tag.lstrip("v")

    return {
        "name": name,
        "version": version,
        "tag": tag,
        "description": description,
        "license": lic,
    }


def check_or_sync_metadata(repo_dir: Path, apply: bool = False) -> dict[str, Any]:
    """Check (and optionally sync) version fields in CITATION.cff and codemeta.json."""
    auth = detect_authoritative_metadata(repo_dir)
    target_ver = auth["version"]
    drifts: list[dict[str, str]] = []
    updated_files: list[str] = []

    cff_path = repo_dir / "CITATION.cff"
    if cff_path.is_file() and target_ver:
        text = cff_path.read_text(encoding="utf-8")
        match = CFF_VERSION_RE.search(text)
        if match and match.group(2) != target_ver:
            drifts.append(
                {
                    "file": "CITATION.cff",
                    "field": "version",
                    "current": match.group(2),
                    "expected": target_ver,
                }
            )
            if apply:
                new_text = CFF_VERSION_RE.sub(
                    lambda m: f"{m.group(1)}{target_ver}{m.group(3)}",
                    text,
                    count=1,
                )
                cff_path.write_text(new_text, encoding="utf-8")
                updated_files.append("CITATION.cff")

    cm_path = repo_dir / "codemeta.json"
    if cm_path.is_file() and target_ver:
        try:
            doc = json.loads(cm_path.read_text(encoding="utf-8"))
        except ValueError:
            doc = None
        if isinstance(doc, dict) and doc.get("version") and doc.get("version") != target_ver:
            drifts.append(
                {
                    "file": "codemeta.json",
                    "field": "version",
                    "current": str(doc["version"]),
                    "expected": target_ver,
                }
            )
            if apply:
                doc["version"] = target_ver
                cm_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
                updated_files.append("codemeta.json")

    return {
        "repo": str(repo_dir),
        "authoritative": auth,
        "has_citation_cff": cff_path.is_file(),
        "has_codemeta_json": cm_path.is_file(),
        "drifts": drifts,
        "updated_files": updated_files,
        "passed": len(drifts) == 0 or (apply and len(updated_files) == len(drifts)),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check/sync single-source citation metadata.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository directory")
    parser.add_argument("--apply", action="store_true", help="Write synced version fields")
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    report = check_or_sync_metadata(args.repo.resolve(), apply=args.apply)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
