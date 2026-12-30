"""Private CKAN CLI adapter. Only the projected public cards cross into this process."""

from __future__ import annotations

import json
import os
import secrets
import sys
from time import monotonic, sleep

ORG = "research-catalogue"
EDITOR = "catalogue-editor"
MARKER = "unity-catalog-public-v1"
FIELDS = ("name", "title", "notes", "version", "url", "license_id")
RESOURCE_FIELDS = ("name", "url", "format", "description")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def managed(row, org):
    return row.get("owner_org") == org and any(
        e["key"] == "managed_by" and e["value"] == MARKER for e in row.get("extras", [])
    )


def contents(row):
    """Compare only explicitly managed fields, independent of CKAN's generated IDs."""
    return (
        tuple(row.get(k) or "" for k in FIELDS),
        sorted(t["name"] for t in row["tags"]),
        sorted((e["key"], e["value"]) for e in row["extras"]),
        sorted(tuple(r.get(k) or "" for k in RESOURCE_FIELDS) for r in row["resources"]),
    )


def reconcile(call, org, cards, current):
    """Preflight every identity before any changes. Withdraw by making records private."""
    desired = {card["name"]: card for card in cards}
    require(len(desired) == len(cards), "duplicate publication")
    for card in cards:
        require(managed({**card, "owner_org": org}, org), "invalid marker")
    for name, row in current.items():
        if name in desired or not row["private"]:
            require(managed(row, org), "unmanaged record in dedicated portal")
    counts = {"withdrawn": 0, "created": 0, "updated": 0, "unchanged": 0}
    for name, row in current.items():
        if name not in desired and not row["private"]:
            call("package_patch", id=row["id"], private=True)
            counts["withdrawn"] += 1
    for name, card in desired.items():
        prev = current.get(name)
        if prev is None:
            call("package_create", owner_org=org, private=False, **card)
            counts["created"] += 1
        elif prev["private"] or contents(prev) != contents(card):
            old_ids = {r["name"]: r["id"] for r in prev["resources"]}
            resources = [
                dict(r, id=old_ids[r["name"]]) if r["name"] in old_ids else r
                for r in card["resources"]
            ]
            call(
                "package_update",
                id=prev["id"],
                owner_org=org,
                private=False,
                **{**card, "resources": resources},
            )
            counts["updated"] += 1
        else:
            counts["unchanged"] += 1
    return counts


def readback(call, cards, org):
    expected = {card["name"]: contents(card) for card in cards}
    deadline = monotonic() + 45
    while True:
        result = call("package_search", q="*:*", rows=1000, sort="name asc")
        if (
            result["count"] == len(expected)
            and {r["name"]: contents(r) for r in result["results"]} == expected
        ):
            break
        require(monotonic() < deadline, "search index differs from public projection")
        sleep(1)
    require(sorted(call("package_list")) == sorted(expected), "unexpected public identity")
    current = {}
    for name, fields in expected.items():
        row = call("package_show", id=name)
        require(
            not row["private"] and managed(row, org) and contents(row) == fields,
            "public package mismatch",
        )
        current[name] = row
    return current


def bootstrap(logic, model):
    """Provision this dedicated database once using CKAN's local site context."""
    site = logic.get_action("get_site_user")({"ignore_auth": True}, {})["name"]

    def provision(action, **kwargs):
        return logic.get_action(action)({"user": site, "ignore_auth": True}, kwargs)

    if not model.User.get(EDITOR):
        provision(
            "user_create",
            name=EDITOR,
            email="catalogue-editor@example.invalid",
            password=secrets.token_urlsafe(36),
            fullname="Catalogue editor",
        )
    if not model.Group.get(ORG):
        provision(
            "organization_create",
            name=ORG,
            title="Research Data Catalogue",
            description="Reviewed metadata for public research sources on Hugging Face and GitHub.",
        )
        provision("organization_member_create", id=ORG, username=EDITOR, role="editor")


def main():
    from ckan.cli.cli import CtxObject

    app = CtxObject(os.environ["CKAN_INI"]).app._wsgi_app
    from ckan import logic, model

    with app.test_request_context():
        if sys.argv[1] == "init":
            bootstrap(logic, model)
        editor = model.User.get(EDITOR)
        group = model.Group.get(ORG)
        require(
            editor
            and editor.state == "active"
            and not editor.sysadmin
            and group
            and group.is_organization,
            "missing editor or organization",
        )
        org = group.id

        def write(action, **kwargs):
            return logic.get_action(action)({"user": EDITOR}, kwargs)

        def read(action, **kwargs):
            return logic.get_action(action)({"user": ""}, kwargs)

        members = write("member_list", id=org, object_type="user")
        require(
            any(uid == editor.id and role.lower() == "editor" for uid, _, role in members),
            "organization editor required",
        )
        if sys.argv[1] == "init":
            print('CKAN_RESULT {"ready":true}')
            return
        require(sys.argv[1] == "sync", "unsupported operation")
        cards = json.load(sys.stdin)
        current = {
            row.name: write("package_show", id=row.id)
            for row in model.Session.query(model.Package).filter_by(state="active").all()
        }
        result = reconcile(write, org, cards, current)
        visible = readback(read, cards, org)
        replay = reconcile(write, org, cards, visible)
        require(
            replay["unchanged"] == len(cards)
            and not any(replay[k] for k in ("created", "updated", "withdrawn")),
            "publication not stable",
        )
        print(
            "CKAN_RESULT "
            + json.dumps({"counts": result, "compared": len(visible), "replay_writes": 0})
        )


if __name__ == "__main__":
    main()
