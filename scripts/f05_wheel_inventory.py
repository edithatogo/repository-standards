"""Metadata-only wheel inventory for the initial F05 transport profile.

The artifact is not installed or executed. Only three bounded members of the
verified wheel are presented to Syft's Python installed-package cataloger.
A successful receipt establishes package identity parity, not a complete
dependency inventory, signature trust, or publication authorization.
"""

import argparse
import email.parser
import hashlib
import io
import json
import re
import stat
import zipfile
from pathlib import Path
from urllib.parse import unquote

from .grype_scan import inventory_summary
from .sec21_artifact_transport import F05_MAX_BYTES, PAYLOAD_FILE, read_bounded, wheel_filename

MEMBER_LIMIT = 4 * 1024 * 1024
REPORT_LIMIT = 16 * 1024 * 1024
SYFT_ARCHIVE_SHA256 = "8bf6b1b9f1cd0b9eaca595f8f4b45f5d2815850a5b0f78d31fac0023772d24e8"
REPORT_NAMES = ("canonical.syft.json", "sbom.spdx.json", "sbom.cyclonedx.json")
METADATA_NAMES = ("METADATA", "WHEEL", "RECORD")
SCAN_DIR = "package.dist-info"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def normalize_name(value):
    return re.sub(r"[-_.]+", "-", value).lower()


def verified_wheel(verified):
    receipt = json.loads(read_bounded(verified / "transport-receipt.json"))
    filename = wheel_filename(receipt["payload_filename"])
    raw = read_bounded(verified / PAYLOAD_FILE, F05_MAX_BYTES)
    if (receipt.get("status") != "transport_verified"
            or type(receipt.get("run_attempt")) is not int
            or receipt.get("payload_sha256") != digest(raw)
            or receipt.get("payload_bytes") != len(raw)
            or receipt.get("publish_authorized") is not False
            or receipt.get("write_authorized") is not False
            or receipt.get("hosted_attestation_verified") is not False
            or receipt.get("slsa_level_claim") != "none"):
        raise ValueError("invalid_transport_receipt")
    prefix = "-".join(filename[:-4].split("-")[:2]) + ".dist-info/"
    selected = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 8192 or len({entry.filename for entry in entries}) != len(entries):
            raise ValueError("invalid_wheel_inventory")
        for name in METADATA_NAMES:
            try:
                entry = archive.getinfo(prefix + name)
            except KeyError:
                raise ValueError("missing_wheel_metadata") from None
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if mode not in (0, stat.S_IFREG) or entry.flag_bits & 1 or not 0 < entry.file_size <= MEMBER_LIMIT:
                raise ValueError("invalid_wheel_metadata_member")
            with archive.open(entry) as stream:
                value = stream.read(MEMBER_LIMIT + 1)
            if len(value) != entry.file_size:
                raise ValueError("invalid_wheel_metadata_size")
            selected[name] = value
    metadata = email.parser.BytesParser().parsebytes(selected["METADATA"], headersonly=True)
    name, version = metadata.get_all("Name", []), metadata.get_all("Version", [])
    if (len(name) != 1 or len(version) != 1
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,239}", name[0])
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+!]{0,127}", version[0])
            or normalize_name(name[0]) != normalize_name(filename.split("-")[0])
            or version[0] != filename.split("-")[1]):
        raise ValueError("wheel_metadata_identity_mismatch")
    return receipt, selected, (normalize_name(name[0]), version[0]), prefix


def prepare(verified, scan_input):
    _, selected, _, _ = verified_wheel(verified)
    scan_input.mkdir(mode=0o700)
    directory = scan_input / SCAN_DIR
    directory.mkdir(mode=0o700)
    # No archive member name or caller-provided filename selects a local path.
    for name in METADATA_NAMES:
        with (directory / name).open("xb") as stream:
            stream.write(selected[name])


def check_package_parity(documents, expected):
    if len(documents) != 3:
        raise ValueError("missing_inventory_formats")
    counts = [inventory_summary(doc)["identified_packages"] for doc in documents]
    canonical, spdx, cdx = documents
    identities = [
        [item["purl"] for item in canonical["artifacts"] if item.get("purl")],
        [ref["referenceLocator"] for item in spdx["packages"]
         for ref in item.get("externalRefs", []) if ref.get("referenceType") == "purl"],
        [item["purl"] for item in cdx["components"] if item.get("purl")],
    ]
    if counts != [1, 1, 1] or any(len(items) != 1 for items in identities):
        raise ValueError("wheel_package_parity_failed")
    purl = identities[0][0]
    if any(items != [purl] for items in identities):
        raise ValueError("wheel_package_parity_failed")
    if unquote(purl) != f"pkg:pypi/{expected[0]}@{expected[1]}":
        raise ValueError("wheel_package_identity_failed")
    return purl


def finalize(verified, scan_input, evidence, source_sha, standards_sha, retain_inventory):
    receipt, selected, expected, prefix = verified_wheel(verified)
    directory = scan_input / SCAN_DIR
    observed = {path.relative_to(scan_input).as_posix() for path in scan_input.rglob("*") if path.is_file()}
    if directory.is_symlink() or observed != {f"{SCAN_DIR}/{name}" for name in METADATA_NAMES} or any(
            (directory / name).is_symlink()
            or read_bounded(directory / name, MEMBER_LIMIT) != selected[name]
            for name in METADATA_NAMES):
        raise ValueError("inventory_input_changed")
    raw_reports = [read_bounded(evidence / name, REPORT_LIMIT) for name in REPORT_NAMES]
    documents = [json.loads(raw) for raw in raw_reports]
    purl = check_package_parity(documents, expected)
    for sha in (source_sha, standards_sha):
        if not re.fullmatch(r"[0-9a-f]{40}", sha) or not sha.strip("0"):
            raise ValueError("invalid_source_identity")
    receipt.update({
        "inventory_status": "format_parity_verified",
        "inventory_scope": "verified wheel metadata only; not dependency or runtime completeness",
        "source_checkout_sha": source_sha,
        "standards_sha": standards_sha,
        "network_isolation": "linux-network-namespace",
        "syft_version": "1.58.0",
        "syft_archive_sha256": SYFT_ARCHIVE_SHA256,
        "wheel_members": {prefix + name: digest(selected[name]) for name in METADATA_NAMES},
        "inventory_member_directory": SCAN_DIR,
        "inventory": {name: {"sha256": digest(raw), "identified_packages": 1}
                      for name, raw in zip(REPORT_NAMES, raw_reports, strict=True)},
        "raw_inventory_retained": retain_inventory,
    })
    if retain_inventory:
        receipt["package_purl"] = purl
    else:
        for name in REPORT_NAMES:
            (evidence / name).unlink()
    with (evidence / "transport-receipt.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "finalize"))
    parser.add_argument("--verified", type=Path, required=True)
    parser.add_argument("--scan-input", type=Path, required=True)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--source-sha")
    parser.add_argument("--standards-sha")
    parser.add_argument("--retain-inventory", action="store_true")
    args = parser.parse_args()
    try:
        if args.operation == "prepare":
            prepare(args.verified, args.scan_input)
        else:
            if args.evidence is None or args.source_sha is None or args.standards_sha is None:
                raise ValueError("finalize_context_required")
            finalize(args.verified, args.scan_input, args.evidence,
                     args.source_sha, args.standards_sha, args.retain_inventory)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, RuntimeError, zipfile.BadZipFile):
        print("F05 wheel metadata inventory verification failed")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
