"""Render canonical callers or check them as inert data. Never edit a checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROFILE = json.loads((ROOT / "profiles/cumulative-maintenance.json").read_bytes())
WORKFLOW = ".github/workflows/standards-automation.yml"
EVENTS = ".github/workflows/standards-events.yml"


def sha(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{40}", value):
        raise ValueError("expected full commit identity")
    return value


PRODUCER = "edithatogo/repository-standards"
CALLS = {"docs-ci": "docs-ci", "python-test": "python-test", "coverage": "python-ci",
         "typst-build": "typst-ci", "latex-build": "latex-ci"}


def _relative_path(value):
    if (not isinstance(value, str) or len(value) > 160
            or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", value)
            or any(part in {".", ".."} for part in value.split("/"))):
        raise ValueError("invalid relative profile path")
    return value


def _external_jobs(policy):
    """Bind separately owned scopes to reviewed source, never to an inferred pass."""
    selected = policy.get("external_jobs", {})
    allowed = {"coverage", "codecov", "mutation", "conductor"}
    if not isinstance(selected, dict) or set(selected) - allowed:
        raise ValueError("invalid external job selection")
    if ("coverage" in selected) != ("codecov" in selected):
        raise ValueError("coverage and upload ownership must remain together")
    result = {}
    for name, row in selected.items():
        if not isinstance(row, dict) or set(row) != {"workflow_id", "checks", "scope"}:
            raise ValueError("invalid external assurance binding")
        if type(row["workflow_id"]) is not int or row["workflow_id"] < 1:
            raise ValueError("invalid external workflow identity")
        workflows = [w for w in policy["workflows"] if w["workflow_id"] == row["workflow_id"]]
        if len(workflows) != 1:
            raise ValueError("external workflow is not uniquely reviewed")
        checks = row["checks"]
        if (not isinstance(checks, list) or not 1 <= len(checks) <= 8
                or not all(isinstance(c, str) and re.fullmatch(r"[A-Za-z0-9 -]{1,120}", c) for c in checks)
                or len(set(checks)) != len(checks)):
            raise ValueError("invalid external check names")
        if (not isinstance(row["scope"], str) or not 1 <= len(row["scope"]) <= 240
                or not row["scope"].isprintable()):
            raise ValueError("invalid external assurance scope")
        workflow = workflows[0]
        result[name] = {"workflow_id": row["workflow_id"], "workflow_name": workflow["name"],
                        "workflow_path": _relative_path(workflow["workflow_path"]),
                        "workflow_sha": sha(workflow["workflow_sha"]),
                        "checks": list(checks), "scope": row["scope"], "status": "not_observed"}
    return result


def _omit_external_jobs(source, external):
    """Select complete blocks from the owned template and reconcile its needs list."""
    if not external:
        return source
    prefix, body = source.split("\njobs:\n", 1)
    blocks = re.findall(r"(?ms)^  ([a-z-]+):\n(.*?)(?=^  [a-z-]+:\n|\Z)", body)
    if "".join(f"  {name}:\n{block}" for name, block in blocks) != body:
        raise ValueError("unexpected managed job template structure")
    if set(external) - {name for name, _ in blocks}:
        raise ValueError("external job missing from managed template")
    kept = [(name, block) for name, block in blocks if name not in external]
    names = [name for name, _ in kept if name != "evidence"]
    rendered = []
    for name, block in kept:
        if name == "evidence":
            block, count = re.subn(r"(?m)^    needs: \[[^\n]*\]$",
                                  "    needs: [" + ", ".join(names) + "]", block)
            if count != 1:
                raise ValueError("unexpected managed evidence dependency list")
        rendered.append(f"  {name}:\n{block}")
    return prefix + "\njobs:\n" + "".join(rendered)


def _job(name, spec, pin):
    lines = ["  " + name + ":"]
    if spec["events"] == ["push"]:
        lines.append("    if: github.event_name == 'push' && github.ref == format('refs/heads/{0}', github.event.repository.default_branch)")
    if spec["permissions"] != {"contents": "read"}:
        lines.append("    permissions:")
        lines.extend(f"      {key}: {value}" for key, value in sorted(spec["permissions"].items()))
    if name in CALLS:
        lines.append(f"    uses: {PRODUCER}/.github/workflows/{CALLS[name]}.yml@{pin}")
        if "root" in spec["parameters"]:
            root = spec["parameters"]["root"]
            lines.extend(["    with:", "      root-file: " + json.dumps(root)])
            if name == "latex-build":
                lines.append("      pdf-file: " + json.dumps("build/" + root[:-4] + ".pdf"))
        if name == "coverage":
            lines.extend(["    with:", "      python-version: '3.15.3'"])
    else:
        action = {"community": "community-standards", "privacy": "privacy-secrets"}[name]
        lines.extend(["    runs-on: ubuntu-24.04", "    timeout-minutes: 30", "    steps:"])
        if name == "privacy":
            lines.extend(["      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
                          "        with:", "          fetch-depth: 0", "          persist-credentials: false"])
        lines.append(f"      - uses: {PRODUCER}/.github/actions/{action}@{pin}")
    return "\n".join(lines)


def _modular(binding, branch):
    import maintenance_capabilities as mc

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", branch) or ".." in branch:
        raise ValueError("unsupported_branch")
    result = {mc.managed_path("received_declaration"): mc.canonical(binding.declaration) + b"\n"}
    if "renovate" in binding.modules:
        preset = "github>edithatogo/renovate-config#" + sha(mc.CATALOG["renovate_revision"])
        result[mc.managed_path("preset_reference")] = mc.canonical({"extends": [preset]}) + b"\n"
    if binding.jobs:
        template = (ROOT / "managed-files/maintenance/maintenance-ci.yml.in").read_text()
        events = sorted({event for spec in binding.jobs.values() for event in spec["events"]})
        triggers = "\n".join("  " + e + ":" + ("\n    branches: " + json.dumps([branch]) if e == "push" else "")
                             for e in events)
        jobs = "\n".join(_job(name, spec, sha(spec.get("pin", binding.producer)))
                         for name, spec in binding.jobs.items())
        result[mc.managed_path("managed_caller")] = template.replace("__EVENTS__", triggers).replace("__JOBS__", jobs).encode()
    return result


def render(repo, pin, *, binding=None, branch="main"):
    if binding is not None:
        if binding.repository != repo or binding.producer != sha(pin):
            raise ValueError("binding_mismatch")
        if "rust-v1" not in binding.modules:
            return _modular(binding, branch)
    policy = PROFILE["consumers"].get(repo)
    if not policy or not re.fullmatch(r"edithatogo/[a-zA-Z0-9_-]+", repo):
        raise ValueError("unenrolled repository")
    if not re.fullmatch(r"\d+\.\d+\.\d+", policy["rust"]):
        raise ValueError("invalid toolchain")
    external = _external_jobs(policy)
    if "conductor" in external:
        if policy.get("gitlink") or policy.get("reviewed_alias"):
            raise ValueError("ambiguous Conductor ownership")
        contract = _relative_path(policy.get("external_conductor_contract"))
        git_check = "test -s project/" + contract
        health = []
    else:
        if not re.fullmatch(r"[a-zA-Z0-9_/-]+@[0-9a-f]{40}", policy["gitlink"]):
            raise ValueError("invalid gitlink")
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+", policy["reviewed_alias"]):
            raise ValueError("invalid alias")
        git_check = ("git -C project ls-files --stage | awk '$1 == 160000 {print $4 \"@\" $2}' "
                     "| diff -u <(echo '" + policy["gitlink"] + "') -")
        health = ["reviewed-gitlink: '" + policy["gitlink"] + "'",
                  "reviewed-gitlink-alias: '" + policy["reviewed_alias"] + "'"]
    immutable = policy.get("reviewed_immutable_markdown", False)
    if not isinstance(immutable, bool):
        raise ValueError("invalid immutable Markdown selection")
    if immutable:
        health.append("reviewed-immutable-markdown: '.github/health-immutable-markdown.json'")
    health = "        with:\n" + "\n".join("          " + item for item in health) if health else ""
    display = policy.get("runtime_label", "Digital Equity")
    if not isinstance(display, str) or not re.fullmatch(r"[A-Za-z0-9 -]{1,80}", display):
        raise ValueError("invalid runtime label")
    source_path = _relative_path(policy.get("opengrep_source_path", "tools"))
    opengrep_inputs = "      source_path: " + source_path
    findings = policy.get("reviewed_opengrep_findings", False)
    if not isinstance(findings, bool):
        raise ValueError("invalid OpenGrep reviewed findings selection")
    if "reviewed_opengrep_findings" in policy and "opengrep_reviewed_findings" in policy:
        raise ValueError("ambiguous OpenGrep reviewed findings selection")
    if findings:
        opengrep_inputs += "\n      reviewed_findings: '.github/opengrep-reviewed-findings.json'"
    elif "opengrep_reviewed_findings" in policy:
        reviewed_path = _relative_path(policy["opengrep_reviewed_findings"])
        if not reviewed_path.endswith(".json") or re.search(r"__[A-Z]+__", reviewed_path):
            raise ValueError("reviewed findings must name a literal JSON file")
        opengrep_inputs += "\n      reviewed_findings: " + json.dumps(reviewed_path)
    names = [entry["name"] for entry in policy["workflows"]]
    if not names or not all(re.fullmatch(r"[A-Za-z0-9 -]+", name) for name in names):
        raise ValueError("invalid workflow names")
    result = {}
    for path in (WORKFLOW, EVENTS):
        source = (ROOT / "managed-files/maintenance" / (Path(path).name + ".in")).read_text()
        for key, value in {"PIN": sha(pin), "REPO": repo, "RUST": policy["rust"],
                           "QUALIFIED": json.dumps(policy.get("startup_retry_qualified") is True),
                           "GITCHECK": git_check, "HEALTH": health, "DISPLAY": display,
                           "OPENGREP": opengrep_inputs,
                           "TARGETS": json.dumps(names)}.items():
            source = source.replace("__" + key + "__", value)
        if re.search(r"__[A-Z]+__", source):
            raise ValueError("unknown template input")
        result[path] = (_omit_external_jobs(source, external) if path == WORKFLOW else source).encode()
    return result


def drift(root, files):
    if isinstance(root, dict):
        return sorted(path for path, data in files.items() if root.get(path) != data)
    changed = []
    for path, data in files.items():
        current = root
        for part in Path(path).parts:
            current = current / part
            if current.is_symlink():
                break
        else:
            if current.is_file() and current.stat().st_size == len(data) and current.read_bytes() == data:
                continue
        changed.append(path)
    return changed


def receipt(repo, pin, commit, needs, event, run_id, attempt, *, binding=None, branch="main"):
    files = render(repo, pin, binding=binding, branch=branch)
    if binding is not None and "rust-v1" not in binding.modules:
        required = {name for name, spec in binding.jobs.items() if event in spec["events"]}
        if (not required or not isinstance(needs, dict) or needs.keys() != binding.jobs.keys()
                or type(run_id) is not int or run_id < 1 or type(attempt) is not int or attempt < 1):
            raise ValueError("incomplete_evidence")
        jobs = {key: row["result"] for key, row in needs.items()}
        if not set(jobs.values()) <= {"success", "failure", "cancelled", "skipped"}:
            raise ValueError("ambiguous_result")
        skipped = {name for name, result in jobs.items() if result == "skipped"}
        expected = set(jobs) - required
        return {"schema_version": 1, "repository": repo, "revision": sha(commit), "producer": pin,
                "event": event, "run_id": run_id, "attempt": attempt, "jobs": jobs,
                "expected_skips": sorted(expected), "unexpected_skips": sorted(skipped - expected),
                "all_passed": skipped == expected and all(jobs[job] == "success" for job in required),
                "external_gates": PROFILE["external_gates"],
                "managed_sha256": {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}}
    if not isinstance(needs, dict) or not needs:
        raise ValueError("missing job evidence")
    expected = set(re.findall(r"^  ([a-z-]+):$", files[WORKFLOW].decode().split("\njobs:\n")[1], re.M)) - {"evidence"}
    if set(needs) != expected or event not in ("push", "pull_request", "merge_group", "schedule", "workflow_dispatch"):
        raise ValueError("incomplete job set or event")
    required = {"policy", "lock-inventory", "privacy", "coverage", "mutation"}
    if event in ("pull_request", "merge_group"):
        required.add("dependency-review")
    if event == "push":
        required.update({"codecov", "intake", "conflicts"})
    if event in ("schedule", "workflow_dispatch"):
        required = expected - {"codecov", "dependency-review"}
    external = _external_jobs(PROFILE["consumers"][repo])
    required.difference_update(external)
    jobs = {}
    for name, item in needs.items():
        if not isinstance(item, dict) or item.get("result") not in ("success", "failure", "cancelled", "skipped"):
            raise ValueError("ambiguous job result")
        jobs[name] = item["result"]
    skipped = {name for name, result in jobs.items() if result == "skipped"}
    report = {"event": event, "run_id": int(run_id), "attempt": int(attempt),
            "unexpected_skips": sorted(skipped & required), "expected_skips": sorted(expected - required),
            "schema_version": 1, "repository": repo, "revision": sha(commit), "producer": pin,
            "jobs": jobs, "all_passed": skipped == expected - required and
            all(jobs[name] == "success" for name in required),
            "external_gates": PROFILE["external_gates"],
            "managed_sha256": {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}}
    if external:
        report.update(all_passed_scope="managed_jobs_only", external_assurance=external,
                      external_assurance_complete=False)
    return report


def write_fresh(dest, files):
    dest = dest.absolute()
    if dest.is_symlink() or dest.resolve().is_relative_to(ROOT):
        raise ValueError("render outside the producer checkout")
    dest.mkdir(mode=0o700, exist_ok=False)
    for name, content in files.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pin", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--check", type=Path)
    mode.add_argument("--receipt", action="store_true")
    args = parser.parse_args()
    files = render(args.repo, args.pin)
    if args.output:
        dest = args.output.resolve()
        if dest.is_relative_to(ROOT):
            parser.error("render outside the producer checkout")
        write_fresh(dest, files)
        return 0
    head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    if head != args.pin:
        parser.error("standards checkout does not match the approved pin")
    if args.check:
        changes = drift(args.check, files)
        print(json.dumps({"managed_drift": changes, "producer": args.pin}))
        return int(bool(changes))
    report = receipt(args.repo, args.pin, os.environ["GITHUB_SHA"], json.loads(os.environ["JOB_RESULTS"]),
                     os.environ["GITHUB_EVENT_NAME"], os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"])
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(not report["all_passed"])


if __name__ == "__main__":
    raise SystemExit(main())
