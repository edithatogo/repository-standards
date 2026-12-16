#!/usr/bin/env python3
"""Value-free native security observations and held F03 remediation handoffs.

Only GET requests are issued. Native closure, receiving acceptance and external
incident response are different evidence; this module cannot dismiss an alert,
dispatch an agent, remove a security hold or grant a writer permission.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from issue_lifecycle import digest, hexadecimal, load_json, positive, text, utc
from merge_conflict_controller import ControllerError, require_repo, require_sha
from merge_conflict_github import API, TransportError
from work_packages import resolve_context


KINDS = ("dependabot", "code-scanning", "secret-scanning")
STATES = {
    "dependabot": {"open", "fixed", "dismissed", "auto_dismissed"},
    "code-scanning": {"open", "fixed", "dismissed"},
    "secret-scanning": {"open", "resolved"},
}
AUTHORITY = {"execution_authorized": False, "write_authorized": False, "close_authorized": False}
HOLDS = ["security", "existing_runtime_and_writer_admission"]
MAX_ALERTS = 1000
REASONS = {
    "invalid_request", "invalid_repository", "invalid_revision", "invalid_alert", "wrong_alert",
    "invalid_source", "stale_source", "incomplete_page", "invalid_link", "pagination_cycle",
    "inventory_limit", "duplicate_alert", "unstable_inventory", "provider_unavailable", "credential_unavailable",
    "invalid_scope", "invalid_handoff", "alert_changed", "alert_not_open", "source_not_descendant",
    "native_closure_not_observed", "reviewed_disposition_required", "classification_unknown",
    "credential_still_active", "current_analysis_required", "analysis_not_qualified",
    "receiving_evidence_required", "credential_revocation_or_rotation_evidence_required",
    "malware_exposure_assessment_evidence_required", "unverified_evidence", "readback_changed",
}


class AlertError(ValueError):
    """Fixed diagnostics only; provider text must not enter outputs."""


def require(condition, reason):
    if not condition:
        raise AlertError(reason)


def reason(error):
    if isinstance(error, TransportError) and type(error.status) is int and error.status in {
        401, 403, 404, 422, 429, 502, 503, 504,
    }:
        # HTTP status is safe evidence; response bodies and exception text are not.
        # A 403 can also mean rate limiting, and a 404 can hide unavailable access.
        return "provider_http_" + str(error.status)
    value = str(error) if isinstance(error, (AlertError, ControllerError)) else "provider_unavailable"
    return value if value in REASONS else "provider_unavailable"


def _context(get, repository):
    require_repo(repository)
    root = "/repos/" + repository
    repo = get(root)
    require(type(repo) is dict and positive(repo.get("id"))
            and type(repo.get("full_name")) is str
            and repo["full_name"].casefold() == repository.casefold()
            and repo.get("archived") is False and repo.get("disabled") is False,
            "invalid_repository")
    branch = repo.get("default_branch")
    require(text(branch, 255, empty=False) and re.fullmatch(r"[A-Za-z0-9_./-]+", branch)
            and not any(part in ("", ".", "..") for part in branch.split("/")), "invalid_source")
    ref = get(root + "/git/ref/heads/" + quote(branch, safe="/"))
    require(type(ref) is dict and ref.get("ref") == "refs/heads/" + branch
            and type(ref.get("object")) is dict and ref["object"].get("type") == "commit"
            and hexadecimal(ref["object"].get("sha"), 40), "invalid_source")
    return {"repository_id": repo["id"], "source_sha": ref["object"]["sha"], "branch": branch}


def _choice(value, choices, default="unknown"):
    return value if type(value) is str and value in choices else default


def _timestamp(value, *, required=False):
    require((value is None and not required) or utc(value), "invalid_alert")
    return value


def _tool(value):
    require(type(value) is dict and text(value.get("name"), 200, empty=False)
            and (value.get("guid") is None or text(value["guid"], 200)), "invalid_alert")
    return digest({"name": value["name"], "guid": value.get("guid")})


def _record(raw, repository, repository_id, kind, *, classification=None):
    require(type(raw) is dict and positive(raw.get("number")), "invalid_alert")
    number = raw["number"]
    require(raw.get("url") == f"https://api.github.com/repos/{repository}/{kind}/alerts/{number}",
            "wrong_alert")
    require(type(raw.get("state")) is str and raw["state"] in STATES[kind], "invalid_alert")
    created = _timestamp(raw.get("created_at"), required=True)
    result = {"kind": kind, "number": number, "state": raw["state"],
              "created_at": created, "updated_at": _timestamp(raw.get("updated_at")),
              "classification": "not_applicable", "severity": "unknown", "resolution": "none"}
    identity = {"repository_id": repository_id, "kind": kind, "number": number, "created_at": created}
    if kind == "dependabot":
        advisory = raw.get("security_advisory")
        require(type(advisory) is dict and type(advisory.get("ghsa_id")) is str
                and re.fullmatch(r"GHSA-[A-Za-z0-9]{4}-[A-Za-z0-9]{4}-[A-Za-z0-9]{4}",
                                 advisory["ghsa_id"]), "invalid_alert")
        identity["advisory_sha256"] = result["advisory_sha256"] = digest(advisory["ghsa_id"])
        result["severity"] = _choice(advisory.get("severity"), {"critical", "high", "medium", "low"})
        result["classification"] = _choice(classification or advisory.get("classification")
                                             or raw.get("classification"), {"malware", "general"})
        result["resolution"] = _choice(raw.get("dismissed_reason"),
            {"fix_started", "inaccurate", "not_used", "tolerable_risk"}, "none")
    elif kind == "code-scanning":
        rule, instance = raw.get("rule"), raw.get("most_recent_instance")
        require(type(rule) is dict and text(rule.get("id"), 500, empty=False)
                and type(instance) is dict, "invalid_alert")
        identity["rule_sha256"] = result["rule_sha256"] = digest(rule["id"])
        identity["tool_sha256"] = result["tool_sha256"] = _tool(raw.get("tool"))
        result["severity"] = _choice(rule.get("security_severity_level") or rule.get("severity"),
                                     {"critical", "high", "medium", "low", "error", "warning", "note"})
        result["analysis_sha"] = instance.get("commit_sha") if hexadecimal(instance.get("commit_sha"), 40) else None
        for field in ("ref", "category", "environment"):
            value = instance.get(field)
            require(value is None or text(value, 4096), "invalid_alert")
            result[f"analysis_{field}_sha256"] = digest(value)
        require(instance.get("analysis_key") is None or text(instance["analysis_key"], 4096), "invalid_alert")
        result["analysis_key_sha256"] = digest(instance.get("analysis_key"))
        result["instance_state"] = _choice(instance.get("state"), {"open", "fixed"})
        result["resolution"] = _choice(raw.get("dismissed_reason"),
                                       {"false positive", "won't fix", "used in tests"}, "none")
    else:
        result["resolution"] = _choice(raw.get("resolution"),
            {"false_positive", "wont_fix", "revoked", "pattern_edited", "pattern_deleted", "used_in_tests"}, "none")
        result["validity"] = _choice(raw.get("validity"), {"active", "inactive", "unknown"})
    closed = "resolved_at" if kind == "secret-scanning" else (
        "fixed_at" if result["state"] == "fixed" else "dismissed_at")
    result["closed_at"] = _timestamp(raw.get(closed))
    result["identity_sha256"] = digest(identity)
    # Hash only the allowlisted projection, never a secret, snippet, location or raw response.
    result["record_sha256"] = digest(result)
    return result


def _next(link, initial):
    require(type(link) is str and len(link) <= 16384 and not any(ord(c) < 32 for c in link), "invalid_link")
    if not link:
        return None
    following = []
    for part in link.split(","):
        match = re.fullmatch(r'\s*<([^<>]+)>;\s*rel="(next|prev|first|last)"\s*', part)
        require(match is not None, "invalid_link")
        if match[2] == "next":
            following.append(match[1])
    require(len(following) <= 1, "invalid_link")
    if not following:
        return None
    target, original = urlsplit(following[0]), urlsplit(initial)
    require(target.scheme == "https" and target.netloc == "api.github.com"
            and target.path == original.path and not target.fragment, "invalid_link")
    query = parse_qsl(target.query, keep_blank_values=True, strict_parsing=True)
    require(len(dict(query)) == len(query), "invalid_link")
    values, fixed = dict(query), dict(parse_qsl(original.query))
    navigation = set(values) - set(fixed)
    require(navigation in ({"after"}, {"page"})
            and all(values.get(key) == value for key, value in fixed.items()), "invalid_link")
    key = next(iter(navigation))
    require(text(values[key], 2048, empty=False) and not any(ord(c) < 32 for c in values[key]), "invalid_link")
    if key == "page":
        require(re.fullmatch(r"[1-9][0-9]{0,5}", values[key]) and int(values[key]) > 1, "invalid_link")
    return target.path + "?" + urlencode(sorted(values.items()))


def _inventory(get_page, repository, context, kind, limit):
    query = [("per_page", "100"), ("sort", "created"), ("direction", "asc")]
    if kind == "secret-scanning":
        query.append(("hide_secret", "true"))
    if kind == "code-scanning":
        query.append(("ref", "refs/heads/" + context["branch"]))
    initial = f"/repos/{repository}/{kind}/alerts?" + urlencode(query)
    path, seen, rows = initial, set(), {}
    for _ in range(limit // 100 + 2):
        require(path not in seen, "pagination_cycle")
        seen.add(path)
        response = get_page(path)
        require(type(response) is tuple and len(response) == 2, "incomplete_page")
        batch, link = response
        require(type(batch) is list and len(batch) <= 100, "incomplete_page")
        for raw in batch:
            row = _record(raw, repository, context["repository_id"], kind)
            require(row["number"] not in rows, "duplicate_alert")
            rows[row["number"]] = row
            require(len(rows) <= limit, "inventory_limit")
        path = _next(link, initial)
        if path is None:
            return [rows[number] for number in sorted(rows)]
        require(batch and len(rows) < limit, "inventory_limit")
    raise AlertError("inventory_limit")


def observe_alerts(get, get_page, repository, *, kinds=KINDS, limit=MAX_ALERTS):
    """Read every bounded page twice. Unknown access never becomes zero alerts."""
    require_repo(repository)
    require(type(limit) is int and 1 <= limit <= MAX_ALERTS and type(kinds) in (list, tuple)
            and 1 <= len(kinds) <= len(KINDS) and len(set(kinds)) == len(kinds)
            and all(kind in KINDS for kind in kinds), "invalid_request")
    report = {"schema_version": 1, "complete": False, "repository_id": None, "source_sha": None,
              "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "scope": "selected_repository_provider_alerts", "categories": {}, **AUTHORITY}
    try:
        context = _context(get, repository)
        report.update(repository_id=context["repository_id"], source_sha=context["source_sha"])
        for kind in kinds:
            result = {"complete": False, "status": "unknown", "observed_count": 0,
                      "open_count": None, "records": [],
                      "scope": "provider_default_secret_patterns" if kind == "secret-scanning" else "all_states_default_branch"}
            try:
                first = _inventory(get_page, repository, context, kind, limit)
                result.update(records=first, observed_count=len(first))
                require(first == _inventory(get_page, repository, context, kind, limit), "unstable_inventory")
                result.update(complete=True, status="complete", open_count=sum(row["state"] == "open" for row in first),
                              inventory_sha256=digest(first))
                if kind == "dependabot":
                    result["classification_counts"] = {name: sum(row["classification"] == name for row in first)
                                                       for name in ("general", "malware", "unknown")}
            except Exception as error:  # noqa: BLE001 - never relay private provider diagnostics
                result.update(reason=reason(error), status="incomplete" if result["records"] else "unknown")
            report["categories"][kind] = result
        require(context == _context(get, repository), "stale_source")
        report["complete"] = all(row["complete"] for row in report["categories"].values())
    except Exception as error:  # noqa: BLE001 - source/provider failures are fixed diagnostics
        report["reason"] = reason(error)
        for row in report["categories"].values():
            row.update(complete=False, status="unknown", open_count=None)
    report["observation_sha256"] = digest({key: value for key, value in report.items() if key != "observed_at"})
    return report


def aggregate(report):
    """The hosted observer publishes counts/identities only, never individual records."""
    return {**report, "categories": {kind: {key: value for key, value in row.items() if key != "records"}
                                     for kind, row in report["categories"].items()}}


def _selected(get, repository, context, kind, number):
    require(kind in KINDS and positive(number), "invalid_request")
    path = f"/repos/{repository}/{kind}/alerts/{number}"
    if kind == "secret-scanning":
        path += "?hide_secret=true"
    rows = []
    for _ in range(2):
        raw = get(path)
        record = _record(raw, repository, context["repository_id"], kind)
        require(record["number"] == number, "wrong_alert")
        if kind == "dependabot" and record["classification"] == "unknown":
            # The native advisory type is evidence; words in a summary are not.
            ghsa = raw["security_advisory"]["ghsa_id"]
            try:
                advisory = get("/advisories/" + ghsa)
                if type(advisory) is dict and advisory.get("ghsa_id") == ghsa:
                    classification = {"malware": "malware", "reviewed": "general", "unreviewed": "general"}.get(advisory.get("type"))
                    record = _record(raw, repository, context["repository_id"], kind, classification=classification)
            except Exception:  # noqa: BLE001 - unavailable classification is explicitly unknown
                pass
        rows.append(record)
    require(rows[0] == rows[1], "alert_changed")
    return rows[1]


def prepare_handoff(get, repository, kind, number, *, source_sha, root, manifest, dag, package_id):
    """Bind an existing package; its coordinator still owns admission and execution."""
    require_sha(source_sha)
    context = _context(get, repository)
    require(context["source_sha"] == source_sha, "stale_source")
    record = _selected(get, repository, context, kind, number)
    require(record["state"] == "open", "alert_not_open")
    try:
        scope = resolve_context(manifest, dag, Path(root), package_id)
    except (ValueError, OSError):
        raise AlertError("invalid_scope") from None
    require(scope["repository"].casefold() == repository.casefold()
            and scope["package"]["status"] in {"active", "review", "held"}, "invalid_scope")
    require(record == _selected(get, repository, context, kind, number)
            and context == _context(get, repository), "alert_changed")
    result = {"schema_version": 1, "repository_id": context["repository_id"],
        "repository_sha256": digest(repository.casefold()), "kind": kind, "number": number,
        "identity_sha256": record["identity_sha256"], "alert_sha256": record["record_sha256"],
        "classification": record["classification"], "source_sha": source_sha,
        "scope_sha256": digest(scope), "package_id": package_id,
        "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "retained_holds": list(HOLDS), **AUTHORITY}
    return {**result, "handoff_sha256": digest(result)}


def _handoff(value, expected):
    fields = {"schema_version", "repository_id", "repository_sha256", "kind", "number",
              "identity_sha256", "alert_sha256", "classification", "source_sha", "scope_sha256",
              "package_id", "observed_at", "retained_holds", "handoff_sha256", *AUTHORITY}
    require(type(value) is dict and set(value) == fields
            and type(value["schema_version"]) is int and value["schema_version"] == 1
            and positive(value["repository_id"]) and positive(value["number"]) and value["kind"] in KINDS
            and value["classification"] in {"general", "malware", "unknown", "not_applicable"}
            and value["retained_holds"] == HOLDS and all(value[key] is False for key in AUTHORITY)
            and utc(value["observed_at"]) and text(value["package_id"], 100, empty=False)
            and hexadecimal(value["source_sha"], 40)
            and all(hexadecimal(value[key]) for key in fields if key.endswith("sha256"))
            and hexadecimal(expected) and expected == value["handoff_sha256"]
            and digest({key: item for key, item in value.items() if key != "handoff_sha256"}) == expected,
            "invalid_handoff")


def _analysis(get, repository, context, record, analysis_id):
    require(positive(analysis_id), "current_analysis_required")
    item = get(f"/repos/{repository}/code-scanning/analyses/{analysis_id}")
    require(type(item) is dict and item.get("id") == analysis_id
            and item.get("commit_sha") == context["source_sha"]
            and item.get("ref") == "refs/heads/" + context["branch"]
            and item.get("error") == "" and item.get("warning", "") == ""
            and positive(item.get("rules_count"))
            and type(item.get("results_count")) is int and item["results_count"] >= 0
            and _tool(item.get("tool")) == record["tool_sha256"]
            and text(item.get("analysis_key"), 4096, empty=False)
            and digest(item["analysis_key"]) == record["analysis_key_sha256"]
            and digest(item.get("category")) == record["analysis_category_sha256"]
            and digest(item.get("environment")) == record["analysis_environment_sha256"],
            "analysis_not_qualified")
    return digest({"id": analysis_id, "source_sha": context["source_sha"], "tool_sha256": record["tool_sha256"],
                   "category_sha256": digest(item.get("category")),
                   "environment_sha256": digest(item.get("environment")),
                   "analysis_key_sha256": digest(item["analysis_key"]),
                   "rules_count": item["rules_count"], "results_count": item["results_count"]})


def verify_completion(get, repository, handoff, *, source_sha, expected_handoff_sha256,
                      analysis_id=None, verify_evidence=None):
    """Read native closure and require independently verified, exactly bound evidence.

    verify_evidence is a trusted existing receiving/service verifier, not a
    worker response or a JSON file of claimed booleans. No such verifier is
    automatically admitted by the CLI. Receipt digests identify its private
    evidence; a digest alone does not prove an incident response.
    """
    result = {"schema_version": 1, "outcome": "held", "native_closure_observed": False,
              "completion_verified": False, **AUTHORITY}
    try:
        _handoff(handoff, expected_handoff_sha256)
        require_sha(source_sha)
        context = _context(get, repository)
        require(handoff["repository_id"] == context["repository_id"]
                and handoff["repository_sha256"] == digest(repository.casefold()), "invalid_handoff")
        require(context["source_sha"] == source_sha, "stale_source")
        if source_sha != handoff["source_sha"]:
            previous = handoff["source_sha"]
            comparison = get(f"/repos/{repository}/compare/{previous}...{source_sha}")
            require(type(comparison) is dict and comparison.get("status") == "ahead"
                    and comparison.get("base_commit", {}).get("sha") == previous
                    and comparison.get("merge_base_commit", {}).get("sha") == previous, "source_not_descendant")
        kind, number = handoff["kind"], handoff["number"]
        record = _selected(get, repository, context, kind, number)
        require(record["identity_sha256"] == handoff["identity_sha256"], "wrong_alert")
        require(record["state"] != "open" and record["closed_at"] is not None, "native_closure_not_observed")
        result["native_closure_observed"] = True
        if kind == "secret-scanning":
            require(record["state"] == "resolved" and record["resolution"] == "revoked", "reviewed_disposition_required")
            require(record["validity"] != "active", "credential_still_active")
        else:
            require(record["state"] == "fixed", "reviewed_disposition_required")
        if kind == "dependabot":
            require(record["classification"] in {"general", "malware"}, "classification_unknown")
        if kind == "code-scanning":
            require(record["instance_state"] == "fixed"
                    and record["analysis_ref_sha256"] == digest("refs/heads/" + context["branch"]),
                    "analysis_not_qualified")
            result["analysis_sha256"] = _analysis(get, repository, context, record, analysis_id)
        binding = {"repository_id": context["repository_id"], "kind": kind, "number": number,
                   "source_sha": source_sha, "handoff_sha256": expected_handoff_sha256,
                   "alert_sha256": record["record_sha256"], "scope_sha256": handoff["scope_sha256"],
                   "package_id": handoff["package_id"]}
        if kind == "code-scanning":
            binding["analysis_sha256"] = result["analysis_sha256"]
        stages = ["receiving"]
        if kind == "secret-scanning":
            stages.append("credential_revocation_or_rotation")
        if "malware" in (handoff["classification"], record["classification"]):
            stages.append("malware_exposure_assessment")
        receipts = {}
        for stage in stages:
            require(callable(verify_evidence), stage + "_evidence_required")
            proof = verify_evidence(dict(binding), stage)
            require(proof is not None, stage + "_evidence_required")
            require(type(proof) is dict and set(proof) == set(binding) | {"stage", "verified", "receipt_sha256"}
                    and all(type(proof.get(key)) is type(value) and proof[key] == value for key, value in binding.items())
                    and proof["stage"] == stage and proof["verified"] is True
                    and hexadecimal(proof["receipt_sha256"]), "unverified_evidence")
            receipts[stage] = proof["receipt_sha256"]
        require(record == _selected(get, repository, context, kind, number)
                and context == _context(get, repository), "readback_changed")
        if kind == "code-scanning":
            require(result["analysis_sha256"] == _analysis(get, repository, context, record, analysis_id), "readback_changed")
        result.update(binding, outcome="verified", completion_verified=True, evidence=receipts)
    except Exception as error:  # noqa: BLE001 - no provider body or incident detail may escape
        result["reason"] = reason(error)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("observe", "prepare-handoff", "verify-closure"))
    parser.add_argument("--repository", required=True)
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--limit", type=int, default=MAX_ALERTS)
    parser.add_argument("--include-records", action="store_true")
    parser.add_argument("--number", type=int)
    parser.add_argument("--source-sha")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--dag", type=Path)
    parser.add_argument("--package")
    parser.add_argument("--handoff", type=Path)
    parser.add_argument("--expected-handoff-sha256")
    parser.add_argument("--analysis-id", type=int)
    args = parser.parse_args(argv)
    try:
        api = API(os.environ.get("GH_TOKEN", ""))
        def get(path):
            return api.request("GET", path)
        if args.action == "observe":
            report = observe_alerts(get, lambda path: api.request("GET", path, include_link=True),
                args.repository, kinds=(args.kind,) if args.kind else KINDS, limit=args.limit)
            output = report if args.include_records else aggregate(report)
            code = 0 if report["complete"] else 2
        elif args.action == "prepare-handoff":
            require(args.manifest is not None and args.dag is not None, "invalid_scope")
            output = prepare_handoff(get, args.repository, args.kind, args.number,
                source_sha=args.source_sha, root=args.root, manifest=load_json(args.manifest),
                dag=load_json(args.dag), package_id=args.package)
            code = 0
        else:
            require(args.handoff is not None, "invalid_handoff")
            output = verify_completion(get, args.repository, load_json(args.handoff),
                source_sha=args.source_sha, expected_handoff_sha256=args.expected_handoff_sha256,
                analysis_id=args.analysis_id)
            code = 0 if output["completion_verified"] else 2
    except Exception as error:  # noqa: BLE001 - CLI errors never expose provider or local file content
        output, code = {"schema_version": 1, "outcome": "held", "reason": reason(error), **AUTHORITY}, 2
    print(json.dumps(output, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
