"""Stage reviewed public snapshots, then optionally register them in local Unity Catalog."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, build_opener

import dataset_catalogue as dc
from dataset_catalogue import encode, require

API = "http://127.0.0.1:18080/api/2.1/unity-catalog/"
MARKER = {"managed_by": "edithatogo.dataset_catalogue.v1"}


def eligible(spec, row):
    require(
        row["state"] == "listed"
        and row["access"] == "public"
        and row["revision"] == spec["revision"]
        and row["repo_id"] == spec["repo_id"]
        and sha256(encode(row)).hexdigest() == spec.get("registry_binding"),
        "pilot held until registry, access and pinned release agree",
    )


def checked_path(path):
    require(
        re.fullmatch(r"[a-zA-Z0-9_][-a-zA-Z0-9_./]*\.(parquet|jsonl)", path)
        and ".." not in path
        and "//" not in path,
        "invalid source path",
    )
    return path


def verify(path, digest):
    require(
        not path.is_symlink()
        and path.is_file()
        and sha256(path.read_bytes()).hexdigest() == digest,
        "digest mismatch",
    )


def fetch(root, source):
    """Cache by digest. A corrupt existing object is a hard error."""
    path = root / source["sha256"]
    if not path.exists():
        accept = (
            "application/vnd.github.raw+json"
            if source["url"].startswith(dc.GH + "/")
            else "application/octet-stream"
        )
        data = dc.get(source["url"], accept=accept)[0]
        require(sha256(data).hexdigest() == source["sha256"], "source digest mismatch")
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as handle:
            handle.write(data)
        Path(handle.name).replace(path)
    verify(path, source["sha256"])
    return str(path)


def column(position, name, dtype):
    """Map the subset actually exercised by the pinned files to UC and Spark types."""
    types = {
        "BIGINT": ("LONG", "bigint", "long"),
        "INTEGER": ("INT", "int", "integer"),
        "SMALLINT": ("SHORT", "smallint", "short"),
        "DOUBLE": ("DOUBLE", "double", "double"),
        "VARCHAR": ("STRING", "string", "string"),
        "DATE": ("DATE", "date", "date"),
        "TIMESTAMP WITH TIME ZONE": ("TIMESTAMP", "timestamp", "timestamp"),
        "VARCHAR[]": (
            "ARRAY",
            "array<string>",
            {"type": "array", "elementType": "string", "containsNull": True},
        ),
    }
    decimal = re.fullmatch(r"DECIMAL\((\d+),(\d+)\)", dtype)
    if decimal:
        kind, text, spark = "DECIMAL", dtype.lower(), dtype.lower()
    else:
        require(dtype in types, f"unsupported column type {dtype}")
        kind, text, spark = types[dtype]
    field = {"name": name, "type": spark, "nullable": True, "metadata": {}}
    out = {
        "name": name,
        "type_name": kind,
        "type_text": text,
        "type_json": json.dumps(field),
        "position": position,
        "nullable": True,
    }
    if decimal:
        out.update(type_precision=int(decimal[1]), type_scale=int(decimal[2]))
    return out


def request(path, data=None, *, auth=True):
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + os.environ["UC_TOKEN"]
    req = Request(
        API + path, encode(data) if data is not None else None, headers=headers
    )
    try:
        with build_opener(dc.NoRedirect()).open(req, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code == 404 and data is None:
            return None
        raise


def ensure(call, resource, name, body):
    path = resource + "/" + name
    current = call(path)
    created = current is None
    if created:
        call(resource, body)
        current = call(path)
    require(current is not None, "UC object not readable after registration")
    for field in (
        "name",
        "catalog_name",
        "schema_name",
        "table_type",
        "data_source_format",
        "storage_location",
    ):
        if field in body:
            require(
                current.get(field) == body[field], f"UC {field} conflict for {name}"
            )
    properties = current.get("properties") or {}
    require(
        all(properties.get(k) == v for k, v in body["properties"].items()),
        f"UC property conflict for {name}",
    )
    if "columns" in body:

        def signature(cols):
            return [
                (
                    x["name"],
                    x["position"],
                    x["type_name"],
                    x["type_text"],
                    x["nullable"],
                )
                for x in cols
            ]

        require(
            signature(current["columns"]) == signature(body["columns"]),
            f"UC schema conflict for {name}",
        )
    return created


def authenticate():
    try:
        request("catalogs", auth=False)
    except HTTPError as exc:
        if exc.code not in (401, 403):
            raise
    else:
        raise ValueError("refusing a server that does not enforce authentication")
    require(request("catalogs") is not None, "UC unavailable")


def describe_profile(specs, discovery):
    live = dc.unique(discovery["datasets"], "repo_id")
    projects = dc.unique(discovery["github_projects"], "project")
    lineage = []
    require(specs, "empty pilot")
    dc.unique(specs, "repo_id")
    names = set()
    for spec in specs:
        key, revision = spec["repo_id"], spec["revision"]
        require(dc.NAME.fullmatch(key) and dc.SHA.fullmatch(revision), "invalid pin")
        eligible(spec, live[key])
        project = projects[spec["project"]]
        require(project["status"] == "scanned", "project unavailable")
        for config in spec["configurations"]:
            name = ".".join((spec["catalog"], spec["schema"], config["name"]))
            require(
                all(
                    re.fullmatch("[a-z][a-z0-9_]*", part)
                    for part in (spec["catalog"], spec["schema"], config["name"])
                ),
                "invalid logical name",
            )
            require(
                name not in names and config["files"],
                "duplicate or empty configuration",
            )
            names.add(name)
            for file in config["files"]:
                path = checked_path(file["path"])
                require(re.fullmatch("[0-9a-f]{64}", file["sha256"]), "missing digest")
                lineage.append(
                    {
                        "logical_name": name,
                        "repo_id": key,
                        "revision": revision,
                        "configuration": config["name"],
                        "path": path,
                        "sha256": file["sha256"],
                        "project": spec["project"],
                        "observed_commit": project["commit"],
                        "url": f"{dc.HF}/datasets/{key}/resolve/{revision}/{path}",
                    }
                )
    dc.unique(lineage, "url")
    require(lineage, "missing pilot files")
    return lineage


def stage(db, tables, logical, relation, props, expected):
    """Write a new directory per immutable export. Never replace a registered file."""
    cat, schema, name = logical.split(".")
    require(
        relation.shape[0] == expected and expected > 0, f"row count drift for {logical}"
    )
    root = tables / cat / schema / name
    root.mkdir(exist_ok=True, parents=True, mode=0o755)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        export = Path(tmp) / "data.parquet"
        relation.write_parquet(str(export), compression="zstd")
        digest = sha256(export.read_bytes()).hexdigest()
        version = sha256(encode([props, digest])).hexdigest()[:16]
        folder = root / version
        path = folder / "data.parquet"
        if not folder.exists():
            folder.mkdir()
            export.replace(path)
        require(
            not folder.is_symlink() and list(folder.iterdir()) == [path],
            "unexpected table contents",
        )
        verify(path, digest)
    view = db.read_parquet(str(path))
    columns = [
        column(i, n, str(t))
        for i, (n, t) in enumerate(zip(view.columns, view.types, strict=True))
    ]
    require(relation.columns == view.columns, "column names changed")
    require(
        [str(t) for t in relation.types] == [str(t) for t in view.types],
        "column type drift",
    )
    # Both directions include duplicate multiplicities. Identical counts alone are insufficient.
    relation.create_view("original", replace=True)
    view.create_view("exported", replace=True)
    diff = db.sql("""(FROM original EXCEPT ALL FROM exported)
                     UNION ALL (FROM exported EXCEPT ALL FROM original) LIMIT 1""").fetchall()
    require(not diff, f"value drift for {logical}")
    return {
        "catalog_name": cat,
        "schema_name": schema,
        "name": f"{name}__{version}",
        "table_type": "EXTERNAL",
        "data_source_format": "PARQUET",
        "storage_location": folder.as_uri(),
        "columns": columns,
        "properties": {
            **MARKER,
            **props,
            "sha256": digest,
            "logical_name": logical,
            "rows": str(expected),
        },
    }


def build(db, work, discovery, specs):
    lineage = describe_profile(specs, discovery)
    cache, tables = work / "cache", work / "tables"
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        files = dict(
            zip(
                [s["url"] for s in lineage],
                pool.map(lambda s: fetch(cache, s), lineage),
                strict=True,
            )
        )
    plans = []
    for spec in specs:
        for config in spec["configurations"]:
            name = ".".join((spec["catalog"], spec["schema"], config["name"]))
            selected = [s for s in lineage if s["logical_name"] == name]
            paths = [files[s["url"]] for s in selected]
            if all(s["path"].endswith(".parquet") for s in selected):
                relation = db.read_parquet(paths, hive_partitioning=False)
            else:
                require(
                    all(s["path"].endswith(".jsonl") for s in selected), "mixed formats"
                )
                relation = db.read_json(
                    paths, format="newline_delimited", sample_size=-1
                )
                # Keep entirely null JSON fields as nullable strings across Parquet readers.
                if any(str(t) == '"NULL"' for t in relation.types):
                    relation = relation.project(
                        ", ".join(
                            (
                                "CAST({0} AS VARCHAR) AS {0}"
                                if str(t) == '"NULL"'
                                else "{0}"
                            ).format('"' + n.replace('"', '""') + '"')
                            for n, t in zip(
                                relation.columns, relation.types, strict=True
                            )
                        )
                    )
            props = {
                "repo_id": spec["repo_id"],
                "revision": spec["revision"],
                "configuration": config["name"],
                "input_digest": sha256(encode(config["files"])).hexdigest(),
                "scope": "local analytical pilot, source terms apply",
            }
            plans.append(stage(db, tables, name, relation, props, config["rows"]))
    for table in ("datasets", "github_projects", "github_candidates", "lineage"):
        rows = lineage if table == "lineage" else discovery[table]
        require(rows, "empty metadata projection")
        path = work / (table + ".json")
        dc.save(path, rows)
        rel = db.read_json(
            str(path),
            columns={
                key: ("BIGINT" if isinstance(val, int) else "VARCHAR")
                for key, val in rows[0].items()
            },
        )
        plans.append(
            stage(
                db,
                tables,
                "research.governance." + table,
                rel,
                {
                    "registry_revision": discovery["registry_revision"],
                    "registry_sha256": discovery["registry_sha256"],
                },
                len(rows),
            )
        )
    dc.unique(plans, "storage_location")
    return plans


def readback(db, plan, *, catalogue):
    """Resolve a verified local directory. The server cannot choose an arbitrary client path."""
    name = ".".join(plan[k] for k in ("catalog_name", "schema_name", "name"))
    start = perf_counter()
    live = request("tables/" + name) if catalogue else plan
    require(
        live
        and live["storage_location"] == plan["storage_location"]
        and live["properties"]["sha256"] == plan["properties"]["sha256"],
        "unexpected UC target",
    )
    from urllib.parse import unquote, urlsplit

    folder = Path(unquote(urlsplit(live["storage_location"]).path))
    path = folder / "data.parquet"
    verify(path, plan["properties"]["sha256"])
    stats = db.execute(
        "SELECT count(*), bit_xor(hash(t)) FROM read_parquet(?) t", [str(path)]
    ).fetchall()[0]
    require(stats[0] == int(plan["properties"]["rows"]), "readback count mismatch")
    return stats, (perf_counter() - start) * 1000


def register(db, plans):
    authenticate()
    catalogs, schemas = set(), set()
    created = 0
    direct_ms = uc_ms = 0.0
    for plan in plans:
        cat, schema = plan["catalog_name"], plan["schema_name"]
        parent = cat + "." + schema
        if cat not in catalogs:
            created += ensure(
                request, "catalogs", cat, {"name": cat, "properties": MARKER}
            )
            catalogs.add(cat)
        if parent not in schemas:
            created += ensure(
                request,
                "schemas",
                parent,
                {"name": schema, "catalog_name": cat, "properties": MARKER},
            )
            schemas.add(parent)
        created += ensure(request, "tables", parent + "." + plan["name"], plan)
        direct, latency = readback(db, plan, catalogue=False)
        direct_ms += latency
        via_uc, latency = readback(db, plan, catalogue=True)
        uc_ms += latency
        require(direct == via_uc, "query mismatch")
    return {
        "created": created,
        "compared": len(plans),
        "direct_ms": round(direct_ms, 2),
        "uc_resolved_ms": round(uc_ms, 2),
        "anonymous_denied": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workdir", type=Path)
    parser.add_argument(
        "--register", action="store_true", help="register with authenticated local UC"
    )
    args = parser.parse_args()
    import duckdb

    root = args.workdir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(config={"threads": 1}) as db:
        observed = dc.discover()
        dc.save(root / "discovery.json", observed)
        require(
            not any(
                x["status"].startswith("unknown") for x in observed["github_projects"]
            ),
            "incomplete GitHub discovery",
        )
        specs = json.loads(dc.PROFILE.read_text())
        plans = build(db, root, observed, specs)
        result = {
            "duckdb": duckdb.__version__,
            "registry": observed["registry_revision"],
            "inventory": {
                k: len(v) for k, v in observed.items() if isinstance(v, list)
            },
            "missing": sum(i["state"] == "missing" for i in observed["datasets"]),
            "held": sum(i["state"] == "held" for i in observed["datasets"]),
            "tables": [
                {
                    "logical": t["properties"]["logical_name"],
                    "table": t["name"],
                    "rows": t["properties"]["rows"],
                    "sha256": t["properties"]["sha256"],
                }
                for t in plans
            ],
        }
        if args.register:
            fresh = dc.reconcile(dc.hub_inventory(), [], set())
            require(
                [(i["repo_id"], i["revision"], i["access"]) for i in fresh]
                == [
                    (i["repo_id"], i["revision"], i["access"])
                    for i in observed["datasets"]
                ],
                "Hub changed during staging",
            )
            result["initial"] = register(db, plans)
            result["replay"] = register(db, plans)
            require(result["replay"]["created"] == 0, "replay created resources")
        result["plan_digest"] = sha256(encode(plans)).hexdigest()
        dc.save(root / "plans" / (result["plan_digest"] + ".json"), plans)
        dc.save(root / ("receipt.json" if args.register else "staged.json"), result)
        print(json.dumps({k: v for k, v in result.items() if k != "tables"}))


if __name__ == "__main__":
    main()
