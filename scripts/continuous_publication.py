#!/usr/bin/env python3
"""Deterministic continuous publication planner, fixture qualifier, reconciler, and estate classifier.

Central source implementation for ``continuous-publication-v1``:
- Validates typed publication projections against
  ``schemas/publication-projection-v1.schema.json`` and enforces public rights
  and approval holds fail-closed.
- Computes a deterministic build DAG with cycle, missing-reference, and
  ambiguous-owner diagnostics, selective invalidation, cache-byte integrity
  verification, and exact no-op replay.
- Qualifies inert fictional Typst and Astro Polyglot source fixtures (without
  invoking external Typst/Astro compilers) across citations, numeric/table
  parity (including rendered table/prose verification), figure provenance,
  layout, accessibility, and audience/rights boundaries, emitting receipts
  conforming to ``schemas/publication-review-receipt-v1.schema.json``.
- Compares optional shadow-only editorial drafts against deterministic
  baselines without granting approval, claim creation, or numeric mutation.
- Reconciles event/daily metadata updates with idempotent keys, single-writer
  scope locks, deduplication, finite attempts, and preserved last-verified state.
- Classifies active public repositories from strict JSON/JSONL metadata while
  redacting non-public entries and keeping unknowns and provenance explicit.

Pure Python stdlib + approved policy dependency ``fastjsonschema``. Performs no
shell execution, no network calls, and never follows symlinks outside a
declared root.
"""

from __future__ import annotations

import argparse
from collections import deque
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any

import fastjsonschema

ROOT = Path(__file__).resolve().parents[1]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import policy_validation_primitives as pvp  # noqa: E402
from _schema_validation import compile_schema  # noqa: E402

PROJECTION_SCHEMA_PATH = ROOT / "schemas" / "publication-projection-v1.schema.json"
RECEIPT_SCHEMA_PATH = ROOT / "schemas" / "publication-review-receipt-v1.schema.json"

PUBLIC_ELIGIBLE_APPROVALS = frozenset({"accepted", "released"})
PLACEHOLDER_OWNERS = frozenset({"tbd", "tbd.", "todo", "n/a", "na", "unassigned", "unknown", "none", "-"})

HEX_SHA64_NONZERO_RE = re.compile(r"\A(?!0{64}\Z)[0-9a-f]{64}\Z", re.ASCII)
CIT_TYPST_RE = re.compile(r"(?<![A-Za-z0-9._%+-])@([A-Za-z][A-Za-z0-9_:-]*)")
CIT_MD_RE = re.compile(r"\[@([A-Za-z][A-Za-z0-9_:-]*)\]")
METRIC_TYPST_LINE_RE = re.compile(r"^\s*//\s*metric:([A-Za-z0-9_.-]+)=(.+?)\s*$", re.MULTILINE)
METRIC_MD_LINE_RE = re.compile(r"<!--\s*metric:([A-Za-z0-9_.-]+)=(.+?)\s*-->")
STRICT_DECIMAL_RE = re.compile(r"\A[-+]?\d+(?:\.\d+)?\Z", re.ASCII)
MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
TYPST_ALT_RE = re.compile(r'\balt\s*:\s*"([^"]*)"')
TYPST_HEADING_RE = re.compile(r"^(=+)\s+(.+?)\s*$", re.MULTILINE)
NUMERIC_VALUE_PATTERN = r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?"
NUMBER_TOKEN_PATTERN = rf"(?<![A-Za-z0-9_]){NUMERIC_VALUE_PATTERN}%?(?![A-Za-z0-9_]|,\d|\.\d)"
NUMBER_TOKEN_RE = re.compile(NUMBER_TOKEN_PATTERN, re.ASCII)
METRIC_PAIR_SEP_PATTERN = r"(?:\s*\]\s*,\s*\[\s*|\s*\|\s*|\s*(?:=|:)\s*|\s+(?:is|was)\s+|\s+)"
METRIC_PAIR_RE = re.compile(
    rf"\b([A-Za-z](?:[A-Za-z0-9_.-]*[A-Za-z0-9_])?){METRIC_PAIR_SEP_PATTERN}({NUMBER_TOKEN_PATTERN})",
    re.ASCII | re.IGNORECASE,
)
CLAIM_TOKEN_RE = re.compile(
    r"\b(?:(not|never|no)\s+)?(statistically significant|proves|causes|certified|approved for clinical use|guarantees)\b",
    re.IGNORECASE,
)
RFC3339_RE = re.compile(
    r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})\Z",
    re.ASCII,
)
FENCED_BLOCK_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

DOC_TOPIC_KEYWORDS = frozenset(
    {"docs", "documentation", "astro", "starlight", "polyglot", "website", "mkdocs", "sphinx"}
)
RESEARCH_TOPIC_KEYWORDS = frozenset(
    {
        "research",
        "paper",
        "thesis",
        "manuscript",
        "typst",
        "latex",
        "arxiv",
        "academic",
        "publication",
        "preprint",
        "scientific",
        "science",
        "benchmark",
        "venomics",
        "oncology",
        "health-economics",
        "decision-analysis",
        "epidemiology",
        "biostatistics",
        "bioinformatics",
        "economics",
    }
)
SOFTWARE_DOC_TEMPLATE_PREFIXES = ("template-",)
RESEARCH_TEMPLATE_PREFIXES = ("unimelb-thesis", "paper-", "arxiv-")
META_REPO_NAMES = frozenset({".github", "repository-standards"})
CLI_ONLY_MARKERS = ("-cli-",)
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_FAILED_RECEIPTS = 100
MAX_SEEN_EVENTS = 10_000
LIFECYCLE_STATES = (
    "discovered",
    "held",
    "eligible",
    "planned",
    "rendered",
    "validated",
    "reviewed",
    "release_authorized",
    "released",
    "failed",
)


class PublicationError(ValueError):
    """Fail-closed validation or planning error."""


def canonical_json_bytes(obj: Any) -> bytes:
    """Serialize deterministically with sorted keys, ASCII escaping, and no NaN/Inf."""
    try:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise PublicationError(f"non-canonical or non-finite JSON value: {exc}") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(obj: Any) -> str:
    return sha256_bytes(canonical_json_bytes(obj))


def _reject_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PublicationError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_nan_constant(token: str) -> Any:
    raise PublicationError(f"non-finite JSON constant rejected: {token}")


def _read_regular_file_bounded(path: Path, *, max_bytes: int = MAX_FILE_BYTES) -> bytes:
    """Read a regular non-symlink file with pre-read size bound."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise PublicationError(f"cannot open regular file safely: {path.name}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise PublicationError(f"expected regular file: {path.name}")
        if st.st_size > max_bytes:
            raise PublicationError(f"file exceeds maximum size: {path.name}")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise PublicationError(f"file exceeds maximum size: {path.name}")
        return data
    finally:
        os.close(fd)


def _loads_json_strict(text: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_pairs, parse_constant=_reject_nan_constant)
    except (ValueError, UnicodeDecodeError) as exc:
        if isinstance(exc, PublicationError):
            raise
        raise PublicationError(f"invalid JSON: {exc}") from exc


def _load_json_strict(path: Path) -> Any:
    raw = _read_regular_file_bounded(path)
    return _loads_json_strict(raw.decode("utf-8"))


def _load_inventory_strict(path: Path) -> list[Any]:
    text = _read_regular_file_bounded(path).decode("utf-8").strip()
    if not text:
        return []
    if text.startswith("["):
        data = _loads_json_strict(text)
        if not isinstance(data, list):
            raise PublicationError("inventory JSON must be an array")
        return data
    items: list[Any] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        items.append(_loads_json_strict(stripped))
    return items


def _materialize_plain(value: Any) -> Any:
    """Convert nested mappings to plain dicts and reject non-finite floats."""
    if isinstance(value, Mapping):
        return {k: _materialize_plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_materialize_plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        raise PublicationError("non-finite float rejected")
    return value


def _validate_rfc3339(value: Any, label: str) -> str:
    text = pvp.require_nonempty_str(value, label)
    if RFC3339_RE.fullmatch(text) is None:
        raise PublicationError(f"{label}: invalid_rfc3339_timestamp")
    iso_value = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(iso_value)
    except ValueError as exc:
        raise PublicationError(f"{label}: invalid_rfc3339_calendar_value") from exc
    if parsed.tzinfo is None:
        raise PublicationError(f"{label}: missing_timezone_offset")
    return text


def safe_resolve_within(root: Path, relative: str) -> Path:
    """Resolve a relative path strictly inside root, refusing symlinks and traversal."""
    if not isinstance(relative, str) or not relative or "\x00" in relative:
        raise PublicationError("invalid relative path")
    rel_path = Path(relative)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        raise PublicationError(f"path traversal refused: {relative}")
    root_resolved = root.resolve()
    current = root_resolved
    for part in rel_path.parts:
        current = current / part
        if current.is_symlink():
            raise PublicationError(f"symlink refused inside declared root: {relative}")
    resolved = current.resolve()
    if not resolved.is_relative_to(root_resolved):
        raise PublicationError(f"path escapes declared root: {relative}")
    return resolved


def _compile_schema(schema_path: Path) -> Any:
    schema = _load_json_strict(schema_path)
    return compile_schema(schema)


def _check_unique_ids(items: Sequence[Mapping[str, Any]], key: str, label: str) -> dict[str, Mapping[str, Any]]:
    mapping: dict[str, Mapping[str, Any]] = {}
    for item in items:
        item_id = item[key]
        if item_id in mapping:
            raise PublicationError(f"duplicate {label}: {item_id}")
        mapping[item_id] = item
    return mapping


def _check_sha256_nonzero(value: Any, label: str) -> str:
    if not isinstance(value, str) or HEX_SHA64_NONZERO_RE.fullmatch(value) is None:
        raise PublicationError(f"{label}: invalid_or_zero_sha256")
    return value


def validate_projection(
    projection: Mapping[str, Any],
    *,
    schema_path: Path = PROJECTION_SCHEMA_PATH,
) -> dict[str, Any]:
    """Validate projection schema, uniqueness, references, and public eligibility holds."""
    if not isinstance(projection, Mapping):
        raise PublicationError("projection must be a JSON object")
    plain = _materialize_plain(projection)
    validator = _compile_schema(schema_path)
    try:
        validator(plain)
    except fastjsonschema.JsonSchemaValueException as exc:
        raise PublicationError(f"projection schema validation failed: {exc.message}") from exc

    sources = _check_unique_ids(plain["sources"], "source_id", "source_id")
    templates = _check_unique_ids(plain["templates"], "template_id", "template_id")
    outputs = _check_unique_ids(plain["outputs"], "output_id", "output_id")

    audience = plain["audience"]
    hold_reasons: list[str] = []
    held_sources: list[str] = []

    for source_id in sorted(sources):
        src = sources[source_id]
        pvp.require_hex_sha40(src["commit_sha"], f"sources.{source_id}.commit_sha", reject_all_zero=True)
        _check_sha256_nonzero(src["artifact_sha256"], f"sources.{source_id}.artifact_sha256")
        if src.get("stale") is True:
            held_sources.append(source_id)
            hold_reasons.append(f"source_stale:{source_id}")
        rights = src["rights_status"]
        approval = src["approval_status"]
        if rights == "withdrawn":
            held_sources.append(source_id)
            hold_reasons.append(f"source_withdrawn:{source_id}")
        elif audience == "public" and rights != "rights_cleared_public":
            held_sources.append(source_id)
            hold_reasons.append(f"source_rights_not_public:{source_id}:{rights}")
        if audience == "public" and approval not in PUBLIC_ELIGIBLE_APPROVALS:
            held_sources.append(source_id)
            hold_reasons.append(f"source_not_accepted:{source_id}:{approval}")

    for tmpl_id in sorted(templates):
        _check_sha256_nonzero(templates[tmpl_id]["digest_sha256"], f"templates.{tmpl_id}.digest_sha256")

    for output_id in sorted(outputs):
        out = outputs[output_id]
        tmpl_id = out["template_id"]
        if tmpl_id not in templates:
            raise PublicationError(f"missing_template_ref:{output_id}:{tmpl_id}")
        if templates[tmpl_id]["renderer"] != out["renderer"]:
            raise PublicationError(f"renderer_template_mismatch:{output_id}:{tmpl_id}")
        if not isinstance(out["owner"], str) or not out["owner"].strip():
            raise PublicationError(f"ambiguous_owner:{output_id}")
        for dep_src in out["depends_on_sources"]:
            if dep_src not in sources:
                raise PublicationError(f"missing_source_ref:{output_id}:{dep_src}")
        for dep_out in out["depends_on_outputs"]:
            if dep_out not in outputs:
                raise PublicationError(f"missing_output_ref:{output_id}:{dep_out}")

    scope_owners: dict[tuple[str, str], set[str]] = {}
    for output_id, out in outputs.items():
        norm_owner = out["owner"].strip().lower()
        if norm_owner in PLACEHOLDER_OWNERS:
            raise PublicationError(f"ambiguous_owner:{output_id}")
        scope_key = (out["renderer"].strip().lower(), out["format"].strip().lower())
        scope_owners.setdefault(scope_key, set()).add(norm_owner)
    for (renderer, fmt), owners in sorted(scope_owners.items()):
        if len(owners) > 1:
            raise PublicationError(f"ambiguous_overlapping_owners:{renderer}:{fmt}")

    held_sources_sorted = sorted(set(held_sources))
    state = "held" if hold_reasons else "eligible"
    return {
        "projection_id": plain["projection_id"],
        "projection_sha256": sha256_json(plain),
        "audience": audience,
        "state": state,
        "eligible": not hold_reasons,
        "held_sources": held_sources_sorted,
        "hold_reasons": sorted(set(hold_reasons)),
        "source_count": len(sources),
        "template_count": len(templates),
        "output_count": len(outputs),
    }


def _topological_sort(outputs: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Deterministic Kahn topological sort; raises PublicationError on any cycle."""
    indegree: dict[str, int] = {oid: 0 for oid in outputs}
    dependents: dict[str, list[str]] = {oid: [] for oid in outputs}
    for oid, out in outputs.items():
        seen_deps: set[str] = set()
        for dep in out["depends_on_outputs"]:
            if dep == oid:
                raise PublicationError(f"dependency_cycle:{oid}->{oid}")
            if dep in seen_deps:
                continue
            seen_deps.add(dep)
            dependents[dep].append(oid)
            indegree[oid] += 1

    queue: deque[str] = deque(sorted(oid for oid, deg in indegree.items() if deg == 0))
    order: list[str] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        next_ready: list[str] = []
        for dep_oid in sorted(dependents[current]):
            indegree[dep_oid] -= 1
            if indegree[dep_oid] == 0:
                next_ready.append(dep_oid)
        if next_ready:
            queue = deque(sorted(list(queue) + next_ready))

    if len(order) != len(outputs):
        cycle_nodes = sorted(set(outputs) - set(order))
        raise PublicationError(f"dependency_cycle:{','.join(cycle_nodes)}")
    return order


def plan_publication_build(
    projection: Mapping[str, Any],
    cache_index: Mapping[str, Mapping[str, Any]] | None = None,
    *,
    cache_root: Path | None = None,
    schema_path: Path = PROJECTION_SCHEMA_PATH,
) -> dict[str, Any]:
    """Compute deterministic DAG fingerprints, selective invalidation, and no-op replay."""
    plain = _materialize_plain(projection) if isinstance(projection, Mapping) else projection
    validation = validate_projection(plain, schema_path=schema_path)
    sources = {s["source_id"]: s for s in plain["sources"]}
    templates = {t["template_id"]: t for t in plain["templates"]}
    outputs = {o["output_id"]: o for o in plain["outputs"]}

    order = _topological_sort(outputs)
    cache = cache_index if cache_index is not None else {}
    if not isinstance(cache, Mapping):
        raise PublicationError("cache_index must be a JSON object")

    held_source_set = set(validation["held_sources"])
    fingerprints: dict[str, str] = {}
    held_outputs: list[str] = []
    rebuild_ids: list[str] = []
    reused_ids: list[str] = []
    reasons: dict[str, str] = {}

    for oid in order:
        out = outputs[oid]
        tmpl = templates[out["template_id"]]
        dep_sources_sorted = sorted(set(out["depends_on_sources"]))
        dep_outputs_sorted = sorted(set(out["depends_on_outputs"]))

        fp_payload = {
            "audience": plain["audience"],
            "output_id": oid,
            "owner": out["owner"],
            "renderer": out["renderer"],
            "format": out["format"],
            "native_html_experimental": bool(out.get("native_html_experimental", False)),
            "template": {
                "template_id": tmpl["template_id"],
                "renderer": tmpl["renderer"],
                "version": tmpl["version"],
                "digest_sha256": tmpl["digest_sha256"],
            },
            "sources": [
                {
                    "source_id": sid,
                    "kind": sources[sid]["kind"],
                    "repository": sources[sid]["repository"],
                    "commit_sha": sources[sid]["commit_sha"],
                    "artifact_sha256": sources[sid]["artifact_sha256"],
                    "dataset_revision": sources[sid]["dataset_revision"],
                    "transformation_receipt": sources[sid]["transformation_receipt"],
                    "rights_status": sources[sid]["rights_status"],
                    "approval_status": sources[sid]["approval_status"],
                    "stale": bool(sources[sid].get("stale", False)),
                    "limitations": list(sources[sid]["limitations"]),
                }
                for sid in dep_sources_sorted
            ],
            "upstream_outputs": [
                {"output_id": dep_oid, "fingerprint": fingerprints[dep_oid]}
                for dep_oid in dep_outputs_sorted
            ],
        }
        fp = sha256_json(fp_payload)
        fingerprints[oid] = fp

        upstream_held = [dep_oid for dep_oid in dep_outputs_sorted if dep_oid in held_outputs]
        direct_held = [sid for sid in dep_sources_sorted if sid in held_source_set]
        if direct_held or upstream_held:
            held_outputs.append(oid)
            reasons[oid] = (
                f"held_sources:{','.join(direct_held)}"
                if direct_held
                else f"held_upstream:{','.join(upstream_held)}"
            )
            continue

        entry = cache.get(oid)
        if not isinstance(entry, Mapping):
            rebuild_ids.append(oid)
            reasons[oid] = "cache_miss"
            continue

        cached_state = entry.get("state")
        if cached_state != "validated":
            rebuild_ids.append(oid)
            reasons[oid] = "cache_entry_not_validated"
            continue

        cached_fp = entry.get("fingerprint_sha256")
        cached_hash = entry.get("artifact_sha256")
        if cached_fp != fp:
            rebuild_ids.append(oid)
            reasons[oid] = "input_or_dependency_changed"
            continue

        if not isinstance(cached_hash, str) or HEX_SHA64_NONZERO_RE.fullmatch(cached_hash) is None:
            rebuild_ids.append(oid)
            reasons[oid] = "cache_invalid_digest"
            continue

        if cache_root is None:
            rebuild_ids.append(oid)
            reasons[oid] = "cache_bytes_unverified"
            continue

        rel_artifact = entry.get("artifact_path")
        if not isinstance(rel_artifact, str) or not rel_artifact:
            rebuild_ids.append(oid)
            reasons[oid] = "cache_missing_artifact_path"
            continue
        artifact_path = safe_resolve_within(cache_root, rel_artifact)
        if not artifact_path.is_file():
            rebuild_ids.append(oid)
            reasons[oid] = "cache_artifact_missing"
            continue
        actual_hash = sha256_bytes(_read_regular_file_bounded(artifact_path))
        if actual_hash != cached_hash:
            rebuild_ids.append(oid)
            reasons[oid] = "cache_artifact_tampered"
            continue

        reused_ids.append(oid)
        reasons[oid] = "cache_hit_unchanged"

    has_global_hold = bool(validation["hold_reasons"])
    state = "held" if (held_outputs or has_global_hold) else "planned"
    plan_core = {
        "projection_sha256": validation["projection_sha256"],
        "build_order": order,
        "fingerprints": fingerprints,
        "rebuild_ids": rebuild_ids,
        "reused_ids": reused_ids,
        "held_outputs": held_outputs,
        "hold_reasons": validation["hold_reasons"],
        "reasons": reasons,
    }
    return {
        "schema_version": 1,
        "projection_id": plain["projection_id"],
        "projection_sha256": validation["projection_sha256"],
        "plan_sha256": sha256_json(plan_core),
        "state": state,
        "cache_bytes_verified": cache_root is not None,
        "noop_replay": not rebuild_ids and not held_outputs and not has_global_hold,
        "build_order": order,
        "fingerprints": fingerprints,
        "rebuild_ids": rebuild_ids,
        "reused_ids": reused_ids,
        "held_outputs": held_outputs,
        "reasons": reasons,
        "hold_reasons": validation["hold_reasons"],
        "scientific_acceptance_inferred": False,
        "release_authorized": False,
    }


def _parse_strict_metric_literal(raw: str, label: str) -> float:
    if STRICT_DECIMAL_RE.fullmatch(raw) is None:
        raise PublicationError(f"unsupported or truncated metric literal in {label}: {raw}")
    value = float(raw)
    if not math.isfinite(value):
        raise PublicationError(f"non-finite metric value in {label}")
    return value


def _extract_typst_metrics(text: str) -> dict[str, float]:
    metrics: dict[str, float] = {}
    for match in METRIC_TYPST_LINE_RE.finditer(text):
        key, raw_val = match.group(1), match.group(2)
        if key in metrics:
            raise PublicationError(f"duplicate metric declaration in Typst fixture: {key}")
        metrics[key] = _parse_strict_metric_literal(raw_val, f"typst:{key}")
    return metrics


def _extract_md_metrics(text: str) -> dict[str, float]:
    metrics: dict[str, float] = {}
    for match in METRIC_MD_LINE_RE.finditer(text):
        key, raw_val = match.group(1), match.group(2)
        if key in metrics:
            raise PublicationError(f"duplicate metric declaration in Markdown fixture: {key}")
        metrics[key] = _parse_strict_metric_literal(raw_val, f"markdown:{key}")
    return metrics


def _strip_frontmatter(text: str) -> tuple[str, str]:
    """Split optional leading YAML frontmatter from Markdown body."""
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[4:end], text[end + 5 :]
    return "", text


def _strip_typst_comments(text: str) -> str:
    """Strip Typst // and /* ... */ comments outside double-quoted string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    escaped = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "/":
                nl = text.find("\n", i + 2)
                if nl == -1:
                    break
                out.append("\n")
                i = nl + 1
                continue
            if nxt == "*":
                depth = 1
                j = i + 2
                while j < n and depth > 0:
                    if text[j] == "/" and j + 1 < n and text[j + 1] == "*":
                        depth += 1
                        j += 2
                    elif text[j] == "*" and j + 1 < n and text[j + 1] == "/":
                        depth -= 1
                        j += 2
                    else:
                        j += 1
                i = j
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _extract_typst_figure_alts(text: str) -> list[str]:
    """Extract alt string values from Typst #figure(...) blocks ignoring commented code."""
    clean_text = _strip_typst_comments(text)
    alts: list[str] = []
    marker = "#figure("
    idx = 0
    while True:
        start = clean_text.find(marker, idx)
        if start == -1:
            break
        pos = start + len(marker)
        depth = 1
        in_str = False
        escaped = False
        while pos < len(clean_text) and depth > 0:
            ch = clean_text[pos]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            pos += 1
        if depth == 0:
            block = clean_text[start + len(marker) : pos - 1]
            match = TYPST_ALT_RE.search(block)
            alts.append(match.group(1) if match else "")
        else:
            alts.append("")
        idx = pos
    return alts


def _check_heading_sequence(levels: Sequence[int]) -> bool:
    if not levels or levels[0] != 1:
        return False
    return all(curr <= prev + 1 for prev, curr in zip(levels, levels[1:]))


def _strict_str_list(value: Any, label: str, *, require_nonempty_items: bool = True) -> list[str]:
    if not isinstance(value, list):
        raise PublicationError(f"{label}: expected_list")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or (require_nonempty_items and not item.strip()):
            raise PublicationError(f"{label}: invalid_str_item")
        result.append(item.strip() if require_nonempty_items else item)
    return result


def _extract_editorial_metric_pairs(text: str) -> dict[str, list[str]]:
    pairs: dict[str, list[str]] = {}
    for match in METRIC_PAIR_RE.finditer(text):
        key = match.group(1).lower()
        pairs.setdefault(key, []).append(match.group(2))
    return pairs


def compare_editorial_shadow(
    baseline_view: Mapping[str, Any],
    draft_view: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare a shadow-only editorial proposal against a deterministic baseline."""
    if not isinstance(baseline_view, Mapping) or not isinstance(draft_view, Mapping):
        raise PublicationError("baseline_view and draft_view must be objects")
    base_plain = _materialize_plain(baseline_view)
    draft_plain = _materialize_plain(draft_view)
    baseline_text = pvp.require_nonempty_str(base_plain.get("text"), "baseline_view.text")
    draft_text = pvp.require_nonempty_str(draft_plain.get("text"), "draft_view.text")

    for flag in ("approval_granted", "self_approved"):
        if flag in draft_plain:
            pvp.require_bool(draft_plain[flag], f"draft_view.{flag}")
    self_approved = draft_plain.get("approval_granted") is True or draft_plain.get("self_approved") is True

    base_cits_list = _strict_str_list(base_plain.get("citations", []), "baseline_view.citations")
    draft_cits_list = _strict_str_list(draft_plain.get("citations", []), "draft_view.citations")
    baseline_citations = set(base_cits_list) | set(CIT_MD_RE.findall(baseline_text))
    draft_citations = set(draft_cits_list) | set(CIT_MD_RE.findall(draft_text))

    baseline_numbers = NUMBER_TOKEN_RE.findall(baseline_text)
    draft_numbers = NUMBER_TOKEN_RE.findall(draft_text)
    baseline_pairs = _extract_editorial_metric_pairs(baseline_text)
    draft_pairs = _extract_editorial_metric_pairs(draft_text)
    pair_drift = any(
        baseline_pairs[key] != draft_pairs[key]
        for key in set(baseline_pairs) & set(draft_pairs)
    )
    numeric_drift = (baseline_numbers != draft_numbers) or pair_drift
    citation_drift = baseline_citations != draft_citations

    withheld: list[str] = []
    baseline_claims = {
        (bool(m.group(1)), m.group(2).lower()) for m in CLAIM_TOKEN_RE.finditer(baseline_text)
    }
    for m in CLAIM_TOKEN_RE.finditer(draft_text):
        negated, term = bool(m.group(1)), m.group(2).lower()
        if (negated, term) not in baseline_claims:
            prefix = "negated_" if negated else ""
            withheld.append(f"unsupported_claim:{prefix}{term}")

    evidence_refs_raw = draft_plain.get("evidence_refs")
    if evidence_refs_raw is None:
        withheld.append("missing_evidence_provenance")
    else:
        ev_refs = _strict_str_list(evidence_refs_raw, "draft_view.evidence_refs")
        if not ev_refs:
            withheld.append("missing_evidence_provenance")

    if self_approved or numeric_drift or citation_drift:
        status = "rejected"
    elif withheld:
        status = "withheld"
    else:
        status = "advisory_ok"

    return {
        "status": status,
        "approval_granted": False,
        "numeric_drift_detected": numeric_drift,
        "citation_drift_detected": citation_drift,
        "unsupported_claims_withheld": sorted(set(withheld)),
        "baseline_sha256": sha256_json(base_plain),
        "draft_sha256": sha256_json(draft_plain),
    }


def _format_metric_display(val: float) -> str:
    return str(int(val)) if val.is_integer() else repr(val)


def _rendered_body_contains_metric(body: str, key: str, value: float) -> bool:
    """Verify rendered body mentions key with value and contains no contradicting value."""
    pair_re = re.compile(
        rf"\b{re.escape(key)}\b{METRIC_PAIR_SEP_PATTERN}(?<![A-Za-z0-9_.])({NUMERIC_VALUE_PATTERN})(?![A-Za-z0-9_]|,\d|\.\d)",
        re.DOTALL | re.ASCII,
    )
    matches = pair_re.findall(body)
    if not matches:
        return False
    parsed: list[float] = []
    for token in matches:
        num = float(token.replace(",", ""))
        if not math.isfinite(num):
            return False
        parsed.append(num)
    return all(num == value for num in parsed)


def _validate_target_file_link(root: Path, raw_target: str, reasons: list[str]) -> bool:
    target = raw_target.split("#", 1)[0]
    try:
        resolved = safe_resolve_within(root, target)
    except PublicationError:
        reasons.append(f"unsafe_relative_link:{target}")
        return False
    if not resolved.is_file():
        reasons.append(f"broken_relative_link:{target}")
        return False
    return True


def qualify_inert_fixtures(
    fixtures_dir: Path,
    *,
    projection_file: str = "projection-valid.json",
    typst_file: str = "typst-brief.typ",
    astro_file: str = "astro-page.md",
    table_file: str = "tables/metrics.json",
    figure_meta_file: str = "figures/fig1.meta.json",
    editorial_shadow: dict[str, Any] | None = None,
    recorded_at: str = "2026-12-26T00:00:00Z",
    receipt_schema_path: Path = RECEIPT_SCHEMA_PATH,
    projection_schema_path: Path = PROJECTION_SCHEMA_PATH,
) -> dict[str, Any]:
    """Qualify inert Typst and Astro Polyglot source fixtures and emit an immutable review receipt.

    NOTE: This verifies inert source fixtures offline without invoking external
    Typst or Astro compilers; ``output_hashes`` bind the fixture source bytes.
    """
    _validate_rfc3339(recorded_at, "recorded_at")
    root = fixtures_dir.resolve()
    proj_path = safe_resolve_within(root, projection_file)
    typst_path = safe_resolve_within(root, typst_file)
    astro_path = safe_resolve_within(root, astro_file)
    table_path = safe_resolve_within(root, table_file)
    fig_path = safe_resolve_within(root, figure_meta_file)

    projection = _load_json_strict(proj_path)
    validation = validate_projection(projection, schema_path=projection_schema_path)
    build_plan = plan_publication_build(projection, schema_path=projection_schema_path)

    typst_bytes = _read_regular_file_bounded(typst_path)
    astro_bytes = _read_regular_file_bounded(astro_path)
    table_bytes = _read_regular_file_bounded(table_path)
    fig_bytes = _read_regular_file_bounded(fig_path)

    typst_text = typst_bytes.decode("utf-8")
    astro_text = astro_bytes.decode("utf-8")
    table_data = _loads_json_strict(table_bytes.decode("utf-8"))
    fig_meta = _loads_json_strict(fig_bytes.decode("utf-8"))

    if not isinstance(table_data, Mapping) or not isinstance(fig_meta, Mapping):
        raise PublicationError("table_data and fig_meta must be JSON objects")

    reasons: list[str] = list(validation["hold_reasons"])
    projection_commits = {s["commit_sha"] for s in projection["sources"]}
    audience = projection["audience"]

    # 1. Citations parity across Typst, Astro Markdown, and table bibliography refs.
    typst_clean = _strip_typst_comments(typst_text)
    frontmatter, astro_body = _strip_frontmatter(astro_text)
    astro_body_no_fences = FENCED_BLOCK_RE.sub("", astro_body)
    astro_rendered_text = HTML_COMMENT_RE.sub("", astro_body_no_fences)
    typst_cits = set(CIT_TYPST_RE.findall(typst_clean))
    astro_cits = set(CIT_MD_RE.findall(astro_rendered_text))
    expected_cits = set(_strict_str_list(table_data.get("citations", []), "table_data.citations"))
    if expected_cits and typst_cits == astro_cits == expected_cits:
        citations_status = "pass"
    else:
        citations_status = "fail"
        reasons.append(
            f"citation_mismatch:typst={sorted(typst_cits)}:astro={sorted(astro_cits)}:expected={sorted(expected_cits)}"
        )

    # 2. Numeric & machine-readable table parity (strict non-bool finite values + rendered body check).
    raw_metrics = table_data.get("metrics")
    if not isinstance(raw_metrics, Mapping) or not raw_metrics:
        raise PublicationError("table_data.metrics must be a non-empty object")
    expected_metrics: dict[str, float] = {}
    for key, val in raw_metrics.items():
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise PublicationError(f"table_data.metrics.{key}: expected_finite_number")
        expected_metrics[key] = float(val)

    typst_metrics = _extract_typst_metrics(typst_text)
    astro_metrics = _extract_md_metrics(astro_body_no_fences)
    rendered_ok = all(
        _rendered_body_contains_metric(typst_clean, k, v)
        and _rendered_body_contains_metric(astro_rendered_text, k, v)
        for k, v in expected_metrics.items()
    )
    if typst_metrics == expected_metrics and astro_metrics == expected_metrics and rendered_ok:
        numeric_status = "pass"
    else:
        numeric_status = "fail"
        reasons.append("numeric_parity_mismatch")

    # 3. Figure provenance & rights cross-checked against projection sources.
    fig_id = fig_meta.get("figure_id")
    fig_sha = fig_meta.get("source_data_sha256")
    fig_commit = fig_meta.get("source_commit_sha")
    fig_alt = fig_meta.get("alt_text", "")
    fig_rights = fig_meta.get("rights_status")
    fig_id_ok = isinstance(fig_id, str) and bool(fig_id.strip())
    fig_token_re = (
        re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(fig_id)}(?![A-Za-z0-9_-])") if fig_id_ok else None
    )
    projection_source_pairs = {(s["commit_sha"], s["artifact_sha256"]) for s in projection["sources"]}
    fig_provenance_ok = (
        fig_token_re is not None
        and isinstance(fig_sha, str)
        and HEX_SHA64_NONZERO_RE.fullmatch(fig_sha) is not None
        and isinstance(fig_commit, str)
        and pvp.HEX_SHA40_RE.fullmatch(fig_commit) is not None
        and bool(fig_commit.strip("0"))
        and (fig_commit, fig_sha) in projection_source_pairs
        and fig_token_re.search(typst_clean) is not None
        and fig_token_re.search(astro_rendered_text) is not None
    )
    if fig_provenance_ok:
        figure_status = "pass"
    else:
        figure_status = "fail"
        reasons.append("figure_provenance_incomplete")

    fig_rights_ok = fig_rights == "rights_cleared_public" if audience == "public" else fig_rights in ("rights_cleared_public", "restricted")
    if not fig_rights_ok:
        reasons.append(f"figure_rights_not_eligible:{fig_rights}")

    # 4. Layout (headings hierarchy outside code fences/comments + relative link & image target checks).
    md_heading_levels = [len(m.group(1)) for m in MD_HEADING_RE.finditer(astro_rendered_text)]
    typst_heading_levels = [len(m.group(1)) for m in TYPST_HEADING_RE.finditer(typst_clean)]
    links_ok = True
    for link in MD_LINK_RE.findall(astro_rendered_text):
        if link.startswith(("#", "https://", "http://", "mailto:")):
            continue
        if not _validate_target_file_link(root, link, reasons):
            links_ok = False
    md_imgs = MD_IMG_RE.findall(astro_rendered_text)
    for _, img_target in md_imgs:
        if img_target.startswith(("https://", "http://")):
            continue
        if not _validate_target_file_link(root, img_target, reasons):
            links_ok = False
    if _check_heading_sequence(md_heading_levels) and _check_heading_sequence(typst_heading_levels) and links_ok:
        layout_status = "pass"
    else:
        layout_status = "fail"
        if not _check_heading_sequence(md_heading_levels) or not _check_heading_sequence(typst_heading_levels):
            reasons.append("invalid_heading_hierarchy")

    # 5. Accessibility (lang in YAML frontmatter only, non-empty alt text, table headers).
    has_lang = bool(re.search(r"^lang:\s*['\"]?[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?['\"]?\s*$", frontmatter, re.MULTILINE))
    md_imgs_ok = all(alt.strip() for alt, _ in md_imgs) if md_imgs else False
    typst_alts = _extract_typst_figure_alts(typst_text)
    typst_alts_ok = all(alt.strip() for alt in typst_alts) if typst_alts else False
    meta_alt_ok = isinstance(fig_alt, str) and bool(fig_alt.strip())
    columns = table_data.get("columns")
    table_headers_ok = isinstance(columns, list) and bool(columns) and all(isinstance(c, str) and c.strip() for c in columns)
    if has_lang and md_imgs_ok and typst_alts_ok and meta_alt_ok and table_headers_ok:
        a11y_status = "pass"
    else:
        a11y_status = "fail"
        reasons.append("accessibility_check_failed")

    # 6. Audience / rights gate (includes both projection sources and figure metadata).
    rights_eligible = validation["eligible"] and fig_rights_ok
    rights_status = "pass" if rights_eligible else "fail"

    checks = {
        "citations": citations_status,
        "numeric_parity": numeric_status,
        "figure_provenance": figure_status,
        "layout": layout_status,
        "accessibility": a11y_status,
        "audience_rights": rights_status,
    }

    if not rights_eligible:
        state = "held"
    elif all(status == "pass" for status in checks.values()):
        state = "validated"
    else:
        state = "failed"

    output_hashes = {
        "astro_page_source": sha256_bytes(astro_bytes),
        "typst_brief_source": sha256_bytes(typst_bytes),
    }
    template_fingerprints = {
        t["template_id"]: t["digest_sha256"] for t in sorted(projection["templates"], key=lambda x: x["template_id"])
    }
    input_fp = sha256_json(
        {
            "plan_sha256": build_plan["plan_sha256"],
            "table_sha256": sha256_bytes(table_bytes),
            "figure_meta_sha256": sha256_bytes(fig_bytes),
            "typst_source_sha256": sha256_bytes(typst_bytes),
            "astro_source_sha256": sha256_bytes(astro_bytes),
        }
    )
    sorted_commits = sorted(projection_commits)
    receipt = {
        "schema_version": 1,
        "receipt_id": f"{projection['projection_id']}-{input_fp[:12]}",
        "projection_sha256": validation["projection_sha256"],
        "state": state,
        "input_fingerprint_sha256": input_fp,
        "template_fingerprints": template_fingerprints,
        "output_hashes": output_hashes,
        "validation_checks": checks,
        "editorial_shadow": editorial_shadow,
        "attempt_number": 1,
        "max_attempts": 3,
        "last_verified_revision": sorted_commits[0] if state == "validated" else None,
        "release_authorized": False,
        "scientific_acceptance_inferred": False,
        "reasons": sorted(set(reasons)),
        "recorded_at": recorded_at,
    }
    receipt_validator = _compile_schema(receipt_schema_path)
    receipt_validator(receipt)
    return receipt


def _validate_prior_state(prior_state: Mapping[str, Any], scope: str) -> dict[str, Any]:
    if not isinstance(prior_state, Mapping):
        raise PublicationError("prior_state must be a JSON object")
    if prior_state.get("scope") != scope:
        raise PublicationError("scope mismatch between event and prior_state")
    active_writer = prior_state.get("active_writer")
    if active_writer is not None:
        active_writer = pvp.require_nonempty_str(active_writer, "prior_state.active_writer")
    seen_ids = _strict_str_list(prior_state.get("seen_event_ids", []), "prior_state.seen_event_ids")
    if len(seen_ids) > MAX_SEEN_EVENTS:
        raise PublicationError("prior_state.seen_event_ids exceeds bound")
    attempts_raw = prior_state.get("attempts_by_key", {})
    if not isinstance(attempts_raw, Mapping):
        raise PublicationError("prior_state.attempts_by_key must be an object")
    attempts_by_key: dict[str, int] = {}
    for k, v in attempts_raw.items():
        _check_sha256_nonzero(k, "prior_state.attempts_by_key key")
        attempts_by_key[k] = pvp.require_nonbool_int(v, f"prior_state.attempts_by_key.{k}", minimum=0)
    failed_raw = prior_state.get("failed_receipts", [])
    if not isinstance(failed_raw, list) or len(failed_raw) > MAX_FAILED_RECEIPTS:
        raise PublicationError("prior_state.failed_receipts invalid or exceeds bound")
    exhausted_raw = prior_state.get("closed_failed_keys", [])
    closed_failed_keys = _strict_str_list(exhausted_raw, "prior_state.closed_failed_keys")
    for key in closed_failed_keys:
        _check_sha256_nonzero(key, "prior_state.closed_failed_keys entry")
    last_rev = prior_state.get("last_verified_revision")
    if last_rev is not None:
        pvp.require_hex_sha40(last_rev, "prior_state.last_verified_revision", reject_all_zero=True)
    last_fp = prior_state.get("last_verified_fingerprint")
    if last_fp is not None:
        _check_sha256_nonzero(last_fp, "prior_state.last_verified_fingerprint")
    current_state = prior_state.get("current_state", "discovered")
    if not isinstance(current_state, str) or current_state not in LIFECYCLE_STATES:
        raise PublicationError(f"prior_state.current_state invalid: {current_state!r}")
    raw_serving = prior_state.get("serving_stale_last_verified", False)
    pvp.require_bool(raw_serving, "prior_state.serving_stale_last_verified")
    return {
        "scope": scope,
        "active_writer": active_writer,
        "seen_event_ids": seen_ids,
        "attempts_by_key": attempts_by_key,
        "failed_receipts": list(failed_raw),
        "closed_failed_keys": closed_failed_keys,
        "last_verified_revision": last_rev,
        "last_verified_fingerprint": last_fp,
        "current_state": current_state,
        "serving_stale_last_verified": raw_serving,
    }


def reconcile_publication_state(
    event: Mapping[str, Any],
    prior_state: Mapping[str, Any] | None = None,
    *,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Bounded event/daily metadata-only reconciler with dedup, locking, and finite attempts."""
    pvp.require_nonbool_int(max_retries, "max_retries", minimum=1, maximum=10)
    if not isinstance(event, Mapping):
        raise PublicationError("event must be a JSON object")

    scope = pvp.require_nonempty_str(event.get("scope"), "event.scope")
    event_id = pvp.require_nonempty_str(event.get("event_id"), "event.event_id")
    input_key = _check_sha256_nonzero(event.get("input_fingerprint_sha256"), "event.input_fingerprint_sha256")
    writer_id = pvp.require_nonempty_str(event.get("writer_id"), "event.writer_id")
    outcome = event.get("outcome")
    if outcome not in ("success", "transient_failure", "permanent_failure", "hold"):
        raise PublicationError("event.outcome invalid")
    timestamp = _validate_rfc3339(event.get("timestamp"), "event.timestamp")
    reason_raw = event.get("reason")
    reason_text = pvp.require_nonempty_str(reason_raw, "event.reason", max_length=512) if reason_raw is not None else outcome

    if prior_state is None:
        state = {
            "scope": scope,
            "active_writer": None,
            "seen_event_ids": [],
            "attempts_by_key": {},
            "failed_receipts": [],
            "closed_failed_keys": [],
            "last_verified_revision": None,
            "last_verified_fingerprint": None,
            "current_state": "discovered",
            "serving_stale_last_verified": False,
        }
    else:
        state = _validate_prior_state(prior_state, scope)

    seen_ids = list(state["seen_event_ids"])
    attempts_by_key = dict(state["attempts_by_key"])
    failed_receipts = list(state["failed_receipts"])
    closed_failed_keys = set(state["closed_failed_keys"])

    if event_id in seen_ids:
        return {**state, "action": "deduplicated_noop", "reason": f"duplicate_event:{event_id}"}

    active_writer = state["active_writer"]
    if active_writer is not None and active_writer != writer_id:
        return {**state, "action": "writer_lock_conflict", "reason": f"active_writer_exists:{active_writer}"}

    prev_attempts = attempts_by_key.get(input_key, 0)
    if outcome == "success":
        if input_key in closed_failed_keys:
            return {
                **state,
                "action": "rejected_after_terminal_failure",
                "reason": f"terminal_failure_recorded:{input_key}",
            }
        candidate_rev = pvp.require_hex_sha40(
            event.get("revision_sha"), "event.revision_sha", reject_all_zero=True
        )
        if len(seen_ids) >= MAX_SEEN_EVENTS:
            raise PublicationError("seen_event_ids ceiling reached")
        seen_ids.append(event_id)
        attempts_by_key[input_key] = prev_attempts + 1
        return {
            "scope": scope,
            "active_writer": None,
            "seen_event_ids": seen_ids,
            "attempts_by_key": attempts_by_key,
            "failed_receipts": failed_receipts,
            "closed_failed_keys": sorted(closed_failed_keys),
            "last_verified_revision": candidate_rev,
            "last_verified_fingerprint": input_key,
            "current_state": "validated",
            "serving_stale_last_verified": False,
            "action": "accepted_validated",
            "reason": "verified_update",
        }

    if outcome == "hold":
        if len(seen_ids) >= MAX_SEEN_EVENTS:
            raise PublicationError("seen_event_ids ceiling reached")
        seen_ids.append(event_id)
        has_last_verified = state["last_verified_revision"] is not None
        return {
            "scope": scope,
            "active_writer": None,
            "seen_event_ids": seen_ids,
            "attempts_by_key": attempts_by_key,
            "failed_receipts": failed_receipts,
            "closed_failed_keys": sorted(closed_failed_keys),
            "last_verified_revision": state["last_verified_revision"],
            "last_verified_fingerprint": state["last_verified_fingerprint"],
            "current_state": "held",
            "serving_stale_last_verified": has_last_verified,
            "action": "held_preserving_last_verified",
            "reason": reason_text,
        }

    if input_key in closed_failed_keys:
        return {
            **state,
            "retry_allowed": False,
            "action": "rejected_after_terminal_failure",
            "reason": f"terminal_failure_recorded:{input_key}",
        }
    if prev_attempts >= max_retries:
        closed_failed_keys.add(input_key)
        return {
            **state,
            "closed_failed_keys": sorted(closed_failed_keys),
            "retry_allowed": False,
            "action": "failed_retry_exhausted",
            "reason": f"retry_attempts_exhausted:{input_key}",
        }

    if len(seen_ids) >= MAX_SEEN_EVENTS:
        raise PublicationError("seen_event_ids ceiling reached")
    new_attempts = prev_attempts + 1
    seen_ids.append(event_id)
    attempts_by_key[input_key] = new_attempts
    if len(failed_receipts) >= MAX_FAILED_RECEIPTS:
        raise PublicationError("failed_receipts ceiling reached")
    failed_receipts.append(
        {
            "event_id": event_id,
            "input_fingerprint_sha256": input_key,
            "attempt": new_attempts,
            "outcome": outcome,
            "timestamp": timestamp,
            "reason": reason_text,
        }
    )
    retry_allowed = outcome == "transient_failure" and new_attempts < max_retries
    if not retry_allowed:
        closed_failed_keys.add(input_key)
    has_last_verified = state["last_verified_revision"] is not None
    return {
        "scope": scope,
        "active_writer": None,
        "seen_event_ids": seen_ids,
        "attempts_by_key": attempts_by_key,
        "failed_receipts": failed_receipts,
        "closed_failed_keys": sorted(closed_failed_keys),
        "last_verified_revision": state["last_verified_revision"],
        "last_verified_fingerprint": state["last_verified_fingerprint"],
        "current_state": "failed",
        "serving_stale_last_verified": has_last_verified,
        "retry_allowed": retry_allowed,
        "action": "retry_scheduled_bounded" if retry_allowed else "failed_retry_exhausted",
        "reason": reason_text,
    }


def _opt_str(value: Any, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PublicationError(f"{label}: expected_str_or_null")
    return value.strip().lower()


def classify_estate_applicability(
    repositories: Sequence[Mapping[str, Any]],
    *,
    generated_at: str | None = None,
    source_label: str = "caller_supplied_public_metadata",
    excluded_counts: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Deterministically classify active public repositories without leaking private names."""
    if not isinstance(repositories, Sequence) or isinstance(repositories, (str, bytes)):
        raise PublicationError("repositories must be a sequence of objects")

    buckets: dict[str, list[dict[str, Any]]] = {
        "software_docs": [],
        "research_publication": [],
        "hybrid": [],
        "not_applicable": [],
        "held_or_unknown": [],
    }
    seen_names: set[str] = set()
    redacted_non_public = 0

    for repo in sorted(repositories, key=lambda r: str(r.get("name", "")).lower() if isinstance(r, Mapping) else ""):
        if not isinstance(repo, Mapping):
            raise PublicationError("each repository entry must be an object")

        # Strict visibility/privacy check: non-public or ambiguous visibility never emits raw names.
        raw_private = repo.get("private")
        raw_vis = repo.get("visibility")
        raw_unavail = repo.get("unavailable")
        if (
            (raw_private is not None and not isinstance(raw_private, bool))
            or (raw_unavail is not None and not isinstance(raw_unavail, bool))
            or (raw_vis is not None and not isinstance(raw_vis, str))
        ):
            redacted_non_public += 1
            buckets["held_or_unknown"].append({"name": None, "reason": "ambiguous_visibility_metadata"})
            continue

        explicit_public = (
            (raw_private is False and (raw_vis is None or raw_vis.strip().lower() == "public"))
            or (raw_vis is not None and raw_vis.strip().lower() == "public" and raw_private is None)
        )
        is_private = raw_private is True or (raw_vis is not None and raw_vis.strip().lower() != "public")
        if is_private or raw_unavail is True:
            redacted_non_public += 1
            buckets["held_or_unknown"].append(
                {"name": None, "reason": "private_or_unavailable_redacted"}
            )
            continue
        if not explicit_public:
            redacted_non_public += 1
            buckets["held_or_unknown"].append(
                {"name": None, "reason": "ambiguous_visibility_metadata"}
            )
            continue

        name = repo.get("name")
        if not isinstance(name, str) or not name.strip():
            buckets["held_or_unknown"].append({"name": None, "reason": "missing_repository_name"})
            continue
        norm_name = name.strip().lower()
        if norm_name in seen_names:
            raise PublicationError(f"duplicate repository entry: {name}")
        seen_names.add(norm_name)

        # Reject/hold archived, fork, and disabled repositories from the active denominator.
        for flag in ("archived", "fork", "disabled"):
            val = repo.get(flag)
            if val is not None and not isinstance(val, bool):
                buckets["held_or_unknown"].append({"name": name, "reason": f"invalid_{flag}_flag"})
                break
            if val is True:
                buckets["held_or_unknown"].append({"name": name, "reason": f"excluded_{flag}"})
                break
        else:
            raw_has_pages = repo.get("has_pages", False)
            if not isinstance(raw_has_pages, bool):
                buckets["held_or_unknown"].append({"name": name, "reason": "invalid_has_pages_flag"})
                continue
            has_pages = raw_has_pages

            language = _opt_str(repo.get("language"), f"{name}.language")
            description = _opt_str(repo.get("description"), f"{name}.description")
            topics_raw = repo.get("topics")
            if topics_raw is None:
                topics: set[str] = set()
            else:
                topics = {t.lower() for t in _strict_str_list(topics_raw, f"{name}.topics")}

            if norm_name in META_REPO_NAMES or any(norm_name.startswith(p) for p in SOFTWARE_DOC_TEMPLATE_PREFIXES):
                buckets["software_docs"].append(
                    {
                        "name": name,
                        "reason": "central_standards_or_code_template_docs",
                        "preferred_renderer": "astro_polyglot",
                    }
                )
                continue

            if any(norm_name.startswith(p) for p in RESEARCH_TEMPLATE_PREFIXES):
                buckets["research_publication"].append(
                    {
                        "name": name,
                        "reason": "academic_publication_or_thesis_template",
                        "preferred_renderer": "typst" if "typst" in norm_name else "latex",
                    }
                )
                continue

            if not description and not topics and not language and not has_pages:
                buckets["held_or_unknown"].append({"name": name, "reason": "insufficient_public_metadata"})
                continue

            text_tokens = set(re.findall(r"[a-z0-9-]+", description)) | topics | set(re.findall(r"[a-z0-9]+", norm_name))
            is_cli_only = any(marker in norm_name for marker in CLI_ONLY_MARKERS) or norm_name.endswith("-cli")
            is_doc_like = has_pages or bool(text_tokens & DOC_TOPIC_KEYWORDS) or language in {"astro", "mdx", "html", "css"}
            is_research_like = (not is_cli_only) and (
                bool(text_tokens & RESEARCH_TOPIC_KEYWORDS) or language in {"typst", "tex", "r", "jupyter notebook", "quarto"}
            )

            if is_doc_like and is_research_like:
                category, reason, renderer = "hybrid", "pages_or_docs_plus_research_or_typesetting_signals", "astro_polyglot+typst"
            elif is_research_like:
                category, reason, renderer = "research_publication", "research_or_typesetting_signals", "typst"
            elif is_doc_like:
                category, reason, renderer = "software_docs", "pages_or_documentation_signals", "astro_polyglot"
            else:
                category, reason, renderer = "not_applicable", "software_or_tooling_without_publication_profile_signals", "none"

            buckets[category].append({"name": name, "reason": reason, "preferred_renderer": renderer})

    counts = {key: len(items) for key, items in buckets.items()}
    total = sum(counts.values())
    applicable = counts["software_docs"] + counts["research_publication"] + counts["hybrid"]
    timestamp = generated_at if generated_at is not None else datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _validate_rfc3339(timestamp, "generated_at")
    return {
        "schema_version": 1,
        "generated_at": timestamp,
        "source": source_label,
        "scope": "active_public_nonfork_nonarchived",
        "excluded_counts": dict(excluded_counts) if excluded_counts is not None else None,
        "redacted_non_public_count": redacted_non_public,
        "total_observed": total,
        "applicable_total": applicable,
        "counts": counts,
        "portfolio_acceptance_open": True,
        "consumer_rollout_verified": False,
        "receipts_evaluated": False,
        "buckets": buckets,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate-projection", help="Validate a publication projection JSON file.")
    p_val.add_argument("projection", type=Path)

    p_plan = sub.add_parser("plan", help="Plan deterministic incremental publication builds.")
    p_plan.add_argument("projection", type=Path)
    p_plan.add_argument("--cache-index", type=Path)
    p_plan.add_argument("--cache-root", type=Path)

    p_qual = sub.add_parser("qualify-fixtures", help="Qualify inert Typst and Astro Polyglot source fixtures.")
    p_qual.add_argument("fixtures_dir", type=Path)
    p_qual.add_argument("--recorded-at", default="2026-12-26T00:00:00Z")

    p_rec = sub.add_parser("reconcile", help="Reconcile a metadata event against prior state JSON.")
    p_rec.add_argument("event", type=Path)
    p_rec.add_argument("--prior-state", type=Path)
    p_rec.add_argument("--max-retries", type=int, default=3)

    p_cls = sub.add_parser("classify-estate", help="Classify active public repository metadata (strict JSON or JSONL).")
    p_cls.add_argument("inventory", type=Path)
    p_cls.add_argument("--output", type=Path)
    p_cls.add_argument("--generated-at")
    p_cls.add_argument("--source-label", default="caller_supplied_public_metadata")

    args = parser.parse_args(argv)
    try:
        if args.command == "validate-projection":
            result = validate_projection(_load_json_strict(args.projection))
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0 if result["eligible"] else 1
        if args.command == "plan":
            cache_idx = _load_json_strict(args.cache_index) if args.cache_index else None
            result = plan_publication_build(
                _load_json_strict(args.projection),
                cache_idx,
                cache_root=args.cache_root,
            )
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0 if result["state"] == "planned" else 1
        if args.command == "qualify-fixtures":
            receipt = qualify_inert_fixtures(args.fixtures_dir, recorded_at=args.recorded_at)
            print(json.dumps(receipt, indent=2, sort_keys=True))
            return 0 if receipt["state"] == "validated" else 1
        if args.command == "reconcile":
            prior = _load_json_strict(args.prior_state) if args.prior_state else None
            result = reconcile_publication_state(
                _load_json_strict(args.event),
                prior,
                max_retries=args.max_retries,
            )
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0 if result["action"] in ("accepted_validated", "deduplicated_noop") else 1
        if args.command == "classify-estate":
            if args.output is not None:
                same_path = args.inventory.resolve() == args.output.resolve()
                same_file = (
                    args.inventory.exists()
                    and args.output.exists()
                    and os.path.samefile(args.inventory, args.output)
                )
                if same_path or same_file:
                    raise PublicationError("output path must not match input inventory path")
            repos = _load_inventory_strict(args.inventory)
            report = classify_estate_applicability(
                repos,
                generated_at=args.generated_at,
                source_label=args.source_label,
            )
            payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
            if args.output is not None:
                args.output.write_text(payload, encoding="utf-8")
            else:
                sys.stdout.write(payload)
            return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, PublicationError, pvp.PolicyValidationError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
