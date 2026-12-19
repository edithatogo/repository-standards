#!/usr/bin/env python3
"""Pure-stdlib fail-closed validation primitives for repository-standards policies.

Eliminates recurring fail-closed bug classes across policy engines:
1. Python ``bool``-is-``int`` coercion (``isinstance(True, int) is True``) and
   permissive truthiness/coercion on boolean and integer fields.
2. Permissive SHA / denylist reference checks that allow uppercase/Unicode
   digits, trailing newlines, mutable tags/branches, or query/fragment injection.
3. Missing, pending, unknown, or integer-coerced (``1 == True``) gate
   prerequisites silently treated as closed/passing.

Error messages report only validated field names and fixed reason codes and
never echo untrusted input values.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import re
from typing import Any

HEX_SHA40_RE = re.compile(r"\A[0-9a-f]{40}\Z", re.ASCII)
CONTENT_DIGEST_PIN_RE = re.compile(
    r"\A(?:sha256:(?P<sha256>[0-9a-f]{64})|sha512:(?P<sha512>[0-9a-f]{128}))\Z",
    re.ASCII,
)
COMMIT_PIN_RE = re.compile(r"\A(?:[0-9a-f]{40}|[0-9a-f]{64})\Z", re.ASCII)
OCI_HOST_PORT_RE = re.compile(
    r"\A[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*(?::(?P<port>[0-9]{1,5}))?\Z",
    re.ASCII,
)
HTTPS_HOST_PORT_RE = re.compile(
    r"\A[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*(?::(?P<port>[0-9]{1,5}))?\Z",
    re.ASCII,
)
OCI_SEGMENT_RE = re.compile(r"\A[a-z0-9]+(?:[._-][a-z0-9]+)*\Z", re.ASCII)
OCI_TAG_RE = re.compile(r"\A[A-Za-z0-9_][A-Za-z0-9._-]{0,127}\Z", re.ASCII)
HTTPS_PATH_SEGMENT_RE = re.compile(r"\A[A-Za-z0-9._+-]+\Z", re.ASCII)
REPO_OWNER_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9-]{0,99}\Z", re.ASCII)
REPO_NAME_RE = re.compile(r"\A[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\Z", re.ASCII)
REPO_SUBPATH_RE = re.compile(r"\A[A-Za-z0-9_.-]+\Z", re.ASCII)

MUTABLE_REFS = frozenset({"latest", "main", "master", "head", "stable", "current", "nightly", "edge"})
GIT_REF_PREFIXES = frozenset({"heads", "tags", "pull", "remotes"})
DEFAULT_CLOSED_GATE_STATUSES = frozenset({"pass", "verified"})


class PolicyValidationError(ValueError):
    """Fail-closed validation error carrying a fixed reason without echoing untrusted values."""


def _validate_field_name(field_name: Any) -> str:
    if not isinstance(field_name, str) or not field_name.strip():
        raise PolicyValidationError("invalid_field_name")
    return field_name.strip()


def require_bool(value: Any, field_name: str) -> bool:
    """Require a strict Python ``bool``; reject ints, strings, ``None``, and other types."""
    label = _validate_field_name(field_name)
    if not isinstance(value, bool):
        raise PolicyValidationError(f"{label}: expected_bool")
    return value


def require_nonbool_int(
    value: Any,
    field_name: str,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    """Require a strict non-bool ``int`` with optional inclusive bounds."""
    label = _validate_field_name(field_name)
    if minimum is not None and (isinstance(minimum, bool) or type(minimum) is not int):
        raise PolicyValidationError(f"{label}: invalid_minimum_bound")
    if maximum is not None and (isinstance(maximum, bool) or type(maximum) is not int):
        raise PolicyValidationError(f"{label}: invalid_maximum_bound")
    if minimum is not None and maximum is not None and minimum > maximum:
        raise PolicyValidationError(f"{label}: invalid_integer_bounds")
    if isinstance(value, bool) or type(value) is not int:
        raise PolicyValidationError(f"{label}: expected_nonbool_int")
    if minimum is not None and value < minimum:
        raise PolicyValidationError(f"{label}: int_below_minimum")
    if maximum is not None and value > maximum:
        raise PolicyValidationError(f"{label}: int_above_maximum")
    return value


def require_nonempty_str(
    value: Any,
    field_name: str,
    *,
    max_length: int | None = None,
    strip: bool = False,
) -> str:
    """Require a ``str`` containing at least one non-whitespace character."""
    label = _validate_field_name(field_name)
    require_bool(strip, "strip")
    if max_length is not None:
        require_nonbool_int(max_length, "max_length", minimum=1)
    if not isinstance(value, str):
        raise PolicyValidationError(f"{label}: expected_nonempty_str")
    stripped = value.strip()
    if not stripped:
        raise PolicyValidationError(f"{label}: expected_nonempty_str")
    result = stripped if strip else value
    if max_length is not None and len(result) > max_length:
        raise PolicyValidationError(f"{label}: str_exceeds_max_length")
    return result


def require_hex_sha40(
    value: Any,
    field_name: str,
    *,
    reject_all_zero: bool = False,
) -> str:
    """Require a strict ASCII lowercase 40-hex commit SHA (``^[0-9a-f]{40}$``)."""
    label = _validate_field_name(field_name)
    require_bool(reject_all_zero, "reject_all_zero")
    if not isinstance(value, str) or HEX_SHA40_RE.fullmatch(value) is None:
        raise PolicyValidationError(f"{label}: invalid_hex_sha40")
    if reject_all_zero and not value.strip("0"):
        raise PolicyValidationError(f"{label}: all_zero_hex_sha40")
    return value


def _has_valid_port(port: str | None) -> bool:
    if port is None:
        return True
    if not port.isascii() or not port.isdigit():
        return False
    if port.startswith("0"):
        return False
    return 1 <= int(port) <= 65535


def _is_git_ref_like(parts: list[str]) -> bool:
    return len(parts) >= 2 and parts[0] == "refs" and parts[1] in GIT_REF_PREFIXES


def _is_valid_oci_target(target: str) -> bool:
    last_slash = target.rfind("/")
    colon_idx = target.rfind(":")
    if colon_idx > last_slash:
        name_part, tag = target[:colon_idx], target[colon_idx + 1 :]
        if OCI_TAG_RE.fullmatch(tag) is None or tag.lower() in MUTABLE_REFS:
            return False
    else:
        name_part = target
    parts = name_part.split("/")
    if not parts or any(not part or part in (".", "..") for part in parts) or _is_git_ref_like(parts):
        return False
    if len(parts) >= 2 and ("." in parts[0] or ":" in parts[0] or parts[0] == "localhost"):
        host_match = OCI_HOST_PORT_RE.fullmatch(parts[0])
        if host_match is None or not _has_valid_port(host_match.group("port")):
            return False
        repo_parts = parts[1:]
    else:
        repo_parts = parts
    return bool(repo_parts) and all(OCI_SEGMENT_RE.fullmatch(part) is not None for part in repo_parts)


def _is_valid_https_target(target: str) -> bool:
    url = target[len("git+") :] if target.startswith("git+https://") else target
    if not url.startswith("https://"):
        return False
    rest = url[len("https://") :]
    if "/" not in rest or "?" in rest or "#" in rest:
        return False
    host, path = rest.split("/", 1)
    host_match = HTTPS_HOST_PORT_RE.fullmatch(host)
    if host_match is None or not _has_valid_port(host_match.group("port")):
        return False
    segments = path.split("/")
    return bool(segments) and all(
        seg not in ("", ".", "..") and HTTPS_PATH_SEGMENT_RE.fullmatch(seg) is not None
        for seg in segments
    )


def _is_valid_repo_target(target: str) -> bool:
    parts = target.split("/")
    if len(parts) < 2 or _is_git_ref_like(parts):
        return False
    if any(part in ("", ".", "..") for part in parts):
        return False
    if REPO_OWNER_RE.fullmatch(parts[0]) is None or REPO_NAME_RE.fullmatch(parts[1]) is None:
        return False
    return all(REPO_SUBPATH_RE.fullmatch(part) is not None for part in parts[2:])


def _normalize_allowed_prefixes(
    allowed_prefixes: Iterable[str] | None,
    label: str,
) -> tuple[str, ...] | None:
    if allowed_prefixes is None:
        return None
    if isinstance(allowed_prefixes, (str, bytes, Mapping)):
        raise PolicyValidationError(f"{label}: invalid_allowed_prefixes")
    try:
        items = tuple(allowed_prefixes)
    except TypeError as exc:
        raise PolicyValidationError(f"{label}: invalid_allowed_prefixes") from exc
    if not items:
        raise PolicyValidationError(f"{label}: empty_allowed_prefixes")
    normalized: list[str] = []
    for prefix in items:
        if (
            not isinstance(prefix, str)
            or not prefix
            or not prefix.isascii()
            or not prefix.isprintable()
            or any(ch.isspace() for ch in prefix)
            or "?" in prefix
            or "#" in prefix
            or "@" in prefix
        ):
            raise PolicyValidationError(f"{label}: invalid_allowed_prefixes")
        normalized.append(prefix)
    return tuple(normalized)


def _matches_prefix_boundary(target: str, prefix: str, *, target_kind: str) -> bool:
    if not target.startswith(prefix):
        return False
    if prefix.endswith("/") or len(target) == len(prefix):
        return True
    next_char = target[len(prefix)]
    if next_char == "/":
        return True
    if target_kind == "oci" and next_char == ":":
        return len(prefix) == target.rfind(":") and len(prefix) > target.rfind("/")
    return False


def require_immutable_ref(
    value: Any,
    field_name: str,
    *,
    allowed_prefixes: Iterable[str] | None = None,
    max_length: int = 512,
) -> str:
    """Validate an immutable digest- or commit-SHA-pinned reference against a positive allowlist.

    Accepts:
    - Content digest pins (``@sha256:<64-hex>`` or ``@sha512:<128-hex>``, non-all-zero)
      on ``https://``, ``git+https://``, or OCI image targets (with no mutable tag).
    - Commit SHA pins (``@<40-hex>`` or ``@<64-hex>``, non-all-zero)
      on ``https://``, ``git+https://``, or ``owner/repo[/subpath]`` targets.

    Rejects mutable tags, branches (``refs/heads/*``, ``refs/tags/*``, etc.),
    query/fragment injection (``?``, ``#``), whitespace, non-ASCII/control characters,
    all-zero digests/SHAs, and targets outside ``allowed_prefixes`` when provided.
    """
    label = _validate_field_name(field_name)
    require_nonbool_int(max_length, "max_length", minimum=1)
    prefixes = _normalize_allowed_prefixes(allowed_prefixes, label)

    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= max_length
        or not value.isascii()
        or not value.isprintable()
        or value != value.strip()
        or any(ch.isspace() for ch in value)
        or "?" in value
        or "#" in value
        or "\\" in value
        or value.count("@") != 1
    ):
        raise PolicyValidationError(f"{label}: invalid_immutable_ref")

    target, pin = value.split("@", 1)
    if not target or not pin:
        raise PolicyValidationError(f"{label}: invalid_immutable_ref")

    target_kind: str | None = None
    digest_match = CONTENT_DIGEST_PIN_RE.fullmatch(pin)
    if digest_match is not None:
        digest_hex = digest_match.group("sha256") or digest_match.group("sha512")
        if not digest_hex or not digest_hex.strip("0"):
            raise PolicyValidationError(f"{label}: invalid_immutable_ref")
        if target.startswith(("https://", "git+https://")):
            if _is_valid_https_target(target):
                target_kind = "https"
        elif _is_valid_oci_target(target):
            target_kind = "oci"
    elif COMMIT_PIN_RE.fullmatch(pin) is not None:
        if not pin.strip("0"):
            raise PolicyValidationError(f"{label}: invalid_immutable_ref")
        if target.startswith(("https://", "git+https://")):
            if _is_valid_https_target(target):
                target_kind = "https"
        elif _is_valid_repo_target(target):
            target_kind = "repo"

    if target_kind is None:
        raise PolicyValidationError(f"{label}: invalid_immutable_ref")

    if prefixes is not None and not any(
        _matches_prefix_boundary(target, prefix, target_kind=target_kind) for prefix in prefixes
    ):
        raise PolicyValidationError(f"{label}: disallowed_ref_prefix")

    return value


def assert_closed_gate_prerequisites(
    gates: Any,
    *,
    required_gates: Iterable[str],
    closed_statuses: Iterable[str] = DEFAULT_CLOSED_GATE_STATUSES,
    allow_bool: bool = True,
) -> dict[str, bool | str]:
    """Fail closed unless every required gate is explicitly present and verified closed.

    By default, a gate state is considered closed only when it is strictly
    ``True`` (Python ``bool``; never ``1`` or ``1.0``) or one of the configured
    ``closed_statuses`` (default ``{"pass", "verified"}``). Missing, ``False``,
    ``None``, ``"pending"``, ``"unknown"``, ``"open"``, integer ``1``, and any
    unlisted state raise ``PolicyValidationError``.
    """
    require_bool(allow_bool, "allow_bool")
    if isinstance(closed_statuses, (str, bytes, Mapping)):
        raise PolicyValidationError("closed_statuses: invalid_closed_statuses")
    try:
        raw_statuses = tuple(closed_statuses)
    except TypeError as exc:
        raise PolicyValidationError("closed_statuses: invalid_closed_statuses") from exc
    allowed_statuses: set[str] = set()
    for status in raw_statuses:
        validated = require_nonempty_str(status, "closed_statuses")
        if validated != validated.strip():
            raise PolicyValidationError("closed_statuses: invalid_closed_statuses")
        allowed_statuses.add(validated)
    if not allow_bool and not allowed_statuses:
        raise PolicyValidationError("closed_statuses: no_closed_state_allowed")

    if isinstance(required_gates, (str, bytes, Mapping)):
        raise PolicyValidationError("required_gates: invalid_required_gates")
    try:
        raw_required = tuple(required_gates)
    except TypeError as exc:
        raise PolicyValidationError("required_gates: invalid_required_gates") from exc
    if not raw_required:
        raise PolicyValidationError("required_gates: empty_required_gates")
    required: list[str] = []
    for gate_name in raw_required:
        validated_gate = require_nonempty_str(gate_name, "required_gates")
        if validated_gate != validated_gate.strip():
            raise PolicyValidationError("required_gates: invalid_required_gates")
        required.append(validated_gate)

    if not isinstance(gates, Mapping):
        raise PolicyValidationError("gates: expected_mapping")

    verified: dict[str, bool | str] = {}
    for gate_name in required:
        if gate_name not in gates:
            raise PolicyValidationError(f"gate_prerequisite_missing:{gate_name}")
        state = gates[gate_name]
        if isinstance(state, bool):
            if allow_bool and state is True:
                verified[gate_name] = True
                continue
            raise PolicyValidationError(f"gate_prerequisite_not_closed:{gate_name}")
        if isinstance(state, str):
            if state in allowed_statuses:
                verified[gate_name] = state
                continue
            raise PolicyValidationError(f"gate_prerequisite_not_closed:{gate_name}")
        raise PolicyValidationError(f"gate_prerequisite_not_closed:{gate_name}")
    return verified
