"""Public-safe metadata-only source projection; not a distribution approval.

No network, downloads, registration or publication side effects. The live
operator does not load external approvals until its separate receiving gate.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from hashlib import sha256
from urllib.parse import urlsplit

from dataset_catalogue import encode, require, unique

FIELDS = {
    "source_id",
    "title",
    "authority",
    "edition",
    "source_url",
    "license_url",
    "access",
}
ACCESS = {"licence_required", "unavailable", "rights_unverified", "metadata_only"}
SOURCE_ID = re.compile(r"external:[a-z0-9][a-z0-9-]{0,47}:[a-z0-9][a-z0-9._-]{0,95}")
DIGEST = re.compile(r"[a-f0-9]{64}")


def public_url(value):
    """Accept a reviewed HTTPS landing page, never a local path or signed URL."""
    require(isinstance(value, str) and len(value) <= 512 and value.isascii(), "invalid URL")
    require(not any(c.isspace() or c in "\\<>" for c in value), "invalid URL")
    parsed = urlsplit(value)
    require(
        parsed.scheme == "https"
        and parsed.hostname is not None
        and parsed.netloc == parsed.hostname
        and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", parsed.hostname)
        and not parsed.hostname.rsplit(".", 1)[-1].isdigit()
        and not parsed.hostname.endswith((".local", ".internal", ".localhost", ".home.arpa"))
        and not parsed.query
        and not parsed.fragment
        and "%" not in parsed.path
        and not any(p in {".", ".."} for p in parsed.path.split("/")),
        "invalid URL",
    )
    return value


def timestamp(value):
    require(isinstance(value, str), "invalid external approval expiry")
    moment = datetime.fromisoformat(value)
    require(moment.tzinfo is not None, "invalid external approval expiry")
    return moment.astimezone(UTC)


def metadata_digest(row):
    return sha256(encode(row)).hexdigest()


def validate(row):
    require(isinstance(row, dict) and set(row) == FIELDS, "unreviewed metadata fields")
    require(
        isinstance(row["source_id"], str) and SOURCE_ID.fullmatch(row["source_id"]),
        "invalid external source identity",
    )
    for key, limit in (("title", 150), ("authority", 120), ("edition", 100)):
        value = row[key]
        require(
            isinstance(value, str)
            and 1 <= len(value) <= limit
            and value.isprintable()
            and not any(c in "<>\x60" for c in value),
            "invalid public metadata",
        )
    require(
        isinstance(row["access"], str) and row["access"] in ACCESS,
        "invalid access class",
    )
    for key in ("source_url", "license_url"):
        public_url(row[key])


def cards(records, approvals, *, at):
    """Select only exact approved metadata; omit missing, stale and expired decisions."""
    require(
        isinstance(at, datetime) and at.tzinfo is not None,
        "explicit observation required",
    )
    rows = unique(records, "source_id")
    for row in rows.values():
        validate(row)
    for key, decision in approvals.items():
        require(
            isinstance(key, str)
            and SOURCE_ID.fullmatch(key)
            and isinstance(decision, dict)
            and set(decision) == {"metadata_sha256", "expires_at"}
            and isinstance(decision["metadata_sha256"], str)
            and DIGEST.fullmatch(decision["metadata_sha256"]),
            "invalid external approval",
        )
        timestamp(decision["expires_at"])
    result = []
    for key, row in rows.items():
        decision = approvals.get(key)
        if (
            decision is None
            or timestamp(decision["expires_at"]) <= at
            or decision["metadata_sha256"] != metadata_digest(row)
        ):
            continue
        name = "external-" + sha256(key.encode()).hexdigest()[:32]
        labels = {
            "managed_by": "unity-catalog-public-v1",
            "Source ID": key,
            "Authority": row["authority"],
            "Access": row["access"],
            "Licence information": row["license_url"],
            "Role": "external metadata only",
        }
        result.append(
            {
                "name": name,
                "title": row["title"],
                "version": row["edition"],
                "license_id": "notspecified",
                "url": row["source_url"],
                "resources": [],
                "notes": "Discovery only. This listing provides no payload or redistribution rights.",
                "tags": [{"name": "external-metadata-only"}],
                "extras": [{"key": k, "value": v} for k, v in labels.items()],
            }
        )
    unique(result, "name")
    return sorted(result, key=lambda c: c["name"])
