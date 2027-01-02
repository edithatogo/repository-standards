"""Check Renovate governance, frozen-environment exclusions, SPDX/REUSE, and FAIR² data contracts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

RENOVATE_PRESETS = (
    "github>edithatogo/renovate-config",
    "local>edithatogo/renovate-config",
    "github>edithatogo/repository-standards//renovate/",
    "local>edithatogo/repository-standards//renovate/",
)
FAIR2_CANDIDATES = ("croissant.json", "fair2.jsonld", "metadata.jsonld", "datapackage.json")


def check_renovate_governance(
    repo_dir: Path,
    frozen_paths: list[str] | None = None,
) -> dict[str, Any]:
    """Verify renovate.json preset inheritance, no duplicate dependabot.yml, and frozen ignorePaths."""
    findings: list[str] = []
    renovate_path = repo_dir / "renovate.json"
    renovate_doc: dict[str, Any] = {}
    if not renovate_path.is_file():
        findings.append("missing renovate.json")
    else:
        try:
            loaded = json.loads(renovate_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                renovate_doc = loaded
        except ValueError:
            findings.append("invalid JSON in renovate.json")
        extends = renovate_doc.get("extends") or []
        if not isinstance(extends, list) or not any(
            isinstance(item, str) and any(preset in item for preset in RENOVATE_PRESETS)
            for item in extends
        ):
            findings.append(
                f"renovate.json does not extend any approved preset ({', '.join(RENOVATE_PRESETS)})"
            )

    for dep_name in (".github/dependabot.yml", ".github/dependabot.yaml"):
        if (repo_dir / dep_name).is_file():
            findings.append(f"duplicate updater config present: {dep_name}")

    expected_frozen = list(frozen_paths or [])
    if (repo_dir / "paper" / "reproduction-environment").exists():
        expected_frozen.append("paper/reproduction-environment/**")
    if expected_frozen:
        ignore_paths = renovate_doc.get("ignorePaths") or []
        if not isinstance(ignore_paths, list):
            ignore_paths = []
        for path_glob in sorted(set(expected_frozen)):
            prefix = path_glob.rstrip("/*")
            if not any(isinstance(ig, str) and prefix in ig for ig in ignore_paths):
                findings.append(f"renovate.json missing ignorePaths entry for {path_glob}")

    return {"passed": len(findings) == 0, "findings": findings}


def _collect_jsonld_signals(
    node: Any,
    keys: set[str],
    strings: set[str],
    urls: set[tuple[str, str]],
) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(key, str):
                keys.add(key.lower())
            _collect_jsonld_signals(value, keys, strings, urls)
    elif isinstance(node, list):
        for item in node:
            _collect_jsonld_signals(item, keys, strings, urls)
    elif isinstance(node, str):
        val = node.strip().lower()
        strings.add(val)
        try:
            parsed = urlsplit(val)
            host = parsed.hostname
        except ValueError:
            return
        if parsed.scheme in {"http", "https"} and host:
            urls.add((host, parsed.path))


def check_rights_and_fair2(repo_dir: Path, is_data_repo: bool = False) -> dict[str, Any]:
    """Check LICENSE/REUSE.toml presence and FAIR² JSON-LD/Croissant markers."""
    has_license = any(
        (repo_dir / name).is_file() for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")
    )
    has_reuse = (repo_dir / "REUSE.toml").is_file() or (repo_dir / ".reuse" / "dep5").is_file()
    findings: list[str] = []
    if not has_license:
        findings.append("missing root LICENSE file")

    detected_fair2 = [name for name in FAIR2_CANDIDATES if (repo_dir / name).is_file()]
    fair2_result: dict[str, Any] = {"applicable": bool(is_data_repo or detected_fair2), "files": detected_fair2}
    if fair2_result["applicable"]:
        has_context = False
        keys: set[str] = set()
        strings: set[str] = set()
        urls: set[tuple[str, str]] = set()
        ctx_keys: set[str] = set()
        for fname in detected_fair2:
            try:
                doc = json.loads((repo_dir / fname).read_text(encoding="utf-8"))
            except (ValueError, OSError):
                findings.append(f"invalid JSON in {fname}")
                continue
            if isinstance(doc, dict) and "@context" in doc:
                has_context = True
                ctx = doc["@context"]
                if isinstance(ctx, dict):
                    ctx_keys.update(k.lower() for k in ctx if isinstance(k, str))
            _collect_jsonld_signals(doc, keys, strings, urls)
        markers = {
            "jsonld_context": has_context,
            "schema_org": any(host in {"schema.org", "www.schema.org"} for host, _ in urls),
            "croissant": (
                any(host == "mlcommons.org" and path.startswith("/croissant") for host, path in urls)
                or any(k.startswith(("cr:", "sc:")) for k in keys)
                or bool(ctx_keys & {"cr", "sc"})
                or "sc:dataset" in strings
            ),
            "croissant_rai": (
                any(host == "mlcommons.org" and path.startswith("/croissant/rai") for host, path in urls)
                or any(k.startswith("rai:") for k in keys)
                or "rai" in ctx_keys
            ),
            "prov_o": (
                any(host == "www.w3.org" and path.startswith("/ns/prov") for host, path in urls)
                or any(k.startswith("prov:") for k in keys)
                or "prov" in ctx_keys
            ),
            "qudt_or_credit": (
                any(
                    host in {"qudt.org", "www.qudt.org", "casrai.org", "credit.niso.org"}
                    for host, _ in urls
                )
                or any(k.startswith(("qudt:", "credit:")) for k in keys)
                or bool(ctx_keys & {"qudt", "credit"})
            ),
        }
        fair2_result["checks"] = markers
        fair2_result["score"] = sum(1 for v in markers.values() if v)
        if not detected_fair2:
            findings.append("data repository missing croissant.json / fair2.jsonld / metadata.jsonld")

    return {
        "has_license": has_license,
        "has_reuse": has_reuse,
        "fair2": fair2_result,
        "passed": len(findings) == 0,
        "findings": findings,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check Renovate governance, licensing, and FAIR².")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository directory")
    parser.add_argument("--data-repo", action="store_true", help="Enable FAIR² data contract checks")
    parser.add_argument("--frozen-path", action="append", default=[], help="Expected ignorePaths glob")
    parser.add_argument(
        "--scope",
        choices=("all", "renovate", "rights"),
        default="all",
        help="Check scope to run and gate exit code on",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="Write JSON output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_dir = args.repo.resolve()
    report: dict[str, Any] = {"repo": str(repo_dir), "scope": args.scope}
    checks_passed: list[bool] = []
    if args.scope in ("all", "renovate"):
        renovate = check_renovate_governance(repo_dir, frozen_paths=args.frozen_path)
        report["renovate"] = renovate
        checks_passed.append(renovate["passed"])
    if args.scope in ("all", "rights"):
        rights = check_rights_and_fair2(repo_dir, is_data_repo=args.data_repo)
        report["rights_and_fair2"] = rights
        checks_passed.append(rights["passed"])
    report["passed"] = all(checks_passed)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
