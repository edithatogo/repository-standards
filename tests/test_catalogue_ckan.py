"""Offline acceptance tests for the one-way local CKAN catalogue."""

from __future__ import annotations

import fcntl
import json
import runpy
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import catalogue_ckan as portal
import catalogue_publication as pub
from dataset_catalogue import encode, save

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "tooling/ckan"
actions = SimpleNamespace(**runpy.run_path(str(ADAPTER / "actions.py")))
KEY = "edithatogo/example"
PROJECT = "edithatogo/project"
REV = "a" * 40


def dataset(key=KEY, **changes):
    return {
        "repo_id": key,
        "family": "example",
        "role": "source_archive",
        "canonical": key,
        "github": PROJECT,
        "rights": "source_specific_review_required",
        "revision": REV,
        "state": "listed",
        "access": "public",
        "source": "file:///owner/private",
        "unreviewed": "sensitive",
        **changes,
    }


def approve(row):
    return {"title": "Example archive", "metadata_sha256": pub.binding(row)}


def live(key=KEY, **changes):
    return {"id": key, "private": False, "gated": False, "sha": REV, **changes}


def project(*, row=None, entry=None, release=None, github=True, scanned=True):
    return pub.project(
        {"hub": {KEY: entry or approve(dataset())}, "github": {}},
        [row or dataset()],
        [{"project": PROJECT, "status": "scanned" if scanned else "fork"}],
        {},
        [release or live()],
        {PROJECT} if github else set(),
    )


class Projection(unittest.TestCase):
    def test_reviewed_identity_only(self):
        (record,) = project()
        self.assertEqual(record["name"], "hf-example")
        self.assertEqual(record["version"], REV)
        self.assertEqual(
            [r["url"] for r in record["resources"]],
            [f"https://huggingface.co/datasets/{KEY}/tree/{REV}", f"https://github.com/{PROJECT}"],
        )
        for fragment in ("file://", "/owner/", "sensitive", "unreviewed", "rights_status"):
            self.assertNotIn(fragment, json.dumps(record))
        self.assertEqual(record["license_id"], "notspecified")

    def test_private_gated_held_and_unknown_are_excluded_even_if_reviewed(self):
        for changes in (
            {"state": "held"},
            {"state": "missing"},
            {"access": "private"},
            {"access": "gated"},
            {"canonical": "edithatogo/unapproved"},
        ):
            row = dataset(**changes)
            with self.subTest(changes=changes):
                self.assertEqual(project(row=row, entry=approve(row)), [])
        for changes in (
            {"gated": True},
            {"gated": "auto"},
            {"gated": "manual"},
            {"private": True},
            {"id": "edithatogo/other"},
            {"sha": "b" * 40},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(project(release=live(**changes)), [])

    def test_revision_can_advance_but_governance_drift_needs_review(self):
        rev = "b" * 40
        (record,) = project(row=dataset(revision=rev), release=live(sha=rev))
        self.assertTrue(record["url"].endswith(rev))
        for field in ("rights", "github", "canonical", "family", "role"):
            self.assertEqual(project(row=dataset(**{field: "changed"})), [])
        for option in ({"github": False}, {"scanned": False}):
            (record,) = project(**option)
            self.assertEqual(len(record["resources"]), 1)
            self.assertNotIn(PROJECT, json.dumps(record))

    def test_alias_requires_a_reviewed_self_canonical_public_parent(self):
        key = "edithatogo/alias"
        alias = dataset(key, canonical=KEY)
        reviews = {KEY: approve(dataset()), key: approve(alias)}
        self.assertEqual(pub.hub_cards(reviews, {key: alias}, {key: live(key)}, set()), [])
        rows = {KEY: dataset(), key: alias}
        public = {key: live(key), KEY: live()}
        self.assertEqual(len(pub.hub_cards(reviews, rows, public, set())), 2)
        public[KEY] = live(gated=True)
        self.assertEqual(pub.hub_cards(reviews, rows, public, set()), [])

    def test_duplicate_or_colliding_identity_is_a_failure(self):
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            pub.project({"hub": {}, "github": {}}, [], [], {}, [live(), live()], set())
        names = ["edithatogo/a.b", "edithatogo/a-b"]
        rows = [dataset(x) for x in names]
        decisions = {x: approve(dataset(x)) for x in names}
        with self.assertRaisesRegex(ValueError, "duplicate identity"):
            pub.project(
                {"hub": decisions, "github": {}}, rows, [], {}, [live(x) for x in names], set()
            )

    def test_github_only_card_needs_exact_release_and_current_public_project(self):
        logical = "estate.voiage_synthetic.summary"
        release = {"repo_id": PROJECT, "revision": REV, "provider": "github", "terms": "reviewed"}
        review = {
            "title": "Example",
            "logical": logical,
            "metadata_sha256": sha256(encode(release)).hexdigest(),
            "revision": REV,
            "notice": "docs/terms.md",
        }

        def run(row, public):
            return pub.project(
                {"hub": {}, "github": {PROJECT: review}},
                [],
                [{"project": PROJECT, "status": "scanned"}],
                {logical: row},
                [],
                public,
            )

        (record,) = run(release, {PROJECT})
        self.assertEqual(record["url"], f"https://github.com/{PROJECT}/blob/{REV}/docs/terms.md")
        self.assertNotIn("reviewed", record["notes"])
        self.assertFalse(run(release, set()))
        for field in ("terms", "provider", "repo_id", "revision"):
            self.assertFalse(run({**release, field: "changed"}, {PROJECT}))

    def test_policy_shape_and_duplicate_guard(self):
        reviewed = pub.policy()
        self.assertIn("edithatogo/physiology-medallion", reviewed["hub"])
        self.assertIn("edithatogo/voiage", reviewed["github"])
        with patch.object(pub, "POLICY") as path:
            path.read_bytes.return_value = b'{"hub": {}, "hub": {}, "github": {}}'
            with self.assertRaisesRegex(ValueError, "duplicate policy"):
                pub.policy()
            reviewed["github"]["edithatogo/voiage"]["notice"] = "../external.md"
            path.read_bytes.return_value = encode(reviewed)
            with self.assertRaisesRegex(ValueError, "GitHub reference"):
                pub.policy()


class Source(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.now = datetime.now(UTC).isoformat()
        props = {"logical_name": pub.DATASETS, "rows": "1", "sha256": "a" * 64, **pub.uc.MARKER}
        self.item = {
            "name": "datasets__" + "b" * 16,
            "catalog_name": "research",
            "schema_name": "governance",
            "properties": props,
            "storage_location": "file:///outside",
            "data_source_format": "PARQUET",
            "table_type": "EXTERNAL",
        }
        raw = encode([self.item])
        self.digest = sha256(raw).hexdigest()
        self.plan = self.root / "plans" / (self.digest + ".json")
        self.plan.parent.mkdir()
        self.plan.write_bytes(raw)
        self.receipt = {
            "plan_digest": self.digest,
            "hub_observed": self.now,
            "verified_at": self.now,
            "initial": {"compared": 1, "anonymous_denied": True},
            "replay": {"created": 0, "compared": 1, "anonymous_denied": True},
            "tables": [
                {
                    "logical": pub.DATASETS,
                    "table": self.item["name"],
                    "rows": "1",
                    "sha256": "a" * 64,
                }
            ],
        }
        save(self.root / "receipt.json", self.receipt)

    def test_incomplete_or_altered_plan(self):
        self.assertEqual(pub.plans(self.root), {pub.DATASETS: self.item})
        pending = self.root / "refresh.pending"
        pending.touch()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pub.plans(self.root)
        pending.unlink()
        self.plan.write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "owner plan changed"):
            pub.plans(self.root)

    def test_stale_failed_or_mismatched_receipts(self):
        previous = (datetime.now(UTC) - timedelta(hours=37)).isoformat()
        for change in (
            {"hub_observed": previous},
            {"verified_at": previous},
            {"replay": {"created": 1}},
            {"initial": {"compared": 1, "anonymous_denied": False}},
            {"tables": []},
            {"tables": [{}]},
        ):
            save(self.root / "receipt.json", {**self.receipt, **change})
            with self.assertRaises(ValueError):
                pub.plans(self.root)

    def test_only_two_governance_tables_and_verified_local_files(self):
        db = Mock()
        index = pub.plans(self.root)
        with self.assertRaisesRegex(ValueError, "not a public"):
            pub.public_table(db, self.root, index, "estate.governance.assets")
        with patch.object(pub.uc, "request", return_value=self.item) as request:
            with self.assertRaisesRegex(ValueError, "location"):
                pub.public_table(db, self.root, index, pub.DATASETS)
            request.assert_called_once_with("tables/research.governance." + self.item["name"])
            request.return_value = {**self.item, "properties": {}}
            with self.assertRaisesRegex(ValueError, "registration"):
                pub.public_table(db, self.root, index, pub.DATASETS)
        db.read_parquet.assert_not_called()

    def test_failed_sync_and_failed_verify_revoke_access(self):
        owner = self.root / "owner"
        state = self.root / "ckan"
        owner.mkdir(mode=0o700)
        (owner / "refresh.lock").touch()
        portal.setup(state)
        self.assertEqual((state / "portal.env").stat().st_mode & 0o077, 0)
        expiry = state / "public/until"
        with patch.object(portal, "project", side_effect=ValueError("not verified")):
            for mode in ("sync", "verify"):
                expiry.write_text("9999999999")
                with self.assertRaisesRegex(ValueError, "not verified"):
                    portal.operate(owner, state, mode)
                self.assertFalse(expiry.exists())

    def paired(self, age=timedelta(minutes=3)):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        state = Path(directory.name)
        (state / "public").mkdir()
        (state / "sync.lock").touch()
        (self.root / "refresh.lock").touch()
        start = datetime.now(UTC).replace(microsecond=0) - age
        self.receipt.update(
            hub_observed=start.isoformat(),
            verified_at=(start + timedelta(seconds=90)).isoformat(),
        )
        owner = self.root / "receipt.json"
        save(owner, self.receipt)
        published = int(start.timestamp()) + 120
        until = published + 8 * 3600 - 5
        (state / "public/until").write_text(str(until))
        record = {
            "owner_receipt_sha256": sha256(owner.read_bytes()).hexdigest(),
            "verified_at": published,
            "valid_until": until,
            "records": 2,
            "compared": 2,
            "counts": {"unchanged": 1, "created": 0, "updated": 1, "withdrawn": 1},
            "replay_writes": 0,
            "projection_sha256": "f" * 64,
        }
        save(state / "receipt.json", record)
        return start, state, record

    def test_interval_starts_at_the_provider_observation(self):
        start, state, _ = self.paired()
        result = portal.operate(self.root, state, "status", start.isoformat())
        self.assertTrue(result["fresh"])
        self.assertNotIn("owner_receipt_sha256", result)
        # A new portal verification cannot renew an earlier feed.
        late = (start + timedelta(seconds=30)).isoformat()
        self.assertFalse(portal.operate(self.root, state, "status", late)["fresh"])
        for invalid in ("invalid", "2026-01-01", "2999-01-01T00:00:00Z"):
            with self.assertRaises(ValueError):
                portal.operate(self.root, state, "status", invalid)

    def test_missed_interval_leaves_previous_publication_untouched(self):
        _, state, _ = self.paired(timedelta(hours=6, minutes=30))
        since = (datetime.now(UTC) - timedelta(minutes=30)).isoformat()
        paths = [state / "receipt.json", state / "public/until", self.root / "receipt.json"]
        before = [p.read_bytes() for p in paths]
        with patch.object(portal, "worker") as worker, patch.object(portal, "project") as project:
            result = portal.operate(self.root, state, "status", since)
            self.assertFalse(result["fresh"])
            worker.assert_not_called()
            project.assert_not_called()
        self.assertEqual(before, [p.read_bytes() for p in paths])

    def test_held_busy_and_mixed_receipts_never_confirm_a_refresh(self):
        start, state, _ = self.paired()

        def status():
            portal.operate(self.root, state, "status", start.isoformat())

        for path in (state / "sync.lock", self.root / "refresh.lock"):
            with path.open("r") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                self.assertRaises(BlockingIOError, status)
        pending = self.root / "refresh.pending"
        pending.touch()
        self.assertRaises(ValueError, status)
        pending.unlink()
        save(self.root / "receipt.json", {**self.receipt, "new_observation": True})
        self.assertRaises(ValueError, status)

    def test_receipt_and_lease_must_agree(self):
        start, state, record = self.paired()
        since = start.isoformat()
        for replacement in [
            {"verified_at": int(start.timestamp())},
            {"verified_at": int(start.timestamp()) + 999},
            {"compared": 1},
            {"records": True, "compared": True},
            {"replay_writes": 1},
            {"counts": {**record["counts"], "created": 4}},
            {"owner_receipt_sha256": None},
            {"valid_until": record["valid_until"] - 1},
        ]:
            save(state / "receipt.json", {**record, **replacement})
            with self.subTest(change=replacement), self.assertRaises(ValueError):
                portal.operate(self.root, state, "status", since)
        save(state / "receipt.json", record)
        for expiry in (record["valid_until"] + 600, int(start.timestamp()) + 125):
            save(state / "receipt.json", {**record, "valid_until": expiry})
            (state / "public/until").write_text(str(expiry))
            with self.assertRaises(ValueError):
                portal.operate(self.root, state, "status", since)
        save(state / "receipt.json", record)
        (state / "public/until").unlink()
        with self.assertRaises(OSError):
            portal.operate(self.root, state, "status", since)

    def test_sync_binds_the_private_receipt_without_exporting_it(self):
        start, state, record = self.paired()
        verified = {k: record[k] for k in ("records", "projection_sha256")}
        synced = {k: record[k] for k in ("compared", "counts", "replay_writes")}
        with (
            patch.object(portal, "project", return_value=[{}, {}]),
            patch.object(portal, "worker", return_value=synced),
            patch.object(portal, "verify", return_value=verified),
        ):
            response = portal.operate(self.root, state, "sync")
        self.assertNotIn("owner_receipt_sha256", response)
        self.assertTrue(portal.operate(self.root, state, "status", start.isoformat())["fresh"])


def published(card):
    return {
        **card,
        "id": "dataset-id",
        "owner_org": "org",
        "state": "active",
        "private": False,
        "resources": [{**r, "id": str(i)} for i, r in enumerate(card["resources"])],
    }


class Reconciliation(unittest.TestCase):
    def setUp(self):
        (self.card,) = project()
        self.name = self.card["name"]
        self.record = published(self.card)
        self.current = {self.name: self.record}
        self.write = Mock()

    def run_sync(self, cards):
        return actions.reconcile(self.write, "org", cards, self.current)

    def test_replay_ignores_order_and_generated_identifiers(self):
        self.record["tags"] = list(reversed(self.record["tags"]))
        self.record["resources"].reverse()
        self.assertEqual(
            self.run_sync([self.card]), {"updated": 0, "created": 0, "withdrawn": 0, "unchanged": 1}
        )
        self.write.assert_not_called()

    def test_preflight_owns_every_write_before_first_mutation(self):
        self.current["foreign"] = {**self.record, "owner_org": "someone-else"}
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            self.run_sync([])
        self.current["foreign"]["private"] = True
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            self.run_sync([{**self.card, "name": "foreign"}])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_sync([self.card, self.card])
        self.write.assert_not_called()

    def test_withdraw_and_restore_without_deleting_or_changing_ids(self):
        self.assertEqual(self.run_sync([])["withdrawn"], 1)
        self.write.assert_called_once_with("package_patch", id="dataset-id", private=True)
        self.write.reset_mock()
        self.record["private"] = True
        self.assertEqual(self.run_sync([])["withdrawn"], 0)
        self.write.assert_not_called()
        self.assertEqual(self.run_sync([self.card])["updated"], 1)
        args, fields = self.write.call_args
        self.assertEqual(args, ("package_update",))
        self.assertEqual(fields["id"], "dataset-id")
        self.assertFalse(fields["private"])
        self.assertEqual(fields["resources"], self.record["resources"])

    def test_lost_github_visibility_removes_the_link(self):
        self.assertEqual(self.run_sync(project(github=False))["updated"], 1)
        changed = self.write.call_args.kwargs
        self.assertEqual(changed["resources"], self.record["resources"][:1])
        self.assertNotIn(PROJECT, json.dumps(changed))

    def test_anonymous_readback_detects_drift_and_omissions(self):
        def serve(action, **query):
            return {
                "package_search": {"count": 1, "results": [self.record]},
                "package_list": [self.name],
                "package_show": self.record,
            }[action]

        with patch.object(portal, "action", side_effect=serve):
            self.assertEqual(portal.verify([self.card])["resources"], 2)
            for field, bad in (
                ("private", True),
                ("title", "changed"),
                ("author_email", "unreviewed"),
            ):
                with patch.dict(self.record, {field: bad}), self.assertRaises(ValueError):
                    portal.verify([self.card])
            with (
                patch.dict(self.record["resources"][0], {"url_type": "upload"}),
                self.assertRaises(ValueError),
            ):
                portal.verify([self.card])
            with self.assertRaisesRegex(ValueError, "listing"):
                portal.verify([])


class WebBoundary(unittest.TestCase):
    def test_only_read_paths_with_live_lease_and_no_session(self):
        def ckan(env, respond):
            self.assertNotIn("HTTP_AUTHORIZATION", env)
            self.assertNotIn("HTTP_COOKIE", env)
            respond("200 OK", [("Set-Cookie", "ignored"), ("Cache-Control", "public")])
            return [b"ok"]

        with patch.dict("sys.modules", {"wsgi": SimpleNamespace(application=ckan)}):
            app = runpy.run_path(str(ADAPTER / "portal.py"))["application"]

        def request(path, method="GET"):
            start = Mock()
            env = {
                "PATH_INFO": path,
                "REQUEST_METHOD": method,
                "HTTP_AUTHORIZATION": "unused",
                "HTTP_COOKIE": "unused",
            }
            app(env, start)
            status, headers = start.call_args.args[:2]
            self.assertEqual(dict(headers)["Cache-Control"], "no-store")
            self.assertNotIn("Set-Cookie", dict(headers))
            return int(status[:3])

        lease = Mock()
        with patch.dict(app.__globals__, {"LEASE": lease, "time": lambda: 100}):
            lease.read_text.side_effect = FileNotFoundError()
            self.assertEqual(request("/"), 503)
            self.assertEqual(request("/api/3/action/status_show"), 200)
            lease.read_text.side_effect = None
            for value in ("bad", "99", "100"):
                lease.read_text.return_value = value
                self.assertEqual(request("/api/3/action/package_search"), 503)
            lease.read_text.return_value = "101"
            self.assertEqual(request("/dataset/"), 200)
            self.assertEqual(request("/api/3/action/package_show", "HEAD"), 200)
            self.assertEqual(request("/api/3/action/package_patch"), 404)
            self.assertEqual(request("/user/login"), 404)
            self.assertEqual(request("/api/3/action/package_show", "POST"), 405)
