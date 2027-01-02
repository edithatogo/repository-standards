"""Read two public UC tables and build CKAN records from reviewed fields only."""

from __future__ import annotations

import json
import re
from hashlib import sha256

import catalogue_estate as estate
import catalogue_external_metadata as external
import catalogue_unity as uc
import dataset_catalogue as dc
from dataset_catalogue import encode, require, unique

POLICY = dc.PROFILE.with_name("ckan-publications.json")
DATASETS = "research.governance.datasets"
PROJECTS = "research.governance.github_projects"
BINDING = ("repo_id", "family", "role", "canonical", "github", "rights")


def binding(row):
    return sha256(encode({k: row[k] for k in BINDING})).hexdigest()


def policy():
    """Refuse ambiguous or malformed approvals before any CKAN updates."""

    def distinct(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate policy key")
        return result

    approvals = json.loads(POLICY.read_bytes(), object_pairs_hook=distinct)
    require(set(approvals) == {"hub", "github"}, "invalid providers")
    for provider, records in approvals.items():
        fields = {"title", "metadata_sha256"}
        if provider == "github":
            fields |= {"logical", "revision", "notice"}
        for key, record in records.items():
            require(
                dc.NAME.fullmatch(key)
                and set(record) == fields
                and re.fullmatch("[0-9a-f]{64}", record["metadata_sha256"])
                and 1 <= len(record["title"]) <= 150
                and record["title"].isprintable(),
                "invalid review",
            )
            if provider == "github":
                require(
                    re.fullmatch(r"estate\.[a-z0-9_]+\.[a-z0-9_]+", record["logical"])
                    and dc.GITHUB_OID.fullmatch(record["revision"])
                    and re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.md", record["notice"]),
                    "invalid GitHub reference",
                )
    return approvals


def plans(root):
    require(not (root / "refresh.pending").exists(), "owner refresh incomplete")
    receipt = json.loads((root / "receipt.json").read_bytes())
    estate.check_time(receipt["hub_observed"], 36 * 3600)
    estate.check_time(receipt["verified_at"], 36 * 3600)
    digest = receipt["plan_digest"]
    require(re.fullmatch("[a-f0-9]{64}", digest), "invalid receipt")
    raw = (root / "plans" / (digest + ".json")).read_bytes()
    require(sha256(raw).hexdigest() == digest, "owner plan changed")
    plan = json.loads(raw)
    require(receipt["replay"]["created"] == 0 and len(plan) > 0, "unverified replay")
    for key in ("initial", "replay"):
        require(
            receipt[key]["compared"] == len(plan) and receipt[key]["anonymous_denied"] is True,
            "incomplete UC verification",
        )
    result = {}
    for item, table in zip(plan, receipt["tables"], strict=True):
        props = item["properties"]
        logical = props["logical_name"]
        require(
            logical not in result
            and table
            == {
                "logical": logical,
                "table": item["name"],
                "sha256": props["sha256"],
                "rows": props["rows"],
            },
            "receipt and plan differ",
        )
        result[logical] = item
    return result


def registered(plan, logical):
    cat, schema, name = logical.split(".")
    require(
        plan["catalog_name"] == cat
        and plan["schema_name"] == schema
        and plan["properties"]["logical_name"] == logical
        and plan["properties"]["managed_by"] == uc.MARKER["managed_by"]
        and plan["data_source_format"] == "PARQUET"
        and plan["table_type"] == "EXTERNAL"
        and re.fullmatch(re.escape(name) + "__[0-9a-f]{16}", plan["name"]),
        "unexpected UC name",
    )
    row = uc.request(f"tables/{cat}.{schema}." + plan["name"])
    require(
        row
        and all(
            row[k] == plan[k]
            for k in (
                "storage_location",
                "table_type",
                "data_source_format",
                "name",
                "catalog_name",
                "schema_name",
            )
        )
        and all(row["properties"].get(k) == v for k, v in plan["properties"].items()),
        "UC registration changed",
    )
    return row["properties"]


def public_table(db, root, index, logical):
    require(logical in (DATASETS, PROJECTS), "not a public governance table")
    plan = index[logical]
    props = registered(plan, logical)
    version = plan["name"].rsplit("__", 1)[1]
    folder = root.joinpath("tables", *logical.split("."), version)
    require(
        folder.resolve() == folder and folder.as_uri() == plan["storage_location"],
        "unexpected UC location",
    )
    path = folder / "data.parquet"
    uc.verify(path, props["sha256"])
    rows = db.read_parquet(str(path))
    fields = (
        (*BINDING, "access", "state", "revision") if logical == DATASETS else ("project", "status")
    )
    records = [dict(zip(fields, v, strict=True)) for v in rows.project(",".join(fields)).fetchall()]
    require(len(records) == int(props["rows"]), "incomplete public table")
    return records


def public_projects():
    # Use the anonymous account endpoint, never the operator's /user/repos.
    repos = dc.pages(dc.GH + "/user/15080672/repos?type=owner&per_page=100")
    require(
        repos
        and all(
            r["private"] is False
            and r["visibility"] == "public"
            and dc.NAME.fullmatch(r["full_name"])
            for r in repos
        ),
        "invalid public GitHub response",
    )
    return set(unique(repos, "full_name"))


def link(name, url, description):
    return {"name": name, "url": url, "description": description, "format": "HTML"}


def card(key, approval, provider, rev, description, tags, links, **extra):
    require(dc.NAME.fullmatch(key) and links, "unrecognised public identity")
    name = provider + "-" + key.split("/")[1].lower().replace(".", "-")
    require(re.fullmatch("[a-z0-9_-]{2,100}", name), "invalid CKAN name")
    labels = {"managed_by": "unity-catalog-public-v1", "Source ID": key, **extra}
    return {
        "name": name,
        "title": approval["title"],
        "version": rev,
        "license_id": "notspecified",
        "url": links[0]["url"],
        "resources": links,
        "notes": description,
        "tags": [{"name": tag} for tag in sorted(set(tags))],
        "extras": [{"key": k, "value": v} for k, v in labels.items()],
    }


def hub_cards(approvals, rows, live, projects):
    accepted = {}
    for key, decision in approvals.items():
        row, public = rows.get(key), live.get(key)
        if not row or not public:
            continue
        if (
            row["access"] == "public"
            and row["state"] == "listed"
            and public["private"] is False
            and public["gated"] is False
            and row["revision"] == public["sha"]
            and dc.SHA.fullmatch(row["revision"])
            and binding(row) == decision["metadata_sha256"]
        ):
            accepted[key] = row
    cards = []
    for key, row in accepted.items():
        canonical = row["canonical"]
        if canonical not in accepted or accepted[canonical]["canonical"] != canonical:
            continue
        rev = row["revision"]
        links = [
            link(
                "Hugging Face release",
                f"{dc.HF}/datasets/{key}/tree/{rev}",
                "View this revision, its dataset card and source terms on Hugging Face.",
            )
        ]
        if row["github"] in projects:
            links.append(
                link(
                    "GitHub project",
                    "https://github.com/" + row["github"],
                    "Visit the public project listed in the registry.",
                )
            )
        role = row["role"].replace("_", " ")
        text = f"{role.capitalize()} in the {row['family']} collection."
        if canonical != key:
            text += f" The registry points to {canonical} as the canonical dataset."
        if row["rights"] == "no_payload_published":
            text += " The source has published metadata only."
        elif row["rights"] in ("metadata_only", "source_rights_not_established_metadata_only"):
            text += " This entry is for discovery only. Source reuse rights require review."
        elif row["rights"] in ("synthetic_reviewed_fixtures", "apache-2.0-synthetic"):
            text += " This release contains synthetic examples."
        else:
            text += " Check the source terms before reusing any files."
        cards.append(
            card(
                key,
                approvals[key],
                "hf",
                rev,
                text,
                ["hugging-face", row["family"], row["role"].replace("_", "-")],
                links,
                Canonical=canonical,
                Collection=row["family"],
                Role=role,
            )
        )
    return cards


def project(
    approvals,
    datasets,
    projects,
    releases,
    live_hub,
    live_github,
    *,
    external_metadata=None,
):
    rows = unique(datasets, "repo_id")
    scanned = {
        key
        for key, p in unique(projects, "project").items()
        if p["status"] == "scanned" and key in live_github
    }
    cards = hub_cards(approvals["hub"], rows, unique(live_hub, "id"), scanned)
    for key, decision in approvals["github"].items():
        release = releases.get(decision["logical"])
        rev = decision["revision"]
        if (
            key not in scanned
            or not release
            or release.get("provider") != "github"
            or release["repo_id"] != key
            or release["revision"] != rev
            or sha256(encode(release)).hexdigest() != decision["metadata_sha256"]
        ):
            continue
        url = f"https://github.com/{key}/blob/{rev}/" + decision["notice"]
        cards.append(
            card(
                key,
                decision,
                "gh",
                rev,
                "A synthetic decision model for a health economics worked example. "
                "For local calculation only. No clinical inference or redistribution.",
                ["github", "health-economics", "synthetic"],
                [
                    link(
                        "Methods and equations", url, "Read the methodology at the reviewed commit."
                    )
                ],
                Collection="health-economics",
                Role="worked example",
            )
        )
    # Explicit offline canary input. The live snapshot does not supply this lane.
    if external_metadata is not None:
        records, decisions, observed = external_metadata
        cards.extend(external.cards(records, decisions, at=observed))
    unique(cards, "name")
    return sorted(cards, key=lambda c: c["name"])


def snapshot(root):
    import duckdb

    approvals = policy()
    index = plans(root)
    for key in ("registry_revision", "registry_sha256"):
        require(
            index[DATASETS]["properties"][key] == index[PROJECTS]["properties"][key],
            "mixed registry snapshots",
        )
    uc.authenticate()
    with duckdb.connect(config={"threads": 1}) as db:
        datasets = public_table(db, root, index, DATASETS)
        projects = public_table(db, root, index, PROJECTS)
    # GitHub-only releases need a registered binding, never a payload read.
    releases = {
        d["logical"]: registered(index[d["logical"]], d["logical"])
        for d in approvals["github"].values()
        if d["logical"] in index
    }
    public = dc.hub_inventory()
    registry = unique(public, "id")[dc.REGISTRY]
    require(
        registry["private"] is False
        and registry["gated"] is False
        and registry["sha"] == index[DATASETS]["properties"]["registry_revision"],
        "registry changed since owner verification",
    )
    return project(approvals, datasets, projects, releases, public, public_projects())
