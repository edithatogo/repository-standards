"""Bind the reviewed Wolfi advisory dispositions to one verified hosted scan."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

CATALOG = Path(__file__).with_name("wolfi-image-review.json")
SQLITE = Path(__file__).with_name("sqlite-backports.json")
IMAGE = re.compile(r"localhost/offline-ai-security@sha256:[0-9a-f]{64}\Z")
FTS5_PROBE = (
    "import sqlite3\n"
    "con = sqlite3.connect(':memory:')\n"
    "con.execute('CREATE VIRTUAL TABLE t1 USING fts5(x)')\n"
    "con.execute('CREATE VIRTUAL TABLE t2 USING fts5(y)')\n"
    "con.execute(\"INSERT INTO t1 VALUES(replace(hex(zeroblob(1024)), '00', 'alpha beta '))\")\n"
    "con.execute('INSERT INTO t2 VALUES(2)')\n"
    "assert con.execute(\"SELECT rowid, typeof(t1), substr(highlight(t1,0,'[',']'),1,7) FROM t1('alpha')\").fetchall() == [(1, 'null', '[alpha]')]\n"
    "try:\n"
    "    con.execute(\"SELECT (SELECT sum(rowid) FROM (SELECT rowid FROM t1('alpha OR beta') ORDER BY rank)), "
    "(SELECT length(highlight(y, 0, '[', ']')) FROM t2)\").fetchall()\n"
    "except sqlite3.OperationalError as exc:\n"
    "    assert str(exc) == 'no such cursor'\n"
    "else:\n"
    "    raise SystemExit(2)\n"
)


def verify_image_backports(image: str) -> dict:
    sqlite = json.loads(SQLITE.read_bytes())
    required = {
        "/usr/lib/libsqlite3.so.3.55.0",
        "/usr/share/doc/sqlite-local.sha256",
        f"/var/lib/db/sbom/{sqlite['package']}-{sqlite['package_version']}.spdx.json",
    }
    if set(sqlite["files"]) != required or not all(
        re.fullmatch("[a-f0-9]{64}", digest) for digest in sqlite["files"].values()
    ):
        raise ValueError("The sqlite backport evidence is incomplete")
    runner = [
        "docker", "run", "--rm", "--pull=never", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
    ]
    checksums = subprocess.check_output(
        runner + ["--entrypoint", "sha256sum", image, "--", *sqlite["files"]],
        timeout=45,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    expected = "".join(f"{digest}  {name}\n" for name, digest in sqlite["files"].items())
    if checksums != expected:
        raise ValueError("The sqlite runtime or provenance differs from the reviewed bytes")
    subprocess.check_call(
        runner + ["--entrypoint", "python", image, "-I", "-B", "-c", FTS5_PROBE],
        timeout=45,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return {sqlite["package"]: sqlite}


def review_image(image: str, evidence: Path, *, backports: dict | None = None) -> dict:
    folder = evidence / "vulnerability"
    receipt = json.loads((folder / "receipt.json").read_bytes())
    contents = (folder / "grype.json").read_bytes()
    report = json.loads(contents)
    advisories = report["matches"]
    ignored = report.get("ignoredMatches", [])
    review_bytes = CATALOG.read_bytes()
    catalog = json.loads(review_bytes)
    report_digest = hashlib.sha256(contents).hexdigest()
    if (
        not IMAGE.fullmatch(image)
        or receipt["image"] != image
        or receipt["kind"] != "offline-image-vulnerability-evidence"
        or receipt["schema_version"] != 1
        or receipt["status"] != "review_pending"
        or receipt["scope"] != "all-layers"
        or receipt["last_stage"] != "complete"
        or receipt["evidence_sha256"]["grype.json"] != report_digest
        or receipt["image_id"] != report["source"]["target"]["imageID"]
        or report["distro"]["name"] != "wolfi"
        or not isinstance(advisories, list)
        or not isinstance(ignored, list)
        or receipt["matches"] != len(advisories)
        or receipt["ignored_matches"] != len(ignored)
        or catalog["schema_version"] != 1
        or catalog["kind"] != "offline-wolfi-advisory-review"
    ):
        raise ValueError("Image review inputs do not agree")

    findings = []
    for match in advisories:
        advisory, package = match["vulnerability"], match["artifact"]
        identity = {
            "advisory": advisory["id"],
            "package": package["name"],
            "version": package["version"],
            "severity": advisory["severity"],
        }
        expected = catalog["findings"].get(identity["advisory"])
        disposition = "unreviewed"
        if expected and all(expected[key] == identity[key] for key in ("package", "version", "severity")):
            disposition = expected["disposition"]
            if disposition not in {"replacement_pending", "vendor_backport_unverified"}:
                raise ValueError("An advisory requires runtime evidence")
        proof = (backports or {}).get(identity["package"])
        if (
            proof is not None
            and identity["version"] == proof["package_version"]
            and identity["advisory"] in proof["findings"]
            and disposition != "unreviewed"
        ):
            disposition = "verified_backport"
        findings.append({**identity, "disposition": disposition})
    blocked = any(match["disposition"] != "verified_backport" for match in findings)
    return {
        "schema_version": 1,
        "kind": catalog["kind"],
        "status": "blocked" if blocked or ignored else "passed",
        "image": image,
        "report_sha256": report_digest,
        "review_catalog_sha256": hashlib.sha256(review_bytes).hexdigest(),
        "database_sha256": receipt["database_sha256"],
        "ignored_matches": len(ignored),
        "backport_catalog_sha256": {
            name: hashlib.sha256(file.read_bytes()).hexdigest()
            for name, file in (("sqlite-libs", SQLITE),)
            if name in (backports or {})
        },
        "findings": findings,
    }


def main() -> int:
    try:
        _, image, location = sys.argv
        if not IMAGE.fullmatch(image):
            raise ValueError("Invalid image identity")
        evidence = Path(location)
        review = review_image(image, evidence, backports=verify_image_backports(image))
        with (evidence / "wolfi-image-disposition.json").open("x", encoding="utf-8") as stream:
            json.dump(review, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("Wolfi image review could not verify the scan receipt", file=sys.stderr)
        return 2
    if review["status"] != "passed":
        print("Wolfi image review found unresolved or ignored advisories", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
