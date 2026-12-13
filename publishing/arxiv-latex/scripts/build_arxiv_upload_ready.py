import argparse
import gzip
import os
import re
import tempfile
import hashlib
import json
import tarfile
from datetime import datetime, timezone
from pathlib import Path

from config import ARCHIVE_BASENAME, ARXIV_DIST_DIR, ARXIV_SOURCE_DIR, PAPER_DIR, ROOT
from package_paths import confined_path, directory, output_directory, output_file, read_regular, regular_files


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_state() -> dict:
    import subprocess

    try:
        status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL)
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return {"available": False}
    dirty_entries = [line for line in status.splitlines() if line.strip()]
    return {
        "available": True,
        "head": head,
        "dirty": bool(dirty_entries),
        "dirty_file_count": len(dirty_entries),
        "dirty_entries": dirty_entries,
    }


def source_epoch() -> int:
    value = os.environ.get("SOURCE_DATE_EPOCH", "0")
    if not re.fullmatch(r"[0-9]+", value) or not 0 <= int(value) <= 0xFFFFFFFF:
        raise ValueError("SOURCE_DATE_EPOCH must be an unsigned 32-bit integer")
    return int(value)


def build_upload_ready(require_privacy_audit: bool = False) -> dict:
    epoch = source_epoch()
    source = directory(ARXIV_SOURCE_DIR, ROOT)
    inputs = regular_files(source, ROOT)
    dist = output_directory(ARXIV_DIST_DIR, ROOT, (source, PAPER_DIR))
    if not ARCHIVE_BASENAME or Path(ARCHIVE_BASENAME).name != ARCHIVE_BASENAME:
        raise ValueError("Archive basename must be a single filename")
    archive = dist / f"{ARCHIVE_BASENAME}.tar.gz"
    for path in (archive, dist / "SHA256SUMS", dist / "arxiv-submission-manifest.json", dist / "00README.json"):
        output_file(path, ROOT)
    audit_path = confined_path(PAPER_DIR / "arxiv-source-privacy-audit.json", ROOT)
    if require_privacy_audit:
        if not audit_path.exists():
            raise SystemExit("Privacy audit is required but missing.")
        with read_regular(audit_path, ROOT) as (handle, _):
            audit = json.load(handle)
        if audit.get("status") != "pass":
            raise SystemExit("Privacy audit is required but did not pass.")
    dist.mkdir(parents=True, exist_ok=True)
    confined_path(dist, ROOT)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix=".arxiv-upload-", dir=dist, delete=False) as raw:
            temporary = Path(raw.name)
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=epoch) as compressed:
                with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as tar:
                    for path in sorted(inputs, key=lambda item: item.relative_to(source).as_posix()):
                        with read_regular(path, ROOT) as (handle, before):
                            info = tarfile.TarInfo(path.relative_to(source).as_posix())
                            info.size = before.st_size
                            info.mode = 0o644
                            info.uid = info.gid = 0
                            info.uname = info.gname = ""
                            info.mtime = epoch
                            info.pax_headers = {}
                            tar.addfile(info, handle)
        output_file(archive, ROOT)
        temporary.replace(archive)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    checksums = {archive.name: sha256(archive)}
    (ARXIV_DIST_DIR / "SHA256SUMS").write_text(
        "".join(f"{value}  {name}\n" for name, value in sorted(checksums.items())),
        encoding="utf-8",
    )
    manifest = {
        "schema": "arxiv-template.upload-ready.v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "archive": str(archive),
        "archive_sha256": checksums[archive.name],
        "source_file_count": len(inputs),
        "source_date_epoch": epoch,
        "git": git_state(),
        "privacy_audit": str(audit_path) if audit_path.exists() else None,
    }
    (ARXIV_DIST_DIR / "arxiv-submission-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (ARXIV_DIST_DIR / "00README.json").write_text(
        json.dumps(
            {
                "upload": archive.name,
                "instruction": "Upload the tar.gz through the arXiv UI, inspect the rendered PDF, then record the assigned identifier.",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"arXiv upload-ready archive: {archive}")
    print(f"SHA256: {checksums[archive.name]}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build arXiv upload-ready tarball and checksums.")
    parser.add_argument("--require-privacy-audit", action="store_true")
    args = parser.parse_args()
    build_upload_ready(args.require_privacy_audit)


if __name__ == "__main__":
    main()
