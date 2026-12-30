"""Build and verify a single-operator catalogue in an isolated Docker instance."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

import catalogue_estate as estate
import catalogue_query as query
import catalogue_unity as uc
import dataset_catalogue as dc
from dataset_catalogue import encode, require, unique

EXTENSIONS = dc.PROFILE.with_name("catalogue-extensions.json")
OWNER_API = "http://127.0.0.1:18081/api/2.1/unity-catalog/"


def checked_file(path):
    require(
        re.fullmatch(r"[A-Za-z0-9_/-][A-Za-z0-9_./-]*\.(jsonl|csv|csv\.gz)", path)
        and not path.startswith("/")
        and ".." not in path
        and "//" not in path,
        "unsafe extension path",
    )


def extension_inputs(specs, public):
    listed = unique(public["datasets"], "repo_id")
    projects = unique(public["github_projects"], "project")
    candidates = {(x["project"], x["path"]): x for x in public["github_candidates"]}
    inputs = {}
    for spec in specs:
        provider, key, rev = spec["provider"], spec["repo_id"], spec["revision"]
        require(
            dc.NAME.fullmatch(key) and spec["terms"] and spec["configurations"],
            "incomplete release",
        )
        if provider == "hub":
            require(dc.SHA.fullmatch(rev), "invalid release")
            uc.eligible(spec, listed[key])
            base = f"{dc.HF}/datasets/{key}/resolve/{rev}/"
        else:
            require(
                provider == "github"
                and dc.GITHUB_OID.fullmatch(rev)
                and projects[key]["status"] == "scanned",
                "invalid GitHub project",
            )
            base = f"{dc.GH}/repos/{key}/contents/"
        for cfg in spec["configurations"]:
            name = f"estate.{spec['schema']}.{cfg['name']}"
            require(
                re.fullmatch(r"estate\.[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*", name)
                and name not in inputs
                and cfg["files"],
                "invalid extension name",
            )
            rows = []
            for f in cfg["files"]:
                path = f["path"]
                checked_file(path)
                require(
                    re.fullmatch("[0-9a-f]{64}", f["sha256"])
                    and type(f["rows"]) is int
                    and f["rows"] > 0,
                    "invalid file pin",
                )
                url = base + path
                if provider == "github":
                    require(
                        candidates[key, path]["blob"] == f["blob"]
                        and candidates[key, path]["kind"] == "table_candidate",
                        "GitHub blob changed",
                    )
                    url += f"?ref={rev}"
                rows.append(
                    {
                        "provider": provider,
                        "repo_id": key,
                        "revision": rev,
                        "logical_name": name,
                        "path": path,
                        "sha256": f["sha256"],
                        "rows": f["rows"],
                        "url": url,
                        "terms": spec["terms"],
                        "notice": spec["notice"],
                    }
                )
            inputs[name] = rows
    unique([f for files in inputs.values() for f in files], "url")
    return inputs


def extra_table(db, root, name, files):
    paths = [uc.fetch(root / "cache", f) for f in files]
    if all(f["path"].endswith(".jsonl") for f in files):
        # Keep nested values intact. No evaluation of stored examples or tool calls.
        keys = set()
        for path, f in zip(paths, files, strict=True):
            lines = Path(path).read_bytes().splitlines()
            require(len(lines) == f["rows"], "JSONL row count drift")
            for line in lines:
                record = json.loads(line)
                require(isinstance(record, dict), "expected JSON object")
                keys.update(record)
        require(
            all(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*", k) for k in keys), "unsupported JSON field"
        )
        projection = ", ".join(
            f"""json_extract_string(json, '$.{k}') AS "{k}" """ for k in sorted(keys)
        )
        rel = db.sql(
            "SELECT " + projection + " FROM read_json_objects(?,format='newline_delimited')",
            params=[paths],
        )
    else:
        zipped = files[0]["path"].endswith(".gz")
        require(
            all(f["path"].endswith(".csv.gz" if zipped else ".csv") for f in files),
            "mixed file formats",
        )
        # Retain leading zeroes in Census geography codes.
        rel = db.read_csv(
            paths, header=True, all_varchar=True, compression="gzip" if zipped else "none"
        )
        counts = db.sql(
            "SELECT filename, count(*) FROM read_csv(?,header=true,all_varchar=true,filename=true,compression=?) GROUP BY filename",
            params=[paths, "gzip" if zipped else "none"],
        ).fetchall()
        require(
            dict(counts) == {p: f["rows"] for p, f in zip(paths, files, strict=True)},
            "CSV part count drift",
        )
    props = {k: files[0][k] for k in ("repo_id", "revision", "provider", "terms")}
    props["input_digest"] = sha256(encode(files)).hexdigest()
    return uc.stage(db, root / "tables", name, rel, props, sum(f["rows"] for f in files))


def metadata(db, root, name, rows):
    require(rows, "empty metadata")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        path = Path(tmp) / "metadata.json"
        dc.save(path, rows)
        rel = db.read_json(
            str(path),
            columns={
                k: ("BIGINT" if isinstance(v, int) else "VARCHAR")
                for k, v in sorted(rows[0].items())
            },
        )
        return uc.stage(
            db,
            root / "tables",
            "estate.governance." + name,
            rel,
            {"scope": "owner only"},
            len(rows),
        )


def prepare(db, root, data):
    public = data["public"]
    pilot = json.loads(dc.PROFILE.read_bytes())
    extra = extension_inputs(json.loads(EXTENSIONS.read_bytes()), public)
    plans = uc.build(db, root, public, pilot)
    sources = [
        {
            "provider": "hub",
            "repo_id": f["repo_id"],
            "revision": f["revision"],
            "logical_name": f["logical_name"],
            "path": f["path"],
            "sha256": f["sha256"],
            "url": f["url"],
            "terms": "Reviewed pilot files only, source terms apply",
            "notice": "README.md",
        }
        for f in uc.describe_profile(pilot, public)
    ]
    for name, files in extra.items():
        plans.append(extra_table(db, root, name, files))
        sources.extend({k: v for k, v in f.items() if k != "rows"} for f in files)
    assets = estate.assets(data, sources)
    candidates = [dict(c, access=data["repos"][c["project"]]["access"]) for c in data["candidates"]]
    for name, rows in (("assets", assets), ("candidates", candidates), ("sources", sources)):
        plans.append(metadata(db, root, name, rows))
    unique([p["properties"] for p in plans], "logical_name")
    unique(plans, "storage_location")
    unique(sources, "url")
    counts = {
        p: dict(Counter(r["access"] for r in assets if r["provider"] == p))
        for p in ("github", "hub")
    }
    counts.update(
        registry=dict(Counter(r["state"] for r in public["datasets"])),
        licence_unknown=dict(
            Counter(
                r["provider"] for r in assets if r["license_label"] in ("unknown", "NOASSERTION")
            )
        ),
        projects_by_status=dict(Counter(r["status"] for r in data["projects"])),
        decisions=dict(Counter(r["decision"] for r in assets)),
        candidates=dict(Counter(c["access"] for c in candidates)),
        files=len(sources),
        analytical_tables=len({s["logical_name"] for s in sources}),
        queryable_sources=sum(r["analytical_tables"] > 0 for r in assets),
        rows=sum(
            int(p["properties"]["rows"])
            for p in plans
            if ".governance." not in p["properties"]["logical_name"]
        ),
    )
    return plans, counts, assets


def commit(db, root, plans, counts, assets, observed):
    digest = sha256(encode(plans)).hexdigest()
    receipt = {
        "plan_digest": digest,
        "coverage": counts,
        "hub_observed": observed,
        "tables": [
            {
                "logical": p["properties"]["logical_name"],
                "table": p["name"],
                "sha256": p["properties"]["sha256"],
                "rows": p["properties"]["rows"],
            }
            for p in plans
        ],
    }
    last = root / "receipt.json"
    previous = []
    if last.exists():
        key = json.loads(last.read_bytes())["plan_digest"]
        require(re.fullmatch("[0-9a-f]{64}", key), "unexpected plan")
        previous = json.loads((root / "reports" / (key + ".json")).read_bytes())["assets"]
    receipt["changes"] = estate.changes(previous, assets)
    receipt["initial"] = uc.register(db, plans)
    receipt["replay"] = uc.register(db, plans)
    require(receipt["replay"]["created"] == 0, "non-idempotent replay")
    estate.check_time(observed, 1800)
    receipt["verified_at"] = estate.now().isoformat()
    dc.save(root / "plans" / (digest + ".json"), plans)
    dc.save(root / "reports" / (digest + ".json"), {"receipt": receipt, "assets": assets})
    dc.save(root / "receipt.json", receipt)
    print(json.dumps({"coverage": counts, "changes": receipt["changes"]}))


def verify(db, root):
    receipt = json.loads((root / "receipt.json").read_bytes())
    estate.check_time(receipt["hub_observed"], 36 * 3600)
    query.attach(db, root)
    counts = receipt["coverage"]
    for provider in ("hub", "github"):
        observed = dict(
            db.execute(
                "select access, count(*) from estate.governance.assets where provider = ? group by access",
                [provider],
            ).fetchall()
        )
        require(observed == counts[provider], "access tally drift")
    for sql, expected in [
        (
            "SELECT count(*) FROM estate.governance.assets WHERE access <> 'public' AND analytical_tables > 0",
            0,
        ),
        ("SELECT count(*) FROM estate.governance.sources", counts["files"]),
        (
            "SELECT count(DISTINCT logical_name) FROM estate.governance.sources",
            counts["analytical_tables"],
        ),
        (
            "SELECT count(*) FROM estate.governance.sources s ANTI JOIN estate.governance.assets a USING(provider,repo_id)",
            0,
        ),
        ("SELECT count(*) FROM estate.governance.candidates", sum(counts["candidates"].values())),
    ]:
        require(db.execute(sql).fetchall()[0][0] == expected, "estate coverage drift")
    for item in receipt["tables"]:
        name = ".".join(query.identifier(s) for s in item["logical"].split("."))
        require(
            db.sql("SELECT count(*) FROM " + name).fetchall()[0][0] == int(item["rows"]),
            "count changed",
        )
    print(
        json.dumps(
            {
                "verified": receipt["verified_at"],
                "tables": len(receipt["tables"]),
                "coverage": receipt["coverage"],
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=["refresh", "query", "verify"])
    parser.add_argument("sql", nargs="?")
    args = parser.parse_args()
    root = args.root.resolve()
    require(
        not os.environ.get("CI")
        and not os.environ.get("GITHUB_ACTIONS")
        and not root.is_relative_to(dc.PROFILE.parents[1])
        and root.stat().st_uid == os.getuid()
        and root.stat().st_mode & 0o077 == 0,
        "private operator workspace required",
    )
    uc.API = OWNER_API
    import duckdb

    with (root / "refresh.lock").open("a") as lock, duckdb.connect(config={"threads": 1}) as db:
        if args.mode == "refresh":
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            dc.save(root / "refresh.pending", {"started": estate.now().isoformat()})
            uc.authenticate()
            data, observed = estate.collect(root)
            plans, counts, assets = prepare(db, root, data)
            estate.confirm(data)
            commit(db, root, plans, counts, assets, observed)
            (root / "refresh.pending").unlink()
            return
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        require(not (root / "refresh.pending").exists(), "refresh incomplete or held")
        if args.mode == "verify":
            verify(db, root)
        else:
            require(args.sql, "supply trusted local SQL")
            estate.check_time(
                json.loads((root / "receipt.json").read_bytes())["hub_observed"], 36 * 3600
            )
            query.attach(db, root)
            db.sql(args.sql).show()


if __name__ == "__main__":
    main()
