#!/usr/bin/env python3
"""Measure repository-estate conformance and reconcile a bounded central issue."""

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
from urllib.parse import quote
from urllib.request import urlopen
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Lock, local
from typing import Any

try:
    import _github_api as _gh
    import audit_community_bootstrap as _bootstrap
except ImportError:  # pragma: no cover - package import fallback
    from scripts import _github_api as _gh
    from scripts import audit_community_bootstrap as _bootstrap


API = _gh.DEFAULT_API_BASE
START = "<!-- estate-conformance:start -->"
END = "<!-- estate-conformance:end -->"
FULL_SHA = re.compile(r"@[0-9a-f]{40}$", re.I)
SCHEDULE = re.compile(r"(?m)^\s*schedule\s*:")
WORKFLOW_PATH = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$", re.I)
REUSABLE_REF = re.compile(
    r"(?P<repository>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/"
    r"(?P<path>\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml)@(?P<ref>[0-9a-f]{40})"
)
WORKFLOW_CONTROLS = ("explicit_permissions", "concurrency_cancellation", "job_timeouts")
MAX_REUSABLE_WORKFLOWS = 64
MAX_WORKFLOW_NESTING = 10
MAX_WORKFLOW_JOB_VISITS = 4096
TREE_MODES = {
    "blob": {"100644", "100755", "120000"},
    "tree": {"040000"},
    "commit": {"160000"},
}


class _ImmediateHTTPError(Exception):
    def __init__(self, error: urllib.error.HTTPError) -> None:
        self.error = error


class GitHub:
    """GitHub REST and GraphQL client backed by ``_github_api``."""

    def __init__(self, token: str, *, api_base: str = API, opener: Any = None, sleep: Any = None) -> None:
        self._custom_opener, self._custom_sleep = opener, sleep
        self._tls = local()
        self._action_resolution: dict[str, bool] = {}
        self._action_resolution_lock = Lock()
        self._workflow_sources: dict[str, Future] = {}
        self._workflow_sources_lock = Lock()
        self._metrics_lock = Lock()
        self.metrics = {"requests": 0, "retries": 0, "tolerated_errors": 0}
        self._api = _gh.GitHubAPIClient(
            token=token, api_base=api_base, timeout=60, max_retries=3,
            backoff_base=1.0, user_agent="estate-conformance-audit",
            opener=self._open, sleep=self._sleep,
        )
        self.headers = self._api.headers()

    def _open(self, request: Any, timeout: float = 60) -> Any:
        with self._metrics_lock:
            self.metrics["requests"] += 1
        self._tls.last_error = None
        self._tls.last_has_retry_after = False
        try:
            return (self._custom_opener or urlopen)(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            if error.code in getattr(self._tls, "stop_statuses", ()):
                raise _ImmediateHTTPError(error) from None
            self._tls.last_error = error
            headers = getattr(error, "headers", None)
            raw_ra = headers.get("Retry-After") if hasattr(headers, "get") else None
            self._tls.last_has_retry_after = _gh.parse_retry_after(raw_ra) is not None
            raise
        except (TimeoutError, urllib.error.URLError) as error:
            self._tls.last_error = error
            raise

    def _sleep(self, seconds: float) -> None:
        if not getattr(self._tls, "last_has_retry_after", False):
            with self._metrics_lock:
                self.metrics["retries"] += 1
        (self._custom_sleep or time.sleep)(seconds)

    def _reraise_or_fallback(self, fallback: Exception | None = None) -> None:
        last_error = getattr(self._tls, "last_error", None)
        self._tls.last_error = None
        if last_error is not None:
            raise last_error from None
        if fallback is not None:
            raise fallback from None

    def request(
        self, method: str, path: str, payload: dict[str, Any] | None = None, *,
        tolerated: set[int] | None = None, fail_fast: set[int] | None = None,
    ) -> Any:
        tolerated_codes = {404, 409, 422} if tolerated is None else set(tolerated)
        self._tls.stop_statuses = tolerated_codes | set(fail_fast or ())
        self._tls.last_error = None
        try:
            return self._api.request_json(method, path, payload)
        except _ImmediateHTTPError as immediate:
            if immediate.error.code in tolerated_codes:
                with self._metrics_lock:
                    self.metrics["tolerated_errors"] += 1
                return None
            raise immediate.error from None
        except _gh.GitHubAPIError:
            self._reraise_or_fallback()
            raise
        finally:
            self._tls.stop_statuses = ()

    def get(
        self, path: str, *, tolerated: set[int] | None = None,
        fail_fast: set[int] | None = None,
    ) -> Any:
        return self.request("GET", path, tolerated=tolerated, fail_fast=fail_fast)

    def tree(self, repository: str, branch: str) -> list[dict[str, Any]]:
        result = self.get(f"/repos/{repository}/git/trees/{quote(branch, safe='')}?recursive=1")
        # A partial inventory cannot establish that a document repository has
        # no executable components. Preserve an unavailable audit instead.
        if (not isinstance(result, dict) or result.get("truncated") is not False
                or not isinstance(result.get("tree"), list)
                or not isinstance(result.get("sha"), str)
                or not re.fullmatch(r"[0-9a-f]{40}", result["sha"])):
            raise RuntimeError("GitHub tree response unavailable")
        seen: set[str] = set()
        for item in result["tree"]:
            if not isinstance(item, dict):
                raise RuntimeError("GitHub tree response unavailable")
            path, kind, mode = item.get("path"), item.get("type"), item.get("mode")
            if (not isinstance(path, str) or not path or "\\" in path
                    or any(part in {"", ".", ".."} for part in path.split("/"))
                    or any(ord(char) < 32 or ord(char) == 127 for char in path)
                    or path in seen or not isinstance(kind, str)
                    or not isinstance(mode, str) or mode not in TREE_MODES.get(kind, ())
                    or not isinstance(item.get("sha"), str)
                    or not re.fullmatch(r"[0-9a-f]{40}", item["sha"])):
                raise RuntimeError("GitHub tree response unavailable")
            seen.add(path)
        return result["tree"]

    def text(self, repository: str, path: str, branch: str) -> str:
        result = self.get(f"/repos/{repository}/contents/{quote(path, safe='/')}?ref={quote(branch, safe='')}")
        if not result or result.get("encoding") != "base64":
            return ""
        return base64.b64decode(result["content"]).decode("utf-8", errors="replace")

    def graphql(self, query: str, variables: dict[str, Any] | None = None) -> Any:
        self._tls.stop_statuses = ()
        self._tls.last_error = None
        try:
            return self._api.graphql(query, variables)
        except _gh.GitHubAPIError:
            # Error messages may contain private repository names or file data.
            self._reraise_or_fallback(RuntimeError("GitHub GraphQL response unavailable"))
            raise


    def texts(self, repository: str, paths: list[str], branch: str) -> list[str]:
        if not paths:
            return []
        owner, name = repository.split("/", 1)
        results = []
        for i in range(0, len(paths), 40):
            batch = paths[i : i + 40]
            query_parts = []
            variable_definitions = ["$owner: String!", "$name: String!"]
            variables = {"owner": owner, "name": name}
            for j, path in enumerate(batch):
                variable = f"expression{j}"
                variable_definitions.append(f"${variable}: String!")
                variables[variable] = f"{branch}:{path}"
                query_parts.append(
                    f"file{j}: object(expression: ${variable}) "
                    "{ ... on Blob { text isTruncated } }"
                )
            query = f"""
            query({', '.join(variable_definitions)}) {{
              repository(owner: $owner, name: $name) {{
                {" ".join(query_parts)}
              }}
            }}
            """
            data = self.graphql(query, variables)
            repo_data = data.get("repository")
            if not isinstance(repo_data, dict):
                raise RuntimeError("GitHub GraphQL response unavailable")
            for j in range(len(batch)):
                alias = f"file{j}"
                if alias not in repo_data:
                    raise RuntimeError("GitHub GraphQL response unavailable")
                obj = repo_data[alias]
                if obj is None:
                    results.append("")
                elif (
                    not isinstance(obj, dict)
                    or not isinstance(obj.get("text"), str)
                    or obj.get("isTruncated") is not False
                ):
                    raise RuntimeError("GitHub GraphQL response unavailable")
                else:
                    results.append(obj["text"])
        return results


    def action_ref_resolves(self, ref: str) -> bool:
        """Verify an immutable marketplace action SHA exists in its source repo."""
        if not FULL_SHA.search(ref):
            return False
        action, sha = ref.rsplit("@", 1)
        parts = action.split("/")
        if len(parts) < 2:
            return False
        key = f"{parts[0]}/{parts[1]}@{sha.lower()}"
        with self._action_resolution_lock:
            cached = self._action_resolution.get(key)
        if cached is not None:
            return cached
        result = self.get(
            f"/repos/{parts[0]}/{parts[1]}/git/commits/{sha}",
            tolerated={404, 409, 422},
        )
        resolved = bool(result and result.get("sha", "").lower() == sha.lower())
        with self._action_resolution_lock:
            self._action_resolution[key] = resolved
        return resolved


    def workflow_source(self, repository: str, path: str, ref: str) -> dict[str, Any]:
        """Read a bounded immutable callee through the existing authenticated client.

        Cache both observations and unknowns for this audit invocation. Concurrent
        consumers of one pin share a read; no branch lookup, clone or execution is
        performed. The cache budget bounds estate-wide extra provider requests.
        """
        key = f"{repository}/{path}@{ref}"
        match = REUSABLE_REF.fullmatch(key)
        if not match or any(part in {".", ".."} for part in repository.split("/")) or ref == "0" * 40:
            return {"status": "unknown", "reason": "immutable_callee_required"}
        with self._workflow_sources_lock:
            pending = self._workflow_sources.get(key)
            if pending is None:
                if len(self._workflow_sources) >= MAX_REUSABLE_WORKFLOWS:
                    return {"status": "unknown", "reason": "reusable_source_budget"}
                pending = Future()
                self._workflow_sources[key] = pending
                fetch = True
            else:
                fetch = False
        if not fetch:
            return pending.result()
        result = {"status": "unknown", "reason": "source_unavailable"}
        try:
            texts = self.texts(repository, [path], ref)
            if (isinstance(texts, list) and len(texts) == 1
                    and isinstance(texts[0], str) and texts[0].strip()
                    and len(texts[0].encode("utf-8")) <= _bootstrap.MAX_BYTES):
                result = {"status": "pass", "content": texts[0]}
        except Exception:
            # Provider errors can contain private source names or response data.
            # An unavailable callee is incomplete coverage, never a positive bound.
            pass
        finally:
            pending.set_result(result)
        return result


def _workflow_result(status: str, reason: str, **details: Any) -> dict[str, Any]:
    return {"status": status, "reason": reason, **details}


def _expression(value: Any) -> bool:
    return (isinstance(value, str) and value.strip().startswith("${{")
            and value.strip().endswith("}}") and bool(value.strip()[3:-2].strip()))


def _workflow_action_references(document: dict[str, Any]) -> dict[str, Any]:
    """Inspect direct job/step uses fields, not arbitrary strings or nested inputs.

    Local actions and Docker references retain their existing separate scope.
    Invalid job/step structures cannot establish complete reference coverage;
    this is not a substitute for GitHub's complete workflow schema validation.
    """
    refs: list[str] = []
    complete = True

    def reference(value):
        nonlocal complete
        if not isinstance(value, str) or not value or re.search(r"\s", value):
            complete = False
        elif not value.startswith(("./", "docker://")):
            refs.append(value)

    jobs = document.get("jobs")
    if not isinstance(jobs, dict) or not jobs or any(not isinstance(name, str) for name in jobs):
        return _workflow_result("fail", "jobs_mapping_required", refs=refs)
    for job in jobs.values():
        if not isinstance(job, dict):
            complete = False
        elif "uses" in job:
            reference(job["uses"])
            if any(name in job for name in ("runs-on", "steps", "timeout-minutes")):
                complete = False
        elif "runs-on" not in job or not isinstance(job.get("steps"), list) or not job["steps"]:
            complete = False
        else:
            for step in job["steps"]:
                if not isinstance(step, dict):
                    complete = False
                elif "uses" in step:
                    reference(step["uses"])
                    if "run" in step:
                        complete = False
                elif not isinstance(step.get("run"), str) or not step["run"].strip():
                    complete = False
    return _workflow_result("pass" if complete else "fail",
                            "job_and_step_uses_inspected" if complete else "action_configuration_invalid",
                            refs=refs)


def workflow_configuration(
    client: GitHub, repository: str, ref: str, paths: list[str], texts: list[str],
    modes: dict[str, str | None],
) -> dict[str, Any]:
    """Inspect each workflow and runner bound, without evaluating caller code.

    Reuse the bounded community YAML parser. A same-repository local call uses
    the observed source set; nested local calls in a remote callee retain that
    callee's immutable revision. Expressions are not assumed to be positive
    bounds, and unsupported/missing evidence remains explicitly unknown.
    """
    if len(paths) != len(texts):
        raise RuntimeError("Workflow source inventory unavailable")
    documents: dict[tuple[str, str, str], dict[str, Any]] = {}
    records: dict[tuple[str, str, str], dict[str, Any]] = {}
    root_keys = [(repository, ref, path) for path in paths]
    remote_keys: list[tuple[str, str, str]] = []
    evaluated: set[tuple[str, str, str]] = set()
    call_depths: dict[tuple[str, str, str], int] = {}
    job_visits = 0

    def read_record(key, text, *, reason="source_unavailable"):
        record = {
            "repository": key[0], "ref": key[1], "path": key[2],
            "parse": _workflow_result("unknown", reason),
            "controls": {name: _workflow_result("unknown", reason) for name in WORKFLOW_CONTROLS},
            "action_references": _workflow_result("unknown", reason, refs=[]),
            "jobs": {},
        }
        records[key] = record
        if not isinstance(text, str) or not text.strip():
            return record
        try:
            if len(text.encode("utf-8")) > _bootstrap.MAX_BYTES:
                record["parse"] = _workflow_result("unknown", "workflow_size_budget")
                record["action_references"] = dict(record["parse"], refs=[])
                return record
            document = _bootstrap.yaml_value(text, allow_aliases=True)
        except (_bootstrap.EvidenceError, UnicodeError):
            record["parse"] = _workflow_result("unknown", "workflow_yaml_unvalidated")
            record["action_references"] = dict(record["parse"], refs=[])
            return record
        if not isinstance(document, dict):
            record["parse"] = _workflow_result("fail", "workflow_mapping_required")
            record["action_references"] = dict(record["parse"], refs=[])
            return record
        documents[key] = document
        record["parse"] = _workflow_result("pass", "parsed_configuration_only")
        record["action_references"] = _workflow_action_references(document)
        permissions = document.get("permissions")
        explicit = permissions in ("read-all", "write-all") if isinstance(permissions, str) else (
            isinstance(permissions, dict) and all(
                isinstance(scope, str) and bool(scope.strip()) and value in ("read", "write", "none")
                for scope, value in permissions.items()
            )
        )
        record["controls"]["explicit_permissions"] = _workflow_result(
            "pass" if explicit else "fail",
            "explicit_permission_policy" if explicit else "permissions_missing_or_invalid",
        )
        concurrency = document.get("concurrency")
        bounded = isinstance(concurrency, dict) and (
            isinstance(concurrency.get("group"), str) and bool(concurrency["group"].strip())
            and (type(concurrency.get("cancel-in-progress")) is bool
                 or _expression(concurrency.get("cancel-in-progress")))
        )
        record["controls"]["concurrency_cancellation"] = _workflow_result(
            "pass" if bounded else "fail",
            "explicit_concurrency_policy" if bounded else "concurrency_missing_or_invalid",
        )
        return record

    for key, text in zip(root_keys, texts):
        regular = modes.get(key[2]) in {"100644", "100755"}
        read_record(key, text if regular else None,
                    reason="source_unavailable" if regular else "non_regular_workflow")

    def callee(current, uses):
        if not isinstance(uses, str):
            return None, _workflow_result("unknown", "immutable_callee_required")
        if uses.startswith("./"):
            path = uses[2:]
            if not re.fullmatch(r"\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml", path):
                return None, _workflow_result("unknown", "callee_path_invalid")
            key = (current[0], current[1], path)
        else:
            match = REUSABLE_REF.fullmatch(uses)
            if not match or any(part in {".", ".."} for part in match["repository"].split("/")):
                return None, _workflow_result("unknown", "immutable_callee_required")
            key = (match["repository"], match["ref"], match["path"])
        if key not in records:
            if key[:2] == (repository, ref):
                return None, _workflow_result("unknown", "local_callee_not_observed")
            if len(remote_keys) >= MAX_REUSABLE_WORKFLOWS:
                return None, _workflow_result("unknown", "reusable_source_budget")
            remote_keys.append(key)
            source = client.workflow_source(key[0], key[2], key[1])
            if not isinstance(source, dict) or source.get("status") != "pass":
                reason = source.get("reason") if isinstance(source, dict) else None
                read_record(key, None, reason=reason if reason in {
                    "immutable_callee_required", "reusable_source_budget",
                } else "source_unavailable")
            else:
                read_record(key, source.get("content"))
        if records[key]["parse"]["status"] != "pass":
            return key, _workflow_result("unknown", records[key]["parse"]["reason"])
        triggers = documents[key].get("on")
        reusable = (triggers == "workflow_call" if isinstance(triggers, str)
                    else isinstance(triggers, (dict, list)) and "workflow_call" in triggers)
        if not reusable:
            return key, _workflow_result("fail", "callee_not_reusable")
        return key, None

    def bounds(key, trail=()):
        nonlocal job_visits
        if key in trail:
            return _workflow_result("unknown", "reusable_cycle")
        if len(trail) >= MAX_WORKFLOW_NESTING:
            return _workflow_result("unknown", "reusable_nesting_budget")
        record = records[key]
        if record["parse"]["status"] != "pass":
            return _workflow_result("unknown", record["parse"]["reason"])
        if key in evaluated:
            if len(trail) + call_depths.get(key, 1) > MAX_WORKFLOW_NESTING:
                return _workflow_result("unknown", "reusable_nesting_budget")
            return dict(record["controls"]["job_timeouts"])
        jobs = documents[key].get("jobs")
        if not isinstance(jobs, dict) or not jobs or any(not isinstance(job_id, str) for job_id in jobs):
            result = _workflow_result("fail", "jobs_mapping_required")
            record["controls"]["job_timeouts"] = result
            evaluated.add(key)
            return result
        call_depth = 1
        for job_id, job in sorted(jobs.items()):
            job_visits += 1
            item = {"kind": "unknown"}
            if job_visits > MAX_WORKFLOW_JOB_VISITS:
                result = _workflow_result("unknown", "workflow_job_budget")
            elif not isinstance(job, dict):
                result = _workflow_result("fail", "job_mapping_required")
            elif "uses" in job:
                item["kind"] = "reusable"
                if isinstance(job["uses"], str):
                    item["callee"] = job["uses"]
                if any(name in job for name in ("runs-on", "steps", "timeout-minutes")):
                    result = _workflow_result("fail", "reusable_caller_configuration_invalid")
                else:
                    target, result = callee(key, job["uses"])
                    if result is None:
                        result = bounds(target, (*trail, key))
                        if result["status"] == "pass":
                            call_depth = max(call_depth, 1 + call_depths[target])
                            result = _workflow_result("pass", "callee_jobs_bounded")
            elif "runs-on" not in job or not isinstance(job.get("steps"), list) or not job["steps"]:
                result = _workflow_result("fail", "runner_job_required")
            else:
                item["kind"] = "runner"
                value = job.get("timeout-minutes")
                if type(value) is int and value > 0:
                    result = _workflow_result("pass", "positive_integer_timeout", minutes=value)
                elif _expression(value):
                    result = _workflow_result("unknown", "timeout_expression_unresolved")
                else:
                    result = _workflow_result("fail", "timeout_missing" if "timeout-minutes" not in job
                                              else "timeout_invalid")
            item["timeout"] = result
            record["jobs"][job_id] = item
        statuses = {item["timeout"]["status"] for item in record["jobs"].values()}
        status = "fail" if "fail" in statuses else "unknown" if "unknown" in statuses else "pass"
        result = _workflow_result(status, "all_jobs_bounded" if status == "pass"
                                  else "job_bounds_incomplete" if status == "unknown" else "job_bound_missing_or_invalid")
        record["controls"]["job_timeouts"] = result
        if status == "pass":
            call_depths[key] = call_depth
        evaluated.add(key)
        return result

    for key in root_keys:
        bounds(key)
    return {
        "assurance": "parsed_configuration_not_execution_or_merge_enforcement",
        "controls": {
            name: bool(root_keys) and all(records[key]["controls"][name]["status"] == "pass" for key in root_keys)
            for name in WORKFLOW_CONTROLS
        },
        "workflows": {key[2]: records[key] for key in root_keys},
        "reusable_workflows": {f"{key[0]}/{key[2]}@{key[1]}": records[key] for key in sorted(remote_keys)},
        "limits": {"reusable_sources": MAX_REUSABLE_WORKFLOWS, "nesting": MAX_WORKFLOW_NESTING,
                   "job_visits": MAX_WORKFLOW_JOB_VISITS, "bytes_per_workflow": _bootstrap.MAX_BYTES},
    }


def inherited_profile(name: str, profiles: dict[str, Any]) -> dict[str, Any]:
    current = dict(profiles[name])
    parent = current.pop("extends", None)
    return {**(inherited_profile(parent, profiles) if parent else {}), **current}


def execution_applicability(
    tree: list[dict[str, Any]], entry: dict[str, Any], profile: dict[str, Any],
) -> dict[str, Any]:
    """Resolve existing helper checks without changing the document profile.

    The caller supplies a complete GitHub tree. Regular Python source outside
    test/fixture paths is a bounded applicability signal, not proof of runtime
    execution, measured coverage, CodeQL language coverage or provider activity.
    Explicit declarations remain useful for other languages and source layouts.
    """
    coverage = entry.get("codecov", {})
    receipt = entry.get("verification_receipt")
    if (not isinstance(coverage, dict)
            or receipt not in (None, "required", "profile_specific")):
        raise RuntimeError("Executable applicability declarations unavailable")
    warranted = coverage.get("warranted")
    executable = profile.get("executable")
    if (warranted is not None and type(warranted) is not bool
            or executable is not None and type(executable) is not bool):
        raise RuntimeError("Executable applicability declarations unavailable")
    excluded_parts = {"test", "tests", "fixture", "fixtures", "__pycache__"}
    python_sources = []
    for item in tree:
        if item.get("type") != "blob" or item.get("mode") not in {"100644", "100755"}:
            continue
        path = item["path"]
        parts = path.casefold().split("/")
        filename = parts[-1]
        if (filename.endswith(".py") and not excluded_parts.intersection(parts[:-1])
                and not filename.startswith("test_") and not filename.endswith("_test.py")
                and filename != "conftest.py"):
            python_sources.append(path)
    required = []
    if executable is True or python_sources or warranted is True:
        required.extend(["harness", "verification_receipt", "deterministic_seed"])
    elif receipt == "required":
        required.append("verification_receipt")
    return {
        "profile_executable": executable is True,
        "python_sources": sorted(python_sources),
        "python_source_scope": "regular .py blobs excluding tests, fixtures, test modules and __pycache__",
        "coverage_warranted": warranted,
        "receipt_required": receipt == "required",
        "required_controls": required,
        "assurance": "source_inventory_and_declarations_not_execution",
    }


def present(paths: set[str], patterns: tuple[str, ...]) -> bool:
    lowered = {path.casefold() for path in paths}
    for pattern in patterns:
        candidate = pattern.casefold()
        if candidate.endswith("/*"):
            prefix = candidate[:-1]
            if any(path.startswith(prefix) for path in lowered):
                return True
        elif candidate in lowered or any(path.endswith(candidate) for path in lowered):
            return True
    return False


def execution_controls(paths: set[str], workflow: str) -> dict[str, bool]:
    """Shared inventory signals; none is execution or provider evidence."""
    return {
        "harness": present(
            paths,
            (
                "makefile",
                "justfile",
                "taskfile.yml",
                "taskfile.yaml",
                "tox.ini",
                "noxfile.py",
                "scripts/verify.py",
                "scripts/verify.ps1",
                "scripts/validate.py",
                "scripts/validate.ps1",
            ),
        ),
        "verification_receipt": any(
            re.search(r"(verification|validation)[-_]receipt.*\.json$", path, re.I)
            for path in paths
        )
        or "verification-receipt" in workflow,
        "deterministic_seed": bool(
            re.search(r"\b(seed|random_seed|rng)\b", workflow, re.I)
        )
        or any("seed" in path.casefold() for path in paths),
    }


def active_exception(
    entry: dict[str, Any], control: str, *, as_of: date | None = None,
) -> bool:
    today = date.today() if as_of is None else as_of
    for exception in entry.get("exceptions", []):
        if exception.get("control") != control:
            continue
        try:
            return date.fromisoformat(exception["review_after"]) >= today
        except (KeyError, ValueError):
            return False
    return False


def exception_dates(
    entry: dict[str, Any], *, as_of: date | None = None,
) -> tuple[list[str], list[str]]:
    """Return expired and soon-to-expire exception control names."""
    today = date.today() if as_of is None else as_of
    expired: list[str] = []
    upcoming: list[str] = []
    for exception in entry.get("exceptions", []):
        control = exception.get("control", "unknown")
        try:
            review_after = date.fromisoformat(exception["review_after"])
        except (KeyError, ValueError):
            expired.append(control)
            continue
        if review_after < today:
            expired.append(control)
        elif (review_after - today).days <= 30:
            upcoming.append(control)
    return sorted(set(expired)), sorted(set(upcoming))


def protection_state(
    rulesets: Any,
    branch_protection: Any,
    *,
    rulesets_accessible: bool = True,
    branch_protection_accessible: bool = True,
) -> str:
    """Separate proven absence from a permission-denied or incomplete read."""
    if rulesets or branch_protection:
        return "present"
    if not rulesets_accessible or not branch_protection_accessible:
        return "unknown"
    return "unknown" if rulesets is None else "absent"


def observe_codeql(client: GitHub, repository: str, branch: str) -> dict[str, Any]:
    """Observe native configuration and analysis separately from SARIF uploads."""
    setup = client.get(
        f"/repos/{repository}/code-scanning/default-setup",
        tolerated={403, 404, 422},
    )
    state = setup.get("state") if isinstance(setup, dict) else None
    if not isinstance(state, str) or state not in {"configured", "not-configured"}:
        state = "unknown"
    repository_info = client.get(f"/repos/{repository}", tolerated={403, 404, 422})
    live_branch = repository_info.get("default_branch") if isinstance(repository_info, dict) else None
    full_name = repository_info.get("full_name") if isinstance(repository_info, dict) else None
    if (not isinstance(full_name, str) or full_name.casefold() != repository.casefold()
            or not isinstance(live_branch, str) or not 1 <= len(live_branch) <= 255
            or any(ord(char) < 32 or ord(char) == 127 for char in live_branch)):
        live_branch = None
    analyses = client.get(
        f"/repos/{repository}/code-scanning/analyses?tool_name=CodeQL"
        f"&ref={quote('refs/heads/' + live_branch, safe='')}&sort=created&direction=desc&per_page=1",
        tolerated={403, 404, 422},
    ) if live_branch else None
    evidence = {
        "default_setup": state,
        "default_branch": live_branch,
        "registry_branch_matches": branch == live_branch if live_branch else None,
        "configuration_observed": state == "configured",
        "latest_analysis": "unknown",
        "analysis_id": None,
        "source_sha": None,
        "created_at": None,
        "matches_default_head": None,
        "recent_within_eight_days": None,
        "language_coverage": "not_verified",
        "required_check_enforcement": "not_verified",
    }
    if analyses == []:
        evidence["latest_analysis"] = "not_observed"
        return evidence
    if not isinstance(analyses, list) or len(analyses) != 1:
        return evidence
    analysis = analyses[0]
    if not isinstance(analysis, dict):
        return evidence
    tool = analysis.get("tool")
    source = analysis.get("commit_sha")
    if (not isinstance(tool, dict) or tool.get("name") != "CodeQL"
            or type(analysis.get("id")) is not int or analysis["id"] <= 0
            or not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{40}", source)
            or analysis.get("ref") != f"refs/heads/{live_branch}"
            or not isinstance(analysis.get("error"), str)):
        return evidence
    try:
        created = datetime.fromisoformat(analysis["created_at"].replace("Z", "+00:00"))
        age = (datetime.now(UTC) - created).total_seconds()
    except (KeyError, TypeError, ValueError, AttributeError):
        return evidence
    if created.tzinfo is None or age < 0:
        return evidence
    head = client.get(
        f"/repos/{repository}/branches/{quote(live_branch, safe='')}",
        tolerated={403, 404, 422},
    )
    commit = head.get("commit") if isinstance(head, dict) else None
    head_sha = commit.get("sha") if isinstance(commit, dict) else None
    evidence.update({
        "latest_analysis": "failed" if analysis["error"] else "succeeded",
        "analysis_id": analysis["id"],
        "source_sha": source,
        "created_at": created.isoformat(),
        "matches_default_head": source == head_sha
        if isinstance(head_sha, str) and re.fullmatch(r"[0-9a-f]{40}", head_sha) else None,
        "recent_within_eight_days": age <= 8 * 86400,
    })
    # Historical analysis is execution history, not evidence of active setup.
    # Native setup, current-source execution and enforcement remain separate.
    return evidence


def audit_one(
    client: GitHub,
    entry: dict[str, Any],
    profiles_document: dict[str, Any],
    managed_document: dict[str, Any],
) -> dict[str, Any]:
    # Share one date within this audit, while refreshing it on every invocation.
    today = date.today()
    repository = entry["repository"]
    branch = entry["default_branch"]
    tree = client.tree(repository, branch)
    paths = {item["path"] for item in tree if item.get("type") == "blob"}
    workflow_paths = sorted(path for path in paths if WORKFLOW_PATH.match(path))
    workflow_texts = client.texts(repository, workflow_paths, branch)
    workflow = "\n".join(workflow_texts)
    configuration = workflow_configuration(
        client, repository, branch, workflow_paths, workflow_texts,
        {item["path"]: item.get("mode") for item in tree},
    )
    action_inspections = [record["action_references"] for record in configuration["workflows"].values()]
    action_refs = [ref for inspection in action_inspections for ref in inspection["refs"]]
    action_sources_complete = bool(action_inspections) and all(
        inspection["status"] == "pass" for inspection in action_inspections
    )
    unpinned = [ref for ref in action_refs if not FULL_SHA.search(ref)]

    pinned_refs = [ref for ref in action_refs if FULL_SHA.search(ref)]
    if pinned_refs:
        with ThreadPoolExecutor(max_workers=min(10, len(pinned_refs))) as executor:
            resolutions = list(executor.map(client.action_ref_resolves, pinned_refs))
        invalid_pins = [
            ref for ref, resolves in zip(pinned_refs, resolutions) if not resolves
        ]
    else:
        invalid_pins = []
    scheduled = bool(SCHEDULE.search(workflow))
    scheduled_run = None
    if scheduled:
        scheduled_run = client.get(
            f"/repos/{repository}/actions/runs?event=schedule&status=completed&per_page=1"
        )
    last_schedule = (
        scheduled_run.get("workflow_runs", [None])[0]
        if scheduled_run and scheduled_run.get("workflow_runs")
        else None
    )
    schedule_fresh = bool(
        not scheduled
        or (
            last_schedule
            and last_schedule.get("created_at")
            and (
                datetime.now(UTC)
                - datetime.fromisoformat(last_schedule["created_at"].replace("Z", "+00:00"))
            ).days <= 8
        )
    )
    expired_exceptions, upcoming_exceptions = exception_dates(entry, as_of=today)
    # A forbidden read is not proof that protection is absent.
    rulesets_accessible = True
    try:
        rulesets = client.get(
            f"/repos/{repository}/rulesets?includes_parents=false",
            tolerated={404},
            fail_fast={403},
        )
    except (urllib.error.HTTPError, _gh.GitHubAPIError) as error:
        if getattr(error, "code", getattr(error, "status", None)) != 403:
            raise
        rulesets_accessible = False
        rulesets = None
    branch_protection_accessible = True
    try:
        branch_protection = client.get(
            f"/repos/{repository}/branches/{quote(branch, safe='')}/protection",
            tolerated={404},
            fail_fast={403},
        )
    except (urllib.error.HTTPError, _gh.GitHubAPIError) as error:
        if getattr(error, "code", getattr(error, "status", None)) != 403:
            raise
        branch_protection_accessible = False
        branch_protection = None
    ruleset_state = protection_state(
        rulesets,
        branch_protection,
        rulesets_accessible=rulesets_accessible and rulesets is not None,
        branch_protection_accessible=branch_protection_accessible,
    )
    codeql = observe_codeql(client, repository, branch)
    current_codeql_analysis = (
        codeql["latest_analysis"] == "succeeded"
        and codeql["matches_default_head"] is True
        and codeql["recent_within_eight_days"] is True
    )

    profile_name = entry["profile"]
    profile = inherited_profile(profile_name, profiles_document["profiles"])
    applicability = execution_applicability(tree, entry, profile)
    supply_chain_profile = entry.get(
        "supply_chain_profile", profile.get("supply_chain", "baseline")
    )
    scorecard_applicable = (
        entry.get("visibility", "").casefold() == "public"
        and supply_chain_profile in {"published", "high_risk"}
    )
    managed = {
        item["path"]: item["path"] in paths
        for item in managed_document["files"]
        if "*" in item["profiles"] or profile_name in item["profiles"]
        if not (item["path"] == "security-insights.yml" and not scorecard_applicable)
        if not (
            item["path"] == ".github/workflows/slsa-verification.yml"
            and "provenance" not in profiles_document["supply_chain_profiles"].get(supply_chain_profile, [])
        )
        if item["path"] != ".github/workflows/scorecard.yml" or scorecard_applicable
    }
    controls = {
        "workflow_present": bool(workflow_paths),
        **configuration["controls"],
        "immutable_action_pins": action_sources_complete and bool(action_refs) and not unpinned,
        "resolvable_action_pins": action_sources_complete and bool(action_refs) and not unpinned and not invalid_pins,
        "ruleset": ruleset_state == "present",
        **execution_controls(paths, workflow),
        "agents": "AGENTS.md" in paths,
        "codeql": codeql["configuration_observed"] or current_codeql_analysis,
        "codeql_current_analysis": current_codeql_analysis,
        "dependency_review": "actions/dependency-review-action" in workflow,
        "scorecard": "ossf/scorecard-action" in workflow,
        "security_insights": any(path.casefold().endswith("security-insights.yml") for path in paths),
        "slsa_verification": "slsa-verifier" in workflow or "slsa-framework/slsa-verifier" in workflow,
        "sbom": bool(re.search(r"\b(sbom|syft|cyclonedx|spdx)\b", workflow, re.I))
        or present(paths, ("sbom.json", "sbom.spdx.json", "bom.json")),
        "provenance": "attest-build-provenance" in workflow
        or "slsa-framework" in workflow,
        "checksums": present(
            paths,
            ("checksums.sha256", "sha256sums", "checksums.txt"),
        )
        or bool(re.search(r"\bsha256(sum)?\b", workflow, re.I)),
        "signed_release": bool(
            re.search(r"\b(cosign|sigstore|gpg|signed.tag)\b", workflow, re.I)
        ),
        "changelog": present(paths, ("changelog.md", "changes.md", "news.md")),
        "release_workflow": any(
            re.search(r"(release|publish|deploy)", path, re.I)
            for path in workflow_paths
        ),
        "build_publish_separated": bool(
            re.search(r"(workflow_dispatch|tags:)", workflow)
            and re.search(r"(publish|release|deploy)", workflow, re.I)
        ),
        "rollback": any("rollback" in path.casefold() for path in paths),
        "schedule_success": bool(
            not scheduled or (last_schedule and last_schedule.get("conclusion") == "success")
        ),
        "schedule_freshness": schedule_fresh,
        "exceptions_current": not expired_exceptions,
        "data_governance": all(
            [
                present(paths, ("rights.md", "license", "licence")),
                any("schema" in path.casefold() for path in paths),
                any(
                    term in path.casefold()
                    for path in paths
                    for term in ("source-manifest", "sources.json", "provenance")
                ),
            ]
        ),
        "flaky_governance": bool(
            re.search(r"\b(quarantine|flaky|retry|rerun)\b", workflow, re.I)
        )
        or any(
            term in path.casefold()
            for path in paths
            for term in ("quarantine", "flaky", "retry-policy")
        ),
        "performance_governance": any(
            term in path.casefold()
            for path in paths
            for term in ("benchmark", "performance-budget", "regression-budget")
        ),
        "lifecycle_classified": entry.get("canonical_status") != "review_required",
        "release_classified": entry.get("release_maturity") != "review_required",
        "maintenance_classified": entry.get("maintenance_tier") != "review_required",
    }
    controls.update({f"managed:{path}": state for path, state in managed.items()})

    required = [
        "workflow_present",
        "explicit_permissions",
        "concurrency_cancellation",
        "job_timeouts",
        "immutable_action_pins",
        "resolvable_action_pins",
        "ruleset",
        "agents",
        "lifecycle_classified",
        "release_classified",
        "maintenance_classified",
        "exceptions_current",
    ]
    required.extend(applicability["required_controls"])
    if profile.get("data_governance") == "required":
        required.append("data_governance")
    if profile.get("schedule_health") == "required" or scheduled:
        required.extend(["schedule_success", "schedule_freshness"])
    supply_chain = list(profiles_document["supply_chain_profiles"][
        supply_chain_profile
    ])
    if entry.get("visibility", "").casefold() != "public":
        supply_chain = [control for control in supply_chain if control != "scorecard"]
    if scorecard_applicable:
        required.extend(["security_insights", "slsa_verification"])
    required.extend(supply_chain)
    required.extend(f"managed:{path}" for path in managed)
    violations = sorted(
        {
            control
            for control in required
            if not controls.get(control, False)
            and not active_exception(entry, control, as_of=today)
        }
    )
    return {
        "repository": repository,
        "profile": profile_name,
        "execution_applicability": applicability,
        "workflow_count": len(workflow_paths),
        "workflow_paths": workflow_paths,
        "workflow_configuration": configuration,
        "unpinned_actions": unpinned,
        "invalid_action_pins": invalid_pins,
        "ruleset": ruleset_state,
        "codeql_evidence": codeql,
        "protection_evidence": {
            "state": ruleset_state,
            "rulesets_readable": rulesets_accessible and rulesets is not None,
            "branch_protection_readable": branch_protection_accessible,
            "assurance": "configuration_observed_not_enforcement_tested"
            if ruleset_state == "present" else "not_verified",
        },
        "scheduled": scheduled,
        "last_scheduled_run": (
            None
            if not last_schedule
            else {
                "conclusion": last_schedule.get("conclusion"),
                "created_at": last_schedule.get("created_at"),
                "url": last_schedule.get("html_url"),
            }
        ),
        "controls": controls,
        "violations": violations,
        "exception_count": len(entry.get("exceptions", [])),
        "expired_exceptions": expired_exceptions,
        "upcoming_exceptions": upcoming_exceptions,
    }


def audit_safely(
    client: GitHub,
    entry: dict[str, Any],
    profiles_document: dict[str, Any],
    managed_document: dict[str, Any],
) -> dict[str, Any]:
    try:
        return audit_one(client, entry, profiles_document, managed_document)
    except Exception as error:  # Preserve estate progress while failing the run.
        status = getattr(error, "code", getattr(error, "status", None))
        return {
            "repository": entry["repository"],
            "profile": entry["profile"],
            "scan_error": {
                "type": type(error).__name__,
                "status": status,
            },
            "workflow_count": None,
            "workflow_paths": [],
            "unpinned_actions": [],
            "invalid_action_pins": [],
            "ruleset": "unknown",
            "protection_evidence": {
                "state": "unknown",
                "rulesets_readable": False,
                "branch_protection_readable": False,
                "assurance": "not_verified",
            },
            "scheduled": None,
            "last_scheduled_run": None,
            "controls": {},
            "violations": ["scan_unavailable"],
            "exception_count": len(entry.get("exceptions", [])),
            "expired_exceptions": [],
            "upcoming_exceptions": [],
        }


def summary_markdown(rows: list[dict[str, Any]], scope: str) -> str:
    def missing(control: str) -> int:
        return sum(control in row["violations"] for row in rows)

    failures = sum(bool(row.get("scan_error")) for row in rows)
    workflow_absent = sum(
        not row["controls"].get("workflow_present", False)
        for row in rows
        if not row.get("scan_error")
    )
    unpinned = sum(bool(row["unpinned_actions"]) for row in rows)
    invalid_pins = sum(bool(row["invalid_action_pins"]) for row in rows)
    lines = [
        START,
        "## Scheduled conformance status",
        "",
        f"Scope: **{scope}**. Repositories measured: **{len(rows)}**.",
        f"Scan failures: **{failures}**. Partial scans never replace authoritative issue state.",
        "",
        "| Control | Repositories requiring work |",
        "|---|---:|",
        f"| Workflow absent | {workflow_absent} |",
        f"| Explicit permissions | {missing('explicit_permissions')} |",
        f"| Concurrency/cancellation | {missing('concurrency_cancellation')} |",
        f"| Job timeouts | {missing('job_timeouts')} |",
        f"| Immutable action pins | {missing('immutable_action_pins')} ({unpinned} with detected floating refs) |",
        f"| Resolvable immutable pins | {missing('resolvable_action_pins')} ({invalid_pins} with invalid pins) |",
        f"| Ruleset/protection profile | {missing('ruleset')} "
        f"({sum(row.get('ruleset') == 'unknown' for row in rows)} unknown; "
        f"{sum(row.get('ruleset') == 'absent' for row in rows)} observed absent) |",
        f"| One-command harness | {missing('harness')} |",
        f"| Machine-readable verification receipt | {missing('verification_receipt')} |",
        f"| Repository AGENTS.md | {missing('agents')} |",
        f"| Deterministic seed evidence | {missing('deterministic_seed')} |",
        f"| Scheduled-run success evidence | {missing('schedule_success')} |",
        f"| Scheduled-run freshness | {missing('schedule_freshness')} |",
        f"| Expired or invalid exceptions | {missing('exceptions_current')} |",
        f"| Lifecycle classification | {missing('lifecycle_classified')} |",
        f"| Release maturity classification | {missing('release_classified')} |",
        "",
        "Highest-gap repositories:",
        "",
    ]
    for row in sorted(rows, key=lambda item: (-len(item["violations"]), item["repository"]))[:20]:
        lines.append(f"- `{row['repository']}` ({row['profile']}): {len(row['violations'])}")
    lines.extend(
        [
            "",
            "The attached JSON is authoritative for exact controls and exceptions.",
            f"Generated: {datetime.now(UTC).isoformat(timespec='seconds')}.",
            END,
        ]
    )
    return "\n".join(lines)


def reconcile_issue(
    issue_client: GitHub,
    repository: str,
    number: int,
    generated: str,
) -> str:
    issue = issue_client.get(f"/repos/{repository}/issues/{number}")
    if not issue:
        raise RuntimeError(f"Issue {repository}#{number} not found")
    body = issue.get("body") or ""
    if START in body and END in body:
        before = body.split(START, 1)[0].rstrip()
        after = body.split(END, 1)[1].lstrip()
        updated = f"{before}\n\n{generated}"
        if after:
            updated += f"\n\n{after}"
    else:
        updated = f"{body.rstrip()}\n\n{generated}"
    result = issue_client.request(
        "PATCH",
        f"/repos/{repository}/issues/{number}",
        {"body": updated},
        tolerated=set(),
    )
    return result["html_url"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, required=True)
    parser.add_argument("--managed-files", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--issue-repository")
    parser.add_argument("--issue-number", type=int)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    audit_token = _gh.resolve_github_token(
        env_vars=("ESTATE_AUDIT_TOKEN", "GITHUB_TOKEN"),
        environ={k: os.environ.pop(k, "") for k in ("ESTATE_AUDIT_TOKEN", "GITHUB_TOKEN")},
    )
    if not audit_token:
        print("ESTATE_AUDIT_TOKEN or GITHUB_TOKEN is required", file=sys.stderr)
        return 2
    registry = json.loads(args.registry.read_text(encoding="utf-8-sig"))
    profiles = json.loads(args.profiles.read_text(encoding="utf-8-sig"))
    managed = json.loads(args.managed_files.read_text(encoding="utf-8-sig"))
    client = GitHub(audit_token)
    if not 1 <= args.workers <= 10:
        parser.error("--workers must be between 1 and 10")
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        rows = list(
            executor.map(
                lambda entry: audit_safely(client, entry, profiles, managed),
                registry["repositories"],
            )
        )
    scope = registry.get("scope", "registry-defined active repositories")
    generated = summary_markdown(rows, scope)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "scope": scope,
        "repository_count": len(rows),
        "assurance_semantics": {
            "control_presence": "configuration evidence only; not proof of execution or merge enforcement",
            "unknown_status": "not passed, not proven absent",
            "protection_unknown_count": sum(row.get("ruleset") == "unknown" for row in rows),
        },
        "repositories": rows,
        "telemetry": client.metrics,
    }
    (args.output_dir / "estate-conformance.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    (args.output_dir / "estate-conformance.md").write_text(
        generated + "\n",
        encoding="utf-8",
    )
    issue_url = None
    scan_failures = sum(bool(row.get("scan_error")) for row in rows)
    issue_token = _gh.resolve_github_token(
        env_vars=("ISSUE_TOKEN",),
        environ={"ISSUE_TOKEN": os.environ.pop("ISSUE_TOKEN", "")},
    )
    if not scan_failures and args.issue_repository and args.issue_number and issue_token:
        issue_url = reconcile_issue(
            GitHub(issue_token),
            args.issue_repository,
            args.issue_number,
            generated,
        )
    print(
        json.dumps(
            {
                "repositories": len(rows),
                "scan_failures": scan_failures,
                "issue": issue_url,
            },
            indent=2,
        )
    )
    return 3 if scan_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
