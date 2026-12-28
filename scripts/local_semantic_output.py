"""Offline typed maintenance receipts; validation never grants operational authority.

The caller supplies fresh, trusted context and native verification evidence. This
module checks associations and observes Git; it does not authenticate those inputs,
judge semantic correctness, execute checks, or replace native decision contracts.
"""

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from local_agent_maintenance import validate_candidate_diff

MAX_BYTES = 131072
KINDS = frozenset(("patch", "assessment", "disposition", "no_change", "abstain"))
DISPOSITIONS = frozenset(("actionable", "duplicate_candidate", "needs_information",
                          "already_addressed", "blocked", "continuing_tracker", "unknown"))
ABSTENTIONS = frozenset(("unknown", "insufficient_evidence", "stale_input",
                        "unsupported", "model_unavailable", "disagreement"))
BINDING_FIELDS = {"repository_id", "repository", "source_sha", "work_item_id",
                  "work_item_sha256", "policy_sha256"}
BASE_FIELDS = {"schema_version", "kind", "binding", "summary", "evidence_sha256"}
EXTRA_FIELDS = {"patch": {"patch_sha256"}, "assessment": set(), "no_change": set(),
                "disposition": {"disposition", "decision_request_sha256", "decision_response_sha256"},
                "abstain": {"reason"}}
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
GIT_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
RFC3339 = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])\Z"
)


def _text(value, limit=4096):
    try:
        return type(value) is str and bool(value.strip()) and len(value.encode("utf-8")) <= limit
    except UnicodeError:
        return False


def _matches(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _binding(value):
    return (type(value) is dict and set(value) == BINDING_FIELDS
            and type(value["repository_id"]) is int and 0 < value["repository_id"] < 2**63
            and _text(value["repository"], 201)
            and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value["repository"]) is not None
            and _matches(GIT_SHA, value["source_sha"])
            and _text(value["work_item_id"], 128)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]*", value["work_item_id"]) is not None
            and all(_matches(SHA256, value[k]) for k in ("work_item_sha256", "policy_sha256")))


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _result(reason, **details):
    return {"schema_version": 1, "scope": "offline_contract", "valid": reason == "",
            "reason": reason, "semantic_accepted": False, "identity_verified": False,
            "inference_authorized": False, "write_authorized": False,
            "merge_authorized": False, "close_authorized": False, **details}


def _valid_proposal(proposal):
    if (type(proposal) is not dict or type(proposal.get("schema_version")) is not int
            or proposal["schema_version"] != 1 or type(proposal.get("kind")) is not str
            or proposal["kind"] not in KINDS):
        return False
    kind = proposal["kind"]
    if (set(proposal) != BASE_FIELDS | EXTRA_FIELDS[kind]
            or not _binding(proposal["binding"]) or not _text(proposal["summary"])):
        return False
    evidence = proposal["evidence_sha256"]
    if (type(evidence) is not list or not (0 if kind == "abstain" else 1) <= len(evidence) <= 32
            or not all(_matches(SHA256, value) for value in evidence)
            or len(set(evidence)) != len(evidence)):
        return False
    if kind == "patch":
        return _matches(SHA256, proposal["patch_sha256"])
    if kind == "disposition":
        return (type(proposal["disposition"]) is str and proposal["disposition"] in DISPOSITIONS
                and all(_matches(SHA256, proposal[key]) for key in
                        ("decision_request_sha256", "decision_response_sha256")))
    if kind == "abstain":
        return type(proposal["reason"]) is str and proposal["reason"] in ABSTENTIONS
    return True


def _passed_verification(receipt, binding):
    """Check a strict required-field subset of verification-receipt.schema.json.

    Optional top-level fields are deliberately unsupported. They are rejected,
    never silently dropped or partially validated. Producer, freshness policy
    and semantic scope remain the caller's responsibility.
    """
    required = {"schema_version", "repository", "revision", "generated_at", "result", "checks"}
    if (type(receipt) is not dict or set(receipt) != required
            or type(receipt["schema_version"]) is not int or receipt["schema_version"] != 1
            or receipt["repository"] != binding["repository"]
            or receipt["revision"] != binding["source_sha"] or receipt["result"] != "pass"
            or not _matches(RFC3339, receipt["generated_at"])):
        return False
    try:
        if datetime.fromisoformat(receipt["generated_at"].replace("Z", "+00:00")).tzinfo is None:
            return False
        _digest(receipt)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return False
    checks = receipt["checks"]
    if type(checks) is not list or not 1 <= len(checks) <= 10000:
        return False
    names = set()
    for check in checks:
        if (type(check) is not dict or not {"name", "result"} <= set(check)
                <= {"name", "result", "duration_seconds", "evidence", "reason"}
                or not _text(check["name"], 256) or check["name"] in names
                or check["result"] != "pass"):
            return False
        if "duration_seconds" in check and (
            type(check["duration_seconds"]) not in (int, float) or check["duration_seconds"] < 0
        ):
            return False
        if any(type(check[key]) is not str for key in ("evidence", "reason") if key in check):
            return False
        names.add(check["name"])
    return True


def validate_output(proposal, expected_binding, repo_dir, *, verification=None):
    """Bind a typed outcome to fresh context and the actual candidate checkout.

    Assessment/disposition evidence references remain advisory. Native decision
    probabilities must already have passed D01/D02 normalization; this envelope
    deliberately neither accepts nor recalculates probabilities. No-change checks
    accept only the required-field native verification-receipt subset. Its
    canonical JSON digest must be cited in the proposal; this association does
    not prove receipt provenance or task correctness.
    """
    if not _binding(expected_binding) or not _valid_proposal(proposal):
        return _result("invalid_contract")
    if proposal["binding"] != expected_binding:
        return _result("stale_binding")
    repo_dir = Path(repo_dir)
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_dir, capture_output=True,
                              text=True, check=True).stdout.strip()
        if head != expected_binding["source_sha"]:
            return _result("source_head_mismatch")
        diff = validate_candidate_diff(repo_dir)
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return _result("git_observation_failed")
    kind = proposal["kind"]
    details = {"kind": kind, "binding": dict(expected_binding),
               "proposal_sha256": _digest(proposal), "patch_sha256": ""}
    if kind == "patch":
        if not diff["valid"]:
            return _result("invalid_patch", **details)
        if diff["patch_sha256"] != proposal["patch_sha256"]:
            return _result("patch_binding_mismatch", **details)
        details["patch_sha256"] = diff["patch_sha256"]
    elif diff["reason"] != "empty_diff" or diff["changed_file_count"] != 0:
        return _result("unexpected_mutation", **details)
    if kind == "no_change":
        if verification is None:
            return _result("native_evidence_required", **details)
        if not _passed_verification(verification, expected_binding):
            return _result("invalid_native_evidence", **details)
        details["verification_sha256"] = _digest(verification)
        if details["verification_sha256"] not in proposal["evidence_sha256"]:
            return _result("native_evidence_binding_mismatch", **details)
    elif kind == "disposition":
        for key in EXTRA_FIELDS[kind]:
            details[key] = proposal[key]
    elif kind == "abstain":
        details["abstention_reason"] = proposal["reason"]
    return _result("", **details)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


def _constant(_value):
    raise ValueError("invalid_number")


def decode(raw):
    """Bounded strict JSON object decoder for command-line inputs."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("invalid_size")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
        if type(result) is not dict:
            raise ValueError("invalid_object")
        _digest(result)
        return result
    except (UnicodeError, ValueError, RecursionError, OverflowError):
        raise ValueError("invalid_json") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--repo-dir", type=Path, required=True)
    parser.add_argument("--verification", type=Path)
    args = parser.parse_args(argv)

    def read(path):
        with path.open("rb") as handle:
            return decode(handle.read(MAX_BYTES + 1))

    try:
        result = validate_output(read(args.proposal), read(args.binding), args.repo_dir,
                                 verification=read(args.verification) if args.verification else None)
    except (OSError, ValueError):
        result = _result("input_error")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
