"""Observe public workflow metadata on the existing estate schedule.

No retrieved file is executed. A new or changed workflow is a review lead.
"""
from datetime import UTC, datetime
import hashlib
import json
import os
import re
from urllib.parse import quote

from maintenance_ci_recovery import GitHubAPIError, _build_client
from maintenance_profile import PROFILE, ROOT, sha

SOURCES = json.loads((ROOT / "profiles/maintenance-sources.json").read_bytes())
BATCH = 16


def select(registry, iteration):
    if type(iteration) is not int or iteration < 1:
        raise ValueError("invalid rotation")
    public = {row["repository"] for row in registry if row.get("visibility") == "public"
              and re.fullmatch(r"edithatogo/[a-zA-Z0-9_.-]+", row["repository"])
              and ".." not in row["repository"]}
    fixed = set(SOURCES) | set(PROFILE["consumers"])
    others = sorted(public - fixed - {"edithatogo/repository-standards"})
    start = (iteration - 1) * BATCH % max(1, len(others))
    return sorted(fixed & public) + (others[start:] + others[:start])[:BATCH]


def observe(get, repo):
    key = hashlib.sha256(repo.encode()).hexdigest()
    path = "/repos/" + repo
    try:
        meta = get(path)
        if (meta["private"] is not False or meta["full_name"] != repo or meta["fork"] is not False
                or meta["archived"] is not False or meta["disabled"] is not False):
            return {"target_sha256": key, "state": "out_of_scope"}
        branch = quote(meta["default_branch"], safe="")
        revision = sha(get(path + "/branches/" + branch)["commit"]["sha"])
        rows = get(path + "/contents/.github/workflows?ref=" + revision)
        if not isinstance(rows, list) or len(rows) >= 1000:
            raise ValueError("incomplete directory")
        files = {}
        for row in rows:
            name = row["name"]
            if not name.endswith((".yml", ".yaml")):
                continue
            if (name in files or row["type"] != "file" or row["path"] != ".github/workflows/" + name
                    or not re.fullmatch(r"[A-Za-z0-9._ -]{1,160}", name)):
                raise ValueError("ambiguous workflow identity")
            files[name] = sha(row["sha"])
        baseline = SOURCES.get(repo, {})
        changes = sorted(name for name, pin in baseline.items() if files.get(name) != pin)
        candidates = sorted(name for name in files if name not in baseline and re.search(
            "assurance|agent|maintenan|automa|triage|recovery|reconcil|mutat|fuzz|coverage|skill|health|drift",
            name, re.I))
        return {"repository": repo, "state": "observed", "revision": revision,
                "baseline_changes": changes, "candidates": candidates, "workflow_blobs": files}
    except (GitHubAPIError, ValueError, KeyError, OSError, TypeError, AttributeError):
        return {"target_sha256": key, "state": "unknown"}


def main():
    registry = json.loads((ROOT / "registry/repositories.json").read_bytes())["repositories"]
    targets = select(registry, datetime.now(UTC).date().toordinal())
    client = _build_client(os.environ["GH_TOKEN"])
    results = [observe(lambda path: client.request_json("GET", path, max_retries=0), repo) for repo in targets]
    report = {"schema_version": 1, "producer": sha(os.environ["GITHUB_SHA"]), "observations": results,
              "unknown": sum(row["state"] == "unknown" for row in results),
              "review_changes": sum(len(row.get("baseline_changes", [])) for row in results),
              "write_authorized": False}
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(not any(row["state"] == "observed" for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
