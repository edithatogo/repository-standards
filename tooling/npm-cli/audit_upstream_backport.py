#!/usr/bin/env python3
"""Fail closed if a private backport lacks verified upstream-advisory coverage.

Native npm audit remains required for every other dependency. This additional
gate retains the original package's registry identity after a downstream fork
is given its own honest name. Network errors, changed advisories, unknown
advisories, missing coverage, and changed package bytes all fail the gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import urllib.request

ENDPOINT = "https://registry.npmjs.org/-/npm/v1/security/advisories/bulk"
RESPONSE_LIMIT = 256 * 1024


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def checked_path(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if "\\" in relative or path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Unsafe manifest path: " + relative)
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Manifest path uses a symlink: " + relative)
    destination = (root / Path(*path.parts)).resolve()
    if not destination.is_relative_to(root.resolve()):
        raise ValueError("Manifest path escapes its root: " + relative)
    return destination


def verify_advisories(current: list[dict], manifest: dict) -> int:
    reviewed = manifest["advisories"]
    by_url = {item["url"]: item for item in current}
    if len(by_url) != len(current):
        raise ValueError("Duplicate or ambiguous upstream advisory response")
    if set(by_url) != set(reviewed):
        raise ValueError("Upstream advisory set changed; security review required: " + json.dumps({
            "unreviewed": sorted(set(by_url) - set(reviewed)),
            "no_longer_returned": sorted(set(reviewed) - set(by_url)),
        }))
    for url, item in by_url.items():
        record = reviewed[url]
        if digest(canonical(item)) != record["upstream_record_sha256"]:
            raise ValueError("Upstream advisory changed; security review required: " + url)
        if record["status"] != "fixed_in_downstream_distribution":
            raise ValueError("Unresolved upstream advisory: " + url)
        if not record.get("patches") or not record.get("validation_evidence"):
            raise ValueError("Advisory lacks patch and validation evidence: " + url)
    return len(by_url)


def verify_package(root: Path, manifest: dict, installed: Path) -> None:
    archive = checked_path(root, manifest["distribution"]["archive"])
    if digest(archive.read_bytes()) != manifest["distribution"]["sha256"]:
        raise ValueError("Backport archive hash does not match its reviewed identity")
    expected = manifest["distribution"]
    expected_upstream = manifest["upstream"]
    with tarfile.open(archive, "r:gz") as source:
        contents = {}
        for member in source.getmembers():
            if member.isdir():
                continue
            path = PurePosixPath(member.name)
            if not member.isfile() or not path.parts or path.parts[0] != "package" or ".." in path.parts:
                raise ValueError("Unexpected member in package archive")
            relative = PurePosixPath(*path.parts[1:]).as_posix()
            if relative in contents:
                raise ValueError("Duplicate package archive member: " + relative)
            data = source.extractfile(member)
            if data is None:
                raise ValueError("Missing package member data")
            value = data.read()
            destination = checked_path(installed, relative)
            if not destination.is_file() or destination.read_bytes() != value:
                raise ValueError("Installed backport bytes differ from reviewed archive: " + relative)
            contents[relative] = value
    actual_files = set()
    for path in installed.rglob("*"):
        if path.is_symlink():
            raise ValueError("Unexpected symlink in installed backport")
        if path.is_file():
            actual_files.add(path.relative_to(installed).as_posix())
    if actual_files != set(contents):
        raise ValueError("Installed backport contains extra or missing files")
    package = json.loads(contents["package.json"])
    if package["name"] != expected["name"] or package["version"] != expected["version"]:
        raise ValueError("Downstream package identity mismatch")
    pedigree = package["x-upstream-security-backport"]
    if pedigree["name"] != expected_upstream["name"] or pedigree["version"] != expected_upstream["version"]:
        raise ValueError("Original upstream identity is missing or changed")
    if package["name"] == expected_upstream["name"] or package.get("private") is not True:
        raise ValueError("Expected an explicitly private downstream distribution")
    npm = manifest["npm_distribution"]
    if digest(checked_path(root, npm["archive"]).read_bytes()) != npm["sha256"]:
        raise ValueError("Unbundled npm archive identity changed")
    for path, expected_hash in manifest["evidence_files"].items():
        if digest(checked_path(root, path).read_bytes()) != expected_hash:
            raise ValueError("Review evidence hash changed: " + path)
    evidence_names = set(manifest["evidence_files"])
    for url, item in manifest["advisories"].items():
        if not set(item["patches"]).issubset(evidence_names):
            raise ValueError("Advisory references unverified patches: " + url)
        if not set(item["validation_evidence"]).issubset(evidence_names):
            raise ValueError("Advisory references unverified test evidence: " + url)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate advisory response field")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("Nonfinite advisory response field")


def read_response(response, upstream):
    raw = response.read(RESPONSE_LIMIT + 1)
    if not 0 < len(raw) <= RESPONSE_LIMIT:
        raise ValueError("Upstream advisory response outside size limit")
    current = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    name = upstream["name"]
    if (not isinstance(current, dict) or set(current) != {name}
            or not isinstance(current[name], list)
            or any(not isinstance(item, dict) or not isinstance(item.get("url"), str)
                   for item in current[name])):
        raise ValueError("Unexpected upstream advisory response")
    return current, raw


def retain_response(path, raw, source_root, installed):
    """Retain the exact public response for review, never use it as approval."""
    path = path.absolute()
    if (".." in path.parts or any(p.is_symlink() for p in (path, *path.parents))
            or any(path.resolve().is_relative_to(root.resolve())
                   for root in (source_root, installed))):
        raise ValueError("Response evidence must be outside source and installed directories")
    with path.open("xb") as output:
        output.write(raw)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--installed", required=True, type=Path)
    parser.add_argument("--response-evidence", type=Path,
                        help="Retain the bounded public registry response for review")
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema_version") != 1 or manifest.get("qualification_status") != "qualified":
        raise ValueError("Backport is not qualified")
    verify_package(manifest_path.parent, manifest, args.installed.resolve())
    upstream = manifest["upstream"]
    request = urllib.request.Request(ENDPOINT,
        data=json.dumps({upstream["name"]: [upstream["version"]]}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "repository-standards-backport-audit"})
    with urllib.request.urlopen(request, timeout=30) as response:
        current, raw = read_response(response, upstream)
    if args.response_evidence is not None:
        retain_response(args.response_evidence, raw, manifest_path.parent, args.installed)
    count = verify_advisories(current[upstream["name"]], manifest)
    print(json.dumps({"status": "passed", "upstream": upstream, "reviewed_advisories": count,
        "installed_distribution": manifest["distribution"]["name"],
        "note": "Original upstream advisory identity was checked independently of native npm audit"}, indent=2))


if __name__ == "__main__":
    main()
