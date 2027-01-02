"""Collect advisory evidence for an exact local image; never approve release."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.parse
import urllib.request


VERSION = "0.121.3"
SOURCE_COMMIT = "cd1f23eb50dfb52647090158f453c7359172591f"
ARCHIVE_URL = (
    "https://github.com/anchore/grype/releases/download/v0.121.3/"
    "grype_0.121.3_linux_amd64.tar.gz"
)
ARCHIVE_SIZE = 32643999
ARCHIVE_SHA256 = "e9da18cc1429e786722e32161288103600efffd8e483c90761f90485bd1bec85"
CONFIG = Path(__file__).with_name("grype.yaml")
IMAGE = re.compile(r"localhost/offline-ai-security@sha256:[0-9a-f]{64}")
FAILURE = "Image vulnerability evidence collection failed"
OSV_QUERY = "https://api.osv.dev/v1/query"
GIT_VULNERABLE_TAG = "a018953688f1b10bddf91bff8747068f5f4746a4"  # Git v2.56.0
GIT_HIGH_ADVISORIES = {"CVE-2026-105437", "CVE-2026-111760"}
OSV_EVIDENCE = ("git-osv-baseline.json", "git-osv-candidate.json")


class EvidenceError(RuntimeError):
    """A fixed diagnostic without scanner output or caller-provided values."""


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download_tool(
    work,
    tool="grype",
    url=ARCHIVE_URL,
    size_expected=ARCHIVE_SIZE,
    sha256=ARCHIVE_SHA256,
    failure=FAILURE,
):
    archive = work / f"{tool}.tar.gz"
    size = 0
    with urllib.request.urlopen(url, timeout=60) as response:
        if urllib.parse.urlsplit(response.geturl()).scheme != "https":
            raise EvidenceError(failure)
        with archive.open("xb") as output:
            while block := response.read(1024 * 1024):
                size += len(block)
                if size > size_expected:
                    raise EvidenceError(failure)
                output.write(block)
    if size != size_expected or digest(archive) != sha256:
        raise EvidenceError(failure)
    binary = work / tool
    with tarfile.open(archive, "r:gz") as bundle:
        member = bundle.getmember(tool)
        if not member.isfile():
            raise EvidenceError(failure)
        with bundle.extractfile(member) as source, binary.open("xb") as output:
            shutil.copyfileobj(source, output)
    binary.chmod(0o700)
    return binary


def command(arguments, environment, timeout=60):
    # Raw findings and tool diagnostics never enter workflow logs. The receipt
    # identifies the failed stage; the complete JSON report remains an artifact.
    return subprocess.run(
        [str(arg) for arg in arguments], check=True, env=environment,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=timeout,
    ).stdout


def save_json(path, contents):
    data = json.loads(contents)
    with path.open("xb") as output:
        output.write(contents)
    return data


def collect(image, evidence, work, os_packages=None):
    # This standalone collector and its scanner subprocess share a private
    # creation mask; restore it for callers such as the source-only test suite.
    previous_mask = os.umask(0o077)
    try:
        return _collect(image, evidence, work, os_packages)
    finally:
        os.umask(previous_mask)


def osv_git_advisories(commit, path):
    request = urllib.request.Request(
        OSV_QUERY, data=json.dumps({"commit": commit}).encode("ascii"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    limit = 2 * 1024 * 1024
    with urllib.request.urlopen(request, timeout=45) as response:
        body = response.read(limit + 1)
        if response.geturl() != OSV_QUERY or len(body) > limit:
            raise EvidenceError(FAILURE)
    report = save_json(path, body)
    if not isinstance(report, dict) or report.keys() - {"vulns"}:
        raise EvidenceError(FAILURE)
    advisories = report.get("vulns", [])
    if not isinstance(advisories, list):
        raise EvidenceError(FAILURE)
    ids = set()
    for advisory in advisories:
        if not isinstance(advisory, dict) or not isinstance(advisory.get("id"), str):
            raise EvidenceError(FAILURE)
        aliases = advisory.get("aliases", [])
        if not isinstance(aliases, list) or not all(isinstance(item, str) for item in aliases):
            raise EvidenceError(FAILURE)
        ids.add(advisory["id"])
        ids.update(aliases)
    return ids


def audit_local_git(image, evidence, arguments, environment, os_packages):
    os_record = json.loads(os_packages.read_bytes())
    git = os_record["local_git"]
    version, sha = git["version"], git["sha256"]
    if git["architecture"] != "amd64" or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise EvidenceError(FAILURE)
    upstream = git.get("origin") == "upstream"
    if upstream:
        source = os_record["git_source"]
        commit = git["tag_commit"]
        if (os_record["status"] != "installed" or version != source["version"]
                or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
                or not re.fullmatch(r"[0-9a-f]{40}", commit) or commit != source["tag_commit"]
                or not re.fullmatch(r"[0-9a-f]{64}", git["source_sha256"])
                or git["source_sha256"] != source["sha256"]):
            raise EvidenceError(FAILURE)
        package = f"cpe:2.3:a:git:git:{version}:*:*:*:*:*:*:*"
        target, arguments = "cpe", arguments + [package]
    else:
        if (os_record["status"] != "prepared" or "origin" in git
                or not re.fullmatch(r"[0-9][A-Za-z0-9.+:~\-]*", version)):
            raise EvidenceError(FAILURE)
        package = ("pkg:deb/debian/git@" + urllib.parse.quote(version, safe="") +
                   "?arch=amd64&distro=debian-13")
        target, arguments = "purl", arguments + [package, "--distro", "debian:13"]
    binary = "/usr/local/bin/git"
    actual = command(["docker", "run", "--rm", "--pull=never", "--network=none",
                      "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                      "--user=65534:65534", "--entrypoint=sha256sum", image, binary],
                     environment).decode("ascii").strip()
    if actual != f"{sha}  {binary}":
        raise EvidenceError(FAILURE)
    # The image has no Git dpkg record. Scan its declared identity with the same
    # database and policy after confirming the image contains its exact binary.
    report = save_json(evidence / "git.grype.json", command(
        arguments + ["--output", "json"],
        {**environment, "GRYPE_DB_AUTO_UPDATE": "false"}, timeout=120))
    if (report.get("source") != {"type": target, "target": package}
            or not isinstance(report.get("matches"), list)
            or not isinstance(report.get("ignoredMatches", []), list)):
        raise EvidenceError(FAILURE)
    receipt = {"binary_sha256": sha, "package": package,
               "matches": len(report["matches"]), "ignored_matches": len(report.get("ignoredMatches", [])),
               "os_packages_receipt_sha256": digest(os_packages)}
    if upstream:
        # A missing NVD CPE entry can yield no matches. Check the affected
        # and built source tags against upstream Git ranges in OSV as well.
        baseline = osv_git_advisories(GIT_VULNERABLE_TAG, evidence / OSV_EVIDENCE[0])
        candidate = osv_git_advisories(commit, evidence / OSV_EVIDENCE[1])
        if not GIT_HIGH_ADVISORIES <= baseline or GIT_HIGH_ADVISORIES & candidate:
            raise EvidenceError(FAILURE)
        receipt.update({"origin": "upstream", "tag_commit": commit, "source_sha256": git["source_sha256"],
                        "osv_baseline_commit": GIT_VULNERABLE_TAG,
                        "osv_confirmed_fixes": sorted(GIT_HIGH_ADVISORIES),
                        "osv_candidate_advisories": sorted(candidate)})
    return receipt


def _collect(image, evidence, work, os_packages):
    evidence = evidence / "vulnerability"
    evidence.mkdir(mode=0o700, parents=True, exist_ok=False)
    receipt = {
        "schema_version": 1,
        "kind": "offline-image-vulnerability-evidence",
        "status": "failed",
        "last_stage": "preflight",
        "review_pending": True,
        "vulnerability_review_qualified": False,
        "release_qualified": False,
        "scope": "all-layers",
        "scanner": {
            "name": "grype", "version": VERSION,
            "source_commit": SOURCE_COMMIT, "archive_url": ARCHIVE_URL,
            "archive_size": ARCHIVE_SIZE, "archive_sha256": ARCHIVE_SHA256,
        },
    }
    try:
        if not IMAGE.fullmatch(image):
            raise EvidenceError(FAILURE)
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise EvidenceError(FAILURE)
        work.mkdir(mode=0o700, parents=True, exist_ok=False)
        work = work.resolve(strict=True)
        # The explicit policy file and an isolated DB cache are authoritative;
        # inherited Grype/Syft settings cannot add hidden ignores or exclusions.
        environment = {key: value for key, value in os.environ.items()
                       if not key.startswith(("GRYPE_", "SYFT_"))}
        environment["GRYPE_DB_CACHE_DIR"] = str(work / "db")
        config = evidence / "grype.yaml"
        config.write_bytes(CONFIG.read_bytes())
        receipt["image"] = image
        receipt["last_stage"] = "image-identity"
        inspected = json.loads(command(["docker", "image", "inspect", image], environment))
        if (not isinstance(inspected, list) or len(inspected) != 1
                or image not in inspected[0].get("RepoDigests", [])
                or inspected[0].get("Os") != "linux"
                or inspected[0].get("Architecture") != "amd64"
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", inspected[0].get("Id", ""))):
            raise EvidenceError(FAILURE)
        receipt["image_id"] = inspected[0]["Id"]
        receipt["last_stage"] = "tool-download"
        binary = download_tool(work)
        arguments = [binary, "--config", config]
        receipt["last_stage"] = "tool-version"
        version = save_json(evidence / "grype-version.json", command(
            arguments + ["version", "--output", "json"], environment))
        if version.get("version", "").removeprefix("v") != VERSION:
            raise EvidenceError(FAILURE)
        receipt["last_stage"] = "scan"
        report_path = evidence / "grype.json"
        command(arguments + ["docker:" + image, "--scope", "all-layers",
                             "--output", "json", "--file", report_path],
                environment, timeout=1200)
        report = json.loads(report_path.read_bytes())
        if (not isinstance(report.get("matches"), list)
                or not isinstance(report.get("ignoredMatches", []), list)
                or report.get("source", {}).get("type") != "image"
                or report["source"].get("target", {}).get("imageID") != receipt["image_id"]
                or report.get("descriptor", {}).get("name") != "grype"
                or report["descriptor"].get("version", "").removeprefix("v") != VERSION):
            raise EvidenceError(FAILURE)
        names = ["grype.json", "grype-version.json", "grype-db-status.json", "grype.yaml"]
        if os_packages is not None:
            receipt["last_stage"] = "local-git"
            receipt["local_git"] = audit_local_git(image, evidence, arguments, environment, os_packages)
            names.append("git.grype.json")
            if receipt["local_git"].get("origin") == "upstream":
                names.extend(OSV_EVIDENCE)
        receipt["last_stage"] = "database-provenance"
        database = save_json(evidence / "grype-db-status.json", command(
            arguments + ["db", "status", "--output", "json"], environment))
        if (database.get("valid") is not True or database.get("error")
                or not database.get("built") or not database.get("schemaVersion")
                or not database.get("from")):
            raise EvidenceError(FAILURE)
        database_path = Path(database["path"]).resolve(strict=True)
        if not database_path.is_relative_to(work / "db"):
            raise EvidenceError(FAILURE)
        receipt["database_sha256"] = digest(database_path)
        receipt["evidence_sha256"] = {name: digest(evidence / name) for name in names}
        receipt["matches"] = len(report["matches"])
        receipt["ignored_matches"] = len(report.get("ignoredMatches", []))
        receipt["collected_at"] = datetime.now(timezone.utc).isoformat()
        receipt["last_stage"] = "complete"
        receipt["status"] = "review_pending"
    except Exception:
        # Preserve a fixed failure receipt even for download, parser, DB, timeout,
        # or process errors. No exception text or raw package data is published.
        raise EvidenceError(FAILURE) from None
    finally:
        with (evidence / "receipt.json").open("x", encoding="utf-8") as output:
            json.dump(receipt, output, indent=2, sort_keys=True)
            output.write("\n")


def main(argv=None):
    try:
        arguments = sys.argv[1:] if argv is None else argv
        if len(arguments) not in (3, 4):
            raise EvidenceError(FAILURE)
        collect(arguments[0], Path(arguments[1]), Path(arguments[2]),
                Path(arguments[3]) if len(arguments) == 4 else None)
    except Exception:
        print(FAILURE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
