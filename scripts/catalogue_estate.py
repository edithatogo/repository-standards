"""Operator-only metadata. Never export this inventory through the public pilot."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import dataset_catalogue as dc
from dataset_catalogue import require, unique


def now():
    return datetime.now(UTC)


def check_time(timestamp, seconds):
    age = (now() - datetime.fromisoformat(timestamp)).total_seconds()
    require(0 <= age <= seconds, "stale or future inventory")


def hub_rows(snapshot, public):
    check_time(snapshot["observed_at"], 1800)
    rows = unique(snapshot["datasets"], "id")
    visible = {}
    for key, row in rows.items():
        require(
            dc.NAME.fullmatch(key)
            and dc.SHA.fullmatch(row["sha"])
            and row["visibility"] in ("private", "public")
            and isinstance(row["gated"], bool),
            "invalid owner listing",
        )
        if row["visibility"] == "public":
            visible[key] = (row["sha"], row["gated"])
    require(len(rows) > len(visible), "private Hub scope unavailable")
    require(
        visible == {x["repo_id"]: (x["revision"], x["access"] == "gated") for x in public},
        "owner and public Hub listings differ",
    )
    return rows


def github():
    listing = dc.pages(dc.GH + "/user/repos?affiliation=owner&per_page=100")
    repos = unique(listing, "full_name")
    require(any(r["private"] for r in listing), "private GitHub scope unavailable")
    for key, row in repos.items():
        require(
            dc.NAME.fullmatch(key)
            and row["owner"]["login"] == dc.OWNER
            and row["visibility"] == ("private" if row["private"] else "public"),
            "GitHub owner or visibility drift",
        )
    return repos


def inventory(snapshot):
    repos = github()
    public = dc.discover()
    hub = hub_rows(snapshot, public["datasets"])
    projects = list(public["github_projects"])
    candidates = list(public["github_candidates"])
    require(
        set(unique(projects, "project")) == {k for k, r in repos.items() if not r["private"]},
        "public GitHub listing differs",
    )
    private = [repos[k] for k in sorted(repos) if repos[k]["private"]]
    with ThreadPoolExecutor(3) as pool:
        for project, files in pool.map(lambda row: dc.scan_project(row, private=True), private):
            projects.append(project)
            candidates.extend(files)
    require(
        all(p["status"] in ("scanned", "archived", "disabled", "fork") for p in projects),
        "incomplete repository tree scan",
    )
    unique(projects, "project")
    require(
        len({(c["project"], c["path"]) for c in candidates}) == len(candidates),
        "duplicate GitHub file",
    )
    return {
        "public": public,
        "hub": hub,
        "repos": {
            key: {
                "access": r["visibility"],
                "license": (r.get("license") or {}).get("spdx_id", "unknown"),
                "lastModified": r["pushed_at"] or r["updated_at"],
            }
            for key, r in repos.items()
        },
        "projects": projects,
        "candidates": sorted(candidates, key=lambda c: (c["project"], c["path"])),
    }


def confirm(data):
    require(
        {k: r["visibility"] for k, r in github().items()}
        == {k: r["access"] for k, r in data["repos"].items()},
        "GitHub visibility changed",
    )
    require(
        {x["id"]: (x["sha"], bool(x["gated"])) for x in dc.hub_inventory()}
        == {
            k: (r["sha"], r["gated"]) for k, r in data["hub"].items() if r["visibility"] == "public"
        },
        "Hub changed during refresh",
    )


def assets(data, sources):
    attached = {}
    for f in sources:
        attached.setdefault((f["provider"], f["repo_id"]), set()).add(f["logical_name"])
    out = []
    listed = unique(data["public"]["datasets"], "repo_id")
    for key, r in sorted(data["hub"].items()):
        d = listed.get(key, {})
        access = d.get("access", "private")
        out.append(
            {
                "provider": "hub",
                "repo_id": key,
                "access": access,
                "revision": r["sha"],
                "last_modified": r["lastModified"],
                "license_label": r["license"],
                "rights": d.get("rights", "owner metadata only"),
                "status": d.get("state", "owner_only"),
                "canonical": d.get("canonical", ""),
                "project": d.get("github", ""),
                "candidates": 0,
            }
        )
    for p in data["projects"]:
        key = p["project"]
        r = data["repos"][key]
        out.append(
            {
                "provider": "github",
                "repo_id": key,
                "access": r["access"],
                "revision": p["commit"],
                "last_modified": r["lastModified"],
                "license_label": r["license"] or "unknown",
                "rights": "File review required. Repository licence is informational.",
                "status": p["status"],
                "canonical": "",
                "project": key,
                "candidates": p["candidates"],
            }
        )
    for row in out:
        count = len(attached.get((row["provider"], row["repo_id"]), set()))
        row["analytical_tables"] = count
        if count:
            require(
                row["access"] == "public" and row["status"] in ("listed", "scanned"),
                "source is no longer eligible",
            )
            decision = "reviewed_files_only"
        elif row["access"] != "public":
            decision = "metadata_only_" + row["access"]
        elif row["provider"] == "hub":
            decision = (
                "no_reviewed_release" if row["status"] == "listed" else "registry_" + row["status"]
            )
        elif row["status"] != "scanned":
            decision = row["status"]
        else:
            decision = "unreviewed_files" if row["candidates"] else "no_candidates"
        row["decision"] = decision
    return out


def collect(root):
    os.environ["GITHUB_TOKEN"] = os.environ.get("GH_TOKEN") or os.environ["GITHUB_TOKEN"]
    feed = root / "owner-hub.json"
    require(not feed.is_symlink() and not feed.stat().st_mode & 0o077, "private feed permissions")
    snapshot = json.loads(feed.read_bytes())
    data = inventory(snapshot)
    return data, snapshot["observed_at"]


def changes(previous, current):
    """Catch lost authorisation or removals before promoting a smaller inventory."""

    def index(rows):
        return {(r["provider"], r["repo_id"]): r for r in rows}

    old, new = index(previous), index(current)
    require(len(new) == len(current) and len(old) == len(previous), "duplicate asset")
    require(
        old.keys() <= new.keys(), "owner inventory shrank, review scope before accepting removal"
    )
    return {
        "added": len(new.keys() - old.keys()),
        "revised": sum(old[k]["revision"] != new[k]["revision"] for k in old),
        "access_changed": sum(old[k]["access"] != new[k]["access"] for k in old),
        "decisions_changed": sum(old[k]["decision"] != new[k]["decision"] for k in old),
    }
