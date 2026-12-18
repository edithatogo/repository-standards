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


def render(repo, pin):
    policy = PROFILE["consumers"].get(repo)
    if not policy or not re.fullmatch(r"edithatogo/[a-zA-Z0-9_-]+", repo):
        raise ValueError("unenrolled repository")
    if not re.fullmatch(r"\d+\.\d+\.\d+", policy["rust"]):
        raise ValueError("invalid toolchain")
    if not re.fullmatch(r"[a-zA-Z0-9_/-]+@[0-9a-f]{40}", policy["gitlink"]):
        raise ValueError("invalid gitlink")
    if not re.fullmatch(r"[a-zA-Z0-9_./-]+", policy["reviewed_alias"]):
        raise ValueError("invalid alias")
    names = [entry["name"] for entry in policy["workflows"]]
    if not names or not all(re.fullmatch(r"[A-Za-z0-9 -]+", name) for name in names):
        raise ValueError("invalid workflow names")
    result = {}
    for path in (WORKFLOW, EVENTS):
        source = (ROOT / "managed-files/maintenance" / (Path(path).name + ".in")).read_text()
        for key, value in {"PIN": sha(pin), "REPO": repo, "RUST": policy["rust"],
                           "QUALIFIED": json.dumps(policy.get("startup_retry_qualified") is True),
                           "ALIAS": policy["reviewed_alias"], "GITLINK": policy["gitlink"],
                           "TARGETS": json.dumps(names)}.items():
            source = source.replace("__" + key + "__", value)
        if re.search(r"__[A-Z]+__", source):
            raise ValueError("unknown template input")
        result[path] = source.encode()
    return result


def drift(root, files):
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


def receipt(repo, pin, commit, needs, event, run_id, attempt):
    files = render(repo, pin)
    if not isinstance(needs, dict) or not needs:
        raise ValueError("missing job evidence")
    expected = set(re.findall(r"^  ([a-z-]+):$", files[WORKFLOW].decode().split("\njobs:\n")[1], re.M)) - {"evidence"}
    if set(needs) != expected or event not in ("push", "pull_request", "merge_group", "schedule", "workflow_dispatch"):
        raise ValueError("incomplete job set or event")
    required = {"policy", "lock-inventory", "privacy", "coverage", "mutation"}
    if event == "push":
        required.update({"codecov", "intake", "conflicts"})
    if event in ("schedule", "workflow_dispatch"):
        required = expected - {"codecov"}
    jobs = {}
    for name, item in needs.items():
        if not isinstance(item, dict) or item.get("result") not in ("success", "failure", "cancelled", "skipped"):
            raise ValueError("ambiguous job result")
        jobs[name] = item["result"]
    skipped = {name for name, result in jobs.items() if result == "skipped"}
    return {"event": event, "run_id": int(run_id), "attempt": int(attempt),
            "unexpected_skips": sorted(skipped & required), "expected_skips": sorted(skipped - required),
            "schema_version": 1, "repository": repo, "revision": sha(commit), "producer": pin,
            "jobs": jobs, "all_passed": all(value == "success" for value in jobs.values()),
            "external_gates": PROFILE["external_gates"],
            "managed_sha256": {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}}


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
        dest.mkdir(mode=0o700, exist_ok=False)
        for name, content in files.items():
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(content)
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
    return int(bool(report["unexpected_skips"]) or any(result in ("failure", "cancelled") for result in report["jobs"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
