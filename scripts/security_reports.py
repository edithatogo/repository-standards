#!/usr/bin/env python3
"""Build value-free scanner receipts and SARIF without changing alert state.

Callers must qualify native scanner output and actual target coverage first.
``build_report`` admits only typed findings and explicit input identities; it
does not infer successful execution from an empty result or process exit zero.
``privacy_report`` accepts trusted wrapper summaries, never raw scanner files.
Paths are private by default and never contribute to redacted fingerprints.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 16 * 1024 * 1024
MAX_FINDINGS = 10000
MAX_COUNT = 10000000
TOOLS = {"opengrep", "zizmor", "ast-grep", "gitleaks", "presidio"}
LEVELS = {"note": 0, "warning": 1, "error": 2}
ERRORS = {"execution_failed", "incomplete_coverage", "invalid_report", "unavailable_input"}
SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
RULE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,255}")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}")
REPORT_KEYS = {
    "schema_version", "tool", "source", "invocation", "coverage", "policy",
    "public_paths", "findings", "reviewed_count",
}


class ReportError(ValueError):
    """A fixed diagnostic code; untrusted text must not enter this exception."""


def _require(condition: bool, code: str = "invalid_report") -> None:
    if not condition:
        raise ReportError(code)


def _object(value: object, keys: set[str]) -> dict:
    _require(type(value) is dict and set(value) == keys)
    return dict(value)


def _count(value: object, *, minimum: int = 0) -> int:
    _require(type(value) is int and minimum <= value <= MAX_COUNT)
    return value


def _canonical(value: object) -> str:
    try:
        encoded = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError) as error:
        raise ReportError("invalid_report") from error
    _require(len(encoded.encode("utf-8")) <= MAX_BYTES, "report_too_large")
    return encoded


def _relative_path(value: object) -> str:
    _require(isinstance(value, str) and 0 < len(value) <= 1024)
    path = PurePosixPath(value)
    _require(
        not path.is_absolute() and str(path) == value and ".." not in path.parts
        and value != "." and "\\" not in value and ":" not in value
        and all(ord(char) >= 32 and ord(char) != 127
                and not 0xD800 <= ord(char) <= 0xDFFF for char in value)
    )
    return value


def build_report(
    tool: dict, source: dict, coverage: dict, findings: list[dict], *,
    exit_code: int | None = 0, status: str = "completed", error_code: str | None = None,
    mode: str = "blocking", threshold: str = "warning", public_paths: bool = False,
    reviewed_count: int = 0, admission: dict | None = None,
) -> dict:
    """Normalize safe findings and derive policy; no input object is modified.

    Tool keys: name/version/sha256/rules_sha256. Source keys:
    commit/inventory_sha256/config_sha256. Coverage keys: selected/scanned/skipped.
    Findings accept only rule_id/severity/count plus an optional path and line.
    A nonempty complete run may report exit 0 or exit 1 with findings. Errors
    and incomplete coverage fail even in advisory mode. Zero scope requires an
    explicit not_applicable declaration and a null exit code.
    """
    tool = _object(tool, {"name", "version", "sha256", "rules_sha256"})
    source = _object(source, {"commit", "inventory_sha256", "config_sha256"})
    coverage = _object(coverage, {"selected", "scanned", "skipped"})
    _require(isinstance(tool["name"], str) and tool["name"] in TOOLS)
    _require(isinstance(tool["version"], str) and VERSION.fullmatch(tool["version"]) is not None)
    for value in (tool["sha256"], tool["rules_sha256"], source["inventory_sha256"], source["config_sha256"]):
        _require(isinstance(value, str) and SHA256.fullmatch(value) is not None)
    _require(isinstance(source["commit"], str) and COMMIT.fullmatch(source["commit"]) is not None)
    selected, scanned, skipped = (_count(coverage[key]) for key in ("selected", "scanned", "skipped"))
    _require(scanned <= selected and skipped <= selected and scanned + skipped <= selected)
    _require(type(public_paths) is bool and isinstance(mode, str) and mode in {"blocking", "advisory"}
             and isinstance(threshold, str) and threshold in LEVELS)
    _require(isinstance(status, str) and status in {"completed", "error", "not_applicable"})
    _require(exit_code is None or (type(exit_code) is int and -255 <= exit_code <= 255))
    _require(error_code is None or (isinstance(error_code, str) and error_code in ERRORS))
    _count(reviewed_count)
    admitted_mode = admission is not None
    if admitted_mode:
        admission = _object(admission, {"kind", "catalogue_sha256", "inactive_count"})
        _require(admission["kind"] == "producer_catalogue"
                 and isinstance(admission["catalogue_sha256"], str)
                 and SHA256.fullmatch(admission["catalogue_sha256"]) is not None
                 and tool["name"] == "opengrep" and mode == "blocking"
                 and threshold == "warning" and reviewed_count == 0)
        _require(_count(admission["inactive_count"]) <= MAX_FINDINGS)
    _require(type(findings) is list and len(findings) <= MAX_FINDINGS)
    aggregate: dict[tuple, int] = {}
    admitted_aggregate: dict[tuple, int] = {}
    for finding in findings:
        allowed = {"rule_id", "severity", "count", "path", "line"}
        if admitted_mode:
            allowed.add("reviewed_not_applicable_count")
        _require(type(finding) is dict and {"rule_id", "severity"} <= set(finding)
                 and set(finding) <= allowed)
        rule, level = finding["rule_id"], finding["severity"]
        _require(isinstance(rule, str) and RULE_ID.fullmatch(rule) is not None
                 and isinstance(level, str) and level in LEVELS)
        count = _count(finding.get("count", 1), minimum=1)
        path = _relative_path(finding["path"]) if "path" in finding else None
        line = finding.get("line")
        _require(line is None or (path is not None and type(line) is int and 1 <= line <= 2147483647))
        key = (rule, level, path if public_paths else None, line if public_paths else None)
        aggregate[key] = _count(aggregate.get(key, 0) + count, minimum=1)
        if admitted_mode:
            admitted = _count(finding.get("reviewed_not_applicable_count", 0))
            _require(admitted <= count and (level != "note" or admitted == 0))
            admitted_aggregate[key] = _count(admitted_aggregate.get(key, 0) + admitted)
    normalized = []
    for (rule, level, path, line), count in sorted(
        aggregate.items(), key=lambda entry: (entry[0][0], entry[0][1], entry[0][2] or "", entry[0][3] or 0)
    ):
        row = {"rule_id": rule, "severity": level, "count": count}
        if path is not None:
            row["path"] = path
            if line is not None:
                row["line"] = line
        identity = {"tool": tool["name"], **{key: value for key, value in row.items() if key != "count"}}
        row["fingerprint"] = hashlib.sha256(_canonical(identity).encode("utf-8")).hexdigest()
        if admitted_mode:
            row["reviewed_not_applicable_count"] = admitted_aggregate[(rule, level, path, line)]
        normalized.append(row)
    if admitted_mode:
        reviewed_count = sum(item["reviewed_not_applicable_count"] for item in normalized)
        _require(reviewed_count + admission["inactive_count"] <= MAX_FINDINGS)
    if status == "not_applicable":
        _require(not selected and not scanned and not skipped and not normalized
                 and not reviewed_count and exit_code is None and error_code is None)
        verdict = "not_applicable"
    else:
        if status == "error":
            _require(error_code in ERRORS)
        else:
            _require(error_code is None)
            if exit_code != 0 and not (exit_code == 1 and normalized):
                status, error_code = "error", "execution_failed"
            elif not selected or scanned != selected or skipped:
                status, error_code = "error", "incomplete_coverage"
        verdict = "error" if status == "error" else (
            "fail" if mode == "blocking" and any(
                LEVELS[item["severity"]] >= LEVELS[threshold]
                and item["count"] > item.get("reviewed_not_applicable_count", 0)
                for item in normalized)
            else "pass"
        )
    _require(not admitted_mode or status == "completed" or not reviewed_count)
    report = {
        "schema_version": 2 if admitted_mode else 1, "tool": tool, "source": source, "coverage": coverage,
        "invocation": {"status": status, "exit_code": exit_code, "error_code": error_code},
        "policy": {"mode": mode, "threshold": threshold, "verdict": verdict},
        "public_paths": public_paths, "findings": normalized, "reviewed_count": reviewed_count,
    }
    if admitted_mode:
        report["admission"] = admission
    _canonical(report)
    return report


def validate_report(report: object) -> dict:
    """Reject extra fields, forged verdicts/fingerprints and noncanonical rows."""
    _require(type(report) is dict and type(report.get("schema_version")) is int
             and report["schema_version"] in {1, 2})
    admitted_mode = report["schema_version"] == 2
    document = _object(report, REPORT_KEYS | ({"admission"} if admitted_mode else set()))
    _count(document["reviewed_count"])
    invocation = _object(document["invocation"], {"status", "exit_code", "error_code"})
    policy = _object(document["policy"], {"mode", "threshold", "verdict"})
    _require(type(document["findings"]) is list and len(document["findings"]) <= MAX_FINDINGS)
    findings = []
    for row in document["findings"]:
        _require(type(row) is dict and "fingerprint" in row)
        findings.append({key: value for key, value in row.items() if key != "fingerprint"})
    expected = build_report(
        document["tool"], document["source"], document["coverage"], findings,
        **invocation, mode=policy["mode"], threshold=policy["threshold"],
        public_paths=document["public_paths"],
        reviewed_count=0 if admitted_mode else document["reviewed_count"],
        admission=document.get("admission"),
    )
    _require(expected == document)
    return expected


def _reports(value: dict | list[dict]) -> list[dict]:
    values = value if type(value) is list else [value]
    _require(0 < len(values) <= len(TOOLS))
    result = [validate_report(item) for item in values]
    owners = [item["tool"]["name"] for item in result]
    _require(len(set(owners)) == len(owners), "duplicate_report_owner")
    return sorted(result, key=lambda item: item["tool"]["name"])


def gate_exit_code(report_or_list: dict | list[dict]) -> int:
    """Return 2 for errors, 1 for blocking findings, otherwise 0 (including N/A)."""
    verdicts = {item["policy"]["verdict"] for item in _reports(report_or_list)}
    return 2 if "error" in verdicts else 1 if "fail" in verdicts else 0


def to_sarif(report_or_list: dict | list[dict]) -> dict:
    """Project admitted reports to separate SARIF runs, with fixed safe messages."""
    runs = []
    for report in _reports(report_or_list):
        tool, invocation = report["tool"], report["invocation"]
        identifiers = sorted({row["rule_id"] for row in report["findings"]})
        indexes = {rule: index for index, rule in enumerate(identifiers)}
        results = []
        for row in report["findings"]:
            item = {
                "ruleId": row["rule_id"], "ruleIndex": indexes[row["rule_id"]],
                "level": row["severity"],
                "message": {"text": f"{tool['name']} reported {row['rule_id']} ({row['count']} occurrences)."},
                "partialFingerprints": {"security-stack/v1": row["fingerprint"]},
                "properties": {"occurrences": row["count"]},
            }
            if report["schema_version"] == 2:
                item["properties"]["reviewed_not_applicable_count"] = row["reviewed_not_applicable_count"]
            if "path" in row:
                location = {"artifactLocation": {"uri": quote(row["path"], safe="/._-")}}
                if "line" in row:
                    location["region"] = {"startLine": row["line"]}
                item["locations"] = [{"physicalLocation": location}]
            results.append(item)
        execution = {"executionSuccessful": invocation["status"] == "completed"}
        if invocation["exit_code"] is not None:
            execution["exitCode"] = invocation["exit_code"]
        if invocation["status"] != "completed":
            execution["toolExecutionNotifications"] = [{
                "level": "error" if invocation["status"] == "error" else "note",
                "message": {"text": "Scanner execution or coverage was incomplete." if invocation["status"] == "error"
                            else "No applicable source files were selected; the scanner was not run."},
            }]
        runs.append({
            "tool": {"driver": {"name": tool["name"], "version": tool["version"],
                                 "rules": [{"id": rule} for rule in identifiers]}},
            "automationDetails": {"id": f"security-stack/{tool['name']}"},
            "invocations": [execution], "results": results,
            "properties": {key: report[key] for key in ("source", "coverage", "policy", "reviewed_count")}
                          | {"tool_sha256": tool["sha256"], "rules_sha256": tool["rules_sha256"]}
                          | ({"admission": report["admission"]} if report["schema_version"] == 2 else {}),
        })
    return {
        "$schema": "https://docs.oasis-open.org/sarif/sarif/v2.1.0/os/schemas/sarif-schema-2.1.0.json",
        "version": "2.1.0", "runs": runs,
    }


def privacy_report(
    tool: dict, source: dict, summary: dict, *, coverage: dict | None = None,
    exit_code: int | None = 0, mode: str = "blocking",
) -> dict:
    """Convert trusted privacy summaries to aggregates; raw rows are not copied.

    Gitleaks needs caller-qualified coverage because its current wrapper has no
    file-count receipt. Presidio supplies its existing tracked-text counters.
    Existing advisory PII remains advisory; incomplete coverage remains an error.
    """
    _require(type(summary) is dict and type(tool) is dict and isinstance(tool.get("name"), str)
             and tool["name"] in {"gitleaks", "presidio"} and mode == "blocking")
    name = tool["name"]
    _require(summary.get("scanner" if name == "gitleaks" else "engine") == name)
    if summary.get("status") == "error":
        return build_report(
            tool, source, coverage or {"selected": 0, "scanned": 0, "skipped": 0}, [],
            status="error", error_code="execution_failed", exit_code=exit_code, mode=mode,
        )
    if name == "gitleaks":
        _require(coverage is not None, "incomplete_coverage")
        _require(isinstance(summary.get("status"), str) and summary["status"] in {"clean", "findings", "reviewed_nonsecret"})
        total = _count(summary.get("finding_count"))
        counts = summary.get("counts_by_rule")
        _require(type(counts) is dict and len(counts) <= MAX_FINDINGS)
        findings = [{"rule_id": rule, "severity": "error", "count": _count(count, minimum=1)}
                    for rule, count in counts.items()]
        _require(sum(row["count"] for row in findings) == total)
        reviewed = _count(summary.get("reviewed_nonsecret_count", 0))
        if "detected_finding_count" in summary:
            _require(_count(summary["detected_finding_count"]) == total + reviewed)
        _require(summary["status"] == ("findings" if total else "reviewed_nonsecret" if reviewed else "clean"))
    else:
        _require(isinstance(summary.get("status"), str) and summary["status"] in {
            "blocking_findings", "incomplete", "advisory_findings",
            "reviewed_nonidentifiers", "no_supported_identifiers_detected",
        })
        observed = {"selected": summary.get("files_selected"), "scanned": summary.get("files_scanned"),
                    "skipped": summary.get("skipped_count")}
        _require(coverage is None or coverage == observed)
        coverage = observed
        findings = []
        for field, level in (("blocking_findings", "error"), ("advisory_findings", "warning")):
            count = _count(summary.get(field))
            if count:
                findings.append({"rule_id": f"supported-pii.{field}", "severity": level, "count": count})
        reviewed = _count(summary.get("reviewed_nonidentifier_count", 0))
        selected, scanned, skipped = (_count(observed[key]) for key in ("selected", "scanned", "skipped"))
        expected_status = (
            "blocking_findings" if summary["blocking_findings"] else "incomplete" if skipped
            else "advisory_findings" if summary["advisory_findings"]
            else "reviewed_nonidentifiers" if reviewed else "no_supported_identifiers_detected"
        )
        _require(summary["status"] == expected_status)
        if "coverage_complete" in summary:
            _require(type(summary["coverage_complete"]) is bool
                     and summary["coverage_complete"] == (not skipped and selected == scanned))
    return build_report(tool, source, coverage, findings, exit_code=exit_code, mode=mode,
                        threshold="error", reviewed_count=reviewed, public_paths=False)


def _parent_fd(path: Path) -> tuple[int, str]:
    _require(os.name == "posix" and hasattr(os, "O_NOFOLLOW"), "unsupported_platform")
    _require(".." not in path.parts and path.name not in {"", ".", ".."}
             and all(ord(char) >= 32 and ord(char) != 127
                     and not 0xD800 <= ord(char) <= 0xDFFF for char in str(path)), "invalid_path")
    path = path.absolute()
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor, path.name
    except OSError:
        os.close(descriptor)
        raise


def load_json(path: Path | str) -> object:
    """Read bounded UTF-8 JSON without aliases, duplicate keys or nonfinite values."""
    descriptor = parent = None
    try:
        parent, name = _parent_fd(Path(path))
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        info = os.fstat(descriptor)
        _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_BYTES, "invalid_input")
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            raw = handle.read(MAX_BYTES + 1)
        _require(len(raw) <= MAX_BYTES, "invalid_input")

        def pairs(items):
            result = {}
            for key, value in items:
                _require(key not in result, "invalid_input")
                result[key] = value
            return result

        def nonfinite(_value):
            raise ReportError("invalid_input")

        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)
    except (OSError, UnicodeError, ValueError, RecursionError) as error:
        raise ReportError("invalid_input") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if parent is not None:
            os.close(parent)


def write_json(value: object, path: Path | str, *, source_root: Path | str | None = None) -> None:
    """Write one new mode-0600 report outside source; never replace a source/report."""
    data = (_canonical(value) + "\n").encode("utf-8")
    target = Path(path).absolute()
    try:
        source = Path(source_root or Path.cwd()).resolve(strict=True)
    except (OSError, ValueError, TypeError) as error:
        raise ReportError("invalid_output") from error
    _require(source.is_dir(), "invalid_output")
    roots = (ROOT, source)
    _require(not any(target.is_relative_to(root) for root in roots), "output_inside_source")
    parent = descriptor = None
    try:
        parent, name = _parent_fd(target)
        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        with os.fdopen(descriptor, "wb", closefd=False) as handle:
            handle.write(data)
    except OSError as error:
        raise ReportError("invalid_output") from error
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if parent is not None:
            os.close(parent)


def main(argv: list[str] | None = None) -> int:
    class SafeParser(argparse.ArgumentParser):
        def error(self, _message):
            raise ReportError("invalid_arguments")

    parser = SafeParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "gate", "completed", "sarif"))
    parser.add_argument("reports", nargs="+", type=Path,
                        help="JSON files containing one report or a flat report array")
    parser.add_argument("--output", type=Path, help="New SARIF file outside the source checkout")
    try:
        args = parser.parse_args(argv)
        _require(args.action == "sarif" or args.output is None, "invalid_arguments")
        _require(len(args.reports) <= len(TOOLS), "invalid_arguments")
        values = []
        for path in args.reports:
            # Validate each file before flattening once; nested arrays are invalid.
            values.extend(_reports(load_json(path)))
        values = _reports(values)
        if args.action == "completed":
            complete = all(item["invocation"]["status"] == "completed" for item in values)
            print(_canonical({"status": "valid", "reports": len(values), "completed": complete}))
            return 0 if complete else 1
        if args.action == "sarif":
            result = to_sarif(values)
            if args.output:
                write_json(result, args.output)
            else:
                print(_canonical(result))
            return 0
        code = gate_exit_code(values) if args.action == "gate" else 0
        verdict = "error" if code == 2 else "fail" if code == 1 else (
            "not_applicable" if all(item["policy"]["verdict"] == "not_applicable" for item in values) else "pass"
        )
        print(_canonical({"status": "valid", "reports": len(values), "policy_verdict": verdict if args.action == "gate" else "not_evaluated"}))
        return code
    except (ReportError, OSError, TypeError, KeyError, RecursionError):
        print('{"status":"error","error_code":"security_report_invalid"}')
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
