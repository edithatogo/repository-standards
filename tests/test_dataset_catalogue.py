"""Contract tests for the public dataset projection."""

import json
import unittest
from unittest.mock import patch

import dataset_catalogue as c


def hub(name="one", **fields):
    return dict(
        {"id": "edithatogo/" + name, "private": False, "gated": False, "sha": "a" * 40},
        **fields,
    )


def entry(name="one", **fields):
    key = "edithatogo/" + name
    return dict(
        {
            "repo_id": key,
            "canonical_repo_id": key,
            "access": "public",
            "role": "source_archive",
            "family": "test",
            "rights_status": "review",
        },
        **fields,
    )


class Discovery(unittest.TestCase):
    def test_public_projection_excludes_historical_private_ids(self):
        out = c.reconcile(
            [hub(), hub("two", gated="manual")],
            [entry(), entry("hidden", access="private")],
            set(),
        )
        self.assertNotIn("hidden", str(out))
        self.assertEqual([r["state"] for r in out], ["listed", "missing"])
        self.assertEqual(out[1]["access"], "gated")

    def test_drift_is_held(self):
        for changes in [{"access": "gated"}, {"canonical_repo_id": "edithatogo/other"}]:
            self.assertEqual(
                c.reconcile([hub()], [entry(**changes)], set())[0]["state"], "held"
            )

    def test_reject_unknown_or_duplicate_identities(self):
        for bad in (
            hub(private=True),
            hub(id="other/name"),
            hub(sha="main"),
            hub(gated=None),
            hub(),
        ):
            with self.assertRaises(ValueError):
                c.reconcile([hub(), bad], [], set())
        with self.assertRaises(ValueError):
            c.reconcile([hub()], [entry(), entry()], set())

    def test_pagination_retains_query_and_limits_scope(self):
        root = c.HF + "/api/datasets?author=edithatogo&limit=100"
        link = "<" + root + '&cursor=two>; rel="next"'
        with patch.object(c, "get", side_effect=[(b"[1]", link), (b"[2]", "")]):
            self.assertEqual(c.pages(root), [1, 2])
        for bad in (
            link.replace("edithatogo", "other"),
            link.replace("huggingface.co", "example.com"),
            link,
            "not a link",
        ):
            with patch.object(c, "get", return_value=(b"[1]", bad)) as get:
                with self.assertRaises(ValueError):
                    c.pages(root)
                self.assertLessEqual(get.call_count, 2)

    def scan(self, head, blob):
        project = dict(
            full_name="edithatogo/example",
            default_branch="main",
            private=False,
            visibility="public",
            archived=False,
            disabled=False,
            fork=False,
        )
        tree = {
            "truncated": False,
            "tree": [dict(type="blob", mode="100644", path="data/x.csv", sha=blob)],
        }
        replies = [(head.encode(), ""), (json.dumps(tree).encode(), "")]
        with patch.object(c, "get", side_effect=replies):
            return c.scan_project(project)

    def test_github_preserves_full_sha1_and_sha256_object_ids(self):
        for width in (40, 64):
            with self.subTest(width=width):
                head, blob = "b" * width, "c" * width
                project, matches = self.scan(head, blob)
                self.assertEqual(project["status"], "scanned")
                self.assertEqual(project["commit"], head)
                self.assertEqual(matches[0]["blob"], blob)
                self.assertIn(f"/blob/{head}/", matches[0]["source"])

    def test_github_holds_partial_invalid_and_mixed_object_ids(self):
        for head, blob in [
            ("a" * 41, "b" * 41),
            ("a" * 63, "b" * 63),
            ("z" * 64, "b" * 64),
            ("a" * 64, "z" * 64),
            ("a" * 64, None),
            ("a" * 64, "b" * 40),
            ("a" * 40, "b" * 64),
        ]:
            with self.subTest(head=head, blob=blob):
                project, matches = self.scan(head, blob)
                self.assertEqual(project["status"], "unknown_ValueError")
                self.assertEqual(matches, [])

    def test_github_format_does_not_expand_hub_pins(self):
        with self.assertRaises(ValueError):
            c.reconcile([hub(sha="a" * 64)], [entry()], set())

    def test_classification_is_conservative(self):
        self.assertEqual(c.kind("release/datapackage.json"), "descriptor")
        self.assertEqual(c.kind("data/derived/a.parquet"), "table_candidate")
        for f in (
            "tests/data/t.csv",
            "src/a.py",
            "test/fixtures/datapackage.json",
            "data/secret.env",
            "dist/x.json",
            "README.md",
        ):
            self.assertIsNone(c.kind(f))


class Registration(unittest.TestCase):
    def test_versions_are_repeatable_and_collision_safe(self):
        import catalogue_unity as uc

        obj = {"name": "example", "properties": {"source": "demo"}}

        class Fake:
            def __init__(self):
                self.values = {}

            def __call__(self, path, data=None):
                if data is not None:
                    self.values[path + "/" + data["name"]] = data
                return self.values.get(path)

        client = Fake()
        self.assertTrue(uc.ensure(client, "catalogs", "example", obj))
        self.assertFalse(uc.ensure(client, "catalogs", "example", obj))
        with self.assertRaises(ValueError):
            uc.ensure(
                client,
                "catalogs",
                "example",
                dict(obj, properties={"source": "unrelated"}),
            )

    def test_unpinned_private_missing_or_gated_never_stage(self):
        import catalogue_unity as uc

        spec = {
            "repo_id": "edithatogo/one",
            "revision": "a" * 40,
            "project": "edithatogo/project",
        }
        entry = dict(spec, access="public", state="listed")
        for changes in [
            {"revision": "b" * 40},
            {"access": "gated"},
            {"state": "missing"},
            {"state": "held"},
            {"access": "private"},
        ]:
            with self.assertRaises(ValueError):
                uc.eligible(spec, dict(entry, **changes))

    def test_unsupported_source_and_type(self):
        import catalogue_unity as uc

        for path in ["../x.parquet", "/tmp/x.parquet", "x?name.parquet", "x.zip"]:
            with self.assertRaises(ValueError):
                uc.checked_path(path)
        with self.assertRaises(ValueError):
            uc.column(0, "series", "UNKNOWN")

    def test_reject_corruption(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import catalogue_unity as uc

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy"
            path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                uc.verify(path, "a" * 64)


class Pilot(unittest.TestCase):
    def test_integration_profile_only_accepts_exact_public_snapshot(self):
        import hashlib
        import json

        import catalogue_unity as uc

        profile = json.loads(c.PROFILE.read_text())
        self.assertEqual(len(profile), 3)
        self.assertEqual(sum(len(s["configurations"]) for s in profile), 27)
        for spec in profile:
            self.assertRegex(spec["registry_binding"], r"^[a-f0-9]{64}$")
            self.assertRegex(spec["revision"], r"^[a-f0-9]{40}$")
            for config in spec["configurations"]:
                for file in config["files"]:
                    uc.checked_path(file["path"])
                    self.assertRegex(file["sha256"], r"^[a-f0-9]{64}$")
        row = c.reconcile([hub()], [entry()], set())[0]
        pin = dict(row, registry_binding=hashlib.sha256(c.encode(row)).hexdigest())
        uc.eligible(pin, row)
        with self.assertRaises(ValueError):
            uc.eligible(pin, dict(row, rights="withdrawn"))

    def test_truncated_repository_does_not_appear_empty(self):
        with patch.object(
            c, "get", side_effect=[(b"a" * 40, ""), (b'{"truncated":true}', "")]
        ):
            repo, files = c.scan_project(
                {
                    "full_name": "edithatogo/project",
                    "visibility": "public",
                    "private": False,
                    "archived": False,
                    "disabled": False,
                    "fork": False,
                    "default_branch": "main",
                }
            )
        self.assertEqual(files, [])
        self.assertTrue(repo["status"].startswith("unknown"))

    def test_local_parquet_replay_and_held_counts(self):
        import importlib.util
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import catalogue_unity as uc

        if not importlib.util.find_spec("duckdb"):
            self.skipTest("optional DuckDB integration lane")
        import duckdb

        with TemporaryDirectory() as tmp, duckdb.connect() as db:
            rel = db.sql("select 1::bigint as id, ['item'] as names from range(2)")
            name = "example.schema_name.test"
            a = uc.stage(db, Path(tmp), name, rel, {}, 2)
            self.assertEqual(a, uc.stage(db, Path(tmp), name, rel, {}, 2))
            self.assertEqual(a["columns"][1]["type_name"], "ARRAY")
            self.assertEqual(uc.readback(db, a, catalogue=False)[0][0], 2)
            with self.assertRaises(ValueError):
                uc.stage(db, Path(tmp), name, rel, {}, 1)
            with (
                patch.object(
                    uc,
                    "request",
                    return_value=dict(a, storage_location="file:///other"),
                ),
                self.assertRaises(ValueError),
            ):
                uc.readback(db, a, catalogue=True)

    def test_public_server_rejected(self):
        import catalogue_unity as uc

        with (
            patch.object(uc, "request", return_value={"catalogs": []}),
            self.assertRaises(ValueError),
        ):
            uc.authenticate()
