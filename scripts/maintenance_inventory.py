"""Observe public workflow metadata on the existing estate schedule.

No retrieved file is executed. A new or changed workflow is a review lead.
"""
import base64
from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import quote

import estate_evidence as estate
from estate_registry_reconciliation import classify_registry_reconciliation
from remediation_plan_contract import path_inventory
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


OWNER = "edithatogo"
OWNER_ID = 15080672
DEFAULTS = "edithatogo/.github"
DEFAULTS_ID = 1292286862


def active_public(row):
    return (estate.valid_repo(row) and row["visibility"] == "public" and row["private"] is False
            and row["owner"]["id"] == OWNER_ID and row["owner"]["login"] == OWNER
            and row["full_name"].startswith(OWNER + "/") and ".." not in row["full_name"]
            and not any(row[key] for key in ("fork", "disabled", "archived"))
            and bool(row["default_branch"]))


def eligibility(row, entry, *, complete):
    if not complete:
        return "incomplete_inventory"
    if (not active_public(row) or row.get("has_pull_requests") is not True
            or row["full_name"] in {DEFAULTS, OWNER + "/repository-standards"}):
        return "out_of_scope"
    if not entry:
        return "propose_registry_classification"
    if (entry.get("repository_id") != row["id"] or entry["repository"] != row["full_name"]
            or entry["visibility"] != "public" or entry["default_branch"] != row["default_branch"]):
        return "registry_identity_review"
    if (entry.get("canonical_status") != "canonical" or entry.get("maintenance_tier") != "maintained"
            or entry.get("support_status") != "active" or entry.get("sole_developer") is not True
            or entry.get("mandatory_human_approvals") != 0):
        return "governance_review"
    return "eligible"


def discover(get, registry):
    """Only public owner pages; never use /user, installation listings or alias redirects."""
    class Pages:
        @staticmethod
        def get(path):
            if path.startswith("/repos/"):
                # Missing from a complete public snapshot is not a grant to probe it.
                return estate.Reply(404, None)
            return estate.Reply(200, get(path))

    user = get("/users/" + OWNER)
    path = f"/users/{OWNER}/repos?type=owner&sort=full_name&direction=asc"
    first, second = (estate.pages(Pages(), path, max_pages=10) for _ in range(2))
    rows = second.items
    if any(not estate.valid_repo(r) for r in first.items + rows):
        raise ValueError("malformed_inventory")
    complete = (first.complete and second.complete and user["id"] == OWNER_ID and user["login"] == OWNER
                and user["public_repos"] == len(rows) > 0
                and all(r["owner"]["id"] == OWNER_ID and r["private"] is False and
                        r["visibility"] == "public" for r in first.items + rows)
                and estate.inventory_identity(first.items) == estate.inventory_identity(rows)
                and {r["id"]: r.get("has_pull_requests") for r in first.items}
                    == {r["id"]: r.get("has_pull_requests") for r in rows})
    public = [r for r in registry if r["visibility"] == "public"]
    matches = estate.reconcile(Pages(), public, rows, OWNER, datetime.now(UTC))
    complete = complete and not matches["counts"]["duplicate_registry_entries"]
    scope = classify_registry_reconciliation({"complete": complete, "repositories": rows}, matches)
    states = {r["full_name"]: eligibility(r, matches["entries"].get(r["id"]), complete=complete)
              for r in rows if not r["private"] and r["owner"]["id"] == OWNER_ID}
    return scope, states


@dataclass(frozen=True)
class Snapshot:
    repository: str
    repository_id: int
    branch: str
    revision: str
    tree: str
    items: list
    files: dict
    protected: bool
    community: dict


def relevant(path, defaults):
    import audit_community_bootstrap as bootstrap
    from check_community_standards import LICENSE_NAMES
    from maintenance_capabilities import managed_path

    field = path.casefold()
    docs = [*bootstrap.DOC_NAMES.values(), *LICENSE_NAMES, "pull_request_template.md",
            "pull_request_template.txt", "copilot-instructions.md"]
    if field.rpartition("/")[2] in {n.casefold() for n in docs} and field.rpartition("/")[0] in ("", ".github", "docs"):
        return True
    if field.startswith((".github/issue_template/", ".github/pull_request_template/",
                         "pull_request_template/", "docs/pull_request_template/")):
        return True
    return not defaults and (field.startswith(".github/workflows/") or field in {
        managed_path("received_declaration"), ".github/repository-maintenance.json",
        ".github/community-bootstrap.json", "renovate.json",
        "renovate.json5", ".github/renovate.json", ".github/renovate.json5", ".renovaterc",
        ".renovaterc.json", ".renovaterc.json5", ".github/dependabot.yml", ".github/dependabot.yaml",
    })


def source(get, repository, repo_id, branch, *, defaults=False, integration=None):
    """Read immutable objects at the tip, or an independently proven ancestor and tree."""
    prefix = "/repos/" + repository
    meta = get(prefix)
    if (not active_public(meta) or meta["full_name"] != repository or repo_id != meta["id"]
            or branch != meta["default_branch"]):
        raise ValueError("stale_target")
    ref = prefix + "/branches/" + quote(branch, safe="")
    branch_data = get(ref)
    if branch_data["name"] != branch:
        raise ValueError("wrong_branch")
    head = sha(branch_data["commit"]["sha"])
    revision = head
    tree = sha(branch_data["commit"]["commit"]["tree"]["sha"])
    if integration is not None:
        tip, revision, tree = map(sha, integration)
        if tip != head or defaults:
            raise ValueError("stale_integration")
    listing = get(prefix + "/git/trees/" + tree + "?recursive=1")
    if (listing["truncated"] is not False or listing["sha"] != tree or not isinstance(listing["tree"], list)
            or len(listing["tree"]) > 10000):
        raise ValueError("incomplete_tree")
    items = [i for i in listing["tree"] if i["type"] != "tree"]
    chosen = [i for i in items if relevant(i["path"], defaults)]
    path_inventory([i["path"] for i in (chosen if defaults else items)])
    if len(chosen) > 80 or sum(i["size"] for i in chosen) > 2**21:
        raise ValueError("snapshot_budget")
    files = {}
    for item in chosen:
        if item["type"] != "blob" or item["mode"] not in ("100644", "100755") or item["size"] > 262144:
            raise ValueError("unsafe_source")
        blob = get(prefix + "/git/blobs/" + sha(item["sha"]))
        raw = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
        actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
        if (blob["encoding"] != "base64" or len(raw) != item["size"]
                or blob["sha"] != actual or actual != item["sha"]):
            raise ValueError("unbound_blob")
        files[item["path"]] = raw
    if get(ref)["commit"]["sha"] != head:
        raise ValueError("moving_target")
    return Snapshot(repository, repo_id, branch, revision, tree, items, files, branch_data["protected"] is True, {})


def packages(get, target, approved):
    """Resolve the reviewed manifest from the current tip, not a prior base SHA.

    A null digest means reviewed absence, never a read error. Directory manifests
    have the same strict loading and filename checks as native work packages.
    """
    import maintenance_capabilities as mc
    import work_packages

    path = approved["path"]
    expected = approved["manifest_sha256"]
    if not re.fullmatch(r"conductor/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.json", path):
        raise ValueError("invalid_manifest_path")
    entries = {r["path"]: r for r in target.items}
    if expected is None:
        path_inventory([*entries, path])
        return []
    total = 0
    budget = work_packages.MAX_FILE_BYTES

    def fetch(name):
        nonlocal total
        row = entries[name]
        size = row["size"]
        if (type(size) is not int or not 0 <= size <= work_packages.MAX_FILE_BYTES
                or row["mode"] != "100644" or row["type"] != "blob"):
            raise ValueError("invalid_package")
        total += size
        if total > budget:
            raise ValueError("invalid_package")
        identity = sha(row["sha"])
        response = get(f"/repos/{target.repository}/git/blobs/{identity}")
        raw = base64.b64decode(response["content"].replace("\n", ""), validate=True)
        if (response["encoding"] != "base64" or response["sha"] != identity or len(raw) != row["size"]
                or hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest() != identity):
            raise ValueError("unbound_package")
        data = mc.strict_json_loads(raw)
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as handle:
            handle.write(raw)
        return data

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        manifest = fetch(path)
        if "packages_dir" in manifest:
            prefix = manifest["packages_dir"] + "/"
            names = [name for name in entries if name.startswith(prefix)]
            path_inventory(names)
            if not 1 <= len(names) <= work_packages.MAX_RETAINED_PACKAGES:
                raise ValueError("invalid_package_directory")
            # Match the native loader: the index has its own per-file bound.
            total = 0
            budget = work_packages.MAX_REGISTRY_BYTES
            for name in names:
                fetch(name)
            manifest = work_packages.load_manifest(root, path)
    if (mc.digest(manifest) != expected or manifest["repository"] != target.repository
            or work_packages.check_conflicts(manifest)):
        raise ValueError("unverified_packages")
    return manifest["packages"]


def inspect_target(get, entry, defaults, *, integration=None):
    from check_community_standards import audit_native_repository

    if defaults.repository != DEFAULTS or defaults.repository_id != DEFAULTS_ID:
        raise ValueError("unverified_defaults")
    target = source(get, entry["repository"], entry["repository_id"], entry["default_branch"],
                    integration=integration)
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary).resolve(strict=True)
        for snapshot, name in [(defaults, "defaults"), (target, "project")]:
            root = Path(directory, name)
            root.mkdir()
            path_inventory(list(snapshot.files))
            for path, data in snapshot.files.items():
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as handle:
                    handle.write(data)
        result = audit_native_repository(root, defaults_dir=Path(directory, "defaults"), metadata={
            "defaults_visibility": "public", "defaults_repository": DEFAULTS,
            "defaults_revision": defaults.revision, "repository": target.repository, "revision": target.revision})
    target.community.update({key: {"source": value["source"], "status": value["status"]}
                             for key, value in result["checks"].items()})
    return target


def main():
    from maintenance_capabilities import load

    registry = load("registry/repositories.json")["repositories"]
    targets = select(registry, datetime.now(UTC).date().toordinal())
    client = _build_client(os.environ["GH_TOKEN"])
    def get(path):
        return client.request_json("GET", path, max_retries=0)

    results = [observe(get, repo) for repo in targets]
    report = {"schema_version": 1, "producer": sha(os.environ["GITHUB_SHA"]), "observations": results,
              "unknown": sum(row["state"] == "unknown" for row in results),
              "review_changes": sum(len(row.get("baseline_changes", [])) for row in results),
              "write_authorized": False}
    try:
        scope, states = discover(get, registry)
        report["public_scope"] = scope
        report["classification"] = {key: list(states.values()).count(key) for key in sorted(set(states.values()))}
        report["registry_proposals"] = sorted(repo for repo, state in states.items()
                                              if state == "propose_registry_classification")
    except (GitHubAPIError, ValueError, KeyError, OSError, TypeError, AttributeError):
        report["public_scope"] = {"discovery_complete": False}
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(not any(row["state"] == "observed" for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
