"""Bounded SEC-21 public canary archive verification.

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


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_transport(raw, metadata, *, artifact_id, run_id, repository_id,
                     head_sha, archive_digest, payload_digest):
    """Return the verified fixture bytes and a non-authorizing receipt."""
    for identity in (artifact_id, run_id, repository_id):
        if type(identity) is not int or not 0 < identity < 2**63:
            raise ValueError("invalid_expected_identity")
    for value, length in ((head_sha, 40), (archive_digest, 64), (payload_digest, 64)):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{%d}" % length, value) or not value.strip("0"):
            raise ValueError("invalid_expected_digest")
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("invalid_archive_size")
    if not isinstance(metadata, dict) or not isinstance(metadata.get("workflow_run"), dict):
        raise ValueError("invalid_artifact_metadata")
    run = metadata["workflow_run"]
    for actual, expected in ((metadata.get("id"), artifact_id), (run.get("id"), run_id),
                             (run.get("repository_id"), repository_id),
                             (metadata.get("size_in_bytes"), len(raw))):
        if type(actual) is not int or actual != expected:
            raise ValueError("artifact_identity_mismatch")
    if run.get("head_sha") != head_sha or metadata.get("expired") is not False:
        raise ValueError("artifact_identity_mismatch")
    if metadata.get("digest") != "sha256:" + archive_digest or sha256(raw) != archive_digest:
        raise ValueError("archive_digest_mismatch")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) != 1 or entries[0].filename != FILENAME:
                raise ValueError("unexpected_archive_members")
            entry = entries[0]
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if mode not in (0, stat.S_IFREG) or entry.flag_bits & 1 or not 0 < entry.file_size <= MAX_BYTES:
                raise ValueError("invalid_archive_member")
            with archive.open(entry) as stream:
                payload = stream.read(MAX_BYTES + 1)
            if len(payload) != entry.file_size or sha256(payload) != payload_digest:
                raise ValueError("payload_digest_mismatch")
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
        raise ValueError("archive_unreadable") from None
    return payload, {
        "schema_version": 1,
        "status": "transport_verified",
        "artifact_id": artifact_id,
        "run_id": run_id,
        "repository_id": repository_id,
        "provider_head_sha": head_sha,
        "archive_sha256": archive_digest,
        "archive_bytes": len(raw),
        "payload_filename": FILENAME,
        "payload_sha256": payload_digest,
        "payload_bytes": len(payload),
        "hosted_attestation_verified": False,
        "publish_authorized": False,
        "write_authorized": False,
        "slsa_level_claim": "none",
    }


def read_bounded(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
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
    args = parser.parse_args()
    try:
        raw = read_bounded(args.archive)
        meta = json.loads(read_bounded(args.metadata))
        payload, receipt = verify_transport(
            raw, meta, artifact_id=args.artifact_id, run_id=args.run_id,
            repository_id=args.repository_id, head_sha=args.head_sha,
            archive_digest=args.archive_digest.removeprefix("sha256:"),
            payload_digest=args.payload_digest,
        )
        args.output.mkdir(mode=0o700)
        with (args.output / FILENAME).open("xb") as stream:
            stream.write(payload)
        with (args.output / "transport-receipt.json").open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    except (OSError, ValueError, RecursionError):
        print("SEC-21 fixture transport verification failed")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
