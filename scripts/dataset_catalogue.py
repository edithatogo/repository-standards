"""Discover public dataset metadata. No uploads, content execution or implicit admission."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

OWNER = "edithatogo"
HF = "https://huggingface.co"
GH = "https://api.github.com"
REGISTRY = OWNER + "/dataset-estate-registry"
SHA = re.compile("[0-9a-f]{40}")
GITHUB_OID = re.compile("[0-9a-f]{40}|[0-9a-f]{64}")
NAME = re.compile(r"edithatogo/[a-zA-Z0-9_][a-zA-Z0-9._-]*|edithatogo/\.github")
PROFILE = Path(__file__).resolve().parents[1] / "profiles/dataset-catalogue.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(data):
    return (
        json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(encode(data))
    Path(out.name).replace(path)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get(url, *, accept="application/json"):
    """Restrict GitHub credentials to the API. Hub requests are anonymous."""
    github = url.startswith(GH + "/")
    require(github or url.startswith(HF + "/"), "unexpected origin")
    headers = {"User-Agent": "dataset-catalogue/1", "Accept": accept}
    if github and os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    open_url = build_opener(NoRedirect()).open if github else urlopen
    limit = 32 * 1024 * 1024
    for attempt in range(3):
        try:
            with open_url(Request(url, headers=headers), timeout=45) as response:
                require(urlsplit(response.url).scheme == "https", "insecure response")
                data = response.read(limit + 1)
                require(len(data) <= limit, "response exceeded size limit")
                return data, response.headers.get("Link", "")
        except (TimeoutError, URLError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def pages(initial):
    """Read bounded API pages. Check the service, path and fixed filters on every link."""
    base = urlsplit(initial)

    def filters(target):
        return sorted(
            (k.removesuffix("[]"), v)
            for k, v in parse_qsl(target.query)
            if k not in ("cursor", "page")
        )

    rows, seen, url = [], set(), initial
    for page in range(1, 51):
        target = urlsplit(url)
        require(
            target._replace(query="") == base._replace(query="")
            and filters(target) == filters(base)
            and url not in seen,
            "pagination drift or cycle",
        )
        if page > 1:
            values = [
                (k, v)
                for k, v in parse_qsl(target.query, keep_blank_values=True)
                if k in ("cursor", "page")
            ]
            valid = (
                values == [("page", str(page))]
                if initial.startswith(GH + "/")
                else (len(values) == 1 and values[0][0] == "cursor" and values[0][1])
            )
            require(valid, "missing or invalid next cursor")
        seen.add(url)
        raw, links = get(url)
        batch = json.loads(raw)
        require(isinstance(batch, list) and len(batch) <= 100, "invalid list response")
        rows.extend(batch)
        matches = re.findall(r'<([^<>]+)>;\s*rel="next"', links)
        if not matches:
            require(
                not links or ('rel="prev"' in links and "next" not in links),
                "invalid pagination links",
            )
            require(len(batch) != 100 or links, "full page without pagination metadata")
            return rows
        require(len(matches) == 1 and batch, "ambiguous next page")
        url = matches[0]
    raise ValueError("listing exceeded page budget")


def unique(records, key):
    by_id = {r[key]: r for r in records}
    require(len(by_id) == len(records), "duplicate identity")
    return by_id


def reconcile(live, registry, public_projects):
    entries = unique(registry, "repo_id")
    current = unique(live, "id")
    out = []
    for key, row in sorted(current.items()):
        require(
            NAME.fullmatch(key)
            and row.get("private") is False
            and SHA.fullmatch(row.get("sha", ""))
            and (
                isinstance(row.get("gated"), bool)
                or row.get("gated") in ("auto", "manual")
            ),
            "unknown, non-public or unstable Hub record",
        )
        access = "gated" if row["gated"] else "public"
        entry = entries.get(key, {})
        canonical = entry.get("canonical_repo_id")
        state = "missing"
        if entry:
            state = (
                "listed"
                if entry.get("access") == access
                and canonical in current
                and entries.get(canonical, {}).get("access") in ("public", "gated")
                else "held"
            )
        safe = entry if state == "listed" else {}
        origin = (safe.get("origin_repository") or "").removeprefix(
            "https://github.com/"
        )
        out.append(
            {
                "repo_id": key,
                "revision": row["sha"],
                "access": access,
                "state": state,
                "family": safe.get("family", ""),
                "role": safe.get("role", ""),
                "canonical": safe.get("canonical_repo_id", ""),
                "github": origin if origin in public_projects else "",
                "rights": safe.get("rights_status", "unreviewed"),
                "source": f"{HF}/datasets/{key}/tree/{row['sha']}",
            }
        )
    return out


def kind(path):
    parts = PurePosixPath(path.lower()).parts
    if not parts or any(
        p
        in {
            "test",
            "tests",
            "fixtures",
            "private",
            "restricted",
            "vendor",
            "node_modules",
            "dist",
            "target",
            ".git",
        }
        for p in parts
    ):
        return None
    if parts[-1] in {
        "datapackage.json",
        "croissant.json",
        "croissant.jsonld",
        "dcat.jsonld",
        "ro-crate-metadata.json",
        "dataset_infos.json",
    }:
        return "descriptor"
    if {"data", "datasets", "source-batches", "inventory", "warehouse"} & set(parts):
        if parts[-1] in {
            "manifest.json",
            "catalog.json",
            "catalogue.json",
            "dataset.json",
        }:
            return "manifest"
        if parts[-1].endswith(
            (".parquet", ".csv", ".jsonl", ".tsv", ".arrow", ".sqlite", ".duckdb")
        ):
            return "table_candidate"
    return None


def scan_project(row, *, private=False):
    name = row["full_name"]
    require(
        NAME.fullmatch(name)
        and row["private"] is private
        and row["visibility"] == ("private" if private else "public"),
        "unknown or non-public GitHub identity" if not private else "invalid private identity",
    )
    record = {"project": name, "commit": "", "status": "", "candidates": 0}
    for flag in ("fork", "archived", "disabled"):
        if row[flag]:
            return {**record, "status": flag}, []
    try:
        root = f"{GH}/repos/{name}"
        head = (
            get(
                f"{root}/commits/{quote(row['default_branch'], safe='')}",
                accept="application/vnd.github.sha",
            )[0]
            .decode()
            .strip()
        )
        require(GITHUB_OID.fullmatch(head), "missing Git commit")
        record["commit"] = head
        tree = json.loads(get(f"{root}/git/trees/{head}?recursive=1")[0])
        require(tree["truncated"] is False, "incomplete tree")
        matches = []
        for item in tree["tree"]:
            if item["type"] != "blob" or item["mode"] not in {"100644", "100755"}:
                continue
            path = item["path"]
            category = kind(path)
            if category:
                # A repository uses one object format for commits and blobs.
                blob = item["sha"]
                require(
                    isinstance(blob, str)
                    and len(blob) == len(head)
                    and GITHUB_OID.fullmatch(blob),
                    "invalid Git blob",
                )
                matches.append(
                    {
                        "project": name,
                        "commit": head,
                        "path": path,
                        "kind": category,
                        "blob": blob,
                        "source": f"https://github.com/{name}/blob/{head}/{quote(path)}",
                    }
                )
        return {**record, "status": "scanned", "candidates": len(matches)}, matches
    except (KeyError, ValueError, URLError, TimeoutError) as exc:
        return {
            **record,
            "status": f"unknown_{getattr(exc, 'code', type(exc).__name__)}",
        }, []


def hub_inventory():
    return pages(
        f"{HF}/api/datasets?author={OWNER}&limit=100&expand=sha&expand=private&expand=gated"
    )


def discover():
    repos = unique(
        pages(f"{GH}/user/15080672/repos?type=owner&per_page=100"), "full_name"
    )
    require(
        repos and all(r.get("private") is False for r in repos.values()),
        "invalid public listing",
    )
    projects, candidates = [], []
    with ThreadPoolExecutor(3) as pool:
        for record, matches in pool.map(
            scan_project, (repos[n] for n in sorted(repos))
        ):
            projects.append(record)
            candidates.extend(matches)
    public = hub_inventory()
    ref = unique(public, "id")[REGISTRY]
    require(
        ref.get("private") is False
        and ref.get("gated") is False
        and SHA.fullmatch(ref["sha"]),
        "registry not public or not pinned",
    )
    raw = get(f"{HF}/datasets/{REGISTRY}/resolve/{ref['sha']}/catalog.json")[0]
    registry = json.loads(raw)
    require(
        registry["owner"] == OWNER and registry["schema_version"] == "1.0.0",
        "registry drift",
    )
    datasets = reconcile(public, registry["datasets"], set(repos))
    require(
        datasets == reconcile(hub_inventory(), registry["datasets"], set(repos)),
        "Hub moved during scan",
    )
    return {
        "registry_revision": ref["sha"],
        "registry_sha256": sha256(raw).hexdigest(),
        "datasets": datasets,
        "github_projects": projects,
        "github_candidates": sorted(
            candidates, key=lambda x: (x["project"], x["path"])
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = discover()
    save(args.output, result)
    print(json.dumps({k: len(v) for k, v in result.items() if isinstance(v, list)}))
    if any(r["status"].startswith("unknown") for r in result["github_projects"]):
        raise SystemExit(
            "GitHub inventory incomplete. Review held projects in the local report."
        )
