"""Resolve a verified pilot receipt into logical DuckDB views for local SQL."""

from __future__ import annotations

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote, urlsplit

from catalogue_unity import authenticate, request, verify
from dataset_catalogue import require


def identifier(value):
    return '"' + value.replace('"', '""') + '"'


def attach(db, root):
    """Only expose a complete successful refresh and locally verified table files."""
    receipt = json.loads((root / "receipt.json").read_bytes())
    digest = receipt["plan_digest"]
    require(re.fullmatch("[a-f0-9]{64}", digest), "unknown registration plan")
    raw = (root / "plans" / (digest + ".json")).read_bytes()
    require(sha256(raw).hexdigest() == digest, "registration plan changed")
    plans = json.loads(raw)
    require(
        receipt.get("replay", {}).get("compared") == len(plans) > 0,
        "missing verified receipt",
    )
    authenticate()
    catalogs = set()
    for plan, item in zip(plans, receipt["tables"], strict=True):
        cat, schema, table = item["logical"].split(".")
        full = ".".join([cat, schema, item["table"]])
        live = request("tables/" + full)
        require(
            live
            and live["storage_location"] == plan["storage_location"]
            and live["properties"]["sha256"] == item["sha256"]
            and live["properties"]["logical_name"] == item["logical"],
            f"stale table binding for {full}",
        )
        url = urlsplit(live["storage_location"])
        file = (Path(unquote(url.path)) / "data.parquet").resolve()
        require(
            url.scheme == "file" and file.is_relative_to(root / "tables"),
            "unexpected table path",
        )
        verify(file, item["sha256"])
        if cat not in catalogs:
            db.execute(f"ATTACH ':memory:' AS {identifier(cat)}")
            catalogs.add(cat)
        parent = identifier(cat) + "." + identifier(schema)
        db.execute("CREATE SCHEMA IF NOT EXISTS " + parent)
        sql_path = str(file).replace("'", "''")
        db.execute(
            f"CREATE VIEW {parent}.{identifier(table)} AS SELECT * FROM read_parquet('{sql_path}')"
        )


if __name__ == "__main__":
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workdir", type=Path)
    parser.add_argument("sql")
    args = parser.parse_args()
    with duckdb.connect() as db:
        attach(db, args.workdir.resolve())
        db.sql(args.sql).show()
