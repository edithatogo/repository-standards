"""Synthetic receipt boundary oracle and deterministic corpus; no fuzz dependency."""

import argparse
import hashlib
import json
import math
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from scripts import verify_receipt as target


REPOSITORY = "synthetic/receipt-fuzz"
REVISION = "a" * 40
CUTOFF = datetime(2026, 11, 29, 12, tzinfo=UTC)
NOW = datetime(2026, 11, 29, 13, tzinfo=UTC)
REQUIRED = ("tests", "security")
# Independent contract constant: a target limit mutation must not move the oracle.
MAX_RECEIPT_BYTES = 1024 * 1024
TIMESTAMP = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:\.([0-9]{1,6}))?(Z|[+-][0-9]{2}:[0-9]{2})"
)


def require(condition, reason):
    """An oracle failure remains active even when Python assertions are disabled."""
    if not condition:
        raise AssertionError(reason)


def document(**changes):
    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "revision": REVISION,
        "generated_at": "2026-11-29T12:30:00Z",
        "result": "pass",
        "checks": [{"name": "tests", "result": "pass"},
                   {"name": "security", "result": "pass"}],
        **changes,
    }


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def context(raw):
    # Deliberately recomputed only to reach the parser with synthetic mutations.
    # This is not independent authentication or provenance evidence.
    return {
        "expected_digest": hashlib.sha256(raw).hexdigest(),
        "repository": REPOSITORY,
        "revision": REVISION,
        "required_checks": REQUIRED,
        "not_before": CUTOFF,
        "now": NOW,
    }


def _distinct_object(pairs):
    keys = [key for key, _ in pairs]
    require(len(keys) == len(set(keys)), "accepted_duplicate_json_key")
    return dict(pairs)


def _finite_tree(value):
    if isinstance(value, float):
        require(math.isfinite(value), "accepted_nonfinite_number")
    elif isinstance(value, dict):
        for child in value.values():
            _finite_tree(child)
    elif isinstance(value, list):
        for child in value:
            _finite_tree(child)


def exercise(raw, *, inspect=None):
    """Reject documented invalid inputs; challenge every accepted result."""
    inspect = target.inspect_receipt if inspect is None else inspect
    try:
        result = inspect(raw, **context(raw))
    except target.ReceiptError:
        return "invalid"

    require(isinstance(result, dict), "result_not_mapping")
    require(result.get("mode") == "offline_consistency_only", "changed_mode")
    require(result.get("write_authorized") is False, "write_authority_granted")
    require(result.get("provenance_verified") is False, "provenance_invented")

    # Parse independently of the target's helper functions and reject duplicates.
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_distinct_object)
    _finite_tree(value)
    require(isinstance(value, dict), "accepted_non_object")
    require(type(value.get("schema_version")) is int
            and value["schema_version"] == 1, "accepted_schema_version")
    require(value.get("repository") == REPOSITORY, "accepted_wrong_repository")
    require(value.get("revision") == REVISION, "accepted_wrong_revision")
    generated = value.get("generated_at")
    match = TIMESTAMP.fullmatch(generated) if isinstance(generated, str) else None
    require(match is not None, "accepted_timestamp_representation")
    offset = match.group(3)
    if offset != "Z":
        require(int(offset[1:3]) < 24 and int(offset[4:6]) < 60,
                "accepted_invalid_offset")
    instant = datetime.fromisoformat(generated.replace("Z", "+00:00"))
    require(CUTOFF <= instant <= NOW, "accepted_stale_or_future_receipt")

    checks = value.get("checks")
    require(isinstance(checks, list) and bool(checks), "accepted_empty_checks")
    require(all(isinstance(check, dict) for check in checks), "accepted_check_type")
    names = [check.get("name") for check in checks]
    require(all(isinstance(name, str) and name and name == name.strip()
                and name.isprintable() for name in names), "accepted_check_name")
    require(len(names) == len(set(names)), "accepted_duplicate_check")
    require(set(REQUIRED).issubset(names), "accepted_missing_required_check")
    statuses = [check.get("result") for check in checks]
    require(all(status in ("pass", "fail", "skip") for status in statuses),
            "accepted_check_result")
    expected = ("fail" if "fail" in statuses else
                "partial" if "skip" in statuses else "pass")
    require(value.get("result") == expected, "accepted_false_aggregate")
    require(result.get("result") == expected, "returned_false_aggregate")
    require(type(result.get("check_count")) is int
            and result["check_count"] == len(names), "incorrect_check_count")
    require(type(result.get("required_check_count")) is int
            and result["required_check_count"] == len(REQUIRED),
            "incorrect_required_count")
    return expected


def seed_cases():
    """Reviewable synthetic cases with outcomes specified independently."""
    cases = []

    def add(name, value, expected="invalid"):
        cases.append((name, encode(value), expected))

    add("valid-pass", document(), "pass")
    failed = [{"name": "tests", "result": "pass"},
              {"name": "security", "result": "fail"}]
    skipped = [{"name": "tests", "result": "pass"},
               {"name": "security", "result": "skip"}]
    add("valid-fail", document(checks=failed, result="fail"), "fail")
    add("valid-partial", document(checks=skipped, result="partial"), "partial")
    add("fail-dominates-skip", document(
        checks=failed + [{"name": "optional", "result": "skip"}], result="fail"), "fail")
    add("optional-skip", document(
        checks=document()["checks"] + [{"name": "optional", "result": "skip"}],
        result="partial"), "partial")
    add("failed-check-as-pass", document(checks=failed))
    add("skipped-check-as-pass", document(checks=skipped))
    add("wrong-repository", document(repository="synthetic/other"))
    add("wrong-revision", document(revision="b" * 40))
    add("boolean-version", document(schema_version=True))
    add("string-version", document(schema_version="1"))
    add("missing-check", document(checks=[{"name": "tests", "result": "pass"}]))
    add("duplicate-check", document(checks=document()["checks"] * 2))
    add("empty-checks", document(checks=[]))
    add("blank-check-name", document(
        checks=document()["checks"] + [{"name": " ", "result": "pass"}]))
    add("control-check-name", document(
        checks=document()["checks"] + [{"name": "control\nname", "result": "pass"}]))
    add("negative-duration", document(
        checks=[{"name": "tests", "result": "pass", "duration_seconds": -1},
                {"name": "security", "result": "pass"}]))
    add("quality-over-bound", document(quality_metrics={"line_coverage_percent": 101}))
    for name, timestamp, expected in (
        ("lower-time-bound", "2026-11-29T12:00:00Z", "pass"),
        ("upper-time-bound", "2026-11-29T13:00:00.000000Z", "pass"),
        ("equivalent-offset", "2026-11-29T22:30:00+10:00", "pass"),
        ("stale", "2026-11-29T11:59:59.999999Z", "invalid"),
        ("future", "2026-11-29T13:00:00.000001Z", "invalid"),
        ("naive-time", "2026-11-29T12:30:00", "invalid"),
        ("extra-precision", "2026-11-29T13:00:00.0000001Z", "invalid"),
        ("invalid-offset", "2026-11-29T12:30:00+00:60", "invalid"),
    ):
        add(name, document(generated_at=timestamp), expected)
    add("artifact-path-is-data", document(
        artifacts=[{"path": "../../not-a-real-file", "sha256": "0" * 64}]), "pass")
    good = encode(document())
    cases.extend([
        ("empty", b"", "invalid"),
        ("invalid-utf8", b"\xff", "invalid"),
        ("broken-json", b"{", "invalid"),
        ("non-object", b"[]", "invalid"),
        ("duplicate-json-key", b'{"result":"fail",' + good[1:], "invalid"),
        ("nan", good[:-1] + b',"quality_metrics":{"line_coverage_percent":NaN}}', "invalid"),
        ("infinite", good[:-1] + b',"quality_metrics":{"line_coverage_percent":1e999}}', "invalid"),
        ("deep-json", b"[" * 1500 + b"0" + b"]" * 1500, "invalid"),
    ])
    return cases


def self_test(*, inspect=None):
    """Fail a reject-all/broken bundle before any coverage-guided campaign."""
    inspect = target.inspect_receipt if inspect is None else inspect
    counts = {"pass": 0, "fail": 0, "partial": 0, "invalid": 0}
    for name, raw, expected in seed_cases():
        actual = exercise(raw, inspect=inspect)
        require(actual == expected, "seed_outcome:" + name)
        counts[actual] += 1
    original = encode(document())
    at_limit = original + b" " * (MAX_RECEIPT_BYTES - len(original))
    require(exercise(at_limit, inspect=inspect) == "pass", "valid_at_size_limit_rejected")
    oversized = at_limit + b" "
    try:
        inspect(oversized, **context(oversized))
    except target.ReceiptError as error:
        require(str(error) == "receipt_size", "wrong_size_rejection")
    else:
        raise AssertionError("size_limit_bypassed")
    substituted = original + b" "
    require(exercise(substituted, inspect=inspect) == "pass",
            "legitimate_json_whitespace_rejected")
    try:
        inspect(substituted, **context(original))
    except target.ReceiptError as error:
        require(str(error) == "digest_mismatch", "wrong_digest_rejection")
    else:
        raise AssertionError("byte_substitution_accepted")
    return {"synthetic_cases": len(seed_cases()), "outcomes": counts,
            "size_boundary": "passed", "digest_substitution": "passed",
            "write_authorized": False, "provenance_verified": False}


def write_corpus(path):
    """Generate identical corpus bytes without storing opaque seeds in Git."""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, raw, _ in seed_cases():
            info = zipfile.ZipInfo(name + ".seed", date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-corpus-zip", type=Path)
    args = parser.parse_args(argv)
    result = self_test()
    if args.write_corpus_zip is not None:
        write_corpus(args.write_corpus_zip)
        result["corpus_sha256"] = hashlib.sha256(args.write_corpus_zip.read_bytes()).hexdigest()
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
