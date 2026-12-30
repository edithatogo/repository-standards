"""Bounded SEC-21 same-run build archive verification.

This verifies transport, not authenticity of the producer, release provenance,
inventory completeness, or authority to publish. Expected identities come from
the same-run build job and provider metadata, not from the downloaded archive.
"""

import argparse
import hashlib
import io
import json
import re
import stat
import zipfile
from pathlib import Path

FILENAME = "sec21_canary-0.1.0-py3-none-any.whl"
MAX_BYTES = 1024 * 1024
F05_MAX_BYTES = 64 * 1024 * 1024
PAYLOAD_FILE = "payload.whl"
NATIVE_PAYLOAD_FILE = "payload.native"


def wheel_filename(value):
    """Accept only a bounded, portable single wheel basename."""
    if not isinstance(value, str) or len(value) > 240 or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.+!-]*\.whl", value):
        raise ValueError("unsupported_wheel_filename")
    # Wheel distribution and version are escaped fields; build tag is optional.
    parts = value[:-4].split("-")
    if len(parts) not in (5, 6) or not all(parts):
        raise ValueError("unsupported_wheel_filename")
    return value


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def native_archive_filename(value):
    """Accept a bounded flat name; this does not inspect the native archive."""
    if not isinstance(value, str) or len(value) > 240 or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.+-]*\.(?:tar\.gz|zip)", value):
        raise ValueError("unsupported_native_archive_filename")
    return value


def verify_transport(raw, metadata, *, artifact_id, run_id, repository_id,
                     head_sha, archive_digest, payload_digest, filename=FILENAME, run_attempt=None,
                     artifact_kind="python_wheel", expected_size=None):
    """Return the verified artifact bytes and a non-authorizing receipt."""
    if artifact_kind == "python_wheel":
        filename = wheel_filename(filename)
    elif artifact_kind == "native_binary_archive":
        filename = native_archive_filename(filename)
        if run_attempt is None:
            raise ValueError("run_attempt_required")
        if type(expected_size) is not int or not 0 < expected_size <= F05_MAX_BYTES:
            raise ValueError("invalid_expected_native_size")
    else:
        raise ValueError("unsupported_artifact_kind")
    limit = MAX_BYTES if run_attempt is None else F05_MAX_BYTES
    if run_attempt is None and filename != FILENAME:
        raise ValueError("run_attempt_required")
    if run_attempt is not None and (type(run_attempt) is not int or not 0 < run_attempt < 2**31):
        raise ValueError("invalid_run_attempt")
    for identity in (artifact_id, run_id, repository_id):
        if type(identity) is not int or not 0 < identity < 2**63:
            raise ValueError("invalid_expected_identity")
    for value, length in ((head_sha, 40), (archive_digest, 64), (payload_digest, 64)):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{%d}" % length, value) or not value.strip("0"):
            raise ValueError("invalid_expected_digest")
    if not isinstance(raw, bytes) or not 0 < len(raw) <= limit:
        raise ValueError("invalid_archive_size")
    if not isinstance(metadata, dict) or not isinstance(metadata.get("workflow_run"), dict):
        raise ValueError("invalid_artifact_metadata")
    run = metadata["workflow_run"]
    for actual, expected in ((metadata.get("id"), artifact_id), (run.get("id"), run_id),
                             (run.get("repository_id"), repository_id),
                             (metadata.get("size_in_bytes"), len(raw))):
        if type(actual) is not int or actual != expected:
            raise ValueError("artifact_identity_mismatch")
    if run_attempt is not None:
        if (metadata.get("name") != f"f05-build-{run_id}-{run_attempt}-{filename}"
                or type(run.get("head_repository_id")) is not int
                or run["head_repository_id"] != repository_id):
            raise ValueError("build_attempt_or_head_repository_mismatch")
    if run.get("head_sha") != head_sha or metadata.get("expired") is not False:
        raise ValueError("artifact_identity_mismatch")
    if metadata.get("digest") != "sha256:" + archive_digest or sha256(raw) != archive_digest:
        raise ValueError("archive_digest_mismatch")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) != 1 or entries[0].filename != filename:
                raise ValueError("unexpected_archive_members")
            entry = entries[0]
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if mode not in (0, stat.S_IFREG) or entry.flag_bits & 1 or not 0 < entry.file_size <= limit:
                raise ValueError("invalid_archive_member")
            if artifact_kind == "native_binary_archive" and entry.file_size != expected_size:
                raise ValueError("contract_artifact_size_mismatch")
            with archive.open(entry) as stream:
                payload = stream.read(limit + 1)
            if len(payload) != entry.file_size or sha256(payload) != payload_digest:
                raise ValueError("payload_digest_mismatch")
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
        raise ValueError("archive_unreadable") from None
    receipt = {
        "schema_version": 1,
        "status": "transport_verified",
        "artifact_id": artifact_id,
        "run_id": run_id,
        "repository_id": repository_id,
        "provider_head_sha": head_sha,
        "archive_sha256": archive_digest,
        "archive_bytes": len(raw),
        "payload_filename": filename,
        "run_attempt": run_attempt,
        "payload_sha256": payload_digest,
        "payload_bytes": len(payload),
        "hosted_attestation_verified": False,
        "publish_authorized": False,
        "write_authorized": False,
        "slsa_level_claim": "none",
    }
    if artifact_kind == "native_binary_archive":
        receipt.update({
            "artifact_kind": "native_binary_archive",
            "disposition": "held",
            "native_members_verified": False,
            "inventory_completeness_verified": False,
            "production_support_approved": False,
        })
    return payload, receipt


def read_bounded(path, limit=MAX_BYTES):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("input_too_large")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--artifact-id", type=int, required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--repository-id", type=int, required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--archive-digest", required=True)
    parser.add_argument("--payload-digest", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--filename", default=FILENAME)
    parser.add_argument("--run-attempt", type=int)
    parser.add_argument("--expected-size", type=int)
    parser.add_argument("--artifact-kind", choices=("python_wheel", "native_binary_archive"),
                        default="python_wheel")
    args = parser.parse_args()
    try:
        raw = read_bounded(args.archive, F05_MAX_BYTES if args.run_attempt is not None else MAX_BYTES)
        meta = json.loads(read_bounded(args.metadata))
        payload, receipt = verify_transport(
            raw, meta, artifact_id=args.artifact_id, run_id=args.run_id,
            repository_id=args.repository_id, head_sha=args.head_sha,
            archive_digest=args.archive_digest.removeprefix("sha256:"),
            payload_digest=args.payload_digest, filename=args.filename, run_attempt=args.run_attempt,
            artifact_kind=args.artifact_kind, expected_size=args.expected_size,
        )
        if args.expected_size is not None and args.expected_size != len(payload):
            raise ValueError("contract_artifact_size_mismatch")
        args.output.mkdir(mode=0o700)
        output_name = FILENAME if args.run_attempt is None else PAYLOAD_FILE
        if args.artifact_kind == "native_binary_archive":
            output_name = NATIVE_PAYLOAD_FILE
        with (args.output / output_name).open("xb") as stream:
            stream.write(payload)
        with (args.output / "transport-receipt.json").open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    except (OSError, ValueError, RecursionError):
        print("SEC-21 build transport verification failed")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
