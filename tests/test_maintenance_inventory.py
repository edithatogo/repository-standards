"""ID, completeness, effective defaults and Git-object boundaries."""
import base64
from copy import deepcopy
import unittest
from unittest.mock import patch

import maintenance_inventory as inventory
from test_maintenance_adoption import tree


def row(repo="edithatogo/paper", number=11):
    return {"id": number, "full_name": repo, "owner": {"id": inventory.OWNER_ID, "login": inventory.OWNER},
            "private": False, "fork": False, "archived": False, "disabled": False, "visibility": "public",
            "default_branch": "main", "has_pull_requests": True}


def registry_entry():
    return {"repository": "edithatogo/paper", "repository_id": 11, "profile": "documentation",
            "visibility": "public", "default_branch": "main", "maintenance_tier": "maintained",
            "canonical_status": "canonical", "support_status": "active", "sole_developer": True,
            "mandatory_human_approvals": 0}


def provider(files, meta=None, revision="b"*40, tree_id="c"*40):
    meta = meta or row()
    prefix = "/repos/" + meta["full_name"]
    items = tree(files)
    routes = {prefix: meta, prefix + "/branches/main": {"name": "main", "protected": True,
              "commit": {"sha": revision, "commit": {"tree": {"sha": tree_id}}}},
              prefix + "/git/trees/" + tree_id + "?recursive=1": {"sha": tree_id, "tree": items, "truncated": False}}
    for item in items:
        raw = files[item["path"]]
        item["size"] = len(raw)
        routes[prefix + "/git/blobs/" + item["sha"]] = {
            "encoding": "base64", "content": base64.b64encode(raw).decode(), "sha": item["sha"]}
    return routes


class PublicTests(unittest.TestCase):
    def test_received_history_uses_native_registry_capacity(self):
        import json
        import maintenance_capabilities as mc
        import work_packages as wp

        manifest_path = "conductor/work-packages.json"
        directory = "conductor/work-packages"
        declaration = {"schema_version": 1, "repository": "edithatogo/paper",
                       "packages_dir": directory}
        records = []
        for index in range(101):
            record = {
                "id": f"WP-{index:03}", "objective": "Preserved delivery",
                "status": "received", "milestones": ["T00.context"],
                "integrator": "root", "branch": f"history/{index}",
                "pull_request": index + 1, "acceptance": ["Accepted"],
                "context": ["README.md"],
                "writers": [{"owner": "root", "paths": ["README.md"]}],
                "evidence": [
                    {"kind": kind, "path": "receipt.json",
                     "sha256": "a" * 64, "source_sha": "b" * 40}
                    for kind in ("acceptance", "receiving")
                ],
                "exclusions": [],
            }
            records.append(record)
        records[-1]["status"] = "active"
        expected = {"schema_version": 1, "repository": "edithatogo/paper",
                    "packages": records}
        def receive(rows):
            files = {manifest_path: json.dumps(declaration).encode()}
            for record in rows:
                files[f"{directory}/{record['id']}.json"] = json.dumps(record).encode()
            routes = provider(files)
            snapshot = inventory.Snapshot("edithatogo/paper", 11, "main",
                                          "b" * 40, "c" * 40, tree(files), {}, True, {})
            for item in snapshot.items:
                item["size"] = len(files[item["path"]])
            approved = {"path": manifest_path,
                        "manifest_sha256": mc.digest(dict(expected, packages=rows))}
            return inventory.packages(routes.__getitem__, snapshot, approved)
        self.assertEqual(receive(records), records)
        with patch.object(wp, "MAX_RETAINED_PACKAGES", 100):
            with self.assertRaises(ValueError):
                receive(records)
        with patch.object(wp, "MAX_REGISTRY_BYTES", 1):
            with self.assertRaises(ValueError):
                receive(records)
        for record in records:
            record["status"] = "planned"
        with self.assertRaises(ValueError):
            receive(records)

    def test_pr_disabled_or_ambiguous_is_inventory_only(self):
        for flag in (False, 1, None):
            self.assertEqual(inventory.eligibility(dict(row(), has_pull_requests=flag), registry_entry(),
                                                   complete=True), "out_of_scope")

    def test_unregistered_is_not_authority(self):
        second = row("edithatogo/new", 12)
        def get(path):
            if path.endswith("edithatogo"):
                return {"login": "edithatogo", "id": inventory.OWNER_ID, "public_repos": 2}
            return [row(), second]
        scope, states = inventory.discover(get, [registry_entry()])
        self.assertTrue(scope["discovery_complete"])
        self.assertEqual(states, {"edithatogo/paper": "eligible", "edithatogo/new": "propose_registry_classification"})
        second["private"] = True
        scope, states = inventory.discover(get, [registry_entry()])
        self.assertFalse(scope["discovery_complete"])
        self.assertEqual(states, {"edithatogo/paper": "incomplete_inventory"})

    def test_donors_and_identity_mismatches(self):
        for changes in [{"private": True}, {"archived": True}, {"disabled": True}, {"fork": True},
                        {"default_branch": "other"}, {"id": 12}, {"owner": {"login": "edithatogo", "id": 12}}]:
            self.assertNotEqual(inventory.eligibility({**row(), **changes}, registry_entry(), complete=True), "eligible")
        for changes in [{"canonical_status": "superseded"}, {"maintenance_tier": "review_required"},
                        {"repository_id": None}, {"visibility": "private"}]:
            self.assertNotEqual(inventory.eligibility(row(), {**registry_entry(), **changes}, complete=True), "eligible")

    def test_default_community_is_not_a_local_missing_file(self):
        defaults = provider({"SECURITY.md": b"Security policy and vulnerability disclosure."},
                            row(inventory.DEFAULTS, inventory.DEFAULTS_ID))
        snapshot = inventory.source(defaults.__getitem__, inventory.DEFAULTS, inventory.DEFAULTS_ID, "main", defaults=True)
        routes = provider({"README.md": b"# Project\n", "LICENSE": b"MIT\n"})
        target = inventory.inspect_target(routes.__getitem__, registry_entry(), snapshot)
        self.assertEqual(target.community["security"]["source"], "inherited")
        self.assertEqual(target.community["license"]["source"], "local")
        for key, change in [("/git/trees/", {"truncated": True}), ("/git/blobs/", {"content": "eA=="})]:
            bad = deepcopy(routes)
            next(v for k, v in bad.items() if key in k).update(change)
            with self.assertRaises(ValueError):
                inventory.inspect_target(bad.__getitem__, registry_entry(), snapshot)
